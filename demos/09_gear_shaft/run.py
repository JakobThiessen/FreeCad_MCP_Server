"""Demo 9: a one stage spur gearbox (i = 2), calculated, built, assembled and checked. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

LAYSHAFT = [0, 0, -60]  # the shafts lie along X; the wheels mesh at a centre distance of 2 x (20 + 40) / 2 = 60 mm


def layout(diameter, bearing, torque, mesh_angle, teeth, key_angle):
    """Retaining ring, bearing, spacer, wheel, collar, bearing, retaining ring."""
    return dict(
        segments=[{"diameter": diameter, "length": 36}, {"diameter": diameter + 8, "length": 8},
                  {"diameter": diameter, "length": 16}],
        features=[{"type": "circlip_groove", "position": 2, "side": "after"},
                  {"type": "keyway", "position": 17, "length": 18, "angle": key_angle},
                  {"type": "circlip_groove", "position": 56, "side": "before"},
                  {"type": "center_bore", "end": "both"}],
        supports=[{"position": 8, "bearing": bearing}, {"position": 50, "bearing": bearing}],
        loads=[{"type": "gear", "position": 26, "module": 2, "teeth": teeth, "angle": mesh_angle, "torque_nm": torque},
               {"type": "torque", "position": 0 if torque < 0 else 60}])


INPUT = layout(20, "6004", -50, 0, 20, 0)
OUTPUT = layout(25, "6005", 100, 180, 40, 175.5)  # the key angle sets the tooth phase of the big wheel
COLOURS = {"shaft": (0.72, 0.74, 0.78), "part": (0.93, 0.68, 0.20), "bearing": (0.20, 0.42, 0.68), "key": (0.85, 0.15, 0.12),
           "circlip": (0.12, 0.12, 0.12), "spacer": (0.45, 0.70, 0.45)}


async def demo(cad):
    async def paint(name, role):
        r, g, b = COLOURS[role]
        await cad("set_color", doc_name=doc, obj_name=name, r=r, g=g, b=b)

    cad.step("calculate both shafts before anything is drawn")
    for title, shaft in (("input", INPUT), ("output", OUTPUT)):
        result = await cad("shaft_design", speed_rpm=1450 if title == "input" else 725, **shaft)
        print(f"  {title} shaft: lowest safety {result['lowest_safety']:.1f}, largest deflection "
              f"{result['maximum_deflection']['mm'] * 1000:.1f} um, bearing life {result['bearings'][0]['life']['life_hours']:.0f} h")
    choice = await cad("bearing_select", bore_diameter=20, radial_load_n=3000, speed_rpm=1450, required_hours=1200)
    print(f"  20 mm bore, 3 kN, 1200 h: the smallest bearing that is enough is {choice['recommended']}")
    gears = await cad("gear_design", module=2, teeth1=20, teeth2=40, width=20, torque_nm=50, speed_rpm=1450)
    print(f"  gear pair 20/40, module 2: centre distance {gears['mesh']['centre_distance']:.1f} mm")

    doc = (await cad("create_document", name="Demo_Gear_Shaft"))["name"]
    shafts, wheels, trains = [], [], []
    for index, (title, shaft) in enumerate((("Input shaft", INPUT), ("Output shaft", OUTPUT))):
        cad.step(f"{title.lower()}: shaft, gear, bearings, key, retaining rings and spacer")
        made = await cad("shaft_create", doc_name=doc, name=title, direction=[1, 0, 0],
                         position=[0, 0, 0] if index == 0 else LAYSHAFT, **shaft)
        shafts.append(made["name"])
        await paint(made["name"], "shaft")
        wheel = await cad("gear_create", doc_name=doc, module=2, teeth=20 * (index + 1), width=20,
                          bore_diameter=20 + 5 * index, keyway=True, name=f"Gear {20 * (index + 1)}")
        wheels.append(wheel["name"])
        mounted = await cad("shaft_mount", doc_name=doc, shaft_name=made["name"],
                            parts=[{"obj_name": wheel["name"], "position": 16}],
                            spacers=[{"position": 14, "length": 2, "outer_diameter": 26 + 5 * index}])
        for item in mounted["mounted"]:
            await paint(item["name"], item["role"])
        trains.append([made["name"], wheel["name"], *(item["name"] for item in mounted["mounted"])])

    cad.step("check: every part seated, held and free of overlaps; the teeth roll without collision")
    for name in shafts:
        report = await cad("shaft_check", doc_name=doc, shaft_name=name)
        print(f"  {name}: {'ok' if report['ok'] else report['problems']}, {len(report['parts'])} mounted parts")
    mesh = await cad("gear_check", doc_name=doc, gear1_name=wheels[0], gear2_name=wheels[1])
    print(f"  gear pair fits: {mesh['fits']}")
    await cad.picture(doc, "1_gearbox.png", direction=[-0.7, 1, -0.55])
    await cad.picture(doc, "2_from_front.png", view="front")
    await cad.picture(doc, "3_gears.png", view="left")

    cad.step("animation: two turns of the input shaft, one of the output shaft")
    turns = []
    for train, centre, ratio in zip(trains, ([0, 0, 0], LAYSHAFT), (1.0, -0.5)):
        turns += [(await cad.spinner(doc, name, "x", centre), ratio) for name in dict.fromkeys(train)]

    async def pose(number):
        for turn, ratio in turns:
            await turn(ratio * 6 * number)

    await cad.gif("motion.gif", doc, 120, pose, ms=40, direction=[-0.7, 1, -0.55])

    cad.step("drawing of the output shaft with its step table")
    table = await cad("shaft_data_table", doc_name=doc, shaft_name=shafts[1])
    page = (await cad("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="Drawing"))["name"]
    await cad("techdraw_create_view", doc_name=doc, page_name=page, source_names=[shafts[1]], direction=[0, 0, 1],
              x=148, y=165, scale=1.8, name="ShaftView")
    await cad("techdraw_create_bom_table", doc_name=doc, page_name=page, bom_name=table["name"],
              cell_range=table["cell_range"], x=125, y=100, row_height=5.5, text_size=2.3)
    await cad("techdraw_export_page", doc_name=doc, page_name=page, format="pdf", path=cad.path("output_shaft.pdf"))

    cad.step("files")
    await cad("exchange_export", doc_name=doc, obj_names=[*shafts, *wheels], path=cad.path("shafts_and_gears.step"),
              options={"format": "step", "step_schema": "AP214"})
    await cad("save_document_safe", doc_name=doc, path=cad.path("gear_shaft.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 9: gear shafts", toolsets="all,gear,drivetrain")
