---
name: freecad-motion-study
description: Study how a linkage moves (crank-slider, four-bar, piston drives crank), with positions, traced point paths, smallest clearance and collisions along the way. Use when asked for kinematics, a motion path, stroke, reach or "does it collide while moving".
---

# Motion study

Tool `assembly_check_collisions` with `motion`; all parts are put back afterwards. It is kinematics only: no forces,
speeds, accelerations, gravity, friction or play. Build the assembly first (skill `mechanisms`).

## Steps

1. Joints: revolute for pins, slider for guides, one grounded component. Put parts that cross in different layers
   (offset along the pin axis), with the same layer offset in the joint offsets.
2. A coupling joint (gears, belt, rack, screw) can move its parts when created: set their poses again as well.
   Closing a loop: after the last joint read the poses with `assembly_inspect` and check them. The closing
   `assembly_create_joint` can report success and still leave parts tilted, and joints move parts when created. Set every
   moving part to a pose that closes the loop with `assembly_set_component_pose` and `solve=false`.
3. Run `motion={"solver": true, "drives": [...], "steps": n}` with one drive for one input:
   - joint angle: `rotate` of the part about its joint axis (`axis`, `center` on the pin, `angle` over the whole motion);
   - joint distance: `translate` of the sliding part along the slider direction.
4. Add `trace=[{"component": name, "point": [x, y, z]}]` (point in the source model's coordinates) for paths, and
   `clearance=true` for `smallest_clearance`. `gif_path` saves an animation.
5. Check `complete`, `unsolved_steps`, `solver_failure`, then `colliding_steps` and the traces. Compare one or two
   positions with hand calculation (stroke = 2 x crank radius for a centred crank-slider).

## Reading the result

- `traces[].path[i]` is the global position at step i (drive fraction i/steps); it ends before a failed step.
- `solver_failure` names the step, fraction of the motion and reason: out of reach, a driven part not on its joint axis
  (wrong `axis` or `center`), or a dead centre. Nothing after it was checked; do not extrapolate.
- `smallest_clearance` is the smallest distance at the checked steps between pairs with a moving part. Parts directly joined
  by a joint are left out (they touch by design): check those yourself with `between` or by looking.

## Limits

- Without `solver` the driven part is not held while FreeCAD solves: in a linkage the positions are wrong.
- Dead centres: driving the slider to or from full extension can fail or come back on either side of the crank. Drive the
  crank instead, or start away from the dead centre and stop before it.
- A parallelogram or other linkage that can pass into a second assembly mode at a flat position may switch: check the traces.
- A mechanism with freedom left over (more than one input) gets a pose the solver happens to find, not a physical one.
- Gears and screws are followed from the drives only; a linkage output that turns a gear does not carry the next gear.
- A coupling joint on a part of a closed loop: FreeCAD's own recompute may then distort the assembly. The motion check
  puts the parts back; after later edits read the poses with `assembly_inspect`.
- Joint limits do not stop the motion: read `limit_violations`.
- Discrete steps: a thin part can pass between two. Use more steps near contact (max 72).
