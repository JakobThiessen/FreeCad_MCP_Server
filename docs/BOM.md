# Properties and bill of materials (BOM): proposal and acceptance contract

**English** | [Deutsch](BOM.de.md)


As of 2026-12-08, matrix status, plan M11 and M4a 2026-12-15. **Status: M1 (properties), M2 (core BOM) and M3 (checks, totals, spreadsheet, JSON; opt-in `procurement`) implemented and tested on FreeCAD 1.1.4 (Windows).**
Open at that time: run on 26.3.0 and Linux, full run `--stage12-only` on the final state (see "Evidence and open points"), release 1.3.0 only on order.
M4 (XLSX, TechDraw parts list M11): **the plan for M11 (sub-stages M4a-M4c) was presented on 2026-12-15; D1-D5 confirmed as proposed; M4a (table), M4b (balloons) and M4c (picture check, Linux) implemented and tested on 2026-12-15; `--stage12-only` deliberately postponed (full run only at the end)**, see "M4: TechDraw parts list (M11)".
The user ordered the implementation on 2026-12-08 (rebuild of PR 3 with the proposals E1/E5 below as the default).
Basis: [AGENTS.md](../AGENTS.md), [COVERAGE.md](archive/COVERAGE.md), [ACCEPTANCE.md](archive/ACCEPTANCE.md),
[CONTRACTS.md](CONTRACTS.md), [memory.md](../memory.md).

## Reason and origin

Pull request 3 by `calebcsimmons` ("Add custom property creation and Assembly BOM CSV tools",
branch `feat/add-properties-and-bom-tools`, state 2026-12-04) proposes:
`add_properties` (typed custom properties), `assembly_create_bom` (native
`Assembly::BomObject`) and `assembly_export_bom` (CSV). The user answered the author on 2026-12-05 and was waiting
for feedback. **If the contribution is adopted, authorship is kept** (Caleb's commits or
`Co-Authored-By`, mention in CHANGELOG and release text).

**Implementation (2026-12-08, E3):** rebuilt on the maintainer's branch instead of taking the PR commits (PR 3 has conflicts after stage 14/15).
Caleb's idea, input checks and the structure of `add_properties`, `create_bom` and `export_bom` are adopted and adjusted; mentioned in CHANGELOG,
CONTRACTS, README and release text. Only the user closes, comments on or merges the PR.

Assessment of the PR code (2026-12-05, read only): conventions followed, strict input checks, atomic CSV writing,
no free Python. Not mergeable as it stood because of: Bridge API raise 0.11.0 to 0.12.0 without need
(new tools had not raised the API before), version collision, missing native tests/MCP gate/docs, no proof
on FreeCAD 26.3, `export_bom` without a transaction check.

## Reading rules and limits

- Platform as for the core: FreeCAD 1.1.4 (reference) and 26.3.0, Windows and Linux (WSL2), real MCP stdio transport,
  `raw_python` off. `execute_python` does not count as acceptance.
- Status values as in COVERAGE: present, partial, missing, tested, excluded.
  Codes: R = read, W = change the document, F = file I/O.
- Evaluations (mass, cost) are **calculation on model data**, no promise about strength, manufacturing or
  price. Cost/schedule planning is excluded in BIM (BIM.md); this proposal applies to mechanical assemblies only.
- No new Python dependency in the default. XLSX only if a library is cleanly bundled or optional.

## Matrix

