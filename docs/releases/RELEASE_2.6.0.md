# FreeCAD MCP Server v2.6.0

Release on top of 2.5.0. **226 default tools** (unchanged: everything new is an option or `kind` of an existing tool), Bridge
API **1.0.0** (unchanged). Update host package and addon together, then restart FreeCAD and the MCP client.

## Changed behaviour (please read)

- `techdraw_create_leader`: waypoints now count Y upwards, as the contract always said. If you compensated for the old
  behaviour, flip the sign of Y. The last segment is no longer forced to be horizontal (only with a weld symbol).
- `techdraw_create_dimension` with three or more selections for a single-dimension `kind` now fails with `invalid_arguments`
  instead of a schema error.

## New

- **Modelling:** variable radius (`part_fillet radius_end`); ribs, snap hooks, domes, press/pull and screw bosses in
  `partdesign_face_feature`; embossed or engraved text on planar and cylindrical faces; surface trim and tangent filling.
- **Frames:** `part_sweep frame={...}` builds frames from profiles with mitred corners and a cut list.
- **Drawings:** chain and ordinate dimensions, weld symbols, tolerance frames and datum letters.
- **Assemblies and exchange:** motion check writes a GIF; export as URDF.
- **CAM:** `cam_check gouge=true` runs the tools against the finished part.
- **Working with the model:** undo checkpoints, volume change per batch step, the user's FreeCAD selection
  (`FREECAD_MCP_SELECTION=1`).
- **HTTP:** `freecad-mcp serve --http` (127.0.0.1 only, token required).
- **Setup:** README guide for Antigravity CLI and Gemini CLI (not tested with Gemini itself).

## Verification

Release checks on 2026-12-29, each in one full run:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 24 opt-in, headless and multi-agent gates | 24/24 each | 24/24 each |
| Native integration suite | 152/152 each | 152/152 each |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

Host tests pass on both systems; Ruff passes (run separately on Windows). The sheet metal gate only covered the
missing-add-on path (no SheetMetal add-on in these runs).

## Known limits

- Embossed text, trimmed surfaces, tangent patches, frames and tolerance symbols are fixed copies: they do not follow later
  changes of their source.
- The mouse gate `stagec7d_mouse` was not repeated (approval code unchanged since 2.5.0).
- FEM results are solver observations, not a strength approval. G-code is not machine-checked. No test on a real machine.
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../../CHANGELOG.md).
