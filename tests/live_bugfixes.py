"""Gate for gaps found by walking through the workflow skills: long motion checks, exact bounding boxes, the colour of a
Body after a later feature, deleting single PartDesign features, expressions on a switched-off attachment, cuts that miss
the solid and joint limits.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_bugfixes.py [--port 9985]
Other runtime: set FREECAD_TEST_EXE. Isolated FreeCAD GUI, raw Python off.
"""
import asyncio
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

import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9985
RED = [1.0, 0.0, 0.0]


def name_of(data):
    return data.get("name") or data["reference"]["object"]


async def created(mcp, tool, **arguments):
    return name_of((await mcp.data(tool, **arguments))[0])


async def document(mcp, name):
    return (await mcp.read("create_document", name=name))["name"]


async def body(mcp, doc, name="Body"):
    return await created(mcp, "partdesign_body", doc_name=doc, name=name)


async def rectangle(mcp, doc, owner, name, x, y, width, height, z=0.0):
    sketch = await created(mcp, "create_sketch", doc_name=doc, body_name=owner, name=name, offset=z)
    await mcp.data("sketch_add_rectangle", doc_name=doc, sketch_name=sketch, x1=x, y1=y, x2=x + width, y2=y + height)
    return sketch


async def volume(mcp, doc, obj):
    return (await mcp.data("get_mass_properties", doc_name=doc, obj_names=[obj]))[0]["objects"][0]["volume_mm3"]


async def colour(mcp, doc, obj):
    return (await mcp.data("get_view_state", doc_name=doc, obj_names=[obj]))[0]["objects"][0]["color"][:3]


async def bounds(mcp, base):
    doc = await document(mcp, "Bounds")
    disc = await body(mcp, doc)
    await mcp.data("partdesign_primitive", doc_name=doc, body_name=disc, kind="cylinder", radius=40, height=8)
    hub = await created(mcp, "create_sketch", doc_name=doc, body_name=disc, name="Hub", offset=8)
    await mcp.data("sketch_add_circle", doc_name=doc, sketch_name=hub, cx=0, cy=0, radius=20)
    await mcp.data("partdesign_pad", doc_name=doc, sketch_name=hub, length=12)
    await mcp.ok("capture_view", doc_name=doc)  # the display triangulation that falsified shape.BoundBox
    box = (await mcp.data("get_mass_properties", doc_name=doc, obj_names=[disc]))[0]["objects"][0]["bounding_box_mm"]
    size = [high - low for low, high in zip(box["min"], box["max"])]
    assert all(abs(value - wanted) < 1e-6 for value, wanted in zip(size, [80, 80, 20])), box
    batch = await mcp.read("execute_batch", steps=[
        {"id": "p", "operation": "part_box", "doc_name": doc, "arguments": {"length": 5, "width": 5, "height": 5, "x": 100}}],
        expect=[{"object": disc, "size_mm": [80, 80, 20]}])
    assert batch["status"] == "succeeded", batch
    return size


async def colours(mcp, base):
    doc = await document(mcp, "Colours")
    part = await body(mcp, doc)
    await mcp.data("partdesign_primitive", doc_name=doc, body_name=part, kind="box", length=20, width=20, height=10)
    await mcp.ok("set_color", doc_name=doc, obj_name=part, r=1.0, g=0.0, b=0.0)
    sketch = await rectangle(mcp, doc, part, "S", 5, 5, 5, 5, z=10)
    pad = await created(mcp, "partdesign_pad", doc_name=doc, sketch_name=sketch, length=5)
    assert await colour(mcp, doc, pad) == RED and await colour(mcp, doc, part) == RED, await colour(mcp, doc, pad)
    second = await rectangle(mcp, doc, part, "T", 12, 12, 5, 5, z=10)
    batch = await mcp.read("execute_batch", steps=[
        {"id": "p", "operation": "partdesign_pad", "doc_name": doc,
         "arguments": {"sketch_name": second, "length": 3, "name": "Second"}}])
    assert batch["status"] == "succeeded", batch
    assert await colour(mcp, doc, "Second") == RED, "batch feature is grey"
    return {"colour_kept": True}