| ID | Function | Code | Origin | Status | Target stage | Toolset |
|---|---|---|---|---|---|---|
| M01 | `add_properties`: create typed properties (string/bool/integer/float/enumeration), group, docs, choice values | W | PR 3 | tested (1.1.4, 26.3.0) | M1 | default |
| M02 | `remove_properties`: remove dynamic properties (own, unmanaged only) | W | new | tested (1.1.4, 26.3.0) | M1 | default |
| M03 | Property set "procurement" in one call (PartNumber, Manufacturer, Description, Material, Supplier, SupplierURL, UnitCost, Currency, DatasheetURL, ProcurementStatus) | W | new | tested (`preset="procurement"`) | M1 | default (option of M01) |
| M04 | `assembly_create_bom`: native `Assembly::BomObject`, columns, optionally under the assembly's BomGroup | W | PR 3 | tested (1.1.4, 26.3.0) | M2 | default (Assembly) |
| M05 | `assembly_get_bom`: return rows structured (no file), paging | R | new | tested (1.1.4, 26.3.0) | M2 | default (Assembly) |
| M06 | `assembly_export_bom`: CSV; new delimiter (`,` `;` `\t`) and encoding (utf-8, utf-8-sig), overwrite protection, atomic | F | PR 3 + new | tested (1.1.4, 26.3.0) | M2 | default (Assembly) |
| M07 | BOM check: missing/duplicate part number, quantity 0, missing material, parts without entry | R | new | tested (`procurement_check_bom`) | M3 | opt-in `procurement` |
| M08 | Write the BOM into a spreadsheet object (parametric, existing spreadsheet tools) | W | new | tested (`procurement_bom_to_spreadsheet`) | M3 | opt-in `procurement` |
| M09 | Totals: total mass (density x volume), cost total (price x quantity) per assembly | R | new | partial (cost/numeric columns; no density x volume) | M3 | opt-in `procurement` |
| M10 | XLSX/JSON output | F | new | tested (1.1.4, 26.3.0; XLSX with the standard library, no dependency) | M3 (JSON), 2026-12-16 (XLSX) | opt-in `procurement` |
| M11 | Parts list/balloons on the technical drawing (TechDraw) | W | new | tested (M4a-M4c, 1.1.4/26.3.0 Windows and Linux; stage-12 full run postponed) | M4a-M4c | default (TechDraw) |
| M12 | Cut lists, fastener catalogues | - | idea | excluded (niche) | - | - |

Sub-stages: **M1** properties (M01-M03), **M2** core BOM (M04-M06), **M3** evaluation and checks (M07-M10 without XLSX),
**M4** XLSX and TechDraw (M10 XLSX, M11). M1 and M2 were the target for 1.3.0; M3/M4 only after an own decision.

## Acceptance criteria (per sub-stage)

For every sub-stage: host tests (contract, forwarding, tool count), native tests in an own GUI, MCP gate over the
real transport, run on FreeCAD 1.1.4 **and** 26.3.0, then `--stage12-only` without regression, docs (COVERAGE,
CONTRACTS, README, CHANGELOG, memory).

**M1 (properties):**
1. Create one property of each type; values can then be set and read with `set_properties` (round trip).
2. Error cases: existing name, managed name, invalid name, duplicate names in the call, empty/duplicate choice values,
   group/doc length; no error leaves a partial result.
3. Atomicity: an error in entry N undoes entries 1..N-1; `undo`/`redo` restore or remove properties
   (to be checked, not assumed).
4. Save, close, reopen: properties, type, group, choice values and values are kept.
5. `remove_properties` removes only dynamic properties; managed and built-in ones are rejected.

**M2 (core BOM):**
1. Assembly with at least 3 different parts, one of them several times and one in a subassembly: quantities, index and
   names match the known construction; `.` columns (auto fill) deliver the set property values.
2. `assembly_get_bom` and the CSV agree row by row (umlauts, comma, line break and quotes in the value).
3. CSV: delimiter and encoding as requested; an existing file without `overwrite` stays unchanged; an error while
   writing leaves no partial file; a foreign open transaction leads to `transaction_conflict`.
4. `assembly_export_bom` opens no document transaction (pure file I/O); `create_bom` supports undo/redo.
5. The BOM survives save and reopen; a changed property is visible in `get_bom` after recompute.
6. Path rules as for the other exports (absolute path, existing target folder, ending `.csv`).

**M3/M4:** fix criteria before starting (see "For confirmation" E4).

## Toolset decision

- The default tools grow with M1/M2 from 194 to 199 (`add_properties`, `remove_properties`, `assembly_create_bom`,
  `assembly_get_bom`, `assembly_export_bom`); M03 is an option of `add_properties`. Number and contract tests are fixed with
  the implementation.
