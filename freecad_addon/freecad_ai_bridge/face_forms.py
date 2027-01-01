"""Shapes on a planar face that are more than an extruded outline: rib, snap hook, dome, press-pull.

Each one is an ordinary PartDesign feature (Pad, Pocket, Revolution) on a sketch that stays attached to the face.
"""

import math

import FreeCAD
import Part
import Sketcher

from freecad_ai_bridge import partdesign_ops
from freecad_ai_bridge.contracts import BridgeError


def _invalid(message):
    raise BridgeError("invalid_arguments", message)


def _values(spec, label, required, optional=()):
    if not isinstance(spec, dict) or not set(required) <= set(spec) <= set(required) | set(optional):
        _invalid(f"{label} takes {', '.join(required)}" + (f" and optionally {', '.join(optional)}" if optional else ""))
    return spec


def _positive(spec, key, zero=False):
    value = spec.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or (value == 0 and not zero):
        _invalid(f"{key} must be a {'non-negative' if zero else 'positive'} number")
    return float(value)


def _point(value, label):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in value)):
        _invalid(f"{label} must be [x, y] in mm from the middle of the face")
    return float(value[0]), float(value[1])


def upright_sketch(doc, body, sketch, frame, at, direction, name):
    """Turn a fresh face sketch so that it stands on the face: its X runs along direction (in face coordinates), its Y is
    the face normal and its origin is the face point at."""
    x_axis = frame.Rotation.multVec(FreeCAD.Vector(direction[0], direction[1], 0))
    x_axis.normalize()
    normal = frame.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    placement = FreeCAD.Placement(frame.multVec(FreeCAD.Vector(at[0], at[1], 0)),
                                  FreeCAD.Rotation(x_axis, normal, x_axis.cross(normal), "XYZ"))
    wanted = body.getGlobalPlacement().inverse().multiply(placement)
    sketch.AttachmentOffset = FreeCAD.Placement()
    doc.recompute()
    sketch.AttachmentOffset = sketch.Placement.inverse().multiply(wanted)
    sketch.Label = name
    doc.recompute()
    return sketch


def outline(doc, sketch, points, arc_from=None, arc_through=None):
    """Closed outline through points; the edge starting at index arc_from is an arc through arc_through."""
    vectors = [FreeCAD.Vector(x, y, 0) for x, y in points]
    for index, start in enumerate(vectors):
        end = vectors[(index + 1) % len(vectors)]
        if index == arc_from:
            sketch.addGeometry(Part.ArcOfCircle(start, FreeCAD.Vector(*arc_through, 0), end), False)
        else:
            sketch.addGeometry(Part.LineSegment(start, end), False)
    sketch.addConstraint([Sketcher.Constraint("Block", index) for index in range(len(vectors))])
    doc.recompute()


def rib(doc, body, sketch, frame, spec, name):
    spec = _values(spec, "rib", ("from", "to", "thickness", "height"), ("end_height",))
    start, end = _point(spec["from"], "rib.from"), _point(spec["to"], "rib.to")
    length = math.dist(start, end)
    if length < 0.01:
        _invalid("rib.from and rib.to are the same point")
    height, thickness = _positive(spec, "height"), _positive(spec, "thickness")
    low = _positive(spec, "end_height", zero=True) if "end_height" in spec else height
    upright_sketch(doc, body, sketch, frame, start, (end[0] - start[0], end[1] - start[1]), name + "Sketch")
    points = [(0, 0), (length, 0)] + ([(length, low)] if low else []) + [(0, height)]
    outline(doc, sketch, points)
    return partdesign_ops.pad(sketch.Name, thickness, name=name, symmetric=True, doc_name=doc.Name)


def snap_hook(doc, body, sketch, frame, spec, name):
    spec = _values(spec, "hook", ("width", "height", "thickness", "overhang"), ("position", "angle"))
    width, height, thickness, overhang = (_positive(spec, key) for key in ("width", "height", "thickness", "overhang"))
    catch = height - 1.8 * overhang
    if catch <= 0:
        _invalid("hook.height must be larger than 1.8 x overhang")
    at = _point(spec.get("position", [0, 0]), "hook.position")
    angle = math.radians(float(spec.get("angle", 0.0)))
    direction = (math.cos(angle), math.sin(angle))
    upright_sketch(doc, body, sketch, frame, at, direction, name + "Sketch")
    half = thickness / 2
    outline(doc, sketch, [(-half, 0), (half, 0), (half, catch), (half + overhang, catch), (half, height), (-half, height)])
    return partdesign_ops.pad(sketch.Name, width, name=name, symmetric=True, doc_name=doc.Name)


def dome(doc, body, sketch, frame, shape, height, name):
    if not isinstance(shape, dict) or shape.get("kind") != "circle":
        _invalid("A dome needs a circle shape")
    radius = _positive(shape, "diameter") / 2
    height = _positive({"height": height}, "height")
    if height > radius + 1e-9:
        _invalid("A dome is at most as high as its radius")
    at = _point(shape.get("position") or [0, 0], "shape.position")
    upright_sketch(doc, body, sketch, frame, at, (1, 0), name + "Sketch")
    sphere = (radius * radius + height * height) / (2 * height)
    centre = height - sphere
    half_angle = math.atan2(radius, -centre) / 2
    through = (sphere * math.sin(half_angle), centre + sphere * math.cos(half_angle))
    outline(doc, sketch, [(0, 0), (radius, 0), (0, height)], arc_from=1, arc_through=through)
    return partdesign_ops.revolution(sketch.Name, 360.0, name=name, axis="V", doc_name=doc.Name)


