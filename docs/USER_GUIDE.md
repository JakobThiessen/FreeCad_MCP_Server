# User guide: setup, client configurations, example workflows (plan B, 2026-12-20)

**English** | [Deutsch](USER_GUIDE.de.md)


The short installation is in the [README](../README.md); here are ready configurations per client, the
environment variables in one place and five workflows to follow. All JSON blocks are checked by
`tests/test_user_guide.py` for valid JSON and known environment variables; the workflows are
**templates for conversations with the assistant**, not automatically executed tests (the tested acceptance flows are in
`tests/mcp_smoke.py`, matrix in [COVERAGE.md](archive/COVERAGE.md)).

## 1. Requirements and installation in three steps

1. Install **FreeCAD 1.1.4** (or 26.3.0); copy the addon into FreeCAD's module folder:
   ```
   freecad-mcp install-addon --dry-run     # shows target and changes
   freecad-mcp install-addon               # copies the addon, makes a backup
   ```
2. Install the **MCP server**: `pip install freecad-mcp-server` (or from the source tree `pip install -e . --no-deps` after
   `pip install --require-hashes -r requirements.lock`). Without installing: `uvx --from freecad-mcp-server freecad-mcp`.
3. **Start FreeCAD**, then start the client and call the `connect` tool. `freecad-mcp doctor` checks port, addon and
   version beforehand (`--json` for scripts).

`freecad-mcp print-config` (`--uvx`, `--exe <path>`) prints the matching `mcpServers` entry.

## 2. Client configurations

The server speaks MCP over **stdio**; any client that can start a local stdio server works. The examples
use the installed command `freecad-mcp`. With a virtual environment enter the full path
(Windows `C:\\...\\.venv\\Scripts\\freecad-mcp.exe`, otherwise `.../.venv/bin/freecad-mcp`).

