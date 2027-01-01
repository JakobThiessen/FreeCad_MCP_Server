"""Air bending collision check of a bend order on a press brake, as a 2D profile across the bend lines.

Only parts whose bend lines are all parallel are checked. Tools are taken as long as the part (no segmented tools), the sheet
is the projection of the part along the bend lines. Everything outside this scope is reported as "not_checked", never "ok".
"""

import math
import time

import FreeCAD

EPS = 0.05                  # mm the sheet profile is shrunk by, so that intended contact is not a collision
SAMPLES = 9                 # positions of each stroke, flat to final angle
HEM_ANGLE = 150.0           # degrees; above this a bend needs a second operation with another tool
SEARCH_SECONDS = 20.0
MAX_SEARCH_BENDS = 16
DEFAULT_K = 0.44


def machine(options, thickness):
    """The dimensions used: what was given, the rest from the stated defaults."""
    opening = options.get("die_opening_mm") or 8.0 * thickness
    values = {"die_opening_mm": opening, "die_angle_deg": 86.0, "die_width_mm": max(60.0, opening + 20.0), "die_height_mm": 80.0,
              "table_width_mm": 100.0, "punch": "straight", "punch_angle_deg": 86.0, "punch_width_mm": 20.0, "punch_height_mm": 120.0,
              "gooseneck_depth_mm": 30.0, "beam_width_mm": 100.0}
    values.update({key: value for key, value in options.items() if value is not None})
    if values.get("punch_profile_mm"):
        values["punch"] = "profile"
    return values


def _tools(values):
    """Tool polygons: punch and beam relative to the punch tip, die and table relative to the die top (x across, z up)."""
    half_angle = math.radians(values["punch_angle_deg"]) / 2.0
    width, height = values["punch_width_mm"] / 2.0, values["punch_height_mm"]
    flank = min(width / math.tan(half_angle), 0.1 * height)
    tip = flank * math.tan(half_angle)
    if values["punch"] == "profile":
        punch = [(float(x), float(z)) for x, z in values["punch_profile_mm"]]
        height = max(z for _, z in punch)
    elif values["punch"] == "gooseneck":
        back = -values["gooseneck_depth_mm"]        # the neck is relieved on the +x side down to this x
        punch = [(0.0, 0.0), (tip, flank), (tip, 0.2 * height), (back, 0.4 * height), (back, 0.65 * height), (width, 0.85 * height),
                 (width, height), (back - 2 * width, height), (back - 2 * width, 0.45 * height), (-tip, 0.2 * height), (-tip, flank)]
    else:
        punch = [(0.0, 0.0), (tip, flank), (width, flank), (width, height), (-width, height), (-width, flank), (-tip, flank)]
    beam = values["beam_width_mm"] / 2.0
    upper = {"punch": punch, "beam": [(-beam, height), (beam, height), (beam, height + 5000.0), (-beam, height + 5000.0)]}
    opening, die, deep = values["die_opening_mm"] / 2.0, values["die_width_mm"] / 2.0, values["die_height_mm"]
    groove = min(opening / math.tan(math.radians(values["die_angle_deg"]) / 2.0), 0.9 * deep)
    table = values["table_width_mm"] / 2.0
    lower = {"die": [(-die, -deep), (die, -deep), (die, 0.0), (opening, 0.0), (0.0, -groove), (-opening, 0.0), (-die, 0.0)],
             "table": [(-table, -deep - 5000.0), (table, -deep - 5000.0), (table, -deep), (-table, -deep)]}
    return upper, lower


def _inside(point, polygon):
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _side(a, b, c):
    value = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return 0 if abs(value) < 1e-9 else (1 if value > 0 else -1)


def _overlap(first, second):
    if any(max(p[i] for p in first) <= min(p[i] for p in second) or max(p[i] for p in second) <= min(p[i] for p in first)
           for i in (0, 1)):
        return False
    for a, b in zip(first, first[1:] + first[:1]):
        for c, d in zip(second, second[1:] + second[:1]):
            if _side(a, b, c) * _side(a, b, d) < 0 and _side(c, d, a) * _side(c, d, b) < 0:
                return True
    return any(_inside(p, second) for p in first) or any(_inside(p, first) for p in second)


