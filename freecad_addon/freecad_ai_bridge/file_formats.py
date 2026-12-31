"""Point clouds (XYZ, PLY, PCD) and Gerber board outlines: small text formats read and written here."""

import math
import re
import shutil
import tempfile
from pathlib import Path

import FreeCAD
import Part

from freecad_ai_bridge.contracts import BridgeError

POINT_LIMIT = 2_000_000
COMPARE_LIMIT = 2000
_Z = FreeCAD.Vector(0, 0, 1)


# ---------------------------------------------------------------- point clouds

def read_points(document, path, format):
    """A Points::Feature from an XYZ/ASC, PLY or PCD file (read by FreeCAD's Points module), coordinates taken as mm."""
    import Points

    before = {obj.Name for obj in document.Objects}
    try:
        # Points.Points().read() only knows ASC; the module's insert() also reads PLY and PCD
        with tempfile.TemporaryDirectory(prefix="freecad-points-") as directory:
            staged = Path(directory) / ("cloud.asc" if format == "xyz" else f"cloud.{format}")
            shutil.copyfile(path, staged)
            Points.insert(str(staged), document.Name)
    except Exception as error:
        raise BridgeError("invalid_geometry", f"Cannot read the point cloud: {error}") from error
    added = [obj for obj in document.Objects if obj.Name not in before]
    count = added[0].Points.CountPoints if added else 0
    if not 1 <= count <= POINT_LIMIT:
        raise BridgeError("exchange_limit" if count else "empty_import", f"A point cloud needs 1..{POINT_LIMIT} points")
    added[0].Label = path.stem
    return added[0]


def has_faces(path):
    """Whether a PLY file declares faces (then it is a mesh, not a point cloud)."""
    with open(path, "rb") as handle:
        header = handle.read(8192).split(b"end_header")[0]
    match = re.search(rb"element\s+face\s+(\d+)", header)
    return bool(match and int(match.group(1)))


def points_of(obj, linear, angular):
    """Global points of a point cloud, the vertices of a mesh, or the vertices of a triangulated shape."""
    if obj.isDerivedFrom("Points::Feature"):
        return list(obj.Points.Points)     # already placed: the property carries the object's placement
    if hasattr(obj, "Mesh"):
        return [FreeCAD.Vector(*point.Vector) for point in obj.Mesh.Points]
    shape = Part.getShape(obj)
    if shape.isNull() or not shape.Faces:
        raise BridgeError("unsupported_geometry", f"'{obj.Name}' has neither points nor faces")
    return shape.tessellate(linear)[0]


def write_points(points, path, format):
    if not 1 <= len(points) <= POINT_LIMIT:
        raise BridgeError("exchange_limit", f"A point cloud needs 1..{POINT_LIMIT} points")
    rows = [f"{point.x:.9g} {point.y:.9g} {point.z:.9g}" for point in points]
    head = []
    if format == "ply":
        head = ["ply", "format ascii 1.0", f"element vertex {len(rows)}", "property float x", "property float y",
                "property float z", "end_header"]
    elif format == "pcd":
        head = ["# .PCD v0.7", "VERSION 0.7", "FIELDS x y z", "SIZE 4 4 4", "TYPE F F F", "COUNT 1 1 1",
                f"WIDTH {len(rows)}", "HEIGHT 1", "VIEWPOINT 0 0 0 1 0 0 0", f"POINTS {len(rows)}", "DATA ascii"]
    Path(path).write_text("\n".join(head + rows) + "\n", encoding="ascii")


def deviation(points, reference):
    """Distances of (at most COMPARE_LIMIT evenly picked) points to the surface of a reference solid."""
    shape = Part.getShape(reference)
    if shape.isNull() or not shape.Faces:
        raise BridgeError("unsupported_geometry", f"compare_to '{reference.Name}' needs faces")
    surface = Part.makeCompound(shape.Faces)
    step = max(1, math.ceil(len(points) / COMPARE_LIMIT))
    picked = points[::step]
    distances = [surface.distToShape(Part.Vertex(point))[0] for point in picked]
    worst = max(range(len(distances)), key=distances.__getitem__)
    return {"reference": reference.Name, "compared_points": len(picked), "of_points": len(points),
            "max_mm": distances[worst], "mean_mm": sum(distances) / len(distances),
            "rms_mm": math.sqrt(sum(value * value for value in distances) / len(distances)),
            "worst_point": list(picked[worst])}


# ---------------------------------------------------------------- Gerber (RS-274X), outlines only

def _outline_wires(objects):
    wires = []
    for obj in objects:
        shape = Part.getShape(obj)
        if shape.isNull():
            raise BridgeError("unsupported_geometry", f"'{obj.Name}' has no shape")
        if shape.Solids:
            tops = [face for face in shape.Faces if type(face.Surface).__name__ == "Plane"
                    and face.normalAt(*face.Surface.parameter(face.CenterOfMass)).dot(_Z) > 0.999999]
            if not tops:
                raise BridgeError("unsupported_geometry", f"'{obj.Name}' has no flat face looking up (+Z)")
            wires += max(tops, key=lambda face: face.Area).Wires
        else:
            wires += shape.Wires or [Part.Wire(edge) for edge in shape.Edges]
    if not wires:
        raise BridgeError("unsupported_geometry", "Nothing to write: no outline found")
    level = wires[0].Vertexes[0].Point.z
    for wire in wires:
        if wire.BoundBox.ZLength > 1e-6 or abs(wire.BoundBox.ZMin - level) > 1e-6:
            raise BridgeError("unsupported_geometry", "A Gerber outline must be flat in one plane parallel to XY")
    return wires


