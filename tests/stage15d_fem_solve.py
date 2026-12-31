"""Stage 15d/15e MCP gate: FEM check, solver job and results (FA1 cantilever, FA2 negative cases, M42 convergence) over real MCP stdio.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and an MCP host with
FREECAD_MCP_TOOLSETS=all,fem. The user's FreeCAD session is never touched; only the GUI started here is terminated, by its own PID.
ccx and Gmsh run in private temp directories that are removed afterwards.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage15d_fem_solve.py [--port 9993]
"""

import asyncio
import base64
import glob
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import stage12c_operations as ops  # noqa: E402  (shared isolated-GUI and MCP client helpers)
from mcp_smoke import _png_rows  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9993
SCRATCH = str(Path(tempfile.gettempdir()) / "fcfem1[5]*")
ANALYTIC_MM = 1000 * 1000 ** 3 / (3 * 210000 * 100 ** 4 / 12)      # F L^3 / (3 E I) = 0.19048 mm
NOTE = "not a strength approval"
UNKNOWN_JOB = "11111111-1111-4111-8111-111111111111"


async def gate(base):
    gui = ops.Gui("fem15d", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem") as mcp:
            names = [tool.name for tool in (await mcp.session.list_tools()).tools]
            assert len(names) == 245, len(names)
            assert {"fem_check", "fem_solve", "fem_solve_status", "fem_cancel_solve", "fem_get_results"} <= set(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            doc = (await mcp.read("create_document", name="SolveGate"))["name"]
            try:
                await check_solve(mcp, doc, base, results)
            finally:
                await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)
            flange = (await mcp.read("create_document", name="FlangeGate"))["name"]
            try:
                await check_flange(mcp, flange, results)
            finally:
                await mcp.call("close_document_safe", doc_name=flange, discard_changes=True)
        results["success"] = True
    finally:
        gui.kill()
    return results


async def pick(mcp, doc, box, kind, **filters):
    data, _ = await mcp.data("select_subelement", doc_name=doc, obj_name=box, kind=kind, filters=filters)
    return data["selection"]


async def wait(mcp, doc, job):
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        status, _ = await mcp.data("fem_solve_status", doc_name=doc, job_id=job)
        if status["status"] != "running":
            return status
        await asyncio.sleep(0.3)
    raise AssertionError("solve did not finish")


async def picture(mcp, **arguments):
    """fem_show_results: (data, PNG bytes, number of blue, green and red pixels)."""
    response = await mcp.ok("fem_show_results", **arguments)
    data = response.structured_content["data"]
    image = base64.b64decode(next(item.data for item in response.content if item.type == "image"))
    width, height, channels, rows = _png_rows(image)
    assert (width, height) == (arguments.get("width", 800), arguments.get("height", 600))
    pixels = [bytes(row[x:x + 3]) for row in rows for x in range(0, width * channels, channels)]
    counts = {"blue": sum(p[2] > 150 and p[0] < 90 and p[1] < 90 for p in pixels),
              "green": sum(p[1] > 150 and p[0] < 90 and p[2] < 90 for p in pixels),
              "red": sum(p[0] > 150 and p[1] < 90 and p[2] < 90 for p in pixels)}
    return data, image, counts


async def show_results(mcp, doc, name, results):
    """M41: coloured, deformed picture of the result; GUI only and visibility restored unless keep_visible."""
    listing = (await mcp.read("list_objects", doc_name=doc))
    names = [entry["name"] for entry in listing]
    assert len((await mcp.read("list_objects_page", doc_name=doc))["objects"]) == len(names)
    before = (await mcp.data("get_view_state", doc_name=doc, obj_names=names))[0]["objects"]
    history = (await mcp.data("inspect_document", doc_name=doc))[0]
    common = dict(doc_name=doc, analysis_name=name, view="front", width=640, height=320)
    moved, deformed, colours = await picture(mcp, field="displacement", **common)
    assert moved["unit"] == "mm" and moved["stale"] is False and moved["deformation_scale"] > 0, moved
    assert abs(moved["maximum"] - results["max_displacement_mm"]["value"]) < 1e-9, moved
    assert [entry["color"] for entry in moved["legend"]] == ["blue", "green", "red"], moved
    assert min(colours.values()) > 50, colours  # the whole scale is visible along the beam
    flat, undeformed, _ = await picture(mcp, field="displacement", deformation_scale=0, **common)
    assert flat["deformation_scale"] == 0 and undeformed != deformed, flat
    stress, _, colours = await picture(mcp, **common)
    assert stress["field"] == "von_mises" and stress["unit"] == "MPa", stress
    assert abs(stress["maximum"] - results["max_von_mises_mpa"]["value"]) < 1e-9 and colours["blue"] > 50, (stress, colours)
    after = (await mcp.data("get_view_state", doc_name=doc, obj_names=names))[0]["objects"]
    assert after == before, "visibility and appearance must be restored"
    assert (await mcp.data("inspect_document", doc_name=doc))[0] == history, "a picture must not change the document"
    kept, _, _ = await picture(mcp, keep_visible=True, **common)
    shown = (await mcp.data("get_view_state", doc_name=doc, obj_names=names))[0]["objects"]
    assert kept["kept_visible"] is True and sum(entry["visible"] for entry in shown) == 1, shown
    for entry in before:
        await mcp.ok("set_visibility", doc_name=doc, obj_name=entry["name" if "name" in entry else "obj_name"], visible=entry["visible"])


async def solve(mcp, doc, analysis):
    started, _ = await mcp.data("fem_solve", doc_name=doc, analysis_name=analysis)
    assert started["status"] == "running" and started["job_id"], started
    return started["job_id"], await wait(mcp, doc, started["job_id"])


async def check_solve(mcp, doc, base, results):
    box = (await mcp.read("part_box", doc_name=doc, name="Beam", length=1000, width=100, height=100))["name"]
    name = (await mcp.data("fem_create_analysis", doc_name=doc, name="Cantilever"))[0]["reference"]["object"]
    dirs = set(glob.glob(SCRATCH))

    # fem_check lists every precondition; fem_solve and fem_get_results refuse without writing anything
    check, _ = await mcp.data("fem_check", doc_name=doc, analysis_name=name)
    assert check["ready"] is False and {p["code"] for p in check["problems"]} == {
        "mesh_missing", "material_missing", "no_fixed_constraint", "no_load"}, check
    assert (await mcp.failure("fem_solve", doc_name=doc, analysis_name=name))["code"] == "precondition_failed"
    assert (await mcp.failure("fem_get_results", doc_name=doc, analysis_name=name))["code"] == "results_missing"
    assert (await mcp.failure("fem_show_results", doc_name=doc, analysis_name=name))["code"] == "results_missing"
    assert (await mcp.data("fem_solve_status", doc_name=doc, job_id=UNKNOWN_JOB))[0]["status"] == "unknown"
    assert set(glob.glob(SCRATCH)) == dirs
    await mcp.ok("fem_set_material", doc_name=doc, analysis_name=name, preset="steel")
    await mcp.ok("fem_add_constraint", doc_name=doc, analysis_name=name, kind="fixed",
                 references=[await pick(mcp, doc, box, "face", normal=[-1, 0, 0])])
    edge = await pick(mcp, doc, box, "edge", geometry_type="line", axis=[0, 0, 1], position=[0, 0, 50])
    force = (await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=name, kind="force", force_n=1000, direction=edge,
                            references=[await pick(mcp, doc, box, "face", normal=[1, 0, 0])]))[0]["reference"]["object"]

    # FA1 + M42: coarse then fine mesh (convergence check)
    errors, values = {}, {}
    for size in (50, 25):
        await mcp.ok("fem_create_mesh", doc_name=doc, analysis_name=name, shape_name=box, max_element_size_mm=size)
        check, _ = await mcp.data("fem_check", doc_name=doc, analysis_name=name)
        assert check["ready"] is True and check["problems"] == [], check
        job, status = await solve(mcp, doc, name)
        assert status["status"] == "succeeded" and status["error"] is None, status
        res = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=name))[0]
        assert res["stale"] is False, res
        value = res["max_displacement_mm"]["value"]
        errors[size], values[size] = abs(value - ANALYTIC_MM), value
        assert abs(res["max_displacement_mm"]["location_mm"][0] - 1000.0) < 1e-6, res
        assert abs(math.sqrt(sum(c * c for c in res["reaction_sum_n"])) - 1000.0) < 1.0, res
        assert any(NOTE in warning for warning in res["warnings"]), res
    # M42: both meshes are within 3 % of the analytic value and agree with each other within 1 %. Monotonic approach to the
    # analytic value is not claimed: quadratic tetrahedra on a bending beam may be closer on the coarser mesh by chance.
    assert max(errors.values()) / ANALYTIC_MM < 0.03 and abs(values[25] - values[50]) / ANALYTIC_MM < 0.01, (errors, values)
    assert set(glob.glob(SCRATCH)) == dirs, "ccx/Gmsh temp directories must be removed"
    base_value = value

    # edit: stale until re-solved, then linear in the load
    await mcp.ok("fem_edit_constraint", doc_name=doc, obj_name=force, force_n=2000)
    assert (await mcp.data("fem_get_results", doc_name=doc, analysis_name=name))[0]["stale"] is True
    job, status = await solve(mcp, doc, name)
    assert status["status"] == "succeeded", status
    doubled = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=name))[0]
    assert doubled["stale"] is False and abs(doubled["max_displacement_mm"]["value"] / base_value - 2.0) < 0.01, doubled

    # aluminium: displacement scales with the modulus ratio 210000 / 70000 = 3
    await mcp.ok("fem_set_material", doc_name=doc, analysis_name=name, preset="aluminium")
    await mcp.ok("fem_edit_constraint", doc_name=doc, obj_name=force, force_n=1000)
    job, status = await solve(mcp, doc, name)
    alu = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=name))[0]
    assert abs(alu["max_displacement_mm"]["value"] / base_value - 3.0) < 0.03, alu

    await show_results(mcp, doc, name, alu)

    # FA2: running job blocks a second start; cancel stops ccx and cleans up; unknown cancel is reported
    await mcp.ok("fem_create_mesh", doc_name=doc, analysis_name=name, shape_name=box, max_element_size_mm=10)
    started, _ = await mcp.data("fem_solve", doc_name=doc, analysis_name=name)
    error = await mcp.failure("fem_solve", doc_name=doc, analysis_name=name)
    assert error["code"] == "job_running" and started["job_id"] in error["message"], error
    cancelled, _ = await mcp.data("fem_cancel_solve", doc_name=doc, job_id=started["job_id"])
    assert cancelled["status"] == "cancelled" and cancelled["cancellation"] == "cancelled", cancelled
    assert (await mcp.data("fem_cancel_solve", doc_name=doc, job_id=UNKNOWN_JOB))[0]["cancellation"] == "unknown_job"
    assert set(glob.glob(SCRATCH)) == dirs
    # missing fixed constraint -> structured precondition error, no partial state
    second = (await mcp.data("fem_create_analysis", doc_name=doc, name="Loose"))[0]["reference"]["object"]
    await mcp.ok("fem_set_material", doc_name=doc, analysis_name=second, preset="steel")
    error = await mcp.failure("fem_solve", doc_name=doc, analysis_name=second)
    assert error["code"] == "precondition_failed" and "no_fixed_constraint" in error["message"], error
    # stale face reference
    stale_face = await pick(mcp, doc, box, "face", normal=[0, 1, 0])
    await mcp.ok("fem_edit_constraint", doc_name=doc, obj_name=force, force_n=1500)      # any change bumps the revision
    error = await mcp.failure("fem_add_constraint", doc_name=doc, analysis_name=second, kind="fixed", references=[stale_face])
    assert error["code"] == "stale_selection", error
    assert set(glob.glob(SCRATCH)) == dirs

    # reopen keeps result and metadata
    await mcp.ok("fem_create_mesh", doc_name=doc, analysis_name=name, shape_name=box, max_element_size_mm=25)
    await mcp.ok("fem_edit_constraint", doc_name=doc, obj_name=force, force_n=1000)
    job, status = await solve(mcp, doc, name)
    assert status["status"] == "succeeded", status
    value = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=name))[0]["max_displacement_mm"]["value"]
    path = str(base / "SolveGate.FCStd")
    await mcp.ok("save_document_safe", doc_name=doc, path=path)
    await mcp.ok("close_document_safe", doc_name=doc, discard_changes=True)
    reopened = (await mcp.read("open_document", path=path))["name"]
    try:
        again = (await mcp.data("fem_get_results", doc_name=reopened, analysis_name=name))[0]
        assert abs(again["max_displacement_mm"]["value"] - value) < 1e-9 and again["stale"] is False, again
    finally:
        await mcp.call("close_document_safe", doc_name=reopened, discard_changes=True)
    results["fa1"] = {"steel_mm": base_value, "analytic_mm": ANALYTIC_MM, "deviation_fine": errors[25] / ANALYTIC_MM,
                      "deviation_coarse": errors[50] / ANALYTIC_MM}


