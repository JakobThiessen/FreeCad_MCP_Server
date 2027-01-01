"""Sheet metal on top of the third-party SheetMetal workbench (LGPL, installed by the user with FreeCAD's Addon Manager).

Nothing of the workbench is copied or downloaded here; its feature classes are called, so the results stay editable in FreeCAD.
"""

import csv
import math
import os

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError

_INSTALL = ("The SheetMetal workbench is not installed in this FreeCAD. Install it once with Tools > Addon manager > SheetMetal, "
            "then restart FreeCAD.")
BEND_SIDES = ("Outside", "Inside", "Middle")
LENGTH_SPECS = ("Leg", "Outer Sharp", "Inner Sharp", "Tangential")
BEND_TYPES = ("Material Outside", "Material Inside", "Thickness Outside", "Offset")
RELIEF_TYPES = ("Rectangle", "Round")
HEM_TYPES = ("Flat", "Open", "Teardrop", "Rolled")
FOLD_POSITIONS = ("middle", "backward", "forward", "intersection of planes")
SHAPE_TYPES = ("Flat", "L-Shape", "U-Shape", "Tub", "Hat", "Box")
CORNER_TYPES = ("Circle", "Circle-Scaled", "Square", "Square-Scaled", "Weld", "Weld-Scaled")
MAX_PLAIN_STRETCH = 0.25    # mean stretch above which a forming is flagged (deep-drawing steels stretch roughly 25..40 %)


def _modules(*names):
    import importlib

    try:
        return [importlib.import_module(name) for name in names]
    except ImportError as error:
        missing = getattr(error, "name", "") or ""
        message = _INSTALL if missing.startswith(("SheetMetal", "smwb")) else f"SheetMetal cannot be loaded: {error}"
        raise BridgeError("unsupported_feature", message) from error


def _document(doc_name):
    doc = FreeCAD.listDocuments().get(doc_name)
    if doc is None:
        raise BridgeError("document_not_found", f"Document '{doc_name}' is not open", [{"document": doc_name}])
    return doc


def _body_of(obj):
    parent = obj.getParentGeoFeatureGroup()
    return parent if parent is not None and parent.TypeId == "PartDesign::Body" else None


def _new_feature(doc, source, name):
    body = _body_of(source)
    obj = doc.addObject("PartDesign::FeaturePython" if body else "Part::FeaturePython", name)
    return obj, body


def _finish(doc, obj, body, hide, proxy_view):
    if body is not None:
        body.addObject(obj)
    if FreeCAD.GuiUp:
        proxy_view(obj.ViewObject)
        hide.ViewObject.Visibility = False
    _check_solid(doc, obj)


def _check_solid(doc, obj):
    doc.recompute()
    if obj.Shape.isNull() or not obj.Shape.isValid() or "Invalid" in obj.State or not obj.Shape.Solids:
        raise BridgeError("invalid_geometry", f"SheetMetal could not build '{obj.Label}'; check radius, lengths and the selected geometry",
                          [{"document": doc.Name}])


def _summary(doc, obj):
    box = obj.Shape.BoundBox
    return {"reference": {"document": doc.Name, "object": obj.Name}, "label": obj.Label, "volume_mm3": obj.Shape.Volume,
            "size_mm": [box.XLength, box.YLength, box.ZLength], "warnings": []}


def create_base(doc_name: str, sketch_name: str, thickness_mm: float, radius_mm: float = 1.0, length_mm: float = None,
                bend_side: str = "Outside", reverse: bool = False, name: str = "BaseWall") -> dict:
    """A flat plate from a closed sketch, or a bent wall from an open polyline extruded by length_mm."""
    doc = _document(doc_name)
    sketch = doc.getObject(sketch_name)
    if sketch is None or not sketch.isDerivedFrom("Sketcher::SketchObject"):
        raise BridgeError("object_not_found", f"'{sketch_name}' is not a sketch of this document", [{"document": doc.Name}])
    wires = sketch.Shape.Wires
    if not wires:
        raise BridgeError("invalid_geometry", "The sketch has no wire")
    closed = all(wire.isClosed() for wire in wires)
    if not closed and length_mm is None:
        raise BridgeError("invalid_arguments", "length_mm is required for an open sketch profile")
    commands, = _modules("SheetMetalBaseCmd")
    obj, body = _new_feature(doc, sketch, name)
    commands.SMBaseBend(obj, sketch)
    obj.Label = name
    obj.Thickness, obj.Radius, obj.BendSide, obj.Reverse, obj.MidPlane = thickness_mm, radius_mm, bend_side, reverse, False
    if length_mm is not None:
        obj.Length = length_mm
    _finish(doc, obj, body, sketch, lambda view: commands.SMBaseViewProvider(view))
    return dict(_summary(doc, obj), profile="closed" if closed else "open")


