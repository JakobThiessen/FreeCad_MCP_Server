# FreeCAD MCP Server v2.9.0

Release on top of 2.8.0. **233 default tools** (229 in 2.8.0; new: `get_skill`, `manage_configurations`,
`manage_parameters`, `part_spline`), Bridge API **1.0.0** (unchanged). Update host package and addon together, then
restart FreeCAD and the MCP client.

## Changed behaviour (please read)

- A line break in `part_shapestring` now starts a new line (before it was refused).
- `partdesign_edit_feature` refuses a number for a size that is bound to an expression (`expression_driven`; before it
  had no effect).
- `set_expression` on `AttachmentOffset` of an object that is not attached is refused (before it had no effect).
- `fem_check` reports `mesh_outdated` after geometry changes; `fem_solve` then requires a new mesh.
- Collision checks, and creating or editing CAM operations, may run up to 600 s.

## New

- **Skills:** 19 step-by-step guides through `get_skill` and the `freecad_workflow` prompt.
- **Parametrics:** `manage_configurations` (save, apply, export per variant, import from CSV/XLSX),
  `manage_parameters`, expressions when creating features, `mass_kg` and interference volume as study results.
- **Lettering:** up to 20 lines with alignment and rotation; editable text on flat and outer cylindrical faces, with a
  check of later changes.
- **Freeform:** `part_spline`, lofts through curve networks, sweeps with guide curves, filling with guides, surface fit
  to point clouds or meshes, curvature and continuity check, zebra and curvature views.
- **Sheet metal:** own inner radius per bend (`radii_mm`).
- **Standard parts:** size and screw length from the hole, more ISO parts and bearing series.
- **Exchange:** point clouds (XYZ, PLY, PCD), Gerber outline, MJCF export, mesh comparison.
- **Editing:** delete single PartDesign features (`features_only`), joint limit reports, warnings for cuts that remove
  nothing.

## Fixed

- BIM: a room broke after a layered material; a gable roof was exported to IFC with a third of its volume.
- FEM: results stayed marked as current after geometry changes.
- Bounding boxes followed the display mesh and were slightly too small for round parts.
- A new feature in a coloured body appeared grey.
- CAM: creating a 3D surface operation could end after 30 s on Linux although FreeCAD was still computing.
- Wrong hint in the preview of `cam_delete`; formatted empty cells in XLSX configuration import.

## Known limits

- Lettering is not re-aligned when the face moves; manual edits in the FreeCAD window and intermediate steps of
  parameter studies are not checked.
- Free-form faces cannot carry editable text. Surfaces fitted to points are fixed copies.
- The skills were tried on example tasks; dimensions for 3D printing are rules of thumb.
- Gerber output was not opened in a PCB program, MJCF not in MuJoCo.
- Face colours are lost when a new feature is added (the object colour is kept). A running GUI call cannot be cancelled.
- Standard parts: dimensions still not compared with the standard documents themselves (see the 2.7.0 notes).
- FEM results are solver observations, not a strength approval. G-code is not machine-checked. No test on a real machine.
- Native Linux machines, Flatpak and macOS are untested.

## Verification

Release checks on 2026-12-31:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 34 opt-in, headless, multi-agent and update gates | 34/34 each (see below) | 34/34 each (see below) |
| Native integration suite | 155/155 each | 155/155 each |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

Three gates failed once in the full runs and passed when repeated alone, without code changes: on Windows the document
lock gate on 1.1.4 (timeout while the machine was fully loaded), on Linux the document lock and token gates on 26.3.0
(FreeCAD bridge not reachable; cause not found). The full runs were not repeated. The update gate with MCP 1.30.0 was
run separately on Windows; on 26.3.0 it first timed out twice under load and then passed unchanged. Host tests: 204
pass on both systems (2 skipped on Windows). Ruff runs in CI (not installed on the two test systems). The sheet metal
gate ran with the real SheetMetal add-on.

Details: [CHANGELOG.md](../../CHANGELOG.md).
