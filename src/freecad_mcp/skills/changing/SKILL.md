---
name: freecad-changing
description: Change an existing FreeCAD model safely with the structured MCP tools. Use when asked to resize, move, add to or repair a model that already exists.
---

# Changing a model

## Steps

1. Read before writing: `inspect_document`, `get_dependencies`, `get_properties`, `get_expressions`, `inspect_varset`,
   `read_spreadsheet`. Note volume and bounding box of the parts concerned (`measure`, `get_mass_properties`).
2. Protect the old state: `save_document_safe` if the user agrees (never overwrite their file unasked), or
   `undo(set_checkpoint="before")`.
3. Change the input, do not rebuild:
   - variable or cell: `edit_varset`, `set_spreadsheet_cells`
   - sketch dimension: `sketch_set_constraint_value`
   - feature: `partdesign_edit_feature` (length, depth, diameter, angle, radius, size, occurrences, wall `value`, or other profile
     sketches)
   - property: `set_properties`, several objects at once `set_properties_bulk`
   - fixed copies (frames, lettering on a face, trimmed or blend surfaces, standard parts, welds): `part_regenerate`
4. Unsure which value? `run_parameter_study` tries variants and restores the document; `apply_run` keeps one.
5. Deleting: `preview_delete` shows the whole dependency closure; show it to the user, then `delete_objects` with exactly that list.
6. Compare: measure again, `lint_document`, `compare_document_state` against the saved file, `capture_view`.
7. Wrong result: `undo` (or `undo(to_checkpoint="before")`) instead of stacking corrections.

## Known traps

- `execute_batch` accepts creating operations only; it has no `set_properties`, constraint or cell edits. Do not plan a
  `dry_run` for those; use a parameter study or a checkpoint.
- A dimension bound to an expression answers `expression_driven`. Change the variable, or remove the binding with
  `set_expression(expression=null)` if the user wants that.
- Selections go stale after every change: query faces and edges again.
- Sketches made with an `offset` stay where they are when a thickness below them changes (see the modeling skill).
- One feature of a Body: `preview_delete(features_only=true)`, then `delete_objects` with `features_only=true` and that list.
  The following feature is rebuilt on the one before; sketches stay. `blockers` names what still uses the feature (a fillet on
  its edges, a sketch on its face, a pattern of it): delete those in the same call or move their references first. Without
  `features_only`, `preview_delete` of a feature lists the whole Body.
- Fillets and chamfers store edge names. After a change to an earlier feature check that they still sit where they should.
- Copies made by lettering, frames, standard parts and exploded views do not follow their source: `part_regenerate` or
  `assembly_update_exploded_view`. Drawings need `techdraw_update_page`.
- Undo or Redo pressed in the FreeCAD window (not through the tools) can leave re-created expressions dead.
- The user may work in the same document. Do not close or discard it; `close_document_safe` with `discard_changes` only on their order.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| Call succeeded, volume unchanged | Edited the wrong object or a value that is overridden | Check `get_expressions` and dependencies |
| `recompute_failed` | A later feature cannot follow | Nothing changed; the message names it (`Invalid edge link`: its edge is gone) |
| `dependency_conflict` | Something still refers to it | Show the user, do not force it |
| Error state `unknown` / timeout | The change may have happened | Read the document before retrying |
| You are about to delete and recreate a part | Links, drawings and joints will break | Edit its inputs instead |
