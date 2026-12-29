# Demo 7: a 19:1 cycloidal drive for a NEMA 23 motor

![The drive being put together, then running](preview.gif)

A complete gearbox: 22 different parts (10 to be made, 12 bought), 71 components, manufacturing drawings, a parts list, milling
programs and a strength calculation. Everything is made through the MCP tools, no FreeCAD script is involved.

One motor turn moves the discs on by one lobe, so 19 motor turns give one output turn in the other direction. The two discs are the
same part, mounted half a turn apart. Housing 120 mm in diameter, 79 mm long without the motor.

![Exploded view](exploded.png)

```powershell
python demos/07_cycloidal_drive/run.py --out C:\work\drive
python demos/07_cycloidal_drive/drawings.py --parts C:\work\drive\drive_parts.FCStd --out C:\work\drive
python demos/07_cycloidal_drive/cam.py --out C:\work\drive
python demos/07_cycloidal_drive/fem.py --out C:\work\drive
```

`run.py --gif` also records the animation (needs Pillow). `cam.py` needs the tool group `cam`, `fem.py` the group `fem`; the
scripts ask for them on their own.

| File | Makes |
|---|---|
| `design.py` | all sizes, the disc profile, the pose of every part at a motor angle |
| `parts.py`, `bom.py` | the parts, their numbers, materials and standards |
| `assembly.py`, `run.py` | assembly, collision check, check of the mounting ways, parts list, exploded view, STEP files |
| `drawings.py` | nine sheets (PDF) with ISO 286 fits, geometric tolerances, sections and details, in German |
| `cam.py` | GRBL programs for the disc, the ring and the inner side of the plate |
| `fem.py` | stress in the output pins and the flange |

## What is checked

- Every made part is one valid solid.
- No two parts overlap in three motor positions.
- **Mounting ways:** every group of parts is moved back along the way it is mounted. An independent review of the first version found
  a bearing that sat perfectly in its place but could not get there, because the hub of the shaft was too thick. A collision check of
  the finished assembly cannot see that.

## Order of assembly

1. Press the 20 housing pins and the two dowels into the plate, put on the ring and one thrust washer.
2. Press the bearings 6804 into the discs, 0.5 mm below the face on both sides (the collar of the shaft is 3 mm thick, the gap between
   the discs only 2). Shaft: disc A from the motor side, two thrust washers, disc B from the output side. The marks on the
   discs point in opposite directions.
3. Lower the shaft with both discs between the pins, then the fourth thrust washer.
4. Output flange: set the six pins down to the bottom with retaining compound (type Loctite 648), then the
   bearing 608, both 6814 with the spacer rings, and the circlip.
5. Put the flange into the cover, then both onto the ring. Eight M5 screws, then the retainer.
6. Motor last: first turn the shaft from below until both set screws can be seen through the holes in the plate, then fit the motor and
   tighten them with a long 2 mm key.

Before step 4, with both 6814 loose in the cover: grind the two spacer rings together until the outer ring of the upper bearing stands
0.05 to 0.10 mm proud of the cover. Ball bearings may be narrower than their nominal width, and the retainer has to clamp them.

## Limits

- **Nobody has built it.** It is a worked example, not a released product. Have the drawings checked before you cut metal.
- Assumed: 1.9 Nm motor torque and 75 % efficiency, which gives 27 Nm at the output. The strength calculation is linear, without
  bearings, press fits, shocks or fatigue, and is no strength approval.
- Play: about 0.05 mm at the disc profile and at the output pins, roughly 0.3 to 0.4 degrees at the output (estimate). The circlip
  leaves 0.15 to 0.4 mm axial play (estimate).
- The circlip reaches beyond the inner ring of the bearing 6814. Check that the seal of the bearing you buy lies deep enough.
- With all tolerances at their limit the two dowels can jam by about 0.04 mm; ream the holes together then.
- The G-code never ran on a machine and was not simulated with clamps. Not included: the motor side of the plate, its radial holes
  and all turned parts.
- The two discs push the shaft with about 126 N against the front bearing of the motor at full torque (estimate); check its data sheet.
- Use grease; the drive is not sealed and the two set screw holes are open.
