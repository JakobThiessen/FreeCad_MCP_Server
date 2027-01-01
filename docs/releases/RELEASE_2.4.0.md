# FreeCAD MCP Server v2.4.0

Release on top of 2.3.0. **227 default tools** (unchanged), Bridge API **1.0.0** (unchanged).
Update host package and addon together, then restart FreeCAD and the MCP client.

## Changed behaviour (please read)

- `cam_export_gcode` with several tools and a post that cannot change tools (GRBL) now writes **one file per tool**
  (`name_1_T1.nc`, `name_2_T2.nc`, ...); `path` itself is not created. `split_tools=false` keeps the single file and warns.
- `fem_set_material` defines the whole material on every call: leaving out `yield_curve` removes plasticity.

## New

- **Sheet metal** (opt-in `FREECAD_MCP_TOOLSETS=all,sheetmetal`, 13 tools): base plate and ready-made shapes, solid to sheet,
  flanges, hems, folds, cutouts, reliefs, formings, bend table (CSV) and flat pattern (DXF). It needs the third-party
  [SheetMetal workbench](https://github.com/shaise/FreeCAD_SheetMetal) (LGPL-2.1), installed once by you; nothing is downloaded
  automatically. Guide: [SHEETMETAL.md](../SHEETMETAL.md).
- **FEM** (no new tools, new parameters): large deflections, stationary and transient heat with thermal stress, plasticity
  (`yield_curve`) and ideally glued parts (`shape_names`, `parts`). Guide and limits: [FEM.md](../FEM.md).
- **Pictures:** `capture_view` draws CAM toolpaths.
- **Sketches:** `create_sketch(z_up=true)` for XZ/YZ sketches with +Z up.
- **Demos:** five runnable examples in [demos](../../demos/).

## Fixed

- Views of single objects, sections and free directions were tilted.
- CAM jobs with `linuxcnc`, `fanuc` and other posts failed on FreeCAD 26.3.0.

## Verification

Release checks on 2026-12-28:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 20 opt-in, headless and multi-agent gates | 20/20 each | 20/20 each (7 runs repeated) |
| Native integration suite | 152/152 each | 152/152 each (1 test repeated) |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

Host tests and Ruff (Windows) pass after adding the missing changelog entry. Both full runs were executed at the same time on one
machine. In the Linux run seven gate runs and one native test failed: timeouts and refused connections, one of them a FEM status query
that took longer than 30 s while loading 30 time steps, and one tolerance that was too tight for a pair of equal mode frequencies
(0.0155 Hz apart at 209 Hz). The FEM gate now polls again, the tolerance is 0.1 %; the failed tests then passed when run one after
another. Not run: the mouse gate `stagec7d_mouse`.

## Known limits

- FEM results are solver observations, not a strength approval. Plasticity is for loading only; no contact and no dynamics.
- Sheet metal: no bend order and no collision check with the press; thinning of formings is an estimate; no part was checked
  against a really bent piece.
- G-code is not machine-checked; no test on a real machine. No CAM material removal simulation.
- New CAM toolpaths may not show in the FreeCAD window until the document is saved and reopened.
- A call that takes longer than 30 s in the FreeCAD window returns `execution_timeout` although it may still finish; this happens
  mainly on a loaded machine. Check the document before repeating the call.
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../../CHANGELOG.md).
