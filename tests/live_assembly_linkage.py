"""Gate for linkage motion with the Assembly solver: crank-slider and four-bar against analytic kinematics.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_assembly_linkage.py [--port 9963]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9963


class Linkage:
    def __init__(self, mcp):
        self.mcp = mcp

    async def call(self, tool, **arguments):
        return (await self.mcp.data(tool, **arguments))[0]

    async def start(self, name):
        self.doc = (await self.mcp.read("create_document", name=name))["name"]
        self.assembly = (await self.call("assembly_create", doc_name=self.doc))["name"]
        self.base = await self.part("Base", 1, [0, 0, -10], 0)
        await self.call("assembly_set_grounded", doc_name=self.doc, assembly_name=self.assembly, component_name=self.base)

    async def part(self, name, length, position, angle):
        """A bar from the origin along X; its pins are at x=0 and x=length."""
        source = (await self.call("part_box", doc_name=self.doc, name=name + "Bar", length=length, width=2, height=2))["name"]
        await self.call("set_placement", doc_name=self.doc, obj_name=source, x=0, y=-1, z=0)
        return (await self.call("assembly_add_component", doc_name=self.doc, assembly_name=self.assembly,
                                source_document=self.doc, source_object=source, name=name, position=position,
                                rotation=[0, 0, angle]))["name"]

    async def joint(self, kind, first, second, a, b, **options):
        await self.call("assembly_create_joint", doc_name=self.doc, assembly_name=self.assembly, joint_type=kind,
                        component1=first, component2=second, offset1_position=a, offset2_position=b, **options)

    async def pose(self, name, position, angle):
        await self.call("assembly_set_component_pose", doc_name=self.doc, assembly_name=self.assembly, component_name=name,
                        position=position, rotation=[0, 0, angle], solve=False)

    async def inspect(self):
        data = await self.mcp.read("assembly_inspect", doc_name=self.doc, assembly_name=self.assembly)
        return ([round(value, 6) for item in data["components"] for part in ("position", "quaternion")
                 for value in item["placement"][part]], [joint["name"] for joint in data["joints"]],
                [joint["suppressed"] for joint in data["joints"]])

    async def motion(self, **motion):
        return (await self.mcp.read("assembly_check_collisions", doc_name=self.doc, assembly_name=self.assembly,
                                    motion=motion))["motion"]


def turn(angle, center=(0, 0, 0)):
    return {"axis": [0, 0, 1], "center": list(center), "angle": angle}


def slider_x(r, l, degrees):
    t = math.radians(degrees)
    return r * math.cos(t) + math.sqrt(l * l - (r * math.sin(t)) ** 2)


def circles(a, r0, b, r1):
    """Left-hand intersection of two circles seen from a towards b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    along = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    h = math.sqrt(r0 * r0 - along * along)
    return (a[0] + (along * dx - h * dy) / d, a[1] + (along * dy + h * dx) / d)


