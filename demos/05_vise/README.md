# Demo 5: vise assembly

![Demo 5: vise assembly](preview.png)

![The jaw closing, checked at 17 positions](motion.gif)

Four parts (base with fixed jaw, moving jaw, spindle, handle) as an assembly with a slider and two fixed joints. The script
opens and closes the vise, checks for overlapping parts (also along the motion, saved as an animation), makes an exploded view and writes a bill of materials. Default tools only.

```powershell
python demos/05_vise/run.py
```

**Result files:** pictures open, closed and exploded, `motion.gif`, `parts_list.csv`, `vise.FCStd`, `vise_parts.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Build a small vise from a base with fixed jaw, a sliding jaw, a spindle and a handle as an assembly. Show it open and closed,
> check for collisions and give me an exploded view and a parts list.

**Limits:** the spindle has no thread and turning it does not move the jaw; the jaw is positioned directly. The collision check looks at
discrete positions only; a thin part could pass between two of them.
