# FreeCAD MCP Server v2.7.0

Release on top of 2.6.0. **229 default tools** (was 226; new: `part_regenerate`, `part_standard`, `part_weld`), Bridge API
**1.0.0** (unchanged). Update host package and addon together, then restart FreeCAD and the MCP client.

## Changed behaviour (please read)

- Dimension tolerances are printed in one line in full size behind the value (`stacked=true` gives the former small form).
- New drawing pages clear the sample texts of the template (`keep_sample_texts=true` keeps them).
- A refused call no longer invalidates face or edge selections queried before.
- `find_tools` ignores filler words, uses word stems and knows everyday words.

## New

- **Standard parts:** `part_standard` builds socket head, hex head and countersunk screws, nuts, washers, ball bearings,
  parallel keys and pins from built-in dimension tables. See the limits below.
- **Weld seams:** `part_weld` creates fillet welds as bodies with a seam list (length, volume, steel mass).
- **Surfaces:** `part_surface` adds `blend` (G1 or G2 transition between two faces) and `untrim`.
- **Regenerate:** `part_regenerate` rebuilds frames, text on faces and trimmed surfaces from the current sources.
- **Coupled motion:** the motion check moves parts coupled by gears, belt, rack and pinion or screw.
- **Drawings:** fill the title block, center marks and center lines work on 1.1.4, hatched section details.
- **FEM:** local mesh refinement; results per part for bonded parts.
- **CAM:** wall allowance for profile and helix; helix direction works.

## Fixed

- Sheet metal calls may now take 600 s instead of 30 s. On Windows with FreeCAD 26.3.0 the SheetMetal add-on needs about
  30 s for a hat or box shape, and the call failed although FreeCAD finished the work. The add-on stays that slow there.

## Standard parts: not checked against the standards

- The dimensions were compared with public supplier and reference tables (fasten.it, boltsparts, wermac, torqbolt,
  Westfield, igus, Kinex, MROSupply, Ganter), **not with the standard documents themselves**. Check the current standard
  before making or buying parts from a model.
- Only one readable source for ISO 4762 (socket head screws), the pin diameters and the keys from 14x9 to 20x12; the key
  source is a withdrawn edition of 1968.
- DIN 7991 is withdrawn; its successor ISO 10642 has not been compared.
- Threads are not modelled (shank and bore have the nominal diameter), bearings are simplified (no balls), and only the
  listed types and sizes exist.

## Known limits

- Weld seams: no weld preparation, no penetration, no strength check.
- `blend` is tested between planar neighbouring faces only and needs two open edges.
- Standard parts, weld bodies, blend and untrim results do not follow later changes of their source (`part_regenerate`
  covers frames, text on faces and trimmed surfaces only).
- Tool search improvements were measured with English sentences written by the same author as the word list.
- Sheet metal bend radii per bend and bend order are not covered.
- FEM results are solver observations, not a strength approval. G-code is not machine-checked. No test on a real machine.
- The mouse gate `stagec7d_mouse` was not repeated. Native Linux machines, Flatpak and macOS are untested.

## Verification

Release checks on 2026-12-30 on commit 6ac58e1, each in one full run:

| Check | Windows 11, 1.1.4 and 26.3.0 | Ubuntu 24.04 (WSL2), 1.1.4 and 26.3.0 |
|---|---|---|
| Stage 12, both passes | 66/66 each | 66/66 each |
| 24 opt-in, headless and multi-agent gates | 24/24 each | 24/24 each |
| Native integration suite | 155/155 each | 155/155 each |
| `freecad-smoke` (local) | 9/9 each | 9/9 each |

Host tests pass on both systems; Ruff passes (not installed in the Linux environment, run on Windows). The sheet metal
gate ran with the real SheetMetal add-on on all four combinations. The GitHub workflow `freecad-smoke` passed on the same
commit.

Details: [CHANGELOG.md](../../CHANGELOG.md).
