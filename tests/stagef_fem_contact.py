"""FEM gate: contact between parts (separate, slide, friction), checked against hand calculations over MCP.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_fem_contact.py [--port 9981]
Other runtime: set FREECAD_TEST_EXE. Needs CalculiX and Gmsh; isolated FreeCAD GUI, raw Python off.
Separating cases converge slowly: expect several minutes.
"""
import asyncio
import json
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
from stagef_fem_advanced import refused, results, solve  # noqa: E402
from stagef_fem_thermal import add  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9981
E, ALU = 210000.0, 70000.0


class Model:
    """One analysis over separate parts; selections are queried right before use."""

    def __init__(self, mcp, doc):
        self.mcp, self.doc = mcp, doc

    async def box(self, name, length, width, height, x=0, y=0, z=0):
        return (await self.mcp.read("part_box", doc_name=self.doc, name=name, length=length, width=width, height=height,
                                    x=x, y=y, z=z))["name"]

    async def new(self, label, **options):
        self.analysis = (await self.mcp.data("fem_create_analysis", doc_name=self.doc, name=label, **options))[0]["reference"]["object"]
        await self.material("steel")
        return self.analysis

    async def material(self, preset, **options):
        return (await self.mcp.data("fem_set_material", doc_name=self.doc, analysis_name=self.analysis, preset=preset, **options))[0]

    async def mesh(self, parts, size, joint="separate"):
        data = (await self.mcp.data("fem_create_mesh", doc_name=self.doc, analysis_name=self.analysis, shape_names=parts,
                                    max_element_size_mm=size, joint=joint))[0]
        self.shape = data["shape"]["object"]
        return data

    async def face(self, axis, value, part_center=None):
        """The planar face at coordinate value on axis; part_center picks the side (z of the face's normal)."""
        data = await self.mcp.read("list_subelements", doc_name=self.doc, obj_name=self.shape, kind="face",
                                   filters={"geometry_type": "plane"})
        found = [item for item in data["items"] if abs(item["position"][axis] - value) < 1e-6]
        if part_center is not None:
            found = [item for item in found if item["normal"][axis] * (part_center - value) < 0]
        assert len(found) == 1, (axis, value, part_center, found)
        return found[0]["selection"]

    async def add(self, kind, **values):
        return await add(self.mcp, self.doc, self.analysis, kind, **values)

    async def contact(self, z, below, above, **values):
        return await self.add("contact", references=[await self.face(2, z, above), await self.face(2, z, below)], **values)

    async def check(self):
        return (await self.mcp.data("fem_check", doc_name=self.doc, analysis_name=self.analysis))[0]

    async def results(self):
        return await results(self.mcp, self.doc, self.analysis)


def part_peaks(data, key="max_displacement_mm"):
    return [item[key]["value"] for item in data["parts"]]


