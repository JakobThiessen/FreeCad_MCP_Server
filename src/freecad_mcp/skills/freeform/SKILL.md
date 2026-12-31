---
name: freecad-freeform
description: Model freeform curves, surfaces and solids from 3D points and guide curves with the FreeCAD MCP tools. Use when asked for a spline through points, an organic or curved shape, a loft (also with guide curves), a curve-network surface, or a sweep that follows guide curves.
---

# Freeform from points and curves

Coordinates are document-global mm.

## Steps

1. Agree on the input: the points of each curve, which curve is path, section or guide, surface or solid.
2. Curves with `part_spline(points, method, closed, start_tangent, end_tangent)`:
   - `interpolate` passes through every point; give end tangents where the curve must join a line or wall smoothly.
   - `approximate` (with `tolerance`) smooths measured or noisy points; open curves only.
   - `closed=true` is periodic: do not repeat the first point. Check `max_point_distance_mm` and `planar`.
   - A flat outline with dimensions belongs in a sketch (`sketch_add_bspline`), not here.
3. Build the shape (the curve has one edge, `Edge1`):
   - through cross-sections: `part_loft(section_names)`, in order; `solid=true` needs closed flat end sections;
   - cross-sections and guide curves (curve network in two directions): `part_loft(section_names, guide_names)`, see 5;
   - open skin over section curves: `part_surface(kind="sections", sources=[{obj_name, edges}])`;
   - patch inside a boundary: `part_surface(kind="filling")`; add `guides` for curves inside it that the surface must
     pass through;
   - scanned points without a grid: `kind="fit"`;
   - 3 or 4 boundary curves: `kind="geom_fill"`; a grid of points without curves: `kind="points"`;
   - one profile along a path: `part_sweep(profile_name, path_name)`, profile square to the path start.
4. Guided sweep: `part_sweep(..., guide_names, guide_mode)`; the path may be several tangent edges (line + arc).
   - `orientation` (one guide): the profile turns to keep facing the guide, size unchanged (twisted bars). Not for
     round profiles.
   - `boundary`, one guide: the guide starts on the profile and lies on the result; the profile turns and grows or
     shrinks evenly (tapered handles, horns).
   - `boundary`, two or three guides: the profile is deformed affinely to meet all of them; it has to lie in the plane
     square to the path start. Two guides beside the path: the path point stays (width and height independent). Two
     guides in line with the path (left and right): they alone place, turn and scale the profile. Three guides: they
     alone fix it. `follows` in the result says which.
   - Every guide must reach along the whole path.
5. Curve network: sections are all closed or all open; curves have no corners; every guide crosses every section
   within 0.01 mm, starts on the first and ends on the last section. Make the curves through the same crossing points.
   Closed sections and flat ends give a solid; open sections need `solid=false`. `curve_check_mm` is at most 0.05.
6. Close surfaces to a solid with `part_sew` and `part_solid`.

## Verify

`part_validate`; `get_mass_properties` against an estimate (area x length); `guide_check_mm` in guided results (at most
0.05); for surfaces `part_validate(curvature=true, continuity_edges=[...])`; `part_validate` of a filling with guides reports `guide_check_mm` again (`guides_not_followed` after later
changes, also in `lint_document`); `capture_view` from two or three sides, because a valid shape can still bulge or self-overlap.

## Limits

- A sweep takes at most three guides and one constant profile (affine deformation only). Changing profile shapes or
  more guides: curve network.
- Curve network: at most 32 sections and 16 guides; no closed loft direction (ring), no guides ending between
  sections, no corners, no tangency to neighbouring faces. Between the curves the shape is only determined by the
  method, so it can bulge where curves are far apart or unevenly spaced.
- A guided sweep needs a tangent-continuous path; it cannot be combined with `frenet`, `transition` or `frame`.
- Lofts and sweeps are fixed copies: after changed curves, create them again. Splines, point and fitted surfaces
  can be edited with `part_regenerate` (points, set_points, set_poles); curve-network lofts and guided sweeps do not follow.
- A filling is approximate. No class-A surfacing.

## Red flags

| Thought | Instead |
|---|---|
| "The guide was refused, so I sweep without it" | Say so; fix the guide or ask |
| "Many noisy points, interpolate them all" | `approximate` with a stated tolerance |
| "The loft will follow my guide anyway" | Only if passed as `guide_names` |
| "shape_valid, so it is right" | Check volume and look at it |
