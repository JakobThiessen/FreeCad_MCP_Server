"""Sheet metal gate (opt-in toolset "sheetmetal") over the real MCP transport with the third-party SheetMetal workbench.

Usage (host venv):  SHEETMETAL_DIR=<folder of the SheetMetal add-on> .venv\\Scripts\\python.exe -B tests\\stagef_sheetmetal.py [--port 9986]
Other runtime: set FREECAD_TEST_EXE. Starts its own isolated FreeCAD GUI, raw Python disabled. Without SHEETMETAL_DIR only the
"add-on missing" message is checked.
"""
import asyncio
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9986
ADDON = os.environ.get("SHEETMETAL_DIR", "")
_start = ops.freecad_process.start


def _start_with_sheetmetal(command, **options):
    return _start(command + ["-M", ADDON] if ADDON else command, **options)


ops.freecad_process.start = _start_with_sheetmetal


async def one_face(mcp, doc, obj, **filters):
    data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters=filters)
    assert data["total"] == 1, data
    return data["items"][0]["selection"]


async def edges(mcp, doc, obj, **filters):
    data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="edge", filters=filters)
    return [item["selection"] for item in data["items"]]


async def failed(mcp, tool, **arguments):
    response = await mcp.call(tool, **arguments)
    assert gate_client.failed(response), (tool, arguments)
    return gate_client.envelope(response)["error"]


async def sketch(mcp, doc, name, lines, **options):
    item = (await mcp.read("create_sketch", doc_name=doc, name=name, **options))["name"]
    for x1, y1, x2, y2 in lines:
        await mcp.read("sketch_add_line", doc_name=doc, sketch_name=item, x1=x1, y1=y1, x2=x2, y2=y2)
    await mcp.read("recompute_document", doc_name=doc)
    return item


async def plate_body(mcp, doc, name, shift):
    """A 100 x 60 x 1.5 plate in its own Body, moved along x by drawing it there."""
    body = (await mcp.read("partdesign_body", doc_name=doc, name=name))["name"]
    x = shift
    outline = await sketch(mcp, doc, name + "Outline",
                           [(x, 0, x + 100, 0), (x + 100, 0, x + 100, 60), (x + 100, 60, x, 60), (x, 60, x, 0)], body_name=body)
    made, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=outline, thickness_mm=1.5, name=name + "Plate")
    return body, made["reference"]["object"]


async def long_edge(mcp, doc, plate):
    """The upper long edge at y = 0."""
    rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="edge",
                           filters={"geometry_type": "line", "length": {"min": 99.9, "max": 100.1}}))["items"]
    return [next(row["selection"] for row in rows if abs(row["position"][2] - 1.5) < 1e-6 and abs(row["position"][1]) < 1e-6)]


