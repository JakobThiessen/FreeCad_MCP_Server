"""Gate for DXF drawing export, view centre lines, the drawing checks of lint_document, glTF export and part-library insert.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_drawing_exchange.py [--port 9989]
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

import stage12c_operations as ops  # noqa: E402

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


async def run(base):
    gui = ops.Gui("drawex", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp, base)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-drawex-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
