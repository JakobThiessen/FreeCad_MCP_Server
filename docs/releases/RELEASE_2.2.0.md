# FreeCAD MCP Server v2.2.0

Additive release on top of 2.1.0. **221 default tools** (219 before), Bridge API **1.0.0** (unchanged); all six opt-in sets together 279 tools.
Update host package and addon together, then restart FreeCAD and the MCP client.

## New

- **`partdesign_enclosure`**: bottom and lid with lip, optional four screw bosses M3-M12, dimensions on a VarSet.
- **`partdesign_screw_connection`**: clearance holes with counterbore in the upper part, core holes in the lower part. No screw bodies.
- **Assembly joints** `distance`, `parallel` and `angle`.
- **`capture_view`**: free viewing direction, section at an axis plane, single objects, picture of a TechDraw page.
- **`techdraw_set_layout`**: `hidden_lines` and `center_marks`.
- Guide for your own part library ([PART_LIBRARY.md](../PART_LIBRARY.md)); no parts are shipped.

## Fixed

- `set_color` and `set_transparency` did not work on `App::Link` (assembly components); integer color values were read as 0..255.
- `list_subelements`, `get_mass_properties`, `measure`, `capture_view` and exports failed with `'PrimitivePy' object has no attribute 'isNull'`
  when the document held a FEM Gmsh mesh (also in 2.1.0).
- `partdesign_pocket` in `execute_batch` asked for `length` with `through_all`, `up_to_first` and `up_to_face`.

## Verification

Release checks on 2026-12-27 and 2026-12-28:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 16 opt-in and multi-agent gates | 16/16 each | 16/16 each |
| Native integration suite | 145/145 each | 145/145 each |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

Stage 12 (both passes) and the gates ran before the last change (drawing options and link colors). After that change the native suite, smoke
and host tests ran again on both platforms, and Stage 12 ran one pass on Windows (33/33 each); one outdated test about link colors was
updated and rerun. Host tests and Ruff pass. Not run: the mouse gate `stagec7d_mouse`.

## Known limits

- FEM results are solver observations, not a strength approval. BIM specialist parts carry no structural design or standards check.
- Not implemented: CAM tapping and simulation; no test on a real machine. G-code is not machine-checked.
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../../CHANGELOG.md).
