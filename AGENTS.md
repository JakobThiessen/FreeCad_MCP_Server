# Project instructions and roadmap

**English** | [Deutsch](AGENTS.de.md)

- Before planning or implementing a roadmap stage, read this file and [memory.md](memory.md).
- This file defines scope, stage order, and acceptance criteria. `memory.md` records verified progress and the next handoff.
- Work on the stage requested by the user. Do not automatically start another stage or expand scope.
- Before changing code, versions or docs, and before every commit, tag, push or release, check for open pull requests and
  open issues (GitHub: `https://api.github.com/repos/JakobThiessen/FreeCad_MCP_Server/pulls?state=open`, or `gh pr list`).
  Read each open PR, note which files and versions it touches, and tell the user before starting, so external
  contributions are not overlooked or overwritten by version bumps (PR 3 was missed before release 1.2.0). Do not
  merge, close or comment on a PR without the user's order.
- Documentation is English (`X.md`) with a German version (`X.de.md`) and a language switch at the top. Change both
  together (`docs/archive/` stays German only).
- Target structured MCP workflows without user-authored Python or `execute_python` fallbacks. Internal Python implementation and test harnesses remain allowed.
- BIM (stage 14) and FEM (stage 15, linear static only) were explicitly activated by the user on 2026-12-02 and ship as opt-in toolsets (`bim`, `fem`). CAM (stage 13, milling 2.5D) was explicitly activated by the user on 2026-12-10 (plan and contract in [docs/CAM.md](docs/CAM.md), planned opt-in toolset `cam`); only 13a is next, and only on the user's order.
- Preserve existing workspace changes and user FreeCAD documents. Do not restart the user's FreeCAD session without approval.
- At the end of each stage or partial stage, update `memory.md` with implemented changes, exact verification results, remaining gaps, and the next entry point. Never label untested work as complete.
- At the end of each stage, partial stage, or maintenance step, add a dated entry at the top of [CHANGELOG.md](CHANGELOG.md) (newest first): new tools/options, changed contracts (mark migrations), fixed bugs with cause, tests with short results, and commit/tag once known. Only record verified work; keep untested items out or mark them as open.
- Follow the per-stage verification and handoff rules below. A new chat must not assume an old FreeCAD process, connection, or interpreter is still active.
- Before a release that contains important changes (new or changed tools/contracts, FreeCAD or MCP SDK version
  changes, addon or connection changes), run the on-demand FreeCAD smoke workflow (GitHub Actions `freecad-smoke`,
  `workflow_dispatch`; locally `python scripts/ci_freecad_smoke.py --freecad <path>\\freecad.exe`; plan stage C4 in
  [docs/archive/CI_PLAN.md](docs/archive/CI_PLAN.md)) in addition to the per-release gates, and record its result in `memory.md`.
  If it cannot be run, say so explicitly instead of skipping it silently. Pure doc/CI changes are exempt.
- Release check: `python scripts/release_check.py --freecad <exe> ...` (WSL: `scripts/release_check_wsl.sh`) runs all gates.
- Stage-12 runs: use `python tests/run_stage12_parallel.py --freecad <exe> [--workers 3]` (about 25-35 min instead of 90-160 min). Interim checks may use `--passes 1` or `--gates ...`; the release check keeps both passes (50/50). The serial `mcp_smoke.py --stage12-only` stays valid. Test instances run with pop-up notifications off.
- Generate test models, exports, screenshots, and reports in temporary directories, not in the source tree. Do not commit caches, FreeCAD backups, or the local virtual environment.

Plan as of: 2026-09-16. Merged: 2026-10-09. Updated: 2026-10-10.
Progress and test results: [memory.md](memory.md).

## Current state

