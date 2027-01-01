---
name: freecad-screw-joints
description: Design a screw joint - screw size and length, core and clearance holes, counterbore or countersink, thread engagement depth and standard screws and washers. Use when asked to screw parts together, for tapped holes, counterbores or which screw length.
---

# Screw joints

Default toolsets. Hole table, part kinds and library: skill `standard-parts`. No tool calculates preload or strength.

## Ask

Load and direction, material of the threaded part, screw head wanted (flush?), how often it is opened, tools on hand.

## Rules of thumb

- Thread engagement: steel about 1 x d, brass 1.25 x d, aluminium 1.5 to 2 x d, plastic 2 to 2.5 x d (better an insert, or a
  through screw with nut).
- Core hole depth = engagement + about 3 thread pitches; leave a bottom under it.
- Edge distance (hole centre) at least 1.5 x d, spacing at least 3 x d.
- Screw length = clamped thickness under the head + washer + engagement, then the next standard length that fits the hole.
- Counterbore for ISO 4762: depth about d + 0.4; with a washer under the head add its thickness.

## Steps

1. Two PartDesign bodies touching, not overlapping. `select_subelement` the top face of the clamped part.
2. `partdesign_screw_connection(head_face, target_body, positions, screw="M5", head="socket_head"|"countersunk"|"none",
   thread_depth)`. Positions are document points on that face. Read `clamped_thickness`, `thread_depth`, `max_screw_length`,
   `through`.
3. Place the screw: `list_subelements` edges (`filters={"geometry_type": "circle", "radius": {"min": 2.7, "max": 2.8}}`), pick the
   small hole edge at the counterbore bottom with `select_subelement` and a `bbox` filter, then `part_standard(kind=
   "socket_head_screw", seat=...)`. Size and length follow; read the warnings (`clamps x mm, y mm in the thread`) and compare y
   with the engagement above; set `length` if too short.
4. Washer: `part_standard(kind="washer", seat=...)`, select the edge again, then the screw with `seat_offset` = washer thickness.
5. `check_interference(first={"document","object"}, second=...)`: screw against clamped part must not overlap; screw in the core
   hole overlaps (thread not modelled). `capture_view(section={"axis": "y", "offset": 0})` through the axis.
6. Holes without a second body: `partdesign_hole_pattern` (`cut_type`, `cut_diameter`, `cut_depth`) or `partdesign_hole`
   (`threaded`, `thread_size`).
7. For a parts list, reuse one screw object per size with `assembly_add_component`; a second `part_standard` of the same size
   gets an altered label (`M5x001`).

## Limits

- Sizes M3 to M12 in `partdesign_screw_connection`; no nuts or pockets for inserts are cut by it.
- Selections are stale after every change: select again.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| Engagement below the guide value | Thread may strip | Longer screw or deeper hole |
| Length above `max_screw_length` | Screw bottoms out | Shorter screw or deeper hole |
| Blind core hole in thin part | No room for the tap | Through hole or nut |
