# FreeCAD MCP Server v2.10.1

Maintenance release on top of 2.10.0. **No new or changed tools** (233 default, 303 with every opt-in set), Bridge API
**1.0.0** (unchanged). Update host package and addon together, then restart FreeCAD and the MCP client.

## Fixed

- A failed connection now names the reason (nothing listening on the port, or no answer within the time limit).

## Changed (no change in behaviour)

- Addon: the internal helpers of the seven largest modules moved into `*_support.py` files.
- Documentation sorted (index, architecture page, release notes in `docs/releases/`), shorter README, generated tool
  reference `docs/TOOLS.md`.
- Tests named by topic with one shared start helper; FreeCAD smoke test on GitHub now also under Linux (macOS as an
  experiment without any promise).

## Known limits

As in [2.10.0](RELEASE_2.10.0.md), plus:

- FreeCAD 26.3.0 under Linux (WSL2/WSLg): with the add-on loaded, FreeCAD sometimes crashes (segmentation fault) about
  half a minute after the start. It also happens with the 2.10.0 add-on (2 of 3 starts; this version 1 of 3), so it is not
  new in this release. FreeCAD without the add-on did not crash in 3 starts. The cause is unknown; real Linux machines
  have not been tested.

## Verification

Full release check on 2027-01-01, FreeCAD 1.1.4 and 26.3.0, Windows and Linux (WSL2), two stage 12 passes (66/66 on every
runtime):

- Windows: 86 passed, 1 failed, 1 skipped. The failure was a test error introduced by the module split (the FEM mesh test
  patched the time limit in the old module); fixed, and the FEM tests passed on 1.1.4 afterwards. Skipped: Ruff (not
  installed locally, runs on GitHub).
- Linux: 85 passed, 2 failed (`live_agents_locks`, `live_agents_token` on 26.3.0), 1 skipped (Ruff). The cause is a crash
  of the test instance, see below. `live_agents_locks` then passed 3 of 3, `live_agents_token` failed 3 of 3.
