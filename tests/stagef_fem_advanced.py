"""FEM gate: plasticity, transient heat and bonded parts, checked against hand calculations over MCP.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_fem_advanced.py [--port 9989]
Other runtime: set FREECAD_TEST_EXE. Needs CalculiX and Gmsh; isolated FreeCAD GUI, raw Python off.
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
from stagef_fem_thermal import add, beam, face, setup  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9989
CURVE = [[235, 0], [335, 0.1]]


async def solve(mcp, doc, analysis):
    job = (await mcp.data("fem_solve", doc_name=doc, analysis_name=analysis))[0]["job_id"]
    for _ in range(600):
        response = await mcp.call("fem_solve_status", doc_name=doc, job_id=job)
        if gate_client.failed(response):   # loading many time steps can outlast the GUI wait on a loaded machine: poll again
            assert gate_client.envelope(response)["error"]["code"] == "execution_timeout", response.content
        else:
            status = gate_client.envelope(response)["data"]
            if status["status"] != "running":
                break
        await asyncio.sleep(1)
    return status


async def results(mcp, doc, analysis):
    status = await solve(mcp, doc, analysis)
    assert status["status"] == "succeeded", status
    return (await mcp.data("fem_get_results", doc_name=doc, analysis_name=analysis))[0]


async def refused(mcp, tool, **arguments):
    response = await mcp.call(tool, **arguments)
    assert gate_client.failed(response), tool
    return gate_client.envelope(response)["error"]["code"]


async def plasticity(mcp, doc):
    """Tension bar 100 x 10 x 10: below yield, above yield (hand value) and beyond the material."""
    out = {}
    bar = await beam(mcp, doc, "Tension", 100, 10, 10)
    analysis = await setup(mcp, doc, bar, 5, name="plastic")

    async def material(**values):
        return (await mcp.data("fem_set_material", doc_name=doc, analysis_name=analysis, preset="steel", **values))[0]

    assert (await material(yield_curve=CURVE))["yield_curve"] == CURVE
    await add(mcp, doc, analysis, "fixed", references=[await face(mcp, doc, bar, [-1, 0, 0])])
    force = await add(mcp, doc, analysis, "force", references=[await face(mcp, doc, bar, [1, 0, 0])], force_n=20000)
    for label, newton in (("elastic", 20000), ("plastic", 27500)):
        await mcp.data("fem_edit_constraint", doc_name=doc, obj_name=force["reference"]["object"], force_n=newton)
        data = await results(mcp, doc, analysis)
        # several load increments with a yield curve: only the reactions at full load count
        assert len(data["reaction_forces"]) == 1 and abs(data["reaction_sum_n"][0] + newton) < 1, data["reaction_forces"]
        out[label] = {"mm": round(data["max_displacement_mm"]["value"], 4), "yielded": data["yielded"],
                      "peeq": round(data["max_equivalent_plastic_strain"]["value"], 4)}
    assert not out["elastic"]["yielded"] and abs(out["elastic"]["mm"] - 200 / 210000 * 100) < 0.004, out
    # 275 MPa: plastic strain (275 - 235) / 1000 = 0.04, elongation (275 / 210000 + 0.04) * 100
    assert out["plastic"]["yielded"] and abs(out["plastic"]["mm"] - 4.131) < 0.25 and 0.035 < out["plastic"]["peeq"] < 0.06, out

    # without the curve the same load stays elastic, and the old result counts as stale
    removed = await material()
    assert "yield_curve" not in removed, removed
    assert (await mcp.data("fem_get_results", doc_name=doc, analysis_name=analysis))[0]["stale"]
    linear = await results(mcp, doc, analysis)
    out["linear_mm"] = round(linear["max_displacement_mm"]["value"], 4)
    assert "yielded" not in linear and abs(out["linear_mm"] - 275 / 210000 * 100) < 0.005, out

    await material(yield_curve=CURVE)
    await mcp.data("fem_edit_constraint", doc_name=doc, obj_name=force["reference"]["object"], force_n=40000)
    status = await solve(mcp, doc, analysis)
    assert status["status"] == "failed" and status["error"]["code"] == "solver_failed", status
    out["overload"] = status["error"]["message"][-200:]
    assert await refused(mcp, "fem_set_material", doc_name=doc, analysis_name=analysis, preset="steel",
                         yield_curve=[[235, 0.1]]) == "invalid_arguments"
    return out, analysis


async def transient(mcp, doc):
    """Steel cube 10 mm cooling by convection: T(t) = 20 + 80 exp(-t / tau), tau = m c / (h A) = 61.49 s."""
    cube = await beam(mcp, doc, "Cube", 10, 10, 10)
    analysis = await setup(mcp, doc, cube, 4, name="cooling", analysis_type="thermomech", initial_temperature_c=100,
                           duration_s=60, time_step_s=2)

    async def faces(*normals):
        return [await face(mcp, doc, cube, normal) for normal in normals]

    await add(mcp, doc, analysis, "fixed", references=await faces([-1, 0, 0]))
    await add(mcp, doc, analysis, "convection", references=await faces([-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0], [0, 0, -1], [0, 0, 1]),
              film_coefficient_w_m2k=100, ambient_temperature_c=20)
    data = await results(mcp, doc, analysis)
    history = data["history"]
    tau = 7850e-9 * 1000 * 470 / (100 * 600e-6)
    out = {"steps": len(history), "end_c": data["temperature_c"], "time_s": data["time_s"],
           "at_20s": history[9]["temperature_max_c"], "expected_20s": round(20 + 80 * math.exp(-20 / tau), 3),
           "expected_60s": round(20 + 80 * math.exp(-60 / tau), 3)}
    assert out["steps"] == 30 and abs(out["time_s"] - 60) < 1e-6 and abs(history[9]["time_s"] - 20) < 1e-6, out
    assert abs(out["end_c"]["max"] - out["expected_60s"]) < 1.0 and abs(out["at_20s"] - out["expected_20s"]) < 1.0, out
    assert all(a["temperature_max_c"] > b["temperature_max_c"] for a, b in zip(history, history[1:])), out
    assert await refused(mcp, "fem_create_analysis", doc_name=doc, analysis_type="thermomech", duration_s=60) == "invalid_arguments"
    assert await refused(mcp, "fem_create_analysis", doc_name=doc, analysis_type="thermomech", duration_s=60,
                         time_step_s=0.1) == "invalid_arguments"
    return out, analysis


async def bonded(mcp, doc):
    """Glued parts: two layers against one solid, steel and aluminium in series, a bimetal strip."""
    out = {}

    async def box(name, length, width, height, x=0, y=0, z=0):
        return (await mcp.read("part_box", doc_name=doc, name=name, length=length, width=width, height=height, x=x, y=y, z=z))["name"]

    async def new(label, **options):
        return (await mcp.data("fem_create_analysis", doc_name=doc, name=label, **options))[0]["reference"]["object"]

    async def material(analysis, preset, **options):
        return (await mcp.data("fem_set_material", doc_name=doc, analysis_name=analysis, preset=preset, **options))[0]

    async def mesh(analysis, size, **shapes):
        data = (await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=analysis, max_element_size_mm=size, **shapes))[0]
        return data["shape"]["object"], data

    async def faces(obj, *normals):
        found = []
        for normal in normals:   # one query: a selection is only valid for the current revision
            data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters={"normal": normal})
            found += [item["selection"] for item in data["items"]]
        return found

    async def end(obj, x):     # the glued faces in the middle are listed too: pick the end face by position
        data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters={"geometry_type": "plane"})
        return [item["selection"] for item in data["items"] if abs(item["position"][0] - x) < 1e-6]

    async def cantilever(label, x, **shapes):
        analysis = await new(label)
        await material(analysis, "steel")
        shape, data = await mesh(analysis, 3, **shapes)
        await add(mcp, doc, analysis, "fixed", references=await faces(shape, [-1, 0, 0]))
        await add(mcp, doc, analysis, "force", references=await faces(shape, [1, 0, 0]), force_n=1000,
                  direction=(await faces(shape, [0, 0, 1]))[0], reverse=True)
        return (await results(mcp, doc, analysis))["max_displacement_mm"]["value"], data

    out["solid_mm"], _ = await cantilever("solid", 0, shape_name=await box("Solid", 100, 10, 10, y=100))
    layers = [await box("Lower", 100, 10, 5, y=200), await box("Upper", 100, 10, 5, y=200, z=5)]
    out["layers_mm"], data = await cantilever("layers", 0, shape_names=layers)
    assert data["bonded_parts"] == layers, data
    assert abs(out["layers_mm"] / out["solid_mm"] - 1) < 0.01 and abs(out["solid_mm"] - 1.905) < 0.05, out

    series = [await box("SteelHalf", 50, 10, 10, y=300), await box("AluHalf", 50, 10, 10, x=50, y=300)]
    analysis = await new("series")
    shape, _ = await mesh(analysis, 4, shape_names=series)
    await material(analysis, "steel", parts=[series[0]])
    await add(mcp, doc, analysis, "fixed", references=await end(shape, 0))
    await add(mcp, doc, analysis, "force", references=await end(shape, 100), force_n=10000)
    check = (await mcp.data("fem_check", doc_name=doc, analysis_name=analysis))[0]
    assert [item["code"] for item in check["problems"]] == ["material_missing"], check
    assert (await material(analysis, "aluminium", parts=[series[1]]))["parts"] == [series[1]]
    solved = await results(mcp, doc, analysis)
    out["series_mm"] = solved["max_displacement_mm"]["value"]
    steel, aluminium = solved["parts"]
    assert [steel["part"], aluminium["part"]] == series, solved["parts"]
    for part in (steel, aluminium):     # 10000 N on 10 x 10 mm: 100 MPa in the middle, somewhat more at the clamped end
        assert 90 < part["max_von_mises_mpa"]["value"] < 250, part
    assert steel["max_displacement_mm"]["value"] < aluminium["max_displacement_mm"]["value"], solved["parts"]
    assert steel["max_von_mises_mpa"]["location_mm"][0] <= 50.001 <= aluminium["max_von_mises_mpa"]["location_mm"][0] + 0.002

    plate = await box("Refined", 40, 20, 5, y=700)
    analysis_fine = await new("fine")
    _shape, coarse = await mesh(analysis_fine, 5, shape_name=plate)
    end_face = await end(plate, 0)
    _shape, fine = await mesh(analysis_fine, 5, shape_name=plate, refine=[{"references": end_face, "element_size_mm": 1}])
    assert fine["nodes"] > 2 * coarse["nodes"] and fine["refinements"][0]["element_size_mm"] == 1, (coarse["nodes"], fine["nodes"])
    _shape, again = await mesh(analysis_fine, 5, shape_name=plate)
    assert abs(again["nodes"] - coarse["nodes"]) < 0.1 * coarse["nodes"], "a new call drops the earlier refinement"
    for wrong in ([{"references": end_face, "element_size_mm": 5}], [{"references": await end(shape, 0), "element_size_mm": 1}]):
        code = await refused(mcp, "fem_create_mesh", doc_name=doc, analysis_name=analysis_fine, max_element_size_mm=5,
                             shape_name=plate, refine=wrong)
        assert code in ("invalid_arguments", "invalid_reference"), (code, wrong)
    expected = 10000 / 100 * (50 / 210000 + 50 / 70000)
    assert abs(out["series_mm"] / expected - 1) < 0.03, (out, expected)

    strip = [await box("Steel", 100, 10, 1, y=400), await box("Alu", 100, 10, 1, y=400, z=1)]
    analysis = await new("bimetal", analysis_type="thermomech", initial_temperature_c=20)
    shape, _ = await mesh(analysis, 3, shape_names=strip)
    await material(analysis, "steel")                       # everything that has no own material
    await material(analysis, "aluminium", parts=[strip[1]])
    await add(mcp, doc, analysis, "fixed", references=await faces(shape, [-1, 0, 0]))
    await add(mcp, doc, analysis, "temperature", references=await faces(shape, [-1, 0, 0], [1, 0, 0]), temperature_c=120)
    out["bimetal_mm"] = (await results(mcp, doc, analysis))["max_displacement_mm"]["value"]
    # Timoshenko, equal thickness, E ratio 1/3: curvature 6 da dT 4 / (h (12 + 16/3)), tip = curvature L^2 / 2
    expected = 6 * 11.4e-6 * 100 * 4 / (2 * (12 + 16 / 3)) * 100 ** 2 / 2
    assert abs(out["bimetal_mm"] / expected - 1) < 0.05, (out, expected)

    apart = [await box("Left", 10, 10, 10, y=500), await box("Right", 10, 10, 10, x=11, y=500)]
    over = [await box("Big", 10, 10, 10, y=600), await box("Into", 10, 10, 10, x=5, y=600)]
    refused_analysis = await new("refused")
    for names in (apart, over):
        assert await refused(mcp, "fem_create_mesh", doc_name=doc, analysis_name=refused_analysis, shape_names=names,
                             max_element_size_mm=5) == "invalid_geometry"
    assert await refused(mcp, "fem_set_material", doc_name=doc, analysis_name=refused_analysis, preset="steel",
                         parts=["Left"]) == "precondition_failed"
    return {key: round(value, 4) for key, value in out.items()}, analysis


async def combined(mcp, doc):
    """Plasticity with bonded layers gives the hand value of the plain bar (275 MPa); with transient heat it is refused."""
    out = {}

    async def box(name, height, y, z=0):
        return (await mcp.read("part_box", doc_name=doc, name=name, length=100, width=10, height=height, y=y, z=z))["name"]

    async def pull(label, shapes):
        analysis = (await mcp.data("fem_create_analysis", doc_name=doc, name=label))[0]["reference"]["object"]
        await mcp.data("fem_set_material", doc_name=doc, analysis_name=analysis, preset="steel", yield_curve=CURVE)
        shape = (await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=analysis, max_element_size_mm=5, **shapes))[0]["shape"]["object"]
        async def end(x):   # a selection is only valid for the current revision: query before every use
            data = await mcp.read("list_subelements", doc_name=doc, obj_name=shape, kind="face", filters={"geometry_type": "plane"})
            return [item["selection"] for item in data["items"] if abs(item["position"][0] - x) < 1e-6]

        await add(mcp, doc, analysis, "fixed", references=await end(0))
        await add(mcp, doc, analysis, "force", references=await end(100), force_n=27500)
        result = await results(mcp, doc, analysis)
        out[label] = {"mm": round(result["max_displacement_mm"]["value"], 4), "yielded": result["yielded"],
                      "peeq": round(result["max_equivalent_plastic_strain"]["value"], 4)}
        assert result["yielded"] and abs(out[label]["mm"] - 4.131) < 0.25 and 0.035 < out[label]["peeq"] < 0.06, out

    await pull("plastic_bonded", {"shape_names": [await box("PLower", 5, 700), await box("PUpper", 5, 700, 5)]})
    transient = (await mcp.data("fem_create_analysis", doc_name=doc, name="plastic_transient", analysis_type="thermomech",
                                duration_s=4, time_step_s=1))[0]["reference"]["object"]
    assert await refused(mcp, "fem_set_material", doc_name=doc, analysis_name=transient, preset="steel",
                         yield_curve=CURVE) == "unsupported_feature"
    return out


async def run(base):
    gui = ops.Gui("femadv", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    out = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Advanced"))["name"]
            out["plasticity"], plastic_analysis = await plasticity(mcp, doc)
            out["transient"], transient_analysis = await transient(mcp, doc)
            out["bonded"], bonded_analysis = await bonded(mcp, doc)
            out["combined"] = await combined(mcp, doc)

            path = str(base / "advanced.FCStd")
            await mcp.ok("save_document_safe", doc_name=doc, path=path)
            await mcp.ok("close_document_safe", doc_name=doc)
            doc = (await mcp.read("open_document", path=path))["name"]
            reopened = (await mcp.data("fem_inspect", doc_name=doc, analysis_name=plastic_analysis))[0]
            assert reopened["material"]["yield_curve"] == CURVE, reopened
            again = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=transient_analysis))[0]
            assert len(again["history"]) == 30 and not again["stale"], again
            glued = (await mcp.data("fem_inspect", doc_name=doc, analysis_name=bonded_analysis))[0]
            assert glued["bonded_parts"] == ["Steel", "Alu"] and len(glued["materials"]) == 2, glued
            assert not (await mcp.data("fem_get_results", doc_name=doc, analysis_name=bonded_analysis))[0]["stale"]
            out["ok"] = True
    finally:
        gui.kill()
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-femadvanced-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
