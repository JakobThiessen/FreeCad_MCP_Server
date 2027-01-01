"""Gate for surfaces in production: editing splines and point surfaces, fitting scans, curvature and continuity.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_surface_tools.py [--port 9957]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off. FREECAD_SURFACES_PICTURES saves the images.
"""
import asyncio
import base64
import json
import math
import os
import random
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9957


async def checks(mcp, directory):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Surfaces"))["name"]

    async def refused(tool, text="", **arguments):
        error = await mcp.failure(tool, doc_name=doc, **arguments)
        assert text in error["message"], (tool, text, error)

    async def volume(name):
        return (await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name]))["objects"][0]["volume_mm3"]

    async def control(name):
        return (await mcp.read("part_validate", doc_name=doc, obj_name=name, control_points=True))["control"]

    async def change(name, **changes):
        return await call("part_regenerate", doc_name=doc, obj_name=name, changes=changes)

    await editing(call, doc, refused, volume, control, change)
    await fitting(call, doc, refused, control, change, directory)
    await analysis(mcp, call, doc, refused)


def near(first, second, tolerance=1e-6):
    return math.dist(first, second) < tolerance


async def editing(call, doc, refused, volume, control, change):
    points = [[0, 0, 0], [20, 10, 0], [40, 0, 0], [60, 10, 0]]
    spline = (await call("part_spline", doc_name=doc, points=points, name="Path"))["name"]
    wall = (await call("part_extrude", doc_name=doc, obj_name=spline, vector_x=0, vector_y=0, vector_z=10, solid=False,
                       name="Wall"))["name"]
    other = (await call("part_spline", doc_name=doc, points=[[x, y, z + 20] for x, y, z in points], name="Rail"))["name"]
    skin = (await call("part_surface", doc_name=doc, kind="sections", name="Skin",
                       sources=[{"obj_name": spline, "edges": ["Edge1"]}, {"obj_name": other, "edges": ["Edge1"]}]))["name"]
    before = await control(spline)
    assert before["editable"] and before["points"] == points and before["form"] == "curve" and before["degree"] == 3, before

    async def area_of(name):
        return (await call("part_validate", doc_name=doc, obj_name=name))["quality"]["area"]

    area, copied = await area_of(skin), await area_of(wall)

    made = await change(spline, set_points=[{"index": 1, "point": [20, 30, 0]}])
    assert made["name"] == spline and skin in made["dependents"] and made["max_point_distance_mm"] < 1e-5, made
    assert made["stale_copies"] == [wall] and any(wall in text for text in made["warnings"]), made
    assert (await control(spline))["points"][1] == [20, 30, 0]
    grown = await area_of(skin)
    assert grown > area + 100, ("the surface over the spline follows it", area, grown)
    assert await area_of(wall) == copied, "an extrusion is a fixed copy"

    poles = (await control(spline))["poles"]
    moved = [poles[2][0], poles[2][1] - 8, 0]
    made = await change(spline, set_poles=[{"index": 2, "point": moved}])
    after = await control(spline)
    assert after["poles_edited"] and near(after["poles"][2], moved) and near(after["poles"][0], poles[0]), after
    assert abs(await area_of(skin) - grown) > 1, made
    made = await change(spline, points=points + [[80, 0, 0]])
    assert any("set_poles" in text for text in made["warnings"]), made
    assert len((await control(spline))["points"]) == 5

    # a moved object keeps its move, and points are read and written in document coordinates
    await call("set_placement", doc_name=doc, obj_name=spline, x=0, y=0, z=100)
    assert near((await control(spline))["points"][0], [0, 0, 100])
    await change(spline, set_points=[{"index": 0, "point": [-5, 0, 100]}])
    after = await control(spline)
    assert near(after["points"][0], [-5, 0, 100]) and near(after["points"][4], [80, 0, 100]), after
    await change(spline, closed=True)
    assert (await call("part_validate", doc_name=doc, obj_name=spline))["quality"]["closed"]
    for changes, text in ((dict(set_points=[{"index": 9, "point": [0, 0, 0]}]), "out of range"),
                          (dict(set_points=[{"index": 0, "point": [0, 0]}]), "[x, y, z]"),
                          (dict(set_poles=[{"index": 0, "point": [0, 0, 0]}], points=points), "set_poles"),
                          (dict(thickness=2), "not thickness")):
        await refused("part_regenerate", text, obj_name=spline, changes=changes)
    assert near((await control(spline))["points"][0], [-5, 0, 100]), "a refused change leaves the spline"

    grid = [[[x * 10, y * 10 + 200, 4 * math.sin(x / 2) * math.cos(y / 2)] for y in range(5)] for x in range(6)]
    sheet = (await call("part_surface", doc_name=doc, kind="points", points=grid, thickness=2))["name"]
    start = await volume(sheet)
    found = await control(sheet)
    assert found["form"] == "surface" and found["editable"] and near(found["points"][2][3], grid[2][3]), found
    made = await change(sheet, set_points=[{"index": [2, 2], "point": [20, 220, 15]}])
    assert made["name"] == sheet and made["max_point_distance_mm"] < 1e-6 and abs(made["volume"] - start) > 20, made
    poles = (await control(sheet))["poles"]
    top = [poles[3][2][0], poles[3][2][1], poles[3][2][2] + 6]
    await change(sheet, set_poles=[{"index": [3, 2], "point": top}])
    edited = await volume(sheet)
    made = await change(sheet, thickness=3)
    assert abs(made["volume"] / edited - 1.5) < 0.1 and near((await control(sheet))["poles"][3][2], top), made
    await refused("part_regenerate", "[row, column]", obj_name=sheet, changes={"set_points": [{"index": 2, "point": [0, 0, 0]}]})

    box = (await call("part_box", doc_name=doc, length=5, width=5, height=5, name="NoSpline"))["name"]
    await refused("part_validate", "Control points", obj_name=box, control_points=True)
    await refused("part_regenerate", "can be regenerated", obj_name=box, changes={})


