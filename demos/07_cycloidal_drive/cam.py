"""GRBL milling programs for the disc, the ring and the inner side of the plate.

The G-code is not machine-checked. Verify tools, feeds, clamping and the toolpath before running it on a machine.

Common to all programs
- Work zero: X0 Y0 = part axis, Z0 = lower face of the finished part (measured on the backing plate).
- The part lies on an aluminium backing plate that may be cut. The stock of each job therefore reaches a little below the real
  blank (``into_backing``): cam_check then reports every cut that would go deeper than allowed.
- Two jobs per part where the clamping changes in between: first the holes with clamps at the rim of the blank, then the contour
  with screws through the holes just made. So the contour needs no holding tags, which would leave marks on a precise edge.
- GRBL cannot change tools: every tool is a program of its own; touch off Z again after each change.
- Spindle speeds stay at or below 10000 1/min. Feeds assume carbide end mills, a stiff bench-top mill and coolant or air.
"""
import sys
from math import hypot
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import _demo  # noqa: E402
import design as d  # noqa: E402
from parts import SCREW_CIRCLE  # noqa: E402

R = 100.0        # half the side of the area that is checked
GRIND = 0.2      # disc: left on every bore and contour for grinding or hard milling after case hardening (58+2 HRC)
THICKNESS = 8.0  # disc
FACE_GRIND = 0.2  # disc: left on each flat face for the same reason, blank 8.4 thick


