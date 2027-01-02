# Toolsets: which tools the assistant sees

**English** | [Deutsch](TOOLSETS.de.md)


## Recommended: a smaller tool list with `basic`

If you mainly build ordinary parts, set **`FREECAD_MCP_TOOLSETS=basic`**: the assistant gets 45 tools (about 0.10 MB of schema) instead of 233
(about 0.56 MB). Clients that load every tool up front (for example Claude Desktop) then spend much less context and pick the right tool more easily.
Clients that load tool schemas on demand gain little. Add it to the server entry and restart the MCP client:

```json
"env": { "FREECAD_MCP_TOOLSETS": "basic" }
```

The default stays "all tools". Keep it, or add sets (`basic,sketch`, `basic,assembly`, `basic,techdraw`), if you need what `basic` leaves out: Part
modelling, assemblies, drawings, Draft, mesh, spreadsheets and variables, expressions, measuring. The set is chosen when the MCP server starts, not
during a conversation; the server tells the assistant which tools are not loaded.

### Search mode: `search`

`FREECAD_MCP_TOOLSETS=search` (or `search,bim`, `search,fem,cam`) lists about 60 tools (0.13 MB instead of 0.40 MB of schema): the `basic`
selection, every tool that deletes or overwrites data, `find_tools` and `call_tool`. All other default tools and the named opt-in sets stay
usable: the assistant finds them with `find_tools` and runs them with `call_tool`, with the same argument checks as a direct call.
Tools that delete or overwrite are never run through `call_tool`, so your client's permission prompt always names them. Whether a
model finds the right tool as reliably as with the full list has not been measured; the default is unchanged.

`FREECAD_MCP_TOOLSETS` (optional, environment of the MCP process) limits the offered tool list, e.g. `core,sketch,partdesign`
(toolsets: `core` always, `sketch`, `part`, `partdesign`, `assembly`, `techdraw`, `draft`, `mesh`; unknown name -> startup error; default
empty/`all` = all 233 tools). The full tool list is about 0.5 MB of schema; `core` alone is 82 tools.
`FREECAD_MCP_TOOLSETS=basic` loads a hand-picked set of 45 tools for normal parts (documents, batch, profile sketches, PartDesign, selection, STEP/STL) without
`core`; add whole sets as needed (`basic,sketch`, `basic,assembly`). Whenever part of the default tools is not loaded, the server tells the assistant in its MCP
instructions and in `get_capabilities` (`host_toolsets.not_loaded`) what is missing and how to add it; changing the set needs a restart of the MCP server.
`execute_batch` still accepts its Part operations.
Opt-in toolsets are never part of the default or of `all`; name them explicitly: `FREECAD_MCP_TOOLSETS=all,bim` adds the
25 BIM/Arch tools on top of the 233 (258 in total; `bim` alone = 107 tools; `bim_` prefix: structure, walls, openings, roof, stairs, axes/grid, spaces,
quantities, schedule, section plane/view, IFC type/properties, materials, IFC4 export/inspect/import; most creators also available as `execute_batch` steps;
IFC import yields geometry, not parametric walls; `bim_create_element` adds curtain walls, railings, panels, frames and equipment, `bim_create_specialist` fences, trusses, pipes, rebar and sheet parts). The same
mechanism carries further optional domains as separate sets. Details and acceptance: [docs/BIM.md](BIM.md).
`FREECAD_MCP_TOOLSETS=all,fem` adds 13 FEM tools (246 in total; `all,bim,fem` = 271): analysis setup, Gmsh meshing, CalculiX solve job and result reading for static (incl. large deflection), natural frequency, linear buckling and thermomechanical analyses (stages 15b-15e, FreeCAD FEM, units mm/N/MPa).
Results are solver observations, not a strength approval. Details and acceptance: [docs/FEM.md](FEM.md).
`FREECAD_MCP_TOOLSETS=all,procurement` adds 3 procurement tools on top of the 233 (236 in total; `procurement` alone = 85 tools: `core` plus 3; all opt-in sets together `all,bim,fem,procurement` = 274):
BOM check, totals and copy into a Spreadsheet (see "Custom properties and bill of materials" below, [docs/BOM.md](BOM.md)).
`FREECAD_MCP_TOOLSETS=all,coordination` adds 4 coordination tools: document locks and the activity log (237 in total; see "Several agents on one FreeCAD instance"). The opt-in sets (`all,bim,fem,procurement,cam,coordination`) give 291 tools.
`FREECAD_MCP_TOOLSETS=all,cam` adds 13 CAM tools (246 in total; `cam` alone = 95 tools; all opt-in sets together `all,bim,fem,procurement,cam` = 287): milling jobs with fixtures (G54-G59), tool controllers, 2.5D operations (profile, pocket, face, drilling, helix, adaptive, slot, V-carve, deburr, thread milling, engrave) plus 3D surface finishing with a ball-end mill, dressups (tags, ramp, lead in/out, dogbone, boundary, ...), check and GRBL-targeted G-code export. Postprocessors verified per FreeCAD version are listed in `get_capabilities` (`cam_runtime.verified_postprocessors`); other posts export with a warning. Waterline (constant-Z contours, `kind: waterline`, OpenCAMLib bundled with FreeCAD) since 2026-12-21. Tapping (`kind: tapping`) only on FreeCAD 1.1 with the posts `linuxcnc` or `fanuc` (GRBL has no canned cycles; FreeCAD 26.3.0 posts write a wrong feed). Material-removal simulation: `cam_check` with `simulate` (height field, not machine-checked). Not implemented: multi-axis, machine connection. Generated G-code is **not machine-checked**. Details and acceptance: [docs/CAM.md](CAM.md).
`FREECAD_MCP_TOOLSETS=all,gear` adds 7 gear tools (240 in total; every opt-in set = 310): calculation of a gear or pair (diameters, centre distance, profile shift, contact ratio, undercut, span and ball measures, forces and an estimated safety), external, internal and rack gears with exact involute flanks (straight, helical, herringbone; bore, keyway, hub), meshing pairs and planetary sets, a rolling interference check, a data table for the drawing, chain sprockets, timing belt pulleys and involute splines. Guide with formulas and limits: [docs/GEARS.md](GEARS.md).

