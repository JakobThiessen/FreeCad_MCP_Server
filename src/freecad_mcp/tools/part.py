"""MCP tools: part."""

from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.contracts import ContractResponse, success
from freecad_mcp.app import (
    Vector3,
    SubelementSelection,
    EdgeFilterArgument,
    EdgeSelections,
    InternalName,
    _call,
    _created,
    mcp,
)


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
                     name: str = "ShapeString",
                     face_selection: Annotated[SubelementSelection | None, Field(
                         description="Put the text on this planar or cylindrical face instead (emboss/engrave).")] = None,
                     depth: Annotated[float | None, Field(allow_inf_nan=False,
                         description="With face_selection: height of raised text in mm; negative engraves.")] = None,
                     offset: Annotated[list[float] | None, Field(min_length=2, max_length=2,
                         description="From the middle of the face: plane [x, y] mm; cylinder [along axis mm, around degrees].")] = None,
                     ) -> ContractResponse:
    """Create text outlines as planar faces (Draft ShapeString) in the XY plane at (x, y, z); height = capital height in mm.

    `name` becomes the Label; Draft fixes the internal Name (ShapeString, ShapeString001, ...), so reference the
    returned `name`. Single line only. A missing or invalid font file is rejected with invalid_arguments; text without glyph
    outlines fails with operation_failed and leaves no object. Result: reference data, area, bounding box,
    font used. Extrude with part_extrude to get solid lettering.

    With face_selection and depth the result is a new solid: the part with raised or engraved text (on a cylinder projected
    radially); x, y, z are then ignored and the part is hidden.
    """
    result = _call("freecad_ai_bridge.part_ops", "make_shapestring",
                   text=text, height=height, font_file=font_file, tracking=tracking,
                   x=x, y=y, z=z, name=name, doc_name=doc_name,
                   face_selection=None if face_selection is None else face_selection.model_dump(), depth=depth, offset=offset)
    return _created(result, doc_name)


@mcp.tool()
def part_regenerate(doc_name: InternalName, obj_name: Annotated[str, Field(min_length=1, description=(
        "Internal Name of a frame, lettering on a face, trimmed or blend surface, standard part or weld body made by this server."))],
        changes: Annotated[dict | None, Field(description=(
            "New values: frame: path_name, frame; lettering: text, height, depth, offset, tracking, font_file; "
            "trim: keep; blend: continuity; standard part: kind, size, length; weld: a_mm."))] = None,
) -> ContractResponse:
    """Build a fixed copy again after its sources changed (or with changed values), keeping the same object.

    Frames (part_sweep with frame), lettering on a face (part_shapestring with face_selection), trimmed and blend surfaces
    (part_surface), standard parts (part_standard) and weld bodies (part_weld) do not follow their sources by themselves.
    The object keeps its name, label, colour and the features built on it; a later move of the object is kept (a weld body
    is put where its two faces meet now).
    """
    return _created(_call("freecad_ai_bridge.recipes", "regenerate", obj_name=obj_name, changes=changes,
                          doc_name=doc_name), doc_name)


