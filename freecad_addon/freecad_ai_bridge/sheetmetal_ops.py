"""Sheet metal on top of the third-party SheetMetal workbench (LGPL, installed by the user with FreeCAD's Addon Manager).

Nothing of the workbench is copied or downloaded here; its feature classes are called, so the results stay editable in FreeCAD.
"""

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
                 flange_width_mm: float = 5.0, radius_mm: float = 1.0, fill_gaps: bool = True, name: str = "Shape") -> dict:
    """A ready-made bent shape (flat, L, U, tub, hat, box); outer dimensions, centred on the origin, base at z = 0."""
    doc = _document(doc_name)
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
    return result
