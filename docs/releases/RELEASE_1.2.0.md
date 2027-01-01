# FreeCAD MCP Server v1.2.0

Windows release. **FreeCAD 26.3.0 is now verified in addition to 1.1.4** (reference runtime stays 1.1.4). Bridge API
0.11.0 is unchanged; there is no contract change and no migration. 194 default tools (BIM/FEM remain opt-in toolsets),
MCP SDK `mcp[cli]>=2.3.0,<3`.

## Highlights

- FreeCAD 26.3.0 (Python 3.13, OCCT 8) works with all acceptance gates; 1.1.4 behaviour is unchanged.
- Fixes for 26.3 behaviour changes: revolution side types, sketch solver bookkeeping, fillet corner points, Gmsh call
  signature, Arch level moves, TechDraw PDF export and section views, joint subelement validation, NaviCube in screenshots.
- `get_capabilities` lists `26.3.0` in the tested versions of Draft, Mesh, exchange, TechDraw and BIM.

## Verification (Windows 11)

| Runtime | Check | Result |
|---|---|---|
| FreeCAD 26.3.0 | `--stage12-only` (real MCP transport, raw Python off) | **50/50** |
| FreeCAD 1.1.4 | `--stage12-only` | **50/50** |
| FreeCAD 26.3.0 / 1.1.4 | native suite | **95/95** each |
| FreeCAD 26.3.0 | `--contracts-only`, `--stage10b-only`, BIM gate, FEM gates 15a-15d | all passed |
| Host | unit tests | 87/87 |

## Known limits

- **Linux is not verified for 1.2.0 / 26.3.** Linux was last tested for 1.1.2 (Ubuntu 24.04 under WSL2, FreeCAD 1.1.4).
  A native Linux machine, Flatpak and macOS are not tested.
- FEM (linear static only) and BIM are opt-in toolsets (`FREECAD_MCP_TOOLSETS=all,bim,fem`); CAM is not activated.
  Valid CAD geometry is no statement about strength or manufacturability.
- Run acceptance tests with an unlocked Windows session; do not touch the FreeCAD window while they run.

## Install / update

```bash
pipx install ./freecad_mcp_server-1.2.0-py3-none-any.whl
freecad-mcp install-addon                  # close FreeCAD first; then restart FreeCAD and the MCP client
freecad-mcp doctor
```

Host and addon must be updated together. Verify the downloads with `SHA256SUMS.txt`.

## Assets

- `freecad_mcp_server-1.2.0-py3-none-any.whl`
- `freecad_mcp_server-1.2.0.tar.gz`
- `SHA256SUMS.txt`

---

## Kurzfassung (Deutsch)

Windows-Release. **FreeCAD 26.3.0 ist zusaetzlich zu 1.1.4 geprueft** (Referenzlaufzeit bleibt 1.1.4); Bridge-API 0.11.0
unveraendert, keine Migration. Stage 12 (50/50) und native Suite (95/95) bestehen auf beiden Laufzeiten, dazu auf 26.3.0
Vertrags-, 10b-, BIM- und FEM-Gates. **Linux ist fuer 1.2.0 noch nicht geprueft** (zuletzt 1.1.2 unter WSL2).
