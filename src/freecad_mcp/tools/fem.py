"""MCP tools: fem."""

import base64
import xmlrpc.client
from typing import Annotated, Literal
from mcp.server.mcpserver import Image
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    DrawingName,
    JobId,
    SubelementSelection,
    _call,
    mcp,
)


# --- FEM (stage 15b; opt-in toolset "fem", see schema.OPT_IN_TOOLSETS): analysis setup only, no mesh or solver yet ---
FemAnalysisName = Annotated[DrawingName, Field(description="Internal Name of a FEM analysis created by fem_create_analysis.")]
FemFaces = Annotated[list[SubelementSelection] | None, Field(
    description="Revision-checked face selections of ONE solid object from select_subelement/list_subelements (1..256, no duplicates); requery after any document change.")]
FemDirection = Annotated[SubelementSelection | None, Field(
    description="Revision-checked straight edge or planar face of a solid that defines the force direction; omit for the face normal (tension/compression).")]
FemForce = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e12, description="Force magnitude in N (>0, <=1e12).")]
FemPressure = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Pressure in MPa (>0, <=1e6); acts into the face unless reverse is true.")]
FemAcceleration = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Self-weight acceleration in m/s^2 (>0), acting along -Z; default 9.80665.")]
FemReverse = Annotated[bool | None, Field(strict=True, description="Reverse the load direction; force and pressure only.")]
FemFriction = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1, description="contact only: Coulomb friction coefficient; 0 or omitted on add = frictionless sliding.")]
FemContactStiffness = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e9, description="contact only: penalty stiffness in MPa/mm; omit for 0.1 * E / max element size.")]


def _fem_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.fem_ops", function, **arguments)
        references = [result["reference"]] if "reference" in result else []
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


FemTemperature = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-273.15, le=5000, description="Temperature in degC.")]
FemHeatFlux = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-1e9, le=1e9, description="Heat flux in W/m^2, positive into the part.")]
FemFilm = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Film (heat transfer) coefficient in W/(m^2 K); still air about 5..25.")]


@mcp.tool()
def fem_create_analysis(
        doc_name: DrawingName, name: DrawingName = "Analysis",
        analysis_type: Annotated[Literal["static", "frequency", "buckling", "thermomech"], Field(description="static: displacement and stress; frequency: natural frequencies; buckling: linear buckling factors of the loads; thermomech: stationary temperatures and thermal stress.")] = "static",
        mode_count: Annotated[int | None, Field(strict=True, ge=1, le=50, description="frequency (default 6) or buckling (default 3): number of modes.")] = None,
        nonlinear_geometry: Annotated[bool, Field(strict=True, description="Large deflections (static or thermomech): stiffness follows the deformed shape; use when deflection is not small against thickness.")] = False,
        initial_temperature_c: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-273.15, le=5000, description="thermomech: stress-free start temperature in degC (default 20).")] = None,
        duration_s: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e7, description="thermomech: makes the heat problem transient, simulated time in s (with time_step_s).")] = None,
        time_step_s: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e7, description="Fixed time step in s; duration_s must be 1..100 whole steps. One result per step.")] = None,
) -> ContractResponse:
    """Create a FEM analysis with a CalculiX solver (units mm/N/MPa/degC): static (optionally large deflection), natural
    frequencies, linear buckling, or heat (stationary, or transient with duration_s) with thermal stress. Materials are linear elastic unless
    fem_set_material gets a yield_curve. Parts that may separate or slide: static only, see fem_create_mesh joint='separate'.

    Setup only: no mesh and no solver run yet. Name sets the Label; use the returned internal names for follow-up calls.
    Results of a later solve are solver observations, not a strength approval.
    """
    return _fem_call("create_analysis", doc_name=doc_name, name=name, analysis_type=analysis_type, mode_count=mode_count,
                     nonlinear_geometry=nonlinear_geometry, initial_temperature_c=initial_temperature_c,
                     duration_s=duration_s, time_step_s=time_step_s)


