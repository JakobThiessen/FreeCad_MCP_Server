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
# size: head diameter, head height, hexagon socket width, socket depth
_BUTTON = {"M3": (5.7, 1.65, 2, 1.04), "M4": (7.6, 2.2, 2.5, 1.3), "M5": (9.5, 2.75, 3, 1.56), "M6": (10.5, 3.3, 4, 2.08),
           "M8": (14, 4.4, 5, 2.6), "M10": (17.5, 5.5, 6, 3.12), "M12": (21, 6.6, 8, 4.16)}
# size: hexagon socket width, socket depth (flat point; short screws have a shallower socket in the standard)
_SET_SCREW = {"M3": (1.5, 2), "M4": (2, 2.5), "M5": (2.5, 3), "M6": (3, 3.5), "M8": (4, 5), "M10": (5, 6), "M12": (6, 8),
              "M16": (8, 10), "M20": (10, 12)}
_THIN_NUT_HEIGHT = {"M3": 1.8, "M4": 2.2, "M5": 2.7, "M6": 3.2, "M8": 4, "M10": 5, "M12": 6, "M16": 8, "M20": 10}
# size: inner diameter, outer diameter, thickness
_LARGE_WASHER = {"M3": (3.2, 9, 0.8), "M4": (4.3, 12, 1), "M5": (5.3, 15, 1), "M6": (6.4, 18, 1.6), "M8": (8.4, 24, 2),
                 "M10": (10.5, 30, 2.5), "M12": (13, 37, 3), "M16": (17, 50, 3), "M20": (21, 60, 4)}
# deep groove ball bearings: bore, outer diameter, width
_BEARING = {"623": (3, 10, 4), "624": (4, 13, 5), "625": (5, 16, 5), "626": (6, 19, 6), "608": (8, 22, 7),
            "6000": (10, 26, 8), "6001": (12, 28, 8), "6002": (15, 32, 9), "6003": (17, 35, 10), "6004": (20, 42, 12),
            "6005": (25, 47, 12), "6006": (30, 55, 13), "6007": (35, 62, 14),
            "6008": (40, 68, 15), "6009": (45, 75, 16), "6010": (50, 80, 16), "6200": (10, 30, 9), "6201": (12, 32, 10), "6202": (15, 35, 11),
            "6203": (17, 40, 12), "6204": (20, 47, 14), "6205": (25, 52, 15), "6206": (30, 62, 16),
            "6207": (35, 72, 17), "6208": (40, 80, 18), "6209": (45, 85, 19), "6210": (50, 90, 20),
            "6300": (10, 35, 11), "6301": (12, 37, 12), "6302": (15, 42, 13), "6303": (17, 47, 14), "6304": (20, 52, 15),
            "6305": (25, 62, 17), "6306": (30, 72, 19), "6307": (35, 80, 21),
            "6308": (40, 90, 23), "6309": (45, 100, 25), "6310": (50, 110, 27), "6800": (10, 19, 5), "6801": (12, 21, 5), "6802": (15, 24, 5),
            "6900": (10, 22, 6), "6901": (12, 24, 6), "6902": (15, 28, 7)}
# parallel keys form A: width x height
_KEY = {f"{width}x{height}": (width, height) for width, height in
        ((2, 2), (3, 3), (4, 4), (5, 5), (6, 6), (8, 7), (10, 8), (12, 8), (14, 9), (16, 10), (18, 11), (20, 12))}
_PIN = {f"{diameter:g}": diameter for diameter in (1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 16, 20)}

# kind: (standard, table, needs a length)
KINDS = {"socket_head_screw": ("ISO 4762", _SOCKET_HEAD, True), "hex_head_screw": ("ISO 4017", _HEX_HEAD, True),
         "countersunk_screw": ("DIN 7991", _COUNTERSUNK, True), "hex_nut": ("ISO 4032", _NUT_HEIGHT, False),
         "washer": ("ISO 7089", _WASHER, False), "ball_bearing": ("DIN 625", _BEARING, False),
         "parallel_key": ("DIN 6885 A", _KEY, True), "parallel_pin": ("ISO 2338", _PIN, True),
         "button_head_screw": ("ISO 7380-1", _BUTTON, True), "set_screw": ("ISO 4026", _SET_SCREW, True),
         "thin_hex_nut": ("ISO 4035", _THIN_NUT_HEIGHT, False), "large_washer": ("ISO 7093-1", _LARGE_WASHER, False)}
_SCREWS = ("socket_head_screw", "hex_head_screw", "countersunk_screw", "button_head_screw", "set_screw")
# size: largest clearance hole (ISO 273 coarse), tapping drill
_HOLES = {"M3": (3.6, 2.5), "M4": (4.8, 3.3), "M5": (5.8, 4.2), "M6": (7, 5.0), "M8": (10, 6.8), "M10": (12, 8.5),
          "M12": (14.5, 10.2), "M16": (18.5, 14.0), "M20": (24, 17.5)}
