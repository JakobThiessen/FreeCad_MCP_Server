"""Helical springs (cylindrical, round wire) and O-ring grooves. No FreeCAD import. Lengths mm, forces N.

Springs follow the formulas of EN 13906 with typical strength values of the wire; O-ring grooves follow the usual
rules for squeeze and fill. Both are design estimates: check the maker's data before ordering.
"""

import math

# wire: shear modulus, Young's modulus (N/mm^2) and tensile strength by wire diameter (typical minimum values)
WIRES = {
    "spring_steel_SH": (81500, 206000, ((0.5, 2480), (1, 2230), (2, 1980), (3, 1840), (4, 1740), (5, 1660), (6, 1590),
                                        (8, 1510), (10, 1450), (12, 1390))),
    "stainless_1.4310": (73000, 185000, ((0.5, 2150), (1, 2000), (2, 1750), (3, 1600), (4, 1500), (6, 1350), (8, 1250),
                                         (10, 1200), (12, 1150)))}
# O-ring cord diameters (DIN 3771 / ISO 3601 series)
CORDS = (1.0, 1.5, 1.8, 2.0, 2.5, 2.65, 3.0, 3.55, 4.0, 5.0, 5.3, 7.0)
# squeeze of the cord and groove width / cord diameter
_SEAL = {("radial", False): (0.18, 1.35), ("radial", True): (0.13, 1.30), ("axial", False): (0.23, 1.40)}


def _number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def tensile_strength(material, wire):
    table = WIRES[material][2]
    if not table[0][0] <= wire <= table[-1][0]:
        raise ValueError(f"wire_diameter must be {table[0][0]:g}..{table[-1][0]:g} mm for {material}")
    for (d1, r1), (d2, r2) in zip(table, table[1:]):
        if wire <= d2:
            share = (math.log(wire) - math.log(d1)) / (math.log(d2) - math.log(d1))
            return r1 + share * (r2 - r1)
    return table[-1][1]


def _common(kind, wire_diameter, mean_diameter, active_coils, material):
    if material not in WIRES:
        raise ValueError(f"material must be one of {', '.join(WIRES)}")
    if kind not in ("compression", "extension", "torsion"):
        raise ValueError("kind must be compression, extension or torsion")
    d = _number(wire_diameter, "wire_diameter", 0.5, 12)
    mean = _number(mean_diameter, "mean_diameter", 2, 500)
    n = _number(active_coils, "active_coils", 2, 200)
    index = mean / d
    if index < 3.5 or index > 20:
        raise ValueError(f"mean_diameter / wire_diameter = {index:.1f}; springs are wound with 4..20")
    return d, mean, n, index


