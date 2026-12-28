"""Demo 4: a small garden house as a BIM model, with quantities, IFC export and IFC import. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402

LENGTH, DEPTH, WALL, HEIGHT = 5000, 3500, 240, 2600


async def demo(cad):
    doc = (await cad("create_document", name="Demo_House"))["name"]

    cad.step("project, site, building and ground floor")
    parent = None
    for kind, name in (("project", "Project"), ("site", "Garden"), ("building", "House"), ("level", "GroundFloor")):
        extra = {"elevation": 0, "height": HEIGHT} if kind == "level" else {}
        if parent:
            extra["parent"] = parent
        parent = (await cad("bim_create_structure", doc_name=doc, kind=kind, name=name, **extra))["name"]
    level = parent

    cad.step("floor slab and four walls")
    elements = [(await cad("bim_create_structure_element", doc_name=doc, kind="slab", length=LENGTH + WALL, width=DEPTH + WALL,
                           height=200, position=[LENGTH / 2, DEPTH / 2, -200], name="Floor", level=level))["name"]]
    corners = [[0, 0, 0], [LENGTH, 0, 0], [LENGTH, DEPTH, 0], [0, DEPTH, 0]]
    walls = []
    for index, name in enumerate(("Front", "Right", "Back", "Left")):
        wall = await cad("bim_create_wall", doc_name=doc, name=f"Wall{name}", spec={
            "base": {"kind": "points", "points": [corners[index], corners[(index + 1) % 4]]},
            "width": WALL, "height": HEIGHT, "level": level})
        walls.append(wall["name"])

    cad.step("a door and two windows")
    openings = []
    for name, wall, preset, width, height, offset, sill in (
            ("Door", 0, "Simple door", 1000, 2100, 700, 0), ("WindowFront", 0, "Open 2-pane", 1600, 1100, 2600, 900),
            ("WindowSide", 1, "Open 1-pane", 1000, 1100, 1200, 900)):
        openings.append((await cad("bim_create_opening", doc_name=doc, host=walls[wall], preset=preset, width=width,
                                   height=height, offset=offset, sill=sill, name=name))["name"])

    cad.step("gable roof with 30 degrees and 300 mm overhang")
    outline = (await cad("draft_create_element", doc_name=doc, name="RoofOutline", spec={
        "kind": "rectangle", "length": LENGTH + WALL, "width": DEPTH + WALL,
        "position": [-WALL / 2, -WALL / 2, HEIGHT]}))["name"]
    slope = {"angle": 30, "run": (DEPTH + WALL) / 2}
    roof = (await cad("bim_create_roof", doc_name=doc, base=outline, thickness=160, overhang=300, name="Roof",
                      edges=[slope, {"angle": 90}, slope, {"angle": 90}], level=level))["name"]
    await cad("set_color", doc_name=doc, obj_name=roof, r=0.65, g=0.25, b=0.2)
    await cad("recompute_document", doc_name=doc)
    await cad.picture(doc, "house.png")
    await cad.picture(doc, "front.png", view="front")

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
