# FreeCAD MCP Server v2.8.0

Release on top of 2.7.0. **229 default tools** (unchanged; everything new is an option of an existing tool), Bridge API
**1.0.0** (unchanged). Update host package and addon together, then restart FreeCAD and the MCP client.

## Changed behaviour (please read)

- `find_tools` (search mode) also understands German sentences and words from other CAD programs.
- `reaction_forces` and `reaction_sum_n` count only the full load. Before, runs with several load steps (for example with
  `yield_curve`) added up every step and reported values that were too large.

## New

- **Drawing check:** `techdraw_inspect_page(check=true)` reports missing overall sizes, circles without diameter, lost
  dimensions, overlaps and empty title block fields.
- **Freeform:** `part_surface(kind="points")` builds a smooth surface through a grid of points, optionally as a solid.
- **Regenerate:** `part_regenerate` also covers standard parts, weld seams and blend surfaces.
- **Sheet metal:** `sheetmetal_bend_table` adds flange lengths, the bend lines in the flat pattern and a suggested bend
  order.
- **CAM simulation:** `cam_check(simulate=true)` removes material as a height field and reports left material, gouges,
  rapids through material, too deep cuts and shank collisions.
- **FEM contact:** `fem_create_mesh(joint="separate")` with constraint kind `contact` (lift-off, sliding, friction).
- **Exchange:** USD export (ASCII, no extra library) and Rhino `.3dm` export and import as triangle meshes.

## Fixed

- `part_surface` kind `blend` often failed between curved or shifted faces; the solver now uses more support points and a
  second attempt.

## Known limits

- Drawing check: partly heuristic; it lists what it does not check and is no proof of a complete drawing.
- Bend order: a rule of thumb from the geometry, not checked against a press brake.
- Blend between faces at right angles still fails and is refused.
- Point surfaces are fixed copies and do not follow later changes.
- CAM simulation: height field only, so no undercuts; no holder and no clamps; thread mills and tapping are not simulated.
- FEM contact: flat faces without a gap, static analysis only; lift-off converges slowly and less reliably on fine meshes.
- USD is export only. `.3dm` holds meshes only (no NURBS) and needs the optional library `rhino3dm`
  (`pip install --target <folder> rhino3dm` with FreeCAD's Python version, then `FREECAD_MCP_PYLIBS=<folder>`).
- Tool search: of 40 independently written German sentences the right tool was among the first five for 28 (before the
  last additions to the word list), of 40 English ones for 38.
- Standard parts: dimensions still not compared with the standard documents themselves (see the 2.7.0 notes).
- FEM results are solver observations, not a strength approval. G-code is not machine-checked. No test on a real machine.
- The mouse gate `stagec7d_mouse` was not repeated. Native Linux machines, Flatpak and macOS are untested.

## Verification

Release checks on 2026-12-30:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 27 opt-in, headless and multi-agent gates | 27/27 each | 27/27 each (see below) |
| Native integration suite | 155/155 each | 155/155 each |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

On Linux the full run had three failures: the new simulation gate looked for `freecadcmd` at the Windows place (both
versions; path fixed in the test) and the token gate failed once on 26.3.0 with a connection error. The simulation gate
then passed on both versions and the token gate three times in a row; the full run was not repeated. Host tests pass on
both systems. Ruff found four unused names during the Windows run; they were removed and Ruff passes (not installed in
the Linux environment). The sheet metal gate ran with the real SheetMetal add-on on all four combinations.

Details: [CHANGELOG.md](../../CHANGELOG.md).
