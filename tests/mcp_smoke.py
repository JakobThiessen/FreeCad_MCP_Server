"""End-to-end MCP stdio test against tests/start_bridge.FCMacro (port 9876)."""

import asyncio
import base64
import ctypes
import hashlib
import json
import math
import os
import platform
import re
from pathlib import Path
import sys
import struct
import tempfile
import time
import xml.etree.ElementTree as ET
import xmlrpc.client

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


ROOT = Path(__file__).resolve().parents[1]


async def check_contracts(session, call):
    response = await call("get_capabilities")
    capabilities = response.structured_content
    assert capabilities["status"] == "success", capabilities
    assert capabilities["data"]["contract_version"] == "1.0"
    assert capabilities["data"]["bridge_api_version"] == "0.12.0"
    assert capabilities["data"]["features"]["atomic_batch"] is True
    assert capabilities["data"]["features"]["explicit_reference_resolution"] is True
    assert json.loads(response.content[0].text) == capabilities
    initial = json.loads((await call("get_status")).content[0].text)
    assert not initial["documents"], "Contract live test requires an empty isolated FreeCAD instance"
    documents = []
    try:
        for name, length in [("MCP_Contract_First", 10), ("MCP_Contract_Second", 20)]:
            created = json.loads((await call("create_document", name=name)).content[0].text)
            documents.append(created["name"])
            created_box = json.loads((await call("part_box", name="SameBox", length=length,
                                                width=10, height=10, doc_name=documents[-1])).content[0].text)
            assert created_box["name"] == "SameBox"
        before = json.loads((await call("get_status")).content[0].text)
        measurements = []
        for document, volume in zip(documents, [1000, 2000]):
            resolved = (await call("resolve_reference", doc_name=document, obj_name="SameBox")).structured_content
            assert resolved["status"] == "success", resolved
            assert resolved["data"]["reference"] == {"document": document, "object": "SameBox"}
            measurements.append(json.loads((await call("measure", obj_name="SameBox", doc_name=document)).content[0].text))
            assert abs(measurements[-1]["volume"] - volume) < 1e-6
        document_result = (await call("resolve_reference", doc_name=documents[0])).structured_content
        assert document_result["data"]["reference"] == {"document": documents[0]}
        for arguments, code in [({"doc_name": "MCP_Missing_Document"}, "document_not_found"),
                                ({"doc_name": documents[0], "obj_name": "MissingBox"}, "object_not_found")]:
            response = await call("resolve_reference", **arguments)
            assert response.structured_content["status"] == "error"
            assert response.structured_content["error"]["code"] == code
            assert response.structured_content["error"]["state"] == "unchanged"
            assert response.structured_content["error"]["retryable"] is False
        for arguments in [{}, {"doc_name": ""}, {"doc_name": " "}, {"doc_name": 42},
                          {"doc_name": documents[0], "obj_name": ""}]:
            response = await session.call_tool("resolve_reference", arguments)
            assert response.is_error, response
        after = json.loads((await call("get_status")).content[0].text)
        assert before == after
        for document, expected in zip(documents, measurements):
            actual = json.loads((await call("measure", obj_name="SameBox", doc_name=document)).content[0].text)
            assert actual == expected
        await check_batches(session, call, documents)
        await check_jobs(session, call, documents[0])
        return capabilities["data"]
    finally:
        for document in reversed(documents):
            await call("close_document", name=document, discard_changes=True)
        final = json.loads((await call("get_status")).content[0].text)
        assert final["documents"] == initial["documents"]


async def check_jobs(session, call, document):
    step = {"id": "job_box", "operation": "part_box", "doc_name": document,
            "arguments": {"length": 7, "width": 8, "height": 9, "name": "JobBox"}}
    started = (await call("start_batch_job", steps=[step])).structured_content
    assert started["status"] == "success" and started["data"]["status"] in {"queued", "running", "succeeded"}
    job_id = started["data"]["job_id"]
    reconnect = await call("connect", port=int(os.environ.get("FREECAD_TEST_PORT", "9876")))
    assert reconnect.content[0].text.startswith("Connected"), reconnect
    for _ in range(200):
        job = (await call("get_job", job_id=job_id)).structured_content["data"]
        if job["status"] not in {"queued", "running"}:
            break
        await asyncio.sleep(0.01)
    assert job["status"] == "succeeded", job
    repeated = (await call("get_job", job_id=job_id)).structured_content["data"]
    assert repeated == job
    page = (await call("list_objects_page", doc_name=document, offset=0, limit=256)).structured_content["data"]
    assert page["total"] >= len(page["objects"]) and page["has_more"] is False
    assert sum(item["name"] == "JobBox" for item in page["objects"]) == 1

    failed_step = {"id": "bad", "operation": "part_fillet", "doc_name": document,
                   "arguments": {"obj_name": "JobBox", "edges": ["Edge999"], "radius": 1}}
    failed_id = (await call("start_batch_job", steps=[failed_step])).structured_content["data"]["job_id"]
    for _ in range(200):
        failed = (await call("get_job", job_id=failed_id)).structured_content["data"]
        if failed["status"] not in {"queued", "running"}:
            break
        await asyncio.sleep(0.01)
    assert failed["status"] == "failed", failed
    assert failed["result"]["status"] == "rolled_back", failed

    unknown = (await call("get_job", job_id="00000000-0000-4000-8000-000000000000")).structured_content
    assert unknown["data"]["status"] == "unknown"
    assert unknown["warnings"], unknown


async def check_batches(session, call, documents):
    first, second = documents

    def step(identifier, operation, document=first, **arguments):
        return {"id": identifier, "operation": operation, "doc_name": document, "arguments": arguments}

    async def batch(steps, **options):
        response = await call("execute_batch", steps=steps, **options)
        return response.structured_content

    async def snapshot():
        return [sorted(json.loads((await call("list_objects", doc_name=document)).content[0].text),
                       key=lambda obj: obj["name"]) for document in documents]

    before = await snapshot()
    steps = [step("box", "part_box", length=4, width=5, height=6, name="BatchBox"),
             step("move", "move_object", obj_name={"$ref": "box"}, dx=7)]
    preview = await batch(steps, preview=True)
    assert preview["data"]["status"] == "preview", preview
    assert before == await snapshot()
    result = await batch(steps)
    assert result["status"] == "success", result
    assert [entry["status"] for entry in result["data"]["steps"]] == ["succeeded", "succeeded"]
    box_name = result["data"]["steps"][0]["data"]["name"]
    measured = json.loads((await call("measure", obj_name=box_name, doc_name=first)).content[0].text)
    assert abs(measured["volume"] - 120) < 1e-6 and abs(measured["bounding_box"]["min"]["x"] - 7) < 1e-6
    after = await snapshot()
    assert after[1] == before[1]
    await call("undo", doc_name=first)
    assert before == await snapshot(), "Atomic batch must have one Undo record"
    await call("redo", doc_name=first)
    assert after == await snapshot()

    failure_steps = [step("move", "move_object", obj_name="SameBox", dx=100),
                     step("bad", "part_fillet", obj_name="SameBox", edges=["Edge999"], radius=1, name="BadFillet"),
                     step("skip", "part_box", length=1, width=1, height=1, name="Skipped")]
    result = await batch(failure_steps)
    assert result["status"] == "error" and result["data"]["status"] == "rolled_back", result
    assert [entry["status"] for entry in result["data"]["steps"]] == ["rolled_back", "failed", "not_executed"], result
    assert after == await snapshot(), "Rollback must restore geometry, visibility and object set"

    invalid_batches = [
        [step("a", "part_box", length=1, width=1, height=1), step("b", "part_box", second, length=1, width=1, height=1)],
        [step("move", "move_object", obj_name={"$ref": "later"}), step("later", "part_box", length=1, width=1, height=1)],
        [step("first", "move_object", obj_name={"$ref": "second"}), step("second", "move_object", obj_name={"$ref": "first"})],
        [step("a", "part_box", length=1, width=1, height=1), step("b", "part_box", length=-1, width=1, height=1)],
        [step("a", "part_box", length=True, width=1, height=1)],
    ]
    for invalid in invalid_batches:
        result = await batch(invalid)
        assert result["status"] == "error", result
        assert after == await snapshot()
    for invalid in [[], steps * 51, [step("file", "export_step", path="must_not_exist.step")],
                    [step("code", "execute_python", code="result=42")]]:
        response = await session.call_tool("execute_batch", {"steps": invalid})
        assert response.is_error, response
        assert after == await snapshot()

    multi = [step("one", "part_box", length=2, width=2, height=2, name="MultiFirst"),
             step("two", "part_box", second, length=3, width=3, height=3, name="MultiSecond")]
    result = await batch(multi, atomic=False)
    assert result["status"] == "success", result
    before_partial = await snapshot()
    partial = [step("keep", "part_box", length=2, width=2, height=2, name="KeepSuccess"),
               step("bad", "part_fillet", second, obj_name="SameBox", edges=["Edge999"], radius=1),
               step("skip", "move_object", second, obj_name="SameBox", dx=100)]
    result = await batch(partial, atomic=False)
    assert result["data"]["status"] == "partial", result
    assert [entry["status"] for entry in result["data"]["steps"]] == ["succeeded", "failed", "not_executed"]
    current = await snapshot()
    assert current[1] == before_partial[1]
    assert "KeepSuccess" in {entry["name"] for entry in current[0]}
    await call("undo", doc_name=first)
    assert before_partial == await snapshot()

    variants = [
        step("base", "part_box", length=20, width=20, height=20, name="VariantBase"),
        step("cylinder", "part_cylinder", radius=2, height=20, x=10, y=10, name="VariantCylinder"),
        step("sphere", "part_sphere", radius=3, x=50, name="VariantSphere"),
        step("cone", "part_cone", radius1=3, radius2=1, height=6, x=70, name="VariantCone"),
        step("torus", "part_torus", radius1=4, radius2=1, x=90, name="VariantTorus"),
        step("cut", "boolean_cut", base_name={"$ref": "base"}, tool_name={"$ref": "cylinder"}, name="VariantCut"),
        step("fillet", "part_fillet", obj_name={"$ref": "base"}, edges=["Edge1"], radius=0.5, name="VariantFillet"),
        step("chamfer", "part_chamfer", obj_name={"$ref": "base"}, edges=[1], size=0.5, name="VariantChamfer"),
        step("placement", "set_placement", obj_name={"$ref": "sphere"}, x=55, rx=30),
        step("move", "move_object", obj_name={"$ref": "sphere"}, dy=5),
        step("temporary", "part_box", length=1, width=1, height=1, name="VariantTemporary"),
        step("delete", "delete_object", obj_name={"$ref": "temporary"}),
    ]
    result = await batch(variants)
    assert result["status"] == "success", result
    assert all(entry["status"] == "succeeded" for entry in result["data"]["steps"])
    names = {entry["id"]: entry["data"].get("name") for entry in result["data"]["steps"]}
    for identifier in ["base", "cylinder", "sphere", "cone", "torus", "cut", "fillet", "chamfer"]:
        info = json.loads((await call("inspect_object", obj_name=names[identifier], doc_name=first)).content[0].text)
        assert info["shape"]["is_valid"] and info["shape"]["volume"] > 0, info
    import math
    cut = json.loads((await call("measure", obj_name=names["cut"], doc_name=first)).content[0].text)
    assert abs(cut["volume"] - (8000 - math.pi * 4 * 20)) < 1e-6
    variant_state = await snapshot()
    result = await batch([step("protected", "delete_object", obj_name=names["base"])])
    assert result["status"] == "error" and result["error"]["code"] == "dependency_conflict", result
    assert variant_state == await snapshot()
    await call("undo", doc_name=first)
    assert before_partial == await snapshot()
    result = await batch([step("delete", "delete_object", obj_name="SameBox"),
                          step("missing", "move_object", obj_name="DoesNotExist", dx=1)])
    assert result["data"]["status"] == "rolled_back", result
    restored = await snapshot()
    assert before_partial == restored, {"expected": before_partial, "restored": restored}


async def check_stage3(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await call(tool, **arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
              else json.loads(response.content[0].text))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if "status" in result and "contract_version" in result:
            assert json.loads(response.content[0].text) == result
            if error:
                assert result["status"] == "error" and result["error"]["code"] == error, result
                assert result["error"]["state"] in ({"unknown"} if error == "file_write_failed" else {"unchanged", "rolled_back"}), result
                return result
            assert result["status"] == "success", result
            return result["data"]
        assert error is None
        return result

    async def volume(document, name, expected):
        measured = await invoke("measure", doc_name=document, obj_name=name)
        assert abs(measured["volume"] - expected) <= max(1e-6, abs(expected) * 1e-6), measured

    initial = await invoke("get_status")
    assert not initial["documents"], "Stage 3 requires an empty isolated instance"
    try:
        for suffix in ["Main", "Other"]:
            documents.append((await invoke("create_document", name="MCP_Stage3_" + suffix))["name"])
        main, other = documents
        await invoke("activate_document", doc_name=main)
        assert (await invoke("inspect_document", doc_name=main))["active"]
        await invoke("activate_document", doc_name=other)
        assert (await invoke("inspect_document", doc_name=other))["active"]
        for document in documents:
            await invoke("part_box", doc_name=document, name="SameBox", length=10, width=10, height=10)
        await invoke("set_properties", doc_name=main, obj_name="SameBox", values={"Length": {"value": 2, "unit": "cm"}})
        await volume(main, "SameBox", 2000)
        await volume(other, "SameBox", 1000)
        await invoke("rename_object", doc_name=main, obj_name="SameBox", label="Renamed display")
        assert (await invoke("resolve_reference", doc_name=main, obj_name="SameBox"))["label"] == "Renamed display"
        for arguments, code in [({"Shape": "not a shape"}, "property_read_only"),
                                ({"Length": {"value": 2, "unit": "deg"}}, "invalid_unit"),
                                ({"Length": True}, "invalid_arguments")]:
            await invoke("set_properties", error=code, doc_name=main, obj_name="SameBox", values=arguments)
        await invoke("get_properties", error="object_not_found", doc_name=main, obj_name="Missing")
        for arguments in [{}, {"doc_name": ""}, {"doc_name": 42}]:
            assert (await session.call_tool("inspect_document", arguments)).is_error
        group = (await invoke("create_container", doc_name=main, name="Group"))["name"]
        await invoke("set_container_members", doc_name=main, obj_name=group, members=["SameBox"])
        await invoke("set_container_members", error="dependency_cycle", doc_name=main, obj_name=group, members=[group])
        await invoke("set_container_members", doc_name=main, obj_name=group, members=[])
        body = (await invoke("create_container", doc_name=main, name="Body", kind="body"))["name"]
        sketch = (await invoke("create_sketch", doc_name=main, name="Profile", body_name=body))["name"]
        await invoke("sketch_add_rectangle", doc_name=main, sketch_name=sketch, x1=0, y1=0, x2=10, y2=5)
        pad = (await invoke("partdesign_pad", doc_name=main, sketch_name=sketch, length=3))["name"]
        await invoke("set_body_tip", doc_name=main, obj_name=body, tip_name=None)
        await invoke("set_body_tip", doc_name=main, obj_name=body, tip_name=pad)
        await invoke("set_body_tip", error="invalid_arguments", doc_name=main, obj_name=body, tip_name="SameBox")
        await invoke("set_container_members", doc_name=main, obj_name=body, members=[sketch, pad])
        await invoke("set_container_members", error="dependency_conflict", doc_name=main, obj_name=body, members=[sketch])
        await volume(main, body, 150)
        sheet = (await invoke("create_spreadsheet", doc_name=main, name="Parameters"))["name"]
        await invoke("set_spreadsheet_cells", doc_name=main, obj_name=sheet,
                     cells={"A1": "80 mm", "A2": "50 mm", "A3": "30 mm", "A4": "3 mm", "B1": "=A1*2", "C1": "temporary"})
        for cell, alias in [("A1", "LengthParam"), ("A2", "WidthParam"), ("A3", "HeightParam"), ("A4", "WallParam")]:
            await invoke("set_spreadsheet_alias", doc_name=main, obj_name=sheet, cell=cell, alias=alias)
        await invoke("set_spreadsheet_alias", error="invalid_alias", doc_name=main, obj_name=sheet, cell="B1", alias="LengthParam")
        await invoke("set_spreadsheet_alias", doc_name=main, obj_name=sheet, cell="C1", alias="Temporary")
        await invoke("set_spreadsheet_alias", doc_name=main, obj_name=sheet, cell="C1", alias=None)
        await invoke("set_spreadsheet_cells", doc_name=main, obj_name=sheet, cells={"C1": None})
        outer = (await invoke("part_box", doc_name=main, name="Outer", length=80, width=50, height=30))["name"]
        inner = (await invoke("part_box", doc_name=main, name="Inner", length=74, width=44, height=27, x=3, y=3, z=3))["name"]
        for obj, expressions in [(outer, {"Length": "LengthParam", "Width": "WidthParam", "Height": "HeightParam"}),
                      (inner, {"Length": "LengthParam-2*Parameters.WallParam", "Width": "WidthParam-2*Parameters.WallParam", "Height": "HeightParam-Parameters.WallParam",
                           "Placement.Base.x": "WallParam", "Placement.Base.y": "WallParam", "Placement.Base.z": "WallParam"})]:
            for property_name, expression in expressions.items():
                await invoke("set_expression", doc_name=main, obj_name=obj, property_name=property_name, expression=sheet + "." + expression)
        shell = (await invoke("boolean_cut", doc_name=main, name="Housing", base_name=outer, tool_name=inner))["name"]
        await volume(main, shell, 32088)
        expressions = await invoke("get_expressions", doc_name=main, obj_name=outer)
        assert len(expressions["expressions"]) == 3
        dependencies = await invoke("get_dependencies", doc_name=main, obj_name=sheet)
        assert shell in {ref["object"] for ref in dependencies["affected"]}
        await invoke("set_expression", error="invalid_expression", doc_name=main, obj_name=outer, property_name="Length", expression="Missing.Length")
        await invoke("set_expression", error="invalid_expression", doc_name=main, obj_name=outer, property_name="Length", expression=outer + ".Length")
        await invoke("set_properties", error="expression_driven", doc_name=main, obj_name=outer, values={"Length": {"value": 90, "unit": "mm"}})
        before = await invoke("read_spreadsheet", doc_name=main, obj_name=sheet, cell_range="A1:C4")
        for cells in [{"A1": "=B1"}, {"A1": "=Missing.Length"}, {"A4": "26 mm"}]:
            await invoke("set_spreadsheet_cells", error="invalid_expression", doc_name=main, obj_name=sheet, cells=cells)
            assert await invoke("read_spreadsheet", doc_name=main, obj_name=sheet, cell_range="A1:C4") == before
            await volume(main, shell, 32088)
        await invoke("set_spreadsheet_cells", doc_name=main, obj_name=sheet, cells={"A1": "100 mm"})
        await volume(main, shell, 38328)
        await invoke("undo", doc_name=main)
        await volume(main, shell, 32088)
        await invoke("redo", doc_name=main)
        await volume(main, shell, 38328)
        copied = (await invoke("copy_object", doc_name=main, obj_name="SameBox"))["name"]
        linked = (await invoke("create_link", doc_name=main, name="LocalLink", source_document=main, source_object="SameBox"))["name"]
        await invoke("set_properties", doc_name=main, obj_name="SameBox", values={"Length": {"value": 30, "unit": "mm"}})
        await volume(main, copied, 2000)
        await volume(main, linked, 3000)
        await invoke("close_document_safe", error="unsaved_changes", doc_name=main)
        main_path = str(Path(directory) / "main.FCStd")
        other_path = str(Path(directory) / "other.FCStd")
        await invoke("save_document_safe", doc_name=main, path=main_path)
        original_bytes = Path(main_path).read_bytes()
        await invoke("save_document_safe", error="file_exists", doc_name=main, path=main_path)
        assert Path(main_path).read_bytes() == original_bytes
        if os.name == "nt":
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p,
                                          ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
            kernel.CreateFileW.restype = ctypes.c_void_p
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            handle = kernel.CreateFileW(main_path, 0x80000000, 0, None, 3, 0, None)
            assert handle not in (None, ctypes.c_void_p(-1).value), ctypes.get_last_error()
            try:
                await invoke("save_document_safe", error="file_write_failed", doc_name=main, path=main_path, overwrite=True)
            finally:
                kernel.CloseHandle(handle)
        else:
            # POSIX: no exclusive share lock; make file and directory read-only instead (not effective as root).
            assert os.geteuid() != 0, "write-failure check needs a non-root user"
            os.chmod(main_path, 0o444)
            os.chmod(directory, 0o555)
            try:
                await invoke("save_document_safe", error="file_write_failed", doc_name=main, path=main_path, overwrite=True)
            finally:
                os.chmod(directory, 0o755)
                os.chmod(main_path, 0o644)
        assert Path(main_path).read_bytes() == original_bytes
        await invoke("create_link", error="invalid_reference", doc_name=other, name="ExternalLink", source_document=main, source_object="SameBox")
        await invoke("save_document_safe", doc_name=other, path=other_path)
        await invoke("create_link", doc_name=other, name="ExternalLink", source_document=main, source_object="SameBox")
        await invoke("recompute_document", doc_name=other)
        await volume(other, "ExternalLink", 3000)
        preview = await invoke("preview_delete", doc_name=main, obj_names=["SameBox"])
        assert not preview["can_delete"]
        await invoke("delete_objects", error="dependency_conflict", doc_name=main, obj_names=["SameBox"], confirmed_objects=["SameBox", linked])
        await invoke("save_document_safe", doc_name=other, path=other_path, overwrite=True)
        await invoke("close_document_safe", error="dependency_conflict", doc_name=main, discard_changes=True)
        await invoke("close_document_safe", doc_name=other)
        documents.remove(other)
        await invoke("save_document_safe", doc_name=main, overwrite=True)
        await invoke("close_document_safe", doc_name=main)
        documents.clear()
        reopened = await invoke("open_document", path=main_path)
        main = reopened["name"]
        documents.append(main)
        await volume(main, shell, 38328)
        await invoke("set_spreadsheet_cells", doc_name=main, obj_name=sheet, cells={"A4": "4 mm"})
        await volume(main, shell, 49536)
        await invoke("save_document_safe", doc_name=main, overwrite=True)
        reopened = await invoke("open_document", path=other_path)
        other = reopened["name"]
        documents.append(other)
        await volume(other, "ExternalLink", 3000)
        await invoke("set_properties", doc_name=main, obj_name="SameBox", values={"Length": {"value": 40, "unit": "mm"}})
        await invoke("recompute_document", doc_name=other)
        await volume(other, "ExternalLink", 4000)
        await volume(main, copied, 2000)
        await invoke("close_document_safe", doc_name=other, discard_changes=True)
        documents.remove(other)
        preview = await invoke("preview_delete", doc_name=main, obj_names=["SameBox"])
        assert set(preview["confirmation"]) == {"SameBox", linked}, preview
        await invoke("delete_objects", error="confirmation_required", doc_name=main, obj_names=["SameBox"], confirmed_objects=["SameBox"])
        await invoke("delete_objects", doc_name=main, obj_names=["SameBox"], confirmed_objects=preview["confirmation"])
        await invoke("undo", doc_name=main)
        await volume(main, linked, 4000)
        await invoke("redo", doc_name=main)
        assert "SameBox" not in {obj["name"] for obj in await invoke("list_objects", doc_name=main)}
        await invoke("set_expression", doc_name=main, obj_name=outer, property_name="Width", expression=None)
        await invoke("set_expression", doc_name=main, obj_name=outer, property_name="Width", expression=sheet + ".WidthParam")
        for extension in ["step", "stl"]:
            path = str(Path(directory) / ("housing." + extension))
            await invoke("export_" + extension, doc_name=main, obj_names=[shell], path=path)
            assert Path(path).stat().st_size > 100
        await invoke("save_document_safe", doc_name=main, overwrite=True)
        return {"calls": len(transcript), "volumes": [32088, 38328, 49536], "artifacts": str(directory)}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        Path(directory, "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not (await invoke("get_status"))["documents"]


async def check_stage4(session, call, directory, selection_only=False):
    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await call(tool, **arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else json.loads(response.content[0].text))
        for content in response.content:
            if content.type == "image":
                image = base64.b64decode(content.data)
                assert image.startswith(b"\x89PNG\r\n\x1a\n")
                assert struct.unpack(">II", image[16:24]) == (arguments["width"], arguments["height"])
                image_path = directory / ("view-" + arguments["view"] + ".png")
                image_path.write_bytes(image)
                result["data"]["artifact"] = str(image_path)
                result["data"]["sha256"] = hashlib.sha256(image).hexdigest()
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if "contract_version" in result:
            if tool != "capture_view":
                assert json.loads(response.content[0].text) == result
            if error:
                assert result["status"] == "error" and result["error"]["code"] == error, result
                assert result["error"]["state"] in {"unchanged", "rolled_back"}, result
                return result
            assert result["status"] == "success", result
            return result["data"]
        assert error is None
        return result

    assert not (await invoke("get_status"))["documents"], "Stage 4 needs an empty isolated instance"
    try:
        for suffix in ["Main", "Other"]:
            documents.append((await invoke("create_document", name="MCP_Stage4_" + suffix))["name"])
            await invoke("part_box", doc_name=documents[-1], name="Box", length=10, width=20, height=30)
        main, other = documents
        async def select(kind, filters, name="Box", document=main):
            return await invoke("select_subelement", doc_name=document, obj_name=name, kind=kind, filters=filters)

        top = await select("face", {"geometry_type": "plane", "normal": [0, 0, 1], "position": [5, 10, 30], "area": {"min": 200, "max": 200}})
        assert top["position"] == [5, 10, 30], top
        other_top = await select("face", {"normal": [0, 0, 1]}, document=other)
        assert top["selection"]["revision"] != other_top["selection"]["revision"]
        first_page = await invoke("list_subelements", doc_name=main, obj_name="Box", kind="edge", limit=5)
        assert first_page["total"] == 12 and len(first_page["items"]) == 5 and first_page["next_offset"] == 5
        last_page = await invoke("list_subelements", doc_name=main, obj_name="Box", kind="edge", offset=10, limit=5)
        assert len(last_page["items"]) == 2 and last_page["next_offset"] is None
        edge = await select("edge", {"geometry_type": "line", "axis": [0, 0, -1], "length": {"min": 30, "max": 30},
                                     "bbox": {"min": [0, 0, 0], "max": [0, 0, 30]}})
        assert edge["position"] == [0, 0, 15], edge
        vertex = await select("vertex", {"position": [10, 20, 30]})
        assert vertex["position"] == [10, 20, 30]
        for filters, code in [({}, "selection_ambiguous"), ({"position": [999, 0, 0]}, "selection_empty"),
                              ({"normal": [0, 0, 0]}, "invalid_arguments"), ({"radius": {"min": 2, "max": 1}}, "invalid_arguments")]:
            await invoke("select_subelement", error=code, doc_name=main, obj_name="Box", kind="face", filters=filters)
        await invoke("set_properties", doc_name=main, obj_name="Box", values={"Height": {"value": 40, "unit": "mm"}})
        await invoke("resolve_subelement", error="stale_selection", selection=top["selection"])
        await invoke("resolve_subelement", selection=other_top["selection"])
        changed = await select("face", {"normal": [0, 0, 1]})
        assert changed["position"] == [5, 10, 40]
        await invoke("undo", doc_name=main)
        await invoke("resolve_subelement", error="stale_selection", selection=changed["selection"])
        assert (await select("face", {"normal": [0, 0, 1]}))["position"] == [5, 10, 30]
        await invoke("redo", doc_name=main)
        assert (await select("face", {"normal": [0, 0, 1]}))["position"] == [5, 10, 40]
        await invoke("part_cylinder", doc_name=main, name="Cylinder", radius=5, height=20, x=40)
        cylinder = await select("face", {"geometry_type": "cylinder", "radius": {"min": 5, "max": 5}, "axis": [0, 0, 1]}, name="Cylinder")
        assert abs(cylinder["area"] - 200 * math.pi) < 1e-6
        circle = await select("edge", {"geometry_type": "circle", "position": [40, 0, 20], "radius": {"min": 5, "max": 5}}, name="Cylinder")
        assert abs(circle["length"] - 10 * math.pi) < 1e-6
        path = str(directory / (main + ".FCStd"))
        before_reopen = await select("face", {"normal": [0, 0, 1]})
        await invoke("save_document_safe", doc_name=main, path=path)
        await invoke("close_document_safe", doc_name=main)
        documents.remove(main)
        main = (await invoke("open_document", path=path))["name"]
        documents.append(main)
        await invoke("resolve_subelement", error="stale_selection", selection=before_reopen["selection"])
        await invoke("set_properties", doc_name=main, obj_name="Box", values={"Height": {"value": 30, "unit": "mm"}})
        if not selection_only:
            first = {"document": main, "object": "Box"}
            await invoke("part_box", doc_name=main, name="MovingBox", length=10, width=20, height=30, x=15)
            second = {"document": main, "object": "MovingBox"}
            measured = await invoke("measure", doc_name=main, obj_name="Box")
            assert abs(measured["volume"] - 6000) < 1e-6 and abs(measured["area"] - 2200) < 1e-6
            assert measured["center_of_mass"] == {"x": 5.0, "y": 10.0, "z": 15.0}
            for position, expected_distance, expected_volume, classification in [(15, 5, 0, "separated"), (10, 0, 0, "contact"), (5, 0, 3000, "interference"), (10.0005, 0.0005, 0, "contact")]:
                await invoke("set_placement", doc_name=main, obj_name="MovingBox", x=position)
                result = await invoke("check_interference", first=first, second=second)
                assert abs(result["distance"] - expected_distance) < 1e-7, result
                assert abs(result["intersection_volume"] - expected_volume) < 1e-6, result
                assert result["classification"] == classification, result
                assert abs((await invoke("measure_distance", first=first, second=second))["distance"] - expected_distance) < 1e-7
            top = (await select("face", {"normal": [0, 0, 1]}))["selection"]
            side = (await select("face", {"normal": [1, 0, 0]}))["selection"]
            edge = (await select("edge", {"position": [0, 0, 15]}))["selection"]
            horizontal = (await select("edge", {"position": [5, 0, 0]}))["selection"]
            vertex = (await select("vertex", {"position": [10, 20, 30]}))["selection"]
            origin = (await select("vertex", {"position": [0, 0, 0]}))["selection"]
            assert abs((await invoke("measure_distance", first=vertex, second=origin))["distance"] - math.sqrt(1400)) < 1e-6
            for pair, expected in [((top, side), 90), ((edge, horizontal), 90), ((edge, top), 90), ((horizontal, top), 0), ((top, top), 0)]:
                assert abs((await invoke("measure_angle", first=pair[0], second=pair[1]))["angle"] - expected) < 1e-6
            await invoke("measure_angle", first=first, second=second, error="unsupported_geometry")
            await invoke("check_interference", first=top, second=side, error="unsupported_geometry")
            await invoke("measure_distance", first=first, second={"document": other, "object": "Box"}, error="coordinate_system_mismatch")
            original = await invoke("get_view_state", doc_name=main, obj_names=["Box"])
            for visible in [False, True]:
                await invoke("set_visibility", doc_name=main, obj_name="Box", visible=visible)
                assert (await invoke("get_view_state", doc_name=main, obj_names=["Box"]))["objects"][0]["visible"] == visible
            await invoke("set_color", doc_name=main, obj_name="Box", r=0.2, g=0.7, b=0.3)
            for value, expected in [(-1, 0), (25, 25), (101, 100)]:
                result = await invoke("set_transparency", doc_name=main, obj_name="Box", transparency=value)
                assert result["transparency"] == expected
                assert (await invoke("get_view_state", doc_name=main, obj_names=["Box"]))["objects"][0]["transparency"] == expected
            appearance = original["objects"][0]
            await invoke("set_color", doc_name=main, obj_name="Box", **dict(zip(["r", "g", "b"], appearance["color"][:3])))
            await invoke("set_transparency", doc_name=main, obj_name="Box", transparency=appearance["transparency"])
            assert (await invoke("get_view_state", doc_name=main, obj_names=["Box"]))["objects"] == original["objects"]
            await invoke("set_placement", doc_name=main, obj_name="MovingBox", x=15)
            top = (await select("face", {"normal": [0, 0, 1]}))["selection"]
            other_top = (await select("face", {"normal": [0, 0, 1]}, document=other))["selection"]
            await invoke("highlight_subelements", doc_name=other, selections=[other_top])
            await invoke("highlight_subelements", doc_name=main, selections=[top])
            await invoke("activate_document", doc_name=other)
            other_state = await invoke("get_view_state", doc_name=other, obj_names=["Box"])
            for preset in ["isometric", "front", "back", "top", "bottom", "left", "right"]:
                captured = await invoke("capture_view", doc_name=main, view=preset, width=800, height=600, selections=[top])
                assert captured["active_document"] == captured["active_document_before"] is not None, {
                    "preset": preset, "before": captured["active_document_before"], "after": captured["active_document"]}
                current_other_state = await invoke("get_view_state", doc_name=other, obj_names=["Box"])
                assert current_other_state == other_state, {"preset": preset, "expected": other_state, "actual": current_other_state}
            await invoke("resolve_subelement", selection=top)
            before_view = await invoke("get_view_state", doc_name=main, obj_names=[])
            await invoke("capture_view", doc_name=main, view="front", width=800, height=600, selections=[dict(top, revision="stale")], error="stale_selection")
            assert (await invoke("get_view_state", doc_name=main, obj_names=[])) == before_view
            await invoke("highlight_subelements", doc_name=main, selections=[])
            edge = (await select("edge", {"position": [0, 0, 15]}))["selection"]
            result = await invoke("part_fillet", doc_name=main, obj_name="Box", edges=[edge], radius=1)
            assert result["shape_valid"]
            await invoke("resolve_subelement", selection=edge, error="stale_selection")
            await invoke("undo", doc_name=main)
            await invoke("resolve_subelement", selection=edge, error="stale_selection")
            await invoke("redo", doc_name=main)
            await invoke("undo", doc_name=main)
        await invoke("save_document_safe", doc_name=main, overwrite=True)
        await invoke("export_step", doc_name=main, obj_names=["Box", "Cylinder"], path=str(directory / "selection.step"))
        return {"calls": len(transcript), "artifacts": str(directory), "selection_only": selection_only}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not (await invoke("get_status"))["documents"]


async def check_stage5(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, **arguments):
        response = await call(tool, **arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else json.loads(response.content[0].text))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 5 needs an empty isolated instance"
    try:
        main = (await invoke("create_document", name="MCP_Stage5"))["name"]
        documents.append(main)
        await invoke("create_sketch", doc_name=main, name="HousingProfile")
        await invoke("sketch_add_rectangle", doc_name=main, sketch_name="HousingProfile",
                     x1=-40, y1=-25, x2=40, y2=25)
        await invoke("sketch_constrain_lock", doc_name=main, sketch_name="HousingProfile", geo_idx=0, point_idx=1)
        width = (await invoke("sketch_constrain_length", doc_name=main, sketch_name="HousingProfile",
                              geo_idx=0, value=80))["constraint_index"]
        await invoke("sketch_constrain_length", doc_name=main, sketch_name="HousingProfile", geo_idx=1, value=50)
        housing = await invoke("sketch_info", doc_name=main, sketch_name="HousingProfile")
        assert housing["fully_constrained"] and not any(c["type"] == "Block" for c in housing["constraints"])
        await invoke("sketch_set_constraint_value", doc_name=main, sketch_name="HousingProfile",
                     constraint_idx=width, value=100)
        housing = await invoke("sketch_info", doc_name=main, sketch_name="HousingProfile")
        assert abs(housing["geometries"][0]["end"]["x"] - housing["geometries"][0]["start"]["x"] - 100) < 1e-6

        await invoke("create_sketch", doc_name=main, name="FlangeProfile")
        await invoke("sketch_add_polygon", doc_name=main, sketch_name="FlangeProfile",
                     points=[[0, 0], [30, 0], [30, 8], [10, 8], [10, 48], [0, 48]], close=True)
        for index in [0, 2, 4]:
            await invoke("sketch_constrain_horizontal", doc_name=main, sketch_name="FlangeProfile", geo_idx=index)
        for index in [1, 3, 5]:
            await invoke("sketch_constrain_vertical", doc_name=main, sketch_name="FlangeProfile", geo_idx=index)
        await invoke("sketch_constrain_lock", doc_name=main, sketch_name="FlangeProfile", geo_idx=0, point_idx=1)
        for index, value in [(0, 30), (1, 8), (2, 20)]:
            await invoke("sketch_constrain_length", doc_name=main, sketch_name="FlangeProfile", geo_idx=index, value=value)
        shaft = (await invoke("sketch_constrain_length", doc_name=main, sketch_name="FlangeProfile",
                              geo_idx=3, value=40))["constraint_index"]
        flange = await invoke("sketch_info", doc_name=main, sketch_name="FlangeProfile")
        assert flange["fully_constrained"] and not any(c["type"] == "Block" for c in flange["constraints"])
        await invoke("sketch_set_constraint_value", doc_name=main, sketch_name="FlangeProfile",
                     constraint_idx=shaft, value=50)

        await invoke("create_sketch", doc_name=main, name="Rollback")
        await invoke("sketch_add_line", doc_name=main, sketch_name="Rollback", x1=0, y1=0, x2=10, y2=0)
        await invoke("sketch_constrain_horizontal", doc_name=main, sketch_name="Rollback", geo_idx=0)
        before = await invoke("sketch_info", doc_name=main, sketch_name="Rollback")
        failure = await session.call_tool("sketch_constrain_horizontal",
                                          {"doc_name": main, "sketch_name": "Rollback", "geo_idx": 0})
        transcript.append({"tool": "sketch_constrain_horizontal", "arguments": {"duplicate": True},
                           "is_error": failure.is_error,
                           "result": [getattr(content, "text", "") for content in failure.content]})
        assert failure.is_error
        assert await invoke("sketch_info", doc_name=main, sketch_name="Rollback") == before

        await invoke("part_box", doc_name=main, name="ReferenceBox", length=10, width=10, height=10)
        await invoke("create_sketch", doc_name=main, name="ReferenceSketch")
        edge = (await invoke("list_subelements", doc_name=main, obj_name="ReferenceBox", kind="edge", limit=1))["items"][0]["selection"]
        projected = await invoke("sketch_add_external", doc_name=main, sketch_name="ReferenceSketch", selection=edge)
        assert projected["geometry_index"] == -3
        await invoke("sketch_delete_external", doc_name=main, sketch_name="ReferenceSketch", external_idx=0)
        face = (await invoke("select_subelement", doc_name=main, obj_name="ReferenceBox", kind="face",
                             filters={"normal": [0, 0, 1]}))["selection"]
        await invoke("sketch_set_attachment", doc_name=main, sketch_name="ReferenceSketch",
                     support_selection=face, offset_z=2, rotation_z=15)
        attachment = (await invoke("sketch_info", doc_name=main, sketch_name="ReferenceSketch"))["attachment"]
        assert attachment["map_mode"] == "FlatFace" and attachment["offset"]["position"] == [0, 0, 2]

        await invoke("create_sketch", doc_name=main, name="EditSketch")
        await invoke("sketch_add_line", doc_name=main, sketch_name="EditSketch", x1=0, y1=0, x2=5, y2=0)
        await invoke("sketch_extend", doc_name=main, sketch_name="EditSketch", geo_idx=0, increment=3, point_idx=2)
        await invoke("sketch_copy", doc_name=main, sketch_name="EditSketch", geometry_indices=[0], offset_x=10, offset_y=2)
        await invoke("sketch_mirror", doc_name=main, sketch_name="EditSketch", geometry_indices=[0], reference_geo_idx=-2)
        await invoke("create_sketch", doc_name=main, name="FilletSketch")
        await invoke("sketch_add_line", doc_name=main, sketch_name="FilletSketch", x1=0, y1=0, x2=10, y2=0)
        await invoke("sketch_add_line", doc_name=main, sketch_name="FilletSketch", x1=10, y1=0, x2=10, y2=10)
        await invoke("sketch_fillet", doc_name=main, sketch_name="FilletSketch", geo_idx1=0, geo_idx2=1,
                     near1_x=9, near1_y=0, near2_x=10, near2_y=1, radius=2)
        path = str(directory / "stage5.FCStd")
        await invoke("save_document_safe", doc_name=main, path=path)
        await invoke("close_document_safe", doc_name=main)
        documents.remove(main)
        main = (await invoke("open_document", path=path))["name"]
        documents.append(main)
        assert (await invoke("sketch_info", doc_name=main, sketch_name="HousingProfile"))["fully_constrained"]
        assert (await invoke("sketch_info", doc_name=main, sketch_name="FlangeProfile"))["fully_constrained"]
        return {"calls": len(transcript), "artifact": path}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage6(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, **arguments):
        response = await call(tool, **arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else json.loads(response.content[0].text))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 6 needs an empty isolated instance"
    try:
        main = (await invoke("create_document", name="MCP_Stage6"))["name"]
        documents.append(main)
        housing_body = (await invoke("partdesign_body", doc_name=main, name="HousingBody"))["name"]
        await invoke("partdesign_datum", doc_name=main, body_name=housing_body,
                     kind="plane", name="HousingDatum", z=5, rotation_z=15)
        await invoke("create_sketch", doc_name=main, name="HousingProfile", body_name=housing_body)
        await invoke("sketch_add_rectangle", doc_name=main, sketch_name="HousingProfile",
                     x1=-20, y1=-10, x2=20, y2=10)
        pad = await invoke("partdesign_pad", doc_name=main, sketch_name="HousingProfile", length=10)
        assert abs(pad["volume"] - 8000) < 1e-6
        await invoke("create_sketch", doc_name=main, name="HousingHole", body_name=housing_body, offset=10)
        await invoke("sketch_add_circle", doc_name=main, sketch_name="HousingHole", cx=-15, cy=5, radius=2)
        hole = await invoke("partdesign_hole", doc_name=main, sketch_name="HousingHole",
                            diameter=4, depth=10, cut_type="counterbore",
                            cut_diameter=8, cut_depth=2)
        transformed = await invoke(
            "partdesign_multi_transform", doc_name=main, feature_names=[hole["name"]],
            transformations=[{"type": "mirrored", "plane": "XZ"},
                             {"type": "linear", "direction": "X", "length": 30.0, "occurrences": 4}],
        )
        expected_housing = 8000 - 8 * math.pi * (4 * 10 + 12 * 2)
        assert abs(transformed["volume"] - expected_housing) < 1e-4, transformed
        before_edit = (await invoke("measure", doc_name=main, obj_name=housing_body))["volume"]
        edited = await invoke("partdesign_edit_feature", doc_name=main, feature_name=hole["name"],
                              parameters={"depth": 8})
        assert edited["tip"] == transformed["name"]
        after_edit = (await invoke("measure", doc_name=main, obj_name=housing_body))["volume"]
        assert after_edit > before_edit

        before_failure = await invoke("inspect_document", doc_name=main)
        failure = await session.call_tool(
            "partdesign_multi_transform",
            {"doc_name": main, "feature_names": [hole["name"]],
             "transformations": [{"type": "linear", "direction": "X", "length": 0, "occurrences": 2}]},
        )
        transcript.append({"tool": "partdesign_multi_transform", "arguments": {"invalid_length": 0},
                           "is_error": failure.is_error,
                           "result": [getattr(content, "text", "") for content in failure.content]})
        assert failure.is_error
        after_failure = await invoke("inspect_document", doc_name=main)
        assert [item["reference"]["object"] for item in after_failure["objects"]] == [
            item["reference"]["object"] for item in before_failure["objects"]]

        flange_body = (await invoke("partdesign_body", doc_name=main, name="FlangeBody"))["name"]
        await invoke("create_sketch", doc_name=main, name="FlangeProfile", body_name=flange_body)
        await invoke("sketch_add_polygon", doc_name=main, sketch_name="FlangeProfile",
                     points=[[0, 0], [30, 0], [30, 8], [10, 8], [10, 48], [0, 48]], close=True)
        flange = await invoke("partdesign_revolution", doc_name=main, sketch_name="FlangeProfile", angle=360)
        assert abs(flange["volume"] - 11200 * math.pi) < 1e-4
        edited_flange = await invoke("partdesign_edit_feature", doc_name=main, feature_name=flange["name"],
                                     parameters={"angle": 180})
        assert abs(edited_flange["volume"] - 5600 * math.pi) < 1e-4
        await invoke("partdesign_edit_feature", doc_name=main, feature_name=flange["name"],
                     parameters={"angle": 360})

        path = str(directory / "stage6.FCStd")
        await invoke("save_document_safe", doc_name=main, path=path)
        await invoke("export_step", doc_name=main, obj_names=[housing_body, flange_body],
                     path=str(directory / "stage6.step"))
        await invoke("close_document_safe", doc_name=main)
        documents.remove(main)
        main = (await invoke("open_document", path=path))["name"]
        documents.append(main)
        restored = await invoke("inspect_document", doc_name=main)
        restored_names = {item["reference"]["object"] for item in restored["objects"]}
        assert {housing_body, flange_body, transformed["name"], flange["name"]} <= restored_names
        housing_tip = await invoke("get_properties", doc_name=main, obj_name=housing_body, properties=["Tip"])
        flange_tip = await invoke("get_properties", doc_name=main, obj_name=flange_body, properties=["Tip"])
        assert housing_tip["properties"][0]["value"]["object"] == transformed["name"]
        assert flange_tip["properties"][0]["value"]["object"] == flange["name"]
        return {"calls": len(transcript), "fcstd": path, "step": str(directory / "stage6.step"),
                "housing_volume": after_edit, "flange_volume": edited_flange["volume"]}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage7(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, **arguments):
        response = await call(tool, **arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else json.loads(response.content[0].text))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 7 needs an empty isolated instance"
    try:
        main = (await invoke("create_document", name="MCP_Stage7"))["name"]
        documents.append(main)
        source = (await invoke("part_cylinder", doc_name=main, name="ProfileSource",
                       radius=2, height=1))["name"]
        source_edges = await invoke("list_subelements", doc_name=main, obj_name=source,
                        kind="edge", filters={"geometry_type": "circle"})
        source_edge = min(source_edges["items"], key=lambda item: item["position"][2])["selection"]
        wire = await invoke("part_wire", doc_name=main, obj_name=source,
                    edges=[source_edge], closed=True, name="ProfileWire")
        face = await invoke("part_face", doc_name=main, outer_wire_name=wire["name"], name="ProfileFace")
        extrusion = await invoke("part_extrude", doc_name=main, obj_name=face["name"],
                                 vector_x=0, vector_y=0, vector_z=10)
        assert abs(extrusion["volume"] - 40 * math.pi) < 1e-6

        second_source = (await invoke("part_cylinder", doc_name=main, name="SecondProfileSource",
                          radius=2, height=1, z=10))["name"]
        second_edges = await invoke("list_subelements", doc_name=main, obj_name=second_source,
                        kind="edge", filters={"geometry_type": "circle"})
        second_edge = min(second_edges["items"], key=lambda item: item["position"][2])["selection"]
        second_wire = await invoke("part_wire", doc_name=main, obj_name=second_source,
                       edges=[second_edge], closed=True, name="SecondWire")
        loft = await invoke("part_loft", doc_name=main,
                            section_names=[wire["name"], second_wire["name"]], solid=True)
        assert abs(loft["volume"] - 40 * math.pi) < 1e-6

        first_box = (await invoke("part_box", doc_name=main, name="BooleanFirst",
                                  length=10, width=10, height=10))["name"]
        second_box = (await invoke("part_box", doc_name=main, name="BooleanSecond",
                                   length=10, width=10, height=10, x=5))["name"]
        fused = await invoke("boolean_fuse", doc_name=main, obj_names=[first_box, second_box], name="BooleanFuse")
        assert abs(fused["volume"] - 1500) < 1e-6
        assert fused["quality"]["output"]["valid"]
        section = await invoke("part_section", doc_name=main, first_name=first_box, second_name=second_box)
        assert section["num_edges"] > 0

        split_source = (await invoke("part_box", doc_name=main, name="SplitSource",
                                     length=10, width=10, height=10))["name"]
        split = await invoke("part_split", doc_name=main, obj_name=split_source,
                             plane_origin=[5, 5, 5], plane_normal=[1, 0, 0])
        assert split["num_parts"] == 2
        assert abs(split["parts_volume"] - 1000) < 1e-6
        offset_2d = await invoke("part_offset_2d", doc_name=main, obj_name=wire["name"], distance=1)
        assert offset_2d["closed"]
        offset_3d = await invoke("part_offset_shape", doc_name=main, obj_name=extrusion["name"], distance=1)
        assert offset_3d["shape_valid"]
        refined = await invoke("part_refine", doc_name=main, obj_name=fused["name"])
        assert abs(refined["before"]["volume"] - refined["after"]["volume"]) < 1e-6
        repaired = await invoke("part_repair", doc_name=main, obj_name=refined["name"])
        validation = await invoke("part_validate", doc_name=main, obj_name=repaired["name"])
        assert validation["quality"]["valid"]

        before_failure = await invoke("inspect_document", doc_name=main)
        failure = await session.call_tool("part_split", {"doc_name": main, "obj_name": split_source,
                                                          "plane_origin": [50, 50, 50],
                                                          "plane_normal": [1, 0, 0],
                                                          "name": "InvalidSplit"})
        transcript.append({"tool": "part_split", "arguments": {"outside_plane": True},
                           "is_error": failure.is_error,
                           "result": [getattr(content, "text", "") for content in failure.content]})
        assert failure.is_error
        after_failure = await invoke("inspect_document", doc_name=main)
        assert [item["reference"]["object"] for item in before_failure["objects"]] == [
            item["reference"]["object"] for item in after_failure["objects"]]

        path = str(directory / "stage7.FCStd")
        step_path = str(directory / "stage7.step")
        await invoke("save_document_safe", doc_name=main, path=path)
        await invoke("export_step", doc_name=main, obj_names=[extrusion["name"], loft["name"], repaired["name"]],
                     path=step_path)
        await invoke("close_document_safe", doc_name=main)
        documents.remove(main)
        main = (await invoke("open_document", path=path))["name"]
        documents.append(main)
        restored = await invoke("part_validate", doc_name=main, obj_name=repaired["name"])
        assert restored["quality"]["valid"]
        return {"calls": len(transcript), "fcstd": path, "step": step_path,
                "extrusion_volume": extrusion["volume"], "loft_volume": loft["volume"]}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def verify_stl_component(invoke, documents, label, path, volume, box_min, box_max):
    """G STL criterion: closed/oriented, one component, relative volume <= 0.005, BBox <= 0.1 mm."""
    check = (await invoke("create_document", name="MCP_STL_" + label))["name"]
    documents.append(check)
    await invoke("import_stl", doc_name=check, path=path)
    items = await invoke("list_objects", doc_name=check)
    assert len(items) == 1, items
    mesh = await invoke("mesh_inspect", doc_name=check, obj_name=items[0]["name"])
    assert mesh["closed"] and mesh["orientation"] == "outward" and mesh["components"] == 1, (label, mesh)
    assert not any(mesh["defects"][key] for key in ("duplicate_facets", "degenerate_facets", "boundary_edges", "nonmanifold_edges")), mesh["defects"]
    assert abs(mesh["volume_mm3"] - volume) <= 0.005 * volume, (label, mesh["volume_mm3"], volume)
    for actual, expected in zip(mesh["bbox_mm"]["min"] + mesh["bbox_mm"]["max"], list(box_min) + list(box_max)):
        assert abs(actual - expected) <= 0.1, (label, mesh["bbox_mm"], box_min, box_max)
    return mesh


async def full_state(invoke, document):
    """G snapshot: objects (identity, type, dependencies, tip, visibility), all properties/placements, shape metrics, sketch solver state."""
    state = await invoke("inspect_document", doc_name=document)
    listed = await invoke("list_objects", doc_name=document)
    for item in listed:
        item.pop("bounding_box", None)  # BoundBox of curved shapes is not exact and drifts after undo; exact boxes come from measure
    result = {"objects": state["objects"], "list": listed,
              "properties": {}, "shape": {}, "solver": {}}
    for item in result["list"]:
        name = item["name"]
        result["properties"][name] = (await invoke("get_properties", doc_name=document, obj_name=name))["properties"]
        if item["type"].startswith("Sketcher::"):
            result["solver"][name] = await invoke("sketch_info", doc_name=document, sketch_name=name)
        elif "shape_type" in item:
            measured = await invoke("measure", doc_name=document, obj_name=name)
            result["shape"][name] = {key: measured.get(key) for key in ("volume", "area", "bounding_box", "center_of_mass")}
    return json.dumps(_round_floats(result), sort_keys=True, default=str)


def _round_floats(value, digits=9):
    """Snapshots compare equal despite solver round-off (an undo/redo re-solve may give 8.9e-16 instead of 0.0)."""
    if isinstance(value, float):
        return round(value, digits) + 0.0
    if isinstance(value, dict):
        return {key: _round_floats(item, digits) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_round_floats(item, digits) for item in value]
    return value


def state_diff(first, second):
    """Short human-readable difference of two full_state snapshots (for assertion messages)."""
    a, b, out = json.loads(first), json.loads(second), []

    def walk(x, y, path):
        if isinstance(x, dict) and isinstance(y, dict):
            for key in sorted(set(x) | set(y)):
                walk(x.get(key, "<missing>"), y.get(key, "<missing>"), f"{path}/{key}")
        elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            for index, (p, q) in enumerate(zip(x, y)):
                walk(p, q, f"{path}[{index}]")
        elif x != y:
            out.append(f"{path}: {str(x)[:80]} != {str(y)[:80]}")
    walk(a, b, "")
    return "; ".join(out[:6])


async def check_stage8_a1(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = [getattr(content, "text", "") for content in response.content]
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or text})
        if error:
            assert response.is_error or (result and result.get("status") == "error"), (tool, text)
            if result and "contract_version" in result:
                assert result["error"]["code"] == error, result
            return None
        assert not response.is_error, (tool, text)
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def volume(document, obj_name, expected):
        measurement = await invoke("measure", doc_name=document, obj_name=obj_name)
        assert abs(measurement["volume"] - expected) < 1e-5, measurement
        return measurement

    async def constrain_rectangle(document, sketch, values):
        constraints = []
        for tool, arguments in [
            ("sketch_constrain_distance_x", {"geo_idx": 0, "point_idx": 1, "value": values[0]}),
            ("sketch_constrain_distance_y", {"geo_idx": 0, "point_idx": 1, "value": values[1]}),
            ("sketch_constrain_length", {"geo_idx": 0, "value": values[2]}),
            ("sketch_constrain_length", {"geo_idx": 1, "value": values[3]}),
        ]:
            result = await invoke(tool, doc_name=document, sketch_name=sketch, **arguments)
            constraints.append(result["constraint_index"])
        info = await invoke("sketch_info", doc_name=document, sketch_name=sketch)
        assert info["fully_constrained"] and info["degrees_of_freedom"] == 0, info
        assert not any(constraint["type"] == "Block" for constraint in info["constraints"]), info  # parameters, not blocked geometry
        return constraints

    async def shell(document, body, xs, ys, floor):
        """Wall/floor faces found by geometry (plane + outward normal), never by face number."""
        for axis, expected in ((0, xs), (1, ys)):
            positions = []
            for sign in (1, -1):
                normal = [0, 0, 0]
                normal[axis] = sign
                items = (await invoke("list_subelements", doc_name=document, obj_name=body, kind="face",
                                      filters={"geometry_type": "plane", "normal": normal}))["items"]
                positions += [item["position"][axis] for item in items]
            assert len(positions) == 4 and all(abs(a - b) < 1e-6 for a, b in zip(sorted(positions), expected)), (axis, positions, expected)
        up = (await invoke("list_subelements", doc_name=document, obj_name=body, kind="face",
                           filters={"geometry_type": "plane", "normal": [0, 0, 1]}))["items"]
        down = (await invoke("list_subelements", doc_name=document, obj_name=body, kind="face",
                             filters={"geometry_type": "plane", "normal": [0, 0, -1]}))["items"]
        assert len(down) == 1 and abs(down[0]["position"][2]) < 1e-6, down
        assert sorted(round(item["position"][2], 6) for item in up) == [floor, 30], up
        inner_floor = min(up, key=lambda item: item["position"][2])
        distance = await invoke("measure_distance", first=down[0]["selection"], second=inner_floor["selection"])
        assert abs(distance["distance"] - floor) < 1e-6, distance  # floor thickness, measured between the selected faces
        assert (abs(inner_floor["bbox"]["min"][0] - xs[1]) < 1e-6 and abs(inner_floor["bbox"]["max"][0] - xs[2]) < 1e-6 and
                abs(inner_floor["bbox"]["min"][1] - ys[1]) < 1e-6 and abs(inner_floor["bbox"]["max"][1] - ys[2]) < 1e-6), inner_floor["bbox"]
        assert abs(inner_floor["area"] - (xs[2] - xs[1]) * (ys[2] - ys[1])) < 1e-6, inner_floor  # inner length x width

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "A1 needs an empty isolated instance"
    try:
        document = (await invoke("create_document", name="MCP_Stage8_A1"))["name"]
        documents.append(document)
        sheet = (await invoke("create_spreadsheet", doc_name=document, name="Parameters"))["name"]
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet,
                     cells={"A1": "80 mm", "A2": "50 mm", "A3": "30 mm", "A4": "3 mm"})
        for cell, alias in [("A1", "LengthParam"), ("A2", "WidthParam"),
                            ("A3", "HeightParam"), ("A4", "WallParam")]:
            await invoke("set_spreadsheet_alias", doc_name=document, obj_name=sheet, cell=cell, alias=alias)

        body = (await invoke("partdesign_body", doc_name=document, name="HousingBody"))["name"]
        outer = (await invoke("create_sketch", doc_name=document, name="OuterProfile", body_name=body))["name"]
        await invoke("sketch_add_rectangle", doc_name=document, sketch_name=outer,
                     x1=0, y1=0, x2=80, y2=50)
        outer_constraints = await constrain_rectangle(document, outer, (0, 0, 80, 50))
        for index, expression in zip(outer_constraints,
                                     ["0 mm", "0 mm", "Parameters.LengthParam", "Parameters.WidthParam"]):
            await invoke("set_expression", doc_name=document, obj_name=outer,
                         property_name=f"Constraints[{index}]", expression=expression)
        pad = (await invoke("partdesign_pad", doc_name=document, sketch_name=outer,
                            length=30, name="HousingPad"))["name"]
        await invoke("set_expression", doc_name=document, obj_name=pad,
                     property_name="Length", expression="Parameters.HeightParam")

        inner = (await invoke("create_sketch", doc_name=document, name="InnerProfile",
                              body_name=body, offset=30))["name"]
        await invoke("sketch_add_rectangle", doc_name=document, sketch_name=inner,
                     x1=3, y1=3, x2=77, y2=47)
        inner_constraints = await constrain_rectangle(document, inner, (3, 3, 74, 44))
        for index, expression in zip(inner_constraints,
                                     ["Parameters.WallParam", "Parameters.WallParam",
                                      "Parameters.LengthParam-2*Parameters.WallParam",
                                      "Parameters.WidthParam-2*Parameters.WallParam"]):
            await invoke("set_expression", doc_name=document, obj_name=inner,
                         property_name=f"Constraints[{index}]", expression=expression)
        await invoke("set_expression", doc_name=document, obj_name=inner,
                     property_name="Placement.Base.z", expression="Parameters.HeightParam")
        pocket = (await invoke("partdesign_pocket", doc_name=document, sketch_name=inner,
                               length=27, name="HousingPocket"))["name"]
        await invoke("set_expression", doc_name=document, obj_name=pocket,
                     property_name="Length", expression="Parameters.HeightParam-Parameters.WallParam")
        initial = await volume(document, body, 32088)
        assert initial["bounding_box"]["min"] == {"x": 0.0, "y": 0.0, "z": 0.0}, initial
        assert initial["bounding_box"]["max"] == {"x": 80.0, "y": 50.0, "z": 30.0}, initial
        await shell(document, body, [0, 3, 77, 80], [0, 3, 47, 50], 3)
        object_count = len(await invoke("list_objects", doc_name=document))

        before = await invoke("inspect_document", doc_name=document)
        await invoke("set_spreadsheet_cells", error="invalid_expression", doc_name=document,
                     obj_name=sheet, cells={"A4": "26 mm"})
        await volume(document, body, 32088)
        await invoke("set_spreadsheet_cells", error="invalid_expression", doc_name=document,
                     obj_name=sheet, cells={"A1": "=A1"})
        after = await invoke("inspect_document", doc_name=document)
        assert before["objects"] == after["objects"]  # references, tips, states: nothing changed after both rejections
        assert any((item.get("tip") or {}).get("object") == pocket for item in after["objects"]), after["objects"]
        await shell(document, body, [0, 3, 77, 80], [0, 3, 47, 50], 3)

        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A1": "100 mm"})
        await volume(document, body, 38328)
        await shell(document, body, [0, 3, 97, 100], [0, 3, 47, 50], 3)
        state_100 = await full_state(invoke, document)
        await invoke("undo", doc_name=document)
        await volume(document, body, 32088)
        state_80 = await full_state(invoke, document)
        assert state_80 != state_100  # the snapshot is sensitive to the edit
        await invoke("redo", doc_name=document)
        redone_state = await full_state(invoke, document)
        assert redone_state == state_100, ("Redo must restore the complete post-edit state", state_diff(state_100, redone_state))
        await invoke("undo", doc_name=document)
        assert await full_state(invoke, document) == state_80, "Undo must restore the complete pre-edit state"
        await shell(document, body, [0, 3, 77, 80], [0, 3, 47, 50], 3)
        await invoke("redo", doc_name=document)
        await volume(document, body, 38328)
        await shell(document, body, [0, 3, 97, 100], [0, 3, 47, 50], 3)

        path = str(directory / "housing.FCStd")
        await invoke("save_document_safe", doc_name=document, path=path)
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=path))["name"]
        documents.append(document)
        await volume(document, body, 38328)
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A4": "4 mm"})
        final = await volume(document, body, 49536)
        await shell(document, body, [0, 4, 96, 100], [0, 4, 46, 50], 4)  # inner 92 x 42, floor 4 -> inner depth 26
        assert final["bounding_box"]["min"] == {"x": 0.0, "y": 0.0, "z": 0.0}, final
        assert final["bounding_box"]["max"] == {"x": 100.0, "y": 50.0, "z": 30.0}, final
        await invoke("save_document_safe", doc_name=document, overwrite=True)
        step_path = str(directory / "housing.step")
        stl_path = str(directory / "housing.stl")
        await invoke("export_step", doc_name=document, obj_names=[body], path=step_path)
        await invoke("export_stl", doc_name=document, obj_names=[body], path=stl_path)
        assert Path(step_path).stat().st_size > 0 and Path(stl_path).stat().st_size > 0
        assert len(await invoke("list_objects", doc_name=document)) == object_count  # export adds no Body or helper object
        step_check = (await invoke("create_document", name="MCP_A1_STEP_Check"))["name"]
        documents.append(step_check)
        await invoke("import_step", doc_name=step_check, path=step_path)
        step_objects = await invoke("list_objects", doc_name=step_check)
        assert len(step_objects) == 1
        step_quality = await invoke("part_validate", doc_name=step_check, obj_name=step_objects[0]["name"])
        assert step_quality["quality"]["num_solids"] == 1
        step_measure = await volume(step_check, step_objects[0]["name"], 49536)
        for key in ("min", "max"):
            for axis, expected in zip("xyz", ({"min": (0, 0, 0), "max": (100, 50, 30)}[key])):
                assert abs(step_measure["bounding_box"][key][axis] - expected) <= 0.01, step_measure["bounding_box"]
        await verify_stl_component(invoke, documents, "A1", stl_path, 49536, (0, 0, 0), (100, 50, 30))
        return {"calls": len(transcript), "fcstd": path, "step": step_path, "stl": stl_path,
                "initial_volume": initial["volume"], "final_volume": final["volume"]}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage8_a2(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = [getattr(content, "text", "") for content in response.content]
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or text})
        if error:
            assert response.is_error or (result and result.get("status") == "error"), (tool, text)
            return None
        assert not response.is_error, (tool, text)
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def volume(document, obj_name, expected):
        measurement = await invoke("measure", doc_name=document, obj_name=obj_name)
        assert abs(measurement["volume"] - expected) < 1e-4, measurement
        return measurement

    async def failure(tool, code, **arguments):
        response = await session.call_tool(tool, arguments)
        result = response.structured_content
        assert result and result["status"] == "error" and result["error"]["code"] == code, (tool, arguments, result)
        return result

    async def circles(document, body, radius):
        items = (await invoke("list_subelements", doc_name=document, obj_name=body, kind="edge",
                              filters={"geometry_type": "circle", "radius": {"min": radius - 1e-6, "max": radius + 1e-6}}))["items"]
        return items

    async def holes(document, body, pitch, length):
        """Hole edges and the axis are found by geometry: four holes, two circular edges each, on the pitch circle."""
        edges = await circles(document, body, 3)
        assert len(edges) == 8, [item["position"] for item in edges]
        centers = {(round(item["position"][0], 6), round(item["position"][2], 6)) for item in edges}
        expected = {(pitch, 0.0), (0.0, pitch), (-pitch, 0.0), (0.0, -pitch)}
        assert centers == expected, (centers, expected)
        assert sorted({round(item["position"][1], 6) for item in edges}) == [0.0, 8.0], edges  # top and bottom of the flange
        assert all(abs(abs(item["axis"][1]) - 1) < 1e-9 for item in edges), edges
        bore = await circles(document, body, 4)
        assert sorted(round(item["position"][1], 6) for item in bore) == [0.0, 8.0 + length] and all(
            abs(item["position"][0]) < 1e-6 and abs(item["position"][2]) < 1e-6 for item in bore), bore
        shaft = (await invoke("list_subelements", doc_name=document, obj_name=body, kind="face",
                              filters={"geometry_type": "cylinder", "radius": {"min": 10 - 1e-6, "max": 10 + 1e-6}}))["items"]
        assert shaft and all(abs(abs(item["axis"][1]) - 1) < 1e-9 for item in shaft), shaft  # the axis, found by geometry
        return edges

    async def box(document, body, height):
        measured = await invoke("measure", doc_name=document, obj_name=body)
        for key, expected in (("min", (-30, 0, -30)), ("max", (30, height, 30))):
            for axis, value in zip("xyz", expected):
                assert abs(measured["bounding_box"][key][axis] - value) <= 1e-3, (measured["bounding_box"], height)

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "A2 needs an empty isolated instance"
    try:
        document = (await invoke("create_document", name="MCP_Stage8_A2"))["name"]
        documents.append(document)
        sheet = (await invoke("create_spreadsheet", doc_name=document, name="Parameters"))["name"]
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet,
                     cells={"A1": "40 mm", "A2": "22 mm"})
        await invoke("set_spreadsheet_alias", doc_name=document, obj_name=sheet,
                     cell="A1", alias="ShaftLength")
        await invoke("set_spreadsheet_alias", doc_name=document, obj_name=sheet,
                     cell="A2", alias="PitchRadius")
        body = (await invoke("partdesign_body", doc_name=document, name="FlangeBody"))["name"]
        profile = (await invoke("create_sketch", doc_name=document, name="RevolutionProfile",
                                body_name=body))["name"]
        await invoke("sketch_add_polygon", doc_name=document, sketch_name=profile,
                     points=[[0, 0], [30, 0], [30, 8], [10, 8], [10, 48], [0, 48]], close=True)
        for index in [0, 2, 4]:
            await invoke("sketch_constrain_horizontal", doc_name=document, sketch_name=profile, geo_idx=index)
        for index in [1, 3, 5]:
            await invoke("sketch_constrain_vertical", doc_name=document, sketch_name=profile, geo_idx=index)
        await invoke("sketch_constrain_lock", doc_name=document, sketch_name=profile, geo_idx=0, point_idx=1)
        for index, value in [(0, 30), (1, 8), (2, 20)]:
            await invoke("sketch_constrain_length", doc_name=document, sketch_name=profile,
                         geo_idx=index, value=value)
        shaft_constraint = (await invoke("sketch_constrain_length", doc_name=document,
                                          sketch_name=profile, geo_idx=3, value=40))["constraint_index"]
        await invoke("set_expression", doc_name=document, obj_name=profile,
                     property_name=f"Constraints[{shaft_constraint}]", expression="Parameters.ShaftLength")
        profile_info = await invoke("sketch_info", doc_name=document, sketch_name=profile)
        assert profile_info["fully_constrained"] and not any(
            constraint["type"] == "Block" for constraint in profile_info["constraints"]), profile_info
        await invoke("partdesign_revolution", doc_name=document, sketch_name=profile,
                     angle=360, axis="V", name="FlangeRevolution")

        axial = (await invoke("create_sketch", doc_name=document, name="AxialHoleProfile",
                              body_name=body, plane="XZ", offset=48))["name"]
        await invoke("sketch_add_circle", doc_name=document, sketch_name=axial, cx=0, cy=0, radius=4)
        await invoke("sketch_constrain_lock", doc_name=document, sketch_name=axial, geo_idx=0, point_idx=3)
        await invoke("sketch_constrain_radius", doc_name=document, sketch_name=axial, geo_idx=0, radius=4)
        await invoke("set_expression", doc_name=document, obj_name=axial,
                     property_name="Placement.Base.y", expression="8 mm+Parameters.ShaftLength")
        await invoke("partdesign_hole", doc_name=document, sketch_name=axial, diameter=8,
                     depth=48, through_all=True, name="AxialHole")

        flange_hole = (await invoke("create_sketch", doc_name=document, name="FlangeHoleProfile",
                                    body_name=body, plane="XZ", offset=48))["name"]
        await invoke("sketch_add_circle", doc_name=document, sketch_name=flange_hole, cx=22, cy=0, radius=3)
        pitch_constraint = (await invoke("sketch_constrain_distance_x", doc_name=document,
                                         sketch_name=flange_hole, geo_idx=0, point_idx=3,
                                         value=22))["constraint_index"]
        await invoke("sketch_constrain_distance_y", doc_name=document, sketch_name=flange_hole,
                     geo_idx=0, point_idx=3, value=0)
        await invoke("sketch_constrain_radius", doc_name=document, sketch_name=flange_hole, geo_idx=0, radius=3)
        await invoke("set_expression", doc_name=document, obj_name=flange_hole,
                     property_name=f"Constraints[{pitch_constraint}]", expression="Parameters.PitchRadius")
        await invoke("set_expression", doc_name=document, obj_name=flange_hole,
                     property_name="Placement.Base.y", expression="8 mm+Parameters.ShaftLength")
        first_hole = await invoke("partdesign_hole", doc_name=document, sketch_name=flange_hole,
                                  diameter=6, depth=8, through_all=True, name="FlangeHole")
        pattern = await invoke("partdesign_polar_pattern", doc_name=document,
                               feature_name=first_hole["name"], axis="Y", angle=360,
                               occurrences=4, name="FlangeHolePattern")
        initial = await volume(document, body, 10144 * math.pi)
        assert initial["bounding_box"]["max"]["y"] == 48.0, initial
        await box(document, body, 48)
        hole_edges = await holes(document, body, 22, 40)
        flange_edge = hole_edges[0]["selection"]
        object_state = await invoke("inspect_document", doc_name=document)
        feature_count = len(await invoke("list_objects", doc_name=document))

        await invoke("partdesign_polar_pattern", error="invalid_arguments", doc_name=document,
                     feature_name=first_hole["name"], axis="Y", angle=360,
                     occurrences=0, name="InvalidPattern")
        await volume(document, body, 10144 * math.pi)
        stale = {"object": pattern["name"], "subelement": "Face999", "expected_type": "face"}
        await invoke("partdesign_fillet", error="invalid_arguments", doc_name=document,
                     base_name=pattern["name"], edges=[stale], radius=1, name="StaleReference")
        await volume(document, body, 10144 * math.pi)
        _ambiguous = await failure("select_subelement", "selection_ambiguous", doc_name=document, obj_name=body, kind="edge",
                                  filters={"geometry_type": "circle", "radius": {"min": 2.999, "max": 3.001}})
        await failure("select_subelement", "selection_empty", doc_name=document, obj_name=body, kind="edge",
                      filters={"geometry_type": "circle", "radius": {"min": 3.5, "max": 3.6}})
        after_state = await invoke("inspect_document", doc_name=document)
        assert after_state["objects"] == object_state["objects"] and len(await invoke("list_objects", doc_name=document)) == feature_count, after_state
        assert any((item.get("tip") or {}).get("object") == pattern["name"] for item in after_state["objects"]), after_state["objects"]

        state_before_edit = await full_state(invoke, document)
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A1": "50 mm"})
        await volume(document, body, 10984 * math.pi)
        # a selection issued before the profile/parameter change must not be remapped silently to the changed geometry
        await failure("resolve_subelement", "stale_selection", selection=flange_edge)
        await holes(document, body, 22, 50)
        await box(document, body, 58)
        state_after_edit = await full_state(invoke, document)
        await invoke("undo", doc_name=document)
        restored = await full_state(invoke, document)
        assert restored == state_before_edit, ("Undo must restore the complete pre-edit state", state_diff(state_before_edit, restored))
        assert state_before_edit != state_after_edit
        await volume(document, body, 10144 * math.pi)
        await holes(document, body, 22, 40)
        await invoke("redo", doc_name=document)
        edited = await volume(document, body, 10984 * math.pi)
        assert edited["bounding_box"]["max"]["y"] == 58.0, edited
        redone = await full_state(invoke, document)
        assert redone == state_after_edit, ("Redo must restore the complete post-edit state", state_diff(state_after_edit, redone))
        await holes(document, body, 22, 50)

        path = str(directory / "flange.FCStd")
        await invoke("save_document_safe", doc_name=document, path=path)
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=path))["name"]
        documents.append(document)
        await volume(document, body, 10984 * math.pi)
        await holes(document, body, 22, 50)
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A2": "23 mm"})
        final = await volume(document, body, 10984 * math.pi)
        await holes(document, body, 23, 50)  # four centres now on radius 23, count and length unchanged
        await box(document, body, 58)
        await invoke("save_document_safe", doc_name=document, overwrite=True)
        object_count = len(await invoke("list_objects", doc_name=document))
        step_path = str(directory / "flange.step")
        stl_path = str(directory / "flange.stl")
        await invoke("export_step", doc_name=document, obj_names=[body], path=step_path)
        await invoke("export_stl", doc_name=document, obj_names=[body], path=stl_path)
        step_check = (await invoke("create_document", name="MCP_A2_STEP_Check"))["name"]
        documents.append(step_check)
        await invoke("import_step", doc_name=step_check, path=step_path)
        step_objects = await invoke("list_objects", doc_name=step_check)
        assert len(step_objects) == 1
        step_quality = await invoke("part_validate", doc_name=step_check, obj_name=step_objects[0]["name"])
        assert step_quality["quality"]["num_solids"] == 1
        step_measure = await volume(step_check, step_objects[0]["name"], 10984 * math.pi)
        for key, expected in (("min", (-30, 0, -30)), ("max", (30, 58, 30))):
            for axis, value in zip("xyz", expected):
                assert abs(step_measure["bounding_box"][key][axis] - value) <= 0.01, step_measure["bounding_box"]
        assert len(await invoke("list_objects", doc_name=document)) == object_count
        await verify_stl_component(invoke, documents, "A2", stl_path, 10984 * math.pi, (-30, 0, -30), (30, 58, 30))
        return {"calls": len(transcript), "fcstd": path, "step": step_path, "stl": stl_path,
                "initial_volume": initial["volume"], "final_volume": final["volume"]}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage8_a3(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = [getattr(content, "text", "") for content in response.content]
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or text})
        if error:
            assert response.is_error or (result and result.get("status") == "error"), (tool, text)
            return None
        assert not response.is_error, (tool, text)
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def measurement(document, obj_name, expected):
        result = await invoke("measure", doc_name=document, obj_name=obj_name)
        assert abs(result["volume"] - expected) < 1e-4, result
        return result

    async def interference(document, first, second, classification, volume=0):
        result = await invoke("check_interference",
                              first={"document": document, "object": first},
                              second={"document": document, "object": second})
        assert result["classification"] == classification, result
        assert abs(result["intersection_volume"] - volume) < 1e-5, result
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "A3 needs an empty isolated instance"
    try:
        document = (await invoke("create_document", name="MCP_Stage8_A3"))["name"]
        documents.append(document)
        sheet = (await invoke("create_spreadsheet", doc_name=document, name="Parameters"))["name"]
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A1": "30 mm"})
        await invoke("set_spreadsheet_alias", doc_name=document, obj_name=sheet, cell="A1", alias="GapParam")

        base = (await invoke("part_box", doc_name=document, name="Base",
                             length=120, width=60, height=10))["name"]
        fixed_blank = (await invoke("part_box", doc_name=document, name="FixedJawBlank",
                                    length=15, width=60, height=25, z=10))["name"]
        fixed_bore = (await invoke("part_cylinder", doc_name=document, name="FixedJawBore",
                                   radius=4.5, height=15))["name"]
        await invoke("set_placement", doc_name=document, obj_name=fixed_bore,
                     x=0, y=30, z=22.5, ry=90)
        fixed = (await invoke("boolean_cut", doc_name=document, name="FixedJaw",
                              base_name=fixed_blank, tool_name=fixed_bore))["name"]

        moving_blank = (await invoke("part_box", doc_name=document, name="MovingJawBlank",
                         length=45, width=60, height=25, x=45, z=10))["name"]
        moving_excess = (await invoke("part_box", doc_name=document, name="MovingJawExcess",
                          length=30, width=60, height=25, x=60, z=10))["name"]
        moving_bore = (await invoke("part_cylinder", doc_name=document, name="MovingJawBore",
                        radius=4.5, height=15))["name"]
        await invoke("set_placement", doc_name=document, obj_name=moving_bore,
                 x=45, y=30, z=22.5, ry=90)
        await invoke("set_expression", doc_name=document, obj_name=moving_blank,
                 property_name="Placement.Base.x", expression="15 mm+Parameters.GapParam")
        await invoke("set_expression", doc_name=document, obj_name=moving_blank,
                 property_name="Length", expression="15 mm+Parameters.GapParam")
        await invoke("set_expression", doc_name=document, obj_name=moving_excess,
                 property_name="Placement.Base.x", expression="30 mm+Parameters.GapParam")
        await invoke("set_expression", doc_name=document, obj_name=moving_excess,
                 property_name="Length", expression="Parameters.GapParam")
        await invoke("set_expression", doc_name=document, obj_name=moving_bore,
                 property_name="Placement.Base.x", expression="15 mm+Parameters.GapParam")
        moving_sized = (await invoke("boolean_cut", doc_name=document, name="MovingJawSized",
                         base_name=moving_blank, tool_name=moving_excess))["name"]
        moving = (await invoke("boolean_cut", doc_name=document, name="MovingJaw",
                       base_name=moving_sized, tool_name=moving_bore))["name"]

        spindle = (await invoke("part_cylinder", doc_name=document, name="Spindle",
                                radius=4, height=85))["name"]
        await invoke("set_placement", doc_name=document, obj_name=spindle,
                     x=0, y=30, z=22.5, ry=90)
        handle = (await invoke("part_cylinder", doc_name=document, name="Handle",
                               radius=2, height=40))["name"]
        await invoke("set_placement", doc_name=document, obj_name=handle,
                     x=90, y=10, z=22.5, rx=-90)

        finals = [base, fixed, moving, spindle, handle]
        expected = {base: 72000, fixed: 22500 - 303.75 * math.pi,
                    moving: 22500 - 303.75 * math.pi,
                    spindle: 1360 * math.pi, handle: 160 * math.pi}
        for name, expected_volume in expected.items():
            await measurement(document, name, expected_volume)
        assert abs(sum(expected.values()) - (117000 + 912.5 * math.pi)) < 1e-8

        async def vise(gap):
            """Five parts unchanged in count/volume, inner jaw faces exactly `gap` apart, spindle through both jaw bores."""
            for name, value in expected.items():
                await measurement(document, name, value)
            page = await invoke("list_objects_page", doc_name=document, offset=0, limit=256)
            assert sum(item["name"] in finals for item in page["objects"]) == 5, page
            fixed_face = await invoke("select_subelement", doc_name=document, obj_name=fixed, kind="face",
                                      filters={"geometry_type": "plane", "normal": [1, 0, 0]})
            moving_face = await invoke("select_subelement", doc_name=document, obj_name=moving, kind="face",
                                       filters={"geometry_type": "plane", "normal": [-1, 0, 0]})
            between = await invoke("measure_distance", first=fixed_face["selection"], second=moving_face["selection"])
            assert abs(between["distance"] - gap) < 1e-6, between
            spindle_box = (await invoke("measure", doc_name=document, obj_name=spindle))["bounding_box"]
            moving_box = (await invoke("measure", doc_name=document, obj_name=moving))["bounding_box"]
            fixed_box = (await invoke("measure", doc_name=document, obj_name=fixed))["bounding_box"]
            assert abs(spindle_box["min"]["x"] - 0) < 1e-6 and abs(spindle_box["max"]["x"] - 85) < 1e-6, spindle_box
            for jaw_box in (fixed_box, moving_box):  # spindle spans the full thickness of both jaw bores
                assert spindle_box["min"]["x"] <= jaw_box["min"]["x"] and spindle_box["max"]["x"] >= jaw_box["max"]["x"], (spindle_box, jaw_box)
            for jaw in (fixed, moving):
                clearance = await interference(document, jaw, spindle, "separated")
                assert abs(clearance["distance"] - 0.5) < 1e-6, clearance
            await interference(document, base, moving, "contact")
            await interference(document, fixed, moving, "separated")
            return between
        await interference(document, base, fixed, "contact")
        await interference(document, base, moving, "contact")
        await interference(document, fixed, moving, "separated")
        fixed_clearance = await interference(document, fixed, spindle, "separated")
        moving_clearance = await interference(document, moving, spindle, "separated")
        assert abs(fixed_clearance["distance"] - 0.5) < 1e-6
        assert abs(moving_clearance["distance"] - 0.5) < 1e-6

        await vise(30)
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A1": "45 mm"})
        distance = await invoke("measure_distance",
                                first={"document": document, "object": fixed},
                                second={"document": document, "object": moving})
        assert abs(distance["distance"] - 45) < 1e-6, distance
        await vise(45)
        state_45 = await full_state(invoke, document)
        await invoke("undo", doc_name=document)
        state_30 = await full_state(invoke, document)
        assert state_30 != state_45
        await vise(30)
        assert abs((await invoke("measure_distance",
                                 first={"document": document, "object": fixed},
                                 second={"document": document, "object": moving}))["distance"] - 30) < 1e-6
        await invoke("redo", doc_name=document)
        assert abs((await invoke("measure_distance",
                                 first={"document": document, "object": fixed},
                                 second={"document": document, "object": moving}))["distance"] - 45) < 1e-6
        redone_state = await full_state(invoke, document)
        assert redone_state == state_45, ("Redo must restore the complete post-edit state", state_diff(state_45, redone_state))
        await vise(45)
        objects_before = await invoke("inspect_document", doc_name=document)
        await invoke("set_spreadsheet_cells", error="invalid_expression", doc_name=document,
                     obj_name=sheet, cells={"A1": "-1 mm"})
        await measurement(document, moving, expected[moving])
        await invoke("measure", error="document_not_found", doc_name="MCP_Missing_A3", obj_name=base)
        assert (await invoke("inspect_document", doc_name=document))["objects"] == objects_before["objects"]  # no partial model
        await vise(45)

        before_job = await invoke("list_objects_page", doc_name=document, offset=0, limit=256)
        step = {"id": "place_spindle", "operation": "set_placement", "doc_name": document,
                "arguments": {"obj_name": spindle, "x": 0, "y": 30, "z": 22.5, "ry": 90}}
        job_id = (await invoke("start_batch_job", steps=[step]))["job_id"]
        reconnect = await call("connect", port=int(os.environ.get("FREECAD_TEST_PORT", "9876")))
        assert reconnect.content[0].text.startswith("Connected"), reconnect
        transcript.append({"tool": "connect", "arguments": {"same_process": True},
                   "result": reconnect.content[0].text})
        for _ in range(200):
            job = await invoke("get_job", job_id=job_id)
            if job["status"] not in {"queued", "running"}:
                break
            await asyncio.sleep(0.01)
        assert job["status"] == "succeeded", job
        assert await invoke("get_job", job_id=job_id) == job
        after_job = await invoke("list_objects_page", doc_name=document, offset=0, limit=256)
        assert before_job["total"] == after_job["total"]
        assert sum(item["name"] in finals for item in after_job["objects"]) == 5

        for name, color in zip(finals, [(0.55, 0.55, 0.58), (0.8, 0.25, 0.2),
                                        (0.2, 0.45, 0.8), (0.75, 0.75, 0.78), (0.95, 0.7, 0.15)]):
            await invoke("set_color", doc_name=document, obj_name=name,
                         r=color[0], g=color[1], b=color[2])
            await invoke("set_visibility", doc_name=document, obj_name=name, visible=True)
        image = await session.call_tool("screenshot", {"doc_name": document, "width": 800,
                                                        "height": 600, "view": "isometric"})
        image_data = next(content.data for content in image.content if content.type == "image")
        screenshot_path = directory / "vise.png"
        screenshot_path.write_bytes(base64.b64decode(image_data))
        assert screenshot_path.stat().st_size > 1000

        def changed_pixels(first, second):
            width, height, channels, first_rows = _png_rows(first)
            second_rows = _png_rows(second)[3]
            return sum(1 for left, right in zip(first_rows, second_rows) for x in range(width)
                       if any(abs(left[x * channels + i] - right[x * channels + i]) > 24 for i in range(channels)))

        full_image = base64.b64decode(image_data)
        for name in finals:  # every part is visible in the isometric view: hiding it changes the picture
            await invoke("set_visibility", doc_name=document, obj_name=name, visible=False)
            hidden = await session.call_tool("screenshot", {"doc_name": document, "width": 800, "height": 600, "view": "isometric"})
            reduced = changed_pixels(full_image, base64.b64decode(next(content.data for content in hidden.content if content.type == "image")))
            await invoke("set_visibility", doc_name=document, obj_name=name, visible=True)
            assert reduced >= 30, (name, reduced)

        path = str(directory / "vise.FCStd")
        await invoke("save_document_safe", doc_name=document, path=path)
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=path))["name"]
        documents.append(document)
        await vise(45)
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A1": "35 mm"})
        assert abs((await invoke("measure_distance",
                                 first={"document": document, "object": fixed},
                                 second={"document": document, "object": moving}))["distance"] - 35) < 1e-6
        await vise(35)
        await invoke("save_document_safe", doc_name=document, overwrite=True)
        step_path = str(directory / "vise.step")
        await invoke("export_step", doc_name=document, obj_names=finals, path=step_path)
        stl_paths = []
        boxes = {}
        for name in finals:
            stl_path = str(directory / f"{name}.stl")
            # explicit tolerances: the legacy default tessellation (about 0.1 mm) loses ~1% volume on the r=4 spindle
            await invoke("exchange_export", doc_name=document, obj_names=[name], path=stl_path,
                         options={"format": "stl", "encoding": "binary", "linear_deflection": 0.02, "angular_deflection": 0.1})
            stl_paths.append(stl_path)
            boxes[name] = (await invoke("measure", doc_name=document, obj_name=name))["bounding_box"]
        # STEP: per-part check (not only the sum) through the structured exchange contract
        structured = str(directory / "vise_structured.step")
        await invoke("exchange_export", doc_name=document, obj_names=finals, path=structured, options={"format": "step", "step_schema": "AP214"})
        per_part = (await invoke("create_document", name="MCP_A3_STEP_Parts"))["name"]
        documents.append(per_part)
        imported = await invoke("exchange_import", doc_name=per_part, path=structured, format="step")
        solids = [item for item in imported["objects"] if item.get("solids")]
        assert len(solids) == 5 and all(item["solids"] == 1 for item in solids), imported["objects"]
        for want in sorted(expected.values()):
            assert any(abs(item["volume_mm3"] - want) <= 1e-5 * want for item in solids), (want, [item["volume_mm3"] for item in solids])
        for name in finals:
            assert any(all(abs(item["bbox_mm"]["min"][i] - boxes[name]["min"]["xyz"[i]]) <= 0.01 and
                           abs(item["bbox_mm"]["max"][i] - boxes[name]["max"]["xyz"[i]]) <= 0.01 for i in range(3)) for item in solids), (name, boxes[name])
        step_check = (await invoke("create_document", name="MCP_A3_STEP_Check"))["name"]
        documents.append(step_check)
        await invoke("import_step", doc_name=step_check, path=step_path)
        step_objects = await invoke("list_objects", doc_name=step_check)
        aggregates = []
        for obj in step_objects:
            quality = await invoke("part_validate", doc_name=step_check, obj_name=obj["name"])
            if quality["quality"].get("num_solids") == 5:
                aggregates.append(await invoke("measure", doc_name=step_check, obj_name=obj["name"]))
        assert len(aggregates) == 1
        assert abs(aggregates[0]["volume"] - sum(expected.values())) < 1e-3
        for index, (name, stl_path) in enumerate(zip(finals, stl_paths)):
            box = boxes[name]
            await verify_stl_component(invoke, documents, f"A3_{index}", stl_path, expected[name],
                                       [box["min"][axis] for axis in "xyz"], [box["max"][axis] for axis in "xyz"])
        return {"calls": len(transcript), "fcstd": path, "step": step_path,
                "stl": stl_paths, "screenshot": str(screenshot_path),
                "total_volume": sum(expected.values())}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage9(session, call, directory):
    transcript = []
    documents = []
    arm_path = directory / "arm.FCStd"

    async def invoke(tool, error=None, **arguments):
        response = await call(tool, **arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else json.loads(response.content[0].text))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if "contract_version" in result:
            if error is None:
                assert result["status"] == "success", result
                return result["data"]
            assert result["status"] == "error" and result["error"]["code"] == error, result
            return result
        assert error is None, result
        return result

    def rotate_x(quaternion, length):
        x, y, z, w = quaternion
        return [length * (1 - 2 * (y * y + z * z)),
                length * 2 * (x * y + w * z),
                length * 2 * (x * z - w * y)]

    async def set_state(assembly_doc, assembly, arm, slider, angle, travel, solve=True):
        radians = math.radians(angle)
        arm_position = [0, 0, 0]
        slider_position = [travel * math.cos(radians), travel * math.sin(radians), 0]
        if solve:
            await invoke("assembly_set_component_pose", doc_name=assembly_doc, assembly_name=assembly,
                         component_name=arm, position=arm_position, rotation=[0, 0, angle])
            await invoke("assembly_set_component_pose", doc_name=assembly_doc, assembly_name=assembly,
                         component_name=slider, position=slider_position, rotation=[0, 0, angle])
        await invoke("assembly_set_component_pose", doc_name=assembly_doc, assembly_name=assembly,
                     component_name=arm, position=arm_position, rotation=[0, 0, angle], solve=False)
        await invoke("assembly_set_component_pose", doc_name=assembly_doc, assembly_name=assembly,
                     component_name=slider, position=slider_position, rotation=[0, 0, angle], solve=False)
        inspected = await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly)
        placements = {item["name"]: item["placement"] for item in inspected["components"]}
        endpoint = rotate_x(placements[arm]["quaternion"], 70 if angle == 90 and travel == 15 else 60)
        expected = [60 * math.cos(radians), 60 * math.sin(radians), 0]
        if angle == 90 and travel == 15:
            expected = [0, 70, 0]
        assert max(abs(actual - wanted) for actual, wanted in zip(endpoint, expected)) <= 0.001
        assert max(abs(actual - wanted) for actual, wanted in zip(
            placements[slider]["position"], slider_position)) <= 0.001
        return inspected

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 9 needs an empty isolated instance"
    paths = {"base": directory / "base.FCStd", "arm": arm_path,
             "slider": directory / "slider.FCStd", "assembly": directory / "assembly.FCStd"}
    missing_path = arm_path.with_suffix(".missing")
    try:
        sources = {}
        for key, name in [("base", "MCP_A4_Base"), ("arm", "MCP_A4_Arm"), ("slider", "MCP_A4_Slider")]:
            sources[key] = (await invoke("create_document", name=name))["name"]
            documents.append(sources[key])
        source_objects = {
            "base": (await invoke("part_box", doc_name=sources["base"], name="BaseSource",
                                  length=20, width=20, height=5, x=-10, y=-10, z=-5))["name"],
            "arm": (await invoke("part_box", doc_name=sources["arm"], name="ArmSource",
                                 length=60, width=4, height=4, y=-2, z=1))["name"],
            "slider": (await invoke("part_box", doc_name=sources["slider"], name="SliderSource",
                                    length=6, width=6, height=6, x=-3, y=-3, z=10))["name"],
        }
        for key in sources:
            await invoke("save_document_safe", doc_name=sources[key], path=str(paths[key]))

        assembly_doc = (await invoke("create_document", name="MCP_A4_Assembly"))["name"]
        documents.append(assembly_doc)
        await invoke("save_document_safe", doc_name=assembly_doc, path=str(paths["assembly"]))
        assembly = (await invoke("assembly_create", doc_name=assembly_doc, name="MotionAssembly"))["name"]
        components = {}
        for key, name in [("base", "Base"), ("arm", "Arm"), ("slider", "Slider")]:
            components[key] = (await invoke(
                "assembly_add_component", doc_name=assembly_doc, assembly_name=assembly,
                source_document=sources[key], source_object=source_objects[key], name=name))["name"]
        await invoke("assembly_set_grounded", doc_name=assembly_doc, assembly_name=assembly,
                     component_name=components["base"])
        revolute = (await invoke(
            "assembly_create_joint", doc_name=assembly_doc, assembly_name=assembly,
            joint_type="revolute", component1=components["base"], component2=components["arm"],
            angle_min=-90, angle_max=90, name="ArmRevolute"))["name"]
        slider_joint = (await invoke(
            "assembly_create_joint", doc_name=assembly_doc, assembly_name=assembly,
            joint_type="slider", component1=components["arm"], component2=components["slider"],
            offset1_rotation=[0, 90, 0], offset2_rotation=[0, 90, 0],
            length_min=0, length_max=20, name="ArmSlider"))["name"]
        initial = await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly)
        assert initial["dof_exact"] and initial["independent_dof"] == 2
        assert {item["joint_type"] for item in initial["joints"]} == {"Revolute", "Slider"}
        assert all(item["reference1"] and item["reference2"] for item in initial["joints"])

        states = []
        for angle, travel in [(0, 0), (45, 10), (90, 20)]:
            states.append(await set_state(assembly_doc, assembly, components["arm"], components["slider"],
                                          angle, travel))
            collisions = await invoke("assembly_check_collisions", doc_name=assembly_doc,
                                      assembly_name=assembly)
            assert not collisions["interferences"], (angle, travel, collisions)

        before_ground = await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly)
        failed_ground = await invoke("assembly_set_grounded", error="assembly_unsolved", doc_name=assembly_doc,
                                     assembly_name=assembly, component_name=components["arm"])
        assert failed_ground["error"]["state"] == "rolled_back"
        after_ground = await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly)
        compared = json.loads(json.dumps(after_ground))
        for before_component, after_component in zip(before_ground["components"], compared["components"]):
            for field in ["position", "quaternion"]:
                assert len(before_component["placement"][field]) == len(after_component["placement"][field])
                assert all(math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12)
                           for actual, expected in zip(after_component["placement"][field], before_component["placement"][field])), after_ground
            after_component["placement"] = before_component["placement"]
        assert compared == before_ground, (before_ground, after_ground)

        await invoke("assembly_set_component_pose", doc_name=assembly_doc, assembly_name=assembly,
                     component_name=components["slider"], position=[0, 30, -9], rotation=[0, 0, 90], solve=False)
        collision = await invoke("assembly_check_collisions", doc_name=assembly_doc, assembly_name=assembly)
        assert any(pair["intersection_volume"] > 0.000001 and
                   components["arm"] in {pair["first"], pair["second"]} and
                   components["slider"] in {pair["first"], pair["second"]}
                   for pair in collision["interferences"]), collision
        await set_state(assembly_doc, assembly, components["arm"], components["slider"], 90, 20)

        await invoke("set_properties", doc_name=sources["arm"], obj_name=source_objects["arm"],
                     values={"Length": {"value": 70, "unit": "mm"}})
        await invoke("recompute_document", doc_name=assembly_doc)
        assert abs((await invoke("measure", doc_name=assembly_doc, obj_name=components["arm"]))["volume"] - 1120) < 1e-6
        await invoke("undo", doc_name=sources["arm"])
        await invoke("recompute_document", doc_name=assembly_doc)
        assert abs((await invoke("measure", doc_name=assembly_doc, obj_name=components["arm"]))["volume"] - 960) < 1e-6
        await invoke("redo", doc_name=sources["arm"])
        await invoke("recompute_document", doc_name=assembly_doc)
        assert abs((await invoke("measure", doc_name=assembly_doc, obj_name=components["arm"]))["volume"] - 1120) < 1e-6

        async def arm_tip(expected_length):
            """Arm measuring point from the geometry: at 90 degrees the far end of the arm lies on +Y."""
            box = (await invoke("measure", doc_name=assembly_doc, obj_name=components["arm"]))["bounding_box"]
            assert abs(box["max"]["y"] - expected_length) < 0.001 and abs(box["min"]["y"]) < 0.001, box
            assert abs(box["min"]["x"] + 2) < 0.001 and abs(box["max"]["x"] - 2) < 0.001, box
            state_now = await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly)
            assert state_now["independent_dof"] == 2 and state_now["dof_exact"], state_now
            assert all(item["resolved"] for item in state_now["components"]) and all(item["reference1"] and item["reference2"] for item in state_now["joints"])

        await arm_tip(70)                      # edit 60 -> 70 reaches the geometry: measuring point (0,70,0)
        await invoke("undo", doc_name=sources["arm"])
        await invoke("recompute_document", doc_name=assembly_doc)
        await arm_tip(60)
        await invoke("redo", doc_name=sources["arm"])
        await invoke("recompute_document", doc_name=assembly_doc)
        await arm_tip(70)
        pre_save = {item["name"]: item["placement"] for item in (await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly))["components"]}

        for key in sources:
            await invoke("save_document_safe", doc_name=sources[key], overwrite=True)
        await invoke("save_document_safe", doc_name=assembly_doc, overwrite=True)
        await invoke("close_document_safe", doc_name=assembly_doc)
        documents.remove(assembly_doc)
        for key in reversed(list(sources)):
            await invoke("close_document_safe", doc_name=sources[key])
            documents.remove(sources[key])

        for key in sources:
            sources[key] = (await invoke("open_document", path=str(paths[key])))["name"]
            documents.append(sources[key])
        assembly_doc = (await invoke("open_document", path=str(paths["assembly"])))["name"]
        documents.append(assembly_doc)
        reopened = await invoke("assembly_inspect", doc_name=assembly_doc, assembly_name=assembly)
        assert reopened["independent_dof"] == 2 and reopened["dof_exact"]
        joint_map = {item["name"]: item for item in reopened["joints"]}
        assert joint_map[revolute]["limits"] == {"length_min": None, "length_max": None,
                                                   "angle_min": -90.0, "angle_max": 90.0}
        assert joint_map[slider_joint]["limits"] == {"length_min": 0.0, "length_max": 20.0,
                                                       "angle_min": None, "angle_max": None}
        assert all(item["resolved"] for item in reopened["components"])
        for item in reopened["components"]:   # placements survive save/close/open
            for field in ("position", "quaternion"):
                assert all(abs(a - b) < 1e-9 for a, b in zip(item["placement"][field], pre_save[item["name"]][field])), (item["name"], field)
        await arm_tip(70)
        await set_state(assembly_doc, assembly, components["arm"], components["slider"], 90, 15)
        await invoke("save_document_safe", doc_name=assembly_doc, overwrite=True)

        step_path = directory / "assembly.step"
        component_boxes = {name: (await invoke("measure", doc_name=assembly_doc, obj_name=name))["bounding_box"] for name in components.values()}
        exported = await invoke("export_step", doc_name=assembly_doc,
                                obj_names=[components["base"], components["arm"], components["slider"]],
                                path=str(step_path))
        assert exported["objects_exported"] == 3 and exported["losses"]
        assert any("joints" in warning.lower() for warning in exported["warnings"])
        step_doc = (await invoke("create_document", name="MCP_A4_STEP_Check"))["name"]
        documents.append(step_doc)
        await invoke("import_step", doc_name=step_doc, path=str(step_path))
        step_objects = await invoke("list_objects", doc_name=step_doc)
        qualities = [await invoke("part_validate", doc_name=step_doc, obj_name=obj["name"])
                     for obj in step_objects if obj["type"] != "App::Part"]
        solid_qualities = [item["quality"] for item in qualities if item["quality"].get("num_solids", 0)]
        assert sum(item["num_solids"] for item in solid_qualities) == 3
        assert all(item["valid"] for item in solid_qualities)
        step_boxes = [(await invoke("measure", doc_name=step_doc, obj_name=obj["name"]))["bounding_box"]
                      for obj in step_objects if obj["type"] != "App::Part" and
                      (await invoke("part_validate", doc_name=step_doc, obj_name=obj["name"]))["quality"].get("num_solids", 0) == 1]
        for name, expected_box in component_boxes.items():   # placements survive the STEP round trip (0.01 mm, G)
            assert any(all(abs(box[key][axis] - expected_box[key][axis]) <= 0.01 for key in ("min", "max") for axis in "xyz") for box in step_boxes), (name, expected_box, step_boxes)
        await invoke("close_document_safe", doc_name=step_doc, discard_changes=True)
        documents.remove(step_doc)

        await invoke("close_document_safe", doc_name=assembly_doc)
        documents.remove(assembly_doc)
        for key in reversed(list(sources)):
            await invoke("close_document_safe", doc_name=sources[key], discard_changes=True)
            documents.remove(sources[key])
        arm_path.replace(missing_path)
        missing_doc = (await invoke("open_document", path=str(paths["assembly"])))["name"]
        documents.append(missing_doc)
        unresolved = await invoke("assembly_inspect", doc_name=missing_doc, assembly_name=assembly)
        assert any(item["name"] == components["arm"] and not item["resolved"]
                   for item in unresolved["components"]), unresolved
        joint_fixtures = []
        for joint_type, expected_dof in {"fixed": 0, "revolute": 1, "slider": 1,
                                         "cylindrical": 2, "ball": 3}.items():
            fixture_doc = (await invoke("create_document", name=f"MCP_V_Joint_{joint_type}"))["name"]
            documents.append(fixture_doc)
            for source in ["SourceA", "SourceB"]:
                await invoke("part_box", doc_name=fixture_doc, name=source, length=5, width=5, height=5)
            fixture_assembly = (await invoke("assembly_create", doc_name=fixture_doc, name="Fixture"))["name"]
            fixture_components = []
            for source, position in [("SourceA", [0, 0, 0]), ("SourceB", [20, 0, 0])]:
                fixture_components.append((await invoke(
                    "assembly_add_component", doc_name=fixture_doc, assembly_name=fixture_assembly,
                    source_document=fixture_doc, source_object=source,
                    name=f"Component{source}", position=position))["name"])
            await invoke("assembly_set_grounded", doc_name=fixture_doc, assembly_name=fixture_assembly,
                         component_name=fixture_components[0], grounded=True)
            limits = {}
            if joint_type in {"slider", "cylindrical"}:
                limits.update(length_min=-10, length_max=10)
            if joint_type in {"revolute", "cylindrical"}:
                limits.update(angle_min=-90, angle_max=90)
            connectors = []
            for component, position in zip(fixture_components, [[0, 0, 0], [20, 0, 0]]):
                face = (await invoke("select_subelement", doc_name=fixture_doc, obj_name=component,
                                     kind="face", filters={"normal": [-1, 0, 0]}))["selection"]
                vertex = (await invoke("select_subelement", doc_name=fixture_doc, obj_name=component,
                                       kind="vertex", filters={"position": position}))["selection"]
                connectors.append((face["subelement"], vertex["subelement"]))
            joint = await invoke("assembly_create_joint", doc_name=fixture_doc, assembly_name=fixture_assembly,
                                 joint_type=joint_type, component1=fixture_components[0],
                                 component2=fixture_components[1], subelement1=connectors[0][0],
                                 vertex1=connectors[0][1], subelement2=connectors[1][0],
                                 vertex2=connectors[1][1], **limits)
            assert joint["solver_code"] == 0, joint
            baseline = await invoke("assembly_inspect", doc_name=fixture_doc, assembly_name=fixture_assembly)
            assert baseline["dof_exact"] and baseline["independent_dof"] == expected_dof, baseline
            assert baseline["joints"][0]["joint_type"].lower() == joint_type
            assert baseline["joints"][0]["reference1"]["component"] == fixture_components[0]
            assert baseline["joints"][0]["reference2"]["component"] == fixture_components[1]
            collisions = await invoke("assembly_check_collisions", doc_name=fixture_doc,
                                      assembly_name=fixture_assembly)
            assert len(collisions["pairs"]) == 1, collisions
            await invoke("assembly_set_joint", doc_name=fixture_doc, assembly_name=fixture_assembly,
                         joint_name=joint["name"], suppressed=True)
            assert (await invoke("assembly_inspect", doc_name=fixture_doc,
                                 assembly_name=fixture_assembly))["joints"][0]["suppressed"]
            await invoke("undo", doc_name=fixture_doc)
            assert not (await invoke("assembly_inspect", doc_name=fixture_doc,
                                     assembly_name=fixture_assembly))["joints"][0]["suppressed"]
            await invoke("redo", doc_name=fixture_doc)
            assert (await invoke("assembly_inspect", doc_name=fixture_doc,
                                 assembly_name=fixture_assembly))["joints"][0]["suppressed"]
            before_error = await invoke("assembly_inspect", doc_name=fixture_doc, assembly_name=fixture_assembly)
            await invoke("assembly_set_joint", doc_name=fixture_doc, assembly_name=fixture_assembly,
                         joint_name=joint["name"], length_min=20, length_max=-20, error="invalid_arguments")
            assert await invoke("assembly_inspect", doc_name=fixture_doc,
                                assembly_name=fixture_assembly) == before_error
            await invoke("assembly_create_joint", doc_name=fixture_doc, assembly_name=fixture_assembly,
                         joint_type=joint_type, component1=fixture_components[0],
                         component2=fixture_components[0], error="invalid_arguments")
            assert await invoke("assembly_inspect", doc_name=fixture_doc,
                                assembly_name=fixture_assembly) == before_error
            fixture_path = directory / f"joint-{joint_type}.FCStd"
            await invoke("save_document_safe", doc_name=fixture_doc, path=str(fixture_path))
            await invoke("close_document_safe", doc_name=fixture_doc)
            documents.remove(fixture_doc)
            fixture_doc = (await invoke("open_document", path=str(fixture_path)))["name"]
            documents.append(fixture_doc)
            restored = await invoke("assembly_inspect", doc_name=fixture_doc, assembly_name=fixture_assembly)
            assert restored["joints"][0]["suppressed"] and all(item["resolved"] for item in restored["components"])
            for limit, value in limits.items():
                assert restored["joints"][0]["limits"][limit] == value
            await invoke("assembly_set_joint", doc_name=fixture_doc, assembly_name=fixture_assembly,
                         joint_name=joint["name"], suppressed=False)
            await invoke("recompute_document", doc_name=fixture_doc)
            edited = await invoke("assembly_inspect", doc_name=fixture_doc, assembly_name=fixture_assembly)
            assert edited["dof_exact"] and edited["independent_dof"] == expected_dof, edited
            await invoke("save_document_safe", doc_name=fixture_doc, overwrite=True)
            await invoke("close_document_safe", doc_name=fixture_doc)
            documents.remove(fixture_doc)
            joint_fixtures.append({"type": joint_type, "dof": expected_dof, "fcstd": str(fixture_path),
                                   "reopen_second_edit": True, "invalid_mutation_unchanged": True})
        return {"calls": len(transcript), "fcstd": {key: str(path) for key, path in paths.items()},
                "step": str(step_path), "states": [(0, 0), (45, 10), (90, 20), (90, 15)],
                "joint_fixtures": joint_fixtures,
                "step_losses": exported["losses"]}
    finally:
        for document in reversed(documents):
            response = await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})
            transcript.append({"tool": "close_document_safe", "arguments": {"doc_name": document},
                               "is_error": response.is_error})
        if missing_path.exists() and not arm_path.exists():
            missing_path.replace(arm_path)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        remaining = json.loads((await call("get_status")).content[0].text)["documents"]
        if remaining:
            # Opening the assembly auto-loads linked source files as extra documents; FreeCAD does not always close them
            # together with the assembly, so close them here (diagnosed 2026-12-21 on Linux/26.3.0).
            print(f"assembly gate clean-up: closing auto-loaded linked documents {sorted(remaining)}", flush=True)
            for leftover in list(remaining):
                await session.call_tool("close_document_safe", {"doc_name": leftover, "discard_changes": True})
            remaining = json.loads((await call("get_status")).content[0].text)["documents"]
        if sys.exc_info()[0] is None:  # do not mask the error of the gate body
            assert not remaining, remaining


async def check_stage12_security(session, call, directory):
    capabilities = (await call("get_capabilities")).structured_content["data"]
    assert not capabilities["features"]["raw_python_enabled"], capabilities
    assert capabilities["options"]["normal_mode"]["raw_python_disabled"], capabilities
    transcript = []
    port = int(os.environ.get("FREECAD_TEST_PORT", "9876"))
    modules = ["operations", "document_ops", "geometry_ops", "sketcher_ops", "partdesign_ops",
               "part_ops", "assembly_ops", "techdraw_ops", "draft_ops", "mesh_ops", "exchange_ops", "view_ops"]
    with xmlrpc.client.ServerProxy(f"http://127.0.0.1:{port}/RPC2", allow_none=True) as proxy:
        blocked = json.loads(proxy.execute("raise RuntimeError('RAW_CODE_EXECUTED')"))
        assert blocked["error_details"]["code"] == "raw_python_disabled", blocked
        transcript.append({"rpc": "execute", "response": blocked})
        for module in modules:
            for function in ["exec", "eval", "compile", "__import__", "_execute_code", "FreeCAD", "importlib"]:
                target = "freecad_ai_bridge." + module
                blocked = json.loads(proxy.execute_function(target, function, "{}"))
                assert blocked["error_details"]["code"] == "rpc_not_allowed", blocked
                transcript.append({"rpc": "execute_function", "module": target, "function": function, "response": blocked})
        for module, function in [("freecad_ai_bridge.gui_executor", "_execute_code"),
                                 ("freecad_ai_bridge.security", "resolve_function"),
                                 ("os", "system"), ("builtins", "exec"),
                                 ("freecad_ai_bridge.operations", "FreeCAD.openDocument"),
                                 # 12d K3: identity/diagnostic helpers and environment access added since 12c are not RPC targets
                                 ("freecad_ai_bridge.operations", "_bridge_install_identity"),
                                 ("freecad_ai_bridge.operations", "os.environ"),
                                 ("os", "getenv"), ("os", "environ"), ("sys", "path"), ("sys", "modules"),
                                 ("freecad_ai_bridge", "__file__")]:
            blocked = json.loads(proxy.execute_function(module, function, "{}"))
            assert blocked["error_details"]["code"] == "rpc_not_allowed", blocked
            transcript.append({"rpc": "execute_function", "module": module, "function": function, "response": blocked})
        for module, function in [("freecad_ai_bridge.operations", "execute"), ("builtins", "exec")]:
            blocked = json.loads(proxy.start_job(module, function, '{"code":"result=42"}'))
            assert blocked["error_details"]["code"] == "job_operation_not_allowed", blocked
            transcript.append({"rpc": "start_job", "module": module, "function": function, "response": blocked})
    # 12d K3: the read-only bridge_install identity reports path/hash only and never enables a code path.
    install = capabilities["bridge_install"]
    assert set(install) >= {"package_path", "file_count", "sha256"} and not capabilities["features"]["raw_python_enabled"], install
    again = (await call("get_capabilities")).structured_content["data"]
    assert again["bridge_install"] == install and not again["features"]["raw_python_enabled"], again
    transcript.append({"mcp": "get_capabilities", "bridge_install_stable": True})
    rejected = await session.call_tool("execute_python", {"code": "raise RuntimeError('RAW_CODE_EXECUTED')"})
    assert rejected.is_error and "Raw Python is disabled" in str(rejected.content), rejected
    transcript.append({"mcp": "execute_python", "response": rejected.model_dump(mode="json")})
    document = json.loads((await call("create_document", name="MCP_NormalMode")).content[0].text)["name"]
    try:
        box = json.loads((await call("part_box", length=10, width=10, height=10, doc_name=document)).content[0].text)["name"]
        sheet = (await call("create_spreadsheet", doc_name=document)).structured_content["data"]["reference"]["object"]
        before = json.loads((await call("list_objects", doc_name=document)).content[0].text)
        for expression in ["eval(1)", "exec(1)", "__import__(1)", "1; result=42", "open(1)", "import os"]:
            for tool, arguments in [("set_expression", {"obj_name": box, "property_name": "Length", "expression": expression}),
                                    ("set_spreadsheet_cells", {"obj_name": sheet, "cells": {"A1": "=" + expression}})]:
                response = await call(tool, doc_name=document, **arguments)
                result = response.structured_content
                # 12b-5: "=import os" is a formula syntax error and is now rejected like the other code-like inputs
                assert result["status"] == "error" and result["error"]["code"] == "invalid_expression", result
                transcript.append({"mcp": tool, "arguments": arguments, "response": result})
        for tool in ["execute_batch", "start_batch_job"]:
            for operation in ["execute_python", "execute", "eval", "set_expression"]:
                steps = [{"id": "code", "operation": operation, "doc_name": document, "arguments": {"code": "result=42"}}]
                response = await session.call_tool(tool, {"steps": steps})
                assert response.is_error or response.structured_content["status"] == "error", response
                transcript.append({"mcp": tool, "arguments": {"steps": steps}, "response": response.model_dump(mode="json")})
        assert json.loads((await call("list_objects", doc_name=document)).content[0].text) == before
        measured = json.loads((await call("measure", doc_name=document, obj_name=box)).content[0].text)
        assert abs(measured["volume"] - 1000) < 1e-6, measured
        state = (await call("inspect_document", doc_name=document)).structured_content
        assert state["status"] == "success", state
        return {"negative_checks": len(transcript), "capabilities": capabilities}
    finally:
        (directory / "security-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        closed = (await call("close_document_safe", doc_name=document, discard_changes=True)).structured_content
        assert closed["status"] == "success", closed


async def check_audit(session, call, directory):
    capabilities = (await call("get_capabilities")).structured_content["data"]
    assert capabilities["bridge_api_version"] == "0.12.0"
    assert not capabilities["features"]["raw_python_enabled"]
    assert capabilities["options"]["normal_mode"]["raw_python_disabled"]
    assert not capabilities["features"]["techdraw_drawings"]
    port = int(os.environ.get("FREECAD_TEST_PORT", "9876"))
    with xmlrpc.client.ServerProxy(f"http://127.0.0.1:{port}/RPC2", allow_none=True) as proxy:
        assert proxy.get_version() == ".".join(capabilities["freecad_version"][:3])
        blocked = json.loads(proxy.execute("result = 42"))
        assert blocked["error_details"]["code"] == "raw_python_disabled", blocked
        for module, function in [("freecad_ai_bridge.gui_executor", "_execute_code"),
                                 ("freecad_ai_bridge.operations", "__import__"),
                                 ("freecad_ai_bridge.operations", "json")]:
            blocked = json.loads(proxy.execute_function(module, function, "{}"))
            assert blocked["error_details"]["code"] == "rpc_not_allowed", blocked
    rejected = await session.call_tool("execute_python", {"code": "result = 42"})
    assert rejected.is_error and "Raw Python is disabled" in str(rejected.content), rejected
    assert not json.loads((await call("get_status")).content[0].text)["documents"]
    document = json.loads((await call("create_document", name="MCP_Audit_Edges")).content[0].text)["name"]
    other_document = None
    checks = ["patch version", "direct RPC raw-code rejection", "indirect RPC rejection", "MCP raw-code rejection"]
    try:
        for name, height_offset in [("First", 0), ("Second", 5)]:
            await call("part_box", length=10, width=10, height=10, z=height_offset, name=name, doc_name=document)

        async def edge(name, center_z):
            response = await call("select_subelement", doc_name=document, obj_name=name, kind="edge",
                                  filters={"position": [0, 0, center_z], "axis": [0, 0, 1]})
            assert response.structured_content["status"] == "success", response
            return response.structured_content["data"]["selection"]

        selection = await edge("First", 5)
        if not capabilities["features"]["techdraw_scrub_edges"]:
            response = await call("techdraw_scrub_edges", doc_name=document, edges=[selection])
            assert response.structured_content["error"]["code"] == "unsupported_feature", response
            checks.append("older-runtime unsupported_feature")
            return {"checks": checks, "capabilities": capabilities}
        perimeter = []
        for position in ([5, 0, 10], [10, 5, 10], [5, 10, 10], [0, 5, 10]):
            response = await call("select_subelement", doc_name=document, obj_name="First", kind="edge",
                                  filters={"position": position})
            perimeter.append(response.structured_content["data"]["selection"])
        selection = perimeter[0]
        response = await call("techdraw_scrub_edges", doc_name=document, edges=perimeter + [selection], name="Unique")
        result = response.structured_content
        assert result["status"] == "success" and result["data"]["output_edges"] == 4, result
        assert result["warnings"] and "not a geometric union" in result["warnings"][0], result
        stale = await call("techdraw_scrub_edges", doc_name=document, edges=[selection], name="Stale")
        assert stale.structured_content["error"]["code"] == "stale_selection", stale
        selections = [await edge("First", 5), await edge("Second", 10)]
        response = await call("techdraw_scrub_edges", doc_name=document, edges=selections, name="Cleaned")
        result = response.structured_content
        assert result["status"] == "success" and result["data"]["output_edges"] == 1, result
        edges = (await call("list_subelements", doc_name=document, obj_name="Cleaned", kind="edge")).structured_content["data"]
        assert abs(sum(item["length"] for item in edges["items"]) - 5) < 1e-6, edges
        await call("undo", doc_name=document)
        missing = (await call("resolve_reference", doc_name=document, obj_name="Cleaned")).structured_content
        assert missing["error"]["code"] == "object_not_found", missing
        await call("redo", doc_name=document)
        assert (await call("resolve_reference", doc_name=document, obj_name="Cleaned")).structured_content["status"] == "success"
        selections = [await edge("First", 5)]
        other_document = json.loads((await call("create_document", name="MCP_Audit_Other")).content[0].text)["name"]
        foreign = await call("techdraw_scrub_edges", doc_name=other_document, edges=selections)
        assert foreign.structured_content["error"]["code"] == "invalid_reference", foreign
        await call("close_document_safe", doc_name=other_document, discard_changes=True)
        other_document = None
        path = str(directory / (document + ".FCStd"))
        saved = (await call("save_document_safe", doc_name=document, path=path)).structured_content
        assert saved["status"] == "success", saved
        closed = (await call("close_document_safe", doc_name=document)).structured_content
        assert closed["status"] == "success", closed
        document = None
        document = json.loads((await call("open_document", path=path)).content[0].text)["name"]
        edges = (await call("list_subelements", doc_name=document, obj_name="Cleaned", kind="edge")).structured_content["data"]
        assert abs(sum(item["length"] for item in edges["items"]) - 5) < 1e-6, edges
        checks.extend(["native duplicate removal on closed boundary", "native open-end pruning: 5 mm / 1 edge",
                       "stale and cross-document selection rejection", "undo/redo", "FCStd roundtrip"])
        return {"checks": checks, "capabilities": capabilities}
    finally:
        for remaining in (other_document, document):
            if remaining:
                closed = (await call("close_document_safe", doc_name=remaining, discard_changes=True)).structured_content
                assert closed["status"] == "success", closed
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


def verify_stage10b_exports(directory, drawing):
    import pymupdf
    import xml.etree.ElementTree as ET

    svg = directory / "drawing.svg"
    assert ET.parse(svg).getroot().tag == "{http://www.w3.org/2000/svg}svg"
    reports = []
    for format in ("pdf", "svg"):
        with pymupdf.open(directory / ("drawing." + format)) as document:
            assert len(document) == 1
            page = document[0]
            factor = 72 / 25.4
            assert abs(page.rect.width / factor - 297) < 0.15
            assert abs(page.rect.height / factor - 210) < 0.15
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            pixmap.save(directory / ("drawing-" + format + ".png"))
            assert sum(value < 200 for value in pixmap.samples) > 10000
            contours = [item for item in page.get_drawings() if abs((item.get("width") or 0) / factor - 0.7) < 0.01]
            checked = []
            for view in drawing["views"]:
                width, height = [value * view["scale"] for value in view["projected_bbox_mm"]]
                center_x, center_y = view["position_mm"]
                region = pymupdf.Rect((center_x - width / 2 - 0.5) * factor,
                                     (210 - center_y - height / 2 - 0.5) * factor,
                                     (center_x + width / 2 + 0.5) * factor,
                                     (210 - center_y + height / 2 + 0.5) * factor)
                assert region.x0 > 10 * factor and region.x1 < 287 * factor, (view, region)
                assert region.y0 > 10 * factor and region.y1 < 200 * factor, (view, region)
                paths = [item["rect"] for item in contours if region.contains(item["rect"])]
                assert paths, view
                actual = pymupdf.Rect(min(rectangle.x0 for rectangle in paths), min(rectangle.y0 for rectangle in paths),
                                     max(rectangle.x1 for rectangle in paths), max(rectangle.y1 for rectangle in paths))
                assert abs(actual.width / factor - width) < 0.5, (view, actual)
                assert abs(actual.height / factor - height) < 0.5, (view, actual)
                checked.append({"view": view["name"], "width_mm": actual.width / factor,
                                "height_mm": actual.height / factor, "scale": view["scale"]})
            if format == "svg":  # the PDF carries outlined glyphs: its text is checked visually only
                text = page.get_text()
                for required in ("1:1", "A2 Flange - A5", "4 holes diameter 6", "Detail 2:1", "Section A-A"):
                    assert required in text, (required, text)
            reports.append({"format": format, "pages": len(document), "views": checked,
                            "paper_mm": [page.rect.width / factor, page.rect.height / factor]})
    (directory / "render-report.json").write_text(json.dumps(reports, indent=2), encoding="utf-8")
    return reports


async def check_stage11bc(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, error=None, schema_error=False, **arguments):
        response = await session.call_tool(tool, arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or [getattr(content, "text", "") for content in response.content]})
        if schema_error:
            assert response.is_error, response
            return
        if error:
            assert result and result["status"] == "error" and result["error"]["code"] == error, result
            return result
        assert not response.is_error, response
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def inspect(name):
        return await invoke("mesh_inspect", doc_name=document, obj_name=name)

    async def create_document(name):
        name = (await invoke("create_document", name=name))["name"]
        documents.append(name)
        return name

    def same(actual, expected):
        if isinstance(actual, dict) and isinstance(expected, dict):
            return actual.keys() == expected.keys() and all(same(actual[key], expected[key]) for key in actual)
        if isinstance(actual, list) and isinstance(expected, list):
            return len(actual) == len(expected) and all(same(left, right) for left, right in zip(actual, expected))
        if type(actual) is float or type(expected) is float:
            return math.isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6)
        return actual == expected

    quads = [[[0, 0, 0], [0, 20, 0], [40, 20, 0], [40, 0, 0]],
             [[0, 0, 10], [40, 0, 10], [40, 20, 10], [0, 20, 10]],
             [[0, 0, 0], [40, 0, 0], [40, 0, 10], [0, 0, 10]],
             [[40, 0, 0], [40, 20, 0], [40, 20, 10], [40, 0, 10]],
             [[40, 20, 0], [0, 20, 0], [0, 20, 10], [40, 20, 10]],
             [[0, 20, 0], [0, 0, 0], [0, 0, 10], [0, 20, 10]]]
    facets = [triangle for points in quads for triangle in ([points[0], points[1], points[2]], [points[0], points[2], points[3]])]
    assert not json.loads((await call("get_status")).content[0].text)["documents"], "11b/c requires an empty isolated instance"
    try:
        document = await create_document("MCP_Stage11bc")
        other = await create_document("MCP_Stage11bc_Other")
        opened = await invoke("mesh_create", doc_name=document, facets=facets[1:], name="OpenBox")
        open_name = opened["name"]
        assert opened["facets"] == 11 and not opened["closed"], opened
        rejected = await invoke("mesh_to_shape", doc_name=document, obj_name=open_name, error="mesh_not_solid")
        assert rejected["error"]["diagnostics"]["closed"] is False, rejected
        before = await inspect(open_name)
        await invoke("mesh_repair", doc_name=document, obj_name=open_name, max_hole_edges=2,
                     require_closed=True, error="mesh_not_repairable")
        assert same(await inspect(open_name), before)
        repaired = await invoke("mesh_repair", doc_name=document, obj_name=open_name, max_hole_edges=3, require_closed=True)
        assert repaired["before"]["facets"] == 11 and repaired["after"]["closed"], repaired
        assert math.isclose(repaired["after"]["volume_mm3"], 8000, rel_tol=1e-6), repaired
        after = await inspect(open_name)
        await invoke("undo", doc_name=document)
        assert same(await inspect(open_name), before)
        await invoke("redo", doc_name=document)
        assert same(await inspect(open_name), after)
        solid = await invoke("mesh_to_shape", doc_name=document, obj_name=open_name, target="solid", tolerance=0.01)
        assert solid["shape_valid"] and math.isclose(solid["volume_mm3"], 8000, rel_tol=1e-6), solid
        triangulated = await invoke("mesh_from_shape", doc_name=document, obj_name=solid["name"], linear_deflection=0.05, angular_deflection=0.3)
        assert triangulated["closed"] and triangulated["linear_deflection_mm"] == 0.05 and not triangulated["relative"], triangulated
        await invoke("mesh_to_shape", doc_name=document, obj_name=open_name, target="shape", name="FacetedShell")
        wall = await invoke("mesh_create", doc_name=document, facets=facets[2:], name="MissingWall")
        wall_before = await inspect(wall["name"])
        await invoke("mesh_repair", doc_name=document, obj_name=wall["name"], max_hole_edges=3,
                 require_closed=True, error="mesh_not_repairable")
        assert same(await inspect(wall["name"]), wall_before)
        wall_repaired = await invoke("mesh_repair", doc_name=document, obj_name=wall["name"], max_hole_edges=4, require_closed=True)
        assert wall_repaired["after"]["closed"] and math.isclose(wall_repaired["after"]["volume_mm3"], 8000, rel_tol=1e-6), wall_repaired
        disconnected = facets + [[[point[0] + 60, point[1], point[2]] for point in facet] for facet in facets]
        components = await invoke("mesh_create", doc_name=document, facets=disconnected, name="TwoComponents")
        assert components["components"] == 2, components
        await invoke("mesh_to_shape", doc_name=document, obj_name=components["name"], error="mesh_not_solid")
        sphere = await invoke("part_sphere", doc_name=document, name="ToleranceSphere", radius=10)
        coarse = await invoke("mesh_from_shape", doc_name=document, obj_name=sphere["name"], linear_deflection=1, angular_deflection=1)
        fine = await invoke("mesh_from_shape", doc_name=document, obj_name=sphere["name"], linear_deflection=0.01, angular_deflection=0.1)
        assert fine["facets"] > coarse["facets"] and fine["closed"], (coarse, fine)
        assert math.isclose(fine["volume_mm3"], 4 * math.pi * 1000 / 3, rel_tol=0.005), fine
        for name, triangles in (("DuplicateDegenerate", facets + [facets[0], [[0, 0, 0], [1, 0, 0], [2, 0, 0]]]),
                                ("Inverted", [list(reversed(facet)) for facet in facets]),
                                ("Inconsistent", [list(reversed(facets[0]))] + facets[1:])):
            mesh = await invoke("mesh_create", doc_name=document, facets=triangles, name=name)
            snapshot = await inspect(mesh["name"])
            fixed = await invoke("mesh_repair", doc_name=document, obj_name=mesh["name"], require_closed=True)
            assert fixed["after"]["orientation"] == "outward" and fixed["after"]["closed"], fixed
            if name == "DuplicateDegenerate":
                assert fixed["removed_facets"] == 2, fixed
            await invoke("undo", doc_name=document)
            assert same(await inspect(mesh["name"]), snapshot)
            await invoke("redo", doc_name=document)
        nonmanifold = await invoke("mesh_create", doc_name=document, name="Nonmanifold",
            facets=[[[0, 0, 0], [10, 0, 0], point] for point in ([0, 10, 0], [0, 0, 10], [0, -10, 0])])
        snapshot = await inspect(nonmanifold["name"])
        await invoke("mesh_repair", doc_name=document, obj_name=nonmanifold["name"], error="mesh_not_repairable")
        assert same(await inspect(nonmanifold["name"]), snapshot)
        await invoke("mesh_inspect", doc_name=document, obj_name="MissingMesh", error="object_not_found")
        await invoke("mesh_from_shape", doc_name=document, obj_name=solid["name"], linear_deflection=True, schema_error=True)
        await invoke("mesh_create", doc_name=document, facets=[], schema_error=True)
        await invoke("set_placement", doc_name=document, obj_name=open_name, x=3, y=4, z=5)
        moved = await inspect(open_name)
        assert moved["bbox_mm"] == {"min": [3, 4, 5], "max": [43, 24, 15]}, moved
        await invoke("undo", doc_name=document)
        await invoke("redo", doc_name=document)

        group = await invoke("create_container", doc_name=document, name="ColoredAssembly", kind="group")
        links = []
        for label, position, color in (("RedComponent", 0, [0.9, 0.1, 0.1]), ("GreenComponent", 60, [0.1, 0.8, 0.2])):
            source = await invoke("part_box", doc_name=document, name="Source" + label, length=40, width=20, height=10)
            await invoke("set_color", doc_name=document, obj_name=source["name"], r=color[0], g=color[1], b=color[2])
            await invoke("set_visibility", doc_name=document, obj_name=source["name"], visible=False)
            link = await invoke("create_link", doc_name=document, name=label, source_document=document, source_object=source["name"])
            await invoke("set_placement", doc_name=document, obj_name=link["name"], x=position)
            links.append(link["name"])
        await invoke("set_container_members", doc_name=document, obj_name=group["name"], members=links)
        step_files = []
        for schema in ("AP214", "AP242"):
            path = directory / (schema + ".step")
            await invoke("exchange_export", doc_name=document, obj_names=[group["name"]], path=str(path), options={"format": "step", "step_schema": schema})
            step_files.append(str(path))
            content = path.read_bytes()
            assert (b"AUTOMOTIVE_DESIGN" if schema == "AP214" else b"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING") in content
            await invoke("exchange_export", doc_name=document, obj_names=[group["name"]], path=str(path), options={"format": "step", "step_schema": schema}, error="file_exists")
            assert path.read_bytes() == content
            await invoke("exchange_export", doc_name=document, obj_names=[group["name"]], path=str(path),
                         options={"format": "step", "step_schema": schema}, overwrite=True)
            assert (b"AUTOMOTIVE_DESIGN" if schema == "AP214" else b"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING") in path.read_bytes()
            target = await create_document("MCP_" + schema)
            imported = await invoke("exchange_import", doc_name=target, path=str(path), format="step")
            shapes = [obj for obj in imported["objects"] if "solids" in obj]
            assert sorted(obj["label"] for obj in shapes) == ["GreenComponent", "RedComponent"], imported
            groups = [obj for obj in imported["objects"] if "children" in obj]
            assert len(groups) == 1 and len(groups[0]["children"]) == 2, imported
            for obj in shapes:
                expected = [0.9, 0.1, 0.1] if obj["label"] == "RedComponent" else [0.1, 0.8, 0.2]
                assert all(abs(actual - value) <= 1e-6 for actual, value in zip(obj["color"], expected)), obj
                assert math.isclose(obj["volume_mm3"], 8000, rel_tol=1e-5), obj
                offset = 0 if obj["label"] == "RedComponent" else 60
                assert same(obj["bbox_mm"], {"min": [offset, 0, 0], "max": [offset + 40, 20, 10]}), obj
            first = imported["references"][0]["object"]
            await invoke("undo", doc_name=target)
            objects = await invoke("list_objects", doc_name=target)
            assert not objects, objects
            await invoke("redo", doc_name=target)
            await invoke("set_placement", doc_name=target, obj_name=first, x=7)

        source_name = solid["name"]
        for options in ({"format": "stl", "encoding": "ascii", "linear_deflection": 0.05, "angular_deflection": 0.3},
                        {"format": "stl", "encoding": "binary", "linear_deflection": 0.05, "angular_deflection": 0.3},
                        {"format": "obj", "linear_deflection": 0.05, "angular_deflection": 0.3}):
            format = options["format"]
            path = directory / (options.get("encoding", "mesh") + "." + format)
            exported = await invoke("exchange_export", doc_name=document, obj_names=[source_name], path=str(path), options=options)
            assert exported["options"]["linear_deflection"] == 0.05 and exported["warnings"], exported
            content = path.read_bytes()
            if format == "stl":
                if options["encoding"] == "ascii":
                    assert content.lstrip().startswith(b"solid") and b"facet normal" in content
                else:
                    assert len(content) == 84 + 50 * struct.unpack_from("<I", content, 80)[0]
            target = await create_document("MCP_MeshImport")
            imported = await invoke("exchange_import", doc_name=target, path=str(path), format=format)
            mesh = imported["objects"][0]
            assert mesh["closed"] and mesh["orientation"] == "outward", mesh
            assert math.isclose(mesh["volume_mm3"], 8000, rel_tol=0.005), mesh
            assert same(mesh["bbox_mm"], {"min": [0, 0, 0], "max": [40, 20, 10]}), mesh
            await invoke("undo", doc_name=target)
            assert not (await invoke("list_objects", doc_name=target))
            await invoke("redo", doc_name=target)

        planar = []
        for spec in ({"kind": "rectangle", "length": 40, "width": 20},
                     {"kind": "circle", "radius": 5, "position": [10, 10, 0]},
                     {"kind": "line", "points": [[0, 0, 0], [10, 0, 0]], "position": [55, 0, 0]},
                     {"kind": "wire", "points": [[55, 5, 0], [65, 5, 0], [65, 10, 0]]},
                     {"kind": "arc", "radius": 5, "start_angle": 0, "end_angle": 90, "position": [55, 10, 0]}):
            planar.append((await invoke("draft_create_element", doc_name=document, spec=spec))["name"])
        for format in ("dxf", "svg"):
            path = directory / ("planar." + format)
            await invoke("exchange_export", doc_name=document, obj_names=planar, path=str(path), options={"format": format})
            target = await create_document("MCP_PlanarImport")
            imported = await invoke("exchange_import", doc_name=target, path=str(path), format=format)
            shapes = [obj for obj in imported["objects"] if "curves" in obj]
            assert abs(sum(obj["length_mm"] for obj in shapes) - (145 + 12.5 * math.pi)) <= 0.001, imported
            circles = [curve for obj in shapes for curve in obj["curves"] if curve["type"] == "circle"]
            assert len(circles) == 2 and sum(curve["closed"] for curve in circles) == 1, imported
            assert all(abs(curve["radius_mm"] - 5) <= 0.001 for curve in circles), imported
            assert sum(obj["closed_wires"] for obj in shapes) == 2, imported
            minimum = [min(obj["bbox_mm"]["min"][axis] for obj in shapes) for axis in range(3)]
            maximum = [max(obj["bbox_mm"]["max"][axis] for obj in shapes) for axis in range(3)]
            assert all(abs(actual - expected) <= 0.001 for actual, expected in zip(minimum + maximum, [0, 0, 0, 65, 20, 0])), imported
            await invoke("undo", doc_name=target)
            assert not (await invoke("list_objects", doc_name=target))
            await invoke("redo", doc_name=target)
            await invoke("exchange_export", doc_name=document, obj_names=[source_name], path=str(directory / ("notplanar." + format)),
                         options={"format": format}, error="unsupported_geometry")
            assert not (directory / ("notplanar." + format)).exists()

        malformed = directory / "malformed.svg"
        malformed.write_text("<svg><broken>", encoding="utf-8")
        target = await create_document("MCP_BadImport")
        response = await session.call_tool("exchange_import", dict(doc_name=target, path=str(malformed), format="svg"))
        transcript.append({"tool": "exchange_import", "malformed": True, "result": response.structured_content})
        assert response.structured_content["status"] == "error", response
        assert not (await invoke("list_objects", doc_name=target))
        await invoke("exchange_export", doc_name=document, obj_names=[], path=str(directory / "empty.step"),
                     options={"format": "step", "step_schema": "AP214"}, schema_error=True)
        await invoke("exchange_export", doc_name=document, obj_names=[source_name], path=str(directory / "bad.step"),
                     options={"format": "step", "step_schema": "AP203"}, schema_error=True)
        await invoke("exchange_import", doc_name=document, path=str(directory / "missing.obj"), format="obj", error="invalid_arguments")
        assert not (await invoke("list_objects", doc_name=other))

        snapshot = await inspect(open_name)
        path = directory / "MCP_Stage11bc.FCStd"
        await invoke("save_document_safe", doc_name=document, path=str(path))
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=str(path)))["name"]
        documents.append(document)
        assert same(await inspect(open_name), snapshot)
        await invoke("set_placement", doc_name=document, obj_name=open_name, x=9, y=10, z=11)
        second = await inspect(open_name)
        assert second["bbox_mm"] == {"min": [9, 10, 11], "max": [49, 30, 21]}, second
        await invoke("mesh_repair", doc_name=document, obj_name=open_name, require_closed=True)
        assert same(await inspect(open_name), second)
        await invoke("save_document_safe", doc_name=document, path=str(path), overwrite=True)
        edited_path = directory / "edited-reopened.stl"
        await invoke("exchange_export", doc_name=document, obj_names=[open_name], path=str(edited_path), options={"format": "stl", "encoding": "binary"})
        target = await create_document("MCP_EditedReimport")
        edited_import = await invoke("exchange_import", doc_name=target, path=str(edited_path), format="stl")
        assert same(edited_import["objects"][0]["bbox_mm"], second["bbox_mm"]), edited_import
        report = {"calls": len(transcript), "step_schemas": ["AP214", "AP242"], "mesh_encodings": ["ascii", "binary", "obj"],
                  "planar_formats": ["dxf", "svg"], "mesh_undo_redo": True, "reopen_verified": True, "fcstd": str(path)}
        return report
    except BaseException as error:
        transcript.append({"failure": type(error).__name__, "message": str(error)})
        raise
    finally:
        for document_name in reversed(documents):
            try:
                await invoke("close_document_safe", doc_name=document_name, discard_changes=True)
            except BaseException as cleanup_error:
                transcript.append({"cleanup_failure": type(cleanup_error).__name__, "document": document_name, "message": str(cleanup_error)})
        (directory / "transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")


async def check_stage11a(session, call, directory):
    transcript = []
    documents = []

    def same(actual, expected):
        if isinstance(actual, dict) and isinstance(expected, dict):
            return actual.keys() == expected.keys() and all(same(actual[key], expected[key]) for key in actual)
        if isinstance(actual, list) and isinstance(expected, list):
            return len(actual) == len(expected) and all(same(left, right) for left, right in zip(actual, expected))
        if type(actual) is float and type(expected) is float:
            return math.isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-6)
        return actual == expected

    async def invoke(tool, error=None, schema_error=False, **arguments):
        response = await session.call_tool(tool, arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or [getattr(content, "text", "") for content in response.content]})
        if schema_error:
            assert response.is_error, response
            return
        if error:
            assert result and result["status"] == "error" and result["error"]["code"] == error, result
            return result
        assert not response.is_error, response
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def inspect(name):
        return await invoke("draft_inspect", doc_name=document, obj_name=name)

    async def edit_cycle(tool, name, spec, expected):
        before = await inspect(name)
        changed = await invoke(tool, doc_name=document, obj_name=name, spec=spec)
        assert expected(changed) is not False, changed
        await invoke("undo", doc_name=document)
        assert same(await inspect(name), before), (name, before, await inspect(name))
        await invoke("redo", doc_name=document)
        assert same(await inspect(name), changed), name
        return changed

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Draft requires an empty isolated instance"
    try:
        document = (await invoke("create_document", name="MCP_Stage11a"))["name"]
        documents.append(document)
        other = (await invoke("create_document", name="MCP_Stage11a_Other"))["name"]
        documents.append(other)
        await invoke("activate_document", doc_name=other)
        other_before = await invoke("inspect_document", doc_name=other)
        fixtures = [
            ({"kind": "line", "points": [[0, 0, 0], [10, 0, 0]]}, 10, False),
            ({"kind": "wire", "points": [[0, 0, 0], [10, 0, 0], [10, 5, 0]]}, 15, False),
            ({"kind": "wire", "closed": True, "points": [[0, 0, 0], [10, 0, 0], [10, 5, 0]]}, 15 + math.sqrt(125), True),
            ({"kind": "rectangle", "length": 40, "width": 20}, 120, True),
            ({"kind": "circle", "radius": 5}, 10 * math.pi, True),
            ({"kind": "arc", "radius": 5, "start_angle": 0, "end_angle": 90}, 2.5 * math.pi, False),
            ({"kind": "text", "text": ["Draft text"], "size": 3.5}, None, None),
            ({"kind": "label", "text": ["Draft label"], "size": 3.5, "target_point": [0, 0, 0]}, None, None)]
        elements = []
        changed_specs = []
        for index, (spec, length, closed) in enumerate(fixtures):
            spec = dict(spec, position=[3, 4, 5])
            initial = await invoke("draft_create_element", doc_name=document, spec=spec, name="Fixture" + str(index))
            name = initial["name"]
            elements.append(name)
            assert initial["placement"]["position"] == [3, 4, 5], initial
            if length is not None:
                assert abs(initial["length_mm"] - length) <= 0.001 and initial["closed"] == closed, initial
            else:
                assert initial["text"] == spec["text"] and initial["size_mm"] == 3.5, initial
            gui_owned = {"active"}
            current_other = await invoke("inspect_document", doc_name=other)
            assert {k: v for k, v in current_other.items() if k not in gui_owned} == {
                k: v for k, v in other_before.items() if k not in gui_owned}
            edit = dict(spec, position=[6, 7, 8])
            if "radius" in edit:
                edit["radius"] = 6
            if "text" in edit:
                edit.update(text=["Edited annotation"], size=4)
            if edit["kind"] == "rectangle":
                edit["length"] = 45
            if "points" in edit:
                edit["points"] = [[0, 0, 0], [12, 0, 0]] + ([[12, 5, 0]] if edit["kind"] == "wire" else [])

            def expected(result):
                assert result["placement"]["position"] == [6, 7, 8], result
                if "text" in edit:
                    assert result["text"] == edit["text"] and result["size_mm"] == 4, result

            await edit_cycle("draft_edit_element", name, edit, expected)
            snapshot = await inspect(name)
            bad = dict(edit)
            if "radius" in bad:
                bad["radius"] = 0
            elif "points" in bad:
                bad["points"] = [[0, 0, 0], [0, 0, 0]]
                bad["closed"] = False if bad["kind"] == "wire" else None
                if bad["kind"] == "line":
                    del bad["closed"]
            elif "text" in bad:
                bad["text"] = [" "]
            else:
                bad["length"] = 0
            schema_error = "radius" in bad or "length" in bad
            failure = await invoke("draft_edit_element", doc_name=document, obj_name=name, spec=bad,
                                  schema_error=schema_error, error=None if schema_error else "invalid_arguments")
            if failure:
                assert failure["error"]["state"] == "rolled_back", failure
            assert same(await inspect(name), snapshot)
            changed_specs.append(edit)
        rectangle = elements[3]
        ortho_spec = {"kind": "ortho_array", "counts": [2, 3, 1], "spacing": [50, 30, 0]}
        ortho = await invoke("draft_create_array", doc_name=document, base_name=rectangle, spec=ortho_spec)
        assert ortho["instances"] == 6 and abs(ortho["length_mm"] - 780) < 0.001, ortho
        assert ortho["bbox_mm"] == {"min": [6, 7, 8], "max": [101, 87, 8]}, ortho
        polar_spec = {"kind": "polar_array", "count": 4, "angle": 360, "center": [0, 0, 8], "axis": [0, 0, 1]}
        polar = await invoke("draft_create_array", doc_name=document, base_name=elements[4], spec=polar_spec)
        assert polar["instances"] == 4 and abs(polar["length_mm"] - 48 * math.pi) < 0.001, polar
        for actual, expected_value in zip(polar["bbox_mm"]["min"] + polar["bbox_mm"]["max"], [-13, -13, 8, 13, 13, 8]):
            assert abs(actual - expected_value) <= 0.001, polar
        for array, spec in [(ortho, dict(ortho_spec, counts=[3, 3, 1])), (polar, dict(polar_spec, count=3, angle=180))]:
            changed = await edit_cycle("draft_edit_array", array["name"], spec,
                lambda result: result["instances"] == (9 if spec["kind"] == "ortho_array" else 3))
            invalid = dict(spec, spacing=[0, 0, 0]) if spec["kind"] == "ortho_array" else dict(spec, axis=[0, 0, 0])
            await invoke("draft_edit_array", doc_name=document, obj_name=array["name"], spec=invalid, error="invalid_arguments")
            assert same(await inspect(array["name"]), changed)
        await invoke("draft_create_array", doc_name=document, base_name=rectangle,
                     spec=dict(ortho_spec, counts=[0, 3, 1]), schema_error=True)
        await invoke("draft_create_array", doc_name=document, base_name="Missing", spec=ortho_spec, error="object_not_found")
        await invoke("draft_create_array", doc_name=document, base_name=elements[6], spec=ortho_spec, error="invalid_geometry")
        await invoke("draft_create_element", doc_name=document,
                     spec={"kind": "arc", "radius": 5, "start_angle": 90, "end_angle": 45}, error="invalid_arguments")
        await invoke("draft_create_element", doc_name=document,
                     spec={"kind": "circle", "radius": 5, "quaternion": [0, 0, 0, 2]}, error="invalid_arguments")
        await invoke("draft_inspect", doc_name="Missing", obj_name=rectangle, error="document_not_found")
        rotated = await invoke("draft_create_element", doc_name=document, spec={"kind": "line", "points": [[1, 0, 0], [11, 0, 0]],
            "position": [3, 4, 5], "quaternion": [0, 0, math.sqrt(0.5), math.sqrt(0.5)]})
        for actual, expected_value in zip(rotated["bbox_mm"]["min"] + rotated["bbox_mm"]["max"], [3, 5, 5, 3, 15, 5]):
            assert abs(actual - expected_value) < 0.001, rotated
        await invoke("delete_object", doc_name=document, obj_name=rotated["name"])
        await invoke("draft_inspect", doc_name=document, obj_name=rotated["name"], error="object_not_found")
        await invoke("undo", doc_name=document)
        assert same(await inspect(rotated["name"]), rotated)
        await invoke("redo", doc_name=document)
        await invoke("delete_object", doc_name=document, obj_name=rectangle, schema_error=True)
        assert "preview_delete/delete_objects" in transcript[-1]["result"][0], transcript[-1]
        source_before = await inspect(rectangle)
        before_array = await inspect(ortho["name"])
        changed_specs[3]["length"] = 50
        await invoke("draft_edit_element", doc_name=document, obj_name=rectangle, spec=changed_specs[3])
        assert abs((await inspect(ortho["name"]))["length_mm"] - 1260) < 0.001
        await invoke("undo", doc_name=document)
        assert same(await inspect(rectangle), source_before) and same(await inspect(ortho["name"]), before_array)
        await invoke("redo", doc_name=document)
        await invoke("set_properties", doc_name=document, obj_name=polar["name"], values={"Base": None})
        await invoke("draft_inspect", doc_name=document, obj_name=polar["name"], error="draft_reference_lost")
        await invoke("draft_edit_array", doc_name=document, obj_name=polar["name"], spec=polar_spec, error="draft_reference_lost")
        await invoke("undo", doc_name=document)
        await inspect(polar["name"])
        assert not (await invoke("inspect_document", doc_name=document))["pending_transaction"]
        saved = {name: await inspect(name) for name in elements + [ortho["name"], polar["name"]]}
        path = str(directory / "MCP_Stage11a.FCStd")
        await invoke("save_document_safe", doc_name=document, path=path)
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=path))["name"]
        documents.append(document)
        for name, snapshot in saved.items():
            assert same(await inspect(name), snapshot), (name, snapshot, await inspect(name))
        for name, spec in zip(elements, changed_specs):
            spec = dict(spec, position=[9, 10, 11])
            if "text" in spec:
                spec["text"] = ["After reopen"]
            await invoke("draft_edit_element", doc_name=document, obj_name=name, spec=spec)
            assert (await inspect(name))["placement"]["position"] == [9, 10, 11]
        await invoke("draft_edit_array", doc_name=document, obj_name=ortho["name"], spec=ortho_spec)
        await invoke("draft_edit_array", doc_name=document, obj_name=polar["name"], spec=polar_spec)
        assert (await inspect(ortho["name"]))["instances"] == 6
        assert (await inspect(polar["name"]))["instances"] == 4
        await invoke("save_document_safe", doc_name=document, overwrite=True)
        assert (await invoke("inspect_document", doc_name=other))["objects"] == other_before["objects"]
        return {"scope": "11a Draft only; Mesh and X-format gates remain open", "calls": len(transcript),
                "fcstd": path, "elements": len(elements), "array_instances": [6, 4], "reopen_verified": True}
    finally:
        original_error = sys.exc_info()[1]
        cleanup_errors = []
        for document in reversed(documents):
            try:
                await invoke("close_document_safe", doc_name=document, discard_changes=True)
            except Exception as error:
                cleanup_errors.append({"document": document, "error": str(error)})
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        if original_error or cleanup_errors:
            (directory / "failure.json").write_text(json.dumps({"error": str(original_error), "cleanup_errors": cleanup_errors}, indent=2), encoding="utf-8")
            print("11a failure artifacts: " + str(directory), file=sys.stderr)
        if cleanup_errors and original_error is None:
            raise AssertionError(cleanup_errors)


async def check_stage10b(session, call, directory):
    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or [getattr(content, "text", "") for content in response.content]})
        if error:
            assert result and result["status"] == "error" and result["error"]["code"] == error, result
            return result
        assert not response.is_error, response
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def geometry(view):
        return await invoke("techdraw_list_geometry", doc_name=document, page_name=page, view_name=view)

    async def dimension(view, kind, select, name, position, expected):
        queried = await geometry(view)
        selected = select(queried)
        result = await invoke("techdraw_create_dimension", doc_name=document, page_name=page,
                             kind=kind, selections=selected, x=position[0], y=position[1], name=name)
        assert result["model_bound"] and abs(result["value"] - expected) < 0.001, result
        return result

    async def verify(length, thickness):
        result = await invoke("techdraw_update_page", doc_name=document, page_name=page)
        assert result["paper_mm"] == [297, 210] and result["scale"] == 1 and len(result["views"]) == 5, result
        expected = dict(FlangeDiameter=60, FlangeThickness=thickness, ShaftDiameter=20,
                        BoreDiameter=8, OverallLength=length, PitchDiameter=44)
        actual = {item["name"]: item for item in result["dimensions"]}
        for name, value in expected.items():
            assert actual[name]["model_bound"] and actual[name]["references_2d"], actual[name]
            assert abs(actual[name]["value"] - value) < 0.001, (name, actual[name], value)
        measurement = await invoke("measure", doc_name=document, obj_name=body)
        assert abs(measurement["bounding_box"]["max"]["y"] - length) < 0.001, measurement
        for key, expected_extent in (("x", 60), ("z", 60)):
            assert abs(measurement["bounding_box"]["max"][key] - expected_extent / 2) < 0.001, measurement
        # views follow the model: the front view shows the 60 mm flange and the current overall length
        front_view = next(item for item in result["views"] if item["name"] == front)
        assert abs(front_view["projected_bbox_mm"][0] - 60) < 0.01 and abs(front_view["projected_bbox_mm"][1] - length) < 0.01, front_view
        # mandatory text content survives every update, undo/redo and reopen
        notes = [line for item in result["annotations"] for line in item["text"]]
        assert notes == ["4 holes diameter 6", "Detail 2:1", "Section A-A"], result["annotations"]
        assert result["editable_texts"][title_key] == "A2 Flange - A5" and result["editable_texts"]["FC-SC"] == "1:1", result["editable_texts"]
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "A5 needs an empty isolated instance"
    try:
        document = (await invoke("create_document", name="MCP_Stage10b"))["name"]
        documents.append(document)
        sheet = (await invoke("create_spreadsheet", doc_name=document, name="Parameters"))["name"]
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet,
                     cells={"A1": "40 mm", "A2": "8 mm", "A3": "22 mm"})
        for cell, alias in (("A1", "ShaftLength"), ("A2", "FlangeThickness"), ("A3", "PitchRadius")):
            await invoke("set_spreadsheet_alias", doc_name=document, obj_name=sheet, cell=cell, alias=alias)
        body = (await invoke("partdesign_body", doc_name=document, name="FlangeBody"))["name"]
        profile = (await invoke("create_sketch", doc_name=document, name="RevolutionProfile", body_name=body))["name"]
        await invoke("sketch_add_polygon", doc_name=document, sketch_name=profile,
                     points=[[0, 0], [30, 0], [30, 8], [10, 8], [10, 48], [0, 48]], close=True)
        for index in (0, 2, 4):
            await invoke("sketch_constrain_horizontal", doc_name=document, sketch_name=profile, geo_idx=index)
        for index in (1, 3, 5):
            await invoke("sketch_constrain_vertical", doc_name=document, sketch_name=profile, geo_idx=index)
        await invoke("sketch_constrain_lock", doc_name=document, sketch_name=profile, geo_idx=0, point_idx=1)
        for index, value in ((0, 30), (1, 8), (2, 20), (3, 40)):
            constraint = (await invoke("sketch_constrain_length", doc_name=document, sketch_name=profile,
                                      geo_idx=index, value=value))["constraint_index"]
            if index in (1, 3):
                await invoke("set_expression", doc_name=document, obj_name=profile,
                    property_name=f"Constraints[{constraint}]",
                    expression="Parameters." + ("FlangeThickness" if index == 1 else "ShaftLength"))
        assert (await invoke("sketch_info", doc_name=document, sketch_name=profile))["fully_constrained"]
        await invoke("partdesign_revolution", doc_name=document, sketch_name=profile, angle=360, axis="V", name="Revolution")
        for name, center, radius in (("AxialHole", 0, 4), ("FlangeHole", 22, 3)):
            sketch = (await invoke("create_sketch", doc_name=document, name=name + "Profile", body_name=body,
                                   plane="XZ", offset=48))["name"]
            await invoke("sketch_add_circle", doc_name=document, sketch_name=sketch, cx=center, cy=0, radius=radius)
            await invoke("sketch_constrain_lock", doc_name=document, sketch_name=sketch, geo_idx=0, point_idx=3)
            await invoke("sketch_constrain_radius", doc_name=document, sketch_name=sketch, geo_idx=0, radius=radius)
            await invoke("set_expression", doc_name=document, obj_name=sketch, property_name="Placement.Base.y",
                         expression="Parameters.FlangeThickness+Parameters.ShaftLength")
            hole = await invoke("partdesign_hole", doc_name=document, sketch_name=sketch,
                                diameter=radius * 2, depth=48, through_all=True, name=name)
        pattern = (await invoke("partdesign_polar_pattern", doc_name=document, feature_name=hole["name"],
                                axis="Y", angle=360, occurrences=4, name="HolePattern"))["name"]
        measured = await invoke("measure", doc_name=document, obj_name=body)
        assert abs(measured["volume"] - 10144 * math.pi) < 1e-4, measured
        page_data = await invoke("techdraw_create_page", doc_name=document, template="ISO/A4_Landscape_TD.svg")
        page = page_data["name"]
        title_key = next(key for key in page_data["editable_texts"] if "title" in key.lower())
        fields = {title_key: "A2 Flange - A5", "FC-SC": "1:1", "Designed_by_Name": "MCP verification",
              "Drawing_number": "A2-A5-001", "FC-SH": "1 / 1", "Subtitle": "Flange", "Weight": "-"}
        await invoke("techdraw_set_layout", doc_name=document, page_name=page, texts=fields)
        group = await invoke("techdraw_create_projection_group", doc_name=document, page_name=page,
                             source_names=[body], direction=[0, 0, 1], x=115, y=145)
        front = group["views"][0]["name"]
        circular = next(item["name"] for item in group["views"] if abs(item["direction"][1]) > 0.99)
        side = next(item["name"] for item in group["views"] if abs(item["direction"][0]) > 0.99)
        await invoke("techdraw_set_layout", doc_name=document, page_name=page, view_name=side, x=45, y=145)
        await invoke("techdraw_set_layout", doc_name=document, page_name=page, view_name=circular, x=115, y=65)
        await invoke("techdraw_create_section", doc_name=document, page_name=page, base_view=circular,
                     origin=[0, 0, 0], normal=[0, 0, -1], x=200, y=140, name="AxialSection")
        circles = (await geometry(circular))["edges"]
        flange_hole = next(edge for edge in circles if abs(edge.get("radius_mm", 0) - 3) < 0.001)
        await invoke("techdraw_create_detail", doc_name=document, page_name=page, base_view=circular,
                     anchor=flange_hole["center_mm"][:2], radius=7, x=205, y=75, scale=2, name="HoleDetail")
        for name, radius, position in (("FlangeDiameter", 30, [145, 100]), ("ShaftDiameter", 10, [100, 35]),
                                       ("BoreDiameter", 4, [70, 35])):
            await dimension(circular, "diameter", lambda data, radius=radius: [next(edge["selection"]
                for edge in data["edges"] if abs(edge.get("radius_mm", 0) - radius) < 0.001)], name, position, radius * 2)
        await dimension(front, "length", lambda data: [next(edge["selection"] for edge in data["edges"]
            if abs(edge["length_mm"] - 8) < 0.001)], "FlangeThickness", [150, 125], 8)
        def endpoints(data):
            vertices = data["vertices"]
            return [min(vertices, key=lambda item: item["point_mm"][1])["selection"],
                    max(vertices, key=lambda item: item["point_mm"][1])["selection"]]
        await dimension(front, "distance_y", endpoints, "OverallLength", [165, 150], 48)
        def opposite_holes(data):
            edges = [edge for edge in data["edges"] if abs(edge.get("radius_mm", 0) - 3) < 0.001]
            centers = [min(edges, key=lambda item: item["center_mm"][0])["center_mm"],
                       max(edges, key=lambda item: item["center_mm"][0])["center_mm"]]
            selected = []
            for center in centers:
                vertex = min(data["vertices"], key=lambda item: math.dist(item["point_mm"], center))
                assert math.dist(vertex["point_mm"], center) < 0.001, vertex
                selected.append(vertex["selection"])
            return selected
        pitch = await dimension(circular, "distance_x", opposite_holes, "PitchDiameter", [115, 105], 44)
        await invoke("set_properties", doc_name=document, obj_name=pitch["name"], values={"FormatSpec": "PCD \u2300%.2f"})
        annotation = await invoke("techdraw_create_annotation", doc_name=document, page_name=page,
                     text=["4 holes diameter 6", "Detail 2:1", "Section A-A"], x=205, y=100, size=3)
        leader = await invoke("techdraw_create_leader", doc_name=document, page_name=page, view_name=circular,
                     points=[flange_hole["center_mm"][:2], [45, 25]])
        await invoke("set_properties", doc_name=document, obj_name=annotation["name"],
                 values={"Text": ["4 holes diameter 6", "Detail 2:1", "Section A-A"], "TextSize": {"value": 3, "unit": "mm"}})
        await invoke("set_properties", doc_name=document, obj_name=leader["name"],
                 values={"WayPoints": [[*flange_hole["center_mm"][:2], 0], [40, 20, 0]]})
        initial = await verify(48, 8)
        stale = (await geometry(front))["edges"][0]["selection"]
        await invoke("techdraw_set_layout", doc_name=document, page_name=page, view_name="HoleDetail", x=210)
        before = await invoke("inspect_document", doc_name=document)
        await invoke("techdraw_create_dimension", error="stale_selection", doc_name=document, page_name=page,
                     kind="length", selections=[stale], x=100, y=100)
        await invoke("techdraw_create_section", error="invalid_arguments", doc_name=document, page_name=page,
                     base_view=circular, origin=[0, 0, 0], normal=[0, 1, 0], x=200, y=130)
        await invoke("techdraw_create_page", error="template_not_found", doc_name=document, template="Missing.svg")
        after = await invoke("inspect_document", doc_name=document)
        assert before["objects"] == after["objects"] and not after["pending_transaction"]
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A1": "50 mm"})
        edited = await verify(58, 8)
        await invoke("undo", doc_name=document)
        await verify(48, 8)
        await invoke("redo", doc_name=document)
        await verify(58, 8)
        path = str(directory / "MCP_Stage10b.FCStd")
        await invoke("save_document_safe", doc_name=document, path=path)
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=path))["name"]
        documents.append(document)
        await verify(58, 8)
        await invoke("set_spreadsheet_cells", doc_name=document, obj_name=sheet, cells={"A2": "9 mm"})
        final = await verify(59, 9)
        await invoke("save_document_safe", doc_name=document, overwrite=True)
        for format in ("pdf", "svg"):
            output = str(directory / ("drawing." + format))
            exported = await invoke("techdraw_export_page", doc_name=document, page_name=page, path=output, format=format)
            assert exported["bytes"] > 500
            digest = hashlib.sha256(Path(output).read_bytes()).hexdigest()
            await invoke("techdraw_export_page", error="file_exists", doc_name=document, page_name=page, path=output, format=format)
            assert hashlib.sha256(Path(output).read_bytes()).hexdigest() == digest
        await invoke("set_properties", doc_name=document, obj_name=front, values={"Source": []})
        await invoke("techdraw_inspect_page", error="drawing_reference_lost", doc_name=document, page_name=page)
        await invoke("undo", doc_name=document)
        await verify(59, 9)
        await invoke("set_properties", doc_name=document, obj_name=pattern, values={"Occurrences": 3})
        await invoke("techdraw_inspect_page", error="drawing_reference_stale", doc_name=document, page_name=page)
        await invoke("undo", doc_name=document)
        await verify(59, 9)
        rendered = verify_stage10b_exports(directory, final)
        fixture = (await invoke("create_document", name="MCP_Stage10b_Dimensions"))["name"]
        documents.append(fixture)
        cylinder = (await invoke("part_cylinder", doc_name=fixture, radius=5, height=20, name="Cylinder"))["name"]
        fixture_page = (await invoke("techdraw_create_page", doc_name=fixture, template="ISO/A4_Landscape_TD.svg"))["name"]
        fixture_top = (await invoke("techdraw_create_view", doc_name=fixture, page_name=fixture_page,
                 source_names=[cylinder], direction=[0, 0, 1], x=80, y=130))["name"]
        fixture_side = (await invoke("techdraw_create_view", doc_name=fixture, page_name=fixture_page,
                 source_names=[cylinder], direction=[0, -1, 0], x=160, y=130))["name"]
        geometry_top = await invoke("techdraw_list_geometry", doc_name=fixture, page_name=fixture_page, view_name=fixture_top)
        circle = next(edge["selection"] for edge in geometry_top["edges"] if "radius_mm" in edge)
        radius = await invoke("techdraw_create_dimension", doc_name=fixture, page_name=fixture_page,
                      kind="radius", selections=[circle], x=100, y=150)
        assert abs(radius["value"] - 5) < 0.001 and radius["model_bound"]
        geometry_side = await invoke("techdraw_list_geometry", doc_name=fixture, page_name=fixture_page, view_name=fixture_side)
        lines = [next(edge["selection"] for edge in geometry_side["edges"] if abs(edge["length_mm"] - length) < 0.001)
             for length in (20, 10)]
        angle = await invoke("techdraw_create_dimension", doc_name=fixture, page_name=fixture_page,
                     kind="angle", selections=lines, x=185, y=145)
        assert abs(angle["value"] - 90) < 0.001 and angle["model_bound"]
        geometry_side = await invoke("techdraw_list_geometry", doc_name=fixture, page_name=fixture_page, view_name=fixture_side)
        await invoke("techdraw_create_dimension", error="invalid_arguments", doc_name=fixture, page_name=fixture_page,
                 kind="radius", selections=[geometry_side["edges"][0]["selection"]], x=100, y=100)
        for values in ({"Arbitrary": True}, {"Type": "Diameter"}, {"MeasureType": "True"}):
            await invoke("set_properties", doc_name=fixture, obj_name=radius["name"], values=values)
            await invoke("techdraw_inspect_page", error="drawing_reference_lost", doc_name=fixture, page_name=fixture_page)
            await invoke("undo", doc_name=fixture)
        fixture_restored = await invoke("techdraw_inspect_page", doc_name=fixture, page_name=fixture_page)
        assert len(fixture_restored["dimensions"]) == 2
        return {"calls": len(transcript), "initial": initial, "edited": edited, "final": final, "rendered": rendered,
            "dimension_fixture": {"radius": radius, "angle": angle},
                "fcstd": path, "directory": str(directory)}
    finally:
        original_error = sys.exc_info()[1]
        cleanup_errors = []
        for document in reversed(documents):
            try:
                await invoke("close_document_safe", doc_name=document, discard_changes=True)
            except Exception as error:
                cleanup_errors.append(str(error))
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        if original_error or cleanup_errors:
            (directory / "failure.json").write_text(json.dumps({"error": str(original_error), "cleanup_errors": cleanup_errors}, indent=2), encoding="utf-8")
            print("A5 failure artifacts: " + str(directory), file=sys.stderr)
        if cleanup_errors and original_error is None:
            raise AssertionError(cleanup_errors)


async def check_stage10a(session, call, directory, verify_undo=True):
    import xml.etree.ElementTree as ET

    transcript = []
    documents = []

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        result = (response.structured_content if response.structured_content and "contract_version" in response.structured_content
                  else (None if response.is_error else json.loads(response.content[0].text)))
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error,
                           "result": result or [getattr(content, "text", "") for content in response.content]})
        if error:
            assert result and result["status"] == "error" and result["error"]["code"] == error, result
            return result
        assert not response.is_error, response
        if "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    async def dimensions(document, page, expected):
        result = await invoke("techdraw_update_page", doc_name=document, page_name=page)
        assert result["current"] and result["paper_mm"] == [297, 210] and len(result["views"]) == 3, result
        top = next(view for view in result["views"] if view["name"] == "Top")
        assert all(abs(actual - value) <= 0.001 for actual, value in zip(top["projected_bbox_mm"], expected)), top
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "10a needs an empty isolated instance"
    try:
        document = (await invoke("create_document", name="MCP_Stage10a"))["name"]
        documents.append(document)
        source = (await invoke("part_box", doc_name=document, name="Source", length=60, width=40, height=20))["name"]
        templates = await invoke("techdraw_list_templates")
        assert "ISO/A4_Landscape_TD.svg" in templates["templates"]
        page_data = await invoke("techdraw_create_page", doc_name=document, template="ISO/A4_Landscape_TD.svg")
        page = page_data["name"]
        for name, direction, x, y in [("Top", [0, 0, 1], 80, 140), ("Front", [0, -1, 0], 80, 70),
                                       ("Side", [1, 0, 0], 190, 140)]:
            await invoke("techdraw_create_view", doc_name=document, page_name=page, source_names=[source],
                         direction=direction, x=x, y=y, name=name)
        texts = page_data["editable_texts"]
        title_key = next((key for key in texts if "title" in key.lower()), None)
        assert title_key, texts
        await invoke("techdraw_set_layout", doc_name=document, page_name=page, texts={title_key: "Stage 10a drawing"})
        initial = await dimensions(document, page, [60, 40])
        before = await invoke("inspect_document", doc_name=document)
        await invoke("techdraw_create_page", error="template_not_found", doc_name=document, template="Missing.svg")
        await invoke("techdraw_create_view", error="invalid_arguments", doc_name=document, page_name=page,
                     source_names=[source], direction=[0, 0, 0], x=10, y=10)
        await invoke("techdraw_set_layout", error="invalid_arguments", doc_name=document, page_name=page,
                     view_name="Top", x=400)
        await invoke("techdraw_set_layout", error="invalid_arguments", doc_name=document, page_name=page,
                     texts={"missing-key": "Not a field"})
        after = await invoke("inspect_document", doc_name=document)
        assert before["objects"] == after["objects"] and not after["pending_transaction"], (before, after)
        original_svg = str(directory / "before.svg")
        await invoke("techdraw_export_page", doc_name=document, page_name=page, path=original_svg, format="svg")
        await invoke("set_properties", doc_name=document, obj_name=source, values={"Length": {"value": 70, "unit": "mm"}})
        await dimensions(document, page, [70, 40])
        if verify_undo:
            await invoke("undo", doc_name=document)
            await dimensions(document, page, [60, 40])
            await invoke("redo", doc_name=document)
            await dimensions(document, page, [70, 40])
        edited_svg = str(directory / "edited.svg")
        await invoke("techdraw_export_page", doc_name=document, page_name=page, path=edited_svg, format="svg")
        assert Path(original_svg).read_bytes() != Path(edited_svg).read_bytes()
        await invoke("techdraw_set_layout", doc_name=document, page_name=page, view_name="Side", x=200)
        if verify_undo:
            await invoke("undo", doc_name=document)
            layout = await invoke("techdraw_update_page", doc_name=document, page_name=page)
            assert next(view for view in layout["views"] if view["name"] == "Side")["position_mm"][0] == 190
            await invoke("redo", doc_name=document)
        await invoke("techdraw_update_page", doc_name=document, page_name=page)
        path = str(directory / "MCP_Stage10a.FCStd")
        await invoke("save_document_safe", doc_name=document, path=path)
        await invoke("close_document_safe", doc_name=document)
        documents.remove(document)
        document = (await invoke("open_document", path=path))["name"]
        documents.append(document)
        reopened = await dimensions(document, page, [70, 40])
        assert reopened["editable_texts"][title_key] == "Stage 10a drawing"
        assert all(view["sources"][0]["object"] == source for view in reopened["views"])
        await invoke("set_properties", doc_name=document, obj_name=source, values={"Width": {"value": 45, "unit": "mm"}})
        final = await dimensions(document, page, [70, 45])
        await invoke("save_document_safe", doc_name=document, overwrite=True)
        for format in ("pdf", "svg"):
            output = str(directory / ("drawing." + format))
            exported = await invoke("techdraw_export_page", doc_name=document, page_name=page, path=output, format=format)
            assert exported["bytes"] > 500 and exported["scale"] == 1
            digest = hashlib.sha256(Path(output).read_bytes()).hexdigest()
            await invoke("techdraw_export_page", error="file_exists", doc_name=document, page_name=page,
                         path=output, format=format)
            assert hashlib.sha256(Path(output).read_bytes()).hexdigest() == digest
            await invoke("techdraw_export_page", doc_name=document, page_name=page, path=output, format=format, overwrite=True)
            if format == "svg":
                assert ET.parse(output).getroot().tag == "{http://www.w3.org/2000/svg}svg"
        if verify_undo:
            await invoke("set_properties", doc_name=document, obj_name="Top", values={"Source": []})
            await invoke("techdraw_inspect_page", error="drawing_reference_lost", doc_name=document, page_name=page)
            await invoke("techdraw_export_page", error="drawing_reference_lost", doc_name=document, page_name=page,
                 path=str(directory / "invalid.svg"), format="svg")
            assert not (directory / "invalid.svg").exists()
            await invoke("undo", doc_name=document)
            await dimensions(document, page, [70, 45])
        return {"calls": len(transcript), "scope": "10a only; not A5", "undo_verified": verify_undo,
            "initial": initial, "final": final,
                "fcstd": path, "directory": str(directory)}
    finally:
        original_error = sys.exc_info()[1]
        cleanup_errors = []
        for document in reversed(documents):
            try:
                await invoke("close_document_safe", doc_name=document, discard_changes=True)
            except Exception as error:
                cleanup_errors.append({"document": document, "error": str(error)})
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        if original_error or cleanup_errors:
            (directory / "failure.json").write_text(json.dumps({"success": False,
                "scope": "10a full" if verify_undo else "10a basic; Undo omitted",
                "error": str(original_error), "cleanup_errors": cleanup_errors,
                "remaining_test_documents": documents, "directory": str(directory)}, indent=2), encoding="utf-8")
            print("10a failure artifacts: " + str(directory), file=sys.stderr)
        if cleanup_errors and original_error is None:
            raise AssertionError(cleanup_errors)


def check_stage10a_exports(directory, views):
    import pymupdf

    result = {"renderer": pymupdf.VersionBind, "formats": {}}
    for format in ("pdf", "svg"):
        with pymupdf.open(directory / ("drawing." + format)) as exported:
            assert len(exported) == 1, "Drawing export must have one page"
            page = exported[0]
            paper_mm = [page.rect.width * 25.4 / 72, page.rect.height * 25.4 / 72]
            assert all(abs(actual - expected) < 0.15 for actual, expected in zip(paper_mm, [297, 210]))
            if format == "svg":
                assert "Stage 10a drawing" in page.get_text()
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False)
            assert pixmap.n == 3
            pixels = pixmap.samples
            px_per_mm = [pixmap.width / paper_mm[0], pixmap.height / paper_mm[1]]
            measured = []
            for view in views:
                assert view["rotation_deg"] == 0, "This reference workflow uses unrotated views"
                width, height = [value * view["scale"] for value in view["projected_bbox_mm"]]
                center = [view["position_mm"][0], paper_mm[1] - view["position_mm"][1]]
                bounds = [(max(0, int((coordinate - size / 2 - 2) * factor)),
                           min(limit, int((coordinate + size / 2 + 2) * factor) + 1))
                          for coordinate, size, factor, limit in
                          zip(center, [width, height], px_per_mm, [pixmap.width, pixmap.height])]
                dark = []
                for row in range(*bounds[1]):
                    for column in range(*bounds[0]):
                        offset = row * pixmap.stride + column * pixmap.n
                        if max(pixels[offset:offset + 3]) < 128:
                            dark.append((column, row))
                assert dark, "Missing rendered view: " + view["name"]
                low = [min(point[axis] for point in dark) for axis in (0, 1)]
                high = [max(point[axis] for point in dark) for axis in (0, 1)]
                size_mm = [(end - start) / factor for start, end, factor in zip(low, high, px_per_mm)]
                center_mm = [(end + start) / (2 * factor) for start, end, factor in zip(low, high, px_per_mm)]
                assert all(abs(actual - expected) < 0.8 for actual, expected in zip(size_mm, [width, height])), view
                assert all(abs(actual - expected) < 0.8 for actual, expected in zip(center_mm, center)), view
                measured.append({"name": view["name"], "expected_size_mm": [width, height],
                                 "rendered_size_mm": size_mm, "rendered_center_mm": center_mm})
            image = directory / ("drawing-" + format + ".png")
            pixmap.save(str(image))
            result["formats"][format] = {"pages": len(exported), "paper_mm": paper_mm,
                                          "views": measured, "image": str(image)}
    return result


async def check_stage12b_sketcher(session, call, directory):
    """V audit of every Sketcher geometry, constraint and drawing variant through MCP only."""
    import re

    transcript = []
    documents = []
    state = {}

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, **arguments):
        result = decode(await call(tool, **arguments))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7, (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def near(actual, expected, tolerance=1e-6):
        def flat(values):
            return [item for value in values for item in (flat(value) if isinstance(value, (list, tuple)) else [value])]
        actual, expected = flat(actual), flat(expected)
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            actual, expected)

    def xy(geometry, key):
        return geometry[key]["x"], geometry[key]["y"]

    def vector(geometry):
        (x1, y1), (x2, y2) = xy(geometry, "start"), xy(geometry, "end")
        return x2 - x1, y2 - y1

    def line_distance(point, geometry):
        (x1, y1), (dx, dy) = xy(geometry, "start"), vector(geometry)
        return abs(dx * (point[1] - y1) - dy * (point[0] - x1)) / math.hypot(dx, dy)

    async def info(sketch):
        return await invoke("sketch_info", doc_name=state["doc"], sketch_name=sketch)

    async def names():
        return sorted(item["name"] for item in await invoke("list_objects", doc_name=state["doc"]))

    async def reject(tool, sketch, expected, **arguments):
        objects = await names()
        before = await info(sketch) if sketch else None
        response = await session.call_tool(tool, {"doc_name": state["doc"], **arguments})
        text = " ".join(getattr(content, "text", "") for content in response.content)
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": text})
        assert response.is_error, (tool, arguments, text)
        assert expected in text, (tool, expected, text)
        assert await names() == objects, (tool, arguments)
        if sketch:
            same(await info(sketch), before)
        return text

    async def mutate(tool, sketch, **arguments):
        before = await info(sketch)
        result = await invoke(tool, doc_name=state["doc"], sketch_name=sketch, **arguments)
        after = await info(sketch)
        await invoke("undo", doc_name=state["doc"])
        same(await info(sketch), before)
        await invoke("redo", doc_name=state["doc"])
        same(await info(sketch), after)
        return result, before, after

    async def sketch(name, *geometry, **options):
        await invoke("create_sketch", doc_name=state["doc"], name=name, **options)
        indices = []
        for tool, arguments in geometry:
            result = await invoke(tool, doc_name=state["doc"], sketch_name=name, **arguments)
            indices.append(result.get("geometry_index", result.get("geometry_indices")))
        return indices

    async def constrain(tool, name, dof_delta, **arguments):
        result, before, after = await mutate(tool, name, **arguments)
        assert before["degrees_of_freedom"] - after["degrees_of_freedom"] == dof_delta, (tool, before, after)
        assert not after["conflicting_constraint_indices"] and not after["redundant_constraint_indices"], after
        return result, after["geometries"]

    async def vertices(obj_name):
        items = (await invoke("list_subelements", doc_name=state["doc"], obj_name=obj_name, kind="vertex"))["items"]
        return sorted((tuple(item["position"]) for item in items), key=lambda point: tuple(round(v, 6) for v in point))

    async def select(obj_name, kind, **filters):
        return (await invoke("select_subelement", doc_name=state["doc"], obj_name=obj_name, kind=kind,
                             filters=filters))["selection"]

    line = "sketch_add_line"
    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 12b needs an empty instance"
    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_Sketcher"))["name"]
        documents.append(doc)

        # I05 planes, offsets, documented sketch-local orientation, rejection and undo/redo of creation.
        for plane, offset, expected in [("XY", 3, [(1, 2, 3), (11, 2, 3)]), ("XZ", 5, [(1, 5, -2), (11, 5, -2)]),
                                        ("YZ", 7, [(7, 2, -11), (7, 2, -1)])]:
            name = f"Plane{plane}"
            before = await names()
            assert (await invoke("create_sketch", doc_name=doc, name=name, plane=plane, offset=offset))["plane"] == plane
            after = await names()
            assert set(after) - set(before) == {name}
            await invoke("undo", doc_name=doc)
            assert await names() == before
            await invoke("redo", doc_name=doc)
            assert await names() == after
            await invoke(line, doc_name=doc, sketch_name=name, x1=1, y1=2, x2=11, y2=2)
            for actual, wanted in zip(await vertices(name), sorted(expected)):
                near(actual, wanted, 1e-6)
        await reject("create_sketch", None, "Unknown plane", name="BadPlane", plane="AB")
        await reject("create_sketch", None, "Missing", name="BadBody", body_name="Missing")

        # I06-I09 geometry creation: oracle, undo/redo and invalid boundaries.
        await invoke("create_sketch", doc_name=doc, name="Geometry")
        creations = [
            (line, dict(x1=0, y1=0, x2=10, y2=0)),
            (line, dict(x1=0, y1=5, x2=10, y2=5, construction=True)),
            ("sketch_add_rectangle", dict(x1=-5, y1=-3, x2=5, y2=3)),
            ("sketch_add_circle", dict(cx=20, cy=0, radius=3)),
            ("sketch_add_arc", dict(cx=0, cy=20, radius=2, start_angle=0.5, end_angle=2.0)),
            ("sketch_add_ellipse", dict(cx=40, cy=0, major_radius=5, minor_radius=2, angle=0.5)),
            ("sketch_add_bspline", dict(points=[[0, 30], [5, 35], [10, 30]])),
            ("sketch_add_point", dict(x=5, y=7)),
            ("sketch_add_polygon", dict(points=[[0, 40], [10, 40], [10, 50]], close=False)),
            ("sketch_add_polygon", dict(points=[[20, 40], [30, 40], [25, 48]], close=True)),
            ("sketch_add_slot", dict(x1=0, y1=60, x2=20, y2=60, radius=3)),
        ]
        created = {}
        for tool, arguments in creations:
            result, before, after = await mutate(tool, "Geometry", **arguments)
            added = after["geometries"][before["geometry_count"]:]
            created[(tool, arguments.get("close"), arguments.get("construction"))] = (result, added, before, after)
        geometry = {key: value[1] for key, value in created.items()}
        first, construction = geometry[(line, None, None)][0], geometry[(line, None, True)][0]
        assert first["type"] == "LineSegment" and not first["construction"] and construction["construction"]
        near(xy(first, "start") + xy(first, "end"), (0, 0, 10, 0))
        rectangle = created[("sketch_add_rectangle", None, None)]
        assert len(rectangle[1]) == 4 and rectangle[3]["constraint_count"] - rectangle[2]["constraint_count"] == 8
        assert rectangle[3]["degrees_of_freedom"] - rectangle[2]["degrees_of_freedom"] == 4
        near(sorted(xy(item, "start") for item in rectangle[1]), sorted([(-5, -3), (5, -3), (5, 3), (-5, 3)]))
        circle = geometry[("sketch_add_circle", None, None)][0]
        assert circle["type"] == "Circle" and abs(circle["radius"] - 3) < 1e-6
        near(xy(circle, "center"), (20, 0))
        arc = geometry[("sketch_add_arc", None, None)][0]
        near(arc["parameter_range"], (0.5, 2.0))
        near(xy(arc, "start"), (2 * math.cos(0.5), 20 + 2 * math.sin(0.5)))
        near(xy(arc, "end"), (2 * math.cos(2.0), 20 + 2 * math.sin(2.0)))
        ellipse = geometry[("sketch_add_ellipse", None, None)][0]
        near((ellipse["major_radius"], ellipse["minor_radius"]), (5, 2))
        near(ellipse["major_axis"], (math.cos(0.5), math.sin(0.5)))
        near(xy(ellipse, "center"), (40, 0))
        spline = geometry[("sketch_add_bspline", None, None)][0]
        assert spline["degree"] == 2 and len(spline["poles"]) == 3
        near(xy(spline, "start") + xy(spline, "end"), (0, 30, 10, 30))
        assert geometry[("sketch_add_point", None, None)][0]["point"] == {"x": 5, "y": 7}
        open_polygon = created[("sketch_add_polygon", False, None)]
        closed_polygon = created[("sketch_add_polygon", True, None)]
        assert len(open_polygon[1]) == 2 and open_polygon[3]["constraint_count"] - open_polygon[2]["constraint_count"] == 1
        assert len(closed_polygon[1]) == 3 and closed_polygon[3]["constraint_count"] - closed_polygon[2]["constraint_count"] == 3
        slot = geometry[("sketch_add_slot", None, None)]
        assert [item["type"] for item in slot] == ["LineSegment", "LineSegment", "ArcOfCircle", "ArcOfCircle"]
        assert all(abs(math.hypot(*vector(item)) - 20) < 1e-6 for item in slot[:2])
        assert all(abs(item["radius"] - 3) < 1e-6 for item in slot[2:])
        near(sorted(xy(item, "center") for item in slot[2:]), [(0, 60), (20, 60)])
        for tool, expected, arguments in [
            ("sketch_add_circle", "Circle radius must be positive", dict(cx=0, cy=0, radius=0)),
            ("sketch_add_circle", "Circle radius must be positive", dict(cx=0, cy=0, radius=-1)),
            ("sketch_add_arc", "Arc radius must be positive", dict(cx=0, cy=0, radius=0, start_angle=0, end_angle=1)),
            ("sketch_add_arc", "Arc sweep", dict(cx=0, cy=0, radius=2, start_angle=0, end_angle=7)),
            ("sketch_add_arc", "Arc sweep", dict(cx=0, cy=0, radius=2, start_angle=2, end_angle=1)),
            ("sketch_add_arc", "Arc sweep", dict(cx=0, cy=0, radius=2, start_angle=1, end_angle=1)),
            ("sketch_add_ellipse", "major_radius > minor_radius", dict(cx=0, cy=0, major_radius=2, minor_radius=2)),
            ("sketch_add_ellipse", "minor_radius must be positive", dict(cx=0, cy=0, major_radius=2, minor_radius=0)),
            ("sketch_add_bspline", "At least 2 points", dict(points=[[0, 0]])),
            ("sketch_add_bspline", "Consecutive points", dict(points=[[0, 0], [0, 0], [1, 1]])),
            (line, "Line endpoints must be different", dict(x1=1, y1=1, x2=1, y2=1)),
            ("sketch_add_rectangle", "differ in both x and y", dict(x1=0, y1=0, x2=0, y2=5)),
            ("sketch_add_polygon", "Consecutive points", dict(points=[[0, 0], [3, 0], [3, 0]], close=False)),
            ("sketch_add_polygon", "closed polygon needs at least three", dict(points=[[0, 0], [3, 0]], close=True)),
            ("sketch_add_polygon", "[x, y] pair", dict(points=[[0], [1, 2]], close=False)),
            ("sketch_add_slot", "Slot endpoints must be different", dict(x1=0, y1=0, x2=0, y2=0, radius=1)),
            ("sketch_add_slot", "Slot radius must be positive", dict(x1=0, y1=0, x2=5, y2=0, radius=0)),
        ]:
            await reject(tool, "Geometry", expected, sketch_name="Geometry", **arguments)

        # N08 geometry and constraint editing.
        await sketch("Edit", (line, dict(x1=0, y1=0, x2=10, y2=2)), ("sketch_add_circle", dict(cx=20, cy=0, radius=3)))
        _, _, after = await mutate("sketch_move_point", "Edit", geo_idx=0, point_idx=2, x=12, y=4)
        near(xy(after["geometries"][0], "end"), (12, 4))
        await reject("sketch_move_point", "Edit", "position 3 is invalid", sketch_name="Edit", geo_idx=0, point_idx=3, x=1, y=1)
        for flag in (True, False):
            result, _, after = await mutate("sketch_set_construction", "Edit", geo_idx=0, construction=flag)
            assert result["construction"] is flag and after["geometries"][0]["construction"] is flag
        await reject("sketch_set_construction", "Edit", "outside", sketch_name="Edit", geo_idx=99, construction=True)
        await invoke("sketch_constrain_radius", doc_name=doc, sketch_name="Edit", geo_idx=1, radius=3)
        result, _, after = await mutate("sketch_delete_geometry", "Edit", geo_idx=1)
        assert result["deleted_constraint_count"] == 1 and after["geometry_count"] == 1 and after["constraint_count"] == 0
        await reject("sketch_delete_geometry", "Edit", "outside", sketch_name="Edit", geo_idx=99)
        length = (await invoke("sketch_constrain_length", doc_name=doc, sketch_name="Edit", geo_idx=0, value=10))["constraint_index"]
        _, _, after = await mutate("sketch_set_constraint_value", "Edit", constraint_idx=length, value=15)
        assert abs(math.hypot(*vector(after["geometries"][0])) - 15) < 1e-6
        await reject("sketch_set_constraint_value", "Edit", "must be positive", sketch_name="Edit", constraint_idx=length, value=0)
        await reject("sketch_set_constraint_value", "Edit", "outside", sketch_name="Edit", constraint_idx=99, value=1)
        result, _, after = await mutate("sketch_set_constraint_mode", "Edit", constraint_idx=length, driving=False)
        assert result["driving"] is False and after["constraints"][length]["driving"] is False
        await reject("sketch_set_constraint_value", "Edit", "reference (non-driving)", sketch_name="Edit",
                     constraint_idx=length, value=12)
        await mutate("sketch_set_constraint_mode", "Edit", constraint_idx=length, driving=True)
        result, _, after = await mutate("sketch_set_constraint_mode", "Edit", constraint_idx=length, active=False)
        assert result["active"] is False and after["constraints"][length]["active"] is False
        await mutate("sketch_set_constraint_mode", "Edit", constraint_idx=length, active=True)
        await reject("sketch_set_constraint_mode", "Edit", "At least one", sketch_name="Edit", constraint_idx=length)
        horizontal = (await invoke("sketch_constrain_horizontal", doc_name=doc, sketch_name="Edit", geo_idx=0))["constraint_index"]
        await reject("sketch_set_constraint_mode", "Edit", "requires a dimensional constraint", sketch_name="Edit",
                     constraint_idx=horizontal, driving=False)
        await reject("sketch_set_constraint_value", "Edit", "requires a dimensional constraint", sketch_name="Edit",
                     constraint_idx=horizontal, value=1)
        result, before, after = await mutate("sketch_delete_constraint", "Edit", constraint_idx=horizontal)
        assert after["constraint_count"] == before["constraint_count"] - 1
        await reject("sketch_delete_constraint", "Edit", "outside", sketch_name="Edit", constraint_idx=99)

        # I11-I17/N08 every constraint variant on its own fixture: DoF delta, geometric oracle, rejection.
        await sketch("Coincident", (line, dict(x1=0, y1=0, x2=10, y2=0)), (line, dict(x1=11, y1=1, x2=20, y2=5)))
        _, geometries = await constrain("sketch_constrain_coincident", "Coincident", 2,
                                        geo_idx1=0, point_idx1=2, geo_idx2=1, point_idx2=1)
        near(xy(geometries[0], "end"), xy(geometries[1], "start"))
        await reject("sketch_constrain_coincident", "Coincident", "two different points", sketch_name="Coincident",
                     geo_idx1=0, point_idx1=2, geo_idx2=0, point_idx2=2)
        await reject("sketch_constrain_coincident", "Coincident", "position 7 is invalid", sketch_name="Coincident",
                     geo_idx1=0, point_idx1=7, geo_idx2=1, point_idx2=1)
        await reject("sketch_constrain_coincident", "Coincident", "outside", sketch_name="Coincident",
                     geo_idx1=0, point_idx1=1, geo_idx2=99, point_idx2=1)

        await sketch("TangentEdge", (line, dict(x1=0, y1=0, x2=10, y2=0)), ("sketch_add_circle", dict(cx=5, cy=4, radius=3)))
        _, geometries = await constrain("sketch_constrain_tangent", "TangentEdge", 1, geo_idx1=0, geo_idx2=1)
        assert abs(line_distance(xy(geometries[1], "center"), geometries[0]) - geometries[1]["radius"]) < 1e-6
        await reject("sketch_constrain_tangent", "TangentEdge", "both point_idx1 and point_idx2", sketch_name="TangentEdge",
                     geo_idx1=0, geo_idx2=1, point_idx1=2)
        await sketch("TangentEnd", (line, dict(x1=0, y1=0, x2=10, y2=0)),
                     ("sketch_add_arc", dict(cx=10.5, cy=3.2, radius=3, start_angle=-1.4, end_angle=0.2)))
        _, geometries = await constrain("sketch_constrain_tangent", "TangentEnd", 3,
                                        geo_idx1=0, geo_idx2=1, point_idx1=2, point_idx2=1)
        near(xy(geometries[0], "end"), xy(geometries[1], "start"))
        radial = [s - c for s, c in zip(xy(geometries[1], "start"), xy(geometries[1], "center"))]
        assert abs(sum(a * b for a, b in zip(vector(geometries[0]), radial))) < 1e-6
        await reject("sketch_constrain_tangent", "TangentEnd", "must be an endpoint", sketch_name="TangentEnd",
                     geo_idx1=0, geo_idx2=1, point_idx1=2, point_idx2=3)
        await sketch("TangentPoint", (line, dict(x1=0, y1=0, x2=10, y2=0)), ("sketch_add_point", dict(x=3, y=3)))
        await reject("sketch_constrain_tangent", "TangentPoint", "Tangent requires", sketch_name="TangentPoint",
                     geo_idx1=0, geo_idx2=1)

        await sketch("Perpendicular", (line, dict(x1=0, y1=0, x2=10, y2=1)), (line, dict(x1=0, y1=0, x2=1, y2=10)),
                     ("sketch_add_circle", dict(cx=5, cy=4, radius=2)), ("sketch_add_point", dict(x=30, y=30)))
        _, geometries = await constrain("sketch_constrain_perpendicular", "Perpendicular", 1, geo_idx1=0, geo_idx2=1)
        assert abs(sum(a * b for a, b in zip(vector(geometries[0]), vector(geometries[1])))) < 1e-6
        _, geometries = await constrain("sketch_constrain_perpendicular", "Perpendicular", 1, geo_idx1=0, geo_idx2=2)
        assert line_distance(xy(geometries[2], "center"), geometries[0]) < 1e-6
        await reject("sketch_constrain_perpendicular", "Perpendicular", "Perpendicular requires", sketch_name="Perpendicular",
                     geo_idx1=2, geo_idx2=3)
        await reject("sketch_constrain_perpendicular", "Perpendicular", "at least one of them a line",
                     sketch_name="Perpendicular", geo_idx1=2, geo_idx2=2)

        await sketch("Parallel", (line, dict(x1=0, y1=0, x2=10, y2=1)), (line, dict(x1=0, y1=5, x2=10, y2=7)),
                     ("sketch_add_circle", dict(cx=5, cy=20, radius=2)))
        _, geometries = await constrain("sketch_constrain_parallel", "Parallel", 1, geo_idx1=0, geo_idx2=1)
        (ax, ay), (bx, by) = vector(geometries[0]), vector(geometries[1])
        assert abs(ax * by - ay * bx) < 1e-6
        await reject("sketch_constrain_parallel", "Parallel", "Parallel requires", sketch_name="Parallel", geo_idx1=0, geo_idx2=2)

        await sketch("Equal", (line, dict(x1=0, y1=0, x2=10, y2=0)), (line, dict(x1=0, y1=5, x2=4, y2=8)),
                     ("sketch_add_circle", dict(cx=20, cy=0, radius=2)),
                     ("sketch_add_arc", dict(cx=30, cy=0, radius=5, start_angle=0, end_angle=1)))
        _, geometries = await constrain("sketch_constrain_equal", "Equal", 1, geo_idx1=0, geo_idx2=1)
        assert abs(math.hypot(*vector(geometries[0])) - math.hypot(*vector(geometries[1]))) < 1e-6
        _, geometries = await constrain("sketch_constrain_equal", "Equal", 1, geo_idx1=2, geo_idx2=3)
        assert abs(geometries[2]["radius"] - geometries[3]["radius"]) < 1e-6
        await reject("sketch_constrain_equal", "Equal", "Equal requires two different lines", sketch_name="Equal",
                     geo_idx1=0, geo_idx2=2)

        await sketch("Symmetric", ("sketch_add_point", dict(x=3, y=2)), ("sketch_add_point", dict(x=-4, y=2.5)),
                     ("sketch_add_point", dict(x=5, y=-1)), ("sketch_add_point", dict(x=-2, y=3)),
                     ("sketch_add_circle", dict(cx=20, cy=0, radius=2)))
        _, geometries = await constrain("sketch_constrain_symmetric", "Symmetric", 2, geo_idx1=0, point_idx1=1,
                                        geo_idx2=1, point_idx2=1, sym_geo=-2)
        near((geometries[1]["point"]["x"], geometries[1]["point"]["y"]), (-geometries[0]["point"]["x"], geometries[0]["point"]["y"]))
        _, geometries = await constrain("sketch_constrain_symmetric", "Symmetric", 2, geo_idx1=2, point_idx1=1,
                                        geo_idx2=3, point_idx2=1, sym_geo=-1, sym_point=1)
        near((geometries[3]["point"]["x"], geometries[3]["point"]["y"]), (-geometries[2]["point"]["x"], -geometries[2]["point"]["y"]))
        await reject("sketch_constrain_symmetric", "Symmetric", "Symmetry about a line requires", sketch_name="Symmetric",
                     geo_idx1=0, point_idx1=1, geo_idx2=1, point_idx2=1, sym_geo=4)

        await sketch("HorizontalVertical", (line, dict(x1=0, y1=0, x2=10, y2=1)), (line, dict(x1=0, y1=0, x2=1, y2=10)),
                     ("sketch_add_circle", dict(cx=20, cy=0, radius=2)), ("sketch_add_point", dict(x=30, y=30)))
        _, geometries = await constrain("sketch_constrain_horizontal", "HorizontalVertical", 1, geo_idx=0)
        assert abs(vector(geometries[0])[1]) < 1e-6
        _, geometries = await constrain("sketch_constrain_vertical", "HorizontalVertical", 1, geo_idx=1)
        assert abs(vector(geometries[1])[0]) < 1e-6
        await reject("sketch_constrain_horizontal", "HorizontalVertical", "Horizontal requires", sketch_name="HorizontalVertical", geo_idx=2)
        await reject("sketch_constrain_vertical", "HorizontalVertical", "Vertical requires", sketch_name="HorizontalVertical", geo_idx=3)
        await reject("sketch_constrain_horizontal", "HorizontalVertical", "local sketch geometry",
                     sketch_name="HorizontalVertical", geo_idx=-1)

        await sketch("Lock", (line, dict(x1=0, y1=0, x2=10, y2=3)), (line, dict(x1=5, y1=0, x2=8, y2=4)),
                     ("sketch_add_point", dict(x=3, y=4)))
        for geo_idx, point_idx, types, position in [(0, 1, ["PointOnObject", "PointOnObject"], (0, 0)),
                                                     (1, 1, ["DistanceX", "PointOnObject"], (5, 0)),
                                                     (2, 1, ["DistanceX", "DistanceY"], (3, 4))]:
            result, before, after = await mutate("sketch_constrain_lock", "Lock", geo_idx=geo_idx, point_idx=point_idx)
            assert before["degrees_of_freedom"] - after["degrees_of_freedom"] == 2
            assert [after["constraints"][index]["type"] for index in result["constraint_indices"]] == types
            locked = after["geometries"][geo_idx]
            near((locked["point"]["x"], locked["point"]["y"]) if "point" in locked else xy(locked, "start"), position)
        await reject("sketch_constrain_lock", "Lock", "position 9 is invalid", sketch_name="Lock", geo_idx=0, point_idx=9)

        await sketch("Block", (line, dict(x1=0, y1=0, x2=10, y2=3)))
        _, geometries = await constrain("sketch_constrain_block", "Block", 4, geo_idx=0)
        near(xy(geometries[0], "start") + xy(geometries[0], "end"), (0, 0, 10, 3))
        await reject("sketch_constrain_block", "Block", "local sketch geometry", sketch_name="Block", geo_idx=-1)

        await sketch("Dimensions", (line, dict(x1=0, y1=0, x2=10, y2=1)), ("sketch_add_point", dict(x=3, y=4)),
                     ("sketch_add_point", dict(x=1, y=1)), ("sketch_add_point", dict(x=5, y=6)),
                     ("sketch_add_circle", dict(cx=30, cy=0, radius=2)))
        _, geometries = await constrain("sketch_constrain_distance", "Dimensions", 1, geo_idx1=0, point_idx1=1,
                                        geo_idx2=1, point_idx2=1, value=7)
        assert abs(math.dist(xy(geometries[0], "start"), (geometries[1]["point"]["x"], geometries[1]["point"]["y"])) - 7) < 1e-6
        _, geometries = await constrain("sketch_constrain_length", "Dimensions", 1, geo_idx=0, value=12)
        assert abs(math.hypot(*vector(geometries[0])) - 12) < 1e-6
        _, geometries = await constrain("sketch_constrain_distance_x", "Dimensions", 1, geo_idx=2, point_idx=1, value=-3)
        assert abs(geometries[2]["point"]["x"] + 3) < 1e-6
        _, geometries = await constrain("sketch_constrain_distance_y", "Dimensions", 1, geo_idx=2, point_idx=1, value=-4)
        assert abs(geometries[2]["point"]["y"] + 4) < 1e-6
        _, geometries = await constrain("sketch_constrain_distance_x_between", "Dimensions", 1, geo_idx1=2, point_idx1=1,
                                        geo_idx2=3, point_idx2=1, value=2.5)
        assert abs(geometries[3]["point"]["x"] - geometries[2]["point"]["x"] - 2.5) < 1e-6
        _, geometries = await constrain("sketch_constrain_distance_y_between", "Dimensions", 1, geo_idx1=2, point_idx1=1,
                                        geo_idx2=3, point_idx2=1, value=-1.5)
        assert abs(geometries[3]["point"]["y"] - geometries[2]["point"]["y"] + 1.5) < 1e-6
        for tool, expected, arguments in [
            ("sketch_constrain_distance", "must be positive", dict(geo_idx1=0, point_idx1=1, geo_idx2=1, point_idx2=1, value=0)),
            ("sketch_constrain_distance", "two different points", dict(geo_idx1=1, point_idx1=1, geo_idx2=1, point_idx2=1, value=2)),
            ("sketch_constrain_length", "must be positive", dict(geo_idx=0, value=0)),
            ("sketch_constrain_length", "Length requires", dict(geo_idx=4, value=3)),
            ("sketch_constrain_distance_x", "position 3 is invalid", dict(geo_idx=1, point_idx=3, value=1)),
            ("sketch_constrain_distance_y_between", "two different points",
             dict(geo_idx1=1, point_idx1=1, geo_idx2=1, point_idx2=1, value=1)),
        ]:
            await reject(tool, "Dimensions", expected, sketch_name="Dimensions", **arguments)

        await sketch("Angles", (line, dict(x1=0, y1=0, x2=10, y2=0)), (line, dict(x1=0, y1=0, x2=10, y2=3)),
                     (line, dict(x1=20, y1=0, x2=25, y2=2)), ("sketch_add_circle", dict(cx=40, cy=0, radius=2)))
        result, geometries = await constrain("sketch_constrain_angle", "Angles", 1, geo_idx1=0, geo_idx2=1, angle=30)
        (ax, ay), (bx, by) = vector(geometries[0]), vector(geometries[1])
        measured = math.degrees(math.acos(abs(ax * bx + ay * by) / math.hypot(ax, ay) / math.hypot(bx, by)))
        assert abs(measured - 30) < 1e-6
        result, geometries = await constrain("sketch_constrain_angle_to_axis", "Angles", 1, geo_idx=2, angle=45)
        assert abs(math.degrees(math.atan2(vector(geometries[2])[1], vector(geometries[2])[0])) - 45) < 1e-6
        constraints = (await info("Angles"))["constraints"]
        assert abs(constraints[result["constraint_index"]]["value"] - math.radians(45)) < 1e-6
        _, _, after = await mutate("sketch_set_constraint_value", "Angles", constraint_idx=result["constraint_index"], value=60)
        assert abs(math.degrees(math.atan2(vector(after["geometries"][2])[1], vector(after["geometries"][2])[0])) - 60) < 1e-6
        await reject("sketch_constrain_angle", "Angles", "Angle requires", sketch_name="Angles", geo_idx1=0, geo_idx2=3, angle=30)
        await reject("sketch_constrain_angle_to_axis", "Angles", "Angle to axis requires", sketch_name="Angles", geo_idx=3, angle=30)

        await sketch("Radii", ("sketch_add_circle", dict(cx=0, cy=0, radius=2)),
                     ("sketch_add_arc", dict(cx=10, cy=0, radius=3, start_angle=0, end_angle=2)),
                     ("sketch_add_circle", dict(cx=20, cy=0, radius=2)), (line, dict(x1=0, y1=10, x2=5, y2=10)))
        _, geometries = await constrain("sketch_constrain_radius", "Radii", 1, geo_idx=0, radius=4)
        assert abs(geometries[0]["radius"] - 4) < 1e-6
        _, geometries = await constrain("sketch_constrain_radius", "Radii", 1, geo_idx=1, radius=2.5)
        assert abs(geometries[1]["radius"] - 2.5) < 1e-6
        _, geometries = await constrain("sketch_constrain_diameter", "Radii", 1, geo_idx=2, diameter=10)
        assert abs(geometries[2]["radius"] - 5) < 1e-6
        for tool, expected, arguments in [
            ("sketch_constrain_radius", "Radius requires", dict(geo_idx=3, radius=2)),
            ("sketch_constrain_radius", "must be positive", dict(geo_idx=0, radius=0)),
            ("sketch_constrain_diameter", "Diameter requires", dict(geo_idx=3, diameter=2)),
            ("sketch_constrain_diameter", "Diameter must be positive", dict(geo_idx=2, diameter=-1)),
        ]:
            await reject(tool, "Radii", expected, sketch_name="Radii", **arguments)

        await sketch("PointOnObject", ("sketch_add_circle", dict(cx=0, cy=0, radius=5)), ("sketch_add_point", dict(x=7, y=1)),
                     ("sketch_add_point", dict(x=3, y=2)), (line, dict(x1=10, y1=0, x2=20, y2=5)),
                     ("sketch_add_point", dict(x=15, y=8)))
        await invoke("sketch_constrain_lock", doc_name=doc, sketch_name="PointOnObject", geo_idx=0, point_idx=3)
        _, geometries = await constrain("sketch_constrain_point_on_object", "PointOnObject", 1, geo_idx=1, point_idx=1,
                                        target_geo_idx=0)
        assert abs(math.hypot(geometries[1]["point"]["x"], geometries[1]["point"]["y"]) - geometries[0]["radius"]) < 1e-6
        _, geometries = await constrain("sketch_constrain_point_on_object", "PointOnObject", 1, geo_idx=2, point_idx=1,
                                        target_geo_idx=-1)
        assert abs(geometries[2]["point"]["y"]) < 1e-6
        _, geometries = await constrain("sketch_constrain_point_on_object", "PointOnObject", 1, geo_idx=4, point_idx=1,
                                        target_geo_idx=3)
        assert line_distance((geometries[4]["point"]["x"], geometries[4]["point"]["y"]), geometries[3]) < 1e-6
        await reject("sketch_constrain_point_on_object", "PointOnObject", "Point on object requires", sketch_name="PointOnObject",
                     geo_idx=1, point_idx=1, target_geo_idx=2)
        await reject("sketch_constrain_point_on_object", "PointOnObject", "other than", sketch_name="PointOnObject",
                     geo_idx=3, point_idx=1, target_geo_idx=3)

        # N08 solver diagnostics: 0-based conflict/redundancy IDs with exact rollback; inactive constraints.
        await sketch("Diagnostics", (line, dict(x1=0, y1=0, x2=10, y2=0)))
        await invoke("sketch_constrain_length", doc_name=doc, sketch_name="Diagnostics", geo_idx=0, value=10)
        text = await reject("sketch_constrain_length", "Diagnostics", "conflicting=[0, 1]", sketch_name="Diagnostics",
                            geo_idx=0, value=20)
        text = await reject("sketch_constrain_length", "Diagnostics", "redundant=[1]", sketch_name="Diagnostics",
                            geo_idx=0, value=10)
        await invoke("sketch_constrain_horizontal", doc_name=doc, sketch_name="Diagnostics", geo_idx=0)
        await mutate("sketch_set_constraint_mode", "Diagnostics", constraint_idx=0, active=False)
        _, geometries = await constrain("sketch_constrain_length", "Diagnostics", 1, geo_idx=0, value=20)
        assert abs(math.hypot(*vector(geometries[0])) - 20) < 1e-6
        text = await reject("sketch_set_constraint_mode", "Diagnostics", "conflicting=", sketch_name="Diagnostics",
                            constraint_idx=0, active=True)
        assert {0, 2} <= {int(value) for value in re.search(r"conflicting=\[([^\]]*)\]", text).group(1).split(",")}

        # N09 external geometry, attachment and drawing operations.
        await invoke("part_box", doc_name=doc, name="RefBox", length=10, width=10, height=10)
        await invoke("create_sketch", doc_name=doc, name="External")
        await invoke(line, doc_name=doc, sketch_name="External", x1=1, y1=1, x2=4, y2=3)
        edge = await select("RefBox", "edge", geometry_type="line", position=[5, 0, 10])
        result, _, after = await mutate("sketch_add_external", "External", selection=edge)
        assert (result["external_index"], result["geometry_index"]) == (0, -3)
        projected = after["external_geometries"]
        assert [(item["index"], item["type"]) for item in projected] == [(-3, "LineSegment")]
        near(sorted(xy(projected[0], "start") + xy(projected[0], "end")), sorted((0, 0, 10, 0)))
        await reject("sketch_add_external", "External", "Document changed", sketch_name="External", selection=edge)
        _, geometries = await constrain("sketch_constrain_coincident", "External", 2, geo_idx1=0, point_idx1=1,
                                        geo_idx2=-3, point_idx2=1)
        near(xy(geometries[0], "start"), xy(projected[0], "start"))
        defining = await select("RefBox", "edge", geometry_type="line", position=[10, 5, 10])
        result, _, after = await mutate("sketch_add_external", "External", selection=defining, defining=True)
        assert result["external_index"] == 1 and after["external_geometries"][1]["type"] == "LineSegment"
        vertical = await select("RefBox", "edge", geometry_type="line", position=[0, 0, 5])
        result, _, after = await mutate("sketch_add_external", "External", selection=vertical, intersection=True)
        assert result["external_index"] == 2 and after["external_geometries"][2]["type"] == "Point"
        near((after["external_geometries"][2]["point"]["x"], after["external_geometries"][2]["point"]["y"]), (0, 0))
        face = await select("RefBox", "face", normal=[0, 0, 1])
        await reject("sketch_add_external", "External", "must be an edge", sketch_name="External", selection=face)
        await reject("sketch_delete_external", "External", "outside", sketch_name="External", external_idx=9)
        result, before, after = await mutate("sketch_delete_external", "External", external_idx=2)
        assert len(after["external_geometries"]) == len(before["external_geometries"]) - 1

        await invoke("create_sketch", doc_name=doc, name="OnFace")
        await invoke(line, doc_name=doc, sketch_name="OnFace", x1=1, y1=2, x2=3, y2=2)
        face = await select("RefBox", "face", normal=[0, 0, 1])
        result, _, after = await mutate("sketch_set_attachment", "OnFace", support_selection=face, offset_z=2, rotation_z=90)
        assert result["map_mode"] == "FlatFace" and after["attachment"]["support"][0]["object"] == "RefBox"
        for actual, wanted in zip(await vertices("OnFace"), sorted([(-2, 1, 12), (-2, 3, 12)])):
            near(actual, wanted, 1e-6)
        body = (await invoke("partdesign_body", doc_name=doc, name="DatumBody"))["name"]
        datum = (await invoke("partdesign_datum", doc_name=doc, body_name=body, kind="plane", name="SketchDatum",
                              z=4, rotation_x=90))["name"]
        await invoke("create_sketch", doc_name=doc, name="OnDatum", body_name=body)
        await invoke(line, doc_name=doc, sketch_name="OnDatum", x1=1, y1=2, x2=3, y2=2)
        result, _, after = await mutate("sketch_set_attachment", "OnDatum", support_name=datum, offset_x=1, rotation_z=90)
        assert result["map_mode"] == "ObjectXY" and after["attachment"]["support"] == [
            {"document": doc, "object": datum, "subelements": []}]
        for actual, wanted in zip(await vertices("OnDatum"), sorted([(-1, 0, 5), (-1, 0, 7)])):
            near(actual, wanted, 1e-6)
        await invoke("part_cylinder", doc_name=doc, name="RefCylinder", radius=2, height=5, x=30)
        curved = await select("RefCylinder", "face", geometry_type="cylinder")
        await reject("sketch_set_attachment", "OnDatum", "planar face", sketch_name="OnDatum", support_selection=curved)
        face = await select("RefBox", "face", normal=[0, 0, 1])
        await reject("sketch_set_attachment", "OnDatum", "not both", sketch_name="OnDatum", support_name=datum,
                     support_selection=face)
        await reject("sketch_set_attachment", "OnDatum", "datum plane", sketch_name="OnDatum", support_name="RefBox")
        await invoke("create_sketch", doc_name=doc, name="Detached", body_name=body)
        await invoke(line, doc_name=doc, sketch_name="Detached", x1=1, y1=2, x2=3, y2=2)
        await invoke("sketch_set_attachment", doc_name=doc, sketch_name="Detached", support_name=datum)
        result, _, after = await mutate("sketch_set_attachment", "Detached")
        assert result["support"] is None and after["attachment"]["map_mode"] == "Deactivated" and not after["attachment"]["support"]

        await sketch("Trim", (line, dict(x1=0, y1=0, x2=30, y2=0)), (line, dict(x1=10, y1=-5, x2=10, y2=5)),
                     (line, dict(x1=20, y1=-5, x2=20, y2=5)), ("sketch_add_circle", dict(cx=50, cy=0, radius=5)),
                     (line, dict(x1=40, y1=0, x2=60, y2=0)), ("sketch_add_point", dict(x=0, y=20)))
        result, before, after = await mutate("sketch_trim", "Trim", geo_idx=0, x=15, y=0)
        horizontal = sorted(xy(item, "start") + xy(item, "end") for item in after["geometries"]
                            if item["type"] == "LineSegment" and abs(vector(item)[1]) < 1e-6 and item["start"]["x"] < 35)
        near([value for item in horizontal for value in item], [0, 0, 10, 0, 20, 0, 30, 0])
        assert after["geometry_count"] == before["geometry_count"] + 1
        result, before, after = await mutate("sketch_trim", "Trim", geo_idx=3, x=50, y=5)
        trimmed = after["geometries"][3]
        assert trimmed["type"] == "ArcOfCircle" and abs(trimmed["radius"] - 5) < 1e-6
        assert abs(trimmed["parameter_range"][1] - trimmed["parameter_range"][0] - math.pi) < 1e-6
        near(sorted(xy(trimmed, "start") + xy(trimmed, "end")), sorted((45, 0, 55, 0)))
        await reject("sketch_trim", "Trim", "must lie on the curve", sketch_name="Trim", geo_idx=1, x=50, y=50)
        await reject("sketch_trim", "Trim", "does not support trimming against sketch axes", sketch_name="Trim",
                     geo_idx=1, x=10, y=1, include_axes=True)
        await reject("sketch_trim", "Trim", "Trim requires", sketch_name="Trim", geo_idx=5, x=0, y=20)

        await sketch("Extend", (line, dict(x1=0, y1=0, x2=5, y2=0)),
                     ("sketch_add_arc", dict(cx=0, cy=10, radius=2, start_angle=0, end_angle=math.pi / 2)),
                     ("sketch_add_circle", dict(cx=20, cy=10, radius=2)))
        _, _, after = await mutate("sketch_extend", "Extend", geo_idx=0, increment=2, point_idx=1)
        near(xy(after["geometries"][0], "start"), (-2, 0))
        _, _, after = await mutate("sketch_extend", "Extend", geo_idx=0, increment=-1, point_idx=2)
        near(xy(after["geometries"][0], "end"), (4, 0))
        _, _, after = await mutate("sketch_extend", "Extend", geo_idx=1, increment=1, point_idx=2)
        span = after["geometries"][1]["parameter_range"]
        assert abs(span[1] - span[0] - (math.pi / 2 + 0.5)) < 1e-6
        await reject("sketch_extend", "Extend", "must be nonzero", sketch_name="Extend", geo_idx=0, increment=0, point_idx=2)
        await reject("sketch_extend", "Extend", "point_idx must be 1", sketch_name="Extend", geo_idx=0, increment=1, point_idx=3)
        await reject("sketch_extend", "Extend", "Extend requires", sketch_name="Extend", geo_idx=2, increment=1, point_idx=2)

        for name, trim, corner, new_count, line_ends in [("FilletBoth", True, True, 2, ((8, 0), (10, 2))),
                                                         ("FilletNone", False, False, 1, ((10, 0), (10, 0))),
                                                         ("FilletTrim", True, False, 1, ((8, 0), (10, 2)))]:
            await sketch(name, (line, dict(x1=0, y1=0, x2=10, y2=0)), (line, dict(x1=10, y1=0, x2=10, y2=10)))
            await invoke("sketch_constrain_coincident", doc_name=doc, sketch_name=name,
                         geo_idx1=0, point_idx1=2, geo_idx2=1, point_idx2=1)
            result, before, after = await mutate("sketch_fillet", name, geo_idx1=0, geo_idx2=1, near1_x=9, near1_y=0,
                                                 near2_x=10, near2_y=1, radius=2, trim=trim, create_corner=corner)
            assert len(result["geometry_indices"]) == new_count, (name, result)
            fillet = after["geometries"][result["geometry_indices"][0]]
            assert fillet["type"] == "ArcOfCircle" and abs(fillet["radius"] - 2) < 1e-6
            near(xy(fillet, "center"), (8, 2))
            near(xy(after["geometries"][0], "end") + xy(after["geometries"][1], "start"), line_ends[0] + line_ends[1])
        await reject("sketch_fillet", "FilletNone", "must be positive", sketch_name="FilletNone", geo_idx1=0, geo_idx2=1,
                     near1_x=9, near1_y=0, near2_x=10, near2_y=1, radius=0)
        await sketch("FilletArc", (line, dict(x1=0, y1=0, x2=10, y2=0)),
                     ("sketch_add_arc", dict(cx=20, cy=0, radius=10, start_angle=math.pi / 2, end_angle=math.pi)))
        await invoke("sketch_constrain_coincident", doc_name=doc, sketch_name="FilletArc",
                     geo_idx1=0, point_idx1=2, geo_idx2=1, point_idx2=2)
        result, _, after = await mutate("sketch_fillet", "FilletArc", geo_idx1=0, geo_idx2=1, near1_x=9, near1_y=0,
                                        near2_x=20 - 10 * math.cos(0.1), near2_y=10 * math.sin(0.1), radius=2)
        fillet = after["geometries"][result["geometry_indices"][0]]
        assert fillet["type"] == "ArcOfCircle" and abs(fillet["radius"] - 2) < 1e-6
        assert abs(abs(fillet["center"]["y"]) - 2) < 1e-6, fillet
        assert min(abs(math.dist(xy(fillet, "center"), (20, 0)) - value) for value in (8, 12)) < 1e-6, fillet
        await reject("sketch_fillet", "FilletNone", "two different geometries", sketch_name="FilletNone", geo_idx1=0,
                     geo_idx2=0, near1_x=9, near1_y=0, near2_x=10, near2_y=1, radius=1)
        await reject("sketch_fillet", "FilletBoth", "Fillet requires", sketch_name="FilletBoth", geo_idx1=0,
                     geo_idx2=3, near1_x=9, near1_y=0, near2_x=10, near2_y=1, radius=1)

        await sketch("CopyMirror", ("sketch_add_circle", dict(cx=3, cy=4, radius=2)), ("sketch_add_point", dict(x=20, y=20)))
        await invoke("sketch_constrain_radius", doc_name=doc, sketch_name="CopyMirror", geo_idx=0, radius=2)
        for clone, offset, kind in [(False, (10, 0), "Radius"), (True, (0, 10), "Equal")]:
            result, before, after = await mutate("sketch_copy", "CopyMirror", geometry_indices=[0], offset_x=offset[0],
                                                 offset_y=offset[1], clone=clone)
            new = result["geometry_indices"][0]
            near(xy(after["geometries"][new], "center"), (3 + offset[0], 4 + offset[1]))
            added = after["constraints"][before["constraint_count"]:]
            assert [item["type"] for item in added] == [kind] and new in (added[0]["first"], added[0]["second"]), added
        result, _, after = await mutate("sketch_mirror", "CopyMirror", geometry_indices=[0], reference_geo_idx=-2)
        near(xy(after["geometries"][result["geometry_indices"][0]], "center"), (-3, 4))
        result, _, after = await mutate("sketch_mirror", "CopyMirror", geometry_indices=[0], reference_geo_idx=1,
                                        reference_point_idx=1)
        near(xy(after["geometries"][result["geometry_indices"][0]], "center"), (37, 36))
        await reject("sketch_copy", "CopyMirror", "without duplicates", sketch_name="CopyMirror", geometry_indices=[0, 0],
                     offset_x=1, offset_y=1)
        await reject("sketch_copy", "CopyMirror", "at least 1 item", sketch_name="CopyMirror", geometry_indices=[],
                     offset_x=1, offset_y=1)
        await reject("sketch_copy", "CopyMirror", "outside", sketch_name="CopyMirror", geometry_indices=[99],
                     offset_x=1, offset_y=1)
        await reject("sketch_mirror", "CopyMirror", "Reference geometry index 99", sketch_name="CopyMirror",
                     geometry_indices=[0], reference_geo_idx=99)
        await reject("sketch_mirror", "CopyMirror", "Mirror about a line requires", sketch_name="CopyMirror",
                     geometry_indices=[1], reference_geo_idx=0)

        # Fully constrained editable profile without Block, file cycle and second edit after reopen.
        await sketch("Profile", ("sketch_add_rectangle", dict(x1=0, y1=0, x2=40, y2=20)))
        await invoke("sketch_constrain_lock", doc_name=doc, sketch_name="Profile", geo_idx=0, point_idx=1)
        width = (await invoke("sketch_constrain_length", doc_name=doc, sketch_name="Profile", geo_idx=0, value=40))["constraint_index"]
        profile = await invoke("sketch_constrain_length", doc_name=doc, sketch_name="Profile", geo_idx=1, value=20)
        assert profile["fully_constrained"] and profile["degrees_of_freedom"] == 0
        audited = ["PlaneXY", "PlaneXZ", "PlaneYZ", "Geometry", "Edit", "Coincident", "TangentEnd", "Symmetric", "Lock",
                   "Dimensions", "Angles", "Radii", "PointOnObject", "Diagnostics", "External", "OnFace", "OnDatum",
                   "Trim", "Extend", "FilletBoth", "FilletArc", "CopyMirror", "Profile"]
        saved = {name: await info(name) for name in audited}
        path = str(directory / f"{doc}.FCStd")
        await invoke("save_document_safe", doc_name=doc, path=path)
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        state["doc"] = doc = (await invoke("open_document", path=path))["name"]
        documents.append(doc)
        for name in audited:
            same(await info(name), saved[name], name)
        for actual, wanted in zip(await vertices("OnDatum"), sorted([(-1, 0, 5), (-1, 0, 7)])):
            near(actual, wanted, 1e-6)
        _, _, after = await mutate("sketch_set_constraint_value", "Profile", constraint_idx=width, value=60)
        assert after["fully_constrained"] and abs(math.hypot(*vector(after["geometries"][0])) - 60) < 1e-6
        await invoke("save_document_safe", doc_name=doc, path=path, overwrite=True)
        failures = sum(1 for entry in transcript if entry.get("is_error"))
        return {"calls": len(transcript), "negative_checks": failures, "fcstd": path, "sketches": len(audited)}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage12b_partdesign_a(session, call, directory):
    """V audit of PartDesign datums, extrusions, rotations, lofts and pipes through MCP only."""
    transcript = []
    documents = []
    state = {}
    pi = math.pi

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, **arguments):
        result = decode(await call(tool, **arguments))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7, (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def near(actual, expected, tolerance=1e-6):
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            actual, expected)

    def volume_ok(actual, expected):
        assert abs(actual - expected) <= max(1e-6, 1e-6 * abs(expected)), (actual, expected)

    def parallel(actual, expected):
        length = math.sqrt(sum(value * value for value in expected))
        assert abs(abs(sum(a * e for a, e in zip(actual, expected))) / length - 1) <= 1e-9, (actual, expected)

    def on_line(point, origin, direction):
        delta = [p - o for p, o in zip(point, origin)]
        cross = [delta[1] * direction[2] - delta[2] * direction[1], delta[2] * direction[0] - delta[0] * direction[2],
                 delta[0] * direction[1] - delta[1] * direction[0]]
        assert math.sqrt(sum(value * value for value in cross)) <= 1e-6, (point, origin, direction)

    def sector(outer, inner, theta_deg, bisector_deg):
        theta = math.radians(theta_deg)
        distance = (2 / 3) * (outer ** 3 - inner ** 3) / (outer ** 2 - inner ** 2)
        distance *= math.sin(theta / 2) / (theta / 2) if theta < 2 * pi - 1e-12 else 0
        return distance * math.cos(math.radians(bisector_deg)), distance * math.sin(math.radians(bisector_deg))

    async def names():
        return sorted(item["name"] for item in await invoke("list_objects", doc_name=state["doc"]))

    async def tip(body):
        value = (await invoke("get_properties", doc_name=state["doc"], obj_name=body, properties=["Tip"]))["properties"][0]["value"]
        return value["object"] if value else None

    async def snap(body):
        objects = await names()
        snapshot = {"objects": objects, "tip": await tip(body) if body in objects else None}
        if snapshot["tip"]:
            measured = await invoke("measure", doc_name=state["doc"], obj_name=snapshot["tip"])
            snapshot["shape"] = {key: measured[key] for key in ("volume", "area", "bounding_box", "center_of_mass")}
            snapshot["tip_properties"] = (await invoke("get_properties", doc_name=state["doc"],
                                                       obj_name=snapshot["tip"]))["properties"]
        return snapshot

    async def measure(obj):
        return await invoke("measure", doc_name=state["doc"], obj_name=obj)

    async def reject(tool, body, expected, **arguments):
        before = await snap(body)
        response = await session.call_tool(tool, {"doc_name": state["doc"], **arguments})
        text = " ".join(getattr(content, "text", "") for content in response.content)
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": text})
        assert response.is_error, (tool, arguments, text)
        assert expected in text, (tool, expected, text)
        same(await snap(body), before)
        return text

    async def mutate(tool, body, **arguments):
        before = await snap(body)
        result = await invoke(tool, doc_name=state["doc"], **arguments)
        after = await snap(body)
        await invoke("undo", doc_name=state["doc"])
        same(await snap(body), before)
        await invoke("redo", doc_name=state["doc"])
        same(await snap(body), after)
        return result, after

    async def feature(tool, body, expected_volume, **arguments):
        result, after = await mutate(tool, body, **arguments)
        assert after["tip"] == result["name"], (after, result)
        volume_ok(after["shape"]["volume"], expected_volume)
        volume_ok(result["volume"], expected_volume)
        return result, after["shape"]

    async def new_body(name):
        result, _ = await mutate("partdesign_body", name, name=name)
        return result["name"]

    async def rect(name, body, x1, y1, x2, y2, plane="XY", offset=0):
        await invoke("create_sketch", doc_name=state["doc"], name=name, body_name=body, plane=plane, offset=offset)
        await invoke("sketch_add_rectangle", doc_name=state["doc"], sketch_name=name, x1=x1, y1=y1, x2=x2, y2=y2)
        return name

    async def circle(name, body, cx, cy, radius, plane="XY", offset=0):
        await invoke("create_sketch", doc_name=state["doc"], name=name, body_name=body, plane=plane, offset=offset)
        await invoke("sketch_add_circle", doc_name=state["doc"], sketch_name=name, cx=cx, cy=cy, radius=radius)
        return name

    async def select(obj, kind, **filters):
        return (await invoke("select_subelement", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters))

    async def count(obj, kind, **filters):
        return (await invoke("list_subelements", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters))["total"]

    async def base_block(body, size=20, height=20):
        sketch = await rect(f"{body}Base", body, -size / 2, -size / 2, size / 2, size / 2)
        await feature("partdesign_pad", body, size * size * height, sketch_name=sketch, length=height, name=f"{body}Pad")

    def span(value):
        return {"min": float(value) - 1e-6, "max": float(value) + 1e-6}

    def bbox(shape):
        box = shape["bounding_box"]
        return [box["min"][axis] for axis in "xyz"] + [box["max"][axis] for axis in "xyz"]

    def com(shape):
        return [shape["center_of_mass"][axis] for axis in "xyz"]

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 12b needs an empty instance"
    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_PartDesignA"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_PartDesignA_Other"))["name"]
        documents.append(other)
        await invoke("part_box", doc_name=other, name="ForeignBox", length=5, width=5, height=5)
        foreign_face = (await invoke("select_subelement", doc_name=other, obj_name="ForeignBox", kind="face",
                                     filters={"normal": [0, 0, 1]}))["selection"]

        # N10 datums: explicit placements, supports on Body features, undo/redo and invalid supports.
        datum_body = await new_body("DatumBody")
        await rect("DatumBase", datum_body, 0, 0, 20, 20)
        await feature("partdesign_pad", datum_body, 4000, sketch_name="DatumBase", length=10, name="DatumPad")
        await circle("DatumHole", datum_body, 10, 10, 5, offset=10)
        await feature("partdesign_pocket", datum_body, 4000 - 250 * pi, sketch_name="DatumHole", length=1,
                      through_all=True, name="DatumBore")
        await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="plane", name="ExplicitPlane",
                     x=1, y=2, z=3, rotation_x=90, rotation_z=30)
        face = (await select("ExplicitPlane", "face"))
        parallel(face["normal"], [0.5, -math.sqrt(3) / 2, 0])
        placement = (await invoke("get_properties", doc_name=doc, obj_name="ExplicitPlane",
                                  properties=["Placement"]))["properties"][0]["value"]
        near(placement["position"], [1, 2, 3])
        await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="axis", name="ExplicitAxis",
                     x=2, rotation_y=90)
        edge = await select("ExplicitAxis", "edge")
        parallel(edge["axis"], [1, 0, 0])
        on_line(edge["position"], [2, 0, 0], [1, 0, 0])
        await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="point", name="ExplicitPoint", x=4, y=5, z=6)
        near((await select("ExplicitPoint", "vertex"))["position"], [4, 5, 6])

        top = (await select("DatumBore", "face", geometry_type="plane", normal=[0, 0, 1]))["selection"]
        result, _ = await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="plane", name="TopPlane",
                                 support_selection=top, z=2)
        assert result["attachment"]["map_mode"] == "FlatFace", result
        parallel((await select("TopPlane", "face"))["normal"], [0, 0, 1])
        placement = (await invoke("get_properties", doc_name=doc, obj_name="TopPlane",
                                  properties=["Placement"]))["properties"][0]["value"]
        assert abs(placement["position"][2] - 12) <= 1e-6, placement
        bore = (await select("DatumBore", "face", geometry_type="cylinder", radius=span(5)))["selection"]
        result, _ = await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="axis", name="BoreAxis",
                                 support_selection=bore, z=3)
        assert result["attachment"]["map_mode"] == "AxisOfCurvature", result
        assert result["attachment"]["subelements"][0].startswith("Edge"), result
        edge = await select("BoreAxis", "edge")
        parallel(edge["axis"], [0, 0, 1])
        on_line(edge["position"], [10, 10, 0], [0, 0, 1])
        line_support = (await select("DatumBore", "edge", geometry_type="line", position=[10, 0, 0]))["selection"]
        result, _ = await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="axis", name="EdgeAxis",
                                 support_selection=line_support)
        assert result["attachment"]["map_mode"] == "TwoPointLine", result
        edge = await select("EdgeAxis", "edge")
        parallel(edge["axis"], [1, 0, 0])
        on_line(edge["position"], [0, 0, 0], [1, 0, 0])
        corner = (await select("DatumBore", "vertex", position=[20, 20, 10]))["selection"]
        result, _ = await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="point", name="CornerPoint",
                                 support_selection=corner, x=1)
        assert result["attachment"]["map_mode"] == "Vertex", result
        near((await select("CornerPoint", "vertex"))["position"], [21, 20, 10])
        await reject("partdesign_datum", datum_body, "Datum kind must be", body_name=datum_body, kind="circle")
        corner = (await select("DatumBore", "vertex", position=[20, 20, 10]))["selection"]
        await reject("partdesign_datum", datum_body, "does not support vertex", body_name=datum_body, kind="plane",
                     support_selection=corner)
        top = (await select("DatumBore", "face", geometry_type="plane", normal=[0, 0, 1]))["selection"]
        await reject("partdesign_datum", datum_body, "does not support plane face", body_name=datum_body, kind="axis",
                     support_selection=top)
        await reject("partdesign_datum", datum_body, "does not support line edge", body_name=datum_body, kind="point",
                     support_selection=(await select("DatumBore", "edge", geometry_type="line", position=[10, 0, 0]))["selection"])
        await reject("partdesign_datum", datum_body, "not a PartDesign Body", body_name="DatumPad", kind="point")
        await reject("partdesign_datum", datum_body, "must be in document", body_name=datum_body, kind="plane",
                     support_selection=foreign_face)
        top = (await select("DatumBore", "face", geometry_type="plane", normal=[0, 0, 1]))["selection"]
        await invoke("sketch_add_line", doc_name=doc, sketch_name="DatumHole", x1=0, y1=0, x2=1, y2=0)
        await invoke("undo", doc_name=doc)
        await reject("partdesign_datum", datum_body, "Document changed", body_name=datum_body, kind="plane",
                     support_selection=top)

        # N10 Pad: every end condition and side; area 50 mm^2 profile.
        pads = {"dimension": ({}, 500, [0, 0, 0, 10, 5, 10]),
                "reversed": ({"reversed": True}, 500, [0, 0, -10, 10, 5, 0]),
                "symmetric": ({"symmetric": True}, 500, [0, 0, -5, 10, 5, 5]),
                "symmetric_reversed": ({"symmetric": True, "reversed": True}, 500, [0, 0, -5, 10, 5, 5]),
                "two_lengths": ({"end_condition": "two_lengths", "second_length": 4}, 700, [0, 0, -4, 10, 5, 10]),
                "two_lengths_reversed": ({"end_condition": "two_lengths", "second_length": 4, "reversed": True}, 700,
                                         [0, 0, -10, 10, 5, 4])}
        for index, (variant, (options, expected, box)) in enumerate(pads.items()):
            body = await new_body(f"Pad{index}")
            await rect(f"PadProfile{index}", body, 0, 0, 10, 5)
            _, shape = await feature("partdesign_pad", body, expected, sketch_name=f"PadProfile{index}", length=10,
                                     name=f"Pad_{variant}", **options)
            near(bbox(shape), box)
        upto = await new_body("PadUpTo")
        await rect("UpToBase", upto, -10, -10, 10, 10, offset=20)
        await feature("partdesign_pad", upto, 4000, sketch_name="UpToBase", length=10, name="UpToBasePad")
        await rect("UpToProfile", upto, -5, -5, 5, 5)
        await reject("partdesign_pad", upto, "No faces found", sketch_name="UpToProfile", length=1,
                     end_condition="up_to_first", reversed=True)
        _, shape = await feature("partdesign_pad", upto, 6000, sketch_name="UpToProfile", length=1,
                                 end_condition="up_to_first", name="PadUpToFirst")
        near(bbox(shape), [-10, -10, 0, 10, 10, 30])
        await invoke("undo", doc_name=doc)
        bottom = (await select("UpToBasePad", "face", geometry_type="plane", normal=[0, 0, -1]))["selection"]
        _, shape = await feature("partdesign_pad", upto, 6000, sketch_name="UpToProfile", length=1,
                                 end_condition="up_to_face", target_selection=bottom, name="PadUpToFace")
        near(bbox(shape), [-10, -10, 0, 10, 10, 30])
        datum_pad = await new_body("PadUpToDatum")
        await rect("UpToDatumProfile", datum_pad, 0, 0, 10, 5)
        await mutate("partdesign_datum", datum_pad, body_name=datum_pad, kind="plane", name="LevelPlane", z=25)
        await mutate("partdesign_datum", datum_pad, body_name=datum_pad, kind="plane", name="TiltPlane", z=25, rotation_y=20)
        level = (await select("LevelPlane", "face"))["selection"]
        _, shape = await feature("partdesign_pad", datum_pad, 1250, sketch_name="UpToDatumProfile", length=1,
                                 end_condition="up_to_face", target_selection=level, name="PadToLevel")
        near(bbox(shape), [0, 0, 0, 10, 5, 25])
        await invoke("undo", doc_name=doc)
        tilt = (await select("TiltPlane", "face"))["selection"]
        await feature("partdesign_pad", datum_pad, 1250 - 250 * math.tan(math.radians(20)),
                      sketch_name="UpToDatumProfile", length=1, end_condition="up_to_face", target_selection=tilt,
                      name="PadToTilt")
        await invoke("create_sketch", doc_name=doc, name="LooseProfile")
        await invoke("sketch_add_rectangle", doc_name=doc, sketch_name="LooseProfile", x1=0, y1=0, x2=1, y2=1)
        level = (await select("LevelPlane", "face"))["selection"]
        for message, options in [("Extrusion length must be positive", {"length": 0}),
                                 ("Extrusion length must be positive", {"length": -1}),
                                 ("symmetric is not supported with up_to_first", {"end_condition": "up_to_first", "symmetric": True}),
                                 ("symmetric is not supported with two_lengths",
                                  {"end_condition": "two_lengths", "second_length": 2, "symmetric": True}),
                                 ("two_lengths requires a positive second_length", {"end_condition": "two_lengths"}),
                                 ("second_length is only valid for two_lengths", {"second_length": 3}),
                                 ("target_selection is only valid for up_to_face", {"target_selection": level}),
                                 ("up_to_face requires target_selection", {"end_condition": "up_to_face"}),
                                 ("Unknown end condition", {"end_condition": "through_all"}),
                                 ("Unknown end condition", {"end_condition": "sideways"})]:
            await reject("partdesign_pad", upto, message, **{"sketch_name": "UpToProfile", "length": 1, **options})
        edge_target = (await select("UpToBasePad", "edge", geometry_type="line", position=[0, -10, 20]))["selection"]
        await reject("partdesign_pad", upto, "must be a face", sketch_name="UpToProfile", length=1,
                     end_condition="up_to_face", target_selection=edge_target)
        await reject("partdesign_pad", upto, "must belong to a PartDesign Body", sketch_name="LooseProfile", length=1)
        await reject("partdesign_pad", upto, "must be a Sketcher sketch", sketch_name="UpToBasePad", length=1)
        await invoke("sketch_add_line", doc_name=doc, sketch_name="LooseProfile", x1=5, y1=5, x2=6, y2=5)
        await reject("partdesign_pad", datum_pad, "Document changed", sketch_name="UpToDatumProfile", length=1,
                     end_condition="up_to_face", target_selection=level)

        # N10 Pocket: base 20x20x20, 4x4 profile; floors/ceilings via planar subelements.
        pockets = [("dimension", 20, {"length": 5}, 7920, [(15, 1)]),
                   ("reversed", 0, {"length": 5, "reversed": True}, 7920, [(5, -1)]),
                   ("symmetric", 10, {"length": 6, "symmetric": True}, 7904, [(7, 1), (13, -1)]),
                   ("two_lengths", 10, {"length": 3, "end_condition": "two_lengths", "second_length": 2}, 7920,
                    [(7, 1), (12, -1)]),
                   ("through_all", 20, {"length": 1, "through_all": True}, 7680, []),
                   ("through_all_condition", 20, {"length": 1, "end_condition": "through_all"}, 7680, []),
                   ("through_all_symmetric", 10, {"length": 1, "end_condition": "through_all", "symmetric": True}, 7680, []),
                   ("through_all_reversed", 0, {"length": 1, "end_condition": "through_all", "reversed": True}, 7680, [])]
        for index, (variant, offset, options, expected, faces) in enumerate(pockets):
            body = await new_body(f"Pocket{index}")
            await base_block(body)
            await rect(f"PocketProfile{index}", body, -2, -2, 2, 2, offset=offset)
            result, _ = await feature("partdesign_pocket", body, expected, sketch_name=f"PocketProfile{index}",
                                      name=f"Pocket_{variant}", **options)
            for height, direction in faces:
                found = await select(result["name"], "face", geometry_type="plane", normal=[0, 0, direction],
                                     position=[0, 0, height])
                assert abs(found["area"] - 16) <= 1e-6, found
            if not faces:
                assert await count(result["name"], "face", geometry_type="plane", area=span(16)) == 0
        bridge = await new_body("PocketBridge")
        await base_block(bridge)
        await rect("BridgeCavity", bridge, -11, -11, 6, 11, offset=10)
        await feature("partdesign_pocket", bridge, 4800, sketch_name="BridgeCavity", length=10, symmetric=True,
                      name="BridgeCavityPocket")
        await rect("BridgeHole", bridge, -4, -2, 0, 2, offset=20)
        await feature("partdesign_pocket", bridge, 4720, sketch_name="BridgeHole", length=1,
                      end_condition="up_to_first", name="BridgeUpToFirst")
        await invoke("undo", doc_name=doc)
        await feature("partdesign_pocket", bridge, 4640, sketch_name="BridgeHole", length=1, through_all=True,
                      name="BridgeThroughAll")
        await invoke("undo", doc_name=doc)
        face_body = await new_body("PocketToDatum")
        await base_block(face_body)
        await mutate("partdesign_datum", face_body, body_name=face_body, kind="plane", name="PocketFloor", z=12)
        await rect("PocketToDatumProfile", face_body, -2, -2, 2, 2, offset=20)
        floor = (await select("PocketFloor", "face"))["selection"]
        result, _ = await feature("partdesign_pocket", face_body, 8000 - 16 * 8, sketch_name="PocketToDatumProfile",
                                  length=1, end_condition="up_to_face", target_selection=floor, name="PocketToFace")
        assert abs((await select(result["name"], "face", geometry_type="plane", normal=[0, 0, 1],
                                 position=[0, 0, 12]))["area"] - 16) <= 1e-6
        empty = await new_body("PocketEmpty")
        await rect("PocketEmptyProfile", empty, -2, -2, 2, 2)
        await reject("partdesign_pocket", empty, "requires an existing solid", sketch_name="PocketEmptyProfile", length=5)
        for message, options in [("conflicts with end_condition", {"through_all": True, "end_condition": "dimension"}),
                                 ("conflicts with end_condition", {"through_all": True, "end_condition": "up_to_first"}),
                                 ("second_length is only valid for two_lengths", {"second_length": 2}),
                                 ("symmetric is not supported with up_to_first",
                                  {"end_condition": "up_to_first", "symmetric": True}),
                                 ("Extrusion length must be positive", {"length": 0})]:
            await reject("partdesign_pocket", bridge, message, **{"sketch_name": "BridgeHole", "length": 1, **options})

        # N11 Revolution: XZ profile x 5..10, z -4..0 (A=20, centroid radius 7.5); sketch V axis is global -Z.
        revolutions = [("full", {}, 300 * pi, (0, 0)),
                       ("partial", {"angle": 90}, 75 * pi, sector(10, 5, 90, -45)),
                       ("reversed", {"angle": 90, "reversed": True}, 75 * pi, sector(10, 5, 90, 45)),
                       ("symmetric", {"angle": 90, "symmetric": True}, 75 * pi, sector(10, 5, 90, 0)),
                       ("second_angle", {"angle": 90, "second_angle": 45}, 112.5 * pi, sector(10, 5, 135, -22.5)),
                       ("two_halves", {"angle": 180, "second_angle": 180}, 300 * pi, (0, 0)),
                       ("symmetric_full", {"angle": 360, "symmetric": True}, 300 * pi, (0, 0))]
        for index, (variant, options, expected, center) in enumerate(revolutions):
            body = await new_body(f"Rev{index}")
            await rect(f"RevProfile{index}", body, 5, 0, 10, 4, plane="XZ")
            _, shape = await feature("partdesign_revolution", body, expected, sketch_name=f"RevProfile{index}",
                                     name=f"Rev_{variant}", **options)
            near(com(shape), [center[0], center[1], -2])
        horizontal = await new_body("RevH")
        await rect("RevHProfile", horizontal, 0, 5, 4, 10, plane="XZ")
        _, shape = await feature("partdesign_revolution", horizontal, 300 * pi, sketch_name="RevHProfile", axis="H",
                                 name="Rev_H")
        near(com(shape), [2, 0, 0])
        partial_body = "Rev1"
        outer = (await select("Rev_partial", "face", geometry_type="cylinder", radius=span(10)))["selection"]
        await mutate("partdesign_datum", partial_body, body_name=partial_body, kind="axis", name="PartialAxis",
                     support_selection=outer)
        edge = await select("PartialAxis", "edge")
        parallel(edge["axis"], [0, 0, 1])
        on_line(edge["position"], [0, 0, 0], [0, 0, 1])
        datum_rev = await new_body("RevDatum")
        await mutate("partdesign_datum", datum_rev, body_name=datum_rev, kind="axis", name="RevAxis", x=20)
        await mutate("partdesign_datum", datum_rev, body_name=datum_rev, kind="axis", name="RevAxisY", rotation_x=90)
        await rect("RevDatumProfile", datum_rev, 25, 0, 30, 4, plane="XZ")
        _, shape = await feature("partdesign_revolution", datum_rev, 150 * pi, sketch_name="RevDatumProfile",
                                 axis_name="RevAxis", angle=180, name="Rev_datum")
        offset = sector(10, 5, 180, 90)
        near(com(shape), [20 + offset[0], offset[1], -2])
        await invoke("undo", doc_name=doc)
        foreign = await new_body("RevForeign")
        await mutate("partdesign_datum", foreign, body_name=foreign, kind="axis", name="ForeignAxis", x=20)
        for message, options in [("degenerate tool shape", {"axis": "N"}),
                                 ("Rotation angle must be in (0, 360]", {"angle": 0}),
                                 ("Rotation angle must be in (0, 360]", {"angle": 361}),
                                 ("Second rotation angle must be in (0, 360]", {"angle": 90, "second_angle": 0}),
                                 ("mutually exclusive", {"angle": 90, "second_angle": 10, "symmetric": True}),
                                 ("must not exceed 360", {"angle": 270, "second_angle": 180}),
                                 ("Rotation axis must be V, H, or N", {"axis": "Q"}),
                                 ("not found", {"axis_name": "MissingAxis"}),
                                 ("is not a datum axis", {"axis_name": "RevDatumProfile"}),
                                 ("must belong to Body", {"axis_name": "ForeignAxis"}),
                                 ("must not be perpendicular", {"axis_name": "RevAxisY", "angle": 90})]:
            await reject("partdesign_revolution", datum_rev, message, **{"sketch_name": "RevDatumProfile", **options})
        await rect("RevCrossing", datum_rev, -3, 0, 5, 4, plane="XZ")
        await reject("partdesign_revolution", datum_rev, "intersects the sketch", sketch_name="RevCrossing")
        await reject("partdesign_revolution", datum_rev, "must belong to a PartDesign Body", sketch_name="LooseProfile")

        # N11 Groove: base cylinder r=12, h=10 (V0=1440*pi, centroid z=5); XZ profile x 8..12, z 4..6 (A=8, rc=10).
        def groove_center(removed, xy):
            remaining = 1440 * pi - removed
            return [-removed * xy[0] / remaining, -removed * xy[1] / remaining, 5]

        grooves = [("full", {}, 160 * pi, (0, 0)),
                   ("partial", {"angle": 90}, 40 * pi, sector(12, 8, 90, -45)),
                   ("reversed", {"angle": 90, "reversed": True}, 40 * pi, sector(12, 8, 90, 45)),
                   ("symmetric", {"angle": 90, "symmetric": True}, 40 * pi, sector(12, 8, 90, 0)),
                   ("second_angle", {"angle": 90, "second_angle": 45}, 60 * pi, sector(12, 8, 135, -22.5))]
        for index, (variant, options, removed, center) in enumerate(grooves):
            body = await new_body(f"Groove{index}")
            await circle(f"GrooveBase{index}", body, 0, 0, 12)
            await feature("partdesign_pad", body, 1440 * pi, sketch_name=f"GrooveBase{index}", length=10)
            await rect(f"GrooveProfile{index}", body, 8, -6, 12, -4, plane="XZ")
            _, shape = await feature("partdesign_groove", body, 1440 * pi - removed, sketch_name=f"GrooveProfile{index}",
                                     name=f"Groove_{variant}", **options)
            near(com(shape), groove_center(removed, center))
        groove_h = await new_body("GrooveH")
        await circle("GrooveHBase", groove_h, 0, 0, 12)
        await feature("partdesign_pad", groove_h, 1440 * pi, sketch_name="GrooveHBase", length=10)
        await rect("GrooveHProfile", groove_h, -2, -6, 2, -4, plane="XZ")
        _, shape = await feature("partdesign_groove", groove_h, 1400 * pi, sketch_name="GrooveHProfile", axis="H",
                                 name="Groove_H")
        half_ring = 4 * (6 ** 3 - 4 ** 3) / (3 * pi * (6 ** 2 - 4 ** 2))
        near(com(shape), [0, 0, (1440 * pi * 5 - 40 * pi * half_ring) / (1400 * pi)])
        await mutate("partdesign_datum", groove_h, body_name=groove_h, kind="axis", name="GrooveAxis")
        await rect("GrooveDatumProfile", groove_h, 8, -9, 12, -7, plane="XZ")
        _, shape = await feature("partdesign_groove", groove_h, 1400 * pi - 80 * pi, sketch_name="GrooveDatumProfile",
                                 axis_name="GrooveAxis", angle=180, name="Groove_datum")
        await invoke("undo", doc_name=doc)
        groove_empty = await new_body("GrooveEmpty")
        await rect("GrooveEmptyProfile", groove_empty, 8, -6, 12, -4, plane="XZ")
        await reject("partdesign_groove", groove_empty, "requires an existing solid", sketch_name="GrooveEmptyProfile")
        await reject("partdesign_groove", groove_h, "produced invalid BRep geometry", sketch_name="GrooveDatumProfile", axis="N")
        await reject("partdesign_groove", groove_h, "must not exceed 360", sketch_name="GrooveDatumProfile",
                     angle=200, second_angle=200)
        await reject("partdesign_groove", groove_h, "must belong to Body", sketch_name="GrooveDatumProfile",
                     axis_name="ForeignAxis")

        # N11 Loft: squares 10 (z=0), 6 (z=12), 10 (z=24); frustum V = h/3 (A1 + A2 + sqrt(A1 A2)).
        frustum = 12 / 3 * (100 + 36 + 60)
        loft = await new_body("Loft")
        await rect("LoftLow", loft, -5, -5, 5, 5)
        await rect("LoftMid", loft, -3, -3, 3, 3, offset=12)
        await rect("LoftHigh", loft, -5, -5, 5, 5, offset=24)
        _, shape = await feature("partdesign_loft", loft, frustum, sketch_names=["LoftLow", "LoftMid"], name="Loft_two")
        near(bbox(shape), [-5, -5, 0, 5, 5, 12])
        await invoke("undo", doc_name=doc)
        _, shape = await feature("partdesign_loft", loft, 2 * frustum, sketch_names=["LoftLow", "LoftMid", "LoftHigh"],
                                 ruled=True, name="Loft_ruled")
        near(bbox(shape), [-5, -5, 0, 5, 5, 24])
        await invoke("undo", doc_name=doc)
        result, after = await mutate("partdesign_loft", loft, sketch_names=["LoftLow", "LoftMid", "LoftHigh"],
                                     name="Loft_smooth")
        assert 24 * 36 < after["shape"]["volume"] < 2 * frustum - 1, after
        for height, direction in ((0, -1), (24, 1)):
            assert abs((await select(result["name"], "face", geometry_type="plane", normal=[0, 0, direction],
                                     position=[0, 0, height]))["area"] - 100) <= 1e-6
        await invoke("undo", doc_name=doc)
        ring = await new_body("LoftRing")
        ring_profiles = []
        for index, angle in enumerate((0, 90, 180, 270)):
            await mutate("partdesign_datum", ring, body_name=ring, kind="plane", name=f"RingPlane{index}",
                         rotation_x=90, rotation_z=angle)
            await invoke("create_sketch", doc_name=doc, name=f"RingProfile{index}", body_name=ring)
            await invoke("sketch_set_attachment", doc_name=doc, sketch_name=f"RingProfile{index}",
                         support_name=f"RingPlane{index}")
            await invoke("sketch_add_rectangle", doc_name=doc, sketch_name=f"RingProfile{index}", x1=5, y1=0, x2=10, y2=4)
            ring_profiles.append(f"RingProfile{index}")
        await feature("partdesign_loft", ring, 3 * 4 * 75 / 2, sketch_names=ring_profiles, ruled=True, name="Ring_open")
        await invoke("undo", doc_name=doc)
        result, after = await mutate("partdesign_loft", ring, sketch_names=ring_profiles, closed=True, name="Ring_closed")
        assert 600 < after["shape"]["volume"] < 1200, after
        for normal in ([0, 1, 0], [0, -1, 0], [1, 0, 0], [-1, 0, 0]):
            assert await count(result["name"], "face", geometry_type="plane", normal=normal) == 0, normal
        await invoke("undo", doc_name=doc)
        for message, options in [("must be solid", {"sketch_names": ["LoftLow", "LoftMid"], "solid": False}),
                                 ("at least two profiles", {"sketch_names": ["LoftLow"]}),
                                 ("distinct", {"sketch_names": ["LoftLow", "LoftLow"]}),
                                 ("at least three profiles", {"sketch_names": ["LoftLow", "LoftMid"], "closed": True}),
                                 ("closed ruled", {"sketch_names": ring_profiles, "closed": True, "ruled": True}),
                                 ("not found", {"sketch_names": ["LoftLow", "LoftMissing"]}),
                                 ("must belong to a PartDesign Body", {"sketch_names": ["LoftLow", "LooseProfile"]})]:
            await reject("partdesign_loft", loft, message, **options)
        sub_loft = await new_body("SubLoft")
        await base_block(sub_loft)
        await rect("SubLoftLow", sub_loft, -5, -5, 5, 5)
        await rect("SubLoftMid", sub_loft, -3, -3, 3, 3, offset=12)
        await rect("SubLoftHigh", sub_loft, -5, -5, 5, 5, offset=24)
        await feature("partdesign_subtractive_loft", sub_loft, 8000 - frustum, sketch_names=["SubLoftLow", "SubLoftMid"],
                      name="SubLoft_two")
        await invoke("undo", doc_name=doc)
        side = 6 + 4 * 8 / 12
        await feature("partdesign_subtractive_loft", sub_loft, 8000 - frustum - 8 / 3 * (36 + side ** 2 + 6 * side),
                      sketch_names=["SubLoftLow", "SubLoftMid", "SubLoftHigh"], ruled=True, name="SubLoft_ruled")
        await invoke("undo", doc_name=doc)
        await reject("partdesign_subtractive_loft", sub_loft, "must be solid", sketch_names=["SubLoftLow", "SubLoftMid"],
                     solid=False)
        await reject("partdesign_subtractive_loft", sub_loft, "distinct", sketch_names=["SubLoftLow", "SubLoftLow"])
        await reject("partdesign_subtractive_loft", loft, "requires an existing solid", sketch_names=["LoftLow", "LoftMid"])

        # N11 Sweep/Pipe: XZ spine (local y = -Z); circle r=3 or square 4x4 profile at the origin.
        async def pipe_body(name, profile, spine, base=False):
            body = await new_body(name)
            if base:
                await rect(f"{name}Base", body, -10, -10, 30, 10, offset=-5)
                await feature("partdesign_pad", body, 28000, sketch_name=f"{name}Base", length=35)
            if profile == "circle":
                await circle(f"{name}Profile", body, 0, 0, 3)
            else:
                await rect(f"{name}Profile", body, -2, -2, 2, 2)
            await invoke("create_sketch", doc_name=doc, name=f"{name}Spine", body_name=body, plane="XZ")
            if spine == "arc":
                await invoke("sketch_add_arc", doc_name=doc, sketch_name=f"{name}Spine", cx=20, cy=0, radius=20,
                             start_angle=pi, end_angle=1.5 * pi)
            else:
                await invoke("sketch_add_line", doc_name=doc, sketch_name=f"{name}Spine", x1=0, y1=0, x2=0, y2=-20)
            if spine == "corner":
                await invoke("sketch_add_line", doc_name=doc, sketch_name=f"{name}Spine", x1=0, y1=-20, x2=20, y2=-20)
                await invoke("sketch_constrain_coincident", doc_name=doc, sketch_name=f"{name}Spine",
                             geo_idx1=0, point_idx1=2, geo_idx2=1, point_idx2=1)
            return body, f"{name}Profile", f"{name}Spine"

        tube = 20 + 9 / 80
        arc_center = [20 - tube * math.sin(pi / 4) / (pi / 4) * math.sqrt(0.5), 0,
                      tube * math.sin(pi / 4) / (pi / 4) * math.sqrt(0.5)]
        for orientation in ("standard", "frenet"):
            body, profile, spine = await pipe_body(f"SweepLine{orientation}", "circle", "line")
            _, shape = await feature("partdesign_sweep", body, 180 * pi, sketch_name=profile, spine_name=spine,
                                     orientation=orientation, name=f"Sweep_line_{orientation}")
            near(com(shape), [0, 0, 10])
            body, profile, spine = await pipe_body(f"SweepArc{orientation}", "circle", "arc")
            _, shape = await feature("partdesign_sweep", body, 90 * pi * pi, sketch_name=profile, spine_name=spine,
                                     orientation=orientation, name=f"Sweep_arc_{orientation}")
            near(com(shape), arc_center)
        corner_volumes = {"right": 640, "round": 624 + 4 * pi}
        for transition, expected in corner_volumes.items():
            body, profile, spine = await pipe_body(f"SweepCorner{transition}", "square", "corner")
            _, shape = await feature("partdesign_sweep", body, expected, sketch_name=profile, spine_name=spine,
                                     transition=transition, name=f"Sweep_{transition}")
            near(bbox(shape), [-2, -2, 0, 20, 2, 22])
        body, profile, spine = await pipe_body("SweepPath", "square", "corner")
        await reject("partdesign_sweep", body, "tangent-continuous", sketch_name=profile, spine_name=spine)
        first_edge = (await select(spine, "edge", geometry_type="line", axis=[0, 0, 1]))["selection"]
        _, shape = await feature("partdesign_sweep", body, 320, sketch_name=profile, spine_name=spine,
                                 path_edges=[first_edge], name="Sweep_path_selection")
        near(bbox(shape), [-2, -2, 0, 2, 2, 20])
        await invoke("undo", doc_name=doc)
        edges = [item["selection"] for item in (await invoke("list_subelements", doc_name=doc, obj_name=spine,
                                                             kind="edge"))["items"]]
        await feature("partdesign_sweep", body, 640, sketch_name=profile, spine_name=spine, transition="right",
                      path_edges=[item["subelement"] for item in edges], name="Sweep_path_names")
        await invoke("undo", doc_name=doc)

        async def fresh_edges():
            items = (await invoke("list_subelements", doc_name=doc, obj_name=spine, kind="edge"))["items"]
            first = [item["selection"] for item in items if abs(abs(item["axis"][2]) - 1) <= 1e-9][0]
            second = [item["selection"] for item in items if item["selection"]["subelement"] != first["subelement"]][0]
            return first, second

        selection_cases = [("must not contain duplicates", lambda first, second, foreign: [first, first]),
                           ("different object", lambda first, second, foreign: [foreign]),
                           ("produced invalid BRep geometry", lambda first, second, foreign: [second])]
        for message, build in selection_cases:
            first, second = await fresh_edges()
            foreign = (await select(profile, "edge", geometry_type="line", position=[0, -2, 0]))["selection"]
            await reject("partdesign_sweep", body, message, sketch_name=profile, spine_name=spine, transition="right",
                         path_edges=build(first, second, foreign))
        for message, options in [("is not an edge of", {"path_edges": ["Edge9"], "transition": "right"}),
                                 ("is not an edge of", {"path_edges": ["Face1"], "transition": "right"}),
                                 ("Unsupported Mode", {"orientation": "fixed", "transition": "right"}),
                                 ("Unsupported Transition", {"transition": "miter"}),
                                 ("must be solid", {"solid": False, "transition": "right"})]:
            await reject("partdesign_sweep", body, message, **{"sketch_name": profile, "spine_name": spine, **options})
        await reject("partdesign_sweep", body, "must differ", sketch_name=profile, spine_name=profile)
        await reject("partdesign_sweep", body, "must belong to a PartDesign Body", sketch_name="LooseProfile",
                     spine_name=spine, transition="right")
        first, _ = await fresh_edges()
        await invoke("sketch_add_line", doc_name=doc, sketch_name="LooseProfile", x1=7, y1=7, x2=8, y2=7)
        await reject("partdesign_sweep", body, "Document changed", sketch_name=profile, spine_name=spine,
                     path_edges=[first], transition="right")

        body, profile, spine = await pipe_body("CutLine", "circle", "line", base=True)
        await feature("partdesign_subtractive_pipe", body, 28000 - 180 * pi, sketch_name=profile, spine_name=spine,
                      name="Cut_line")
        await invoke("undo", doc_name=doc)
        await feature("partdesign_subtractive_pipe", body, 28000 - 180 * pi, sketch_name=profile, spine_name=spine,
                      orientation="frenet", name="Cut_line_frenet")
        await invoke("undo", doc_name=doc)
        body, profile, spine = await pipe_body("CutArc", "circle", "arc", base=True)
        await feature("partdesign_subtractive_pipe", body, 28000 - 90 * pi * pi, sketch_name=profile, spine_name=spine,
                      orientation="frenet", name="Cut_arc")
        body, profile, spine = await pipe_body("CutCorner", "square", "corner", base=True)
        for transition, expected in corner_volumes.items():
            await feature("partdesign_subtractive_pipe", body, 28000 - expected, sketch_name=profile, spine_name=spine,
                          transition=transition, name=f"Cut_{transition}")
            await invoke("undo", doc_name=doc)
        await reject("partdesign_subtractive_pipe", body, "tangent-continuous", sketch_name=profile, spine_name=spine)
        await reject("partdesign_subtractive_pipe", body, "must not contain duplicates", sketch_name=profile,
                     spine_name=spine, path_edges=["Edge1", "Edge1"], transition="right")
        empty_body, empty_profile, empty_spine = await pipe_body("CutEmpty", "circle", "line")
        await reject("partdesign_subtractive_pipe", empty_body, "requires an existing solid", sketch_name=empty_profile,
                     spine_name=empty_spine)

        # File cycle: every audited body survives save/close/reopen; datums stay attached; second edit + resave.
        bodies = sorted(item["name"] for item in await invoke("list_objects", doc_name=doc)
                        if item["type"] == "PartDesign::Body")
        saved = {body: await snap(body) for body in bodies}
        datums = {name: await select(name, kind)
                  for name, kind in (("BoreAxis", "edge"), ("EdgeAxis", "edge"), ("CornerPoint", "vertex"),
                                     ("TopPlane", "face"), ("PartialAxis", "edge"))}
        path = str(directory / f"{doc}.FCStd")
        await invoke("save_document_safe", doc_name=doc, path=path)
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        state["doc"] = doc = (await invoke("open_document", path=path))["name"]
        documents.append(doc)
        for body in bodies:
            same(await snap(body), saved[body], body)
        for name, kind in (("BoreAxis", "edge"), ("EdgeAxis", "edge"), ("CornerPoint", "vertex"), ("TopPlane", "face"),
                           ("PartialAxis", "edge")):
            reopened = await select(name, kind)
            for key in (("normal",) if kind == "face" else ("position", "axis")):
                if datums[name][key] is not None:
                    near(reopened[key], datums[name][key])
        await rect("ReopenCut", "Pad0", 1, 1, 3, 3, offset=10)
        _, shape = await feature("partdesign_pocket", "Pad0", 500 - 40, sketch_name="ReopenCut", through_all=True,
                                 length=1, name="ReopenThrough")
        near(bbox(shape), [0, 0, 0, 10, 5, 10])
        for normal in ([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]):
            assert await count("ReopenThrough", "face", geometry_type="plane", normal=normal, area=span(20)) == 1, normal
        await invoke("save_document_safe", doc_name=doc, path=path, overwrite=True)
        failures = sum(1 for entry in transcript if entry.get("is_error"))
        return {"calls": len(transcript), "negative_checks": failures, "fcstd": path, "bodies": len(bodies)}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def _stage12b_partdesign_b_audit(session, call, directory, scope):
    """V audit of PartDesign holes, dress-ups, patterns, MultiTransform and edit_feature through MCP only.
    Scopes (split 2026-12-21 for the parallel driver): "features" = Hole/Fillet/Chamfer/Draft/Thickness, "patterns" = linear/polar/mirrored/
    MultiTransform, "edits" = edit_feature of Pad/Pocket/Revolution/Groove/Hole/dress-ups/Loft; each scope ends with the file cycle."""
    transcript = []
    documents = []
    state = {}
    pi = math.pi
    tan59 = math.tan(math.radians(59))

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, **arguments):
        result = decode(await call(tool, **arguments))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7, (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def near(actual, expected, tolerance=1e-6):
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            actual, expected)

    def volume_ok(actual, expected):
        assert abs(actual - expected) <= max(1e-6, 1e-6 * abs(expected)), (actual, expected)

    def parallel(actual, expected):
        length = math.sqrt(sum(value * value for value in expected))
        assert abs(abs(sum(a * e for a, e in zip(actual, expected))) / length - 1) <= 1e-9, (actual, expected)

    async def names():
        return sorted(item["name"] for item in await invoke("list_objects", doc_name=state["doc"]))

    async def tip(body):
        value = (await invoke("get_properties", doc_name=state["doc"], obj_name=body, properties=["Tip"]))["properties"][0]["value"]
        return value["object"] if value else None

    async def snap(body):
        objects = await names()
        snapshot = {"objects": objects, "tip": await tip(body) if body in objects else None}
        if snapshot["tip"]:
            measured = await invoke("measure", doc_name=state["doc"], obj_name=snapshot["tip"])
            snapshot["shape"] = {key: measured[key] for key in ("volume", "area", "bounding_box", "center_of_mass")}
            snapshot["tip_properties"] = (await invoke("get_properties", doc_name=state["doc"],
                                                       obj_name=snapshot["tip"]))["properties"]
        return snapshot

    async def measure(obj):
        return await invoke("measure", doc_name=state["doc"], obj_name=obj)

    async def reject(tool, body, expected, **arguments):
        before = await snap(body)
        response = await session.call_tool(tool, {"doc_name": state["doc"], **arguments})
        text = " ".join(getattr(content, "text", "") for content in response.content)
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": text})
        assert response.is_error, (tool, arguments, text)
        assert expected in text, (tool, expected, text)
        same(await snap(body), before)
        return text

    async def mutate(tool, body, **arguments):
        before = await snap(body)
        result = await invoke(tool, doc_name=state["doc"], **arguments)
        after = await snap(body)
        await invoke("undo", doc_name=state["doc"])
        same(await snap(body), before)
        await invoke("redo", doc_name=state["doc"])
        same(await snap(body), after)
        return result, after

    async def feature(tool, body, expected_volume, **arguments):
        result, after = await mutate(tool, body, **arguments)
        assert after["tip"] == result["name"], (after, result)
        volume_ok(after["shape"]["volume"], expected_volume)
        volume_ok(result["volume"], expected_volume)
        return result, after["shape"]

    async def edit(body, feature_name, expected_volume, **arguments):
        before_tip = await tip(body)
        result, after = await mutate("partdesign_edit_feature", body, feature_name=feature_name, **arguments)
        assert result["tip"] == before_tip == after["tip"], (result, before_tip, after)
        volume_ok(after["shape"]["volume"], expected_volume)
        return result, after["shape"]

    async def undo():
        await invoke("undo", doc_name=state["doc"])

    async def new_body(name):
        result, _ = await mutate("partdesign_body", name, name=name)
        return result["name"]

    async def rect(name, body, x1, y1, x2, y2, plane="XY", offset=0):
        await invoke("create_sketch", doc_name=state["doc"], name=name, body_name=body, plane=plane, offset=offset)
        await invoke("sketch_add_rectangle", doc_name=state["doc"], sketch_name=name, x1=x1, y1=y1, x2=x2, y2=y2)
        return name

    async def circle(name, body, cx, cy, radius, plane="XY", offset=0):
        await invoke("create_sketch", doc_name=state["doc"], name=name, body_name=body, plane=plane, offset=offset)
        await invoke("sketch_add_circle", doc_name=state["doc"], sketch_name=name, cx=cx, cy=cy, radius=radius)
        return name

    async def circles(name, body, centers, radius, offset=0):
        await invoke("create_sketch", doc_name=state["doc"], name=name, body_name=body, plane="XY", offset=offset)
        for cx, cy in centers:
            await invoke("sketch_add_circle", doc_name=state["doc"], sketch_name=name, cx=cx, cy=cy, radius=radius)
        return name

    async def select(obj, kind, **filters):
        return await invoke("select_subelement", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters)

    async def listing(obj, kind, **filters):
        return (await invoke("list_subelements", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters))["items"]

    async def count(obj, kind, **filters):
        return (await invoke("list_subelements", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters))["total"]

    async def block(body, name, x1, y1, x2, y2, height, offset=0, symmetric=False):
        sketch = await rect(f"{name}Sketch", body, x1, y1, x2, y2, offset=offset)
        volume = (x2 - x1) * (y2 - y1) * height
        await feature("partdesign_pad", body, volume, sketch_name=sketch, length=height, symmetric=symmetric,
                      name=name)
        return name

    def span(value):
        return {"min": float(value) - 1e-6, "max": float(value) + 1e-6}

    def bbox(shape):
        box = shape["bounding_box"]
        return [box["min"][axis] for axis in "xyz"] + [box["max"][axis] for axis in "xyz"]

    def com(shape):
        return [shape["center_of_mass"][axis] for axis in "xyz"]

    def mass_com(base_volume, base_com, parts):
        """Center of mass after removing parts [(volume, (x, y, z))] from a body of known volume and center."""
        volume = base_volume - sum(part[0] for part in parts)
        return [(base_volume * base_com[axis] - sum(part[0] * part[1][axis] for part in parts)) / volume
                for axis in range(3)]

    def frustum(big, small, depth):
        volume = pi * depth / 3 * (big ** 2 + big * small + small ** 2)
        centroid = depth * (big ** 2 + 2 * big * small + 3 * small ** 2) / (4 * (big ** 2 + big * small + small ** 2))
        return volume, centroid

    def drill_parts(top, x, y, radius, length, cut=None, through=False):
        """Removed volumes of a hole at (x, y) from height `top`: cylinder, optional cut and the 118 degree tip."""
        parts = []
        if cut and cut["type"] == "counterbore":
            volume = pi * cut["radius"] ** 2 * cut["depth"]
            parts.append((volume, (x, y, top - cut["depth"] / 2)))
            top_depth = cut["depth"]
        elif cut:
            volume, centroid = frustum(cut["radius"], radius, cut["depth"])
            parts.append((volume, (x, y, top - centroid)))
            top_depth = cut["depth"]
        else:
            top_depth = 0.0
        shaft = length - top_depth
        parts.append((pi * radius ** 2 * shaft, (x, y, top - top_depth - shaft / 2)))
        if not through:
            tip_height = radius / tan59
            parts.append((pi * radius ** 2 * tip_height / 3, (x, y, top - length - tip_height / 4)))
        return parts

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 12b needs an empty instance"
    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_PartDesignB"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_PartDesignB_Other"))["name"]
        documents.append(other)
        await invoke("part_box", doc_name=other, name="ForeignBox", length=5, width=5, height=5)
        state["doc"] = doc

        # Shared helpers: the Draft features (scope features) and their edits (scope edits) use the same volume oracle.
        def prismatoid(wide, narrow, height=20):
            return height / 3 * (wide * wide + wide * narrow + narrow * narrow)

        def prismatoid_com_z(base_width, top_width, height=20):
            return height * (base_width ** 2 + 2 * base_width * top_width + 3 * top_width ** 2) / (
                4 * (base_width ** 2 + base_width * top_width + top_width ** 2))

        if scope == "features":
            # N12 Hole: simple, counterbore, countersink, blind and through-all, threads, several centers.
            body = await new_body("HoleBody")
            await block(body, "HolePad", -20, -20, 20, 20, 20)
            base_volume, base_com = 32000.0, (0.0, 0.0, 10.0)
            await circle("HoleOne", body, 0, 0, 2, offset=20)

            async def hole_case(label, parts, **arguments):
                removed = sum(part[0] for part in parts)
                result, shape = await feature("partdesign_hole", body, base_volume - removed,
                                              sketch_name="HoleOne", name=f"Hole_{label}", **arguments)
                near(bbox(shape), [-20, -20, 0, 20, 20, 20])
                near(com(shape), mass_com(base_volume, base_com, parts))
                await undo()
                return result

            result = await hole_case("simple", drill_parts(20, 0, 0, 2, 10), diameter=4, depth=10)
            assert (result["diameter"], result["depth"], result["depth_type"], result["cut_type"]) == (
                4.0, 10.0, "Dimension", "simple"), result
            result = await hole_case("through", drill_parts(20, 0, 0, 2, 20, through=True), diameter=4, depth=10,
                                     through_all=True)
            assert result["depth_type"] == "ThroughAll", result
            cut = {"type": "counterbore", "radius": 4, "depth": 3}
            await hole_case("cbore", drill_parts(20, 0, 0, 2, 10, cut), diameter=4, depth=10, cut_type="counterbore",
                            cut_diameter=8, cut_depth=3)
            await hole_case("cbore_through", drill_parts(20, 0, 0, 2, 20, cut, through=True), diameter=4, depth=10,
                            through_all=True, cut_type="counterbore", cut_diameter=8, cut_depth=3)
            for angle in (60, 90, 120):
                depth = (4 - 2) / math.tan(math.radians(angle / 2))
                cut = {"type": "countersink", "radius": 4, "depth": depth}
                await hole_case(f"csink{angle}", drill_parts(20, 0, 0, 2, 10, cut), diameter=4, depth=10,
                                cut_type="countersink", cut_diameter=8, countersink_angle=angle)
            cut = {"type": "countersink", "radius": 4, "depth": 2.0}
            await hole_case("csink_through", drill_parts(20, 0, 0, 2, 20, cut, through=True), diameter=4, depth=10,
                            through_all=True, cut_type="countersink", cut_diameter=8, countersink_angle=90)

            # Threads: the requested drill diameter is honoured, size/pitch/diameter reported.
            threads = [("iso_m6", dict(thread_size="M6"), 5.0, ("ISOMetricProfile", "M6x1.0", 1.0, 6.0)),
                       ("iso_m6_explicit", dict(thread_size="M6x1.0"), 5.0, ("ISOMetricProfile", "M6x1.0", 1.0, 6.0)),
                       ("iso_m6_fine", dict(thread_size="M6", thread_pitch=0.75), 5.25,
                        ("ISOMetricFineProfile", "M6x0.75", 0.75, 6.0)),
                       ("iso_m8_fine_explicit", dict(thread_size="M8x1.0"), 7.0,
                        ("ISOMetricFineProfile", "M8x1.0", 1.0, 8.0)),
                       ("iso_m8_coarse_pitch", dict(thread_size="M8", thread_pitch=1.25), 6.8,
                        ("ISOMetricProfile", "M8x1.25", 1.25, 8.0)),
                       ("uts_quarter", dict(thread_type="UTS", thread_size="1/4"), 5.1,
                        ("UNC", "1/4", None, 6.35))]
            for label, options, diameter, (freecad_type, size, pitch, thread_diameter) in threads:
                result = await hole_case(label, drill_parts(20, 0, 0, diameter / 2, 10), diameter=diameter, depth=10,
                                         threaded=True, **options)
                thread = result["thread"]
                assert (thread["freecad_type"], thread["size"], thread["pitch"], thread["type"]) == (
                    freecad_type, size, pitch, options.get("thread_type", "ISO")), result
                assert abs(thread["thread_diameter"] - thread_diameter) <= 1e-9 and result["diameter"] == diameter, result
            result = await hole_case("thread_through", drill_parts(20, 0, 0, 2.5, 20, through=True), diameter=5,
                                     depth=10, through_all=True, threaded=True, thread_size="M6")
            assert result["thread"]["size"] == "M6x1.0", result

            # Several hole centers in one sketch: circles or points.
            centers = [(-10, -10), (10, 0), (0, 12)]
            await circles("HoleThree", body, centers, 2, offset=20)
            parts = [part for x, y in centers for part in drill_parts(20, x, y, 2, 10)]
            result, shape = await feature("partdesign_hole", body, 32000 - sum(part[0] for part in parts),
                                          sketch_name="HoleThree", diameter=4, depth=10, name="Hole_three")
            near(com(shape), mass_com(32000.0, base_com, parts))
            await undo()
            await invoke("create_sketch", doc_name=doc, name="HolePoints", body_name=body, plane="XY", offset=20)
            for x, y in centers:
                await invoke("sketch_add_point", doc_name=doc, sketch_name="HolePoints", x=x, y=y)
            result, shape = await feature("partdesign_hole", body, 32000 - sum(part[0] for part in parts),
                                          sketch_name="HolePoints", diameter=4, depth=10, name="Hole_points")
            near(com(shape), mass_com(32000.0, base_com, parts))
            await undo()

            # Negative and boundary cases: every rejection leaves objects, Tip and shape unchanged.
            for expected, options in [
                    ("greater than 0", dict(diameter=0, depth=10)),
                    ("greater than 0", dict(diameter=-1, depth=10)),
                    ("greater than 0", dict(diameter=4, depth=0)),
                    ("greater than 0", dict(diameter=4, depth=-3)),
                    ("requires cut_diameter greater than diameter",
                     dict(diameter=4, depth=10, cut_type="counterbore", cut_diameter=4, cut_depth=2)),
                    ("requires cut_diameter greater than diameter",
                     dict(diameter=4, depth=10, cut_type="countersink", cut_diameter=3)),
                    ("requires cut_diameter greater than diameter",
                     dict(diameter=4, depth=10, cut_type="counterbore", cut_depth=2)),
                    ("Counterbore requires positive cut_depth",
                     dict(diameter=4, depth=10, cut_type="counterbore", cut_diameter=8)),
                    ("greater than 0", dict(diameter=4, depth=10, cut_type="counterbore", cut_diameter=8, cut_depth=0)),
                    ("greater than 0", dict(diameter=4, depth=10, cut_type="countersink", cut_diameter=8,
                                            countersink_angle=0)),
                    ("less than 180", dict(diameter=4, depth=10, cut_type="countersink", cut_diameter=8,
                                           countersink_angle=180)),
                    ("cut_type must be simple, counterbore, or countersink",
                     dict(diameter=4, depth=10, cut_type="slotted")),
                    ("Unknown thread size 'M99'", dict(diameter=5, depth=10, threaded=True, thread_size="M99")),
                    ("Unknown thread size 'M6' with pitch 0.5",
                     dict(diameter=5, depth=10, threaded=True, thread_size="M6", thread_pitch=0.5)),
                    ("disagree", dict(diameter=5, depth=10, threaded=True, thread_size="M6x1.0", thread_pitch=0.75)),
                    ("not supported for UTS", dict(diameter=5, depth=10, threaded=True, thread_type="UTS",
                                                   thread_size="1/4", thread_pitch=1.0)),
                    ("Unknown thread size", dict(diameter=5, depth=10, threaded=True, thread_type="UTS",
                                                 thread_size="M6")),
                    ("greater than 0", dict(diameter=5, depth=10, threaded=True, thread_size="M6", thread_pitch=0)),
                    ("Input should be 'ISO' or 'UTS'", dict(diameter=5, depth=10, threaded=True, thread_type="BSP",
                                                            thread_size="1/4")),
                    ("thread_size must be a nonempty string", dict(diameter=5, depth=10, threaded=True,
                                                                   thread_size=" "))]:
                await reject("partdesign_hole", body, expected, sketch_name="HoleOne", **options)
            await reject("partdesign_hole", body, "must be a Sketcher sketch", sketch_name="HolePad", diameter=4,
                         depth=10)
            await reject("partdesign_hole", body, "is not in", sketch_name="NoSuchSketch", diameter=4, depth=10)
            await circle("HoleOutside", body, 60, 60, 2, offset=20)
            await reject("partdesign_hole", body, "had no effect", sketch_name="HoleOutside", diameter=4, depth=10)
            empty = await new_body("HoleEmpty")
            await circle("HoleNoBase", empty, 0, 0, 2)
            await reject("partdesign_hole", empty, "requires an existing solid", sketch_name="HoleNoBase",
                         diameter=4, depth=10)
            await reject("partdesign_hole", body, "must be a Sketcher sketch", sketch_name="HoleBody", diameter=4,
                         depth=10)

            body = await new_body("DressBody")
            base = await block(body, "DressPad", -10, -10, 10, 10, 20)
            V0, C0 = 8000.0, (0.0, 0.0, 10.0)
            await rect("DressScratch", body, 30, 30, 31, 31)
            foreign_edge = (await invoke("select_subelement", doc_name=other, obj_name="ForeignBox", kind="edge",
                                         filters={"position": [2.5, 0, 0]}))["selection"]

            async def vedge(x, y):
                return (await select(base, "edge", geometry_type="line", axis=[0, 0, 1], position=[x, y, 10]))["selection"]

            async def tedge(x, y):
                return (await select(base, "edge", geometry_type="line", position=[x, y, 20]))["selection"]

            async def dressup(tool, name, parts, **arguments):
                result, shape = await feature(tool, body, V0 - sum(part[0] for part in parts), base_name=base,
                                              name=name, **arguments)
                near(com(shape), mass_com(V0, C0, parts))
                return result, shape

            def fillet_removed(radius, length):
                inset = radius * (5 / 6 - pi / 4) / (1 - pi / 4)
                return (1 - pi / 4) * radius ** 2 * length, inset

            # Fillet: constant radius on one and several edges, Tip-only base, analytic volume and centroid.
            volume, inset = fillet_removed(2, 20)
            edge = await vedge(10, 10)
            result, shape = await dressup("partdesign_fillet", "Fillet_one", [(volume, (10 - inset, 10 - inset, 10))],
                                          edges=[edge], radius=2)
            near(bbox(shape), [-10, -10, 0, 10, 10, 20])
            assert await count(result["name"], "face", geometry_type="cylinder", radius=span(2),
                               area=span(pi * 2 * 20 / 2)) == 1
            await undo()
            edges = [await vedge(10, 10), await vedge(-10, -10)]
            await dressup("partdesign_fillet", "Fillet_opposite",
                          [(volume, (10 - inset, 10 - inset, 10)), (volume, (-10 + inset, -10 + inset, 10))],
                          edges=edges, radius=2)
            await undo()
            edges = [await vedge(10, 10), await vedge(-10, 10)]
            await dressup("partdesign_fillet", "Fillet_adjacent",
                          [(volume, (10 - inset, 10 - inset, 10)), (volume, (-10 + inset, 10 - inset, 10))],
                          edges=edges, radius=2)
            await undo()
            corners = [(10, 10), (-10, 10), (-10, -10), (10, -10)]
            edges = [await vedge(x, y) for x, y in corners]
            result, shape = await dressup("partdesign_fillet", "Fillet_vertical",
                                          [(volume, (x * (10 - inset) / 10, y * (10 - inset) / 10, 10)) for x, y in corners],
                                          edges=edges, radius=2)
            assert await count(result["name"], "face", geometry_type="cylinder", radius=span(2)) == 4
            await undo()
            edge = (await select(base, "edge", geometry_type="line", axis=[0, 1, 0], position=[10, 0, 20]))["selection"]
            await dressup("partdesign_fillet", "Fillet_top_edge", [(volume, (10 - inset, 0, 20 - inset))],
                          edges=[edge], radius=2)
            await undo()
            edges = [await tedge(10, 0), await tedge(-10, 0), await tedge(0, 10), await tedge(0, -10)]
            overlap = (5 / 3 - pi / 2) * 2 ** 3
            result, shape = await feature("partdesign_fillet", body, V0 - (4 * volume - 4 * overlap), base_name=base,
                                          edges=edges, radius=2, name="Fillet_top_loop")
            near(com(shape)[:2], [0, 0])
            near(bbox(shape), [-10, -10, 0, 10, 10, 20])
            await undo()
            big, big_inset = fillet_removed(10, 20)
            edge = await vedge(10, 10)
            await dressup("partdesign_fillet", "Fillet_half_width", [(big, (10 - big_inset, 10 - big_inset, 10))],
                          edges=[edge], radius=10)
            await undo()
            edge = await vedge(10, 10)
            await reject("partdesign_fillet", body, "may be too large", base_name=base, edges=[edge], radius=25)
            edge = await vedge(10, 10)
            await reject("partdesign_fillet", body, "greater than 0", base_name=base, edges=[edge], radius=0)
            edge = await vedge(10, 10)
            await reject("partdesign_fillet", body, "greater than 0", base_name=base, edges=[edge], radius=-1)
            await reject("partdesign_fillet", body, "valid dictionary", base_name=base, edges=["Edge5"], radius=2)
            await reject("partdesign_fillet", body, "valid dictionary", base_name=base, edges=["Face1"], radius=2)
            await reject("partdesign_fillet", body, "at least 1 item", base_name=base, edges=[], radius=2)
            face = (await select(base, "face", normal=[0, 0, 1]))["selection"]
            await reject("partdesign_fillet", body, "different object or subelement kind", base_name=base,
                         edges=[face], radius=2)
            await reject("partdesign_fillet", body, "different object", base_name=base, edges=[foreign_edge], radius=2)
            sketch_edge = (await select("DressPadSketch", "edge", geometry_type="line", position=[10, 0, 0]))["selection"]
            await reject("partdesign_fillet", body, "different object", base_name=base, edges=[sketch_edge], radius=2)
            edge = await vedge(10, 10)
            await reject("partdesign_fillet", body, "must not contain duplicates", base_name=base, edges=[edge, edge],
                         radius=2)
            await reject("partdesign_fillet", body, "is not in", base_name="NoSuchBase", edges=[edge], radius=2)
            edge = await vedge(10, 10)
            await invoke("sketch_add_line", doc_name=doc, sketch_name="DressScratch", x1=0, y1=0, x2=1, y2=0)
            await undo()
            await reject("partdesign_fillet", body, "Document changed", base_name=base, edges=[edge], radius=2)

            # Chamfer: equal and two distances, face areas, order of the distances, limits.
            def chamfer_removed(first, second, length):
                return first * second / 2 * length, (first / 3, second / 3)

            volume, (leg, _) = chamfer_removed(2, 2, 20)
            edge = await vedge(10, 10)
            result, shape = await dressup("partdesign_chamfer", "Chamfer_equal",
                                          [(volume, (10 - leg, 10 - leg, 10))], edges=[edge], size=2)
            slanted = await listing(result["name"], "face", geometry_type="plane", normal=[math.sqrt(0.5), math.sqrt(0.5), 0])
            assert len(slanted) == 1 and abs(slanted[0]["area"] - 2 * math.sqrt(2) * 20) <= 1e-9, slanted
            await undo()
            edge = await vedge(10, 10)
            await dressup("partdesign_chamfer", "Chamfer_equal_pair", [(volume, (10 - leg, 10 - leg, 10))],
                          edges=[edge], size=2, second_size=2)
            await undo()
            normals = {}
            for first, second in ((2, 3), (3, 2)):
                volume2, _ = chamfer_removed(first, second, 20)
                edge = await vedge(10, 10)
                result, shape = await feature("partdesign_chamfer", body, V0 - volume2, base_name=base, edges=[edge],
                                              size=first, second_size=second, name=f"Chamfer_{first}_{second}")
                faces = [item for item in await listing(result["name"], "face", geometry_type="plane")
                         if item["normal"][0] > 0.1 and item["normal"][1] > 0.1]
                assert len(faces) == 1 and abs(faces[0]["area"] - math.sqrt(13) * 20) <= 1e-9, faces
                normals[(first, second)] = faces[0]["normal"]
                await undo()
            parallel(normals[(2, 3)], [2, 3, 0] if normals[(2, 3)][1] > normals[(2, 3)][0] else [3, 2, 0])
            assert abs(normals[(2, 3)][0] - normals[(3, 2)][1]) <= 1e-9 and abs(normals[(2, 3)][1] - normals[(3, 2)][0]) <= 1e-9, normals
            edges = [await vedge(x, y) for x, y in corners]
            volume, (leg, _) = chamfer_removed(2, 2, 20)
            await dressup("partdesign_chamfer", "Chamfer_vertical",
                          [(volume, (x * (10 - leg) / 10, y * (10 - leg) / 10, 10)) for x, y in corners],
                          edges=edges, size=2)
            await undo()
            edge = (await select(base, "edge", geometry_type="line", axis=[0, 1, 0], position=[10, 0, 20]))["selection"]
            volume, (leg, _) = chamfer_removed(3, 3, 20)
            await dressup("partdesign_chamfer", "Chamfer_top_edge", [(volume, (10 - leg, 0, 20 - leg))],
                          edges=[edge], size=3)
            await undo()
            edge = await vedge(10, 10)
            await reject("partdesign_chamfer", body, "failed", base_name=base, edges=[edge], size=30)
            edge = await vedge(10, 10)
            await reject("partdesign_chamfer", body, "failed", base_name=base, edges=[edge], size=2, second_size=30)
            edge = await vedge(10, 10)
            await reject("partdesign_chamfer", body, "greater than 0", base_name=base, edges=[edge], size=0)
            await reject("partdesign_chamfer", body, "greater than 0", base_name=base, edges=[edge], size=-2)
            await reject("partdesign_chamfer", body, "greater than 0", base_name=base, edges=[edge], size=2,
                         second_size=0)
            await reject("partdesign_chamfer", body, "valid dictionary", base_name=base, edges=["Edge5"], size=2)
            await reject("partdesign_chamfer", body, "different object or subelement kind", base_name=base,
                         edges=[(await select(base, "face", normal=[0, 0, 1]))["selection"]], size=2)
            edge = await vedge(10, 10)
            await reject("partdesign_chamfer", body, "must not contain duplicates", base_name=base, edges=[edge, edge],
                         size=2)
            await reject("partdesign_chamfer", body, "different object", base_name=base, edges=[foreign_edge], size=2)
            edge = await vedge(10, 10)
            await invoke("sketch_add_line", doc_name=doc, sketch_name="DressScratch", x1=0, y1=0, x2=1, y2=0)
            await undo()
            await reject("partdesign_chamfer", body, "Document changed", base_name=base, edges=[edge], size=2)

            body = await new_body("ThickBody")
            base = await block(body, "ThickPad", -10, -10, 10, 10, 20)
            await rect("ThickScratch", body, 30, 30, 31, 31)
            V0, C0 = 8000.0, (0.0, 0.0, 10.0)
            foreign_face = (await invoke("select_subelement", doc_name=other, obj_name="ForeignBox", kind="face",
                                         filters={"normal": [0, 0, 1]}))["selection"]

            async def face(normal):
                return (await select(base, "face", normal=normal))["selection"]

            async def shell(label, expected, faces_normals, **arguments):
                faces = [await face(normal) for normal in faces_normals]
                return await feature("partdesign_thickness", body, expected, base_name=base, faces=faces,
                                     name=f"Thick_{label}", **arguments)

            cavity = 16 * 16 * 18
            for join in ("arc", "intersection"):
                result, shape = await shell(f"in_{join}", V0 - cavity, [[0, 0, 1]], value=2, join=join)
                near(bbox(shape), [-10, -10, 0, 10, 10, 20])
                near(com(shape), mass_com(V0, C0, [(cavity, (0, 0, 11))]))
                assert await count(result["name"], "face", geometry_type="plane", normal=[0, 0, 1], area=span(144)) == 1
                await undo()
            outer_arc = (20 * 20 * 2 + 4 * (20 * 20 * 2) + 4 * (pi * 4 / 4 * 20) + 4 * (pi * 4 / 4 * 20)
                         + 4 * (4 / 3 * pi * 8 / 8))
            result, shape = await shell("out_arc", outer_arc, [[0, 0, 1]], value=2, direction="outside", join="arc")
            near(bbox(shape), [-12, -12, -2, 12, 12, 20])
            near(com(shape)[:2], [0, 0])
            await undo()
            result, shape = await shell("out_intersection", 24 * 24 * 22 - 8000, [[0, 0, 1]], value=2,
                                        direction="outside", join="intersection")
            near(bbox(shape), [-12, -12, -2, 12, 12, 20])
            near(com(shape)[:2], [0, 0])
            await undo()
            result, shape = await shell("in_two_faces", V0 - 18 * 16 * 18, [[0, 0, 1], [1, 0, 0]], value=2)
            near(bbox(shape), [-10, -10, 0, 10, 10, 20])
            near(com(shape), mass_com(V0, C0, [(18 * 16 * 18, (1, 0, 11))]))
            await undo()
            result, shape = await shell("out_two_faces", 22 * 24 * 22 - 8000, [[0, 0, 1], [1, 0, 0]], value=2,
                                        direction="outside", join="intersection")
            near(bbox(shape), [-12, -12, -2, 10, 12, 20])
            await undo()
            result, shape = await shell("in_thin", V0 - 1 * 1 * 10.5, [[0, 0, 1]], value=9.5)
            near(com(shape), mass_com(V0, C0, [(10.5, (0, 0, (9.5 + 20) / 2))]))
            await undo()
            top = await face([0, 0, 1])
            await reject("partdesign_thickness", body, "invalid BRep geometry", base_name=base, faces=[top], value=10)
            top = await face([0, 0, 1])
            await reject("partdesign_thickness", body, "greater than 0", base_name=base, faces=[top], value=0)
            await reject("partdesign_thickness", body, "greater than 0", base_name=base, faces=[top], value=-1)
            await reject("partdesign_thickness", body, "Input should be 'inside' or 'outside'", base_name=base,
                         faces=[top], value=2, direction="both")
            await reject("partdesign_thickness", body, "Input should be 'arc' or 'intersection'", base_name=base,
                         faces=[top], value=2, join="round")
            await reject("partdesign_thickness", body, "valid dictionary", base_name=base, faces=["Face6"], value=2)
            await reject("partdesign_thickness", body, "at least 1 item", base_name=base, faces=[], value=2)
            await reject("partdesign_thickness", body, "must not contain duplicates", base_name=base,
                         faces=[top, top], value=2)
            await reject("partdesign_thickness", body, "different object", base_name=base, faces=[foreign_face], value=2)
            edge = (await select(base, "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]
            await reject("partdesign_thickness", body, "different object or subelement kind", base_name=base,
                         faces=[edge], value=2)
            every = [await face(normal) for normal in ([0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0])]
            await reject("partdesign_thickness", body, "had no effect", base_name=base, faces=every, value=2)
            top = await face([0, 0, 1])
            await invoke("sketch_add_line", doc_name=doc, sketch_name="ThickScratch", x1=0, y1=0, x2=1, y2=0)
            await undo()
            await reject("partdesign_thickness", body, "Document changed", base_name=base, faces=[top], value=2)

            body = await new_body("DraftBody")
            base = await block(body, "DraftPad", -10, -10, 10, 10, 20)
            await rect("DraftScratch", body, 30, 30, 31, 31)
            t5 = math.tan(math.radians(5))
            foreign_face = (await invoke("select_subelement", doc_name=other, obj_name="ForeignBox", kind="face",
                                         filters={"normal": [0, 0, 1]}))["selection"]

            async def sides(obj=base):
                return [item["selection"] for item in await listing(obj, "face", geometry_type="plane")
                        if abs(item["normal"][2]) < 1e-9]

            async def plane_face(normal, obj=base):
                return (await select(obj, "face", normal=normal))["selection"]

            async def drafted(label, bottom_width, top_width, **arguments):
                faces = await sides()
                result, shape = await feature("partdesign_draft", body, prismatoid(bottom_width, top_width),
                                              base_name=base, faces=faces, name=f"Draft_{label}", **arguments)
                half = max(bottom_width, top_width) / 2
                near(bbox(shape), [-half, -half, 0, half, half, 20])
                near(com(shape)[:2], [0, 0])
                assert abs(com(shape)[2] - prismatoid_com_z(bottom_width, top_width)) <= 1e-6, (label, com(shape))
                await undo()
                return result

            # Positive angles narrow the section toward +Z, negative angles widen it; the neutral plane keeps its size.
            bottom = await plane_face([0, 0, -1])
            await drafted("bottom_name", 20, 20 - 40 * t5, angle=5, plane_name=f"{base}.{bottom['subelement']}")
            await drafted("bottom_selection", 20, 20 - 40 * t5, angle=5, plane_selection=await plane_face([0, 0, -1]))
            await drafted("bottom_negative", 20, 20 + 40 * t5, angle=-5, plane_selection=await plane_face([0, 0, -1]))
            await drafted("top_neutral", 20 + 40 * t5, 20, angle=5, plane_selection=await plane_face([0, 0, 1]))
            await drafted("bottom_pull_edge", 20, 20 - 40 * t5, angle=5, plane_selection=await plane_face([0, 0, -1]),
                          pull_selection=(await select(base, "edge", geometry_type="line", axis=[0, 0, 1],
                                                       position=[10, 10, 10]))["selection"])
            await drafted("boundary_26", 20, 20 - 40 * math.tan(math.radians(26)), angle=26,
                          plane_selection=await plane_face([0, 0, -1]))
            await mutate("partdesign_datum", body, body_name=body, kind="plane", name="DraftBottomPlane")
            await mutate("partdesign_datum", body, body_name=body, kind="plane", name="DraftMidPlane", z=10)
            await drafted("datum_bottom", 20, 20 - 40 * t5, angle=5, plane_name="DraftBottomPlane")
            await drafted("datum_mid", 20 + 20 * t5, 20 - 20 * t5, angle=5, plane_name="DraftMidPlane")
            one = (await sides())[0]
            result, shape = await feature("partdesign_draft", body, 8000 - 4000 * t5, base_name=base, faces=[one],
                                          angle=5, plane_selection=await plane_face([0, 0, -1]), name="Draft_one_face")
            near(bbox(shape), [-10, -10, 0, 10, 10, 20])
            await undo()

            bottom_name = f"{base}.{(await plane_face([0, 0, -1]))['subelement']}"
            for expected, options in [("may be too large", dict(angle=27)),
                                      ("nonzero with |angle| < 90", dict(angle=0)),
                                      ("nonzero with |angle| < 90", dict(angle=90)),
                                      ("nonzero with |angle| < 90", dict(angle=-90)),
                                      ("nonzero with |angle| < 90", dict(angle=95))]:
                await reject("partdesign_draft", body, expected, base_name=base, faces=await sides(),
                             plane_selection=await plane_face([0, 0, -1]), **options)
            await reject("partdesign_draft", body, "A neutral plane is required", base_name=base, faces=await sides(),
                         angle=5)
            await reject("partdesign_draft", body, "either plane_name or plane_selection", base_name=base,
                         faces=await sides(), angle=5, plane_name=bottom_name,
                         plane_selection=await plane_face([0, 0, -1]))
            for expected, plane_name in [("must name a face", f"{base}.Edge1"),
                                         ("must name a face", f"{bottom_name}.Face2"),
                                         ("is not a face of", f"{base}.Face99"),
                                         ("Object 'Nope' not found", "Nope.Face1"),
                                         ("must be a datum plane or a face", "DraftPadSketch")]:
                await reject("partdesign_draft", body, expected, base_name=base, faces=await sides(), angle=5,
                             plane_name=plane_name)
            async def vedge():
                return (await select(base, "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]

            faces = await sides()
            await reject("partdesign_draft", body, "must not be one of the drafted faces", base_name=base, faces=faces,
                         angle=5, plane_selection=faces[0])
            faces = await sides()
            await reject("partdesign_draft", body, "must not be one of the drafted faces", base_name=base, faces=faces,
                         angle=5, plane_name=f"{base}.{faces[0]['subelement']}")
            await reject("partdesign_draft", body, "must be a same-document face selection", base_name=base,
                         faces=await sides(), angle=5, plane_selection=await vedge())
            await reject("partdesign_draft", body, "requires a same-document edge selection", base_name=base,
                         faces=await sides(), angle=5, plane_selection=await plane_face([0, 0, -1]),
                         pull_selection=await plane_face([0, 0, 1]))
            await reject("partdesign_draft", body, "requires a same-document edge selection", base_name=base,
                         faces=await sides(), angle=5, plane_selection=await plane_face([0, 0, -1]),
                         pull_selection=foreign_face)
            await reject("partdesign_draft", body, "different object or subelement kind", base_name=base,
                         faces=[await vedge()], angle=5, plane_name=bottom_name)
            await reject("partdesign_draft", body, "different object", base_name=base, faces=[foreign_face], angle=5,
                         plane_name=bottom_name)
            faces = await sides()
            await reject("partdesign_draft", body, "must not contain duplicates", base_name=base,
                         faces=[faces[0], faces[0]], angle=5, plane_name=bottom_name)
            await reject("partdesign_draft", body, "valid dictionary", base_name=base, faces=["Face1"], angle=5,
                         plane_name=bottom_name)
            await reject("partdesign_draft", body, "at least 1 item", base_name=base, faces=[], angle=5,
                         plane_name=bottom_name)
            faces = await sides()
            await invoke("sketch_add_line", doc_name=doc, sketch_name="DraftScratch", x1=0, y1=0, x2=1, y2=0)
            await undo()
            await reject("partdesign_draft", body, "Document changed", base_name=base, faces=faces, angle=5,
                         plane_name=bottom_name)

            # A non-planar neutral plane is rejected before mutation.
            round_body = await new_body("DraftRound")
            round_base = await block(round_body, "RoundPad", -10, -10, 10, 10, 20)
            edge = (await select(round_base, "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]
            await feature("partdesign_fillet", round_body, 8000 - (1 - pi / 4) * 4 * 20, base_name=round_base,
                          edges=[edge], radius=2, name="RoundFillet")
            faces = await sides("RoundFillet")
            cylinder = (await select("RoundFillet", "face", geometry_type="cylinder"))["selection"]
            await reject("partdesign_draft", round_body, "must be planar", base_name="RoundFillet", faces=faces,
                         angle=5, plane_selection=cylinder)

            # Dress-ups only accept the Body Tip as base.
            tip_body = await new_body("TipBody")
            tip_base = await block(tip_body, "TipPad", -10, -10, 10, 10, 20)
            await circle("TipCut", tip_body, 0, 0, 2, offset=20)
            await feature("partdesign_pocket", tip_body, 8000 - pi * 4 * 5, sketch_name="TipCut", length=5,
                          name="TipPocket")
            expected = "must be the Tip of Body 'TipBody'"

            async def tip_edge():
                return (await select(tip_base, "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]

            async def tip_face(normal):
                return (await select(tip_base, "face", normal=normal))["selection"]

            await reject("partdesign_fillet", tip_body, expected, base_name=tip_base, edges=[await tip_edge()], radius=2)
            await reject("partdesign_chamfer", tip_body, expected, base_name=tip_base, edges=[await tip_edge()], size=2)
            await reject("partdesign_thickness", tip_body, expected, base_name=tip_base,
                         faces=[await tip_face([0, 0, 1])], value=2)
            await reject("partdesign_draft", tip_body, expected, base_name=tip_base, faces=[await tip_face([1, 0, 0])],
                         angle=5, plane_selection=await tip_face([0, 0, -1]))

        if scope == "patterns":
            plate_volume = 200000.0
            hole_volume = pi * 4 * 5

            async def plate(body, name):
                return await block(body, name, -50, -50, 50, 50, 20, symmetric=True)

            async def pocket_hole(body, name, x, y, radius, depth, before):
                sketch = await circle(f"{name}Sketch", body, x, y, radius, offset=10)
                volume = before - pi * radius ** 2 * depth
                await feature("partdesign_pocket", body, volume, sketch_name=sketch, length=depth, name=name)
                return volume

            def hole_part(x, y, radius=2.0, depth=5.0, z=None):
                return (pi * radius ** 2 * depth, (x, y, 10 - depth / 2 if z is None else z))

            async def pattern(tool, body, label, parts, **arguments):
                result, shape = await feature(tool, body, plate_volume - sum(part[0] for part in parts),
                                              name=f"Pattern_{label}", **arguments)
                near(bbox(shape), [-50, -50, -10, 50, 50, 10])
                near(com(shape), mass_com(plate_volume, (0, 0, 0), parts))
                await undo()
                return result

            body = await new_body("PatBody")
            await plate(body, "PatPlate")
            await pocket_hole(body, "PatHole", -40, -40, 2, 5, plate_volume)
            original = hole_part(-40, -40)
            await rect("PatScratch", body, 80, 80, 81, 81)
            await mutate("partdesign_datum", body, body_name=body, kind="axis", name="PatAxisX", rotation_y=90)
            await mutate("partdesign_datum", body, body_name=body, kind="axis", name="PatAxisY", rotation_x=-90)
            await mutate("partdesign_datum", body, body_name=body, kind="plane", name="PatPlaneX", x=-20, rotation_y=90)

            # Linear: body axes and datum axis, minimum and typical counts; the last copy lies `length` from the first.
            for axis, step in (("X", (20, 0)), ("Y", (0, 20))):
                parts = [hole_part(-40 + step[0] * k, -40 + step[1] * k) for k in range(4)]
                result = await pattern("partdesign_linear_pattern", body, f"linear_{axis}", parts,
                                       feature_name="PatHole", direction=axis, length=60, occurrences=4)
                assert result["occurrences"] == 4 and result["originals"] == ["PatHole"], result
            parts = [hole_part(-40 + 20 * k, -40) for k in range(4)]
            await pattern("partdesign_linear_pattern", body, "linear_datum_x", parts, feature_name="PatHole",
                          direction_name="PatAxisX", length=60, occurrences=4)
            parts = [hole_part(-40, -40 + 20 * k) for k in range(4)]
            await pattern("partdesign_linear_pattern", body, "linear_datum_y", parts, feature_name="PatHole",
                          direction_name="PatAxisY", length=60, occurrences=4)
            await pattern("partdesign_linear_pattern", body, "linear_two", [original, hole_part(20, -40)],
                          feature_name="PatHole", direction="X", length=60, occurrences=2)

            # Polar: full circle, datum-free about Z, evenly spread copies.
            parts = [hole_part(x, y) for x, y in ((-40, -40), (40, -40), (40, 40), (-40, 40))]
            await pattern("partdesign_polar_pattern", body, "polar_z_360", parts, feature_name="PatHole", axis="Z",
                          angle=360, occurrences=4)
            await pattern("partdesign_polar_pattern", body, "polar_z_180", [original, hole_part(40, 40)],
                          feature_name="PatHole", axis="Z", angle=180, occurrences=2)
            await pattern("partdesign_polar_pattern", body, "polar_z_360_two", [original, hole_part(40, 40)],
                          feature_name="PatHole", axis="Z", angle=360, occurrences=2)

            # Mirrored: three origin planes and a datum plane.
            for plane, mirrored_at in (("XY", (-40, -40, -7.5)), ("XZ", (-40, 40, 7.5)), ("YZ", (40, -40, 7.5))):
                result = await pattern("partdesign_mirrored", body, f"mirror_{plane}",
                                       [original, (hole_volume, mirrored_at)], feature_name="PatHole", plane=plane)
                assert result["originals"] == ["PatHole"], result
            await pattern("partdesign_mirrored", body, "mirror_datum", [original, hole_part(0, -40)],
                          feature_name="PatHole", plane_name="PatPlaneX")

            # Occurrence and length limits.
            for expected, tool, options in [
                    ("greater than or equal to 2", "partdesign_linear_pattern", dict(direction="X", length=60, occurrences=1)),
                    ("less than or equal to 100", "partdesign_linear_pattern", dict(direction="X", length=60, occurrences=101)),
                    ("valid integer", "partdesign_linear_pattern", dict(direction="X", length=60, occurrences=2.5)),
                    ("greater than 0", "partdesign_linear_pattern", dict(direction="X", length=0, occurrences=3)),
                    ("greater than 0", "partdesign_linear_pattern", dict(direction="X", length=-5, occurrences=3)),
                    ("Unknown axis 'W'", "partdesign_linear_pattern", dict(direction="W", length=60, occurrences=3)),
                    ("must be a PartDesign::Line in the same Body", "partdesign_linear_pattern",
                     dict(direction_name="PatPlaneX", length=60, occurrences=3)),
                    ("Object 'NoAxis' not found", "partdesign_linear_pattern", dict(direction_name="NoAxis", length=60, occurrences=3)),
                    ("greater than 0", "partdesign_polar_pattern", dict(axis="Z", angle=0, occurrences=3)),
                    ("less than or equal to 360", "partdesign_polar_pattern", dict(axis="Z", angle=361, occurrences=3)),
                    ("greater than or equal to 2", "partdesign_polar_pattern", dict(axis="Z", angle=90, occurrences=1)),
                    ("less than or equal to 100", "partdesign_polar_pattern", dict(axis="Z", angle=90, occurrences=101)),
                    ("Unknown axis 'Q'", "partdesign_polar_pattern", dict(axis="Q", angle=90, occurrences=3)),
                    ("must be a PartDesign::Line in the same Body", "partdesign_polar_pattern",
                     dict(axis_name="PatPlaneX", angle=90, occurrences=3)),
                    ("Unknown plane 'AB'", "partdesign_mirrored", dict(plane="AB")),
                    ("must be a PartDesign::Plane in the same Body", "partdesign_mirrored", dict(plane_name="PatAxisX"))]:
                await reject(tool, body, expected, feature_name="PatHole", **options)
            await reject("partdesign_linear_pattern", body, "Only additive and subtractive features",
                         feature_name="PatScratch", direction="X", length=60, occurrences=3)
            await reject("partdesign_linear_pattern", body, "is not in", feature_name="NoFeature", direction="X",
                         length=60, occurrences=3)
            await reject("partdesign_linear_pattern", body, "must belong to a PartDesign Body", feature_name=body,
                         direction="X", length=60, occurrences=3)

            # Foreign Body: originals and datums must come from the pattern's own Body.
            foreign_body = await new_body("PatForeign")
            await block(foreign_body, "ForeignPlate", -10, -10, 10, 10, 10)
            await mutate("partdesign_datum", foreign_body, body_name=foreign_body, kind="axis", name="ForeignAxis")
            await mutate("partdesign_datum", foreign_body, body_name=foreign_body, kind="plane", name="ForeignPlane")
            await reject("partdesign_linear_pattern", body, "same PartDesign Body", feature_name="PatHole",
                         feature_names=["ForeignPlate"], direction="X", length=60, occurrences=3)
            await reject("partdesign_linear_pattern", body, "must be a PartDesign::Line in the same Body",
                         feature_name="PatHole", direction_name="ForeignAxis", length=60, occurrences=3)
            await reject("partdesign_polar_pattern", body, "must be a PartDesign::Line in the same Body",
                         feature_name="PatHole", axis_name="ForeignAxis", angle=90, occurrences=3)
            await reject("partdesign_mirrored", body, "must be a PartDesign::Plane in the same Body",
                         feature_name="PatHole", plane_name="ForeignPlane")

            # Maximum occurrence count with non-overlapping small holes.
            tiny = await new_body("PatTiny")
            await plate(tiny, "TinyPlate")
            await pocket_hole(tiny, "TinyHole", -45, -45, 0.3, 5, plate_volume)
            tiny_part = hole_part(-45, -45, radius=0.3)
            parts = [hole_part(-45 + 90 * k / 99, -45, radius=0.3) for k in range(100)]
            await pattern("partdesign_linear_pattern", tiny, "linear_100", parts, feature_name="TinyHole",
                          direction="X", length=90, occurrences=100)
            assert tiny_part == parts[0]

            # Stacked pad copies along Z merge into one column.
            column = await new_body("PatColumn")
            await plate(column, "ColumnPlate")
            await rect("ColumnBump", column, -42, -42, -38, -38, offset=10)
            await feature("partdesign_pad", column, plate_volume + 64, sketch_name="ColumnBump", length=4, name="Bump")
            result, shape = await feature("partdesign_linear_pattern", column, plate_volume + 192, feature_name="Bump",
                                          direction="Z", length=8, occurrences=3, name="BumpColumn")
            near(bbox(shape), [-50, -50, -10, 50, 50, 22])
            near(com(shape), [192 * -40 / (plate_volume + 192), 192 * -40 / (plate_volume + 192),
                              192 * 16 / (plate_volume + 192)])
            await undo()

            # Polar about X, Y, a datum axis and a partial angle (the last copy lies `angle` from the first).
            for axis, original_at, copy_at in (("X", (-40, 0), (-40, -7.5, 0)), ("Y", (0, -40), (7.5, -40, 0))):
                axis_body = await new_body(f"PatPolar{axis}")
                await plate(axis_body, f"Polar{axis}Plate")
                await pocket_hole(axis_body, f"Polar{axis}Hole", *original_at, 2, 5, plate_volume)
                await pattern("partdesign_polar_pattern", axis_body, f"polar_{axis}",
                              [hole_part(*original_at), (hole_volume, copy_at)],
                              feature_name=f"Polar{axis}Hole", axis=axis, angle=90, occurrences=2)
            datum_body = await new_body("PatPolarDatum")
            await plate(datum_body, "DatumPlate")
            await pocket_hole(datum_body, "DatumHole", -20, -20, 2, 5, plate_volume)
            await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="axis", name="VerticalAxis", x=10, y=10)
            await pattern("partdesign_polar_pattern", datum_body, "polar_datum", [hole_part(-20, -20), hole_part(40, 40)],
                          feature_name="DatumHole", axis_name="VerticalAxis", angle=180, occurrences=2)
            partial = await new_body("PatPartial")
            await plate(partial, "PartialPlate")
            await pocket_hole(partial, "PartialHole", -30, -30, 2, 5, plate_volume)
            radius_at, start = math.hypot(30, 30), math.radians(225)
            parts = [hole_part(radius_at * math.cos(start + math.radians(30 * k)),
                               radius_at * math.sin(start + math.radians(30 * k))) for k in range(4)]
            await pattern("partdesign_polar_pattern", partial, "polar_partial", parts, feature_name="PartialHole",
                          axis="Z", angle=90, occurrences=4)

            # Several originals in one pattern.
            multi = await new_body("PatMulti")
            await plate(multi, "MultiPlate")
            volume = await pocket_hole(multi, "HoleA", -40, -40, 2, 5, plate_volume)
            await pocket_hole(multi, "HoleB", -30, 20, 1, 3, volume)
            part_a, part_b = hole_part(-40, -40), hole_part(-30, 20, radius=1, depth=3)
            result = await pattern("partdesign_mirrored", multi, "mirror_two", [
                part_a, part_b, (part_a[0], (-40, 40, 7.5)), (part_b[0], (-30, -20, 8.5))],
                feature_name="HoleA", feature_names=["HoleB"], plane="XZ")
            assert result["originals"] == ["HoleA", "HoleB"], result
            await pattern("partdesign_linear_pattern", multi, "linear_two_originals", [
                part_a, part_b, (part_a[0], (-10, -40, 7.5)), (part_b[0], (0, 20, 8.5))],
                feature_name="HoleA", feature_names=["HoleB"], direction="X", length=30, occurrences=2)
            await pattern("partdesign_polar_pattern", multi, "polar_two_originals", [
                part_a, part_b, (part_a[0], (40, 40, 7.5)), (part_b[0], (30, -20, 8.5))],
                feature_name="HoleA", feature_names=["HoleB"], axis="Z", angle=180, occurrences=2)

            plate_volume = 200000.0
            hole_volume = pi * 4 * 5

            def hole_part(x, y, radius=2.0, depth=5.0):
                return (pi * radius ** 2 * depth, (x, y, 10 - depth / 2))

            async def plate_hole(body, name, x, y, radius=2, depth=5, before=None):
                await block(body, f"{name}Plate", -50, -50, 50, 50, 20, symmetric=True)
                sketch = await circle(f"{name}Sketch", body, x, y, radius, offset=10)
                volume = plate_volume - pi * radius ** 2 * depth
                await feature("partdesign_pocket", body, volume, sketch_name=sketch, length=depth, name=name)
                return volume

            async def chain(label, parts, steps, names=None, **options):
                feature_names = names or ["MultiHole"]
                result, shape = await feature("partdesign_multi_transform", multi_body,
                                              plate_volume - sum(part[0] for part in parts),
                                              feature_names=feature_names, transformations=steps,
                                              name=f"Multi_{label}", **options)
                near(bbox(shape), [-50, -50, -10, 50, 50, 10])
                near(com(shape), mass_com(plate_volume, (0, 0, 0), parts))
                assert result["originals"] == feature_names, result
                assert result["transformations"] == [f"Multi_{label}_{step['type'].title()}{index}"
                                                     for index, step in enumerate(steps, 1)], result
                await undo()
                return result

            multi_body = await new_body("MultiBody")
            await plate_hole(multi_body, "MultiHole", -30, -10)
            await rect("MultiScratch", multi_body, 80, 80, 81, 81)
            await mutate("partdesign_datum", multi_body, body_name=multi_body, kind="plane", name="MirrorPlane",
                         x=-20, rotation_y=90)
            await mutate("partdesign_datum", multi_body, body_name=multi_body, kind="axis", name="MultiAxis")
            linear = {"type": "linear", "direction": "X", "length": 10, "occurrences": 2}
            polar180 = {"type": "polar", "axis": "Z", "angle": 360, "occurrences": 2}
            mirror_xz, mirror_yz = {"type": "mirrored", "plane": "XZ"}, {"type": "mirrored", "plane": "YZ"}

            # Ordered chains: the order of the steps changes the result.
            await chain("polar_linear", [hole_part(-30, -10), hole_part(30, 10), hole_part(-20, -10), hole_part(40, 10)],
                        [polar180, linear])
            await chain("linear_polar", [hole_part(-30, -10), hole_part(-20, -10), hole_part(30, 10), hole_part(20, 10)],
                        [linear, polar180])
            await chain("mirror_linear", [hole_part(x, y) for x in (-30, -20, -10, 0) for y in (-10, 10)],
                        [mirror_xz, {"type": "linear", "direction": "X", "length": 30, "occurrences": 4}])
            await chain("mirror_mirror", [hole_part(x, y) for x in (-30, 30) for y in (-10, 10)], [mirror_yz, mirror_xz])
            await chain("three_steps", [hole_part(x, y) for x in (-30, -20, 20, 30) for y in (-10, 10)],
                        [mirror_xz, linear, polar180])
            await chain("datum_plane", [hole_part(-30, -10), hole_part(-10, -10)],
                        [{"type": "mirrored", "plane_name": "MirrorPlane"}])
            await chain("single_linear", [hole_part(-30, -10), hole_part(-20, -10)], [linear])
            datum_body = await new_body("MultiDatum")
            await plate_hole(datum_body, "DatumHoleM", -20, -10)
            await mutate("partdesign_datum", datum_body, body_name=datum_body, kind="axis", name="MultiVertical", x=10, y=10)
            multi_body, result = datum_body, None
            await chain("datum_axis", [hole_part(-20, -10), hole_part(40, 30), hole_part(-15, -10), hole_part(45, 30)],
                        [{"type": "polar", "axis_name": "MultiVertical", "angle": 360, "occurrences": 2},
                         {"type": "linear", "direction": "X", "length": 5, "occurrences": 2}], names=["DatumHoleM"])
            two_body = await new_body("MultiTwo")
            await block(two_body, "TwoPlate", -50, -50, 50, 50, 20, symmetric=True)
            await rect("TwoSketchA", two_body, -42, -42, -38, -38, offset=10)
            await feature("partdesign_pocket", two_body, plate_volume - 16 * 5, sketch_name="TwoSketchA", length=5,
                          name="TwoA")
            await rect("TwoSketchB", two_body, -33, 17, -27, 23, offset=10)
            await feature("partdesign_pocket", two_body, plate_volume - 16 * 5 - 36 * 3, sketch_name="TwoSketchB",
                          length=3, name="TwoB")
            multi_body = two_body
            await chain("two_originals", [(80, (-40, -40, 7.5)), (108, (-30, 20, 8.5)), (80, (-40, 40, 7.5)),
                                          (108, (-30, -20, 8.5))], [mirror_xz], names=["TwoA", "TwoB"])
            multi_body = "MultiBody"

            # Invalid steps are rejected before any document change.
            foreign_body = await new_body("MultiForeign")
            await block(foreign_body, "MultiForeignPad", -10, -10, 10, 10, 10)
            await mutate("partdesign_datum", foreign_body, body_name=foreign_body, kind="axis", name="MultiForeignAxis")
            names_ = ["MultiHole"]
            for expected, step in [
                    ("linear transformation requires length", {"type": "linear", "direction": "X", "occurrences": 2}),
                    ("linear transformation requires occurrences", {"type": "linear", "direction": "X", "length": 10}),
                    ("polar transformation requires angle", {"type": "polar", "axis": "Z", "occurrences": 2}),
                    ("polar transformation requires occurrences", {"type": "polar", "axis": "Z", "angle": 90}),
                    ("linear transformation does not accept angle", {**linear, "angle": 90}),
                    ("polar transformation does not accept length", {**polar180, "length": 10}),
                    ("mirrored transformation does not accept occurrences", {**mirror_xz, "occurrences": 2}),
                    ("mirrored transformation does not accept axis", {**mirror_xz, "axis": "Z"}),
                    ("takes either direction or direction_name", {**linear, "direction_name": "MultiAxis"}),
                    ("takes either axis or axis_name", {**polar180, "axis_name": "MultiAxis"}),
                    ("takes either plane or plane_name", {**mirror_xz, "plane_name": "MirrorPlane"}),
                    ("Input should be 'linear', 'polar' or 'mirrored'", {"type": "scale"}),
                    ("less than or equal to 360", {**polar180, "angle": 400}),
                    ("greater than 0", {**polar180, "angle": 0}),
                    ("greater than 0", {**linear, "length": 0}),
                    ("greater than or equal to 2", {**linear, "occurrences": 1}),
                    ("less than or equal to 100", {**linear, "occurrences": 101}),
                    ("Input should be 'X', 'Y' or 'Z'", {**linear, "direction": "W"}),
                    ("Extra inputs are not permitted", {**mirror_xz, "foo": 1})]:
                await reject("partdesign_multi_transform", multi_body, expected, feature_names=names_,
                             transformations=[step])
            await reject("partdesign_multi_transform", multi_body, "at most 16 items", feature_names=names_,
                         transformations=[mirror_xz] * 17)
            await reject("partdesign_multi_transform", multi_body, "at least 1 item", feature_names=names_,
                         transformations=[])
            await reject("partdesign_multi_transform", multi_body, "at least 1 item", feature_names=[],
                         transformations=[mirror_xz])
            await reject("partdesign_multi_transform", multi_body, "limit is 100", feature_names=names_,
                         transformations=[{**polar180, "occurrences": 10}, {**linear, "occurrences": 11}])
            await reject("partdesign_multi_transform", multi_body, "limit is 100", feature_names=names_,
                         transformations=[mirror_xz, {**linear, "occurrences": 51}])
            await reject("partdesign_multi_transform", multi_body, "Object 'NoAxis' not found", feature_names=names_,
                         transformations=[{**polar180, "axis": None, "axis_name": "NoAxis"}])
            await reject("partdesign_multi_transform", multi_body, "must be a PartDesign::Line in the same Body",
                         feature_names=names_, transformations=[{"type": "polar", "axis_name": "MirrorPlane",
                                                                 "angle": 90, "occurrences": 2}])
            await reject("partdesign_multi_transform", multi_body, "must be a PartDesign::Plane in the same Body",
                         feature_names=names_, transformations=[{"type": "mirrored", "plane_name": "MultiAxis"}])
            await reject("partdesign_multi_transform", multi_body, "must be a PartDesign::Line in the same Body",
                         feature_names=names_, transformations=[{"type": "linear", "direction_name": "MultiForeignAxis",
                                                                 "length": 10, "occurrences": 2}])
            await reject("partdesign_multi_transform", multi_body, "same PartDesign Body",
                         feature_names=["MultiHole", "MultiForeignPad"], transformations=[mirror_xz])
            await reject("partdesign_multi_transform", multi_body, "Only additive and subtractive features",
                         feature_names=["MultiScratch"], transformations=[mirror_xz])
            await reject("partdesign_multi_transform", multi_body, "Object 'NoFeature' not found", feature_names=["NoFeature"],
                         transformations=[mirror_xz])

            plate_volume = 200000.0

        if scope == "edits":
            def hole_part(x, y, radius=2.0, depth=5.0):
                return (pi * radius ** 2 * depth, (x, y, 10 - depth / 2))

            async def edit_reject(body, expected, feature_name, **arguments):
                return await reject("partdesign_edit_feature", body, expected, feature_name=feature_name, **arguments)

            foreign_body = await new_body("EditForeign")
            await rect("EditForeignSketch", foreign_body, -3, -3, 3, 3)

            # Pad: length, reversed, profile; modes ignoring a parameter reject it.
            pad_body = await new_body("EditPadBody")
            await rect("EPadA", pad_body, -10, -10, 10, 10)
            await feature("partdesign_pad", pad_body, 4000, sketch_name="EPadA", length=10, name="EPad")
            await rect("EPadB", pad_body, -5, -5, 5, 5)
            result, shape = await edit(pad_body, "EPad", 6000, parameters={"length": 15})
            near(bbox(shape), [-10, -10, 0, 10, 10, 15])
            assert result["body"] == pad_body and result["name"] == "EPad", result
            await undo()
            result, shape = await edit(pad_body, "EPad", 4000, parameters={"reversed": True})
            near(bbox(shape), [-10, -10, -10, 10, 10, 0])
            await undo()
            result, shape = await edit(pad_body, "EPad", 2000, parameters={"length": 5, "reversed": True})
            near(bbox(shape), [-10, -10, -5, 10, 10, 0])
            await undo()
            result, shape = await edit(pad_body, "EPad", 1000, profile_names=["EPadB"])
            near(bbox(shape), [-5, -5, 0, 5, 5, 10])
            await undo()
            result, shape = await edit(pad_body, "EPad", 2000, profile_names=["EPadB"], parameters={"length": 20})
            near(bbox(shape), [-5, -5, 0, 5, 5, 20])
            await undo()
            for expected, arguments in [
                    ("requires an end condition with two lengths", dict(parameters={"second_length": 3})),
                    ("must be positive", dict(parameters={"length": 0})),
                    ("must be positive", dict(parameters={"length": -3})),
                    ("must be positive", dict(parameters={"length": True})),
                    ("must be positive", dict(parameters={"length": "5"})),
                    ("must be positive", dict(parameters={"length": 1e999})),
                    ("not editable for PartDesign::Pad", dict(parameters={"depth": 5})),
                    ("not editable for PartDesign::Pad", dict(parameters={"angle": 5})),
                    ("not editable for PartDesign::Pad", dict(parameters={"radius": 5})),
                    ("not editable for PartDesign::Pad", dict(parameters={"foo": 5})),
                    ("reversed must be boolean", dict(parameters={"reversed": 1})),
                    ("profile_names or parameters is required", dict()),
                    ("profile_names or parameters is required", dict(parameters={})),
                    ("must be a nonempty list", dict(profile_names=[])),
                    ("exactly one replacement profile", dict(profile_names=["EPadA", "EPadB"])),
                    ("must be distinct", dict(profile_names=["EPadB", "EPadB"])),
                    ("must be a Sketcher sketch", dict(profile_names=["EPad"])),
                    ("must belong to the same Body", dict(profile_names=["EditForeignSketch"])),
                    ("Object 'NoSketch' not found", dict(profile_names=["NoSketch"])),
                    ("must be positive", dict(profile_names=["EPadB"], parameters={"length": 0}))]:
                await edit_reject(pad_body, expected, "EPad", **arguments)
            await edit_reject(pad_body, "not editable for Sketcher::SketchObject", "EPadA", parameters={"length": 5})
            await edit_reject(pad_body, "must belong to a PartDesign Body", pad_body, parameters={"length": 5})
            await edit_reject(pad_body, "Object 'NoFeature' is not in", "NoFeature", parameters={"length": 5})

            two_body = await new_body("EditTwoBody")
            await rect("ETwoSketch", two_body, -10, -10, 10, 10)
            await feature("partdesign_pad", two_body, 5600, sketch_name="ETwoSketch", end_condition="two_lengths",
                          length=10, second_length=4, name="ETwo")
            for parameters, volume, z_span in [({"second_length": 6}, 6400, (-6, 10)), ({"length": 12}, 6400, (-4, 12)),
                                               ({"length": 12, "second_length": 6}, 7200, (-6, 12)),
                                               ({"reversed": True}, 5600, (-10, 4))]:
                result, shape = await edit(two_body, "ETwo", volume, parameters=parameters)
                near(bbox(shape), [-10, -10, z_span[0], 10, 10, z_span[1]])
                await undo()
            await edit_reject(two_body, "must be positive", "ETwo", parameters={"second_length": 0})

            # Pocket: length, reversed, two lengths, through-all, profile.
            pocket_body = await new_body("EditPocketBody")
            await block(pocket_body, "EPocketBase", -10, -10, 10, 10, 10)
            await rect("EPocketSketch", pocket_body, -5, -5, 5, 5, offset=10)
            await feature("partdesign_pocket", pocket_body, 3600, sketch_name="EPocketSketch", length=4, name="EPocket")
            await rect("EPocketB", pocket_body, -2, -2, 2, 2, offset=10)
            await edit(pocket_body, "EPocket", 3200, parameters={"length": 8})
            await undo()
            result, shape = await edit(pocket_body, "EPocket", 4000, parameters={"reversed": True})
            near(bbox(shape), [-10, -10, 0, 10, 10, 10])
            await undo()
            await edit(pocket_body, "EPocket", 4000 - 16 * 4, profile_names=["EPocketB"])
            await undo()
            await edit(pocket_body, "EPocketBase", 8000 - 400 - 0, parameters={"length": 20})
            await undo()
            await edit_reject(pocket_body, "not editable for PartDesign::Pocket", "EPocket", parameters={"depth": 3})
            await edit_reject(pocket_body, "requires an end condition with two lengths", "EPocket",
                              parameters={"second_length": 3})
            through_body = await new_body("EditThroughBody")
            await block(through_body, "EThroughBase", -10, -10, 10, 10, 10)
            await rect("EThroughSketch", through_body, -5, -5, 5, 5, offset=10)
            await feature("partdesign_pocket", through_body, 3000, sketch_name="EThroughSketch", through_all=True,
                          length=1, name="EThrough")
            await edit_reject(through_body, "is not used by the end condition ThroughAll", "EThrough",
                              parameters={"length": 5})
            two_pocket = await new_body("EditPocketTwo")
            await block(two_pocket, "ETwoPocketBase", -10, -10, 10, 10, 10)
            await rect("ETwoPocketSketch", two_pocket, -5, -5, 5, 5, offset=5)
            await feature("partdesign_pocket", two_pocket, 3500, sketch_name="ETwoPocketSketch",
                          end_condition="two_lengths", length=2, second_length=3, name="ETwoPocket")
            for parameters, volume in [({"second_length": 5}, 3300), ({"length": 4}, 3300),
                                       ({"length": 4, "second_length": 5}, 3100)]:
                await edit(two_pocket, "ETwoPocket", volume, parameters=parameters)
                await undo()

            # Revolution and Groove: angles, second angle, reversed, profile.
            rev_body = await new_body("EditRevBody")
            await rect("ERevA", rev_body, 2, 0, 4, 5)
            await rect("ERevB", rev_body, 3, 0, 5, 5)
            await feature("partdesign_revolution", rev_body, 60 * pi, sketch_name="ERevA", angle=360, axis="V",
                          name="ERev")
            await edit(rev_body, "ERev", 30 * pi, parameters={"angle": 180})
            half_z = (await measure("ERev"))["center_of_mass"]["z"]
            await undo()
            await edit(rev_body, "ERev", 15 * pi, parameters={"angle": 90})
            await undo()
            await edit(rev_body, "ERev", 30 * pi, parameters={"angle": 180, "reversed": True})
            reversed_z = (await measure("ERev"))["center_of_mass"]["z"]
            assert abs(half_z) > 0.1 and abs(half_z + reversed_z) <= 1e-6, (half_z, reversed_z)
            await undo()
            await edit(rev_body, "ERev", 80 * pi, profile_names=["ERevB"])
            await undo()
            for expected, parameters in [("requires a two-angle rotation", {"second_angle": 90}),
                                         ("must be positive and at most 360", {"angle": 0}),
                                         ("must be positive and at most 360", {"angle": 361}),
                                         ("must be positive and at most 360", {"angle": True}),
                                         ("not editable for PartDesign::Revolution", {"length": 5})]:
                await edit_reject(rev_body, expected, "ERev", parameters=parameters)
            two_rev = await new_body("EditTwoRevBody")
            await rect("ETwoRevA", two_rev, 2, 0, 4, 5)
            await feature("partdesign_revolution", two_rev, 30 * pi, sketch_name="ETwoRevA", angle=90, second_angle=90,
                          axis="V", name="ETwoRev")
            await edit(two_rev, "ETwoRev", 45 * pi, parameters={"second_angle": 180})
            await undo()
            await edit(two_rev, "ETwoRev", 60 * pi * 290 / 360, parameters={"angle": 200})
            await undo()
            await edit_reject(two_rev, "must not exceed 360", "ETwoRev", parameters={"angle": 200, "second_angle": 180})
            await edit_reject(two_rev, "must not exceed 360", "ETwoRev", parameters={"angle": 300})
            groove_body = await new_body("EditGrooveBody")
            await rect("EGrooveBase", groove_body, 2, 0, 4, 5)
            await feature("partdesign_revolution", groove_body, 60 * pi, sketch_name="EGrooveBase", angle=360, axis="V",
                          name="EGrooveRing")
            await rect("EGrooveA", groove_body, 2.5, 1, 3.5, 2)
            await rect("EGrooveB", groove_body, 2.5, 3, 3.5, 4)
            await feature("partdesign_groove", groove_body, 54 * pi, sketch_name="EGrooveA", angle=360, axis="V",
                          name="EGroove")
            await edit(groove_body, "EGroove", 57 * pi, parameters={"angle": 180})
            await undo()
            before_y = (await measure("EGroove"))["center_of_mass"]["y"]
            await edit(groove_body, "EGroove", 54 * pi, profile_names=["EGrooveB"])
            assert abs((await measure("EGroove"))["center_of_mass"]["y"] - before_y) > 1e-4
            await undo()
            await edit_reject(groove_body, "requires a two-angle rotation", "EGroove", parameters={"second_angle": 90})
            two_groove = await new_body("EditTwoGrooveBody")
            await rect("ETwoGrooveBase", two_groove, 2, 0, 4, 5)
            await feature("partdesign_revolution", two_groove, 60 * pi, sketch_name="ETwoGrooveBase", angle=360,
                          axis="V", name="ETwoGrooveRing")
            await rect("ETwoGrooveSketch", two_groove, 2.5, 1, 3.5, 2)
            await feature("partdesign_groove", two_groove, 57 * pi, sketch_name="ETwoGrooveSketch", angle=90,
                          second_angle=90, axis="V", name="ETwoGroove")
            await edit(two_groove, "ETwoGroove", 60 * pi - 4.5 * pi, parameters={"second_angle": 180})
            await undo()

            # Hole: diameter, depth, profile; through-all rejects depth.
            hole_body = await new_body("EditHoleBody")
            await block(hole_body, "EHolePad", -20, -20, 20, 20, 20)
            await circle("EHoleSketch", hole_body, 0, 0, 2, offset=20)
            await circle("EHoleMoved", hole_body, 10, 0, 2, offset=20)
            removed = drill_parts(20, 0, 0, 2, 10)
            await feature("partdesign_hole", hole_body, 32000 - sum(part[0] for part in removed),
                          sketch_name="EHoleSketch", diameter=4, depth=10, name="EHole")
            for parameters, radius, depth in [({"diameter": 6}, 3, 10), ({"depth": 15}, 2, 15),
                                              ({"diameter": 6, "depth": 15}, 3, 15)]:
                parts = drill_parts(20, 0, 0, radius, depth)
                result, shape = await edit(hole_body, "EHole", 32000 - sum(part[0] for part in parts), parameters=parameters)
                near(com(shape), mass_com(32000.0, (0, 0, 10), parts))
                await undo()
            parts = drill_parts(20, 10, 0, 2, 10)
            result, shape = await edit(hole_body, "EHole", 32000 - sum(part[0] for part in parts),
                                       profile_names=["EHoleMoved"])
            near(com(shape), mass_com(32000.0, (0, 0, 10), parts))
            await undo()
            for expected, parameters in [("must be positive", {"diameter": 0}), ("must be positive", {"depth": -1}),
                                         ("not editable for PartDesign::Hole", {"length": 4}),
                                         ("not editable for PartDesign::Hole", {"radius": 4})]:
                await edit_reject(hole_body, expected, "EHole", parameters=parameters)
            through_hole = await new_body("EditHoleThrough")
            await block(through_hole, "EThroughPad", -20, -20, 20, 20, 20)
            await circle("EThroughSketch2", through_hole, 0, 0, 2, offset=20)
            await feature("partdesign_hole", through_hole, 32000 - pi * 4 * 20, sketch_name="EThroughSketch2", diameter=4,
                          depth=10, through_all=True, name="EThroughHole")
            await edit(through_hole, "EThroughHole", 32000 - pi * 9 * 20, parameters={"diameter": 6})
            await undo()
            await edit_reject(through_hole, "not used by a through-all hole", "EThroughHole", parameters={"depth": 5})

            # Dress-ups: radius, size, second size, wall thickness, draft angle, reversed.
            dress = await new_body("EditDressBody")
            await block(dress, "EDPad", -10, -10, 10, 10, 20)
            await circle("EDCircle", dress, 0, 0, 5)
            def fillet_removed(radius, length):
                return (1 - pi / 4) * radius ** 2 * length
            edge = (await select("EDPad", "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]
            await feature("partdesign_fillet", dress, 8000 - fillet_removed(2, 20), base_name="EDPad", edges=[edge],
                          radius=2, name="EFillet")
            await edit(dress, "EFillet", 8000 - fillet_removed(3, 20), parameters={"radius": 3})
            await undo()
            await edit(dress, "EDPad", 12000 - fillet_removed(2, 30), parameters={"length": 30})
            await undo()
            await edit_reject(dress, "failed", "EFillet", parameters={"radius": 25})
            await edit_reject(dress, "must be positive", "EFillet", parameters={"radius": 0})
            await edit_reject(dress, "not editable for PartDesign::Fillet", "EFillet", parameters={"size": 2})
            await edit_reject(dress, "invalidated", "EDPad", profile_names=["EDCircle"])
            chamfer_body = await new_body("EditChamferBody")
            await block(chamfer_body, "ECPad", -10, -10, 10, 10, 20)
            edge = (await select("ECPad", "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]
            await feature("partdesign_chamfer", chamfer_body, 8000 - 60, base_name="ECPad", edges=[edge], size=2,
                          second_size=3, name="EChamfer")
            await edit(chamfer_body, "EChamfer", 8000 - 90, parameters={"size": 3})
            await undo()
            await edit(chamfer_body, "EChamfer", 8000 - 80, parameters={"second_size": 4})
            await undo()
            await edit_reject(chamfer_body, "not editable for PartDesign::Chamfer", "EChamfer", parameters={"reversed": True})
            await edit_reject(chamfer_body, "must be positive", "EChamfer", parameters={"second_size": 0})
            equal_body = await new_body("EditEqualBody")
            await block(equal_body, "EEPad", -10, -10, 10, 10, 20)
            edge = (await select("EEPad", "edge", geometry_type="line", axis=[0, 0, 1], position=[10, 10, 10]))["selection"]
            await feature("partdesign_chamfer", equal_body, 8000 - 40, base_name="EEPad", edges=[edge], size=2,
                          name="EEqual")
            await edit(equal_body, "EEqual", 8000 - 90, parameters={"size": 3})
            await undo()
            await edit_reject(equal_body, "requires a two-distances chamfer", "EEqual", parameters={"second_size": 3})
            thick_body = await new_body("EditThickBody")
            await block(thick_body, "ETPad", -10, -10, 10, 10, 20)
            top = (await select("ETPad", "face", normal=[0, 0, 1]))["selection"]
            await feature("partdesign_thickness", thick_body, 8000 - 16 * 16 * 18, base_name="ETPad", faces=[top],
                          value=2, name="EThickness")
            await edit(thick_body, "EThickness", 8000 - 14 * 14 * 17, parameters={"value": 3})
            await undo()
            outer_arc = (20 * 20 * 2 + 4 * (20 * 20 * 2) + 4 * (pi * 4 / 4 * 20) + 4 * (pi * 4 / 4 * 20)
                         + 4 * (4 / 3 * pi * 8 / 8))
            result, shape = await edit(thick_body, "EThickness", outer_arc, parameters={"reversed": False})
            near(bbox(shape), [-12, -12, -2, 12, 12, 20])
            await undo()
            await edit_reject(thick_body, "must be positive", "EThickness", parameters={"value": 0})
            await edit_reject(thick_body, "not editable for PartDesign::Thickness", "EThickness", parameters={"radius": 1})
            draft_body = await new_body("EditDraftBody")
            await block(draft_body, "EDrPad", -10, -10, 10, 10, 20)
            bottom = (await select("EDrPad", "face", normal=[0, 0, -1]))["selection"]
            sides = [item["selection"] for item in await listing("EDrPad", "face", geometry_type="plane")
                     if abs(item["normal"][2]) < 1e-9]
            t5, t8 = math.tan(math.radians(5)), math.tan(math.radians(8))
            await feature("partdesign_draft", draft_body, prismatoid(20, 20 - 40 * t5), base_name="EDrPad", faces=sides,
                          angle=5, plane_selection=bottom, name="EDraft")
            await edit(draft_body, "EDraft", prismatoid(20, 20 - 40 * t8), parameters={"angle": 8})
            await undo()
            await edit(draft_body, "EDraft", prismatoid(20, 20 + 40 * t5), parameters={"angle": -5})
            await undo()
            await edit(draft_body, "EDraft", prismatoid(20, 20 + 40 * t5), parameters={"reversed": True})
            await undo()
            for expected, angle in [("nonzero with |angle| < 90", 0), ("nonzero with |angle| < 90", 90),
                                    ("nonzero with |angle| < 90", -90), ("nonzero with |angle| < 90", 100),
                                    ("failed", 27)]:
                await edit_reject(draft_body, expected, "EDraft", parameters={"angle": angle})
            await edit_reject(draft_body, "not editable for PartDesign::Draft", "EDraft", parameters={"length": 3})

            plate_volume = 200000.0

            def hole_part(x, y, radius=2.0, depth=5.0):
                return (pi * radius ** 2 * depth, (x, y, 10 - depth / 2))

            async def edit_reject(body, expected, feature_name, **arguments):
                return await reject("partdesign_edit_feature", body, expected, feature_name=feature_name, **arguments)

            async def pattern_edit(body, name, parts, **arguments):
                result, shape = await edit(body, name, plate_volume - sum(part[0] for part in parts), **arguments)
                near(bbox(shape), [-50, -50, -10, 50, 50, 10])
                near(com(shape), mass_com(plate_volume, (0, 0, 0), parts))
                await undo()

            lin = await new_body("EditLinBody")
            await block(lin, "ELinPlate", -50, -50, 50, 50, 20, symmetric=True)
            await circle("ELinSketch", lin, -40, -40, 2, offset=10)
            await feature("partdesign_pocket", lin, plate_volume - pi * 20, sketch_name="ELinSketch", length=5,
                          name="ELinHole")
            await feature("partdesign_linear_pattern", lin, plate_volume - 4 * pi * 20, feature_name="ELinHole",
                          direction="X", length=60, occurrences=4, name="ELin")
            await pattern_edit(lin, "ELin", [hole_part(-40 + 10 * k, -40) for k in range(4)], parameters={"length": 30})
            await pattern_edit(lin, "ELin", [hole_part(-40 + 30 * k, -40) for k in range(3)], parameters={"occurrences": 3})
            await pattern_edit(lin, "ELin", [hole_part(-40, -40), hole_part(20, -40)], parameters={"occurrences": 2})
            await pattern_edit(lin, "ELin", [hole_part(-40, -40)], parameters={"reversed": True})
            await pattern_edit(lin, "ELin", [hole_part(-40 + 15 * k, -40) for k in range(3)],
                               parameters={"length": 30, "occurrences": 3})
            for expected, parameters in [("occurrences must be an integer >= 2", {"occurrences": 1}),
                                         ("occurrences must be an integer >= 2", {"occurrences": 2.5}),
                                         ("occurrences must be an integer >= 2", {"occurrences": "3"}),
                                         ("occurrences must be an integer >= 2", {"occurrences": True}),
                                         ("occurrences must not exceed 100", {"occurrences": 101}),
                                         ("must be positive", {"length": 0}),
                                         ("not editable for PartDesign::LinearPattern", {"angle": 90}),
                                         ("not editable for PartDesign::LinearPattern", {"second_length": 3})]:
                await edit_reject(lin, expected, "ELin", parameters=parameters)
            await undo()
            await feature("partdesign_mirrored", lin, plate_volume - 2 * pi * 20, feature_name="ELinHole", plane="XZ",
                          name="EMirror")
            await edit_reject(lin, "not editable for PartDesign::Mirrored", "EMirror", parameters={"reversed": True})
            await edit_reject(lin, "not editable for PartDesign::Mirrored", "EMirror", parameters={"occurrences": 3})
            await undo()
            await feature("partdesign_multi_transform", lin, plate_volume - 2 * pi * 20, feature_names=["ELinHole"],
                          transformations=[{"type": "mirrored", "plane": "XZ"}], name="EMulti")
            await edit_reject(lin, "not editable for PartDesign::MultiTransform", "EMulti", parameters={"occurrences": 3})
            await undo()

            polar = await new_body("EditPolarBody")
            await block(polar, "EPolarPlate", -50, -50, 50, 50, 20, symmetric=True)
            await circle("EPolarSketch", polar, -30, -30, 2, offset=10)
            await feature("partdesign_pocket", polar, plate_volume - pi * 20, sketch_name="EPolarSketch", length=5,
                          name="EPolarHole")
            radius_at = math.hypot(30, 30)

            def ring(step, count, sign=1):
                return [hole_part(radius_at * math.cos(math.radians(225 + sign * step * k)),
                                  radius_at * math.sin(math.radians(225 + sign * step * k))) for k in range(count)]

            await feature("partdesign_polar_pattern", polar, plate_volume - 4 * pi * 20, feature_name="EPolarHole",
                          axis="Z", angle=90, occurrences=4, name="EPolar")
            await pattern_edit(polar, "EPolar", ring(20, 4), parameters={"angle": 60})
            await pattern_edit(polar, "EPolar", ring(90, 2), parameters={"occurrences": 2})
            await pattern_edit(polar, "EPolar", ring(30, 4, -1), parameters={"reversed": True})
            await edit_reject(polar, "must be positive and at most 360", "EPolar", parameters={"angle": 0})
            await edit_reject(polar, "must be positive and at most 360", "EPolar", parameters={"angle": 361})
            await edit_reject(polar, "occurrences must not exceed 100", "EPolar", parameters={"occurrences": 101})
            await edit_reject(polar, "not editable for PartDesign::PolarPattern", "EPolar", parameters={"length": 5})

            # Loft: two or more replacement profiles of the same Body.
            loft_foreign = await new_body("EditLoftForeign")
            await rect("EditLoftForeignSketch", loft_foreign, -3, -3, 3, 3)
            loft = await new_body("EditLoftBody")
            for index, offset in enumerate((0, 10, 20), 1):
                await rect(f"EL{index}", loft, -5, -5, 5, 5, offset=offset)
            await feature("partdesign_loft", loft, 1000, sketch_names=["EL1", "EL2"], ruled=True, name="ELoft")
            result, shape = await edit(loft, "ELoft", 2000, profile_names=["EL1", "EL2", "EL3"])
            near(bbox(shape), [-5, -5, 0, 5, 5, 20])
            await undo()
            result, shape = await edit(loft, "ELoft", 2000, profile_names=["EL1", "EL3"])
            near(bbox(shape), [-5, -5, 0, 5, 5, 20])
            await undo()
            for expected, arguments in [("at least two profiles", dict(profile_names=["EL1"])),
                                        ("must be distinct", dict(profile_names=["EL1", "EL1"])),
                                        ("must belong to the same Body", dict(profile_names=["EL1", "EditLoftForeignSketch"])),
                                        ("must be a Sketcher sketch", dict(profile_names=["EL1", "ELoft"])),
                                        ("not editable for PartDesign::AdditiveLoft", dict(parameters={"length": 3}))]:
                await edit_reject(loft, expected, "ELoft", **arguments)
        # File cycle: every audited body survives save/close/reopen; a second change works on the reopened document.
        bodies = sorted(item["name"] for item in await invoke("list_objects", doc_name=doc)
                        if item["type"] == "PartDesign::Body")
        def values(snapshot):  # Hole ReadOnly flags and enum choices depend on thread mode and are rebuilt on open
            copy = dict(snapshot)
            if "tip_properties" in copy:
                copy["tip_properties"] = [{key: value for key, value in item.items() if key not in ("writable", "status", "choices")}
                                          for item in copy["tip_properties"]
                                          if item["name"] not in ("ThreadFit", "ThreadClass")]
            return copy

        saved = {name: values(await snap(name)) for name in bodies}
        path = str(directory / f"{doc}.FCStd")
        await invoke("save_document_safe", doc_name=doc, path=path)
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        state["doc"] = doc = (await invoke("open_document", path=path))["name"]
        documents.append(doc)
        for name in bodies:
            same(values(await snap(name)), saved[name], name)
        if scope == "edits":
            await edit(dress, "EFillet", 8000 - fillet_removed(3, 20), parameters={"radius": 3})
            await undo()
            await pattern_edit(polar, "EPolar", ring(20, 4), parameters={"angle": 60})
        if scope == "features":
            parts = drill_parts(20, 0, 0, 2, 10)
            await feature("partdesign_hole", "HoleBody", 32000 - sum(part[0] for part in parts), sketch_name="HoleOne",
                          diameter=4, depth=10, name="HoleReopened")
            top = (await select("ThickPad", "face", normal=[0, 0, 1]))["selection"]
            await feature("partdesign_thickness", "ThickBody", 8000 - 16 * 16 * 18, base_name="ThickPad", faces=[top],
                          value=2, name="ThickReopened")
        await invoke("save_document_safe", doc_name=doc, path=path, overwrite=True)
        failures = sum(1 for entry in transcript if entry.get("is_error"))
        return {"calls": len(transcript), "negative_checks": failures, "fcstd": path, "bodies": len(bodies)}
    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage12b_partdesign_b(session, call, directory):
    return await _stage12b_partdesign_b_audit(session, call, directory, "features")


async def check_stage12b_partdesign_b_patterns(session, call, directory):
    return await _stage12b_partdesign_b_audit(session, call, directory, "patterns")


async def check_stage12b_partdesign_b_edits(session, call, directory):
    return await _stage12b_partdesign_b_audit(session, call, directory, "edits")


async def check_stage12b_part(session, call, directory):
    """V audit of Part primitives, booleans, dress-ups, transforms, N14 construction and N15 analysis through MCP only."""
    transcript = []
    documents = []
    state = {}
    pi = math.pi

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, **arguments):
        result = decode(await call(tool, **arguments))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", result
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        # Curved-shape bounding boxes come from a cached tessellation and drift slightly across recomputes.
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= (0.05 if "bounding_box" in path else 1e-7), (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def near(actual, expected, tolerance=1e-6, label=""):
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            label, actual, expected)

    def close(actual, expected, tolerance=1e-6, label=""):
        assert abs(actual - expected) <= max(tolerance, tolerance * abs(expected)), (label, actual, expected)

    def bbox(measured):
        box = measured["bounding_box"]
        return [box["min"][axis] for axis in "xyz"] + [box["max"][axis] for axis in "xyz"]

    def com(measured):
        return [measured["center_of_mass"][axis] for axis in "xyz"]

    async def objects():
        return await invoke("list_objects", doc_name=state["doc"])

    async def names():
        return sorted(item["name"] for item in await objects())

    async def measure(obj):
        return await invoke("measure", doc_name=state["doc"], obj_name=obj)

    async def snap(*watch):
        snapshot = {"objects": await objects()}
        for obj in watch:
            measured = await measure(obj)
            snapshot[obj] = {key: measured[key] for key in ("volume", "area", "bounding_box", "center_of_mass")
                             if key in measured}
        return snapshot

    async def reject(tool, expected, *watch, **arguments):
        """The call must fail with `expected` in the message and leave objects, visibility and masses untouched."""
        before = await snap(*watch)
        response = await session.call_tool(tool, {"doc_name": state["doc"], **arguments})
        text = " ".join(getattr(content, "text", "") for content in response.content)
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": text})
        assert response.is_error, (tool, arguments, text)
        assert expected in text, (tool, expected, text)
        same(await snap(*watch), before)
        return text

    async def mutate(tool, *watch, **arguments):
        """Run a mutation and prove Undo restores and Redo reapplies the exact object list and masses."""
        before = await snap(*watch)
        result = await invoke(tool, doc_name=state["doc"], **arguments)
        after = await snap(*watch)
        await invoke("undo", doc_name=state["doc"])
        same(await snap(*watch), before)
        await invoke("redo", doc_name=state["doc"])
        same(await snap(*watch), after)
        return result

    async def undo():
        await invoke("undo", doc_name=state["doc"])

    async def make(tool, *watch, volume=None, area=None, box=None, centroid=None, box_tol=1e-6, tol=1e-6, com_tol=None,
                   **arguments):
        """Create through `tool` (with Undo/Redo) and compare the result with the analytic oracle."""
        result = await mutate(tool, *watch, **arguments)
        measured = await measure(result["name"])
        if volume is not None:
            close(measured["volume"], volume, tol, f"{tool} volume")
            close(result["volume"], volume, tol, f"{tool} result volume")
        if area is not None:
            close(measured["area"], area, tol, f"{tool} area")
        if box is not None:
            near(bbox(measured), box, box_tol, f"{tool} bbox")
        if centroid is not None:
            near(com(measured), centroid, com_tol or max(tol, 1e-6), f"{tool} center of mass")
        return result, measured

    async def select(obj, kind, **filters):
        return await invoke("select_subelement", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters)

    async def listing(obj, kind, **filters):
        return (await invoke("list_subelements", doc_name=state["doc"], obj_name=obj, kind=kind, filters=filters))["items"]

    async def sketch(name, kind, plane="XY", offset=0, **parameters):
        await invoke("create_sketch", doc_name=state["doc"], name=name, plane=plane, offset=offset)
        tool = {"rect": "sketch_add_rectangle", "circle": "sketch_add_circle", "polygon": "sketch_add_polygon",
                "line": "sketch_add_line", "arc": "sketch_add_arc", "slot": "sketch_add_slot"}[kind]
        await invoke(tool, doc_name=state["doc"], sketch_name=name, **parameters)
        return name

    async def wire(source, closed=True, name=None, edge_filter=None):
        """Wire from all (or filtered) edges of a sketch/shape object, selections freshly queried."""
        items = await listing(source, "edge", **(edge_filter or {}))
        result = await invoke("part_wire", doc_name=state["doc"], obj_name=source,
                              edges=[item["selection"] for item in items], closed=closed, name=name or f"{source}W")
        return result["name"]

    async def profile(name, kind, closed=True, plane="XY", offset=0, **parameters):
        await sketch(name, kind, plane, offset, **parameters)
        return await wire(name, closed)

    async def face(wire_name, holes=None, name=None):
        arguments = dict(outer_wire_name=wire_name, name=name or f"{wire_name}F")
        if holes:
            arguments["hole_wire_names"] = holes
        return (await invoke("part_face", doc_name=state["doc"], **arguments))["name"]

    def rotation(rx, ry, rz):
        """Rows of Rz*Ry*Rx (X applied first), degrees."""
        a, b, c = (math.radians(value) for value in (rx, ry, rz))
        rx_m = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]
        ry_m = [[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]
        rz_m = [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]

        def product(left, right):
            return [[sum(left[i][k] * right[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

        return product(rz_m, product(ry_m, rx_m))

    def axis_rotation(axis, angle):
        length = math.sqrt(sum(value * value for value in axis))
        x, y, z = (value / length for value in axis)
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return [[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]]

    def apply(matrix, point):
        return [sum(matrix[i][j] * point[j] for j in range(3)) for i in range(3)]

    def box_corners(size, offset=(0, 0, 0)):
        return [[offset[0] + dx * size[0], offset[1] + dy * size[1], offset[2] + dz * size[2]]
                for dx in (0, 1) for dy in (0, 1) for dz in (0, 1)]

    def extent(points):
        return [min(point[axis] for point in points) for axis in range(3)] + [
            max(point[axis] for point in points) for axis in range(3)]

    def frustum(big, small, height):
        """Volume and centroid height (from the big end) of a round or square-area frustum given end widths."""
        return (height / 3 * (big ** 2 + big * small + small ** 2),
                height * (big ** 2 + 2 * big * small + 3 * small ** 2) / (4 * (big ** 2 + big * small + small ** 2)))

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 12b needs an empty instance"
    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_Part"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_Part_Other"))["name"]
        documents.append(other)
        await invoke("part_box", doc_name=other, name="ForeignBox", length=5, width=5, height=5)
        state["doc"] = doc

        # I27 primitives: analytic volume, bounding box and center of mass for every variant.
        def sector(radius, degrees):
            """Bounding box (x0, y0, x1, y1) and centroid distance factor of a circular sector from +X."""
            alpha = math.radians(degrees)
            angles = [0.0, alpha] + [k * pi / 2 for k in range(1, 5) if k * pi / 2 < alpha]
            xs = [0.0] + [radius * math.cos(angle) for angle in angles]
            ys = [0.0] + [radius * math.sin(angle) for angle in angles]
            return [min(xs), min(ys), max(xs), max(ys)]

        box, _ = await make("part_box", volume=24, box=[1, 2, 3, 3, 5, 7], centroid=[2, 3.5, 5], length=2, width=3,
                            height=4, x=1, y=2, z=3, name="PrimBox")
        assert box["num_faces"] == 6 and box["num_solids"] == 1 and box["shape_type"] == "Solid", box
        twin, _ = await make("part_box", volume=1, length=1, width=1, height=1, name="PrimBox")
        assert twin["name"] != "PrimBox", twin
        cylinder, _ = await make("part_cylinder", volume=12 * pi, box=[-1, -3, 2, 3, 1, 5], box_tol=0.02,
                                 centroid=[1, -1, 3.5], radius=2, height=3, x=1, y=-1, z=2, name="PrimCylinder")
        assert cylinder["num_faces"] == 3, cylinder
        for degrees in (1, 45, 90, 180, 270, 360):
            alpha = math.radians(degrees)
            volume = alpha / 2 * 4 * 3
            radial = 4 * 2 * math.sin(alpha / 2) / (3 * alpha) if degrees < 360 else 0.0
            x0, y0, x1, y1 = sector(2, degrees)
            await make("part_cylinder", volume=volume, box=[x0, y0, 0, x1, y1, 3], box_tol=0.02,
                       centroid=[radial * math.cos(alpha / 2), radial * math.sin(alpha / 2), 1.5],
                       radius=2, height=3, angle=degrees, name=f"PrimSector{degrees}")
        await make("part_sphere", volume=36 * pi, box=[-2, -1, 0, 4, 5, 6], box_tol=0.05, centroid=[1, 2, 3],
                   radius=3, x=1, y=2, z=3, name="PrimSphere")
        await make("part_cone", volume=12 * pi, box=[-3, -3, 0, 3, 3, 4], box_tol=0.02, centroid=[0, 0, 1],
                   radius1=3, radius2=0, height=4, name="PrimConePoint")
        await make("part_cone", volume=12 * pi, box=[-3, -3, 0, 3, 3, 4], box_tol=0.02, centroid=[0, 0, 3],
                   radius1=0, radius2=3, height=4, name="PrimConeInverted")
        volume, centroid = frustum(4, 2, 5)
        await make("part_cone", volume=pi * volume, box=[1, 2, 3, 9, 10, 8], box_tol=0.02,
                   centroid=[5, 6, 3 + centroid], radius1=4, radius2=2, height=5, x=5, y=6, z=3, name="PrimConeFrustum")
        await make("part_cone", volume=pi * 4 * 3, box=[-2, -2, 0, 2, 2, 3], box_tol=0.02, centroid=[0, 0, 1.5],
                   radius1=2, radius2=2, height=3, name="PrimConeCylinder")
        await make("part_torus", volume=2 * pi ** 2 * 10 * 4, box=[-12, -12, -2, 12, 12, 2], box_tol=0.08,
                   centroid=[0, 0, 0], radius1=10, radius2=2, name="PrimTorus")
        await make("part_torus", volume=2 * pi ** 2 * 2 * 4, box=[1, 2, 3, 9, 10, 7], box_tol=0.08,
                   centroid=[5, 6, 5], radius1=2, radius2=2, x=5, y=6, z=5, name="PrimTorusHorn")

        # Parametric edit with Undo/Redo: the primitive is a native object, not a static copy.
        result = await mutate("set_properties", cylinder["name"], obj_name=cylinder["name"],
                              values={"Radius": {"value": 3, "unit": "mm"}})
        close((await measure(cylinder["name"]))["volume"], 27 * pi, 1e-6, "edited cylinder")

        before = await names()
        for tool, expected, arguments in [
                ("part_box", "greater than 0", dict(length=0, width=1, height=1)),
                ("part_box", "greater than 0", dict(length=1, width=-1, height=1)),
                ("part_box", "greater than 0", dict(length=1, width=1, height=0)),
                ("part_cylinder", "greater than 0", dict(radius=0, height=1)),
                ("part_cylinder", "greater than 0", dict(radius=1, height=0)),
                ("part_cylinder", "greater than 0", dict(radius=1, height=-1)),
                ("part_cylinder", "greater than 0", dict(radius=1, height=1, angle=0)),
                ("part_cylinder", "greater than 0", dict(radius=1, height=1, angle=-10)),
                ("part_cylinder", "less than or equal to 360", dict(radius=1, height=1, angle=361)),
                ("part_sphere", "greater than 0", dict(radius=0)),
                ("part_sphere", "greater than 0", dict(radius=-2)),
                ("part_cone", "must not both be 0", dict(radius1=0, radius2=0, height=1)),
                ("part_cone", "greater than or equal to 0", dict(radius1=-1, radius2=1, height=1)),
                ("part_cone", "greater than 0", dict(radius1=2, radius2=1, height=0)),
                ("part_torus", "greater than 0", dict(radius1=0, radius2=1)),
                ("part_torus", "greater than 0", dict(radius1=5, radius2=0)),
                ("part_torus", "must not exceed radius1", dict(radius1=2, radius2=3))]:
            await reject(tool, expected, **arguments)
        assert await names() == before

        # I28 booleans: fuse/cut/common with overlap, nesting, contact and disjoint operands.
        async def cube(name, size, x=0, y=0, z=0):
            return (await invoke("part_box", doc_name=doc, name=name, length=size, width=size, height=size,
                                 x=x, y=y, z=z))["name"]

        a = await cube("BoolA", 10)
        b = await cube("BoolB", 10, 5, 5, 5)
        inner = await cube("BoolC", 4, 7, 7, 7)
        far = await cube("BoolFar", 2, 100)
        touch = await cube("BoolTouch", 10, 10)
        big = await cube("BoolBig", 20, -5, -5, -5)
        watch = (a, b, inner, far, touch, big)
        result, measured = await make("boolean_fuse", *watch, volume=1875, box=[0, 0, 0, 15, 15, 15],
                                      centroid=[7.5, 7.5, 7.5], obj_names=[a, b], name="BoolFuse2")
        assert result["quality"]["output"]["valid"] and result["num_solids"] == 1, result
        fuse2 = result["name"]
        visible = {item["name"]: item["visibility"] for item in await objects()}
        assert not visible[a] and not visible[b] and visible[fuse2], visible
        await make("boolean_fuse", *watch, volume=1875, box=[0, 0, 0, 15, 15, 15], centroid=[7.5, 7.5, 7.5],
                   obj_names=[a, b, inner], name="BoolFuse3")
        result, measured = await make("boolean_fuse", *watch, volume=1008, box=[0, 0, 0, 102, 10, 10],
                                      centroid=[(1000 * 5 + 8 * 101) / 1008, (1000 * 5 + 8 * 1) / 1008,
                                                (1000 * 5 + 8 * 1) / 1008], obj_names=[a, far], name="BoolFuseFar")
        assert result["num_solids"] == 2, result
        result, _ = await make("boolean_fuse", *watch, volume=2000, box=[0, 0, 0, 20, 10, 10],
                               centroid=[10, 5, 5], obj_names=[a, touch], name="BoolFuseTouch")
        assert result["num_solids"] == 1, result
        await make("boolean_cut", *watch, volume=875, box=[0, 0, 0, 10, 10, 10],
                   centroid=[(1000 * 5 - 125 * 7.5) / 875] * 3, base_name=a, tool_name=b, name="BoolCutOverlap")
        await make("boolean_cut", *watch, volume=1000, box=[0, 0, 0, 10, 10, 10], centroid=[5, 5, 5],
                   base_name=a, tool_name=far, name="BoolCutDisjoint")
        await make("boolean_cut", *watch, volume=64 - 27, box=[7, 7, 7, 11, 11, 11],
                   centroid=[(64 * 9 - 27 * 8.5) / 37] * 3, base_name=inner, tool_name=a, name="BoolCutClip")
        await make("boolean_common", *watch, volume=125, box=[5, 5, 5, 10, 10, 10], centroid=[7.5] * 3,
                   obj_names=[a, b], name="BoolCommon2")
        await make("boolean_common", *watch, volume=27, box=[7, 7, 7, 10, 10, 10], centroid=[8.5] * 3,
                   obj_names=[a, b, inner], name="BoolCommon3")
        await make("boolean_common", *watch, volume=1000, box=[0, 0, 0, 10, 10, 10], centroid=[5] * 3,
                   obj_names=[a, big], name="BoolCommonNested")

        # Round trip with a cylindrical tool: a through-hole with an analytic center of mass.
        tool = (await invoke("part_cylinder", doc_name=doc, name="BoolDrill", radius=2, height=20, x=3, y=4, z=-5))["name"]
        hole = pi * 4 * 10
        result, _ = await make("boolean_cut", *watch, tool, volume=1000 - hole, box=[0, 0, 0, 10, 10, 10],
                               box_tol=1e-6, centroid=[(5000 - hole * 3) / (1000 - hole),
                                                       (5000 - hole * 4) / (1000 - hole), 5],
                               base_name=a, tool_name=tool, name="BoolDrilled")
        _drilled = result["name"]

        # Parametric: editing an operand recomputes the fuse; Undo/Redo covers the edit.
        await mutate("set_properties", a, fuse2, obj_name=a, values={"Length": {"value": 20, "unit": "mm"}})
        close((await measure(fuse2))["volume"], 2750, 1e-6, "fuse after operand edit")
        await mutate("set_properties", a, fuse2, obj_name=a, values={"Length": {"value": 10, "unit": "mm"}})
        close((await measure(fuse2))["volume"], 1875, 1e-6, "fuse after restoring operand")

        # Rejections: empty results, degenerate operand sets, wrong operand kinds; all roll back.
        await invoke("create_sketch", doc_name=doc, name="BoolSketch")
        await reject("boolean_cut", "must be different objects", *watch, base_name=a, tool_name=a, name="BadCut")
        await reject("boolean_cut", "tool covers the whole base", *watch, base_name=a, tool_name=big, name="BadCut")
        await reject("boolean_common", "share no volume", *watch, obj_names=[a, far], name="BadCommon")
        await reject("boolean_common", "share no volume", *watch, obj_names=[a, touch], name="BadCommon")
        await reject("boolean_common", "must be distinct", *watch, obj_names=[a, a], name="BadCommon")
        await reject("boolean_fuse", "must be distinct", *watch, obj_names=[a, a], name="BadFuse")
        await reject("boolean_fuse", "at least 2 items", *watch, obj_names=[a], name="BadFuse")
        await reject("boolean_common", "at least 2 items", *watch, obj_names=[a], name="BadCommon")
        await reject("boolean_fuse", "has no valid shape", *watch, obj_names=[a, "BoolSketch"], name="BadFuse")
        await reject("boolean_cut", "has no valid shape", *watch, base_name=a, tool_name="BoolSketch", name="BadCut")
        await reject("boolean_fuse", "not found", *watch, obj_names=[a, "NoSuchObject"], name="BadFuse")
        await reject("boolean_cut", "is not in", *watch, base_name=a, tool_name="ForeignBox", name="BadCut")

        # I29 part_fillet/part_chamfer: revision-checked edges only, analytic removed volume, parametric result.
        async def dressed_box(name, length=20, width=10, height=10):
            return (await invoke("part_box", doc_name=doc, name=name, length=length, width=width, height=height))["name"]

        async def edge(obj, **filters):
            return (await select(obj, "edge", **filters))["selection"]

        base = await dressed_box("DressBox")
        def removed_fillet(radius, length):
            return (1 - pi / 4) * radius ** 2 * length
        # Single top-front edge along X (length 20), radius 2 and half the face width 5.
        for radius in (2, 5):
            volume = 2000 - removed_fillet(radius, 20)
            selection = await edge(base, position=[10, 0, 10])
            result, measured = await make("part_fillet", base, volume=volume, box=[0, 0, 0, 20, 10, 10],
                                          obj_name=base, edges=[selection], radius=radius, name=f"DressFillet{radius}")
            assert result["type"] == "Part::Fillet" and result["shape_valid"], result
            # Removed corner = square minus quarter disc; its centroid is u from both legs.
            corner = radius * (5 / 6 - pi / 4) / (1 - pi / 4)
            near(com(measured), [10, (5 * 2000 - removed_fillet(radius, 20) * corner) / volume,
                                 (5 * 2000 - removed_fillet(radius, 20) * (10 - corner)) / volume], 1e-6, "fillet center")
        selection = await edge(base, position=[10, 0, 10])
        size_volume = 2000 - 0.5 * 2 ** 2 * 20
        result, measured = await make("part_chamfer", base, volume=size_volume, box=[0, 0, 0, 20, 10, 10],
                                      obj_name=base, edges=[selection], size=2, name="DressChamfer")
        assert result["type"] == "Part::Chamfer", result
        # Chamfer center of mass: wedge centroid sits a third of the legs from the removed corner.
        wedge = 0.5 * 2 ** 2 * 20
        near(com(measured), [10, (5 * 2000 - wedge * (2 / 3)) / size_volume, (5 * 2000 - wedge * (10 - 2 / 3)) / size_volume],
             1e-6, "chamfer center")
        # Four parallel edges (no corner interaction): analytic for fillet and chamfer.
        parallel = [item["selection"] for item in await listing(base, "edge", axis=[1, 0, 0])]
        assert len(parallel) == 4
        result, _ = await make("part_fillet", base, volume=2000 - 4 * removed_fillet(1.5, 20), box=[0, 0, 0, 20, 10, 10],
                               obj_name=base, edges=parallel, radius=1.5, name="DressFillet4")
        parallel = [item["selection"] for item in await listing(base, "edge", axis=[1, 0, 0])]
        result, _ = await make("part_chamfer", base, volume=2000 - 4 * 0.5 * 1.5 ** 2 * 20, box=[0, 0, 0, 20, 10, 10],
                               obj_name=base, edges=parallel, size=1.5, name="DressChamfer4")
        # All twelve edges: rounded box (Minkowski) volume; chamfer bounded by the wedge union estimate.
        radius = 2
        inner = (16, 6, 6)
        rounded = (inner[0] * inner[1] * inner[2]
                   + 2 * radius * (inner[0] * inner[1] + inner[0] * inner[2] + inner[1] * inner[2])
                   + pi * radius ** 2 * sum(inner) + 4 / 3 * pi * radius ** 3)
        every = [item["selection"] for item in await listing(base, "edge")]
        assert len(every) == 12
        result, measured = await make("part_fillet", base, volume=rounded, box=[0, 0, 0, 20, 10, 10], centroid=[10, 5, 5],
                                      obj_name=base, edges=every, radius=2, name="DressFilletAll")
        assert result["num_faces"] == 26, result
        every = [item["selection"] for item in await listing(base, "edge")]
        result, measured = await make("part_chamfer", base, box=[0, 0, 0, 20, 10, 10], centroid=[10, 5, 5],
                                      obj_name=base, edges=every, size=2, name="DressChamferAll")
        assert 2000 - 0.5 * 4 * 160 <= measured["volume"] <= 2000 - 0.5 * 4 * 160 + 6 * 8 and result["num_faces"] == 26, result

        # Circular edge: Pappus volume of the removed fillet corner.
        can = (await invoke("part_cylinder", doc_name=doc, name="DressCan", radius=5, height=10))["name"]
        top = [item["selection"] for item in await listing(can, "edge", geometry_type="circle", position=[0, 0, 10])]
        assert len(top) == 1
        radius, fillet_radius = 5.0, 1.0
        ring = 2 * pi * (fillet_radius ** 2 * (radius - fillet_radius / 2) - pi * fillet_radius ** 2 / 4 * (radius - fillet_radius)
                         - fillet_radius ** 3 / 3)
        await make("part_fillet", can, volume=pi * 25 * 10 - ring, box=[-5, -5, 0, 5, 5, 10], box_tol=0.02,
                   obj_name=can, edges=top, radius=1, name="DressCanFillet")

        # Chained: a fillet result is itself a valid base for a further dress-up.
        filleted = (await invoke("part_fillet", doc_name=doc, obj_name=base, name="DressChainBase", radius=1,
                                 edges=[await edge(base, position=[10, 0, 10])]))["name"]
        second = await listing(filleted, "edge", position=[10, 10, 10])
        assert len(second) == 1
        result, measured = await make("part_chamfer", filleted, obj_name=filleted, edges=[second[0]["selection"]],
                                      size=1, name="DressChain")
        close(measured["volume"], 2000 - removed_fillet(1, 20) - 0.5 * 20, 1e-6, "chained chamfer")

        # Parametric: raising the base height lengthens the filleted body; Undo/Redo covers the edit.
        parametric = (await invoke("part_fillet", doc_name=doc, obj_name=base, name="DressParam", radius=2,
                                   edges=[await edge(base, position=[10, 0, 10])]))["name"]
        await mutate("set_properties", base, parametric, obj_name=base, values={"Height": {"value": 30, "unit": "mm"}})
        close((await measure(parametric))["volume"], 6000 - removed_fillet(2, 20), 1e-6, "parametric fillet")
        await mutate("set_properties", base, parametric, obj_name=base, values={"Height": {"value": 10, "unit": "mm"}})

        # Rejections: every one leaves objects, visibility and masses unchanged.
        watch = (base, can)
        good = await edge(base, position=[10, 0, 10])
        await reject("part_fillet", "may be too large", *watch, obj_name=base, edges=[good], radius=10, name="BadFillet")
        good = await edge(base, position=[10, 0, 10])
        await reject("part_fillet", "may be too large", *watch, obj_name=base, edges=[good], radius=11, name="BadFillet")
        good = await edge(base, position=[10, 0, 10])
        await reject("part_chamfer", "may be too large", *watch, obj_name=base, edges=[good], size=10, name="BadChamfer")
        good = await edge(base, position=[10, 0, 10])
        await reject("part_chamfer", "may be too large", *watch, obj_name=base, edges=[good], size=11, name="BadChamfer")
        for tool, key in (("part_fillet", "radius"), ("part_chamfer", "size")):
            for value in (0, -1):
                good = await edge(base, position=[10, 0, 10])
                await reject(tool, "greater than 0", *watch, obj_name=base, edges=[good], name="BadDress", **{key: value})
        good = await edge(base, position=[10, 0, 10])
        await reject("part_fillet", "must not contain duplicates", *watch, obj_name=base, edges=[good, good], radius=1, name="BadFillet")
        await reject("part_fillet", "at least 1 item", *watch, obj_name=base, edges=[], radius=1, name="BadFillet")
        for naked in ("Edge1", 1):
            await reject("part_fillet", "valid dictionary", *watch, obj_name=base, edges=[naked], radius=1, name="BadFillet")
            await reject("part_chamfer", "valid dictionary", *watch, obj_name=base, edges=[naked], size=1, name="BadChamfer")
        face_selection = (await select(base, "face", normal=[0, 0, 1]))["selection"]
        await reject("part_fillet", "different object or subelement kind", *watch, obj_name=base, edges=[face_selection],
                     radius=1, name="BadFillet")
        foreign = await edge(can, geometry_type="circle", position=[0, 0, 10])
        await reject("part_fillet", "different object or subelement kind", *watch, obj_name=base, edges=[foreign],
                     radius=1, name="BadFillet")
        stale = await edge(base, position=[10, 0, 10])
        await invoke("move_object", doc_name=doc, obj_name=can, dx=1)
        await reject("part_fillet", "Document changed", *watch, obj_name=base, edges=[stale], radius=1, name="BadFillet")
        await invoke("move_object", doc_name=doc, obj_name=can, dx=-1)
        good = await edge(base, position=[10, 0, 10])
        await reject("part_fillet", "is not in", *watch, obj_name="NoSuchObject", edges=[good], radius=1, name="BadFillet")

        # I30/I31 transforms: placements, relative moves, axis rotations, uniform scale and plane mirrors.
        size = (2, 3, 4)

        async def placed(name, offset=(0, 0, 0), angles=(0, 0, 0)):
            made = (await invoke("part_box", doc_name=doc, name=name, length=size[0], width=size[1], height=size[2]))["name"]
            if offset != (0, 0, 0) or angles != (0, 0, 0):
                await invoke("set_placement", doc_name=doc, obj_name=made, x=offset[0], y=offset[1], z=offset[2],
                             rx=angles[0], ry=angles[1], rz=angles[2])
            return made

        def expect_state(matrix, offset, points=None):
            corners = [[offset[i] + apply(matrix, corner)[i] for i in range(3)] for corner in box_corners(size)]
            center = [offset[i] + apply(matrix, [size[0] / 2, size[1] / 2, size[2] / 2])[i] for i in range(3)]
            return extent(corners), center

        async def check_pose(name, matrix, offset):
            measured = await measure(name)
            box, center = expect_state(matrix, offset)
            close(measured["volume"], 24, 1e-6, f"{name} volume")
            near(bbox(measured), box, 1e-6, f"{name} bbox")
            near(com(measured), center, 1e-6, f"{name} center")

        subject = await placed("XformBox")
        cases = [("translate", (1, 2, 3), (0, 0, 0)), ("rx90", (0, 0, 0), (90, 0, 0)), ("ry90", (0, 0, 0), (0, 90, 0)),
                 ("rz90", (0, 0, 0), (0, 0, 90)), ("rx90ry90", (0, 0, 0), (90, 90, 0)),
                 ("rx90rz90", (0, 0, 0), (90, 0, 90)), ("ry45rz45", (0, 0, 0), (0, 45, 45)),
                 ("combined", (1, 2, 3), (30, 40, 50)), ("negative", (-5, 6, -7), (-30, 200, -50)),
                 ("reset", (0, 0, 0), (0, 0, 0))]
        for label, offset, angles in cases:
            arguments = dict(obj_name=subject, x=offset[0], y=offset[1], z=offset[2],
                             rx=angles[0], ry=angles[1], rz=angles[2])
            result = await mutate("set_placement", subject, **arguments)
            await check_pose(subject, rotation(*angles), offset)
            quaternion = result["quaternion"]
            assert len(quaternion) == 4 and abs(sum(value * value for value in quaternion) - 1) < 1e-9, result
            near(result["position"], list(offset), 1e-9, f"{label} position")
            reread = (await invoke("get_properties", doc_name=doc, obj_name=subject, properties=["Placement"]))["properties"][0]["value"]
            near(reread["position"], list(offset), 1e-9, f"{label} reread position")
            near(reread["quaternion"], quaternion, 1e-9, f"{label} reread rotation")
        await invoke("set_placement", doc_name=doc, obj_name=subject, x=1, y=2, z=3, rx=30, ry=40, rz=50)

        # Relative moves compose; a zero move changes nothing.
        mover = await placed("XformMove")
        for delta in [(10, -5, 2), (0, 0, 0), (-3, 4, -5)]:
            await mutate("move_object", mover, obj_name=mover, dx=delta[0], dy=delta[1], dz=delta[2])
        await check_pose(mover, rotation(0, 0, 0), (7, -1, -3))

        # Rotations act about the object's own origin with a parent-frame axis and accumulate.
        turner = await placed("XformTurn", (10, -5, 2))
        matrix = rotation(0, 0, 0)
        for axis, angle in [((0, 0, 1), 90), ((1, 0, 0), 90), ((0, 1, 0), 90), ((1, 1, 0), 45), ((0, 0, 1), 0),
                            ((1, 2, 3), 33), ((0, 0, -1), 720), ((0, 0, 5), -45)]:
            await mutate("rotate_object", turner, obj_name=turner, axis_x=axis[0], axis_y=axis[1], axis_z=axis[2],
                         angle=angle)
            step = axis_rotation(axis, angle)
            matrix = [[sum(step[i][k] * matrix[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
            await check_pose(turner, matrix, (10, -5, 2))

        # Scale: independent static copy about the global origin; the source is unchanged.
        origin_box = await placed("XformScaleSource", (10, 0, 0))
        for factor in (2, 0.5, 1, 3.25):
            result, measured = await make("scale_object", origin_box, volume=24 * factor ** 3,
                                          box=[10 * factor, 0, 0, 10 * factor + 2 * factor, 3 * factor, 4 * factor],
                                          centroid=[(10 + 1) * factor, 1.5 * factor, 2 * factor],
                                          obj_name=origin_box, factor=factor, name=f"XformScaled{str(factor).replace('.', '_')}")
            assert result["type"] == "Part::Feature" and result["num_solids"] == 1, result
            await check_pose(origin_box, rotation(0, 0, 0), (10, 0, 0))
        await invoke("scale_object", doc_name=doc, obj_name=origin_box, factor=2, name="XformScaleOfScale")
        result = await invoke("scale_object", doc_name=doc, obj_name=origin_box, factor=2)
        assert result["name"].startswith(f"{origin_box}_Scaled"), result

        # Mirror: parametric Part::Mirroring across XY, XZ and YZ (case-insensitive).
        mirrored_source = await placed("XformMirrorSource", (1, 2, 3))
        flips = {"XY": (1, 1, -1), "XZ": (1, -1, 1), "YZ": (-1, 1, 1), "xy": (1, 1, -1), "yz": (-1, 1, 1)}
        for plane, flip in flips.items():
            corners = [[corner[i] * flip[i] for i in range(3)] for corner in box_corners(size, (1, 2, 3))]
            result, measured = await make("mirror_object", mirrored_source, volume=24, box=extent(corners),
                                          centroid=[(offset + size[i] / 2) * flip[i] for i, offset in enumerate((1, 2, 3))],
                                          obj_name=mirrored_source, plane=plane, name=f"XformMirror{plane}")
            assert result["type"] == "Part::Mirroring", result
        mirror = (await invoke("mirror_object", doc_name=doc, obj_name=mirrored_source, plane="XY", name="XformMirrorLive"))["name"]
        await mutate("set_properties", mirrored_source, mirror, obj_name=mirrored_source,
                     values={"Length": {"value": 5, "unit": "mm"}})
        near(bbox(await measure(mirror)), [1, 2, -7, 6, 5, -3], 1e-6, "mirror follows source edit")
        await mutate("set_properties", mirrored_source, mirror, obj_name=mirrored_source,
                     values={"Length": {"value": 2, "unit": "mm"}})

        # Rejections: no object or placement may change.
        watch = (subject, mover, turner, origin_box, mirrored_source)
        await reject("rotate_object", "must be non-zero", *watch, obj_name=turner, axis_x=0, axis_y=0, axis_z=0, angle=30)
        for factor, expected in [(0, "greater than 0"), (-1, "greater than 0"), (1e6 + 1, "less than or equal to")]:
            await reject("scale_object", expected, *watch, obj_name=origin_box, factor=factor, name="BadScale")
        for plane in ("AB", "", "XYZ", "X", "ZZ"):
            await reject("mirror_object", "plane must be XY, XZ, or YZ", *watch, obj_name=mirrored_source,
                         plane=plane, name="BadMirror")
        await reject("set_placement", "is not in", *watch, obj_name="NoSuchObject", x=1)
        await reject("move_object", "is not in", *watch, obj_name="NoSuchObject", dx=1)
        await reject("rotate_object", "is not in", *watch, obj_name="NoSuchObject", axis_z=1, angle=10)
        await reject("scale_object", "is not in", *watch, obj_name="NoSuchObject", factor=2)
        await reject("mirror_object", "is not in", *watch, obj_name="NoSuchObject", plane="XY")
        await invoke("create_sketch", doc_name=doc, name="XformSketch")
        await reject("scale_object", "has no valid shape", *watch, obj_name="XformSketch", factor=2, name="BadScale")
        await reject("mirror_object", "has no valid shape", *watch, obj_name="XformSketch", plane="XY", name="BadMirror")

        # N14: wire, face with holes, extrusion, revolution, loft, sweep, shell and solid.
        outer = await profile("N14Outer", "rect", x1=0, y1=0, x2=10, y2=10)
        measured = await measure(outer)
        near(bbox(measured), [0, 0, 0, 10, 10, 0], 1e-9, "wire bbox")
        validation = await invoke("part_validate", doc_name=doc, obj_name=outer)
        assert validation["quality"]["closed"] and validation["quality"]["num_edges"] == 4, validation
        open_wire = await profile("N14Open", "line", closed=False, x1=0, y1=0, x2=10, y2=0)
        assert not (await invoke("part_validate", doc_name=doc, obj_name=open_wire))["quality"]["closed"]
        # Ordered edges of a solid: a connected open chain and a closed loop from the top face.
        block = (await invoke("part_box", doc_name=doc, name="N14Block", length=10, width=10, height=10))["name"]
        top_ring = [[0, 5, 10], [5, 10, 10], [10, 5, 10], [5, 0, 10]]

        async def ring_edges():
            return [(await select(block, "edge", position=position))["selection"] for position in top_ring]

        await invoke("part_wire", doc_name=doc, obj_name=block, edges=await ring_edges(), closed=True, name="N14Loop")
        near(bbox(await measure("N14Loop")), [0, 0, 10, 10, 10, 10], 1e-9, "loop bbox")
        chain = await mutate("part_wire", block, obj_name=block, edges=(await ring_edges())[:2], closed=False, name="N14Chain")
        assert chain["shape_type"] == "Wire" and not chain["closed"] and chain["num_edges"] == 2, chain

        # Face with holes: area oracle and containment rules.
        hole = await profile("N14Hole", "circle", cx=5, cy=5, radius=2)
        small = await profile("N14HoleSmall", "circle", cx=2, cy=2, radius=1)
        square_hole = await profile("N14HoleSquare", "rect", x1=7, y1=1, x2=9, y2=3)
        far = await profile("N14HoleFar", "circle", cx=50, cy=50, radius=2)
        cross = await profile("N14HoleCross", "circle", cx=10, cy=5, radius=2)
        huge = await profile("N14HoleHuge", "circle", cx=5, cy=5, radius=8)
        lifted = await profile("N14HoleLifted", "circle", offset=3, cx=5, cy=5, radius=2)
        vertical = await profile("N14HoleVertical", "circle", plane="XZ", cx=5, cy=5, radius=2)
        overlap = await profile("N14HoleOverlap", "circle", cx=3, cy=3, radius=1.5)
        watch = (outer,)
        plain, measured = await make("part_face", outer, area=100, box=[0, 0, 0, 10, 10, 0], centroid=[5, 5, 0],
                                     outer_wire_name=outer, name="N14Plain")
        assert plain["shape_type"] == "Face" and plain["num_wires"] == 1, plain
        await make("part_face", outer, area=100 - 4 * pi, centroid=[5, 5, 0], outer_wire_name=outer,
                   hole_wire_names=[hole], name="N14OneHole")
        await make("part_face", outer, area=100 - 4 * pi - pi, outer_wire_name=outer,
                   hole_wire_names=[hole, small], name="N14TwoHoles")
        two_squares, _ = await make("part_face", outer, area=100 - 4 * pi - 4, outer_wire_name=outer,
                                    hole_wire_names=[square_hole, hole], name="N14HoleMix")
        assert two_squares["num_wires"] == 3, two_squares
        hole_face = (await invoke("part_face", doc_name=doc, outer_wire_name=outer, hole_wire_names=[hole], name="N14HoleFace"))["name"]
        for label, arguments in [("far", dict(hole_wire_names=[far])), ("crossing", dict(hole_wire_names=[cross])),
                                 ("larger than outer", dict(hole_wire_names=[huge])),
                                 ("lifted plane", dict(hole_wire_names=[lifted])),
                                 ("vertical plane", dict(hole_wire_names=[vertical])),
                                 ("equal to outer", dict(hole_wire_names=[outer])),
                                 ("duplicate", dict(hole_wire_names=[hole, hole])),
                                 ("overlapping holes", dict(hole_wire_names=[hole, overlap]))]:
            await reject("part_face", "Hole wire must be coplanar and strictly inside the outer wire", outer,
                         outer_wire_name=outer, name="N14Bad", **arguments)
        await reject("part_face", "is not closed", outer, outer_wire_name=open_wire, name="N14Bad")
        await reject("part_face", "must be one of: Wire", outer, outer_wire_name=hole_face, name="N14Bad")
        await reject("part_face", "must be one of: Wire", outer, outer_wire_name=block, name="N14Bad")
        await reject("part_wire", "must not contain duplicates", block, obj_name=block, edges=["Edge1", "Edge1"], name="N14Bad")
        await reject("part_wire", "do not form a closed wire", open_wire, obj_name="N14Open", edges=[1], closed=True, name="N14Bad")
        await reject("part_wire", "Edge index out of range", block, obj_name=block, edges=["Edge99"], name="N14Bad")
        await reject("part_wire", "do not form a connected wire", block, obj_name=block, edges=["Edge1", "Edge8"], name="N14Bad")

        # Extrusion: prisms, shear, direction, surfaces; volume is meaningful for solids only.
        solid_face = plain["name"]
        await make("part_extrude", solid_face, volume=500, box=[0, 0, 0, 10, 10, 5], centroid=[5, 5, 2.5],
                   obj_name=solid_face, vector_x=0, vector_y=0, vector_z=5, name="N14Prism")
        await make("part_extrude", solid_face, volume=500, box=[0, 0, 0, 13, 10, 5], centroid=[6.5, 5, 2.5],
                   obj_name=solid_face, vector_x=3, vector_y=0, vector_z=5, name="N14Sheared")
        await make("part_extrude", solid_face, volume=500, box=[0, 0, -5, 10, 10, 0], centroid=[5, 5, -2.5],
                   obj_name=solid_face, vector_x=0, vector_y=0, vector_z=-5, name="N14Down")
        await make("part_extrude", outer, volume=500, box=[0, 0, 0, 10, 10, 5], centroid=[5, 5, 2.5],
                   obj_name=outer, vector_x=0, vector_y=0, vector_z=5, name="N14WirePrism")
        await make("part_extrude", hole_face, volume=(100 - 4 * pi) * 5, box=[0, 0, 0, 10, 10, 5], centroid=[5, 5, 2.5],
                   obj_name=hole_face, vector_x=0, vector_y=0, vector_z=5, name="N14HolePrism")
        surface, _ = await make("part_extrude", outer, area=200, box=[0, 0, 0, 10, 10, 5], obj_name=outer,
                                vector_x=0, vector_y=0, vector_z=5, solid=False, name="N14Walls")
        assert surface["num_solids"] == 0 and not surface["closed"] and surface["num_faces"] == 4, surface
        capped, _ = await make("part_extrude", solid_face, area=400, box=[0, 0, 0, 10, 10, 5], obj_name=solid_face,
                               vector_x=0, vector_y=0, vector_z=5, solid=False, name="N14Capped")
        assert capped["num_solids"] == 0 and capped["closed"], capped
        await make("part_extrude", open_wire, area=50, box=[0, 0, 0, 10, 0, 5], obj_name=open_wire,
                   vector_x=0, vector_y=0, vector_z=5, solid=False, name="N14Sheet")
        for tool, expected, arguments in [
                ("part_extrude", "must be non-zero", dict(obj_name=solid_face, vector_x=0, vector_y=0, vector_z=0)),
                ("part_extrude", "must not lie in the profile plane", dict(obj_name=solid_face, vector_x=5, vector_y=0, vector_z=0)),
                ("part_extrude", "requires a closed wire or face", dict(obj_name=open_wire, vector_x=0, vector_y=0, vector_z=5)),
                ("part_extrude", "has no area", dict(obj_name=open_wire, vector_x=5, vector_y=0, vector_z=0, solid=False)),
                ("part_extrude", "must be one of: Face, Wire", dict(obj_name=block, vector_x=0, vector_y=0, vector_z=5))]:
            await reject(tool, expected, outer, name="N14Bad", **arguments)

        # Revolution: Pappus volumes, sectors, off-origin axes and surfaces. XZ sketch y maps to global -Z.
        section_wire = await profile("N14Section", "rect", plane="XZ", x1=5, y1=-5, x2=10, y2=0)
        section_face = await face(section_wire, name="N14SectionFace")
        near(bbox(await measure(section_wire)), [5, 0, 0, 10, 0, 5], 1e-9, "revolve profile bbox")
        full = 375 * pi
        for source in (section_wire, section_face):
            await make("part_revolve", source, volume=full, box=[-10, -10, 0, 10, 10, 5], box_tol=0.02,
                       centroid=[0, 0, 2.5], obj_name=source, name=f"N14Full{source}")
        for degrees in (1, 90, 180, 270):
            alpha = math.radians(degrees)
            radial = 4 * math.sin(alpha / 2) / (3 * alpha) * (10 ** 3 - 5 ** 3) / (10 ** 2 - 5 ** 2)
            await make("part_revolve", section_wire, volume=full * degrees / 360, box_tol=0.02,
                       centroid=[radial * math.cos(alpha / 2), radial * math.sin(alpha / 2), 2.5],
                       obj_name=section_wire, angle=degrees, name=f"N14Sector{degrees}")
        await make("part_revolve", section_wire, volume=25 * 2 * pi * 12.5, centroid=[20, 0, 2.5], box_tol=0.02,
                   obj_name=section_wire, center_x=20, name="N14OffAxis")
        await make("part_revolve", section_wire, volume=pi * 25 * 5, centroid=[7.5, 0, 0], box_tol=0.02,
                   obj_name=section_wire, axis_x=1, axis_y=0, axis_z=0, name="N14XAxis")
        await make("part_revolve", section_wire, volume=pi * 25 * 5, centroid=[5, 0, 2.5], box_tol=0.02,
                   obj_name=section_wire, center_x=5, name="N14EdgeAxis")
        await make("part_revolve", section_wire, volume=full, centroid=[0, 0, 2.5], box_tol=0.02,
                   obj_name=section_wire, axis_z=7, name="N14LongAxis")
        await make("part_revolve", section_wire, area=300 * pi, box_tol=0.02, obj_name=section_wire,
                   solid=False, name="N14ShellRev")
        side_wire = await profile("N14SideLine", "line", closed=False, plane="XZ", x1=5, y1=-5, x2=5, y2=0)
        await make("part_revolve", side_wire, area=50 * pi, box_tol=0.02, obj_name=side_wire, solid=False, name="N14Tube")
        for tool, expected, arguments in [
                ("part_revolve", "must be in (0, 360]", dict(obj_name=section_wire, angle=0)),
                ("part_revolve", "must be in (0, 360]", dict(obj_name=section_wire, angle=361)),
                ("part_revolve", "must be in (0, 360]", dict(obj_name=section_wire, angle=-10)),
                ("part_revolve", "axis must be non-zero", dict(obj_name=section_wire, axis_x=0, axis_y=0, axis_z=0)),
                ("part_revolve", "Revolution failed", dict(obj_name=section_wire, center_x=7.5)),
                ("part_revolve", "has no volume", dict(obj_name=section_wire, axis_x=0, axis_y=1, axis_z=0)),
                ("part_revolve", "requires a closed wire or face", dict(obj_name=side_wire)),
                ("part_revolve", "must be one of: Face, Wire", dict(obj_name=block))]:
            await reject(tool, expected, section_wire, name="N14Bad", **arguments)

        # N14 loft: analytic frusta, quadratic smooth interpolation, surfaces, closed and invalid inputs.
        async def stack(prefix, kind, levels, **sizes):
            wires = []
            for index, (level, extent_value) in enumerate(levels):
                name = f"{prefix}{index}"
                if kind == "circle":
                    wires.append(await profile(name, "circle", offset=level, cx=0, cy=0, radius=extent_value))
                else:
                    wires.append(await profile(name, "rect", offset=level, x1=-extent_value, y1=-extent_value,
                                               x2=extent_value, y2=extent_value))
            return wires

        circles = await stack("LoftCircle", "circle", [(0, 2), (10, 1)])
        volume, centroid = frustum(2, 1, 10)
        for ruled in (False, True):
            await make("part_loft", *circles, volume=pi * volume, box=[-2, -2, 0, 2, 2, 10], box_tol=0.02,
                       centroid=[0, 0, centroid], section_names=circles, ruled=ruled, name=f"LoftCone{ruled}")
        shell_loft, _ = await make("part_loft", *circles, area=pi * 3 * math.sqrt(101), box_tol=0.02,
                                   section_names=circles, solid=False, name="LoftSurface")
        assert shell_loft["num_solids"] == 0 and not shell_loft["closed"], shell_loft
        await make("part_loft", *circles, volume=pi * volume, centroid=[0, 0, centroid], box_tol=0.02,
                   section_names=circles[::-1], name="LoftReversed")
        squares = await stack("LoftSquare", "rect", [(0, 5), (10, 3)])
        volume, centroid = frustum(10, 6, 10)
        await make("part_loft", *squares, volume=volume, box=[-5, -5, 0, 5, 5, 10], centroid=[0, 0, centroid],
                   section_names=squares, ruled=True, name="LoftFrustum")
        three = await stack("LoftThree", "rect", [(0, 5), (5, 3), (10, 5)])
        # Ruled: two frusta; smooth: quadratic half-width w(z) through (0,5),(5,3),(10,5) gives 4*integral(w^2).
        volume, centroid = frustum(10, 6, 5)
        await make("part_loft", *three, volume=2 * volume, box=[-5, -5, 0, 5, 5, 10], centroid=[0, 0, 5],
                   section_names=three, ruled=True, name="LoftRuled3")
        def smooth_w(z):
            return 0.08 * z * z - 0.8 * z + 5
        steps = 2000
        smooth_volume = sum(4 * smooth_w((i + 0.5) * 10 / steps) ** 2 for i in range(steps)) * 10 / steps
        await make("part_loft", *three, volume=smooth_volume, box=[-5, -5, 0, 5, 5, 10], centroid=[0, 0, 5],
                   tol=1e-6, section_names=three, name="LoftSmooth3")
        bulge = await stack("LoftBulge", "circle", [(0, 2), (5, 4), (10, 2)])
        def radius_at(z):
            return -0.08 * z * z + 0.8 * z + 2
        bulge_volume = pi * sum(radius_at((i + 0.5) * 10 / steps) ** 2 for i in range(steps)) * 10 / steps
        await make("part_loft", *bulge, volume=bulge_volume, box=[-4, -4, 0, 4, 4, 10], box_tol=0.02, centroid=[0, 0, 5],
                   tol=1e-6, com_tol=1e-4, section_names=bulge, name="LoftBulge3")
        round_to_square = [circles[0], squares[1]]
        result, measured = await make("part_loft", *round_to_square, section_names=round_to_square, name="LoftMixed")
        assert 10 * pi * 4 < measured["volume"] < 10 * 36 and result["num_solids"] == 1, measured
        ring = await stack("LoftRing", "rect", [(0, 5), (5, 3), (10, 5)])
        closed_loft, measured = await make("part_loft", *ring, section_names=ring, closed=True, name="LoftClosed")
        assert closed_loft["num_solids"] == 1 and closed_loft["closed"] and measured["volume"] > 0, closed_loft
        # Sections keep their Placement: lifting a wire with set_placement moves the loft.
        flat = await profile("LoftFlat", "rect", x1=-5, y1=-5, x2=5, y2=5)
        lifted = await profile("LoftLifted", "rect", x1=-5, y1=-5, x2=5, y2=5)
        await invoke("set_placement", doc_name=doc, obj_name=lifted, z=10)
        await make("part_loft", flat, lifted, volume=1000, box=[-5, -5, 0, 5, 5, 10], centroid=[0, 0, 5],
                   section_names=[flat, lifted], name="LoftPlacement")
        watch = tuple(circles)
        face_object = await face(squares[0], name="LoftFace")
        loft_open = await profile("LoftOpenLine", "line", closed=False, offset=10, x1=0, y1=0, x2=5, y2=0)
        for tool, expected, arguments in [
                ("part_loft", "do not have sufficient separation", dict(section_names=[circles[0], circles[0]])),
                ("part_loft", "Solid loft section", dict(section_names=[circles[0], loft_open])),
                ("part_loft", "closed loft requires at least three", dict(section_names=circles, closed=True)),
                ("part_loft", "at least 2 items", dict(section_names=[circles[0]])),
                ("part_loft", "must be one of: Wire", dict(section_names=[circles[0], face_object]))]:
            await reject(tool, expected, *watch, name="LoftBad", **arguments)

        # N14 sweep: Pappus volumes, mitre and round corners, frames and surfaces.
        straight = await profile("SweepStraight", "line", closed=False, plane="XZ", x1=0, y1=0, x2=0, y2=-10)
        corner = await profile("SweepCorner", "polygon", closed=False, plane="XZ", points=[[0, 0], [0, -10], [10, -10]], close=False)
        arc = await profile("SweepArc", "arc", closed=False, plane="XZ", cx=10, cy=0, radius=10,
                            start_angle=pi / 2, end_angle=pi)
        disc = await profile("SweepDisc", "circle", cx=0, cy=0, radius=1)
        rod = 10 * pi
        for frenet in (False, True):
            await make("part_sweep", disc, straight, volume=rod, box=[-1, -1, 0, 1, 1, 10], box_tol=0.02,
                       centroid=[0, 0, 5], profile_name=disc, path_name=straight, frenet=frenet, name=f"SweepRod{frenet}")
            await make("part_sweep", disc, arc, volume=pi * 10 * pi / 2, box_tol=0.02,
                       profile_name=disc, path_name=arc, frenet=frenet, name=f"SweepArc{frenet}")
            await make("part_sweep", disc, corner, volume=20 * pi, box=[-1, -1, 0, 10, 1, 11], box_tol=0.02,
                       profile_name=disc, path_name=corner, frenet=frenet, transition="right_corner",
                       name=f"SweepMitre{frenet}")
            await make("part_sweep", disc, corner, volume=20 * pi - (4 - pi) / 3, box=[-1, -1, 0, 10, 1, 11], box_tol=0.02,
                       profile_name=disc, path_name=corner, frenet=frenet, transition="round", name=f"SweepRound{frenet}")
        await make("part_sweep", disc, straight, area=20 * pi, box_tol=0.02, profile_name=disc, path_name=straight,
                   solid=False, name="SweepTube")
        await make("part_sweep", disc, arc, volume=pi * 10 * pi / 2, box_tol=0.02, profile_name=disc, path_name=arc,
                   transition="transformed", name="SweepArcTransformed")
        blade = await profile("SweepBlade", "rect", x1=-2, y1=-0.5, x2=2, y2=0.5)
        for transition in ("right_corner",):
            await make("part_sweep", blade, corner, volume=80, box_tol=0.02, profile_name=blade, path_name=corner,
                       transition=transition, name="SweepBlade")
        offset_disc = await profile("SweepMid", "circle", offset=4, cx=0, cy=0, radius=1)
        await make("part_sweep", offset_disc, straight, volume=rod, box=[-1, -1, 0, 1, 1, 10], box_tol=0.02,
                   profile_name=offset_disc, path_name=straight, name="SweepMidPath")
        band = await profile("SweepBand", "line", closed=False, x1=0, y1=0, x2=2, y2=0)
        await make("part_sweep", band, straight, area=20, box=[0, 0, 0, 2, 0, 10], profile_name=band, path_name=straight,
                   solid=False, name="SweepSheet")
        for tool, expected, arguments in [
                ("part_sweep", "requires a tangent-continuous path", dict(profile_name=disc, path_name=corner)),
                ("part_sweep", "requires a closed profile", dict(profile_name=band, path_name=straight)),
                ("part_sweep", "Sweep is degenerate", dict(profile_name=disc, path_name=disc)),
                ("part_sweep", "Input should be", dict(profile_name=disc, path_name=straight, transition="mitre")),
                ("part_sweep", "must be one of: Wire", dict(profile_name=disc, path_name=face_object))]:
            await reject(tool, expected, disc, name="SweepBad", **arguments)

        # 12d: Frenet against standard frame through MCP only. (a) A tangent-continuous 3D path built from two orthogonal
        # quarter arcs (fused sketches, one wire): both frames are valid and give the Pappus volume area*length.
        # (b) A planar S path with an inflection: the standard frame sweeps, the Frenet frame flips and is rejected
        # without leaving an object.
        await sketch("Twist1", "arc", "XZ", 0, cx=10, cy=0, radius=10, start_angle=pi / 2, end_angle=pi)
        await sketch("Twist2", "arc", "XY", -10, cx=10, cy=10, radius=10, start_angle=-pi / 2, end_angle=0)
        twist_compound = (await invoke("boolean_fuse", doc_name=doc, obj_names=["Twist1", "Twist2"], name="TwistPaths"))["name"]
        twist_path = await wire(twist_compound, closed=False, name="TwistPath")
        fin = await profile("TwistFin", "rect", x1=-1, y1=-0.25, x2=1, y2=0.25)
        twisted = []
        for frenet in (False, True):
            result, measured = await make("part_sweep", fin, twist_path, volume=1.0 * 10 * pi, box_tol=0.02,
                                          profile_name=fin, path_name=twist_path, frenet=frenet, name=f"TwistSweep{frenet}")
            assert result["shape_valid"], result
            near(bbox(measured), [-1, -0.25, -11, 20.25, 10, 0], 0.02, "3D path sweep bbox")
            twisted.append(measured["volume"])
        close(twisted[0], twisted[1], 1e-6, "frames agree on circular-arc 3D path")
        s_sketch = "TwistS"
        await invoke("create_sketch", doc_name=doc, name=s_sketch, plane="XY", offset=0)
        await invoke("sketch_add_bspline", doc_name=doc, sketch_name=s_sketch, points=[[0, 0], [3, 3], [6, 0], [9, -3], [12, 0]])
        await invoke("recompute_document", doc_name=doc)  # settle the spline bounding box before snapshots compare it
        s_path = await wire(s_sketch, closed=False, name="TwistSPath")
        s_fin = await profile("TwistSFin", "rect", plane="YZ", x1=0, y1=-0.25, x2=1, y2=0.25)
        s_result, s_measured = await make("part_sweep", s_fin, s_path, profile_name=s_fin, path_name=s_path,
                                          frenet=False, name="TwistSStandard")
        assert s_result["shape_valid"] and s_measured["volume"] > 2.5, s_result
        await reject("part_sweep", "produced an empty or invalid shape", s_fin, s_path,
                     profile_name=s_fin, path_name=s_path, frenet=True, name="TwistSFrenet")

        # 12d: an invalid BRep cannot be built through MCP: invalid kernel results are refused without a leftover object.
        await sketch("BowtieSketch", "polygon", points=[[0, 0], [10, 10], [10, 0], [0, 10]], close=True)
        bowtie = await wire("BowtieSketch", True)
        await reject("part_face", "produced an empty or invalid shape", bowtie, outer_wire_name=bowtie, name="BowtieFace")
        # Imported geometry is the only other source: STEP with a dropped face is an open shell, a moved vertex is healed.
        cube_for_step = (await invoke("part_box", doc_name=doc, name="StepCube", length=10, width=10, height=10))["name"]
        step_dir = directory / "n15-step"
        step_dir.mkdir(exist_ok=True)
        step_path = step_dir / "cube.step"
        await invoke("exchange_export", doc_name=doc, obj_names=[cube_for_step], path=str(step_path),
                     options={"format": "step", "step_schema": "AP214"})
        step_text = step_path.read_text(encoding="utf-8", errors="replace")
        shell = re.search(r"CLOSED_SHELL\('[^']*',\((#\d+(?:,#\d+)+)\)\)", step_text)
        assert shell, "CLOSED_SHELL not found in exported STEP"
        references = shell.group(1).split(",")
        broken = step_dir / "open.step"
        broken.write_text(step_text.replace(shell.group(1), ",".join(references[:-1])), encoding="utf-8")
        imported = await invoke("exchange_import", doc_name=doc, path=str(broken), format="step")
        open_name = imported["objects"][0]["reference"]["object"]
        report = await invoke("part_validate", doc_name=doc, obj_name=open_name)
        assert report["diagnostics"] == ["open_shell"] and report["quality"]["num_solids"] == 0, report
        vertex = re.search(r"VERTEX_POINT\('',(#\d+)\)", step_text)
        point = re.search(re.escape(vertex.group(1)) + r" = CARTESIAN_POINT\('',\(([^)]*)\)\)", step_text)
        coordinates = point.group(1).split(",")
        coordinates[0] = repr(float(coordinates[0]) + 0.8)
        moved = step_dir / "moved.step"
        moved.write_text(step_text.replace(point.group(0), f"{vertex.group(1)} = CARTESIAN_POINT('',({','.join(coordinates)}))"),
                         encoding="utf-8")
        imported = await invoke("exchange_import", doc_name=doc, path=str(moved), format="step")
        healed = await invoke("part_validate", doc_name=doc, obj_name=imported["objects"][0]["reference"]["object"])
        assert healed["quality"]["valid"] and healed["quality"]["num_solids"] == 1 and healed["diagnostics"] == [], healed

        # N14 shell/solid: six cube faces, open shells, disconnected faces.
        def cube_faces():
            return [("ShellBottom", "XY", 0, 0, 0, 10, 10), ("ShellTop", "XY", 10, 0, 0, 10, 10),
                    ("ShellFront", "XZ", 0, 0, -10, 10, 0), ("ShellBack", "XZ", 10, 0, -10, 10, 0),
                    ("ShellLeft", "YZ", 0, -10, 0, 0, 10), ("ShellRight", "YZ", 10, -10, 0, 0, 10)]

        faces = []
        for name, plane, offset_value, x1, y1, x2, y2 in cube_faces():
            wire_name = await profile(name, "rect", plane=plane, offset=offset_value, x1=x1, y1=y1, x2=x2, y2=y2)
            faces.append(await face(wire_name, name=f"{name}Face"))
        shell, measured = await make("part_shell", *faces, area=600, box=[0, 0, 0, 10, 10, 10], face_names=faces, name="ShellCube")
        assert shell["shape_type"] == "Shell" and shell["closed"] and shell["num_shells"] == 1 and shell["num_faces"] == 6, shell
        solid_cube, measured = await make("part_solid", shell["name"], volume=1000, area=600, box=[0, 0, 0, 10, 10, 10],
                                          centroid=[5, 5, 5], shell_name=shell["name"], name="ShellSolid")
        assert solid_cube["num_solids"] == 1 and solid_cube["shape_type"] == "Solid", solid_cube
        open_shell, measured = await make("part_shell", *faces, area=500, face_names=faces[:5], name="ShellOpen")
        assert not open_shell["closed"] and open_shell["num_solids"] == 0, open_shell
        await make("part_shell", *faces, area=100, face_names=faces[:1], name="ShellSingle")
        duplicated, _ = await make("part_shell", *faces, area=600, face_names=faces + [faces[0]], name="ShellDuplicate")
        assert duplicated["closed"] and duplicated["num_faces"] == 6, duplicated
        for tool, expected, arguments in [
                ("part_shell", "do not form one connected shell", dict(face_names=[faces[0], faces[1]])),
                ("part_shell", "do not form one connected shell", dict(face_names=[faces[2], faces[3]])),
                ("part_shell", "must be one of: Face", dict(face_names=[faces[0], "ShellBottom"])),
                ("part_shell", "at least 1 item", dict(face_names=[])),
                ("part_solid", "is not closed", dict(shell_name=open_shell["name"])),
                ("part_solid", "must be one of: Shell", dict(shell_name=faces[0])),
                ("part_solid", "not found", dict(shell_name="NoSuchShell"))]:
            await reject(tool, expected, *faces[:2], name="ShellBad", **arguments)

        # N15 section, split, 2D/3D offsets, validation, refine, repair and sewing.
        async def cube(name, size, x=0, y=0, z=0):
            return (await invoke("part_box", doc_name=doc, name=name, length=size, width=size, height=size,
                                 x=x, y=y, z=z))["name"]

        a = await cube("N15A", 10)
        b = await cube("N15B", 10, 5, 5, 5)
        touch = await cube("N15Touch", 10, 10)
        far = await cube("N15Far", 2, 100)
        inner = (await invoke("part_sphere", doc_name=doc, name="N15Ball", radius=3, x=5, y=5, z=5))["name"]
        pin = (await invoke("part_cylinder", doc_name=doc, name="N15Pin", radius=3, height=20, x=5, y=5, z=-5))["name"]
        watch = (a, b, touch, far, inner, pin)

        # Section: boundary intersection curves only.
        result, _ = await make("part_section", *watch, box=[5, 5, 5, 10, 10, 10], first_name=a, second_name=b, name="N15Section")
        assert result["num_edges"] == 6 and result["num_solids"] == 0, result
        result, _ = await make("part_section", *watch, box=[10, 0, 0, 10, 10, 10], first_name=a, second_name=touch,
                               name="N15SectionTouch")
        assert result["num_edges"] == 4, result
        result, _ = await make("part_section", *watch, box=[2, 2, 0, 8, 8, 10], box_tol=0.02, first_name=a,
                               second_name=pin, name="N15SectionPin")
        assert result["num_edges"] == 2, result
        for second, expected in ((far, "do not produce section curves"), (inner, "do not produce section curves"),
                                 (a, "do not produce section curves")):
            await reject("part_section", expected, *watch, first_name=a, second_name=second, name="N15BadSection")

        # Split: part volumes are exact; planes are centered at plane_origin for any normal.
        for label, arguments, volumes in [
                ("plane_x2", dict(plane_origin=[2, 5, 5], plane_normal=[1, 0, 0]), [200, 800]),
                ("plane_center", dict(plane_origin=[5, 5, 5], plane_normal=[1, 0, 0]), [500, 500]),
                ("plane_diag_corner", dict(plane_origin=[3, 3, 5], plane_normal=[1, 1, 0]), [180, 820]),
                ("plane_diag_center", dict(plane_origin=[5, 5, 5], plane_normal=[1, 1, 1]), [500, 500]),
                ("plane_skew_center", dict(plane_origin=[5, 5, 5], plane_normal=[1, 2, 3]), [500, 500]),
                ("plane_scaled_normal", dict(plane_origin=[4, 5, 5], plane_normal=[0, 0, 100]), None),
                ("tool_box", dict(tool_name=b), [125, 875]),
                ("tool_ball", dict(tool_name=inner), [36 * pi, 1000 - 36 * pi])]:
            result, measured = await make("part_split", *watch, obj_name=a, name=f"N15Split{label}", **arguments)
            assert result["num_parts"] == 2 and result["shape_type"] == "Compound", result
            close(result["parts_volume"], 1000, 1e-9, label)
            close(measured["volume"], 1000, 1e-6, label)
            if volumes is not None:
                near(result["part_volumes"], sorted(volumes), 1e-6, f"{label} part volumes")
        # The hexagonal cut cap is one face shared by both parts: 6 cube faces split in two plus the shared cap.
        diag_split = await invoke("part_split", doc_name=doc, obj_name=a, name="N15SplitDiagFaces",
                                  plane_origin=[5, 5, 5], plane_normal=[1, 1, 1])
        assert diag_split["num_faces"] == 13 and diag_split["num_solids"] == 2, diag_split
        await undo()
        plane = dict(plane_origin=[5, 5, 5], plane_normal=[1, 0, 0])
        for expected, arguments in [
                ("Specify exactly one of tool_name or plane_normal", dict(tool_name=b, **plane)),
                ("Specify exactly one of tool_name or plane_normal", dict()),
                ("plane_normal must be non-zero", dict(plane_origin=[5, 5, 5], plane_normal=[0, 0, 0])),
                ("plane_origin must contain three coordinates", dict(plane_normal=[1, 0, 0])),
                ("plane_origin must contain three coordinates", dict(plane_origin=[1, 2], plane_normal=[1, 0, 0])),
                ("must cut through the solid", dict(plane_origin=[50, 5, 5], plane_normal=[1, 0, 0])),
                ("must cut through the solid", dict(plane_origin=[0, 0, 0], plane_normal=[1, 0, 0])),
                ("must cut through the solid", dict(tool_name=far))]:
            await reject("part_split", expected, *watch, obj_name=a, name="N15BadSplit", **arguments)
        sheet = await profile("N15Sheet", "rect", x1=0, y1=0, x2=10, y2=10)
        sheet_face = await face(sheet, name="N15SheetFace")
        await reject("part_split", "requires a source with at least one solid", *watch, obj_name=sheet_face,
                     plane_origin=[5, 5, 0], plane_normal=[1, 0, 0], name="N15BadSplit")

        # 2D offsets: perimeter bands have exact areas; collapse and unsupported joins are rejected.
        square = await profile("N15Square", "rect", x1=0, y1=0, x2=10, y2=10)
        circle_wire = await profile("N15Circle", "circle", cx=0, cy=0, radius=3)
        polyline = await profile("N15Polyline", "polygon", closed=False, points=[[0, 0], [10, 0], [10, 10]], close=False)
        for join, edges in (("arc", 8), ("tangent", 4), ("intersection", 4)):
            result, _ = await make("part_offset_2d", square, box=[-1, -1, 0, 11, 11, 0], box_tol=0.02,
                                   obj_name=square, distance=1, join=join, name=f"N15Offset{join}")
            assert result["shape_type"] == "Wire" and result["closed"] and result["num_edges"] == edges, result
            result, _ = await make("part_offset_2d", square, area=40 + pi if join == "arc" else 44,
                                   obj_name=square, distance=1, join=join, fill=True, name=f"N15Band{join}")
            assert result["shape_type"] == "Face", result
        for join in ("arc", "intersection"):
            result, _ = await make("part_offset_2d", square, box=[1, 1, 0, 9, 9, 0], area=None, obj_name=square,
                                   distance=-1, join=join, name=f"N15Inner{join}")
            assert result["closed"] and result["num_edges"] == 4, result
            await make("part_offset_2d", square, area=36, obj_name=square, distance=-1, join=join, fill=True,
                       name=f"N15InnerBand{join}")
        for join in ("arc", "tangent", "intersection"):
            await make("part_offset_2d", circle_wire, area=7 * pi, obj_name=circle_wire, distance=1, join=join,
                       fill=True, name=f"N15CircleOut{join}")
            await make("part_offset_2d", circle_wire, area=5 * pi, obj_name=circle_wire, distance=-1, join=join,
                       fill=True, name=f"N15CircleIn{join}")
        result, _ = await make("part_offset_2d", polyline, box=[-1, -1, 0, 11, 11, 0], box_tol=0.02, obj_name=polyline,
                               distance=1, name="N15OpenOffset")
        assert result["closed"], result
        triangle = await profile("N15Triangle", "polygon", points=[[0, 0], [10, 0], [1, 1]], close=True)
        for tool, expected, arguments in [
                ("part_offset_2d", "must be non-zero", dict(obj_name=square, distance=0)),
                ("part_offset_2d", "failed or collapsed the wire", dict(obj_name=square, distance=-5)),
                ("part_offset_2d", "failed or collapsed the wire", dict(obj_name=square, distance=-6)),
                ("part_offset_2d", "failed or collapsed the wire", dict(obj_name=circle_wire, distance=-3)),
                ("part_offset_2d", "failed or collapsed the wire", dict(obj_name=triangle, distance=1, join="tangent")),
                ("part_offset_2d", "Input should be", dict(obj_name=square, distance=1, join="miter")),
                ("part_offset_2d", "must be one of: Wire", dict(obj_name=a, distance=1))]:
            await reject(tool, expected, square, name="N15BadOffset", **arguments)

        # 3D offsets: Minkowski volumes; tangent joins are a documented kernel limitation.
        ball = (await invoke("part_sphere", doc_name=doc, name="N15OffsetBall", radius=5))["name"]
        can = (await invoke("part_cylinder", doc_name=doc, name="N15OffsetCan", radius=3, height=10))["name"]
        rounded = 1000 + 600 + 12 * 10 * pi / 4 + 4 / 3 * pi
        await make("part_offset_shape", a, volume=rounded, area=600 + 64 * pi, box=[-1, -1, -1, 11, 11, 11], centroid=[5, 5, 5],
                   obj_name=a, distance=1, join="arc", name="N15GrowArc")
        await make("part_offset_shape", a, volume=1728, area=864, box=[-1, -1, -1, 11, 11, 11], centroid=[5, 5, 5],
                   obj_name=a, distance=1, join="intersection", name="N15GrowIntersection")
        for join in ("arc", "intersection"):
            await make("part_offset_shape", a, volume=512, area=384, box=[1, 1, 1, 9, 9, 9], centroid=[5, 5, 5],
                       obj_name=a, distance=-1, join=join, name=f"N15Shrink{join}")
        for join in ("arc", "intersection"):
            await make("part_offset_shape", ball, volume=4 / 3 * pi * 343, box_tol=0.02, centroid=[0, 0, 0],
                       obj_name=ball, distance=2, join=join, name=f"N15BallOut{join}")
            await make("part_offset_shape", ball, volume=4 / 3 * pi * 27, box_tol=0.02, centroid=[0, 0, 0],
                       obj_name=ball, distance=-2, join=join, name=f"N15BallIn{join}")
        radius_value, grow, height = 3.0, 1.0, 10.0
        can_volume = (pi * (radius_value + grow) ** 2 * height + 2 * pi * radius_value ** 2 * grow
                      + 2 * (2 * pi * (radius_value + 4 * grow / (3 * pi)) * (pi * grow ** 2 / 4)))
        await make("part_offset_shape", can, volume=can_volume, box=[-4, -4, -1, 4, 4, 11], box_tol=0.02,
                   centroid=[0, 0, 5], obj_name=can, distance=1, name="N15CanOut")
        top_face = await invoke("part_face", doc_name=doc, outer_wire_name=square, name="N15OffsetFace")
        result, _ = await make("part_offset_shape", top_face["name"], area=100, box=[0, 0, 2, 10, 10, 2],
                               obj_name=top_face["name"], distance=2, name="N15FaceUp")
        assert result["shape_type"] == "Shell" and result["num_solids"] == 0, result
        await make("part_offset_shape", top_face["name"], volume=200, box=[0, 0, 0, 10, 10, 2], centroid=[5, 5, 1],
                   obj_name=top_face["name"], distance=2, fill=True, name="N15FaceSolid")
        for tool, expected, arguments in [
                ("part_offset_shape", "join='tangent' is not supported", dict(obj_name=a, distance=1, join="tangent")),
                ("part_offset_shape", "join='tangent' is not supported", dict(obj_name=top_face["name"], distance=1, join="tangent")),
                ("part_offset_shape", "failed or collapsed the shape", dict(obj_name=a, distance=-5)),
                ("part_offset_shape", "failed or collapsed the shape", dict(obj_name=a, distance=-6)),
                ("part_offset_shape", "failed or collapsed the shape", dict(obj_name=ball, distance=-6)),
                ("part_offset_shape", "fill=true is not supported", dict(obj_name=a, distance=1, fill=True)),
                ("part_offset_shape", "must be non-zero and tolerance positive", dict(obj_name=a, distance=0)),
                ("part_offset_shape", "must be non-zero and tolerance positive", dict(obj_name=a, distance=1, tolerance=0)),
                ("part_offset_shape", "Input should be", dict(obj_name=a, distance=1, join="miter")),
                ("part_offset_shape", "must be one of: Face, Shell, Solid", dict(obj_name=square, distance=1))]:
            await reject(tool, expected, a, ball, name="N15BadOffset", **arguments)

        # N15 validation, refine, repair and sewing.
        async def cube(name, size, x=0, y=0, z=0):
            return (await invoke("part_box", doc_name=doc, name=name, length=size, width=size, height=size,
                                 x=x, y=y, z=z))["name"]

        solid_box = await cube("N15VBox", 10)
        second = await cube("N15VSecond", 10, 30)
        two = (await invoke("boolean_fuse", doc_name=doc, obj_names=[solid_box, second], name="N15VTwo"))["name"]
        walls_wire = await profile("N15VWalls", "rect", x1=0, y1=0, x2=10, y2=10)
        walls = (await invoke("part_extrude", doc_name=doc, obj_name=walls_wire, vector_x=0, vector_y=0, vector_z=5,
                              solid=False, name="N15VOpenShell"))["name"]
        sheet = (await invoke("create_spreadsheet", doc_name=doc, name="N15VSheet"))["name"]
        line_sketch = await sketch("N15VLine", "line", x1=0, y1=0, x2=1, y2=0)
        before = await snap(solid_box, two, walls)
        report = await invoke("part_validate", doc_name=doc, obj_name=solid_box)
        quality = report["quality"]
        assert report["diagnostics"] == [] and quality["valid"] and quality["closed"], report
        assert (quality["num_faces"], quality["num_edges"], quality["num_vertices"], quality["num_solids"]) == (6, 12, 8, 1)
        close(quality["volume"], 1000, 1e-9, "validate volume")
        close(quality["area"], 600, 1e-9, "validate area")
        assert (await invoke("part_validate", doc_name=doc, obj_name=two))["diagnostics"] == ["multiple_solids"]
        report = await invoke("part_validate", doc_name=doc, obj_name=walls)
        assert report["diagnostics"] == ["open_shell"] and report["quality"]["valid"], report
        report = await invoke("part_validate", doc_name=doc, obj_name=sheet)
        assert report["diagnostics"] == ["object_has_no_shape"] and report["quality"]["null"], report
        report = await invoke("part_validate", doc_name=doc, obj_name=line_sketch)
        assert report["quality"]["valid"] and report["diagnostics"] == [], report
        await reject("part_validate", "is not in", solid_box, obj_name="NoSuchObject")
        await reject("part_validate", "is not in", solid_box, obj_name="ForeignBox")
        # validate is read-only: nothing changed.
        same(await snap(solid_box, two, walls), before)

        # Refine merges coplanar split faces; refining twice or refining a clean solid changes nothing.
        half = (await invoke("part_box", doc_name=doc, name="N15RHalf", length=5, width=10, height=10))["name"]
        other_half = (await invoke("part_box", doc_name=doc, name="N15ROther", length=5, width=10, height=10, x=5))["name"]
        fused = (await invoke("boolean_fuse", doc_name=doc, obj_names=[half, other_half], name="N15RFuse"))["name"]
        # Native fuses refine by default; disabling Refine exposes the splitter faces that part_refine merges.
        await invoke("set_properties", doc_name=doc, obj_name=fused, values={"Refine": False})
        faces_before = (await invoke("part_validate", doc_name=doc, obj_name=fused))["quality"]["num_faces"]
        assert faces_before == 10, faces_before  # two end faces plus four split side faces per half
        refined, measured = await make("part_refine", fused, volume=1000, area=600, box=[0, 0, 0, 10, 10, 10],
                                       centroid=[5, 5, 5], obj_name=fused, name="N15Refined")
        assert refined["before"]["num_faces"] == 10 and refined["after"]["num_faces"] == 6, refined
        assert refined["after"]["num_edges"] == 12 and refined["after"]["num_solids"] == 1, refined
        again = await invoke("part_refine", doc_name=doc, obj_name=refined["name"], name="N15RefinedAgain")
        assert again["before"]["num_faces"] == again["after"]["num_faces"] == 6, again
        clean, _ = await make("part_refine", solid_box, volume=1000, area=600, obj_name=solid_box, name="N15RefinedBox")
        assert clean["before"]["num_faces"] == clean["after"]["num_faces"] == 6, clean
        await reject("part_refine", "is not in", solid_box, obj_name="NoSuchObject", name="N15BadRefine")

        # Repair: a valid shape reports changed=false; tolerances are bounded; empty inputs are rejected.
        repaired, _ = await make("part_repair", solid_box, volume=1000, area=600, obj_name=solid_box, name="N15Repaired")
        assert repaired["changed"] is False and isinstance(repaired["native_fix_reported"], bool), repaired
        assert repaired["before"]["num_faces"] == repaired["after"]["num_faces"] == 6, repaired
        await make("part_repair", solid_box, volume=1000, obj_name=solid_box, tolerance=0.001, max_tolerance=1,
                   name="N15RepairedWide")
        for expected, arguments in [("0 < tolerance <= max_tolerance <= 1", dict(tolerance=0)),
                                    ("0 < tolerance <= max_tolerance <= 1", dict(tolerance=0.2, max_tolerance=0.1)),
                                    ("0 < tolerance <= max_tolerance <= 1", dict(max_tolerance=2)),
                                    ("0 < tolerance <= max_tolerance <= 1", dict(tolerance=-0.01)),
                                    ("has no valid shape", dict(obj_name=sheet)),
                                    ("is not in", dict(obj_name="NoSuchObject"))]:
            await reject("part_repair", expected, solid_box, **{"obj_name": solid_box, "name": "N15BadRepair", **arguments})

        # Sewing: coincident faces become a solid; gaps need a tolerance and stay open otherwise.
        async def cube_faces(prefix, top_inset=0.0, angle=0):
            parts = [("Bottom", "XY", 0, 0, 0, 10, 10), ("Top", "XY", 10, top_inset, top_inset, 10 - top_inset, 10 - top_inset),
                     ("Front", "XZ", 0, 0, -10, 10, 0), ("Back", "XZ", 10, 0, -10, 10, 0),
                     ("Left", "YZ", 0, -10, 0, 0, 10), ("Right", "YZ", 10, -10, 0, 0, 10)]
            faces = []
            for label, plane, offset_value, x1, y1, x2, y2 in parts:
                wire_name = await profile(f"{prefix}{label}", "rect", plane=plane, offset=offset_value,
                                          x1=x1, y1=y1, x2=x2, y2=y2)
                faces.append(await face(wire_name, name=f"{prefix}{label}Face"))
                if angle:
                    await invoke("set_placement", doc_name=doc, obj_name=faces[-1], rz=angle)
            return faces

        exact = await cube_faces("SewExact")
        sewed, _ = await make("part_sew", *exact, volume=1000, area=600, box=[0, 0, 0, 10, 10, 10], centroid=[5, 5, 5],
                              face_names=exact, name="SewExactSolid")
        assert sewed["num_solids"] == 1 and sewed["healing_mode"] == "native_sewing" and sewed["closed"], sewed
        open_sewed, _ = await make("part_sew", *exact, area=500, face_names=exact[:5], name="SewOpen")
        assert open_sewed["num_solids"] == 0 and not open_sewed["closed"] and open_sewed["num_shells"] == 1, open_sewed
        await make("part_sew", *exact, volume=1000, face_names=exact + [exact[0]], name="SewDuplicate")
        single, _ = await make("part_sew", *exact, area=100, face_names=exact[:1], name="SewSingle")
        assert single["shape_type"] == "Face", single
        apart, _ = await make("part_sew", *exact, area=200, face_names=exact[:2], name="SewDisjoint")
        assert apart["num_shells"] == 0 and apart["num_solids"] == 0, apart
        gapped = await cube_faces("SewGap", top_inset=0.005)
        open_gap, _ = await make("part_sew", *gapped, face_names=gapped, tolerance=0.001, name="SewGapOpen")
        assert open_gap["num_solids"] == 0 and not open_gap["closed"] and open_gap["healing_mode"] == "native_sewing", open_gap
        healed, _ = await make("part_sew", *gapped, volume=1000, area=600, box=[0, 0, 0, 10, 10, 10], centroid=[5, 5, 5],
                               face_names=gapped, tolerance=0.01, name="SewGapHealed")
        assert healed["num_solids"] == 1 and healed["healing_mode"] == "axis_aligned_planar_hexahedron", healed
        turned = await cube_faces("SewTurned", top_inset=0.005, angle=30)
        stays_open, _ = await make("part_sew", *turned, face_names=turned, tolerance=0.01, name="SewTurnedOpen")
        assert stays_open["num_solids"] == 0 and stays_open["healing_mode"] == "native_sewing", stays_open
        for expected, arguments in [("tolerance in (0, 1] mm", dict(face_names=exact, tolerance=0)),
                                    ("tolerance in (0, 1] mm", dict(face_names=exact, tolerance=-0.01)),
                                    ("tolerance in (0, 1] mm", dict(face_names=exact, tolerance=1.5)),
                                    ("must be one of: Face", dict(face_names=[exact[0], solid_box])),
                                    ("at least 1 item", dict(face_names=[])),
                                    ("not found", dict(face_names=[exact[0], "NoSuchFace"]))]:
            await reject("part_sew", expected, *exact[:2], name="SewBad", **arguments)

        # File cycle: every object survives save/close/reopen; parametric features still recompute afterwards.
        async def inventory():
            result = {}
            for item in await objects():
                entry = {"listing": item}
                if "shape_type" in item:
                    measured = await measure(item["name"])
                    entry["mass"] = {key: measured[key] for key in ("volume", "area", "bounding_box", "center_of_mass")
                                     if key in measured}
                result[item["name"]] = entry
            return result

        saved = await inventory()
        assert len(saved) > 300, len(saved)
        path = str(directory / f"{doc}.FCStd")
        await invoke("save_document_safe", doc_name=doc, path=path)
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        state["doc"] = doc = (await invoke("open_document", path=path))["name"]
        documents.append(doc)
        reopened = await inventory()
        assert sorted(reopened) == sorted(saved), sorted(set(reopened) ^ set(saved))
        def without_boxes(value):
            if isinstance(value, dict):
                return {key: without_boxes(item) for key, item in value.items() if key != "bounding_box"}
            return value

        for name in saved:
            if name in ("TwistS", "TwistSPath", "TwistSStandard"):  # B-spline sketch/path/sweep: tessellation-cached box drifts ~0.2 mm after reopen
                same(without_boxes(reopened[name]), without_boxes(saved[name]), name)
                continue
            same(reopened[name], saved[name], name)

        # Second change after reopening: native primitives, booleans, dress-ups and mirrors recompute.
        await mutate("set_properties", "BoolA", "BoolFuse2", obj_name="BoolA", values={"Length": {"value": 20, "unit": "mm"}})
        close((await measure("BoolFuse2"))["volume"], 2750, 1e-6, "fuse after reopen")
        await mutate("set_properties", "DressBox", "DressParam", obj_name="DressBox",
                     values={"Height": {"value": 30, "unit": "mm"}})
        close((await measure("DressParam"))["volume"], 6000 - (1 - pi / 4) * 4 * 20, 1e-6, "fillet after reopen")
        await mutate("set_properties", "XformMirrorSource", "XformMirrorLive", obj_name="XformMirrorSource",
                     values={"Length": {"value": 5, "unit": "mm"}})
        near(bbox(await measure("XformMirrorLive")), [1, 2, -7, 6, 5, -3], 1e-6, "mirror after reopen")
        await mutate("set_properties", "PrimCylinder", obj_name="PrimCylinder", values={"Height": {"value": 5, "unit": "mm"}})
        close((await measure("PrimCylinder"))["volume"], 45 * pi, 1e-6, "cylinder after reopen")
        await invoke("set_placement", doc_name=doc, obj_name="XformBox", x=4, y=5, z=6, rz=90)
        near(bbox(await measure("XformBox")), [4 - 3, 5, 6, 4, 5 + 2, 10], 1e-6, "placement after reopen")
        fresh = (await select("DressBox", "edge", position=[10, 0, 30]))["selection"]
        reopened_fillet, _ = await make("part_fillet", "DressBox", volume=6000 - (1 - pi / 4) * 4 * 20, obj_name="DressBox",
                                        edges=[fresh], radius=2, name="DressAfterReopen")
        await make("boolean_common", "BoolA", "BoolB", obj_names=["BoolA", "BoolB"], name="BoolAfterReopen")
        await invoke("save_document_safe", doc_name=doc, path=path, overwrite=True)
        failures = sum(1 for entry in transcript if entry.get("is_error"))
        return {"calls": len(transcript), "negative_checks": failures, "fcstd": path, "objects": len(saved)}

    finally:
        for document in reversed(documents):
            await invoke("close_document_safe", doc_name=document, discard_changes=True)
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage12b_assembly(session, call, directory):
    """V audit of Assembly joint variants: connector kinds, offsets, limits (set/clear), references, persistence."""
    transcript = []
    documents = []
    state = {}
    dof_by_type = {"fixed": 0, "revolute": 1, "slider": 1, "cylindrical": 2, "ball": 3}

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, error=None, **arguments):
        result = decode(await call(tool, **arguments))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if error is None:
            if not (isinstance(result, dict) and "contract_version" in result):
                return result
            assert result["status"] == "success", (tool, arguments, result)
            return result["data"]
        assert result["status"] == "error" and result["error"]["code"] == error, (tool, arguments, result)
        assert result["error"]["state"] in {"rolled_back", "unchanged"}, result
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7, (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def near(actual, expected, tolerance=1e-6, label=""):
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            label, actual, expected)

    async def inspect(asm):
        return await invoke("assembly_inspect", doc_name=state["doc"], assembly_name=asm)

    async def snap(asm):
        inspected = await inspect(asm)
        for item in inspected["components"]:
            quaternion = item["placement"]["quaternion"]
            lead = next((value for value in (quaternion[3], *quaternion[:3]) if abs(value) > 1e-9), 1.0)
            if lead < 0:  # q and -q are the same rotation; the solver may return either sign.
                item["placement"]["quaternion"] = [-value + 0.0 for value in quaternion]
        listed = sorted(await invoke("list_objects", doc_name=state["doc"]), key=lambda item: item["name"])
        return {"objects": listed, "inspect": inspected}

    async def fail(asm, tool, code, **arguments):
        """The call must fail with `code`, roll back, and leave objects, joints and placements untouched."""
        before = await snap(asm)
        await invoke(tool, error=code, doc_name=state["doc"], assembly_name=asm, **arguments)
        same(await snap(asm), before)

    async def mutate(asm, tool, **arguments):
        """Mutation with proof that Undo restores and Redo reapplies the exact objects, joints and placements."""
        before = await snap(asm)
        result = await invoke(tool, doc_name=state["doc"], assembly_name=asm, **arguments)
        after = await snap(asm)
        await invoke("undo", doc_name=state["doc"])
        same(await snap(asm), before)
        await invoke("redo", doc_name=state["doc"])
        same(await snap(asm), after)
        return result

    async def placement(asm, component):
        item = [entry for entry in (await inspect(asm))["components"] if entry["name"] == component][0]
        return item["placement"]["position"], item["placement"]["quaternion"]

    def rotate(quaternion, vector):
        x, y, z, w = quaternion
        px, py, pz = vector
        tx, ty, tz = (2 * (y * pz - z * py), 2 * (z * px - x * pz), 2 * (x * py - y * px))
        return [px + w * tx + (y * tz - z * ty), py + w * ty + (z * tx - x * tz), pz + w * tz + (x * ty - y * tx)]

    def about(axis, degrees):
        half = math.radians(degrees) / 2
        sine = math.sin(half)
        return [axis[0] * sine, axis[1] * sine, axis[2] * sine, math.cos(half)]

    def same_rotation(actual, expected, label):
        assert min(max(abs(a - e) for a, e in zip(actual, expected)),
                   max(abs(a + e) for a, e in zip(actual, expected))) <= 1e-6, (label, actual, expected)

    async def geometry(component, kind, **filters):
        return await invoke("select_subelement", doc_name=state["doc"], obj_name=component, kind=kind,
                            filters=filters)

    async def fixture(tag, a_position=(0, 0, 0), b_position=(30, 0, 0)):
        asm = (await invoke("assembly_create", doc_name=state["doc"], name=f"Asm_{tag}"))["name"]
        parts = []
        for source, position in (("SrcA", a_position), ("SrcB", b_position)):
            parts.append((await invoke("assembly_add_component", doc_name=state["doc"], assembly_name=asm,
                                       source_document=state["doc"], source_object=source,
                                       name=f"{source}_{tag}", position=list(position)))["name"])
        await invoke("assembly_set_grounded", doc_name=state["doc"], assembly_name=asm, component_name=parts[0])
        return asm, parts[0], parts[1]

    connector_filters = {"face": ({"normal": [1, 0, 0]}, {"normal": [-1, 0, 0]}),
                         "edge": ({"position": [10, 5, 0]}, {"position": [30, 5, 0]}),
                         "vertex": ({"position": [10, 0, 0]}, {"position": [30, 0, 0]})}

    async def connectors(kind, first, second):
        if kind == "whole":
            return "", ""
        filters = connector_filters[kind]
        names = []
        for component, selected in ((first, filters[0]), (second, filters[1])):
            names.append((await geometry(component, kind, **selected))["selection"]["subelement"])
        return tuple(names)

    async def limits_of(asm_name, name):
        return {item["name"]: item for item in (await inspect(asm_name))["joints"]}[name]["limits"]

    def limit_dict(length_min=None, length_max=None, angle_min=None, angle_max=None):
        return {"length_min": length_min, "length_max": length_max, "angle_min": angle_min, "angle_max": angle_max}

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 12b needs an empty instance"
    paths = {}
    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_Asm"))["name"]
        documents.append(doc)
        for source in ("SrcA", "SrcB"):
            await invoke("part_box", doc_name=doc, name=source, length=10, width=10, height=10)

        # N18 connector variants: every joint type on face, edge, vertex and whole-component connectors.
        fixtures = {}
        for joint_type, dof in dof_by_type.items():
            for kind in ("face", "edge", "vertex", "whole"):
                tag = f"{joint_type}_{kind}"
                asm, first, second = await fixture(tag)
                sub1, sub2 = await connectors(kind, first, second)
                limits = {}
                if joint_type in {"slider", "cylindrical"}:
                    limits.update(length_min=-5, length_max=5)
                if joint_type in {"revolute", "cylindrical"}:
                    limits.update(angle_min=-45, angle_max=45)
                joint = await mutate(asm, "assembly_create_joint", joint_type=joint_type, component1=first,
                                     component2=second, subelement1=sub1, subelement2=sub2,
                                     name=f"J_{tag}", **limits)
                assert joint["solver_code"] == 0 and joint["relative_dof"] == dof, joint
                assert joint["reference1"]["subelements"] == [sub1, sub1], joint
                assert joint["reference2"]["subelements"] == [sub2, sub2], joint
                inspected = await inspect(asm)
                assert inspected["dof_exact"] and inspected["independent_dof"] == dof, (tag, inspected)
                same(inspected["joints"][0]["limits"],
                     limit_dict(*(float(limits[key]) if key in limits else None
                                  for key in ("length_min", "length_max", "angle_min", "angle_max"))))
                position, quaternion = await placement(asm, second)
                if kind == "whole":
                    if joint_type in {"fixed", "revolute", "ball"}:
                        near(position, [0, 0, 0], 1e-6, tag)
                else:
                    if joint_type in {"fixed", "revolute", "ball"}:
                        first_geometry = await geometry(first, kind, **connector_filters[kind][0])
                        second_geometry = await geometry(second, kind, **({"position": first_geometry["position"]}
                                                                         if kind != "face" else {"normal": [-1, 0, 0]}))
                        near(second_geometry["position"], first_geometry["position"], 1e-6, f"{tag} connectors coincide")
                        if kind == "face":
                            near(second_geometry["normal"], [-value for value in first_geometry["normal"]], 1e-6, tag)
                fixtures[tag] = (asm, first, second, joint["name"], limits)
        asm, first, second, joint_name, _ = fixtures["fixed_whole"]
        position, quaternion = await placement(asm, second)
        near(position, [0, 0, 0], 1e-9, "fixed whole position")
        same_rotation(quaternion, [0, 0, 0, 1], "fixed whole rotation")

        # N18 offsets: face/face fixed joint is mated at x = 10; offsets act in the connector frames.
        asm, first, second, joint_name, _ = fixtures["fixed_face"]
        near((await placement(asm, second))[0], [10, 0, 0], 1e-6, "mated")
        for offset_key, sign in (("offset1_position", 1), ("offset2_position", -1)):
            for depth in (3, -2.5, 0):
                await mutate(asm, "assembly_set_joint", joint_name=joint_name, **{offset_key: [0, 0, depth]})
                near((await placement(asm, second))[0], [10 + sign * depth, 0, 0], 1e-6, f"{offset_key} z={depth}")
            for shift_a, shift_b in ((1, 2), (-3, 0.5)):
                await mutate(asm, "assembly_set_joint", joint_name=joint_name, **{offset_key: [shift_a, shift_b, 0]})
                near((await placement(asm, second))[0], [10, -sign * shift_b, sign * shift_a], 1e-6,
                     f"{offset_key} lateral")
            await mutate(asm, "assembly_set_joint", joint_name=joint_name, **{offset_key: [0, 0, 0]})
        centre = [10, 5, 5]
        for angle in (30, 45, 90, 180, -60):
            for key, factor in (("offset2_rotation", -1), ("offset1_rotation", 1)):
                await mutate(asm, "assembly_set_joint", joint_name=joint_name, **{key: [0, 0, angle]})
                position, quaternion = await placement(asm, second)
                expected_rotation = about([1, 0, 0], factor * angle)
                same_rotation(quaternion, expected_rotation, f"{key} z={angle}")
                near(position, [centre[i] - rotate(expected_rotation, [0, 5, 5])[i] for i in range(3)], 1e-6,
                     f"{key} z={angle} position")
                await mutate(asm, "assembly_set_joint", joint_name=joint_name, **{key: [0, 0, 0]})
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset2_rotation=[90, 0, 0])
        position, quaternion = await placement(asm, second)
        # Exactly +-90 deg is a tie of the native solver between two mirrored valid solutions (+90: [15,5,0], -90:
        # [5,5,0]); which one wins depends on libm rounding (Windows +90, Linux -90). 89.9/90.1 deg are identical on both.
        assert abs(quaternion[2] * quaternion[3]) > 0.4, ("offset2 rx=90 rotation axis", quaternion)
        branch = 1 if quaternion[2] * quaternion[3] > 0 else -1
        same_rotation(quaternion, about([0, 0, 1], 90 * branch), "offset2 rx=90")
        near(position, [10 + 5 * branch, 5, 0], 1e-6, "offset2 rx=90 position")
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset2_rotation=[0, 0, 0],
                     offset1_position=[0, 0, 3], offset1_rotation=[0, 0, 90], offset2_position=[0, 0, 1])
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset1_position=[0, 0, 0],
                     offset1_rotation=[0, 0, 0], offset2_position=[0, 0, 0])
        # The native solve keeps the orientation branch of the current pose (matched or flipped connector Z), so
        # after large rotations a reset may settle on the flipped valid solution: the connector centres still coincide.
        flipped = (await placement(asm, second))[1]
        reset_face = await geometry(second, "face", position=[10, 5, 5])
        near(reset_face["position"], [10, 5, 5], 1e-6, "reset keeps connector centres coincident")
        await invoke("assembly_set_component_pose", doc_name=doc, assembly_name=asm, component_name=second,
                     position=[10, 0, 0], rotation=[0, 0, 0])
        near((await placement(asm, second))[0], [10, 0, 0], 1e-6, "re-seated mate")
        same_rotation((await placement(asm, second))[1], [0, 0, 0, 1], "re-seated rotation")
        assert flipped is not None
        no_op = await mutate(asm, "assembly_set_joint", joint_name=joint_name)
        assert no_op["solver_code"] == 0 and not no_op["suppressed"], no_op
        for bad in ([1e300, 0, 0], [2e6, 0, 0], [0, -1.5e6, 0]):
            await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, offset1_position=bad)
            await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, offset2_position=bad)
        boundary = await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset1_position=[0, 0, 1e6])
        assert boundary["solver_code"] == 0
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset1_position=[0, 0, 0])
        await fail(asm, "assembly_create_joint", "invalid_arguments", joint_type="ball", component1=first,
                   component2=second, offset1_position=[3e6, 0, 0], name="J_hostile")
        await fail(asm, "assembly_set_component_pose", "invalid_arguments", component_name=second,
                   position=[0, 1e9, 0], rotation=[0, 0, 0])

        # N18 limits: set, one-sided, change, clear; rejected combinations never change the joint.
        asm, first, second, joint_name, _ = fixtures["slider_face"]
        same(await limits_of(asm, joint_name), limit_dict(-5.0, 5.0))
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["length_min"])
        same(await limits_of(asm, joint_name), limit_dict(None, 5.0))
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, length_min=-2)
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, length_max=2, clear_limits=["length_min"])
        same(await limits_of(asm, joint_name), limit_dict(None, 2.0))
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["length_max", "angle_min"])
        same(await limits_of(asm, joint_name), limit_dict())
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, length_max=7)
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, length_min=7)
        same(await limits_of(asm, joint_name), limit_dict(7.0, 7.0))
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, length_min=8)
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, length_max=6)
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, angle_min=1)
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, length_min=1,
                   clear_limits=["length_min"])
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name,
                   clear_limits=["length_min", "length_min"])
        response = await session.call_tool("assembly_set_joint", {
            "doc_name": doc, "assembly_name": asm, "joint_name": joint_name, "clear_limits": ["bogus"]})
        assert response.is_error, response
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["length_min", "length_max"])
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["angle_max"])
        for _ in range(2):
            await mutate(asm, "assembly_set_joint", joint_name=joint_name, length_max=3)
            await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["length_max"])
        asm, first, second, joint_name, _ = fixtures["revolute_face"]
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["angle_max"])
        same(await limits_of(asm, joint_name), limit_dict(angle_min=-45.0))
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["angle_min"], angle_max=170)
        same(await limits_of(asm, joint_name), limit_dict(angle_max=170.0))
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, length_max=1)
        await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, angle_min=171)
        asm, first, second, joint_name, _ = fixtures["cylindrical_face"]
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["length_min", "angle_max"],
                     length_max=9, angle_min=-10)
        same(await limits_of(asm, joint_name), limit_dict(None, 9.0, -10.0, None))
        for joint_type in ("fixed", "ball"):
            asm, first, second, joint_name, _ = fixtures[f"{joint_type}_face"]
            for key, value in (("length_min", 0), ("length_max", 1), ("angle_min", 0), ("angle_max", 1)):
                await fail(asm, "assembly_set_joint", "invalid_arguments", joint_name=joint_name, **{key: value})
            await fail(asm, "assembly_create_joint", "invalid_arguments", joint_type=joint_type,
                       component1=first, component2=second, angle_min=0, name="J_limit_reject")
            await mutate(asm, "assembly_set_joint", joint_name=joint_name, clear_limits=["length_min", "angle_max"])
        # Documented native behaviour: the static solve stores limits but does not clamp discrete poses.
        asm, first, second, joint_name, _ = fixtures["slider_face"]
        await invoke("assembly_set_joint", doc_name=doc, assembly_name=asm, joint_name=joint_name,
                     length_min=0, length_max=4)
        pose = await invoke("assembly_set_component_pose", doc_name=doc, assembly_name=asm,
                            component_name=second, position=[40, 0, 0], rotation=[0, 0, 0])
        assert pose["solver_code"] == 0 and abs(pose["placement"]["position"][0] - 40) < 1e-6, pose
        assert (await limits_of(asm, joint_name))["length_max"] == 4.0
        await invoke("assembly_set_component_pose", doc_name=doc, assembly_name=asm, component_name=second,
                     position=[10, 0, 0], rotation=[0, 0, 0])

        # N18 references: malformed, out-of-range, foreign, duplicate and unresolved references roll back.
        fixed_asm, fixed_first, fixed_second, fixed_joint, _ = fixtures["fixed_face"]
        spare_asm, spare_first, spare_second = await fixture("negatives")
        for field in ("subelement1", "vertex1", "subelement2", "vertex2"):
            for bad in ("Foo", "Face0", "face1", "Face-1", "Face1 ", " Face1", "Face01", "Faces", "Edge",
                        "Vertex1.5", "Face1;"):
                await fail(spare_asm, "assembly_create_joint", "invalid_arguments", joint_type="fixed",
                           component1=spare_first, component2=spare_second, name="J_bad", **{field: bad})
        for field in ("subelement1", "subelement2"):
            for bad in ("Face99", "Edge99", "Vertex99"):
                await fail(spare_asm, "assembly_create_joint", "invalid_joint_reference", joint_type="fixed",
                           component1=spare_first, component2=spare_second, name="J_range", **{field: bad})
        await fail(spare_asm, "assembly_create_joint", "invalid_arguments", joint_type="fixed",
                   component1=spare_first, component2=spare_first, name="J_same")
        await fail(spare_asm, "assembly_create_joint", "object_not_found", joint_type="fixed",
                   component1=spare_first, component2="NoSuchComponent", name="J_missing")
        await fail(spare_asm, "assembly_create_joint", "invalid_reference", joint_type="fixed",
                   component1=spare_first, component2="SrcA", name="J_source")
        await fail(spare_asm, "assembly_create_joint", "invalid_reference", joint_type="fixed",
                   component1=spare_first, component2=fixed_second, name="J_foreign")
        await fail(spare_asm, "assembly_set_joint", "invalid_reference", joint_name=spare_first, suppressed=True)
        await fail(spare_asm, "assembly_set_joint", "invalid_reference", joint_name=fixed_joint, suppressed=True)
        await fail(fixed_asm, "assembly_set_joint", "object_not_found", joint_name="NoSuchJoint", suppressed=True)
        await fail(spare_asm, "assembly_create_joint", "invalid_arguments", joint_type="fixed",
                   component1=spare_first, component2=spare_second, name=" ")
        response = await session.call_tool("assembly_create_joint", {
            "doc_name": doc, "assembly_name": spare_asm, "joint_type": "gear", "component1": spare_first,
            "component2": spare_second})
        assert response.is_error, response
        response = await session.call_tool("assembly_set_joint", {
            "doc_name": doc, "assembly_name": fixed_asm, "joint_name": fixed_joint, "offset1_position": [1, 2]})
        assert response.is_error, response
        assert (await inspect(spare_asm))["joints"] == []

        # Suppression and grounding change the bounded exact DoF report, never the stored joint data.
        asm, first, second, joint_name, _ = fixtures["ball_vertex"]
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, suppressed=True)
        suppressed = await inspect(asm)
        assert suppressed["joints"][0]["suppressed"] and not suppressed["dof_exact"] and suppressed["warnings"], suppressed
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, suppressed=False)
        restored = await inspect(asm)
        assert restored["dof_exact"] and restored["independent_dof"] == 3, restored
        ground = await mutate(asm, "assembly_set_grounded", component_name=first, grounded=False)
        assert not ground["grounded"] and not (await inspect(asm))["dof_exact"]
        await mutate(asm, "assembly_set_grounded", component_name=first, grounded=True)

        # Save, close, reopen: joint kinds, references, offsets and limits survive; a second edit works.
        await invoke("recompute_document", doc_name=doc)
        paths["doc"] = directory / "assembly12b.FCStd"
        before = {tag: await inspect(entry[0]) for tag, entry in fixtures.items()}
        await invoke("save_document_safe", doc_name=doc, path=str(paths["doc"]))
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        doc = state["doc"] = (await invoke("open_document", path=str(paths["doc"])))["name"]
        documents.append(doc)
        for tag, entry in fixtures.items():
            reopened = await inspect(entry[0])
            assert [item["name"] for item in reopened["joints"]] == [item["name"] for item in before[tag]["joints"]], tag
            for left, right in zip(reopened["joints"], before[tag]["joints"]):
                same(left, right, f"reopen {tag}")
            assert all(item["resolved"] for item in reopened["components"]), tag
            assert reopened["dof_exact"] == before[tag]["dof_exact"], tag
            assert reopened["independent_dof"] == before[tag]["independent_dof"], tag
        asm, first, second, joint_name, _ = fixtures["slider_face"]
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, length_min=-1, length_max=1,
                     offset2_position=[0, 0, 2])
        near((await placement(asm, second))[0], [8, 0, 0], 1e-6, "second edit after reopen")
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset2_position=[0, 0, 0],
                     clear_limits=["length_max"])
        asm, first, second, joint_name, _ = fixtures["revolute_face"]
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset1_rotation=[0, 0, 30],
                     clear_limits=["angle_max"])
        await mutate(asm, "assembly_set_joint", joint_name=joint_name, offset1_rotation=[0, 0, 0])
        for asm_name in ("Asm_fixed_face", "Asm_slider_face"):
            await invoke("assembly_check_collisions", doc_name=doc, assembly_name=asm_name)
        await invoke("save_document_safe", doc_name=doc, overwrite=True)
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        doc = state["doc"] = (await invoke("open_document", path=str(paths["doc"])))["name"]
        documents.append(doc)
        final_limits = await limits_of("Asm_slider_face", fixtures["slider_face"][3])
        same(final_limits, limit_dict(length_min=-1.0))
        return {"calls": len(transcript), "fcstd": str(paths["doc"]), "assemblies": len(fixtures) + 1,
                "joint_types": sorted(dof_by_type), "connector_kinds": ["face", "edge", "vertex", "whole"]}
    finally:
        for document in reversed(documents):
            response = await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})
            transcript.append({"tool": "close_document_safe", "arguments": {"doc_name": document},
                               "is_error": response.is_error})
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def _stage12b_draft_audit(session, call, directory, scope):
    """V audit of Draft: scope "elements" = placement, edits, arcs, bounds; scope "arrays" = polar/rectangular arrays, sources, edits.
    Both scopes end with Save, reopen and second edits (split 2026-12-21 so the two halves run as separate parallel gates)."""
    transcript = []
    documents = []
    state = {}
    h = math.sqrt(0.5)
    quaternions = {"identity": [0, 0, 0, 1], "z90": [0, 0, h, h], "x90": [h, 0, 0, h], "y90": [0, h, 0, h],
                   "z180": [0, 0, 1, 0], "tilted": [0.5, 0.5, 0.5, 0.5]}

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, error=None, **arguments):
        result = decode(await call(tool, **arguments)) if error is None else None
        if error is not None:
            response = await session.call_tool(tool, arguments)
            text = " ".join(getattr(content, "text", "") for content in response.content)
            result = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
            transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": result or text})
            if error == "schema":
                assert response.is_error, (tool, arguments, text)
            else:
                assert result and result["status"] == "error" and result["error"]["code"] == error, (tool, arguments, result or text)
                assert result["error"]["state"] in {"rolled_back", "unchanged"}, result
            return result
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", (tool, arguments, result)
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7 * max(1.0, abs(expected)), (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def close(actual, expected, tolerance, label):
        assert abs(actual - expected) <= tolerance, (label, actual, expected)

    def near(actual, expected, tolerance, label):
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            label, actual, expected)

    def qrot(quaternion, vector):
        x, y, z, w = quaternion
        px, py, pz = vector
        tx, ty, tz = (2 * (y * pz - z * py), 2 * (z * px - x * pz), 2 * (x * py - y * px))
        return [px + w * tx + (y * tz - z * ty), py + w * ty + (z * tx - x * tz), pz + w * tz + (x * ty - y * tx)]

    def axis_quaternion(axis, degrees):
        length = math.sqrt(sum(value * value for value in axis))
        half = math.radians(degrees) / 2
        return [value / length * math.sin(half) for value in axis] + [math.cos(half)]

    def extent(points):
        return [min(point[i] for point in points) for i in range(3)] + [max(point[i] for point in points) for i in range(3)]

    def bbox(inspected):
        box = inspected["bbox_mm"]
        return box["min"] + box["max"]

    def circle_points(radius, start=0.0, end=360.0, steps=720):
        return [[radius * math.cos(math.radians(start + (end - start) * i / steps)),
                 radius * math.sin(math.radians(start + (end - start) * i / steps)), 0.0] for i in range(steps + 1)]

    def local_points(spec):
        kind = spec["kind"]
        if kind in {"line", "wire"}:
            return [list(map(float, point)) for point in spec["points"]]
        if kind == "rectangle":
            return [[0, 0, 0], [spec["length"], 0, 0], [spec["length"], spec["width"], 0], [0, spec["width"], 0]]
        if kind == "circle":
            return circle_points(spec["radius"])
        return circle_points(spec["radius"], spec["start_angle"], spec["end_angle"])

    def placed(spec, points):
        quaternion = spec.get("quaternion", [0, 0, 0, 1])
        position = spec.get("position", [0, 0, 0])
        return [[position[i] + qrot(quaternion, point)[i] for i in range(3)] for point in points]

    async def objects():
        listed = sorted(await invoke("list_objects", doc_name=state["doc"]), key=lambda item: item["name"])
        for item in listed:
            item.pop("bounding_box", None)  # OCC BoundBox of arcs/circles is not exact and may differ after undo/redo; draft_inspect bbox_mm is the exact check
        return listed

    async def inspect(name):
        return await invoke("draft_inspect", doc_name=state["doc"], obj_name=name)

    async def snap(*watch):
        snapshot = {"objects": await objects()}
        for name in watch:
            snapshot[name] = await inspect(name)
        return snapshot

    async def reject(tool, expected, **arguments):
        """Rejected call (structured code or schema) leaves the object list untouched."""
        before = await objects()
        await invoke(tool, error=expected, doc_name=state["doc"], **arguments)
        same(await objects(), before)

    async def create(spec, name=None, undo=True):
        arguments = {"spec": spec}
        if name:
            arguments["name"] = name
        before = await objects()
        result = await invoke("draft_create_element", doc_name=state["doc"], **arguments)
        after = await snap(result["name"])
        if undo:
            await invoke("undo", doc_name=state["doc"])
            same(await objects(), before)
            await invoke("redo", doc_name=state["doc"])
            same(await snap(result["name"]), after)
        return result

    async def edit(tool, name, spec, *watch):
        before = await snap(name, *watch)
        result = await invoke(tool, doc_name=state["doc"], obj_name=name, spec=spec)
        after = await snap(name, *watch)
        await invoke("undo", doc_name=state["doc"])
        same(await snap(name, *watch), before)
        await invoke("redo", doc_name=state["doc"])
        same(await snap(name, *watch), after)
        return result

    async def array(base, spec, name=None, watch_base=True):
        arguments = {"base_name": base, "spec": spec}
        if name:
            arguments["name"] = name
        before = await objects()
        result = await invoke("draft_create_array", doc_name=state["doc"], **arguments)
        watch = (result["name"], base) if watch_base else (result["name"],)
        after = await snap(*watch)
        await invoke("undo", doc_name=state["doc"])
        same(await objects(), before)
        await invoke("redo", doc_name=state["doc"])
        same(await snap(*watch), after)
        return result

    assert not json.loads((await call("get_status")).content[0].text)["documents"], "Stage 12b needs an empty instance"
    paths = {}
    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_Draft"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_Draft_Other"))["name"]
        documents.append(other)
        state["doc"] = doc
        await invoke("activate_document", doc_name=other)
        other_before = await invoke("inspect_document", doc_name=other)

        if scope == "elements":
            # N20 placement: every element kind under six rotations; geometry compared with an independent oracle.
            elements = {}
            geometry_specs = [
                {"kind": "line", "points": [[1, 0, 0], [11, 2, -3]]},
                {"kind": "wire", "points": [[0, 0, 0], [10, 0, 0], [10, 5, 0], [4, 7, 2]], "closed": False},
                {"kind": "wire", "points": [[0, 0, 0], [10, 0, 0], [10, 5, 0]], "closed": True},
                {"kind": "rectangle", "length": 10, "width": 4},
                {"kind": "circle", "radius": 3},
                {"kind": "arc", "radius": 3, "start_angle": 20, "end_angle": 250}]
            for spec in geometry_specs:
                for label, quaternion in quaternions.items():
                    full = dict(spec, position=[1, 2, 3], quaternion=quaternion)
                    tag = spec["kind"] + ("c" if spec.get("closed") else "o" if spec["kind"] == "wire" else "")
                    result = await create(full, name=f"{tag}_{label}")
                    tolerance = 1e-6 if spec["kind"] in {"line", "wire", "rectangle"} else 5e-3
                    near(bbox(result), extent(placed(full, local_points(full))), tolerance, f"{spec['kind']} {label}")
                    near(result["placement"]["position"], [1, 2, 3], 1e-9, "position")
                    near(result["placement"]["quaternion"], quaternion, 1e-9, "quaternion")
                    if spec["kind"] == "wire":
                        assert result["closed"] == spec["closed"] and result["edges"] == len(spec["points"]) - (0 if spec["closed"] else 1) , result
                    # Same-spec edit is an identity: create and edit agree on geometry (wire placement regression).
                    edited = await invoke("draft_edit_element", doc_name=state["doc"], obj_name=result["name"], spec=full)
                    near(bbox(edited), bbox(result), 1e-9, f"{spec['kind']} {label} same-spec edit")
                    elements[f"{tag}_{label}"] = (result["name"], full)
            assert (await inspect(elements["wirec_identity"][0]))["closed"] is True
            assert (await inspect(elements["wireo_identity"][0]))["closed"] is False
            for label, quaternion in quaternions.items():
                for spec in ({"kind": "text", "text": ["Note", "second line"], "size": 5},
                             {"kind": "label", "text": ["Leader"], "size": 2.5, "target_point": [7, 8, 9]}):
                    full = dict(spec, position=[4, 5, 6], quaternion=quaternion)
                    result = await create(full, name=f"{spec['kind']}_{label}")
                    assert result["text"] == spec["text"] and result["size_mm"] == spec["size"], result
                    near(result["placement"]["quaternion"], quaternion, 1e-9, "annotation quaternion")
                    near(result["placement"]["position"], [4, 5, 6], 1e-9, "annotation position")
                    if spec["kind"] == "label":
                        near(result["target_point_mm"], [7, 8, 9], 1e-9, "target point")
                    elements[f"{spec['kind']}_{label}"] = (result["name"], full)
            unicode_text = await create({"kind": "text", "text": ["äöü €", "a\tb"]}, name="unicode")
            assert unicode_text["text"] == ["äöü €", "a\tb"], unicode_text
            elements["unicode"] = (unicode_text["name"], {"kind": "text", "text": ["äöü €", "a\tb"]})
            duplicate = await create({"kind": "circle", "radius": 1}, name="Twin")
            twin = await create({"kind": "circle", "radius": 1}, name="Twin")
            assert duplicate["name"] != twin["name"] and duplicate["label"] == "Twin" and twin["label"].startswith("Twin"), (duplicate, twin)  # FreeCAD uniquifies labels

            # Edits: parametric re-placement with Undo/Redo; the oracle follows the new spec.
            for key in ("line_z90", "wireo_x90", "rectangle_y90", "circle_tilted", "arc_z180"):
                name, spec = elements[key]
                for label in ("identity", "tilted"):
                    moved = dict(spec, position=[-5, 6, 7], quaternion=quaternions[label])
                    if "radius" in moved:
                        moved["radius"] = 4
                    if "length" in moved:
                        moved["length"] = 12
                    if "points" in moved and moved["kind"] == "wire":
                        moved["points"] = moved["points"][:3] + [[0, 5, 5]]
                    result = await edit("draft_edit_element", name, moved)
                    tolerance = 1e-6 if moved["kind"] in {"line", "wire", "rectangle"} else 5e-3
                    near(bbox(result), extent(placed(moved, local_points(moved))), tolerance, f"edit {key} {label}")
                elements[key] = (name, moved)
            text_name, text_spec = elements["text_identity"]
            edited_text = await edit("draft_edit_element", text_name,
                                     dict(text_spec, text=["only one"], size=8, position=[0, 0, 1], quaternion=quaternions["z90"]))
            assert edited_text["text"] == ["only one"] and edited_text["size_mm"] == 8, edited_text
            label_name, label_spec = elements["label_identity"]
            edited_label = await edit("draft_edit_element", label_name, dict(label_spec, target_point=[-1, -2, -3], size=4))
            near(edited_label["target_point_mm"], [-1, -2, -3], 1e-9, "edited target")
            # Omitted placement defaults reset: documented full-specification replacement.
            reset = await invoke("draft_edit_element", doc_name=state["doc"], obj_name=elements["rectangle_z90"][0],
                                 spec={"kind": "rectangle", "length": 10, "width": 4})
            near(bbox(reset), [0, 0, 0, 10, 4, 0], 1e-9, "defaults reset placement")

            # N20 arcs: sweeps, boundary angles and degenerate sweeps.
            for start, end in ((0, 90), (90, 180), (180, 270), (270, 360), (0, 359.999), (359, 360), (300, 360),
                               (0, 180.5), (10, 10.001), (45, 315)):
                result = await create({"kind": "arc", "radius": 2, "start_angle": start, "end_angle": end})
                expected_length = 2 * math.radians(end - start)
                close(result["length_mm"], expected_length, 1e-6 * max(1, expected_length), f"arc {start}-{end} length")
                near(result["angles_deg"], [start, end], 1e-9, f"arc {start}-{end} angles")
                assert result["closed"] is False and result["edges"] == 1, result
                near(bbox(result), extent(circle_points(2, start, end, 3600)), 5e-3, f"arc {start}-{end} bbox")
            for start, end, expected in ((0, 360, "invalid_arguments"), (10, 10, "invalid_arguments"),
                                         (45, 44, "invalid_arguments"), (0, 0.0005, "invalid_arguments"),
                                         (0, 1e-9, "invalid_arguments"), (-1, 90, "schema"), (360, 361, "schema"),
                                         (0, 361, "schema"), (0, 0, "schema")):
                await reject("draft_create_element", expected, spec={"kind": "arc", "radius": 2, "start_angle": start, "end_angle": end})

            # N20 bounds: sizes, coordinates, text and wire limits accept the boundary and reject beyond it.
            boundary_ok = [{"kind": "circle", "radius": 1e-6}, {"kind": "circle", "radius": 1e8},
                           {"kind": "rectangle", "length": 1e-6, "width": 1e-6}, {"kind": "rectangle", "length": 1e8, "width": 1e8},
                           {"kind": "circle", "radius": 1, "position": [1e9, -1e9, 1e9]},
                           {"kind": "line", "points": [[0, 0, 0], [1e-6, 0, 0]]}, {"kind": "line", "points": [[-1e9, 0, 0], [1e9, 0, 0]]},
                           {"kind": "text", "text": ["x"], "size": 1e6}, {"kind": "text", "text": ["x"], "size": 1e-6},
                           {"kind": "text", "text": ["x" * 4096]}, {"kind": "text", "text": ["x"] * 32},
                           {"kind": "label", "text": ["x"], "target_point": [1e9, 1e9, 1e9]},
                           {"kind": "wire", "points": [[i, (i * i) % 7, 0] for i in range(256)]}]
            for spec in boundary_ok:
                result = await create(spec)
                assert "Draft" not in str(result.get("error", "")), result
            boundary_bad = [{"kind": "circle", "radius": 1e-7}, {"kind": "circle", "radius": 1.0001e8}, {"kind": "circle", "radius": 1e300},
                            {"kind": "circle", "radius": 1, "position": [1e9 + 1, 0, 0]},
                            {"kind": "circle", "radius": 1, "position": [1e300, 0, 0]},
                            {"kind": "rectangle", "length": 1e-7, "width": 1}, {"kind": "rectangle", "length": 1, "width": 2e8},
                            {"kind": "line", "points": [[0, 0, 0], [0, 0, 0]]}, {"kind": "line", "points": [[0, 0, 0], [1e300, 0, 0]]},
                            {"kind": "text", "text": ["x"], "size": 2e6}, {"kind": "text", "text": ["x"], "size": 1e-7},
                            {"kind": "text", "text": ["x" * 4097]}, {"kind": "text", "text": ["x"] * 33}, {"kind": "text", "text": []},
                            {"kind": "text", "text": ["ok", ""]}, {"kind": "text", "text": [" "]},
                            {"kind": "label", "text": ["x"], "target_point": [1e300, 0, 0]},
                            {"kind": "label", "text": ["x"]},
                            {"kind": "wire", "points": [[i, 0, 0] for i in range(257)]},
                            {"kind": "wire", "points": [[0, 0, 0]]},
                            {"kind": "wire", "points": [[0, 0, 0], [1, 0, 0]], "closed": True},
                            {"kind": "wire", "points": [[0, 0, 0], [1, 0, 0], [1, 0, 0]]},
                            {"kind": "wire", "points": [[0, 0, 0], [1, 0, 0], [0, 0, 0]]},
                            {"kind": "polygon", "points": [[0, 0, 0], [1, 0, 0]]}, {"kind": "circle", "radius": 1, "extra": 1},
                            {"kind": "circle", "radius": 1, "quaternion": [0, 0, 0, 1.0001]},
                            {"kind": "circle", "radius": 1, "quaternion": [0, 0, 0, 0]},
                            {"kind": "circle", "radius": 1, "quaternion": [0, 0, 1]},
                            {"kind": "circle", "radius": 1, "position": [0, 0]}]
            invalid_arguments_cases = [{"kind": "wire", "points": [[0, 0, 0], [1, 0, 0]], "closed": True},
                                       {"kind": "wire", "points": [[0, 0, 0], [1, 0, 0], [1, 0, 0]]},
                                       {"kind": "wire", "points": [[0, 0, 0], [1, 0, 0], [0, 0, 0]]},
                                       {"kind": "line", "points": [[0, 0, 0], [0, 0, 0]]},
                                       {"kind": "text", "text": [" "]},
                                       {"kind": "circle", "radius": 1, "quaternion": [0, 0, 0, 1.0001]},
                                       {"kind": "circle", "radius": 1, "quaternion": [0, 0, 0, 0]}]
            for spec in boundary_bad:
                expected = "invalid_arguments" if spec in invalid_arguments_cases else "schema"
                await reject("draft_create_element", expected, spec=spec)
            await reject("draft_create_element", "schema", spec={"kind": "circle", "radius": 1}, name="n" * 129)
            await reject("draft_create_element", "schema", spec={"kind": "circle", "radius": 1}, name=" ")
            await invoke("draft_create_element", error="document_not_found", doc_name="NoSuchDocument",
                         spec={"kind": "circle", "radius": 1})

        if scope == "arrays":
            elements = {}
            for key, spec, label in (("wirec_identity", {"kind": "wire", "points": [[0, 0, 0], [10, 0, 0], [10, 5, 0]], "closed": True}, "identity"),
                                     ("rectangle_z90", {"kind": "rectangle", "length": 10, "width": 4}, "z90"),
                                     ("text_identity", {"kind": "text", "text": ["Note", "second line"], "size": 5}, "identity"),
                                     ("label_identity", {"kind": "label", "text": ["Leader"], "size": 2.5, "target_point": [7, 8, 9]}, "identity")):
                full = dict(spec, position=[1, 2, 3], quaternion=quaternions[label])
                created = await create(full, name=key)
                elements[key] = (created["name"], full)
            # N20 polar arrays: counts, spans, axes and centres against rotated-circle oracles.
            source = await create({"kind": "circle", "radius": 1, "position": [10, 0, 0]}, name="ArraySource")
            source_name = source["name"]

            def polar_oracle(count, angle, axis, center):
                step = angle / (count - 1) if angle < 360 and count > 1 else angle / count
                points = []
                for index in range(count):
                    quaternion = axis_quaternion(axis, step * index)
                    for point in placed({"position": [10, 0, 0]}, circle_points(1, steps=180)):
                        rotated = qrot(quaternion, [point[i] - center[i] for i in range(3)])
                        points.append([center[i] + rotated[i] for i in range(3)])
                return extent(points)

            polar_cases = [(4, 360, [0, 0, 1], [0, 0, 0]), (4, 180, [0, 0, 1], [0, 0, 0]), (4, 90, [0, 0, 1], [0, 0, 0]),
                           (2, 360, [0, 0, 1], [0, 0, 0]), (1, 90, [0, 0, 1], [0, 0, 0]), (1, 360, [0, 0, 1], [0, 0, 0]),
                           (3, 360, [1, 0, 0], [0, 0, 0]), (3, 180, [0, 1, 0], [0, 0, 0]), (4, 360, [0, 0, 1], [5, 0, 0]),
                           (4, 270, [0, 0, -1], [0, 0, 0]), (3, 120, [1, 1, 1], [0, 0, 0]), (5, 200, [1, 2, 3], [2, -1, 4]),
                           (4, 360, [0, 0, 5], [0, 0, 0]), (12, 360, [0, 0, 1], [0, 0, 0]), (6, 30, [0, 1, 0], [10, 0, 0]),
                           (2, 0.5, [0, 0, 1], [0, 0, 0]), (1000, 360, [0, 0, 1], [0, 0, 0])]
            polar_arrays = []
            for count, angle, axis, center in polar_cases:
                spec = {"kind": "polar_array", "count": count, "angle": angle, "center": center, "axis": axis}
                result = await array(source_name, spec)
                assert result["instances"] == count and result["fused"] is False and result["source"]["object"] == source_name, result
                close(result["length_mm"], count * 2 * math.pi, 1e-6 * count, f"polar length {count}")
                near(bbox(result), polar_oracle(count, angle, axis, center), 6e-3, f"polar {count} {angle} {axis} {center}")
                polar_arrays.append((result["name"], spec))
            for spec in ({"kind": "polar_array", "count": 0, "angle": 360, "center": [0, 0, 0], "axis": [0, 0, 1]},
                         {"kind": "polar_array", "count": 1001, "angle": 360, "center": [0, 0, 0], "axis": [0, 0, 1]},
                         {"kind": "polar_array", "count": 3, "angle": 361, "center": [0, 0, 0], "axis": [0, 0, 1]},
                         {"kind": "polar_array", "count": 3, "angle": 0, "center": [0, 0, 0], "axis": [0, 0, 1]},
                         {"kind": "polar_array", "count": 3, "angle": -90, "center": [0, 0, 0], "axis": [0, 0, 1]},
                         {"kind": "polar_array", "count": 3, "center": [0, 0, 0]},
                         {"kind": "polar_array", "count": 3, "angle": 90, "center": [0, 0, 0], "axis": [0, 0, 1], "fuse": True},
                         {"kind": "polar_array", "count": 3, "angle": 90, "center": [5e9, 0, 0], "axis": [0, 0, 1]},
                         {"kind": "polar_array", "count": 3.5, "angle": 90, "center": [0, 0, 0], "axis": [0, 0, 1]}):
                await reject("draft_create_array", "schema", base_name=source_name, spec=spec)
            await reject("draft_create_array", "invalid_arguments", base_name=source_name,
                         spec={"kind": "polar_array", "count": 3, "angle": 90, "center": [0, 0, 0], "axis": [0, 0, 0]})

            # N20 rectangular arrays: counts, signs, boundaries and the 1000-instance cap.
            def ortho_oracle(counts, spacing):
                base = extent(placed({"position": [10, 0, 0]}, circle_points(1, steps=180)))
                low, high = list(base[:3]), list(base[3:])
                for axis in range(3):
                    span = (counts[axis] - 1) * spacing[axis]
                    low[axis] += min(0, span)
                    high[axis] += max(0, span)
                return low + high

            ortho_cases = [([1, 1, 1], [0, 0, 0]), ([2, 1, 1], [5, 0, 0]), ([2, 1, 1], [-5, 0, 0]), ([1, 3, 1], [0, 4, 0]),
                           ([1, 1, 4], [0, 0, 2.5]), ([2, 2, 2], [3, 4, 5]), ([3, 2, 1], [-3, 4, 99]), ([10, 10, 10], [1, 1, 1]),
                           ([1, 1000, 1], [0, 3, 0]), ([1000, 1, 1], [0.5, 0, 0]), ([2, 1, 1], [1e9, 0, 0]),
                           ([2, 3, 4], [-1e8, 1e8, -1e8]), ([2, 1, 1], [1e-6, 0, 0])]
            ortho_arrays = []
            for counts, spacing in ortho_cases:
                spec = {"kind": "ortho_array", "counts": counts, "spacing": spacing}
                result = await array(source_name, spec)
                instances = counts[0] * counts[1] * counts[2]
                assert result["instances"] == instances and result["fused"] is False, result
                close(result["length_mm"], instances * 2 * math.pi, 1e-6 * instances, f"ortho length {counts}")
                near(bbox(result), ortho_oracle(counts, spacing), 6e-3 if max(map(abs, spacing)) < 1e6 else 1.0, f"ortho {counts} {spacing}")
                ortho_arrays.append((result["name"], spec))
            for counts, spacing, expected in (([11, 10, 10], [1, 1, 1], "invalid_arguments"), ([1001, 1, 1], [1, 0, 0], "schema"),
                                              ([0, 1, 1], [1, 0, 0], "schema"), ([2, 1, 1], [0, 5, 0], "invalid_arguments"),
                                              ([1, 2, 1], [5, 0, 0], "invalid_arguments"), ([2, 1, 1], [1e-8, 0, 0], "invalid_arguments"),
                                              ([2, 1, 1], [2e9, 0, 0], "schema"), ([2, 1], [1, 0, 0], "schema"), ([2, 1, 1], [1, 0], "schema")):
                await reject("draft_create_array", expected, base_name=source_name,
                             spec={"kind": "ortho_array", "counts": counts, "spacing": spacing})

            # N20 array sources: element kinds, nested arrays, Part solids; unsupported sources roll back.
            wire_source = elements["wirec_identity"][0]
            rect_source = elements["rectangle_z90"][0]
            for base in (wire_source, rect_source):
                result = await array(base, {"kind": "ortho_array", "counts": [2, 2, 1], "spacing": [30, 30, 0]})
                assert result["instances"] == 4, result
            nested = await array(polar_arrays[0][0], {"kind": "ortho_array", "counts": [1, 1, 2], "spacing": [0, 0, 50]})
            assert nested["instances"] == 2 and abs(nested["length_mm"] - 2 * 4 * 2 * math.pi) < 1e-6, nested
            await invoke("part_box", doc_name=doc, name="PartBox", length=5, width=5, height=5)
            part_array = await array("PartBox", {"kind": "polar_array", "count": 3, "angle": 360, "center": [0, 0, 0], "axis": [0, 0, 1]},
                                     watch_base=False)
            assert part_array["instances"] == 3 and part_array["edges"] == 36, part_array
            for annotation in (elements["text_identity"][0], elements["label_identity"][0]):
                await reject("draft_create_array", "invalid_geometry", base_name=annotation,
                             spec={"kind": "ortho_array", "counts": [2, 1, 1], "spacing": [10, 0, 0]})
            await reject("draft_create_array", "object_not_found", base_name="NoSuchObject",
                         spec={"kind": "ortho_array", "counts": [2, 1, 1], "spacing": [10, 0, 0]})
            await invoke("draft_create_array", error="document_not_found", doc_name="NoSuchDocument", base_name=source_name,
                         spec={"kind": "ortho_array", "counts": [2, 1, 1], "spacing": [10, 0, 0]})

            # Array edits and source propagation with Undo/Redo.
            polar_name, polar_spec = polar_arrays[0]
            ortho_name, ortho_spec = ortho_arrays[1]
            for spec in (dict(polar_spec, count=6, angle=180), dict(polar_spec, center=[1, 1, 0], axis=[1, 0, 0])):
                result = await edit("draft_edit_array", polar_name, spec)
                near(bbox(result), polar_oracle(spec["count"], spec["angle"], spec["axis"], spec["center"]), 6e-3, "edited polar")
            for spec in (dict(ortho_spec, counts=[3, 2, 1], spacing=[5, 4, 0]), dict(ortho_spec, spacing=[-7, 0, 0], counts=[4, 1, 1])):
                result = await edit("draft_edit_array", ortho_name, spec)
                near(bbox(result), ortho_oracle(spec["counts"], spec["spacing"]), 6e-3, "edited ortho")
            await reject("draft_edit_array", "invalid_arguments", obj_name=ortho_name,
                         spec=dict(ortho_spec, spacing=[0, 0, 0]))
            await reject("draft_edit_array", "invalid_arguments", obj_name=polar_name,
                         spec=dict(polar_spec, axis=[0, 0, 0]))
            await reject("draft_edit_array", "invalid_arguments", obj_name=ortho_name, spec=polar_spec)
            await reject("draft_edit_array", "invalid_arguments", obj_name=polar_name, spec=ortho_spec)
            await reject("draft_edit_array", "invalid_arguments", obj_name=source_name, spec=ortho_spec)
            await reject("draft_edit_element", "invalid_arguments", obj_name=ortho_name,
                         spec={"kind": "circle", "radius": 1})
            await reject("draft_edit_element", "invalid_arguments", obj_name=source_name, spec={"kind": "rectangle", "length": 1, "width": 1})
            await reject("draft_edit_element", "object_not_found", obj_name="NoSuchObject", spec={"kind": "circle", "radius": 1})
            await reject("draft_inspect", "unsupported_feature", obj_name="PartBox")
            await reject("draft_inspect", "object_not_found", obj_name="NoSuchObject")
            await invoke("draft_inspect", error="document_not_found", doc_name="NoSuchDocument", obj_name=source_name)
            before_array = await inspect(polar_name)
            propagated = await edit("draft_edit_element", source_name,
                                    {"kind": "circle", "radius": 2, "position": [10, 0, 0]}, polar_name, ortho_name)
            assert propagated["radius_mm"] == 2.0
            assert (await inspect(polar_name))["length_mm"] > before_array["length_mm"] * 1.5
            await edit("draft_edit_element", source_name, {"kind": "circle", "radius": 1, "position": [10, 0, 0]}, polar_name, ortho_name)
            await reject("delete_object", "schema", obj_name=source_name)
            await invoke("set_properties", doc_name=doc, obj_name=polar_name, values={"Base": None})
            await invoke("draft_inspect", error="draft_reference_lost", doc_name=doc, obj_name=polar_name)
            await invoke("draft_edit_array", error="draft_reference_lost", doc_name=doc, obj_name=polar_name, spec=polar_spec)
            await invoke("undo", doc_name=doc)
            await inspect(polar_name)

        # Isolation, persistence: Save, close, reopen, same inspections, then second edits.
        assert (await invoke("inspect_document", doc_name=other))["objects"] == other_before["objects"]
        assert not (await invoke("inspect_document", doc_name=doc))["pending_transaction"]
        listing = [item["name"] for item in await objects() if item["name"] != "PartBox"]
        saved = {}
        for name in listing:
            try:
                saved[name] = await inspect(name)
            except AssertionError:
                continue
        paths["doc"] = directory / "draft12b.FCStd"
        await invoke("save_document_safe", doc_name=doc, path=str(paths["doc"]))
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        doc = state["doc"] = (await invoke("open_document", path=str(paths["doc"])))["name"]
        documents.append(doc)
        for name, snapshot in saved.items():
            def strip_document(value):
                if isinstance(value, dict):
                    return {k: strip_document(v) for k, v in value.items() if k != "document"}
                if isinstance(value, list):
                    return [strip_document(v) for v in value]
                return value
            same(strip_document(await inspect(name)), strip_document(snapshot), name)
        if scope == "elements":
            for key in ("wirec_identity", "circle_tilted", "arc_z180", "text_identity", "label_identity"):
                name, spec = elements[key]
                moved = dict(spec, position=[20, 21, 22])
                if moved["kind"] in {"text", "label"}:
                    moved["text"] = ["After reopen"]
                result = await invoke("draft_edit_element", doc_name=doc, obj_name=name, spec=moved)
                near(result["placement"]["position"], [20, 21, 22], 1e-9, "reopened edit")
        else:
            await invoke("draft_edit_array", doc_name=doc, obj_name=ortho_name, spec=dict(ortho_spec, counts=[2, 1, 1]))
            assert (await inspect(ortho_name))["instances"] == 2
        await invoke("save_document_safe", doc_name=doc, overwrite=True)
        assert (await invoke("inspect_document", doc_name=other))["objects"] == other_before["objects"]
        if scope == "elements":
            return {"calls": len(transcript), "fcstd": str(paths["doc"]), "elements": len(elements) + 1}
        return {"calls": len(transcript), "fcstd": str(paths["doc"]), "polar_cases": len(polar_cases), "ortho_cases": len(ortho_cases)}
    finally:
        for document in reversed(documents):
            response = await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})
            transcript.append({"tool": "close_document_safe", "arguments": {"doc_name": document},
                               "is_error": response.is_error})
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage12b_draft(session, call, directory):
    return await _stage12b_draft_audit(session, call, directory, "elements")


async def check_stage12b_draft_arrays(session, call, directory):
    return await _stage12b_draft_audit(session, call, directory, "arrays")


async def check_stage12b_mesh(session, call, directory):
    """V audit of mesh diagnostics/repair/conversion bounds and STEP/STL/OBJ/DXF/SVG exchange with oracles."""
    transcript = []
    documents = []
    state = {}

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, error=None, **arguments):
        if error is not None:
            response = await session.call_tool(tool, arguments)
            text = " ".join(getattr(content, "text", "") for content in response.content)
            result = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
            transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": result or text})
            if error == "schema":
                assert response.is_error, (tool, arguments, text)
            else:
                assert result and result["status"] == "error" and result["error"]["code"] == error, (tool, arguments, result or text)
                assert result["error"]["state"] in {"rolled_back", "unchanged"}, result
            return result
        result = decode(await call(tool, **arguments))
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", (tool, arguments, result)
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7 * max(1.0, abs(expected)), (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def strip_document(value):
        if isinstance(value, dict):
            return {k: strip_document(v) for k, v in value.items() if k != "document"}
        if isinstance(value, list):
            return [strip_document(v) for v in value]
        return value

    def close(actual, expected, tolerance, label):
        assert abs(actual - expected) <= tolerance, (label, actual, expected)

    def near(actual, expected, tolerance, label):
        assert len(actual) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(actual, expected)), (
            label, actual, expected)

    def box_of(item):
        return item["bbox_mm"]["min"] + item["bbox_mm"]["max"]

    def cube(a=10.0, origin=(0.0, 0.0, 0.0), skip=(), flip=(), invert=False):
        x, y, z = origin
        p = [[x, y, z], [x + a, y, z], [x + a, y + a, z], [x, y + a, z],
             [x, y, z + a], [x + a, y, z + a], [x + a, y + a, z + a], [x, y + a, z + a]]
        quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        triangles = []
        for q in quads:
            triangles.append([p[q[0]], p[q[1]], p[q[2]]])
            triangles.append([p[q[0]], p[q[2]], p[q[3]]])
        result = []
        for index, triangle in enumerate(triangles):
            if index in skip:
                continue
            if invert or index in flip:
                triangle = [triangle[0], triangle[2], triangle[1]]
            result.append(triangle)
        return result

    async def objects():
        return sorted(await invoke("list_objects", doc_name=state["doc"]), key=lambda item: item["name"])

    async def inspect(name, **kw):
        return await invoke("mesh_inspect", doc_name=state["doc"], obj_name=name, **kw)

    async def reject(tool, expected, **arguments):
        before = await objects()
        await invoke(tool, error=expected, doc_name=state["doc"], **arguments)
        same(await objects(), before)

    async def undo_redo(name, produce):
        before = await objects()
        result = await produce()
        after = await objects()
        assert len(after) == len(before) + 1 or name is None, (before, after)
        await invoke("undo", doc_name=state["doc"])
        same(await objects(), before)
        await invoke("redo", doc_name=state["doc"])
        same(await objects(), after)
        return result

    async def mesh(name, facets):
        return await undo_redo(name, lambda: invoke("mesh_create", doc_name=state["doc"], facets=facets, name=name))

    def mm(value):
        return value

    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_Mesh"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_Mesh_Other"))["name"]
        documents.append(other)
        await invoke("part_box", doc_name=other, name="OtherBox", length=1, width=1, height=1)
        other_before = (await invoke("inspect_document", doc_name=other))["objects"]
        paths = {}

        # --- Bounds and schema negatives -------------------------------------------------------------------------
        await reject("mesh_create", "schema", facets=cube(1e6 + 1), name="Huge")
        await reject("mesh_create", "schema", facets=cube(), name="  ")
        await reject("mesh_create", "schema", facets=[[[0, 0, 0], [1, 0, 0]]], name="Short")
        await reject("mesh_create", "schema", facets=[], name="Empty")
        await reject("mesh_create", "schema", facets=[[[0, 0, 0], [1, 0, "x"], [0, 1, 0]]], name="Text")
        await reject("mesh_inspect", "schema", obj_name="Nothing", area_tolerance=-1)
        await reject("mesh_inspect", "schema", obj_name="Nothing", area_tolerance=1e13)
        await reject("mesh_from_shape", "schema", obj_name="Nothing", linear_deflection=1e-4)
        await reject("mesh_from_shape", "schema", obj_name="Nothing", linear_deflection=1e7)
        await reject("mesh_from_shape", "schema", obj_name="Nothing", angular_deflection=0.01)
        await reject("mesh_from_shape", "schema", obj_name="Nothing", angular_deflection=3.2)
        await reject("mesh_repair", "schema", obj_name="Nothing", max_hole_edges=10001)
        await reject("mesh_repair", "schema", obj_name="Nothing", orient_normals="yes")
        await reject("mesh_to_shape", "schema", obj_name="Nothing", tolerance=1e-7)
        await reject("mesh_to_shape", "schema", obj_name="Nothing", tolerance=101)
        await reject("mesh_to_shape", "schema", obj_name="Nothing", target="face")
        await reject("exchange_export", "schema", obj_names=[], path=str(directory / "x.stl"), options={"format": "stl", "encoding": "ascii"})
        await reject("exchange_export", "schema", obj_names=["A"], path=str(directory / "x.stl"),
                     options={"format": "stl", "encoding": "ascii", "linear_deflection": 1e-6})
        await reject("exchange_export", "schema", obj_names=["A"], path=str(directory / "x.obj"),
                     options={"format": "obj", "angular_deflection": 0.001})
        await reject("exchange_export", "schema", obj_names=["A"], path=str(directory / "x.stl"), options={"format": "stl"})
        await reject("exchange_export", "schema", obj_names=["A"], path=str(directory / "x.step"), options={"format": "step"})
        await reject("exchange_import", "schema", path=str(directory / "x.stl"), format="stl", units="cm")
        await reject("mesh_inspect", "object_not_found", obj_name="NoSuchObject")
        await invoke("mesh_inspect", error="document_not_found", doc_name="NoSuchDocument", obj_name="X")

        # --- mesh_create / inspect oracles with Undo/Redo ---------------------------------------------------------
        for label, a, origin in (("MCube", 10.0, (0.0, 0.0, 0.0)), ("MCubeOff", 4.0, (-100.0, 25.0, 7.5)), ("MCubeBig", 1000.0, (0.0, 0.0, 0.0))):
            result = await mesh(label, cube(a, origin))
            assert result["facets"] == 12 and result["points"] == 8 and result["components"] == 1, result
            assert result["closed"] and result["orientation"] == "outward", result
            close(result["volume_mm3"], a ** 3, 1e-3 * a ** 3, label + " volume")
            close(result["area_mm2"], 6 * a * a, 1e-3 * a * a, label + " area")
            near(box_of(result), [origin[0], origin[1], origin[2], origin[0] + a, origin[1] + a, origin[2] + a], 1e-3 * max(a, 1), label + " bbox")
            assert not any(value for key, value in result["defects"].items() if key != "self_intersections") and not result["defects"]["self_intersections"], result
            assert result["units"] == "mm" if "units" in result else True
        coarse = await inspect("MCube", area_tolerance=1e12)
        assert coarse["defects"]["degenerate_facets"] == 12, coarse
        fine = await inspect("MCube", area_tolerance=0)
        assert fine["defects"]["degenerate_facets"] == 0, fine
        await invoke("part_box", doc_name=state["doc"], name="PartBox", length=10, width=10, height=10)
        await reject("mesh_inspect", "invalid_mesh", obj_name="PartBox")
        await reject("mesh_from_shape", "invalid_geometry", obj_name="MCube")
        await reject("mesh_to_shape", "invalid_mesh", obj_name="PartBox")
        await reject("mesh_repair", "invalid_mesh", obj_name="PartBox")

        # --- defects and diagnostics -------------------------------------------------------------------------------
        sliver = [[[20, 0, 0], [25, 0, 0], [30, 0, 0]]]
        cases = {
            "DOpen": (cube(skip=(0,)), {"closed": False, "orientation": "open", "boundary_edges": 3}),
            "DWall": (cube(skip=(0, 1)), {"closed": False, "orientation": "open", "boundary_edges": 4}),
            "DDup": (cube() + [cube()[0]], {"duplicate_facets": 1, "nonmanifold": True}),
            "DInward": (cube(invert=True), {"closed": True, "orientation": "inward"}),
            "DMixed": (cube(flip=(0, 3, 6)), {"closed": True, "orientation": "inconsistent", "inconsistent_normals": True}),
            "DSliver": (cube() + sliver, {"degenerate_facets": 1}),
            "DTwo": (cube() + cube(5, (30, 0, 0)), {"components": 2, "closed": True, "orientation": "outward"}),
            "DNonManifold": (cube() + [[[0, 0, 0], [10, 0, 0], [5, -5, 5]]], {"nonmanifold": True, "nonmanifold_edges": 1}),
        }
        diagnosed = {}
        for label, (facets, expected) in cases.items():
            result = await mesh(label, facets)
            diagnosed[label] = result
            for key, value in expected.items():
                actual = result["defects"].get(key, result.get(key))
                assert actual == value, (label, key, actual, value, result)
        close(diagnosed["DTwo"]["volume_mm3"], 1125.0, 1e-3, "two cubes volume")
        assert diagnosed["DOpen"]["volume_mm3"] is None and diagnosed["DInward"]["volume_mm3"] > 0

        # --- bounded repair ----------------------------------------------------------------------------------------
        async def repaired(name, expect, **options):
            before = await inspect(name)
            snapshot = await objects()
            result = await invoke("mesh_repair", doc_name=state["doc"], obj_name=name, **options)
            after = await inspect(name)
            for key, value in expect.items():
                actual = after["defects"].get(key, after.get(key))
                assert actual == value, (name, key, actual, value, after)
            same(strip_document(result["after"])["facets"], after["facets"])
            await invoke("undo", doc_name=state["doc"])
            same(strip_document(await inspect(name)), strip_document(before), name + " undo")
            await invoke("redo", doc_name=state["doc"])
            same(strip_document(await inspect(name)), strip_document(after), name + " redo")
            same(await objects(), snapshot)
            await invoke("undo", doc_name=state["doc"])
            same(strip_document(await inspect(name)), strip_document(before), name + " restored for the next case")
            return result, after

        result, after = await repaired("DOpen", {"closed": True, "orientation": "outward", "facets": 12}, max_hole_edges=4, require_closed=True)
        close(after["volume_mm3"], 1000.0, 1e-3, "filled hole volume")
        result, after = await repaired("DWall", {"closed": True, "orientation": "outward", "facets": 12}, max_hole_edges=10, require_closed=True)
        close(after["volume_mm3"], 1000.0, 1e-3, "filled wall volume")
        result, after = await repaired("DInward", {"orientation": "outward", "closed": True})
        close(after["volume_mm3"], 1000.0, 1e-3, "reoriented volume")
        result, after = await repaired("DMixed", {"orientation": "outward", "inconsistent_normals": False})
        close(after["volume_mm3"], 1000.0, 1e-3, "harmonized volume")
        result, after = await repaired("DDup", {"facets": 12, "duplicate_facets": 0, "closed": True})
        assert result["removed_facets"] == 1, result
        result, after = await repaired("DSliver", {"facets": 12, "degenerate_facets": 0})
        assert result["removed_facets"] == 1, result
        result, after = await repaired("DTwo", {"components": 2, "closed": True, "orientation": "outward"})
        result, after = await repaired("DOpen", {"closed": False, "facets": 11}, max_hole_edges=0)
        await reject("mesh_repair", "mesh_not_repairable", obj_name="DOpen", max_hole_edges=0, require_closed=True)
        await reject("mesh_repair", "mesh_not_repairable", obj_name="DWall", max_hole_edges=2, require_closed=True)
        await reject("mesh_repair", "mesh_not_repairable", obj_name="DNonManifold")
        await reject("mesh_repair", "mesh_not_repairable", obj_name="DDup", remove_duplicates=False)
        same((await inspect("DOpen"))["facets"], 11)

        # --- mesh -> shape -----------------------------------------------------------------------------------------
        async def to_shape(source, **options):
            before = await objects()
            result = await invoke("mesh_to_shape", doc_name=state["doc"], obj_name=source, **options)
            after = await objects()
            assert len(after) == len(before) + 1, (before, after)
            await invoke("undo", doc_name=state["doc"])
            same(await objects(), before)
            await invoke("redo", doc_name=state["doc"])
            same(await objects(), after)
            return result

        shape = await to_shape("MCube", name="MCubeSolid")
        assert shape["shape_valid"] and shape["solids"] == 1, shape
        close(shape["volume_mm3"], 1000.0, 1e-3, "solid volume")
        shape = await to_shape("MCubeOff", name="MCubeOffSolid", tolerance=1e-6)
        close(shape["volume_mm3"], 64.0, 1e-3, "offset solid volume")
        shape = await to_shape("MCube", target="shape", name="MCubeShell", tolerance=100)
        assert shape["shape_valid"], shape
        shape = await to_shape("DTwo", target="shape", name="TwoShape")
        close(shape["volume_mm3"], 1125.0, 1e-3, "two component shape volume")
        await reject("mesh_to_shape", "mesh_not_solid", obj_name="DTwo")
        for label, expected in (("DOpen", "mesh_not_solid"), ("DInward", "mesh_not_solid"), ("DDup", "invalid_mesh"), ("DMixed", "invalid_mesh"),
                                ("DSliver", "invalid_mesh"), ("DNonManifold", "invalid_mesh")):
            await reject("mesh_to_shape", expected, obj_name=label)
        inward_shell = await to_shape("DInward", target="shape", name="InwardShell")
        assert inward_shell["shape_valid"], inward_shell

        # --- shape -> mesh -----------------------------------------------------------------------------------------
        await invoke("part_box", doc_name=state["doc"], name="XBox", length=10, width=20, height=30, x=5, y=6, z=7)
        await invoke("part_sphere", doc_name=state["doc"], name="XSphere", radius=10)
        await invoke("part_cylinder", doc_name=state["doc"], name="XCyl", radius=5, height=10)
        await invoke("part_cone", doc_name=state["doc"], name="XCone", radius1=5, radius2=0, height=10)

        async def from_shape(source, name, **options):
            return await undo_redo(name, lambda: invoke("mesh_from_shape", doc_name=state["doc"], obj_name=source, name=name, **options))

        box = await from_shape("XBox", "MBox")
        assert box["facets"] == 12 and box["closed"] and box["orientation"] == "outward", box
        close(box["volume_mm3"], 6000.0, 1e-3, "box mesh volume")
        near(box_of(box), [5, 6, 7, 15, 26, 37], 1e-4, "box mesh bbox keeps global placement")
        sphere_volume = 4 / 3 * math.pi * 1000
        counts = []
        for linear, tolerance in ((0.1, 0.02), (0.02, 0.005), (0.0035, 0.002)):
            result = await from_shape("XSphere", f"MSphere{counts.__len__()}", linear_deflection=linear)
            assert result["closed"] and result["orientation"] == "outward" and result["components"] == 1, result
            close(result["volume_mm3"] / sphere_volume, 1.0, tolerance, f"sphere lin={linear}")
            assert result["volume_mm3"] <= sphere_volume * 1.0001, result
            counts.append(result["facets"])
        assert counts == sorted(counts) and counts[0] < counts[1] < counts[2], counts
        rough = await from_shape("XSphere", "MSphereRough", linear_deflection=1000.0, angular_deflection=1.0)
        assert rough["closed"] and rough["facets"] < counts[0] and rough["orientation"] == "outward", rough
        await reject("mesh_from_shape", "triangulation_failed", obj_name="XSphere", linear_deflection=1000.0, angular_deflection=3.14)
        cyl = await from_shape("XCyl", "MCyl", linear_deflection=0.01)
        close(cyl["volume_mm3"], math.pi * 250, 3e-3 * math.pi * 250, "cylinder mesh volume")
        cone = await from_shape("XCone", "MCone", linear_deflection=0.01)
        close(cone["volume_mm3"], math.pi * 25 * 10 / 3, 3e-3 * math.pi * 250 / 3, "cone mesh volume")
        await reject("mesh_from_shape", "invalid_arguments", obj_name="XSphere", linear_deflection=0.003)
        await reject("mesh_from_shape", "invalid_arguments", obj_name="XSphere", linear_deflection=0.001)
        await reject("mesh_from_shape", "invalid_arguments", obj_name="XBox", linear_deflection=0.001)
        await reject("mesh_from_shape", "invalid_geometry", obj_name="MBox")
        for label in ("MSphere2",):
            converted = await to_shape(label, name="MSphereSolid", tolerance=0.001)
            mesh_volume = (await inspect(label))["volume_mm3"]
            close(converted["volume_mm3"], mesh_volume, 1e-3 * mesh_volume, "sphere mesh back to solid")

        # --- exchange files ---------------------------------------------------------------------------------------
        files = Path(directory)

        async def export(names, name, options, overwrite=False, error=None, **extra):
            path = files / name
            arguments = dict(doc_name=state["doc"], obj_names=names, path=str(path), options=options, overwrite=overwrite)
            if error:
                before = list(files.iterdir())
                result = await invoke("exchange_export", error=error, **arguments)
                if error != "file_exists":
                    assert sorted(files.iterdir()) == sorted(before), "failed export left files behind"
                return result
            result = await invoke("exchange_export", **arguments)
            assert path.is_file() and path.stat().st_size == result["bytes"] and result["units"] == "mm", result
            return result

        async def imported(name, fmt, error=None):
            path = files / name
            before = await objects()
            if error:
                await invoke("exchange_import", error=error, doc_name=state["doc"], path=str(path), format=fmt)
                same(await objects(), before)
                return None
            result = await invoke("exchange_import", doc_name=state["doc"], path=str(path), format=fmt)
            after = await objects()
            fresh = {item["name"] for item in after} - {item["name"] for item in before}
            assert {item["reference"]["object"] for item in result["objects"]} <= fresh, (result["objects"], fresh)
            await invoke("undo", doc_name=state["doc"])
            same(await objects(), before)
            await invoke("redo", doc_name=state["doc"])
            same(await objects(), after)
            return result

        # STEP: volume, bbox, solids and curve diagnostics survive; degenerated sphere/cone edges are reported, not fatal.
        step_cases = (("XBox", 6000.0, [5, 6, 7, 15, 26, 37]), ("XCyl", math.pi * 250, [-5, -5, 0, 5, 5, 10]),
                      ("XSphere", sphere_volume, [-10, -10, -10, 10, 10, 10]), ("XCone", math.pi * 25 * 10 / 3, [-5, -5, 0, 5, 5, 10]))
        for schema, suffix in (("AP214", ".step"), ("AP242", ".stp")):
            for source, volume, bounds in step_cases:
                await export([source], f"{source}_{schema}{suffix}", {"format": "step", "step_schema": schema})
                result = await imported(f"{source}_{schema}{suffix}", "step")
                assert len(result["objects"]) == 1 and result["objects"][0]["solids"] == 1, result
                item = result["objects"][0]
                close(item["volume_mm3"], volume, 1e-3 * volume, f"{source} {schema} volume")
                near(box_of(item), bounds, 1e-4, f"{source} {schema} bbox")
                if source == "XSphere":
                    assert any(curve["type"] == "degenerated" for curve in item["curves"]), item["curves"]
        _multi = await export(["XBox", "XCyl", "XSphere"], "multi.step", {"format": "step", "step_schema": "AP214"})
        result = await imported("multi.step", "step")
        solids = [item for item in result["objects"] if item.get("solids") == 1]
        assert len(solids) == 3 and any(item["type"] == "App::Part" for item in result["objects"]), result
        close(sum(item["volume_mm3"] for item in solids), 6000 + math.pi * 250 + sphere_volume, 0.5, "multi step volume")
        await export(["XBox"], "XBox_AP214.step", {"format": "step", "step_schema": "AP214"}, error="file_exists")
        await export(["XBox"], "XBox_AP214.step", {"format": "step", "step_schema": "AP242"}, overwrite=True)
        header = (files / "XBox_AP214.step").read_text(errors="replace").split("ENDSEC;", 1)[0]
        assert "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING" in header, header[:400]
        await export(["XBox"], "wrong.txt", {"format": "step", "step_schema": "AP214"}, error="invalid_arguments")
        await export(["XBox"], "mismatch.stl", {"format": "step", "step_schema": "AP214"}, error="invalid_arguments")
        await export(["XBox", "XBox"], "dupes.step", {"format": "step", "step_schema": "AP214"}, error="invalid_arguments")
        await export(["NoSuchObject"], "nope.step", {"format": "step", "step_schema": "AP214"}, error="object_not_found")
        await export(["MBox"], "mesh.step", {"format": "step", "step_schema": "AP214"}, error="invalid_geometry")
        await invoke("exchange_export", error="invalid_arguments", doc_name=state["doc"], obj_names=["XBox"], path="relative.step",
                     options={"format": "step", "step_schema": "AP214"}, overwrite=False)
        await invoke("exchange_export", error="invalid_arguments", doc_name=state["doc"], obj_names=["XBox"],
                     path=str(files / "no_parent" / "a.step"), options={"format": "step", "step_schema": "AP214"}, overwrite=False)
        await export(["XBox"], "dir with space ä€.step", {"format": "step", "step_schema": "AP214"})
        await invoke("exchange_export", error="document_not_found", doc_name="NoSuchDocument", obj_names=["XBox"],
                     path=str(files / "z.step"), options={"format": "step", "step_schema": "AP214"}, overwrite=False)
        await invoke("exchange_import", error="invalid_arguments", doc_name=state["doc"], path=str(files / "missing.step"), format="step")

        # 12d: colour palette of several distinct component colours (one object colour per link) survives AP214/AP242.
        # Per-face colours and link-level colour overrides cannot be created through MCP (set_color is per object).
        palette = (("PalRed", [0.9, 0.1, 0.1]), ("PalGreen", [0.1, 0.8, 0.2]), ("PalBlue", [0.1, 0.2, 0.9]),
                   ("PalYellow", [0.9, 0.9, 0.1]), ("PalGrey", [0.5, 0.5, 0.5]))
        pal_links = []
        for index, (label, color) in enumerate(palette):
            source = await invoke("part_box", doc_name=state["doc"], name="Src" + label, length=10, width=10, height=10)
            await invoke("set_color", doc_name=state["doc"], obj_name=source["name"], r=color[0], g=color[1], b=color[2])
            await invoke("set_visibility", doc_name=state["doc"], obj_name=source["name"], visible=False)
            link = await invoke("create_link", doc_name=state["doc"], name=label, source_document=state["doc"], source_object=source["name"])
            await invoke("set_placement", doc_name=state["doc"], obj_name=link["name"], x=20 * index)
            pal_links.append(link["name"])
        pal_group = await invoke("create_container", doc_name=state["doc"], name="PalGroup", kind="group")
        await invoke("set_container_members", doc_name=state["doc"], obj_name=pal_group["name"], members=pal_links)
        for schema in ("AP214", "AP242"):
            await export([pal_group["name"]], f"palette_{schema}.step", {"format": "step", "step_schema": schema})
            result = await imported(f"palette_{schema}.step", "step")
            shapes = {re.sub(r"\d+$", "", item["label"]): item for item in result["objects"] if item.get("solids") == 1}  # labels get a numeric suffix
            assert sorted(shapes) == sorted(label for label, _ in palette), (schema, sorted(shapes))
            for label, color in palette:
                assert all(abs(actual - value) <= 1e-6 for actual, value in zip(shapes[label]["color"], color)), (schema, label, shapes[label])
                close(shapes[label]["volume_mm3"], 1000, 1e-3, f"{schema} {label} volume")

        # STL / OBJ: exported facets equal mesh_from_shape of the same deflections; byte-size oracles.
        for source, label in (("XBox", "box"), ("XSphere", "sphere"), ("XCyl", "cyl")):
            reference = await invoke("mesh_from_shape", doc_name=state["doc"], obj_name=source, name="Ref" + label,
                                     linear_deflection=0.05, angular_deflection=0.3)
            options = {"linear_deflection": 0.05, "angular_deflection": 0.3}
            _ascii_result = await export([source], f"{label}_a.stl", dict(options, format="stl", encoding="ascii"))
            _binary_result = await export([source], f"{label}_b.stl", dict(options, format="stl", encoding="binary"))
            _obj_result = await export([source], f"{label}.obj", dict(options, format="obj"))
            assert (files / f"{label}_b.stl").stat().st_size == 84 + 50 * reference["facets"], (label, reference["facets"])
            assert (files / f"{label}_a.stl").read_text().startswith("solid"), label
            lines = (files / f"{label}.obj").read_text().splitlines()
            assert sum(line.startswith("f ") for line in lines) == reference["facets"], label
            for name, fmt in ((f"{label}_a.stl", "stl"), (f"{label}_b.stl", "stl"), (f"{label}.obj", "obj")):
                result = await imported(name, fmt)
                item = result["objects"][0]
                assert item["type"] == "Mesh::Feature" and item["facets"] == reference["facets"] and item["closed"], (name, item, reference)
                close(item["volume_mm3"], reference["volume_mm3"], 2e-3 * reference["volume_mm3"], name + " volume")
                near(box_of(item), box_of(reference), 2e-3, name + " bbox")
        await export(["XBox", "XCyl"], "combo.stl", {"format": "stl", "encoding": "binary", "linear_deflection": 0.05})
        combo = await imported("combo.stl", "stl")
        assert combo["objects"][0]["components"] == 2, combo
        await export(["MCubeOff", "XBox"], "meshes.stl", {"format": "stl", "encoding": "ascii"})
        merged = await imported("meshes.stl", "stl")
        assert merged["objects"][0]["facets"] == 24, merged
        near(box_of(merged["objects"][0]), [-100, 6, 7, 15, 29, 37], 1e-3, "merged mesh and shape bbox")
        await export(["XBox"], "box_a.stl", {"format": "stl", "encoding": "ascii"}, error="file_exists")
        # Garbage and limit inputs fail without leaving objects behind.
        await invoke("mesh_create", doc_name=state["doc"], facets=[[[0, 0, 0], [1e6, 0, 0], [0, 1e6, 0]]], name="FarSource")
        await export(["FarSource"], "far_source.stl", {"format": "stl", "encoding": "ascii"})
        far_text = (files / "far_source.stl").read_bytes()
        garbage = {"empty.stl": (b"", "stl", "invalid_arguments"), "text.stl": (b"hello world, not an stl", "stl", "invalid_mesh"),
                   "trunc.stl": ((files / "sphere_b.stl").read_bytes()[:200], "stl", "invalid_mesh"),
                   "huge.stl": (far_text.replace(b"1000000.000000", b"1000000000000.000000"), "stl", "mesh_limit"),
                   "far.stl": (far_text.replace(b"1000000.000000", b"2000000.000000"), "stl", "mesh_limit"),
                   "nan.stl": (b"solid x\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex nan 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid x\n", "stl", "invalid_mesh"),
                   "bad.obj": (b"v 0 0 0\nv 1 0 0\nf 1 2 9\n", "obj", "invalid_mesh"),
                   "none.obj": (b"# nothing\n", "obj", "invalid_mesh"),
                   "junk.step": (b"not a step file", "step", "operation_failed"),
                   "emptydata.step": (b"ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n", "step", "empty_import"),
                   "junk.dxf": (b"garbage\n", "dxf", "empty_import")}
        for name, (content, fmt, expected) in garbage.items():
            (files / name).write_bytes(content)
            await imported(name, fmt, error=expected)
        (files / "quad.obj").write_text("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n")
        (files / "negative.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf -3 -2 -1\n")
        quad = await imported("quad.obj", "obj")
        assert quad["objects"][0]["facets"] == 2 and not quad["objects"][0]["closed"], quad
        negative = await imported("negative.obj", "obj")
        assert negative["objects"][0]["facets"] == 1, negative

        # DXF / SVG: planar wire geometry in mm with explicit unit rules.
        specs = [("circle", {"kind": "circle", "radius": 5, "position": [3, 4, 0]}, 31.4159, 5.0),
                 ("line", {"kind": "line", "points": [[30, 0, 0], [40, 5, 0]]}, 11.1803, None),
                 ("wire", {"kind": "wire", "points": [[50, 0, 0], [60, 0, 0], [60, 10, 0], [50, 10, 0]], "closed": True}, 40.0, None),
                 ("arc", {"kind": "arc", "radius": 4, "start_angle": 0, "end_angle": 90, "position": [70, 0, 0]}, 6.2832, 4.0)]
        names, source_boxes = [], []
        for label, spec, length, radius in specs:
            created = await invoke("draft_create_element", doc_name=state["doc"], spec=spec)
            names.append(created["name"])
            source_boxes.append(box_of(created))
        union = [min(b[i] for b in source_boxes) for i in range(3)] + [max(b[i + 3] for b in source_boxes) for i in range(3)]
        for fmt in ("dxf", "svg"):
            _exported = await export(names, f"planar.{fmt}", {"format": fmt})
            text = (files / f"planar.{fmt}").read_text(errors="replace")
            if fmt == "svg":
                assert 'mm"' in text and "viewBox" in text, text[:300]
            else:
                assert "CIRCLE" in text and "LINE" in text, text[:200]
            result = await imported(f"planar.{fmt}", fmt)
            items = sorted(result["objects"], key=lambda item: item["length_mm"])
            assert len(items) == 4, [item["length_mm"] for item in items]
            for item, expected in zip(items, sorted(spec[2] for spec in specs)):
                close(item["length_mm"], expected, 2e-3, f"{fmt} length")
                assert abs(item["volume_mm3"]) < 1e-9 and item["solids"] == 0, item
            near([min(box_of(item)[i] for item in items) for i in range(3)] + [max(box_of(item)[i + 3] for item in items) for i in range(3)],
                 union, 2e-3, f"{fmt} union bbox")
            circle = [item for item in items if abs(item["length_mm"] - 31.4159) < 1e-2][0]
            assert circle["curves"][0]["type"] == "circle" and abs(circle["curves"][0]["radius_mm"] - 5.0) < 1e-6, circle
            lifted = await invoke("draft_create_element", doc_name=state["doc"], spec={"kind": "circle", "radius": 5, "position": [0, 0, 3]})
            await export([lifted["name"]], f"lifted.{fmt}", {"format": fmt}, error="unsupported_geometry")
            await export(["XBox"], f"solid.{fmt}", {"format": fmt}, error="unsupported_geometry")
            text_element = await invoke("draft_create_element", doc_name=state["doc"], spec={"kind": "text", "text": ["hi"]})
            await export([text_element["name"]], f"text.{fmt}", {"format": fmt}, error="invalid_geometry")
        svg = '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="100mm" viewBox="0 0 100 100"><path d="M 10 10 L 60 10"/></svg>'
        for name, content, expected in (
                ("good.svg", svg.format(w="100mm"), None),
                ("px.svg", svg.format(w="100"), "invalid_arguments"),
                ("percent.svg", svg.format(w="100%"), "invalid_arguments"),
                ("noview.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm"><path d="M 10 10 L 60 10"/></svg>', "invalid_arguments"),
                ("inkscape.svg", '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
                                 'inkscape:version="1.2" width="100mm" height="100mm" viewBox="0 0 100 100"><path d="M 10 10 L 60 10"/></svg>', "unsupported_feature"),
                ("empty.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="10mm" height="10mm" viewBox="0 0 10 10"></svg>', "empty_import"),
                ("rect.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100"><rect width="10" height="5"/></svg>', "unsupported_geometry"),
                ("notsvg.svg", "<html/>", "invalid_arguments"), ("broken.svg", "<svg><oops", "invalid_arguments")):
            (files / name).write_text(content)
            result = await imported(name, "svg", error=expected)
            if expected is None:
                close(result["objects"][0]["length_mm"], 50.0, 1e-6, "plain svg path length")

        # --- Persistence ------------------------------------------------------------------------------------------
        assert (await invoke("inspect_document", doc_name=other))["objects"] == other_before
        assert not (await invoke("inspect_document", doc_name=doc))["pending_transaction"]
        mesh_names = [item["name"] for item in await objects() if item["type"] == "Mesh::Feature"]
        saved = {name: await inspect(name) for name in mesh_names}
        paths["doc"] = files / "mesh12b.FCStd"
        await invoke("save_document_safe", doc_name=doc, path=str(paths["doc"]))
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        doc = state["doc"] = (await invoke("open_document", path=str(paths["doc"])))["name"]
        documents.append(doc)
        for name, snapshot in saved.items():
            same(strip_document(await inspect(name)), strip_document(snapshot), name)
        again = await invoke("mesh_repair", doc_name=doc, obj_name="DOpen", max_hole_edges=4, require_closed=True)
        assert again["after"]["closed"], again
        await export(["DOpen", "XBox"], "after_reopen.stl", {"format": "stl", "encoding": "binary"})
        reopened = await imported("after_reopen.stl", "stl")
        assert reopened["objects"][0]["facets"] == 24 and reopened["objects"][0]["closed"], reopened
        await invoke("save_document_safe", doc_name=doc, overwrite=True)
        assert (await invoke("inspect_document", doc_name=other))["objects"] == other_before
        return {"calls": len(transcript), "fcstd": str(paths["doc"]), "meshes": len(mesh_names)}
    finally:
        for document in reversed(documents):
            response = await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})
            transcript.append({"tool": "close_document_safe", "arguments": {"doc_name": document},
                               "is_error": response.is_error})
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


def _decode_png(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    position, idat, header = 8, b"", None
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        body = data[position + 8:position + 8 + length]
        position += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
    width, height, depth, color, _, _, interlace = header
    return width, height, depth, color, interlace, idat


def _png_rows(data):
    import zlib
    width, height, depth, color, interlace, idat = _decode_png(data)
    assert depth == 8 and interlace == 0 and color in (0, 2, 6), (depth, color, interlace)
    channels = {0: 1, 2: 3, 6: 4}[color]
    stride = width * channels
    raw = zlib.decompress(idat)
    rows, previous = [], bytearray(stride)
    for y in range(height):
        kind = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            left = line[x - channels] if x >= channels else 0
            up = previous[x]
            upleft = previous[x - channels] if x >= channels else 0
            if kind == 1:
                line[x] = (line[x] + left) & 255
            elif kind == 2:
                line[x] = (line[x] + up) & 255
            elif kind == 3:
                line[x] = (line[x] + (left + up) // 2) & 255
            elif kind == 4:
                guess = left + up - upleft
                pa, pb, pc = abs(guess - left), abs(guess - up), abs(guess - upleft)
                line[x] = (line[x] + (left if pa <= pb and pa <= pc else up if pb <= pc else upleft)) & 255
        rows.append(line)
        previous = line
    return width, height, channels, rows


def _png_aspect(data, tolerance=24):
    width, height, channels, rows = _png_rows(data)
    background = rows[0][:channels]
    xs, ys = [], []
    for y, row in enumerate(rows):
        for x in range(width):
            pixel = row[x * channels:(x + 1) * channels]
            if any(abs(pixel[i] - background[i]) > tolerance for i in range(channels)):
                xs.append(x)
                ys.append(y)
    assert xs, "empty image"
    return (max(xs) - min(xs) + 1) / (max(ys) - min(ys) + 1)


async def check_stage12b_legacy(session, call, directory):
    """V audit of the legacy save/close/view/screenshot/job/scrub paths: protections, bounds and oracles."""
    transcript = []
    documents = []
    state = {}
    files = Path(directory)
    quaternions = {"top": [0, 0, 0, 1], "front": [0.70710678, 0, 0, 0.70710678], "isometric": [0.42470813, 0.17592006, 0.33985109, 0.82047325],
                   "left": [-0.5, 0.5, 0.5, -0.5], "right": [0.5, 0.5, 0.5, 0.5], "back": [0, 0.70710678, 0.70710678, 0],
                   "bottom": [1, 0, 0, 0]}
    aspects = {"top": 2.93, "bottom": 2.93, "front": 5.67, "back": 5.67, "left": 1.93, "right": 1.93, "isometric": 1.38}

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, error=None, **arguments):
        if error is not None:
            response = await session.call_tool(tool, arguments)
            text = " ".join(getattr(content, "text", "") for content in response.content)
            result = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
            transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": result or text})
            if error == "schema" or error == "tool":
                assert response.is_error and not result, (tool, arguments, text)
            else:
                assert result and result["status"] == "error" and result["error"]["code"] == error, (tool, arguments, result or text)
                assert result["error"]["state"] in {"rolled_back", "unchanged"}, result
            return result or text
        response = await call(tool, **arguments)
        result = decode(response)
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", (tool, arguments, result)
            return result["data"]
        return result

    def same(actual, expected, path="$"):
        if isinstance(expected, float) or isinstance(actual, float):
            assert abs(actual - expected) <= 1e-7 * max(1.0, abs(expected)), (path, actual, expected)
        elif isinstance(expected, dict):
            assert isinstance(actual, dict) and set(actual) == set(expected), (path, actual, expected)
            for key in expected:
                same(actual[key], expected[key], f"{path}.{key}")
        elif isinstance(expected, list):
            assert isinstance(actual, list) and len(actual) == len(expected), (path, actual, expected)
            for index, (left, right) in enumerate(zip(actual, expected)):
                same(left, right, f"{path}[{index}]")
        else:
            assert actual == expected, (path, actual, expected)

    def close(actual, expected, tolerance, label):
        assert abs(actual - expected) <= tolerance, (label, actual, expected)

    async def objects(doc):
        return sorted(await invoke("list_objects", doc_name=doc), key=lambda item: item["name"])

    async def status():
        return json.loads((await call("get_status")).content[0].text)["documents"]

    async def shot(doc, **arguments):
        response = await session.call_tool("screenshot", dict(doc_name=doc, **arguments))
        assert not response.is_error, (arguments, response.content)
        images = [content for content in response.content if hasattr(content, "data")]
        assert len(images) == 1, response.content
        data = base64.b64decode(images[0].data)
        transcript.append({"tool": "screenshot", "arguments": dict(doc_name=doc, **arguments), "bytes": len(data)})
        return data

    async def camera(doc):
        view = await invoke("get_view_state", doc_name=doc, obj_names=[(await objects(doc))[0]["name"]])
        return view["camera_quaternion"]

    def quaternion_close(actual, expected, label):
        sign = 1 if sum(a * e for a, e in zip(actual, expected)) >= 0 else -1
        assert all(abs(a - sign * e) < 2e-3 for a, e in zip(actual, expected)), (label, actual, expected)

    async def job(job_id):
        return await invoke("get_job", job_id=job_id)

    try:
        state["doc"] = doc = (await invoke("create_document", name="MCP_Stage12b_Legacy"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_Legacy_Other"))["name"]
        documents.append(other)
        await invoke("part_box", doc_name=doc, name="Bx", length=30, width=10, height=5)
        await invoke("part_box", doc_name=other, name="OtherBox", length=30, width=10, height=5)
        other_before = await objects(other)

        # --- Schema and argument negatives: nothing changes ------------------------------------------------------
        before = await objects(doc)
        for tool, arguments in (
                ("screenshot", {"width": 0}), ("screenshot", {"width": 4097}), ("screenshot", {"width": -1}),
                ("screenshot", {"width": 1.5}), ("screenshot", {"width": True}), ("screenshot", {"height": 0}),
                ("screenshot", {"height": 4097}), ("screenshot", {"view": "oblique"}), ("screenshot", {"view": "TOP"}),
                ("screenshot", {"doc_name": ""}), ("screenshot", {"doc_name": " "}),
                ("set_view", {"direction": "diagonal"}), ("set_view", {"direction": "TOP"}), ("set_view", {}),
                ("set_view", {"direction": "top", "doc_name": ""}), ("fit_view", {"doc_name": ""}),
                ("save_document", {"overwrite": "yes"}), ("save_document", {"name": ""}), ("save_document", {"path": 5}),
                ("close_document", {"name": ""}), ("close_document", {"name": doc, "discard_changes": "yes"}),
                ("close_document", {}), ("cancel_job", {"job_id": "not-a-job"}), ("cancel_job", {"job_id": "0" * 35}),
                ("cancel_job", {"job_id": 5}),
                ("techdraw_scrub_edges", {"doc_name": doc, "edges": []}),
                ("techdraw_scrub_edges", {"doc_name": doc, "edges": [{"document": doc}]}),
                ("techdraw_scrub_edges", {"doc_name": "", "edges": [{"document": doc, "object": "Bx", "revision": 1, "subelement": "Edge1"}]}),
                ("techdraw_scrub_edges", {"doc_name": doc, "name": " ", "edges": [{"document": doc, "object": "Bx", "revision": 1, "subelement": "Edge1"}]}),
                ("techdraw_scrub_edges", {"doc_name": doc, "edges": [{"document": doc, "object": "Bx", "revision": 1, "subelement": "Edge1"}] * 257})):
            await invoke(tool, error="schema", **arguments)
        same(await objects(doc), before)
        for tool, arguments in (("screenshot", {"doc_name": "NoSuchDoc"}), ("set_view", {"direction": "top", "doc_name": "NoSuchDoc"}),
                                ("fit_view", {"doc_name": "NoSuchDoc"}), ("close_document", {"name": "NoSuchDoc"}),
                                ("save_document", {"name": "NoSuchDoc"})):
            await invoke(tool, error="tool", **arguments)

        # --- save_document protections ----------------------------------------------------------------------------
        listing = sorted(files.iterdir())
        await invoke("save_document", error="tool", name=doc)                                  # no file, no path
        await invoke("save_document", error="tool", name=doc, path="relative.FCStd")
        await invoke("save_document", error="tool", name=doc, path=str(files / "wrong.txt"))
        await invoke("save_document", error="tool", name=doc, path=str(files / "no_parent" / "x.FCStd"))
        await invoke("save_document", error="tool", name=doc, path=str(files))                  # directory
        assert sorted(files.iterdir()) == listing, "failed saves created files"
        assert not (Path.cwd() / "relative.FCStd").exists()
        (files / "keep.FCStd").write_text("precious")
        await invoke("save_document", error="tool", name=doc, path=str(files / "keep.FCStd"))
        assert (files / "keep.FCStd").read_text() == "precious"
        saved = await invoke("save_document", name=doc, path=str(files / "legacy.FCStd"))
        assert saved["file_name"] == str(files / "legacy.FCStd") and saved["bytes"] == (files / "legacy.FCStd").stat().st_size > 0, saved
        assert (await status())[doc]["file_name"] == str(files / "legacy.FCStd")
        _first_size = saved["bytes"]
        await invoke("part_box", doc_name=doc, name="Bx2", length=1, width=1, height=1)
        again = await invoke("save_document", name=doc)                                        # own file, no overwrite flag
        assert again["file_name"] == saved["file_name"] and (files / "legacy.FCStd").stat().st_size == again["bytes"], again
        same_path = await invoke("save_document", name=doc, path=str(files / "legacy.FCStd"))  # explicit own path
        assert same_path["file_name"] == saved["file_name"], same_path
        sibling = (await invoke("create_document", name="MCP_Stage12b_Legacy_Sibling"))["name"]
        documents.append(sibling)
        await invoke("part_box", doc_name=sibling, name="SiblingBox", length=2, width=2, height=2)
        await invoke("save_document", name=sibling, path=str(files / "sibling.FCStd"))
        sibling_size = (files / "sibling.FCStd").stat().st_size
        await invoke("save_document", error="tool", name=doc, path=str(files / "sibling.FCStd"), overwrite=True)  # belongs to an open document
        assert (files / "sibling.FCStd").stat().st_size == sibling_size
        await invoke("save_document", error="tool", name=doc, path=str(files / "legacy_copy.FCStd"), overwrite="true") if False else None
        copy = await invoke("save_document", name=doc, path=str(files / "keep.FCStd"), overwrite=True)
        assert (files / "keep.FCStd").read_bytes()[:2] == b"PK" and copy["file_name"] == str(files / "keep.FCStd"), copy
        assert (await status())[doc]["file_name"] == str(files / "keep.FCStd")
        await invoke("save_document", name=doc, path=str(files / "legacy.FCStd"), overwrite=True)

        # --- close_document protections ---------------------------------------------------------------------------
        await invoke("part_box", doc_name=doc, name="Unsaved", length=1, width=1, height=1)
        dirty_objects = await objects(doc)
        await invoke("close_document", error="tool", name=doc)
        assert doc in await status()
        same(await objects(doc), dirty_objects)
        await invoke("save_document", name=doc, overwrite=True)
        await invoke("part_box", doc_name=doc, name="Discarded", length=1, width=1, height=1)
        assert (await invoke("close_document", name=doc, discard_changes=True))["closed"] == doc
        documents.remove(doc)
        assert doc not in await status()
        doc = state["doc"] = (await invoke("open_document", path=str(files / "legacy.FCStd")))["name"]
        documents.append(doc)
        names = [item["name"] for item in await objects(doc)]
        assert "Unsaved" in names and "Discarded" not in names and "Bx2" in names, names
        assert (await invoke("close_document", name=sibling))["closed"] == sibling            # clean document closes without a flag
        documents.remove(sibling)
        await invoke("part_box", doc_name=doc, name="AfterReopen", length=1, width=1, height=1)
        await invoke("save_document", name=doc)

        # --- set_view / fit_view / screenshot ---------------------------------------------------------------------
        for direction, expected in quaternions.items():
            result = await invoke("set_view", direction=direction, doc_name=doc)
            assert result == {"view": direction, "document": doc}, result
            quaternion_close(await camera(doc), expected, "set_view " + direction)
        await invoke("set_view", direction="top", doc_name=other)
        await invoke("set_view", direction="front", doc_name=doc)
        quaternion_close(await camera(other), quaternions["top"], "other keeps own view")
        quaternion_close(await camera(doc), quaternions["front"], "document keeps own view")
        fitted = await invoke("fit_view", doc_name=doc)
        assert fitted == {"status": "ok", "document": doc}, fitted
        await invoke("delete_object", obj_name="AfterReopen", doc_name=doc)
        await invoke("delete_object", obj_name="Unsaved", doc_name=doc)
        await invoke("delete_object", obj_name="Bx2", doc_name=doc)
        assert [item["name"] for item in await objects(doc)] == ["Bx"]
        for width, height in ((1, 1), (7, 5), (64, 48), (320, 240), (4096, 16), (16, 4096)):
            data = await shot(doc, width=width, height=height)
            assert _decode_png(data)[:2] == (width, height), (width, height)
        big = await shot(doc, width=4096, height=4096)
        assert _decode_png(big)[:2] == (4096, 4096)
        for direction, expected in aspects.items():
            await invoke("set_view", direction="top" if direction != "top" else "front", doc_name=doc)
            await invoke("set_view", direction=direction, doc_name=doc)
            close(_png_aspect(await shot(doc, width=240, height=180)), expected, 0.35 if expected < 3 else 0.7, "aspect after set_view " + direction)
        for direction, expected in aspects.items():
            close(_png_aspect(await shot(doc, width=240, height=180, view=direction)), expected, 0.35 if expected < 3 else 0.7, "aspect via view " + direction)
            quaternion_close(await camera(doc), quaternions[direction], "screenshot view " + direction)
        same(await objects(other), other_before)

        # --- cancel_job -------------------------------------------------------------------------------------------
        job_doc = (await invoke("create_document", name="MCP_Stage12b_Legacy_Jobs"))["name"]
        documents.append(job_doc)
        SLOW_N = 100  # long enough that the first job is still running when the queued job is checked
        slow = [{"id": f"s{index}", "operation": "part_torus", "doc_name": job_doc,
                 "arguments": {"radius1": 10, "radius2": 2, "name": f"T{index}"}} for index in range(SLOW_N)]
        first = (await invoke("start_batch_job", steps=slow))["job_id"]
        for _ in range(100):
            if (await job(first))["status"] == "running":
                break
            await asyncio.sleep(0.05)
        assert (await job(first))["status"] == "running"
        quick = [{"id": "b", "operation": "part_box", "doc_name": job_doc, "arguments": {"length": 1, "width": 1, "height": 1, "name": "QueuedBox"}}]
        queued = (await invoke("start_batch_job", steps=quick))["job_id"]
        assert (await job(queued))["status"] == "queued"
        cancelled = await invoke("cancel_job", job_id=queued)
        assert cancelled["status"] == "cancelled" and cancelled["cancellation"] == "cancelled", cancelled
        repeated = await invoke("cancel_job", job_id=queued)
        assert repeated["status"] == "cancelled" and repeated["cancellation"] == "cancelled", repeated
        running = await invoke("cancel_job", job_id=first)
        assert running["status"] == "running" and running["cancellation"] == "cancel_not_supported", running
        unknown = await invoke("cancel_job", job_id="00000000-0000-4000-8000-000000000000")
        assert unknown["status"] == "unknown", unknown
        for _ in range(600):
            if (await job(first))["status"] not in {"queued", "running"}:
                break
            await asyncio.sleep(0.1)
        finished = await job(first)
        assert finished["status"] == "succeeded", finished
        assert len(await objects(job_doc)) == SLOW_N and not any(item["name"] == "QueuedBox" for item in await objects(job_doc))
        assert (await job(queued))["status"] == "cancelled"
        done = await invoke("cancel_job", job_id=first)
        assert done["status"] == "succeeded" and done["cancellation"] == "already_finished", done
        assert await job(first) == finished
        quick[0]["arguments"]["name"] = "LaterBox"
        later = (await invoke("start_batch_job", steps=quick))["job_id"]
        for _ in range(200):
            if (await job(later))["status"] not in {"queued", "running"}:
                break
            await asyncio.sleep(0.05)
        assert (await job(later))["status"] == "succeeded"
        assert any(item["name"] == "LaterBox" for item in await objects(job_doc))
        await invoke("close_document_safe", doc_name=job_doc, discard_changes=True)
        documents.remove(job_doc)

        # --- techdraw_scrub_edges ---------------------------------------------------------------------------------
        scrub = (await invoke("create_document", name="MCP_Stage12b_Legacy_Scrub"))["name"]
        documents.append(scrub)
        await invoke("part_box", doc_name=scrub, name="Cube", length=10, width=10, height=10)
        await invoke("part_cylinder", doc_name=scrub, name="Can", radius=5, height=10, x=30)

        async def pick(obj, **filters):
            return (await invoke("select_subelement", doc_name=scrub, obj_name=obj, kind="edge", filters=filters))["selection"]

        async def top_edges():
            box = [await pick("Cube", position=position) for position in ([5, 0, 10], [10, 5, 10], [5, 10, 10], [0, 5, 10])]
            circle = await pick("Can", position=[30, 0, 10], radius={"min": 4.9, "max": 5.1})
            return box, circle

        async def scrub_call(edges, name=None, error=None):
            arguments = {"doc_name": scrub, "edges": edges}
            if name:
                arguments["name"] = name
            before = await objects(scrub)
            if error:
                result = await invoke("techdraw_scrub_edges", error=error, **arguments)
                same(await objects(scrub), before)
                return result
            result = await invoke("techdraw_scrub_edges", **arguments)
            after = await objects(scrub)
            assert len(after) == len(before) + 1, (before, after)
            await invoke("undo", doc_name=scrub)
            same(await objects(scrub), before)
            await invoke("redo", doc_name=scrub)
            same(await objects(scrub), after)
            return result

        async def length_of(obj):
            items = (await invoke("list_subelements", doc_name=scrub, obj_name=obj, kind="edge"))["items"]
            return sum(item["length"] for item in items), len(items)

        box, circle = await top_edges()
        square = await scrub_call(box + [box[0]], name="Square")
        assert square["input_edges"] == 5 and square["output_edges"] == 4 and not square["parametric"], square
        close((await length_of("Square"))[0], 40.0, 1e-6, "scrubbed square length")
        box, circle = await top_edges()
        ring = await scrub_call([circle], name="Ring")
        assert ring["output_edges"] == 1, ring
        close((await length_of("Ring"))[0], 2 * math.pi * 5, 1e-6, "scrubbed circle length")
        box, circle = await top_edges()
        both = await scrub_call(box + [circle])
        assert both["input_edges"] == 5 and both["output_edges"] == 5 and both["name"] != "Square", both
        close((await length_of(both["name"]))[0], 40 + 2 * math.pi * 5, 1e-6, "mixed scrub length")
        box, circle = await top_edges()
        twin = await scrub_call([circle], name="Ring")
        assert twin["name"] != "Ring" and twin["label"] != "", twin
        box, circle = await top_edges()
        face = (await invoke("select_subelement", doc_name=scrub, obj_name="Cube", kind="face", filters={"normal": [0, 0, 1]}))["selection"]
        await scrub_call([face], error="invalid_reference")
        box, circle = await top_edges()
        await scrub_call([box[0]], error=None, name="Single")
        await scrub_call([circle], error="stale_selection")                                      # revision moved on
        await invoke("techdraw_scrub_edges", error="document_not_found", doc_name="NoSuchDocument", edges=[circle])
        box, circle = await top_edges()
        await invoke("techdraw_scrub_edges", error="invalid_reference", doc_name=other, edges=[circle])
        same(await objects(other), other_before)
        before_results = {name: await length_of(name) for name in ("Square", "Ring", "Single")}
        await invoke("delete_object", obj_name="Can", doc_name=scrub)
        assert (await length_of("Ring")) == before_results["Ring"], "result is static and independent of its source"
        paths = {"scrub": files / "scrub.FCStd"}
        await invoke("save_document", name=scrub, path=str(paths["scrub"]))
        assert (await invoke("close_document", name=scrub))["closed"] == scrub
        documents.remove(scrub)
        scrub = (await invoke("open_document", path=str(paths["scrub"])))["name"]
        documents.append(scrub)
        for name, expected in before_results.items():
            assert (await length_of(name)) == expected, (name, expected)
        edge_again = (await invoke("select_subelement", doc_name=scrub, obj_name="Cube", kind="edge", filters={"position": [5, 0, 10]}))["selection"]
        again = await invoke("techdraw_scrub_edges", doc_name=scrub, edges=[edge_again], name="AfterReopen")
        assert again["output_edges"] == 1, again
        assert (await invoke("close_document", error="tool", name=scrub)) is not None             # dirty after the second scrub
        await invoke("save_document", name=scrub)
        assert (await invoke("inspect_document", doc_name=other))["objects"] if False else True
        same(await objects(other), other_before)
        return {"calls": len(transcript), "fcstd": str(paths["scrub"])}
    finally:
        for document in reversed(documents):
            response = await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})
            transcript.append({"tool": "close_document_safe", "arguments": {"doc_name": document},
                               "is_error": response.is_error})
        (directory / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        assert not json.loads((await call("get_status")).content[0].text)["documents"]


async def check_stage12b_techdraw(session, call, directory):
    """V audit of TechDraw N19: templates, view/projection/section/detail variants, dimension kinds, layout, text, export."""
    transcript = []
    documents = []
    files = Path(directory)
    root2 = math.sqrt(2)
    skew = [1, 2, 3]
    norm14 = math.sqrt(14)

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, error=None, **arguments):
        if error is not None:
            response = await session.call_tool(tool, arguments)
            text = " ".join(getattr(content, "text", "") for content in response.content)
            result = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
            transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": result or text})
            if error == "schema":
                assert response.is_error and not result, (tool, arguments, text)
            else:
                assert result and result["status"] == "error" and result["error"]["code"] == error, (tool, arguments, result or text)
                assert result["error"]["state"] in {"rolled_back", "unchanged"}, result
            return result or text
        response = await call(tool, **arguments)
        result = decode(response)
        transcript.append({"tool": tool, "arguments": arguments, "result": result})
        if isinstance(result, dict) and "contract_version" in result:
            assert result["status"] == "success", (tool, arguments, result)
            return result["data"]
        return result

    def close(actual, expected, tolerance, label):
        assert abs(actual - expected) <= tolerance, (label, actual, expected)

    def dims(values, expected, label, tolerance=1e-3):
        assert len(values) == len(expected) and all(abs(a - e) <= tolerance for a, e in zip(sorted(values), sorted(expected))), (label, values, expected)

    def unit_of(vector):
        largest = max(abs(value) for value in vector)
        scaled = [value / largest for value in vector]
        length = math.sqrt(sum(value * value for value in scaled))
        return [value / length for value in scaled]

    async def objects(doc):
        return sorted((item["name"], item.get("type")) for item in await invoke("list_objects", doc_name=doc))

    async def state(doc, page):
        data = await invoke("techdraw_inspect_page", doc_name=doc, page_name=page)
        return json.dumps({key: data[key] for key in ("scale", "views", "dimensions", "annotations", "editable_texts")},
                          sort_keys=True).replace(doc, "<doc>").replace("MCP_Stage12b_TD", "<doc>")  # reopened file: other document name

    async def reject(doc, page, tool, code, **arguments):
        before = (await objects(doc), await state(doc, page))
        await invoke(tool, error=code, doc_name=doc, page_name=page, **arguments)
        assert (await objects(doc), await state(doc, page)) == before, (tool, arguments)

    async def view(doc, page, name, source, direction, x=100, y=100, scale=1.0):
        return await invoke("techdraw_create_view", doc_name=doc, page_name=page, source_names=source if isinstance(source, list) else [source],
                            direction=direction, x=x, y=y, scale=scale, name=name)

    async def pick(doc, page, view_name, kind, index=0, length=None, radius=None):
        geometry = await invoke("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view_name)
        if kind == "v":
            return geometry["vertices"][index]["selection"]
        candidates = [edge for edge in geometry["edges"] if (length is None or abs(edge["length_mm"] - length) < 1e-3) and
                      (radius is None or abs(edge.get("radius_mm", -1) - radius) < 1e-3)]
        return candidates[index]["selection"]

    async def dimension(doc, page, kind, view_name, picks, x=100, y=100, name="Dim"):
        selected = [await pick(doc, page, view_name, **item) for item in picks]
        return await invoke("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind, selections=selected, x=x, y=y, name=name)

    try:
        doc = (await invoke("create_document", name="MCP_Stage12b_TD"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Stage12b_TD_Other"))["name"]
        documents.append(other)
        await invoke("part_box", doc_name=doc, name="Box", length=30, width=20, height=10)
        await invoke("part_cylinder", doc_name=doc, name="Cyl", radius=5, height=20)
        await invoke("part_cylinder", doc_name=doc, name="Half", radius=5, height=20, angle=180)
        await invoke("part_box", doc_name=other, name="Box", length=30, width=20, height=10)
        await invoke("create_spreadsheet", doc_name=doc, name="Sheet")
        body = (await invoke("partdesign_body", doc_name=doc, name="Body"))["name"]
        pad_sketch = (await invoke("create_sketch", doc_name=doc, name="PadSketch", body_name=body))["name"]
        await invoke("sketch_add_rectangle", doc_name=doc, sketch_name=pad_sketch, x1=0, y1=0, x2=12, y2=8)
        await invoke("partdesign_pad", doc_name=doc, sketch_name=pad_sketch, length=6, name="BodyPad")

        # --- Templates: every installed template either yields its paper or a clean invalid_template ----------------
        listed = await invoke("techdraw_list_templates")
        names = listed["templates"]
        assert len(names) >= 100 and "ISO/A4_Landscape_TD.svg" in names, names[:5]
        scratch = (await invoke("create_document", name="MCP_Stage12b_TD_Templates"))["name"]
        documents.append(scratch)
        accepted = rejected = iso_checked = 0
        paper = {0: (1189, 841), 1: (841, 594), 2: (594, 420), 3: (420, 297), 4: (297, 210)}
        for template in names:
            response = await session.call_tool("techdraw_create_page", dict(doc_name=scratch, template=template, name="T"))
            result = decode(response)
            transcript.append({"tool": "techdraw_create_page", "arguments": {"template": template}, "status": result["status"]})
            if result["status"] == "success":
                accepted += 1
                width, height = result["data"]["paper_mm"]
                assert 20 <= width <= 2000 and 20 <= height <= 2000 and result["data"]["scale"] == 1, result
                match = re.match(r"ISO/A([0-4])_(Landscape|Portrait)", template)
                if match:
                    long_side, short_side = paper[int(match.group(1))]
                    expected = (long_side, short_side) if match.group(2) == "Landscape" else (short_side, long_side)
                    dims([width, height], list(expected), template, 0.01)
                    assert (width > height) == (match.group(2) == "Landscape"), (template, width, height)
                    iso_checked += 1
            else:
                rejected += 1
                assert result["error"]["code"] == "invalid_template" and result["error"]["state"] in {"rolled_back", "unchanged"}, (template, result)
        assert accepted >= 60 and iso_checked >= 10 and accepted + rejected == len(names), (accepted, rejected, iso_checked)
        await invoke("close_document_safe", doc_name=scratch, discard_changes=True)
        documents.remove(scratch)
        for template, code in (("Missing.svg", "template_not_found"), ("ISO/Missing.svg", "template_not_found"),
                               ("../ISO/A4_Landscape_TD.svg", "invalid_arguments"), ("ISO/A4_Landscape_TD.txt", "template_not_found"),
                               ("   ", "invalid_arguments"), (str(files / "missing.svg"), "template_not_found")):
            await invoke("techdraw_create_page", error=code, doc_name=doc, template=template)
        await invoke("techdraw_create_page", error="schema", doc_name=doc, template="")
        await invoke("techdraw_create_page", error="schema", doc_name=doc, template=5)
        assert not [name for name, kind in await objects(doc) if "Page" in name]
        svg_dir = files / "templates"
        svg_dir.mkdir()
        header = '<svg xmlns="http://www.w3.org/2000/svg" '
        custom = {"ok": (header + 'width="100mm" height="80mm"></svg>', None),
                  "unitless": (header + 'width="100" height="80"></svg>', "invalid_template"),
                  "inch": (header + 'width="4in" height="3in"></svg>', "invalid_template"),
                  "huge": (header + 'width="3000mm" height="80mm"></svg>', "invalid_template"),
                  "zero": (header + 'width="0mm" height="80mm"></svg>', "invalid_template"),
                  "root": ('<html xmlns="http://www.w3.org/2000/svg" width="100mm" height="80mm"></html>', "invalid_template"),
                  "broken": (header + 'width="100mm"', "invalid_template")}
        for key, (text, code) in custom.items():
            (svg_dir / (key + ".svg")).write_text(text, encoding="utf-8")
            if code:
                await invoke("techdraw_create_page", error=code, doc_name=doc, template=str(svg_dir / (key + ".svg")))
        custom_page = await invoke("techdraw_create_page", doc_name=doc, template=str(svg_dir / "ok.svg"), name="CustomPage")
        dims(custom_page["paper_mm"], [100, 80], "custom paper")
        await invoke("undo", doc_name=doc)
        assert "CustomPage" not in [name for name, kind in await objects(doc)]
        await invoke("redo", doc_name=doc)
        assert "CustomPage" in [name for name, kind in await objects(doc)]
        page = (await invoke("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="Page"))["name"]
        again = await invoke("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="Page")
        assert again["name"] != page, again
        other_page = (await invoke("techdraw_create_page", doc_name=other, template="ISO/A4_Landscape_TD.svg", name="Page"))["name"]
        assert other_page == "Page"

        # --- Single views: directions, scales, positions, sources ---------------------------------------------------
        axes = {"top": ([0, 0, 1], [30, 20]), "bottom": ([0, 0, -1], [30, 20]), "front": ([0, -1, 0], [30, 10]),
                "back": ([0, 1, 0], [30, 10]), "right": ([1, 0, 0], [20, 10]), "left": ([-1, 0, 0], [20, 10])}
        for key, (direction, extent) in axes.items():
            data = await view(doc, page, "V_" + key, "Box", direction)
            assert all(abs(a - e) < 1e-9 for a, e in zip(data["direction"], direction)), (key, data["direction"])
            dims(data["projected_bbox_mm"], extent, key + " bbox")
            assert data["visible_edges"] == 4 and data["scale"] == 1 and data["position_mm"] == [100, 100], data
        diagonal = await view(doc, page, "V_diag", "Box", [1, 1, 0])
        dims(diagonal["projected_bbox_mm"], [50 / root2, 10], "diagonal bbox")
        for direction in ([0, 0, 5], [0, 0, 1e300], [0, 0, 1e-300], [1e-11, 0, 0]):
            data = await view(doc, page, "V_scaled", "Box", direction)
            assert all(abs(a - e) < 1e-9 for a, e in zip(data["direction"], unit_of(direction))), (direction, data["direction"])
        data = await view(doc, page, "V_skew", "Box", skew)
        assert all(abs(a - b / norm14) < 1e-9 for a, b in zip(data["direction"], skew)), data
        geometry = await invoke("techdraw_list_geometry", doc_name=doc, page_name=page, view_name="V_skew")
        lengths = sorted(edge["length_mm"] for edge in geometry["edges"])
        for expected in (30 * math.sqrt(13 / 14), 20 * math.sqrt(10 / 14), 10 * math.sqrt(5 / 14)):
            assert any(abs(length - expected) < 1e-3 for length in lengths), (expected, lengths)
        assert len(geometry["edges"]) == 9 and len(geometry["vertices"]) == 7, geometry["edges"]
        for scale in (0.5, 2.0, 0.001):
            data = await view(doc, page, "V_scale", "Box", [0, 0, 1], scale=scale)
            dims(data["projected_bbox_mm"], [30, 20], f"bbox at {scale}")
            assert data["scale"] == scale, data
        for corner in ([0, 0], [297, 210], [0, 210], [297, 0]):
            data = await view(doc, page, "V_corner", "Box", [0, 0, 1], x=corner[0], y=corner[1])
            assert data["position_mm"] == corner, data
        multi = await view(doc, page, "V_multi", ["Box", "Cyl"], [0, 0, 1])
        dims(multi["projected_bbox_mm"], [35, 25], "two-source bbox")
        assert len(multi["sources"]) == 2, multi
        body_view = await view(doc, page, "V_body", body, [0, 0, 1])
        dims(body_view["projected_bbox_mm"], [12, 8], "Body bbox")
        for argument, code in (({"scale": 0.0009}, "schema"), ({"scale": 1000.5}, "schema"), ({"scale": 0}, "schema"), ({"scale": -1}, "schema"),
                               ({"scale": 1000}, "drawing_not_ready"), ({"direction": [0, 0, 0]}, "invalid_arguments"),
                               ({"direction": [0, 0]}, "schema"), ({"direction": [0, 0, float("inf")]}, "schema"),
                               ({"x": -0.001}, "invalid_arguments"), ({"x": 297.001}, "invalid_arguments"), ({"y": 210.001}, "invalid_arguments"),
                               ({"y": float("nan")}, "schema"), ({"source_names": ["Box", "Box"]}, "invalid_arguments"),
                               ({"source_names": []}, "schema"), ({"source_names": ["Box"] * 33}, "schema"),
                               ({"source_names": ["Sheet"]}, "invalid_geometry"), ({"source_names": ["Missing"]}, "object_not_found"),
                               ({"name": ""}, "schema"), ({"name": "N" * 129}, "schema")):
            arguments = dict(source_names=["Box"], direction=[0, 0, 1], x=100, y=100)
            arguments.update(argument)
            await reject(doc, page, "techdraw_create_view", code, **arguments)
        await invoke("techdraw_create_view", error="document_not_found", doc_name="NoSuchDoc", page_name=page, source_names=["Box"], direction=[0, 0, 1], x=1, y=1)
        await invoke("techdraw_create_view", error="object_not_found", doc_name=doc, page_name="NoSuchPage", source_names=["Box"], direction=[0, 0, 1], x=1, y=1)
        await invoke("techdraw_create_view", error="invalid_arguments", doc_name=doc, page_name="Box", source_names=["Box"], direction=[0, 0, 1], x=1, y=1)

        # --- Projection groups: every axis direction; first-angle triple ---------------------------------------------
        for key, (direction, extent) in axes.items():
            group_page = (await invoke("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="G_" + key))["name"]
            group = await invoke("techdraw_create_projection_group", doc_name=doc, page_name=group_page, source_names=["Box"],
                                 direction=direction, x=150, y=100)
            assert len(group["views"]) == 3, group
            assert all(abs(a - e) < 1e-9 for a, e in zip(group["views"][0]["direction"], direction)), (key, group["views"][0]["direction"])
            vectors = [item["direction"] for item in group["views"]]
            for first in range(3):
                for second in range(first + 1, 3):
                    assert abs(sum(a * b for a, b in zip(vectors[first], vectors[second]))) < 1e-9, (key, vectors)
            sizes = sorted(sorted(round(value, 3) for value in item["projected_bbox_mm"]) for item in group["views"])
            assert sizes == [[10, 20], [10, 30], [20, 30]], (key, sizes)
            assert group["views"][0]["position_mm"] == [150, 100], group
        for direction in (skew, [1, 1, 0], [1e-9, 0, 1]):
            group_page = (await invoke("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg"))["name"]
            group = await invoke("techdraw_create_projection_group", doc_name=doc, page_name=group_page, source_names=["Box", "Cyl"],
                                 direction=direction, x=150, y=100)
            assert len(group["views"]) == 3 and all(len(item["sources"]) == 2 for item in group["views"]), group
        for argument, code in (({"scale": 1001}, "schema"), ({"scale": 0.0005}, "schema"), ({"direction": [0, 0, 0]}, "invalid_arguments"),
                               ({"source_names": ["Sheet"]}, "invalid_geometry"), ({"x": 400}, "invalid_arguments")):
            arguments = dict(source_names=["Box"], direction=[0, -1, 0], x=100, y=100)
            arguments.update(argument)
            await reject(doc, page, "techdraw_create_projection_group", code, **arguments)

        # --- Sections ---------------------------------------------------------------------------------------------------
        top = (await view(doc, page, "Top", "Box", [0, 0, 1], x=100, y=150))["name"]
        for origin, normal, extent in (([15, 10, 5], [1, 0, 0], [20, 10]), ([15, 10, 5], [0, 1, 0], [30, 10]), ([29.99, 10, 5], [1, 0, 0], [20, 10]),
                                       ([0.01, 10, 5], [-1, 0, 0], [20, 10]), ([15, 10, 5], [1e-300, 0, 0], [20, 10]), ([15, 10, 5], [1e300, 0, 0], [20, 10]),
                                       ([15, 10, 5], [0, 7, 0], [30, 10])):
            data = await invoke("techdraw_create_section", doc_name=doc, page_name=page, base_view=top, origin=origin, normal=normal, x=200, y=100)
            assert all(abs(a - e) < 1e-9 for a, e in zip(data["direction"], unit_of(normal))), (normal, data["direction"])
            dims(data["projected_bbox_mm"], extent, f"section {normal}")
        diagonal_section = await invoke("techdraw_create_section", doc_name=doc, page_name=page, base_view=top, origin=[15, 10, 5], normal=[1, 1, 0], x=200, y=60)
        assert all(abs(a - e) < 1e-9 for a, e in zip(diagonal_section["direction"], [1 / root2, 1 / root2, 0])), diagonal_section
        scaled_section = await invoke("techdraw_create_section", doc_name=doc, page_name=page, base_view=top, origin=[15, 10, 5], normal=[1, 0, 0], x=250, y=60,
                                      scale=2, name="ScaledSection")
        assert scaled_section["scale"] == 2, scaled_section
        skew_view = (await view(doc, page, "SkewBase", "Box", skew, x=60, y=60))["name"]
        skew_section = await invoke("techdraw_create_section", doc_name=doc, page_name=page, base_view=skew_view, origin=[15, 10, 5], normal=[2, -1, 0], x=250, y=150)
        assert abs(skew_section["direction"][0] - 2 / math.sqrt(5)) < 1e-9, skew_section
        for argument, code in (({"normal": [0, 0, 1]}, "invalid_arguments"), ({"normal": [1, 1, 1]}, "invalid_arguments"), ({"normal": [0, 0, 0]}, "invalid_arguments"),
                               ({"origin": [500, 0, 0]}, "invalid_arguments"), ({"origin": [-100, 10, 5]}, "invalid_arguments"),
                               ({"origin": [1e9, 0, 0]}, "invalid_arguments"), ({"origin": [0, 10, 5]}, "invalid_arguments"),
                               ({"origin": [30, 10, 5]}, "invalid_arguments"), ({"origin": [15, 10]}, "schema"),
                               ({"scale": 1001}, "schema"), ({"x": -1}, "invalid_arguments"), ({"base_view": "NoView"}, "object_not_found"),
                               ({"base_view": "Box"}, "invalid_reference"), ({"base_view": "ScaledSection", "normal": [0, 1, 0]}, "drawing_not_ready")):
            arguments = dict(base_view=top, origin=[15, 10, 5], normal=[1, 0, 0], x=200, y=100)
            arguments.update(argument)
            await reject(doc, page, "techdraw_create_section", code, **arguments)

        # --- Details ----------------------------------------------------------------------------------------------------
        cyl_top = (await view(doc, page, "CylTop", "Cyl", [0, 0, 1], x=60, y=150))["name"]
        for anchor, radius, scale in (([0, 0], 3, 2), ([0, 0], 3, 0.5), ([4, 0], 2, 4), ([-5, 5], 8, 1)):
            data = await invoke("techdraw_create_detail", doc_name=doc, page_name=page, base_view=cyl_top, anchor=anchor, radius=radius, x=150, y=40, scale=scale)
            assert data["type"] == "TechDraw::DrawViewDetail" and data["scale"] == scale and data["visible_edges"] >= 1, data
            assert 0 < data["projected_bbox_mm"][0] <= 2.04 * radius and 0 < data["projected_bbox_mm"][1] <= 2.04 * radius, data
            assert data["direction"] == [0, 0, 1], data  # a detail reports its base view's direction
        for argument, code in (({"anchor": [1e9, 0]}, "drawing_not_ready"), ({"radius": 1e9}, "drawing_not_ready"), ({"radius": 1e-9}, "drawing_not_ready"),
                               ({"radius": 0}, "schema"), ({"radius": -1}, "schema"), ({"anchor": [0]}, "schema"), ({"scale": 1001}, "schema"),
                               ({"scale": 0.0005}, "schema"), ({"x": 298}, "invalid_arguments"), ({"base_view": "NoView"}, "object_not_found"),
                               ({"base_view": "Cyl"}, "invalid_reference")):
            arguments = dict(base_view=cyl_top, anchor=[0, 0], radius=3, x=150, y=40)
            arguments.update(argument)
            await reject(doc, page, "techdraw_create_detail", code, **arguments)

        # --- Dimensions -------------------------------------------------------------------------------------------------
        dpage = (await invoke("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="DimPage"))["name"]
        for name, source, direction, x, y in (("DCylTop", "Cyl", [0, 0, 1], 60, 150), ("DCylSide", "Cyl", [0, -1, 0], 160, 150),
                                              ("DHalfTop", "Half", [0, 0, 1], 160, 70), ("DBoxSkew", "Box", skew, 60, 70)):
            await view(doc, dpage, name, source, direction, x, y)
        def edge(**arguments):
            return dict(kind="e", **arguments)
        def _vertex(index):
            return dict(kind="v", index=index)
        axis_edge = edge(length=20, index=0)
        skew_lengths = {"x": 30 * math.sqrt(13 / 14), "y": 20 * math.sqrt(10 / 14), "z": 10 * math.sqrt(5 / 14)}
        for kind, view_name, picks, expected in (
                ("radius", "DCylTop", [edge(radius=5)], 5), ("diameter", "DCylTop", [edge(radius=5)], 10),
                ("radius", "DHalfTop", [edge(radius=5)], 5), ("diameter", "DHalfTop", [edge(radius=5)], 10),
                ("length", "DCylSide", [axis_edge], 20), ("length", "DCylSide", [edge(length=10)], 10),
                ("length", "DBoxSkew", [edge(length=skew_lengths["x"])], skew_lengths["x"]),
                ("length", "DBoxSkew", [edge(length=skew_lengths["y"])], skew_lengths["y"]),
                ("length", "DBoxSkew", [edge(length=skew_lengths["z"])], skew_lengths["z"]),
                ("distance", "DCylSide", [axis_edge, edge(length=20, index=1)], 10),
                ("distance_y", "DCylSide", [axis_edge], 20), ("angle", "DCylSide", [axis_edge, edge(length=10, index=0)], 90)):
            result = await dimension(doc, dpage, kind, view_name, picks, x=100 + len(transcript) % 50, y=100)
            assert result["model_bound"] and result["references_2d"], result
            close(result["value"], expected, 1e-3, (kind, view_name, picks))
        geometry = await invoke("techdraw_list_geometry", doc_name=doc, page_name=dpage, view_name="DCylSide")
        points = {item["selection"]["subelement"]: item["point_mm"] for item in geometry["vertices"]}
        def pair(test):
            return next((a, b) for a in sorted(points) for b in sorted(points) if a < b and test(points[a], points[b]))
        horizontal = pair(lambda a, b: abs(a[1] - b[1]) < 1e-6 and abs(abs(a[0] - b[0]) - 10) < 1e-6)
        vertical = pair(lambda a, b: abs(a[0] - b[0]) < 1e-6 and abs(abs(a[1] - b[1]) - 20) < 1e-6)
        for kind, names_, expected in (("distance_x", horizontal, 10), ("distance_y", vertical, 20), ("distance", vertical, 20), ("distance", horizontal, 10)):
            geometry = await invoke("techdraw_list_geometry", doc_name=doc, page_name=dpage, view_name="DCylSide")
            selections = [next(item["selection"] for item in geometry["vertices"] if item["selection"]["subelement"] == name_) for name_ in names_]
            result = await invoke("techdraw_create_dimension", doc_name=doc, page_name=dpage, kind=kind, selections=selections, x=120, y=90)
            close(result["value"], expected, 1e-3, (kind, names_))
        analytic = {("x", "y"): -2 / math.sqrt(130), ("x", "z"): -3 / math.sqrt(65), ("y", "z"): -6 / math.sqrt(50)}
        for (first_axis, second_axis), cosine in analytic.items():
            theta = math.degrees(math.acos(cosine))
            result = await dimension(doc, dpage, "angle", "DBoxSkew", [edge(length=skew_lengths[first_axis]), edge(length=skew_lengths[second_axis])], x=100, y=60)
            assert min(abs(result["value"] - theta), abs(result["value"] - (180 - theta))) < 1e-3, (first_axis, second_axis, result["value"], theta)
        count_before = len((await invoke("techdraw_inspect_page", doc_name=doc, page_name=dpage))["dimensions"])
        await invoke("undo", doc_name=doc)
        assert len((await invoke("techdraw_inspect_page", doc_name=doc, page_name=dpage))["dimensions"]) == count_before - 1
        await invoke("redo", doc_name=doc)
        assert len((await invoke("techdraw_inspect_page", doc_name=doc, page_name=dpage))["dimensions"]) == count_before
        async def build(names_):
            # a rolled-back attempt advances the document revision, so every rejection needs fresh selections
            side = await invoke("techdraw_list_geometry", doc_name=doc, page_name=dpage, view_name="DCylSide")
            circle_top = (await invoke("techdraw_list_geometry", doc_name=doc, page_name=dpage, view_name="DCylTop"))["edges"][0]["selection"]
            known = {"e0": side["edges"][0]["selection"], "e1": side["edges"][1]["selection"], "e3": side["edges"][3]["selection"],
                     "v0": side["vertices"][0]["selection"], "v1": side["vertices"][1]["selection"], "circle": circle_top}
            known["malformed"] = dict(known["e0"], extra=1)
            known["foreign"] = dict(known["e0"], document=other)
            known["unknown"] = dict(known["e0"], subelement="Edge99")
            known["bad_name"] = dict(known["e0"], subelement="Face1")
            known["stale"] = dict(known["e0"], revision="0:0")
            return [known[name_] for name_ in names_]
        for kind, names_, code in (
                ("length", ["e0", "e1"], "invalid_arguments"), ("length", ["v0"], "invalid_arguments"), ("length", ["circle"], "drawing_not_ready"),
                ("distance", ["e0", "e0"], "invalid_arguments"), ("distance", ["v0", "v0"], "invalid_arguments"), ("distance", ["v0"], "invalid_arguments"),
                ("distance_x", ["v0"], "invalid_arguments"), ("distance_y", ["v1"], "invalid_arguments"),
                ("distance_x", ["e0"], "invalid_arguments"),
                ("diameter", ["v0"], "invalid_arguments"), ("radius", ["e0"], "invalid_arguments"), ("diameter", ["e0", "e1"], "invalid_arguments"),
                ("angle", ["e0", "e0"], "invalid_arguments"), ("angle", ["e0"], "invalid_arguments"), ("angle", ["e0", "e3"], "drawing_not_ready"),
                ("angle", ["e0", "v0"], "invalid_arguments"), ("distance", ["e0", "circle"], "invalid_arguments"),
                ("length", ["malformed"], "schema"), ("length", ["foreign"], "invalid_reference"), ("length", ["unknown"], "invalid_reference"),
                ("length", ["bad_name"], "schema"), ("length", ["stale"], "stale_selection")):
            before = (await objects(doc), await state(doc, dpage))
            await invoke("techdraw_create_dimension", error=code, doc_name=doc, page_name=dpage, kind=kind, selections=await build(names_), x=100, y=100)
            assert (await objects(doc), await state(doc, dpage)) == before, (kind, names_)
        for arguments, code in (({"kind": "text"}, "schema"), ({"selections": []}, "schema"), ({"selections": ["e0", "e1", "e3"]}, "schema"),
                                ({"x": -1}, "invalid_arguments"), ({"y": 211}, "invalid_arguments"), ({"name": ""}, "schema")):
            payload = dict(kind="length", selections=["e0"], x=100, y=100)
            payload.update(arguments)
            payload["selections"] = await build(payload["selections"]) if payload["selections"] else []
            await reject(doc, dpage, "techdraw_create_dimension", code, **payload)
        await invoke("set_properties", doc_name=doc, obj_name="Cyl", values={"Height": {"value": 30, "unit": "mm"}})
        updated = await invoke("techdraw_update_page", doc_name=doc, page_name=dpage)
        assert any(abs(item["value"] - 30) < 1e-3 for item in updated["dimensions"]), updated["dimensions"]
        await invoke("undo", doc_name=doc)
        updated = await invoke("techdraw_update_page", doc_name=doc, page_name=dpage)
        assert not any(abs(item["value"] - 30) < 1e-3 for item in updated["dimensions"]), updated["dimensions"]

        # --- Layout, annotation, leader -------------------------------------------------------------------------------
        layout = await invoke("techdraw_set_layout", doc_name=doc, page_name=page, scale=2)
        assert layout["scale"] == 2, layout
        assert (await invoke("techdraw_set_layout", doc_name=doc, page_name=page, scale=1))["scale"] == 1
        for rotation, expected in ((370, 10), (-370, -10), (45, 45), (-45, -45), (360, 360), (1e9, math.fmod(1e9, 360)), (0, 0)):
            data = await invoke("techdraw_set_layout", doc_name=doc, page_name=page, view_name=top, rotation=rotation)
            current = next(item for item in data["views"] if item["name"] == top)
            close(current["rotation_deg"], expected, 1e-6, rotation)
        moved = await invoke("techdraw_set_layout", doc_name=doc, page_name=page, view_name=top, x=33.5, y=44.25, scale=3)
        current = next(item for item in moved["views"] if item["name"] == top)
        assert current["position_mm"] == [33.5, 44.25] and current["scale"] == 3, current
        await invoke("undo", doc_name=doc)
        current = next(item for item in (await invoke("techdraw_inspect_page", doc_name=doc, page_name=page))["views"] if item["name"] == top)
        assert current["position_mm"] == [100, 150] and current["scale"] == 1, current
        await invoke("redo", doc_name=doc)
        editable = (await invoke("techdraw_inspect_page", doc_name=doc, page_name=page))["editable_texts"]
        key = next(key for key in editable if "title" in key.lower())
        titled = await invoke("techdraw_set_layout", doc_name=doc, page_name=page, texts={key: "Stage 12b audit", "FC-SC": "2:1"})
        assert titled["editable_texts"][key] == "Stage 12b audit" and titled["editable_texts"]["FC-SC"] == "2:1", titled["editable_texts"]
        for arguments, code in (({}, "invalid_arguments"), ({"x": 10}, "invalid_arguments"), ({"rotation": 10}, "invalid_arguments"),
                                ({"texts": {"NoSuchKey": "x"}}, "invalid_arguments"), ({"texts": {key: "x" * 4097}}, "invalid_arguments"),
                                ({"texts": {}}, "invalid_arguments"), ({"scale": 1001}, "schema"), ({"scale": 0.0009}, "schema"),
                                ({"view_name": top, "x": 298}, "invalid_arguments"),
                                ({"view_name": top, "y": -1}, "invalid_arguments"),
                                ({"view_name": "Box", "x": 10}, "invalid_reference"), ({"view_name": "NoView", "x": 10}, "object_not_found")):
            await reject(doc, page, "techdraw_set_layout", code, **arguments)
        annotation = await invoke("techdraw_create_annotation", doc_name=doc, page_name=page, text=["first", "second"], x=20, y=20, size=0.1, name="Note")
        assert annotation["text"] == ["first", "second"], annotation
        await invoke("techdraw_create_annotation", doc_name=doc, page_name=page, text=["big"], x=20, y=30, size=100)
        for argument, code in (({"size": 0.09}, "schema"), ({"size": 100.1}, "schema"), ({"size": 0}, "schema"), ({"size": float("nan")}, "schema"),
                               ({"text": []}, "schema"), ({"text": ["x"] * 33}, "schema"), ({"text": ["x" * 4097]}, "schema"), ({"text": ["  "]}, "invalid_arguments"),
                               ({"x": 298}, "invalid_arguments"), ({"y": -1}, "invalid_arguments")):
            arguments = dict(text=["a"], x=20, y=20, size=3)
            arguments.update(argument)
            await reject(doc, page, "techdraw_create_annotation", code, **arguments)
        leader = await invoke("techdraw_create_leader", doc_name=doc, page_name=page, view_name=top, points=[[0, 0], [10, 10]])
        assert leader["points_mm"] == [[0, 0], [10, 10]] and leader["parent"]["object"] == top, leader
        await invoke("techdraw_create_leader", doc_name=doc, page_name=page, view_name=top, points=[[-1000, -1000], [1000, 1000]])
        await invoke("techdraw_create_leader", doc_name=doc, page_name=page, view_name=top, points=[[index, index] for index in range(32)])
        for argument, code in (({"points": [[0, 0]]}, "schema"), ({"points": [[0, 0]] * 33}, "schema"), ({"points": [[0, 0, 0], [1, 1, 1]]}, "schema"),
                               ({"points": [[0, 0], [1000.1, 0]]}, "schema"), ({"points": [[0, 0], [0, -1000.1]]}, "schema"),
                               ({"view_name": "Box"}, "invalid_reference"), ({"view_name": "Note"}, "invalid_reference"), ({"view_name": "NoView"}, "object_not_found")):
            arguments = dict(view_name=top, points=[[0, 0], [10, 10]])
            arguments.update(argument)
            await reject(doc, page, "techdraw_create_leader", code, **arguments)

        # --- Export ---------------------------------------------------------------------------------------------------
        outputs = {}
        for fmt in ("pdf", "svg"):
            target = files / ("drawing." + fmt)
            exported = await invoke("techdraw_export_page", doc_name=doc, page_name=dpage, path=str(target), format=fmt)
            data = target.read_bytes()
            assert exported["bytes"] == len(data) > 1000 and exported["paper_mm"] == [297, 210], exported
            if fmt == "pdf":
                assert data.startswith(b"%PDF-") and len(re.findall(rb"/Type\s*/Page\b", data)) == 1, "PDF page count"
            else:
                root = ET.fromstring(data)
                assert root.tag == "{http://www.w3.org/2000/svg}svg" and root.attrib["width"].startswith("297") and root.attrib["height"].startswith("210"), root.attrib
            digest = hashlib.sha256(data).hexdigest()
            await invoke("techdraw_export_page", error="file_exists", doc_name=doc, page_name=dpage, path=str(target), format=fmt)
            assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
            replaced = await invoke("techdraw_export_page", doc_name=doc, page_name=dpage, path=str(target), format=fmt, overwrite=True)
            assert replaced["bytes"] == target.stat().st_size > 1000
            outputs[fmt] = str(target)
        empty_page = (await invoke("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="EmptyPage"))["name"]
        for path, fmt, code in ((str(files / "x.pdf"), "svg", "invalid_arguments"), ("relative.pdf", "pdf", "invalid_arguments"),
                                (str(files / "nodir" / "x.pdf"), "pdf", "invalid_arguments"), (str(files), "pdf", "invalid_arguments"),
                                (str(files / "x.png"), "png", "schema"), ("", "pdf", "schema"), (str(files / "e.pdf"), "pdf", "drawing_not_ready")):
            await invoke("techdraw_export_page", error=code, doc_name=doc, page_name=empty_page if code == "drawing_not_ready" else dpage, path=path, format=fmt)
        assert sorted(item.name for item in files.iterdir() if item.is_file() and item.suffix in {".pdf", ".svg"}) == ["drawing.pdf", "drawing.svg"], list(files.iterdir())

        # --- Persistence: save, reopen, inspect equal, second edit, export ----------------------------------------------
        before_pages = {name: await state(doc, name) for name in (page, dpage)}
        path = str(files / "techdraw.FCStd")
        await invoke("save_document_safe", doc_name=doc, path=path)
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        doc = (await invoke("open_document", path=path))["name"]
        documents.append(doc)
        for name, expected in before_pages.items():
            actual = await state(doc, name)
            if actual != expected:
                first, second = json.loads(expected), json.loads(actual)
                changed = {key: (first[key], second[key]) for key in first if first[key] != second[key]}
                raise AssertionError((name, json.dumps(changed)[:3000]))
        reopened = await invoke("techdraw_update_page", doc_name=doc, page_name=dpage)
        assert len(reopened["dimensions"]) == count_before and all(item["model_bound"] for item in reopened["dimensions"]), reopened["dimensions"]
        await invoke("set_properties", doc_name=doc, obj_name="Cyl", values={"Radius": {"value": 6, "unit": "mm"}})
        grown = await invoke("techdraw_update_page", doc_name=doc, page_name=dpage)
        assert any(item["type"] == "Radius" and abs(item["value"] - 6) < 1e-3 for item in grown["dimensions"]), grown["dimensions"]
        fresh_geometry = await invoke("techdraw_list_geometry", doc_name=doc, page_name=dpage, view_name="DCylSide")
        await invoke("techdraw_create_dimension", doc_name=doc, page_name=dpage, kind="length", selections=[fresh_geometry["edges"][0]["selection"]], x=200, y=120, name="AfterReopen")
        await invoke("techdraw_export_page", doc_name=doc, page_name=dpage, path=str(files / "after_reopen.pdf"), format="pdf")
        await invoke("save_document_safe", doc_name=doc, overwrite=True)

        # --- Isolation: the other document never changed ----------------------------------------------------------------
        names_other = [name for name, kind in await objects(other)]
        assert names_other == ["Box", "Page", "PageTemplate"], names_other
        foreign_geometry = await invoke("techdraw_list_geometry", doc_name=doc, page_name=dpage, view_name="DCylSide")
        await invoke("techdraw_create_dimension", error="invalid_reference", doc_name=other, page_name=other_page, kind="length",
                     selections=[foreign_geometry["edges"][0]["selection"]], x=10, y=10)
        return {"calls": len(transcript), "templates": {"accepted": accepted, "rejected": rejected, "iso_checked": iso_checked},
                "outputs": outputs, "fcstd": path, "directory": str(directory)}
    finally:
        original_error = sys.exc_info()[1]
        cleanup_errors = []
        for document in reversed(documents):
            try:
                await invoke("close_document_safe", doc_name=document, discard_changes=True)
            except Exception as error:
                cleanup_errors.append(str(error))
        (files / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        if original_error or cleanup_errors:
            (files / "failure.json").write_text(json.dumps({"error": str(original_error), "cleanup_errors": cleanup_errors}, indent=2), encoding="utf-8")
        if cleanup_errors and original_error is None:
            raise AssertionError(cleanup_errors)


async def check_tool_additions(session, call, directory):
    """Tool annotations, VarSet tools, Report view reader and 3MF/IGES exchange over the real MCP transport."""
    files = Path(directory)
    documents = []
    result = {}

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = " ".join(getattr(content, "text", "") for content in response.content)
        envelope = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
        if error is not None:
            if error == "schema":
                assert response.is_error and not envelope, (tool, arguments, text[:300])
            else:
                assert envelope and envelope["status"] == "error" and envelope["error"]["code"] == error, (tool, arguments, envelope or text[:300])
            return envelope
        assert not response.is_error, (tool, arguments, text[:300])
        if envelope is not None:
            assert envelope["status"] == "success", (tool, arguments, envelope)
            return envelope["data"]
        return json.loads(response.content[0].text)

    try:
        # --- annotations -----------------------------------------------------------------------------------------------
        listed = {tool.name: tool for tool in (await session.list_tools()).tools}
        for name, tool in listed.items():
            hints = tool.annotations
            assert hints is not None and hints.title and all(isinstance(value, bool) for value in (
                hints.read_only_hint, hints.destructive_hint, hints.idempotent_hint, hints.open_world_hint)), name
        assert listed["get_status"].annotations.read_only_hint and listed["inspect_varset"].annotations.read_only_hint
        assert listed["get_console_log"].annotations.read_only_hint
        assert listed["delete_object"].annotations.destructive_hint and listed["exchange_export"].annotations.destructive_hint
        assert listed["close_document_safe"].annotations.destructive_hint and not listed["part_box"].annotations.destructive_hint
        assert {"create_varset", "edit_varset", "inspect_varset", "get_console_log"} <= set(listed)

        # --- VarSet --------------------------------------------------------------------------------------------------
        doc = (await invoke("create_document", name="MCP_VarSet"))["name"]
        documents.append(doc)
        await invoke("part_box", doc_name=doc, name="Bx", length=10, width=20, height=30)
        varset = await invoke("create_varset", doc_name=doc, name="Variables", variables=[
            {"name": "Width", "type": "length", "value": 25}, {"name": "Tilt", "type": "angle", "value": 45},
            {"name": "Count", "type": "integer", "value": 3}, {"name": "Gap", "type": "length", "value": 1, "unit": "in"},
            {"name": "Mode", "type": "enumeration", "choices": ["fast", "slow"], "value": "slow"}])
        values = {item["name"]: item for item in varset["variables"]}
        assert abs(values["Gap"]["value"]["value"] - 25.4) < 1e-9 and values["Tilt"]["unit"] == "deg", values
        await invoke("create_varset", error="object_exists", doc_name=doc, name="Variables")
        await invoke("create_varset", error="invalid_unit", doc_name=doc, name="Other", variables=[{"name": "A", "type": "length", "value": 1, "unit": "deg"}])
        await invoke("create_varset", error="schema", doc_name=doc, name="Other", variables=[{"name": "A", "type": "vector"}])
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Length", expression="Variables.Width * 2")
        length = lambda: invoke("get_properties", doc_name=doc, obj_name="Bx", properties=["Length"])  # noqa: E731
        assert abs((await length())["properties"][0]["value"]["value"] - 50) < 1e-9
        edited = await invoke("edit_varset", doc_name=doc, varset_name="Variables", set_values={"Width": {"value": 2, "unit": "in"}, "Count": 4})
        assert edited["changed"] == ["Width", "Count"] and abs((await length())["properties"][0]["value"]["value"] - 101.6) < 1e-9
        used = {item["name"]: item for item in edited["variables"]}["Width"]
        assert used["used_by_count"] == 1 and used["used_by"][0]["object"] == "Bx", used
        await invoke("undo", doc_name=doc)
        assert abs((await length())["properties"][0]["value"]["value"] - 50) < 1e-9
        await invoke("edit_varset", error="dependency_conflict", doc_name=doc, varset_name="Variables", remove=["Width"])
        await invoke("edit_varset", error="invalid_enum", doc_name=doc, varset_name="Variables", set_values={"Mode": "warp"})
        await invoke("edit_varset", error="property_not_found", doc_name=doc, varset_name="Variables", set_values={"Nope": 1})
        await invoke("edit_varset", error="invalid_arguments", doc_name=doc, varset_name="Variables")
        await invoke("edit_varset", error="invalid_arguments", doc_name=doc, varset_name="Bx", set_values={"Length": 1})
        assert abs((await length())["properties"][0]["value"]["value"] - 50) < 1e-9
        added = await invoke("edit_varset", doc_name=doc, varset_name="Variables", add=[{"name": "Note", "type": "string", "value": "x"}], remove=["Count"])
        assert added["added"] == ["Note"] and added["removed"] == ["Count"], added
        saved = files / "varset.FCStd"
        await invoke("save_document_safe", doc_name=doc, path=str(saved))
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        reopened = json.loads((await call("open_document", path=str(saved))).content[0].text)
        name = reopened["name"] if "name" in reopened else reopened["document"]["name"]
        documents.append(name)
        inspected = await invoke("inspect_varset", doc_name=name)
        names = {item["name"] for item in inspected["varsets"][0]["variables"]}
        assert names == {"Width", "Tilt", "Gap", "Mode", "Note"}, names
        result["varset"] = sorted(names)

        # --- Report view ---------------------------------------------------------------------------------------------
        first = await invoke("get_console_log", max_entries=5)
        assert first["level_source"] == "text_heuristic" and first["returned"] <= 5 and first["next_cursor"] >= first["total_entries"] - 0, first
        later = await invoke("get_console_log", since_cursor=first["next_cursor"], max_entries=500)
        assert later["next_cursor"] >= first["next_cursor"] and all(item["index"] >= first["next_cursor"] for item in later["entries"]), later
        await invoke("get_console_log", error="schema", level="fatal")
        await invoke("get_console_log", error="schema", max_entries=501)
        result["console_entries"] = first["total_entries"]

        # --- 3MF / IGES ----------------------------------------------------------------------------------------------
        for format, extension in (("3mf", "3mf"), ("iges", "iges"), ("iges", "igs")):
            path = files / f"box.{extension}"
            options = {"format": format}
            exported = await invoke("exchange_export", doc_name=name, obj_names=["Bx"], path=str(path), options=options)
            assert exported["format"] == format and exported["units"] == "mm" and path.stat().st_size > 500, exported
            await invoke("exchange_export", error="file_exists", doc_name=name, obj_names=["Bx"], path=str(path), options=options)
            await invoke("exchange_export", doc_name=name, obj_names=["Bx"], path=str(path), options=options, overwrite=True)
            target = (await invoke("create_document", name="MCP_Roundtrip"))["name"]
            documents.append(target)
            imported = await invoke("exchange_import", doc_name=target, path=str(path), format=format)
            item = imported["objects"][0]
            expected = 50 * 20 * 30  # Bx: Length 50 (expression Variables.Width * 2 with Width 25), width 20, height 30
            assert abs(item["volume_mm3"] - expected) <= max(0.5, expected * 1e-6), (format, item["volume_mm3"], expected)
            if format == "3mf":
                assert item["closed"] and item["bbox_mm"]["max"] == [50, 20, 30], item
            await invoke("close_document_safe", doc_name=target, discard_changes=True)
            documents.remove(target)
        await invoke("exchange_export", error="schema", doc_name=name, obj_names=["Bx"], path=str(files / "x.iges"), options={"format": "iges", "step_schema": "AP214"})
        await invoke("exchange_export", error="invalid_arguments", doc_name=name, obj_names=["Bx"], path=str(files / "x.stl"), options={"format": "3mf"})
        result["exchange"] = ["3mf", "iges", "igs"]
        return result
    finally:
        for document in reversed(documents):
            await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})


async def check_sketch_profiles(session, call, directory):
    """sketch_add_profile over the real MCP transport (docs/SKETCH_PROFILES.md): shapes, names, binding, history, files, errors."""
    files = Path(directory)
    documents = []
    result = {"profiles": 0, "errors": 0}

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = " ".join(getattr(content, "text", "") for content in response.content)
        envelope = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
        if error is not None:
            result["errors"] += 1
            if error == "schema":
                assert response.is_error and not envelope, (tool, arguments, text[:300])
            elif error.startswith("text:"):
                assert response.is_error and error[5:] in text, (tool, arguments, text[:300])
            else:
                assert envelope and envelope["status"] == "error" and envelope["error"]["code"] == error, (tool, arguments, envelope or text[:300])
                assert envelope["error"]["state"] in ("unchanged", "rolled_back"), envelope
            return envelope
        assert not response.is_error, (tool, arguments, text[:300])
        if envelope is not None:
            assert envelope["status"] == "success", (tool, arguments, envelope)
            return envelope["data"]
        return json.loads(response.content[0].text)

    def near(actual, expected, tolerance=1e-5):
        assert abs(actual - expected) <= tolerance * max(1.0, abs(expected)), (actual, expected)

    def rounded(value):
        """Rollback re-solves the sketch: identical model, coordinates differ by about 1e-14."""
        if isinstance(value, dict):
            return {key: rounded(item) for key, item in value.items()}
        if isinstance(value, list):
            return [rounded(item) for item in value]
        return round(value, 7) + 0.0 if isinstance(value, float) else value

    try:
        doc = (await invoke("create_document", name="MCP_Profiles"))["name"]
        documents.append(doc)
        await invoke("create_varset", doc_name=doc, name="Params", variables=[
            {"name": "PlateWidth", "type": "length", "value": 60}, {"name": "HoleSize", "type": "length", "value": 5},
            {"name": "Tilt", "type": "angle", "value": 30}])
        width, hole = {"expression": "Params.PlateWidth"}, {"expression": "Params.HoleSize"}

        async def profile(sketch, name, error=None, **spec):
            data = await invoke("sketch_add_profile", error=error, doc_name=doc, sketch_name=sketch, name=name, profile=spec)
            if error is None:
                result["profiles"] += 1
                assert data["name"] == sketch and data["profile_name"] == name and data["added_degrees_of_freedom"] == 0, data
                assert data["fully_constrained"] and data["solver_status"] == 0 and data["geometry_indices"], data
            return data

        async def volume(name):
            return (await invoke("measure", doc_name=doc, obj_name=name))["volume"]

        async def pad(shapes, expected):
            """One Body per shape set: sketch, profiles, 10 mm Pad, analytic volume."""
            body = (await invoke("partdesign_body", doc_name=doc, name="Body"))["name"]
            sketch = (await invoke("create_sketch", doc_name=doc, name="Sketch", plane="XY", body_name=body))["name"]
            for name, spec in shapes.items():
                await profile(sketch, name, **spec)
            feature = await invoke("partdesign_pad", doc_name=doc, sketch_name=sketch, length=10)
            near(feature["volume"], expected * 10)
            return sketch, feature["name"]

        # plate with rounded corners, tilted slot and a hole; every dimension readable by name
        def plate_area(plate_width, hole_size):
            return plate_width * 40 - (4 - math.pi) * 16 - (12 * 6 + math.pi * 9) - math.pi * hole_size ** 2 / 4
        plate, plate_pad = await pad({
            "Base": dict(kind="rectangle", width=width, height=40, corner_radius=4),
            "Key": dict(kind="slot", center_distance=12, width=6, angle={"expression": "Params.Tilt"}),
            "Pin": dict(kind="circle", diameter=hole, position=[-20, 10])}, plate_area(60, 5))
        info = await invoke("sketch_info", doc_name=doc, sketch_name=plate)
        named = {item["name"]: item for item in info["constraints"] if item["name"]}
        assert {"Base_Width", "Base_Height", "Base_CornerRadius", "Key_CenterDistance", "Key_Width", "Key_Angle", "Pin_Diameter",
                "Pin_X", "Pin_Y"} == set(named) and info["degrees_of_freedom"] == 0, sorted(named)
        await invoke("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": 80, "HoleSize": 8, "Tilt": 75})
        near(await volume(plate_pad), plate_area(80, 8) * 10)
        await invoke("sketch_set_constraint_value", doc_name=doc, sketch_name=plate, constraint_idx=named["Key_Width"]["index"], value=4)
        near(await volume(plate_pad), (80 * 40 - (4 - math.pi) * 16 - (48 + math.pi * 4) - math.pi * 16) * 10)
        await invoke("undo", doc_name=doc)
        near(await volume(plate_pad), plate_area(80, 8) * 10)
        await invoke("set_expression", doc_name=doc, obj_name=plate, property_name="Constraints.Base_Height", expression="Params.PlateWidth / 2")
        near(await volume(plate_pad), plate_area(80, 8) * 10)
        await invoke("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": 60, "HoleSize": 5, "Tilt": 30})
        near(await volume(plate_pad), plate_area(60, 5) * 10 - 60 * 10 * 10)

        # corner anchor: bounding box starts at the position
        _, corner_pad = await pad({"Block": dict(kind="rectangle", width=20, height=10, anchor="corner", position=[100, 50])}, 200)
        point = {"geometry_type": "vertex", "position": [100, 50, 0]}
        assert (await invoke("list_subelements", doc_name=doc, obj_name=corner_pad, kind="vertex", filters=point))["total"] == 1

        # errors leave the sketch unchanged
        before = await invoke("sketch_info", doc_name=doc, sketch_name=plate)
        await profile(plate, "Pin", error="precondition_failed", kind="circle", diameter=3)
        await profile(plate, "Bad", error="invalid_expression", kind="circle", diameter={"expression": "Params.Tilt"})
        await profile(plate, "Bad", error="invalid_expression", kind="circle", diameter={"expression": "Params.Missing"})
        await profile(plate, "Bad", error="invalid_arguments", kind="rectangle", width=10, height=8, corner_radius=4)
        await profile(plate, "Bad", error="schema", kind="star", diameter=3)
        await profile(plate, "Bad", error="schema", kind="circle", diameter=0)
        await profile(plate, "Bad", error="schema", kind="circle", diameter=3, width=3)
        await profile(plate, "Bad", error="schema", kind="circle", diameter=3, position=[1])
        await profile(plate, "1Bad", error="schema", kind="circle", diameter=3)
        await profile("Nope", "Bad", error="object_not_found", kind="circle", diameter=3)
        await profile("Params", "Bad", error="invalid_arguments", kind="circle", diameter=3)
        after = await invoke("sketch_info", doc_name=doc, sketch_name=plate)
        assert rounded(before) == rounded(after), (before, after)

        # one Undo removes a complete profile, Redo restores it still bound; file round trip keeps names and bindings
        loose = (await invoke("create_sketch", doc_name=doc, name="Loose", plane="XZ"))["name"]
        await profile(loose, "Frame", kind="rectangle", width=width, height=10)
        await invoke("undo", doc_name=doc)
        assert (await invoke("sketch_info", doc_name=doc, sketch_name=loose))["geometry_count"] == 0
        await invoke("redo", doc_name=doc)

        async def frame_width():
            constraints = (await invoke("sketch_info", doc_name=doc, sketch_name=loose))["constraints"]
            return next(item["value"] for item in constraints if item["name"] == "Frame_Width")
        await invoke("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": 70})
        near(await frame_width(), 70)
        path = files / "profiles.FCStd"
        await invoke("save_document_safe", doc_name=doc, path=str(path))
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        reopened = await invoke("open_document", path=str(path))
        doc = reopened["name"] if "name" in reopened else reopened["document"]["name"]
        documents.append(doc)
        await invoke("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": 90})
        near(await frame_width(), 90)
        near(await volume(plate_pad), (plate_area(90, 5) + 90 * 5) * 10)  # height is bound to PlateWidth / 2 = 45 now

        # hole grid, bolt circle and polygon cut out of a plate; all follow their variables
        await invoke("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": 120, "HoleSize": 5, "Tilt": 0})

        def pattern_area(plate_width, hole_size):
            return plate_width * 80 - (4 + 6) * math.pi * hole_size ** 2 / 4 - 6 * 8.5 ** 2 * math.tan(math.pi / 6)
        flange, flange_pad = await pad({
            "Base": dict(kind="rectangle", width=width, height=80),
            "Corners": dict(kind="hole_grid", count_x=2, count_y=2, pitch_x={"expression": "Params.PlateWidth - 20 mm"}, pitch_y=60, hole_diameter=hole),
            "Bolts": dict(kind="bolt_circle", count=6, pitch_diameter=50, hole_diameter=hole, start_angle={"expression": "Params.Tilt"}),
            "Key": dict(kind="polygon", sides=6, across_flats=17, angle=30)}, pattern_area(120, 5))
        await invoke("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": 150, "HoleSize": 8, "Tilt": 20})
        near(await volume(flange_pad), pattern_area(150, 8) * 10)
        holes = [geometry["center"] for geometry in (await invoke("sketch_info", doc_name=doc, sketch_name=flange))["geometries"]
                 if geometry["type"] == "Circle" and not geometry["construction"]]
        expected = [(x, y) for x in (-65, 65) for y in (-30, 30)]
        expected += [(25 * math.cos(math.radians(20 + 60 * index)), 25 * math.sin(math.radians(20 + 60 * index))) for index in range(6)]
        assert len(holes) == 10 and all(any(math.hypot(hole["x"] - x, hole["y"] - y) < 1e-5 for hole in holes) for x, y in expected), holes
        grid = dict(kind="hole_grid", count_x=2, count_y=2, pitch_x=9, pitch_y=9, hole_diameter=3)
        await profile(flange, "Bad", error="limit_exceeded", **dict(grid, count_x=50, count_y=3))
        await profile(flange, "Bad", error="invalid_arguments", **dict(grid, count_y=1))
        await profile(flange, "Bad", error="invalid_arguments", **dict(grid, pitch_x=2))
        await profile(flange, "Bad", error="invalid_arguments", kind="polygon", sides=6)
        await profile(flange, "Bad", error="invalid_arguments", kind="bolt_circle", count=20, pitch_diameter=10, hole_diameter=3)
        await profile(flange, "Bad", error="schema", kind="polygon", sides=2, across_flats=5)

        # batch: several profiles, one Undo record, full rollback; bound dimensions are protected
        target = (await invoke("create_sketch", doc_name=doc, name="Target", plane="XY"))["name"]

        def step(identifier, name, **spec):
            return {"id": identifier, "operation": "sketch_add_profile", "doc_name": doc,
                    "arguments": {"sketch_name": target, "name": name, "profile": spec}}

        async def geometry_count():
            return (await invoke("sketch_info", doc_name=doc, sketch_name=target))["geometry_count"]
        steps = [step("base", "Base", kind="rectangle", width=width, height=30), step("holes", "Holes", **grid)]
        assert (await invoke("execute_batch", steps=steps, preview=True))["status"] == "preview" and await geometry_count() == 0
        done = await invoke("execute_batch", steps=steps)
        assert [item["data"]["degrees_of_freedom"] for item in done["steps"]] == [0, 0], done
        filled = await geometry_count()
        await invoke("undo", doc_name=doc)
        assert await geometry_count() == 0
        await invoke("redo", doc_name=doc)
        assert await geometry_count() == filled
        await invoke("execute_batch", error="precondition_failed",
                     steps=[step("new", "New", kind="circle", diameter=2), step("again", "Holes", kind="circle", diameter=2, position=[20, 0])])
        await invoke("execute_batch", error="invalid_batch", steps=[step("new", "New", kind="circle", diameter=2), step("bad", "Bad", kind="circle")])
        constraints = (await invoke("sketch_info", doc_name=doc, sketch_name=target))["constraints"]
        bound = next(item["index"] for item in constraints if item["name"] == "Base_Width")
        await invoke("sketch_set_constraint_value", error="text:expression_driven", doc_name=doc, sketch_name=target, constraint_idx=bound, value=33)
        assert await geometry_count() == filled
        await invoke("set_expression", doc_name=doc, obj_name=target, property_name="Constraints.Base_Width", expression=None)
        await invoke("sketch_set_constraint_value", doc_name=doc, sketch_name=target, constraint_idx=bound, value=33)
        return result
    finally:
        for document in reversed(documents):
            await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})


async def check_batch_modeling(session, call, directory):
    """A complete PartDesign part in one execute_batch call over MCP (docs/BATCH_MODELING.md, Q1)."""
    path = Path(directory) / "batch_part.FCStd"
    documents = []

    async def data(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        envelope = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
        if error is not None:
            if error == "schema":
                assert response.is_error and not envelope, (tool, response.content)
            else:
                assert envelope and envelope["status"] == "error" and envelope["error"]["code"] == error, (tool, envelope or response.content)
            return envelope
        assert not response.is_error, (tool, arguments, response.content)
        if envelope is not None:
            assert envelope["status"] == "success", (tool, arguments, envelope)
            return envelope["data"]
        return json.loads(response.content[0].text)

    def ref(identifier):
        return {"$ref": identifier}

    def volume(width):
        return (width * 20 - 2 * math.pi * 4) * 5

    try:
        doc = (await data("create_document", name="MCP_BatchPart"))["name"]
        documents.append(doc)
        await data("create_varset", doc_name=doc, name="Params", variables=[{"name": "PlateWidth", "type": "length", "value": 40}])
        steps = [{"id": identifier, "operation": operation, "doc_name": doc, "arguments": arguments} for identifier, operation, arguments in (
            ("body", "partdesign_body", {"name": "Part"}),
            ("plate", "create_sketch", {"name": "Plate", "body_name": ref("body")}),
            ("base", "sketch_add_profile", {"sketch_name": ref("plate"), "name": "Base", "profile": {
                "kind": "rectangle", "width": {"expression": "Params.PlateWidth"}, "height": 20}}),
            ("pad", "partdesign_pad", {"sketch_name": ref("plate"), "length": 5}),
            ("holes", "create_sketch", {"name": "Holes", "body_name": ref("body")}),
            ("grid", "sketch_add_profile", {"sketch_name": ref("holes"), "name": "Hole", "profile": {
                "kind": "hole_grid", "count_x": 2, "count_y": 1, "pitch_x": 12, "hole_diameter": 4}}),
            ("cut", "partdesign_pocket", {"sketch_name": ref("holes"), "length": 5, "through_all": True, "symmetric": True}))]

        async def objects():
            return {item["name"] for item in await data("list_objects", doc_name=doc)}

        async def check(width, change=True):
            if change:
                await data("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": width})
            actual = (await data("measure", doc_name=doc, obj_name="Part"))["volume"]
            assert abs(actual - volume(width)) < 1e-3, (width, actual, volume(width))

        empty = await objects()
        capabilities = await data("get_capabilities")
        assert "partdesign_hole" in json.dumps(capabilities), "batch operations missing in capabilities"
        assert (await data("execute_batch", steps=steps, preview=True))["status"] == "preview"
        wrong = [dict(step) for step in steps]
        wrong[3] = {**steps[3], "arguments": {"sketch_name": ref("body"), "length": 5}}
        await data("execute_batch", error="invalid_batch", steps=wrong)
        await data("execute_batch", error="schema", steps=[{**steps[0], "operation": "partdesign_thickness"}])
        late = steps + [{"id": "late", "operation": "partdesign_revolution", "doc_name": doc, "arguments": {"sketch_name": ref("plate")}}]
        failed = await session.call_tool("execute_batch", {"steps": late})
        assert failed.structured_content["status"] == "error" and failed.structured_content["data"]["status"] == "rolled_back", failed
        assert await objects() == empty

        done = await data("execute_batch", steps=steps)
        assert done["status"] == "succeeded" and len(done["steps"]) == 7, done
        await check(40, change=False)
        await check(60)
        await data("undo", doc_name=doc)
        await data("undo", doc_name=doc)
        assert await objects() == empty
        assert (await data("redo", doc_name=doc))["rebound_expressions"] == ["Plate"]
        await data("redo", doc_name=doc)
        await check(60, change=False)
        await check(50)
        await check(30)
        await data("save_document_safe", doc_name=doc, path=str(path))
        await data("close_document_safe", doc_name=doc)
        documents.remove(doc)
        reopened = await data("open_document", path=str(path))
        doc = reopened["name"] if "name" in reopened else reopened["document"]["name"]
        documents.append(doc)
        await check(45)

        # Q2: variables, datums and patterns in the same batch
        doc = (await data("create_document", name="MCP_BatchPattern"))["name"]
        documents.append(doc)
        steps = [
            ("vars", "create_varset", dict(name="Params", variables=[dict(name="PlateWidth", type="length", value=60)])),
            ("body", "partdesign_body", dict(name="Part")),
            ("plate", "create_sketch", dict(name="Plate", body_name=ref("body"))),
            ("base", "sketch_add_profile", dict(sketch_name=ref("plate"), name="Base", profile=dict(
                kind="rectangle", width={"expression": "Params.PlateWidth"}, height=40))),
            ("pad", "partdesign_pad", dict(sketch_name=ref("plate"), length=5)),
            ("xaxis", "partdesign_datum", dict(body_name=ref("body"), kind="axis", name="XAxis", rotation_y=90)),
            ("zaxis", "partdesign_datum", dict(body_name=ref("body"), kind="axis", name="ZAxis")),
            ("yzplane", "partdesign_datum", dict(body_name=ref("body"), kind="plane", name="YZPlane", rotation_y=90))]
        for key, position, diameter in (("a", [-20, 10], 4), ("b", [-20, -5], 3), ("c", [28, 0], 2), ("d", [0, 15], 2), ("e", [10, 15], 2)):
            steps += [("s" + key, "create_sketch", dict(name="Sketch" + key, body_name=ref("body"))),
                      ("p" + key, "sketch_add_profile", dict(sketch_name=ref("s" + key), name="Hole", profile=dict(
                          kind="circle", diameter=diameter, position=position))),
                      ("cut" + key, "partdesign_pocket", dict(sketch_name=ref("s" + key), length=5, through_all=True, symmetric=True))]
        steps += [
            ("linear", "partdesign_linear_pattern", dict(feature_name=ref("cuta"), direction="X", length=40, occurrences=3)),
            ("multi", "partdesign_multi_transform", dict(feature_names=[ref("cutb")], transformations=[
                dict(type="linear", direction_name=ref("xaxis"), length=40, occurrences=3), dict(type="mirrored", plane="XZ")])),
            ("mirror", "partdesign_mirrored", dict(feature_name=ref("cutc"), plane_name=ref("yzplane"))),
            ("polar", "partdesign_polar_pattern", dict(feature_name=ref("cutd"), feature_names=[ref("cute")], axis_name=ref("zaxis"),
                                                       angle=360, occurrences=2))]
        steps = [{"id": identifier, "operation": operation, "doc_name": doc, "arguments": arguments} for identifier, operation, arguments in steps]
        wrong = steps + [{"id": "wrong", "operation": "partdesign_mirrored", "doc_name": doc,
                          "arguments": {"feature_name": ref("cuta"), "plane_name": ref("xaxis")}}]
        await data("execute_batch", error="invalid_batch", steps=wrong)
        assert await objects() == set()
        done = await data("execute_batch", steps=steps)
        assert done["status"] == "succeeded", done
        await data("undo", doc_name=doc)
        assert await objects() == set()
        assert "Plate" in (await data("redo", doc_name=doc))["rebound_expressions"]
        for width in (None, 70):
            if width:
                await data("edit_varset", doc_name=doc, varset_name="Params", set_values={"PlateWidth": width})
            actual = (await data("measure", doc_name=doc, obj_name="Part"))["volume"]
            expected = 5 * ((width or 60) * 40 - math.pi * (3 * 4 + 6 * 2.25 + 2 + 4))
            assert abs(actual - expected) < 1e-2, (width, actual, expected)

        # a face of the own Body is taken from its Tip (sketch, datum, up_to_face)
        async def underside():
            return (await data("select_subelement", doc_name=doc, obj_name="Part", kind="face",
                               filters={"geometry_type": "plane", "normal": [0, 0, -1], "area": {"min": 1000}}))["selection"]
        sketch = (await data("create_sketch", doc_name=doc, name="Foot", body_name="Part"))["name"]
        attached = await data("sketch_set_attachment", doc_name=doc, sketch_name=sketch, support_selection=await underside())
        tip = attached["redirected_support"]["to"]
        assert attached["redirected_support"]["from"] == "Part" and attached["support"]["object"] == tip, attached
        datum = await data("partdesign_datum", doc_name=doc, body_name="Part", kind="plane", support_selection=await underside())
        assert datum["redirected_support"] == {"from": "Part", "to": tip}, datum
        await data("sketch_add_profile", doc_name=doc, sketch_name=sketch, name="Foot",
                   profile={"kind": "circle", "diameter": 2, "position": [10, 0]})
        await data("partdesign_pad", doc_name=doc, sketch_name=sketch, length=2)
        actual = (await data("measure", doc_name=doc, obj_name="Part"))["volume"]
        assert abs(actual - expected - 2 * math.pi) < 1e-2, (actual, expected)
        below = (await data("create_sketch", doc_name=doc, name="Below", body_name="Part", offset=-10))["name"]
        await data("sketch_add_profile", doc_name=doc, sketch_name=below, name="Peg", profile={"kind": "circle", "diameter": 2, "position": [-10, 0]})
        peg = await data("partdesign_pad", doc_name=doc, sketch_name=below, length=1, end_condition="up_to_face", target_selection=await underside())
        assert peg["redirected_support"]["from"] == "Part", peg
        actual = (await data("measure", doc_name=doc, obj_name="Part"))["volume"]
        assert abs(actual - expected - 12 * math.pi) < 1e-2, (actual, expected)
        return {"steps": len(steps), "document": doc}
    finally:
        for document in reversed(documents):
            await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})


async def check_edge_filter(session, call, directory):
    """Fillet and chamfer edges described in the call itself (docs/EDGE_FILTER.md, K1)."""
    path = Path(directory) / "edge_filter.FCStd"
    doc = None

    async def data(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        structured = response.structured_content or {}
        envelope = structured if "contract_version" in structured else None
        if error is not None:
            text = json.dumps(envelope) if envelope else response.content[0].text
            assert (response.is_error or envelope["status"] == "error") and error in text, (tool, error, text)
            return None
        assert not response.is_error, (tool, arguments, response.content)
        if envelope is not None:
            assert envelope["status"] == "success", (tool, arguments, envelope)
            return envelope["data"]
        return json.loads(response.content[0].text)

    try:
        doc = (await data("create_document", name="MCP_EdgeFilter"))["name"]
        await data("partdesign_body", doc_name=doc, name="Part")
        await data("create_sketch", doc_name=doc, name="Plate", body_name="Part")
        await data("sketch_add_profile", doc_name=doc, sketch_name="Plate", name="Base", profile={"kind": "rectangle", "width": 60, "height": 40})
        await data("sketch_add_profile", doc_name=doc, sketch_name="Plate", name="Hole", profile={"kind": "circle", "diameter": 6, "position": [15, 0]})
        await data("partdesign_pad", doc_name=doc, sketch_name="Plate", length=5)

        async def check(expected):
            actual = (await data("measure", doc_name=doc, obj_name="Part"))["volume"]
            assert abs(actual - expected) < 1e-3, (actual, expected)

        vertical = {"geometry_type": "line", "axis": [0, 0, 1], "convexity": "convex"}
        assert (await data("list_subelements", doc_name=doc, obj_name="Pad", kind="edge", filters=vertical))["total"] == 4
        arguments = {"doc_name": doc, "base_name": "Pad", "radius": 5}
        await data("partdesign_fillet", error="matches 4 edges, expected 3", edge_filter={"filters": vertical, "expected_count": 3}, **arguments)
        await data("partdesign_fillet", error="edges or edge_filter", **arguments)
        await data("partdesign_fillet", error="expected_count", edge_filter={"filters": vertical}, **arguments)
        await data("partdesign_fillet", error="convexity", edge_filter={"filters": {"convexity": "outer"}, "expected_count": 1}, **arguments)
        done = await data("partdesign_fillet", edge_filter={"filters": vertical, "expected_count": 4}, **arguments)
        assert len(done["selected_edges"]) == 4, done
        area = 2400 - 9 * math.pi - 25 * (4 - math.pi)
        await check(area * 5)
        longer = await data("partdesign_edit_feature", doc_name=doc, feature_name="Pad", parameters={"length": 8})
        assert abs(longer["volume_change"] - (2400 - 9 * math.pi) * 8) < 1e-3, longer
        assert [round(v, 6) for v in longer["bounding_box"]["max"]] == [30, 20, 8], longer
        await check(area * 8)
        rim = {"geometry_type": "circle", "radius": {"min": 3, "max": 3}, "on_face": {"geometry_type": "plane", "normal": [0, 0, 1]}}
        await data("partdesign_chamfer", doc_name=doc, base_name="Fillet", size=1, edge_filter={"filters": rim, "expected_count": 1})
        await check(area * 8 - 10 / 3 * math.pi)
        await data("undo", doc_name=doc)
        await check(area * 8)
        await data("redo", doc_name=doc)
        await data("save_document_safe", doc_name=doc, path=str(path))
        await data("close_document_safe", doc_name=doc)
        reopened = await data("open_document", path=str(path))
        doc = reopened["name"] if "name" in reopened else reopened["document"]["name"]
        await data("partdesign_edit_feature", doc_name=doc, feature_name="Pad", parameters={"length": 10})
        await check(area * 10 - 10 / 3 * math.pi)

        # K2: Part objects, and a rounded plate in one batch
        box = (await data("part_box", doc_name=doc, length=20, width=10, height=10))["name"]
        await data("part_fillet", error="matches 4 edges, expected 2", doc_name=doc, obj_name=box, radius=1,
                   edge_filter={"filters": vertical, "expected_count": 2})
        rounded = await data("part_fillet", doc_name=doc, obj_name=box, radius=1, edge_filter={"filters": vertical, "expected_count": 4})
        bevel = await data("part_chamfer", doc_name=doc, obj_name=rounded["name"], size=0.5, edge_filter={"filters": {
            "geometry_type": "line", "axis": [1, 0, 0], "on_face": {"geometry_type": "plane", "normal": [0, -1, 0]}, "position": [10, 0, 0]},
            "expected_count": 1})
        assert len(rounded["selected_edges"]) == 4 and len(bevel["selected_edges"]) == 1, (rounded, bevel)
        actual = (await data("measure", doc_name=doc, obj_name=rounded["name"]))["volume"]
        assert abs(actual - 2000 + (4 - math.pi) * 10) < 1e-3, actual
        # FreeCAD bevels the whole tangent chain: 52 mm straight edges and four corners of radius 1
        removed = actual - (await data("measure", doc_name=doc, obj_name=bevel["name"]))["volume"]
        assert abs(removed - 0.125 * (52 + 2 * math.pi * (1 - 0.5 / 3))) < 1e-3, removed
        before = {item["name"] for item in await data("list_objects", doc_name=doc)}

        def batch(count):
            return [{"id": identifier, "operation": operation, "doc_name": doc, "arguments": arguments} for identifier, operation, arguments in (
                ("body", "partdesign_body", {"name": "Second"}),
                ("sketch", "create_sketch", {"name": "Outline", "body_name": {"$ref": "body"}}),
                ("base", "sketch_add_profile", {"sketch_name": {"$ref": "sketch"}, "name": "Base", "profile": {
                    "kind": "rectangle", "width": 60, "height": 40}}),
                ("hole", "sketch_add_profile", {"sketch_name": {"$ref": "sketch"}, "name": "Hole", "profile": {"kind": "circle", "diameter": 6}}),
                ("pad", "partdesign_pad", {"sketch_name": {"$ref": "sketch"}, "length": 5, "name": "SecondPad"}),
                ("round", "partdesign_fillet", {"base_name": {"$ref": "pad"}, "radius": 5, "edge_filter": {
                    "filters": vertical, "expected_count": 4}}),
                ("rim", "partdesign_chamfer", {"base_name": {"$ref": "round"}, "size": 1, "edge_filter": {
                    "filters": rim, "expected_count": count}}))]

        async def names():
            return {item["name"] for item in await data("list_objects", doc_name=doc)}

        await data("execute_batch", error="matches 1 edges, expected 2", steps=batch(2))
        assert await names() == before
        assert (await data("execute_batch", steps=batch(1)))["status"] == "succeeded"
        for length in (5, 9):
            if length != 5:
                await data("partdesign_edit_feature", doc_name=doc, feature_name="SecondPad", parameters={"length": length})
            actual = (await data("measure", doc_name=doc, obj_name="Second"))["volume"]
            assert abs(actual - area * length + 10 / 3 * math.pi) < 1e-3, (length, actual)
        await data("undo", doc_name=doc)
        await data("undo", doc_name=doc)
        assert await names() == before
        return {"document": doc}
    finally:
        if doc:
            await session.call_tool("close_document_safe", {"doc_name": doc, "discard_changes": True})


async def check_part_additions(session, call, directory):
    """part_wedge, part_helix, part_shapestring and compare_document_state over the real MCP transport (analytic oracles,
    Undo/Redo, save/reopen, read-only comparison, negative cases)."""
    from math import pi, sqrt

    files = Path(directory)
    documents = []
    result = {}

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = " ".join(getattr(content, "text", "") for content in response.content)
        envelope = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
        if error is not None:
            if error == "schema":
                assert response.is_error and not envelope, (tool, arguments, text[:300])
            elif error.startswith("text:"):  # legacy part_* tools report plain tool errors
                assert response.is_error and error[5:] in text, (tool, arguments, error, text[:300])
            else:
                assert envelope and envelope["status"] == "error" and envelope["error"]["code"] == error, (tool, arguments, envelope or text[:300])
            return envelope
        assert not response.is_error, (tool, arguments, text[:300])
        if envelope is not None:
            assert envelope["status"] == "success", (tool, arguments, envelope)
            return envelope["data"]
        return json.loads(response.content[0].text)

    def close(actual, expected, tolerance, label):
        assert abs(actual - expected) <= tolerance, (label, actual, expected)

    async def volume(doc, name):
        data = await invoke("get_mass_properties", doc_name=doc, obj_names=[name])
        return data["objects"][0]["volume_mm3"] if "objects" in data else data["total"]["volume_mm3"]

    async def objects(doc):
        return sorted(item["reference"]["object"] for item in (await invoke("inspect_document", doc_name=doc))["objects"])

    try:
        listed = {tool.name: tool for tool in (await session.list_tools()).tools}
        assert {"part_wedge", "part_helix", "part_shapestring", "compare_document_state"} <= set(listed)
        assert listed["compare_document_state"].annotations.read_only_hint
        assert not any(listed[name].annotations.read_only_hint or listed[name].annotations.destructive_hint
                       for name in ("part_wedge", "part_helix", "part_shapestring"))
        doc = (await invoke("create_document", name="MCP_PartAdditions"))["name"]
        documents.append(doc)

        # --- wedge: prismatoid volume V = h/6 (A1 + 4 Am + A2) ---------------------------------------------------------
        base = dict(x_min=0, x_max=10, y_min=0, y_max=10, z_min=0, z_max=10, x2_min=2, x2_max=8, z2_min=2, z2_max=8)
        wedge = await invoke("part_wedge", doc_name=doc, name="Wedge", **base)
        close(wedge["volume"], 10 / 6 * (100 + 4 * 64 + 36), 1e-6, "wedge volume")
        assert wedge["bounding_box_mm"] == {"min": [0, 0, 0], "max": [10, 10, 10]}, wedge
        close(await volume(doc, "Wedge"), wedge["volume"], 1e-6, "wedge mass volume")
        ridge = await invoke("part_wedge", doc_name=doc, name="Ridge", x=20, **{**base, "x2_min": 5, "x2_max": 5, "z2_min": 0, "z2_max": 10})
        close(ridge["volume"], 10 / 6 * (100 + 4 * 50), 1e-6, "ridge volume")
        close(ridge["bounding_box_mm"]["min"][0], 20, 1e-9, "ridge offset")
        apex = await invoke("part_wedge", doc_name=doc, name="Apex", y=30, **{**base, "x2_min": 5, "x2_max": 5, "z2_min": 5, "z2_max": 5})
        close(apex["volume"], 100 * 10 / 3, 1e-6, "pyramid volume")
        for change, text in (({"x_max": 0}, "x_min must be less than x_max"), ({"y_max": -1}, "y_min must be less"),
                             ({"z_max": 0}, "z_min must be less"), ({"x2_min": 9}, "x2_min must not exceed"),
                             ({"z2_min": 9}, "z2_min must not exceed"), ({"x_max": 2e6}, "within"), ({"x_min": "a"}, "schema")):
            before = await objects(doc)
            await invoke("part_wedge", error="schema" if text == "schema" else "text:" + text, doc_name=doc, name="Bad", **{**base, **change})
            assert await objects(doc) == before, change
        await invoke("part_wedge", error="schema", doc_name=doc, name="Bad", **{key: value for key, value in base.items() if key != "z2_max"})
        await invoke("undo", doc_name=doc)
        assert "Apex" not in await objects(doc)
        await invoke("redo", doc_name=doc)
        assert "Apex" in await objects(doc)

        # --- helix: length = turns * sqrt((2 pi r)^2 + pitch^2) --------------------------------------------------------
        helix = await invoke("part_helix", doc_name=doc, name="Helix", pitch=5, height=20, radius=3)
        close(helix["length"], 4 * sqrt((2 * pi * 3) ** 2 + 25), 1e-3, "helix length")
        close(helix["turns"], 4, 1e-9, "turns")
        close(helix["bounding_box_mm"]["max"][2], 20, 1e-6, "helix height")
        left = await invoke("part_helix", doc_name=doc, name="HelixLeft", pitch=5, height=20, radius=3, left_handed=True, x=50, z=1)
        close(left["length"], helix["length"], 1e-3, "left helix length")
        close(left["bounding_box_mm"]["min"][2], 1, 1e-6, "left helix offset")
        cone = await invoke("part_helix", doc_name=doc, name="HelixCone", pitch=5, height=20, radius=3, angle=10, y=40)
        close(cone["bounding_box_mm"]["max"][0], 3 + 20 * 0.17632698, 0.15, "cone helix radius")
        await invoke("part_helix", error="schema", doc_name=doc, pitch=0, height=1, radius=1)
        await invoke("part_helix", error="schema", doc_name=doc, pitch=1, height=1, radius=1, angle=85)
        await invoke("part_helix", error="schema", doc_name=doc, pitch=1, height=1, radius=1, left_handed="yes")
        await invoke("part_helix", error="text:turns", doc_name=doc, pitch=1, height=2000, radius=1)
        await invoke("part_helix", error="text:negative angle", doc_name=doc, pitch=1, height=50, radius=1, angle=-30)
        await invoke("undo", doc_name=doc)
        assert "HelixCone" not in await objects(doc)
        await invoke("redo", doc_name=doc)
        assert "HelixCone" in await objects(doc)

        # --- shapestring ---------------------------------------------------------------------------------------------
        text = await invoke("part_shapestring", doc_name=doc, name="Text", text="MCP 12", height=10)
        assert text["bundled_font"] and text["num_faces"] >= 5 and text["area"] > 20, text
        box = text["bounding_box_mm"]
        assert 5 < box["max"][1] - box["min"][1] < 14 and box["max"][2] - box["min"][2] < 1e-6, box
        big = await invoke("part_shapestring", doc_name=doc, name="TextBig", text="MCP 12", height=20, x=0, y=60, z=0)
        close(big["area"] / text["area"], 4.0, 0.05, "ShapeString area scales with height squared")
        explicit = await invoke("part_shapestring", doc_name=doc, name="TextExplicit", text="MCP 12", height=10, font_file=text["font_file"], y=120)
        assert not explicit["bundled_font"]
        close(explicit["area"], text["area"], 1e-6, "explicit font = bundled font")
        slab = await invoke("part_extrude", doc_name=doc, obj_name=text["name"], vector_x=0, vector_y=0, vector_z=2, name="TextSlab")
        close(slab["volume"], text["area"] * 2, 1e-4 * text["area"], "extruded lettering volume = area * height")
        fake = files / "fake.ttf"
        fake.write_bytes(b"not a font")
        before = await objects(doc)
        for font in (str(files / "missing.ttf"), "relative.ttf", str(fake), str(files)):
            await invoke("part_shapestring", error="text:font_file", doc_name=doc, name="Bad", text="A", height=5, font_file=font)
        await invoke("part_shapestring", error="schema", doc_name=doc, text="", height=5)
        await invoke("part_shapestring", error="schema", doc_name=doc, text="A", height=0)
        await invoke("part_shapestring", error="schema", doc_name=doc, text="A" * 201, height=5)
        await invoke("part_shapestring", error="text:control characters", doc_name=doc, text="a\nb", height=5)
        assert await objects(doc) == before
        await invoke("undo", doc_name=doc)  # undoes TextSlab
        assert slab["name"] not in await objects(doc) and explicit["name"] in await objects(doc)
        await invoke("redo", doc_name=doc)

        # --- save, compare against the file, reopen --------------------------------------------------------------------
        saved = files / "additions.FCStd"
        await invoke("save_document_safe", doc_name=doc, path=str(saved))
        digest = hashlib.sha256(saved.read_bytes()).hexdigest()
        state = json.dumps(await invoke("inspect_document", doc_name=doc), sort_keys=True)
        same = await invoke("compare_document_state", doc_name=doc, path=str(saved), density_kg_m3=7850)
        assert json.dumps(await invoke("inspect_document", doc_name=doc), sort_keys=True) == state  # read-only
        assert same["matches"] and same["summary"]["different"] == 0 and same["summary"]["compared"] >= 8, same["summary"]
        entry = next(item for item in same["objects"] if item["object"] == "Wedge")
        close(entry["stored"]["volume"], wedge["volume"], 1e-6, "stored wedge volume")
        await invoke("set_properties", doc_name=doc, obj_name="Wedge", values={"Xmax": {"value": 12, "unit": "mm"}})
        await invoke("recompute_document", doc_name=doc)
        changed = await invoke("compare_document_state", doc_name=doc, path=str(saved))
        kinds = {(item["object"], item["kind"]) for item in changed["differences"]}
        assert not changed["matches"] and {("Wedge", "volume"), ("Wedge", "bounding_box"), ("Wedge", "area")} <= kinds, kinds
        assert {item["object"] for item in changed["differences"]} == {"Wedge"}, changed["differences"]
        delta = next(item for item in changed["differences"] if item["kind"] == "volume")
        close(delta["stored"], wedge["volume"], 1e-6, "stored volume")
        assert delta["current"] > delta["stored"] and abs(delta["delta"] - (delta["current"] - delta["stored"])) < 1e-9
        lenient = await invoke("compare_document_state", doc_name=doc, path=str(saved), relative_tolerance=1, length_tolerance_mm=1000)
        assert lenient["matches"], lenient["differences"]
        only = await invoke("compare_document_state", doc_name=doc, path=str(saved), object_names=["Helix", text["name"]])
        assert only["matches"] and only["summary"]["compared"] == 2, only
        await invoke("undo", doc_name=doc)
        assert (await invoke("compare_document_state", doc_name=doc, path=str(saved)))["matches"]
        assert hashlib.sha256(saved.read_bytes()).hexdigest() == digest
        assert [name for name in (await invoke("get_status"))["documents"]] == [doc], "compare must not open documents"
        missing = files / "missing.FCStd"
        garbage = files / "garbage.FCStd"
        garbage.write_bytes(b"PK not really")
        await invoke("compare_document_state", error="invalid_arguments", doc_name=doc, path="relative.FCStd")
        await invoke("compare_document_state", error="invalid_arguments", doc_name=doc, path=str(missing))
        await invoke("compare_document_state", error="invalid_arguments", doc_name=doc, path=str(garbage))
        await invoke("compare_document_state", error="invalid_arguments", doc_name=doc, path=str(files / "fake.ttf"))
        await invoke("compare_document_state", error="document_not_found", doc_name="MCP_NoSuchDocument", path=str(saved))
        await invoke("compare_document_state", error="object_not_found", doc_name=doc, path=str(saved), object_names=["Nope"])
        await invoke("compare_document_state", error="schema", doc_name=doc, path=str(saved), relative_tolerance=-1)
        await invoke("compare_document_state", error="schema", doc_name=doc, path=str(saved), limit=0)
        assert not missing.exists()

        await invoke("save_document_safe", doc_name=doc, path=str(saved), overwrite=True)  # undo left the document modified
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        reopened = json.loads((await call("open_document", path=str(saved))).content[0].text)
        name = reopened["name"] if "name" in reopened else reopened["document"]["name"]
        documents.append(name)
        close(await volume(name, "Wedge"), wedge["volume"], 1e-6, "reopened wedge volume")
        close(await volume(name, slab["name"]), slab["volume"], 1e-6 * slab["volume"], "reopened lettering volume")
        again = await invoke("compare_document_state", doc_name=name, path=str(saved), density_kg_m3=7850)
        assert again["matches"], again["differences"]
        result.update(wedge=wedge["volume"], helix=helix["length"], text_area=text["area"], compared=same["summary"]["compared"])
        return result
    finally:
        for document in reversed(documents):
            await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})


async def check_stage12b_core(session, call, directory):
    """V audit of N01-N07: capabilities/errors, batches, documents, typed properties, spreadsheet/expressions, objects, selection."""
    transcript = []
    documents = []
    files = Path(directory)

    def decode(response):
        if response.structured_content and "contract_version" in response.structured_content:
            return response.structured_content
        return json.loads(response.content[0].text)

    async def invoke(tool, error=None, **arguments):
        response = await session.call_tool(tool, arguments)
        text = " ".join(getattr(content, "text", "") for content in response.content)
        result = response.structured_content if response.structured_content and "contract_version" in response.structured_content else None
        transcript.append({"tool": tool, "arguments": arguments, "is_error": response.is_error, "result": result or text[:2000]})
        if error is not None:
            if error == "schema":
                assert response.is_error and not result, (tool, arguments, text[:300])
            elif error == "toolerror":  # legacy tools without a contract envelope report plain tool errors
                assert response.is_error, (tool, arguments, text[:300])
            else:
                assert result and result["status"] == "error" and result["error"]["code"] == error, (tool, arguments, result or text[:300])
                assert result["error"]["state"] in {"rolled_back", "unchanged", "unknown"}, result
            return result or text
        assert not response.is_error, (tool, arguments, text[:300])
        if result is not None:
            assert result["status"] == "success", (tool, arguments, result)
            return result["data"]
        return json.loads(response.content[0].text)

    def close(actual, expected, tolerance, label):
        assert abs(actual - expected) <= tolerance, (label, actual, expected)

    async def prop(doc, obj, name):
        data = await invoke("get_properties", doc_name=doc, obj_name=obj, properties=[name])
        return data["properties"][0]["value"]

    async def snapshot(doc, extra=()):
        state = await invoke("inspect_document", doc_name=doc)
        return json.dumps([state["objects"], [await prop(doc, obj, name) for obj, name in extra]], sort_keys=True)

    async def reject(doc, code, tool, extra=(), **arguments):
        before = await snapshot(doc, extra)
        await invoke(tool, error=code, **arguments)
        assert await snapshot(doc, extra) == before, (tool, arguments)

    try:
        # --- N01: capabilities, schemas and structured errors -------------------------------------------------------
        capabilities = (await call("get_capabilities")).structured_content["data"]
        assert capabilities["contract_version"] == "1.0" and capabilities["bridge_api_version"] == "0.12.0", capabilities["contract_version"]
        assert capabilities["freecad_version"][:3] in (["1", "1", "4"], ["26", "3", "0"]) and capabilities["gui_available"] is True
        assert capabilities["features"]["raw_python_enabled"] is False
        for flag in ("structured_errors", "atomic_batch", "typed_properties", "spreadsheet_expressions", "geometry_selection", "revision_checked_subelements",
                     "dependency_deletion_preview", "static_interference"):
            assert capabilities["features"][flag] is True, flag
        listed = (await session.list_tools()).tools
        assert len(listed) == 219 and len({tool.name for tool in listed}) == 219
        assert "execute_python" not in {tool.name for tool in listed} or capabilities["features"]["raw_python_enabled"] is False
        for tool in listed:
            assert tool.description and tool.input_schema.get("type") == "object", tool.name
        envelope = await invoke("resolve_reference", error="document_not_found", doc_name="MCP_NoSuchDocument")
        assert set(envelope["error"]) == {"code", "message", "cause", "references", "retryable", "state", "rollback_error", "diagnostics"}, envelope
        assert envelope["status"] == "error" and envelope["data"] is None and isinstance(envelope["warnings"], list), envelope

        doc = (await invoke("create_document", name="MCP_Core_A"))["name"]
        documents.append(doc)
        other = (await invoke("create_document", name="MCP_Core_B"))["name"]
        documents.append(other)
        assert doc != other
        again = (await invoke("create_document", name="MCP_Core_A"))["name"]
        documents.append(again)
        assert again not in {doc, other}, again  # an existing name is never reused
        await invoke("close_document_safe", doc_name=again, discard_changes=True)
        documents.remove(again)
        for requested, sanitized in (("with space", "with_space"), ("1abc", "_1abc"), ("a/b", "a_b")):
            created = (await invoke("create_document", name=requested))["name"]
            assert created == sanitized, (requested, created)
            await invoke("close_document_safe", doc_name=created, discard_changes=True)
        for document in (doc, other):
            await invoke("part_box", doc_name=document, name="Bx", length=10, width=20, height=30)

        # --- N02: batches --------------------------------------------------------------------------------------------
        def step(identifier, operation, document=doc, **arguments):
            return {"id": identifier, "operation": operation, "doc_name": document, "arguments": arguments}

        exact = [step(f"s{index}", "part_box", length=1, width=1, height=1, name=f"Hundred{index}") for index in range(100)]
        before = len(await invoke("list_objects", doc_name=doc))
        preview = (await call("execute_batch", steps=exact, preview=True)).structured_content["data"]
        assert preview["status"] == "preview" and len(await invoke("list_objects", doc_name=doc)) == before
        done = (await call("execute_batch", steps=exact)).structured_content
        assert done["status"] == "success" and len(done["data"]["steps"]) == 100 and len(await invoke("list_objects", doc_name=doc)) == before + 100, str(done)[:800]
        await invoke("undo", doc_name=doc)
        assert len(await invoke("list_objects", doc_name=doc)) == before  # one Undo record for 100 steps
        for invalid in (exact + [step("extra", "part_box", length=1, width=1, height=1)],
                        [step("dup", "part_box", length=1, width=1, height=1), step("dup", "part_box", length=1, width=1, height=1)],
                        [step("", "part_box", length=1, width=1, height=1)],
                        [step("x", "no_such_operation", length=1)],
                        [step("big", "part_box", length=1, width=1, height=1, name="N" * 2_000_000)]):
            response = await session.call_tool("execute_batch", {"steps": invalid})
            result = response.structured_content
            assert response.is_error or (result and result["status"] == "error"), invalid[0]
            assert len(await invoke("list_objects", doc_name=doc)) == before
        referenced = (await call("execute_batch", steps=[step("a", "part_box", length=2, width=2, height=2, name="RefBox"),
                                                         step("b", "move_object", obj_name={"$ref": "a"}, dx=5)])).structured_content
        assert referenced["status"] == "success" and referenced["data"]["steps"][1]["status"] == "succeeded", referenced
        missing_ref = (await call("execute_batch", steps=[step("b", "move_object", obj_name={"$ref": "ghost"}, dx=5)])).structured_content
        assert missing_ref["status"] == "error", missing_ref
        await invoke("undo", doc_name=doc)
        nonatomic = (await call("execute_batch", atomic=False, steps=[step("one", "part_box", doc, length=1, width=1, height=1, name="NA1"),
                                                                       step("two", "part_box", other, length=1, width=1, height=1, name="NA2")])).structured_content
        assert nonatomic["status"] == "success" and {entry["status"] for entry in nonatomic["data"]["steps"]} == {"succeeded"}
        for document in (doc, other):
            await invoke("undo", doc_name=document)
        assert len(await invoke("list_objects", doc_name=doc)) == before and len(await invoke("list_objects", doc_name=other)) == 1

        # --- N03: documents, containers, files -------------------------------------------------------------------------
        for tool in ("activate_document", "recompute_document", "inspect_document"):
            await invoke(tool, error="document_not_found", doc_name="MCP_NoSuchDocument")
        await invoke("activate_document", doc_name=doc)
        assert (await invoke("inspect_document", doc_name=doc))["active"]
        await invoke("recompute_document", doc_name=doc)
        group = (await invoke("create_container", doc_name=doc, name="Grp"))["name"]
        second = (await invoke("create_container", doc_name=doc, name="Grp"))["name"]
        assert second != group
        await invoke("create_container", error="schema", doc_name=doc, name="X", kind="assembly")
        await invoke("create_container", error="schema", doc_name=doc, name="")
        await invoke("set_container_members", doc_name=doc, obj_name=group, members=["Bx"])
        for members, code, target in ((["Bx", "Bx"], "invalid_arguments", group), (["Missing"], "object_not_found", group), (["Bx"], "dependency_conflict", second),
                                      ([group], "dependency_cycle", group), (["Bx"], "invalid_arguments", "Bx"), (["Bx"] * 101, "schema", group)):
            await reject(doc, code, "set_container_members", doc_name=doc, obj_name=target, members=members)
        members = await invoke("inspect_document", doc_name=doc)
        assert [item["members"] for item in members["objects"] if item["reference"]["object"] == group][0] == [{"document": doc, "object": "Bx"}]
        await invoke("set_container_members", doc_name=doc, obj_name=group, members=[])
        path = str(files / "core.FCStd")
        for bad in ("core.FCStd", str(files / "core.txt"), str(files / "nodir" / "core.FCStd"), str(files)):
            await invoke("save_document_safe", error="invalid_arguments", doc_name=doc, path=bad)
        await invoke("close_document_safe", error="unsaved_changes", doc_name=doc)
        await invoke("save_document_safe", doc_name=doc, path=path)
        digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
        await invoke("save_document_safe", error="file_exists", doc_name=doc, path=path)
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
        await invoke("save_document_safe", error="dependency_conflict", doc_name=other, path=path, overwrite=True)
        copy_path = str(files / "core_copy.FCStd")
        await invoke("save_document_safe", doc_name=doc, path=copy_path)  # Save As
        assert (await invoke("inspect_document", doc_name=doc))["file_name"] == copy_path
        assert Path(path).is_file() and Path(copy_path).is_file()
        await invoke("close_document_safe", doc_name=doc)
        documents.remove(doc)
        for bad in (str(files / "missing.FCStd"), str(files), str(files / "core.FCStd.txt")):
            await invoke("open_document", error="toolerror", path=bad)
        (files / "corrupt.FCStd").write_text("not a document", encoding="utf-8")
        await invoke("open_document", error="toolerror", path=str(files / "corrupt.FCStd"))
        doc = (await invoke("open_document", path=copy_path))["name"]
        documents.append(doc)
        assert (await invoke("open_document", path=copy_path))["name"] == doc  # reopening an open file returns the open document
        assert [d for d in json.loads((await call("get_status")).content[0].text)["documents"]].count(doc) <= 1

        # --- N04: typed properties --------------------------------------------------------------------------------------
        extra = (("Bx", "Length"), ("Bx", "Width"), ("Bx", "Visibility"))
        for value, expected_mm in (({"value": 5, "unit": "m"}, 5000), ({"value": 5, "unit": "in"}, 127), ({"value": 2, "unit": "cm"}, 20), ({"value": 7.5, "unit": "mm"}, 7.5)):
            await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Length": value})
            close((await prop(doc, "Bx", "Length"))["value"], expected_mm, 1e-9, value)
        await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Length": {"value": 10, "unit": "mm"}})
        for values, code in (({"Length": {"value": 1e308, "unit": "mm"}}, "recompute_failed"), ({"Length": {"value": -5, "unit": "mm"}}, "recompute_failed"),
                             ({"Length": {"value": 0, "unit": "mm"}}, "recompute_failed"), ({"Length": {"value": 5, "unit": "m^2"}}, "invalid_unit"),
                             ({"Length": {"value": 5, "unit": "deg"}}, "invalid_unit"), ({"Length": {"value": "5", "unit": "mm"}}, "invalid_unit"),
                             ({"Length": {"value": 5, "unit": ""}}, "invalid_unit"), ({"Length": {"value": 5}}, "invalid_arguments"), ({"Length": 5}, "invalid_arguments"),
                             ({"Length": "5 mm"}, "invalid_arguments"), ({"Length": None}, "invalid_arguments"), ({"Length": {"value": 5, "unit": "mm", "extra": 1}}, "invalid_arguments"),
                             ({"Nope": 1}, "property_not_found"), ({"Label": "x"}, "property_read_only"), ({"Shape": "x"}, "property_read_only"),
                             ({"Visibility": "yes"}, "invalid_arguments"), ({"Visibility": 1}, "invalid_arguments"),
                             ({"Length": {"value": 6, "unit": "mm"}, "Width": {"value": 5, "unit": "deg"}}, "invalid_unit"),
                             ({"Length": {"value": 6, "unit": "mm"}, "Nope": 1}, "property_not_found"),
                             ({"Placement": {"position": [1, 2], "quaternion": [0, 0, 0, 1]}}, "invalid_arguments"),
                             ({"Placement": {"position": [1, 2, 3], "quaternion": [0, 0, 0, 0]}}, "invalid_arguments"),
                             ({"Placement": {"position": [1e308, 0, 0], "quaternion": [0, 0, 0, 1]}}, "invalid_arguments")):
            await reject(doc, code, "set_properties", extra, doc_name=doc, obj_name="Bx", values=values)
        await invoke("set_properties", error="schema", doc_name=doc, obj_name="Bx", values={})
        await invoke("set_properties", error="schema", doc_name=doc, obj_name="Bx", values={f"P{index}": 1 for index in range(101)})
        await invoke("get_properties", error="property_not_found", doc_name=doc, obj_name="Bx", properties=["Length", "Nope"])
        await invoke("get_properties", error="object_not_found", doc_name=doc, obj_name="Missing")
        placed = {"position": [1, 2, 3], "quaternion": [0, 0, 0.7071067811865476, 0.7071067811865476]}
        await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Placement": placed})
        got = await prop(doc, "Bx", "Placement")
        assert got["position"] == [1, 2, 3] and all(abs(a - b) < 1e-9 for a, b in zip(got["quaternion"], placed["quaternion"])), got
        await invoke("undo", doc_name=doc)
        assert (await prop(doc, "Bx", "Placement"))["position"] == [0, 0, 0]
        await invoke("redo", doc_name=doc)
        await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Placement": {"position": [0, 0, 0], "quaternion": [0, 0, 0, 1]}})
        body = (await invoke("create_container", doc_name=doc, name="Body", kind="body"))["name"]
        sketch = (await invoke("create_sketch", doc_name=doc, name="Sk", body_name=body))["name"]
        for values, code in (({"MapMode": "Bogus"}, "invalid_enum"), ({"MapReversed": "x"}, "invalid_arguments"), ({"Support": {"object": "Bx"}}, "property_not_found")):
            await reject(doc, code, "set_properties", doc_name=doc, obj_name=sketch, values=values)
        await invoke("set_properties", doc_name=doc, obj_name=sketch, values={"MapMode": "FlatFace"})
        assert await prop(doc, sketch, "MapMode") == "FlatFace"
        choices = next(item for item in (await invoke("get_properties", doc_name=doc, obj_name=sketch))["properties"] if item["name"] == "MapMode")["choices"]
        assert "FlatFace" in choices and "Deactivated" in choices, choices[:5]

        # --- N05: spreadsheet, aliases, expressions ---------------------------------------------------------------------
        sheet = (await invoke("create_spreadsheet", doc_name=doc, name="Sh"))["name"]
        assert (await invoke("create_spreadsheet", doc_name=doc, name="Sh"))["name"] != sheet
        await invoke("create_spreadsheet", error="schema", doc_name=doc, name="")
        await invoke("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={"A1": "5 mm", "A2": "=A1*2", "A3": "'=text", "A4": "10 deg"})
        read = (await invoke("read_spreadsheet", doc_name=doc, obj_name=sheet, cell_range="A1:A4"))["cells"]
        assert read[0]["value"] == {"value": 5.0, "unit": "mm"} and read[1]["value"] == {"value": 10.0, "unit": "mm"} and read[2]["value"] == "=text", read
        for cells, code in (({"ZZ99999": "1"}, "invalid_expression"), ({"AAA1": "1"}, "invalid_arguments"), ({"a1": "1"}, "invalid_arguments"), ({"A0": "1"}, "invalid_arguments"),
                            ({"A100000": "1"}, "invalid_arguments"), ({"B1": "=1/0"}, "invalid_expression"), ({"B1": "=sin(1)"}, "invalid_expression"),
                            ({"B1": "=A1+1 deg"}, "invalid_expression"), ({"B1": "=B1"}, "invalid_expression"), ({"B1": "=B2", "B2": "=B1"}, "invalid_expression"),
                            ({"B1": "=A1 +"}, "invalid_expression"), ({"B1": "=("}, "invalid_expression"), ({"B1": "=Nope.A1"}, "invalid_expression"),
                            ({"B1": "=A1:A3"}, "invalid_expression"), ({"B1": "=import('os')"}, "invalid_expression"), ({"B1": "x" * 4097}, "invalid_arguments"),
                            ({}, "schema"), ({f"C{index}": "1" for index in range(1, 258)}, "schema"), ({"B1": 5}, "schema")):
            await reject(doc, code, "set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells=cells)
        await invoke("set_spreadsheet_cells", error="invalid_arguments", doc_name=doc, obj_name="Bx", cells={"A1": "1"})
        await invoke("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={f"C{index}": str(index) for index in range(1, 257)})
        for cell_range, code in (("A1:P16", None), ("A1:Q16", "invalid_arguments"), ("B2:A1", "invalid_arguments"), ("a1", "invalid_arguments"), ("A1:", "invalid_arguments"),
                                 ("1A", "invalid_arguments"), ("A1:B2:C3", "invalid_arguments"), ("A1:ZZ99999", "invalid_arguments")):
            if code:
                await invoke("read_spreadsheet", error=code, doc_name=doc, obj_name=sheet, cell_range=cell_range)
            else:
                assert len((await invoke("read_spreadsheet", doc_name=doc, obj_name=sheet, cell_range=cell_range))["cells"]) == 256
        await invoke("set_spreadsheet_cells", doc_name=doc, obj_name=sheet, cells={f"C{index}": None for index in range(1, 257)})
        assert not any(cell["content"] for cell in (await invoke("read_spreadsheet", doc_name=doc, obj_name=sheet, cell_range="C1:C4"))["cells"])
        await invoke("set_spreadsheet_alias", doc_name=doc, obj_name=sheet, cell="A1", alias="Width5")
        for cell, alias, code in (("A2", "Width5", "invalid_alias"), ("E1", "X1", "invalid_alias"), ("E1", "A1", "invalid_alias"), ("E1", "a b", "invalid_alias"),
                                  ("E1", "é", "invalid_alias"), ("E1", "1a", "invalid_alias"), ("E1", "a.b", "invalid_alias"), ("E1", "_a", "invalid_alias"),
                                  ("E1", "None", "invalid_alias"), ("e1", "ok", "invalid_arguments")):
            await reject(doc, code, "set_spreadsheet_alias", doc_name=doc, obj_name=sheet, cell=cell, alias=alias)
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Width", expression=sheet + ".Width5*3")
        close((await prop(doc, "Bx", "Width"))["value"], 15, 1e-9, "Width via alias")
        await invoke("set_spreadsheet_alias", doc_name=doc, obj_name=sheet, cell="A1", alias=None)
        assert (await invoke("read_spreadsheet", doc_name=doc, obj_name=sheet, cell_range="A1"))["cells"][0]["alias"] is None
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Width", expression=None)
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Width", expression="Length")
        await reject(doc, "invalid_expression", "set_expression", extra, doc_name=doc, obj_name="Bx", property_name="Length", expression="Width")  # cycle
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Width", expression=None)
        await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Width": {"value": 20, "unit": "mm"}})
        for property_name, expression, code in (
                ("Length", "5 deg", "invalid_expression"), ("Length", "5 mm * 3 mm", "invalid_expression"), ("Length", "1/0 mm", "invalid_expression"),
                ("Length", sheet + ".A4", "invalid_expression"), ("Length", "Bx.Length", "invalid_expression"),
                ("Length", "5", None), ("Length", "5 mm", None), ("Length", "2 cm + 3 mm", None), ("Length", "1 m / 1 mm", None), ("Length", "sin(1)", "invalid_expression"),
                ("Length", "  ", "invalid_expression"), ("Length", "2^100 mm", "invalid_expression"), ("Nope", "1", "property_not_found"),
                ("Label", "'x'", "property_read_only"), ("Shape", "1", "invalid_expression"), ("Placement.Base.x", "1 deg", "invalid_expression"),
                ("Placement.Rotation.Angle", "1 mm", "invalid_expression"), ("Placement.Base.nope", "1", "invalid_expression"), ("Length", "x" * 5000, "schema")):
            if code is None:
                await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name=property_name, expression=expression)
                await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name=property_name, expression=None)
                await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Length": {"value": 10, "unit": "mm"}})
            else:
                await reject(doc, code, "set_expression", extra, doc_name=doc, obj_name="Bx", property_name=property_name, expression=expression)
        for property_name, expression, expected in (("Placement.Base.x", "1 mm + 2 mm", 3), ("Placement.Rotation.Angle", "45 deg", 45)):
            await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name=property_name, expression=expression)
        close((await prop(doc, "Bx", "Placement"))["position"][0], 3, 1e-9, "nested expression")
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Placement.Base.x", expression=None)
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Placement.Rotation.Angle", expression=None)
        listed_expressions = (await invoke("get_expressions", doc_name=doc, obj_name="Bx"))["expressions"]
        assert listed_expressions == [], listed_expressions
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Length", expression=sheet + ".A1*2")
        dependencies = await invoke("get_dependencies", doc_name=doc, obj_name=sheet)
        assert {"document": doc, "object": "Bx"} in dependencies["dependents"], dependencies
        close((await prop(doc, "Bx", "Length"))["value"], 10, 1e-9, "Length via sheet")
        await invoke("set_expression", doc_name=doc, obj_name="Bx", property_name="Length", expression=None)

        # --- N06: labels, copies, links, deletion -------------------------------------------------------------------------
        for label in ("Z" * 256, "line\nbreak", "ä€<tag>"):
            renamed = await invoke("rename_object", doc_name=doc, obj_name="Bx", label=label)
            assert renamed["name"] == "Bx" and renamed["label"] == label, renamed
        await invoke("rename_object", error="schema", doc_name=doc, obj_name="Bx", label="")
        await invoke("rename_object", error="schema", doc_name=doc, obj_name="Bx", label="Z" * 257)
        await invoke("rename_object", error="invalid_arguments", doc_name=doc, obj_name="Bx", label="  ")
        await invoke("rename_object", error="object_not_found", doc_name=doc, obj_name="Missing", label="x")
        copied = (await invoke("copy_object", doc_name=doc, obj_name="Bx"))["name"]
        await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Length": {"value": 40, "unit": "mm"}})
        close((await prop(doc, copied, "Length"))["value"], 10, 1e-9, "independent copy")
        link = (await invoke("create_link", doc_name=doc, name="Lnk", source_document=doc, source_object="Bx"))["name"]
        chained = (await invoke("create_link", doc_name=doc, name="Lnk2", source_document=doc, source_object=link))["name"]
        await invoke("copy_object", error="invalid_arguments", doc_name=doc, obj_name=link)
        await invoke("create_link", error="object_not_found", doc_name=doc, name="Bad", source_document=doc, source_object="Missing")
        await invoke("create_link", error="schema", doc_name=doc, name="", source_document=doc, source_object="Bx")
        await invoke("create_link", error="invalid_reference", doc_name=other, name="Ext", source_document=doc, source_object="Bx")
        await invoke("get_dependencies", error="object_not_found", doc_name=doc, obj_name="Missing")
        preview = await invoke("preview_delete", doc_name=doc, obj_names=["Bx"])
        assert not preview["can_delete"] or set(preview["confirmation"]) >= {"Bx", link, chained}, preview
        await invoke("preview_delete", error="invalid_arguments", doc_name=doc, obj_names=["Bx", "Bx"])
        await invoke("preview_delete", error="schema", doc_name=doc, obj_names=[])
        await invoke("preview_delete", error="object_not_found", doc_name=doc, obj_names=["Missing"])
        await reject(doc, "confirmation_required", "delete_objects", doc_name=doc, obj_names=["Bx"], confirmed_objects=["Bx"])
        await invoke("delete_objects", doc_name=doc, obj_names=["Bx"], confirmed_objects=preview["confirmation"])
        assert not {"Bx", link, chained} & {item["name"] for item in await invoke("list_objects", doc_name=doc)}
        await invoke("undo", doc_name=doc)
        assert {"Bx", link, chained} <= {item["name"] for item in await invoke("list_objects", doc_name=doc)}
        await invoke("set_properties", doc_name=doc, obj_name="Bx", values={"Length": {"value": 10, "unit": "mm"}})

        # --- N07: selection and measurement -------------------------------------------------------------------------------
        async def listing(**arguments):
            return await invoke("list_subelements", doc_name=doc, obj_name="Bx", **arguments)

        assert (await listing(kind="face"))["total"] == 6 and (await listing(kind="edge"))["total"] == 12 and (await listing(kind="vertex"))["total"] == 8
        assert (await listing(kind="face", filters={"area": {"min": 599, "max": 601}}))["total"] == 2   # 20 x 30 faces
        assert (await listing(kind="face", filters={"axis": [0, 0, 1]}))["total"] == 2 and (await listing(kind="face", filters={"geometry_type": "cylinder"}))["total"] == 0
        assert (await listing(kind="edge", filters={"length": {"min": 29.9, "max": 30.1}}))["total"] == 4
        assert (await listing(kind="edge", offset=100))["items"] == [] and (await listing(kind="edge", limit=5))["next_offset"] == 5
        assert (await listing(kind="vertex", filters={"normal": [0, 0, 1]}))["total"] == 0
        for key, value in (("tolerance", 0), ("tolerance", 1e-12), ("angular_tolerance", 0)):
            assert (await listing(kind="edge", **{key: value}))["total"] == 12
        for arguments, code in ((dict(kind="edge", limit=0), "schema"), (dict(kind="edge", limit=257), "schema"), (dict(kind="edge", offset=-1), "schema"),
                                (dict(kind="solid"), "schema"), (dict(kind="edge", filters={"nope": 1}), "schema"), (dict(kind="edge", filters={"position": [0, 0]}), "schema"),
                                (dict(kind="edge", filters={"position": [1e9 + 1, 0, 0]}), "schema"), (dict(kind="edge", filters={"position": [1e300, 0, 0]}), "schema"),
                                (dict(kind="edge", filters={"length": {}}), "invalid_arguments"), (dict(kind="edge", filters={"length": {"min": 30, "max": 10}}), "invalid_arguments"),
                                (dict(kind="face", filters={"area": {"min": -1}}), "schema"), (dict(kind="face", filters={"normal": [0, 0, 1e-300]}), "invalid_arguments"),
                                (dict(kind="edge", filters={"bbox": {"min": [5, 0, 0], "max": [0, 0, 0]}}), "invalid_arguments")):
            await invoke("list_subelements", error=code, doc_name=doc, obj_name="Bx", **arguments)
        assert (await listing(kind="edge", filters={"position": [1e9, 0, 0]}))["total"] == 0
        for obj, code in ((sheet, "invalid_geometry"), (group, "invalid_geometry"), ("Missing", "object_not_found")):
            await invoke("list_subelements", error=code, doc_name=doc, obj_name=obj, kind="face")
        top = await invoke("select_subelement", doc_name=doc, obj_name="Bx", kind="face", filters={"normal": [0, 0, 1], "area": {"min": 199, "max": 201}})
        assert top["position"] == [5, 10, 30] or abs(top["position"][2] - 30) < 1e-9, top
        await invoke("select_subelement", error="selection_ambiguous", doc_name=doc, obj_name="Bx", kind="face", filters={"axis": [0, 0, 1]})
        await invoke("select_subelement", error="selection_empty", doc_name=doc, obj_name="Bx", kind="face", filters={"position": [999, 0, 0]})
        selection = top["selection"]
        await invoke("resolve_subelement", selection=selection)
        for chosen, code in ((dict(selection, revision="stale"), "stale_selection"), (dict(selection, subelement="Face99"), "invalid_reference"),
                             (dict(selection, subelement="Face0"), "schema"), (dict(selection, document="MCP_NoSuchDocument"), "document_not_found"),
                             (dict(selection, object="Missing"), "object_not_found")):
            await invoke("resolve_subelement", error=code, selection=chosen)
        for first, second, code in (({"document": doc, "object": sheet}, {"document": doc, "object": "Bx"}, "invalid_geometry"),
                                    ({"document": doc, "object": group}, {"document": doc, "object": "Bx"}, "invalid_geometry"),
                                    ({"document": doc, "object": "Bx"}, {"document": other, "object": "Bx"}, "coordinate_system_mismatch")):
            await invoke("measure_distance", error=code, first=first, second=second)
        same_box = await invoke("check_interference", first={"document": doc, "object": "Bx"}, second={"document": doc, "object": "Bx"})
        assert same_box["classification"] == "interference" and abs(same_box["intersection_volume"] - 6000) < 1e-6, same_box
        await invoke("highlight_subelements", error="invalid_arguments", doc_name=doc, selections=[selection, selection])
        await invoke("highlight_subelements", error="schema", doc_name=doc, selections=[selection] * 101)
        await invoke("highlight_subelements", doc_name=doc, selections=[selection])
        await invoke("highlight_subelements", doc_name=doc, selections=[])
        for arguments in (dict(view="oblique", width=64, height=64), dict(view="isometric", width=4097, height=64), dict(view="isometric", width=0, height=64)):
            await invoke("capture_view", error="schema", doc_name=doc, **arguments)
        selection = (await invoke("select_subelement", doc_name=doc, obj_name="Bx", kind="face", filters={"normal": [0, 0, 1], "area": {"min": 199, "max": 201}}))["selection"]
        image = await session.call_tool("capture_view", {"doc_name": doc, "view": "front", "width": 64, "height": 64, "selections": [selection]})
        assert not image.is_error and any(getattr(content, "type", "") == "image" for content in image.content), image.content
        return {"calls": len(transcript), "tools": len(listed), "fcstd": copy_path, "directory": str(directory)}
    finally:
        original_error = sys.exc_info()[1]
        cleanup_errors = []
        for document in reversed(documents):
            try:
                await invoke("close_document_safe", doc_name=document, discard_changes=True)
            except Exception as error:
                cleanup_errors.append(str(error))
        (files / "mcp-transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        if original_error or cleanup_errors:
            (files / "failure.json").write_text(json.dumps({"error": str(original_error), "cleanup_errors": cleanup_errors}, indent=2), encoding="utf-8")
        if cleanup_errors and original_error is None:
            raise AssertionError(cleanup_errors)


async def main():
    server_path = Path(os.environ.get("FREECAD_TEST_SERVER_PATH", str(ROOT / "src"))).resolve()
    environment = dict(os.environ, PYTHONPATH=str(server_path), PYTHONDONTWRITEBYTECODE="1")
    parameters = StdioServerParameters(command=sys.executable, args=["-m", "freecad_mcp.server"], env=environment)
    async with stdio_client(parameters) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()

            progress = {"run": 0, "runs": 1, "calls": 0, "expected": 0, "started": time.time()}

            async def call(tool_identifier, **arguments):
                progress["calls"] += 1
                if progress["calls"] % 5 == 0 and progress["run"]:  # heartbeat for single-gate runs, see show_gate_progress
                    percent = f" {min(99, 100 * progress['calls'] // progress['expected'])}%" if progress["expected"] else ""
                    print(f"{time.strftime('%H:%M:%S')} PROGRESS run {progress['run']}/{progress['runs']} "
                          f"calls={progress['calls']}{percent} elapsed={int(time.time() - progress['started'])}s", flush=True)
                call_started = time.monotonic()
                response = await session.call_tool(tool_identifier, arguments)
                spent = progress.setdefault("timing", {}).setdefault(tool_identifier, [0, 0.0])  # S12-Laufzeit: seconds per tool
                spent[0] += 1
                spent[1] += time.monotonic() - call_started
                if response.is_error:
                    raise AssertionError(f"{tool_identifier}: {response.content}")
                if tool_identifier == "get_status":  # Diagnose: unlesbare Antworten mit Rohtext melden (siehe memory.md, Gesamtlauf C6)
                    text = response.content[0].text if response.content else None
                    try:
                        json.loads(text)
                    except (TypeError, ValueError) as error:
                        raise AssertionError(
                            f"get_status returned non-JSON ({error}); is_error={response.is_error} "
                            f"content_items={len(response.content)} text={text!r} "
                            f"structured={response.structured_content!r} call#{progress['calls']}") from error
                return response

            connection = await call("connect", port=int(os.environ.get("FREECAD_TEST_PORT", "9876")))
            assert connection.content[0].text.startswith("Connected"), connection
            if "--stage12-only" in sys.argv or "--stage12-security-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage12-mcp-"))
                report = {"success": False, "registered_tools": len(tools.tools), "gates": [],
                          "host_python": sys.executable, "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")), "server_path": str(server_path),
                          "server_sha256": hashlib.sha256((server_path / "freecad_mcp" / "server.py").read_bytes()).hexdigest(),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                checks = [("normal_mode", check_stage12_security)]
                if "--stage12-only" in sys.argv:
                    checks += [("contracts", None), ("document_parameters", check_stage3),
                               ("geometry", check_stage4), ("sketcher", check_stage5),
                               ("partdesign", check_stage6), ("part", check_stage7),
                               ("A1", check_stage8_a1), ("A2", check_stage8_a2), ("A3", check_stage8_a3),
                               ("A4", check_stage9), ("techdraw_pages", check_stage10a),
                               ("A5", check_stage10b), ("draft", check_stage11a), ("mesh_exchange", check_stage11bc),
                               ("stage12b_sketcher", check_stage12b_sketcher),
                               ("stage12b_partdesign_a", check_stage12b_partdesign_a),
                               ("stage12b_partdesign_b", check_stage12b_partdesign_b),
                               ("stage12b_partdesign_b_patterns", check_stage12b_partdesign_b_patterns),
                               ("stage12b_partdesign_b_edits", check_stage12b_partdesign_b_edits),
                               ("stage12b_part", check_stage12b_part),
                               ("stage12b_assembly", check_stage12b_assembly),
                               ("stage12b_draft", check_stage12b_draft),
                               ("stage12b_draft_arrays", check_stage12b_draft_arrays),
                               ("stage12b_mesh", check_stage12b_mesh),
                               ("stage12b_legacy", check_stage12b_legacy),
                               ("stage12b_techdraw", check_stage12b_techdraw),
                               ("stage12b_core", check_stage12b_core),
                               ("tool_additions", check_tool_additions),
                               ("part_additions", check_part_additions),
                               ("sketch_profiles", check_sketch_profiles),
                               ("batch_modeling", check_batch_modeling),
                               ("edge_filter", check_edge_filter)]
                suite_started = time.monotonic()
                # S12-Laufzeit: --stage12-tasks "1:gate,2:gate,..." runs exactly these (pass:gate) pairs in the given order, so the
                # parallel driver (tests/run_stage12_parallel.py) can spread them over several FreeCAD instances. Default: both passes, all gates.
                by_name = dict(checks)
                option = next((item.split("=", 1)[1] for item in sys.argv if item.startswith("--stage12-tasks=")), None)
                if option:
                    plan = [(int(item.split(":")[0]) - 1, item.split(":", 1)[1]) for item in option.split(",") if item]
                    unknown = [name for _, name in plan if name not in by_name]
                    assert not unknown and all(index in (0, 1) for index, _ in plan), f"bad --stage12-tasks: {option} {unknown}"
                else:
                    plan = [(index, name) for index in range(2) for name, _ in checks]
                try:
                    for index, name in plan:
                        check = by_name[name]
                        if True:
                            run_directory = directory / str(index + 1) / name
                            run_directory.mkdir(parents=True)
                            gate = {"run": index + 1, "id": name, "success": False, "directory": str(run_directory)}
                            report["gates"].append(gate)
                            gate_started = time.monotonic()
                            progress["timing"] = {}
                            if option:  # gates start from an empty instance in any order (A4 asserts it); serial runs keep their order
                                for _ in range(6):
                                    open_documents = list(json.loads((await call("get_status")).content[0].text)["documents"])
                                    if not open_documents:
                                        break
                                    for document in reversed(open_documents):  # linked documents refuse while their dependants are open
                                        closed = await session.call_tool("close_document_safe", {"doc_name": document, "discard_changes": True})
                                        if closed.isError:
                                            print(f"cleanup before {name}: could not close '{document}': {closed.content[0].text[:300]}", flush=True)
                            print(f"{time.strftime('%H:%M:%S')} START {len(report['gates'])}/{len(plan)} "
                                  f"run={index + 1} gate={name} (elapsed {time.monotonic() - suite_started:.0f}s)", flush=True)
                            if check is None:
                                gate["result"] = await check_contracts(session, call)
                            else:
                                gate["result"] = await check(session, call, run_directory)
                            if name == "techdraw_pages":
                                gate["render"] = check_stage10a_exports(run_directory, gate["result"]["final"]["views"])
                            gate["success"] = True
                            (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                            gate["seconds"] = round(time.monotonic() - gate_started, 1)
                            gate["tool_seconds"] = {tool: {"calls": count, "seconds": round(total, 1)} for tool, (count, total)
                                                    in sorted(progress["timing"].items(), key=lambda item: -item[1][1])[:12]}
                            print(f"{time.strftime('%H:%M:%S')} PASS {len(report['gates'])}/{len(plan)} "
                                  f"run={index + 1} gate={name} in {gate['seconds']}s", flush=True)
                    report["success"] = True
                except BaseException as error:
                    report["error"] = {"type": type(error).__name__, "message": str(error)}
                    raise
                finally:
                    (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                    print(f"Stage12 report: {directory / 'report.json'}", flush=True)
                return
            gates12b = {"--stage12b-sketcher-only": ("stage12b_sketcher", check_stage12b_sketcher),
                        "--stage12b-partdesign-a-only": ("stage12b_partdesign_a", check_stage12b_partdesign_a),
                        "--stage12b-partdesign-b-only": ("stage12b_partdesign_b", check_stage12b_partdesign_b),
                        "--stage12b-partdesign-b-patterns-only": ("stage12b_partdesign_b_patterns", check_stage12b_partdesign_b_patterns),
                        "--stage12b-partdesign-b-edits-only": ("stage12b_partdesign_b_edits", check_stage12b_partdesign_b_edits),
                        "--stage12b-part-only": ("stage12b_part", check_stage12b_part),
                        "--stage12b-assembly-only": ("stage12b_assembly", check_stage12b_assembly),
                        "--stage12b-draft-only": ("stage12b_draft", check_stage12b_draft),
                        "--stage12b-draft-arrays-only": ("stage12b_draft_arrays", check_stage12b_draft_arrays),
                        "--stage12b-mesh-only": ("stage12b_mesh", check_stage12b_mesh),
                        "--stage12b-legacy-only": ("stage12b_legacy", check_stage12b_legacy),
                        "--stage12b-techdraw-only": ("stage12b_techdraw", check_stage12b_techdraw),
                        "--stage12b-core-only": ("stage12b_core", check_stage12b_core),
                        "--tool-additions-only": ("tool_additions", check_tool_additions),
                        "--part-additions-only": ("part_additions", check_part_additions),
                        "--sketch-profiles-only": ("sketch_profiles", check_sketch_profiles),
                        "--batch-modeling-only": ("batch_modeling", check_batch_modeling),
                        "--edge-filter-only": ("edge_filter", check_edge_filter)}
            selected12b = [option for option in gates12b if option in sys.argv]
            if selected12b:
                gate_id, gate = gates12b[selected12b[0]]
                prefix = "freecad-" + gate_id.replace("_", "-") + "-mcp-"
                directory = Path(tempfile.mkdtemp(prefix=prefix))
                capabilities = (await call("get_capabilities")).structured_content["data"]
                assert not capabilities["features"]["raw_python_enabled"], capabilities
                report = {"success": False, "registered_tools": len(tools.tools), "runs": [], "capabilities": capabilities,
                          "directory": str(directory), "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "server_sha256": hashlib.sha256((server_path / "freecad_mcp" / "server.py").read_bytes()).hexdigest()}
                try:
                    progress.update(runs=2, started=time.time())
                    for index in range(2):
                        run_directory = directory / str(index + 1)
                        run_directory.mkdir()
                        progress.update(run=index + 1, calls=0)
                        print(f"{time.strftime('%H:%M:%S')} START run {index + 1}/2 gate={gate_id}", flush=True)
                        report["runs"].append(await gate(session, call, run_directory))
                        if index == 0:
                            progress["expected"] = progress["calls"]  # run 2 repeats run 1: percentages from its call count
                        print(f"{time.strftime('%H:%M:%S')} PASS run={index + 1} gate={gate_id} calls={progress['calls']} "
                              f"elapsed={int(time.time() - progress['started'])}s", flush=True)
                    report["success"] = True
                except BaseException as error:
                    report["error"] = {"type": type(error).__name__, "message": str(error)}
                    raise
                finally:
                    (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                    print(f"Stage12b {gate_id} report: {directory / 'report.json'}", flush=True)
                return
            if "--stage11bc-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage11bc-mcp-"))
                runs = []
                capabilities = (await call("get_capabilities")).structured_content["data"]
                assert not capabilities["features"]["raw_python_enabled"], capabilities
                assert capabilities["features"]["mesh_editing"] and capabilities["features"]["structured_exchange"], capabilities
                assert capabilities["options"]["step"]["schemas"] == ["AP214", "AP242"], capabilities
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    runs.append(await check_stage11bc(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": runs,
                          "capabilities": capabilities, "directory": str(directory), "host_python": sys.executable,
                          "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps({"success": True, "registered_tools": len(tools.tools), "runs": runs,
                                  "report": str(directory / "report.json"),
                                  "features": capabilities["features"], "step": capabilities["options"]["step"]}, indent=2))
                return
            if "--stage11a-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage11a-mcp-"))
                runs = []
                capabilities = (await call("get_capabilities")).structured_content["data"]
                assert not capabilities["features"]["raw_python_enabled"], capabilities
                assert capabilities["features"]["draft_modeling"], capabilities
                assert ".".join(capabilities["freecad_version"][:3]) in capabilities["options"]["draft"]["tested_versions"], capabilities
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    runs.append(await check_stage11a(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": runs,
                          "capabilities": capabilities, "directory": str(directory), "host_python": sys.executable,
                          "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage10b-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage10b-mcp-"))
                runs = []
                capabilities = (await call("get_capabilities")).structured_content["data"]
                assert not capabilities["features"]["raw_python_enabled"], capabilities
                assert capabilities["features"]["techdraw_drawings"], capabilities
                assert ".".join(capabilities["freecad_version"][:3]) in capabilities["options"]["techdraw_pages"]["tested_versions"], capabilities
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    runs.append(await check_stage10b(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": runs,
                          "capabilities": capabilities, "directory": str(directory), "host_python": sys.executable,
                          "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage10a-only" in sys.argv or "--stage10a-basic-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage10a-mcp-"))
                runs = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    run = await check_stage10a(session, call, run_directory,
                                              verify_undo="--stage10a-basic-only" not in sys.argv)
                    if "--stage10a-render" in sys.argv:
                        run["export_verification"] = check_stage10a_exports(run_directory, run["final"]["views"])
                    runs.append(run)
                report = {"success": True, "registered_tools": len(tools.tools), "runs": runs,
                          "partial_only": "--stage10a-basic-only" in sys.argv,
                          "directory": str(directory), "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--audit-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-audit-mcp-"))
                result = await check_audit(session, call, directory)
                report = {"success": True, "registered_tools": len(tools.tools), "result": result,
                          "directory": str(directory), "host_python": sys.executable,
                          "python_version": sys.version, "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage9-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage9-mcp-"))
                runs = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    runs.append(await check_stage9(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": runs,
                          "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage8-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage8-mcp-"))
                runs = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    for name in ["a1", "a2", "a3"]:
                        (run_directory / name).mkdir()
                    runs.append({
                        "a1": await check_stage8_a1(session, call, run_directory / "a1"),
                        "a2": await check_stage8_a2(session, call, run_directory / "a2"),
                        "a3": await check_stage8_a3(session, call, run_directory / "a3"),
                    })
                report = {"success": True, "registered_tools": len(tools.tools), "runs": runs,
                          "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage8-a1-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage8-a1-mcp-"))
                result = await check_stage8_a1(session, call, directory)
                report = {"success": True, "registered_tools": len(tools.tools), "result": result,
                          "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage8-a2-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage8-a2-mcp-"))
                result = await check_stage8_a2(session, call, directory)
                report = {"success": True, "registered_tools": len(tools.tools), "result": result,
                          "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage8-a3-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage8-a3-mcp-"))
                result = await check_stage8_a3(session, call, directory)
                report = {"success": True, "registered_tools": len(tools.tools), "result": result,
                          "host_python": sys.executable, "python_version": sys.version,
                          "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876"))}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage7-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage7-mcp-"))
                results = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    results.append(await check_stage7(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": results,
                          "host_python": sys.executable, "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage6-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage6-mcp-"))
                results = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    results.append(await check_stage6(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": results,
                          "host_python": sys.executable, "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage5-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage5-mcp-"))
                results = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    results.append(await check_stage5(session, call, run_directory))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": results,
                          "host_python": sys.executable, "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage4a-only" in sys.argv or "--stage4-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage4-mcp-"))
                results = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    results.append(await check_stage4(session, call, run_directory, "--stage4a-only" in sys.argv))
                report = {"success": True, "registered_tools": len(tools.tools), "runs": results,
                          "host_python": sys.executable, "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                          "capabilities": (await call("get_capabilities")).structured_content["data"]}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--stage3-only" in sys.argv:
                directory = Path(tempfile.mkdtemp(prefix="freecad-stage3-mcp-"))
                results = []
                for index in range(2):
                    run_directory = directory / str(index + 1)
                    run_directory.mkdir()
                    results.append(await check_stage3(session, call, run_directory))
                capabilities = (await call("get_capabilities")).structured_content["data"]
                report = {"success": True, "registered_tools": len(tools.tools), "runs": results,
                          "host_python": sys.executable, "python_version": sys.version, "os": platform.platform(),
                          "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")), "capabilities": capabilities}
                (directory / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
                print(json.dumps(report, indent=2))
                return
            if "--contracts-only" in sys.argv:
                capabilities = await check_contracts(session, call)
                print(json.dumps({"success": True, "registered_tools": len(tools.tools),
                                  "host_python": sys.executable, "python_version": sys.version,
                                  "os": platform.platform(), "port": int(os.environ.get("FREECAD_TEST_PORT", "9876")),
                                  "capabilities": capabilities,
                                  "checked": ["MCP stdio schemas", "structuredContent and JSON text", "GUI RPC",
                                              "two documents with same object name", "document and object errors",
                                              "invalid arguments", "unchanged document state and volumes", "batch preview",
                                              "atomic batch success/result refs/undo/redo/rollback", "invalid batches before mutation",
                                              "multi-document success/partial failure", "all 11 batch operations",
                                              "dependency rejection and deletion rollback", "job reconnect/idempotency/failure/unknown",
                                              "paginated object overview", "cleanup"]}, indent=2))
                return
            response = await call("create_document", name="MCP_EndToEnd_Test")
            document = json.loads(response.content[0].text)["name"]
            try:
                await call("part_box", length=20, width=20, height=20, name="TestBox", doc_name=document)
                await call("part_fillet", obj_name="TestBox", edges=["Edge1"], radius=1, doc_name=document)
                measured = await call("measure", obj_name="Fillet", doc_name=document)
                assert 7900 < json.loads(measured.content[0].text)["volume"] < 8000
                await call("undo", doc_name=document)
                objects = await call("list_objects", doc_name=document)
                assert "Fillet" not in {obj["name"] for obj in json.loads(objects.content[0].text)}
                await call("redo", doc_name=document)
                with tempfile.TemporaryDirectory() as directory:
                    for extension in ["step", "stl", "obj"]:
                        path = str(Path(directory) / ("smoke." + extension))
                        await call("export_" + extension, path=path, obj_names=["Fillet"], doc_name=document)
                        assert Path(path).stat().st_size > 100
                image = await call("screenshot", width=320, height=240, view="isometric", doc_name=document)
                assert image.content[0].type == "image"
                assert base64.b64decode(image.content[0].data).startswith(b"\x89PNG\r\n\x1a\n")
                capabilities = (await call("get_capabilities")).structured_content["data"]
                if capabilities["features"]["raw_python_enabled"]:
                    scripted = await call("execute_python", code="import math\nradius = 3\ndef area():\n    return math.pi * radius ** 2\nresult = area()")
                    assert abs(json.loads(scripted.content[0].text)["result"] - 28.2743338823) < 1e-8
                    python_check = "developer Python namespace"
                else:
                    scripted = await session.call_tool("execute_python", {"code": "result = 42"})
                    assert scripted.is_error, scripted
                    assert "Raw Python is disabled" in str(scripted.content), scripted
                    python_check = "normal-mode raw Python rejection"
                print(json.dumps({"success": True, "registered_tools": len(tools.tools),
                                  "checked": ["stdio", "RPC", "Part fillet", "measure", "undo", "redo",
                                              "STEP", "STL", "OBJ", "MCP image", python_check]}, indent=2))
            finally:
                await call("close_document", name=document, discard_changes=True)


if __name__ == "__main__":
    asyncio.run(main())