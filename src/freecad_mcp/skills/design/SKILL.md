---
name: freecad-design
description: Design an object that looks and works like the real thing, not a bare placeholder. Use when asked to design a house, furniture, an enclosure, a machine part or any object where details matter.
---

# Designing with enough detail

## Steps

1. Before building, list what a person expects to see on the finished object, with real dimensions. Show open choices to the user.
2. Order: main body, then joints between parts, then functional details (holes, cutouts, bosses), then edges and colours.
3. Build each part as its own body or component so it can be changed, measured and listed.
4. Look from at least four sides (`capture_view(views=[...])`, `perspective=true` for a natural look) and ask: would someone
   recognise this as the real thing, and what is still a plain box? Add it.
5. Check the result (checking skill) and tell the user which details you left out and why.

## Checklists

- **Every object:** real wall thicknesses; parts that meet instead of floating or overlapping; rounded or chamfered edges where
  hands touch; a colour per material (`set_color`, also per face).
- **House / room** (toolset `bim`, opt-in): plinth or floor, walls, closed gables (`bim_create_roof(gable_walls=...)`), roof with
  overhang, gutters, chimney, door with handle and step, windows on every side with sill boards
  (`bim_create_opening(sill_board=...)`), ground and path.
- **Enclosure:** lid (`partdesign_enclosure` makes case and lid), screw bosses or snap hooks (`partdesign_face_feature`), a cutout
  for every connector, ventilation, feet, board mounting points, corner radius.
- **Furniture:** legs and frame joined to the top, material thickness, shelf supports, back panel, handles.
- **Machine part:** counterbores or threads (`partdesign_hole_pattern`, `partdesign_screw_connection`), fillets at stress corners,
  reference faces, clearance for mating parts, real screws and bearings (`part_standard`), a label (`part_shapestring`).

## Known traps

- A feature added to a Body keeps the object colour; colours of single faces do not survive it (the most common one becomes
  the object colour): colour faces last.
- Fillet and chamfer late: early rounding makes later selections and features harder.
- Thickness/shell after the outer fillets, inside features after the shell, cuts through walls last.
- Model the space a bought part needs (connector, board, motor) before the cutout; do not guess sizes, ask for the datasheet.
- `part_standard` dimensions are nominal values without modelled threads: check the standard before buying or making.
- Decoration must not break the function: no overlap with moving or mating parts.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| One box per item | Placeholder, not a design | Add the listed details |
| Parts only touch visually | Gap or overlap | `lint_document`, `measure_distance` |
| Lid or door without a way to hold | Not functional | Add screws, hooks or hinge |
| Invented connector or board sizes | Will not fit | State the assumption or ask |
