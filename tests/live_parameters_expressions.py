"""Gate for PartDesign dimensions bound to variables at creation: {"expression": ...} instead of a number.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_parameters_expressions.py [--port 9988]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import math
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9988
pi = math.pi


def e(text):
    return {"expression": text}


class Part:
    """One document with the VarSet P and a Body; the helpers check volumes while the variables change."""

    def __init__(self, mcp, name):
        self.mcp, self.name = mcp, name

    async def start(self, **variables):
        self.doc = (await self.mcp.read("create_document", name=self.name))["name"]
        await self.call("create_varset", name="P", variables=[
            {"name": key, "type": kind, "value": value} for key, (kind, value) in variables.items()])
        self.body = (await self.call("partdesign_body", name="Body"))["name"]
        return self

    async def call(self, tool, /, **arguments):
        return (await self.mcp.data(tool, doc_name=self.doc, **arguments))[0]

    async def sketch(self, name, plane="XY", **profile):
        made = (await self.call("create_sketch", body_name=self.body, name=name, plane=plane))["name"]
        if profile:
            await self.call("sketch_add_profile", sketch_name=made, name="Outline", profile=profile)
        return made

    async def block(self, height=10):
        """80 x 60 block below the XY plane, so that pockets and holes of XY sketches go into it."""
        sketch = await self.sketch("Base", kind="rectangle", width=80, height=60)
        return (await self.call("partdesign_pad", sketch_name=sketch, length=height, reversed=True, name="Block"))["name"]

    async def volume(self):
        await self.call("recompute_document")
        data = await self.mcp.read("get_mass_properties", doc_name=self.doc, obj_names=[self.body])
        return data["objects"][0]["volume_mm3"]

    async def expect(self, volume, label):
        found = await self.volume()
        assert abs(found - volume) < 1e-2, (label, found, volume)

    async def set(self, **values):
        await self.call("edit_varset", varset_name="P", set_values=values)

    async def names(self):
        listed = await self.mcp.read("list_objects_page", doc_name=self.doc, offset=0, limit=100)
        return sorted(item["name"] for item in listed["objects"])

    async def faces(self, obj, normal):
        listed = await self.mcp.read("list_subelements", doc_name=self.doc, obj_name=obj, kind="face",
                                     filters={"geometry_type": "plane", "normal": normal})
        return listed["items"][0]["selection"]

    async def state(self):
        names = await self.names()
        response = await self.mcp.call("get_mass_properties", doc_name=self.doc, obj_names=[self.body])
        text = "".join(getattr(item, "text", "") for item in response.content)
        return names, re.sub(r"revision[^,]*", "", text)

    async def refused(self, code, tool, /, face=None, **arguments):
        """The call fails with the code and changes neither the objects nor the volume."""
        before = await self.state()
        if face:  # asked anew: a rolled back call makes older selections stale
            arguments["face_selection"] = await self.faces(face, [0, 0, 1])
        failure = await self.mcp.failure(tool, doc_name=self.doc, **arguments)
        assert failure["code"] == code, (tool, arguments, failure)
        assert await self.state() == before, (tool, arguments)


async def extrusions(mcp):
    part = await Part(mcp, "Extrude").start(Height=("length", 10), Depth=("length", 4), Extra=("length", 2))
    base = await part.sketch("Base", kind="rectangle", width=80, height=60)
    await part.refused("invalid_expression", "partdesign_pad", sketch_name=base, length=e("P.Nothing"))
    await part.refused("invalid_expression", "partdesign_pad", sketch_name=base, length=e("P.Height * 1 deg"))
    await part.refused("invalid_expression", "partdesign_pad", sketch_name=base, length=e("sin(1)"))
    await part.refused("invalid_arguments", "partdesign_pad", sketch_name=base, length=e("P.Height - 20 mm"))
    await part.refused("invalid_arguments", "partdesign_pad", sketch_name=base, length=e("P.Height"), end_condition="up_to_first")
    pad = (await part.call("partdesign_pad", sketch_name=base, length=e("P.Height"), reversed=True))["name"]
    await part.expect(4800 * 10, "pad")
    await part.set(Height=14)
    await part.expect(4800 * 14, "pad follows")

    cut = await part.sketch("Cut", kind="rectangle", width=20, height=20)
    await part.refused("invalid_arguments", "partdesign_pocket", sketch_name=cut, length=e("P.Depth"), through_all=True)
    await part.refused("invalid_arguments", "partdesign_pocket", sketch_name=cut, length=e("0 mm"))
    await part.call("partdesign_pocket", sketch_name=cut, length=e("P.Depth"))
    await part.expect(4800 * 14 - 400 * 4, "pocket")
    await part.set(Depth=7)
    await part.expect(4800 * 14 - 400 * 7, "pocket follows")

    other = await part.sketch("Two", kind="circle", diameter=10, position=[30, 0])
    await part.call("partdesign_pocket", sketch_name=other, length=e("P.Extra"), second_length=e("P.Extra * 2"),
                    end_condition="two_lengths")
    await part.expect(4800 * 14 - 400 * 7 - 25 * pi * 2, "two lengths (second side is outside the part)")
    await part.set(Extra=3)
    await part.expect(4800 * 14 - 400 * 7 - 25 * pi * 3, "two lengths follow")

    # a plain number stays unbound
    plain = await Part(mcp, "Plain").start(Height=("length", 10))
    block = await plain.block()
    assert (await mcp.read("get_expressions", doc_name=plain.doc, obj_name=block))["expressions"] == [], block
    assert pad


async def rotations(mcp):
    part = await Part(mcp, "Turn").start(Turn=("angle", 360), Notch=("float", 90))
    ring = await part.sketch("Ring", plane="XZ", kind="rectangle", width=10, height=5, position=[15, 2.5])
    await part.refused("invalid_arguments", "partdesign_revolution", sketch_name=ring, angle=e("P.Turn + 1 deg"))
    await part.refused("invalid_expression", "partdesign_revolution", sketch_name=ring, angle=e("P.Turn * 1 mm"))
    await part.call("partdesign_revolution", sketch_name=ring, angle=e("P.Turn"))
    full = pi * (400 - 100) * 5
    await part.expect(full, "revolution")
    await part.set(Turn=180)
    await part.expect(full / 2, "revolution follows")
    await part.set(Turn=360)
    groove = await part.sketch("Notch", plane="XZ", kind="rectangle", width=5, height=2, position=[17.5, 1])
    await part.call("partdesign_groove", sketch_name=groove, angle=e("P.Notch"))
    cut = pi * (400 - 225) * 2
    await part.expect(full - cut / 4, "groove")
    await part.set(Notch=270)
    await part.expect(full - cut * 3 / 4, "groove follows")


def drill(diameter, depth):
    """Blind hole with the 118 degree point beyond its depth."""
    area = pi * diameter ** 2 / 4
    return area * depth + area * (diameter / 2 / math.tan(math.radians(59))) / 3


async def holes(mcp):
    part = await Part(mcp, "Holes").start(Depth=("length", 6), Wall=("length", 5), SinkDia=("length", 11), SinkDepth=("length", 2),
                                          Turn=("angle", 90))
    await part.block()
    points = await part.sketch("Points", kind="circle", diameter=4)
    await part.refused("invalid_arguments", "partdesign_hole", sketch_name=points, diameter=e("P.Depth - P.Depth"), depth=5)
    await part.refused("invalid_arguments", "partdesign_hole", sketch_name=points, diameter=6, depth=e("P.Wall"), through_all=True)
    await part.refused("invalid_arguments", "partdesign_hole", sketch_name=points, diameter=6, depth=5,
                       cut_diameter=e("P.SinkDia"))
    await part.refused("invalid_expression", "partdesign_hole", sketch_name=points, diameter=6, depth=e("P.No"))
    await part.call("undo", set_checkpoint="points")
    (await part.call("partdesign_hole", sketch_name=points, diameter=e("P.Depth"), depth=e("P.Wall"),
                            cut_type="counterbore", cut_diameter=e("P.SinkDia"), cut_depth=e("P.SinkDepth")))["name"]

    def bore(d, t, cd, ct):
        return 48000 - drill(d, t) - pi * (cd ** 2 - d ** 2) / 4 * ct

    await part.expect(bore(6, 5, 11, 2), "counterbore hole")
    await part.set(Depth=7, Wall=6, SinkDia=13, SinkDepth=3)
    await part.expect(bore(7, 6, 13, 3), "counterbore hole follows")
    await part.call("undo", to_checkpoint="points")
    await part.set(Depth=6, Wall=5, SinkDia=12)
    await part.call("partdesign_hole", sketch_name=points, diameter=e("P.Depth"), depth=e("P.Wall"), cut_type="countersink",
                    cut_diameter=e("P.SinkDia"), countersink_angle=e("P.Turn"))

    def sink(d, t, cd, angle):
        height = (cd - d) / 2 / math.tan(math.radians(angle) / 2)
        return 48000 - drill(d, t) - pi * height / 12 * (cd ** 2 + cd * d + d ** 2) + pi * d ** 2 / 4 * height

    await part.expect(sink(6, 5, 12, 90), "countersink hole")
    await part.set(Turn=120)
    await part.expect(sink(6, 5, 12, 120), "countersink angle follows")


async def grids(mcp):
    part = await Part(mcp, "Grid").start(CountX=("integer", 3), CountY=("integer", 2), PitchX=("length", 20), PitchY=("length", 15),
                                         Dia=("length", 5), Deep=("length", 10))
    block = await part.block()

    def through(count, diameter=5):
        return 48000 - count * pi * diameter ** 2 / 4 * 10

    def grid(count_x, count_y, pitch_x=None, pitch_y=None, **more):
        return dict({"kind": "grid", "count_x": count_x, "count_y": count_y, "pitch_x": pitch_x, "pitch_y": pitch_y}, **more)

    for code, pattern in (("invalid_arguments", grid(e("P.CountX / 2"), 1, 20)), ("invalid_arguments", grid(e("P.CountX"), 1)),
                          ("invalid_arguments", grid(e("P.CountX"), 1, e("P.Dia"))),
                          ("invalid_arguments", grid(e("P.CountX * 40"), 1, 20)),
                          ("invalid_expression", grid(e("P.PitchX"), 1, 20)), ("invalid_expression", grid(2, 1, e("P.No")))):
        await part.refused(code, "partdesign_hole_pattern", face=block, pattern=pattern, diameter=5, through_all=True)

    async def pattern(spec, **more):
        arguments = dict({"diameter": 5, "through_all": True}, **more)
        return await part.call("partdesign_hole_pattern", face_selection=await part.faces(block, [0, 0, 1]),
                               pattern=spec, **arguments)

    async def mark():
        await part.call("undo", set_checkpoint="block")

    async def remove():
        await part.call("undo", to_checkpoint="block")

    await mark()

    # both counts and pitches bound
    made = await pattern(grid(e("P.CountX"), e("P.CountY"), e("P.PitchX"), e("P.PitchY"), at=[2, -1]), diameter=e("P.Dia"))
    assert made["holes"] == 6, made
    await part.expect(through(6), "grid 3 x 2")
    for nx, ny, px, py, d in ((4, 2, 18, 15, 5), (2, 3, 25, 12, 6), (1, 1, 20, 15, 5), (3, 2, 20, 15, 4)):
        await part.set(CountX=nx, CountY=ny, PitchX=px, PitchY=py, Dia=d)
        await part.expect(through(nx * ny, d), ("grid follows", nx, ny, px, py, d))
    await part.set(Dia=5)
    await remove()

    # only the y count bound, x count a plain 1
    await part.set(CountY=2)
    made = await pattern(grid(1, e("P.CountY"), None, 14))
    await part.expect(through(2), "column of 2")
    await part.set(CountY=4)
    await part.expect(through(4), "column follows")
    await remove()

    # pitches bound, counts plain: one sketch and one Hole
    await part.set(PitchX=20)
    made = await pattern(grid(3, 1, e("P.PitchX")))
    assert "hole_feature" not in made, made
    await part.expect(through(3), "row")
    await part.set(PitchX=50)
    await part.expect(through(1), "row follows: the outer holes leave the 80 mm face")
    await remove()

    # corners: the inset is bound
    await part.set(PitchX=8)
    made = await pattern({"kind": "corners", "inset": e("P.PitchX")})
    await part.expect(through(4), "corners")
    await part.set(PitchX=12)
    await part.expect(through(4), "corners, inner")
    info = await mcp.read("list_subelements", doc_name=part.doc, obj_name=made["name"], kind="face",
                          filters={"geometry_type": "cylinder", "bbox": {"min": [-31, -21, -11], "max": [31, 21, 1]}})
    assert len(info["items"]) == 4, info
    await remove()

    # bolt circle with a plain count: diameter and depth bound
    await part.set(Dia=6, Deep=4)
    made = await pattern({"kind": "bolt_circle", "count": 4, "pitch_diameter": 30}, diameter=e("P.Dia"), depth=e("P.Deep"),
                         through_all=False)
    await part.expect(48000 - 4 * drill(6, 4), "bolt circle")
    await part.set(Dia=7, Deep=6)
    await part.expect(48000 - 4 * drill(7, 6), "bolt circle follows")


async def dressups(mcp):
    part = await Part(mcp, "Dress").start(Rad=("length", 3), Side=("length", 2), Wall=("length", 2))
    block = await part.block()
    edges = {"filters": {"geometry_type": "line", "axis": [0, 0, 1]}, "expected_count": 4}
    for code, radius in (("invalid_arguments", "-P.Rad"), ("invalid_expression", "P.No"), ("invalid_expression", "P.Rad * P.Rad")):
        await part.refused(code, "partdesign_fillet", base_name=block, radius=e(radius), edge_filter=edges)
    await part.call("undo", set_checkpoint="block")
    await part.call("partdesign_fillet", base_name=block, radius=e("P.Rad"), edge_filter=edges)

    def rounded(radius):
        return 48000 - (4 - pi) * radius ** 2 * 10

    await part.expect(rounded(3), "fillet")
    await part.set(Rad=5)
    await part.expect(rounded(5), "fillet follows")
    await part.call("undo", to_checkpoint="block")

    await part.call("undo", set_checkpoint="block")
    await part.call("partdesign_chamfer", base_name=block, size=e("P.Side"), second_size=e("P.Side * 2"), edge_filter=edges)
    await part.expect(48000 - 4 * (2 * 4 / 2) * 10, "chamfer")
    await part.set(Side=3)
    await part.expect(48000 - 4 * (3 * 6 / 2) * 10, "chamfer follows")
    await part.call("undo", to_checkpoint="block")

    await part.refused("invalid_arguments", "partdesign_thickness", base_name=block, value=e("P.Wall - P.Wall"),
                       faces=[await part.faces(block, [0, 0, 1])])
    await part.call("partdesign_thickness", base_name=block, value=e("P.Wall"), join="intersection",
                    faces=[await part.faces(block, [0, 0, 1])])

    def shell(wall):
        return 48000 - (80 - 2 * wall) * (60 - 2 * wall) * (10 - wall)

    await part.expect(shell(2), "thickness")
    await part.set(Wall=3)
    await part.expect(shell(3), "thickness follows")


async def patterns(mcp):
    part = await Part(mcp, "Patterns").start(Count=("integer", 3), Span=("length", 40), Turn=("angle", 90))
    await part.block()
    seed_sketch = await part.sketch("Seed", kind="circle", diameter=6, position=[-30, -20])
    seed = (await part.call("partdesign_pocket", sketch_name=seed_sketch, through_all=True))["name"]
    one = 9 * pi * 10
    for code, arguments in (("invalid_arguments", {"occurrences": e("P.Count / 2")}), ("invalid_arguments", {"occurrences": e("P.Count * 50")}),
                            ("invalid_expression", {"occurrences": e("P.Span")}), ("invalid_expression", {"length": e("P.No")})):
        await part.refused(code, "partdesign_linear_pattern", feature_name=seed, **arguments)
    await part.call("undo", set_checkpoint="seed")
    linear = (await part.call("partdesign_linear_pattern", feature_name=seed, length=e("P.Span"), occurrences=e("P.Count")))["name"]
    await part.expect(48000 - 3 * one, "linear")
    await part.set(Count=5, Span=60)
    await part.expect(48000 - 5 * one, "linear follows")

    # edit_feature binds too, and refuses without a change
    await part.refused("invalid_arguments", "partdesign_edit_feature", feature_name=linear, parameters={"occurrences": e("P.Count * 50")})
    await part.refused("invalid_expression", "partdesign_edit_feature", feature_name=linear, parameters={"length": e("P.No")})
    await part.call("partdesign_edit_feature", feature_name=linear, parameters={"occurrences": e("P.Count - 1")})
    await part.expect(48000 - 4 * one, "edited pattern")
    await part.set(Count=4)
    await part.expect(48000 - 3 * one, "edited pattern follows")
    await part.call("partdesign_edit_feature", feature_name="Block", parameters={"length": e("P.Span / 2")})
    await part.expect(80 * 60 * 30 - 3 * 9 * pi * 30, "edited pad")
    await part.set(Span=20)
    await part.expect(48000 - 3 * one, "edited pad follows")
    await part.call("undo", to_checkpoint="seed")

    await part.refused("invalid_arguments", "partdesign_polar_pattern", feature_name=seed, angle=e("P.Turn * 5"))
    await part.set(Turn=360, Count=2)
    await part.call("partdesign_polar_pattern", feature_name=seed, angle=e("P.Turn"), occurrences=e("P.Count"))
    await part.expect(48000 - 2 * one, "polar")
    await part.set(Count=4, Turn=180)
    bound = await mcp.read("get_expressions", doc_name=part.doc, obj_name="PolarPattern")
    assert {item["property"] for item in bound["expressions"]} == {"Angle", "Occurrences"}, bound


async def batches(mcp):
    """The same expressions inside execute_batch; a number over a bound property is refused."""
    part = await Part(mcp, "Batched").start(Height=("length", 10))
    base = await part.sketch("Base", kind="rectangle", width=80, height=60)
    await mcp.ok("execute_batch", steps=[{"id": "pad", "operation": "partdesign_pad", "doc_name": part.doc,
                                          "arguments": {"sketch_name": base, "length": e("P.Height"), "name": "Block"}}])
    await part.expect(48000, "batch pad")
    await part.set(Height=12)
    await part.expect(4800 * 12, "batch pad follows")
    await part.refused("expression_driven", "partdesign_edit_feature", feature_name="Block", parameters={"length": 20})


async def run(base):
    gui = ops.Gui("expressions", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    failures = {}
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            for check in (extrusions, rotations, holes, grids, dressups, patterns, batches):
                try:
                    await check(mcp)
                    print("ok", check.__name__, file=sys.stderr)
                except Exception as error:  # report every section, then fail
                    import traceback
                    traceback.print_exc()
                    failures[check.__name__] = repr(error)[:300]
    finally:
        gui.kill()
    return {"ok": not failures, "failures": failures}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-expressions-", ignore_cleanup_errors=True) as directory:
        result = asyncio.run(run(Path(directory)))
    print(json.dumps(result))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
