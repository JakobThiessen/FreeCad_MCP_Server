# FreeCAD MCP Server v2.0.0

**Breaking release.** **219 default tools** (unchanged), Bridge API **1.0.0** (was 0.12.0). BIM, FEM, `procurement`, `cam` and `coordination` stay opt-in
(all six sets together 275 tools). MCP SDK `mcp[cli]>=2.3.0,<3`. Update host package and addon together.

## Breaking changes

- **`doc_name` is required** by every tool that works on a document; the active document is never used instead. In 1.x, 120 tools allowed omitting it.
- **`save_document` and `close_document` take `doc_name`** instead of `name`. The MCP SDK ignores unknown arguments, so an old call fails with "doc_name Field required".
- **One result format:** every tool returns `contract_version` `2.0`, `status`, `data`, `references`, `warnings`, `error`, as `structuredContent` and as the same JSON text.
  `list_objects` returns `data.objects`; `screenshot` returns `width`, `height`, `format` and then the image.
- **Every failure sets `isError=true`**, also for the tools that already returned this format in 1.x.
- **The addon (Bridge API 1.0.0) refuses calls without a document** with `document_required`, also over direct RPC.
- The transition warning `deprecation_warning` and `get_capabilities.deprecations` are gone.

## Upgrading

1. Update the addon and the host package together, then restart FreeCAD and the MCP client.
2. Pass `doc_name` in every call (use the name returned by `create_document` / `open_document`).
3. Read results from `structuredContent.data` instead of parsing text.
4. Detect failures with `isError` and read the reason from `structuredContent.error.code`.

Per-tool fields: [V2_CONTRACT.md](../archive/V2_CONTRACT.md); rules: [CONTRACTS.md](../CONTRACTS.md). There is no switch back to the old format; stay on 1.10.1 if you need it.

## Verification

Release checks on 2026-12-26/27:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| Native integration suite | 139/139 each | 139/139 each |
| 16 opt-in and multi-agent gates | 16/16 each | 16/16 each (see below) |
| `freecad-smoke` (local) | 9/9 each | not run |

Host tests and Ruff pass. Mixed pairs (1.x host with the 2.0 add-on, 2.0 host with the 0.12.0 add-on) were checked on Windows.
On Linux with 1.1.4, the lock and token gates first failed: the 1.1.4 AppImage starts FreeCAD without `exec`, so the test harness
left the previous gate's instances listening on the shared ports. Both gates pass on free ports.
Not run: the mouse gate `stagec7d_mouse`, native (non-WSL) Linux, Flatpak and macOS.

## Known limits

- The smaller published `outputSchema` describes only the envelope; the fields inside `data` are documented in V2_CONTRACT.md. The default tool list is about 15 % smaller than in 1.10.1.
- `export_obj`, `part_surface` and `partdesign_shapebinder` were not observed in the live field comparison.
- Not implemented: tapping, CAM simulation, a test on a real machine; FEM result view. FEM results are solver observations, not a strength approval. G-code is not machine-checked.
- Native Linux machines, Flatpak and macOS are untested.

Details: [CHANGELOG.md](../../CHANGELOG.md).
