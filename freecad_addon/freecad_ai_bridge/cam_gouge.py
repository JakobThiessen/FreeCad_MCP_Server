"""Does a tool cut into the finished part? The tool (a vertical cylinder, ball tip optional) is swept along the toolpath
and intersected with the model solids. Holder, fixtures and stock are not looked at."""

import math

import FreeCAD
import Part

TOLERANCE = 0.05  # mm the tool may touch or graze the part
MAX_PIECES = 6000
MAX_REPORTS = 5


def _moves(commands, position=None, sagitta=TOLERANCE / 2, cycle_rapids=False):
    """(rapid, start, end) line pieces of a FreeCAD path; arcs are split into chords, drill cycles into their strokes.

    position carries the tool position between paths; cycle_rapids adds the positioning moves a drill cycle implies."""
    position = {"X": None, "Y": None, "Z": None} if position is None else position

    def point():
        return None if None in position.values() else FreeCAD.Vector(position["X"], position["Y"], position["Z"])

    for command in commands:
        name, values = command.Name.upper().replace("G0", "G", 1) if command.Name.upper() in ("G00", "G01", "G02", "G03") else command.Name.upper(), command.Parameters
        if name in ("G0", "G1", "G2", "G3"):
            start = point()
            position.update({axis: values[axis] for axis in "XYZ" if axis in values})
            end = point()
            if start is None or end is None:
                continue
            if name in ("G0", "G1"):
                if start.distanceToPoint(end) > 1e-9:
                    yield name == "G0", start, end
                continue
            centre = FreeCAD.Vector(start.x + values.get("I", 0.0), start.y + values.get("J", 0.0), 0)
            radius = math.hypot(start.x - centre.x, start.y - centre.y)
            if radius < 1e-9:
                continue
            a0 = math.atan2(start.y - centre.y, start.x - centre.x)
            a1 = math.atan2(end.y - centre.y, end.x - centre.x)
            sweep = (a0 - a1) % (2 * math.pi) if name == "G2" else (a1 - a0) % (2 * math.pi)
            sweep = sweep or 2 * math.pi
            step = 2 * math.acos(max(-1.0, 1 - sagitta / radius))
            count = max(1, math.ceil(sweep / step))
            previous = start
            for index in range(1, count + 1):
                angle = a0 + (-1 if name == "G2" else 1) * sweep * index / count
                current = FreeCAD.Vector(centre.x + radius * math.cos(angle), centre.y + radius * math.sin(angle),
                                         start.z + (end.z - start.z) * index / count)
                yield False, previous, current
                previous = current
        elif name in ("G81", "G82", "G83", "G73", "G84", "G74", "G85"):
            x, y = values.get("X", position["X"]), values.get("Y", position["Y"])
            bottom, retract = values.get("Z"), values.get("R")
            if None in (x, y, bottom, retract):
                continue
            before = point()
            if cycle_rapids and before is not None:
                above = FreeCAD.Vector(x, y, max(before.z, retract))
                for first, second in ((before, above), (above, FreeCAD.Vector(x, y, retract))):
                    if first.distanceToPoint(second) > 1e-9:
                        yield True, first, second
            yield False, FreeCAD.Vector(x, y, retract), FreeCAD.Vector(x, y, bottom)
            position.update({"X": x, "Y": y, "Z": max(retract, position["Z"] if position["Z"] is not None else retract)})


def _tool_at(point, radius, height, ball):
    base = point + FreeCAD.Vector(0, 0, TOLERANCE)
    if not ball:
        return Part.makeCylinder(radius, height, base)
    centre = base + FreeCAD.Vector(0, 0, radius)
    return Part.makeSphere(radius, centre).fuse(Part.makeCylinder(radius, height, centre))


def _swept(start, end, radius, height, ball):
    """Solids covering the tool on the straight way from start to end."""
    delta = end - start
    flat = math.hypot(delta.x, delta.y)
    if flat < 1e-9:  # plunge or retract: the tool at the lowest point, long enough for the whole stroke
        low = start if start.z < end.z else end
        return [_tool_at(low, radius, height + abs(delta.z), ball)]
    if abs(delta.z) < 1e-9 and not ball:
        side = FreeCAD.Vector(-delta.y, delta.x, 0) * (radius / flat)
        base = FreeCAD.Vector(0, 0, TOLERANCE)
        corners = [start + side + base, end + side + base, end - side + base, start - side + base]
        slab = Part.Face(Part.makePolygon(corners + corners[:1])).extrude(FreeCAD.Vector(0, 0, height))
        return [slab, _tool_at(start, radius, height, ball), _tool_at(end, radius, height, ball)]
    count = max(1, math.ceil(delta.Length / (radius / 2)))  # ramps and ball tools: sampled positions
    return [_tool_at(start + delta * (index / count), radius, height, ball) for index in range(count + 1)]


def check_operation(commands, model, diameter, ball, budget):
    """Findings [{point, rapid, volume}] and the number of swept solids used."""
    radius = diameter / 2 - TOLERANCE
    box = model.BoundBox
    findings, used = [], 0
    for rapid, start, end in _moves(commands):
        if min(start.z, end.z) >= box.ZMax - TOLERANCE:
            continue
        if (max(start.x, end.x) + radius < box.XMin or min(start.x, end.x) - radius > box.XMax
                or max(start.y, end.y) + radius < box.YMin or min(start.y, end.y) - radius > box.YMax):
            continue
        height = box.ZMax - min(start.z, end.z) + 1
        for solid in _swept(start, end, radius, height, ball):
            used += 1
            if used > budget:
                return findings, used, True
            if not solid.BoundBox.intersect(box):
                continue
            common = solid.common(model)
            if common.Volume > 1e-3:
                centre = common.BoundBox.Center
                findings.append({"point_mm": [round(centre.x, 2), round(centre.y, 2), round(centre.z, 2)], "rapid": rapid,
                                 "volume_mm3": round(common.Volume, 3)})
                break
        if len(findings) >= MAX_REPORTS:
            break
    return findings, used, False
