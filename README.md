# FreeCAD MCP Server

<!-- mcp-name: io.github.JakobThiessen/freecad-mcp-server -->

<p align="center">
  <a href="https://x.com/JakobThiessen"><img src="https://img.shields.io/badge/X-Follow-000000?style=for-the-badge&logo=x&logoColor=white" alt="X"></a>
  <a href="https://www.linkedin.com/in/jakob-thie%C3%9Fen-06369038a"><img src="https://img.shields.io/badge/LinkedIn-Profile-blue?style=for-the-badge" alt="LinkedIn"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server/releases/latest"><img src="https://img.shields.io/github/v/release/JakobThiessen/FreeCad_MCP_Server?sort=semver&label=release&style=for-the-badge" alt="Release"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server/releases"><img src="https://img.shields.io/github/downloads/JakobThiessen/FreeCad_MCP_Server/total?style=for-the-badge" alt="Downloads"></a>
  <a href="https://github.com/JakobThiessen/FreeCad_MCP_Server"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJakobThiessen/FreeCad_MCP_Server%2Ftraffic-data%2Fbadge-clones.json&style=for-the-badge" alt="Clones"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/JakobThiessen/FreeCad_MCP_Server?style=for-the-badge" alt="MIT license"></a>
  <a href="#freecad-versions"><img src="https://img.shields.io/badge/Windows-reference-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows"></a>
  <a href="#linux"><img src="https://img.shields.io/badge/Linux-tested%20(WSL2%20%2F%20Ubuntu%2024.04)-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"></a>
</p>

**English** | [Deutsch](README.de.md)

An MCP server that connects Claude (and other AI assistants) directly to a running FreeCAD instance: 233 tools for documents, parameters, geometry selection, measurement, Sketcher, Part, PartDesign, native Assembly, TechDraw, Draft, Mesh and exchange formats. The agreed CAD tasks can be done through structured tools, without writing Python. It covers the agreed core scope, not all workbenches or functions.

<p align="center"><img src="docs/media/flange-shaft.gif" alt="Flanged shaft built step by step through MCP tool calls: profile, revolution, fillets, chamfers, circlip groove, keyway, counterbored holes, polar pattern" width="640"></p>
<p align="center"><sub><b>Flanged shaft</b> (118 mm, flange Ø60), built only with MCP tools: profile sketch, revolution, fillets/chamfers, groove, keyway, counterbored holes and polar pattern.</sub></p>

<table>
  <tr>
    <td><img src="docs/media/build-housing.gif" alt="Sketch, pad, pocket and hole features created through MCP tool calls" width="420"></td>
    <td><img src="docs/media/parametric-edit.gif" alt="Changing spreadsheet parameters updates the PartDesign model" width="420"></td>
  </tr>
  <tr>
    <td><img src="docs/media/techdraw-views.gif" alt="TechDraw page with top, front, side and section views created from the model" width="420"></td>
    <td><img src="docs/media/assembly-joints.gif" alt="Native Assembly with a revolute and a slider joint being moved" width="420"></td>
  </tr>
</table>

<sub>All four demos were produced only with the structured MCP tools (no Python execution): housing build, parametric edit, TechDraw views, assembly joints. Frames come from `capture_view` and `techdraw_export_page`; see [docs/media/README.md](docs/media/README.md).</sub>

## Try it

Say this to your assistant after connecting:

> Make an enclosure 100 x 70 x 40 mm with a screwed lid (M3), add a 12 mm cable hole in one side wall, show me a section, and save it.

The assistant uses `partdesign_enclosure`, a sketch with a pocket, `capture_view` with `section`, and `save_document_safe`.
All sizes stay in a VarSet, so "make it 20 mm longer" changes base and lid together.

**Demos:** seven runnable examples (enclosure, FEM comparison, milling, BIM, vise, step by step, cycloidal drive) are in [demos](demos/README.md).

<p align="center"><img src="demos/07_cycloidal_drive/preview.gif" width="560" alt="A 19:1 cycloidal drive with 71 components being assembled and turning, built through MCP tools"></p>
<p align="center"><b>Cycloidal drive 19:1 for NEMA 23:</b> 71 components, checked for collisions and for a clear way to assemble them, with nine
manufacturing drawings, parts list, milling programs and strength calculation. Not built yet. <a href="demos/07_cycloidal_drive/README.md">See the demo</a></p>

<p align="center"><img src="demos/06_step_by_step/preview.gif" width="400" alt="A flange built step by step through MCP tools">
<img src="demos/05_vise/motion.gif" width="426" alt="A vise assembly closing, checked for collisions"></p>

**Good to know**

- Batches: `execute_batch` runs 1..100 steps from 27 allowed operations (a whole PartDesign part: variables, Body, datums, sketch, `sketch_add_profile`, pad, pocket, revolution, groove, hole, loft, patterns); atomic within one document, explicit partial status across several documents. `get_capabilities` reports versions and features.
- Saving and deleting: use `save_document_safe` / `close_document_safe` (existing files need `overwrite=true`). `delete_object` rejects referenced objects; use `preview_delete` and `delete_objects` with a confirmed set.
- Geometry selection is revision-checked. After model changes, query selections, supports and target faces again; on `stale_selection` search geometrically again. Old EdgeN/FaceN strings have no revision protection.
- Sketch coordinates are local XY. Part derivations (offset, sections, etc.) are static and not recomputed parametrically when sources change.
- Collision and contact checks are static; there is no continuous collision or safety guarantee. Valid CAD geometry is no statement about strength or manufacturability.
- Free Python execution is disabled in normal mode.