def design(kind="compression", wire_diameter=None, mean_diameter=None, active_coils=None, material="spring_steel_SH",
           free_length=None, force1=None, force2=None, initial_tension=None, torque_nm=None, leg_length=None):
    d, mean, n, index = _common(kind, wire_diameter, mean_diameter, active_coils, material)
    shear, young, _ = WIRES[material]
    strength = tensile_strength(material, d)
    warnings = []
    result = {"kind": kind, "wire_diameter": d, "mean_diameter": mean, "outer_diameter": round(mean + d, 4),
              "inner_diameter": round(mean - d, 4), "active_coils": n, "spring_index": round(index, 2), "material": material,
              "tensile_strength_N_mm2": round(strength)}
    if kind == "torsion":
        if force1 is not None or force2 is not None or free_length is not None or initial_tension is not None:
            raise ValueError("a torsion spring takes torque_nm, not forces or lengths")
        rate = young * d ** 4 / (3667 * mean * n)  # Nmm per degree
        correction = (index + 0.07) / (index - 0.75)
        allowed = 0.7 * strength
        result.update(rate_Nm_per_degree=round(rate / 1000, 6), body_length=round((n + 1) * d, 3),
                      leg_length=_number(20 if leg_length is None else leg_length, "leg_length", d, 500),
                      maximum_torque_nm=round(allowed * math.pi * d ** 3 / (32 * correction) / 1000, 4))
        if torque_nm is not None:
            torque = _number(torque_nm, "torque_nm", 0, 1e5)
            stress = 32 * torque * 1000 / (math.pi * d ** 3) * correction
            result.update(angle_degrees=round(torque * 1000 / rate, 2), bending_stress_N_mm2=round(stress, 1),
                          safety=round(allowed / stress, 2) if stress else None)
            if stress > allowed:
                warnings.append(f"Bending stress {stress:.0f} N/mm^2 exceeds the permissible {allowed:.0f}.")
        return dict(result, warnings=warnings)

    if torque_nm is not None or leg_length is not None:
        raise ValueError("torque_nm and leg_length belong to a torsion spring")
    rate = shear * d ** 4 / (8 * mean ** 3 * n)
    correction = (index + 0.5) / (index - 0.75)
    stress_per_force = 8 * mean / (math.pi * d ** 3)
    result.update(rate_N_mm=round(rate, 5))
    forces = [_number(f, "force", 0, 1e6) for f in (force1, force2) if f is not None]
    if kind == "compression":
        if initial_tension is not None:
            raise ValueError("initial_tension belongs to an extension spring")
        total = n + 2
        solid = total * d
        clearance = n * (0.0015 * mean ** 2 / d + 0.1 * d)
        if free_length is None:
            travel = max(forces) / rate if forces else 0.25 * n * d
            free_length = solid + clearance + travel * 1.05
        length = _number(free_length, "free_length", solid + 0.1, 5000)
        travel_to_solid = length - solid
        block_stress = rate * travel_to_solid * stress_per_force
        allowed, allowed_block = 0.5 * strength, 0.56 * strength
        result.update(free_length=round(length, 3), total_coils=total, solid_length=round(solid, 3),
                      force_at_solid=round(rate * travel_to_solid, 2), stress_at_solid_N_mm2=round(block_stress, 1),
                      pitch=round((length - 3 * d) / n, 4), permissible_stress_N_mm2=round(allowed))
        if block_stress > allowed_block:
            warnings.append(f"Pressed solid the stress is {block_stress:.0f} N/mm^2 (permissible {allowed_block:.0f}): "
                            "shorten the free length.")
        if length / mean > 5.2:
            warnings.append("The spring may buckle (free length / mean diameter above 5.2): guide it on a mandrel or in a bore.")
    else:
        tension = _number(0.0 if initial_tension is None else initial_tension, "initial_tension", 0, 1e5)
        body = (n + 1) * d
        length = body + 2 * (mean - d) if free_length is None else _number(free_length, "free_length", body, 5000)
        allowed = 0.45 * strength
        result.update(free_length=round(length, 3), body_length=round(body, 3), initial_tension=tension,
                      permissible_stress_N_mm2=round(allowed))
    points = []
    for force in forces:
        stretch = force / rate if kind == "compression" else max(0.0, force - result["initial_tension"]) / rate
        stress = force * stress_per_force * correction
        point = {"force_N": force, "travel": round(stretch, 3), "stress_N_mm2": round(stress, 1),
                 "length": round(result["free_length"] + (-stretch if kind == "compression" else stretch), 3),
                 "safety": round(result["permissible_stress_N_mm2"] / stress, 2) if stress else None}
        points.append(point)
        if stress > result["permissible_stress_N_mm2"]:
            warnings.append(f"At {force:g} N the stress is {stress:.0f} N/mm^2, permissible "
                            f"{result['permissible_stress_N_mm2']}.")
        if kind == "compression" and stretch > result["free_length"] - result["solid_length"] - clearance + 1e-9:
            warnings.append(f"At {force:g} N the coils come closer than the minimum clearance or touch.")
    result.update(load_points=points, warnings=warnings)
    return result


def seal(cord_diameter, arrangement, diameter, dynamic=False):
    """Groove for an O-ring. arrangement: shaft (groove in a shaft or piston of this diameter), bore (groove in a bore of
    this diameter) or face (ring groove in a flat face, mean diameter)."""
    cord = _number(cord_diameter, "cord_diameter", 1, 7)
    if not any(abs(cord - c) < 1e-6 for c in CORDS):
        raise ValueError(f"cord_diameter must be one of {', '.join(f'{c:g}' for c in CORDS)}")
    if arrangement not in ("shaft", "bore", "face"):
        raise ValueError("arrangement must be shaft, bore or face")
    size = _number(diameter, "diameter", 3, 2000)
    if arrangement == "face" and dynamic:
        raise ValueError("a face seal is static")
    squeeze, width_factor = _SEAL[("axial" if arrangement == "face" else "radial", bool(dynamic))]
    depth, width = round(cord * (1 - squeeze), 2), round(cord * width_factor, 2)
    result = {"cord_diameter": cord, "arrangement": arrangement, "dynamic": bool(dynamic), "groove_depth": depth,
              "groove_width": width, "squeeze_percent": round(100 * (cord - depth) / cord, 1),
              "fill_percent": round(100 * math.pi * cord ** 2 / 4 / (width * depth), 1), "corner_radius": round(0.15 * cord, 2)}
    warnings = []
    if arrangement == "shaft":
        groove = size - 2 * depth
        inner = groove / 1.02  # stretched by about 2 percent
        if groove <= 2 * cord:
            raise ValueError("the diameter is too small for this cord")
        result.update(groove_diameter=round(groove, 3), ring_inner_diameter=round(inner, 2))
    elif arrangement == "bore":
        groove = size + 2 * depth
        result.update(groove_diameter=round(groove, 3), ring_inner_diameter=round(groove * 1.01 - 2 * cord, 2))
    else:
        if size - width <= 2 * cord:
            raise ValueError("the diameter is too small for this cord")
        result.update(groove_inner_diameter=round(size - width, 3), groove_outer_diameter=round(size + width, 3),
                      ring_inner_diameter=round(size - cord, 2))
    result["ring"] = f"{result['ring_inner_diameter']:g} x {cord:g}"
    result["warnings"] = warnings
    result["note"] = "Rounded to the calculated size; pick the next standard O-ring and check the maker's groove table."
    return result