- Project maxim: opt-in only for tools with additional runtime (BIM: IfcOpenShell, FEM: ccx/Gmsh) or
  an own subject area. Properties and native assembly BOM need none of this and therefore belong in the default.
  Checks, totals and table formats (M07-M10) are proposed as opt-in `procurement` so that the default
  stays small (many tools worsen the use in MCP clients).
- No Bridge API raise for M1/M2 (precedent BIM/FEM). Package version 1.3.0 is set by the maintainer at merge.

## Implementation and deviations from the proposal (2026-12-08)

- Implemented: M01, M02, M03 (`preset="procurement"`), M04, M05, M06, M07 (`procurement_check_bom`), M08 (`procurement_bom_to_spreadsheet`), M09 partly (`procurement_summarize_bom`, cost/numeric columns,
  **no mass from density x volume**: the BOM knows names, not objects; mass through a numeric column `.Mass`), M10 JSON only at that time (`assembly_export_bom(format=json)`). Not implemented then: M10 XLSX, M11 (TechDraw parts list:
  needs its own acceptance, a plain text block would not be a real table), M12 (excluded). Additionally: `set_properties_bulk` (one call over several objects) and the fix for subassemblies.
- **No API raise**, default 200 tools (194 + 6), `core` 72; toolset `procurement` opt-in (+3, `all,procurement` = 203).
- **Finding: the BOM is a snapshot.** After a property change it stays old even after `recompute_document`; only `touch` plus recompute of the BOM object rewrites the cells.
  The PR's `export_bom` (`document.recompute()`) would therefore have exported stale values. New: `refresh` (default `true`) for `get_bom`/`export_bom`.
- **Refresh outside the undo history:** as its own transaction an undo led to an empty BOM (measured natively). The refresh is derived data, updates only this
  object (`doc.recompute([bom])`) and needs no foreign open transaction (`transaction_conflict`). The earlier wording "export opens no transaction"
  therefore applies to both modes; `refresh=false` does not change the document at all.
- **`get_bom` reads cells instead of the TSV output** (`exportFile`): the TSV file does not quote; values with quotes or line breaks would be lost. Consequence: `rows` are
  texts/numbers, the column Index is text, Quantity a number.
- **Additions to the proposal:** `refresh`, paging, `delimiter`/`encoding` (E5: comma stays default), `empty_bom`, formula warning for cells with `=`, `+`, `@`.
- **Existing bug fixed:** `assembly_add_component` with an assembly as source failed on 1.1.4 (`'Assembly.AssemblyLink' object has no attribute 'LinkTransform'`); the line had never been tested.
  Fix: set `LinkTransform` only if present; `Assembly::AssemblyLink` counts as a component (`inspect_assembly`, `check_collisions`). In the BOM the subassembly is its own row (index 4) with its parts (4.1).
- **Findings for the evaluation:** if a part lacks the property entirely, FreeCAD writes a localised placeholder ("N/A", German "Keine Angaben") instead of an empty cell; `check_bom` knows both and `missing_markers`.
  The native BOM evaluates property text with a leading `=` as a formula. A spreadsheet emptied in place stays empty after undo (like the BOM), so `overwrite` replaces the object.

## Evidence and open points (as of 2026-12-08)

Tested on FreeCAD 1.1.4, Windows (final state see `memory.md` and CHANGELOG): host 90/90, native suite 98/98 (+3: `test_m1_custom_properties_native`, `test_m2_assembly_bom_native`,
`test_m3_bom_procurement_bulk_json_native`), MCP gate `tests/live_bom.py` (real stdio transport, raw Python off, toolsets default/`core`/`all,procurement`).
Mapping to the criteria: M1.1-M1.5 and M2.1-M2.6 natively and in the gate (subassembly through `assembly_add_component`).
Open at that time: 26.3.0, Linux/WSL2, release 1.3.0, PR answer.

## M4: TechDraw parts list (M11) - plan (2026-12-15, documentation only at that point)

