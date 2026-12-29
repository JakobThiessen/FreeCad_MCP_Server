"""Stage 13e MCP live gate: CAM reference task CA1 (plate with contour, pocket, four holes) and negative cases CA2.

Starts its own isolated FreeCAD GUI (private config, working-tree addon via -M, raw Python disabled) and an MCP host with
FREECAD_MCP_TOOLSETS=all,cam. The model is built and machined only with MCP tools; no execute_python. The user's FreeCAD session is
never touched; only the GUI started here is terminated, by its own PID.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\stage13e_cam_reference.py [--port 9982]
Other runtime: set FREECAD_TEST_EXE to its FreeCAD GUI executable (e.g. C:\\FreeCAD_26.3\\bin\\FreeCAD.exe).
"""

import asyncio
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import gate_client  # noqa: E402
import stage12c_operations as ops  # noqa: E402  (shared isolated-GUI and MCP client helpers)

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9982
HOLES = [(10.0, 10.0), (90.0, 10.0), (10.0, 50.0), (90.0, 50.0)]


def near(actual, expected, tolerance=0.05):
    assert abs(actual - expected) <= tolerance, (actual, expected)


def plunge_positions(text):
    """X/Y of every drilled-to-bottom position (plunge at constant X/Y or canned cycle ending at Z <= 0.01), rounded to 0.1 mm; the post expands cycles on 1.1.4 only."""
    x = y = z = None
    found = set()
    for line in text.splitlines():
        line = re.sub(r"\(.*?\)", "", line).split(";")[0]
        values = {letter: float(number) for letter, number in re.findall(r"([XYZ])(-?\d+\.?\d*)", line)}
        new_x, new_y, new_z = values.get("X", x), values.get("Y", y), values.get("Z", z)
        if re.search(r"\bG8[1-9]\b", line) and {"X", "Y", "Z"} <= set(values) and values["Z"] <= 0.01:   # canned cycle kept by the post (26.3.0)
            found.add((round(values["X"], 1), round(values["Y"], 1)))
        if "Z" in values and "X" not in values and "Y" not in values and new_z is not None and new_z <= 0.01 and x is not None:
            found.add((round(x, 1), round(y, 1)))
        x, y, z = new_x, new_y, new_z
    return found


