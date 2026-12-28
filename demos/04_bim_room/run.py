"""Demo 4: a small garden house as a BIM model, with quantities, IFC export and IFC import. See README.md."""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

LENGTH, DEPTH, WALL, HEIGHT = 5000, 3500, 240, 2600
PLASTER, TRIM, WOOD, STONE, ROOF = (0.93, 0.88, 0.76), (0.97, 0.97, 0.95), (0.45, 0.27, 0.14), (0.45, 0.45, 0.47), (0.62, 0.23, 0.17)


async def demo(cad):
    doc = (await cad("create_document", name="Demo_House"))["name"]

    async def colour(name, rgb):
        await cad("set_color", doc_name=doc, obj_name=name, r=rgb[0], g=rgb[1], b=rgb[2])

    cad.step("project, site, building and ground floor")
    parent = None
    for kind, name in (("project", "Project"), ("site", "Garden"), ("building", "House"), ("level", "GroundFloor")):
        extra = {"elevation": 0, "height": HEIGHT} if kind == "level" else {}
        if parent:
            extra["parent"] = parent
        parent = (await cad("bim_create_structure", doc_name=doc, kind=kind, name=name, **extra))["name"]
    level = parent

    async def box(name, length, width, height, position, rgb, kind="slab"):
        made = await cad("bim_create_structure_element", doc_name=doc, kind=kind, name=name, length=length, width=width,
                         height=height, position=position, level=level)
        await colour(made["name"], rgb)
        return made["name"]

    cad.step("plinth and four walls")
    elements = [await box("Plinth", LENGTH + WALL + 80, DEPTH + WALL + 80, 300, [LENGTH / 2, DEPTH / 2, -300], STONE)]
    corners = [[0, 0, 0], [LENGTH, 0, 0], [LENGTH, DEPTH, 0], [0, DEPTH, 0]]
    walls = []
    for index, name in enumerate(("Front", "Right", "Back", "Left")):
        wall = await cad("bim_create_wall", doc_name=doc, name=f"Wall{name}", spec={
            "base": {"kind": "points", "points": [corners[index], corners[(index + 1) % 4]]},
            "width": WALL, "height": HEIGHT, "level": level})
        walls.append(wall["name"])
        await colour(wall["name"], PLASTER)

    cad.step("glass door and a window on every side, with sill boards")
    openings = []
    for name, wall, preset, width, height, offset, sill in (
            ("Door", 0, "Glass door", 1000, 2100, 700, 0), ("WindowFront", 0, "Open 2-pane", 1600, 1100, 2600, 900),
            ("WindowSide", 1, "Open 1-pane", 1000, 1100, 1200, 900), ("WindowBack", 2, "Open 2-pane", 1400, 1100, 1800, 900),
            ("WindowLeft", 3, "Open 1-pane", 900, 1100, 1300, 900)):
        extra = {"sill_board": {"projection_mm": 80, "thickness_mm": 50, "overlap_mm": 60}} if sill else {}
        made = await cad("bim_create_opening", doc_name=doc, host=walls[wall], preset=preset, width=width,
                         height=height, offset=offset, sill=sill, name=name, **extra)
        openings.append(made["name"])
        await colour(made["name"], TRIM if sill else WOOD)
        if sill:
            await colour(made["sill_board"]["name"], TRIM)
    await box("Step", 1400, 420, 150, [1200, -WALL / 2 - 250, -300], STONE)
    await box("StepTop", 1400, 220, 150, [1200, -WALL / 2 - 150, -150], STONE)
    await box("Handle", 40, 60, 160, [1560, -WALL / 2 - 20, 980], (0.75, 0.7, 0.5), kind="column")

    cad.step("gable roof with 35 degrees, closed gables, gutters and chimney")
    outline = (await cad("draft_create_element", doc_name=doc, name="RoofOutline", spec={
        "kind": "rectangle", "length": LENGTH + WALL, "width": DEPTH + WALL,
        "position": [-WALL / 2, -WALL / 2, HEIGHT]}))["name"]
    slope = {"angle": 35, "run": (DEPTH + WALL) / 2}
    made = await cad("bim_create_roof", doc_name=doc, base=outline, thickness=160, overhang=350, name="Roof",
                     edges=[slope, {"angle": 90}, slope, {"angle": 90}], level=level,
                     gable_walls={"thickness_mm": WALL, "offset_mm": WALL / 2})
    roof = made["name"]
    walls += made["gable_walls"]
    await colour(roof, ROOF)
    for gable in made["gable_walls"]:
        await colour(gable, PLASTER)
    eave = HEIGHT - 350 * math.tan(math.radians(35))
    for name, y in (("GutterFront", -WALL / 2 - 390), ("GutterBack", DEPTH + WALL / 2 + 390)):
        gutter = (await cad("part_cylinder", doc_name=doc, name=name, radius=70, height=LENGTH + WALL + 100))["name"]
        await cad("set_placement", doc_name=doc, obj_name=gutter, x=-WALL / 2 - 50, y=y, z=eave, ry=90)
        await colour(gutter, (0.35, 0.36, 0.38))
    await box("Chimney", 450, 450, 1500, [3800, DEPTH / 2 + 700, HEIGHT + 300], (0.55, 0.3, 0.25), kind="column")
    await box("ChimneyCap", 560, 560, 90, [3800, DEPTH / 2 + 700, HEIGHT + 1800], STONE)
    await box("Lawn", 9000, 7500, 50, [LENGTH / 2, DEPTH / 2, -350], (0.45, 0.62, 0.3))
    await box("Path", 1100, 1800, 20, [1200, -1400, -300], (0.7, 0.68, 0.62))

    await cad("recompute_document", doc_name=doc)
    await cad.picture(doc, "house.png", direction=[-0.55, 0.75, -0.3], perspective=True)
    await cad.picture(doc, "sides.png", views=["front", "right", "back", "left"])

    cad.step("quantities")
    rows = [(await cad("bim_inspect", doc_name=doc, obj_name=name)) for name in walls]
    wall_volume = sum(row["quantities"]["volume_mm3"] for row in rows) / 1e9

    cad.step("export as IFC and read the file back with one object per element")
    path = cad.path("house.ifc")
    await cad("bim_export_ifc", doc_name=doc, objects=[*elements, *walls, *openings, roof], path=path)
    copy = (await cad("create_document", name="Demo_House_IFC"))["name"]
    imported = await cad("bim_import_ifc", doc_name=copy, path=path, separate_elements=True)
    await cad("save_document_safe", doc_name=doc, path=cad.path("house.FCStd"))

    classes = {}
    for item in imported["elements"]:
        classes[item["ifc_class"]] = classes.get(item["ifc_class"], 0) + 1
    print(f"  walls: {wall_volume:.2f} m^3 of material (door and windows subtracted)")
    print("  read back from the IFC file: " + ", ".join(f"{count} x {name}" for name, count in sorted(classes.items())))


if __name__ == "__main__":
    _demo.run(demo, "Demo 4: garden house with BIM and IFC", toolsets="all,bim")
