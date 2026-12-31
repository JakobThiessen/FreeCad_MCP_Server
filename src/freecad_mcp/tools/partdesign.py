"""MCP tools: partdesign."""

from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from freecad_mcp.contracts import ContractResponse, success
from freecad_mcp.app import (
    EdgeFilterArgument,
    EdgeSelections,
    InternalName,
    ProfileExpression,
    SubelementSelection,
    _call,
    _created,
    mcp,
)


# A feature dimension: a number as before, or {expression} that stays bound to variables.
Dimension = Annotated[float, Field(gt=0)] | ProfileExpression
Angle = Annotated[float, Field(gt=0, le=360)] | ProfileExpression
CountersinkAngle = Annotated[float, Field(gt=0, lt=180)] | ProfileExpression
Occurrences = Annotated[int, Field(ge=2, le=100)] | ProfileExpression
GridCount = Annotated[int, Field(ge=1, le=100)] | ProfileExpression


def _plain(value):
    return value.model_dump() if isinstance(value, ProfileExpression) else value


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


class HolePattern(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Literal["single", "grid", "corners", "bolt_circle"] = Field(description="Arrangement of the holes.")
    at: list[float] | None = Field(default=None, min_length=2, max_length=2,
                                   description="[x, y] of the pattern centre in mm from the face centre; not for corners.")
    count_x: GridCount | None = Field(default=None, description="grid: holes along x, or {expression} (pitch_x is then "
                                      "required and the result is one Hole plus a LinearPattern).")
    count_y: GridCount | None = Field(default=None, description="grid: holes along y, or {expression} as count_x.")
    pitch_x: Dimension | None = Field(default=None, description="grid: spacing along x in mm, when count_x > 1, or {expression}.")
    pitch_y: Dimension | None = Field(default=None, description="grid: spacing along y in mm, when count_y > 1, or {expression}.")
    inset: Dimension | None = Field(default=None, description="corners: distance of the hole centres from the face edges in mm, "
                                    "or {expression}; the face size is taken as it is now.")
    count: Annotated[int, Field(ge=2, le=100)] | ProfileExpression | None = Field(
        default=None, description="bolt_circle: number of holes, or {expression} to bind it to a variable.")
    pitch_diameter: Annotated[float, Field(gt=0)] | ProfileExpression | None = Field(
        default=None, description="bolt_circle: diameter of the circle of centres in mm, or {expression}. With an expression "
        "(here or in count) omit 'at': the result is one Hole plus a PolarPattern that follow the variables.")
    start_angle: float | None = Field(default=None, description="bolt_circle: angle of the first hole in degrees from +x.")


ScrewSize = Literal["M3", "M4", "M5", "M6", "M8", "M10", "M12"]


class RibSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)
    start: list[float] = Field(alias="from", min_length=2, max_length=2, description="[x, y] on the face.")
    to: list[float] = Field(min_length=2, max_length=2)
    thickness: float = Field(gt=0)
    height: float = Field(gt=0)
    end_height: float | None = Field(default=None, ge=0, description="Height at 'to'; 0 = triangular gusset.")


class HookSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    thickness: float = Field(gt=0)
    overhang: float = Field(gt=0, description="How far the nose reaches out.")
    position: list[float] | None = Field(default=None, min_length=2, max_length=2)
    angle: float = Field(default=0.0, description="Direction of the nose on the face, degrees.")