class Job:
    """One clamping: a CAM job with its tools and operations."""

    def __init__(self, cad, doc, part):
        self.cad, self.doc, self.part, self.cuts = cad, doc, part, []

    async def start(self, name, stock, screws=0.0):
        """``screws``: height of clamping screws on the part; rapid moves stay above them."""
        made = await self.cad("cam_create_job", doc_name=self.doc, model_names=[self.part], name=name, post="grbl",
                              safe_height_offset_mm=screws + 3, clearance_height_offset_mm=screws + 5, **stock)
        self.job, self.name, self.stock = made["reference"]["object"], name, stock
        found = await self.cad("cam_inspect", doc_name=self.doc, job_name=self.job)
        self.spare = found["job"]["tool_controllers"][0]["reference"]["object"]   # every job starts with one 5 mm end mill
        return self

    async def tool(self, name, kind, diameter, flutes, speed, feed, plunge):
        values = dict(name=name, flutes=flutes, spindle_speed_rpm=speed, horizontal_feed_mm_min=feed, vertical_feed_mm_min=plunge)
        if self.spare and kind == "endmill":
            controller, self.spare = self.spare, None
            await self.cad("cam_edit_tool_controller", doc_name=self.doc, controller_name=controller, diameter_mm=diameter, **values)
            return controller
        made = await self.cad("cam_create_tool_controller", doc_name=self.doc, job_name=self.job, tool_type=kind,
                              diameter_mm=diameter, **values)
        return made["reference"]["object"]

    async def cut(self, name, kind, tool, faces, leave=0.0, ramp=None, **options):
        """One operation; ``leave`` = material left on the contour, ``ramp`` = entry angle against the surface
        instead of a straight plunge."""
        self.cuts.append((name, kind, tool, faces, leave, options))
        return await self.operation(self.job, name, kind, tool, faces, leave, ramp, options)

    async def operation(self, job, name, kind, tool, faces, leave, ramp, options, part=None):
        made = await self.cad("cam_create_operation", doc_name=self.doc, job_name=job, kind=kind, controller_name=tool, name=name,
                              base=[{"object": part or self.part, "subelements": faces}], **options)
        operation = made["reference"]["object"]
        values = {"OffsetExtra": {"value": leave, "unit": "mm"}} if leave else {}   # the CAM tools have no field for an allowance
        if kind == "helix":
            values["StartSide"] = "Inside"   # from the middle outwards; only this gives counter-clockwise turns = climb milling
        if values:
            await self.cad("set_properties", doc_name=self.doc, obj_name=operation, values=values)
        if ramp:
            entry = await self.cad("cam_add_dressup", doc_name=self.doc, operation_name=operation, kind="ramp_entry", method="RampMethod1",
                                   angle_deg=90.0 - ramp)   # FreeCAD measures this angle from the tool axis: 87 is a flat 3 degree ramp
            await self.cad("set_properties", doc_name=self.doc, obj_name=entry["reference"]["object"], values={
                "UseStartDepth": True, "DressupStartDepth": {"value": options["start_depth_mm"], "unit": "mm"}})   # no ramp in the air
        return operation

    async def gouge_by_parts(self, quarters, model):
        """Gouge test operation by operation (four holes at a time), each as one layer down to the full depth, contours optionally in quarters.

        All layers follow the same line and the tool at the deepest one covers the others. The complete job in one call takes well over 30 s,
        during which FreeCAD does not answer. ``model``: a simpler piece of the part that contains everything within reach."""
        names = {}
        if model:
            found = [await self.cad("list_subelements", doc_name=self.doc, obj_name=item, kind="face", limit=256,
                                    filters={"geometry_type": "cylinder"}) for item in (self.part, model)]
            keys = [{tuple(round(value, 2) for value in (*item["position"], item["radius"])): item["selection"]["subelement"]
                     for item in data["items"]} for data in found]
            names = {face: keys[1][key] for key, face in keys[0].items() if key in keys[1]}
        made = await self.cad("cam_create_job", doc_name=self.doc, model_names=[model or self.part], name=f"{self.name}Test", **self.stock)
        test = made["reference"]["object"]
        found = await self.cad("cam_inspect", doc_name=self.doc, job_name=test)
        mill = found["job"]["tool_controllers"][0]["reference"]["object"]
        tools = {item["reference"]["object"]: item["tool"]["diameter_mm"] for item in
                 (await self.cad("cam_inspect", doc_name=self.doc, job_name=self.job))["job"]["tool_controllers"]}
        for name, kind, tool, faces, leave, options in [
                (*cut[:3], cut[3][first:first + 4], *cut[4:]) for cut in self.cuts for first in range(0, len(cut[3]), 4)]:
            await self.cad("cam_edit_tool_controller", doc_name=self.doc, controller_name=mill, spindle_speed_rpm=1000,
                           horizontal_feed_mm_min=100, vertical_feed_mm_min=100, diameter_mm=tools[tool])
            options = {key: value for key, value in options.items() if key != "peck_depth_mm"}
            if "step_down_mm" in options:
                options["step_down_mm"] = 100.0
            operation = await self.operation(test, name, kind, mill, [names.get(face, face) for face in faces], leave, None, options, model)
            clip = None
            for region in ([[-R, -R, 0, 0], [0, -R, R, 0], [0, 0, R, R], [-R, 0, 0, R]] if quarters and kind == "profile" else [None]):
                if region and clip:
                    await self.cad("cam_edit_dressup", doc_name=self.doc, dressup_name=clip, region_mm=region)
                elif region:
                    clip = (await self.cad("cam_add_dressup", doc_name=self.doc, operation_name=operation, kind="boundary",
                                           region_mm=region))["reference"]["object"]
                checked = await self.cad("cam_check", doc_name=self.doc, job_name=test, gouge=True)
                bad = [issue for issue in checked["issues"] if "gouge" in issue["code"] or issue["severity"] == "error"]
                if bad:
                    raise _demo.DemoError(f"cam_check of {self.name}, {name}, region {region}: {bad}")
            await self.remove(operation)
        await self.remove(test)

    async def remove(self, name):
        plan = await self.cad("cam_delete", doc_name=self.doc, obj_name=name)
        await self.cad("cam_delete", doc_name=self.doc, obj_name=name, confirmed_objects=plan["would_delete"])

    async def finish(self, file, by_parts=False, quarters=False, model=None):
        """Check with gouge test, export, compare the written code with the job; returns one row for the summary."""
        if self.spare:   # a job without end mill
            await self.remove(self.spare)
        checked = await self.cad("cam_check", doc_name=self.doc, job_name=self.job, gouge=not by_parts)
        findings = [issue for issue in checked["issues"] if issue["code"] != "operation_wrapped"]
        if findings:
            raise _demo.DemoError(f"cam_check of {self.name}: {findings}")
        if by_parts:
            await self.gouge_by_parts(quarters, model)
        exported = await self.cad("cam_export_gcode", doc_name=self.doc, job_name=self.job, path=self.cad.path(file), overwrite=True)
        analysis = exported["analysis"]
        low, high = (analysis["cutting_bounding_box_mm"][key] for key in ("min", "max"))
        await self.cad("recompute_document", doc_name=self.doc)
        await self.cad.picture(self.doc, Path(file).stem + ".png", objects=[self.part, self.job])
        print(f"  {self.name}: X {low[0]:.2f}..{high[0]:.2f}, Y {low[1]:.2f}..{high[1]:.2f}, Z {low[2]:.2f}..{high[2]:.2f} mm, "
              f"{analysis['cutting_length_mm'] / 1000:.1f} m cut, about {analysis['estimated_cutting_time_s'] / 60:.0f} min")
        for item in exported["files"]:
            print(f"    {Path(item['path']).name}: {', '.join(item.get('operations', ['all']))}")
        return {"job": self.name, "analysis": analysis, "files": exported["files"]}


