"""Demo 2: a shelf bracket in two wall thicknesses, compared with FEM (CalculiX). See README.md.

The numbers are solver results for a teaching example. They are not a strength approval.
"""

import asyncio
import base64
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

LOAD_N = 200
ARM, LEG, WIDTH = 80, 60, 30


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


async def variant(cad, thickness):
    doc = (await cad("create_document", name=f"Demo_Bracket_{thickness}mm"))["name"]
    cad.step(f"{thickness} mm: L profile, rounded inner corner")
    body = (await cad("partdesign_body", doc_name=doc, name="Bracket"))["name"]
    sketch = (await cad("create_sketch", doc_name=doc, body_name=body, name="Profile", plane="XY"))["name"]
    await cad("sketch_add_polygon", doc_name=doc, sketch_name=sketch, close=True, points=[
        [0, 0], [thickness, 0], [thickness, LEG - thickness], [ARM, LEG - thickness], [ARM, LEG], [0, LEG]])
    pad = (await cad("partdesign_pad", doc_name=doc, sketch_name=sketch, length=WIDTH, name="Profile3D"))["name"]
    corner = await cad.select(doc, pad, "edge", geometry_type="line", axis=[0, 0, 1],
                              position=[thickness, LEG - thickness, WIDTH / 2])
    part = (await cad("partdesign_fillet", doc_name=doc, base_name=pad, radius=5, edges=[corner], name="Corner"))["name"]
    mass = (await cad("get_mass_properties", doc_name=doc, obj_names=[body], density_kg_m3=7850))["objects"][0]["mass_kg"]

    cad.step(f"{thickness} mm: steel, wall face fixed, {LOAD_N} N downwards on the arm")
    static = (await cad("fem_create_analysis", doc_name=doc, name="Static"))["reference"]["object"]
    await cad("fem_set_material", doc_name=doc, analysis_name=static, preset="steel")
    wall = await cad.select(doc, part, "face", geometry_type="plane", normal=[-1, 0, 0],
                            bbox={"min": [-0.1, -0.1, -0.1], "max": [0.1, LEG + 0.1, WIDTH + 0.1]})
    await cad("fem_add_constraint", doc_name=doc, analysis_name=static, kind="fixed", references=[wall])
    top = await cad.select(doc, part, "face", geometry_type="plane", normal=[0, 1, 0])
    vertical = await cad.select(doc, part, "edge", geometry_type="line", axis=[0, 1, 0], position=[0, LEG / 2, 0])
    force = (await cad("fem_add_constraint", doc_name=doc, analysis_name=static, kind="force", force_n=LOAD_N,
                       direction=vertical, references=[top]))["reference"]["object"]
    await cad("fem_create_mesh", doc_name=doc, analysis_name=static, shape_name=part, max_element_size_mm=3)
    result = await solve(cad, doc, static)
    if result["reaction_sum_n"][1] < 0:  # the wall must push upwards, otherwise the load points the wrong way
        await cad("fem_edit_constraint", doc_name=doc, obj_name=force, reverse=True)
        result = await solve(cad, doc, static)

    cad.step(f"{thickness} mm: natural frequencies")
    modal = (await cad("fem_create_analysis", doc_name=doc, name="Frequency", analysis_type="frequency",
                       mode_count=3))["reference"]["object"]
    await cad("fem_set_material", doc_name=doc, analysis_name=modal, preset="steel")
    wall = await cad.select(doc, part, "face", geometry_type="plane", normal=[-1, 0, 0],
                            bbox={"min": [-0.1, -0.1, -0.1], "max": [0.1, LEG + 0.1, WIDTH + 0.1]})
    await cad("fem_add_constraint", doc_name=doc, analysis_name=modal, kind="fixed", references=[wall])
    await cad("fem_create_mesh", doc_name=doc, analysis_name=modal, shape_name=part, max_element_size_mm=4)
    frequency = (await solve(cad, doc, modal))["modes"][0]["frequency_hz"]

    response = await cad.session.call_tool("fem_show_results", {
        "doc_name": doc, "analysis_name": static, "view": "top", "width": 900, "height": 700})
    images = [item for item in response.content if getattr(item, "type", "") == "image"]
    if not images:
        raise _demo.DemoError("fem_show_results returned no picture (needs the FreeCAD window)")
    (cad.out / f"stress_{thickness}mm.png").write_bytes(base64.b64decode(images[0].data))
    await cad("save_document_safe", doc_name=doc, path=cad.path(f"bracket_{thickness}mm.FCStd"))
    return {"thickness": thickness, "mass_g": mass * 1000, "deflection_mm": result["max_displacement_mm"]["value"],
            "stress_mpa": result["max_von_mises_mpa"]["value"], "frequency_hz": frequency}


async def demo(cad):
    rows = [await variant(cad, thickness) for thickness in (4, 8)]
    lines = [f"| wall | mass | largest deflection ({LOAD_N} N) | largest von Mises stress | first natural frequency |",
             "|---|---|---|---|---|"]
    lines += [f"| {row['thickness']} mm | {row['mass_g']:.0f} g | {row['deflection_mm']:.3f} mm | {row['stress_mpa']:.0f} MPa "
              f"| {row['frequency_hz']:.0f} Hz |" for row in rows]
    table = "\n".join(lines)
    (cad.out / "comparison.md").write_text(table + "\n", encoding="utf-8")
    print(table)
    print("Solver results of a teaching example, not a strength approval.")


if __name__ == "__main__":
    _demo.run(demo, "Demo 2: bracket, two wall thicknesses, FEM", toolsets="all,fem")