async def stage_one(mcp, doc):
    """Miter, relief, hems, fold on a line and the material table."""
    out = {}

    async def undo():
        await mcp.read("undo", doc_name=doc)

    _, plate = await plate_body(mcp, doc, "Miter", 200)

    async def flange(**options):
        made, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=await long_edge(mcp, doc, plate), length_mm=20,
                                 radius_mm=2, **options)
        await undo()
        return made["volume_mm3"]

    out["flange"] = plain = await flange()
    out["miter"] = mitered = await flange(miter_left_deg=30, miter_right_deg=30)
    # each end loses a right triangle of the 20 mm leg: 20 * 20 tan(30) / 2 * 1.5
    assert abs((plain - mitered) - 2 * 200 * math.tan(math.radians(30)) * 1.5) < 40, out
    out["relief_small"] = await flange(gap_left_mm=10, gap_right_mm=10, relief_width_mm=1, relief_depth_mm=1)
    out["relief_large"] = await flange(gap_left_mm=10, gap_right_mm=10, relief_width_mm=4, relief_depth_mm=3)
    assert out["relief_small"] - out["relief_large"] > 5, out

    for kind, height, options in (("Flat", 3.0, {}), ("Open", 4.0, {"opening_mm": 1}), ("Teardrop", None, {"radius_mm": 2}),
                                  ("Rolled", None, {"radius_mm": 2})):
        made, _ = await mcp.data("sheetmetal_add_hem", doc_name=doc, selections=await long_edge(mcp, doc, plate), hem_type=kind,
                                 width_mm=12, **options)
        size = made["size_mm"]
        out["hem_" + kind] = {"volume": round(made["volume_mm3"], 2), "size": [round(v, 3) for v in size]}
        assert made["volume_mm3"] > 9000 and abs(size[0] - 100) < 0.01, out
        if height is not None:
            assert abs(size[2] - height) < 0.02, out
        await undo()
    error = await failed(mcp, "sheetmetal_add_hem", doc_name=doc, selections=await long_edge(mcp, doc, plate), hem_type="Teardrop",
                         width_mm=1, radius_mm=2)
    out["hem_too_short"] = error["code"]

    body, panel = await plate_body(mcp, doc, "Folded", 400)
    line = await sketch(mcp, doc, "BendLine", [(395, 40, 505, 40)], body_name=body, offset=1.5)
    low = await sketch(mcp, doc, "LowLine", [(395, 20, 505, 20)], body_name=body)

    async def top():
        return await one_face(mcp, doc, panel, geometry_type="plane", normal=[0, 0, 1])

    wrong = await failed(mcp, "sheetmetal_fold", doc_name=doc, selection=await top(), sketch_name=low)
    assert wrong["code"] == "invalid_geometry", wrong
    folded, _ = await mcp.data("sheetmetal_fold", doc_name=doc, selection=await top(), sketch_name=line, radius_mm=2, k_factor=0.4)
    out["fold"] = {"volume": round(folded["volume_mm3"], 2), "size": [round(v, 3) for v in folded["size_mm"]]}
    assert 8990 < folded["volume_mm3"] < 9080 and folded["size_mm"][2] > 10, out
    still = await one_face(mcp, doc, folded["reference"]["object"], geometry_type="plane", normal=[0, 0, 1], area={"min": 1000})
    flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=still, k_factor=0.4, name="FoldFlat")
    out["fold_flat"] = flat["flat_size_mm"]
    assert all(abs(a - b) < 0.05 for a, b in zip(flat["flat_size_mm"], [100, 60])), out   # folding keeps the blank

    _, table_plate = await plate_body(mcp, doc, "Table", 600)
    made, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=await long_edge(mcp, doc, table_plate), length_mm=20,
                             radius_mm=2)
    part = made["reference"]["object"]

    async def base_face():
        return await one_face(mcp, doc, part, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})

    sheet = (await mcp.read("create_spreadsheet", doc_name=doc, name="material_steel"))["name"]
    await mcp.read("set_spreadsheet_cells", doc_name=doc, obj_name=sheet,
                   cells={"A1": "Radius / Thickness", "B1": "K-factor (ANSI)", "A2": "1", "B2": "0.40", "A3": "2", "B3": "0.46"})
    flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=await base_face(), material_sheet=sheet, name="TableFlat")
    out["table_rule"] = flat["table_rule"]
    k = 0.40 + 0.06 * (2 / 1.5 - 1) if flat["table_rule"] == "linear" else 0.46
    expected = [100, 60 + (2 + k * 1.5) * math.pi / 2 + 20]
    out["table_flat"] = flat["flat_size_mm"]
    assert all(abs(a - b) < 0.02 for a, b in zip(flat["flat_size_mm"], sorted(expected, reverse=True))), (out, expected)
    both = await failed(mcp, "sheetmetal_unfold", doc_name=doc, selection=await base_face(), material_sheet=sheet, k_factor=0.4)
    await mcp.read("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={"B1": "K"})
    bad = await failed(mcp, "sheetmetal_unfold", doc_name=doc, selection=await base_face(), material_sheet=sheet)
    assert both["code"] == bad["code"] == "invalid_arguments", (both, bad)
    if os.environ.get("SHEET_PICTURE"):   # one hem and the folded part, for a visual check
        import base64
        await mcp.data("sheetmetal_add_hem", doc_name=doc, selections=await long_edge(mcp, doc, plate), hem_type="Teardrop",
                       width_mm=12, radius_mm=2)
        response = await mcp.call("capture_view", doc_name=doc, view="isometric", width=1200, height=600)
        image = next(item for item in response.content if item.type == "image")
        Path(os.environ["SHEET_PICTURE"]).write_bytes(base64.b64decode(image.data))
    return out


async def stage_two(mcp, doc):
    """Ready-made shapes, corner relief, cutout across a bend, conversion of a solid and ripping."""
    out = {}

    async def make(tool, **arguments):
        made, _ = await mcp.data(tool, doc_name=doc, **arguments)
        return made

    async def unfolded(part, label, **filters):
        face = await one_face(mcp, doc, part, geometry_type="plane", **filters)
        flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.4, name=label)
        return [round(v, 3) for v in flat["flat_size_mm"]]

    for index, kind in enumerate(("Flat", "L-Shape", "U-Shape", "Tub", "Hat", "Box")):
        made = await make("sheetmetal_create_shape", shape_type=kind, thickness_mm=1, radius_mm=2, length_mm=100, width_mm=80,
                          height_mm=20, flange_width_mm=10, name=f"Shape{index}")
        out[kind] = {"volume": round(made["volume_mm3"], 1), "size": [round(v, 3) for v in made["size_mm"]]}
    assert abs(out["Flat"]["volume"] - 8000) < 0.1, out
    # outer sizes are kept
    for kind, size in (("L-Shape", [100, 80, 20]), ("U-Shape", [100, 80, 20]), ("Tub", [100, 80, 20])):
        assert all(abs(a - b) < 0.02 for a, b in zip(out[kind]["size"], size)), out
    small = await failed(mcp, "sheetmetal_create_shape", doc_name=doc, shape_type="Tub", thickness_mm=1, radius_mm=2, length_mm=100,
                         width_mm=5, height_mm=20)
    assert small["code"] == "invalid_arguments", small
    u_part = await make("sheetmetal_create_shape", shape_type="U-Shape", thickness_mm=1, radius_mm=2, length_mm=100, width_mm=80,
                        height_mm=20, name="UFlat")
    # U: base 80 - 6 = 74, legs 20 - 3 = 17, two bends (2 + 0.4) * pi / 2
    expected = sorted([100, 74 + 2 * 17 + 2 * 2.4 * math.pi / 2], reverse=True)
    out["u_flat"] = await unfolded(u_part["reference"]["object"], "UFlatPattern", normal=[0, 0, 1], area={"min": 5000})
    assert all(abs(a - b) < 0.02 for a, b in zip(out["u_flat"], expected)), (out, expected)

    # own radius per bend: outer sizes stay, the flat pattern of the unfolding matches the bend table
    for number, (kind, radii) in enumerate((("L-Shape", {"plus_y": 4}), ("U-Shape", {"minus_y": 3}), ("Tub", {"plus_x": 3, "minus_x": 3}),
                                            ("Hat", {"flange_plus_x": 3}), ("Box", {"minus_y": 3}),
                                            ("Box", {"plus_x": 3, "flange_minus_y": 1}))):
        made = await make("sheetmetal_create_shape", shape_type=kind, thickness_mm=1, radius_mm=2, length_mm=100, width_mm=80,
                          height_mm=20, flange_width_mm=10, radii_mm=radii, name=f"Radii{number}")
        name = made["reference"]["object"]
        assert all(abs(a - b) < 0.02 for a, b in zip(made["size_mm"], out[kind]["size"])), (kind, radii, made)
        rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                               filters={"geometry_type": "plane", "normal": [0, 0, -1]}))["items"]
        bottom = max(rows, key=lambda row: row["area"])["selection"]
        table, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=bottom, k_factor=0.4)
        assert sorted({bend["inner_radius_mm"] for bend in table["bends"]}) == sorted({2, *radii.values()} if kind != "L-Shape" else {4}), table
        rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face",
                               filters={"geometry_type": "plane", "normal": [0, 0, -1]}))["items"]
        bottom = max(rows, key=lambda row: row["area"])["selection"]
        flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=bottom, k_factor=0.4, name=f"RadiiFlat{number}")
        assert all(abs(a - b) < 0.05 for a, b in zip(sorted(flat["flat_size_mm"]), sorted(table["flat_size_mm"]))), (kind, radii, flat, table)
        out[f"radii_{number}_{kind}"] = [round(v, 3) for v in flat["flat_size_mm"]]
    wrong = await failed(mcp, "sheetmetal_create_shape", doc_name=doc, shape_type="U-Shape", thickness_mm=1, length_mm=100, width_mm=80,
                         radii_mm={"plus_x": 3})
    assert wrong["code"] == "invalid_arguments", wrong

    # cutout: a slot from the base through the bend into one leg
    part = await make("sheetmetal_create_shape", shape_type="U-Shape", thickness_mm=1, radius_mm=2, length_mm=100, width_mm=80,
                      height_mm=20, name="UCut")
    name = part["reference"]["object"]
    slot = await sketch(mcp, doc, "Slot", [(-5, 20, 5, 20), (5, 20, 5, 50), (5, 50, -5, 50), (-5, 50, -5, 20)], offset=1.0)
    base = await one_face(mcp, doc, name, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000})
    cut = await make("sheetmetal_cutout", selection=base, sketch_name=slot)
    removed = part["volume_mm3"] - cut["volume_mm3"]
    out["cut_removed"] = round(removed, 2)
    assert 10 * 17 < removed < 10 * 40, out    # flat strip up to the bend plus the bend itself
    out["cut_flat"] = await unfolded(cut["reference"]["object"], "CutPattern", normal=[0, 0, 1], area={"min": 4000})
    assert all(abs(a - b) < 0.05 for a, b in zip(out["cut_flat"], expected)), (out, expected)

    # corner relief on two flanges that meet
    body, plate = await plate_body(mcp, doc, "Corner", 800)
    rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="edge", filters={"geometry_type": "line"}))["items"]
    top = [r for r in rows if abs(r["position"][2] - 1.5) < 1e-6]
    pair = [next(r["selection"] for r in top if abs(r["position"][1]) < 1e-6),
            next(r["selection"] for r in top if abs(r["position"][0] - 800) < 1e-6)]
    flanged = await make("sheetmetal_add_flange", selections=pair, length_mm=15, radius_mm=2)
    part = flanged["reference"]["object"]
    rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=part, kind="edge", filters={"geometry_type": "line"}))["items"]
    # the inner bend edges start on the plate face: z = thickness, one along x near y = 0, one along y near x = 800
    inner = [r for r in rows if abs(r["position"][2] - 1.5) < 1e-6]
    along_x = min((r for r in inner if r.get("length", 0) > 80 and abs(r["position"][0] - 850) < 5), key=lambda r: abs(r["position"][1]))
    along_y = min((r for r in inner if 40 < r.get("length", 0) < 70 and abs(r["position"][1] - 30) < 5),
                  key=lambda r: abs(r["position"][0] - 800))
    relieved = await make("sheetmetal_corner_relief", selections=[along_x["selection"], along_y["selection"]], size_mm=4)
    out["relief_removed"] = round(flanged["volume_mm3"] - relieved["volume_mm3"], 2)
    assert out["relief_removed"] > 1, out

    # box solid to sheet: remove the top face, rip the four upright edges
    await mcp.read("part_box", doc_name=doc, name="Crate", length=80, width=60, height=30, x=1000, y=0, z=0)
    lid = await one_face(mcp, doc, "Crate", normal=[0, 0, 1])
    upright = [r["selection"] for r in (await mcp.read("list_subelements", doc_name=doc, obj_name="Crate", kind="edge",
                                                      filters={"geometry_type": "line", "length": {"min": 29.9, "max": 30.1}}))["items"]]
    assert len(upright) == 4, upright
    crate = await make("sheetmetal_from_solid", selections=[lid, *upright], thickness_mm=1, radius_mm=1)
    out["crate"] = {"volume": round(crate["volume_mm3"], 1), "size": [round(v, 3) for v in crate["size_mm"]]}
    assert 1 * 80 * 60 < crate["volume_mm3"] < 1.1 * (80 * 60 + 2 * 30 * (80 + 60)), out
    out["crate_flat"] = await unfolded(crate["reference"]["object"], "CratePattern", normal=[0, 0, 1], area={"min": 3000})
    assert 100 < out["crate_flat"][0] < 145 and 100 < out["crate_flat"][1] < 125, out

    # rip a welded thin-walled corner (two plates joined in an L)
    for label, size in (("WallA", (40, 2, 30)), ("WallB", (2, 40, 30))):
        await mcp.read("part_box", doc_name=doc, name=label, length=size[0], width=size[1], height=size[2], x=1200, y=0, z=0)
    fused = await mcp.read("boolean_fuse", doc_name=doc, name="Angle2", obj_names=["WallA", "WallB"])
    corner = (await mcp.read("list_subelements", doc_name=doc, obj_name=fused["name"], kind="edge",
                             filters={"geometry_type": "line", "length": {"min": 29.9, "max": 30.1}}))["items"]
    inside = [r["selection"] for r in corner if abs(r["position"][0] - 1202) < 1e-6 and abs(r["position"][1] - 2) < 1e-6]
    assert len(inside) == 1, corner
    ripped = await make("sheetmetal_rip", selections=inside, gap_mm=1)
    out["rip_volume"] = round(ripped["volume_mm3"], 2)
    if os.environ.get("SHEET_PICTURE2"):
        import base64
        names = [f"Shape{index}" for index in range(6)]
        response = await mcp.call("capture_view", doc_name=doc, view="isometric", width=1400, height=700, objects=names)
        image = next(item for item in response.content if item.type == "image")
        Path(os.environ["SHEET_PICTURE2"]).write_bytes(base64.b64decode(image.data))
    return out