async def blank(cad, doc, body, name):
    """The finished part alone in a new document, passed on as STEP like to a workshop; returns (document, part)."""
    step = cad.path(f"{name}.step")
    await cad("export_step", doc_name=doc, path=step, obj_names=[body])
    work = (await cad("create_document", name=f"CAM_{name}"))["name"]
    part = (await cad("exchange_import", doc_name=work, path=step, format="step"))["objects"][0]["reference"]["object"]
    return work, part


async def cylinders(cad, doc, part, radius, circle=None):
    """Names of all hole faces with this radius, optionally only those whose axes lie on a circle of radius ``circle``."""
    found = await cad("list_subelements", doc_name=doc, obj_name=part, kind="face", limit=256,
                      filters={"geometry_type": "cylinder", "radius": {"min": radius - 0.005, "max": radius + 0.005}})
    return [item["selection"]["subelement"] for item in found["items"]
            if circle is None or abs(hypot(*item["position"][:2]) - circle) < 0.1]


async def lower_face(cad, doc, part, z=0.0):
    found = await cad("list_subelements", doc_name=doc, obj_name=part, kind="face", filters={"geometry_type": "plane", "normal": [0, 0, -1]})
    return [item["selection"]["subelement"] for item in found["items"] if abs(item["position"][2] - z) < 0.01]


def box(size, thickness, below, into_backing):
    return {"stock_kind": "box", "length_mm": size, "width_mm": size, "height_mm": thickness + into_backing,
            "origin_mm": [-size / 2, -size / 2, -below - into_backing]}


async def rim(cad, doc, part, radius, z):
    """The circular edge of this radius at height z, as a list for ``Job.cut``."""
    edge = await cad.select(doc, part, "edge", geometry_type="circle", position=[0, 0, z],
                            radius={"min": radius - 0.005, "max": radius + 0.005})
    return [edge["subelement"]]


