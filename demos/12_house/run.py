"""Demo 12: a small house from floor plan to roof timbers: walls, stair, timber check, cutting list, IFC. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

ROOMS = [{"name": "living", "x": 0, "y": 0, "width": 5000, "depth": 4200},
         {"name": "kitchen", "x": 5000, "y": 0, "width": 3500, "depth": 4200},
         {"name": "bedroom", "x": 0, "y": 4200, "width": 3400, "depth": 3800},
         {"name": "hall", "x": 3400, "y": 4200, "width": 2500, "depth": 3800},
         {"name": "bathroom", "x": 5900, "y": 4200, "width": 2600, "depth": 3800}]
OPENINGS = [{"room": "living", "side": "south", "type": "window", "offset": 900, "width": 2600, "height": 1400, "sill": 700},
            {"room": "living", "side": "west", "type": "window", "offset": 1300, "width": 1500},
            {"room": "kitchen", "side": "south", "type": "window", "offset": 900, "width": 1600},
            {"room": "kitchen", "side": "east", "type": "window", "offset": 1300, "width": 1200},
            {"room": "bedroom", "side": "north", "type": "window", "offset": 800, "width": 1700},
            {"room": "bathroom", "side": "north", "type": "window", "offset": 800, "width": 900, "sill": 1300, "height": 800},
            {"room": "hall", "side": "north", "type": "door", "offset": 850, "width": 1100},
            {"room": "living", "side": "east", "type": "door", "offset": 2600, "width": 900},
            {"room": "hall", "side": "south", "type": "door", "offset": 500, "width": 900},
            {"room": "bedroom", "side": "east", "type": "door", "offset": 400, "width": 900},
            {"room": "bathroom", "side": "west", "type": "door", "offset": 2500, "width": 800}]
WALL_HEIGHT, OUTER = 2600, 300
# the roof rests on the outer faces of the walls: 8.5 x 8.0 m wall axes plus the wall thickness
SPAN, LENGTH, PITCH = 8500 + OUTER, 8000 + OUTER, 38
ROOF = dict(span=SPAN, length=LENGTH, pitch=PITCH)


async def demo(cad):
    doc = (await cad("create_document", name="Demo_House"))["name"]
    cad.step("floor plan in one call: walls, doors, windows and rooms from five rectangles")
    plan = await cad("floor_plan_create", doc_name=doc, rooms=ROOMS, openings=OPENINGS, height=WALL_HEIGHT,
                     outer_thickness=OUTER, spaces=False)
    for room in plan["rooms"]:
        print(f"  {room['name']:<9} {room['area_m2']:5.1f} m2")
    print(f"  floor area {plan['floor_area_m2']} m2")

    cad.step("winder stair to the attic in the hall, with the opening the upper floor needs")
    stair = await cad("stair_create", doc_name=doc, floor_height=WALL_HEIGHT + 200, shape="half_left", turn="winder",
                      position=[5360, 4270, 0], rotation=90)
    print(f"  {stair['steps']} risers of {stair['riser']} mm, going {stair['going']} mm, "
          f"opening {stair['stairwell_opening']}")
    for warning in stair["warnings"]:
        print(f"  ! {warning}")
    data = await cad("list_objects", doc_name=doc)
    for item in data["objects"] if isinstance(data, dict) else data:
        if item["name"].startswith("Step"):
            await cad("set_color", doc_name=doc, obj_name=item["name"], r=0.75, g=0.52, b=0.30)
    slab = (await cad("part_box", doc_name=doc, length=SPAN + 1200, width=LENGTH + 1200, height=200, x=-OUTER / 2 - 600,
                      y=-OUTER / 2 - 600, z=-200, name="FloorSlab"))["name"]
    await cad("set_color", doc_name=doc, obj_name=slab, r=0.55, g=0.58, b=0.52)
    await cad.picture(doc, "1_floor_plan.png", view="top", section={"axis": "z", "offset": 1200, "keep": "below"})
    await cad.picture(doc, "2_inside.png", direction=[-0.4, 0.8, -1.0], section={"axis": "z", "offset": 1500, "keep": "below"})

    cad.step("roof: a first timber size is checked, found too weak, and enlarged")
    for rafter, ridge, posts in ((180, 200, 1), (240, 240, 2)):
        result = await cad("timber_check", rafter_height=rafter, ridge_width=160, ridge_height=ridge, posts=posts,
                           snow_load=1.1, **ROOF)
        print(f"  rafter 80 x {rafter}, purlin 160 x {ridge}, {posts} post(s): "
              f"{' '.join(result['warnings']) or 'within the estimate limits'}")
    roof = await cad("roof_frame_create", doc_name=doc, rafter_height=240, ridge_width=160, ridge_height=240, spacing=800,
                     overhang=550, position=[-OUTER / 2, -OUTER / 2, WALL_HEIGHT], gable_thickness=OUTER, collar_height=2200, **ROOF)
    print(f"  {roof['rafters']} rafters, {roof['members']} timbers, {roof['volume_m3']} m3 of wood")
    cad.step("attic: a gable dormer and roof windows, the rafters are trimmed for them")
    await cad("roof_dormer_create", doc_name=doc, frame_name=roof["name"], position=2200, side="left", kind="gable",
              width=2400)
    await cad("roof_window_create", doc_name=doc, frame_name=roof["name"], position=5500, side="right")
    await cad("roof_window_create", doc_name=doc, frame_name=roof["name"], position=2000, side="right")
    members = (await cad("list_objects", doc_name=doc))
    members = members["objects"] if isinstance(members, dict) else members
    for item in members:
        if item["name"].startswith("Timber"):
            await cad("set_color", doc_name=doc, obj_name=item["name"], r=0.85, g=0.62, b=0.34)
    await cad.picture(doc, "3_house.png", direction=[-0.6, 1.0, -0.6])
    await cad.picture(doc, "4_gable.png", view="front")

    cad.step("roof build-up: counter battens, tile battens and insulation, with quantities")
    cover = await cad("roof_covering_create", doc_name=doc, frame_name=roof["name"], insulation=200)
    print(f"  {cover['area_m2']} m2, {cover['batten_m']} m battens, {cover['tiles']} tiles")
    await cad.picture(doc, "5_covered.png", direction=[-0.6, 1.0, -0.6])

    cad.step("cutting list of the timbers, IFC of walls and gables")
    cuts = await cad("timber_list", doc_name=doc)
    for row in cuts["rows"][1:]:
        print(f"  {row[1]:>3} x {row[0]:<14} {row[2]:>8} {row[3]:>6}")
    page = (await cad("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="TimberPage"))["name"]
    await cad("techdraw_create_bom_table", doc_name=doc, page_name=page, bom_name=cuts["name"], cell_range=cuts["cell_range"],
              x=148, y=110, row_height=7, text_size=2.8)
    await cad("techdraw_export_page", doc_name=doc, page_name=page, format="pdf", path=cad.path("timber_list.pdf"))
    await cad("bim_export_ifc", doc_name=doc, objects=[*plan["walls"], *roof["gable_walls"]], path=cad.path("house.ifc"))
    await cad("save_document_safe", doc_name=doc, path=cad.path("house.FCStd"))


if __name__ == "__main__":
    _demo.run(demo, "Demo 12: house from floor plan to roof", toolsets="all,carpentry,bim")