async def stage_three(mcp, doc, base_dir):
    """Bend table of known shapes and a stamped forming."""
    out = {}

    async def shape(kind, label):
        made, _ = await mcp.data("sheetmetal_create_shape", doc_name=doc, shape_type=kind, thickness_mm=1, radius_mm=2,
                                 length_mm=100, width_mm=80, height_mm=20, flange_width_mm=10, name=label)
        return made["reference"]["object"]

    async def table(part, **options):
        face = await one_face(mcp, doc, part, geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
        data, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=face, **options)
        return data

    csv_path = str(base_dir / "bends.csv")
    u = await table(await shape("U-Shape", "TableU"), k_factor=0.4, csv_path=csv_path)
    assert u["bend_count"] == 2 and u["thickness_mm"] == 1, u
    allowance = 2.4 * math.pi / 2
    for bend in u["bends"]:
        assert (bend["direction"], bend["angle_deg"], bend["inner_radius_mm"], bend["length_mm"]) == ("up", 90, 2, 100), u
        assert abs(bend["allowance_mm"] - allowance) < 1e-3 and abs(bend["deduction_mm"] - (6 - allowance)) < 1e-3, u
    lines = Path(csv_path).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3 and lines[0].startswith("number;direction;angle_deg"), lines
    for kind, expected in (("L-Shape", {"up": 1}), ("Tub", {"up": 4}), ("Hat", {"up": 4, "down": 4}), ("Box", {"up": 8})):
        data = await table(await shape(kind, "Table" + kind[0]))
        counted = {key: sum(1 for bend in data["bends"] if bend["direction"] == key) for key in ("up", "down")}
        out[kind] = {key: value for key, value in counted.items() if value}
        assert out[kind] == expected and all(bend["angle_deg"] == 90 for bend in data["bends"]), (kind, data)
        assert "allowance_mm" not in data["bends"][0], data
    flat = await shape("Flat", "TableFlat0")
    face = await one_face(mcp, doc, flat, geometry_type="plane", normal=[0, 0, 1])
    none = await failed(mcp, "sheetmetal_bend_table", doc_name=doc, selection=face)
    assert none["code"] == "unsupported_geometry", none

    # other angles, a material sheet and a hem
    for label, shift, maker, extra in (("A45", 1600, "flange", {"angle_deg": 45}), ("A135", 1800, "flange", {"angle_deg": 135}),
                                      ("Hem", 2000, "hem", {"hem_type": "Teardrop", "width_mm": 12})):
        _, item = await plate_body(mcp, doc, label, shift)
        tool = "sheetmetal_add_flange" if maker == "flange" else "sheetmetal_add_hem"
        if maker == "flange":
            extra = dict(extra, length_mm=20)
        made, _ = await mcp.data(tool, doc_name=doc, selections=await long_edge(mcp, doc, item), radius_mm=2, **extra)
        face = await one_face(mcp, doc, made["reference"]["object"], geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
        data, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=face, k_factor=0.4)
        assert data["bend_count"] == 1, data
        out[label] = data["bends"][0]
        if label == "A45":
            sheet = (await mcp.read("create_spreadsheet", doc_name=doc, name="material_bend"))["name"]
            await mcp.read("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={
                "A1": "Radius / Thickness", "B1": "K-factor (DIN)", "A2": "1", "B2": "0.60", "A3": "2", "B3": "0.80"})
            face = await one_face(mcp, doc, made["reference"]["object"], geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
            data, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=face, material_sheet=sheet)
            # r/t 1.333: next higher row (no networkx), DIN halves it
            assert data["bends"][0]["k_factor_ansi"] in (0.4, round((0.6 + 0.2 / 3) / 2, 4)), data
    for label, angle in (("A45", 45), ("A135", 135)):
        bend = out[label]
        assert bend["direction"] == "up" and abs(bend["angle_deg"] - angle) < 0.01 and bend["inner_radius_mm"] == 2, out
        assert abs(bend["allowance_mm"] - 2.6 * math.radians(angle)) < 1e-3, out
    assert out["Hem"]["angle_deg"] > 180 and out["Hem"]["deduction_mm"] is None, out

    # forming: a 20 x 10 x 4 block stamped into a plate, once centred and at two sketch points
    body, plate = await plate_body(mcp, doc, "Stamp", 1400)
    await mcp.read("part_box", doc_name=doc, name="Punch", length=20, width=10, height=4, x=1400, y=200, z=0)
    marks = (await mcp.read("create_sketch", doc_name=doc, name="Marks", body_name=body, offset=1.5))["name"]
    for x in (1425, 1475):
        await mcp.read("sketch_add_point", doc_name=doc, sketch_name=marks, x=x, y=30)

    async def stamp(**options):
        top = await one_face(mcp, doc, plate, geometry_type="plane", normal=[0, 0, 1])
        mount = await one_face(mcp, doc, "Punch", geometry_type="plane", normal=[0, 0, -1])
        made, _ = await mcp.data("sheetmetal_add_forming", doc_name=doc, selection=top, tool_selections=[mount], **options)
        await mcp.read("undo", doc_name=doc)
        return {"volume": round(made["volume_mm3"], 2), "size": [round(v, 3) for v in made["size_mm"]]}

    out["stamp"] = await stamp()
    out["stamps"] = await stamp(sketch_name=marks)
    assert out["stamp"]["size"][:2] == [100, 60] and out["stamp"]["size"][2] > 4, out
    assert abs((out["stamps"]["volume"] - 9000) - 2 * (out["stamp"]["volume"] - 9000)) < 0.5, out

    # keep one stamped part: does the workbench unfold it?
    top = await one_face(mcp, doc, plate, geometry_type="plane", normal=[0, 0, 1])
    mount = await one_face(mcp, doc, "Punch", geometry_type="plane", normal=[0, 0, -1])
    made, _ = await mcp.data("sheetmetal_add_forming", doc_name=doc, selection=top, tool_selections=[mount], sketch_name=marks)
    part = made["reference"]["object"]
    if os.environ.get("SHEET_PICTURE3"):
        import base64
        response = await mcp.call("capture_view", doc_name=doc, view="isometric", width=900, height=500, objects=[part])
        image = next(item for item in response.content if item.type == "image")
        Path(os.environ["SHEET_PICTURE3"]).write_bytes(base64.b64decode(image.data))
    face = await one_face(mcp, doc, part, geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
    response = await mcp.call("sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.4, name="StampFlat")
    out["unfold_formed"] = gate_client.envelope(response)["error"]["code"] if gate_client.failed(response) else (
        gate_client.envelope(response)["data"]["flat_size_mm"])
    return out


async def stage_radii(mcp, doc):
    """A radius of its own per flange, the bend lines in the flat pattern and the suggested bend order, against analytic values."""
    out = {}
    _, plate = await plate_body(mcp, doc, "Radii", 3000)

    async def edge_at(obj, **position):
        rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="edge",
                               filters={"geometry_type": "line", "length": {"min": 99.9, "max": 100.1}}))["items"]
        return next(row["selection"] for row in rows
                    if all(abs(row["position"]["xyz".index(axis)] - value) < 1e-6 for axis, value in position.items()))

    async def flange(obj, radius, length, **position):
        made, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=[await edge_at(obj, **position)],
                                 length_mm=length, radius_mm=radius)
        return made["reference"]["object"]

    async def base_face(obj):
        return await one_face(mcp, doc, obj, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})

    async def read(obj, label):
        data, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=await base_face(obj), k_factor=0.4)
        flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=await base_face(obj), k_factor=0.4, name=label)
        assert all(abs(a - b) < 0.02 for a, b in zip(data["flat_size_mm"], flat["flat_size_mm"])), (data, flat)
        return data

    part = await flange(plate, 1, 20, y=0, z=1.5)
    part = await flange(part, 4, 20, y=60, z=1.5)
    data = await read(part, "RadiiFlat")
    allowances = {radius: (radius + 0.4 * 1.5) * math.pi / 2 for radius in (1, 2, 4)}
    bends = {bend["inner_radius_mm"]: bend for bend in data["bends"]}
    assert sorted(bends) == [1, 4], data
    height = 20 + allowances[1] + 60 + allowances[4] + 20
    assert all(abs(a - b) < 0.002 for a, b in zip(data["flat_size_mm"], [height, 100])), (data, height)
    for radius, y in ((1, 20 + allowances[1] / 2), (4, 20 + allowances[1] + 60 + allowances[4] / 2)):
        bend = bends[radius]
        assert abs(bend["allowance_mm"] - allowances[radius]) < 1e-3 and bend["flange_length_mm"] == 20, data
        ends = bend["flat_line_mm"]
        assert ends["from"][0] == 0 and ends["to"][0] == 100 and all(abs(end[1] - y) < 0.002 for end in ends.values()), (bend, y)
    out["radii"] = {"flat": data["flat_size_mm"], "lines": [bend["flat_line_mm"]["from"][1] for bend in data["bends"]]}

    # a lip on the first flange: the flange that carries it must still be flat when the lip is bent
    part = await flange(part, 2, 8, y=-1, z=22.5)
    data = await read(part, "LipFlat")
    assert data["bend_count"] == 3, data
    bends = {bend["inner_radius_mm"]: bend for bend in data["bends"]}
    assert abs(data["flat_size_mm"][0] - (height + allowances[2] + 8)) < 0.002, data
    order = [step["bend"] for step in data["bend_order"]]
    assert order[0] == bends[2]["number"] and order.index(bends[1]["number"]) > 0 and bends[2]["step"] == 1, data
    assert "carries" in data["bend_order"][bends[1]["step"] - 1]["reason"], data
    assert any("heuristic" in text for text in data["warnings"]), data
    out["lip_order"] = [(step["step"], step["bend"]) for step in data["bend_order"]]

    # hat: the four outward lips come before the four walls
    made, _ = await mcp.data("sheetmetal_create_shape", doc_name=doc, shape_type="Hat", thickness_mm=1, radius_mm=2,
                             length_mm=100, width_mm=80, height_mm=20, flange_width_mm=10, name="OrderHat")
    face = await one_face(mcp, doc, made["reference"]["object"], geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
    data, _ = await mcp.data("sheetmetal_bend_table", doc_name=doc, selection=face, k_factor=0.4)
    directions = [data["bends"][step["bend"] - 1]["direction"] for step in data["bend_order"]]
    assert directions == ["down"] * 4 + ["up"] * 4, data
    assert any("punch" in step["reason"] for step in data["bend_order"][4:]), data
    out["hat_flat"] = data["flat_size_mm"]
    return out


async def forming_limits(mcp, doc):
    """Rounded and round tools, an open face, turning and offset, and unfolding a formed part that also has a bend."""
    out = {}

    async def rows(obj, **filters):
        return (await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters=filters))["items"]

    async def stamp(plate, tool, extra=(), **options):
        top = await one_face(mcp, doc, plate, geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
        chosen = [await one_face(mcp, doc, tool, geometry_type="plane", normal=normal) for normal in ([0, 0, -1], *extra)]
        made, _ = await mcp.data("sheetmetal_add_forming", doc_name=doc, selection=top, tool_selections=chosen, **options)
        return made

    async def walls(made, normal):     # inner wall areas of the stamp, facing +x or +y
        found = await rows(made["reference"]["object"], geometry_type="plane", normal=normal)
        return sorted(round(item["area"], 1) for item in found if item["position"][2] < -0.1)

    body, plate = await plate_body(mcp, doc, "Limits", 2400)
    await mcp.read("part_box", doc_name=doc, name="Flat20", length=20, width=10, height=1, x=2400, y=200, z=0)
    closed = await stamp(plate, "Flat20")
    out["shallow"] = {"stretch": closed["stretch_percent"], "t": closed["mean_thickness_mm"]}
    straight = await walls(closed, [1, 0, 0])
    await mcp.read("undo", doc_name=doc)
    turned = await stamp(plate, "Flat20", angle_deg=90)
    assert abs(turned["volume_mm3"] - closed["volume_mm3"]) < 0.5, (turned, closed)
    out["walls"] = {"angle0": straight, "angle90": await walls(turned, [1, 0, 0])}
    assert out["walls"]["angle0"] and out["walls"]["angle90"][0] > 1.5 * out["walls"]["angle0"][0], out
    await mcp.read("undo", doc_name=doc)

    moved = await stamp(plate, "Flat20", offset_x_mm=20)
    floor = [item for item in await rows(moved["reference"]["object"], geometry_type="plane", normal=[0, 0, 1])
             if item["position"][2] < 1.0]
    out["offset_x"] = [round(item["position"][0] - 2400, 2) for item in floor]
    assert out["offset_x"] and all(abs(value - 70) < 0.1 for value in out["offset_x"]), out
    await mcp.read("undo", doc_name=doc)

    await mcp.read("part_cylinder", doc_name=doc, name="Round", radius=6, height=1, x=2500, y=200, z=0)
    made = await stamp(plate, "Round")
    out["round"] = {"volume": round(made["volume_mm3"], 2), "stretch": made["stretch_percent"]}
    assert made["volume_mm3"] > 9000, out
    await mcp.read("undo", doc_name=doc)

    await mcp.read("part_box", doc_name=doc, name="Soft", length=20, width=10, height=4, x=2500, y=240, z=0)
    edges = (await mcp.read("list_subelements", doc_name=doc, obj_name="Soft", kind="edge",
                            filters={"geometry_type": "line"}))["items"]
    top_edges = [item["selection"] for item in edges if abs(item["position"][2] - 4) < 1e-6]
    soft = await mcp.read("part_fillet", doc_name=doc, obj_name="Soft", radius=1.5, edges=top_edges, name="SoftRound")
    made = await stamp(plate, soft["name"])
    out["rounded"] = {"volume": round(made["volume_mm3"], 2), "stretch": made["stretch_percent"], "size": made["size_mm"][2]}
    assert abs(made["size_mm"][2] - 5.5) < 0.01, out
    await mcp.read("undo", doc_name=doc)

    await mcp.read("part_box", doc_name=doc, name="Louver", length=20, width=10, height=3, x=2500, y=300, z=0)
    shut = await stamp(plate, "Louver")
    await mcp.read("undo", doc_name=doc)
    opened = await stamp(plate, "Louver", extra=([0, 1, 0],))
    out["open"] = {"closed": round(shut["volume_mm3"], 2), "open": round(opened["volume_mm3"], 2)}
    assert opened["volume_mm3"] < shut["volume_mm3"] - 50 and out["shallow"]["stretch"] < 100, out
    assert any("tear" in text for text in shut["warnings"]) if shut["stretch_percent"] > 25 else True, shut
    await mcp.read("undo", doc_name=doc)

    # a formed part with a bend unfolds to the same blank as without the forming
    _, bent = await plate_body(mcp, doc, "Both", 2600)
    flanged, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=await long_edge(mcp, doc, bent),
                                length_mm=20, radius_mm=2)
    part = flanged["reference"]["object"]

    async def blank(obj, label):
        face = await one_face(mcp, doc, obj, geometry_type="plane", normal=[0, 0, 1], area={"min": 3000})
        flat, envelope = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.4, name=label)
        return flat

    plain = await blank(part, "PlainFlat")
    made = await stamp(part, "Louver")
    formed = await blank(made["reference"]["object"], "FormedFlat")
    out["blank"] = {"plain": [round(v, 3) for v in plain["flat_size_mm"]], "formed": [round(v, 3) for v in formed["flat_size_mm"]]}
    assert all(abs(a - b) < 0.02 for a, b in zip(plain["flat_size_mm"], formed["flat_size_mm"])), out
    assert any("forming" in text for text in formed["warnings"]) and not any("forming" in text for text in plain["warnings"]), formed
    return out


