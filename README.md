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
  <a href="#linux-and-running-without-a-window"><img src="https://img.shields.io/badge/Linux-tested%20(WSL2%20%2F%20Ubuntu%2024.04)-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux"></a>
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

**In development (not released):** opt-in toolsets for gears, shafts, springs, valves, motors, woodwork, building, steelwork, 3D printing and laser cutting, 32 skills; see [docs/WORKSHOP.md](docs/WORKSHOP.md).

**Status:** Version 2.10.1 (Bridge API 1.0.0), reference runtime FreeCAD 1.1.4; FreeCAD 26.3.0 is also verified (Windows and Linux/WSL2). New in 2.10.0: blend, trim and lettering on freeform faces, press brake collision check, motion through the Assembly solver, extended drawing check and GD&T, face colours are kept, cancelling between steps, 29 skills (233 default tools; see [release notes](docs/releases/RELEASE_2.10.0.md)).
Details: [CHANGELOG.md](CHANGELOG.md), [docs/CONTRACTS.md](docs/CONTRACTS.md), [docs/archive/COVERAGE.md](docs/archive/COVERAGE.md), [memory.md](memory.md); remaining limits: [Open items](#known-limitations).

Upgrading from 1.x: the result format changed in 2.0, see [release notes 2.0.0](docs/releases/RELEASE_2.0.0.md).

## FreeCAD versions

**FreeCAD 26.3.0 (final release 2026-12-03) is verified as well, since 1.2.0:** with 2.2.0 the parallel Stage 12 run passes 66/66 and the native suite 145/145 on both 26.3.0 and 1.1.4, on Windows and on Linux (WSL2); BIM/FEM/CAM gates and contracts pass on both. Patch releases such as 26.3.1 are not covered until they are tested. 1.1.4 stays the reference runtime (see [Linux](#linux-and-running-without-a-window)).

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

## Linux and running without a window

Tested with the FreeCAD AppImage under Ubuntu 24.04 in WSL2; a native Linux machine, Flatpak and macOS are **not** tested.
Without a window, `freecad-mcp headless` runs the bridge in `freecadcmd` (no pictures or colours). Details: [docs/LINUX.md](docs/LINUX.md).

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
timeout, GUI process loss) is reproducible with `.venv\Scripts\python.exe -B tests\live_addon_operations.py` (TEMP only,
own GUI processes). No automatic installation. Update: close FreeCAD, replace the addon folder
(delete the old copy, copy the new one), update the host with `pip install --upgrade`, restart FreeCAD and the MCP client.
### Letting the assistant check its work

`capture_view` returns pictures the assistant can look at: any viewing direction, a section with coloured cut faces (`section`), single objects
(`objects`) and a TechDraw page with frame and title block (`page_name`). Ask for it, for example: "show me a section through the middle".

### Smaller tool list

All default tools are loaded. With `FREECAD_MCP_TOOLSETS=basic` the assistant gets 45 tools for ordinary parts, with `search` it
finds the rest on demand; `bim`, `fem`, `cam`, `sheetmetal`, `gear`, `procurement` and `coordination` are opt-in. See [docs/TOOLSETS.md](docs/TOOLSETS.md).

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

- `install-addon` writes to `%APPDATA%\FreeCAD\v1-1\Mod\FreecadAIBridge` (Windows, FreeCAD 1.1); on Linux it uses `~/.local/share/FreeCAD/v1-1/Mod/FreecadAIBridge` if exactly one existing FreeCAD `v1-1` folder is found (verified with the AppImage, see [Linux](#linux-and-running-without-a-window); macOS paths are unverified), otherwise pass `--target`. Use `--target <Mod folder>` for another location, `--dry-run` to preview, `--force` to reinstall an identical copy or replace a foreign folder. An existing copy is replaced; the SHA-256 of the old and new addon is reported and the copy is verified. It warns if FreeCAD is running; restart FreeCAD afterwards.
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

Every tool with a short description, grouped by toolset: [docs/TOOLS.md](docs/TOOLS.md). How the tools behave, their limits and
errors: [docs/CONTRACTS.md](docs/CONTRACTS.md).

## Configuration

The addon can be configured via FreeCAD preferences:

- **Port**: default 9875 (changeable in `User parameter:BaseApp/Preferences/Mod/FreecadAIBridge`)
- **Host**: default 127.0.0.1 (local only)
- **AutoStart**: default True

### Several agents

Use one FreeCAD instance per agent, each on its own port (`FREECAD_MCP_PORT`). Sharing one instance works with opt-in
document locks. See [docs/MULTI_AGENT.md](docs/MULTI_AGENT.md).

## Security

- The RPC server enforces a local loopback address and has no authentication. Allow only trusted local clients; do not forward the port.
- **Optional bridge token (`FREECAD_MCP_TOKEN`):** set the same value (16..512 printable characters, no spaces; e.g. `python -c "import secrets; print(secrets.token_urlsafe(24))"`)
  in the environment of FreeCAD **and** of every MCP server (e.g. the `env` block of the client configuration). The bridge then answers every request without
  `Authorization: Bearer <token>` with HTTP 401 before anything is processed (constant-time comparison), `connect` explains the cause, and the token is never written to
  logs, errors or tool results (`get_capabilities` only reports `authentication.token_required`). Unset = unchanged default (no authentication); a set but malformed token
  stops the bridge start and the MCP server with a clear message instead of silently running open. This keeps other local processes and web pages from using the
  port; it is **not** encryption (plain HTTP on loopback) and not protection against a malicious process of the same user, which can read the environment.
  Checked by `tests/live_agents_token.py` and `tests/test_auth.py`.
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

- FreeCAD must be running. Without a window: `freecad-mcp headless` (see [Running without a window](#linux-and-running-without-a-window)).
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

- Exchange: per-face/link override colors are untested; external link identity, parametrics, constraints and joints are lost;
  STL/OBJ carry no unit, material, color or structure; DXF/SVG without splines, CSS, text, images and 3D.
- Part 3D offset `tangent`, Sketcher trim against axes/ellipses and arbitrary spline editing are not supported.
- Assembly joint limits are stored but not enforced by the solver; motion is discrete, collision checks are static.
- Meshes that are non-manifold, invalid or self-intersecting cannot be repaired. Part derivations are static.
- Jobs are local to the process; a single CAD kernel operation cannot be cancelled.

## Tests

Host tests need no FreeCAD: `python -m unittest discover -s tests -p "test_*.py"`. Everything else: [tests/README.md](tests/README.md).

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
  [smaller tool list](docs/TOOLSETS.md). Drop the `env` block to get all tools.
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

This overview is **for orientation only** and is not meant to make any project look worse. The projects have different goals and strengths, and each of them is good work. As of 2027-01-01 (our state: version 2.10.0 with 233 tools). We compiled it ourselves; what it says about others mostly comes from their documentation, not from our own tests, and may be outdated or wrong. Corrections are welcome as an [issue](https://github.com/JakobThiessen/FreeCad_MCP_Server/issues).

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
| Skills for the AI | ✅ 32 | ✅ freecad-ai | ✅ 6 | ◐ Assistant skills | ✅ |

### Modelling

| Feature | This project | Other FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Constrained sketches | ✅ | ✅ | ✅ | ✅ cloud beta | ✅ |
| Extrude, revolve, pattern, hole | ✅ | ✅ | ✅ | ✅ cloud beta | ✅ |
| Loft, sweep | ✅ | ✅ | ✅ | S | ✅ |
| Parametrics | ✅ spreadsheet, variables, study, configurations | ✅ | ✅ | S | ✅ equations, configurations |
| Variable fillet | ✅ | – | ✅ also G2 | S | ✅ |
| Rib, dome, press-pull | ✅ | ◐ rib | ✅ | S | ✅ |
| Screw boss, snap hook | ✅ | ◐ freecad-ai | ✅ | S screw boss | – |
| Text/engraving on faces | ✅ editable on flat/cylindrical faces; freeform faces rebuilt on request | ✅ | ✅ | S | ✅ |
| Surfaces: fill, blend, trim | ◐ up to G2; closed-edge blend, projected and two-sided trim | ◐ basics | ✅ up to G4, freeform | S | ◐ |
| Freeform from points / guide curves | ✅ incl. curve networks | – | ✅ Forms | S | ✅ |
| Sheet metal | ◐ needs add-on; press collision check for parallel bends | ✅ AnkusDrive | ✅ | S | ✅ |
| Welds | ◐ fillet weld + list | – | ✅ | ? | ✅ |
| Frames with cut list | ✅ | – | ◐ no cut list yet | ◐ preview | ✅ |
| Standard parts | ◐ 12 kinds, size and length from the hole; not checked against the standards | ✅ parts library: neka-nat, spkane | ✅ | ◐ fastener library | ✅ soheil |

### Assembly and drawing

| Feature | This project | Other FreeCAD | SolidCraft | Fusion (Autodesk) | SolidWorks |
|---|---|---|---|---|---|
| Joints, gears, belts | ✅ | ✅ blwfish | ✅ also cams | ✅ cloud beta | ◐ no belts |
| Motion, collision, animation | ◐ steps or Assembly solver for linkages, clearance, trace, GIF | ◐ | ✅ studies | S | ◐ studies, collision |
| Exploded view, BOM | ✅ | ◐ BOM | ✅ | S | ✅ |
| Views, section, detail, dimensions | ✅ | ◐ | ✅ | ◐ | ✅ |
| Chain/ordinate dimensions | ✅ | – | ✅ | S | ◐ |
| GD&T, weld symbols | ✅ symbols follow the view, material conditions, surface finish | ◐ GD&T | ◐ weld data on the model | S | ✅ |
| Drawing check "what is missing" | ✅ also hole positions, duplicate sizes, text overlap; partly heuristic | ✅ AnkusDrive | ✅ | – | ◐ |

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
| USD, Rhino, point cloud, Gerber | ◐ USD export, Rhino meshes, point clouds, Gerber outline | – | ✅ | S USD | – |
| Rendering | – glTF for Blender | ✅ AnkusDrive | ✅ | S | ◐ |

Sources: [neka-nat](https://github.com/neka-nat/freecad-mcp), [spkane](https://github.com/spkane/freecad-addon-robust-mcp-server), [blwfish](https://github.com/blwfish/freecad-mcp), [freecad-ai](https://github.com/ghbalf/freecad-ai), [bonninr](https://github.com/bonninr/freecad_mcp), [contextform](https://github.com/contextform/freecad-mcp), [SolidCraft](https://github.com/tangency-labs/solidcraft), [Autodesk Fusion MCP](https://help.autodesk.com/view/ADSKMCP/ENU/), [soheil](https://github.com/soheil-mp/solidworks-mcp), [rockandsalt](https://github.com/rockandsalt/solidworks_mcp), [Eduardof0nt](https://github.com/Eduardof0nt/Solidworks-MCP-Server), [AnkusDrive](https://github.com/gchen19/AnkusDrive), [sergiudanstan](https://github.com/sergiudanstan/freecad-mcp), [andrewbartels1](https://github.com/andrewbartels1/SolidworksMCP-python), [hjbaard](https://github.com/hjbaard/SolidWorks-MCP), [wzyn20051216](https://github.com/wzyn20051216/solidworks-automation-skill), [rdolan5](https://github.com/rdolan5/solidworks-mcp-2), [yunylll](https://github.com/yunylll/solidworks-urdf-tool), [Haitang47](https://github.com/Haitang47/sw-ai-toolkit)

</details>

## Contributors

- **Caleb C Simmons** ([@calebcsimmons](https://github.com/calebcsimmons)): idea, input validation and starting structure of `add_properties`, `create_bom` and `export_bom` (pull request 3, re-implemented and extended in release 1.3.0).

## License

MIT License — Copyright (c) 2026 JakobThiessen

See [LICENSE](LICENSE) for the full license text.