### Claude Desktop (`claude_desktop_config.json`)
Windows `%APPDATA%\Claude\`, macOS `~/Library/Application Support/Claude/`, Linux `~/.config/Claude/`. Restart Claude Desktop afterwards.

```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "args": []
    }
  }
}
```

### Claude Code (CLI)
```
claude mcp add freecad -- freecad-mcp
claude mcp add freecad --env FREECAD_MCP_TOOLSETS=all,cam -- freecad-mcp
```

### VS Code (`.vscode/mcp.json`, already in the repository)
```json
{
  "servers": {
    "freecad": {
      "type": "stdio",
      "command": "freecad-mcp",
      "args": []
    }
  }
}
```

### Cursor, Windsurf, Cline and other clients with `mcpServers`
Same block as for Claude Desktop; location per client (for example Cursor `~/.cursor/mcp.json`). Clients without an environment block
can set the variables from section 3 in the operating system.

### Without installation (uvx)
```json
{
  "mcpServers": {
    "freecad": {
      "command": "uvx",
      "args": ["--from", "freecad-mcp-server", "freecad-mcp"]
    }
  }
}
```

### From the source tree (development)
```json
{
  "mcpServers": {
    "freecad": {
      "command": "C:\\path\\to\\FreeCad_MCP_Server\\.venv\\Scripts\\python.exe",
      "args": ["-m", "freecad_mcp.server"],
      "env": { "PYTHONPATH": "C:\\path\\to\\FreeCad_MCP_Server\\src" }
    }
  }
}
```

### Several agents, secured bridge, more tools (example with all options)
```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "args": [],
      "env": {
        "FREECAD_MCP_PORT": "9876",
        "FREECAD_MCP_AGENT_ID": "agent-a",
        "FREECAD_MCP_TOKEN": "<at least 16 characters, same value as in FreeCAD>",
        "FREECAD_MCP_TOOLSETS": "all,coordination,cam"
      }
    }
  }
}
```
The token is stored in plain text in the configuration file: keep the file readable for your own user only and do not commit it.

## 3. Environment variables

| Variable | Where | Effect | Default |
|---|---|---|---|
| `FREECAD_MCP_PORT`, `FREECAD_MCP_HOST` | FreeCAD **and** MCP server | Port/address of the bridge (loopback only). One instance with its own port per agent. | 9875, 127.0.0.1 |
| `FREECAD_MCP_TOKEN` | FreeCAD **and** MCP server (same value) | Shared secret (16..512 characters); without the matching token the bridge answers 401. | off |
| `FREECAD_MCP_TOOLSETS` | MCP server | Reduced or extended tool list, for example `core,sketch,partdesign` or `all,bim,fem,cam,procurement,coordination`. | `all` (233 tools) |
| `FREECAD_MCP_LOCKS` | FreeCAD | `1` enables document locks (tools in the toolset `coordination`). | off |
| `FREECAD_MCP_AGENT_ID` | MCP server | Identifier of the agent for locks and `get_activity_log`. | random per process |
| `FREECAD_MCP_CONFIRM` | FreeCAD | Approval dialog before changing/destructive calls (`destructive`, `all`). | off |
| `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` | FreeCAD | Waiting time of the dialog, then rejection. | see README |
| `FREECAD_MCP_TIMEOUT_SECONDS`, `FREECAD_MCP_GUI_TIMEOUT_SECONDS` | MCP server / FreeCAD | Time limits for calls and for GUI execution (start long computations as a job). | see README |
| `FREECAD_MCP_ALLOW_RAW_PYTHON` | FreeCAD | Developer mode for `execute_python`; leave it **off** in normal operation. For the tool to appear in the list, set the same variable for the MCP server. | off |

**Recommendation:** for ordinary parts set `FREECAD_MCP_TOOLSETS=basic` (45 instead of 233 tools). This saves context with clients that load all
tools up front. Missing then are among others Part, assemblies, drawings, variables and measuring; add sets when needed (`basic,assembly`) or leave
the variable out. The default remains "all tools".

Exact rules and limits: [CONTRACTS.md](CONTRACTS.md) and the "Security" section of the README.

## 4. Example workflows

Every flow begins with `connect`. Every further call names its document with `doc_name` (the name from the answer of `create_document` or
`open_document`); the payload is in `structuredContent.data`, errors show as `isError` and `error.code`. Values are examples; units are mm and degrees. For checking use `get_mass_properties`,
`measure` or `screenshot` and compare the result with your own expectation (volume, bounding box).

Variants of a part: `manage_configurations` (save, apply, export per variant). Existing fixed dimensions
become variables with `manage_parameters(action="promote")`. `get_skill` returns instructions for the AI.

### 4.1 Parametric enclosure with a spreadsheet
1. "Create a document 'Enclosure' and a spreadsheet with the aliases `length=80`, `width=50`, `height=30`, `wall=2`."
   (`create_document`, `create_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias`)
2. "Sketch a rectangle on XY and dimension it from the spreadsheet values" (`partdesign_body`, `create_sketch`, `sketch_add_profile`
   with dimensions bound to the spreadsheet; for other shapes `sketch_add_*`, `sketch_constrain_*`, `set_expression`), then `partdesign_pad` and `partdesign_thickness` for the wall.
3. "Change `height` to 40 and check the volume." (`set_spreadsheet_cells`, `recompute_document`, `get_mass_properties`)
4. `save_document_safe`, then `lint_document` for hints on under-constrained sketches or loose objects.
5. Instead of a spreadsheet a VarSet with units works too: `create_varset` (variables `Length` as length, `Angle` as angle), bind objects with `set_expression`
   (`Variables.Length * 2`), change values later with `edit_varset`, check the use with `inspect_varset`.
6. Regression check: after `save_document_safe` and further changes, `compare_document_state` (path of the saved `.FCStd`)
   compares volume, area, bounding box, centre of mass and object list per object with the open document and names deviations including tolerance;
   the file is only read, the document is not changed or recomputed.

### 4.2 Shaft with flange and hole pattern
`create_sketch` (profile), `partdesign_revolution`, second sketch on the flange face, `partdesign_pad`, `partdesign_hole` with
`partdesign_polar_pattern` (for example 6 holes), `partdesign_fillet` on edges found with `list_subelements`/`resolve_subelement`
(do not assume fixed edge numbers). Check: `get_mass_properties`, `screenshot`.

Further Part primitives: `part_wedge` (wedge/truncated pyramid from base and top rectangle), `part_helix` (helix as a wire, for example as a path
for `part_sweep`) and `part_shapestring` (text as planar faces; without `font_file` the font shipped with FreeCAD is used, otherwise only
the absolute path of a `.ttf`/`.otf`/`.ttc` file you name; `part_extrude` turns it into solid letters).

Text on parts (engraved or raised, multi-line, editable on planes and outer cylinders): `part_shapestring` with `face_selection`,
see the skill `lettering`. Freeform shapes from points, with guide curves or as a curve network (`part_spline`, `part_loft`, `part_sweep`,
`part_surface`): skill `freeform`.

### 4.3 Assembly with a joint and bill of materials
Save two part documents, in the assembly `assembly_create`, `assembly_add_component`, `assembly_set_grounded`,
`assembly_create_joint` (for example a revolute joint), motion through `assembly_set_joint`, `assembly_check_collisions`. Set properties per component with
`add_properties` (drawing number, material), `assembly_get_bom` / `assembly_export_bom`, optionally `assembly_create_exploded_view`.
Details and limits: [BOM.md](BOM.md).

### 4.4 Technical drawing with section and dimensions
`techdraw_list_templates`, `techdraw_create_page`, `techdraw_create_projection_group` (front, side, top view), `techdraw_create_section`,
`techdraw_create_dimension`, for assemblies `techdraw_create_bom_table` and `techdraw_create_balloons`, then `techdraw_export_page` (PDF/SVG).
Fits and tolerances: `techdraw_create_dimension` with `tolerance={"fit":"H7"}` or `upper`/`lower`, `count=6` for `6x`.
After model changes `techdraw_update_page`.

### 4.5 Exchange and meshes
`exchange_export` (STEP, IGES, STL, OBJ, 3MF, DXF, SVG, ASCII USD, Rhino `.3dm` as mesh only and with the optional `rhino3dm`, point clouds XYZ/PLY/PCD, Gerber board outline, MJCF of an assembly; `mesh_inspect` with `compare_to` measures the deviation of a scan from the model) and `exchange_import` (not USD; details in [CONTRACTS.md](CONTRACTS.md)); meshes with `mesh_inspect`, `mesh_repair`, `mesh_to_shape`.
Losses in conversion (units, colours, structure) are reported by the server in the result warnings; do not silently assume
that everything is kept.

### Further toolsets (opt-in, `FREECAD_MCP_TOOLSETS=all,<name>`)
`bim` (building elements, IFC), `fem` (linear static, natural frequencies, buckling; CalculiX/Gmsh; results are solver observations, no strength approval), `cam`
(milling, GRBL target; G-code is not machine-checked), `procurement` (procurement data), `coordination` (locks, activity log).

Your own parts and standard parts as a library: [PART_LIBRARY.md](PART_LIBRARY.md).

## Skills: ready work instructions

The server ships 29 instructions that the AI loads when needed (`get_skill`). You do not need to know them; it helps
to name the task, for example "check the drawing" or "make a motion study".

| Task | Skill |
|---|---|
| Design, change, check | `design`, `modeling`, `changing`, `checking`, `parametric` |
| Special shapes | `freeform`, `lettering`, `gears`, `enclosure`, `sheetmetal` |
| Assembly and motion | `mechanisms`, `motion-study`, `screw-joints`, `standard-parts`, `assembly-instructions` |
| Drawing | `drawing`, `drawing-review`, `tolerancing` |
| Manufacturing | `printing`, `milling-design`, `laser-cutting`, `weldment`, `cam`, `manufacturing-handover` |
| Other | `bim`, `fem`, `import-repair`, `scan-rebuild`, `reporting` |

## New since 2.10.0

- **Motion with the solver:** "Move the crank drive and show the path of the pin" (joint chains; stops at the first step that cannot be
  solved).
- **Drawing check:** "Check what is missing on the drawing." The check is a help and does not replace looking at the sheet.
- **Cancel:** long runs (batch, collision sweep, studies, export) stop between two steps; a single
  FreeCAD computation runs to its end.
- **Connection errors** name the reason: nothing listens on the port, or FreeCAD does not answer in time.

## 5. Frequent problems

| Message / symptom | Cause and remedy |
|---|---|
| `Failed to connect ... Is FreeCAD running` | FreeCAD not started, addon not installed or another port; `freecad-mcp doctor`. |
| `the bridge requires a token` | FreeCAD has `FREECAD_MCP_TOKEN` set, the MCP server does not (or another value). Set both the same and restart. |
| `document_locked` | Another agent has claimed the document (`get_document_locks`); have it released or wait. |
| Unclear error missing from the answer text | `get_console_log` (read only) shows the last lines of the report view, with `level="error"` only errors and tracebacks. |
| `document_required` | The call names no document. Since 2.0 `doc_name` is required; the active document is never used as a fallback. |
| Timeout on a long operation | Work with `start_batch_job` or jobs, query `get_job`; do not blindly repeat the call. |
| A tool is missing from the list | Toolset not active: check `FREECAD_MCP_TOOLSETS` (opt-in sets are not part of `all`). |
| Several agents disturb each other | One FreeCAD instance per agent with its own `FREECAD_MCP_PORT` (see [MULTI_AGENT.md](MULTI_AGENT.md)). |
