# Demo 18: design for 3D printing

![part ready to print](preview.png)

![rail split with dowels](split.png)

A mounting foot is checked and turned so that it needs no support, then gets loose screw holes, a heat set insert and a chamfer against
elephant's foot. A 380 mm rail that does not fit the bed is split with two dowels, a second one with a sliding dovetail. Finally, test pieces for the printer profile are created.

Tool group: `printing`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/18_3d_printing/run.py
```

**Result files:** pictures, `foot.stl`, `foot.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Check this part for FDM printing in PETG, turn it into the best position and prepare the holes for heat set inserts.

**Limits:** Fits depend on the printer; print the test pieces first. No slicing is done.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
