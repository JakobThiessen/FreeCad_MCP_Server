---
name: freecad-sheetmetal
description: Design bent sheet metal parts with flanges, hems, cutouts, bend table, flat pattern and DXF. Use when asked for a sheet metal bracket, box, tray, U-profile or a flat blank for bending.
---

# Sheet metal

Needs the toolset `sheetmetal` (`FREECAD_MCP_TOOLSETS=all,sheetmetal`) and the SheetMetal workbench installed in FreeCAD by the
user (Addon Manager). Without the workbench the tools answer `unsupported_feature`; the server downloads nothing.

## Steps

1. Ask for thickness, material, inner bend radius and the k-factor (or material table) the bending shop uses.
2. Start the part: `sheetmetal_create_shape` (Flat, L-Shape, U-Shape, Tub, Hat, Box; outer sizes), `sheetmetal_create_base`
   (closed sketch = plate, open polyline plus `length_mm` = bent profile) or `sheetmetal_from_solid` (selected faces are removed,
   edges to rip are cut). `sheetmetal_rip` opens corners of a thin-walled solid.
3. Add features one at a time, selecting anew before each: `sheetmetal_add_flange`, `sheetmetal_add_hem`, `sheetmetal_fold`
   (along a sketch line), `sheetmetal_corner_relief`, `sheetmetal_cutout` (also across bends), `sheetmetal_add_forming`.
4. `sheetmetal_bend_table` with the face that lies on top and `k_factor` or `material_sheet`; `csv_path` writes it.
5. `sheetmetal_unfold` with the face that stays in place; `dxf_path` writes the outline and bend lines.
6. Check outer sizes (`measure`), look at the part, compare flat size with your own calculation.

## Numbers

- `radius_mm` is the inner radius. `length_spec` of a flange says what `length_mm` measures: `Leg` (default, straight part only),
  `Outer Sharp`, `Inner Sharp`, `Tangential`.
- `bend_type` decides the outer size of the part: `Material Outside` (default) adds radius + thickness beyond the selected edge
  (100 mm base with two flanges, r=2, t=1.5: 107 mm outside); `Material Inside` keeps the base outline as the outer size.
- Bend allowance = (radius + k x thickness) x angle in radians. Deduction = 2 x (radius + thickness) x tan(angle/2) - allowance.
  t=1, r=2, 90 degrees, k=0.4: allowance 3.77, deduction 2.23; outer legs 50 + 30 give a blank of 77.77 mm.
- k is usually 0.3 to 0.5. Material sheet: A1 `Radius / Thickness`, B1 `K-factor (ANSI)` or `K-factor (DIN)` (DIN is twice ANSI),
  ascending rows below (radius/thickness in A, k in B). The result's `table_rule` says how a ratio between rows is used
  (`next_higher_row` in the test run).

## Known traps

- Flange and hem side follows the chosen edge (upper or lower face of the sheet end): look at a picture, `invert=true` flips it.
- Edge and face numbers change after every feature; in a PartDesign Body select on the Tip.
- One `add_flange` call has one radius; different radii need separate calls (or `radii_mm` in `create_shape`, which builds plate
  plus flanges: corners between them stay open).
- `fold` needs one straight sketch line on the face that reaches past both edges.
- `bend_order` is a geometric rule of thumb, not a collision check with punch, die or press brake. Minimum flange length of the
  machine is unknown to the server.
- Forming: the model keeps the wall thickness. Report `stretch_percent` and `mean_thickness_mm`; above 25 % the part is doubtful.
  The flat pattern of a formed part is the smooth blank.
- Springback is not considered. The DXF position can differ from the `flat_line_mm` coordinates of the bend table.
- CSV and DXF paths are absolute on the FreeCAD host; `overwrite=true` only with permission.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| Unfold fails | Not a developable sheet (closed corner, uneven wall) | Rip the corners or add relief |
| k-factor picked by you | Blank may be wrong | Say so and ask the shop |
| Flange shorter than about radius + thickness | Probably not bendable | Raise it with the user |
| Flat size equals the sum of outer sizes | Deduction missing | Recheck faces and k |
