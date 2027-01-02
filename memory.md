# Project memory: FreeCAD MCP

**English** | [Deutsch](memory.de.md)

Last updated: 2026-11-22 (release 1.1.2 prepared, Linux tested; W4 open).
Plan and working rules: [AGENTS.md](AGENTS.md). Earlier audit: [docs/archive/AUDIT.md](docs/archive/AUDIT.md).

## Demos 09-20 and tool bugs found by them (2027-01-02)

Demos 09-20 written by a second session, each run on FreeCAD 1.1.4 (Windows). Open tool bugs it reported (not yet
reproduced or fixed):
1. `steel_gusset` applies the transformation twice (no gusset plate in demo 13).
2. `timber_list` cuts "Wall plate" to "Wall" and takes names such as "Rafter 4 left" for merged rows.
3. `laser_engrave` puts the engraving at the origin (missing in demo 19).
4. `laser_tabs` is lost on parametric objects (divider with tabs missing in demo 19).
5. `roof_covering_create` fails with "Null shape" if a dormer and a roof window are on the same roof side.
Next: reproduce and fix these, then restore demos 13 and 19; Linux run, release check.

## Roof fittings, turned stairs, milling bridge (2027-01-02): implemented and pushed, not released

New: `roof_ops.py` (gable, shed, hip, half_hip, mansard, flat; collar beams; windows; dormers; covering), `stair_create`,
biscuit joints and hole distance check, dovetail split, `crank_inline_create`, `mill_ops.py` (`wood_milling_create`).
370 tools with all opt-in sets, default 233. Fixed: `bim_ops.create_wall` now builds in the requested document.
Checked: 228 host tests OK (2 skipped); `tests/live_machine_parts.py` all steps on FreeCAD 26.3.0 and the steps
engine, woodwork, carpentry, printing on 1.1.4; `tests/live_bim.py` on 1.1.4; headless overlap probes for all roof forms,
stair variants and inline engines with 2 to 8 cylinders. The milling job passes `cam_check` and exports GRBL G-code; no
machine, no simulation run. Ruff 0.17.8 clean before the push. Open: Linux run, release check, demos for the new tools.

## Machine element and workshop toolsets (2027-01-02): implemented and pushed, not released

Opt-in `drivetrain`, `springs`, `valve`, `emotor`, `engine`, `woodwork`, `carpentry`, `steelwork`, `printing`, `laser`
(docs/WORKSHOP.md; default 233, 364 with all opt-in sets). Pattern: `<x>_math.py`, `<x>_ops.py`, `tools/<x>.py`; tool
name prefixes that differ from the toolset name must be listed in `schema.PREFIX_TOOLSETS`, else they are exposed by
default. Checked: 228 host tests OK (2 skipped); `tests/live_drivetrain.py` and `tests/live_machine_parts.py` green on
Windows, FreeCAD 1.1.4 and 26.3.0; shaft deflection formula 0.0231 mm against CalculiX 0.0260 mm (shear not in the
formula). API snapshots refreshed. User order: implement all, commit in between; push and release not ordered. Demos 09+
are written by a separate session (uncommitted under `demos/`). Open: Linux run, full release check; asked for by the user:
more roof forms and roof fittings (dormers, roof windows, collar beams) - not started.

## Gear toolset (2027-01-02): implemented and pushed, not released

Opt-in `gear` (7 tools): `gear_math.py` (pure calculation, `tests/test_gear_math.py`), `gear_ops.py`,
`tools/gears.py`, gate `tests/live_gears.py` (Windows, 1.1.4 and 26.3.0 green; host tests 221 OK; render checked). The user ordered "implement all
and commit in between"; push and release not ordered. Open: Linux run, full release check, bevel/worm gears,
assembly joints are set up by hand (skill `gears`), helical `gear_check` takes tens of seconds.

## Demo 8 gearbox (2027-01-01): implemented and committed

`demos/08_two_speed_gearbox` plus a table row in `demos/README*.md`; tested with tag v2.10.0 on Windows, FreeCAD 1.1.4 (see
CHANGELOG). Open: model simplifications listed in the demo README. Observed: fusing the
teeth fails when a fillet touches the core cylinder tangentially (pinion z=31; core radius + 0.03 mm), `capture_view` waits
behind long `check_interference` calls on large gears.

## Release 2.10.1 (2027-01-01): published

Windows 86/1 (FEM mesh test patched the old module; fixed in 7fecf1c, FEM tests rerun green), Linux 85/2, stage 12 66/66
everywhere. Linux 26.3.0: `live_agents_locks`/`_token` failed because the FreeCAD instance segfaults (exit -11) about 25 s
after start. With add-on: 1 of 3 starts (2.10.1), 2 of 3 (2.10.0); without add-on 0 of 3. Not a regression; cause unknown.
The user approved publishing with the crash as a known limit. Tag v2.10.1 on d489098; PyPI, MCP registry and release files
checked afterwards. Next entry point only on order: find the crash (backtrace with gdb).

## Release 2.9.0 (2026-12-31): published

Windows and Linux/WSL2, 1.1.4 and 26.3.0, two stage 12 passes; results in `docs/releases/RELEASE_2.9.0.md`. Repeated
individually: `stagea2_locks` (Windows 1.1.4; Linux 26.3.0), `stagea3_token` (Linux 26.3.0). If it recurs,
investigate why an instance reported as ready accepted no connection under Linux. User approval to
publish: "if everything is green". Tag v2.9.0 on 678f607; PyPI, MCP registry and release files
checked afterwards. Next entry point only on order: plan for surfaces and sheet metal (below).

## Release 2.10.0 (2027-01-01)

Release check 1.1.4/26.3.0: Windows 87/0 (Ruff skipped, green on GitHub), Linux 86/1: `stagea3_token` 26.3.0, afterwards
8/8. Open: why under Linux an instance reported as ready refuses the first connection (also with 2.9.0). Next
step according to the user: maintainability and documentation. Postponed: comparison with standard sheets, real Linux/macOS machines.

## Maintainability steps 1-5 (2027-01-01): implemented, not published

