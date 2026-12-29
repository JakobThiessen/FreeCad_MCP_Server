"""Gate for coupling joints (gears) and the collision check along a motion.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stagef_assembly_motion.py [--port 9988]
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9988


async def checks(mcp):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    doc = (await mcp.read("create_document", name="Motion"))["name"]

    async def box(name, length, width, height, x=0, y=0, z=0):
        made = (await call("part_box", doc_name=doc, name=name, length=length, width=width, height=height))["name"]
        await call("set_placement", doc_name=doc, obj_name=made, x=x, y=y, z=z)
        return made

    plate = await box("Plate", 100, 40, 5, x=-30, y=-20, z=-5)
    big_source = await box("Big", 20, 4, 5, y=60)
    small_source = await box("Small", 10, 4, 5, y=80)
    assembly = (await call("assembly_create", doc_name=doc))["name"]

    async def link(source, position):
        return (await call("assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=doc,
                           source_object=source, position=position))["name"]

    base, big, small = await link(plate, [0, 0, 0]), await link(big_source, [0, -60, 0]), await link(small_source, [30, -80, 0])
    await call("assembly_set_grounded", doc_name=doc, assembly_name=assembly, component_name=base)
    free = await link(small_source, [100, -60, 5])  # no joint: it goes where the motion drives it

    async def inspect():
        return (await mcp.read("assembly_inspect", doc_name=doc, assembly_name=assembly))["components"]

    for wheel, x, local in ((big, 0, [0, 60, 0]), (small, 30, [0, 80, 0])):
        await call("assembly_create_joint", doc_name=doc, assembly_name=assembly, joint_type="revolute", component1=base,
                   component2=wheel, offset1_position=[x + 30, 20, 5], offset2_position=local, name="Axle")
    refused = await mcp.call("assembly_create_joint", doc_name=doc, assembly_name=assembly, joint_type="gears",
                             component1=big, component2=small, distance=20)
    assert refused.is_error
    gears = await call("assembly_create_joint", doc_name=doc, assembly_name=assembly, joint_type="gears", component1=big,
                       component2=small, offset1_position=local_of(60), offset2_position=local_of(80), distance=20, distance2=10)
    assert gears["joint_type"] == "Gears", gears
    await inspect()
    await call("assembly_set_component_pose", doc_name=doc, assembly_name=assembly, component_name=big,
               position=[60.0, -31.961524, 5.0], rotation=[0, 0, 30])
    after = await inspect()
    assert after[2]["placement"]["quaternion"][2] < 1e-6, "FreeCAD now moves the coupled wheel: update the tool description"
    turn = {"axis": [0, 0, 1], "center": [30, 20, 0], "angle": 90}
    swept = await mcp.read("assembly_check_collisions", doc_name=doc, assembly_name=assembly,
                           motion={"drives": [{"component": big, "rotate": turn}], "steps": 6})
    assert swept["motion"]["steps_checked"] == 7 and swept["motion"]["collision_free"], swept
    swept = await mcp.read("assembly_check_collisions", doc_name=doc, assembly_name=assembly, motion={
        "drives": [{"component": big, "rotate": turn}, {"component": free, "translate": [-75, 0, 0]}], "steps": 7})
    assert swept["motion"]["colliding_steps"], swept
    restored = await inspect()
    def pose(items):  # the solver repeats a pose only up to rounding
        return [round(value, 6) for item in items for part in ("position", "quaternion") for value in item["placement"][part]]

    assert pose(restored) == pose(after), (after, restored)


def local_of(y):
    return [0, y, 0]


async def run(base):
    gui = ops.Gui("motion", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    try:
        async with ops.mcp_session(ROOT / "src") as mcp:
            await mcp.ok("connect", port=PORT)
            await checks(mcp)
    finally:
        gui.kill()
    return {"ok": True}


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-motion-", ignore_cleanup_errors=True) as directory:
        print(json.dumps(asyncio.run(run(Path(directory)))))


if __name__ == "__main__":
    main()
