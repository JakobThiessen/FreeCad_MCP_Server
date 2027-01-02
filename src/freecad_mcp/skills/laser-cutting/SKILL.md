---
name: freecad-laser-cutting
description: Prepare flat parts for laser or waterjet cutting - kerf compensation, tab-and-slot joints and DXF export of outlines. Use when asked for laser cut parts, DXF for cutting, plywood or acrylic boxes, slots and tabs.
---

# Laser cutting and DXF

Default toolsets. Bent parts: skill `sheetmetal` (`sheetmetal_unfold` with `dxf_path` writes the flat).

## With the `laser` toolset

Opt-in `FREECAD_MCP_TOOLSETS=all,laser`; prefer it over the manual steps below: `laser_profile` (material, measured
thickness, kerf), `laser_box_create` or `laser_tabs`, `laser_check` per plate, `laser_engrave` for text,
`laser_export` (kerf corrected DXF or SVG, nested, engraving on its own layer). `laser_test_coupon` finds kerf and fit.
If the service compensates the kerf itself, set `kerf=0`.

## Ask

Material and real measured thickness, machine or service, kerf width, whether the service compensates the kerf itself (many do:
then export nominal), sheet size, DXF layers or colours wanted.

## Rules of thumb (confirm with a test cut)

- Kerf: CO2 laser in 3 mm plywood or acrylic about 0.1 to 0.3 mm; fiber laser in thin steel about 0.1 to 0.2 mm.
- Holes and webs at least about the material thickness; small holes in thick metal are drilled instead.
- Slot width = measured thickness (press fit: after kerf compensation a few hundredths less), tab length = mating thickness,
  tab width 3 x thickness or more. Inside corners of slots get a small relief (dogbone) only if the parts must seat fully.

## Steps

1. One sketch per part on XY at Z=0: `create_sketch`, `sketch_add_profile` (rectangle, circle, slot, polygon) for outline, slots
   and holes. Bind slot width and thickness to one variable (`create_varset`).
2. Check the fit in 3D: pad or extrude each part, position them and use `check_interference` (contact, not overlap).
3. Nominal DXF: `exchange_export(obj_names=[sketch], options={"format": "dxf"})`. Only lines, arcs and circles in the XY plane at
   Z=0; construction geometry is not part of the shape. Solids are refused.
4. Kerf: `part_wire(obj_name=sketch, edges=[...], closed=true)` once per closed loop (edge names from `list_subelements`), then
   `part_offset_2d`: outer outline `distance=+kerf/2`, every hole and slot `-kerf/2`, `join="intersection"` keeps sharp corners.
   `part_offset_2d` refuses a sketch with several loops. Check each result size with `list_subelements`; export the offset wires.
5. From an existing flat solid: `list_subelements` edges with a `bbox` filter around the face at Z=0, `part_wire` per loop, export.
6. Verify: import the DXF into a scratch document (`exchange_import`, `format="dxf"`) and compare bbox and number of wires.

## Limits

- No nesting, no layers, colours or cut/engrave settings, no text on a separate layer.
- Splines and ellipses are refused: draw arcs.
- `techdraw_export_page` to DXF contains the sheet drawing, not a cut file.
- The DXF carries no thickness or material: state them in the file name and the order.

## Red flags

| Thought | Instead |
|---|---|
| "3 mm plywood is 3 mm" | Measure it; often 2.7 to 3.2 |
| "Offset everything by +kerf/2" | Holes need the opposite sign |
| "Compensate and let the service compensate too" | Ask; only once |
