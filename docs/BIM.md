# BIM/Arch: coverage matrix and acceptance contract (stage 14)

**English** | [Deutsch](BIM.de.md)


As of 2026-12-03. **Status: core 14a-14e tested (overall acceptance 2026-12-03, see CHANGELOG/memory.md).
B16-B18 are implemented since 2026-12-16 as `bim_create_element` (see the rows), B19 and fence (makeFence) since 2026-12-27 as `bim_create_specialist`. The row statuses below apply per sub-stage.**
The text keeps the draft character of the plan: scope and the open decisions (section "For confirmation") had to be confirmed by the
user before 14a began (as in stage 1).
Basis: [AGENTS.md](../AGENTS.md), [COVERAGE.md](archive/COVERAGE.md), [ACCEPTANCE.md](archive/ACCEPTANCE.md)
(common rules G, exchange X), [CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Reading rules and limits

- Platform as for the core: FreeCAD 1.1.4 (reference), Windows, GUI bridge, real MCP stdio transport.
  No free Python execution as a way out; `execute_python` does not count as acceptance.
- Status values as in COVERAGE: present, partial, missing, tested, excluded.
- Codes: R = read, W = change the document, F = file I/O.
- All lengths in mm, angles in degrees (core convention). Elevation through level placement in mm.
- **Excluded:** structural verification, building code/standard conformity, FEM, cost/schedule planning (4D/5D),
  Bonsai/Blender compatibility, third-party BIM workbenches. Valid Arch geometry is no professional
  promise (AGENTS: no safety/strength promises).
- Existing core tools (`set_properties`, `set_placement`, `delete_objects`, `measure`,
  `create_sketch`, `draft_create_element`, `exchange_export`, `capture_view`, `techdraw_*`) are
  reused instead of rebuilt; BIM tools only for Arch-specific semantics.

## Runtime evidence (2026-12-02, headless `freecadcmd` 1.1.4, own process, throw-away documents in TEMP)

| Check | Result |
|---|---|
| FreeCAD | 1.1.4 (build 20260928) |
| `Arch` module | importable; 38 `make*` functions (list below) |
| IfcOpenShell | **0.8.4** bundled |
| Wall from a Draft line 4000 mm, width 200, height 2800 | volume 2 240 000 000 mm^3 = 4000*200*2800 (exact), `IfcType=Wall` |
| Level (`makeFloor`) + Building (`makeBuilding`) | created |
| IFC export (`importers.exportIFC.export`) | 2520 bytes, schema **IFC4**, contains IfcProject, IfcBuilding, IfcBuildingStorey, IfcWall (no IfcSite) |
| IFC import (`importers.importIFC.insert`) | **fails:** `'Settings' object has no attribute 'USE_BREP_DATA'` (same cause as FreeCAD issue 33854; so also under 1.1.4, not only 1.1.1) |
| NativeIFC (`nativeifc.ifc_tools`) | present (`create_document`, `convert_document`, `save`, `get_ifcfile`); import path **not** checked |

`Arch.make*` functions in 1.1.4: make2DDrawing, makeAxis, makeAxisSystem, makeBuilding, makeBuildingPart,
makeComponent, makeCompoundFromSelected, makeCurtainWall, makeEquipment, makeFace, makeFence, makeFloor,
makeFrame, makeGrid, makeIfcSpreadsheet, makeMaterial, makeMultiMaterial, makePanel, makePanelCut,
makePanelSheet, makePipe, makePipeConnector, makeProfile, makeProject, makeRailing, makeRebar,
makeReference, makeRoof, makeSchedule, makeSectionPlane, makeSite, makeSpace, makeStairs,
makeStructuralSystem, makeStructure, makeTruss, makeWall, makeWindow, makeWindowPreset.

Consequence: IFC **export** is viable on 1.1.4; IFC **import** through the legacy importer is not.
The round-trip criterion (contract X) therefore must not build on the legacy import (decision E3).

## Architecture (proposal, with decisions E1/E2)

- Addon: new module `freecad_ai_bridge/bim_ops.py`; `import Arch` only lazily inside the operations, so that
  FreeCAD runs unchanged without the Arch/BIM workbench. Capabilities report Arch and IfcOpenShell versions.
- Server: tools with prefix `bim_`, own toolset `bim` in `OPTIONAL_TOOLSETS`
  ([schema.py](../src/freecad_mcp/schema.py)).
- **Migration (E1):** the default of `FREECAD_MCP_TOOLSETS` is "all tools". A new toolset `bim` would silently
  enlarge the default tool list (194 at that time). Proposal: `bim` is **not** part of the default, only enabled with
  `FREECAD_MCP_TOOLSETS=all,bim` or `...,bim` until stage 14 is accepted; `get_capabilities`
  names the toolset. Then a new decision about the default.
- Batch (`execute_batch`): only operations named in the contract; BIM creators like the existing creators
  with result references and rollback. References by name (as in Draft), no silent reassignment.

## Matrix

Target stages: 14a structure and walls, 14b openings, slabs, roof, stairs, 14c spaces, quantities, editing,
evaluation, 14d IFC export/inspection/round trip, 14e overall acceptance. Optional elements separately (14x).
Tool names were proposals; grouping follows `draft_create_element` (one family with `kind`).

### Building structure

| ID | Function | Arch source | Tool (proposal) | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| B01 | Create project, site, building, level, hierarchy | makeProject/makeSite/makeBuilding/makeFloor/makeBuildingPart | `bim_create_structure` | W | tested (14a, 2026-12-02) | 14a | hierarchy Project>Site>Building>Level readable; level heights 0/3000 mm; containment via inspect |
| B02 | Assign elements to a level/building and release them | Group/`Additions` | `bim_set_containment` | W | tested (14a, 2026-12-02) | 14a | assign, move, undo/redo; target is not a level -> structured error |
| B03 | Axes, axis systems, grids | makeAxis/makeAxisSystem/makeGrid | `bim_create_axes` | W | tested (14b-2 axes, 14b-3 axis system `bim_create_axis_system` and grid `bim_create_grid` incl. unequal cells `row_sizes`/`column_sizes`, 14c-4) | 14b | axis spacing against nominal size; wall can be aligned to it |
| B04 | Read/inspect the hierarchy | Arch objects | `bim_inspect` | R | tested (14a, 2026-12-02) | 14a | limited answer (no full dump): type, IfcType, level, host, material, quantities |

### Elements

| ID | Function | Arch source | Tool | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| B10 | Wall: from line/sketch/Draft wire (centre/left/right), from two points, from a solid | makeWall | `bim_create_wall` | W | tested (14a; alignment Left of a +X base lies on -Y) | 14a | straight wall 4000x200x2800 -> V=2.24e9 mm^3 (confirmed in the runtime evidence); alignment left/centre/right shifts the centre line by t/2 |
| B11 | Change wall parameters later (width, height, alignment, base line) | wall properties | `bim_edit_element` | W | tested (14c-1: wall/structure; level edit open) | 14c | height 2800->3000 -> V=2.4e9; undo/redo; read-only/invalid values rejected |
| B12 | Window/door incl. preset and wall host | makeWindow/makeWindowPreset | `bim_create_opening` | W | tested (14b-1) | 14b | opening 1000x1200 in a wall t=200 reduces V by 2.4e8; window outside the wall -> error |
| B13 | Column/beam/slab as Structure with IfcType preset | makeStructure/makeProfile | `bim_create_structure_element` | W | tested (14b-1) | 14b | column 300x300x3000 -> V=2.7e8; slab 6000x4000x300 -> V=7.2e9 |
| B14 | Roof (from profile/wire, pitch) | makeRoof | `bim_create_roof` | W | tested (14b-2/14b-3; slope via rise run*tan(angle), per edge incl. gable 90 degrees) | 14b | pitch 30 degrees: face normal against nominal; invalid profile -> error |
| B15 | Stairs (length, width, number of steps) | makeStairs | `bim_create_stairs` | W | tested (14b-2/14b-3; straight and U stairs with intermediate landing; Arch offers no corner/spiral stairs natively = limit) | 14b | step count/height against level difference; rise/tread reported |
| B16 | Railing (on stairs), fence | makeRailing/makeFence | `bim_create_element` (`kind=railing`), `bim_create_specialist` (`kind=fence`) | W | tested (1.1.4, 26.3.0) | 14x | fence volume exact (sections shortened by the post width), 3 sections / 4 posts |
| B17 | Curtain wall, panel, frame | makeCurtainWall/makePanel/makeFrame | `bim_create_element` (`kind=curtain_wall|panel|frame`) | W | tested (1.1.4, 26.3.0) | 14x | panel volume exact, curtain wall/frame extent and volume > 0 |
| B18 | Equipment | makeEquipment | `bim_create_element` (`kind=equipment`) | W | tested (1.1.4, 26.3.0) | 14x | box volume and extent exact |
| B19 | Special elements: truss, pipe/pipe connector, rebar, structural system, panel cut/sheet | each make* | `bim_create_specialist` | W | tested (MCP, 1.1.4, 26.3.0) | 14x | pipe, hollow pipe, rebar, structural system nominal volume exact; connector shortens pipes; truss height; cut/sheet dimensions and fill ratio; error case leaves nothing; undo/redo |

### Spaces, material, editing

| ID | Function | Arch source | Tool | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| B20 | Space from boundaries | makeSpace | `bim_create_space` | W | tested (14c-2: wall ring/solid; open ring -> error) | 14c | space 5800x3800 inside -> area 22.04 m^2 against nominal; open boundary -> error |
| B21 | Assign material and multi-layer material | makeMaterial/makeMultiMaterial | `bim_set_material` | W | tested (14c-1) | 14c | layer thicknesses add up to the wall width; unknown material -> error |
| B22 | Set/read IFC type and IFC properties | IfcType/IfcProperties | `bim_set_ifc` | W/R | tested (14c-1; effect in the export 14d open) | 14c | IfcType change takes effect in the export (14d); invalid IfcType -> error with a choice list |
| B23 | Manage host/opening relations (Additions/Subtractions) | Component | `bim_set_hosting` | W | tested (14b-1) | 14b | release window -> wall volume full again |
| B24 | Delete elements with dependencies (window when deleting the wall) | -- | existing `delete_objects` + preview | W | tested (14c-2: BIM containers do not count as dependency, wall base goes with it) | 14c | preview names follow-on objects; rollback on error |

### Evaluation and output

| ID | Function | Arch source | Tool | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| B30 | Quantities (area, volume, length, count) per element/level/building | Shape/Component | `bim_quantities` | R | tested (14c-1) | 14c | sum of wall volumes against single volumes; analytic nominal |
| B31 | Schedule/evaluation as spreadsheet | makeSchedule | `bim_create_schedule` | W/R | tested (14c-2: count/volume/length/area against B30; 14c-4: row filter `kind`/`ifc_type`/`material`; IFC properties as columns not natively possible = limit) | 14c | row count/sums against quantities B30 |
| B32 | Section plane and 2D view | makeSectionPlane + TechDraw | `bim_create_section_plane`, `bim_create_section_view`, existing `techdraw_*` | W | tested (14c-2: section regions/width; 14c-4: `bim_create_section_view` = DrawViewArch on a TechDraw page, rendered only in a GUI session) | 14c | section through a wall shows wall width 200; PDF/SVG via the existing export |
| B33 | Views/screenshot | existing | `capture_view`, `set_view` | R | present | -- | core, no new work |

### IFC

| ID | Function | Source | Tool | Type | Status | Stage | Check criterion |
|---|---|---|---|---|---|---|---|
| B40 | IFC export (IFC4) | `importers.exportIFC` | `bim_export_ifc` | F | tested (14d: IFC4, hierarchy, types, volume against model, no-clobber/overwrite, error cases) | 14d | 2520 bytes/IFC4 in the evidence; target: entity count per type against the model, hierarchy, quantities; no-clobber/overwrite as X |
| B41 | Inspect an IFC file (without FreeCAD import): schema, entities per type, hierarchy, quantities | IfcOpenShell (read) | `bim_inspect_ifc` | R/F | tested (14d: schema, entities per type, structure, volume; broken file -> `invalid_ifc`) | 14d | export from B40 is read; broken/foreign file -> structured error |
| B42 | Import IFC into a document | legacy importer broken, NativeIFC unchecked | `bim_import_ifc` (NativeIFC, E3 spike passed) | F | tested (14d: geometry-only project object, volume against IFC; loss list in the result) | 14d | see E3; report inadmissible conversion/information loss explicitly (X) |
| B43 | IFC round trip (export -> inspect/import -> compare) | B40+B41(+B42) | `bim_export_ifc` + `bim_inspect_ifc` + `bim_import_ifc` | F | tested (14d: export -> inspect -> import, volume equal to 0.5 %; import geometry only) | 14d/14e | entity and quantity comparison, unit mm, loss list |

## Reference tasks

- **BA1 room with openings (14a-14c):** level 0 (z=0) and 1 (z=3000); four walls t=200, h=2800 on
  a rectangle of 6000x4000 (centre line), slab 6000x4000x300, one window 1000x1200 and one
  door 900x2100 in different walls. Nominal: single wall 4000 long V=2.24e9 mm^3; window/door openings
  with void 1000*1200*200=2.4e8 and 900*2100*200=3.78e8 mm^3 (to be verified in 14b against real Arch booleans,
  otherwise correct the nominal with a reason). Editing: wall height 2800->3000, move the window.
- **BA2 two storeys (14b/14c):** BA1 plus upper floor, stairs, roof, one space per level, schedule.
- **BA3 IFC export/inspection (14d):** BA1/BA2 to IFC4, compare entities and quantities through `bim_inspect_ifc`
  with the model, inspect the file again.

## Acceptance criteria (in addition to G)

- All BA without `execute_python` through the real MCP transport, `raw_python=false`.
- Create, edit, error cases (invalid reference, wrong type, wall without base, window without
  host, space without closed boundary), undo/redo, rollback without partial models, save, FCStd reopen,
  second change after reopen (as A1-A3).
- Analytic nominal volumes/areas/heights with tolerances from G; quantities B30 match single measurements.
- Foreign-document isolation and batch rollback with two documents for at least `bim_create_wall`.
- Tool schema/contract tests (required fields, argument passing, toolset gating `bim`), `get_capabilities`
  reports the Arch/IfcOpenShell version and missing modules as a structured answer instead of a crash.
- IFC: export valid (IfcOpenShell opens it, schema IFC4), hierarchy/types/quantities against the model, loss and
  version limits documented in CONTRACTS. A round-trip promise only to the extent E3 defines.
- Regression: existing gates (`--stage12-only` 50/50) stay green; the default tool count stays 194 (E1).

## For confirmation (open decisions)

- **E1 toolset/default: CONFIRMED (2026-12-02, user): `bim` is opt-in and not in the default.** `all` remains
  "all previous sets" (194 tools); BIM only through `all,bim` or `bim`. Implementation as the first step of 14a in a new chat.
  Note: a parallel chat checked whether FEM can also be integrated as an opt-in toolset; the toolset mechanics
  (`enabled_toolsets`, meaning of `all`) should then be decided uniformly for opt-in sets (bim, possibly fem).
- **E2 CONFIRMED (2026-12-02):** 14a-14e in the core (B01-B04, B10-B15, B20-B23, B30-B32, B40-B43); B16-B19 as 14x
  later/optional, rebar/pipe/truss not in the core.
- **E3 CONFIRMED (2026-12-02): NativeIFC spike in 14d.** The legacy importer is broken on 1.1.4. The spike checks the
  NativeIFC import path; its result decides the import promise. Fallback: only export plus the reading
  `bim_inspect_ifc`, import explicitly not promised. An own IfcOpenShell reader (c) is not planned.
- **E4 CONFIRMED (2026-12-02): IFC4.** IFC2x3/IFC4.3 not promised.
- **All decisions E1-E4 are confirmed; 14a can start in a new chat.**

## State of evidence at plan time

Only plan and runtime probe at the time of writing: nothing implemented, no tools registered, no MCP gate, no change to
server or addon. The probe ran in a separate `freecadcmd` process; the user's GUI session was not
touched. The row statuses above record what was implemented and tested afterwards.
