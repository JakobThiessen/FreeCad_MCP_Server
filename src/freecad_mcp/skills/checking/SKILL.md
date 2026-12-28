---
name: freecad-checking
description: Verify a FreeCAD model before reporting it as done. Use after modeling or changing anything, or when asked to review a model.
---

# Checking a model

A successful tool call only says that FreeCAD accepted it, not that the result is what was asked.

1. Numbers: compare `measure` / `get_mass_properties` with the values you worked out. A cut that leaves the volume unchanged missed.
2. `lint_document`: invalid shapes, open profiles, overlapping solids (`solids_overlap`), floating parts (`part_disconnected`).
3. Pictures: `capture_view(views=["isometric","front","right","top"])`, then `section=...` to see walls and holes inside and
   `objects=[...]` for single parts. Look for what is missing, not only for what is there.
4. Compare with the request point by point and report what you could not check.
