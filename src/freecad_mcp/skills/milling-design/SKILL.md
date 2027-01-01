---
name: freecad-milling-design
description: Check and change a part so that it can be milled - inside corner radii, wall and floor thickness, pocket depth and tool access - before CAM. Use when asked for a part to be CNC milled, machinability, design for manufacturing or before creating toolpaths.
---

# Design for milling

Default toolsets; the simulation proof needs the opt-in `cam` (skill `cam`). There is no automatic manufacturability analysis:
the checks below are queries you run and judge.

## Ask

Material, machine (3-axis?), tools on hand with diameter and cutting length, how it is clamped, tolerances that matter.

## Rules of thumb

| Item | Guide value |
|---|---|
| Inside vertical corner radius | at least tool radius, better 10 to 30 % more |
| Pocket depth | up to 3 x tool diameter easy, above 5 x difficult |
| Wall thickness | metal from about 1 mm, plastic from about 2 mm; higher walls need more |
| Floor under a pocket | not below the wall value |
| Floor-to-wall edge | sharp is free with a flat endmill; a floor fillet needs a bullnose or ball |
| Holes | standard drill sizes, depth up to about 5 x diameter, drill point at blind ends |
| Outside edges | chamfer is cheaper than fillet |

## Checks

1. Sharp inside corners: `list_subelements(kind="edge", filters={"geometry_type": "line", "axis": [0,0,1], "convexity":
   "concave"})` (axis = tool direction). Any hit cannot be milled with a round tool: `partdesign_fillet` with `edge_filter` and
   `expected_count`, or relief holes where a mating part needs the corner.
2. Existing radii: faces with `{"geometry_type": "cylinder"}`: smallest inside `radius` sets the largest tool.
3. Thickness: `select_subelement` opposite faces (filters `normal` and `bbox`), `measure_distance`; `capture_view(section=...)`
   across thin places.
4. Depth over diameter: compare face heights with the tool's cutting length.
5. Access: look along each machining direction (`capture_view(direction=...)`). What is hidden is an undercut and needs another
   setup or a special tool; count the setups.
6. Proof: `cam_create_job`, `cam_create_tool_controller` (real diameter, speed, feeds), `cam_create_operation(kind="pocket",
   base=[{"object", "subelements"}], step_down_mm)`, `cam_check(simulate=true)`. `remaining_on_part` shows what the tool cannot
   reach; ridges along pocket walls need an extra `profile` (`side="Inside"`) pass. `shank_collisions` and
   `deeper_than_cutting_edge` show too short tools.

## Limits

- The edge query only finds corners parallel to the given axis; check every setup direction.
- No holder, clamp or deflection check. Convexity does not cover tangent or seam edges.

## Red flags

| Thought | Instead |
|---|---|
| "The CAD model is valid, so it can be milled" | Run the checks |
| "Fillet all edges" | Only inside vertical ones are required |
| "The simulation leaves a bit, fine" | Name where and how much; ask whether the mating part cares |