Goal: for an assembly with a native BOM (`assembly_create_bom`) MCP creates a drawing with a
**parts list table** and **balloons** whose numbers match the column Index of the BOM.
The result is documented drawing annotation, not a standards check (DIN EN ISO 7200/6433 is not promised).
XLSX (M10) is not part of this plan (see D3).

### Runtime probe (2026-12-15, `freecadcmd` 1.1.4 headless, own throw-away document, user GUI untouched)

- `Assembly::BomObject` is derived from `Spreadsheet::Sheet`. `TechDraw::DrawViewSpreadsheet` (`Source`, `CellStart`, `CellEnd`,
  `TextSize`, `Font`, `LineWidth`, `TextColor`) creates a native SVG table on the page from it (`Symbol` filled, umlauts and
  quotes kept, status `Valid`). The table is thus bound parametrically to the BOM: no text block solution needed.
- `TechDraw::DrawViewBalloon`: `SourceView`, `Text`, `OriginX`/`OriginY` (`App::PropertyDistance`, anchor point), `X`/`Y` (bubble position),
  `BubbleShape` (Circular, None, Triangle, Inspection, Hexagon, Square, Rectangle, Line), `EndType` (Filled arrow, Open arrow, Tick, Dot,
  Open circle, Fork, Filled triangle, None), `ShapeScale`, `KinkLength`. Creatable headless, status `Valid`.
- `DrawViewPart.projectPoint(Vector)` maps a model point to view coordinates (box centre (55, 5, 5) -> (55, 5, 0) looking +Z).
  The anchor per component can thus be computed. Scale/rotation are tested in M4b (see "M4b implemented").
- Save and reopen keep balloon text, `SourceView`, anchor and table source.
- **Findings for the contract:** the anchor is a stored value and does not follow model changes by itself. The BOM is a
  snapshot (see above), so the table shows new values only after a BOM refresh. Not checked at that time: FreeCAD 26.3.0, Linux, GUI display,
  PDF export, a view of an assembly with links as `Source`.

### Proposed tools (default toolset, TechDraw group; number after D1)

| Tool | Code | Content |
|---|---|---|
| `techdraw_create_bom_table` | W | `doc_name`, `page_name`, `bom_name` (BomObject or any spreadsheet), `x`, `y` (paper mm), optional `cell_range` (default: used range, limit 200 rows x 26 columns), `text_size`, `line_width`, `refresh` (default `true`, refresh as `assembly_get_bom`), `name`. Result: reference, rows/columns, header, table size in mm, warning on overlap with title block/paper edge. |
| `techdraw_create_balloons` | W | `doc_name`, `page_name`, `view_name`, `bom_name`, `items` (`"all"` or a list of index values), `level` (`top`/`detail`, see D2), `placement` (`auto` or per index `{x, y}`), optional `anchors` per index (override in view mm), `shape`, `end_type`, `text_size`. One transaction. Result: balloons with index, component(s), anchor, position; list `not_in_view` (component not a source of the view) and `anchor_unverified` (anchor could be hidden). |
| `techdraw_update_bom_annotations` | W | Refresh of the BOM, recompute of the table, re-anchoring of the balloons created through MCP (marker as read-only property `MCPBomIndex`/`MCPBomSource`, as with leaders); bubble position stays unless `relayout=true`. Reports removed indices (balloon orphaned, not silently deleted) and new indices without a balloon. |

Additions to existing tools: `techdraw_inspect_page` lists tables (source, range, size) and balloons (text, anchor, position,
source); `techdraw_set_layout` also moves balloons/tables (`view_name` = their name). Deletion through `delete_object`. No
Bridge API raise (as BOM/CAM).

**Mapping index -> component:** through the assembly structure that produced the BOM (same rules as `assembly_get_bom`, incl.
subassembly and repeated parts). Anchor = projected centre of the bounding box of the first visible instance in global position; with several
instances one balloon (default). Visibility (hidden/visible) is not guaranteed; the override `anchors` exists for that.
**Auto layout:** bubbles on a frame outside the projected view box, sorted by the angle of the anchor, minimum distance
(bubble diameter + 2 mm), not outside the paper; what does not fit goes into `unplaced` instead of silently overlapping.

