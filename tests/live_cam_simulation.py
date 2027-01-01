"""Gate for the CAM material removal simulation (cam_check simulate=true).

Part 1 runs analytic cases of the height-field core in freecadcmd (numpy of that FreeCAD). Part 2 drives real CAM jobs over the
MCP transport in an own isolated FreeCAD GUI (raw Python off).

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_cam_simulation.py [--port 9991]
Other runtime: set FREECAD_TEST_EXE to its FreeCAD GUI executable.
"""
import asyncio
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def close(actual, expected, tolerance):
    assert abs(actual - expected) <= tolerance, (actual, expected, tolerance)


# --- part 1: analytic cases of the core (inside FreeCAD's Python) --------------------------------------------------------------

def core():
    import numpy as np

    sys.path.insert(0, str(ROOT / "freecad_addon"))
    from freecad_ai_bridge import cam_sim

    res, results = 0.1, {}

    def block(model_top=None, nx=400, ny=300, z=10.0):
        model = np.full((ny, nx), np.nan) if model_top is None else model_top
        return cam_sim.Simulation(0.0, 0.0, res, np.full((ny, nx), z), np.zeros((ny, nx)), model)

    def run(sim, tool, moves, names=("op",)):
        assert sim.run([(tool, 0, rapid, a, b) for rapid, a, b in moves])
        return sim.report(list(names), 5.0)

    def feed(*points):
        return [(False, a, b) for a, b in zip(points, points[1:])]

    # face mill: removes exactly depth x area
    mill = cam_sim.Tool("endmill", 10.0)
    path = [(False, (-10.0, y, 8.0), (50.0, y, 8.0)) for y in range(0, 36, 6)]
    report = run(block(), mill, path)
    close(report["removed_volume_mm3"], 40 * 30 * 2, 1e-6)
    results["face_volume"] = report["removed_volume_mm3"]

    # square pocket 20 x 20, depth 4, tool radius 3: each corner keeps r^2 (1 - pi/4)
    model = np.full((300, 400), 10.0)
    model[50:250, 100:300] = 6.0
    tool = cam_sim.Tool("endmill", 6.0)
    moves = []
    for y in [8.0, 10.5, 13.0, 15.5, 18.0, 20.5, 22.0]:
        moves += feed((13.0, y, 6.0), (27.0, y, 6.0))
    moves += feed((13.0, 8.0, 6.0), (27.0, 8.0, 6.0), (27.0, 22.0, 6.0), (13.0, 22.0, 6.0), (13.0, 8.0, 6.0))
    report = run(block(model), tool, moves)
    left = report["remaining_on_part"]
    close(left["area_above_tolerance_mm2"], 4 * 9 * (1 - math.pi / 4), 0.6)
    close(left["max_mm"], 4.0, 1e-9)
    close(left["volume_mm3"], 4 * 4 * 9 * (1 - math.pi / 4), 2.4)
    assert report["gouges"]["max_depth_mm"] == 0 and not report["gouges"]["worst"], report["gouges"]
    for item in left["worst"][:4]:    # every worst spot lies in a corner, within the tool radius of it
        x, y = item["point_mm"][:2]
        assert min(math.hypot(x - cx, y - cy) for cx in (10, 30) for cy in (5, 25)) < 3, item
    results["pocket_corner_area"] = left["area_above_tolerance_mm2"]

    # the same pocket 1 mm too deep: gouge of 1 mm
    deep = [(rapid, (a[0], a[1], 5.0), (b[0], b[1], 5.0)) for rapid, a, b in moves]
    report = run(block(model), tool, deep)
    close(report["gouges"]["max_depth_mm"], 1.0, 1e-9)
    close(report["gouges"]["area_mm2"], 400 - 4 * 9 * (1 - math.pi / 4), 1.5)
    assert report["gouges"]["worst"][0]["operation"] == "op", report["gouges"]

    # ball groove: circular segment cross section times length
    ball = cam_sim.Tool("ballend", 6.0)
    report = run(block(), ball, [(False, (-5.0, 15.0, 8.0), (45.0, 15.0, 8.0))])
    segment = 9 * math.acos(1 / 3) - 1 * math.sqrt(2 * 3 * 2 - 4)
    close(report["removed_volume_mm3"], 40 * segment, 40 * segment * 0.002)
    results["ball_groove_error_percent"] = round(100 * (report["removed_volume_mm3"] / (40 * segment) - 1), 4)

    # drill: 118 degree point, tip 5 mm deep
    drill = cam_sim.Tool("drill", 6.0, angle_deg=118.0)
    report = run(block(), drill, [(False, (20.0, 15.0, 12.0), (20.0, 15.0, 5.0))])
    slope = 1 / math.tan(math.radians(59))
    expected = math.pi * 9 * 5 - 2 * math.pi * slope * 27 / 3
    close(report["removed_volume_mm3"], expected, expected * 0.01)

    # rapid through material, too deep for the flutes, shank
    report = run(block(), mill, [(True, (-10.0, 15.0, 9.0), (50.0, 15.0, 9.0))])
    close(report["rapid_through_material"][0]["depth_mm"], 1.0, 1e-9)
    assert not run(block(), mill, [(True, (-10.0, 15.0, 10.0), (50.0, 15.0, 10.0))])["rapid_through_material"]
    short = cam_sim.Tool("endmill", 4.0, cutting_height=3.0, shank_diameter=8.0)
    report = run(block(), short, feed((-5.0, 15.0, 5.0), (45.0, 15.0, 5.0)))
    close(report["deeper_than_cutting_edge"][0]["depth_mm"], 5.0, 1e-9)
    close(report["shank_collisions"][0]["depth_mm"], 2.0, 1e-9)     # material top 10, shank from Z 5+3
    report = run(block(), short, feed((-5.0, 15.0, 8.0), (45.0, 15.0, 8.0)))
    assert not report["shank_collisions"] and not report["deeper_than_cutting_edge"], report

    # ramps: closed forms and bisection against brute-force sampling of tool positions
    dx = np.arange(-6.0, 16.0, 0.37)
    dy = np.arange(-6.0, 9.0, 0.41)
    worst = {}
    for name, cutter in (("endmill", mill), ("ballend", ball), ("bullnose", cam_sim.Tool("bullnose", 6.0, corner_radius=1.0)),
                         ("drill", drill), ("chamfer", cam_sim.Tool("chamfer", 8.0, angle_deg=60.0, tip_diameter=2.0)),
                         ("v-bit", cam_sim.Tool("v-bit", 8.0, angle_deg=90.0))):
        for start, end in (((0.0, 0.0, 0.0), (9.0, 3.0, -4.0)), ((0.0, 0.0, 0.0), (9.0, 3.0, 0.5)), ((0.0, 0.0, 0.0), (2.0, 1.0, -7.0)),
                           ((0.0, 0.0, 0.0), (8.0, 0.0, 0.0))):
            field = cam_sim.tool_field(cutter, cutter.radius, dx, dy, start, end)
            brute = np.full(field.shape, np.inf)
            for t in np.linspace(0, 1, 6001):
                d = np.hypot(dx[None, :] - t * end[0], dy[:, None] - t * end[1])
                brute = np.minimum(brute, t * end[2] + cutter.profile(d, cutter.radius))
            both = np.isfinite(field) & np.isfinite(brute)
            assert not (np.isfinite(brute) & ~np.isfinite(field)).any(), (name, start, end)
            worst[name] = max(worst.get(name, 0.0), float(np.abs(field - brute)[both].max()))
            assert (brute - field)[both].min() > -1e-3, (name, start, end)   # never above what sampling finds
    assert max(worst.values()) < 0.02, worst     # sampling itself misses up to about the step at the tool rim
    results["ramp_vs_sampling_mm"] = {key: round(value, 5) for key, value in worst.items()}

    # work bound: a large job stays within seconds
    large = cam_sim.Simulation(0.0, 0.0, 0.5, np.full((600, 800), 10.0), np.zeros((600, 800)), np.full((600, 800), 5.0))
    path = [(mill, 0, False, (0.0, y * 0.5, 8.0), (400.0, y * 0.5, 7.0)) for y in range(600)]
    started = time.monotonic()
    assert large.run(path)
    large.report(["op"], 5.0)
    results["large_480k_cells_600_ramps_s"] = round(time.monotonic() - started, 2)
    assert not large.run(path, deadline=time.monotonic() - 1)
    print("CORE_OK " + json.dumps(results))


