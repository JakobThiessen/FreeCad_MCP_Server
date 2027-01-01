# Demos

Six small examples and two large ones. Each script talks to FreeCAD only through the MCP tools, the same way an AI assistant does. German version: [README.de.md](README.de.md).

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

## Run

1. Install the package and the addon, then start FreeCAD 1.1 or 26.3 (see the [main README](../README.md)).
2. From the repository root, with the Python that has `freecad-mcp-server` installed:

```powershell
python demos/01_enclosure/run.py
```

Options: `--port` (default 9875) and `--out <folder>` (default: a new temporary folder; its path is printed at the end).

Each demo creates new documents and leaves them open, so you can look at them. It does not change other documents. Running a demo a
second time creates further documents.

Tested on Windows 11 with FreeCAD 1.1.4 and 26.3.0. The prompts in the demo pages were not tested with an AI model; a model may build
the parts in another way than the script.