async def disc(cad, doc, body):
    """Disc, 16MnCr5 as delivered (about 550 N/mm2), SOFT machining before case hardening.

    The program leaves GRIND = 0.2 mm on the bearing seat, the six holes and the lobes. The part is finished after hardening: faces to
    8 (0/-0.02), seat d32 M7 and 6x d10.6 H8 in one clamping, contour ground or milled with CBN (profile of a line 0.02).

    Clamping 1: blank 110 x 110 x 8.4 with four clamps in the corners, holes only.
    Clamping 2: M8 screws with washers d14 through at least three of the d10.2 holes into the backing plate, X/Y zero taken from the
    seat d31.6; the clamps stay on the frame. The screw heads may be 10 mm high.
    The 5 mm cutter fits: the narrowest hollow of the finished contour has a radius of 3.55 mm, with the allowance 3.35 mm.
    """
    work, part = await blank(cad, doc, body, "Disc")
    top, through = THICKNESS + FACE_GRIND, -FACE_GRIND - 0.3
    stock = box(110, THICKNESS + 2 * FACE_GRIND, FACE_GRIND, 0.5)

    holes = await Job(cad, work, part).start("DiscHoles", stock)
    # vc = 120 m/min gives 6400 1/min; fz = 0.02 mm with 4 flutes: 500 mm/min. 6 mm instead of 5: FreeCAD's helix would leave only
    # 0.1 of the 0.2 mm in the small holes if their radius were larger than the tool diameter
    mill = await holes.tool("End mill 6 Z4", "endmill", 6.0, 4, 6400, 500, 150)
    spot = await holes.tool("Drill 1.5", "drill", 1.5, 2, 5000, 100, 100)   # HSS, vc = 24 m/min, 0.02 mm per turn
    depth = {"start_depth_mm": top, "final_depth_mm": through}
    # first a hole d11 in the middle: with an allowance the helix of the seat starts 0.2 mm outside the centre and would leave a thin spike
    await holes.cut("SeatCentre", "helix", mill, await cylinders(cad, work, part, 16.0), 10.5, step_down_mm=0.8, **depth)
    await holes.cut("SeatD31_6", "helix", mill, await cylinders(cad, work, part, 16.0), GRIND, step_down_mm=0.8, **depth)
    await holes.cut("PinHolesD10_2", "helix", mill, await cylinders(cad, work, part, d.OUT_HOLE / 2), GRIND, step_down_mm=0.5, **depth)
    await holes.cut("AssemblyMark", "drilling", spot, await cylinders(cad, work, part, 0.75), start_depth_mm=top, final_depth_mm=7.5)

    contour = await Job(cad, work, part).start("DiscContour", stock, screws=10)
    # vc = 120 m/min, fz = 0.02 mm in the full slot, 1 mm (0.2 x D) per pass
    rough = await contour.tool("End mill 5 Z4 rough", "endmill", 5.0, 4, 7600, 600, 150)
    # new cutter only for the last 0.2 mm: vc = 140 m/min, fz = 0.025 mm; full depth in two steps
    fine = await contour.tool("End mill 5 Z4 finish", "endmill", 5.0, 4, 8900, 900, 200)
    face = await lower_face(cad, work, part)
    await contour.cut("LobesRough", "profile", rough, face, GRIND + 0.2, ramp=3, side="Outside", direction="CW", step_down_mm=1.0, **depth)
    await contour.cut("LobesFinish", "profile", fine, face, GRIND, side="Outside", direction="CW", step_down_mm=4.5, **depth)
    # for the holes the lobes do not matter: the test takes the middle of the disc, which is much faster
    middle = (await cad("part_cylinder", doc_name=work, radius=35, height=THICKNESS, name="Middle"))["name"]
    middle = (await cad("boolean_common", doc_name=work, obj_names=[part, middle], name="DiscMiddle"))["name"]
    return work, [await holes.finish("disc_1_holes.nc", by_parts=True, model=middle),
                  await contour.finish("disc_2_contour.nc", by_parts=True, quarters=True)]


async def ring(cad, doc, body):
    """Ring, EN AW-6082 T6, plate 130 x 130 x 20 with both faces already milled to 20 h7.

    Clamping 1: four clamps in the corners, holes only. The dowel holes get a pilot d4.8; d5 F7 is reamed afterwards (plate and cover have H7).
    Clamping 2: eight M5 screws through the d5.5 holes into the backing plate, heads 5 mm high, plus one clamp on the core that falls out
    of the middle and the corner clamps on the frame. The tool must reach 26 mm below its holder (20 deep, 5 screw head, 1 free).
    """
    work, part = await blank(cad, doc, body, "Ring")
    holes = await Job(cad, work, part).start("RingHoles", box(130, 20, 0, 2.5))
    # HSS drills in aluminium: vc = 60 m/min, 0.1 mm per turn; 2.2 mm deeper than the part so that the tip comes out completely
    drill = await holes.tool("Drill 5.5", "drill", 5.5, 2, 3500, 350, 350)
    pilot = await holes.tool("Drill 4.8", "drill", 4.8, 2, 4000, 360, 360)
    depth = {"start_depth_mm": 20, "final_depth_mm": -2.2, "peck_depth_mm": 5}
    await holes.cut("ScrewHoles", "drilling", drill, await cylinders(cad, work, part, 2.75), **depth)
    await holes.cut("DowelPilots", "drilling", pilot, await cylinders(cad, work, part, 2.5), **depth)

    contour = await Job(cad, work, part).start("RingContour", box(130, 20, 0, 0.5), screws=5)
    # 8 mm carbide cutter for aluminium: vc = 250 m/min gives 10000 1/min; fz = 0.04 mm with 3 flutes in the full slot, 2 mm per pass
    rough = await contour.tool("End mill 8 Z3 rough", "endmill", 8.0, 3, 10000, 1200, 300)
    fine = await contour.tool("End mill 8 Z3 finish", "endmill", 8.0, 3, 10000, 1000, 300)
    depth = {"start_depth_mm": 20, "final_depth_mm": -0.3}
    inner, outer = await rim(cad, work, part, 44, 0), await rim(cad, work, part, 60, 0)
    await contour.cut("BoreRough", "profile", rough, inner, 0.3, ramp=3, side="Inside", direction="CCW", step_down_mm=2, **depth)
    await contour.cut("OutsideRough", "profile", rough, outer, 0.3, ramp=3, side="Outside", direction="CW", step_down_mm=2, **depth)
    await contour.cut("BoreFinish", "profile", fine, inner, side="Inside", direction="CCW", step_down_mm=10.5, **depth)
    await contour.cut("OutsideFinish", "profile", fine, outer, side="Outside", direction="CW", step_down_mm=10.5, **depth)
    return work, [await holes.finish("ring_1_holes.nc"), await contour.finish("ring_2_contour.nc", by_parts=True)]


