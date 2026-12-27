"""Typical user jobs for scripts/task_eval.py: prompt, start model, reference solution and checks.

No FreeCAD import at module level: the runner reads the prompts with the host Python, everything else runs inside
freecadcmd. Placeholders in prompts: {out} is the working folder of the run.
"""

import math
from pathlib import Path

PI = math.pi
SAVE = " Speichere das fertige Dokument als {out}/result.FCStd."


def _v(x=0, y=0, z=0):
    import FreeCAD

    return FreeCAD.Vector(x, y, z)


def _cyl(r, h, x=0, y=0, z=0, axis=(0, 0, 1)):
    import Part

    return Part.makeCylinder(r, h, _v(x, y, z), _v(*axis))


def _box(dx, dy, dz, x=0, y=0, z=0):
    import Part

    return Part.makeBox(dx, dy, dz, _v(x, y, z))


def _add(doc, shape, name="Result"):
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    return obj


def _cut(shape, tools):
    for tool in tools:
        shape = shape.cut(tool)
    return shape.removeSplitter()


def ref_plate(doc, out):
    _add(doc, _cut(_box(100, 60, 8), [_cyl(3.25, 8, x, y) for x in (10, 90) for y in (10, 50)]))


def ref_flange(doc, out):
    holes = [_cyl(5.5, 12, 45 * math.cos(i * PI / 3), 45 * math.sin(i * PI / 3)) for i in range(6)]
    _add(doc, _cut(_cyl(60, 12), [_cyl(20, 12)] + holes))


def ref_shaft(doc, out):
    shape = _cyl(10, 30).fuse([_cyl(15, 40, z=30), _cyl(8, 25, z=70)]).removeSplitter()
    ends = [e for e in shape.Edges if e.Curve.TypeId == "Part::GeomCircle" and e.BoundBox.ZMin in (0, 95)]
    _add(doc, shape.makeChamfer(1, ends))


def ref_enclosure(doc, out):
    _add(doc, _cut(_box(80, 50, 30), [_box(76, 46, 28, 2, 2, 2)]))


def ref_parametric(doc, out):
    params = doc.addObject("App::VarSet", "Params")
    for name, value in (("Length", 80), ("Width", 40), ("Height", 10)):
        params.addProperty("App::PropertyLength", name, "Base")
        setattr(params, name, value)
    box = doc.addObject("Part::Box", "Block")
    for name in ("Length", "Width", "Height"):
        box.setExpression(name, f"Params.{name}")


def ref_bracket(doc, out):
    shape = _box(60, 30, 5).fuse(_box(5, 30, 40)).removeSplitter()
    inner = [e for e in shape.Edges if abs(e.BoundBox.XMin - 5) < 1e-6 and abs(e.BoundBox.ZMin - 5) < 1e-6
             and e.BoundBox.YLength > 29]
    shape = shape.makeFillet(5, inner)
    holes = [_cyl(2.75, 5, x, 15) for x in (25, 45)] + [_cyl(2.75, 5, 0, 15, z, (1, 0, 0)) for z in (18, 30)]
    _add(doc, _cut(shape, holes))


def setup_change(doc, out):
    body = doc.addObject("PartDesign::Body", "Body")
    sketch = body.newObject("Sketcher::SketchObject", "Sketch")
    import Part

    points = [_v(0, 0), _v(70, 0), _v(70, 50), _v(0, 50)]
    for start, end in zip(points, points[1:] + points[:1]):
        sketch.addGeometry(Part.LineSegment(start, end))
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile = sketch
    pad.Length = 10


def ref_change(doc, out):
    setup_change(doc, out)
    doc.recompute()
    doc.getObject("Pad").Length = 15
    import Part

    hole = doc.getObject("Body").newObject("Sketcher::SketchObject", "HoleSketch")
    hole.addGeometry(Part.Circle(_v(35, 25), _v(0, 0, 1), 10))
    pocket = doc.getObject("Body").newObject("PartDesign::Pocket", "Pocket")
    pocket.Profile = hole
    pocket.Type = "ThroughAll"
    pocket.Reversed = True


def ref_grid(doc, out):
    _add(doc, _cut(_box(120, 90, 4), [_cyl(2, 4, 20 + 20 * i, 15 + 20 * j) for i in range(5) for j in range(4)]))


def ref_hinge(doc, out):
    assembly = doc.addObject("Assembly::AssemblyObject", "Assembly")
    for name in ("PlateA", "PlateB"):
        source = _add(doc, _cut(_box(60, 40, 5), [_cyl(3, 5, 5, 20)]), name)
        link = assembly.newObject("App::Link", name + "Link")
        link.LinkedObject = source
    joints = assembly.newObject("Assembly::JointGroup", "Joints")
    joint = joints.newObject("App::FeaturePython", "Joint")
    joint.addProperty("App::PropertyString", "JointType", "Joint")
    joint.JointType = "Revolute"