@mcp.tool()
def fem_set_material(
        doc_name: DrawingName, analysis_name: FemAnalysisName,
        preset: Annotated[Literal["steel", "aluminium"] | None, Field(description="Preset: steel (E 210000 MPa, nu 0.3, 7850 kg/m^3) or aluminium (70000, 0.33, 2700); exclusive with explicit values.")] = None,
        youngs_modulus_mpa: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e8, description="Young's modulus E in MPa; with poisson_ratio and density_kg_m3 when no preset.")] = None,
        poisson_ratio: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, lt=0.5, description="Poisson's ratio, strictly between 0 and 0.5.")] = None,
        density_kg_m3: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e5, description="Density in kg/m^3.")] = None,
        name: Annotated[DrawingName | None, Field(description="Optional Label for the material object.")] = None,
        thermal_conductivity_w_mk: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e4, description="W/(m K); thermomech, with the two other thermal values when no preset (steel 50, aluminium 167).")] = None,
        expansion_coefficient_um_mk: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e3, description="Thermal expansion in um/(m K) (steel 12, aluminium 23.4).")] = None,
        specific_heat_j_kgk: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e5, description="J/(kg K) (steel 470, aluminium 900).")] = None,
        parts: Annotated[list[DrawingName] | None, Field(min_length=1, max_length=20, description="Bonded analyses: give this material only to these parts (names from shape_names); mesh first. Without parts: the material of everything else.")] = None,
        yield_curve: Annotated[list[Annotated[list[float], Field(min_length=2, max_length=2)]] | None, Field(max_length=20, description="Plasticity (static/thermomech): [stress_mpa, plastic_strain] points, first at strain 0 = yield strength, e.g. [[235, 0], [360, 0.2]]. Take the values from the material's data; omitted means linear elastic.")] = None,
) -> ContractResponse:
    """Set the single isotropic solid material of an analysis from a preset or explicit E, nu and density.

    Without parts the material applies to the whole model; calling again replaces the definition (data.updated true), so a yield_curve
    that is not given again is removed.
    Invalid values (E <= 0, nu <= 0 or >= 0.5, density <= 0) are rejected before any change.
    """
    return _fem_call("set_material", doc_name=doc_name, analysis_name=analysis_name, preset=preset,
                     youngs_modulus_mpa=youngs_modulus_mpa, poisson_ratio=poisson_ratio, density_kg_m3=density_kg_m3, name=name,
                     thermal_conductivity_w_mk=thermal_conductivity_w_mk, expansion_coefficient_um_mk=expansion_coefficient_um_mk,
                     specific_heat_j_kgk=specific_heat_j_kgk, yield_curve=yield_curve,
                     parts=parts)


@mcp.tool()
def fem_add_constraint(
        doc_name: DrawingName, analysis_name: FemAnalysisName,
        kind: Annotated[Literal["fixed", "force", "pressure", "gravity", "temperature", "heat_flux", "convection", "contact"], Field(description="contact (static only): exactly 2 touching planar faces [slave, master] of two parts meshed with joint='separate'; they may open and slide. fixed: all displacements locked on the faces; force: total force in N on the faces; pressure: MPa on the faces; gravity: self-weight (needs density). thermomech only: temperature (temperature_c), heat_flux (W/m^2, positive into the part), convection (film coefficient and ambient temperature).")],
        references: FemFaces = None, force_n: FemForce = None, pressure_mpa: FemPressure = None,
        acceleration_m_s2: FemAcceleration = None, direction: FemDirection = None, reverse: FemReverse = None,
        name: Annotated[DrawingName | None, Field(description="Optional Label for the constraint.")] = None,
        temperature_c: FemTemperature = None, heat_flux_w_m2: FemHeatFlux = None,
        film_coefficient_w_m2k: FemFilm = None, ambient_temperature_c: FemTemperature = None,
        friction_coefficient: FemFriction = None, contact_stiffness_mpa_per_mm: FemContactStiffness = None,
) -> ContractResponse:
    """Add a contact, fixed, force, pressure, self-weight or thermal constraint to an analysis.

    fixed/force/pressure require references (faces); force requires force_n, pressure requires pressure_mpa. Without a
    direction a force acts along the face normal (tension/compression, not bending) - a warning says so. Gravity takes
    no references and allows one per analysis. Quantities are carried with units (N, MPa, m/s^2), never as bare numbers.
    Stale or foreign face selections are rejected without leaving objects behind.

    Contact: every touching face pair needs one; a part without a fixed face needs friction on all its contacts and must be
    pressed on by a load. Not with gravity, yield_curve, nonlinear_geometry or other analysis types.
    """
    return _fem_call("add_constraint", doc_name=doc_name, analysis_name=analysis_name, kind=kind,
                     references=[item.model_dump() for item in references] if references is not None else None,
                     force_n=force_n, pressure_mpa=pressure_mpa, acceleration_m_s2=acceleration_m_s2,
                     direction=direction.model_dump() if direction is not None else None, reverse=reverse, name=name,
                     temperature_c=temperature_c, heat_flux_w_m2=heat_flux_w_m2, film_coefficient_w_m2k=film_coefficient_w_m2k,
                     ambient_temperature_c=ambient_temperature_c, friction_coefficient=friction_coefficient,
                     contact_stiffness_mpa_per_mm=contact_stiffness_mpa_per_mm)


