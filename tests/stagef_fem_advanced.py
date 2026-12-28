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
        status = (await mcp.data("fem_solve_status", doc_name=doc, job_id=job))[0]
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

            path = str(base / "advanced.FCStd")
            await mcp.ok("save_document_safe", doc_name=doc, path=path)
            await mcp.ok("close_document_safe", doc_name=doc, unsaved_policy="require_saved")
            doc = (await mcp.read("open_document", path=path))["name"]
            reopened = (await mcp.data("fem_inspect", doc_name=doc, analysis_name=plastic_analysis))[0]
            assert reopened["material"]["yield_curve"] == CURVE, reopened
            again = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=transient_analysis))[0]
            assert len(again["history"]) == 30 and not again["stale"], again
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
