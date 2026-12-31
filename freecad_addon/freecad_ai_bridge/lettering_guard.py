"""Checks editable lettering (native ShapeString chain) after a change.

The chain is made of native features, so FreeCAD recomputes any new String without judging the result. Every
transaction of the bridge therefore asks here whether an editable lettering it changed is still sound, and rolls the
change back when it is not. Changes made outside the bridge (GUI, developer-mode code) are not seen.

The module imports FreeCAD only inside its functions, so transactions can use it with any document object.
"""
import os

MARK = "MCPLettering"


def _marked(doc):
    found = []
    for obj in getattr(doc, "Objects", []):
        properties = getattr(obj, "PropertiesList", None)
        if isinstance(properties, list) and MARK in properties:
            found.append(obj)
    return found


def mark(obj):
    obj.addProperty("App::PropertyBool", MARK, "MCP", "Editable lettering, checked after every change")
    setattr(obj, MARK, True)
    obj.setEditorMode(MARK, 2)


def _chain(obj):
    """The features of one lettering; None when it has been taken apart."""
    owner, tool = getattr(obj, "Base", None), getattr(obj, "Tool", None)
    shell = binder = None
    extrusion = tool
    if tool is not None and tool.TypeId == "Part::Common":
        extrusion, shell = tool.Base, tool.Tool
        binder = getattr(shell, "Source", None)
        if binder is None:
            return None
    profile = getattr(extrusion, "Base", None)
    if owner is None or profile is None:
        return None
    lines = list(profile.Links) if profile.TypeId == "Part::Compound" else [profile]
    if not lines or any("String" not in line.PropertiesList for line in lines):
        return None
    features = [*lines, *(item for item in (profile, binder, shell, extrusion, tool, obj) if item is not None)]
    return {"owner": owner, "binder": binder, "extrusion": extrusion, "profile": profile, "lines": lines,
            "features": features}


def problem(obj):
    """Why this editable lettering is not sound, or None."""
    import Part

    chain = _chain(obj)
    if chain is None:
        return None
    lines, owner = chain["lines"], chain["owner"]
    for line in lines:
        font = line.FontFile
        if not line.String.strip():
            return "a line of the text is empty"
        if not font or (not font.startswith(".") and not os.path.isfile(font)):
            return "the font file does not exist"
        # a ShapeString without outlines keeps its previous shape, so the string is asked, not the shape
        try:
            outlines = any(Part.makeWireString(line.String, font, 10.0, 0.0))
        except Exception:
            outlines = False
        if not outlines or line.Shape.isNull() or not line.Shape.Faces:
            return "the font produces no outline for the text"
    if any("Invalid" in item.State for item in chain["features"]):
        return "a feature of the text failed to compute"
    for number, first in enumerate(lines):
        for second in lines[number + 1:]:
            if first.Shape.BoundBox.intersect(second.Shape.BoundBox) and first.Shape.common(second.Shape).Area > 1e-6:
                return "lines of the text overlap; increase line_spacing"
    off_face = (_on_cylinder if chain["binder"] is not None else _on_plane)(chain)
    if off_face:
        return off_face
    shape = obj.Shape
    if shape.isNull() or not shape.isValid():
        return "the lettered part is not a valid solid"
    if len(shape.Solids) != len(owner.Shape.Solids):
        return "parts of the text would float free; check that it lies completely on the face"
    if abs(shape.Volume - owner.Shape.Volume) <= 1e-6:
        return "the text does not touch the part"
    return None


def _on_plane(chain):
    support = chain["lines"][0].AttachmentSupport
    try:
        face = chain["owner"].Shape.getElement(support[0][1][0])
    except Exception:
        return "the lettered face no longer exists"
    flat = chain["profile"].Shape
    if flat.Area - flat.common(face).Area > 1e-4 * flat.Area:
        return "the text runs off the face (or over a hole in it)"
    return None


def _on_cylinder(chain):
    """The letters are pushed radially from the axis; all of each one must come out on the chosen cylinder face."""
    import FreeCAD
    import Part

    faces = chain["binder"].Shape.Faces
    if len(faces) != 1 or not isinstance(faces[0].Surface, Part.Cylinder):
        return "the lettered cylinder face no longer exists"
    face = faces[0]
    center, axis, radius = face.Surface.Center, FreeCAD.Vector(face.Surface.Axis), float(face.Surface.Radius)
    placement = chain["lines"][0].Placement
    radial = placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    if abs(radial.dot(axis)) > 1e-6 or abs((placement.Base - center).dot(radial)) > 1e-4:
        return "the cylinder moved and the text did not follow"
    flat = chain["profile"].Shape
    local = flat.copy()
    frame = FreeCAD.Placement(center, FreeCAD.Rotation(axis.cross(radial), axis, radial, "XYZ"))
    local.Placement = frame.inverse().multiply(local.Placement)
    box = local.optimalBoundingBox()
    if max(abs(box.XMin), abs(box.XMax)) > 0.8 * radius:
        return f"the text is too wide for radius {radius:g} mm (at most 0.8 x radius to each side of its anchor)"
    reach = abs(box.YMin) + abs(box.YMax) + face.BoundBox.DiagonalLength + (placement.Base - center).Length
    whole = Part.makeCylinder(radius, 2 * reach, center - axis * reach, axis)
    lateral = next(item for item in whole.Faces if isinstance(item.Surface, Part.Cylinder))
    prism = chain["extrusion"].Shape
    wanted = prism.common(lateral).Area
    # wrapped letters are never smaller than the flat ones; less means the prisms do not reach the surface
    if wanted < flat.Area * (1 - 1e-4) or wanted - prism.common(face).Area > 1e-4 * wanted:
        return "the text runs off the face (or over a hole in it)"
    return None


def _signature(chain):
    """Changes whenever a feature of the lettering or the lettered part got a new shape; cheap, no boolean."""
    features = [chain["owner"], *chain["features"]]
    return (tuple(0 if item.Shape.isNull() else item.Shape.hashCode() for item in features),
            tuple("Invalid" in item.State for item in features),
            tuple((line.String, line.FontFile) for line in chain["lines"]))


def snapshot(doc):
    """State of every lettering before a change; None for one that must not be judged after it (waiting for a recompute,
    so whatever it shows afterwards is not the doing of this change)."""
    before = {}
    for obj in _marked(doc):
        chain = _chain(obj)
        pending = chain is None or any("Touched" in item.State for item in chain["features"])
        before[obj.Name] = None if pending else _signature(chain)
    return before


def verify(doc, before):
    """Refuse (and thereby roll back) a change that leaves a lettering it touched unsound."""
    for obj in _marked(doc):
        chain = _chain(obj)
        if chain is None or (obj.Name in before and before[obj.Name] in (None, _signature(chain))):
            continue
        reason = problem(obj)
        if reason:
            from freecad_ai_bridge.contracts import BridgeError

            raise BridgeError("invalid_arguments", f"Editable lettering '{obj.Label}': {reason}. The change was refused.",
                              [{"document": doc.Name, "object": obj.Name}])
