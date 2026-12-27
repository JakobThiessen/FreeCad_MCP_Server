"""FreeCAD MCP Server - Main entry point.

Exposes FreeCAD functionality as MCP tools for Claude and other AI assistants.
Uses MCPServer (mcp SDK 2.x) with stdio transport.
"""

import base64
import json
import xmlrpc.client
from importlib.metadata import PackageNotFoundError, version
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import Image
from pydantic import BaseModel, ConfigDict, Field, model_validator

from freecad_mcp.connection import AUTH_HINT, FreeCADConnection, FreeCADRemoteError, bearer_header, default_endpoint
from freecad_mcp.contracts import CONTRACT_VERSION, ContractError, ContractResponse, contract_failure, success
from freecad_mcp.schema import SchemaMCP, enabled_toolsets, reduced_toolsets_notice, toolsets_report


_BATCH_OPERATIONS = ("part_box", "part_cylinder", "part_sphere", "part_cone", "part_torus",
                     "move_object", "set_placement", "boolean_cut", "part_fillet", "part_chamfer", "delete_object",
                     "sketch_add_profile", "partdesign_body", "create_sketch", "partdesign_pad", "partdesign_pocket",
                     "partdesign_revolution", "partdesign_groove", "partdesign_hole", "create_varset", "partdesign_datum",
                     "partdesign_linear_pattern", "partdesign_polar_pattern", "partdesign_mirrored",
                     "partdesign_multi_transform", "partdesign_loft", "partdesign_subtractive_loft",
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


JobId = Annotated[str, Field(strict=True, min_length=36, max_length=36,
                             pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
                             description="Opaque process-local job ID returned by start_batch_job.")]


class PartDesignTransformStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    type: Literal["linear", "polar", "mirrored"] = Field(description="Transformation type.")
    direction: Literal["X", "Y", "Z"] | None = Field(default=None, description="Body-origin axis for linear.")
    direction_name: str | None = Field(default=None, description="Optional datum-axis Name for linear.")
    length: float | None = Field(default=None, gt=0, description="Linear distance between first and last copy in mm.")
    axis: Literal["X", "Y", "Z"] | None = Field(default=None, description="Body-origin axis for polar.")
    axis_name: str | None = Field(default=None, description="Optional datum-axis Name for polar.")
    angle: float | None = Field(default=None, gt=0, le=360, description="Polar total angle in degrees.")
    plane: Literal["XY", "XZ", "YZ"] | None = Field(default=None, description="Body-origin plane for mirrored.")
    plane_name: str | None = Field(default=None, description="Optional datum-plane Name for mirrored.")
    occurrences: int | None = Field(default=None, ge=2, le=100, description="Linear/polar count including original, 2..100.")

    @model_validator(mode="after")
    def _fields_match_type(self):
        fields = {"linear": ({"length", "occurrences"}, {"direction", "direction_name"}),
                  "polar": ({"angle", "occurrences"}, {"axis", "axis_name"}),
                  "mirrored": (set(), {"plane", "plane_name"})}
        required, optional = fields[self.type]
        given = {name for name in ("direction", "direction_name", "length", "axis", "axis_name", "angle",
                                   "plane", "plane_name", "occurrences") if getattr(self, name) is not None}
        missing = sorted(required - given)
        foreign = sorted(given - required - optional)
        if missing:
            raise ValueError(f"{self.type} transformation requires {', '.join(missing)}")
        if foreign:
            raise ValueError(f"{self.type} transformation does not accept {', '.join(foreign)}")
        pair = sorted(optional)
        if len(optional) == 2 and all(name in given for name in pair):
            raise ValueError(f"{self.type} transformation takes either {pair[0]} or {pair[1]}, not both")
        return self


Vector3 = Annotated[list[float], Field(min_length=3, max_length=3, description="Exactly three finite values.")]


InternalName = Annotated[str, Field(strict=True, min_length=1, pattern=r"\S",
                                    description="Explicit internal Name; no Label or active-document fallback.")]


def _package_version(package: str) -> str:
    try:
        return version(package)
    except PackageNotFoundError:
        return "unknown"

# Bridge API version this host package was released with (must equal contracts.BRIDGE_API_VERSION)
EXPECTED_BRIDGE_API_VERSION = "1.0.0"

# Initialize MCP server
mcp = SchemaMCP("FreeCAD AI Server", version=_package_version("freecad-mcp-server"),
                instructions=reduced_toolsets_notice())

# Global connection instance
_conn = FreeCADConnection()


def _call(module: str, function: str, **kwargs) -> Any:
    """Helper to call a function in FreeCAD via RPC."""
    # Remove None values to use defaults on the FreeCAD side
    kwargs = {k: v for k, v in kwargs.items() if v is not None}
    try:
        return _conn.call_function(module, function, **kwargs)
    except FreeCADRemoteError as error:
        if error.code == "rpc_not_allowed":
            # A structured tool name that the loaded addon does not allow usually means an older addon (12d B7).
            raise FreeCADRemoteError(
                f"{str(error).removeprefix('FreeCAD error: ')} (the loaded FreeCAD addon may be older than this host "
                f"package, which expects bridge API {EXPECTED_BRIDGE_API_VERSION}; call get_capabilities, update host and "
                "addon together and restart FreeCAD)", code=error.code, details=error.details) from error
        raise


def _created(data: dict, doc_name: str) -> ContractResponse:
    """Success of a tool whose result names the object it created or changed."""
    return success(data, doc_name, data["name"])


# =============================================================================
# Connection & Document Tools
# =============================================================================


@mcp.tool()
def execute_batch(
    steps: Annotated[list[BatchStep], Field(min_length=1, max_length=100,
                                           description="Ordered 1..100 steps, max 65536 UTF-8 JSON bytes. All validated before mutation.")],
    atomic: Annotated[bool, Field(strict=True, description="True: one existing document, one Undo record and rollback. False: multiple documents, stop on first error.")] = True,
    preview: Annotated[bool, Field(strict=True, description="Validate and describe effects without executing geometry or mutating documents.")] = False,
) -> ContractResponse:
    """Execute or preview allowlisted CAD operations with explicit document ownership.

    A complete PartDesign part fits in one batch: create_varset, partdesign_body, create_sketch (body_name {'$ref': body step}),
    sketch_add_profile, then pad, pocket, revolution, groove, hole or loft (sketch_name or items of sketch_names {'$ref': sketch step})
    and patterns (feature_name or items of feature_names {'$ref': feature step}; axis_name, direction_name, plane_name {'$ref': datum
    step}). partdesign_fillet and partdesign_chamfer take base_name {'$ref': feature step} and edge_filter, evaluated when the step
    runs. No face or edge selections in these steps.

    Atomic batches use one existing document and one Undo record. Nonatomic
    batches may span documents, stop at first error and retain earlier successes.
    Preview never executes geometry. Results report each step as planned,
    succeeded, failed, rolled_back, unknown or not_executed; inspect status.
    Deletion accepts only unreferenced leaf objects. No persistent preview token,
    retries, distributed transaction, file rollback or guaranteed kernel cancel.
    Errors: invalid_batch, transaction_conflict, dependency_conflict and reference/
    kernel/transport errors. A timeout means unknown outcome, never automatic retry.
    """
    try:
        result = _call("freecad_ai_bridge.operations", "execute_batch",
                       steps=[step.model_dump() for step in steps], atomic=atomic, preview=preview)
        success = result["status"] in {"succeeded", "preview"}
        return ContractResponse(status="success" if success else "error", data=result,
                                references=[reference for step in result["steps"] for reference in step.get("references", [])],
                                warnings=result.get("warnings", []), error=None if success else ContractError(
                                    **result["error"]))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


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
        result = _conn.start_job("freecad_ai_bridge.operations", "execute_batch",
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
        result = _conn.get_job(job_id)
        return ContractResponse(status="success", data=result, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def cancel_job(job_id: JobId) -> ContractResponse:
    """Cancel queued work; running FreeCAD kernel work reports cancel_not_supported."""
    try:
        result = _conn.cancel_job(job_id)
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
    global _conn
    if host == "127.0.0.1" and port == 9875:  # untouched defaults follow FREECAD_MCP_HOST / FREECAD_MCP_PORT
        host, port = default_endpoint()
    try:
        bearer_header()  # validate FREECAD_MCP_TOKEN (A3) before connecting; the message never shows the value
    except ValueError as error:
        return contract_failure(ConnectionError(f"Failed to connect to FreeCAD at {host}:{port}: {error}"))
    _conn = FreeCADConnection(host=host, port=port)
    if _conn.connect():
        return success({"freecad_version": _conn.get_version(), "host": host, "port": port})
    elif _conn.auth_failed:
        return contract_failure(ConnectionError(f"Failed to connect to FreeCAD at {host}:{port}: {AUTH_HINT}."))
    else:
        return contract_failure(ConnectionError(
            f"Failed to connect to FreeCAD at {host}:{port}. Is FreeCAD running with the AI Bridge addon?"))


@mcp.tool()
def get_status() -> ContractResponse:
    """Check connection status and get document state. Without a connection the call succeeds with connected=false."""
    if not _conn.is_connected:
        return ContractResponse(status="success", data={"connected": False, "documents": {}, "active_document": None},
                                warnings=["Not connected to FreeCAD. Use 'connect' tool first."])
    state = _conn.get_document_state()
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
    """List all objects in a document with their types and properties."""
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


# =============================================================================
# Sketcher - Geometry Tools
# =============================================================================


CoordinateVector = Annotated[list[Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)]],
                             Field(min_length=3, max_length=3, description="XYZ in document-global mm; directions dimensionless.")]
GeometryKind = Annotated[Literal["face", "edge", "vertex"], Field(description="BRep subelement kind.")]
GeometryTolerance = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False,
    description="Absolute tolerance in mm (position/radius/length/BBox) or mm^2 (area).", json_schema_extra={"x-unit": "mm"})]
AngularTolerance = Annotated[float, Field(strict=True, ge=0, le=180, allow_inf_nan=False,
    description="Angular tolerance in degrees; normals oriented, axes unoriented.", json_schema_extra={"x-unit": "deg"})]


class GeometryRange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    min: float | None = Field(default=None, ge=0, allow_inf_nan=False, description="Inclusive lower bound; at least one bound required.")
    max: float | None = Field(default=None, ge=0, allow_inf_nan=False, description="Inclusive upper bound in mm or mm^2 for area.")