async def features(mcp, base):
    doc = await document(mcp, "Features")
    part = await body(mcp, doc)
    plate = await created(mcp, "partdesign_primitive", doc_name=doc, body_name=part, kind="box", length=60, width=40, height=10)
    sketch = await rectangle(mcp, doc, part, "BossSketch", 5, 5, 10, 10, z=10)
    boss = await created(mcp, "partdesign_pad", doc_name=doc, sketch_name=sketch, length=6, name="Boss")
    hole = await rectangle(mcp, doc, part, "HoleSketch", 40, 20, 8, 8, z=10)
    cut = await created(mcp, "partdesign_pocket", doc_name=doc, sketch_name=hole, through_all=True, name="Cut")
    before = await volume(mcp, doc, part)

    preview = (await mcp.data("preview_delete", doc_name=doc, obj_names=[boss], features_only=True))[0]
    assert preview["can_delete"] and preview["confirmation"] == [boss] and preview["kept_profiles"] == [sketch], preview
    done = (await mcp.data("delete_objects", doc_name=doc, obj_names=[boss], confirmed_objects=[boss], features_only=True))[0]
    assert done["tips"][part] == cut, done
    after = await volume(mcp, doc, part)
    assert abs(before - after - 600) < 1e-6, (before, after)
    await mcp.ok("undo", doc_name=doc)
    assert abs(await volume(mcp, doc, part) - before) < 1e-6
    await mcp.ok("redo", doc_name=doc)
    assert abs(await volume(mcp, doc, part) - after) < 1e-6
    await mcp.ok("undo", doc_name=doc)

    # the tip goes back to the feature before
    await mcp.data("delete_objects", doc_name=doc, obj_names=[cut], confirmed_objects=[cut], features_only=True)
    assert abs(await volume(mcp, doc, part) - (60 * 40 * 10 + 600)) < 1e-6
    await mcp.ok("undo", doc_name=doc)

    # a cut would become the first feature: refused, nothing changed
    refused = await mcp.failure("delete_objects", doc_name=doc, obj_names=[plate, boss], confirmed_objects=[plate, boss],
                                features_only=True)
    assert abs(await volume(mcp, doc, part) - before) < 1e-6, refused

    # something that uses the faces of a feature blocks it
    edges = (await mcp.data("list_subelements", doc_name=doc, obj_name=cut, kind="edge",
                            filters={"length": {"min": 5.9, "max": 6.1}}))[0]["items"]
    fillet = await created(mcp, "partdesign_fillet", doc_name=doc, base_name=cut, radius=1,
                           edges=[edges[0]["selection"]])
    blocked = (await mcp.data("preview_delete", doc_name=doc, obj_names=[cut], features_only=True))[0]
    assert not blocked["can_delete"] and blocked["blockers"][0]["object"] == fillet, blocked
    error = await mcp.failure("delete_objects", doc_name=doc, obj_names=[cut], confirmed_objects=[cut], features_only=True)
    assert error["code"] == "dependency_conflict", error
    both = (await mcp.data("delete_objects", doc_name=doc, obj_names=[cut, fillet], confirmed_objects=[cut, fillet],
                           features_only=True))[0]
    assert both["tips"][part] == boss, both
    assert (await mcp.failure("preview_delete", doc_name=doc, obj_names=[sketch], features_only=True))["code"] == "invalid_arguments"

    # an attachment that is switched off takes no expression
    error = await mcp.failure("set_expression", doc_name=doc, obj_name=sketch, property_name="AttachmentOffset.Base.z",
                              expression="3 mm")
    assert "Placement.Base" in json.dumps(error), error
    await mcp.data("set_expression", doc_name=doc, obj_name=sketch, property_name="Placement.Base.z", expression="10 mm")

    # cuts that miss the solid say so
    async def warned(tool, **arguments):
        response = await mcp.ok(tool, **arguments)
        text = json.dumps(response.structured_content or [item.text for item in response.content if item.type == "text"])
        assert "no effect on the solid" in text, (tool, text)
        await mcp.ok("undo", doc_name=doc)

    missed = await rectangle(mcp, doc, part, "Missed", 20, 20, 5, 5, z=10)
    for arguments in ({"reversed": True, "length": 4}, {"reversed": True, "through_all": True}):
        await warned("partdesign_pocket", doc_name=doc, sketch_name=missed, **arguments)
    outside = await rectangle(mcp, doc, part, "Outside", 100, 100, 5, 5)
    await warned("partdesign_groove", doc_name=doc, sketch_name=outside, axis="V")
    return {"deleted": 4, "refused": ["first feature", "blocker", "deactivated attachment"], "warned": ["missed cut"]}


