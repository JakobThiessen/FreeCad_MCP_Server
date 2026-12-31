---
name: freecad-gears
description: Model spur gears and gear stages and check their motion with the FreeCAD MCP tools. Use when asked for gears, a gearbox, a transmission ratio, module, centre distance, backlash, rack and pinion or belt drive.
---

# Gears and gearboxes

## Say first what is not there

No gear generator, no gear workbench, no tooth or strength calculation, no helical, bevel, worm or planetary support. You build the
spur gear outline from computed points (chords approximate the involute). `partdesign_helix` and `part_helix` do not make gear teeth.
Treat the result as a model for layout, motion and prototypes, not as a manufacturing drawing.

## Numbers (module m, teeth z, pressure angle a = 20 deg)

- pitch d = m z; tip da = m (z + 2); root df = m (z - 2.5); base db = d cos a
- centre distance a_c = m (z1 + z2) / 2; ratio i = z2 / z1 (driven turns the other way, at 1/i)
- z below 17 would undercut without profile shift: avoid it or tell the user
- both gears need the same m and a. For a given ratio and centre distance, solve for integer z and report the real ratio.
- Tooth thickness on the pitch circle s = pi m / 2 - jt / 2, where jt is the wanted circumferential backlash (shared by both gears).
  A larger centre distance also adds about 2 da_c tan(a).

Flank point at radius r (rb..ra), half tooth angle: psi(r) = s / d + inv(a) - inv(acos(rb / r)), inv(x) = tan x - x.
Points are (r cos(+-psi), r sin(+-psi)). Below rb continue radially with psi(rb) down to the root.

## Build one gear

1. Store m, z, width, bore in `create_varset` (the tooth points do not follow later changes: say so).
2. `partdesign_body`; `partdesign_primitive(kind="cylinder", radius=df/2, height=width)`.
3. Sketch on XY in that body: `sketch_add_polygon` with ONE tooth (6-10 points per flank, tip point, and a start slightly inside
   df/2 so the pad overlaps the cylinder). Centre it on +X. `partdesign_pad`.
4. `partdesign_polar_pattern(feature_name=<pad>, axis="Z", occurrences=z)` (limit 100 teeth).
5. Bore and keyway with `partdesign_pocket`; a key with `part_standard(kind="parallel_key")`.
6. Check the bounding box against da, `part_validate`, and `capture_view(views=["top","isometric"])`.

## Assemble and move

1. `assembly_create`; `assembly_add_component` for a frame/shaft carrier and each gear, centres a_c apart, axes parallel.
   `assembly_set_grounded` on the carrier.
2. Phase the second gear so a space faces the first tooth: with centres along +X, rotate it about its axis by 180/z2 degrees if z2
   is even, 0 if odd (`assembly_set_component_pose`).
3. `assembly_create_joint(joint_type="revolute")` for each gear against the carrier.
4. `assembly_create_joint(joint_type="gears", distance=r1, distance2=r2)` with the pitch radii. `belt` (same direction, same
   arguments), `rack_pinion` (`distance` = pinion radius, rack on a `slider`) and `screw` (`distance` = pitch) work likewise.
5. `assembly_check_collisions(motion={"drives":[{"component": <gear1>, "rotate": {"axis":[0,0,1], "center":[x,y,z],
   "angle": 360/z1}}], "steps": 36, "gif_path": <new .gif>})`. Drive only the input; coupled parts follow and are listed in
   `motion.coupled`. One tooth pitch is enough for the mesh; sweep further only for housing clearance.

Verify: `collision_free`, the coupled `rotate_deg` equals -360/z2 per pitch of gear1, no `coupling_warnings`.
Also check once with a gear deliberately out of phase if you need proof that the check detects contact.

## Traps

- The coupling is kinematic: setting a pose alone does not turn the partner, and tooth contact does not drive anything.
- Zero backlash flanks report touching or tiny overlaps from the chord approximation; give jt > 0 and more points per flank.
- Few steps can jump over a collision.

## Red flags

| Thought | Instead |
|---|---|
| "Discs of pitch diameter are good enough" | Say it is a placeholder, or model the teeth |
| "Collision free, so the gearbox works" | It only shows no overlap at the checked steps |
| "I will give a torque or lifetime" | Not available; refer to a gear calculation |
