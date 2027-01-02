"""Opt-in document ownership (A2): advisory per-document locks between MCP clients sharing one FreeCAD instance.

Scope: protection against accidental overwrites by another agent, not a security feature (see docs/CONTRACTS.md,
"Document locks"). The module has no FreeCAD import so that the rules can be tested on the host. Locks live in the memory of
the FreeCAD process only; a restart of FreeCAD clears them. Enforcement is on only with FREECAD_MCP_LOCKS=1 in the FreeCAD
environment; without it every call behaves exactly as before.
"""

import json
import os
import re
import threading
import time
from datetime import datetime, timezone

from freecad_ai_bridge.contracts import BridgeError

LOCKS_ENVIRONMENT = "FREECAD_MCP_LOCKS"
AGENT_HEADER = "X-FreeCAD-MCP-Agent"
ANONYMOUS = "anonymous"
DEFAULT_TTL_SECONDS = 900
MAX_TTL_SECONDS = 4 * 3600
_AGENT_PATTERN = re.compile(r"[A-Za-z0-9_.-]{1,64}")

# Operations that do not change a document: always allowed. Key: (module without package prefix, function).
READ_OPERATIONS = frozenset({
    ("gear_ops", "design"), ("gear_ops", "check_pair"),
    ("spring_ops", "design"),
    ("spring_ops", "seal_design"),
    ("valve_ops", "design"),
    ("emotor_ops", "motor_data"),
    ("engine_ops", "design"),
    ("engine_ops", "design_cam"),
    ("engine_ops", "check_valves"),
    ("wood_ops", "design"),
    ("wood_ops", "check"),
    ("wood_ops", "nesting"),
    ("carpentry_ops", "design_stair"),
    ("carpentry_ops", "check_timber"),
    ("steel_ops", "check"),
    ("print_ops", "check"),
    ("laser_ops", "check"),
    ("drivetrain_ops", "design"), ("drivetrain_ops", "select_bearing"), ("drivetrain_ops", "check"),
    ("operations", "get_capabilities"), ("operations", "resolve_reference"), ("operations", "get_document_state"),
    ("operations", "list_objects"), ("operations", "list_objects_page"), ("operations", "inspect_object"),
    ("document_ops", "inspect_document"), ("document_ops", "get_properties"), ("document_ops", "get_expressions"), ("document_ops", "inspect_varset"),
    ("document_ops", "read_spreadsheet"), ("document_ops", "get_dependencies"), ("document_ops", "preview_delete"),
    ("assembly_ops", "inspect_assembly"), ("assembly_ops", "check_collisions"), ("assembly_ops", "get_bom"),
    ("assembly_ops", "export_bom"), ("assembly_ops", "check_bom"), ("assembly_ops", "summarize_bom"),
    ("geometry_ops", "list_subelements"), ("geometry_ops", "select_subelement"), ("geometry_ops", "resolve_subelement"),
    ("geometry_ops", "measure_distance"), ("geometry_ops", "measure_angle"), ("geometry_ops", "check_interference"),
    ("geometry_ops", "get_mass_properties"), ("geometry_ops", "highlight_subelements"), ("geometry_ops", "get_view_state"),
    ("geometry_ops", "capture_view"),
    ("view_ops", "get_selection"),
    ("sketcher_ops", "get_sketch_info"),
    ("techdraw_ops", "list_templates"), ("techdraw_ops", "list_geometry"), ("techdraw_ops", "inspect_page"),
    ("techdraw_ops", "export_page"),
    ("bim_ops", "inspect"), ("bim_ops", "inspect_ifc"), ("bim_ops", "quantities"), ("bim_ops", "export_ifc"),
    ("cam_ops", "inspect_job"), ("cam_ops", "preview_delete"), ("cam_ops", "check_job"), ("cam_ops", "export_gcode"),
    ("cam_ops", "analyze_gcode"),
    ("draft_ops", "inspect_element"),
    ("fem_ops", "inspect_analysis"), ("fem_ops", "mesh_info"), ("fem_ops", "check_analysis"), ("fem_ops", "solve_status"),
    ("fem_ops", "get_results"), ("fem_ops", "show_results"),
    ("mesh_ops", "inspect_mesh"),
    ("exchange_ops", "export_model"),
    ("view_ops", "get_screenshot"), ("view_ops", "export_step"), ("view_ops", "export_stl"), ("view_ops", "export_obj"),
    ("view_ops", "measure_object"), ("view_ops", "get_console_log"),
    ("part_ops", "validate_shape"),
    ("lint_ops", "lint_document"), ("lint_ops", "compare_document_state"),
    ("parameter_ops", "list_configurations"), ("parameter_ops", "list_parameters"),
})

# Session and view operations: allowed for everyone. They create or open documents or change only the active document and the
# camera; every modelling operation names its document explicitly (doc_name), so activating a document does not redirect writes.
SESSION_OPERATIONS = frozenset({
    ("operations", "create_document"), ("operations", "open_document"), ("document_ops", "activate_document"),
    ("view_ops", "set_view"), ("view_ops", "fit_all"),
})

# Everything else is a write. The document is named by `doc_name`, except these operations, which use `name`.
NAME_ARGUMENT_OPERATIONS = frozenset({("operations", "save_document"), ("operations", "close_document")})

_lock = threading.Lock()
_locks = {}  # document name -> {"owner", "since", "expires_at"} (epoch seconds)
_local = threading.local()


def enabled(environ=None):
    return (os.environ if environ is None else environ).get(LOCKS_ENVIRONMENT) == "1"


def clean_agent(value):
    """Agent ID from the transport header; anything missing or malformed is the anonymous agent."""
    if isinstance(value, str) and _AGENT_PATTERN.fullmatch(value.strip()):
        return value.strip()
    return ANONYMOUS


