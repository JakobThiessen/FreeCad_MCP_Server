---
name: freecad-machine-elements
description: Design shafts with bearings, springs, O-ring grooves, valves, motor mounts and crank drives. Use when asked for a gearbox shaft, bearing choice, spring, seal, valve, NEMA or IEC motor mount, crankshaft or camshaft.
---

# Machine elements

Opt-in toolsets `drivetrain`, `gear`, `springs`, `valve`, `emotor`, `engine`. Gears: skill `gears`.

## Ask

Loads (torque, speed, forces), installation space, required life, material, and which parts are bought.

## Steps

1. Calculate first, without geometry: `shaft_design`, `spring_design`, `seal_design`, `valve_design`, `crank_design`,
   `camshaft_design`. Tell the user the results and warnings.
2. Bearings: `bearing_select` with the loads from `shaft_design`.
3. Create: `shaft_create` then `shaft_mount`; `spring_create`; `seal_groove_create`; `valve_create`; `motor_create`,
   `motor_mount_create`, `coupling_create`; `crank_create`, `crank_inline_create` (several cylinders), `camshaft_create`.
4. Check: `shaft_check`, `crank_set_angle(sweep=true)`, `piston_valve_check`, `check_interference`.
5. Hand over: `shaft_data_table`, TechDraw drawing.

## Red flags

| Sign | Do |
|---|---|
| Safety factor near 1 | Thicker shaft or larger radius, never hide it |
| Results treated as proof | Say they are estimates (simplified DIN 743, ISO 281) |
| Catalogue values for an order | Check them against the maker's data sheet |
