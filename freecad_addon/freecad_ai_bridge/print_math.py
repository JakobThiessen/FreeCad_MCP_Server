"""Printer profiles and feature sizes for 3D printing. No FreeCAD import. Lengths mm.

Starting values for a typical desktop machine; clearances only become right after printing a calibration piece.
"""

import math

# clearance is per side; hole_allowance is added to the diameter of holes; strain is the usable bending strain of a snap hook
BASE = {"build": [220.0, 220.0, 250.0], "nozzle": 0.4, "layer": 0.2, "max_overhang": 45.0, "max_bridge": 10.0,
        "press": 0.05, "slide": 0.2, "loose": 0.35, "hole_allowance": 0.2, "shrink_percent": 0.3, "strain": 0.02}
PROFILES = {
    "fdm_pla": {},
    "fdm_petg": {"shrink_percent": 0.5, "slide": 0.25, "loose": 0.4, "strain": 0.04},
    "fdm_abs": {"shrink_percent": 0.8, "max_bridge": 6.0, "strain": 0.05},
    "resin": {"build": [140.0, 80.0, 160.0], "nozzle": 0.05, "layer": 0.05, "max_overhang": 30.0, "max_bridge": 3.0,
              "press": 0.02, "slide": 0.1, "loose": 0.2, "hole_allowance": 0.1, "shrink_percent": 0.5, "strain": 0.015},
}
LIMITS = {"nozzle": (0.02, 2), "layer": (0.01, 1), "max_overhang": (10, 80), "max_bridge": (0, 100), "press": (-0.3, 1),
          "slide": (0, 1), "loose": (0, 2), "hole_allowance": (-0.5, 1), "shrink_percent": (0, 5), "strain": (0.002, 0.2)}

# heat set insert: hole diameter, depth
INSERTS = {"M2": (3.2, 4.0), "M2.5": (4.0, 5.0), "M3": (4.0, 6.0), "M4": (5.6, 8.0), "M5": (6.4, 9.5), "M6": (8.0, 12.0),
           "M8": (9.7, 13.0)}
# hexagon nut: width across flats, height, screw clearance hole
NUTS = {"M2": (4.0, 1.6, 2.4), "M2.5": (5.0, 2.0, 2.9), "M3": (5.5, 2.4, 3.4), "M4": (7.0, 3.2, 4.5), "M5": (8.0, 4.0, 5.5),
        "M6": (10.0, 5.0, 6.6), "M8": (13.0, 6.5, 9.0)}


def profile(name="fdm_pla", overrides=None):
    if name not in PROFILES:
        raise ValueError(f"profile must be one of {', '.join(PROFILES)}")
    result = dict(BASE, **PROFILES[name])
    result["build"] = list(result["build"])
    for key, value in (overrides or {}).items():
        if value is None:
            continue
        if key == "build":
            if len(value) != 3 or not all(20 <= v <= 2000 for v in value):
                raise ValueError("build is [x, y, z] with 20..2000 mm")
            result[key] = [float(v) for v in value]
            continue
        if key not in LIMITS:
            raise ValueError(f"unknown profile value '{key}'")
        low, high = LIMITS[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{key} must be within {low}..{high}")
        result[key] = float(value)
    result["name"] = name
    result["min_wall"] = round(2 * result["nozzle"], 3)
    return result


def snap_strain(length, thickness, deflection):
    """Largest bending strain of a cantilever snap hook with constant cross section."""
    return 1.5 * thickness * deflection / length ** 2
