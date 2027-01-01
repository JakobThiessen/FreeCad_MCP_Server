# FreeCAD MCP Server v1.9.0

**219 default tools** (218 in 1.8.0), Bridge API **0.12.0** (unchanged). BIM, FEM, `procurement`, `cam` and `coordination` stay opt-in
(all six sets together 275 tools). MCP SDK `mcp[cli]>=2.3.0,<3`. Update host package and addon together; the new parameters need both.

## Changed behaviour (please read)

- **`sketch_set_constraint_value` rejects dimensions driven by an expression** (`expression_driven`). Before, the value was accepted and lost at the next
  recompute. Change the variable, or remove the expression first.
- **`sketch_set_attachment` rejects a face whose feature was built from the same sketch** (`dependency_conflict`). Other faces of the own Body are redirected to its
  Tip, also in `partdesign_datum` and `up_to_face`; the result names `redirected_support`.

Calls to other existing tools stay valid. `edges` is no longer required by the schema of the four fillet and chamfer tools; exactly one of `edges` and `edge_filter` is.

## Highlights

- **`sketch_add_profile`:** rectangle, slot, circle, hole grid, bolt circle or polygon as one fully constrained profile with named dimensions, each a number or an
  expression bound to a variable ([contract](../SKETCH_PROFILES.md)).
- **A complete PartDesign part in one `execute_batch` call:** variables, Body, sketches, pad, pocket, revolution, groove, hole, datums, patterns, lofts, fillet and
  chamfer. Later steps refer to earlier ones with `{"$ref": id}`; one undo step, full rollback on failure ([contract](../BATCH_MODELING.md)).
- **`edge_filter` for fillets and chamfers** (PartDesign and Part): describe the edges and state the expected number, e.g.
  `{"filters": {"geometry_type": "line", "axis": [0, 0, 1], "convexity": "convex"}, "expected_count": 4}`. A different number changes nothing and lists the matches.
  New edge filters `convexity` and `on_face` also work in `list_subelements` and `select_subelement` ([contract](../EDGE_FILTER.md)).

## Fixed

- **FreeCAD 1.1.4:** after a fillet or chamfer on vertical pad edges the first later change of the pad or sketch failed (`Invalid edge link`). Fillets that already
  exist in a model or were made in the FreeCAD GUI are not repaired.
- Expressions work again after `undo`, `redo` and a rolled back batch. The undo and redo buttons in FreeCAD itself still lose them.
- Sketches, datums and `up_to_face` on a face of the own Body no longer create a dependency cycle that FreeCAD solved only by chance.

## Verification (`run_stage12_parallel.py --workers 3 --passes 2`, real MCP transport, raw Python off)

| Runtime | Result | Time |
|---|---|---|
| FreeCAD 1.1.4, Windows | **66/66** | 2290 s |
| FreeCAD 26.3.0, Windows | **66/66** | 2812 s |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **66/66** | 1642 s |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **66/66** | 2310 s |

Also: host tests 167/167; full native suite 137/137 on both versions, on Windows and Linux (WSL2); opt-in gates for BOM, CAM 13a/13b/13e/13f, BIM 14a and FEM 15a-15d
on both versions (Windows); local `ci_freecad_smoke` 9/9 on both versions (Windows).

## Known limits

- An `edge_filter` is evaluated at the time of the call; FreeCAD stores the edges, not the filter. Faces cannot be described this way yet.
- `sketch_set_constraint_value` reports success even if a later feature becomes invalid; check with `lint_document` or `inspect_document`.
- The opt-in gates were not run under Linux for this release. Native Linux machines, Flatpak and macOS are untested.
- Not implemented: tapping, CAM simulation, a test on a real machine; FEM result view. FEM results are solver observations, not a strength approval.
  G-code is not machine-checked.

Details: [CHANGELOG.md](../../CHANGELOG.md), [docs/CONTRACTS.md](../CONTRACTS.md).
