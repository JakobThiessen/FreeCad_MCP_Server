# Demo 9: gear shafts

![the gear stage turning](motion.gif)

![two gear shafts with bearings](preview.png)

A single reduction stage designed from the load: both shafts are calculated first (`shaft_design`), bearings are selected and the gear
pair is designed. Then each shaft is built with gear, bearings, key, retaining rings and spacer, checked for seating and overlaps,
and the pair is checked for collisions while rolling. A drawing of the output shaft gets its step table.

Tool groups: `gear`, `drivetrain`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/09_gear_shaft/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, `gearbox` pictures, `output_shaft.pdf`, `shafts_and_gears.step`, `gear_shaft.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Design a gear stage with two shafts for my motor, choose bearings, build all parts and give me a drawing of the output shaft.

**Limits:** The strength figures are estimates, not a proof. There is no housing.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