class GeometryBounds(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    min: CoordinateVector
    max: CoordinateVector


class GeometryFilter(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    geometry_type: Literal["plane", "cylinder", "cone", "sphere", "torus", "bspline_surface", "line", "circle",
                           "ellipse", "bspline_curve", "bezier_curve", "vertex", "other"] | None = None
    position: CoordinateVector | None = Field(default=None, description="Center of mass (vertex: point) in document-global mm.")
    bbox: GeometryBounds | None = Field(default=None, description="Require the entire subelement bounding box inside these bounds in mm.")
    normal: CoordinateVector | None = Field(default=None, description="Oriented outward planar normal; nonplanar faces do not match.")
    axis: CoordinateVector | None = Field(default=None, description="Unoriented analytic axis or straight-edge tangent; nonzero vector.")
    radius: GeometryRange | None = Field(default=None, description="Analytic circle/cylinder/sphere radius in mm, absent for other geometry.")
    area: GeometryRange | None = Field(default=None, description="Face area range in mm^2.")
    length: GeometryRange | None = Field(default=None, description="Edge length range in mm.")


class EdgeGeometryFilter(GeometryFilter):
    convexity: Literal["convex", "concave"] | None = Field(default=None, description=(
        "Edges only: convex = outer edge, concave = inner edge. Seams and tangent transitions never match."))
    on_face: GeometryFilter | None = Field(default=None, description=(
        "Edges only: edge bounds the one face matching these face filters (selection_ambiguous if several match)."))


class EdgeFilter(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    filters: EdgeGeometryFilter = Field(description="AND-combined edge filters in document-global mm; seams and tangent transitions never match.")
    expected_count: int = Field(ge=1, le=256, description="Required number of matching edges; any other number changes nothing (selection_count_mismatch lists the matches).")
    tolerance: GeometryTolerance = 0.001
    angular_tolerance: AngularTolerance = 0.001


class SubelementSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    document: InternalName
    object: InternalName
    revision: str = Field(min_length=1, description="Opaque session/document revision returned by a geometry query; never manufacture it.")
    subelement: str = Field(pattern=r"^(Face|Edge|Vertex)[1-9][0-9]*$", description="Exact returned subelement name; valid only at the returned revision.")


def _geometry_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.geometry_ops", function, **arguments)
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
    """Read explicit document camera quaternion, GUI selection and appearance for restoration with existing set_visibility/color/transparency tools."""
    return _geometry_call("get_view_state", doc_name=doc_name, obj_names=obj_names)


@mcp.tool()
def capture_view(doc_name: InternalName,
                  width: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG width in pixels.")] = 800,
                  height: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG height in pixels.")] = 600,
                  view: Annotated[Literal["isometric", "front", "back", "top", "bottom", "left", "right"],
                                  Field(description="Explicit target document camera preset; fit all visible objects.")] = "isometric",
                  selections: Annotated[list[SubelementSelection] | None, Field(max_length=100,
                      description="Null preserves highlight; empty clears; otherwise validate and replace only this document's selection.")] = None) -> list[ContractResponse | Image]:
    """Return the envelope with metadata plus a native MCP PNG image. No recompute; stale/dirty geometry fails. Camera/highlight are GUI-only changes."""
    try:
        result = _call("freecad_ai_bridge.geometry_ops", "capture_view", doc_name=doc_name, width=width, height=height,
                       view=view, selections=[selection.model_dump() for selection in selections] if selections is not None else None)
        image = Image(data=base64.b64decode(result.pop("image_base64")), format="png")
        response = ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", []))
        return [response, image]
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return [contract_failure(error)]


def _document_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.document_ops", function, **arguments)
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
        result = _conn.call_function("freecad_ai_bridge.lint_ops", function, **arguments)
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
    conflicts, under-constrained sketches, invalid/open/multi-solid shapes, empty Bodies and tip problems.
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
                      "center_of_mass_x_mm", "center_of_mass_y_mm", "center_of_mass_z_mm"]


class StudyOutput(BaseModel):
    """One result quantity: a shape metric or a numeric object property."""

    model_config = ConfigDict(extra="forbid", strict=True)
    object: InternalName
    metric: Annotated[StudyMetric | None, Field(default=None, description="Shape metric in global mm (solids needed for volume/center of mass).")] = None
    property: Annotated[str | None, Field(default=None, min_length=1, max_length=128, description="Numeric property (Quantity values are read in their base unit).")] = None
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
                    obj_names: Annotated[list[InternalName], Field(min_length=1, max_length=100, description="Root object Names; preview includes dependents and owned container contents.")]) -> ContractResponse:
    """Read complete deletion set and required confirmation without mutation. External dependents block deletion."""
    return _document_call("preview_delete", doc_name=doc_name, obj_names=obj_names)


@mcp.tool()
def delete_objects(doc_name: InternalName,
                    obj_names: Annotated[list[InternalName], Field(min_length=1, max_length=100, description="Root object Names from preview.")],
                    confirmed_objects: Annotated[list[InternalName], Field(description="Every Name in the current preview confirmation, without duplicates. Revalidated immediately before mutation.")]) -> ContractResponse:
    """Delete exactly the confirmed dependency/ownership closure in one transaction. Changed confirmation or external references fail safely."""
    return _document_call("delete_objects", doc_name=doc_name, obj_names=obj_names, confirmed_objects=confirmed_objects)


@mcp.tool()
def create_sketch(doc_name: InternalName, name: str = "Sketch", plane: str = "XY", offset: float = 0.0,
                  body_name: str = None) -> ContractResponse:
    """Create a new sketch on a plane (XY, XZ, or YZ).

    If body_name is specified, attaches the sketch to that PartDesign Body.
    Returns the sketch name and constraint status.
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "create_sketch",
                   name=name, plane=plane, offset=offset, body_name=body_name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def sketch_add_line(doc_name: InternalName, sketch_name: str, x1: float, y1: float, x2: float, y2: float,
                    construction: bool = False) -> ContractResponse:
    """Add a line segment to a sketch. Returns geometry index."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_line",
                   sketch_name=sketch_name, x1=x1, y1=y1, x2=x2, y2=y2,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_rectangle(doc_name: InternalName, sketch_name: str, x1: float, y1: float, x2: float, y2: float,
                         construction: bool = False) -> ContractResponse:
    """Add a rectangle to a sketch (4 lines with coincident + H/V constraints).

    (x1,y1) is bottom-left, (x2,y2) is top-right corner.
    Returns geometry indices of the 4 lines.
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "add_rectangle",
                   sketch_name=sketch_name, x1=x1, y1=y1, x2=x2, y2=y2,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_circle(doc_name: InternalName, sketch_name: str, cx: float, cy: float, radius: float,
                      construction: bool = False) -> ContractResponse:
    """Add a circle with radius > 0 to a sketch. Returns geometry index."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_circle",
                   sketch_name=sketch_name, cx=cx, cy=cy, radius=radius,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_arc(doc_name: InternalName, sketch_name: str, cx: float, cy: float, radius: float,
                   start_angle: float, end_angle: float,
                   construction: bool = False) -> ContractResponse:
    """Add a counterclockwise arc to a sketch. Angles in radians; radius > 0 and 0 < end_angle - start_angle < 2*pi."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_arc",
                   sketch_name=sketch_name, cx=cx, cy=cy, radius=radius,
                   start_angle=start_angle, end_angle=end_angle,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_ellipse(doc_name: InternalName, sketch_name: str, cx: float, cy: float,
                       major_radius: float, minor_radius: float,
                       angle: float = 0.0, construction: bool = False) -> ContractResponse:
    """Add an ellipse to a sketch; major_radius > minor_radius > 0, major-axis angle in radians."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_ellipse",
                   sketch_name=sketch_name, cx=cx, cy=cy,
                   major_radius=major_radius, minor_radius=minor_radius,
                   angle=angle, construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_bspline(doc_name: InternalName, sketch_name: str, points: list,
                       construction: bool = False) -> ContractResponse:
    """Add an interpolating B-spline through >=2 points; consecutive points must differ.

    Args:
        points: List of [x, y] coordinate pairs, e.g. [[0,0], [5,10], [10,0]]
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "add_bspline",
                   sketch_name=sketch_name, points=points,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_point(doc_name: InternalName, sketch_name: str, x: float, y: float,
                     construction: bool = False) -> ContractResponse:
    """Add a point to a sketch."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_point",
                   sketch_name=sketch_name, x=x, y=y,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_polygon(doc_name: InternalName, sketch_name: str, points: list, close: bool = True,
                       construction: bool = False) -> ContractResponse:
    """Add a polygon (connected lines) to a sketch.

    Args:
        points: List of [x, y] coordinate pairs
        close: If True, connect last point back to first
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "add_polygon",
                   sketch_name=sketch_name, points=points, close=close,
                   construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_slot(doc_name: InternalName, sketch_name: str, x1: float, y1: float, x2: float, y2: float,
                    radius: float, construction: bool = False) -> ContractResponse:
    """Add a slot (two parallel lines connected by semicircles) to a sketch."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_slot",
                   sketch_name=sketch_name, x1=x1, y1=y1, x2=x2, y2=y2,
                   radius=radius, construction=construction, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


class ProfileExpression(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expression: Annotated[str, Field(min_length=1, max_length=4096, description=(
        "Arithmetic expression as in set_expression, e.g. 'Params.PlateWidth / 2'. The dimension stays bound to it. "
        "Variable names that are units or constants (W, A, mm, pi) do not work."))]


ProfileLength = Annotated[Annotated[float, Field(gt=0, allow_inf_nan=False)] | ProfileExpression, Field(
    description="Length in mm > 0, or {expression} evaluating to a length.", json_schema_extra={"x-unit": "mm"})]
ProfileAngle = Annotated[Annotated[float, Field(ge=-360, le=360, allow_inf_nan=False)] | ProfileExpression, Field(
    description="Angle in degrees, counterclockwise from sketch-local +X, or {expression}.", json_schema_extra={"x-unit": "deg"})]
ProfileCoordinate = Annotated[float, Field(allow_inf_nan=False)] | ProfileExpression


class SketchProfileBase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    position: Annotated[list[ProfileCoordinate], Field(min_length=2, max_length=2, json_schema_extra={"x-unit": "mm"}, description=(
        "Sketch-local [x, y] of the profile center (rectangle with anchor corner: lower-left corner). "
        "A fixed 0 is placed on the axis without a dimension; other values become <name>_X/<name>_Y."))] = [0, 0]


class RectangleProfile(SketchProfileBase):
    kind: Literal["rectangle"]
    width: ProfileLength
    height: ProfileLength
    corner_radius: Annotated[ProfileLength | None, Field(description="Optional; smaller than half of the shorter side.")] = None
    anchor: Annotated[Literal["center", "corner"], Field(description="What position means: center or lower-left corner.")] = "center"


class SlotProfile(SketchProfileBase):
    kind: Literal["slot"]
    center_distance: Annotated[ProfileLength, Field(description="Distance of the two arc centers in mm; total length = center_distance + width.")]
    width: ProfileLength
    angle: ProfileAngle = 0


class CircleProfile(SketchProfileBase):
    kind: Literal["circle"]
    diameter: ProfileLength


class HoleGridProfile(SketchProfileBase):
    kind: Literal["hole_grid"]
    count_x: Annotated[int, Field(ge=1, le=100, description="Columns; at most 100 holes in total.")]
    count_y: Annotated[int, Field(ge=1, le=100, description="Rows; at most 100 holes in total.")]
    pitch_x: Annotated[ProfileLength | None, Field(description="Center distance in X; required exactly when count_x > 1.")] = None
    pitch_y: Annotated[ProfileLength | None, Field(description="Center distance in Y; required exactly when count_y > 1.")] = None
    hole_diameter: ProfileLength


class BoltCircleProfile(SketchProfileBase):
    kind: Literal["bolt_circle"]
    count: Annotated[int, Field(ge=2, le=100)]
    pitch_diameter: Annotated[ProfileLength, Field(description="Diameter of the circle through the hole centers in mm.")]
    hole_diameter: ProfileLength
    start_angle: Annotated[ProfileAngle, Field(description="Direction of the first hole in degrees from sketch-local +X.")] = 0


class PolygonProfile(SketchProfileBase):
    kind: Literal["polygon"]
    sides: Annotated[int, Field(ge=3, le=64)]
    circumdiameter: Annotated[ProfileLength | None, Field(description="Diameter through the corners; give this or across_flats.")] = None
    across_flats: Annotated[ProfileLength | None, Field(description=(
        "Diameter of the inscribed circle (wrench size for even side counts); give this or circumdiameter."))] = None
    angle: Annotated[ProfileAngle, Field(description="Direction of the first corner in degrees from sketch-local +X.")] = 0


SketchProfile = Annotated[RectangleProfile | SlotProfile | CircleProfile | HoleGridProfile | BoltCircleProfile | PolygonProfile, Field(
    discriminator="kind", description="Profile definition selected by kind.")]


@mcp.tool()
def sketch_add_profile(
    doc_name: InternalName, sketch_name: InternalName,
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$", max_length=64, description=(
        "Prefix of the constraint names, e.g. Base -> Base_Width; unique within the sketch."))],
    profile: SketchProfile,
    construction: Annotated[bool, Field(strict=True, description="True makes the outline construction geometry too.")] = False,
) -> ContractResponse:
    """Add one complete profile to an existing sketch: no added degrees of freedom, named dimensions, optional variable binding.

    Preferred over sketch_add_* plus sketch_constrain_* for these shapes. Change a dimension later through its bound variable,
    set_expression on Constraints.<name>_<Dimension>, or sketch_set_constraint_value with the returned constraint_index.
    One Undo removes the whole profile. Holes are not checked against an outline. Errors: invalid_expression, precondition_failed
    (name already used, sketch already over-constrained), limit_exceeded, recompute_failed.
    """
    try:
        result = _conn.call_function("freecad_ai_bridge.sketcher_ops", "add_profile", doc_name=doc_name, sketch_name=sketch_name,
                                     name=name, profile=profile.model_dump(exclude_none=True), construction=construction)
        return ContractResponse(status="success", data=result, references=result["references"], warnings=result["warnings"])
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def sketch_move_point(doc_name: InternalName, sketch_name: str, geo_idx: int, point_idx: int,
                      x: float, y: float) -> ContractResponse:
    """Move a geometry point to an absolute sketch-local XY position in mm."""
    result = _call("freecad_ai_bridge.sketcher_ops", "move_geometry_point",
                   sketch_name=sketch_name, geo_idx=geo_idx, point_idx=point_idx,
                   x=x, y=y, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_set_construction(doc_name: InternalName, sketch_name: str, geo_idx: int, construction: bool) -> ContractResponse:
    """Set one geometry element to normal or construction geometry."""
    result = _call("freecad_ai_bridge.sketcher_ops", "set_geometry_construction",
                   sketch_name=sketch_name, geo_idx=geo_idx, construction=construction,
                   doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_delete_geometry(doc_name: InternalName, sketch_name: str, geo_idx: int) -> ContractResponse:
    """Delete one geometry element and constraints that natively depend on it."""
    result = _call("freecad_ai_bridge.sketcher_ops", "delete_geometry",
                   sketch_name=sketch_name, geo_idx=geo_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_add_external(doc_name: InternalName, sketch_name: str, selection: SubelementSelection,
                        defining: bool = False, intersection: bool = False) -> ContractResponse:
    """Project one revision-checked edge from another object into this sketch."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_external_geometry",
                   sketch_name=sketch_name, selection=selection.model_dump(),
                   defining=defining, intersection=intersection, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_delete_external(doc_name: InternalName, sketch_name: str, external_idx: int) -> ContractResponse:
    """Remove an external geometry link by its zero-based external-list index."""
    result = _call("freecad_ai_bridge.sketcher_ops", "delete_external_geometry",
                   sketch_name=sketch_name, external_idx=external_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_set_attachment(doc_name: InternalName, sketch_name: str, support_name: str = None,
                          support_selection: SubelementSelection | None = None,
                          offset_x: float = 0.0, offset_y: float = 0.0, offset_z: float = 0.0,
                          rotation_x: float = 0.0, rotation_y: float = 0.0, rotation_z: float = 0.0) -> ContractResponse:
    """Attach to a datum plane (ObjectXY) or revision-checked planar face (FlatFace); omit both supports to detach. Rotations apply X then Y then Z.

    A face of the sketch's own Body is taken from the Body Tip instead (redirected_support); a feature built from this sketch is rejected (dependency_conflict)."""
    result = _call("freecad_ai_bridge.sketcher_ops", "set_sketch_attachment",
                   sketch_name=sketch_name, support_name=support_name,
                   support_selection=None if support_selection is None else support_selection.model_dump(),
                   offset_x=offset_x, offset_y=offset_y, offset_z=offset_z,
                   rotation_x=rotation_x, rotation_y=rotation_y, rotation_z=rotation_z,
                   doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_trim(doc_name: InternalName, sketch_name: str, geo_idx: int, x: float, y: float,
                include_axes: bool = False) -> ContractResponse:
    """Trim a line, circle or circular arc at a sketch-local pick point lying on it (<=0.001 mm). Without intersections FreeCAD deletes the picked element. FreeCAD 1.1 rejects include_axes=true."""
    result = _call("freecad_ai_bridge.sketcher_ops", "trim_geometry",
                   sketch_name=sketch_name, geo_idx=geo_idx, x=x, y=y,
                   include_axes=include_axes, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_extend(doc_name: InternalName, sketch_name: str, geo_idx: int, increment: float, point_idx: int) -> ContractResponse:
    """Extend start point 1 or end point 2 of a line/circular arc by a signed length increment in mm (arc length for arcs)."""
    result = _call("freecad_ai_bridge.sketcher_ops", "extend_geometry",
                   sketch_name=sketch_name, geo_idx=geo_idx, increment=increment,
                   point_idx=point_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_fillet(doc_name: InternalName, sketch_name: str, geo_idx1: int, geo_idx2: int,
                  near1_x: float, near1_y: float, near2_x: float, near2_y: float,
                  radius: float, trim: bool = True, create_corner: bool = True) -> ContractResponse:
    """Create a tangent fillet between two sketch lines or circular arcs."""
    result = _call("freecad_ai_bridge.sketcher_ops", "fillet_geometry",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, geo_idx2=geo_idx2,
                   near1_x=near1_x, near1_y=near1_y, near2_x=near2_x, near2_y=near2_y,
                   radius=radius, trim=trim, create_corner=create_corner, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_copy(doc_name: InternalName, sketch_name: str,
                geometry_indices: Annotated[list[int], Field(min_length=1, max_length=100,
                                                             description="Unique zero-based local geometry indices to copy.")],
                offset_x: float, offset_y: float, clone: bool = False) -> ContractResponse:
    """Copy selected local sketch geometry by an XY offset; clone=true adds equality-style clone constraints."""
    result = _call("freecad_ai_bridge.sketcher_ops", "copy_geometry",
                   sketch_name=sketch_name, geometry_indices=geometry_indices,
                   offset_x=offset_x, offset_y=offset_y, clone=clone, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_mirror(doc_name: InternalName, sketch_name: str,
                  geometry_indices: Annotated[list[int], Field(min_length=1, max_length=100,
                                                               description="Unique zero-based local geometry indices to mirror.")],
                  reference_geo_idx: int, reference_point_idx: int = 0) -> ContractResponse:
    """Mirror selected local geometry about a local/external line (point 0) or supported point."""
    result = _call("freecad_ai_bridge.sketcher_ops", "mirror_geometry",
                   sketch_name=sketch_name, geometry_indices=geometry_indices,
                   reference_geo_idx=reference_geo_idx, reference_point_idx=reference_point_idx,
                   doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_info(doc_name: InternalName, sketch_name: str) -> ContractResponse:
    """Get sketch geometries (incl. points, arc parameters, ellipse axes, B-spline poles), projected external geometries, constraints with name or null (angle values in rad), attachment/placement and solver status with 0-based conflicting/redundant constraint indices."""
    result = _call("freecad_ai_bridge.sketcher_ops", "get_sketch_info",
                   sketch_name=sketch_name, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


# =============================================================================
# Sketcher - Constraint Tools
# =============================================================================


@mcp.tool()
def sketch_constrain_coincident(doc_name: InternalName, sketch_name: str, geo_idx1: int, point_idx1: int,
                                geo_idx2: int, point_idx2: int) -> ContractResponse:
    """Make two points coincident (same location).

    Point indices: 1=start, 2=end, 3=center (circles/arcs).
    The origin is geometry -1, point 1. External axes are -1 (X) and -2 (Y).
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_coincident",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, point_idx1=point_idx1,
                   geo_idx2=geo_idx2, point_idx2=point_idx2, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_tangent(doc_name: InternalName, sketch_name: str, geo_idx1: int, geo_idx2: int,
                             point_idx1: int = None, point_idx2: int = None) -> ContractResponse:
    """Make two curves tangent; give both point_idx1/point_idx2 (endpoints 1/2) for endpoint tangency or neither."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_tangent",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, geo_idx2=geo_idx2,
                   point_idx1=point_idx1, point_idx2=point_idx2, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_perpendicular(doc_name: InternalName, sketch_name: str, geo_idx1: int, geo_idx2: int) -> ContractResponse:
    """Make two lines perpendicular, or a line normal to a circle/arc."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_perpendicular",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, geo_idx2=geo_idx2, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_parallel(doc_name: InternalName, sketch_name: str, geo_idx1: int, geo_idx2: int) -> ContractResponse:
    """Make two lines parallel."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_parallel",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, geo_idx2=geo_idx2, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_equal(doc_name: InternalName, sketch_name: str, geo_idx1: int, geo_idx2: int) -> ContractResponse:
    """Make two lines equal in length or two circles/arcs equal in radius; mixed types are rejected."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_equal",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, geo_idx2=geo_idx2, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_symmetric(doc_name: InternalName, sketch_name: str,
                               geo_idx1: int, point_idx1: int,
                               geo_idx2: int, point_idx2: int,
                               sym_geo: int, sym_point: int = None) -> ContractResponse:
    """Make two points symmetric about a line (omit sym_point) or a point."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_symmetric",
                   sketch_name=sketch_name,
                   geo_idx1=geo_idx1, point_idx1=point_idx1,
                   geo_idx2=geo_idx2, point_idx2=point_idx2,
                   sym_geo=sym_geo, sym_point=sym_point, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_horizontal(doc_name: InternalName, sketch_name: str, geo_idx: int) -> ContractResponse:
    """Constrain a line to be horizontal."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_horizontal",
                   sketch_name=sketch_name, geo_idx=geo_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_vertical(doc_name: InternalName, sketch_name: str, geo_idx: int) -> ContractResponse:
    """Constrain a line to be vertical."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_vertical",
                   sketch_name=sketch_name, geo_idx=geo_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_lock(doc_name: InternalName, sketch_name: str, geo_idx: int, point_idx: int) -> ContractResponse:
    """Lock a point at its current position."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_lock",
                   sketch_name=sketch_name, geo_idx=geo_idx, point_idx=point_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_block(doc_name: InternalName, sketch_name: str, geo_idx: int) -> ContractResponse:
    """Block a geometry element (prevent any movement)."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_block",
                   sketch_name=sketch_name, geo_idx=geo_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_distance(doc_name: InternalName, sketch_name: str, geo_idx1: int, point_idx1: int,
                              geo_idx2: int, point_idx2: int, value: float) -> ContractResponse:
    """Set distance between two points."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_distance",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, point_idx1=point_idx1,
                   geo_idx2=geo_idx2, point_idx2=point_idx2, value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_length(doc_name: InternalName, sketch_name: str, geo_idx: int, value: float) -> ContractResponse:
    """Set the length of a line segment in mm."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_length",
                   sketch_name=sketch_name, geo_idx=geo_idx, value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_distance_x(doc_name: InternalName, sketch_name: str, geo_idx: int, point_idx: int,
                                value: float) -> ContractResponse:
    """Set horizontal distance from origin to a point."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_distance_x",
                   sketch_name=sketch_name, geo_idx=geo_idx, point_idx=point_idx,
                   value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_distance_y(doc_name: InternalName, sketch_name: str, geo_idx: int, point_idx: int,
                                value: float) -> ContractResponse:
    """Set vertical distance from origin to a point."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_distance_y",
                   sketch_name=sketch_name, geo_idx=geo_idx, point_idx=point_idx,
                   value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_distance_x_between(doc_name: InternalName, sketch_name: str,
                                        geo_idx1: int, point_idx1: int,
                                        geo_idx2: int, point_idx2: int,
                                        value: float) -> ContractResponse:
    """Set signed horizontal distance in mm between two sketch points."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_distance_x_between",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, point_idx1=point_idx1,
                   geo_idx2=geo_idx2, point_idx2=point_idx2, value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_distance_y_between(doc_name: InternalName, sketch_name: str,
                                        geo_idx1: int, point_idx1: int,
                                        geo_idx2: int, point_idx2: int,
                                        value: float) -> ContractResponse:
    """Set signed vertical distance in mm between two sketch points."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_distance_y_between",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, point_idx1=point_idx1,
                   geo_idx2=geo_idx2, point_idx2=point_idx2, value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_angle(doc_name: InternalName, sketch_name: str, geo_idx1: int, geo_idx2: int,
                           angle: float) -> ContractResponse:
    """Set angle between two lines (in degrees)."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_angle",
                   sketch_name=sketch_name, geo_idx1=geo_idx1, geo_idx2=geo_idx2,
                   angle=angle, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_angle_to_axis(doc_name: InternalName, sketch_name: str, geo_idx: int, angle: float) -> ContractResponse:
    """Set a line angle in degrees relative to the sketch-local positive X axis."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_angle_to_axis",
                   sketch_name=sketch_name, geo_idx=geo_idx, angle=angle, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_radius(doc_name: InternalName, sketch_name: str, geo_idx: int, radius: float) -> ContractResponse:
    """Set radius of a circle or arc."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_radius",
                   sketch_name=sketch_name, geo_idx=geo_idx, radius=radius, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_diameter(doc_name: InternalName, sketch_name: str, geo_idx: int, diameter: float) -> ContractResponse:
    """Set the diameter of a circle or arc in mm."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_diameter",
                   sketch_name=sketch_name, geo_idx=geo_idx, diameter=diameter, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_constrain_point_on_object(doc_name: InternalName, sketch_name: str, geo_idx: int, point_idx: int,
                                     target_geo_idx: int) -> ContractResponse:
    """Constrain a sketch point onto another curve or a sketch axis."""
    result = _call("freecad_ai_bridge.sketcher_ops", "add_constraint_point_on_object",
                   sketch_name=sketch_name, geo_idx=geo_idx, point_idx=point_idx,
                   target_geo_idx=target_geo_idx, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_set_constraint_value(doc_name: InternalName, sketch_name: str, constraint_idx: int, value: float) -> ContractResponse:
    """Change a dimensional constraint; angle constraints use degrees, all lengths use mm.

    Rejected with expression_driven if the dimension is bound to an expression: change the variable or use set_expression.
    Rejected with recompute_failed, keeping the old value, if the new value would invalidate the sketch or a later feature.
    """
    result = _call("freecad_ai_bridge.sketcher_ops", "set_constraint_value",
                   sketch_name=sketch_name, constraint_idx=constraint_idx,
                   value=value, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_set_constraint_mode(doc_name: InternalName, sketch_name: str, constraint_idx: int,
                               driving: bool = None, active: bool = None) -> ContractResponse:
    """Change a constraint between driving/reference and active/inactive; provide at least one mode."""
    result = _call("freecad_ai_bridge.sketcher_ops", "set_constraint_mode",
                   sketch_name=sketch_name, constraint_idx=constraint_idx,
                   driving=driving, active=active, doc_name=doc_name)
    return success(result, doc_name, sketch_name)


@mcp.tool()
def sketch_delete_constraint(doc_name: InternalName, sketch_name: str, constraint_idx: int) -> ContractResponse:
    """Delete one constraint from a sketch."""
    result = _call("freecad_ai_bridge.sketcher_ops", "delete_constraint",
                   sketch_name=sketch_name, constraint_idx=constraint_idx,
                   doc_name=doc_name)
    return success(result, doc_name, sketch_name)


# =============================================================================
# PartDesign Tools
# =============================================================================


@mcp.tool()
def partdesign_body(doc_name: InternalName, name: str = "Body") -> ContractResponse:
    """Create a new PartDesign Body (container for features)."""
    result = _call("freecad_ai_bridge.partdesign_ops", "create_body", name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_shapebinder(
    doc_name: InternalName, body_name: str,
    sources: Annotated[list[dict], Field(min_length=1, max_length=32, description=(
        "Entries {obj_name, subelements?}: objects outside the Body; subelements are 'Face3', 'Edge1', 'Vertex2' "
        "(omitted/empty = whole object)."))],
    bind_mode: Annotated[Literal["Synchronized", "Frozen", "Detached"], Field(description="Synchronized follows the source, Frozen keeps the current shape, Detached drops the link.")] = "Synchronized",
    fuse: Annotated[bool, Field(strict=True, description="Fuse the bound shapes into one.")] = False,
    make_face: Annotated[bool, Field(strict=True, description="Turn bound closed wires into faces.")] = True,
    refine: Annotated[bool, Field(strict=True, description="Refine the bound shape (merge coplanar faces).")] = True,
    name: str = "ShapeBinder") -> ContractResponse:
    """Add a PartDesign SubShapeBinder to a Body to reference geometry from other objects (e.g. as sketch support).

    The binder is a reference shape, not a solid, and is not the Body Tip. A failed recompute removes it again.
    """
    return _created(_call("freecad_ai_bridge.partdesign_ops", "create_shapebinder", body_name=body_name, sources=sources,
                         bind_mode=bind_mode, fuse=fuse, make_face=make_face, refine=refine, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def partdesign_datum(doc_name: InternalName, body_name: str, kind: str, name: str = None,
                     support_selection: SubelementSelection = None,
                     x: float = 0, y: float = 0, z: float = 0,
                     rotation_x: float = 0, rotation_y: float = 0,
                     rotation_z: float = 0) -> ContractResponse:
    """Create a datum plane, axis, or point with an optional revision-checked support and attachment offset.

    Without support the datum is placed at x/y/z (mm, Body-local) with rotation_x/y/z in degrees applied
    as FreeCAD yaw-pitch-roll (Rz*Ry*Rx). Supports (same document): plane -> planar face (FlatFace);
    axis -> straight edge (TwoPointLine) or cylindrical face (AxisOfCurvature of a circular boundary edge,
    direction parallel to the cylinder axis, sign not guaranteed); point -> vertex (Vertex). With a
    support the offset is applied in the attached frame. A datum whose attachment FreeCAD cannot
    compute is rejected and rolled back. Result `attachment` reports map_mode and attached subelements.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "create_datum",
                   body_name=body_name, kind=kind, name=name,
                   support_selection=support_selection.model_dump() if support_selection else None,
                   x=x, y=y, z=z, rotation_x=rotation_x,
                   rotation_y=rotation_y, rotation_z=rotation_z,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_pad(doc_name: InternalName, sketch_name: str, length: float, name: str = "Pad",
                   symmetric: bool = False, reversed: bool = False,
                   end_condition: str = "dimension", second_length: float = None,
                   target_selection: SubelementSelection = None) -> ContractResponse:
    """Pad (extrude) a sketch to create a solid.

    Args:
        sketch_name: Sketcher sketch inside a PartDesign Body (profile)
        length: Extrusion length in mm (>0; required but unused for up_to_*)
        symmetric: Pad equally in both directions (only dimension)
        reversed: Pad in reverse direction
        end_condition: dimension | two_lengths | up_to_first | up_to_face
        second_length: mm, only and required for two_lengths
        target_selection: revision-checked face (incl. datum plane), only for up_to_face
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "pad",
                   sketch_name=sketch_name, length=length, name=name,
                   symmetric=symmetric, reversed=reversed,
                   end_condition=end_condition, second_length=second_length,
                   target_selection=target_selection.model_dump() if target_selection else None,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_pocket(doc_name: InternalName, sketch_name: str, length: float = 10.0, name: str = "Pocket",
                      through_all: bool = False, reversed: bool = False,
                      symmetric: bool = False, end_condition: str = None,
                      second_length: float = None,
                      target_selection: SubelementSelection = None) -> ContractResponse:
    """Create a pocket (subtractive extrusion) from a sketch.

    Requires an existing solid in the sketch's Body. Options as partdesign_pad plus through_all.

    Args:
        length: Pocket depth in mm (>0; unused for through_all/up_to_*)
        through_all: Cut through entire part; conflicts with any other end_condition
        end_condition: dimension | two_lengths | through_all | up_to_first | up_to_face
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "pocket",
                   sketch_name=sketch_name, length=length, name=name,
                   through_all=through_all, reversed=reversed, symmetric=symmetric,
                   end_condition=end_condition, second_length=second_length,
                   target_selection=target_selection.model_dump() if target_selection else None,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_revolution(doc_name: InternalName, sketch_name: str, angle: float = 360.0,
                          name: str = "Revolution", axis: str = "V",
                          reversed: bool = False, symmetric: bool = False,
                          second_angle: float = None, axis_name: str = None) -> ContractResponse:
    """Revolve a sketch around an axis to create a solid of revolution.

    Args:
        angle: Revolution angle in degrees, (0, 360]
        axis: 'V' (sketch Y), 'H' (sketch X), 'N' (sketch normal; degenerate for sketch profiles and
            rejected by the zero-volume check)
        second_angle: degrees in the opposite direction; angle + second_angle <= 360; not with symmetric
        axis_name: datum axis (PartDesign::Line) in the same Body, overrides axis
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "revolution",
                   sketch_name=sketch_name, angle=angle, name=name,
                   axis=axis, reversed=reversed, symmetric=symmetric,
                   second_angle=second_angle, axis_name=axis_name,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_groove(doc_name: InternalName, sketch_name: str, angle: float = 360.0,
                      name: str = "Groove", axis: str = "V",
                      reversed: bool = False, symmetric: bool = False,
                      second_angle: float = None, axis_name: str = None) -> ContractResponse:
    """Create a groove (subtractive revolution); options as partdesign_revolution, requires a base solid."""
    result = _call("freecad_ai_bridge.partdesign_ops", "groove",
                   sketch_name=sketch_name, angle=angle, name=name,
                   axis=axis, reversed=reversed, symmetric=symmetric,
                   second_angle=second_angle, axis_name=axis_name,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_loft(doc_name: InternalName, sketch_names: list, name: str = "Loft",
                    solid: bool = True, ruled: bool = False,
                    closed: bool = False) -> ContractResponse:
    """Create a loft (blend) between multiple sketch profiles.

    Args:
        sketch_names: Distinct sketches inside PartDesign Bodies, in order (at least 2)
        solid: Must be True (shells: use Part)
        ruled: Use ruled surfaces (straight edges between profiles)
        closed: Connect last profile back to first; needs >= 3 profiles, not with ruled
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "loft",
                   sketch_names=sketch_names, name=name, solid=solid,
                   ruled=ruled, closed=closed, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_sweep(doc_name: InternalName, sketch_name: str, spine_name: str, name: str = "Sweep",
                     solid: bool = True, path_edges: list = None,
                     orientation: str = "standard", transition: str = "transformed") -> ContractResponse:
    """Sweep a profile sketch along a spine/path.

    Args:
        sketch_name: Profile sketch inside a PartDesign Body
        spine_name: Path object (sketch or edge-bearing object), different from the profile
        path_edges: Optional distinct EdgeN names or revision-checked edge selections of the spine
        orientation: standard | frenet
        transition: transformed (tangent-continuous paths only) | right | round
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "sweep",
                   sketch_name=sketch_name, spine_name=spine_name,
                   name=name, solid=solid, path_edges=path_edges,
                   orientation=orientation, transition=transition,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_hole(doc_name: InternalName, sketch_name: str, diameter: Annotated[float, Field(gt=0)], depth: Annotated[float, Field(gt=0)],
                    name: str = "Hole", threaded: bool = False,
                    thread_type: Literal["ISO", "UTS"] = "ISO", thread_size: str = "M6",
                    thread_pitch: Annotated[float, Field(gt=0)] = None, through_all: bool = False,
                    cut_type: str = "simple", cut_diameter: Annotated[float, Field(gt=0)] = None,
                    cut_depth: Annotated[float, Field(gt=0)] = None,
                    countersink_angle: Annotated[float, Field(gt=0, lt=180)] = 90) -> ContractResponse:
    """Create a hole feature: one hole per circle or point of the profile sketch in a PartDesign Body that already has a solid.

    Args:
        sketch_name: Sketch with center point(s) or circles for hole positions
        diameter: Drilled hole diameter in mm; also honoured for threaded holes (replaces FreeCAD's tap-drill default)
        depth: Hole depth in mm (ignored for the length when through_all)
        threaded: Create threaded hole metadata (no modelled helix)
        thread_type: 'ISO' (metric; coarse, fine when thread_pitch selects a fine pitch) or 'UTS' (UNC; the size defines the pitch)
        thread_size: Thread size (e.g., 'M6', 'M8', '1/4'); thread_pitch in mm is ISO only (e.g. 0.75 for M6 fine)
        cut_type: 'simple', 'counterbore' (cut_diameter + cut_depth) or 'countersink' (cut_diameter + countersink_angle in degrees)
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "hole",
                   sketch_name=sketch_name, diameter=diameter, depth=depth,
                   name=name, threaded=threaded, thread_type=thread_type,
                   thread_size=thread_size, thread_pitch=thread_pitch,
                   through_all=through_all, cut_type=cut_type,
                   cut_diameter=cut_diameter, cut_depth=cut_depth,
                   countersink_angle=countersink_angle, doc_name=doc_name)
    return _created(result, doc_name)


EdgeSelections = Annotated[list[SubelementSelection], Field(
    min_length=1, max_length=256,
    description="Revision-checked edge selections from select_subelement/list_subelements of the base feature; no duplicates, requery after any change.")]
FaceSelections = Annotated[list[SubelementSelection], Field(
    min_length=1, max_length=256,
    description="Revision-checked face selections from select_subelement/list_subelements of the base feature; no duplicates, requery after any change.")]


EdgeFilterArgument = Annotated[EdgeFilter, Field(
    description="Describe the edges of the base feature instead of listing selections; exactly one of edges and edge_filter.")]


@mcp.tool()
def partdesign_fillet(doc_name: InternalName, base_name: str, radius: Annotated[float, Field(gt=0)], edges: EdgeSelections = None,
                     name: str = "Fillet", edge_filter: EdgeFilterArgument = None) -> ContractResponse:
    """Add a constant-radius fillet to edges of the Body Tip (the base must be the Tip).

    Args:
        base_name: Name of the feature to fillet; must be the Tip of its Body
        edges: Revision-checked edge selections of the base feature; exactly one of edges and edge_filter
        edge_filter: Describe the edges instead, e.g. {'filters': {'geometry_type': 'line', 'axis': [0,0,1], 'convexity': 'convex'}, 'expected_count': 4}
        radius: Fillet radius in mm; too large a radius is rejected with a rollback
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "fillet",
                   base_name=base_name, radius=radius, name=name, doc_name=doc_name,
                   edges=None if edges is None else [edge.model_dump() for edge in edges],
                   edge_filter=None if edge_filter is None else edge_filter.model_dump(exclude_none=True))
    return _created(result, doc_name)


@mcp.tool()
def partdesign_chamfer(doc_name: InternalName, base_name: str, size: Annotated[float, Field(gt=0)], edges: EdgeSelections = None,
                       name: str = "Chamfer", second_size: Annotated[float, Field(gt=0)] = None, edge_filter: EdgeFilterArgument = None) -> ContractResponse:
    """Add a chamfer to edges of the Body Tip (the base must be the Tip).

    Args:
        base_name: Name of the feature to chamfer; must be the Tip of its Body
        edges: Revision-checked edge selections of the base feature; exactly one of edges and edge_filter
        edge_filter: Describe the edges instead, as in partdesign_fillet
        size: Chamfer distance in mm (equal distances unless second_size is given)
        second_size: Second distance in mm for a two-distances chamfer
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "chamfer",
                   base_name=base_name, size=size, name=name, second_size=second_size, doc_name=doc_name,
                   edges=None if edges is None else [edge.model_dump() for edge in edges],
                   edge_filter=None if edge_filter is None else edge_filter.model_dump(exclude_none=True))
    return _created(result, doc_name)


@mcp.tool()
def partdesign_thickness(doc_name: InternalName, base_name: str, faces: FaceSelections, value: Annotated[float, Field(gt=0)],
                         name: str = "Thickness", direction: Literal["inside", "outside"] = "inside",
                         join: Literal["arc", "intersection"] = "arc") -> ContractResponse:
    """Shell the Body Tip: the selected faces are removed and the walls get the given thickness.

    Args:
        base_name: Feature name; must be the Tip of its Body
        faces: Revision-checked face selections to remove (open faces)
        value: Wall thickness in mm
        direction: 'inside' grows the wall into the solid (outer size unchanged), 'outside' away from it
        join: Corner join 'arc' (rounded) or 'intersection' (sharp)
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "thickness",
                   base_name=base_name, faces=[face.model_dump() for face in faces], value=value,
                   name=name, direction=direction, join=join, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_draft(doc_name: InternalName, base_name: str, faces: FaceSelections, angle: float,
                     name: str = "Draft",
                     plane_name: str = None,
                     pull_selection: SubelementSelection = None,
                     plane_selection: SubelementSelection = None) -> ContractResponse:
    """Add a draft angle to faces of the Body Tip (for mold release).

    Args:
        faces: Revision-checked face selections to draft
        angle: Draft angle in degrees, nonzero with |angle| < 90; the sign flips the taper
        plane_name: Neutral plane: datum plane Name or 'Object.FaceN' of a planar face (not a drafted face)
        plane_selection: Alternative to plane_name: revision-checked planar face selection
        pull_selection: Optional revision-checked straight-edge selection giving the pull direction
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "draft",
                   base_name=base_name, faces=[face.model_dump() for face in faces], angle=angle,
                   name=name, doc_name=doc_name, plane_name=plane_name,
                   plane_selection=plane_selection.model_dump() if plane_selection else None,
                   pull_selection=pull_selection.model_dump() if pull_selection else None)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_linear_pattern(doc_name: InternalName, feature_name: str, direction: str = "X",
                              length: Annotated[float, Field(gt=0)] = 100.0,
                              occurrences: Annotated[int, Field(ge=2, le=100)] = 3,
                              name: str = "LinearPattern", feature_names: list = None,
                              direction_name: str = None) -> ContractResponse:
    """Create a linear pattern (array) of a feature.

    Args:
        feature_name: Feature to pattern
        direction: Body origin axis 'X', 'Y', or 'Z'; direction_name (datum axis of the Body) takes precedence
        length: Distance between the first and the last copy in mm
        occurrences: Number of copies including original, 2..100
        feature_names: Additional originals of the same Body
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "linear_pattern",
                   feature_name=feature_name, direction=direction,
                   length=length, occurrences=occurrences,
                   name=name, feature_names=feature_names,
                   direction_name=direction_name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_polar_pattern(doc_name: InternalName, feature_name: str, axis: str = "Z",
                             angle: Annotated[float, Field(gt=0, le=360)] = 360.0,
                             occurrences: Annotated[int, Field(ge=2, le=100)] = 6,
                             name: str = "PolarPattern", feature_names: list = None,
                             axis_name: str = None) -> ContractResponse:
    """Create a polar (circular) pattern of a feature.

    Args:
        axis: Body origin axis 'X', 'Y', or 'Z'; axis_name (datum axis of the Body) takes precedence
        angle: Total angle in degrees; 360 spreads the copies evenly, less puts the last copy angle degrees from the first
        occurrences: Number of copies including original, 2..100
        feature_names: Additional originals of the same Body
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "polar_pattern",
                   feature_name=feature_name, axis=axis,
                   angle=angle, occurrences=occurrences,
                   name=name, feature_names=feature_names,
                   axis_name=axis_name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_mirrored(doc_name: InternalName, feature_name: str, plane: str = "XY",
                        name: str = "Mirrored", feature_names: list = None,
                        plane_name: str = None) -> ContractResponse:
    """Mirror a feature about a plane (XY, XZ, or YZ)."""
    result = _call("freecad_ai_bridge.partdesign_ops", "mirrored",
                   feature_name=feature_name, plane=plane,
                   name=name, feature_names=feature_names,
                   plane_name=plane_name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_multi_transform(
    doc_name: InternalName, feature_names: Annotated[list[str], Field(min_length=1, max_length=32,
                                              description="Ordered original PartDesign feature Names in one Body.")],
    transformations: Annotated[list[PartDesignTransformStep], Field(min_length=1, max_length=16,
                                                                    description="Ordered linear, polar, and mirrored transformation chain.")],
    name: str = "MultiTransform",
) -> ContractResponse:
    """Apply an ordered native MultiTransform chain to one or more feature originals.

    Each step needs its type's fields (linear: length, occurrences + direction|direction_name; polar: angle,
    occurrences + axis|axis_name; mirrored: plane|plane_name) and rejects foreign fields. occurrences is 2..100 and
    the total number of instances (product of occurrences, mirrored counts 2) must not exceed 100.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "multi_transform",
                   feature_names=feature_names,
                   transformations=[step.model_dump(exclude_none=True) for step in transformations],
                   name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_edit_feature(doc_name: InternalName, feature_name: str, profile_names: list = None,
                            parameters: dict = None) -> ContractResponse:
    """Replace profiles or edit allowlisted dimensions of an existing PartDesign feature while preserving the Body Tip.

    parameters (positive numbers; angles in degrees; only keys the feature type exposes): length, second_length,
    angle, second_angle, diameter, depth, occurrences (integer 2..100), radius, size, second_size, value (Thickness wall),
    reversed (bool).
    Parameters ignored by the feature's current mode (e.g. second_length without two lengths, depth of a
    through-all hole) are rejected; a Draft angle is nonzero with |angle| < 90. The edit is rolled back when it
    invalidates the feature, a later feature or the Tip. profile_names: one sketch (two or more for lofts) of the same Body.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "edit_feature",
                   feature_name=feature_name, profile_names=profile_names,
                   parameters=parameters, doc_name=doc_name)
    return _created(result, doc_name)


# =============================================================================
# Part Primitives
# =============================================================================


@mcp.tool()
def part_box(doc_name: InternalName, length: Annotated[float, Field(gt=0)], width: Annotated[float, Field(gt=0)],
             height: Annotated[float, Field(gt=0)],
             x: float = 0, y: float = 0, z: float = 0,
             name: str = "Box") -> ContractResponse:
    """Create a box (Part primitive) with corner at (x, y, z) in document-global mm; dimensions must be > 0."""
    result = _call("freecad_ai_bridge.part_ops", "make_box",
                   length=length, width=width, height=height,
                   x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_cylinder(doc_name: InternalName, radius: Annotated[float, Field(gt=0)], height: Annotated[float, Field(gt=0)],
                  x: float = 0, y: float = 0, z: float = 0,
                  angle: Annotated[float, Field(gt=0, le=360)] = 360.0, name: str = "Cylinder") -> ContractResponse:
    """Create a cylinder (Part primitive) with its axis along +Z from (x, y, z); radius/height > 0.

    angle in degrees, 0 < angle <= 360; less than 360 creates a partial cylinder (sector from the +X axis, counterclockwise).
    """
    result = _call("freecad_ai_bridge.part_ops", "make_cylinder",
                   radius=radius, height=height, x=x, y=y, z=z,
                   angle=angle, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_sphere(doc_name: InternalName, radius: Annotated[float, Field(gt=0)], x: float = 0, y: float = 0, z: float = 0,
                name: str = "Sphere") -> ContractResponse:
    """Create a sphere (Part primitive) centered at (x, y, z); radius > 0."""
    result = _call("freecad_ai_bridge.part_ops", "make_sphere",
                   radius=radius, x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_cone(doc_name: InternalName, radius1: Annotated[float, Field(ge=0)], radius2: Annotated[float, Field(ge=0)],
              height: Annotated[float, Field(gt=0)],
              x: float = 0, y: float = 0, z: float = 0,
              name: str = "Cone") -> ContractResponse:
    """Create a cone (Part primitive), base radius1 at z, top radius2 at z + height along +Z.

    One radius may be 0 (pointed cone), not both; height > 0.
    """
    result = _call("freecad_ai_bridge.part_ops", "make_cone",
                   radius1=radius1, radius2=radius2, height=height,
                   x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_torus(doc_name: InternalName, radius1: Annotated[float, Field(gt=0)], radius2: Annotated[float, Field(gt=0)],
               x: float = 0, y: float = 0, z: float = 0,
               name: str = "Torus") -> ContractResponse:
    """Create a torus around the Z axis centered at (x, y, z); radius1 = major, radius2 = minor, 0 < radius2 <= radius1."""
    result = _call("freecad_ai_bridge.part_ops", "make_torus",
                   radius1=radius1, radius2=radius2,
                   x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_wedge(doc_name: InternalName, x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
               x2_min: float, x2_max: float, z2_min: float, z2_max: float,
               x: float = 0, y: float = 0, z: float = 0,
               name: str = "Wedge") -> ContractResponse:
    """Create a wedge (Part::Wedge, frustum with rectangular ends); all lengths in mm, document-global after offset (x, y, z).

    The base rectangle lies at y = y_min (x_min..x_max, z_min..z_max), the top rectangle at y = y_max
    (x2_min..x2_max, z2_min..z2_max). Required: x_min < x_max, y_min < y_max, z_min < z_max, x2_min <= x2_max,
    z2_min <= z2_max (equal values collapse the top to a ridge or an apex). All values within +-1e6.
    Result: reference data, volume, bounding box (bounding_box_mm).
    """
    result = _call("freecad_ai_bridge.part_ops", "make_wedge",
                   x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max, z_min=z_min, z_max=z_max,
                   x2_min=x2_min, x2_max=x2_max, z2_min=z2_min, z2_max=z2_max,
                   x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_helix(doc_name: InternalName, pitch: Annotated[float, Field(gt=0)], height: Annotated[float, Field(gt=0)],
               radius: Annotated[float, Field(gt=0)],
               angle: Annotated[float, Field(ge=-80, le=80, description="Cone half-angle in degrees; 0 = cylindrical helix.")] = 0.0,
               left_handed: Annotated[bool, Field(strict=True)] = False,
               x: float = 0, y: float = 0, z: float = 0,
               name: str = "Helix") -> ContractResponse:
    """Create a helix wire (Part::Helix) around +Z from (x, y, z); pitch, height, radius in mm, height / pitch <= 1000 turns.

    A positive angle widens the helix with height, a negative one narrows it (radius must stay > 0).
    For angle 0 the length is height / pitch * sqrt((2 pi radius)^2 + pitch^2). Result: reference data, length,
    turns and bounding box. The wire has no volume; use it as sweep path or spine.
    """
    result = _call("freecad_ai_bridge.part_ops", "make_helix",
                   pitch=pitch, height=height, radius=radius, angle=angle, left_handed=left_handed,
                   x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_shapestring(doc_name: InternalName, text: Annotated[str, Field(min_length=1, max_length=200, pattern=r"\S")],
                     height: Annotated[float, Field(gt=0, le=100000)],
                     font_file: Annotated[str | None, Field(description=(
                         "null = the font bundled with FreeCAD (osifont, TechDraw resources). Otherwise an absolute path to a "
                         "TrueType/OpenType file (.ttf, .otf, .ttc) named by the user; no font search happens."))] = None,
                     tracking: Annotated[float, Field(allow_inf_nan=False, description="Extra letter spacing in mm.")] = 0.0,
                     x: float = 0, y: float = 0, z: float = 0,
                     name: str = "ShapeString") -> ContractResponse:
    """Create text outlines as planar faces (Draft ShapeString) in the XY plane at (x, y, z); height = capital height in mm.

    `name` becomes the Label; Draft fixes the internal Name (ShapeString, ShapeString001, ...), so reference the
    returned `name`. Single line only. A missing or invalid font file is rejected with invalid_arguments; text without glyph
    outlines fails with operation_failed and leaves no object. Result: reference data, area, bounding box,
    font used. Extrude with part_extrude to get solid lettering.
    """
    result = _call("freecad_ai_bridge.part_ops", "make_shapestring",
                   text=text, height=height, font_file=font_file, tracking=tracking,
                   x=x, y=y, z=z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def techdraw_scrub_edges(
    doc_name: Annotated[str, Field(min_length=1, pattern=r"\S", description="Explicit target document Name.")],
    edges: Annotated[list[SubelementSelection], Field(min_length=1, max_length=256,
        description="Revision-checked edge selections from one document, in document-global coordinates (mm). Duplicates are allowed.")],
    name: Annotated[str, Field(min_length=1, pattern=r"\S", description="Requested internal Name of the static result compound.")] = "ScrubbedEdges",
) -> ContractResponse:
    """Clean face-boundary edges using native TechDraw.scrubEdges.

    Requires the runtime API exposed in FreeCAD 1.1.4. Creates an independent
    Part compound, not a drawing page or a parametric wire; sources stay unchanged.
    Native cleanup prunes open or dangling edges; it is not a geometric union.
    Unsupported runtimes return unsupported_feature, stale selections are rejected.
    """
    try:
        result = _call("freecad_ai_bridge.part_ops", "scrub_edges", doc_name=doc_name,
                       edges=[selection.model_dump() for selection in edges], name=name)
        return ContractResponse(status="success", data=result, references=[result["reference"]],
                    warnings=["Native TechDraw face-boundary cleanup may prune open or dangling edges; "
                          "result is not a geometric union."])
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def part_wire(doc_name: InternalName, obj_name: str,
              edges: Annotated[list, Field(min_length=1, max_length=256,
                                           description="Ordered edge indices/names or revision-checked edge selections from obj_name.")],
              closed: bool = False, name: str = "Wire") -> ContractResponse:
    """Build a wire from ordered edges; optionally require it to be closed."""
    return _created(_call("freecad_ai_bridge.part_ops", "make_wire",
                         obj_name=obj_name, edges=edges, closed=closed,
                         name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_surface(
    doc_name: InternalName, kind: Annotated[Literal["filling", "geom_fill", "sections", "extend"], Field(description=(
        "filling: N-sided patch bounded by edges (Surface::Filling); geom_fill: face from 3-4 boundary edges (Surface::GeomFillSurface); "
        "sections: surface through two or more section curves (Surface::Sections); extend: enlarge one face (Surface::Extend)."))],
    sources: Annotated[list[dict], Field(min_length=1, max_length=32, description=(
        "Entries {obj_name, edges: [...]} (kinds filling/geom_fill/sections; edge names such as 'Edge2' or revision-checked selections) "
        "or {obj_name, faces: ['Face1']} (kind extend, exactly one face)."))],
    fill_type: Annotated[Literal["Stretched", "Coons", "Curved"], Field(description="Only for geom_fill. Coons needs consistently oriented, end-to-end connected edges and fails otherwise (Curved/Stretched are tolerant).")] = "Stretched",
    extend_ratio: Annotated[float, Field(ge=0, le=5, allow_inf_nan=False, description="Only for extend: fraction of the face size added on every side (> 0).")] = 0.0,
    name: str = "Surface") -> ContractResponse:
    """Create a native Surface-workbench face (an open shell face, not a solid; close it with part_sew/part_solid when needed).

    The boundary edges must be connected; a failed recompute is rolled back (no leftover feature).
    """
    return _created(_call("freecad_ai_bridge.part_ops", "create_surface", kind=kind, sources=sources, fill_type=fill_type,
                         extend_ratio=extend_ratio, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_face(doc_name: InternalName, outer_wire_name: str, hole_wire_names: list = None,
              name: str = "Face") -> ContractResponse:
    """Build a planar face from a closed outer wire and optional closed hole wires."""
    return _created(_call("freecad_ai_bridge.part_ops", "make_face",
                         outer_wire_name=outer_wire_name, hole_wire_names=hole_wire_names,
                         name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_shell(doc_name: InternalName, face_names: Annotated[list[str], Field(min_length=1, max_length=256,
                                                      description="Internal Names of individual Face objects to join into one shell.")],
               name: str = "Shell") -> ContractResponse:
    """Build a shell from individual face objects."""
    return _created(_call("freecad_ai_bridge.part_ops", "make_shell",
                         face_names=face_names, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_solid(doc_name: InternalName, shell_name: str, name: str = "Solid") -> ContractResponse:
    """Convert a closed shell to exactly one solid; reject open shells."""
    return _created(_call("freecad_ai_bridge.part_ops", "make_solid",
                         shell_name=shell_name, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_extrude(doc_name: InternalName, obj_name: str, vector_x: float, vector_y: float, vector_z: float,
                 solid: bool = True, name: str = "Extrusion") -> ContractResponse:
    """Extrude a wire, a face or a compound of faces (e.g. part_shapestring lettering) along a document-global vector in mm."""
    return _created(_call("freecad_ai_bridge.part_ops", "extrude",
                         obj_name=obj_name, vector_x=vector_x, vector_y=vector_y,
                         vector_z=vector_z, solid=solid, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_revolve(doc_name: InternalName, obj_name: str, axis_x: float = 0, axis_y: float = 0,
                 axis_z: float = 1, angle: float = 360,
                 center_x: float = 0, center_y: float = 0, center_z: float = 0,
                 solid: bool = True, name: str = "Revolution") -> ContractResponse:
    """Revolve a wire or face around a document-global axis; angle is degrees."""
    return _created(_call("freecad_ai_bridge.part_ops", "revolve",
                         obj_name=obj_name, axis_x=axis_x, axis_y=axis_y, axis_z=axis_z,
                         angle=angle, center_x=center_x, center_y=center_y, center_z=center_z,
                         solid=solid, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_loft(doc_name: InternalName, section_names: Annotated[list[str], Field(min_length=2, max_length=64,
                                                        description="Ordered internal Names of Wire section objects.")],
              solid: bool = True, ruled: bool = False, closed: bool = False,
              name: str = "Loft") -> ContractResponse:
    """Create a ruled or smooth loft through ordered wire sections; closed=true (periodic) needs at least three."""
    return _created(_call("freecad_ai_bridge.part_ops", "loft",
                         section_names=section_names, solid=solid, ruled=ruled,
                         closed=closed, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_sweep(doc_name: InternalName, profile_name: str, path_name: str, solid: bool = True,
               frenet: bool = False,
               transition: Literal["transformed", "right_corner", "round"] = "transformed",
               name: str = "Sweep") -> ContractResponse:
    """Sweep one constant wire profile along a wire path (document-global mm).

    The profile should be roughly perpendicular to the path start. solid=true needs a closed profile.
    transition: transformed = profile follows the path, tangent-continuous paths only (corners are
    rejected); right_corner = mitred corners; round = rounded corners.
    frenet=true keeps the Frenet frame (differs from the standard frame only on twisting 3D paths).
    """
    return _created(_call("freecad_ai_bridge.part_ops", "sweep",
                         profile_name=profile_name, path_name=path_name, solid=solid,
                         frenet=frenet, transition=transition, name=name, doc_name=doc_name), doc_name)


# =============================================================================
# Boolean Operations
# =============================================================================


@mcp.tool()
def boolean_fuse(doc_name: InternalName, obj_names: Annotated[list[str], Field(min_length=2, max_length=64,
                                                       description="Two or more distinct internal object Names with valid shapes.")],
                 name: str = "Fuse") -> ContractResponse:
    """Fuse (union/add) two or more distinct objects; parametric Part::MultiFuse."""
    result = _call("freecad_ai_bridge.part_ops", "boolean_fuse",
                   obj_names=obj_names, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def boolean_cut(doc_name: InternalName, base_name: str, tool_name: str, name: str = "Cut") -> ContractResponse:
    """Cut (subtract) tool from base; parametric Part::Cut. Base and tool must differ and the base must not vanish."""
    result = _call("freecad_ai_bridge.part_ops", "boolean_cut",
                   base_name=base_name, tool_name=tool_name,
                   name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def boolean_common(doc_name: InternalName, obj_names: Annotated[list[str], Field(min_length=2, max_length=64,
                                                         description="Two or more distinct internal object Names with valid shapes.")],
                   name: str = "Common") -> ContractResponse:
    """Common (intersection) of two or more distinct objects; parametric Part::MultiCommon. Empty results are rejected."""
    result = _call("freecad_ai_bridge.part_ops", "boolean_common",
                   obj_names=obj_names, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def part_validate(doc_name: InternalName, obj_name: str) -> ContractResponse:
    """Inspect BRep validity and bounded topology diagnostics without mutation."""
    return success(_call("freecad_ai_bridge.part_ops", "validate_shape",
                        obj_name=obj_name, doc_name=doc_name), doc_name, obj_name)


@mcp.tool()
def part_section(doc_name: InternalName, first_name: str, second_name: str, name: str = "Section") -> ContractResponse:
    """Create intersection curves between two shapes."""
    return _created(_call("freecad_ai_bridge.part_ops", "section",
                         first_name=first_name, second_name=second_name,
                         name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_split(doc_name: InternalName, obj_name: str, tool_name: str = None,
               plane_origin: list = None, plane_normal: list = None,
               name: str = "Split") -> ContractResponse:
    """Split a solid using exactly one cutting shape or document-global plane (centered at plane_origin).

    The result is a compound of at least two solids; a plane or tool that does not cut through the solid is rejected.
    """
    return _created(_call("freecad_ai_bridge.part_ops", "split_shape",
                         obj_name=obj_name, tool_name=tool_name,
                         plane_origin=plane_origin, plane_normal=plane_normal,
                         name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_offset_2d(doc_name: InternalName, obj_name: str, distance: float,
                   join: Literal["arc", "tangent", "intersection"] = "arc",
                   fill: bool = False, name: str = "Offset2D") -> ContractResponse:
    """Offset a planar wire in its plane; distance is mm."""
    return _created(_call("freecad_ai_bridge.part_ops", "offset_2d",
                         obj_name=obj_name, distance=distance, join=join,
                         fill=fill, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_offset_shape(doc_name: InternalName, obj_name: str, distance: float, tolerance: float = 0.01,
                      join: Literal["arc", "tangent", "intersection"] = "arc",
                      fill: bool = False, name: str = "OffsetShape") -> ContractResponse:
    """Offset a face, shell, or solid in 3D with explicit mm tolerance; join is arc or intersection.

    join=tangent is rejected with unsupported_feature (the OpenCASCADE 3D kernel cannot build it). A negative
    distance shrinks; a collapsing offset is rejected.
    """
    return _created(_call("freecad_ai_bridge.part_ops", "offset_shape",
                         obj_name=obj_name, distance=distance, tolerance=tolerance,
                         join=join, fill=fill, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_refine(doc_name: InternalName, obj_name: str, name: str = "Refined") -> ContractResponse:
    """Remove redundant splitter edges and report before/after quality."""
    return _created(_call("freecad_ai_bridge.part_ops", "refine_shape",
                         obj_name=obj_name, name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_sew(doc_name: InternalName, face_names: Annotated[list[str], Field(min_length=1, max_length=256,
                                                    description="Internal Names of Face objects to sew within tolerance.")],
             tolerance: float = 0.01, name: str = "Sewing") -> ContractResponse:
    """Sew face objects within an explicit tolerance of at most 1 mm."""
    return _created(_call("freecad_ai_bridge.part_ops", "sew_faces",
                         face_names=face_names, tolerance=tolerance,
                         name=name, doc_name=doc_name), doc_name)


@mcp.tool()
def part_repair(doc_name: InternalName, obj_name: str, tolerance: float = 0.01,
                max_tolerance: float = 0.1, name: str = "Repaired") -> ContractResponse:
    """Apply bounded OpenCascade shape fixing and report before/after quality; `changed` compares before and after."""
    return _created(_call("freecad_ai_bridge.part_ops", "repair_shape",
                         obj_name=obj_name, tolerance=tolerance,
                         max_tolerance=max_tolerance, name=name, doc_name=doc_name), doc_name)


# =============================================================================
# Transform
# =============================================================================


@mcp.tool()
def set_placement(doc_name: InternalName, obj_name: str, x: float = 0, y: float = 0, z: float = 0,
                  rx: float = 0, ry: float = 0, rz: float = 0) -> ContractResponse:
    """Set position and X/Y/Z rotations in degrees, applied X then Y then Z."""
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


# =============================================================================
# Assembly
# =============================================================================


def _techdraw_call(function: str, **arguments) -> ContractResponse:
    try:
        arguments = {key: value for key, value in arguments.items() if value is not None}
        result = _conn.call_function("freecad_ai_bridge.techdraw_ops", function, **arguments)
        return ContractResponse(status="success", data=result,
                                references=[result["reference"]] if result.get("reference") else [],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


DrawingName = Annotated[str, Field(strict=True, min_length=1, max_length=128, pattern=r"\S",
                                  description="Explicit internal document or drawing object Name.")]
PaperCoordinate = Annotated[float, Field(allow_inf_nan=False, description="Paper position in mm from bottom left.")]
DrawingScale = Annotated[float, Field(ge=0.001, le=1000, allow_inf_nan=False, description="Paper/model scale ratio within 0.001..1000; 1 means 1:1.")]


DraftNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]
DraftVector = Annotated[list[DraftNumber], Field(min_length=3, max_length=3,
    description="XYZ vector; element points are local mm, position/array center are document-global mm; axis is dimensionless.")]
DraftSize = Annotated[DraftNumber, Field(gt=0, description="Positive length in mm.")]
DraftCoordinate = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)]
DraftPoint = Annotated[list[DraftCoordinate], Field(min_length=3, max_length=3,
    description="XYZ vector with components within +-1e9; element points are local mm, position/target/array center/spacing are document-global mm; axis is dimensionless.")]
DraftLength = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-6, le=1e8,
    description="Length in mm between 1e-6 and 1e8.")]
DraftTextSize = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-6, le=1e6,
    description="Text height in mm between 1e-6 and 1e6.")]
DraftText = Annotated[list[Annotated[str, Field(strict=True, min_length=1, max_length=4096)]],
                      Field(min_length=1, max_length=32, description="Nonempty annotation lines.")]


class DraftPlacement(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    position: DraftPoint = Field(default_factory=lambda: [0, 0, 0], description="Document-global origin in mm; no container-local mode.")
    quaternion: Annotated[list[DraftNumber], Field(min_length=4, max_length=4)] = Field(
        default_factory=lambda: [0, 0, 0, 1], description="Normalized local-to-document rotation quaternion [x,y,z,w].")


class DraftLine(DraftPlacement):
    kind: Literal["line"]
    points: Annotated[list[DraftPoint], Field(min_length=2, max_length=2, description="Two distinct local XYZ points in mm.")]


class DraftWire(DraftPlacement):
    kind: Literal["wire"]
    points: Annotated[list[DraftPoint], Field(min_length=2, max_length=256, description="Local XYZ vertices in mm; do not repeat first point.")]
    closed: bool = Field(default=False, description="Closed requires at least three points; no filled face.")


class DraftRectangle(DraftPlacement):
    kind: Literal["rectangle"]
    length: DraftLength
    width: DraftLength


class DraftCircle(DraftPlacement):
    kind: Literal["circle"]
    radius: DraftLength


class DraftArc(DraftPlacement):
    kind: Literal["arc"]
    radius: DraftLength
    start_angle: DraftNumber = Field(ge=0, lt=360, description="Start angle in local XY degrees; below end_angle.")
    end_angle: DraftNumber = Field(gt=0, le=360, description="End angle in local XY degrees; sweep below 360.")


class DraftTextElement(DraftPlacement):
    kind: Literal["text"]
    text: DraftText
    size: DraftTextSize = 3.5


class DraftLabel(DraftPlacement):
    kind: Literal["label"]
    text: DraftText
    size: DraftTextSize = 3.5
    target_point: DraftPoint = Field(description="Document-global leader target in mm; custom text, no implicit object binding.")


DraftElementSpec = Annotated[DraftLine | DraftWire | DraftRectangle | DraftCircle | DraftArc | DraftTextElement | DraftLabel,
                             Field(discriminator="kind", description="Native Draft element variant; no scripts or arbitrary properties.")]


class DraftOrthoArray(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["ortho_array"]
    counts: Annotated[list[Annotated[int, Field(strict=True, ge=1, le=1000)]], Field(min_length=3, max_length=3,
        description="XYZ counts including source; product at most 1000.")]
    spacing: DraftPoint = Field(description="Signed XYZ intervals in document mm; repeated directions require nonzero spacing.")


class DraftPolarArray(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["polar_array"]
    count: int = Field(ge=1, le=1000, description="Count including source; at most 1000 instances.")
    angle: DraftNumber = Field(default=360, gt=0, le=360, description="Native total polar span in degrees; 360 excludes repeated endpoint.")
    center: DraftPoint = Field(description="Document-global rotation center in mm.")
    axis: DraftPoint = Field(description="Nonzero document-global dimensionless rotation axis.")


DraftArraySpec = Annotated[DraftOrthoArray | DraftPolarArray, Field(discriminator="kind", description="Nonfused native parametric array.")]


def _draft_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.draft_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=[result["reference"]],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def draft_create_element(doc_name: DrawingName, spec: DraftElementSpec,
                         name: DrawingName = "DraftElement") -> ContractResponse:
    """Create a native parametric Draft line/wire/rectangle/circle/arc/text/custom label in an explicit document.

    Element coordinates are local mm transformed by position/quaternion. Name sets Label;
    use returned internal name for follow-up. Sources and other active documents remain unchanged.
    """
    return _draft_call("create_element", doc_name=doc_name, spec=spec.model_dump(), name=name)


@mcp.tool()
def draft_edit_element(doc_name: DrawingName, obj_name: DrawingName, spec: DraftElementSpec) -> ContractResponse:
    """Replace the complete same-kind specification, retaining identity and native array dependencies.

    Defaults reset placement and text size when omitted; invalid geometry rolls back.
    Delete through existing delete_object or confirmed delete_objects, not implicit cascading.
    """
    return _draft_call("edit_element", doc_name=doc_name, obj_name=obj_name, spec=spec.model_dump())


@mcp.tool()
def draft_create_array(doc_name: DrawingName, base_name: DrawingName, spec: DraftArraySpec,
                       name: DrawingName = "DraftArray") -> ContractResponse:
    """Create a nonfused native rectangular or polar array of a valid same-document Shape source.

    Includes source instance, at most 1000 copies; keeps source visibility and reports its reference.
    """
    return _draft_call("create_array", doc_name=doc_name, base_name=base_name, spec=spec.model_dump(), name=name)


@mcp.tool()
def draft_edit_array(doc_name: DrawingName, obj_name: DrawingName, spec: DraftArraySpec) -> ContractResponse:
    """Replace array parameters of the same kind; missing/replaced sources fail without reassignment."""
    return _draft_call("edit_array", doc_name=doc_name, obj_name=obj_name, spec=spec.model_dump())


@mcp.tool()
def draft_inspect(doc_name: DrawingName, obj_name: DrawingName) -> ContractResponse:
    """Read bounded native Draft geometry, placement, annotation or array diagnostics without recompute."""
    return _draft_call("inspect_element", doc_name=doc_name, obj_name=obj_name)


# --- BIM/Arch (stage 14a; opt-in toolset "bim", see schema.OPT_IN_TOOLSETS) ---
BimLength = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-3, le=1e8, description="Length in mm, 1e-3..1e8.")]
BimPoint = Annotated[list[DraftCoordinate], Field(min_length=3, max_length=3, description="Document-global XYZ point in mm, components within +-1e9.")]
BimAlign = Literal["Left", "Center", "Right"]


class BimWallPoints(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["points"]
    points: Annotated[list[BimPoint], Field(min_length=2, max_length=64,
        description="Open polyline of 2..64 document-global XYZ points in mm; a native Draft line/wire is created as wall base.")]


class BimWallObject(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["object"]
    name: DrawingName = Field(description="Internal Name of an existing Draft line/wire, sketch (edge path) or Part solid in the same document.")


BimWallBase = Annotated[BimWallPoints | BimWallObject, Field(discriminator="kind")]


class BimWallSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    base: BimWallBase = Field(description="Wall base: points, or an existing object. Walls without a base are not supported.")
    width: BimLength | None = Field(default=None, description="Wall thickness in mm; required unless the base is a solid.")
    height: BimLength | None = Field(default=None, description="Wall height in mm; required unless the base is a solid.")
    align: BimAlign | None = Field(default=None, description="Side of the base path (default Center): Center keeps the path in the middle; for a base along +X, Left puts the wall at -Y and Right at +Y. Not for solids.")
    level: DrawingName | None = Field(default=None, description="Optional internal Name of a Level (Building Storey) that will contain the wall.")


def _bim_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.bim_ops", function, **arguments)
        references = [result["reference"]] if "reference" in result else []
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def bim_create_structure(
        doc_name: DrawingName,
        kind: Annotated[Literal["project", "site", "building", "level"], Field(description="Structure kind: project, site, building or level (Building Storey).")],
        name: DrawingName = "Structure",
        parent: Annotated[DrawingName | None, Field(description="Optional internal Name of the parent container; kind-checked (site: project; building: site or project; level: building).")] = None,
        elevation: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9, description="Level only: elevation z in mm, default 0.")] = None,
        height: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=1e-3, le=1e8, description="Level only: storey height in mm, default 3000.")] = None,
) -> ContractResponse:
    """Create a native Arch Project, Site, Building or Level (Building Storey) and optionally nest it under a parent.

    Hierarchy Project > Site > Building > Level: parent kinds are checked (site: project; building: site or project;
    level: building). Level elevation (z, mm, default 0) and height (mm, default 3000) apply to levels only; a level
    groups objects but does not move them. Name sets the Label; use the returned internal name for follow-up.
    """
    return _bim_call("create_structure", doc_name=doc_name, kind=kind, name=name, parent=parent,
                     elevation=elevation, height=height)


@mcp.tool()
def bim_create_wall(doc_name: DrawingName, spec: Annotated[BimWallSpec, Field(description="Wall definition: base, width, height, align, level; lengths in mm.")],
                    name: DrawingName = "Wall") -> ContractResponse:
    """Create a native parametric Arch Wall from points, an edge-path object or a solid, optionally inside a Level.

    Document-global mm. Straight 4000 mm wall, width 200, height 2800 gives V = 2.24e9 mm^3. Invalid or
    unsupported bases (faces, zero-length segments, wrong object type) fail without leaving objects behind.
    Points create a native Draft base reported as data.base_created.
    """
    return _bim_call("create_wall", doc_name=doc_name, spec=spec.model_dump(), name=name)


@mcp.tool()
def bim_inspect(doc_name: DrawingName, obj_name: DrawingName | None = None,
                limit: Annotated[int, Field(strict=True, ge=1, le=256, description="Maximum listed objects (hierarchy overview), 1..256.")] = 64,
                ) -> ContractResponse:
    """Read the bounded BIM hierarchy (omit obj_name) or one Arch object: kind, IfcType, level/building, host, material, quantities.

    Quantities (volume mm^3, global bbox, wall width/height/length) come from the current shape; no recompute. A touched
    object fails with geometry_not_ready; non-Arch objects fail with invalid_arguments.
    """
    return _bim_call("inspect", doc_name=doc_name, obj_name=obj_name, limit=limit)


@mcp.tool()
def bim_set_containment(
        doc_name: DrawingName, obj_name: DrawingName,
        container: Annotated[DrawingName | None, Field(description="Internal Name of the target container, or omit to release the object from its container. Components accept a level or building; structure kinds follow the project > site > building > level hierarchy.")] = None,
) -> ContractResponse:
    """Move a BIM object into another container or release it (B02); a generated wall base moves with its wall.

    Hierarchy is checked before any change: wrong container kind or a cycle fails with invalid_arguments.
    Moving to the current container or releasing an uncontained object is a no-op with a warning.
    Undo/redo restores the previous containment.
    """
    return _bim_call("set_containment", doc_name=doc_name, obj_name=obj_name, container=container)


@mcp.tool()
def bim_create_structure_element(
        doc_name: DrawingName,
        kind: Annotated[Literal["column", "beam", "slab"], Field(description="Arch Structure preset; sets IfcType Column, Beam or Slab.")],
        length: BimLength, width: BimLength, height: BimLength,
        position: Annotated[BimPoint | None, Field(description="Document-global XYZ of the bottom-centre of the box in mm; default [0,0,0].")] = None,
        rotation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Rotation about global Z in degrees.")] = 0.0,
        name: DrawingName = "Structure",
        level: Annotated[DrawingName | None, Field(description="Optional internal Name of a Level that will contain the element.")] = None,
) -> ContractResponse:
    """Create a native parametric Arch column, beam or slab as a box: length along local X, width along Y, height along Z (mm).

    Anchors (position): column and slab are centred in XY and rise from its z; a beam starts at position along +X and
    is centred in Y and Z. Column 300x300x3000 gives V = 2.7e8 mm^3, slab
    6000x4000x300 gives 7.2e9 mm^3. Edit later via set_properties (Length/Width/Height) or set_placement.
    """
    return _bim_call("create_structure_element", doc_name=doc_name, kind=kind, length=length, width=width, height=height,
                     position=position, rotation=rotation, name=name, level=level)


@mcp.tool()
def bim_create_element(
        doc_name: DrawingName,
        kind: Annotated[Literal["panel", "curtain_wall", "frame", "equipment", "railing"], Field(description=(
            "panel: plate length x width x thickness; curtain_wall: mullion/panel facade along polyline points with height; "
            "frame: closed polygon points swept with a rectangular profile; equipment: box length x width x height; "
            "railing: native railings along both sides of an existing Arch Stairs object."))],
        position: Annotated[BimPoint | None, Field(description="Document-global XYZ of the element origin in mm; default [0,0,0]. Not for railing (it follows its stairs).")] = None,
        rotation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Rotation about global Z in degrees.")] = 0.0,
        length: Annotated[BimLength | None, Field(description="panel/equipment: size along local X in mm.")] = None,
        width: Annotated[BimLength | None, Field(description="panel/equipment: size along local Y in mm.")] = None,
        height: Annotated[BimLength | None, Field(description="equipment/curtain_wall: size along Z in mm.")] = None,
        thickness: Annotated[BimLength | None, Field(description="panel: thickness along Z in mm.")] = None,
        points: Annotated[list[BimPoint] | None, Field(min_length=2, max_length=256, description="curtain_wall (>=2) / frame (>=3, closed polygon): global XYZ path points in mm.")] = None,
        profile_width: Annotated[BimLength | None, Field(description="frame: profile width in mm.")] = None,
        profile_height: Annotated[BimLength | None, Field(description="frame: profile height in mm.")] = None,
        vertical_sections: Annotated[int | None, Field(strict=True, ge=1, le=200, description="curtain_wall: number of vertical sections.")] = None,
        horizontal_sections: Annotated[int | None, Field(strict=True, ge=1, le=200, description="curtain_wall: number of horizontal sections.")] = None,
        stairs_name: Annotated[DrawingName | None, Field(description="railing: internal Name of an Arch Stairs object (see bim_create_stairs).")] = None,
        name: DrawingName = "Element",
        level: Annotated[DrawingName | None, Field(description="Optional internal Name of a Level that will contain the element.")] = None,
) -> ContractResponse:
    """Create a native Arch panel, curtain wall, frame, equipment or stair railing (B16-B18); each kind takes only its own parameters.

    Fence, truss, pipe, rebar and other specialist parts: bim_create_specialist. A failed creation removes helper objects again.
    Errors: invalid_arguments (missing/foreign parameters, not a Stairs object), invalid_geometry, operation_failed.
    """
    return _bim_call("create_element", doc_name=doc_name, kind=kind, position=position, rotation=rotation, length=length, width=width,
                     height=height, thickness=thickness, points=points, profile_width=profile_width, profile_height=profile_height,
                     vertical_sections=vertical_sections, horizontal_sections=horizontal_sections, stairs_name=stairs_name,
                     name=name, level=level)


@mcp.tool()
def bim_create_specialist(
        doc_name: DrawingName,
        kind: Annotated[Literal["fence", "truss", "pipe", "pipe_connector", "rebar", "structural_system", "panel_cut", "panel_sheet"], Field(description=(
            "fence: a section and a post solid repeated along a path; truss: between 2 points; pipe: along points; pipe_connector: "
            "joins 2-3 Arch pipes; rebar: bars from a sketch inside a solid host; structural_system: copies of a solid on an axis "
            "grid; panel_cut: flat outline of an Arch panel; panel_sheet: cuts laid out on a sheet."))],
        section_name: Annotated[DrawingName | None, Field(description="fence: solid used as one section; its length along X sets the section spacing.")] = None,
        post_name: Annotated[DrawingName | None, Field(description="fence: solid used as post.")] = None,
        path_name: Annotated[DrawingName | None, Field(description="fence: wire or line the fence follows.")] = None,
        points: Annotated[list[BimPoint] | None, Field(min_length=2, max_length=256, description="truss (exactly 2) / pipe (>=2): global XYZ points in mm.")] = None,
        height_start: Annotated[BimLength | None, Field(description="truss: height at the start in mm.")] = None,
        height_end: Annotated[BimLength | None, Field(description="truss: height at the end in mm.")] = None,
        rod_diameter: Annotated[BimLength | None, Field(description="truss: diameter of the web rods in mm.")] = None,
        strut_width: Annotated[BimLength | None, Field(description="truss: width of top and bottom strut in mm.")] = None,
        strut_height: Annotated[BimLength | None, Field(description="truss: height of top and bottom strut in mm.")] = None,
        rod_sections: Annotated[int | None, Field(strict=True, ge=1, le=200, description="truss: number of web sections.")] = None,
        diameter: Annotated[BimLength | None, Field(description="pipe: outer diameter; rebar: bar diameter; mm.")] = None,
        wall_thickness: Annotated[BimLength | None, Field(description="pipe: wall thickness in mm (below half the diameter); null = solid.")] = None,
        pipe_names: Annotated[list[DrawingName] | None, Field(min_length=2, max_length=3, description="pipe_connector: 2 or 3 pipes whose ends meet.")] = None,
        radius: Annotated[BimLength | None, Field(description="pipe_connector: bend radius in mm; null = automatic.")] = None,
        host_name: Annotated[DrawingName | None, Field(description="rebar: solid that is reinforced.")] = None,
        sketch_name: Annotated[DrawingName | None, Field(description="rebar: sketch with the bar line.")] = None,
        amount: Annotated[int | None, Field(strict=True, ge=1, le=1000, description="rebar: number of bars, default 1.")] = None,
        offset: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e6, description="rebar: concrete cover in mm, default 30.")] = None,
        base_name: Annotated[DrawingName | None, Field(description="structural_system: solid that is repeated, e.g. a column.")] = None,
        axis_names: Annotated[list[DrawingName] | None, Field(min_length=1, max_length=3, description="structural_system: 1-3 axis objects (bim_create_axes).")] = None,
        panel_name: Annotated[DrawingName | None, Field(description="panel_cut: Arch panel (bim_create_element kind=panel).")] = None,
        panel_cut_names: Annotated[list[DrawingName] | None, Field(min_length=1, max_length=64, description="panel_sheet: panel cuts to place.")] = None,
        sheet_width: Annotated[BimLength | None, Field(description="panel_sheet: sheet width in mm, default 1000.")] = None,
        sheet_height: Annotated[BimLength | None, Field(description="panel_sheet: sheet height in mm, default 1000.")] = None,
        name: DrawingName = "Part",
        level: Annotated[DrawingName | None, Field(description="Optional internal Name of a Level that will contain the part.")] = None,
) -> ContractResponse:
    """Create a native Arch fence or specialist part (truss, pipe, pipe connector, rebar, structural system, panel cut/sheet).

    Each kind takes only its own parameters. Geometry comes from points or existing objects, so there is no position or rotation.
    A failed creation removes helper objects again. Panel cuts and sheets are flat outlines without volume. Not a structural
    design or code check. Errors: invalid_arguments, invalid_geometry, operation_failed.
    """
    return _bim_call("create_specialist", doc_name=doc_name, kind=kind, section_name=section_name, post_name=post_name,
                     path_name=path_name, points=points, height_start=height_start, height_end=height_end,
                     rod_diameter=rod_diameter, strut_width=strut_width, strut_height=strut_height, rod_sections=rod_sections,
                     diameter=diameter, wall_thickness=wall_thickness, pipe_names=pipe_names, radius=radius, host_name=host_name,
                     sketch_name=sketch_name, amount=amount, offset=offset, base_name=base_name, axis_names=axis_names,
                     panel_name=panel_name, panel_cut_names=panel_cut_names, sheet_width=sheet_width, sheet_height=sheet_height,
                     name=name, level=level)


@mcp.tool()
def bim_create_opening(
        doc_name: DrawingName,
        host: Annotated[DrawingName, Field(description="Internal Name of the hosting wall (straight, connected edge-path base, identity placement).")],
        preset: Annotated[str, Field(min_length=1, max_length=64, description="Native window/door preset, e.g. 'Open 1-pane', 'Fixed', 'Simple door', 'Glass door', 'Opening only'; unknown names list the valid presets.")],
        width: BimLength, height: BimLength,
        offset: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e8, description="Distance in mm along the wall base from its start to the opening's left edge.")],
        sill: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e8, description="Height in mm of the opening bottom above the wall base.")] = 0.0,
        name: DrawingName = "Opening",
        level: Annotated[DrawingName | None, Field(description="Optional Level Name; default is the host wall's level.")] = None,
) -> ContractResponse:
    """Create a native window or door in a wall: the wall volume is reduced by width x height x wall thickness.

    The opening must lie completely within one straight wall segment and below the wall top; otherwise
    invalid_arguments, and a void that does not match the expectation fails with invalid_geometry (rolled back).
    Reports void_volume_mm3 and the host volume before/after. Door presets set IfcType Door.
    """
    return _bim_call("create_opening", doc_name=doc_name, host=host, preset=preset, width=width, height=height,
                     offset=offset, sill=sill, name=name, level=level)


@mcp.tool()
def bim_set_hosting(
        doc_name: DrawingName, obj_name: DrawingName,
        host: Annotated[DrawingName | None, Field(description="Internal Name of the new host wall/structure, or omit to release the opening (host volume becomes whole again).")] = None,
) -> ContractResponse:
    """Attach a window or door to a host or release it; reports the volume of every affected host before and after.

    A host that the opening does not intersect fails with invalid_geometry and is rolled back. Undo/redo restore it.
    """
    return _bim_call("set_hosting", doc_name=doc_name, obj_name=obj_name, host=host)


class BimRoofEdge(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    angle: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=90, description="Slope in degrees from horizontal; 90 makes a vertical gable edge (run ignored).")]
    run: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=1e-3, le=1e8, description="Horizontal run in mm; required unless angle is 90.")] = None


@mcp.tool()
def bim_create_roof(
        doc_name: DrawingName,
        base: Annotated[DrawingName, Field(description="Internal Name of a closed planar wire object (e.g. a Draft rectangle/wire without face).")],
        thickness: BimLength,
        angle: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, lt=90, description="Uniform slope in degrees from horizontal for every edge; give with run, or use edges.")] = None,
        run: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=1e-3, le=1e8, description="Uniform horizontal run in mm; give with angle.")] = None,
        edges: Annotated[list[BimRoofEdge] | None, Field(min_length=3, max_length=64, description="Per-edge {angle, run} in wire order of the base (count must equal the edge count); instead of angle/run.")] = None,
        overhang: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e8, description="Eave overhang in mm.")] = 0.0,
        name: DrawingName = "Roof",
        level: Annotated[DrawingName | None, Field(description="Optional Level Name that will contain the roof.")] = None,
) -> ContractResponse:
    """Create a native Arch roof from a closed wire: one slope for all edges (angle, run) or per edge (edges).

    Open or multi-wire profiles fail with invalid_arguments (the native roof would be silently empty). Reports
    rise_expected_mm = max(run*tan(angle)), the native rise, and roof_height_mm (= rise + thickness/cos(angle) for a fully
    developed slope). A 6000x4000 rectangle with 30 deg and run 2000 gives rise 1154.7 mm; edges with 90 deg make gables.
    """
    fields = None if edges is None else [item.model_dump(exclude_none=True) for item in edges]
    return _bim_call("create_roof", doc_name=doc_name, base=base, thickness=thickness, angle=angle, run=run, edges=fields,
                     overhang=overhang, name=name, level=level)


@mcp.tool()
def bim_create_stairs(
        doc_name: DrawingName,
        length: BimLength, width: BimLength, height: BimLength,
        steps: Annotated[int, Field(strict=True, ge=2, le=200, description="Number of risers.")],
        position: Annotated[BimPoint | None, Field(description="Document-global XYZ of the flight start in mm; default [0,0,0].")] = None,
        rotation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Rotation about global Z in degrees.")] = 0.0,
        name: DrawingName = "Stairs",
        level: Annotated[DrawingName | None, Field(description="Optional Level Name; the stair height is compared with the level height.")] = None,
        flight: Annotated[Literal["Straight", "HalfTurnLeft", "HalfTurnRight"], Field(description="Straight run or U-turn (half turn) with an intermediate landing.")] = "Straight",
        landing: Annotated[Literal["None", "At center"], Field(description="Intermediate landing; required for half-turn flights.")] = "None",
) -> ContractResponse:
    """Create a native stair flight: length = horizontal run (local +X), width extends to local -Y, height = total rise (mm).

    Reports riser_height_mm = height/steps, tread_depth_mm (straight: length/(steps-1); with a landing Arch sets 200 mm),
    Blondel 2r+t (warning outside 580..660 mm) and, with a level, whether height equals the level height.
    Example: 4000 x 1000 x 3000 with 17 steps: riser 176.5, tread 250. Half turns turn about the landing.
    """
    return _bim_call("create_stairs", doc_name=doc_name, length=length, width=width, height=height, steps=steps,
                     position=position, rotation=rotation, name=name, level=level, flight=flight, landing=landing)


@mcp.tool()
def bim_create_axes(
        doc_name: DrawingName,
        positions: Annotated[list[DraftCoordinate], Field(min_length=1, max_length=64, description="Absolute axis positions in mm, strictly ascending (converted to Arch's incremental Distances).")],
        length: BimLength,
        direction: Annotated[Literal["x", "y"], Field(description="x: lines parallel to Y at x=position; y: lines parallel to X at y=position.")] = "x",
        name: DrawingName = "Axes",
) -> ContractResponse:
    """Create parallel structural axes; returns the global start/end point of every line so walls can be aligned to them."""
    return _bim_call("create_axes", doc_name=doc_name, positions=positions, length=length, direction=direction, name=name)


class BimEditChanges(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    width: BimLength | None = Field(default=None, description="Wall thickness or structure width in mm.")
    height: BimLength | None = Field(default=None, description="Wall or structure height in mm.")
    length: BimLength | None = Field(default=None, description="Structure length in mm (not for walls: a wall's length follows its base).")
    align: BimAlign | None = Field(default=None, description="Wall side of the base path.")
    elevation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)] | None = Field(default=None, description="Level elevation in mm (levels only; existing members move with the level).")
    points: Annotated[list[BimPoint], Field(min_length=2, max_length=64)] | None = Field(
        default=None, description="New document-global base polyline of a wall created by bim_create_wall from points.")


@mcp.tool()
def bim_edit_element(
        doc_name: DrawingName, obj_name: DrawingName,
        changes: Annotated[BimEditChanges, Field(description="Fields to change; walls: width, height, align, points; structure elements: length, width, height; levels: elevation, height (existing members move with the level in global coordinates).")],
) -> ContractResponse:
    """Edit native parameters of a BIM wall or structure element with validation, recompute and rollback (B11).

    Reports volume_before_mm3/volume_after_mm3 (wall 6000 long, t=200: height 2800 -> 3000 raises V from 3.36e9 to 3.6e9).
    A layered-material wall refuses a width change (reassign layers). Unknown/disallowed fields give invalid_arguments.
    """
    fields = changes.model_dump(exclude_none=True)
    return _bim_call("edit_element", doc_name=doc_name, obj_name=obj_name, changes=fields)


class BimIfcProperty(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Annotated[str, Field(min_length=1, max_length=128, description="Property name, e.g. FireRating.")]
    pset: Annotated[str, Field(max_length=128, description="Property set name, e.g. Pset_WallCommon.")] = ""
    type: Literal["IfcLabel", "IfcText", "IfcIdentifier", "IfcBoolean", "IfcInteger", "IfcReal", "IfcLengthMeasure",
                  "IfcAreaMeasure", "IfcVolumeMeasure", "IfcPositiveLengthMeasure"] = "IfcLabel"
    value: Annotated[str | bool | int | float, Field(description="Value; an empty string removes the property.")] = ""


@mcp.tool()
def bim_set_ifc(
        doc_name: DrawingName, obj_name: DrawingName,
        ifc_type: Annotated[str | None, Field(min_length=1, max_length=64, description="IfcType to set, e.g. 'Wall', 'Column'; an invalid value lists valid choices.")] = None,
        properties: Annotated[list[BimIfcProperty] | None, Field(max_length=256, description="IFC properties to set/merge.")] = None,
        replace: Annotated[bool, Field(description="True drops all IFC properties that are not listed.")] = False,
) -> ContractResponse:
    """Read or set the IFC type and IFC properties of a BIM component (B22); with no change fields it only reads.

    Returns ifc_type and all properties as {pset, name, type, value}. The values are exported by the IFC export (14d).
    """
    fields = None if properties is None else [item.model_dump() for item in properties]
    return _bim_call("set_ifc", doc_name=doc_name, obj_name=obj_name, ifc_type=ifc_type, properties=fields, replace=replace)


class BimMaterialLayer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Annotated[str, Field(min_length=1, max_length=128, description="Layer material name (created or reused).")]
    thickness: BimLength


@mcp.tool()
def bim_set_material(
        doc_name: DrawingName, obj_name: DrawingName,
        name: Annotated[str | None, Field(min_length=1, max_length=128, description="Single material name; created or reused by label.")] = None,
        layers: Annotated[list[BimMaterialLayer] | None, Field(min_length=2, max_length=16, description="Wall layers, outside to inside; thicknesses must sum to the wall width.")] = None,
        color: Annotated[list[Annotated[float, Field(strict=True, ge=0, le=1)]] | None, Field(min_length=3, max_length=3, description="RGB 0..1 for a single material.")] = None,
        density: Annotated[str | None, Field(pattern=r"^\d+(\.\d+)? kg/m\^3$", description="Single-material density, e.g. '2400 kg/m^3'.")] = None,
) -> ContractResponse:
    """Assign a material (name), a layered wall material (layers) or release the material when both are omitted (B21).

    Layer sums that differ from the wall width fail with invalid_arguments (Arch would otherwise silently resize the
    wall). Reports the material, volume before/after and the solid count (one solid per layer).
    """
    fields = None if layers is None else [item.model_dump() for item in layers]
    return _bim_call("set_material", doc_name=doc_name, obj_name=obj_name, name=name, layers=fields, color=color, density=density)


@mcp.tool()
def bim_quantities(
        doc_name: DrawingName,
        obj_name: Annotated[DrawingName | None, Field(description="Element or container (project/site/building/level); omit for the whole document.")] = None,
        limit: Annotated[int, Field(strict=True, ge=1, le=256, description="Maximum element rows returned.")] = 64,
) -> ContractResponse:
    """Read quantities (B30): per element volume (net of openings), wall length and side area, and totals by kind.

    Read-only; the totals always cover all elements even when the rows are truncated by limit.
    """
    return _bim_call("quantities", doc_name=doc_name, obj_name=obj_name, limit=limit)


@mcp.tool()
def bim_create_axis_system(
        doc_name: DrawingName,
        axes: Annotated[list[DrawingName], Field(min_length=1, max_length=16, description="Internal Names of axes objects made by bim_create_axes.")],
        name: DrawingName = "AxisSystem",
) -> ContractResponse:
    """Group axes objects into a native Arch axis system (B03); other object kinds fail with invalid_arguments."""
    return _bim_call("create_axis_system", doc_name=doc_name, axes=axes, name=name)


@mcp.tool()
def bim_create_grid(
        doc_name: DrawingName,
        width: BimLength, height: BimLength,
        rows: Annotated[int, Field(strict=True, ge=1, le=200, description="Number of rows.")],
        columns: Annotated[int, Field(strict=True, ge=1, le=200, description="Number of columns.")],
        position: Annotated[BimPoint | None, Field(description="Document-global XYZ origin in mm; default [0,0,0].")] = None,
        name: DrawingName = "Grid",
        row_sizes: Annotated[list[BimLength] | None, Field(max_length=200, description="Optional row heights in mm (one per row, summing to height); rows run towards -Y.")] = None,
        column_sizes: Annotated[list[BimLength] | None, Field(max_length=200, description="Optional column widths in mm (one per column, summing to width).")] = None,
) -> ContractResponse:
    """Create a native Arch grid of rows x columns cells spanning width (X) x height (Y) mm (B03); the span is verified.

    Optional row_sizes/column_sizes give unequal cells (the grid line positions are returned as x_lines_mm/y_lines_mm).
    """
    return _bim_call("create_grid", doc_name=doc_name, width=width, height=height, rows=rows, columns=columns,
                     position=position, name=name, row_sizes=row_sizes, column_sizes=column_sizes)


class BimScheduleRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: Annotated[str, Field(min_length=1, max_length=128, description="Row label.")]
    quantity: Literal["count", "volume", "length", "area"] = Field(description="count; volume in m^3; length in m and area in m^2 (walls only).")
    objects: Annotated[list[DrawingName], Field(min_length=1, max_length=256, description="Element or container (project/site/building/level) Names; containers expand to their elements.")]
    kind: Annotated[str | None, Field(max_length=32, description="Optional element kind filter, e.g. 'wall', 'structure', 'window'.")] = None
    ifc_type: Annotated[str | None, Field(max_length=64, description="Optional IfcType filter, e.g. 'Wall', 'Window', 'Slab'.")] = None
    material: Annotated[str | None, Field(max_length=128, description="Optional material label filter (elements with that material).")] = None


@mcp.tool()
def bim_create_space(
        doc_name: DrawingName,
        name: DrawingName = "Space",
        walls: Annotated[list[DrawingName] | None, Field(min_length=3, max_length=64, description="Closed ring of wall Names; their inner faces bound the room (convex rooms). Give walls or base.")] = None,
        base: Annotated[DrawingName | None, Field(description="Internal Name of one closed solid that is the room volume. Give walls or base.")] = None,
        level: Annotated[DrawingName | None, Field(description="Optional Level Name that will contain the space.")] = None,
) -> ContractResponse:
    """Create a native Arch space (room, B20) and report its floor area (area_mm2 / area_m2).

    From four walls (centre line 6000x4000, t=200) the interior is 5800x3800 = 22.04 m^2. A room that is not enclosed
    (an open wall ring) fails with invalid_geometry and is rolled back.
    """
    return _bim_call("create_space", doc_name=doc_name, name=name, walls=walls, base=base, level=level)


@mcp.tool()
def bim_create_schedule(
        doc_name: DrawingName,
        name: DrawingName,
        rows: Annotated[list[BimScheduleRow], Field(min_length=1, max_length=32, description="Schedule rows.")],
) -> ContractResponse:
    """Create a native Arch schedule as a spreadsheet (B31) and return the rows with their values.

    Values are checked against the element quantities of bim_quantities (native output is rounded to 2 decimals), e.g.
    four walls: volume 11.2 m^3, length 20 m, area 56 m^2. Use read_spreadsheet on the returned sheet for the cells.
    """
    return _bim_call("create_schedule", doc_name=doc_name, name=name, rows=[row.model_dump(exclude_none=True) for row in rows])


@mcp.tool()
def bim_create_section_plane(
        doc_name: DrawingName,
        plane: Annotated[Literal["xy", "xz", "yz"], Field(description="Plane orientation; normal z, y or x respectively.")],
        offset: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9, description="Position in mm along the plane normal.")],
        objects: Annotated[list[DrawingName], Field(min_length=1, max_length=256, description="Elements or containers to cut.")],
        name: DrawingName = "Section",
) -> ContractResponse:
    """Create a native Arch section plane (B32) and report the cut regions per element (area and extents in mm).

    A yz plane at x=3000 through a 6000x4000 wall ring cuts two walls, each 200 mm wide and 2800 mm high. A plane that
    cuts none of the elements fails with invalid_arguments. The plane can be used with the TechDraw tools and exports.
    """
    return _bim_call("create_section_plane", doc_name=doc_name, plane=plane, offset=offset, objects=objects, name=name)


@mcp.tool()
def bim_create_section_view(
        doc_name: DrawingName,
        page: Annotated[DrawingName, Field(description="Internal Name of an existing TechDraw page (techdraw_create_page).")],
        section_plane: Annotated[DrawingName, Field(description="Internal Name of a BIM section plane (bim_create_section_plane).")],
        scale: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.001, le=1000, description="View scale.")] = 1.0,
        x: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e5, le=1e5, description="View X on the page in mm.")] = 100.0,
        y: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e5, le=1e5, description="View Y on the page in mm.")] = 100.0,
        name: DrawingName = "SectionView",
) -> ContractResponse:
    """Place a native Arch section view (TechDraw DrawViewArch) of a BIM section plane on a TechDraw page (B32).

    Requires the FreeCAD GUI session (the Arch drawing is rendered there); an empty drawing fails with invalid_geometry.
    Returns path_count and the drawing extent in page units.
    """
    return _bim_call("create_section_view", doc_name=doc_name, page=page, section_plane=section_plane, scale=scale, x=x, y=y, name=name)


IfcPath = Annotated[str, Field(min_length=1, max_length=4096, description="Absolute path of a .ifc file on the FreeCAD host.")]


@mcp.tool()
def bim_export_ifc(
        doc_name: DrawingName,
        objects: Annotated[list[DrawingName], Field(min_length=1, max_length=64, description="Internal Names of BIM objects or containers (project/site/building/level/elements).")],
        path: IfcPath,
        overwrite: Annotated[bool, Field(strict=True, description="Replace an existing file; default false (file_exists).")] = False,
) -> ContractResponse:
    """Export BIM objects to an IFC4 file with the native exporter (B40) and read the file back for verification.

    The file is staged and published atomically. The answer holds the schema (always IFC4), entity counts per type, the
    spatial structure (project/building/storey) and, per element, the IFC geometry volume in mm^3 compared with the model
    volume (verified=false plus warnings on deviations above 0.5% or unmatched elements). Files are outside undo/rollback.
    """
    return _bim_call("export_ifc", doc_name=doc_name, objects=objects, path=path, overwrite=overwrite)


@mcp.tool()
def bim_inspect_ifc(path: IfcPath) -> ContractResponse:
    """Inspect an IFC file without importing it (B41, IfcOpenShell): schema, entity counts per element type, spatial
    structure, and per-element geometry volumes in mm^3. A damaged or foreign file fails with invalid_ifc."""
    return _bim_call("inspect_ifc", path=path)


@mcp.tool()
def bim_import_ifc(doc_name: DrawingName, path: IfcPath) -> ContractResponse:
    """Import an IFC file with the NativeIFC importer (B42) as one geometry-only IFC project object.

    Documented loss: walls, levels, openings, materials and properties are not recreated as editable bim_* objects. The
    imported solid volume is compared with the IFC geometry (deviation, verified). The legacy IFC importer is broken on
    FreeCAD 1.1.4 and is not used.
    """
    return _bim_call("import_ifc", doc_name=doc_name, path=path)


MeshCoordinate = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e6, le=1e6)]
MeshVertex = Annotated[list[MeshCoordinate], Field(min_length=3, max_length=3, description="XYZ vertex in document-global mm, each component within +-1e6.")]
MeshTriangle = Annotated[list[MeshVertex], Field(min_length=3, max_length=3, description="Three document-global XYZ vertices in mm.")]
MeshFacets = Annotated[list[MeshTriangle], Field(min_length=1, max_length=100000, description="Explicit triangular mesh; defects are allowed for diagnosis/repair.")]
MeshLinear = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-3, le=1e6,
    description="Absolute linear triangulation deflection in mm, 1e-3..1e6; must also be at least 1e-4 of the shape bounding box diagonal.")]
MeshAngle = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.05, le=3.141592653589793, description="Absolute angular triangulation deflection in radians, 0.05..pi.")]
MeshAreaTolerance = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e12, description="Degenerate facet area threshold in mm squared, 0..1e12.")]
MeshSewing = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-6, le=100, description="Sewing tolerance in mm, 1e-6..100.")]


def _mesh_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.mesh_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def mesh_create(doc_name: DrawingName, facets: MeshFacets, name: DrawingName = "Mesh") -> ContractResponse:
    """Create a native mesh from bounded document-global triangles in mm; open/defective input stays diagnosable."""
    return _mesh_call("create_mesh", doc_name=doc_name, facets=facets, name=name)


@mcp.tool()
def mesh_inspect(doc_name: DrawingName, obj_name: DrawingName, area_tolerance: MeshAreaTolerance = 1e-12) -> ContractResponse:
    """Read facet/point/component counts, global bbox, closure, orientation and defect counts without recompute."""
    return _mesh_call("inspect_mesh", doc_name=doc_name, obj_name=obj_name, area_tolerance=area_tolerance)


@mcp.tool()
def mesh_from_shape(doc_name: DrawingName, obj_name: DrawingName, linear_deflection: MeshLinear = 0.1,
                    angular_deflection: MeshAngle = 0.5, name: DrawingName = "Mesh") -> ContractResponse:
    """Triangulate valid Shape with absolute linear mm/angular rad tolerances; static result, no source dependency."""
    return _mesh_call("from_shape", doc_name=doc_name, obj_name=obj_name, linear_deflection=linear_deflection,
                      angular_deflection=angular_deflection, name=name)


@mcp.tool()
def mesh_repair(doc_name: DrawingName, obj_name: DrawingName,
                remove_duplicates: Annotated[bool, Field(strict=True, description="Remove geometrically identical triangles regardless of winding.")] = True,
                remove_degenerate: Annotated[bool, Field(strict=True, description="Remove triangles at or below area_tolerance in mm squared.")] = True,
                orient_normals: Annotated[bool, Field(strict=True, description="Harmonize facet normals and orient closed components outward.")] = True,
                max_hole_edges: Annotated[int, Field(strict=True, ge=0, le=10000, description="Maximum boundary edges per filled hole; zero disables filling.")] = 0,
                area_tolerance: MeshAreaTolerance = 1e-12,
                require_closed: Annotated[bool, Field(strict=True, description="Reject and roll back repair if any component remains open.")] = False) -> ContractResponse:
    """Repair on a copy then replace original inside transaction; report before/after defects and bounds. Reject nonmanifold/self-intersection repair."""
    return _mesh_call("repair_mesh", doc_name=doc_name, obj_name=obj_name, remove_duplicates=remove_duplicates,
                      remove_degenerate=remove_degenerate, orient_normals=orient_normals, max_hole_edges=max_hole_edges,
                      area_tolerance=area_tolerance, require_closed=require_closed)


@mcp.tool()
def mesh_to_shape(doc_name: DrawingName, obj_name: DrawingName,
                  target: Annotated[Literal["shape", "solid"], Field(description="Faceted BRep target; solid requires one closed outward-oriented component.")] = "solid",
                  tolerance: MeshSewing = 0.01, name: DrawingName = "MeshShape") -> ContractResponse:
    """Create static faceted BRep; solid requires one closed outward-oriented defect-free component. Sewing tolerance in mm."""
    return _mesh_call("to_shape", doc_name=doc_name, obj_name=obj_name, target=target, tolerance=tolerance, name=name)


class StepExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["step"] = Field(description="Native colored structured STEP in mm.")
    step_schema: Literal["AP214", "AP242"] = Field(description="Explicit schema; native output header must match, no downgrade.")


class StlExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["stl"] = Field(description="Triangular STL using explicit mm convention.")
    encoding: Literal["ascii", "binary"] = Field(description="Explicit ASCII or binary STL encoding.")
    linear_deflection: MeshLinear = 0.1
    angular_deflection: MeshAngle = 0.5


class ObjExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["obj"] = Field(description="Triangular OBJ; geometry only, explicit mm convention.")
    linear_deflection: MeshLinear = 0.1
    angular_deflection: MeshAngle = 0.5


class ThreeMfExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["3mf"] = Field(description="3MF triangle mesh in millimeter; all selected objects merge into one mesh (no colors/materials/hierarchy).")
    linear_deflection: MeshLinear = 0.1
    angular_deflection: MeshAngle = 0.5


class IgesExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["iges"] = Field(description="Native IGES BRep geometry in millimeter (.iges/.igs); colors and structure are not guaranteed.")


class PlanarExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["dxf", "svg"] = Field(description="Native planar lines/polylines/circles/arcs in global XY at Z=0, mm.")


ExchangeOptions = Annotated[StepExchange | StlExchange | ObjExchange | ThreeMfExchange | IgesExchange | PlanarExchange,
                            Field(discriminator="format", description="Explicit format-specific options; no native-default schema fallback.")]


def _exchange_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.exchange_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=result["references"], warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def exchange_export(doc_name: DrawingName,
                    obj_names: Annotated[list[DrawingName], Field(min_length=1, max_length=100, description="Explicit unique selection; do not include both parent container and child.")],
                    path: Annotated[str, Field(strict=True, description="Absolute matching output path with existing parent; atomic publication.")],
                    options: ExchangeOptions,
                    overwrite: Annotated[bool, Field(strict=True, description="Explicit overwrite; false protects existing files, including publication races.")] = False) -> ContractResponse:
    """Export explicit geometry with checked STEP schema, IGES, 3MF/STL/OBJ meshes (absolute triangulation tolerances) or bounded planar native formats.

    3MF needs a FreeCAD build with the 3MF writer and IGES the native IGES writer; a missing writer fails with unsupported_feature."""
    return _exchange_call("export_model", doc_name=doc_name, obj_names=obj_names, path=path, options=options.model_dump(), overwrite=overwrite)


@mcp.tool()
def exchange_import(doc_name: DrawingName,
                    path: Annotated[str, Field(strict=True, description="Absolute matching nonempty input file, at most 64 MiB.")],
                    format: Annotated[Literal["step", "stl", "obj", "3mf", "iges", "dxf", "svg"], Field(description="Explicit native input format; extension must match (.3mf, .iges/.igs).")],
                    units: Annotated[Literal["mm"], Field(description="Explicit mm convention; STL/OBJ have no reliable intrinsic units.")] = "mm") -> ContractResponse:
    """Import static geometry transactionally with metadata and loss diagnostics; malformed or unsupported geometry rolls back."""
    return _exchange_call("import_model", doc_name=doc_name, path=path, format=format, units=units)


class DrawingSelection(SubelementSelection):
    subelement: str = Field(pattern=r"^(Edge|Vertex)(0|[1-9][0-9]*)$",
                           description="Exact native zero-based projected name from techdraw_list_geometry.")


@mcp.tool()
def techdraw_list_templates() -> ContractResponse:
    """List installed named SVG drawing templates; custom trusted absolute SVG paths are also supported."""
    return _techdraw_call("list_templates")


@mcp.tool()
def techdraw_create_page(doc_name: DrawingName, template: Annotated[str, Field(strict=True, min_length=1,
                         description="Built-in SVG filename or trusted absolute SVG path; explicit width/height in mm.")],
                         name: DrawingName = "Page") -> ContractResponse:
    """Create a native drawing page and SVG template at scale 1:1 in an explicit document."""
    return _techdraw_call("create_page", doc_name=doc_name, template=template, name=name)


@mcp.tool()
def techdraw_create_view(doc_name: DrawingName, page_name: DrawingName,
                         source_names: Annotated[list[DrawingName], Field(min_length=1, max_length=32,
                         description="Unique shape object Names in the page document; sources remain visible.")],
                         direction: Annotated[Vector3, Field(description="Nonzero dimensionless document-global viewing vector [x,y,z].")], x: PaperCoordinate, y: PaperCoordinate,
                         scale: DrawingScale = 1.0, name: DrawingName = "View") -> ContractResponse:
    """Create a native model-linked single projection. Direction is a nonzero document-global viewing vector.

    Coordinates locate the view center on paper; no automatic fit or overlap prevention is promised.
    """
    return _techdraw_call("create_view", doc_name=doc_name, page_name=page_name, source_names=source_names,
                         direction=direction, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_inspect_page(doc_name: DrawingName, page_name: DrawingName) -> ContractResponse:
    """Read bounded native views/layout/title fields without recompute; reject lost or unready sources."""
    return _techdraw_call("inspect_page", doc_name=doc_name, page_name=page_name)


@mcp.tool()
def techdraw_create_projection_group(doc_name: DrawingName, page_name: DrawingName,
    source_names: Annotated[list[DrawingName], Field(min_length=1, max_length=32, description="Unique shape source Names in the page document.")],
        direction: Annotated[Vector3, Field(description="Nonzero document-global front viewing vector.")],
        x: PaperCoordinate, y: PaperCoordinate, scale: DrawingScale = 1.0,
        name: DrawingName = "ProjectionGroup") -> ContractResponse:
    """Create a native first-angle Front/Top/Right projection group with linked model sources."""
    return _techdraw_call("create_projection_group", doc_name=doc_name, page_name=page_name,
                         source_names=source_names, direction=direction, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_create_section(doc_name: DrawingName, page_name: DrawingName, base_view: DrawingName,
        origin: Annotated[Vector3, Field(description="Cut plane origin in document-global mm.")],
        normal: Annotated[Vector3, Field(description="Nonzero cut normal perpendicular to base viewing direction.")],
        x: PaperCoordinate, y: PaperCoordinate, scale: DrawingScale = 1.0,
        name: DrawingName = "Section") -> ContractResponse:
    """Create a model-linked orthogonal native section; reject missing bases, invalid cuts and planes that miss the model."""
    return _techdraw_call("create_section", doc_name=doc_name, page_name=page_name, base_view=base_view,
                         origin=origin, normal=normal, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_create_detail(doc_name: DrawingName, page_name: DrawingName, base_view: DrawingName,
        anchor: Annotated[list[float], Field(min_length=2, max_length=2, description="Unscaled base-view XY mm, Y down.")],
        radius: Annotated[float, Field(gt=0, allow_inf_nan=False, description="Detail circle radius in model mm.")],
        x: PaperCoordinate, y: PaperCoordinate, scale: DrawingScale = 2.0,
        name: DrawingName = "Detail") -> ContractResponse:
    """Create a native circular detail from a same-page model view at an explicit scale."""
    return _techdraw_call("create_detail", doc_name=doc_name, page_name=page_name, base_view=base_view,
                         anchor=anchor, radius=radius, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_list_geometry(doc_name: DrawingName, page_name: DrawingName,
                          view_name: DrawingName) -> ContractResponse:
    """Read projected edges/vertices and issue revision-checked selections; native indices are zero-based.

    Coordinates are unscaled view-local mm, Y down; includes native visible and hidden geometry.
    """
    return _techdraw_call("list_geometry", doc_name=doc_name, page_name=page_name, view_name=view_name)


@mcp.tool()
def techdraw_create_dimension(doc_name: DrawingName, page_name: DrawingName,
        kind: Annotated[Literal["length", "distance", "distance_x", "distance_y", "diameter", "radius", "angle"],
                        Field(description="Native projected model dimension; mm or degrees for angle.")],
        selections: Annotated[list[DrawingSelection], Field(min_length=1, max_length=2,
                    description="Fresh projected selections from techdraw_list_geometry; one same-page view.")],
        x: PaperCoordinate, y: PaperCoordinate, name: DrawingName = "Dimension") -> ContractResponse:
    """Create a genuine model-bound native dimension, never arbitrary text. No silent topology reassignment.

    length = exactly one edge; distance/distance_x/distance_y = one edge or two distinct subelements;
    diameter/radius = one circular edge; angle = two distinct straight edges. A zero-valued (degenerate) result is rejected.
    """
    return _techdraw_call("create_dimension", doc_name=doc_name, page_name=page_name, kind=kind,
                         selections=[selection.model_dump() for selection in selections], x=x, y=y, name=name)


@mcp.tool()
def techdraw_create_annotation(doc_name: DrawingName, page_name: DrawingName,
        text: Annotated[list[Annotated[str, Field(min_length=1, max_length=4096)]], Field(min_length=1, max_length=32, description="Nonempty printed annotation lines.")],
        x: PaperCoordinate, y: PaperCoordinate,
        size: Annotated[float, Field(ge=0.1, le=100, allow_inf_nan=False, description="Printed text height in mm, 0.1..100.")] = 3.5,
        name: DrawingName = "Annotation") -> ContractResponse:
    """Create native drawing text, separate from model-bound measurements."""
    return _techdraw_call("create_annotation", doc_name=doc_name, page_name=page_name, text=text,
                         x=x, y=y, size=size, name=name)


@mcp.tool()
def techdraw_create_leader(doc_name: DrawingName, page_name: DrawingName, view_name: DrawingName,
        points: Annotated[list[Annotated[list[Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)]], Field(min_length=2, max_length=2)]],
                Field(min_length=2, max_length=32, description="View-local paper-mm XY waypoints within +-1000 mm, Y up.")],
        name: DrawingName = "Leader") -> ContractResponse:
    """Create a native leader attached to a same-page model view."""
    return _techdraw_call("create_leader", doc_name=doc_name, page_name=page_name,
                         view_name=view_name, points=points, name=name)


@mcp.tool()
def techdraw_create_bom_table(doc_name: DrawingName, page_name: DrawingName,
        bom_name: Annotated[DrawingName, Field(description="Assembly::BomObject (from assembly_create_bom) or Spreadsheet::Sheet Name in the page document.")],
        x: Annotated[PaperCoordinate, Field(description="Table center x in paper mm from bottom left.")],
        y: Annotated[PaperCoordinate, Field(description="Table center y in paper mm from bottom left.")],
        cell_range: Annotated[str | None, Field(strict=True, pattern=r"^[A-Z]{1,2}[1-9][0-9]{0,5}:[A-Z]{1,2}[1-9][0-9]{0,5}$",
            description="Rectangular range such as A1:D12; null = the source's nonempty range. At most 200 rows x 26 columns.")] = None,
        row_height: Annotated[float, Field(ge=2, le=30, allow_inf_nan=False,
            description="Printed height of the first table row in mm; sets the view scale. Column widths keep the sheet's proportions "
                        "(BOM columns are uniform: a BOM refresh resets widths).")] = 7.0,
        text_size: Annotated[float | None, Field(ge=0.1, le=27, allow_inf_nan=False,
            description="Printed text height in mm, at most 90 % of row_height; null = half the row height.")] = None,
        line_width: Annotated[float, Field(ge=0.05, le=5, allow_inf_nan=False, description="Grid line width in mm.")] = 0.35,
        refresh: Annotated[bool, Field(strict=True, description=(
            "true: update an Assembly::BomObject from the current model first (derived data, outside the undo history; "
            "transaction_conflict during a foreign transaction). Ignored for plain spreadsheets."))] = True,
        name: DrawingName = "BOMTable") -> ContractResponse:
    """Place a native source-linked table (TechDraw spreadsheet view) of a BOM or spreadsheet on a page; one undoable step.

    The whole table must fit on the paper (layout_out_of_paper otherwise); title-block overlap is not checked.
    Errors: empty_bom, limit_exceeded, layout_out_of_paper, transaction_conflict, invalid_arguments.
    """
    return _techdraw_call("create_bom_table", doc_name=doc_name, page_name=page_name, bom_name=bom_name, x=x, y=y,
                          cell_range=cell_range, row_height=row_height, text_size=text_size, line_width=line_width,
                          refresh=refresh, name=name)


@mcp.tool()
def techdraw_create_balloons(doc_name: DrawingName, page_name: DrawingName,
        view_name: Annotated[DrawingName, Field(description="Model view on the page that shows the assembly (the assembly must be one of its sources).")],
        bom_name: Annotated[DrawingName, Field(description="Assembly::BomObject whose Index/Name columns define the position numbers.")],
        items: Annotated[list[Annotated[str, Field(strict=True, min_length=1, max_length=16)]] | None, Field(
            min_length=1, max_length=100, description="BOM Index texts such as ['1','2'] (or '3.1' with level='detail'); null = every row of the level.")] = None,
        assembly_name: Annotated[DrawingName | None, Field(description="Assembly Name; null = the assembly owning the BOM (BomGroup).")] = None,
        level: Annotated[Literal["top", "detail"], Field(description="top = top-level rows only; detail = also sub-assembly rows ('3.1'), anchored at the component inside the sub-assembly.")] = "top",
        positions: Annotated[dict[str, Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=2, max_length=2)]] | None, Field(
            description="Optional bubble centers in paper mm (from bottom left) keyed by Index; others are placed automatically on a frame around the view.")] = None,
        anchors: Annotated[dict[str, Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=3, max_length=3)]] | None, Field(
            description="Optional global [x,y,z] mm anchor points keyed by Index; default = bounding-box center of the row's first component.")] = None,
        shape: Annotated[Literal["Circular", "None", "Triangle", "Inspection", "Hexagon", "Square", "Rectangle", "Line"], Field(description="Bubble shape.")] = "Circular",
        end_type: Annotated[Literal["Filled arrow", "Open arrow", "Tick", "Dot", "Open circle", "Fork", "Filled triangle", "None"], Field(description="Leader end at the anchor.")] = "Dot",
        shape_scale: Annotated[float, Field(ge=0.2, le=5, allow_inf_nan=False, description="Bubble size factor (1 = about 12.6 mm diameter).")] = 1.0,
        refresh: Annotated[bool, Field(strict=True, description="true: update the BOM from the current model first (outside the undo history).")] = True,
        name: DrawingName = "Balloon") -> ContractResponse:
    """Place native position-number balloons (text = BOM Index) anchored at the assembly components on a model view; one undoable step.

    One balloon per Index at the first component of that row. Rows whose component cannot be found are listed in `unmatched`,
    bubbles that find no room on the paper in `unplaced`; nothing is created for them. Occlusion is not checked.
    Errors: not_in_view, balloon_exists, empty_bom, column_missing, limit_exceeded, transaction_conflict, invalid_arguments.
    """
    return _techdraw_call("create_balloons", doc_name=doc_name, page_name=page_name, view_name=view_name, bom_name=bom_name,
                          items=items, assembly_name=assembly_name, level=level, positions=positions, anchors=anchors, shape=shape,
                          end_type=end_type, shape_scale=shape_scale, refresh=refresh, name=name)


@mcp.tool()
def techdraw_update_bom_annotations(doc_name: DrawingName, page_name: DrawingName,
        bom_name: Annotated[DrawingName, Field(description="Assembly::BomObject whose tables and MCP balloons on the page are updated.")],
        refresh: Annotated[bool, Field(strict=True, description="true: update the BOM from the current model first (outside the undo history).")] = True,
        relayout: Annotated[bool, Field(strict=True, description="true: also re-place all bubbles of the BOM's balloons automatically.")] = False,
        ) -> ContractResponse:
    """Refresh the BOM, recompute its tables and re-anchor/renumber the MCP balloons of that BOM on a page; one undoable step.

    Balloons follow their BOM Name (Index text and anchor are updated, the bubble stays unless relayout). Balloons whose
    component or row vanished are kept and listed in `orphaned`; rows without a balloon are listed in `rows_without_balloon`.
    """
    return _techdraw_call("update_bom_annotations", doc_name=doc_name, page_name=page_name, bom_name=bom_name,
                          refresh=refresh, relayout=relayout)


@mcp.tool()
def techdraw_update_page(doc_name: DrawingName, page_name: DrawingName) -> ContractResponse:
    """Recompute the page document and verify projected views and persistent source references."""
    return _techdraw_call("update_page", doc_name=doc_name, page_name=page_name)


@mcp.tool()
def techdraw_set_layout(doc_name: DrawingName, page_name: DrawingName,
                        view_name: Annotated[DrawingName | None, Field(description="Internal Name of a view belonging to this page; omitted for page scale/title fields.")] = None,
                        x: Annotated[PaperCoordinate | None, Field(description="View center x in paper mm from bottom left.", json_schema_extra={"unit": "mm", "coordinate_system": "paper_bottom_left"})] = None,
                        y: Annotated[PaperCoordinate | None, Field(description="View center y in paper mm from bottom left.", json_schema_extra={"unit": "mm", "coordinate_system": "paper_bottom_left"})] = None,
                        scale: Annotated[DrawingScale | None, Field(description="Positive paper/model scale ratio; null leaves unchanged.")] = None,
                        rotation: Annotated[float | None, Field(allow_inf_nan=False,
                        description="View rotation on paper in degrees; requires view_name.")] = None,
                        texts: Annotated[dict[str, str] | None, Field(description="Existing SVG editable-text keys to strings; null leaves unchanged.")] = None,
                        ) -> ContractResponse:
    """Partially edit a view's position/custom scale/rotation or page scale and existing title-block fields."""
    return _techdraw_call("set_layout", doc_name=doc_name, page_name=page_name, view_name=view_name,
                         x=x, y=y, scale=scale, rotation=rotation, texts=texts)


@mcp.tool()
def techdraw_export_page(doc_name: DrawingName, page_name: DrawingName,
                         path: Annotated[str, Field(strict=True, min_length=1,
                         description="Absolute output path matching format; parent must exist.")],
                         format: Annotated[Literal["pdf", "svg"], Field(description="Native drawing output format.")],
                         overwrite: Annotated[bool, Field(strict=True,
                         description="Explicitly permit replacement of an existing file.")] = False) -> ContractResponse:
    """Export current native drawings through TechDrawGui, stage/validate output, and protect existing files.

    Export does not recompute or change document layout and is not document-undoable.
    """
    return _techdraw_call("export_page", doc_name=doc_name, page_name=page_name, path=path,
                         format=format, overwrite=overwrite)


def _assembly_call(function: str, **arguments) -> ContractResponse:
    try:
        arguments = {key: value for key, value in arguments.items() if value is not None}
        result = _conn.call_function("freecad_ai_bridge.assembly_ops", function, **arguments)
        return ContractResponse(status="success", data=result,
                                references=[result["reference"]] if result.get("reference") else [],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def assembly_create(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Explicit owner document Name.")],
    name: Annotated[str, Field(strict=True, min_length=1, max_length=128, description="Requested native Assembly object Name.")] = "Assembly",
) -> ContractResponse:
    """Create a native Assembly with its persistent JointGroup."""
    return _assembly_call("create_assembly", doc_name=doc_name, name=name)


@mcp.tool()
def assembly_add_component(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    source_document: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Open source document Name; external documents must be saved.")],
    source_object: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Source Part, Body, feature, or Assembly Name.")],
    name: Annotated[str, Field(strict=True, min_length=1, max_length=128, description="Requested component link Name.")] = "Component",
    position: Vector3 = [0, 0, 0],  # noqa: B006 - Vector3 default is schema-only and never mutated
    rotation: Annotated[Vector3, Field(description="Parent-local XYZ Euler rotation in degrees.")] = [0, 0, 0],  # noqa: B006 - Vector3 default is schema-only and never mutated
) -> ContractResponse:
    """Insert a local or cross-document source as a native Assembly component link."""
    return _assembly_call("add_component", doc_name=doc_name, assembly_name=assembly_name,
                          source_document=source_document, source_object=source_object, name=name,
                          position=position, rotation=rotation)


@mcp.tool()
def assembly_set_grounded(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    component_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Component link Name in the Assembly.")],
    grounded: Annotated[bool, Field(strict=True, description="True fixes the component; false removes its GroundedJoint.")] = True,
) -> ContractResponse:
    """Create or remove the native GroundedJoint for one component."""
    return _assembly_call("set_grounded", doc_name=doc_name, assembly_name=assembly_name,
                          component_name=component_name, grounded=grounded)


@mcp.tool()
def assembly_create_joint(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    joint_type: Annotated[Literal["fixed", "revolute", "slider", "cylindrical", "ball"], Field(description="Native joint type.")],
    component1: Annotated[str, Field(strict=True, min_length=1, description="First component link Name.")],
    component2: Annotated[str, Field(strict=True, min_length=1, description="Second component link Name.")],
    subelement1: Annotated[str, Field(strict=True, description="First FaceN, EdgeN, VertexN, or empty whole-component connector.")] = "",
    vertex1: Annotated[str, Field(strict=True, description="Optional first connector vertex; defaults to subelement1.")] = "",
    subelement2: Annotated[str, Field(strict=True, description="Second FaceN, EdgeN, VertexN, or empty whole-component connector.")] = "",
    vertex2: Annotated[str, Field(strict=True, description="Optional second connector vertex; defaults to subelement2.")] = "",
    offset1_position: Vector3 = [0, 0, 0],  # noqa: B006 - Vector3 default is schema-only and never mutated
    offset1_rotation: Annotated[Vector3, Field(description="First connector offset XYZ Euler rotation in degrees.")] = [0, 0, 0],  # noqa: B006 - Vector3 default is schema-only and never mutated
    offset2_position: Vector3 = [0, 0, 0],  # noqa: B006 - Vector3 default is schema-only and never mutated
    offset2_rotation: Annotated[Vector3, Field(description="Second connector offset XYZ Euler rotation in degrees.")] = [0, 0, 0],  # noqa: B006 - Vector3 default is schema-only and never mutated
    length_min: Annotated[float | None, Field(description="Optional Slider/Cylindrical minimum travel in mm.")] = None,
    length_max: Annotated[float | None, Field(description="Optional Slider/Cylindrical maximum travel in mm.")] = None,
    angle_min: Annotated[float | None, Field(description="Optional Revolute/Cylindrical minimum angle in degrees.")] = None,
    angle_max: Annotated[float | None, Field(description="Optional Revolute/Cylindrical maximum angle in degrees.")] = None,
    name: Annotated[str, Field(strict=True, min_length=1, max_length=128, description="Requested joint Name.")] = "Joint",
) -> ContractResponse:
    """Create a native persistent joint, resolve both connectors, and solve."""
    return _assembly_call("create_joint", **locals())


@mcp.tool()
def assembly_set_joint(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    joint_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Joint object Name.")],
    suppressed: Annotated[bool | None, Field(strict=True, description="True suppresses, false activates, null leaves unchanged.")] = None,
    offset1_position: Annotated[Vector3 | None, Field(description="Optional first connector offset position [x,y,z] in mm; null leaves it unchanged.")] = None,
    offset1_rotation: Annotated[Vector3 | None, Field(description="Optional first connector XYZ Euler rotation in degrees; null leaves it unchanged.")] = None,
    offset2_position: Annotated[Vector3 | None, Field(description="Optional second connector offset position [x,y,z] in mm; null leaves it unchanged.")] = None,
    offset2_rotation: Annotated[Vector3 | None, Field(description="Optional second connector XYZ Euler rotation in degrees; null leaves it unchanged.")] = None,
    length_min: Annotated[float | None, Field(description="Optional Slider/Cylindrical minimum travel in mm; null leaves unchanged.")] = None,
    length_max: Annotated[float | None, Field(description="Optional Slider/Cylindrical maximum travel in mm; null leaves unchanged.")] = None,
    angle_min: Annotated[float | None, Field(description="Optional Revolute/Cylindrical minimum angle in degrees; null leaves unchanged.")] = None,
    angle_max: Annotated[float | None, Field(description="Optional Revolute/Cylindrical maximum angle in degrees; null leaves unchanged.")] = None,
    clear_limits: Annotated[list[Literal["length_min", "length_max", "angle_min", "angle_max"]] | None, Field(
        description="Limits to remove (unique entries); must not overlap a limit set in the same call; null removes none.")] = None,
) -> ContractResponse:
    """Edit joint suppression, connector offsets, and supported limits (set or clear), then solve."""
    return _assembly_call("set_joint", **locals())


@mcp.tool()
def assembly_set_component_pose(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    component_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Component link Name.")],
    position: Vector3,
    rotation: Annotated[Vector3, Field(description="Parent-local XYZ Euler rotation in degrees.")],
    solve: Annotated[bool, Field(strict=True, description="Run native Assembly solve after applying the discrete pose.")] = True,
) -> ContractResponse:
    """Apply one discrete motion state to a component and normally solve it."""
    return _assembly_call("set_component_pose", doc_name=doc_name, assembly_name=assembly_name,
                          component_name=component_name, position=position, rotation=rotation, solve=solve)


@mcp.tool()
def assembly_inspect(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
) -> ContractResponse:
    """Read component sources, placements, native joints, limits, solver state, and bounded exact DoF."""
    return _assembly_call("inspect_assembly", doc_name=doc_name, assembly_name=assembly_name)


@mcp.tool()
def assembly_check_collisions(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    contact_tolerance: Annotated[float, Field(ge=0, description="Static contact distance tolerance in mm.")] = 0.001,
    volume_tolerance: Annotated[float, Field(ge=0, description="Intersection threshold in mm^3.")] = 0.000001,
) -> ContractResponse:
    """Check every component pair for static contact and positive intersection volume."""
    return _assembly_call("check_collisions", doc_name=doc_name, assembly_name=assembly_name,
                          contact_tolerance=contact_tolerance, volume_tolerance=volume_tolerance)


@mcp.tool()
def assembly_create_exploded_view(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    mode: Annotated[Literal["radial", "axis", "manual"], Field(description="radial: away from the assembly center; axis: spaced along an axis; manual: explicit offsets.")] = "radial",
    factor: Annotated[float, Field(gt=0, le=10, allow_inf_nan=False, description="Mode radial: offset = factor x (component center - assembly center).")] = 0.5,
    distance: Annotated[float, Field(gt=0, le=100000, allow_inf_nan=False, description="Mode axis: spacing in mm between neighbouring components along the axis.")] = 30.0,
    axis: Annotated[list[Annotated[float, Field(allow_inf_nan=False)]] | None, Field(min_length=3, max_length=3, description="Mode axis only: direction [x, y, z] (document-global).")] = None,
    offsets: Annotated[dict[Annotated[str, Field(min_length=1)], Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=3, max_length=3)]] | None, Field(
        description="Mode manual only: {component Name: [dx, dy, dz]} in mm; unlisted components stay.")] = None,
    name: Annotated[str, Field(strict=True, min_length=1, max_length=128, pattern=r"\S", description="Name of the new exploded-view feature.")] = "Exploded",
) -> ContractResponse:
    """Create an exploded view of the top-level components as a static Part feature (use it as a TechDraw view source).

    The assembly placements and joints stay unchanged; the feature is a snapshot, refresh it with assembly_update_exploded_view.
    Errors: empty_assembly, invalid_reference (unknown component in offsets), invalid_arguments.
    """
    return _assembly_call("create_exploded_view", doc_name=doc_name, assembly_name=assembly_name, mode=mode, factor=factor,
                          distance=distance, axis=axis, offsets=offsets, name=name)


@mcp.tool()
def assembly_update_exploded_view(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Owner document Name.")],
    exploded_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Name of an exploded-view feature made by assembly_create_exploded_view.")],
) -> ContractResponse:
    """Recompute an exploded view from the current assembly state with its stored mode and parameters; reports moved and removed components."""
    return _assembly_call("update_exploded_view", doc_name=doc_name, exploded_name=exploded_name)


BomDoc = Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Owner document Name.")]
BomName = Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly::BomObject Name.")]


@mcp.tool()
def assembly_create_bom(
    doc_name: BomDoc,
    name: Annotated[str, Field(strict=True, min_length=1, max_length=128, description="Requested BomObject Name.")] = "BillOfMaterials",
    columns: Annotated[list[str] | None, Field(min_length=1, max_length=64, description=(
        "Unique column names; null = Index, Name, Quantity plus .PartNumber, .Manufacturer, .Description, .Material, .Supplier, "
        ".SupplierURL, .UnitCost, .Currency, .DatasheetURL, .ProcurementStatus. A name starting with '.' reads that property "
        "of each part (create them with add_properties)."))] = None,
    assembly_name: Annotated[str | None, Field(strict=True, min_length=1, pattern=r"\S",
        description="Native Assembly Name; the BOM is created under its BomGroup. Omit for the document root.")] = None,
    detail_parts: Annotated[bool, Field(strict=True, description="Also list children of parts.")] = True,
    detail_sub_assemblies: Annotated[bool, Field(strict=True, description="Also list children of sub-assemblies.")] = True,
    only_parts: Annotated[bool, Field(strict=True, description="Restrict rows to parts.")] = False,
) -> ContractResponse:
    """Create a native Assembly::BomObject (undoable). The BOM is a snapshot; get_bom/export_bom refresh it."""
    return _assembly_call("create_bom", doc_name=doc_name, name=name, columns=columns, assembly_name=assembly_name,
                          detail_parts=detail_parts, detail_sub_assemblies=detail_sub_assemblies, only_parts=only_parts)


@mcp.tool()
def assembly_get_bom(
    doc_name: BomDoc, bom_name: BomName,
    refresh: Annotated[bool, Field(strict=True, description=(
        "true: update this BOM from the current model first (derived data, outside the undo history; transaction_conflict "
        "during a foreign transaction). false: read the stored snapshot without changing the document."))] = True,
    offset: Annotated[int, Field(strict=True, ge=0, description="First data row (0-based).")] = 0,
    limit: Annotated[int, Field(strict=True, ge=1, le=1000, description="Rows per page.")] = 200,
) -> ContractResponse:
    """Read BOM header and data rows as structured values (strings, integers, floats) with paging."""
    return _assembly_call("get_bom", doc_name=doc_name, bom_name=bom_name, refresh=refresh, offset=offset, limit=limit)


@mcp.tool()
def assembly_export_bom(
    doc_name: BomDoc, bom_name: BomName,
    path: Annotated[str, Field(min_length=1, description="Absolute destination (.csv, .json or .xlsx, matching format); the parent directory must exist.")],
    overwrite: Annotated[bool, Field(strict=True, description="Explicit permission to replace an existing file.")] = False,
    refresh: Annotated[bool, Field(strict=True, description=(
        "true: update this BOM from the current model first (derived data, outside the undo history). false: pure file "
        "output of the stored snapshot, document untouched."))] = True,
    delimiter: Annotated[Literal["comma", "semicolon", "tab"], Field(description="Use semicolon for German Excel.")] = "comma",
    encoding: Annotated[Literal["utf-8", "utf-8-sig"], Field(description="utf-8-sig adds a BOM for Excel.")] = "utf-8",
    format: Annotated[Literal["csv", "json", "xlsx"], Field(description=(
        "csv: RFC 4180 text (delimiter applies). json: {columns, rows:[{column: value}]}, delimiter ignored; path must end in .json. "
        "xlsx: one worksheet (numbers as numbers, text as text, never formulas); delimiter/encoding ignored; path must end in .xlsx."))] = "csv",
) -> ContractResponse:
    """Write the BOM as CSV (quoted per RFC 4180), JSON or XLSX, atomic, no clobber without overwrite. File output is not undoable.

    Errors: file_exists, empty_bom, transaction_conflict (foreign open transaction), file_write_failed.
    """
    return _assembly_call("export_bom", doc_name=doc_name, bom_name=bom_name, path=path, overwrite=overwrite,
                          refresh=refresh, delimiter=delimiter, encoding=encoding, format=format)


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
    """Capture the 3D view of a document as PNG after fitting all objects (1..4096 pixels per side).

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
def set_color(doc_name: InternalName, obj_name: str, r: float, g: float, b: float) -> ContractResponse:
    """Set object color (RGB values 0.0-1.0)."""
    result = _call("freecad_ai_bridge.view_ops", "set_color",
                   obj_name=obj_name, r=r, g=g, b=b, doc_name=doc_name)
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
    """Export to STEP format (industry standard)."""
    result = _call("freecad_ai_bridge.view_ops", "export_step",
                   path=path, obj_names=obj_names, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def export_stl(doc_name: InternalName, path: str, obj_names: list = None) -> ContractResponse:
    """Export to STL format (for 3D printing)."""
    result = _call("freecad_ai_bridge.view_ops", "export_stl",
                   path=path, obj_names=obj_names, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def import_step(doc_name: InternalName, path: str) -> ContractResponse:
    """Import a STEP file."""
    result = _call("freecad_ai_bridge.view_ops", "import_step",
                   path=path, doc_name=doc_name)
    return success(result, doc_name)


@mcp.tool()
def import_stl(doc_name: InternalName, path: str) -> ContractResponse:
    """Import an STL file."""
    result = _call("freecad_ai_bridge.view_ops", "import_stl",
                   path=path, doc_name=doc_name)
    return success(result, doc_name)


# =============================================================================
# Measurement & Utilities
# =============================================================================


@mcp.tool()
def measure(doc_name: InternalName, obj_name: str) -> ContractResponse:
    """Measure an object: volume, area, bounding box, center of mass."""
    result = _call("freecad_ai_bridge.view_ops", "measure_object",
                   obj_name=obj_name, doc_name=doc_name)
    return success(result, doc_name, obj_name)


@mcp.tool()
def undo(doc_name: InternalName) -> ContractResponse:
    """Undo the last operation. Expressions of re-created objects are reconnected (rebound_expressions)."""
    result = _call("freecad_ai_bridge.view_ops", "undo", doc_name=doc_name)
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
    """Execute arbitrary Python code in FreeCAD (for operations not covered by other tools).

    The code runs in FreeCAD's Python environment with access to all modules.
    Set a variable named 'result' to return data.

    Example: "import Part; result = Part.makeBox(10,10,10).Volume"
    """
    result = _conn.execute(code)
    return success({"result": result})


# =============================================================================
# Entry point
# =============================================================================


@mcp.tool()
def partdesign_subtractive_loft(doc_name: InternalName, sketch_names: list, name: str = "SubtractiveLoft",
                                solid: bool = True, ruled: bool = False) -> ContractResponse:
    """Cut a solid using a loft between at least two distinct sketch profiles; requires a base solid."""
    return _created(_call("freecad_ai_bridge.partdesign_ops", "subtractive_loft",
                         sketch_names=sketch_names, name=name, solid=solid,
                         ruled=ruled, doc_name=doc_name), doc_name)


@mcp.tool()
def partdesign_subtractive_pipe(doc_name: InternalName, sketch_name: str, spine_name: str,
                                name: str = "SubtractivePipe", path_edges: list = None,
                                orientation: str = "standard", transition: str = "transformed") -> ContractResponse:
    """Cut a solid by sweeping a sketch profile along a path; options as partdesign_sweep, requires a base solid."""
    return _created(_call("freecad_ai_bridge.partdesign_ops", "subtractive_pipe",
                         sketch_name=sketch_name, spine_name=spine_name,
                         name=name, path_edges=path_edges,
                         orientation=orientation, transition=transition,
                         doc_name=doc_name), doc_name)


@mcp.tool()
def part_fillet(doc_name: InternalName, obj_name: str, radius: Annotated[float, Field(gt=0)], edges: EdgeSelections = None,
                name: str = "Fillet", edge_filter: EdgeFilterArgument = None) -> ContractResponse:
    """Round edges of a Part object with a constant radius (parametric Part::Fillet).

    Exactly one of edges and edge_filter: edges are revision-checked selections of obj_name (no duplicates, requery after any
    change); edge_filter describes them, e.g. {'filters': {'convexity': 'convex'}, 'expected_count': 12};
    radius in mm; a radius too large for the geometry is rejected with a rollback.
    """
    return _created(_call("freecad_ai_bridge.part_ops", "part_fillet",
                         obj_name=obj_name, radius=radius, name=name, doc_name=doc_name,
                         edges=None if edges is None else [edge.model_dump() for edge in edges],
                         edge_filter=None if edge_filter is None else edge_filter.model_dump(exclude_none=True)), doc_name)


@mcp.tool()
def part_chamfer(doc_name: InternalName, obj_name: str, size: Annotated[float, Field(gt=0)], edges: EdgeSelections = None,
                 name: str = "Chamfer", edge_filter: EdgeFilterArgument = None) -> ContractResponse:
    """Bevel edges of a Part object with an equal-distance chamfer (parametric Part::Chamfer).

    Exactly one of edges and edge_filter: edges are revision-checked selections of obj_name (no duplicates, requery after any
    change); edge_filter describes them, e.g. {'filters': {'convexity': 'convex'}, 'expected_count': 12};
    size in mm; a size too large for the geometry is rejected with a rollback.
    """
    return _created(_call("freecad_ai_bridge.part_ops", "part_chamfer",
                         obj_name=obj_name, size=size, name=name, doc_name=doc_name,
                         edges=None if edges is None else [edge.model_dump() for edge in edges],
                         edge_filter=None if edge_filter is None else edge_filter.model_dump(exclude_none=True)), doc_name)


@mcp.tool()
def export_obj(doc_name: InternalName, path: str, obj_names: list = None) -> ContractResponse:
    """Export selected objects, or visible final objects, as a Wavefront OBJ mesh."""
    return success(_call("freecad_ai_bridge.view_ops", "export_obj",
                        path=path, obj_names=obj_names, doc_name=doc_name), doc_name)


# --- FEM (stage 15b; opt-in toolset "fem", see schema.OPT_IN_TOOLSETS): analysis setup only, no mesh or solver yet ---
FemAnalysisName = Annotated[DrawingName, Field(description="Internal Name of a FEM analysis created by fem_create_analysis.")]
FemFaces = Annotated[list[SubelementSelection] | None, Field(
    description="Revision-checked face selections of ONE solid object from select_subelement/list_subelements (1..256, no duplicates); requery after any document change.")]
FemDirection = Annotated[SubelementSelection | None, Field(
    description="Revision-checked straight edge or planar face of a solid that defines the force direction; omit for the face normal (tension/compression).")]
FemForce = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e12, description="Force magnitude in N (>0, <=1e12).")]
FemPressure = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Pressure in MPa (>0, <=1e6); acts into the face unless reverse is true.")]
FemAcceleration = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Self-weight acceleration in m/s^2 (>0), acting along -Z; default 9.80665.")]
FemReverse = Annotated[bool | None, Field(strict=True, description="Reverse the load direction; force and pressure only.")]


def _fem_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.fem_ops", function, **arguments)
        references = [result["reference"]] if "reference" in result else []
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def fem_create_analysis(doc_name: DrawingName, name: DrawingName = "Analysis") -> ContractResponse:
    """Create a FEM analysis with a CalculiX solver for linear static analysis (FreeCAD FEM, units mm/N/MPa).

    Setup only: no mesh and no solver run yet. Name sets the Label; use the returned internal names for follow-up calls.
    Results of a later solve are solver observations, not a strength approval.
    """
    return _fem_call("create_analysis", doc_name=doc_name, name=name)


@mcp.tool()
def fem_set_material(
        doc_name: DrawingName, analysis_name: FemAnalysisName,
        preset: Annotated[Literal["steel", "aluminium"] | None, Field(description="Preset: steel (E 210000 MPa, nu 0.3, 7850 kg/m^3) or aluminium (70000, 0.33, 2700); exclusive with explicit values.")] = None,
        youngs_modulus_mpa: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e8, description="Young's modulus E in MPa; with poisson_ratio and density_kg_m3 when no preset.")] = None,
        poisson_ratio: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, lt=0.5, description="Poisson's ratio, strictly between 0 and 0.5.")] = None,
        density_kg_m3: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e5, description="Density in kg/m^3.")] = None,
        name: Annotated[DrawingName | None, Field(description="Optional Label for the material object.")] = None,
) -> ContractResponse:
    """Set the single isotropic solid material of an analysis from a preset or explicit E, nu and density.

    The material applies to the whole model; calling again updates the existing material (data.updated true).
    Invalid values (E <= 0, nu <= 0 or >= 0.5, density <= 0) are rejected before any change.
    """
    return _fem_call("set_material", doc_name=doc_name, analysis_name=analysis_name, preset=preset,
                     youngs_modulus_mpa=youngs_modulus_mpa, poisson_ratio=poisson_ratio, density_kg_m3=density_kg_m3, name=name)


@mcp.tool()
def fem_add_constraint(
        doc_name: DrawingName, analysis_name: FemAnalysisName,
        kind: Annotated[Literal["fixed", "force", "pressure", "gravity"], Field(description="fixed: all displacements locked on the faces; force: total force in N on the faces; pressure: MPa on the faces; gravity: self-weight (needs density).")],
        references: FemFaces = None, force_n: FemForce = None, pressure_mpa: FemPressure = None,
        acceleration_m_s2: FemAcceleration = None, direction: FemDirection = None, reverse: FemReverse = None,
        name: Annotated[DrawingName | None, Field(description="Optional Label for the constraint.")] = None,
) -> ContractResponse:
    """Add a fixed, force, pressure or self-weight constraint to an analysis.

    fixed/force/pressure require references (faces); force requires force_n, pressure requires pressure_mpa. Without a
    direction a force acts along the face normal (tension/compression, not bending) - a warning says so. Gravity takes
    no references and allows one per analysis. Quantities are carried with units (N, MPa, m/s^2), never as bare numbers.
    Stale or foreign face selections are rejected without leaving objects behind.
    """
    return _fem_call("add_constraint", doc_name=doc_name, analysis_name=analysis_name, kind=kind,
                     references=[item.model_dump() for item in references] if references is not None else None,
                     force_n=force_n, pressure_mpa=pressure_mpa, acceleration_m_s2=acceleration_m_s2,
                     direction=direction.model_dump() if direction is not None else None, reverse=reverse, name=name)


@mcp.tool()
def fem_edit_constraint(
        doc_name: DrawingName, obj_name: Annotated[DrawingName, Field(description="Internal Name of a FEM constraint returned by fem_add_constraint.")],
        references: FemFaces = None, force_n: FemForce = None, pressure_mpa: FemPressure = None,
        acceleration_m_s2: FemAcceleration = None, direction: FemDirection = None, reverse: FemReverse = None,
) -> ContractResponse:
    """Change value, faces, direction or orientation of an existing constraint; its kind cannot change.

    Only fields that apply to the constraint kind are accepted; at least one must be given. The change takes effect
    in the next mesh/solve. To delete a constraint use preview_delete/delete_objects (analysis membership is not a dependency).
    """
    return _fem_call("edit_constraint", doc_name=doc_name, obj_name=obj_name, force_n=force_n, pressure_mpa=pressure_mpa,
                     acceleration_m_s2=acceleration_m_s2,
                     references=[item.model_dump() for item in references] if references is not None else None,
                     direction=direction.model_dump() if direction is not None else None, reverse=reverse)


@mcp.tool()
def fem_inspect(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Read an analysis: solver type, material values, constraints with faces/values/direction, and setup warnings.

    Warnings name a missing material, a missing fixed constraint (a static solve would be singular) and a missing
    load. Read-only, no recompute; the answer is bounded.
    """
    return _fem_call("inspect_analysis", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_create_mesh(
        doc_name: DrawingName, analysis_name: FemAnalysisName,
        shape_name: Annotated[DrawingName, Field(description="Internal Name of the Part/PartDesign solid to mesh (not a FEM object); constraints should reference the same object.")],
        max_element_size_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Maximum element edge length in mm; refused when about 500000 elements or more would result.")],
        min_element_size_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Optional minimum element size in mm, not above the maximum.")] = None,
        element_order: Annotated[Literal["1st", "2nd"], Field(description="1st: linear tetrahedra (Tet4); 2nd: quadratic (Tet10, default, recommended for bending).")] = "2nd",
) -> ContractResponse:
    """Create or regenerate the Gmsh tetrahedral volume mesh of an analysis (one mesh per analysis).

    Gmsh runs as an external process in a private temp directory that is removed afterwards; it is stopped after 600 s
    (code timeout). The call blocks the FreeCAD GUI thread and the default 30 s GUI wait (FREECAD_MCP_GUI_TIMEOUT_SECONDS) may
    be too short for fine meshes: raise it instead of repeating the call. Errors leave no mesh object behind.
    Calling again updates the existing mesh (data.updated true).
    """
    return _fem_call("create_mesh", doc_name=doc_name, analysis_name=analysis_name, shape_name=shape_name,
                     max_element_size_mm=max_element_size_mm, min_element_size_mm=min_element_size_mm, element_order=element_order)


@mcp.tool()
def fem_mesh_info(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Read the analysis mesh: node/element counts, element sizes, mesh volume against shape volume and element aspect ratio.

    A missing or empty mesh fails with mesh_missing. Read-only, no recompute; the quality statistic is sampled for very large meshes.
    """
    return _fem_call("mesh_info", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_check(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Check whether an analysis can be solved: structured problem list (mesh_missing, material_missing, no_fixed_constraint, no_load, ...).

    Read-only: writes no files and changes nothing. ready=true means fem_solve will start; it does not predict success.
    """
    return _fem_call("check_analysis", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_solve(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Start the CalculiX linear static solve as a background job and return its job_id (does not wait).

    Poll with fem_solve_status; the result is loaded into the analysis when a poll sees the job finished. Files live only in a
    private temp directory that is removed afterwards. Errors: precondition_failed (same causes as fem_check), job_running (an
    unfinished job for this analysis exists: poll it, do not start another), job_capacity. The job is stopped after 600 s.
    Results are solver observations, not a strength approval.
    """
    return _fem_call("start_solve", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_solve_status(doc_name: DrawingName, job_id: JobId) -> ContractResponse:
    """Poll a fem_solve job: running, succeeded (result reference), failed (error code) or cancelled; unknown after a FreeCAD restart.

    Failures: solver_failed (ccx *ERROR or no result, with a hint for singular models), timeout, object_not_found. A failed job
    leaves previous results untouched. A succeeded poll creates the result object (Undo removes it); repeated polls are harmless.
    """
    return _fem_call("solve_status", doc_name=doc_name, job_id=job_id)


@mcp.tool()
def fem_cancel_solve(doc_name: DrawingName, job_id: JobId) -> ContractResponse:
    """Stop a running fem_solve job (kills ccx, removes its temp directory); finished or unknown jobs are reported unchanged."""
    return _fem_call("cancel_solve", doc_name=doc_name, job_id=job_id)


@mcp.tool()
def fem_get_results(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Read the latest solve result: peak displacement (mm) and von Mises stress (MPa) with node location, reaction forces (N).

    Reaction forces are summed per fixed set; compare reaction_sum_n with the applied loads. stale=true means material,
    constraints or mesh changed since the solve. Without a result: results_missing. Peak stress near a constraint is a
    mesh-dependent singularity. Solver observation, not a strength approval.
    """
    return _fem_call("get_results", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_show_results(doc_name: DrawingName, analysis_name: FemAnalysisName,
        field: Annotated[Literal["von_mises", "displacement"], Field(description="Quantity used to colour the mesh: von Mises stress (MPa) or displacement length (mm).")] = "von_mises",
        deformation_scale: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e9, description="Enlargement of the drawn deformation; 0 = undeformed, 1 = true size. Null: the largest displacement is drawn as 5% of the model diagonal.")] = None,
        view: Annotated[Literal["isometric", "front", "back", "top", "bottom", "left", "right"], Field(description="Camera preset.")] = "isometric",
        width: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG width in pixels.")] = 800,
        height: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG height in pixels.")] = 600,
        keep_visible: Annotated[bool, Field(strict=True, description="True leaves the coloured, deformed result mesh as the only visible object in FreeCAD.")] = False) -> list[ContractResponse | Image]:
    """Return a PNG of the latest solve result, mesh coloured by stress or displacement and drawn deformed, plus its legend.

    Colours run blue (minimum) over green (middle) to red (maximum); data.legend gives the three values, data.deformation_scale
    the enlargement. GUI only, no recompute and no Undo entry; unless keep_visible, visibility is restored. Errors:
    results_missing, gui_unavailable, geometry_not_ready. Solver observation, not a strength approval.
    """
    try:
        result = _call("freecad_ai_bridge.fem_ops", "show_results", doc_name=doc_name, analysis_name=analysis_name, field=field,
                       deformation_scale=deformation_scale, view=view, width=width, height=height, keep_visible=keep_visible)
        image = Image(data=base64.b64decode(result.pop("image_base64")), format="png")
        return [ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", [])), image]
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return [contract_failure(error)]


# --- CAM (stage 13b; opt-in toolset "cam", see schema.OPT_IN_TOOLSETS): job, stock and tool controllers only ---
CamJobName = Annotated[DrawingName, Field(description="Internal Name of a CAM job created by cam_create_job.")]
CamControllerName = Annotated[DrawingName, Field(description="Internal Name of a CAM tool controller returned by cam_create_tool_controller or cam_inspect.")]
CamStockKind = Annotated[Literal["from_base", "box", "cylinder"], Field(
    description="from_base: model bounding box plus margin_mm on every side (default 1 mm); box: length_mm x width_mm x height_mm at origin_mm (default: model bbox minimum); cylinder: radius_mm x height_mm, axis Z, base centre at origin_mm (default: bbox centre XY, bbox minimum Z).")]
CamLength = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100000, description="Length in mm (>0, <=100000).")]
CamFixtures = Annotated[list[Literal["G54", "G55", "G56", "G57", "G58", "G59"]] | None, Field(min_length=1, max_length=6, description="Work offsets (setups/fixtures) the program is output for, each once and in this order, e.g. ['G54', 'G55'] repeats the whole toolpath per offset (one clamping each). Default ['G54'].")]
CamOutputOrder = Annotated[Literal["Fixture", "Tool", "Operation"] | None, Field(description="How the output is grouped: Fixture (per work offset), Tool (per tool controller) or Operation. Default Fixture.")]
CamHeightOffset = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=10000, description="Height offset in mm (>=0, <=10000) used by operations created afterwards; existing operations keep their values.")]
CamFeed = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100000, description="Feed rate in mm/min (>0, <=100000).")]
CamSpindleSpeed = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Spindle speed in 1/min (>0, <=1e6).")]
CamSpindleDirection = Annotated[Literal["Forward", "Reverse", "None"] | None, Field(description="Spindle direction.")]
CamToolNumber = Annotated[int | None, Field(strict=True, ge=1, le=9999, description="Tool number 1..9999, unique within the job.")]
CamDiameter = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=500, description="Cutting diameter in mm (>0, <=500).")]
CamFlutes = Annotated[int | None, Field(strict=True, ge=1, le=32, description="Number of flutes 1..32.")]
CamOrigin = Annotated[list[float] | None, Field(min_length=3, max_length=3, description="[x, y, z] in mm, global document coordinates.")]
CamOperationName = Annotated[DrawingName, Field(description="Internal Name of a CAM operation returned by cam_create_operation or cam_inspect.")]
CamOperationKind = Annotated[Literal["profile", "pocket", "face", "drilling", "engrave", "helix", "adaptive", "slot", "vcarve", "deburr", "thread_mill", "surface", "waterline"], Field(
    description="profile: contour of faces/edges (side Outside/Inside); pocket: clear planar faces; face: face-mill planar faces; drilling: cylindrical hole faces; engrave: follow Edge<n> subelements; helix: helical-mill cylindrical hole faces; adaptive: adaptive clearing of planar faces (constant tool load, Clearing only); slot: one planar face (cut along its longest direction) or one Edge<n>; vcarve: engrave planar faces with a V-bit/chamfer tool (depth from the tool angle); deburr: chamfer the edges/faces' outline with width_mm (V-bit or chamfer tool); thread_mill: internal thread in cylindrical hole faces with a thread-mill tool (pitch_mm required); surface: 3D raster finishing of any (freeform) faces, use a ball-end tool; waterline: 3D finishing along constant-Z contours (one per step_down_mm layer) of any faces, use a ball-end tool.")]
CamBaseEntry = Annotated[dict[str, Any], Field(description='{"object": "<model object name>", "subelements": ["Face5", ...]}; subelements as returned by list_subelements/select_subelement (profile also accepts Edge<n>).')]
CamDepth = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-100000, le=100000, description="Absolute Z in mm (document coordinates). Replaces the stock/face-derived default.")]
CamStepDown = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Step-down in mm per pass (>0, <=1000); not for drilling (use peck_depth_mm).")]
CamStepOver = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100, description="Step-over in percent of the tool diameter (pocket/face/adaptive/surface).")]
CamPeckDepth = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Peck depth in mm; enables peck drilling (drilling only).")]
CamOperationType = Annotated[Literal["Clearing", "Profiling"] | None, Field(description="Adaptive strategy: Clearing (default, clears the face area) or Profiling (cuts the contour; side Outside/Inside). Adaptive operations only.")]
CamWidth = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Chamfer width in mm (deburr only).")]
CamSampleInterval = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.05, le=10, description="Point spacing in mm along a scan line (surface and waterline; smaller = finer and slower, default 1).")]
CamPitch = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Thread pitch in mm (thread_mill; required on creation).")]
CamThreadDiameter = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Thread diameter in mm (thread_mill): minor defaults to the hole diameter, major to minor + 1.0825*pitch.")]
CamThreadPasses = Annotated[int | None, Field(strict=True, ge=1, le=20, description="Number of radial passes (thread_mill).")]
CamSide = Annotated[Literal["Outside", "Inside"] | None, Field(description="Side relative to the contour (profile, adaptive).")]
CamDirection = Annotated[Literal["CW", "CCW"] | None, Field(description="Cut direction (profile, pocket, face, helix).")]




def _cam_call(function: str, **arguments) -> ContractResponse:
    try:
        result = _conn.call_function("freecad_ai_bridge.cam_ops", function, **arguments)
        references = [result["reference"]] if "reference" in result else []
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def cam_create_job(
        doc_name: DrawingName,
        model_names: Annotated[list[DrawingName], Field(min_length=1, max_length=16, description="Internal Names of 1..16 shape objects (solids or faces) to machine, in the same document.")],
        name: Annotated[DrawingName, Field(description="Label of the job.")] = "Job",
        post: Annotated[str, Field(description="Postprocessor name from get_capabilities.cam_runtime.postprocessors; grbl is the supported and verified target.")] = "grbl",
        stock_kind: CamStockKind = "from_base", margin_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Stock margin in mm for from_base (default 1).")] = None,
        length_mm: CamLength = None, width_mm: CamLength = None, height_mm: CamLength = None, radius_mm: CamLength = None,
        origin_mm: CamOrigin = None, clearance_height_offset_mm: CamHeightOffset = None, safe_height_offset_mm: CamHeightOffset = None,
        fixtures: CamFixtures = None, order_output_by: CamOutputOrder = None,
) -> ContractResponse:
    """Create a CAM job (FreeCAD CAM workbench, units mm) for model objects with stock, postprocessor and one default tool controller.

    Setup only: no operation, toolpath or G-code yet; the default controller is a 5 mm endmill with spindle speed and feeds 0 and
    is reported with a warning until set (cam_edit_tool_controller). Several fixtures output the program once per work offset (setups). The job machines a clone of each model; later model changes
    propagate on recompute. Heights are offsets above the stock top that new operations inherit. Errors: invalid_arguments
    (stock values, post), invalid_reference (model without geometry), limit_exceeded (16 jobs per document), unsupported_feature.
    """
    return _cam_call("create_job", doc_name=doc_name, model_names=model_names, name=name, post=post, stock_kind=stock_kind,
                     margin_mm=margin_mm, length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, radius_mm=radius_mm,
                     origin_mm=origin_mm, clearance_height_offset_mm=clearance_height_offset_mm,
                     safe_height_offset_mm=safe_height_offset_mm, fixtures=fixtures, order_output_by=order_output_by)


@mcp.tool()
def cam_inspect(doc_name: DrawingName, job_name: CamJobName) -> ContractResponse:
    """Read a CAM job: models, stock (kind, size, bounding box), postprocessor, height offsets, tool controllers with tool values, operations.

    Read-only, no recompute, bounded answer. Warnings name missing controllers or postprocessor and controllers with spindle speed or feed 0.
    """
    return _cam_call("inspect_job", doc_name=doc_name, job_name=job_name)


@mcp.tool()
def cam_edit_job(
        doc_name: DrawingName, job_name: CamJobName, name: Annotated[DrawingName | None, Field(description="New Label.")] = None,
        post: Annotated[str | None, Field(description="Postprocessor name from get_capabilities.cam_runtime.postprocessors.")] = None,
        stock_kind: Annotated[Literal["from_base", "box", "cylinder"] | None, Field(description="Set to change the stock; same rules as cam_create_job. A different kind replaces the stock object.")] = None,
        margin_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Stock margin in mm for from_base.")] = None,
        length_mm: CamLength = None, width_mm: CamLength = None, height_mm: CamLength = None, radius_mm: CamLength = None,
        origin_mm: CamOrigin = None, clearance_height_offset_mm: CamHeightOffset = None, safe_height_offset_mm: CamHeightOffset = None,
        fixtures: CamFixtures = None, order_output_by: CamOutputOrder = None,
) -> ContractResponse:
    """Change label, postprocessor, stock, height offsets, fixtures (work offsets) or output order of a job; at least one field is required.

    Stock values need stock_kind. Height offsets apply to operations created afterwards. Invalid values are rejected before any change.
    To delete a job use cam_delete.
    """
    return _cam_call("edit_job", doc_name=doc_name, job_name=job_name, name=name, post=post, stock_kind=stock_kind,
                     margin_mm=margin_mm, length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, radius_mm=radius_mm,
                     origin_mm=origin_mm, clearance_height_offset_mm=clearance_height_offset_mm,
                     safe_height_offset_mm=safe_height_offset_mm, fixtures=fixtures, order_output_by=order_output_by)


@mcp.tool()
def cam_create_tool_controller(
        doc_name: DrawingName, job_name: CamJobName,
        tool_type: Annotated[Literal["endmill", "ballend", "bullnose", "drill", "chamfer", "v-bit", "thread-mill"], Field(description="Tool bit shape (chamfer 60 deg and v-bit 90 deg for vcarve/deburr, thread-mill for thread_mill); the tool lives in the document (no tool library file is read or written).")] = "endmill",
        diameter_mm: CamDiameter = 6.0, flutes: CamFlutes = None, name: Annotated[DrawingName | None, Field(description="Label of the controller (default 'TC: <diameter>mm <type>').")] = None,
        tool_number: CamToolNumber = None, spindle_speed_rpm: CamSpindleSpeed = None, spindle_direction: CamSpindleDirection = None,
        horizontal_feed_mm_min: CamFeed = None, vertical_feed_mm_min: CamFeed = None,
) -> ContractResponse:
    """Create a tool bit and a tool controller (tool number, spindle speed, feeds) and add it to a job.

    Quantities are set with units (mm, mm/min, 1/min). The tool number defaults to the next free number; a used number is rejected.
    Without spindle speed and feeds the controller keeps 0 and the result warns. Maximum 64 controllers per job.
    """
    return _cam_call("create_tool_controller", doc_name=doc_name, job_name=job_name, tool_type=tool_type, diameter_mm=diameter_mm,
                     flutes=flutes, name=name, tool_number=tool_number, spindle_speed_rpm=spindle_speed_rpm,
                     spindle_direction=spindle_direction, horizontal_feed_mm_min=horizontal_feed_mm_min,
                     vertical_feed_mm_min=vertical_feed_mm_min)


@mcp.tool()
def cam_edit_tool_controller(
        doc_name: DrawingName, controller_name: CamControllerName, name: Annotated[DrawingName | None, Field(description="New Label.")] = None,
        tool_number: CamToolNumber = None, spindle_speed_rpm: CamSpindleSpeed = None,
        spindle_direction: CamSpindleDirection = None, horizontal_feed_mm_min: CamFeed = None, vertical_feed_mm_min: CamFeed = None,
        diameter_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=500, description="New tool diameter in mm (replaces the tool bit).")] = None,
        flutes: CamFlutes = None,
) -> ContractResponse:
    """Change label, tool number, spindle, feeds, tool diameter and flutes of a tool controller; at least one field is required.

    A tool number already used in the same job is rejected. Changing diameter or flutes builds a replacement tool bit and removes the old one
    in the same undo step; operations using the controller are recomputed with the new tool, so their toolpaths change. The tool type cannot
    be changed: create a new controller with cam_create_tool_controller and delete the old one with cam_delete.
    """
    return _cam_call("edit_tool_controller", doc_name=doc_name, controller_name=controller_name, name=name, tool_number=tool_number,
                     spindle_speed_rpm=spindle_speed_rpm, spindle_direction=spindle_direction,
                     horizontal_feed_mm_min=horizontal_feed_mm_min, vertical_feed_mm_min=vertical_feed_mm_min,
                     diameter_mm=diameter_mm, flutes=flutes)


@mcp.tool()
def cam_create_operation(
        doc_name: DrawingName, job_name: CamJobName, kind: CamOperationKind, base: Annotated[list[CamBaseEntry], Field(min_length=1, max_length=16)],
        controller_name: Annotated[DrawingName | None, Field(description="Tool controller of the same job; default: the job's first controller.")] = None,
        name: Annotated[DrawingName | None, Field(description="Label of the operation.")] = None, side: CamSide = None,
        direction: CamDirection = None, step_down_mm: CamStepDown = None, start_depth_mm: CamDepth = None, final_depth_mm: CamDepth = None,
        step_over_percent: CamStepOver = None, peck_depth_mm: CamPeckDepth = None, operation_type: CamOperationType = None, width_mm: CamWidth = None,
        pitch_mm: CamPitch = None, major_diameter_mm: CamThreadDiameter = None, minor_diameter_mm: CamThreadDiameter = None, passes: CamThreadPasses = None, sample_interval_mm: CamSampleInterval = None,
) -> ContractResponse:
    """Create a 2.5D milling operation (profile, pocket, face, drilling, engrave, helix, adaptive, slot, vcarve, deburr) on faces of the job's model and compute its toolpath.

    base names model objects of the job and their Face<n> subelements; kind-specific geometry is checked (pocket/face: planar faces,
    drilling/helix: cylindrical faces; adaptive: planar faces; slot: exactly one planar face or one edge). Depths are absolute Z in mm; without them the depth comes from the stock and the face. The result reports
    toolpath metrics (commands, cutting length, Z/X/Y extent); no G-code is produced and nothing is machine-checked. An operation that yields
    no toolpath is rejected and not kept.
    """
    return _cam_call("create_operation", doc_name=doc_name, job_name=job_name, kind=kind, base=base, controller_name=controller_name,
                     name=name, side=side, direction=direction, step_down_mm=step_down_mm, start_depth_mm=start_depth_mm,
                     final_depth_mm=final_depth_mm, step_over_percent=step_over_percent, peck_depth_mm=peck_depth_mm,
                     operation_type=operation_type, width_mm=width_mm, pitch_mm=pitch_mm, major_diameter_mm=major_diameter_mm,
                     minor_diameter_mm=minor_diameter_mm, passes=passes, sample_interval_mm=sample_interval_mm)


@mcp.tool()
def cam_edit_operation(
        doc_name: DrawingName, operation_name: CamOperationName, name: Annotated[DrawingName | None, Field(description="New Label.")] = None,
        controller_name: Annotated[DrawingName | None, Field(description="Another tool controller of the same job.")] = None,
        active: Annotated[bool | None, Field(strict=True, description="Disable or enable the operation in the job.")] = None,
        side: CamSide = None, direction: CamDirection = None, step_down_mm: CamStepDown = None, start_depth_mm: CamDepth = None,
        final_depth_mm: CamDepth = None, step_over_percent: CamStepOver = None, peck_depth_mm: CamPeckDepth = None, operation_type: CamOperationType = None, width_mm: CamWidth = None,
        pitch_mm: CamPitch = None, major_diameter_mm: CamThreadDiameter = None, minor_diameter_mm: CamThreadDiameter = None, passes: CamThreadPasses = None, sample_interval_mm: CamSampleInterval = None,
) -> ContractResponse:
    """Change an operation and recompute its toolpath; at least one field is required.

    The base faces cannot be changed: create a new operation and delete the old one with cam_delete. The result reports the new toolpath metrics.
    """
    return _cam_call("edit_operation", doc_name=doc_name, operation_name=operation_name, name=name, controller_name=controller_name,
                     active=active, side=side, direction=direction, step_down_mm=step_down_mm, start_depth_mm=start_depth_mm,
                     final_depth_mm=final_depth_mm, step_over_percent=step_over_percent, peck_depth_mm=peck_depth_mm,
                     operation_type=operation_type, width_mm=width_mm, pitch_mm=pitch_mm, major_diameter_mm=major_diameter_mm,
                     minor_diameter_mm=minor_diameter_mm, passes=passes, sample_interval_mm=sample_interval_mm)


@mcp.tool()
def cam_add_dressup(
        doc_name: DrawingName, operation_name: CamOperationName,
        kind: Annotated[Literal["tags", "ramp_entry", "lead_in_out", "dogbone", "boundary"], Field(description="boundary: clip the toolpath to a rectangle region_mm (inside=false: keep the outside); tags: holding tags (profile only; 4 auto-placed tags); ramp_entry: ramped plunge; lead_in_out: lead-in/out moves; dogbone: corner reliefs (profile/pocket).")],
        width_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag width in mm (tags).")] = None,
        height_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag height in mm (tags).")] = None,
        angle_deg: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=90, description="Tag flank angle or ramp angle in degrees (tags, ramp_entry).")] = None,
        radius_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag corner radius or lead-in/out radius in mm (tags, lead_in_out).")] = None,
        method: Annotated[Literal["RampMethod1", "RampMethod2", "RampMethod3", "Helix"] | None, Field(description="Ramp method (ramp_entry).")] = None,
        style_in: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-in style (lead_in_out).")] = None,
        style_out: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-out style (lead_in_out).")] = None,
        lead_in: Annotated[bool | None, Field(strict=True, description="Enable the lead-in (lead_in_out); default both on.")] = None,
        lead_out: Annotated[bool | None, Field(strict=True, description="Enable the lead-out (lead_in_out); default both on.")] = None,
        style: Annotated[Literal["Dogbone", "T-bone horizontal", "T-bone vertical", "T-bone long edge", "T-bone short edge"] | None, Field(description="Relief style (dogbone).")] = None,
        incision: Annotated[Literal["adaptive", "fixed", "custom"] | None, Field(description="Relief depth rule (dogbone).")] = None,
        region_mm: Annotated[list[float] | None, Field(min_length=4, max_length=4, description="[x_min, y_min, x_max, y_max] in mm, document coordinates (boundary; required there).")] = None,
        inside: Annotated[bool | None, Field(strict=True, description="boundary: true (default) keeps the toolpath inside region_mm, false keeps what lies outside.")] = None,
) -> ContractResponse:
    """Wrap a CAM operation (or another dressup) of a job into a dressup and compute its toolpath; option fields apply per kind.

    The dressup is a new object that follows its base; the base operation stays in the job and shows under dressed_by in cam_inspect.
    To change a dressup use cam_edit_dressup. Deleting an operation deletes the dressups that wrap it. Drag-knife
    dressups are not offered. Nothing is machine-checked.
    """
    return _cam_call("add_dressup", doc_name=doc_name, operation_name=operation_name, kind=kind, width_mm=width_mm, height_mm=height_mm,
                     angle_deg=angle_deg, radius_mm=radius_mm, method=method, style_in=style_in, style_out=style_out,
                     lead_in=lead_in, lead_out=lead_out, style=style, incision=incision, region_mm=region_mm, inside=inside)


