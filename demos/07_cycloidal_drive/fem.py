"""Linear static check of the carrier with its six output pins (CalculiX). See README.md.

Loads: every disc pushes three pins, all in the same direction, across its eccentric. The force on a pin follows the sine of its angle to
the eccentric, so the worst position has one pin with the full force and two with half of it. F = 347 N makes
1.5 * F * 26 mm = 13.5 Nm per disc. The discs are 180 degrees apart, so disc B pushes the three OTHER pins the opposite way. Two cases are calculated:

- "running":  disc A on pins 1, 2, 6 and disc B on pins 3, 4, 5 (what the kinematics give)
- "envelope": both discs on pins 1, 2, 6 (cannot happen with exact parts; upper limit for a badly divided carrier)

Model: carrier and pins glued ideally (in reality m6 in H7 with retaining compound). Both are steel with the same E, so a pin glued into its hole is the
same as solid steel there: the carrier is meshed without pin holes and only the free lengths of the pins stand on its lower face. Vents,
M6 holes, circlip groove and chamfers are left out; they lie away from the pin roots, and Gmsh did not finish the exact part with glued
pins within its limit of ten minutes. Forces are spread evenly over the width of a disc, the face for the driven part is held rigidly,
bearings are left out.

The peak stress sits at the sharp corner where the pin leaves the carrier: it grows with a finer mesh and is not a strength value. Use the
bending stress of the hand formula for the pins. The peak belongs to the whole model, the tools give no separate value for the carrier.
Solver results of a demonstration, not a strength approval.
"""
import asyncio
import base64
import json
import sys
from math import cos, pi, radians, sin
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import _demo  # noqa: E402
import design as d  # noqa: E402

FORCE = 347.0
R = d.OUT_RADIUS
Z0 = d.STACK["Carrier"]
# along the pin, carrier coordinates (its lower face is z = 0, the pins hang down): disc A, gap, disc B, rest up to the end of the pin
DISC_A = (d.STACK["DiscA"] - Z0, d.STACK["DiscA"] + 8 - Z0)
DISC_B = (d.STACK["DiscB"] - Z0, d.STACK["DiscB"] + 8 - Z0)
FREE = (DISC_B[1], 0.0)      # up to the carrier
PIN_END = 17 + 40 - Z0
SIZES = {"carrier": (4.0, 3.0), "pin": (1.5, 0.8)}


def by_hand(loads):
    """Cantilever d8 held at z = 0; loads [(force N, distance mm)] -> (bending stress MPa, deflection of the free end mm)."""
    e, shear, inertia, area, end = 210000.0, 210000 / 2.6, pi * R ** 4 / 4, pi * R ** 2, -DISC_A[0]
    stress = sum(f * a for f, a in loads) * R / inertia
    bend = sum(f * a ** 2 * (3 * end - a) / (6 * e * inertia) for f, a in loads)
    return stress, bend + sum(f * a / (0.886 * shear * area) for f, a in loads)


async def solve(cad, doc, analysis):
    job = (await cad("fem_solve", doc_name=doc, analysis_name=analysis))["job_id"]
    for _ in range(600):
        status = await cad("fem_solve_status", doc_name=doc, job_id=job)
        if status["status"] != "running":
            if status["status"] != "succeeded":
                raise _demo.DemoError(f"solver: {status}")
            return await cad("fem_get_results", doc_name=doc, analysis_name=analysis)
        await asyncio.sleep(0.5)
    raise _demo.DemoError("the solver did not finish within 5 minutes")


async def stress_picture(cad, doc, analysis, name, view="front"):
    response = await cad.session.call_tool("fem_show_results", {"doc_name": doc, "analysis_name": analysis, "view": view,
                                                                "width": 1200, "height": 900})
    images = [item for item in response.content if getattr(item, "type", "") == "image"]
    if not images:
        raise _demo.DemoError("fem_show_results returned no picture (needs the FreeCAD window)")
    (cad.out / name).write_bytes(base64.b64decode(images[0].data))


