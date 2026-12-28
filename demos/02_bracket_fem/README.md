# Demo 2: bracket in two wall thicknesses, compared with FEM

![Demo 2: bracket in two wall thicknesses, compared with FEM](preview.png)

An L bracket, fixed to a wall, carries 200 N. The script builds it with 4 mm and 8 mm walls, solves the static load and the
natural frequencies with CalculiX and writes a comparison table. Needs the `fem` tool group (the script switches it on).

```powershell
python demos/02_bracket_fem/run.py
```

**Result files:** `comparison.md`, a coloured stress picture per variant and the two FreeCAD files.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Build an L shaped shelf bracket (arm 80 mm, leg 60 mm, 30 mm wide), fix the back face and load the arm with 200 N downwards.
> Compare 4 mm and 8 mm steel by deflection, stress, mass and first natural frequency.

**Limits:** a teaching example, **not a strength approval**. Linear static and frequency analysis only; screws, weld and contact are not
modelled.
