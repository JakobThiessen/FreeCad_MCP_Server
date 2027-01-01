# Sketch and PartDesign in a batch call: contract and acceptance

**English** | [Deutsch](BATCH_MODELING.de.md)


As of 2026-12-24. **Status: Q1 and Q2 implemented and tested under Windows on FreeCAD 1.1.4 and 26.3.0.** D1-D5 confirmed as recommended on 2026-12-24.
Basis: [CONTRACTS.md](CONTRACTS.md) (transactions and batch), [SKETCH_PROFILES.md](SKETCH_PROFILES.md), [memory.md](../memory.md).

## Reason and goal

A plate with a hole and a row of holes used to take eight calls. `execute_batch` knew no Body, sketch or PartDesign steps, and
`sketch_add_profile` could only name an existing sketch there. Goal: **one call = one finished parametric part, one undo step,
nothing left in the document on an error.** Purely additive, the default tool count stays 219 (at that state).

## Scope

| ID | Function | Status | Sub-stage |
|---|---|---|---|
| Q01 | Steps `partdesign_body`, `create_sketch` | tested | Q1 |
| Q02 | Result reference `{"$ref": id}` for `body_name` and `sketch_name` | tested | Q1 |
| Q03 | Steps `partdesign_pad`, `_pocket`, `_revolution`, `_groove`, `_hole` | tested | Q1 |
| Q04 | Bindings survive undo and redo of a batch | tested | Q1 (D1) |
| Q05 | Step `create_varset` | tested | Q2 |
| Q06 | Steps `partdesign_linear_pattern`, `_polar_pattern`, `_mirrored`, `partdesign_datum` | tested | Q2 |
| Q07 | References in lists (`feature_names`, `sketch_names`), plus `partdesign_loft`, `_subtractive_loft`, `_multi_transform` | tested | Q2 |
| Q08a | Fillet and chamfer with `edge_filter` ([EDGE_FILTER.md](EDGE_FILTER.md), K05) | tested | K2 |
| Q08b | Face selection (thickness, draft, sketch on face, "up to face") | excluded | later, needs a face filter (K06) |
| Q09 | Single `sketch_add_*`/`sketch_constrain_*` steps with geometry indices | excluded | - |

Q08b is excluded because selections are bound to the document state: the first step of the batch invalidates them (`stale_selection`).

## Contract

- Arguments, limits and results per step as for the tool of the same name, without `doc_name`. 1..100 steps, 64 KiB, `atomic` and `preview` as before.
- `$ref` refers backwards, within the same document, to a step that yields the matching object. The type is checked **beforehand**: `sketch_name` only to
  `create_sketch` or `sketch_add_profile`, `body_name` only to `partdesign_body`, `feature_name` only to Pad, Pocket, Revolution, Groove, Hole or Loft (not to a
  pattern), `axis_name`/`direction_name` only to a `partdesign_datum` with `kind="axis"`, `plane_name` only to one with `kind="plane"`. Otherwise `invalid_batch`.
- In lists `$ref` is given per entry: `feature_names`, `sketch_names` and the `*_name` fields in `transformations`. Names and references may be mixed.
- `create_varset` creates exactly the requested name (otherwise an error), so later steps bind with `{"expression": "Params.PlateWidth"}`.
- Selection parameters (`*_selection`, `edges`, `faces`) are not allowed in the new steps: `invalid_batch` pointing to the single call.
- Runtime errors (kernel, profile outside the solid) roll everything back with `atomic=true`; the error names the step.

Example (shortened):

```json
{"steps": [
  {"id": "body", "operation": "partdesign_body", "doc_name": "Holder", "arguments": {"name": "Body"}},
  {"id": "plate", "operation": "create_sketch", "doc_name": "Holder", "arguments": {"name": "Plate", "body_name": {"$ref": "body"}}},
  {"id": "base", "operation": "sketch_add_profile", "doc_name": "Holder", "arguments": {"sketch_name": {"$ref": "plate"}, "name": "Base",
    "profile": {"kind": "rectangle", "width": {"expression": "Params.PlateWidth"}, "height": 20}}},
  {"id": "pad", "operation": "partdesign_pad", "doc_name": "Holder", "arguments": {"sketch_name": {"$ref": "plate"}, "length": 5}}
]}
```

### Bindings after undo, redo and rollback

FreeCAD restores an object including its expression but no longer tells it about changes of the variables. Measured on both versions, for sketches
as well as for a Part box: after redoing a creation, after undoing a deletion and after rolling back a deletion.
The tools `undo` and `redo` and the rollback of every bridge transaction therefore set the expressions of restored objects (and of objects referring to
them) again. `undo`/`redo` name them in `rebound_expressions`. Undo and redo lists are kept. This also settles P13 from
[SKETCH_PROFILES.md](SKETCH_PROFILES.md).

**Limit:** undo and redo with the buttons in FreeCAD do not go through the server and still lose the binding until the expression is set again
or the file is reopened. Cell formulas in spreadsheets were not examined.

## Runtime probe (2026-12-24, own GUI instances, Windows, FreeCAD 1.1.4 and 26.3.0)

Eight steps (Body, two sketches, two profiles, Pad, Pocket, linear pattern) through `run_batch` with an allow list extended only at run time.
Not through MCP and not under Linux. Both versions alike:

- Volume 3811.5044 mm3 as calculated, **one** undo entry, afterwards 0 new objects, redo restores the volume; 0.3 to 1.4 s.
- Error in the ninth step: everything rolled back, 0 objects.
- **Finding B3 confirmed:** if sketch and binding are created in the same batch, the expression is still there after undo+redo but has no effect: variable 40 -> 60,
  volume unchanged. Removing and setting the expression again heals it (volume as calculated). Without undo/redo this does not occur.

## Decisions

| No. | Question | Recommendation |
|---|---|---|
| D1 | What to do about the lost binding after redo (B3, P13)? | **The `redo` tool sets expressions on `Constraints.*` again.** FreeCAD's redo button stays affected; this is documented. First check whether further redo steps are kept |
| D2 | Scope first? | **Q1**, then Q2 |
| D3 | Allow selections in a batch? | **No**, only with the edge filter |
| D4 | Check the reference type beforehand? | **Yes**, otherwise the batch fails only while computing |
| D5 | Own tool instead of `execute_batch`? | **No**, extend the existing tool |

## Evidence (2026-12-24, Windows, FreeCAD 1.1.4 and 26.3.0)

Native `test_batch_builds_part_and_keeps_bindings` and `test_batch_part_failures_leave_nothing` (plate and flange with revolution, groove and hole, analytic
volumes, undo and redo twice, rollback at three places, `atomic=false`), host test of the pre-check, MCP gate `batch_modeling`
(`--batch-modeling-only`, 32nd stage-12 gate). Q2: `test_batch_variables_patterns_and_lofts` (27 steps with variables, two datum axes, datum plane, four pattern types and 15
holes; loft and subtractive loft as a truncated pyramid), host test of the list references, second part in the same gate. Full runs in [memory.md](../memory.md).

## Acceptance criteria

1. Plate with hole and flange each in one batch, volume analytic; change a variable, the volume follows.
2. One undo removes everything; after redo through the tool the part still follows the variable, also with two undo and two redo steps.
3. Error in the first, middle and last step: no objects, no open transaction. `atomic=false` reports partial status.
4. Wrong reference type, forward reference, selection parameter and foreign document: `invalid_batch` before any change.
5. The previous twelve operations unchanged; save and open keeps bindings. Host, native and MCP tests on 1.1.4 and 26.3.0, then stage 12.