async def faces(mcp, doc, obj, **filters):
    data, _ = await mcp.data("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters=filters)
    return [item["selection"]["subelement"] for item in data["items"]]


async def build_plate(mcp, doc):
    """100x60x10 plate, 40x20x4 pocket from the top, four 6 mm through holes; all by MCP modelling tools."""
    plate = (await mcp.read("part_box", length=100, width=60, height=10, name="Plate", doc_name=doc))["name"]
    pocket = (await mcp.read("part_box", length=40, width=20, height=4 + 1, x=30, y=20, z=6, name="PocketTool", doc_name=doc))["name"]
    holes = []
    for index, (x, y) in enumerate(HOLES):
        holes.append((await mcp.read("part_cylinder", radius=3, height=20, x=x, y=y, z=-5, name=f"Hole{index}", doc_name=doc))["name"])
    cut = (await mcp.read("boolean_cut", base_name=plate, tool_name=pocket, name="PlateP", doc_name=doc))["name"]
    for index, hole in enumerate(holes):
        cut = (await mcp.read("boolean_cut", base_name=cut, tool_name=hole, name=f"PlateH{index}", doc_name=doc))["name"]
    return cut


async def ca1(mcp, base, results):
    doc = (await mcp.read("create_document", name="CamCA1"))["name"]
    part = await build_plate(mcp, doc)

    # faces by geometry, not by number
    bottom = await faces(mcp, doc, part, geometry_type="plane", normal=[0, 0, -1], position=[50, 30, 0], area={"min": 1000})
    floor = await faces(mcp, doc, part, geometry_type="plane", normal=[0, 0, 1], position=[50, 30, 6])
    walls = await faces(mcp, doc, part, geometry_type="cylinder", radius={"min": 2.9, "max": 3.1})
    assert len(bottom) == 1 and len(floor) == 1 and len(walls) == 4, (bottom, floor, walls)

    created, _ = await mcp.data("cam_create_job", doc_name=doc, model_names=[part], name="Plate job")
    job = created["reference"]["object"]
    mill, _ = await mcp.data("cam_inspect", doc_name=doc, job_name=job)
    first = mill["job"]["tool_controllers"][0]["reference"]["object"]
    await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=first, spindle_speed_rpm=12000,
                   horizontal_feed_mm_min=900, vertical_feed_mm_min=300, name="TC 5 mm mill")
    drill, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="drill", diameter_mm=6,
                              spindle_speed_rpm=4000, horizontal_feed_mm_min=300, vertical_feed_mm_min=120)
    drill_name = drill["reference"]["object"]

    contour, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="profile", controller_name=first,
                                base=[{"object": part, "subelements": bottom}], side="Outside", step_down_mm=5)
    pocket_op, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="pocket", controller_name=first,
                                  base=[{"object": part, "subelements": floor}])
    drilling, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="drilling", controller_name=drill_name,
                                 base=[{"object": part, "subelements": walls}])
    path = contour["operation"]["toolpath"]
    near(path["min_mm"][0], -2.5)
    near(path["max_mm"][0], 102.5)
    near(path["min_mm"][1], -2.5)
    near(path["max_mm"][1], 62.5)
    near(path["min_mm"][2], 0.0, 0.01)
    near(pocket_op["operation"]["toolpath"]["min_mm"][2], 6.0, 0.01)
    contour_name = contour["reference"]["object"]

    checked, _ = await mcp.data("cam_check", doc_name=doc, job_name=job)
    assert checked["ok"] and checked["errors"] == 0, checked
    swept, _ = await mcp.data("cam_check", doc_name=doc, job_name=job, gouge=True)
    assert swept["ok"] and not [item for item in swept["issues"] if item["code"].startswith("gouge")], swept
    await mcp.data("cam_edit_operation", doc_name=doc, operation_name=contour_name, side="Inside")
    swept, _ = await mcp.data("cam_check", doc_name=doc, job_name=job, gouge=True)
    assert not swept["ok"] and "gouge" in [item["code"] for item in swept["issues"]], swept
    await mcp.ok("undo", doc_name=doc)

    with tempfile.TemporaryDirectory(prefix="cam13e-") as directory:
        target = Path(directory) / "plate.nc"
        exported, payload = await mcp.data("cam_export_gcode", doc_name=doc, job_name=job, path=str(target), split_tools=False)
        analysis = exported["analysis"]
        cut = analysis["cutting_bounding_box_mm"]
        near(cut["min"][0], -2.5)
        near(cut["max"][0], 102.5)
        near(cut["min"][1], -2.5)
        near(cut["max"][1], 62.5)
        near(cut["min"][2], 0.0, 0.01)                       # the contour reaches the plate bottom; drill cycles end at Z 0 too
        assert analysis["spindle_rpm"] == {"min": 4000.0, "max": 12000.0}, analysis["spindle_rpm"]
        assert any("not machine-checked" in warning for warning in payload["warnings"]), payload["warnings"]
        text = target.read_text(encoding="utf-8")
        positions = plunge_positions(text)
        assert set(HOLES) <= positions, (positions, HOLES, [l for l in text.splitlines() if "G8" in l or "X10.0" in l or "X10 " in l][:14])    # every hole of the model is drilled to the bottom
        results["ca1_gcode"] = {"lines": analysis["lines"], "cutting_length_mm": analysis["cutting_length_mm"],
                                "time_s": analysis["estimated_cutting_time_s"], "holes": sorted(positions)}

        # edit: contour depth and an 8 mm mill take effect in the next run
        bigger, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="endmill", diameter_mm=8,
                                   spindle_speed_rpm=12000, horizontal_feed_mm_min=900, vertical_feed_mm_min=300)
        edited, _ = await mcp.data("cam_edit_operation", doc_name=doc, operation_name=contour_name,
                                   controller_name=bigger["reference"]["object"], final_depth_mm=3)
        near(edited["operation"]["toolpath"]["min_mm"][0], -4.0)
        near(edited["operation"]["toolpath"]["min_mm"][2], 3.0, 0.01)
        await mcp.ok("undo", doc_name=doc)
        undone = (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["operations"][0]
        near(undone["toolpath"]["min_mm"][0], -2.5)
        assert undone["final_depth_mm"] == 0.0 and undone["tool_controller"] == first, undone
        await mcp.ok("redo", doc_name=doc)
        redone = (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["operations"][0]
        assert redone["final_depth_mm"] == 3.0 and redone["tool_controller"] == bigger["reference"]["object"], redone
        again = Path(directory) / "plate_8mm.nc"
        second, _ = await mcp.data("cam_export_gcode", doc_name=doc, job_name=job, path=str(again), split_tools=False)
        near(second["analysis"]["cutting_bounding_box_mm"]["min"][0], -4.0)
        assert second["analysis"]["cutting_bounding_box_mm"]["min"][2] >= 0.0 and second["bytes"] != exported["bytes"]

        # save, close, reopen: the machining survives
        saved = Path(directory) / "ca1.FCStd"
        await mcp.data("save_document_safe", doc_name=doc, path=str(saved))
        await mcp.data("close_document_safe", doc_name=doc)
        reopened = (await mcp.read("open_document", path=str(saved)))["name"]
        job_again, _ = await mcp.data("cam_inspect", doc_name=reopened, job_name=job)
        kinds = [item["kind"] for item in job_again["job"]["operations"]]
        assert kinds == ["profile", "pocket", "drilling"], kinds
        near(job_again["job"]["operations"][0]["toolpath"]["min_mm"][0], -4.0)
        results["ca1"] = {"operations": kinds, "reopened_document": reopened}
        return reopened


async def ca3(mcp, results):
    """CA3: flange from PartDesign (disc R50 x 10, four 6 mm bolt holes on R35); contour and drilling. Plausibility only."""
    doc = (await mcp.read("create_document", name="CamCA3"))["name"]
    body = (await mcp.read("partdesign_body", doc_name=doc, name="Flange"))["name"]
    disc = (await mcp.read("create_sketch", doc_name=doc, name="DiscProfile", body_name=body))["name"]
    await mcp.ok("sketch_add_circle", doc_name=doc, sketch_name=disc, cx=0, cy=0, radius=50)
    await mcp.ok("partdesign_pad", doc_name=doc, sketch_name=disc, length=10, name="DiscPad")
    bolts = (await mcp.read("create_sketch", doc_name=doc, name="BoltProfile", body_name=body, offset=10))["name"]
    centers = [(35, 0), (-35, 0), (0, 35), (0, -35)]
    for x, y in centers:
        await mcp.ok("sketch_add_circle", doc_name=doc, sketch_name=bolts, cx=x, cy=y, radius=3)
    await mcp.ok("partdesign_hole", doc_name=doc, sketch_name=bolts, diameter=6, depth=10, through_all=True, name="BoltHoles")
    bottom = await faces(mcp, doc, body, geometry_type="plane", normal=[0, 0, -1])
    walls = await faces(mcp, doc, body, geometry_type="cylinder", radius={"min": 2.9, "max": 3.1})
    assert len(bottom) == 1 and len(walls) == 4, (bottom, walls)
    created, _ = await mcp.data("cam_create_job", doc_name=doc, model_names=[body], name="Flange job")
    job = created["reference"]["object"]
    mill = created["job"]["tool_controllers"][0]["reference"]["object"]
    await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=mill, spindle_speed_rpm=12000,
                   horizontal_feed_mm_min=900, vertical_feed_mm_min=300)
    drill, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="drill", diameter_mm=6,
                              spindle_speed_rpm=4000, horizontal_feed_mm_min=300, vertical_feed_mm_min=120)
    contour, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="profile", controller_name=mill,
                                base=[{"object": body, "subelements": bottom}], side="Outside", step_down_mm=5)
    near(contour["operation"]["toolpath"]["min_mm"][0], -52.5)
    near(contour["operation"]["toolpath"]["max_mm"][0], 52.5)
    await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="drilling", controller_name=drill["reference"]["object"],
                   base=[{"object": body, "subelements": walls}])
    with tempfile.TemporaryDirectory(prefix="cam13e-ca3-") as directory:
        target = Path(directory) / "flange.nc"
        exported, _ = await mcp.data("cam_export_gcode", doc_name=doc, job_name=job, path=str(target), split_tools=False)
        positions = plunge_positions(target.read_text(encoding="utf-8"))
        assert {(float(x), float(y)) for x, y in centers} <= positions, (positions, centers)
        cut = exported["analysis"]["cutting_bounding_box_mm"]
        near(cut["min"][0], -52.5)
        near(cut["max"][1], 52.5)
        near(cut["min"][2], 0.0, 0.01)
        results["ca3"] = {"lines": exported["analysis"]["lines"], "holes": sorted(positions)}
    await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


