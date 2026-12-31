---
name: freecad-standard-parts
description: Place standard parts and build screw joints with the FreeCAD MCP tools. Use when asked for screws, nuts, washers, bearings, keys, pins, clearance or tapped holes, counterbores, countersinks or a part library.
---

# Standard parts and screw joints

## Holes first

| Task | Tool |
|---|---|
| Screw two PartDesign bodies together | `partdesign_screw_connection(head_face, target_body, positions, screw, head, thread_depth)` |
| Several holes on one face (`single`, `grid`, `corners`, `bolt_circle`) | `partdesign_hole_pattern(face_selection, pattern, diameter, depth or through_all, cut_type)` |
| Holes from your own sketch, threads | `partdesign_hole(sketch_name, diameter, depth, threaded, thread_size, modeled_thread, cut_type)` |
| Thread on a shaft or stud | `partdesign_external_thread(face_selection, thread_size, length)` |

Sizes used by `partdesign_screw_connection` (mm), good defaults for the other tools too:

| Screw | M3 | M4 | M5 | M6 | M8 | M10 | M12 |
|---|---|---|---|---|---|---|---|
| Clearance | 3.4 | 4.5 | 5.5 | 6.6 | 9 | 11 | 13.5 |
| Core (tap) | 2.5 | 3.3 | 4.2 | 5 | 6.8 | 8.5 | 10.2 |
| Counterbore dia x depth | 6.5x3.4 | 8x4.4 | 10x5.4 | 11x6.4 | 15x8.6 | 18x10.6 | 20x12.6 |

`head` is `socket_head`, `countersunk` or `none`. `positions` are document points on `head_face`; positions that meet different
thicknesses need separate calls. The two parts must not overlap. The tool cuts holes only, it creates no screws.

## Placing parts

`part_standard(kind, ...)` with `socket_head_screw`, `hex_head_screw`, `countersunk_screw`, `button_head_screw`, `set_screw`,
`hex_nut`, `thin_hex_nut`, `washer`, `large_washer`, `ball_bearing`, `parallel_key`, `parallel_pin`.

1. Preferred: `seat` = a circular hole edge from `list_subelements` / `select_subelement` (filter `geometry_type: "circle"`,
   `radius`, `position`). Position, direction and, where unambiguous, size come from the hole. A screw without `length` gets the next
   standard length from the coaxial holes below (thread: about one diameter deep; else with a nut). Read the warnings, they state it.
2. Washer under a head: place the washer on the seat, then the screw on the same seat with `seat_offset` = washer thickness.
3. Without a seat: `size`, `position` (bearing face of the head; countersunk: top), `direction` (the shank points against it).
4. Change later with `part_regenerate(obj_name, changes={"size": ..., "length": ...})`.

## Part library

A part is a file, a folder is the library (docs/PART_LIBRARY.md). Ask for the path; you cannot know what is in it.
Insert with `exchange_import` (`format="fcstd"` copies the finished solids, `"step"` for STEP), or `open_document` +
`assembly_add_component` to keep a link (assembly and part file must be saved; keep the part file).

## Verify

- `check_interference` screw against each part: a clearance hole gives contact or separation; a screw in a core hole overlaps,
  because the thread is not modelled and the shank has the nominal diameter. That overlap is expected.
- `capture_view(section=...)` through a screw axis: head seated, length reaches the thread and does not poke out.
- `get_mass_properties` with `density_kg_m3` if weight matters; `assembly_create_bom` lists parts by their designation.

## Traps

- Seat on a counterbore: pick the small through-hole edge at the bottom. The large outer edge can be read as a bigger screw.
- A washer inside a `socket_head` counterbore makes the head stick out: the counterbore is only as deep as the head plus a
  little (M5: depth 5.4, head 5, washer 1). Deepen the counterbore (`partdesign_hole_pattern`) or leave the washer out.
- `part_regenerate` with a new `length` does not check the hole depth: compare with `max_screw_length` of the screw connection
  (and `clamped_thickness`, `thread_depth`).
- Core holes often fit two sizes (3.3, 4.2 mm): pass `size`.
- The seat edge needs exactly one flat face around it; hidden objects are ignored for the automatic length.
- Face and edge references go stale after every change: query again.
- Dimensions were compared with supplier tables, not with the standards. Threads are not modelled, bearings are simplified.

## Red flags

| Thought | Instead |
|---|---|
| "I will type the screw dimensions into a cylinder myself" | `part_standard` carries the designation |
| "The length is probably 20" | Use `seat` and read the reported length basis |
| "The joint is strong enough" | No tool checks preload or strength; say so |