### Sub-stages

- **M4a table:** `techdraw_create_bom_table`, inspection/layout for tables, refresh behaviour. Native tests, host contract.
- **M4b balloons:** `techdraw_create_balloons`, `techdraw_update_bom_annotations`, anchors with scale and rotation, auto layout.
- **M4c acceptance:** MCP gate `tests/live_bom_drawing.py` (real stdio transport, raw Python off), FreeCAD 1.1.4 and 26.3.0 Windows,
  Linux/WSL2, native full suite, `--stage12-only` without regression, docs (COVERAGE, CONTRACTS, README EN/DE, CHANGELOG, memory).

### Acceptance criteria M4 (reference: assembly from M2 with 3 parts, one twice, one subassembly)

1. **Table = BOM:** the cells of the table (from `Symbol`/inspection) match `assembly_get_bom` row by row, incl. umlaut,
   comma, quotes; SVG and PDF export of the page contain the header and all index values.
2. **Balloons:** exactly one balloon per requested index; text = index; with known placements the anchor lies within
   0.5 mm (paper) of the analytically projected component centre, also at view scale 1:2 and rotation 90 degrees; bubbles
   do not overlap and lie on the paper.
3. **Changes:** a property change (for example Description) appears in the table after `techdraw_update_bom_annotations`; after
   moving a component and updating the anchor follows (within 0.5 mm), the bubble position stays; removed component -> balloon
   reported as orphaned, not deleted.
4. **Errors without partial result:** unknown index, view unrelated to the assembly (`not_in_view`, no balloon), BOM of another
   assembly, empty BOM, range over the limit, page without template, foreign open transaction (`transaction_conflict`).
5. **Undo/redo:** every creating tool is one undo step; redo restores the table or all balloons completely.
6. **File round trip:** save, close, open keeps table, balloons, anchors and MCP markers; update works afterwards.
7. **Visual check:** screenshot/PNG of the page in the GUI, table and bubbles readable (once per runtime, image in `%TEMP%`).
8. **Platform:** FreeCAD 1.1.4 and 26.3.0 (Windows), Linux/WSL2 at least 1.1.4; no regression in `--stage12-only`.

### Risks

- A view of an assembly with `App::Link`/`AssemblyLink` as source: whether TechDraw projects it in 1.1.4 and 26.3.0 is to be
  checked natively first in M4a; otherwise source = parts of the assembly (known way from stage 10).
- Projection runs asynchronously (`_finish_projection`); anchors before the end of projection would be wrong.
- The table's look depends on font/column widths of the sheet (`columnWidths`); no promise about typographic standard form.
- 26.3.0 may have changed property names or enumerations of `DrawViewBalloon` (probe first, then contract).

### Decisions D1-D5 (confirmed by the user as proposed with "M4a starten" on 2026-12-15)

- **D1 toolset:** three new tools in the default (200 -> 203) or in `procurement`? Proposal: default, because drawing and BOM are already default.
- **D2 level:** balloons only for the top BOM level (`4`) or also parts of the subassembly (`4.1`)? Proposal: `top` as
  default, `detail` as an option.
- **D3 XLSX (M10):** separate and later (own dependency `openpyxl` needed). Proposal: not part of M4.
- **D4 multiple instances:** one balloon per index (proposal) or one per instance?
- **D5 release order:** accept M4a and M4b separately, M4c at the end; release only after M4c and only on order.

### M4a implemented (2026-12-15)

- New: `techdraw_create_bom_table` (default, toolset `techdraw`; default 200 -> 201, `all,procurement` 204, `all,bim` 224, `all,fem` 213, `all,cam` 214, all opt-in sets 252;
  `core` 72 unchanged). `techdraw_inspect_page` returns `tables`; `techdraw_set_layout` moves tables and allows `scale`. No Bridge API raise (0.11.0).
  Contract: [CONTRACTS.md](CONTRACTS.md) (TechDraw table), coverage I03f in [COVERAGE.md](archive/COVERAGE.md).
