"""Machine element gate over the real MCP transport: springs and O-ring grooves, valves, and the further opt-in sets.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_machine_parts.py [--port 9991]
Other runtime: set FREECAD_TEST_EXE. Starts its own isolated FreeCAD GUI, raw Python disabled.
"""
import asyncio
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import gate_client  # noqa: E402
import live_addon_operations as ops  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9991
TOOLSETS = "all,cam,springs,valve,emotor,engine,woodwork,carpentry,steelwork,printing,laser"


async def failed(mcp, tool, **arguments):
    response = await mcp.call(tool, **arguments)
    assert gate_client.failed(response), (tool, arguments)
    return gate_client.envelope(response)["error"]


async def made(mcp, tool, **arguments):
    data, _ = await mcp.data(tool, **arguments)
    assert data.get("shape_valid", True), data
    return data


async def springs_and_seals(mcp, doc):
    calc, _ = await mcp.data("spring_design", wire_diameter=2, mean_diameter=16, active_coils=6, free_length=40, force1=50)
    assert abs(calc["rate_N_mm"] - 81500 * 16 / (8 * 16 ** 3 * 6)) < 1e-4, calc
    for kind in ("compression", "extension", "torsion"):
        spring = await made(mcp, "spring_create", doc_name=doc, wire_diameter=2, mean_diameter=16, active_coils=6, kind=kind)
    pressed = await made(mcp, "spring_create", doc_name=doc, wire_diameter=2, mean_diameter=16, active_coils=6, free_length=40)
    changed, _ = await mcp.data("part_regenerate", doc_name=doc, obj_name=pressed["name"], changes={"length": 30})
    listed = await mcp.read("list_objects", doc_name=doc)
    box = next(item for item in (listed["objects"] if isinstance(listed, dict) else listed) if item["name"] == pressed["name"])["bounding_box"]
    assert changed["name"] == pressed["name"] and abs(box["z_max"] - box["z_min"] - 30) < 0.2, box
    error = await failed(mcp, "spring_create", doc_name=doc, wire_diameter=2, mean_diameter=5, active_coils=6)
    assert error["code"] == "invalid_arguments", error

    groove, _ = await mcp.data("seal_design", cord_diameter=2, arrangement="shaft", diameter=20)
    assert abs(groove["groove_diameter"] - (20 - 2 * groove["groove_depth"])) < 1e-6, groove
    pin = await made(mcp, "part_cylinder", doc_name=doc, radius=10, height=30, x=100)
    cut = await made(mcp, "seal_groove_create", doc_name=doc, base_name=pin["name"], cord_diameter=2, arrangement="shaft",
                     diameter=20, position=[100, 0, 15])
    volume = (await mcp.read("inspect_object", doc_name=doc, obj_name=cut["name"]))["shape"]["volume"]
    removed = math.pi * (100 - (groove["groove_diameter"] / 2) ** 2) * groove["groove_width"]
    assert abs(math.pi * 100 * 30 - volume - removed) < 0.5, (volume, removed)
    return {"spring_volume_mm3": round(spring["volume"], 1), "groove": groove["ring"]}


async def valves(mcp, doc):
    calc, _ = await mcp.data("valve_design", dn=15, pressure_drop=1.0, closing_pressure=4)
    assert abs(calc["flow_m3_h"] - calc["kv_m3_h"]) < 1e-3 and calc["spring"]["free_length"] > 0, calc
    results = {}
    for index, kind in enumerate(("poppet", "ball")):
        valve = await made(mcp, "valve_create", doc_name=doc, dn=15, kind=kind, position=[0, 100 + 100 * index, 0])
        assert not valve["overlaps"] and valve["valve"]["free_area_mm2"] == 0, valve
        for opening in (0.5, 1.0, 0.0, 1.0):
            state, _ = await mcp.data("valve_set_opening", doc_name=doc, body_name=valve["name"], opening=opening)
            assert not state["overlaps"], state
        results[kind] = state["kv_m3_h"]
    return {"kv": results}


async def motors(mcp, doc):
    data, _ = await mcp.data("motor_data", size="NEMA23")
    assert len(data["holes"]) == 4 and data["pilot_diameter"] == 38.1, data
    volumes = {}
    for index, size in enumerate(("NEMA17", "NEMA23", "IEC71")):
        place = [index * 250, 400, 0]
        motor = await made(mcp, "motor_create", doc_name=doc, size=size, position=place)
        for style, travel in (("plate", 0), ("bracket", 8)):
            mount = await made(mcp, "motor_mount_create", doc_name=doc, size=size, style=style, slot_travel=travel,
                               position=place)
            clash, _ = await mcp.data("check_interference", first={"document": doc, "object": motor["name"]},
                                      second={"document": doc, "object": mount["name"]}, volume_tolerance=0.5)
            assert not clash["interference"], (size, style, clash)
        volumes[size] = round(motor["volume"])
    await made(mcp, "coupling_create", doc_name=doc, bore1=5, bore2=8, position=[0, 600, 0])
    return volumes