Reason of connection errors; `tests/freecad_instance.py`; live checks are called `tests/live_*.py` (mapping in
`tests/README.md`); docs sorted in `docs/README.md`, release notes in `docs/releases/`; README shortened;
`docs/TOOLS.md` is generated (`scripts/generate_tool_docs.py`). Checked: 209 host tests, selected live checks
on 1.1.4, quick test on both versions. Not run: all 40 gates after the renaming, Linux. Open from the
plan: step 6 (split large modules), step 7 (Linux quick test on GitHub); both only on order.

### Linux error `stagea3_token` investigated (2027-01-01): cause not proven

`stagea2_locks` + `stagea3_token` eight times alternately on WSL/26.3.0: 0 errors, 32/32 server starts successful. The
failed run took 93 s instead of 41 s: presumably a timeout at the first `ping` instead of a refusal (conclusion, not
proven; `connect()` swallows the reason). Test weakness according to the code: `start_bridge.FCMacro` reports ready even when the server
could not start. Next step only on order: report the reason, ready only after `ping`.

## Plan for 2.10.0: large extension (user order 2027-01-01, implemented and published as 2.10.0)

Implement all proposals; then maintainability and documentation, only then release 2.10.0 (only on order).
1. Drawing check: missing hole/feature positions, duplicate/over-determined dimensions, slots, chamfers, angles,
   overlapping dimension texts, thread notes; mark heuristics as such.
2. GD&T: feature control frame follows the view, surface symbol, material conditions, datum check.
3. Motion with the FreeCAD solver (crank drive, four-bar linkage), smallest distance and path curve; feasibility first.
4. Face colours are kept on a new feature.
5. Cancel a running call; feasibility first.
6. Skills (10): check drawing, tolerancing, weldment, assembly instructions, motion study, laser parts/DXF,
   design for milling, screw joints, handover to the manufacturer, rebuild from scan/photo.
Postponed (user 2027-01-01): standard parts against standard sheets (no standard tables available, the user looks
for what is possible); test on real Linux and macOS (no devices).
Afterwards: maintainability and documentation.

## Surfaces and sheet metal (user order 2026-12-31, implemented on 2027-01-01, not yet published)

All gaps named on 2026-12-31 taken up. Implementation only on order. The order is a proposal:
1. Trim: for multi-part faces keep all connected pieces (according to the code only one partial face remains,
   reproduce with a test first).
2. Trim with a projected sketch/curve (direction selectable).
3. Mutual trimming of two surfaces with sewing.
4. Tangential filling surface no longer only as a fixed copy (`part_regenerate`).
5. Blend on closed edges (e.g. round boss on a plate); first check the state of the limit (from 2.7.0).
6. Blend on a right-angled transition; success with the CAD kernel uncertain.
7. Editable text on freeform surfaces (postponed so far); check feasibility first.
8. Sheet metal: press collision for the bend sequence (the sequence itself exists since 2.8.0 as a rule of thumb).
Cannot be taken up: G3 and higher is rejected by the CAD kernel.

Result: items 1-6 and 8 implemented, 7 changeable through `part_regenerate` instead of natively; limits in the CHANGELOG.
Checked (Windows): host 204 (2 skipped), native 155/155 and smoke 9/9 on 1.1.4 and 26.3.0, new gates
`stagef_shaping`, `stagef_freeform_text`, `stagef_press` on both (agent runs or final run),
`stagef_surfaces`/`stagef_options`/`stagef_text`/`stagef_sheetmetal` on the affected versions.
Not run: Linux, stage 12, visual check of the images.

## Text/engraving, freeform, surface tools and skill gaps (2026-12-31, committed and pushed to main, not yet published)

Implemented as in the CHANGELOG entry (233 default tools, 19 skills). Full run `release_check.py --passes 1`:
- Windows 1.1.4 and 26.3.0: host 204 (2 skipped), native 155/155, all gates, smoke 9/9; stage 12 33/33 each.
  Two failures on 1.1.4 were test errors (shared test profile in stage 12, old tool count in the BOM gate),
  corrected and repeated individually.
- Linux/WSL2 (gates and smoke only, 1.1.4 and 26.3.0): 67 passed. `stagef_cam_sim` 1.1.4 ran into the 30 s deadline
  (also with the last commit); `cam_ops.create_operation/edit_operation` now in `LONG_CALLS`, gate green afterwards on both
  Linux runtimes individually.
Not run: stage12c (needs an environment with mcp 1.30.0), native suite under Linux, second stage 12 pass, ruff
locally (CI checks). Text not checked for manual changes in the GUI and in intermediate states of parameter studies.
Next entry point: release only on order (then with two stage 12 passes).

## Gaps from the skill run-through (2026-12-31, included in the entry above)

Seven items fixed (CHANGELOG), gate `tests/stagef_bugfixes.py` on 1.1.4 and 26.3.0. Open: a running GUI call cannot
be cancelled (further calls wait; the long blockages came from overlapping teeth, very expensive per step);
face colours are lost on a new feature (only the object colour stays); poses/drives do not keep limits (report only).

## Skills and parametrics (2026-12-31, committed and pushed to main, not yet published)

Implemented as in the CHANGELOG entry (`get_skill`, `manage_configurations`, `manage_parameters`, expressions at creation;
232 default tools). Gates `stagef_parameters`, `stagef_expressions`, `stagef_options` on 1.1.4 and 26.3.0, host tests 204, stage 12 PartDesign/Draft/Mesh 7/7 (1.1.4). Not checked: Linux, headless;
new tools under document locks/approval dialog; skills not played through as a flow in FreeCAD
(gear construction and phase rule only computed; 3D printing dimensions are empirical values); real Excel XLSX;
the new tools are no `execute_batch` steps. Full run open. Commit/push/release only on order.

## Bend radii, standard parts (L6), point cloud, Gerber, MJCF (2026-12-31, committed and pushed to main, not yet published)

