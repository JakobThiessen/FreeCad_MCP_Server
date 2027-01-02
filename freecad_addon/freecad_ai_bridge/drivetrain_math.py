"""Shafts on two deep groove ball bearings: tables, reactions, deflection, strength and bearing life. No FreeCAD import.

Coordinates: the shaft axis is +Z, its first segment starts at z = 0. Lengths mm, forces N, torques Nm. A load angle is
measured from +X towards +Y. Torque is what a load applies to the shaft about +Z; all torques must add up to zero.

The strength check follows the manner of DIN 743 (notch factors, size and surface influence) with typical material
values; the bearing life is the basic rating life of ISO 281. Both are estimates, not a verification.
"""

import math


class ShaftError(ValueError):
    pass


E_STEEL = 210000.0
# tensile strength, yield strength, reversed bending fatigue strength, torsional fatigue strength (N/mm^2)
MATERIALS = {"S355": (510, 355, 255, 150), "C45_quenched_tempered": (700, 490, 350, 210),
             "42CrMo4_quenched_tempered": (1100, 900, 550, 330), "16MnCr5_case_hardened": (1000, 695, 500, 300)}
# deep groove ball bearings: bore, outer diameter, width (mm), dynamic and static load rating (kN, typical catalog values)
BEARINGS = {
    "623": (3, 10, 4, 0.56, 0.18), "624": (4, 13, 5, 1.11, 0.38), "625": (5, 16, 5, 1.14, 0.38), "626": (6, 19, 6, 2.34, 0.95),
    "608": (8, 22, 7, 3.45, 1.37), "6800": (10, 19, 5, 1.72, 0.83), "6801": (12, 21, 5, 1.74, 0.915), "6802": (15, 24, 5, 1.9, 1.1),
    "6900": (10, 22, 6, 2.7, 1.27), "6901": (12, 24, 6, 2.91, 1.46), "6902": (15, 28, 7, 4.36, 2.24),
    "6000": (10, 26, 8, 4.75, 1.96), "6001": (12, 28, 8, 5.4, 2.36), "6002": (15, 32, 9, 5.85, 2.85), "6003": (17, 35, 10, 6.37, 3.25),
    "6004": (20, 42, 12, 9.95, 5.0), "6005": (25, 47, 12, 11.9, 6.55), "6006": (30, 55, 13, 13.8, 8.3), "6007": (35, 62, 14, 16.8, 10.2),
    "6008": (40, 68, 15, 17.8, 11.6), "6009": (45, 75, 16, 22.1, 14.6), "6010": (50, 80, 16, 22.9, 16.0),
    "6200": (10, 30, 9, 5.4, 2.36), "6201": (12, 32, 10, 7.28, 3.1), "6202": (15, 35, 11, 8.06, 3.75), "6203": (17, 40, 12, 9.95, 4.75),
    "6204": (20, 47, 14, 13.5, 6.55), "6205": (25, 52, 15, 14.8, 7.8), "6206": (30, 62, 16, 20.3, 11.2), "6207": (35, 72, 17, 27.0, 15.3),
    "6208": (40, 80, 18, 32.5, 19.0), "6209": (45, 85, 19, 35.1, 21.6), "6210": (50, 90, 20, 37.1, 23.2),
    "6300": (10, 35, 11, 8.52, 3.4), "6301": (12, 37, 12, 10.1, 4.15), "6302": (15, 42, 13, 11.9, 5.4), "6303": (17, 47, 14, 14.3, 6.55),
    "6304": (20, 52, 15, 16.8, 7.8), "6305": (25, 62, 17, 23.4, 11.6), "6306": (30, 72, 19, 29.6, 16.0), "6307": (35, 80, 21, 35.1, 19.0),
    "6308": (40, 90, 23, 42.3, 24.0), "6309": (45, 100, 25, 55.3, 31.5), "6310": (50, 110, 27, 65.0, 38.0)}
