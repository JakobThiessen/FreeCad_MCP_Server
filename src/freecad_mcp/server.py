"""FreeCAD MCP Server - Main entry point.

Exposes FreeCAD functionality as MCP tools for Claude and other AI assistants.
Uses MCPServer (mcp SDK 2.x) with stdio transport.
"""

import base64
import json
import xmlrpc.client
from importlib.resources import files
from typing import Annotated, Any, Literal, get_args
from mcp.server.mcpserver import Image
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.connection import AUTH_HINT, FreeCADConnection, FreeCADRemoteError, bearer_header, default_endpoint
from freecad_mcp.contracts import CONTRACT_VERSION, ContractError, ContractResponse, contract_failure, success
from freecad_mcp.schema import enabled_toolsets, match_tools, toolsets_report
from freecad_mcp import app
from freecad_mcp.app import (
    AngularTolerance,
    BomDoc,
    BomName,
    DraftNumber,
    EXPECTED_BRIDGE_API_VERSION,
    EdgeGeometryFilter,
    GeometryTolerance,
    InternalName,
    JobId,
    SubelementSelection,
    Vector3,
    _assembly_call,
    _call,
    _created,
    _package_version,
    mcp,
)
from freecad_mcp.tools import assembly, bim, cam, draft, drivetrain, laser, laser, printing, printing, steelwork, steelwork, carpentry, carpentry, woodwork, woodwork, engine, engine, emotor, emotor, valve, valve, springs, springs, exchange, fem, gears, mesh, parameters, part, partdesign, sheetmetal, sketcher, techdraw  # noqa: F401  (importing registers the tools)

# Tools and argument types live in app.py and tools/*.py; this module stays the one place to reach all of them by name.
for _module in (app, assembly, bim, cam, draft, drivetrain, exchange, fem, gears, mesh, parameters, part, partdesign, sketcher, techdraw):
    for _name, _value in vars(_module).items():
        if not _name.startswith("__"):
            globals().setdefault(_name, _value)
del _module, _name, _value


_BATCH_OPERATIONS = ("part_box", "part_cylinder", "part_sphere", "part_cone", "part_torus",
                     "move_object", "set_placement", "boolean_cut", "part_fillet", "part_chamfer", "delete_object",
                     "sketch_add_profile", "partdesign_body", "create_sketch", "partdesign_pad", "partdesign_pocket",
                     "partdesign_revolution", "partdesign_groove", "partdesign_hole", "create_varset", "partdesign_datum",
                     "partdesign_linear_pattern", "partdesign_polar_pattern", "partdesign_mirrored",
                     "partdesign_multi_transform", "partdesign_loft", "partdesign_subtractive_loft",
                     "partdesign_helix", "partdesign_primitive",
                     "partdesign_fillet", "partdesign_chamfer")
if "bim" in enabled_toolsets():  # opt-in toolset: BIM steps appear in the batch schema only when enabled
    _BATCH_OPERATIONS += ("bim_create_structure", "bim_create_wall", "bim_set_containment", "bim_create_structure_element",
                          "bim_create_opening", "bim_set_hosting", "bim_create_roof", "bim_create_stairs", "bim_create_axes", "bim_edit_element", "bim_set_ifc", "bim_set_material",
                          "bim_create_axis_system", "bim_create_grid", "bim_create_element", "bim_create_specialist",
                          "bim_create_space", "bim_create_schedule", "bim_create_section_plane", "bim_create_section_view")


class BatchStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$", description="Unique step ID; backward references only.")
    operation: Literal[_BATCH_OPERATIONS] = Field(
                           description="Allowlisted tool name. No files, scripts, lifecycle or nested batches.")
    doc_name: str = Field(min_length=1, pattern=r"\S", description="Explicit existing internal document Name.")
    arguments: dict[str, Any] = Field(
        description="Parameters of the named tool except doc_name. Object-name parameters accept {'$ref':'earlier_id'} for its returned name; same document only. Length mm, angles deg; transforms parent-local, primitives document-global. Validated before any execution.")


# =============================================================================
# Connection & Document Tools
# =============================================================================


class Expectation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    object: str | dict[str, str] = Field(description="Object Name or {'$ref': step id}.")
    volume_mm3: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    size_mm: Vector3 | None = Field(default=None, description="Bounding box size [x, y, z] in mm.")
    solids: int | None = Field(default=None, ge=0)
    relative_tolerance: float | None = Field(default=None, ge=0, description="For volume_mm3; default 0.001.")
    length_tolerance_mm: float | None = Field(default=None, ge=0, description="For size_mm; default 0.01.")


@mcp.tool()
def execute_batch(
    steps: Annotated[list[BatchStep], Field(min_length=1, max_length=100,
                                           description="Ordered 1..100 steps, max 65536 UTF-8 JSON bytes. All validated before mutation.")],
    atomic: Annotated[bool, Field(strict=True, description="True: one existing document, one Undo record and rollback. False: multiple documents, stop on first error.")] = True,
    preview: Annotated[bool, Field(strict=True, description="Validate and describe effects without executing geometry or mutating documents.")] = False,
    dry_run: Annotated[bool, Field(strict=True, description="Really execute, report the measurements, then roll everything back. Needs atomic.")] = False,
    expect: Annotated[list[Expectation] | None, Field(min_length=1, max_length=50,
        description="Checked after the last step; any mismatch rolls the whole batch back. Needs atomic.")] = None,
    capture: Annotated[Literal["isometric", "front", "back", "top", "bottom", "left", "right"] | None, Field(
        description="Add a PNG of the finished model from this side (not with dry_run or preview).")] = None,
) -> list[ContractResponse | Image]:
    """Execute or preview allowlisted CAD operations with explicit document ownership.

    A complete PartDesign part fits in one batch: create_varset, partdesign_body, create_sketch (body_name {'$ref': body step}),
    sketch_add_profile, then pad, pocket, revolution, groove, hole or loft (sketch_name or items of sketch_names {'$ref': sketch step})
    and patterns (feature_name or items of feature_names {'$ref': feature step}; axis_name, direction_name, plane_name {'$ref': datum
    step}). partdesign_fillet and partdesign_chamfer take base_name {'$ref': feature step} and edge_filter, evaluated when the step
    runs. No face or edge selections in these steps.

    Check your work in the same call: every step that yields geometry reports measure (volume_mm3, size_mm, solids), expect states
    what must come out, dry_run tries without changing anything, capture returns a picture.

    Atomic batches use one existing document and one Undo record. Nonatomic
    batches may span documents, stop at first error and retain earlier successes.
    Preview never executes geometry. Results report each step as planned,
    succeeded, failed, rolled_back, unknown or not_executed; inspect status.
    Deletion accepts only unreferenced leaf objects. No persistent preview token,
    retries, distributed transaction, file rollback or guaranteed kernel cancel.
    Errors: invalid_batch, transaction_conflict, dependency_conflict and reference/
    kernel/transport errors. A timeout means unknown outcome, never automatic retry.
    """
    if capture and (dry_run or preview):
        return [contract_failure(ValueError("capture needs a batch that changes the model: not with dry_run or preview"))]
    try:
        result = _call("freecad_ai_bridge.operations", "execute_batch",
                       steps=[step.model_dump() for step in steps], atomic=atomic, preview=preview, dry_run=dry_run or None,
                       expect=[item.model_dump(exclude_none=True, by_alias=True) for item in expect] if expect else None)
        success = result["status"] in {"succeeded", "preview", "dry_run"}
        response = ContractResponse(status="success" if success else "error", data=result,
                                    references=[reference for step in result["steps"] for reference in step.get("references", [])],
                                    warnings=result.get("warnings", []), error=None if success else ContractError(
                                        **result["error"]))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return [contract_failure(error)]
    if not (capture and success):
        return [response]
    try:   # the model is already committed: a failing picture is a warning, not an error
        shot = _call("freecad_ai_bridge.geometry_ops", "capture_view", doc_name=steps[0].doc_name, view=capture, width=800, height=600)
        return [response, Image(data=base64.b64decode(shot["image_base64"]), format="png")]
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        response.warnings.append(f"The batch succeeded, the picture failed: {error}")
        return [response]


