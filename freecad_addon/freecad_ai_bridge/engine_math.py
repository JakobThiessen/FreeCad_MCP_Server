"""Slider crank and disc cam with a radial roller follower. No FreeCAD import. Lengths mm, angles degrees.

Crank angle 0 is top dead centre. Kinematics are exact for a centred (not offset) crank; loads are inertia of the
reciprocating mass and an optional constant gas pressure, no combustion.
"""

import math

LAWS = ("cycloidal", "polynomial_345", "harmonic")


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def crank_dimensions(bore, stroke, rod_length):
    """The modelled proportions; raises if the parts cannot pass each other."""
    bore = _number(bore, "bore", 20, 500)
    stroke = _number(stroke, "stroke", 10, 800)
    rod = _number(rod_length, "rod_length", 15, 2000)
    radius = stroke / 2
    sizes = {"bore": bore, "stroke": stroke, "rod_length": rod, "crank_radius": radius, "pin_diameter": 0.38 * bore,
             "main_diameter": 0.45 * bore, "web_thickness": 0.18 * bore, "rod_width": 0.24 * bore,
             "wrist_diameter": 0.25 * bore, "piston_height": 0.75 * bore, "compression_height": 0.45 * bore}
    need = radius + (sizes["piston_height"] - sizes["compression_height"]) + sizes["main_diameter"] / 2 + 3
    if rod < need:
        raise ValueError(f"the connecting rod is too short: at least {need:.1f} mm for this bore and stroke")
    if radius / rod > 0.45:
        raise ValueError("crank radius / rod length above 0.45 swings the rod too far")
    return sizes


INLINE_PHASES = {1: [0], 2: [0, 0], 3: [0, 240, 120], 4: [0, 180, 180, 0], 5: [0, 144, 216, 288, 72],
                 6: [0, 240, 120, 120, 240, 0], 8: [0, 180, 90, 270, 270, 90, 180, 0]}


def inline_layout(sizes, cylinders, spacing=None, phases=None):
    """Crank throws of an inline engine: phase of each pin and the position along the crankshaft."""
    if isinstance(cylinders, bool) or not isinstance(cylinders, int) or not 2 <= cylinders <= 12:
        raise ValueError("cylinders must be 2..12")
    bore = sizes["bore"]
    throw = sizes["rod_width"] + 1 + 2 * sizes["web_thickness"]
    least = max(bore + 2 * max(3, 0.08 * bore) + 1, throw + 0.15 * bore)
    spacing = _number(max(1.25 * bore, least) if spacing is None else spacing, "spacing", least, 2000)
    if phases is None:
        phases = INLINE_PHASES.get(cylinders) or [(720 * i / cylinders) % 360 for i in range(cylinders)]
    if not isinstance(phases, (list, tuple)) or len(phases) != cylinders:
        raise ValueError("phases needs one crank pin angle per cylinder")
    return [{"phase": _number(phase, "phase", -360, 360), "y": i * spacing} for i, phase in enumerate(phases)]


def piston_drop(angle_deg, radius, rod):
    """Distance of the piston below top dead centre."""
    angle = math.radians(angle_deg)
    return radius + rod - (radius * math.cos(angle) + math.sqrt(rod ** 2 - (radius * math.sin(angle)) ** 2))