def _edges(doc_name, selections):
    """Revision-checked edge/side-face selections of one sheet metal object; returns (document, object, [names])."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    source, names = None, []
    for selection in selections:
        owner_doc, owner, _element, kind = geometry_ops._resolve(selection)
        if owner_doc is not doc or (source is not None and owner != source) or kind not in ("edge", "face"):
            raise BridgeError("invalid_arguments", "All selections must be edges (or side faces) of one object in this document")
        source = owner
        names.append(selection["subelement"])
    _require_tip(doc, source)
    return doc, source, names


def _require_tip(doc, source):
    if _body_of(source) is not None and _body_of(source).Tip != source:
        raise BridgeError("invalid_reference", f"Select the geometry on the Body Tip '{_body_of(source).Tip.Name}'", [{"document": doc.Name}])


def add_flange(doc_name: str, selections: list, length_mm: float, angle_deg: float = 90.0, radius_mm: float = 1.0,
               length_spec: str = "Leg", bend_type: str = "Material Outside", invert: bool = False, gap_left_mm: float = 0.0,
               gap_right_mm: float = 0.0, name: str = "Flange", miter_left_deg: float = 0.0, miter_right_deg: float = 0.0,
               auto_miter: bool = True, relief_type: str = "Rectangle", relief_width_mm: float = 0.8,
               relief_depth_mm: float = 1.0) -> dict:
    """Bend a wall up at one or more edges of a sheet metal feature (revision-checked selections of the same object)."""
    doc, source, names = _edges(doc_name, selections)
    commands, = _modules("SheetMetalCmd")
    obj, body = _new_feature(doc, source, name)
    commands.SMBendWall(obj, source, names)
    obj.Label = name
    obj.length, obj.angle, obj.radius, obj.invert = length_mm, angle_deg, radius_mm, invert
    obj.LengthSpec, obj.BendType, obj.gap1, obj.gap2 = length_spec, bend_type, gap_left_mm, gap_right_mm
    obj.miterangle1, obj.miterangle2 = miter_left_deg, miter_right_deg
    obj.AutoMiter = auto_miter and not (miter_left_deg or miter_right_deg)   # the workbench lets AutoMiter override the angles
    obj.reliefType, obj.reliefw, obj.reliefd = relief_type, relief_width_mm, relief_depth_mm
    _finish(doc, obj, body, source, lambda view: commands.SMViewProviderTree(view))
    return _summary(doc, obj)


def add_hem(doc_name: str, selections: list, hem_type: str = "Flat", width_mm: float = 10.0, opening_mm: float = 1.0,
            radius_mm: float = 1.0, bend_type: str = "Material Outside", invert: bool = False, gap_left_mm: float = 0.0,
            gap_right_mm: float = 0.0, name: str = "Hem") -> dict:
    """Fold the edge back onto the sheet (flat, open, teardrop) or roll it."""
    doc, source, names = _edges(doc_name, selections)
    commands, = _modules("SheetMetalHem")
    obj, body = _new_feature(doc, source, name)
    commands.SMHem(obj, source, names)
    obj.Label = name
    obj.HemType, obj.width, obj.opening, obj.radius = hem_type, width_mm, opening_mm, radius_mm
    obj.BendType, obj.invert, obj.gap1, obj.gap2 = bend_type, invert, gap_left_mm, gap_right_mm
    try:
        _finish(doc, obj, body, source, lambda view: commands.SMViewProviderTree(view))
    except BridgeError as error:
        raise BridgeError(error.code, f"{error}. The hem width must be at least radius + thickness.", [{"document": doc.Name}]) from error
    return _summary(doc, obj)


def fold(doc_name: str, selection: dict, sketch_name: str, angle_deg: float = 90.0, radius_mm: float = 1.0,
         position: str = "middle", bend_down: bool = False, move_other_side: bool = False, k_factor: float = 0.4,
         name: str = "Fold") -> dict:
    """Bend a flat area of the sheet along a straight sketch line lying on the selected face."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    owner_doc, source, face, kind = geometry_ops._resolve(selection)
    if owner_doc is not doc or kind != "face" or face.Surface.TypeId != "Part::GeomPlane":
        raise BridgeError("invalid_arguments", "selection must be a planar face of the sheet metal part in this document")
    _require_tip(doc, source)
    sketch = doc.getObject(sketch_name)
    if sketch is None or not sketch.isDerivedFrom("Sketcher::SketchObject"):
        raise BridgeError("object_not_found", f"'{sketch_name}' is not a sketch of this document", [{"document": doc.Name}])
    edges = sketch.Shape.Edges
    if len(edges) != 1 or type(edges[0].Curve).__name__ not in ("Line", "LineSegment"):
        raise BridgeError("invalid_geometry", "The bend sketch needs exactly one straight line", [{"document": doc.Name}])
    plane = face.Surface
    if any(abs(plane.Axis.dot(edges[0].valueAt(at) - plane.Position)) > 1e-5 for at in (edges[0].FirstParameter, edges[0].LastParameter)):
        raise BridgeError("invalid_geometry", "The bend line must lie in the plane of the selected face (and reach past both of its edges)",
                          [{"document": doc.Name}])
    commands, = _modules("SheetMetalFoldCmd")
    obj, body = _new_feature(doc, source, name)
    commands.SMFoldWall(obj, source, [selection["subelement"]], sketch)
    obj.Label = name
    obj.radius, obj.angle, obj.kfactor, obj.Position = radius_mm, angle_deg, k_factor, position
    obj.invert, obj.invertbend = bend_down, move_other_side
    if FreeCAD.GuiUp:
        sketch.ViewObject.Visibility = False
    _finish(doc, obj, body, source, lambda view: commands.SMFoldViewProvider(view))
    return _summary(doc, obj)


def create_shape(doc_name: str, shape_type: str, thickness_mm: float, length_mm: float, width_mm: float, height_mm: float = 10.0,
                 flange_width_mm: float = 5.0, radius_mm: float = 1.0, fill_gaps: bool = True, name: str = "Shape",
                 radii_mm: dict = None) -> dict:
    """A ready-made bent shape (flat, L, U, tub, hat, box); outer dimensions, centred on the origin, base at z = 0.

    radii_mm gives single bends their own inner radius; the others use radius_mm.
    """
    doc = _document(doc_name)
    radii = {key: value for key, value in (radii_mm or {}).items() if value is not None and value != radius_mm}
    if radii:
        return _shape_with_radii(doc, shape_type, thickness_mm, length_mm, width_mm, height_mm, flange_width_mm,
                                 radius_mm, radii, fill_gaps, name)
    bend = thickness_mm + radius_mm
    folds = {"Flat": 0, "L-Shape": 1, "U-Shape": 2}.get(shape_type, 4)
    needed = 4 * bend if shape_type in ("Hat", "Box") else 2 * bend
    if folds and height_mm <= needed or folds >= 2 and width_mm <= 2 * bend or folds == 4 and length_mm <= 2 * bend:
        raise BridgeError("invalid_arguments", "width, length and height are outer sizes and must leave room for the bends "
                          f"(each bend takes radius + thickness = {bend:g} mm)")
    commands, = _modules("SheetMetalBaseShapeCmd")
    obj = doc.addObject("Part::FeaturePython", name)
    commands.SMBaseShape(obj)
    obj.Label = name
    obj.shapeType, obj.thickness, obj.radius, obj.fillGaps = shape_type, thickness_mm, radius_mm, fill_gaps
    obj.length, obj.width, obj.height, obj.flangeWidth, obj.originLoc = length_mm, width_mm, height_mm, flange_width_mm, "0,0"
    if FreeCAD.GuiUp:
        commands.SMBaseShapeViewProviderFlat(obj.ViewObject)
    _check_solid(doc, obj)
    return _summary(doc, obj)