def press_pull(doc, body, subelement, owner, distance, name):
    """Move one face: a positive distance adds material along the face normal, a negative one removes it."""
    if isinstance(distance, bool) or not isinstance(distance, (int, float)) or not math.isfinite(distance) or distance == 0:
        _invalid("press_pull needs height: positive pulls the face out, negative pushes it in")
    if body.Tip != owner:
        _invalid("press_pull works on a face of the Body's last feature (its Tip)")
    feature = body.newObject("PartDesign::Pad" if distance > 0 else "PartDesign::Pocket", name)
    feature.Profile = (owner, [subelement])
    feature.Length = abs(float(distance))
    doc.recompute()
    if "Invalid" in feature.State or len(feature.Shape.Solids) != 1:
        raise BridgeError("recompute_failed", "The face cannot be moved that far")
    return {"name": feature.Name}


def lettering_face(doc, face_selection):
    """(object, face) of a selection; resolve before anything else changes the document."""
    from freecad_ai_bridge.geometry_ops import _resolve

    support, owner, face, kind = _resolve(face_selection)
    if support.Name != doc.Name or kind != "face" or not owner.Shape.Solids:
        _invalid("face_selection must be a face of a solid in this document")
    return owner, face.copy()


def lettering_values(depth, offset):
    """(along, around) of the text anchor; rejects a missing or zero depth."""
    if isinstance(depth, bool) or not isinstance(depth, (int, float)) or not math.isfinite(depth) or depth == 0:
        _invalid("face_selection needs depth: positive raises the text, negative engraves it")
    return _point(offset or [0, 0], "offset")


def text_frame(face, along, around):
    """(placement, normal) of the text anchor on a planar face: X reads along +X (+Y on faces looking along X)."""
    u_min, u_max, v_min, v_max = face.ParameterRange
    normal = face.normalAt((u_min + u_max) / 2, (v_min + v_max) / 2)
    reference = FreeCAD.Vector(0, 1, 0) if abs(normal.x) > 0.99 else FreeCAD.Vector(1, 0, 0)
    x_axis = reference - normal * reference.dot(normal)
    x_axis.normalize()
    y_axis = normal.cross(x_axis)
    return (FreeCAD.Placement(face.CenterOfMass + x_axis * along + y_axis * around,
                              FreeCAD.Rotation(x_axis, y_axis, normal, "XYZ")), normal)


def emboss(target, text_shape, depth, offset):
    """Raise (depth > 0) or engrave (depth < 0) flat lettering on a face; returns (base, solid). Faces that are neither
    planar nor cylindrical are handled by freeform_text.

    text_shape lies in the XY plane with its anchor (the offset point) at the origin. On a cylinder the letters are
    projected radially, so wide text stretches toward its ends.
    """
    along, around = lettering_values(depth, offset)
    owner, face = target
    box = text_shape.BoundBox
    letters = text_shape.copy()
    height = abs(float(depth))
    u_min, u_max, v_min, v_max = face.ParameterRange
    if isinstance(face.Surface, Part.Plane):
        letters.Placement, normal = text_frame(face, along, around)
        tool = letters.extrude(normal * (height if depth > 0 else -height))
    elif isinstance(face.Surface, Part.Cylinder):
        surface = face.Surface
        axis, radius = FreeCAD.Vector(surface.Axis), float(surface.Radius)
        if max(abs(box.XMin), abs(box.XMax)) > 0.8 * radius:
            _invalid(f"The text is {box.XLength:.1f} mm wide, too wide for radius {radius:g} mm")
        if depth < 0 and height >= radius:
            _invalid("The engraving is deeper than the radius")
        angle = (u_min + u_max) / 2 + math.radians(around)
        point = face.valueAt(angle, (v_min + v_max) / 2)
        middle = surface.Center + axis * (point - surface.Center).dot(axis)
        radial = point - middle
        radial.normalize()
        if face.normalAt(angle, (v_min + v_max) / 2).dot(radial) < 0:
            _invalid("Lettering goes on the outside of a cylinder, not into a bore")
        tangent = axis.cross(radial)
        letters.Placement = FreeCAD.Placement(middle + axis * along + radial * (radius * 0.4),
                                              FreeCAD.Rotation(tangent, axis, radial, "XYZ"))
        prism = letters.extrude(radial * (radius * 0.6 + height + 1))
        inner, outer = (radius, radius + height) if depth > 0 else (radius - height, radius)
        reach = abs(v_max - v_min) + abs(along) + max(abs(box.YMin), abs(box.YMax))
        start = middle - axis * reach
        length = 2 * reach
        ring = Part.makeCylinder(outer, length, start, axis).cut(Part.makeCylinder(inner, length, start, axis))
        tool = prism.common(ring)
    else:
        from freecad_ai_bridge import freeform_text

        return freeform_text.emboss(target, letters, depth, along, around)
    base = owner.Shape
    result = (base.fuse(tool) if depth > 0 else base.cut(tool)).removeSplitter()
    if abs(result.Volume - base.Volume) <= 1e-6:
        _invalid("The text does not touch the part; check offset and size")
    if len(result.Solids) != len(base.Solids):
        _invalid("Parts of the text would float free; check that it lies completely on the face")
    return owner, result