@mcp.tool()
def start_batch_job(
    steps: Annotated[list[BatchStep], Field(min_length=1, max_length=100,
                                           description="Ordered structured batch steps; validated on the GUI thread before mutation.")],
    atomic: Annotated[bool, Field(strict=True, description="One-document atomic rollback when true; multi-document stop-on-error when false.")] = True,
    preview: Annotated[bool, Field(strict=True, description="Validate and report planned effects without mutation.")] = False,
) -> ContractResponse:
    """Queue a structured batch and return a stable process-local job ID immediately.

    Reconnect to the same FreeCAD process and inspect the ID before retrying.
    Progress is null when FreeCAD exposes no truthful progress. Process restart
    does not preserve jobs and is reported as unknown by get_job.
    """
    try:
        result = app._conn.start_job("freecad_ai_bridge.operations", "execute_batch",
                                 steps=[step.model_dump() for step in steps], atomic=atomic, preview=preview)
        return ContractResponse(status="success", data=result)
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def get_job(job_id: JobId) -> ContractResponse:
    """Read queued/running/succeeded/failed/cancelled/unknown state idempotently.

    Repeated reads never replay the mutation. Unknown means the current FreeCAD
    process has no record, so inspect document state before any retry.
    """
    try:
        result = app._conn.get_job(job_id)
        return ContractResponse(status="success", data=result, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def cancel_job(job_id: Annotated[JobId | None, Field(
        description="ID from start_batch_job; leave it out to cancel the call FreeCAD is working on now.")] = None) -> ContractResponse:
    """Cancel a job, or without job_id the call FreeCAD is working on (e.g. after execution_timeout).

    Queued work never starts. Running work stops only between steps: execute_batch steps (atomic batches roll back),
    collision checks and motion steps, parameter study runs, configuration exports and range checks; the answer is then
    cancel_requested and the job ends as cancelled. A single FreeCAD kernel call (boolean, recompute, mesh, export)
    cannot be interrupted: cancel_not_supported, or it finishes the step it is in.
    """
    try:
        result = app._conn.cancel_job(job_id)
        return ContractResponse(status="success", data=result, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def get_capabilities() -> ContractResponse:
    """Read FreeCAD build, bridge/host versions, feature flags and units (mm, deg).

    Reports document-global model coordinates and sketch-local XY geometry.
    Workbench presence is availability only, not proof of supported options.
    No document is activated, recomputed or mutated. Errors include
    transport_error or legacy_error when the bridge needs an update.
    """
    try:
        result = _call("freecad_ai_bridge.operations", "get_capabilities")
        result["contract_version"] = CONTRACT_VERSION  # the host builds the envelope, whatever addon is loaded
        result["mcp_server_version"] = _package_version("freecad-mcp-server")
        result["mcp_sdk_version"] = _package_version("mcp")
        result["host_toolsets"] = toolsets_report()
        reported = result.get("bridge_api_version")
        match = reported == EXPECTED_BRIDGE_API_VERSION
        result["compatibility"] = {
            "status": "match" if match else "mismatch",
            "host_expects_bridge_api_version": EXPECTED_BRIDGE_API_VERSION,
            "bridge_api_version": reported,
        }
        warnings = [] if match else [
            f"Host package expects bridge API {EXPECTED_BRIDGE_API_VERSION} but the FreeCAD addon reports "
            f"{reported}; update host and addon together and restart FreeCAD and the MCP client."]
        return ContractResponse(status="success", data=result, warnings=warnings)
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def resolve_reference(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S",
                                  description="Required internal document Name; no active-document fallback.")],
    obj_name: Annotated[str | None, Field(strict=True, min_length=1, pattern=r"\S",
                                         description="Internal object Name, not Label; omit to resolve document.")] = None,
) -> ContractResponse:
    """Resolve exact names without mutation, label search or document activation.

    Returns document/object references and type/label metadata only (no geometry).
    References are current name lookups, not persistent IDs across delete/reopen.
    Errors: document_not_found, object_not_found, invalid_arguments,
    transport_error, legacy_error. No automatic retries or guessed replacements.
    """
    try:
        result = _call("freecad_ai_bridge.operations", "resolve_reference", doc_name=doc_name, obj_name=obj_name)
        return ContractResponse(status="success", data=result, references=[result["reference"]])
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def connect(host: str = "127.0.0.1", port: int = 9875) -> ContractResponse:
    """Connect to a running FreeCAD instance with the AI Bridge addon.

    Must be called before using any other tools. FreeCAD must be running
    with the FreecadAIBridge addon loaded. A failed connection is transport_error.
    """
    if host == "127.0.0.1" and port == 9875:  # untouched defaults follow FREECAD_MCP_HOST / FREECAD_MCP_PORT
        host, port = default_endpoint()
    try:
        bearer_header()  # validate FREECAD_MCP_TOKEN (A3) before connecting; the message never shows the value
    except ValueError as error:
        return contract_failure(ConnectionError(f"Failed to connect to FreeCAD at {host}:{port}: {error}"))
    app._conn = FreeCADConnection(host=host, port=port)
    if app._conn.connect():
        return success({"freecad_version": app._conn.get_version(), "host": host, "port": port})
    elif app._conn.auth_failed:
        return contract_failure(ConnectionError(f"Failed to connect to FreeCAD at {host}:{port}: {AUTH_HINT}."))
    else:
        return contract_failure(ConnectionError(
            f"Failed to connect to FreeCAD at {host}:{port}. Is FreeCAD running with the AI Bridge addon? "
            f"Reason: {app._conn.failure}."))


@mcp.tool()
def get_status() -> ContractResponse:
    """Check connection status and get document state. Without a connection the call succeeds with connected=false."""
    if not app._conn.is_connected:
        return ContractResponse(status="success", data={"connected": False, "documents": {}, "active_document": None},
                                warnings=["Not connected to FreeCAD. Use 'connect' tool first."])
    state = app._conn.get_document_state()
    return success({"connected": True, **state})


@mcp.tool()
def get_console_log(
    max_entries: Annotated[int, Field(strict=True, ge=1, le=500, description="Maximum entries returned (the most recent matches).")] = 50,
    level: Annotated[Literal["all", "error", "warning", "info"], Field(
        description="Filter by inferred level; the Report view stores no level, so it is derived from keywords in the text.")] = "all",
    since_cursor: Annotated[int | None, Field(strict=True, ge=0, description=(
        "Only entries after this entry index; pass next_cursor of the previous call. If the Report view was cleared, "
        "cursor_reset is true and the read starts at 0."))] = None,
    since_time: Annotated[str | None, Field(pattern=r"^\d{2}:\d{2}:\d{2}$", description=(
        "Only entries at or after this local time of day HH:MM:SS (same day; the Report view has no date)."))] = None,
    contains: Annotated[str | None, Field(min_length=1, max_length=256, description="Case-insensitive text filter.")] = None,
) -> ContractResponse:
    """Read the tail of FreeCAD's Report view (errors, warnings, tracebacks) without executing anything.

    Read-only and bounded (entry text up to 2000 characters, about 24000 in total). It runs through the GUI executor, so a
    busy GUI thread delays the answer like every other tool. Entries carry index, time, inferred level and text; use
    next_cursor to read only new output. Errors: console_unavailable (no GUI or Report view), invalid_arguments.
    """
    try:
        result = _call("freecad_ai_bridge.view_ops", "get_console_log", max_entries=max_entries, level=level,
                       since_cursor=since_cursor, since_time=since_time, contains=contains)
        return ContractResponse(status="success", data=result, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def list_objects_page(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S",
                                  description="Explicit internal document Name, never Label or path.")],
    offset: Annotated[int, Field(strict=True, ge=0, description="Zero-based object offset in current document order.")] = 0,
    limit: Annotated[int, Field(strict=True, ge=1, le=256, description="Maximum objects returned in this page.")] = 100,
) -> ContractResponse:
    """Read a bounded object overview for one explicit document.

    Returns total and has_more. Object order is current document order and not a
    persistent identity; use internal names from the result for later calls.
    """
    try:
        result = _call("freecad_ai_bridge.operations", "list_objects_page",
                       doc_name=doc_name, offset=offset, limit=limit)
        return ContractResponse(status="success", data=result, references=[result["reference"]])
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def create_document(name: str = "Unnamed") -> ContractResponse:
    """Create a new FreeCAD document."""
    result = _call("freecad_ai_bridge.operations", "create_document", name=name)
    return success(result, result["name"])


@mcp.tool()
def open_document(path: str) -> ContractResponse:
    """Open a FreeCAD document from file."""
    result = _call("freecad_ai_bridge.operations", "open_document", path=path)
    return success(result, result["name"])


@mcp.tool()
def save_document(doc_name: InternalName,
                  path: Annotated[str | None, Field(description="Absolute .FCStd destination for Save As; omit to save to the document's own file.")] = None,
                  overwrite: Annotated[bool, Field(strict=True, description="Explicit permission to replace another existing file; saving to the document's own file needs none.")] = False) -> ContractResponse:
    """Save a document. Relative paths, non-.FCStd extensions, missing folders and foreign existing files are refused.

    Equivalent protections to save_document_safe.
    """
    result = _call("freecad_ai_bridge.operations", "save_document", name=doc_name, path=path, overwrite=overwrite)
    return success(result, result["name"])


@mcp.tool()
def close_document(doc_name: InternalName,
                   discard_changes: Annotated[bool, Field(strict=True, description="Explicit permission to discard unsaved changes.")] = False) -> ContractResponse:
    """Close a document. Unsaved changes and documents other documents link to are refused unless discarded (like close_document_safe)."""
    result = _call("freecad_ai_bridge.operations", "close_document", name=doc_name, discard_changes=discard_changes)
    return success(result)  # no reference: the document is no longer open


@mcp.tool()
def list_objects(doc_name: InternalName) -> ContractResponse:
    """List all objects in a document with their types and properties. Deprecated: prefer list_objects_page or inspect_document where loaded."""
    result = _call("freecad_ai_bridge.operations", "list_objects", doc_name=doc_name)
    return success({"objects": result}, doc_name)


