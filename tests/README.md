# Tests

| Pattern | Needs FreeCAD | What |
|---|---|---|
| `test_*.py` | no | host tests: `python -m unittest discover -s tests -p "test_*.py"` |
| `live_<area>_<topic>.py` | yes | end-to-end checks over MCP against own FreeCAD instances |
| `mcp_smoke.py`, `run_stage12_parallel.py` | yes | full acceptance run of the core tools |
| `freecad_integration.py` | yes | native suite inside FreeCAD |

Shared helpers: `freecad_instance.py` (start an instance and wait until it answers), `freecad_process.py` (start and stop,
never visible), `gate_client.py` (reading tool results). `scripts/release_check.py` runs everything.

A live check runs with `FREECAD_TEST_EXE=<freecad> python -B tests/live_<name>.py --port N`; the agent checks take
`--freecad <exe> --ports a,b` instead.

## Running by hand

Verified with FreeCAD 1.1 on Windows. Findings, changes and limits are in the [audit report](../docs/archive/AUDIT.md).

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

For isolated live tests, open an additional FreeCAD instance with [tests/start_bridge.FCMacro](start_bridge.FCMacro). It loads the addon directly from the workspace and listens on port **9876**. Then:

```powershell
python tests/mcp_smoke.py
```

The CAD tests run internally in the isolated test instance, without the blocked
public Python path. Before starting the test instance, set:

```powershell
$env:FREECAD_TEST_PORT = "9876"
$env:FREECAD_INTEGRATION_REPORT = "$env:TEMP\freecad-native-tests.json"
$env:FREECAD_INTEGRATION_PATTERN = "test_*"
```

Then start FreeCAD with the test macro. `FREECAD_INTEGRATION_PATTERN="test_export*"`
limits the run. The tests create their own documents and close them again.
`python tests/mcp_smoke.py --audit-only` checks normal mode and API limits
over the real MCP stdio transport against an empty isolated workspace bridge.

After addon updates restart FreeCAD; after changes to the MCP tool offering also restart the MCP server in the client.

## Former names (history in CHANGELOG.md and memory.md uses them)

| Now | Before |
|---|---|
| `live_addon_operations.py` | `stage12c_operations.py` |
| `live_agents_approval.py` | `stagec7d_approval.py` |
| `live_agents_instances.py` | `stagea1_multi_instance.py` |
| `live_agents_locks.py` | `stagea2_locks.py` |
| `live_agents_mouse.py` | `stagec7d_mouse.py` |
| `live_agents_token.py` | `stagea3_token.py` |
| `live_assembly_linkage.py` | `stagef_linkage.py` |
| `live_assembly_motion.py` | `stagef_assembly_motion.py` |
| `live_batch_check.py` | `stagef_batch_check.py` |
| `live_bim.py` | `stage14a_bim.py` |
| `live_bom.py` | `bom_m1_m2_gate.py` |
| `live_bom_drawing.py` | `bom_m4_techdraw_gate.py` |
| `live_bugfixes.py` | `stagef_bugfixes.py` |
| `live_cam_job.py` | `stage13b_cam_job.py` |
| `live_cam_posts.py` | `stage13f_cam_posts.py` |
| `live_cam_reference.py` | `stage13e_cam_reference.py` |
| `live_cam_runtime.py` | `stage13a_cam_runtime.py` |
| `live_cam_simulation.py` | `stagef_cam_sim.py` |
| `live_colour_cancel.py` | `stagef_colour_cancel.py` |
| `live_drawing_check.py` | `stagef_drawing_check.py` |
| `live_drawing_exchange.py` | `stagef_drawing_exchange.py` |
| `live_drawing_review.py` | `stagef_drawing_review.py` |
| `live_fem_advanced.py` | `stagef_fem_advanced.py` |
| `live_fem_contact.py` | `stagef_fem_contact.py` |
| `live_fem_mesh.py` | `stage15c_fem_mesh.py` |
| `live_fem_runtime.py` | `stage15a_fem_runtime.py` |
| `live_fem_setup.py` | `stage15b_fem_setup.py` |
| `live_fem_solve.py` | `stage15d_fem_solve.py` |
| `live_fem_thermal.py` | `stagef_fem_thermal.py` |
| `live_headless.py` | `headless_gate.py` |
| `live_modeling_gaps.py` | `stagef_gaps.py` |
| `live_modeling_options.py` | `stagef_options.py` |
| `live_parameters_configurations.py` | `stagef_parameters.py` |
| `live_parameters_expressions.py` | `stagef_expressions.py` |
| `live_sheetmetal.py` | `stagef_sheetmetal.py` |
| `live_sheetmetal_press.py` | `stagef_press.py` |
| `live_surface_freeform.py` | `stagef_freeform.py` |
| `live_surface_shaping.py` | `stagef_shaping.py` |
| `live_surface_tools.py` | `stagef_surfaces.py` |
| `live_text.py` | `stagef_text.py` |
| `live_text_freeform.py` | `stagef_freeform_text.py` |