# side of the base plate: (axis, sign) as SheetMetal's own shapes use them
_SIDES = {"plus_y": (1, 1), "minus_y": (1, -1), "plus_x": (0, 1), "minus_x": (0, -1)}
BOX_LIP_GAP = 1.0     # mm at each end of a Box lip; with less the workbench cannot unfold differing radii
_SHAPE_SIDES = {"Flat": (), "L-Shape": ("plus_y",), "U-Shape": ("plus_y", "minus_y"), "Tub": tuple(_SIDES),
                "Hat": tuple(_SIDES), "Box": tuple(_SIDES)}


def _side_face(shape, side, point, top):
    """The planar face nearest to the computed point that looks to that side (top: the upward end of the wall there)."""
    axis, sign = _SIDES[side]
    wanted = FreeCAD.Vector(0, 0, 1) if top else FreeCAD.Vector(sign if axis == 0 else 0, sign if axis == 1 else 0, 0)
    found = [((face.CenterOfGravity - FreeCAD.Vector(*point)).Length, number) for number, face in enumerate(shape.Faces, 1)
             if face.Surface.TypeId == "Part::GeomPlane" and face.normalAt(0, 0).dot(wanted) > 0.9999]
    if not found:
        raise BridgeError("operation_failed", f"Could not find the {side} face of the shape")
    return f"Face{min(found)[1]}"


def _shape_with_radii(doc, shape_type, thickness, length, width, height, flange_width, radius, radii, fill_gaps, name):
    """The same shape as SheetMetal's, built as a flat plate plus flange features, one per wall level and radius."""
    sides = _SHAPE_SIDES[shape_type]
    two_levels = shape_type in ("Hat", "Box")
    allowed = list(sides) + (["flange_" + side for side in sides] if two_levels else [])
    unknown = sorted(set(radii) - set(allowed))
    if unknown:
        raise BridgeError("invalid_arguments", f"{shape_type} has no bend {', '.join(unknown)}; "
                          f"its bends are: {', '.join(allowed) or 'none'}")
    wall = {side: radii.get(side, radius) for side in sides}
    lip = {side: radii.get("flange_" + side, radius) for side in sides} if two_levels else {}
    taken = {side: thickness + wall.get(side, 0) if side in wall else 0 for side in _SIDES}
    legs = {side: height - taken[side] - (thickness + lip[side] if two_levels else 0) for side in sides}
    base_x = length - taken["plus_x"] - taken["minus_x"]
    base_y = width - taken["plus_y"] - taken["minus_y"]
    if min([base_x, base_y] + list(legs.values()) + [flange_width - value for value in lip.values()]) <= 1e-6:
        raise BridgeError("invalid_arguments", "width, length, height and flange width are outer sizes and must leave room "
                          "for the bends (each bend takes its radius + thickness)")
    commands, base_commands = _modules("SheetMetalCmd", "SheetMetalBaseShapeCmd")
    plate = doc.addObject("Part::FeaturePython", name + "Plate")
    base_commands.SMBaseShape(plate)
    plate.Label = name + " plate"
    plate.shapeType, plate.thickness, plate.radius = "Flat", thickness, radius
    plate.length, plate.width, plate.originLoc = base_x, base_y, "0,0"
    # like SheetMetal's shapes: the outer sizes are centred, an L shape centres its base plate
    shift_x = (taken["minus_x"] - taken["plus_x"]) / 2.0
    shift_y = 0.0 if shape_type == "L-Shape" else (taken["minus_y"] - taken["plus_y"]) / 2.0
    plate.Placement.Base = FreeCAD.Vector(shift_x, shift_y, 0)
    if FreeCAD.GuiUp:
        base_commands.SMBaseShapeViewProviderFlat(plate.ViewObject)
    _check_solid(doc, plate)

    levels = [(False, wall)] + ([(True, lip)] if two_levels else [])
    current, number = plate, 0
    for top, values in levels:
        for value in sorted(set(values.values())):
            group = [side for side in sides if values[side] == value]
            # walls of equal radius can still differ in leg length if their wall radius differs
            for leg in sorted({flange_width - value if top else legs[side] for side in group}):
                members = [side for side in group if (flange_width - value if top else legs[side]) == leg]
                faces = []
                for side in members:
                    axis, sign = _SIDES[side]
                    reach = (base_x, base_y)[axis] / 2.0 + (wall[side] + thickness / 2.0 if top else 0.0)
                    point = [shift_x, shift_y, thickness + wall[side] + legs[side] if top else thickness / 2.0]
                    point[axis] += sign * reach
                    faces.append(_side_face(current.Shape, side, point, top))
                together = len(members) == len(sides)     # one feature for all sides can mitre and close its corners
                number += 1
                obj = doc.addObject("Part::FeaturePython", f"{name}Bend")
                commands.SMBendWall(obj, current, faces)
                obj.Label = f"{name} bend {number}"
                obj.length, obj.angle, obj.radius = leg, 90.0, value
                obj.invert = top and shape_type == "Hat"
                obj.LengthSpec, obj.BendType, obj.AutoMiter = "Leg", "Material Outside", fill_gaps and together
                obj.gap1 = obj.gap2 = 0.0
                if top and shape_type == "Box":     # inward lips: mitre with a small gap, touching lips break the unfolding
                    obj.miterangle1 = obj.miterangle2 = 45.0
                    obj.gap1 = obj.gap2 = BOX_LIP_GAP
                    obj.AutoMiter = False
                obj.maxExtendDist = 999999
                if FreeCAD.GuiUp:
                    commands.SMViewProviderTree(obj.ViewObject)
                    current.ViewObject.Visibility = False
                _check_solid(doc, obj)
                current = obj
    current.Label = name
    result = _summary(doc, current)
    result["features"] = [plate.Name] + [obj.Name for obj in doc.Objects if obj.Label.startswith(f"{name} bend ")] + [current.Name]
    result["features"] = list(dict.fromkeys(result["features"]))
    result["bend_radii_mm"] = {**wall, **{"flange_" + side: value for side, value in lip.items()}}
    result["warnings"].append("Bends with different radii: built as a plate plus flange features (each editable); corners "
                              "between bends of different features are not closed. Changing outer sizes needs a new shape.")
    return result


