# Fully constrained sketch profiles: contract and acceptance

**English** | [Deutsch](SKETCH_PROFILES.de.md)


As of 2026-12-24. **Status: P1-P3 implemented and tested under Windows on FreeCAD 1.1.4 and 26.3.0** (see "Evidence").
P13 implemented with [BATCH_MODELING.md](BATCH_MODELING.md) Q1. Decisions S1-S7 confirmed as recommended on 2026-12-24.
Basis: [AGENTS.md](../AGENTS.md), [CONTRACTS.md](CONTRACTS.md), [COVERAGE.md](archive/COVERAGE.md), [memory.md](../memory.md).

## Reason

`sketch_add_rectangle` sets corners and horizontal/vertical, `sketch_add_slot` tangents and equal radii. Dimensions and position are missing; the
assistant had to add them with several calls and geometry indices. The server could not create named dimensions at all, and
`sketch_info` returned no constraint names. A reference to VarSet variables needed another `set_expression` call per dimension.

Goal: **one call = one profile with 0 additional degrees of freedom, named dimensions and optional binding to variables.**

## Reading rules and limits

- Platform and status values as in [BOM.md](BOM.md): present, partial, missing, tested, excluded.
- Existing `sketch_add_*` and `sketch_constrain_*` tools keep signature and behaviour.
- The tool works only in an **existing** sketch. It creates no sketch, Body or VarSet (reason: finding B3).
- All coordinates sketch-local in mm, angles in **degrees**, counterclockwise from the local +X axis.
- Counts (holes, corners) are fixed numbers. FreeCAD cannot change them through an expression.
- No block or lock constraints. No free profile, no contour from point lists, no text profiles.
- The tool does not check whether a hole lies inside the outer contour. No manufacturing or strength promise.

## Matrix

| ID | Function | Code | Status | Sub-stage |
|---|---|---|---|---|
| P01 | Rectangle, anchor centre or corner | W | tested | P1 |
| P02 | Rectangle with corner radius | W | tested | P1 |
| P03 | Slot with rotation angle | W | tested | P1 |
| P04 | Circle | W | tested | P1 |
| P05 | Named constraints with prefix | W | tested | P1 |
| P06 | `sketch_info`: field `name` per constraint (additive) | R | tested | P1 |
| P07 | Dimensions as expression (VarSet, spreadsheet, object property) | W | tested | P1 |
| P08 | Row of holes and hole grid | W | tested | P2 |
| P09 | Bolt circle | W | tested | P2 |
| P10 | Regular polygon (circumcircle or width across flats) | W | tested | P2 |
| P11 | Call in `execute_batch` | W | tested | P3 |
| P12 | Protection of bound dimensions in `sketch_set_constraint_value` | W | tested | P3 (S6) |
| P13 | Restore bindings after redo of a newly created object | W | tested | with Q1, [BATCH_MODELING.md](BATCH_MODELING.md) |
| P14 | Variable hole count, free contours, text | - | excluded | - |

## Tool contract

```text
sketch_add_profile(doc_name, sketch_name, name, profile, construction=false) -> ContractResponse
```

| Parameter | Meaning |
|---|---|
| `doc_name`, `sketch_name` | internal names, both required (no active document as default) |
| `name` | prefix of the constraint names, `^[A-Za-z][A-Za-z0-9_]*$`, at most 64 characters, unique per sketch (across kinds too) |
| `profile` | object with required field `kind`; each `kind` has its own strict schema, unknown fields are errors |
| `construction` | `true` creates the contour as construction geometry too |

**Dimension** (`Dim`): either a number (mm or degrees) or `{"expression": "Params.PlateWidth / 2"}` with the same rules as
`set_expression` (only arithmetic, units and references in the same document, no function calls).

**Position** (all kinds): `position: [Dim, Dim]`, default `[0, 0]`; the reference point is the centre, for the rectangle optionally the corner.

