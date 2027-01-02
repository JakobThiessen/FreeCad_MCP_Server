# Machine elements and workshop toolsets

**English** | [Deutsch](WORKSHOP.de.md)

Opt-in toolsets for typical engineering and craft jobs. Name them in `FREECAD_MCP_TOOLSETS`, for example
`all,drivetrain,gear` or `all,woodwork,laser`. The default tool count (233) does not change. Each follows the same pattern:
calculate, create, check, manufacturing data. Gears have their own guide: [GEARS.md](GEARS.md).

## `drivetrain` (6 tools): shafts on two bearings

`shaft_design` (reactions, deflection, safety factor, bearing life), `bearing_select`, `shaft_create`, `shaft_mount`
(bearings, circlips, keys, gears), `shaft_check`, `shaft_data_table`. Safety factors follow the method of DIN 743 in a
simplified form and bearing life ISO 281 (basic rating).

## `springs` (4 tools), `valve` (3), `emotor` (4), `engine` (7)

| Toolset | Tools |
|---|---|
| `springs` | `spring_design`, `spring_create` (compression, extension, torsion), `seal_design`, `seal_groove_create` (O-ring) |
| `valve` | `valve_design`, `valve_create` (poppet or ball), `valve_set_opening` |
| `emotor` | `motor_data`, `motor_create` (NEMA 14-34, IEC 56-80), `motor_mount_create`, `coupling_create` |
| `engine` | `crank_design`, `crank_create`, `crank_inline_create` (2 to 12 cylinders), `crank_set_angle`, `camshaft_design`, `camshaft_create`, `piston_valve_check` |

The engine parts are models for layout and motion, not a strength design.

## `woodwork` (7 tools): cabinets

`cabinet_design` (panel list, weight, shelf sag), `cabinet_create` (separate panels, back in a groove, system 32 holes),
`wood_joint` (dowel, cam fitting holes, tenon, dovetail, biscuit #0/#20), `cabinet_check` (collisions, also with doors
open and drawers out, and hole distances to edges, other holes and the other face), `wood_cut_list`, `wood_nesting`,
`wood_milling_create`. To label panels use `laser_engrave` of the `laser` toolset.

`wood_milling_create` lays the panels of one thickness (or any flat plates) on a raw board and creates the CAM job for a
3-axis router: drilled holes, bores, grooves, then the outlines with holding tabs; the top of the board is z = 0. Not
machined, and listed in `warnings`: holes in board edges, features on the underside, curved biscuit grounds, inner
cut-outs that are not round. Inspect, simulate and export with the `cam` tools.

## `carpentry` (9 tools): stairs, roof, floor plan

`stair_design` (calculation), `stair_create` (straight, quarter turn or half turn with landing or winders, timber or
massive; reports the stairwell opening and headroom), `roof_frame_create` (gable, shed, hip, half hip, mansard or flat;
collar beams; optionally both gable walls), `roof_window_create`, `roof_dormer_create` (shed or gable dormer),
`roof_covering_create` (counter battens, battens, insulation, membrane on flat roofs, quantity sheet), `timber_check`,
`timber_list`, `floor_plan_create` (BIM walls, doors, windows and rooms from rectangles).

Roof limits: add windows and dormers before the covering; dormers only on the long sides of sloped roofs; dormer roofs
and cheeks are not covered; insulation of hip roofs only on the long sides; the break purlins of a mansard roof need
posts or walls, which are not built.

## `steelwork` (6 tools)

`steel_profile_create` (IPE, HEA, HEB, UPN, SHS, RHS, CHS, angle, flat), `steel_end_plate` (base or end plate),
`steel_splice`, `steel_gusset`, `steel_check` (bolt distances, room for the bolt, collisions), `steel_cut_list`.

## `printing` (7 tools): 3D printing

`print_profile`, `print_check` (overhang, bridges, thin walls, small holes, build volume), `print_orient`, `print_fit`,
`print_feature` (heat set insert, nut pocket, snap hook, film hinge, bed chamfer, bridge membrane), `print_split` (dowel pins
or a sliding dovetail),
`print_calibration`.

## `laser` (7 tools): laser cutting

`laser_profile`, `laser_check`, `laser_box_create` (finger joints), `laser_tabs`, `laser_engrave` (text, also on wood),
`laser_export` (DXF or SVG, corrected by half the kerf, laid out on sheets, engraving on its own layer),
`laser_test_coupon`. Power and speed are set in the laser software; PVC is not offered.

## Limits

- All strength, load and life values are estimates for layout, **not a verification**; buildings need a structural engineer.
- Section sizes, bearing data and similar tables are common catalogue values, not checked against the standard sheets.
- Clearances and kerf only become right after a test piece on the own machine.
- No slicer and no machine control. Milling jobs and their speeds are starting values: simulate and check before cutting.

## Verification

`tests/live_drivetrain.py` and `tests/live_machine_parts.py` drive the tools over the real MCP transport on Windows.

Cross-check of the shaft deflection (stepped shaft 30/40 mm, 200 mm, 5 kN in the middle): formula 0.0231 mm, CalculiX
(half model, 4 mm mesh, FreeCAD 1.1.4) 0.0260 mm. The beam formula leaves out shear deflection (about 0.0025 mm here), so
the calculated deflection is on the low side for short thick shafts.
