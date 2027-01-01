# Your own part library

**English** | [Deutsch](PART_LIBRARY.de.md)


**Built-in standard parts (`part_standard`):** cap, hex, countersunk and button head screws, set screw, nut (also thin),
washer (also large), ball bearing, parallel key, pin. With `seat` (the circular edge of a hole) position and size follow from the hole;
a screw without `length` gets the next standard length: with a core hole or threaded hole below about one diameter of
engagement, otherwise clearance plus nut and two threads; `seat_offset` allows for a washer. Added were
ISO 7380-1, ISO 4026, ISO 4035, ISO 7093-1 and bearings 63xx, 68xx, 69xx; dimensions not checked against standard sheets.

Standard parts and your own parts need no extra module: one part is one file, one folder is the library. Existing files
(`.FCStd`, STEP) are inserted with their real geometry in mm. Missing parts can be created by the AI with the normal tools.

Tested on 2026-12-27 on FreeCAD 1.1.4 (Windows) through MCP: cap screw, hex nut and washer as below, volume
matching the calculation, also after a size change; STEP export and import; the nut inserted twice into an assembly.

## Inserting a part that already exists

- **`.FCStd`:** `open_document`, then `assembly_add_component` with `source_document` and `source_object` (usually `Body`). The assembly
  must be saved; the part file stays linked and must be kept.
- **STEP:** `exchange_import` with `format="step"`. The result is a fixed solid without parameters.
- **Weight:** `get_mass_properties` with `density_kg_m3` (steel 7850). The M6 x 30 screw below gives about 9.8 g.

The AI does not know what is in the folder. Name the path or file: "The parts are in `D:/Parts`, take `ISO4032_M5.FCStd`."

## Creating and storing a part

Examples of orders to the AI:

- "Create a DIN 912 M5 x 20 cap screw without thread, all dimensions in a VarSet `Params`, and save it as
  `D:/Parts/DIN912_M5x20.FCStd`."
- "In this file change `ShankLength` to 30 and save a copy as `D:/Parts/DIN912_M5x30.FCStd`."

The AI builds this in one `execute_batch` call (VarSet, Body, sketches with `sketch_add_profile`, Pad and Pocket) and then binds the
feature lengths to the variables with `set_expression`. All sketches lie on the XY plane, so the part adapts to every change.

| Part | Variables | Construction |
|---|---|---|
| Cap screw | `ShankDiameter`, `ShankLength`, `HeadDiameter`, `HeadHeight`, `SocketFlats`, `SocketDepth` | Head: Pad `HeadHeight` downwards. Shank: Pad `HeadHeight + ShankLength` downwards. Hex socket: Pocket `SocketDepth` (after the shank). Top of the head at Z=0. |
| Hex nut | `AcrossFlats`, `Thickness`, `HoleDiameter` | Hexagon and circle in one sketch, one Pad. |
| Washer | `InnerDiameter`, `OuterDiameter`, `Thickness` | Two circles in one sketch, one Pad. |

Example values M5 in mm (check against your own source):

| Part | Values |
|---|---|
| DIN 912 / ISO 4762 | head 8.5 x 5; shank 5; hex socket 4, 2.5 deep |
| ISO 4032 | width across flats 8; height 4.7; hole 5 |
| ISO 7089 | 5.3 / 10 x 1 |

## Limits

- No modelled thread: shank and nut hole are smooth, the weight differs slightly from the real part.
- Dimensions the AI takes from its own knowledge can be wrong. Provide a table or check every part once
  (`measure`, `capture_view`) before it goes into the library.
- Part files you pass on or put into a repository must be allowed to be passed on. Downloads from manufacturers are
  often not free.
