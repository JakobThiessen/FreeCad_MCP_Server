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


def add_flange(doc_name: str, selections: list, length_mm: float, angle_deg: float = 90.0, radius_mm: float = 1.0,
               length_spec: str = "Leg", bend_type: str = "Material Outside", invert: bool = False, gap_left_mm: float = 0.0,
               gap_right_mm: float = 0.0, name: str = "Flange") -> dict:
    """Bend a wall up at one or more edges of a sheet metal feature (revision-checked selections of the same object)."""
    from freecad_ai_bridge import geometry_ops

    doc = _document(doc_name)
    source, names = None, []
    for selection in selections:
        owner_doc, owner, _element, kind = geometry_ops._resolve(selection)
        if owner_doc is not doc or (source is not None and owner != source) or kind not in ("edge", "face"):
            raise BridgeError("invalid_arguments", "All selections must be edges (or side faces) of one object in this document")
        source = owner
        names.append(selection["subelement"])
    if _body_of(source) is not None and _body_of(source).Tip != source:
        raise BridgeError("invalid_reference", f"Select the edges on the Body Tip '{_body_of(source).Tip.Name}'", [{"document": doc.Name}])
    commands, = _modules("SheetMetalCmd")
    obj, body = _new_feature(doc, source, name)
    commands.SMBendWall(obj, source, names)
    obj.Label = name
    obj.length, obj.angle, obj.radius, obj.invert = length_mm, angle_deg, radius_mm, invert
    obj.LengthSpec, obj.BendType, obj.gap1, obj.gap2 = length_spec, bend_type, gap_left_mm, gap_right_mm
    _finish(doc, obj, body, source, lambda view: commands.SMViewProviderTree(view))
    return _summary(doc, obj)


def unfold(doc_name: str, selection: dict, k_factor: float, name: str = "Unfold", dxf_path: str = None,
           overwrite: bool = False) -> dict:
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
    commands, = _modules("SheetMetalUnfoldCmd")
    obj = doc.addObject("Part::FeaturePython", name)
    commands.SMUnfold(obj, source, [selection["subelement"]])
    obj.Label = name
    obj.KFactorStandard, obj.KFactor, obj.MaterialSheet = "ansi", k_factor, "_manual"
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
    result = dict(_summary(doc, obj), k_factor_ansi=k_factor, flat_size_mm=sorted([cut.XLength, cut.YLength], reverse=True),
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