async def pin(cad, doc, number, *zones):
    """A pin in pieces that touch, so that each disc has a face of its own to push on."""
    x, y = d.OUT_CIRCLE * cos(radians(60 * number)), d.OUT_CIRCLE * sin(radians(60 * number))
    return [(await cad("part_cylinder", doc_name=doc, radius=R, height=high - low, x=x, y=y, z=low, name=f"Pin{number + 1}"))["name"]
            for low, high in zones]


async def pin_face(cad, doc, shape, number, zone):
    x, y = d.OUT_CIRCLE * cos(radians(60 * number)), d.OUT_CIRCLE * sin(radians(60 * number))
    return await cad.select(doc, shape, "face", geometry_type="cylinder", radius={"min": R - 0.01, "max": R + 0.01}, bbox={
        "min": [x - R - 0.1, y - R - 0.1, zone[0] - 0.1], "max": [x + R + 0.1, y + R + 0.1, zone[1] + 0.1]})


async def start(cad, name):
    """Document, analysis and a small block whose edge gives the force direction +Y."""
    doc = (await cad("create_document", name=name))["name"]
    guide = (await cad("part_box", doc_name=doc, length=2, width=6, height=2, x=60, name="DirectionY"))["name"]
    await cad("set_visibility", doc_name=doc, obj_name=guide, visible=False)
    analysis = (await cad("fem_create_analysis", doc_name=doc, name="Static"))["reference"]["object"]
    await cad("fem_set_material", doc_name=doc, analysis_name=analysis, preset="steel")   # 42CrMo4 and 100Cr6: same E
    return doc, guide, analysis


async def push(cad, doc, shape, guide, analysis, loads, existing=()):
    """Set the forces [(pin, zone, force, sign)]; ``existing`` constraints are changed instead of adding new ones."""
    made = []
    for index, (number, zone, force, sign) in enumerate(loads):
        values = dict(doc_name=doc, force_n=force, reverse=sign < 0, references=[await pin_face(cad, doc, shape, number, zone)])
        if index < len(existing):
            await cad("fem_edit_constraint", obj_name=existing[index], **values)
            made.append(existing[index])
        else:
            direction = await cad.select(doc, guide, "edge", geometry_type="line", axis=[0, 1, 0], position=[60, 3, 0])
            made.append((await cad("fem_add_constraint", analysis_name=analysis, kind="force", direction=direction, **values))
                        ["reference"]["object"])
    return made


def row(case, size, mesh, result):
    peak = result["max_von_mises_mpa"]
    return {"case": case, "element_mm": size, "nodes": mesh["nodes"], "displacement_mm": round(result["max_displacement_mm"]["value"], 5),
            "displacement_at": result["max_displacement_mm"]["location_mm"], "peak_mpa": round(peak["value"], 1),
            "peak_at": peak["location_mm"], "reaction_n": result["reaction_sum_n"]}


async def single_pin(cad):
    """The envelope load on one pin that is held rigidly in the carrier length: comparison with the hand formula."""
    doc, guide, analysis = await start(cad, "FEM_Pin")
    names = await pin(cad, doc, 0, DISC_A, (DISC_A[1], DISC_B[0]), DISC_B, FREE, (0.0, PIN_END))
    rows, forces = [], []
    for size in SIZES["pin"]:
        mesh = await cad("fem_create_mesh", doc_name=doc, analysis_name=analysis, shape_names=names, max_element_size_mm=size)
        if not forces:
            shape = mesh["shape"]["object"]
            await cad("fem_add_constraint", doc_name=doc, analysis_name=analysis, kind="fixed",
                      references=[await pin_face(cad, doc, shape, 0, (0.0, PIN_END))])
            forces = await push(cad, doc, shape, guide, analysis, [(0, DISC_A, FORCE, 1), (0, DISC_B, FORCE, 1)])
        rows.append(row("single pin", size, mesh, await solve(cad, doc, analysis)))
        print("  ", rows[-1], flush=True)
    await stress_picture(cad, doc, analysis, "stress_pin.png", "right")
    await cad("save_document_safe", doc_name=doc, path=cad.path("fem_pin.FCStd"), overwrite=True)
    return rows