@mcp.tool()
def inspect_object(doc_name: InternalName, obj_name: str) -> ContractResponse:
    """Get detailed information about a specific object (properties, shape info, etc.)."""
    result = _call("freecad_ai_bridge.operations", "inspect_object", obj_name=obj_name, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def delete_object(doc_name: InternalName, obj_name: str) -> ContractResponse:
    """Delete an object from the document."""
    result = _call("freecad_ai_bridge.operations", "delete_object", obj_name=obj_name, doc_name=doc_name)
    return success(result, doc_name)
GeometryKind = Annotated[Literal["face", "edge", "vertex"], Field(description="BRep subelement kind.")]


def _geometry_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.geometry_ops", function, **arguments)
        references = result.get("references", [result["reference"]] if "reference" in result else [])
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def list_subelements(doc_name: InternalName, obj_name: InternalName, kind: GeometryKind,
                     filters: Annotated[EdgeGeometryFilter | None, Field(description="AND-combined geometric filters; null lists all.")] = None,
                     tolerance: GeometryTolerance = 0.001, angular_tolerance: AngularTolerance = 0.001,
                     offset: Annotated[int, Field(strict=True, ge=0, description="Zero-based match offset; requery after any revision change.")] = 0,
                     limit: Annotated[int, Field(strict=True, ge=1, le=256, description="Maximum returned matches; total counts all matches, at most 10000 subelements scanned.")] = 100,
                     ) -> ContractResponse:
    """List filtered BRep faces/edges/vertices with global geometry and revision tokens, without recompute. geometry_not_ready requires explicit recompute."""
    return _geometry_call("list_subelements", doc_name=doc_name, obj_name=obj_name, kind=kind,
                          filters=filters.model_dump(exclude_none=True) if filters else None,
                          tolerance=tolerance, angular_tolerance=angular_tolerance, offset=offset, limit=limit)


@mcp.tool()
def select_subelement(doc_name: InternalName, obj_name: InternalName, kind: GeometryKind,
                      filters: Annotated[EdgeGeometryFilter | None, Field(description="AND-combined geometric filters requiring exactly one match.")] = None,
                      tolerance: GeometryTolerance = 0.001, angular_tolerance: AngularTolerance = 0.001) -> ContractResponse:
    """Select exactly one subelement without hard-coded indices. Errors selection_empty/selection_ambiguous; no guessed match."""
    return _geometry_call("select_subelement", doc_name=doc_name, obj_name=obj_name, kind=kind,
                          filters=filters.model_dump(exclude_none=True) if filters else None,
                          tolerance=tolerance, angular_tolerance=angular_tolerance)


@mcp.tool()
def resolve_subelement(selection: Annotated[SubelementSelection, Field(description="Complete selection returned by list/select_subelement.")]) -> ContractResponse:
    """Validate and inspect an issued selection. Document changes, Undo/Redo or reopen invalidate it: stale_selection; never remap."""
    return _geometry_call("resolve_subelement", selection=selection.model_dump())


class GeometryObjectReference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    document: InternalName
    object: InternalName


GeometryTarget = Annotated[SubelementSelection | GeometryObjectReference, Field(
    description="Whole object {document,object} at current state, or complete issued subelement selection with revision. Both targets must be in one document; global mm.")]


@mcp.tool()
def measure_distance(first: GeometryTarget, second: GeometryTarget) -> ContractResponse:
    """Minimum distance in mm between finite BReps, with up to 32 closest-point pairs in document-global coordinates. Stale selections fail."""
    return _geometry_call("measure_distance", first=first.model_dump(), second=second.model_dump())


@mcp.tool()
def measure_angle(first: GeometryTarget, second: GeometryTarget) -> ContractResponse:
    """Smallest unoriented angle (0..90 deg) between selected straight edges/planar faces, including line-plane. Others: unsupported_geometry."""
    return _geometry_call("measure_angle", first=first.model_dump(), second=second.model_dump())


@mcp.tool()
def get_mass_properties(doc_name: InternalName,
        obj_names: Annotated[list[InternalName], Field(min_length=1, max_length=50, description="Whole objects made of closed solids (parts, bodies, assemblies, links).")],
        density_kg_m3: Annotated[float | None, Field(gt=0, le=30000, allow_inf_nan=False, description="Default density in kg/m^3 (steel about 7850, aluminium 2700, PLA 1250); null = geometry only.")] = None,
        densities: Annotated[dict[InternalName, Annotated[float, Field(gt=0, le=30000, allow_inf_nan=False)]] | None, Field(
            description="Per-object density in kg/m^3 keyed by object Name; overrides the default.")] = None,
        combine: Annotated[bool, Field(strict=True, description="true: also give the total over all objects (mass, center of mass, inertia).")] = True) -> ContractResponse:
    """Volume, area, center of mass, mass and inertia (about the center of mass, global axes, kg*mm^2) of whole solid objects.

    Mass and inertia need a density; without one only the geometry is returned. Document-global mm. Read-only.
    Errors: object_not_found, unsupported_geometry (no closed solids), invalid_geometry, invalid_arguments. Not a strength assurance.
    """
    return _geometry_call("get_mass_properties", doc_name=doc_name, obj_names=obj_names, density_kg_m3=density_kg_m3,
                          densities=densities, combine=combine)


@mcp.tool()
def check_interference(first: GeometryTarget, second: GeometryTarget,
                       contact_tolerance: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False,
                           description="Distance <= this mm threshold is within contact tolerance; default 0.001 mm.")] = 0.001,
                       volume_tolerance: Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False,
                           description="Intersection volume > this mm^3 threshold is interference; default 1e-6 mm^3.")] = 0.000001) -> ContractResponse:
    """Static closed-solid collision check: distance, intersection volume and separated/contact/interference. Whole objects only; no motion/safety assurance."""
    return _geometry_call("check_interference", first=first.model_dump(), second=second.model_dump(),
                          contact_tolerance=contact_tolerance, volume_tolerance=volume_tolerance)


@mcp.tool()
def highlight_subelements(doc_name: InternalName,
                           selections: Annotated[list[SubelementSelection], Field(max_length=100,
                               description="Complete issued selections in this document; validate all before replacing its GUI selection. Empty clears only this document.")]) -> ContractResponse:
    """Mark revision-checked matches in the GUI without changing visibility or geometry. No document Undo entry; stale input preserves previous selection."""
    return _geometry_call("highlight_subelements", doc_name=doc_name, selections=[selection.model_dump() for selection in selections])


@mcp.tool()
def get_view_state(doc_name: InternalName,
                    obj_names: Annotated[list[InternalName], Field(max_length=256,
                        description="Objects whose visibility, RGB color and transparency to read; empty reads camera and selection only.")]) -> ContractResponse:
    """Read explicit document camera quaternion, GUI selection and appearance for restoration with existing set_visibility/color/transparency tools.

    An object with faces of different colours also lists them as face_colors."""
    return _geometry_call("get_view_state", doc_name=doc_name, obj_names=obj_names)


class SectionPlane(BaseModel):
    model_config = ConfigDict(extra="forbid")
    axis: Annotated[Literal["x", "y", "z"], Field(description="Global axis the cut plane is perpendicular to.")]
    offset: Annotated[float | None, Field(default=None, allow_inf_nan=False,
                                          description="Plane position on that axis in mm; null cuts through the middle.")]
    keep: Annotated[Literal["below", "above"] | None, Field(
        default=None, description="Half that stays (coordinate below/above offset); null shows the cut face to the camera.")]


@mcp.tool()
def capture_view(doc_name: InternalName,
                  width: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG width in pixels.")] = 800,
                  height: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG height in pixels.")] = 600,
                  view: Annotated[Literal["isometric", "front", "back", "top", "bottom", "left", "right"],
                                  Field(description="Explicit target document camera preset; fit all visible objects.")] = "isometric",
                  selections: Annotated[list[SubelementSelection] | None, Field(max_length=100,
                      description="Null preserves highlight; empty clears; otherwise validate and replace only this document's selection.")] = None,
                  direction: Annotated[list[Annotated[float, Field(allow_inf_nan=False)]] | None, Field(min_length=3, max_length=3,
                      description="Free viewing direction [x,y,z] the camera looks along; overrides view.")] = None,
                  objects: Annotated[list[InternalName] | None, Field(min_length=1, max_length=100,
                      description="Draw only these objects (hidden ones too); null draws the visible model. A CAM job or operation draws its toolpath "
                      "(green cutting, red rapid).")] = None,
                  section: Annotated[SectionPlane | None, Field(
                      description="Cut the model at an axis plane and colour the cut faces orange, to see the inside.")] = None,
                  page_name: Annotated[InternalName | None, Field(
                      description="Picture of this TechDraw page with frame and title block; use width about 1600. Height follows the paper.")] = None,
                  perspective: Annotated[bool, Field(strict=True, description="Perspective instead of parallel projection.")] = False,
                  edges: Annotated[bool, Field(strict=True, description="Draw the black edge lines; false shows the surfaces only.")] = True,
                  views: Annotated[list[Literal["isometric", "front", "back", "top", "bottom", "left", "right"]] | None, Field(
                      min_length=2, max_length=4, description="Two to four sides in one picture, row by row; replaces view.")] = None,
                  shading: Annotated[Literal["zebra", "curvature"] | None, Field(description=(
                      "Surface quality: zebra stripes (reflections, to judge how faces join) or curvature colours (red "
                      "concave, blue convex; scale in data.shading). One view, without section."))] = None
                  ) -> list[ContractResponse | Image]:
    """PNG of the 3D model or of a TechDraw page, plus the result envelope. Use it to check your work: section shows walls and holes
    inside, direction any viewing angle, objects isolates parts, page_name the drawing. No recompute; stale geometry fails.
    objects/section draw copies and leave the user's view alone; otherwise camera and highlight change."""
    try:
        result = _call("freecad_ai_bridge.geometry_ops", "capture_view", doc_name=doc_name, width=width, height=height,
                       view=view, selections=[selection.model_dump() for selection in selections] if selections is not None else None,
                       direction=direction, objects=objects, page_name=page_name,
                       section=section.model_dump() if section else None, views=views,
                       perspective=perspective or None, edges=None if edges else False, shading=shading)
        image = Image(data=base64.b64decode(result.pop("image_base64")), format="png")
        response = ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", []))
        return [response, image]
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return [contract_failure(error)]


