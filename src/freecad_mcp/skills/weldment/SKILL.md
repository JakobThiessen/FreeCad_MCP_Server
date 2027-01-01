---
name: freecad-weldment
description: Design welded frames and brackets with profile members, fillet weld bodies, weld symbols and a cut list. Use when asked for a welded frame, table, rack, welding drawing, weld seams or a profile cut list.
---

# Weldments

Default toolsets (`part`, `draft`, `techdraw`). No tool checks strength, distortion or weldability.

## Ask

Load and use, material, profiles available at the workshop (size, wall), welding process, whether the shop sets the seam sizes.

## Steps

1. Skeleton: one object with straight edges along the member axes, e.g. `draft_create_element` (`wire`, `closed`) or a sketch.
   The axes are the section centres, so outer size = axis size + section width.
2. `part_sweep(path_name, frame={"section": "rect_tube"|"round_tube"|"angle"|"flat", "width", "height", "thickness"})`. The result
   carries `members` (length, cut angles), `cut_list` and `stock_length_mm`. Corners of two members are mitred; at nodes with
   more members the first runs through. Plates, posts and gussets: normal part tools, touching the frame.
3. Seams: `select_subelement` the two faces of each corner, then `part_weld(seams=[{face1, face2, a_mm}, ...], sheet_name=...)`.
   Give all seams in one call: one list and one total. The sheet holds the seam list.
4. Cut list on paper: the frame result is not a spreadsheet. `create_spreadsheet`, `set_spreadsheet_cells(doc_name, obj_name,
   cells)` with position, quantity, length, cut angles, section.
5. Drawing: `techdraw_create_page` (template name from `techdraw_list_templates`, e.g. `ISO/A3_Landscape_blank.svg`),
   `techdraw_create_view` with all parts as `source_names`, dimensions, `techdraw_create_bom_table(bom_name=<sheet>)`.
6. Weld symbols: `techdraw_create_leader(view_name, points, weld={"symbol": "fillet", "size": "a3", "all_around": ...})`.
   `points` are paper mm relative to the view centre; put the first point on the seam and check the picture.
7. `capture_view(page_name=..., width=1600)`; `check_interference` between parts that should only touch.

## Seam sizes (rules of thumb, not a calculation)

- Throat `a` about 0.5 to 0.7 x the thinner wall; not below 3 mm on plate from about 4 mm. Leg = a x 1.41.
- Thin tube (2 mm wall): a about 2, or butt weld the mitre as the shop does it.
- Short stitch seams are often enough and distort less than all-around.
- Closed tube ends and drain or vent holes for galvanising are the shop's requirement: ask.

## Limits

- Only fillet welds are modelled: no butt welds, grooves, weld preparation, penetration or stitch pattern. Put those into the
  symbol text or `techdraw_create_annotation`.
- Symbols are AWS style drawings, not linked to the weld bodies and not checked against ISO 2553.
- Frames and weld bodies are fixed copies: after changes run `part_regenerate`.
- Weld mass is computed for steel.

## Red flags

| Thought | Instead |
|---|---|
| "a3 everywhere is safe" | Say it is a guess; ask who is responsible for the seams |
| "The cut list length is the saw length" | Check mitre convention and add the saw allowance with the shop |
| "The symbol shows the weld, done" | Compare symbols with the seam list, one per seam or group |
