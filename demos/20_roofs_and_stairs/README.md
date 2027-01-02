# Demo 20: roof shapes and stairs

![six roof shapes](preview.png)

![three stairs](stairs.png)

Six timber roof frames from `roof_frame_create` (gable with collar beams, shed, hip, half hip, mansard, flat) and three stairs from
`stair_create`: straight and solid, quarter turn with winders, half turn with a landing. Each stair reports the opening it needs.

Tool group: `carpentry`. The demo needs the server and addon from this repository state; this tool group is not in a release yet.

```powershell
python demos/20_roofs_and_stairs/run.py
```

**Result files:** pictures, `stairs.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Show me a hip roof and a mansard roof for a house of 7 x 8 m, and a winder stair for a floor height of 2.8 m.

**Limits:** Frames only, no structural calculation. Check the stair against your building rules.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
