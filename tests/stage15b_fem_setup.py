"""Stage 15b MCP gate: FEM analysis setup (analysis, material, constraints, inspect, edit) over real MCP stdio.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and MCP host
processes with different toolsets: default (226 tools, no fem), all,fem (239 with all FEM tools) and all,bim,fem (264). The user's FreeCAD
session is never touched; only the GUI started here is terminated, by its own PID. No mesh and no solver run (15c/15d).

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage15b_fem_setup.py [--port 9990]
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9990
FEM_TOOLS = {"fem_create_analysis", "fem_set_material", "fem_add_constraint", "fem_edit_constraint", "fem_inspect",
             "fem_create_mesh", "fem_mesh_info", "fem_check", "fem_solve", "fem_solve_status", "fem_cancel_solve",
             "fem_get_results", "fem_show_results"}
NOTE = "Setup only: no mesh or solver result; no strength statement."


def near(actual, expected, tolerance=1e-6):
    assert abs(actual - expected) <= tolerance, (actual, expected)


async def tool_names(mcp):
    return [tool.name for tool in (await mcp.session.list_tools()).tools]


async def pick(mcp, doc, obj, kind, **filters):
    data, _ = await mcp.data("select_subelement", doc_name=doc, obj_name=obj, kind=kind, filters=filters)
    return data["selection"]


async def gate(base):
    gui = ops.Gui("fem15b", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        # 1. toolset gating: default has no fem tools; fem is opt-in and counts are exact
        async with ops.mcp_session(ROOT / "src") as host:
            names = await tool_names(host)
            assert len(names) == 226 and not FEM_TOOLS & set(names), len(names)
            results["default_tools"] = len(names)
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,bim") as host:
            assert len(await tool_names(host)) == 251
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,bim,fem") as host:
            assert len(await tool_names(host)) == 264
            results["all_bim_fem_tools"] = 264
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem") as mcp:
            names = await tool_names(mcp)
            assert len(names) == 239 and FEM_TOOLS <= set(names), len(names)
            results["fem_tools"] = len(names)
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            fem = capabilities["fem_runtime"]
            assert fem["stage"] in {"15b", "15c", "15e"} and fem["usable"] is True and set(fem["operations"]) == FEM_TOOLS, fem
            assert "fem" in capabilities["host_toolsets"]["enabled"]
            await check_setup(mcp, results, base)
        # 2. without the opt-in the tools do not exist
        async with ops.mcp_session(ROOT / "src") as host:
            response = await host.call("fem_create_analysis", doc_name="X")
            assert gate_client.rejected_by_schema(response)
        results["success"] = True
    finally:
        gui.kill()
    return results


async def check_setup(mcp, results, base):
    doc = (await mcp.read("create_document", name="FemGate"))["name"]
    other = (await mcp.read("create_document", name="FemForeign"))["name"]
    try:
        box = (await mcp.read("part_box", doc_name=doc, name="Beam", length=1000, width=100, height=100))["name"]
        analysis, _ = await mcp.data("fem_create_analysis", doc_name=doc, name="Cantilever")
        name = analysis["reference"]["object"]
        assert analysis["analysis_type"] == "static" and analysis["warnings"] == [NOTE], analysis
        steel, _ = await mcp.data("fem_set_material", doc_name=doc, analysis_name=name, preset="steel")
        assert (steel["youngs_modulus_mpa"], steel["poisson_ratio"], steel["density_kg_m3"]) == (210000.0, 0.3, 7850.0), steel
        # constraints (selections are requeried: every change invalidates the issued revision)
        clamp, _ = await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=name, kind="fixed",
                                  references=[await pick(mcp, doc, box, "face", normal=[-1, 0, 0])], name="Clamp")
        assert clamp["kind"] == "fixed" and clamp["references"] == [{"object": box, "subelements": ["Face1"]}], clamp
        load, _ = await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=name, kind="force",
                                 references=[await pick(mcp, doc, box, "face", normal=[1, 0, 0])], force_n=1000,
                                 direction=await pick(mcp, doc, box, "edge", geometry_type="line", axis=[0, 0, 1], position=[0, 0, 50]))
        near(load["force_n"], 1000.0)                                       # Quantity with unit: 1000 N, not 1000 mN
        assert [round(c, 6) for c in load["direction_vector"]] == [0.0, 0.0, 1.0], load
        force = load["reference"]["object"]
        # inspect
        inspected, _ = await mcp.data("fem_inspect", doc_name=doc, analysis_name=name)
        assert sorted(item["kind"] for item in inspected["constraints"]) == ["fixed", "force"], inspected
        assert inspected["material"]["youngs_modulus_mpa"] == 210000.0 and inspected["warnings"] == [NOTE], inspected
        empty, _ = await mcp.data("fem_create_analysis", doc_name=doc, name="Empty")
        empty_warnings = (await mcp.data("fem_inspect", doc_name=doc, analysis_name=empty["reference"]["object"]))[0]["warnings"]
        assert len(empty_warnings) == 4, empty_warnings
        # edit: double the force, then reverse; the value is read back in N
        edited, _ = await mcp.data("fem_edit_constraint", doc_name=doc, obj_name=force, force_n=2000)
        near(edited["force_n"], 2000.0)
        # structured contract errors leave the model unchanged
        before = {item["reference"]["object"] for item in (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]}
        stale = await pick(mcp, doc, box, "face", normal=[0, 1, 0])
        await mcp.ok("fem_edit_constraint", doc_name=doc, obj_name=force, reverse=True)   # any change invalidates `stale`
        flat = await pick(mcp, doc, box, "face", normal=[0, 1, 0])
        for tool, arguments, code in [
                ("fem_add_constraint", dict(analysis_name=name, kind="pressure", references=[stale], pressure_mpa=1), "stale_selection"),
                ("fem_add_constraint", dict(analysis_name=name, kind="force", references=[flat]), "invalid_arguments"),
                ("fem_add_constraint", dict(analysis_name=name, kind="fixed"), "invalid_arguments"),
                ("fem_set_material", dict(analysis_name=name, preset="steel", youngs_modulus_mpa=210000), "invalid_arguments"),
                ("fem_set_material", dict(analysis_name=name, youngs_modulus_mpa=210000, poisson_ratio=0.3), "invalid_arguments"),
                ("fem_edit_constraint", dict(obj_name=force), "invalid_arguments"),
                ("fem_edit_constraint", dict(obj_name=force, pressure_mpa=1), "invalid_arguments"),
                ("fem_edit_constraint", dict(obj_name="Missing", force_n=1), "object_not_found")]:
            error = await mcp.failure(tool, doc_name=doc, **arguments)
            assert error["code"] == code, (tool, arguments, error)
        error = await mcp.failure("fem_inspect", doc_name=doc, analysis_name=box)       # not an analysis
        assert error["code"] == "invalid_arguments", error
        error = await mcp.failure("fem_inspect", doc_name="NoSuchDocument", analysis_name=name)
        assert error["code"] == "document_not_found", error
        # a selection from this document cannot be used in another one
        other_analysis = (await mcp.data("fem_create_analysis", doc_name=other, name="Other"))[0]["reference"]["object"]
        error = await mcp.failure("fem_add_constraint", doc_name=other, analysis_name=other_analysis, kind="fixed",
                                  references=[await pick(mcp, doc, box, "face", normal=[-1, 0, 0])])
        assert error["code"] == "invalid_reference", error
        # schema-level rejections are protocol errors
        for arguments in (dict(kind="force", force_n=0, references=[]), dict(kind="spring"),
                          dict(kind="force", force_n="1000 N")):
            assert gate_client.rejected_by_schema(await mcp.call("fem_add_constraint", doc_name=doc, analysis_name=name, **arguments)), arguments
        for arguments in (dict(youngs_modulus_mpa=0.0, poisson_ratio=0.3, density_kg_m3=1.0), dict(youngs_modulus_mpa=1.0, poisson_ratio=0.5, density_kg_m3=1.0),
                          dict(preset="copper")):
            assert gate_client.rejected_by_schema(await mcp.call("fem_set_material", doc_name=doc, analysis_name=name, **arguments)), arguments
        assert before == {item["reference"]["object"] for item in (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]}
        # undo/redo of a constraint
        gravity, _ = await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=name, kind="gravity")
        near(gravity["acceleration_m_s2"], 9.80665, 1e-5)
        await mcp.ok("undo", doc_name=doc)
        kinds = [item["kind"] for item in (await mcp.data("fem_inspect", doc_name=doc, analysis_name=name))[0]["constraints"]]
        assert "gravity" not in kinds, kinds
        await mcp.ok("redo", doc_name=doc)
        kinds = [item["kind"] for item in (await mcp.data("fem_inspect", doc_name=doc, analysis_name=name))[0]["constraints"]]
        assert "gravity" in kinds, kinds
        # delete one constraint through the existing preview/confirm path; the analysis stays
        gravity_name = gravity["reference"]["object"]
        preview, _ = await mcp.data("preview_delete", doc_name=doc, obj_names=[gravity_name])
        assert preview["confirmation"] == [gravity_name], preview
        await mcp.ok("delete_objects", doc_name=doc, obj_names=[gravity_name], confirmed_objects=[gravity_name])
        after, _ = await mcp.data("fem_inspect", doc_name=doc, analysis_name=name)
        assert sorted(item["kind"] for item in after["constraints"]) == ["fixed", "force"], after
        # save, close, reopen: material and constraints survive
        path = str(base / "FemGate.FCStd")
        await mcp.ok("save_document_safe", doc_name=doc, path=path)
        await mcp.ok("close_document_safe", doc_name=doc, discard_changes=True)
        reopened = (await mcp.read("open_document", path=path))["name"]
        again, _ = await mcp.data("fem_inspect", doc_name=reopened, analysis_name=name)
        assert again["material"]["density_kg_m3"] == 7850.0, again
        reloaded_force = [item for item in again["constraints"] if item["kind"] == "force"][0]
        near(reloaded_force["force_n"], 2000.0)
        assert reloaded_force["reversed"] is True, reloaded_force
        doc = reopened
        results["setup"] = {"constraints": len(again["constraints"]), "force_n": reloaded_force["force_n"]}
    finally:
        for name in (doc, other):
            await mcp.call("close_document_safe", doc_name=name, discard_changes=True)


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage15b-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
