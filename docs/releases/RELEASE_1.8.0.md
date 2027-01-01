# FreeCAD MCP Server v1.8.0

Additive release: **218 default tools** (210 in 1.7.0), Bridge API **0.12.0** (unchanged, no migration). BIM, FEM, `procurement`, `cam` and `coordination`
stay opt-in (all six sets together 274 tools). MCP SDK `mcp[cli]>=2.3.0,<3`.

## Highlights

- **Part primitives:** `part_wedge` (ten sizes in mm), `part_helix` (pitch, height, radius, cone angle, left-handed, at most 1000 turns) and `part_shapestring`
  (text as planar faces; the font shipped with FreeCAD or an explicitly named absolute `.ttf`/`.otf`/`.ttc` file, checked before use). `part_extrude` now also
  takes a compound that consists only of faces, so ShapeString text can be extruded to solid letters.
- **`compare_document_state`** (toolset `core`, read-only): compares a saved `.FCStd` file with the open document per object (volume, area, optional mass,
  bounding box, centre of mass, face and edge counts, object list). The file is read as an archive; nothing is opened, recomputed or written.
  Objects are matched by name, so a rename counts as removed and added.
- **Tool annotations:** every tool carries a title and the MCP hints read-only, destructive, idempotent and open-world (`src/freecad_mcp/annotations.py`).
- **VarSet:** `create_varset`, `edit_varset`, `inspect_varset` (design variables with units, one undo step per edit).
- **`get_console_log`:** read-only, bounded access to the Report view with level, cursor and text filter. FreeCAD stores no message level, so the level is
  derived from keywords (`level_source: text_heuristic`).
- **3MF and IGES** in `exchange_export` and `exchange_import`; IGES import sews loose faces to a solid when they form a closed shell.
- **Test and docs:** new Stage 12 gate `part_additions` (30 gates, 60 tasks); README sections on FreeCAD versions updated for FreeCAD 26.3.0 (final release 2026-12-03).

## Verification (`run_stage12_parallel.py --workers 3 --passes 2`, real MCP transport, raw Python off)

| Runtime | Result | Time |
|---|---|---|
| FreeCAD 1.1.4, Windows | **60/60** | 1590 s |
| FreeCAD 26.3.0, Windows | **60/60** | 2311 s |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **60/60** | 1366 s |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **60/60** | 1703 s |

Also: host tests 162/162; full native suite 125/125 on FreeCAD 1.1.4 and 26.3.0 (Windows) and on both versions under Linux (WSL2); counter gates (BOM, CAM 13a-13f, BIM 14a, FEM 15a-15d)
exit 0 on 1.1.4 and 26.3.0 (Windows); local `freecad-smoke` 9/9 on both versions; GitHub Actions `test`, `codeql` and `freecad-smoke` green on commit 528626a.

## Known limits

- Not implemented: tapping, CAM simulation, a test on a real machine; FEM result view; BIM fence and specialist parts (B19); external addons.
- The counter gates were not run under Linux. More than two agents and locks across users are untested. Native Linux machines, Flatpak and macOS are untested.
  FEM results are solver observations, not a strength approval. G-code is not machine-checked.

Details: [CHANGELOG.md](../../CHANGELOG.md), [docs/CONTRACTS.md](../CONTRACTS.md).
