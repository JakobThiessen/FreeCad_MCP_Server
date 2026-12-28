# Demo 3: milled plate to G-code

![Demo 3: milled plate to G-code](preview.png)

A plate with four holes and a pocket. The script creates a CAM job with pocket, drilling and contour with holding tags,
checks it, exports GRBL G-code and takes a picture of the toolpaths. Needs the `cam` tool group (the script switches it on).

```powershell
python demos/03_cam_plate/run.py
```

**Result files:** `plate_1_T1.nc`, `plate_2_T2.nc`, `plate_3_T1.nc` (one program per tool), `toolpaths.png` (cutting moves green, rapid moves red), `plate.png`, `plate.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Make a plate 100 x 60 x 10 mm with four 6 mm holes and a pocket 4 mm deep. Create the milling program for GRBL with a 5 mm
> end mill, a 6 mm drill and holding tags, and check it.

**Limits:** **the G-code is not machine-checked.** GRBL has no tool change, so the export writes one program per tool: run them in order,
change the tool before each one, set the Z zero again, and check tools, feeds, clamping and zero point yourself.