| `kind` | Fields | Conditions for the start values |
|---|---|---|
| `rectangle` | `width`, `height`, `corner_radius` (optional), `anchor` = `center` (default) or `corner` (bottom left, with a radius the corner of the enclosing rectangle) | width, height > 0; radius > 0 and < half of the smaller side |
| `slot` | `center_distance`, `width`, `angle` (default 0) | both > 0; `center_distance` is the distance of the arc centres, total length = `center_distance + width` |
| `circle` | `diameter` | > 0 |
| `hole_grid` | `count_x`, `count_y`, `pitch_x`, `pitch_y`, `hole_diameter` | count 1..100 each, together 2..100; pitch required if the count is > 1, otherwise forbidden; pitch > diameter |
| `bolt_circle` | `count`, `pitch_diameter`, `hole_diameter`, `start_angle` (default 0) | count 2..100; distance of neighbouring hole centres > diameter |
| `polygon` | `sides`, exactly one of `circumdiameter` / `across_flats`, `angle` (default 0, direction of the first corner) | corners 3..64; dimension > 0 |

A corner radius of exactly half the side is blocked; use `slot` for that (finding B2).

Example:

```json
{"doc_name": "Holder", "sketch_name": "Sketch", "name": "Base",
 "profile": {"kind": "rectangle", "width": {"expression": "Params.PlateWidth"}, "height": 20, "corner_radius": 3}}
```

### Constraint names

`<name>_<dimension>`: `Width`, `Height`, `CornerRadius`, `CenterDistance`, `Diameter`, `HoleDiameter`, `PitchX`, `PitchY`, `PitchDiameter`,
`Circumdiameter`, `AcrossFlats`, `Angle`, `X`, `Y`. In the example `Base_Width`, later reachable as `Constraints.Base_Width` through
`set_expression`. Names are only given to driving dimensions.

### Constraint scheme

| Kind | Construction |
|---|---|
| Rectangle | 4 lines, 4 coincident, 2 horizontal/vertical each, width as DistanceX, height as DistanceY |
| Rectangle with radius | 4 lines and 4 arcs, 8 endpoint tangents, 3 equal, 1 radius, otherwise as above |
| Slot | 2 lines, 2 arcs, 4 endpoint tangents, 1 equal; a construction line between the arc centres carries distance and angle, width as diameter |
| Circle | diameter |
| Hole grid | first row and column through construction lines (first with a dimension, further ones equal), remaining centres through horizontal/vertical, all circles equal |
| Bolt circle | construction circle with diameter, centres on the circle, equal chords as construction lines, a spoke to the first hole carries the start angle; with 2 holes symmetry instead of chords |
| Polygon | corners on a construction circle, sides equal, a spoke carries the angle; width across flats through a construction incircle with tangent |

- **Centre:** symmetric to the origin (rectangle, slot, grid) or coincident (circle, bolt circle, polygon). With an offset,
  X and Y hang as DistanceX/DistanceY on the centre point, on an auxiliary point if necessary.
- **Fixed 0** in one axis: point-on-object on the axis instead of a zero dimension, therefore no name `X`/`Y` either.
- **Expression** as position or angle: always a real dimension, even if the start value is 0, 90 or negative.
- **Fixed angle** 0/180 or 90/270 degrees: horizontal or vertical, otherwise angle.

### Flow

1. Check inputs, names and the previous state. Evaluate expressions: finite, fitting unit (length or angle; unitless counts as
   mm or degrees), then the same conditions as for numbers. No change to the document up to here.
2. Create geometry, add the constraints **collected in one call** (finding B5), set names, bind expressions, recompute.
3. Verify: solver 0, no conflicts or redundancies, degrees of freedom not increased, dimensions = target values, sketch valid.
4. Any deviation rolls back the whole call.

The call runs in the existing transaction frame of the GUI executor: one undo removes the profile including bindings, redo restores it.

### Return (`data`)

`name` (internal name of the sketch, as with the other tools), `profile_name`, `kind`, `geometry_indices` (contour), `construction_indices`, `dimensions` (per dimension: `constraint_name`,
`constraint_index`, `value`, `unit`, `expression` or `null`), plus the known solver fields (`degrees_of_freedom`, `fully_constrained`,
`solver_status`, ...) and `added_degrees_of_freedom` (always 0). `references` names the sketch. If the sketch was under-constrained before,
`fully_constrained` stays false and a warning names the remaining degrees of freedom.