`all,drivetrain,springs,valve,emotor,engine,woodwork,carpentry,steelwork,printing,laser` add shafts and bearings (6),
springs and seals (4), valves (3), electric motors (4), crank and camshaft (7), cabinets and milling (7), stairs, roof and floor plan
(9), steel connections (6), 3D printing (7) and laser cutting (7), each on its own (every opt-in set = 370). Guide:
[docs/WORKSHOP.md](WORKSHOP.md).

`FREECAD_MCP_TOOLSETS=all,sheetmetal` adds 12 sheet metal tools (245 in total; every opt-in set including `sheetmetal` = 303): stamped formings from a tool solid, a bend table with angle, radius, direction, allowance and CSV export, base plate or bent profile from a sketch, ready-made shapes (L, U, tub, hat, box), conversion of a solid into a sheet part, ripping, corner reliefs, cutouts across bends, flanges (with miter and relief cuts), hems (flat, open, teardrop, rolled), folding along a sketch line, and the flat pattern with DXF export (k-factor or a material spreadsheet). They call the third-party [SheetMetal workbench](https://github.com/shaise/FreeCAD_SheetMetal) (LGPL-2.1), which you install once with FreeCAD's Addon Manager; nothing is downloaded automatically. Checked with SheetMetal 0.8.31. The flat size depends on the k-factor: take it from your bending shop. With a material spreadsheet the workbench interpolates only if `networkx` is installed; otherwise (FreeCAD as shipped on Windows) it takes the next higher table row, reported as `table_rule`. Guide with formulas and limits (German): [docs/SHEETMETAL.md](SHEETMETAL.md).
`FREECAD_MCP_TIMEOUT_SECONDS` (0.1..3600, default 30) sets the transport timeout of the MCP process; after a timeout the
outcome is unknown (no automatic retry); after GUI loss old job IDs are `unknown`.
`FREECAD_MCP_GUI_TIMEOUT_SECONDS` (1..3600, default 30; set in the FreeCAD GUI process) raises the addon's wait limit for a synchronous GUI call, e.g. large `execute_batch` calls on slow machines; invalid values fall back to 30.

Reproducible partial test against your own empty GUI from
[tests/start_bridge.FCMacro](../tests/start_bridge.FCMacro): set an explicit free
`FREECAD_TEST_PORT` for macro and host, disable raw Python, use separate
TEMP configurations/ready file and run
`.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`.
Reports, CAD files and images are created under TEMP; `success=true` of this
runner only means its 15 gates, not all variants V. New chats must re-check
process, port and interpreter. Details and open gates: [memory.md](../memory.md). Setup, client configurations (Claude Desktop, Claude Code, VS Code, Cursor, uvx) and example workflows: [docs/USER_GUIDE.md](USER_GUIDE.md) (German).

**Faster total run (parallel instances):** `python tests/run_stage12_parallel.py --freecad <path to freecad GUI executable> [--workers 3] [--passes 2]`
starts N isolated FreeCAD GUI instances (own profile, port and ready file, raw Python off, pop-up notifications off) and spreads the 25 gates x 2 passes
over them by measured duration (`--gates a,b` for a subset, `--passes 1` for interim checks, `--weights report.json` to refine the distribution). Each
worker runs `mcp_smoke.py --stage12-only --stage12-tasks=1:gate,2:gate,...`, closes leftover documents before every gate, and the driver merges the reports;
exit code 0 only if all 50 tasks passed. Measured with 3 workers on a 4-core laptop: FreeCAD 26.3.0 about 32 min and Linux/WSL2 1.1.4 about 23 min
(serial: 90-160 min). Interim checks may use one pass; the release check keeps both passes. The report lists seconds per gate and per tool.
