# Demo 12: house from floor plan to roof

![house with roof timbers](preview.png)

![floor plan section](floor_plan.png)

Five rooms and eleven openings become walls, doors and windows in one `floor_plan_create` call. A winder stair with a half turn is built by `stair_create`, which also reports the opening in the upper floor.
A first timber size fails the estimate and is enlarged, then the roof frame with collar beams and gable walls is built. A gable dormer and two roof windows are added, battens and
insulation are laid with a quantity list, and the timber list and an IFC file of the walls follow.

![roof build-up](covered.png)

Tool groups: `carpentry`, `bim`. The demo needs the server and addon from this repository state; these tool groups are not in a release yet.

```powershell
python demos/12_house/run.py
```

**Result files:** pictures, `timber_list.pdf`, `house.ifc`, `house.FCStd`.

**Try it with an AI assistant** (not tested with a model):

> Draw a one-storey house of about 8.5 x 8 m with five rooms, a stair to the attic and a 38 degree gable roof, and list the timbers.

**Limits:** The timber check is an estimate, not a structural proof. The posts under the ridge purlin exist only in the calculation, not in the model. Outer wall corners show a notch in the plan view. Both roof windows are on one slope because `roof_covering_create` fails with a dormer and a window on the same side.

Tested on Windows 11 with FreeCAD 1.1.4. Options: `--port`, `--out` (see the [demo overview](../README.md)).
