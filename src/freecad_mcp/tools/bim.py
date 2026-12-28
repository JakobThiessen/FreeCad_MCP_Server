"""MCP tools: bim."""

import xmlrpc.client
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    BimAlign,
    BimLength,
    BimPoint,
    BimWallBase,
    DraftCoordinate,
    DrawingName,
    mcp,
)


class BimWallSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    base: BimWallBase = Field(description="Wall base: points, or an existing object. Walls without a base are not supported.")
    width: BimLength | None = Field(default=None, description="Wall thickness in mm; required unless the base is a solid.")
    height: BimLength | None = Field(default=None, description="Wall height in mm; required unless the base is a solid.")
    align: BimAlign | None = Field(default=None, description="Side of the base path (default Center): Center keeps the path in the middle; for a base along +X, Left puts the wall at -Y and Right at +Y. Not for solids.")
    level: DrawingName | None = Field(default=None, description="Optional internal Name of a Level (Building Storey) that will contain the wall.")


def _bim_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.bim_ops", function, **arguments)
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


class BimSillBoard(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    projection_mm: BimLength = Field(description="How far the board sticks out of the outer wall face.")
    thickness_mm: BimLength | None = Field(default=None, description="Default 40; needs a sill at least this high.")
    overlap_mm: float | None = Field(default=None, ge=0, le=1e6, description="Extra length on each side; default 40.")
    side: Literal["auto", "left", "right"] | None = Field(default=None,
        description="Outer side seen along the wall base; default auto = away from the middle of all walls.")


class BimGableWalls(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    thickness_mm: BimLength
    offset_mm: float | None = Field(default=None, allow_inf_nan=False,
        description="Shift from centred on the base edge towards the inside of the wire; default 0.")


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
        sill_board: Annotated[BimSillBoard | None, Field(description="Also build the sill board under the opening.")] = None,
) -> ContractResponse:
    """Create a native window or door in a wall: the wall volume is reduced by width x height x wall thickness.

    The opening must lie completely within one straight wall segment and below the wall top; otherwise
    invalid_arguments, and a void that does not match the expectation fails with invalid_geometry (rolled back).
    Reports void_volume_mm3 and the host volume before/after. Door presets set IfcType Door.
    """
    return _bim_call("create_opening", doc_name=doc_name, host=host, preset=preset, width=width, height=height,
                     offset=offset, sill=sill, name=name, level=level,
                     sill_board=None if sill_board is None else sill_board.model_dump(exclude_none=True))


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
        gable_walls: Annotated[BimGableWalls | None, Field(description="Also wall up the triangle under every 90 degree edge.")] = None,
) -> ContractResponse:
    """Create a native Arch roof from a closed wire: one slope for all edges (angle, run) or per edge (edges).

    Open or multi-wire profiles fail with invalid_arguments (the native roof would be silently empty). Reports
    rise_expected_mm = max(run*tan(angle)), the native rise, and roof_height_mm (= rise + thickness/cos(angle) for a fully
    developed slope). A 6000x4000 rectangle with 30 deg and run 2000 gives rise 1154.7 mm; edges with 90 deg make gables.
    """
    fields = None if edges is None else [item.model_dump(exclude_none=True) for item in edges]
    return _bim_call("create_roof", doc_name=doc_name, base=base, thickness=thickness, angle=angle, run=run, edges=fields,
                     overhang=overhang, name=name, level=level,
                     gable_walls=None if gable_walls is None else gable_walls.model_dump(exclude_none=True))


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
def bim_import_ifc(
        doc_name: DrawingName, path: IfcPath,
        separate_elements: Annotated[bool, Field(strict=True, description="true: one object per IFC element below its storey, with IFC class and volume; false: one project object.")] = False,
) -> ContractResponse:
    """Import an IFC file with the NativeIFC importer (B42), as one project object or with separate elements.

    Documented loss: elements are not recreated as parametric bim_* walls, windows etc. The
    imported solid volume is compared with the IFC geometry (deviation, verified). The legacy IFC importer is broken on
    FreeCAD 1.1.4 and is not used.
    """
    return _bim_call("import_ifc", doc_name=doc_name, path=path, separate_elements=separate_elements)
