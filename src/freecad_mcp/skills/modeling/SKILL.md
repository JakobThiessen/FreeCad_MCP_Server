---
name: freecad-modeling
description: Build a new part in FreeCAD with the structured MCP tools. Use when asked to design or model a part, a bracket, a housing, a flange or similar.
---

# Modeling a part

1. Work out the numbers first: main dimensions, expected volume and bounding box after each stage.
2. `create_document`. Keep dimensions that may change in `create_varset` or a spreadsheet and refer to them by expression.
3. Build in few `execute_batch` calls: `partdesign_body`, `create_sketch`, `sketch_add_profile`, then pad, pocket, hole, patterns.
4. Give `expect` (volume, size_mm, solids) for the result of every batch. A mismatch rolls the batch back.
5. Every sketch ends at 0 degrees of freedom (`sketch_info`).
6. Finish with `lint_document`, then look at the model (see the checking skill) and `save_document_safe`.

If a tool is missing from the list, its toolset is not loaded: say so instead of working around it.