**Status:** Version 2.8.0 (Bridge API 1.0.0), reference runtime FreeCAD 1.1.4; FreeCAD 26.3.0 is also verified (Windows and Linux/WSL2). New in 2.8.0: drawing completeness check, freeform surfaces from points, CAM material removal simulation, FEM contact, bend order suggestion, USD and Rhino mesh exchange (229 default tools; see [release notes](docs/RELEASE_2.8.0.md)). On `main`, not yet released: loadable skills, configurations and parameters, expressions at creation, editable lettering, freeform curve networks and guide curves, surface editing, scan fitting and curvature analysis (233 default tools). Version history: [CHANGELOG.md](CHANGELOG.md) and the release notes in [docs](docs/); coming from 1.x see [Upgrading from 1.x](#upgrading-from-1x).
Details: [CHANGELOG.md](CHANGELOG.md), [docs/CONTRACTS.md](docs/CONTRACTS.md), [docs/COVERAGE.md](docs/COVERAGE.md), [memory.md](memory.md); remaining limits: [Open items](#open-items-and-roadmap).

## Upgrading from 1.x

1. Update the addon and the host package together, then restart FreeCAD and the MCP client.
2. Pass `doc_name` in every call that works on a document (use the name returned by `create_document` / `open_document`). The active document is never used instead. `save_document` and `close_document` take `doc_name` instead of `name`.
3. Read results from `structuredContent.data`. Every tool returns `contract_version` `2.0`, `status`, `data`, `references`, `warnings` and `error`; the first text block holds the same JSON, images follow it. `list_objects` returns `data.objects`.
4. Detect failures with `isError` and read the reason from `error.code`.

Details and per-tool fields: [docs/V2_CONTRACT.md](docs/V2_CONTRACT.md).

## FreeCAD versions

**FreeCAD 26.3.0 (final release 2026-12-03) is verified as well, since 1.2.0:** with 2.2.0 the parallel Stage 12 run passes 66/66 and the native suite 145/145 on both 26.3.0 and 1.1.4, on Windows and on Linux (WSL2); BIM/FEM/CAM gates and contracts pass on both. Patch releases such as 26.3.1 are not covered until they are tested. 1.1.4 stays the reference runtime (see [Linux](#linux)).

Reference and target runtime is **FreeCAD 1.1.4** (security fixes for
FCStd files); since maintenance step W2 (2026-11-11) this is the only
supported version. FreeCAD 1.1.1 was **verified earlier** (stages 1-12a up to
2026-10-10), but is no longer supported or retested. Capabilities
still report the Draft/Mesh/exchange/TechDraw drawing functions for both
patches (`tested_versions` 1.1.1 and 1.1.4); other patches report `false`.

| Function | 1.1.4 (supported) | 1.1.1 (verified earlier) |
|---|---|---|
| `techdraw_scrub_edges` | verified | **does not work** (`unsupported_feature`, native API missing) |
| TechDraw (other 14 tools) | verified | verified |
| Draft, Mesh, exchange (12 tools), STEP schema selection | verified (W2) | verified |
| All other tools | verified (W2: native 60/60, `--stage12-only` 30/30) | verified |

Legend: **does not work** = function not available on this version.
Known 1.1.4 quirks (W2): Undo/Redo/rollback correct a native
endpoint shift of Draft wires; the active document is GUI-owned
state and may jump back after the main window was briefly inactive. Details in
[docs/CONTRACTS.md](docs/CONTRACTS.md).

## Linux

**Status:** tested on Ubuntu 24.04 under WSL2 with the FreeCAD 1.1.4 and 26.3.0 AppImages (Python 3.12, `mcp` 2.3.0); `--stage12-only` 50/50 on both with version 1.2.0/1.2.1 (2026-12-05). Windows stays the reference platform; a native Linux machine, Flatpak, distribution packages and macOS were **not** tested.

| Check on Linux | Result |
|---|---|
| `--stage12-only` (all 50 gates, normal mode, real MCP transport) | passed (1 h 02 min) |
| `stage12c_operations.py` (install/update, process loss, timeout) | passed (3 phases) |
| `--stage10a-render` (PDF/SVG render checks) | passed |
| Headless on a virtual display (Xvfb): contracts, 4a, 6, 9, 10a-render, 11a, 11bc | passed |
| `freecad-mcp doctor`, `install-addon` (default path found), host tests | passed (78/78) |
| BIM gate (14a) and FEM gates (15a-15d), FreeCAD 26.3.0 and 1.1.4 (2026-12-05) | passed |
| `stage12c_operations.py`, FreeCAD 26.3.0 and 1.1.4 (2026-12-05) | passed (3 phases each) |
| native suite, FreeCAD 26.3.0 and 1.1.4 (2026-12-05) | 95/95 each |

```bash
# AppImage without FUSE: extract once, then start the GUI (the addon starts the bridge on port 9875)
./FreeCAD_1.1.4-Linux-x86_64-py311.AppImage --appimage-extract
./squashfs-root/AppRun &            # start FreeCAD once so that ~/.local/share/FreeCAD/v1-1 exists

pipx install .                      # or: pip install -e . inside a venv
freecad-mcp install-addon           # -> ~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge (or pass --target)
freecad-mcp doctor
```

- **Addon folder:** `FreeCAD.getUserAppDataDir()` returned `~/.local/share/FreeCAD/v1-1/`. `install-addon` uses it automatically if exactly one `FreeCAD/v1-1` folder exists; otherwise pass `--target`.
- **No display (server, CI):** start a virtual display and run FreeCAD on it, e.g. `Xvfb :99 -screen 0 1280x1024x24 +extension GLX &` and `DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ./squashfs-root/AppRun`. Qt's `offscreen` platform is **not** suitable: it has no OpenGL context, so screenshots and 3D views fail (the AppImage's `AppRun` also forces `QT_QPA_PLATFORM=xcb`).
- **Tests on Linux:** `pip install pymupdf==1.28.2` (TechDraw render gate). `stage12c_operations.py` needs `FREECAD_TEST_EXE` (e.g. `squashfs-root/AppRun`) and `FREECAD_12C_OLD_PYTHON` (a venv with `mcp[cli]==1.30.0` for the old reference host) and must not run as root. Start every `--stage12-only` run on a fresh FreeCAD GUI and do not touch its window while the tests run.
- **Platform difference (solver):** the native Assembly solver breaks a tie at exactly +-90 deg offset rotation differently (Windows +90, Linux -90, both valid mirrored solutions); the test accepts both, other angles are identical.

## Running without a window

```bash
freecad-mcp headless                                   # finds freecadcmd, port 9875
freecad-mcp headless --freecad <path to freecadcmd or AppRun> --port 9876
```

The command runs the bridge in `freecadcmd` until you press Ctrl+C; the MCP server and the client are used as usual. Modelling,
documents, measuring, TechDraw pages and dimensions, FEM, CAM and file export work. Anything that needs a window is refused with
`gui_required`: pictures and the 3D view, colors and transparency, TechDraw export, the Report view. STEP files are written and read
without colors, approval dialogs (`FREECAD_MCP_CONFIRM`) are always denied, the lead-in/out CAM dressup and the size of Draft
texts are not available. Checked with FreeCAD 1.1.4 and 26.3.0 on Windows and Linux.

## Normal operation

Free Python execution is blocked by default, including direct RPC
`execute` calls. `execute_python` remains registered as a compatible tool name,
but is not a CAD escape hatch. Structured tools run through the GUI queue and
the module/function allowlist. Loopback is not authentication or a sandbox;
use only trusted local clients and documents.

Developer mode requires exactly `FREECAD_MCP_ALLOW_RAW_PYTHON=1` before the
FreeCAD bridge starts; missing, `0` or `true` do not enable it.
This is free code execution with process privileges, not a sandbox. For normal
operation remove the variable or set `0` and check `get_capabilities`:
`features.raw_python_enabled=false`, `options.normal_mode.raw_python_disabled=true`.
Do not restart an existing user session without asking.

Update the addon and host package together and only with consent, then start
a new MCP process and check capabilities as well as loaded paths/hashes:
`get_capabilities` returns `bridge_install` (path, SHA-256 of the loaded addon) and
`compatibility` (`match`/`mismatch` with a warning if host and addon have different bridge versions).
The cycle (wheel + addon copy in a TEMP mod folder, native autostart, update, rollback, MCP restart,
timeout, GUI process loss) is reproducible with `.venv\Scripts\python.exe -B tests\stage12c_operations.py` (TEMP only,
own GUI processes). No automatic installation. Update: close FreeCAD, replace the addon folder
(delete the old copy, copy the new one), update the host with `pip install --upgrade`, restart FreeCAD and the MCP client.
### Letting the assistant check its work

`capture_view` returns pictures the assistant can look at: any viewing direction, a section with coloured cut faces (`section`), single objects
(`objects`) and a TechDraw page with frame and title block (`page_name`). Ask for it, for example: "show me a section through the middle".

### Recommended: a smaller tool list with `basic`

If you mainly build ordinary parts, set **`FREECAD_MCP_TOOLSETS=basic`**: the assistant gets 45 tools (about 0.10 MB of schema) instead of 233
(about 0.56 MB). Clients that load every tool up front (for example Claude Desktop) then spend much less context and pick the right tool more easily.
Clients that load tool schemas on demand gain little. Add it to the server entry and restart the MCP client:

```json
"env": { "FREECAD_MCP_TOOLSETS": "basic" }
```

The default stays "all tools". Keep it, or add sets (`basic,sketch`, `basic,assembly`, `basic,techdraw`), if you need what `basic` leaves out: Part
modelling, assemblies, drawings, Draft, mesh, spreadsheets and variables, expressions, measuring. The set is chosen when the MCP server starts, not
during a conversation; the server tells the assistant which tools are not loaded.

#### Search mode: `search`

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
mechanism carries further optional domains as separate sets. Details and acceptance: [docs/BIM.md](docs/BIM.md).
`FREECAD_MCP_TOOLSETS=all,fem` adds 13 FEM tools (246 in total; `all,bim,fem` = 271): analysis setup, Gmsh meshing, CalculiX solve job and result reading for static (incl. large deflection), natural frequency, linear buckling and thermomechanical analyses (stages 15b-15e, FreeCAD FEM, units mm/N/MPa).
Results are solver observations, not a strength approval. Details and acceptance: [docs/FEM.md](docs/FEM.md).
`FREECAD_MCP_TOOLSETS=all,procurement` adds 3 procurement tools on top of the 233 (236 in total; `procurement` alone = 85 tools: `core` plus 3; all opt-in sets together `all,bim,fem,procurement` = 274):
BOM check, totals and copy into a Spreadsheet (see "Custom properties and bill of materials" below, [docs/BOM.md](docs/BOM.md)).
`FREECAD_MCP_TOOLSETS=all,coordination` adds 4 coordination tools: document locks and the activity log (234 in total; see "Several agents on one FreeCAD instance"). All five opt-in sets together (`all,bim,fem,procurement,cam,coordination`) give 287 tools.
`FREECAD_MCP_TOOLSETS=all,cam` adds 13 CAM tools (246 in total; `cam` alone = 95 tools; all opt-in sets together `all,bim,fem,procurement,cam` = 287): milling jobs with fixtures (G54-G59), tool controllers, 2.5D operations (profile, pocket, face, drilling, helix, adaptive, slot, V-carve, deburr, thread milling, engrave) plus 3D surface finishing with a ball-end mill, dressups (tags, ramp, lead in/out, dogbone, boundary, ...), check and GRBL-targeted G-code export. Postprocessors verified per FreeCAD version are listed in `get_capabilities` (`cam_runtime.verified_postprocessors`); other posts export with a warning. Waterline (constant-Z contours, `kind: waterline`, OpenCAMLib bundled with FreeCAD) since 2026-12-21. Tapping (`kind: tapping`) only on FreeCAD 1.1 with the posts `linuxcnc` or `fanuc` (GRBL has no canned cycles; FreeCAD 26.3.0 posts write a wrong feed). Material-removal simulation: `cam_check` with `simulate` (height field, not machine-checked). Not implemented: multi-axis, machine connection. Generated G-code is **not machine-checked**. Details and acceptance: [docs/CAM.md](docs/CAM.md).
`FREECAD_MCP_TOOLSETS=all,sheetmetal` adds 12 sheet metal tools (239 in total): stamped formings from a tool solid, a bend table with angle, radius, direction, allowance and CSV export, base plate or bent profile from a sketch, ready-made shapes (L, U, tub, hat, box), conversion of a solid into a sheet part, ripping, corner reliefs, cutouts across bends, flanges (with miter and relief cuts), hems (flat, open, teardrop, rolled), folding along a sketch line, and the flat pattern with DXF export (k-factor or a material spreadsheet). They call the third-party [SheetMetal workbench](https://github.com/shaise/FreeCAD_SheetMetal) (LGPL-2.1), which you install once with FreeCAD's Addon Manager; nothing is downloaded automatically. Checked with SheetMetal 0.8.31. The flat size depends on the k-factor: take it from your bending shop. With a material spreadsheet the workbench interpolates only if `networkx` is installed; otherwise (FreeCAD as shipped on Windows) it takes the next higher table row, reported as `table_rule`. Guide with formulas and limits (German): [docs/SHEETMETAL.md](docs/SHEETMETAL.md).
`FREECAD_MCP_TIMEOUT_SECONDS` (0.1..3600, default 30) sets the transport timeout of the MCP process; after a timeout the
outcome is unknown (no automatic retry); after GUI loss old job IDs are `unknown`.
`FREECAD_MCP_GUI_TIMEOUT_SECONDS` (1..3600, default 30; set in the FreeCAD GUI process) raises the addon's wait limit for a synchronous GUI call, e.g. large `execute_batch` calls on slow machines; invalid values fall back to 30.

Reproducible partial test against your own empty GUI from
[tests/start_bridge.FCMacro](tests/start_bridge.FCMacro): set an explicit free
`FREECAD_TEST_PORT` for macro and host, disable raw Python, use separate
TEMP configurations/ready file and run
`.venv\Scripts\python.exe -B tests\mcp_smoke.py --stage12-only`.
Reports, CAD files and images are created under TEMP; `success=true` of this
runner only means its 15 gates, not all variants V. New chats must re-check
process, port and interpreter. Details and open gates: [memory.md](memory.md). Setup, client configurations (Claude Desktop, Claude Code, VS Code, Cursor, uvx) and example workflows: [docs/USER_GUIDE.md](docs/USER_GUIDE.md) (German).

**Faster total run (parallel instances):** `python tests/run_stage12_parallel.py --freecad <path to freecad GUI executable> [--workers 3] [--passes 2]`
starts N isolated FreeCAD GUI instances (own profile, port and ready file, raw Python off, pop-up notifications off) and spreads the 25 gates x 2 passes
over them by measured duration (`--gates a,b` for a subset, `--passes 1` for interim checks, `--weights report.json` to refine the distribution). Each
worker runs `mcp_smoke.py --stage12-only --stage12-tasks=1:gate,2:gate,...`, closes leftover documents before every gate, and the driver merges the reports;
exit code 0 only if all 50 tasks passed. Measured with 3 workers on a 4-core laptop: FreeCAD 26.3.0 about 32 min and Linux/WSL2 1.1.4 about 23 min
(serial: 90-160 min). Interim checks may use one pass; the release check keeps both passes. The report lists seconds per gate and per tool.

## Architecture

```
Claude (VS Code / Desktop)
    │ stdio (JSON-RPC / MCP Protocol)
    ▼
MCP Server (Python, MCP SDK 2.x)         ← src/freecad_mcp/
    │ XML-RPC (localhost:9875)
    ▼
FreeCAD Addon (Workbench)            ← freecad_addon/
    │ Queue → GUI Thread (QTimer)
    ▼
FreeCAD GUI (Live Updates!)
```

## Installation

### Quick install (no repository clone)

Requires Python 3.10+ and [pipx](https://pipx.pypa.io/) (or [uv](https://docs.astral.sh/uv/)). Close FreeCAD first.

```bash
pipx install freecad-mcp-server      # installs the host (stdio MCP server)
freecad-mcp install-addon            # copies the FreeCAD addon into the Mod folder
freecad-mcp doctor                   # checks addon hash, versions and the bridge connection
freecad-mcp setup claude-desktop     # enters the server into the client (also: claude-code, cursor, vscode)
freecad-mcp print-config             # or print the entry and add it by hand
```

> [PyPI](https://pypi.org/project/freecad-mcp-server/) holds the latest release. For the newer state of `main`, run
> `pipx install .` in a clone, then `freecad-mcp install-addon` again.

- `install-addon` writes to `%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge` (Windows, FreeCAD 1.1); on Linux it uses `~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge` if exactly one existing FreeCAD `v1-1` folder is found (verified with the AppImage, see [Linux](#linux); macOS paths are unverified), otherwise pass `--target`. Use `--target <Mod folder>` for another location, `--dry-run` to preview, `--force` to reinstall an identical copy or replace a foreign folder. An existing copy is replaced; the SHA-256 of the old and new addon is reported and the copy is verified. It warns if FreeCAD is running; restart FreeCAD afterwards.
- `doctor` compares the packaged addon, the installed copy and (if FreeCAD is running) the loaded bridge (`get_capabilities.bridge_install`), and reports Bridge API 1.0.0, the `mcp` SDK and the FreeCAD version. Options: `--target`, `--host`, `--port`, `--json`. Exit code 1 on mismatch or missing addon; a missing bridge connection is only a warning.
- `print-config` prints the MCP client entry using the installed launcher; `print-config --uvx` prints a `uvx --from freecad-mcp-server freecad-mcp` entry instead (the addon is then installed with `uvx --from freecad-mcp-server freecad-mcp install-addon`).
- `setup <client>` writes the `freecad` entry into the user configuration of Claude Desktop, Cursor or VS Code (other entries stay, the old file is kept as `.bak`, a different existing entry needs `--force`, `--dry-run` previews). For Claude Code it prints the `claude mcp add` command to run.
- **Addon without the host package:** the repository contains a `package.xml`, so it can be added as a custom repository in FreeCAD's Addon Manager (Edit > Preferences > Addon Manager > Custom repositories, branch `main`). Use either this or `install-addon`, not both.
- `freecad-mcp` without arguments (or `freecad-mcp serve`) starts the stdio server exactly as before.
- Update: `pipx upgrade freecad-mcp-server`, then `freecad-mcp install-addon`, then restart FreeCAD and the MCP client. Host and addon must be updated together.

### Manual installation (from a clone)

The steps 1-4 below are the alternative to the quick install.

### 1. Install the FreeCAD addon

Copy the `freecad_addon` folder to FreeCAD's Mod directory:

The user path actually in use is shown by `FreeCAD.getUserAppDataDir()` in the FreeCAD Python console. For FreeCAD 1.1 on Windows it is, for example, `%APPDATA%\FreeCAD\v1-1\`; older installations may use the unversioned path.

```bat
:: Windows (CMD)
xcopy /E /I /Y freecad_addon "%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge"
```

```bash
# Linux (FreeCAD 1.1, verified path)
mkdir -p ~/.local/share/FreeCAD/v1-1/Mod
cp -r freecad_addon ~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge

# macOS
cp -r freecad_addon ~/Library/Preferences/FreeCAD/Mod/FreecadAIBridge
```

### 2. Install the MCP server

In the root directory of the cloned repo:

```bash
# Create and activate a virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

# Install dependencies
pip install -e .
```

For a reproducible, tamper-resistant install, use the hash-pinned lockfile instead
(universal, Python 3.10+; `pip install --require-hashes` rejects any file whose hash differs):

```bash
pip install --require-hashes -r requirements.lock
pip install -e . --no-deps
```

Regenerate it after changing dependencies with
`uv pip compile pyproject.toml --universal --generate-hashes --python-version 3.10 -o requirements.lock`
and check it with `pip-audit -r requirements.lock`.

### 3. Configure Claude Desktop

Add to `claude_desktop_config.json` (see `claude_desktop_config.example.json`):

The file is located at:
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "freecad": {
      "command": "python",
      "args": ["-m", "freecad_mcp.server"],
      "env": {
        "PYTHONPATH": "C:\\Users\\<YourName>\\FreeCad_MCP_Server\\src"
      }
    }
  }
}
```

> **Note:** Set `PYTHONPATH` to the absolute path of the `src` directory of your cloned repo. If you use a virtual environment, enter the full path to the Python binary instead of `python` (e.g. `C:\\Users\\<YourName>\\FreeCad_MCP_Server\\.venv\\Scripts\\python.exe`).

### 4. Configure VS Code

`.vscode/mcp.json` is already included in the project — when you open the repo folder in VS Code, the MCP server is detected automatically. `PYTHONPATH` points relatively to `src/` in the repo.

## Usage

1. **Start FreeCAD** — the addon automatically starts the RPC server on port 9875
2. **Use Claude** — the MCP tools are available automatically
3. **Call the first tool**: `connect` to establish the connection

### Example workflow

```
User: "Create a 20x20x20mm cube with a 2mm fillet on all edges"

Claude calls:
1. connect()
2. create_document("MyPart")
3. partdesign_body("MyPart", "Body")
4. create_sketch("MyPart", "Sketch", plane="XY", body_name="Body")
5. sketch_add_rectangle("MyPart", "Sketch", 0, 0, 20, 20)
6. partdesign_pad("MyPart", "Sketch", length=20)
7. partdesign_fillet("MyPart", "Pad", radius=2, edge_filter={"filters": {"convexity": "convex"}, "expected_count": 12})
8. screenshot("MyPart", view="isometric")
```

### Example: milling template from an existing model

<p align="center"><img src="docs/media/fraesvorlage.gif" alt="Milling template: all panels of a speaker enclosure laid out on a 600 x 600 x 12 mm MDF sheet, built live in FreeCAD through MCP tool calls" width="640"></p>

From a finished speaker enclosure (`.FCStd`), the assistant builds a milling template for a
600 × 600 × 12 mm MDF sheet. All panel parts are copied, rotated so the machined side faces up, and
placed on the raw sheet with an edge margin and part spacing. A spreadsheet in the document holds the
cutters (6, 5 and 3 mm), the part list and the positions. The workflow uses only structured tools
(`open_document`, `copy_object`, `set_placement`, `part_box`, `create_spreadsheet`, `screenshot`) —
no raw Python.

**Example prompt:**

> Open `iRadio_MDF12_FRS8_4Ohm_Bassreflex.FCStd` and turn it into a milling template so I can cut
> all the parts. I have a 60 × 60 cm sheet, 12 mm thick. Use only the FreeCAD MCP server. Create the
> 3, 5 and 6 mm cutters and plan the layout so everything can be milled with the 6 mm cutter. Save
> as a new file, leave the original unchanged, and tell me about anything that cannot be milled flat.
> Show me the build live in FreeCAD.

### HTTP instead of stdio

For clients that cannot start a process: `freecad-mcp serve --http` listens on `http://127.0.0.1:8765/mcp` and needs the
secret from `FREECAD_MCP_HTTP_TOKEN` (at least 16 characters) as `Authorization: Bearer ...`. It never listens on other
interfaces; for a remote machine use an SSH tunnel.

## Available tools (233 by default; +25 BIM tools with `FREECAD_MCP_TOOLSETS=all,bim`; +13 FEM tools with `all,fem`; +3 procurement tools with `all,procurement`; +13 CAM tools with `all,cam`; +4 coordination tools with `all,coordination`)

### Custom properties and bill of materials (6 + 3 opt-in)

- `add_properties` (typed custom properties string/bool/integer/float/enumeration, optional preset `procurement` with PartNumber,
  Manufacturer, Material, Supplier, UnitCost, ...), `remove_properties`; values are set with `set_properties`, or on many objects at once,
  atomically, with `set_properties_bulk`
- `assembly_create_bom`, `assembly_get_bom`, `assembly_export_bom`: native `Assembly::BomObject`; columns starting with `.` read that
  property of each part; rows come back structured with paging; CSV with comma/semicolon/tab and utf-8/utf-8-sig, no clobber,
  atomic; `format=json` writes JSON instead. The BOM is a snapshot: `get_bom`/`export_bom` refresh it from the current model (`refresh=true`, default).
- Opt-in toolset `procurement` (`FREECAD_MCP_TOOLSETS=all,procurement`, +3 tools): `procurement_check_bom` (missing values, duplicate part numbers,
  quantities), `procurement_summarize_bom` (Quantity x value totals, e.g. cost per currency; no conversion), `procurement_bom_to_spreadsheet`.
  Idea and base code from pull request 3 by calebcsimmons; details in [docs/BOM.md](docs/BOM.md) and [docs/CONTRACTS.md](docs/CONTRACTS.md).

### TechDraw (18)

- `techdraw_list_templates`, `techdraw_create_page`, `techdraw_create_view`,
  `techdraw_create_projection_group`, `techdraw_create_section`, `techdraw_create_detail`
- `techdraw_create_dimension`, `techdraw_create_annotation`, `techdraw_create_leader`,
  `techdraw_list_geometry`, `techdraw_set_layout`
- `techdraw_inspect_page`, `techdraw_update_page`, `techdraw_export_page` (PDF/SVG)
- `techdraw_create_bom_table`: native table of an `Assembly::BomObject` (or any spreadsheet) on the page, bound to its source;
  scaled by the printed row height (default 7 mm), centered at x/y, must fit the paper; BOM refresh first (`refresh=true`).
  BOM columns are uniform in width (FreeCAD resets widths on refresh).
- `techdraw_create_balloons`: native position-number balloons (text = BOM Index; `level="detail"` includes sub-assembly rows like `3.1`) anchored at the projected component centers of
  an assembly view; bubbles placed automatically on a frame around the view (or per Index); one undoable step ([docs/BOM.md](docs/BOM.md)).
- `techdraw_update_bom_annotations`: refreshes the BOM and its tables, re-anchors/renumbers the MCP balloons; bubbles stay (`relayout` optional),
  vanished rows are reported as `orphaned`.
- `techdraw_scrub_edges` **(FreeCAD 1.1.4 only, not 1.1.1)**: 1..256 revision-checked edges; cleans face borders
  via the native API. The result is a static Part compound, sources remain
  unchanged; without the native API `unsupported_feature` follows.

### Draft, Mesh and exchange (13)

- Draft (5): `draft_create_element`, `draft_edit_element`, `draft_create_array`,
  `draft_edit_array`, `draft_inspect`; polygon and ellipse elements, path arrays
- Mesh (6): `mesh_create`, `mesh_inspect`, `mesh_repair`, `mesh_modify`, `mesh_from_shape`, `mesh_to_shape`
- Exchange (2): `exchange_export`, `exchange_import` (STEP AP214/AP242, IGES, STL ASCII/binary,
  OBJ, 3MF, planar DXF/SVG; information losses are reported)

### FEM (13, opt-in toolset `fem`, not part of the 233; static incl. large deflection and plasticity, frequency, buckling, stationary and transient heat, bonded parts; CalculiX + Gmsh)

- `fem_create_analysis`, `fem_set_material`, `fem_add_constraint` (fixed, force, pressure, gravity; thermomech also temperature, heat_flux, convection), `fem_edit_constraint`, `fem_inspect`
- Mesh: `fem_create_mesh` (Gmsh tetrahedra, 1st/2nd order, refused above about 500000 elements, stopped after 600 s; may need a larger `FREECAD_MCP_GUI_TIMEOUT_SECONDS`), `fem_mesh_info`
- Solve: `fem_check` (read-only precondition list), `fem_solve` (background job, returns a job_id; ccx stopped after 600 s), `fem_solve_status` (poll; loads the result when ccx has ended), `fem_cancel_solve`
- Results: `fem_get_results` (peak displacement and von Mises stress with node location, reaction forces, temperature range for thermomech, `stale` flag), `fem_show_results` (picture of the deformed mesh coloured by stress, displacement or temperature, with legend values)
- Faces and directions are revision-checked selections; quantities carry units (N, MPa, m/s^2). Results are never a strength approval.

### BIM/Arch (25, opt-in toolset `bim`, not part of the 233)

- Structure and elements: `bim_create_structure`, `bim_create_wall`, `bim_create_structure_element`, `bim_create_opening`,
  `bim_create_roof`, `bim_create_stairs`, `bim_create_element` (panel, curtain wall, frame, equipment, stair railing), `bim_create_specialist` (fence, truss, pipe and connector, rebar, structural system, panel cut and sheet), `bim_create_axes`, `bim_create_axis_system`, `bim_create_grid`, `bim_create_space`,
  `bim_edit_element`, `bim_set_containment`, `bim_set_hosting`, `bim_set_material`, `bim_set_ifc`
- Evaluation: `bim_inspect`, `bim_quantities`, `bim_create_schedule`, `bim_create_section_plane`, `bim_create_section_view`
- IFC4: `bim_export_ifc`, `bim_inspect_ifc`, `bim_import_ifc` (one geometry object, or with `separate_elements` one object per element with IFC class and level; not parametric)

### Jobs and document overview

- `start_batch_job`, `get_job`, `cancel_job` (process-local, only waiting jobs can be cancelled)
- `list_objects_page` (bounded document overview)

### Geometry selection and analysis (Stage 4a/4b)

- `list_subelements`, `select_subelement`, `resolve_subelement`: combined
  type/position/direction/radius/size filters, explicit documents, mm/degrees,
  conservative revision check instead of silent edge reassignment.
- `get_mass_properties`: volume, area, center of mass, mass, inertia tensor and principal moments of closed solids (optional density, per-object densities, combined total by the parallel-axis theorem).
- `run_parameter_study`: variants/parameter study over Spreadsheet cells/aliases or object properties (grid or zip), reads shape metrics or numeric properties per run; the document is restored afterwards (optional `apply_run`).
- `manage_configurations`: save and apply named variants, export one STEP/STL per variant, import them from CSV/XLSX. `manage_parameters`: list all driving dimensions, turn fixed dimensions into variables, set and check value ranges. PartDesign dimensions also take `{"expression": ...}` at creation.
- `get_skill`: 17 how-to guides (modeling, sheet metal, drawings, assemblies, 3D printing, parameters, gears, enclosures, CAM, FEM, BIM and more).
- `measure_distance`, `measure_angle`, `check_interference`: finite BReps,
  line/plane angles and separate values for distance/intersection volume.
- `highlight_subelements`, `get_view_state`, `capture_view`: GUI selection,
  display values and seven targeted views as native MCP PNGs.
  Highlighting and PNG content are separate; saveImage may hide the highlight.
- Part/PartDesign dress-ups accept issued selection objects directly
  in edges/faces; batches keep their previous bounded API.

### Document editing and parameters (Stage 3)

- `inspect_document`, `activate_document`, `recompute_document`, `save_document_safe`, `close_document_safe`
- `compare_document_state`: read-only regression check of a saved `.FCStd` against the open document (volume, area, optional mass, bounding box, center of mass, solid/face/edge counts and object list per object, with tolerances; the file is read as an archive, nothing is opened, recomputed or written)
- `create_container`, `set_container_members`, `set_body_tip`
- `get_properties`, `set_properties`, `get_expressions`, `set_expression`
- VarSet design variables (FreeCAD 1.1 `App::VarSet`): `create_varset`, `edit_varset` (add, set and remove variables atomically), `inspect_varset` (values, units and the expressions that use them); bind object properties with `set_expression`, e.g. `Variables.Width * 2`. Types: string, bool, integer, float, enumeration, length, angle, area, volume
- `get_console_log`: read-only tail of the Report view (errors, warnings, tracebacks) with entry count, inferred level, cursor and time filters; nothing is executed or typed
- `create_spreadsheet`, `read_spreadsheet`, `set_spreadsheet_cells`, `set_spreadsheet_alias`
- `rename_object`, `copy_object`, `create_link`, `get_dependencies`, `preview_delete`, `delete_objects`

New tools require explicit document names and return `ContractResponse`;
always check `status`. MCP acceptance: `python tests/mcp_smoke.py --stage3-only`
against an empty isolated workspace bridge with `FREECAD_TEST_PORT`.

### Connection & documents (12)

- `connect`, `get_status`, `get_capabilities`, `resolve_reference`
- `execute_batch` (with `preview=true` for non-mutating preview)
- `create_document`, `open_document`, `save_document`, `close_document`
- `list_objects`, `inspect_object`, `delete_object`

### Sketcher geometry and editing (23)
- `create_sketch`
- `sketch_add_line`, `sketch_add_rectangle`, `sketch_add_circle`
- `sketch_add_arc`, `sketch_add_ellipse`, `sketch_add_bspline`
- `sketch_add_point`, `sketch_add_polygon`, `sketch_add_slot`
- `sketch_add_profile` (fully constrained rectangle, slot, circle, hole grid, bolt circle or polygon; see [docs/SKETCH_PROFILES.md](docs/SKETCH_PROFILES.md))
- `sketch_move_point`, `sketch_set_construction`, `sketch_delete_geometry`
- `sketch_add_external`, `sketch_delete_external`, `sketch_set_attachment`
- `sketch_trim`, `sketch_extend`, `sketch_fillet`, `sketch_copy`, `sketch_mirror`
- `sketch_info`

### Sketcher constraints (24)
- `sketch_constrain_coincident`, `sketch_constrain_tangent`
- `sketch_constrain_perpendicular`, `sketch_constrain_parallel`
- `sketch_constrain_equal`, `sketch_constrain_symmetric`
- `sketch_constrain_horizontal`, `sketch_constrain_vertical`
- `sketch_constrain_lock`, `sketch_constrain_block`
- `sketch_constrain_distance`, `sketch_constrain_distance_x`, `sketch_constrain_distance_y`
- `sketch_constrain_angle`, `sketch_constrain_radius`
- `sketch_constrain_length`, `sketch_constrain_distance_x_between`, `sketch_constrain_distance_y_between`
- `sketch_constrain_angle_to_axis`, `sketch_constrain_diameter`, `sketch_constrain_point_on_object`
- `sketch_set_constraint_value`, `sketch_set_constraint_mode`, `sketch_delete_constraint`

### PartDesign features (25)
- `partdesign_body`, `partdesign_datum`, `partdesign_pad`, `partdesign_pocket`
- `partdesign_revolution`, `partdesign_groove`
- `partdesign_loft`, `partdesign_sweep`
- `partdesign_subtractive_loft`, `partdesign_subtractive_pipe`
- `partdesign_hole` (threads as metadata, or cut for real with `modeled_thread`)
- `partdesign_helix` (spring, worm, helical groove), `partdesign_primitive` (box, cylinder, sphere, cone, torus, prism)
- `partdesign_external_thread`: modelled ISO metric thread on a shaft or stud
- `partdesign_fillet`, `partdesign_chamfer`
- `partdesign_thickness`, `partdesign_draft`
- `partdesign_linear_pattern`, `partdesign_polar_pattern`, `partdesign_mirrored`
- `partdesign_multi_transform`, `partdesign_edit_feature`
- `partdesign_hole_pattern`: holes on a face (single, grid, four corners, bolt circle) in one call
- `partdesign_face_feature`: cut-out, recess or boss on a face in one call
- `partdesign_enclosure`: box with fitting lid (optional screw bosses) in one call, parametric through a VarSet
- `partdesign_screw_connection`: clearance holes with head recess and tap core holes for two parts in one call

Standard and own parts as a library of files: see [docs/PART_LIBRARY.md](docs/PART_LIBRARY.md) (German).

### Part primitives, Boolean & edges (13)
- `part_box`, `part_cylinder` (partial angle 0 < angle <= 360), `part_sphere`, `part_cone`, `part_torus` (dimensions > 0)
- `part_wedge` (Part::Wedge: base and top rectangle, 10 required mm values, top may collapse to a ridge or apex), `part_helix` (wire: pitch, height, radius, cone angle -80..80 deg, left-handed, at most 1000 turns; result gives length and turns), `part_shapestring` (Draft ShapeString lettering as planar faces; font = the one bundled with FreeCAD, or an absolute `.ttf`/`.otf`/`.ttc` path you name, no font search; `part_extrude` turns it into solid letters)
- `boolean_fuse`, `boolean_cut`, `boolean_common` (distinct operands, empty results rejected)
- `part_fillet`, `part_chamfer` (revision-checked edges, parametric)

### Part and surface modeling (16)
- `part_wire`, `part_face`, `part_shell`, `part_solid`
- `part_extrude`, `part_revolve`, `part_loft`, `part_sweep` (`right_corner` = miter, `round` = round corner)
- `part_validate`, `part_section`, `part_split`
- `part_offset_2d`, `part_offset_shape` (3D only `arc`/`intersection`), `part_refine`, `part_sew`, `part_repair`

### Transform (5)
- `set_placement`, `move_object`, `rotate_object` (about the object origin), `scale_object` (0 < factor <= 1e6, about the global origin), `mirror_object` (XY/XZ/YZ)

### Native Assembly (8)

- `assembly_create`, `assembly_add_component`, `assembly_set_grounded`
- `assembly_create_joint`, `assembly_set_joint`, `assembly_set_component_pose`
- `part_surface`: Surface workbench faces (filling, geom_fill with Stretched/Curved/Coons, sections, extend); open faces, failed recomputes leave no feature.
- `part_standard`: screws (ISO 4762, ISO 4017, DIN 7991, ISO 7380-1, ISO 4026), nuts, washers, ball bearings, keys and pins; on a hole edge (`seat`) it picks size and screw length, from built-in nominal dimensions (no third-party files; threads not modelled; compared with public supplier tables, not with the standards)
- `part_weld`: fillet welds as bodies along the corner of two parts, with a seam list (optionally as Spreadsheet)
- `part_surface` also: `blend` (G1/G2 transition surface between two faces) and `untrim`
- `part_regenerate`: rebuild a frame, lettering on a face or a trimmed surface from the current sources, in the same object
- `partdesign_shapebinder`: SubShapeBinder in a Body referencing whole objects or faces/edges/vertices of outside objects (Synchronized/Frozen/Detached).
- MCP prompts `freecad_workflow`, `review_model` and resources `freecad://guide/{workflows,errors,toolsets}` (static guidance, no tools).
- `assembly_inspect`, `assembly_check_collisions`
- `assembly_create_exploded_view`, `assembly_update_exploded_view`: exploded view (radial / along an axis / manual offsets) as a static Part snapshot, usable as TechDraw source (balloons follow the exploded positions); the assembly stays unchanged.

### View & visualization (6)
- `screenshot`, `set_view`, `fit_view`
- `set_visibility`, `set_color`, `set_transparency`

### Export/Import (5)
- `export_step`, `export_stl`, `export_obj`, `import_step`, `import_stl`

### Utilities (4)
- `measure`, `undo`, `redo`, `execute_python`

## Configuration

The addon can be configured via FreeCAD preferences:

- **Port**: default 9875 (changeable in `User parameter:BaseApp/Preferences/Mod/FreecadAIBridge`)
- **Host**: default 127.0.0.1 (local only)
- **AutoStart**: default True

### Several agents at once (one FreeCAD instance per agent)

All agents share the state of the FreeCAD instance they talk to: active document, undo history, selection and jobs, and the
bridge runs requests one after another. Two agents on one instance can therefore switch documents or undo each other's work.
The safe setup is **one FreeCAD instance per agent, each on its own port**:

1. Start each FreeCAD instance with its own port: `FREECAD_MCP_PORT=9875` for the first, `FREECAD_MCP_PORT=9876` for the second
   (set the variable before starting FreeCAD; it overrides the stored Port preference; `FREECAD_MCP_HOST` likewise, loopback only).
   Give each instance a separate profile if the instances are started from the command line (`freecad -u user2.cfg -s system2.cfg`).
2. Start each agent's MCP server with the same variable, e.g. in the `env` block of that agent's MCP configuration
   (`"env": {"FREECAD_MCP_PORT": "9876"}`), then call `connect` without arguments; untouched defaults follow the variable.
3. Documents may even carry the same name in different instances; nothing is shared. An invalid `FREECAD_MCP_PORT` is an error
   rather than a silent fallback. If a port is taken, FreeCAD's console says so and names the variable.

Checked by `tests/stagea1_multi_instance.py` (two instances, two MCP servers, concurrent edits, undo/delete in one instance
leaves the other untouched): FreeCAD 1.1.4 and 26.3.0 on Windows and Linux/WSL2. Sharing one instance between agents remains
possible but is not isolated unless the opt-in document locks below are used.

### Several agents on one FreeCAD instance (opt-in document locks)

If two agents must share one instance (for example one builds while another inspects), start FreeCAD with `FREECAD_MCP_LOCKS=1` and
the MCP servers with `FREECAD_MCP_TOOLSETS=all,coordination` (4 more tools: `claim_document`, `release_document`,
`get_document_locks`, `get_activity_log`; 214 in total). Each MCP server identifies itself with `FREECAD_MCP_AGENT_ID` (1..64 characters of letters, digits,
`.`, `_`, `-`; default: a random `agent-...` ID per server process).

- An agent **claims** a document (`claim_document`, default 15 minutes, at most 4 hours; repeating the call extends it). Everyone may
  still **read** it; every **change** by another agent (single tool, `execute_batch`, `start_batch_job`, undo/redo, save, close, delete)
  fails with `document_locked`. The error carries the owner, `since` and `expires_at` in `diagnostics`, and the model stays unchanged.
- Documents nobody claimed stay writable for everyone, so existing workflows do not start blocking. `create_document`, `open_document`,
  `activate_document` and view changes are always allowed; every modelling tool names its document with `doc_name`, so activating a
  document does not redirect another agent's writes.
- There is no heartbeat: an agent that disappears holds its claim until `expires_at`. Restarting FreeCAD clears all claims. Release
  early with `release_document`.
- Since 2.0.0 every write names its document, so it can always be checked against the claims; a call without one is refused with `document_required`.
- Granularity is the **document**, not objects or bodies (undo, recompute and transactions are per document in FreeCAD). To let two
  agents build one product at the same time, give each part its own document and join them in an Assembly.
- Locks are **advisory protection against accidents, not security**: the agent ID is a label, the bridge has no authentication
  (see Security), and the developer-only `execute` path is not covered. Without `FREECAD_MCP_LOCKS=1`, `claim_document` reports
  `locks_disabled` and nothing is blocked; `get_capabilities` shows `document_locks.enabled`.

**Who changed what (`get_activity_log`):** the bridge keeps the last 500 changing calls in memory (time, agent ID, operation such as `part_ops.make_box`, documents, status `ok`, an error code such as `document_locked`, or `queued` with `job_id` for batch jobs). Reads are not logged, arguments are not stored. Filter with `agent`. Job records (`get_job`) carry `submitted_by`. A refused write shows the requester in `diagnostics.requested_by`. The log is lost on restart; agent IDs are labels, not proof.

Checked by `tests/stagea2_locks.py` (one locked and one plain instance, two MCP servers with different agent IDs: claim, foreign
write/batch/job refused, owner and unclaimed documents writable, release, expiry, `locks_disabled`) and `tests/test_locks.py`
(host: rules, expiry, classification of every bridge operation as read, session or write with `doc_name`).


## Security

- The RPC server enforces a local loopback address and has no authentication. Allow only trusted local clients; do not forward the port.
- **Optional bridge token (`FREECAD_MCP_TOKEN`):** set the same value (16..512 printable characters, no spaces; e.g. `python -c "import secrets; print(secrets.token_urlsafe(24))"`)
  in the environment of FreeCAD **and** of every MCP server (e.g. the `env` block of the client configuration). The bridge then answers every request without
  `Authorization: Bearer <token>` with HTTP 401 before anything is processed (constant-time comparison), `connect` explains the cause, and the token is never written to
  logs, errors or tool results (`get_capabilities` only reports `authentication.token_required`). Unset = unchanged default (no authentication); a set but malformed token
  stops the bridge start and the MCP server with a clear message instead of silently running open. This keeps other local processes and web pages from using the
  port; it is **not** encryption (plain HTTP on loopback) and not protection against a malicious process of the same user, which can read the environment.
  Checked by `tests/stagea3_token.py` and `tests/test_auth.py`.
- Function calls are restricted to public operations defined in the addon. Foreign modules and private helper functions are blocked.
- `execute_python` and the XML-RPC path `execute` are blocked by default
  (`raw_python_disabled`). Only for trusted developers:
  set `FREECAD_MCP_ALLOW_RAW_PYTHON=1` before starting FreeCAD.
  The tool remains registered for API compatibility. The text filter in
  developer mode is **not a sandbox**; code runs with FreeCAD's privileges.
- Opening, saving and exporting may read or overwrite local files. Check paths before calling.
- Optional approval dialogs (off by default): set `FREECAD_MCP_CONFIRM=destructive` before starting FreeCAD to be asked
  in FreeCAD before objects are deleted, unsaved changes are discarded, existing files are overwritten or developer-mode
  code runs; `all` asks before every call that changes a document. Declining returns `approval_denied`, no answer within
  `FREECAD_MCP_CONFIRM_TIMEOUT_SECONDS` (default 20 s, kept below the GUI timeout) returns `approval_timeout`; the model stays
  unchanged. The dialog blocks FreeCAD's GUI executor until answered. This is a safety net for a user who watches
  FreeCAD, not access control; `get_capabilities` reports it under `approval`.

## Known limitations

- FreeCAD must be running. Without a window: `freecad-mcp headless` (see [Running without a window](#running-without-a-window)).
  Pictures and colors need the GUI; on Linux without a desktop the GUI runs on a virtual display
  (`scripts/run_headless_linux.sh <FreeCAD AppRun|freecad> [port] [--smoke]`).
- Topological naming problem: edge/face names may change after a recompute
- Thread safety is ensured by the queue pattern (no direct access)
- FEM covers static (optionally large deflection), natural frequency, linear buckling and stationary heat with thermal stress (opt-in toolset `fem`); plasticity only for loading (own yield curve), transient only for heat, bonded parts only as touching solids with an ideal joint; no contact or dynamics; result pictures only for static and thermomech analyses
- Assembly requires FreeCAD 1.1. Exact DoF are only reported for a fully
  connected, acyclic joint tree with exactly one grounding.
  Motion is discrete, collision is static; no dynamics or safety guarantee.
- PartDesign Loft/Sweep produce solids; `solid=False` is explicitly rejected.
- New Part forming/offset/repair tools produce static shape derivations with `SourceNames`; later source changes do not recompute them parametrically.
- Part repair is limited to explicit tolerances up to 1 mm and is not a universal healing guarantee; sewing in FreeCAD 1.1 only closes demonstrably coincident faces.
- Pipe supports constant profiles as well as Standard/Frenet and transformed/right/round; no variable multi-profile pipes.
- `partdesign_draft` requires `plane_name`, such as `Pad.Face6` or the name of a datum plane.
- Patterns accept origin or datum axes/planes; MultiTransform is limited to Linear/Polar/Mirrored.
- RPC modeling operations in existing documents support Undo/Redo and rollback on errors. Free Python scripts must manage their own transactions.
- On timeouts, jobs that have not started yet are discarded. CAD computations already running may continue; check the document state before retrying.
- Default export: visible end results, no hidden intermediate features or duplicate body tips. `obj_names=[]` is an empty selection and results in an error.
- `screenshot` returns native MCP image content. `set_placement(rx, ry, rz)` uses X/Y/Z angles, applied in that order.

## Tests and test bench

Verified with FreeCAD 1.1 on Windows. Findings, changes and limits are in the [audit report](docs/AUDIT.md).

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

For isolated live tests, open an additional FreeCAD instance with [tests/start_bridge.FCMacro](tests/start_bridge.FCMacro). It loads the addon directly from the workspace and listens on port **9876**. Then:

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

## Using Gemini (Gemini CLI and Antigravity)

The server is an ordinary stdio MCP server and can be entered into Google's command-line agents. According to Google,
Gemini CLI was replaced by **Antigravity CLI** (`agy`) for unpaid and Google One accounts on June 18, 2026; both are
covered here. The details follow Google's documentation (as of December 2026). **The server has not been tested with
Gemini itself yet.**

First install as described above (host, addon, `freecad-mcp doctor`) and start FreeCAD.

### Antigravity (CLI, IDE, app)

```powershell
agy mcp add freecad -- freecad-mcp
```

Or by hand in `~/.gemini/config/mcp_config.json` (`~` = your user folder), or for a single project in
`.agents/mcp_config.json`:

```json
{
  "mcpServers": {
    "freecad": {
      "command": "freecad-mcp",
      "env": { "FREECAD_MCP_TOOLSETS": "basic" }
    }
  }
}
```

Check with `agy mcp list`, or `/mcp` inside the CLI.

### Gemini CLI

```powershell
gemini mcp add -s user freecad freecad-mcp
```

Without `-s user` the entry applies to the current project only. By hand, the same block as above goes into
`~/.gemini/settings.json` (project: `.gemini/settings.json`). Check with `gemini mcp list` or `/mcp`. If a stdio server
shows "Disconnected", trust the folder with `gemini trust`.

### Notes

- If the client cannot find `freecad-mcp`, use the full path as `command`; `freecad-mcp print-config` prints it.
- The full tool list is large. `basic` (as in the example) or `search` save context, see
  [smaller tool list](#recommended-a-smaller-tool-list-with-basic). Drop the `env` block to get all tools.
- `"trust": true` (Gemini CLI) switches off all confirmations, including for deleting and overwriting. Better leave it out.
- [HTTP](#http-instead-of-stdio) works too: Antigravity takes the address in `serverUrl`, Gemini CLI in `httpUrl` (there
  `url` means the older SSE), both with `"headers": { "Authorization": "Bearer <token>" }`.
- The Gemini web and mobile app is not covered here.

## Using GitHub Copilot

The project can also be used directly with **GitHub Copilot** (VS Code). `.vscode/mcp.json` is already included in the repo and registers the FreeCAD MCP server automatically.

### Prerequisites

- VS Code with the **GitHub Copilot** extension (≥ v1.99) or **GitHub Copilot Chat**
- MCP support is built into VS Code from version 1.99 (Agent Mode)

### Setup

1. Open the repo in VS Code
2. Activate the virtualenv and run `pip install -e .` (see [Installation](#installation))
3. Start FreeCAD (addon must be loaded, RPC server on port 9875)
4. In VS Code open **Copilot Chat** and switch to **Agent Mode** (dropdown at the top of the chat window → "Agent")
5. The FreeCAD tools appear automatically — just get started:

```
@workspace Create a cylinder in FreeCAD with a diameter of 30mm and a height of 50mm
```

> **Note:** `mcp.json` sets `PYTHONPATH` automatically to `${workspaceFolder}/src`; no manual entry is needed.

## Comparison with other CAD MCP servers

This overview is **for orientation only** and is not meant to make any project look worse. The projects have different goals and strengths, and each of them is good work. As of 2026-12-31 (our state on `main`; the released version is 2.8.0 with 229 tools). We compiled it ourselves; what it says about others mostly comes from their documentation, not from our own tests, and may be outdated or wrong. Corrections are welcome as an [issue](https://github.com/JakobThiessen/FreeCad_MCP_Server/issues).

"Other FreeCAD" is what at least one other FreeCAD server can do. SolidWorks means community servers. Product names belong to their owners; there is no affiliation with the vendors named.

<details>
<summary>Show the tables</summary>

✅ available (for others: as the project states) · ◐ partly · – not found · **S** through your own script · **?** not confirmed · **cloud beta**: Autodesk's cloud server in public beta

### How the AI works

| Feature | This project | Other FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Structured CAD tools | ✅ 233 | ✅ 2–283 | ✅ core tools + catalogue | ✅ cloud beta; local proxy + script | ✅ 72–228 |
| Tool search instead of all tools | ◐ opt-in | ◐ freecad-ai, AnkusDrive | ✅ | ✅ | ✅ |
| Batch with rollback and checks | ✅ | ◐ freecad-ai, spkane | ✅ | – | ◐ rollback per feature |
| Volume change per step | ✅ | ◐ spkane | ✅ | S | ✅ |
| Checkpoints | ✅ | ✅ blwfish | ✅ | ? | – |
| User selection is passed on | ◐ opt-in | ✅ freecad-ai | ✅ | S | ◐ |
| Usable without free code | ✅ default | ✅ AnkusDrive | ✅ | ✅ cloud beta | ✅ |
| Free scripting | ◐ developer mode | ✅ | ✅ | ✅ | ✅ VBA |
| Screenshots | ✅ | ✅ | ✅ | ✅ | ✅ |
| Chat inside the CAD | – | ✅ freecad-ai | ✅ | ✅ Autodesk Assistant | – |
| HTTP transport | ✅ local, token | ✅ | ✅ local, token | ✅ | ✅ local, token |
| Without a window (local) | ◐ no images or colours | ✅ AnkusDrive | ✅ | – | ◐ hidden window |
| In the cloud, no installation | – | – | ◐ browser app | ✅ Beta | – |
| Several instances | ✅ | ✅ blwfish | ✅ | ✅ | ◐ |
| Token, approvals, locks | ✅ | ✅ spkane | ✅ | ◐ Autodesk sign-in (cloud) | ✅ |
| Docker | – | ✅ neka-nat, spkane | ◐ web app only | – | – |
| Skills for the AI | ✅ 19 (from the next release) | ✅ freecad-ai | ✅ 6 | ◐ Assistant skills | ✅ |

### Modelling

| Feature | This project | Other FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Constrained sketches | ✅ | ✅ | ✅ | ✅ cloud beta | ✅ |
| Extrude, revolve, pattern, hole | ✅ | ✅ | ✅ | ✅ cloud beta | ✅ |
| Loft, sweep | ✅ | ✅ | ✅ | S | ✅ |
| Parametrics | ✅ spreadsheet, variables, study, configurations (from the next release) | ✅ | ✅ | S | ✅ equations, configurations |
| Variable fillet | ✅ | – | ✅ also G2 | S | ✅ |
| Rib, dome, press-pull | ✅ | ◐ rib | ✅ | S | ✅ |
| Screw boss, snap hook | ✅ | ◐ freecad-ai | ✅ | S screw boss | – |
| Text/engraving on faces | ✅ editable on flat/cylindrical faces (from the next release) | ✅ | ✅ | S | ✅ |
| Surfaces: fill, blend, trim | ◐ up to G2 | ◐ basics | ✅ up to G4, freeform | S | ◐ |
| Freeform from points / guide curves | ✅ incl. curve networks (from the next release) | – | ✅ Forms | S | ✅ |
| Sheet metal | ◐ needs add-on | ✅ AnkusDrive | ✅ | S | ✅ |
| Welds | ◐ fillet weld + list | – | ✅ | ? | ✅ |
| Frames with cut list | ✅ | – | ◐ no cut list yet | ◐ preview | ✅ |
| Standard parts | ◐ 12 kinds, size and length from the hole; not checked against the standards | ✅ parts library: neka-nat, spkane | ✅ | ◐ fastener library | ✅ soheil |

### Assembly and drawing

| Feature | This project | Other FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Joints, gears, belts | ✅ | ✅ blwfish | ✅ also cams | ✅ cloud beta | ◐ no belts |
| Motion, collision, animation | ◐ steps, GIF | ◐ | ✅ studies | S | ◐ studies, collision |
| Exploded view, BOM | ✅ | ◐ BOM | ✅ | S | ✅ |
| Views, section, detail, dimensions | ✅ | ◐ | ✅ | ◐ | ✅ |
| Chain/ordinate dimensions | ✅ | – | ✅ | S | ◐ |
| GD&T, weld symbols | ✅ fixed symbols | ◐ GD&T | ◐ weld data on the model | S | ✅ |
| Drawing check "what is missing" | ✅ partly heuristic | ✅ AnkusDrive | ✅ | – | ◐ |

### Manufacturing, simulation, exchange

| Feature | This project | Other FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| CAM and G-code | ✅ 2.5D + surface | ✅ spkane, blwfish | – | ✅ cloud beta | ✅ |
| CAM material removal simulation | ◐ height field | ◐ spkane | – | ? | ◐ |
| FEM static, modal, buckling, thermal | ✅ | ✅ | – | ? | ✅ |
| FEM contact | ◐ flat faces | ✅ AnkusDrive | – | ? | ✅ |
| BIM / IFC | ✅ | ✅ sergiudanstan | – | – (Revit has its own server) | – |
| Mesh editing, Draft | ✅ | ✅ | ◐ meshes | S | – |
| STEP, STL, 3MF, DXF | ✅ | ◐ | ✅ | ✅ | ✅ |
| URDF (robotics) | ✅ | – | ✅ | ? | ✅ |
| USD, Rhino, point cloud, Gerber | ◐ USD export, Rhino meshes, point clouds, Gerber outline (from the next release) | – | ✅ | S USD | – |
| Rendering | – glTF for Blender | ✅ AnkusDrive | ✅ | S | ◐ |

Sources: [neka-nat](https://github.com/neka-nat/freecad-mcp), [spkane](https://github.com/spkane/freecad-addon-robust-mcp-server), [blwfish](https://github.com/blwfish/freecad-mcp), [freecad-ai](https://github.com/ghbalf/freecad-ai), [bonninr](https://github.com/bonninr/freecad_mcp), [contextform](https://github.com/contextform/freecad-mcp), [SolidCraft](https://github.com/tangency-labs/solidcraft), [Autodesk Fusion MCP](https://help.autodesk.com/view/ADSKMCP/ENU/), [soheil](https://github.com/soheil-mp/solidworks-mcp), [rockandsalt](https://github.com/rockandsalt/solidworks_mcp), [Eduardof0nt](https://github.com/Eduardof0nt/Solidworks-MCP-Server), [AnkusDrive](https://github.com/gchen19/AnkusDrive), [sergiudanstan](https://github.com/sergiudanstan/freecad-mcp), [andrewbartels1](https://github.com/andrewbartels1/SolidworksMCP-python), [hjbaard](https://github.com/hjbaard/SolidWorks-MCP), [wzyn20051216](https://github.com/wzyn20051216/solidworks-automation-skill), [rdolan5](https://github.com/rdolan5/solidworks-mcp-2), [yunylll](https://github.com/yunylll/solidworks-urdf-tool), [Haitang47](https://github.com/Haitang47/sw-ai-toolkit)

</details>

## Contributors

- **Caleb C Simmons** ([@calebcsimmons](https://github.com/calebcsimmons)): idea, input validation and starting structure of `add_properties`, `create_bom` and `export_bom` (pull request 3, re-implemented and extended in release 1.3.0).

## License

MIT License — Copyright (c) 2026 JakobThiessen

See [LICENSE](LICENSE) for the full license text.

## Open items and roadmap

Stages 1-12, BIM (14), FEM linear static (15) and CAM milling (13) are done; progress per step is in [CHANGELOG.md](CHANGELOG.md),
rules and history in [AGENTS.md](AGENTS.md) and [memory.md](memory.md).

### Known gaps in the implemented scope

- Exchange: per-face/link override colors are untested; external link identity, parametrics, constraints and joints are lost;
  STL/OBJ carry no unit, material, color or structure; DXF/SVG without splines, CSS, text, images and 3D.
- Part 3D offset `tangent`, Sketcher trim against axes/ellipses and arbitrary spline editing are not supported.
- Assembly joint limits are stored but not enforced by the solver; motion is discrete, collision checks are static.
- Meshes that are non-manifold, invalid or self-intersecting cannot be repaired. Part derivations are static.
- Jobs are process-local; running CAD computations cannot be cancelled.
