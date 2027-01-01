"""Gate for gaps found by walking through the BIM, FEM and import-repair skills: layered walls under a space, IFC export
and import of non-convex faces and face-only elements, stale FEM results after shape edits, sewing imported open shells.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_modeling_gaps.py [--port 9986]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9986
CORNERS = [[0, 0, 0], [6000, 0, 0], [6000, 4000, 0], [0, 4000, 0]]
GABLE = [{"angle": 35, "run": 2100}, {"angle": 90}, {"angle": 35, "run": 2100}, {"angle": 90}]
LAYERS = [{"name": "Plaster", "thickness": 20}, {"name": "Brick", "thickness": 180}]


async def document(mcp, name):
    return (await mcp.read("create_document", name=name))["name"]


async def created(mcp, tool, **arguments):
    data = (await mcp.data(tool, **arguments))[0]
    return data.get("name") or data["reference"]["object"]


async def bim(mcp, base):
    for changed in range(4):
        doc = await document(mcp, f"Layers{changed}")
        walls = [await created(mcp, "bim_create_wall", doc_name=doc, name=f"W{i}", spec={
            "base": {"kind": "points", "points": [CORNERS[i], CORNERS[(i + 1) % 4]]},
            "width": 200, "height": 2800, "align": "Center"}) for i in range(4)]
        space = await created(mcp, "bim_create_space", doc_name=doc, walls=walls)

        async def area():
            assert (await mcp.data("recompute_document", doc_name=doc))[0] is not None
            data = (await mcp.data("bim_inspect", doc_name=doc, obj_name=space))[0]
            return data["area_m2"]

        await mcp.data("bim_set_material", doc_name=doc, obj_name=walls[changed], layers=LAYERS)
        assert abs(await area() - 22.04) < 1e-6, (changed, await area())
        await mcp.data("bim_create_opening", doc_name=doc, host=walls[changed], preset="Simple door",
                       width=900, height=2100, offset=1000, sill=0)
        assert abs(await area() - 22.04) < 1e-6, ("opening", changed, await area())
    await mcp.data("bim_set_material", doc_name=doc, obj_name=walls[0])
    assert abs(await area() - 22.04) < 1e-6, "material removed"

    # non-convex faces (chevron ends of a gable roof) and elements without a solid after import
    doc = await document(mcp, "House")
    project = await created(mcp, "bim_create_structure", doc_name=doc, kind="project", name="Project")
    site = await created(mcp, "bim_create_structure", doc_name=doc, kind="site", name="Site", parent=project)
    building = await created(mcp, "bim_create_structure", doc_name=doc, kind="building", name="Building", parent=site)
    level = await created(mcp, "bim_create_structure", doc_name=doc, kind="level", name="Level", parent=building,
                          elevation=0, height=2800)
    walls = [await created(mcp, "bim_create_wall", doc_name=doc, name=f"W{i}", spec={
        "base": {"kind": "points", "points": [CORNERS[i], CORNERS[(i + 1) % 4]]},
        "width": 200, "height": 2800, "align": "Center", "level": level}) for i in range(4)]
    await mcp.data("bim_create_opening", doc_name=doc, host=walls[0], preset="Simple door",
                   width=900, height=2100, offset=1000, sill=0)
    await mcp.data("bim_create_opening", doc_name=doc, host=walls[2], preset="Fixed",
                   width=1200, height=1200, offset=2000, sill=900)
    await mcp.data("bim_create_stairs", doc_name=doc, length=2500, width=900, height=2800, steps=15, level=level,
                   position=[500, 3000, 0])
    for overhang in (0, 300):
        wire = await created(mcp, "draft_create_element", doc_name=doc,
                             spec={"kind": "wire", "points": [[x, y, 2800] for x, y, _ in CORNERS], "closed": True})
        roof = await created(mcp, "bim_create_roof", doc_name=doc, base=wire, thickness=200, edges=GABLE,
                             overhang=overhang)
        out = (await mcp.data("bim_export_ifc", doc_name=doc, objects=[roof],
                              path=str(base / f"roof{overhang}.ifc")))[0]
        assert out["verified"] and out["comparison"][0]["deviation"] < 1e-6, out
        await mcp.data("delete_object", doc_name=doc, obj_name=roof)
    out = (await mcp.data("bim_export_ifc", doc_name=doc, objects=[project], path=str(base / "house.ifc")))[0]
    assert out["verified"], out
    for separate in (False, True):
        target = await document(mcp, f"HouseImport{int(separate)}")
        read = (await mcp.data("bim_import_ifc", doc_name=target, path=str(base / "house.ifc"),
                               separate_elements=separate))[0]
        assert read["verified"] and read["deviation"] < 1e-6, read
    return {"space_cases": 9, "house_volume_mm3": out["total_volume_mm3"]}


async def fem(mcp):
    doc = await document(mcp, "Beam")
    await mcp.data("part_box", doc_name=doc, length=100, width=10, height=10, name="Beam")
    analysis = await created(mcp, "fem_create_analysis", doc_name=doc, analysis_type="static")
    await mcp.data("fem_set_material", doc_name=doc, analysis_name=analysis, preset="steel")

    async def face(normal):
        return (await mcp.data("select_subelement", doc_name=doc, obj_name="Beam", kind="face",
                               filters={"normal": normal}))[0]["selection"]

    await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=analysis, kind="fixed",
                   references=[await face([-1, 0, 0])])
    await mcp.data("fem_add_constraint", doc_name=doc, analysis_name=analysis, kind="force",
                   references=[await face([1, 0, 0])], force_n=100, direction=await face([0, 0, -1]))

    async def mesh():
        await mcp.data("fem_create_mesh", doc_name=doc, analysis_name=analysis, shape_name="Beam", max_element_size_mm=5)

    async def solve():
        job = (await mcp.data("fem_solve", doc_name=doc, analysis_name=analysis))[0]["job_id"]
        for _ in range(120):
            state = (await mcp.data("fem_solve_status", doc_name=doc, job_id=job))[0]
            if state["status"] != "running":
                break
            await asyncio.sleep(1)
        assert state["status"] == "succeeded", state
        return await stale()

    async def stale():
        return (await mcp.data("fem_get_results", doc_name=doc, analysis_name=analysis))[0]["stale"]

    async def codes():
        return json.dumps((await mcp.data("fem_check", doc_name=doc, analysis_name=analysis))[0])

    await mesh()
    assert await solve() is False and "mesh_outdated" not in await codes()
    await mcp.data("set_properties", doc_name=doc, obj_name="Beam", values={"Height": {"value": 8, "unit": "mm"}})
    assert await stale() is True and "mesh_outdated" in await codes(), "size edit not detected"
    await mesh()
    assert await stale() is True, "a new mesh makes the old result stale"
    assert "mesh_outdated" not in await codes()
    await mcp.data("set_properties", doc_name=doc, obj_name="Beam", values={"Height": {"value": 10, "unit": "mm"}})
    await mesh()
    assert await solve() is False
    await mcp.data("move_object", doc_name=doc, obj_name="Beam", dx=0, dy=50, dz=0)
    assert await stale() is True, "moving the part was not detected"
    return {"stale": "ok"}


async def sewing(mcp, base):
    source = await document(mcp, "OpenSource")
    x, y, z = 40, 30, 10
    quads = [[(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0)], [(0, 0, 0), (x, 0, 0), (x, 0, z), (0, 0, z)],
             [(x, 0, 0), (x, y, 0), (x, y, z), (x, 0, z)], [(x, y, 0), (0, y, 0), (0, y, z), (x, y, z)],
             [(0, y, 0), (0, 0, 0), (0, 0, z), (0, y, z)], [(0, 0, z), (x, 0, z), (x, y, z), (0, y, z)]]

    async def face(doc, index):
        wire = await created(mcp, "draft_create_element", doc_name=doc,
                             spec={"kind": "wire", "points": [list(p) for p in quads[index]], "closed": True})
        return await created(mcp, "part_face", doc_name=doc, outer_wire_name=wire, name=f"F{index}")

    opened = await created(mcp, "part_sew", doc_name=source, face_names=[await face(source, i) for i in range(5)])
    for fmt, options in (("step", {"format": "step", "step_schema": "AP214"}), ("iges", {"format": "iges"})):
        path = base / f"open.{fmt}"
        await mcp.data("exchange_export", doc_name=source, obj_names=[opened], path=str(path), options=options)
        doc = await document(mcp, f"Open_{fmt}")
        read = (await mcp.data("exchange_import", doc_name=doc, path=str(path), format=fmt))[0]
        imported = read["objects"][0].get("name") or read["references"][0]["object"]
        closed = (await mcp.data("part_sew", doc_name=doc, face_names=[imported, await face(doc, 5)]))[0]
        assert closed["num_solids"] == 1 and abs((await mcp.read("get_mass_properties", doc_name=doc, obj_names=[closed["name"]]))
                                                 ["objects"][0]["volume_mm3"] - x * y * z) < 1e-3, (fmt, closed)
    await mcp.data("part_box", doc_name=doc, length=5, width=5, height=5, name="Solid")
    error = await mcp.failure("part_sew", doc_name=doc, face_names=["Solid"])
    assert "compound of faces" in json.dumps(error), error
    return {"sewn": ["step", "iges"]}


async def run(base):
    gui = ops.Gui("gaps", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,fem,bim") as mcp:
            await mcp.ok("connect", port=PORT)
            return {"ok": True, "bim": await bim(mcp, base), "fem": await fem(mcp), "sew": await sewing(mcp, base)}
    finally:
        gui.kill()


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-gaps-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
