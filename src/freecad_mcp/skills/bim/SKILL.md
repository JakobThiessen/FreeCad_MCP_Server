---
name: freecad-bim
description: Model buildings with the FreeCAD MCP bim toolset. Use when asked for a house, floor plan in 3D, levels, walls, windows, doors, roofs, stairs, rooms, quantities or IFC.
---

# BIM

Needs the opt-in toolset `bim` (`FREECAD_MCP_TOOLSETS=all,bim`); if `bim_` tools are missing, say so. Lengths in mm, document-global.
No structural or building code check, no cost or time planning. See docs/BIM.md.

## Steps

1. Work out the plan: outer size, wall thickness, storey height, opening table (wall, offset, width, height, sill).
2. `bim_create_structure` `project` > `site` > `building` > `level` (`elevation`, `height`), passing `parent`.
3. `bim_create_wall(spec={"base":{"kind":"points","points":[...]},"width":200,"height":2800,"align":"Center","level":...})`.
   Put the points at z = level elevation: a level groups, it does not move objects. One wall per side gives clear opening offsets
   and lets `bim_create_space` use them.
4. Slabs, columns, beams: `bim_create_structure_element(..., level)` (column/slab centred in XY, rising from z; beam runs along
   +X). Without `level` the element is in no container and an IFC export of the project leaves it out.
5. `bim_create_opening(host, preset, width, height, offset, sill, sill_board)`; presets e.g. `Fixed`, `Open 1-pane`,
   `Simple door`, `Glass door`, `Opening only`. `offset` runs from the wall base start to the left edge. `sill_board` is an
   object such as `{"projection_mm": 40}`, not `true`.
6. Roof: closed wire (`draft_create_element`) then `bim_create_roof(base, thickness, angle, run, overhang, level)`, or instead
   of `angle`/`run` `edges=[{"angle":35,"run":2100},{"angle":90},...]` per side (angle 90 = gable). `overhang` is one value for
   all eaves; `gable_walls={"thickness_mm": 200}` closes the gables.
7. `bim_create_stairs(length, width, height, steps, level)`; width extends to local -Y; read the riser/tread warning.
   Railing with `bim_create_element(kind="railing")`; fence, truss, pipe, rebar with `bim_create_specialist`.
8. `bim_set_material` (name or `layers`, outside to inside, sum = wall width), then `bim_create_space(walls or base, level)`,
   then `bim_set_ifc`. Spaces follow later material, opening and wall edits; a change that would break a space is refused.

Edit with `bim_edit_element`, move between levels with `bim_set_containment`, release openings with `bim_set_hosting`.

## Verify

- `bim_inspect` for hierarchy and host; `bim_quantities` against your own wall volume minus openings; space `area_m2`.
- `capture_view` all sides; `section=...` or `bim_create_section_plane` to see floor, wall and roof meet. Spaces are drawn as
  solids: pass `objects=[...]` without them to see inside.
- Drawings: `techdraw_create_page`, then `bim_create_section_view`; tables:
  `bim_create_schedule(name, rows=[{"label":"Walls","quantity":"volume","objects":[<level>],"kind":"wall"}])`.

## IFC

`bim_export_ifc(objects, path)` writes IFC4 and reads it back: check entity counts, structure and every `verified=false` warning.
`bim_inspect_ifc` reads a file without importing. `bim_import_ifc(separate_elements=true)` brings geometry only, not parametric
walls or windows: tell the user; check its `verified` and `deviation` too. Export refuses existing files unless `overwrite=true`.

## Traps

- Openings need a straight wall segment and must lie below the wall top; walls built from a solid cannot host them.
- Left alignment of a wall along +X puts it at -Y; check the outer dimensions.
- `layers` walls refuse a width change.
- A roof base must be one closed planar wire.

## Red flags

| Thought | Instead |
|---|---|
| "Walls and a roof make a house" | Floor slab, windows, door, gables, stairs where needed |
| "The IFC export succeeded, done" | Read the verification fields |
| "The design meets the building code" | Not checked; say so |
