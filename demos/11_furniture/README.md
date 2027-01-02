# Demo 11: furniture with cut list

![drawers opening and closing](motion.gif)

![raw board for the router](milling.png)

![three cabinets, drawers open](preview.png)

![sheet layout](layout.png)

Three units from birch plywood: a door unit, a drawer unit and a bookcase. The demo first compares how far a shelf would sag, builds every
board as its own solid, checks for collisions, adds dowels, cam fittings and dovetails, creates a cut list and draws the parts on the raw boards.
The drawer unit also gets biscuits, hole distances are checked, and the 18 mm boards of the door unit become a CNC router job
with G-code (`wood_milling_create`, `cam_check`, `cam_export_gcode`).

Tool groups: `woodwork`, `cam`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/11_furniture/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, pictures, `cut_list.pdf` (door unit), `furniture.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Design a sideboard, a drawer unit and a bookcase from birch plywood, check the shelf sag and give me a cut list and sheet layout.

**Limits:** The sag is an estimate. The sheet layout is drawn with boxes; check grain direction and saw kerf before cutting. The G-code is not tried on a machine; holes in board edges need a jig.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