Stages 1-11 checked (stage 11 only on FreeCAD 1.1.1). Stage 12 is split into 12a-12d:
12a passed, 12b (single-variant audit) passed, 12c (addon installation/update/
process loss) and 12d (overall approval) passed; stage 12 approved on 2026-11-19. Stage 13 (CAM) not activated; stage 14 (BIM) and 15 (FEM) activated by the user (see below).
Maintenance plan W1-W5 (2026-11-10) see below; W1 and W2 done (2026-11-11), W3 and W5 done (2026-11-19), W4 (FreeCAD 26.3.0) checked on 2026-12-05 on Windows and Linux/WSL2 (release 1.2.1).
12b in partial stages 12b-1..12b-5 (plan in `memory.md`); 12b-1 Sketcher, 12b-2a PartDesign
(datum/extrusion/rotation/loft/pipe), 12b-2b PartDesign (hole/dress-ups/patterns/edit) and
12b-3 Part (primitives/booleans/transform/N14/N15) passed (2026-11-11..13), next
12b-4a Assembly (2026-11-16), 12b-4b Draft, 12b-4c mesh/exchange and 12b-4d legacy paths (2026-11-17) passed;
12b-5 criteria mapping A1-A5/N01-N07/N19 (2026-11-17) passed; 12b gates added to `--stage12-only`
(50/50, 12b completed); 12c (2026-11-18) passed (`tests/live_addon_operations.py`);
12d (2026-11-19) passed, stage 12 approved; further work (W3-W5, 13/14) only on order.
Reference runtime since W2: FreeCAD 1.1.4.
Stage 14 (BIM) started by the user on 2026-12-02: matrix/acceptance in [docs/BIM.md](docs/BIM.md),
E1 confirmed; core 14a-14e checked on 2026-12-03 (opt-in toolset `bim`, 217 tools with `all,bim`, default 194);
B16-B18 implemented on 2026-12-16, fence and B19 on 2026-12-27 (`bim_create_specialist`, see memory.md, docs/BIM.md).

On 2026-12-28 the user extended FEM: natural frequencies/buckling, large deformations and steady-state heat with thermal stress
(docs/FEM.md), then plasticity (loading only), transient heat and bonded parts. Still not: contact (postponed by the user), dynamics.

Stage 15 (FEM, at first only linear static, CalculiX + Gmsh, opt-in toolset `fem`) activated by the user on 2026-12-02
and thereby an explicit exception to "FEM excluded": contract in [docs/FEM.md](docs/FEM.md);
15a (contract/runtime probe) accepted on 2026-12-03 (live gate `tests/live_fem_runtime.py`); 15b (analysis, material, constraints; gate `tests/live_fem_setup.py`) implemented and checked on 2026-12-03, full `--stage12-only` run not green (sporadic A1 redo error, see memory.md); 15c (Gmsh mesh, gate `tests/live_fem_mesh.py`) implemented and checked on 2026-12-03; 15d (check, solver job) and 15e (results, gate `tests/live_fem_solve.py`) implemented and checked on 2026-12-04; FA3 (PartDesign flange) passed on 2026-12-04; stage 12 full run on the 15e state passed on 2026-12-04 (50/50).

BOM/properties (docs/BOM.md, M1/M2: `add_properties`, `remove_properties`, `set_properties_bulk`, `assembly_*_bom`, opt-in `procurement`, default 200 tools) implemented on 2026-12-08 on user order as a re-creation of PR 3 (calebcsimmons)
and checked on FreeCAD 1.1.4; 26.3.0/Linux/full run see `memory.md`. M3 implemented (opt-in `procurement`); M4 (TechDraw bill of materials M11) planned on 2026-12-15 (docs/BOM.md, D1-D5 confirmed); M4a (table, `techdraw_create_bom_table`) and M4b (balloon numbers, `techdraw_create_balloons`, `techdraw_update_bom_annotations`, default 203 tools) implemented on 2026-12-15 and checked on 1.1.4/26.3.0; M4c (visual check, Linux) accepted, stage 12 full run postponed.

Stage 13 (CAM, 2.5D milling plus 3D surface `surface` with ball end mill since 2026-12-11, opt-in toolset `cam`) activated by the user on 2026-12-10: plan and contract in [docs/CAM.md](docs/CAM.md)
(partial stages 13a-13e, matrix C01-C33, decisions C1-C6). 13a (contract/runtime probe, target post GRBL) implemented on 2026-12-10 and checked on FreeCAD 1.1.4 and 26.3.0 (Windows); 13b (job, stock, tool controller, 6 tools) implemented on 2026-12-10 and checked on 1.1.4 and 26.3.0; 13c part 1 (operations profile/pocket/face/drilling) implemented and checked on 2026-12-10; 13c part 2 (engrave, dressups) implemented and checked on 2026-12-11; 13d (check, G-code export, analysis) implemented and checked on 2026-12-11; 13c extended (helix, adaptive incl. profiling, slot, V-carve, deburr, thread, boundary, tool editing); 13e (CA1-CA3 green); then 13f-13l (verified posts per version, setups/fixtures, Linux/WSL2 evidence, 3D surface `surface`, `cam_edit_dressup`, setups per job) implemented and checked on 2026-12-11 (213 tools with `all,cam`). Full runs on 2026-12-11 (state 539899f): `--stage12-only` 1.1.4 50/50 (48 in the full run, 2 individually), native 109/109 on 1.1.4 and 26.3.0, Linux CAM gates green on both runtimes; stage 12 not rerun on 26.3.0 (last with release 1.2.x). Not implemented then: waterline (needs opencamlib), tapping, simulation, real machine (C33).

