"""Drivetrain gate (opt-in toolsets "drivetrain" and "gear") over the real MCP transport: calculation, bearing choice, shaft
geometry, a two shaft spur gearbox mounted and checked, wrong assemblies reported, regeneration, table, save and reopen.

Usage (host venv):  .venv\\Scripts\\python.exe -B tests\\live_drivetrain.py [--port 9989]
Other runtime: set FREECAD_TEST_EXE. Starts its own isolated FreeCAD GUI, raw Python disabled.
"""
import asyncio
import json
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

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 9989


def shaft(diameter, bearing, torque, mesh_angle, teeth, key_angle):
    """Circlip, bearing, spacer, wheel, collar, bearing, circlip."""
    return dict(
        segments=[{"diameter": diameter, "length": 36}, {"diameter": diameter + 8, "length": 8},
                  {"diameter": diameter, "length": 16}],
        features=[{"type": "circlip_groove", "position": 2, "side": "after"},
                  {"type": "keyway", "position": 17, "length": 18, "angle": key_angle},
                  {"type": "circlip_groove", "position": 56, "side": "before"},
                  {"type": "center_bore", "end": "both"}],
        supports=[{"position": 8, "bearing": bearing}, {"position": 50, "bearing": bearing}],
        loads=[{"type": "gear", "position": 26, "module": 2, "teeth": teeth, "angle": mesh_angle, "torque_nm": torque},
               {"type": "torque", "position": 0 if torque < 0 else 60}])


async def failed(mcp, tool, **arguments):
    response = await mcp.call(tool, **arguments)
    assert gate_client.failed(response), (tool, arguments)
    return gate_client.envelope(response)["error"]