def from_solid(doc_name: str, selections: list, thickness_mm: float, radius_mm: float = 1.0, invert: bool = False,
               name: str = "SolidToSheet") -> dict:
    """Turn a solid into a sheet part: selected faces are removed, selected edges are ripped open, the other edges become bends."""
    from freecad_ai_bridge import geometry_ops

    doc, source, names = _edges(doc_name, selections)
    if not any(item.startswith("Face") for item in names):
        raise BridgeError("invalid_arguments", "Select at least one face to remove (the opening), plus the edges to rip")
    if not geometry_ops._shape(doc.Name, source.Name)[2].Solids:
        raise BridgeError("invalid_reference", f"'{source.Name}' is not a solid", [{"document": doc.Name}])
    commands, = _modules("SheetMetalFromSolid")
    obj, body = _new_feature(doc, source, name)
    commands.SMFromSolid(obj, source, names)
    obj.Label = name
    obj.Thickness, obj.Radius, obj.Invert = thickness_mm, radius_mm, invert
    _finish(doc, obj, body, source, lambda view: commands.SMFromSolidViewProvider(view))
    return _summary(doc, obj)


def rip(doc_name: str, selections: list, gap_mm: float = 1.0, name: str = "Rip") -> dict:
    """Open a gap along edges of a thin-walled solid so that it can be unfolded."""
    doc, source, names = _edges(doc_name, selections)
    commands, = _modules("SheetMetalJunction")
    obj, body = _new_feature(doc, source, name)
    before = source.Shape.Volume
    commands.SMJunction(obj, source, names)
    obj.Label = name
    obj.gap = gap_mm
    _finish(doc, obj, body, source, lambda view: commands.SMJViewProviderTree(view))
    if obj.Shape.Volume >= before - 1e-6:
        raise BridgeError("invalid_geometry", "Nothing was cut; rip needs edges where two walls of a thin-walled solid meet")
    return _summary(doc, obj)


def corner_relief(doc_name: str, selections: list, relief_type: str = "Circle", size_mm: float = 3.0, size_ratio: float = 1.5,
                  k_factor: float = 0.4, name: str = "CornerRelief") -> dict:
    """Relief cut where two bends meet at a corner (select one straight edge of each of the two bends)."""
    doc, source, names = _edges(doc_name, selections)
    if len(names) != 2 or not all(item.startswith("Edge") for item in names):
        raise BridgeError("invalid_arguments", "Select exactly two edges, one of each bend meeting at the corner")
    commands, = _modules("SheetMetalCornerReliefCmd")
    obj, body = _new_feature(doc, source, name)
    before = source.Shape.Volume
    commands.SMCornerRelief(obj, source, names)
    obj.Label = name
    obj.ReliefSketch, obj.Size, obj.SizeRatio, obj.kfactor = relief_type, size_mm, size_ratio, k_factor
    _finish(doc, obj, body, source, lambda view: commands.SMCornerReliefVP(view))
    if abs(obj.Shape.Volume - before) < 1e-6:
        raise BridgeError("invalid_geometry", "Nothing was cut; select the two bend edges that meet at one corner")
    return _summary(doc, obj)