def run_core(freecad):
    command = freecad.with_name("freecadcmd.exe" if os.name == "nt" else "FreeCADCmd")
    if not command.exists():
        command = freecad.with_name("freecadcmd")
    if not command.exists():   # an extracted AppImage starts through AppRun next to usr/bin
        command = freecad.parent / "usr" / "bin" / "freecadcmd"
    with tempfile.TemporaryDirectory(prefix="camsim-core-") as directory:
        script = Path(directory) / "core.py"
        script.write_text(f"import sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, {str(ROOT / 'tests')!r})\n"
                          "import live_cam_simulation\nlive_cam_simulation.core()\n", encoding="utf-8")
        done = subprocess.run([str(command), str(script)], capture_output=True, text=True, timeout=600, cwd=directory)
    line = next((item for item in done.stdout.splitlines() if "CORE_OK " in item), None)
    assert line, done.stdout[-4000:] + done.stderr[-4000:]
    return json.loads(line.split("CORE_OK ", 1)[1])


# --- part 2: real CAM jobs over MCP --------------------------------------------------------------------------------------------

def cutting_segments(text, level):
    """XY segments of the G1 moves of an exported program that run at the given Z."""
    position, segments = {"X": None, "Y": None, "Z": None}, []
    for line in text.splitlines():
        words = dict((w[0], float(w[1:])) for w in line.split()[1:] if w[0] in "XYZ")
        before = dict(position)
        position.update(words)
        if line.startswith("G1 ") and abs(position["Z"] - level) < 1e-6 and before["X"] is not None:
            segments.append(((before["X"], before["Y"]), (position["X"], position["Y"])))
    return segments


