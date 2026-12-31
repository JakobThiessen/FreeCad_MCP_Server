---
name: freecad-cam
description: Prepare 2.5D milling jobs and G-code with the FreeCAD MCP cam toolset. Use when asked for CAM, milling, toolpaths, G-code, GRBL or a CNC router.
---

# CAM

Needs the opt-in toolset `cam` (`FREECAD_MCP_TOOLSETS=all,cam`); if the `cam_` tools are missing, say so. Check
`get_capabilities` (`cam_runtime`) for posts. Milling only: no turning, laser, 4th/5th axis, no sending to a machine. See docs/CAM.md.

**Never call G-code machine-safe.** Clamps, holders, machine limits and cutting data are not verified. Tell the user to simulate at
the control and do a dry run.

## Ask

Machine and control (post), material, stock size, clamping, tools on hand, spindle speed and feeds. Do not invent cutting data
silently; if you propose values, label them as a starting guess.

## Steps

1. Place the model so the intended work zero is the document origin: G-code uses document coordinates.
2. `cam_create_job(model_names, post="grbl", stock_kind="from_base"|"box"|"cylinder", margin_mm, fixtures)`.
3. `cam_edit_tool_controller` for the default 5 mm endmill, which starts with spindle and feeds 0; more with
   `cam_create_tool_controller` (`endmill`, `ballend`, `bullnose`, `drill`, `chamfer`, `v-bit`, `thread-mill`, `tap`).
4. `cam_create_operation(kind, base=[{"object":..., "subelements":["Face6"]}], controller_name, step_down_mm, ...)`: `face`,
   `profile` (`side`), `pocket`, `adaptive`, `drilling`, `helix`, `slot`, `engrave`, `vcarve`, `deburr`, `thread_mill`, `surface`,
   `waterline`, `tapping`. Usual order: face, drill, pockets, outer profile last.
5. Outer profile: `cam_add_dressup(kind="tags")` so the part is held; also `ramp_entry`, `lead_in_out`, `dogbone`, `boundary`.
6. `cam_check(job_name, gouge=true, simulate=true)`. Fix every error, explain every warning.
7. `capture_view(objects=[<job>])` to look at the paths (green cutting, red rapid).
8. `cam_export_gcode(job_name, path)`, then read its analysis (or `cam_analyze_gcode`): Z minimum, extents, feeds.

## Verify

- Operation results: cutting length > 0, Z extent equals the intended depth (depths are absolute Z).
- `data.simulation`: gouges, rapids through material, shank hits; `remaining_on_part`; `complete`. Skipped operations are named.
- G-code X/Y extents exceed the part by about the tool radius and fit the stock and machine table.

## Traps

- `cam_check` passing without `simulate` says little about gouging. Simulation is a height field: no undercuts, holder or clamps.
- GRBL has no tool change: export splits into one file per tool (`split_tools`); Z has to be re-zeroed between files.
- Tapping only exports on FreeCAD 1.1.x with `linuxcnc` or `fanuc`.
- Base faces cannot be edited: create a new operation. After model changes recheck faces and toolpaths.
- Delete with `cam_delete` (preview, then `confirmed_objects`), never `delete_objects`.
- Export refuses existing files unless `overwrite=true`.

## Red flags

| Thought | Instead |
|---|---|
| "The check passed, you can cut it" | Report it as unverified on the machine |
| "Feeds 0 are fine for now" | Set them before export |
| "Profile through the stock without tags" | Ask how the part is held |