async def beams(model):
    """Two cantilevers 100 x 10 x 5 lying on each other: pushed down they share the load, pulled up the upper one leaves alone."""
    out = {}
    single = 200 * 100 ** 3 / (3 * E * 10 * 5 ** 3 / 12)          # 3.048 mm: one beam alone under 200 N

    async def build(label, y, up, **contact):
        await model.new(label)
        parts = [await model.box(f"{label}Low", 100, 10, 5, y=y), await model.box(f"{label}Top", 100, 10, 5, y=y, z=5)]
        data = await model.mesh(parts, 5)
        assert data["separate_parts"] == parts and len(data["interfaces"]) == 1, data
        await model.contact(5, 2.5, 7.5, **contact)
        for z in (2.5, 7.5):
            listed = await model.mcp.read("list_subelements", doc_name=model.doc, obj_name=model.shape, kind="face",
                                          filters={"normal": [-1, 0, 0]})
            clamp = [item["selection"] for item in listed["items"] if abs(item["position"][2] - z) < 1e-6]
            await model.add("fixed", references=clamp)
        ends = await model.mcp.read("list_subelements", doc_name=model.doc, obj_name=model.shape, kind="face",
                                    filters={"normal": [1, 0, 0]})
        end = [item["selection"] for item in ends["items"] if item["position"][2] > 5]
        return await model.add("force", references=end, force_n=200, direction=await model.face(2, 10), reverse=not up)

    force = await build("Down", 0, False)
    data = await model.results()
    low, top = part_peaks(data)
    reactions = [round(item["force_n"][2], 2) for item in data["reaction_forces"]]
    out["down"] = {"mm": [round(low, 4), round(top, 4)], "expected_mm": round(single / 2, 4), "reaction_z_n": reactions}
    assert abs(low / (single / 2) - 1) < 0.03 and abs(top / (single / 2) - 1) < 0.03, out
    assert abs(sum(reactions) - 200) < 0.5 and all(abs(value - 100) < 3 for value in reactions), out
    assert data["contacts"][0]["stiffness_mpa_per_mm"] == 0.1 * E / 5 and data["contacts"][0]["friction_coefficient"] == 0, data

    # the same model pulled up: no load reaches the lower beam
    await model.mcp.data("fem_edit_constraint", doc_name=model.doc, obj_name=force["reference"]["object"], reverse=False)
    assert (await model.mcp.data("fem_get_results", doc_name=model.doc, analysis_name=model.analysis))[0]["stale"]
    data = await model.results()
    low, top = part_peaks(data)
    reactions = [round(item["force_n"][2], 2) for item in data["reaction_forces"]]
    out["up"] = {"mm": [round(low, 5), round(top, 4)], "expected_mm": [0, round(single, 4)], "reaction_z_n": reactions}
    assert len(data["reaction_forces"]) == 2 and abs(sum(reactions) + 200) < 0.5 and abs(reactions[0]) < 1, out
    assert low < 1e-3 and abs(top / single - 1) < 0.03, out
    separated = model.analysis

    await build("Rough", 100, False, friction_coefficient=0.3)
    data = await model.results()
    out["friction_mm"] = round(data["max_displacement_mm"]["value"], 4)
    assert single / 4 < out["friction_mm"] < out["down"]["mm"][0], out       # between bonded and frictionless

    await build("Mixed", 200, False)
    await model.material("aluminium", parts=["MixedTop"])
    data = await model.results()
    expected = 200 * 100 ** 3 / (3 * (E + ALU) * 10 * 5 ** 3 / 12)
    out["steel_on_aluminium"] = {"mm": round(data["max_displacement_mm"]["value"], 4), "expected_mm": round(expected, 4)}
    assert abs(data["max_displacement_mm"]["value"] / expected - 1) < 0.03, out
    return out, separated


async def blocks(model):
    """A cube resting on a cube, held only by friction: stress F/A, side load up to mu F, nothing in tension."""
    out = {}
    await model.new("blocks")
    parts = [await model.box("Base", 10, 10, 10, y=300), await model.box("Weight", 10, 10, 10, y=300, z=10)]
    await model.mesh(parts, 3)
    contact = await model.contact(10, 5, 15)
    await model.add("fixed", references=[await model.face(2, 0)])
    press = await model.add("force", references=[await model.face(2, 20)], force_n=1000, direction=await model.face(2, 20), reverse=True)
    check = await model.check()
    assert [item["code"] for item in check["problems"]] == ["contact_part_unsupported"], check
    name = contact["reference"]["object"]
    await model.mcp.data("fem_edit_constraint", doc_name=model.doc, obj_name=name, friction_coefficient=0.3)
    data = await model.results()
    stiffness = 0.1 * E / 3
    expected = 1000 * 20 / (E * 100) + 10 / stiffness            # two cubes in series plus the penalty overclosure
    stress = part_peaks(data, "max_von_mises_mpa")[1]
    out["press"] = {"mm": round(data["max_displacement_mm"]["value"], 6), "expected_mm": round(expected, 6),
                    "upper_cube_peak_mpa": round(stress, 3), "reaction_n": [round(c, 2) for c in data["reaction_sum_n"]]}
    assert abs(data["max_displacement_mm"]["value"] / expected - 1) < 0.04, out
    assert abs(stress / 10 - 1) < 0.05 and abs(data["reaction_sum_n"][2] - 1000) < 1, out

    wall = await upper_side(model)
    side = await model.add("force", references=[wall], force_n=100, direction=wall, reverse=True)
    data = await model.results()
    out["side_reaction_n"] = [round(c, 2) for c in data["reaction_sum_n"]]
    assert abs(abs(data["reaction_sum_n"][0]) - 100) < 1 and abs(data["reaction_sum_n"][2] - 1000) < 1, out

    await model.mcp.data("fem_edit_constraint", doc_name=model.doc, obj_name=side["reference"]["object"], force_n=500)
    status = await solve(model.mcp, model.doc, model.analysis)
    assert status["status"] == "failed" and status["error"]["code"] == "solver_failed", status
    out["slides_off"] = status["error"]["message"][:80]

    await model.mcp.data("fem_edit_constraint", doc_name=model.doc, obj_name=side["reference"]["object"], force_n=1)
    await model.mcp.data("fem_edit_constraint", doc_name=model.doc, obj_name=press["reference"]["object"], reverse=False)
    status = await solve(model.mcp, model.doc, model.analysis)
    assert status["status"] == "failed" and status["error"]["code"] == "solver_failed", status
    out["pulled_off"] = "solver_failed"

    await model.new("pressed")
    await model.mesh(parts, 3)
    await model.contact(10, 5, 15, friction_coefficient=0.2)
    await model.add("fixed", references=[await model.face(2, 0)])
    await model.add("pressure", references=[await model.face(2, 20)], pressure_mpa=10)
    data = await model.results()
    out["pressure_reaction_n"] = round(data["reaction_sum_n"][2], 2)
    assert abs(out["pressure_reaction_n"] - 1000) < 1 and abs(data["max_displacement_mm"]["value"] / expected - 1) < 0.04, (out, data)
    return out, model.analysis