_LENGTHS = (3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 130, 140, 150,
            160, 180, 200)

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
    """The part around the Z axis. Screws: bearing face of the head (countersunk, set screw: its top) in z=0, shank towards -Z."""
    if kind == "set_screw":
        socket, depth = dimensions
        if length <= depth + 0.5:
            raise BridgeError("invalid_arguments", f"A set screw {size} is longer than its socket ({depth} mm)")
        body = Part.makeCylinder(float(size[1:]) / 2, length, FreeCAD.Vector(0, 0, -length))
        return body.cut(_hexagon(socket, depth, -depth))
    if kind in ("socket_head_screw", "hex_head_screw", "countersunk_screw", "button_head_screw"):
        diameter = float(size[1:])
        shank = Part.makeCylinder(diameter / 2, length, FreeCAD.Vector(0, 0, -length))
        if kind == "socket_head_screw":
            head_diameter, head, socket, depth = dimensions
            solid = shank.fuse(Part.makeCylinder(head_diameter / 2, head))
            return solid.cut(_hexagon(socket, depth, head - depth))
        if kind == "button_head_screw":
            head_diameter, head, socket, depth = dimensions
            radius, top, low = head_diameter / 2, head_diameter * 0.32, head * 0.3
            points = [FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(radius, 0, 0), FreeCAD.Vector(radius, 0, low),
                      FreeCAD.Vector(top, 0, head), FreeCAD.Vector(0, 0, head)]
            middle = FreeCAD.Vector(top + (radius - top) * 0.75, 0, low + (head - low) * 0.75)
            edges = [Part.makeLine(points[0], points[1]), Part.makeLine(points[1], points[2]),
                     Part.Arc(points[2], middle, points[3]).toShape(), Part.makeLine(points[3], points[4]),
                     Part.makeLine(points[4], points[0])]
            dome = Part.Face(Part.Wire(edges)).revolve(FreeCAD.Vector(0, 0, 0), _Z, 360)
            return shank.fuse(dome).cut(_hexagon(socket, depth, head - depth))
        if kind == "hex_head_screw":
            flats, head = dimensions
            chamfer = Part.makeCone(flats / 2 + head / math.tan(math.radians(60)), flats / 2, head)
            return shank.fuse(_hexagon(flats, head, 0).common(chamfer))
        head_diameter, head, socket, depth = dimensions
        if length <= head:
            raise BridgeError("invalid_arguments", f"A countersunk {size} is at least longer than its head ({head} mm)")
        cone = Part.makeCone(diameter / 2, head_diameter / 2, head, FreeCAD.Vector(0, 0, -head))
        return shank.fuse(cone).cut(_hexagon(socket, depth, -depth))
    if kind in ("hex_nut", "thin_hex_nut"):
        flats = _HEX_HEAD[size][0]
        return _hexagon(flats, dimensions, 0).cut(Part.makeCylinder(float(size[1:]) / 2, dimensions))
    if kind in ("washer", "large_washer"):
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


def _seat(doc, selection):
    """A circular hole edge: (centre, outward normal of the face around it, hole diameter)."""
    from freecad_ai_bridge import geometry_ops

    owner_doc, owner, edge, kind = geometry_ops._resolve(selection)
    if owner_doc is not doc or kind != "edge" or type(edge.Curve).__name__ != "Circle":
        raise BridgeError("invalid_arguments", "seat must be a circular edge of a hole in this document")
    shape = geometry_ops._shape(doc.Name, owner.Name)[2]
    around = [face for face in shape.Faces if type(face.Surface).__name__ == "Plane"
              and any(type(other.Curve).__name__ == "Circle" and abs(other.Curve.Radius - edge.Curve.Radius) < 1e-6
                      and (other.Curve.Center - edge.Curve.Center).Length < 1e-6 for other in face.Edges)]
    if len(around) != 1:
        raise BridgeError("invalid_geometry", "The seat edge needs exactly one flat face around the hole")
    u_min, u_max, v_min, v_max = around[0].ParameterRange
    return edge.Curve.Center, around[0].normalAt((u_min + u_max) / 2, (v_min + v_max) / 2), 2 * edge.Curve.Radius


def _seat_size(kind, table, diameter):
    matches = []
    for size in table:
        if size in _HOLES:
            nominal, (clearance, core) = float(size[1:]), _HOLES[size]
            if abs(diameter - nominal) < 0.05 or abs(diameter - core) <= 0.15 or nominal * 1.03 <= diameter <= clearance + 0.05:
                matches.append(size)
            elif kind == "countersunk_screw" and abs(diameter - table[size][0]) <= 0.6:
                matches.append(size)
        elif kind == "parallel_pin" and abs(diameter - table[size]) <= 0.05:
            matches.append(size)
    if len(matches) != 1:
        raise BridgeError("invalid_arguments", f"A {diameter:g} mm hole does not determine the size of a {kind}; give size")
    return matches[0]