async def engine(mcp, doc):
    calc, _ = await mcp.data("crank_design", bore=80, stroke=70, rod_length=120, speed_rpm=3000, reciprocating_mass_kg=0.5)
    assert abs(calc["displacement_cm3"] - 351.86) < 0.01 and abs(calc["curve"][12]["piston_drop"] - 70) < 1e-6, calc
    made_crank = await made(mcp, "crank_create", doc_name=doc, bore=80, stroke=70, rod_length=120, position=[0, 900, 0])
    assert not made_crank["overlaps"], made_crank["overlaps"]
    turned, _ = await mcp.data("crank_set_angle", doc_name=doc, crank_name=made_crank["name"], angle=180, sweep=True)
    assert abs(turned["piston_drop"] - 70) < 1e-6 and not turned["collisions_over_a_turn"], turned
    cam, _ = await mcp.data("camshaft_design", base_radius=18, lift=9, rise_angle=70, fall_angle=70, roller_radius=8)
    await made(mcp, "camshaft_create", doc_name=doc, base_radius=18, lift=9, rise_angle=70, fall_angle=70, roller_radius=8,
               lobes=[{"position": 0, "phase": 0}, {"position": 30, "phase": 110}], position=[0, 1100, 0])
    safe, _ = await mcp.data("piston_valve_check", bore=80, stroke=70, rod_length=120, clearance_mm=9,
                             valves=[{"name": "intake", "opens": 350, "closes": 580, "lift": 9}])
    crash, _ = await mcp.data("piston_valve_check", bore=80, stroke=70, rod_length=120, clearance_mm=1,
                              valves=[{"name": "intake", "opens": 250, "closes": 480, "lift": 9}])
    assert safe["free"] and not crash["free"], (safe, crash)
    four = await made(mcp, "crank_inline_create", doc_name=doc, bore=80, stroke=70, rod_length=120, cylinders=4,
                      position=[400, 900, 0])
    assert len(four["parts"]) == 17 and not four["overlaps"] and four["phases"] == [0, 180, 180, 0], four
    turned, _ = await mcp.data("crank_set_angle", doc_name=doc, crank_name=four["name"], angle=90, sweep=True)
    assert not turned["overlaps"] and not turned["collisions_over_a_turn"], turned
    return {"pressure_angle": cam["maximum_pressure_angle"], "gap_mm": safe["valves"][0]["smallest_gap_mm"],
            "four_cm3": four["displacement_cm3"]}


