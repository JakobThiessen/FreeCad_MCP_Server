# Demo 8: two-speed countershaft gearbox

A machine tool gearbox, 11 kW at 1500 1/min, with six helical involute gears (m_n = 2.5, 15 degrees), shafts, bearings, sliding
sleeve, shift rod and a simplified housing, followed by a tooth root FEM. The gear data, centre distance (100.939 mm) and loads
come from the public design task
[DA_two_speed_countershaft_gearbox](https://github.com/maxileutschafft/WatchYourStep-code/blob/main/tasks/DA_two_speed_countershaft_gearbox/task.md)
of the WatchYourSTEP benchmark (TU Munich). Everything else (layout, bearings, shafts, housing) is a choice of this demo.

![motion](motion.gif)

![gearbox](preview.png)

## Run

The gear booleans take minutes, longer than the default limits. Start FreeCAD with a longer GUI limit:

```powershell
$env:FREECAD_MCP_GUI_TIMEOUT_SECONDS = "3600"; & "C:\Program Files\FreeCAD 1.1\bin\FreeCAD.exe"
```

Then, from the repository root:

```powershell
python demos/08_two_speed_gearbox/run.py
```

```powershell
python demos/08_two_speed_gearbox/fem.py
```

```powershell
python demos/08_two_speed_gearbox/strength.py
```

The motion GIF needs Pillow and the `--out` folder of `run.py` (it reads `gearbox.FCStd` there, about half an hour):

```powershell
python demos/08_two_speed_gearbox/animation.py --out <folder of run.py>
```

`run.py` builds the model (about 15 to 25 minutes, almost all of it for the gears), checks that the three gear pairs do not overlap and
saves `gearbox.FCStd`. `fem.py` (tool group `fem`, CalculiX and Gmsh) computes the tooth root of four gears. `strength.py` needs
no FreeCAD. Options: `--port`, `--out` (see the [demo overview](../README.md)).

Tested on Windows 11 with FreeCAD 1.1.4 and the server version 2.10.0.

## Motion

`animation.py` poses triangulated copies of the parts frame by frame with the real ratios (2nd speed 1.25, 1st speed 3.21) and
moves sleeve, fork and rod by 10 mm. It is a kinematic display: no contact or dynamics are computed, and the sleeve has no
internal dog teeth yet, so it passes through the dog lugs.

## Results

Tooth root, FEM, nominal torque, load at the outer point of single tooth contact, finest mesh (0.4 mm):

| Gear | Torque | von Mises | change against 0.6 mm |
|---|---|---|---|
| 1A, z = 25 | 70 Nm | 125 MPa | 2 % |
| 2B, z = 31 (1st speed) | 148.5 Nm | 166 MPa | 2 % |
| 3B, z = 29 (2nd speed) | 87.9 Nm | 128 MPa | 2 % |
| 3A, z = 47 (1st speed) | 225 Nm | 155 MPa | -1 % |

With assumed load factors (K = 1.72) and case hardened 16MnCr5 the tooth root safety is about 1.9 or more, the flank safety from
the hand calculation 1.7 to 1.9. The teeth are not the weak point.

![tooth root of gear 2B](fem.png)

Gear 2B at the finest mesh, undeformed; the peak sits in the fillet. The picture is `fem_show_results` (isometric view) of the
result saved by `fem.py`; title and colour bar were added afterwards.

Limits of the numbers:

- FEM uses straight-toothed virtual gears (z / cos^3 beta) and five-tooth sectors. The peak is on the compression side of the
  fillet; a standard (ISO 6336) uses the tension side.
- No contact FEM: flank pressure, load distribution across the face, shaft deflection and dynamics are not computed.
- Bearing ratings are typical catalogue values; check them for the part you buy.

## Not ready for production

This is a demonstration, not a design release. Missing: fits, tolerances, surface and heat treatment data, drawings, shaft and
key strength, axial location of the gears and bearings, oil supply to the needle bearings, sealing details, thrust washers,
screws, and a check that the dog clutch (straight flanks) stays engaged under load. The pinions 1A and 2B are separate bodies
here (the task makes them integral with their shafts). The housing cannot be assembled as modelled: it is one closed box without
a split.

A deep groove ball bearing 6002 as pilot bearing between input and output shaft would reach only about 900 h of the required
15000 h; the demo therefore uses a needle cage (C of at least 14.5 kN needed).