def set_current_agent(agent):
    _local.agent = clean_agent(agent)


def clear_current_agent():
    _local.agent = ANONYMOUS


def current_agent():
    return getattr(_local, "agent", ANONYMOUS)


def _iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def _public(document, record):
    return {"document": document, "owner": record["owner"], "since": _iso(record["since"]),
            "expires_at": _iso(record["expires_at"])}


def _purge(now):
    for document in [name for name, record in _locks.items() if record["expires_at"] <= now]:
        del _locks[document]


def _locked(document, record):
    return BridgeError(
        "document_locked",
        f"Document '{document}' is claimed by agent '{record['owner']}' until {_iso(record['expires_at'])}; "
        "read access is allowed, wait for the release or the expiry",
        [{"document": document}], {**_public(document, record), "requested_by": current_agent()})


def _require_enabled():
    if not enabled():
        raise BridgeError("locks_disabled", f"Document locks are off; start FreeCAD with {LOCKS_ENVIRONMENT}=1 to use them")


def _valid_document(document):
    if not isinstance(document, str) or not document.strip():
        raise BridgeError("invalid_arguments", "An explicit document Name is required")
    return document


def claim(document, agent, ttl_seconds=DEFAULT_TTL_SECONDS, now=None):
    """Claim a document for an agent or extend its own claim; another agent's live claim is document_locked."""
    _require_enabled()
    _valid_document(document)
    if agent == ANONYMOUS:
        raise BridgeError("agent_unidentified", "Claiming needs an agent ID; this MCP server did not send one")
    if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= MAX_TTL_SECONDS:
        raise BridgeError("invalid_arguments", f"ttl_seconds must be an integer between 1 and {MAX_TTL_SECONDS}")
    now = time.time() if now is None else now
    with _lock:
        _purge(now)
        record = _locks.get(document)
        if record is not None and record["owner"] != agent:
            raise _locked(document, record)
        since = record["since"] if record is not None else now
        _locks[document] = {"owner": agent, "since": since, "expires_at": now + ttl_seconds}
        return {**_public(document, _locks[document]), "extended": record is not None}


def release(document, agent, now=None):
    """Release the agent's own claim; releasing a free document is a no-op, another agent's claim is document_locked."""
    _require_enabled()
    _valid_document(document)
    now = time.time() if now is None else now
    with _lock:
        _purge(now)
        record = _locks.get(document)
        if record is None:
            return {"document": document, "released": False}
        if record["owner"] != agent:
            raise _locked(document, record)
        del _locks[document]
        return {"document": document, "released": True}


def list_locks(agent=None, now=None):
    _require_enabled()
    now = time.time() if now is None else now
    with _lock:
        _purge(now)
        return {"agent": agent, "locks": [_public(name, record) for name, record in sorted(_locks.items())]}


def check_write(agent, documents, now=None):
    """Raise document_locked when any document is claimed by another agent; free documents stay writable."""
    now = time.time() if now is None else now
    with _lock:
        _purge(now)
        for document in documents:
            record = _locks.get(document)
            if record is not None and record["owner"] != agent:
                raise _locked(document, record)


def is_write(module, function):
    """True for every structured operation that is neither a read nor a session call."""
    key = (module.rsplit(".", 1)[-1], function)
    return key not in READ_OPERATIONS and key not in SESSION_OPERATIONS


def check_explicit_document(agent, now=None):
    """While another agent holds a live claim, a write must name its document (the active document may be the claimed one)."""
    now = time.time() if now is None else now
    with _lock:
        _purge(now)
        foreign = [_public(name, record) for name, record in sorted(_locks.items()) if record["owner"] != agent]
    if foreign:
        raise BridgeError(
            "document_required",
            "Another agent holds document claims; pass doc_name explicitly so the call can be checked against them",
            [{"document": item["document"]} for item in foreign], {"claims": foreign, "requested_by": agent})


def write_targets(module, function, arguments):
    """Documents a call may change: [] for read/session operations, else the explicitly named document(s)."""
    key = (module.rsplit(".", 1)[-1], function)
    if key in READ_OPERATIONS or key in SESSION_OPERATIONS or not isinstance(arguments, dict):
        return []
    if key == ("operations", "execute_batch"):
        if arguments.get("preview") is True or not isinstance(arguments.get("steps"), list):
            return []
        return sorted({step["doc_name"] for step in arguments["steps"]
                       if isinstance(step, dict) and isinstance(step.get("doc_name"), str)})
    name = arguments.get("name" if key in NAME_ARGUMENT_OPERATIONS else "doc_name")
    return [name] if isinstance(name, str) and name else []


def enforce(module, function, args_json, agent=None):
    """Called by the RPC server on the request thread before a structured call is queued."""
    if not enabled():
        return
    try:
        arguments = json.loads(args_json)
    except (TypeError, ValueError):
        return  # malformed arguments are reported by the operation itself
    agent = current_agent() if agent is None else agent
    targets = write_targets(module, function, arguments)
    if targets:
        check_write(agent, targets)
    elif is_write(module, function) and not (module.rsplit(".", 1)[-1] == "operations" and function == "execute_batch"):
        # A write without an explicit document (doc_name omitted, the active document is meant) cannot be matched to a claim.
        check_explicit_document(agent)


def describe():
    return {"enabled": enabled(), "scope": "per document, advisory, in memory", "default_ttl_seconds": DEFAULT_TTL_SECONDS,
            "max_ttl_seconds": MAX_TTL_SECONDS}


def _reset_for_tests():
    with _lock:
        _locks.clear()
