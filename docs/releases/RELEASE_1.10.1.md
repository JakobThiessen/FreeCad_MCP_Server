# FreeCAD MCP Server v1.10.1

Bug fix release. **219 default tools** (unchanged), Bridge API **0.12.0** (unchanged). MCP SDK `mcp[cli]>=2.3.0,<3`. Update host package and addon together;
the fix is in the addon.

## Fixed

- **`sketch_set_constraint_value` reported success although a later feature became invalid**, for example a width below two fillet radii. It now fails with
  `recompute_failed`, names the broken objects and keeps the old value ([contract](../CONTRACTS.md)). A model that was already broken can still be changed.
  Callers that relied on the old success answer now get an error.

## Verification (`run_stage12_parallel.py --workers 3 --passes 2`, real MCP transport, raw Python off)

| Runtime | Result | Time |
|---|---|---|
| FreeCAD 1.1.4, Windows | **66/66** | 1327 s |
| FreeCAD 26.3.0, Windows | **66/66** | 2197 s |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **66/66** | 1498 s |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **66/66** | 1705 s |

Also: host tests 169/169; full native suite 139/139 on both versions, on Windows and Linux (WSL2); opt-in gates for BOM, CAM 13a/13b/13e/13f, BIM 14a and FEM 15a-15d
on both versions (Windows); local `ci_freecad_smoke` 9/9 on both versions (Windows).

## Known limits

- Other sketch changes (geometry edits, new dimensions, `sketch_set_constraint_mode`) do not check later features; use `lint_document` or `inspect_document`.
- `execute_batch` still accepts its Part operations when only `basic` is loaded.
- The opt-in gates were not run under Linux for this release. Native Linux machines, Flatpak and macOS are untested.
- Not implemented: tapping, CAM simulation, a test on a real machine; FEM result view. FEM results are solver observations, not a strength approval.
  G-code is not machine-checked.

Details: [CHANGELOG.md](../../CHANGELOG.md), [docs/CONTRACTS.md](../CONTRACTS.md).
