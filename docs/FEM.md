# FEM: coverage matrix and acceptance contract (stage 15)

**English** | [Deutsch](FEM.de.md)


As of 2026-12-03. **Status: stage 15a (contract + runtime probe) accepted; 15b-15e implemented and tested (15d/15e on 2026-12-04); stage-12 full run on the 15e state 50/50 passed (2026-12-04).
Every matrix row is "missing" until a sub-stage accepts it.**
User decisions (2026-12-02): FEM as an **opt-in toolset `fem`**, **Gmsh only** (no Netgen).
Basis: [AGENTS.md](../AGENTS.md), [BIM.md](BIM.md) (toolset pattern), [CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Limits

- Platform as for the core: FreeCAD 1.1.4, Windows, GUI bridge, real MCP stdio transport. No `execute_python`.
- State of stage 15: **linear static analysis** (later extensions see below) with CalculiX (ccx 2.22), mesh with Gmsh 4.15, solids (Tet10).
  Excluded (state of stage 15; contact since 2026-12-30, see below): nonlinear, contact, dynamics/eigenfrequency, thermal, buckling, CFD, Elmer/Z88/Mystran, Netgen,
  beam/shell elements (separately later), free solver decks and free ccx arguments.
- **No strength promise.** Results are solver observations for the modelled load case; every answer
  carries a warning (no proof, depends on mesh and boundary conditions). Units: mm, N, MPa, t/mm^3.
- Reuse: geometry selection (`resolve_subelement`, `select_subelement`), jobs (`start_batch_job`, `get_job`,
  `cancel_job`), properties, undo/redo, saving. New tools only for FEM semantics.

## Runtime evidence (2026-12-02, headless `freecadcmd` 1.1.4, own process, temp directory)

| Check | Result |
|---|---|
| `ccx.exe` | `C:\Program Files\FreeCAD 1.1\bin\ccx.EXE`, version 2.22, found by `femsolver.settings` |
| `gmsh.exe` | `...\bin\gmsh.exe`, version 4.15.0; the FreeCAD setting `gmshBinaryPath` is empty (the path is resolved, not set) |
| FEM modules | `Fem`, `ObjectsFem`, `femtools.ccxtools`, `femmesh.gmshtools` importable |
| Cantilever 1000x100x100, E=210000 MPa, F=1000 N | 25,237 Tet10, 40,455 nodes; displacement 0.19113 mm vs. analytic FL^3/(3EI)=0.19048 mm, **deviation 0.34 %** (`tests/fem_native_feasibility.py`, `FEM15A_PASS`) |
| Stress (information) | von Mises max 7.0 MPa (clamped end, singularity) vs. bending stress 6.0 MPa on the beam; the maximum near the clamp depends on the mesh |

**Findings for the contract**

1. **Unit trap:** `ConstraintForce.Force = 1000` (number without unit) is read in FreeCAD base units (mN):
   result 1000 times too small (0.00019 mm). The server always passes sizes as quantities (`"1000 N"`); tests check this.
2. ccx returns exit code 0 even on `*ERROR`; success is judged from `.frd`/`.dat`/console output (15d).
3. The force direction needs a direction reference (edge/face); without it the face normal applies (tension instead of bending).
4. The Gmsh path is resolved in `_probe_runtime` from setting, FreeCAD `bin` and PATH (15a, read only).

## Architecture

- Addon: `freecad_ai_bridge/fem_ops.py`; `import Fem/ObjectsFem` only lazily. 15a delivers only `_probe_runtime()`
  (in `get_capabilities` as `fem_runtime`: `usable`, `fem_module`, `ccx`/`gmsh` path and version, `problems`).
- Server: tools with prefix `fem_`, toolset `fem` **opt-in** (not in the default of 194 tools), enabled with
  `FREECAD_MCP_TOOLSETS=all,fem`. The generic mechanism (`OPT_IN_TOOLSETS` in `schema.py`) comes from 14a; 15b only adds
  `fem`. 15b: 5 tools, 15c: 2, 15d/15e: 5 more (12 tools; `all,fem` = 206, `all,bim,fem` = 229), no batch steps. `bridge_api_version` stays 0.11.0
  (purely additive, opt-in).
- 15b particularities (FreeCAD 1.1.4): self weight is a Python feature (`TypeId Fem::ConstraintPython`, proxy type
  `Fem::ConstraintSelfWeight`, acceleration `GravityAcceleration`, direction -Z); force direction only through a straight edge or
  planar face (no free vector); material applies to the whole model (one material per analysis); deleting a constraint
  goes through `preview_delete`/`delete_objects` (analysis membership does not count as a dependency, like BIM containment).
- Processes: ccx and Gmsh run as external processes in the working directory under temp, with timeout and cancel;
  no freely chosen arguments, no scripts, no arbitrary file path for decks.

## Matrix

Target stages: 15a contract/runtime, 15b set up the analysis, 15c mesh, 15d solver job, 15e results and overall acceptance.
Tool names were proposals. Type: R read, W change the document, J job/external process.

| ID | Function | Source | Tool (proposal) | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| M01 | Report the runtime (FEM module, ccx, gmsh, versions, problems) | `_probe_runtime` | `get_capabilities.fem_runtime` | R | tested (host) | 15a | missing parts reported structured, no crash; versions 2.22 / 4.15.0 |
| M02 | Native feasibility Gmsh+ccx | FEM API | `tests/fem_native_feasibility.py` | J | tested (native) | 15a | deviation <= 3 % against FL^3/(3EI) (measured 0.34 %) |
| M10 | Create an analysis (container, solver static/linear) | makeAnalysis/makeSolverCalculiXCcxTools | `fem_create_analysis` | W | tested (native, MCP) | 15b | analysis readable, undo/redo, save/reopen; second analysis in the same document isolated |
| M11 | Set material (steel/aluminium/free: E, nu, density) | makeMaterialSolid | `fem_set_material` | W | tested (native, MCP) | 15b | E/nu against input; units MPa/kg/m^3; nu<=0 or >=0.5, E<=0 rejected |
| M12 | Clamp (fixed, displacement locked) | makeConstraintFixed | `fem_add_constraint` (`kind`) | W | tested (native, MCP) | 15b | reference by revision-checked face reference; stale reference -> error |
| M13 | Force (value, direction by edge/face/vector), pressure, gravity | makeConstraintForce/Pressure/SelfWeight | `fem_add_constraint` | W | tested (native, MCP) | 15b | quantity required (N, MPa); number without unit rejected or documented as N; direction against nominal |
| M14 | Read, change, delete constraints/material | properties | `fem_inspect`, `fem_edit_constraint` | R/W | tested (native, MCP) | 15b | limited answer; change takes effect in the next run; reference to missing geometry -> error |
| M20 | Create a Gmsh mesh (max/min element size, order 1/2) | makeMeshGmsh/GmshTools | `fem_create_mesh` | W/J | tested (native, MCP) | 15c | mesh on box/cylinder; element count plausible; limit (500,000 elements) -> rejection before start |
| M21 | Mesh info and quality (nodes, elements, aspect ratio) | FemMesh | `fem_mesh_info` | R | tested (native, MCP) | 15c | numbers against single count; empty mesh -> error |
| M30 | Prepare and check a run (missing clamp, material, mesh, load) | `check_prerequisites` | `fem_check` | R | tested (native, MCP) | 15d | negative cases give a usable list; no files written |
| M31 | Solver as job (start, status, cancel) | ccxtools/jobs | `fem_solve`, `fem_solve_status`, `fem_cancel_solve` (own job management instead of `get_job`/`cancel_job`: ccx is an external process, not a batch job) | J | tested (native, MCP) | 15d | ccx `*ERROR`/singular/timeout as structured error; no partial state; repetition after timeout not blindly duplicated |
| M40 | Results (max displacement/von Mises + location, reaction forces) | FemResultObject | `fem_get_results` | R | tested (native, MCP) | 15e | cantilever against FL^3/(3EI) <= 3 %; sum of reaction forces = load; warning per answer |
| M41 | Result view (colour deformation/stress) and screenshot | result view | `fem_show_results` | R | tested (MCP, 1.1.4, 26.3.0) | 15f | image shows the whole blue-green-red scale; legend against `fem_get_results`; deformed and undeformed differ; visibility and document unchanged; `keep_visible` |
| M42 | Convergence: compare two mesh sizes | -- | two `fem_solve` runs | R | tested (MCP) | 15e | both meshes (50/25 mm) within 3 % of the analytic value and < 1 % of each other; monotony is not promised (the coarse mesh happened to be closer: 0.09 % against 0.26 %) |

## Reference tasks

- **FA1 cantilever (15e):** 1000x100x100 mm steel (E=210000 MPa, nu=0.3), face x=0 fixed, transverse force 1000 N on x=L.
  Nominal: delta = F L^3 / (3 E I) = 0.1905 mm (tolerance 3 %); reaction force 1000 N; mesh refinement not further away.
  Editing: force to 2000 N -> double displacement; material aluminium -> displacement ~ E ratio. Undo/redo, reopen.
- **FA2 negative cases:** not clamped (singular), material missing, stale face reference, mesh too fine,
  timeout/cancel -> each a structured error, no partial model.
- **FA3 part from the core (optional):** flange from PartDesign, load on the hole face; plausibility only
  (reaction forces, direction), no proof promise.

## Acceptance criteria (in addition to G)

- FA1/FA2 without `execute_python` over the real MCP transport, `raw_python=false`.
- Toolset gating `fem` (default unchanged 194 tools), schema/contract tests, capabilities report ccx/gmsh/version.
- Foreign-document isolation and rollback; job cancel ends the ccx/gmsh process; the temp directory is cleaned up.
- Every result answer contains the note "solver observation, no strength approval".
- Regression: `--stage12-only` stays green.

## Open decisions

- **F1 tool count (decided 2026-12-03):** opt-in stays until after 15e (about 10-12 tools); 15b delivers 5, 15c 2, 15d/15e 5 (12). **Finally decided 2026-12-04: `fem` stays opt-in permanently (`FREECAD_MCP_TOOLSETS=all,fem`), not added to the default.**
- **F2 limits (decided 2026-12-03):** mesh at most 500,000 elements (15c: estimate `V / (0.1179 h^3)` before the start, actual number afterwards), Gmsh timeout 600 s (15c); solver job timeout 600 s from 15d.
- **F3 working directory (decided 2026-12-03):** result files (`.frd`/`.inp`) only in the temp directory, not in the
  document folder (effective from 15d).
- **F4 merge (done 2026-12-03):** the BIM core is in `main`; `OPT_IN_TOOLSETS` exists, 15b only adds `fem`.

## Evidence

15b (2026-12-03, state main ba6341d + 15b, FreeCAD 1.1.4): host 87/87; native suite 93/93 incl.
`test_stage15b_fem_analysis_setup_native` (analysis, material, constraints, error cases with rollback, undo/redo, deletion,
save/reopen, foreign-document isolation); MCP gate `tests/live_fem_setup.py` on an own GUI exit 0 (194 / 199 / 222
tools, `raw_python=false`, gating, error codes, undo/redo, deletion, reopen); `mcp_smoke --contracts-only` exit 0 (194).
15c (2026-12-03, FreeCAD 1.1.4, gmsh 4.15.0): host 87/87; native suite in an own GUI 94/94 incl. `test_live_fem_mesh_native` (counts, volume against shape volume < 1e-4, aspect ratio, regeneration, limits, timeout, temp cleanup, undo/redo, reopen); MCP gate `tests/live_fem_mesh.py` exit 0 (201 tools); `stage15a`/`stage15b` gates and `mcp_smoke --contracts-only` exit 0. No `--stage12-only` on the 15c state.
15d/15e (2026-12-04, FreeCAD 1.1.4, ccx 2.22, gmsh 4.15.0): host 87/87; native suite in an own GUI 95/95 incl. `test_live_fem_solve_native` (check, job, FA1 cantilever, editing/stale, solver_failed, cancel, timeout, reopen); MCP gate `tests/live_fem_solve.py` (port 9993, `raw_python=false`, 206 tools) exit 0: FA1 0.19097 mm against 0.19048 mm (0.26 %), force x2 -> displacement x2 (<1 %), aluminium x3 (<1 %), reaction sum = load (<1 N), `job_running`, cancel, `stale_selection`, reopen; gates 15a/15b/15c and `mcp_smoke --contracts-only` again exit 0. FA3 (2026-12-04, gate `live_fem_solve.py`): flange from PartDesign (disc R50 x 10, hole R10, mesh from the body, 3710 elements), outer rim fixed, 1000 N axial on the hole face -> reaction sum (0, 0, 998.06) N, maximum displacement at the hole (0.0032 mm), plausibility only. An exit hook (`atexit`) stops running ccx processes and cleans up temp directories (tested natively through `_cleanup_solves`).
Stage-12 full run on the 15e state (2026-12-04, FreeCAD 1.1.4, port 9993, raw_python=0, 194 default tools): **50/50 passed** (report `freecad-stage12-mcp-i2x08kdg`). Earlier on the 15b state: **not passed** (A1 redo flake in pass 2, gate 33; A1 alone ok; see memory.md).
15a accepted (2026-12-03): runtime probe (`_probe_runtime`), native gate `tests/fem_native_feasibility.py` and
MCP live gate `tests/live_fem_runtime.py` (own isolated GUI, default 194 tools, `fem_runtime` usable,
ccx 2.22, gmsh 4.15.0) passed. Not run separately on this state: `--stage12-only` (50/50 on the BIM state,
which contains the 15a code); 15a itself registered no `fem_` tools. F4 done (mechanism in `main`).
Next entry point: none open; `fem` stays opt-in permanently (F1, 2026-12-04). Further FEM work only on order.

## Large deformations, heat and thermal stress (2026-12-28, ordered by the user beyond "linear static only")

- `nonlinear_geometry=true` (static, thermomech): CalculiX `NLGEOM`. The material stays linear elastic as long as no `yield_curve` is set (see plasticity below). Not together with contact.
- `analysis_type="thermomech"`: steady state, coupled. `initial_temperature_c` (default 20) is the stress-free starting temperature and at the same time
  the reference temperature of the thermal expansion in the material. Mechanical loads are possible in addition but not needed.
- Boundary conditions only in thermomech: `temperature` (`temperature_c`), `heat_flux` (`heat_flux_w_m2`, positive into the part), `convection`
  (`film_coefficient_w_m2k`, `ambient_temperature_c`). At least `temperature` or `convection` and one `fixed` are required.
- Material: the presets contain the thermal values; own values only all three together. After an addon update the material of an old
  analysis need not be changed for thermomech, but a new thermomech analysis needs `fem_set_material`.
- Transient see below. Not implemented: radiation, heat source in the volume.
- Checked references (`tests/live_fem_thermal.py`, 1.1.4 and 26.3.0, Windows): cantilever sheet 200x10x1 mm with 8 N: 97.34 mm (elastica 97.82 mm,
  linear 121.1 mm); bar 100x10x10 mm, +100 K: free expansion 0.12 mm, held at both ends 25.99 kN (uniaxial E*alpha*dT*A = 25.2 kN, transverse
  strain restrained at the ends); heat flux 10 kW/m^2: 40.0 degrees; convection 500 W/(m^2 K): 60.0 degrees.

## Natural frequencies and linear buckling (2026-12-28, ordered by the user beyond "linear static only")

- `fem_create_analysis(..., analysis_type="static"|"frequency"|"buckling", mode_count?)`; `mode_count` 1..50 (default 6 or 3).
- `frequency`: loads and supports not required; without supports rigid body modes near 0 Hz appear. `buckling`: support and load as for static.
- `fem_get_results` returns `modes[].frequency_hz` or `buckling_factors` (from the `.dat`); no result objects and no images,
  because FreeCAD's import of the `.frd` fails for equal frequencies ("Values need to be unique", 1.1.4). Stored as
  `McpSolveInfo` on the analysis; `stale` as for static.
- Checked reference (cantilever 200x10x10 mm, steel): first frequency 209.1 Hz (analytic 208.9 Hz), buckling factor 10.8 at 1 kN (Euler 10.8).

## Plasticity, transient heat, bonded parts (2026-12-28, ordered by the user)

Three extensions without new tools, only new parameters. All results are solver observations, no strength approval.

### Plasticity

`fem_set_material(..., yield_curve=[[stress_MPa, plastic strain], ...])` in `static` and `thermomech` analyses.

**The curve**

- 1 to 20 points. The first point is the yield strength at plastic strain 0. Strains rise, stresses do not fall.
- Stress = true stress in MPa, strain = **plastic** logarithmic strain (without the elastic part), as a number, not in percent.
- The presets `steel` and `aluminium` contain no yield curve. The values come from the material certificate or the standard.
  Standard values are minimum values; the result is therefore not "the behaviour of this part".
- A single point `[[235, 0]]` computes ideally plastic (no hardening). That finds an equilibrium badly as soon as a whole
  cross-section yields; a flat hardening is usually the better input.
- Every call of `fem_set_material` describes the material completely: **without `yield_curve` the curve is removed again.**

**Conversion from a tensile test** (engineering values `s`, `e`; valid only up to necking, that is up to the uniform elongation):

```text
true stress      = s * (1 + e)
plastic strain   = ln(1 + e) - true stress / E
```

Worked example with assumed values (yield 235, tensile strength 360 MPa at 18 % uniform elongation, E = 210000):
true stress 360 * 1.18 = 425 MPa, plastic strain ln(1.18) - 425/210000 = 0.163, that is `[[235, 0], [425, 0.163]]`.
The elongation at break A from the data sheet is **not** the uniform elongation and does not belong in this formula.

**Call**

```text
fem_set_material(doc, analysis, preset="steel", yield_curve=[[235, 0], [335, 0.1]])
fem_solve(...)  ->  fem_solve_status(...)  ->  fem_get_results(...)
```

**Reading the result**

| Field | Meaning |
|---|---|
| `yielded` | `true` as soon as plastic strain occurs anywhere |
| `max_equivalent_plastic_strain` | largest equivalent plastic strain with node and location |
| `max_von_mises_mpa` | close to the yield curve; it is no margin any more |
| `max_displacement_mm` | displacement **under load**, not the permanent deformation |

- If the load is larger than the material can carry, the run ends with `solver_failed` (no equilibrium). That is a
  statement about the input (load, curve, support), not a measured failure behaviour.
- The load is applied in steps; only the state at full load is stored. The computation takes longer than linear.
- At sharp inner corners and fixed supports the plastic strain keeps growing with a finer mesh. Round the corners, compare with two
  mesh sizes and do not take the peak there as a result.
- Bending needs second order elements (default) and several elements over the thickness, otherwise yielding of the outer fibre is missed.
- Compute large deformations additionally with `nonlinear_geometry=true`.

**Not included:** unloading, springback, residual stresses after the load, cyclic loading, fatigue, creep, fracture or
damage, direction dependent material, temperature dependent curves. The computation is not meant for forming (bending, embossing).

### Transient heat

`fem_create_analysis(..., analysis_type="thermomech", initial_temperature_c, duration_s, time_step_s)`

- `duration_s` and `time_step_s` always together; `duration_s` must give 1 to 100 whole steps. Fixed step size.
- `initial_temperature_c` is the temperature at t = 0 and at the same time the stress-free temperature.
- Boundary conditions as steady state (`temperature`, `heat_flux`, `convection`); they apply constantly from t = 0, without time curves.
  Transient, a heat flux alone is enough.
- The material needs thermal conductivity, thermal expansion and specific heat (the presets contain them) and the density.
- `fem_get_results` returns the last point in time and `history`: per step `time_s`, minimum and maximum temperature,
  maximum displacement and equivalent stress.
- Loading many time steps can take longer than the 30 s wait: `fem_solve_status` then reports `execution_timeout`,
  but FreeCAD keeps loading. Query the same `job_id` again, do not restart the run.
- Check the step size: compute once with half the step. If the result changes clearly, the step was too large.
  A very short first step on a coarse mesh can overshoot (temperatures outside the boundary values).

**Not included:** radiation, heat source in the volume, time curves for boundary conditions, temperature dependent material values,
mass inertia in the mechanics. Mechanical loads in a transient computation are not tested.

### Bonded parts

`fem_create_mesh(..., shape_names=["PartA", "PartB"], max_element_size_mm=...)`, then `fem_set_material(..., parts=["PartB"])`

1. 2 to 20 objects with exactly one solid each. They must **touch face to face** (no gap) and must not
   overlap, otherwise `invalid_geometry`. All parts must be connected.
2. This creates an object `Bonded` with shared faces and mesh nodes. **Put supports and loads on `data.shape` afterwards.**
   Its face list also contains the bond faces: choose end faces by their position, not only by the normal.
3. `fem_set_material` without `parts` is the material of all parts without an own one; with `parts` only for those named.
   `fem_check` reports `material_missing` if a part has none.

**What "bonded" means here:** the parts are ideally rigidly connected. The joint does not give, has no strength and cannot
come apart, whether glue, weld or press fit is meant. Model a compliant adhesive layer as an own thin body with
own material (then mind the necessary mesh fineness). Stresses directly at the border of two materials are averaged at the
nodes and are not reliable there. Parts that only rest on each other or slide need contact (see below).

### Local refinement and results per part

`fem_create_mesh(..., refine=[{"references": [...], "element_size_mm": 1}])` makes the mesh finer only on the named faces
(for example transitions, holes). With bonded parts `fem_get_results` additionally returns `parts` with the largest
stress and displacement per part. Nodes in the bond joint belong to both parts.

### Checked references

`tests/live_fem_advanced.py` on FreeCAD 1.1.4 and 26.3.0, Windows and Linux/WSL2:

| Case | Result | Comparison |
|---|---|---|
| Tension bar 100x10x10, 200 MPa | 0.0949 mm, `yielded=false` | 0.0952 mm (elastic) |
| Tension bar, 275 MPa, curve `[[235,0],[335,0.1]]` | 4.00 mm | 4.13 mm (uniaxial; the clamp restrains transverse strain) |
| Tension bar, 400 MPa | `solver_failed` | the curve ends at 335 MPa |
| Steel cube 10 mm, 100 degrees, convection, after 60 s | 50.4 to 50.9 degrees C | 50.15 degrees C (lumped capacity) |
| Cantilever of two bonded layers | as one piece (1.91 mm) | deviation under 1 % |
| Tension bar half steel, half aluminium | 0.0950 mm | 0.0952 mm |
| Bimetal strip +100 K | 4.09 mm | 3.95 mm (Timoshenko) |

**Combinations (2026-12-29):** plasticity with bonded parts is tested. Plasticity in a transient heat computation
is rejected with `unsupported_feature` (CalculiX does not converge, even at elastic load).
**Not tested:** plasticity together with thermal stress; plasticity under bending
against a hand calculation.

## Contact between parts (2026-12-30, ordered by the user)

Parts that touch and may lift off or slide. No new tools. Results are solver observations,
no strength approval.

### Call

```text
fem_create_mesh(..., shape_names=["Bottom", "Top"], joint="separate", max_element_size_mm=5)
   -> data.shape, data.interfaces (pairs of touching faces)
fem_add_constraint(kind="contact", references=[slave_face, master_face], friction_coefficient=0.2)
fem_add_constraint(...)   # supports and loads on free faces of data.shape
fem_check -> fem_solve -> fem_solve_status -> fem_get_results
```

- `joint="separate"` leaves each part its own mesh nodes (`joint="bonded"`, the default, bonds as before).
- `contact` takes exactly two planar, coincident faces of different parts: first = slave, second = master.
  Take the smaller face as slave. `friction_coefficient` 0..1 (0 = frictionless), `contact_stiffness_mpa_per_mm` optional.
- Material per part through `parts` as with bonded parts. `fem_get_results` returns `parts` and `contacts` (stiffness, friction).

### Conditions (`fem_check` or error code of the call)

| Condition | Message |
|---|---|
| Every touching face pair needs a contact, otherwise the parts would penetrate each other | `contact_missing` |
| A part without `fixed` needs friction on all its contacts (and must be pressed on by the load) | `contact_part_unsupported` |
| Supports and loads only on free faces of `data.shape`, not on touching faces | `contact_reference` |
| `static` only; without `nonlinear_geometry`, `yield_curve`, self weight; second order elements; pressure only on planar faces | `unsupported_feature` |
| No gap and no overlap between the parts | `invalid_geometry` |

Not possible: initial gap or press fit, curved contact faces (pin in hole), self contact, a load on a face that is only
partly covered (for example the top of a base plate on which a smaller part stands).

### What the server changes in FreeCAD's CalculiX input

FreeCAD 1.1.4 and 26.3.0 give no usable contact computation for touching parts; the server corrects the file:

- The face and node search is geometric: slave and master contained the faces of **both** parts, supports took
  nodes of the neighbouring part along. The server keeps only the own part per set.
- `SURFACE TO SURFACE` gave a solution whose support forces did not match the load (about 330 N at 200 N load).
  `NODE TO SURFACE`, linear penalty, is computed.
- With the CalculiX defaults an open contact transmits up to 3 MPa tension (acts like bonded). The server sets the
  tension to 0.05 * load / contact area and the stiffness to 0.1 * E / maximum element size.
- Only the state at full load is stored.
- The support forces (`reaction_sum_n`) contain, as without contact, no load shares that lie directly on clamped
  nodes (load face adjoins the clamped face). The equilibrium check takes these shares out.
- If the sum of the support forces does not match the load within 2 %, `solver_failed` is reported and nothing is loaded.

### Accuracy and limits

- The parts penetrate each other by about contact pressure / stiffness (steel, 3 mm elements, 10 MPa: 0.0014 mm). With pure
  compression this can be larger than the elastic deformation; stresses are hardly affected. A higher
  `contact_stiffness_mpa_per_mm` reduces it but converges worse.
- **Lifting off converges slowly and harder with a fine mesh:** two cantilevers need about 20 s with 5 mm elements,
  about 100 s with 3 mm, several minutes with 2.5 mm (time limit 600 s). With a higher stiffness (0.2 * E / h) the
  2.5 mm case did not converge. On `solver_failed` mesh coarser (refine only at the contact) or lower the stiffness.
- Friction is Coulomb with stick stiffness (stiffness / 10), only under the given load, without load history.
- Stresses at contact edges depend on the mesh. Contact pressure distribution and contact force per pair are not output.

### Checked references

`tests/live_fem_contact.py`, Windows, FreeCAD 1.1.4 and 26.3.0:

| Case | Result (1.1.4 / 26.3.0) | Comparison |
|---|---|---|
| Two cantilevers 100x10x5 stacked, 200 N downwards | 1.510 / 1.509 mm, supports ~100 N each | P L^3/(6 E I) = 1.524 mm |
| Same setup, 200 N upwards | top 3.024 mm, bottom 0.000 mm, supports 0 / 200 N | P L^3/(3 E I) = 3.048 mm; no load transfer |
| The same downwards with friction 0.3 | 1.492 mm | between frictionless (1.51) and bonded (0.38) |
| Steel beam on aluminium beam | 2.258 / 2.259 mm | P L^3/(3 I (E1+E2)) = 2.286 mm |
| Cube 10 mm on cube, friction 0.3, 1000 N | 0.00244 mm, top peak 10.1 MPa | F L/(E A) + p/k = 0.00238 mm, F/A = 10 MPa |
| Additionally 100 N sideways / 500 N sideways | support 100 N / `solver_failed` | stick limit 0.3 * 1000 N |
| Resting part pulled upwards | `solver_failed` | nothing holds the loose part |
| 10 MPa pressure on the upper cube | support 1000 N | p * A |

Additionally once (not part of the test) through the addon functions on 1.1.4: aluminium, model scale 0.2 to 5,
loads from 1 % to 500 % of the beam case and 1 N to 100 kN for the cube.