## Maintenance plan W (2026-11-10)

Reason: update check on 2026-11-10. Order W1 -> W2 -> 12b -> 12c -> 12d,
then W3-W5 only on a separate order. Progress in `memory.md`, short status in
the README checklist. Complete and document each step individually.

- **W1 Secure the MCP SDK:** limit `mcp[cli]` to `>=1.30.0,<2` (SDK 2.x removes
  `mcp.server.fastmcp`; an unbounded fresh install would break the server).
  Acceptance: venv on 1.30.0, host tests, `mcp_smoke` (tool count/schemas) and
  `--stage12-only` against an own GUI pass; version added to memory/README.
- **W2 FreeCAD 1.1.4 as reference runtime:** 1.1.4 contains FCStd security fixes.
  Native suite and all MCP gates (incl. Draft/mesh/exchange 11a-11c) on 1.1.4
  twice; only then extend capabilities/`tested_versions` by 1.1.4.
  Record the decision whether 1.1.1 is still promised (default: promise only
  1.1.4, mark 1.1.1 as "checked earlier").
- **W3 MCP SDK 2.x migration (done 2026-11-19, mcp 2.3.0):** `MCPServer`, constructor keywords, image+text
  results, sync handlers in the worker thread vs. GUI executor, harness to
  snake_case, server `version`. Acceptance: all gates as W1 on 2.x.
- **W4 FreeCAD 26.3:** compatibility audit after the final release; no
  promise before the gates have passed.
- **W5 Tool scope (done 2026-11-19, opt-in `FREECAD_MCP_TOOLSETS`):** check grouping/optional toolsets for 194 tools;
  API change only with a documented migration.

## Goal and limits

A traceable, tested MCP server for FreeCAD 1.1 under Windows,
with which an assistant can carry out the agreed CAD tasks exclusively through
structured tools. For these tasks neither user nor assistant must
write Python or use `execute_python`.
Internally Python, FreeCAD APIs and Python test programs remain allowed.

Complete means: all functions and variants agreed in stage 1
are implemented and accepted. It does not mean that arbitrary
third-party workbenches or every future FreeCAD version are covered.

- Core scope: documents, properties, spreadsheet, Sketcher, PartDesign,
  Part, geometry selection, analysis, Assembly, TechDraw, Draft, mesh and exchange.
- CAM (stage 13, 2.5D milling only) was activated by the user on 2026-12-10 (opt-in toolset `cam`, not yet started). BIM (stage 14) and FEM (stage 15, linear static only)
  were explicitly activated by the user on 2026-12-02; they are opt-in toolsets (`bim`, `fem`) and not part of the default scope.
- No manufacturing safety or strength promises merely
  because the CAD geometry is valid.
- The existing 82 tools are the starting basis, no proof of full coverage.

## Way of working per chat

1. Read `AGENTS.md` and `memory.md`. Determine the current state of work and
   the stage requested by the user.
   Check open pull requests/issues (see rule above) and report them to the user.
2. Examine only the next local implementation site and its tests.
   Do not present historical test reports as a current run.
3. Make the stage's tasks and acceptance criteria concrete. If the scope is too
   large, form fixed partial stages and record them in `memory.md`.
4. Implement small, checkable changes and test them immediately and specifically.
   Keep using existing API conventions and tests.
5. Update affected contracts, documentation and coverage matrix.
6. Document completion or partial progress in `memory.md` and add completed
   steps as a new dated entry at the top of `CHANGELOG.md`. Do not start the
   next stage without an order.

A chat is a work boundary, not a promise to finish an arbitrarily large stage in
one pass. On interruption the stage stays open and is
continued in the next chat at a concrete entry point.

