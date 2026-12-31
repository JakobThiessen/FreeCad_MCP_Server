---
name: freecad-checking
description: Verify a FreeCAD model before reporting it as done. Use after modeling or changing anything, or when asked to review a model.
---

# Checking a model

A successful tool call only says that FreeCAD accepted it, not that the result is what was asked.

## Steps

1. Numbers: `get_mass_properties` (volume and `bounding_box_mm`) against the values you worked out beforehand. Volume check example:
   plate 100 x 50 x 5 with one 10 mm through hole is 25000 - 392.7 = 24607.3 mm3.
2. `lint_document`: invalid or zero-volume shapes, open profiles, under-constrained or conflicting sketches, empty bodies,
   `solids_overlap`, `part_disconnected`, drawing problems. `part_validate` for a suspicious shape.
3. Positions: volume does not show where a hole is. Use `list_subelements(kind="face", filters={"geometry_type": "cylinder"})`
   for centres and axes, `measure_distance` and `measure_angle` between faces or edges.
4. Fit between parts: `check_interference` (two objects) or `assembly_check_collisions`.
5. Pictures: `capture_view(views=["isometric","front","right","top"])`, then `section={...}` to see walls and holes inside and
   `objects=[...]` for single parts. Look for what is missing, not only for what is there.
6. Parametric claim: change a variable with `run_parameter_study` and see that the outputs follow.
7. Saved files: `compare_document_state` against the .FCStd; drawings `techdraw_inspect_page(check=true)`.
8. Compare with the request point by point. Report measured values, and say what you could not check.

## Known traps

- `lint_document` findings are partly heuristics: `part_disconnected` can be intended, and a clean report is no proof.
- A symmetric part has the same volume and centre of mass with a feature mirrored to the wrong side: check positions.
- `check_interference` and collision checks are static (or stepwise), not a motion or safety guarantee.
- Hidden objects are left out of the overlap check of `lint_document`.
- Mass needs a density (`density_kg_m3`); steel about 7850, aluminium 2700, PLA 1250.
- Nothing here proves strength, manufacturability or standard conformity. Do not claim it.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| "Looks right" without a number | Not checked | Measure |
| Volume differs by a small odd amount | Missing or doubled feature | Find which, do not explain it away |
| `solids` not equal to the expected count | Detached or merged pieces | Inspect with `objects` and `section` |
| `solids_overlap` between mating parts | No clearance | Fix the geometry |
| Only the isometric view seen | Back and bottom unknown | Capture other sides |