def _document_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.document_ops", function, **arguments)
        references = result.get("references", [result["reference"]] if "reference" in result else [])
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def inspect_document(doc_name: InternalName) -> ContractResponse:
    """Read active/modified/file state, object states, Body Tips and container members without recompute."""
    return _document_call("inspect_document", doc_name=doc_name)


def _lint_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.lint_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def lint_document(doc_name: InternalName,
                  object_names: Annotated[list[InternalName] | None, Field(
                      min_length=1, max_length=500,
                      description="Check only these objects; omit to check the whole document.")] = None,
                  limit: Annotated[int, Field(strict=True, ge=1, le=1000,
                                              description="Maximum number of findings returned (counts stay complete).")] = 200
                  ) -> ContractResponse:
    """Read-only model quality check: invalid or touched objects, open or isolated sketch geometry, solver
    conflicts, under-constrained sketches, invalid/open/multi-solid shapes, empty Bodies, tip problems, parts that
    interpenetrate and parts that touch nothing.
    Returns severity-ranked findings with object references; nothing is modified."""
    return _lint_call("lint_document", doc_name=doc_name, object_names=object_names, limit=limit)


@mcp.tool()
def compare_document_state(doc_name: InternalName,
                           path: Annotated[str, Field(min_length=1, pattern=r"\S", description="Absolute path to an existing .FCStd file (read as an archive, never opened as a document).")],
                           object_names: Annotated[list[InternalName] | None, Field(
                               min_length=1, max_length=500,
                               description="Compare only these objects; omit to compare every object with geometry.")] = None,
                           relative_tolerance: Annotated[float, Field(strict=True, ge=0, le=1, allow_inf_nan=False,
                               description="Relative tolerance for volume, area and mass; default 1e-6.")] = 1e-6,
                           length_tolerance_mm: Annotated[float, Field(strict=True, ge=0, le=1e6, allow_inf_nan=False,
                               description="Absolute tolerance in mm for bounding box and center of mass; default 1e-4.")] = 1e-4,
                           density_kg_m3: Annotated[float | None, Field(gt=0, le=30000, allow_inf_nan=False,
                               description="Optional density; also compares mass (kg).")] = None,
                           limit: Annotated[int, Field(strict=True, ge=1, le=1000,
                               description="Maximum number of differences and object entries returned (counts stay complete).")] = 200
                           ) -> ContractResponse:
    """Regression check: compare the shapes stored in a .FCStd file with the current state of an open document.

    Per object: type, shape type, volume, area, (optional mass), bounding box, center of mass and solid/face/edge
    counts, plus objects only in the file or only in the document. Differences carry stored value, current value,
    delta and tolerance; `matches` is true only without differences. Read-only: no recompute, no document is opened,
    nothing is written; touched objects (stale shapes) are listed in `touched_objects`. Document-global mm, mm^2, mm^3.
    Errors: document_not_found, object_not_found, invalid_arguments (bad path, non-FCStd, oversized archive).
    """
    return _lint_call("compare_document_state", doc_name=doc_name, path=path, object_names=object_names,
                      relative_tolerance=relative_tolerance, length_tolerance_mm=length_tolerance_mm,
                      density_kg_m3=density_kg_m3, limit=limit)


@mcp.tool()
def activate_document(doc_name: InternalName) -> ContractResponse:
    """Activate an explicitly named open document. Rejects foreign pending transactions."""
    return _document_call("activate_document", doc_name=doc_name)


@mcp.tool()
def recompute_document(doc_name: InternalName) -> ContractResponse:
    """Recompute and reject invalid object states with recompute_failed and transaction rollback."""
    return _document_call("recompute_document", doc_name=doc_name)


@mcp.tool()
def save_document_safe(doc_name: InternalName, path: Annotated[str | None, Field(
    description="Absolute .FCStd destination; omit to save to the document's existing path.")] = None,
    overwrite: Annotated[bool, Field(strict=True, description="Explicit permission to overwrite an existing file, including ordinary Save.")] = False,
) -> ContractResponse:
    """Save with file_exists protection. Files are outside Undo/rollback; failed writes report possible artifact path."""
    return _document_call("save_document_safe", doc_name=doc_name, path=path, overwrite=overwrite)


@mcp.tool()
def close_document_safe(doc_name: InternalName, discard_changes: Annotated[bool, Field(
    strict=True, description="Explicit permission to discard unsaved changes; dependent documents must be closed first.")] = False,
) -> ContractResponse:
    """Close with unsaved_changes/dependency_conflict protection. Never discards a foreign transaction."""
    return _document_call("close_document_safe", doc_name=doc_name, discard_changes=discard_changes)


@mcp.tool()
def create_container(doc_name: InternalName, name: InternalName,
                     kind: Annotated[Literal["group", "body"], Field(description="group: App::DocumentObjectGroup; body: PartDesign::Body.")] = "group") -> ContractResponse:
    """Create a document group or PartDesign Body and return its actual internal Name."""
    return _document_call("create_container", doc_name=doc_name, name=name, kind=kind)


@mcp.tool()
def set_container_members(doc_name: InternalName, obj_name: InternalName,
                          members: Annotated[list[InternalName], Field(max_length=100,
                              description="Complete ordered member Names in the same document; empty removes all. No duplicate/cyclic membership.")]) -> ContractResponse:
    """Group/ungroup or replace Body members. Body members are sketches/PartDesign features; preserve or clear Tip first."""
    return _document_call("set_container_members", doc_name=doc_name, obj_name=obj_name, members=members)


@mcp.tool()
def set_body_tip(doc_name: InternalName, obj_name: InternalName, tip_name: InternalName | None = None) -> ContractResponse:
    """Set Body Tip to one of its PartDesign features; null clears Tip. Invalid membership is rejected."""
    return _document_call("set_body_tip", doc_name=doc_name, obj_name=obj_name, tip_name=tip_name)


@mcp.tool()
def get_properties(doc_name: InternalName, obj_name: InternalName,
                   properties: Annotated[list[InternalName] | None, Field(max_length=256,
                       description="Selected property Names; omit for metadata of all properties (max 256).")] = None) -> ContractResponse:
    """Read property type, writable/status, unit, enum choices and typed value. Unknown types return supported=false/value=null."""
    return _document_call("get_properties", doc_name=doc_name, obj_name=obj_name, properties=properties)


@mcp.tool()
def set_properties(doc_name: InternalName, obj_name: InternalName,
                   values: Annotated[dict[str, Any], Field(min_length=1, max_length=100, description=(
                       "Property/value map. Scalars retain JSON types; Quantity={value:number,unit:string}; Vector=[x,y,z] mm; "
                       "Placement={position:[x,y,z] mm,quaternion:[x,y,z,w]} parent-local, unit norm; Link={document,object} or null; "
                       "LinkSub={reference:{document,object},subelements:[Face1]} or null; list properties contain those values. "
                       "Read-only, managed, expression-driven and unsupported types rejected; lists max 256. "
                       "Errors: property_read_only, invalid_enum, invalid_unit, invalid_reference, dependency_cycle, recompute_failed."))]) -> ContractResponse:
    """Atomically edit typed properties and recompute with one Undo entry; no generic methods or string coercion."""
    return _document_call("set_properties", doc_name=doc_name, obj_name=obj_name, values=values)


class PropertyAssignment(BaseModel):
    """Values for one object in set_properties_bulk."""

    model_config = ConfigDict(extra="forbid", strict=True)
    obj_name: InternalName
    values: Annotated[dict[str, Any], Field(min_length=1, max_length=100, description="Property/value map as in set_properties.")]


@mcp.tool()
def set_properties_bulk(
    doc_name: InternalName,
    items: Annotated[list[PropertyAssignment], Field(min_length=1, max_length=100, description=(
        "1..100 entries {obj_name, values}; obj_name unique; at most 500 values in total. Values follow set_properties "
        "(Quantity={value,unit}, Vector, Placement, Link, ...)."))],
) -> ContractResponse:
    """Set properties on several objects of one document atomically with one recompute and one Undo entry.

    Every entry is validated first; any rejection (property_read_only, invalid_enum, invalid_unit, expression_driven, ...) leaves all objects unchanged.
    """
    return _document_call("set_properties_bulk", doc_name=doc_name, items=[item.model_dump() for item in items])


StudyValue = Annotated[int | float | str, Field(description="A number or a string with unit such as '20 mm'.")]


