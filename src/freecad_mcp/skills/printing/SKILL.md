---
name: freecad-printing
description: Prepare a model for 3D printing - clearances, wall thickness, orientation, screw inserts and STL or 3MF export. Use when the user wants to print a part, a case, a lid or parts that fit together.
---

# 3D printing

Ask for process (FDM, resin), nozzle size, material and build volume. The numbers below are common FDM starting values, not
guarantees: recommend a small test print for fits.

## With the `printing` toolset

Opt-in `FREECAD_MCP_TOOLSETS=all,printing`: `print_profile` once, then `print_check` (overhang, thin walls, size),
`print_orient`, `print_fit` for holes and pins, `print_feature` (inserts, nut pockets, snap hooks, film hinge, bed chamfer),
`print_split` (dowels or `connector="dovetail"`) for oversize parts, `print_calibration` to measure the real clearances. The steps below remain for servers
without it.

## Design values

| Feature | Start with |
|---|---|
| Sliding fit | 0.2 to 0.3 mm gap per side |
| Press fit | 0 to 0.1 mm per side |
| Wall | at least 2 to 3 nozzle widths (0.8 to 1.2 mm), 2 mm for cases |
| Vertical holes | print undersize: add about 0.2 mm to the diameter |
| Overhang | up to about 45 degrees without support |
| First-layer edge | 0.4 to 0.5 mm chamfer against elephant foot |

## Steps

1. Keep clearance, wall and hole sizes as variables (`create_varset`) so a test print can be corrected with `edit_varset`.
2. Cases: `partdesign_enclosure` (`wall`, `clearance` between lid lip and wall, default 0.2, optional screws M3 to M12).
3. Screws: `partdesign_screw_connection` (clearance and tap core holes), `partdesign_hole_pattern`. Heat-set inserts have no
   own tool: make a plain blind hole with the diameter and depth from the insert's datasheet (ask for it), with a boss around it
   (`partdesign_face_feature` boss) of about twice the insert diameter.
4. Verify fits: `check_interference` and `measure_distance` between the mating faces.
5. Verify walls: there is no wall-thickness analysis. Cut with `capture_view(section=...)` and measure face pairs with
   `measure_distance`.
6. Orientation: choose a large flat face on the bed; load along the layers, not across. Find downward faces with
   `list_subelements(kind="face", filters={"normal": [0,0,-1]})` (planar, pointing straight down only). Turn a `copy_object`
   copy or the finished object with `set_placement` / `rotate_object` and read the size with `measure`. `copy_object` also copies
   the variables of the part: the copy does not follow later `edit_varset` calls, so make the print copy last.
7. Export with `exchange_export`:
   `{"format": "stl", "encoding": "binary", "linear_deflection": 0.05}` or `{"format": "3mf", "linear_deflection": 0.05}`
   (also `angular_deflection` in radians). Without toolset exchange use `export_stl`. One file per printed part.
8. Mesh check (toolset `mesh`): `mesh_from_shape`, then `mesh_inspect` (closed, defects); `mesh_repair` if needed.

## Known traps

- STL has no units; the server writes mm. 3MF needs a FreeCAD build with the writer, else `unsupported_feature`.
- A coarse `linear_deflection` turns round holes into polygons and changes fits.
- Do not select both a container and its child in `obj_names`.
- Modelled threads below about M6 rarely print usefully; use inserts, tap holes or captive nuts.
- Two bodies that overlap or only touch can slice as one or with seams: check `lint_document`.

## Red flags

| Sign | What it means | Do |
|---|---|---|
| Lid and case have gap 0 | Will not close | Add clearance |
| Wall thinner than one nozzle width | Will be missing in the slice | Thicken |
| Flat roof over a wide cavity | Needs support or sags | Turn the part, chamfer, or tell the user |
| `solids` greater than 1 in one export | Loose pieces | Fix before export |
