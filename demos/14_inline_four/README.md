# Demo 14: four cylinder engine

![crankshaft and camshaft turning](motion.gif)

![inline four with camshaft](preview.png)

One cylinder is calculated first, then an inline four with one crankshaft (`crank_inline_create`, pins at 0, 180, 180 and 0 degrees) with pistons, rods and
liners is built, plus a camshaft with eight cams. The piston to valve clearance is checked and the crankshaft is turned through a whole revolution.

Tool group: `engine`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/14_inline_four/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, pictures, `inline_four.step`, `inline_four.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Build an inline four with about 1.4 litres, turn the crankshaft and check that no piston hits a valve.

**Limits:** A geometry model, not a simulation. The camshaft has no followers or valves; valve clearance is calculated from the timing.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