## Common architecture rules

- All operations use explicitly resolvable document and object references.
  Change existing optional defaults only with a documented migration.
- MCP schemas describe units, coordinate systems, required fields,
  supported variants and possible errors.
- Results give targeted data instead of unbounded property lists:
  affected objects, warnings, references and structured error causes.
- FreeCAD access goes through the GUI executor. No background threads
  for unprotected direct document or geometry access.
- Properties are typed and validated for writability.
  No generic code execution, `eval` or arbitrary method calls as a
  substitute for missing MCP functions.
- Batch jobs contain only allowed operations and result references,
  no script language. Atomicity and partial failure behaviour are explicit.
- Geometry matches are checked for uniqueness and currency.
  No silent re-assignment after topology changes.
- Promise cancellation of long computations only where technically possible.
  Repeated calls must not be blindly duplicated after a timeout.
- Errors must not leave unnoticed partial models. Define transaction
  boundaries for documents, files and batch operations separately.
- Modelling tasks must also be testable through the real MCP transport.
  Internal Python tests are allowed; the acceptance workflows use no
  free code execution as a CAD way out.

## Stage 1: coverage matrix and acceptance contract

Goal: turn the overall wish into a limited, verifiable scope.

- Inventory the actually registered tools and addon operations.
- Record per function variants, parameters, reading/changing operations,
  FreeCAD version, existing tests and missing parts.
- Distinguish status: present, partial, missing, tested, excluded.
- Define primary reference tasks: enclosure, shaft/flange part,
  vice, joint assembly and technical drawing.
- Set measurable criteria for each task, including editing,
  error cases, saving, reopening and export.
- Check the following stages against the matrix and split them with reasons if
  needed, without taking up excluded areas on your own.

Deliverables: `docs/archive/COVERAGE.md` and `docs/archive/ACCEPTANCE.md`; these two files
are created only in stage 1. No functional server extension yet.
Acceptance: every agreed function has status, target stage and check criterion;
open decisions and exclusions are visible. Present the scope to the user
for confirmation before stage 2.

## Stage 2: uniform MCP contracts and infrastructure

- Query capabilities and version features; unify schemas and errors.
- Define document/object references, units and coordinate systems.
- Make transactions, preview of risky changes and rollback consistent.
- Limited batch calls with result references and clear error rules.
- Record backward compatibility or explicit migration rules.

Acceptance: schema/transport tests as well as batch success, invalid input,
partial failure and rollback checked with at least two documents.

## Stage 3: editing documents, properties and parameters

- Activate and inspect documents; manage bodies, groups and tips.
- Read/set properties with type, unit, writability and enumeration values.
- Manage expressions, spreadsheet cells, aliases and dependencies.
- Rename, copy, links, grouping and safe deletion.
- Determine dependent features and effects of a planned change.

Acceptance: change an existing parametric part exclusively through MCP,
recompute, undo/redo, save and reopen. Test read-only
properties, faulty references and cyclic expressions.

## Stage 4: geometry selection, measuring and visual feedback

- List faces/edges/points in structured form and filter by geometry.
- Combine selection by position, normal direction, shape, radius and size.
- Highlight matches and deliver screenshots with targeted views.
- Detect ambiguity and stale references.
- Distances, angles, intersections and agreed collision checks.

Acceptance: selection without hard-coded edge numbers; ambiguous matches and
topology changes are handled traceably. Compare measured values with
analytically known examples.

## Stage 5: complete the Sketcher

- Create, inspect, change and remove geometry and constraints.
- Agreed constraint variants, reference dimensions and driving dimensions.
- External geometry, attachment and sketch coordinate systems.
- Trim, extend, fillet and further agreed drawing operations.
- Diagnose degrees of freedom, conflicts and redundant constraints.

Acceptance: fully define the profiles of enclosure and flange through MCP and
change them later; conflict cases give usable diagnosis and rollback.

## Stage 6: complete PartDesign

- Datum planes, axes and points as well as attachment management.
- Pad/pocket end conditions and two-sided variants according to the matrix.
- Revolution, groove, loft/pipe and their agreed options.
- Holes, edge features, thickness, draft, patterns and multi-transforms.
- Change profiles and feature parameters later; protect tip/dependencies.

Acceptance: create and edit enclosure and shaft/flange part with a traceable
feature tree; check valid volumes and expected dimensions.