@mcp.tool()
def cam_edit_dressup(
        doc_name: DrawingName, dressup_name: CamOperationName,
        width_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag width in mm (tags).")] = None,
        height_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag height in mm (tags).")] = None,
        angle_deg: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=90, description="Tag flank angle or ramp angle in degrees (tags, ramp_entry).")] = None,
        radius_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag corner radius or lead-in/out radius in mm (tags, lead_in_out).")] = None,
        method: Annotated[Literal["RampMethod1", "RampMethod2", "RampMethod3", "Helix"] | None, Field(description="Ramp method (ramp_entry).")] = None,
        style_in: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-in style (lead_in_out).")] = None,
        style_out: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-out style (lead_in_out).")] = None,
        lead_in: Annotated[bool | None, Field(strict=True, description="Enable the lead-in (lead_in_out); default both on.")] = None,
        lead_out: Annotated[bool | None, Field(strict=True, description="Enable the lead-out (lead_in_out); default both on.")] = None,
        style: Annotated[Literal["Dogbone", "T-bone horizontal", "T-bone vertical", "T-bone long edge", "T-bone short edge"] | None, Field(description="Relief style (dogbone).")] = None,
        incision: Annotated[Literal["adaptive", "fixed", "custom"] | None, Field(description="Relief depth rule (dogbone).")] = None,
        region_mm: Annotated[list[float] | None, Field(min_length=4, max_length=4, description="[x_min, y_min, x_max, y_max] in mm, document coordinates (boundary; required there).")] = None,
        inside: Annotated[bool | None, Field(strict=True, description="boundary: true (default) keeps the toolpath inside region_mm, false keeps what lies outside.")] = None,
) -> ContractResponse:
    """Change the options of an existing CAM dressup (tags, ramp_entry, lead_in_out, dogbone or boundary); at least one field is required.

    Same fields and per-kind rules as cam_add_dressup (the kind cannot change); invalid values are rejected before any change. A
    boundary dressup gets a new mask when region_mm changes. The base operation and other dressups stay untouched; one undo step.
    Errors: invalid_arguments (not a dressup, field not valid for this kind), unsupported_feature. Nothing is machine-checked.
    """
    return _cam_call("edit_dressup", doc_name=doc_name, dressup_name=dressup_name, width_mm=width_mm, height_mm=height_mm,
                     angle_deg=angle_deg, radius_mm=radius_mm, method=method, style_in=style_in, style_out=style_out,
                     lead_in=lead_in, lead_out=lead_out, style=style, incision=incision, region_mm=region_mm, inside=inside)


