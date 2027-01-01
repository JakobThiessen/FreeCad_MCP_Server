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
import json
import math
import os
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
from freecad_ai_bridge.fem_support import (
    CONSTRAINT_KINDS,
    MESH_TIMEOUT_S,  # noqa: F401 - used through this module
    THERMAL_KINDS,
    _AUTO_DEFORMATION,
    _DAT_BUCKLING,
    _DAT_FREQUENCY,
    _DEFAULT_NAMES,
    _DISCLAIMER,
    _FIELDS,
    _MATERIAL_PRESETS,
    _RESULT_NOTE,
    _SOLVES,
    _SOLVE_NOTE,
    _TET_VOLUME_FACTOR,
    _THERMAL_FIELDS,
    _THERMAL_PRESETS,
    _ZERO_C,
    _analysis,
    _analysis_type,
    _apply_contact,
    _apply_thermal,
    _apply_value,
    _bonded,
    _bonded_shape,
    _check_contact_values,
    _check_inputs,
    _check_thermal,
    _check_yield_curve,
    _cleanup_solves,
    _constraint,
    _constraint_summary,
    _constraint_values,
    _contact_faces,
    _contact_input,
    _contact_shape,
    _contact_stiffness,
    _default_material,
    _direction,
    _drop_increments,
    _face_references,
    _fem,
    _find_ccx,
    _find_gmsh,
    _finish,
    _history_row,
    _initial_temperature,
    _interfaces,
    _is_separate,
    _kill,
    _kind,
    _label,
    _material_solids,
    _material_values,
    _members,
    _mesh_object,
    _mesh_summary,
    _mode_results,
    _nonlinear,
    _number,
    _part_results,
    _peak,
    _plasticity,
    _positive,
    _problems,
    _reactions,
    _regions,
    _run_gmsh,
    _run_version,
    _running,
    _set_plasticity,
    _shape_fingerprint,
    _signature,
    _solver_error,
    _stale,
    _sync_solver,
    _transient,
)

OPERATIONS = ("fem_create_analysis", "fem_set_material", "fem_add_constraint", "fem_edit_constraint", "fem_inspect",
              "fem_create_mesh", "fem_mesh_info", "fem_check", "fem_solve", "fem_solve_status", "fem_cancel_solve",
              "fem_get_results", "fem_show_results")
ANALYSIS_TYPES = ("static", "frequency", "buckling", "thermomech")
MAX_ANALYSES = 16
MAX_CONSTRAINTS = 64
MAX_MESH_ELEMENTS = 500_000      # F2: refused before the run (estimate) and after it (actual count)
CONTACT_EQUILIBRIUM_TOLERANCE = 0.02   # reaction sum against applied load; a result beyond it is rejected

_CACHE: dict | None = None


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
MAX_TIME_STEPS = 100             # transient heat: one result object per step
MAX_RUNNING_SOLVES = 2
MAX_SOLVE_RECORDS = 64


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


atexit.register(_cleanup_solves)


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
