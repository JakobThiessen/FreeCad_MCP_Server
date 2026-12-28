"""FEM gate: large deflection and stationary heat with thermal stress, checked against hand calculations over MCP.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_fem_thermal.py [--port 9988]
Other runtime: set FREECAD_TEST_EXE. Needs CalculiX and Gmsh (bundled with FreeCAD on Windows); isolated FreeCAD GUI, raw Python off.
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9988


async def face(mcp, doc, obj, normal):
    data = await mcp.read("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters={"normal": normal})
    assert data["total"] == 1, data
    return data["items"][0]["selection"]


async def beam(mcp, doc, name, length, width, height):
    body = (await mcp.read("partdesign_body", doc_name=doc, name=name))["name"]
    sketch = (await mcp.read("create_sketch", doc_name=doc, body_name=body, name=name + "S", plane="XY"))["name"]
    await mcp.read("sketch_add_rectangle", doc_name=doc, sketch_name=sketch, x1=0, y1=0, x2=length, y2=width)
    await mcp.read("partdesign_pad", doc_name=doc, sketch_name=sketch, length=height)
    return body


async def solve(mcp, doc, analysis):
    job = (await mcp.data("fem_solve", doc_name=doc, analysis_name=analysis))[0]["job_id"]
    for _ in range(300):
        status = (await mcp.data("fem_solve_status", doc_name=doc, job_id=job))[0]
        if status["status"] != "running":
            break
        await asyncio.sleep(1)
    assert status["status"] in ("completed", "succeeded", "finished"), status
    return (await mcp.data("fem_get_results", doc_name=doc, analysis_name=analysis))[0]


async def setup(mcp, doc, body, size, **analysis_options):
    created = (await mcp.data("fem_create_analysis", doc_name=doc, **analysis_options))[0]
    analysis = created["reference"]["object"]
    await mcp.data("fem_set_material", doc_name=doc, analysis_name=analysis, preset="steel")
    await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=analysis, shape_name=body, max_element_size_mm=size)
    return analysis


async def add(mcp, doc, analysis, kind, **values):
    return (await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=analysis, kind=kind, **values))[0]


async def run(base):
    gui = ops.Gui("femth", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    out = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Thermal"))["name"]

            # 1. large deflection: cantilever 200 x 10 x 1, tip load 8 N: P L^2 / E I = 1.83
            strip = await beam(mcp, doc, "Strip", 200, 10, 1)

            for label, flag in (("linear", False), ("large", True)):
                analysis = await setup(mcp, doc, strip, 3, name=label, nonlinear_geometry=flag)
                await add(mcp, doc, analysis, "fixed", references=[await face(mcp, doc, strip, [-1, 0, 0])])
                await add(mcp, doc, analysis, "force", references=[await face(mcp, doc, strip, [1, 0, 0])], force_n=8,
                          direction=await face(mcp, doc, strip, [0, 0, 1]), reverse=True)
                out[label + "_mm"] = (await solve(mcp, doc, analysis))["max_displacement_mm"]["value"]
            assert abs(out["linear_mm"] - 8 * 200 ** 3 / (3 * 210000 * 10 / 12)) < 4, out
            assert abs(out["large_mm"] - 97.82) < 2, out   # elastica (dead tip load) solved numerically

            # 2. free thermal expansion: 100 mm bar at 120 degC everywhere, stress free at 20 degC
            bar = await beam(mcp, doc, "Bar", 100, 10, 10)

            async def ends(*which):   # selections are only valid for the current document revision
                return [await face(mcp, doc, bar, [x, 0, 0]) for x in which]

            analysis = await setup(mcp, doc, bar, 5, name="expand", analysis_type="thermomech", initial_temperature_c=20)
            await add(mcp, doc, analysis, "fixed", references=await ends(-1))
            await add(mcp, doc, analysis, "temperature", references=await ends(-1, 1), temperature_c=120)
            result = await solve(mcp, doc, analysis)
            out["expansion"] = {"temperature_c": result["temperature_c"], "max_mm": result["max_displacement_mm"]["value"]}
            assert abs(result["temperature_c"]["min"] - 120) < 0.01 and abs(result["temperature_c"]["max"] - 120) < 0.01, out
            assert abs(result["max_displacement_mm"]["value"] - 12e-6 * 100 * 100) < 0.004, out

            # 2b. the same bar held at both ends: axial force E alpha dT A = 210000 * 12e-6 * 100 * 100 = 25200 N
            analysis = await setup(mcp, doc, bar, 5, name="held", analysis_type="thermomech", initial_temperature_c=20)
            await add(mcp, doc, analysis, "fixed", references=await ends(-1))
            await add(mcp, doc, analysis, "fixed", references=await ends(1))
            await add(mcp, doc, analysis, "temperature", references=await ends(-1, 1), temperature_c=120)
            result = await solve(mcp, doc, analysis)
            out["held_n"] = [round(abs(item["force_n"][0])) for item in result["reaction_forces"]]
            # fully clamped end faces also block lateral expansion, so the force is a few percent above the uniaxial value
            assert len(out["held_n"]) == 2 and all(25200 * 0.98 < value < 25200 * 1.08 for value in out["held_n"]), out

            # 3. heat flux into the free end: T_end = 20 + q L / k = 20 + 10000 * 0.1 / 50
            analysis = await setup(mcp, doc, bar, 5, name="flux", analysis_type="thermomech")
            await add(mcp, doc, analysis, "fixed", references=await ends(-1))
            await add(mcp, doc, analysis, "temperature", references=await ends(-1), temperature_c=20)
            flux = await add(mcp, doc, analysis, "heat_flux", references=await ends(1), heat_flux_w_m2=10000)
            result = await solve(mcp, doc, analysis)
            flux_analysis = analysis
            out["flux"] = result["temperature_c"]
            assert abs(result["temperature_c"]["max"] - 40) < 0.1 and abs(result["temperature_c"]["min"] - 20) < 0.1, out

            # 4. convection at the free end: T_end = (k/L * 100 + h * 20) / (k/L + h) with h = 500
            analysis = await setup(mcp, doc, bar, 5, name="film", analysis_type="thermomech")
            await add(mcp, doc, analysis, "fixed", references=await ends(-1))
            await add(mcp, doc, analysis, "temperature", references=await ends(-1), temperature_c=100)
            await add(mcp, doc, analysis, "convection", references=await ends(1), film_coefficient_w_m2k=500, ambient_temperature_c=20)
            result = await solve(mcp, doc, analysis)
            out["convection"] = result["temperature_c"]
            expected = (500 * 100 + 500 * 20) / (500 + 500)
            assert abs(result["temperature_c"]["min"] - expected) < 0.2, (out, expected)
            picture = await mcp.call("fem_show_results", doc_name=doc, analysis_name=analysis, field="temperature")
            assert not gate_client.failed(picture), picture.content
            if os.environ.get("FEM_PICTURE"):
                import base64
                image = next(item for item in picture.content if item.type == "image")
                Path(os.environ["FEM_PICTURE"]).write_bytes(base64.b64decode(image.data))

            # edit, stale flag and refusals
            await mcp.data("fem_edit_constraint", doc_name=doc, obj_name=flux["reference"]["object"], heat_flux_w_m2=5000)
            static = (await mcp.data("fem_create_analysis", doc_name=doc, name="plain"))[0]["reference"]["object"]
            refused = await mcp.call("fem_add_constraint", doc_name=doc, analysis_name=static, kind="temperature",
                                     references=await ends(-1, 1), temperature_c=50)
            assert gate_client.failed(refused) and gate_client.envelope(refused)["error"]["code"] == "invalid_arguments"
            stale = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=flux_analysis))[0]
            assert stale["stale"], stale

            # save and reopen: kinds, values and the thermal results survive
            path = str(base / "thermal.FCStd")
            await mcp.ok("save_document_safe", doc_name=doc, path=path)
            await mcp.ok("close_document_safe", doc_name=doc, unsaved_policy="require_saved")
            doc = (await mcp.read("open_document", path=path))["name"]
            reopened = (await mcp.data("fem_inspect", doc_name=doc, analysis_name=analysis))[0]
            assert reopened["initial_temperature_c"] == 20 and reopened["solver"]["analysis_type"] == "thermomech", reopened
            assert sorted(item["kind"] for item in reopened["constraints"]) == ["convection", "fixed", "temperature"], reopened
            again = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=analysis))[0]
            assert again["temperature_c"] == out["convection"] and not again["stale"], again
            out["ok"] = True
    finally:
        gui.kill()
    return out


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-femthermal-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
