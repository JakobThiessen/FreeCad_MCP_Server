---
name: freecad-modeling
description: Build a new part in FreeCAD with the structured MCP tools. Use when asked to design or model a part, a bracket, a housing, a flange or similar.
---

# Modeling a part

## Steps

1. Work out the numbers first: main dimensions, expected volume and bounding box after each stage. Ask for what is missing and
   cannot be guessed (fit, mating part, material).
2. `create_document`. Every later call names it with `doc_name`; use internal Names (from the results), not Labels.
3. Keep dimensions that may change in `create_varset` or a spreadsheet and bind them by expression.
4. Build one part per `execute_batch`: `create_varset`, `partdesign_body`, `create_sketch`, `sketch_add_profile`, then pad,
   pocket, revolution, hole, patterns, fillet or chamfer. Refer to earlier steps with `{"$ref": "step_id"}`.
   An atomic batch is one Undo step.
5. Give `expect` (volume, size_mm, solids). A mismatch rolls the whole batch back. `dry_run=true` tries without changing
   anything, `capture` returns a picture.
6. Draw standard outlines with `sketch_add_profile` (rectangle, slot, circle, hole_grid, bolt_circle, polygon): it arrives fully
   constrained with named dimensions. Free geometry (`sketch_add_line`, `sketch_constrain_*`) must end at 0 degrees of freedom
   (`sketch_info`).
7. Ready-made shortcuts: `partdesign_hole_pattern` (holes on a face), `partdesign_face_feature` (cutout, boss, rib, snap hook),
   `partdesign_enclosure` (box with lid), `partdesign_screw_connection`, `part_standard` (screws, nuts, washers, bearings).
8. Finish with `lint_document`, look at the model (checking skill), then `save_document_safe`.

## Known traps

- `create_sketch(offset=...)` sets a fixed placement, not an attachment: it does not follow variables, and an expression on
  `AttachmentOffset` is refused. To keep a sketch on top of a variable thickness, bind it with `set_expression` on
  `Placement.Base.z` (XY; `.y` on XZ, `.x` on YZ).
- `capture` does not go with `dry_run`. In `edge_filter`, `radius` and `length` are ranges: `{"min": 19.9, "max": 20.1}`.
- `create_sketch` local axes: on XZ, sketch +Y points to global -Z; on YZ, sketch +X points to -Z. Use `z_up=true` for upright
  sketches. `offset` is along the positive global axis; a pad goes along the sketch normal.
- Face and edge selections carry a revision and go stale after any change (`stale_selection`). Inside a batch there are none:
  use `edge_filter` with `expected_count` for `partdesign_fillet`/`partdesign_chamfer`.
- Never hard-code `Edge7`; get it from `select_subelement` or `list_subelements`.
- `partdesign_fillet`, `partdesign_chamfer`, `partdesign_thickness` work on the Body Tip only.
- Variable or VarSet names that are also units (for example `Pa`, `mm`, `W`) break expressions. Use descriptive names.
- A hole with `threaded=true` is only metadata; `modeled_thread=true` cuts the helix. External threads:
  `partdesign_external_thread`.
- A timeout is not a cancellation. Read the document (`inspect_document`) before repeating a call.
- If a tool is missing from the list, its toolset is not loaded (`FREECAD_MCP_TOOLSETS`; `find_tools` in search mode): say so.
  Do not reach for `execute_python`.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| Pocket, groove or hole "had no effect" (warning or error) | It cut away from the solid | Reverse it or move the sketch |
| `solids` greater than 1 | Features do not touch | Fix positions, do not just fuse |
| `fully_constrained` false | Sketch can still move | Add the missing dimension |
| `selection_count_mismatch` | Filter hit other edges than planned | Read the listed matches, narrow the filter |
| Pocket from an XY sketch on a part standing on it: warning "had no effect on the solid" | It cut downward, out of the part | `reversed=true` |
| Result differs from your numbers | Wrong plane, direction or size | Find the cause before adding features |