Implemented as in the CHANGELOG entry. Checked on FreeCAD 1.1.4 (Windows): host tests 203 OK (2 skipped), gates
`stagef_options`, `stagef_sheetmetal` (with workbench), `stagef_assembly_motion`, stage 12 `mesh_exchange` and `draft`;
API snapshots 1.1.4/26.3.0 new. Not checked: the new functions on 26.3.0 and Linux, full run; Gerber not opened in a
PCB program, MJCF not in MuJoCo. `from_solid` still has one radius. Next entry point:
commit/push and release only on order; then L1.

## Release 2.8.0 published (2026-12-30)

Tag v2.8.0 on 4667e68; PyPI, MCP registry and release files checked afterwards. Next entry point: only on order
(L1, L6, L9, L10, Docker, point cloud; bend radii per bend when creating formed sheet).

## Release 2.8.0 (2026-12-30)

Implemented: L2-L5, L7, L8, L11, L12, L13 (USD, Rhino). Open: L1 (postponed), L6, L9, L10, Docker, point cloud.
Full run Windows and Linux as in docs/releases/RELEASE_2.8.0.md; mouse gate not repeated. Release follows the commit
of this entry.

## Gap plan 2.8.0 (user order 2026-12-30)

- Implement: L2 hardening, L3 drawing check, L4 regenerate, L5 bend sequence, L7 measure tool search, L8 freeform,
  L12 FEM contact, L11 material removal simulation (height field), from L13 only USD and Rhino. L1 postponed.
- Per item only the necessary tests, commit, push; tick off table/plan in docs/Vergleich_MCP_2026-12-30.md (local). At the end
  a complete run, then prepare and publish the release. Several agents allowed.

## Plan before release 2.7.0 (user order 2026-12-29)

- Per block: only necessary tests on 1.1.4 and 26.3.0, commit and push. No release without a new order. Thoroughness before speed.
- A (defects): placeholders in the title block; deviations too small; detail view without hatching; FEM stress per part and local
  mesh refinement; helix direction/allowance; reproduce `stale_selection`/`geometry_not_ready` first.
- B (limits): coupled parts rotate along; tool "regenerate" for text, trimmed faces, frames; measure tool search without AI.
- C (extras): standard parts from own dimension tables (only open, known dimensions; no third-party files); weld seams as solids
  with a seam list; freeform (transition surfaces G1/G2, untrim).
- Next release after that: bend sequence/radii. Only on request: further formats, Docker. Later: CAM material removal simulation,
  FEM contact. Rendering dropped (glTF export for Blender exists).

## Release 2.7.0 published (2026-12-30)

- GitHub `v2.7.0` (3f81e85), PyPI and MCP registry checked. Next entry point only on order: bend sequence/radii.

## Final check release 2.7.0 (2026-12-30)

- 6ac58e1: Windows 56/56, Linux 55 green + 1 skipped (ruff), each 1.1.4/26.3.0, real sheet metal gate green four times;
  `freecad-smoke` (GitHub, run 52712499818) green. Next step: tag, GitHub release, PyPI, registry (ordered).

## Standard part dimensions compared (2026-12-30)

- Checked against public tables (not the standards), all fit; hex depth of countersunk screws corrected.
  Sources and gaps in the CHANGELOG. Next entry point: release 2.7.0 only on order.

## Full run after blocks A-C (2026-12-30)

- Windows 56/56 (1.1.4, 26.3.0). Linux 53 green, 2 on 26.3.0 (`stagea2_locks`, `stagea3_token`, "Connection refused")
  green twice on repetition, cause open. Ruff not installed under Linux.
- Real sheet metal gate (SHEETMETAL_DIR) green on all four combinations; a time limit bug was found and fixed
  (sheetmetal_* now 600 s). Windows+26.3.0: hat/box around 30 s in the addon, gate 18 min.
- Next entry point: release 2.7.0 only on order. To remember: bend radii/sequence; check standard dimensions against standard
  sheets; `blend` only checked on planar faces.

## Block C done (2026-12-30)

- `part_standard` (`standard_ops.py`, own nominal dimension tables), `part_weld` (`weld_ops.py`), `part_surface` blend/untrim/G2.
  Default 229 tools. G2 needs quintic side curves with the surface curvature, otherwise 26.3 narrowly rejects.
- Next entry point: full run Windows and Linux, report. No release without order.

## Block B done (2026-12-30)

- `part_regenerate` (`recipes.py`, recipe in `MCPRecipe`), coupled parts move along in the motion check,
  better `find_tools` hits (`scripts/measure_tool_search.py`, `tests/test_tool_search.py`). Default 227 tools.
- Next entry point: block C (standard parts from own tables, weld seams with seam list, freeform G1/G2 and untrim).

## Block A done (2026-12-30)

- Implemented: title block, single-line deviations, hatching of the detail view, visible centre lines, FEM `refine` and `parts`,
  helix `direction`, `allowance_mm` (profile/helix), selections stay valid after rejected calls, clearer messages.
- Findings: 1.1.4 draws cosmetic lines with `LineNumber` (no setter; rewriting assigns new tags); 26.3 calls the
  mesh refinements `MeshRefinementList`; helix 1.1 adds the allowance to the inner radius as well.
- Evidence: see CHANGELOG 2026-12-29 (block A). Open: Linux and stage 12 in the full run.
- Next entry point: block B.

## Full run on state b9acc4a (2026-12-29)

- Release check `--passes 2` with 1.1.4 and 26.3.0: Windows 55 PASS; Linux/WSL2 54 PASS, `stagea3_token` 26.3.0 red only in the full run
  (Errno 111, known flaky under WSL), green twice individually. Ruff (CI folder) clean. This closes the "not run"
  items on fits/demo 7 (native suite, stage 12, Linux, Ruff).
- No release: PyPI stays 2.6.0 without the changes since 21b24e9.

## Fits and demo 7 cycloidal drive (2026-12-29)

- Implemented according to the CHANGELOG. Proofread twice independently (documents only); found assembly errors fixed. The collision check saw
  only the end position, so the demo also checks the assembly paths (`assembly.py`, `blocked_ways`).
- Last runs: `run.py` complete exit 0 (motor 9/47/200 degrees without intersection, 10 assembly steps free); CAM plate/ring/disc
  without findings; flange FEM operation 0.0212 mm / 118 MPa, envelope case 0.0266 mm / 159 MPa (no strength approval).
