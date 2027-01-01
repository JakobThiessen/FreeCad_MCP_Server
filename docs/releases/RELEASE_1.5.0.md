# FreeCAD MCP Server v1.5.0

Additive release: **209 default tools** (200 in 1.4.0), Bridge API **0.11.0 unchanged**, no contract change, no migration. BIM, FEM, `procurement` and `cam`
stay opt-in (`all,bim` 233, `all,fem` 221, `all,cam` 222, all opt-in sets 261). MCP SDK `mcp[cli]>=2.3.0,<3`.

## Highlights

- **TechDraw bill of materials:** `techdraw_create_bom_table`, `techdraw_create_balloons` (also on nested levels), `techdraw_update_bom_annotations`.
- **Analysis:** `get_mass_properties` (mass, centre of mass, inertia, principal axes per object or group).
- **Assembly:** `assembly_create_exploded_view` / `assembly_update_exploded_view` (radial, axis, manual); balloons work on an exploded view.
- **Parameter study:** `run_parameter_study` (up to 200 runs, rolled back, optional `apply_run`).
- **Modelling:** `part_surface` (filling, geom-fill, sections, extend), `partdesign_shapebinder`.
- **BOM:** `assembly_export_bom(format="xlsx")` using only the standard library (numbers as numbers, text never as formula).
- **BIM (opt-in):** `bim_create_element` for panel, curtain wall, frame, equipment and stair railing.
- **MCP prompts and resources:** `freecad_workflow`, `review_model`, `freecad://guide/workflows|errors|toolsets`.
- **Tests only:** Stage 12 snapshots are rounded and the draft gate ignores inexact bounding boxes (known flake on 26.3.0, see CHANGELOG).

## Verification (`--stage12-only`, real MCP transport, raw Python off)

| Runtime | Result |
|---|---|
| FreeCAD 1.1.4, Windows | **50/50** |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **50/50** |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **50/50** |
| FreeCAD 26.3.0, Windows | **50/50** |

Also: host tests 97/97; new features each with a native test on 1.1.4 and 26.3.0; gates 13a, 13b, 14a, 15a-15d, BOM M1/M2/M4 and `mcp_smoke --contracts-only` on 1.1.4.
The full native suite and the gates on 26.3.0 were not rerun for this release.

## Known limits

- Not implemented: CAM waterline (needs opencamlib), tapping, simulation; FEM result view; BIM fence and specialist parts (B19); external addons (Sheet Metal, Gears, Fasteners).
- One FreeCAD crash (heap error `0xc0000374`) was seen once on Windows 1.1.4 in gate `geometry`; not reproducible.
- Native Linux machines, Flatpak and macOS are untested. FEM results are solver observations, not a strength approval.

Details: [CHANGELOG.md](../../CHANGELOG.md), [docs/CONTRACTS.md](../CONTRACTS.md).