async def run(base):
    gui = ops.Gui("drivetrain", SimpleNamespace(addon=ROOT / "freecad_addon"), PORT, base)
    gui.start()
    gui.wait_ready()
    outcome = {}
    try:
        async with ops.mcp_session(ROOT / "src", FREECAD_MCP_TOOLSETS="all,gear,drivetrain") as mcp:
            await mcp.ok("connect", port=PORT)
            doc = (await mcp.read("create_document", name="Gearbox"))["name"]
            first = shaft(20, "6004", -50, 0, 20, 0)
            second = shaft(25, "6005", 100, 180, 40, 175.5)  # the key angle sets the tooth phase of the wheel

            calc, _ = await mcp.data("shaft_design", speed_rpm=1450, **first)
            assert calc["lowest_safety"] > 1.5 and calc["bearings"][0]["life"]["life_hours"] > 1000, calc
            forces = calc["loads"][0]["force_N"]
            assert abs(abs(forces[1]) - 2500) < 1e-6, forces  # 50 Nm on a 40 mm pitch circle
            choice, _ = await mcp.data("bearing_select", bore_diameter=20, radial_load_n=3000, speed_rpm=1000, required_hours=1200)
            assert choice["recommended"] == "6204", choice
            error = await failed(mcp, "shaft_design", **dict(first, loads=[{"type": "torque", "position": 0, "torque_nm": 5}]))
            assert "add up to" in error["message"], error

            names, shafts = [], []
            for index, (layout, position) in enumerate(((first, [0, 0, 0]), (second, [60, 0, 0]))):
                made, _ = await mcp.data("shaft_create", doc_name=doc, position=position, **layout)
                assert made["shape_valid"] and made["shaft"]["length"] == 60, made
                shafts.append(made["name"])
                wheel, _ = await mcp.data("gear_create", doc_name=doc, module=2, teeth=20 * (index + 1), width=20,
                                          bore_diameter=20 + 5 * index, keyway=True)
                names.append(wheel["name"])
                mounted, _ = await mcp.data("shaft_mount", doc_name=doc, shaft_name=made["name"],
                                            parts=[{"obj_name": wheel["name"], "position": 16}],
                                            spacers=[{"position": 14, "length": 2, "outer_diameter": 20 + 5 * index + 6}])
                roles = sorted(item["role"] for item in mounted["mounted"])
                assert roles == ["bearing", "bearing", "circlip", "circlip", "key", "part", "spacer"], roles
                report, _ = await mcp.data("shaft_check", doc_name=doc, shaft_name=made["name"])
                assert report["ok"] and not report["warnings"], report
            mesh, _ = await mcp.data("gear_check", doc_name=doc, gear1_name=names[0], gear2_name=names[1])
            assert mesh["fits"], mesh

            # a missing retaining ring and a wheel that sits on the collar are reported
            report, _ = await mcp.data("shaft_check", doc_name=doc, shaft_name=shafts[0])
            ring = next(p["name"] for p in report["parts"] if p["role"] == "circlip")
            await mcp.data("delete_object", doc_name=doc, obj_name=ring)
            report, _ = await mcp.data("shaft_check", doc_name=doc, shaft_name=shafts[0])
            assert not report["ok"] and any("nothing holds it" in p for p in report["problems"]), report
            await mcp.data("undo", doc_name=doc)
            pose, _ = await mcp.data("shaft_mount", doc_name=doc, shaft_name=shafts[0], bearings=False, circlips=False,
                                     keys=False, parts=[{"obj_name": names[0], "position": 30}])
            report, _ = await mcp.data("shaft_check", doc_name=doc, shaft_name=shafts[0])
            assert not report["ok"] and any("smaller than" in p for p in report["problems"]), report
            await mcp.data("shaft_mount", doc_name=doc, shaft_name=shafts[0], bearings=False, circlips=False, keys=False,
                           parts=[{"obj_name": names[0], "position": 16}])

            longer = [dict(s) for s in first["segments"]]
            longer[-1]["length"] = 20
            changed, _ = await mcp.data("part_regenerate", doc_name=doc, obj_name=shafts[0], changes={"segments": longer})
            assert changed["name"] == shafts[0] and "64" in changed["label"], changed
            report, _ = await mcp.data("shaft_check", doc_name=doc, shaft_name=shafts[0])
            assert report["ok"], report
            table, _ = await mcp.data("shaft_data_table", doc_name=doc, shaft_name=shafts[0])
            assert any(row[0] == "Keyway DIN 6885" for row in table["rows"]) and any(row[2] == "j6" or row[2] == "k6"
                                                                                  for row in table["rows"]), table

            spline, _ = await mcp.data("shaft_create", doc_name=doc, position=[0, 80, 0],
                                       segments=[{"diameter": 20, "length": 30},
                                                 {"diameter": 22.5, "length": 25, "spline": {"module": 1.5, "teeth": 14}}],
                                       features=[{"type": "relief", "position": 30}])
            assert spline["shape_valid"], spline
            hollow, _ = await mcp.data("shaft_create", doc_name=doc, position=[0, 140, 0], bore_diameter=10,
                                       segments=[{"diameter": 30, "length": 50}, {"diameter": 24, "length": 30}])
            assert hollow["shape_valid"], hollow

            saved = str(base / "gearbox.FCStd")
            await mcp.data("save_document_safe", doc_name=doc, path=saved)
            await mcp.data("close_document_safe", doc_name=doc)
            opened = await mcp.read("open_document", path=saved)
            again, _ = await mcp.data("shaft_check", doc_name=opened["name"], shaft_name=shafts[1])
            assert again["ok"], again
            picture = os.environ.get("DRIVETRAIN_PICTURE")
            if picture:
                await mcp.call("screenshot", doc_name=opened["name"], path=picture)
            outcome = {"ok": True, "lowest_safety": calc["lowest_safety"],
                       "deflection_mm": calc["maximum_deflection"]["mm"]}
    finally:
        gui.kill()
    return outcome


def main():
    with tempfile.TemporaryDirectory(prefix="freecad-drivetrain-", ignore_cleanup_errors=True) as directory:
        outcome = asyncio.run(run(Path(directory)))
    print(json.dumps(outcome, indent=2))
    sys.exit(0 if outcome.get("ok") else 1)


if __name__ == "__main__":
    main()
