# Changelog

**English** | [Deutsch](CHANGELOG.de.md)

All relevant changes to the FreeCAD MCP server, per completed step
(stage, partial stage or maintenance step). The newest entries are at the top; every
entry names date, commit/tag (if any), new functions, changed
contracts/behaviour, fixes with cause and the evidence of the checks in short.
Detailed run data: [memory.md](memory.md); contracts: [docs/CONTRACTS.md](docs/CONTRACTS.md).

Categories: **New** (tools/options), **Changed** (contract/behaviour, migrations
marked), **Fixed** (bugs with cause), **Tests**, **Docs**.

## 2027-01-02 - Demos 09-20 for the new toolsets

- **Docs:** demos 09-20 with scripts, images and GIFs (gears, furniture, house, steel canopy, engine, valves, motor
  drive, springs and seals, printing, laser box, roofs and stairs), listed in [demos/README.md](demos/README.md).
- **Tests:** each demo ran on FreeCAD 1.1.4 (Windows); not run on 26.3.0 or Linux, prompts not tried.
- **Open:** tool bugs found by the demos, see [memory.md](memory.md); demos 13 and 19 are reduced because of them.

## 2027-01-02 - Roof fittings, stairs with turns, milling bridge (not released)

- **New tools** (370 with every opt-in set, default 233 unchanged): `roof_window_create`, `roof_dormer_create`,
  `roof_covering_create`, `stair_create`, `crank_inline_create`, `wood_milling_create`.
- **New options:** `roof_frame_create` shapes `shed`, `hip`, `half_hip`, `mansard`, `flat` and collar beams;
  `wood_joint` kind `biscuit`; `cabinet_check` hole distances (`min_edge`, `min_web`, `min_wall`); `print_split`
  `connector="dovetail"`.
- **Fixed:** gable walls (and BIM walls from code) failed when the target document was not the active one, because the
  native Arch and Draft calls build in the active document.
- **Tests:** results in [memory.md](memory.md).
- Limits: milling speeds are starting values, no machine was run; dormer roofs are not covered; mansard break purlins
  need posts or walls.

## 2027-01-02 - Machine element and workshop toolsets (not released)

- **New:** opt-in toolsets `drivetrain` (6 tools), `springs` (4), `valve` (3), `emotor` (4), `engine` (6), `woodwork` (6),
  `carpentry` (5), `steelwork` (6), `printing` (7) and `laser` (7); guide [docs/WORKSHOP.md](docs/WORKSHOP.md), skills
  `machine-elements`, `woodworking`, `steelwork`; `laser-cutting` and `printing` extended. The default tool count (233) is
  unchanged, 364 with every opt-in set.
- **Fixed during development:** tools whose name does not start with the toolset name (`shaft_`, `motor_`, `steel_`,
  `print_` and others) were offered by default; the host tests found it before any release.
- **Tests:** results below in [memory.md](memory.md).
- Limits: strength, load and life values are estimates, not a verification; table values are not checked against standards.

## 2027-01-02 - Gear toolset (not released)

- **New:** opt-in toolset `gear` with seven tools: `gear_design`, `gear_create`, `gear_create_pair`,
  `gear_create_planetary`, `gear_check`, `gear_data_table`, `gear_create_wheel`; `part_regenerate` rebuilds gears and
  wheels. Guide [docs/GEARS.md](docs/GEARS.md), skill `gears` rewritten. The default tool count (233) is unchanged.
- **Changed:** the tool search maps "gear" to the gear tools instead of "helix".
- **Fixed:** `call_function` takes its module and function names positionally only, so a tool argument called `module`
  no longer collides with them. During development: ring teeth were half a module too long (cutter arcs on the wrong
  radius), and internal pairs interfered until the ring teeth are shortened.
- **Fixed during development:** helical teeth built by a sweep took over 10 minutes on FreeCAD 26.3; they are now lofted
  through turned sections (herringbone halves sewn), same times on both versions.
- **Tests:** 221 host tests (2 skipped); `tests/live_gears.py` over MCP on Windows, FreeCAD 1.1.4 (188 s) and 26.3.0
  (216 s), new gate in `release_check.py`.
- **Open:** bevel and worm gears, tolerances, full strength verification; not run on Linux.

## 2027-01-01 - Demo 8: two-speed gearbox

- **New:** `demos/08_two_speed_gearbox` (helical involute gears, shafts, bearings, housing, tooth root FEM, hand check, motion GIF, FEM picture). Gear
  data from the public WatchYourSTEP task. No server or add-on change.
- **Tests:** `run.py`, `fem.py`, `strength.py` run through on Windows, FreeCAD 1.1.4, server and add-on of tag v2.10.0:
  33 parts, three gear pairs without overlap, tooth root von Mises 125/166/128/155 MPa. Not run on 26.3.0, Linux or 2.10.1.
  `animation.py` rendered the 74 frames the same way; the final GIF was assembled from them with its `save_gif`.

## 2027-01-01 - Release check for 2.10.1

- **Published:** tag `v2.10.1` on d489098; GitHub release, PyPI and MCP registry, checked afterwards.
- **Fixed:** `tests/freecad_integration.py` patched the FEM mesh time limit in the old module after the split.
- **Tests:** Windows 86 passed / 1 failed (that test, fixed and rerun green) / Ruff skipped; Linux 85 / 2 / 1; stage 12 66/66 on all four runtimes.
- **Open:** under Linux the FreeCAD 26.3.0 test instance with the add-on sometimes segfaults (also with the 2.10.0 add-on; without add-on 0 of 3 starts). This is the cause behind the earlier `stagea3_token` failures; why it crashes is unknown.

## 2027-01-01 - English documentation with a German version

- **Changed:** the pages under `docs/` are now English (`X.md`); the previous German texts lie next to them as `X.de.md`. Every page has the switch line at the top like the README. German pages and `README.de.md` link to the German versions. `CHANGELOG.md`, `memory.md`, `AGENTS.md` and `Notice.md` are handled the same way; `docs/archive/` stays German.
- **New:** `scripts/generate_tool_docs.py` also writes `docs/TOOLS.de.md` (German frame, tool descriptions English as in the server).
- **Fixed:** the Linux jump link in both READMEs led nowhere; three table rows were missing in `docs/LINUX.de.md`.
- **Tests:** consistency and user guide tests; check of all relative links and anchors.

## 2027-01-01 - Release 2.10.1: maintainability steps 6 and 7

- **Changed:** internal helpers of `part_ops`, `bim_ops`, `cam_ops`, `partdesign_ops`, `fem_ops`, `techdraw_ops` and
  `assembly_ops` moved into `*_support.py`; definitions unchanged, RPC surface unchanged.
- **New:** `freecad-smoke` also under Linux (green on 1.1.4 and 26.3.0), macOS as an experiment; `release-dry-run` checks
  the package path and signature verification without publishing (green); actions raised (PRs 7, 8, 9).
- **Fixed:** ending the test instance under macOS (EPERM).

## 2027-01-01 - Maintainability step 5: tool overview and number check (not yet published)

- **New:** `scripts/generate_tool_docs.py` generates `docs/TOOLS.md`; host tests check that the file is current and
  the stated numbers for sheet metal, coordination and skills.
- **Fixed:** outdated tool counts in the texts on sheet metal (239 instead of 245), coordination (234/214/233 instead of 237) and
  the total of all opt-in sets (287 instead of 291; with sheet metal 303).
- **Tests:** 209 host tests.

## 2027-01-01 - Maintainability step 4: README shortened (not yet published)

- **Changed:** README (de/en) from about 890 to 540 and 510 lines; toolsets, Linux/without a window and several agents
  into own pages (`docs/TOOLSETS*.md`, `docs/LINUX*.md`, `docs/MULTI_AGENT*.md`), test flow into `tests/README.md`,
  tool lists into `docs/TOOLS.md` (step 5). User guide: skills and what is new since 2.10.0.
- **Tests:** 206 host tests.

## 2027-01-01 - Maintainability step 3: documentation sorted (not yet published)

- **New:** `docs/README.md` (contents), `docs/ARCHITECTURE.md`.
- **Changed:** release notes are in `docs/releases/`; AUDIT, CI_PLAN, V2_CONTRACT, ACCEPTANCE, COVERAGE in
  `docs/archive/`. References adapted.

## 2027-01-01 - Maintainability step 2: test helpers and names (not yet published)

- **New:** `tests/freecad_instance.py` starts test instances and waits until the bridge answers; `tests/README.md`.
- **Changed:** live checks are called `tests/live_<area>_<topic>.py` (mapping to the old names in `tests/README.md`).
- **Tests:** 206 host tests; on 1.1.4 the three agent checks, joint motion, expressions and the parallel runner (2 gates).

## 2027-01-01 - Maintainability step 1: connection reason (not yet published)

- **New:** `connect` and connection errors name the reason (refused, no answer within the time limit, other).
- **Fixed (test):** `start_bridge.FCMacro` reported "ready" even when the server could not start.
- **Tests:** two new host tests; 206 green (2 skipped).

## 2027-01-01 - Release 2.10.0

- Version 2.10.0 in `pyproject.toml`, `package.xml`, `server.json`; READMEs and `docs/releases/RELEASE_2.10.0.md`.
- Release check on 1.1.4 and 26.3.0: Windows 87/0, Linux/WSL2 86/1 (`stagea3_token` 26.3.0 sporadic, afterwards 8/8 individually).
- Fixed: unused import in `motion_study.py` (GitHub Ruff red).

## 2027-01-01 - Drawing check, GD&T, motion with solver, colours, cancel, ten skills

- **New:** `techdraw_inspect_page(check=true)` reports missing hole/boss positions, duplicate dimensions, closed
  chains, slots, chamfers/angles, text overlap, unnamed threads, missing datums (heuristic).
- **New:** GD&T symbols follow their view, material conditions M/L, surface symbol.
- **New:** motion check with `motion.solver` (joint chains through the Assembly solver), `clearance`, `trace`;
  `assembly_create_joint` warns if revolute joints stay open despite success.
- **New:** face colours are kept in the server's modelling steps.
- **Changed:** `cancel_job` cancels running batch, collision, study and export runs between two steps;
  without `job_id` the running call. The bridge server handles requests in threads. A single CAD kernel call
  cannot be cancelled.
- **New:** skills drawing-review, tolerancing, motion-study, weldment, assembly-instructions, laser-cutting,
  milling-design, screw-joints, manufacturing-handover, scan-rebuild (29 skills).
- **Fixed:** STEP export of an assembly lost the part names; a second identical standard part now warns (own
  BOM row).
- **Tests:** new gates `stagef_drawing_review`, `stagef_linkage`, `stagef_colour_cancel`.

## 2027-01-01 - Surfaces, text on freeform surfaces, press collision

- **Fixed:** `part_surface blend` reported success for some edge positions and for closed edges although the
  surface shot far past the edges (up to 117 mm on 30 mm parts, also in 2.9.0). The blend is now built from
  cross-section curves; closed edges (both) work, folded results are rejected.
- **New:** `trim` keeps the whole connected piece of a multi-part face, projects a sketch/curve with
  `direction`, trims two surfaces against each other with `keep_tool` and sews them.
- **New:** tangential filling surfaces can be rebuilt with `part_regenerate`; re-assignment of the edges in the
  object coordinate system (also after rotation and size change).
- **New:** `part_shapestring` embosses/engraves on freeform surfaces (constant depth; not `editable`, but
  `part_regenerate`); rejected for more than 60 degrees of face rotation; 4-22 s per short word.
- **New:** `sheetmetal_bend_table(press_brake=...)`: collision per bending step against punch, die and beam, only
  parallel bends, otherwise `not_checked`.
- **Tests:** new gates `stagef_shaping`, `stagef_freeform_text`, `stagef_press` (in `release_check`); results in
  `memory.md`. README typo in the comparison table fixed.

## 2026-12-31 - Release 2.9.0

- Version 2.9.0 in `pyproject.toml`, `package.xml`, `server.json`; READMEs and `docs/releases/RELEASE_2.9.0.md`.
- **Tests:** release check with two stage 12 passes under Windows and Linux/WSL2, FreeCAD 1.1.4 and 26.3.0:
  host 204, native 155/155, stage 12 66/66, smoke 9/9. Three gates failed once each in the full run (timeout
  or bridge not reachable) and passed unchanged individually; cause under Linux not found. Details in
  `docs/releases/RELEASE_2.9.0.md`.
- Published: tag `v2.9.0` on 678f607; GitHub release with wheel, sdist and SHA256SUMS; PyPI and MCP registry 2.9.0
  checked afterwards.

## 2026-12-31 - Text and engraving, freeform, surface tools, bugs from playing through the skills (not yet published)

**New** (one default tool, now 233; two skills, now 19)

- `part_spline`: 3D spline through 2..1000 points (interpolate or approximate, closed, end tangents).
- `part_shapestring`: up to 20 lines, `line_spacing`, `angle`, `align_x`, `align_y`, `editable` (planar faces and outer
  cylinder faces; later changes that would make the text invalid are rejected and reverted).
- `part_loft` with `guide_names` (curve network, 1..16 guide curves); `part_sweep` with up to 3 `guide_names` and `guide_mode`.
- `part_surface`: `kind=fit` (point cloud/mesh), `filling` with `guides`; `part_validate`: curvature, continuity, control points,
  check of the guide curves; `part_regenerate` changes splines and point surfaces; `capture_view(shading="zebra"|"curvature")`.
- Skills `freeform` and `lettering`.

**Changed**

- A line break in `part_shapestring` creates a new line (rejected before).
- `part_sew` also sews shells and face compounds (e.g. STEP/IGES imports).
- `fem_check` reports `mesh_outdated` after geometry changes; `fem_solve` then requires re-meshing.
- `bim_inspect` names `area_m2` for spaces; `bim_import_ifc` counts all shapes with faces.

**Fixed**

- BIM: space broke after layered material (face numbers of the walls); gable roof in the IFC export with only a third of the volume.
- FEM: `stale` stayed `false` after geometry changes.
- `manage_configurations import_table`: formatted empty cells in XLSX.
- `cam_delete`: wrong hint in the preview.
- CAM: creating/changing operations (e.g. 3D surface) aborted after 30 s under Linux although FreeCAD kept computing;
  the deadline is now 600 s (occurred already with the last commit).
- 17 existing skills played through on real tasks and corrected; in the gear skill the order was wrong.

**Tests**: new gates `stagef_text`, `stagef_freeform`, `stagef_surfaces`, `stagef_gaps` and the parametric gates in
`release_check.py`; the run uses its own FreeCAD profile so that no installed addon hides the working state.

## 2026-12-31 - Gaps from playing through the skills (not yet published)

**New**

- `preview_delete` / `delete_objects`: `features_only=true` deletes single PartDesign features; the following feature is rebuilt on
  the previous one, `blockers` names what still uses the feature.
- `assembly_check_collisions`: `motion.max_seconds` (default 540); result with `complete`, `within_limits`, `limit_violations`.
- `assembly_inspect`: `position` and `limits_exceeded` for joints with limits.

**Changed** (only additional information, no new rejection of previously valid calls except the expression below)

- `assembly_set_component_pose` warns if the pose exceeds a joint limit (still sets it).
- Pocket, groove, subtractive loft/pipe without a volume change report a warning.
- `set_expression` on `AttachmentOffset` of an unattached object is rejected (`invalid_arguments`); without effect before.
- Collision checks may run 600 s.

**Fixed**

- Envelope dimensions (`get_mass_properties`, batch `expect`, parameter study, TechDraw `source_bbox_mm`) and the prefilter of the
  collision check used `BoundBox` (follows the display tessellation: 80 disc 79.88).
- A new feature in a coloured body appeared grey.

**Tests**: new gate `tests/stagef_bugfixes.py` on 1.1.4 and 26.3.0 (added to `release_check.py`).

## 2026-12-31 - Skills, configurations and parameters, expressions at creation (not yet published)

**New** (three default tools, now 232)

- `get_skill`: 17 skills retrievable (13 new, 4 existing extended); also through the prompt `freecad_workflow`.
- `manage_configurations`: `list`, `save`, `apply`, `delete`, `export` (STEP/STL per variant), `import_table` (CSV/XLSX);
  suppressed PartDesign features per configuration.
- `manage_parameters`: `list`, `promote`, `set_range`, `check_ranges`.
- `run_parameter_study`: result values `mass_kg` (with `density_kg_m3`) and `interference_volume_mm3` (with `other_object`).
- `{"expression": ...}` for dimensions of pad, pocket, revolution, groove, hole, hole pattern, fillet, chamfer, thickness,
  linear/polar pattern and `partdesign_edit_feature`, also in `execute_batch` (there without hole pattern, thickness, edit).

**Changed**

- `partdesign_edit_feature` rejects a number on an expression-driven dimension with `expression_driven` (without effect before).
- `edit_varset` keeps stored value ranges. `set_properties`, `set_expression` and spreadsheet writing do not.

**Fixed**

- PLY and PCD point clouds could not be imported (`Unknown ending`), also in the previously pushed state `2dcd254`:
  `Points.Points.read` can only read ASC; now `Points.insert`.

**Tests** (FreeCAD 1.1.4, Windows): host tests green; gates `stagef_parameters`, `stagef_expressions`, `stagef_options` on 1.1.4 and 26.3.0; stage 12 PartDesign, Draft, Mesh 7/7 (1.1.4).

## 2026-12-30 - Bend radii per bend, standard parts from the hole, point cloud, Gerber, MJCF (not yet published)

**New** (no new tools, only arguments and formats)

- `sheetmetal_create_shape` `radii_mm`: own inner radius per bend. The shape is then built from base plate and flanges;
  corners between features stay open, upper box flanges are set back 1 mm per end.
- `part_standard`: `seat`/`seat_offset` (size and screw length from the hole), ISO 7380-1, ISO 4026, ISO 4035,
  ISO 7093-1, bearings 63xx/68xx/69xx. `size` is optional with `seat`.
- `exchange_import`/`exchange_export`: point clouds XYZ/PLY/PCD, Gerber outline; MJCF export. `mesh_inspect` `compare_to`.

## 2026-12-30 - README: comparison with other CAD MCP servers

- New collapsed section in README.md and README.de.md, for orientation only. Third-party statements checked against their
  sources before (documentation and source code, no execution).

## 2026-12-30 - Release 2.8.0 published

GitHub v2.8.0 on 4667e68 with wheel, sdist and SHA256SUMS; PyPI 2.8.0 and MCP registry 2.8.0 checked afterwards; test, codeql
and freecad-smoke green.

## 2026-12-30 - Release 2.8.0: final check

- Windows (1.1.4, 26.3.0): 61 steps green; Ruff reported four unused names (fixed, green again).
- Linux/WSL2: 58 green, 3 red: `stagef_cam_sim` looked for `freecadcmd` at the Windows location (test corrected, both versions
  green), `stagea3_token` once a connection error on 26.3.0 (afterwards 3/3 green). No new full run.

## 2026-12-30 - Release 2.8.0 prepared

Version 2.8.0 (text: docs/releases/RELEASE_2.8.0.md). Full run Windows and Linux follows; not yet published.

## 2026-12-30 - Gap plan L12: FEM contact (for 2.8.0)

- **New:** `fem_create_mesh` with `joint="separate"` and boundary condition `contact` (lift-off, sliding, friction); only
  static, only planar faces without a gap. Results are only loaded if the support forces match the load.
- **Fixed:** `reaction_forces`/`reaction_sum_n` contained every load step when there were several (e.g. `yield_curve`)
  and were therefore too large (2.7.0 was affected too).
- **Limits:** lift-off converges slowly and with a fine mesh harder; no strength approval (docs/FEM.md).
- **Tests:** `stagef_fem_contact` against hand calculation (1.1.4, 26.3.0, Windows; on main 1.1.4); host 203 OK.

## 2026-12-30 - Gap plan L7: tool search in German and with foreign terms (for 2.8.0)

- **Changed:** `find_tools` (search mode) understands German queries (also compound words and umlauts) and
  terms from other CAD programs (`vocabulary.py`).
- **Measurement** (right tool among the first five, 40 independently written queries each before the last
  addition): German 28/40 (before 2), English 38/40 (before 32). `scripts/measure_tool_search.py` unchanged
  29/30 and 28/30. Free German phrasings are still not always hit.
- **Default:** unchanged full list (229 tools, about 577 kB; `search` about 167 kB).
- **Tests:** `test_tool_search_wording`; host 203 OK.

## 2026-12-30 - Gap plan L11: CAM material removal simulation (for 2.8.0)

- **New:** `cam_check` with `simulate`, `resolution_mm`, `operations`: material removal as a height field; reports remaining material
  against the model, violations, rapids through material, cuts too deep and shank collisions.
- **Limits:** no undercuts, no holder and no clamping devices, accuracy depends on the resolution;
  thread mills and tapping are not simulated.
- **Tests:** `stagef_cam_sim` and `stage13e_cam_reference` (1.1.4, 26.3.0, Windows). One run ran into a timeout under parallel load,
  the repetition passed (92 s).

## 2026-12-30 - Gap plan L13: USD and Rhino (for 2.8.0)

- **New:** `exchange_export` with `format=usd` (ASCII USD without an extra library; mesh per solid, hierarchy, names,
  colours, mm, Z up). No USD import.
- **New:** `exchange_export`/`exchange_import` with `format=3dm` (Rhino, triangle meshes only; containers as layers). Needs
  the optional library `rhino3dm` (`FREECAD_MCP_PYLIBS`), otherwise a clear error message. No NURBS/BRep.
- **Tests:** `stagef_drawing_exchange` (1.1.4, 26.3.0, Windows; USD checked with `usd-core`); host 202 OK.

## 2026-12-30 - Gap plan L2-L5 and L8 (for 2.8.0)

- **New:** `techdraw_inspect_page(check=true)` reports what is missing for manufacturing and errors on the sheet (missing
  overall dimensions, circles without diameter, lost dimensions, overlaps, title block); partly heuristic, stating what
  was not checked.
- **New:** `sheetmetal_bend_table` with leg length, bend line in the blank and proposal for the bend sequence
  (rule of thumb, no collision check with the press).
- **New:** `part_regenerate` also for standard parts (kind/size/length), weld beads (a_mm) and transition surfaces.
- **New:** `part_surface kind=points`: smooth surface through a point grid (freeform), with `thickness` as a solid.
- **Fixed:** `part_surface blend` often failed at G1 between curved or offset faces (gap up to 0.3 mm);
  solver now with more support points and a second attempt.
- **Tests:** `stagef_options` (1.1.4, 26.3.0) with a tilted body and "regenerate"; `stagef_drawing_check`,
  `stagef_sheetmetal` (1.1.4, 26.3.0, Windows); host 202 OK. Linux follows in the full run.

## 2026-12-30 - Release 2.7.0 published

- GitHub release `v2.7.0` (tag on 3f81e85) with wheel, sdist and `SHA256SUMS.txt`; PyPI `freecad-mcp-server` 2.7.0
  (checksums equal to the release files); MCP registry 2.7.0 as the latest version.

## 2026-12-30 - Release 2.7.0: final check

- State 6ac58e1: release check Windows 56/56 and Linux/WSL2 55 passed, 0 failures, 1 skipped (ruff not installed
  there), each FreeCAD 1.1.4 and 26.3.0; real sheet metal gate on all four combinations; GitHub workflow
  `freecad-smoke` (run 52712499818) green. The earlier Linux message "Connection refused" did not recur.

## 2026-12-30 - Release 2.7.0 prepared

- Version 2.7.0 (`pyproject.toml`, `package.xml`, `server.json`), release text `docs/releases/RELEASE_2.7.0.md` with the
  limitations of the standard parts (not checked against the standard sheets); note also in the README and tool description.

## 2026-12-30 - Standard part dimensions compared

- **Checked:** the table values of `part_standard` against public pages (fasten.it, boltsparts, wermac,
  torqbolt, Westfield, igus, Kinex, MROSupply, Ganter), not against the standard sheets. All values fit; single
  contradicting page entries (M6/M16 nut, M10 washer, bearing 6205) stand each against at least two other
  sources or are obvious typos. Only one source: ISO 4762, pin diameters, keys from 14x9
  (there a withdrawn edition of 1968). DIN 7991 is withdrawn (successor ISO 10642).
- **Changed:** hex socket depth of the countersunk screws from the table (estimated 0.6 x head height before).
- **Tests:** FreeCAD 1.1.4 and 26.3.0 (Windows): native test of all standard part sizes, gate stagef_options, Ruff green.

## 2026-12-30 - Full run: time limit of the sheet metal tools

- **Fixed:** the `sheetmetal_*` calls that create geometry may now take 600 s instead of 30 s (host and addon).
  Cause: on FreeCAD 26.3.0 under Windows the boolean operations of the SheetMetal addon (0.8.31) need around
  30 s per hat/box shape (below 1 s on 1.1.4); the call ended with `transport_error`, state unknown. The run time itself stays.
- **Tests:** full run Windows 56/56 (1.1.4 and 26.3.0, before this fix; sheet metal gate there only without addon).
  Then real sheet metal gate green: 1.1.4 (143 s), 26.3.0 (1077 s).
- **Linux/WSL2 (both versions):** 53 steps green, Ruff skipped (not installed, green under Windows),
  `stagea2_locks` and `stagea3_token` on 26.3.0 once "Connection refused", then each twice green individually (cause
  not clarified). Real sheet metal gate green: 1.1.4 (59 s), 26.3.0 (85 s); the long run time thus only affects Windows.

## 2026-12-30 - Plan block C: standard parts, weld seams, freeform

- **New:** `part_standard` builds socket head, hex and countersunk screws (ISO 4762, ISO 4017, DIN 7991), nuts
  (ISO 4032), washers (ISO 7089), deep groove ball bearings, keys (DIN 6885 A) and dowel pins (ISO 2338) from nominal dimensions
  entered in the addon; no third-party files, no downloads. Limits: no thread, bearings simplified, check dimensions against the standard
  before manufacturing.
- **New:** `part_weld` creates fillet welds as solids at the contact line of two faces with a seam list (a, leg,
  length, volume, steel weight), optionally as a spreadsheet. No edge preparation, no strength proof.
- **New:** `part_surface` `blend` (transition surface G1 or G2 between one edge each of two faces), `untrim` and
  `continuity` for the tangential filling surface. If the continuity does not fit, it is rejected. `blend` is only checked on planar
  neighbouring faces and cannot do closed edges.
- **Tests:** FreeCAD 1.1.4 and 26.3.0 (Windows): host 202 (2 skipped), Ruff clean, API snapshots regenerated,
  7 affected native tests (among them all standard part sizes), MCP gate stagef_options (standard parts, seam, untrim, blend) green.

## 2026-12-30 - Plan block B: couplings, regenerate, tool search

- **New:** `part_regenerate(obj_name, changes?)` rebuilds frames, lettering on faces and trimmed faces from today's
  sources (or with changed values) in the same object. Only for objects that this state created.
- **New:** `assembly_check_collisions(motion=...)` moves parts coupled by `gears`, `belt`, `rack_pinion`, `screw`
  along (`motion.coupled`); screw as a right-hand thread. A single `assembly_set_component_pose` still does not move them.
- **Changed:** `find_tools` ignores filler words, uses word stems, weights rare words higher and knows
  everyday words (e.g. bevel, merge, heavy). Measurement without AI: `scripts/measure_tool_search.py`, 2 x 30 task sentences;
  among the first five from 15 to 29 (development) and from 18 to 28 (control). Limit: sentences and word list come
  from the same author, English only.
- **Tests:** FreeCAD 1.1.4 and 26.3.0 (Windows): host 202 (2 skipped), Ruff clean, 15 affected native tests,
  MCP gates stagef_options (regenerate), stagef_assembly_motion (gear, rack, screw), stagef_batch_check green.

## 2026-12-29 - Plan block A: drawing, FEM, helix, messages

- **New:** `techdraw_create_page(texts, keep_sample_texts)` fills the title block; `tolerance.stacked`;
  `fem_create_mesh(refine=[{references, element_size_mm}])` (local refinement, up to 16); `fem_get_results` gives for
  bonded parts `parts` (largest stress and displacement per part); `allowance_mm` (allowance on the wall) in
  `cam_create_operation`/`cam_edit_operation` for profile and helix.
- **Changed (migration):** deviations stand in one line in full font size behind the dimension (`stacked=true` for the
  earlier small display). New pages empty the sample texts of the template (`keep_sample_texts=true` keeps them).
  A rejected call leaves previously queried face/edge selections valid.
- **Fixed:** centre crosses and centre lines were invisible (colour without opacity) or dashed on 1.1.4; dimensions
  counted as stale after centre crosses; detail views of a section had no hatching; `direction` had no effect on
  the helix (FreeCAD derives it from the cut mode); `stale_selection` after rejected calls; message
  `geometry_not_ready` distinguishes failed and not recomputed objects. Docs: detail anchor Y upwards.
- **Limit:** helix allowance on FreeCAD 1.1 only with hole radius <= tool diameter + allowance (otherwise a core would remain
  standing; the call is rejected).
