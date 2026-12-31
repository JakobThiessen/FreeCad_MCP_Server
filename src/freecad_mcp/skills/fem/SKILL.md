---
name: freecad-fem
description: Run finite element analyses with the FreeCAD MCP fem toolset. Use when asked for stress, deflection, natural frequency, buckling, thermal or contact analysis of a part.
---

# FEM

Needs the opt-in toolset `fem` (`FREECAD_MCP_TOOLSETS=all,fem`); if `fem_` tools are missing, say so. Solid tetrahedra only, no
shells or beams, no dynamics. Limits and verified cases: docs/FEM.md. Units mm, N, MPa, degC.

**Results are solver observations, never a strength approval.** Do not state that a part "holds".

## Before meshing

Ask for material, how it is held and the load (size, direction, where). Estimate the result by hand (sigma = F/A, bending M/W,
beam deflection F L^3 / 3 E I) so you can spot a wrong setup. Unknown material data: ask.

## Steps

1. `fem_create_analysis(analysis_type="static"|"frequency"|"buckling"|"thermomech", mode_count, nonlinear_geometry)`.
2. `fem_set_material(preset="steel"|"aluminium")` or `youngs_modulus_mpa`, `poisson_ratio`, `density_kg_m3`. `yield_curve` for
   plasticity only with real material data.
3. Faces from `list_subelements` / `select_subelement`; `fem_add_constraint(kind="fixed"|"force"|"pressure"|"gravity", ...)`.
   `force` acts along the face normal unless `direction` (edge or planar face) is given: give it for bending, check `reverse`.
   `force_n` is the total on the faces; `gravity` acts along -Z. Adding a constraint changes the document: query the faces again
   before the next call, or it fails with `stale_selection` (faces and `direction` in one call must come from the same query).
4. `fem_create_mesh(shape_name, max_element_size_mm, element_order="2nd", refine=[{"references":[...],"element_size_mm":1}])`;
   at least two elements across thin walls. Check `fem_mesh_info` (mesh vs shape volume).
5. `fem_check`, `fem_inspect`, then `fem_solve` and poll `fem_solve_status` with the same `job_id`.
6. `fem_get_results`; `fem_show_results(field="von_mises"|"displacement")` for a picture.

Several parts: `shape_names` glues them (`joint="bonded"`), constraints go on the returned `data.shape`, material per part with
`parts`. `joint="separate"` plus `contact` (exactly [slave, master] planar faces, `friction_coefficient`) for parts that may lift
or slide: static only, without gravity, plasticity or large deflection.

## Read the results

- `reaction_sum_n` must balance the applied load. If not, find out why before anything else (loaded faces next to fixed faces lose
  a share).
- Displacement against the hand estimate; large compared with the thickness means `nonlinear_geometry=true`.
- `stale=true`: solve again. It covers material, constraints, mesh and edits or moves of the meshed shape; after a shape edit
  `fem_check` reports `mesh_outdated`: run `fem_create_mesh` again, then solve.
- Frequencies near 0 Hz = unsupported body. Buckling factors multiply the applied loads (ideal part).
- Convergence: refine at the peak (half the size), solve again, compare displacement and peak stress. Report both runs. A peak that
  keeps rising at a sharp inner corner or fixed edge is a singularity, not a value: add a fillet or read stress away from it.
- Compare stress with a yield strength only as information, naming where the strength value came from.

## Traps

- One `fixed` face is stiffer than a real screwed or clamped mount.
- Fine meshes can exceed the GUI wait; `execution_timeout` is not cancellation. Do not start a second mesh or solve blindly.
- Faces go stale after model edits; recheck constraints and remesh.

## Red flags

| Thought | Instead |
|---|---|
| "One mesh is enough" | Run two sizes |
| "Max stress 80 MPa, so it is safe" | Report location, mesh dependence and assumptions |
| "I will assume the load" | Ask, or state it as an assumption in the answer |
