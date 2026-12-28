# Demo 4: garden house with BIM and IFC

![Demo 4: garden house with BIM and IFC](preview.png)

Floor slab, four walls, a door, two windows and a gable roof inside project, site, building and level. The script reports the
wall volume, exports IFC and reads the file back with one object per element. Needs the `bim` tool group (switched on by the script).

```powershell
python demos/04_bim_room/run.py
```

**Result files:** two pictures, `house.ifc`, `house.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Model a garden house 5 x 3.5 m: floor slab, four walls 24 cm thick and 2.6 m high, a door, two windows and a gable roof with
> 30 degrees. Tell me the wall volume and export it as IFC.

**Limits:** the gable triangles under the roof are open. Imported IFC elements are not parametric walls or windows.
