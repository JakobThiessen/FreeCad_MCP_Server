---
name: freecad-scan-rebuild
description: Rebuild a clean parametric part from a 3D scan (mesh or point cloud) or from a photo or sketch. Use for reverse engineering, copying a broken part, modelling from a photo or turning an STL into editable geometry.
---

# Rebuild from scan or photo

Default toolsets. Import and mesh repair details: skill `import-repair`. The result is a new model made from measurements, not an
automatic conversion.

## Ask

Purpose and what it mates with, which dimensions matter, calliper values of at least two of them, whether wear or damage is to be
copied or corrected.

## From a scan

1. New document, `exchange_import` (`stl`, `obj`, `3mf`: mesh; `ply`, `pcd`, `xyz`: point cloud). Check units by the bbox.
2. Align: `set_placement` or the import's `position`/`rotation` so that the main face is on XY and the main axis on Z. There is
   no automatic alignment: check with `capture_view` from front, top and right.
3. Mesh: `mesh_inspect`, `mesh_repair`, `mesh_modify(operation="decimate")` if dense, then `mesh_to_shape` and `part_refine`.
4. Read sizes: `recompute_document`, `part_split(plane_origin, plane_normal)` on the shape, then `list_subelements` on the cut
   face and its edges (`bbox` filter at the plane). Circles are polygons: take the diameter from opposite points of the edges.
   `capture_view(section=...)` to see the profile.
5. Round to design values (nominal sizes, standard drills, symmetry) and say which you rounded.
6. Model anew with sketches and features; variables for uncertain sizes. Freeform areas: `part_surface(kind="fit")` or skill
   `freeform`.
7. `mesh_inspect(obj_name=<scan>, compare_to=<model>)`: max, mean, rms, `worst_point`. Look at the worst point; repeat. It only
   measures from scan to model, so also compare volume and bbox and overlay with `set_transparency`.

## From a photo or drawing

- The server cannot import, trace or measure an image. Read it yourself from what the user attached.
- A photo has perspective: lengths are only usable in one plane with a known reference in it, taken straight on. Treat the values
  as estimates (a few percent at best) and ask for calliper values of every fit.
- Build with variables, show it with `capture_view` from the same side as the photo, then correct with the user.
- For a test fit, print or cut a thin template of the mating face first.

## Red flags

| Thought | Instead |
|---|---|
| "The STL solid is the CAD model" | It is facets without radii or features; remodel |
| "Scan says 7.94" | Probably 8; check with the user |
| "I can see from the photo it is 42 mm" | State it as an estimate and what it is based on |
| "Deviation max is small, done" | Check for features the model has and the scan lacks |