## Stage 7: Part and surface modelling

- Part extrusion/revolution, loft/sweep for solids and surfaces.
- Build or convert wires, faces, shells and solids.
- Boolean operations, sections, splits and offsets.
- Validation, shape repair and refinement with clear limits.

Acceptance: close a surface model, edit boolean parts and check
results; handle invalid or unrepairable input in a controlled way.

## Stage 8: jobs and mechanical overall workflow

- Start long operations as jobs, query status/progress/result.
- Define timeout, reconnect, retry and cancel behaviour.
- Limit document overviews; optimise batch tasks and image feedback.
- Create, edit, check and export enclosure, flange and vice
  continuously through MCP.

Acceptance: mechanical core without an `execute_python` way out. Reproducible
MCP workflows including negative tests and timeout cases.
The existing Python model script alone does not count as this acceptance.

## Stage 9: Assembly

- Insert/link, fix and position components.
- Manage agreed joints, degrees of freedom and joint parameters.
- Check motion states, report collisions and unsolvable assemblies.
- Keep cross-document references and assembly structure.

Acceptance: assemble and move a vice or joint assembly through MCP;
saving/restoring keeps joints and placements.

## Stage 10: TechDraw

- Pages and templates, views, projections, sections and details.
- Create and edit dimensions, annotations and layout deliberately.
- Update the model reference and output PDF/SVG.

Acceptance: technical drawing of a reference part with several views,
section and dimensions; check after a model change and inspect visually.

## Stage 11: Draft, mesh and extended exchange

- Agreed Draft elements, arrays and annotations.
- Inspect, repair and convert meshes, each with result diagnostics.
- Keep the formats/options, units and metadata set in stage 1.
- Check assembly structure and colours in exchange, as far as supported.

Acceptance: format round trips with geometry, unit and structure comparison;
report inadmissible conversions and information loss explicitly.

## Stage 12: overall acceptance and normal operating mode

- Accept all agreed matrix entries and reference tasks.
- Check documentation, installation/update and MCP restart traceably.
- State versions and remaining limits clearly; no unchecked promises.
- Disable free Python execution in normal mode; a possible
  developer mode must be activated and documented explicitly.
- Make sure free code is not reachable through other RPC paths either if
  normal mode excludes it; claim no sandbox.

Acceptance: all reference tasks pass with free code execution disabled
through the real MCP transport. Excluded areas stay visible.

## Optional stage 13: CAM

Only after a separate order: setups, tools, agreed operations,
toolpaths, simulation and post-processors. Do not call output machine-safe
unchecked; define acceptance criteria before implementation.
Status: activated on 2026-12-10 (2.5D milling only, opt-in `cam`); plan, matrix and acceptance in `docs/CAM.md`, no implementation yet.

## Optional stage 14: BIM/Arch

Only after a separate order: building elements, building structure, parameters, IFC and
agreed evaluations. Define acceptance criteria and IFC round trips beforehand.
Status: activated on 2026-12-02, core 14a-14e checked (see `docs/BIM.md`).

## Optional stage 15: FEM

Only after a separate order, linear static with CalculiX and Gmsh (opt-in toolset `fem`).
Status: activated on 2026-12-02, 15a-15e checked (see `docs/FEM.md`). Results are solver observations,
no strength approval.

## Check and handover rules

- For each change first the cheapest meaningful test, then the relevant
  integration and MCP end-to-end check. No substitute by mere tool counting.
- Live tests in own documents and an isolated FreeCAD instance where possible.
  Do not change previous user files and unsaved documents.
- Schema tests: tool registration, required fields, argument forwarding,
  serialisation, errors and compatible callers.
- CAD tests: expected geometry/dimensions, state, editing, undo/redo,
  rollback, file round trip and, if needed, visual check.
- Document tests that cannot be run as open, with the reason. No automatic
  stage completion merely because code was written.
- Update `memory.md` at the end: date, status, changes, affected
  files, test commands/results, open points, runtime/installation,
  remaining documents and a concrete start order for the next chat.
- Extend `CHANGELOG.md` per completed step (newest on top, date,
  new/changed/fixed/tests/docs, migrations marked, commit/tag once known).
  Only checked changes; commit/push/tag still only on user order.
- Record API changes and changed decisions with reasons.
  Do not implement old work again; do not carry forward old test counts.