def wave(x, y):
    return 5 * math.sin(x / 18) * math.cos(y / 14) + 0.05 * x


async def fitting(call, doc, refused, control, change, directory):
    async def cloud(name, points):
        path = directory / f"{name}.xyz"
        path.write_text("".join(f"{x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in points), encoding="ascii")
        return (await call("exchange_import", doc_name=doc, path=str(path), format="xyz"))["references"][0]["object"]

    chance = random.Random(7)
    spots = [(chance.uniform(0, 80), chance.uniform(0, 50)) for _ in range(4000)]
    scan = await cloud("scan", [(x, y, wave(x, y)) for x, y in spots])
    made = await call("part_surface", doc_name=doc, kind="fit", sources=[{"obj_name": scan}], tolerance=0.05,
                      direction=[0, 0, 1], name="Fitted")
    assert made["points"] == 4000 and made["max_deviation_mm"] <= 0.05 and made["coverage"] > 0.99, made
    assert made["mean_deviation_mm"] <= made["rms_deviation_mm"] <= made["max_deviation_mm"] and not made.get("warnings"), made
    true_area = 0
    for i in range(80):
        for j in range(50):
            x, y = i + 0.5, j + 0.5
            dx, dy = (wave(x + 1e-4, y) - wave(x, y)) / 1e-4, (wave(x, y + 1e-4) - wave(x, y)) / 1e-4
            true_area += math.sqrt(1 + dx * dx + dy * dy)
    assert abs(made["area"] / true_area - 1) < 0.02, (made["area"], true_area)
    found = await control(made["name"])
    assert found["editable"] and found["kind"] == "fit" and found["pole_count"] == math.prod(made["control_points"]), found

    big = await cloud("big", [(x, y, wave(x, y)) for x, y in ((chance.uniform(0, 80), chance.uniform(0, 50))
                                                               for _ in range(150000))])
    began = time.monotonic()
    large = await call("part_surface", doc_name=doc, kind="fit", sources=[{"obj_name": big}], tolerance=0.01,
                       direction=[0, 0, 1], name="Large")
    print("fit of 150000 points:", round(time.monotonic() - began, 1), "s", large["control_points"], large["max_deviation_mm"])
    began = time.monotonic()
    found = (await call("part_validate", doc_name=doc, obj_name=large["name"], curvature=True))["curvature"]
    print("curvature of it:", round(time.monotonic() - began, 1), "s")
    assert 25 < found["min_radius_mm"] < 45, found

    # direction left to the best-fit plane, on a noisy tilted plane, thickened
    noisy = await cloud("tilted", [(x, y, 0.5 * x + 0.1 * y + 30 + chance.uniform(-0.02, 0.02)) for x, y in spots[:1500]])
    plane = await call("part_surface", doc_name=doc, kind="fit", sources=[{"obj_name": noisy}], tolerance=0.1, thickness=1)
    normal = [-0.5, -0.1, 1]
    assert plane["max_deviation_mm"] <= 0.1 and plane["volume"] > 3500, plane
    cosine = sum(a * b for a, b in zip(plane["direction"], normal)) / math.hypot(*normal)
    assert cosine > 0.9999, plane
    again = await change(plane["name"], tolerance=0.05)
    assert again["name"] == plane["name"] and again["max_deviation_mm"] <= 0.05, again
    await refused("part_regenerate", "No height field", obj_name=plane["name"], changes={"tolerance": 0.002})

    # a scan that covers only a disc: fitted, but the missing corners are reported
    disc = await cloud("disc", [(x, y, wave(x, y)) for x, y in spots if math.hypot(x - 40, y - 25) < 24])
    made = await call("part_surface", doc_name=doc, kind="fit", sources=[{"obj_name": disc}], tolerance=0.1,
                      direction=[0, 0, 1])
    assert made["coverage"] < 0.9 and any("extrapolated" in text for text in made["warnings"]), made

    both = await cloud("layers", [(x, y, wave(x, y) + 8 * (n % 2)) for n, (x, y) in enumerate(spots[:2000])])
    await refused("part_surface", "No height field", kind="fit", sources=[{"obj_name": both}], direction=[0, 0, 1])
    ball = (await call("part_sphere", doc_name=doc, radius=10, name="Ball"))["name"]
    mesh = await call("mesh_from_shape", doc_name=doc, obj_name=ball, name="BallMesh")
    mesh = mesh["references"][0]["object"] if "references" in mesh else mesh["name"]
    await refused("part_surface", "undercut", kind="fit", sources=[{"obj_name": mesh}], direction=[0, 0, 1])
    line = await cloud("line", [(i, 0, 0) for i in range(40)])
    await refused("part_surface", "along a line", kind="fit", sources=[{"obj_name": line}])
    await refused("part_surface", "neither", kind="fit", sources=[{"obj_name": ball}])
    await refused("part_surface", "only used with kind 'fit'", kind="points", points=[[[0, 0, 0], [0, 1, 0]],
                  [[1, 0, 0], [1, 1, 0]]], tolerance=1)


async def analysis(mcp, call, doc, refused):
    async def check(name, **options):
        return await mcp.read("part_validate", doc_name=doc, obj_name=name, **options)

    plate = (await call("part_box", doc_name=doc, length=40, width=40, height=10, x=300, name="Plate"))["name"]
    drill = (await call("part_cylinder", doc_name=doc, radius=6, height=10, x=320, y=20, name="Drill"))["name"]
    holed = (await call("boolean_cut", doc_name=doc, base_name=plate, tool_name=drill, name="Holed"))["name"]
    found = (await check(holed, curvature=True))["curvature"]
    assert abs(found["min_concave_radius_mm"] - 6) < 1e-6 and found["min_convex_radius_mm"] is None, found
    rod = (await call("part_cylinder", doc_name=doc, radius=8, height=10, x=360, name="Rod"))["name"]
    found = (await check(rod, curvature=True))["curvature"]
    assert abs(found["min_convex_radius_mm"] - 8) < 1e-6 and found["min_concave_radius_mm"] is None, found
    ball = (await call("part_sphere", doc_name=doc, radius=4, x=390, name="SmallBall"))["name"]
    found = (await check(ball, faces=["Face1"]))["curvature"]
    assert abs(found["min_radius_mm"] - 4) < 1e-6 and found["faces"][0]["extreme_gauss_curvature"] > 0, found

    async def continuity(name):
        total = (await check(name))["quality"]["num_edges"]
        return (await check(name, continuity_edges=[f"Edge{i}" for i in range(1, total + 1)]))["continuity"]

    sharp = await continuity(plate)
    assert all(item["continuity"] == "G0" and abs(item["max_normal_angle_deg"] - 90) < 1e-6 for item in sharp), sharp
    await call("part_box", doc_name=doc, length=20, width=20, height=20, x=420, name="Round")
    rounded = (await call("part_fillet", doc_name=doc, obj_name="Round", radius=4, name="Rounded",
                          edge_filter={"filters": {"position": [420, 0, 10]}, "expected_count": 1}))["name"]
    levels = [item["continuity"] for item in await continuity(rounded)]
    assert levels.count("G1") == 2 and "G2" not in levels, levels
    first = (await call("part_box", doc_name=doc, length=10, width=10, height=10, x=450, name="Left"))["name"]
    second = (await call("part_box", doc_name=doc, length=10, width=10, height=10, x=460, name="Right"))["name"]
    joined = (await call("boolean_fuse", doc_name=doc, obj_names=[first, second], name="Joined"))["name"]
    levels = await continuity(joined)
    flat = [item for item in levels if item["continuity"] == "G2"]
    assert all(item["max_normal_angle_deg"] < 1e-6 for item in flat), levels
    single = await call("part_surface", doc_name=doc, kind="points",
                        points=[[[x * 10, y * 10 - 100, (x - 2) ** 2] for y in range(4)] for x in range(5)])
    lonely = (await check(single["name"], continuity_edges=["Edge1"]))["continuity"][0]
    assert lonely["continuity"] is None and "two faces" in lonely["note"], lonely
    await refused("part_validate", "Edge1..Edge", obj_name=plate, continuity_edges=["Edge99"])

    async def picture(label, **options):
        response = await mcp.call("capture_view", doc_name=doc, width=800, height=600, **options)
        assert not response.is_error, response.content
        data = next(item.data for item in response.content if item.type == "image")
        folder = os.environ.get("FREECAD_SURFACES_PICTURES")
        if folder:
            Path(folder, f"{label}.png").write_bytes(base64.b64decode(data))
        text = next(item.text for item in response.content if item.type == "text")
        return data, json.loads(text)["data"]

    await call("recompute_document", doc_name=doc)
    plain = (await picture("plain", objects=["Fitted"]))[0]
    zebra, report = await picture("zebra", objects=["Fitted"], shading="zebra")
    assert zebra != plain and report["shading"]["shading"] == "zebra", report
    bent, report = await picture("curvature", objects=["Fitted"], shading="curvature")
    assert bent != zebra and report["shading"]["full_colour_radius_mm"] > 5, report
    report = (await picture("rounded", objects=[rounded], shading="zebra", direction=[-1, 0.7, -0.6]))[1]
    assert report["shading"]["shading"] == "zebra", report
    assert (await mcp.call("capture_view", doc_name=doc, shading="zebra", section={"axis": "x"})).is_error


async def run(base):
    gui = ops.Gui("surfaces", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp, base)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-surfaces-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