- **Tests:** FreeCAD 1.1.4 and 26.3.0 (Windows): host 201 (2 skipped), Ruff clean, native 154 (bugs found there
  fixed and the affected tests green again: newly assigned line IDs after rewriting, FEM list
  on 26.3), MCP gates stagef_options, stagef_fem_advanced, stagef_drawing_exchange, stagef_batch_check,
  bom_m4_techdraw_gate, stage13e, stage15c, stage15d green. Linux and stage 12 follow in the full run.
- **Open:** the hatching of the detail view is created on creation and on `techdraw_update_page`, not by itself.

## 2026-12-29 - Full run Windows and Linux, test for dimension position and sheet warning

- **Tests:** `stagef_options` additionally checks: diameter dimension without `x`/`y` lies outside the view, `distance_x` without
  `x`/`y` is rejected, projection group next to the sheet reports a warning.
- **Tests:** release check with both passes (state b9acc4a plus this test), FreeCAD 1.1.4 and 26.3.0: Windows 55 PASS,
  0 FAIL; Linux/WSL2 54 PASS, 1 FAIL (`stagea3_token` 26.3.0: connection refused), the gate then twice PASS individually.
  In it native 154 each and stage 12 66/66. Ruff over `src freecad_addon tests scripts` clean (skipped in the release check).
- **Open:** Ruff reports E731 three times in `demos/07_cycloidal_drive/drawings.py` (folder not checked in CI).
  Mouse gate not run.

## 2026-12-29 - Test for the bolt circle with variables

- **Tests:** new `test_bolt_circle_follows_variables` (native: position, volume, countersink, thicker plate, file reopened, eight
  rejected inputs) and `bolt_circle` in `stagef_options` (over MCP, rejected calls leave nothing). PASS on
  FreeCAD 1.1.4 and 26.3.0. No change to the server needed.

## 2026-12-29 - Fits in drawings, demo 7 cycloidal drive

- Commit 21b24e9.
- **New:** `techdraw_create_dimension` with `tolerance` (ISO 286 fit with deviations, own limits, theoretically exact dimension) and
  `count` ("6x"); table in `iso_fits.py`. `techdraw_create_section` with `symbol`.
- **New:** `assembly_check_collisions` with `interference_only` and `between=[[names],[names]]` (only pairs between two groups).
- **New:** `demos/07_cycloidal_drive`: 19:1 gearbox for NEMA 23, 22 different parts, 71 components, collision and
  assembly path check, bill of materials, STEP, nine drawing sheets, eleven GRBL programs, FEM of the output pins, animation.
- **New:** `partdesign_hole_pattern`: for `bolt_circle`, `count` and `pitch_diameter` may be an `{expression}`; the result is then
  a hole with PolarPattern. Diameter/radius dimensions without `x`/`y` find their position themselves; warning for views next to the sheet.
- **Changed:** `fem_create_mesh` and `cam_check_job` may take 600 s instead of 30 s. Ramp dressup reports `ramp_slope_deg`.
- **Fixed:** `get_status` aborted with an open FEM mesh (the Shape property is a link there); colours of linked parts in images;
  tip of the leader line; doubled +/- and degree sign; decimal character in tolerance frames.
- **Docs:** `angle_deg` of the CAM ramp counts from the tool axis (87 = flat ramp of 3 degrees), was described wrongly.
- **Tests:** host OK (2 skipped). FreeCAD 1.1.4 and 26.3.0 each: 24 native tests, `stagef_options`, `stagef_assembly_motion`,
  `stage15c_fem_mesh`, `stage13e_cam_reference` PASS. Also on both: `stagef_drawing_exchange`, `bom_m4_techdraw_gate`,
  stage 12 A5 and `stage12b_techdraw` PASS (before the last fixes to CAM, FEM and collision).
- **Open:** full native suite, full stage 12, Linux and Ruff not run. G-code never on a machine.

## 2026-12-29 - Demos and MCP registry workflow

- **New:** demo 6 (flange step by step, animation); demo 5 checks the jaw motion at 17 positions and saves
  `motion.gif`; both animations in the READMEs.
- **New:** `.github/workflows/mcp-registry.yml` enters `server.json` into the official MCP registry by GitHub OIDC. Run 52540346008: 2.6.0 is listed there (commit a105f32).
- **Tests:** demo 5 and 6 run on Windows with FreeCAD 1.1.4.

## 2026-12-29 - Release 2.6.0 published

- GitHub release `v2.6.0` (commit 4602656) with wheel, sdist and `SHA256SUMS.txt`; `publish.yml` ran for the first time through the
  release trigger (run 52533282287) and uploaded 2.6.0 to PyPI. Checksums on PyPI as in the release; installation into
  an empty venv checked (`freecad-mcp --help`, `install-addon --dry-run`).

## 2026-12-29 - Release 2.6.0 prepared

- Version 2.6.0 (`pyproject.toml`, `package.xml`, `server.json`), release text `docs/releases/RELEASE_2.6.0.md`.
- **Tests:** release check with both passes on the 2.6.0 state, each FreeCAD 1.1.4 and 26.3.0: Windows 55 PASS,
  Linux/WSL2 55 PASS, no FAIL, no individual re-run (stage 12 66/66 each, native 152 each, `freecad-smoke` 9/9 each); Ruff separately
  without findings. `stagef_sheetmetal` only the path without addon; mouse gate not repeated.

## 2026-12-29 - 2.5.0 on PyPI

- `freecad-mcp-server` 2.5.0 published through `publish.yml` (tag v2.5.0, run 52498713251); installation from PyPI into an
  empty venv checked (`freecad-mcp --help`, `install-addon --dry-run`). README note "not yet published" removed.

## 2026-12-29 - Guide for Gemini, PyPI workflow

- **New:** `.github/workflows/publish.yml` uploads a GitHub release to PyPI through Trusted Publishing. README adjustment step
  checked locally beforehand with the README of 2.5.0.

- **Docs:** `README.md`/`README.de.md`: setup with Antigravity CLI and Gemini CLI according to Google's documentation.
  Not tested with Gemini itself.

## 2026-12-29 - Stages A, B and C from the comparison

No new tools: everything as an option or `kind` of existing tools (default still 226).

- **New:** `undo` with `set_checkpoint`/`to_checkpoint`; `execute_batch` reports `delta_volume_mm3` per step; with
  `FREECAD_MCP_SELECTION=1` the elements selected in FreeCAD stand as `user_selection` in the answers.
- **New:** `part_fillet radius_end` (variable); `partdesign_face_feature` can do `rib`, `snap_hook`, `dome`, `press_pull` and
  screw bosses (`boss` with `screw`); `part_shapestring` embosses/engraves on planar and cylindrical faces (`face_selection`,
  `depth`); `part_surface` `kind=trim` and `filling tangent=true` (OCC, fixed copy, tangent error checked).
- **New:** drawing: chain and ordinate dimensions (`chain_x|y`, `ordinate_x|y`), weld symbols (`weld`), tolerance frames and
  datum letters (`gdt`) on leader lines.
- **New:** `assembly_check_collisions` writes an animation with `motion.gif_path`; `exchange_export` `format=urdf`;
  `part_sweep frame={...}` builds frames with mitres and cut list; `cam_check gouge=true` drives the tools
  against the finished part; `freecad-mcp serve --http` (127.0.0.1 only, token `FREECAD_MCP_HTTP_TOKEN`).
- **Changed:** `techdraw_create_dimension` takes up to 32 selections for the series dimensions; three or more for the
  other `kind` now report `invalid_arguments` instead of a schema error (expectation in `tests/mcp_smoke.py` adapted).
- **Fixed (migration):** `techdraw_create_leader` drew waypoints with Y downwards although the contract says "Y upwards";
  also FreeCAD folded the last segment horizontally (now only for the weld symbol). Whoever compensated the previous
  behaviour must flip the sign of Y.
- **Tests:** new gate `tests/stagef_options.py`; motion gate extended by GIF and URDF, CAM reference by `gouge`,
  `tests/test_http_transport.py`; API snapshots 1.1.4/26.3.0 new. Host 199 OK, Ruff clean.
  Windows 1.1.4: 26 blocks of the full run PASS, stage 12 all 33 sub-tests green (one pass, second run 16 plus
  re-run 17), native 152. 26.3.0: `stagef_options`, motion gate and CAM reference PASS. Linux/WSL not checked.

## 2026-12-29 - Release 2.5.0

- Expansion plan P0-P7 (without 27c, 32, 33); release text `docs/releases/RELEASE_2.5.0.md`.

## 2026-12-29 - Expansion plan P7: maintainability (part)

- **Changed (without behaviour change):** G-code reading into `cam_gcode.py`, IFC reading into `bim_ifc.py`. `bim_ops.py` and
  `cam_ops.py` stay large; further cuts only when these areas are changed anyway.

## 2026-12-29 - Expansion plan P6: getting started and discoverability

- **New:** `freecad-mcp setup claude-desktop|claude-code|cursor|vscode` enters the server (backup `.bak`, `--dry-run`, `--force`).
- **New:** `package.xml`: the addon can be added in the FreeCAD addon manager as an own repository (checked with `-M` on FreeCAD 1.1.4;
  the installation through the addon manager interface itself not).
- **New:** `server.json` and `mcp-name` in the README for the official MCP registry; not yet submitted (needs PyPI).
- **Tests:** host test for `setup`; equal versions of `package.xml` and `server.json` in the consistency test.

## 2026-12-29 - Expansion plan P5: motion, drawing, exchange

- **New:** joint types `gears`, `belt`, `rack_pinion`, `screw` (with `distance`, `distance2`). They are stored as native joints;
  in simple solving of a pose FreeCAD does not move the coupled part along.
- **New:** `assembly_check_collisions(motion={drives, steps})` checks along a motion and puts the parts back.
- **New:** drawing export as DXF; `techdraw_set_layout(center_lines=...)`; `lint_document` reports views next to the sheet,
  pages without dimensions and undimensioned circles.
- **New:** `exchange_export` as `glb` (GUI only); `exchange_import` with `format="fcstd"` (parts from library files),
  `position` and `rotation`.
- **Fixed:** new CAM paths and dressups appeared only after saving and opening (missing view proxy).
- **Not implemented:** sheet metal extensions (item 29, "only if needed").
- **Tests:** new gates `stagef_assembly_motion`, `stagef_drawing_exchange` (1.1.4 Windows); CAM live view by image check.

## 2026-12-29 - Expansion plan P3: search mode

- **New (opt-in):** `FREECAD_MCP_TOOLSETS=search` lists 60 tools (125,063 instead of 401,088 characters): `basic`, all deleting/overwriting
  tools, `find_tools`, `call_tool`. Everything else stays callable through `call_tool` with the same checks. Default unchanged.
- **Not implemented (item 20):** `sketch_constrain_*` (21 tools, 21,849 characters, 5 %) not merged: would be a break (version 3)
  and the hit rate cannot be measured without a model test run.
- **Tests:** host test for the search mode; host tests 196 OK (2 skips).

## 2026-12-29 - Expansion plan P4: design quality

- **New:** `bim_create_roof(gable_walls=...)` closes the gables; `bim_create_opening(sill_board=...)` builds the outer sill board.
- **New:** `set_color(faces=[...])` colours single faces.
- **New:** `capture_view` with `perspective`, `edges=false` and `views` (2-4 views in one image).
- **New:** four skills (`src/freecad_mcp/skills`: modeling, changing, checking, design), also as topics of the prompt `freecad_workflow`.
- **Changed:** garden shed demo with closed gables, windows on all sides, steps, gutters, chimney and garden.
- **Tests:** `tests/stagef_batch_check.py` checks gables, sill board, face colour and image options; demo 4 run (1.1.4 Windows).

## 2026-12-29 - Expansion plan P2: check loop

- **New:** `execute_batch`: `measure` (volume, dimensions, body count) per step, `expect` (deviation rolls everything back,
  error `expectation_failed`), `dry_run` (really compute, then roll back), `capture` (image of the finished model).
- **New:** `lint_document` reports interpenetrating bodies (`solids_overlap`) and parts without contact (`part_disconnected`).
- **Fixed:** host tests that had been red since P1 (tool counts and `execute_python` in two tests; P1 had been pushed with them).
- **Tests:** new gate `tests/stagef_batch_check.py` green (1.1.4 Windows); host tests green.

## 2026-12-29 - Expansion plan P1: smaller tool list without loss of function

- **Changed:** the common contract paragraph stands once in the server instructions instead of on every tool. Descriptions plus
  input schemas: 505,908 to 409,763 characters (-19 %), `basic` 121,080 to 102,783.
- **Changed (migration):** `execute_python` is only in the tool list when `FREECAD_MCP_ALLOW_RAW_PYTHON=1` is also set on the
  MCP server (226 instead of 227 default tools). It is still only unlocked in FreeCAD.
- **Changed:** `screenshot`, `export_step/stl/obj`, `import_step/stl`, `measure`, `list_objects` are marked as deprecated;
  they stay usable.
- **Tests:** host tests; tool counts in gates and guides adapted.

## 2026-12-29 - Expansion plan P0: reliability

- **Changed (migration):** arguments a tool does not have are rejected with `invalid_arguments` (`state: unchanged`) and a hint at
  the right name. Before they were silently dropped and the call reported success.
- **Changed (migration):** `set_placement`: values not named keep their previous state (0 before).
- **Changed:** `fem_solve_status`, `fem_get_results`, `fem_show_results` may take 600 s (host and addon), otherwise still 30 s.
- **Changed:** `fem_set_material` rejects `yield_curve` in transient analyses (CalculiX does not converge).
- **Fixed:** two FEM gates sent an argument that does not exist (`unsaved_policy`).
- The GRBL tool change question was already solved with 2.4.0 (one program per tool).
- **Tests:** host 195 OK (2 skip); `stagef_fem_advanced` green (plasticity with bonded layers: 4.03 mm). Full run at the end of the plan.

## 2026-12-28 - Release 2.4.0

- Version 2.4.0, release text `docs/releases/RELEASE_2.4.0.md`. Tag `v2.4.0` (ca92636), GitHub release; `test`, `codeql`, `freecad-smoke` successful.
- **Docs:** `fem_solve_status` and `docs/FEM.md` say that after `execution_timeout` (a large result is still being loaded) the same
  `job_id` is queried again.
- **Tests:** the FEM gate queries again after a timeout; tolerance of the frequency pair in the native test 0.1 % instead of 0.01 Hz.
  Release check Windows and Linux/WSL2, each 1.1.4/26.3.0: stage 12 66/66, 20 gates, native 152, smoke 9/9, host tests and Ruff
  passed. Under Linux 7 gates and 1 native test were green only in the individual run (timeouts with two parallel
  full runs, one too narrow tolerance).

## 2026-12-28 - Docs: sheet metal and FEM

- New: `docs/SHEETMETAL.md` (setup, tools, dimensions, k-factor with formulas, bend table, formings, checked/unchecked cases).
- `docs/FEM.md`: guide to plasticity (yield curve, conversion from the tensile test, results, limits), transient heat and
  bonded parts; outdated statements "no plasticity" and "not transient" corrected.
- No code change.

## 2026-12-28 - Sheet metal: limits clarified, gates in the release check

- **New:** `sheetmetal_add_forming` gives `stretch_percent` and `mean_thickness_mm` (estimate from the solid) and warns above
  25 % mean stretch; `sheetmetal_unfold` warns if the part contains formings.
- **Checked:** rounded and round tool, open face, rotation angle 90 degrees, offset; a formed part with a bend unfolds to the
  same blank as without forming (100 x 84.084 mm). 1.1.4 and 26.3.0, Windows and Linux/WSL2.
- **Release check:** `stagef_fem_thermal`, `stagef_fem_advanced`, `stagef_sheetmetal` in `scripts/release_check.py` (sheet metal fully only with
  `SHEETMETAL_DIR`, otherwise only the case without addon, noted as such).
- **Still not:** bend sequence and collision with the press (needs the tool data of the press), springback.

## 2026-12-28 - FEM: bonded parts

- **New:** `fem_create_mesh(..., shape_names=[...])` meshes 2..20 touching solids with shared nodes (ideally bonded, without
  adhesive layer and without failure of the joint); `fem_set_material(..., parts=[...])` gives single parts their own material.
- **Note:** set boundary conditions only afterwards on the object `data.shape`; its face list also contains the bonded faces.
- **Tests:** `tests/stagef_fem_advanced.py` 1.1.4 and 26.3.0: two layers = one piece (1.9097 to 1.9096 mm), steel+aluminium in series
  0.0950 mm (hand 0.0952), bimetal 4.09 mm (Timoshenko 3.95); gap and overlap are rejected.

## 2026-12-28 - FEM: transient heat

- **New:** `fem_create_analysis(..., duration_s, time_step_s)` computes thermomech transiently (1..100 fixed steps);
  `fem_get_results` gives the last step plus `history` (time, temperatures, deformation, stress).
- **Tests:** `tests/stagef_fem_advanced.py` 1.1.4 and 26.3.0: cooling steel cube 10 mm, after 60 s 50.4..50.9 deg C
  (analytically 50.15), after 20 s 78.4 (77.8).

## 2026-12-28 - FEM: plasticity

- **New:** `fem_set_material` takes `yield_curve` (yield curve, isotropic hardening, static/thermomech); `fem_get_results` then gives
  `max_equivalent_plastic_strain` and `yielded`. Loading only: no unloading, springback or fatigue.
- **Changed:** every call defines the material completely; without `yield_curve` the plasticity is removed. Of the load steps
  only the result at full load remains.
- **Tests:** `tests/stagef_fem_advanced.py` 1.1.4 and 26.3.0: tension rod below yield 0.095 mm without plastic strain; at 275 MPa
  4.0 mm (uniaxial hand value 4.13, the restraint hinders lateral contraction); overload gives `solver_failed` with a hint.

## 2026-12-28 - Sheet metal stage 3: forming and bend table

- **New:** `sheetmetal_add_forming` (forming from a tool solid, once or at sketch points) and `sheetmetal_bend_table`
  (direction, angle, inner radius, length, allowance, deduction, optional CSV; read from the geometry, changes nothing). `all,sheetmetal` = 240 tools.
- **Note:** unfolding a formed part gives the flat outline; the material stretch is not considered.
- **Tests:** `tests/stagef_sheetmetal.py` on 1.1.4 and 26.3.0, Windows and Linux/WSL2: U allowance 3.77 mm as computed, directions
  L/tub/hat/box (hat 4 up, 4 down), angles 45 and 135 degrees, material table (DIN), teardrop hem, two formings =
  double volume gain of one. Not checked: forming tools with rounds or open faces, rotation angles.

## 2026-12-28 - Sheet metal stage 2: basic shapes, solid to sheet, rip, corner relief, cutout

- **New:** `sheetmetal_create_shape` (flat, L, U, tub, hat, box), `sheetmetal_from_solid`, `sheetmetal_rip`,
  `sheetmetal_corner_relief`, `sheetmetal_cutout` (238 tools with `all,sheetmetal`).
- **Tests:** `tests/stagef_sheetmetal.py` on 1.1.4 and 26.3.0, Windows and Linux/WSL2: outer dimensions of the basic shapes, U blank as
  computed (also with a cutout across the bend), box 80x60x30 unfolded 140.2 x 120.2 mm, rip 60 mm3 as computed.
  Not checked: unfolding a ripped part, corner relief shapes except Circle, basic shapes hat/box unfolded.

## 2026-12-28 - Sheet metal stage 1: miter, relief, hem, fold along a line, material table

- **New:** `sheetmetal_add_hem` (flat, open, teardrop, rolled), `sheetmetal_fold` (along a sketch line); `sheetmetal_add_flange` with
  miter angles, `auto_miter` and relief (shape, width, depth); `sheetmetal_unfold(material_sheet=...)` instead of `k_factor`.
- **Note:** without `networkx` (not shipped with FreeCAD under Windows) SheetMetal takes the next higher table row instead of interpolating;
  the result names `table_rule`. Given miter angles switch off the automatic miter (the addon would discard them otherwise).
- **Tests:** `tests/stagef_sheetmetal.py` on 1.1.4 and 26.3.0, Windows and Linux/WSL2: miter 346.4 mm3 as computed, folding and unfolding
  gives 100 x 60 mm again, hem heights 3.0/4.0 mm, table value as expected. The linear table rule (with `networkx`) is unchecked.

## 2026-12-28 - FEM: large deformations, heat and thermal stress

- **New:** `fem_create_analysis(nonlinear_geometry=true)` (static/thermomech) and `analysis_type="thermomech"` (steady-state heat conduction with
  thermal stress, `initial_temperature_c`, default 20). New boundary conditions `temperature`, `heat_flux`, `convection`; thermal material values
  (also in the presets); `fem_get_results` gives `temperature_c` (min/max), `fem_show_results(field="temperature")`. No new tools.
- **Changed:** `fem_set_material` with presets now also writes thermal conductivity, expansion and heat capacity into the material.
- **Tests:** `tests/stagef_fem_thermal.py` on 1.1.4 and 26.3.0: cantilever sheet 97.3 mm (elastica 97.8; linear 121), free expansion, support force 26.0 kN
  (uniaxial 25.2), heat flux 40 degrees, convection 60 degrees, save/open. Gates 15b/15d (both) and 15c (1.1.4) green. Linux unchecked.

## 2026-12-28 - Sheet metal (opt-in `sheetmetal`)

- **New:** `sheetmetal_create_base`, `sheetmetal_add_flange`, `sheetmetal_unfold` (unfolding, DXF). Need the SheetMetal workbench (LGPL-2.1,
  installed by the user through the addon manager); without it `unsupported_feature` with instructions. Nothing is loaded later.
- **Tests:** `tests/stagef_sheetmetal.py` on 1.1.4 and 26.3.0 with SheetMetal 0.8.31 (commit e0812b2) and without addon: volume and blank
  108.357 x 100 mm as computed by hand, undo/redo, DXF, save/open. No real bending checked.
  Linux/WSL2 with both runtimes, with and without addon: green too, same values.

## 2026-12-28 - G-code export: one file per tool

- **Changed (migration):** `cam_export_gcode` writes one file `name_1_T1.nc`, `name_2_T2.nc`, ... per tool section for several tools and a post without a real tool change
  (GRBL: `M6` only as a comment); `path` itself is then not created. `result.files` lists the files.
- **New:** `split_tools` (true/false/empty). `split_tools=false` gives one file as before and warns that the machine does not stop.
- **Fixed:** the machine would have continued with the old tool without the export warning about it.
- **Tests:** native CAM 13/13, gates 13b/13e/13f and demo 3 on 1.1.4 and 26.3.0. No real machine.

## 2026-12-28 - Images, XZ/YZ sketches, post-processor on 26.3

- **New:** `create_sketch(z_up=true)`: XZ/YZ like FreeCAD's origin planes (local y = global +Z, XZ normal -Y). Default unchanged, no migration.
- **New:** `capture_view(objects=[...])` draws the toolpath for a CAM job or operation (green feed, red rapid), computed from the path data.
- **Fixed:** views of single objects/sections and free view directions were tilted (view direction set without up vector); global +Z is now up.
- **Fixed:** `cam_create_job`/`cam_edit_job` with `post="linuxcnc"`, `fanuc` etc. aborted on 26.3.0 with ValueError (FreeCAD's job field there only knows
  `*_legacy` posts). The server remembers such posts in the job (`BridgePostProcessor`), the export uses them; FreeCAD's own job dialog then shows no post.
- **Changed:** demo 3 makes the toolpath image with `capture_view` instead of an own SVG.
- **Tests:** host 193 OK (2 skip); native selection (sketches, views, CAM) 31/31 on 1.1.4 and 26.3.0; gates 13b, 13e, 13f on both; demos 1, 3, 5 on both.
  No full run, not under Linux (follows once before the next release).
- **Open:** in the FreeCAD window itself newly created paths do not appear on 1.1.4, only partly on 26.3.0, until saving and reopening.
  The GRBL tool change is still only a comment.

## 2026-12-28 - Demos

- **New:** folder `demos/` with five runnable examples (enclosure, FEM comparison, milled part, BIM garden shed, vice), each with guide and
  preview image. Not part of the sdist.
- **Tests:** all five run through on FreeCAD 1.1.4 and 26.3.0 (Windows); Ruff without findings. Linux not run; prompts not tested with a model.

## 2026-12-28 - Release 2.3.0

- Version 2.3.0 (227 default tools): the entries below since 2.2.0. Release text: docs/releases/RELEASE_2.3.0.md.
- **Tests:** full release check under Windows and Linux/WSL2 (1.1.4, 26.3.0): stage 12 66/66, native 150/150, 17 gates, smoke 9/9, host tests and
  Ruff without findings. Fixed: four gates still expected the tool list of 2.2.0 (only tests changed, 5df006a).

## 2026-12-28 - CAM: tapping (FreeCAD 1.1 only, LinuxCNC/Fanuc)

- **New:** tool `tap` (`pitch_mm`) and operation `tapping`; no new tools. Export only with `linuxcnc`/`fanuc`, the G84 feed
  is checked before writing. Rejected on 26.3.0 (FreeCAD posts write a wrong feed there). New addon needed.
- **Limit:** not tried on a machine.
- **Tests:** native CAM tests, FreeCAD 1.1.4 and 26.3.0.

## 2026-12-28 - BIM: IFC import with single elements

- **New:** `bim_import_ifc(separate_elements=true)` creates one object per IFC element under building/storey and lists
  IFC class, storey and volume (windows arrive without solids, volume then null). Parametric walls/windows are still not created. New addon needed.
- **Tests:** native BIM test, FreeCAD 1.1.4 and 26.3.0.

## 2026-12-28 - Mesh simplify/smooth; Draft polygon, ellipse, path array

- **New:** `mesh_modify` (decimate, smooth), 227 default tools. `draft_create_element` knows `polygon` and `ellipse`,
  `draft_create_array` knows `path_array`. New addon needed.
- **Tests:** native test, FreeCAD 1.1.4 and 26.3.0.

## 2026-12-28 - FEM: natural frequencies and linear buckling

- **New:** `fem_create_analysis(analysis_type=static|frequency|buckling, mode_count)`; no new tools. New addon needed.
- **Limit:** for frequency/buckling only numbers, no result images (FreeCAD import error with equal frequencies worked around).
- **Tests:** native test against analytic values, FreeCAD 1.1.4 and 26.3.0.

## 2026-12-28 - Intent tools: hole pattern and cut-out/boss on a face

- **New:** `partdesign_hole_pattern` and `partdesign_face_feature`. 226 default tools (224 before). New addon needed.
- **Tests:** native test (hole positions and volume, axes on three faces, sketch follows the face, faulty input), FreeCAD 1.1.4 and 26.3.0.

## 2026-12-28 - Operation without a window (`freecad-mcp headless`)

- **New:** `freecad-mcp headless` runs the bridge in `freecadcmd`. What needs a window gives `gui_required`; list and limits in the README "Running without a window".
  New addon and host needed.
- **Tests:** new gate `tests/headless_gate.py` (in `release_check.py`), Windows with 1.1.4 and 26.3.0; the same flow under Linux/WSL2.

## 2026-12-28 - PartDesign: helix, primitives, modelled threads

- **New:** `partdesign_helix`, `partdesign_primitive`, `partdesign_external_thread`; `partdesign_hole(modeled_thread=...)`. 224 default tools (221 before).
  `helix` and `primitive` also in `execute_batch`; `partdesign_edit_feature` changes their dimensions. New addon needed.
- **Tests:** native test (volume against calculation, right/left-hand thread, shoulder, faulty input).

## 2026-12-28 - Release 2.2.0 (tag `v2.2.0`)

- **Content:** the following entries since 2.1.0: joints, `capture_view`, intent tools, drawing options, part library, fixes.
- **Tests (release):** Windows and Linux/WSL2, each FreeCAD 1.1.4 and 26.3.0: stage 12 66/66 and 16 gates (state e4571f7); after the drawing/colour changes
  again host, native 145, smoke (both platforms) and stage 12 one pass 33/33 (Windows). One outdated test (colour on `App::Link`) was adapted.

## 2026-12-28 - Drawings: hidden edges and centre crosses; colour on assembly parts; README shortened

- **New:** `techdraw_set_layout(hidden_lines=..., center_marks=...)`.
- **Fixed:** `set_color`/`set_transparency` did not work on `App::Link` (assembly components); integer colour values were read as 0..255.
- **Docs:** READMEs shortened (version history and stage list removed), example order added.
- **Checked:** targeted native tests on FreeCAD 1.1.4 and 26.3.0 (Windows), consistency and API tests.

## 2026-12-27 - Guide for an own part library

- **Docs:** `docs/PART_LIBRARY.md`: build in existing parts (`.FCStd`, STEP), create screw, nut and washer parametrically with existing tools
  and store them. No new tool, no third-party files (step 5 of the analysis).
- **Checked:** flow over MCP on FreeCAD 1.1.4; volume equal to the calculation, STEP round trip, installation into an assembly.

## 2026-12-27 - Intent tools: enclosure with lid, screw joint

- **New:** `partdesign_enclosure` (bottom and lid with a plug rim, optionally four screw bosses M3-M12, dimensions on a VarSet) and
  `partdesign_screw_connection` (clearance holes with counterbore in the upper, core holes in the lower part). No screw solids.
  221 default tools (219 before). New addon needed (`assist_ops.py`).
