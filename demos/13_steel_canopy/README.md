# Demo 13: steel canopy

![steel canopy with three frames](preview.png)

Three frames from HEA 160 columns with base and cap plates and IPE 200 beams in two halves with a bolted splice, SHS purlins and angle
bracing. `steel_check` checks bolt distances, spanner room and collisions. The saw list with plates, bolts, weight (about 1.5 t) and
paint area is placed on a drawing.

Tool group: `steelwork`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/13_steel_canopy/run.py
```

**Result files:** pictures, `saw_list.pdf`, `canopy.step`, `canopy.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Design a small steel canopy with three frames, bolted splices and bracing, check the bolt distances and give me a saw list.

**Limits:** No structural calculation. The connections are geometry only.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
