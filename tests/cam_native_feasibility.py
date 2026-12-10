"""Stage 13a native feasibility gate: CAM job + profile operation + GRBL post vs. known contour.

Run headless in its own process (never the user's GUI session):

    freecadcmd.exe tests/cam_native_feasibility.py

Exits non-zero on failure. Uses the FreeCAD CAM/Path API directly; this is a runtime probe, not an MCP workflow.
Prints one CAM13A line with the facts that decide the contract (module, version, GRBL post availability, G-code bounding box).
G-code produced here is an observation about the modelled job, not machine-checked.
"""
import json
import re
import sys
import traceback

import FreeCAD
import Part  # noqa: F401

L, B, H = 60.0, 40.0, 10.0          # mm, stock/model block
TOOL_D = 6.0                         # mm endmill
TOLERANCE = 0.05                     # mm on G-code bounding box


def _gcode_bbox(gcode):
    """Min/max of X, Y, Z over G0/G1/G2/G3 moves (absolute G90)."""
    low, high = {}, {}
    for line in gcode.splitlines():
        if not re.match(r"\s*G0?[0123]\b", line):
            continue
        for axis, value in re.findall(r"([XYZ])(-?\d+\.?\d*)", line):
            number = float(value)
            low[axis] = min(low.get(axis, number), number)
            high[axis] = max(high.get(axis, number), number)
    return low, high


def _make_job(doc):
    import Path.Main.Job as PathJob
    box = doc.addObject("Part::Box", "Box")
    box.Length, box.Width, box.Height = L, B, H
    doc.recompute()
    job = PathJob.Create("Job", [box], None)
    job.PostProcessor = "grbl"
    job.PostProcessorOutputFile = ""
    doc.recompute()
    return box, job


def _make_profile(doc, box, job):
    import Path.Op.Profile as PathProfile
    op = PathProfile.Create("Profile")
    op.Base = [(box, ["Face5"])]          # bottom face (z=0): final depth 0, start depth from stock top
    op.Side = "Outside"
    op.StepDown = FreeCAD.Units.Quantity("5 mm")
    op.FinalDepth = FreeCAD.Units.Quantity("0 mm")
    job.Proxy.addOperation(op)
    doc.recompute()
    return op


def main() -> int:
    facts = {"version": list(FreeCAD.Version()[:3]), "gui": bool(FreeCAD.GuiUp)}
    doc = FreeCAD.newDocument("cam13a")
    try:
        import CAM  # noqa: F401
        import Path
        facts["module"] = "CAM"
        facts["path_module"] = bool(Path)
        box, job = _make_job(doc)
        op = _make_profile(doc, box, job)
        facts["operation_valid"] = bool(op.isValid())
        toolpath = op.Path
        facts["commands"] = len(toolpath.Commands)
        assert facts["commands"] > 0, "profile produced an empty toolpath"
        controllers = [o for o in doc.Objects if o.TypeId == "Path::FeaturePython" and o.Name.startswith("TC")]
        facts["tool_controllers"] = len(controllers)

        from Path.Post.Processor import PostProcessorFactory
        post = PostProcessorFactory.get_post_processor(job, "grbl")
        assert post is not None, "grbl post processor not available"
        sections = post.export()
        gcode = "\n".join(text for _, text in sections) if sections else ""
        facts["gcode_lines"] = len(gcode.splitlines())
        assert "G1" in gcode or "G01" in gcode, "no cutting moves in G-code"
        low, high = _gcode_bbox(gcode)
        facts["gcode_bbox"] = {"min": low, "max": high}
        # Outside profile with 6 mm endmill: X/Y extent = block + one tool radius each side (+/- tolerance); Z min <= 0.
        radius = TOOL_D / 2.0
        expected_x = (-radius, L + radius)
        expected_y = (-radius, B + radius)
        tool = job.Tools.Group[0].Tool
        diameter = float(tool.Diameter.getValueAs("mm")) if hasattr(tool, "Diameter") else None
        facts["tool_diameter_mm"] = diameter
        if diameter:
            radius = diameter / 2.0
            expected_x = (-radius, L + radius)
            expected_y = (-radius, B + radius)
        assert abs(low["X"] - expected_x[0]) <= TOLERANCE and abs(high["X"] - expected_x[1]) <= TOLERANCE, (low, high, expected_x)
        assert abs(low["Y"] - expected_y[0]) <= TOLERANCE and abs(high["Y"] - expected_y[1]) <= TOLERANCE, (low, high, expected_y)
        assert low["Z"] <= 0.0 + TOLERANCE, low
        facts["result"] = "pass"
    except Exception as error:   # noqa: BLE001 - gate must report every failure
        facts["result"] = "fail"
        facts["error"] = f"{type(error).__name__}: {error}"
        traceback.print_exc()
    finally:
        FreeCAD.closeDocument(doc.Name)
    print("CAM13A " + json.dumps(facts), flush=True)
    return 0 if facts.get("result") == "pass" else 1


code = main()
if code:
    sys.exit(code)
print("CAM13A_PASS")
