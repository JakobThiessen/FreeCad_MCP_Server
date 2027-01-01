# FreeCAD MCP Server v2.1.0

Additive release on top of 2.0.0: two new tools and one bug fix. **219 default tools** (unchanged), Bridge API **1.0.0** (unchanged);
all six opt-in sets together 277 tools. Update host package and addon together, then restart FreeCAD and the MCP client.

## New

- **`fem_show_results`** (opt-in `fem`): picture of the deformed mesh coloured by von Mises stress or displacement, with the legend values.
- **`bim_create_specialist`** (opt-in `bim`, also as a batch operation): fence, truss, pipe, pipe connector, rebar, structural system, panel cut and panel sheet.

## Fixed

- `list_objects` and `list_objects_page` failed with `'PrimitivePy' object has no attribute 'isNull'` when the document held a FEM Gmsh mesh (also in 2.0.0).

## Verification

Release checks on 2026-12-27:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| Native integration suite | 139/139 each | 139/139 each |
| 16 opt-in and multi-agent gates | 16/16 each | 16/16 each |
| `freecad-smoke` (local) | 9/9 each | not run |

Host tests and Ruff pass. Not run: the mouse gate `stagec7d_mouse`.

## Known limits

- FEM results are solver observations, not a strength approval. BIM specialist parts carry no structural design or standards check.
- Not implemented: CAM waterline, tapping and simulation; no test on a real machine. G-code is not machine-checked.
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../../CHANGELOG.md).
