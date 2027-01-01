"""Gate for DXF drawing export, view centre lines, the drawing checks of lint_document, glTF export and part-library insert,
USD export and Rhino .3dm exchange.

Optional environment for the USD/Rhino checks:
  USD_PYTHON               interpreter of a separate venv with usd-core; validates the written .usda independently
  FREECAD_TEST_RHINO_LIBS  folder with rhino3dm for the FreeCAD under test (pip install --target); without it only
                           the "library missing" error of the .3dm export is checked

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_drawing_exchange.py [--port 9989]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9989


async def checks(mcp, base):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    async def codes(doc):
        return {item["code"] for item in (await call("lint_document", doc_name=doc))["findings"]}

    library = (await mcp.read("create_document", name="Library"))["name"]
    pin = (await call("part_cylinder", doc_name=library, radius=5, height=30, name="Pin"))["name"]
    await call("save_document_safe", doc_name=library, path=str(base / "library.FCStd"))

    doc = (await mcp.read("create_document", name="Drawing"))["name"]
    await call("exchange_import", doc_name=doc, path=str(base / "library.FCStd"), format="fcstd", position=[50, 0, 0],
               rotation=[0, 0, 90])
    names = [item["name"] for item in (await mcp.read("list_objects_page", doc_name=doc))["objects"]]
    assert names == [pin], names
    moved = await call("measure", doc_name=doc, obj_name=pin)
    assert abs(moved["center_of_mass"]["x"] - 50) < 1e-6, moved

    glb = base / "model.glb"
    await call("exchange_export", doc_name=doc, obj_names=[pin], path=str(glb), options={"format": "glb"})
    assert glb.read_bytes()[:4] == b"glTF"

    template = (await call("techdraw_list_templates"))["templates"][0]
    template = template.get("path") if isinstance(template, dict) else template
    page = (await call("techdraw_create_page", doc_name=doc, template=template))["name"]
    view = (await call("techdraw_create_view", doc_name=doc, page_name=page, source_names=[pin], direction=[0, 0, 1],
                       x=150, y=100))["name"]
    assert "drawing_without_dimensions" in await codes(doc)
    await call("techdraw_set_layout", doc_name=doc, page_name=page, view_name=view, center_lines=["horizontal", "vertical"])
    await call("techdraw_set_layout", doc_name=doc, page_name=page, view_name=view, x=2, y=100)
    assert "view_off_sheet" in await codes(doc)
    await call("techdraw_set_layout", doc_name=doc, page_name=page, view_name=view, x=150, y=100)
    assert "view_off_sheet" not in await codes(doc)

    edges = (await call("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=view))["edges"]
    circle = next(edge for edge in edges if "radius" in json.dumps(edge).lower() or "circle" in json.dumps(edge).lower())
    await call("techdraw_create_dimension", doc_name=doc, page_name=page, kind="diameter", selections=[circle["selection"]],
               x=200, y=130)
    left = await codes(doc)
    assert not left & {"drawing_without_dimensions", "circle_without_dimension", "drawing_problem"}, left

    dxf = base / "page.dxf"
    await call("techdraw_export_page", doc_name=doc, page_name=page, path=str(dxf), format="dxf")
    assert b"ENTITIES" in dxf.read_bytes()


# Runs under USD_PYTHON (usd-core): world-space box and signed volume of every mesh, plus stage metadata.
USD_PROBE = r"""
import json, sys
from pxr import Gf, Usd, UsdGeom
stage = Usd.Stage.Open(sys.argv[1])
cache = UsdGeom.XformCache()
meshes = {}
for prim in stage.Traverse():
    if not prim.IsA(UsdGeom.Mesh):
        continue
    mesh = UsdGeom.Mesh(prim)
    matrix = cache.GetLocalToWorldTransform(prim)
    points = [matrix.Transform(Gf.Vec3d(*point)) for point in mesh.GetPointsAttr().Get()]
    indices = mesh.GetFaceVertexIndicesAttr().Get()
    counts = mesh.GetFaceVertexCountsAttr().Get()
    assert set(counts) == {3} and len(indices) == 3 * len(counts) and max(indices) < len(points)
    assert mesh.GetSubdivisionSchemeAttr().Get() == "none"
    volume = sum(Gf.Dot(points[indices[i]], Gf.Cross(points[indices[i + 1]], points[indices[i + 2]]))
                 for i in range(0, len(indices), 3)) / 6
    color = mesh.GetDisplayColorAttr().Get()
    meshes[str(prim.GetPath())] = {"min": [min(p[a] for p in points) for a in range(3)],
                                   "max": [max(p[a] for p in points) for a in range(3)], "volume": volume,
                                   "color": list(color[0]) if color else None,
                                   "name": prim.GetCustomDataByKey("freecadName")}
