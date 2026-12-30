"""Fillet welds as bodies, with a seam list.

A seam runs where two faces meet (e.g. the side of a rib and the top of the plate it stands on). Its cross section is the
ideal flat fillet of throat a; penetration, end craters and weld preparation are not modelled, and nothing is checked
against strength.
"""

import math

import Part

from freecad_ai_bridge.contracts import BridgeError

MAX_SEAMS = 64
DENSITY_STEEL = 7850.0  # kg/m^3


def _face(doc, selection):
    from freecad_ai_bridge.geometry_ops import _resolve

    source, obj, face, kind = _resolve(selection)
    if source.Name != doc.Name or kind != "face" or not obj.Shape.Solids:
        raise BridgeError("invalid_reference", "A seam takes two faces of solids in this document", [{"document": doc.Name}])
    return obj, face


def _outward(face, point):
    u, v = face.Surface.parameter(point)
    normal = face.normalAt(u, v)
    normal.normalize()
    return normal


def _seam_edges(first, second):
    """The line where the two faces touch."""
    edges = [edge for edge in first.section(second).Edges if edge.Length > 1e-6]
    if not edges:
        raise BridgeError("precondition_failed", "The two faces do not meet in a line; a seam needs parts that touch")
    groups = Part.sortEdges(edges)
    return [Part.Wire(group) for group in groups]


def _bead(path, first, second, throat):
    """Solid of a fillet weld along path: a triangle with its legs on both faces, swept along the line."""
    edge = path.OrderedEdges[0]
    start = edge.valueAt(edge.FirstParameter)
    tangent = edge.tangentAt(edge.FirstParameter)
    tangent.normalize()
    normal_a, normal_b = _outward(first, start), _outward(second, start)
    along_second = normal_a - normal_b * normal_a.dot(normal_b)   # on the second face, away from the first part
    along_first = normal_b - normal_a * normal_a.dot(normal_b)
    if along_second.Length < 0.1 or along_first.Length < 0.1:
        raise BridgeError("precondition_failed", "The faces are (nearly) parallel there; a fillet weld needs a corner")
    for vector in (along_second, along_first):
        vector.normalize()
    half = along_first.getAngle(along_second) / 2
    leg = throat / math.cos(half)
    points = [start, start + along_second * leg, start + along_first * leg, start]
    profile = Part.makePolygon(points)
    try:
        solid = path.makePipeShell([profile], True, True)
    except Part.OCCError as error:
        raise BridgeError("operation_failed", f"No weld body fits along this line ({error})") from error
    if solid.Volume < 0:
        solid.reverse()
    if not solid.isValid() or len(solid.Solids) != 1 or solid.Volume <= 0:
        raise BridgeError("operation_failed", "No valid weld body fits along this line")
    return solid.Solids[0], leg


def create_welds(doc_name: str, seams: list, name: str = "Weld", sheet_name: str = None) -> dict:
    from freecad_ai_bridge import recipes
    from freecad_ai_bridge.part_ops import _get_doc

    doc = _get_doc(doc_name)
    if not isinstance(seams, list) or not 1 <= len(seams) <= MAX_SEAMS:
        raise BridgeError("invalid_arguments", f"seams needs 1..{MAX_SEAMS} entries")
    planned = []   # resolve every selection before the document changes
    for seam in seams:
        if not isinstance(seam, dict) or set(seam) != {"face1", "face2", "a_mm"}:
            raise BridgeError("invalid_arguments", "every seam takes face1, face2 and a_mm")
        throat = seam["a_mm"]
        if isinstance(throat, bool) or not isinstance(throat, (int, float)) or not 0.5 <= throat <= 100:
            raise BridgeError("invalid_arguments", "a_mm (throat thickness) must be 0.5..100 mm")
        first_obj, first = _face(doc, seam["face1"])
        second_obj, second = _face(doc, seam["face2"])
        for path in _seam_edges(first, second):
            solid, leg = _bead(path, first, second, float(throat))
            marks = [recipes.face_mark(obj, obj.Shape.Faces[int(seam[key]["subelement"][4:]) - 1])
                     for obj, key in ((first_obj, "face1"), (second_obj, "face2"))]
            planned.append((solid, (marks, list(path.CenterOfMass)), {"parts": [first_obj.Name, second_obj.Name], "a_mm": float(throat),
                                    "leg_mm": round(leg, 3), "length_mm": round(path.Length, 2),
                                    "volume_mm3": round(solid.Volume, 1)}))
    listed = []
    for number, (solid, (marks, center), entry) in enumerate(planned, 1):
        obj = doc.addObject("Part::Feature", "Weld")
        obj.Shape = solid
        recipes.record(obj, "weld", {"a_mm": entry["a_mm"]}, extra={"faces": marks, "center": center})
        obj.Label = f"{name} {number} a{entry['a_mm']:g}"
        if obj.ViewObject:
            obj.ViewObject.ShapeColor = (0.85, 0.45, 0.1)
        listed.append({"seam": number, "object": obj.Name, **entry,
                       "mass_steel_g": round(entry["volume_mm3"] * DENSITY_STEEL * 1e-6, 2)})
    total = {"length_mm": round(sum(item["length_mm"] for item in listed), 2),
             "mass_steel_g": round(sum(item["mass_steel_g"] for item in listed), 2)}
    result = {"reference": {"document": doc.Name}, "seams": listed, "total": total}
    if sheet_name is not None:
        sheet = doc.addObject("Spreadsheet::Sheet", "WeldList")
        sheet.Label = sheet_name
        rows = [["Seam", "Body", "Part 1", "Part 2", "a [mm]", "Length [mm]", "Mass steel [g]"]]
        rows += [[item["seam"], item["object"], *item["parts"], item["a_mm"], item["length_mm"], item["mass_steel_g"]]
                 for item in listed]
        rows.append(["Total", "", "", "", "", total["length_mm"], total["mass_steel_g"]])
        for row, values in enumerate(rows, 1):
            for column, value in zip("ABCDEFG", values):
                sheet.set(f"{column}{row}", str(value))
        result["sheet"] = sheet.Name
    doc.recompute()
    return result
