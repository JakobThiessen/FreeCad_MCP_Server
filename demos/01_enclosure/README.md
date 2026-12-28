# Demo 1: parametric enclosure

![Demo 1: parametric enclosure](preview.png)

An electronics enclosure with lid, screw posts and a cable opening. All main sizes are variables: the script changes length and
height, and the case, posts, lid and drawing follow. Uses only the default tools.

```powershell
python demos/01_enclosure/run.py
```

**Result files:** three pictures, `drawing.pdf` (front, top and side view with length and height), `case.stl`, `lid.stl`, `enclosure.step`,
`enclosure.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Design an electronics enclosure 100 x 60 x 30 mm with 2 mm walls, rounded corners, four screw posts, a cable opening in the
> front and a matching lid. Keep the sizes in a VarSet. Then make it 130 mm long and 40 mm high, make a drawing and export STL.

**Limits:** the cable opening keeps its place relative to the front wall and is not driven by a variable. The lid lies above the case
and has no snap fit. Print fit was not tested on a printer.
