# Platforms: what is tested and how to test more (plan E, 2026-12-21)

**English** | [Deutsch](PLATFORMS.de.md)


Honest state: **tested** are Windows 11 and Ubuntu 24.04 under WSL2 (FreeCAD 1.1.4 and 26.3.0 each). Everything else is **not tested**;
hardware or access is missing (no Mac, no native Linux, no `sudo` password for Flatpak in WSL2). The path logic of the installation is
covered by a host test (`tests/test_cli.py::test_default_mod_dir_posix`: native Linux path, Flatpak path `~/.var/app/org.freecad.FreeCAD/data/FreeCAD/v1-1`,
macOS path `~/Library/Application Support/FreeCAD/v1-1`); that does **not** prove that FreeCAD actually loads the addon there.

| Platform | Status | Evidence / gap |
|---|---|---|
| Windows 11, FreeCAD 1.1.4 and 26.3.0 | tested (reference) | stage 12 (66/66), native suite 150/150, 17 opt-in/headless/agent gates, `freecad-smoke` locally (state 2.3.0, 2026-12-28) |
| Ubuntu 24.04 under WSL2, AppImage 1.1.4 and 26.3.0, Xvfb/WSLg | tested | stage 12 66/66, native suite 150/150, 17 opt-in/headless/agent gates (state 2.3.0, 2026-12-28); scripts in `scripts/` and [LINUX.md](LINUX.md) |
| Native Linux (Wayland/X11, distribution packages, other Python version) | not tested | procedure below |
| Flatpak (`org.freecad.FreeCAD`) | not tested | sandbox: check the addon path and the loopback port from the host |
| macOS (Apple Silicon/Intel) | not tested | paths, Gatekeeper at app start, there is no `AppRun` (start via `FreeCAD.app/Contents/MacOS/FreeCAD`) |

## Test procedure for a new platform (record each result in `memory.md`)
1. **Installation:** `freecad-mcp doctor` (keep the output), `freecad-mcp install-addon --dry-run`; does the target match `FreeCAD.getUserAppDataDir()` inside FreeCAD? If not, pass `--target` and report the difference.
2. **Start:** start FreeCAD, the report view must show "AI Bridge RPC server started"; `freecad-mcp doctor` reports the port as reachable and the addon version.
3. **Gates (short):** `python tests/live_agents_instances.py --freecad <FreeCAD program>` (two instances), `live_agents_token.py` (token), `live_agents_approval.py` (approval dialogs); on Linux/macOS also set `FREECAD_TEST_EXE=<program>`.
4. **Native:** `tests/freecad_integration.py` through `tests/start_bridge.FCMacro` with `FREECAD_INTEGRATION_REPORT` ([tests/README.md](../tests/README.md)); 150/150 was expected at that state.
5. **Full:** `python tests/run_stage12_parallel.py --freecad <program> --workers 2` (66/66 expected).
6. **Report:** FreeCAD version, operating system, Python version, `doctor` output, failed gates with output.

## Known platform-specific points
- Linux headless: Xvfb is required ([LINUX.md](LINUX.md), start script in the repository); TechDraw rendering and approval dialogs need a Qt display.
- The addon copies nothing outside the Mod folder; it deletes or overwrites only during installation and only with a backup (`install-addon`).
- Flatpak: the addon runs in the sandbox process; the MCP server on the host reaches `127.0.0.1:<port>` only if the sandbox exposes the port (`--share=network` is enough for loopback in a shared network namespace). Not tested.
