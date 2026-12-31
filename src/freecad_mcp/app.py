"""Shared server object, connection and types used by the tool modules."""

import xmlrpc.client
from importlib.metadata import PackageNotFoundError, version
from typing import Annotated, Any, Literal
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.connection import FreeCADConnection, FreeCADRemoteError
from freecad_mcp import contracts
from freecad_mcp.contracts import ContractResponse, contract_failure, success
from freecad_mcp.schema import CONTRACT_NOTES, SchemaMCP, reduced_toolsets_notice, search_mode


JobId = Annotated[str, Field(strict=True, min_length=36, max_length=36,
                             pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
                             description="Opaque process-local job ID returned by the tool that started the job (start_batch_job or fem_solve).")]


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

# Sent to every assistant; keep it short. Both points cost failed or needlessly long runs (docs/TASKS.md).
SEARCH_NOTES = ("Only common tools are listed. The server has many more (assemblies, drawings, surfaces, sketch constraints, ...): "
                "find them with find_tools and run them with call_tool before concluding that something is missing.")
USAGE_NOTES = ("Model with the structured tools; free Python code is not part of them. "
               "For parts with several steps use execute_batch (one call, one undo step) and draw profiles with sketch_add_profile. "
               "Before a larger task read the matching how-to with get_skill.")

# Initialize MCP server
mcp = SchemaMCP("FreeCAD AI Server", version=_package_version("freecad-mcp-server"),
                instructions=" ".join(part for part in (USAGE_NOTES, CONTRACT_NOTES, reduced_toolsets_notice(),
                                               SEARCH_NOTES if search_mode() else None) if part))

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


def _selection(doc_name: str) -> list:
    return _call("freecad_ai_bridge.view_ops", "get_selection", doc_name=doc_name)["selection"]


contracts.SELECTION_PROVIDER = _selection


def _created(data: dict, doc_name: str) -> ContractResponse:
    """Success of a tool whose result names the object it created or changed."""
    return success(data, doc_name, data["name"])


# =============================================================================
# Sketcher - Geometry Tools
# =============================================================================


CoordinateVector = Annotated[list[Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9)]],
                             Field(min_length=3, max_length=3, description="XYZ in document-global mm; directions dimensionless.")]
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


EdgeSelections = Annotated[list[SubelementSelection], Field(
    min_length=1, max_length=256,
    description="Revision-checked edge selections from select_subelement/list_subelements of the base feature; no duplicates, requery after any change.")]


EdgeFilterArgument = Annotated[EdgeFilter, Field(
    description="Describe the edges of the base feature instead of listing selections; exactly one of edges and edge_filter.")]


DrawingName = Annotated[str, Field(strict=True, min_length=1, max_length=128, pattern=r"\S",
                                  description="Explicit internal document or drawing object Name.")]


DraftNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]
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


class DraftPolygon(DraftPlacement):
    kind: Literal["polygon"]
    sides: int = Field(ge=3, le=64, description="Number of sides.")
    radius: DraftLength


class DraftEllipse(DraftPlacement):
    kind: Literal["ellipse"]
    major_radius: DraftLength
    minor_radius: DraftLength


class DraftPathArray(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["path_array"]
    path_name: DrawingName = Field(description="Internal Name of the path object (one wire or edge) in the same document.")
    count: int = Field(ge=2, le=1000, description="Instances spread evenly along the path, ends included.")
    align: bool = Field(default=False, description="Turn each instance to follow the path direction.")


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


MeshCoordinate = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e6, le=1e6)]
MeshVertex = Annotated[list[MeshCoordinate], Field(min_length=3, max_length=3, description="XYZ vertex in document-global mm, each component within +-1e6.")]
MeshTriangle = Annotated[list[MeshVertex], Field(min_length=3, max_length=3, description="Three document-global XYZ vertices in mm.")]
MeshLinear = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-3, le=1e6,
    description="Absolute linear triangulation deflection in mm, 1e-3..1e6; must also be at least 1e-4 of the shape bounding box diagonal.")]
MeshAngle = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.05, le=3.141592653589793, description="Absolute angular triangulation deflection in radians, 0.05..pi.")]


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


class GlbExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["glb"] = Field(description="Binary glTF for web and rendering (triangles with colors); needs the FreeCAD GUI.")


class UrdfExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["urdf"] = Field(description="URDF robot description of one assembly; meshes go to <name>_meshes beside it.")
    density: float = Field(default=1000.0, gt=0, le=30000, description="kg/m^3 for link masses; the object is one assembly.")


class UsdExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["usd"] = Field(description="ASCII USD (.usda/.usd): one mesh per solid, container hierarchy, names, colors; mm, Z up.")
    linear_deflection: MeshLinear = 0.1
    angular_deflection: MeshAngle = 0.5


class RhinoExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["3dm"] = Field(description="Rhino .3dm, triangle meshes only, containers as layers, mm; needs the optional rhino3dm library in FreeCAD.")
    linear_deflection: MeshLinear = 0.1
    angular_deflection: MeshAngle = 0.5


class PointsExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["xyz", "ply", "pcd"] = Field(description="Point cloud in mm (ASCII): points of a cloud, mesh vertices or the triangulation vertices of shapes.")
    linear_deflection: MeshLinear = 0.1


class GerberExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["gerber"] = Field(description="Gerber RS-274X board outline (.gbr/.gko/.gm1) from the upward face of a plate or flat wires; lines and arcs only.")


class MjcfExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["mjcf"] = Field(description="MuJoCo model (.xml) of one assembly; meshes go to <name>_meshes beside it.")
    density: float = Field(default=1000.0, gt=0, le=30000, description="kg/m^3 for body masses.")


class PlanarExchange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["dxf", "svg"] = Field(description="Native planar lines/polylines/circles/arcs in global XY at Z=0, mm.")


def _assembly_call(function: str, **arguments) -> ContractResponse:
    try:
        arguments = {key: value for key, value in arguments.items() if value is not None}
        result = _conn.call_function("freecad_ai_bridge.assembly_ops", function, **arguments)
        return ContractResponse(status="success", data=result,
                                references=[result["reference"]] if result.get("reference") else [],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


BomDoc = Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Owner document Name.")]
BomName = Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly::BomObject Name.")]
