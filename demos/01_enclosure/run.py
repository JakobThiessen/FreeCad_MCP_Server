"""Demo 1: a parametric electronics enclosure, one changed dimension, a drawing and print files. See README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _demo  # noqa: E402


def expr(text):
    return {"expression": text}


async def demo(cad):
    doc = (await cad("create_document", name="Demo_Enclosure"))["name"]

    cad.step("variables: every size of the enclosure in one table (VarSet P)")
    await cad("create_varset", doc_name=doc, name="P", variables=[
        {"name": name, "type": "length", "value": value} for name, value in
        (("BoxLength", 100), ("BoxWidth", 60), ("BoxHeight", 30), ("WallSize", 2), ("CornerRadius", 6),
         ("PostSize", 7), ("ScrewHole", 2.5), ("PostInset", 6))])

    cad.step("case: rounded block, then hollowed out from the top")
    body = (await cad("partdesign_body", doc_name=doc, name="Case"))["name"]
    base = (await cad("create_sketch", doc_name=doc, body_name=body, name="CaseOutline", plane="XY"))["name"]
    await cad("sketch_add_profile", doc_name=doc, sketch_name=base, name="Outline", profile={
        "kind": "rectangle", "width": expr("P.BoxLength"), "height": expr("P.BoxWidth"), "corner_radius": expr("P.CornerRadius")})
    block = (await cad("partdesign_pad", doc_name=doc, sketch_name=base, length=30, name="CaseBlock"))["name"]
    await cad("set_expression", doc_name=doc, obj_name=block, property_name="Length", expression="P.BoxHeight")
    top = await cad.select(doc, block, "face", geometry_type="plane", normal=[0, 0, 1])
    shell = (await cad("partdesign_thickness", doc_name=doc, base_name=block, faces=[top], value=2, direction="inside",
                       name="CaseShell"))["name"]
    await cad("set_expression", doc_name=doc, obj_name=shell, property_name="Value", expression="P.WallSize")

    cad.step("four screw posts inside the case")
    posts = (await cad("create_sketch", doc_name=doc, body_name=body, name="PostSketch", plane="XY"))["name"]
    for prefix, size in (("Post", "P.PostSize"), ("Hole", "P.ScrewHole")):
        await cad("sketch_add_profile", doc_name=doc, sketch_name=posts, name=prefix, profile={
            "kind": "hole_grid", "count_x": 2, "count_y": 2, "hole_diameter": expr(size),
            "pitch_x": expr("P.BoxLength - 2 * P.PostInset"), "pitch_y": expr("P.BoxWidth - 2 * P.PostInset")})
    pad = (await cad("partdesign_pad", doc_name=doc, sketch_name=posts, length=27, name="Posts"))["name"]
    await cad("set_expression", doc_name=doc, obj_name=pad, property_name="Length", expression="P.BoxHeight - 3 mm")

    cad.step("cable opening in the front wall")
    front = await cad.select(doc, pad, "face", geometry_type="plane", normal=[0, -1, 0],
                             bbox={"min": [-60, -30.1, -1], "max": [60, -29.9, 60]})
    await cad("partdesign_face_feature", doc_name=doc, face_selection=front, operation="cutout", depth=4,
                         shape={"kind": "slot", "center_distance": 10, "width": 7}, name="CableOpening")

    cad.step("lid with four screw holes, lying above the case")
    lid = (await cad("partdesign_body", doc_name=doc, name="Lid"))["name"]
    plate = (await cad("create_sketch", doc_name=doc, body_name=lid, name="LidOutline", plane="XY"))["name"]
    await cad("sketch_add_profile", doc_name=doc, sketch_name=plate, name="Outline", profile={
        "kind": "rectangle", "width": expr("P.BoxLength"), "height": expr("P.BoxWidth"), "corner_radius": expr("P.CornerRadius")})
    await cad("sketch_add_profile", doc_name=doc, sketch_name=plate, name="Screws", profile={
        "kind": "hole_grid", "count_x": 2, "count_y": 2, "hole_diameter": 3.2,
        "pitch_x": expr("P.BoxLength - 2 * P.PostInset"), "pitch_y": expr("P.BoxWidth - 2 * P.PostInset")})
    cover = (await cad("partdesign_pad", doc_name=doc, sketch_name=plate, length=2, name="LidPlate"))["name"]
    await cad("set_expression", doc_name=doc, obj_name=cover, property_name="Length", expression="P.WallSize")
    await cad("set_expression", doc_name=doc, obj_name=lid, property_name="Placement.Base.z", expression="P.BoxHeight + 12 mm")
    await cad("set_color", doc_name=doc, obj_name=lid, r=0.95, g=0.6, b=0.15)

    before = await cad("get_mass_properties", doc_name=doc, obj_names=[body])
    await cad.picture(doc, "1_enclosure.png")

    cad.step("change two variables: 100 x 30 becomes 130 x 40, everything follows")
    await cad("edit_varset", doc_name=doc, varset_name="P", set_values={"BoxLength": 130, "BoxHeight": 40})
    await cad("recompute_document", doc_name=doc)
    after = await cad("get_mass_properties", doc_name=doc, obj_names=[body, lid], density_kg_m3=1240)
    await cad.picture(doc, "2_after_change.png")
    await cad.picture(doc, "3_top.png", view="top", objects=[body])

    cad.step("drawing with front, top and side view, length and height dimensioned")
    page = (await cad("techdraw_create_page", doc_name=doc, template="ISO/A4_Landscape_TD.svg", name="Drawing"))["name"]
    group = await cad("techdraw_create_projection_group", doc_name=doc, page_name=page, source_names=[body],
                      direction=[0, -1, 0], x=170, y=138, scale=0.75, name="Views")
    front_view = group["views"][0]["name"]
    for name, kind, axis, x, y in (("Length", "distance_x", 0, 170, 172), ("Height", "distance_y", 1, 232, 138)):
        # between the outermost corners of the front view; the dimension is bound to the model, it is not typed text
        points = (await cad("techdraw_list_geometry", doc_name=doc, page_name=page, view_name=front_view))["vertices"]
        ends = [end(points, key=lambda point: point["point_mm"][axis])["selection"] for end in (min, max)]
        await cad("techdraw_create_dimension", doc_name=doc, page_name=page, kind=kind, selections=ends, x=x, y=y, name=name)
    await cad("techdraw_export_page", doc_name=doc, page_name=page, format="pdf", path=cad.path("drawing.pdf"))

    cad.step("files for 3D printing and exchange")
    await cad("export_stl", doc_name=doc, path=cad.path("case.stl"), obj_names=[body])
    await cad("export_stl", doc_name=doc, path=cad.path("lid.stl"), obj_names=[lid])
    await cad("exchange_export", doc_name=doc, obj_names=[body, lid], path=cad.path("enclosure.step"),
              options={"format": "step", "step_schema": "AP214"})
    await cad("save_document_safe", doc_name=doc, path=cad.path("enclosure.FCStd"))
    for title, found in (("before", before), ("after", after)):
        case = found["objects"][0]
        low, high = case["bounding_box_mm"]["min"], case["bounding_box_mm"]["max"]
        size = " x ".join(f"{top - bottom:.0f}" for bottom, top in zip(low, high))
        print(f"  case {title} the change: {size} mm, {case['volume_mm3'] / 1000:.1f} cm^3 of material")
    print(f"  printed weight of the case (PLA, solid): {after['objects'][0]['mass_kg'] * 1000:.0f} g")


if __name__ == "__main__":
    _demo.run(demo, "Demo 1: parametric enclosure")