# DIN 471 retaining rings: shaft diameter -> groove diameter, groove width, ring thickness
CIRCLIPS = {8: (7.6, 0.9, 0.8), 10: (9.6, 1.1, 1.0), 12: (11.5, 1.1, 1.0), 14: (13.4, 1.1, 1.0), 15: (14.3, 1.1, 1.0),
            16: (15.2, 1.1, 1.0), 17: (16.2, 1.1, 1.0), 18: (17.0, 1.3, 1.2), 20: (19.0, 1.3, 1.2), 22: (21.0, 1.3, 1.2),
            25: (23.9, 1.3, 1.2), 28: (26.6, 1.6, 1.5), 30: (28.6, 1.6, 1.5), 32: (30.3, 1.6, 1.5), 35: (33.0, 1.6, 1.5),
            40: (37.5, 1.85, 1.75), 45: (42.5, 1.85, 1.75), 50: (47.0, 2.15, 2.0), 55: (52.0, 2.15, 2.0), 60: (57.0, 2.15, 2.0)}
# DIN 6885-1 parallel keys: shaft diameter up to, width b, height h, depth t1 in the shaft
KEYS = ((8, 2, 2, 1.2), (10, 3, 3, 1.8), (12, 4, 4, 2.5), (17, 5, 5, 3.0), (22, 6, 6, 3.5), (30, 8, 7, 4.0), (38, 10, 8, 5.0),
        (44, 12, 8, 5.0), (50, 14, 9, 5.5), (58, 16, 10, 6.0), (65, 18, 11, 7.0), (75, 20, 12, 7.5))
KEY_PRESSURE = 100.0  # permissible flank pressure in N/mm^2, steel on steel, moderate shocks


def key_for(diameter):
    for limit, width, height, depth in KEYS:
        if 6 <= diameter <= limit + 1e-9:
            return width, height, depth
    raise ShaftError(f"no parallel key is tabulated for a diameter of {diameter:g} mm (6..75 mm)")