async def c3(mcp, results):
    """C3 operations over MCP: helical hole milling, adaptive pocket clearing and a slot on a plate; export and analysis."""
    doc = (await mcp.read("create_document", name="CamC3"))["name"]
    plate = (await mcp.read("part_box", length=60, width=40, height=10, name="Plate", doc_name=doc))["name"]
    recess = (await mcp.read("part_box", length=20, width=15, height=5, x=30, y=12, z=6, name="Recess", doc_name=doc))["name"]
    bore = (await mcp.read("part_cylinder", radius=5, height=20, x=15, y=20, z=-5, name="Bore", doc_name=doc))["name"]
    cut = (await mcp.read("boolean_cut", base_name=plate, tool_name=recess, name="PlateR", doc_name=doc))["name"]
    cut = (await mcp.read("boolean_cut", base_name=cut, tool_name=bore, name="PlateB", doc_name=doc))["name"]
    floor = await faces(mcp, doc, cut, geometry_type="plane", normal=[0, 0, 1], position=[40, 19.5, 6])
    wall = await faces(mcp, doc, cut, geometry_type="cylinder", radius={"min": 4.9, "max": 5.1})
    assert len(floor) == 1 and len(wall) == 1, (floor, wall)
    created, _ = await mcp.data("cam_create_job", doc_name=doc, model_names=[cut])
    job = created["reference"]["object"]
    mill = created["job"]["tool_controllers"][0]["reference"]["object"]
    await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=mill, spindle_speed_rpm=10000,
                   horizontal_feed_mm_min=800, vertical_feed_mm_min=250)
    entries = {}
    for kind, sub in (("helix", wall), ("adaptive", floor), ("slot", floor)):
        made, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind=kind, controller_name=mill,
                                 base=[{"object": cut, "subelements": sub}])
        assert made["operation"]["kind"] == kind and made["operation"]["toolpath"]["cutting_length_mm"] > 5, made
        entries[kind] = made["operation"]["toolpath"]
    assert entries["helix"]["min_mm"][2] <= 0.01 and 10 <= entries["helix"]["min_mm"][0] and entries["helix"]["max_mm"][0] <= 20, entries["helix"]
    assert entries["adaptive"]["min_mm"][2] == 6.0 and 30 <= entries["adaptive"]["min_mm"][0] and entries["adaptive"]["max_mm"][0] <= 50, entries["adaptive"]
    assert (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="helix",
                              base=[{"object": cut, "subelements": floor}]))["code"] == "invalid_reference"
    # adaptive profiling runs around the face; the tool edit (diameter, flutes) changes the toolpaths and is one undo step
    prof, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="adaptive", operation_type="Profiling", side="Outside",
                             controller_name=mill, base=[{"object": cut, "subelements": floor}])
    assert prof["operation"]["operation_type"] == "Profiling" and prof["operation"]["toolpath"]["min_mm"][0] < 30, prof["operation"]
    assert (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="slot", operation_type="Profiling",
                              base=[{"object": cut, "subelements": floor}]))["code"] == "invalid_arguments"
    before = (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]
    old_diameter = before["tool_controllers"][0]["tool"]["diameter_mm"]
    edited, _ = await mcp.data("cam_edit_tool_controller", doc_name=doc, controller_name=mill, diameter_mm=old_diameter + 3, flutes=3)
    assert edited["controller"]["tool"]["diameter_mm"] == old_diameter + 3 and edited["controller"]["tool"]["flutes"] == 3, edited
    after = (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]
    changed = [a["toolpath"]["cutting_length_mm"] != b["toolpath"]["cutting_length_mm"] for a, b in zip(after["operations"], before["operations"])]
    assert any(changed), (before["operations"], after["operations"])
    await mcp.ok("undo", doc_name=doc)
    assert (await mcp.data("cam_inspect", doc_name=doc, job_name=job))[0]["job"]["tool_controllers"][0]["tool"]["diameter_mm"] == old_diameter
    await mcp.ok("redo", doc_name=doc)
    assert gate_client.rejected_by_schema(await mcp.call("cam_edit_tool_controller", doc_name=doc, controller_name=mill, diameter_mm=0.0))   # schema rejects it
    # V-bit/chamfer tools with vcarve and deburr (chamfer width) over MCP
    top = await faces(mcp, doc, cut, geometry_type="plane", normal=[0, 0, 1], area={"min": 1500})
    assert len(top) == 1, top
    vbit, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="v-bit", diameter_mm=8,
                             spindle_speed_rpm=10000, horizontal_feed_mm_min=600, vertical_feed_mm_min=200)
    assert vbit["controller"]["tool"]["cutting_angle_deg"] == 90.0, vbit
    carve, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="vcarve", controller_name=vbit["reference"]["object"],
                              base=[{"object": cut, "subelements": top}])
    assert carve["operation"]["kind"] == "vcarve" and carve["operation"]["toolpath"]["cutting_length_mm"] > 20, carve
    deburr, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="deburr", controller_name=vbit["reference"]["object"],
                               width_mm=1.0, base=[{"object": cut, "subelements": top}])
    assert deburr["operation"]["kind"] == "deburr" and deburr["operation"]["width_mm"] == 1.0, deburr
    assert (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="vcarve", controller_name=mill,
                              base=[{"object": cut, "subelements": top}]))["code"] == "precondition_failed"
    assert (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="deburr", controller_name=vbit["reference"]["object"],
                              final_depth_mm=-1, base=[{"object": cut, "subelements": top}]))["code"] == "invalid_arguments"
    # internal thread milling over MCP: the 10 mm bore of the plate (hole faces r 5) with a 4 mm thread mill
    threader, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="thread-mill", diameter_mm=4,
                                 spindle_speed_rpm=8000, horizontal_feed_mm_min=300, vertical_feed_mm_min=100)
    thread, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="thread_mill", controller_name=threader["reference"]["object"],
                               pitch_mm=1.5, passes=2, base=[{"object": cut, "subelements": wall}])
    assert thread["operation"]["kind"] == "thread_mill" and thread["operation"]["pitch_mm"] == 1.5, thread
    assert abs(thread["operation"]["minor_diameter_mm"] - 10.0) < 1e-3 and thread["operation"]["toolpath"]["cutting_length_mm"] > 30, thread
    assert (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="thread_mill", controller_name=threader["reference"]["object"],
                              base=[{"object": cut, "subelements": wall}]))["code"] == "invalid_arguments"
    # boundary dressup over MCP: a face-milling pass clipped to the left half of the plate (X 0..30)
    facing, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="face", controller_name=mill,
                               base=[{"object": cut, "subelements": top}])
    full_max = facing["operation"]["toolpath"]["max_mm"][0]
    clipped, _ = await mcp.data("cam_add_dressup", doc_name=doc, operation_name=facing["reference"]["object"], kind="boundary",
                                region_mm=[-5, -5, 30, 45])
    assert clipped["dressup"]["dressup"] == "boundary" and clipped["dressup"]["toolpath"]["max_mm"][0] <= 30.01 < full_max, (clipped, full_max)
    assert (await mcp.failure("cam_add_dressup", doc_name=doc, operation_name=clipped["reference"]["object"], kind="boundary"))["code"] == "invalid_arguments"
    moved, _ = await mcp.data("cam_edit_dressup", doc_name=doc, dressup_name=clipped["reference"]["object"], region_mm=[-5, -5, 40, 45])
    assert moved["dressup"]["region_mm"] == [-5.0, -5.0, 40.0, 45.0] and 30.0 < moved["dressup"]["toolpath"]["max_mm"][0] <= 40.01, moved
    assert (await mcp.failure("cam_edit_dressup", doc_name=doc, dressup_name=clipped["reference"]["object"]))["code"] == "invalid_arguments"
    # 3D surface finishing over MCP: raster scan of the plate's top face with the ball-end tool of the job's controller
    surf, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="surface", controller_name=mill,
                             base=[{"object": cut, "subelements": top}], step_over_percent=50, sample_interval_mm=2)
    assert surf["operation"]["kind"] == "surface" and surf["operation"]["toolpath"]["cutting_length_mm"] > 100, surf
    water, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="waterline", controller_name=mill,
                              base=[{"object": cut, "subelements": top}], step_down_mm=2, sample_interval_mm=2)
    assert water["operation"]["kind"] == "waterline" and water["operation"]["step_down_mm"] == 2.0, water
    assert gate_client.rejected_by_schema(await mcp.call(  # not offered
        "cam_create_operation", doc_name=doc, job_name=job, kind="boring", controller_name=mill, base=[{"object": cut, "subelements": top}]))
    # fixtures (setups) over MCP: two work offsets output the whole program twice
    edited, _ = await mcp.data("cam_edit_job", doc_name=doc, job_name=job, fixtures=["G54", "G55"])
    assert edited["job"]["fixtures"] == ["G54", "G55"], edited
    assert (await mcp.failure("cam_edit_job", doc_name=doc, job_name=job, fixtures=["G54", "G54"]))["code"] == "invalid_arguments"
    await mcp.data("cam_edit_job", doc_name=doc, job_name=job, fixtures=["G54"])
    with tempfile.TemporaryDirectory(prefix="cam13e-c3-") as directory:
        target = Path(directory) / "c3.nc"
        exported, _ = await mcp.data("cam_export_gcode", doc_name=doc, job_name=job, path=str(target), split_tools=False)
        assert exported["analysis"]["moves"]["arc"] > 0 and exported["analysis"]["cutting_length_mm"] > 100, exported["analysis"]
        results["c3"] = {"toolpaths": entries, "lines": exported["analysis"]["lines"]}
    await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


