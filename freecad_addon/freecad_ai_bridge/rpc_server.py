"""XML-RPC Server running inside FreeCAD.

This server runs in a daemon thread and dispatches all FreeCAD operations
to the GUI thread via a queue + QTimer pattern for thread safety.
"""

import json
import ipaddress
import threading
import traceback
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from socketserver import ThreadingMixIn
from xmlrpc.server import SimpleXMLRPCServer, SimpleXMLRPCRequestHandler

import FreeCAD

from freecad_ai_bridge import activity, auth, cancel, locks
from freecad_ai_bridge.gui_executor import GuiExecutor, default_gui_timeout
from freecad_ai_bridge.contracts import BridgeError, error_response
from freecad_ai_bridge.security import check_command, check_module, raw_python_enabled

_server = None
_server_thread = None
# Calls that load solver results, mesh a part or run tools against it can exceed the normal GUI limit; the host waits equally long (connection.LONG_CALLS).
LONG_CALL_TIMEOUT_SECONDS = 600.0
LONG_CALLS = frozenset({("freecad_ai_bridge.fem_ops", "solve_status"), ("freecad_ai_bridge.fem_ops", "get_results"),
                        ("freecad_ai_bridge.fem_ops", "show_results"), ("freecad_ai_bridge.fem_ops", "create_mesh"),
                        ("freecad_ai_bridge.cam_ops", "check_job"),
                        # 3D surface and waterline paths (OpenCAMLib) take longer than the normal limit on Linux
                        ("freecad_ai_bridge.cam_ops", "create_operation"), ("freecad_ai_bridge.cam_ops", "edit_operation"),
                        ("freecad_ai_bridge.assembly_ops", "check_collisions"),
                        ("freecad_ai_bridge.parameter_ops", "export_configurations"),
                        ("freecad_ai_bridge.parameter_ops", "check_parameter_ranges")})
# Lettering on a freeform face needs several booleans on curved solids (up to about a minute)
LONG_CALLS |= {("freecad_ai_bridge.part_ops", "make_shapestring"), ("freecad_ai_bridge.recipes", "regenerate")}
# The SheetMetal add-on's booleans take about 30 s per hat or box shape on 26.3.0 (1.1.4: under 1 s).
LONG_CALLS |= {("freecad_ai_bridge.sheetmetal_ops", name) for name in (
    "create_base add_flange add_hem fold create_shape from_solid "
    "rip corner_relief cutout add_forming bend_table unfold").split()}
# Helical and large gears are lofted solids; gear sets and the rolling check take up to a few minutes.
LONG_CALLS |= {("freecad_ai_bridge.gear_ops", name) for name in (
    "create_gear create_pair create_planetary check_pair create_wheel").split()}
LONG_CALLS |= {("freecad_ai_bridge.drivetrain_ops", name) for name in "create_shaft mount check".split()}
LONG_CALLS |= {("freecad_ai_bridge.laser_ops", name) for name in "set_profile box tabs engrave export coupon".split()}
LONG_CALLS |= {("freecad_ai_bridge.print_ops", name) for name in "set_profile orient fit add_feature split calibration".split()}
LONG_CALLS |= {("freecad_ai_bridge.steel_ops", name) for name in "create_profile connect_end splice gusset".split()}
LONG_CALLS |= {("freecad_ai_bridge.carpentry_ops", name) for name in "create_floor_plan create_stair".split()}
LONG_CALLS |= {("freecad_ai_bridge.roof_ops", name) for name in "create_roof_frame add_roof_window add_dormer create_covering".split()}
LONG_CALLS |= {("freecad_ai_bridge.wood_ops", name) for name in "create_cabinet joint check".split()}
LONG_CALLS |= {("freecad_ai_bridge.mill_ops", "create_milling")}
LONG_CALLS |= {("freecad_ai_bridge.engine_ops", name) for name in "create_crank create_inline_crank set_angle create_camshaft".split()}
LONG_CALLS |= {("freecad_ai_bridge.emotor_ops", name) for name in "create_motor create_mount".split()}
LONG_CALLS |= {("freecad_ai_bridge.valve_ops", name) for name in "create_valve set_opening".split()}
LONG_CALLS |= {("freecad_ai_bridge.spring_ops", name) for name in "create_spring create_seal_groove".split()}

_executor = None
_jobs = OrderedDict()
_jobs_lock = threading.Lock()
_MAX_JOBS = 256


class RequestHandler(SimpleXMLRPCRequestHandler):
    rpc_paths = ("/RPC2",)

    def do_POST(self):
        if auth.reject_unauthorized(self):  # A3: opt-in shared secret (FREECAD_MCP_TOKEN); 401 before anything is processed
            return
        # A2: the MCP server names itself in a header; the service methods run on this thread and read it from locks.
        locks.set_current_agent(self.headers.get(locks.AGENT_HEADER))
        try:
            super().do_POST()
        finally:
            locks.clear_current_agent()


