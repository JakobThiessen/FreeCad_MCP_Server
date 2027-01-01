# FreeCAD MCP Server v1.4.0

CAM milling as a new **opt-in toolset `cam`** (stage 13). Bridge API **0.11.0 is unchanged**; the release is purely additive (no contract change, no migration).
The **200 default tools are unchanged**; BIM, FEM, `procurement` and `cam` stay opt-in. MCP SDK `mcp[cli]>=2.3.0,<3`.

**Generated G-code is not machine-checked.** It is an observation about the modelled job, not a released program. Check it in a simulator and against the
target controller before use.

## Highlights

- **Toolset `cam`** (`FREECAD_MCP_TOOLSETS=all,cam`, 13 tools, 213 in total; `cam` alone = 85): `cam_create_job`, `cam_edit_job`, `cam_inspect`,
  `cam_create_tool_controller`, `cam_edit_tool_controller`, `cam_create_operation`, `cam_edit_operation`, `cam_add_dressup`, `cam_edit_dressup`,
  `cam_check`, `cam_export_gcode`, `cam_analyze_gcode`, `cam_delete`.
- **Jobs:** stock, fixtures G54-G59 (up to 6, output in the given order), output order (fixture/tool/operation); one job per clamping for
  different operations per setup.
- **Operations:** profile, pocket, face, drilling, engrave, helix, adaptive (incl. profiling), slot, V-carve, deburr, thread milling, and 3D `surface`
  finishing with a ball-end mill (planar raster; works without opencamlib).
- **Dressups:** tags, ramp entry, lead in/out, dogbone, boundary (clip to a rectangle); edit later with `cam_edit_dressup`.
- **G-code:** export with a postprocessor (target GRBL) and analysis of exported G-code (`cam_analyze_gcode`).
  Verified postprocessors on both FreeCAD versions: grbl, linuxcnc, mach3_mach4, fanuc, centroid, smoothie; on FreeCAD 26.x also generic, marlin, haas,
  masso_g3. `get_capabilities` lists them (`cam_runtime.verified_postprocessors`); any other post exports with a warning.
- **Fix:** `cam_create_operation` failed with more than one job in a document ("No job associated with the operation"); operations are now created with the
  explicit parent job.

Tool counts: 200 default, 213 with `all,cam`, 251 with all opt-in sets (`all,bim,fem,procurement,cam`).

## Verification

| Runtime | Check | Result |
|---|---|---|
| FreeCAD 1.1.4, Windows | `--stage12-only` (real MCP transport, raw Python off) | **50/50** (48 in one run until the 3 h limit of the runner, the last two gates `stage12b_techdraw` and `stage12b_core` run separately, twice each) |
| FreeCAD 1.1.4 and 26.3.0, Windows | native suite | **109/109** each |
| Windows | host tests | **93/93** |
| FreeCAD 1.1.4 and 26.3.0, Windows | CAM gates 13a, 13b, 13e (reference tasks CA1-CA3), 13f (per postprocessor) | all passed |
| FreeCAD 1.1.4 and 26.3.0, Linux (WSL2, Ubuntu 24.04) | `--stage12-only` | **50/50** each (1 h 07 min / 1 h 13 min) |
| FreeCAD 1.1.4 and 26.3.0, Linux (WSL2, Ubuntu 24.04) | native suite | **109/109** each |
| FreeCAD 1.1.4 and 26.3.0, Linux (WSL2) | CAM gates 13a, 13b, 13e, 13f (all verified postprocessors: 6 on 1.1.4, 10 on 26.3.0) | all passed |

## Known limits

- Not implemented: waterline (needs opencamlib), tapping, simulation, rotary/multi-axis, probing, machine connection. No real-machine check (C33).
- `--stage12-only` was not rerun on FreeCAD 26.3.0 under Windows for this release (last full run with 1.2.x); it passed 50/50 on 26.3.0 under Linux.
- The effect of the output order with several tools was not evaluated. Selecting only part of a dome's faces limits the surface path to those faces.
- Native Linux machines, Flatpak and macOS are untested. Results of the FEM tools are solver observations, not a strength approval.

Details: [docs/CAM.md](../CAM.md), [docs/CONTRACTS.md](../CONTRACTS.md), [CHANGELOG.md](../../CHANGELOG.md).