def distance(point, a, b):
    ex, ey = b[0] - a[0], b[1] - a[1]
    length = ex * ex + ey * ey
    t = 0 if length == 0 else max(0.0, min(1.0, ((point[0] - a[0]) * ex + (point[1] - a[1]) * ey) / length))
    return math.hypot(point[0] - a[0] - t * ex, point[1] - a[1] - t * ey)


def uncut_area(segments, radius, x0, y0, x1, y1, step=0.1):
    """Independent brute force: area of the rectangle that no flat tool on the segments reaches."""
    count = 0
    for i in range(round((x1 - x0) / step)):
        for j in range(round((y1 - y0) / step)):
            point = (x0 + (i + 0.5) * step, y0 + (j + 0.5) * step)
            count += all(distance(point, a, b) > radius for a, b in segments)
    return count * step * step


async def checks(mcp, results):
    async def call(tool, **arguments):
        return (await mcp.data(tool, **arguments))[0]

    async def box(doc, **arguments):
        return (await mcp.read("part_box", doc_name=doc, **arguments))["name"]

    async def cut(doc, base, tool, name):
        return (await mcp.read("boolean_cut", doc_name=doc, base_name=base, tool_name=tool, name=name))["name"]

    async def faces(doc, obj, **filters):
        data = await call("list_subelements", doc_name=doc, obj_name=obj, kind="face", filters=filters)
        return [item["selection"]["subelement"] for item in data["items"]]

    async def job_for(doc, part, **arguments):
        created = await call("cam_create_job", doc_name=doc, model_names=[part], **arguments)
        job = created["reference"]["object"]
        mill = created["job"]["tool_controllers"][0]["reference"]["object"]
        await call("cam_edit_tool_controller", doc_name=doc, controller_name=mill, spindle_speed_rpm=10000,
                   horizontal_feed_mm_min=800, vertical_feed_mm_min=250)
        return job, mill

    async def segments_of(doc, job, level):
        with tempfile.TemporaryDirectory(prefix="camsim-nc-") as directory:
            target = Path(directory) / "program.nc"
            await call("cam_export_gcode", doc_name=doc, job_name=job, path=str(target))
            return cutting_segments(target.read_text(encoding="utf-8"), level)

    async def simulate(doc, job, **arguments):
        started = time.monotonic()
        data = await call("cam_check", doc_name=doc, job_name=job, simulate=True, **arguments)
        data["wall_s"] = round(time.monotonic() - started, 2)
        return data

    def brief(data):
        sim = data["simulation"]
        return {"resolution_mm": sim["resolution_mm"], "grid": sim["grid"], "moves": sim["moves"], "runtime_s": sim["runtime_s"],
                "removed_mm3": sim["removed_volume_mm3"], "left_max": sim["remaining_on_part"]["max_mm"],
                "left_mm3": sim["remaining_on_part"]["volume_mm3"], "gouge_max": sim["gouges"]["max_depth_mm"],
                "rapids": len(sim["rapid_through_material"])}

    # face milling a 60 x 40 block from 12 to 10 removes exactly 4800 mm3
    doc = (await mcp.read("create_document", name="SimFace"))["name"]
    part = await box(doc, length=60, width=40, height=10, name="Slab")
    job, mill = await job_for(doc, part, stock_kind="box", length_mm=60, width_mm=40, height_mm=12, origin_mm=[0, 0, 0])
    top = await faces(doc, part, geometry_type="plane", normal=[0, 0, 1])
    await call("cam_create_operation", doc_name=doc, job_name=job, kind="face", controller_name=mill,
               base=[{"object": part, "subelements": top}], step_over_percent=50)
    before = await call("inspect_document", doc_name=doc)
    data = await simulate(doc, job)
    assert await call("inspect_document", doc_name=doc) == before, "simulation must not change the document"
    results["face"] = brief(data)
    sim = data["simulation"]
    # FreeCAD's facing pattern leaves small slivers along the edges; the simulation must report exactly those
    left = sim["remaining_on_part"]
    close(sim["removed_volume_mm3"] + left["volume_mm3"], 4800, 0.01)
    close(left["volume_mm3"], 2.0 * left["area_above_tolerance_mm2"], 0.5)
    assert data["ok"] and sim["gouges"]["max_depth_mm"] == 0, sim
    radius = sim["tools"][0]["diameter_mm"] / 2
    segments = await segments_of(doc, job, 10.0)
    independent = uncut_area(segments, radius, 0, 0, 60, 40)
    close(left["area_above_tolerance_mm2"], independent, 0.5)
    for item in left["worst"]:
        x, y = item["point_mm"][:2]
        assert min(distance((x, y), a, b) for a, b in segments) > radius, (item, radius)
    results["face"].update(left_area_mm2=left["area_above_tolerance_mm2"], brute_force_mm2=round(independent, 2))
    assert sim["complete"] and not sim["rapid_through_material"] and not sim["skipped"], sim
    plain = await call("cam_check", doc_name=doc, job_name=job)
    assert "simulation" not in plain, plain
    assert (await mcp.failure("cam_check", doc_name=doc, job_name=job, resolution_mm=1))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_check", doc_name=doc, job_name=job, simulate=True, operations=["Nope"]))["code"] == "invalid_arguments"
    assert (await mcp.failure("cam_check", doc_name=doc, job_name=job, simulate=True, resolution_mm=0.02))["code"] == "limit_exceeded"

    # deliberately 1 mm too deep: a gouge of 1 mm wherever the facing tool cuts
    face_op = (await call("cam_inspect", doc_name=doc, job_name=job))["job"]["operations"][0]["reference"]["object"]
    edited = await call("cam_edit_operation", doc_name=doc, operation_name=face_op, final_depth_mm=9)
    assert edited["operation"]["toolpath"]["min_mm"][2] == 9, edited
    data = await simulate(doc, job)
    results["face_too_deep"] = brief(data)
    sim = data["simulation"]
    close(sim["gouges"]["max_depth_mm"], 1.0, 0.01)
    assert sim["gouges"]["area_mm2"] > 2300, sim["gouges"]
    worst = sim["gouges"]["worst"][0]
    assert worst["operation"] == face_op and abs(worst["point_mm"][2] - 9) < 0.01, worst
    assert not data["ok"] and "sim_gouge" in [item["code"] for item in data["issues"]], data["issues"]

    # pocket 20 x 20 x 4 with the 5 mm mill: the corners keep material of the tool radius
    doc = (await mcp.read("create_document", name="SimPocket"))["name"]
    plate = await box(doc, length=60, width=40, height=10, name="Plate")
    hollow = await box(doc, length=20, width=20, height=5, x=20, y=10, z=6, name="Recess")
    part = await cut(doc, plate, hollow, "PlateR")
    floor = await faces(doc, part, geometry_type="plane", normal=[0, 0, 1], position=[30, 20, 6])
    job, mill = await job_for(doc, part, margin_mm=0)
    await call("cam_create_operation", doc_name=doc, job_name=job, kind="pocket", controller_name=mill,
                         base=[{"object": part, "subelements": floor}], step_over_percent=40)
    data = await simulate(doc, job, resolution_mm=0.1)
    results["pocket"] = brief(data)
    sim = data["simulation"]
    radius = sim["tools"][0]["diameter_mm"] / 2
    corners = 4 * radius * radius * (1 - math.pi / 4)
    left = sim["remaining_on_part"]
    close(left["max_mm"], 4.0, 0.01)
    # FreeCAD's zigzag pocket without a wall pass leaves the corners and small scallops; compare with a brute force
    independent = uncut_area(await segments_of(doc, job, 6.0), radius, 20, 10, 40, 30)
    close(left["area_above_tolerance_mm2"], independent, 0.5)
    assert left["area_above_tolerance_mm2"] > corners - 0.5, (left, corners)
    for item in left["worst"]:
        x, y = item["point_mm"][:2]
        assert min(x - 20, 40 - x, y - 10, 30 - y) < radius, item
    assert data["ok"] and sim["gouges"]["max_depth_mm"] == 0, sim["gouges"]
    results["pocket"].update(left_area_mm2=left["area_above_tolerance_mm2"], brute_force_mm2=round(independent, 2),
                             four_corners_mm2=round(corners, 2))

    # contour, drill and thread mill: tool shapes, skipped operation, selection, dressup
    doc = (await mcp.read("create_document", name="SimHoles"))["name"]
    plate = await box(doc, length=60, width=40, height=10, name="Plate")
    bore = (await mcp.read("part_cylinder", doc_name=doc, radius=5, height=20, x=15, y=20, z=-5, name="Bore"))["name"]
    part = await cut(doc, plate, bore, "PlateB")
    wall = await faces(doc, part, geometry_type="cylinder", radius={"min": 4.9, "max": 5.1})
    bottom = await faces(doc, part, geometry_type="plane", normal=[0, 0, -1])
    job, mill = await job_for(doc, part, margin_mm=3)
    contour = (await call("cam_create_operation", doc_name=doc, job_name=job, kind="profile", controller_name=mill, side="Outside",
                          step_down_mm=5, base=[{"object": part, "subelements": bottom}]))["reference"]["object"]
    drill = (await call("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="drill", diameter_mm=6,
                        spindle_speed_rpm=3000, horizontal_feed_mm_min=300, vertical_feed_mm_min=100))["reference"]["object"]
    drilling = (await call("cam_create_operation", doc_name=doc, job_name=job, kind="drilling", controller_name=drill,
                           base=[{"object": part, "subelements": wall}], peck_depth_mm=3))["reference"]["object"]
    threader = (await call("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="thread-mill", diameter_mm=4,
                           spindle_speed_rpm=8000, horizontal_feed_mm_min=300, vertical_feed_mm_min=100))["reference"]["object"]
    thread = (await call("cam_create_operation", doc_name=doc, job_name=job, kind="thread_mill", controller_name=threader,
                         pitch_mm=1.5, base=[{"object": part, "subelements": wall}]))["reference"]["object"]
    data = await simulate(doc, job)
    results["holes"] = brief(data)
    sim = data["simulation"]
    assert [item["operation"] for item in sim["skipped"]] == [thread] and sim["operations"] == [contour, drilling], sim
    assert data["ok"] and sim["gouges"]["max_depth_mm"] == 0 and not sim["rapid_through_material"], (sim["gouges"], sim["rapid_through_material"])
    assert {item["shape"] for item in sim["tools"]} == {"endmill", "drill"}, sim["tools"]
    assert sim["remaining_outside_part"]["volume_mm3"] > 100, sim["remaining_outside_part"]
    assert (await mcp.failure("cam_check", doc_name=doc, job_name=job, simulate=True, operations=[thread]))["code"] == "unsupported_feature"
    only = (await simulate(doc, job, operations=[drilling]))["simulation"]
    assert only["operations"] == [drilling] and only["removed_volume_mm3"] < sim["removed_volume_mm3"], only
    tags = (await call("cam_add_dressup", doc_name=doc, operation_name=contour, kind="tags"))["reference"]["object"]
    dressed = (await simulate(doc, job))["simulation"]
    assert dressed["operations"] == [drilling, tags] or dressed["operations"] == [tags, drilling], dressed["operations"]
    assert dressed["removed_volume_mm3"] < sim["removed_volume_mm3"], "holding tags leave material"
    assert (await mcp.failure("cam_check", doc_name=doc, job_name=job, simulate=True, operations=[contour]))["code"] == "invalid_arguments"
    # a contour on the inside cuts into the part
    await call("cam_edit_operation", doc_name=doc, operation_name=contour, side="Inside")
    wrong = await simulate(doc, job)
    assert not wrong["ok"] and wrong["simulation"]["gouges"]["max_depth_mm"] > 9, wrong["simulation"]["gouges"]

    # ball-end surface finishing of a dome
    doc = (await mcp.read("create_document", name="SimDome"))["name"]
    base = await box(doc, length=40, width=40, height=5, name="Base")
    ball = (await mcp.read("part_sphere", doc_name=doc, radius=10, x=20, y=20, z=0, name="Ball"))["name"]
    part = (await mcp.read("boolean_fuse", doc_name=doc, obj_names=[base, ball], name="Dome"))["name"]
    job, mill = await job_for(doc, part, margin_mm=1)
    finisher = (await call("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="ballend", diameter_mm=4,
                           spindle_speed_rpm=10000, horizontal_feed_mm_min=800, vertical_feed_mm_min=200))["reference"]["object"]
    every = await faces(doc, part)
    await call("cam_create_operation", doc_name=doc, job_name=job, kind="surface", controller_name=finisher,
               base=[{"object": part, "subelements": every}], step_over_percent=20, sample_interval_mm=0.5)
    data = await simulate(doc, job)
    results["dome"] = brief(data)
    results["dome"]["voids_note"] = data["simulation"]["notes"]


async def gate(base, port):
    sys.path.insert(0, str(ROOT / "tests"))
    import live_addon_operations as ops

    results = {"core": run_core(ops.FREECAD)}
    print(json.dumps(results), flush=True)
    gui = ops.Gui("camsim", SimpleNamespace(addon=ROOT / "freecad_addon"), port, base)
    gui.start()
    try:
        gui.wait_ready()
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,cam") as mcp:
            await mcp.ok("connect", port=port)
            await checks(mcp, results)
        results["success"] = True
    finally:
        print(json.dumps(results), flush=True)
        gui.kill()
    return results


def main():
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    port = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9991
    with tempfile.TemporaryDirectory(prefix="freecad-camsim-", ignore_cleanup_errors=True) as directory:
        results = asyncio.run(gate(Path(directory), port))
    assert results.get("success"), results


if __name__ == "__main__":
    main()