- **Tests:** native test (dimensions after a variable change, no overlap, volume of the holes), tasks `lidded` and `screwjoint`.

## 2026-12-27 - Assembly joints: distance, parallel, angle

- **New:** `assembly_create_joint` knows `distance`, `parallel` and `angle`; `distance`/`angle` can also be changed in `assembly_set_joint`.
  Between planar faces the outer normals count (gap in mm, angle between the normals). New addon needed.
- **Fixed (caught in native behaviour):** the FreeCAD solver does not align "parallel" at exactly 90 degrees start position and
  still reports success; the sign of the distance depends on the face axis. The server aligns before solving and re-measures planar faces.
- **Tests:** new native test (swapped order, 90 degree position, change, faulty input); task `joints` in the task collection (now 15).

## 2026-12-27 - Test instances invisible, task collection

- **Changed:** the server gives every AI a short hint (`execute_python` is blocked; several steps through `execute_batch`,
  profiles through `sketch_add_profile`). Counter-check on three tasks: 5 instead of 9-25 calls, no failed attempts.
- **Fixed:** `partdesign_pocket` in `execute_batch` demanded `length` also for `through_all`/`up_to_first`/`up_to_face`.
- **Tests:** FreeCAD test instances run under Windows on an own, not displayed desktop (no window, no message, no focus change;
  `FREECAD_TEST_VISIBLE=1` shows them again). Notification area off in all test profiles. Native suite 141 each on 1.1.4 and 26.3.0. All 16 gates passed invisibly on 1.1.4.
- **New:** `scripts/task_eval.py` with 14 tasks (`scripts/task_defs.py`, `docs/TASKS.md`); reference solutions pass the checks on both
  versions. First AI run: 14/14, findings in `docs/TASKS.md`.

## 2026-12-27 - capture_view: section, free view angle, drawing sheet

- **New:** `capture_view` with `direction` (free view direction), `section` (cut at an axis plane, cut faces orange), `objects` (only these
  objects) and `page_name` (image of a TechDraw page with frame and title block). No new tools, existing calls unchanged.
- **Tests:** native test on FreeCAD 1.1.4 and 26.3.0, schema test, call over the real MCP transport on 1.1.4.

## 2026-12-27 - Read error with FEM meshes, release script, splitting of server.py

- **Docs:** recommendation for `FREECAD_MCP_TOOLSETS=basic` in README, README.de and user guide; default unchanged. `.gitattributes`: LF for `*.sh`.
- **Fixed:** `list_subelements`, `get_mass_properties`, `measure_object`, `capture_view` and the exports of all visible objects aborted with
  `'PrimitivePy' object has no attribute 'isNull'` when a FEM Gmsh mesh was in the document (also in 2.1.0). Common check `contracts.has_shape`.
- **New:** `scripts/release_check.py` and `scripts/release_check_wsl.sh` (release check from the repository). New native test calls the reading
  operations on all object types; it found the bugs above.
- **Changed (internal):** tools are in `src/freecad_mcp/tools/*.py`, common things in `app.py`; `server.py` 4518 -> 1267 lines. All 277 tool schemas,
  prompts and resources are unchanged. `memory.md` up to 2026-12-25 moved to `docs/archive/`; outdated statements in README and COVERAGE corrected.

## 2026-12-27 - Release 2.1.0 (tag `v2.1.0`): FEM result view, BIM specialist components, bug in list_objects

- **Tests (release):** Windows and Linux/WSL2, 1.1.4 and 26.3.0: stage 12 66/66, native suite 139/139, 16 gates green; smoke 9/9 (Windows).

- **Tests:** Windows, 1.1.4 and 26.3.0: native suite 139/139, stage 12 parallel 33/33 (1 pass), 16 gates green (stage15b after correcting the expected tool count in the gate), smoke 9/9, host tests 193, Ruff. Linux not run.
- **New:** `bim_create_specialist` (toolset `bim`, 25 tools; `all,bim` = 244, all sets 277): fence, timber truss, pipe and connectors, reinforcement, structural frame, cutting and panel layout.
  `stage14a` green on 1.1.4 and 26.3.0 (Windows).
- **New:** `fem_show_results` (toolset `fem`, 13 tools; `all,fem` = 232, all sets 276): image of the deformed mesh, coloured by stress or displacement, with legend values.
- **Fixed:** `list_objects` and `list_objects_page` aborted with `'PrimitivePy' object has no attribute 'isNull'` as soon as the document contained a FEM mesh (also in 2.0.0):
  the property `Shape` of the Gmsh mesh object is a link, not geometry.
- **Tests:** host tests and Ruff clean; `stage15b`, `stage15c`, `stage15d` (extended by image and `list_objects_page` check) green on 1.1.4 and 26.3.0 (Windows). Linux and full run for this change open.

## 2026-12-27 - Test setup: no FreeCAD instance stays behind under Linux (tests only)

- **Fixed:** `stagea1/a2/a3`, the parallel stage 12 runner and `scripts/ci_freecad_smoke.py` only ended `AppRun` under Linux with the 1.1.4 AppImage
  (without `exec`); FreeCAD kept running and occupied the test port. New `tests/freecad_process.py`: own process group under POSIX that is ended as a whole.
  Windows unchanged. No product code changed.
- **Tests:** host tests and Ruff clean; `tests/test_freecad_process.py` (Linux only) 2/2 in WSL2. Linux and Windows, each 1.1.4 and 26.3.0: A1-A3, smoke 9/9 and
  stage 12 (sample `contracts`, `part`) green; under Linux A1-A3 one after the other on the same ports, afterwards no left-over instance. Full stage 12 run not repeated.

## 2026-12-27 - Release 2.0.0 (V2e, commit `0200d4f`, tag `v2.0.0`)

- **Changed:** version 2.0.0; migration guide in README EN/DE and `docs/releases/RELEASE_2.0.0.md`; `docs/CONTRACTS.md` and `docs/USER_GUIDE.md` moved to 2.0.
- **Fixed (docs):** the README examples called tools without a document; the example has been played through on 1.1.4 and 26.3.0.
- **Tests (2026-12-26/27):** Windows and Linux/WSL2, each 1.1.4 and 26.3.0: stage 12 (both passes) 66/66, native suite 139/139, 16 opt-in/agent gates;
  Windows additionally `freecad-smoke` 9/9; host tests and Ruff clean. Not run: `stagec7d_mouse`, native Linux, Flatpak, macOS.
  A2/A3 first failed under Linux 1.1.4 because of left-over test instances (AppRun without `exec`) and pass with own ports.
- **Correction to V2d:** the native suite 139/139 named there ran under Windows against the installed 0.12.0 addon, not against the branch. It was repeated for 2.0.0 with the right addon.

## 2026-12-26 - Required document, bridge API 1.0.0 (V2d, branch `v2`, not yet approved)

- **Changed (migration):** 121 tools require `doc_name`; `save_document` and `close_document` take `doc_name` instead of `name`. The active document is never used as a substitute any more.
- **Changed (migration):** the addon with bridge API 1.0.0 rejects calls without a document with `document_required`, also over RPC. Update addon and host together.
- **Changed:** `get_capabilities.deprecations` and the transition warning are gone.
- **Tests:** Ruff clean, host tests green; on 1.1.4 and 26.3.0 (Windows) native suite 139/139, stage 12 (one pass) 33/33, 16 further gates, `freecad-smoke` locally 9/9 and both mixed pairs with 0.12.0.
  Two gates had to mark their intentional calls without a document as such. Not run: `stagec7d_mouse`, Linux, second pass.

## 2026-12-26 - Uniform result format (V2c, branch `v2`, not yet approved)

- **Changed (migration, only together with V2d as 2.0.0):** every tool answers with the same envelope `contract_version` 2.0, `status`, `data`, `references`, `warnings`, `error`,
  the same in `structuredContent` and in the first text block, images afterwards. Every error sets `isError=true`, also for the tools that were structured before.
  `deprecation_warning` is gone; the hint stands in `warnings`. Field lists per tool: docs/archive/V2_CONTRACT.md.
- **Changed:** published `outputSchema` compact; default tool list 597,718 instead of 708,925 characters.
- **Tests:** Ruff clean, host tests green; on 1.1.4 and 26.3.0 (Windows) stage 12 (one pass) and 16 further gates.
  Comparison 1.x against 2.0 over 124 tools: same bridge calls and data, planned differences only `list_objects` and `screenshot`.
  Not run: native suite (addon unchanged), `stagec7d_mouse`, Linux, `freecad-smoke`, second pass.

## 2026-12-26 - Test gates prepared for version 2.0 (V2b, tests only, no version change)

- **Tests, changed:** all gates read results through the new `tests/gate_client.py`, which understands the 1.x and 2.0 formats. A call without a document makes a gate fail.
  Host tests and native suite name the document too. No check removed; server and addon unchanged.
- **Tests, fixed:** `delete_object` with dependent objects counted as a schema error in two Draft gates; now the tool error is checked.
- **Tests:** Ruff clean, host 182/182; on 1.1.4 and 26.3.0 (Windows) stage 12 (one pass) 33/33, native suite 139/139, eleven opt-in gates, `stagea1`-`a3`, `stagec7d_approval` and
  `stage12c_operations` green. Extra run in the simulated 2.0 format (1.1.4): stage 12 33/33, 14 of 15 further gates (`stagea2_locks` needs the real 2.0 error codes).
  Not run: `stagec7d_mouse` (needs operation), Linux, `freecad-smoke`, second pass.

## 2026-12-26 - Warning on a missing document, announcement of version 2.0 (V2a, after 1.10.1, no version change)

- **New (additive):** if a call leaves out the document, the result contains `deprecation_warning` (120 tools; `list_objects` and `screenshot` as a second text block).
  The call still succeeds; from 2.0 the document is required. With a document the answer is unchanged. Contract: docs/CONTRACTS.md.
- **New:** `get_capabilities.deprecations` announces the required document and the uniform result format; the parameter descriptions no longer advise leaving it out.
- **Tests:** Ruff clean, host 174/174, stage 12 (one pass) 33/33 and MCP probe of the warning on 1.1.4 and 26.3.0, Windows. Native suite not run again
  (addon unchanged), opt-in gates, Linux and `freecad-smoke` not run.

## 2026-12-26 - Contract version 2.0 (no code change, no version change)

- **Docs:** [docs/archive/V2_CONTRACT.md](docs/archive/V2_CONTRACT.md) plans a uniform result format and a required `doc_name`: recounted list of breaks (127 and 119 of 275 tools),
  migration and partial stages V2a-V2e. Decisions V1-V10 confirmed as recommended, nothing implemented.

## 2026-12-25 - Release 1.10.1 (tag v1.10.1)

Bug fix compared with 1.10.0: 219 default tools, bridge API 0.12.0. Content: the following entry. Text: docs/releases/RELEASE_1.10.1.md.

- **Tests:** stage 12 (two passes) 66/66 and native suite 139/139 each on 1.1.4 and 26.3.0 under Windows and Linux/WSL2; host tests 169/169, Ruff clean; opt-in gates (BOM, CAM, BIM 14a, FEM 15a-15d) and smoke 9/9 on both versions (Windows). Opt-in gates under Linux not run.

## 2026-12-25 - Sketch dimension no longer reports a false success (after 1.10.0, no version change)

- **Fixed, behaviour changed:** `sketch_set_constraint_value` reported success even if a later feature became invalid because of it (cause: after
  recomputing the object state was not checked). Now `recompute_failed` with the affected objects, the old value stays. Contract: docs/CONTRACTS.md.
- **Tests:** Ruff clean, host 169/169, new native test (red on 1.1.4 before the fix), native suite 139/139 and stage 12 (one pass) 33/33 on 1.1.4 and 26.3.0, Windows. Opt-in gates, Linux and `freecad-smoke` not run.

## 2026-12-25 - Release 1.10.0 (tag v1.10.0)

Additive compared with 1.9.0: 219 default tools, bridge API 0.12.0, no changed calls. Content: the three following entries. Text: docs/releases/RELEASE_1.10.0.md.

- **Tests:** stage 12 (two passes) 66/66 and native suite 138/138 each on 1.1.4 and 26.3.0 under Windows and Linux/WSL2; host tests 169/169, Ruff clean; opt-in gates (BOM, CAM, BIM 14a, FEM 15a-15d) and smoke 9/9 on both versions (Windows). Opt-in gates under Linux not run.

## 2026-12-25 - Toolset `basic` with a hint for the AI (after 1.9.0, no version change)

- **New:** `FREECAD_MCP_TOOLSETS=basic` loads 44 tools for ordinary parts, without `core`; further sets are added (`basic,sketch`). Default unchanged (219 tools).
- **New:** if part of the default tools is missing, the MCP instructions, `get_capabilities.host_toolsets` (`notice`, `not_loaded`) and `freecad://guide/toolsets` name the
  missing sets, the setting and the needed restart. Contract: docs/CONTRACTS.md.
- **Tests:** Ruff clean, host 169/169, stage 12 (one pass) 33/33 on 1.1.4 and 26.3.0, Windows; over the real MCP transport with `basic` a plate modelled on both
  and exported as STEP. Native suite not run again (addon unchanged), opt-in gates and Linux not run.

## 2026-12-25 - Volume change and outer dimensions in PartDesign results (after 1.9.0, no version change)

- **New (additive):** all PartDesign feature results give `volume_change` (mm^3, against the base feature; 0 = the feature changed nothing) and `bounding_box`
  (`min`/`max` in mm, exact BRep bounds in body coordinates). Contract: docs/CONTRACTS.md.
- **Tests:** host 168/168, Ruff clean, native suite 138/138 and stage 12 (one pass) 33/33, each FreeCAD 1.1.4 and 26.3.0, Windows. New native test
  `test_partdesign_results_report_volume_change_and_bounding_box`, check in the MCP gate `edge_filter`. Opt-in gates and Linux not run.

## 2026-12-25 - Source package in the GitHub release 1.8.0 replaced

- **Fixed:** `freecad_mcp_server-1.8.0.tar.gz` and `SHA256SUMS.txt` in release v1.8.0 exchanged (2,740,483 -> 1,606,804 bytes). Built anew from tag v1.8.0: exactly the
  files of the tag plus `PKG-INFO`, without the 70 `.claude` entries. Only further difference to the old package: `memory.md` now has the state of the tag.
  Wheel unchanged. New SHA-256 of the sdist: `d4c20dabd161bb1b3ecdf6cac43fb088c49b885b210320b977242b90ead439c1`.
- **Tests:** files downloaded again after uploading, checksums match.

## 2026-12-25 - Source package without local agent folders (after 1.9.0, no version change)

- **Fixed:** the sdist took `.claude/worktrees` from the working tree (70 entries in the source package of 1.8.0; search for common token, key and password patterns without
  hits). Cause: `.claude` is not in `.gitignore`, hatchling excludes only ignored files. Now `exclude = ["/.claude"]` in `pyproject.toml`. Wheel not affected;
  1.9.0 was built from the clean Git state.
- **Tests:** build from the working tree with an existing worktree: the sdist contains exactly the files from `git ls-files` plus `PKG-INFO`; new host test
  `test_source_package_excludes_local_agent_files`, host 168/168, Ruff clean. FreeCAD runs not needed (no change to server or addon).

## 2026-12-25 - Release 1.9.0 (tag v1.9.0, commit 0ffa670)

- **Scope:** all entries of 2026-12-24 (sketch profiles, batch call Q1/Q2, redirect to the tip, edge filter K1/K2). Two migrations: `expression_driven` in
  `sketch_set_constraint_value`, `dependency_conflict` in `sketch_set_attachment`. Notes: [docs/releases/RELEASE_1.9.0.md](docs/releases/RELEASE_1.9.0.md).
- **Tool counts:** default 219 (218 before), all six sets 275; bridge API 0.12.0 unchanged.
- **Tests:** stage 12 `--workers 3 --passes 2` 66/66 and native suite 137/137 on 1.1.4 and 26.3.0, each Windows and Linux/WSL2 (Linux 1642 s / 2310 s);
  plus `stage13e` and `stage13f` (grbl, linuxcnc) on both versions (Windows); local `ci_freecad_smoke` 9/9 on both.
- **Not run:** opt-in gates under Linux, `freecad-smoke` on GitHub.

## 2026-12-24 - Edge filter for Part and in the batch call (K2, after 1.8.0, no version change, commit b2a601e)

- **New:** `part_fillet` and `part_chamfer` take `edge_filter` instead of `edges`; result additionally `selected_edges`.
- **New:** `execute_batch`/`start_batch_job` take `partdesign_fillet` and `partdesign_chamfer` with `edge_filter` (together 29 operations without BIM). `base_name` may be `{"$ref": id}` of a
  feature, pattern, fillet or chamfer. A filleted plate with a hole is thus one call and one undo step; a wrong edge count rolls the batch back.
- **Changed:** `edges` is no longer required in the schema of `part_fillet`/`part_chamfer` (exactly one of the two). Existing calls stay valid.
- **Tests (Windows, FreeCAD 1.1.4 and 26.3.0):** host 167/167, Ruff clean; native 137/137 (new `test_edge_filter_on_part_objects_and_in_batches`); stage 12 `--workers 3 --passes 2`
  66/66 on both (2290 s / 2812 s); nine opt-in gates per version; local `ci_freecad_smoke` 9/9 on both.
- **Not run:** Linux, `freecad-smoke` on GitHub, `stage13e/13f`.

## 2026-12-24 - Edge filter for fillet and chamfer (K1), edge loss on FreeCAD 1.1.4 fixed (after 1.8.0, no version change, commit 25bc693)

- **New:** `partdesign_fillet` and `partdesign_chamfer` take `edge_filter` (`{"filters": {...}, "expected_count": n}`) instead of `edges`: describe edges in the same call.
  With a wrong count nothing changes, `selection_count_mismatch` lists the hits. Result additionally `selected_edges`. Contract: [docs/EDGE_FILTER.md](docs/EDGE_FILTER.md).
- **New:** edge features `convexity` (`convex`/`concave`) and `on_face` in `list_subelements` and `select_subelement`. `edge_filter` never hits seam edges and tangential transitions.
- **Changed:** `edges` is no longer required in the schema of both tools (exactly one of the two, otherwise an error). Existing calls stay valid.
- **Fixed (FreeCAD 1.1.4 only):** after a fillet or chamfer on vertical pad edges the first change of pad or sketch failed (`Invalid edge link`). Cause: FreeCAD
  renames these edges internally on the first two recomputes. Both tools now recompute the base beforehand until the names are stable.
  Roundings already present or created in the interface are not covered.
- **Docs:** README example with outdated `edges=["Edge1", ...]` replaced.
- **Tests (Windows, FreeCAD 1.1.4 and 26.3.0):** host 166/166, Ruff clean; native 136/136 (new `test_edge_filter_and_first_change_after_dressup`); new gate `edge_filter`,
  stage 12 `--workers 3 --passes 1` 33/33 on both (1377 s / 1718 s); nine opt-in gates green per version. A first stage 12 run was not usable: the
  Windows storage cleanup ran meanwhile, test folders in `%TEMP%` disappeared; repetition with test storage on D:.
- **Not run:** Linux, `freecad-smoke`, second stage 12 pass, `stage13e/13f`.

## 2026-12-24 - Faces of the own body are redirected to the tip (after 1.8.0, no version change, commit ef92607)

- **Fixed:** `sketch_set_attachment`, `partdesign_datum` and `up_to_face` in pad/pocket accepted a face of the own body. Cause: the body depends on the new element;
  FreeCAD computes this cycle correctly only by chance (measurement datum plane: 1 of 6 on 1.1.4, 3 of 6 on 26.3.0). Now the same sub-element of the tip
  is used, the result names `redirected_support`. Contract: `docs/CONTRACTS.md`.
- **Changed (migration):** `sketch_set_attachment` rejects a face whose feature was made from this sketch (`dependency_conflict`).
- **Docs:** draft contract edge filter [docs/EDGE_FILTER.md](docs/EDGE_FILTER.md), not implemented, E1-E6 open.
- **Tests (Windows, FreeCAD 1.1.4 and 26.3.0):** host 166/166, Ruff clean; native 135/135 (new `test_own_body_faces_are_taken_from_the_tip`; on 26.3.0 `test_stage15d_fem_solve_native`
  only on the repetition without a parallel run, shared temp folder); stage 12 `--workers 3 --passes 1` 32/32 on both; nine opt-in gates green per version.
- **Not run:** Linux, `freecad-smoke`, second stage 12 pass, `stage13e/13f`.

## 2026-12-24 - Variables, datum elements, patterns and lofts in the batch call (Q2, after 1.8.0, no version change, commit 88f76e4)

- **New:** `execute_batch`/`start_batch_job` take `create_varset`, `partdesign_datum`, `partdesign_linear_pattern`, `_polar_pattern`, `_mirrored`, `_multi_transform`,
  `_loft` and `_subtractive_loft` (together 27 operations). `{"$ref": id}` also applies to `feature_name`, `axis_name`, `direction_name`, `plane_name` and per entry in
  `feature_names`, `sketch_names` and `transformations`; type of the target step and type of the datum element are checked beforehand.
  Contract: [docs/BATCH_MODELING.md](docs/BATCH_MODELING.md).
- **Tool counts:** unchanged (default 219, all six sets 275); gate `batch_modeling` extended (still 32 stage 12 gates).
- **Tests (Windows, FreeCAD 1.1.4 and 26.3.0):** host 166/166, Ruff clean; native suite 134/134 on both (five parts per version); stage 12 `--workers 3 --passes 1`
  32/32 on both; nine opt-in gates green per version.
- **Not run:** Linux, `freecad-smoke`, second stage 12 pass, `stage13e/13f`.

## 2026-12-24 - Sketch and PartDesign in the batch call (Q1), bindings after undo/redo (after 1.8.0, no version change, commit 6ff48a3)

- **New:** `execute_batch`/`start_batch_job` take `partdesign_body`, `create_sketch`, `partdesign_pad`, `_pocket`, `_revolution`, `_groove` and `_hole` (together 19
  operations): a whole part in one call and one undo step. `body_name` and `sketch_name` take `{"$ref": id}`, the type of the target step is
  checked beforehand; face and edge selections are rejected. Contract: [docs/BATCH_MODELING.md](docs/BATCH_MODELING.md) (D1-D5 confirmed).
- **Fixed:** objects that came back through `redo`, `undo` of a deletion or the rollback of a bridge transaction no longer followed their variables.
  Cause: FreeCAD restores the expression, but not its notification chain. Expressions are now set again; `undo`/`redo` name the objects additively in
  `rebound_expressions`. **Limit:** the buttons in FreeCAD do not go through the server and still lose the binding.
- **Tool counts:** unchanged (default 219, all six sets 275). New stage 12 gate `batch_modeling` (32nd gate). Bridge API unchanged.
- **Tests (Windows, FreeCAD 1.1.4 and 26.3.0):** host 165/165, Ruff clean; native suite 133/133 on both (on 1.1.4 in four parallel parts); stage 12
  `--workers 4 --passes 1` 32/32 on both; nine opt-in gates green per version.
  Test bug fixed: `test_sketch_profiles_drive_solids` attached a sketch to a face of its own body (dependency cycle, computes correctly only by chance, sporadically red
  on 1.1.4); now the face of the pad, afterwards 53 repetitions without error.
- **Not run:** Linux, `freecad-smoke`, second stage 12 pass, `stage13e/13f`.

## 2026-12-24 - Sketch profiles P1-P3: `sketch_add_profile`, batch call, protection of bound dimensions (after 1.8.0, no version change, commit 15d592b)

- **New:** `sketch_add_profile` (toolset `sketch`): one call creates a fully constrained profile in an existing sketch (rectangle also with corner radius,
  slot, circle, hole grid, bolt circle, regular polygon). Dimensions are called `<name>_<dimension>` and are numbers or bound to variables, spreadsheet cells and
  object properties. Contract: [docs/SKETCH_PROFILES.md](docs/SKETCH_PROFILES.md).
  `execute_batch`/`start_batch_job` take `sketch_add_profile` as the twelfth operation. `sketch_info` names `name` per constraint.
- **Changed (migration):** `sketch_set_constraint_value` rejects dimensions with an expression with `expression_driven`; before, the value was accepted and replaced
  again at the next recompute. Remedy: change the variable or release the binding with `set_expression` (`null`).
- **Tool counts:** default 219 (218 before), all six sets 275. New stage 12 gate `sketch_profiles` (31st gate). Bridge API 0.12.0 unchanged.
- **Tests (Windows, FreeCAD 1.1.4 and 26.3.0):** host 164/164, Ruff clean; native suite 131/131 on both (six new `test_sketch_profiles_*`); stage 12
  `--workers 3 --passes 1` 31/31 on 1.1.4 (1391 s) and 26.3.0 (1681 s); opt-in gates `bom_m1_m2`, `bom_m4_techdraw`, `stage13a/13b`, `stage14a`, `stage15a-15d` green per version
  (`stage15d` on 1.1.4 only on the repetition: the test compares a shared temp folder into which the simultaneous 26.3 run wrote).
- **Not run:** Linux, `freecad-smoke`, second stage 12 pass, `stage13e/13f`.

## 2026-12-22 - Release 1.8.0: Part wedge/helix/ShapeString, document comparison, annotations, VarSet, report view, 3MF/IGES (commits e79fcd1, 528626a; tag v1.8.0 follows)

**Re-check of counting gates and transaction finding:** counting gates (`bom_m1_m2`, `bom_m4_techdraw`, `stage13a/13b/13e`, `stage13f` grbl+linuxcnc, `stage14a`, `stage15a-15d`) on Windows 1.1.4 and 26.3.0: 24/24 exit 0 (only the exit code evaluated). Finding 'open transaction' clarified: no product bug. `run_parameter_study` leaves no application transaction behind (new check `FreeCAD.getActiveTransaction()` after the run passes); the cause was the test itself: its 'foreign' transaction was only ended with `doc.abortTransaction()`, the application transaction stayed open. Fixed in `tests/freecad_integration.py` (closes it with `closeActiveTransaction`, then checks empty); native suite 125/125 on 1.1.4 (160 s) and 26.3.0 (201 s), not committed.

**Evidence (added later):** re-check on state e79fcd1 (stage 12, `--workers 3 --passes 2`, 60 tasks, 30 gates): Windows 26.3.0 60/60 (2311 s), Linux/WSL2 1.1.4 60/60 (1366 s), Linux/WSL2 26.3.0 60/60 (1703 s); native suite under Linux 125/125 on 26.3.0 and 1.1.4. Together with Windows 1.1.4 60/60 and native suite 125/125 (Windows, both versions) stage 12 is proven on all four combinations. Not run: `freecad-smoke`, counting gates `bom_*`/`stage13*`/`stage14a`/`stage15*` (only tool counts adapted).

- **New:** `part_wedge` (Part::Wedge, ten required values in mm with limits), `part_helix` (Part::Helix: pitch, height, radius, cone angle -80..80 degrees, left-handed, <= 1000 turns; gives length, turns, bounding box),
  `part_shapestring` (Draft ShapeString; font only the osifont shipped with FreeCAD or an explicitly named absolute `.ttf`/`.otf`/`.ttc` path with signature check, no search; `name` becomes the label, the reference is the
  returned `name`), `compare_document_state` (toolset `core`, reading: a saved `.FCStd` against the open document; volume, area, optionally mass, bounding box, centre of mass, solid/face/edge count, object list per object with
  tolerances; file only read as an archive, no document opened, nothing recomputed or written). Decision: own tool instead of extending `lint_document` (other input and output). Contract: `docs/CONTRACTS.md`.
- **Changed:** `part_extrude` additionally accepts a compound of faces only (ShapeString lettering); all other inputs rejected as before.
- **Tool counts:** default 218 (214 before), `core` 80, `all,bim,fem,procurement,cam` 270, with all six sets 274; README EN/DE, host tests and gate scripts updated. New stage 12 gate `part_additions` (30th gate).
- **Tests:** host 162/162 (+`test_part_additions_schemas_and_forwarding`), Ruff clean; natively new `test_part_wedge_helix_shapestring` and `test_compare_document_state`, suite 125/125 on FreeCAD 1.1.4 and 26.3.0 (Windows);
  gate `mcp_smoke.py --part-additions-only` 2 passes green on 1.1.4 and 26.3.0, `--contracts-only` green on 1.1.4; API snapshots 1.1.4/26.3.0 new (`Part::Wedge`, `Part::Helix`; only additions).
  Oracles: wedge `V = h/6 (A1 + 4 Am + A2)` (frustum, ridge, apex), helix length `turns * sqrt((2 pi r)^2 + p^2)`, ShapeString area scales with height^2, extruded lettering `A * h`; undo/redo, save/reopen.
