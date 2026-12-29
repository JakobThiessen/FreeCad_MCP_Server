# Demo 6: a flange step by step

![The flange being built, one step per picture](preview.gif)

A steel flange in six steps: plate, hub, bore, bolt circle with counterbores, chamfer, result. The script saves a picture after
every step; with Pillow installed it also joins them to `steps.gif`. Default tools only.

```powershell
python demos/06_step_by_step/run.py
```

**Result files:** `step_1.png` to `step_6.png`, `steps.gif` (only with Pillow), `flange.FCStd`.

**Try it with an AI assistant** (with the MCP server connected, instead of the script):

> Make a flange: plate 120 x 14 mm, hub 60 x 30 mm, 32 mm bore, six M8 counterbored holes on a 90 mm circle, 2 mm chamfer on the
> rim. Show me a picture after every step.

**Limits:** the sizes are fixed numbers in the script, not variables.
