"""Demo 13: a steel canopy with three frames, bolted connections, checks and the saw list. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

SPAN, BAY, EAVE = 6000, 3000, 3500
CAP = 12  # thickness of the plate on top of the columns
BEAM_Z = EAVE + CAP + 100  # axis of the IPE 200 on the cap plate
PURLIN_Z = BEAM_Z + 100 + 40  # axis of the SHS 80 on the beams
STEEL, PLATE, BRACE, PURLIN = (0.20, 0.33, 0.50), (0.92, 0.55, 0.12), (0.62, 0.64, 0.68), (0.72, 0.18, 0.14)


async def demo(cad):
    doc = (await cad("create_document", name="Demo_Steel_Canopy"))["name"]

    async def paint(name, colour):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    async def member(profile, start, end, colour=STEEL, **extra):
        made = await cad("steel_profile_create", doc_name=doc, profile=profile, start=start, end=end, **extra)
        await paint(made["name"], colour)
        return made["name"]

    async def plate(tool, colour=PLATE, **arguments):
        made = await cad(tool, doc_name=doc, **arguments)
        for name in made.get("plates", [made["name"]]):
            await paint(name, colour)
        if made["warnings"]:
            print(f"  note: {made['warnings']}")
        return made

    cad.step("three frames: HEA 160 columns on base plates, IPE 200 beams in two halves with a bolted splice")
    for index in range(3):
        y = index * BAY
        for x in (0, SPAN):
            column = await member("HEA 160", [x, y, 0], [x, y, EAVE], roll=90, name=f"Column {index + 1} x{x}")
            await plate("steel_end_plate", member_name=column, kind="base_plate", bolt="M16")
            await plate("steel_end_plate", member_name=column, end="end", kind="end_plate", thickness=CAP, width=200,
                        height=280, pitch_x=60, pitch_y=210, bolt="M12")
        halves = [await member("IPE 200", [a, y, BEAM_Z], [b, y, BEAM_Z], name=f"Beam {index + 1}.{part}")
                  for part, (a, b) in enumerate(((-150, SPAN / 2), (SPAN / 2, SPAN + 150)), 1)]
        await plate("steel_splice", first_name=halves[0], second_name=halves[1], bolt="M16")

    cad.step("SHS purlins on top and angle bracing in the side walls")
    for x in range(0, SPAN + 1, 1500):
        await member("SHS 80x4", [x, -300, PURLIN_Z], [x, 2 * BAY + 300, PURLIN_Z], PURLIN, name=f"Purlin x{x}")
    for x, out in ((0, -1), (SPAN, 1)):
        for layer, (low, high) in enumerate(((150, EAVE - 150), (EAVE - 150, 150))):
            offset = x + out * (108 + 62 * layer)
            await member("L 60x6", [offset, 0, low], [offset, BAY, high], BRACE, name=f"Brace x{x} {layer + 1}")

    cad.step("check: bolt distances, room for the spanner, collisions between all parts")
    report = await cad("steel_check", doc_name=doc)
    print(f"  {report['parts']} parts: {'no problems' if report['ok'] else report['problems']}")
    await cad.picture(doc, "1_canopy.png", direction=[-0.55, 1.0, -0.5])
    await cad.picture(doc, "2_frame.png", view="front")
    await cad.picture(doc, "3_eave.png", direction=[-0.6, 1.0, -0.15], section={"axis": "y", "offset": 300, "keep": "below"})
    cad.step("saw list with plates, bolts, weight and paint area on a drawing")
    cuts = await cad("steel_cut_list", doc_name=doc)
    print(f"  {cuts['mass_kg']:.0f} kg of steel, {cuts['paint_m2']} m2 to paint, bolts {cuts['bolts']}")
    page = (await cad("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="SawList"))["name"]
    await cad("techdraw_create_bom_table", doc_name=doc, page_name=page, bom_name=cuts["name"], cell_range=cuts["cell_range"],
              x=148, y=128, row_height=7, text_size=2.8)
    await cad("techdraw_export_page", doc_name=doc, page_name=page, format="pdf", path=cad.path("saw_list.pdf"))
    members = [item["name"] for item in _listed(await cad("list_objects", doc_name=doc))
               if item["name"].startswith(("Member", "Plate"))]
    await cad("export_step", doc_name=doc, obj_names=members, path=cad.path("canopy.step"))
    await cad("save_document_safe", doc_name=doc, path=cad.path("canopy.FCStd"))


def _listed(data):
    return data["objects"] if isinstance(data, dict) else data


if __name__ == "__main__":
    _demo.run(demo, "Demo 13: steel canopy", toolsets="all,steelwork")