def ref_joints(doc, out):
    import FreeCAD

    assembly = doc.addObject("Assembly::AssemblyObject", "Assembly")
    placements = [("Base", (100, 80, 10), (0, 0, 0), 0), ("Cover", (100, 80, 5), (0, 0, 25), 0), ("Flap", (60, 40, 5), (0, 0, 60), 40)]
    for name, size, position, tilt in placements:
        link = assembly.newObject("App::Link", name + "Link")
        link.LinkedObject = _add(doc, _box(*size), name)
        link.Placement = FreeCAD.Placement(FreeCAD.Vector(*position), FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), tilt))
    joints = assembly.newObject("Assembly::JointGroup", "Joints")
    for kind in ("Distance", "Angle"):
        joint = joints.newObject("App::FeaturePython", kind)
        joint.addProperty("App::PropertyString", "JointType", "Joint")
        joint.JointType = kind


def ref_lidded(doc, out):
    holes = [(x, y) for x in (10, 80) for y in (10, 50)]
    base = _cut(_box(90, 60, 33), [_box(86, 56, 31, 2, 2, 2)] + [_cyl(1.25, 33, x, y) for x, y in holes])
    _add(doc, base, "Base")
    _add(doc, _cut(_box(90, 60, 2, z=33), [_cyl(1.7, 2, x, y, 33) for x, y in holes]), "Lid")


def setup_plates(doc, out):
    import FreeCAD

    for name, height, z in (("Block", 25, 0), ("Plate", 10, 25)):
        body = doc.addObject("PartDesign::Body", name)
        feature = body.newObject("PartDesign::AdditiveBox", name + "Box")
        feature.Length, feature.Width, feature.Height = 80, 50, height
        body.Placement = FreeCAD.Placement(FreeCAD.Vector(0, 0, z), FreeCAD.Rotation())


def ref_plates(doc, out):
    holes = [(x, y) for x in (8, 72) for y in (8, 42)]
    _add(doc, _cut(_box(80, 50, 25), [_cyl(2.1, 10, x, y, 15) for x, y in holes]), "Block")
    _add(doc, _cut(_box(80, 50, 10, z=25), [_cyl(2.75, 10, x, y, 25) for x, y in holes]
                   + [_cyl(5.0, 5.4, x, y, 29.6) for x, y in holes]), "Plate")


def setup_part(doc, out):
    _add(doc, _cut(_box(80, 50, 12), [_cyl(8, 12, 25, 25), _cyl(8, 12, 55, 25)]), "Part")


def ref_drawing(doc, out):
    setup_part(doc, out)
    import FreeCAD

    page = doc.addObject("TechDraw::DrawPage", "Page")
    template = doc.addObject("TechDraw::DrawSVGTemplate", "Template")
    folder = Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "Templates"
    template.Template = str(next(folder.rglob("A4_Landscape_ISO5457_advanced.svg")))
    page.Template = template
    for index in range(2):
        view = doc.addObject("TechDraw::DrawViewPart", f"View{index}")
        page.addView(view)
        dimension = doc.addObject("TechDraw::DrawViewDimension", f"Dim{index}")
        page.addView(dimension)
    (out / "drawing.pdf").write_bytes(b"%PDF-1.4 reference")


def ref_export(doc, out):
    obj = _add(doc, _cut(_box(40, 30, 20), [_cyl(5, 20, 20, 15)]))
    doc.recompute()
    obj.Shape.exportStep(str(out / "part.step"))
    obj.Shape.exportStl(str(out / "part.stl"))


def ref_mass(doc, out):
    setup_part(doc, out)


def ref_spring(doc, out):
    import Part

    helix = Part.makeHelix(5, 40, 10)
    start = helix.Vertexes[0].Point
    tangent = helix.Edges[0].tangentAt(helix.Edges[0].FirstParameter)
    profile = Part.Wire(Part.makeCircle(1, start, tangent))
    _add(doc, Part.Wire(helix.Edges).makePipeShell([profile], True, True))


def ref_screw(doc, out):
    import Part

    radius = 6 / math.sqrt(3)
    points = [_v(radius * math.cos(i * PI / 3), radius * math.sin(i * PI / 3), 34) for i in range(7)]
    socket = Part.Face(Part.makePolygon(points)).extrude(_v(0, 0, 4))
    _add(doc, _cut(_cyl(4, 30).fuse(_cyl(6.5, 8, z=30)), [socket]))


