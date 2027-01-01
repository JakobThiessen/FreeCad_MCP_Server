---
name: freecad-assembly-instructions
description: Make assembly instructions with exploded view, parts list, position balloons, step pictures and an animation. Use when asked for assembly instructions, a build guide, an exploded drawing or how something is put together.
---

# Assembly instructions

Toolsets `assembly` and `techdraw` (default set). Build the assembly first (skill `mechanisms`, screws: `screw-joints`).
There is no tool that writes a manual: deliver drawing pages, pictures and the step text in your answer.

## Steps

1. One source object per kind of part, added once per use with `assembly_add_component` (position, rotation): then the BOM counts
   them. Two separate `part_standard` calls with the same size give two BOM rows and a wrong label (`M5x001`).
2. Hide the source objects (`set_visibility`), `recompute_document`.
3. `assembly_create_exploded_view(mode="axis"|"radial"|"manual")`; for screws and stacked parts `manual` with `offsets` per
   component along their insertion direction is clearest.
4. `assembly_create_bom(assembly_name, columns=["Index","Name","Quantity", ...])`; extra columns like `.Material` need
   `add_properties` on the source parts. `assembly_export_bom` for CSV (`semicolon` for German Excel), JSON or XLSX.
5. `techdraw_create_page`, `techdraw_create_view` of the exploded view, `techdraw_create_balloons(view_name, bom_name,
   assembly_name)`, `techdraw_create_bom_table`. A second view of the assembly shows the finished state.
6. Step pictures: `capture_view(objects=[...])` with the components present after each step, same `direction` every time, in the
   order of assembly. `objects` shows them at their assembled position.
7. Animation: `assembly_check_collisions(motion={"drives": [{"component", "translate"}], "steps": 8, "gif_path": ...},
   interference_only=true)`. The move starts at the current pose, so this shows removal; describe it as taking apart, or set the
   start pose with `assembly_set_component_pose` and drive in. It also proves the insertion path.
8. Write one short step per picture: parts by balloon number, screw size and count, tool (key size), anything to check.
9. `capture_view(page_name=..., width=1600)`, then `techdraw_export_page` (pdf).

## Rules of thumb

- One action per step, at most a handful of parts; start with the heaviest part lying stably.
- Order screws so that nothing gets covered before it is tightened; check tool access with a pictured side view.
- Torques only if the user or a standard they name gives them.

## Limits and traps

- The exploded view and the BOM are snapshots: after changes `assembly_update_exploded_view`, `techdraw_update_page`,
  `techdraw_update_bom_annotations`.
- No dashed assembly lines between exploded parts. Balloons do not check occlusion: look at the page.
- BOM table columns are equally wide and long names run into the next column; shorten names or lower `text_size`.
- A screw in a core hole overlaps in the collision result (thread not modelled): expected, say so.
- `capture_view` fails with `geometry_not_ready` until you recompute.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| `unmatched` or `unplaced` in balloons | Numbers missing on the drawing | Move the view, give `positions` |
| Quantities all 1 for screws | Separate sources | Reuse one source |
| Path never checked | Part may not go in | Run the motion |