- **Stage 12:** `run_stage12_parallel.py --workers 3 --passes 2` Windows 1.1.4 **60/60 in 1589.9 s** (30 gates x 2). A first run ended 40/60 because a worker exited with `WinError 10055` (socket buffer memory); repetition green. Not run: stage 12 on 26.3.0 and Linux, `freecad-smoke`, the counting gates `bom_*`, `stage13*`, `stage14a`, `stage15*` (only numbers adapted).
- **Finding (not fixed):** `test_parameter_study_native` leaves an open application transaction (`FreeCAD.getActiveTransaction()`), after which the first changing operation on a new document fails with `transaction_conflict`; the new native tests
  close it at the beginning. Cause in the code path of `run_parameter_study` unclear.
- **Limits:** ShapeString single-line only; the font is not checked for missing glyphs (only a result with no face at all is rejected with `operation_failed`; the behaviour with single missing characters is not investigated); comparison only by object names (rename = removed + new), mass only with a given density, shapes of not recomputed (touched) objects are in `touched_objects`.

## 2026-12-22 - Tool annotations, VarSet, report view, 3MF/IGES (after 1.7.0, not committed, no version change)

**Evidence on all runtimes (added later):** stage 12 (`--workers 3 --passes 2`, 58 tasks, 29 gates) with the changes of this entry: Windows 1.1.4 58/58 (1531 s), Windows 26.3.0 58/58 (1980 s), Linux/WSL2 1.1.4 58/58 (1407 s), Linux/WSL2 26.3.0 58/58 (1742 s); native suite under Linux 123/123 on 26.3.0 and 1.1.4. Not run: `freecad-smoke`.

**Docs**: README EN/DE: section FreeCAD versions and checklist W4 updated to FreeCAD 26.3.0 (final release 2026-12-03).

- **New:** MCP annotations for every tool (`title`, `readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`), derived centrally in
  `src/freecad_mcp/annotations.py` and set in `SchemaMCP.tool`; tool names, schemas and defaults unchanged.
  VarSet tools `create_varset`, `edit_varset`, `inspect_varset` (`App::VarSet`, variables with type and unit, atomic, undo/redo, binding through
  `set_expression`); `get_console_log` (reading access to the report view, limited, with cursor/time/level filter);
  `exchange_export`/`exchange_import` extended by `3mf` and `iges`.
- **Tool counts:** default 214 (210 before; +3 VarSet, +1 report view), with all six opt-in sets 270 (266 before); `all,bim,fem,procurement,cam` 266.
  Bridge API 0.12.0 and version 1.7.0 unchanged (contract extension without migration; decision on the version number with the user).
- **Changed:** capabilities `exchange.formats` by `iges` and `3mf`; README EN/DE, `docs/CONTRACTS.md`, `docs/USER_GUIDE.md`; API snapshots 1.1.4 and
  26.3.0 recorded anew (only additions: `App::VarSet`, `Part.Shell`, `Part.Solid`, `Part.read`).
- **Limits:** the report view stores no message level; `level` is derived from the text (`level_source: text_heuristic`), debug log lines are missing,
  `since_time` only knows the time of day. No own path past the GUI executor (Qt only in the GUI thread). 3MF is a merged triangle mesh in mm; IGES reads
  loose faces and sews them into a solid only for a closed shell (colours/structure are lost). `ImportGui.insert` gives no objects for IGES in the GUI,
  therefore `Part.read`.
- **Tests:** new `test_every_tool_has_annotations` (266 tools with all sets: annotations, reading tools idempotent/not destructive, known destructive tools),
  natively `test_x1_varset_native`, `test_x2_console_log_native`, `test_x3_exchange_3mf_and_iges_native`; MCP gate `tool_additions` (new gate no. 29 in
  `mcp_smoke.py`, `--tool-additions-only`, `GATE_SECONDS`). Results: see memory.md (entry 2026-12-22 tool annotations).

## 2026-12-22 - Native suite after release 1.7.0 on 26.3.0 and Linux
- **Tests:** `freecad_integration.py` (120 tests) on Windows 26.3.0 120/120 (184 s), Linux/WSL2 26.3.0 120/120 and Linux 1.1.4 120/120 (script `native150_linux.sh`, repository copy `~/repo150`); this closes the gap named as open in the 1.7.0 release notes. No code changed.

## 2026-12-22 - Release 1.7.0 (tag v1.7.0)

- **Changed:** version 1.7.0 (`pyproject.toml`, README EN/DE, `docs/releases/RELEASE_1.7.0.md`); default stays 210 tools, bridge API 0.12.0 unchanged, no migration.
  Content since 1.6.0: one instance per agent (A1), opt-in document locks/activity log (A2/A4, toolset `coordination`, 214 with `all,coordination`),
  bridge token (A3), approval dialogs mode `all` (D), CAM waterline (G), platform status (E), Ruff gate (C), parallel stage 12 driver (F), gate splitting.
- **Tests (release state):** stage 12 `run_stage12_parallel.py --workers 3 --passes 2`: Windows 1.1.4 56/56 (1649 s), Windows 26.3.0 56/56 (1443 s),
  Linux 1.1.4 56/56 (1310 s), Linux 26.3.0 56/56 (1668 s); host 159/159; native suite 1.1.4 120/120; `freecad-smoke` locally 9/9 on 1.1.4 and 26.3.0 and
  GitHub Actions run 50995329651 (1.1.4 and 26.3.0) success.
- Open: native suite on 26.3.0/Linux not run again (stage 12 and smoke green there); tapping, CAM simulation, real machine, FEM result view, B19.

## 2026-12-21 - Ruff rules extended, slowest stage 12 gates split

**Changed (test/lint infrastructure only, no tool or contract change):**
- Ruff `select` extended by E402, E702, E731, B006; 35 hits fixed (11 lambdas to `def`, 14 semicolon lines split,
  6 B006 in `server.py` and 4 E402 with a justified `noqa`; schema defaults stay unchanged).
- Gate `stage12b_draft` split into `stage12b_draft` (elements) and `stage12b_draft_arrays` (arrays); gate `stage12b_partdesign_b`
  split into `_b` (holes/dress-ups), `_b_patterns` and `_b_edits` (one body each with `scope`, new switches
  `--stage12b-draft-arrays-only`, `--stage12b-partdesign-b-patterns-only`, `--stage12b-partdesign-b-edits-only`). 28 gates, 56 tasks.
  The first splitting attempt failed (0/3) because of names from other areas (`dress`, `polar`, `prismatoid`); fixed, checked by AST.

**Tests:** host 159/159, Ruff all rules green; native suite Windows 1.1.4 120/120 (175 s);
`run_stage12_parallel.py --workers 3 --passes 2` Windows 1.1.4: **56/56 in 1649 s** (50/50 in 2982 s before).
Two runs before aborted with `No space left on device` (C: full, cause outside the project; green after 17 GB were freed).
Not run: 26.3.0/Linux with the new split, `freecad-smoke`.

## 2026-12-21 - Stage 12 after C and G under Linux, gate A4 cleanup bug fixed

- **Fixed (test):** in `check_stage9` (assembly gate A4) the documents `base` and `slider` that were loaded automatically when the assembly
  was opened sporadically stayed open (FreeCAD does not always close linked source documents with the assembly);
  the final assertion failed and hid the actual state. The cleanup
  now closes these documents and reports them. No product bug.
- **Tests:** Linux/WSL2 FreeCAD 1.1.4 50/50 in 1490 s. Linux 26.3.0: first run 40/50 (errors before the fix),
  5 repetitions of gates A4, A1, A3, stage12b_legacy, stage12b_mesh each 10/10 after the fix, then full run 50/50 in 1814 s.

## 2026-12-21 - Stage 12 after C and G on 26.3.0 (Windows)

- **Tests:** parallel stage 12 full run (3 instances, 2 passes) on FreeCAD 26.3.0 50/50 in 2850 s.

## 2026-12-21 - Stage 12 after C and G (Windows 1.1.4)

- **Tests:** stage 12 full run (parallel driver, 3 instances, 2 passes) 50/50 in 2982 s.
  Two earlier runs were invalid: 41/50 (gate A4 aborted, real cause hidden by the
  `finally` assertion) and 0/50 (temp directories of the workers deleted from outside,
  cause unclear). The third run used its own temp base directory.
- **Changed (tests):** `tests/mcp_smoke.py` shows cleanup errors before gates and for A4 and no longer
  masks the actual error. The A4 abort did not occur in the green run (not reproduced).

## 2026-12-21 - E and G: platforms (not testable), CAM waterline
- New (G): CAM `kind: waterline` in `cam_create_operation`/`cam_edit_operation` (contours at constant Z height, `step_down_mm` as layer spacing, `sample_interval_mm`); no new tools. Correction: OpenCAMLib (`opencamlib` 2023.01.11) is shipped with FreeCAD (Windows and Linux AppImages, 1.1.4 and 26.3.0); the earlier statement "not shipped" came from the import name `ocl`.
- Tests: `test_stage13m_cam_waterline_native` (1.1.4 and 26.3.0; subset of CAM tests 12/12 on 26.3.0), MCP gate `stage13e_cam_reference.py` with waterline green on Windows and Linux/WSL2, each 1.1.4 and 26.3.0; host 159/159, Ruff without findings. Not run: stage 12 afterwards.
- Decisions: tapping not implemented (the GRBL post does not output G84, no cutting motion), simulation stays excluded.
- E: platforms could not be tested (no Mac, no native Linux, WSL2 without sudo for Flatpak). New: `docs/PLATFORMS.md` with status and test procedure for third parties.

## 2026-12-21 - C: Ruff gate extended to all F rules
- Changed: `pyproject.toml` `select = ["E9", "F"]` (only `E9, F63, F7, F82` before): now also unused imports/variables and redefinitions. 37 hits fixed: 8 really unused imports removed, imports with side effects (`FreeCAD`, `FreeCADGui`, `Mesh`, `Part`) marked with `# noqa: F401` and a reason, intentionally unused return values in tests named with an underscore, duplicate helper function `prismatoid` in `mcp_smoke.py` removed, loop variable `part` in one test renamed (shadowed a module).
- Tests: `ruff check src freecad_addon tests scripts` (0.17.8, as in CI) without findings; host 159/159; native suite 119/119 on FreeCAD 1.1.4 (Windows). Not run again: `--stage12-only` (changes only in test helpers and unused imports/names).
- Open: further rules (E731 lambda assignment, E702 semicolon, B006, E402) stay outside the gate.

## 2026-12-21 - D: approval dialogs, mode `all` and real operation
- New: phases `all_deny`/`all_allow` in the gate `tests/stagec7d_approval.py` (mode `all`: changing calls on existing documents ask, reading and document creation do not; a rejected change leaves the document unchanged); manual gate `tests/stagec7d_mouse.py` for the real Qt dialog (not automated).
- Tests: gate green on Windows 1.1.4 and 26.3.0, Linux/WSL2 1.1.4 and 26.3.0; real dialog operated by the user: No -> `approval_denied`, model unchanged; Yes -> object deleted. No product code changed.

## 2026-12-20 - B: user guide with client configurations and example sessions
- New: `docs/USER_GUIDE.md` (installation in three steps, configurations for Claude Desktop, Claude Code, VS Code, Cursor and others, uvx, source tree, multi-agent/token example; table of all `FREECAD_MCP_*` variables; five example sessions; error table). README EN/DE link to it.
- Tests: `tests/test_user_guide.py` (3 tests: JSON blocks valid, every named environment variable present in the code, every named tool defined). The example sessions themselves are conversation templates and are not executed automatically.

## 2026-12-20 - A3: optional bridge token (`FREECAD_MCP_TOKEN`)
- New (opt-in, default unchanged off): shared secret between MCP server and addon. The server sends `Authorization: Bearer <token>`, the bridge checks before any processing in constant time (`auth.py`, `RequestHandler.do_POST`) and otherwise answers with HTTP 401. Applies to all methods including `ping`. The token appears in no log, error or tool result; `get_capabilities.authentication.token_required` only says whether one is required.
- Error behaviour: `connect`/other tools report "the bridge requires a token: set the same FREECAD_MCP_TOKEN ..."; a faulty token (<16 or >512 characters, blanks, control characters) stops bridge or MCP server with a clear message instead of running silently open. Limits: no TLS, no protection against processes of the same user (environment readable); contract in `docs/CONTRACTS.md` ("Bridge token"), README EN/DE.
- Tests: host `tests/test_auth.py` (7), host total 156/156 (Windows, venv Python 3.10); gate `tests/stagea3_token.py` (two instances: secured/open; no/wrong/faulty token rejected, the right one works, token in no output) green on Windows 1.1.4 and 26.3.0 and Linux/WSL2 1.1.4 and 26.3.0; gate A2 green again after the change (Windows 1.1.4).
- Fixed on the side: `gui_executor` built the Qt wake-up class on import (broke `test_approval` without real Qt); now `_make_waker()` in `start()`, with fallback to the 50 ms tick.

## 2026-12-20 - F: stage 12 run time (parallel driver, faster GUI executor)
- New: `tests/run_stage12_parallel.py` (stage 12 on N isolated FreeCAD instances, LPT distribution, `--workers/--passes/--gates/--weights`, merged report); `mcp_smoke.py --stage12-tasks=1:gate,...` (targeted tasks, close documents before each gate) and seconds per tool in the gate report; host test `tests/test_stage12_parallel.py`.
- Changed: `gui_executor.py` wakes the GUI immediately instead of on a 50 ms tick (single gate `stage12b_draft` 806 -> 541 s, `stage12b_partdesign_b` 720 -> 551 s); test instances start without error pop-ups (`start_bridge.FCMacro`, profile seed in the driver; confirmed by the user).
- Fixed (test infrastructure): gate A4 requires an empty instance and aborted with another order (Linux distribution); the parallel mode cleans up before each gate.
- Tests: parallel run 50/50: Windows 26.3.0 1899 s, Linux/WSL2 1.1.4 1384 s, Linux/WSL2 26.3.0 1711 s, Windows 1.1.4 2549-2974 s (last 2549 s on the state with token/A3, without load; serial 92-158 min); host 156/156. Open: split the gates `stage12b_draft`/`partdesign_b`, speed up `draft_inspect`/`list_objects`, native suite after the executor rework.

## 2026-12-20 - A4: activity log with agent ID (opt-in toolset `coordination`, not committed)
- New: `get_activity_log(limit, agent)` (ring of 500 changing calls: time, agent ID, operation, documents, status/error code/`queued`+`job_id`; no arguments, no read accesses); `get_job` reports `submitted_by`; `document_locked` names `requested_by`. Toolset `coordination` now 4 tools (214 with `all,coordination`, default 210).
- Changed (addendum to A2): write access without `doc_name` (e.g. `undo`, `delete_object` with default) is rejected with `document_required` while another agent holds a valid lock; before, it bypassed the lock through the active document (gap in A2, noticed in the live gate). Unchanged without a foreign lock.
- Tests: host `tests/test_activity.py` (4) and extended `tests/test_locks.py`; gate `tests/stagea2_locks.py` checks log and `document_required` live (results per runtime see memory.md).

## 2026-12-20 - A2: document locks for several agents on one instance (opt-in, not committed)
- New: toolset `coordination` (`claim_document`, `release_document`, `get_document_locks`; default 210 unchanged, `all,coordination` = 213) and addon switch `FREECAD_MCP_LOCKS=1`. Lock per document, foreign write accesses (single tool, `execute_batch`, `start_batch_job`, undo/redo, save, close) = `document_locked` with owner/expiry in `diagnostics`; reading and unclaimed documents stay free. Agent ID `FREECAD_MCP_AGENT_ID` per HTTP header. Expiry by TTL (900 s, max. 4 h), no heartbeat.
- New: `get_capabilities.document_locks`; classification of every bridge operation as reading/session/writing with a host test (a renamed operation does not silently fall to "writing").
- Unchanged without the switch (no contract break). Docs: README EN/DE, `docs/CONTRACTS.md`, `docs/archive/CI_PLAN.md`.
- Tests: host 141/141 (12 new); gate `tests/stagea2_locks.py` green on FreeCAD 1.1.4 and 26.3.0, Windows and Linux/WSL2; A1 gate green afterwards. Open: stage 12 full run and native suite not run again, Ruff not available locally.

## 2026-12-20 - A2: concept draft (no code change)
- `docs/archive/CI_PLAN.md`: draft for document owners/locks (opt-in, toolset `coordination`), open decisions E1-E4. Nothing implemented, nothing tested.

## 2026-12-20 - A1: one FreeCAD instance per agent (not committed)

**New**: environment variables `FREECAD_MCP_HOST` / `FREECAD_MCP_PORT`. Addon (`InitGui.py`, new module `freecad_ai_bridge/endpoint.py`): override the stored settings host/port; server (`connection.default_endpoint()`): `FreeCADConnection()` and `connect` without arguments (unchanged default values) follow the variable; an invalid port is an error, no silent fallback. A port conflict at start now names the variable. No contract or schema change (tool schemas and tool count 210 unchanged), bridge API stays 0.12.0.
**Tests**: host `tests/test_endpoint.py` (3), host total 129/129. New gate `tests/stagea1_multi_instance.py`: two isolated FreeCAD GUIs (own profile and port) plus two MCP servers, documents of the same name, simultaneous changes, undo/delete in one instance leaves the other untouched; PASS on FreeCAD 1.1.4 and 26.3.0 under Windows and under Linux/WSL2 (4 runs).
**Docs**: README EN/DE section "Several agents at once", state in `docs/archive/CI_PLAN.md`. Open: A2-A4, test with more than two instances.
**Note (incident, no product bug)**: on the first Linux attempt a wrongly called `rsync --delete` (empty variable, target `/`) deleted files under `D:\USB_STICK_ARBEIT\_Studium\BPP\source...` on the developer's Windows drive; WSL now mounts C:/D: read-only (`/etc/wsl.conf` `[automount] options="ro"`, backup `wsl.conf.bak-20261220`). Linux runs only through scripts in the WSL home (`~/a1_linux.sh`, `~/run_linux_s12.sh`).

## 2026-12-20 - Release 1.6.0 (default 210 tools, commit 26d5bf1, tag v1.6.0)

**New**: `lint_document` (C6), approval dialogs `FREECAD_MCP_CONFIRM` (C7d, opt-in), Ruff/pre-commit/CodeQL/Dependabot (C7a), `scripts/run_headless_linux.sh` (C7c); details in the entries of 2026-12-19. Bridge API 0.11.0 -> **0.12.0** (additive: `lint_document`, error codes `approval_denied`/`approval_timeout`, `get_capabilities.approval`; no migration), package version 1.6.0.
**Fixed**: (1) `get_status` "Not connected" from a foreign worker thread (thread proxy, see entry above). (2) **Draft lines shifted after undo/redo** (gate `stage12b_draft`, `Line001.bbox_mm`, in 3 of 5 full runs on Windows 1.1.4): Draft `Wire.onChanged` rebuilds `Points` on a change of Start/End/Length with the placement valid at that moment; undo restores properties in undefined order, the points shift rigidly. The old repair (`repair_draft_wire_endpoints`) knew only one signature. New: `transactions.draft_wire_restore_guard` swaps `obj.Proxy` during `undo`/`redo` (no open transaction) for a wrapper that keeps only the bookkeeping of `onChanged`; stored values come back unchanged. Aborting a transaction (`abortTransaction`) stays with the old repair (the proxy swap would be part of the transaction). A class and instance patch of `onChanged` had no effect (FreeCAD queries `obj.Proxy` on every call); the proxy swap works.
**Tests**: new native test `test_c7_draft_wire_restore_guard`; native suite 119/119 on 1.1.4 and 26.3.0 (Windows); host 126/126; `--stage12-only` (raw Python off, real MCP transport) on the release state **50/50** on Windows 1.1.4, Windows 26.3.0, Linux/WSL2 1.1.4 and Linux/WSL2 26.3.0. Two earlier full runs on 1.1.4 failed on the Draft bug, another one on a standby of the computer (environment, no product bug). GitHub on the release state: `test`, `codeql` and `freecad-smoke` (run 50635942799, 1.1.4 and 26.3.0) green.
**Docs**: `docs/releases/RELEASE_1.6.0.md`; maintenance step "S12 run time" (shorten the stage 12 run time, only planned) in `docs/archive/CI_PLAN.md`. Open: stage 12 run time (about 90-150 min), C7e (wish only), blwfish test comparison.

## 2026-12-19 - Test CI C7a/C7c/C7d: analysis, headless script, approval dialogs (not committed)

**New**: (C7d, opt-in) approval dialogs in the addon: `FREECAD_MCP_CONFIRM=off|destructive|all` (default `off`) asks in FreeCAD before deleting, discarding unsaved changes, overwriting existing files and developer code; rejection `approval_denied`, expiry `approval_timeout` (default 20 s, below the GUI timeout), model unchanged, atomic batches roll back; `get_capabilities.approval`. (C7c) `scripts/run_headless_linux.sh` (Xvfb + bridge, `--smoke`). (C7a) Ruff lint job (error rules only), `pre-commit`, CodeQL workflow, Dependabot for GitHub Actions.
**Changed**: contract extension without version raise (bridge API 0.12.0 at the release): new error codes and `approval` in the capabilities, see docs/CONTRACTS.md. Outdated tool counts (+1 since C6) raised in nine stage gate scripts.
**Tests**: host 126/126; natively `test_c7d_approval_dialogs` (incl. real Qt dialog with expiry) and `test_c6_lint_document` green on 1.1.4 and 26.3.0, Windows and Linux/WSL2; MCP gate `tests/stagec7d_approval.py` green on 1.1.4 and 26.3.0 (Windows); `run_headless_linux.sh --smoke` green on 1.1.4 and 26.3.0. Open: GitHub run of `lint`/`codeql`, dialog with mouse operation, mode `all` over MCP, Linux MCP gate. Docker (C7b) is dropped, C7e waits for a decision.

## 2026-12-19 - Connection fix `get_status` and stage 12 full run on the C6 state (not committed)

**Fixed**: `get_status` occasionally reported "Not connected to FreeCAD" although the connection existed. Cause: the XML-RPC proxy is created per thread (fix for parallel calls); `is_connected` found no proxy in the worker thread of a call other than `connect`. `is_connected` now creates the thread proxy if the connection exists (`src/freecad_mcp/connection.py`).
**Tests**: new host test `test_connected_state_is_visible_from_other_threads` (host 118/118); `mcp_smoke` reports unreadable `get_status` answers with the raw text. `--stage12-only` on FreeCAD 1.1.4 (210 tools): 50/50 PASS. Before that a sporadic Draft undo bounding-box error (`Line001`), not reproducible (Draft gate alone 6/6 PASS), cause open. Not run: Linux, 26.3.0.

## 2026-12-19 - Test CI C6: model lint `lint_document` (not committed)

**New**: tool `lint_document(doc_name, object_names?, limit?)` (core toolset, reading, addon module `lint_ops.py`; default scope 209 -> 210, `core` 74 -> 75). Gives findings ordered by severity with object reference: `object_invalid`, `object_touched`; sketches `sketch_solver_failed`, `sketch_conflicting_constraints`, `sketch_redundant_constraints`, `sketch_underconstrained`, `sketch_empty`, `sketch_open_profile` (unconnected end points, tolerance 1e-6 mm), `sketch_isolated_point`, `sketch_degenerate_geometry`, `sketch_unused`; shapes `null_shape`, `brep_invalid`, `open_shell`, `multiple_solids`, `zero_volume`; bodies `body_empty`, `body_without_tip`, `tip_not_last`. Construction geometry is ignored. `limit` (1..1000) limits only the list, the counters stay complete (`truncated`).

**Gap compared with existing diagnostics**: DoF, conflicts and redundancies were already delivered by `sketch_info`; new are open profiles, single points, degenerate geometry, invalid/unused objects and body states in one call per document.

**Changed**: README EN/DE tool counts and the numbers in `tests/test_tool_contracts.py` (210/234/222/246/213/249/223/262). Bridge API and package version deliberately unchanged (the raise belongs in the release; an older addon gives `rpc_not_allowed`).

**Tests**: host 117/117 (Windows, `.venv`; the consistency and registry tests led the number places). Natively `test_c6_lint_document` green on FreeCAD 1.1.4 and 26.3.0 (isolated instance): clean pad profile without finding, open sketch with point, open shell, empty body, filter, limit, unchanged object states, error cases. Not run: stage 12 full run, Linux run of the new test, mcp_smoke against the new tool count.

## 2026-12-18 - Test CI C4: FreeCAD smoke on demand (commit f35275c, GitHub run green 2026-12-19)

**New**: `scripts/ci_freecad_smoke.py` (starts `freecad.exe` with its own profile and `tests/start_bridge.FCMacro`, 9 native tests, ends only its own process), `.github/workflows/freecad-smoke.yml` (`workflow_dispatch` only, Windows, FreeCAD 1.1.4 with SHA256 check), host test against renamed smoke tests. `FREECAD_INTEGRATION_PATTERN` takes comma-separated globs. AGENTS.md: smoke before releases with important changes.

**Finding**: `freecadcmd` is not enough, the addon executor needs the GUI event loop; therefore a GUI process instead of a headless run.

**Tests**: locally 9/9 on FreeCAD 1.1.4 and 26.3.0 (about 48 s each), host 117/117. GitHub: workflow `test` green (6 jobs: Ubuntu 3.10/3.12/3.13, Windows 3.10, unpinned mcp, wheel); `freecad-smoke` green (9/9, FreeCAD 1.1.4) after corrections: `bin\freecad.exe` instead of the launcher, software OpenGL (`QT_OPENGL=software`, `opengl32sw.dll`) on the runner without GPU; archive SHA256 confirmed. Addendum 2026-12-19: workflow as a matrix 1.1.4 and 26.3.0 with the official GitHub digests of the release files (hash of 1.1.4 cross-checked against the FreeCAD release); run 50407683464 both green.

## 2026-12-18 - Test CI C5: robustness tests and fix for parallel calls (not committed)

**Fixed (cause)**: `FreeCADConnection` shared a single `xmlrpc.client.ServerProxy` between all threads. The MCP SDK runs synchronous tool handlers in worker threads; with parallel tool calls the requests collided on the shared HTTP connection (`ConnectionError`, lost answers). Now each thread has its own proxy (`src/freecad_mcp/connection.py`). Behaviour otherwise unchanged, no migration.

**New (tests)**: `tests/test_connection_robustness.py` (8 tests, fake bridge as a real XML-RPC server, without FreeCAD): unchanged special characters/1 MB payload, timeout without repetition, unreachable bridge, restart, abort in the middle of a request, non-JSON answer, structured error, 8 parallel callers.

**Tests**: the concurrency test failed before the fix (6 errors), afterwards host 116/116 (Windows, `.venv`). Not run: real FreeCAD run with parallel MCP calls (`mcp_smoke` needs a running bridge), Linux.

## 2026-12-18 - Test CI C3: API surface snapshot per FreeCAD version (not committed)

**New**: `scripts/freecad_api_snapshot.py` (in `freecadcmd`, without GUI), `scripts/api_surface_lib.py`, `scripts/compare_api_snapshots.py`, checked-in snapshots `tests/api_surface/freecad-1.1.4.json` and `-26.3.0.json` (78 object types, 11 modules), `accepted_differences.json`, `tests/test_api_surface.py` (6 tests, without FreeCAD). New FreeCAD versions become visible as a diff before an hour-long run starts.

**Finding (no bug)**: 1.1.4 -> 26.3.0 `PartDesign::Groove/Revolution.Type` lose the choice `TwoAngles` (now `?TwoAngles`, already handled by the addon) and `Sketcher::SketchObject._ExternalGeoVersion` (internal); both accepted with a reason. Note: a property that stays the same in both versions but changes its meaning is not detected by the snapshot.

**Tests**: snapshots produced with FreeCAD 1.1.4 and 26.3.0 (Windows); host test 6/6; counter-check with an artificially removed property, type and module attribute is detected.

## 2026-12-18 - Test CI C2: consistency tests (not committed)

**New**: `tests/test_consistency.py` (5 tests, without FreeCAD): package version against README EN/DE, CHANGELOG and `docs/RELEASE_<version>.md`; bridge API version identical in host, addon and READMEs; all tool counts of the READMEs (default, per opt-in set, combinations, `core`) against the real tool registry; default contains no opt-in prefixes.

**Fixed (docs, found by the new test)**: README EN/DE named +23 instead of +24 BIM tools (heading, BIM section), and `all,bim,fem,procurement` = 241 instead of 248.

**Tests**: host 102/102 (Windows, `.venv`, Python 3.10.11, 97 s); the new test failed at 4 places before the correction. Not run: Linux/CI runner for the new tests.

## 2026-12-18 - Test CI C1 (plan docs/archive/CI_PLAN.md, not committed)

**New**: `.github/workflows/test.yml` (push to main, PR, manual): host tests with a hash-checked `requirements.lock` on Ubuntu Python 3.10/3.12/3.13 and Windows 3.10; run against the newest `mcp` 2.x (unpinned, `<3`); build the wheel, install it into a clean venv, check `freecad-mcp --help` and the addon files in the wheel. No FreeCAD needed; FreeCAD gates stay manual.

**Docs/rule**: [docs/archive/CI_PLAN.md](docs/archive/CI_PLAN.md) (partial stages C1-C7, decisions: free of charge in the public repository, Python 3.10 stays, C4 only on demand). AGENTS.md: before releases with important changes run the FreeCAD smoke (C4, not yet built).

