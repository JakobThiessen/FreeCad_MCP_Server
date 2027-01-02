"""Demo 16: a stepper motor drive with bracket, clamp coupling and a bearing supported shaft with a belt pulley,
and an IEC flange motor on its bracket. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

MOTOR, MOUNT, COUPLING = (0.20, 0.21, 0.24), (0.72, 0.74, 0.78), (0.90, 0.45, 0.12)
SHAFT, BEARING, BLOCK, PULLEY, BASE = (0.80, 0.82, 0.85), (0.20, 0.42, 0.68), (0.45, 0.65, 0.45), (0.93, 0.70, 0.20), (0.52, 0.54, 0.56)
AXIS = -28.2  # height of the motor axis over the base plate (NEMA23 bracket)


async def demo(cad):
    async def paint(name, colour):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    async def part(tool, colour, **arguments):
        made = await cad(tool, doc_name=doc, **arguments)
        await paint(made["name"], colour)
        return made["name"]

    data = await cad("motor_data", size="NEMA23")
    cad.step(f"NEMA23 interface: pilot {data['pilot_diameter']} mm, shaft {data['shaft_diameter']} mm, screws {data['screw']}")
    doc = (await cad("create_document", name="Demo_Motor_Drive"))["name"]
    along = [0, -1, 0]  # the motor shaft points towards -Y, the foot of the bracket downwards
    motor = await part("motor_create", MOTOR, size="NEMA23", direction=along)
    mount = await part("motor_mount_create", MOUNT, size="NEMA23", style="bracket", thickness=6, slot_travel=6, direction=along)
    coupling = await part("coupling_create", COUPLING, bore1=data["shaft_diameter"], bore2=12, position=[0, -8, 0],
                          direction=along, outer_diameter=28, length=34)

    cad.step("driven shaft 12 mm on two 6001 bearings with a GT2 belt pulley")
    shaft = (await cad("shaft_create", doc_name=doc, position=[0, -29, 0], direction=along,
                       segments=[{"diameter": 12, "length": 105}],
                       supports=[{"position": 30, "bearing": "6001"}, {"position": 70, "bearing": "6001"}]))["name"]
    await paint(shaft, SHAFT)
    pulley = (await cad("gear_create_wheel", doc_name=doc, kind="pulley", profile="gt2", teeth=36, width=9,
                        bore_diameter=12))["name"]
    await paint(pulley, PULLEY)
    mounted = await cad("shaft_mount", doc_name=doc, shaft_name=shaft, parts=[{"obj_name": pulley, "position": 88}])
    for item in mounted["mounted"]:
        if item["role"] == "bearing":
            await paint(item["name"], BEARING)

    cad.step("two bearing blocks and a base plate from Part tools")
    low = AXIS - 6  # underside of the bracket foot
    blocks = []
    for index, y in enumerate((-63, -103), 1):
        block = (await cad("part_box", doc_name=doc, length=46, width=8, height=-low + 20, x=-23, y=y, z=low,
                           name=f"Block{index}"))["name"]
        bore = (await cad("part_cylinder", doc_name=doc, radius=14, height=8, name=f"Bore{index}"))["name"]
        await cad("set_placement", doc_name=doc, obj_name=bore, x=0, y=y + 8, z=0, rx=90, ry=0, rz=0)
        cut = (await cad("boolean_cut", doc_name=doc, base_name=block, tool_name=bore, name=f"BearingBlock{index}"))["name"]
        await paint(cut, BLOCK)
        blocks.append(cut)
    base = (await cad("part_box", doc_name=doc, length=110, width=205, height=8, x=-55, y=-130, z=low - 8,
                      name="BasePlate"))["name"]
    await paint(base, BASE)

    cad.step("check: motor against its bracket, coupling against the motor")
    for first, second in ((motor, mount), (motor, coupling), (shaft, coupling)):
        clash = await cad("check_interference", first={"document": doc, "object": first},
                          second={"document": doc, "object": second}, volume_tolerance=0.5)
        print(f"  {first} / {second}: {'overlap' if clash['interference'] else 'free'}")
    await cad.picture(doc, "1_drive.png", direction=[-0.9, 0.55, -0.55])
    await cad.picture(doc, "2_side.png", view="right")
    await cad("save_document_safe", doc_name=doc, path=cad.path("motor_drive.FCStd"))
    cad.step("animation: one turn of coupling, shaft and pulley")
    turning = [coupling, shaft, *(item["name"] for item in mounted["mounted"])]
    turns = [await cad.spinner(doc, name, "y", [0, 0, 0]) for name in dict.fromkeys(turning)]

    async def pose(number):
        for turn in turns:
            await turn(4 * number)

    await cad.gif("motion.gif", doc, 90, pose, ms=40, direction=[-0.9, 0.55, -0.55])

    doc = (await cad("create_document", name="Demo_IEC_Motor"))["name"]
    cad.step("IEC 71 flange motor B14 on an angle bracket, with a clamp coupling to a 19 mm shaft")
    await part("motor_create", MOTOR, size="IEC71", flange="B14", direction=along)
    await part("motor_mount_create", MOUNT, size="IEC71", flange="B14", style="bracket", thickness=10, direction=along,
               axis_height=110)
    await part("coupling_create", COUPLING, bore1=14, bore2=19, position=[0, -12, 0], direction=along)
    await part("part_cylinder", SHAFT, radius=9.5, height=80, name="DrivenShaft")
    shaft = (await cad("list_objects", doc_name=doc))
    shaft = (shaft["objects"] if isinstance(shaft, dict) else shaft)[-1]["name"]
    await cad("set_placement", doc_name=doc, obj_name=shaft, x=0, y=-38, z=0, rx=90, ry=0, rz=0)
    await cad.picture(doc, "3_iec.png", direction=[-0.9, 0.55, -0.45])
    await cad("save_document_safe", doc_name=doc, path=cad.path("iec_motor.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 16: motor drive", toolsets="all,emotor,drivetrain,gear")
