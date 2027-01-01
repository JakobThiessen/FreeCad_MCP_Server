# FreeCAD MCP Server v2.10.0

Release on top of 2.9.0. **233 default tools** (unchanged; everything new is an option of an existing tool), Bridge API
**1.0.0** (unchanged). Update host package and addon together, then restart FreeCAD and the MCP client.

## Fixed (please update if you use blend)

- `part_surface kind=blend` could report success although the surface shot far past the edges, for some edge positions
  and for closed edges (since 2.7.0). Rebuilding a blend after changes could pick the wrong edge. Check blends made with
  earlier versions.
- STEP export of an assembly lost the component names.

## Changed behaviour

- `cancel_job` now also stops running batches, collision and motion checks, parameter studies and exports between two
  steps; without `job_id` it cancels the current call. A single CAD kernel operation cannot be interrupted.
- The bridge server handles requests in threads; FreeCAD work is still done one after the other.
- Drawing check reports more findings; `trim` keeps the whole connected part of a surface with several faces.

## New

- **Surfaces:** blend between closed edges; trim with a projected sketch; two surfaces trimmed against each other and
  sewn; tangent filling can be rebuilt.
- **Lettering** on freeform faces.
- **Sheet metal:** press brake collision check for parts with parallel bends (`press_brake`).
- **Assembly:** motion through the FreeCAD solver (`motion.solver`), smallest clearance, traced points.
- **Drawings:** checks for hole positions, duplicate sizes, slots, chamfers, text overlap, threads; GD&T symbols follow
  their view, material conditions, surface finish symbol.
- **Face colours** are kept through the server's modelling operations.
- **Skills:** ten new ones, 29 in all.

## Known limits

- The drawing check is a heuristic; positions are checked for round holes, bosses and slots along the model axes.
- The press check has not been compared with a real machine; other bend layouts are reported as not checked.
- Lettering on freeform faces is rebuilt with `part_regenerate`, not edited natively.
- Colours of faces removed by an edit do not come back with undo.
- Standard parts: dimensions not compared with the standard documents. FEM results are not a strength approval. G-code is
  not machine-checked. Native Linux machines, Flatpak and macOS are untested.

## Verification

Full release run (`scripts/release_check.py`, two stage-12 passes) on FreeCAD 1.1.4 and 26.3.0:

| System | Result |
|---|---|
| Windows 11 | 87 passed, 0 failed; native 155/155 and stage 12 66/66 per runtime |
| Linux (WSL2) | 86 passed, 1 failed; native 155/155 and stage 12 66/66 per runtime |

The one Linux failure was the token gate on 26.3.0 (`stagea3_token`): an instance reported ready but did not accept the
first connection. Run alone it then passed eight times in a row. The same happened once for 2.9.0; the cause is unknown.
Ruff did not run locally and passed in the GitHub workflow. The Windows run was done one commit before the release commit,
which only removes an unused import (motion gate repeated on both versions).

Details: [CHANGELOG.md](../../CHANGELOG.md).
