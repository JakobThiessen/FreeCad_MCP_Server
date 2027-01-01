# Task collection: can an AI reach the goal with the tools?

**English** | [Deutsch](TASKS.de.md)


`scripts/task_eval.py` lets an AI carry out typical orders and checks the models. Each task gets its own invisible
FreeCAD instance and its own `claude -p` session that has **only** this server's tools. **Every run consumes model usage.**

```powershell
python scripts/task_eval.py --freecad "C:\Program Files\FreeCAD 1.1\bin\freecad.exe" --tasks plate,flange
```

Requirement: an installed and signed-in Claude Code command line (`claude`, then `/login`). The desktop app's sign-in does not apply to
programs it starts: run this in a normal terminal, not from within the app. Result: `report.md`/`report.json` in the output folder, per task the model, transcript and checks.

The 17 tasks with their order text, reference solution and checks are in `scripts/task_defs.py`: plate with holes, flange, stepped shaft, open
enclosure, parametric box, bracket with fillet, changing a model, hole grid, hinge assembly, drawing with PDF, STEP/STL export,
determining dimensions, compression spring, cap screw, distance and angle (joints), enclosure with lid, bolting two plates together.

The task `joints` (2026-12-27, Sonnet 5.6, FreeCAD 1.1.4) passed with the new joints in 21 calls without errors (0.20 USD). Without the
explicit instruction "distance joint and angle joint" the AI had earlier used fixed joints with an offset (geometry correct). In `hinge` it tried
`set_color` on an `App::Link`, which was rejected then (possible since 3212fb1).

Limits of the check: geometry (volume, dimensions, holes), object types and files. Not checked: readability of the drawing, whether the joint
really sits on the holes, and how clean the model tree is. Check the reference solutions themselves (without AI, at no cost):

```powershell
$env:TASK_SCRIPTS="$PWD\scripts"; $env:TASK_MODE="selftest"; $env:TASK_DIR="$env:TEMP\task-selftest"; $env:TASK_OUT="$env:TEMP\task-selftest.json"; & "C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe" scripts\task_check.py
```

## Results

### 2026-12-27, FreeCAD 1.1.4, model `claude-sonnet-5-6`, all tools, tool search on

**14/14 passed**, one run per task (no rate over repetitions): 232 tool calls, about 10 minutes, 2.70 USD API equivalent.

Observations:
1. `execute_python` was tried in 12 tasks and rejected (disabled in normal operation, but present in the tool list).
2. In `execute_batch`, `partdesign_pocket` requires `length` even with `through_all`; the single tool has a default. Three tasks ran into this.
3. Drawing: cleanly dimensioned, but without centre lines and hidden edges (the tools offer no option for them).
4. The spring is not parametric (Part sweep; PartDesign helix is missing).
5. `capture_view` was used for self-checking in 10 tasks.

**Cross-check after fixing 1 and 2** (short note to the AI in the MCP instructions, new description of `execute_python`,
`length` for `partdesign_pocket` only when needed):

| Task | Calls before / after | Errors after | USD before / after |
|---|---|---|---|
| Plate with holes | 9 / 5 | 0 | 0.20 / 0.12 |
| Flange | 23 / 5 | 0 | 0.20 / 0.13 |
| Hole grid | 25 / 5 | 0 | 0.24 / 0.14 |

The tasks are rather easy. A meaningful rate needs harder orders and repetitions.