def write_gerber(objects, path):
    """Outline and cut-outs as 0.1 mm draws; lines and circular arcs only."""
    def at(point):
        return f"X{round(point.x * 1e6)}Y{round(point.y * 1e6)}"

    lines = ["G04 board outline written by the FreeCAD MCP server*", "%FSLAX46Y46*%", "%MOMM*%", "%ADD10C,0.100000*%",
             "D10*", "G75*", "G01*"]
    count = 0
    for wire in _outline_wires(objects):
        current = None
        ordered = Part.sortEdges(wire.Edges)[0]
        for edge in ordered:
            first, last = edge.FirstParameter, edge.LastParameter
            start, end = edge.valueAt(first), edge.valueAt(last)
            if current is not None and (end - current).Length < (start - current).Length:
                first, last, start, end = last, first, end, start
            if current is None or (start - current).Length > 1e-6:
                lines.append(at(start) + "D02*")
            curve = type(edge.Curve).__name__
            if curve in ("Line", "LineSegment"):
                lines += ["G01*", at(end) + "D01*"]
            elif curve == "Circle":
                center = edge.Curve.Center
                steps = 4 if (end - start).Length < 1e-6 else 1     # a full circle in quarters
                for index in range(steps):
                    a = edge.valueAt(first + (last - first) * index / steps)
                    middle = edge.valueAt(first + (last - first) * (index + 0.5) / steps)
                    b = edge.valueAt(first + (last - first) * (index + 1) / steps)
                    counterclockwise = (middle - a).cross(b - middle).z > 0
                    offset = center - a
                    lines += ["G03*" if counterclockwise else "G02*",
                              f"{at(b)}I{round(offset.x * 1e6)}J{round(offset.y * 1e6)}D01*"]
            else:
                raise BridgeError("unsupported_geometry", f"A Gerber outline takes lines and arcs, not {curve}")
            current = end
            count += 1
    Path(path).write_text("\n".join(lines + ["M02*"]) + "\n", encoding="ascii")
    return count


def read_gerber(document, path):
    """The draws (D01) of a Gerber file as wires in XY; flashed pads (D03) are counted, not built."""
    text = Path(path).read_text(encoding="ascii", errors="replace")
    format_match = re.search(r"%FSLAX(\d)(\d)Y\d\d\*%", text)
    units = re.search(r"%MO(MM|IN)\*%", text)
    if not format_match or not units:
        raise BridgeError("unsupported_geometry", "Gerber needs an %FSLA..% format (absolute, no leading zeros) and %MO..% units")
    scale = 10.0 ** -int(format_match.group(2)) * (25.4 if units.group(1) == "IN" else 1.0)
    body = re.sub(r"%[^%]*%", "", text)
    x = y = 0.0
    mode, edges, flashes = 1, [], 0
    for block in body.split("*"):
        block = block.strip()
        if not block or block.startswith("G04"):
            continue
        for code in re.findall(r"G0*([123])(?!\d)", block):
            mode = int(code)
        if re.search(r"G74", block):
            raise BridgeError("unsupported_geometry", "Single-quadrant arcs (G74) are not supported")
        words = dict((letter, int(value)) for letter, value in re.findall(r"([XYIJ])([+-]?\d+)", block))
        operation = re.search(r"D0*([123])$", block)
        if not operation:
            continue
        new_x = words["X"] * scale if "X" in words else x
        new_y = words["Y"] * scale if "Y" in words else y
        start, end = FreeCAD.Vector(x, y, 0), FreeCAD.Vector(new_x, new_y, 0)
        kind = int(operation.group(1))
        if kind == 3:
            flashes += 1
        elif kind == 1:
            if mode == 1:
                if (end - start).Length > 1e-7:
                    edges.append(Part.makeLine(start, end))
            else:
                center = start + FreeCAD.Vector(words.get("I", 0) * scale, words.get("J", 0) * scale, 0)
                radius = (start - center).Length
                if radius <= 1e-7:
                    raise BridgeError("invalid_geometry", "Gerber arc without a centre offset")
                first = math.degrees(math.atan2(start.y - center.y, start.x - center.x))
                last = math.degrees(math.atan2(end.y - center.y, end.x - center.x))
                if mode == 2:
                    first, last = last, first
                if (end - start).Length <= 1e-7:
                    last = first + 360
                elif last <= first:
                    last += 360
                edges.append(Part.makeCircle(radius, center, _Z, first, last))
            if len(edges) > 20000:
                raise BridgeError("exchange_limit", "At most 20000 Gerber draws are supported")
        x, y = new_x, new_y
    if not edges:
        raise BridgeError("empty_import", "The Gerber file has no drawn outline")
    for group in Part.sortEdges(edges, 1e-4):
        obj = document.addObject("Part::Feature", "GerberOutline")
        obj.Shape = Part.Wire(group)
    return flashes