async def box(mcp, doc, name, length, width, height):
    return await created(mcp, "part_box", doc_name=doc, length=length, width=width, height=height, name=name)


async def joints(mcp, base):
    doc = await document(mcp, "Limits")
    plate, arm = await box(mcp, doc, "Plate", 40, 40, 5), await box(mcp, doc, "Arm", 30, 10, 5)
    assembly = await created(mcp, "assembly_create", doc_name=doc)

    async def component(source, name):
        return await created(mcp, "assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc,
                             source_object=source, name=name)

    fixed, moving = await component(plate, "Fixed"), await component(arm, "Moving")
    await mcp.data("assembly_set_grounded", doc_name=doc, assembly_name=assembly, component_name=fixed)
    hinge = await created(mcp, "assembly_create_joint", doc_name=doc, assembly_name=assembly, joint_type="revolute",
                          component1=fixed, subelement1="Face6", component2=moving, subelement2="Face5",
                          angle_min=-10, angle_max=100, name="Hinge")

    async def inspect():
        data = (await mcp.data("assembly_inspect", doc_name=doc, assembly_name=assembly))[0]
        return (next(item for item in data["joints"] if item["name"] == hinge),
                next(item["placement"] for item in data["components"] if item["name"] == moving))

    joint, start = await inspect()
    assert abs(joint["position"]["angle_deg"]) < 1e-6 and not joint["limits_exceeded"], joint
    motion = {"drives": [{"component": moving, "rotate": {"axis": [0, 0, 1], "center": [20, 20, 5], "angle": 150}}],
              "steps": 15}
    swept = (await mcp.data("assembly_check_collisions", doc_name=doc, assembly_name=assembly, motion=motion))[0]["motion"]
    values = [item["joints"][0]["value"] for item in swept["limit_violations"]]
    assert not swept["within_limits"] and swept["complete"] and swept["steps_checked"] == 16, swept
    assert values, swept
    sense = 1 if values[0] > 0 else -1  # which way a turn about +Z counts for this joint

    async def pose(angle):
        """The arm turned by angle about the hinge axis, as a set pose (position of its corner after the turn)."""
        turn = math.radians(angle)
        dx, dy = start["position"][0] - 20, start["position"][1] - 20
        position = [20 + dx * math.cos(turn) - dy * math.sin(turn), 20 + dx * math.sin(turn) + dy * math.cos(turn),
                    start["position"][2]]
        return {"doc_name": doc, "assembly_name": assembly, "component_name": moving, "position": position,
                "rotation": [0, 0, angle]}

    async def turned(angle):
        data = (await mcp.data("assembly_set_component_pose", **await pose(angle * sense)))[0]
        joint = (await inspect())[0]
        assert abs(joint["position"]["angle_deg"] - angle) < 1e-4, (angle, joint)
        return data["warnings"], joint["limits_exceeded"]

    assert await turned(90) == ([], {})
    for angle, bound, limit in ((130, "maximum", "max"), (-30, "minimum", "min")):
        warnings, exceeded = await turned(angle)
        assert len(warnings) == 1 and bound in warnings[0] and limit in exceeded["angle"], (warnings, exceeded)

    rail, carriage = await box(mcp, doc, "Rail", 100, 10, 5), await box(mcp, doc, "Carriage", 10, 10, 5)
    slide = await created(mcp, "assembly_create", doc_name=doc, name="Slide")
    ids = []
    for source in (rail, carriage):
        ids.append(await created(mcp, "assembly_add_component", doc_name=doc, assembly_name=slide, source_document=doc,
                                 source_object=source, name=f"C{source}"))
    await mcp.data("assembly_set_grounded", doc_name=doc, assembly_name=slide, component_name=ids[0])
    await mcp.data("assembly_create_joint", doc_name=doc, assembly_name=slide, joint_type="slider", component1=ids[0],
                   subelement1="Face2", component2=ids[1], subelement2="Face1", length_min=-5, length_max=20)
    drive = {"drives": [{"component": ids[1], "translate": [50, 0, 0]}], "steps": 5}
    swept = (await mcp.data("assembly_check_collisions", doc_name=doc, assembly_name=slide, motion=drive))[0]["motion"]
    assert [item["joints"][0]["kind"] for item in swept["limit_violations"]][:1] == ["length"], swept
    short = (await mcp.data("assembly_check_collisions", doc_name=doc, assembly_name=slide,
                            motion={**drive, "max_seconds": 1e-6}))[0]["motion"]
    assert not short["complete"] and short["steps_checked"] == 1 and not short["collision_free"], short
    return {"sense": sense}


