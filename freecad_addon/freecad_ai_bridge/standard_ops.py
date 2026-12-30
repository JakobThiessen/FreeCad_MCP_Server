"""Standard parts built from the dimension tables below; no part files of third parties are shipped or downloaded.

The values are the published nominal dimensions (mm) of the named standards, typed in for modelling. Threads are not
modelled (shank and bore have the nominal diameter) and bearings are simplified. They were compared with public
supplier tables, not with the standards themselves (DIN 7991 is withdrawn, ISO 10642 replaces it). Check the standard
before making or buying parts from them.
"""

import math

import FreeCAD
import Part

from freecad_ai_bridge.contracts import BridgeError

_PITCH = {"M3": 0.5, "M4": 0.7, "M5": 0.8, "M6": 1.0, "M8": 1.25, "M10": 1.5, "M12": 1.75, "M16": 2.0, "M20": 2.5}
# size: head diameter, head height, hexagon socket width, socket depth
_SOCKET_HEAD = {"M3": (5.5, 3, 2.5, 1.3), "M4": (7, 4, 3, 2), "M5": (8.5, 5, 4, 2.5), "M6": (10, 6, 5, 3),
                "M8": (13, 8, 6, 4), "M10": (16, 10, 8, 5), "M12": (18, 12, 10, 6), "M16": (24, 16, 14, 8),
                "M20": (30, 20, 17, 10)}
# size: width across flats, head height
_HEX_HEAD = {"M3": (5.5, 2), "M4": (7, 2.8), "M5": (8, 3.5), "M6": (10, 4), "M8": (13, 5.3), "M10": (16, 6.4),
             "M12": (18, 7.5), "M16": (24, 10), "M20": (30, 12.5)}
# size: head diameter, head height (90 degree), socket width, socket depth
_COUNTERSUNK = {"M3": (6, 1.7, 2, 1.2), "M4": (8, 2.3, 2.5, 1.8), "M5": (10, 2.8, 3, 2.3), "M6": (12, 3.3, 4, 2.5),
                "M8": (16, 4.4, 5, 3.5), "M10": (20, 5.5, 6, 4.4), "M12": (24, 6.5, 8, 4.6)}
_NUT_HEIGHT = {"M3": 2.4, "M4": 3.2, "M5": 4.7, "M6": 5.2, "M8": 6.8, "M10": 8.4, "M12": 10.8, "M16": 14.8, "M20": 18}
# size: inner diameter, outer diameter, thickness
_WASHER = {"M3": (3.2, 7, 0.5), "M4": (4.3, 9, 0.8), "M5": (5.3, 10, 1), "M6": (6.4, 12, 1.6), "M8": (8.4, 16, 1.6),
           "M10": (10.5, 20, 2), "M12": (13, 24, 2.5), "M16": (17, 30, 3), "M20": (21, 37, 3)}
# deep groove ball bearings: bore, outer diameter, width
_BEARING = {"623": (3, 10, 4), "624": (4, 13, 5), "625": (5, 16, 5), "626": (6, 19, 6), "608": (8, 22, 7),
            "6000": (10, 26, 8), "6001": (12, 28, 8), "6002": (15, 32, 9), "6003": (17, 35, 10), "6004": (20, 42, 12),
            "6005": (25, 47, 12), "6006": (30, 55, 13), "6200": (10, 30, 9), "6201": (12, 32, 10), "6202": (15, 35, 11),
            "6203": (17, 40, 12), "6204": (20, 47, 14), "6205": (25, 52, 15), "6206": (30, 62, 16)}
# parallel keys form A: width x height
_KEY = {f"{width}x{height}": (width, height) for width, height in
        ((2, 2), (3, 3), (4, 4), (5, 5), (6, 6), (8, 7), (10, 8), (12, 8), (14, 9), (16, 10), (18, 11), (20, 12))}
_PIN = {f"{diameter:g}": diameter for diameter in (1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 16, 20)}

# kind: (standard, table, needs a length)
KINDS = {"socket_head_screw": ("ISO 4762", _SOCKET_HEAD, True), "hex_head_screw": ("ISO 4017", _HEX_HEAD, True),
         "countersunk_screw": ("DIN 7991", _COUNTERSUNK, True), "hex_nut": ("ISO 4032", _NUT_HEIGHT, False),
         "washer": ("ISO 7089", _WASHER, False), "ball_bearing": ("DIN 625", _BEARING, False),
         "parallel_key": ("DIN 6885 A", _KEY, True), "parallel_pin": ("ISO 2338", _PIN, True)}

_Z = FreeCAD.Vector(0, 0, 1)


def _hexagon(flats, height, z):
    radius = flats / math.sqrt(3)
    points = [FreeCAD.Vector(radius * math.cos(math.radians(60 * i)), radius * math.sin(math.radians(60 * i)), z)
              for i in range(6)]
    return Part.Face(Part.makePolygon(points + points[:1])).extrude(_Z * height)


