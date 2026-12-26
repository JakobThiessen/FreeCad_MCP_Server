"""Stage 13b MCP live gate: CAM job, stock and tool controllers over real MCP stdio (no toolpath, no G-code yet).

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and an MCP host with
FREECAD_MCP_TOOLSETS=all,cam. The user's FreeCAD session is never touched; only the GUI started here is terminated, by its own PID.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage13b_cam_job.py [--port 9981]
Other runtime: set FREECAD_TEST_EXE to its FreeCAD GUI executable (e.g. C:\\FreeCAD_26.3\\bin\\FreeCAD.exe).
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
import stage12c_operations as ops  # noqa: E402  (shared isolated-GUI and MCP client helpers)

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9981
NOTE = "not machine-checked"


def close(actual, expected, tolerance=1e-6):
    assert abs(actual - expected) <= tolerance, (actual, expected)


async def object_names(mcp, doc):
    data, _ = await mcp.data("inspect_document", doc_name=doc)
    return {item["reference"]["object"] for item in data["objects"]}


async def check_operations(mcp, doc, results):
    box = (await mcp.read("part_box", length=60, width=40, height=10, name="Slab", doc_name=doc))["name"]
    job = (await mcp.data("cam_create_job", doc_name=doc, model_names=[box]))[0]["reference"]["object"]
    created, payload = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="profile",
                                      base=[{"object": box, "subelements": ["Face5"]}], side="Outside", step_down_mm=5)
    operation = created["reference"]["object"]
    path = created["operation"]["toolpath"]
    assert created["operation"]["kind"] == "profile" and created["operation"]["valid"], created
    assert abs(path["min_mm"][0] + 2.5) < 0.05 and abs(path["max_mm"][0] - 62.5) < 0.05 and abs(path["min_mm"][2]) < 0.01, path
    assert any(NOTE in warning for warning in payload["warnings"]), payload["warnings"]
    edited, _ = await mcp.data("cam_edit_operation", doc_name=doc, operation_name=operation, final_depth_mm=4)
    assert abs(edited["operation"]["toolpath"]["min_mm"][2] - 4.0) < 0.01, edited["operation"]["toolpath"]
    inspected, _ = await mcp.data("cam_inspect", doc_name=doc, job_name=job)
    assert [item["kind"] for item in inspected["job"]["operations"]] == ["profile"]
    assert (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="drilling",
                              base=[{"object": box, "subelements": ["Face5"]}]))["code"] == "invalid_reference"
    assert (await mcp.failure("cam_edit_operation", doc_name=doc, operation_name=operation))["code"] == "invalid_arguments"
    assert gate_client.rejected_by_schema(await mcp.call("cam_create_operation", doc_name=doc, job_name=job, kind="mill", base=[]))
    tags, _ = await mcp.data("cam_add_dressup", doc_name=doc, operation_name=operation, kind="tags", width_mm=6)
    assert tags["dressup"]["tag_count"] >= 3 and tags["dressup"]["toolpath"]["commands"] > 0, tags
    assert (await mcp.failure("cam_add_dressup", doc_name=doc, operation_name=operation, kind="ramp_entry", width_mm=3))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_add_dressup", doc_name=doc, operation_name=operation, kind="ramp_entry"))["code"] == "precondition_failed"
    assert gate_client.rejected_by_schema(await mcp.call("cam_add_dressup", doc_name=doc, operation_name=operation, kind="drag_knife"))
    results["dressup_commands"] = tags["dressup"]["toolpath"]["commands"]
    checked, _ = await mcp.data("cam_check", doc_name=doc, job_name=job)
    assert checked["ok"] and {"feed_zero", "spindle_speed_zero", "operation_wrapped"} <= {item["code"] for item in checked["issues"]}, checked
    controller = (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["tool_controllers"][0]["reference"]["object"]
    await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=controller, spindle_speed_rpm=10000,
                   horizontal_feed_mm_min=800, vertical_feed_mm_min=300)
    with tempfile.TemporaryDirectory(prefix="cam13d-gate-") as directory:
        target = str(Path(directory) / "slab.nc")
        exported, export_payload = await mcp.data("cam_export_gcode", doc_name=doc, job_name=job, path=target)
        analysis = exported["analysis"]
        cut = analysis["cutting_bounding_box_mm"]
        assert abs(cut["min"][0] + 2.5) < 0.05 and abs(cut["max"][1] - 42.5) < 0.05 and abs(cut["min"][2] - 4.0) < 0.01, cut
        assert analysis["feed_mm_min"]["max"] == 800.0 and analysis["spindle_rpm"]["max"] == 10000.0, analysis
        assert any("not machine-checked" in warning for warning in export_payload["warnings"]), export_payload["warnings"]
        assert (await mcp.failure("cam_export_gcode", doc_name=doc, job_name=job, path=target))["code"] == "file_exists"
        assert (await mcp.failure("cam_export_gcode", doc_name=doc, job_name=job, path="relative.nc"))["code"] == "invalid_arguments"
        again, _ = await mcp.data("cam_analyze_gcode", path=target)
        assert again["analysis"]["cutting_length_mm"] == analysis["cutting_length_mm"], again
        assert (await mcp.failure("cam_analyze_gcode", path=str(Path(directory) / "none.nc")))["code"] == "file_not_found"
        results["gcode_cutting_length_mm"] = analysis["cutting_length_mm"]
    preview, _ = await mcp.data("cam_delete", doc_name=doc, obj_name=operation)
    assert tags["reference"]["object"] in preview["would_delete"], preview
    assert preview["kind"] == "operation" and operation in preview["would_delete"], preview
    await mcp.data("cam_delete", doc_name=doc, obj_name=operation, confirmed_objects=preview["would_delete"])
    assert (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["operations"] == []
    results["operation_path"] = path


async def check_job(mcp, doc, base, results):
    box = (await mcp.read("part_box", length=60, width=40, height=10, name="Plate", doc_name=doc))["name"]
    baseline = await object_names(mcp, doc)
    created, payload = await mcp.data("cam_create_job", doc_name=doc, model_names=[box], name="Mill")
    job = created["reference"]["object"]
    summary = created["job"]
    assert (summary["label"], summary["postprocessor"], summary["stock"]["kind"]) == ("Mill", "grbl", "from_base"), summary
    assert summary["stock"]["bounding_box_mm"] == {"min": [-1.0, -1.0, -1.0], "max": [61.0, 41.0, 11.0]}, summary["stock"]
    assert any(NOTE in warning for warning in payload["warnings"]) and any("spindle speed or feed 0" in warning for warning in payload["warnings"])
    assert len(summary["tool_controllers"]) == 1 and summary["operations"] == []

    box_stock, _ = await mcp.data("cam_edit_job", doc_name=doc, job_name=job, stock_kind="box", length_mm=70, width_mm=50, height_mm=12,
                                  clearance_height_offset_mm=8, safe_height_offset_mm=5)
    assert box_stock["job"]["stock"]["bounding_box_mm"] == {"min": [0.0, 0.0, 0.0], "max": [70.0, 50.0, 12.0]}, box_stock["job"]["stock"]
    assert (box_stock["job"]["clearance_height_offset_mm"], box_stock["job"]["safe_height_offset_mm"]) == (8.0, 5.0)
    cylinder, _ = await mcp.data("cam_edit_job", doc_name=doc, job_name=job, stock_kind="cylinder", radius_mm=25, height_mm=12)
    assert cylinder["job"]["stock"]["bounding_box_mm"] == {"min": [5.0, -5.0, 0.0], "max": [55.0, 45.0, 12.0]}
    base_stock, _ = await mcp.data("cam_edit_job", doc_name=doc, job_name=job, stock_kind="from_base", margin_mm=2)
    assert base_stock["job"]["stock"]["bounding_box_mm"] == {"min": [-2.0, -2.0, -2.0], "max": [62.0, 42.0, 12.0]}

    rough, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="endmill", diameter_mm=6, flutes=2,
                              spindle_speed_rpm=12000, horizontal_feed_mm_min=900, vertical_feed_mm_min=300)
    controller = rough["reference"]["object"]
    values = rough["controller"]
    assert (values["tool_number"], values["spindle_speed_rpm"], values["horizontal_feed_mm_min"], values["vertical_feed_mm_min"]) == (2, 12000.0, 900.0, 300.0)
    assert (values["tool"]["diameter_mm"], values["tool"]["flutes"], values["tool"]["shape"]) == (6.0, 2, "endmill")
    drill, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="drill", diameter_mm=4, tool_number=10)
    assert drill["controller"]["tool_number"] == 10 and drill["controller"]["tool"]["shape"] == "drill"
    edited, _ = await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=controller, tool_number=3,
                               spindle_speed_rpm=9000, horizontal_feed_mm_min=700)
    assert (edited["controller"]["tool"]["diameter_mm"], edited["controller"]["tool_number"], edited["controller"]["horizontal_feed_mm_min"]) == (6.0, 3, 700.0)

    # structured errors, no partial model; schema errors are protocol-level
    names_before = await object_names(mcp, doc)
    assert (await mcp.failure("cam_create_job", doc_name=doc, model_names=[box], post="nope"))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_create_job", doc_name=doc, model_names=["Missing"]))["code"] == "object_not_found"
    assert (await mcp.failure("cam_create_tool_controller", doc_name=doc, job_name=job, tool_number=10))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_edit_tool_controller", doc_name=doc, controller_name=controller, tool_number=10))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_edit_job", doc_name=doc, job_name=job))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_inspect", doc_name=doc, job_name=box))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_delete", doc_name=doc, obj_name=box))["code"] == "invalid_arguments"
    for tool, arguments in (("cam_create_job", {"doc_name": doc, "model_names": [box], "stock_kind": "sphere"}),
                            ("cam_create_job", {"doc_name": doc, "model_names": []}),
                            ("cam_create_tool_controller", {"doc_name": doc, "job_name": job, "horizontal_feed_mm_min": 0}),
                            ("cam_create_tool_controller", {"doc_name": doc, "job_name": job, "tool_type": "vbit"})):
        assert gate_client.rejected_by_schema(await mcp.call(tool, **arguments)), (tool, arguments)
    assert await object_names(mcp, doc) == names_before

    inspected, _ = await mcp.data("cam_inspect", doc_name=doc, job_name=job)
    assert sorted(item["tool_number"] for item in inspected["job"]["tool_controllers"]) == [1, 3, 10], inspected["job"]["tool_controllers"]

    # undo/redo of a job edit (FreeCAD CAM refuses to delete controllers and stock on undo of their creation, so those are not
    # undone; use cam_delete for them)
    third, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, diameter_mm=3)
    extra = third["reference"]["object"]
    await mcp.data("cam_edit_job", doc_name=doc, job_name=job, safe_height_offset_mm=9)
    assert (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["safe_height_offset_mm"] == 9.0
    await mcp.ok("undo", doc_name=doc)
    assert (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["safe_height_offset_mm"] == 5.0
    await mcp.ok("redo", doc_name=doc)
    assert (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["safe_height_offset_mm"] == 9.0

    # save, close, reopen
    path = str(Path(base) / "cam13b.FCStd")
    await mcp.data("save_document_safe", doc_name=doc, path=path)
    await mcp.data("close_document_safe", doc_name=doc)
    doc = (await mcp.read("open_document", path=path))["name"]
    again, _ = await mcp.data("cam_inspect", doc_name=doc, job_name=job)
    assert (again["job"]["label"], again["job"]["postprocessor"], again["job"]["stock"]["kind"]) == ("Mill", "grbl", "from_base")
    reopened = {item["tool_number"]: item for item in again["job"]["tool_controllers"]}
    assert sorted(reopened) == [1, 3, 10, 11], sorted(reopened)
    close(reopened[3]["tool"]["diameter_mm"], 6.0)
    close(reopened[3]["horizontal_feed_mm_min"], 700.0, 1e-4)

    # deletion: preview first, wrong set refused, controller then whole job; the machined box survives
    preview, _ = await mcp.data("cam_delete", doc_name=doc, obj_name=extra)
    assert preview["kind"] == "controller" and extra in preview["would_delete"], preview
    assert (await mcp.failure("cam_delete", doc_name=doc, obj_name=extra, confirmed_objects=[extra]))["code"] == "confirmation_required"
    await mcp.data("cam_delete", doc_name=doc, obj_name=extra, confirmed_objects=preview["would_delete"])
    assert extra not in await object_names(mcp, doc)
    job_preview, _ = await mcp.data("cam_delete", doc_name=doc, obj_name=job)
    assert job_preview["kind"] == "job" and box not in job_preview["would_delete"], job_preview
    await mcp.data("cam_delete", doc_name=doc, obj_name=job, confirmed_objects=job_preview["would_delete"])
    remaining = await object_names(mcp, doc)
    assert box in remaining and job not in remaining
    assert all(name == box or name in baseline or name.startswith("Stock") for name in remaining), remaining - baseline
    results["job_gate"] = {"controllers": [1, 3, 10], "deleted_with_job": job_preview["count"]}
    return doc


async def gate(base):
    gui = ops.Gui("cam13b", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,cam") as mcp:
            names = [tool.name for tool in (await mcp.session.list_tools()).tools]
            assert len(names) == 232, len(names)
            cam_tools = {"cam_create_job", "cam_inspect", "cam_edit_job", "cam_create_tool_controller", "cam_edit_tool_controller", "cam_delete",
                         "cam_create_operation", "cam_edit_operation", "cam_add_dressup", "cam_edit_dressup",
                         "cam_check", "cam_export_gcode", "cam_analyze_gcode"}
            assert cam_tools == {name for name in names if name.startswith("cam_")}, names
            results["tools"] = len(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            cam = capabilities["cam_runtime"]
            assert cam["stage"] in ("13b", "13c", "13d") and cam["usable"] is True and cam_tools <= set(cam["operations"]), cam
            doc = (await mcp.read("create_document", name="CamGate"))["name"]
            try:
                doc = await check_job(mcp, doc, base, results)
            finally:
                await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)
            doc = (await mcp.read("create_document", name="CamOps"))["name"]
            try:
                await check_operations(mcp, doc, results)
            finally:
                await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)
            raw = await mcp.call("execute_python", code="result = 1")
            assert raw.is_error, raw
        results["success"] = True
    finally:
        gui.kill()
    return results


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage13b-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