async def long_model(mcp, base):
    """A drilled plate twice, saved for the long check in the second session."""
    doc = await document(mcp, "Long")
    plate = await body(mcp, doc)
    await mcp.data("partdesign_primitive", doc_name=doc, body_name=plate, kind="box", length=200, width=200, height=5)
    faces = (await mcp.data("list_subelements", doc_name=doc, obj_name=plate, kind="face"))[0]["items"]
    top = max(faces, key=lambda item: item["position"][2])
    await mcp.data("partdesign_hole_pattern", doc_name=doc, face_selection=top["selection"], diameter=4, through_all=True,
                   pattern={"kind": "grid", "count_x": 10, "count_y": 10, "pitch_x": 18, "pitch_y": 18})
    assembly = await created(mcp, "assembly_create", doc_name=doc)
    ids = [await created(mcp, "assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc,
                         source_object=plate, name=name, position=[offset, 0, 0]) for name, offset in (("A", 0), ("B", 30))]
    await mcp.data("save_document_safe", doc_name=doc, path=str(base / "long.FCStd"))
    return {"assembly": assembly, "components": ids}


async def long_calls(mcp, base):
    """A motion check outlives the normal request limit of host and add-on."""
    doc = (await mcp.read("open_document", path=str(base / "long.FCStd")))["name"]
    assembly, ids = "Assembly", ["A", "B"]
    motion = {"drives": [{"component": ids[1], "translate": [-20, 0, 0]}], "steps": 6}
    start = time.monotonic()
    swept = (await mcp.data("assembly_check_collisions", doc_name=doc, assembly_name=assembly, motion=motion))[0]["motion"]
    seconds = time.monotonic() - start
    assert swept["complete"] and seconds > LIMIT, f"not slower than the limit of {LIMIT} s: {seconds:.1f}"
    return {"seconds": round(seconds, 1), "limit": LIMIT}


LIMIT = 6  # seconds, for host and add-on in the second session


async def session(base, label, port, checks, gui_limit=None):
    if gui_limit:
        os.environ["FREECAD_MCP_GUI_TIMEOUT_SECONDS"] = str(gui_limit)
    gui = ops.Gui(label, SimpleNamespace(addon=ROOT / "freecad_addon"), port, base)
    gui.start()
    os.environ.pop("FREECAD_MCP_GUI_TIMEOUT_SECONDS", None)
    gui.wait_ready()
    try:
        extra = {"FREECAD_MCP_TIMEOUT_SECONDS": str(gui_limit)} if gui_limit else {}
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all", **extra) as mcp:
            await mcp.ok("connect", port=port)
            return {check.__name__: await check(mcp, base) for check in checks}
    finally:
        gui.kill()


async def run(base):
    results = await session(base, "bugs", PORT, (bounds, colours, features, joints, long_model))
    results.update(await session(base, "long", PORT + 1, (long_calls,), LIMIT))
    return {"ok": True, **results}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-bugs-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