**Tests (local, the workflow itself not yet run on GitHub)**: host 97/97 with `.venv` (Windows, Python 3.10.11, mcp 2.3.0) and 97/97 on Ubuntu 24.04 (WSL2, Python 3.12.3, lock file); wheel 1.5.0 built, installed into a fresh venv, `freecad-mcp --help` ok, addon and `server.py` in the wheel. Not checked: Python 3.13, unpinned `mcp`, run on GitHub runners.

## 2026-12-16 - Release 1.5.0 (default 209 tools, commit a3f2691, tag v1.5.0)

**Changed**: package version 1.4.0 -> 1.5.0 (`pyproject.toml`), README/README.de status line and wheel name, release text [docs/releases/RELEASE_1.5.0.md](docs/releases/RELEASE_1.5.0.md). Bridge API 0.11.0 unchanged, purely additive, no migration.

**Tests (`--stage12-only` on state b3a7d0c, normal mode, real MCP transport)**: Windows 1.1.4 50/50, Windows 26.3.0 50/50, Linux/WSL2 1.1.4 50/50, Linux/WSL2 26.3.0 50/50 (all exit 0). Pushed, tag `v1.5.0` and GitHub release with wheel, sdist and SHA256SUMS created on 2026-12-16 on the user's order.

## 2026-12-16 - BOM XLSX export (M10) and BIM elements B16-B18 (default 209 tools, `all,bim` 233)

**New**
- `assembly_export_bom(format="xlsx")`: one table, numbers as numbers, text as inline text (never as a formula, also with `=`/`+`/`@` at the start of a cell), atomic, without overwriting unless `overwrite`. Pure standard library (zipfile + XML), no new dependency; separator/encoding are ignored.
- `bim_create_element` (opt-in `bim`, also as a batch step): `kind` panel, curtain_wall, frame, equipment, railing (railing on an existing Arch stair, the result lists the pipe parts in `parts`, `volume_mm3_total`). Per kind only its own parameters, otherwise `invalid_arguments`; a failed call removes helper objects again; undo removes element and helper objects together.

**Tests**: natively `test_m2_assembly_bom_native` (XLSX package, cells, formula text, no overwriting) and `test_bim_elements_native` green on FreeCAD 1.1.4 and 26.3.0; host 97/97; gates `stage14a_bim` and `stage15b_fem_setup` (tool counts) green on 1.1.4.

**Not implemented (reason)**: CAM waterline (opencamlib missing), tapping (GRBL target post has no tapping cycle G84, not testable), simulation (C33, no headless testable value), FEM M41 result view (GUI only), fence/B19 (truss, pipe, rebar, ...; own acceptance order), sheet metal/gears/fasteners (external addons not in FreeCAD).

## 2026-12-16 - Stage 12 full run on the state of the 1.5 candidate (default 209 tools)

**Tests (`--stage12-only`, 50 gates, normal mode, real MCP transport)**: Windows FreeCAD 1.1.4 50/50, Windows 26.3.0 50/50, Linux/WSL2 26.3.0 50/50, Linux/WSL2 1.1.4 50/50 (all with the test corrections named below; see memory.md).

**Fixed (test code only)**
- `tests/mcp_smoke.py` `full_state`: snapshots are rounded to 9 places (`_round_floats`). Cause of the known A1 redo flake on 26.3.0: after undo/redo the sketch solver gives 8.9e-16 instead of 0.0. The redo assertions now print `state_diff`.
- `check_stage12b_draft`: `list_objects` comparisons after undo ignore `bounding_box` (the OCC bounding box of curved shapes is not exact and differed after undo/redo, -6.19 instead of -1.0); the exact check stays `draft_inspect.bbox_mm`.

**Notes**: a Windows run on 1.1.4 ended once with a FreeCAD crash (heap error `0xc0000374`) in gate `geometry`; the gate alone and all repetitions passed, not reproduced. Mesh/core gates need `FREECAD_MCP_TIMEOUT_SECONDS=180` (otherwise the 30 s timeout). A locked Windows session slows the GUI considerably.

## 2026-12-16 - Surface, ShapeBinder, MCP prompts/resources (default 209 tools)

**New**
- `part_surface` (part_ops): `Surface::Filling`, `Surface::GeomFillSurface` (Stretched/Curved/Coons), `Surface::Sections`, `Surface::Extend`; boundary edges resolved with revision check, a failed recompute removes the feature again (`ValueError`). Coons fails with edges that are not consistently oriented (therefore default `Stretched`).
- `partdesign_shapebinder` (partdesign_ops): `PartDesign::SubShapeBinder` in the body for whole objects or Face/Edge/Vertex of foreign objects.
- MCP prompts `freecad_workflow` (modeling/assembly/drawing), `review_model` and resources `freecad://guide/workflows|errors|toolsets` (static, without FreeCAD access).

**Not implemented (reason)**: sheet metal, gears, fasteners/thread addons are not part of FreeCAD 1.1.4/26.3 (external addons, not present in the trial run); native threads still go through `partdesign_hole`.

**Changed**: tool counts +2 (default 209, `all,procurement` 212, `all,bim` 232, `all,fem` 221, `all,cam` 222, all opt-ins 260). No migration.

**Tests**: native `test_surface_and_shapebinder_native` green on 1.1.4 and 26.3.0; host green (97 tests); gates 14a, 15b, 15c, 15d, 13b see memory.md.

## 2026-12-15 - Mass properties, exploded view, variants/parameter study (4 new tools, default 207)

**New**
- `get_mass_properties` (geometry_ops, read-only): volume, area, centre of mass, bounding box per object; with density (`density_kg_m3`, `densities`) mass, inertia tensor (kg*mm^2, about the centre of mass) and principal moments/axes; total of several objects by the parallel axis theorem. Closed solids only (`unsupported_geometry` otherwise), overlaps are counted twice (warning), no strength statement.
- `assembly_create_exploded_view` / `assembly_update_exploded_view` (assembly_ops): exploded view as a static `Part::Feature` (modes radial, axis, manual); assembly/joints stay unchanged. `techdraw_create_balloons`/`techdraw_update_bom_annotations` accept the exploded view as view source (anchor points follow the offsets).
- `run_parameter_study` (document_ops): parameters (spreadsheet cell/alias or object property, numbers or values with unit), mode grid/zip, outputs (shape dimensions or numeric property); every run is recomputed and validated, failed runs are reported; the study runs in a rolled-back transaction (`restored`), optionally `apply_run` as an own undo step.

**Changed**: tool counts +4 (default 207, `all,procurement` 210, `all,bim` 230, `all,fem` 219, `all,cam` 220, all opt-ins 258). No migration.

**Tests**: native `test_mass_properties_native`, `test_exploded_view_native`, `test_parameter_study_native` green on FreeCAD 1.1.4 and 26.3.0 (Windows); host 96/96. No stage 12 run (deliberately postponed).

## 2026-12-15 - BOM M11 addendum: position numbers on nested levels (`level="detail"`)

- **New:** `techdraw_create_balloons` parameter `level` (`top` default, `detail` = also rows of subassemblies such as `3.1`); `techdraw_update_bom_annotations` updates nested balloons too. Anchors through chained link placements (`_row_point`). Tool count unchanged (203).
- **Changed:** `skipped_nested` is empty with `detail`; `items` with `3.1` with `top` still `invalid_arguments`. Additive parameter, no migration.
- **Tests:** natively `test_m4b_techdraw_balloons_native` (anchor `3.1` analytically at scale 0.5/rotation 90) on 1.1.4 and 26.3.0; MCP gate `bom_m4_techdraw_gate.py` with subassembly on both; host see memory. Not run: Linux follow-up, full suite, `--stage12-only` (postponed).
- **Open:** multiple instances per index; placement of the top assembly not in the chain.

## 2026-12-15 - BOM M4c: acceptance of position numbers/parts list (image check, Linux)

- **Tests:** image check of an A3 drawing (front/iso, numbers, table) by SVG render without finding; Linux/WSL2 (Ubuntu 24.04): `bom_m4_techdraw_gate.py` and native `test_m4*` green on FreeCAD 1.1.4 and 26.3.0.
- **Docs:** BOM.md (M4c section, limits: dense/crossing leaders with close anchors, no occlusion check), M11 now "tested".
- **Open:** `--stage12-only` and full runs postponed on the user's decision (later after further functions); release only on order.

## 2026-12-15 - BOM M4b: position numbers on the drawing (`techdraw_create_balloons`, `techdraw_update_bom_annotations`)

- **New:** `techdraw_create_balloons` (native `DrawViewBalloon` per top BOM row, text = index, anchor at the projected bounding-box centre of the first component, auto layout of the balloons on a frame around the view or per index in `positions`) and `techdraw_update_bom_annotations` (update BOM + tables, move anchors/numbers of the MCP balloons, balloons stay, removed rows as `orphaned`). `techdraw_inspect_page` lists `balloons`; identifiers `MCPBomIndex/MCPBomName/MCPBomSource/MCPViewName/MCPAssembly`.
- **Changed:** default tools 201 -> 203 (`all,procurement` 206, `all,bim` 226, `all,fem` 215, `all,cam` 216, all opt-in sets 254; `core` 72 unchanged); both tools are excluded from the default transaction in the executor (BOM refresh outside the undo history, then an own transaction). `techdraw_create_bom_table` recomputes the assembly after the BOM refresh.
- **Fixed:** after a BOM refresh the assembly (view source) was touched and the page check reported `geometry_not_ready`; now it is recomputed right after the refresh.
- **Findings:** the balloon origin is relative to the view centre, multiplied by the scale and rotated with the view; the balloon position X/Y is only scaled. Balloon diameter 1.1.4 about 12.6 mm, 26.3.0 about 8.7-9 mm (Bezier curves).
- **Tests:** host 95/95; natively `test_m4b_techdraw_balloons_native` on FreeCAD 1.1.4 and 26.3.0 (anchors analytically at scale 1/0.5 and rotation 0/90, export SVG, errors without remains, undo/redo, update, round trip); native full suite 111/111 on 1.1.4; MCP gate `tests/bom_m4_techdraw_gate.py` (m4a+m4b) green on 1.1.4 and 26.3.0; `mcp_smoke --contracts-only` and the counting gates bom_m1_m2, stage14a, stage15a, stage15b, stage13a, stage13b green on 1.1.4. Not run: stage15c/15d, `--stage12-only`, Linux, full suite on 26.3.0.
- **Docs:** BOM.md (M4b implemented), CONTRACTS, COVERAGE (I03g), README EN/DE, AGENTS.
- **Open (M4c):** image check, Linux/WSL2, `--stage12-only`; nested levels and multiple instances per index.

## 2026-12-15 - BOM M4a: parts list table on the drawing (`techdraw_create_bom_table`)

- **New:** `techdraw_create_bom_table` (default toolset `techdraw`): native TechDraw table bound to its source, of an `Assembly::BomObject` or spreadsheet; centre x/y in paper mm, scale through the printed row height (default 7 mm), `text_size`, `line_width`, `cell_range` (at most 200 x 26), `refresh` (update the BOM first, outside the undo history). One undo step. Errors `layout_out_of_paper`, `limit_exceeded`, `empty_bom`, `transaction_conflict`.
- **Changed:** default tools 200 -> 201 (`all,procurement` 204, `all,bim` 224, `all,fem` 213, `all,cam` 214, all opt-in sets 252; `core` 72 unchanged); bridge API stays 0.11.0. `techdraw_inspect_page` additionally gives `tables`; `techdraw_set_layout` moves tables and allows `scale` for them; pages with tables are no longer rejected as "Unsupported drawing object".
- **Findings:** TechDraw prints table units as 96 dpi pixels (size = units x scale x 25.4/96 mm); X/Y is the table centre; a BOM refresh resets column widths (BOM columns therefore equally wide).
- **Tests:** host 94/94; natively `test_m4a_techdraw_bom_table_native` on FreeCAD 1.1.4 and 26.3.0, native full suite 110/110 on 1.1.4; MCP gate `tests/bom_m4_techdraw_gate.py` exit 0 on 1.1.4 and 26.3.0 (table = BOM, size/centre in the SVG export to 0.5 mm, PDF, undo/redo, refresh, errors, layout, file round trip); `mcp_smoke --contracts-only` exit 0; counter gates on 1.1.4 exit 0: `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`, `stage15b`, `stage13a`, `stage13b` (15c/15d only the number changed, not run). Not run: `--stage12-only`, Linux/WSL2, native full suite on 26.3.0.
- **Docs:** BOM.md (M4a status, findings), CONTRACTS, COVERAGE (I03f), README EN/DE.

## 2026-12-15 - Plan BOM M4: TechDraw parts list and position numbers (M11, docs only)

- **Docs:** [docs/BOM.md](docs/BOM.md) extended by the plan M4a-M4c (tools `techdraw_create_bom_table`, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, acceptance criteria, risks, open decisions D1-D5). Matrix status M01-M10 corrected to the checked state.
- **Tests:** only a headless runtime probe (FreeCAD 1.1.4): BOM object as a native TechDraw table and balloons with a projected anchor can be created, save/open keeps both. No code, no gates; 26.3.0/Linux not checked.

## 2026-12-15 - Sponsoring: FUNDING.yml, PayPal badge removed from the README

- **New:** `.github/FUNDING.yml` (sponsor button, link `custom` to the previous PayPal address).
- **Changed:** PayPal badge removed in `README.md` and `README.de.md`. Pure docs/repository change, no code, no tests needed.

## 2026-12-11 - Release 1.4.0 published (CAM, tag v1.4.0 on 1cc5eb5)

- **Changed:** package version 1.4.0 (`pyproject.toml`), README status lines, toolset section `cam`, checklist and wheel hints (EN/DE), new text [docs/releases/RELEASE_1.4.0.md](docs/releases/RELEASE_1.4.0.md), `docs/CAM.md` header. Bridge API unchanged 0.11.0, 200 default tools unchanged. Published on the user's order: tag `v1.4.0`, GitHub release with wheel, sdist and SHA256SUMS.txt.
- **Tests:** host 93/93, wheel 1.4.0 builds; stage 12 on Windows/1.1.4 see the entry below, on Windows/26.3.0 not run again. Linux/WSL2 (state 4216972, release texts afterwards): native suite 109/109 and `--stage12-only` 50/50 on FreeCAD 1.1.4 (1 h 07) and 26.3.0 (1 h 13), all verified posts (6 on 1.1.4, 10 on 26.3.0) green.

## 2026-12-11 - Full runs after CAM 13l (state 539899f)

- **Tests:** `--stage12-only` on Windows/FreeCAD 1.1.4: 48/50 gates passed in the full run, abort at the 3 h time limit of the runner (no failure); the last two gates (`stage12b_techdraw`, `stage12b_core`, pass 2) passed individually, twice each. So all 50 gates are covered, but not in one single run.
- **Tests:** Linux/WSL2 (Ubuntu 24.04), FreeCAD 1.1.4 and 26.3.0: `stage13a`, `stage13b`, `stage13e`, `stage13f` (grbl, linuxcnc) exit 0; native CAM tests, other posts and `--stage12-only` under Linux not run.
- **Tests:** native full run on Windows: 109/109 on FreeCAD 1.1.4 and 109/109 on 26.3.0.
- **Open:** stage 12 run on 26.3.0 not executed again (last release 1.2.x).

## 2026-12-11 - Stage 13l (CAM): operations per setup, fix for several jobs

- **Fixed:** `cam_create_operation` failed with more than one job in the document (FreeCAD: "No job associated"); cause: Create without `parentJob`. Fix for all operation kinds.
- **Docs:** setups with different operations = one job per setup (own fixture, own file).
- **Tests:** extended 13g gate, 11 native CAM tests, MCP gate green on 1.1.4 and 26.3.0.

## 2026-12-11 - Stage 13k (CAM): editing dressups

- **New:** tool `cam_edit_dressup` (CAM 13 tools; 213 with `all,cam`, 251 with all toolsets, default unchanged 200). `cam_add_dressup` refers to it instead of deleting and recreating.
- **Tests:** native CAM tests (11), MCP gates 13b/13e on 1.1.4 and 26.3.0, host contracts green.

## 2026-12-11 - Stage 13j (CAM): posts per FreeCAD version

- **Changed:** `cam_runtime.verified_postprocessors` additionally counts generic, marlin, haas, masso_g3 on FreeCAD 26.x; the export warning names the list of the current version. Tests 13a/13d green on 1.1.4 and 26.3.0.

## 2026-12-11 - Stage 13i (CAM): 3D surface (surface)

- **New:** `kind` surface in `cam_create_operation`/`cam_edit_operation`, parameter `sample_interval_mm`; no new tools. Scope extended on the user's wish by 3D milling with a ball end mill (no multi-axis).
- **Not offered:** waterline (needs opencamlib, otherwise empty path), tapping (GRBL without G84), simulation.
- **Tests:** natively 11 CAM tests, MCP gate and stage13b green on 1.1.4 and 26.3.0.

## 2026-12-11 - Stage 13h (CAM): Linux/WSL2

- **Tests:** CAM gates 13a, 13b, 13e and 13f (grbl, linuxcnc) exit 0 on Ubuntu 24.04/WSL2 with FreeCAD 1.1.4 and 26.3.0 (state `b0ceaa1`). No code change.

## 2026-12-11 - Stage 13g (CAM): fixtures/setups

- **New:** `fixtures` (G54..G59) and `order_output_by` in `cam_create_job`/`cam_edit_job`, `order_output_by` in `cam_inspect`; no new tools.
- **Tests:** native gate `test_stage13g_cam_fixtures_native` (10 CAM tests), MCP gate and stage13b green on 1.1.4 and 26.3.0.
- **Open:** different operations per setup; effect of `order_output_by` with several tools not evaluated.

## 2026-12-11 - Stage 13f (CAM): post-processors

- **New:** `cam_runtime.verified_postprocessors` (grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie); `cam_export_gcode` with other posts adds the warning "not verified". Gate `tests/stage13f_cam_posts.py`.
- **Finding:** `generic` empty on 1.1.4, `marlin` without spindle speed on 1.1.4; `haas`/`masso_g3` only 26.3.0.
- **Tests:** 20 gate runs (10 posts x 2 versions), 9 native CAM tests, 13a/13b gates and host contracts green.

## 2026-12-11 - Stage 13c part 7 (CAM): boundary dressup

- **New:** `cam_add_dressup` `kind` boundary (`region_mm`, `inside`); no new tools (212/250). The mask is deleted with the dressup.
- **Changed:** `boundary` is no longer "not offered"; tests with an invalid dressup kind use `drag_knife`.
- **Tests:** natively 9 CAM tests and MCP gate green on 1.1.4 and 26.3.0; host green.

## 2026-12-11 - Stage 13c part 6 (CAM): thread milling

- **New:** `kind` thread_mill (`pitch_mm`, `major_diameter_mm`, `minor_diameter_mm`, `passes`) and `tool_type` thread-mill; internal threads in hole faces. No new tools (212/250). Details and limits in `docs/CAM.md`.
- **Tests:** natively 8 CAM tests and MCP gate green on 1.1.4 and 26.3.0; host green.

## 2026-12-11 - Stage 13c part 5 (CAM): V-carve, deburr, V-bit/chamfer tools

- **New:** `kind` vcarve and deburr (`width_mm`); `tool_type` chamfer and v-bit; `cutting_angle_deg` in the tool summary. No new tools (212/250).
- **Fixed:** operations without a depth range (deburr) made `cam_inspect`/`cam_check`/`cam_edit_operation` fail on a missing `FinalDepth`.
- **Tests:** natively 7 CAM tests and MCP gate green on 1.1.4 and 26.3.0; host green.

## 2026-12-11 - Stage 13c part 4 (CAM): edit tool, adaptive profiling

- **New:** `cam_edit_tool_controller` with `diameter_mm` and `flutes` (replacement bit in one undo step); `operation_type` (Clearing/Profiling) for adaptive in `cam_create_operation`/`cam_edit_operation`. No new tools (212/250).
- **Changed:** the hint "bit not editable" is gone; only the type stays unchangeable.
- **Tests:** native gate and MCP gate green on FreeCAD 1.1.4 and 26.3.0; host tests green. `--stage12-only` aborted on request after 12/50 passed gates, full run still to do.

## 2026-12-11 - Stage 13c part 3 (CAM): helix, adaptive, slot (C3)

- **New:** `cam_create_operation`/`cam_edit_operation` `kind` helix, adaptive (clearing only), slot; no new tools (212/250 unchanged). Details in `docs/CAM.md`.
- **Changed:** `kind="adaptive"` is no longer rejected as invalid (tests moved to `vcarve`); step-over for adaptive depends on the property per version (`StepOver` int on 1.1.4, `StepOverPercent` on 26.3.0).
- **Tests:** native gate and MCP gate (`c3` in `stage13e_cam_reference.py`) green on FreeCAD 1.1.4 and 26.3.0; host tests green; `stage13b_cam_job.py` green on both.

## 2026-12-11 - Stage 13e (CAM): reference tasks CA1/CA2 over MCP (partly accepted)

- **Tests:** new gate `tests/stage13e_cam_reference.py` (own GUI, `raw_python=false`, MCP tools only): CA1 (plate 100x60x10, outer contour, pocket, four holes, G-code export, editing with undo/redo, save/reopen) and CA2 (negative cases) exit 0 on FreeCAD 1.1.4 and 26.3.0. Host tests 93/93.
- **New:** CA3 (PartDesign flange) in the gate; green on 1.1.4 and 26.3.0; native CAM tests 4/4 on both.
- **Fixed:** bounding box for arcs (`cam_inspect` toolpath and `cam_analyze_gcode`) ignored axis extrema, circular contours were reported too small.
- **Fixed:** `cam_create_operation` failed with several controllers in the job (FreeCAD `findToolController`: `tc` not set); during creation only the chosen controller is visible, afterwards the list is restored.
- **Open:** `--stage12-only` (only at the end of the implementation, does not concern CAM code; an earlier run was green up to 20/50, then aborted by hibernation), native full run, Linux/WSL2. 13e therefore not marked as completed.

## 2026-12-11 - Stage 13d (CAM): check, G-code export, G-code analysis

- **New:** `cam_check`, `cam_export_gcode` (grbl; absolute path, no-clobber/overwrite, atomic; analysis in the result), `cam_analyze_gcode`. `all,cam` 212 tools, all toolsets 250, default 200.
- **Fixed (during implementation):** export hung in the GUI because of the modal G-code editor of the post-processor (now `--no-show-editor`); operations wrapped by dressups were exported twice (now taken out of the list and restored; 26.3.0 takes over the list when the processor is created).
- **Tests:** native gate and MCP gate green on FreeCAD 1.1.4 and 26.3.0; host 93/93; regression `stage13a/14a/15a`, smoke. Not run: native full suite, `--stage12-only`, Linux. G-code not simulated and not checked on a machine; C33 (simulation) deliberately excluded.

## 2026-12-11 - Stage 13c part 2 (CAM): engrave and dressups

- **New:** `cam_create_operation` kind `engrave`; `cam_add_dressup` (tags, ramp_entry, lead_in_out, dogbone); `cam_inspect` shows dressups and `dressed_by`; `cam_delete` deletes dressups, the base operation takes its wrappers with it. `all,cam` 209 tools, all toolsets 247, default 200.
- **Fixed (during implementation):** dressup constructors differ on 26.3.0 from 1.1.4; ramp entry fails on 26.3.0 without feed (now `precondition_failed`).
- **Tests:** native gate and MCP gate green on FreeCAD 1.1.4 and 26.3.0; host 93/93; regression `stage13a/14a/15a`, smoke. Open: boundary, adaptive/helix/slot (C3), native full suite, `--stage12-only`, Linux.

## 2026-12-10 - Stage 13c part 1 (CAM): operations profile, pocket, face, drilling (dressups/engrave open, not committed)

- **New:** `cam_create_operation` (kind profile/pocket/face/drilling, base faces with type check, depths/step/side/direction/peck), `cam_edit_operation`; `cam_inspect` per operation with toolpath key figures; `cam_delete` deletes operations. `all,cam` 208 tools, all toolsets 246, default 200.
- **Changed:** the warning now reads "Toolpath preview only, not G-code and not machine-checked"; `cam_runtime.stage` = 13c.
- **Tests:** native gate and MCP gate green on FreeCAD 1.1.4 and 26.3.0 (hand values for profile, pocket, face, hole; error cases, edit, undo/redo, reopen, delete); host 93/93; regression `stage13a/14a/15a`, `mcp_smoke --contracts-only`.
- **Open:** engrave, dressups, further operations (C3), native full suite, `--stage12-only`, Linux.

## 2026-12-10 - Stage 13b (CAM): job, stock, tool controller (opt-in toolset `cam`)

- **New:** 6 tools `cam_create_job`, `cam_inspect`, `cam_edit_job`, `cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_delete` (preview/confirmation); module `cam_ops` in `ALLOWED_MODULES`. Default 200 tools, `all,cam` 206, all toolsets 244.
- **Changed:** toolset `cam` in `OPT_IN_TOOLSETS`; `cam_runtime.stage` = 13b. Tool bit (diameter, flutes) can only be set at creation, reason see `docs/CAM.md`.
- **Fixed (during implementation):** additional "Delete" undo step when creating a controller (cause `assignTool=True` and a later bit change); partial models with invalid values (now checked before creation); cylinder stock bounding box.
- **Known:** undo of the job creation leaves `Stock` behind (FreeCAD); delete through `cam_delete`.
- **Tests:** host tests 93/93; native gate and MCP gate `stage13b_cam_job.py` green on FreeCAD 1.1.4 and 26.3.0; regression `stage13a`, `stage15a`, `stage14a_bim`, `mcp_smoke --contracts-only` exit 0. Not run: native full suite, `--stage12-only`, Linux.

## 2026-12-10 - Stage 13a (CAM): runtime probe (not committed)

- **New:** `get_capabilities.cam_runtime` (module, operation modules, post-processors, ToolBit shapes, target post `grbl`, problems); `cam_ops._probe_runtime` (private, lazy). No `cam_` tools, default 200, `bridge_api_version` 0.11.0 (purely additive).
- **Decision:** C2 target controller GRBL (user).
- **Tests:** native gate `tests/cam_native_feasibility.py` (`CAM13A_PASS` on FreeCAD 1.1.4 and 26.3.0: job + profile + GRBL G-code, bounding box = block +/- tool radius, Z 0..16); MCP gate `tests/stage13a_cam_runtime.py` exit 0 on both (1.1.4: 17 operation modules/33 posts; 26.3.0: 21/41); host 90/90; `stage15a` and `mcp_smoke --contracts-only` exit 0. Not run: native full suite, `--stage12-only`, Linux/WSL2.
- **Docs:** `docs/CAM.md` matrix C01/C02 tested, findings (core path the same on both versions, depth behaviour, `grbl` 26.3.0 new); C1 stays open until after 13b/13c.

## 2026-12-10 - Stage 13 (CAM) activated, plan and contract (docs only, not committed)

- **Docs:** new [docs/CAM.md](docs/CAM.md) (limits milling 2.5D, risks, partial stages 13a-13e, matrix C01-C33, reference tasks CA1-CA3, open decisions C1-C6); `AGENTS.md` and `memory.md` switched to CAM activated.
- **Not implemented:** no code, no tools, no tests; all matrix rows `missing`. Open PRs/issues checked: none. Next entry 13a only on order.

## 2026-12-09 - Release 1.3.0 prepared (version, README, release text; not tagged)

- **Changed:** package version 1.3.0 (`pyproject.toml`), README status lines and wheel hints (EN/DE), new text `docs/releases/RELEASE_1.3.0.md`. Bridge API unchanged 0.11.0. Commit/tag/push only on the user's order.

## 2026-12-08 - BOM M1/M2 + extensions: properties, assembly parts list, check/sums/table/JSON (not committed)

Rebuild of the idea from PR 3 by **calebcsimmons** ("Add custom property creation and Assembly BOM CSV tools"); idea, input checking and structure of
`add_properties`, `create_bom` and `export_bom` come from them and are taken over in adapted form (co-author intended in commit/release text).

- **New (6 default tools, 194 -> 200, `core` 69 -> 72):** `add_properties` (typed properties string/bool/integer/float/enumeration, preset `procurement`), `remove_properties`,
  `set_properties_bulk` (1..100 objects, validate-all-then-assign), `assembly_create_bom`, `assembly_get_bom` (structured rows, paging),
  `assembly_export_bom` (CSV: comma/semicolon/tab, utf-8/utf-8-sig, or JSON; no-clobber, atomic).
- **New (opt-in toolset `procurement`, 3 tools):** `procurement_check_bom` (missing required values, M07), `procurement_summarize_bom` (sums/grouping over a numeric column, M09 partly),
  `procurement_bom_to_spreadsheet` (BOM as spreadsheet, M08).