class FaceShape(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    kind: Literal["rectangle", "circle", "slot", "polygon"] = Field(description="Outline.")
    position: list[float] | None = Field(default=None, min_length=2, max_length=2,
                                         description="[x, y] of the centre in mm from the face centre.")
    width: float | None = Field(default=None, gt=0, description="rectangle: size along x; slot: width. mm.")
    height: float | None = Field(default=None, gt=0, description="rectangle: size along y in mm.")
    corner_radius: float | None = Field(default=None, gt=0, description="rectangle: corner radius in mm.")
    diameter: float | None = Field(default=None, gt=0, description="circle: diameter in mm.")
    center_distance: float | None = Field(default=None, gt=0, description="slot: distance of the end centres in mm.")
    angle: float | None = Field(default=None, description="slot/polygon: rotation in degrees.")
    sides: int | None = Field(default=None, ge=3, le=64, description="polygon: number of sides.")
    across_flats: float | None = Field(default=None, gt=0, description="polygon: width across flats in mm.")
    circumdiameter: float | None = Field(default=None, gt=0, description="polygon: diameter through the corners in mm.")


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
def partdesign_pad(doc_name: InternalName, sketch_name: str, length: float | ProfileExpression, name: str = "Pad",
                   symmetric: bool = False, reversed: bool = False,
                   end_condition: str = "dimension", second_length: float | ProfileExpression = None,
                   target_selection: SubelementSelection = None) -> ContractResponse:
    """Pad (extrude) a sketch to create a solid.

    Args:
        sketch_name: Sketcher sketch inside a PartDesign Body (profile)
        length: Extrusion length in mm (>0; required but unused for up_to_*), or {"expression": "Params.H"} to keep it
            bound to variables; the same form works for second_length
        symmetric: Pad equally in both directions (only dimension)
        reversed: Pad in reverse direction
        end_condition: dimension | two_lengths | up_to_first | up_to_face
        second_length: mm, only and required for two_lengths
        target_selection: revision-checked face (incl. datum plane), only for up_to_face
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "pad",
                   sketch_name=sketch_name, length=_plain(length), name=name,
                   symmetric=symmetric, reversed=reversed,
                   end_condition=end_condition, second_length=_plain(second_length),
                   target_selection=target_selection.model_dump() if target_selection else None,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_pocket(doc_name: InternalName, sketch_name: str, length: float | ProfileExpression = 10.0, name: str = "Pocket",
                      through_all: bool = False, reversed: bool = False,
                      symmetric: bool = False, end_condition: str = None,
                      second_length: float | ProfileExpression = None,
                      target_selection: SubelementSelection = None) -> ContractResponse:
    """Create a pocket (subtractive extrusion) from a sketch.

    Requires an existing solid in the sketch's Body. Options as partdesign_pad plus through_all.

    Args:
        length: Pocket depth in mm (>0; unused for through_all/up_to_*), or {"expression": text}; also second_length
        through_all: Cut through entire part; conflicts with any other end_condition
        end_condition: dimension | two_lengths | through_all | up_to_first | up_to_face
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "pocket",
                   sketch_name=sketch_name, length=_plain(length), name=name,
                   through_all=through_all, reversed=reversed, symmetric=symmetric,
                   end_condition=end_condition, second_length=_plain(second_length),
                   target_selection=target_selection.model_dump() if target_selection else None,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_revolution(doc_name: InternalName, sketch_name: str, angle: float | ProfileExpression = 360.0,
                          name: str = "Revolution", axis: str = "V",
                          reversed: bool = False, symmetric: bool = False,
                          second_angle: float | ProfileExpression = None, axis_name: str = None) -> ContractResponse:
    """Revolve a sketch around an axis to create a solid of revolution.

    Args:
        angle: Revolution angle in degrees, (0, 360], or {"expression": text}; also second_angle
        axis: 'V' (sketch Y), 'H' (sketch X), 'N' (sketch normal; degenerate for sketch profiles and
            rejected by the zero-volume check)
        second_angle: degrees in the opposite direction; angle + second_angle <= 360; not with symmetric
        axis_name: datum axis (PartDesign::Line) in the same Body, overrides axis
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "revolution",
                   sketch_name=sketch_name, angle=_plain(angle), name=name,
                   axis=axis, reversed=reversed, symmetric=symmetric,
                   second_angle=_plain(second_angle), axis_name=axis_name,
                   doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_groove(doc_name: InternalName, sketch_name: str, angle: float | ProfileExpression = 360.0,
                      name: str = "Groove", axis: str = "V",
                      reversed: bool = False, symmetric: bool = False,
                      second_angle: float | ProfileExpression = None, axis_name: str = None) -> ContractResponse:
    """Create a groove (subtractive revolution); options as partdesign_revolution, requires a base solid."""
    result = _call("freecad_ai_bridge.partdesign_ops", "groove",
                   sketch_name=sketch_name, angle=_plain(angle), name=name,
                   axis=axis, reversed=reversed, symmetric=symmetric,
                   second_angle=_plain(second_angle), axis_name=axis_name,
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
def partdesign_hole(doc_name: InternalName, sketch_name: str, diameter: Dimension, depth: Dimension,
                    name: str = "Hole", threaded: bool = False,
                    thread_type: Literal["ISO", "UTS"] = "ISO", thread_size: str = "M6",
                    thread_pitch: Annotated[float, Field(gt=0)] = None, through_all: bool = False,
                    cut_type: str = "simple", cut_diameter: Dimension = None,
                    cut_depth: Dimension = None,
                    countersink_angle: CountersinkAngle = 90,
                    modeled_thread: Annotated[bool, Field(description="With threaded: cut the real helical thread into the solid (slower).")] = False) -> ContractResponse:
    """Create a hole feature: one hole per circle or point of the profile sketch in a PartDesign Body that already has a solid.

    Args:
        sketch_name: Sketch with center point(s) or circles for hole positions
        diameter: Drilled hole diameter in mm; also honoured for threaded holes (replaces FreeCAD's tap-drill default)
        depth: Hole depth in mm (ignored for the length when through_all)
        threaded: Create threaded hole metadata; the thread itself is only cut with modeled_thread
        thread_type: 'ISO' (metric; coarse, fine when thread_pitch selects a fine pitch) or 'UTS' (UNC; the size defines the pitch)
        thread_size: Thread size (e.g., 'M6', 'M8', '1/4'); thread_pitch in mm is ISO only (e.g. 0.75 for M6 fine)
        cut_type: 'simple', 'counterbore' (cut_diameter + cut_depth) or 'countersink' (cut_diameter + countersink_angle in degrees)

    diameter, depth, cut_diameter, cut_depth and countersink_angle also take {"expression": text} and stay bound to it.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "hole",
                   sketch_name=sketch_name, diameter=_plain(diameter), depth=_plain(depth),
                   name=name, threaded=threaded, thread_type=thread_type,
                   thread_size=thread_size, thread_pitch=thread_pitch,
                   through_all=through_all, cut_type=cut_type,
                   cut_diameter=_plain(cut_diameter), cut_depth=_plain(cut_depth),
                   countersink_angle=_plain(countersink_angle), modeled_thread=modeled_thread, doc_name=doc_name)
    return _created(result, doc_name)
FaceSelections = Annotated[list[SubelementSelection], Field(
    min_length=1, max_length=256,
    description="Revision-checked face selections from select_subelement/list_subelements of the base feature; no duplicates, requery after any change.")]


@mcp.tool()
def partdesign_fillet(doc_name: InternalName, base_name: str, radius: Dimension, edges: EdgeSelections = None,
                     name: str = "Fillet", edge_filter: EdgeFilterArgument = None) -> ContractResponse:
    """Add a constant-radius fillet to edges of the Body Tip (the base must be the Tip).

    Args:
        base_name: Name of the feature to fillet; must be the Tip of its Body
        edges: Revision-checked edge selections of the base feature; exactly one of edges and edge_filter
        edge_filter: Describe the edges instead, e.g. {'filters': {'geometry_type': 'line', 'axis': [0,0,1], 'convexity': 'convex'}, 'expected_count': 4}
        radius: Fillet radius in mm, or {"expression": text}; too large a radius is rejected with a rollback
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "fillet",
                   base_name=base_name, radius=_plain(radius), name=name, doc_name=doc_name,
                   edges=None if edges is None else [edge.model_dump() for edge in edges],
                   edge_filter=None if edge_filter is None else edge_filter.model_dump(exclude_none=True))
    return _created(result, doc_name)


@mcp.tool()
def partdesign_chamfer(doc_name: InternalName, base_name: str, size: Dimension, edges: EdgeSelections = None,
                       name: str = "Chamfer", second_size: Dimension = None, edge_filter: EdgeFilterArgument = None) -> ContractResponse:
    """Add a chamfer to edges of the Body Tip (the base must be the Tip).

    Args:
        base_name: Name of the feature to chamfer; must be the Tip of its Body
        edges: Revision-checked edge selections of the base feature; exactly one of edges and edge_filter
        edge_filter: Describe the edges instead, as in partdesign_fillet
        size: Chamfer distance in mm (equal distances unless second_size is given)
        second_size: Second distance in mm for a two-distances chamfer; both also take {"expression": text}
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "chamfer",
                   base_name=base_name, size=_plain(size), name=name, second_size=_plain(second_size), doc_name=doc_name,
                   edges=None if edges is None else [edge.model_dump() for edge in edges],
                   edge_filter=None if edge_filter is None else edge_filter.model_dump(exclude_none=True))
    return _created(result, doc_name)


