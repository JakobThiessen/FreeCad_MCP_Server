# Demo 19: laser cut box

![exploded view of the box](preview.png)

A finger jointed box of 180 x 110 x 70 mm from 3 mm plywood. Every plate is checked, then DXF and SVG cutting files are written with the
outlines corrected by half the kerf, plus a test strip to find the kerf of the own machine.

Tool group: `laser`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/19_laser_cut_box/run.py
```

**Result files:** pictures, `box.dxf`, `box.svg`, `kerf_test.dxf`, `laser_box.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Make a finger jointed box from 3 mm plywood and give me the cutting files for my laser.

**Limits:** Not tried on a real laser. Engraving and tabbed dividers are left out because of known problems in `laser_engrave` and `laser_tabs`.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
