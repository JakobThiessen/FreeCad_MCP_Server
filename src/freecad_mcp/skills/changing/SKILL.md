---
name: freecad-changing
description: Change an existing FreeCAD model safely with the structured MCP tools. Use when asked to resize, move, add to or repair a model that already exists.
---

# Changing a model

1. Read before writing: `inspect_document`, `get_properties`, `get_dependencies`. Note volume and size of the parts concerned.
2. Change the input, do not rebuild: `set_properties`, `set_spreadsheet_cells`, `edit_varset`, `sketch_set_constraint_value`,
   `partdesign_edit_feature`.
3. Try risky changes with `execute_batch(dry_run=true)`, or compare variants with `run_parameter_study`.
4. Face and edge references go stale after every change: query them again with `list_subelements` / `select_subelement`.
5. Afterwards compare: measure again, `lint_document`, `compare_document_state` against the saved file.
6. If the result is wrong, `undo` instead of stacking corrections.