async def check_flange(mcp, doc, results):
    """FA3: flange built with PartDesign (disc R50 x 10 with a bore R10), outer rim fixed, axial force on the bore.

    Plausibility only (no strength claim): reactions balance the load along the axis, nothing sideways, the peak
    displacement sits at the loaded bore, and the solid is meshed from the Body.
    """
    body = (await mcp.read("partdesign_body", doc_name=doc, name="Flange"))["name"]
    disc = (await mcp.read("create_sketch", doc_name=doc, name="DiscProfile", body_name=body))["name"]
    await mcp.ok("sketch_add_circle", doc_name=doc, sketch_name=disc, cx=0, cy=0, radius=50)
    await mcp.ok("partdesign_pad", doc_name=doc, sketch_name=disc, length=10, name="DiscPad")
    bore = (await mcp.read("create_sketch", doc_name=doc, name="BoreProfile", body_name=body, offset=10))["name"]
    await mcp.ok("sketch_add_circle", doc_name=doc, sketch_name=bore, cx=0, cy=0, radius=10)
    await mcp.ok("partdesign_hole", doc_name=doc, sketch_name=bore, diameter=20, depth=10, through_all=True, name="Bore")
    name = (await mcp.data("fem_create_analysis", doc_name=doc, name="FlangeLoad"))[0]["reference"]["object"]
    await mcp.ok("fem_set_material", doc_name=doc, analysis_name=name, preset="steel")
    rim = await pick(mcp, doc, body, "face", geometry_type="cylinder", radius={"min": 49.9, "max": 50.1})
    await mcp.ok("fem_add_constraint", doc_name=doc, analysis_name=name, kind="fixed", references=[rim])
    seam = await pick(mcp, doc, body, "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 0, 5])
    load = (await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=name, kind="force", force_n=1000, direction=seam,
                           references=[await pick(mcp, doc, body, "face", geometry_type="cylinder", radius={"min": 9.9, "max": 10.1})]))[0]
    axis_sign = load["direction_vector"][2]
    assert abs(abs(axis_sign) - 1.0) < 1e-6, load
    mesh, _ = await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=name, shape_name=body, max_element_size_mm=5)
    assert abs(mesh["volume_deviation"]) < 1e-3 and mesh["volume_elements"] > 500, mesh
    check, _ = await mcp.data("fem_check", doc_name=doc, analysis_name=name)
    assert check["ready"] is True, check
    job, status = await solve(mcp, doc, name)
    assert status["status"] == "succeeded", status
    res = (await mcp.data("fem_get_results", doc_name=doc, analysis_name=name))[0]
    reaction = res["reaction_sum_n"]
    assert abs(reaction[2] + 1000.0 * axis_sign) < 2.0, (reaction, axis_sign)          # balances the applied axial force
    assert abs(reaction[0]) < 2.0 and abs(reaction[1]) < 2.0, reaction                  # nothing sideways
    location = res["max_displacement_mm"]["location_mm"]
    assert math.hypot(location[0], location[1]) < 12.0, location                        # peak movement at the loaded bore
    assert res["max_displacement_mm"]["value"] > 0 and res["stale"] is False and any(NOTE in w for w in res["warnings"]), res
    results["fa3"] = {"reaction_sum_n": reaction, "max_displacement_mm": res["max_displacement_mm"]["value"],
                      "elements": mesh["volume_elements"]}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage15d-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
