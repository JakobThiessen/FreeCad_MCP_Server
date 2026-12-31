---
name: freecad-lettering
description: Put text on parts with the FreeCAD MCP tools. Use for engraving, embossing, raised lettering, labels, nameplates, signs, part numbers, version marks or scales on planar or cylindrical faces, and for text outlines to extrude.
---

# Text and engraving

Ask for text, face, position, height, raised or engraved, and manufacturing method.

## Sizes (common starting values, not standards)

| Method | Capital height | Depth | Note |
|---|---|---|---|
| FDM print | >= 5 mm | 0.6-1.0 mm | stroke of the bundled font is about height/10: keep it >= nozzle width |
| Resin print | >= 3 mm | 0.3-0.5 mm | engraved fills with resin: wash |
| CNC engraving | >= 3 mm | 0.1-0.5 mm | cutter smaller than the narrowest gap; V-bit for sharp letters |
| Moulded or cast | >= 3 mm | 0.3-0.5 mm raised | no draft on the letter walls |

## The tool

`part_shapestring(doc_name, text, height, ...)`, height = capital height in mm.

- Lines: `text` with line breaks (max 20), `line_spacing` baseline to baseline (null = 1.6 x height).
- Placement: `align_x` left/center/right, `align_y` top/middle/bottom, `angle` degrees counterclockwise about the anchor.
  The anchor is (x, y, z) without a face, else the middle of the face plus `offset`.
- On a face: `face_selection` from `list_subelements` or `select_subelement`, `depth` > 0 raised, < 0 engraved.
  Selections go stale after every change: query again.
- Plane: `offset` is [x, y] mm. Cylinder (outside only): [along axis mm, around degrees].
- `editable: true` (planes and outer cylinders): keeps the text as native features. Change `String`, `Size` or
  `Tracking` of a returned `text_objects` entry with `set_properties`. Use it for serial numbers, versions and dates.
- Without `editable` the result is a fixed copy: `part_regenerate(changes={"text": ...})` rebuilds it.
- Without a face: flat outlines; `part_extrude` (also several lines) makes solid letters.

## Planar or cylinder

- Planar: exact. Prefer it.
- Cylinder (dials, knobs, drums, pipe labels): letters are pushed from the axis onto the surface. The depth is exact
  between radius r and r + depth; side walls are parallel, not radial. Letters stretch around the drum by
  1/sqrt(1 - (x/r)^2) at x beside the anchor: keep the flat width below about r (15 % at the ends). Hard limit:
  0.8 x r to each side. For text all around, use several calls with different `offset` angles.
- Cones, spheres and freeform faces are not supported.

## What is checked on editable text

Every change through these tools (properties, bulk, expressions, variables, spreadsheets, configurations, batch,
moving or resizing the part) is refused and rolled back when a text runs off the face or over a hole, lines overlap,
a line is empty or has no outline, or the result is not one sound solid. Not checked: edits by hand in the FreeCAD
window, developer-mode code, temporary states of parameter studies and configuration export or range checks.
The text is not re-centred when the face changes size. On a cylinder it follows a changed radius, and a moved part
when the part's own placement moves (not a feature inside it).

## Which way it reads

Text X is global +X (+Y on faces looking along X). It stands upright on the top, -Y and +X faces. On the +Y and -X faces
it comes out upside down: pass `angle: 180`. On the bottom face, and on cylinders whose axis points down, check the view.

## Verify

`text_box_mm` fits the face with about a stroke width of margin; `volume_change` has the expected sign and is about
`area` x depth; `capture_view` straight at the face: spelling, direction, closed letters such as O and A.

## Traps

- `height` is the capital height; descenders and accents go beyond it.
- Thin letters can vanish in printing although the CAD result is valid.
- A refused change names the reason: shorten or shrink the text.
- `font_file` is an absolute path named by the user. Single-line (stick) fonts give no faces and are refused.

## Red flags

| Thought | Instead |
|---|---|
| "The call succeeded, so it is readable" | Look at it with `capture_view` |
| "I will rebuild the part to change the number" | `editable: true` or `part_regenerate` |