class StudyParameter(BaseModel):
    """One parameter of a study: a Spreadsheet cell/alias or an object property with the values to try."""

    model_config = ConfigDict(extra="forbid", strict=True)
    object: InternalName
    property: Annotated[str | None, Field(default=None, min_length=1, max_length=128, description="Object property (not for Spreadsheets).")] = None
    cell: Annotated[str | None, Field(default=None, pattern=r"^[A-Z]{1,2}[1-9][0-9]{0,4}$", description="Spreadsheet cell such as B2.")] = None
    alias: Annotated[str | None, Field(default=None, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", description="Spreadsheet alias (alternative to cell).")] = None
    values: Annotated[list[StudyValue], Field(min_length=1, max_length=200, description="Values to try (numbers or strings with unit).")]
    label: Annotated[str | None, Field(default=None, min_length=1, max_length=96, description="Result column name; default Object.property or Sheet.alias.")] = None

    def payload(self):
        return {key: value for key, value in self.model_dump().items() if value is not None}


StudyMetric = Literal["volume_mm3", "area_mm2", "bbox_x_mm", "bbox_y_mm", "bbox_z_mm",
                      "center_of_mass_x_mm", "center_of_mass_y_mm", "center_of_mass_z_mm", "mass_kg", "interference_volume_mm3"]


class StudyOutput(BaseModel):
    """One result quantity: a shape metric or a numeric object property."""

    model_config = ConfigDict(extra="forbid", strict=True)
    object: InternalName
    metric: Annotated[StudyMetric | None, Field(default=None, description="Shape metric in global mm (solids needed for volume/center of mass).")] = None
    property: Annotated[str | None, Field(default=None, min_length=1, max_length=128, description="Numeric property (Quantity values are read in their base unit).")] = None
    density_kg_m3: Annotated[float | None, Field(default=None, gt=0, le=30000, description="Density in kg/m^3; required for metric mass_kg.")] = None
    other_object: Annotated[str | None, Field(default=None, min_length=1, pattern=r"\S", description="Second object Name; required for metric interference_volume_mm3 (static overlap of object with it).")] = None
    label: Annotated[str | None, Field(default=None, min_length=1, max_length=96, description="Result column name.")] = None

    def payload(self):
        return {key: value for key, value in self.model_dump().items() if value is not None}


@mcp.tool()
def run_parameter_study(
    doc_name: InternalName,
    parameters: Annotated[list[StudyParameter], Field(min_length=1, max_length=8, description="1..8 parameters, each with a values list.")],
    outputs: Annotated[list[StudyOutput], Field(min_length=1, max_length=24, description="1..24 result quantities read after every run.")],
    mode: Annotated[Literal["grid", "zip"], Field(description="grid = all combinations; zip = element-wise (equal-length lists).")] = "grid",
    max_runs: Annotated[int, Field(strict=True, ge=1, le=200, description="Upper limit of runs; more combinations fail with limit_exceeded.")] = 100,
    apply_run: Annotated[int | None, Field(strict=True, ge=0, description="Keep the parameter values of this run index afterwards (own undoable step); null = restore.")] = None,
) -> ContractResponse:
    """Parametric study / variants: set parameter values, recompute, read result quantities, repeat; the document is restored afterwards.

    Each run assigns the values (typed, like set_properties / set_spreadsheet_cells), recomputes, validates and reads the outputs; a
    failing run is reported in run.error and does not stop the study. The study runs in a rolled-back transaction; `baseline` holds the
    results before the first run and `restored` confirms the rollback. Errors: limit_exceeded, property_not_found, invalid_alias,
    transaction_conflict, invalid_arguments.
    """
    return _document_call("run_parameter_study", doc_name=doc_name, parameters=[item.payload() for item in parameters],
                          outputs=[item.payload() for item in outputs], mode=mode, max_runs=max_runs, apply_run=apply_run)


PropertyType = Literal["string", "bool", "integer", "float", "enumeration"]


class PropertyDefinition(BaseModel):
    """One custom property to create; values are assigned afterwards with set_properties."""

    model_config = ConfigDict(extra="forbid", strict=True)
    name: Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=128,
                               description="Property Name: letters, digits, underscore; must not start with a digit.")]
    type: Annotated[PropertyType, Field(description="Value type; float has no unit (use plain numbers).")]
    group: Annotated[str, Field(min_length=1, max_length=128, pattern=r"\S",
                                description="Property group shown in the editor.")] = "Custom"
    doc: Annotated[str, Field(max_length=1024, description="Tooltip text.")] = ""
    choices: Annotated[list[Annotated[str, Field(min_length=1, max_length=256)]] | None, Field(
        min_length=1, max_length=64, description="Required unique choices for enumeration; invalid for other types.")] = None


@mcp.tool()
def add_properties(
    doc_name: InternalName, obj_name: InternalName,
    properties: Annotated[list[PropertyDefinition] | None, Field(
        min_length=1, max_length=32,
        description="Custom property definitions (name, type string|bool|integer|float|enumeration, optional group, doc, choices).")] = None,
    preset: Annotated[Literal["procurement"] | None, Field(
        description=("Standard property set 'procurement' in group Procurement: PartNumber, Manufacturer, Description, Material, "
                     "Supplier, SupplierURL, UnitCost (float), Currency, DatasheetURL, ProcurementStatus (enumeration). "
                     "Names the object already has are skipped and reported. Give properties and/or preset."))] = None,
) -> ContractResponse:
    """Create typed custom properties (no values yet; assign them with set_properties) in one atomic, undoable step.

    Errors: property_exists, invalid_arguments, recompute_failed. Used for BOM columns such as .PartNumber.
    """
    return _document_call("add_properties", doc_name=doc_name, obj_name=obj_name,
                          properties=[item.model_dump(exclude_none=True) for item in properties] if properties is not None else None,
                          preset=preset)


@mcp.tool()
def remove_properties(
    doc_name: InternalName, obj_name: InternalName,
    names: Annotated[list[InternalName], Field(min_length=1, max_length=32,
        description="Names of custom properties (string|bool|integer|float|enumeration) to remove; all-or-nothing.")],
) -> ContractResponse:
    """Remove custom properties; built-in, managed, read-only, expression-bound and other types are rejected (property_not_removable).

    Undo restores them with their values.
    """
    return _document_call("remove_properties", doc_name=doc_name, obj_name=obj_name, names=names)


VarSetVariableType = Literal["string", "bool", "integer", "float", "enumeration", "length", "angle", "area", "volume"]


class VarSetVariable(BaseModel):
    """One VarSet variable; value is optional (FreeCAD default: 0, empty or first choice)."""

    model_config = ConfigDict(extra="forbid", strict=True)
    name: Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=128,
                               description="Variable Name used in expressions (VarSetName.Name).")]
    type: Annotated[VarSetVariableType, Field(description="string|bool|integer|float|enumeration, or a quantity type: length (mm), angle (deg), area (mm^2), volume (mm^3).")]
    value: Annotated[float | int | bool | str | None, Field(
        description="Initial value: JSON number for float/integer/length/angle/area/volume, true/false for bool, text for string/enumeration choice.")] = None
    unit: Annotated[str | None, Field(min_length=1, max_length=32, description=(
        "Unit of a quantity value, e.g. mm, in, deg, rad; default is the base unit of the type. Only for length, angle, area and volume."))] = None
    group: Annotated[str, Field(min_length=1, max_length=128, pattern=r"\S", description="Property group; default Variables.")] = "Variables"
    doc: Annotated[str, Field(max_length=1024, description="Tooltip text.")] = ""
    choices: Annotated[list[Annotated[str, Field(min_length=1, max_length=256)]] | None, Field(
        min_length=1, max_length=64, description="Required unique choices for enumeration; invalid for other types.")] = None


@mcp.tool()
def create_varset(
    doc_name: InternalName,
    name: Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=128,
                               description="Internal Name of the new App::VarSet (must be unused).")] = "Variables",
    variables: Annotated[list[VarSetVariable] | None, Field(
        min_length=1, max_length=64, description="Initial typed variables with optional values and units.")] = None,
) -> ContractResponse:
    """Create an App::VarSet (FreeCAD 1.1 design-variable container) with typed variables in one undoable step.

    Bind other objects to a variable with set_expression, e.g. property Length to 'Variables.Width * 2'. Change values later with
    edit_varset, read them with inspect_varset. Errors: object_exists, property_exists, invalid_unit, invalid_arguments, recompute_failed.
    """
    return _document_call("create_varset", doc_name=doc_name, name=name,
                          variables=[item.model_dump(exclude_none=True) for item in variables] if variables is not None else None)


@mcp.tool()
def edit_varset(
    doc_name: InternalName, varset_name: InternalName,
    add: Annotated[list[VarSetVariable] | None, Field(min_length=1, max_length=64, description="New variables (name must not exist).")] = None,
    set_values: Annotated[dict[str, float | int | bool | str | dict[str, Any]] | None, Field(
        max_length=64, description=("Map variable name -> new value. Quantity variables take a number in the base unit or "
                                    "{\"value\": 2, \"unit\": \"in\"}. Variables driven by an expression are rejected (expression_driven)."))] = None,
    remove: Annotated[list[InternalName] | None, Field(
        min_length=1, max_length=64, description="Variables to delete; refused while any expression references them (dependency_conflict).")] = None,
) -> ContractResponse:
    """Add, change and remove VarSet variables atomically (order: add, set_values, remove) and recompute dependents.

    All inputs are validated before the first change; one Undo reverts the whole call. Errors: property_not_found, property_exists,
    expression_driven, dependency_conflict, invalid_unit, invalid_enum, invalid_arguments, recompute_failed.
    """
    return _document_call("edit_varset", doc_name=doc_name, varset_name=varset_name,
                          add=[item.model_dump(exclude_none=True) for item in add] if add is not None else None,
                          set_values=set_values, remove=remove)


@mcp.tool()
def inspect_varset(doc_name: InternalName, varset_name: Annotated[str | None, Field(
        min_length=1, pattern=r"\S", description="VarSet Name; omit to list every VarSet in the document.")] = None) -> ContractResponse:
    """Read VarSet variables (type, unit, value, own expression) and the expressions of other objects that use each variable.

    No mutation. used_by lists up to 64 consumers per variable (object, property, expression) plus used_by_count.
    """
    return _document_call("inspect_varset", doc_name=doc_name, varset_name=varset_name)