async def plain_carrier(cad, doc):
    """The carrier of parts.py without holes for pins, vents and screws, without groove and chamfers."""
    async def turned(z, length, radius):
        return (await cad("part_cylinder", doc_name=doc, radius=radius, height=length, z=z, name="Turned"))["name"]

    body = (await cad("boolean_fuse", doc_name=doc, obj_names=[await turned(0, 34.5, 35), await turned(34.5, 8, 37.5)]))["name"]
    for z, length, radius in ((0, 9, 11), (9, 1.5, 8), (39.5, 3, 15)):   # bearing 608, its shoulder, centring for the driven part
        body = (await cad("boolean_cut", doc_name=doc, base_name=body, tool_name=await turned(z, length, radius),
                          name="CarrierPlain"))["name"]
    return body


async def carrier(cad):
    doc, guide, analysis = await start(cad, "FEM_Carrier")
    names = [await plain_carrier(cad, doc)]
    group_a, group_b = ((0, 1.0), (1, 0.5), (5, 0.5)), ((3, 1.0), (2, 0.5), (4, 0.5))   # (pin index, share of the full force)
    for number, _ in group_a:
        names += await pin(cad, doc, number, DISC_A, (DISC_A[1], DISC_B[0]), DISC_B, FREE)
    for number, _ in group_b:   # the ends that disc A does not touch are left out: they carry nothing
        names += await pin(cad, doc, number, DISC_B, FREE)
    on_a = [(number, DISC_A, FORCE * share, 1) for number, share in group_a]
    cases = {"envelope": on_a + [(number, DISC_B, FORCE * share, 1) for number, share in group_a],
             "running": on_a + [(number, DISC_B, FORCE * share, -1) for number, share in group_b]}
    rows, forces = [], []
    for size in SIZES["carrier"]:
        mesh = await cad("fem_create_mesh", doc_name=doc, analysis_name=analysis, shape_names=names, max_element_size_mm=size)
        if not forces:
            shape = mesh["shape"]["object"]
            held = await cad.select(doc, shape, "face", geometry_type="plane", normal=[0, 0, 1],
                                    bbox={"min": [-39, -39, 42.4], "max": [39, 39, 42.6]})
            await cad("fem_add_constraint", doc_name=doc, analysis_name=analysis, kind="fixed", references=[held])
        for case, loads in cases.items():
            forces = await push(cad, doc, shape, guide, analysis, loads, forces)
            rows.append(row(case, size, mesh, await solve(cad, doc, analysis)))
            print("  ", rows[-1], flush=True)
            if size == SIZES["carrier"][-1]:
                await stress_picture(cad, doc, analysis, f"stress_carrier_{case}.png", "isometric")
                await stress_picture(cad, doc, analysis, f"stress_carrier_{case}_front.png", "right")
    await cad("save_document_safe", doc_name=doc, path=cad.path("fem_carrier.FCStd"), overwrite=True)
    return rows


async def build(cad, only=()):
    """Needs no document of the parts: the simplified model is made here from the dimensions of design.py."""
    middle_a, middle_b = -sum(DISC_A) / 2, -sum(DISC_B) / 2
    hand = {"envelope": by_hand([(FORCE, middle_a), (FORCE, middle_b)]), "running": by_hand([(FORCE, middle_a)])}
    for case, (stress, deflection) in hand.items():
        print(f"  by hand, {case}: bending {stress:.0f} MPa, free end {deflection:.4f} mm (pin held rigidly)")
    rows = []
    if not only or "pin" in only:
        cad.step("one pin alone")
        rows += await single_pin(cad)
    if not only or "carrier" in only:
        cad.step("carrier with six pins")
        rows += await carrier(cad)
    (cad.out / f"fem_{'_'.join(only) or 'all'}.json").write_text(json.dumps({"by_hand": hand, "rows": rows}, indent=1), encoding="utf-8")
    return rows


if __name__ == "__main__":   # fem.py [pin] [carrier] --port ... --out <folder>
    chosen = [name for name in SIZES if name in sys.argv[1:]]
    sys.argv[1:] = [item for item in sys.argv[1:] if item not in chosen]

    async def demo(cad):
        await build(cad, chosen)

    _demo.run(demo, "Demo 7: strength check of the carrier", toolsets="all,cam,fem")
