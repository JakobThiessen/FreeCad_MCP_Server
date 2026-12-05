# FreeCAD MCP Server v1.2.1

Windows and Linux release (Linux verified under WSL2). **FreeCAD 26.3.0 is now verified in addition to 1.1.4** (reference runtime stays 1.1.4). Bridge API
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
| Linux (WSL2, Ubuntu 24.04, mcp 2.3.0), FreeCAD 26.3.0 AppImage | `--stage12-only` | **50/50** |
| Linux (WSL2), FreeCAD 1.1.4 AppImage | `--stage12-only` | **50/50** |
| Linux (WSL2), FreeCAD 26.3.0 and 1.1.4 | BIM gate (14a), FEM gates (15a-15d) | all passed |
| Linux (WSL2), FreeCAD 26.3.0 and 1.1.4 | `stage12c_operations.py` (install/update, process loss, timeout) | 3/3 phases each |
| Linux (WSL2), FreeCAD 26.3.0 and 1.1.4 | native suite | **95/95** each |
| Windows, FreeCAD 1.1.4 | BIM gate (14a), FEM gates (15a-15d) | all passed |

## Known limits

- Linux was tested only under WSL2 with the AppImages (1.1.4 and 26.3.0), `--stage12-only` 50/50 each. On the first 26.3 Linux run one
  gate (A1, redo state) failed; the gate alone and a full rerun passed (known sporadic issue, cause still unexplained).
  A native Linux machine, Flatpak and macOS are not tested; all Linux checks listed above were rerun for 1.2.x.
- Version 1.2.1 has the same code as 1.2.0 (tag v1.2.0 stays); it adds the Linux verification.
- FEM (linear static only) and BIM are opt-in toolsets (`FREECAD_MCP_TOOLSETS=all,bim,fem`); CAM is not activated.
  Valid CAD geometry is no statement about strength or manufacturability.
- Run acceptance tests with an unlocked Windows session; do not touch the FreeCAD window while they run.

## Install / update

```bash
pipx install ./freecad_mcp_server-1.2.1-py3-none-any.whl
freecad-mcp install-addon                  # close FreeCAD first; then restart FreeCAD and the MCP client
freecad-mcp doctor
```

Host and addon must be updated together. Verify the downloads with `SHA256SUMS.txt`.

## Linux

The same wheel/sdist runs on Linux (`py3-none-any`); there is no separate Linux download. Verified under WSL2
(Ubuntu 24.04, Python 3.12, `mcp` 2.3.0) with the FreeCAD **1.1.4** and **26.3.0** AppImages: `--stage12-only` passes 50/50 on both.

```bash
# AppImage without FUSE: extract once, then start the GUI once so that ~/.local/share/FreeCAD/v1-1 exists
./FreeCAD_<version>-Linux-x86_64.AppImage --appimage-extract
./squashfs-root/AppRun &

pipx install ./freecad_mcp_server-1.2.1-py3-none-any.whl
freecad-mcp install-addon          # finds ~/.local/share/FreeCAD/v1-1/Mod; otherwise pass --target
freecad-mcp doctor
```

- No display (server, CI): run FreeCAD on a virtual display, e.g. `Xvfb :99 -screen 0 1280x1024x24 +extension GLX &` and
  `DISPLAY=:99 LIBGL_ALWAYS_SOFTWARE=1 ./squashfs-root/AppRun`. Qt `offscreen` does not work (no OpenGL, no screenshots).
- Start every acceptance run on a fresh FreeCAD GUI and do not touch its window while it runs. The very first start of the
  26.3 AppImage can take longer than a minute.
- BIM and FEM (opt-in toolsets) pass their gates on Linux with both runtimes (CalculiX and Gmsh come with the AppImage).
- Not tested on Linux for 1.2.x: native Linux machine, Flatpak, macOS.
  Details: [README, section Linux](https://github.com/JakobThiessen/FreeCad_MCP_Server#linux).

## Assets

- `freecad_mcp_server-1.2.1-py3-none-any.whl`
- `freecad_mcp_server-1.2.1.tar.gz`
- `SHA256SUMS.txt`

---

## Kurzfassung (Deutsch)

Windows- und Linux-Release. **FreeCAD 26.3.0 ist zusaetzlich zu 1.1.4 geprueft** (Referenzlaufzeit bleibt 1.1.4); Bridge-API 0.11.0
unveraendert, keine Migration. Stage 12 (50/50) und native Suite (95/95) bestehen auf beiden Laufzeiten, dazu auf 26.3.0
Vertrags-, 10b-, BIM- und FEM-Gates. **Linux (WSL2) ist jetzt geprueft:** Stage 12 50/50 auf FreeCAD 1.1.4 und 26.3.0. Version 1.2.1 = Code von 1.2.0 plus Linux-Nachweis.
