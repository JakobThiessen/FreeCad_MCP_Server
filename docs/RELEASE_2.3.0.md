# FreeCAD MCP Server v2.3.0

Additive release on top of 2.2.0. **227 default tools** (221 before), Bridge API **1.0.0** (unchanged).
Update host package and addon together, then restart FreeCAD and the MCP client.

## New

- **Running without a window:** `freecad-mcp headless` starts FreeCAD with the bridge and no GUI. Pictures, colours, TechDraw page export
  and approval dialogs need the GUI and answer `gui_required` or are refused.
- **PartDesign:** `partdesign_helix`, `partdesign_primitive`, `partdesign_external_thread`; `partdesign_hole` can cut the modelled thread.
- **On a face in one call:** `partdesign_hole_pattern` (single, grid, four corners, bolt circle) and `partdesign_face_feature`
  (cut-out, recess, boss).
- **FEM:** `fem_create_analysis(analysis_type="frequency"|"buckling")`.
- **Mesh and Draft:** `mesh_modify` (decimate, smooth); polygon, ellipse and path arrays.
- **BIM:** `bim_import_ifc(separate_elements=true)`: one object per IFC element with class and level.
- **CAM:** tap tool and `kind: tapping`, on FreeCAD 1.1 with the posts `linuxcnc` or `fanuc` only.

## Verification

VERIFICATION

## Known limits

- FEM results are solver observations, not a strength approval. Frequency and buckling give numbers only, no pictures.
- Imported IFC elements are not parametric walls or windows.
- Tapping and all other G-code is not machine-checked; no test on a real machine. FreeCAD 26.3.0 posts write a wrong tapping feed,
  so tapping is refused there. No CAM material removal simulation.
- Sheet metal is not covered (needs the third-party SheetMetal add-on).
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../CHANGELOG.md).
