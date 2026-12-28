# Demo 4: garden house with BIM and IFC

![Demo 4: garden house with BIM and IFC](preview.png)

Plinth, four walls, a glass door and a window on every side with sill boards, a gable roof with closed gables, gutters,
chimney, steps and garden inside project, site, building and level. The script reports the wall volume, exports IFC and
reads the file back with one object per element. Needs the `bim` tool group (switched on by the script).

```powershell
python demos/04_bim_room/run.py
```

**Result files:** two pictures, `house.ifc`, `house.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Model a garden house 5 x 3.5 m with walls 24 cm thick and 2.6 m high. Make it look like a real house: door, windows on
> every side, gable roof, and everything else you would expect. Show it from all sides and export it as IFC.

**Limits:** one colour per window (glass and frame alike); gutters, chimney and garden are simple bodies. Imported IFC
elements are not parametric walls or windows.