@mcp.tool()
def cam_check(doc_name: DrawingName, job_name: CamJobName) -> ContractResponse:
    """Check a CAM job before export (read-only): missing tool controller or operations, zero spindle speed or feed, empty or invalid toolpaths,
    depths outside the stock, unavailable postprocessor. Each issue has severity (error/warning/info), code, message and object; ok is false when an error exists.
    Nothing is written. A passing check is not a machine-safety statement.
    """
    return _cam_call("check_job", doc_name=doc_name, job_name=job_name)


@mcp.tool()
def cam_export_gcode(
        doc_name: DrawingName, job_name: CamJobName,
        path: Annotated[str, Field(min_length=1, max_length=1024, description="Absolute output path on the FreeCAD host ending in .nc, .gcode, .ngc, .tap, .cnc or .txt; the parent directory must exist.")],
        overwrite: Annotated[bool, Field(strict=True, description="Replace an existing file; default false refuses to overwrite.")] = False,
        post: Annotated[str | None, Field(description="Postprocessor name from get_capabilities.cam_runtime.postprocessors; default: the job's postprocessor. Verified: grbl (target), linuxcnc, mach3_mach4, fanuc, centroid, smoothie, plus generic, marlin, haas, masso_g3 on FreeCAD 26.x (get_capabilities.cam_runtime.verified_postprocessors); other shipped posts export with a warning.")] = None,
) -> ContractResponse:
    """Post-process a CAM job to G-code and write it atomically; the result holds the analysis of the written code (extents, depths, feeds, length, time).

    Refused while cam_check reports errors. The file write is not undoable; the document is not changed. The G-code is not machine-checked: verify it in a
    simulator and with a dry run before cutting. Needs the FreeCAD GUI session; legacy postprocessors run without their editor dialog.
    """
    return _cam_call("export_gcode", doc_name=doc_name, job_name=job_name, path=path, overwrite=overwrite, post=post)