@mcp.tool()
def get_expressions(doc_name: InternalName, obj_name: InternalName) -> ContractResponse:
    """Read native property paths and Expressions without evaluating Python or mutating the document."""
    return _document_call("get_expressions", doc_name=doc_name, obj_name=obj_name)


@mcp.tool()
def set_expression(doc_name: InternalName, obj_name: InternalName, property_name: InternalName,
                   expression: Annotated[str | None, Field(max_length=4096, description=(
                       "Native arithmetic expression with units and same-document object/cell/alias references; + - * / ^ and parentheses. "
                       "No function calls, scripts or external-document expressions. Null removes expression. "
                       "Invalid references, cycles and failed recomputes cause invalid_expression and rollback."))] = None) -> ContractResponse:
    """Set/remove a native property Expression, recompute and roll back on failure. Property paths may include components/indexes."""
    return _document_call("set_expression", doc_name=doc_name, obj_name=obj_name, property_name=property_name, expression=expression)


@mcp.tool()
def create_spreadsheet(doc_name: InternalName, name: InternalName = "Parameters") -> ContractResponse:
    """Create a native Spreadsheet parameter sheet and return its actual internal Name."""
    return _document_call("create_spreadsheet", doc_name=doc_name, name=name)


@mcp.tool()
def read_spreadsheet(doc_name: InternalName, obj_name: InternalName,
                     cell_range: Annotated[str, Field(description="Uppercase cell or ordered rectangular range, e.g. A1:B4; A1..ZZ99999, at most 256 cells.")]) -> ContractResponse:
    """Read raw cell contents, evaluated values and aliases. No recompute or mutation."""
    return _document_call("read_spreadsheet", doc_name=doc_name, obj_name=obj_name, cell_range=cell_range)


@mcp.tool()
def set_spreadsheet_cells(doc_name: InternalName, obj_name: InternalName,
                          cells: Annotated[dict[str, str | None], Field(min_length=1, max_length=256,
                              description="Cell/content map (A1..ZZ99999). String is raw native content (max 4096 chars), leading = arithmetic formula; null clears. Units explicit in strings.")]) -> ContractResponse:
    """Atomically set/clear spreadsheet cells and recompute dependents. Invalid formulas/references/cycles roll back all cells."""
    return _document_call("set_spreadsheet_cells", doc_name=doc_name, obj_name=obj_name, cells=cells)


@mcp.tool()
def set_spreadsheet_alias(doc_name: InternalName, obj_name: InternalName,
                          cell: Annotated[str, Field(description="Uppercase cell A1..ZZ99999.")],
                          alias: Annotated[str | None, Field(description="Unique identifier, not a cell address; null removes the alias.")] = None) -> ContractResponse:
    """Set/remove a Spreadsheet alias. Duplicates and invalid dependent expressions are rejected with rollback."""
    return _document_call("set_spreadsheet_alias", doc_name=doc_name, obj_name=obj_name, cell=cell, alias=alias)


@mcp.tool()
def rename_object(doc_name: InternalName, obj_name: InternalName,
                   label: Annotated[str, Field(strict=True, min_length=1, max_length=256, description="New display Label; internal Name remains unchanged.")]) -> ContractResponse:
    """Rename the display Label without invalidating Name-based references."""
    return _document_call("rename_object", doc_name=doc_name, obj_name=obj_name, label=label)


@mcp.tool()
def get_dependencies(doc_name: InternalName, obj_name: InternalName) -> ContractResponse:
    """Read direct dependencies/dependents and transitive affected objects, including external references. Not a geometry simulation."""
    return _document_call("get_dependencies", doc_name=doc_name, obj_name=obj_name)


@mcp.tool()
def copy_object(doc_name: InternalName, obj_name: InternalName) -> ContractResponse:
    """Recursively copy a native object and its inputs in the same document; reject retained source references. Returns all created Names."""
    return _document_call("copy_object", doc_name=doc_name, obj_name=obj_name)


@mcp.tool()
def create_link(doc_name: InternalName, name: InternalName, source_document: InternalName,
                source_object: InternalName) -> ContractResponse:
    """Create App::Link to an explicit source in this or another document. For external links save both documents first; source changes propagate."""
    return _document_call("create_link", doc_name=doc_name, name=name, source_document=source_document, source_object=source_object)


@mcp.tool()
def preview_delete(doc_name: InternalName,
                    obj_names: Annotated[list[InternalName], Field(min_length=1, max_length=100, description="Root object Names; preview includes dependents and owned container contents.")],
                    features_only: Annotated[bool, Field(description="Only these PartDesign features leave their Body, which "
                                                         "re-links the ones after them; blockers lists what still uses them.")] = False) -> ContractResponse:
    """Read complete deletion set and required confirmation without mutation. External dependents block deletion."""
    return _document_call("preview_delete", doc_name=doc_name, obj_names=obj_names, features_only=features_only)


@mcp.tool()
def delete_objects(doc_name: InternalName,
                    obj_names: Annotated[list[InternalName], Field(min_length=1, max_length=100, description="Root object Names from preview.")],
                    confirmed_objects: Annotated[list[InternalName], Field(description="Every Name in the current preview confirmation, without duplicates. Revalidated immediately before mutation.")],
                    features_only: Annotated[bool, Field(description="As in preview_delete: delete single PartDesign features "
                                                         "and keep the rest of the Body.")] = False) -> ContractResponse:
    """Delete exactly the confirmed dependency/ownership closure in one transaction. Changed confirmation or external references fail safely."""
    return _document_call("delete_objects", doc_name=doc_name, obj_names=obj_names, confirmed_objects=confirmed_objects,
                          features_only=features_only)


