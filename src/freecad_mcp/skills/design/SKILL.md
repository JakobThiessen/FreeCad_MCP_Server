---
name: freecad-design
description: Design an object that looks and works like the real thing, not a bare placeholder. Use when asked to design a house, furniture, an enclosure, a machine part or any object where details matter.
---

# Designing with enough detail

Before building, list what a person expects to see on the finished object, then build the list.

- **Every object:** real dimensions and wall thicknesses; parts that meet instead of floating or overlapping; rounded or chamfered
  edges where hands touch; separate colours per material (`set_color`, also per face).
- **House / room:** plinth or floor, walls, closed gables (`bim_create_roof(gable_walls=...)`), roof with overhang, gutters,
  chimney, door with handle and step, windows on every side with sill boards (`bim_create_opening(sill_board=...)`), ground and path.
- **Enclosure:** lid, screw bosses or snap fit, cutouts for every connector, ventilation, feet, board mounting points, corner radius.
- **Furniture:** legs and frame joined to the top, material thickness, shelf supports, back panel, handles.
- **Machine part:** holes with counterbores or threads, fillets at stress corners, reference faces, a fit clearance for mating parts.

Then look at it from at least four sides (`capture_view(views=[...])`, `perspective=true` for a natural look) and ask: would someone
recognise this as the real thing, and what is still a plain box? Add it. Tell the user which details you left out and why.
