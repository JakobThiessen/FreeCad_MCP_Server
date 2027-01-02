"""Gear gate (opt-in toolset "gear") over the real MCP transport: calculation, single gears, meshing pairs, planetary set,
rolling check, regeneration, data table and drive wheels.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_gears.py [--port 9987]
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9987


async def failed(mcp, tool, **arguments):
    response = await mcp.call(tool, **arguments)
    assert gate_client.failed(response), (tool, arguments)
    return gate_client.envelope(response)["error"]


async def made(mcp, tool, **arguments):
    data, _ = await mcp.data(tool, **arguments)
    assert data.get("shape_valid", True), data
    return data


async def run(base):
    gui = ops.Gui("gear", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    outcome = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,gear") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Gears"))["name"]

            calc, _ = await mcp.data("gear_design", module=2.5, teeth1=25, teeth2=31, helix_angle=15, width=30, torque_nm=70)
            assert abs(calc["mesh"]["centre_distance"] - 2.5 * 56 / 2 / math.cos(math.radians(15))) < 1e-4, calc["mesh"]
            assert calc["strength"]["gears"][0]["root_safety"] > 1, calc["strength"]

            spur = await made(mcp, "gear_create", doc_name=doc, module=2, teeth=20, width=10, bore_diameter=10, keyway=True)
            assert abs(spur["gear"]["tip_diameter"] - 44) < 1e-6 and spur["gear"]["keyway"]["width"] == 3, spur["gear"]
            shape = (await mcp.read("inspect_object", doc_name=doc, obj_name=spur["name"]))["shape"]
            assert abs(shape["volume"] - spur["volume"]) < 1e-3, shape
            error = await failed(mcp, "gear_create", doc_name=doc, module=2, teeth=20, bore_diameter=40)
            assert error["code"] == "invalid_arguments" and "root circle" in error["message"], error

            await made(mcp, "gear_create", doc_name=doc, module=1.5, teeth=24, helix_angle=25, double_helical=True, width=16)
            await made(mcp, "gear_create", doc_name=doc, module=2, teeth=12, kind="rack")

            pairs = {}
            for label, arguments in (("spur", dict(teeth1=18, teeth2=40)), ("helical", dict(teeth1=25, teeth2=31, helix_angle=15)),
                                     ("centre", dict(teeth1=15, teeth2=31, centre_distance=47.0)),
                                     ("internal", dict(teeth1=18, teeth2=54, internal=True))):
                pair = await made(mcp, "gear_create_pair", doc_name=doc, module=2, width=10, backlash=0.05, **arguments)
                check, _ = await mcp.data("gear_check", doc_name=doc, gear1_name=pair["gear1"], gear2_name=pair["gear2"])
                assert check["fits"], (label, check)
                pairs[label] = check["largest_overlap_area_mm2"]
            # a wheel turned by half a pitch must be reported
            pose = await mcp.read("inspect_object", doc_name=doc, obj_name=pair["gear2"])
            await mcp.read("rotate_object", doc_name=doc, obj_name=pair["gear2"], axis_z=1, angle=180 / 54)
            check, _ = await mcp.data("gear_check", doc_name=doc, gear1_name=pair["gear1"], gear2_name=pair["gear2"])
            assert not check["fits"] and check["largest_overlap_area_mm2"] > 1, (pose, check)

            error = await failed(mcp, "gear_create_planetary", doc_name=doc, module=1.5, sun_teeth=18, planet_teeth=17, planets=3)
            assert "divisible" in error["message"], error
            planetary = await made(mcp, "gear_create_planetary", doc_name=doc, module=1.5, sun_teeth=18, planet_teeth=18,
                                   planets=3, width=8, backlash=0.05)
            assert planetary["ring_teeth"] == 54 and len(planetary["planets"]) == 3, planetary
            for planet in planetary["planets"]:
                for first, second in ((planetary["sun"], planet), (planet, planetary["ring"])):
                    check, _ = await mcp.data("gear_check", doc_name=doc, gear1_name=first, gear2_name=second)
                    assert check["fits"], (first, second, check)

            changed, _ = await mcp.data("part_regenerate", doc_name=doc, obj_name=spur["name"], changes={"teeth": 30})
            assert changed["name"] == spur["name"] and "z30" in changed["label"], changed
            table = await made(mcp, "gear_data_table", doc_name=doc, obj_name=spur["name"])
            assert ["Number of teeth z", "30", ""] in table["rows"], table

            wheels = {}
            for kind, arguments in (("sprocket", dict(teeth=17, chain="08B", bore_diameter=20, keyway=True)),
                                    ("pulley", dict(teeth=20, profile="gt2", bore_diameter=5)),
                                    ("spline_shaft", dict(teeth=14, module=1.5, width=20)),
                                    ("spline_hub", dict(teeth=14, module=1.5, width=20))):
                wheel = await made(mcp, "gear_create_wheel", doc_name=doc, kind=kind, **arguments)
                wheels[kind] = round(wheel["volume"], 1)

            saved = str(base / "gears.FCStd")
            await mcp.data("save_document_safe", doc_name=doc, path=saved)
            await mcp.data("close_document_safe", doc_name=doc)
            opened = await mcp.read("open_document", path=saved)
            again, _ = await mcp.data("gear_check", doc_name=opened["name"], gear1_name=planetary["sun"],
                                      gear2_name=planetary["planets"][0])
            assert again["fits"], again
            outcome = {"ok": True, "pairs_overlap_mm2": pairs, "ratios": planetary["ratios"], "wheel_volumes_mm3": wheels}
    finally:
        gui.kill()
    return outcome


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-gears-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