async def woodwork(mcp, doc):
    plan, _ = await mcp.data("cabinet_design", width=600, height=720, depth=560, shelves=2, doors=1, plinth=100)
    assert plan["shelf_sag"]["long_term_mm"] > 0 and len(plan["panels"]) == 9, plan
    unit, _ = await mcp.data("cabinet_create", doc_name=doc, width=600, height=720, depth=560, shelves=1, doors=1,
                             plinth=100, position=[1000, 0, 0])
    report, _ = await mcp.data("cabinet_check", doc_name=doc, cabinet_name=unit["name"])
    assert report["ok"], report
    drawers, _ = await mcp.data("cabinet_create", doc_name=doc, width=600, height=720, depth=560, shelves=0, drawers=3,
                                position=[1800, 0, 0], name="Drawers")
    report, _ = await mcp.data("cabinet_check", doc_name=doc, cabinet_name=drawers["name"])
    assert report["ok"], report
    for kind, second in (("dowel", "side left"), ("cam", "side right")):
        await mcp.data("wood_joint", doc_name=doc, first_name=unit["panels"]["bottom"], second_name=unit["panels"][second],
                       kind=kind)
    for kind, second in (("tenon", "side left"), ("dovetail", "side right")):
        await mcp.data("wood_joint", doc_name=doc, first_name=unit["panels"]["top"], second_name=unit["panels"][second],
                       kind=kind)
    cuts, _ = await mcp.data("wood_cut_list", doc_name=doc, cabinet_name=unit["name"])
    assert sum(r["quantity"] for r in cuts["rows"]) == 8, cuts
    layout, _ = await mcp.data("wood_nesting", doc_name=doc, cabinet_name=unit["name"])
    assert layout["sheets"] >= 2, layout
    joined = (await mcp.read("create_document", name="Lamello"))["name"]
    box, _ = await mcp.data("cabinet_create", doc_name=joined, width=800, height=1200, depth=400, shelves=1, doors=1)
    for side in ("side left", "side right"):
        for board in ("top", "bottom"):
            slot, _ = await mcp.data("wood_joint", doc_name=joined, first_name=box["panels"][board],
                                     second_name=box["panels"][side], kind="biscuit")
            assert slot["count"] >= 1, slot
    report, _ = await mcp.data("cabinet_check", doc_name=joined, cabinet_name=box["name"])
    assert report["ok"] and report["holes"] > 50, report
    milling, _ = await mcp.data("wood_milling_create", doc_name=joined, cabinet_name=box["name"], thickness=18)
    assert len(milling["parts"]) == 6 and milling["holes"] > 50 and milling["operations"] >= 3, milling
    checked, _ = await mcp.data("cam_check", doc_name=joined, job_name=milling["job"])
    assert checked["ok"] and not checked["errors"], checked
    with tempfile.TemporaryDirectory() as folder:
        code, _ = await mcp.data("cam_export_gcode", doc_name=joined, job_name=milling["job"],
                                 path=str(Path(folder) / "sheet.nc"))
        assert code["files"], code
    plates = (await mcp.read("create_document", name="Plates"))["name"]
    await mcp.data("part_box", doc_name=plates, name="Plate", length=200, width=120, height=10)
    plate = (await mcp.read("list_objects", doc_name=plates))
    plate = (plate["objects"] if isinstance(plate, dict) else plate)[-1]["name"]
    metal, _ = await mcp.data("wood_milling_create", doc_name=plates, object_names=[plate], sheet_length=600, sheet_width=400,
                              feed_mm_min=400, plunge_mm_min=100, step_down=1)
    assert metal["operations"] == 1 and metal["thickness"] == 10, metal
    return {"sag_mm": plan["shelf_sag"]["long_term_mm"], "area_m2": cuts["area_m2"], "sheets": layout["sheets"],
            "milling_operations": milling["operations"], "milling_warnings": len(milling["warnings"])}


async def carpentry(mcp, doc):
    stair, _ = await mcp.data("stair_design", floor_height=2800, available_run=4500)
    assert stair["step_rule"] == 630 and stair["run"] <= 4500, stair
    weak, _ = await mcp.data("timber_check", span=8000, length=10000, pitch=35, rafter_height=100)
    assert weak["warnings"], weak
    frame, _ = await mcp.data("roof_frame_create", doc_name=doc, span=8000, length=10000, pitch=35, position=[0, -20000, 2600],
                           gable_thickness=300)
    assert frame["rafters"] == 28 and frame["volume_m3"] > 2 and len(frame["gable_walls"]) == 2, frame
    cuts, _ = await mcp.data("timber_list", doc_name=doc)
    assert abs(cuts["volume_m3"]) > 2, cuts
    built = (await mcp.read("create_document", name="Roofs"))["name"]
    roofs = {}
    for number_, (shape, extra) in enumerate((("gable", {"pitch": 45, "collar_height": 2400}), ("shed", {"pitch": 15}),
                                              ("hip", {"pitch": 40}), ("half_hip", {"pitch": 45, "gable_thickness": 300}),
                                              ("mansard", {"pitch": 65}), ("flat", {"pitch": 1.5}))):
        made_roof, _ = await mcp.data("roof_frame_create", doc_name=built, span=9000, length=11000, shape=shape,
                                      position=[0, 15000 * number_, 0], **extra)
        if shape == "gable":
            await mcp.data("roof_window_create", doc_name=built, frame_name=made_roof["name"], position=2000, side="left")
            for kind, position, side in (("shed", 5000, "left"), ("gable", 3000, "right")):
                await mcp.data("roof_dormer_create", doc_name=built, frame_name=made_roof["name"], position=position,
                               side=side, kind=kind)
        cover, _ = await mcp.data("roof_covering_create", doc_name=built, frame_name=made_roof["name"], insulation=160)
        assert cover["area_m2"] > 50, cover
        roofs[shape] = cover["area_m2"]
    stairs = (await mcp.read("create_document", name="Stairs"))["name"]
    flights = {}
    for number_, (shape, turn) in enumerate((("straight", "landing"), ("quarter_left", "winder"), ("half_right", "landing"))):
        built_stair, _ = await mcp.data("stair_create", doc_name=stairs, floor_height=2800, shape=shape, turn=turn,
                                        position=[8000 * number_, 0, 0])
        assert built_stair["stairwell_opening"] and built_stair["headroom_mm"] >= 2000, built_stair
        flights[shape] = built_stair["stairwell_opening"]
    rooms = [{"name": "living", "x": 0, "y": 0, "width": 5000, "depth": 4000},
             {"name": "kitchen", "x": 5000, "y": 0, "width": 3000, "depth": 4000},
             {"name": "bed", "x": 0, "y": 4000, "width": 4000, "depth": 3500},
             {"name": "bath", "x": 4000, "y": 4000, "width": 4000, "depth": 3500}]
    openings = [{"room": "living", "side": "south", "type": "window", "offset": 1200, "width": 2000},
                {"room": "living", "side": "east", "type": "door", "offset": 1500, "width": 900},
                {"room": "bed", "side": "south", "type": "door", "offset": 1000, "width": 900}]
    flat = (await mcp.read("create_document", name="Flat"))["name"]
    plan, _ = await mcp.data("floor_plan_create", doc_name=flat, rooms=rooms, openings=openings)
    assert len(plan["rooms"]) == 4 and len(plan["openings"]) == 3 and 50 < plan["floor_area_m2"] < 60, plan
    return {"stair": [stair["steps"], stair["going"]], "timber_m3": cuts["volume_m3"], "floor_area_m2": plan["floor_area_m2"],
            "roof_m2": roofs, "openings": flights}