- **Changed:** tool counts 200 (default), 223 (`all,bim`), 212 (`all,fem`), 235 (`all,bim,fem`), 203 (`all,procurement`), 238 (all). **No migration:** `bridge_api_version` stays 0.11.0, purely additive.
  Executor: BOM read paths non-mutating, `bom_name` in the object check; `set_properties` internally moved to common decoding (behaviour unchanged).
- **Fixed:** `assembly_add_component` with an assembly as source failed on 1.1.4 (`AssemblyLink` has no `LinkTransform`); `LinkTransform` is only set if present,
  and `AssemblyLink` counts as a component in `inspect_assembly`/`check_collisions`.
- **Deviation from the PR (finding FreeCAD 1.1.4):** a BOM does not update itself, also not after `recompute_document`; the PR's `export_bom` would have exported outdated values.
  `get_bom`/`export_bom` have `refresh` (default `true`: `touch` + `recompute([bom])`, derived data outside the undo history, because an undo of the refresh transaction left the BOM empty).
  `get_bom` reads the native cells instead of the TSV output (which does not quote). Missing properties appear as a localized placeholder ("N/A"/"Keine Angaben"), texts with `=` are evaluated as a formula.
  Spreadsheet overwriting replaces the object (an emptied sheet stayed empty after undo); with references `dependency_conflict`. Bridge API bump and package version of the PR discarded.
