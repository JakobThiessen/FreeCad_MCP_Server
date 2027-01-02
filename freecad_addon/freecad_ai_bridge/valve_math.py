"""Seat and ball valves: flow area, Kv and closing spring. No FreeCAD import. Lengths mm, pressure bar.

The flow values are orifice estimates with a fixed discharge coefficient for water; a real valve is measured.
"""

import math

from freecad_ai_bridge import spring_math

SIZES = (6, 8, 10, 15, 20, 25, 32, 40, 50)
# Kv in m^3/h per mm^2 of free area for water at 1 bar: sqrt(2 * 1e5 / 1000) * 3600 * 1e-6
_KV_PER_MM2 = math.sqrt(200) * 3600e-6
_CD_POPPET = 0.7
_ZETA_BALL = 0.1


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def dimensions(dn):
    """The modelled proportions of a poppet valve of a nominal size."""
    seat_width = round(0.1 * dn + 0.4, 2)
    stem = round(max(4.0, 0.3 * dn), 2)
    inlet = round(1.2 * dn + 8, 2)
    chamber = round(0.95 * dn + 5, 2)
    top = round(inlet + 2.4 * dn + 16, 2)
    return {"seat_diameter": float(dn), "seat_width": seat_width, "stem_diameter": stem, "seat_height": inlet,
            "chamber_radius": chamber, "body_radius": round(chamber + 0.25 * dn + 4, 2), "body_height": top,
            "outlet_height": round(inlet + 0.75 * dn + 3, 2), "cap_depth": round(0.4 * dn + 4, 2),
            "disc_height": round(0.25 * dn + 1, 2), "maximum_lift": round(dn / 4 + 0.5, 3)}


def free_area(kind, dn, opening):
    """Free flow area in mm^2 at an opening of 0..1 (lift of the poppet or turn of the ball)."""
    bore = math.pi * dn ** 2 / 4
    if opening <= 0:
        return 0.0
    if kind == "poppet":
        lift = opening * dimensions(dn)["maximum_lift"]
        curtain = math.pi * dn * lift * math.sin(math.radians(45))
        return min(curtain, bore)
    # ball: overlap of the round bore in the ball with the round seat as the ball turns
    r, ball = dn / 2, ball_radius(dn)
    shift = ball * math.sin(math.radians(90 * (1 - opening)))
    if shift >= 2 * r:
        return 0.0
    return 2 * r * r * math.acos(shift / (2 * r)) - shift / 2 * math.sqrt(4 * r * r - shift * shift)


def ball_radius(dn):
    return round(0.9 * dn + 2, 2)


def kv_value(kind, dn, opening):
    area = free_area(kind, dn, opening)
    if kind == "poppet":
        return _CD_POPPET * area * _KV_PER_MM2
    return area * _KV_PER_MM2 / math.sqrt(_ZETA_BALL)


def design(kind="poppet", dn=None, opening=1.0, pressure_drop=None, density=1000.0, closing_pressure=None,
           flow_m3h=None):
    if kind not in ("poppet", "ball"):
        raise ValueError("kind must be poppet or ball")
    if dn not in SIZES:
        raise ValueError(f"dn must be one of {', '.join(str(s) for s in SIZES)}")
    opening = _number(opening, "opening", 0, 1)
    density = _number(density, "density", 100, 5000)
    kv = kv_value(kind, dn, opening)
    result = {"kind": kind, "dn": dn, "opening": opening, "free_area_mm2": round(free_area(kind, dn, opening), 2),
              "kv_m3_h": round(kv, 3), "warnings": []}
    if pressure_drop is not None:
        drop = _number(pressure_drop, "pressure_drop", 0, 1000)
        result["flow_m3_h"] = round(kv * math.sqrt(drop * 1000 / density), 3)
    if flow_m3h is not None:
        flow = _number(flow_m3h, "flow_m3h", 0, 1e5)
        result["pressure_drop_bar"] = round((flow / kv) ** 2 * density / 1000, 4) if kv > 0 else None
    if kind == "ball":
        if closing_pressure is not None:
            raise ValueError("closing_pressure belongs to a poppet valve with its spring")
        return result
    sizes = dimensions(dn)
    result.update(maximum_lift=sizes["maximum_lift"])
    if closing_pressure is not None:
        pressure = _number(closing_pressure, "closing_pressure", 0.01, 400)
        force = pressure * 0.1 * math.pi * dn ** 2 / 4  # bar -> N/mm^2, on the seat diameter
        result["closing_force_N"] = round(force, 1)
        spring = _spring_for(sizes, force)
        if spring:
            result["spring"] = spring
        else:
            result["warnings"].append("No wire spring fits the chamber for this force: lower the pressure or use disc springs.")
    return result


def spring_space(sizes):
    """Length the closed valve leaves for the spring, from the poppet disc to the cap."""
    return sizes["body_height"] - sizes["cap_depth"] - sizes["seat_height"] - sizes["disc_height"]


def _spring_for(sizes, force):
    """The thinnest wire whose spring holds the force when installed and still allows the full lift."""
    mean_limit = 2 * sizes["chamber_radius"] - 1.0
    space, lift = spring_space(sizes), sizes["maximum_lift"]
    for wire in (0.5, 0.8, 1.0, 1.25, 1.6, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0, 10.0):
        mean = min(mean_limit - wire, sizes["stem_diameter"] + 1.0 + wire + 0.5 * (mean_limit - sizes["stem_diameter"] - wire))
        if mean / wire < 4 or mean / wire > 16:
            continue
        for coils in (4.0, 5.0, 6.0, 8.0, 3.0):
            rate = 81500 * wire ** 4 / (8 * mean ** 3 * coils)
            free = space + force / rate
            solid = (coils + 2) * wire
            if space - lift < solid + coils * (0.0015 * mean ** 2 / wire + 0.1 * wire) or free / mean > 5.2:
                continue
            check = spring_math.design("compression", wire, mean, coils, "spring_steel_SH", round(free, 2), force,
                                       force + rate * lift)
            if not check["warnings"]:
                return {"wire_diameter": wire, "mean_diameter": round(mean, 3), "active_coils": coils,
                        "free_length": round(free, 2), "installed_length": round(space, 2),
                        "rate_N_mm": check["rate_N_mm"]}
    return None