class _Part:
    """The walked skin of the sheet, ready to be shown with any set of bends formed."""

    def __init__(self, visits, groups, allowances):
        self.visits, self.groups, self.allowances = visits, groups, allowances
        self.axis = groups[0]["axis"]
        helper = FreeCAD.Vector(1, 0, 0) if abs(self.axis.x) < 0.9 else FreeCAD.Vector(0, 1, 0)
        self.e1 = (helper - self.axis * helper.dot(self.axis)).normalize()
        self.e2 = self.axis.cross(self.e1)
        self.thickness = groups[0]["thickness"]
        self.flats = {}
        for visit in visits:
            if visit["piece"] is None:
                face = visit["face"]
                normal = face.normalAt(*face.Surface.parameter(face.Vertexes[0].Point))
                along = self.axis.cross(normal).normalize()
                start = face.Vertexes[0].Point
                reach = [(point - start).dot(along) for edge in face.Edges for point in edge.discretize(17)]
                self.flats[visit["index"]] = (start, along, normal, min(reach), max(reach))

    def flat_2d(self, vector):
        return (vector.dot(self.e1), vector.dot(self.e2))

    def _strip(self, move, start, along, normal, low, high, shrink):
        """A straight piece of sheet; material lies against the normal."""
        low, high = low + shrink, high - shrink
        if high <= low:
            return None
        return [self.flat_2d(move.multVec(start + along * at - normal * depth))
                for at, depth in ((low, shrink), (high, shrink), (high, self.thickness - shrink), (low, self.thickness - shrink))]

    def state(self, turned, shrink=EPS):
        """Quads of the sheet and the groups they are behind; turned[group] is the fraction of the bend that is formed."""
        placed, quads, at = {}, [], {}
        for visit in self.visits:
            move = placed.get(visit["parent"], FreeCAD.Placement())
            piece = visit["piece"]
            if piece is None:
                placed[visit["index"]] = move
                strip = self._strip(move, *self.flats[visit["index"]], shrink)
                if strip:
                    quads.append(strip)
                continue
            group = piece["group"]
            fraction, angle, axis, sense = turned[group], piece["angle"], piece["axis"], piece["sense"]
            entry, centre = piece["entry"], piece["surface"].Center
            centre = centre + axis * (entry - centre).dot(axis)
            radial = (entry - centre) * (1.0 / (entry - centre).Length)
            material = -1.0 if piece["concave"] else 1.0          # normal of the walked skin, along the radius
            formed = FreeCAD.Rotation(axis, sense * math.degrees(angle * fraction))
            stub = self.allowances[group] * (1.0 - fraction)
            direction = formed.multVec(piece["tangent"])
            if fraction > 0:
                steps = max(1, int(math.ceil(math.degrees(angle * fraction) / 6.0)))
                turns = [FreeCAD.Rotation(axis, sense * math.degrees(angle * fraction * i / steps)).multVec(radial) for i in range(steps + 1)]
                inner, outer = piece["inner"] + shrink, piece["inner"] + self.thickness - shrink
                for first, second in zip(turns, turns[1:]):
                    quads.append([self.flat_2d(move.multVec(centre + ray * radius))
                                  for ray, radius in ((first, inner), (second, inner), (second, outer), (first, outer))])
            if stub > 1e-6:
                end = centre + formed.multVec(entry - centre)
                strip = self._strip(move, end, direction, formed.multVec(radial) * material, 0.0, stub, 0.0 if stub < 4 * EPS else shrink)
                if strip:
                    quads.append(strip)
            at.setdefault(group, (move, centre, radial, piece, formed))
            back = FreeCAD.Placement(FreeCAD.Vector(), FreeCAD.Rotation(axis, -sense * math.degrees(angle * (1.0 - fraction))), centre)
            placed[visit["index"]] = move.multiply(FreeCAD.Placement(direction * stub, FreeCAD.Rotation())).multiply(back)
        return quads, at

    def covers(self, shape):
        """Whether the walked profile explains the whole solid (no material outside it)."""
        quads, _ = self.state([1.0] * len(self.groups), shrink=0.0)
        slack = EPS + 0.002 * max(group["inner"] + self.thickness for group in self.groups)
        for edge in shape.Edges:
            for point in edge.discretize(7):
                p = self.flat_2d(point)
                if not any(_inside(p, quad) or _near(p, quad, slack) for quad in quads):
                    return False
        return True


def _near(point, polygon, slack):
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
        dx, dy = bx - ax, by - ay
        length = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((point[0] - ax) * dx + (point[1] - ay) * dy) / length)) if length else 0.0
        if math.hypot(point[0] - ax - t * dx, point[1] - ay - t * dy) <= slack:
            return True
    return False


