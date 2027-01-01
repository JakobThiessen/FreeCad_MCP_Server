# FreeCAD MCP Server v1.6.0

Additive release: **210 default tools** (209 in 1.5.0), Bridge API **0.12.0** (was 0.11.0, additive extension, no migration). BIM, FEM, `procurement` and `cam`
stay opt-in (`all,bim` 234, `all,fem` 222, `all,cam` 223, all opt-in sets 262). MCP SDK `mcp[cli]>=2.3.0,<3`.

## Highlights

- **Model lint:** `lint_document` reports sketch problems (solver failure, conflicts, redundancy, open profiles, isolated points, degenerate geometry), invalid or untouched objects, shape problems (null, invalid, open shell, several solids, zero volume) and body problems (empty, no tip, tip not last), ordered by severity with object references.
- **Approval dialogs (opt-in):** `FREECAD_MCP_CONFIRM=off|destructive|all` (default `off`) asks in FreeCAD before deleting, discarding unsaved changes, overwriting existing files and developer code. Denial gives `approval_denied`, a timeout `approval_timeout`; the model stays unchanged and atomic batches roll back. `get_capabilities.approval` reports the mode.
- **Connection fix:** `get_status` could report "Not connected to FreeCAD" from another worker thread (thread-local XML-RPC proxy); fixed.
- **Draft undo/redo fix:** Draft wires could end up with rigidly shifted points after undo or redo (property restore order, seen in about three of five full runs on Windows). Undo and redo now keep Draft's `onChanged` from recomputing points while properties are restored.
- **CI and tooling:** Ruff lint job, pre-commit, CodeQL, Dependabot (GitHub Actions), on-demand FreeCAD smoke workflow on 1.1.4 and 26.3.0, headless Linux script `scripts/run_headless_linux.sh`, consistency and API-snapshot tests.

## Verification (`--stage12-only`, real MCP transport, raw Python off)

| Runtime | Result |
|---|---|
| FreeCAD 1.1.4, Windows | **50/50** |
| FreeCAD 26.3.0, Windows | **50/50** |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **50/50** |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **50/50** |

Also: host tests 126/126; full native suite 119/119 on 1.1.4 and 26.3.0 (Windows); approval gate `stagec7d_approval` on 1.1.4 and 26.3.0.
On-demand `freecad-smoke` (GitHub Actions run 50635942799, FreeCAD 1.1.4 and 26.3.0): success. CI `test` and `codeql` green on the release commit.

## Known limits

- Not implemented: CAM waterline (needs opencamlib), tapping, simulation; FEM result view; BIM fence and specialist parts (B19); external addons (Sheet Metal, Gears, Fasteners).
- Approval dialogs were tested with a timeout and the test hook, not with real mouse clicks; mode `all` only by host test.
- Native Linux machines, Flatpak and macOS are untested. FEM results are solver observations, not a strength approval.

Details: [CHANGELOG.md](../../CHANGELOG.md), [docs/CONTRACTS.md](../CONTRACTS.md).
