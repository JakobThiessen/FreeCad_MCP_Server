---
name: freecad-tolerancing
description: Choose fits, limit deviations, geometric tolerances, datums and surface finish and put them on a TechDraw drawing. Use when asked about tolerances, fits such as H7, GD&T, form and position tolerances or roughness.
---

# Tolerancing

Tolerance only what the function needs; tighter costs more. The values below are usual starting points, not a calculation
and not a standard to rely on: say so, and ask for the function, material and process when they are unknown.

## Fits (`techdraw_create_dimension`, `tolerance={"fit": ...}`)

Hole basis: hole H7, choose the shaft. Classes the server knows: holes D..H, JS, K, M, N, P and shafts d..h, js, k, m, n, p,
grades 5..13, sizes up to 500 mm; anything else gives an error (then use `upper`/`lower`).

| Need | Usual pair |
|---|---|
| Loose running, dirt, long shafts | H9/d9, H11/d11 |
| Running fit | H8/f7 |
| Sliding, precise guide | H7/g6 |
| Locating, can be pushed by hand | H7/h6 |
| Fixed by light blows | H7/k6, H7/m6 |
| Press fit | H7/p6 (check the assembly force separately) |

The class goes on the dimension of the hole or of the shaft; `techdraw_update_page` recalculates the limits after size changes.
`upper`/`lower` for free deviations, `exact=true` for theoretically exact dimensions. Untoleranced sizes need a general
tolerance note (e.g. ISO 2768-m) via `techdraw_create_annotation`.

## Geometric tolerances (`techdraw_create_leader`, `gdt=...`)

1. Label datums first, on the functional faces or axes: `{"datum": "A"}`, then B, C.
2. Frame: `{"characteristic": "position", "value": 0.2, "diameter": true, "material": "M", "datums": ["A", "B"]}`.
   Datums may carry a modifier: `"B(M)"`.
3. Typical choice: seat face `flatness`; two parallel faces `parallelism`; bore to face `perpendicularity`; holes of a
   flange `position` with exact location dimensions; bearing seats `runout` or `total_runout` to the shaft axis datum.
4. `material` M (maximum material) or L (least material) only for features of size (axes, holes, pins, slots), not for
   flatness, circularity, cylindricity, profile or runout. M suits clearance holes that only have to assemble.
5. Surface finish: `{"finish": {"ra": 1.6, "process": "removal_required"}}`. Usual Ra in micrometres: 6.3 machined in
   general, 3.2 fit faces, 1.6 sliding faces, 0.8 bearing and seal seats.

## Limits

- The symbols are drawn pictures with a leader, not model data: nothing checks them against the geometry, and no tolerance
  analysis or stack-up is computed.
- No composite frames, projected zones, datum targets, general weld or edge symbols, or free-state modifiers; write those as notes.
- Frames follow their view through `techdraw_set_layout` and `techdraw_update_page`; moving a view in FreeCAD itself needs an update.
- `techdraw_inspect_page(check=true)` reports frames whose datum letter has no label. It does not judge values.
