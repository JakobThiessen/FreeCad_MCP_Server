"""Gate for the drawing completeness check (techdraw_inspect_page with check=true), positive and negative cases.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_drawing_check.py [--port 9961]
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

import stage12c_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9961
TEMPLATE = "ISO/A4_Landscape_ISO5457_minimal.svg"


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="DrawingCheck"))["name"]

    async def page_of(**options):
        return await call("techdraw_create_page", doc_name=doc, template=TEMPLATE, **options)

    async def view(page, source, direction, x, y, scale=2.0, **options):
        return (await call("techdraw_create_view", doc_name=doc, page_name=page, source_names=[source],
                           direction=direction, x=x, y=y, scale=scale, **options))["name"]

    async def inspect(page):
        data = await mcp.read("techdraw_inspect_page", doc_name=doc, page_name=page, check=True)
        report = data["completeness"]
        assert report["coverage"]["not_checked"] and "does not mean" in report["coverage"]["statement"], report
        assert all(item["kind"] and item["why"] and "object" in item for item in report["findings"]), report
        return data, report["findings"]

    def of(findings, kind):
        return [item for item in findings if item["kind"] == kind]

    def axes(findings):
        return sorted(item["axis"] for item in of(findings, "overall_extent_missing"))

    async def dimension(page, name, kind, x, y, pick=None):
        """distance_x/_y between the outermost vertices of the view; pick selects an edge for diameter/radius."""
        listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=name)
        if pick is not None:
            chosen = [next(item["selection"] for item in listed["edges"] if abs((item.get("radius_mm") or 0) - pick) < 1e-6)]
        else:
            axis = 0 if kind == "distance_x" else 1
            ranked = sorted(listed["vertices"], key=lambda item: item["point_mm"][axis])
            chosen = [ranked[0]["selection"], ranked[-1]["selection"]]
        return await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind, selections=chosen, x=x, y=y)

    plate = (await call("part_box", doc_name=doc, length=60, width=20, height=5, name="Plate"))["name"]
    pin = (await call("part_cylinder", doc_name=doc, radius=2, height=5, x=15, y=10, name="Pin"))["name"]
    plate = (await call("boolean_cut", doc_name=doc, base_name=plate, tool_name=pin, name="Drilled"))["name"]

    # empty page; default title block: emptied fields and the title that stays as sample text
    page = (await page_of())["name"]
    data, findings = await inspect(page)
    assert of(findings, "page_without_views") and not axes(findings), findings
    empty = of(findings, "title_block_empty")[0]["fields"]
    assert "creator" in empty and "part_material" in empty, empty
    plain = await mcp.read("techdraw_inspect_page", doc_name=doc, page_name=page)
    assert "completeness" not in plain, plain
    kept = (await page_of(keep_sample_texts=True))["name"]
    sample = of((await inspect(kept))[1], "title_block_sample_text")[0]["fields"]
    assert {"creator", "part_material", "approval_person"} <= set(sample) and "scale" not in sample, sample

    # nothing dimensioned: hole, all three extents and both views are reported; the pictorial view is not
    top = await view(page, plate, [0, 0, 1], 90, 150)
    front = await view(page, plate, [0, -1, 0], 90, 90, name="Front")
    iso = await view(page, plate, [1, -1, 1], 230, 150, scale=1.0, name="Iso")
    data, findings = await inspect(page)
    assert data["current"] and len(data["views"]) == 3, data
    assert axes(findings) == ["X", "Y", "Z"], findings
    circle = of(findings, "circle_without_dimension")
    assert len(circle) == 1 and circle[0]["radius_mm"] == 2 and circle[0]["heuristic"], circle
    assert sorted(item["object"]["object"] for item in of(findings, "view_without_dimension")) == sorted([top, front]), findings
    assert not of(findings, "views_overlap") and not of(findings, "view_off_paper"), findings

    # dimension step by step
    await dimension(page, top, "distance_x", 90, 180)
    assert axes((await inspect(page))[1]) == ["Y", "Z"]
    await dimension(page, top, "distance_y", 20, 150)
    await dimension(page, front, "distance_y", 20, 90)
    await dimension(page, top, "diameter", 40, 185, pick=2)
    _, findings = await inspect(page)
    assert not axes(findings) and not of(findings, "circle_without_dimension"), findings
    assert not of(findings, "view_without_dimension") and not of(findings, "dimension_reference_broken"), findings

    # a rotated view still dimensions the right model axis
    turned = (await page_of())["name"]
    name = await view(turned, plate, [0, 0, 1], 100, 130)
    await call("techdraw_set_layout", doc_name=doc, page_name=turned, view_name=name, rotation=90)
    await dimension(turned, name, "distance_y", 50, 130)
    assert axes((await inspect(turned))[1]) == ["Y", "Z"], "after 90 degrees the vertical dimension is the X extent"

    # a diameter covers both extents across the axis of a turned part
    shaft = (await call("part_cylinder", doc_name=doc, radius=8, height=30, x=100, name="Shaft"))["name"]
    round_page = (await page_of())["name"]
    end = await view(round_page, shaft, [0, 0, 1], 90, 130)
    listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=round_page, view_name=end)
    rim = next(item["selection"] for item in listed["edges"] if abs((item.get("radius_mm") or 0) - 8) < 1e-6)
    await call("techdraw_create_dimension", doc_name=doc, page_name=round_page, kind="diameter", selections=[rim])
    assert axes((await inspect(round_page))[1]) == ["Z"]

    # layout: overlap, off the sheet, on the title block
    layout = (await page_of())["name"]
    first = await view(layout, plate, [0, 0, 1], 90, 130)
    second = await view(layout, plate, [0, -1, 0], 100, 130, name="Second")
    _, findings = await inspect(layout)
    pair = of(findings, "views_overlap")
    assert len(pair) == 1 and {pair[0]["object"]["object"], pair[0]["other"]["object"]} == {first, second}, findings
    await call("techdraw_set_layout", doc_name=doc, page_name=layout, view_name=first, x=290, y=130)
    await call("techdraw_set_layout", doc_name=doc, page_name=layout, view_name=second, x=200, y=30)
    _, findings = await inspect(layout)
    assert [item["object"]["object"] for item in of(findings, "view_off_paper")] == [first], findings
    assert [item["object"]["object"] for item in of(findings, "view_overlaps_title_block")] == [second], findings
    assert not of(findings, "views_overlap"), findings

    # projection group and section pages are read without failing
    group = (await page_of())["name"]
    made = await call("techdraw_create_projection_group", doc_name=doc, page_name=group, source_names=[plate],
                      direction=[0, -1, 0], x=80, y=150)
    await call("techdraw_create_section", doc_name=doc, page_name=group, base_view=made["views"][0]["name"],
               origin=[30, 10, 0], normal=[1, 0, 0], x=230, y=150, scale=2.0)
    _, findings = await inspect(group)
    assert axes(findings) == ["X", "Y", "Z"] and of(findings, "view_without_dimension"), findings

    # lost references: plain inspection refuses, the check describes them
    await call("set_placement", doc_name=doc, obj_name=pin, x=200, y=10, z=0)  # the dimensioned hole is gone
    await mcp.call("techdraw_update_page", doc_name=doc, page_name=page)
    refused = await mcp.call("techdraw_inspect_page", doc_name=doc, page_name=page)
    data, findings = await inspect(page)
    assert refused.is_error and data["current"] is False and data["validation_error"]["code"], (refused, data)
    assert len(of(findings, "dimension_reference_broken")) == 4, findings
    assert axes(findings) == ["X", "Y", "Z"], "broken dimensions cover nothing"
    wrong = await mcp.call("techdraw_inspect_page", doc_name=doc, page_name=page, check="yes")
    assert wrong.is_error, "check is a boolean"


async def run(base):
    gui = ops.Gui("drawing-check", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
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
    with tempfile.TemporaryDirectory(prefix="freecad-drawing-check-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