async def upper_side(model):
    """The x = 10 face of the upper cube."""
    data = await model.mcp.read("list_subelements", doc_name=model.doc, obj_name=model.shape, kind="face",
                                filters={"normal": [1, 0, 0]})
    return next(item["selection"] for item in data["items"] if item["position"][2] > 10)


async def refusals(model):
    mcp, doc = model.mcp, model.doc
    await model.new("refused")
    parts = [await model.box("A", 10, 10, 10, y=500), await model.box("B", 10, 10, 10, y=500, z=10)]
    mesh = dict(doc_name=doc, analysis_name=model.analysis, max_element_size_mm=5)
    assert await refused(mcp, "fem_create_mesh", shape_names=parts, joint="separate", element_order="1st", **mesh) == "unsupported_feature"
    apart = [parts[0], await model.box("Gap", 10, 10, 10, y=500, z=21)]
    assert await refused(mcp, "fem_create_mesh", shape_names=apart, joint="separate", **mesh) == "invalid_geometry"
    into = [parts[0], await model.box("Into", 10, 10, 10, y=500, z=5)]
    assert await refused(mcp, "fem_create_mesh", shape_names=into, joint="separate", **mesh) == "invalid_geometry"
    await model.mesh(parts, 5, joint="bonded")
    assert await refused(mcp, "fem_add_constraint", doc_name=doc, analysis_name=model.analysis, kind="contact",
                         references=[await model.face(2, 0), await model.face(2, 20)]) == "precondition_failed"
    await model.mesh(parts, 5)
    assert await refused(mcp, "fem_add_constraint", doc_name=doc, analysis_name=model.analysis, kind="contact",
                         references=[await model.face(2, 0), await model.face(2, 20)]) == "invalid_reference"
    await model.add("fixed", references=[await model.face(2, 0)])
    await model.add("fixed", references=[await model.face(2, 20)])
    codes = [item["code"] for item in (await model.check())["problems"]]
    assert "contact_missing" in codes, codes
    await model.contact(10, 5, 15)
    gravity = await model.add("gravity")
    codes = [item["code"] for item in (await model.check())["problems"]]
    assert "unsupported_feature" in codes, codes
    assert await refused(mcp, "fem_set_material", doc_name=doc, analysis_name=model.analysis, preset="steel",
                         yield_curve=[[235, 0]]) == "unsupported_feature"
    assert await refused(mcp, "fem_create_mesh", shape_names=parts, **mesh) == "precondition_failed"
    for options in ({"analysis_type": "frequency"}, {"nonlinear_geometry": True}):
        await model.new("other", **options)
        assert await refused(mcp, "fem_create_mesh", doc_name=doc, analysis_name=model.analysis, shape_names=parts, joint="separate",
                             max_element_size_mm=5) == "unsupported_feature"
    return gravity is not None


async def run(base):
    gui = ops.Gui("femcontact", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    out = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Contact"))["name"]
            model = Model(mcp, doc)
            out["beams"], separated = await beams(model)
            out["blocks"], pressed = await blocks(model)
            out["refusals"] = await refusals(model)

            path = str(base / "contact.FCStd")
            await mcp.ok("save_document_safe", doc_name=doc, path=path)
            await mcp.ok("close_document_safe", doc_name=doc)
            doc = (await mcp.read("open_document", path=path))["name"]
            reopened = (await mcp.data("fem_inspect", doc_name=doc, analysis_name=pressed))[0]
            assert reopened["separate_parts"] == ["Base", "Weight"] and reopened["bonded_parts"] is None, reopened
            assert [item["friction_coefficient"] for item in reopened["constraints"] if item["kind"] == "contact"] == [0.2], reopened
            again = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=separated))[0]
            assert not again["stale"] and len(again["parts"]) == 2, again
            out["ok"] = True
    finally:
        gui.kill()
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-femcontact-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
