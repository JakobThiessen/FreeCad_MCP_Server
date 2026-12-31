"""FEM (stage 15): runtime probe (15a), analysis setup (15b), Gmsh mesh (15c), CalculiX solve job and results (15d/15e).

The probe reports whether the FEM workbench, CalculiX (ccx) and Gmsh are usable. Everything is imported lazily so
FreeCAD without FEM keeps loading the bridge unchanged. Probe results are cached for the process lifetime.
15b builds and edits analysis objects. 15c runs Gmsh as an external process in its own temp directory (removed afterwards,
with timeout and an element limit). 15d starts ccx as a non-blocking external process (own temp directory, 600 s watchdog,
cancellable) and loads the results into the analysis when the job is polled; 15e reads results. Results are solver
observations, never a strength approval.
Units: lengths mm, forces N, pressures/stiffness MPa, density kg/m^3. Quantities are always passed with a unit
string, never as a bare number (a bare Force value would be read as mN).
"""
from __future__ import annotations

import atexit
import hashlib
import inspect
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference

OPERATIONS = ("fem_create_analysis", "fem_set_material", "fem_add_constraint", "fem_edit_constraint", "fem_inspect",
              "fem_create_mesh", "fem_mesh_info", "fem_check", "fem_solve", "fem_solve_status", "fem_cancel_solve",
              "fem_get_results", "fem_show_results")
CONSTRAINT_KINDS = ("fixed", "force", "pressure", "gravity", "temperature", "heat_flux", "convection", "contact")
THERMAL_KINDS = ("temperature", "heat_flux", "convection")
ANALYSIS_TYPES = ("static", "frequency", "buckling", "thermomech")
_ZERO_C = 273.15
MAX_ANALYSES = 16
MAX_CONSTRAINTS = 64
MAX_REFERENCES = 256
MAX_MESH_ELEMENTS = 500_000      # F2: refused before the run (estimate) and after it (actual count)
MESH_TIMEOUT_S = 600             # F2: Gmsh is killed after this
MAX_QUALITY_SAMPLES = 100_000    # element-quality statistics are sampled beyond this
_TET_VOLUME_FACTOR = 0.1179      # volume of a regular tetrahedron with edge 1 (1 / (6 sqrt 2)), for the element estimate
_MATERIAL_PRESETS = {"steel": ("Steel", 210000.0, 0.3, 7850.0), "aluminium": ("Aluminium", 70000.0, 0.33, 2700.0)}
# thermal conductivity W/(m K), expansion um/(m K), specific heat J/(kg K); typical room temperature values
_THERMAL_PRESETS = {"steel": (50.0, 12.0, 470.0), "aluminium": (167.0, 23.4, 900.0)}
_TYPE_KINDS = {"Fem::ConstraintFixed": "fixed", "Fem::ConstraintForce": "force", "Fem::ConstraintPressure": "pressure",
               "Fem::ConstraintSelfWeight": "gravity",
               "Fem::ConstraintTemperature": "temperature", "Fem::ConstraintContact": "contact"}
_DEFAULT_NAMES = {"contact": "Contact", "fixed": "Fixed", "force": "Force", "pressure": "Pressure", "gravity": "SelfWeight",
                  "temperature": "Temperature", "heat_flux": "HeatFlux", "convection": "Convection"}
# Contact penalty, verified with tests/stagef_fem_contact.py: stiffness = factor * E / element size; tension at large clearance
# in proportion to the nominal contact pressure, so an open contact carries next to nothing at any load. CalculiX' own defaults
# keep touching faces glued, and its surface-to-surface contact type gave results that violate equilibrium.
CONTACT_STIFFNESS_FACTOR = 0.1
CONTACT_TENSION_RATIO = 0.05           # of applied force / touching area
CONTACT_CLEARANCE = 1e-4               # CalculiX c0 of the linear pressure-overclosure
CONTACT_EQUILIBRIUM_TOLERANCE = 0.02   # reaction sum against applied load; a result beyond it is rejected
_DISCLAIMER = "Setup only: no mesh or solver result; no strength statement."

_CACHE: dict | None = None
_PROBE_TIMEOUT_S = 10
_GMSH_PREF = "User parameter:BaseApp/Preferences/Mod/Fem/Gmsh"


def _run_version(path: str, args: list[str], pattern: str) -> str | None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        done = subprocess.run([path, *args], input="", capture_output=True, text=True, timeout=_PROBE_TIMEOUT_S,
                              creationflags=flags, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(pattern, (done.stdout or "") + (done.stderr or ""))
    return match.group(1) if match else None


def _bin_dir() -> str:
    home = getattr(FreeCAD, "getHomePath", lambda: "")()
    return os.path.join(home, "bin") if home else ""


def _find_ccx() -> str | None:
    try:
        import femsolver.settings as settings
        configured = settings.get_binary("Calculix")
    except Exception:  # noqa: BLE001 - probe must never raise
        configured = None
    candidates = [configured] if configured else []
    candidates += [os.path.join(_bin_dir(), "ccx.exe"), os.path.join(_bin_dir(), "ccx"), shutil.which("ccx")]
    for candidate in candidates:
        if not candidate:
            continue
        resolved = candidate if os.path.isabs(candidate) else os.path.join(_bin_dir(), candidate)
        if os.path.isfile(resolved):
            return os.path.abspath(resolved)
    return None


def _find_gmsh() -> str | None:
    try:
        configured = FreeCAD.ParamGet(_GMSH_PREF).GetString("gmshBinaryPath", "")
    except Exception:  # noqa: BLE001 - probe must never raise
        configured = ""
    candidates = [configured, os.path.join(_bin_dir(), "gmsh.exe"), os.path.join(_bin_dir(), "gmsh"), shutil.which("gmsh")]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return None


def _probe_runtime(refresh: bool = False) -> dict:
    """Structured availability report; missing parts are reported, never raised."""
    global _CACHE
    if _CACHE is not None and not refresh:
        return _CACHE
    problems: list[str] = []
    try:
        import Fem  # noqa: F401
        import ObjectsFem  # noqa: F401
        fem_module = True
    except ImportError as exc:
        fem_module = False
        problems.append(f"FEM workbench modules not importable: {exc}")
    ccx_path, gmsh_path = _find_ccx(), _find_gmsh()
    ccx_version = _run_version(ccx_path, ["-v"], r"Version\s+([\d.]+)") if ccx_path else None
    gmsh_version = _run_version(gmsh_path, ["--version"], r"(\d+\.\d+\.\d+)") if gmsh_path else None
    if not ccx_path:
        problems.append("CalculiX (ccx) not found")
    if not gmsh_path:
        problems.append("Gmsh not found")
    _CACHE = {
        "stage": "15e",
        "status": "analysis_mesh_solve_results",
        "host_toolset": "fem (opt-in: FREECAD_MCP_TOOLSETS=all,fem)",
        "operations": list(OPERATIONS),
        "usable": fem_module and bool(ccx_path) and bool(gmsh_path),
        "fem_module": fem_module,
        "ccx": {"path": ccx_path, "version": ccx_version},
        "gmsh": {"path": gmsh_path, "version": gmsh_version},
        "problems": problems,
    }
    return _CACHE


# --- 15b: analysis setup -----------------------------------------------------------------------------------------


def _fem():
    try:
        import Fem  # noqa: F401
        import ObjectsFem
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"The FEM workbench is not available in this FreeCAD: {error}") from error
    return ObjectsFem


