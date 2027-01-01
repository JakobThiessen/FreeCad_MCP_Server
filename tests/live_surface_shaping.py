"""Gate for shaping surfaces: trim (connected shell, projection, two surfaces), tangent filling and blend.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_surface_shaping.py [--port 9947]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
Expected values are analytic (planes, cylinders, spheres, surfaces of revolution of the blend's Bezier profile).
"""
import asyncio
import json
import math
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9947


def close(value, expected, tolerance=1e-3):
    return abs(value - expected) < tolerance


def bezier_revolution(poles, steps=2000):
    """Area of the surface made by turning the Bezier curve with these (radius, height) poles around the axis."""
    degree = len(poles) - 1

    def at(t):
        return [sum(math.comb(degree, i) * t ** i * (1 - t) ** (degree - i) * pole[axis] for i, pole in enumerate(poles))
                for axis in (0, 1)]

    points = [at(index / steps) for index in range(steps + 1)]
    return sum(math.pi * (a[0] + b[0]) * math.dist(a, b) for a, b in zip(points, points[1:]))


def boss_profile(hole, boss, height, order):
    """The blend profile from the rim of a hole in a plane (radius hole) to a coaxial cylinder of radius boss above it."""
    span = math.hypot(hole - boss, height)
    if order == 1:
        return [(hole, 0), (hole - span / 3, 0), (boss, height - span / 3), (boss, height)]
    step = span / 5
    return [(hole, 0), (hole - step, 0), (hole - 2 * step, 0),
            (boss, height - 2 * step), (boss, height - step), (boss, height)]


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Shaping"))["name"]

    async def refused(tool, text="", **arguments):
        error = await mcp.failure(tool, doc_name=doc, **arguments)
        assert text in error["message"], (tool, text, error)

    async def surface(**arguments):
        return await call("part_surface", doc_name=doc, **arguments)

    async def regenerate(name, **changes):
        arguments = {"changes": changes} if changes else {}
        return await call("part_regenerate", doc_name=doc, obj_name=name, **arguments)

    async def plate(name, x0, y0, x1, y1, z=0):
        grid = [[[x0, y0, z], [x0, y1, z]], [[x1, y0, z], [x1, y1, z]]]
        return (await surface(kind="points", points=grid, name=name))["name"]

    async def wall(name, x, y0, y1, z0, z1):
        grid = [[[x, y0, z0], [x, y1, z0]], [[x, y0, z1], [x, y1, z1]]]
        return (await surface(kind="points", points=grid, name=name))["name"]

    async def circle(name, x, y, z, radius):
        sketch = (await call("create_sketch", doc_name=doc, name=name, plane="XY", offset=z))["name"]
        await call("sketch_add_circle", doc_name=doc, sketch_name=sketch, cx=x, cy=y, radius=radius)
        return sketch

    async def cylinder(name, radius, height, x=0, y=0, z=0):
        return (await call("part_cylinder", doc_name=doc, name=name, radius=radius, height=height, x=x, y=y, z=z))["name"]

    async def items(name, kind, **filters):
        arguments = {"filters": filters} if filters else {}
        data = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind=kind, **arguments)
        return data["items"] if "items" in data else data["candidates"]

    async def circle_edge(name, radius, z):
        found = [item["selection"]["subelement"] for item in await items(name, "edge")
                 if close(item["length"], 2 * math.pi * radius) and close(item["position"][2], z)]
        assert len(found) == 1, (name, radius, z, found)
        return found[0]

    async def lateral(name):
        return max(await items(name, "face", geometry_type="cylinder"),
                   key=lambda item: item["area"])["selection"]["subelement"]

    async def flat_face(name, z):
        found = [item["selection"]["subelement"] for item in await items(name, "face", geometry_type="plane")
                 if close(item["position"][2], z)]
        assert len(found) == 1, (name, z, found)
        return found[0]

    async def valid(name):
        report = await mcp.read("part_validate", doc_name=doc, obj_name=name)
        assert report["quality"]["valid"], (name, report)
        return report

    # -- trim: the whole connected part of a shell stays ----------------------------------------------------------
    floor = await plate("Floor", 0, 0, 10, 10)
    side = await wall("Side", 0, 0, 10, 0, 10)
    corner = (await call("part_sew", doc_name=doc, face_names=[floor, side], name="Corner"))["name"]
    knife = await wall("Knife", 4, -20, 20, -20, 20)
    made = await surface(kind="trim", sources=[{"obj_name": corner}, {"obj_name": knife}], keep=[0, 5, 5])
    assert close(made["area"], 140, 1e-6) and made["faces"] == 2, made     # floor up to x=4 and the whole wall
    await valid(made["name"])
    other = await regenerate(made["name"], keep=[9, 5, 0])
    assert other["name"] == made["name"] and close(other["area"], 60, 1e-6), other
    await refused("part_surface", "does not divide", kind="trim", keep=[1, 1, 0],
                  sources=[{"obj_name": corner}, {"obj_name": await wall("Missed", 50, -20, 20, -20, 20)}])

    # a closed cylinder wall: the kept half crosses the seam at +X
    drum = await cylinder("Drum", 10, 20, x=100)
    skin = (await surface(kind="untrim", sources=[{"obj_name": drum, "faces": [await lateral(drum)]}]))["name"]
    cut = await wall("DrumKnife", 103, -30, 30, -10, 30)
    made = await surface(kind="trim", sources=[{"obj_name": skin}, {"obj_name": cut}], keep=[110, 0, 10])
    assert close(made["area"], 2 * math.acos(0.3) * 200), made
    rest = await regenerate(made["name"], keep=[90, 0, 10])
    assert close(rest["area"], (2 * math.pi - 2 * math.acos(0.3)) * 200), rest

    # -- trim with direction: a sketch is projected onto the surface ----------------------------------------------
    sheet = await plate("Sheet", 200, 0, 240, 20)
    round_cut = await circle("RoundCut", 210, 10, 30, 3)
    disc = await surface(kind="trim", sources=[{"obj_name": sheet}, {"obj_name": round_cut}], keep=[210, 10, 0],
                         direction=[0, 0, 1])
    assert close(disc["area"], 9 * math.pi), disc
    holed = await regenerate(disc["name"], keep=[230, 10, 0])
    assert holed["name"] == disc["name"] and close(holed["area"], 800 - 9 * math.pi), holed
    await call("set_placement", doc_name=doc, obj_name=round_cut, x=-10, y=0, z=30)     # now half beside the plate
    half = await regenerate(disc["name"])
    assert close(half["area"], 800 - 4.5 * math.pi), half

    ball = (await call("part_sphere", doc_name=doc, name="Ball", radius=10, x=300))["name"]
    ball_skin = (await surface(kind="untrim", sources=[{"obj_name": ball, "faces": ["Face1"]}]))["name"]
    lens = await circle("Lens", 300, 0, 0, 5)
    cap = await surface(kind="trim", sources=[{"obj_name": ball_skin}, {"obj_name": lens}], keep=[300, 0, 10],
                        direction=[0, 0, 1])
    assert close(cap["area"], 2 * math.pi * 10 * (10 - math.sqrt(75))), cap

    # -- trim two surfaces against each other and sew them --------------------------------------------------------
    ground = await plate("Ground", 380, -20, 420, 20)
    post = await cylinder("Post", 5, 20, x=400, z=-10)
    tube = (await surface(kind="untrim", sources=[{"obj_name": post, "faces": [await lateral(post)]}]))["name"]
    boss = await surface(kind="trim", sources=[{"obj_name": ground}, {"obj_name": tube}], keep=[385, 0, 0],
                         keep_tool=[405, 0, 8])
    assert close(boss["area"], 1600 - 25 * math.pi + 100 * math.pi) and boss["faces"] == 2, boss
    report = await valid(boss["name"])
    assert report["quality"]["num_faces"] == 2, report
    lid = await regenerate(boss["name"], keep=[400, 0, 0])
    assert close(lid["area"], 25 * math.pi + 100 * math.pi), lid
    for wrong, text in ((dict(keep_tool=[405, 0, 8], direction=[0, 0, 1]), "cannot be combined"),
                        (dict(direction=[0, 0, 0]), "must not be zero"),
                        (dict(direction=[0, 0, 1]), "curves to project")):
        await refused("part_surface", text, kind="trim", keep=[385, 0, 0],
                      sources=[{"obj_name": ground}, {"obj_name": tube}], **wrong)
    await refused("part_surface", "only used with kind 'trim'", kind="untrim", keep_tool=[0, 0, 0],
                  sources=[{"obj_name": post, "faces": ["Face1"]}])

    # -- tangent filling and part_regenerate after a size change --------------------------------------------------
    block = (await call("part_box", doc_name=doc, name="Block", length=40, width=40, height=5, x=500))["name"]
    drill = await cylinder("Drill", 5, 15, x=520, y=20, z=-5)
    drilled = (await call("boolean_cut", doc_name=doc, base_name=block, tool_name=drill, name="Drilled"))["name"]
    source = {"obj_name": drilled, "edges": [await circle_edge(drilled, 5, 5)], "faces": [await flat_face(drilled, 5)]}
    patch = await surface(kind="filling", tangent=True, sources=[source], name="Patch")
    assert close(patch["area"], 25 * math.pi) and patch["tangent_error_rad"] < 1e-3, patch
    await call("set_properties", doc_name=doc, obj_name=drill, values={"Radius": {"value": 8, "unit": "mm"}})
    again = await regenerate(patch["name"])
    assert again["name"] == patch["name"] and close(again["area"], 64 * math.pi), again
    again = await regenerate(patch["name"], continuity="G2")
    assert again["continuity"] == "G2" and close(again["area"], 64 * math.pi), again

    # -- blend: open edges, closed edges --------------------------------------------------------------------------
    left = await plate("BlendLeft", 600, 0, 610, 10)
    right = await plate("BlendRight", 620, 0, 630, 10)

    async def edge_at(name, x):
        return next(item["selection"]["subelement"] for item in await items(name, "edge") if close(item["position"][0], x))

    sources = [{"obj_name": left, "edges": [await edge_at(left, 610)]},
               {"obj_name": right, "edges": [await edge_at(right, 620)]}]
    for continuity in ("G1", "G2"):
        strip = await surface(kind="blend", sources=sources, continuity=continuity)
        assert close(strip["area"], 100, 1e-6) and strip["tangent_error_rad"] < 1e-6, strip

    lower = await cylinder("Lower", 5, 10, x=700)
    upper = await cylinder("Upper", 5, 10, x=700, z=20)
    sources = [{"obj_name": lower, "edges": [await circle_edge(lower, 5, 10)], "faces": [await lateral(lower)]},
               {"obj_name": upper, "edges": [await circle_edge(upper, 5, 20)], "faces": [await lateral(upper)]}]
    for continuity in ("G1", "G2"):
        sleeve = await surface(kind="blend", sources=sources, continuity=continuity)
        assert close(sleeve["area"], 100 * math.pi, 0.01), sleeve
        await valid(sleeve["name"])

    base = (await call("part_box", doc_name=doc, name="Base", length=40, width=40, height=1, x=780, y=-20))["name"]
    bore = await cylinder("Bore", 10, 5, x=800, z=-2)
    ring = (await call("boolean_cut", doc_name=doc, base_name=base, tool_name=bore, name="Ring"))["name"]
    stud = await cylinder("Stud", 5, 10, x=800, z=11)
    sources = [{"obj_name": ring, "edges": [await circle_edge(ring, 10, 1)], "faces": [await flat_face(ring, 1)]},
               {"obj_name": stud, "edges": [await circle_edge(stud, 5, 11)], "faces": [await lateral(stud)]}]
    for order, continuity in ((1, "G1"), (2, "G2")):
        flare = await surface(kind="blend", sources=sources, continuity=continuity, name=f"Flare{continuity}")
        expected = bezier_revolution(boss_profile(10, 5, 10, order))
        assert close(flare["area"], expected, 0.02), (flare["area"], expected)
        assert flare["gap_mm"] < 1e-3 and flare["tangent_error_rad"] < 1e-3, flare
        await valid(flare["name"])
    await call("set_properties", doc_name=doc, obj_name=stud, values={"Radius": {"value": 7, "unit": "mm"}})
    again = await regenerate(flare["name"])
    expected = bezier_revolution(boss_profile(10, 7, 10, 2))
    assert again["name"] == flare["name"] and close(again["area"], expected, 0.02), (again, expected)
    again = await regenerate(flare["name"], continuity="G1")
    assert close(again["area"], bezier_revolution(boss_profile(10, 7, 10, 1)), 0.02), again

    # a closed transition meets its edges closely enough to be sewn to the parts
    assert flare["gap_mm"] < 5e-6, flare

    # edges that point away from each other would fold the transition onto itself
    await refused("part_surface", "fold", kind="blend",
                  sources=[{"obj_name": left, "edges": [await edge_at(left, 600)]},
                           {"obj_name": right, "edges": [await edge_at(right, 630)]}])

    # concentric circles in one plane: the flat ring between them
    core = await cylinder("Core", 5, 1, x=800)
    sources = [{"obj_name": ring, "edges": [await circle_edge(ring, 10, 1)], "faces": [await flat_face(ring, 1)]},
               {"obj_name": core, "edges": [await circle_edge(core, 5, 1)], "faces": [await flat_face(core, 1)]}]
    washer = await surface(kind="blend", sources=sources)
    assert close(washer["area"], 75 * math.pi, 0.01), washer

    # elliptic closed edges: two equal elliptic tubes give the tube between them
    async def ellipse_tube(name, z):
        sketch = (await call("create_sketch", doc_name=doc, name=f"{name}Sketch", plane="XY", offset=z))["name"]
        await call("sketch_add_ellipse", doc_name=doc, sketch_name=sketch, cx=900, cy=0, major_radius=10, minor_radius=6)
        return (await call("part_extrude", doc_name=doc, obj_name=sketch, vector_x=0, vector_y=0, vector_z=10,
                           solid=False, name=name))["name"]

    first, second = await ellipse_tube("EllipseLow", 0), await ellipse_tube("EllipseHigh", 20)

    async def rim(name, z):
        return next(item["selection"]["subelement"] for item in await items(name, "edge", geometry_type="ellipse")
                    if close(item["position"][2], z))

    sources = [{"obj_name": first, "edges": [await rim(first, 10)]}, {"obj_name": second, "edges": [await rim(second, 20)]}]
    h = ((10 - 6) / (10 + 6)) ** 2
    around = math.pi * 16 * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))
    for continuity in ("G1", "G2"):
        tube = await surface(kind="blend", sources=sources, continuity=continuity)
        assert close(tube["area"], around * 10, 0.05), (tube["area"], around * 10)

    await refused("part_surface", "another closed edge", kind="blend",
                  sources=[{"obj_name": lower, "edges": [await circle_edge(lower, 5, 10)], "faces": [await lateral(lower)]},
                           {"obj_name": left, "edges": [await edge_at(left, 610)]}])


async def run(base):
    gui = ops.Gui("shaping", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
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
    with tempfile.TemporaryDirectory(prefix="freecad-shaping-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
