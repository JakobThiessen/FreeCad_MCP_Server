---
name: freecad-drawing
description: Create technical drawings with TechDraw - sheet layout, views, sections, dimensions, title block, BOM table, balloons and PDF, SVG or DXF export. Use when asked for a drawing, a print sheet or an assembly drawing with parts list.
---

# Technical drawings

Toolset `techdraw` (default set); parts lists also need `assembly`. Paper coordinates are mm from the bottom left and give the
centre of a view or table.

## Steps

1. Finish and recompute the model. Get the part size (`measure`) to choose sheet and scale.
2. `techdraw_list_templates`, `techdraw_create_page`; fill the title block with `texts` (the result lists `editable_texts`).
3. Plan the layout before placing: printed size = model size x scale. Leave room for dimensions and keep the title block
   area free.
4. Views: `techdraw_create_projection_group` (first-angle Front/Top/Right) or `techdraw_create_view` (with viewing `direction`);
   `techdraw_create_section` (normal perpendicular to the base view direction), `techdraw_create_detail`.
5. Set `hidden_lines`, `center_marks`, `center_lines` with `techdraw_set_layout` before dimensioning.
6. `techdraw_list_geometry` per view, then `techdraw_create_dimension` with those selections: overall sizes first, then hole
   positions from one reference edge (`chain_x`, `ordinate_x` and the _y forms), then diameters and radii (x, y may be omitted).
   `tolerance` for fits, `count` for repeated holes. Each size once. The centre of every full circle is listed as a vertex:
   use these for hole distances.
7. Notes: `techdraw_create_annotation`, `techdraw_create_leader` (weld symbol, GD&T frame).
8. Assembly: `assembly_create_bom`, `techdraw_create_bom_table`, then `techdraw_create_balloons` on a view that shows the
   assembly or its exploded view. The table takes all BOM columns; `cell_range` (e.g. `A1:D9`) cuts it to the needed ones.
   Keep the view well inside the sheet: balloons without room are reported as `unplaced` (`out_of_paper`); move the view and
   call again with `items`.
9. Check: `techdraw_inspect_page(check=true)` and `capture_view(page_name=..., width=1600)`; fix with `techdraw_set_layout`.
10. `techdraw_export_page` (pdf, svg, dxf), absolute path.

## Known traps

- A diameter placed without x, y can cross a neighbouring view; `check=true` does not see text overlaps. Look at the picture and
  give x, y.
- Only the view centre is checked against the sheet: a large view can hang over the edge. Read the warnings of the projection
  group and the findings `view_off_paper`, `text_off_paper`, `views_overlap`, `view_overlaps_title_block`.
- The BOM table does not check the title block or views; balloons do not check occlusion. Read `unmatched` and `unplaced`.
- After model changes: `techdraw_update_page`, then `techdraw_update_bom_annotations` (`orphaned`, `rows_without_balloon`).
  Export does not recompute.
- `drawing_reference_lost` / `drawing_reference_stale`: nothing is reassigned; list the geometry again and create the dimension new.
- Built-in title blocks are emptied of sample text unless `keep_sample_texts=true`; never invent names or dates.
- GD&T symbols follow their view through `techdraw_set_layout` and `techdraw_update_page`; look at weld symbols after a move.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| `overall_extent_missing`, `circle_without_dimension` | Part cannot be made from it | Add the dimension |
| `title_block_empty` | Sheet is anonymous | Ask for the entries |
| Not looked at the page picture | Overlaps unnoticed | `capture_view(page_name=...)` |
| Check has no findings | Heuristics only, not proof of completeness | Say so |