def cutout(doc_name: str, selection: dict, sketch_name: str, outside: bool = False, name: str = "Cutout") -> dict:
    """Cut the closed outline of a sketch through the sheet, keeping the walls square to the sheet across bends."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    owner_doc, source, _face, kind = geometry_ops._resolve(selection)
    if owner_doc is not doc or kind != "face":
        raise BridgeError("invalid_arguments", "selection must be a face of the sheet metal part in this document")
    _require_tip(doc, source)
    sketch = doc.getObject(sketch_name)
    if sketch is None or not sketch.isDerivedFrom("Sketcher::SketchObject"):
        raise BridgeError("object_not_found", f"'{sketch_name}' is not a sketch of this document", [{"document": doc.Name}])
    if not sketch.Shape.Wires or not all(wire.isClosed() for wire in sketch.Shape.Wires):
        raise BridgeError("invalid_geometry", "The cut sketch needs closed outlines only", [{"document": doc.Name}])
    commands, = _modules("ExtrudedCutout")
    obj, body = _new_feature(doc, source, name)
    before = source.Shape.Volume
    commands.ExtrudedCutout(obj, sketch, (source, [selection["subelement"]]))
    obj.Label = name
    obj.CutSide = "Outside" if outside else "Inside"
    if FreeCAD.GuiUp:
        sketch.ViewObject.Visibility = False
    _finish(doc, obj, body, source, lambda view: commands.SMExtrudedCutoutVP(view))
    if obj.Shape.Volume >= before - 1e-6:
        raise BridgeError("invalid_geometry", "The sketch does not cut the sheet", [{"document": doc.Name}])
    return _summary(doc, obj)


def add_forming(doc_name: str, selection: dict, tool_selections: list, sketch_name: str = None, offset_x_mm: float = 0.0,
                offset_y_mm: float = 0.0, angle_deg: float = 0.0, name: str = "Forming") -> dict:
    """Stamp the shape of a tool solid into a planar sheet face, once at an offset from the face centre or at every sketch point."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    owner_doc, source, face, kind = geometry_ops._resolve(selection)
    if owner_doc is not doc or kind != "face" or face.Surface.TypeId != "Part::GeomPlane":
        raise BridgeError("invalid_arguments", "selection must be a planar face of the sheet metal part in this document")
    _require_tip(doc, source)
    tool, tool_faces = None, []
    for item in tool_selections:
        owner_doc, owner, tool_face, kind = geometry_ops._resolve(item)
        if owner_doc is not doc or kind != "face" or (tool is not None and owner != tool):
            raise BridgeError("invalid_arguments", "tool_selections must be faces of one tool solid in this document")
        tool = owner
        tool_faces.append(item["subelement"])
    if tool == source or not tool.Shape.Solids or tool.Shape.getElement(tool_faces[0]).Surface.TypeId != "Part::GeomPlane":
        raise BridgeError("invalid_arguments", "The tool must be another solid and its first face (the mounting face) must be planar")
    sketch = None
    if sketch_name is not None:
        sketch = doc.getObject(sketch_name)
        if sketch is None or not sketch.isDerivedFrom("Sketcher::SketchObject"):
            raise BridgeError("object_not_found", f"'{sketch_name}' is not a sketch of this document", [{"document": doc.Name}])
        # the workbench measures 3D offsets from the face centre: points off the face plane would lift the stamp
        points = [vertex.Point for vertex in sketch.Shape.Vertexes if not sketch.Shape.ancestorsOfType(vertex, _part().Edge)]
        points += [edge.Curve.Center for edge in sketch.Shape.Edges if hasattr(edge.Curve, "Center")]
        if not points:
            raise BridgeError("invalid_geometry", "The sketch needs points or circles that mark the positions", [{"document": doc.Name}])
        if any(abs(face.Surface.Axis.dot(point - face.Surface.Position)) > 1e-5 for point in points):
            raise BridgeError("invalid_geometry", "The position sketch must lie in the plane of the selected face", [{"document": doc.Name}])
    commands, = _modules("SheetMetalFormingCmd")
    obj, body = _new_feature(doc, source, name)
    commands.SMBendWall(obj, source, [selection["subelement"]], tool, tool_faces)
    obj.Label = name
    obj.OffsetX, obj.OffsetY, obj.angle = offset_x_mm, offset_y_mm, angle_deg
    if sketch is not None:
        obj.Sketch = sketch
    if FreeCAD.GuiUp:
        tool.ViewObject.Visibility = False
    before = source.Shape.Volume
    _finish(doc, obj, body, source, lambda view: commands.SMFormingVP(view))
    if len(obj.Shape.Solids) != 1 or abs(obj.Shape.Volume - before) < 1e-6:
        raise BridgeError("invalid_geometry", "The tool did not form the sheet; check the mounting face and the position",
                          [{"document": doc.Name}])
    result = _summary(doc, obj)
    # the CAD solid keeps the sheet thickness in the formed area; real material keeps its volume and gets thinner there
    thickness = float(obj.thickness.Value)
    positions = max(1, len(points)) if sketch is not None else 1
    footprint = tool.Shape.getElement(tool_faces[0]).Area * positions
    stretch = max(0.0, (obj.Shape.Volume - before) / (thickness * footprint))
    result["stretch_percent"] = round(100.0 * stretch, 1)
    result["mean_thickness_mm"] = round(thickness / (1.0 + stretch), 3)
    result["warnings"] = ["The flat pattern keeps the plain outline: the formed area is made by stretching, so the sheet gets thinner there."]
    if stretch > MAX_PLAIN_STRETCH:
        result["warnings"].append(f"About {100.0 * stretch:.0f} % mean stretch: likely to tear. Compare with the elongation of the "
                                  "material, reduce the depth or round the tool.")
    return result


def _part():
    import Part

    return Part


def _normal(face, point):
    return face.normalAt(*face.Surface.parameter(point))


def _same_axis(a, b):
    return a.Axis.cross(b.Axis).Length < 1e-6 and (b.Center - a.Center).cross(a.Axis).Length < 1e-5


def _walk(shape, start):
    """Walk one skin of the sheet from the start face over tangent edges, through plane and cylinder faces.

    Returns the faces in breadth-first order (each with the bends passed to reach it), the bends (pieces on one axis are
    one bend) and whether the walls form a closed loop (then there is no clear moved side per bend).
    """
    faces = shape.Faces
    cylinders = [item for item in faces if type(item.Surface).__name__ == "Cylinder"]
    groups, visits, closed = [], {start: {"index": start, "parent": None, "face": faces[start], "chain": (), "exit": (), "far": None, "piece": None}}, False
    order = [start]
    for index in order:                                     # grows while walking: breadth first
        here = visits[index]
        for edge in faces[index].Edges:
            point = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2.0)
            for other in shape.ancestorsOfType(edge, _part().Face):
                number = next(i for i, item in enumerate(faces) if item.isSame(other))
                kind = type(other.Surface).__name__
                if number == index or kind not in ("Plane", "Cylinder"):
                    continue
                if _normal(faces[index], point).dot(_normal(other, point)) < 0.9999:
                    continue
                if number in visits:
                    there = visits[number]
                    closed = closed or not (here["exit"] == there["chain"] or there["exit"] == here["chain"])
                    continue
                visit = {"index": number, "parent": index, "face": other, "chain": here["exit"], "exit": here["exit"], "far": here["far"], "piece": None}
                if kind == "Cylinder":
                    piece = _bend_piece(other, edge, cylinders)
                    if piece is not None:                   # else a tangent rounding without a second skin: not a bend
                        piece["group"] = group = _bend_group(groups, piece)
                        visit.update(piece=piece, exit=here["exit"] + (group,), far=(piece["far_point"], piece["far_direction"]))
                visits[number] = visit
                order.append(number)
    return [visits[number] for number in order], groups, closed


def _bend_piece(item, edge, cylinders):
    """One cylindrical face entered over a straight edge: radius, thickness and how it unrolls."""
    surface = item.Surface
    partners = [abs(other.Surface.Radius - surface.Radius) for other in cylinders
                if _same_axis(surface, other.Surface) and abs(other.Surface.Radius - surface.Radius) > 1e-6]
    if not partners:
        return None
    u0, u1, v0, v1 = item.ParameterRange
    point = item.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
    axis = surface.Axis if (surface.Axis.x, surface.Axis.y, surface.Axis.z) > (0, 0, 0) else surface.Axis * -1

    def radial(of):
        return of - surface.Center - axis * (of - surface.Center).dot(axis)

    middle = radial(point)
    concave = item.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0).dot(middle) < 0
    thickness = min(partners)
    entry = edge.valueAt(edge.FirstParameter)
    first = radial(entry)
    sense = 1.0 if axis.dot(first.cross(middle)) > 0 else -1.0
    tangent = axis.cross(first).normalize() * sense
    turn = FreeCAD.Rotation(axis, sense * math.degrees(u1 - u0))
    ends = sorted(vertex.Point.dot(axis) for vertex in item.Vertexes)
    return {"surface": surface, "radius": surface.Radius, "concave": concave,
            "inner": surface.Radius if concave else surface.Radius - thickness, "thickness": thickness, "angle": u1 - u0,
            "low": ends[0], "high": ends[-1], "axis": axis, "entry": entry, "tangent": tangent, "sense": sense,
            "far_point": entry - first + turn.multVec(first), "far_direction": turn.multVec(tangent)}


