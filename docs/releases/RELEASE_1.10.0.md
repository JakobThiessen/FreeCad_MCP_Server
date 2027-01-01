# FreeCAD MCP Server v1.10.0

**219 default tools** (unchanged), Bridge API **0.12.0** (unchanged). No existing call changes. BIM, FEM, `procurement`, `cam` and `coordination` stay opt-in
(all six sets together 275 tools). MCP SDK `mcp[cli]>=2.3.0,<3`. Update host package and addon together.

## Highlights

- **PartDesign results say what a step did:** `volume_change` (mm^3; 0 means the feature changed nothing, for example a pocket beside the part) and
  `bounding_box` (exact bounds in Body coordinates, mm) ([contract](../CONTRACTS.md)).
- **A small toolset for normal parts:** `FREECAD_MCP_TOOLSETS=basic` loads 44 tools (documents, batch, profile sketches, PartDesign, selection, STEP/STL).
  Add whole areas as needed, e.g. `basic,assembly` or `basic,sketch`. The default still loads all tools.
- **The assistant learns what is not loaded:** with any reduced tool list the server names the missing areas and how to add them, in its MCP instructions and in
  `get_capabilities`. It cannot load them itself; the MCP server has to be restarted.

## Fixed

- The source package no longer picks up local `.claude` folders (the 1.8.0 source package on GitHub was replaced for the same reason).

## Verification (`run_stage12_parallel.py --workers 3 --passes 2`, real MCP transport, raw Python off)

| Runtime | Result | Time |
|---|---|---|
| FreeCAD 1.1.4, Windows | **66/66** | 2564 s |
| FreeCAD 26.3.0, Windows | **66/66** | 3589 s |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **66/66** | 1889 s |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **66/66** | 2098 s |

Also: host tests 169/169; full native suite 138/138 on both versions, on Windows and Linux (WSL2); opt-in gates for BOM, CAM 13a/13b/13e/13f, BIM 14a and FEM 15a-15d
on both versions (Windows); local `ci_freecad_smoke` 9/9 on both versions (Windows).

## Known limits

- Whether an assistant follows the notice about missing tools depends on the client and the model; only its delivery is tested.
- `execute_batch` still accepts its Part operations when only `basic` is loaded.
- `sketch_set_constraint_value` reports success even if a later feature becomes invalid; check with `lint_document` or `inspect_document`.
- The opt-in gates were not run under Linux for this release. Native Linux machines, Flatpak and macOS are untested.
- Not implemented: tapping, CAM simulation, a test on a real machine; FEM result view. FEM results are solver observations, not a strength approval.
  G-code is not machine-checked.

Details: [CHANGELOG.md](../../CHANGELOG.md), [docs/CONTRACTS.md](../CONTRACTS.md).
