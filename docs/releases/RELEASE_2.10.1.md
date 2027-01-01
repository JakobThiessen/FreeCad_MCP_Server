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

Unchanged from [2.10.0](RELEASE_2.10.0.md).

## Verification

Pending.