@mcp.tool()
def fem_edit_constraint(
        doc_name: DrawingName, obj_name: Annotated[DrawingName, Field(description="Internal Name of a FEM constraint returned by fem_add_constraint.")],
        references: FemFaces = None, force_n: FemForce = None, pressure_mpa: FemPressure = None,
        acceleration_m_s2: FemAcceleration = None, direction: FemDirection = None, reverse: FemReverse = None,
        temperature_c: FemTemperature = None, heat_flux_w_m2: FemHeatFlux = None,
        film_coefficient_w_m2k: FemFilm = None, ambient_temperature_c: FemTemperature = None,
        friction_coefficient: FemFriction = None, contact_stiffness_mpa_per_mm: FemContactStiffness = None,
) -> ContractResponse:
    """Change value, faces, direction or orientation of an existing constraint; its kind cannot change.

    Only fields that apply to the constraint kind are accepted; at least one must be given. The change takes effect
    in the next mesh/solve. To delete a constraint use preview_delete/delete_objects (analysis membership is not a dependency).
    """
    return _fem_call("edit_constraint", doc_name=doc_name, obj_name=obj_name, force_n=force_n, pressure_mpa=pressure_mpa,
                     acceleration_m_s2=acceleration_m_s2,
                     references=[item.model_dump() for item in references] if references is not None else None,
                     direction=direction.model_dump() if direction is not None else None, reverse=reverse,
                     temperature_c=temperature_c, heat_flux_w_m2=heat_flux_w_m2, film_coefficient_w_m2k=film_coefficient_w_m2k,
                     ambient_temperature_c=ambient_temperature_c, friction_coefficient=friction_coefficient,
                     contact_stiffness_mpa_per_mm=contact_stiffness_mpa_per_mm)