### Errors

| Code | Case |
|---|---|
| `invalid_arguments` | unknown kind/fields, values outside the conditions, invalid name, object is not a sketch |
| `document_not_found`, `object_not_found` | document or sketch missing |
| `invalid_expression` | syntax, unknown reference, cycle, wrong unit, not finite |
| `limit_exceeded` | more than 100 holes |
| `precondition_failed` | profile name already used in the sketch; the sketch already has conflicts, redundancies or solver errors |
| `transaction_conflict` | foreign open transaction |
| `operation_failed` | solver or verification failed (`rolled_back`) |
| `recompute_failed` | the profile makes a dependent object invalid, for example a circle across the axis of a revolution (`rolled_back`) |

Violations of the schema itself (unknown kind, missing field, number <= 0) are already rejected by the MCP server without calling FreeCAD.

### Batch call (P11)

`execute_batch` and `start_batch_job` take `sketch_add_profile` as the twelfth operation; `arguments` as above without `doc_name`. All profiles
are checked before the first change (`invalid_batch` with the step ID), expressions only at execution. The sketch exists
or is created in an earlier step (`sketch_name: {"$ref": id}`). An atomic batch is one undo step.

### Bound dimensions (P12, migration)

`sketch_set_constraint_value` now rejects a dimension with an expression with `expression_driven` instead of accepting a value that the next
recompute replaces again. Remedy: change the variable or remove the binding with `set_expression(..., expression=null)`. This applies to all
sketches, also for bindings by index (`Constraints[3]`).

With `invalid_expression` the message names the frequent cause: the VarSet or variable name is at the same time a unit (finding B1).

## Classification

- Toolset `sketch`, default. Tool count 218 -> 219; Bridge API unchanged 0.12.0 (at that time).
- `lint_document` already reports under-constrained sketches; no change needed.
- The guide `freecad_workflow` (modeling) names the tool at step 2 as the first way.
- Annotations: not read-only, not destructive, not idempotent.

## Runtime probe (2026-12-24)

Own `freecadcmd` processes with temporary documents, Windows, FreeCAD 1.1.4 and 26.3.0. **No** run in the GUI, through MCP or under Linux.

**Schemes:** per version 93 of 93 cases without finding: all kinds at the origin, offset and on an axis; slot at 0/90/30/-135 degrees,
bolt circle with 2/3/4/6/12 holes and 0/15 degrees, polygon with 3/5/6/8 corners. Checked: 0 degrees of freedom, no conflicts or redundancies,
area as calculated, also after a strong change of single dimensions (mostly factor 10); for the bolt circle the hole positions too.

**Findings:**

- **B1 names that are units or constants:** `Short.W` cannot be parsed. Of the single-letter names
  A C F G H J K M N S T V W e g h l m s t fail, as do Pa, mm, in, deg, pi. It also hits the **VarSet name** (`Pa.Width`).
  `create_varset`/`edit_varset` accept such names today (code finding: pattern check only).
- **B2 limit values damage the sketch:** if a bound dimension later becomes exactly the limit case (radius 0, radius = half height,
  width = 2 x radius), the solver reports redundancy, and **resetting the value does not heal the sketch**; undo does. Clearly
  invalid values (radius 40, width 0 or 5) make the sketch invalid only until reset. The tool can only protect the start values.
- **B3 redo loses bindings:** if the sketch is created **in the same** transaction as the expression, it no longer follows the
  variable after undo+redo. Setting the expression again or save and open helps, touch does not. This does not occur in an already existing
  sketch. Therefore the tool creates no sketch.
- **B4 units:** FreeCAD accepts an angle or mm^2 as a length (50 deg -> 50 mm). `set_expression` does not check the unit for `Constraints.*`,
  because `_target_unit` returns `None` there. The new tool checks itself.
