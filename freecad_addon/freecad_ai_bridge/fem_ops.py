"""FEM (stage 15): runtime probe (15a), analysis setup (15b: analysis, material, constraints, inspection), Gmsh mesh (15c).

The probe reports whether the FEM workbench, CalculiX (ccx) and Gmsh are usable. Everything is imported lazily so
FreeCAD without FEM keeps loading the bridge unchanged. Probe results are cached for the process lifetime.
15b builds and edits analysis objects. 15c runs Gmsh as an external process in its own temp directory (removed afterwards,
with timeout and an element limit); there is still no solver run (15d).
Units: lengths mm, forces N, pressures/stiffness MPa, density kg/m^3. Quantities are always passed with a unit
string, never as a bare number (a bare Force value would be read as mN).
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference

OPERATIONS = ("fem_create_analysis", "fem_set_material", "fem_add_constraint", "fem_edit_constraint", "fem_inspect",
              "fem_create_mesh", "fem_mesh_info")
CONSTRAINT_KINDS = ("fixed", "force", "pressure", "gravity")
MAX_ANALYSES = 16
MAX_CONSTRAINTS = 64
MAX_REFERENCES = 256
MAX_MESH_ELEMENTS = 500_000      # F2: refused before the run (estimate) and after it (actual count)
MESH_TIMEOUT_S = 600             # F2: Gmsh is killed after this
MAX_QUALITY_SAMPLES = 100_000    # element-quality statistics are sampled beyond this
_TET_VOLUME_FACTOR = 0.1179      # volume of a regular tetrahedron with edge 1 (1 / (6 sqrt 2)), for the element estimate
_MATERIAL_PRESETS = {"steel": ("Steel", 210000.0, 0.3, 7850.0), "aluminium": ("Aluminium", 70000.0, 0.33, 2700.0)}
_TYPE_KINDS = {"Fem::ConstraintFixed": "fixed", "Fem::ConstraintForce": "force", "Fem::ConstraintPressure": "pressure",
               "Fem::ConstraintSelfWeight": "gravity"}
_DEFAULT_NAMES = {"fixed": "Fixed", "force": "Force", "pressure": "Pressure", "gravity": "SelfWeight"}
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
        "stage": "15c",
        "status": "analysis_setup_and_mesh",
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
    return values


def _constraint_summary(obj, kind):
    references = [{"object": item[0].Name, "subelements": list(item[1])} for item in obj.References] if kind != "gravity" else []
    return {"reference": _reference(obj), "label": obj.Label, "kind": kind, "references": references,
            **_constraint_values(obj, kind)}


def _material_values(obj):
    card = dict(obj.Material)

    def quantity(key, unit):
        # unit conversion through FreeCAD base units adds float noise (7850.000000000001); report 9 significant digits
        return float(f"{float(FreeCAD.Units.Quantity(card[key]).getValueAs(unit)):.9g}") if key in card else None

    return {"reference": _reference(obj), "label": obj.Label, "name": card.get("Name"),
            "youngs_modulus_mpa": quantity("YoungsModulus", "MPa"), "poisson_ratio": float(card["PoissonRatio"]) if "PoissonRatio" in card else None,
            "density_kg_m3": quantity("Density", "kg/m^3")}


def create_analysis(doc_name: str, name: str = "Analysis") -> dict:
    """Create a FEM analysis with a CalculiX (ccxtools) solver set to linear static analysis."""
    objects_fem = _fem()
    document = _document(doc_name)
    label = _label(name, "Analysis")
    if sum(1 for obj in document.Objects if obj.TypeId == "Fem::FemAnalysis") >= MAX_ANALYSES:
        raise BridgeError("limit_exceeded", f"At most {MAX_ANALYSES} analyses per document")
    analysis = objects_fem.makeAnalysis(document, "Analysis")
    analysis.Label = label
    solver = objects_fem.makeSolverCalculiXCcxTools(document, "Solver")
    analysis.addObject(solver)
    return {"reference": _reference(analysis), "label": analysis.Label, "solver": _reference(solver),
            "analysis_type": str(solver.AnalysisType), "warnings": [_DISCLAIMER]}


def set_material(doc_name: str, analysis_name: str, preset: str = None, youngs_modulus_mpa: float = None,
                 poisson_ratio: float = None, density_kg_m3: float = None, name: str = None) -> dict:
    """Set the single solid material of an analysis from a preset or explicit values; an existing one is updated."""
    objects_fem = _fem()
    analysis = _analysis(doc_name, analysis_name)
    explicit = (youngs_modulus_mpa, poisson_ratio, density_kg_m3)
    if preset is not None:
        if any(value is not None for value in explicit):
            raise BridgeError("invalid_arguments", "Give either preset or explicit values, not both")
        if preset not in _MATERIAL_PRESETS:
            raise BridgeError("invalid_arguments", f"preset must be one of {sorted(_MATERIAL_PRESETS)}")
        card_name, modulus, poisson, density = _MATERIAL_PRESETS[preset]
    else:
        if any(value is None for value in explicit):
            raise BridgeError("invalid_arguments", "Without a preset, youngs_modulus_mpa, poisson_ratio and density_kg_m3 are all required")
        card_name = "Custom"
        modulus = _positive(youngs_modulus_mpa, "youngs_modulus_mpa", 1e8)
        poisson = _number(poisson_ratio, "poisson_ratio", 0.0, 0.5)
        if not 0.0 < poisson < 0.5:
            raise BridgeError("invalid_arguments", "poisson_ratio must be greater than 0 and less than 0.5")
        density = _positive(density_kg_m3, "density_kg_m3", 1e5)
    card = {"Name": card_name, "YoungsModulus": f"{modulus!r} MPa", "PoissonRatio": repr(poisson), "Density": f"{density!r} kg/m^3"}
    existing = _members(analysis, "material")
    updated = bool(existing)
    if existing:
        material = existing[0]
    else:
        material = objects_fem.makeMaterialSolid(_document(doc_name), "Material")
        analysis.addObject(material)
    material.Material = card
    if name is not None:
        material.Label = _label(name, "Material")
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


def _check_inputs(kind, force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse):
    allowed = {"force_n": (force_n, "force"), "pressure_mpa": (pressure_mpa, "pressure"), "acceleration_m_s2": (acceleration_m_s2, "gravity"),
               "references": (references, ("fixed", "force", "pressure")), "direction": (direction, "force"),
               "reverse": (reverse, ("force", "pressure"))}
    for label, (value, kinds) in allowed.items():
        if value is not None and kind not in ((kinds,) if isinstance(kinds, str) else kinds):
            raise BridgeError("invalid_arguments", f"{label} does not apply to a {kind} constraint")
    if reverse is not None and not isinstance(reverse, bool):
        raise BridgeError("invalid_arguments", "reverse must be a boolean")


def add_constraint(doc_name: str, analysis_name: str, kind: str, references: list = None, force_n: float = None,
                   pressure_mpa: float = None, acceleration_m_s2: float = None, direction: dict = None,
                   reverse: bool = None, name: str = None) -> dict:
    """Add a fixed, force, pressure or self-weight constraint to an analysis (faces are revision-checked selections)."""
    objects_fem = _fem()
    analysis = _analysis(doc_name, analysis_name)
    if kind not in CONSTRAINT_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {list(CONSTRAINT_KINDS)}")
    _check_inputs(kind, force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse)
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
    maker = {"fixed": objects_fem.makeConstraintFixed, "force": objects_fem.makeConstraintForce,
             "pressure": objects_fem.makeConstraintPressure, "gravity": objects_fem.makeConstraintSelfWeight}[kind]
    constraint = maker(_document(doc_name), _DEFAULT_NAMES[kind])
    analysis.addObject(constraint)
    constraint.Label = _label(name, _DEFAULT_NAMES[kind])
    if target is not None:
        constraint.References = [(target[0], tuple(target[1]))]
    if direction_target is not None:
        constraint.Direction = (direction_target[0], [direction_target[1]])
    _apply_value(constraint, kind, force_n, pressure_mpa, acceleration_m_s2, reverse)
    warnings = [_DISCLAIMER]
    if kind == "force" and direction is None:
        warnings.append("No direction given: the force acts along the face normal (tension/compression, not bending).")
    return {**_constraint_summary(constraint, kind), "analysis": _reference(analysis), "warnings": warnings}


def edit_constraint(doc_name: str, obj_name: str, force_n: float = None, pressure_mpa: float = None,
                    acceleration_m_s2: float = None, references: list = None, direction: dict = None,
                    reverse: bool = None) -> dict:
    """Change value, faces, direction or orientation of an existing constraint; the kind is fixed."""
    constraint, kind = _constraint(doc_name, obj_name)
    _check_inputs(kind, force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse)
    if all(value is None for value in (force_n, pressure_mpa, acceleration_m_s2, references, direction, reverse)):
        raise BridgeError("invalid_arguments", "Nothing to change", [_reference(constraint)])
    target = _face_references(doc_name, references) if references is not None else None
    direction_target = _direction(doc_name, direction) if direction is not None else None
    if target is not None:
        constraint.References = [(target[0], tuple(target[1]))]
    if direction_target is not None:
        constraint.Direction = (direction_target[0], [direction_target[1]])
    _apply_value(constraint, kind, force_n, pressure_mpa, acceleration_m_s2, reverse)
    return {**_constraint_summary(constraint, kind), "warnings": [_DISCLAIMER]}


def inspect_analysis(doc_name: str, analysis_name: str) -> dict:
    """Bounded read of an analysis: solver, material, constraints and setup warnings; no recompute."""
    analysis = _analysis(doc_name, analysis_name)
    solvers = _members(analysis, "solver")
    materials = _members(analysis, "material")
    meshes = _members(analysis, "mesh")
    constraints = [_constraint_summary(member, _kind(member)) for member in analysis.Group if _kind(member) in CONSTRAINT_KINDS]
    other = [{"reference": _reference(member), "type": member.TypeId} for member in analysis.Group
             if _kind(member) not in ("solver", "material", "mesh", *CONSTRAINT_KINDS)][:MAX_CONSTRAINTS]
    warnings = [_DISCLAIMER]
    if not materials:
        warnings.append("No material set.")
    if not any(item["kind"] == "fixed" for item in constraints):
        warnings.append("No fixed constraint: a static solve would be singular.")
    if not any(item["kind"] in ("force", "pressure", "gravity") for item in constraints):
        warnings.append("No load constraint (force, pressure or gravity).")
    return {"reference": _reference(analysis), "label": analysis.Label,
            "solver": {"reference": _reference(solvers[0]), "analysis_type": str(solvers[0].AnalysisType)} if solvers else None,
            "material": _material_values(materials[0]) if materials else None,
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
    try:
        tools = gmshtools.GmshTools(mesh)
        tools.gmsh_bin = gmsh
        tools.update_mesh_data()
        tools.get_tmp_file_paths(param_working_dir=directory, create=False)
        tools.write_gmsh_input_files()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        try:
            done = subprocess.run([gmsh, "-", tools.temp_file_geo], input="", capture_output=True, text=True,
                                  timeout=MESH_TIMEOUT_S, creationflags=flags, check=False, cwd=directory)
        except subprocess.TimeoutExpired as error:
            raise BridgeError("timeout", f"Gmsh was stopped after {MESH_TIMEOUT_S} s; use a larger element size",
                              [_reference(mesh)]) from error
        if done.returncode != 0 or not os.path.isfile(tools.temp_file_mesh):
            detail = "".join(line for line in (done.stderr or done.stdout or "").splitlines(True) if line.strip())[-600:]
            raise BridgeError("operation_failed", f"Gmsh produced no mesh (exit {done.returncode}): {detail}", [_reference(mesh)])
        tools.update_properties()
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def create_mesh(doc_name: str, analysis_name: str, shape_name: str, max_element_size_mm: float,
                min_element_size_mm: float = None, element_order: str = "2nd") -> dict:
    """Create or regenerate the Gmsh tetrahedral volume mesh of an analysis (one mesh per analysis)."""
    objects_fem = _fem()
    analysis = _analysis(doc_name, analysis_name)
    shape_obj = _object(doc_name, shape_name)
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
    mesh = _mesh_object(analysis)
    updated = mesh is not None
    if mesh is None:
        mesh = objects_fem.makeMeshGmsh(_document(doc_name), "Mesh")
        analysis.addObject(mesh)
    mesh.Shape = shape_obj
    mesh.CharacteristicLengthMax = f"{largest!r} mm"
    mesh.CharacteristicLengthMin = f"{smallest!r} mm"
    mesh.ElementOrder = element_order
    _run_gmsh(mesh)
    if mesh.FemMesh.VolumeCount == 0:
        raise BridgeError("operation_failed", "Gmsh returned no volume elements", [_reference(shape_obj)])
    if mesh.FemMesh.VolumeCount > MAX_MESH_ELEMENTS:
        raise BridgeError("limit_exceeded", f"The mesh has {mesh.FemMesh.VolumeCount} elements; at most {MAX_MESH_ELEMENTS} are allowed",
                          [_reference(mesh)])
    warnings = [_DISCLAIMER]
    foreign = sorted({item[0].Name for member in analysis.Group if _kind(member) in ("fixed", "force", "pressure")
                      for item in member.References if item[0] is not shape_obj})
    if foreign:
        warnings.append(f"Constraints reference other objects than the meshed shape: {foreign}")
    return {**_mesh_summary(mesh), "updated": updated, "analysis": _reference(analysis), "warnings": warnings}


def mesh_info(doc_name: str, analysis_name: str) -> dict:
    """Bounded read of the analysis mesh: counts, sizes, volume check and element quality; no recompute."""
    analysis = _analysis(doc_name, analysis_name)
    mesh = _mesh_object(analysis)
    if mesh is None or mesh.FemMesh.NodeCount == 0:
        raise BridgeError("mesh_missing", "The analysis has no mesh yet; run fem_create_mesh", [_reference(analysis)])
    return {**_mesh_summary(mesh), "analysis": _reference(analysis), "warnings": [_DISCLAIMER]}
