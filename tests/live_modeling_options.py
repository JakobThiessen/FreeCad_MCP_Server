"""Gate for the small options of 2.6: batch delta, checkpoints, user selection, variable fillet.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_modeling_options.py [--port 9987]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import base64
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Options"))["name"]

    async def volume(name):
        data = await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name])
        assert "objects" in data, data
        return data["objects"][0]["volume_mm3"]

    async def names():
        return sorted(item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100))["objects"])

    def step(key, operation, **arguments):
        return {"id": key, "operation": operation, "doc_name": doc, "arguments": arguments}

    batch = await mcp.read("execute_batch", steps=[
        step("a", "part_box", length=20, width=20, height=20, name="Base"),
        step("b", "part_box", length=10, width=10, height=10, name="Tool"),
        step("c", "boolean_cut", base_name={"$ref": "a"}, tool_name={"$ref": "b"}, name="Cut")])
    assert batch["steps"][2]["delta_volume_mm3"] == -1000, batch["steps"][2]

    # checkpoints
    before = await names()
    await call("undo", doc_name=doc, set_checkpoint="start")
    await call("part_box", doc_name=doc, length=1, width=1, height=1, name="One")
    await call("part_box", doc_name=doc, length=1, width=1, height=1, name="Two")
    back = await call("undo", doc_name=doc, to_checkpoint="start")
    assert back["undone_steps"] == 2 and await names() == before, (back, await names())
    assert (await mcp.call("undo", doc_name=doc, to_checkpoint="nothing")).is_error
    await call("undo", doc_name=doc, set_checkpoint="later")
    await call("undo", doc_name=doc)
    await call("part_box", doc_name=doc, length=2, width=2, height=2, name="Other")
    changed = await names()
    refused = await mcp.call("undo", doc_name=doc, to_checkpoint="later")
    assert refused.is_error and await names() == changed, refused

    # variable fillet: between the constant fillets of both radii
    await call("part_box", doc_name=doc, length=20, width=20, height=20, name="Round")

    async def filleted(name, **radii):
        await call("part_box", doc_name=doc, length=20, width=20, height=20, name=name + "Box")
        edges = [{"filters": {"position": [0, 0, 10]}}][0]
        made = await call("part_fillet", doc_name=doc, obj_name=name + "Box", name=name,
                          edge_filter={**edges, "expected_count": 1}, **radii)
        return await volume(made["name"])

    small, large, variable = [await filleted("Small", radius=1), await filleted("Large", radius=4),
                              await filleted("Variable", radius=1, radius_end=4)]
    assert large < variable < small, (small, variable, large)

    # opt-in selection: present in the answers, empty here because nothing is selected
    answer = await call("part_box", doc_name=doc, length=1, width=1, height=1, name="Hint")
    assert answer["user_selection"] == [], answer
    await drawing(mcp, call, doc)
    await forms(mcp, call, doc)
    await lettering(mcp, call, doc)
    await surfaces(mcp, call, doc)
    await frames(mcp, call, doc)
    await standard_parts(mcp, call, doc)
    await seated_parts(mcp, call, doc)
    with tempfile.TemporaryDirectory(prefix="freecad-formats-") as directory:
        await other_formats(mcp, call, doc, Path(directory))
    await welds(mcp, call, doc)
    await freeform(mcp, call, doc)
    await bolt_circle(mcp, call, doc)
    await linked_colors(mcp, call, doc)


async def drawing(mcp, call, doc):
    plate = (await call("part_box", doc_name=doc, length=60, width=20, height=5, name="Plate"))["name"]
    holes = plate
    for number, x in enumerate((10, 25, 45)):
        pin = (await call("part_cylinder", doc_name=doc, radius=2, height=5, x=x, y=10, name=f"Pin{number}"))["name"]
        holes = (await call("boolean_cut", doc_name=doc, base_name=holes, tool_name=pin, name=f"Drilled{number}"))["name"]
    templates = await mcp.read("techdraw_list_templates")
    template = next(item for item in str(templates).split("'") if item.endswith(".svg") and "A4" in item and "Landscape" in item)
    page = (await call("techdraw_create_page", doc_name=doc, template=template))["name"]
    view = (await call("techdraw_create_view", doc_name=doc, page_name=page, source_names=[holes], direction=[0, 0, 1],
                       x=150, y=110, scale=2.0))["name"]

    async def corners():
        listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view)
        found = {}
        for item in listed["vertices"]:
            found.setdefault(round(item["point_mm"][0], 3), item["selection"])
        return found, listed

    for kind, x, y, expected in (("chain_x", 150, 75, None), ("ordinate_x", 150, 145, None)):
        found, listed = await corners()
        chosen = [found[key] for key in sorted(found)]
        result = await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind,
                            selections=chosen[:4], x=x, y=y)
        values = [round(item["value"], 3) for item in result["dimensions"]]
        positions = [item["position_mm"] for item in result["dimensions"]]
        assert len(values) == 3 and all(v > 0 for v in values), result
        if kind == "ordinate_x":
            assert values == sorted(values) and positions[0][1] < positions[2][1], (values, positions)
        else:
            assert abs(positions[0][1] - positions[2][1]) < 1e-6 and positions[0][0] < positions[1][0], (values, positions)
    weld = await call("techdraw_create_leader", doc_name=doc, page_name=page, view_name=view, points=[[0, 0], [30, 25], [45, 25]],
                      weld={"symbol": "fillet", "other_side": "v", "size": "a3", "all_around": True})
    assert weld["weld_symbol"], weld
    for gdt, points in (({"characteristic": "position", "value": 0.1, "diameter": True, "datums": ["A", "B"]}, [[20, 0], [40, 25]]),
                        ({"datum": "A"}, [[-20, -10], [-45, -30]])):
        framed = await call("techdraw_create_leader", doc_name=doc, page_name=page, view_name=view, points=points, gdt=gdt)
        assert framed["gdt_symbol"], framed
    await tolerances(mcp, call, doc, page, view)
    await placement(mcp, call, doc, page, view, holes, template)
    await sheet_details(mcp, call, doc, holes)
    picture = await mcp.call("capture_view", doc_name=doc, page_name=page, width=1400, height=1000)
    assert not picture.is_error, picture.content
    image = next(item for item in picture.content if item.type == "image")
    Path(os.environ.get("FREECAD_OPTIONS_PICTURE", os.devnull)).write_bytes(__import__("base64").b64decode(image.data))


async def placement(mcp, call, doc, page, view, holes, template):
    """A diameter without x/y is placed outside the view; a projection group beside the sheet is reported."""
    listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view)
    hole = next(item["selection"] for item in listed["edges"] if abs((item.get("radius_mm") or 0) - 2) < 1e-6)
    made = await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind="diameter", selections=[hole])
    x, y = made["position_mm"]
    assert abs(x - 150) > 60 or abs(y - 110) > 20, ("the text belongs outside the 120 x 40 mm view", made)
    refused = await mcp.call("techdraw_create_dimension", doc_name=doc, page_name=page, kind="distance_x", selections=[hole])
    assert refused.is_error, "a distance needs x and y"
    other = (await call("techdraw_create_page", doc_name=doc, template=template))["name"]
    inside = await call("techdraw_create_projection_group", doc_name=doc, page_name=other, source_names=[holes],
                        direction=[0, 0, 1], x=90, y=100, name="Inside")
    assert not inside.get("warnings"), inside
    beside = await call("techdraw_create_projection_group", doc_name=doc, page_name=other, source_names=[holes],
                        direction=[0, 0, 1], x=285, y=100, name="Beside")
    assert any("beyond the sheet" in text for text in beside["warnings"]), beside


async def sheet_details(mcp, call, doc, holes):
    """Empty title block, stacked tolerance, hatched detail of a section and center lines that survive a dimension."""
    templates = str(await mcp.read("techdraw_list_templates")).split("'")
    template = next(item for item in templates if item.endswith("A3_Landscape_ISO5457_minimal.svg"))
    refused = await mcp.call("techdraw_create_page", doc_name=doc, template=template, texts={"nothing": "x"})
    assert refused.is_error, "an unknown title block field is refused"
    made = await call("techdraw_create_page", doc_name=doc, template=template, texts={"creator": "Someone"})
    page, texts = made["name"], made["editable_texts"]
    assert texts["creator"] == "Someone" and texts["part_material"] == "" and texts["approval_person"] == "", texts
    assert texts["sheet_number"] == "1 / 1", texts
    view = (await call("techdraw_create_view", doc_name=doc, page_name=page, source_names=[holes], direction=[0, 0, 1],
                       x=90, y=200, scale=2.0))["name"]
    listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view)
    hole = next(item["selection"] for item in listed["edges"] if abs((item.get("radius_mm") or 0) - 2) < 1e-6)
    made = await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind="diameter", selections=[hole],
                      tolerance={"fit": "H7", "stacked": True}, x=40, y=250)
    assert made["tolerance"] == {"fit": "H7", "stacked": True, "upper": 0.012, "lower": 0, "limits": [4, 4.012]}, made
    await call("techdraw_set_layout", doc_name=doc, page_name=page, view_name=view, center_marks=True)
    await call("techdraw_update_page", doc_name=doc, page_name=page)  # fails if the marks had made the dimension stale
    section = (await call("techdraw_create_section", doc_name=doc, page_name=page, base_view=view, origin=[0, 10, 0],
                          normal=[0, -1, 0], x=90, y=110, scale=2.0))["name"]
    detail = (await call("techdraw_create_detail", doc_name=doc, page_name=page, base_view=section, anchor=[-5, 0],
                         radius=6, x=250, y=150, scale=6.0))["name"]
    await call("techdraw_update_page", doc_name=doc, page_name=page)
    stored = (await mcp.read("get_properties", doc_name=doc, obj_name=detail))["properties"]
    lines = next(item["value"] for item in stored if item["name"] == "MCPHatch")
    assert len(lines) >= 4, ("the detail of a section is hatched", lines)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        target = Path(folder) / "details.svg"
        await call("techdraw_export_page", doc_name=doc, page_name=page, path=str(target), format="svg")
        raw = target.read_text(encoding="utf-8")
    hidden = [part for part in raw.split("<g ") if 'stroke="#000000"' in part and 'stroke-opacity="0"' in part.split(">")[0]]
    assert not hidden, ("center marks and hatching must be visible", hidden[:1])


async def tolerances(mcp, call, doc, page, view):
    """Fits, limit deviations, exact frames and count prefixes on native dimensions."""
    async def hole():
        listed = await mcp.read("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view)
        return next(item["selection"] for item in listed["edges"] if abs((item.get("radius_mm") or 0) - 2) < 1e-6)

    async def dimension(kind="diameter", **options):
        return await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind, selections=[await hole()], **options)

    made = await dimension(tolerance={"fit": "H7"}, count=3)
    assert made["tolerance"] == {"fit": "H7", "upper": 0.012, "lower": 0, "limits": [4, 4.012]}, made
    assert made["count"] == 3, made
    made = await dimension(tolerance={"upper": 0.1, "lower": -0.1})
    assert made["tolerance"]["limits"] == [3.9, 4.1], made
    made = await dimension(tolerance={"upper": 0.2, "lower": 0.05}, x=250, y=60)
    assert made["tolerance"]["limits"] == [4.05, 4.2], made
    made = await dimension(kind="radius", tolerance={"exact": True}, x=60, y=60)
    assert made["tolerance"] == {"exact": True}, made
    leader = await call("techdraw_create_leader", doc_name=doc, page_name=page, view_name=view, points=[[20, 10], [40, 25]],
                        gdt={"characteristic": "position", "value": 0.02})
    stored = (await mcp.read("get_properties", doc_name=doc, obj_name=leader["name"]))["properties"]
    stored = {item["name"]: item["value"] for item in stored}
    scale = {item["name"]: item["value"] for item in (await mcp.read("get_properties", doc_name=doc, obj_name=view))["properties"]}["Scale"]
    tip = [stored[key]["value"] if isinstance(stored[key], dict) else stored[key] for key in "XY"]
    assert abs(tip[0] * scale - 20) < 1e-6 and abs(tip[1] * scale - 10) < 1e-6, ("the tip belongs on the first point", tip, scale)
    assert stored["WayPoints"][0][:2] == [0, 0] and abs(stored["WayPoints"][1][1] + 15) < 1e-6, stored["WayPoints"]
    before = await mcp.read("techdraw_inspect_page", doc_name=doc, page_name=page)
    for kind, wrong in (("diameter", {"fit": "Z7"}), ("diameter", {"fit": "H7", "exact": True}), ("diameter", {"upper": 0.1}),
                        ("diameter", {"upper": -0.1, "lower": 0.1}), ("radius", {"fit": "H7"}), ("diameter", {})):
        refused = await mcp.call("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind, selections=[await hole()],
                                 x=60, y=60, tolerance=wrong)
        assert refused.is_error, wrong
    after = await mcp.read("techdraw_update_page", doc_name=doc, page_name=page)
    assert len(after["dimensions"]) == len(before["dimensions"]), "a refused tolerance must not leave a dimension"
    assert sum("tolerance" in item for item in after["dimensions"]) == 4, after["dimensions"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:  # what is printed: always mm, never micrometres
        target = Path(folder) / "page.svg"
        await call("techdraw_export_page", doc_name=doc, page_name=page, path=str(target), format="svg")
        raw = target.read_text(encoding="utf-8")
    printed = raw.replace(",", ".")
    frame = {item["name"]: item["value"] for item in (await mcp.read(
        "get_properties", doc_name=doc, obj_name=leader["gdt_symbol"]))["properties"]}["Symbol"]
    assert ("0,02" if "(+0,012/0)" in raw else "0.02") in frame, "the frame uses the decimal sign of the dimensions"
    assert "\u00b1 \u00b1" not in printed and "\u00b1\u00b1" not in printed, "TechDraw adds the plus-minus sign itself"
    for text in ("4 H7 (+0.012/0)", "\u00b10.1", "+0.2/+0.05"):
        assert text in printed, (text, [part for part in printed.split("<") if part.startswith("text") or "tspan" in part])


async def forms(mcp, call, doc):
    body = (await call("partdesign_body", doc_name=doc, name="FormBody"))["name"]
    sketch = (await call("create_sketch", doc_name=doc, body_name=body, name="FormBase", plane="XY"))["name"]
    await call("sketch_add_profile", doc_name=doc, sketch_name=sketch, name="Plate",
               profile={"kind": "rectangle", "width": 80, "height": 60})
    await call("partdesign_pad", doc_name=doc, sketch_name=sketch, length=10, name="FormPad")

    async def top(z):
        found = await mcp.read("select_subelement", doc_name=doc, obj_name=body, kind="face", filters={"position": [0, 0, z]})
        assert "selection" in found, found
        return found["selection"]

    async def top_of_plate():
        found = await mcp.read("list_subelements", doc_name=doc, obj_name=body, kind="face", filters={"normal": [0, 0, 1]})
        items = found["items"] if "items" in found else found["candidates"]
        best = max(items, key=lambda item: item["area"])
        return best["selection"]

    async def feature(**arguments):
        return await call("partdesign_face_feature", doc_name=doc, face_selection=await top_of_plate(), **arguments)

    made = await feature(operation="boss", shape={"kind": "circle", "diameter": 8, "position": [-30, -20]}, height=6, screw="M3")
    core = made["volume_change"]
    assert abs(core - 3.14159265 * (16 - 1.25 ** 2) * 6) < 0.5, made
    made = await feature(operation="rib", rib={"from": [-10, -20], "to": [20, -20], "thickness": 2, "height": 8, "end_height": 0})
    assert abs(made["volume_change"] - 30 * 8 / 2 * 2) < 1e-3, made
    made = await feature(operation="snap_hook", hook={"width": 6, "height": 12, "thickness": 2, "overhang": 1.5,
                                                      "position": [25, 15], "angle": 180})
    assert abs(made["volume_change"] - (2 * 12 + 1.5 * 2.7 / 2) * 6) < 1e-3, made
    made = await feature(operation="dome", shape={"kind": "circle", "diameter": 20, "position": [-15, 10]}, height=4)
    assert abs(made["volume_change"] - 3.14159265 * 4 * (3 * 100 + 16) / 6) < 0.5, made
    before = await volume_of(mcp, doc, body)
    pulled = await feature(operation="press_pull", height=-3)
    assert pulled["volume_change"] < -1000 and await volume_of(mcp, doc, body) < before, pulled
    # the same on a tilted body: the face forms stand on the face, not on the document axes
    await call("set_placement", doc_name=doc, obj_name=body, ry=20)
    tilted = await mcp.read("list_subelements", doc_name=doc, obj_name=pulled["name"], kind="face",
                            filters={"geometry_type": "plane", "normal": [0.34202, 0, 0.939693]})
    largest = max(tilted["items"], key=lambda item: item["area"])["selection"]
    made = await call("partdesign_face_feature", doc_name=doc, face_selection=largest, operation="dome",
                      shape={"kind": "circle", "diameter": 6, "position": [20, -5]}, height=2)
    assert abs(made["volume_change"] - 3.14159265 * 2 * (3 * 9 + 4) / 6) < 0.2, made


async def lettering(mcp, call, doc):
    roll = (await call("part_cylinder", doc_name=doc, radius=20, height=30, name="Roll"))["name"]
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=roll, kind="face")
    items = listed["items"] if "items" in listed else listed["candidates"]
    side = max(items, key=lambda item: item["area"])["selection"]
    raised = await call("part_shapestring", doc_name=doc, text="AB", height=8, face_selection=side, depth=1.0)
    assert 10 < raised["volume_change"] < 8 * 16 * 1.3, raised
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=raised["name"], kind="face", filters={"normal": [0, 0, 1]})
    items = listed["items"] if "items" in listed else listed["candidates"]
    top = max(items, key=lambda item: item["area"])["selection"]
    engraved = await call("part_shapestring", doc_name=doc, text="X1", height=6, face_selection=top, depth=-0.5)
    assert engraved["volume_change"] < -1, engraved
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=engraved["name"], kind="face")
    items = listed["items"] if "items" in listed else listed["candidates"]
    side = max(items, key=lambda item: item["area"])["selection"]
    assert (await mcp.call("part_shapestring", doc_name=doc, text="far too wide for it", height=10,
                           face_selection=side, depth=1.0)).is_error
    # the lettered roll grows: regenerating follows it, keeps the object and takes a new text
    await call("set_properties", doc_name=doc, obj_name=roll, values={"Height": {"value": 50, "unit": "mm"}})
    before = await volume_of(mcp, doc, raised["name"])
    again = await call("part_regenerate", doc_name=doc, obj_name=raised["name"], changes={"text": "ABC"})
    assert again["name"] == raised["name"] and again["warnings"] and again["volume_change"] > raised["volume_change"], again
    assert abs(await volume_of(mcp, doc, raised["name"]) - before - 3.14159265 * 400 * 20 - again["volume_change"]
               + raised["volume_change"]) < 0.5, again
    for wrong in ({"obj_name": roll}, {"obj_name": raised["name"], "changes": {"face_selection": side}}):
        assert (await mcp.call("part_regenerate", doc_name=doc, **wrong)).is_error, wrong


async def surfaces(mcp, call, doc):
    drum = (await call("part_cone", doc_name=doc, radius1=10, radius2=8, height=2, name="Drum"))["name"]
    listed = await mcp.read("list_subelements", doc_name=doc, obj_name=drum, kind="face")
    items = listed["items"] if "items" in listed else listed["candidates"]
    side = min(items, key=lambda item: item["area"])["selection"]["subelement"]
    edges = await mcp.read("list_subelements", doc_name=doc, obj_name=drum, kind="edge", filters={"position": [0, 0, 2]})
    items = edges["items"] if "items" in edges else edges["candidates"]
    rim = next(item["selection"]["subelement"] for item in items if abs(item["position"][2] - 2) < 1e-6)
    patch = await call("part_surface", doc_name=doc, kind="filling", name="Patch",
                       sources=[{"obj_name": drum, "edges": [rim], "faces": [side]}], tangent=True)
    assert patch["area"] > 3.14159265 * 64 + 1, patch
    sheet = (await call("part_box", doc_name=doc, length=40, width=40, height=1, name="Sheet"))["name"]
    edges = await mcp.read("list_subelements", doc_name=doc, obj_name=sheet, kind="edge")
    items = edges["items"] if "items" in edges else edges["candidates"]
    loop = [item["selection"]["subelement"] for item in items if abs(item["position"][2] - 1) < 1e-6]
    flat = await call("part_surface", doc_name=doc, kind="geom_fill", name="Flat", sources=[{"obj_name": sheet, "edges": loop}])
    punch = (await call("part_cylinder", doc_name=doc, radius=5, height=10, name="Punch"))["name"]
    await call("set_placement", doc_name=doc, obj_name=punch, x=20, y=20, z=-4)
    trimmed = await call("part_surface", doc_name=doc, kind="trim", keep=[2, 2, 1],
                         sources=[{"obj_name": flat["name"]}, {"obj_name": punch}])
    assert abs(trimmed["area"] - (1600 - 3.14159265 * 25)) < 1e-2, trimmed
    await call("set_properties", doc_name=doc, obj_name=punch, values={"Radius": {"value": 8, "unit": "mm"}})
    again = await call("part_regenerate", doc_name=doc, obj_name=trimmed["name"])
    assert again["name"] == trimmed["name"] and abs(again["area"] - (1600 - 3.14159265 * 64)) < 1e-2, again
    again = await call("part_regenerate", doc_name=doc, obj_name=trimmed["name"], changes={"keep": [20, 20, 1]})
    assert abs(again["area"] - 3.14159265 * 64) < 1e-2, again


async def standard_parts(mcp, call, doc):
    screw = await call("part_standard", doc_name=doc, kind="socket_head_screw", size="M6", length=20, position=[0, 0, 100])
    assert screw["designation"] == "ISO 4762 M6x20" and screw["warnings"], screw
    washer = await call("part_standard", doc_name=doc, kind="washer", size="m8")
    assert abs(await volume_of(mcp, doc, washer["name"]) - 3.14159265 / 4 * (16 ** 2 - 8.4 ** 2) * 1.6) < 1e-3, washer
    # head 10 x 6 mm, shank 6 x 20 mm, less a hexagon socket of 5 mm, 3 mm deep
    expected = 3.14159265 * (25 * 6 + 9 * 20) - 3 ** 0.5 / 2 * 25 * 3
    assert abs(await volume_of(mcp, doc, screw["name"]) - expected) < 1e-2, screw
    for wrong in ({"kind": "washer", "size": "M7"}, {"kind": "washer", "size": "M8", "length": 5},
                  {"kind": "hex_head_screw", "size": "M8"}):
        assert (await mcp.call("part_standard", doc_name=doc, **wrong)).is_error, wrong
    # another length and size on the same object; the label follows while it is still the designation
    longer = await call("part_regenerate", doc_name=doc, obj_name=screw["name"], changes={"length": 30})
    assert longer["name"] == screw["name"] and longer["label"] == "ISO 4762 M6x30", longer
    assert abs(await volume_of(mcp, doc, screw["name"]) - expected - 3.14159265 * 90) < 1e-2, longer
    assert (await mcp.call("part_regenerate", doc_name=doc, obj_name=screw["name"], changes={"size": "M7"})).is_error


async def hole_edge(mcp, doc, obj, diameter, z):
    rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="edge", filters={"geometry_type": "circle"}))["items"]
    found = [row for row in rows if abs(row["position"][2] - z) < 1e-6 and abs(row["length"] - 3.14159265 * diameter) < 1e-3]
    assert len(found) == 1, (obj, diameter, z, rows)
    return found[0]["selection"]


async def seated_parts(mcp, call, doc):
    """Size and length from the holes: a 10 mm plate with a 6.6 hole on a block with a tapped hole (5.0), and a through hole."""
    async def drilled(name, z, height, holes):
        plate = (await call("part_box", doc_name=doc, name=name, length=60, width=30, height=height, x=300, y=0, z=z))["name"]
        for number, (x, diameter) in enumerate(holes):
            tool = (await call("part_cylinder", doc_name=doc, name=f"{name}Drill{number}", radius=diameter / 2, height=height,
                               x=x, y=15, z=z))["name"]
            plate = (await call("boolean_cut", doc_name=doc, base_name=plate, tool_name=tool, name=f"{name}Cut{number}"))["name"]
        return plate

    lid = await drilled("SeatLid", 20, 10, ((315, 6.6), (345, 9)))
    await drilled("SeatBase", 0, 20, ((315, 5.0), (345, 9)))
    screw = await call("part_standard", doc_name=doc, kind="socket_head_screw", seat=await hole_edge(mcp, doc, lid, 6.6, 30))
    assert screw["designation"] == "ISO 4762 M6x16", screw        # 10 clamped + 6 in the thread
    edge = await hole_edge(mcp, doc, lid, 9, 30)
    bolt = await call("part_standard", doc_name=doc, kind="hex_head_screw", seat=edge, seat_offset=1.6)
    assert bolt["designation"] == "ISO 4017 M8x45", bolt          # 30 through + 1.6 washer + 6.8 nut + 2.5
    washer = await call("part_standard", doc_name=doc, kind="large_washer", seat=await hole_edge(mcp, doc, lid, 9, 30))
    assert washer["designation"] == "ISO 7093-1 M8", washer
    for kind, size, length in (("button_head_screw", "M5", 12), ("set_screw", "M6", 10), ("thin_hex_nut", "M8", None),
                               ("ball_bearing", "6900", None)):
        extra = {} if length is None else {"length": length}
        made = await call("part_standard", doc_name=doc, kind=kind, size=size, position=[400, 0, 0], **extra)
        assert await volume_of(mcp, doc, made["name"]) > 0, made
    assert (await mcp.call("part_standard", doc_name=doc, kind="washer")).is_error


async def other_formats(mcp, call, doc, directory):
    """Point clouds, a deviation check against the solid they came from, and a Gerber board outline."""
    plate = (await call("part_box", doc_name=doc, name="Board", length=50, width=30, height=2, x=500, y=0, z=0))["name"]
    drill = (await call("part_cylinder", doc_name=doc, name="BoardDrill", radius=3, height=2, x=510, y=10, z=0))["name"]
    board = (await call("boolean_cut", doc_name=doc, base_name=plate, tool_name=drill, name="BoardCut"))["name"]
    for kind in ("xyz", "ply", "pcd"):
        path = str(directory / f"cloud.{kind}")
        written = await call("exchange_export", doc_name=doc, obj_names=[board], path=path, options={"format": kind})
        assert written["bytes"] > 50, written
        read = await call("exchange_import", doc_name=doc, path=path, format=kind)
        cloud = read["objects"][0]
        assert cloud["points"] > 20 and abs(cloud["bbox_mm"]["max"][0] - 550) < 1e-4, cloud
        checked = await call("mesh_inspect", doc_name=doc, obj_name=read["references"][0]["object"], compare_to=board)
        assert checked["deviation"]["max_mm"] < 1e-4, checked
    far = (await call("part_box", doc_name=doc, name="Shifted", length=50, width=30, height=3, x=500, y=0, z=0))["name"]
    checked = await call("mesh_inspect", doc_name=doc, obj_name=read["references"][0]["object"], compare_to=far)
    assert checked["deviation"]["max_mm"] > 0.9, checked
    path = str(directory / "board.gbr")
    await call("exchange_export", doc_name=doc, obj_names=[board], path=path, options={"format": "gerber"})
    text = Path(path).read_text()
    assert "%MOMM*%" in text and ("G02*" in text or "G03*" in text) and text.rstrip().endswith("M02*"), text
    read = await call("exchange_import", doc_name=doc, path=path, format="gerber")
    lengths = sorted(sum(curve["length_mm"] for curve in item["curves"]) for item in read["objects"])
    assert len(lengths) == 2 and abs(lengths[0] - 6 * 3.14159265) < 1e-3 and abs(lengths[1] - 160) < 1e-3, read


async def welds(mcp, call, doc):
    """A rib standing on a plate: two seams of a3 along its long sides."""
    plate = (await call("part_box", doc_name=doc, name="Base", length=100, width=60, height=8))["name"]
    rib = (await call("part_box", doc_name=doc, name="Rib", length=80, width=6, height=30))["name"]
    await call("set_placement", doc_name=doc, obj_name=rib, x=10, y=27, z=8)

    async def face(name, normal):
        data = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                              filters={"geometry_type": "plane", "normal": normal})
        return data["items"][0]["selection"]

    top = await face(plate, [0, 0, 1])
    seams = [{"face1": await face(rib, normal), "face2": top, "a_mm": 3} for normal in ([0, 1, 0], [0, -1, 0])]
    made = await call("part_weld", doc_name=doc, seams=seams, sheet_name="Seams")
    assert [item["length_mm"] for item in made["seams"]] == [80, 80] and made["total"]["length_mm"] == 160, made
    assert made["seams"][0]["leg_mm"] == round(3 * 2 ** 0.5, 3), made
    # triangle of two legs 4.243 mm = 9 mm^2 over 80 mm; outside the rib, on the plate
    assert abs(await volume_of(mcp, doc, made["seams"][0]["object"]) - 720) < 1e-6, made
    for seam in made["seams"]:   # the bead lies against both parts without sharing volume with them
        for part in (plate, rib):
            hit = await mcp.read("check_interference", first={"document": doc, "object": part},
                                 second={"document": doc, "object": seam["object"]})
            assert hit["interference"] is False, hit
    cells = json.dumps(await mcp.read("read_spreadsheet", doc_name=doc, obj_name=made["sheet"], cell_range="A1:G4"))
    assert "160" in cells, cells
    # the rib gets longer and moves: the seam follows it; a new throat thickness changes its section
    first = made["seams"][0]["object"]
    await call("set_properties", doc_name=doc, obj_name=rib, values={"Length": {"value": 60, "unit": "mm"}})
    await call("set_placement", doc_name=doc, obj_name=rib, x=20, y=27, z=8)
    again = await call("part_regenerate", doc_name=doc, obj_name=first)
    assert again["name"] == first and again["length_mm"] == 60 and again["warnings"], again
    again = await call("part_regenerate", doc_name=doc, obj_name=first, changes={"a_mm": 4})
    assert abs(again["volume_mm3"] - 16 * 60) < 0.1, again
    seams = [{"face1": await face(rib, [0, 1, 0]), "face2": await face(plate, [0, 0, -1]), "a_mm": 3}]
    assert (await mcp.call("part_weld", doc_name=doc, seams=seams)).is_error


async def freeform(mcp, call, doc):
    """Untrim a face with a hole; bridge two plates at different heights with a G2 transition surface."""
    holed = (await call("part_box", doc_name=doc, name="Holed", length=40, width=30, height=5))["name"]
    drill = (await call("part_cylinder", doc_name=doc, radius=6, height=10, name="Drill"))["name"]
    await call("set_placement", doc_name=doc, obj_name=drill, x=20, y=15, z=-2)
    cut = (await call("boolean_cut", doc_name=doc, base_name=holed, tool_name=drill))["name"]

    async def face(name, normal):
        data = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                              filters={"geometry_type": "plane", "normal": normal})
        return data["items"][0]["selection"]["subelement"]

    whole = await call("part_surface", doc_name=doc, kind="untrim", sources=[{"obj_name": cut, "faces": [await face(cut, [0, 0, 1])]}])
    assert abs(whole["area"] - 1200) < 1e-6 and whole["area_before"] < 1100, whole
    sources = []
    for name, x, z, side in (("Left", 100, 0, 30), ("Right", 160, 12, 160)):
        plate = (await call("part_box", doc_name=doc, name=name, length=30, width=40, height=2))["name"]
        await call("set_placement", doc_name=doc, obj_name=plate, x=x if name == "Left" else x, y=0, z=z)
        top = await face(plate, [0, 0, 1])
        edges = await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="edge")
        wanted = 130 if name == "Left" else 160
        edge = next(item["selection"]["subelement"] for item in edges["items"]
                    if abs(item["position"][0] - wanted) < 1e-6 and abs(item["position"][2] - (z + 2)) < 1e-6)
        sources.append({"obj_name": plate, "edges": [edge], "faces": [top]})
    for continuity in ("G1", "G2"):
        bridge = await call("part_surface", doc_name=doc, kind="blend", sources=sources, continuity=continuity)
        # 30 mm apart and 12 mm up, 40 mm wide: an S-shaped surface a little longer than the straight ramp of 1292 mm^2
        assert 1290 < bridge["area"] < 1500 and bridge["continuity"] == continuity, bridge
    await call("set_placement", doc_name=doc, obj_name=sources[1]["obj_name"], x=170, y=0, z=12)
    again = await call("part_regenerate", doc_name=doc, obj_name=bridge["name"])
    assert again["name"] == bridge["name"] and again["area"] > bridge["area"] + 300 and again["warnings"], again
    again = await call("part_regenerate", doc_name=doc, obj_name=bridge["name"], changes={"continuity": "G1"})
    assert again["continuity"] == "G1", again
    assert (await mcp.call("part_surface", doc_name=doc, kind="untrim", continuity="G2",
                           sources=[{"obj_name": cut, "faces": ["Face1"]}])).is_error
    # freeform: a surface through a point grid, and the same thickened to a solid
    grid = [[[x * 10, y * 10 + 200, 4 * math.sin(x / 2) * math.cos(y / 2)] for y in range(5)] for x in range(6)]
    wave = await call("part_surface", doc_name=doc, kind="points", points=grid)
    assert 2000 < wave["area"] < 2100 and wave["max_point_distance_mm"] < 1e-6, wave
    shell = await call("part_surface", doc_name=doc, kind="points", points=grid, thickness=2)
    assert abs(shell["volume"] / wave["area"] - 2) < 0.05, shell
    for wrong in ({"points": [[[0, 0, 0], [0, 0, 0]], [[10, 0, 0], [10, 10, 0]]]}, {"points": [[[0, 0, 0], [1, 0, 0]], [[0, 1, 0]]]},
                  {}, {"points": grid, "thickness": 0}):
        assert (await mcp.call("part_surface", doc_name=doc, kind="points", **wrong)).is_error, wrong


async def frames(mcp, call, doc):
    skeleton = (await call("create_sketch", doc_name=doc, name="Skeleton", plane="XY"))["name"]
    await call("sketch_add_profile", doc_name=doc, sketch_name=skeleton, name="Outline",
               profile={"kind": "rectangle", "width": 100, "height": 60})
    made = await call("part_sweep", doc_name=doc, path_name=skeleton,
                      frame={"section": "rect_tube", "width": 20, "thickness": 2})
    assert made["cut_list"] == [{"quantity": 2, "length_mm": 120.0, "cuts_deg": [45.0, 45.0]},
                                {"quantity": 2, "length_mm": 80.0, "cuts_deg": [45.0, 45.0]}], made
    assert abs(await volume_of(mcp, doc, made["name"]) - (400 - 256) * 320) < 1e-3, made
    await call("set_placement", doc_name=doc, obj_name=made["name"], x=0, y=0, z=40)
    again = await call("part_regenerate", doc_name=doc, obj_name=made["name"],
                       changes={"frame": {"section": "rect_tube", "width": 20, "thickness": 4}})
    assert again["name"] == made["name"] and again["stock_length_mm"] == 400, again
    assert abs(await volume_of(mcp, doc, made["name"]) - (400 - 144) * 320) < 1e-3, again
    mass = await mcp.read("get_mass_properties", doc_name=doc, obj_names=[made["name"]])
    assert "40.0" in json.dumps(mass), mass   # the frame stays where it was moved to
    post = (await call("draft_create_element", doc_name=doc, spec={"kind": "wire", "points": [[200, 0, 0], [200, 0, 100],
                                                                                                [300, 0, 100]]}))
    made = await call("part_sweep", doc_name=doc, path_name=post["name"], frame={"section": "round_tube", "width": 20, "thickness": 2})
    assert made["cut_list"] == [{"quantity": 2, "length_mm": 110.0, "cuts_deg": [0.0, 45.0]}], made


async def bolt_circle(mcp, call, doc):
    """A bolt circle bound to variables follows them; a refused one leaves nothing behind."""
    await call("create_varset", doc_name=doc, name="Bolts", variables=[
        {"name": "Count", "type": "integer", "value": 4}, {"name": "Ring", "type": "length", "value": 30}])
    body = (await call("partdesign_body", doc_name=doc, name="RingPlate"))["name"]
    plate = (await call("partdesign_primitive", doc_name=doc, body_name=body, kind="box", length=60, width=60, height=10))["name"]

    async def face():  # asked again for every call: a rolled back one makes older selections stale
        faces = await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="face",
                               filters={"geometry_type": "plane", "normal": [0, 0, 1]})
        return faces["items"][0]["selection"]

    def pattern(count, ring):
        return {"kind": "bolt_circle", "count": count, "pitch_diameter": ring}

    async def names():
        return [item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100))["objects"]]

    before = await names()
    for count, ring, code in (("Bolts.Count", "Bolts.Ring * 2", "invalid_arguments"), ("Bolts.Count / 8", "Bolts.Ring", "invalid_arguments"),
                              ("Bolts.Count", "Bolts.Nothing", "invalid_expression")):
        refused = await mcp.failure("partdesign_hole_pattern", doc_name=doc, face_selection=await face(), diameter=5, through_all=True,
                                    pattern=pattern({"expression": count}, {"expression": ring}))
        assert refused["code"] == code and await names() == before, (count, ring, refused)
    made = await call("partdesign_hole_pattern", doc_name=doc, face_selection=await face(), diameter=5, through_all=True,
                      pattern=pattern({"expression": "Bolts.Count"}, {"expression": "Bolts.Ring"}))
    assert made["holes"] == 4, made
    each = 3.141592653589793 * 2.5 ** 2 * 10
    for count, ring in ((4, 30), (7, 45), (2, 20)):
        await call("edit_varset", doc_name=doc, varset_name="Bolts", set_values={"Count": count, "Ring": ring})
        await call("recompute_document", doc_name=doc)
        assert abs(await volume_of(mcp, doc, body) - (60 * 60 * 10 - count * each)) < 1e-2, (count, ring)


async def linked_colors(mcp, call, doc):
    """Colouring one component must not touch its source or the other copies; interference_only finds the same overlap."""
    source = (await call("part_box", doc_name=doc, length=10, width=10, height=10, name="LinkSource"))["name"]
    assembly = (await call("assembly_create", doc_name=doc, name="LinkAssembly"))["name"]
    links = [(await call("assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc, source_object=source,
                         name=f"Copy{number}", position=[number * 6, 0, 0]))["name"] for number in range(3)]

    async def look(name):
        await call("recompute_document", doc_name=doc)
        picture = await mcp.call("capture_view", doc_name=doc, objects=[name], width=128, height=128)
        assert not picture.is_error, picture.content
        data = base64.b64decode(next(item.data for item in picture.content if item.type == "image"))
        pixels, at = b"", 8
        while at < len(data):  # only the pixel chunks: FreeCAD writes the time into the PNG
            size = int.from_bytes(data[at:at + 4], "big")
            pixels += data[at + 8:at + 8 + size] if data[at + 4:at + 8] == b"IDAT" else b""
            at += size + 12
        return pixels

    plain = [await look(name) for name in (source, *links)]
    await call("set_color", doc_name=doc, obj_name=links[0], r=0, g=0.8, b=0)
    await call("set_color", doc_name=doc, obj_name=links[1], r=0.9, g=0, b=0)
    colored = [await look(name) for name in (source, *links)]
    assert colored[0] == plain[0] and colored[3] == plain[3], "colouring a link changed its source or another copy"
    assert len({colored[1], colored[2], plain[1]}) == 3, "the two coloured copies must differ"

    exact = await call("assembly_check_collisions", doc_name=doc, assembly_name=assembly)
    quick = await call("assembly_check_collisions", doc_name=doc, assembly_name=assembly, interference_only=True)
    volumes = [{(pair["first"], pair["second"]): round(pair["intersection_volume"], 6) for pair in data["interferences"]}
               for data in (exact, quick)]
    assert volumes[0] == volumes[1] == {(links[0], links[1]): 400.0, (links[1], links[2]): 400.0}, volumes
    assert exact["pairs"][1]["distance"] == 2 and "distance" not in quick["interferences"][0], exact["pairs"]
    some = await call("assembly_check_collisions", doc_name=doc, assembly_name=assembly, between=[[links[0]], links[1:]])
    assert [(pair["first"], pair["second"]) for pair in some["pairs"]] == [(links[0], links[1]), (links[0], links[2])], some["pairs"]
    assert len(some["interferences"]) == 1, some["interferences"]
    for wrong, code in (([[links[0]], [links[0]]], "invalid_arguments"), ([[links[0]], ["Nobody"]], "invalid_reference")):
        failure = await mcp.failure("assembly_check_collisions", doc_name=doc, assembly_name=assembly, between=wrong)
        assert failure["code"] == code, failure


async def volume_of(mcp, doc, name):
    return (await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name]))["objects"][0]["volume_mm3"]


async def run(base):
    gui = ops.Gui("options", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_SELECTION="1") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-options-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