print(json.dumps({"mpu": UsdGeom.GetStageMetersPerUnit(stage), "up": UsdGeom.GetStageUpAxis(stage),
                  "default": str(stage.GetDefaultPrim().GetPath()), "meshes": meshes}))
"""


def usd_probe(path):
    done = subprocess.run([os.environ["USD_PYTHON"], "-I", "-c", USD_PROBE, str(path)], capture_output=True, text=True,
                          timeout=120, check=True)
    assert "Warning" not in done.stderr and "Error" not in done.stderr, done.stderr
    return json.loads(done.stdout)


# world boxes of the three assembly components (assembly lifted by z=5)
EXPECTED = [([80, 0, 5], [100, 10, 35], 6000.0), ([0, 50, 5], [10, 70, 35], 6000.0), ([35, -5, 55], [45, 5, 65], 785.4)]  # the pin keeps its source offset x=40


def assert_expected(boxes):
    assert len(boxes) == len(EXPECTED), boxes
    for low, high, volume in EXPECTED:
        found = [box for box in boxes if all(abs(a - b) < 0.05 for a, b in zip(box["min"] + box["max"], low + high))]
        assert len(found) == 1, (low, high, boxes)
        assert abs(found[0]["volume"] - volume) < volume * 0.01, found  # positive: triangles face outwards


async def scene_checks(mcp, base):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Scene"))["name"]
    box = (await call("part_box", doc_name=doc, length=10, width=20, height=30, name="Box"))["name"]
    pin = (await call("part_cylinder", doc_name=doc, radius=5, height=10, x=40, name="Pin"))["name"]
    await call("set_color", doc_name=doc, obj_name=box, r=1.0, g=0.0, b=0.0)
    assembly = (await mcp.data("assembly_create", doc_name=doc, name="Gr\u00fcn Asm"))[0]["reference"]["object"]
    for source, name, position, rotation in ((box, "Turned", [100, 0, 0], [0, 0, 90]), (box, "Second", [0, 50, 0], [0, 0, 0]),
                                             (pin, "Top", [0, 0, 50], [0, 0, 0])):
        await call("assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc,
                   source_object=source, name=name, position=position, rotation=rotation)
    await call("set_placement", doc_name=doc, obj_name=assembly, z=5)

    usd = base / "assembly.usda"
    result, _ = await mcp.data("exchange_export", doc_name=doc, obj_names=[assembly], path=str(usd), options={"format": "usd"})
    assert result["format"] == "usd" and result["bytes"] == usd.stat().st_size, result
    text = usd.read_text(encoding="utf-8")
    assert text.startswith("#usda 1.0") and "metersPerUnit = 0.001" in text and 'upAxis = "Z"' in text
    assert text.count('def Mesh "') == 3 and 'string freecadName = "Turned"' in text, text[:2000]
    failed = await mcp.failure("exchange_export", doc_name=doc, obj_names=[assembly], path=str(usd), options={"format": "usd"})
    assert failed["code"] == "file_exists", failed
    failed = await mcp.failure("exchange_import", doc_name=doc, path=str(usd), format="3dm")
    assert failed["code"] == "invalid_arguments", failed

    # the same scene as a STEP round trip: App::Part containers instead of assembly links
    step = base / "assembly.step"
    await call("exchange_export", doc_name=doc, obj_names=[assembly], path=str(step),
               options={"format": "step", "step_schema": "AP214"})
    parts = (await mcp.read("create_document", name="Parts"))["name"]
    await call("exchange_import", doc_name=parts, path=str(step), format="step")
    listed = (await mcp.read("list_objects_page", doc_name=parts))["objects"]
    root = next(item["name"] for item in listed if item["type"] == "App::Part")
    again = base / "parts.usd"
    await call("exchange_export", doc_name=parts, obj_names=[root], path=str(again), options={"format": "usd"})
    assert again.read_text(encoding="utf-8").count('def Mesh "') == 3

    # a link to a container keeps the hierarchy; FreeCAD's own STL of the same link is the reference for its position
    await call("set_placement", doc_name=parts, obj_name=root, x=7, rz=90)
    link = (await call("create_link", doc_name=parts, name="Linked", source_document=parts, source_object=root))
    link = link.get("name") or link["reference"]["object"]
    await call("set_placement", doc_name=parts, obj_name=link, x=20, z=100, rx=90)
    linked, stl = base / "linked.usda", base / "linked.stl"
    await call("exchange_export", doc_name=parts, obj_names=[link], path=str(linked), options={"format": "usd"})
    await call("exchange_export", doc_name=parts, obj_names=[link], path=str(stl), options={"format": "stl", "encoding": "ascii"})

    if os.environ.get("USD_PYTHON"):
        vertices = [[float(v) for v in line.split()[1:4]] for line in stl.read_text().splitlines() if line.split()[:1] == ["vertex"]]
        meshes = list(usd_probe(linked)["meshes"].values())
        assert len(meshes) == 3 and all(mesh["volume"] > 0 for mesh in meshes), meshes
        for axis in range(3):
            assert abs(min(mesh["min"][axis] for mesh in meshes) - min(v[axis] for v in vertices)) < 0.05, (axis, meshes)
            assert abs(max(mesh["max"][axis] for mesh in meshes) - max(v[axis] for v in vertices)) < 0.05, (axis, meshes)
        for path in (usd, again):
            stage = usd_probe(path)
            assert abs(stage["mpu"] - 0.001) < 1e-12 and stage["up"] == "Z" and stage["default"] != "/", stage
            assert_expected(list(stage["meshes"].values()))
        meshes = usd_probe(usd)["meshes"]
        turned = next(value for value in meshes.values() if value["name"] == "Turned")
        assert turned["color"] == [1.0, 0.0, 0.0], turned
        assert all("/Gr_n_Asm/" in key for key in meshes), list(meshes)

    rhino = base / "assembly.3dm"
    if not os.environ.get("FREECAD_TEST_RHINO_LIBS"):
        failed = await mcp.failure("exchange_export", doc_name=doc, obj_names=[assembly], path=str(rhino),
                                   options={"format": "3dm"})
        assert failed["code"] == "unsupported_feature" and "rhino3dm" in failed["message"], failed
        assert "FREECAD_MCP_PYLIBS" in failed["message"], failed
        assert not rhino.exists()
        return
    result, _ = await mcp.data("exchange_export", doc_name=doc, obj_names=[assembly], path=str(rhino), options={"format": "3dm"})
    assert rhino.read_bytes().startswith(b"3D Geometry File Format") and "Mesh-only" in json.dumps(_), (result, _)
    target = (await mcp.read("create_document", name="Rhino"))["name"]
    imported = await call("exchange_import", doc_name=target, path=str(rhino), format="3dm")
    boxes = []
    for item in imported["objects"]:
        checked = await call("mesh_inspect", doc_name=target, obj_name=item["reference"]["object"])
        boxes.append({"min": checked["bbox_mm"]["min"], "max": checked["bbox_mm"]["max"], "volume": checked["volume_mm3"]})
    assert_expected(boxes)
    assert sorted(item["label"][:3] for item in imported["objects"]) == ["Box", "Box", "Pin"], imported


async def run(base):
    gui = ops.Gui("drawex", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    if os.environ.get("FREECAD_TEST_RHINO_LIBS"):
        os.environ["FREECAD_MCP_PYLIBS"] = os.environ["FREECAD_TEST_RHINO_LIBS"]
    else:
        os.environ.pop("FREECAD_MCP_PYLIBS", None)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp, base)
            await scene_checks(mcp, base)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-drawex-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
