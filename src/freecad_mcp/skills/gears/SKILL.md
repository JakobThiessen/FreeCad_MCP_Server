---
name: freecad-gears
description: Design, create and check gears and gear stages and their motion with the FreeCAD MCP tools. Use when asked for gears (spur, helical, internal, planetary), a gearbox, a transmission ratio, module, centre distance, backlash, rack and pinion, chain or belt drive, spline.
---

# Gears and gearboxes

## With the gear toolset (preferred)

The tools `gear_*` need `FREECAD_MCP_TOOLSETS=all,gear`. If they are missing, ask the user to add `gear` to that variable and restart
the MCP client; build by hand (below) only if that is not possible.

1. Design first: `gear_design(module, teeth1, teeth2, ...)` gives centre distance, profile shifts, contact ratio, undercut, forces and
   an estimated safety. Fix the numbers before creating anything. A wanted centre distance goes into `centre_distance`.
2. Create: `gear_create_pair` (also `internal=true`), `gear_create_planetary`, `gear_create` (single, rack) or `gear_create_wheel`
   (sprocket, pulley, spline). Give bore, keyway, backlash here; do not add the bore with a pocket afterwards.
3. Check: `gear_check(gear1_name, gear2_name)` after creating, moving or regenerating. `fits` false lists why.
4. Change: `part_regenerate(obj_name, changes={...})`; the mate is not changed with it.
5. Document: `gear_data_table`, then `techdraw_create_bom_table` with the returned `cell_range` on the drawing.

Say what is not there: bevel and worm gears, tolerances, flank modifications. The safety factors are estimates, not a proof of load
capacity. Sprocket, pulley and spline tooth forms are simplified (the result's warnings say how).

## By hand, without the gear toolset

Spur gears only: a tooth profile from computed points (chords approximate the involute), no calculation and no helical teeth.
`partdesign_helix` and `part_helix` do not make gear teeth. Treat the result as a model for layout, motion and prototypes.

### Numbers (module m, teeth z, pressure angle a = 20 deg)

- pitch d = m z; tip da = m (z + 2); root df = m (z - 2.5); base db = d cos a
- centre distance a_c = m (z1 + z2) / 2; ratio i = z2 / z1 (driven turns the other way, at 1/i)
- z below 17 would undercut without profile shift: avoid it or tell the user
- both gears need the same m and a. For a given ratio and centre distance, solve for integer z and report the real ratio.
- Tooth thickness on the pitch circle s = pi m / 2 - jt / 2, where jt is the wanted circumferential backlash (shared by both gears).
  A larger centre distance also adds about 2 da_c tan(a).

Flank point at radius r (rb..ra), half tooth angle: psi(r) = s / d + inv(a) - inv(acos(rb / r)), inv(x) = tan x - x.
Points are (r cos(+-psi), r sin(+-psi)). Start the involute at r_s = max(rb, df/2 - 0.5); if r_s is above df/2 - 0.5, add one point
at radius df/2 - 0.5 with the angle psi(r_s), so the tooth overlaps the root cylinder. Order: that point (-psi), the flank from
r_s to da/2 (-psi), the tip point (da/2, 0), the other flank back to r_s (+psi), the last point (+psi).

### Build one gear

1. Store m, z, width, bore in `create_varset` (the tooth points do not follow later changes: say so).
2. `partdesign_body`; `partdesign_primitive(kind="cylinder", radius=df/2, height=width)`.
3. Sketch on XY in that body: `sketch_add_polygon` with ONE tooth (6-8 points per flank; more only makes the checks slower).
   Centre it on +X. `partdesign_pad`.
4. `partdesign_polar_pattern(feature_name=<pad>, axis="Z", occurrences=z)` (limit 100 teeth).
5. Bore and keyway with `partdesign_pocket(through_all=true, reversed=true)` from a sketch on XY: without `reversed` it cuts
   below the gear and only warns ("had no effect", `volume_change` 0). A key is `part_standard(kind="parallel_key")`.
6. Check the bounding box against da, `part_validate`, and `capture_view(views=["top","isometric"])`.

## Assemble and move

The order matters: a revolute joint turns the gear back to the rotation of its connector, so phase AFTER the revolute joints.

1. `assembly_create`; `assembly_add_component` for a frame/shaft carrier and each gear, centres a_c apart, axes parallel.
   `assembly_set_grounded` on the carrier.
2. `assembly_create_joint(joint_type="revolute")` for each gear: cylinder face of the shaft on the carrier, cylinder face of the
   bore on the gear. The joint puts the middles of the two faces together, so the gear moves along the axis: make the shaft seat as
   long as the gear is wide, then read the new `Placement` (`get_properties`) and keep that z.
3. Phase with `assembly_set_component_pose` (angles in degrees, pitch p2 = 360/z2). Gear1 turned by t1, direction from gear1 to
   gear2 b (0 = +X):
   t2 = (b + 180 - 180/z2 + (z1/z2) x (b - t1)) mod p2.
   With b = 0 and t1 = 0 this is 180/z2 for even z2 and 0 for odd z2.
4. Check the pose before coupling: `assembly_check_collisions(between=[["<gear1>"],["<gear2>"]], interference_only=true)` must be
   empty. Turned by another half pitch (p2/2) it must report overlap: that proves the check detects contact.
5. `assembly_create_joint(joint_type="gears", distance=r1, distance2=r2)` with the pitch radii and no subelements. `belt` (same
   direction, same arguments), `rack_pinion` (`distance` = pinion radius, rack on a `slider`) and `screw` (`distance` = pitch) work
   likewise.
6. `assembly_check_collisions(motion={"drives":[{"component": <gear1>, "rotate": {"axis":[0,0,1], "center":[x,y,z],
   "angle": 360/z1}}], "steps": 36})`, optionally `gif_path` (new .gif). Drive only the input; coupled parts follow and are listed
   in `motion.coupled`. One tooth pitch is enough for the mesh; sweep further only for housing clearance.

Verify: `motion.collision_free`, `motion.coupled` shows `rotate_deg` = -360/z2 for one pitch of gear1, no `coupling_warnings`.

## Run time

Each step costs seconds on toothed solids (measured: about 2 s per pose for 20/30 teeth with 8 points per flank, 90 s for 36
steps). A collision check may run up to 10 minutes and a motion ends itself after `motion.max_seconds` (default 540): then
`complete` is false and `collision_free` false although nothing may collide; check fewer steps or a part of the motion. It cannot
be cancelled and other calls wait for it. Overlapping teeth (wrong phase) make every step much slower, so check the static pose
first.

## Traps

- The coupling is kinematic: setting a pose alone does not turn the partner, and tooth contact does not drive anything.
- The chords lie inside the involute, so jt = 0 shows no overlap either: a clean check says nothing about real backlash. Give the
  jt the process needs.
- Few steps can jump over a collision.

## Red flags

| Thought | Instead |
|---|---|
| "Discs of pitch diameter are good enough" | Say it is a placeholder, or model the teeth |
| "Collision free, so the gearbox works" | It only shows no overlap at the checked steps |
| "I will give a torque or lifetime" | `gear_design` gives an estimate only; for a proof refer to a gear calculation |
