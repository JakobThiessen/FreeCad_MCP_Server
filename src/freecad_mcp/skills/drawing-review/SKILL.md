---
name: freecad-drawing-review
description: Review and repair a TechDraw drawing in a loop - run the check, look at the page picture, fix, repeat. Use after making a drawing, or when asked to check a drawing or what is missing on it.
---

# Drawing review

Creating the sheet is covered by the skill `drawing`; this is the loop afterwards. Read only until the findings are sorted.

## Loop

1. `techdraw_update_page`, then `techdraw_inspect_page(check=true)`. Read `findings` and `coverage` (`not_checked`,
   `skipped_on_this_page`).
2. Look at the picture: `capture_view(doc_name=..., page_name=..., width=1600)`. The check does not see texts on view
   edges, leaders crossing dimensions or an unclear layout.
3. Sort the findings: `error` first, then `warning`, then `info`. For every `heuristic=true` finding decide whether it is
   real; a size given in a way the check does not know is fine, say why you leave it.
4. Fix one group at a time (table), then run the check and look again.
5. Stop when no real finding is left, at the latest after three rounds; then report what remains.

## Findings and fixes

| Finding | Fix |
|---|---|
| `overall_extent_missing`, `circle_without_dimension`, `arc_without_dimension` | `techdraw_create_dimension` (`count` for equal holes) |
| `position_missing` | Dimension from one end or the middle along that axis (`distance_x/_y`, `ordinate_x/_y`); bolt circle: note with PCD |
| `slot_dimension_missing` | Width (radius or distance), length between the arc centres, position of one centre |
| `chamfer_without_dimension`, `angle_without_dimension` | Both legs or `kind="angle"`; or a note such as `2x45°` |
| `dimension_duplicate`, `dimension_chain_closed` | Delete the superfluous dimension (`delete_object`); ask before removing one the user made |
| `thread_without_callout` | `techdraw_create_annotation` / leader with e.g. `M6` |
| `datum_reference_missing` | `techdraw_create_leader` with `gdt={"datum": "A"}` on the datum feature |
| `text_overlap`, `views_overlap`, `text_off_paper`, `view_off_paper` | `techdraw_set_layout` (new x, y, or smaller scale) |
| `dimension_reference_broken`, `view_not_current`, `view_source_lost` | Update the page; create lost dimensions again |
| `title_block_empty`, `title_block_sample_text` | Ask the user for the entries; never invent names or dates |

## Report

Say which findings were fixed, which were left and why, and what the check does not cover: fits and tolerances, surface
finish, material, edge condition, whether the views suffice. A clean result is not a release for manufacturing; a person
has to approve the drawing.