async def steelwork(mcp, doc):
    hall = (await mcp.read("create_document", name="Steel"))["name"]

    async def member(profile, start, end, **extra):
        made_, _ = await mcp.data("steel_profile_create", doc_name=hall, profile=profile, start=start, end=end, **extra)
        return made_

    column = await member("HEA 160", [0, 0, 0], [0, 0, 3000])
    plate, _ = await mcp.data("steel_end_plate", doc_name=hall, member_name=column["name"])
    assert plate["bolts"] == 4 and not plate["warnings"], plate
    left = await member("IPE 200", [2000, 0, 0], [4000, 0, 0])
    right = await member("IPE 200", [4000, 0, 0], [6000, 0, 0])
    joint, _ = await mcp.data("steel_splice", doc_name=hall, first_name=left["name"], second_name=right["name"], bolt="M16")
    assert joint["bolts"] == 4 and len(joint["plates"]) == 2, joint
    post = await member("IPE 160", [0, 2000, 0], [0, 2000, 1500])
    beam = await member("IPE 160", [80, 2000, 0], [1580, 2000, 0])
    knee, _ = await mcp.data("steel_gusset", doc_name=hall, first_name=post["name"], second_name=beam["name"])
    assert knee["bolts"] == 4, knee
    for index, profile in enumerate(("HEB 100", "UPN 120", "SHS 80x4", "RHS 120x60x5", "CHS 88.9x4", "L 60x6", "FL 80x8")):
        await member(profile, [index * 500, 4000, 0], [index * 500, 5000, 0], miter_end=45)
    report, _ = await mcp.data("steel_check", doc_name=hall)
    assert report["ok"], report
    cuts, _ = await mcp.data("steel_cut_list", doc_name=hall)
    assert cuts["mass_kg"] > 100 and cuts["bolts"] == {"M12": 4, "M16": 8}, cuts
    return {"mass_kg": cuts["mass_kg"], "steel_problems": report["problems"]}


