# FreeCAD MCP Server v1.7.0

Additive release: **210 default tools** (unchanged), Bridge API **0.12.0** (unchanged, no migration). BIM, FEM, `procurement`, `cam` and the new
`coordination` toolset stay opt-in (`all,coordination` 214). MCP SDK `mcp[cli]>=2.3.0,<3`.

## Highlights

- **Several agents:** one FreeCAD instance per agent (`FREECAD_MCP_HOST`/`FREECAD_MCP_PORT`, loopback only); opt-in document locks and an activity log with agent IDs
  (toolset `coordination`: `claim_document`, `release_document`, `get_document_locks`, `get_activity_log`; `FREECAD_MCP_LOCKS=1`); a write without `doc_name`
  is refused with `document_required` while another agent holds a live claim.
- **Bridge token (opt-in):** `FREECAD_MCP_TOKEN` protects the XML-RPC bridge with a shared secret.
- **CAM waterline:** `kind: waterline` in `cam_create_operation`/`cam_edit_operation` (constant-Z contours, ball-end tool recommended).
- **Approval dialogs:** mode `all` now covered by the MCP gate, on Linux and FreeCAD 26.3.0, with a real dialog operated once.
- **Documentation:** user guide, platform status and check procedure (`docs/PLATFORMS.md`), comparison with a similar project (`docs/TESTVERGLEICH_BLWFISH.md`).
- **Test and CI infrastructure:** parallel Stage 12 driver (`tests/run_stage12_parallel.py`, isolated instances, no pop-ups); the two slowest gates are split
  (`stage12b_draft`, `stage12b_partdesign_b` into 2 and 3 parts, 28 gates, 56 tasks); Ruff now checks all F rules plus E402, E702, E731, B006.
  Fixed a Gate-A4 clean-up error (linked source documents auto-loaded with the assembly stayed open); no product change.

## Verification (`run_stage12_parallel.py --workers 3 --passes 2`, real MCP transport, raw Python off)

| Runtime | Result | Time |
|---|---|---|
| FreeCAD 1.1.4, Windows | **56/56** | 1649 s |
| FreeCAD 26.3.0, Windows | **56/56** | 1443 s |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | **56/56** | 1310 s |
| FreeCAD 26.3.0, Linux (WSL2, Ubuntu 24.04) | **56/56** | 1668 s |

Also: host tests 159/159; full native suite 120/120 on FreeCAD 1.1.4 (Windows); local `freecad-smoke` 9/9 on 1.1.4 and 26.3.0;
on-demand GitHub Actions `freecad-smoke` (run 50995329651, FreeCAD 1.1.4 and 26.3.0): success.

## Known limits

- Not implemented: tapping (needs a post with canned cycles), CAM simulation, a test on a real machine; FEM result view; BIM fence and specialist parts (B19); external addons (Sheet Metal, Gears, Fasteners).
- The native suite was run on 1.1.4 (Windows) for this release; 26.3.0 and Linux were verified with Stage 12 and the smoke subset.
- More than two agents and locks across users are untested. Native Linux machines, Flatpak and macOS are untested. FEM results are solver observations, not a strength approval.

Details: [CHANGELOG.md](../CHANGELOG.md), [docs/CONTRACTS.md](CONTRACTS.md).
