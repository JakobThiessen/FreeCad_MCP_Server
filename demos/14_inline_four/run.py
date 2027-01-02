"""Demo 14: the moving parts of an inline four with camshaft, turned through its cycle and checked. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

CRANK = dict(bore=80, stroke=70, rod_length=120)
PITCH = 112  # cylinder spacing along the crank axis (Y)
# crank angle (0..720, 0 = firing top dead centre of cylinder 1) at which each cylinder fires
FIRING = (0, 540, 180, 360)
TIMING = {"intake": (350, 580), "exhaust": (140, 370)}  # open and closed, crank degrees after firing
CAM = dict(base_radius=18, lift=9, rise_angle=60, fall_angle=60, roller_radius=8)
COLOURS = {"crankshaft": (0.42, 0.45, 0.50), "rod": (0.85, 0.55, 0.15), "piston": (0.72, 0.74, 0.78),
           "wrist_pin": (0.30, 0.30, 0.33), "liner": (0.45, 0.65, 0.85)}


async def demo(cad):
    async def paint(name, colour):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    cad.step("calculate one cylinder: 352 cm3, forces at 5000 rpm")
    design = await cad("crank_design", speed_rpm=5000, reciprocating_mass_kg=0.5, clearance_volume_cm3=39, cylinders=4, **CRANK)
    print(f"  {design['displacement_cm3']:.0f} cm3 per cylinder")
    cam = await cad("camshaft_design", speed_rpm=2500, **CAM)
    print(f"  cam: largest pressure angle {cam['maximum_pressure_angle']:.1f} degrees")
    valves = [{"name": name, "opens": a, "closes": b, "lift": CAM["lift"]} for name, (a, b) in TIMING.items()]
    result = await cad("piston_valve_check", clearance_mm=9, valves=valves, **CRANK)
    print(f"  intended timing, 9 mm clearance: {'free' if result['free'] else 'collision'}, "
          f"smallest gap {min(v['smallest_gap_mm'] for v in result['valves']):.1f} mm")
    wrong = [{"name": "intake", "opens": 250, "closes": 480, "lift": CAM["lift"]}]
    result = await cad("piston_valve_check", clearance_mm=1, valves=wrong, **CRANK)
    print(f"  intake 100 degrees early, 1 mm clearance: {'free' if result['free'] else 'the valve hits the piston'}")

    doc = (await cad("create_document", name="Demo_Inline_Four"))["name"]
    cad.step("inline four with one crankshaft: pistons, rods and cylinder liners")
    engine = await cad("crank_inline_create", doc_name=doc, cylinders=4, spacing=PITCH, **CRANK)
    print(f"  {engine['displacement_cm3']:.0f} cm3, crank pins at {engine['phases']} degrees")
    for part, name in engine["parts"].items():
        await paint(name, COLOURS[part.rstrip("0123456789")])

    cad.step("camshaft with one intake and one exhaust cam per cylinder, above the cylinders")
    lobes = []
    for cylinder, fires in enumerate(FIRING):
        for offset, (opens, closes) in zip((-30, 12), TIMING.values()):
            # the cam turns at half crank speed; its nose points down when the valve is fully open
            lobes.append({"position": cylinder * PITCH + offset + 50, "phase": 180 - (fires + (opens + closes) / 2) / 2 % 360})
    camshaft = await cad("camshaft_create", doc_name=doc, width=18, position=[0, -50, 265], direction=[0, 1, 0],
                         lobes=lobes, name="Camshaft", **CAM)
    await paint(camshaft["name"], (0.80, 0.22, 0.16))

    cad.step("turn the crankshaft: collision check over a whole turn, then a picture at several angles")
    result = await cad("crank_set_angle", doc_name=doc, crank_name=engine["name"], angle=0, sweep=True)
    if result["collisions_over_a_turn"]:
        raise _demo.DemoError(f"collision: {result['collisions_over_a_turn']}")
    for number, turn in enumerate((60, 120), 1):
        await cad("crank_set_angle", doc_name=doc, crank_name=engine["name"], angle=turn)
        await cad.picture(doc, f"{number}_crank_{turn}.png", direction=[-0.8, 0.5, -0.35])
    await cad.picture(doc, "3_side.png", view="right")

    cad.step("animation: one cycle, two turns of the crankshaft and one of the camshaft")
    cam_turn = await cad.spinner(doc, camshaft["name"], "y", [0, -50, 265])

    async def pose(number):
        await cad("crank_set_angle", doc_name=doc, crank_name=engine["name"], angle=10 * number)
        await cam_turn(5 * number)

    await cad.gif("motion.gif", doc, 72, pose, ms=50, direction=[-0.8, 0.5, -0.35])

    cad.step("files")
    await cad("save_document_safe", doc_name=doc, path=cad.path("inline_four.FCStd"))
    await cad("export_step", doc_name=doc, path=cad.path("inline_four.step"),
              obj_names=[*engine["parts"].values(), camshaft["name"]])


if __name__ == "__main__":
    _demo.run(demo, "Demo 14: inline four", toolsets="all,engine")
