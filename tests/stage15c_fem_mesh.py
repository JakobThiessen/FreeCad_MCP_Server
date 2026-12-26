"""Stage 15c MCP gate: Gmsh mesh of a FEM analysis (fem_create_mesh, fem_mesh_info) over real MCP stdio.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and an MCP host with
FREECAD_MCP_TOOLSETS=all,fem. The user's FreeCAD session is never touched; only the GUI started here is terminated, by its own PID.
Gmsh runs in a private temp directory that is removed afterwards. No solver run (15d).

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage15c_fem_mesh.py [--port 9991]
"""

import asyncio
import glob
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9991
SCRATCH = str(Path(tempfile.gettempdir()) / "fcfem15c_*")


async def gate(base):
    gui = ops.Gui("fem15c", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem") as mcp:
            names = [tool.name for tool in (await mcp.session.list_tools()).tools]
            assert len(names) == 231 and {"fem_create_mesh", "fem_mesh_info"} <= set(names), len(names)
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="MeshGate"))["name"]
            try:
                await check_mesh(mcp, doc, base, results)
            finally:
                await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)
        results["success"] = True
    finally:
        gui.kill()
    return results


async def check_mesh(mcp, doc, base, results):
    box = (await mcp.read("part_box", doc_name=doc, name="Beam", length=1000, width=100, height=100))["name"]
    name = (await mcp.data("fem_create_analysis", doc_name=doc, name="Cantilever"))[0]["reference"]["object"]
    error = await mcp.failure("fem_mesh_info", doc_name=doc, analysis_name=name)
    assert error["code"] == "mesh_missing", error
    dirs = set(glob.glob(SCRATCH))
    mesh, _ = await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=name, shape_name=box, max_element_size_mm=25)
    assert set(glob.glob(SCRATCH)) == dirs, "Gmsh temp directory must be removed"
    assert mesh["updated"] is False and mesh["element_order"] == "2nd" and mesh["shape"]["object"] == box, mesh
    assert mesh["volume_elements"] > 500 and mesh["nodes"] > mesh["volume_elements"], mesh
    assert abs(mesh["mesh_volume_mm3"] - 1e7) <= 1e3 and mesh["volume_deviation"] < 1e-4, mesh
    assert 1.0 < mesh["quality"]["aspect_ratio_max"] < 20.0, mesh["quality"]
    info, _ = await mcp.data("fem_mesh_info", doc_name=doc, analysis_name=name)
    assert (info["nodes"], info["volume_elements"]) == (mesh["nodes"], mesh["volume_elements"]), info
    inspected, _ = await mcp.data("fem_inspect", doc_name=doc, analysis_name=name)
    assert inspected["mesh"]["nodes"] == mesh["nodes"], inspected
    # regenerate finer with first-order elements: same mesh object
    finer, _ = await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=name, shape_name=box,
                              max_element_size_mm=15, element_order="1st")
    assert finer["updated"] is True and finer["reference"] == mesh["reference"], finer
    assert finer["volume_elements"] > mesh["volume_elements"] and finer["nodes"] < 4 * finer["volume_elements"], finer
    # structured errors without partial model; schema-level rejections as protocol errors
    second = (await mcp.data("fem_create_analysis", doc_name=doc, name="Second"))[0]["reference"]["object"]
    before = {item["reference"]["object"] for item in (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]}
    error = await mcp.failure("fem_create_mesh", doc_name=doc, analysis_name=second, shape_name=box, max_element_size_mm=1)
    assert error["code"] == "limit_exceeded", error                       # ~84 million elements estimated
    error = await mcp.failure("fem_create_mesh", doc_name=doc, analysis_name=second, shape_name=name, max_element_size_mm=50)
    assert error["code"] == "invalid_reference", error                    # a FEM object is no shape
    error = await mcp.failure("fem_create_mesh", doc_name=doc, analysis_name=second, shape_name=box, max_element_size_mm=50, min_element_size_mm=60)
    assert error["code"] == "invalid_arguments", error
    error = await mcp.failure("fem_create_mesh", doc_name=doc, analysis_name=second, shape_name="Missing", max_element_size_mm=50)
    assert error["code"] == "object_not_found", error
    for arguments in (dict(max_element_size_mm=0), dict(max_element_size_mm=-1), dict(max_element_size_mm="25 mm"),
                      dict(max_element_size_mm=True), dict(max_element_size_mm=25, element_order="3rd")):
        assert gate_client.rejected_by_schema(await mcp.call("fem_create_mesh", doc_name=doc, analysis_name=second, shape_name=box, **arguments)), arguments
    assert before == {item["reference"]["object"] for item in (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]}
    assert set(glob.glob(SCRATCH)) == dirs
    assert (await mcp.data("fem_mesh_info", doc_name=doc, analysis_name=name))[0]["nodes"] == finer["nodes"]   # untouched by failures
    # undo/redo of the mesh run keeps a mesh with the same counts
    await mcp.ok("undo", doc_name=doc)
    await mcp.ok("redo", doc_name=doc)
    assert (await mcp.data("fem_mesh_info", doc_name=doc, analysis_name=name))[0]["nodes"] == finer["nodes"]
    # save, close, reopen: the mesh is stored in the document
    path = str(base / "MeshGate.FCStd")
    await mcp.ok("save_document_safe", doc_name=doc, path=path)
    await mcp.ok("close_document_safe", doc_name=doc, discard_changes=True)
    reopened = (await mcp.read("open_document", path=path))["name"]
    try:
        again, _ = await mcp.data("fem_mesh_info", doc_name=reopened, analysis_name=name)
        assert (again["nodes"], again["volume_elements"]) == (finer["nodes"], finer["volume_elements"]), again
    finally:
        await mcp.call("close_document_safe", doc_name=reopened, discard_changes=True)
    results["mesh"] = {"nodes": finer["nodes"], "elements": finer["volume_elements"],
                       "aspect_ratio_max": mesh["quality"]["aspect_ratio_max"]}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage15c-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
