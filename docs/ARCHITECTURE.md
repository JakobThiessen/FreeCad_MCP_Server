# Architecture

**English** | [Deutsch](ARCHITECTURE.de.md)


Two parts in two processes:

```
MCP client  <-- stdio or HTTP -->  Server (src/freecad_mcp)  <-- XML-RPC, 127.0.0.1:9875 -->  Addon inside FreeCAD
                                                                                               (freecad_addon/freecad_ai_bridge)
```

The server does not know FreeCAD and holds no geometry: it checks parameters, calls a named function in the addon and
always wraps the result the same way. Everything that touches FreeCAD lives in the addon.

## The path of a call

1. A tool in `tools/*.py` or `server.py` takes the parameters.
2. `connection.py` calls `execute_function(module, function, arguments)` in the addon.
3. `rpc_server.py` checks the token, document locks and the list of allowed modules and queues the call.
4. `gui_executor.py` runs it in FreeCAD's GUI thread, changes inside a transaction (`transactions.py`, one undo step).
5. The answer returns in a uniform envelope (`contracts.py`): status, data, references, warnings, error code.

FreeCAD work always runs one after the other in the GUI thread. The RPC server itself accepts requests in threads, so that
`cancel_job` arrives even during a long run. Cancelling only takes effect between two steps of work (`cancel.py`).

## Server (`src/freecad_mcp`)

| File | Job |
|---|---|
| `app.py`, `server.py` | shared server object, core tools, toolsets, skills |
| `tools/` | tools per area |
| `connection.py` | connection, time limits, long calls |
| `contracts.py`, `schema.py` | result format, parameter descriptions |
| `annotations.py`, `vocabulary.py` | tool hints, search words |
| `cli.py`, `http_transport.py` | command line (install, diagnosis), HTTP access |
| `skills/<name>/SKILL.md` | work instructions loaded on demand (`get_skill`) |

## Addon (`freecad_addon/freecad_ai_bridge`)

| Group | Modules |
|---|---|
| Bridge | `rpc_server`, `gui_executor`, `transactions`, `batch`, `contracts`, `endpoint`, `headless`, `headless_start` |
| Protection | `security`, `auth`, `locks`, `approval`, `activity`, `cancel` |
| Modelling | `sketcher_ops`, `sketch_profiles`, `partdesign_ops`, `part_ops`, `assist_ops`, `face_forms`, `frame_ops`, `weld_ops`, `standard_ops`, `surface_tools`, `freeform_forms`, `freeform_text`, `network_surface`, `lettering_guard`, `recipes` |
| Document | `operations`, `document_ops`, `parameter_ops`, `geometry_ops`, `lint_ops`, `view_ops`, `render`, `face_colors` |
| Assembly, drawing | `assembly_ops`, `motion_study`, `urdf_export`, `techdraw_ops`, `gdt_symbols`, `drawing_check`, `iso_fits` |
| Manufacturing, analysis | `cam_ops`, `cam_gcode`, `cam_gouge`, `cam_sim`, `fem_ops`, `bim_ops`, `bim_ifc`, `sheetmetal_ops`, `press_brake` |
| Exchange | `exchange_ops`, `file_formats`, `scene_exchange`, `mesh_ops`, `draft_ops` |

The large modules `<area>_ops` hold the public operations, their internal helpers live in `<area>_support`. The remote
call only allows functions that are defined in the called module itself, so public operations stay in `_ops`.

## Rules to know when changing things

- Every call names document and objects explicitly; there is no "active document" as a fallback.
- No free Python code from outside: the addon only calls public functions of released modules.
- Long calls are listed in **both** lists: `connection.LONG_CALLS` and `rpc_server.LONG_CALLS`.
- An error must not leave half a model behind.
- After new or changed tools run `python scripts/generate_tool_docs.py` (a host test checks this).
- Requirements and acceptance rules: [AGENTS.md](../AGENTS.md) (German).
