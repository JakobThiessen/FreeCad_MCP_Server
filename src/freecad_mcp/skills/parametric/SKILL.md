---
name: freecad-parametric
description: Keep a model driven by named values, offer variants and check them. Use when sizes should stay changeable, when several versions of a part are wanted, or when fixed dimensions should become variables.
---

# Parametric models and variants

## Set up
1. Name the driving values first and create them with `create_varset` (or a spreadsheet with aliases).
2. Bind while creating: pad, pocket, hole, pattern, fillet and similar tools take `{"expression": "Variables.name"}` where the schema
   allows it. Elsewhere use `set_expression` afterwards.
3. Existing model: `manage_parameters(action="list")` shows every driving value and where it is used.
   `action="promote"` turns named sketch dimensions or feature properties into variables without changing the geometry.

## Limits
- A `create_sketch` offset does not follow variables; bind `Placement.Base.z` (XY) with `set_expression`.
- `manage_parameters(action="set_range")` stores min/max of numeric VarSet variables. `edit_varset` and applying a configuration
  enforce them. `set_properties`, `set_expression`, `run_parameter_study` and spreadsheet writes do not.
- `action="check_ranges"` tries each end of each range on its own, not combinations. Cover combinations with `run_parameter_study`.

## Variants
- `manage_configurations`: `save` (name, optional `values` and `suppressed` PartDesign features), `list`, `apply`, `delete`.
- A parameter is written `Object.parameter`: VarSet variable, spreadsheet alias or cell, using internal object Names.
- `export` writes one STEP or STL file per configuration and restores the current state. `import_table` reads CSV or XLSX with the
  header `name, Object.parameter, ..., suppressed`; it imports all rows or none. A row outside a stored range is still imported,
  with a warning; applying it fails with `range_violation`.
- `run_parameter_study` compares values without keeping them; `mass_kg` needs `density_kg_m3`,
  `interference_volume_mm3` needs `other_object`.

## Check
- After `apply`, compare `get_mass_properties` with what you expect and run `lint_document`.
- Change one variable and verify the model follows; a value that stays means a dimension is still fixed.

## Red flags
| Thought | Do instead |
|---|---|
| "I rebuild the part for the second size" | Bind variables and save two configurations. |
| "A range exists, so any value is safe" | Ranges are only enforced in the places above. Recompute and measure. |
| "The export finished, all variants are fine" | Read `error` and `volumes_mm3` of every entry in `files`. |
