# CAM: coverage matrix and acceptance contract (stage 13)

**English** | [Deutsch](CAM.de.md)


As of 2026-12-11. **Status: stage 13 activated by the user (2026-12-10); 13a-13l implemented and tested (Windows, FreeCAD 1.1.4 and 26.3.0; Linux/WSL2: MCP gates). Additionally since 2026-12-21 13m waterline (see below). Additionally since 2026-12-30 13n material removal simulation (C33, `cam_check simulate=true`, see below). Not implemented: tapping (without effect for the target GRBL, see 13m), a real machine. The sections below record the state of each sub-stage; the matrix state is in the evidence section.**
User decisions (2026-12-10): CAM is activated; plan with 13a as start; **C2: target controller GRBL**. Further questions see "Open decisions" (C1, C3-C6).
Basis: [AGENTS.md](../AGENTS.md), [FEM.md](FEM.md) and [BIM.md](BIM.md) (toolset pattern), [CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Limits

- Platform as for the core: FreeCAD 1.1.4 and 26.3.0 (reference depending on the result of 13a, see C1), Windows, GUI bridge, real MCP stdio transport.
  No `execute_python`, no freely chosen G-code lines, no scripts.
- **Milling, 2.5D.** Excluded until further notice: turning, laser/plasma, 3D strategies (surface, waterline, adaptive 3D), 4th/5th axis,
  probing, free post-processor code, own post-processor scripts, machine connection (no sending to a controller).
  Adaptive (2.5D) and V-carve were candidates for 13c, decided only after 13a (C3). (Surface and waterline were added later, see 13i and 13m.)
- **No machine safety.** Generated G-code is an observation about the modelled job, not a released program. Every answer with
  G-code content carries the note "Not machine-checked, simulate and check on the post-processor target before use." No collision,
  clamping or tool breakage promise. Units: mm, mm/min, 1/min.
- Reuse: geometry selection (`resolve_subelement`, `select_subelement`), jobs (`start_batch_job`, `get_job`, `cancel_job`),
  properties, undo/redo, saving, export/temp rules. New tools only for CAM semantics.
- Reference for comparison (only read, not adopted): `blwfish/freecad-mcp` has 3 dispatcher tools (`cam_operations`, `cam_tools`,
  `cam_tool_controllers`), also uses free `execute_python` and names a weekly dev build for CAM (Path API 1.1 -> 26.x incompatible).
  That is a third-party statement from their docs and **not verified** by us; 13a checks the situation itself.

## Risks (assumptions only before the probe)

1. **Version stability of the API:** the ToolBit/ToolController libraries were rebuilt from 1.0 on; 1.1.4 and 26.3.0 may need different
   ways. The result of 13a decides C1 (reference runtime).
2. **GUI dependency:** some operations/jobs create view providers or import `FreeCADGui`. Check headless run, GUI bridge and Linux/WSL2
   separately. Third-party report: Linux SIGSEGV from `import FreeCADGui` headless (Coin/XML symbol collision); a hint only, not verified.
3. **Unit trap** (as in FEM): numbers without a unit in quantity properties may be read in base units. The server always passes sizes
   as quantities; tests check this.
4. **Post-processor/G-code:** without a target controller no meaningful acceptance (C2). Post-processors run as FreeCAD Python; only
   shipped ones chosen by name may be used, no paths, no free arguments (C4).
5. **Files:** G-code and reports only in the temp directory or an explicitly given target path with no-clobber and atomic writing
   (pattern of `assembly_export_bom`).

## Architecture

- Addon: `freecad_ai_bridge/cam_ops.py`; `import Path`/`CAM` only lazily. 13a delivers only `_probe_runtime()`
  (in `get_capabilities` as `cam_runtime`: `usable`, `module` (Path or CAM), version, available operation types, post-processor list,
  ToolBit library status, `gui_required`, `problems`).
- Server: tools with prefix `cam_`, toolset `cam` **opt-in** (not in the default; enabled with `FREECAD_MCP_TOOLSETS=all,cam`).
  The generic mechanism (`OPT_IN_TOOLSETS` in `schema.py`) exists since 14a; 13b only adds `cam`.
- Shape: **compact** (target 25-30 tools): one operation creator with a type parameter and a schema per type instead of one tool per strategy.
  Final tool count fixed after 13c (C5); `bridge_api_version` stays 0.11.0 while purely additive.
- Processes: post-processor and simulation run in the addon (Python) with a timeout; long runs as a job (`start_batch_job` pattern or own
  job management as in FEM).

## Sub-stages

| Stage | Content | Acceptance (short) |
|---|---|---|
| **13a** | Contract, runtime probe, live gate. Settles: module (Path/CAM), version, headless vs. GUI, operation types, post-processor list, ToolBit API on 1.1.4 and 26.3.0 | `cam_runtime` in `get_capabilities`, native gate `tests/cam_native_feasibility.py`, MCP gate `tests/live_cam_runtime.py`; decision C1; no `cam_` tools |
| **13b** | Job, stock, origin/fixture, safety heights, tool library, ToolController (create, read, change, delete) | job readable, undo/redo, save/reopen, quantities required, error cases with rollback |
| **13c** | 2.5D operations (profile, pocket, face, drilling, engrave; further after C3) and dressups (tags, ramp entry, lead in/out, dogbone, boundary) | per operation a valid toolpath (path length > 0, depths within stock), edits take effect in the next run, invalid reference -> structured error |
| **13d** | Post-processor, G-code export, G-code analysis (bounding box, Z min/max, feed/speed range, time estimate), simulation where headless possible | G-code against nominal geometry (bounding box, depths); warning note per answer; no-clobber, atomic |
| **13e** | Reference tasks CA1-CA3, negative cases, full run, regression | CA1/CA2 without `execute_python` over the real MCP transport, `raw_python=false`; `--stage12-only` green |

Each sub-stage is accepted separately and recorded in `memory.md`/`CHANGELOG.md`; no automatic follow-up stage.

## Matrix

Type: R read, W change the document, J job/process. Tool names were proposals.

| ID | Function | Source | Tool (proposal) | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| C01 | Report the runtime (module, operation modules, post-processors, ToolBit shapes, problems; the FreeCAD version is in `get_capabilities`) | `_probe_runtime` | `get_capabilities.cam_runtime` | R | tested (gate, 1.1.4 and 26.3.0) | 13a | missing parts reported structured, no crash; 17 operation modules/33 posts (1.1.4), 21/41 (26.3.0) |
| C02 | Native feasibility: job + profile operation + GRBL G-code headless | CAM API | `tests/cam_native_feasibility.py` | J | tested (native, 1.1.4 and 26.3.0) | 13a | G-code bounding box X/Y = block +/- tool radius (tolerance 0.05 mm), Z min 0 |
| C10 | Create a job (model, stock, origin, safety heights) | `Path.Job` | `cam_create_job` | W | tested | 13b | job readable, undo/redo, reopen; second job isolated |
| C11 | Read and change job/stock | properties | `cam_inspect`, `cam_edit_job` | R/W | tested | 13b | limited answer; change takes effect in the next run |
| C12 | Create/read/change/delete a tool (endmill, drill, diameter, length, flutes) | ToolBit | `cam_create_tool_controller` (bit in the document; diameter/flutes through `cam_edit_tool_controller` with a replacement bit, one undo step; type not changeable, no library file access) | W | partial | 13b | values against input; quantities required; version API from 13a |
| C13 | ToolController (tool, spindle speed, feed, plunge) | ToolController | `cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_delete` | W | tested | 13b | values against input; speed/feed <= 0 rejected |
| C20 | Create an operation: profile, pocket, face, drilling, engrave, helix, adaptive, slot (depths, step down, step over, side/direction) | CAM operations | `cam_create_operation` (`kind`: profile, pocket, face, drilling; engrave tested; helix, adaptive, slot since 13c part 3) | W | tested (1.1.4 and 26.3.0) for profile/pocket/face/drilling/engrave | 13c | valid toolpath; reference by revision-checked face/edge reference; stale reference -> error |
| C21 | Edit, list, delete operations, order | properties | `cam_edit_operation`, deletion through `cam_delete` | R/W | tested | 13c | effect in the next run; deletion preview |
| C22 | Dressups (tags, ramp entry, lead in/out, dogbone, boundary) | CAM dressups | `cam_add_dressup` (`kind`: tags, ramp_entry, lead_in_out, dogbone, boundary) | W | partial (tested 1.1.4 and 26.3.0) | 13c | measurable path change per dressup (length/points) |
| C30 | Check the job (missing tool, stock, depths outside stock, empty toolpath) | check rules | `cam_check` | R | tested (1.1.4 and 26.3.0) | 13d | negative cases give a usable list; no files written |
| C31 | Choose a post-processor (name from list only), create/export G-code | Post | `cam_export_gcode` | J | tested (grbl, 1.1.4 and 26.3.0) | 13d | file no-clobber, atomic; unknown post -> error; warning note |
| C32 | Analyse G-code (bounding box, Z range, path length, time) | G-code parser | `cam_analyze_gcode` | R | tested (1.1.4 and 26.3.0) | 13d | against nominal geometry and hand calculation |
| C33 | Simulation (material removal), headless if possible | own height field (numpy), not FreeCAD's GUI simulation | `cam_check` (`simulate`) | R | tested (1.1.4 and 26.3.0, Windows) | 13n | analytic cases, cross-check with brute force from the G-code |

## Reference tasks (draft, target values fixed before implementation)

- **CA1 plate with outer contour and pockets (13e):** 100x60x10 mm aluminium stock; outer contour (profile), rectangular pocket 40x20 mm,
  depth 4 mm (pocket), 4 holes (drilling). Nominal: G-code bounding box fits the contour plus tool radius, Z min = depth, hole positions
  against the model. Editing: pocket depth 4 -> 6 mm, tool 6 -> 8 mm diameter take effect in the next run. Undo/redo, reopen.
- **CA2 negative cases:** missing tool, depth below stock, stale face reference, unknown post-processor, existing target file,
  timeout/cancel -> each a structured error, no partial model, no partial file.
- **CA3 part from the core (optional):** flange from PartDesign, mill contour and holes; plausibility only, no machine promise.

## Acceptance criteria (in addition to G)

- CA1/CA2 without `execute_python` over the real MCP transport, `raw_python=false`.
- Toolset gating `cam` (default unchanged 200 tools at that time), schema/contract tests, capabilities report module, version and post-processors.
- Foreign-document isolation and rollback; cancel ends processes; the temp directory is cleaned up.
- Every answer with G-code content carries the note "Not machine-checked".
- Regression: `--stage12-only` stays green; native suite and gates on all promised runtimes (Windows 1.1.4/26.3.0, Linux/WSL2 per C1).

## Open decisions

- **C1 reference runtime:** 1.1.4 and/or 26.3.0; depends on the CAM API. Decided at the end of 13a. If CAM is only viable on 26.3.0,
  the promise is explicitly limited to it (the default stays 1.1.4 for the core).
- **C2 target controller/post-processor (decided 2026-12-10): GRBL.** The target post is `grbl`; whether a real machine exists stays open
  (the G-code is not declared machine-checked anyway). Further reported posts remain selectable by name, only `grbl` is accepted.
- **C3 operation scope:** proposal 2.5D (profile, pocket, face, drilling, engrave); adaptive 2.5D/V-carve/helix/slot/deburr decided after 13a;
  3D (surface, waterline) excluded at that time.
- **C4 post-processor call:** only a name from the reported list, no paths/arguments/scripts; file output only temp or an explicit path (no-clobber).
- **C5 tool count:** compact shape (25-30), opt-in `cam`; not part of the default. Final after 13c.
- **C6 milling scope:** milling only. Turning/laser/plasma stay excluded until the user starts them explicitly.

## Evidence

**13a (2026-12-10), Windows, FreeCAD 1.1.4 (`C:\Program Files\FreeCAD 1.1`) and 26.3.0 (`C:\FreeCAD_26.3`):**
- Native gate `freecadcmd tests/cam_native_feasibility.py` (headless, GUI off): exit 0 and `CAM13A_PASS` on both. Job + profile (outer contour,
  plate 60x40x10, default tool 5 mm) + GRBL post: G-code bounding box X -2.5..62.5, Y -2.5..42.5, Z 0..16 (= block +/- tool radius);
  37 (1.1.4) or 33 (26.3.0) toolpath commands, 60 or 57 G-code lines.
- MCP live gate `tests/live_cam_runtime.py` (own isolated GUI, `raw_python_enabled=false`, default 200 tools, no `cam_` tool):
  exit 0 on 1.1.4 (17 operation modules, 33 post-processors, 15 ToolBit shapes, `usable`, `problems` empty) and on 26.3.0 (21, 41, 15).
- Host tests 90/90; `live_fem_runtime.py` exit 0; `mcp_smoke --contracts-only` exit 0 (own GUI, port 9971).
- Not run: native full suite (`freecad_integration.py`), `--stage12-only`, Linux/WSL2. User GUI not touched.

**Findings for the contract (13a)**
1. **C1 preliminary:** the core path (job, profile, GRBL post) runs on 1.1.4 and 26.3.0 headless **with the same code**. The third-party statement
   that CAM needs a dev build does not apply to this path. For ToolBit editing (13b), further operations and dressups (13c) it
   was still open; C1 becomes final only after 13b/13c.
2. **Version differences:** 26.3.0 additionally has `MillFacing`, `PlanarSurface`, `Flute`, `RotarySurface` and new post-processors
   (`*_legacy`, `haas`, `generic_multi_axis_industrial`, `generic_sheet_cutting`, `masso_g3`, `test`); 1.1.4 has `refactored_*` posts.
   `grbl` exists on both but is the new implementation on 26.3.0 (`grbl_legacy` is the old one). The contract names posts from the
   reported list (C4); G-code differences between `grbl` 1.1.4 and 26.3.0 are not compared yet.
3. **Depths:** a profile on the top face (`Face6`) cuts only at height z=10; for full depth the bottom face (`Face5`) was needed.
   The depth input (`FinalDepth`) is overwritten from the base at recompute; 13c must set depths through the documented way
   and measure the effect on the G-code.
4. **Default tool:** `PathJob.Create` creates a ToolController with a 5 mm default tool (the ToolBit ID is reported in the log); 13b replaces/controls it.
5. **Post call:** `PostProcessorFactory.get_post_processor(job, "grbl").export()` returns sections `(name, G-code)`; on 26.3.0 the log reports
   `Machine '' not found in factory` (warning, no error).
6. **Headless:** `gui_available=false` is enough for job, operation and post. The GUI requirement for dressups/simulation was to be checked in 13c/13d.

**13b (2026-12-10), Windows, FreeCAD 1.1.4 and 26.3.0:** toolset `cam` (opt-in), 6 tools: `cam_create_job`, `cam_inspect`, `cam_edit_job`,
`cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_delete` (preview, then confirmation with `confirmed_objects`). Default 200 tools, `all,cam` 206, all toolsets 244.
- Native gate `test_live_cam_job_native` (job, stock from_base/box/cylinder, controller, error cases without partial model, undo/redo, reopen, foreign document, deletion): OK on 1.1.4 and 26.3.0.
- MCP gate `tests/live_cam_job.py` (port 9981, `all,cam`, 206 tools): exit 0 on both; host tests 93/93; `stage13a`, `stage15a`, `live_bim`, `mcp_smoke --contracts-only` exit 0.
- Not run: native full suite, `--stage12-only`, Linux/WSL2.

**Findings (13b)**
1. CAM code uses `FreeCAD.ActiveDocument`; the executor activates the target document for `cam_ops`.
2. Undo of the job creation leaves the `Stock` object behind (FreeCAD behaviour, reproduced without the bridge); delete through `cam_delete`.
3. The generic `delete_objects` is unsuitable for CAM (deleting a controller would take the job with it, deleting a job leaves orphans); `cam_delete` deletes dependent objects without orphans and protects the machined model.
4. Changing tool values after creation rebuilds the bit body and creates its own "Delete" undo step; therefore diameter/flutes only at creation (bit built with `from_dict`), edit only label, number, speed, direction, feeds.
5. `assignTool=True` in the controller also creates a delete step; the controller is created with `assignTool=False`.
6. Tool type `vbit` fails on 1.1.4 (flutes None), hence only endmill, ballend, bullnose, drill.
7. `shape.BoundBox` follows the GUI triangulation; the stock box is read with `optimalBoundingBox`.
8. Defaults: stock from_base 1 mm margin, clearance height 5 mm, safe height 3 mm; the default controller has speed/feed 0.

**13c part 1 (2026-12-10), Windows, FreeCAD 1.1.4 and 26.3.0:** operations profile, pocket, face, drilling; dressups and engrave were open.
New `cam_create_operation`, `cam_edit_operation` (toolset `cam`: 8 tools, `all,cam` 208, all toolsets 246); `cam_delete` knows operations; `cam_inspect` returns per operation
toolpath figures (commands, cut length, min/max of the cutting moves only; drilling cycles G81-G89 considered).
- Native gate `test_stage13c_cam_operations_native` (hand values: profile outside X -2.5..62.5, Y -2.5..42.5, Z 0; pocket floor Z 6 inside the pocket; face Z 10; hole X/Y 15/20, Z 0; error cases without partial model; edit depth/step over/peck (G83 Q2); undo/redo; reopen; delete operation): OK on both versions. MCP gate `tests/live_cam_job.py` (now with operations) exit 0 on both; host 93/93; regression `stage13a`, `live_bim`, `stage15a`, `mcp_smoke --contracts-only` exit 0.

**Findings (13c)**
1. Depths (`StartDepth`, `FinalDepth`) and `StepDown`/`PeckDepth` hang on stock/tool by expression; a given value must delete the expression first, otherwise it is overwritten at recompute (13a finding 3 clarified).
2. Operations reference the job clone of the model; the API takes the original name and maps to the clone. Faces are checked against count and face type (pocket/face planar, drilling cylindrical); no revision check (topology change -> error only for a face that no longer exists).
3. A pocket with a floor face limits the depth to that face (`final_depth_mm` below it has no effect).
4. An operation without a toolpath is not kept (`operation_failed`).
5. Drilling creates cycles (G81/G83) instead of single moves; peck acts as `Q` in G83.

**13c part 2 (2026-12-11), Windows, FreeCAD 1.1.4 and 26.3.0:** engrave as `kind` of `cam_create_operation` (edge subelements), new `cam_add_dressup` (tags, ramp_entry, lead_in_out, dogbone). Toolset `cam`: 9 tools, `all,cam` 209, all toolsets 247, default 200.
- Native gate `test_stage13c_cam_dressups_native` (engrave Z 8, tags/lead/ramp/dogbone valid with path, `dressed_by` in `cam_inspect`, error cases, undo/redo, delete dressup, deleting the base takes the wrapper): OK on both. MCP gate `tests/live_cam_job.py` (with dressups) exit 0 on both; host 93/93; regression `stage13a`, `stage14a`, `stage15a`, smoke exit 0.

**Findings (13c part 2)**
1. Ramp entry needs feeds > 0 on the ToolController (26.3.0 otherwise aborts with `'HorizFeed' is 0`); `add_dressup` reports `precondition_failed` beforehand.
2. Dressups are own objects, the base operation stays in the operation list (`dressed_by`). Which of the two paths the post-processor outputs was to be checked in 13d.
3. The constructors `RampEntry/LeadInOut.ObjectDressup` differ: 26.3.0 expects `(obj, base)`, 1.1.4 only `(obj)`; the code detects this by signature. The `Create` functions open a task panel and are therefore not used.
4. Tags: 4 automatically set tags on 1.1.4, 5 on 26.3.0; positions are not adjustable (only width, height, angle, radius).
5. Boundary dressup not offered at this point (the probe returned an empty path); dragknife/array/axis map/Z correct out of scope.

**13d (2026-12-11), Windows, FreeCAD 1.1.4 and 26.3.0:** `cam_check`, `cam_export_gcode`, `cam_analyze_gcode`. Toolset `cam`: 12 tools, `all,cam` 212, all toolsets 250, default 200.
- Native gate `test_stage13d_cam_check_export_native` (check findings, grbl export of a plate with a tags dressup: cutting bounding box X -2.5..62.5, Y -2.5..42.5, Z 0; feed 800, speed 10000; no double output; no-clobber, overwrite, error cases without staging leftovers; hand-calculated G-code program with arc and drilling cycle: cut length and depth) OK on both versions. MCP gate `tests/live_cam_job.py` (now with export and analysis) exit 0 on both; host 93/93; regression `stage13a/14a/15a`, smoke exit 0.
- Not run: native full suite, `--stage12-only`, Linux/WSL2. The G-code was checked in no simulator and on no machine.

**Findings (13d)**
1. **GUI hang:** post-processors open a modal G-code editor in the GUI process (`SHOW_EDITOR`, on 1.1.4 the legacy scripts, on 26.3.0 also the new posts); the export then hangs without an error. The export therefore temporarily sets `--no-show-editor` in `PostProcessorArgs` and restores the value afterwards.
2. **Double output:** FreeCAD leaves an operation wrapped by a dressup in the operation list, the post-processor then cuts it twice (measured: G-code length ~ sum of both paths). The export removes the wrapped base operations from the list during the export (before creating the processor, because 26.3.0 takes the list there) and restores it afterwards.
3. `get_post_processor(...).export()` returns sections; the server writes the file itself atomically (no-clobber, `os.link`); a `PostProcessorOutputFile` set on the job is rejected so that the post writes nowhere else.
4. `cam_check` reports errors (no controller/no operation/empty toolpath/post missing), warnings (feed or speed 0, depths outside the block) and notes; the export is refused on errors.
5. The G-code analysis is a text analysis (G0-G3, G20/G21, G90/G91, drilling cycles): time for cutting moves only, without rapids, acceleration and dwell.
6. **C33 simulation:** not implemented in 13d (FreeCAD's material removal simulation needs the GUI simulation view and gives no value checkable headless). Since 13n an own height-field simulation in the addon.

**13e (2026-12-11), Windows, FreeCAD 1.1.4 and 26.3.0:** MCP gate `tests/live_cam_reference.py` (own isolated GUI, `raw_python_enabled=false`, `all,cam`, MCP tools only, no `execute_python`; it is rejected). Exit 0 on both versions.
- **CA1 (plate 100x60x10, pocket 40x20 from Z 6, four 6 mm holes):** model with `part_box`/`part_cylinder`/`boolean_cut`; faces chosen through `list_subelements` by geometry (no fixed numbers). Outside profile with a 5 mm cutter: G-code cutting bounding box X -2.5..102.5, Y -2.5..62.5, Z min 0; pocket floor Z 6; all four hole positions reached down to Z 0 in the G-code (on 1.1.4 as expanded plunges, on 26.3.0 as G81 cycles); spindle speeds 4000/12000. Editing: 8 mm cutter and depth 3 take effect in the next run (X min -4.0, Z min 3); undo restores tool and depth, redo applies them; save, close and reopen keep operations and toolpaths.
- **CA2 (negative cases):** empty job -> export `precondition_failed`, no file; missing face -> `invalid_reference`; drilling on a plane -> `invalid_reference`; start depth below final depth -> `invalid_arguments`; unknown post -> `invalid_arguments` (export and job creation); depth below block -> operation is created, `cam_check` warns `depth_below_stock`; job without controller -> operation `precondition_failed`, check reports `no_tool_controller`; existing target file -> `file_exists`, content unchanged, no staging leftovers in the directory; a foreign document does not see the job.
- **Not covered:** timeout/cancel (operations and export run synchronously and briefly; no background job, hence no cancel path); Linux/WSL2 not checked.
- **Finding:** with several controllers in the job, `Path.Op.*.Create` fails in FreeCAD (`findToolController`, `tc` not set; in the GUI a selection dialog would appear). `cam_create_operation` hides all controllers except the chosen one during creation and restores the list afterwards.
- **CA3:** PartDesign flange (disc R50x10, four 6 mm holes on R35), outer contour and drilling through MCP; contour bounding box +-52.5, all four hole positions in the G-code; exit 0 on 1.1.4 and 26.3.0.
- **Finding:** the bounding box of the toolpath figures (`_path_metrics`) and of the G-code analysis (`_analyze_text`) used only start/end points for arcs; circular paths were reported too small (contour max 37.1 instead of 52.5). Fixed: axis extremes inside the arc are included.

**13c part 3 (2026-12-11), C3 = helix, adaptive, slot:** `cam_create_operation`/`cam_edit_operation` extended by `kind` helix (cylindrical hole faces, direction CW/CCW, step down), adaptive (planar faces, clearing only, side, step over, step down) and slot (exactly one planar face, cut along the longest direction, or exactly one edge); no new tools (tool count unchanged: `all,cam` 212, all 250). Adaptive needs FreeCAD's module `area` (present on 1.1.4 and 26.3.0); the percent property is called `StepOver` (1.1.4, integer) or `StepOverPercent` (26.3.0). Not offered then: adaptive profiling, V-carve, deburr. Evidence: native gate `test_stage13c3_cam_helix_adaptive_slot_native` (toolpath extent, edit, undo/redo, validation without leftovers) and MCP gate `tests/live_cam_reference.py` (function `c3`, incl. export and analysis with arcs) green on 1.1.4 and 26.3.0; host 93/93; `live_cam_job.py` green on both. Not checked: G-code plausibility against a machine, Linux.

**13c part 4 (2026-12-11), tool change and adaptive profiling:**
- `cam_edit_tool_controller` newly has `diameter_mm` and `flutes`. When a value of the attached bit changes, FreeCAD rebuilds the bit body in its own "Delete" undo step; therefore a replacement bit with the new values is built, the old bit with its helper objects is removed first (order as `cam_delete`) and the new one assigned afterwards. Result: one undo step, no leftover objects (finding: if the old bit is removed after assigning, the extra step appears or it stays as a leftover in the document). Operations using the controller are recomputed (toolpaths change); after undo a recompute is needed for correct toolpaths (FreeCAD behaviour).
- `cam_create_operation`/`cam_edit_operation` newly have `operation_type` (Clearing, Profiling; adaptive only). Profiling outside goes around the face (tested); profiling inside gave the same path as clearing on 26.3.0 in the probe and another on 1.1.4: the behaviour comes from FreeCAD and is not normalised.
- Evidence: native gate `test_stage13c4_cam_tool_edit_and_adaptive_profiling_native` (four native CAM tests in total) and MCP gate `c3` (tool edit with undo/redo over MCP, profiling, validation) green on 1.1.4 and 26.3.0; `live_cam_job.py` green on both; host tests green.
- The full run `--stage12-only` was first aborted after 12/50; on 2026-12-11 (state 539899f, Windows, 1.1.4) it ran to 48/50 without failure (3 h time limit), the two missing gates passed individually. Linux re-run 13i-13l (1.1.4 and 26.3.0): 13a, 13b, 13e, 13f grbl/linuxcnc exit 0.

**13c part 5 (2026-12-11), V-carve and deburr:** `cam_create_operation`/`cam_edit_operation` `kind` vcarve (planar faces, depth from the tool angle; needs a V-bit/chamfer tool, otherwise `precondition_failed`) and deburr (faces or edges, `width_mm` = chamfer width, direction CW/CCW; no start/final depth: `invalid_arguments`). `cam_create_tool_controller` newly knows `tool_type` `chamfer` (60 degrees) and `v-bit` (90 degrees); the tool summary reports `cutting_angle_deg`. Finding: shape ID `vbit` fails on 1.1.4 (flutes None), `v-bit` and `chamfer` run on both versions. Deburr has no StartDepth/FinalDepth; `_is_operation`, summary, check and edit handle missing depths. Evidence: native gate `test_stage13c5_cam_vcarve_deburr_native` (7 native CAM tests in total) and MCP gate `c3` green on 1.1.4 and 26.3.0; `live_cam_job.py` green; host green. Not checked: quality of the V-carve path on text/sketches (faces only as base).

**13c part 6 (2026-12-11), thread milling:** `kind` thread_mill in `cam_create_operation`/`cam_edit_operation` (internal threads in cylindrical hole faces, right-hand, climb) with `pitch_mm` (required at creation), `minor_diameter_mm` (default: hole diameter), `major_diameter_mm` (default: minor + 1.0825 x pitch, ISO 60 degrees) and `passes` (1..20); `tool_type` thread-mill for `cam_create_tool_controller`. Pre-checks before any object is created: tool without crest -> `precondition_failed`, tool not smaller than the minor diameter or major <= minor -> `invalid_arguments`. Not implemented: external threads, left-hand threads, thread tables (ThreadName/-Type), lead in/out, tapping (creates G84, GRBL cannot do it). Evidence: native gate `test_stage13c6_cam_thread_mill_native` (8 native CAM tests in total) and MCP gate `c3` green on 1.1.4 and 26.3.0; `live_cam_job.py` and host green. The thread was not checked against real thread gauges or a machine.

**13c part 7 (2026-12-11), boundary dressup:** `cam_add_dressup` `kind` boundary with `region_mm` = [x_min, y_min, x_max, y_max] (document coordinates, required) and `inside` (default true: the toolpath stays in the rectangle; false: only what lies outside). The mask is a box over the whole Z range of the stock (stock Z min - 10 to Z max + 100 mm). Finding on the earlier probe with an empty path: a mask whose top lies exactly on the cutting height cuts nothing out (a cut on the face counts as outside); hence the Z margin. FreeCAD's default stock mask of the dressup is replaced; deleting the dressup (`cam_delete`) removes the mask, no objects remain. A dressup, like the others, is not edited afterwards (delete and create again; see 13k). An already wrapped operation cannot be wrapped a second time directly; the second dressup must take the first as base (FreeCAD behaviour). Rectangular masks only, no arbitrary contours. Evidence: native gate `test_stage13c7_cam_boundary_dressup_native` (9 native CAM tests in total) and MCP gate `c3` green on 1.1.4 and 26.3.0; `live_cam_job.py` and host green.

**13f post-processors (2026-12-11):** gate `tests/live_cam_posts.py --post <name>` (real MCP transport, contour + pocket milling + four holes, check of cutting box, hole positions, mm, spindle speeds). Result per post on 1.1.4 / 26.3.0: **grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie passed on both**. `generic` fails on 1.1.4 (no cutting moves in the export), works on 26.3.0. `marlin` passes on 26.3.0, on 1.1.4 the spindle speeds are missing (Marlin is a 3D printer dialect). `haas` and `masso_g3` exist only in 26.3.0 (passed there, not present in 1.1.4). `get_capabilities.cam_runtime.verified_postprocessors` names the six passed ones; `cam_export_gcode` still exports with other posts but adds the warning "not verified". The target post stays grbl. No machine approval; dialects not checked on controllers.

**13g setups (2026-12-11):** `cam_create_job` and `cam_edit_job` take `fixtures` (1..6 different origins G54..G59, order = output order) and `order_output_by` (Fixture/Tool/Operation); no new tools (212/250). Finding (1.1.4 and 26.3.0): FreeCAD outputs the whole job once per fixture, each with its own G5x line; two fixtures double the cut length (test: 2x, tolerance 0.5 mm). Invalid values (duplicate, G60, empty, unknown order) are rejected before any change; `cam_inspect` reports `fixtures` and `order_output_by`. Limits: the output repeats the same paths per offset (every setup machines the same workpiece at another origin); different operations per setup or rotated model positions are not modelled. `SplitOutput` (several files) is not offered. The effect of `order_output_by` with several tools was not evaluated by a check. Evidence: `test_stage13g_cam_fixtures_native` (10 native CAM tests) and MCP gate `c3` green on both versions; stage13b green; host green.

**13h Linux/WSL2 (2026-12-11):** state `b0ceaa1` (fresh clone, Ubuntu 24.04 under WSL2, FreeCAD 1.1.4 and 26.3.0 AppImages, Python venv with mcp 2.3.0, GUI through WSLg). Gates `live_cam_runtime`, `live_cam_job`, `live_cam_reference` (CA1-CA3, C3 incl. boundary and fixtures) and `live_cam_posts` (grbl, linuxcnc) exit 0 on both versions. Not run under Linux: the complete native CAM test (Windows only), the other four posts, `--stage12-only`.

**13i 3D surface (2026-12-11, user decision: 3D milling with ball end mill, no multi-axis):** `cam_create_operation`/`cam_edit_operation` `kind` surface (planar raster scan, surfaces of any kind, ball end mill recommended) with `step_over_percent` and new `sample_interval_mm` (0.05..10). No new tools (212/250). Findings (1.1.4 and 26.3.0): surface runs without opencamlib (experimental raster path); **waterline is not offered**: the standard algorithm needs opencamlib (`ocl`, not shipped with FreeCAD, waterline therefore gives an empty path; see the correction in 13m), the "Experimental" algorithm gives an empty path on 1.1.4 and only two levels on 26.3.0. A base selection of only the dome face cuts only its upper part (tool Z from about 13 mm instead of 5 mm); select all faces for the whole dome. Rotary scan (4th/5th axis) not offered. High computing time possible (dome 60x60 mm, 1 mm sampling: 3-8 s). Evidence: `test_stage13i_cam_surface_native` (11 native CAM tests: path Z from 5.0 to at most 20.01 mm, coarser step over shortens, undo, rejection of invalid values), MCP gate `c3` and stage13b green on both versions, host green.

**13j posts per version (2026-12-11):** `verified_postprocessors` now depends on the FreeCAD version: the six commonly passed posts (grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie) plus on FreeCAD 26.x generic, marlin, haas and masso_g3 (gate 13f passed there, see 13f). On 1.1.x generic and marlin stay unverified (warning "not verified"), haas and masso_g3 do not exist there. Evidence: gate 13a and native 13d green on both versions.

**13k editing dressups (2026-12-11):** new tool `cam_edit_dressup` (13 CAM tools, 213 with `all,cam`, 251 with all toolsets, default 200). Same fields and per-kind rules as `cam_add_dressup`, the kind stays fixed; invalid values are rejected before any change (not a dressup, option of another kind, empty rectangle, nothing to change). For boundary a new `region_mm` replaces the mask (no leftover in the document), `inside` switches inside/outside. If the change gives an empty path, the dressup stays and a warning names it (undo reverts). Evidence: native tests (boundary: region/inside, tags: width/height, error cases) and MCP gate `c3` green on 1.1.4 and 26.3.0; stage13b checks 213 tools.

**13l operations per setup (2026-12-11):** FreeCAD knows no assignment of an operation to a fixture; each setup is its own job in the same document (for example job 1 `fixtures=["G54"]`, job 2 `fixtures=["G55"]`, each with its own operations and its own G-code file). **Bug fixed:** `cam_create_operation` failed with more than one job in the document ("No job associated with the operation") because FreeCAD cannot determine the job; the operation now gets `parentJob` passed (the fix applies to all operation kinds on 1.1.4 and 26.3.0). Dressups work in the second job. Evidence: `test_stage13g_cam_fixtures_native` extended (second job G55 with profile and tags, export contains only G55, job 1 unchanged), native CAM tests (11) and MCP gate green on both versions.

**13m waterline and feasibility of tapping/simulation (2026-12-21):** `cam_create_operation`/`cam_edit_operation` `kind` waterline (contours of constant Z height of any faces, ball end mill recommended) with `step_down_mm` (level spacing), `start_depth_mm`/`final_depth_mm` and `sample_interval_mm`; `LayerMode` is set to Multi-pass (the default "Single-pass" cuts only one contour at the final depth). No new tools (tool counts unchanged). **Correction to 13i:** OpenCAMLib is shipped with FreeCAD (Python module `opencamlib` 2023.01.11 on Windows 1.1.4/26.3.0 and in the Linux AppImages, not under the name `ocl`); waterline with the algorithm "OCL Dropcutter" therefore gives paths. Evidence: `test_stage13m_cam_waterline_native` (levels Z=5,8,11,14,17, contour shrinks upwards, coarser spacing shortens, undo; green on 1.1.4 and 26.3.0), MCP gate `live_cam_reference.py` (Windows and Linux/WSL2, both versions). **Tapping not implemented:** `Path.Op.Tapping` and the tool `tap` work, but the verified GRBL post does not output the tapping cycle (G84) (only commented G98/G80, no cutting move) and GRBL knows no canned cycles; tapping without effect would be dangerously misleading. Not sensible without a target post with canned cycles (for example LinuxCNC). **Simulation:** stayed excluded then (GUI simulation view, no value checkable headless).

**Tapping (2026-12-28, replaces "tapping not implemented" in 13m):** `cam_create_tool_controller(tool_type="tap", pitch_mm=...)` and
`cam_create_operation(kind="tapping")` (right-hand thread in cylindrical core holes, spindle forward). FreeCAD 1.1.x only and only
export with `linuxcnc` or `fanuc`: feed of every G84 line = pitch x speed is checked before writing. `mach3_mach4`
writes a wrong feed, GRBL knows no G84, on 26.3.0 all posts write F = 60 x pitch (there `unsupported_feature`).
Text check only, not tried on a machine.

**Block A (2026-12-29):** `direction` now also acts on helix (through FreeCAD's cut mode); `allowance_mm` (stock left on the wall) for profile and helix.
On FreeCAD 1.1 the helix also applies an allowance to the inner radius; therefore only with hole radius <= tool diameter + allowance, otherwise `unsupported_feature`.
Evidence: `test_stage13c3_cam_helix_adaptive_slot_native` (G2/G3, 0.3 mm offset) on 1.1.4 and 26.3.0.

**13n material removal simulation (2026-12-30), Windows, FreeCAD 1.1.4 and 26.3.0:** `cam_check` newly has `simulate`, `resolution_mm` (0.02..10 mm) and `operations` (names of operations or dressups); no new tools. Module `freecad_ai_bridge/cam_sim.py` (numpy from FreeCAD: 1.26.4 or 2.5.3).

- **Method:** stock and model are tessellated and rasterised as a height per cell centre (Z map). Every move of the exported toolpaths (dressup instead of the wrapped operation) lowers the cells to the underside of the tool. For flat and ball end mills ramps are solved in closed form too, for torus and cone shapes by bisection; arcs as chords (sagitta 0.003 mm), drilling cycles including positioning moves.
- **Tool shapes:** endmill, ballend, bullnose, drill (point angle), chamfer, v-bit (angle and tip diameter). Thread mill, tap and tapping are skipped (warning `sim_operation_skipped`), on explicit selection rejected with `unsupported_feature`.
- **Result `data.simulation`:** `removed_volume_mm3`; `remaining_on_part` (max, mean, volume, area above tolerance, up to 5 places); `remaining_outside_part` (allowance beside the part projection, waste, hole cores; no error); `gouges` (depth, volume, area, places with operation); `rapid_through_material`; `deeper_than_cutting_edge`; `shank_collisions`; resolution, grid, run time, accuracy note. Gouge, rapid in material and shank collision are errors (`ok=false`); remaining material is information only. Without `simulate` nothing changes; the export does not call the simulation.
- **Tolerances:** 0.05 mm depth; for gouge and rapid the tool may graze 0.02 mm sideways (tessellation, path tolerance).
- **Shank and holder:** shank only if the tool bit has `CuttingEdgeHeight` and `ShankDiameter` and the shank is thicker than the cutting part; otherwise the check "deeper than cutting length" catches the case (drill without cutting length: not checked). Holder, clamps and fixtures are not checked (tool bits have no holder shape).
- **Limits:** a height field knows no undercuts; side holes and overhangs are reported (note in `notes`) but not simulated. Structures narrower than the resolution may be missing; areas and volumes are uncertain by about edge length x half the resolution. Several fixtures are simulated once. No machine model, no deflection. No image or mesh of the result (`cam_check` stays without write access).
- **Bounds:** automatic resolution from 0.1 mm (about 400,000 cells, coarser with much path), at most 4 million cells and 1 million moves, time budget 240 s (then `complete=false` and warning `sim_incomplete`); `check_job` is a long call (600 s).
- **Evidence:** `tests/live_cam_simulation.py` green on both versions. Core (freecadcmd): face milling removes exactly 40x30x2 mm3; pocket corners r^2(1-pi/4); ball groove against circular segment (-0.0007 %); drill cone; gouge 1 mm; rapid; shank; ramps against sampling (at most 0.0012 mm). MCP with real jobs: face milling (removal + rest = 4800 mm3; FreeCAD's zigzag leaves 26.39 mm2 of edge strip, brute force from the G-code 26.41), pocket (11.49 = 11.49 mm2 instead of 5.37 mm2 for corners only, because there is no wall finishing pass), 1 mm too deep -> gouge 1.0 mm, drilling, skipped thread milling, dressup, inside contour, ball finishing of a dome. Simulation run time 0.1-4 s; 480,000 cells with 600 ramps over 400 mm in 3-5 s. Regression: `tests/live_cam_reference.py` (with gouge check) green on both, host 202 tests OK (2 skipped). Not checked: Linux, very large jobs (near the bounds), shank case through MCP.
- **Finding:** `cam_edit_operation` with `final_depth_mm` below the pocket floor did not change the path of a pocket in the probe (FreeCAD probably limits to the face; not examined further).