def _coaxial_holes(doc, center, inward, nominal):
    """Depth intervals (from the seat, along the screw) of the bores on this axis, split into clearance and thread."""
    clearance, thread = [], []
    for obj in doc.Objects:
        if obj.getParentGeoFeatureGroup() is not None and obj.getParentGeoFeatureGroup().TypeId == "PartDesign::Body":
            continue
        if not getattr(obj, "Visibility", True) or "Designation" in obj.PropertiesList:
            continue
        shape = Part.getShape(obj)
        if shape.isNull() or not shape.Solids:
            continue
        for face in shape.Faces:
            surface = face.Surface
            if type(surface).__name__ != "Cylinder" or surface.Axis.cross(inward).Length > 1e-6 \
                    or (surface.Center - center).cross(inward).Length > 0.05:
                continue
            u_min, u_max, v_min, v_max = face.ParameterRange
            point = face.valueAt(u_min, v_min)
            radial = point - surface.Center
            radial -= surface.Axis * radial.dot(surface.Axis)
            if face.normalAt(u_min, v_min).dot(radial) > 0:     # an outer surface, not a bore
                continue
            depths = sorted((face.valueAt(u_min, v) - center).dot(inward) for v in (v_min, v_max))
            if depths[1] > 1e-6:
                (clearance if surface.Radius * 2 > nominal * 1.02 else thread).append(depths)
    return sorted(clearance), sorted(thread)


def _reach(intervals, start, first_gap):
    end, gap = start, first_gap
    for low, high in intervals:
        if low <= end + gap and high > end:
            end, gap = high, 0.2
    return end


def _seat_length(doc, center, inward, size, offset):
    """The next standard length for the parts under the seat: into a thread one diameter deep, else through a nut."""
    nominal = float(size[1:])
    clearance, thread = _coaxial_holes(doc, center, inward, nominal)
    grip = _reach(clearance, 0.0, nominal)
    end = _reach(thread, grip, 0.2 if grip > 0 else nominal)
    if grip <= 0 and end <= 0:
        raise BridgeError("invalid_geometry", "No hole on this axis below the seat; give length")
    if end > grip:
        wanted, limit = offset + grip + nominal, offset + end
        fitting = [value for value in _LENGTHS if offset + grip < value <= limit + 1e-6]
        if not fitting:
            raise BridgeError("invalid_geometry", f"No standard length fits: {offset + grip:g} mm to clamp, thread ends at {limit:g} mm")
        length = next((value for value in fitting if value >= wanted - 1e-6), fitting[-1])
        basis = f"clamps {offset + grip:g} mm, {length - offset - grip:g} mm in the thread"
    else:
        wanted = offset + grip + _NUT_HEIGHT[size] + 2 * _PITCH[size]
        length = next((value for value in _LENGTHS if value >= wanted - 1e-6), None)
        if length is None:
            raise BridgeError("invalid_geometry", f"The stack of {grip:g} mm is longer than the standard lengths")
        basis = f"through {offset + grip:g} mm, plus a nut ISO 4032 ({_NUT_HEIGHT[size]:g} mm) and two threads"
    return float(length), basis


def create_standard_part(kind: str, size: str = None, length: float = None, position: list = None, direction: list = None,
                         name: str = None, doc_name: str = None, seat: dict = None, seat_offset: float = 0.0) -> dict:
    from freecad_ai_bridge.part_ops import _get_doc, _shape_result

    if kind not in KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {', '.join(KINDS)}")
    standard, table, with_length = KINDS[kind]
    doc, notes = _get_doc(doc_name), []
    if seat is not None:
        if position is not None or direction is not None:
            raise BridgeError("invalid_arguments", "Give either seat or position/direction")
        if kind in ("ball_bearing", "parallel_key"):
            raise BridgeError("invalid_arguments", f"seat is for screws, nuts, washers and pins, not for a {kind}")
        center, normal, hole = _seat(doc, seat)
        if size is None:
            size = _seat_size(kind, table, hole)
            notes.append(f"Size {size} from the {hole:g} mm hole.")
        position = list(center + normal * seat_offset)
        direction = list(normal)
        if length is None and kind in _SCREWS:
            if kind == "set_screw":
                raise BridgeError("invalid_arguments", "Give the length of a set screw")
            length, basis = _seat_length(doc, center, normal * -1, str(size).upper(), seat_offset)
            notes.append(f"Length {length:g} mm: {basis}.")
    elif seat_offset:
        raise BridgeError("invalid_arguments", "seat_offset only applies with seat")
    if size is None:
        raise BridgeError("invalid_arguments", "Give size, or a seat that determines it")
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
    result.update(designation=designation, standard=standard, size=size, length=length if with_length else None)
    if size in _PITCH and kind.endswith(("screw", "nut")):
        result["warnings"] = [f"The thread (pitch {_PITCH[size]:g} mm) is not modelled."]
    elif kind == "ball_bearing":
        result["warnings"] = ["Simplified bearing: rings and a solid middle, no balls."]
    if notes:
        result["warnings"] = notes + result.get("warnings", [])
    same = next((item.Name for item in doc.Objects
                 if item is not obj and getattr(item, "Designation", None) == designation), None)
    if same:
        result["warnings"] = result.get("warnings", []) + [
            f"'{same}' is already {designation}. A second object gets its own label and parts list row; for repeats add "
            f"'{same}' to the assembly again instead."]
    return result