@mcp.tool()
def create_sketch(doc_name: InternalName, name: str = "Sketch", plane: str = "XY", offset: float = 0.0,
                  body_name: str = None, z_up: bool = False) -> ContractResponse:
    """Create a new sketch on a plane (XY, XZ, or YZ).

    Local axes by default: XY (x=+X, y=+Y, normal +Z), XZ (x=+X, y=-Z, normal +Y), YZ (x=-Z, y=+Y, normal +X).
    z_up=true orients XZ and YZ like FreeCAD's origin planes: XZ (x=+X, y=+Z, normal -Y), YZ (x=+Y, y=+Z, normal +X).
    offset is always along the positive global axis; a pad goes along the sketch normal.

    If body_name is specified, attaches the sketch to that PartDesign Body.
    Returns the sketch name and constraint status.
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "create_sketch",
                   name=name, plane=plane, offset=offset, body_name=body_name, doc_name=doc_name, z_up=z_up)
    return _created(result, doc_name)


# =============================================================================
# Transform
# =============================================================================


@mcp.tool()
def set_placement(doc_name: InternalName, obj_name: str, x: float = None, y: float = None, z: float = None,
                  rx: float = None, ry: float = None, rz: float = None) -> ContractResponse:
    """Set position and X/Y/Z rotations in degrees, applied X then Y then Z. Omitted values keep the current ones."""
    result = _call("freecad_ai_bridge.part_ops", "set_placement",
                   obj_name=obj_name, x=x, y=y, z=z, rx=rx, ry=ry, rz=rz, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def move_object(doc_name: InternalName, obj_name: str, dx: float = 0, dy: float = 0, dz: float = 0) -> ContractResponse:
    """Move an object by a relative offset."""
    result = _call("freecad_ai_bridge.part_ops", "move_object",
                   obj_name=obj_name, dx=dx, dy=dy, dz=dz, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def rotate_object(doc_name: InternalName, obj_name: str, axis_x: float = 0, axis_y: float = 0,
                  axis_z: float = 1, angle: float = 0) -> ContractResponse:
    """Rotate an object about its own placement origin around a nonzero parent-frame axis; angle in degrees.

    The rotation is applied after the existing rotation; the object position (Placement.Base) is unchanged.
    """
    result = _call("freecad_ai_bridge.part_ops", "rotate_object",
                   obj_name=obj_name, axis_x=axis_x, axis_y=axis_y,
                   axis_z=axis_z, angle=angle, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def scale_object(doc_name: InternalName, obj_name: str, factor: Annotated[float, Field(gt=0, le=1e6)], name: str = None) -> ContractResponse:
    """Scale an object uniformly about the global origin (creates an independent static shape copy); 0 < factor <= 1e6."""
    result = _call("freecad_ai_bridge.part_ops", "scale_object",
                   obj_name=obj_name, factor=factor, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def mirror_object(doc_name: InternalName, obj_name: str, plane: str = "XY", name: str = None) -> ContractResponse:
    """Mirror an object across a global coordinate plane through the origin (XY, XZ, or YZ, case-insensitive; parametric)."""
    result = _call("freecad_ai_bridge.part_ops", "mirror_object",
                   obj_name=obj_name, plane=plane, name=name, doc_name=doc_name)
    return _created(result, doc_name)
DraftVector = Annotated[list[DraftNumber], Field(min_length=3, max_length=3,
    description="XYZ vector; element points are local mm, position/array center are document-global mm; axis is dimensionless.")]
DraftSize = Annotated[DraftNumber, Field(gt=0, description="Positive length in mm.")]


@mcp.tool()
def procurement_check_bom(
    doc_name: BomDoc, bom_name: BomName,
    required: Annotated[list[str] | None, Field(min_length=1, max_length=32, description=(
        "Property Names that must exist as BOM columns '.<Name>' and be nonempty in every row; default PartNumber and Material."))] = None,
    refresh: Annotated[bool, Field(strict=True, description="Update the stored BOM from the model first (outside the undo history).")] = True,
    missing_markers: Annotated[list[str] | None, Field(min_length=1, max_length=32, description=(
        "Extra texts that count as 'property missing' besides empty, 'N/A' and 'Keine Angaben' (FreeCAD fills them in for a "
        "property a part lacks, localized)."))] = None,
) -> ContractResponse:
    """Check a BOM: missing columns/values, duplicate part numbers, quantity <= 0 or not a number, rows without any property value.

    Findings only (codes column_missing, missing_value, duplicate_part_number, invalid_quantity, empty_entry); nothing is repaired.
    """
    return _assembly_call("check_bom", doc_name=doc_name, bom_name=bom_name, required=required, refresh=refresh,
                          missing_markers=missing_markers)


@mcp.tool()
def procurement_summarize_bom(
    doc_name: BomDoc, bom_name: BomName,
    value_columns: Annotated[list[str] | None, Field(min_length=1, max_length=8, description=(
        "Numeric BOM columns whose Quantity-weighted sum is formed, e.g. ['.UnitCost', '.Mass']; default ['.UnitCost']."))] = None,
    group_by: Annotated[str | None, Field(min_length=1, description="Optional column to group totals by, e.g. '.Currency'.")] = None,
    refresh: Annotated[bool, Field(strict=True, description="Update the stored BOM from the model first (outside the undo history).")] = True,
) -> ContractResponse:
    """Sum Quantity x value per column (and per group). No unit/currency conversion; mass needs a numeric mass column, it is not derived from volume.

    Rows with an empty or non-numeric value are skipped and listed. Errors: column_missing, empty_bom.
    """
    return _assembly_call("summarize_bom", doc_name=doc_name, bom_name=bom_name, value_columns=value_columns,
                          group_by=group_by, refresh=refresh)


@mcp.tool()
def procurement_bom_to_spreadsheet(
    doc_name: BomDoc, bom_name: BomName,
    sheet_name: Annotated[str, Field(strict=True, min_length=1, max_length=128, description="Spreadsheet object Name to create.")] = "BOMSheet",
    overwrite: Annotated[bool, Field(strict=True, description="Replace an existing Spreadsheet of that Name (the object is recreated); refused with dependency_conflict if something references it.")] = False,
    refresh: Annotated[bool, Field(strict=True, description="Update the stored BOM from the model first (outside the undo history).")] = True,
) -> ContractResponse:
    """Copy the BOM into a Spreadsheet (header in row 1, at most 20000 cells); a static copy, one undoable step.

    Errors: object_exists, dependency_conflict, invalid_arguments (name is not a Spreadsheet), limit_exceeded, transaction_conflict.
    """
    return _assembly_call("bom_to_spreadsheet", doc_name=doc_name, bom_name=bom_name, sheet_name=sheet_name,
                          overwrite=overwrite, refresh=refresh)


# =============================================================================
# View & Visualization
# =============================================================================


ViewDirection = Literal["isometric", "front", "back", "top", "bottom", "left", "right"]


@mcp.tool()
def screenshot(doc_name: InternalName, width: Annotated[int, Field(strict=True, ge=1, le=4096, description="Image width in pixels.", json_schema_extra={"x-unit": "px"})] = 800,
               height: Annotated[int, Field(strict=True, ge=1, le=4096, description="Image height in pixels.", json_schema_extra={"x-unit": "px"})] = 600,
               view: Annotated[ViewDirection | None, Field(description="Optional camera preset; it stays set after the capture.")] = None) -> list[ContractResponse | Image]:
    """Capture the 3D view of a document as PNG after fitting all objects (1..4096 pixels per side). Deprecated: prefer capture_view.

    Larger sizes are refused because the offscreen buffer can crash FreeCAD. Requires the GUI and a 3D view.
    The envelope (width, height, format) comes first, then the image.
    """
    result = _call("freecad_ai_bridge.view_ops", "get_screenshot",
                   width=width, height=height, view=view, doc_name=doc_name)
    image = Image(data=base64.b64decode(result.pop("image_base64")), format="png")
    return [success(result, doc_name), image]


@mcp.tool()
def set_view(doc_name: InternalName, direction: ViewDirection) -> ContractResponse:
    """Set the 3D view direction of a document (lowercase names)."""
    result = _call("freecad_ai_bridge.view_ops", "set_view", direction=direction, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def fit_view(doc_name: InternalName) -> ContractResponse:
    """Zoom to fit all objects in the 3D view of a document."""
    result = _call("freecad_ai_bridge.view_ops", "fit_all", doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def set_visibility(doc_name: InternalName, obj_name: str, visible: bool) -> ContractResponse:
    """Show or hide an object."""
    result = _call("freecad_ai_bridge.view_ops", "set_visibility",
                   obj_name=obj_name, visible=visible, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def set_color(doc_name: InternalName, obj_name: str, r: float, g: float, b: float,
              faces: Annotated[list[str] | None, Field(min_length=1, max_length=500,
                  description="Colour only these faces (Face1, Face2, ... from list_subelements); omit for the whole object.")] = None
              ) -> ContractResponse:
    """Set object or face color (RGB values 0.0-1.0)."""
    result = _call("freecad_ai_bridge.view_ops", "set_color",
                   obj_name=obj_name, r=r, g=g, b=b, doc_name=doc_name, faces=faces)
    return success(result, doc_name, obj_name)


@mcp.tool()
def set_transparency(doc_name: InternalName, obj_name: str, transparency: int) -> ContractResponse:
    """Set object transparency (0=opaque, 100=fully transparent)."""
    result = _call("freecad_ai_bridge.view_ops", "set_transparency",
                   obj_name=obj_name, transparency=transparency, doc_name=doc_name)
    return success(result, doc_name, obj_name)


# =============================================================================
# Export / Import
# =============================================================================


@mcp.tool()
def export_step(doc_name: InternalName, path: str, obj_names: list = None) -> ContractResponse:
    """Export to STEP format (industry standard). Deprecated: prefer exchange_export where loaded."""
    result = _call("freecad_ai_bridge.view_ops", "export_step",
                   path=path, obj_names=obj_names, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def export_stl(doc_name: InternalName, path: str, obj_names: list = None) -> ContractResponse:
    """Export to STL format (for 3D printing). Deprecated: prefer exchange_export where loaded."""
    result = _call("freecad_ai_bridge.view_ops", "export_stl",
                   path=path, obj_names=obj_names, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def import_step(doc_name: InternalName, path: str) -> ContractResponse:
    """Import a STEP file. Deprecated: prefer exchange_import where loaded."""
    result = _call("freecad_ai_bridge.view_ops", "import_step",
                   path=path, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def import_stl(doc_name: InternalName, path: str) -> ContractResponse:
    """Import an STL file. Deprecated: prefer exchange_import where loaded."""
    result = _call("freecad_ai_bridge.view_ops", "import_stl",
                   path=path, doc_name=doc_name)
    return success(result, doc_name)


# =============================================================================
# Measurement & Utilities
# =============================================================================


@mcp.tool()
def measure(doc_name: InternalName, obj_name: str) -> ContractResponse:
    """Measure an object: volume, area, bounding box, center of mass. Deprecated: prefer get_mass_properties where loaded."""
    result = _call("freecad_ai_bridge.view_ops", "measure_object",
                   obj_name=obj_name, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def undo(doc_name: InternalName,
         set_checkpoint: Annotated[str | None, Field(min_length=1, max_length=64,
             description="Remember the present state under this name; nothing is undone.")] = None,
         to_checkpoint: Annotated[str | None, Field(min_length=1, max_length=64,
             description="Undo back to the state remembered under this name.")] = None) -> ContractResponse:
    """Undo the last operation. Expressions of re-created objects are reconnected (rebound_expressions).

    Checkpoints: set_checkpoint before a risky series of changes, to_checkpoint to go back to it (within FreeCAD's undo depth).
    """
    result = _call("freecad_ai_bridge.view_ops", "undo", doc_name=doc_name, set_checkpoint=set_checkpoint,
                   to_checkpoint=to_checkpoint)
    return success(result, doc_name)


@mcp.tool()
def redo(doc_name: InternalName) -> ContractResponse:
    """Redo the last undone operation. Expressions of re-created objects are reconnected (rebound_expressions)."""
    result = _call("freecad_ai_bridge.view_ops", "redo", doc_name=doc_name)
    return success(result, doc_name)


# =============================================================================
# Fallback: Execute Python
# =============================================================================


@mcp.tool()
def execute_python(code: str) -> ContractResponse:
    """Developer mode only and disabled by default: do not call it, use the structured tools (execute_batch for several steps).

    Executes Python in FreeCAD only if the user started FreeCAD with FREECAD_MCP_ALLOW_RAW_PYTHON=1.

    The code runs in FreeCAD's Python environment with access to all modules.
    Set a variable named 'result' to return data.

    Example: "import Part; result = Part.makeBox(10,10,10).Volume"
    """
    result = app._conn.execute(code)
    return success({"result": result})


@mcp.tool()
def export_obj(doc_name: InternalName, path: str, obj_names: list = None) -> ContractResponse:
    """Export selected objects, or visible final objects, as a Wavefront OBJ mesh. Deprecated: prefer exchange_export where loaded."""
    return success(_call("freecad_ai_bridge.view_ops", "export_obj",
                        path=path, obj_names=obj_names, doc_name=doc_name), doc_name)


# --- Coordination (A2; opt-in toolset "coordination"): advisory per-document claims between agents sharing one FreeCAD ---


def _coordination_call(function: str, *arguments) -> ContractResponse:
    try:
        result = getattr(app._conn, function)(*arguments)
        references = [{"document": lock["document"]} for lock in result.get("locks", [])] or (
            [{"document": result["document"]}] if "document" in result else [])
        return ContractResponse(status="success", data=result, references=references)
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def claim_document(
    doc_name: InternalName,
    ttl_seconds: Annotated[int, Field(strict=True, ge=1, le=14400,
                                      description="Claim lifetime in seconds; repeating the call by the same agent extends it. No heartbeat: an agent that vanishes holds the claim until it expires.")] = 900,
) -> ContractResponse:
    """Claim a document so other agents cannot change it (they may still read). Needs the bridge started with FREECAD_MCP_LOCKS=1.

    Another agent's live claim is document_locked (owner, since, expires_at in the references). Documents nobody claimed stay writable by everyone.
    Locks are advisory protection against accidents, not security, and are lost when FreeCAD restarts.
    """
    return _coordination_call("claim_document", doc_name, ttl_seconds)


@mcp.tool()
def release_document(doc_name: InternalName) -> ContractResponse:
    """Release this agent's claim on a document. Releasing a document nobody holds reports released=false; another agent's claim is document_locked."""
    return _coordination_call("release_document", doc_name)


@mcp.tool()
def get_document_locks() -> ContractResponse:
    """List live document claims (document, owner agent ID, since, expires_at). Needs FREECAD_MCP_LOCKS=1 in the bridge, else locks_disabled."""
    return _coordination_call("get_document_locks")


@mcp.tool()
def get_activity_log(
    limit: Annotated[int, Field(strict=True, ge=1, le=500, description="Newest entries to return (the bridge keeps the last 500).")] = 50,
    agent: Annotated[str | None, Field(description="Only entries of this agent ID (FREECAD_MCP_AGENT_ID of the MCP server); omit for all.")] = None,
) -> ContractResponse:
    """Read who changed what: recent changing calls (time, agent ID, operation, documents, status ok/error code/queued, job_id), oldest first.

    Reads are not logged. The log is in memory of the FreeCAD process (lost on restart); an agent ID is a label, not proof of identity.
    Refused foreign writes appear with status document_locked.
    """
    try:
        result = app._conn.get_activity_log(limit, agent or "")
        return ContractResponse(status="success", data=result)
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


# --- Search mode (opt-in "search"): a short list, everything else found and called on demand ---


@mcp.tool()
def find_tools(
    query: Annotated[str, Field(min_length=2, max_length=200, description="Words describing the task (English or German), or an exact tool name.")],
    limit: Annotated[int, Field(strict=True, ge=1, le=20, description="Number of matches with schema.")] = 5,
) -> ContractResponse:
    """Search the tools that are not listed: returns name, description and input schema of the best matches. Run one with call_tool."""
    matches, more = match_tools(mcp.offered_tools(), query, limit)
    return ContractResponse(status="success", data={"tools": [{"name": tool.name, "description": tool.description, "input_schema": tool.parameters}
                              for tool in matches], "more": more})


@mcp.tool()
def call_tool(
    name: Annotated[str, Field(min_length=1, max_length=64, description="Tool name from find_tools.")],
    arguments: Annotated[dict | None, Field(description="Arguments as the input schema of that tool says.")] = None,
) -> ContractResponse:
    """Run a tool that find_tools reported. Tools that delete or overwrite data are listed themselves and are not run through this."""
    raise AssertionError("SchemaMCP.call_tool forwards this call")


# --- MCP prompts and resources (no FreeCAD access; static workflow guidance) ---

_WORKFLOW_GUIDES = {
    "modeling": (
        "Modeling workflow with structured tools only (no execute_python):\n"
        "1. create_document, then get_capabilities to see versions and enabled toolsets.\n"
        "2. Sketch: create_sketch, then sketch_add_profile for standard shapes, else sketch_add_* and sketch_constrain_*; sketch_info must report 0 degrees of freedom.\n"
        "3. Solid: partdesign_body, partdesign_pad/pocket/hole/fillet ... or Part tools (part_box, boolean_*).\n"
        "4. Check: get_mass_properties (volume, mass with density), part_validate, check_interference.\n"
        "5. Change a dimension later with set_properties / set_spreadsheet_cells; run_parameter_study compares variants without keeping them.\n"
        "6. Save with save_document_safe; export with exchange_export / export_step.\n"
        "Every mutating call is one undoable step; failed calls leave the document unchanged."),
    "assembly": (
        "Assembly workflow:\n"
        "1. assembly_create, assembly_add_component for each part (source document/object), assembly_set_grounded for the base part.\n"
        "2. assembly_create_joint (fixed/revolute/cylindrical/slider/ball) with revision-checked subelement references; assembly_inspect shows degrees of freedom.\n"
        "3. assembly_check_collisions; assembly_create_exploded_view (radial/axis/manual) for a static exploded snapshot.\n"
        "4. assembly_create_bom + assembly_get_bom/assembly_export_bom for the parts list."),
    "drawing": (
        "Technical drawing workflow:\n"
        "1. techdraw_list_templates, techdraw_create_page.\n"
        "2. techdraw_create_projection_group (or techdraw_create_view); sections/details with techdraw_create_section/techdraw_create_detail.\n"
        "3. techdraw_create_dimension, techdraw_create_annotation; with an assembly add techdraw_create_bom_table and techdraw_create_balloons.\n"
        "4. After model changes: techdraw_update_page, techdraw_update_bom_annotations; output with techdraw_export_page (PDF/SVG).\n"
        "A view of assembly_create_exploded_view works as balloon source."),
}

_ERROR_GUIDE = (
    "Every tool returns the same envelope (contract_version, status, data, references, warnings, error). A failed call sets isError and "
    "status 'error' with a machine-readable error.code (for example object_not_found, invalid_arguments, "
    "invalid_reference, unsupported_geometry, recompute_failed, transaction_conflict, limit_exceeded) and a state field "
    "('unchanged' / 'rolled_back' / 'unknown'). After state 'unknown' (for example a timeout) re-read the document before repeating "
    "a mutating call; never blindly duplicate it.")


SkillName = Literal["modeling", "changing", "checking", "design", "parametric", "drawing", "mechanisms", "sheetmetal", "printing",
                    "standard-parts", "gears", "enclosure", "import-repair", "cam", "fem", "bim", "reporting", "freeform", "lettering",
                    "motion-study", "drawing-review", "tolerancing", "weldment", "assembly-instructions", "laser-cutting",
                    "milling-design", "screw-joints", "manufacturing-handover", "scan-rebuild", "machine-elements", "woodworking",
                    "steelwork"]


def _skill_parts(name: str) -> tuple[str, str]:
    """(description, text without front matter) of a shipped skill."""
    text = (files("freecad_mcp") / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
    _, header, body = text.split("---", 2)
    description = next(line.split(":", 1)[1].strip() for line in header.splitlines() if line.startswith("description:"))
    return description, body.strip()


def _skill(name: str) -> str:
    return _skill_parts(name)[1]


@mcp.tool()
def get_skill(
    name: Annotated[SkillName | None, Field(description="Skill to read; omit to list all skills with their use.")] = None,
) -> ContractResponse:
    """How-to guides for this server: steps, checks and known traps for modeling, sheet metal, drawings, assemblies, 3D printing,
    parameters, gears, enclosures, CAM, FEM, BIM and more. Read the matching one before a larger task."""
    if name is None:
        data = {"skills": [{"name": item, "description": _skill_parts(item)[0]} for item in get_args(SkillName)]}
    else:
        data = {"name": name, "text": _skill(name)}
    return ContractResponse(status="success", data=data)


@mcp.prompt()
def freecad_workflow(topic: SkillName | Literal["assembly"] = "modeling") -> str:
    """Step-by-step workflow: one of the shipped skills (see the get_skill tool) or the short assembly overview."""
    return _WORKFLOW_GUIDES[topic] if topic == "assembly" else _skill(topic)


@mcp.prompt()
def review_model(doc_name: str, obj_name: str) -> str:
    """Prompt to check one object: validity, mass properties, interference and open sketches."""
    return (f"Review object '{obj_name}' in document '{doc_name}' using the structured tools only: inspect_object, part_validate, "
            f"get_mass_properties (ask for the material density if it is unknown), check_interference against its neighbours, "
            f"and report problems with the exact tool results. Do not modify the document.")


@mcp.resource("freecad://guide/workflows")
def workflows_resource() -> str:
    """Workflow guides for modeling, assembly and drawing."""
    return "\n\n".join(f"## {key}\n{text}" for key, text in _WORKFLOW_GUIDES.items())


@mcp.resource("freecad://guide/errors")
def errors_resource() -> str:
    """How tool errors, error codes and transaction states are reported."""
    return _ERROR_GUIDE


@mcp.resource("freecad://guide/toolsets")
def toolsets_resource() -> str:
    """Toolset names, which are enabled in this server process and which are opt-in."""
    return json.dumps({**toolsets_report(),
                       "hint": "Set FREECAD_MCP_TOOLSETS (for example basic, or all,bim,fem,cam) before starting the MCP server."})


def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