class _Server(ThreadingMixIn, SimpleXMLRPCServer):
    """One thread per request, so that cancel_job is heard while another call waits; FreeCAD work stays in the GUI queue."""

    daemon_threads = True


class FreecadRPCService:
    """XML-RPC service exposed to the MCP server."""

    def ping(self) -> str:
        return "pong"

    def get_version(self) -> str:
        return ".".join(str(part) for part in FreeCAD.Version()[:3])

    def execute(self, code: str) -> str:
        """Execute Python code on the GUI thread and return the result as JSON."""
        if not raw_python_enabled():
            return json.dumps(error_response(BridgeError(
                "raw_python_disabled", "Raw Python is disabled; use structured tools. "
                "Developer mode requires FREECAD_MCP_ALLOW_RAW_PYTHON=1 before starting FreeCAD.")))
        if not check_command(code):
            return json.dumps({"error": "Command blocked by security filter"})

        try:
            result = _executor.run(code)
            return json.dumps({"result": result})
        except Exception as e:
            return json.dumps({"error": str(e), "traceback": traceback.format_exc()})

    def execute_function(self, module: str, function: str, args_json: str) -> str:
        """Execute a specific function with arguments on the GUI thread.

        This is the primary method used by MCP tools - safer than raw code execution.
        """
        if not check_module(module) or function.startswith("_") or not function.isidentifier():
            return json.dumps(error_response(BridgeError("rpc_not_allowed", "Command blocked by security filter")))

        agent = locks.current_agent()
        try:
            locks.enforce(module, function, args_json)
            timeout = max(default_gui_timeout(), LONG_CALL_TIMEOUT_SECONDS) if (module, function) in LONG_CALLS else None
            result = _executor.run_function(module, function, args_json, timeout)
            activity.record(agent, module, function, args_json, "ok")
            return json.dumps({"result": result})
        except Exception as e:
            response = error_response(e)
            activity.record(agent, module, function, args_json, response["error_details"]["code"])
            return json.dumps(response)

    def start_job(self, module: str, function: str, args_json: str) -> str:
        """Queue an allowlisted structured operation and return a durable process-local ID."""
        if (module, function) != ("freecad_ai_bridge.operations", "execute_batch"):
            return json.dumps(error_response(BridgeError(
                "job_operation_not_allowed", "Only structured execute_batch jobs are supported")))
        try:
            arguments = json.loads(args_json)
            if not isinstance(arguments, dict):
                raise BridgeError("invalid_arguments", "Job arguments must be an object")
            locks.enforce(module, function, args_json)
            normalized = json.dumps(arguments, allow_nan=False)
            job_id = str(uuid.uuid4())
            with _jobs_lock:
                while len(_jobs) >= _MAX_JOBS:
                    removable = next((key for key, value in _jobs.items() if value["future"].done()), None)
                    if removable is None:
                        raise BridgeError("job_capacity", "All job slots are occupied")
                    del _jobs[removable]
                future = _executor.submit_function(module, function, normalized)
                _jobs[job_id] = {
                    "future": future,
                    "submitted_at": datetime.now(timezone.utc).isoformat(),
                    "agent": locks.current_agent(),
                }
            activity.record(locks.current_agent(), module, function, normalized, "queued", job_id)
            return json.dumps({"result": _job_result(job_id)})
        except Exception as e:
            return json.dumps(error_response(e))

    def claim_document(self, document: str, ttl_seconds: int = locks.DEFAULT_TTL_SECONDS) -> str:
        """A2: claim a document for the calling agent (opt-in, FREECAD_MCP_LOCKS=1)."""
        try:
            return json.dumps({"result": locks.claim(document, locks.current_agent(), ttl_seconds)})
        except Exception as e:
            return json.dumps(error_response(e))

    def release_document(self, document: str) -> str:
        """A2: release the calling agent's claim."""
        try:
            return json.dumps({"result": locks.release(document, locks.current_agent())})
        except Exception as e:
            return json.dumps(error_response(e))

    def get_document_locks(self) -> str:
        """A2: list live claims."""
        try:
            return json.dumps({"result": locks.list_locks(locks.current_agent())})
        except Exception as e:
            return json.dumps(error_response(e))

    def get_activity_log(self, limit: int = activity.DEFAULT_LIMIT, agent: str = "") -> str:
        """A4: recent changing calls with the agent ID that made them."""
        try:
            return json.dumps({"result": activity.get(limit, agent or None)})
        except Exception as e:
            return json.dumps(error_response(e))

    def get_job(self, job_id: str) -> str:
        """Read job state or its cached result without executing it again."""
        return json.dumps({"result": _job_result(job_id)})

    def cancel_job(self, job_id: str = None) -> str:
        """Cancel a queued job, or ask a running one (without job_id: the running GUI call) to stop at its next checkpoint."""
        if not job_id:
            future = cancel.running()
            if future is None or future.done():
                return json.dumps({"result": {"cancellation": "nothing_running"}})
            return json.dumps({"result": {"cancellation": cancel.request(future), "operation": future.operation[1]}})
        with _jobs_lock:
            record = _jobs.get(job_id)
            if record is None:
                return json.dumps({"result": _unknown_job(job_id)})
            future = record["future"]
            if future.cancel():
                cancellation = "cancelled"
            elif future.running():
                cancellation = cancel.request(future)
            else:
                cancellation = "already_finished"
        result = _job_result(job_id)
        result["cancellation"] = cancellation
        return json.dumps({"result": result})

    def get_document_state(self) -> str:
        """Get current document and objects state."""
        try:
            result = _executor.run_function(
                "freecad_ai_bridge.operations", "get_document_state", "[]"
            )
            return json.dumps({"result": result})
        except Exception as e:
            return json.dumps({"error": str(e)})