- **Not implemented:** M11 (BOM in TechDraw), XLSX export, mass from density x volume (sums only over an existing numeric column such as `.Mass`); M12 excluded.
- **Tests (FreeCAD 1.1.4, Windows, own GUIs):** host 90/90; native suite **98/98** (+M1/M2/M3 tests); `tests/bom_m1_m2_gate.py` exit 0 (real transport, raw Python off, incl. subassembly and toolset gating);
  `stage14a_bim`, `stage15a`-`15d` each exit 0; `mcp_smoke --contracts-only` exit 0. `mcp_smoke --stage12-only` on the final state **50/50, exit 0** (2026-12-09, about 2 h 50 min, `raw_python=false`; a first run at night was aborted at gate 43 by standby of the computer and repeated completely). **FreeCAD 26.3.0 (Windows, `C:\FreeCAD_26.3`, own GUIs):** native suite **98/98**; `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`-`15d` and `mcp_smoke --contracts-only` each exit 0 (no `--stage12-only` on 26.3.0 on this state). **Linux (Ubuntu 24.04/WSL2, FreeCAD 1.1.4 AppImage, own GUI, state = working tree of 2026-12-09):** native suite **98/98**; `bom_m1_m2_gate`, `stage14a_bim`, `stage15a`-`15d` each exit 0 (no `--stage12-only`, no 26.3.0 on Linux, on the user's decision). Open: native Linux machine, Flatpak, macOS.
- **Docs:** `docs/BOM.md`, `docs/CONTRACTS.md`, `docs/archive/COVERAGE.md` (I03b-I03e), README (EN/DE), AGENTS.md.

## 2026-12-05 - Evidence native suite on Linux (docs, no code)

- **Tests:** native suite (`freecad_integration.py` in an own GUI through `start_bridge.FCMacro`, Linux/WSL2, state `addf268`): **95/95 on FreeCAD 26.3.0** and **95/95 on 1.1.4**. So on Linux all checks kept for Windows (stage 12, 12c, BIM/FEM gates, native suite) are proven for 26.3.0 and 1.1.4.
- **Open:** native Linux machine, Flatpak, macOS.

## 2026-12-05 - Evidence stage 12c on Linux (docs, no code)

- **Tests:** `tests/stage12c_operations.py` (installation/update, process loss, timeout) on Linux (WSL2) with FreeCAD **26.3.0** and **1.1.4**: 3/3 phases passed each (state `addf268`, clone with Git history, old reference host `mcp 1.30.0` in an own venv). A first attempt failed on the test setup (archive without `.git`, reference state `730aa0f` not exportable), not on the code.
- **Open on Linux:** native suite, native Linux machine, Flatpak, macOS.

## 2026-12-05 - Evidence BIM/FEM gates, README state (docs, no code)

- **Tests:** `stage14a_bim` and `stage15a`-`15d` exit 0 on **Windows/FreeCAD 1.1.4**, **Linux (WSL2)/26.3.0** and **Linux/1.1.4** (Windows/26.3.0 before). So the opt-in toolsets `bim` and `fem` are checked on both runtimes and both platforms; state `4982459`.
- **Docs:** README (EN/DE): stage 15 ticked off (stage 12 full run 50/50 on the 15e state on 2026-12-04, FA1-FA3), German README corrected with BIM/FEM toolsets and roadmap, outdated statements "FEM excluded" replaced; Linux table and release text 1.2.1 extended. Not repeated on Linux: stage 12c and native suite.

## 2026-12-05 - Proposal BOM/properties (docs only, not activated)

- **Docs:** `docs/BOM.md` (matrix M01-M12, acceptance criteria M1/M2, toolset decision, open decisions E1-E5) as the basis for the possible takeover of PR 3 (calebcsimmons). No code, no tests; implementation only on order, target 1.3.0.

## 2026-12-05 - Release 1.2.1: Linux checked for FreeCAD 26.3.0 and 1.1.4 (evidence, no code difference to 1.2.0)

- **Changed:** only package version 1.2.1 (server and addon code identical to 1.2.0, bridge API 0.11.0). The tag `v1.2.0` stayed unchanged; 1.2.1 additionally documents the Linux runs.
- **Tests (Ubuntu 24.04 under WSL2, Python 3.12, mcp 2.3.0, own GUI through WSLg, `raw_python=false`):** `mcp_smoke --stage12-only` **50/50 on FreeCAD 1.1.4** and **50/50 on FreeCAD 26.3.0** (state `4982459`). A first 26.3 run failed at gate 8 (A1: `Redo must restore the complete post-edit state`); A1 alone (`--stage8-a1-only`) passed, the repeated full run passed 50/50. This is the known sporadic A1 redo failure (cause still unclear). A very first 26.3 start did not report the bridge (start check expired), the restart worked without problems.
- **Not checked:** native Linux machine, Flatpak, macOS; the 14a/15x gates, 12c and the native suite were not executed again on Linux for 1.2.x.
- **Docs:** README (EN/DE), `docs/releases/RELEASE_1.2.1.md`, `memory.md`, `AGENTS.md` (new rule: check open pull requests and issues before changes/commit/tag/release, occasion PR 3).

## 2026-12-05 - Release 1.2.0: FreeCAD 26.3.0 checked (W4, Windows), 1.1.4 stays the reference runtime

- **New/changed:** FreeCAD 26.3.0 (Py 3.13, OCCT 8) is checked in addition to 1.1.4; `TESTED_PATCH_VERSIONS` and bim `tested_versions` extended by `26.3.0`. Package version 1.2.0 (bridge API unchanged 0.11.0, no contract change, no migration). Linux for 26.3/1.2.0 still open (Linux was only checked for 1.1.2 under WSL2).
- **Fixed (only 26.3 behaviour, behaviour under 1.1.4 unchanged):** revolution `SideType` instead of `Midplane`/`Type`; sketch `solve()` marks the object as changed (`purgeTouched`, revision counter ignores solver write accesses); fillet with a corner point (`fillet`/`create_corner`) and `copy_geometry` without auxiliary geometry; Gmsh call without `param_working_dir` (signature check); Arch level height does not move member and base twice; TechDraw PDF export only with an opened page view, section view centring/sequence and section of section still rejected; unknown joint sub-elements are rejected explicitly (26.3 no longer checks); NaviCube is hidden in the screenshot (only FreeCAD >= 26).
- **Tests:** host 87/87; `mcp_smoke --stage12-only` 50/50 on 26.3.0 and on 1.1.4; native suite 95/95 on both; on 26.3.0 additionally `--contracts-only`, `--stage10b-only`, `stage14a_bim`, `stage15a`-`15d` each exit 0. Test changes: version check accepts 1.1.4 and 26.3.0, fillet/draft/loft assertions adapted for 26.x.
- **Docs:** README (EN/DE), `docs/releases/RELEASE_1.2.0.md`, `memory.md`. Commit/tag: `v1.2.0` (see Git).

## 2026-12-04 - Decision F1: `fem` stays permanently opt-in

- **Changed (decision, no code):** the toolset `fem` does not become default; activation still only through `FREECAD_MCP_TOOLSETS=all,fem`. Default stays 194 tools. Docs: `docs/FEM.md` (F1), `memory.md`.

## 2026-12-04 - Stage 12 full run on the 15e state passed (evidence, no code change)

- **Tests:** `mcp_smoke.py --stage12-only` (own GUI port 9993, timeouts 180 s, `raw_python=false`, default toolset 194 tools): 50/50 gates passed, exit 0, sum of the gate times 6576 s.
- **Note on run time:** a locked Windows session (`LogonUI`) repeatedly blocks the GUI thread of FreeCAD by about 5 s and lengthens runs by a multiple (A1 alone: 238 s locked, 31 s unlocked). Start full runs only with an unlocked computer.
- **Preliminary runs:** run 1 failed sporadically at gate 23 `stage12b_legacy` (image aspect ratio 6.38 against 5.67, tolerance 0.7; single gate passed twice afterwards), run 2 was aborted because of the locked session. The A1 redo flake observed earlier did not occur but is still unclear.
- **Docs:** `memory.md`, `docs/FEM.md`, `AGENTS.md` updated to "stage 12 run passed". Commit: open.

## 2026-12-04 - Stages 15d/15e: FEM check, solver job, results (opt-in toolset `fem`)

- **Addendum:** FA3 (PartDesign flange, gate `stage15d_fem_solve.py`, reaction sum 998.06 N axial) passed; `atexit` cleanup of running ccx processes (tested natively; before, the temp directory stayed locked under Windows after `kill` without `wait`). Gate and native 15d test green again. Not committed.

- **New:** `fem_check`, `fem_solve` (non-blocking ccx job, 600 s watchdog), `fem_solve_status`, `fem_cancel_solve`, `fem_get_results` (peak displacement/von Mises with location, reaction forces, `stale`). Tool count default 194, `all,fem` 206, `all,bim,fem` 229. Gate `tests/stage15d_fem_solve.py`, natively `test_stage15d_fem_solve_native`.
- **Changed (no migration):** `get_capabilities.fem_runtime` stage 15e; `bridge_api_version` stays 0.11.0; FEM jobs have their own management (not `get_job`/`cancel_job`). M41 (result colouring) not implemented.
- **Fixed (during 15d):** the result signature contained the document name -> wrongly `stale` after Save As.
- **Tests (FreeCAD 1.1.4, ccx 2.22):** host 87/87; native suite in an own GUI 95/95; `stage15d_fem_solve.py` exit 0 (FA1 0.26 % deviation against FL^3/(3EI)); gates 15a/15b/15c and `mcp_smoke --contracts-only` exit 0. **Open:** `--stage12-only` on the 15e state, FA3; not committed.

## 2026-12-03 - Stage 15c: FEM Gmsh mesh (opt-in toolset `fem`)

- **New:** `fem_create_mesh` (Gmsh tetrahedra 1st/2nd order, estimate limit 500,000 elements, timeout 600 s, private temp directory) and `fem_mesh_info` (counts, volume comparison, edge ratio); `fem_inspect` reports the mesh. Tool count default 194, `all,fem` 201, `all,bim,fem` 224. Gates `tests/stage15c_fem_mesh.py`, natively `test_stage15c_fem_mesh_native`.
- **Changed (no migration):** `get_capabilities.fem_runtime` stage 15c; `bridge_api_version` stays 0.11.0. The meshing run blocks the GUI thread; fine meshes may need `FREECAD_MCP_GUI_TIMEOUT_SECONDS`.
- **Fixed (during 15c):** the mesh object was not recognized (TypeId `Fem::FemMeshShapeBaseObjectPython`, recognition through the proxy type), hence `mesh_missing` despite an existing mesh.
- **Tests (FreeCAD 1.1.4, gmsh 4.15.0):** host 87/87; native suite in an own GUI 94/94; `stage15c_fem_mesh.py`, `stage15a_fem_runtime.py`, `stage15b_fem_setup.py` each exit 0; `mcp_smoke --contracts-only` exit 0. **Open:** `--stage12-only` not run on the 15c state (last run on 15b not green, A1 redo flake); 15d-15e not begun. Not committed.

## 2026-12-03 - Stage 15b: FEM analysis, material, constraints (opt-in toolset `fem`)

- **New:** 5 tools only with `FREECAD_MCP_TOOLSETS=all,fem`: `fem_create_analysis`, `fem_set_material` (preset steel/aluminium or E/nu/density), `fem_add_constraint` (fixed, force, pressure, gravity; faces/direction as revision-checked selection), `fem_edit_constraint`, `fem_inspect` (with setup warnings). Addon `fem_ops.py`; gates `tests/stage15b_fem_setup.py`, natively `test_stage15b_fem_analysis_setup_native`. Tool count default 194 (unchanged), `all,fem` 199, `all,bim,fem` 222.
- **Changed (no migration):** `OPT_IN_TOOLSETS` by `fem`; `get_capabilities.fem_runtime` reports stage 15b and `operations`; `bridge_api_version` stays 0.11.0 (purely additive, opt-in). Analysis membership does not count as a dependency on deletion (`_is_bim_container_of`). Decisions F1-F3 fixed (see docs/FEM.md).
- **Fixed (during 15b):** self weight was not recognized (`Fem::ConstraintPython`, proxy type), a second self weight was possible; material values with float noise (7850.000000000001).
- **Tests (FreeCAD 1.1.4):** host 87/87; native suite in an own GUI 93/93; MCP gate `stage15b_fem_setup.py` exit 0; `stage15a_fem_runtime.py` exit 0; `mcp_smoke --contracts-only` exit 0. **Not passed:** full `--stage12-only` run (pass 1 ok, pass 2 gate 33 A1 `Redo must restore the complete post-edit state`, gates 34-50 not run; A1 alone passes; the same sporadic error had already occurred once before 15b). 15c-15e not begun.

## 2026-12-03 - Stage 15a: FEM runtime probe accepted (live gate)

- **New:** `tests/stage15a_fem_runtime.py` (MCP live gate on an own isolated GUI, port 9989 changeable with `--port`).
- **Tests (state main `ba6341d`, FreeCAD 1.1.4, ccx 2.22, gmsh 4.15.0):** host 84/84; native `fem_native_feasibility.py` `FEM15A_PASS` (0.19113 vs. 0.19048 mm, 0.34 %); live gate exit 0: default 194 tools without `fem_` tool, `raw_python_enabled=false`, `get_capabilities.fem_runtime` usable, no problems.
- **Not run separately:** `--stage12-only` on `ba6341d` (50/50 is on the BIM state `a6ba008`, contains the 15a code).
- **Docs:** `docs/FEM.md` evidence status, F4 done; 15b-15e not begun. No commit, no push.

## 2026-12-03 - Stage 14e: BIM final acceptance (core 14a-14e)

- **Checked on state 406d80f (FreeCAD 1.1.4, IfcOpenShell 0.8.4, mcp 2.x):** host tests 84/84; native full suite 92/92 OK (187.8 s); `mcp_smoke --contracts-only` success, 194 tools in default; MCP gate `stage14a_bim.py` (217 tools with `all,bim`) exit 0; `--stage12-only` 50/50 (see the entry before).
- **Acceptance criteria BIM.md:** without `execute_python`/`raw_python=false` over the real MCP transport, error cases, undo/redo, reopen, foreign-document isolation, batch rollback, toolset gating, IFC4 export/inspection/import (import geometric only, loss list documented), default 194 unchanged.
- **Not in scope (14x, not accepted):** B16 railing/fence, B17 curtain wall/panel/frame, B18 equipment, B19 specialist components.
- **Open/known:** A1 redo failure (gate 8) from an earlier full run not reproduced; on this computer `mesh`/`core` need the timeout overrides (180 s).

## 2026-12-03 - Stage 12 full run on state 14d (a6ba008): 50/50 passed

- `--stage12-only` (FreeCAD 1.1.4, own GUI port 9989, free Python execution off, `FREECAD_MCP_TIMEOUT_SECONDS=180`, `FREECAD_MCP_GUI_TIMEOUT_SECONDS=180`): report `success: true`, 50/50 gates in 131.5 min, no errors/tracebacks in the log.
- The gate 8 failure (A1, "Redo must restore the complete post-edit state") from the first run did not occur again; cause stays unclear (probably sporadic/load-dependent), record it here if it recurs.
- Note: without the timeout overrides `mesh` and `core` fail on this computer at the fixed 30 s (see the entry before).

## 2026-12-03 - Stage 12 single gates 22-25 passed on state 14d; GUI timeout configurable

- **New:** `FREECAD_MCP_GUI_TIMEOUT_SECONDS` (environment of the FreeCAD GUI process, 1..3600 s, default 30 s unchanged, invalid = 30) for the waiting limit of synchronous GUI calls (`gui_executor.py`). Bridge API version unchanged (0.11.0).
- **Cause of the gate failures 22/core:** on this computer `mesh_to_shape` and a synchronous `execute_batch` with 100 `part_box` take longer than the fixed 30 s (transport and GUI limit); no functional error.
- **Tests:** single gates with `FREECAD_MCP_TIMEOUT_SECONDS=180` (core additionally `FREECAD_MCP_GUI_TIMEOUT_SECONDS=180`), 2 passes each, own GUI: `stage12b_mesh` PASS (736 calls, 43.9 min), `stage12b_legacy` PASS (16.1 min, without override), `stage12b_techdraw` PASS (663 calls, 51.9 min), `stage12b_core` PASS (25.2 min). Without override mesh and core failed with `transport_error`/`execution_timeout` (30 s). Host tests 84/84.
- **Open:** a continuous `--stage12-only` run (50/50) on state 14d has not passed; gate 8 failure (A1, redo) from run 1 not reproduced, cause unclear. Pass 2 of gates 1-21 not repeated individually.

## 2026-12-03 - Stage 12 full run on state 14d: NOT passed (transport timeout)

- Run 1 (`--stage12-only`, FreeCAD 1.1.4, own GUI): gates 1-7 passed, gate 8 (A1) failed with "Redo must restore the complete post-edit state"; A1 alone (`--stage8-a1-only`) passed right afterwards (exit 0, 3.4 min).
- Run 2: gates 1-21 passed (incl. A1, 87.7 min until the abort), gate 22 (`stage12b_mesh`) aborted with `transport_error timed out` at `mesh_to_shape`; gates 22-50 not run. The same timeout signature had occurred earlier on `main` too (not caused by BIM); the single gate mesh passed before (exit 0).
- So the full 50/50 run on this state is **open**; no stage completion. Next step: single gates from 22 or repetition of the full run.

## 2026-12-03 - Stage 14d: IFC4 export, inspection and NativeIFC import (opt-in toolset `bim`)

- **New** (217 tools with `all,bim`, only `bim`: 92, default 194): `bim_export_ifc` (B40: native exporter, IFC4 forced and checked, staged + atomic, no-clobber unless `overwrite=true`; reads the file back through IfcOpenShell: entities per type, structure Project/Building/Storey, volume per element against the model, `verified`); `bim_inspect_ifc` (B41: IfcOpenShell only, no document needed; defective file -> `invalid_ifc`); `bim_import_ifc` (B42: NativeIFC, E3 spike passed; one geometric IFC project object, volume compared with IFC, loss list in the result). B43 round trip: export -> inspect -> import, volume within 0.5 %.
- **Finding (measured):** `nativeifc.ifc_import.insert` opens a modal option dialog in the GUI and blocks the session; the bridge calls it with `silent=True`, explicit options and `singledoc=False` (no document lock). The legacy importer stays defective on 1.1.4 and is not used. The IFC unit of the export file is METRE, geometry is evaluated in mm^3.
- **Changed:** GuiExecutor handles `bim_ops.inspect_ifc` without a document requirement and `export_ifc` like a reading call (transaction conflict check); capabilities stage `14d`, block `ifc`.
- **Tests:** host 84/84; natively `test_stage14d` (export/inspect/import/error cases/no-clobber/no staging remains); MCP gate `tests/stage14a_bim.py` exit 0 (217 tools, BA3 against the BA1 building, 13 IFC elements). Full native suite 92/92 OK (1044 s). Full stage 12 run on this state: open.

## 2026-12-03 - Stage 14c-4: section view, grid cell sizes, schedule filter (opt-in toolset `bim`)

- **New** (214 tools with `all,bim`, only `bim`: 89, default 194): `bim_create_section_view` (B32: native `TechDraw::DrawViewArch` of a section plane on a TechDraw page; gives `path_count`/`extent_mm`, empty view -> `invalid_geometry`; rendered only in the GUI session); `bim_create_grid` with `row_sizes`/`column_sizes` (sum must equal height/width; line positions `x_lines_mm`/`y_lines_mm` reported, rows run from top to -Y); schedule row filters `ifc_type` and `material`.
- **Documented limits:** corner/spiral stairs not available natively, non-convex spaces are solid snapshots, no IFC property columns in the schedule.
- **Tests:** host 83/83; natively `test_stage14*` 7/7 (FreeCAD 1.1.4, own instance); MCP gate `tests/stage14a_bim.py` exit 0 (214 tools, section view on a real page). Full stage 12 run on this state still open.

## 2026-12-03 - Stage 14c-3: level edit and non-convex spaces (opt-in toolset `bim`)

- **New:** `bim_edit_element` now also edits levels (`elevation`, `height`). Measured: the elevation follows the level placement (z); members already contained move along in global coordinates; undo/redo restore both. `bim_create_space` accepts non-convex wall rings (e.g. an L shape): the outline is made from the wall base lines; Arch cuts spaces with the infinite planes of the boundary faces, which is only right for convex shapes, therefore a non-convex space is created as a solid (outline minus walls) and reported with the warning "snapshot, not parametric"; convex spaces stay parametric.
- **Changed:** the ring check now detects open wall rings already from non-closed base lines (`invalid_geometry`).
- **Finding (measured):** L ring (centre line 18e6 mm^2, wall thickness 200) -> space 16.05e6 mm^2: wall ends lie on the centre line, the square at the re-entrant corner belongs to the space (formula 18e6 - 20000*100 + 5*100^2).
- **Tests:** host 83/83; natively `test_stage14*` (7 tests: 14a/14b/14c); MCP gate `tests/stage14a_bim.py` exit 0 (213 tools); stage 12 single gates mesh, core, legacy, techdraw exit 0 (techdraw 51.9 min; the earlier exit 143 was the 40 min limit of the helper script, not an error).

## 2026-12-03 - Stage 14c-2: spaces, schedule, section plane, delete preview (opt-in toolset `bim`)

- **New** (only with `FREECAD_MCP_TOOLSETS=all,bim`; 213 tools, default 194): `bim_create_space` (B20: from a closed wall ring (inner faces) or a closed solid; area reported; open spaces -> `invalid_geometry`, rolled back), `bim_create_schedule` (B31: native Arch schedule as a spreadsheet, rows count/volume/length/area, checked against B30 quantities), `bim_create_section_plane` (B32: section plane xy/xz/yz with cut regions per element); all also as batch steps. `options.bim.stage` = "14c-2".
- **Changed (B24):** `preview_delete`/`delete_objects` no longer count BIM containers (Project/Site/Building/Level) as dependencies: deleting a wall deletes neither level/building nor siblings; an explicitly named container still takes its members with it. The base line generated by `bim_create_wall` is deleted with the wall if only this wall uses it. Dependants (windows/doors, space, section plane) still appear in the preview. (Before: deleting a wall would have taken the whole building through the level container.)
- **Findings (measured):** an Arch space needs a solid base or boundary faces; a rectangle face as base gives area 0. Four walls (centre line 6000x4000, t=200) -> interior 5800x3800 = 22.04 m^2. An open ring is detected because the space reaches the outer extent of the walls. Native schedule values `Shape.Volume`/`Length`/`Area` (not `Volume`); values rounded to 2 decimals; cut yz at x=3000 through a wall ring: two walls, each 200 wide, 2800 high.
- **Tests:** host 83/83; natively `test_stage14c2` passed; MCP gate `tests/stage14a_bim.py` exit 0 (213 tools); full native suite 91/91 in 63 s (FreeCAD 1.1.4, own GUI).
- **Open:** spaces only convex/wall ring, TechDraw view directly from the section plane, schedule filters/IFC properties as columns.

## 2026-12-03 - Stage 14b-3: rest of 14b (roof per edge, U stairs, axis system, grid)

- **New** (opt-in toolset `bim`; 210 tools with `all,bim`, default 194): `bim_create_roof` with `edges` (per edge `{angle, run}`, 90 degrees = gable edge); `bim_create_stairs` with `flight` (Straight/HalfTurnLeft/HalfTurnRight) and `landing` ("At center"); new `bim_create_axis_system` (B03) and `bim_create_grid` (B03); all also as batch steps.
- **Changed (migration):** bridge function `create_roof(doc_name, base, thickness, angle=None, run=None, edges=None, ...)`: `thickness` now stands before `angle`/`run`, tool `bim_create_roof` accordingly (adapt positional calls; keyword/MCP calls unchanged). The batch check `edges` (fillet edge list) now applies only to non-BIM operations.
- **Findings (measured):** mixed edge pitch 30/45 degrees: rise = max of the edges (1500); gable edge: Arch `Heights` 0. Stairs with a half landing: tread 200 mm (Arch default), a half turn needs `landing "At center"` (otherwise Arch ignores the turn), `At each corner` has no effect and is rejected; U stairs 4000x1000: x -200..2400, y -1000..1000. Arch grid: `Rows/Columns` + Width/Height; bounding box = Width x Height.
- **Tests:** host 83/83; natively `test_stage14b*` (3 tests); MCP gate `tests/stage14a_bim.py` exit 0 (210 tools).
- **Open:** spiral/landing stairs with corner landings, grid subdivisions.

## 2026-12-03 - Stage 14c-1: editing, IFC, material, quantities (opt-in toolset `bim`)

- **New** (only with `FREECAD_MCP_TOOLSETS=all,bim`; 208 tools, default 194): `bim_edit_element` (B11: wall width/height/align/base points, structure length/width/height; volume before/after), `bim_set_ifc` (B22: IfcType with the selection list in the error, set/read/remove IFC properties), `bim_set_material` (B21: single material reused by label, colour/density, wall layers), `bim_quantities` (B30: per element and totals per kind, wall volume net, length/side area); `bim_edit_element`/`bim_set_ifc`/`bim_set_material` also as batch steps. `options.bim.stage` = "14c-1". Partial stage 14c-2 (B20 space, B31 schedule, B32 section plane, B24 delete preview) open.
- **Finding (measured):** an Arch MultiMaterial with layer sum != wall width silently overwrites the wall width (200 -> 250); therefore `bim_set_material` demands sum == width (otherwise `invalid_arguments`). With layers the wall consists of one solid per layer, total volume unchanged. IFC properties: key `name;;pset`, value `type;;value`.
- **Tests:** host 83/83; natively `test_stage14*` 5/5; MCP gate `tests/stage14a_bim.py` exit 0 (194 default / 208 with `all,bim`). Full native suite and stage 12 gates not run again on this state.

## 2026-12-03 - Stage 14b-2: roof, stairs, axes (opt-in toolset `bim`)

- **New** (only with `FREECAD_MCP_TOOLSETS=all,bim`; 204 tools, default 194): `bim_create_roof` (B14: closed wire, pitch/run/thickness; open/multiple profiles -> `invalid_arguments`, rise = run*tan(angle) reported), `bim_create_stairs` (B15: straight flight, riser height/tread/Blondel reported, comparison with the level height), `bim_create_axes` (B03: absolute positions -> incremental Arch `Distances`, global end points of the lines, direction x/y); all also as batch steps (`base` as `$ref`; batch now accepts int parameters). `options.bim.stage` = "14b-2".
- **Findings (measured, FreeCAD 1.1.4):** roof bbox height = rise + thickness/cos(angle); stairs: tread = length/(steps-1), riser = height/steps, the flight extends towards -Y, top edge at height-riser; axis `Distances` are incremental (first = offset), axes carry no `IfcType` (kind `axis`).
- **Tests:** host 83/83 (new forward/validation test); natively `test_stage14*` 4/4; MCP gate `tests/stage14a_bim.py` exit 0 (194 default / 204 with `all,bim`). Full native suite and stage 12 gates not run again on this state (see 14b-1 on the stage 12 timeouts).
- **Open:** axis system/grid (`makeAxisSystem`/`makeGrid`), roof with single edge pitches, stairs with landings/spiral.

## 2026-12-03 - Stage 14b-1: structural elements, windows/doors, hosting (opt-in toolset `bim`)

- **New** (only with `FREECAD_MCP_TOOLSETS=all,bim`, default stays 194 tools): `bim_create_structure_element` (B13: column/beam/slab), `bim_create_opening` (B12: window/door presets in straight wall segments, void volume checked), `bim_set_hosting` (B23); all also as batch steps (`host`/`level` as `$ref`). `options.bim.stage` = "14b-1".
- **Tests (FreeCAD 1.1.4, own GUIs):** host 82/82; native suite 87/87; MCP gate `tests/stage14a_bim.py` exit 0 (194 default / 201 with `all,bim`).
- **Stage 12 (open, not caused by BIM):** partial gates on the state: `stage12b_legacy` passed; `stage12b_mesh` (`mesh_to_shape`), `stage12b_core` fail with `transport_error: timed out`, `stage12b_techdraw` ran into the 1500 s limit. `stage12b_core` fails identically on `main` (7277d21, without BIM) -> environment/run-time problem (native suite also about 6x slower than earlier), cause unclear; stage 12 full run on this state NOT passed/verified.

## 2026-12-02 - Stage 14a rest: B02 `bim_set_containment` and BIM batch (opt-in toolset `bim`)

**New**: `bim_set_containment` (move an object into a Level/Building/Site/Project or release it; kind and cycles checked beforehand, a generated wall base moves along, a no-op gives a warning). `execute_batch`/`start_batch_job` allow `bim_create_structure`, `bim_create_wall`, `bim_set_containment` (bridge allowlist; in the host schema only with toolset `bim`), `{"$ref": ...}` also for `parent`, `container`, `spec.level` and `spec.base.name`. Tool count: 194 default, 198 with `all,bim`.
**Tests**: host 82/82; natively `test_stage14a_bim_containment_and_batch_native` and `test_stage14a_bim_native` 2/2 (FreeCAD 1.1.4, own GUI); MCP gate `tests/stage14a_bim.py` passed (B02 incl. undo/redo, batch atomic with `$ref`, atomic rollback `rolled_back`/`failed`, non-atomic over two documents `partial` without effect in the foreign document, preview). **Open**: `--stage12-only` run on this state (see memory.md).

## 2026-12-02 - Stage 14a (BIM): structure, wall, inspect (opt-in toolset `bim`)

**New**: `freecad_addon/freecad_ai_bridge/bim_ops.py` (lazy `import Arch`) and tools `bim_create_structure` (Project/Site/Building/Level with parent check, level elevation/height), `bim_create_wall` (base: points, edge-path object or solid; width/height/alignment Left/Center/Right; optional level), `bim_inspect` (limited hierarchy or one Arch object: type, IfcType, level/building, host, material, quantities). `get_capabilities` reports `options.bim` (Arch/IfcOpenShell version) and `host_toolsets`.
**Changed (migration, E1)**: new generic opt-in toolset concept in `schema.py` (`OPT_IN_TOOLSETS`, `DEFAULT_TOOLSETS`): `all`/default stays 194 tools, `bim` only with `FREECAD_MCP_TOOLSETS=all,bim` (197 tools). No previous input changed. Bridge API stays 0.11.0 (additive operations).
**Findings**: level placement does not move members (coordinates global in the document); alignment Left of a +X base lies at -Y; errors in mutations report `state=rolled_back`.
**Tests**: host 80/80 (incl. toolset gating by subprocess); native suite FreeCAD 1.1.4 own GUI **85/85** (new `test_stage14a_bim_native`); MCP gate `tests/stage14a_bim.py` (own GUI port 9987, raw_python=false) passed: default 194/without bim, `all,bim` 197, BA1 subset (4 walls 6000x4000, V against target), error cases, edit height/width, undo/redo, foreign document, reopen + second change. **Open**: `--stage12-only` not run again; batch rollback with two documents for `bim_create_wall`; B02 (`bim_set_containment`); not committed.

## 2026-12-02 - Stage 15a (FEM) contract and runtime probe (partial; commit/tag open)

- **New:** `docs/FEM.md` (matrix, reference tasks, limits: linear static only, CalculiX + Gmsh, opt-in toolset `fem`, no strength promise). `get_capabilities` reports `fem_runtime` (FEM module, ccx/gmsh path and version, problems). No new tools, tool count unchanged.
- **Finding:** `ConstraintForce.Force` without unit = mN (1000 times too small); always pass forces as a Quantity. ccx exit code 0 also on `*ERROR`.
- **Tests:** `tests/fem_native_feasibility.py` natively on FreeCAD 1.1.4: cantilever 0.19113 mm vs. 0.19048 mm (0.34 %), `FEM15A_PASS`. Host tests 78/78.
- **Open:** live/MCP gate, `--stage12-only`, addon reinstallation; 15b-15e not begun.

## 2026-12-02 - Stage 14 (BIM/Arch) activated: coverage matrix and acceptance contract (docs only, nothing implemented)

**Docs**: new [docs/BIM.md](docs/BIM.md) (matrix B01-B43, reference tasks BA1-BA3, acceptance criteria, decisions E1-E4 for confirmation). No code, tool or contract change; tool count 194 unchanged.
**Tests (state probe, headless `freecadcmd` 1.1.4, separate process, throwaway documents)**: `Arch` with 38 `make*` functions, IfcOpenShell 0.8.4; wall 4000x200x2800 -> V=2.24e9 mm^3 exact; IFC4 export 2520 bytes (IfcProject/Building/BuildingStorey/Wall); **legacy IFC import defective also under 1.1.4** (`'Settings' object has no attribute 'USE_BREP_DATA'`); NativeIFC import path unchecked. Open: user confirmation E1-E4, then 14a.

## 2026-11-27 - README: clones badge

**New**: `scripts/collect_traffic.py` writes `badge-clones.json` (shields.io endpoint, sum of the collected clones) into the branch `traffic-data`; README.md/README.de.md show the badge `clones`. **Tests**: script syntax checked; workflow run and badge display on GitHub still open (start the workflow once by hand).

## 2026-11-27 - README: badges for release, downloads and licence

**Docs**: README.md and README.de.md extended by shields.io badges (release, downloads, MIT licence). Documentation only, no code or contract change; display on GitHub not yet checked (the repository must be public, downloads/release need a GitHub release).

## 2026-11-22 - Release 1.1.2 prepared: open Linux points clarified, Windows counter-check, README Linux

- **Version:** package 1.1.2 (`pyproject.toml`; server/addon code unchanged, addon hash `5e70b47e7bc971af`, bridge 0.11.0). Wheel + sdist built in `%TEMP%/w7dist` (`twine check` PASSED; clean venv: `doctor` reports 1.1.2, mcp 2.3.0), `SHA256SUMS.txt` there. Not in the repository, not tagged/pushed/uploaded.
- **Tests Linux (WSL2 Ubuntu 24.04, FreeCAD 1.1.4 AppImage):** `stage12c_operations.py --phase all` 3/3 phases (110 s); `--stage10a-only --stage10a-render` exit 0; headless on Xvfb (`DISPLAY=:99`, software GL): contracts, 4a, 6, 9, 10a-render, 11a, 11bc each exit 0.
- **Tests Windows (isolated GUI port 9990, TEMP config):** `--stage12-only` with the changed tests **50/50**, exit 0, 194 tools, raw_python=false, 104 min (report `%TEMP%/freecad-stage12-mcp-6h5zl3vi/report.json`, SHA-256 efbed8ffcf4b9745); `stage12c_operations.py --phase all` 3/3 phases (234 s).
- **Fixed (tests only, `tests/stage12c_operations.py`):** (1) the test wheel did not contain `README.md` (referenced by `pyproject.toml` since 1.1.1) -> install phase aborted; (2) old reference host needs `mcp<2` (`FREECAD_12C_OLD_PYTHON`, not runnable before under mcp 2.x); rollback step U5 uses the already updated host (no old Python); (3) portable: `FREECAD_TEST_EXE`, Linux mod path, end the process group instead of the single PID.
- **Finding headless:** Qt `offscreen` unsuitable (no OpenGL context -> 3D view/screenshots), `AppRun` forces `QT_QPA_PLATFORM=xcb`; Xvfb works. Without sudo, Xvfb had to be unpacked from `.deb` and the `xkbcomp` path patched on a copy (local only, not part of the project).
- **Docs:** README EN/DE: Windows/Linux badges top right, new section "Linux" (AppImage, headless, tests, solver difference), corrected Linux paths (`~/.local/share/FreeCAD/v1-1/Mod`); `docs/releases/RELEASE_1.1.2.md` (release description, asset list).
- **Open:** native Linux machine (only WSL2 tested), Flatpak, distribution packages and macOS explicitly not checked/promised; one-off non-reproducible `transaction_conflict` (see entry below); tag/push/PyPI and GitHub upload by the user; `doctor` reports that the regular user installation of the addon (`%APPDATA%`) differs from the packaged addon (not changed).

## 2026-11-21 - Linux: `--stage12-only` 50/50 (WSL2 Ubuntu-24.04, FreeCAD 1.1.4 AppImage); test portability

- **Result:** `--stage12-only` under Linux **passed**: 50/50 gates (2 passes x 25), exit 0, success=true, 194 tools, raw_python=false, bridge 0.11.0, FreeCAD 1.1.4 (AppImage, Git 4fd3bf320), Python 3.12.3, mcp 2.3.0, port 9875, run time 1 h 02 min (19:43-20:45), report `/tmp/freecad-stage12-mcp-rv6m1w5g/report.json` in WSL (SHA-256 ae8f51209f3d9c40). Replaces the partial finding of 2026-11-20 (assembly abort).
- **Fixed (tests only, `tests/mcp_smoke.py`):** (1) stage 3 `file_write_failed`: Windows file lock (`ctypes.WinDLL`) only under Windows; POSIX sets file 0444/folder 0555 (not as root). (2) `stage12b_assembly`, `offset2_rotation=[90,0,0]`: the test expected a fixed +90 deg/`[15,5,0]`.
  **Cause:** exactly +-90 deg is a tie of the native assembly solver between two mirrored valid solutions (+90: `[15,5,0]`, -90: `[5,5,0]`); rounding decides the winner (Windows +90, Linux -90). Verified in isolation: the face coordinate systems of the boxes are identical on Linux/Windows; for 30/60/85/89.9/90.1/95/120/150/-30 deg both platforms deliver identical poses. The check now accepts both branches (rotation +-90 deg about Z with the matching position); geometry not relaxed. Windows run of the assembly gate afterwards exit 0 (isolated GUI port 9990, TEMP config).
- **Behaviour (solver, no bridge code changed):** after offset rotations the solver can end up, depending on platform/previous state, on the flipped orientation branch (e.g. reset to `[10,10,0]`/180 deg Z on Windows). Known in the test comment; not classed as a bridge bug.
- **Unclear:** a one-off abort in an early run (gate 41, `stage12b_sketcher`, pass 2: `transaction_conflict`/"open transaction owned by another caller" at the first `undo`) could not be reproduced (5/5 sketcher runs green, also directly after the mesh gate; rerun 50/50). Possible cause: intervention in the visible FreeCAD GUI during the run (unproven).
- **Further Linux tests (2026-11-20/21):** `doctor` OK; `install-addon` without `--target` OK; host 78/78; gates contracts/3/4a/5/6/7/8/9/10a-basic/11a/11bc each exit 0. Prerequisite `pymupdf==1.28.2` in the venv (gate `techdraw_pages`).
- **Open:** 12c operations, `--stage10a-render`, Flatpak/system package, macOS, headless (Xvfb); README Linux section. (Stage 3 portability already in f3d7fd1.)

## 2026-11-21 - Dependency audit and lock file with hashes

- **Audit:** `pip-audit` (isolated temp venv, OSV/PyPI) over the 47 packages of the `.venv`: 9 packages with known vulnerabilities (pyjwt, setuptools, starlette, cryptography, python-multipart, pip, anyio, certifi, pydantic-settings). No malware report (`pip-audit` only detects known cases).
- **Updated (local `.venv` only, `pyproject.toml` unchanged):** pyjwt 2.15.1, starlette 1.7.0, cryptography 50.0.2, python-multipart 0.0.32, anyio 4.16.0, certifi 2026.11.20, pydantic-settings 2.15.0, setuptools 84.2.1, pip 26.3. Repeated audit: no known vulnerabilities; `pip check` clean.
- **Checked:** `httpx2`/`httpcore2` (dependency of mcp 2.3.0) come from `pydantic/httpx2` (Tom Christie, BSD-3), PyPI installation, no `.pth`, only normal socket use in the code (sample, no full review).
- **New:** `requirements.lock` (uv, `--universal --generate-hashes`, Python >= 3.10, 49 packages). Audit of the lock file without findings; a fresh venv through `pip install --require-hashes -r requirements.lock` passed `test_tool_contracts.py` (34).
- **Tests:** host tests in the updated `.venv`: tool_contracts 34, batch 8, cli 10, connection_security 12, gui_executor 12 each OK. MCP gates against an own isolated GUI (FreeCAD 1.1.4, port 9981, config in TEMP): `--contracts-only`, `--stage3-only`, `--stage4a-only`, `--stage5-only`, `--stage6-only`, `--stage7-only` each exit 0; `--stage12-security-only` exit 0, 2/2 gates (`success=true`, report `%TEMP%/freecad-stage12-mcp-n0b4y6we/report.json`).
- **Deliberately not run:** full `--stage12-only` (the selection is enough for a pure package update; the stage 12 approval still applies to the old package versions, not proven again).
- **Docs:** README section on the lock file. No code changed.

## 2026-11-20 - Linux run (WSL2 Ubuntu-24.04, FreeCAD 1.1.4 AppImage) - partial evidence

- **Environment:** WSL2 `Ubuntu-24.04` (kernel 6.18.58.1, WSLg display, no sudo/Xvfb needed), FreeCAD 1.1.4 AppImage unpacked (`--appimage-extract`, no FUSE), venv with mcp 2.3.0, package 1.1.1 from a copy of the repository (`~/repo`). No repository change to the code.
- **Tests (all under Linux, GUI instance port 9875):** `getUserAppDataDir()` = `~/.local/share/FreeCAD/v1-1/` (confirms the CLI assumption); `freecad-mcp install-addon` without `--target` installs there (hash verified); `doctor` completely OK (bridge 0.11.0, raw_python off);
  host tests 78/78 (cli 10, batch 8, connection 12, gui_executor 12, tool_contracts 34, techdraw 2); MCP gates `--contracts-only`, `--stage4a`, `5`, `6`, `7`, `8`, `9`, `10a-basic`, `11a`, `11bc` each success=true (194 tools).
- **Changed (test only):** `tests/mcp_smoke.py` stage 3 `file_write_failed` check portable: Windows unchanged (`ctypes.WinDLL` file lock), POSIX sets file 0444 and folder 0555 (not as root). Afterwards `--stage3-only` under Linux success=true. (Windows run of the changed test not repeated.)
- **`--stage12-only` under Linux: NOT passed.** Pass 1: gates 1-19 passed (normal_mode ... stage12b_part), gate 20 `stage12b_assembly` fails reproducibly (3/3 fresh GUIs) at `offset2_rotation=[90,0,0]` (mcp_smoke.py ~6896): actual position `[5,5,0]`, rotation -90 deg about Z; expected `[15,5,0]`, +90 deg. Cause not finally clarified: valid mirrored solution of the fixed joint (other orientation branch of the native solver, mentioned as known in the test comment); on Windows 1.1.4 the same gate 50/50 green. Test not weakened.
- **12b gates individually on a fresh GUI (Linux), each exit 0:** draft (316 s), mesh (199 s), legacy (65 s), techdraw (194 s), core (92 s). The complete `--stage12-only` (2 passes) was not run to the end because of the assembly abort.
- **Note:** `pymupdf==1.28.2` is needed for the gate `techdraw_pages` (without it: ModuleNotFoundError).
- **Open:** cause of the assembly branch (solver difference Linux/Windows or a real weakness), then `--stage12-only` complete; `--stage10a-render`, 12c operations, 8-a1/a2/a3, audit not run. Not checked: Flatpak/system package, macOS, headless (Xvfb).

## 2026-11-20 - Linux feasibility analysis and CLI default paths Linux/macOS (static, without a Linux run)

- **Result:** Linux run **not checked** (WSL2 `Ubuntu-24.04` does not start: HCS_E_HYPERV_NOT_INSTALLED; Docker daemon not active). The statements below come from static analysis and sources, not from a Linux test.
- **Changed (host CLI only, no tool schema/bridge change):** `cli.default_mod_dir()` gives a default Mod folder under Linux/macOS only if exactly one candidate folder `.../FreeCAD/v1-1` already exists
  (`FREECAD_USER_DATA/Mod`, `$XDG_DATA_HOME|~/.local/share`, Flatpak `~/.var/app/org.freecad.FreeCAD/data`, macOS `~/Library/Application Support`); otherwise `--target` stays required. Windows unchanged.
  The Linux/macOS paths are derived from FreeCAD's `ApplicationDirectories.cpp` (main) and XDG rules, **not** verified on those systems; the wiki pages were not readable.
- **Tests:** host 76/76 OK (`test_cli` +2: POSIX paths with patched `sys.platform`/HOME, process detection through a `ps` dummy; `test_tool_contracts`, `test_batch`, `test_connection_security`, `test_gui_executor`).
- **Findings (analysis only):** the addon uses `FreeCAD.getUserAppDataDir()`/`getResourceDir()`, a Qt QTimer executor, XML-RPC on loopback, `saveImage` (needs a running GUI; headless only with Xvfb) - no Windows APIs. Windows-specific only in tests/operation: `tests/mcp_smoke.py` (`ctypes.WinDLL`, about line 340), `tests/stage12c_operations.py` (`C:\Program Files\FreeCAD 1.1\bin\FreeCAD.exe`, `%APPDATA%`), scripts `.venv\Scripts`.

## 2026-11-20 - Release v1.1.1: flange shaft GIF and PyPI metadata

- **New:** `docs/media/flange-shaft.gif` (184 KB): detailed flange shaft through MCP tools (profile, revolution, fillets/chamfers by geometry selection, groove, keyway, countersunk hole + polar pattern, colour, four views); embedded in README EN/DE.
  Model on an own GUI (FreeCAD 1.1.4, port 9951, without free Python execution): volume 68,518 mm³; hole deduction 355 mm³ each matches the calculation.
- **Changed:** `readme = "README.md"` in `pyproject.toml` (PyPI description; Twine warning fixed); package version 1.1.0 -> 1.1.1. No code, schema or bridge change (bridge API 0.11.0, 194 tools).
  Tag v1.1.0 stayed unchanged (already pushed); v1.1.1 is the state with GIF and metadata.
- **Tests:** host `tests.test_cli` OK; sdist+wheel built in TEMP, `twine check` without warning.
- **Open:** PyPI upload by the user. GIFs show on PyPI only with absolute URLs (relative paths in the README).

## 2026-11-20 - W6: one-line installation (`freecad-mcp` CLI) and README GIFs (version 1.1.0, not tagged)

- **New:** `src/freecad_mcp/cli.py`, console script `freecad-mcp` (now `freecad_mcp.cli:main`): without arguments (or `serve`) the stdio server starts unchanged;
  `install-addon` (`--target` = Mod folder, default Windows `%APPDATA%\FreeCAD\v1-1\Mod`, `--dry-run`, `--force`; replaces an old copy, reports SHA-256 old/new, checks the copy,
  warns if FreeCAD is running), `doctor` (package/mcp/bridge API, hash shipped vs. installed vs. loaded, bridge connection, FreeCAD version, raw Python flag; `--json`),
  `print-config` (`--uvx`, `--exe`). Hash identical to `get_capabilities.bridge_install`.
- **Changed:** the wheel contains the addon as package data under `freecad_mcp/_addon` (hatch `force-include`, without `__pycache__`); package version 1.0.0 -> 1.1.0, bridge API 0.11.0 and all 194 tool schemas unchanged.
  `tests/stage12c_operations.py`: the wheel check now expects the bundled addon (no top-level `freecad_ai_bridge`).
- **Docs:** README EN/DE: quick installation (`pipx install freecad-mcp-server`, `install-addon`, `doctor`, `print-config`), manual way as an alternative; four demo GIFs (`docs/media/`, 53-96 KB, produced through MCP tools, without Python execution).
- **Tests:** host `tests.test_cli` 8/8 (new), `test_tool_contracts` 34, `test_batch` 8, `test_connection_security` 12, `test_gui_executor` 12 OK. Wheel built in TEMP, fresh venv, install: 194 tools through a stdio client,
  `install-addon --target <TEMP>` (dry-run/install/up_to_date/--force), hash of the copy = source; `doctor` against an own GUI (port 9951, FreeCAD 1.1.4): all checks OK, loaded bridge 0.11.0, same hash.
- **Open:** PyPI upload and tag v1.1.0 by the user. The name `freecad-mcp-server` is free on PyPI (404, 2026-11-20); `freecad-mcp` is taken (other project, 0.1.32) - the console script is nevertheless called `freecad-mcp`
  (can collide if both packages are installed in the same environment; pipx isolates). `stage12c_operations.py --phase install` no longer runs with mcp 2.x (old host from `OLD_REF`
  imports `mcp.server.fastmcp`; since W3, independent of this change); only the wheel build part was reached and passed.
  Linux/macOS default path not checked (there `--target` is required).

## 2026-11-20 - Traffic history through a GitHub Action

- **New:** `scripts/collect_traffic.py` (standard library only) and `.github/workflows/traffic.yml` (daily 03:17 UTC + manual): keep GitHub traffic
  (clones, views, referrers, paths, release downloads) beyond the 14-day limit in the branch `traffic-data` (publicly readable, `TRAFFIC.md`).
  Prerequisite: repository secret `TRAFFIC_TOKEN` (fine-grained PAT, administration: read-only).
- **Tests:** merge logic and Markdown output with test data OK. First manual workflow run on GitHub successful (14 s, green): branch `traffic-data`
  with clones/views/referrers/paths/releases.json and `TRAFFIC.md` created (clones recorded since 2026-11-06). Release table empty until the first release.
- No product code changed; release v1.0.0 (tag on c102027) stays unchanged.

## 2026-11-19 - Release v1.0.0

- **Changed:** package version `0.1.0` -> `1.0.0` (`pyproject.toml`); bridge API stays 0.11.0. `mcp_server_version` reports 1.0.0 (editable install in the host venv updated).
  README (EN/DE): release note adapted.
- **Content:** state after stage 12 approval and W3/W5 (mcp 2.3.0, 194 tools, reference runtime FreeCAD 1.1.4). Limits: W4 (FreeCAD 26.3) open, FEM/CAM/BIM excluded.
- **Tests:** host unit tests test_tool_contracts 34, test_batch 8, test_connection_security 12, test_gui_executor 12 = OK; version per importlib.metadata = 1.0.0.
  No new live gates (no code path changed; last `--stage12-only` 50/50 see W3 entry).
- Tag `v1.0.0` (annotated, local); push and GitHub release by the user.

## 2026-11-19 - W3 MCP SDK 2.x, W5 optional toolsets, W4 open (commit bd07242)

- **Changed (migration, W3):** the host package needs `mcp[cli]>=2.3.0,<3` (`>=1.30.0,<2` before); SDK 1.x is no longer supported.
  `FastMCP` -> `MCPServer` (`mcp.server.mcpserver`), the server reports `version`; updating an existing installation: `pip install -e .` in the host venv, restart the MCP client.
  Contract for clients unchanged: 194 tool schemas byte-identical to 1.30.0 (diff 0), image+text result of `capture_view` unchanged.
- **Fixed/adapted:** SDK 2.x runs sync handlers in worker threads (1.x: one after another on the event loop) and hides the text of unexpected
  exceptions ("Error executing tool X"); `SchemaMCP` serializes tool calls with a lock (XML-RPC connection not thread-safe) and passes
  exception texts through as `ToolError`. Cause discovered by `check_stage12_security` ("Raw Python is disabled" was missing in the message).
- **New (W5):** optional `FREECAD_MCP_TOOLSETS` (`core` + `sketch,part,partdesign,assembly,techdraw,draft,mesh`); default empty/`all` = all 194 tools,
  no migration. `core` alone 69 tools (schema about 0.19 MB instead of 0.53 MB); unknown name -> `ValueError` at start.
- **Tests:** host 68/68 on mcp 2.3.0 (+2: toolsets, exception text); stdio test with `FREECAD_MCP_TOOLSETS=core,mesh` -> 74 tools; harness moved to snake_case
  (`structured_content`, `is_error`, `input_schema`, ...); `--stage12-only` **50/50 PASS** (own GUI FreeCAD 1.1.4, port 9998, raw Python=0, 194 tools, 3 h 03 min),
  report `%TEMP%/freecad-stage12-mcp-g6tm51bi/report.json` (SHA-256 80fc70a893dd345e). Before that a run that aborted at gate 23 (`stage12b_legacy`, image aspect ratio
  6.38 instead of 5.67 with tolerance 0.7); single gate twice PASS afterwards and rerun completely green (GUI state fluctuation, not SDK-specific, not investigated further).
  `--stage12-only` now shows progress (time, n/50, duration per gate). Native suite not run again (addon code unchanged).
- **Open (W4):** FreeCAD 26.3: on 2026-11-19 only 26.3rc1/rc2 (GitHub), no final release; nothing checked, no promise.
- **Note:** the productive `.venv` is still on mcp 1.30.0 and has to be brought to 2.x with `pip install -e .` before using the changed code.

## 2026-11-19 - README bilingual (tag `readme-bilingual-2026-11-19`)

- **Docs:** `README.md` is now the English version, the previous German version is `README.de.md`; language links at the start of both files. Pure documentation change, no tests. No code change; other working-copy changes not part of this commit. No push.

## 2026-11-19 - Stage 12 approved (tag `stage12-freigabe-2026-11-19`)

- Final evidence on state 3976c82: host 66/66, native suite 84/84, `--stage12-only` 50/50 (exit 0, 4 h 55 min, 194 tools). User approval given; accepted remaining limits see memory.md. No push.

## 2026-11-19 - 12d: snapshots per state, K3 negative tests, error hint, installation probe (still without commit)

- **Fixed:** `set_color` on `App::Link` and `set_color`/`set_transparency` on a spreadsheet gave a raw AttributeError (unchecked `ShapeColor`/`Transparency` on the
  ViewObject); now `ValueError` with a hint at the source object (it was an error before too, only the message is new). Tests: snippet in an own GUI, legacy/mesh gate each 2x PASS;
  new native unit test case not executed.
- **Changed:** `server._call` adds a hint at a too old addon on `rpc_not_allowed` (error code unchanged; no migration).
- **Tests:** A1-A3 compare the full state after undo/redo (`full_state`); security gate +7 RPC negative targets and `bridge_install` stability; host test +1 (66/66);
  README installation steps 1-3 on a fresh copy (194 tools, `match`). `--stage12-only` final state 50/50, exit 0, about 4 h; `stage12c_operations.py --phase all` exit 0.
  Stage 12 still not completed (user approval open).

## 2026-11-18 - Maintenance after 12c: run-time diagnosis, joint ViewProvider migration, 12d audit (still without commit/tag)

194 tools, bridge 0.11.0 (unchanged). No previously accepted input rejected.

- **Fixed:** assembly joints from documents without a GUI proxy (old state before f1ca258) gave after reopen in a fresh GUI
  `'int' object has no attribute 'redrawJointPlacements'` (ViewObject.Proxy was 0). Cause: Joint/GroundedJoint without a ViewProvider proxy.
- **Changed (migration, additive):** `_migrate_joint_viewproviders` in `open_document`, `recompute_document` and `_assembly`;
  `open_document` reports `migrated_joint_viewproviders` only on hits; `assembly_set_grounded` creates the GroundedJoint ViewProvider.
  Contract: CONTRACTS "Assembly-Joint-ViewProvider-Migration".
- **Diagnosis:** slowness of `--stage12b-core-only` was load-dependent (100-step batch > 30 s GUI executor limit); on a quiet fresh GUI
  2x PASS in 136 s. No code/contract change. Parallel runs on the same GUI distort results.
- **Tests:** `--stage12-only` 50/50 PASS (addon before the migration, report freecad-stage12-mcp-fyzfcnx6); with the migration code `--stage9-only` exit 0,
  `--stage12b-assembly-only` 2/2 PASS, native suite 84/84 (incl. `test_stage12d_joint_viewprovider_migration_after_reopen`), host 65/65.
- **Tests A3:** gate geometry extended (spindle x=0..85, 1360 pi, both holes); `--stage8-a3-only` 2x PASS. Test geometry only, no server contract; `--stage12-only` not run again with it.
- **Tests mandatory variants:** new MCP cases `--stage12b-part-only` (3D path Frenet/standard, S spline Frenet rejected, bowtie face rejected, STEP open shell/
  healed vertex), 2x PASS; `--stage12b-mesh-only` colour palette 5 components AP214/AP242, 2x PASS. Dropped (user): 3D offset `tangent`, sketcher exceptions,
  enforcement of assembly limits; as limits in ACCEPTANCE/README/COVERAGE. Open/finding: `set_color` on a link gives a raw attribute error.
- **Docs:** 12d criteria audit (notes folder of the session); stage 12 stays NOT completed, no approval.

- **Tests (full run):** `--stage12-only` on the final state (base 17bff9a: migration, A3 x=0..85, new 12b part/mesh cases): **50/50 gates PASS in 2 passes, exit 0**, `success=true`, 194 tools, fresh own GUI (port 9990, raw Python=0, no parallel load), about 1 h 31 min, report `%TEMP%/freecad-stage12-mcp-u7a6p15j/report.json`, log `%TEMP%/w15-stage12.log`; no failures, no timeouts. Stage 12 therefore still **not** completed (12d open).

## 2026-11-18 - Stage 12c: installation, update, operation and process loss (still without commit/tag)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged), FreeCAD 1.1.4. All changes additive, no previously accepted input rejected.

- **New:** `get_capabilities.bridge_install` (path, file count, SHA-256 of the loaded addon) and `compatibility` (`match`/`mismatch` with
  a warning, the host expects bridge 0.11.0); `FREECAD_MCP_TIMEOUT_SECONDS` (0.1..3600, default 30 s; invalid = start error);
  gate `tests/stage12c_operations.py` (`--phase install|loss|timeout|all`).
- **Changed:** `Init.py`/`InitGui.py` look for the addon folder in `sys.path` (also `--module-path`) instead of always putting the user Mod path
  first; fallback unchanged.
- **Tests:** host 65/65; native 83/83; `stage12c_operations.py --phase all` 2x PASS: isolated TEMP cycle wheel (host package only) +
  addon copy, native autostart, update old pair 0.10.0 -> new pair (hash/path/version), old FCStd opens/changes, mixed-state
  warning, rollback, AutoStart off/port occupied, MCP restart without double mutation, transport timeout without hidden retry (bridge
  dummy counts 1 call), hard GUI process loss (`transport_error`, job IDs `unknown`, saved file intact).
- **Open/not green:** `--stage12-only` not run completely again (run 1: 15 base gates + sketcher PASS, then aborted because of the duration);
  `--stage12b-core-only` currently fails at the 100-step batch check (`execution_timeout` >30 s), identical on the unchanged
  HEAD a7094d0 (machine load). Joint ViewProvider migration not worked on; 12d open.
- **Docs:** ACCEPTANCE (mapping 12c), COVERAGE, CONTRACTS, README, AGENTS, memory.

## 2026-11-17 - Stage 12b completion: 12b gates taken into `--stage12-only` (still without commit/tag)

**Changed (tests only):** `--stage12-only` now contains 25 gates per pass (15 previous + 10 12b gates: sketcher, partdesign-a/-b,
part, assembly, draft, mesh, legacy, techdraw, core), 2 passes = 50 gate runs.
**Fixed (test):** `stage12b_legacy` checked `queued` of the follow-up job against a 40-step batch that could already be
finished on a warm GUI (race in the first full run). The batch now has 100 steps (server upper limit).
**Tests:** `--stage12-only` on a fresh GUI (FreeCAD 1.1.4): 50/50 PASS, `success: true`
(`%TEMP%/freecad-stage12-mcp-4f7a1vpy/report.json`); `--stage12b-legacy-only` 2x PASS. The first full run
(22 PASS) aborted at the named race. Note: a remaining risk that the 100-step batch also finishes too early on very fast
hardware is not excluded.

## 2026-11-17 - Stage 12b-5 rest: criteria mapping A4 and N01-N07, tightened contract for expressions/selection (commit db7b80b, tag stage-12b5rest-2026-11-17)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). FreeCAD 1.1.4. User decisions (ask_user): reject formula syntax,
reject expression unit/finiteness, limit filter coordinates (placement/vector limit applied in the same way).

- **New:** mapping tables A4.1-A4.V and N01.1-N07.3 in [docs/archive/ACCEPTANCE.md](docs/archive/ACCEPTANCE.md); gate `--stage12b-core-only`.
- **Changed (migration, rejection of previously accepted inputs):** `set_spreadsheet_cells` rejects formulas with a syntax error
  (silent text field before); `set_expression` checks finiteness and unit of the result before binding; filter coordinates
  and directions |v| <= 1e9; placement/vector position |x| <= 1e9 mm; `set_container_members` reports a member of another
  group as `dependency_conflict` (`operation_failed` before). Details: CONTRACTS "12b-5 Rest".
- **Fixed:** a rejected expression with a wrong unit (`Length = 5 deg`) left behind after the rollback a property
  with the wrong unit (`10 deg`); expressions such as `1/0 mm` silently dropped the length to 0; `1e300` in
  selection filters gave `operation_failed`.
- **Tests:** host 62/62, native 83/83, `--stage12b-core-only` 2x each 666 calls, `--stage9-only` (A4) 2x each 297 calls with
  new oracles (arm geometry, placements after reopen, STEP bbox), `--stage12-only` fresh GUI 2x 30/30, all 12b gates
  (sketcher, partdesign-a/-b, part, assembly, draft, mesh, legacy, techdraw) 2x PASS. The old gate `normal_mode` now expects
  `=import os` as `invalid_expression`.
- **Docs:** ACCEPTANCE, COVERAGE, CONTRACTS, README, AGENTS, memory.

## 2026-11-17 - Stage 12b-5 (part): criteria mapping A1-A3, A5/N19 and TechDraw variant audit (commit 23c3fc8, tag `stage-12b5-2026-11-17`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4. User decisions (ask_user):
reject/limit zero dimensions, empty sections and numeric limits. Not done: mapping A4/N01-N07 (12b-5 rest).

- **New:** mapping tables A1.1-A3.5, A5.1-A5.7 and N19 variant audit in [docs/archive/ACCEPTANCE.md](docs/archive/ACCEPTANCE.md); new gate
  `--stage12b-techdraw-only`.
- **Changed (migration, rejection of previously accepted inputs):** `techdraw_create_dimension` rejects zero values and
  degenerate selections (`length` exactly one edge, `distance*` two different sub-elements or one edge);
  `techdraw_create_section` rejects a section plane that does not hit the model; scale 0.001..1000 (view, group,
  section, detail, page), text height 0.1..100 mm, leader points +-1000 mm. Details: CONTRACTS "12b-5".
- **Fixed:** a projection group with front +-X was natively undefined (`XDirection` parallel to the view direction);
  direction vectors are normalized (1e-11 was silently replaced by the default direction, 1e300 failed);
  `set_layout(rotation)` silently clamped 370 to 360 (now modulo 360); detail reported the default direction instead of the
  base direction; `measure.bounding_box` understated curved bodies in the GUI (flange z 59.88 instead of 60) and is now BRep-exact.
- **Tests:** new gate oracles in A1 (wall/floor faces, inner dimensions, tip/object state, STL/STEP check), A2 (hole edges,
  axis, bbox, hole centres, ambiguous/outdated selection), A3 (inner face distance, spindle, STEP per part, STL per part, image test per part),
  A5 (view bbox, texts). Host 61/61, native 82/82, `--stage12b-techdraw-only` 2x each 921 calls, `--stage12-only` 2x 30/30
  (A1-A5 inclusive); regression after the `measure` change: `--stage12b-part-only`, `-partdesign-a-only`, `-partdesign-b-only` each 2x PASS.
- **Docs:** ACCEPTANCE (mapping), COVERAGE, CONTRACTS, README, AGENTS, memory.

## 2026-11-17 - Stage 12b-4d old paths: save/close/screenshot/set_view/fit_view/cancel_job/scrub_edges (tag `stage-12b4d-2026-11-17`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4. User decision: secure like `*_safe`.

- **Changed (migration, rejection of previously accepted inputs):** `save_document` only an absolute `.FCStd` path in an existing
  folder, new `overwrite=false` (foreign files are no longer replaced silently); `close_document` with
  `discard_changes=false` (unsaved changes/foreign links are rejected); `screenshot` 1..4096 px per side
  and only lower-case `view` presets; `set_view` as an enum.
- **New (additive):** `set_view(doc_name)` and `fit_view(doc_name)`; results name `document`.
- **Fixed:** `screenshot` with 20000x20000 px ended FreeCAD; `save_document` created `x.txt.FCStd`, relative files in the
  FreeCAD working directory and files in missing folders; `set_view` returned before the end of the navigation animation
  (camera still in the intermediate state); `set_view`/`fit_view` without an active document/3D view gave `AttributeError`.
- **Tests:** new gate `--stage12b-legacy-only` (2x each about 276 calls; save/close with file oracles, camera
  and image aspect-ratio oracle per view, PNG sizes up to 4096x4096, cancel_job states, scrub variants, reopen);
  one new native and one new host test. Host 60/60, native 81/81, `--stage12-only` 2x 30/30.
- **Docs:** CONTRACTS "12b-4d", ACCEPTANCE, README checklist, AGENTS, memory.

## 2026-11-17 - Stage 12b-4c mesh/exchange: limits, triangulation, SVG units, degenerate edges (tag `stage-12b4c-2026-11-17`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4.

- **Changed (migration, rejection of previously accepted inputs):** mesh coordinates <= 1e6 mm; `linear_deflection`
  1e-3..1e6 mm and >= 1e-4 of the bounding-box diagonal, `angular_deflection` 0.05..pi (also STL/OBJ export);
  `mesh_to_shape.tolerance` 1e-6..100 mm; `area_tolerance` <= 1e12; SVG import only with mm/cm/in width and `viewBox`
  (Inkscape files `unsupported_feature`). Schema: `MeshCoordinate/MeshLinear/MeshAngle/MeshSewing/MeshAreaTolerance`.
- **Fixed:** coordinates from 1e8 mm triggered an access violation in the mesh kernel; `linear_deflection` 1e-6 blocked the
  GUI; SVG without an absolute unit opened a modal dialog (GUI blocked); `mesh_from_shape` reported success with very coarse
  tolerances and a defective mesh (now `triangulation_failed`); STEP import of spheres failed on degenerate
  edges (`undefined curve type`, now curve type `degenerated`).
- **Tests:** new gate `--stage12b-mesh-only` (2x each 772 calls, 35 meshes; defect/repair/triangulation oracles,
  STEP AP214/AP242, STL/OBJ facet oracles, DXF/SVG, reopen + second edit); one new native and one new host test.
  Host 59/59, native 80/80, `--stage12-only` 2x 30/30.
- **Docs:** CONTRACTS "12b-4c", COVERAGE N21, ACCEPTANCE, README checklist, AGENTS, memory.

## 2026-11-17 - Stage 12b-4b Draft: placement, limits, arc, arrays (tag `stage-12b4b-2026-11-17`, commit `3882ca8`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4.

- **Changed (migration, rejection of previously accepted inputs):** Draft sizes 1e-6..1e8 mm, text size up to
  1e6 mm, coordinates/spacing/center/label target per component <= 1e9 mm; arc sweep >= 0.001 degrees. Schema:
  `DraftPoint`/`DraftLength`/`DraftTextSize` (mesh unchanged).
- **Fixed:** `draft_create_element` `wire` ignored `position`/`quaternion` (cause: `Draft.make_wire` applies the
  inverse placement to global points); an arc with a sweep near 0 became zero length/full circle; radius 1e300
  only failed at JSON output, position 1e300 reported success; arc end angle 360 was read as 0.
- **Tests:** new gate `--stage12b-draft-only` (2x each 1767 calls, 50 elements, 17 polar/13 ortho oracle cases,
  undo/redo, reopen + second edit); one new native and one new host test. Host 58/58, native 79/79,
  `--stage12-only` 30/30.
- **Docs:** CONTRACTS "12b-4b", COVERAGE N20, ACCEPTANCE, README checklist, AGENTS, memory.

## 2026-11-17 - Stage 12b-4a assembly joint variants (tag `stage-12b4a-2026-11-17`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4. 12b-4 split into 4a-4d.

- **New (additive):** `assembly_set_joint.clear_limits` removes single limits (`length_min`, `length_max`,
  `angle_min`, `angle_max`); before, a set limit could no longer be removed.
- **Changed (migration, rejection of previously accepted inputs):** `subelement1/2`, `vertex1/2` only empty or
  `FaceN`/`EdgeN`/`VertexN` (N>=1); positions/offsets with magnitude > 1e6 mm rejected.
- **Fixed:** a junk name (`Foo`) was accepted as a connector; offset 1e300 reported success without effect.
- **Documented (native, unchanged):** the solver does not enforce limits; the orientation branch is kept
  (mirrored valid solution possible after large offset rotations).
- **Tests:** new gate `--stage12b-assembly-only` (2x each 1598 calls, 21 assemblies, oracles for offsets,
  undo/redo, reopen); one new native and one new host test. Host 57/57, native 78/78, `--stage12-only` 30/30.
- **Docs:** CONTRACTS "12b-4a", COVERAGE N18, ACCEPTANCE, README checklist, AGENTS, memory.

## 2026-11-13 - Stage 12b-3 Part: primitives, booleans, dress-ups, transformations, N14/N15 (tag `stage-12b3-2026-11-13`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4. Committed and tagged locally, push by the user.

- **Changed (migration, rejection of previously accepted inputs; user decision 2026-11-13):**
  primitives only with dimensions > 0 (cylinder `0 < angle <= 360`, torus `radius2 <= radius1`, cone not both
  radii 0); booleans with >= 2 different operands, empty results (cut consumes the base, common without
  volume) rejected with rollback; `part_fillet`/`part_chamfer` only revision-checked edges without duplicates
  (batch steps unchanged), radius/chamfer > 0; `rotate_object` zero axis, `mirror_object` unknown
  plane and `scale_object` factor <= 0 or > 1e6 rejected; `part_shell` only one connected shell,
  `part_loft` `closed` from 3 sections, zero-volume/zero-area results rejected; `part_sweep`
  `transformed` only for tangent-continuous paths; `part_offset_shape` `join=tangent` with `unsupported_feature`
  (natively never executable, the schema stays).
- **Changed (migration, the result changes):** `part_sweep` `round`/`right_corner` were swapped;
  now `right_corner` = mitre (20 pi), `round` = round corner (20 pi - (4-pi)/3).
- **Fixed:** primitives with height/angle <= 0 reported success with a default shape (failed recompute
  "Invalid" keeps the old shape; `_shape_result` now checks the status), angle 361 was silently clipped;
  `part_split` failed with a slanted plane (cutting sheet not centred on `plane_origin`);
  `part_repair` reported `changed=true` for unchanged shapes; native errors without a cause
  ("BRep_API: command not done") now name the cause.
- **New (additive):** result fields `position`/`quaternion` (set_placement, rotate_object), `part_volumes`
  (part_split), `native_fix_reported` (part_repair); schema limits with unit; capabilities `part_modeling`.
- **Tests:** new MCP gate `tests/mcp_smoke.py --stage12b-part-only` (per run 5290 calls, 152 negative cases,
  352 objects, analytical oracles, undo/redo per mutation, FCStd reopen + second change); six new native
  tests `test_stage12b_part_*`, one new host test. Result on fresh GUIs: host 56/56, native 77/77,
  `--stage12-only` 30/30, `--stage12b-sketcher-only` 2x, `--stage12b-partdesign-a-only` 2x,
  `--stage12b-partdesign-b-only` 2x, `--stage12b-part-only` 2x. Open/native only: Frenet against standard on a
  twisted 3D path and invalid BRep for `part_validate`.
- **Docs:** CONTRACTS "12b-3", COVERAGE I27-I31/N14-N15, ACCEPTANCE, README checklist, AGENTS short status, memory.

## 2026-11-12 - Stage 12b-2b PartDesign hole/dress-ups/patterns/MultiTransform/edit_feature (tag `stage-12b2b-2026-11-12`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4. Committed and tagged locally, push by the user.

- **Changed (migration, the result changes):** `partdesign_thickness` `direction` was
  inverted; now `inside` = wall inwards (outer dimension unchanged), `outside` = outwards.
- **Changed (migration, rejection of previously accepted inputs):** fillet/chamfer/thickness/draft
  only revision-checked selections (no bare `EdgeN`/`FaceN`), no duplicates, the base must be the
  body tip, features without effect on the volume are rejected; draft `0 < |angle| < 90`, pull
  direction only an edge, neutral plane planar face/datum plane; hole needs a solid, `thread_type`
  only ISO/UTS, `thread_pitch` only ISO; pattern `occurrences` 2..100 and MultiTransform <= 100
  instances; MultiTransform steps with required fields per type, foreign fields rejected;
  `edit_feature` rejects parameters that do not fit the mode and rolls back with an invalid following feature/tip.
- **Fixed:** a threaded hole overwrote `diameter` with the core hole of the thread size; draft with
  `pull_selection` always failed (resolution after the mutation); `occurrences=1000` crashed the
  GUI, 200 overlapping copies blocked it; `edit_feature` reported success with an invalid
  following feature, a profile change of revolution/groove kept the axis of the old sketch;
  `second_length` applied to LinearPattern; the schema decorator did not add unit/description
  for parameters with limits.
- **New (additive):** `partdesign_draft` `plane_selection`; `edit_feature` parameter `value`
  (thickness); result fields `diameter`/`depth`/`depth_type`/`cut_type`/`thread` (hole) and
  `originals`/`occurrences` (patterns); schema limits (`gt=0`, `ge=2`, `le=100`) with unit;
  causes in error messages ("radius ... may be too large"); capabilities fields.
- **Tests:** new MCP gate `tests/mcp_smoke.py --stage12b-partdesign-b-only` (per run 7018 calls,
  216 negative cases, 41 bodies, analytical oracles, undo/redo per mutation, FCStd reopen +
  second change); four new native tests `test_stage12b_partdesign_*`, three old tests adapted.
  Result: host 55/55, native 71/71, `--stage12-only` 30/30, `--stage12b-sketcher-only` 2x,
  `--stage12b-partdesign-a-only` 2x, `--stage12b-partdesign-b-only` 2x (7018 calls each).
- **Docs:** CONTRACTS "12b-2b", COVERAGE I23-I26/N11-N13, ACCEPTANCE, README checklist,
  AGENTS short status, memory.
## 2026-11-11 - Stage 12b-2a PartDesign datum/extrusion/rotation/loft/pipe (tag `stage-12b2a-2026-11-11`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4.

- **Fixed:** `partdesign_datum` with support: an axis on a cylinder face/line and a point on a
  vertex reported success but were natively invalid (wrong MapModes). Now `TwoPointLine`,
  `AxisOfCurvature` on a circular boundary edge (also partial cylinders) or `Vertex`; datums that
  cannot be computed are rejected.
- **Fixed:** pocket, groove and subtractive loft created material without a base solid;
  revolution about axis N delivered a solid of volume 0 as success; `transformed` on paths with a
  kink silently swept only the first segment; duplicate `path_edges` gave volume ~0;
  `angle + second_angle > 360` gave a wrong partial volume.
- **Fixed:** `measure` delivers `center_of_mass` for generic shapes too (e.g. pocket).
- **Changed (migration, rejection of previously accepted inputs):** subtractive features
  without a base solid; angle sum > 360; `axis_name` from a foreign body; loft `closed` with
  2 profiles and `closed`+`ruled`; pocket `through_all` with a deviating `end_condition`;
  `second_length` without `two_lengths`; `transformed` with a kink; duplicate `path_edges`; profiles
  outside a PartDesign body or non-sketches. Axis `N` stays formally, fails on
  the new tool volume check. Details: CONTRACTS "12b-2a".
- **New (additive):** `partdesign_datum` reports `attachment` (map_mode, subelements);
  `path_edges` takes revision-checked edge selections; clearer error messages
  ("produced invalid BRep geometry", up_to_face target must be a face, datum support document).
- **Tests:** new MCP gate `tests/mcp_smoke.py --stage12b-partdesign-a-only` (twice
  3259 calls, 70 negative cases, 51 bodies, undo/redo per mutation, FCStd reopen + second
  change); four native tests `test_stage12b_partdesign_*`, stage 6 datum test corrected.
  Result: host 55/55, native 67/67, `--stage12-only` 30/30, `--stage12b-sketcher-only` 2x,
  12b-2a gate passed 2x.
- **Docs:** CONTRACTS "12b-2a", COVERAGE I19-I22/N10-N11, ACCEPTANCE, README checklist,
  AGENTS short status, memory.

## 2026-11-11 - Stage 12b-1 Sketcher, W1, W2 (tag `stage-12b1-2026-11-11`)

194 tools, bridge 0.11.0, package 0.1.0 (unchanged). Reference runtime FreeCAD 1.1.4.

### 12b-1 Sketcher single-variant audit (2026-11-11)

- **New:** `sketch_info` additionally delivers `point` (point geometry), `parameter_range`
  (arcs, rad), `major_radius`/`minor_radius`/`major_axis` (ellipse), `degree`/`poles`/
  `periodic` (B-spline), `external_geometries` (index -3.., type, coordinates) and
  `attachment.placement`.
- **Changed (migration):** `conflicting/redundant/partially_redundant_constraint_indices`
  are now 0-based like all other constraint indices (FreeCAD 1-based before).
- **Changed:** all sketch creators, constraints and edits validate values,
  geometry types and point positions **before** the mutation and report the cause
  (partly silently accepted or rollback with "solver status -5" before). Newly rejected:
  circle/arc r<=0, arc sweep outside (0, 2*pi) or reversed angles, ellipse
  minor>=major, point-point distance <=0, tangent with only one point_idx, setting a value on
  reference constraints, `driving` for non-dimension constraints, equal for ellipse pairs.
- **Changed:** `sketch_trim` demands a pick point on the curve (<=0.001 mm);
  `sketch_extend` interprets the increment as a length in mm for arcs too.
- **Changed (documented, no migration):** `create_sketch` XZ/YZ orientation stays
  (XZ: local y=-Z, normal +Y; YZ: local x=-Z, y=+Y, normal +X).
- **Fixed:** `sketch_set_attachment(support_name=Datum)` had no effect - FreeCAD silently
  discarded the support with an empty sub-element list.
- **Fixed:** `sketch_info` made issued sub-element selections invalid, because
  `Sketch.solve()` writes the flag `FullyConstrained`; the revision counter in
  `geometry_ops` ignores this solver flag.
- **Fixed:** external index wrong with several edges of the same source object; deleting
  valid external geometry was rejected.
- **Fixed:** undo/redo after `sketch_extend` on arcs had no or a wrong effect (native
  in-place change); extend/trim/fillet now back up the geometry in the transaction.
- **Fixed:** trim with a pick point beside the curve led to a C++ exception or crash.
- **Tests:** new MCP gate `tests/mcp_smoke.py --stage12b-sketcher-only` (twice
  1153 calls, 82 negative cases, 23 sketches, undo/redo per variant, FCStd reopen);
  three native tests `test_stage12b_sketcher_*`. Result: host 55/55, native 63/63,
  `--stage12-only` 30/30, 12b gate passed 2x.
- **Docs:** 12b plan (partial stages 12b-1..12b-5) in memory; CONTRACTS "12b-1",
  COVERAGE/ACCEPTANCE/README checklist; CHANGELOG introduced.

### W2 FreeCAD 1.1.4 as the reference runtime (2026-11-10/11)

- **Changed:** only FreeCAD 1.1.4 promised, 1.1.1 "checked earlier"; capabilities for
  Draft/mesh/exchange/STEP schema/TechDraw from `operations.TESTED_PATCH_VERSIONS`
  ("1.1.1", "1.1.4").
- **New:** `undo`/`redo` additively report `draft_wire_endpoint_repairs`; `capture_view`
  reports `active_document_before`/`active_document`.
- **Fixed:** a Draft wire end point moved after undo/redo/rollback (unordered
  property restoration in `Wire.onChanged`); targeted repair in `transactions`.
- **Changed:** the active document counts as GUI-own state (no focus interventions).
- **Tests:** native 2x 60/60, `--stage12-only` 30/30 on fresh 1.1.4 GUIs.

### W1 MCP SDK secured (2026-11-10)

- **Changed:** `pyproject.toml` `mcp[cli]>=1.30.0,<2` (SDK 2.x removes the FastMCP path).
- **Tests:** 194 schemas identical to 1.27.1, host 55/55, `--stage12-only` 30/30.

## 2026-10-10 - Stage 12a (commit `f1ca258`)

- **Changed:** normal mode without free code execution (`raw_python_disabled`,
  `rpc_not_allowed`); developer opt-in only `FREECAD_MCP_ALLOW_RAW_PYTHON=1`.
- **Fixed:** `capture_view` changed camera/activation of foreign documents;
  assembly joints without native `ViewProviderJoint` (errors after FCStd reopen).
- **Tests:** `--stage12-only` (15 gates per pass, twice), 113 normal-mode
  negative checks; host 55/55, native 59/59.

## 2026-10-09 - Stages 10 and 11 (commit `c465e93`, tag `stage-11-2026-10-09`)

- **New 10 TechDraw:** `techdraw_list_templates`, `techdraw_create_page`,
  `techdraw_create_view`, `techdraw_set_layout`, `techdraw_update_page`,
  `techdraw_inspect_page`, `techdraw_export_page` (PDF/SVG), `techdraw_create_projection_group`,
  `techdraw_create_section`, `techdraw_create_detail`, `techdraw_create_dimension`
  (length/distance/distance_x/distance_y/diameter/radius/angle), `techdraw_create_annotation`,
  `techdraw_create_leader`, `techdraw_list_geometry` (182 tools).
- **New 11a Draft:** `draft_create_element`, `draft_edit_element` (line, wire, rectangle,
  circle, arc, text, label), `draft_create_array`, `draft_edit_array` (ortho/polar),
  `draft_inspect` (187 tools).
- **New 11b/11c mesh/exchange:** `mesh_create`, `mesh_inspect`, `mesh_repair`,
  `mesh_from_shape`, `mesh_to_shape`, `exchange_export`, `exchange_import`
  (STEP AP214/AP242, STL ASCII/binary, OBJ, DXF, SVG) (194 tools).

## 2026-10-09 - Version audit FreeCAD 1.1.4 (commit `762d4dc`, tag `bridge-v0.11.0`)

- **New:** `techdraw_scrub_edges` (168 tools), bridge 0.11.0.
- **Changed:** free Python execution locked by default; repository cleaned up.

## 2026-10-01 - Stages 8 and 9 (commit `730aa0f`)

- **New 8a jobs:** `start_batch_job`, `get_job`, `cancel_job`, `list_objects_page`
  (bridge 0.9.0, 159 tools); A1-A3 overall workflows accepted over MCP.
- **New 9 assembly:** `assembly_create`, `assembly_add_component`, `assembly_set_grounded`,
  `assembly_create_joint` (fixed/revolute/slider/cylindrical/ball), `assembly_set_joint`,
  `assembly_set_component_pose`, `assembly_inspect`, `assembly_check_collisions`
  (bridge 0.10.0, 167 tools).

## 2026-09-29 - Stages 6 and 7 (commits `bbf292a`, `3307fff`)

- **New 6 PartDesign:** `partdesign_datum`, `partdesign_multi_transform`,
  `partdesign_edit_feature`; pad/pocket end conditions, revolution/groove axes and
  two angles, pipe modes, hole countersinks/thread metadata, chamfer two distances,
  thickness/draft options (bridge 0.7.0, 139 tools).
- **New 7 Part:** `part_wire`, `part_face`, `part_shell`, `part_solid`, `part_extrude`,
  `part_revolve`, `part_loft`, `part_sweep`, `part_validate`, `part_section`,
  `part_split`, `part_offset_2d`, `part_offset_shape`, `part_refine`, `part_sew`,
  `part_repair` (bridge 0.8.0, 155 tools).

## 2026-09-16/17 - Stages 1 to 5 (commit `2d3d1cf`)

- **Stage 1:** coverage matrix `docs/archive/COVERAGE.md` and acceptance contract `docs/archive/ACCEPTANCE.md`
  (starting point 82 tools).
- **New 2:** `get_capabilities`, `resolve_reference`, `execute_batch`; uniform
  `ContractResponse`, transactions, preview (bridge 0.3.0, 85 tools).
- **New 3:** `inspect_document`, `activate_document`, `recompute_document`,
  `save_document_safe`, `close_document_safe`, `create_container`, `set_container_members`,
  `set_body_tip`, `get_properties`, `set_properties`, `get_expressions`, `set_expression`,
  `create_spreadsheet`, `read_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias`,
  `rename_object`, `copy_object`, `create_link`, `get_dependencies`, `preview_delete`,
  `delete_objects` (bridge 0.4.0, 107 tools).
- **New 4:** `list_subelements`, `select_subelement`, `resolve_subelement`,
  `measure_distance`, `measure_angle`, `check_interference`, `highlight_subelements`,
  `get_view_state`, `capture_view` (bridge 0.5.0, 116 tools).
- **New 5:** `sketch_move_point`, `sketch_set_construction`, `sketch_delete_geometry`,
  `sketch_add_external`, `sketch_delete_external`, `sketch_set_attachment`, `sketch_trim`,
  `sketch_extend`, `sketch_fillet`, `sketch_copy`, `sketch_mirror`,
  `sketch_constrain_length`, `sketch_constrain_distance_x_between`,
  `sketch_constrain_distance_y_between`, `sketch_constrain_angle_to_axis`,
  `sketch_constrain_diameter`, `sketch_constrain_point_on_object`,
  `sketch_set_constraint_value`, `sketch_set_constraint_mode`, `sketch_delete_constraint`
  (bridge 0.6.0, 136 tools).

## 2026-05-24 - First publication (commits `0f4293b`..`ab2cfb1`)

- Starting point: MCP tools for documents, Sketcher, PartDesign, Part, view/export and
  `execute_python`, FreeCAD addon bridge over XML-RPC, README with installation and
  Copilot setup (inventoried in the audit of 2026-09-15 with 82 tools).