def circlip_for(diameter):
    for size, values in CIRCLIPS.items():
        if abs(size - diameter) < 1e-6:
            return values
    raise ShaftError(f"no retaining ring for a shaft of {diameter:g} mm; tabulated: {', '.join(str(k) for k in CIRCLIPS)}")


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ShaftError(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


class Shaft:
    """A stepped shaft: segments and features, validated and with positions resolved."""

    def __init__(self, segments, features=None, bore_diameter=None, chamfer=0.5):
        if not isinstance(segments, list) or not 1 <= len(segments) <= 40:
            raise ShaftError("segments needs 1..40 entries {diameter, length}")
        self.bore = 0.0 if not bore_diameter else _number(bore_diameter, "bore_diameter", 0.5, 500)
        self.chamfer = _number(chamfer, "chamfer", 0, 10)
        self.segments, z = [], 0.0
        for number, entry in enumerate(segments, 1):
            segment = {"diameter": _number(entry.get("diameter"), f"segment {number} diameter", 2, 1000),
                       "length": _number(entry.get("length"), f"segment {number} length", 0.2, 5000),
                       "radius": entry.get("radius"), "spline": entry.get("spline"), "start": z}
            if segment["diameter"] <= self.bore + 1:
                raise ShaftError(f"segment {number} is not larger than the bore")
            z += segment["length"]
            segment["end"] = z
            self.segments.append(segment)
        self.length = z
        if self.chamfer >= min(self.segments[0]["diameter"], self.segments[-1]["diameter"]) / 4:
            raise ShaftError("chamfer is too large for the shaft ends")
        # transition radius at the end of each segment but the last
        for number, (left, right) in enumerate(zip(self.segments, self.segments[1:]), 1):
            step = abs(right["diameter"] - left["diameter"]) / 2
            small = left if left["diameter"] < right["diameter"] else right
            if step < 1e-9:
                left["radius"] = 0.0
                continue
            limit = min(step, small["length"] / 2)
            given = left["radius"]
            if given is None:
                left["radius"] = round(min(0.6, 0.8 * limit), 3)
            else:
                left["radius"] = _number(given, f"segment {number} radius", 0, 100)
                if left["radius"] > limit + 1e-9:
                    raise ShaftError(f"segment {number}: radius {left['radius']:g} does not fit (at most {limit:g} mm)")
        self.segments[-1]["radius"] = 0.0
        self.features = [self._feature(entry, number) for number, entry in enumerate(features or [], 1)]

    def segment_at(self, z):
        for segment in self.segments:
            if segment["start"] - 1e-9 <= z <= segment["end"] + 1e-9:
                return segment
        raise ShaftError(f"position {z:g} mm is outside the shaft (0..{self.length:g})")

    def diameter(self, z):
        return self.segment_at(z)["diameter"]

    def _within(self, start, end, what):
        for segment in self.segments:
            if segment["start"] - 1e-6 <= start and end <= segment["end"] + 1e-6:
                return segment
        raise ShaftError(f"{what}: {start:g}..{end:g} mm must lie within one segment")

    def _feature(self, entry, number):
        kind = entry.get("type")
        what = f"feature {number} ({kind})"
        if kind == "center_bore":
            end = entry.get("end") or "both"
            if end not in ("start", "end", "both"):
                raise ShaftError(f"{what}: end must be start, end or both")
            if self.bore:
                raise ShaftError("a hollow shaft takes no center_bore")
            return {"type": kind, "end": end}
        position = _number(entry.get("position"), f"{what} position", 0, self.length)
        if kind == "keyway":
            length = _number(entry.get("length"), f"{what} length", 2, 1000)
            segment = self._within(position, position + length, what)
            width, height, depth = key_for(segment["diameter"])
            if length <= width:
                raise ShaftError(f"{what}: length must exceed the key width {width:g} mm")
            return {"type": kind, "position": position, "length": length, "width": width, "height": height, "depth": depth,
                    "angle": _number(entry.get("angle") or 0.0, f"{what} angle", -360, 360), "diameter": segment["diameter"]}
        if kind == "circlip_groove":
            # position is the face of the ring that holds the part; side says where the part sits
            side = entry.get("side") or "before"
            if side not in ("before", "after"):
                raise ShaftError(f"{what}: side says where the held part is: before or after")
            diameter = self.segment_at(position + (0.01 if side == "before" else -0.01))["diameter"]
            groove, width, thickness = circlip_for(diameter)
            start = position if side == "before" else position - width
            self._within(start, start + width, what)
            return {"type": kind, "position": position, "side": side, "start": start, "width": width, "diameter": diameter,
                    "groove_diameter": groove, "thickness": thickness}
        if kind == "relief":
            shoulders = [(left, right) for left, right in zip(self.segments, self.segments[1:])
                         if abs(left["end"] - position) < 1e-6 and left["diameter"] != right["diameter"]]
            if not shoulders:
                raise ShaftError(f"{what}: there is no shoulder at {position:g} mm")
            left, right = shoulders[0]
            left["radius"] = 0.0
            small = left if left["diameter"] < right["diameter"] else right
            width = 2.0 if small["diameter"] <= 18 else 2.5 if small["diameter"] <= 80 else 4.0
            depth = 0.2 if small["diameter"] <= 18 else 0.3
            start = position - width if small is left else position
            self._within(start, start + width, what)
            return {"type": kind, "position": position, "start": start, "width": width, "depth": depth, "diameter": small["diameter"]}
        raise ShaftError(f"{what}: type must be keyway, circlip_groove, relief or center_bore")


def _vector(angle_deg):
    angle = math.radians(angle_deg)
    return math.cos(angle), math.sin(angle)


def resolve_loads(loads, length):
    """Loads as point force (fx, fy, fz), point bending moment (mx, my) in Nmm and torque in Nm, at z."""
    if not isinstance(loads, list) or not loads:
        raise ShaftError("loads needs at least one entry")
    result, free = [], None
    for number, entry in enumerate(loads, 1):
        kind, what = entry.get("type"), f"load {number} ({entry.get('type')})"
        z = _number(entry.get("position"), f"{what} position", 0, length)
        item = {"type": kind, "position": z, "force": [0.0, 0.0, 0.0], "moment": [0.0, 0.0], "torque_nm": 0.0}
        given = entry.get("torque_nm")
        if given is not None:
            item["torque_nm"] = _number(given, f"{what} torque_nm", -1e7, 1e7)
        if kind == "torque":
            if given is None:
                if free is not None:
                    raise ShaftError("only one torque load may leave torque_nm open")
                free = item
        elif kind in ("gear", "belt"):
            if given is None:
                raise ShaftError(f"{what} needs torque_nm")
            angle = _number(entry.get("angle") or 0.0, f"{what} angle", -360, 360)
            ux, uy = _vector(angle)
            if kind == "gear":
                module = _number(entry.get("module"), f"{what} module", 0.2, 50)
                teeth = entry.get("teeth")
                if not isinstance(teeth, int) or isinstance(teeth, bool) or not 5 <= teeth <= 400:
                    raise ShaftError(f"{what} teeth must be 5..400")
                beta = math.radians(_number(entry.get("helix_angle") or 0.0, f"{what} helix_angle", -45, 45))
                alpha = math.radians(_number(entry.get("pressure_angle") or 20.0, f"{what} pressure_angle", 10, 35))
                radius = module * teeth / math.cos(beta) / 2
                tangential = item["torque_nm"] * 1000 / radius  # along +theta at the mesh point, signed
                radial = abs(tangential) * math.tan(math.atan(math.tan(alpha) / math.cos(beta)))
                axial = -tangential * math.tan(beta)  # the flank force is normal to the helix
                item["force"] = [-tangential * uy - radial * ux, tangential * ux - radial * uy, axial]
                item["moment"] = [radius * axial * uy, -radius * axial * ux]
                item["pitch_diameter"] = round(2 * radius, 4)
                item["module"] = module
            else:
                diameter = _number(entry.get("pitch_diameter"), f"{what} pitch_diameter", 5, 5000)
                factor = _number(entry.get("pretension_factor") or 2.5, f"{what} pretension_factor", 1, 10)
                pull = factor * abs(item["torque_nm"]) * 2000 / diameter
                item["force"] = [pull * ux, pull * uy, 0.0]
        elif kind == "force":
            item["force"] = [_number(entry.get(key) or 0.0, f"{what} {key}", -1e7, 1e7) for key in ("fx", "fy", "fz")]
        else:
            raise ShaftError(f"{what}: type must be gear, belt, force or torque")
        result.append(item)
    balance = sum(item["torque_nm"] for item in result)
    if free is not None:
        free["torque_nm"] = -balance
    elif abs(balance) > 1e-6:
        raise ShaftError(f"the torques add up to {balance:g} Nm, not zero: add a load {{type: torque, position}} for the "
                         "coupling that drives or is driven")
    return result


def reactions(loads, supports):
    """Forces of the two bearings on the shaft; the fixed one takes the whole axial force."""
    (za, zb), fixed = (supports[0]["position"], supports[1]["position"]), [bool(s.get("fixed")) for s in supports]
    span = zb - za
    mx = sum((i["position"] - za) * -i["force"][1] + i["moment"][0] for i in loads)
    my = sum((i["position"] - za) * i["force"][0] + i["moment"][1] for i in loads)
    rb = [-my / span, mx / span, 0.0]
    total = [sum(i["force"][k] for i in loads) for k in range(3)]
    ra = [-total[0] - rb[0], -total[1] - rb[1], 0.0]
    (ra if fixed[0] else rb)[2] = -total[2]
    return ra, rb


def _point_loads(loads, supports):
    ra, rb = reactions(loads, supports)
    points = [(i["position"], i["force"], i["moment"], i["torque_nm"]) for i in loads]
    points += [(supports[0]["position"], ra, (0.0, 0.0), 0.0), (supports[1]["position"], rb, (0.0, 0.0), 0.0)]
    return points


def internal(points, z):
    """Bending moment (x, y components, Nmm) and torque (Nm) in the cross section at z."""
    mx = my = torque = 0.0
    for at, force, moment, turn in points:
        if at < z:
            mx += (at - z) * -force[1] + moment[0]
            my += (at - z) * force[0] + moment[1]
            torque += turn
    return mx, my, torque


def _worst(points, z):
    """Largest bending moment and torque just left and right of z (point moments and torques jump there)."""
    values = [internal(points, z - 1e-7), internal(points, z + 1e-7)]
    return max(math.hypot(v[0], v[1]) for v in values), max(abs(v[2]) for v in values)


def _inertia(shaft, z):
    return math.pi / 64 * (shaft.diameter(z) ** 4 - shaft.bore ** 4)


def _nodes(shaft, points, extra=()):
    nodes = {0.0, shaft.length}
    nodes.update(s["end"] for s in shaft.segments)
    nodes.update(p[0] for p in points)
    nodes.update(extra)
    return sorted(min(max(n, 0.0), shaft.length) for n in nodes)


def deflection(shaft, points, supports, extra=(), modulus=E_STEEL):
    """{z: (ux, uy, slope_x, slope_y)} on a fine grid, zero deflection at both bearings (Euler-Bernoulli)."""
    nodes = _nodes(shaft, points, extra)
    grid = [nodes[0]]
    for a, b in zip(nodes, nodes[1:]):
        if b - a < 1e-9:
            continue
        count = max(2, int((b - a) / shaft.length * 1500))
        grid += [a + (b - a) * k / count for k in range(1, count + 1)]
    state, values = [0.0, 0.0, 0.0, 0.0], {grid[0]: (0.0, 0.0, 0.0, 0.0)}
    for a, b in zip(grid, grid[1:]):
        h, middle = b - a, (a + b) / 2
        mx, my, _t = internal(points, middle)
        stiffness = modulus * _inertia(shaft, middle)
        kx, ky = -my / stiffness, mx / stiffness
        ux, uy, sx, sy = state
        state = [ux + sx * h + kx * h * h / 2, uy + sy * h + ky * h * h / 2, sx + kx * h, sy + ky * h]
        values[b] = tuple(state)

    def at(z):
        return values[min(grid, key=lambda g: abs(g - z))]

    za, zb = supports[0]["position"], supports[1]["position"]
    first, second = at(za), at(zb)
    tilt = [(second[k] - first[k]) / (zb - za) for k in (0, 1)]
    return {z: (v[0] - first[0] - tilt[0] * (z - za), v[1] - first[1] - tilt[1] * (z - za), v[2] - tilt[0], v[3] - tilt[1])
            for z, v in values.items()}


def _near(values, z):
    return values[min(values, key=lambda g: abs(g - z))]


def _shoulder_alpha(d, big, radius, torsion):
    t = (big - d) / 2
    r = max(radius, 0.05)
    a, b, c, power = (3.4, 38.0, 1.0, 2) if torsion else (0.62, 11.6, 0.2, 3)
    return 1 + 1 / math.sqrt(a * r / t + b * r / d * (1 + 2 * r / d) ** 2 + c * (r / t) ** power * d / big)


def _fatigue_notch(alpha, radius, tensile):
    constant = 0.0254 * (2079 / tensile) ** 1.8
    return 1 + (alpha - 1) / (1 + constant / max(radius, 0.05))


def sections(shaft):
    """Critical cross sections: (z, diameter that carries, [(name, beta_bending, beta_torsion) ...] per tensile strength)."""
    found = {}

    def add(z, diameter, name, notch):
        found.setdefault((round(z, 4), round(diameter, 4)), []).append((name, notch))

    for left, right in zip(shaft.segments, shaft.segments[1:]):
        if left["diameter"] != right["diameter"] and not any(
                f["type"] == "relief" and abs(f["position"] - left["end"]) < 1e-6 for f in shaft.features):
            small, big = sorted((left["diameter"], right["diameter"]))
            add(left["end"], small, "shoulder", ("shoulder", small, big, left["radius"]))
    for feature in shaft.features:
        if feature["type"] == "keyway":
            core = feature["diameter"]
            for z in (feature["position"], feature["position"] + feature["length"]):
                add(z, core, "keyway end", ("keyway",))
        elif feature["type"] == "circlip_groove":
            add(feature["start"] + feature["width"] / 2, feature["groove_diameter"], "retaining ring groove",
                ("shoulder", feature["groove_diameter"], feature["diameter"], 0.1))
        elif feature["type"] == "relief":
            core = feature["diameter"] - 2 * feature["depth"]
            add(feature["position"], core, "relief groove", ("shoulder", core, feature["diameter"], 0.6))
    for segment in shaft.segments:
        if segment["spline"]:
            core = segment["diameter"] - 2.2 * segment["spline"]["module"]
            for z in (segment["start"], segment["end"]):
                add(z, core, "spline end", ("spline",))
    return found


def notch_factors(notch, tensile):
    if notch is None:
        return 1.0, 1.0
    if notch[0] == "keyway":
        bending = max(1.0, 3.0 * (tensile / 1000) ** 0.38)
        return bending, max(1.0, 0.56 * bending + 0.1)
    if notch[0] == "spline":
        return 1.8, 1.4
    _kind, d, big, radius = notch
    if big - d < 1e-9:
        return 1.0, 1.0
    return tuple(_fatigue_notch(_shoulder_alpha(d, big, radius, torsion), radius, tensile) for torsion in (False, True))


def section_safety(diameter, bore, bending, torque_nm, material, notch, load_factor, roughness=6.3):
    """Fatigue and yield safety: bending reverses with every turn, torque is taken as pulsating."""
    tensile, yield_strength, bending_limit, torsion_limit = MATERIALS[material]
    modulus = math.pi / 32 * (diameter ** 4 - bore ** 4) / diameter
    sigma = bending * load_factor / modulus
    tau = abs(torque_nm) * 1000 * load_factor / (2 * modulus)
    size = max(0.8, 1 - 0.2 * math.log(max(diameter, 7.5) / 7.5) / math.log(20))
    surface = 1 - 0.22 * math.log10(roughness) * (math.log10(tensile / 20) - 1)
    beta_b, beta_t = notch_factors(notch, tensile)
    total_b = beta_b / size + 1 / surface - 1
    total_t = beta_t / size + 1 / (0.575 * surface + 0.425) - 1
    alternating = math.hypot(sigma * total_b / bending_limit, tau / 2 * total_t / torsion_limit)
    static = math.sqrt(sigma ** 2 + 3 * tau ** 2)
    fatigue = 1 / alternating if alternating > 1e-12 else 999.0
    yielding = yield_strength / static if static > 1e-12 else 999.0
    return {"bending_stress_N_mm2": round(sigma, 2), "torsion_stress_N_mm2": round(tau, 2),
            "notch_factor_bending": round(beta_b, 3), "notch_factor_torsion": round(beta_t, 3),
            "fatigue_safety": round(min(fatigue, 999.0), 2), "yield_safety": round(min(yielding, 999.0), 2)}


def bearing_life(size, radial, axial, speed_rpm=None):
    """Basic rating life of a deep groove ball bearing (ISO 281), radial and axial load in N."""
    if size not in BEARINGS:
        raise ShaftError(f"bearing must be one of {', '.join(BEARINGS)}")
    bore, outer, width, dynamic, static = BEARINGS[size]
    c, c0, fr, fa = dynamic * 1000, static * 1000, abs(radial), abs(axial)
    table = ((0.025, 0.22, 2.0), (0.04, 0.24, 1.8), (0.07, 0.27, 1.6), (0.13, 0.31, 1.4), (0.25, 0.37, 1.2), (0.5, 0.44, 1.0))
    ratio = fa / c0
    low = next((row for row in reversed(table) if row[0] <= ratio), table[0])
    high = next((row for row in table if row[0] >= ratio), table[-1])
    share = 0.0 if high[0] == low[0] else (ratio - low[0]) / (high[0] - low[0])
    e, y = (low[k] + share * (high[k] - low[k]) for k in (1, 2))
    load = fr if fa <= e * fr else 0.56 * fr + y * fa
    result = {"bearing": size, "bore": bore, "outer_diameter": outer, "width": width, "dynamic_rating_N": c, "static_rating_N": c0,
              "radial_load_N": round(fr, 1), "axial_load_N": round(fa, 1), "equivalent_load_N": round(load, 1),
              "static_safety": round(min(999.0, c0 / max(fr, 0.6 * fr + 0.5 * fa, 1e-9)), 2)}
    revolutions = 999999.0 if load < 1e-9 else min(999999.0, (c / load) ** 3)
    result["life_million_revolutions"] = round(revolutions, 1)
    if speed_rpm:
        result["life_hours"] = round(min(1e9, revolutions * 1e6 / (60 * speed_rpm)), 0)
    return result


def fit_suggestion(bore):
    return {"shaft": "j6" if bore <= 18 else "k6", "housing": "H7",
            "note": "Rotating inner ring under a load of fixed direction; the floating bearing slides in the housing."}


def _supports(supports, length):
    if not isinstance(supports, list) or len(supports) != 2:
        raise ShaftError("supports needs exactly two bearings")
    result = [{"position": _number(s.get("position"), "support position", 0, length), "fixed": bool(s.get("fixed")),
               "bearing": s.get("bearing")} for s in supports]
    result.sort(key=lambda s: s["position"])
    if result[1]["position"] - result[0]["position"] < 1:
        raise ShaftError("the two supports are at the same place")
    if result[0]["fixed"] and result[1]["fixed"]:
        raise ShaftError("only one bearing may be fixed")
    if not result[0]["fixed"] and not result[1]["fixed"]:
        result[0]["fixed"] = True
    return result


def analyse(segments, supports, loads, features=None, bore_diameter=None, chamfer=0.5, material="C45_quenched_tempered",
            load_factor=1.5, speed_rpm=None, required_safety=1.5):
    if material not in MATERIALS:
        raise ShaftError(f"material must be one of {', '.join(MATERIALS)}")
    load_factor = _number(load_factor, "load_factor", 1, 10)
    required_safety = _number(required_safety, "required_safety", 1, 10)
    shaft = Shaft(segments, features, bore_diameter, chamfer)
    supports = _supports(supports, shaft.length)
    resolved = resolve_loads(loads, shaft.length)
    points = _point_loads(resolved, supports)
    ra, rb = reactions(resolved, supports)
    warnings = []

    checked = sections(shaft)
    for item in resolved + supports:  # plain cross sections where loads act
        z = item["position"]
        if not any(abs(z - key[0]) < 1e-6 for key in checked):
            checked[(round(z, 4), round(shaft.diameter(z), 4))] = [("load or support", None)]
    rows = []
    for (z, diameter), notches in sorted(checked.items()):
        bending, torque = _worst(points, z)
        worst = None
        for name, notch in notches:
            row = section_safety(diameter, shaft.bore, bending, torque, material, notch, load_factor)
            if worst is None or row["fatigue_safety"] < worst["fatigue_safety"]:
                worst = dict(row, name=name)
        safety = min(worst["fatigue_safety"], worst["yield_safety"])
        worst.update(position=z, diameter=diameter, bending_moment_Nm=round(bending / 1000, 3), torque_Nm=round(torque, 3),
                     minimum_diameter=round(diameter * (required_safety / safety) ** (1 / 3), 2) if safety < 999 else 0.0)
        rows.append(worst)
        if safety < required_safety:
            warnings.append(f"Section at {z:g} mm ({worst['name']}, {diameter:g} mm): safety {safety:g} is below "
                            f"{required_safety:g}; about {worst['minimum_diameter']:g} mm would reach it.")

    line = deflection(shaft, points, supports, [i["position"] for i in resolved])
    sag = max(line, key=lambda z: math.hypot(line[z][0], line[z][1]))
    bearings = []
    for support, force in zip(supports, (ra, rb)):
        values = _near(line, support["position"])
        slope = math.hypot(values[2], values[3])
        entry = {"position": support["position"], "fixed": support["fixed"], "force_N": [round(v, 1) for v in force],
                 "radial_load_N": round(math.hypot(force[0], force[1]), 1), "axial_load_N": round(abs(force[2]), 1),
                 "slope_mrad": round(slope * 1000, 4), "shaft_diameter": shaft.diameter(support["position"])}
        if slope > 0.0015:
            warnings.append(f"The shaft is inclined {slope * 1000:.2f} mrad in the bearing at {support['position']:g} mm.")
        if support["bearing"]:
            entry["life"] = bearing_life(support["bearing"], math.hypot(force[0], force[1]), force[2], speed_rpm)
            if abs(entry["life"]["bore"] - entry["shaft_diameter"]) > 1e-6:
                warnings.append(f"Bearing {support['bearing']} has a {entry['life']['bore']} mm bore, the shaft is "
                                f"{entry['shaft_diameter']:g} mm at {support['position']:g} mm.")
            entry["fits"] = fit_suggestion(entry["life"]["bore"])
        bearings.append(entry)

    gears = []
    for item in resolved:
        if item["type"] in ("gear", "belt", "force"):
            values = _near(line, item["position"])
            offset = math.hypot(values[0], values[1])
            gears.append({"type": item["type"], "position": item["position"], "force_N": [round(v, 1) for v in item["force"]],
                          "torque_nm": round(item["torque_nm"], 3), "deflection_mm": round(offset, 6),
                          "slope_mrad": round(math.hypot(values[2], values[3]) * 1000, 4)})
            if item["type"] == "gear" and offset > 0.005 * item["module"]:
                warnings.append(f"The shaft bends {offset:.3f} mm at the gear at {item['position']:g} mm "
                                f"(guide value {0.005 * item['module']:.3f} mm).")

    keys = []
    for feature in shaft.features:
        if feature["type"] != "keyway":
            continue
        start, end = feature["position"], feature["position"] + feature["length"]
        torque = max((abs(i["torque_nm"]) for i in resolved if start <= i["position"] <= end), default=0.0)
        if not torque:
            continue
        pressure = (2000 * torque * load_factor / feature["diameter"]
                    / ((feature["height"] - feature["depth"]) * (feature["length"] - feature["width"])))
        keys.append({"position": start, "size": f"{feature['width']:g}x{feature['height']:g}x{feature['length']:g}",
                     "torque_nm": round(torque, 3), "flank_pressure_N_mm2": round(pressure, 1),
                     "safety": round(KEY_PRESSURE / pressure, 2)})
        if pressure > KEY_PRESSURE:
            need = (feature["length"] - feature["width"]) * pressure / KEY_PRESSURE + feature["width"]
            warnings.append(f"Key at {start:g} mm is too short: {pressure:.0f} N/mm^2; about {need:.0f} mm are needed.")

    return {"length": round(shaft.length, 4), "material": material, "load_factor": load_factor, "bearings": bearings,
            "loads": gears, "sections": rows, "keys": keys,
            "lowest_safety": min(min(r["fatigue_safety"], r["yield_safety"]) for r in rows),
            "maximum_deflection": {"position": round(sag, 2), "mm": round(math.hypot(line[sag][0], line[sag][1]), 6)},
            "warnings": warnings,
            "note": "Estimate in the manner of DIN 743 (fatigue) and ISO 281 (life) with typical values; not a verification."}


def select_bearings(bore, radial_load, axial_load=0.0, speed_rpm=None, required_hours=None, required_static_safety=1.0):
    """All tabulated bearings with this bore, smallest first; 'recommended' is the smallest that meets the demands."""
    bore = _number(bore, "bore_diameter", 3, 50)
    radial_load = _number(radial_load, "radial_load_n", 0, 1e6)
    axial_load = _number(axial_load, "axial_load_n", 0, 1e6)
    if required_hours is not None and not speed_rpm:
        raise ShaftError("required_hours needs speed_rpm")
    sizes = sorted((s for s, v in BEARINGS.items() if abs(v[0] - bore) < 1e-6), key=lambda s: (BEARINGS[s][3], BEARINGS[s][1]))
    if not sizes:
        raise ShaftError(f"no bearing with a {bore:g} mm bore; bores: {sorted({v[0] for v in BEARINGS.values()})}")
    candidates = []
    for size in sizes:
        entry = bearing_life(size, radial_load, axial_load, speed_rpm)
        entry["meets"] = entry["static_safety"] >= required_static_safety and (
            required_hours is None or entry["life_hours"] >= required_hours)
        candidates.append(entry)
    chosen = next((c["bearing"] for c in candidates if c["meets"]), None)
    warnings = [] if chosen else ["No bearing of this bore meets the demands: use a larger shaft diameter."]
    return {"recommended": chosen, "candidates": candidates, "fits": fit_suggestion(bore), "warnings": warnings}
