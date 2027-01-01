# Sheet metal (opt-in toolset `sheetmetal`)

**English** | [Deutsch](SHEETMETAL.de.md)


Tools for sheet metal parts: create, bend, cut, form, bend table and flat pattern with DXF.
Results are CAD geometry, not a manufacturing approval.

## Setup

1. In FreeCAD install the [SheetMetal](https://github.com/shaise/FreeCAD_SheetMetal) workbench (LGPL-2.1) **once**:
   Tools > Addon Manager > SheetMetal, then restart FreeCAD. The MCP server downloads nothing itself.
   If it is missing, the tools report `unsupported_feature`.
2. Enable the toolset: `FREECAD_MCP_TOOLSETS=all,sheetmetal` (245 tools).

Tested with SheetMetal 0.8.31. The results stay editable in FreeCAD as SheetMetal features. A saved
document needs the workbench for recomputing too.

## Tools

| Tool | Purpose |
|---|---|
| `sheetmetal_create_base` | base sheet from a closed sketch, or a bent profile from an open polyline |
| `sheetmetal_create_shape` | finished shape `Flat`, `L-Shape`, `U-Shape`, `Tub`, `Hat`, `Box` (outer dimensions) |
| `sheetmetal_from_solid` | solid to sheet part: selected faces are removed, selected edges are ripped |
| `sheetmetal_rip` | cut open the corners of a thin-walled solid |
| `sheetmetal_add_flange` | flange on edges, with angle, radius, mitre and relief |
| `sheetmetal_add_hem` | hem `Flat`, `Open`, `Teardrop`, `Rolled` |
| `sheetmetal_fold` | bend a flat sheet along a sketch line |
| `sheetmetal_corner_relief` | corner relief where two bends meet |
| `sheetmetal_cutout` | holes and cutouts, also across the bend |
| `sheetmetal_add_forming` | embossing with a tool solid |
| `sheetmetal_bend_table` | all bends with direction, angle, radius, length, allowance, position in the blank, order; CSV |
| `sheetmetal_unfold` | flat pattern with blank size and DXF |

Edge and face numbers change after every step: select again (`list_subelements`, `select_subelement`).
In a PartDesign Body the selection applies to the tip.

## Typical flow

1. Create the shape (`create_shape`, `create_base` or `from_solid`).
2. Flanges, hems, cutouts, embossings.
3. `sheetmetal_bend_table` with the face that lies on top, and the k-factor of the bending shop.
4. `sheetmetal_unfold` with the same base face, `dxf_path` for the blank.

## Dimensions

- `create_shape`: `length_mm`, `width_mm`, `height_mm` are outer dimensions. Every bend needs radius + thickness of room.
- `add_flange`: `length_spec` defines what `length_mm` measures. `Leg` (default) is only the straight part behind the bend,
  `Outer Sharp` and `Inner Sharp` measure to the theoretical intersection of the outer or inner faces.
- `radius_mm` is always the **inner radius**.

## k-factor and blank

The neutral fibre lies `k * thickness` above the inner side. Per bend (angle in radians):

```text
bend allowance  = (radius + k * thickness) * angle
bend deduction  = 2 * (radius + thickness) * tan(angle / 2) - allowance
blank           = sum of outer dimensions - sum of deductions
```

Example: thickness 1, radius 2, 90 degrees, k = 0.4: allowance 3.77 mm, deduction 2.23 mm. An angle with outer dimensions 50 and 30 mm
therefore needs a 77.77 mm blank.

- k is often between 0.3 and 0.5 and depends on material, thickness, radius and tooling. **Ask the bending shop**
  or determine it with a test bend.
- Instead of `k_factor` a material table works (`material_sheet`): spreadsheet with A1 exactly `Radius / Thickness`,
  B1 `K-factor (ANSI)` or `K-factor (DIN)`, below it radius/thickness ascending in column A and k in column B.
  DIN values are twice the ANSI values; the bend table always outputs ANSI.
- Interpolation between two table rows only with `networkx` installed. FreeCAD on Windows does not ship it,
  then the next higher row applies. The result names the rule as `table_rule`.

## Bend table

`direction` is `up` or `down`, seen with the selected face on top. `pieces` > 1 means: one bend line is interrupted by
cutouts. `flange_length_mm` is the straight part directly behind the bend, across the bend line. The table
is read from the geometry and changes nothing. CSV with semicolons.

With `k_factor` or `material_sheet`, `flat_size_mm` and per bend `flat_line_mm` (centre line of the bend zone) are added.
Coordinates: looking at the selected face, x along global X (global Y if the face stands across X), origin at the bottom
left of the blank. The position in the DXF of `sheetmetal_unfold` may differ.

### Bend order (proposal)

`bend_order` names bend and reason per step (CSV column `step`). Rules:

1. Bends farther from the selected face first: a leg is bent while it still lies flat.
2. At equal distance: same direction together, shorter leg, then shorter bend line.
3. Hints when the sheet must be turned over, walls already stand next to the line or the angle is over 150 degrees.

**The order is a rule of thumb from the geometry.** Without `press_brake` nothing is checked for collision. No
proposal for walls closed into a ring and for parts with embossings (no blank lines there either).

### Collision check (`press_brake`)

`press_brake={}` checks every step in air bending as a 2D profile across the bend lines, in 9 positions from flat to
the final angle, with the sheet inserted from both sides. All entries are optional (mm, degrees):

| Field | Default |
|---|---|
| `die_opening_mm`, `die_angle_deg` | 8 x sheet thickness, 86 |
| `die_width_mm`, `die_height_mm`, `table_width_mm` | max(60, V + 20), 80, 100 |
| `punch`, `punch_angle_deg`, `punch_width_mm`, `punch_height_mm` | `straight`, 86, 20, 120 |
| `gooseneck_depth_mm` (with `punch="gooseneck"`) | 30 |
| `punch_profile_mm` | own punch outline `[[x, z], ...]`, tip at `[0, 0]`, replaces `punch` |
| `beam_width_mm` (upper beam) | 100 |

Result: `press_brake.status` = `ok`, `collision` or `not_checked`, per step `status`, `with` (`punch`, `beam`, `die`,
`table`, `die_support` = leg too short for the die) and `at_angle_deg`. On a collision another order is
searched (`order_search`: `found` with `collision_free_order`, `none_exists` with these tools, `stopped` after 20 s).
Without `k_factor` the flat bend zone is set with k = 0.44 (`assumed_k_factor`).

`not_checked` does not mean free of collisions: non-parallel bend lines, ring-shaped walls, embossings, unequal thickness,
material outside the sheet profile read; single steps with an angle over 150 degrees (hem). Also not checked are
insertion and removal, back gauge, side frames, machine length and press force, segmented
tools (punch and die are taken to be as long as the part) and springback. The approval stays with the bending shop.
Gate: `tests/live_sheetmetal_press.py`.

### Own radius per flange

`radius_mm` applies per call of `add_flange` (also `add_hem`, `fold`): call one after the other for different radii and select
the edge again in between. Flat pattern and bend table calculate every bend with its own radius.

`create_shape` takes its own radius per bend with `radii_mm`: walls `plus_y`, `minus_y`, `plus_x`, `minus_x`, upper
flanges of `Hat`/`Box` `flange_*`; bends not named get `radius_mm`. If a radius differs, the shape is created as a
base plate (`Flat`) plus flange features instead of one SheetMetal shape feature: the outer dimensions stay the same, corners between
walls of different features stay open, the upper flanges of a `Box` are set back 1 mm per end (otherwise the
workbench does not unfold), and changed outer dimensions need a new shape. `from_solid` still has one radius for all
bends.

## Embossings

Tool = its own solid. `tool_selections`: first its flat contact face, then faces that shall stay open in the
embossing (for example a louvre). Position: offset from the face centre or a sketch with points
or circles (one punch per place), `angle_deg` rotates the tool.

**What the CAD model does not show:** in the model the sheet thickness stays equal in the embossing. Real sheet keeps its
volume and gets thinner there. Therefore the tool returns

- `stretch_percent`: mean stretch = additional volume / (thickness * contact face of the tool),
- `mean_thickness_mm`: estimated mean remaining thickness = thickness / (1 + stretch),
- a warning from 25 % stretch.

This is a **mean value**, no forming simulation: locally, for example at sharp edges, the sheet is clearly thinner. An
embossing without a warning can still tear. Round off the tools, compare with the elongation at break of the material and have a
sample formed.

The flat pattern of a part with an embossing shows the **smooth blank** (the embossing arises by stretching) and warns per
embossing. Springback and distortion are not considered.

## Tested

`tests/live_sheetmetal.py` on FreeCAD 1.1.4 and 26.3.0, Windows and Linux/WSL2, SheetMetal 0.8.31:

- Basic shapes with the stated outer dimensions; bend directions on L, tub, hat and box; angles 45 and 135 degrees.
- Flanges with radius 1, 4 and 2 on one part: blank and position of the bend lines as calculated and as `sheetmetal_unfold`;
  order for lip and hat.
- U profile: flat pattern 115.54 x 100 mm, also with a cutout; bend allowance 3.77 mm.
- Material table after DIN, teardrop hem, two embossing punches.
- Embossing with rounded and round tool, open face, rotated by 90 degrees and offset; a bent and
  embossed part gives the same blank 100 x 84.084 mm as without the embossing.

**Not tested:** flat pattern of a ripped part (`rip`), flat pattern of `Hat` and `Box`, corner reliefs other than
`Circle`, conical bends, very small radii. No blank was measured against a bent workpiece.

Run: `SHEETMETAL_DIR=<addon folder> python tests/live_sheetmetal.py`. Without the variable the gate
(also in the release check) only checks the message for a missing workbench.
