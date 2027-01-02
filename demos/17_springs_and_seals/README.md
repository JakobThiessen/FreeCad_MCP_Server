# Demo 17: springs and O-ring grooves

![compression spring being compressed](motion.gif)

![compression, extension and torsion springs](preview.png)

![section through seal grooves](seals.png)

A compression spring is calculated for two load points and built free and installed, next to an extension and a torsion spring.
O-ring groove dimensions are calculated and cut into a piston and a cover face.

Tool group: `springs`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/17_springs_and_seals/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, pictures, `springs.FCStd`, `seals.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Calculate a compression spring for two load points, build it, and add O-ring grooves to a piston.

**Limits:** Calculated values are estimates; verify against the spring and seal supplier.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