@mcp.tool()
def fem_inspect(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Read an analysis: solver type, material values, constraints with faces/values/direction, and setup warnings.

    Warnings name a missing material, a missing fixed constraint (a static solve would be singular) and a missing
    load. Read-only, no recompute; the answer is bounded.
    """
    return _fem_call("inspect_analysis", doc_name=doc_name, analysis_name=analysis_name)


class MeshRefinement(BaseModel):
    """Smaller elements at chosen faces, e.g. a fillet or a hole where the stress peaks."""
    model_config = ConfigDict(extra="forbid")

    references: Annotated[list[SubelementSelection], Field(min_length=1, max_length=256, description="Face selections of the meshed shape.")]
    element_size_mm: Annotated[float, Field(gt=0, le=1e6, allow_inf_nan=False, description="Element size there, below the maximum.")]


@mcp.tool()
def fem_create_mesh(
        doc_name: DrawingName, analysis_name: FemAnalysisName,
        max_element_size_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Maximum element edge length in mm; refused when about 500000 elements or more would result.")],
        shape_name: Annotated[DrawingName | None, Field(description="Internal Name of the Part/PartDesign solid to mesh (not a FEM object); constraints should reference the same object.")] = None,
        min_element_size_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Optional minimum element size in mm, not above the maximum.")] = None,
        element_order: Annotated[Literal["1st", "2nd"], Field(description="1st: linear tetrahedra (Tet4); 2nd: quadratic (Tet10, default, recommended for bending).")] = "2nd",
        shape_names: Annotated[list[DrawingName] | None, Field(min_length=2, max_length=20, description="Instead of shape_name: touching, not overlapping single solids that are glued ideally (shared nodes). Add constraints afterwards on the returned data.shape object; its face list also contains the glued faces, so pick by position.")] = None,
        refine: Annotated[list[MeshRefinement] | None, Field(min_length=1, max_length=16, description="Local refinements at faces; each call replaces earlier ones.")] = None,
        joint: Annotated[Literal["bonded", "separate"] | None, Field(description="With shape_names: bonded (default, glued) or separate (parts keep own nodes for contact constraints; data.interfaces lists the touching face pairs).")] = None,
) -> ContractResponse:
    """Create or regenerate the Gmsh tetrahedral volume mesh of an analysis (one mesh per analysis).

    Gmsh runs as an external process in a private temp directory that is removed afterwards; it is stopped after 600 s
    (code timeout). The call blocks the FreeCAD GUI thread and the default 30 s GUI wait (FREECAD_MCP_GUI_TIMEOUT_SECONDS) may
    be too short for fine meshes: raise it instead of repeating the call. Errors leave no mesh object behind.
    Calling again updates the existing mesh (data.updated true).
    """
    return _fem_call("create_mesh", doc_name=doc_name, analysis_name=analysis_name, shape_name=shape_name,
                     max_element_size_mm=max_element_size_mm, min_element_size_mm=min_element_size_mm, element_order=element_order,
                     shape_names=shape_names, joint=joint,
                     refine=[item.model_dump() for item in refine] if refine is not None else None)


@mcp.tool()
def fem_mesh_info(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Read the analysis mesh: node/element counts, element sizes, mesh volume against shape volume and element aspect ratio.

    A missing or empty mesh fails with mesh_missing. Read-only, no recompute; the quality statistic is sampled for very large meshes.
    """
    return _fem_call("mesh_info", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_check(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Check whether an analysis can be solved: structured problem list (mesh_missing, mesh_outdated, material_missing, no_fixed_constraint, no_load, ...).

    Read-only: writes no files and changes nothing. ready=true means fem_solve will start; it does not predict success.
    """
    return _fem_call("check_analysis", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_solve(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Start the CalculiX solve of the analysis as a background job and return its job_id (does not wait).

    Poll with fem_solve_status; the result is loaded into the analysis when a poll sees the job finished. Files live only in a
    private temp directory that is removed afterwards. Errors: precondition_failed (same causes as fem_check), job_running (an
    unfinished job for this analysis exists: poll it, do not start another), job_capacity. The job is stopped after 600 s.
    Results are solver observations, not a strength approval.
    """
    return _fem_call("start_solve", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_solve_status(doc_name: DrawingName, job_id: JobId) -> ContractResponse:
    """Poll a fem_solve job: running, succeeded (result reference), failed (error code) or cancelled; unknown after a FreeCAD restart.

    Failures: solver_failed (ccx *ERROR or no result, with a hint for singular models), timeout, object_not_found. A failed job
    leaves previous results untouched. A succeeded poll creates the result object (Undo removes it); repeated polls are harmless.
    execution_timeout here means FreeCAD is still loading a large result (many time steps): poll the same job_id again.
    """
    return _fem_call("solve_status", doc_name=doc_name, job_id=job_id)


@mcp.tool()
def fem_cancel_solve(doc_name: DrawingName, job_id: JobId) -> ContractResponse:
    """Stop a running fem_solve job (kills ccx, removes its temp directory); finished or unknown jobs are reported unchanged."""
    return _fem_call("cancel_solve", doc_name=doc_name, job_id=job_id)


@mcp.tool()
def fem_get_results(doc_name: DrawingName, analysis_name: FemAnalysisName) -> ContractResponse:
    """Read the latest solve result: peak displacement (mm) and von Mises stress (MPa) with node location, reaction forces (N).

    Bonded and separate (contact) meshes also return parts: peak stress and displacement per part; contacts lists the
    penalty stiffness and friction used.

    Transient heat analyses return the last time step plus history (time_s, temperatures, displacement, stress per step).

    Frequency analyses return modes with frequency_hz (near 0 = unsupported rigid body motion); buckling analyses return
    buckling_factors (multiple of the applied loads at which the ideal part buckles). Neither has pictures or stresses.

    Reaction forces are summed per fixed set; compare reaction_sum_n with the applied loads. stale=true means material,
    constraints or mesh changed since the solve. Without a result: results_missing. Peak stress near a constraint is a
    mesh-dependent singularity. Solver observation, not a strength approval.
    """
    return _fem_call("get_results", doc_name=doc_name, analysis_name=analysis_name)


@mcp.tool()
def fem_show_results(doc_name: DrawingName, analysis_name: FemAnalysisName,
        field: Annotated[Literal["von_mises", "displacement", "temperature"], Field(description="Quantity used to colour the mesh: von Mises stress (MPa), displacement length (mm) or temperature (degC, thermomech).")] = "von_mises",
        deformation_scale: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e9, description="Enlargement of the drawn deformation; 0 = undeformed, 1 = true size. Null: the largest displacement is drawn as 5% of the model diagonal.")] = None,
        view: Annotated[Literal["isometric", "front", "back", "top", "bottom", "left", "right"], Field(description="Camera preset.")] = "isometric",
        width: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG width in pixels.")] = 800,
        height: Annotated[int, Field(strict=True, ge=64, le=2048, description="PNG height in pixels.")] = 600,
        keep_visible: Annotated[bool, Field(strict=True, description="True leaves the coloured, deformed result mesh as the only visible object in FreeCAD.")] = False) -> list[ContractResponse | Image]:
    """Return a PNG of the latest solve result, mesh coloured by stress or displacement and drawn deformed, plus its legend.

    Colours run blue (minimum) over green (middle) to red (maximum); data.legend gives the three values, data.deformation_scale
    the enlargement. GUI only, no recompute and no Undo entry; unless keep_visible, visibility is restored. Errors:
    results_missing, gui_unavailable, geometry_not_ready. Solver observation, not a strength approval.
    """
    try:
        result = _call("freecad_ai_bridge.fem_ops", "show_results", doc_name=doc_name, analysis_name=analysis_name, field=field,
                       deformation_scale=deformation_scale, view=view, width=width, height=height, keep_visible=keep_visible)
        image = Image(data=base64.b64decode(result.pop("image_base64")), format="png")
        return [ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", [])), image]
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return [contract_failure(error)]
