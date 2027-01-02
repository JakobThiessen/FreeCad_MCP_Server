# Demo 15: poppet and ball valve

![poppet valve opening](poppet.gif)

![ball valve turning](ball.gif)

![poppet valve section](preview.png)

![ball valve section](ball.png)

Flow and spring of a DN25 valve are calculated, then a poppet valve and a ball valve are built as separate parts and shown closed,
half open and open in section views.

Tool group: `valve`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/15_valves/run.py
```

The animation needs Pillow (`pip install pillow`); without it only the still pictures are written. It is made of single
pictures of posed parts, not a dynamic simulation, and adds several minutes to the run.

**Result files:** GIF, pictures, STEP and FCStd per valve.

**Try it with an AI assistant** (not tested with a model):

> Design a DN25 spring loaded valve and a ball valve for water and show them open and closed in section.

**Limits:** Flow values are estimates. No sealing or pressure strength proof.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