def crank_analysis(bore, stroke, rod_length, speed_rpm=None, reciprocating_mass_kg=None, gas_pressure_bar=None,
                   clearance_volume_cm3=None, cylinders=1):
    sizes = crank_dimensions(bore, stroke, rod_length)
    radius, rod = sizes["crank_radius"], sizes["rod_length"]
    swept = math.pi * bore ** 2 / 4 * stroke / 1000
    result = {"displacement_cm3": round(swept, 2), "rod_ratio": round(radius / rod, 4),
              "maximum_rod_angle_degrees": round(math.degrees(math.asin(radius / rod)), 2), "warnings": []}
    if isinstance(cylinders, int) and cylinders > 1:
        result["total_displacement_cm3"] = round(swept * cylinders, 2)
    if clearance_volume_cm3 is not None:
        volume = _number(clearance_volume_cm3, "clearance_volume_cm3", 0.01, 1e6)
        result["compression_ratio"] = round((swept + volume) / volume, 2)
    curve = [{"angle": a, "piston_drop": round(piston_drop(a, radius, rod), 4)} for a in range(0, 361, 15)]
    if speed_rpm is not None:
        speed = _number(speed_rpm, "speed_rpm", 1, 30000)
        omega = speed * math.pi / 30
        step = 0.01

        def motion(a):
            low, mid, high = (piston_drop(a + d, radius, rod) for d in (-step, 0, step))
            per = math.radians(step)
            return (high - low) / (2 * per) * omega / 1000, (high - 2 * mid + low) / per ** 2 * omega ** 2 / 1000

        values = [(a, *motion(a)) for a in range(0, 360)]
        result.update(mean_piston_speed_m_s=round(2 * stroke * speed / 60000, 2),
                      maximum_piston_speed_m_s=round(max(abs(v) for _a, v, _c in values), 2),
                      maximum_acceleration_m_s2=round(max(abs(c) for _a, _v, c in values), 1))
        for point in curve:
            velocity, acceleration = motion(point["angle"])
            point.update(velocity_m_s=round(velocity, 3), acceleration_m_s2=round(acceleration, 1))
        if 2 * stroke * speed / 60000 > 20:
            result["warnings"].append("Mean piston speed above 20 m/s: beyond ordinary engines.")
        if reciprocating_mass_kg is not None:
            mass = _number(reciprocating_mass_kg, "reciprocating_mass_kg", 0.001, 1000)
            result["maximum_inertia_force_N"] = round(mass * max(abs(c) for _a, _v, c in values), 1)
    elif reciprocating_mass_kg is not None:
        raise ValueError("reciprocating_mass_kg needs speed_rpm")
    if gas_pressure_bar is not None:
        pressure = _number(gas_pressure_bar, "gas_pressure_bar", 0, 300)
        force = pressure * 0.1 * math.pi * bore ** 2 / 4
        result.update(gas_force_N=round(force, 1),
                      maximum_side_force_N=round(force * math.tan(math.asin(radius / rod)), 1))
    result["curve"] = curve
    return result


def _law(name, u):
    """Share of the rise and its first and second derivative for u in 0..1."""
    if name == "cycloidal":
        return (u - math.sin(2 * math.pi * u) / (2 * math.pi), 1 - math.cos(2 * math.pi * u),
                2 * math.pi * math.sin(2 * math.pi * u))
    if name == "harmonic":
        return (1 - math.cos(math.pi * u)) / 2, math.pi / 2 * math.sin(math.pi * u), math.pi ** 2 / 2 * math.cos(math.pi * u)
    return 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5, 30 * u ** 2 - 60 * u ** 3 + 30 * u ** 4, 60 * u - 180 * u ** 2 + 120 * u ** 3


def lift_at(angle, lift, rise, dwell, fall, law):
    """Follower lift and its derivatives per radian at a cam angle (rise starts at 0)."""
    a = angle % 360
    if a < rise:
        s, v, c = _law(law, a / rise)
        span = math.radians(rise)
        return lift * s, lift * v / span, lift * c / span ** 2
    if a < rise + dwell:
        return lift, 0.0, 0.0
    if a < rise + dwell + fall:
        s, v, c = _law(law, (a - rise - dwell) / fall)
        span = math.radians(fall)
        return lift * (1 - s), -lift * v / span, -lift * c / span ** 2
    return 0.0, 0.0, 0.0


