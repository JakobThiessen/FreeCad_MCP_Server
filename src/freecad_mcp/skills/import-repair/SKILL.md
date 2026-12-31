---
name: freecad-import-repair
description: Bring STEP, IGES, STL, OBJ, 3MF or point cloud files into FreeCAD, inspect and repair them, convert meshes to solids and compare deviation. Use for imported, broken or scanned geometry.
---

# Import and repair

Keep the original: import into a new document and work on copies (`mesh_repair` and `mesh_modify` change the mesh in place).

## Import

`exchange_import(doc_name, path, format, position, rotation)`: `step`, `iges`, `stl`, `obj`, `3mf`, `dxf`, `svg`, `fcstd`, `3dm`,
`xyz`, `ply`, `pcd`, `gerber`. Max 64 MiB; a mesh at most 100000 facets (ask the user to decimate larger ones outside).
Units are taken as mm and history is not rebuilt. Read the returned warnings and report the losses.

Check the size first with `inspect_object` or `mesh_inspect`. A factor of 25.4 or 1000 means wrong units; `scale_object` makes a
scaled copy of a shape (not of a mesh: convert first).

## STEP / IGES (BRep)

1. `part_validate`. Count solids and check `closed`; the volume of an open shape means nothing. IGES faces that close are sewn into
   one solid on import, otherwise the import warns about open surfaces.
2. Invalid: `part_repair(tolerance, max_tolerance)` makes a repaired object; compare the before/after report.
3. Open geometry: `part_sew(face_names)` (tolerance at most 1 mm) takes faces, shells and compounds of faces, also imported
   ones; a closed result is a solid. A missing face is not invented: model it (`part_face`, `part_surface`) and sew it along.
4. `part_refine` removes splitter edges.

## STL / mesh

1. `mesh_inspect`: facets, components, closed, orientation, duplicates, degenerate, non-manifold, self-intersections.
2. `mesh_repair(remove_duplicates, remove_degenerate, orient_normals, max_hole_edges, require_closed)`. Holes are only filled when
   `max_hole_edges` > 0. Removing duplicates can already cure non-manifold edges; a mesh that stays non-manifold or self-intersecting
   is refused: ask for a better export.
3. `mesh_modify(operation="decimate", reduction, tolerance)` before converting a dense mesh.
4. `mesh_to_shape(target="solid", tolerance)` needs one closed, outward, defect-free component; `target="shape"` otherwise.
5. Then `part_refine` and `part_validate`. The result is faceted: cylinders stay polygons, holes have no axis or radius. For
   functional features, model them anew over the imported body.

## Point clouds

`xyz`/`ply`/`pcd` give a point cloud (a PLY with faces is a mesh). There is no surface reconstruction. Measure the cloud
(`mesh_inspect` shows points and bbox), model the part with normal tools, then compare.

## Compare deviation

`mesh_inspect(obj_name=<cloud or mesh>, compare_to=<solid>)` reports max, mean, rms and `worst_point` for up to 2000 evenly picked
points (mesh vertices). It is one-directional: a missing feature of the scan is not noticed where the solid has extra surface.
Cross-check with volume and bounding box (`get_mass_properties`) and overlaid views (`set_transparency`, `capture_view`).
Alignment is manual (`position`, `rotation`, `set_placement`); there is no automatic registration.

## Export back

`exchange_export` with `options` (`step` with `step_schema`, `stl` with `encoding` and deflections); `mesh_from_shape` for a mesh
in the document. Re-import into a scratch document to confirm.

## Red flags

| Thought | Instead |
|---|---|
| "It imported, so it is a solid" | Check solid count and closure |
| "Repair until it passes" | Compare volume and bbox before and after; stop if they move |
| "The STL solid is now parametric" | It is static faceted BRep; say so |