- **Deviation from the plan:** instead of `text_size` alone, `row_height` (default 7 mm) determines the scale; `text_size` (default half the row height), `line_width`.
  Overlap with the paper edge is an error (`layout_out_of_paper`) instead of a warning; title block/views are not checked (warning).
- **Findings (FreeCAD 1.1.4, confirmed in 26.3.0):** (1) TechDraw prints table units as 96 dpi pixels: printed size = units x scale x 25.4/96 mm
  (measured in the GUI SVG export; without the factor every table would be computed 3.78 times too large). (2) X/Y is the table centre (export: 299.84 | 200.0 mm for nominal 300 | 200).
  (3) A BOM refresh resets column widths and row heights to 100 x 30 units, hence no column widths on the BOM; a default BOM with 13 columns is 303 mm wide at 7 mm
  row height (fits A3 landscape, not A4) - fewer columns through `assembly_create_bom(columns=...)` or `cell_range`.
  (4) An empty spreadsheet gives no valid range (now `empty_bom`). (5) After opening a file the page needs `techdraw_update_page` before `inspect_page` accepts the views (existing behaviour).
- Evidence: host 94/94; native `test_m4a_techdraw_bom_table_native` on 1.1.4 and 26.3.0, native full suite 110/110 on 1.1.4 (26.3.0 not as a full run);
  MCP gate `tests/live_bom_drawing.py` (real stdio transport, raw Python off) exit 0 on 1.1.4 and 26.3.0. Criteria 1 (table = BOM, SVG/PDF export), 4 (errors without partial result, foreign
  transaction natively only), 5 (undo/redo), 6 (round trip) met for the table; 2/3 (balloons, re-anchoring) belong to M4b; 7 (picture check) and 8 (Linux, `--stage12-only`) to M4c.

## For confirmation (state of the proposal; E1/E3/E5 decided by the order on 2026-12-08)

- **E1:** M1 and M2 as a basic function (default toolset)? (Proposal: yes.)
- **E2:** `procurement` as an opt-in toolset for M3, later? (Proposal: yes, only on an own order.)
- **E3:** adoption of PR 3: reworked by Caleb or by the maintainer on an own branch keeping
  authorship?
- **E4:** fix criteria for M3/M4 (mass from material/density, currency, XLSX dependency, TechDraw parts list) only
  when M1/M2 are accepted.
- **E5:** default CSV delimiter: comma (as the PR) or `;` for German Excel installations? (Proposal: comma as
  default, `;` as an option.)

## Procedure on release

1. Check open pull requests/issues again (AGENTS.md), read PR 3.
2. Branch from `main`; adopt or rebase the code of PR 3 (keep the author), discard the PR's API raise and package version.
3. M1, then M2 with tests, docs, gates on 1.1.4 and 26.3.0; `memory.md`/`CHANGELOG.md` per sub-stage.
4. Release 1.3.0 only after a full `--stage12-only` on both runtimes (Windows, Linux) and on order.

### M4b implemented (2026-12-15)

- **Tools** (default toolset `techdraw`, default then 203 tools): `techdraw_create_balloons(doc_name, page_name, view_name, bom_name, items=null, assembly_name=null, positions=null, anchors=null, shape="Circular", end_type="Dot", shape_scale=1, refresh=true, name="Balloon")`
  and `techdraw_update_bom_annotations(doc_name, page_name, bom_name, refresh=true, relayout=false)`. `techdraw_inspect_page` lists `balloons`; the balloons carry the read-only
  markers `MCPBomIndex/MCPBomName/MCPBomSource/MCPViewName/MCPAssembly`; a lost source reference (`SourceView`) gives `drawing_reference_lost`.
- **Anchor:** first component of the BOM row (mapping through the label of the linked object, D4 = one balloon per index), anchor = projected bounding box centre (`Shape.BoundBox.Center` of the link) relative to
  the projected `getGeometricCenter()` of the view, stored as `OriginX/OriginY` (unrotated, unscaled view mm, Y up). Paper position = view centre + R(rotation) * scale * origin;
  the bubble (`X/Y`) is only scaled, not rotated. Override per index through `anchors` (global mm). Top level only (D2); nested rows (`3.1`) are reported in `skipped_nested`.
