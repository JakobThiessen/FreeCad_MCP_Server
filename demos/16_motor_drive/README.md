# Demo 16: motor drive

![coupling, shaft and pulley turning](motion.gif)

![NEMA23 motor drive](preview.png)

A NEMA23 motor on its bracket drives a 12 mm shaft on two 6001 bearings with a GT2 pulley through a coupling. Bearing blocks and base
plate come from Part tools, and the parts are checked for interference. A second document shows an IEC 71 B14 flange motor on an angle bracket.

Tool groups: `emotor`, `drivetrain`, `gear`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/16_motor_drive/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, pictures, `motor_drive.FCStd`, `iec_motor.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Mount a NEMA23 motor with a coupling on a shaft with two bearings and a belt pulley.

**Limits:** Motor and bearing data are typical values; check the part you buy. Bolts of the bearing blocks are not modelled.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