async def plate(cad, doc, body):
    """Plate, EN AW-7075 T6, inner side (ring pins up).

    Before: turned to d120 x 16 with the pilot d38.15 H8 x 2 and the chamfer of the motor side in one clamping; the pilot then sits on a
    plug on the backing plate (gives X0 Y0), three clamps on the rim hold the disc - keep them away from the holes at radius 52.5.
    Here: room for the shaft hub, the 20 seats for the ring pins and 2 dowel seats with 0.1 mm per side for the reamer (d6 H7, d5 H7,
    reamer without chamfer because the seats are only 5.6 deep), and the eight core holes for M5.
    Not here: 4x M5 on the motor side (second clamping, turned over, same dowels) and the two radial holes d4.5 at 9 and 99 degrees
    (third clamping, plate upright in a dividing head). M5 threads by hand: GRBL has no synchronised tapping.
    """
    work, part = await blank(cad, doc, body, "Plate")
    job = await Job(cad, work, part).start("PlateInside", {
        "stock_kind": "cylinder", "radius_mm": 60, "height_mm": 18, "origin_mm": [0, 0, -2]})
    # vc = 250 m/min for 8 mm: 10000 1/min, fz = 0.04 mm; the 4 mm cutter stays at 10000 1/min (vc = 125 m/min), fz = 0.02 mm
    mill = await job.tool("End mill 8 Z3", "endmill", 8.0, 3, 10000, 1200, 300)
    small = await job.tool("End mill 4 Z3", "endmill", 4.0, 3, 10000, 600, 200)
    drill = await job.tool("Drill 4.2", "drill", 4.2, 2, 4500, 400, 400)   # vc = 60 m/min, 0.09 mm per turn
    await job.cut("HubRoom", "helix", mill, await cylinders(cad, work, part, 12), step_down_mm=1.5,
                  start_depth_mm=16, final_depth_mm=1.8)
    await job.cut("PinSeatsD5_8", "helix", small, await cylinders(cad, work, part, 3), 0.1, step_down_mm=0.5,
                  start_depth_mm=16, final_depth_mm=10.4)
    await job.cut("DowelSeatsD4_8", "helix", small, await cylinders(cad, work, part, 2.5), 0.1, step_down_mm=0.3,
                  start_depth_mm=16, final_depth_mm=9.0)
    await job.cut("CoreHolesM5", "drilling", drill, await cylinders(cad, work, part, 2.1, SCREW_CIRCLE), start_depth_mm=16,
                  final_depth_mm=-1.8, peck_depth_mm=4)
    return work, [await job.finish("plate_1_inside.nc", by_parts=True)]


PARTS = {"Disc": disc, "Ring": ring, "Plate": plate}


async def build(cad, doc, bodies, only=()):
    """Programs for all parts (or ``only`` some); returns {part: list of job results}. The work documents are saved and stay open."""
    results = {}
    for name in only or PARTS:
        cad.step(f"milling programs: {name}")
        work, results[name] = await PARTS[name](cad, doc, bodies[name])
        await cad("save_document_safe", doc_name=work, path=cad.path(f"cam_{name.lower()}.FCStd"), overwrite=True)
    return results


if __name__ == "__main__":   # cam.py [Disc] [Ring] [Plate] --port ... --out <folder with drive_parts.FCStd>
    chosen = [name for name in PARTS if name in sys.argv[1:]]
    sys.argv[1:] = [item for item in sys.argv[1:] if item not in chosen]

    async def demo(cad):
        doc = (await cad("open_document", path=cad.path("drive_parts.FCStd")))["name"]
        await build(cad, doc, {name: name for name in PARTS}, chosen)
        await cad("close_document_safe", doc_name=doc, discard_changes=True)

    _demo.run(demo, "Demo 7: milling programs", toolsets="all,cam,fem")