- **Layout:** bubbles on a frame around the drawn geometry, sorted by anchor direction, minimum distance diameter + 2 mm (radius 6.28 mm at `shape_scale` 1, conservative), inside the paper;
  `positions` (paper mm) per index override. Not placeable: `unplaced` (`no_room`, `out_of_paper`); rows that cannot be mapped: `unmatched` (`component_not_found`, `ambiguous_name`, `no_shape`). Hiding/overlap with other drawing objects is not checked.
- **Update:** `techdraw_update_bom_annotations` refreshes BOM and tables and carries anchor and index text of the MCP balloons along by the BOM name; the bubble position stays (unless `relayout=true`).
  Dropped/ambiguous rows: `orphaned` (balloon stays), rows without a balloon: `rows_without_balloon`.
- **Findings:** TechDraw 26.3.0 draws bubbles as Bezier curves with about 8.7-9 mm diameter (1.1.4: about 12.6 mm, text "1"); the anchor points (point ends) agree on both versions to under 0.35 mm with the analytic projection.
  After the BOM refresh the assembly (view source) is touched; it is now recomputed directly afterwards, otherwise the page check reports `geometry_not_ready`.
- **Evidence:** native `test_m4b_techdraw_balloons_native` (anchors analytic at scale 1/0.5 and rotation 0/90, export SVG points/bubbles, error cases without leftovers, foreign transaction, undo/redo, update follows the model, renamed row -> orphaned, outdated number -> renumbered,
  save/open, lost source reference) green on 1.1.4 and 26.3.0; MCP gate `tests/live_bom_drawing.py` (`check_m4b`) green on both; host 95/95; native full suite 111/111 on 1.1.4.
- **Open:** multiple instances per index are not implemented.

### M4c acceptance (2026-12-15)

- **Picture check (criterion 7):** A3 drawing with front and iso view of an assembly (plate, 2 screws, washer), balloons and BOM table, SVG export rendered with headless Edge and looked at: numbers 1-3 and table correct, leader points on the parts, everything on the paper. (A Qt offscreen render showed the bubble texts as squares: font artefact of the renderer, the SVG contains the texts.)
- **Known limits:** if two anchors lie almost on top of each other (washer and plate in the front view), the leaders cross and the bubbles crowd; leaders can cross geometry (no hidden-line check). Remedy: `positions`/`anchors`.
- **Linux/WSL2 (criterion 8, part 1):** Ubuntu 24.04, copy ~/repo140; `live_bom_drawing.py` exit 0 and native `test_m4*` (2 tests) green on 1.1.4 and 26.3.0.
- **Postponed:** `--stage12-only` and further full runs by user decision until more functions are implemented.

### M11 addendum: nested levels (2026-12-15)

- `techdraw_create_balloons(..., level="top"|"detail")`: `detail` additionally labels the rows of subassemblies (`3.1`, `3.2.1`, ...). Anchor = bounding box centre of the component in the subassembly, in global coordinates through the chained link placements (`_row_point`); `items` may name indices such as `"3.1"` (with `top` still `invalid_arguments`). `skipped_nested` is empty with `detail`.
- `techdraw_update_bom_annotations` carries nested balloons along by the BOM name on the level "nested" (same name in two subassemblies = `ambiguous_name`, the balloon stays as `orphaned`); `rows_without_balloon` contains nested rows as soon as a nested balloon exists.
- Limit: the placement of the assembly itself (`assembly.Placement`) is not included in the chain, as already for the top rows.
- Evidence: native `test_m4b_techdraw_balloons_native` (anchor `3.1` analytic at scale 0.5 / rotation 90, update, errors) on 1.1.4 and 26.3.0, gate `live_bom_drawing.py` (subassembly `Pack`) on both, host 51/51 in test_tool_contracts.