@mcp.tool()
def cam_analyze_gcode(
        path: Annotated[str, Field(min_length=1, max_length=1024, description="Absolute path of a G-code file on the FreeCAD host (.nc, .gcode, .ngc, .tap, .cnc, .txt; at most 8 MiB).")],
) -> ContractResponse:
    """Analyze a G-code file (read-only): lines, move counts, X/Y/Z extents of all and of cutting moves, feed and spindle ranges, cutting and rapid length and a rough
    cutting-time estimate. Understands G0-G3, G20/G21, G90/G91, canned drilling cycles; it is a text analysis, not a simulation.
    """
    return _cam_call("analyze_gcode", path=path)


@mcp.tool()
def cam_delete(
        doc_name: DrawingName,
        obj_name: Annotated[DrawingName, Field(description="Internal Name of a CAM job, tool controller or operation.")],
        confirmed_objects: Annotated[list[DrawingName] | None, Field(max_length=256, description="Omit to preview. To delete, pass exactly the would_delete list of the preview.")] = None,
) -> ContractResponse:
    """Preview or delete a CAM job, tool controller or operation together with the objects it owns (clone of the model, groups, stock, tool bits).

    Without confirmed_objects nothing is changed: data.would_delete lists every object that would go. With confirmed_objects equal to
    that list the set is deleted in one undoable step. The model objects you machine are never deleted. A tool controller used by an
    operation is refused (precondition_failed). Generic delete_objects must not be used for CAM objects: it would also remove the job
    that owns a controller or leave the job's helper objects behind.
    """
    if confirmed_objects is None:
        return _cam_call("preview_delete", doc_name=doc_name, obj_name=obj_name)
    return _cam_call("delete", doc_name=doc_name, obj_name=obj_name, confirmed_objects=confirmed_objects)


# --- Coordination (A2; opt-in toolset "coordination"): advisory per-document claims between agents sharing one FreeCAD ---


def _coordination_call(function: str, *arguments) -> ContractResponse:
    try:
        result = getattr(_conn, function)(*arguments)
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
        result = _conn.get_activity_log(limit, agent or "")
        return ContractResponse(status="success", data=result)
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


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


@mcp.prompt()
def freecad_workflow(topic: Literal["modeling", "assembly", "drawing"] = "modeling") -> str:
    """Step-by-step workflow with the structured FreeCAD tools for modeling, assemblies or technical drawings."""
    return _WORKFLOW_GUIDES[topic]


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
