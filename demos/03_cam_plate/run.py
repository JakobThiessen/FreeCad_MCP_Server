"""Demo 3: a milled plate, from the model to GRBL G-code. See README.md.

The G-code is not machine-checked. Verify tools, feeds, clamping and the toolpath before running it on a machine.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402


async def demo(cad):
    doc = (await cad("create_document", name="Demo_Plate"))["name"]

    cad.step("plate 100 x 60 x 10 mm, four holes in the corners, one pocket")
    body = (await cad("partdesign_body", doc_name=doc, name="Plate"))["name"]
    sketch = (await cad("create_sketch", doc_name=doc, body_name=body, name="Outline", plane="XY"))["name"]
    await cad("sketch_add_profile", doc_name=doc, sketch_name=sketch, name="Outline",
              profile={"kind": "rectangle", "width": 100, "height": 60, "corner_radius": 5})
    plate = (await cad("partdesign_pad", doc_name=doc, sketch_name=sketch, length=10, name="Stock10"))["name"]
    top = await cad.select(doc, plate, "face", geometry_type="plane", normal=[0, 0, 1])
    holes = (await cad("partdesign_hole_pattern", doc_name=doc, face_selection=top, diameter=6, through_all=True,
                       pattern={"kind": "corners", "inset": 8}, name="Holes"))["name"]
    top = await cad.select(doc, holes, "face", geometry_type="plane", normal=[0, 0, 1])
    part = (await cad("partdesign_face_feature", doc_name=doc, face_selection=top, operation="cutout", depth=4,
                      shape={"kind": "rectangle", "width": 56, "height": 30, "corner_radius": 4}, name="Pocket"))["name"]

    await cad.picture(doc, "plate.png")

    cad.step("CAM job with a 5 mm end mill and a 6 mm drill")
    job = (await cad("cam_create_job", doc_name=doc, model_names=[body], name="PlateJob", post="grbl"))["reference"]["object"]
    # a new job already has one 5 mm end mill; give it a name and feeds instead of adding a second one
    mill = (await cad("cam_inspect", doc_name=doc, job_name=job))["job"]["tool_controllers"][0]["reference"]["object"]
    await cad("cam_edit_tool_controller", doc_name=doc, controller_name=mill, name="Mill 5 mm", spindle_speed_rpm=12000,
              horizontal_feed_mm_min=600, vertical_feed_mm_min=200)
    drill = (await cad("cam_create_tool_controller", doc_name=doc, job_name=job, tool_type="drill", diameter_mm=6,
                       name="Drill 6 mm", spindle_speed_rpm=4000, horizontal_feed_mm_min=300,
                       vertical_feed_mm_min=100))["reference"]["object"]

    cad.step("three operations, chosen by geometry: pocket, drilling, outside contour with holding tags")

    async def faces(**filters):
        data = await cad("list_subelements", doc_name=doc, obj_name=part, kind="face", filters=filters)
        return [{"object": body, "subelements": [item["selection"]["subelement"] for item in data["items"]]}]

    floor = await faces(geometry_type="plane", normal=[0, 0, 1], position=[0, 0, 6])
    walls = await faces(geometry_type="cylinder", radius={"min": 2.9, "max": 3.1})
    bottom = await faces(geometry_type="plane", normal=[0, 0, -1])
    await cad("cam_create_operation", doc_name=doc, job_name=job, kind="pocket", controller_name=mill, base=floor,
              step_down_mm=2, name="PocketOp")
    await cad("cam_create_operation", doc_name=doc, job_name=job, kind="drilling", controller_name=drill, base=walls,
              peck_depth_mm=4, name="DrillOp")
    contour = (await cad("cam_create_operation", doc_name=doc, job_name=job, kind="profile", controller_name=mill, base=bottom,
                         side="Outside", step_down_mm=2.5, name="ContourOp"))["reference"]["object"]
    await cad("cam_add_dressup", doc_name=doc, operation_name=contour, kind="tags", width_mm=6, height_mm=2)

    cad.step("check, export for GRBL, read the G-code back")
    checked = await cad("cam_check", doc_name=doc, job_name=job)
    if not checked["ok"]:
        raise _demo.DemoError(f"cam_check: {checked}")
    exported = await cad("cam_export_gcode", doc_name=doc, job_name=job, path=cad.path("plate.nc"))
    analysis = exported["analysis"]
    await cad("recompute_document", doc_name=doc)
    await cad.picture(doc, "toolpaths.png", view="isometric", objects=[body, job])
    await cad("save_document_safe", doc_name=doc, path=cad.path("plate.FCStd"))

    low, high = analysis["cutting_bounding_box_mm"]["min"], analysis["cutting_bounding_box_mm"]["max"]
    print(f"  G-code: {analysis['lines']} lines, cutting path {analysis['cutting_length_mm'] / 1000:.1f} m, "
          f"about {analysis['estimated_cutting_time_s'] / 60:.0f} minutes of cutting")
    print(f"  cutting area: X {low[0]:.1f} .. {high[0]:.1f}, Y {low[1]:.1f} .. {high[1]:.1f}, Z {low[2]:.1f} .. {high[2]:.1f} mm")
    print("  GRBL cannot change tools, so there is one program per tool. Change the tool and set Z zero again before each:")
    for item in exported["files"]:
        print(f"    {Path(item['path']).name}: {item.get('tool', 'all')} ({', '.join(item.get('operations', []))})")
    print("  Not machine-checked: verify it before running it on a machine.")


if __name__ == "__main__":
    _demo.run(demo, "Demo 3: milled plate to G-code", toolsets="all,cam")