def _bend_group(groups, piece):
    for number, group in enumerate(groups):
        if group["concave"] == piece["concave"] and abs(group["radius"] - piece["radius"]) < 1e-6 \
                and _same_axis(group["surface"], piece["surface"]):
            group["low"], group["high"] = min(group["low"], piece["low"]), max(group["high"], piece["high"])
            group["angle"] = max(group["angle"], piece["angle"])
            group["pieces"] += 1
            return number
    groups.append(dict(piece, pieces=1))
    return len(groups) - 1


def _flat_layout(visits, groups, allowances):
    """Unroll the walked skin into the plane of the reference face; returns size and one bend line per bend.

    Coordinates: seen from the reference side, x along global X (global Y if the face is normal to X), origin at the lower
    left corner of the flat pattern.
    """
    start = visits[0]["face"]
    normal = _normal(start, start.Vertexes[0].Point)
    right = FreeCAD.Vector(1, 0, 0) if abs(normal.x) < 0.9 else FreeCAD.Vector(0, 1, 0)
    right = (right - normal * right.dot(normal)).normalize()
    up = normal.cross(right)
    placed, boxes, lines = {}, [], {}
    for visit in visits:
        move = placed.get(visit["parent"], FreeCAD.Placement())     # takes a point of this face into the reference plane
        piece = visit["piece"]
        if piece is None:
            placed[visit["index"]] = move
            face = visit["face"].copy()
            face.Placement = move.multiply(face.Placement)
            points = [point for edge in face.Edges for point in edge.discretize(33)]
            boxes += [(point.dot(right), point.dot(up)) for point in points]
        else:
            group = piece["group"]
            allowance = allowances[group]
            unturn = FreeCAD.Placement(FreeCAD.Vector(), FreeCAD.Rotation(piece["axis"], -piece["sense"] * math.degrees(piece["angle"])),
                                       piece["surface"].Center)
            shift = FreeCAD.Placement(piece["tangent"] * allowance, FreeCAD.Rotation())
            placed[visit["index"]] = move.multiply(shift).multiply(unturn)
            low, high = groups[group]["low"], groups[group]["high"]
            ends = [move.multVec(piece["entry"] + piece["axis"] * (at - piece["entry"].dot(piece["axis"]))
                                 + piece["tangent"] * (allowance / 2.0)) for at in (low, high)]
            lines.setdefault(group, [(point.dot(right), point.dot(up)) for point in ends])
    xs, ys = [x for x, _ in boxes], [y for _, y in boxes]
    origin = (min(xs), min(ys))

    def local(point):
        return [round(point[0] - origin[0], 3) + 0.0, round(point[1] - origin[1], 3) + 0.0]

    size = sorted([max(xs) - origin[0], max(ys) - origin[1]], reverse=True)
    return size, {group: sorted(local(point) for point in ends) for group, ends in lines.items()}


def _flange_lengths(visits, groups):
    """Straight length of the flat directly behind each bend, square to the bend line."""
    lengths = [0.0] * len(groups)
    for visit in visits:
        if visit["piece"] is None and visit["chain"]:
            point, direction = visit["far"]
            reach = max((at - point).dot(direction) for edge in visit["face"].Edges for at in edge.discretize(33))
            lengths[visit["chain"][-1]] = max(lengths[visit["chain"][-1]], reach)
    return lengths


def _bend_order(visits, bends):
    """Heuristic press order: outermost bends first, then by direction, shorter flange and shorter bend line."""
    chains = {}
    for visit in visits:
        if visit["piece"] is not None:
            chains.setdefault(visit["piece"]["group"], visit["exit"])
    order = sorted(range(len(bends)), key=lambda g: (-len(chains[g]), bends[g]["direction"] != "up", bends[g]["flange_length_mm"],
                                                     bends[g]["length_mm"], bends[g]["number"]))
    steps, done, previous = [], [], None
    for step, group in enumerate(order, 1):
        bend, chain = bends[group], chains[group]
        carried = sorted(bends[g]["number"] for g in done if group in chains[g])
        if carried:
            reason = f"carries the flange with bend(s) {carried}, which had to be formed while that flange was still flat"
        elif len(chain) > 1:
            reason = "outermost bend on its flange: form it before the bend(s) between it and the reference face"
        else:
            reason = "bend next to the reference face with nothing further out"
        reason += f"; flange {bend['flange_length_mm']:g} mm, bend line {bend['length_mm']:g} mm"
        if previous is not None and previous != bend["direction"]:
            reason += "; other bend direction, turn the sheet over"
        # walls already standing on the same side at an angle to this line limit the punch length
        walls = sorted(bends[g]["number"] for g in done if bends[g]["direction"] == bend["direction"] and len(chains[g]) == len(chain)
                       and chains[g][:-1] == chain[:-1] and _crosses(visits, g, group))
        if walls:
            reason += f"; wall(s) of bend(s) {walls} already stand beside this line, check that the punch fits between them"
        if bend["angle_deg"] > 150:
            reason += "; hem-like angle, usually pre-bent and then flattened with a hemming tool"
        steps.append({"step": step, "bend": bend["number"], "reason": reason})
        done.append(group)
        previous = bend["direction"]
    return steps


def _crosses(visits, first, second):
    axes = {visit["piece"]["group"]: visit["piece"]["axis"] for visit in visits if visit["piece"] is not None}
    return axes[first].cross(axes[second]).Length > 0.2