def _unknown_job(job_id: str) -> dict:
    return {
        "job_id": job_id,
        "status": "unknown",
        "progress": None,
        "result": None,
        "error": None,
        "submitted_at": None,
        "warnings": ["The job is not known to this FreeCAD process; inspect document state before retrying."],
    }


def _job_result(job_id: str) -> dict:
    with _jobs_lock:
        record = _jobs.get(job_id)
        if record is None:
            return _unknown_job(job_id)
        future = record["future"]
        submitted_at = record["submitted_at"]
    result = {
        "job_id": job_id,
        "status": "queued",
        "progress": None,
        "result": None,
        "error": None,
        "submitted_at": submitted_at,
        "submitted_by": record.get("agent"),
        "warnings": [],
    }
    if future.cancelled():
        result["status"] = "cancelled"
    elif future.running():
        result["status"] = "running"
    elif future.done():
        error = future.exception()
        if error is None:
            outcome = future.result()
            result["result"] = outcome
            if isinstance(outcome, dict) and outcome.get("status") not in {None, "succeeded", "preview"}:
                result["status"] = "cancelled" if (outcome.get("error") or {}).get("code") == "cancelled" else "failed"
                result["error"] = outcome.get("error") or {
                    "code": "operation_failed",
                    "message": f"Batch finished with status {outcome.get('status')}",
                    "state": "unknown",
                }
            else:
                result["status"] = "succeeded"
        else:
            details = error_response(error)
            result["status"] = "failed"
            result["error"] = details.get("error_details", {
                "code": "operation_failed", "message": str(error), "state": "unknown"})
    return result


def start_server(host: str = "127.0.0.1", port: int = 9875):
    """Start the XML-RPC server in a daemon thread."""
    global _server, _server_thread, _executor

    if host != "localhost" and not ipaddress.ip_address(host).is_loopback:
        raise ValueError("The unauthenticated AI Bridge must bind to a loopback address")
    auth.required_token()  # A3: a malformed FREECAD_MCP_TOKEN stops the start instead of silently running without authentication

    if _server is not None:
        FreeCAD.Console.PrintWarning("AI Bridge RPC server already running.\n")
        return

    _executor = GuiExecutor()
    _executor.start()

    try:
        _server = _Server(
            (host, port),
            requestHandler=RequestHandler,
            allow_none=True,
            logRequests=False,
        )
        _server.register_instance(FreecadRPCService())

        _server_thread = threading.Thread(target=_server.serve_forever, daemon=True)
        _server_thread.start()

        FreeCAD.Console.PrintMessage(
            f"AI Bridge RPC server started on {host}:{port}\n"
        )
    except OSError as e:
        FreeCAD.Console.PrintError(
            f"AI Bridge RPC server failed to start on {host}:{port}: {e}. Another FreeCAD instance may use this port; "
            "start each instance with its own FREECAD_MCP_PORT.\n")
        _server = None
        _executor.stop()
        _executor = None


def stop_server():
    """Stop the XML-RPC server."""
    global _server, _server_thread, _executor

    if _server is not None:
        _server.shutdown()
        _server.server_close()
        _server = None
        _server_thread = None

    if _executor is not None:
        _executor.stop()
        _executor = None

    with _jobs_lock:
        _jobs.clear()

    FreeCAD.Console.PrintMessage("AI Bridge RPC server stopped.\n")
