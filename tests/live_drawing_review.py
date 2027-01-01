"""Gate for the extended drawing check (positions, duplicates, slots, chamfers, text overlap, threads) and the GD&T symbols.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_drawing_review.py [--port 9961]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9961
TEMPLATE = "ISO/A3_Landscape_ISO5457_minimal.svg"
NEW_KINDS = {"position_missing", "dimension_duplicate", "dimension_chain_closed", "slot_dimension_missing",
             "chamfer_without_dimension", "angle_without_dimension", "text_overlap", "thread_without_callout",
             "datum_reference_missing"}


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="DrawingReview"))["name"]

    async def page_of():
        return (await call("techdraw_create_page", doc_name=doc, template=TEMPLATE))["name"]

    async def view(page, source, direction, x, y, name="View", scale=1.0):
        return (await call("techdraw_create_view", doc_name=doc, page_name=page, source_names=[source],
                           direction=direction, x=x, y=y, scale=scale, name=name))["name"]

    async def findings_of(page):
        report = (await mcp.read("techdraw_inspect_page", doc_name=doc, page_name=page, check=True))["completeness"]
        assert report["coverage"]["not_checked"] and "does not mean" in report["coverage"]["statement"], report
        return report["findings"]

    def of(findings, kind):
        return [item for item in findings if item["kind"] == kind]

    def new(findings):
        return [item for item in findings if item["kind"] in NEW_KINDS]

    async def geometry(page, view_name):
        return await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view_name)

    async def dim(page, view_name, kind, points, x, y, radius=None, **options):
        """points: view coordinates of vertices; radius: select the edge of that radius instead."""
        listed = await geometry(page, view_name)
        if radius is not None:
            chosen = [next(item["selection"] for item in listed["edges"] if abs((item.get("radius_mm") or 0) - radius) < 1e-6)]
        else:
            chosen = []
            for px, py in points:
                found = [item for item in listed["vertices"]
                         if abs(item["point_mm"][0] - px) < 1e-4 and abs(item["point_mm"][1] - py) < 1e-4]
                assert found, ((px, py), [item["point_mm"][:2] for item in listed["vertices"]])
                chosen.append(found[0]["selection"])
        return (await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind, selections=chosen,
                           x=x, y=y, **options))["name"]

    # plate 100 x 60 x 10: two holes, one slot 8 x 38, chamfer 3 x 3 along the right top edge
    base = (await call("part_box", doc_name=doc, length=100, width=60, height=10, name="Base"))["name"]
    edges = (await call("list_subelements", doc_name=doc, obj_name=base, kind="edge"))["items"]
    chosen = [item["selection"] for item in edges
              if all(abs(point - wanted) < 1e-6 for point, wanted in zip(item["position"][::2], (100, 10)))]
    assert len(chosen) == 1, edges
    part = (await call("part_chamfer", doc_name=doc, obj_name=base, size=3, edges=chosen, name="Chamfered"))["name"]
    for number, (x, y) in enumerate(((15, 15), (85, 15), (30, 40), (60, 40))):
        radius = 3 if number < 2 else 4
        tool = (await call("part_cylinder", doc_name=doc, radius=radius, height=10, x=x, y=y, name=f"Round{number}"))["name"]
        part = (await call("boolean_cut", doc_name=doc, base_name=part, tool_name=tool, name=f"Cut{number}"))["name"]
    web = (await call("part_box", doc_name=doc, length=30, width=8, height=10, x=30, y=36, name="Web"))["name"]
    part = (await call("boolean_cut", doc_name=doc, base_name=part, tool_name=web, name="Slotted"))["name"]
    async def drawing():
        page = await page_of()
        top = await view(page, part, [0, 0, 1], 130, 180, "Top")
        front = await view(page, part, [0, -1, 0], 130, 80, "Front")
        return page, top, front

    # no dimension: everything is reported
    page, top, front = await drawing()
    findings = await findings_of(page)
    positions = of(findings, "position_missing")
    assert {(item["axis"], item["offset_mm"]) for item in positions} == {("X", 15), ("X", 85), ("Y", 15)}, positions
    slot = of(findings, "slot_dimension_missing")[0]
    assert slot["width_mm"] == 8 and slot["length_mm"] == 38 and len(slot["missing"]) == 4, slot
    chamfer = of(findings, "chamfer_without_dimension")
    assert len(chamfer) == 1 and chamfer[0]["legs_mm"] == [3, 3] and chamfer[0]["heuristic"], findings

    # complete drawing stays quiet (top view: x = X-50, y = Y-30; front view: x = X-50, y = Z-5)
    async def complete(page, top, front):
        await dim(page, top, "distance_x", [(-50, -30), (50, -30)], 130, 130)
        await dim(page, top, "distance_y", [(-50, -30), (-50, 30)], 60, 180)
        await dim(page, top, "distance_x", [(-50, -30), (-35, -15)], 72, 140)
        await dim(page, top, "distance_x", [(-35, -15), (35, -15)], 130, 140)
        await dim(page, top, "distance_y", [(-50, -30), (-35, -15)], 70, 157)
        await dim(page, top, "diameter", None, 190, 140, radius=3, count=2)
        await dim(page, top, "distance_x", [(-50, -30), (-20, 10)], 95, 220)
        await dim(page, top, "distance_x", [(-20, 10), (10, 10)], 125, 227)
        await dim(page, top, "distance_y", [(-50, -30), (-20, 10)], 48, 190)
        await dim(page, top, "radius", None, 170, 225, radius=4)
        await dim(page, front, "distance_y", [(-50, -5), (-50, 5)], 60, 80)
        await dim(page, front, "distance_x", [(47, 5), (50, 2)], 200, 100)
        return await dim(page, front, "distance_y", [(47, 5), (50, 2)], 200, 84)

    leg = await complete(page, top, front)
    findings = await findings_of(page)
    assert not new(findings), new(findings)
    assert not of(findings, "overall_extent_missing") and not of(findings, "circle_without_dimension"), findings

    # the same size again, a closed chain, overlapping texts
    again = await dim(page, front, "distance_x", [(-50, -5), (50, -5)], 130, 60)
    findings = await findings_of(page)
    duplicate = of(findings, "dimension_duplicate")
    assert len(duplicate) == 1 and duplicate[0]["object"]["object"] == again, findings
    assert not of(findings, "dimension_chain_closed"), findings
    closing = await dim(page, top, "distance_x", [(-50, -30), (35, -15)], 130, 120)  # 15 + 70 = 85
    findings = await findings_of(page)
    assert [item["object"]["object"] for item in of(findings, "dimension_chain_closed")] == [closing], findings
    assert not of(findings, "text_overlap"), findings
    await call("techdraw_create_annotation", doc_name=doc, page_name=page, text=["Deburr all edges"], x=131, y=120)
    findings = await findings_of(page)
    assert len(of(findings, "text_overlap")) == 1, findings

    # a note replaces the chamfer dimensions
    page2, top2, front2 = await drawing()
    await call("techdraw_create_annotation", doc_name=doc, page_name=page2, text=["Chamfer 3x45°"], x=300, y=100)
    assert not of(await findings_of(page2), "chamfer_without_dimension")

    # threaded hole
    body = (await call("partdesign_body", doc_name=doc, name="Body"))["name"]
    sketch = (await call("create_sketch", doc_name=doc, body_name=body, plane="XY", name="Outline"))["name"]
    await call("sketch_add_rectangle", doc_name=doc, sketch_name=sketch, x1=0, y1=0, x2=40, y2=40)
    await call("partdesign_pad", doc_name=doc, sketch_name=sketch, length=10)
    spot = (await call("create_sketch", doc_name=doc, body_name=body, plane="XY", offset=10, name="Spot"))["name"]
    await call("sketch_add_circle", doc_name=doc, sketch_name=spot, cx=20, cy=20, radius=3)
    await call("partdesign_hole", doc_name=doc, sketch_name=spot, diameter=6, depth=10, threaded=True, thread_size="M6",
               through_all=True)
    threaded = await page_of()
    await view(threaded, body, [0, 0, 1], 130, 180, scale=2.0)
    callout = of(await findings_of(threaded), "thread_without_callout")
    if not callout:  # the hole direction may leave the solid untouched; the feature must still be found
        raise AssertionError(await findings_of(threaded))
    assert callout[0]["thread"] == "M6", callout
    await call("techdraw_create_annotation", doc_name=doc, page_name=threaded, text=["M6 through"], x=260, y=180)
    assert not of(await findings_of(threaded), "thread_without_callout")

    # GD&T: datum check, material modifiers, surface finish, following the view
    gdt_page, gdt_top, _ = await drawing()

    async def leader(name, gdt, points):
        return (await mcp.data("techdraw_create_leader", doc_name=doc, page_name=gdt_page, view_name=gdt_top,
                               points=points, name=name, gdt=gdt))

    frame, envelope = await leader("Pos", {"characteristic": "position", "value": 0.2, "diameter": True,
                                           "material": "M", "datums": ["A", "B(M)"]}, [[35, -15], [60, -40], [70, -40]])
    assert envelope["warnings"] and "A, B" in envelope["warnings"][0], envelope
    missing = of(await findings_of(gdt_page), "datum_reference_missing")
    assert len(missing) == 1 and missing[0]["datums"] == ["A", "B"], missing
    datum_a, _ = await leader("DatumA", {"datum": "A"}, [[-50, 0], [-62, 0]])
    await leader("DatumB", {"datum": "B"}, [[0, -30], [0, -42], [4, -42]])
    assert not of(await findings_of(gdt_page), "datum_reference_missing")
    finish, _ = await leader("Finish", {"finish": {"ra": 3.2, "process": "removal_required"}}, [[20, 30], [30, 45], [42, 45]])
    for wrong in ({"finish": {"ra": 1, "rz": 2}}, {"characteristic": "flatness", "value": 0.1, "material": "M"},
                  {"datum": "A", "material": "L"}, {"characteristic": "position", "value": 0.1, "datums": ["A(X)"]}):
        refused = await mcp.call("techdraw_create_leader", doc_name=doc, page_name=gdt_page, view_name=gdt_top,
                                 points=[[0, 0], [10, 10]], gdt=wrong)
        assert refused.is_error, wrong

    symbols = [frame["gdt_symbol"], datum_a["gdt_symbol"], finish["gdt_symbol"]]

    async def places():
        result = []
        for name in symbols:
            listed = await call("get_properties", doc_name=doc, obj_name=name, properties=["X", "Y"])
            values = {item["name"]: item["value"] for item in listed["properties"]}
            result.append(tuple(round(float(v["value"] if isinstance(v, dict) else v), 3) for v in (values["X"], values["Y"])))
        return result

    start = await places()
    assert start[0][0] > 130 + 70 and abs(start[0][1] - (180 - 40)) < 1e-6, start  # right of the leader end
    assert abs(start[1][0] - (130 - 62 - 3.5)) < 1e-6, start
    await call("techdraw_set_layout", doc_name=doc, page_name=gdt_page, view_name=gdt_top, x=160, y=190)
    moved = await places()
    assert all(abs(b[0] - a[0] - 30) < 1e-3 and abs(b[1] - a[1] - 10) < 1e-3 for a, b in zip(start, moved)), (start, moved)
    await call("techdraw_set_layout", doc_name=doc, page_name=gdt_page, view_name=gdt_top, rotation=90)
    turned = await places()
    assert abs(turned[1][0] - (160 + 3.5)) < 1e-3 and abs(turned[1][1] - (190 - 62)) < 1e-3, turned  # datum A now below
    await call("techdraw_set_layout", doc_name=doc, page_name=gdt_page, view_name=gdt_top, rotation=0)
    assert await places() == moved, (await places(), moved)
    # a symbol moved by hand keeps its offset, also through update_page
    await call("techdraw_set_layout", doc_name=doc, page_name=gdt_page, view_name=symbols[1], x=moved[1][0], y=moved[1][1] + 8)
    await call("techdraw_set_layout", doc_name=doc, page_name=gdt_page, view_name=gdt_top, x=130, y=180)
    await mcp.call("techdraw_update_page", doc_name=doc, page_name=gdt_page)
    back = await places()
    assert back[0] == start[0] and abs(back[1][1] - start[1][1] - 8) < 1e-3, (start, back)

    with tempfile.TemporaryDirectory(prefix="freecad-review-export-") as directory:
        target = str(Path(directory) / "gdt.svg")
        await call("techdraw_export_page", doc_name=doc, page_name=gdt_page, path=target, format="svg")
        assert "3" in Path(target).read_text(encoding="utf-8")
    if "--picture" in sys.argv:
        import base64
        for name, page_name in (("complete", page), ("gdt", gdt_page)):
            await mcp.call("recompute_document", doc_name=doc)
            response = await mcp.ok("capture_view", doc_name=doc, page_name=page_name, width=1600)
            image = next(item for item in response.content if item.type == "image")
            Path(sys.argv[sys.argv.index("--picture") + 1], name + ".png").write_bytes(base64.b64decode(image.data))
    assert leg


async def run(base):
    gui = ops.Gui("drawing-review", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-drawing-review-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