@mcp.tool()
def part_standard(
    doc_name: InternalName,
    kind: Literal["socket_head_screw", "hex_head_screw", "countersunk_screw", "button_head_screw", "set_screw", "hex_nut",
                  "thin_hex_nut", "washer", "large_washer", "ball_bearing", "parallel_key", "parallel_pin"],
    size: Annotated[str | None, Field(min_length=1, max_length=12, description=(
        "Screws, nuts, washers: M3..M20; bearings: e.g. 608, 6204; keys: width x height, e.g. 8x7; pins: diameter. "
        "Optional with seat."))] = None,
    length: Annotated[float | None, Field(gt=0, le=1000, allow_inf_nan=False,
                                          description="mm; screws (under the head, countersunk overall), keys and pins.")] = None,
    position: Annotated[Vector3 | None, Field(description="Screw: bearing face of the head (countersunk: its top).")] = None,
    direction: Annotated[Vector3 | None, Field(description="Axis, default +Z; a screw's shank points against it.")] = None,
    name: Annotated[str | None, Field(min_length=1, max_length=100, description="Label, default the designation.")] = None,
    seat: Annotated[SubelementSelection | None, Field(description=(
        "Circular hole edge where the part sits, instead of position and direction. Size follows from the hole; a screw "
        "without length gets the next standard length for the coaxial holes below (tapped: one diameter deep; else with a nut)."))] = None,
    seat_offset: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False, description="mm above the seat, e.g. the washer thickness.")] = 0.0,
) -> ContractResponse:
    """Create a standard part (ISO/DIN screw, nut, washer, ball bearing, key, pin) from built-in nominal dimensions.

    One solid with the designation (e.g. ISO 4762 M6x20) as Label and property, so parts lists show it. Threads are not
    modelled and bearings are simplified. The dimensions were compared with public supplier tables, not with the standards
    themselves: check the standard before making or buying parts. Unknown sizes are refused, with the available ones.
    """
    return _created(_call("freecad_ai_bridge.standard_ops", "create_standard_part", kind=kind, size=size, length=length,
                          position=position, direction=direction, name=name, doc_name=doc_name,
                          seat=None if seat is None else seat.model_dump(), seat_offset=seat_offset), doc_name)


class WeldSeam(BaseModel):
    """Fillet weld where two faces of (touching) solids meet."""
    model_config = ConfigDict(extra="forbid")

    face1: Annotated[SubelementSelection, Field(description="Face of the first part next to the corner, e.g. the side of a rib.")]
    face2: Annotated[SubelementSelection, Field(description="Face of the second part, e.g. the top of the plate.")]
    a_mm: Annotated[float, Field(ge=0.5, le=100, allow_inf_nan=False, description="Throat thickness a in mm.")]


@mcp.tool()
def part_weld(
    doc_name: InternalName,
    seams: Annotated[list[WeldSeam], Field(min_length=1, max_length=64, description="One entry per corner to weld.")],
    name: Annotated[str, Field(min_length=1, max_length=60, description="Label prefix of the weld bodies.")] = "Weld",
    sheet_name: Annotated[str | None, Field(min_length=1, max_length=60,
                                            description="Also write the seam list into a new Spreadsheet with this Label.")] = None,
) -> ContractResponse:
    """Model fillet welds as bodies along the lines where two faces meet, and return the seam list.

    The result lists per seam: parts, a, leg, length, volume and steel mass, plus totals. Penetration and weld
    preparation are not modelled and nothing is checked against strength. Weld symbols for drawings:
    techdraw_create_leader.
    """
    result = _call("freecad_ai_bridge.weld_ops", "create_welds", seams=[seam.model_dump() for seam in seams], name=name,
                   sheet_name=sheet_name, doc_name=doc_name)
    return success(result, doc_name)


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
    doc_name: InternalName, kind: Annotated[Literal["filling", "geom_fill", "sections", "extend", "trim", "blend", "untrim", "points"], Field(description=(
        "filling: N-sided patch bounded by edges (Surface::Filling); geom_fill: face from 3-4 boundary edges (Surface::GeomFillSurface); "
        "sections: surface through two or more section curves (Surface::Sections); extend: enlarge one face (Surface::Extend); "
        "trim: cut a surface with a second shape and keep the piece next to `keep`; blend: transition surface between one edge "
        "of each of two faces; untrim: the underlying surface of one face without holes or cut outlines; "
        "points: smooth surface through a grid of points (freeform), optionally thickened to a solid."))],
    sources: Annotated[list[dict] | None, Field(min_length=1, max_length=32, description=(
        "Entries {obj_name, edges: [...]} (kinds filling/geom_fill/sections; edge names such as 'Edge2' or revision-checked selections) "
        "or {obj_name, faces: ['Face1']} (kinds extend/untrim, exactly one face); blend: two entries with one edge each, plus "
        "faces: [the face next to it] if the edge touches two; trim: [{obj_name: surface}, {obj_name: tool}]; points: omit."))] = None,
    fill_type: Annotated[Literal["Stretched", "Coons", "Curved"], Field(description="Only for geom_fill. Coons needs consistently oriented, end-to-end connected edges and fails otherwise (Curved/Stretched are tolerant).")] = "Stretched",
    extend_ratio: Annotated[float, Field(ge=0, le=5, allow_inf_nan=False, description="Only for extend: fraction of the face size added on every side (> 0).")] = 0.0,
    name: str = "Surface",
    tangent: Annotated[bool, Field(description="filling: continue the neighbouring faces tangentially; if an edge touches "
                                               "two faces add faces: [one per edge] to that source. Gives a fixed copy.")] = False,
    keep: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="trim: point on the piece that stays.")] = None,
    continuity: Annotated[Literal["G1", "G2"] | None, Field(description=(
        "blend or tangent filling: G1 (tangent, default) or G2 (curvature continuous to the neighbouring faces)."))] = None,
    points: Annotated[list[list[list[float]]] | None, Field(min_length=2, max_length=64, description=(
        "points: 2..64 rows of equally many [x, y, z] points in mm, neighbours in the grid are neighbours on the surface."))] = None,
    thickness: Annotated[float | None, Field(ge=-1000, le=1000, allow_inf_nan=False, description=(
        "points: make a solid of this thickness in mm; negative grows against the surface normal."))] = None,
) -> ContractResponse:
    """Create a native Surface-workbench face (an open shell face, not a solid; close it with part_sew/part_solid when needed).

    The boundary edges must be connected; a failed recompute is rolled back (no leftover feature).
    """
    return _created(_call("freecad_ai_bridge.part_ops", "create_surface", kind=kind, sources=sources or [], fill_type=fill_type,
                         extend_ratio=extend_ratio, name=name, doc_name=doc_name, tangent=tangent, keep=keep,
                         continuity=continuity, points=points, thickness=thickness), doc_name)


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


class FrameSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    section: Literal["rect_tube", "round_tube", "angle", "flat"]
    width: float = Field(gt=0, le=2000, description="mm; round_tube: outer diameter.")
    height: float | None = Field(default=None, gt=0, le=2000, description="mm, default = width; height points up (+Z).")
    thickness: float | None = Field(default=None, gt=0, description="Wall in mm; not for flat.")


@mcp.tool()
def part_sweep(doc_name: InternalName, path_name: str, profile_name: str = None, solid: bool = True,
               frenet: bool = False,
               transition: Literal["transformed", "right_corner", "round"] = "transformed",
               name: str = "Sweep",
               frame: Annotated[FrameSpec | None, Field(description="Instead of profile_name: build a frame of standard "
                                "profiles along the straight edges of path_name, mitred, with a cut list.")] = None,
               ) -> ContractResponse:
    """Sweep one constant wire profile along a wire path (document-global mm), or build a frame with a cut list.

    The profile should be roughly perpendicular to the path start. solid=true needs a closed profile.
    transition: transformed = profile follows the path, tangent-continuous paths only (corners are
    rejected); right_corner = mitred corners; round = rounded corners.
    frenet=true keeps the Frenet frame (differs from the standard frame only on twisting 3D paths).
    With frame only path_name, frame and name are used.
    """
    if frame is not None:
        return _created(_call("freecad_ai_bridge.frame_ops", "create_frame", path_name=path_name,
                              frame=frame.model_dump(exclude_none=True), name=name, doc_name=doc_name), doc_name)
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


@mcp.tool()
def part_fillet(doc_name: InternalName, obj_name: str, radius: Annotated[float, Field(gt=0)], edges: EdgeSelections = None,
                name: str = "Fillet", edge_filter: EdgeFilterArgument = None,
                radius_end: Annotated[float | None, Field(gt=0,
                    description="Variable fillet: radius at the other end of each edge (mm).")] = None) -> ContractResponse:
    """Round edges of a Part object (parametric Part::Fillet), with a constant radius or one that changes along each edge.

    Exactly one of edges and edge_filter: edges are revision-checked selections of obj_name (no duplicates, requery after any
    change); edge_filter describes them, e.g. {'filters': {'convexity': 'convex'}, 'expected_count': 12};
    radius in mm; a radius too large for the geometry is rejected with a rollback.
    """
    return _created(_call("freecad_ai_bridge.part_ops", "part_fillet",
                         obj_name=obj_name, radius=radius, radius_end=radius_end, name=name, doc_name=doc_name,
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
