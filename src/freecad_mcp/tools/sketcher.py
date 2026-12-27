"""MCP tools: sketcher."""

import xmlrpc.client
from typing import Annotated
from pydantic import Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure, success
from freecad_mcp import app
from freecad_mcp.app import (
    BoltCircleProfile,
    CircleProfile,
    HoleGridProfile,
    InternalName,
    PolygonProfile,
    RectangleProfile,
    SlotProfile,
    SubelementSelection,
    _call,
    mcp,
)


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
        result = app._conn.call_function("freecad_ai_bridge.sketcher_ops", "add_profile", doc_name=doc_name, sketch_name=sketch_name,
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