def heading(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


async def crank_slider(mcp, directory):
    r, l, start = 20.0, 50.0, 30.0
    rig = Linkage(mcp)
    await rig.start("CrankSlider")
    pin = (r * math.cos(math.radians(start)), r * math.sin(math.radians(start)))
    x = slider_x(r, l, start)
    crank = await rig.part("Crank", r, [0, 0, 0], start)
    rod = await rig.part("Rod", l, [pin[0], pin[1], 3], heading(pin, (x, 0)))
    slide = await rig.part("Slide", 5, [x, 0, 6], 0)
    await rig.joint("revolute", rig.base, crank, [0, 0, 10], [0, 0, 0])
    await rig.joint("revolute", crank, rod, [r, 0, 3], [0, 0, 0])
    await rig.joint("revolute", rod, slide, [l, 0, 3], [0, 0, 0])
    await rig.joint("slider", rig.base, slide, [x, 0, 16], [0, 0, 0], offset1_rotation=[0, 90, 0], offset2_rotation=[0, 90, 0])
    await rig.pose(crank, [0, 0, 0], start)
    await rig.pose(rod, [pin[0], pin[1], 3], heading(pin, (x, 0)))
    await rig.pose(slide, [x, 0, 6], 0)
    # an obstacle beside the stroke, and one without a joint that the clearance must see
    wall = await rig.part("Wall", 10, [35, 12, 6], 0)
    before = await rig.inspect()

    plain = await rig.motion(drives=[{"component": crank, "rotate": turn(360)}], steps=12,
                             trace=[{"component": slide, "point": [0, 0, 0]}])
    assert plain["coupled"] == [] and "solver" not in plain, plain
    # without the solver the crank is not held: the solve drags it along, so the positions are not those of the drive
    print("without solver, largest slider error:", max(abs(point[0] - slider_x(r, l, start + 30 * step))
                                                       for step, point in enumerate(plain["traces"][0]["path"])), file=sys.stderr)

    gif = directory / "linkage.gif"
    swept = await rig.motion(drives=[{"component": crank, "rotate": turn(360)}], steps=36, solver=True, clearance=True,
                             gif_path=str(gif), trace=[{"component": slide, "point": [0, 0, 0]},
                                                       {"component": rod, "point": [l / 2, 0, 0]}])
    assert swept["complete"] and swept["steps_checked"] == 37 and not swept["unsolved_steps"], swept
    assert swept["animation"]["frames"] == 37 and gif.read_bytes()[:6] == b"GIF89a", swept["animation"]
    errors = []
    for step, (point, middle) in enumerate(zip(swept["traces"][0]["path"], swept["traces"][1]["path"])):
        angle = start + 10 * step
        want = slider_x(r, l, angle)
        p = (r * math.cos(math.radians(angle)), r * math.sin(math.radians(angle)))
        errors += [abs(point[0] - want), abs(point[1]), abs(middle[0] - (p[0] + want) / 2), abs(middle[1] - p[1] / 2)]
    assert max(errors) < 2e-4, max(errors)
    # the wall (y 11..13, z 6..8) and the crank (z 0..2, reaching y=20) are 4 mm apart in z
    assert swept["smallest_clearance"] and swept["smallest_clearance"]["distance_mm"] <= 4.0, swept["smallest_clearance"]
    assert await rig.inspect() == before, "placements and joints are restored"

    # the slider as input, away from the dead centres
    piston = await rig.motion(drives=[{"component": slide, "translate": [-12, 0, 0]}], steps=6, solver=True,
                              trace=[{"component": crank, "point": [r, 0, 0]}])
    assert piston["complete"], piston
    for step, point in enumerate(piston["traces"][0]["path"]):
        assert abs(slider_x(r, l, math.degrees(math.atan2(point[1], point[0]))) - (x - 2 * step)) < 2e-4, (step, point)
    # out of reach: 30 mm beyond the outer dead centre
    reach = await rig.motion(drives=[{"component": slide, "translate": [40, 0, 0]}], steps=8, solver=True,
                             trace=[{"component": slide, "point": [0, 0, 0]}])
    failure = reach["solver_failure"]
    assert not reach["complete"] and not reach["collision_free"] and reach["unsolved_steps"] == [failure["step"]], reach
    limit = (r + l - x) / 40    # fraction of the motion at full extension
    assert limit - 0.05 < failure["fraction"] <= limit + 0.15, (failure, limit)
    assert len(reach["traces"][0]["path"]) == reach["steps_checked"] == failure["step"], reach
    assert await rig.inspect() == before, "restored after a failure"
    # wrong centre of rotation
    wrong = await rig.motion(drives=[{"component": crank, "rotate": turn(90, (5, 5, 0))}], steps=3, solver=True)
    assert wrong["solver_failure"] and wrong["unsolved_steps"], wrong
    assert await rig.inspect() == before
    assert wall
    # a gear drives the crank: the coupling is carried from the drive, the solver moves the rest
    gear = await rig.part("Gear", 5, [-40, 0, 0], 0)
    await rig.joint("revolute", rig.base, gear, [-40, 0, 10], [0, 0, 0])
    await rig.joint("gears", gear, crank, [0, 0, 0], [0, 0, 0], distance=10, distance2=20)
    await rig.pose(gear, [-40, 0, 0], 0)    # creating the coupling moved it
    await rig.pose(crank, [0, 0, 0], start)
    await rig.pose(rod, [pin[0], pin[1], 3], heading(pin, (x, 0)))
    await rig.pose(slide, [x, 0, 6], 0)
    before = await rig.inspect()
    geared = await rig.motion(drives=[{"component": gear, "rotate": turn(180, (-40, 0, 0))}], steps=6, solver=True,
                              trace=[{"component": slide, "point": [0, 0, 0]}])
    assert geared["complete"] and geared["coupled"][0]["rotate_deg"] == -90.0, geared
    for step, point in enumerate(geared["traces"][0]["path"]):
        assert abs(point[0] - slider_x(r, l, start - 15 * step)) < 2e-4, (step, point)
    after = await rig.inspect()
    assert after == before, ("couplings are active again", before, after)


async def four_bar(mcp):
    a, b, c, g, start = 20.0, 50.0, 40.0, 60.0, 60.0
    rig = Linkage(mcp)
    await rig.start("FourBar")

    def solved(angle):
        p = (a * math.cos(math.radians(angle)), a * math.sin(math.radians(angle)))
        return p, circles(p, b, (g, 0), c)

    p, q = solved(start)
    crank = await rig.part("Crank", a, [0, 0, 0], start)
    coupler = await rig.part("Coupler", b, [p[0], p[1], 3], heading(p, q))
    rocker = await rig.part("Rocker", c, [g, 0, 6], heading((g, 0), q))
    await rig.joint("revolute", rig.base, crank, [0, 0, 10], [0, 0, 0])
    await rig.joint("revolute", rig.base, rocker, [g, 0, 16], [0, 0, 0])
    await rig.joint("revolute", crank, coupler, [a, 0, 3], [0, 0, 0])
    await rig.joint("revolute", coupler, rocker, [b, 0, 3], [c, 0, 0])
    await rig.pose(crank, [0, 0, 0], start)
    await rig.pose(coupler, [p[0], p[1], 3], heading(p, q))
    await rig.pose(rocker, [g, 0, 6], heading((g, 0), q))
    before = await rig.inspect()
    swept = await rig.motion(drives=[{"component": crank, "rotate": turn(360)}], steps=24, solver=True,
                             trace=[{"component": coupler, "point": [25, 10, 0]}, {"component": rocker, "point": [c, 0, 0]}])
    assert swept["complete"] and not swept["unsolved_steps"], swept
    worst = 0.0
    for step, (traced, end) in enumerate(zip(swept["traces"][0]["path"], swept["traces"][1]["path"])):
        p, q = solved(start + 15 * step)
        t = math.radians(heading(p, q))
        want = (p[0] + 25 * math.cos(t) - 10 * math.sin(t), p[1] + 25 * math.sin(t) + 10 * math.cos(t))
        worst = max(worst, math.dist(end[:2], q), math.dist(traced[:2], want))
    assert worst < 2e-4, worst
    assert await rig.inspect() == before


async def run(base):
    gui = ops.Gui("linkage", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await crank_slider(mcp, base)
            await four_bar(mcp)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-linkage-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
