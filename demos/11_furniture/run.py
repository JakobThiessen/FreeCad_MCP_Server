"""Demo 11: a sideboard with doors, a drawer unit and a bookcase, with joints, cut list and sheet layout. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

OAK, FRONT, EDGE, DOWEL = (0.86, 0.68, 0.45), (0.30, 0.46, 0.52), (0.72, 0.52, 0.30), (0.55, 0.30, 0.14)
# width, height, depth and fittings of the three units, placed side by side
UNITS = (("Doors", 0, dict(width=900, height=820, depth=450, shelves=1, doors=2, plinth=80)),
         ("Drawers", 900, dict(width=500, height=820, depth=450, shelves=0, drawers=4, plinth=80)),
         ("Bookcase", 1400, dict(width=600, height=1800, depth=320, shelves=4, plinth=80)))


async def demo(cad):
    async def paint(name, colour):
        await cad("set_color", doc_name=doc, obj_name=name, r=colour[0], g=colour[1], b=colour[2])

    cad.step("plan first: how far would a 1200 mm chipboard shelf sag under 40 kg?")
    wide = await cad("cabinet_design", width=1200, height=720, depth=450, shelves=2, shelf_load_kg=40)
    print(f"  {wide['shelf_sag']['long_term_mm']} mm over time (guide value {wide['shelf_sag']['guide_value_mm']} mm)")
    plywood = await cad("cabinet_design", width=600, height=720, depth=450, shelves=2, shelf_load_kg=40,
                        material="birch_plywood")
    print(f"  birch plywood, 600 mm wide: {plywood['shelf_sag']['long_term_mm']} mm")

    doc = (await cad("create_document", name="Demo_Furniture"))["name"]
    units = {}
    for name, x, size in UNITS:
        cad.step(f"{name.lower()}: {size['width']} x {size['height']} x {size['depth']} mm, every board its own solid")
        units[name] = await cad("cabinet_create", doc_name=doc, name=name, position=[x, 0, 0], material="birch_plywood", **size)
        for label, panel in units[name]["panels"].items():
            await paint(panel, FRONT if label.startswith("door") or label.endswith("front") and "end" not in label else OAK)
        report = await cad("cabinet_check", doc_name=doc, cabinet_name=units[name]["name"])
        print(f"  {report['panels']} panels, closed and opened: {'no collisions' if report['ok'] else report['problems']}")

    cad.step("joints: dowels and cam fittings in the door unit, dovetails on top of the bookcase")
    panels = units["Doors"]["panels"]
    for first, second, kind in (("bottom", "side left", "dowel"), ("bottom", "side right", "dowel"),
                                ("top", "side left", "cam"), ("top", "side right", "cam")):
        await cad("wood_joint", doc_name=doc, first_name=panels[first], second_name=panels[second], kind=kind)
    book = units["Bookcase"]["panels"]
    for side in ("side left", "side right"):
        await cad("wood_joint", doc_name=doc, first_name=book["top"], second_name=book[side], kind="dovetail", count=3)
    await cad.picture(doc, "1_closed.png", direction=[-0.45, 1, -0.4])

    cad.step("open: drawers pulled out in steps, doors hidden to show the inside")
    drawers = units["Drawers"]["panels"]
    for label, panel in drawers.items():
        if label.startswith("drawer"):
            await cad("move_object", doc_name=doc, obj_name=panel, dy=-90 * int(label.split()[1]))
    for label in ("door 1", "door 2"):
        await cad("set_visibility", doc_name=doc, obj_name=panels[label], visible=False)
    await cad.picture(doc, "2_open.png", direction=[-0.55, 1, -0.55])
    moved = [0.0]

    async def pose(number):
        share = (number if number <= 12 else 24 - number) / 12  # 1 is the position of the picture above
        for label, panel in drawers.items():
            if label.startswith("drawer"):
                dy = -90 * int(label.split()[1]) * (share - 1 - moved[0])
                await cad("move_object", doc_name=doc, obj_name=panel, dy=dy)
        moved[0] = share - 1

    await cad.gif("motion.gif", doc, 24, pose, ms=90, direction=[-0.55, 1, -0.55])
    await pose(12)  # open again
    for label, panel in drawers.items():
        if label.startswith("drawer"):
            await cad("move_object", doc_name=doc, obj_name=panel, dy=90 * int(label.split()[1]))
    for label in ("door 1", "door 2"):
        await cad("set_visibility", doc_name=doc, obj_name=panels[label], visible=True)

    cad.step("biscuits in the drawer unit; check hole distances")
    for side in ("side left", "side right"):
        for board in ("top", "bottom"):
            slot = await cad("wood_joint", doc_name=doc, first_name=units["Drawers"]["panels"][board],
                             second_name=units["Drawers"]["panels"][side], kind="biscuit")
            print(f"  {board} to {side}: {slot['count']} biscuits")
    for name, unit in units.items():
        report = await cad("cabinet_check", doc_name=doc, cabinet_name=unit["name"])
        print(f"  {name}: {report['holes']} holes, {'ok' if report['ok'] else report}")

    cad.step("cut list of all three units as a spreadsheet, and the layout on raw boards")
    cuts = await cad("wood_cut_list", doc_name=doc)
    print(f"  {sum(row['quantity'] for row in cuts['rows'])} panels, {cuts['area_m2']} m2, "
          f"{cuts['edge_banding_m']} m edge banding")
    layout = await cad("wood_nesting", doc_name=doc, sheet_length=2500, sheet_width=1250)
    for board in layout["boards"]:
        print(f"  {board['material']} {board['thickness']:g} mm: {board['sheets']} board(s), {board['waste_percent']} % waste")
    # the list on the drawing covers the door unit: its panel names are short enough for the table
    front_list = await cad("wood_cut_list", doc_name=doc, cabinet_name=units["Doors"]["name"], sheet_name="Door unit")
    page = (await cad("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="CutListPage"))["name"]
    await cad("techdraw_create_bom_table", doc_name=doc, page_name=page, bom_name=front_list["name"],
              cell_range=front_list["cell_range"], x=148, y=135, row_height=8, text_size=2.8)
    await cad("techdraw_export_page", doc_name=doc, page_name=page, format="pdf", path=cad.path("cut_list.pdf"))
    cad.step("CNC router: the door unit's 18 mm boards on one raw board, with holes, outlines and holding tabs")
    milling = await cad("wood_milling_create", doc_name=doc, cabinet_name=units["Doors"]["name"], thickness=18)
    print(f"  {len(milling['parts'])} parts, {milling['holes']} holes, {milling['operations']} operations, "
          f"{milling['sheets']} board(s)")
    for warning in milling["warnings"]:
        print(f"  ! {warning}")
    checked = await cad("cam_check", doc_name=doc, job_name=milling["job"])
    print(f"  CAM check: {'ok' if checked['ok'] else checked['errors']}")
    await cad("cam_export_gcode", doc_name=doc, job_name=milling["job"], path=cad.path("door_unit_sheet.nc"))
    await cad("recompute_document", doc_name=doc)
    await cad.picture(doc, "4_milling.png", view="top", objects=milling["parts"])
    await cad("save_document_safe", doc_name=doc, path=cad.path("furniture.FCStd"))

    cad.step("draw the sheet layout: one grey raw board per sheet with the parts on it")
    plan = (await cad("create_document", name="Demo_Sheet_Layout"))["name"]
    row = 0
    for board in layout["boards"]:
        for sheet in range(board["sheets"]):
            x, y = (row % 3) * 2650, -(row // 3) * 1400
            raw = (await cad("part_box", doc_name=plan, length=2500, width=1250, height=2, x=x, y=y, z=-3,
                             name=f"Board{row + 1}"))["name"]
            await cad("set_color", doc_name=plan, obj_name=raw, r=0.62, g=0.62, b=0.64)
            for piece in [p for p in board["layout"] if p["sheet"] == sheet + 1]:
                part = (await cad("part_box", doc_name=plan, length=piece["length"], width=piece["width"],
                                  height=board["thickness"], x=x + piece["x"], y=y + piece["y"], name="Piece"))["name"]
                colour = FRONT if piece["name"].startswith("door") or piece["name"].endswith("front") else OAK
                await cad("set_color", doc_name=plan, obj_name=part, r=colour[0], g=colour[1], b=colour[2])
            row += 1
    await cad.picture(plan, "3_sheet_layout.png", view="top")


if __name__ == "__main__":
    _demo.run(demo, "Demo 11: furniture", toolsets="all,woodwork,cam")
