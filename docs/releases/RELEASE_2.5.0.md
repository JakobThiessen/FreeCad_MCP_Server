# FreeCAD MCP Server v2.5.0

Release on top of 2.4.0. **226 default tools** (227 before: `execute_python` is listed only in developer mode), Bridge API **1.0.0** (unchanged).
Update host package and addon together, then restart FreeCAD and the MCP client.

## Changed behaviour (please read)

- A call with an argument the tool does not have now fails with `invalid_arguments` (with a "did you mean" hint); before, the
  argument was silently dropped.
- `set_placement` keeps the values you leave out.
- `execute_python` is listed only when the MCP server has `FREECAD_MCP_ALLOW_RAW_PYTHON=1`.
- A yield curve in a transient FEM analysis is refused (`unsupported_feature`).

## New

- **Checked modelling:** `execute_batch` with `dry_run`, `expect` (volume, size, solids) and `capture`; `lint_document` reports
  overlapping solids, floating parts and drawing problems.
- **Design:** closed gables, window sill boards, colour per face, pictures with perspective or several views, four skills also
  available as MCP prompts.
- **Search mode** (`FREECAD_MCP_TOOLSETS=search`): 60 listed tools, everything else through `find_tools` / `call_tool`.
- **Assemblies:** gear, belt, rack and screw joints; collision check along a motion.
- **Drawings and exchange:** DXF drawing export, centre lines, glTF export, parts from FCStd library files.
- **Setup:** `freecad-mcp setup <client>`, `package.xml` for the FreeCAD Addon Manager, `server.json` for the MCP registry
  (not submitted yet).

## Fixed

- New CAM toolpaths and dressups now show in the FreeCAD window at once.
- Long FEM result queries no longer end in `execution_timeout` after 30 s.

## Verification

Release checks on 2026-12-29:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 23 opt-in, headless and multi-agent gates | 23/23 each (`stage12c` run separately) | 23/23 each (3 runs repeated) |
| Native integration suite | 152/152 each | 152/152 each |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

Host tests and Ruff (Windows) pass. In the Linux run three gates failed on 26.3.0 (refused connections, one 30 s timeout) and passed
when run one after another. The mouse gate `stagec7d_mouse` passed on Windows with 1.1.4 (both dialog
answers clicked by the assistant through screen control).

## Known limits

- Gear, belt, rack and screw joints are stored as native joints; solving a set pose does not move the coupled part.
- The motion check looks at discrete steps only.
- Search mode: whether a model finds the right tool as reliably as with the full list has not been measured.
- Contact in FEM, CAM material removal simulation and an HTTP transport are not part of this release.
- FEM results are solver observations, not a strength approval. G-code is not machine-checked. No test on a real machine.
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../../CHANGELOG.md).
