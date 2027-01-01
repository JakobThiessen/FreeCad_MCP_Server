"""Raised or engraved text on a freeform face (B-spline, Bezier, sphere, cone, torus, revolved, extruded ...).

The outlines are projected along one direction, the face normal at the anchor, onto the face. The letter solids are the
part of a thickness layer of the face that lies inside that projection, so their height measured square to the surface is
the same everywhere. Only the plain fixed copy is made here (rebuilt by part_regenerate).
"""

import math

import FreeCAD
import Part

from freecad_ai_bridge.contracts import BridgeError

_MAX_TILT = 60.0  # degrees between the face normal under a letter and the projection direction
_TOLERANCE = 1e-4


def _invalid(message):
    raise BridgeError("invalid_arguments", message)


def _axes(normal):
    """Reading directions as on planar faces: X along +X (+Y on faces looking along X)."""
    reference = FreeCAD.Vector(0, 1, 0) if abs(normal.x) > 0.99 else FreeCAD.Vector(1, 0, 0)
    x_axis = reference - normal * reference.dot(normal)
    x_axis.normalize()
    return x_axis, normal.cross(x_axis)


def _normal_at(face, point):
    return face.normalAt(*face.Surface.parameter(point))


def _middle(face):
    """The point of the face next to its centre of mass; on a face that wraps around (sphere, cone, vase) the centre of
    mass is far inside, there the middle of the parameter range is taken."""
    distance, pairs, _info = face.distToShape(Part.Vertex(face.CenterOfMass))
    if distance <= 0.15 * math.sqrt(face.Area):
        return pairs[0][0]
    u_min, u_max, v_min, v_max = face.ParameterRange
    return face.valueAt((u_min + u_max) / 2, (v_min + v_max) / 2)


def _anchor(face, along, around):
    """(point on the face, outward normal there). offset is measured in the tangent plane at the middle of the face and
    dropped onto the face along the normal of that middle."""
    middle = _middle(face)
    normal = _normal_at(face, middle)
    x_axis, y_axis = _axes(normal)
    start = middle + x_axis * along + y_axis * around
    reach = face.BoundBox.DiagonalLength + 1
    hits = Part.makeLine(start - normal * reach, start + normal * reach).section(face).Vertexes
    if not hits:
        _invalid("The text anchor is not on the face; check offset (middle of the face plus offset)")
    point = min((vertex.Point for vertex in hits), key=start.distanceToPoint)
    return point, _normal_at(face, point)


def _prism(shape, direction, reach):
    """shape (flat, through the anchor) swept from -reach to +reach along direction."""
    low = shape.copy()
    low.translate(direction * -reach)
    return low.extrude(direction * (2 * reach))


def _check_surface(patch, normal, depth):
    limit = math.cos(math.radians(_MAX_TILT))
    for face in patch.Faces:
        surface = face.Surface
        sign = -1.0 if face.Orientation == "Reversed" else 1.0
        points = face.tessellate(0.2)[0] + [vertex.Point for vertex in face.Vertexes]
        u_min, u_max, v_min, v_max = face.ParameterRange
        points += [face.valueAt(u, v) for u, v in ((u_min + (u_max - u_min) * i / 8, v_min + (v_max - v_min) * j / 8)
                                                    for i in range(9) for j in range(9))
                   if face.isPartOfDomain(u, v)]
        for point in points:
            u, v = surface.parameter(point)
            if face.normalAt(u, v).dot(normal) < limit:
                _invalid(f"The face is too strongly curved under this text: it turns more than {_MAX_TILT:g} degrees away "
                         "from the projection direction. Use a smaller height, fewer characters or another offset")
            try:
                curvatures = (surface.curvature(u, v, "Max"), surface.curvature(u, v, "Min"))
            except Exception:  # undefined at a singular point; the validity check of the solid remains
                continue
            if any(depth * sign * value > 0.9 for value in curvatures):
                radius = 1 / max(abs(value) for value in curvatures)
                _invalid(f"depth {abs(depth):g} mm is too much for the curvature of this face (radius about {radius:.2g} mm)")


def _layer_tools(face, prism, patch, frame, box, depth):
    """Solids of constant thickness under the letters; the region layer first, the letter patches as fallback."""
    margin = 2 * abs(depth) + 1
    rectangle = Part.makePlane(box.XLength + 2 * margin, box.YLength + 2 * margin,
                               FreeCAD.Vector(box.XMin - margin, box.YMin - margin, 0))
    rectangle.Placement = frame
    reach = prism.BoundBox.DiagonalLength
    try:
        region = face.common(_prism(rectangle, frame.Rotation.multVec(FreeCAD.Vector(0, 0, 1)), reach))
        layers = [piece.makeOffsetShape(depth, _TOLERANCE, fill=True) for piece in region.Faces]
        tool = prism.common(Part.makeCompound(layers))
        if tool.Solids and tool.isValid() and all(layer.isValid() for layer in layers):
            yield tool.Solids
    except Part.OCCError:
        pass
    try:
        tools = [piece.makeOffsetShape(depth, _TOLERANCE, fill=True) for piece in patch.Faces]
    except Part.OCCError:
        return
    if all(tool.isValid() and tool.Solids for tool in tools):
        yield [solid for tool in tools for solid in tool.Solids]


def emboss(target, letters, depth, along, around):
    """(owner, solid): letters (flat, XY plane, anchor at the origin) raised (depth > 0) or engraved on a freeform face."""
    owner, face = target
    depth = float(depth)
    point, normal = _anchor(face, along, around)
    x_axis, y_axis = _axes(normal)
    frame = FreeCAD.Placement(point, FreeCAD.Rotation(x_axis, y_axis, normal, "XYZ"))
    box = letters.BoundBox
    flat = letters.copy()
    flat.Placement = frame
    radius = math.hypot(max(abs(box.XMin), abs(box.XMax)), max(abs(box.YMin), abs(box.YMax)))
    # a surface within the allowed tilt leaves the tangent plane by at most tan(60) x radius
    reach = 2 * radius + abs(depth) + 1
    prism = _prism(flat, normal, reach)
    patch = face.common(prism)
    if not patch.Faces:
        _invalid("The text does not touch the face; check offset and size")
    _check_surface(patch, normal, depth)
    projected = sum(abs(piece.extrude(normal).Volume) for piece in patch.Faces)
    if abs(projected - letters.Area) > max(1e-3 * letters.Area, 1e-3):
        _invalid("The text does not fit on the face: it runs over an edge or a hole, or the face folds under it. "
                 "Check offset, size and angle")
    base = owner.Shape
    # volumes of large freeform solids are only good to a few 1e-4, which can exceed what a few letters amount to:
    # the volume check only catches a gross failure of the boolean
    noise = 1e-3 * base.Volume
    for tools in _layer_tools(face, prism, patch, frame, box, depth):
        volume = sum(solid.Volume for solid in tools)
        if volume <= 0:
            continue
        try:
            result = (base.fuse(tools) if depth > 0 else base.cut(tools)).removeSplitter()
        except Part.OCCError:
            continue
        change = (result.Volume - base.Volume) * (1 if depth > 0 else -1)
        if (not result.isValid() or len(result.Faces) <= len(base.Faces)
                or not -noise < change <= 1.01 * volume + noise):
            continue
        if len(result.Solids) != len(base.Solids):
            _invalid("Parts of the text would float free or cut the part apart; check offset, size and depth")
        return owner, result
    _invalid("No valid solid can be built from this text on the face; try another offset, size or depth")