def _stroke(part, tools, values, group, done, mirror):
    """One bend with the given part orientation: None if it is free, else what it runs into."""
    upper, lower = tools
    opening = values["die_opening_mm"] / 2.0
    turned = [1.0 if index in done else 0.0 for index in range(len(part.groups))]
    for sample in range(SAMPLES):
        turned[group] = fraction = sample / (SAMPLES - 1.0)
        quads, at = part.state(turned)
        move, centre, radial, piece, _ = at[group]
        half = piece["angle"] * fraction / 2.0
        turn = FreeCAD.Rotation(piece["axis"], piece["sense"] * math.degrees(half))
        bisector = move.Rotation.multVec(turn.multVec(radial)) * -1.0
        outer = piece["inner"] + part.thickness
        corner = part.flat_2d(move.multVec(centre) - bisector * (outer / math.cos(half)))
        up = part.flat_2d(bisector)
        across = (up[1] * mirror, -up[0] * mirror)
        height = -opening * math.tan(half)

        def press(point):
            dx, dy = point[0] - corner[0], point[1] - corner[1]
            return (dx * across[0] + dy * across[1], dx * up[0] + dy * up[1] + height)

        sheet = [[press(p) for p in quad] for quad in quads]
        middle = press(part.flat_2d(move.multVec(centre)))
        tip = middle[1] - piece["inner"]
        hit = [name for name, polygon in upper.items() if any(_overlap(q, [(x, z + tip) for x, z in polygon]) for q in sheet)]
        hit += [name for name, polygon in lower.items() if any(_overlap(q, polygon) for q in sheet)]
        if hit:
            return {"with": hit, "at_angle_deg": round(math.degrees(piece["angle"] * fraction), 1)}
    # both legs must still lie on the die edges at the final angle
    shown, _ = part.state(turned, shrink=0.0)
    points = [press(p) for quad in shown for p in quad]
    needed = opening / math.cos(half)
    for sign in (-1.0, 1.0):
        ux, uz = sign * math.cos(half), math.sin(half)
        reach = max([x * ux + (z - height) * uz for x, z in points if abs(x * uz - (z - height) * ux) < 0.1] or [0.0])
        if reach < needed - EPS:
            return {"with": ["die_support"], "at_angle_deg": round(math.degrees(2 * half), 1),
                    "detail": f"leg reaches {reach:.2f} mm from the outer corner, the die needs {needed:.2f} mm"}
    return None


def _evaluate(part, tools, values, group, done, cache):
    """Status of one bend with the bends in done already formed (order among those does not matter)."""
    key = (group, done)
    if key not in cache:
        angle = math.degrees(part.groups[group]["angle"])
        if angle > HEM_ANGLE:
            cache[key] = {"status": "not_checked", "detail": "hem-like angle: needs a second operation with another tool"}
        else:
            found = None
            for mirror in (1.0, -1.0):                     # the sheet can be put in from either side
                hit = _stroke(part, tools, values, group, done, mirror)
                if hit is None:
                    found = None
                    break
                found = found or hit
            cache[key] = {"status": "ok"} if found is None else dict(found, status="collision")
    return cache[key]


def _search(part, tools, values, preference, cache):
    """A bend order without collision (hems are passed as unchecked); (order or None, 'found' | 'none_exists' | 'stopped')."""
    dead, stop = set(), time.monotonic() + SEARCH_SECONDS

    def walk(done):
        if len(done) == len(preference):
            return []
        if done in dead:
            return None
        for group in preference:
            if group in done:
                continue
            if time.monotonic() > stop:
                raise TimeoutError
            if _evaluate(part, tools, values, group, done, cache)["status"] != "collision":
                rest = walk(done | {group})
                if rest is not None:
                    return [group] + rest
        dead.add(done)
        return None

    try:
        order = walk(frozenset())
    except TimeoutError:
        return None, "stopped"
    return order, "found" if order is not None else "none_exists"


def not_checked(reason):
    return {"status": "not_checked", "reason": reason}


def check(shape, visits, groups, order, numbers, allowances, options):
    """order: group indices of the proposed sequence; numbers: bend number per group; allowances: flat length per bend zone."""
    if len(shape.Solids) != 1:
        return not_checked("the object is not a single solid")
    if any(groups[0]["axis"].cross(group["axis"]).Length > 1e-4 for group in groups):
        return not_checked("the bend lines are not all parallel; only a 2D profile across parallel bends is checked")
    if max(g["thickness"] for g in groups) - min(g["thickness"] for g in groups) > 0.01:
        return not_checked("the sheet thickness is not uniform")
    if any(v["piece"] is None and type(v["face"].Surface).__name__ != "Plane" for v in visits):
        return not_checked("the sheet has curved areas that are not bends")
    part = _Part(visits, groups, allowances)
    if not part.covers(shape):
        return not_checked("the solid has material that the walked sheet profile does not explain")
    values = machine(options, part.thickness)
    tools, cache = _tools(values), {}

    def steps(sequence):
        done, rows = frozenset(), []
        for step, group in enumerate(sequence, 1):
            rows.append(dict(_evaluate(part, tools, values, group, done, cache), step=step, bend=numbers[group]))
            done |= {group}
        return rows

    rows = steps(order)
    states = {row["status"] for row in rows}
    result = {"status": "collision" if "collision" in states else "not_checked" if "not_checked" in states else "ok",
              "machine": values, "steps": rows,
              "scope": "2D profile across the bend lines, tools as long as the part; not checked: inserting and removing the part, "
                       "back gauge, side frames, machine length and tonnage, segmented tools, springback"}
    if result["status"] == "not_checked":
        result["reason"] = "not every step could be checked, see steps"
    if "collision" in states:
        if len(groups) > MAX_SEARCH_BENDS:
            result["order_search"] = "not_done"
        else:
            found, outcome = _search(part, tools, values, order, cache)
            result["order_search"] = outcome
            if found is not None:
                result["collision_free_order"] = steps(found)
    return result
