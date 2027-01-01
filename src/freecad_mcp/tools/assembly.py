"""MCP tools: assembly."""

from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.app import (
    BomDoc,
    BomName,
    Vector3,
    _assembly_call,
    mcp,
)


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
    joint_type: Annotated[Literal["fixed", "revolute", "slider", "cylindrical", "ball", "distance", "parallel", "angle",
                                  "gears", "belt", "rack_pinion", "screw"], Field(
        description="Native joint type. distance needs distance, angle needs angle; parallel only aligns the directions. Couplings "
                    "(each part needs its own revolute/slider joint first): gears/belt need distance and distance2 (radii), "
                    "rack_pinion needs distance (pinion radius), screw needs distance (thread pitch). They are stored as native joints; "
                    "solving a set pose does not move the coupled part (FreeCAD behaviour).")],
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
    distance: Annotated[float | None, Field(description=(
        "Distance joint only, mm. Two planar faces: gap between them (negative overlaps) measured along the face normal of "
        "component1; they end facing or flush, whichever is closer to the current pose."))] = None,
    angle: Annotated[float | None, Field(description=(
        "Angle joint only, degrees, 0 < angle < 180. Two planar faces: angle between their outward normals (180 would be "
        "face to face)."))] = None,
    distance2: Annotated[float | None, Field(description="Gears/belt only: radius of the second wheel in mm.")] = None,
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
    distance: Annotated[float | None, Field(description="New value of a distance joint in mm (planar faces: along the face normal of reference1); null leaves unchanged.")] = None,
    angle: Annotated[float | None, Field(description="New value of an angle joint in degrees (planar faces: between outward normals); null leaves unchanged.")] = None,
) -> ContractResponse:
    """Edit joint suppression, connector offsets, limits (set or clear) and distance/angle values, then solve."""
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


class CollisionRotation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    axis: Vector3
    center: Vector3
    angle: float = Field(ge=-3600, le=3600, description="Degrees over the whole motion.")


class CollisionDrive(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    component: str = Field(min_length=1, description="Component link Name that is moved.")
    translate: Vector3 | None = Field(default=None, description="Straight move in mm over the whole motion.")
    rotate: CollisionRotation | None = None


class CollisionTrace(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    component: str = Field(min_length=1, description="Component link Name.")
    point: Vector3 = Field(description="Point in the coordinates of the part's source model.")


class CollisionMotion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    drives: list[CollisionDrive] = Field(min_length=1, max_length=8, description="Parts moving together; give coupled parts "
                                         "(gears, rack, screw) their own drive with the right ratio.")
    steps: int = Field(default=12, ge=1, le=72)
    gif_path: str | None = Field(default=None, description="Also save the steps as an animated GIF: new absolute .gif path.")
    max_seconds: float | None = Field(default=None, gt=0, le=540, description="Stop after this time and report the steps checked "
                                      "(complete=false); default 540.")
    solver: bool | None = Field(default=None, description="Let the Assembly solver move the rest of a linkage (crank-slider, "
                                "four-bar): the driven parts are held at each pose, every joint is measured; stops at the "
                                "first step it cannot solve (solver_failure).")
    clearance: bool | None = Field(default=None, description="Also report smallest_clearance along the path between moving and "
                                   "other parts (pairs joined by a joint are left out).")
    trace: list[CollisionTrace] | None = Field(default=None, min_length=1, max_length=8,
                                               description="Points whose global path is returned step by step (traces).")


@mcp.tool()
def assembly_check_collisions(
    doc_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Assembly owner document Name.")],
    assembly_name: Annotated[str, Field(strict=True, min_length=1, pattern=r"\S", description="Native Assembly object Name.")],
    contact_tolerance: Annotated[float, Field(ge=0, description="Static contact distance tolerance in mm.")] = 0.001,
    volume_tolerance: Annotated[float, Field(ge=0, description="Intersection threshold in mm^3.")] = 0.000001,
    motion: Annotated[CollisionMotion | None, Field(description="Check along a motion instead of the current pose; "
                                                    "all components are put back afterwards.")] = None,
    interference_only: Annotated[bool, Field(description="Only look for shared volume: no distances and contacts, much faster for "
                                             "large assemblies or freeform parts; pairs lists only close parts.")] = False,
    between: Annotated[list[Annotated[list[Annotated[str, Field(min_length=1)]], Field(min_length=1)]] | None, Field(
        min_length=2, max_length=2, description="Only pairs of one component Name from the first and one from the second list, "
        "e.g. the part being mounted against the parts already there. Not with motion.")] = None,
) -> ContractResponse:
    """Check every component pair for contact and intersection volume, at the current pose or step by step along a motion.

    For linkages set motion.solver and drive one input: rotate about its joint axis, or translate along its slider.
    In a motion, parts joined by gears, belt, rack_pinion or screw joints move along by radius or pitch (listed in
    motion.coupled; a screw is taken as right-hand).
    With more than 20 components, clearly separate pairs report the gap of their bounding boxes (distance_is_lower_bound).
    """
    return _assembly_call("check_collisions", doc_name=doc_name, assembly_name=assembly_name,
                          contact_tolerance=contact_tolerance, volume_tolerance=volume_tolerance,
                          interference_only=interference_only, between=between,
                          motion=None if motion is None else motion.model_dump(exclude_none=True))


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
