"""Demo 15: an angle seat valve and a ball valve, calculated, opened step by step and shown in section. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

COLOURS = {"body": (0.80, 0.62, 0.25), "cap": (0.62, 0.45, 0.18), "moving": (0.75, 0.77, 0.80), "spring": (0.20, 0.42, 0.68),
           "handle": (0.80, 0.18, 0.14)}


async def demo(cad):
    async def paint(parts, doc):
        for part, name in parts.items():
            r, g, b = COLOURS[part]
            await cad("set_color", doc_name=doc, obj_name=name, r=r, g=g, b=b)

    cad.step("calculate before building: DN25, water, 1 bar pressure drop, spring holds 4 bar")
    design = await cad("valve_design", dn=25, pressure_drop=1.0, closing_pressure=4)
    print(f"  poppet valve: Kv {design['kv_m3_h']:.1f} m3/h, flow {design['flow_m3_h']:.1f} m3/h, "
          f"spring wire {design['spring']['wire_diameter']} mm")
    ball = await cad("valve_design", dn=25, kind="ball", flow_m3h=8)
    print(f"  ball valve: Kv {ball['kv_m3_h']:.1f} m3/h, pressure drop at 8 m3/h {ball['pressure_drop_bar']:.3f} bar")

    views = (("poppet", "Demo_Seat_Valve", {"axis": "y", "offset": 0, "keep": "above"}, [0.25, 1.0, -0.25]),
             ("ball", "Demo_Ball_Valve", {"axis": "z", "offset": 0, "keep": "below"}, [0.35, 0.6, -0.75]))
    for kind, title, section, direction in views:
        doc = (await cad("create_document", name=title))["name"]
        cad.step(f"{kind} valve DN25 as separate parts, closed, half open and open")
        valve = await cad("valve_create", doc_name=doc, dn=25, kind=kind, closing_pressure=4)
        await paint(valve["parts"], doc)
        for number, opening in enumerate((0.0, 0.5, 1.0), 1):
            state = await cad("valve_set_opening", doc_name=doc, body_name=valve["name"], opening=opening)
            print(f"  opening {opening:.0%}: Kv {state['kv_m3_h']:.1f} m3/h, overlaps: {state['overlaps'] or 'none'}")
            await cad.picture(doc, f"{kind}_{number}_section.png", direction=direction, section=section)
        async def pose(number):
            opening = (number if number <= 12 else 24 - number) / 12
            await cad("valve_set_opening", doc_name=doc, body_name=valve["name"], opening=opening)

        await cad.gif(f"{kind}_motion.gif", doc, 24, pose, ms=90, direction=direction, section=section)
        await cad("valve_set_opening", doc_name=doc, body_name=valve["name"], opening=1.0)
        await cad.picture(doc, f"{kind}_4_outside.png", direction=[-0.55, 0.9, -0.5])
        await cad("export_step", doc_name=doc, path=cad.path(f"{kind}_valve.step"), obj_names=list(valve["parts"].values()))
        await cad("save_document_safe", doc_name=doc, path=cad.path(f"{kind}_valve.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 15: valves", toolsets="all,valve")
