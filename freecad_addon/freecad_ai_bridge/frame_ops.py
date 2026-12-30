"""Frames from a skeleton of straight edges: one profile member per edge, mitred corners and a cut list."""

import math

import FreeCAD
import Part

from freecad_ai_bridge.contracts import BridgeError

SECTIONS = ("rect_tube", "round_tube", "angle", "flat")
MAX_MEMBERS = 100
MIN_CORNER_DEG = 20.0


def _invalid(message):
    raise BridgeError("invalid_arguments", message)


def _section(spec):
    """(outer wire points or radius, wall, width, height) as a face in local XY, centred on the member axis."""
    if not isinstance(spec, dict) or spec.get("section") not in SECTIONS:
        _invalid(f"frame.section must be one of {', '.join(SECTIONS)}")
    kind = spec["section"]

    def number(key):
        if not isinstance(spec.get(key), (int, float)) or not 0 < spec[key] <= 2000:
            _invalid(f"frame.{key} must be a positive number in mm")
        return float(spec[key])

    width = number("width")
    height = number("height") if kind != "round_tube" and spec.get("height") is not None else width
    wall = None if kind == "flat" else number("thickness")
    if wall is not None and 2 * wall >= min(width, height):
        _invalid("frame.thickness must be less than half of the section")

    def polygon(points):
        vectors = [FreeCAD.Vector(x, y, 0) for x, y in points]
        return Part.Face(Part.makePolygon(vectors + vectors[:1]))

    def rectangle(w, h):
        return polygon([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)])

    if kind == "flat":
        return rectangle(width, height), width, height
    if kind == "rect_tube":
        return rectangle(width, height).cut(rectangle(width - 2 * wall, height - 2 * wall)).Faces[0], width, height
    if kind == "round_tube":

        def circle(radius):
            return Part.Face(Part.Wire(Part.makeCircle(radius)))

        return circle(width / 2).cut(circle(width / 2 - wall)).Faces[0], width, width
    left, bottom = -width / 2, -height / 2
    return polygon([(left, bottom), (width / 2, bottom), (width / 2, bottom + wall), (left + wall, bottom + wall),
                    (left + wall, height / 2), (left, height / 2)]), width, height


def _half_space(point, normal, size):
    """A large box on the side of the plane through point that normal points to."""
    box = Part.makeBox(2 * size, 2 * size, size, FreeCAD.Vector(-size, -size, 0))
    box.Placement = FreeCAD.Placement(point, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), normal))
    return box


def create_frame(path_name: str, frame: dict, name: str = "Frame", doc_name: str = None) -> dict:
    from freecad_ai_bridge.part_ops import _get_doc, _get_object, _require_shape, _shape_result

    doc = _get_doc(doc_name)
    source = _get_object(path_name, doc.Name)
    edges = _require_shape(source).Edges
    if not 1 <= len(edges) <= MAX_MEMBERS:
        _invalid(f"The skeleton needs 1..{MAX_MEMBERS} edges")
    if any(type(edge.Curve).__name__ not in ("Line", "LineSegment") for edge in edges):
        _invalid("Frame members follow straight edges only")
    face, width, height = _section(frame)
    reach = 2 * max(width, height)
    ends = [(edge.Vertexes[0].Point, edge.Vertexes[-1].Point) for edge in edges]
    nodes = []  # [point, [(member, end)]]
    for member, pair in enumerate(ends):
        for end, point in enumerate(pair):
            node = next((node for node in nodes if node[0].distanceToPoint(point) < 1e-6), None)
            if node is None:
                nodes.append(node := [point, []])
            node[1].append((member, end))

    extension = [[0.0, 0.0] for _ in edges]
    cuts = [[None, None] for _ in edges]  # miter plane normal pointing into the member
    angles = [[0.0, 0.0] for _ in edges]
    for point, joined in nodes:
        away = [(ends[member][1 - end] - point).normalize() for member, end in joined]
        if len(joined) == 2:
            between = math.degrees(away[0].getAngle(away[1]))
            if between > 179.9:
                continue
            if between < MIN_CORNER_DEG:
                _invalid(f"A corner of {between:.1f} degrees is too sharp to mitre (minimum {MIN_CORNER_DEG:g})")
            for index, (member, end) in enumerate(joined):
                normal = away[index] - away[1 - index]
                cuts[member][end] = (point, normal.normalize())
                extension[member][end] = reach / math.tan(math.radians(between) / 2)
                angles[member][end] = 90.0 - between / 2
        elif len(joined) > 2:  # the first member runs through the node, the others are trimmed against it
            member, end = joined[0]
            extension[member][end] = min(width, height) / 2

    solids, members = [], []
    for index, (start, end) in enumerate(ends):
        axis = end - start
        length = axis.Length
        axis.normalize()
        up = FreeCAD.Vector(0, 0, 1) if abs(axis.z) < 0.99 else FreeCAD.Vector(0, 1, 0)
        up = up - axis * up.dot(axis)
        up.normalize()
        section = face.copy()
        section.Placement = FreeCAD.Placement(start - axis * extension[index][0],
                                              FreeCAD.Rotation(up.cross(axis), up, axis, "ZXY"))
        solid = section.extrude(axis * (length + extension[index][0] + extension[index][1]))
        size = 4 * (length + reach + max(extension[index]))
        for cut in cuts[index]:
            if cut:
                solid = solid.common(_half_space(cut[0], cut[1], size))
        for other in solids:
            if solid.distToShape(other)[0] < 1e-7 and solid.common(other).Volume > 1e-6:
                solid = solid.cut(other)
        if len(solid.Solids) != 1:
            _invalid(f"Member {index + 1} falls apart at its joints; check the skeleton and the section size")
        solid = solid.Solids[0]
        solids.append(solid)
        upright = solid.copy()  # turned so that the member axis is Z
        upright.transformShape(FreeCAD.Placement(FreeCAD.Vector(), FreeCAD.Rotation(axis, FreeCAD.Vector(0, 0, 1))).toMatrix())
        extent = upright.optimalBoundingBox(False, False).ZLength
        members.append({"member": index + 1, "length_mm": round(extent, 2),
                        "cut_start_deg": round(angles[index][0], 3), "cut_end_deg": round(angles[index][1], 3)})

    feature = doc.addObject("Part::Feature", name)
    feature.Shape = Part.makeCompound(solids)
    source.Visibility = False
    doc.recompute()
    from freecad_ai_bridge import recipes

    recipes.record(feature, "frame", {"path_name": source.Name, "frame": frame})
    cut_list = {}
    for item in members:
        key = (item["length_mm"],) + tuple(sorted((item["cut_start_deg"], item["cut_end_deg"])))
        cut_list[key] = cut_list.get(key, 0) + 1
    result = _shape_result(feature)
    result.update(members=members, stock_length_mm=round(sum(item["length_mm"] for item in members), 3),
                  cut_list=[{"quantity": quantity, "length_mm": key[0], "cuts_deg": list(key[1:])}
                            for key, quantity in sorted(cut_list.items(), reverse=True)],
                  warnings=["The frame is a fixed copy; after changing the skeleton run part_regenerate."])
    return result
