---
name: freecad-woodworking
description: Build cabinets and shelves, plan stairs, timber roofs and floor plans, with cut lists. Use when asked for furniture, a cupboard, drawers, a shelf, stairs, rafters or a floor plan.
---

# Wood and building

Opt-in toolsets `woodwork` and `carpentry`.

## Ask

Outer dimensions, board material and measured thickness, loads, doors or drawers, sheet size; for roofs span, pitch and snow load.

## Cabinet

1. `cabinet_design`: read shelf sag and warnings before creating.
2. `cabinet_create`, then `wood_joint` for the chosen connection.
3. `cabinet_check` (doors open, drawers out).
4. `wood_cut_list`, `wood_nesting`; `laser_engrave` can label the panels with their names.

## Building

- `stair_design` then `bim_create_stairs` with the returned arguments.
- `timber_check` before `roof_frame_create`; then `timber_list`. On a house set `gable_thickness` (outer wall thickness)
  and position z = wall height, or the gable ends stay open below the roof.
- `floor_plan_create` for rectangular rooms on wall axes.

## Red flags

| Sign | Do |
|---|---|
| Shelf sags over the guide value | Thicker board or a middle wall |
| Timber estimate used as statics | Say a structural engineer has to verify |
| Nominal board thickness | Measure it |