async def ca2(mcp, results):
    doc = (await mcp.read("create_document", name="CamCA2"))["name"]
    plate = (await mcp.read("part_box", length=60, width=40, height=10, name="Slab", doc_name=doc))["name"]
    created, _ = await mcp.data("cam_create_job", doc_name=doc, model_names=[plate])
    job = created["reference"]["object"]
    controller = created["job"]["tool_controllers"][0]["reference"]["object"]
    before = (await mcp.data("inspect_document", doc_name=doc))[0]["objects"]
    face = [{"object": plate, "subelements": ["Face5"]}]
    codes = {}

    # empty job: check reports errors, export refused, no file
    with tempfile.TemporaryDirectory(prefix="cam13e-neg-") as directory:
        target = str(Path(directory) / "never.nc")
        verdict, _ = await mcp.data("cam_check", doc_name=doc, job_name=job)
        assert not verdict["ok"] and "no_operations" in {item["code"] for item in verdict["issues"]}, verdict
        codes["empty_export"] = (await mcp.failure("cam_export_gcode", doc_name=doc, job_name=job, path=target))["code"]
        assert not Path(target).exists()

        # stale / invalid face reference, wrong geometry for the kind, unknown kind and post, bad depths
        codes["stale_face"] = (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="profile",
                                                 base=[{"object": plate, "subelements": ["Face99"]}]))["code"]
        codes["drilling_on_plane"] = (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="drilling", base=face))["code"]
        codes["depth_order"] = (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="profile", base=face,
                                                  start_depth_mm=1, final_depth_mm=2))["code"]
        assert gate_client.rejected_by_schema(await mcp.call("cam_create_operation", doc_name=doc, job_name=job, kind="thread", base=face))
        codes["unknown_post"] = (await mcp.failure("cam_export_gcode", doc_name=doc, job_name=job, path=target, post="no_such_post"))["code"]
        codes["unknown_job_post"] = (await mcp.failure("cam_create_job", doc_name=doc, model_names=[plate], post="no_such_post"))["code"]

        # depth below the stock: the operation exists, cam_check warns
        deep, _ = await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="profile", base=face, side="Outside", final_depth_mm=-4)
        verdict, _ = await mcp.data("cam_check", doc_name=doc, job_name=job)
        assert "depth_below_stock" in {item["code"] for item in verdict["issues"]}, verdict

        # no tool: delete the only controller after removing the operation, then an operation cannot be created
        removed, _ = await mcp.data("cam_delete", doc_name=doc, obj_name=deep["reference"]["object"])
        await mcp.data("cam_delete", doc_name=doc, obj_name=deep["reference"]["object"], confirmed_objects=removed["would_delete"])
        gone, _ = await mcp.data("cam_delete", doc_name=doc, obj_name=controller)
        await mcp.data("cam_delete", doc_name=doc, obj_name=controller, confirmed_objects=gone["would_delete"])
        codes["no_tool"] = (await mcp.failure("cam_create_operation", doc_name=doc, job_name=job, kind="profile", base=face))["code"]
        verdict, _ = await mcp.data("cam_check", doc_name=doc, job_name=job)
        assert "no_tool_controller" in {item["code"] for item in verdict["issues"]}, verdict

        # existing target is never overwritten; nothing but the target is left behind
        extra, _ = await mcp.data("cam_create_tool_controller", doc_name=doc, job_name=job, spindle_speed_rpm=9000,
                                  horizontal_feed_mm_min=600, vertical_feed_mm_min=200)
        await mcp.data("cam_create_operation", doc_name=doc, job_name=job, kind="profile", base=face, side="Outside")
        existing = Path(directory) / "exists.nc"
        existing.write_text("keep me\n", encoding="utf-8")
        codes["existing_target"] = (await mcp.failure("cam_export_gcode", doc_name=doc, job_name=job, path=str(existing)))["code"]
        assert existing.read_text(encoding="utf-8") == "keep me\n"
        assert sorted(entry.name for entry in Path(directory).iterdir()) == ["exists.nc"], list(Path(directory).iterdir())

    # a second document is untouched by operations on the first
    other = (await mcp.read("create_document", name="CamOther"))["name"]
    try:
        names = {item["reference"]["object"] for item in (await mcp.data("inspect_document", doc_name=other))[0]["objects"]}
        assert names == set(), names
        codes["foreign_job"] = (await mcp.failure("cam_inspect", doc_name=other, job_name=job))["code"]
    finally:
        await mcp.call("close_document_safe", doc_name=other, discard_changes=True)
    assert before, before
    expected = {"empty_export": "precondition_failed", "stale_face": "invalid_reference", "drilling_on_plane": "invalid_reference",
                "depth_order": "invalid_arguments", "unknown_post": "invalid_arguments", "unknown_job_post": "invalid_arguments",
                "no_tool": "precondition_failed", "existing_target": "file_exists"}
    for key, code in expected.items():
        assert codes[key] == code, (key, codes)
    assert codes["foreign_job"] in ("object_not_found", "invalid_arguments", "document_not_found"), codes
    results["ca2"] = codes
    await mcp.call("close_document_safe", doc_name=doc, discard_changes=True)


async def gate(base):
    gui = ops.Gui("cam13e", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    results = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,cam") as mcp:
            await mcp.ok("connect", port=PORT)
            capabilities, _ = await mcp.data("get_capabilities")
            assert capabilities["features"]["raw_python_enabled"] is False
            assert capabilities["cam_runtime"]["usable"] is True, capabilities["cam_runtime"]
            reopened = await ca1(mcp, base, results)
            await mcp.call("close_document_safe", doc_name=reopened, discard_changes=True)
            await ca2(mcp, results)
            await ca3(mcp, results)
            await c3(mcp, results)
            raw = await mcp.call("execute_python", code="result = 1")
            assert raw.is_error, raw
        results["success"] = True
    finally:
        gui.kill()
    return results


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-stage13e-") as directory:
        results = asyncio.run(gate(Path(directory)))
    print(json.dumps(results, indent=2))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