- **B5 run time:** grid 8x8 with single constraint calls 1.8 s, collected 0.1 s; 10x10 collected 0.2 s; 16x16 2.2-2.5 s. Hence the limit 100.
- **B6 overwritten dimensions:** a value set directly on a bound dimension is accepted and replaced by the expression at the next recompute
  of the sketch.
- **B7 names:** `renameConstraint` rejects duplicates but accepts `1abc` or `a b`, which cannot be bound afterwards. Hence the strict pattern.
- Bound X position 10 -> 0 -> -10 -> 10 follows correctly. Bound width and rotation angle follow the variables.

This probe covered neither GUI nor MCP; the following evidence covers both.

## Evidence (2026-12-24, Windows, FreeCAD 1.1.4 and 26.3.0)

- **Native in an own GUI:** six tests `test_sketch_profiles_*`: all kinds at four positions with changed dimensions, angles -45..359 degrees as number
  and as variable, position through 0, 100 holes, 64 corners, XY/XZ/YZ and a solid face, Pad and Revolution with nominal volume, undo/redo with binding,
  file round trip, negative cases without leftovers, batch, bound dimensions.
- **MCP transport:** gate `sketch_profiles` (`mcp_smoke.py --sketch-profiles-only`, 31st stage-12 gate) without `execute_python`.
- **Full runs:** see [memory.md](../memory.md), section "Skizzenprofile P1-P3".
- **Limits:** Linux not run. If a bound dimension later becomes the limit case, finding B2 still applies. After a rejected call the
  model is the same; coordinates may differ by about 1e-14 because of solving again.

## Sub-stages

- **P1:** `sketch_add_profile` with `rectangle`, `slot`, `circle`; names, expressions, `sketch_info.name` (P01-P07).
- **P2:** `hole_grid`, `bolt_circle`, `polygon` (P08-P10).
- **P3:** batch and protection of bound dimensions (P11, P12), only after a decision.

## Acceptance criteria

Per sub-stage host tests (schema, forwarding, tool count), native tests in an own GUI and an MCP gate over the real transport without
`execute_python`, on 1.1.4 and 26.3.0, then stage 12 without regression and docs (COVERAGE, CONTRACTS, README, CHANGELOG, memory).

1. Every kind at the origin, offset, on an axis and rotated: `added_degrees_of_freedom` 0, no conflicts, area and position analytically right.
2. Change every dimension later, as a number and through a variable; the geometry follows, 0 degrees of freedom remain. Angles also across 0/90/180 degrees.
3. Two profiles in one sketch (plate with hole pattern), then a Pad with the expected volume; the volume follows a variable change.
4. Sketches on XY, XZ, YZ and on a face; a sketch with already free geometry returns the warning.
5. Negative cases for every row of the error table and every condition; document unchanged afterwards.
6. One undo removes everything, redo restores everything, and the binding **still follows the variable** (B3), also when `create_sketch` was
   undone and restored before.
7. Save, close, open: names, expressions and a later change are kept.
8. Existing sketcher gates unchanged green; `sketch_info` only extended by `name`.

## Decisions (confirmed by the user as recommended on 2026-12-24)

| No. | Question | Recommendation |
|---|---|---|
| S1 | One tool with `kind` or six single tools? | **One tool** `sketch_add_profile`; the tool list is already large |
| S2 | Scope first? | **P1**, then P2 |
| S3 | Shall the tool create missing variables itself? | **No**, only reference existing ones; `create_varset` stays responsible |
| S4 | Slot by centre distance or total length? | **Centre distance**; total length possible as an expression |
| S5 | At most 100 holes per profile? | **Yes** |
| S6 | Reject `sketch_set_constraint_value` on bound dimensions with `expression_driven` (migration, B6)? | **Yes, in P3**, marked as a migration |
| S7 | Fix the existing gaps B1 (variable names), B3 (redo) and B4 (`set_expression`)? | **Yes, as an own order** before or after P1, not hidden inside it |

Code: `freecad_addon/freecad_ai_bridge/sketch_profiles.py`, schema in `src/freecad_mcp/server.py`. Open, only on order: S7 (B1, B4).
