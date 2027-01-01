# Edge filter for fillet and chamfer: contract and acceptance

**English** | [Deutsch](EDGE_FILTER.de.md)


As of 2026-12-24. **Status: K1 and K2 implemented and tested under Windows on FreeCAD 1.1.4 and 26.3.0.** E1-E6 confirmed as recommended.
Basis: [CONTRACTS.md](CONTRACTS.md) (geometry selection), [BATCH_MODELING.md](BATCH_MODELING.md) (Q08), [memory.md](../memory.md).

## Reason and goal

A fillet used to take two calls: `list_subelements`, then `partdesign_fillet` with copied selections including the revision. In a batch it did not work at all, because every
step makes the selection stale. Goal: **describe the edges in the same call and state the expected count.** If the count is wrong, nothing changes.

## Scope

| ID | Function | Status | Sub-stage |
|---|---|---|---|
| K01 | `edge_filter` with `expected_count` in `partdesign_fillet` and `partdesign_chamfer` | tested | K1 |
| K02 | New properties `convexity`, `on_face`; seam edges never included | tested | K1 |
| K03 | The same properties as filters in `list_subelements`/`select_subelement` (to try them out) | tested | K1 |
| K04 | `part_fillet` and `part_chamfer` | tested | K2 |
| K05 | Batch steps `partdesign_fillet`, `partdesign_chamfer` with `edge_filter`; `base_name` as `$ref` | tested | K2 |
| K06 | Face filter for thickness, draft, sketch on face, "up to face" | excluded | later, own order |
| K07 | Store the filter permanently on the feature and re-evaluate it after model changes | excluded | - |

K07 is excluded: FreeCAD stores edge names, not the filter. The filter applies to the moment of the call.

## Contract

- Exactly one of `edges` and `edge_filter`. `edges` is unchanged.
- `edge_filter` = `{"filters": {...}, "expected_count": n}`; `expected_count` is required, 1..256. `tolerance` and `angular_tolerance` are optional.
- `filters` are combined with AND: all existing properties (`geometry_type`, `position`, `bbox`, `axis`, `radius`, `length`) and new ones:
  - `convexity`: `convex` (outside edge) or `concave` (inside edge);
  - `on_face`: a face filter as for `kind="face"`; it must match **exactly one** face, and the edge must bound it.
  `of_feature` (edges of a certain feature) was dropped after E4: the FreeCAD query for it returned nothing on both versions in the probe.
- Seam edges (for example on holes) and tangential transitions never match: there is nothing to round on either.
- Errors before any change: `selection_count_mismatch` with the found count and up to 16 matches (name, type, length, centre), `selection_empty`, `selection_ambiguous` for `on_face`.
- The result additionally holds `selected_edges` (names), also for calls with `edges`.
- In `list_subelements`/`select_subelement` the `convexity` filter returns the property per match. Without `convexity` they still list seam edges.
- **Part (K2):** `part_fillet` and `part_chamfer` likewise, with `obj_name`. FreeCAD also includes the whole tangent chain there.
- **Batch (K2):** steps `partdesign_fillet` and `partdesign_chamfer`, `base_name` also as `$ref` to a feature, pattern, fillet or chamfer. The filter is evaluated when the
  step runs, that is on the part in exactly that state. Filter structure, missing size and wrong reference type: `invalid_batch` before any change. Wrong count:
  `selection_count_mismatch`, with `atomic=true` rollback of the whole batch. `edges` stays excluded in these two steps (stale after the first step);
  the steps `part_fillet`/`part_chamfer` take `edges` as before or now `edge_filter`.
- Coordinates are document-global in mm, tolerances as for `list_subelements`.

Example: the four vertical outside edges of a plate with a hole.

```json
{"base_name": "Pad", "radius": 5,
 "edge_filter": {"filters": {"geometry_type": "line", "axis": [0, 0, 1], "convexity": "convex"}, "expected_count": 4}}
```

## Measurements (2026-12-24, Windows, FreeCAD 1.1.4 and 26.3.0)

Without a window (`freecadcmd`) unless stated otherwise. Not under Linux.

- **Seam:** the previous filter "vertical line" matches 5 instead of 4 edges on a plate with a hole. The fifth is the seam of the hole. Selected alone the
  fillet fails; together with the other four FreeCAD silently swallows it.
- **Inside/outside:** from the face normals on both sides of the edge midpoint and a point test in the solid; correct on a plate with a hole (14 outside, 1 seam), a step (17/1), a pocket (16/8)
  and a boss (13/1/1).
- **Tangent chain:** one edge is enough, FreeCAD rounds the tangentially connected ones too (same volume as selecting all eight). `expected_count` counts the selected
  edges, not the rounded ones.
- **Finding F1 (1.1.4 only, fixed):** after a fillet or chamfer on **vertical** pad edges the **first** change of the pad or its sketch failed
  (`Invalid edge link`); `sketch_set_constraint_value` reported success while doing so. Cause: FreeCAD 1.1.4 still renames edges created from sketch points internally during the first two
  recomputes, and the fillet had remembered the earlier name. 26.3.0 has stable names at once. A single recompute after creation did not help reliably.
  Now `partdesign_fillet` and `partdesign_chamfer` on 1.x recompute the base **beforehand** until no name changes any more (at most five times).
  Thickness, draft (measured on faces), `part_fillet` and `part_chamfer` were not affected.
  **Limit:** fillets that already exist or were created in the user interface are not covered; datum axes and external geometry on such edges were not examined.

## Decisions

| No. | Question | Recommendation |
|---|---|---|
| E1 | Fix finding F1? | **Yes, before K1.** Implemented differently than first proposed: recompute the base **before** the fillet/chamfer, see finding F1 |
| E2 | Is `expected_count` required? | **Yes**, otherwise a filter that is too wide silently rounds too many edges |
| E3 | Own parameter `edge_filter` or an object inside `edges`? | **Own parameter**, `edges` stays unambiguous |
| E4 | `of_feature` in K1? | **Only if the probe shows it reliably on both versions**, otherwise exclude |
| E5 | Scope first? | **K1** (PartDesign), then K2 (Part and batch) |
| E6 | Tangential edges selectable? | **No** |

## Evidence

Native `test_edge_filter_and_first_change_after_dressup`, MCP gate `edge_filter` (`--edge-filter-only`, 33rd stage-12 gate). K2: native `test_edge_filter_on_part_objects_and_in_batches`,
host test `test_dressup_steps_take_an_edge_filter`, second part in the same gate. Full runs in [memory.md](../memory.md).

## Acceptance criteria

1. Plate with a hole: four outside edges, top edge of the hole and inside edges of a pocket, each in one call, volume analytic.
2. Wrong count, empty match, ambiguous face, `edges` and `edge_filter` together: error, document unchanged, no open transaction.
3. Then change a dimension: the fillet follows on both versions, also on the first change (F1).
4. K2: plate with fillet in one batch, one undo step, rollback on a wrong count.
5. Moved Body, undo/redo, save and open. Host, native and MCP tests on 1.1.4 and 26.3.0, then stage 12.
