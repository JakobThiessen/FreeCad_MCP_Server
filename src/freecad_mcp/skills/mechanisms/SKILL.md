---
name: freecad-mechanisms
description: Assemble parts with joints, check motion and collisions, make exploded views and export robot models. Use when asked for an assembly, hinge, slider, gear or screw drive, a vise, a robot arm, URDF or MJCF.
---

# Mechanisms and assemblies

Toolset `assembly` (part of the default set).

## Steps

1. Model each part on its own, with real clearance at joints (bore larger than pin). External source documents must be saved.
2. `assembly_create`, `assembly_add_component` per part (position, rotation), then `assembly_set_grounded` for the base.
3. `assembly_create_joint`: fixed, revolute, slider, cylindrical, ball, distance, parallel, angle. Connectors are `FaceN`,
   `EdgeN` or `VertexN` names from `list_subelements` of the component. Set limits (`angle_min`/`angle_max`,
   `length_min`/`length_max`) at once. A joint puts the two connectors onto each other (middle of a face or edge) and turns the
   part to their directions, so it jumps there: pick matching elements (cylinder faces of pin and bore, parallel edges), then read
   the `Placement` and check the position. A slider travels along the direction of its connectors (edge direction or face normal);
   limits count from the joined position.
4. Couplings: gears, belt (`distance`, `distance2` = radii), rack_pinion (`distance` = pinion radius), screw (`distance` =
   pitch). Each part needs its own revolute or slider joint first.
5. `assembly_inspect`: joints, solver state, degrees of freedom (`independent_dof`; `dof_exact` false for loops).
6. `assembly_check_collisions`, then again with `motion={"drives": [...], "steps": n}`: each drive has a `component` and
   `translate` and/or `rotate` (axis, center, angle). `gif_path` saves an animation. `between` limits the pairs,
   `interference_only=true` is faster. Linkages (crank-slider, four-bar) need `motion.solver`: see the skill `motion-study`.
7. Move a state with `assembly_set_component_pose`; edit joints with `assembly_set_joint` (limits, offsets, suppress).
8. Exploded view: `assembly_create_exploded_view` (radial, axis, manual), refresh with `assembly_update_exploded_view`.
9. Parts list: `add_properties` on parts, `assembly_create_bom`, `assembly_get_bom`, `assembly_export_bom`.

## Robot export (URDF / MJCF)

`exchange_export` with `obj_names=[assembly]` and `options={"format": "urdf" or "mjcf", "density": kg/m3}`. Requirements:
exactly one grounded component, every component connected to it, a tree (no loops), only fixed, revolute and slider joints,
sliders with both limits. A revolute joint without both limits becomes continuous (URDF). Meshes go to `<name>_meshes`.
The pose at export time is the zero position. One density for all links; URDF effort and velocity are placeholders: tell the user.

## Known traps

- Coupled parts do not move when you set a pose; only the motion check carries gears, belt, rack and screw along (screw as
  right-hand). Read `motion.coupled` and `coupling_warnings`.
- Joint limits do not stop anything: `assembly_set_component_pose` sets the pose and warns, a motion runs on and lists
  `limit_violations` with `within_limits: false`; `collision_free` speaks about collisions only. `assembly_inspect` shows each
  limited joint's `position`: connector 2 seen from connector 1, so read the sign of the angle there instead of guessing it.
- Motion checks of many faces (gear teeth) take seconds per step and cannot be cancelled; they stop after `motion.max_seconds`
  (default 540) with `complete: false`.
- `lint_document` also reports overlaps between the source bodies lying at their modelling positions; judge the assembly with
  `assembly_check_collisions`.
- URDF and MJCF of one assembly need different file names: both write `<name>_meshes`.
- Motion is checked at discrete steps: a thin part can pass between two. Use more steps near contact.
- The end pose being free does not mean it can be assembled: check the insertion paths as motions too.
- The exploded view is a static snapshot, not linked to the joints.
- A wrong connector gives a solved but wrong joint: check positions with `capture_view` and `measure_distance`.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| Fixed joints where parts should move | Mechanism cannot work | Use revolute or slider |
| More or fewer DoF than the real thing | Missing or redundant joint | Review joint by joint |
| `colliding_steps` or `unsolved_steps` not empty | Motion blocked | Fix geometry or limits, rerun |
| Never ran a motion | Movement is unproven | Run it before claiming it moves |