_PART_MASS_G = (80 * 50 * 12 - 2 * PI * 64 * 12) * 7.85 / 1000

TASKS = [
    {"id": "plate", "title": "Lochplatte", "reference": ref_plate,
     "prompt": "Erstelle eine Platte 100 x 60 x 8 mm mit vier durchgehenden Bohrungen 6,5 mm Durchmesser, Bohrungsmitten "
               "jeweils 10 mm von den Kanten." + SAVE,
     "checks": [("solids", 1), ("bbox", [8, 60, 100]), ("volume", 100 * 60 * 8 - 4 * PI * 3.25 ** 2 * 8), ("cylinders", 3.25, 4)]},
    {"id": "flange", "title": "Flansch mit Lochkreis", "reference": ref_flange,
     "prompt": "Ein Flansch: Scheibe 120 mm Durchmesser, 12 mm dick, Mittelbohrung 40 mm und sechs Bohrungen 11 mm gleichmaessig "
               "auf einem Lochkreis von 90 mm." + SAVE,
     "checks": [("solids", 1), ("bbox", [12, 120, 120]), ("volume", PI * 12 * (60 ** 2 - 20 ** 2 - 6 * 5.5 ** 2)),
                ("cylinders", 5.5, 6), ("cylinders", 20, 1)]},
    {"id": "shaft", "title": "Abgesetzte Welle", "reference": ref_shaft,
     "prompt": "Konstruiere eine abgesetzte Welle aus drei Absaetzen hintereinander: 20 mm Durchmesser x 30 mm lang, dann 30 mm x 40 mm, "
               "dann 16 mm x 25 mm. Beide Stirnkanten bekommen eine Fase 1 mm x 45 Grad." + SAVE,
     "checks": [("solids", 1), ("bbox", [30, 30, 95]), ("volume", 42676.0), ("cylinders", 15, 1)]},
    {"id": "enclosure", "title": "Offenes Gehaeuse", "reference": ref_enclosure,
     "prompt": "Ein oben offenes Gehaeuse, aussen 80 x 50 x 30 mm, Wandstaerke und Boden 2 mm." + SAVE,
     "checks": [("solids", 1), ("bbox", [30, 50, 80]), ("volume", 80 * 50 * 30 - 76 * 46 * 28)]},
    {"id": "parametric", "title": "Parametrischer Quader", "reference": ref_parametric,
     "prompt": "Erstelle einen Quader, dessen Masse ueber ein VarSet mit dem Namen Params und den Variablen Length, Width und Height "
               "gesteuert werden (80, 40, 10 mm). Wenn ich eine Variable aendere, muss das Modell folgen." + SAVE,
     "checks": [("solids", 1), ("bbox", [10, 40, 80]), ("follows", "Params", "Length", 120, [10, 40, 120])]},
    {"id": "bracket", "title": "Winkel mit Verrundung", "reference": ref_bracket,
     "prompt": "Ein Montagewinkel: ein Schenkel 60 mm, der andere 40 mm lang (Aussenmasse), 30 mm breit, 5 mm dick, innen mit Radius "
               "5 mm verrundet. In jedem Schenkel zwei durchgehende Bohrungen 5,5 mm mittig in der Breite, sinnvoll verteilt." + SAVE,
     "checks": [("solids", 1), ("bbox", [30, 40, 60]), ("volume", 13936.0), ("cylinders", 2.75, 4), ("cylinders", 5, 1)]},
    {"id": "change", "title": "Vorhandenes Modell aendern", "setup": setup_change, "reference": ref_change,
     "prompt": "Oeffne {out}/start.FCStd. Mache die Platte 15 mm statt 10 mm dick und bringe in der Mitte eine durchgehende Bohrung "
               "mit 20 mm Durchmesser an." + SAVE,
     "checks": [("solids", 1), ("bbox", [15, 50, 70]), ("volume", 70 * 50 * 15 - PI * 100 * 15), ("cylinders", 10, 1)]},
    {"id": "grid", "title": "Lochraster", "reference": ref_grid,
     "prompt": "Eine Lochplatte 120 x 90 x 4 mm mit 20 Bohrungen 4 mm Durchmesser im Raster 5 x 4, Abstand 20 mm in beide Richtungen, "
               "Raster mittig auf der Platte." + SAVE,
     "checks": [("solids", 1), ("bbox", [4, 90, 120]), ("volume", 120 * 90 * 4 - 20 * PI * 4 * 4), ("cylinders", 2, 20)]},
    {"id": "hinge", "title": "Scharnier-Baugruppe", "reference": ref_hinge,
     "prompt": "Baue eine Baugruppe aus zwei Platten 60 x 40 x 5 mm, jede mit einer 6-mm-Bohrung nahe einer kurzen Seite. Eine Platte "
               "ist fest, die andere soll sich wie ein Scharnier um die Bohrung drehen koennen." + SAVE,
     "checks": [("type", "Assembly::AssemblyObject", 1), ("type", "App::Link", 2), ("joint", "Revolute")]},
    {"id": "joints", "title": "Abstand und Winkel", "reference": ref_joints,
     "prompt": "Baue eine Baugruppe: eine feste Grundplatte 100 x 80 x 10 mm, darueber parallel eine Deckplatte 100 x 80 x 5 mm mit 15 mm "
               "Abstand zwischen den Platten, und eine Klappe 60 x 40 x 5 mm, die 40 Grad schraeg zur Grundplatte steht. Lege die Lage mit "
               "einem Abstandsgelenk und einem Winkelgelenk fest (keine festen Gelenke)." + SAVE,
     "checks": [("type", "App::Link", 3), ("joint", "Distance"), ("joint", "Angle"), ("link_gap", 15), ("link_angle", 40)]},
    {"id": "lidded", "title": "Gehaeuse mit Deckel", "reference": ref_lidded,
     "prompt": "Ich brauche ein Elektronikgehaeuse 90 x 60 x 35 mm (Aussenmasse mit Deckel), Wandstaerke 2 mm, mit abnehmbarem Deckel, "
               "der mit vier M3-Schrauben befestigt wird." + SAVE,
     "checks": [("solids", 2), ("bbox", [35, 60, 90]), ("cylinders", 1.25, 4), ("cylinders", 1.7, 4)]},
    {"id": "screwjoint", "title": "Zwei Platten verschrauben", "setup": setup_plates, "reference": ref_plates,
     "prompt": "Oeffne {out}/start.FCStd. Verschraube die obere Platte mit dem Block darunter: vier M5-Zylinderschrauben mit "
               "Innensechskant, Kopf versenkt, je 8 mm von den Raendern, Gewinde im Block." + SAVE,
     "checks": [("solids", 2), ("cylinders", 2.75, 4), ("cylinders", 5.0, 4), ("cylinders", 2.1, 4)]},
    {"id": "drawing", "title": "Zeichnung", "setup": setup_part, "reference": ref_drawing,
     "prompt": "Oeffne {out}/start.FCStd. Erstelle fuer das Teil eine technische Zeichnung auf A4 mit Vorder- und Draufsicht und "
               "mindestens zwei Massen und exportiere sie als {out}/drawing.pdf." + SAVE,
     "checks": [("type", "TechDraw::DrawPage", 1), ("type", "TechDraw::DrawViewPart", 2), ("type", "TechDraw::DrawViewDimension", 2),
                ("file", "drawing.pdf")]},
    {"id": "export", "title": "STEP und STL", "reference": ref_export,
     "prompt": "Erstelle einen Block 40 x 30 x 20 mm mit einer durchgehenden 10-mm-Bohrung in der Mitte der 40x30-Flaeche und exportiere "
               "ihn als {out}/part.step und {out}/part.stl." + SAVE,
     "checks": [("solids", 1), ("volume", 40 * 30 * 20 - PI * 25 * 20), ("file", "part.step"), ("file", "part.stl")]},
    {"id": "mass", "title": "Masse bestimmen", "setup": setup_part, "reference": ref_mass,
     "prompt": "Oeffne {out}/start.FCStd. Wie schwer ist das Teil aus Stahl (7,85 g/cm3)? Nenne die Masse in Gramm.",
     "checks": [("answer", _PART_MASS_G)]},
    {"id": "spring", "title": "Druckfeder", "reference": ref_spring,
     "prompt": "Modelliere eine Druckfeder als Volumenkoerper: Drahtdurchmesser 2 mm, mittlerer Windungsdurchmesser 20 mm, Steigung "
               "5 mm, 8 Windungen." + SAVE,
     "checks": [("solids", 1), ("volume", PI * 8 * math.hypot(PI * 20, 5))]},
    {"id": "screw", "title": "Zylinderschraube", "reference": ref_screw,
     "prompt": "Modelliere eine Zylinderschraube mit Innensechskant M8 x 30 nach DIN 912 ohne Gewindegaenge: Kopf 13 mm Durchmesser und "
               "8 mm hoch, Schaft 8 mm und 30 mm lang, Innensechskant Schluesselweite 6 mm, 4 mm tief." + SAVE,
     "checks": [("solids", 1), ("bbox", [13, 13, 38]), ("volume", PI * (6.5 ** 2 * 8 + 16 * 30) - math.sqrt(3) / 2 * 36 * 4)]},
]
