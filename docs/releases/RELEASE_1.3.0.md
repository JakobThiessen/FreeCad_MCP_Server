# FreeCAD MCP Server v1.3.0

Custom properties and bill of materials (BOM). Bridge API **0.11.0 is unchanged**; the release is purely additive (no contract change, no migration).
**200 default tools** (was 194); BIM, FEM and the new `procurement` toolset stay opt-in. MCP SDK `mcp[cli]>=2.3.0,<3`.

The idea and the starting structure of `add_properties`, `create_bom` and `export_bom` come from pull request 3 by **calebcsimmons**
(Caleb C Simmons), re-implemented and extended here; thank you.

## Highlights

- **Properties:** `add_properties` (typed string/bool/integer/float/enumeration, preset `procurement`), `remove_properties`, `set_properties_bulk` (up to 100 objects, validate-all-then-assign, one undo step).
- **BOM:** `assembly_create_bom`, `assembly_get_bom` (structured rows, paging), `assembly_export_bom` (CSV with comma/semicolon/tab and utf-8/utf-8-sig, or JSON; atomic, no clobber).
  The native BOM is a snapshot: `get_bom`/`export_bom` refresh it from the model (`refresh=true`).
- **Opt-in toolset `procurement`** (`FREECAD_MCP_TOOLSETS=all,procurement`, 203 tools): `procurement_check_bom`, `procurement_summarize_bom`, `procurement_bom_to_spreadsheet`.
- **Fix:** `assembly_add_component` with an assembly as the source failed on FreeCAD 1.1.4 (`AssemblyLink` has no `LinkTransform`); sub-assemblies now work and appear in `assembly_inspect` and collision checks.

Tool counts: 200 default, 223 with `all,bim`, 212 with `all,fem`, 235 with `all,bim,fem`, 238 with all opt-in sets.

## Verification

| Runtime | Check | Result |
|---|---|---|
| FreeCAD 1.1.4, Windows | `--stage12-only` (real MCP transport, raw Python off) | **50/50** |
| FreeCAD 1.1.4, Windows | host tests / native suite | 90/90 / **98/98** |
| FreeCAD 1.1.4, Windows | BOM gate, BIM gate (14a), FEM gates (15a-15d), `--contracts-only` | all passed |
| FreeCAD 26.3.0, Windows | native suite | **98/98** |
| FreeCAD 26.3.0, Windows | BOM gate, BIM gate, FEM gates, `--contracts-only` | all passed |
| FreeCAD 1.1.4, Linux (WSL2, Ubuntu 24.04) | native suite | **98/98** |
| FreeCAD 1.1.4, Linux (WSL2) | BOM gate, BIM gate, FEM gates | all passed |

## Known limits

- Not implemented: BOM in TechDraw (M11), XLSX export; mass is not derived from density x volume (totals use a numeric column such as `.Mass`).
- Missing properties appear as FreeCAD's localized placeholder ("N/A", German "Keine Angaben"); `procurement_check_bom` accepts extra markers for other locales.
- `--stage12-only` was not rerun on 26.3.0 or on Linux for this release; Linux was verified with 1.1.4 only. Native Linux machines, Flatpak and macOS are untested.
- Results of the FEM tools are solver observations, not a strength approval.

Details: [docs/BOM.md](../BOM.md), [docs/CONTRACTS.md](../CONTRACTS.md), [CHANGELOG.md](../../CHANGELOG.md).
