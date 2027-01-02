# Demos

Twenty demos: small examples, two large ones and one or more for each specialist tool group. Each script talks to FreeCAD only through the MCP tools, the same way an AI assistant does. German version: [README.de.md](README.de.md).

| # | Demo | Shows | Extra tool group |
|---|---|---|---|
| 1 | [Parametric enclosure](01_enclosure/) | variables, PartDesign, drawing, STL/STEP | none |
| 2 | [Bracket with FEM comparison](02_bracket_fem/) | stress, deflection, natural frequency | `fem` |
| 3 | [Milled plate](03_cam_plate/) | CAM job up to GRBL G-code | `cam` |
| 4 | [Garden house](04_bim_room/) | BIM elements, IFC export and import | `bim` |
| 5 | [Vise](05_vise/) | assembly, joints, moving jaw, collisions, parts list | none |
| 6 | [Flange step by step](06_step_by_step/) | one picture per modelling step, animation | none |
| 7 | [Cycloidal drive 19:1](07_cycloidal_drive/) | 71 components, fits, drawings, parts list, exploded view, milling, FEM | `cam`, `fem` (only for `cam.py`, `fem.py`) |
| 8 | [Two-speed gearbox](08_two_speed_gearbox/) | helical involute gears, shafts, bearings, tooth root FEM | `fem` (only for `fem.py`) |
| 9 | [Gear shafts](09_gear_shaft/) | shaft and gear design, bearings, check, drawing | `gear`, `drivetrain` |
| 10 | [Planetary set and drive wheels](10_planetary_and_wheels/) | planetary gears, sprocket, pulleys, spline, rack | `gear` |
| 11 | [Furniture](11_furniture/) | cabinets, joints, cut list, sheet layout | `woodwork`, `cam` |
| 12 | [House](12_house/) | floor plan, stair, roof frame, IFC | `carpentry`, `bim` |
| 13 | [Steel canopy](13_steel_canopy/) | profiles, plates, bolted splices, saw list | `steelwork` |
| 14 | [Four cylinder engine](14_inline_four/) | crank drives, camshaft, clearance check | `engine` |
| 15 | [Poppet and ball valve](15_valves/) | valve design, sections at three openings | `valve` |
| 16 | [Motor drive](16_motor_drive/) | NEMA and IEC motors, coupling, bearings | `emotor`, `drivetrain`, `gear` |
| 17 | [Springs and seals](17_springs_and_seals/) | three spring types, O-ring grooves | `springs` |
| 18 | [3D printing](18_3d_printing/) | print check, orientation, fits, split, test pieces | `printing` |
| 19 | [Laser cut box](19_laser_cut_box/) | finger joints, DXF/SVG, kerf test | `laser` |
| 20 | [Roof shapes and stairs](20_roofs_and_stairs/) | six roof forms, three stairs | `carpentry` |

## Run

1. Install the package and the addon, then start FreeCAD 1.1 or 26.3 (see the [main README](../README.md)).
2. From the repository root, with the Python that has `freecad-mcp-server` installed:

```powershell
python demos/01_enclosure/run.py
```

Options: `--port` (default 9875) and `--out <folder>` (default: a new temporary folder; its path is printed at the end).

Each demo creates new documents and leaves them open, so you can look at them. It does not change other documents. Running a demo a
second time creates further documents.

Demos 9 to 20 need the server and addon from this repository state (their tool groups are not in a release yet) and were tested with
FreeCAD 1.1.4 only. Demos 1 to 8 were tested on Windows 11 with FreeCAD 1.1.4 and 26.3.0. The prompts in the demo pages were not tested with an AI model; a model may build
the parts in another way than the script.
