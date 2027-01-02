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
3. `cabinet_check` (doors open, drawers out, hole distances).
4. `wood_cut_list`, `wood_nesting`; `laser_engrave` can label the panels with their names.
5. For a 3-axis router: `wood_milling_create` (also for other flat plates), then `cam_check` with simulation and
   `cam_export_gcode`. Pass on its warnings (edge holes, underside) and have the speeds checked for tool and material.

## Building

- `stair_design`, then `stair_create` (turns with landing or winders, stairwell opening and headroom) or
  `bim_create_stairs` for a BIM stair.
- `timber_check` before `roof_frame_create`; then `timber_list`. On a house set `gable_thickness` (outer wall thickness)
  and position z = wall height, or the gable ends stay open below the roof.
- Roof forms: gable, shed, hip, half_hip, mansard, flat. Then `roof_window_create` / `roof_dormer_create`, and
  `roof_covering_create` last (insulation, battens, quantity sheet).
- `floor_plan_create` for rectangular rooms on wall axes.

## Red flags

| Sign | Do |
|---|---|
| Shelf sags over the guide value | Thicker board or a middle wall |
| Timber estimate used as statics | Say a structural engineer has to verify |
| Nominal board thickness | Measure it |