def bend_table(doc_name: str, selection: dict, k_factor: float = None, material_sheet: str = None, csv_path: str = None,
               overwrite: bool = False, press_brake: dict = None) -> dict:
    """Every bend seen from a planar reference face, its line in the flat pattern and a suggested bend order. Read-only."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    owner_doc, source, face, kind = geometry_ops._resolve(selection)
    if owner_doc is not doc or kind != "face" or face.Surface.TypeId != "Part::GeomPlane":
        raise BridgeError("invalid_arguments", "selection must be a planar face of the sheet metal part in this document")
    if k_factor is not None and material_sheet is not None:
        raise BridgeError("invalid_arguments", "Give k_factor or material_sheet, not both")
    rows, standard = [], "ansi"
    if material_sheet is not None:
        sheet, standard = _material_sheet(doc, material_sheet)
        row = 2
        while sheet.getContents(f"A{row}"):
            rows.append((float(sheet.get(f"A{row}")), float(sheet.get(f"B{row}"))))
            row += 1
    target = None
    if csv_path is not None:
        target = os.path.abspath(csv_path)
        if not os.path.isabs(csv_path) or not target.lower().endswith(".csv") or not os.path.isdir(os.path.dirname(target)):
            raise BridgeError("invalid_arguments", "csv_path must be an absolute .csv path in an existing folder")
        if os.path.exists(target) and not overwrite:
            raise BridgeError("file_exists", "Existing output requires overwrite=true")
    visits, groups, closed = _walk(source.Shape, int(selection["subelement"][len("Face"):]) - 1)
    linear = False
    if rows:
        commands, = _modules("SheetMetalUnfoldCmd")
        linear = getattr(commands, "NewUnfolderAvailable", False) and not _modules("SheetMetalTools")[0].use_old_unfolder()
    bends, allowances, flanges = [], [], _flange_lengths(visits, groups)
    for index, group in enumerate(groups):
        radius, thickness, angle = group["inner"], group["thickness"], group["angle"]
        bend = {"direction": "up" if group["concave"] else "down", "angle_deg": round(math.degrees(angle), 3),
                "inner_radius_mm": round(radius, 4), "length_mm": round(group["high"] - group["low"], 3),
                "pieces": group["pieces"], "flange_length_mm": round(flanges[index], 3) + 0.0}
        k = k_factor
        if rows:
            ratio = radius / thickness
            above = next((i for i, row in enumerate(rows) if row[0] >= ratio), len(rows) - 1)
            k = rows[above][1]
            if linear and 0 < above and ratio < rows[above][0]:
                (r0, k0), (r1, k1) = rows[above - 1], rows[above]
                k = k0 + (k1 - k0) * (ratio - r0) / (r1 - r0)
            if standard == "din":
                k /= 2.0
        if k is not None:
            allowance = (radius + k * thickness) * angle
            allowances.append(allowance)
            bend.update(k_factor_ansi=round(k, 4), allowance_mm=round(allowance, 4),
                        deduction_mm=round(2 * (radius + thickness) * math.tan(angle / 2.0) - allowance, 4)
                        if angle < math.radians(175) else None)
        bends.append(bend)
    if not bends:
        raise BridgeError("unsupported_geometry", "No bend is connected to this face", [{"document": doc.Name}])
    by_group = list(bends)
    k_by_group = [bend.get("k_factor_ansi") for bend in by_group]
    bends.sort(key=lambda item: (item["direction"], -item["length_mm"], item["angle_deg"]))
    for number, bend in enumerate(bends, 1):
        bend["number"] = number
    result = {"reference": {"document": doc.Name, "object": source.Name}, "thickness_mm": round(min(g["thickness"] for g in groups), 4),
              "bend_count": len(bends), "bends": bends,
              "warnings": ["Read from the solid's geometry; up/down is seen with the selected face on top."]}
    if _formings(source):
        result["warnings"].append("The part has formings: no flat bend lines and no bend order.")
    else:
        if allowances:
            size, lines = _flat_layout(visits, groups, allowances)
            result["flat_size_mm"] = [round(value, 3) for value in size]
            for index, bend in enumerate(by_group):
                bend["flat_line_mm"] = {"from": lines[index][0], "to": lines[index][1]}
        else:
            result["warnings"].append("Bend lines in the flat pattern need k_factor or material_sheet.")
        if closed:
            result["warnings"].append("The walls form a closed loop: no bend order is suggested.")
        else:
            result["bend_order"] = _bend_order(visits, by_group)
            for step in result["bend_order"]:
                bends[step["bend"] - 1]["step"] = step["step"]
            result["warnings"].append("bend_order is a heuristic from the geometry only. No check of collisions with punch, die "
                                      "or press brake, of gauging or of minimum flange length: let the bending shop confirm it.")
    if press_brake is not None:
        result["press_brake"] = _press_brake(source, visits, groups, by_group, k_by_group, result, press_brake)
    if target is not None:
        columns = ["number", "direction", "angle_deg", "inner_radius_mm", "length_mm", "k_factor_ansi", "allowance_mm", "deduction_mm",
                   "flange_length_mm", "flat_x1_mm", "flat_y1_mm", "flat_x2_mm", "flat_y2_mm", "step"]
        with open(target, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, columns, extrasaction="ignore", delimiter=";")
            writer.writeheader()
            for bend in bends:
                line = bend.get("flat_line_mm")
                ends = dict(zip(("flat_x1_mm", "flat_y1_mm", "flat_x2_mm", "flat_y2_mm"), line["from"] + line["to"])) if line else {}
                writer.writerow(dict(bend, **ends))
        result["csv_path"] = target
    return result


def _press_brake(source, visits, groups, by_group, k_by_group, result, options):
    """Collision check of the suggested order; see press_brake.py for its scope."""
    from freecad_ai_bridge import press_brake as press

    if "bend_order" not in result:
        return press.not_checked("there is no bend order for this part (formings or walls forming a closed loop)")
    group_of = {bend["number"]: index for index, bend in enumerate(by_group)}
    order = [group_of[step["bend"]] for step in result["bend_order"]]
    allowances = [(group["inner"] + (press.DEFAULT_K if k is None else k) * group["thickness"]) * group["angle"]
                  for group, k in zip(groups, k_by_group)]
    checked = press.check(source.Shape, visits, groups, order, [bend["number"] for bend in by_group], allowances, options)
    if None in k_by_group:
        checked["assumed_k_factor"] = press.DEFAULT_K
    result["warnings"] = [text.replace("No check of collisions with punch, die or press brake, of gauging or of minimum flange length",
                                       "Collisions: see press_brake; no check of gauging") for text in result["warnings"]]
    return checked


def _formings(source):
    """Labels of the forming features in the history of a part."""
    found, item, seen = [], source, set()
    while item is not None and item.Name not in seen:
        seen.add(item.Name)
        if "toolObject" in item.PropertiesList:
            found.append(item.Label)
        base = getattr(item, "baseObject", None) or getattr(item, "BaseFeature", None)
        item = base[0] if isinstance(base, tuple) else base
    return found


def _material_sheet(doc, name):
    """A spreadsheet in the layout both unfolders of the workbench read: A1 'Radius / Thickness', B1 'K-factor (ANSI|DIN)'."""
    sheet = doc.getObject(name)
    if sheet is None or not sheet.isDerivedFrom("Spreadsheet::Sheet"):
        raise BridgeError("object_not_found", f"'{name}' is not a spreadsheet of this document", [{"document": doc.Name}])

    def clean(cell, drop):
        return "".join(c for c in sheet.getContents(cell) if c not in drop).lower()

    standard = {"kfactoransi": "ansi", "kfactordin": "din"}.get(clean("B1", "' -()"))
    rows, row = [], 2
    try:
        while sheet.getContents(f"A{row}") and row < 1000:
            rows.append((float(sheet.get(f"A{row}")), float(sheet.get(f"B{row}"))))
            row += 1
    except (ValueError, TypeError) as error:
        raise BridgeError("invalid_arguments", f"Material sheet row {row} needs a number in A and in B") from error
    ascending = all(a[0] < b[0] for a, b in zip(rows, rows[1:]))
    if sheet.getContents("A1").lstrip("'").strip() != "Radius / Thickness" or standard is None or not rows or not ascending or not all(0 < k < 2 for _, k in rows):
        raise BridgeError("invalid_arguments", "Material sheet layout: A1 exactly 'Radius / Thickness', B1 'K-factor (ANSI)' or 'K-factor (DIN)', "
                          "then rows with ascending radius/thickness in A and the k-factor in B", [{"document": doc.Name}])
    return sheet, standard


def unfold(doc_name: str, selection: dict, k_factor: float = None, name: str = "Unfold", dxf_path: str = None,
           overwrite: bool = False, material_sheet: str = None) -> dict:
    """Flat pattern from a planar face of the part: unfolded solid, outline sketch and optionally a DXF file of it."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    owner_doc, source, face, kind = geometry_ops._resolve(selection)
    if owner_doc is not doc or kind != "face" or face.Surface.TypeId != "Part::GeomPlane":
        raise BridgeError("invalid_arguments", "selection must be a planar face of the sheet metal part in this document")
    target = None
    if dxf_path is not None:
        target = os.path.abspath(dxf_path)
        if not os.path.isabs(dxf_path) or not target.lower().endswith(".dxf") or not os.path.isdir(os.path.dirname(target)):
            raise BridgeError("invalid_arguments", "dxf_path must be an absolute .dxf path in an existing folder")
        if os.path.exists(target) and not overwrite:
            raise BridgeError("file_exists", "Existing output requires overwrite=true")
    if (k_factor is None) == (material_sheet is None):
        raise BridgeError("invalid_arguments", "Give exactly one of k_factor or material_sheet")
    sheet, standard = _material_sheet(doc, material_sheet) if material_sheet else (None, "ansi")
    commands, = _modules("SheetMetalUnfoldCmd")
    obj = doc.addObject("Part::FeaturePython", name)
    commands.SMUnfold(obj, source, [selection["subelement"]])
    obj.Label = name
    obj.KFactorStandard = standard
    if sheet is None:
        obj.KFactor, obj.MaterialSheet = k_factor, "_manual"
    else:
        obj.MaterialSheet = sheet.Name
    obj.GenerateSketch, obj.SeparateSketchLayers, obj.GenerateBendCuts, obj.ManualRecompute = True, True, False, False
    if FreeCAD.GuiUp:
        commands.SMUnfoldViewProvider(obj.ViewObject)
    doc.recompute()
    sketches = [doc.getObject(item) for item in obj.UnfoldSketches]
    if obj.Shape.isNull() or "Invalid" in obj.State or not sketches:
        raise BridgeError("operation_failed", "SheetMetal could not unfold this part; check that it has a uniform thickness and "
                          "that the face belongs to it", [{"document": doc.Name}])
    import Part

    outline = Part.makeCompound([sketch.Shape for sketch in sketches]).BoundBox
    cut = Part.makeCompound([sketch.Shape for sketch in sketches if "Bends" not in sketch.Name]).BoundBox
    source_of_k = {"k_factor_ansi": k_factor} if sheet is None else {"material_sheet": sheet.Name, "k_factor_standard": standard}
    if sheet is not None:
        # without networkx (not shipped with FreeCAD on Windows) the workbench takes the next higher row instead of interpolating
        linear = getattr(commands, "NewUnfolderAvailable", False) and not _modules("SheetMetalTools")[0].use_old_unfolder()
        source_of_k["table_rule"] = "linear" if linear else "next_higher_row"
    result = dict(_summary(doc, obj), **source_of_k, flat_size_mm=sorted([cut.XLength, cut.YLength], reverse=True),
                  sketches=[sketch.Name for sketch in sketches])
    if target is not None:
        if outline.ZLength > 1e-6:
            raise BridgeError("unsupported_geometry", "The flat outline is not in a plane parallel to XY")
        import Import

        Import.writeDXFObject(sketches, target, 14, True)
        if not os.path.isfile(target):
            raise BridgeError("file_write_failed", f"DXF was not written to {target}")
        result.update(dxf_path=target, dxf_bytes=os.path.getsize(target))
    result["warnings"] = ["The flat size depends on the k-factor; take it from your bending shop or a test bend.",
                          "The part's volume and outline are not checked against a real bending process."]
    result["warnings"] += [f"'{label}' is a forming: the flat pattern is the plain outline, check thinning and springback on a sample."
                           for label in _formings(source)]
    return result
