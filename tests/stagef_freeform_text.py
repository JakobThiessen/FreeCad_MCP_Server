"""Gate for part_shapestring on freeform faces (B-spline, sphere, cone): raise, engrave, regenerate, refusals.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_freeform_text.py [--port 9943]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
import json
import math
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import stage12c_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9943


def dome_points(rise, size=80.0, count=6):
    step = size / (count - 1)
    return [[[step * i, step * j, rise * math.sin(math.pi * i / (count - 1)) * math.sin(math.pi * j / (count - 1))]
             for j in range(count)] for i in range(count)]


async def checks(mcp, directory):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Freeform"))["name"]

    async def names():
        found = await mcp.read("list_objects_page", doc_name=doc, offset=0, limit=100)
        return sorted(item["name"] for item in found["objects"])

    async def volume(name):
        data = await mcp.read("get_mass_properties", doc_name=doc, obj_names=[name])
        return data["objects"][0]["volume_mm3"]

    async def valid(name):
        report = await mcp.read("part_validate", doc_name=doc, obj_name=name)
        assert report["quality"]["valid"] is True, report

    async def curved(name, kind=None, up=False):
        listed = await mcp.read("list_subelements", doc_name=doc, obj_name=name, kind="face")
        faces = [item for item in listed["items"] if item["geometry_type"] != "plane"]
        if kind:
            faces = [item for item in faces if kind in item["geometry_type"].lower()]
        assert faces, listed["items"]
        if up:  # the upper of the two freeform faces of a thickened surface
            return max(faces, key=lambda item: item["bbox"]["max"][2])["selection"]
        return max(faces, key=lambda item: item["area"])["selection"]

    async def text(value, face, depth, height=6, **arguments):
        return await call("part_shapestring", doc_name=doc, text=value, height=height, face_selection=face, depth=depth,
                          **arguments)

    async def refused(message, face, value="O", height=6, depth=1.0, **arguments):
        before = await names()
        answer = await mcp.call("part_shapestring", doc_name=doc, text=value, height=height, face_selection=face,
                                depth=depth, **arguments)
        assert answer.is_error and message in str(answer.content), (message, answer.content)
        assert await names() == before, ("a refused call must leave nothing", arguments)

    # --- B-spline solid: raised and engraved ---------------------------------------------------------------------
    for name, depth in (("Raised", 0.8), ("Engraved", -0.8)):
        dome = (await call("part_surface", doc_name=doc, kind="points", points=dome_points(12), thickness=-8,
                           name=name))["name"]
        made = await text("Ab", await curved(dome, up=True), depth)
        assert made["num_solids"] == 1 and made["base"] == dome, made
        # volumes of B-spline solids are only good to a few 1e-4 (checked exactly on the sphere below)
        assert abs(made["volume_change"] - made["area"] * depth) < 1e-3 * await volume(dome), made
        await valid(made["name"])

    # --- changed afterwards ---------------------------------------------------------------------------------------
    again = await call("part_regenerate", doc_name=doc, obj_name=made["name"],
                       changes={"text": "HI", "depth": -1.2, "offset": [12, -8], "angle": 25})
    assert again["name"] == made["name"] and again["num_solids"] == 1, again
    await valid(again["name"])

    # --- sphere and cone ------------------------------------------------------------------------------------------
    ball = (await call("part_sphere", doc_name=doc, radius=30, x=150, name="Ball"))["name"]
    made = await text("O", await curved(ball), 1.0)  # constant height: flat area x depth, a little more on the slope
    assert made["num_solids"] == 1 and 0.9 < made["volume_change"] / made["area"] < 1.2, made
    await valid(made["name"])
    cone = (await call("part_cone", doc_name=doc, radius1=25, radius2=15, height=40, x=230, name="Cone"))["name"]
    made = await text("OK", await curved(cone, "cone"), -0.6)
    assert made["num_solids"] == 1 and made["volume_change"] < 0, made
    await valid(made["name"])

    # --- refusals -------------------------------------------------------------------------------------------------
    face = await curved(dome, up=True)
    await refused("does not fit", face, value="WWWWWWWWWWWWWW", height=10)
    await refused("does not fit", face, offset=[40, 0])
    await refused("not on the face", face, offset=[300, 0])
    await refused("freeform", face, editable=True)
    small = (await call("part_sphere", doc_name=doc, radius=6, x=300, name="Small"))["name"]
    await refused("too strongly curved", await curved(small), value="OOO")
    before = await volume(again["name"])
    answer = await mcp.call("part_regenerate", doc_name=doc, obj_name=again["name"],
                            changes={"text": "WWWWWWWWWWWWWWWWWWWW", "height": 10})
    assert answer.is_error and await volume(again["name"]) == before, answer.content

    # --- saved and opened again it can still be regenerated -------------------------------------------------------
    path = str(directory / "freeform.FCStd")
    await call("save_document", doc_name=doc, path=path)
    await call("close_document", doc_name=doc)
    doc = (await mcp.read("open_document", path=path))["name"]
    later = await call("part_regenerate", doc_name=doc, obj_name=again["name"], changes={"text": "OK"})
    assert later["num_solids"] == 1 and later["name"] == again["name"], later
    picture = await mcp.call("capture_view", doc_name=doc, objects=[again["name"]], width=800, height=600)
    assert not picture.is_error, picture.content


async def run(base):
    gui = ops.Gui("freeform-text", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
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
    with tempfile.TemporaryDirectory(prefix="freecad-freeform-text-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