def cam_design(base_radius, lift, rise_angle, fall_angle, dwell_angle=0.0, law="cycloidal", roller_radius=8.0,
               speed_rpm=None):
    base = _number(base_radius, "base_radius", 3, 500)
    lift = _number(lift, "lift", 0.1, 200)
    rise = _number(rise_angle, "rise_angle", 20, 300)
    fall = _number(fall_angle, "fall_angle", 20, 300)
    dwell = _number(dwell_angle, "dwell_angle", 0, 300)
    roller = _number(roller_radius, "roller_radius", 0.5, 200)
    if law not in LAWS:
        raise ValueError(f"law must be one of {', '.join(LAWS)}")
    if rise + dwell + fall > 360:
        raise ValueError("rise, dwell and fall exceed 360 degrees")
    worst_pressure, least_curvature, peak = 0.0, 1e12, 0.0
    profile = []
    for k in range(720):
        angle = k / 2
        s, ds, dds = lift_at(angle, lift, rise, dwell, fall, law)
        r = base + roller + s
        worst_pressure = max(worst_pressure, abs(math.degrees(math.atan2(ds, r))))
        denominator = r * r + 2 * ds * ds - r * dds
        if denominator > 1e-9:  # convex part of the pitch curve
            least_curvature = min(least_curvature, (r * r + ds * ds) ** 1.5 / denominator)
        peak = max(peak, abs(dds))
        theta = math.radians(angle)
        # pitch point and the inward normal of the pitch curve
        x, y = r * math.cos(theta), r * math.sin(theta)
        tx, ty = ds * math.cos(theta) - r * math.sin(theta), ds * math.sin(theta) + r * math.cos(theta)
        length = math.hypot(tx, ty)
        profile.append((x - roller * ty / length, y + roller * tx / length))
    warnings = []
    if worst_pressure > 30:
        warnings.append(f"Pressure angle {worst_pressure:.1f} degrees: above 30 degrees the follower tends to jam; "
                        "enlarge the base circle or lengthen the rise.")
    if least_curvature <= roller:
        raise ValueError(f"the cam would be undercut: the pitch curve bends tighter ({least_curvature:.2f} mm) than the "
                         "roller; use a smaller roller or a larger base circle")
    result = {"base_radius": base, "lift": lift, "rise_angle": rise, "dwell_angle": dwell, "fall_angle": fall, "law": law,
              "roller_radius": roller, "maximum_pressure_angle": round(worst_pressure, 2),
              "minimum_curvature_radius": round(least_curvature, 3), "warnings": warnings}
    if speed_rpm is not None:
        omega = _number(speed_rpm, "speed_rpm", 1, 30000) * math.pi / 30
        result["maximum_follower_acceleration_m_s2"] = round(peak * omega ** 2 / 1000, 1)
    return result, profile


def valve_clearance(bore, stroke, rod_length, clearance, valves, law="cycloidal"):
    """Smallest gap between piston crown and each valve over a four stroke cycle (0..720, 0 = firing top dead centre).

    clearance is the gap at top dead centre with the valve closed; each valve opens and closes symmetrically."""
    sizes = crank_dimensions(bore, stroke, rod_length)
    clearance = _number(clearance, "clearance_mm", 0, 100)
    if not isinstance(valves, list) or not valves:
        raise ValueError("valves needs at least one entry {name, opens, closes, lift}")
    result, warnings = [], []
    for number_, valve in enumerate(valves, 1):
        opens = _number(valve.get("opens"), f"valve {number_} opens", -360, 720)
        closes = _number(valve.get("closes"), f"valve {number_} closes", -360, 1080)
        lift = _number(valve.get("lift"), f"valve {number_} lift", 0.1, 100)
        duration = (closes - opens) % 720
        if not 60 <= duration <= 400:
            raise ValueError(f"valve {number_}: the opening lasts {duration:g} crank degrees (60..400)")
        worst = (1e9, 0.0)
        for k in range(1440):
            angle = k / 2
            into = (angle - opens) % 720
            opening = lift_at(into, lift, duration / 2, 0, duration / 2, law)[0] if into <= duration else 0.0
            gap = clearance + piston_drop(angle, sizes["crank_radius"], sizes["rod_length"]) - opening
            if gap < worst[0]:
                worst = (gap, angle)
        name = valve.get("name") or f"valve {number_}"
        result.append({"name": name, "smallest_gap_mm": round(worst[0], 3), "at_crank_angle": worst[1]})
        if worst[0] < 0:
            warnings.append(f"{name} hits the piston at {worst[1]:g} degrees ({-worst[0]:.2f} mm).")
        elif worst[0] < 1.0:
            warnings.append(f"{name}: only {worst[0]:.2f} mm gap at {worst[1]:g} degrees (1 mm is a common minimum).")
    return {"valves": result, "free": all(v["smallest_gap_mm"] > 0 for v in result), "warnings": warnings}
