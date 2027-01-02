# Demo 10: planetary set and drive wheels

![planetary set turning, ring held](motion.gif)

![planetary gear set](preview.png)

![sprocket, pulleys, spline, herringbone gear, rack](wheels.png)

A planetary set with sun 18, three planets 18 and ring 54 (module 2, ratio 4:1). All six meshes are checked for collisions and a carrier
with pins and shafts is added. A second document shows further drive elements: chain sprocket 08B, GT2 and HTD 5M pulleys, a spline
shaft with hub, a herringbone gear, and a pinion with rack.

Tool group: `gear`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/10_planetary_and_wheels/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, pictures, `planetary.step`, `planetary.FCStd`, `drive_wheels.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Build a planetary gear set with ratio 4:1 and three planets, check that nothing collides and add a planet carrier.

**Limits:** No strength calculation for the planetary set; the carrier is a simple body without bearings.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