async def run(base):
    gui = ops.Gui("sheet", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    outcome = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,sheetmetal") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Sheet"))["name"]
            body = (await mcp.read("partdesign_body", doc_name=doc, name="Panel"))["name"]
            outline = await sketch(mcp, doc, "Outline", [(0, 0, 100, 0), (100, 0, 100, 60), (100, 60, 0, 60), (0, 60, 0, 0)],
                                   body_name=body)
            if not ADDON:
                error = await failed(mcp, "sheetmetal_create_base", doc_name=doc, sketch_name=outline, thickness_mm=1.5)
                assert error["code"] == "unsupported_feature" and "Addon manager" in error["message"], error
                return {"ok": True, "addon": "missing", "message": error["message"]}
            plate, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=outline, thickness_mm=1.5)
            assert abs(plate["volume_mm3"] - 9000) < 0.01, plate
            plate = plate["reference"]["object"]
            rows = (await mcp.read("list_subelements", doc_name=doc, obj_name=plate, kind="edge",
                                   filters={"geometry_type": "line", "length": {"min": 99.9, "max": 100.1}}))["items"]
            chosen = [row["selection"] for row in rows if abs(row["position"][2] - 1.5) < 1e-6]
            assert len(chosen) == 2, rows
            flanged, _ = await mcp.data("sheetmetal_add_flange", doc_name=doc, selections=chosen, length_mm=20, radius_mm=2)
            leg = 20 * 1.5 * 100
            bend = math.pi / 4 * (3.5 ** 2 - 2 ** 2) * 100
            assert abs(flanged["volume_mm3"] - (9000 + 2 * (leg + bend))) < 0.5, flanged
            assert abs(sorted(flanged["size_mm"])[0] - (20 + 2 + 1.5)) < 0.01, flanged
            flange = flanged["reference"]["object"]
            await mcp.read("undo", doc_name=doc)
            assert flange not in [item["name"] for item in (await mcp.read("list_objects", doc_name=doc))], "undo"
            await mcp.read("redo", doc_name=doc)
            stale = await failed(mcp, "sheetmetal_add_flange", doc_name=doc, selections=chosen, length_mm=10)
            face = await one_face(mcp, doc, flange, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})
            flat_path = str(base / "panel.dxf")
            flat, _ = await mcp.data("sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.44, dxf_path=flat_path)
            allowance = (2 + 0.44 * 1.5) * math.pi / 2
            expected = sorted([60 + 2 * (allowance + 20), 100], reverse=True)
            assert all(abs(a - b) < 0.05 for a, b in zip(flat["flat_size_mm"], expected)), (flat, expected)
            assert os.path.getsize(flat_path) == flat["dxf_bytes"] > 0
            entities = Path(flat_path).read_text(encoding="utf-8", errors="replace").split()
            assert entities.count("LINE") >= 4 + 2, entities.count("LINE")  # outline and two bend lines
            face = await one_face(mcp, doc, flange, geometry_type="plane", normal=[0, 0, 1], area={"min": 5000, "max": 7000})
            exists = await failed(mcp, "sheetmetal_unfold", doc_name=doc, selection=face, k_factor=0.44, dxf_path=flat_path)
            assert exists["code"] == "file_exists", exists

            # open profile outside a Body: a bent L wall, legs 40 and 30, extruded 50
            profile = await sketch(mcp, doc, "Profile", [(0, 0, 40, 0), (40, 0, 40, 30)], plane="XZ", z_up=True)
            missing = await failed(mcp, "sheetmetal_create_base", doc_name=doc, sketch_name=profile, thickness_mm=1)
            assert missing["code"] == "invalid_arguments", missing
            wall, _ = await mcp.data("sheetmetal_create_base", doc_name=doc, sketch_name=profile, thickness_mm=1, radius_mm=2,
                                     length_mm=50, name="Angle")
            assert wall["profile"] == "open" and 3300 < wall["volume_mm3"] < 3600, wall

            stage1 = await stage_one(mcp, doc)

            stage2 = await stage_two(mcp, doc)

            stage3 = await stage_three(mcp, doc, base)

            limits = await forming_limits(mcp, doc)

            radii = await stage_radii(mcp, doc)

            saved = str(base / "sheet.FCStd")
            await mcp.data("save_document_safe", doc_name=doc, path=saved)
            await mcp.data("close_document_safe", doc_name=doc)
            opened = await mcp.read("open_document", path=saved)
            again = await mcp.read("inspect_object", doc_name=opened["name"], obj_name=flange)
            assert abs(again["shape"]["volume"] - flanged["volume_mm3"]) < 0.5, again["shape"]
            outcome = {"ok": True, "flange_volume_mm3": flanged["volume_mm3"], "flat_size_mm": flat["flat_size_mm"],
                       "expected_flat_mm": expected, "stage1": stage1, "stage2": stage2, "stage3": stage3, "limits": limits, "radii": radii, "wall_volume_mm3": wall["volume_mm3"], "stale_code": stale["code"]}
    finally:
        gui.kill()
    return outcome


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-sheetmetal-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