def _number(value, label, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise BridgeError("invalid_arguments", f"{label} must be a finite number between {low:g} and {high:g}")
    return float(value)


def _positive(value, label, high):
    value = _number(value, label, 0.0, high)
    if value <= 0.0:
        raise BridgeError("invalid_arguments", f"{label} must be greater than 0")
    return value


def _label(value, default):
    if value is None:
        return default
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise BridgeError("invalid_arguments", "name requires 1..128 characters")
    return value


def _kind(obj):
    if obj.TypeId == "Fem::FemAnalysis":
        return "analysis"
    if obj.TypeId == "Fem::FemSolverObjectPython":
        return "solver"
    if getattr(getattr(obj, "Proxy", None), "Type", None) == "Fem::FemMeshGmsh":  # TypeId Fem::FemMeshShapeBaseObjectPython
        return "mesh"
    if obj.TypeId == "App::MaterialObjectPython":
        return "material"
    if getattr(getattr(obj, "Proxy", None), "Type", None) == "Fem::MaterialMechanicalNonlinear":
        return "plasticity"
    if obj.TypeId == "Fem::ConstraintHeatflux":
        return "convection" if str(obj.ConstraintType) == "Convection" else "heat_flux"
    if obj.TypeId == "Fem::ConstraintPython":  # self-weight is a Python feature; its identity is the proxy type
        return _TYPE_KINDS.get(getattr(getattr(obj, "Proxy", None), "Type", None))
    return _TYPE_KINDS.get(obj.TypeId)


def _analysis(doc_name, name):
    obj = _object(doc_name, name)
    if _kind(obj) != "analysis":
        raise BridgeError("invalid_arguments", f"'{name}' is not a FEM analysis", [_reference(obj)])
    return obj


def _members(analysis, kind):
    return [member for member in analysis.Group if _kind(member) == kind]


def _constraint(doc_name, name):
    obj = _object(doc_name, name)
    kind = _kind(obj)
    if kind not in CONSTRAINT_KINDS:
        raise BridgeError("invalid_arguments", f"'{name}' is not a FEM constraint", [_reference(obj)])
    return obj, kind


def _face_references(doc_name, selections):
    """Revision-checked face selections of one solid object; returns (object, [subelement names])."""
    from freecad_ai_bridge.geometry_ops import _selection_names, _shape

    if not isinstance(selections, list) or not 1 <= len(selections) <= MAX_REFERENCES:
        raise BridgeError("invalid_arguments", f"references requires 1..{MAX_REFERENCES} face selections")
    first = selections[0]
    obj_name = first.get("object") if isinstance(first, dict) else None
    names = _selection_names(doc_name, obj_name, selections, "face")
    if len(set(names)) != len(names):
        raise BridgeError("invalid_arguments", "references must not contain duplicate faces", [{"document": doc_name, "object": obj_name}])
    _doc, obj, shape = _shape(doc_name, obj_name)
    if not shape.Solids:
        raise BridgeError("invalid_reference", "FEM references must lie on a solid", [_reference(obj)])
    return obj, names


def _direction(doc_name, selection):
    """A straight edge or planar face (revision-checked) that defines the load direction."""
    from freecad_ai_bridge.geometry_ops import _resolve

    doc, obj, element, kind = _resolve(selection)
    if doc.Name != doc_name:
        raise BridgeError("invalid_reference", "Direction selection belongs to a different document", [_reference(obj)])
    if kind == "edge":
        straight = type(element.Curve).__name__ in ("Line", "LineSegment")
    elif kind == "face":
        straight = type(element.Surface).__name__ == "Plane"
    else:
        straight = False
    if not straight:
        raise BridgeError("invalid_reference", "Direction must be a straight edge or a planar face", [_reference(obj)])
    return obj, selection["subelement"]


def _constraint_values(obj, kind):
    values = {}
    if kind == "force":
        values["force_n"] = float(obj.Force.getValueAs("N"))
        values["reversed"] = bool(obj.Reversed)
        direction = obj.Direction
        values["direction"] = {"object": direction[0].Name, "subelements": list(direction[1])} if direction and direction[0] else None
        values["direction_vector"] = [float(c) for c in obj.DirectionVector]
    elif kind == "pressure":
        values["pressure_mpa"] = float(obj.Pressure.getValueAs("MPa"))
        values["reversed"] = bool(obj.Reversed)
    elif kind == "gravity":
        values["acceleration_m_s2"] = float(obj.GravityAcceleration.getValueAs("m/s^2"))
        values["gravity_direction"] = [float(c) for c in obj.GravityDirection]
    elif kind == "temperature":
        values["temperature_c"] = round(float(obj.Temperature.getValueAs("K")) - _ZERO_C, 6)
    elif kind == "heat_flux":
        values["heat_flux_w_m2"] = float(getattr(obj, _flux_property(obj)).getValueAs("W/m^2"))
    elif kind == "contact":
        values["friction_coefficient"] = float(obj.FrictionCoefficient) if obj.Friction else 0.0
        stiffness = float(obj.Slope.getValueAs("MPa/mm")) if "McpStiffness" in obj.PropertiesList and obj.McpStiffness else None
        values["contact_stiffness_mpa_per_mm"] = float(f"{stiffness:.9g}") if stiffness else None   # None: from E and element size
    elif kind == "convection":
        values["film_coefficient_w_m2k"] = float(obj.FilmCoef.getValueAs("W/m^2/K"))
        values["ambient_temperature_c"] = round(float(obj.AmbientTemp.getValueAs("K")) - _ZERO_C, 6)
    return values


def _flux_property(obj):
    return "DFlux" if "DFlux" in obj.PropertiesList else "DistributedHeatFlux"   # FreeCAD 1.1 / 26.x


def _initial_temperature(analysis):
    """Stress-free start temperature of a thermomech analysis in degC, or None."""
    for member in analysis.Group:
        if member.TypeId == "Fem::ConstraintInitialTemperature":
            name = "initialTemperature" if "initialTemperature" in member.PropertiesList else "InitialTemperature"
            return round(float(getattr(member, name).getValueAs("K")) - _ZERO_C, 6)
    return None


def _nonlinear(solver):
    value = solver.GeometricalNonlinearity   # enum on FreeCAD 1.1, bool on 26.x
    return value if isinstance(value, bool) else str(value) == "nonlinear"


def _constraint_summary(obj, kind):
    references = [{"object": item[0].Name, "subelements": list(item[1])} for item in obj.References] if kind != "gravity" else []
    return {"reference": _reference(obj), "label": obj.Label, "kind": kind, "references": references,
            **_constraint_values(obj, kind)}


def _material_values(obj):
    card = dict(obj.Material)

    def quantity(key, unit):
        # unit conversion through FreeCAD base units adds float noise (7850.000000000001); report 9 significant digits
        return float(f"{float(FreeCAD.Units.Quantity(card[key]).getValueAs(unit)):.9g}") if key in card else None

    curve = _yield_curve(obj)
    parts = [ref.McpBondedParts[int(sub[len("Solid"):]) - 1] for ref, subs in obj.References for sub in subs
             if "McpBondedParts" in ref.PropertiesList]
    return {**({"parts": parts} if parts else {}), **({"yield_curve": curve} if curve else {}), "reference": _reference(obj), "label": obj.Label, "name": card.get("Name"),
            "youngs_modulus_mpa": quantity("YoungsModulus", "MPa"), "poisson_ratio": float(card["PoissonRatio"]) if "PoissonRatio" in card else None,
            "density_kg_m3": quantity("Density", "kg/m^3"),
            "thermal_conductivity_w_mk": quantity("ThermalConductivity", "W/m/K"),
            "expansion_coefficient_um_mk": quantity("ThermalExpansionCoefficient", "um/m/K"),
            "specific_heat_j_kgk": quantity("SpecificHeat", "J/kg/K")}


def _plasticity(material):
    """The plasticity object of a material: a link on the material (26.x) or a link to it (1.1)."""
    linked = getattr(material, "Nonlinear", None)
    return linked or next((item for item in material.InList if _kind(item) == "plasticity"), None)


def _yield_curve(material):
    plasticity = _plasticity(material)
    if plasticity is None:
        return None
    return [[float(part) for part in str(point).split(",")] for point in plasticity.YieldPoints]


def _check_yield_curve(points):
    if not isinstance(points, list) or len(points) > 20 or any(not isinstance(item, (list, tuple)) or len(item) != 2 for item in points):
        raise BridgeError("invalid_arguments", "yield_curve is a list of up to 20 [stress_mpa, plastic_strain] pairs")
    values = [(_positive(item[0], "yield_curve stress", 1e6), _number(item[1], "yield_curve plastic strain", 0.0, 10.0)) for item in points]
    if values and values[0][1] != 0.0:
        raise BridgeError("invalid_arguments", "The first yield_curve point is the yield strength at plastic strain 0")
    if any(b[0] < a[0] or b[1] <= a[1] for a, b in zip(values, values[1:])):
        raise BridgeError("invalid_arguments", "yield_curve needs increasing plastic strains and stresses that do not fall")
    return values


def _set_plasticity(objects_fem, analysis, material, points):
    plasticity = _plasticity(material)
    if not points:
        if plasticity is not None:
            if "Nonlinear" in material.PropertiesList:
                material.Nonlinear = None
            material.Document.removeObject(plasticity.Name)
    else:
        if plasticity is None:
            plasticity = objects_fem.makeMaterialMechanicalNonlinear(material.Document, material, "Plasticity")
            analysis.addObject(plasticity)
        plasticity.MaterialModelNonlinearity = "isotropic hardening"
        plasticity.YieldPoints = [f"{stress!r}, {strain!r}" for stress, strain in points]


def _sync_solver(analysis):
    """Material nonlinearity and load increments of the solver follow the materials of the analysis."""
    plastic = any(_plasticity(item) is not None for item in _members(analysis, "material"))
    for solver in _members(analysis, "solver"):
        boolean = isinstance(solver.MaterialNonlinearity, bool)   # enum on FreeCAD 1.1, bool on 26.x
        solver.MaterialNonlinearity = plastic if boolean else ("nonlinear" if plastic else "linear")
        if getattr(solver, "ThermoMechSteadyState", True) or str(solver.AnalysisType) != "thermomech":
            solver.TimeInitialIncrement = "0.1 s" if plastic else "1 s"
            solver.TimeMaximumIncrement = "0.2 s" if plastic else "1 s"


def _default_material(analysis):
    return next((item for item in _members(analysis, "material") if not item.References), None)


def _material_solids(material):
    """Indices (0-based) of the solids a per-part material covers."""
    return sorted(int(sub[len("Solid"):]) - 1 for _obj, subs in material.References for sub in subs if sub.startswith("Solid"))


def _bonded_shape(analysis):
    mesh = _mesh_object(analysis)
    shape = mesh.Shape if mesh is not None else None
    return shape if shape is not None and "McpBondedParts" in shape.PropertiesList else None


def _is_separate(shape_obj):
    """True for a multi-part shape whose parts keep their own nodes (contact), False for bonded or single shapes."""
    return shape_obj is not None and "McpSeparateParts" in shape_obj.PropertiesList


def _contact_shape(analysis):
    shape = _bonded_shape(analysis)
    return shape if _is_separate(shape) else None


def _solid_of_face(shape, name):
    face = shape.getElement(name)
    owners = [index for index, solid in enumerate(shape.Solids) if any(face.isSame(other) for other in solid.Faces)]
    return owners[0] if len(owners) == 1 else None


def _touching(first, second):
    """True when two planar faces lie in one plane, face each other and share an area."""
    if type(first.Surface).__name__ != "Plane" or type(second.Surface).__name__ != "Plane":
        return False
    normal, other = first.normalAt(0, 0), second.normalAt(0, 0)
    if normal.dot(other) > -1 + 1e-9 or abs((second.CenterOfMass - first.CenterOfMass).dot(normal)) > 1e-6:
        return False
    return first.common(second).Area > 1e-6 * min(first.Area, second.Area)


def _interfaces(shape):
    """Pairs of face names of different solids that touch over an area."""
    owners = {f"Face{i + 1}": _solid_of_face(shape, f"Face{i + 1}") for i in range(len(shape.Faces))}
    boxes = {name: shape.getElement(name).BoundBox for name in owners}
    for box in boxes.values():
        box.enlarge(1e-6)
    names = list(owners)
    return [(a, b) for i, a in enumerate(names) for b in names[i + 1:]
            if owners[a] != owners[b] and boxes[a].intersect(boxes[b]) and _touching(shape.getElement(a), shape.getElement(b))]


def _analysis_type(analysis):
    solvers = _members(analysis, "solver")
    return str(solvers[0].AnalysisType) if solvers else "static"


def _transient(analysis):
    """{duration_s, time_step_s} of a transient heat analysis, else None."""
    solvers = _members(analysis, "solver")
    if not solvers or str(solvers[0].AnalysisType) != "thermomech" or solvers[0].ThermoMechSteadyState:
        return None
    return {"duration_s": float(solvers[0].TimePeriod.getValueAs("s")),
            "time_step_s": float(solvers[0].TimeMaximumIncrement.getValueAs("s"))}


def create_analysis(doc_name: str, name: str = "Analysis", analysis_type: str = "static", mode_count: int = None,
                    nonlinear_geometry: bool = False, initial_temperature_c: float = None, duration_s: float = None,
                    time_step_s: float = None) -> dict:
    """Create a FEM analysis with a CalculiX (ccxtools) solver: static (optionally large deflection), natural frequencies, linear
    buckling or stationary heat conduction with thermal stress (thermomech)."""
    if analysis_type not in ANALYSIS_TYPES:
        raise BridgeError("invalid_arguments", f"analysis_type must be one of {list(ANALYSIS_TYPES)}")
    if nonlinear_geometry and analysis_type not in ("static", "thermomech"):
        raise BridgeError("invalid_arguments", "nonlinear_geometry applies to static and thermomech analyses")
    if initial_temperature_c is not None:
        if analysis_type != "thermomech":
            raise BridgeError("invalid_arguments", "initial_temperature_c applies to thermomech analyses")
        initial_temperature_c = _number(initial_temperature_c, "initial_temperature_c", -_ZERO_C, 5000.0)
    if (duration_s is None) != (time_step_s is None):
        raise BridgeError("invalid_arguments", "Give duration_s and time_step_s together (transient) or neither (stationary)")
    if duration_s is not None:
        if analysis_type != "thermomech":
            raise BridgeError("invalid_arguments", "duration_s applies to thermomech analyses")
        duration_s = _positive(duration_s, "duration_s", 1e7)
        time_step_s = _positive(time_step_s, "time_step_s", 1e7)
        steps = duration_s / time_step_s
        if not 1 - 1e-9 <= steps <= MAX_TIME_STEPS + 1e-9 or abs(steps - round(steps)) > 1e-6:
            raise BridgeError("invalid_arguments", f"duration_s must be 1..{MAX_TIME_STEPS} whole steps of time_step_s")
    if mode_count is not None:
        if analysis_type not in ("frequency", "buckling") or isinstance(mode_count, bool) or not isinstance(mode_count, int) or not 1 <= mode_count <= 50:
            raise BridgeError("invalid_arguments", "mode_count is 1..50 and only used by frequency and buckling")
    objects_fem = _fem()
    document = _document(doc_name)
    label = _label(name, "Analysis")
    if sum(1 for obj in document.Objects if obj.TypeId == "Fem::FemAnalysis") >= MAX_ANALYSES:
        raise BridgeError("limit_exceeded", f"At most {MAX_ANALYSES} analyses per document")
    analysis = objects_fem.makeAnalysis(document, "Analysis")
    analysis.Label = label
    solver = objects_fem.makeSolverCalculiXCcxTools(document, "Solver")
    analysis.addObject(solver)
    solver.AnalysisType = analysis_type
    if analysis_type == "frequency":
        solver.EigenmodesCount = mode_count or 6
    elif analysis_type == "buckling":
        solver.BucklingFactors = mode_count or 3
    if nonlinear_geometry:
        solver.GeometricalNonlinearity = True if isinstance(solver.GeometricalNonlinearity, bool) else "nonlinear"
    if analysis_type == "thermomech":
        solver.ThermoMechSteadyState = duration_s is None
        solver.ThermoMechType = "coupled"
        if duration_s is not None:   # fixed increments: one result per time step
            solver.AutomaticIncrementation = False
            solver.TimePeriod = f"{duration_s!r} s"
            solver.TimeInitialIncrement = f"{time_step_s!r} s"
            solver.TimeMaximumIncrement = f"{time_step_s!r} s"
            solver.TimeMinimumIncrement = f"{min(1e-5, time_step_s)!r} s"
        initial = objects_fem.makeConstraintInitialTemperature(document, "InitialTemperature")
        analysis.addObject(initial)
        name_ = "initialTemperature" if "initialTemperature" in initial.PropertiesList else "InitialTemperature"
        start = 20.0 if initial_temperature_c is None else initial_temperature_c
        setattr(initial, name_, f"{start + _ZERO_C!r} K")
    return {"transient": _transient(analysis), "nonlinear_geometry": _nonlinear(solver), "initial_temperature_c": _initial_temperature(analysis),
            "reference": _reference(analysis), "label": analysis.Label, "solver": _reference(solver),
            "analysis_type": str(solver.AnalysisType), "warnings": [_DISCLAIMER]}


def set_material(doc_name: str, analysis_name: str, preset: str = None, youngs_modulus_mpa: float = None,
                 poisson_ratio: float = None, density_kg_m3: float = None, name: str = None,
                 thermal_conductivity_w_mk: float = None, expansion_coefficient_um_mk: float = None,
                 specific_heat_j_kgk: float = None, yield_curve: list = None, parts: list = None) -> dict:
    """Set the single solid material of an analysis from a preset or explicit values; an existing one is updated."""
    objects_fem = _fem()
    analysis = _analysis(doc_name, analysis_name)
    explicit = (youngs_modulus_mpa, poisson_ratio, density_kg_m3)
    thermal = (thermal_conductivity_w_mk, expansion_coefficient_um_mk, specific_heat_j_kgk)
    if any(value is not None for value in thermal) and any(value is None for value in thermal):
        raise BridgeError("invalid_arguments", "Give all of thermal_conductivity_w_mk, expansion_coefficient_um_mk, specific_heat_j_kgk or none")
    if preset is not None:
        if any(value is not None for value in explicit + thermal):
            raise BridgeError("invalid_arguments", "Give either preset or explicit values, not both")
        if preset not in _MATERIAL_PRESETS:
            raise BridgeError("invalid_arguments", f"preset must be one of {sorted(_MATERIAL_PRESETS)}")
        card_name, modulus, poisson, density = _MATERIAL_PRESETS[preset]
        thermal = _THERMAL_PRESETS[preset]
    else:
        if any(value is None for value in explicit):
            raise BridgeError("invalid_arguments", "Without a preset, youngs_modulus_mpa, poisson_ratio and density_kg_m3 are all required")
        card_name = "Custom"
        modulus = _positive(youngs_modulus_mpa, "youngs_modulus_mpa", 1e8)
        poisson = _number(poisson_ratio, "poisson_ratio", 0.0, 0.5)
        if not 0.0 < poisson < 0.5:
            raise BridgeError("invalid_arguments", "poisson_ratio must be greater than 0 and less than 0.5")
        density = _positive(density_kg_m3, "density_kg_m3", 1e5)
        if thermal[0] is not None:
            thermal = (_positive(thermal[0], "thermal_conductivity_w_mk", 1e4), _number(thermal[1], "expansion_coefficient_um_mk", 0.0, 1e3),
                       _positive(thermal[2], "specific_heat_j_kgk", 1e5))
    points = _check_yield_curve(yield_curve) if yield_curve is not None else []
    if points and (_contact_shape(analysis) is not None or _members(analysis, "contact")):
        raise BridgeError("unsupported_feature", "yield_curve cannot be combined with contact")
    if points and _analysis_type(analysis) not in ("static", "thermomech"):
        raise BridgeError("invalid_arguments", "yield_curve applies to static and thermomech analyses")
    if points and _transient(analysis):
        raise BridgeError("unsupported_feature", "yield_curve cannot be combined with a transient heat analysis (CalculiX does "
                          "not converge); use a stationary thermomech or a static analysis")
    card = {"Name": card_name, "YoungsModulus": f"{modulus!r} MPa", "PoissonRatio": repr(poisson), "Density": f"{density!r} kg/m^3"}
    if thermal[0] is not None:
        card.update({"ThermalConductivity": f"{thermal[0]!r} W/m/K", "ThermalExpansionCoefficient": f"{thermal[1]!r} um/m/K",
                     "SpecificHeat": f"{thermal[2]!r} J/kg/K"})
    start = _initial_temperature(analysis)
    if start is not None:   # without this ccx would measure thermal strain from 0 K
        card["ThermalExpansionReferenceTemperature"] = f"{start + _ZERO_C!r} K"
    solids, bonded = None, None
    if parts is not None:
        bonded = _bonded_shape(analysis)
        if bonded is None:
            raise BridgeError("precondition_failed", "parts needs a bonded mesh first: run fem_create_mesh with shape_names",
                              [_reference(analysis)])
        names = list(bonded.McpBondedParts)
        if not isinstance(parts, list) or not parts or len(set(parts)) != len(parts) or any(item not in names for item in parts):
            raise BridgeError("invalid_arguments", f"parts must name bonded parts of this analysis: {names}")
        solids = sorted(names.index(item) for item in parts)
        material = next((item for item in _members(analysis, "material") if item.References and _material_solids(item) == solids), None)
        for other in _members(analysis, "material"):     # one material per part: take these solids away from the others
            if other != material and other.References and set(_material_solids(other)) & set(solids):
                rest = [index for index in _material_solids(other) if index not in solids]
                if rest:
                    other.References = [(bonded, tuple(f"Solid{index + 1}" for index in rest))]
                else:
                    _set_plasticity(objects_fem, analysis, other, [])
                    other.Document.removeObject(other.Name)
    else:
        material = _default_material(analysis)
    updated = material is not None
    if material is None:
        material = objects_fem.makeMaterialSolid(_document(doc_name), "Material")
        analysis.addObject(material)
    material.Material = card
    if solids is not None:
        material.References = [(bonded, tuple(f"Solid{index + 1}" for index in solids))]
    if name is not None:
        material.Label = _label(name, "Material")
    _set_plasticity(objects_fem, analysis, material, points)
    _sync_solver(analysis)
    return {**_material_values(material), "updated": updated, "analysis": _reference(analysis), "warnings": [_DISCLAIMER]}


def _apply_value(obj, kind, force_n, pressure_mpa, acceleration_m_s2, reverse):
    if kind == "force" and force_n is not None:
        obj.Force = f"{_positive(force_n, 'force_n', 1e12)!r} N"
    elif kind == "pressure" and pressure_mpa is not None:
        obj.Pressure = f"{_positive(pressure_mpa, 'pressure_mpa', 1e6)!r} MPa"
    elif kind == "gravity" and acceleration_m_s2 is not None:
        obj.GravityAcceleration = f"{_positive(acceleration_m_s2, 'acceleration_m_s2', 1e6)!r} m/s^2"
    if reverse is not None:
        obj.Reversed = reverse


def _apply_thermal(obj, kind, thermal):
    if kind == "temperature" and thermal["temperature_c"] is not None:
        obj.Temperature = f"{_number(thermal['temperature_c'], 'temperature_c', -_ZERO_C, 5000.0) + _ZERO_C!r} K"
    elif kind == "heat_flux" and thermal["heat_flux_w_m2"] is not None:
        setattr(obj, _flux_property(obj), f"{_number(thermal['heat_flux_w_m2'], 'heat_flux_w_m2', -1e9, 1e9)!r} W/m^2")
    elif kind == "convection":
        if thermal["film_coefficient_w_m2k"] is not None:
            obj.FilmCoef = f"{_positive(thermal['film_coefficient_w_m2k'], 'film_coefficient_w_m2k', 1e6)!r} W/m^2/K"
        if thermal["ambient_temperature_c"] is not None:
            obj.AmbientTemp = f"{_number(thermal['ambient_temperature_c'], 'ambient_temperature_c', -_ZERO_C, 5000.0) + _ZERO_C!r} K"


_THERMAL_FIELDS = {"temperature_c": "temperature", "heat_flux_w_m2": "heat_flux", "film_coefficient_w_m2k": "convection",
                   "ambient_temperature_c": "convection"}


def _check_thermal(kind, thermal):
    for label, value in thermal.items():
        if value is not None and _THERMAL_FIELDS[label] != kind:
            raise BridgeError("invalid_arguments", f"{label} does not apply to a {kind} constraint")


def _check_contact_values(kind, friction_coefficient, contact_stiffness_mpa_per_mm):
    for label, value in (("friction_coefficient", friction_coefficient), ("contact_stiffness_mpa_per_mm", contact_stiffness_mpa_per_mm)):
        if value is not None and kind != "contact":
            raise BridgeError("invalid_arguments", f"{label} does not apply to a {kind} constraint")
    if friction_coefficient is not None:
        _number(friction_coefficient, "friction_coefficient", 0.0, 1.0)
    if contact_stiffness_mpa_per_mm is not None:
        _positive(contact_stiffness_mpa_per_mm, "contact_stiffness_mpa_per_mm", 1e9)


def _apply_contact(obj, friction_coefficient, contact_stiffness_mpa_per_mm):
    if friction_coefficient is not None:
        obj.Friction = friction_coefficient > 0
        obj.FrictionCoefficient = float(friction_coefficient)
    if contact_stiffness_mpa_per_mm is not None:
        if "McpStiffness" not in obj.PropertiesList:
            obj.addProperty("App::PropertyBool", "McpStiffness", "FEM", "Slope was given explicitly by the MCP caller")
        obj.McpStiffness = True
        obj.Slope = f"{float(contact_stiffness_mpa_per_mm)!r} MPa/mm"


def _contact_faces(analysis, obj, names, ignore=None):
    """Two faces of different parts of a separate mesh that lie on each other: [slave, master]."""
    shape_obj = _contact_shape(analysis)
    if shape_obj is None or obj != shape_obj:
        raise BridgeError("precondition_failed", "Contact needs a mesh of separate parts first: fem_create_mesh with shape_names "
                          "and joint='separate', then select both faces on data.shape", [_reference(analysis)])
    if len(names) != 2:
        raise BridgeError("invalid_arguments", "A contact takes exactly 2 faces: [slave, master]", [_reference(obj)])
    if not _touching(obj.Shape.getElement(names[0]), obj.Shape.getElement(names[1])) \
            or _solid_of_face(obj.Shape, names[0]) == _solid_of_face(obj.Shape, names[1]):
        raise BridgeError("invalid_reference", "Contact faces must be planar faces of two different parts that touch over an area "
                          "(no gap, no overlap)", [_reference(obj)])
    for member in _members(analysis, "contact"):
        if member != ignore and member.References and {sub for _o, subs in member.References for sub in subs} == set(names):
            raise BridgeError("invalid_arguments", "These faces already have a contact constraint", [_reference(member)])


def _check_inputs(kind, force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse):
    allowed = {"force_n": (force_n, "force"), "pressure_mpa": (pressure_mpa, "pressure"), "acceleration_m_s2": (acceleration_m_s2, "gravity"),
               "references": (references, ("fixed", "force", "pressure", "contact", *THERMAL_KINDS)), "direction": (direction, "force"),
               "reverse": (reverse, ("force", "pressure"))}
    for label, (value, kinds) in allowed.items():
        if value is not None and kind not in ((kinds,) if isinstance(kinds, str) else kinds):
            raise BridgeError("invalid_arguments", f"{label} does not apply to a {kind} constraint")
    if reverse is not None and not isinstance(reverse, bool):
        raise BridgeError("invalid_arguments", "reverse must be a boolean")


def add_constraint(doc_name: str, analysis_name: str, kind: str, references: list = None, force_n: float = None,
                   pressure_mpa: float = None, acceleration_m_s2: float = None, direction: dict = None,
                   reverse: bool = None, name: str = None, temperature_c: float = None, heat_flux_w_m2: float = None,
                   film_coefficient_w_m2k: float = None, ambient_temperature_c: float = None,
                   friction_coefficient: float = None, contact_stiffness_mpa_per_mm: float = None) -> dict:
    """Add a mechanical or (thermomech analyses) thermal constraint to an analysis (faces are revision-checked selections)."""
    objects_fem = _fem()
    analysis = _analysis(doc_name, analysis_name)
    if kind not in CONSTRAINT_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {list(CONSTRAINT_KINDS)}")
    _check_inputs(kind, force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse)
    thermal = {"temperature_c": temperature_c, "heat_flux_w_m2": heat_flux_w_m2,
               "film_coefficient_w_m2k": film_coefficient_w_m2k, "ambient_temperature_c": ambient_temperature_c}
    _check_thermal(kind, thermal)
    _check_contact_values(kind, friction_coefficient, contact_stiffness_mpa_per_mm)
    if kind == "contact" and (_analysis_type(analysis) != "static" or _nonlinear(_members(analysis, "solver")[0])
                              or any(_plasticity(item) is not None for item in _members(analysis, "material"))):
        raise BridgeError("unsupported_feature", "Contact is only supported in a static analysis without nonlinear_geometry and "
                          "without yield_curve")
    if kind in THERMAL_KINDS:
        if _analysis_type(analysis) != "thermomech":
            raise BridgeError("invalid_arguments", f"A {kind} constraint needs a thermomech analysis")
        missing = [label for label, owner in _THERMAL_FIELDS.items() if owner == kind and thermal[label] is None]
        if missing:
            raise BridgeError("invalid_arguments", f"A {kind} constraint requires {', '.join(missing)}")
    if sum(1 for member in analysis.Group if _kind(member) in CONSTRAINT_KINDS) >= MAX_CONSTRAINTS:
        raise BridgeError("limit_exceeded", f"At most {MAX_CONSTRAINTS} constraints per analysis")
    if kind == "gravity" and _members(analysis, "gravity"):
        raise BridgeError("invalid_arguments", "The analysis already has a self-weight constraint; edit it instead",
                          [_reference(_members(analysis, "gravity")[0])])
    if kind != "gravity" and references is None:
        raise BridgeError("invalid_arguments", f"A {kind} constraint requires references (face selections)")
    if kind == "force" and force_n is None or kind == "pressure" and pressure_mpa is None:
        raise BridgeError("invalid_arguments", f"A {kind} constraint requires {'force_n' if kind == 'force' else 'pressure_mpa'}")
    target = _face_references(doc_name, references) if references is not None else None
    direction_target = _direction(doc_name, direction) if direction is not None else None
    if kind == "contact":
        _contact_faces(analysis, *target)
    maker = {"contact": objects_fem.makeConstraintContact,
             "fixed": objects_fem.makeConstraintFixed, "force": objects_fem.makeConstraintForce,
             "pressure": objects_fem.makeConstraintPressure, "gravity": objects_fem.makeConstraintSelfWeight,
             "temperature": objects_fem.makeConstraintTemperature, "heat_flux": objects_fem.makeConstraintHeatflux,
             "convection": objects_fem.makeConstraintHeatflux}[kind]
    constraint = maker(_document(doc_name), _DEFAULT_NAMES[kind])
    analysis.addObject(constraint)
    if kind == "temperature":
        constraint.ConstraintType = "Temperature"
    elif kind == "convection":
        constraint.ConstraintType = "Convection"
    elif kind == "heat_flux":
        constraint.ConstraintType = "DFlux" if "DFlux" in constraint.PropertiesList else "Flux"
    constraint.Label = _label(name, _DEFAULT_NAMES[kind])
    if kind == "contact":     # one entry per face, the writer takes the last one as master
        constraint.References = [(target[0], (name_,)) for name_ in target[1]]
        constraint.SurfaceBehavior = "Linear"
        _apply_contact(constraint, friction_coefficient or 0.0, contact_stiffness_mpa_per_mm)
    elif target is not None:
        constraint.References = [(target[0], tuple(target[1]))]
    if direction_target is not None:
        constraint.Direction = (direction_target[0], [direction_target[1]])
    _apply_value(constraint, kind, force_n, pressure_mpa, acceleration_m_s2, reverse)
    _apply_thermal(constraint, kind, thermal)
    warnings = [_DISCLAIMER]
    if kind == "force" and direction is None:
        warnings.append("No direction given: the force acts along the face normal (tension/compression, not bending).")
    return {**_constraint_summary(constraint, kind), "analysis": _reference(analysis), "warnings": warnings}


def edit_constraint(doc_name: str, obj_name: str, force_n: float = None, pressure_mpa: float = None,
                    acceleration_m_s2: float = None, references: list = None, direction: dict = None,
                    reverse: bool = None, temperature_c: float = None, heat_flux_w_m2: float = None,
                    film_coefficient_w_m2k: float = None, ambient_temperature_c: float = None,
                    friction_coefficient: float = None, contact_stiffness_mpa_per_mm: float = None) -> dict:
    """Change value, faces, direction or orientation of an existing constraint; the kind is fixed."""
    constraint, kind = _constraint(doc_name, obj_name)
    _check_inputs(kind, force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse)
    thermal = {"temperature_c": temperature_c, "heat_flux_w_m2": heat_flux_w_m2,
               "film_coefficient_w_m2k": film_coefficient_w_m2k, "ambient_temperature_c": ambient_temperature_c}
    _check_thermal(kind, thermal)
    _check_contact_values(kind, friction_coefficient, contact_stiffness_mpa_per_mm)
    if all(value is None for value in (force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse,
                                       friction_coefficient, contact_stiffness_mpa_per_mm, *thermal.values())):
        raise BridgeError("invalid_arguments", "Nothing to change", [_reference(constraint)])
    target = _face_references(doc_name, references) if references is not None else None
    direction_target = _direction(doc_name, direction) if direction is not None else None
    if kind == "contact" and target is not None:
        analysis = next(item for item in constraint.InList if _kind(item) == "analysis")
        _contact_faces(analysis, *target, ignore=constraint)
        constraint.References = [(target[0], (name_,)) for name_ in target[1]]
    elif target is not None:
        constraint.References = [(target[0], tuple(target[1]))]
    if direction_target is not None:
        constraint.Direction = (direction_target[0], [direction_target[1]])
    _apply_value(constraint, kind, force_n, pressure_mpa, acceleration_m_s2, reverse)
    _apply_thermal(constraint, kind, thermal)
    _apply_contact(constraint, friction_coefficient, contact_stiffness_mpa_per_mm)
    return {**_constraint_summary(constraint, kind), "warnings": [_DISCLAIMER]}


def inspect_analysis(doc_name: str, analysis_name: str) -> dict:
    """Bounded read of an analysis: solver, material, constraints and setup warnings; no recompute."""
    analysis = _analysis(doc_name, analysis_name)
    solvers = _members(analysis, "solver")
    materials = sorted(_members(analysis, "material"), key=lambda item: bool(item.References))
    meshes = _members(analysis, "mesh")
    constraints = [_constraint_summary(member, _kind(member)) for member in analysis.Group if _kind(member) in CONSTRAINT_KINDS]
    other = [{"reference": _reference(member), "type": member.TypeId} for member in analysis.Group
             if _kind(member) not in ("solver", "material", "plasticity", "mesh", *CONSTRAINT_KINDS)
             and member.TypeId != "Fem::ConstraintInitialTemperature"][:MAX_CONSTRAINTS]
    warnings = [_DISCLAIMER]
    if not materials:
        warnings.append("No material set.")
    if not any(item["kind"] == "fixed" for item in constraints):
        warnings.append("No fixed constraint: a static solve would be singular.")
    if _analysis_type(analysis) == "thermomech":
        if _transient(analysis) is None and not any(item["kind"] in ("temperature", "convection") for item in constraints):
            warnings.append("No temperature or convection constraint: the heat problem has no reference.")
    elif not any(item["kind"] in ("force", "pressure", "gravity") for item in constraints):
        warnings.append("No load constraint (force, pressure or gravity).")
    return {"reference": _reference(analysis), "label": analysis.Label,
            "solver": {"reference": _reference(solvers[0]), "analysis_type": str(solvers[0].AnalysisType),
                       "nonlinear_geometry": _nonlinear(solvers[0]), "transient": _transient(analysis)} if solvers else None,
            "initial_temperature_c": _initial_temperature(analysis),
            "material": _material_values(materials[0]) if materials else None,
            "materials": [_material_values(item) for item in materials],
            "bonded_parts": list(_bonded_shape(analysis).McpBondedParts)
                            if _bonded_shape(analysis) is not None and _contact_shape(analysis) is None else None,
            "separate_parts": list(_contact_shape(analysis).McpBondedParts) if _contact_shape(analysis) is not None else None,
            "mesh": _mesh_summary(meshes[0], quality=False) if meshes else None,
            "constraints": constraints, "other_members": other, "warnings": warnings}


# --- 15c: Gmsh mesh ------------------------------------------------------------------------------------------------


def _mesh_object(analysis):
    meshes = _members(analysis, "mesh")
    return meshes[0] if meshes else None


def _quality(femmesh):
    """Edge-length aspect ratio (longest/shortest corner edge) of volume elements; sampled beyond MAX_QUALITY_SAMPLES."""
    volumes = list(femmesh.Volumes)
    if not volumes:
        return None
    step = max(1, math.ceil(len(volumes) / MAX_QUALITY_SAMPLES))
    nodes = femmesh.Nodes
    worst, total, count = 0.0, 0.0, 0
    for volume in volumes[::step]:
        corners = [nodes[node] for node in femmesh.getElementNodes(volume)[:4]]
        edges = [corners[i].distanceToPoint(corners[j]) for i in range(4) for j in range(i + 1, 4)]
        ratio = max(edges) / min(edges) if min(edges) > 0 else math.inf
        worst = max(worst, ratio)
        total += ratio
        count += 1
    return {"aspect_ratio_max": round(worst, 4), "aspect_ratio_mean": round(total / count, 4), "sampled_elements": count,
            "sampled": step > 1}


def _mesh_summary(mesh, quality=True):
    femmesh = mesh.FemMesh
    shape_obj = mesh.Shape
    mesh_volume = float(femmesh.Volume) if femmesh.VolumeCount else 0.0
    shape_volume = float(shape_obj.Shape.Volume) if shape_obj is not None and not shape_obj.Shape.isNull() else None
    summary = {"reference": _reference(mesh), "label": mesh.Label, "shape": _reference(shape_obj) if shape_obj is not None else None,
               "nodes": int(femmesh.NodeCount), "volume_elements": int(femmesh.VolumeCount), "face_elements": int(femmesh.FaceCount),
               "element_order": str(mesh.ElementOrder),
               "max_element_size_mm": float(mesh.CharacteristicLengthMax.getValueAs("mm")),
               "min_element_size_mm": float(mesh.CharacteristicLengthMin.getValueAs("mm")),
               "mesh_volume_mm3": mesh_volume, "shape_volume_mm3": shape_volume,
               "volume_deviation": abs(mesh_volume - shape_volume) / shape_volume if shape_volume and mesh_volume else None}
    if quality:
        summary["quality"] = _quality(femmesh) if femmesh.VolumeCount else None
    return summary


def _run_gmsh(mesh):
    """Run Gmsh for the mesh object in a private temp directory (removed afterwards); timeout kills the process."""
    from femmesh import gmshtools

    gmsh = _find_gmsh()
    if gmsh is None:
        raise BridgeError("unsupported_feature", "Gmsh is not available (see get_capabilities.fem_runtime)")
    directory = tempfile.mkdtemp(prefix="fcfem15c_")
    previous_directory = None
    try:
        tools = gmshtools.GmshTools(mesh)
        tools.gmsh_bin = gmsh
        tools.update_mesh_data()
        if "param_working_dir" in inspect.signature(tools.get_tmp_file_paths).parameters:
            tools.get_tmp_file_paths(param_working_dir=directory, create=False)  # FreeCAD 1.1
        else:  # FreeCAD 26.3: the working directory is a property of the mesh object
            previous_directory = mesh.WorkingDirectory
            mesh.WorkingDirectory = directory
            tools.get_tmp_file_paths()
        tools.write_gmsh_input_files()
        geo_file = getattr(tools, "temp_file_geo", None) or tools.model_file
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        try:
            done = subprocess.run([gmsh, "-", geo_file], input="", capture_output=True, text=True,
                                  timeout=MESH_TIMEOUT_S, creationflags=flags, check=False, cwd=directory)
        except subprocess.TimeoutExpired as error:
            raise BridgeError("timeout", f"Gmsh was stopped after {MESH_TIMEOUT_S} s; use a larger element size",
                              [_reference(mesh)]) from error
        if done.returncode != 0 or not os.path.isfile(tools.temp_file_mesh):
            detail = "".join(line for line in (done.stderr or done.stdout or "").splitlines(True) if line.strip())[-600:]
            raise BridgeError("operation_failed", f"Gmsh produced no mesh (exit {done.returncode}): {detail}", [_reference(mesh)])
        tools.update_properties()
    finally:
        if previous_directory is not None:
            mesh.WorkingDirectory = previous_directory
        shutil.rmtree(directory, ignore_errors=True)


def _bonded(document, analysis, names, separate=False):
    """One body from touching solids: with shared faces and mesh nodes (ideally glued parts) or, separate, a compound whose
    parts keep their own nodes (contact)."""
    if not isinstance(names, list) or not 2 <= len(names) <= MAX_BONDED_PARTS or len(set(names)) != len(names):
        raise BridgeError("invalid_arguments", f"shape_names takes 2..{MAX_BONDED_PARTS} different objects")
    parts = [_object(document.Name, item) for item in names]
    for part in parts:
        if _kind(part) is not None or not hasattr(part, "Shape") or part.Shape.isNull() or len(part.Shape.Solids) != 1:
            raise BridgeError("invalid_reference", f"'{part.Name}' must be a Part object with exactly one solid", [_reference(part)])
        if not part.Shape.isValid() or "Invalid" in part.State:
            raise BridgeError("geometry_not_ready", "The shape is not recomputed or not valid", [_reference(part)])
    existing = _bonded_shape(analysis)
    if existing is not None and list(existing.McpBondedParts) == names and _is_separate(existing) == separate:
        return existing
    if separate:
        return _separate(document, parts, names)
    if _members(analysis, "contact"):
        raise BridgeError("precondition_failed", "Delete the contact constraints before bonding parts", [_reference(analysis)])
    from BOPTools import SplitFeatures

    from freecad_ai_bridge.draft_ops import _active

    if FreeCAD.GuiUp:
        with _active(document):
            bonded = SplitFeatures.makeBooleanFragments(name="Bonded")
    else:                                  # the helper creates in the active document
        FreeCAD.setActiveDocument(document.Name)
        bonded = SplitFeatures.makeBooleanFragments(name="Bonded")
    bonded.Objects = parts
    bonded.Mode = "CompSolid"
    document.recompute()
    solids = bonded.Shape.Solids
    order = []
    for solid in solids:
        order.extend(part.Name for part in parts if abs(part.Shape.Volume - solid.Volume) <= 1e-6 * solid.Volume
                     and (part.Shape.Solids[0].CenterOfMass - solid.CenterOfMass).Length <= 1e-6 * max(1.0, solid.BoundBox.DiagonalLength))
    if len(solids) != len(parts) or sorted(order) != sorted(names):
        raise BridgeError("invalid_geometry", "The parts overlap; bonded parts may only touch", [_reference(item) for item in parts])
    joined, queue = {0}, [0]
    while queue:
        current = solids[queue.pop()]
        for index, other in enumerate(solids):
            if index not in joined and any(a.isSame(b) for a in current.Faces for b in other.Faces):
                joined.add(index)
                queue.append(index)
    if len(joined) != len(solids):
        loose = [order[index] for index in range(len(solids)) if index not in joined]
        raise BridgeError("invalid_geometry", f"These parts share no face with the others: {loose}. Bonding needs touching faces, "
                          "without any gap", [_reference(item) for item in parts])
    bonded.addProperty("App::PropertyStringList", "McpBondedParts", "FEM", "Part names in solid order, written by the MCP server")
    bonded.McpBondedParts = order
    if FreeCAD.GuiUp:
        for part in parts:
            part.ViewObject.Visibility = False
    document.recompute()     # the added property touched the object
    return bonded


def _separate(document, parts, names):
    solids = [part.Shape.Solids[0] for part in parts]
    joined, queue = {0}, [0]
    for index, solid in enumerate(solids):
        for other in solids[index + 1:]:
            if solid.common(other).Volume > 1e-6 * min(solid.Volume, other.Volume):
                raise BridgeError("invalid_geometry", "The parts overlap; contact parts may only touch", [_reference(item) for item in parts])
    while queue:
        current = solids[queue.pop()]
        for index, other in enumerate(solids):
            if index not in joined and current.distToShape(other)[0] <= 1e-6:
                joined.add(index)
                queue.append(index)
    if len(joined) != len(solids):
        loose = [names[index] for index in range(len(solids)) if index not in joined]
        raise BridgeError("invalid_geometry", f"These parts do not touch the others: {loose}. Contact starts without a gap",
                          [_reference(item) for item in parts])
    compound = document.addObject("Part::Compound", "Separate")
    compound.Links = parts
    document.recompute()
    compound.addProperty("App::PropertyStringList", "McpBondedParts", "FEM", "Part names in solid order, written by the MCP server")
    compound.McpBondedParts = names
    compound.addProperty("App::PropertyBool", "McpSeparateParts", "FEM", "Parts keep their own mesh nodes (contact)")
    compound.McpSeparateParts = True
    if FreeCAD.GuiUp:
        for part in parts:
            part.ViewObject.Visibility = False
    document.recompute()
    return compound


def _regions(doc_name, shape_obj, refine, largest):
    """Checked (faces, size) pairs of the local refinements; nothing is changed here."""
    if refine is None:
        return []
    if not isinstance(refine, list) or not 1 <= len(refine) <= MAX_REFINEMENTS or any(
            not isinstance(item, dict) or set(item) != {"references", "element_size_mm"} for item in refine):
        raise BridgeError("invalid_arguments", f"refine takes 1..{MAX_REFINEMENTS} entries of references and element_size_mm")
    regions = []
    for item in refine:
        size = _positive(item["element_size_mm"], "element_size_mm", 1e6)
        if size >= largest:
            raise BridgeError("invalid_arguments", "element_size_mm of a refinement must be below max_element_size_mm")
        obj, faces = _face_references(doc_name, item["references"])
        if obj.Name != shape_obj.Name:
            raise BridgeError("invalid_reference", f"Refine faces of the meshed shape '{shape_obj.Name}'", [_reference(obj)])
        regions.append((faces, size))
    return regions


def create_mesh(doc_name: str, analysis_name: str, shape_name: str = None, max_element_size_mm: float = None,
                min_element_size_mm: float = None, element_order: str = "2nd", shape_names: list = None,
                refine: list = None, joint: str = None) -> dict:
    """Create or regenerate the Gmsh tetrahedral volume mesh of an analysis (one mesh per analysis)."""
    objects_fem = _fem()
    analysis = _analysis(doc_name, analysis_name)
    if (shape_name is None) == (shape_names is None):
        raise BridgeError("invalid_arguments", "Give shape_name (one solid) or shape_names (parts to bond), not both")
    if joint not in (None, "bonded", "separate") or (joint is not None and shape_names is None):
        raise BridgeError("invalid_arguments", "joint is 'bonded' (default) or 'separate' and only applies to shape_names")
    separate = joint == "separate"
    if separate and (element_order != "2nd" or _analysis_type(analysis) != "static"
                     or _nonlinear(_members(analysis, "solver")[0])
                     or any(_plasticity(item) is not None for item in _members(analysis, "material"))):
        raise BridgeError("unsupported_feature", "Separate parts (contact) need a static analysis without nonlinear_geometry and "
                          "yield_curve, with 2nd order elements")
    if _members(analysis, "contact") and not separate:
        raise BridgeError("precondition_failed", "The analysis has contact constraints: mesh with joint='separate' or delete them",
                          [_reference(analysis)])
    shape_obj = _bonded(_document(doc_name), analysis, shape_names, separate) if shape_names is not None \
        else _object(doc_name, shape_name)
    if _kind(shape_obj) is not None or not hasattr(shape_obj, "Shape") or shape_obj.Shape.isNull() or not shape_obj.Shape.Solids:
        raise BridgeError("invalid_reference", f"'{shape_name}' must be a Part solid, not a FEM object", [_reference(shape_obj)])
    if "Touched" in shape_obj.State or "Invalid" in shape_obj.State or not shape_obj.Shape.isValid():
        raise BridgeError("geometry_not_ready", "The shape is not recomputed or not valid", [_reference(shape_obj)])
    largest = _positive(max_element_size_mm, "max_element_size_mm", 1e6)
    smallest = 0.0 if min_element_size_mm is None else _positive(min_element_size_mm, "min_element_size_mm", 1e6)
    if smallest > largest:
        raise BridgeError("invalid_arguments", "min_element_size_mm must not exceed max_element_size_mm")
    if element_order not in ("1st", "2nd"):
        raise BridgeError("invalid_arguments", "element_order must be '1st' or '2nd'")
    estimate = int(shape_obj.Shape.Volume / (_TET_VOLUME_FACTOR * largest ** 3))
    if estimate > MAX_MESH_ELEMENTS:
        raise BridgeError("limit_exceeded", f"About {estimate} elements estimated for this size; at most {MAX_MESH_ELEMENTS} are allowed. "
                          "Use a larger max_element_size_mm.", [_reference(shape_obj)])
    regions = _regions(doc_name, shape_obj, refine, largest)
    mesh = _mesh_object(analysis)
    updated = mesh is not None
    if updated:  # refinements belong to one meshing call
        # FreeCAD 1.1 calls the list MeshRegionList, 26.3 MeshRefinementList
        attached = getattr(mesh, "MeshRegionList", None) or getattr(mesh, "MeshRefinementList", None) or []
        for region in list(attached):
            if type(getattr(region, "Proxy", None)).__name__ == "MeshRegion":
                _document(doc_name).removeObject(region.Name)
    if mesh is None:
        mesh = objects_fem.makeMeshGmsh(_document(doc_name), "Mesh")
        analysis.addObject(mesh)
    mesh.Shape = shape_obj
    mesh.CharacteristicLengthMax = f"{largest!r} mm"
    mesh.CharacteristicLengthMin = f"{smallest!r} mm"
    mesh.ElementOrder = element_order
    mesh.CoherenceMesh = not _is_separate(shape_obj)     # True merges coincident nodes, which would glue touching parts
    for faces, size in regions:
        region = objects_fem.makeMeshRegion(_document(doc_name), mesh, size, "Refinement")
        region.References = [(shape_obj, tuple(faces))]
    _run_gmsh(mesh)
    if "McpShapeFingerprint" not in mesh.PropertiesList:
        mesh.addProperty("App::PropertyString", "McpShapeFingerprint", "FEM", "Shape the mesh was made from, written by the MCP server")
    mesh.McpShapeFingerprint = _shape_fingerprint(shape_obj)
    if mesh.FemMesh.VolumeCount == 0:
        raise BridgeError("operation_failed", "Gmsh returned no volume elements", [_reference(shape_obj)])
    if mesh.FemMesh.VolumeCount > MAX_MESH_ELEMENTS:
        raise BridgeError("limit_exceeded", f"The mesh has {mesh.FemMesh.VolumeCount} elements; at most {MAX_MESH_ELEMENTS} are allowed",
                          [_reference(mesh)])
    warnings = [_DISCLAIMER]
    if separate:
        warnings.append(f"The parts stay separate: without a contact constraint on each touching face pair they pass through each "
                        f"other. Select constraint faces on '{shape_obj.Name}'.")
    elif shape_names is not None:
        warnings.append(f"The parts are ideally bonded (shared nodes, no glue layer, no failure of the joint). Select constraint "
                        f"faces on '{shape_obj.Name}'.")
    foreign = sorted({item[0].Name for member in analysis.Group if _kind(member) in ("fixed", "force", "pressure")
                      for item in member.References if item[0] is not shape_obj})
    if foreign:
        warnings.append(f"Constraints reference other objects than the meshed shape: {foreign}")
    bonded = {"bonded_parts": list(shape_obj.McpBondedParts)} if "McpBondedParts" in shape_obj.PropertiesList else {}
    if separate:
        bonded = {"separate_parts": list(shape_obj.McpBondedParts), "interfaces": [list(pair) for pair in _interfaces(shape_obj.Shape)]}
    if regions:
        bonded["refinements"] = [{"faces": list(faces), "element_size_mm": size} for faces, size in regions]
    return {**bonded, **_mesh_summary(mesh), "updated": updated, "analysis": _reference(analysis), "warnings": warnings}


def mesh_info(doc_name: str, analysis_name: str) -> dict:
    """Bounded read of the analysis mesh: counts, sizes, volume check and element quality; no recompute."""
    analysis = _analysis(doc_name, analysis_name)
    mesh = _mesh_object(analysis)
    if mesh is None or mesh.FemMesh.NodeCount == 0:
        raise BridgeError("mesh_missing", "The analysis has no mesh yet; run fem_create_mesh", [_reference(analysis)])
    return {**_mesh_summary(mesh), "analysis": _reference(analysis), "warnings": [_DISCLAIMER]}


# --- 15d: check and solver job; 15e: results ----------------------------------------------------------------------

SOLVE_TIMEOUT_S = 600            # F2: ccx is killed after this
MAX_BONDED_PARTS = 20
MAX_REFINEMENTS = 16
MAX_TIME_STEPS = 100             # transient heat: one result object per step
MAX_RUNNING_SOLVES = 2
MAX_SOLVE_RECORDS = 64
_SOLVES: dict = {}               # job id -> record; process-local, lost when FreeCAD restarts
_SOLVE_NOTE = "Solver observation, not a strength approval."
_RESULT_NOTE = ("Peak von Mises stress at a constraint or load face is a mesh-dependent singularity; "
                "do not read it as a strength value.")
_DAT_FORCE = re.compile(r"total force \(fx,fy,fz\) for set (\S+) and time\s+(\S+)\s*\n\s*(\S+)\s+(\S+)\s+(\S+)")


def _contact_problems(analysis, constraints, add):
    shape_obj = _contact_shape(analysis)
    if shape_obj is None:
        add("contact_mesh", "Contact needs a mesh of separate parts: fem_create_mesh with shape_names and joint='separate'")
        return
    solvers = _members(analysis, "solver")
    if (_analysis_type(analysis) != "static" or (solvers and _nonlinear(solvers[0]))
            or any(_plasticity(item) is not None for item in _members(analysis, "material"))):
        add("unsupported_feature", "Contact is only supported in a static analysis without nonlinear_geometry and yield_curve")
    mesh = _mesh_object(analysis)
    if str(mesh.ElementOrder) != "2nd":
        add("unsupported_feature", "Contact needs 2nd order elements")
    if any(kind == "gravity" for _, kind in constraints):
        add("unsupported_feature", "Self-weight is not supported together with contact")
    shape = shape_obj.Shape
    contacts = [member for member, kind in constraints if kind == "contact"]
    pairs, used = [], set()
    for member in contacts:
        names = [sub for obj, subs in member.References if obj == shape_obj for sub in subs]
        if len(names) != 2 or _solid_of_face(shape, names[0]) == _solid_of_face(shape, names[1]) \
                or not _touching(shape.getElement(names[0]), shape.getElement(names[1])):
            add("contact_reference", f"Contact '{member.Name}' needs two touching faces of different parts of the meshed shape")
            return
        pairs.append(frozenset(names))
        used.update(names)
    missing = [list(pair) for pair in _interfaces(shape) if frozenset(pair) not in pairs]
    if missing:
        add("contact_missing", f"Touching faces without a contact constraint would pass through each other: {missing}")
    held = set()
    for member, kind in constraints:
        if kind in ("contact", "gravity"):
            continue
        for obj, subs in member.References:
            if obj != shape_obj:
                add("contact_reference", f"Constraint '{member.Name}' must reference faces of '{shape_obj.Name}'")
                continue
            for sub in subs:
                if sub in used or any(sub in pair for pair in _interfaces(shape)):
                    add("contact_reference", f"Constraint '{member.Name}' lies on a touching face ({sub}); use free faces")
                if kind == "fixed":
                    held.add(_solid_of_face(shape, sub))
                if kind == "pressure" and type(shape.getElement(sub).Surface).__name__ != "Plane":
                    add("unsupported_feature", "With contact, pressure is only supported on planar faces")
    for index, name in enumerate(shape_obj.McpBondedParts):
        if index in held:
            continue
        own = [member for member, pair in zip(contacts, pairs) if any(_solid_of_face(shape, sub) == index for sub in pair)]
        if not own or any(not member.Friction or member.FrictionCoefficient <= 0 for member in own):
            add("contact_part_unsupported", f"Part '{name}' has no fixed constraint: it could slide or spin freely. Fix one of its "
                "faces or give all its contacts a friction_coefficient (friction only holds it while it is pressed on)")


def _contact_stiffness(analysis, member):
    """Penalty stiffness of a contact in MPa/mm: the caller's value, else factor * smallest E / maximum element size."""
    explicit = _constraint_values(member, "contact")["contact_stiffness_mpa_per_mm"]
    if explicit:
        return explicit
    modulus = min(_material_values(item)["youngs_modulus_mpa"] for item in _members(analysis, "material"))
    return CONTACT_STIFFNESS_FACTOR * modulus / float(_mesh_object(analysis).CharacteristicLengthMax.getValueAs("mm"))


def _part_nodes(femmesh, shape):
    """Volume elements and nodes per solid by mesh connectivity; FreeCAD's face and solid lookups are geometric and would
    mix the coincident nodes of touching parts."""
    parent = {}

    def find(node):
        while parent.setdefault(node, node) != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    elements = {element: femmesh.getElementNodes(element) for element in femmesh.Volumes}
    for nodes in elements.values():
        for node in nodes[1:]:
            parent[find(node)] = find(nodes[0])
    positions = femmesh.Nodes
    owner = {}
    for element, nodes in elements.items():
        root = find(nodes[0])
        if root in owner:
            continue
        centre = (positions[nodes[0]] + positions[nodes[1]] + positions[nodes[2]] + positions[nodes[3]]) * 0.25
        inside = [index for index, solid in enumerate(shape.Solids) if solid.isInside(centre, 1e-7, False)]
        if len(inside) == 1:
            owner[root] = inside[0]
    roots = {find(node) for node in parent}
    if len(owner) != len(roots) or sorted(owner.values()) != list(range(len(shape.Solids))):
        raise BridgeError("operation_failed", "The mesh of the separate parts could not be split by part; mesh again")
    return ({element: owner[find(nodes[0])] for element, nodes in elements.items()},
            {node: owner[find(node)] for node in parent})


# CalculiX C3D10 faces P1..P4: corner nodes, midside nodes (positions in the element), opposite corner
_TET10_FACES = (((0, 1, 2), (4, 5, 6), 3), ((0, 3, 1), (7, 8, 4), 2), ((1, 3, 2), (8, 9, 5), 0), ((2, 3, 0), (9, 7, 6), 1))


def _load_on_held_nodes(nodes, element, face, value, held):
    """Part of a face pressure that acts on fixed nodes (uniform pressure on a 6-node triangle: a third per midside node).

    CalculiX' reaction totals do not contain loads on fixed nodes, so the equilibrium check has to leave them out too.
    """
    corners, middles, opposite = _TET10_FACES[face]
    share = sum(element[i] in held for i in middles) / 3.0
    if not share:
        return (0.0, 0.0, 0.0)
    a, b, c = (nodes[element[i]] for i in corners)
    normal = (b - a).cross(c - a) * 0.5                  # length = triangle area
    if normal.dot(nodes[element[opposite]] - a) > 0:
        normal = normal * -1.0
    push = normal * (-value * share)                     # positive pressure acts into the element
    return (push.x, push.y, push.z)


def _contact_input(path, analysis):
    """Rewrite the CalculiX deck of a contact analysis; returns (resultant force on the free nodes, sum of load magnitudes)
    in N for the equilibrium check.

    FreeCAD's writer is corrected in three ways: contact surfaces and fixed node sets keep only their own part (the lookup is
    geometric), the contact is node-to-surface (its surface-to-surface result was not in equilibrium) with a penalty that can
    open, and *CONTACT PRINT (valid for surface-to-surface only) is removed.
    """
    mesh = _mesh_object(analysis)
    shape = mesh.Shape.Shape
    element_part, node_part = _part_nodes(mesh.FemMesh, shape)
    keep, contacts = {}, {}
    area = 0.0
    applied = [0.0, 0.0, 0.0]
    magnitude = 0.0             # sum of all load magnitudes: opposite loads do not cancel here
    load_parts = set()
    for member in analysis.Group:
        kind = _kind(member)
        if kind not in CONSTRAINT_KINDS:
            continue
        names = [sub for _obj, subs in member.References for sub in subs]
        owners = [_solid_of_face(shape, sub) for sub in names]
        if kind == "contact":
            keep["DEP" + member.Name], keep["IND" + member.Name] = {owners[0]}, {owners[1]}
            area += shape.getElement(names[0]).common(shape.getElement(names[1])).Area
            contacts["INT" + member.Name] = (member, _contact_stiffness(analysis, member))
        elif kind == "fixed":
            keep[member.Name] = set(owners)
        elif kind in ("force", "pressure"):
            load_parts.update(owners)
            if kind == "force":
                magnitude += float(member.Force.getValueAs("N"))
            else:
                value = float(member.Pressure.getValueAs("MPa")) * (-1 if member.Reversed else 1)
                for sub in names:
                    face = shape.getElement(sub)
                    push = face.normalAt(0, 0) * (-value * face.Area)
                    applied = [applied[i] + push[i] for i in range(3)]
                    magnitude += abs(value) * face.Area
    with open(path, errors="replace") as handle:
        lines = handle.read().split("\n")
    tension = CONTACT_TENSION_RATIO * magnitude / area
    out, block, skip, interaction = [], None, False, None
    nodes, elements, held, pending = {}, {}, set(), []      # for the load share on fixed nodes
    reading = None
    for line in lines:
        if line.startswith("**"):
            out.append(line)
            continue
        if line.startswith("*"):
            keyword = line.replace(" ", "").upper()
            reading = ("node" if keyword == "*NODE" or keyword.startswith("*NODE,") else
                       "element" if keyword.startswith("*ELEMENT,") else "pressure" if keyword.startswith("*DLOAD") else None)
            pending = []
            block, skip = None, keyword.startswith("*CONTACTPRINT")
            if keyword.startswith("*SURFACE,") or keyword.startswith("*NSET,"):
                name = line.split("=", 1)[1].strip()
                if name in keep:
                    block = ("element" if keyword.startswith("*SURFACE,") else "node", keep[name])
            elif keyword.startswith("*CONTACTPAIR"):
                line = line.replace("TYPE=SURFACE TO SURFACE", "TYPE=NODE TO SURFACE")
            elif keyword.startswith("*SURFACEINTERACTION"):
                interaction = line.split("=", 1)[1].strip()
            elif keyword.startswith("*SURFACEBEHAVIOR"):
                member, stiffness = contacts[interaction]
                out.append("*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR")
                out.append(f"{stiffness:.9G}, {tension:.9G}, {CONTACT_CLEARANCE:.9G}")
                if member.Friction and member.FrictionCoefficient > 0:
                    out.append("*FRICTION")
                    out.append(f"{member.FrictionCoefficient:.9G}, {stiffness / 10:.9G}")
                block, skip = None, True      # drop the writer's parameter lines (and its friction block)
                continue
            elif keyword.startswith("*FRICTION"):
                skip = True
            elif keyword.startswith("*CLOAD"):
                block = ("load", load_parts)
            elif keyword.startswith("*OUTPUT"):
                # only the state at full load (always written): cutbacks give increments FreeCAD cannot import
                line = "*OUTPUT, FREQUENCY=100000"
            if not skip:
                out.append(line)
            continue
        if skip:
            continue
        if reading and line.strip():
            items = [item.strip() for item in line.split(",") if item.strip()]
            if reading == "node":
                nodes[int(items[0])] = FreeCAD.Vector(*[float(item) for item in items[1:4]])
            elif reading == "element":                        # a Tet10 may continue on the next line
                pending += items
                if len(pending) >= 11:
                    elements[int(pending[0])] = [int(item) for item in pending[1:11]]
                    pending = []
            elif items[1].upper().startswith("P"):
                share = _load_on_held_nodes(nodes, elements[int(items[0])], int(items[1][1:]) - 1, float(items[2]), held)
                applied = [applied[i] - share[i] for i in range(3)]
        if block and line.strip():
            fields = line.split(",")
            if block[0] == "element" and element_part[int(fields[0])] not in block[1]:
                continue
            if block[0] == "node":
                if node_part[int(fields[0])] not in block[1]:
                    continue
                held.add(int(fields[0]))
            if block[0] == "load":
                if node_part[int(fields[0])] not in block[1]:
                    raise BridgeError("operation_failed", "A load would act on a part it does not belong to; use other load faces",
                                      [_reference(analysis)])
                if int(fields[0]) not in held:
                    applied[int(fields[1]) - 1] += float(fields[2])
        out.append(line)
    with open(path, "w") as handle:
        handle.write("\n".join(out))
    return applied, magnitude


def _problems(analysis):
    problems = []

    def add(code, message):
        problems.append({"code": code, "message": message})

    if _find_ccx() is None:
        add("unsupported_feature", "CalculiX (ccx) not found; see get_capabilities.fem_runtime")
    if not _members(analysis, "solver"):
        add("solver_missing", "The analysis has no solver object")
    mesh = _mesh_object(analysis)
    if mesh is None or mesh.FemMesh.VolumeCount == 0:
        add("mesh_missing", "No volume mesh; run fem_create_mesh")
    materials = _members(analysis, "material")
    if not materials:
        add("material_missing", "No material; run fem_set_material")
    part_materials = [item for item in materials if item.References]
    if part_materials:
        if any(ref is not (mesh.Shape if mesh is not None else None) and ref != (mesh.Shape if mesh is not None else None)
               for item in part_materials for ref, _subs in item.References):
            add("material_mismatch", "A part material belongs to another meshed shape; set the part materials again")
        elif _default_material(analysis) is None:
            covered = {index for item in part_materials for index in _material_solids(item)}
            if len(covered) != len(mesh.Shape.Shape.Solids):
                add("material_missing", "Not every bonded part has a material; give the rest one with parts or without parts for all")
    constraints = [(member, _kind(member)) for member in analysis.Group if _kind(member) in CONSTRAINT_KINDS]
    analysis_type = _analysis_type(analysis)
    if _contact_shape(analysis) is not None or any(kind == "contact" for _, kind in constraints):
        _contact_problems(analysis, constraints, add)
    # free vibration without supports is a legitimate question (rigid body modes come out near 0 Hz)
    if analysis_type != "frequency" and not any(kind == "fixed" for _, kind in constraints):
        add("no_fixed_constraint", "No fixed constraint: the static problem is singular; add one with fem_add_constraint")
    if analysis_type == "thermomech":
        if _transient(analysis) is None:
            referenced = any(kind in ("temperature", "convection") for _, kind in constraints)
        else:   # over time a heat flux alone is a valid problem
            referenced = any(kind in THERMAL_KINDS for _, kind in constraints)
        if not referenced:
            add("no_temperature", "No temperature or convection constraint: the stationary heat problem has no reference")
        if any(_material_values(item)["thermal_conductivity_w_mk"] is None for item in materials):
            add("material_missing", "The material has no thermal values; run fem_set_material again with a preset or all three thermal values")
    elif analysis_type != "frequency" and not any(kind in ("force", "pressure", "gravity") for _, kind in constraints):
        add("no_load", "No load (force, pressure or self-weight)")
    if _mesh_outdated(analysis):
        add("mesh_outdated", "The meshed shape changed after meshing; run fem_create_mesh again")
    for member, kind in constraints:
        if kind != "gravity" and not member.References:
            add("empty_reference", f"Constraint '{member.Name}' has no face references")
    return problems


def check_analysis(doc_name: str, analysis_name: str) -> dict:
    """Read-only precondition check of a solve: structured list of problems; writes no files and changes nothing."""
    analysis = _analysis(doc_name, analysis_name)
    problems = _problems(analysis)
    warnings = [_SOLVE_NOTE]
    mesh = _mesh_object(analysis)
    if mesh is not None and mesh.FemMesh.VolumeCount:
        deviation = _mesh_summary(mesh, quality=False)["volume_deviation"]
        if deviation is not None and deviation > 1e-3:
            warnings.append(f"The mesh volume deviates {deviation:.2%} from its shape; regenerate the mesh after geometry changes.")
    return {"reference": _reference(analysis), "ready": not problems, "problems": problems, "warnings": warnings}


def _running(record):
    return record["state"] == "running"


def _signature(analysis):
    """Digest of everything a result depends on (material, constraints, mesh); results with another digest are stale."""
    def plain(values):  # the document name inside references changes with Save As; compare content only
        # thermal values that are not set stay out, so results computed before they existed are not reported as stale
        return {key: value for key, value in values.items()
                if key != "reference" and not (value is None and key.startswith(("thermal_", "expansion_", "specific_")))}

    default = _default_material(analysis)
    per_part = sorted(json.dumps(plain(_material_values(item)), sort_keys=True, default=str)
                      for item in _members(analysis, "material") if item.References)
    parts = {**({"part_materials": per_part} if per_part else {}),
             "material": plain(_material_values(default)) if default is not None else None,
             "constraints": sorted(json.dumps(plain(_constraint_summary(m, _kind(m))), sort_keys=True, default=str)
                                   for m in analysis.Group if _kind(m) in CONSTRAINT_KINDS)}
    if _analysis_type(analysis) != "static":
        parts["type"] = _analysis_type(analysis)
    if _transient(analysis) is not None:
        parts["transient"] = _transient(analysis)
    solvers = _members(analysis, "solver")
    if solvers and _nonlinear(solvers[0]):
        parts["nonlinear"] = True
    if _initial_temperature(analysis) is not None:
        parts["initial_temperature_c"] = _initial_temperature(analysis)
    mesh = _mesh_object(analysis)
    if mesh is not None:
        parts["mesh"] = [mesh.FemMesh.NodeCount, mesh.FemMesh.VolumeCount, round(float(mesh.FemMesh.Volume), 3)]
        if "McpShapeFingerprint" in mesh.PropertiesList:  # remeshed after a shape change, even with equal counts
            parts["shape"] = mesh.McpShapeFingerprint
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()


def _shape_fingerprint(shape_obj):
    shape = shape_obj.Shape
    # exact vertex positions catch moves; no bounding box, which changes once the viewer has tessellated curved faces
    points = sorted(tuple(round(float(value), 4) + 0.0 for value in vertex.Point) for vertex in shape.Vertexes)
    values = [len(shape.Faces), len(shape.Edges), round(float(shape.Volume), 3) + 0.0, round(float(shape.Area), 3) + 0.0, points]
    return hashlib.sha1(json.dumps(values).encode()).hexdigest()


def _mesh_outdated(analysis):
    """Whether the meshed shape changed after meshing (False for meshes made before the fingerprint was recorded)."""
    mesh = _mesh_object(analysis)
    if mesh is None or "McpShapeFingerprint" not in mesh.PropertiesList or mesh.Shape is None:
        return False
    return mesh.McpShapeFingerprint != _shape_fingerprint(mesh.Shape)


def _stale(analysis, info):
    return info.get("signature") != _signature(analysis) or _mesh_outdated(analysis)


def _cleanup_solves():
    """At FreeCAD exit: stop ccx processes that are still running and remove their temp directories."""
    for record in list(_SOLVES.values()):
        if _running(record):
            _kill(record)
            record["timer"].cancel()
            try:
                record["proc"].wait(timeout=10)       # Windows keeps the files locked until the process is gone
            except subprocess.TimeoutExpired:
                pass
            shutil.rmtree(record["dir"], ignore_errors=True)


atexit.register(_cleanup_solves)


def _kill(record, timed_out=False):
    record["timed_out"] = record["timed_out"] or timed_out
    try:
        record["proc"].kill()
    except OSError:
        pass


def start_solve(doc_name: str, analysis_name: str) -> dict:
    """Write the CalculiX input into a private temp directory and start ccx without blocking; poll with solve_status."""
    from femtools import ccxtools

    analysis = _analysis(doc_name, analysis_name)
    problems = _problems(analysis)
    if problems:
        raise BridgeError("precondition_failed", "; ".join(f"{p['code']}: {p['message']}" for p in problems), [_reference(analysis)])
    for record in _SOLVES.values():
        if _running(record) and (record["doc"], record["analysis"]) == (doc_name, analysis.Name):
            raise BridgeError("job_running", f"A solve is already running for this analysis (job {record['id']}); poll it instead of starting another",
                              [_reference(analysis)])
    if sum(1 for record in _SOLVES.values() if _running(record)) >= MAX_RUNNING_SOLVES:
        raise BridgeError("job_capacity", f"At most {MAX_RUNNING_SOLVES} solves can run at the same time")
    finished = [key for key, record in _SOLVES.items() if not _running(record)]
    for key in finished[:max(0, len(_SOLVES) - MAX_SOLVE_RECORDS + 1)]:
        del _SOLVES[key]
    directory = tempfile.mkdtemp(prefix="fcfem15d_")
    try:
        fea = ccxtools.FemToolsCcx(analysis, _members(analysis, "solver")[0])
        fea.update_objects()
        fea.setup_working_dir(directory, create=False)
        message = fea.check_prerequisites()
        if message:
            raise BridgeError("precondition_failed", message.strip()[:600], [_reference(analysis)])
        fea.write_inp_file()
        if not fea.inp_file_name or not os.path.isfile(fea.inp_file_name):
            raise BridgeError("operation_failed", "The CalculiX input file could not be written", [_reference(analysis)])
        base = os.path.splitext(os.path.basename(fea.inp_file_name))[0]
        applied = _contact_input(fea.inp_file_name, analysis) if _contact_shape(analysis) is not None else None
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        with open(os.path.join(directory, "ccx.log"), "wb") as log:
            proc = subprocess.Popen([_find_ccx(), "-i", base], cwd=directory, stdout=log, stderr=subprocess.STDOUT,
                                    env={**os.environ, "OMP_NUM_THREADS": str(os.cpu_count() or 1)}, creationflags=flags)
    except BaseException:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    job_id = str(uuid.uuid4())
    record = {"id": job_id, "doc": doc_name, "analysis": analysis.Name, "dir": directory, "base": base, "proc": proc,
              "started": time.monotonic(), "state": "running", "timed_out": False, "error": None, "signature": _signature(analysis),
              "applied": applied}
    record["timer"] = threading.Timer(SOLVE_TIMEOUT_S, _kill, [record, True])
    record["timer"].daemon = True
    record["timer"].start()
    _SOLVES[job_id] = record
    return {"job_id": job_id, "status": "running", "analysis": _reference(analysis), "timeout_s": SOLVE_TIMEOUT_S,
            "warnings": [_SOLVE_NOTE]}


def _finish(record, state, error=None):
    record["timer"].cancel()
    record["state"], record["error"] = state, error
    shutil.rmtree(record["dir"], ignore_errors=True)


def _reactions(dat_path):
    if not os.path.isfile(dat_path):
        return []
    with open(dat_path, errors="replace") as handle:
        text = handle.read()
    rows = _DAT_FORCE.findall(text)
    end = max((float(row[1]) for row in rows), default=0.0)     # one block per load increment: only full load counts
    return [{"set": name, "force_n": [float(x), float(y), float(z)]} for name, time_, x, y, z in rows if float(time_) == end]


_DAT_FREQUENCY = re.compile(r"^\s+(\d+)\s+[-+\dE.]+\s+[-+\dE.]+\s+([-+\dE.]+)\s+[-+\dE.]+\s*$", re.M)
_DAT_BUCKLING = re.compile(r"^\s+(\d+)\s+([-+\d.]+E[-+]\d+)\s*$", re.M)


def _load_modes(record, analysis, kind):
    """Frequencies or buckling factors from the .dat file. FreeCAD's frd import fails on equal frequencies, so no result
    objects are created; the numbers are stored on the analysis."""
    document = analysis.Document
    if FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Cannot load results during another caller's transaction", [{"document": document.Name}])
    path = os.path.join(record["dir"], record["base"] + ".dat")
    text = ""
    if os.path.isfile(path):
        with open(path, errors="replace") as handle:
            text = handle.read()
    title = "E I G E N V A L U E   O U T P U T" if kind == "frequency" else "B U C K L I N G   F A C T O R   O U T P U T"
    block = text.split(title, 1)[1] if title in text else ""
    block = block.split("P A R T I C I P A T I O N" if kind == "frequency" else "E I G E N V A L U E    N U M B E R", 1)[0]
    values = [float(value) for _, value in (_DAT_FREQUENCY if kind == "frequency" else _DAT_BUCKLING).findall(block)]
    if not values:
        raise BridgeError("solver_failed", f"ccx finished but no {kind} output was found", [_reference(analysis)])
    info = {"signature": record["signature"], "values": values, "solve_seconds": round(time.monotonic() - record["started"], 2),
            "ccx_version": _probe_runtime()["ccx"]["version"]}
    document.openTransaction("FEM solve results")
    try:
        if "McpSolveInfo" not in analysis.PropertiesList:
            analysis.addProperty("App::PropertyString", "McpSolveInfo", "FEM", "Solve metadata written by the MCP server")
        analysis.McpSolveInfo = json.dumps(info)
        document.recompute()
    except BaseException:
        document.abortTransaction()
        raise
    document.commitTransaction()
    return analysis


def _drop_increments(analysis, results):
    """Load increments are not time: keep only the result at full load."""
    document = analysis.Document
    for result in results[:-1]:
        mesh = result.Mesh
        document.removeObject(result.Name)
        if mesh is not None:
            document.removeObject(mesh.Name)
    del results[:-1]


def _load_results(record, analysis):
    from femtools import ccxtools

    document = analysis.Document
    if FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Cannot load results during another caller's transaction", [{"document": document.Name}])
    frd = os.path.join(record["dir"], record["base"] + ".frd")
    reactions = _reactions(os.path.join(record["dir"], record["base"] + ".dat"))
    if record.get("applied") is not None:     # contact: never hand out a result that is not in equilibrium
        total = [sum(item["force_n"][i] for item in reactions) for i in range(3)]
        applied, size = record["applied"]
        residual = math.sqrt(sum((total[i] + applied[i]) ** 2 for i in range(3)))
        if not reactions or residual > CONTACT_EQUILIBRIUM_TOLERANCE * size:
            raise BridgeError("solver_failed", f"The contact solution is not in equilibrium (reaction sum off by {residual:.4g} N of "
                              f"{size:.4g} N); no result was loaded. Try another element size or contact stiffness",
                              [_reference(analysis)])
    document.openTransaction("FEM solve results")
    try:
        fea = ccxtools.FemToolsCcx(analysis, _members(analysis, "solver")[0])
        fea.inp_file_name = os.path.join(record["dir"], record["base"] + ".inp")
        fea.purge_results()
        fea.load_results_ccxfrd()
        results = [m for m in analysis.Group if m.isDerivedFrom("Fem::FemResultObject")]
        if not results or not os.path.isfile(frd):
            raise BridgeError("solver_failed", "ccx finished but no result object could be read", [_reference(analysis)])
        info = {"signature": record["signature"], "reactions": reactions, "solve_seconds": round(time.monotonic() - record["started"], 2),
                "ccx_version": _probe_runtime()["ccx"]["version"]}
        if _transient(analysis) is None:
            _drop_increments(analysis, results)
        else:
            results.sort(key=lambda item: item.Time)
        results[-1].addProperty("App::PropertyString", "McpSolveInfo", "FEM", "Solve metadata written by the MCP server")
        results[-1].McpSolveInfo = json.dumps(info)
        document.recompute()
    except BaseException:
        document.abortTransaction()
        raise
    document.commitTransaction()
    return results[-1]


def _solver_error(log, contact=False):
    errors = [line.strip() for line in log.splitlines() if "*ERROR" in line or "too many cutbacks" in line.lower()][:3]
    singular = any(word in log.lower() for word in ("zero pivot", "singular", "negative pivot"))
    detail = "; ".join(errors) if errors else "no *ERROR line, see exit code"
    hint = " Likely cause: missing or insufficient fixed constraints (rigid body motion)." if singular else ""
    if contact and ("cutbacks" in log.lower() or "increment size smaller" in log.lower()):
        return detail[:500] + (" The contact did not converge: a part without support may be pulled or pushed off, the side load "
                               "may exceed friction, or try another element size or contact_stiffness_mpa_per_mm.")
    if "cutbacks" in log.lower() or "increment size smaller" in log.lower():
        hint += " The solver found no equilibrium: with a yield_curve the load is probably above what the material can carry."
    return detail[:500] + hint


def solve_status(doc_name: str, job_id: str) -> dict:
    """Poll a solve job; when ccx has ended the result is evaluated once and loaded into the analysis."""
    record = _SOLVES.get(job_id)
    if record is None or record["doc"] != doc_name:
        return {"job_id": job_id, "status": "unknown", "warnings": ["The job is not known to this FreeCAD process; inspect the analysis before retrying."]}
    if _running(record):
        code = record["proc"].poll()
        if code is None:
            return {"job_id": job_id, "status": "running", "elapsed_s": round(time.monotonic() - record["started"], 1),
                    "warnings": [_SOLVE_NOTE]}
        log_path = os.path.join(record["dir"], "ccx.log")
        log = open(log_path, errors="replace").read() if os.path.isfile(log_path) else ""
        analysis = _document(doc_name).getObject(record["analysis"])
        if record["timed_out"]:
            _finish(record, "failed", {"code": "timeout", "message": f"ccx was stopped after {SOLVE_TIMEOUT_S} s; use a coarser mesh"})
        elif analysis is None:
            _finish(record, "failed", {"code": "object_not_found", "message": "The analysis was deleted while the solve was running"})
        elif code != 0 or "*ERROR" in log or not os.path.isfile(os.path.join(
                record["dir"], record["base"] + (".dat" if _analysis_type(analysis) in ("frequency", "buckling") else ".frd"))):
            _finish(record, "failed", {"code": "solver_failed", "message": f"ccx exit {code}: {_solver_error(log, record.get('applied') is not None)}"})
        else:
            try:
                kind = _analysis_type(analysis)
                result = _load_modes(record, analysis, kind) if kind in ("frequency", "buckling") else _load_results(record, analysis)
            except BridgeError as error:
                _finish(record, "failed", {"code": error.code, "message": str(error)})
            except Exception as error:  # noqa: BLE001 - surfaced as a structured failure, document rolled back
                _finish(record, "failed", {"code": "operation_failed", "message": f"Result import failed: {error}"})
            else:
                record["result"] = _reference(result)
                _finish(record, "succeeded")
    status = {"job_id": job_id, "status": record["state"], "elapsed_s": round(time.monotonic() - record["started"], 1),
              "analysis": {"document": doc_name, "object": record["analysis"]}, "error": record["error"], "warnings": [_SOLVE_NOTE]}
    if record["state"] == "succeeded":
        status["result"] = record["result"]
    return status


def cancel_solve(doc_name: str, job_id: str) -> dict:
    """Stop a running ccx process and remove its temp directory; a finished job is reported unchanged."""
    record = _SOLVES.get(job_id)
    if record is None or record["doc"] != doc_name:
        return {"job_id": job_id, "status": "unknown", "cancellation": "unknown_job",
                "warnings": ["The job is not known to this FreeCAD process; inspect the analysis before retrying."]}
    if not _running(record):
        return {**solve_status(doc_name, job_id), "cancellation": "already_finished"}
    _kill(record)
    try:
        record["proc"].wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass
    _finish(record, "cancelled")
    return {"job_id": job_id, "status": "cancelled", "cancellation": "cancelled", "warnings": [_SOLVE_NOTE]}


def _peak(values, numbers, nodes):
    index = max(range(len(values)), key=values.__getitem__)
    point = nodes[numbers[index]]
    return {"value": float(values[index]), "node": int(numbers[index]), "location_mm": [float(point.x), float(point.y), float(point.z)]}


def _part_results(analysis, result, numbers, nodes):
    """Peak stress and displacement per bonded part; nodes of a glued face count for both parts."""
    shape = _bonded_shape(analysis)
    if shape is None or not result.vonMises:
        return []
    femmesh = _mesh_object(analysis).FemMesh
    index = {number: position for position, number in enumerate(numbers)}
    stress, moved = list(result.vonMises), list(result.DisplacementLengths)
    parts = []
    by_part = _part_nodes(femmesh, shape.Shape)[1] if _is_separate(shape) else None
    for position, (name, solid) in enumerate(zip(shape.McpBondedParts, shape.Shape.Solids)):
        found = [n for n, part in by_part.items() if part == position] if by_part is not None else femmesh.getNodesBySolid(solid)
        own = [number for number in found if number in index]
        if own:
            parts.append({"part": name,
                          "max_von_mises_mpa": _peak([stress[index[n]] for n in own], own, nodes),
                          "max_displacement_mm": _peak([moved[index[n]] for n in own], own, nodes)})
    return parts


def get_results(doc_name: str, analysis_name: str) -> dict:
    """Bounded read of the latest solve result: peak displacement and von Mises stress with location, reaction forces."""
    analysis = _analysis(doc_name, analysis_name)
    if _analysis_type(analysis) in ("frequency", "buckling"):
        return _mode_results(analysis)
    results = [m for m in analysis.Group if m.isDerivedFrom("Fem::FemResultObject")]
    if not results or not results[-1].NodeNumbers:
        raise BridgeError("results_missing", "The analysis has no result; run fem_solve and poll fem_solve_status", [_reference(analysis)])
    if _transient(analysis) is not None:
        results.sort(key=lambda item: item.Time)
    result = results[-1]
    info = json.loads(result.McpSolveInfo) if "McpSolveInfo" in result.PropertiesList and result.McpSolveInfo else {}
    nodes = result.Mesh.FemMesh.Nodes
    numbers = list(result.NodeNumbers)
    displacement = _peak(list(result.DisplacementLengths), numbers, nodes)
    vectors = list(result.DisplacementVectors)
    displacement["vector_mm"] = [float(vectors[numbers.index(displacement["node"])][i]) for i in range(3)]
    reactions = [{**item, "magnitude_n": math.sqrt(sum(c * c for c in item["force_n"]))} for item in info.get("reactions", [])]
    total = [sum(item["force_n"][i] for item in reactions) for i in range(3)]
    applied = sum(float(m.Force.getValueAs("N")) for m in _members(analysis, "force"))
    stale = _stale(analysis, info)
    warnings = [_SOLVE_NOTE, _RESULT_NOTE]
    if stale:
        warnings.append("The analysis changed after this result was computed; solve again before relying on it.")
    extra = {}
    if _analysis_type(analysis) == "thermomech" and result.Temperature:
        kelvin = list(result.Temperature)
        extra["temperature_c"] = {"min": round(min(kelvin) - _ZERO_C, 4), "max": round(max(kelvin) - _ZERO_C, 4)}
    if any(_plasticity(item) is not None for item in _members(analysis, "material")) and result.Peeq:
        peeq = _peak(list(result.Peeq), numbers, nodes)
        extra["max_equivalent_plastic_strain"] = peeq
        extra["yielded"] = peeq["value"] > 1e-6
        warnings.append("Plasticity is computed for loading only (isotropic hardening): no unloading, springback or fatigue.")
    if _transient(analysis) is not None:
        extra["time_s"] = float(result.Time)
        extra["history"] = [_history_row(item) for item in results]
    parts = [] if stale else _part_results(analysis, result, numbers, nodes)
    if parts:
        extra["parts"] = parts
    if _members(analysis, "contact"):
        extra["contacts"] = [{"reference": _reference(item), "friction_coefficient": _constraint_values(item, "contact")["friction_coefficient"],
                              "stiffness_mpa_per_mm": float(f"{_contact_stiffness(analysis, item):.6g}")}
                             for item in _members(analysis, "contact")]
        warnings.append("Contact is a penalty approximation: parts overlap by about contact pressure / stiffness and an open contact "
                        "may still carry a fraction of a percent of the load. Stresses at contact edges are mesh-dependent.")
    return {**extra, "reference": _reference(result), "analysis": _reference(analysis), "stale": stale,
            "max_displacement_mm": displacement,
            "max_von_mises_mpa": _peak(list(result.vonMises), numbers, nodes) if result.vonMises else None,
            "reaction_forces": reactions, "reaction_sum_n": total, "applied_force_constraints_n": applied,
            "solve_seconds": info.get("solve_seconds"), "ccx_version": info.get("ccx_version"), "warnings": warnings}


def _history_row(result):
    kelvin = list(result.Temperature)
    return {"time_s": round(float(result.Time), 6),
            "temperature_min_c": round(min(kelvin) - _ZERO_C, 4) if kelvin else None,
            "temperature_max_c": round(max(kelvin) - _ZERO_C, 4) if kelvin else None,
            "max_displacement_mm": float(max(result.DisplacementLengths)) if result.DisplacementLengths else None,
            "max_von_mises_mpa": float(max(result.vonMises)) if result.vonMises else None}


def _mode_results(analysis):
    kind = _analysis_type(analysis)
    text = analysis.McpSolveInfo if "McpSolveInfo" in analysis.PropertiesList else ""
    if not text:
        raise BridgeError("results_missing", "The analysis has no result; run fem_solve and poll fem_solve_status", [_reference(analysis)])
    info = json.loads(text)
    stale = _stale(analysis, info)
    warnings = [_SOLVE_NOTE, _RESULT_NOTE]
    result = {"reference": _reference(analysis), "analysis": _reference(analysis), "analysis_type": kind, "stale": stale,
              "solve_seconds": info.get("solve_seconds"), "ccx_version": info.get("ccx_version"), "warnings": warnings}
    if kind == "frequency":
        result["modes"] = [{"mode": i + 1, "frequency_hz": value} for i, value in enumerate(info["values"])]
    else:
        result["buckling_factors"] = info["values"]
        forces = [float(m.Force.getValueAs("N")) for m in _members(analysis, "force")]
        result["applied_force_constraints_n"] = sum(forces)
        warnings.append("Buckling factor times the applied loads is the ideal linear buckling load; real parts buckle earlier.")
    if stale:
        warnings.append("The analysis changed after this result was computed; solve again before relying on it.")
    return result


_FIELDS = {"von_mises": "MPa", "displacement": "mm", "temperature": "degC"}
_AUTO_DEFORMATION = 0.05   # largest drawn displacement as a fraction of the mesh bounding box diagonal


def show_results(doc_name: str, analysis_name: str, field: str = "von_mises", deformation_scale: float = None,
                 view: str = "isometric", width: int = 800, height: int = 600, keep_visible: bool = False) -> dict:
    """Picture of the latest result: mesh coloured by the field (blue = minimum, green = middle, red = maximum), deformed.

    GUI only: no recompute and no Undo entry. Unless keep_visible, object visibility and the deformation are restored; the
    hidden result mesh keeps the node colours (FreeCAD 1.1.4 offers no safe way to remove them).
    """
    from freecad_ai_bridge import geometry_ops

    if field not in _FIELDS:
        raise BridgeError("invalid_arguments", f"field must be one of {sorted(_FIELDS)}")
    if not FreeCAD.GuiUp:
        raise BridgeError("gui_unavailable", "A result picture needs the FreeCAD GUI")
    analysis = _analysis(doc_name, analysis_name)
    if _analysis_type(analysis) not in ("static", "thermomech"):
        raise BridgeError("unsupported_feature", "Result pictures exist only for static and thermomech analyses; use fem_get_results")
    if field == "temperature" and _analysis_type(analysis) != "thermomech":
        raise BridgeError("invalid_arguments", "field temperature needs a thermomech analysis")
    results = [m for m in analysis.Group if m.isDerivedFrom("Fem::FemResultObject")]
    result = max(results, key=lambda item: item.Time) if results else None
    if result is None or not result.NodeNumbers or result.Mesh is None:
        raise BridgeError("results_missing", "The analysis has no result; run fem_solve and poll fem_solve_status", [_reference(analysis)])
    if field == "temperature":
        values = [value - _ZERO_C for value in result.Temperature]
    else:
        values = list(result.vonMises if field == "von_mises" else result.DisplacementLengths)
    if not values:
        raise BridgeError("results_missing", f"The result has no {field} values", [_reference(result)])
    low, high = min(values), max(values)
    largest = max(result.DisplacementLengths)
    if deformation_scale is None:
        diagonal = result.Mesh.FemMesh.BoundBox.DiagonalLength
        scale = float(f"{_AUTO_DEFORMATION * diagonal / largest:.2g}") if largest > 0 else 0.0
    else:
        scale = _number(deformation_scale, "deformation_scale", 0.0, 1e9)
    info = json.loads(result.McpSolveInfo) if "McpSolveInfo" in result.PropertiesList and result.McpSolveInfo else {}
    stale = _stale(analysis, info)
    document = analysis.Document
    mesh = result.Mesh
    provider = mesh.ViewObject
    visibility = [(obj, obj.ViewObject.Visibility) for obj in document.Objects if getattr(obj, "ViewObject", None)]
    captured = False
    try:
        for obj, _ in visibility:
            obj.ViewObject.Visibility = obj == mesh
        middle = (low + high) / 2.0
        # FreeCAD colours scalars around zero (blue below, green at zero, red above): centre the values on the mid range.
        provider.setNodeColorByScalars(result.NodeNumbers, [float(value - middle) for value in values])
        provider.setNodeDisplacementByVectors(result.NodeNumbers, result.DisplacementVectors)
        provider.applyDisplacement(scale)
        shot = geometry_ops.capture_view(doc_name, width, height, view)
        captured = True
    finally:
        if not (keep_visible and captured):
            provider.applyDisplacement(0.0)
            for obj, visible in visibility:
                obj.ViewObject.Visibility = visible
    warnings = [_SOLVE_NOTE, _RESULT_NOTE]
    if scale not in (0.0, 1.0):
        warnings.append(f"The deformation is drawn {scale:g} times enlarged.")
    if stale:
        warnings.append("The analysis changed after this result was computed; solve again before relying on it.")
    return {"reference": _reference(result), "analysis": _reference(analysis), "field": field, "unit": _FIELDS[field],
            "minimum": float(low), "maximum": float(high),
            "legend": [{"color": "blue", "value": float(low)}, {"color": "green", "value": float(middle)},
                       {"color": "red", "value": float(high)}],
            "deformation_scale": scale, "stale": stale, "kept_visible": bool(keep_visible), "view": view,
            "image_base64": shot["image_base64"], "format": "png", "width": width, "height": height, "warnings": warnings}
