# Linux and running without a window

**English** | [Deutsch](LINUX.de.md)


**Status:** tested on Ubuntu 24.04 under WSL2 with the FreeCAD 1.1.4 and 26.3.0 AppImages (Python 3.12, `mcp` 2.3.0); `--stage12-only` 50/50 on both with version 1.2.0/1.2.1 (2026-12-05). Windows stays the reference platform; a native Linux machine, Flatpak, distribution packages and macOS were **not** tested.

| Check on Linux | Result |
|---|---|
| `--stage12-only` (all 50 gates, normal mode, real MCP transport) | passed (1 h 02 min) |
| `live_addon_operations.py` (install/update, process loss, timeout) | passed (3 phases) |
| `--stage10a-render` (PDF/SVG render checks) | passed |
| Headless on a virtual display (Xvfb): contracts, 4a, 6, 9, 10a-render, 11a, 11bc | passed |
| `freecad-mcp doctor`, `install-addon` (default path found), host tests | passed (78/78) |
| BIM gate (14a) and FEM gates (15a-15d), FreeCAD 26.3.0 and 1.1.4 (2026-12-05) | passed |
| `live_addon_operations.py`, FreeCAD 26.3.0 and 1.1.4 (2026-12-05) | passed (3 phases each) |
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
- **Tests on Linux:** `pip install pymupdf==1.28.2` (TechDraw render gate). `live_addon_operations.py` needs `FREECAD_TEST_EXE` (e.g. `squashfs-root/AppRun`) and `FREECAD_12C_OLD_PYTHON` (a venv with `mcp[cli]==1.30.0` for the old reference host) and must not run as root. Start every `--stage12-only` run on a fresh FreeCAD GUI and do not touch its window while the tests run.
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
