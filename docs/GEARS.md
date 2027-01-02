# Gears and drive wheels

**English** | [Deutsch](GEARS.de.md)

Opt-in toolset `gear`: start the MCP server with `FREECAD_MCP_TOOLSETS=all,gear`.

| Tool | Purpose |
|---|---|
| `gear_design` | Calculate a gear or pair without creating anything |
| `gear_create` | External gear, ring gear or rack |
| `gear_create_pair` | Two gears placed and phased so that they mesh |
| `gear_create_planetary` | Sun, planets and ring |
| `gear_check` | Do two placed gears work together? |
| `gear_data_table` | Gear data as a spreadsheet for the drawing |
| `gear_create_wheel` | Chain sprocket, timing belt pulley, involute spline shaft or hub |

Gears and wheels are plain solids that remember their values: `part_regenerate` with `changes` rebuilds one in place
(name and placement are kept). The other gears of a pair are not changed with it: check again with `gear_check`.

## Geometry

- `module` is the normal module m_n. Helical gears use the transverse module m_t = m_n / cos(beta) and d = m_t z.
- Flanks are involutes (splines through exact points). The root is the curve that the rounded tip of a rack tool
  (radius 0.38 m) generates, so undercut of small tooth numbers is visible in the model.
- Tip diameter d + 2 m (1 + x), root diameter d - 2 m (1.25 - x).
- `helix_angle` positive = right hand. External pairs have opposite hands, a ring gear the same hand as its pinion.
- `backlash` thins the teeth on the pitch circle; for pairs it is the total, split between both gears.
- The axis is `direction` (default Z), `position` is the centre of the face the width starts at, tooth 1 points to +X.

## Pairs

- Without profile shift the centre distance is m_t (z1 + z2) / 2, for a ring gear m_t (z2 - z1) / 2.
- `centre_distance` instead of shifts: the sum x1 + x2 follows from the working pressure angle; without given shifts the
  pinion gets the larger share. The tips are shortened so that the root clearance stays.
- Ring gears: the teeth are shortened when their tips would reach into the pinion's root (the result says by how much).
  Ring gears have no profile shift, and the tooth numbers must differ by at least 10.
- Planetary sets: ring = sun + 2 planet teeth, (sun + ring) divisible by the number of planets, and the planets must not
  touch each other. Carrier, pins and bearings are not created.
- For motion in an assembly give each gear its own revolute joint, then a `gears` joint with the pitch radii
  (see the skill `gears`).

## Checking

`gear_check` compares module, pressure angle, helix hand, axes, centre distance and contact ratio and then cuts both
gears across and turns them through one pitch. Colliding teeth (wrong phase, too small a centre distance) are reported
with the overlapping area. It proves free rolling at the checked positions, not a load capacity.

## Inspection measures and strength

- `span_measure` W_k over `span_teeth` teeth and `measure_over_balls` with `ball_diameter` are nominal values,
  reduced by the given backlash. Manufacturing tolerances (DIN 3967) are not included.
- The safety factors follow the scheme of DIN 3990 with one overall load factor, approximate form factors and typical
  material values. They are for comparing designs. They are **not** a verification of load capacity.

## Drive wheels

| Kind | Arguments | Note |
|---|---|---|
| `sprocket` | `chain` 06B..16B, `teeth` | Simplified ISO 606 gap, single strand |
| `pulley` | `profile` gt2, htd3m, htd5m, `teeth` | Approximate groove form, fine for printing and layout |
| `spline_shaft`, `spline_hub` | `module`, `teeth` | 30 degree involute flanks, not dimensioned to DIN 5480 or ISO 4156 |

## Not covered

Bevel gears, worm gears, crossed helical gears, profile shift of ring gears, flank modifications (crowning, tip
relief), gear tolerances and a full strength verification.
