"""Gate for freeform modelling: 3D B-splines, lofts and surfaces from them, guided sweeps (1..3 guides, multi-edge
paths), lofts with guides (curve network) and filling guides including their later check.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_surface_freeform.py [--port 9989]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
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

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9989


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Freeform"))["name"]

    async def names():
        return sorted(item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100))["objects"])

    async def refuse(text, tool, **arguments):
        before = await names()
        response = await mcp.call(tool, doc_name=doc, **arguments)
        assert response.is_error and text in str(response.content), (tool, text, response.content)
        assert await names() == before, ("a refused call must leave nothing behind", tool, arguments)

    async def spline(points, **options):
        return await call("part_spline", doc_name=doc, points=points, **options)

    async def volume(name):
        return (await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name]))["objects"][0]["volume_mm3"]

    # --- curves ---
    bent = [[0, 0, 0], [10, 8, 4], [25, -3, 9], [40, 5, 2]]
    curve = await spline(bent)
    assert curve["max_point_distance_mm"] < 1e-6 and curve["num_edges"] == 1 and curve["planar"] is False, curve
    tangent = await spline(bent, start_tangent=[0, 0, 1], end_tangent=[1, 0, 0], name="Tangents")
    assert tangent["max_point_distance_mm"] < 1e-6 and tangent["length_mm"] > curve["length_mm"], tangent
    one_end = await spline(bent, end_tangent=[0, 0, -1], name="OneEnd")
    assert one_end["max_point_distance_mm"] < 1e-6, one_end
    wavy = [[i, 5 * math.sin(i / 5), 0.02 * (-1) ** i] for i in range(40)]
    smooth = await spline(wavy, method="approximate", tolerance=0.1, name="Smooth")
    assert 0 < smooth["max_point_distance_mm"] <= 0.101 and smooth["poles"] < 40, smooth
    for text, wrong in (("must not coincide", {"points": [[0, 0, 0], [0, 0, 0]]}),
                        ("needs 3..1000", {"points": bent[:2], "closed": True}),
                        ("takes no start_tangent", {"points": bent, "closed": True, "start_tangent": [1, 0, 0]}),
                        ("without end tangents", {"points": bent, "method": "approximate", "closed": True}),
                        ("only used with method", {"points": bent, "tolerance": 0.5}),
                        ("zero vector", {"points": bent, "start_tangent": [0, 0, 0]})):
        await refuse(text, "part_spline", **wrong)

    # --- surfaces and solids from such curves ---
    async def ring(z, radius):
        points = [[radius * math.cos(math.tau * i / 8), radius * math.sin(math.tau * i / 8), z] for i in range(8)]
        made = await spline(points, closed=True, name=f"Ring{z}")
        assert made["closed"] and made["planar"], made
        return made["name"]

    loft = await call("part_loft", doc_name=doc, section_names=[await ring(0, 10), await ring(15, 6), await ring(30, 9)])
    assert loft["num_solids"] == 1 and 4500 < loft["volume"] < 6000, loft
    crown = await spline([[12 * math.cos(math.tau * i / 8), 12 * math.sin(math.tau * i / 8), 50 + (i % 2)] for i in range(8)],
                         closed=True, name="Crown")
    skin = await call("part_loft", doc_name=doc, section_names=[await ring(40, 10), crown["name"]], solid=False)
    assert skin["num_faces"] == 1 and skin["shape_valid"], skin
    sections = [(await spline([[0, y, 0], [10, y, h], [20, y, 0]], name=f"Rib{y}"))["name"] for y, h in ((60, 3), (70, 8), (80, 2))]
    sheet = await call("part_surface", doc_name=doc, kind="sections",
                       sources=[{"obj_name": name, "edges": ["Edge1"]} for name in sections])
    assert 200 < sheet["area"] < 600, sheet

    # filling with a guide curve inside the boundary: a flat square bulges up to the arc
    corners = [[0, 100, 0], [40, 100, 0], [40, 140, 0], [0, 140, 0]]
    sides = [(await spline([corners[i], corners[(i + 1) % 4]], name=f"Side{i}"))["name"] for i in range(4)]
    boundary = [{"obj_name": name, "edges": ["Edge1"]} for name in sides]
    flat = await call("part_surface", doc_name=doc, kind="filling", sources=boundary, name="Flat")
    ridge = (await spline([[0, 120, 0], [20, 120, 8], [40, 120, 0]], name="Ridge"))["name"]
    domed = await call("part_surface", doc_name=doc, kind="filling", sources=boundary, name="Domed",
                       guides=[{"obj_name": ridge, "edges": ["Edge1"]}])
    assert abs(flat["area"] - 1600) < 0.1 and domed["area"] > 1700 and domed["guide_check_mm"] < 0.05, (flat, domed)
    far = (await spline([[0, 120, 30], [20, 160, 40], [40, 120, 30]], name="Far"))["name"]
    await refuse("does not follow the guides", "part_surface", kind="filling", sources=boundary,
                 guides=[{"obj_name": far, "edges": ["Edge1"]}])
    await refuse("guides are only used", "part_surface", kind="sections", sources=boundary[:2],
                 guides=[{"obj_name": ridge, "edges": ["Edge1"]}])
    await refuse("also be a boundary edge", "part_surface", kind="filling", sources=boundary, guides=boundary[:1])

    # --- guided sweeps ---
    async def square(x, name):
        made = await call("create_sketch", doc_name=doc, name=name, plane="XY")
        await call("sketch_add_rectangle", doc_name=doc, sketch_name=made["name"], x1=x - 5, y1=-5, x2=x + 5, y2=5)
        edges = (await mcp.read("list_subelements", doc_name=doc, obj_name=made["name"], kind="edge"))["items"]
        return (await call("part_wire", doc_name=doc, obj_name=made["name"], closed=True, name=name + "Wire",
                           edges=[item["selection"] for item in edges]))["name"]

    async def line(start, end, name):
        return (await spline([start, end], name=name))["name"]

    # boundary: a square whose corner follows a slanted line grows from 10 to 20 mm
    profile, path, rail = await square(0, "Grow"), await line([0, 0, 0], [0, 0, 100], "Path1"), await line(
        [5, 5, 0], [10, 10, 100], "Rail")
    grown = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=path, guide_names=[rail],
                       guide_mode="boundary", name="Grown")
    assert grown["num_solids"] == 1 and abs(grown["volume"] - 100 * 100 * 7 / 3) < 5, grown
    assert grown["guide_check_mm"] < 0.05 and grown["scale_range"] == [1.0, 2.0], grown

    # orientation: the square turns by the 90 degrees of the helical guide, its size stays
    profile, path = await square(0, "Turn"), await line([0, 0, 0], [0, 0, 100], "Path2")
    helix = [[20 * math.cos(math.pi / 2 * i / 8), 20 * math.sin(math.pi / 2 * i / 8), 100 * i / 8] for i in range(9)]
    twist = (await spline(helix, name="Twist"))["name"]
    turned = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=path, guide_names=[twist], name="Turned")
    assert abs(turned["volume"] - 10000) < 5 and abs(turned["turn_between_ends_deg"] - 90) < 0.01, turned
    assert turned["guide_mode"] == "orientation" and turned["guide_check_mm"] < 0.05, turned

    # curved path: a concentric arc as guide keeps the profile as it is
    arc = [[50 - 50 * math.cos(a), 0, 50 * math.sin(a)] for a in (math.pi / 2 * i / 12 for i in range(13))]
    outer = [[50 - 55 * math.cos(a), 0, 55 * math.sin(a)] for a in (math.pi / 2 * i / 12 for i in range(13))]
    profile = await square(0, "Bend")
    path = (await spline(arc, name="Path3", start_tangent=[0, 0, 1], end_tangent=[1, 0, 0]))["name"]
    beside = (await spline(outer, name="Outer", start_tangent=[0, 0, 1], end_tangent=[1, 0, 0]))["name"]
    bend = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=path, guide_names=[beside],
                      guide_mode="boundary", name="Bent")
    assert abs(bend["volume"] - 100 * 25 * math.pi) < 20 and abs(bend["scale_range"][1] - 1) < 0.015, bend

    # refusals
    profile, path = await square(0, "Bad"), await line([0, 0, 0], [0, 0, 100], "Path4")
    short = await line([5, 5, 0], [8, 8, 50], "Short")
    away = await line([20, 0, 0], [30, 0, 100], "Away")
    good = await line([5, 5, 0], [6, 6, 100], "Good")
    base = {"profile_name": profile, "path_name": path}
    await refuse("does not reach along the whole path", "part_sweep", guide_names=[short], **base)
    await refuse("start on the profile", "part_sweep", guide_names=[away], guide_mode="boundary", **base)
    await refuse("touches or crosses the path", "part_sweep", guide_names=[path], profile_name=profile,
                 path_name=await line([0, 0, 0], [0, 0, 50], "Path5"))
    await refuse("leave frenet", "part_sweep", guide_names=[good], frenet=True, **base)
    await refuse("only used together", "part_sweep", guide_mode="boundary", **base)
    round_wire = await ring(0.0, 4)
    await refuse("round about the path", "part_sweep", profile_name=round_wire, path_name=path, guide_names=[good])
    # a refused guide must not spoil the plain sweep
    plain = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=path)
    assert abs(plain["volume"] - 10000) < 1e-3 and abs(await volume(plain["name"]) - 10000) < 1e-3, plain

    # --- several guides ---
    # width and height grow independently: corner guides (0,5 side) and (5,0 side) with the path point fixed
    async def two_guides(tag, first, second, expected, follows):
        profile, path = await square(0, f"Multi{tag}"), await line([0, 0, 0], [0, 0, 100], f"MultiPath{tag}")
        rails = [await line(*first, f"RailA{tag}"), await line(*second, f"RailB{tag}")]
        made = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=path, guide_names=rails,
                          name=f"Multi{tag}Sweep")
        assert made["num_solids"] == 1 and abs(made["volume"] - expected) < 5, made
        assert made["guide_mode"] == "boundary" and made["follows"] == follows and made["guide_check_mm"] < 0.05, made

    # x doubles (10 -> 20), y stays: volume = 100 * 10 * 15
    await two_guides("Wide", ([5, 5, 0], [10, 5, 100]), ([5, -5, 0], [10, -5, 100]), 15000, "path_and_2_guides")
    # guides left and right of the path: the right one moves out by 10, so the square grows evenly to 20 and moves
    await two_guides("Sides", ([-5, 0, 0], [-5, 0, 100]), ([5, 0, 0], [15, 0, 100]), 100 * 100 * 7 / 3, "2_guides")
    profile, path = await square(0, "Three"), await line([0, 0, 0], [0, 0, 100], "ThreePath")
    three = [await line([x, y, 0], [2 * x + 3, y, 100], f"Three{i}") for i, (x, y) in
             enumerate(((5, 5), (-5, 5), (-5, -5)))]
    made = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=path, guide_names=three, name="Three3")
    assert abs(made["volume"] - 15000) < 5 and made["follows"] == "3_guides", made
    base = {"profile_name": profile, "path_name": path}
    await refuse("Several guides need", "part_sweep", guide_names=three[:2], guide_mode="orientation", **base)
    await refuse("has to start on the profile", "part_sweep", guide_names=[three[0], away], **base)

    # --- multi-edge tangent path: line 60 mm, then a quarter arc of radius 40 ---
    async def bend_path(radius_offset, y, name):
        made = await call("create_sketch", doc_name=doc, name=name, plane="XZ")
        r = 40 + radius_offset
        await call("sketch_add_line", doc_name=doc, sketch_name=made["name"], x1=-radius_offset, y1=0,
                   x2=-radius_offset, y2=60)
        await call("sketch_add_arc", doc_name=doc, sketch_name=made["name"], cx=40, cy=60, radius=r,
                   start_angle=math.pi / 2, end_angle=math.pi)
        edges = (await mcp.read("list_subelements", doc_name=doc, obj_name=made["name"], kind="edge"))["items"]
        wire = (await call("part_wire", doc_name=doc, obj_name=made["name"], name=name + "Wire",
                           edges=[item["selection"] for item in edges]))["name"]
        if y:
            await call("move_object", doc_name=doc, obj_name=wire, dy=y)
        return wire

    length = 60 + 20 * math.pi
    spine = await bend_path(0, 0, "Spine")
    for mode, guide in (("boundary", await bend_path(5, 0, "Outer2")), ("orientation", await bend_path(8, 0, "Outer3"))):
        profile = await square(0, "Arc" + mode)
        made = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=spine, guide_names=[guide],
                          guide_mode=mode, name="Arc" + mode + "Sweep")
        assert made["num_solids"] == 1 and abs(made["volume"] - 100 * length) < 40, (length, made)
        assert made["guide_check_mm"] < 0.05, made
    profile = await square(0, "ArcTwo")
    rails = [await bend_path(5, 5, "OuterP"), await bend_path(5, -5, "OuterM")]
    made = await call("part_sweep", doc_name=doc, profile_name=profile, path_name=spine, guide_names=rails, name="ArcMulti")
    assert made["num_solids"] == 1 and abs(made["volume"] - 100 * length) < 40 and made["guide_check_mm"] < 0.05, made

    # --- loft with guides (curve network) ---
    async def circle(z, radius, name):
        return (await spline([[radius * math.cos(math.tau * i / 16), radius * math.sin(math.tau * i / 16), z]
                              for i in range(16)], closed=True, name=name))["name"]

    async def meridian(angle, profile, name):
        return (await spline([[r * math.cos(angle), r * math.sin(angle), z] for r, z in profile], name=name))["name"]

    async def loft(sections, guides, **options):
        return await call("part_loft", doc_name=doc, section_names=sections, guide_names=guides, **options)

    bulge = [(10, 200), (13.5, 210), (15, 220), (13.5, 230), (10, 240)]
    rings = [await circle(200, 10, "Low"), await circle(240, 10, "High")]
    guides = [await meridian(math.tau * i / 4, bulge, f"Meridian{i}") for i in range(4)]
    barrel = await loft(rings, guides, name="Barrel")
    assert barrel["num_solids"] == 1 and barrel["curve_check_mm"] < 0.05, barrel
    assert math.pi * 100 * 40 * 1.4 < barrel["volume"] < math.pi * 225 * 40, barrel
    skin = await loft(rings, guides[:1], solid=False, name="OneGuide")
    assert skin["num_solids"] == 0 and skin["curve_check_mm"] < 0.05, skin

    # open sections and guides, inner guide included: a network over a saddle
    def saddle(x, y):
        return 300 + 8 * math.sin(x / 40 * math.pi) * math.cos(y / 40 * math.pi)

    rows = [(await spline([[x, y, saddle(x, y)] for x in range(0, 41, 5)], name=f"Row{y}"))["name"] for y in (0, 20, 40)]
    columns = [(await spline([[x, y, saddle(x, y)] for y in range(0, 41, 5)], name=f"Column{x}"))["name"]
               for x in (0, 15, 40)]
    net = await loft(rows, columns, solid=False, name="Net")
    assert net["curve_check_mm"] < 0.05 and net["num_faces"] == 1 and 1600 < net["area"] < 2000, net
    checked = await mcp.read("part_validate", doc_name=doc, obj_name=net["name"])
    assert checked["quality"]["valid"], checked

    low, high = await circle(400, 10, "Low2"), await circle(440, 10, "High2")
    straight = [(10, 400), (10, 440)]
    one = await meridian(0, straight, "Straight")
    shortened = await meridian(math.pi / 2, [(10, 400), (13, 420)], "Halfway")
    miss = await meridian(math.pi, [(12, 400), (12, 440)], "Missing")
    for text, options in (("does not cross section", {"section_names": [low, high], "guide_names": [miss]}),
                          ("does not cross section", {"section_names": [low, high], "guide_names": [one, shortened]}),
                          ("leave ruled and closed", {"section_names": [low, high], "guide_names": [one], "ruled": True}),
                          ("all different", {"section_names": [low, high], "guide_names": [low]}),
                          ("needs closed sections", {"section_names": rows, "guide_names": columns})):
        await refuse(text, "part_loft", **options)
    long = await meridian(0, [(10, 390), (10, 440)], "TooLong")
    await refuse("would be ignored", "part_loft", section_names=[low, high], guide_names=[long])
    await refuse("has a corner", "part_loft", section_names=[await square(0, "Cornered"), high], guide_names=[one])

    # many sections stay within the transport timeout
    many = [await circle(500 + 10 * i, 10, f"Many{i}") for i in range(12)]
    rails = [await meridian(math.tau * i / 8, [(10, 500), (10, 555), (10, 610)], f"ManyRail{i}") for i in range(8)]
    tube = await loft(many, rails, name="Tube")
    assert abs(tube["volume"] - math.pi * 100 * 110) < 100 and tube["curve_check_mm"] < 0.05, tube

    # --- filling guides can be checked again later ---
    state = await mcp.read("part_validate", doc_name=doc, obj_name=domed["name"])
    assert state["guide_check_mm"] < 0.05 and "guides_not_followed" not in state["diagnostics"], state
    await call("move_object", doc_name=doc, obj_name=ridge, dz=30)
    await call("recompute_document", doc_name=doc)
    state = await mcp.read("part_validate", doc_name=doc, obj_name=domed["name"])
    assert state["guide_check_mm"] > 1 and "guides_not_followed" in state["diagnostics"], state  # native recompute
    await call("move_object", doc_name=doc, obj_name=ridge, dx=100)
    await call("recompute_document", doc_name=doc)
    state = await mcp.read("part_validate", doc_name=doc, obj_name=domed["name"])
    assert "guides_not_followed" in state["diagnostics"], state
    lint = await mcp.read("lint_document", doc_name=doc, object_names=[domed["name"]])
    assert [item["code"] for item in lint["findings"]] == ["guide_not_followed"] and not lint["clean"], lint
    return doc


async def run(base):
    (base / "home").mkdir()
    os.environ["FREECAD_USER_HOME"] = str(base / "home")     # an installed addon would shadow the one under test
    gui = ops.Gui("freeform", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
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
    with tempfile.TemporaryDirectory(prefix="freecad-freeform-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