@mcp.tool()
def partdesign_thickness(doc_name: InternalName, base_name: str, faces: FaceSelections, value: Dimension,
                         name: str = "Thickness", direction: Literal["inside", "outside"] = "inside",
                         join: Literal["arc", "intersection"] = "arc") -> ContractResponse:
    """Shell the Body Tip: the selected faces are removed and the walls get the given thickness.

    Args:
        base_name: Feature name; must be the Tip of its Body
        faces: Revision-checked face selections to remove (open faces)
        value: Wall thickness in mm, or {"expression": text}
        direction: 'inside' grows the wall into the solid (outer size unchanged), 'outside' away from it
        join: Corner join 'arc' (rounded) or 'intersection' (sharp)
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "thickness",
                   base_name=base_name, faces=[face.model_dump() for face in faces], value=_plain(value),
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
                              length: Dimension = 100.0,
                              occurrences: Occurrences = 3,
                              name: str = "LinearPattern", feature_names: list = None,
                              direction_name: str = None) -> ContractResponse:
    """Create a linear pattern (array) of a feature.

    Args:
        feature_name: Feature to pattern
        direction: Body origin axis 'X', 'Y', or 'Z'; direction_name (datum axis of the Body) takes precedence
        length: Distance between the first and the last copy in mm
        occurrences: Number of copies including original, 2..100; length and occurrences also take {"expression": text}
        feature_names: Additional originals of the same Body
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "linear_pattern",
                   feature_name=feature_name, direction=direction,
                   length=_plain(length), occurrences=_plain(occurrences),
                   name=name, feature_names=feature_names,
                   direction_name=direction_name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_polar_pattern(doc_name: InternalName, feature_name: str, axis: str = "Z",
                             angle: Angle = 360.0,
                             occurrences: Occurrences = 6,
                             name: str = "PolarPattern", feature_names: list = None,
                             axis_name: str = None) -> ContractResponse:
    """Create a polar (circular) pattern of a feature.

    Args:
        axis: Body origin axis 'X', 'Y', or 'Z'; axis_name (datum axis of the Body) takes precedence
        angle: Total angle in degrees; 360 spreads the copies evenly, less puts the last copy angle degrees from the first
        occurrences: Number of copies including original, 2..100; angle and occurrences also take {"expression": text}
        feature_names: Additional originals of the same Body
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "polar_pattern",
                   feature_name=feature_name, axis=axis,
                   angle=_plain(angle), occurrences=_plain(occurrences),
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
    reversed (bool). Every number may also be {"expression": text}, which binds the dimension to variables.
    Parameters ignored by the feature's current mode (e.g. second_length without two lengths, depth of a
    through-all hole) are rejected; a Draft angle is nonzero with |angle| < 90. The edit is rolled back when it
    invalidates the feature, a later feature or the Tip. profile_names: one sketch (two or more for lofts) of the same Body.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "edit_feature",
                   feature_name=feature_name, profile_names=profile_names,
                   parameters=parameters, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_helix(
    doc_name: InternalName,
    sketch_name: str,
    pitch: Annotated[float, Field(gt=0, description="Advance per turn in mm.")] = None,
    height: Annotated[float, Field(gt=0, description="Total advance along the axis in mm.")] = None,
    turns: Annotated[float, Field(gt=0, le=200, description="Number of turns.")] = None,
    operation: Annotated[Literal["additive", "subtractive"], Field(description="additive (spring, worm) or subtractive (groove).")] = "additive",
    axis: Annotated[str, Field(description="Sketch axis 'V' (sketch Y) or 'H' (sketch X).")] = "V",
    axis_name: str = None,
    left_handed: Annotated[bool, Field(description="Left-hand helix.")] = False,
    reversed: bool = False,
    cone_angle: Annotated[float, Field(gt=-80, lt=80, description="Cone angle in degrees; 0 is cylindrical.")] = 0.0,
    name: str = None,
) -> ContractResponse:
    """Sweep a sketch profile along a helix in a PartDesign Body: spring, worm or groove.

    Give exactly two of pitch, height and turns. The profile sketch must contain the helix axis in its plane, lie beside the
    axis without crossing it, and be smaller than the pitch so that turns do not overlap. The helix advances along the sketch
    axis (reversed flips it); note that the V axis of an XZ sketch from create_sketch points to global -Z unless z_up=true. For ISO screw threads use
    partdesign_external_thread or partdesign_hole with modeled_thread instead.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "helix", sketch_name=sketch_name, pitch=pitch, height=height,
                   turns=turns, operation=operation, axis=axis, axis_name=axis_name, left_handed=left_handed,
                   reversed=reversed, cone_angle=cone_angle, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_primitive(
    doc_name: InternalName,
    body_name: str,
    kind: Annotated[Literal["box", "cylinder", "sphere", "cone", "torus", "prism"], Field(description="Primitive solid.")],
    operation: Annotated[Literal["additive", "subtractive"], Field(description="Add material or cut it away.")] = "additive",
    length: Annotated[float, Field(gt=0, description="Box X size in mm.")] = None,
    width: Annotated[float, Field(gt=0, description="Box Y size in mm.")] = None,
    height: Annotated[float, Field(gt=0, description="Height along local Z in mm (box, cylinder, cone, prism).")] = None,
    radius: Annotated[float, Field(gt=0, description="Radius in mm: cylinder, sphere, cone bottom, torus ring, prism circumradius.")] = None,
    radius2: Annotated[float, Field(ge=0, description="Cone top radius or torus tube radius in mm.")] = None,
    sides: Annotated[int, Field(ge=3, le=100, description="Prism side count.")] = None,
    x: float = 0, y: float = 0, z: float = 0,
    rotation_x: float = 0, rotation_y: float = 0, rotation_z: float = 0,
    name: str = None,
) -> ContractResponse:
    """Add or cut a primitive solid as a feature of a PartDesign Body (no sketch needed).

    Position and rotation (degrees) are in Body coordinates. A box starts with its corner at the position and grows in +X, +Y, +Z;
    cylinder, cone and prism stand with their base centre there; sphere and torus are centred. An added primitive must touch the
    existing solid; cutting needs one.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "primitive", body_name=body_name, kind=kind, operation=operation,
                   length=length, width=width, height=height, radius=radius, radius2=radius2, sides=sides, x=x, y=y, z=z,
                   rotation_x=rotation_x, rotation_y=rotation_y, rotation_z=rotation_z, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_external_thread(
    doc_name: InternalName,
    face_selection: Annotated[SubelementSelection, Field(description="Cylindrical outer face of the Body, from select_subelement/list_subelements.")],
    thread_size: Annotated[str, Field(description="Metric ISO size such as M8 or M8x1.0; the cylinder diameter must match.")],
    length: Annotated[float, Field(gt=0, description="Thread length from the free end in mm; default the whole face.")] = None,
    thread_pitch: Annotated[float, Field(gt=0, description="Pitch in mm; default the ISO coarse pitch.")] = None,
    left_handed: Annotated[bool, Field(description="Left-hand thread.")] = False,
    other_end: Annotated[bool, Field(description="With two free ends: start at the lower one.")] = False,
    name: str = "Thread",
) -> ContractResponse:
    """Cut a modelled ISO metric screw thread into a shaft or stud of a PartDesign Body.

    The thread starts at the free end of the cylinder (the upper one, +Z, when both are free; see other_end). Creates a profile sketch and a subtractive helix. The profile is placed
    from the current face; it does not follow later changes of the cylinder. Internal threads: partdesign_hole with modeled_thread.
    """
    result = _call("freecad_ai_bridge.partdesign_ops", "external_thread", face_selection=face_selection.model_dump(),
                   thread_size=thread_size, length=length, thread_pitch=thread_pitch, left_handed=left_handed,
                   other_end=other_end, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_hole_pattern(
    doc_name: InternalName,
    face_selection: Annotated[SubelementSelection, Field(description="Planar face of the Body to drill into.")],
    pattern: Annotated[HolePattern, Field(description="Where the holes go.")],
    diameter: Annotated[Dimension, Field(description="Drill diameter in mm, or {expression}.")],
    depth: Annotated[Dimension, Field(description="Hole depth in mm, or {expression}; omit with through_all.")] = None,
    through_all: bool = False,
    cut_type: Annotated[Literal["simple", "counterbore", "countersink"], Field(description="Head recess.")] = "simple",
    cut_diameter: Dimension = None,
    cut_depth: Dimension = None,
    countersink_angle: CountersinkAngle = 90,
    threaded: bool = False,
    thread_size: str = "M6",
    modeled_thread: Annotated[bool, Field(description="With threaded: cut the real helical thread into the solid (slower).")] = False,
    name: str = "Holes",
) -> ContractResponse:
    """Drill several holes into a face in one call: single, grid, the four corners, or a bolt circle.

    Positions are relative to the middle of the face; x is global +X (global +Y on faces looking along X), y completes it with
    the face normal out of the material. Blind holes end in a 118 degree drill point beyond depth. Creates one dimensioned sketch on the face and one Hole feature; every hole must lie
    completely on the face. The result reports the face frame.
    diameter, depth, cut_*, countersink_angle and the pattern's counts, pitches, inset and pitch_diameter also take {expression}.
    A bound grid count or bolt circle gives one Hole (hole_feature) plus a pattern named like 'name'.
    """
    result = _call("freecad_ai_bridge.assist_ops", "hole_pattern", face_selection=face_selection.model_dump(),
                   pattern=pattern.model_dump(), diameter=_plain(diameter), depth=_plain(depth), through_all=through_all,
                   cut_type=cut_type, cut_diameter=_plain(cut_diameter), cut_depth=_plain(cut_depth),
                   countersink_angle=_plain(countersink_angle), threaded=threaded,
                   thread_size=thread_size, modeled_thread=modeled_thread, name=name, doc_name=doc_name)
    return _created(result, doc_name)


@mcp.tool()
def partdesign_face_feature(
    doc_name: InternalName,
    face_selection: Annotated[SubelementSelection, Field(description="Planar face of the Body.")],
    operation: Annotated[Literal["cutout", "boss", "rib", "snap_hook", "dome", "press_pull"], Field(
        description="cutout removes material, boss adds it; rib, snap_hook, dome add a form; press_pull moves the face.")],
    shape: Annotated[FaceShape | None, Field(description="cutout, boss: outline; dome: circle.")] = None,
    depth: Annotated[float, Field(gt=0, description="cutout: depth into the part in mm.")] = None,
    through_all: Annotated[bool, Field(description="cutout: cut through the whole part.")] = False,
    height: Annotated[float, Field(allow_inf_nan=False,
        description="boss, dome: height above the face in mm; press_pull: distance, negative pushes in.")] = None,
    name: str = None,
    screw: Annotated[ScrewSize | None, Field(description="boss with a circle: core hole for this screw (screw boss).")] = None,
    rib: Annotated[RibSpec | None, Field(description="rib: wall along a line on the face.")] = None,
    hook: Annotated[HookSpec | None, Field(description="snap_hook: cantilever hook standing on the face.")] = None,
) -> ContractResponse:
    """Cut an opening or recess into a face, raise a boss, rib, snap hook or dome from it, or move the face, in one call.

    Positions are relative to the middle of the face, with the same axes as partdesign_hole_pattern. Creates one dimensioned
    sketch attached to the face and a Pocket, Pad or Revolution; press_pull needs no sketch.
    """
    result = _call("freecad_ai_bridge.assist_ops", "face_feature", face_selection=face_selection.model_dump(),
                   operation=operation, shape=None if shape is None else shape.model_dump(), depth=depth,
                   through_all=through_all, height=height, name=name, doc_name=doc_name, screw=screw,
                   rib=None if rib is None else rib.model_dump(by_alias=True, exclude_none=True),
                   hook=None if hook is None else hook.model_dump(exclude_none=True))
    return _created(result, doc_name)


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


Point3 = Annotated[list[Annotated[float, Field(strict=True, allow_inf_nan=False)]], Field(min_length=3, max_length=3)]


@mcp.tool()
def partdesign_enclosure(
    doc_name: InternalName, length: Annotated[float, Field(gt=0, description="Outer size along X in mm.")],
    width: Annotated[float, Field(gt=0, description="Outer size along Y in mm.")],
    height: Annotated[float, Field(gt=0, description="Outer height with lid in mm.")],
    wall: Annotated[float, Field(ge=0.4, description="Thickness of walls, floor and lid plate in mm.")] = 2.0,
    corner_radius: Annotated[float, Field(ge=0, description="Outer radius of the vertical corners in mm; 0 = sharp.")] = 4.0,
    lip_height: Annotated[float, Field(gt=0, description="Height of the lid lip reaching into the case in mm.")] = 3.0,
    clearance: Annotated[float, Field(ge=0, description="Gap between lip and wall in mm.")] = 0.2,
    screw: Annotated[ScrewSize | None, Field(description="Adds four corner bosses with core holes and counterbored holes for "
                                                         "socket head screws in the lid; null = push-on lid.")] = None,
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$", max_length=64, description="Prefix of all created objects.")] = "Case",
) -> ContractResponse:
    """Build a complete box with fitting lid in one call: two PartDesign bodies <name>Base and <name>Lid plus the VarSet
    <name>Params (bottom at Z=0, centred on the Z axis, lid in place). Change sizes afterwards with edit_varset.
    One Undo removes everything."""
    result = _call("freecad_ai_bridge.assist_ops", "create_enclosure", doc_name=doc_name, length=length, width=width,
                   height=height, wall=wall, corner_radius=corner_radius, lip_height=lip_height, clearance=clearance,
                   screw=screw, name=name)
    return success(result, doc_name, result["base_body"])


@mcp.tool()
def partdesign_screw_connection(
    doc_name: InternalName,
    head_face: Annotated[SubelementSelection, Field(description="Planar face of the upper part where the screw heads sit.")],
    target_body: Annotated[str, Field(min_length=1, description="PartDesign Body behind it that gets the threaded core holes.")],
    positions: Annotated[list[Point3], Field(min_length=1, max_length=32, description=(
        "Screw axes as points [x, y, z] in document coordinates on head_face."))],
    screw: Annotated[ScrewSize, Field(description="Metric screw size.")] = "M4",
    head: Annotated[Literal["socket_head", "countersunk", "none"], Field(description=(
        "Recess for the head: counterbore for socket head cap screws, 90 degree countersink, or none."))] = "socket_head",
    thread_depth: Annotated[float | None, Field(gt=0, description="Core hole depth in mm; default 2 x screw diameter.")] = None,
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$", max_length=64, description="Prefix of the created features.")] = "Screw",
) -> ContractResponse:
    """Screw two parts together in one call: clearance holes through the part of head_face and tap core holes in target_body,
    both with the usual metric sizes. Creates no screw solids. One Undo removes all holes."""
    result = _call("freecad_ai_bridge.assist_ops", "screw_connection", doc_name=doc_name, head_face=head_face.model_dump(),
                   target_body=target_body, positions=positions, screw=screw, head=head, thread_depth=thread_depth, name=name)
    return success(result, doc_name, result["core_holes"])