def _ring(inner, outer, height, z=0.0):
    base = FreeCAD.Vector(0, 0, z)
    return Part.makeCylinder(outer / 2, height, base).cut(Part.makeCylinder(inner / 2, height, base))


def _shape(kind, size, dimensions, length):
    """The part around the Z axis. Screws: bearing face of the head (countersunk: its top) in z=0, shank towards -Z."""
    if kind in ("socket_head_screw", "hex_head_screw", "countersunk_screw"):
        diameter = float(size[1:])
        shank = Part.makeCylinder(diameter / 2, length, FreeCAD.Vector(0, 0, -length))
        if kind == "socket_head_screw":
            head_diameter, head, socket, depth = dimensions
            solid = shank.fuse(Part.makeCylinder(head_diameter / 2, head))
            return solid.cut(_hexagon(socket, depth, head - depth))
        if kind == "hex_head_screw":
            flats, head = dimensions
            chamfer = Part.makeCone(flats / 2 + head / math.tan(math.radians(60)), flats / 2, head)
            return shank.fuse(_hexagon(flats, head, 0).common(chamfer))
        head_diameter, head, socket, depth = dimensions
        if length <= head:
            raise BridgeError("invalid_arguments", f"A countersunk {size} is at least longer than its head ({head} mm)")
        cone = Part.makeCone(diameter / 2, head_diameter / 2, head, FreeCAD.Vector(0, 0, -head))
        return shank.fuse(cone).cut(_hexagon(socket, depth, -depth))
    if kind == "hex_nut":
        flats = _HEX_HEAD[size][0]
        return _hexagon(flats, dimensions, 0).cut(Part.makeCylinder(float(size[1:]) / 2, dimensions))
    if kind == "washer":
        inner, outer, thickness = dimensions
        return _ring(inner, outer, thickness)
    if kind == "ball_bearing":
        bore, outer, width = dimensions
        wall = (outer - bore) / 2 * 0.3
        rings = _ring(bore, bore + 2 * wall, width).fuse(_ring(outer - 2 * wall, outer, width))
        return rings.fuse(_ring(bore + 2 * wall, outer - 2 * wall, width * 0.5, width * 0.25))
    if kind == "parallel_key":
        width, height = dimensions
        if length <= width:
            raise BridgeError("invalid_arguments", f"A parallel key {size} is longer than it is wide ({width} mm)")
        half = (length - width) / 2
        box = Part.makeBox(2 * half, width, height, FreeCAD.Vector(-half, -width / 2, 0))
        ends = [Part.makeCylinder(width / 2, height, FreeCAD.Vector(x, 0, 0)) for x in (-half, half)]
        return box.fuse(ends)
    return Part.makeCylinder(dimensions / 2, length)


def create_standard_part(kind: str, size: str, length: float = None, position: list = None, direction: list = None,
                         name: str = None, doc_name: str = None) -> dict:
    from freecad_ai_bridge.part_ops import _get_doc, _shape_result

    if kind not in KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {', '.join(KINDS)}")
    standard, table, with_length = KINDS[kind]
    size = str(size).upper().replace("X", "x").replace(",", ".")
    if size not in table:
        raise BridgeError("invalid_arguments", f"{kind} ({standard}) has the sizes {', '.join(table)}")
    if with_length != (length is not None):
        raise BridgeError("invalid_arguments", f"{kind} {'needs' if with_length else 'takes no'} length")
    if with_length and not (isinstance(length, (int, float)) and 1 <= length <= 1000):
        raise BridgeError("invalid_arguments", "length must be 1..1000 mm")
    axis = FreeCAD.Vector(*(direction or [0, 0, 1]))
    if axis.Length < 1e-9:
        raise BridgeError("invalid_arguments", "direction must not be zero")
    shape = _shape(kind, size, table[size], float(length) if with_length else None).removeSplitter()
    if len(shape.Solids) != 1 or not shape.isValid():
        raise BridgeError("operation_failed", f"Could not build {kind} {size}")
    doc = _get_doc(doc_name)
    text = f"M{size[1:]}" if size.startswith("M") else size
    designation = f"{standard} {text}" + (f"x{length:g}" if with_length else "")
    obj = doc.addObject("Part::Feature", "StandardPart")
    obj.Shape = shape.Solids[0]
    obj.Label = name or designation
    obj.addProperty("App::PropertyString", "Designation", "Standard part")
    obj.Designation = designation
    obj.Placement = FreeCAD.Placement(FreeCAD.Vector(*(position or [0, 0, 0])), FreeCAD.Rotation(_Z, axis))
    from freecad_ai_bridge import recipes

    recipes.record(obj, "standard", {"kind": kind, "size": size, "length": length, "position": position,
                                     "direction": direction})
    doc.recompute()
    result = _shape_result(obj)
    result.update(designation=designation, standard=standard, size=size)
    if size in _PITCH and kind.endswith(("screw", "nut")):
        result["warnings"] = [f"The thread (pitch {_PITCH[size]:g} mm) is not modelled."]
    elif kind == "ball_bearing":
        result["warnings"] = ["Simplified bearing: rings and a solid middle, no balls."]
    return result
