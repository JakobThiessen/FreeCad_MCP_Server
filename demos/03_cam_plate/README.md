# Demo 3: milled plate to G-code

![Demo 3: milled plate to G-code](preview.png)

A plate with four holes and a pocket. The script creates a CAM job with pocket, drilling and contour with holding tags,
checks it, exports GRBL G-code and draws the cutting moves. Needs the `cam` tool group (the script switches it on).

```powershell
python demos/03_cam_plate/run.py
```

**Result files:** `plate.nc`, `toolpaths.svg` (top view drawn from the G-code; the drill holes are circles), `plate.png`, `plate.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Make a plate 100 x 60 x 10 mm with four 6 mm holes and a pocket 4 mm deep. Create the milling program for GRBL with a 5 mm
> end mill, a 6 mm drill and holding tags, and check it.

**Limits:** **the G-code is not machine-checked.** It uses two tools, and GRBL has no tool change: the file only comments it (`M6`), so the
machine would not stop. Add a pause (`M0`) or split the file, and check tools, feeds, clamping and zero point yourself.
