---
name: freecad-enclosure
description: Design an electronics enclosure with the FreeCAD MCP tools. Use when asked for a case or housing for a PCB, including board outline or Gerber import, mounting bosses, connector cutouts, ventilation and a lid.
---

# Electronics enclosure

## Inputs to ask for

Board outline and thickness, mounting hole positions and screw, tallest part on each side, connector type/position/height,
wall thickness, process (3D print: clearance 0.2-0.4 mm). Do not invent connector positions.

## 1. Board

- Gerber: `exchange_import(format="gerber")` gives `GerberOutline` wires in XY, lines and arcs of the drawn outline only. Flashed
  pads (drill and component data) are not built. `part_face(outer_wire_name, hole_wire_names)`, then `part_extrude` by the thickness.
- STEP board model: `exchange_import(format="step")`. Otherwise a sketch with `sketch_add_profile` and a pad.
- Read the bounding box with `get_mass_properties` (`inspect_object` does not report it); move the board with `set_placement` to where it sits (case is centred on the Z axis,
  bottom at Z=0).

## 2. Case

`partdesign_enclosure(length, width, height, wall, corner_radius, lip_height, clearance, screw, name)` builds bodies `<name>Base`
and `<name>Lid` and VarSet `<name>Params` (outer sizes; `height` includes the lid). Change sizes with `edit_varset`.
`screw` (M3..M12) adds four corner bosses of diameter counterbore + 3.5 (M3: 10 mm) and counterbored lid holes; null = push-on lid.

Space: cavity = length - 2 wall by width - 2 wall; floor at Z=wall; lid lip reaches down to Z = height - wall - lip_height.
The board must clear the corner bosses (enlarge the case or notch the board): their centres are (+-BossX, +-BossY) and their
diameter is BossDiameter in `<name>Params` (`inspect_varset`).

## 3. Features on faces

Get the face with `list_subelements` (filter `geometry_type: "plane"`, `normal`, and check the position: an inner wall face shares
its normal with the opposite outer face). Requery after every feature. Several faces can lie in one plane (small slivers beside
the corner bosses at floor height): take the one with the largest `area`, and check that the result reports the expected
`face.origin` and `face.size`. A feature on a sliver is placed relative to the sliver and may succeed in the wrong spot.

- Board bosses: on the floor face, `partdesign_face_feature(operation="boss", shape={"kind":"circle","diameter":6,"position":[x,y]},
  height=standoff, screw="M3")`; `screw` adds the core hole. One boss per call.
- Connector openings: on the OUTER wall face, `operation="cutout"` with `rectangle` (`corner_radius`), `circle` or `slot`,
  `depth=wall`. Add 0.2-0.5 mm play per side.
- Ventilation: one `cutout` slot, then `partdesign_linear_pattern(feature_name, direction, length, occurrences)`; or round holes with
  `partdesign_hole_pattern` (`grid`).
- Stiffening and latches: `operation="rib"`, `"snap_hook"`.

Face coordinates are measured from the middle of the face. x is global +X (+Y on faces looking along X), y = normal x x:
on the +X and -Y faces y points up, on the -X and +Y faces y points DOWN. The result returns `face.x_axis`/`y_axis`: read them.

## 4. Verify

- `check_interference` board against base and lid, and base against lid.
- `capture_view(section=...)` through bosses and each connector; `capture_view(views=[...])` all sides.
- `measure_distance` board to lid for the tallest part; `lint_document`; export with `exchange_export` (STL or STEP) per body.

## Traps

- `through_all` on a wall cuts the opposite wall too.
- An opening near the top of a wall may hit the lid lip: cut the lid as well.
- Gerber origin is the CAD origin of the layout, often far from the case: check the bounding box before placing.

## Red flags

| Thought | Instead |
|---|---|
| "A plain box fulfils the request" | Lid, bosses, cutouts, ventilation, feet |
| "y is up on every wall" | Read the returned face axes |
| "It is waterproof / has an IP rating" | Nothing here verifies that |