- Tests: see CHANGELOG. On the final state 1.1.4 and 26.3.0 each 24 native tests and four gates PASS.
- Defects in the server (open): `cam_create_operation(kind="helix", direction)` has no effect (only StartSide); no allowance field for
  profile/helix; helix with OffsetExtra faulty (FreeCAD); `fem_get_results` without stress per part, `fem_create_mesh` without
  local refinement; detail view without hatching; deviations printed very small; occasionally `stale_selection`/`geometry_not_ready`.
- Committed along, but created before demo 7 already: parametric bolt circle (`assist_ops.py`, `partdesign.py`), free position of the
  diameter dimensions and sheet edge warning (`techdraw_ops.py`, `techdraw.py`). Never commit `docs/Analyse_*`.
- Bolt circle with variables: native test and `stagef_options` PASS on 1.1.4 and 26.3.0. After a rolled-back call
  face selections are stale (`stale_selection`): query again.
- Next entry point: push only on order; before a release, release check and `freecad-smoke` (new tool options).

## Demos, comparison run, registry (2026-12-29)

- Demo 5 (motion) and 6 (steps) run on 1.1.4; GIF in demo 6 only with Pillow (FreeCAD's Python has it, the venv does not).
- Registry: 2.6.0 listed since 2026-12-29 (`io.github.JakobThiessen/freecad-mcp-server`, a105f32); in future automatically after every PyPI upload.
- Comparison with SolidCraft (locally in the analysis file). Open defects: projection group places a view outside the sheet without
  warning; bolt circle parametric meanwhile (test of 2026-12-29); position of the diameter dimensions.

## Release 2.6.0 (2026-12-29, published)

- GitHub release v2.6.0 (4602656) and PyPI 2.6.0; the release trigger of `publish.yml` works.
- Attach release files from the workflow artefact `dist` (same bytes as PyPI).
- Release check `--passes 2`: Windows and Linux/WSL2 each 55 PASS, 0 FAIL, 1 SKIP (Ruff, green separately).

## PyPI (2026-12-29)

- 2.5.0 is on PyPI (Trusted Publishing, `publish.yml`, environment `pypi`); future GitHub releases upload automatically.
  A published release is therefore immediately on PyPI too: release still only on user order.

## Stages A, B, C from the comparison (2026-12-29, committed and pushed)

- Implemented according to the CHANGELOG; plan in `docs/Analyse_Plan_Ausbau_2026-12-28.md` sections 9/10 (local, never commit).
  Joint limits and hidden edges/title block existed already; chat in CAD dropped; freeform/rendering only a proposal.
- Findings: native Surface::Filling cannot do tangential (OCC `BRepOffsetAPI.MakeFilling` used); guide line
  WayPoints count Y downwards; DrawWeldSymbol made the page check reject all following calls (fixed).
- Full run Windows 1.1.4 (`--passes 1`): 26 PASS, stage 12 first red because of an outdated test expectation (dimensioning with 3 selections).
  Then stage 12 16/33: freshly created test folders under %TEMP% disappeared in the middle of the run (cause unknown, C:
  only 14 GB free). Re-run of the 17 missing sub-tests 17/17; no single run with 33/33.
- 26.3.0: `stagef_options`, `stagef_assembly_motion`, `stage13e_cam_reference` PASS. Linux/WSL not checked.
- Open: freeform/rendering only on order.

## Expansion plan P3-P7 and release 2.5.0 (2026-12-29)

- Implemented and pushed: P4, P3, P5, P6, P7 (part: `cam_gcode.py`, `bim_ifc.py`), version 2.5.0, `docs/releases/RELEASE_2.5.0.md` (CHANGELOG).
- Not implemented: item 20 (merge tools, hit rate not measurable), item 29 (sheet metal, only if needed), 27c/32/33.
- Findings: coupling joints do not move the second part along in static solving; addon probes with `-M` additionally load the
  user's installed addon (Mod folder).
- Full run (release state): Windows 52 PASS + `stage12c` individually on both versions; Linux/WSL2 50 PASS, 3 gates (26.3.0:
  a2_locks, a3_token, sheetmetal) green only in the individual run (connection refused / 30 s timeout). Stage 12 66/66 each, native 152.
- Old SDK environment for `stage12c`: WSL `~/venv-old`; Windows only a venv in the temp folder of an old session (may disappear).
- Mouse gate `stagec7d_mouse` PASS (Windows 1.1.4, 2026-12-29, clicks by computer use; background click does not work on Qt dialogs,
  full screen control needed; `FREECAD_TEST_VISIBLE=1`).
- Release 2.5.0 published on order on 2026-12-29 (tag v2.5.0, GitHub release); the user uploads to PyPI.
  Open: items 20, 29, rest of P7.

## Expansion plan P1/P2 (2026-12-29)

- P1 and P2 implemented (CHANGELOG). New gate `tests/stagef_batch_check.py` (in release_check).
- Lesson: do not shorten test output; P1 was pushed with red host tests, fixed in P2.

## Expansion plan P0 (2026-12-29)

- User order: expansion plan P0..P7 (without HTTP, FEM contact, CAM material removal simulation), push per package, at the end full run and prepare the release.
- P0: unknown arguments rejected, `set_placement` keeps values, 600 s for FEM result calls, yield curve rejected in transient.
- Checked: host 195 OK, `stagef_fem_advanced` 1.1.4 Windows. Native test `set_placement` extended, runs only in the full run.
  Load time of large FEM results without load still not measured (limit raised instead of measured).

## FEM deformation and heat (2026-12-28)

- Implemented without new tools: `nonlinear_geometry`, `analysis_type="thermomech"` with `temperature`/`heat_flux`/`convection` and thermal material.
- 26.3 renames: GeometricalNonlinearity is bool; DistributedHeatFlux instead of DFlux; InitialTemperature instead of initialTemperature.
- Checked: `tests/stagef_fem_thermal.py` 1.1.4 and 26.3.0; gates 15b/15d both, 15c 1.1.4; host tests 193 OK (2 skip); ruff clean.
- Open: Linux, full run; gate not yet in release_check.

## FEM plasticity, transient, bonded (2026-12-28)

- Implemented without new tools: `yield_curve`, `duration_s`/`time_step_s`, `shape_names`/`parts` (details docs/FEM.md). Contact postponed.
- Checked: `tests/stagef_fem_advanced.py`, thermal, 15b/15c/15d on 1.1.4 and 26.3.0 under Linux/WSL2; advanced also under Windows.
- Open: full run; combinations plasticity+transient/bonded unchecked.

## Sheet metal (2026-12-28)

- User: "SheetMetal ok" (download for development/tests). The clone lies outside the repository (scratchpad `smdl/SheetMetal`, 0.8.31, e0812b2);
  the gate needs `SHEETMETAL_DIR`. User Mod folder not changed. Not included in release_check.py.
- Open: only three tools (no fold/sketch-on-bend/relief options, no k-factor table).
- Stage 1 (2026-12-28): hem, fold along a line, miter/relief, material table (5 tools, `all,sheetmetal` = 232); gate green on both runtimes, Windows and Linux. Stage 2 implemented (create_shape, from_solid, rip, corner_relief, cutout; `all,sheetmetal` = 238), gate both runtimes, Windows and Linux green; open there: unfolding of ripped parts, hat/box, further corner shapes. Stage 3 implemented (add_forming, bend_table; `all,sheetmetal` = 240), gate both runtimes, Windows and Linux green; limits checked 2026-12-28 (rounding, open, rotation, blank), gates in release_check. Open: bend sequence/press collision. All three sheet metal stages (formings, bend table); table rule with networkx unchecked.
- Linux/WSL2 (2026-12-28): `tests/stagef_sheetmetal.py` with and without addon green on 1.1.4 and 26.3.0, same values as Windows.

## Four bugs from the demo building (2026-12-28)

- User order: fix tilted views, linuxcnc post 26.3, XZ sketch, toolpaths in images; commit and push, **full run and release only once at the end**.
- Implemented and checked specifically (see CHANGELOG). No full run, no Linux.
- Open: the live window does not show new CAM paths or only partly (only after saving + opening; redraw attempts without effect).
- Postponed by the user: CAM material removal simulation; gears/motion, discoverability, maintainability (needs more context first).
- To decide: GRBL tool change (explained, not yet implemented), SheetMetal, FEM expansion (which parts).

## Demos (2026-12-28)

- `demos/01_enclosure` .. `05_vise`, helper `demos/_demo.py` (MCP tools only, new documents, output into a temporary folder). Run on 1.1.4 and 26.3.0
  (Windows); not Linux.
- Found on the way, not changed: `capture_view` with `objects`/`section` shows the isometric view tilted (render.py `setViewDirection`
  without up axis); CAM export for GRBL does not warn that a tool change appears only as a comment `(M6)` in the program; image output shows no toolpaths.

## Release 2.4.0 (2026-12-28)

- **Published:** tag `v2.4.0` (ca92636), GitHub release with wheel, sdist, SHA256SUMS (from `git archive`); `test`, `codeql` and
  `freecad-smoke` (run 52367379117, 1.1.4 and 26.3.0 9/9 each) successful. PyPI not published.
- Release check: Windows and Linux/WSL2, each 1.1.4/26.3.0: stage 12 66/66, native 152, 20 gates, smoke 9/9, host tests and Ruff (Windows).
  First host test red (CHANGELOG entry missing). Under Linux 7 gates and 1 native test green only in the individual run: timeouts
  with two parallel full runs (cause assumed, because green individually) and a too narrow frequency tolerance (now 0.1 %).
- Not run: mouse gate `stagec7d_mouse`. Open: loading large transient FEM results may exceed the 30 s GUI limit
  (duration without load not measured); contact postponed; CAM simulation and real machine.
- `docs/Analyse_*` stays local (never commit, no `git add -A`).

## Release 2.3.0 (2026-12-28)

- **Published:** tag `v2.3.0` (870218e), GitHub release with wheel, sdist, SHA256SUMS; `codeql`, `test` and the
  `freecad-smoke` workflow (run 52264544490; also the one for 2.2.0) successful. PyPI not published.
- Night order item 4 done and pushed: headless (a320d79), intent tools (360db0d), FEM frequency/buckling (c41d1b2), mesh/Draft (76acb97),
  IFC single elements (e318859), CAM tapping (dd462db), preparation 6cebbc6. 227 default tools.
- Release check (6cebbc6 + test adaptation 5df006a): Windows and Linux/WSL2, each 1.1.4/26.3.0: stage 12 66/66, native 150/150, 17 gates,
  smoke 9/9; host tests and Ruff without findings. Four gates had outdated tool counts.
- Open: sheet metal (needs the third-party addon SheetMetal, approval missing), CAM simulation and real machine, FEM nonlinear/thermal/contact,
  IFC elements not parametric, tapping blocked on 26.x. PyPI not published.
- Seen, not changed: `create_job(post="linuxcnc")` raises ValueError on 26.3.0; the XZ sketch has V along global -Z.

## Release 2.2.0 (2026-12-28)

- **Published:** tag `v2.2.0` (910aeb1), GitHub release with wheel, sdist, SHA256SUMS. Packages built from `git archive`; the sdist excludes
  `docs/Analyse_*` (local file). PyPI not published.
- Version 2.2.0, release text `docs/releases/RELEASE_2.2.0.md`. Re-check after 3212fb1: host, native 145, smoke (Windows/Linux), stage 12 1 pass 33/33 (Windows);
  outdated test (colour on `App::Link`) adapted (9fc2023). Gates not run again.

## Release check (2026-12-28, state e4571f7)

- Windows (1.1.4, 26.3.0) and Linux/WSL2 (both): 39 PASS each (host, native 144, 16 gates, stage 12 66/66, smoke); Ruff separately without findings.
- Afterwards (checked only specifically, natively on Windows): `set_layout` hidden_lines/center_marks, link colours, README shortened.

## Night order (user, late 2026-12-27) - work through without questions

1. Release check Windows (1.1.4, 26.3.0) and Linux; commit, push.
2. Small open items: TechDraw centre lines/hidden edges; `set_color` on `App::Link`; shorten the README (with an example).
3. Release 2.2.0 (the GitHub release is ordered by the user; PyPI NOT).
4. Analysis table "not yet implemented": everything "medium" and "low" and "intent tools", in order, test, commit, push each:
   PartDesign (helix, primitives, thread), operation without GUI, sheet metal (SheetMetal ONLY with an explicit "SheetMetal ok": third-party code),
   FEM, CAM (tapping, simulation; a real machine is not possible), BIM (IFC import), mesh, Draft, intent tools (hole pattern on a face and more).
   Not ordered: gears/motion simulation (high), discoverability, maintainability.
5. Release 2.3.0, then demo proposals. No `claude` CLI runs. Never commit the analysis file.

## Step 5 standard parts (2026-12-27)

- User decision: no module and no shipped parts, only the guide `docs/PART_LIBRARY.md` (own library with existing tools).
- Licence situation if wanted after all: Fasteners workbench LGPL-2.1+, FreeCAD-library CC-BY 3.0, project MIT.
- All five steps of the analysis are done; open before a release: stage 12, Linux, full suite on 26.3.0 with the state from step 4.

## Step 4 intent tools (2026-12-27)

- `freecad_addon/freecad_ai_bridge/assist_ops.py`, host in `tools/partdesign.py`; module in `security.py` and `gui_executor.py` (mutates).
- Machine dimensions (usual DIN/ISO values) are in `assist_ops.SCREWS`; profile dimensions allow no functions, min/max as derived VarSet values.
- Open: screw bodies (step 5, clarify licence), lid without snap fit, enclosure without cut-outs.

## Step 3 assembly joints (2026-12-27)

- `distance`, `parallel`, `angle` in `assembly_ops.py` (`_orient`, `_apply_value`, `_require_satisfied`) and `tools/assembly.py`;
  contract in docs/CONTRACTS.md. Gearbox/belt/screw joints and `perpendicular` (= angle 90) not implemented.
- Checked: native 1.1.4 and 26.3.0, host tests, Ruff, task self-test 15/15, AI task `joints` on 1.1.4. Stage 12 and Linux open.
- Open: `set_color` on `App::Link` does not work; next would be step 4 (intent tools), only on order.

## Step 2 task collection (2026-12-27)

- Built: `scripts/task_eval.py`, `task_defs.py` (14 tasks), `task_check.py`, `docs/TASKS.md`. Self-test 14/14 on 1.1.4 and 26.3.0.
- AI run 2026-12-27: 14/14 (details and findings in `docs/TASKS.md`), runnable from the app since the user's CLI login (Pro subscription, no extra usage).
- Fixed: hint against `execute_python` (app.py `USAGE_NOTES`), batch pocket without `length`. Open: no centre lines/hidden edges,
  harder tasks with repetitions. Next: step 3 assembly joints.
- Test FreeCAD runs invisibly (`tests/freecad_process.py`, own desktop); the session's `mcp__freecad__*` tools point to the user's
  FreeCAD instance and are not used for tests.

## Release check c06b9e7 (2026-12-27, Windows)

- `release_check.py` with 1.1.4 and 26.3.0: 39 PASS, 0 FAIL, 1 SKIP (Ruff not in the venv, separately without findings). Stage 12 66/66 each, native 140 each, smoke 9/9 each.
- WSL wrapper never run so far.

## After 2.1.0, step 1 "seeing" (2026-12-27)

- Order 1 seeing, 2 task collection, 3 assembly joints, 4 intent tools, 5 standard parts (confirmed by the user). Always check against
  `docs/Analyse_FreeCAD_MCP_2026-12-27.md` (local only, never commit) what is open.
- `capture_view`: `direction`, `section`, `objects`, `page_name` (drawing in `freecad_ai_bridge/render.py`). Findings: face colours as 3-tuple
  (alpha 0 is transparent in 1.1); drawing frames only with the page view open; origin planes of `App::Part` are "visible" and infinite.
- Checked (Windows): host tests, Ruff, native suite 141 each on 1.1.4 and 26.3.0. Stage 12 and Linux/WSL not run with this state.
- Next: step 2 task collection.

## After 2.1.0: analysis, release script, splitting (2026-12-27)

- Analysis (strengths/weaknesses/usage) delivered to the user (outside the repository). Order: items 1 (release script), 2 (object type test), 5 (slimming).
- Implemented, see CHANGELOG. New tools in future in `src/freecad_mcp/tools/<area>.py`; `server.py` passes all names through.
- `.gitattributes` (LF for `*.sh`) created with the user's approval.

## After 2.0.0: FEM result view (2026-12-27, branch `v2`, not committed)

- `fem_show_results` (M41) implemented; `stage15b/c/d` green on 1.1.4 and 26.3.0 (Windows). Open: Linux, stage 12, release (presumably 2.1.0, only on order).
- Found and fixed: `list_objects`/`list_objects_page` failed on documents with a FEM mesh (2.0.0 too). Candidate for a patch release.
- **Published:** 2.1.0 (2f8a007, tag `v2.1.0`), GitHub release with wheel, sdist, SHA256SUMS; GitHub `test`, `codeql`, `freecad-smoke` green. Open: PyPI (user).
- Release 2.1.0: Windows and Linux/WSL2, 1.1.4 and 26.3.0 green (stage 12 66/66, native 139/139, 16 gates, smoke 9/9 Windows).
- Regression run 2026-12-27: Windows, 1.1.4 and 26.3.0: native suite 139/139, stage 12 parallel 33/33 (1 pass), 16 gates green (stage15b after correcting the expected tool count in the gate), smoke 9/9, host tests 193, Ruff. Linux not run.
- Local installation on 2026-12-27 to 2.0.0 (d9f8554, addon 1.0.0 in v1-1 and v26-3; old addon in `%USERPROFILE%\FreecadAIBridge-0.12.0-Backup`).
- BIM B16 fence and B19 implemented as `bim_create_specialist`, `stage14a` 1.1.4/26.3.0 green.
- Order 2026-12-27: first FEM, then BIM (fence, B19), afterwards move everything still on 1.x to 2.0.

## Version 2.0, V2e: release 2.0.0 (2026-12-27)

- **Published:** `main` at 0200d4f, tag `v2.0.0`, GitHub release with wheel, sdist, SHA256SUMS; GitHub `test`, `codeql`, `freecad-smoke` green on 0200d4f.
  Open: PyPI (user; `twine check` before, not installed here). The local `main` in the main folder still points to 4d5d0f9: `git pull` only together with the addon update.
- Version 2.0.0, migration guide (README EN/DE, `docs/releases/RELEASE_2.0.0.md`), `docs/CONTRACTS.md`/`USER_GUIDE.md` to 2.0; README example played through on 1.1.4 and 26.3.0.
- Check: Windows and Linux/WSL2, each 1.1.4/26.3.0: stage 12 (2 passes) 66/66, native 139/139, 16 gates; Windows `freecad-smoke` locally 9/9. Not run: `stagec7d_mouse`.
- Correction to V2d: the native suite there ran against the installed 0.12.0 addon. An own test macro must remove the `freecad_ai_bridge` modules loaded at FreeCAD start
  (like `tests/start_bridge.FCMacro`) and check the load path.
- Test bug fixed after the release (2026-12-27): `tests/freecad_process.py` ends the whole process group under Linux (before, FreeCAD 1.1.4 behind `AppRun` stayed on the port).
  New runners that start FreeCAD must use `freecad_process.start`/`stop`. Next according to the user: BIM, FEM etc., then remove worktree/branch `v2`.
- User decision 2026-12-26: BIM, FEM and the other open items as well as deleting worktree/branch `v2` only after release 2.0.0.

## Version 2.0, V2d: required document, bridge API 1.0.0 (2026-12-26, branch `v2`, implemented and checked under Windows, not approved)

- Host: `doc_name` required everywhere (`server.py`, `schema.py`), `save_document`/`close_document` translate to `name`. Addon: `gui_executor.py` rejects a missing document with `document_required`; `contracts.py` 2.0/1.0.0.
- **Evidence (own instances, 1.1.4 and 26.3.0, Windows):** Ruff clean, host tests green; native suite 139/139; stage 12 `--passes 1` 33/33 (24 in the main run, 9 made up after two gates
  mark their intentional calls without a document with `document_omitted`); 16 further gates; `ci_freecad_smoke` 9/9; mixed pairs 1.x host/new addon and new host/0.12.0 addon (own probe script, not in the repository).
- **Not run:** `stagec7d_mouse` (needs operation), Linux, second pass.
- **Next entry point (only on order):** commit V2d, then V2e (docs, READMEs, release 2.0.0).

## Version 2.0, V2c: uniform result format (2026-12-26, branch `v2`, implemented and checked under Windows, not approved)

- New `src/freecad_mcp/contracts.py` (envelope 2.0, `success`, `contract_failure`, `tool_result`); `server.py` and `schema.py` converted, addon and bridge API 0.12.0 unchanged.
  `tests/test_deprecation_v2a.py` is now called `tests/test_envelope.py`. New environment variable `FREECAD_GATE_FIELD_LOG` (logs the answer fields).
- **Evidence (own instances, 1.1.4 and 26.3.0, Windows):** Ruff clean, host tests green; stage 12 `--workers 3 --passes 1` 33/33 each, 16 further gates PASS per version.
  Field comparison: 115 of 117 tools seen live; not seen `export_obj`, `part_surface`, `partdesign_shapebinder`.
- **Not run:** native suite (addon unchanged), `stagec7d_mouse`, Linux, `freecad-smoke`, second pass.
- V2c and V2d are only approved together; `main` stays on 1.x until then. Work happens in `.claude/worktrees/v2` (set `PYTHONPATH` to its `src`, the venv points to `main`).
- **Next entry point:** V2d on branch `v2`.

## Version 2.0, V2b: test gates prepared (2026-12-26, implemented and checked under Windows, tests only)

- New `tests/gate_client.py` (reading both formats, `GateSession` refuses calls without a document, `document_omitted`, `FREECAD_GATE_SIMULATE_V2=1`) and `tests/test_gate_client.py`;
  converted: `mcp_smoke.py`, `stage12c_operations.py` (shared client `Mcp`), opt-in gates, `stagea1`-`a3`, `stagec7d_approval`, `test_tool_contracts.py`, one line in `freecad_integration.py`.
- **Evidence (own instances, 1.1.4 and 26.3.0):** host 182/182, Ruff clean; stage 12 `--workers 3 --passes 1` 33/33 (1573 s / 2269 s), then because of a test correction
  `draft` and `stage12b_draft` repeated per version; native suite 139/139 (on 1.1.4 before the last line change, the changed test repeated individually);
  eleven opt-in gates, `stagea1`-`a3`, `stagec7d_approval`, `stage12c_operations` green.
- Simulated 2.0 format on 1.1.4: stage 12 33/33 (29 in the full run, the others after the correction), 14 of 15 further gates; `stagea2_locks` expects the real code `document_locked`.
- **Not run:** `stagec7d_mouse` (needs operation), Linux, `freecad-smoke`, second pass.
- `stage12c_operations` needs `FREECAD_12C_OLD_PYTHON` (venv with `mcp<2`, checked with 1.30.0). Do not set `FREECAD_MCP_PORT` in the environment: it overrides the port of every test instance.
  Always start own MCP probes with an own port; without it 9875 applies, that is the user's session.
- **Next entry point (only on order):** V2c on an own branch (remaining list in docs/archive/V2_CONTRACT.md, "Stand V2b") or release 1.11.0.

## Version 2.0, V2a: warning on a missing document (2026-12-26, implemented and checked under Windows, no version change)

- Code only in the host: `schema.py` (`DOCUMENT_FALLBACK_TOOLS`, `with_deprecation_warning`, `deprecations_report`, call in `_serialized`), `get_capabilities.deprecations` in `server.py`.
  120 tools; `list_objects` and `screenshot` warn in a second text block. Contract: docs/CONTRACTS.md. Addon and bridge API 0.12.0 unchanged.
- **Evidence (own instances):** host 174/174 (new `tests/test_deprecation_v2a.py`), Ruff 0.17.8 clean; stage 12 `--workers 2 --passes 1`, both versions at the same time:
  1.1.4 33/33 (2115 s), 26.3.0 33/33 (2897 s); MCP probe of the warning (object, list, image, save, error) on both.
- **Not run:** native suite (addon unchanged), opt-in gates, Linux, `freecad-smoke`, second pass.
- 1.11.0 is not prepared; the texts say `since: 1.11.0`. If the version is assigned differently, adapt `deprecations_report`.
- `inspect_object` returns text with memory addresses for some properties (`<Solid object at ...>`): mask when comparing 1.x against 2.0 in V2c.
- **Next entry point (only on order):** V2b (gates: shared helper, `doc_name` everywhere) or release 1.11.0.

## Version 2.0: contract confirmed (2026-12-26, planning only)

- Contract [docs/archive/V2_CONTRACT.md](docs/archive/V2_CONTRACT.md): uniform result format and required `doc_name`, breaks per tool, migration, partial stages V2a-V2e. **Decisions V1-V10 confirmed by the user as recommended on 2026-12-26.**
- Recounted on `86a41e9` from the tool registration (rule and script in the contract): 275 tools, 127 not structured, of which `doc_name` may be missing for 119
  (plus `save_document` with `name`, so 120). All are in core, sketch, part and partdesign. The old number 126 was already one too low on 2026-12-24.
- Most important finding: the 127 tools report errors with `isError=true` without a code, the 148 structured ones with `isError=false`. Decision V1: `isError=true` and envelope everywhere.
- Open pull requests and issues on 2026-12-26: none. Not checked: the field lists per tool against real answers (derived from the source, acceptance in V2c); FreeCAD did not run.

## Older entries

State up to 2.0 (releases up to 1.10.1, stage logs 1-15, model orders): [docs/archive/memory_bis_2026-12-25.md](docs/archive/memory_bis_2026-12-25.md). New entries keep coming here, at the top.

## Environment and installation

- Workspace: `D:/Proj/FreeCad/FreeCad_MCP_Server`.
- Verified with FreeCAD 1.1 under Windows and MCP host Python 3.10.
- FreeCAD program: `C:/Program Files/FreeCAD 1.1/bin/freecad.exe` (since 2026-11-10
  version 1.1.4; 1.1.1 uninstalled). MCP SDK venv 1.30.0, pyproject `>=1.30.0,<2`.
- Installed addon at the last comparison:
  `%APPDATA%/FreeCAD/v1-1/Mod/FreecadAIBridge`.
- Before the update it was backed up to:
  `%APPDATA%/FreeCAD/v1-1/FreecadAIBridge_Backup_20260915_231952`.
- All eleven installed Python files matched the workspace at the last hash
  comparison. No evidence for the currently loaded code.
- `tests/start_bridge.FCMacro` starts a workspace-based bridge on
  port 9876 in a separate FreeCAD instance. Default installation: port 9875.
- The last working instance contained the vice model. Process IDs,
  connections and open documents are not reliable across chats.
- Addon changes need reload/restart; MCP schema changes need
  an MCP restart. Do not end or overwrite a user session unasked.
- Many existing code changes are still uncommitted. Check the current Git status
  and keep all existing changes; no automatic commits.

## Relevant files and model

- `src/freecad_mcp/server.py`: MCP tool registration and forwarding.
- `src/freecad_mcp/connection.py`: XML-RPC client.
- `freecad_addon/freecad_ai_bridge/`: executor, security and CAD operations.
- `tests/test_*.py`: local regressions and tool contracts.
- `tests/freecad_integration.py`: live geometry tests.
- `tests/mcp_smoke.py`: real MCP stdio end-to-end test.
- `tests/verify_model.py`: check the saved example and exports.
- `models/praezisions_schraubstock.py`: reproducible demo build in stages.
- `examples/Praezisions_Schraubstock_MCP.FCStd` and `.step`, `.stl`, `.png`:
  vice with 17 bodies, 133 tree objects, 18 fully constrained sketches.
- The model has a simplified thread, no certified load capacity and no
  complete global parameter linking. Built by Python so far;
  therefore no proof yet of the new workflow without a Python way out.

## Verified technical pitfalls

- `Sketch.solve()` returns the solver status, not degrees of freedom; use `DoF` and
  `FullyConstrained`. No `Sketcher.Constraint("Lock", ...)`.
- FreeCAD 1.1 pad: `SideType`; older fallback: `Midplane`.
- PartDesign loft/pipe have no `Solid` property. Shell requirements
  belong to Part and are rejected for PartDesign so far.
- Pattern references are LinkSub references to body OriginFeatures by `Role`.
- A hole must be in the body before `Depth` is assigned. ISO sizes are called
  for example `M6x1.0`, not just `M6`.
- Update the GUI before `fitAll()`; after a mesh export update/fit again before
  image output. Otherwise the preview can look clipped.
- Raw Python is no sandbox. Loopback without authentication is only suitable for
  trusted local clients; no port forwarding.
- CAD computations already running can still finish after a timeout.
- Pylance MCP needs an explicit `workspaceRoot` here. `rg` was not available.

## Upkeep at every handover

Add the following block per stage worked on and update status/next
step at the top. Do not duplicate recurring basic information.
Additionally per completed step add a dated short entry at the top of
[CHANGELOG.md](CHANGELOG.md) (new/changed/fixed/tests/docs).

```text
Date / stage / status:
Implemented (concrete functions and variants):
Affected files and API changes:
Tests (command, environment, result; tests not run with reason):
Acceptance criteria (met / open):
Decisions and reasoned deviations from the plan:
Blockers or remaining sub-tasks:
Installation / loaded code / open test documents:
Concrete start order for the next chat:
```