async def printing(mcp, doc):
    shop = (await mcp.read("create_document", name="Print"))["name"]
    await mcp.data("print_profile", doc_name=shop, profile="fdm_petg", build=[200, 200, 200])

    async def box(name, length, width, height, x=0):
        await mcp.data("part_box", doc_name=shop, name=name, length=length, width=width, height=height, x=x)
        return (await mcp.read("list_objects", doc_name=shop))[-1]["name"]

    thin = await box("Thin", 20, 0.5, 20)
    report, _ = await mcp.data("print_check", doc_name=shop, obj_name=thin)
    assert not report["ok"] and abs(report["smallest_wall"] - 0.5) < 0.01, report
    plate = await box("Plate", 40, 30, 10, 100)
    for kind, extra in (("heat_insert", {"size": "M3", "position": [110, 10, 10]}),
                        ("nut_pocket", {"size": "M4", "position": [130, 10, 10], "length": 12}),
                        ("bed_chamfer", {})):
        done, _ = await mcp.data("print_feature", doc_name=shop, obj_name=plate, kind=kind, **extra)
        plate = done["name"]
    hook, _ = await mcp.data("print_feature", doc_name=shop, obj_name=plate, kind="snap_hook", position=[105, 25, 10],
                             direction=[0, 0, 1])
    hinge, _ = await mcp.data("print_feature", doc_name=shop, obj_name=await box("Flap", 40, 20, 3, 200), kind="film_hinge",
                              position=[220, 10, 3], direction=[0, 0, -1], along=[0, 1, 0])
    assert abs(hinge["plate"] - 3) < 0.01, hinge
    fitted, _ = await mcp.data("print_fit", doc_name=shop, obj_name=plate, fit="slide")
    assert fitted["changed"] and all(c["type"] == "hole" for c in fitted["changed"]), fitted
    tall = await box("Tall", 30, 40, 300, 300)
    report, _ = await mcp.data("print_check", doc_name=shop, obj_name=tall)
    assert any("build volume" in p for p in report["problems"]), report
    turned, _ = await mcp.data("print_orient", doc_name=shop, obj_name=tall, load_direction=[0, 0, 1], apply=True)
    assert abs(turned["choices"][0]["load_across_layers"]) < 0.01, turned
    halves, _ = await mcp.data("print_split", doc_name=shop, obj_name=await box("Long", 300, 30, 20, 500), axis="x")
    assert len(halves["parts"]) == 2 and len(halves["dowels"]) == 2, halves
    keyed, _ = await mcp.data("print_split", doc_name=shop, obj_name=await box("Keyed", 200, 60, 20, 900), axis="x",
                              connector="dovetail")
    assert len(keyed["parts"]) == 2 and not keyed["dowels"] and keyed["dovetail"]["slide_axis"] == "z", keyed
    for kind in ("clearance", "holes", "overhang"):
        await mcp.data("print_calibration", doc_name=shop, kind=kind, position=[0, 100 + 60 * len(kind), 0])
    return {"wall": 0.5, "hook_strain": hook["strain"], "dowel_depth": halves["depth"]}


async def laser(mcp, doc):
    import tempfile
    shop = (await mcp.read("create_document", name="Laser"))["name"]
    await mcp.data("laser_profile", doc_name=shop, material="plywood_3")
    made_, _ = await mcp.data("laser_box_create", doc_name=shop, length=100, width=80, height=50)
    assert len(made_["plates"]) == 6, made_
    for plate in made_["plates"].values():
        report, _ = await mcp.data("laser_check", doc_name=shop, obj_name=plate)
        assert report["ok"], report
    engraved, _ = await mcp.data("laser_engrave", doc_name=shop, obj_name=made_["plates"]["front"], text="Kiste 1", height=10)
    assert not engraved["warnings"], engraved

    async def plate_(length, width, height, x, y, z):
        await mcp.data("part_box", doc_name=shop, name="P", length=length, width=width, height=height, x=x, y=y, z=z)
        return (await mcp.read("list_objects", doc_name=shop))[-1]["name"]

    floor = await plate_(100, 60, 3, 200, 0, 0)
    wall = await plate_(100, 3, 40, 200, 20, 3)
    joined, _ = await mcp.data("laser_tabs", doc_name=shop, first_name=wall, second_name=floor)
    assert joined["tabs"] >= 1, joined
    await mcp.data("laser_test_coupon", doc_name=shop, position=[400, 0, 0])
    folder = Path(tempfile.mkdtemp(prefix="laser-"))
    sizes = {}
    for suffix in ("dxf", "svg"):
        out, _ = await mcp.data("laser_export", doc_name=shop, path=str(folder / f"box.{suffix}"),
                                obj_names=list(made_["plates"].values()) + [floor, wall])
        text = Path(out["files"][0]).read_text()
        assert out["parts"] == 8 and out["engraved"] == 1 and ("ENGRAVE" if suffix == "dxf" else "#000000") in text and len(text) > 1000, out
        sizes[suffix] = len(text)
    assert "ENGRAVE" in Path(folder / "box.dxf").read_text()
    return {"finger": made_["finger"], "slot": joined["slot"], "files": sizes}


STEPS = [springs_and_seals, valves, motors, engine, woodwork, carpentry, steelwork, printing, laser]


async def run(base):
    gui = ops.Gui("machine", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    outcome = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS=TOOLSETS) as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Parts"))["name"]
            only = os.environ.get("MACHINE_STEPS")
            for step in STEPS:
                if not only or step.__name__ in only.split(","):
                    outcome[step.__name__] = await step(mcp, doc)
            saved = str(base / "parts.FCStd")
            await mcp.data("save_document_safe", doc_name=doc, path=saved)
            await mcp.data("close_document_safe", doc_name=doc)
            await mcp.read("open_document", path=saved)
            outcome["ok"] = True
    finally:
        gui.kill()
    return outcome


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-machine-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
