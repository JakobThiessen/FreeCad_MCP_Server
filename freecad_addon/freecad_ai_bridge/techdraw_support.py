"""Internal helpers of techdraw_ops; the public operations stay there."""

from contextlib import contextmanager
from pathlib import Path
import io
import json
import math
import re
import xml.etree.ElementTree as ET
import zipfile
import FreeCAD
import Part
from freecad_ai_bridge import iso_fits
from freecad_ai_bridge.contracts import BridgeError, exact_bounds
from freecad_ai_bridge.document_ops import _object, _reference


def _number(value, label, positive=False):
    if type(value) not in (int, float) or not math.isfinite(value) or (positive and value <= 0):
        raise BridgeError("invalid_arguments", f"{label} must be a finite {'positive ' if positive else ''}number")
    return float(value)


def _vector(value):
    if not isinstance(value, list) or len(value) != 3:
        raise BridgeError("invalid_arguments", "direction must have three finite components")
    components = [_number(component, "direction") for component in value]
    largest = max(abs(component) for component in components)
    if largest == 0:
        raise BridgeError("invalid_arguments", "direction must be nonzero")
    # Only the direction matters; scaling first keeps tiny/huge components exact (12b-5) instead of letting
    # FreeCAD silently replace a near-zero direction by its default.
    vector = FreeCAD.Vector(*[component / largest for component in components])
    vector.normalize()
    return vector


SCALE_RANGE = (0.001, 1000.0)


HATCH_PATTERN, HATCH_SCALE = "Diagonal4", 0.6  # one direction, lines 4 mm apart times the scale


def _scale(value):
    value = _number(value, "scale", positive=True)
    if not SCALE_RANGE[0] <= value <= SCALE_RANGE[1]:
        raise BridgeError("invalid_arguments", f"scale must be within {SCALE_RANGE[0]}..{SCALE_RANGE[1]}")
    return value


def _typed(doc_name, name, kind):
    obj = _object(doc_name, name)
    if obj.TypeId != kind:
        raise BridgeError("invalid_arguments", f"Expected {kind}", [_reference(obj)])
    return obj


def _paper(page):
    if page.Template is None:
        raise BridgeError("invalid_template", "Page has no template", [_reference(page)])
    return [float(page.Template.Width), float(page.Template.Height)]


def _position(page, x, y):
    width, height = _paper(page)
    x, y = _number(x, "x"), _number(y, "y")
    if not 0 <= x <= width or not 0 <= y <= height:
        raise BridgeError("invalid_arguments", "View center must lie inside the paper in mm")
    return x, y


def _finish_projection():
    try:
        from PySide6.QtCore import QCoreApplication, QEventLoop, QThreadPool
    except ImportError:
        from PySide2.QtCore import QCoreApplication, QEventLoop, QThreadPool
    for phase in range(2):
        if not QThreadPool.globalInstance().waitForDone(10000):
            raise BridgeError("drawing_not_ready", "Native projection jobs did not finish within the 10a wait budget")
        QCoreApplication.processEvents(QEventLoop.ExcludeUserInputEvents)


def _template_path(template):
    if not isinstance(template, str) or not template.strip():
        raise BridgeError("invalid_arguments", "A named SVG template or absolute SVG path is required")
    path = Path(template)
    if not path.is_absolute():
        directory = (Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "Templates").resolve()
        path = (directory / path).resolve()
        if not path.is_relative_to(directory):
            raise BridgeError("invalid_arguments", "Named template must stay inside the built-in template directory")
    if path.suffix.lower() != ".svg" or not path.is_file():
        raise BridgeError("template_not_found", f"SVG template not found: {path}")
    try:
        root = ET.parse(path).getroot()
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError("Expected an SVG root")
        dimensions = [float(root.attrib[key][:-2]) for key in ("width", "height")
                      if root.attrib[key].endswith("mm")]
        if len(dimensions) != 2:
            raise ValueError("SVG width and height must use explicit mm units")
        if any(not 0 < dimension <= 2000 for dimension in dimensions):
            raise ValueError("Invalid paper dimensions")
    except (ET.ParseError, ValueError, KeyError) as error:
        raise BridgeError("invalid_template", f"Invalid SVG template: {error}") from error
    return path.resolve(), dimensions


def _title_block(page, template, texts, keep_sample_texts):
    """Built-in templates ship invented people, numbers and materials; keep only what FreeCAD filled in itself."""
    editable = dict(template.EditableTexts)
    if texts is not None:
        if not isinstance(texts, dict) or len(texts) > 100 or any(
                key not in editable or not isinstance(value, str) or len(value) > 4096 for key, value in texts.items()):
            raise BridgeError("invalid_arguments", f"texts takes only keys of this template: {sorted(editable)}")
    if not editable:
        return {}
    if not keep_sample_texts:
        for key in editable:
            lowered = key.lower()
            if "sheet" in lowered:
                editable[key] = "1 / 1"
            elif not any(word in lowered for word in ("date", "scale", "title", "language")):
                editable[key] = ""
    editable.update(texts or {})
    template.EditableTexts = editable
    return editable


def _validate_page(page):
    _paper(page)
    for view in _model_views(page):
        if "MCPSourceNames" not in view.PropertiesList:
            raise BridgeError("unsupported_feature", "View has no structured source provenance", [_reference(view)])
        expected = list(view.MCPSourceNames)
        if not expected or [source.Name for source in view.Source] != expected:
            raise BridgeError("drawing_reference_lost", "Drawing source reference was removed or changed", [_reference(view)])
        for source in view.Source:
            if source.Shape.isNull() or not source.Shape.isValid() or "Invalid" in source.State:
                raise BridgeError("drawing_reference_lost", "Drawing source is invalid", [_reference(source)])
            if "Touched" in source.State:
                raise BridgeError("geometry_not_ready", "Drawing source needs recompute", [_reference(source)])
        if "Invalid" in view.State or "Touched" in view.State:
            raise BridgeError("drawing_not_ready", "Drawing view needs a successful update", [_reference(view)])
        if not view.getVisibleEdges():
            raise BridgeError("drawing_not_ready", "Drawing view contains no visible projected edges", [_reference(view)])
    for item in page.Views:
        if item.TypeId == "TechDraw::DrawViewDimension":
            _validate_dimension(item)
        if item.TypeId in {"TechDraw::DrawViewSection", "TechDraw::DrawViewDetail"}:
            if item.BaseView is None or item.BaseView.Name != item.MCPBaseViewName:
                raise BridgeError("drawing_reference_lost", "Base view was removed or replaced", [_reference(item)])
        if item.TypeId == "TechDraw::DrawLeaderLine":
            if ("MCPParentViewName" not in item.PropertiesList or item.LeaderParent is None or
                    item.LeaderParent not in _model_views(page) or item.LeaderParent.Name != item.MCPParentViewName):
                raise BridgeError("drawing_reference_lost", "Leader parent was removed or changed", [_reference(item)])
        if item.TypeId == "TechDraw::DrawViewBalloon" and "MCPViewName" in item.PropertiesList:
            if item.SourceView is None or item.SourceView.Name != item.MCPViewName:
                raise BridgeError("drawing_reference_lost", "Balloon source view was removed or replaced", [_reference(item)])
        if item.TypeId == "TechDraw::DrawViewSpreadsheet" and "MCPTableSource" in item.PropertiesList:
            if item.Source is None or item.Source.Name != item.MCPTableSource:
                raise BridgeError("drawing_reference_lost", "Table source spreadsheet was removed or replaced", [_reference(item)])


def _model_views(page):
    views = []
    for item in page.Views:
        if item.TypeId == "TechDraw::DrawProjGroup":
            views.extend(item.Views)
        elif item.isDerivedFrom("TechDraw::DrawViewPart"):
            views.append(item)
        elif item.TypeId in {"TechDraw::DrawViewDimension", "TechDraw::DrawViewAnnotation", "TechDraw::DrawLeaderLine",
                             "TechDraw::DrawViewSpreadsheet", "TechDraw::DrawViewBalloon",
                             "TechDraw::DrawWeldSymbol", "TechDraw::DrawTileWeld"}:
            continue
        elif item.TypeId == "TechDraw::DrawViewSymbol" and "MCPGdt" in item.PropertiesList:
            continue  # our own tolerance frames and datum labels
        else:
            raise BridgeError("unsupported_feature", "Unsupported drawing object", [_reference(item)])
    return views


def _provenance(view, sources):
    view.addProperty("App::PropertyStringList", "MCPSourceNames", "MCP")
    view.MCPSourceNames = [source.Name for source in sources]
    view.setEditorMode("MCPSourceNames", 1)


def _page_view(page, name):
    view = _object(page.Document.Name, name)
    if view not in _model_views(page):
        raise BridgeError("invalid_reference", "Model view does not belong to the page", [_reference(view)])
    return view


def _section_center_offset(view):
    """Offset of a section view's geometry center from its origin (paper mm); zero in FreeCAD 1.1.

    FreeCAD 26.3 no longer centers section geometry on the view origin, so position_mm would not describe
    where the drawing sits. Rotated views keep the raw origin because their offset frame is not verified."""
    if view.TypeId != "TechDraw::DrawViewSection" or abs(float(view.Rotation)) > 1e-9:
        return 0.0, 0.0
    edges = view.getVisibleEdges()
    if not edges:
        return 0.0, 0.0
    center = Part.makeCompound(edges).BoundBox.Center
    return float(center.x), -float(center.y)  # edge coordinates have a downward Y axis, the page an upward one


def _paper_position(view):
    x, y = float(view.X), float(view.Y)
    offset_x, offset_y = _section_center_offset(view)
    x, y = x + offset_x, y + offset_y
    if view.TypeId == "TechDraw::DrawProjGroupItem":
        group = next(parent for parent in view.InList if parent.TypeId == "TechDraw::DrawProjGroup")
        x, y = x + float(group.X), y + float(group.Y)
    elif view.TypeId == "TechDraw::DrawViewDimension" and view.References2D:
        parent_x, parent_y = _paper_position(view.References2D[0][0])
        x, y = x + parent_x, y + parent_y
    return x, y


def _set_paper_position(view, x, y):
    old_x, old_y = _paper_position(view)
    view.X = float(view.X) + x - old_x
    view.Y = float(view.Y) + y - old_y


def _hatch(section):
    """Plain black 45 degree lines. The default SVG tile prints in green patches; without the pattern file it stays."""
    pattern = Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "PAT" / "FCPAT.pat"
    if not pattern.is_file():
        return
    section.FileGeomPattern, section.NameGeomPattern = str(pattern), HATCH_PATTERN
    section.HatchScale = HATCH_SCALE
    section.CutSurfaceDisplay = "PatHatch"
    view = section.ViewObject
    if view is not None and "GeomHatchColor" in view.PropertiesList:
        view.GeomHatchColor = (0.0, 0.0, 0.0)


CONTINUOUS_LINE, CENTER_LINE = 1, 4  # ISO 128 line numbers


def _line_number(view, tags, number):
    """Set the ISO line type of cosmetic lines. makeCosmeticLine takes a style, but FreeCAD 1.1 draws the line number,
    which starts as 2 (dashed) and has no Python setter: rewrite it in the property's own saved form.
    Returns the tags of the lines, which the rewrite changes."""
    if not tags:
        return tags
    with zipfile.ZipFile(io.BytesIO(bytes(view.dumpPropertyContent("CosmeticEdges")))) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    body = parts["Persistence.xml"].decode("utf-8")
    wanted = set(tags)

    def change(match):
        block = match.group(0)
        tag = re.search(r'<CosmeticTag value="([^"]+)"', block)
        if tag is None or tag.group(1) not in wanted:
            return block
        return re.sub(r'(<LineNumber value=")\d+', rf"\g<1>{number}", block)

    changed = re.sub(r"<CosmeticEdge\s.*?</CosmeticEdge>", change, body, flags=re.S)
    if changed == body:
        return tags
    parts["Persistence.xml"] = changed.encode("utf-8")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    before = [edge.Tag for edge in view.CosmeticEdges]
    view.restorePropertyContent("CosmeticEdges", bytearray(out.getvalue()))
    # FreeCAD gives every restored line a new tag; keep this server's stored tags pointing at their lines
    renamed = dict(zip(before, (edge.Tag for edge in view.CosmeticEdges)))
    for name in ("MCPCenterMarks", "MCPCenterLines", "MCPHatch"):
        if name in view.PropertiesList:
            setattr(view, name, [renamed.get(tag, tag) for tag in getattr(view, name)])
    return [renamed.get(tag, tag) for tag in tags]


def _cut_faces(section, sources):
    """Faces of the section plane through the sources, in the coordinates of the section view (model mm, Y up)."""
    normal = FreeCAD.Vector(section.SectionNormal).normalize()
    origin = FreeCAD.Vector(section.SectionOrigin)
    right = FreeCAD.Vector(section.XDirection).normalize()
    up = FreeCAD.Vector(section.Direction).normalize().cross(right).normalize()
    solids = [solid for source in sources for solid in source.Shape.Solids]
    if not solids:
        return []
    shape = Part.makeCompound(solids)
    size = shape.BoundBox.DiagonalLength + (shape.BoundBox.Center - origin).Length + 10.0
    plane = Part.makePlane(2 * size, 2 * size, origin - (right + up) * size, normal, right)
    box = Part.makeBox(2 * size, 2 * size, size, FreeCAD.Vector(-size, -size, 0))
    box.Placement = FreeCAD.Placement(origin, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), normal))
    kept = [vertex for solid in solids for vertex in [solid.cut(box)] if not vertex.isNull()]
    if not kept:
        return []
    matrix = FreeCAD.Matrix(right.x, right.y, right.z, 0, up.x, up.y, up.z, 0, normal.x, normal.y, normal.z, 0, 0, 0, 0, 1)
    # TechDraw centres a view on the bounding box of what it draws
    bounds = Part.makeCompound(kept).transformGeometry(matrix).BoundBox
    faces = [face for solid in solids for face in solid.common(plane).Faces]
    flat = []
    for face in faces:
        moved = face.transformGeometry(matrix)
        moved.translate(FreeCAD.Vector(-bounds.Center.x, -bounds.Center.y, -moved.BoundBox.ZMin))
        flat.extend(moved.Faces)
    return flat


def _hatch_detail(detail, section):
    """TechDraw draws a detail of a section without hatching: add it as 45 degree lines on the cut faces."""
    if "MCPHatch" not in detail.PropertiesList:
        detail.addProperty("App::PropertyStringList", "MCPHatch", "MCP")
        detail.setEditorMode("MCPHatch", 1)
    for tag in detail.MCPHatch:
        detail.removeCosmeticEdge(tag)
    detail.MCPHatch = []
    radius, scale = float(detail.Radius), float(detail.Scale)
    anchor = FreeCAD.Vector(detail.AnchorPoint.x, detail.AnchorPoint.y, 0)
    disk = Part.Face(Part.Wire([Part.makeCircle(radius)]))
    spacing = 4.0 * HATCH_SCALE / scale
    if radius / spacing > 200:
        spacing = radius / 200
    step = FreeCAD.Vector(-1, 1, 0).normalize() * spacing
    along = FreeCAD.Vector(1, 1, 0).normalize() * (radius * 1.5)
    reach = int(radius / spacing) + 1
    lines = Part.makeCompound([Part.makeLine(step * i - along, step * i + along) for i in range(-reach, reach + 1)])
    tags = []
    for face in _cut_faces(section, detail.Source):
        face.translate(-anchor)
        clipped = face.common(disk)
        if not clipped.Faces:
            continue
        for edge in lines.common(Part.makeCompound(clipped.Faces)).Edges:
            start, end = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
            if (end - start).Length > 1e-4:
                tags.append(detail.makeCosmeticLine(start, end, 1, 0.13, (0.0, 0.0, 0.0, 1.0)))
    detail.MCPHatch = _line_number(detail, tags, CONTINUOUS_LINE)
    detail.requestPaint()


def _topology(view, cosmetic=False):
    """Signature of the projected model geometry. Center marks and other cosmetic lines come last among the edges and
    are left out; ``cosmetic`` gives the form older files stored, which included them."""
    count = len(view.getVisibleEdges()) + len(view.getHiddenEdges())
    if not cosmetic:
        count -= len(view.CosmeticEdges)
    edges = [view.getEdgeByIndex(index) for index in range(count)]
    vertices = [view.getVertexByIndex(index).Point for index in
                range(len(view.getVisibleVertexes()) + len(view.getHiddenVertexes()))]
    points = vertices + [vertex.Point for edge in edges for vertex in edge.Vertexes]
    points.extend(edge.Curve.Center for edge in edges if hasattr(edge.Curve, "Radius"))
    axes = [sorted({round(point[axis], 6) for point in points}) for axis in (0, 1)]
    radii = sorted({round(edge.Curve.Radius, 6) for edge in edges if hasattr(edge.Curve, "Radius")})

    def ranked(point):
        return [axes[axis].index(round(point[axis], 6)) for axis in (0, 1)]

    signatures = []
    for edge in edges:
        signature = [type(edge.Curve).__name__, bool(edge.isClosed()), sorted(ranked(vertex.Point) for vertex in edge.Vertexes)]
        if hasattr(edge.Curve, "Radius"):
            signature.extend([ranked(edge.Curve.Center), radii.index(round(edge.Curve.Radius, 6))])
        signatures.append(signature)
    return json.dumps({"edges": signatures, "vertices": [ranked(point) for point in vertices]})


def _drawing_selection(page, selection):
    from freecad_ai_bridge.geometry_ops import _revisions

    if not isinstance(selection, dict) or set(selection) != {"document", "object", "revision", "subelement"}:
        raise BridgeError("invalid_arguments", "Expected a complete projected geometry selection")
    if selection["document"] != page.Document.Name:
        raise BridgeError("invalid_reference", "Selection belongs to another document")
    if selection["revision"] != _revisions.token(page.Document):
        raise BridgeError("stale_selection", "Projected selection is stale; query geometry again")
    view = _page_view(page, selection["object"])
    subelement = selection["subelement"]
    try:
        if subelement.startswith("Edge"):
            geometry = view.getEdgeBySelection(subelement)
            if geometry.isNull():
                raise ValueError("Null edge")
        elif subelement.startswith("Vertex"):
            geometry = view.getVertexBySelection(subelement)
        else:
            raise ValueError("Expected Edge or Vertex")
    except Exception as error:
        raise BridgeError("invalid_reference", "Projected subelement does not exist") from error
    return view, subelement, geometry


def _validate_dimension(dimension):
    if "MCPDimensionReferences" not in dimension.PropertiesList:
        raise BridgeError("unsupported_feature", "Dimension has no structured reference provenance")
    expected = json.loads(dimension.MCPDimensionReferences)
    actual = [[view.Name, list(names)] for view, names in dimension.References2D]
    if (actual != expected or dimension.Arbitrary or "MCPDimensionType" not in dimension.PropertiesList or
            dimension.Type != dimension.MCPDimensionType or dimension.MeasureType != "Projected"):
        raise BridgeError("drawing_reference_lost", "Dimension references or measurement mode were changed", [_reference(dimension)])
    for view, names in dimension.References2D:
        if dimension.MCPTopology not in (_topology(view), _topology(view, cosmetic=True)):
            raise BridgeError("drawing_reference_stale", "Projected topology changed; recreate the dimension explicitly", [_reference(dimension)])
        for name in names:
            if name.startswith("Edge") and view.getEdgeBySelection(name).isNull():
                raise BridgeError("drawing_reference_lost", "Dimension edge no longer exists", [_reference(dimension)])
            if name.startswith("Vertex"):
                view.getVertexBySelection(name)
    if "Invalid" in dimension.State or not math.isfinite(float(dimension.getRawValue())):
        raise BridgeError("drawing_not_ready", "Native dimension is invalid", [_reference(dimension)])


def _check_tolerance(kind, tolerance, count):
    """Validate the optional tolerance/count of a dimension before anything is created."""
    if count is not None and (type(count) is not int or not 2 <= count <= 999):
        raise BridgeError("invalid_arguments", "count must be a whole number 2..999")
    if tolerance is None:
        return
    if not isinstance(tolerance, dict) or not set(tolerance) <= {"fit", "upper", "lower", "exact", "stacked"}:
        raise BridgeError("invalid_arguments", "tolerance takes fit, or upper and lower, or exact")
    limits = [tolerance.get("upper") is not None, tolerance.get("lower") is not None]
    if limits[0] != limits[1] or (tolerance.get("fit") is not None) + limits[0] + bool(tolerance.get("exact")) != 1:
        raise BridgeError("invalid_arguments", "Give exactly one of: fit, upper with lower, exact=true")
    if limits[0]:
        upper, lower = _number(tolerance["upper"], "upper"), _number(tolerance["lower"], "lower")
        if upper <= lower:
            raise BridgeError("invalid_arguments", "upper must be larger than lower (signed deviations)")
    if tolerance.get("fit") is not None and kind in {"radius", "angle"}:
        raise BridgeError("invalid_arguments", "An ISO 286 class belongs to a diameter or a width, not to a radius or an angle")


def _apply_tolerance(dimension, tolerance, count):
    """Write tolerance class, limits, theoretically exact frame and count prefix with the native dimension properties."""
    if tolerance is None and count is None:
        return
    tolerance = tolerance or {}
    if "MCPTolerance" not in dimension.PropertiesList:
        dimension.addProperty("App::PropertyString", "MCPTolerance", "MCP")
        dimension.setEditorMode("MCPTolerance", 1)
    dimension.MCPTolerance = json.dumps({"tolerance": tolerance, "count": count})
    head, tail = {"Diameter": ("\u2300", ""), "Radius": ("R", ""), "Angle": ("", "")}.get(dimension.Type, ("", ""))
    fit = tolerance.get("fit")
    dimension.FormatSpec = (f"{count}\u00d7 " if count else "") + f"{head}%.3w{tail}" + (f" {fit}" if fit else "")
    if tolerance.get("exact"):
        dimension.TheoreticalExact = True
        return
    if fit:
        try:
            upper, lower = iso_fits.deviations(round(float(dimension.getRawValue()), 4), fit)
        except ValueError as error:
            raise BridgeError("invalid_arguments", str(error)) from error
    elif tolerance:
        upper, lower = float(tolerance["upper"]), float(tolerance["lower"])
    else:
        return
    symmetric = abs(upper + lower) < 1e-9
    if not tolerance.get("stacked"):
        # One line in the size of the value: TechDraw prints stacked deviations at half that size
        dimension.ArbitraryTolerances, dimension.EqualTolerance = False, False
        dimension.OverTolerance, dimension.UnderTolerance = 0.0, 0.0
        signed = [f"{'+' if value > 0 else ''}{_decimal(value)}" for value in (upper, lower)]
        text = f"\u00b1{_decimal(abs(upper))}" if symmetric else "/".join(signed)
        dimension.FormatSpec += f" ({text})" if fit and not symmetric else f" {text}"
        return
    # Literal text in mm: FreeCAD's own number format prints deviations below 0.1 mm in micrometres (0.05 as "50")
    dimension.ArbitraryTolerances = True
    dimension.EqualTolerance = symmetric
    dimension.OverTolerance = upper
    dimension.UnderTolerance = lower
    opening, closing = ("(", ")") if fit and not symmetric else ("", "")
    texts = [_decimal(upper)] * 2 if symmetric else [
        f"{opening}{'+' if value > 0 else '' if value < 0 else ' '}{_decimal(value)}{closing}" for value in (upper, lower)]
    dimension.FormatSpecOverTolerance, dimension.FormatSpecUnderTolerance = texts


def _decimal(value):
    """Up to four decimals with the decimal sign FreeCAD uses for the dimension value itself."""
    from PySide import QtCore

    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return ("0" if text in {"-0", ""} else text).replace(".", str(QtCore.QLocale().decimalPoint()))


def _tolerance_data(dimension):
    if "MCPTolerance" not in dimension.PropertiesList:
        return {}
    stored = json.loads(dimension.MCPTolerance)
    tolerance = stored["tolerance"]
    data = {"count": stored["count"]} if stored["count"] else {}
    if tolerance:
        data["tolerance"] = {key: item for key, item in tolerance.items() if item not in (None, False)}
        if not tolerance.get("exact"):
            value = float(dimension.getRawValue())
            if tolerance.get("fit"):
                upper, lower = iso_fits.deviations(round(value, 4), tolerance["fit"])
            else:
                upper, lower = float(tolerance["upper"]), float(tolerance["lower"])
            data["tolerance"].update(upper=round(upper, 6), lower=round(lower, 6),
                                     limits=[round(value + lower, 6), round(value + upper, 6)])
    return data


def _dimension_data(dimension):
    return {**_tolerance_data(dimension), "reference": _reference(dimension), "name": dimension.Name, "type": dimension.Type,
            "value": float(dimension.getRawValue()), "unit": "deg" if dimension.Type == "Angle" else "mm",
            "model_bound": not dimension.Arbitrary,
            "references_2d": [[_reference(view), list(names)] for view, names in dimension.References2D],
            "position_mm": list(_paper_position(dimension))}


def _free_place(page, view, circle):
    """Paper position for a diameter/radius text outside the view outline, on the side where the line from the circle
    centre crosses the fewest other circles and stays away from dimensions already placed."""
    scale = float(view.Scale)
    paper = _paper(page)
    origin = _paper_position(view)
    box = Part.makeCompound(view.getVisibleEdges()).BoundBox
    centre = (origin[0] + scale * circle.Center.x, origin[1] + scale * circle.Center.y)
    round_edges = [(origin[0] + scale * e.Curve.Center.x, origin[1] + scale * e.Curve.Center.y, scale * e.Curve.Radius)
                   for e in (view.getEdgeByIndex(i) for i in range(len(view.getVisibleEdges())))
                   if type(e.Curve).__name__ == "Circle"]
    others = [item for item in round_edges if math.hypot(item[0] - centre[0], item[1] - centre[1]) > 0.5]
    half = (box.XLength / 2, box.YLength / 2)
    taken = [_paper_position(item) for item in page.Views if item.TypeId == "TechDraw::DrawViewDimension"]
    best = None
    for degrees in (45, 135, 315, 225, 30, 150, 330, 210, 60, 120, 300, 240, 15, 165, 345, 195, 75, 105, 285, 255):
        direction = (math.cos(math.radians(degrees)), math.sin(math.radians(degrees)))
        # first point on the ray that is 9 mm outside the view rectangle
        reach = min((origin[axis] + math.copysign(half[axis] + 9.0, direction[axis]) - centre[axis]) / direction[axis]
                    for axis in (0, 1) if abs(direction[axis]) > 1e-6)
        spot = (centre[0] + reach * direction[0], centre[1] + reach * direction[1])
        crossed = 0
        for cx, cy, radius in others:
            along = max(-scale * circle.Radius, min(reach, (cx - centre[0]) * direction[0] + (cy - centre[1]) * direction[1]))
            if math.hypot(centre[0] + along * direction[0] - cx, centre[1] + along * direction[1] - cy) < radius + 1.0:
                crossed += 1
        crowded = sum(1 for other in taken if math.hypot(other[0] - spot[0], other[1] - spot[1]) < 14.0)
        outside = not (8 <= spot[0] <= paper[0] - 8 and 8 <= spot[1] <= paper[1] - 8)
        score = (outside, crowded, crossed)
        if best is None or score < best[0]:
            best = (score, spot)
    spot = best[1]
    return min(max(spot[0], 0.0), paper[0]), min(max(spot[1], 0.0), paper[1])


def _add_dimension(page, base, names, native, kind, x, y, name, tolerance=None, count=None):
    """One native projected dimension with the reference record that later checks rely on."""
    dimension = page.Document.addObject("TechDraw::DrawViewDimension", name)
    dimension.Type = native
    dimension.MeasureType = "Projected"
    dimension.References2D = [(base, list(names))]
    dimension.Arbitrary = False
    dimension.FormatSpec = {"diameter": "\u2300%.2f", "radius": "R%.2f", "angle": "%.2f\u00b0"}.get(kind, "%.2f")
    if dimension.ViewObject:
        dimension.ViewObject.Fontsize = 3.0
    for property_name, value in (("MCPDimensionReferences", json.dumps([[base.Name, list(names)]])),
                                 ("MCPDimensionType", native),
                                 ("MCPTopology", _topology(base))):
        dimension.addProperty("App::PropertyString", property_name, "MCP")
        setattr(dimension, property_name, value)
        dimension.setEditorMode(property_name, 1)
    page.addView(dimension)
    _set_paper_position(dimension, x, y)
    page.Document.recompute()
    _finish_projection()
    _validate_page(page)
    if abs(float(dimension.getRawValue())) < 1e-9:
        raise BridgeError("invalid_arguments", "Dimension value is zero (degenerate selection)", [_reference(dimension)])
    if tolerance is not None or count is not None:
        _apply_tolerance(dimension, tolerance, count)
        page.Document.recompute()
        _finish_projection()
    return _dimension_data(dimension)


SERIES_KINDS = {"chain_x": (0, "DistanceX"), "chain_y": (1, "DistanceY"),
                "ordinate_x": (0, "DistanceX"), "ordinate_y": (1, "DistanceY")}


SERIES_STEP = 7.0  # paper mm between the stacked lines of an ordinate series


def _dimension_series(page, kind, selections, x, y, name):
    """Several dimensions from 3..32 vertices of one view: end to end (chain) or all from the first one (ordinate)."""
    if not isinstance(selections, list) or not 3 <= len(selections) <= 32:
        raise BridgeError("invalid_arguments", f"{kind} takes 3..32 vertices of one view")
    resolved = [_drawing_selection(page, selection) for selection in selections]
    base = resolved[0][0]
    if any(view is not base or not sub.startswith("Vertex") for view, sub, geometry in resolved):
        raise BridgeError("invalid_arguments", f"{kind} takes vertices of one view")
    axis, native = SERIES_KINDS[kind]
    points = sorted(((tuple(geometry.Point)[axis], sub) for view, sub, geometry in resolved), key=lambda item: item[0])
    if any(second[0] - first[0] < 1e-6 for first, second in zip(points, points[1:])):
        raise BridgeError("invalid_arguments", f"{kind}: two vertices lie at the same position in this direction")
    x, y = _position(page, x, y)
    centre = _paper_position(base)
    made = []
    for number, (position, sub) in enumerate(points[1:]):
        origin = points[number] if kind.startswith("chain") else points[0]
        middle = centre[axis] + float(base.getScale()) * (origin[0] + position) / 2
        offset = 0.0 if kind.startswith("chain") else number * SERIES_STEP
        # chain_x / ordinate_x: lines are horizontal at y and stacked away from the view; _y likewise at x
        away = 1 if (y if axis == 0 else x) >= centre[1 - axis] else -1
        at = (middle, y + away * offset) if axis == 0 else (x + away * offset, middle)
        made.append(_add_dimension(page, base, [origin[1], sub], native, kind, *_position(page, *at), name))
    return {"name": made[0]["name"], "kind": kind, "dimensions": made, "count": len(made)}


WELD_SYMBOLS = ("fillet", "v", "square", "bead", "plug")


def _weld_file(symbol, side):
    folder = FreeCAD.getResourceDir() + "Mod/TechDraw/Symbols/Welding/AWS/"
    return folder + ("plug.svg" if symbol == "plug" else f"{'V' if symbol == 'v' else symbol}{side}.svg")


def _check_weld(weld):
    keys = {"symbol", "other_side", "size", "length", "all_around", "field", "tail"}
    if not isinstance(weld, dict) or not set(weld) <= keys or weld.get("symbol") not in WELD_SYMBOLS:
        raise BridgeError("invalid_arguments", f"weld needs symbol ({', '.join(WELD_SYMBOLS)}); other keys: {sorted(keys)}")
    if weld.get("other_side") not in (None, *WELD_SYMBOLS):
        raise BridgeError("invalid_arguments", f"other_side is one of {', '.join(WELD_SYMBOLS)}")


def _add_weld(page, leader, weld):
    symbol = page.Document.addObject("TechDraw::DrawWeldSymbol", "Weld")
    symbol.Leader = leader
    page.addView(symbol)
    page.Document.recompute()
    symbol.AllAround, symbol.FieldWeld = bool(weld.get("all_around")), bool(weld.get("field"))
    symbol.TailText = str(weld.get("tail") or "")
    tiles = {tile.TileRow: tile for tile in page.Document.Objects
             if tile.TypeId == "TechDraw::DrawTileWeld" and tile.TileParent == symbol}
    # row -1 is drawn below the reference line (arrow side in AWS), row 0 above; "Down" art hangs from the line
    for row, name, side in ((-1, weld["symbol"], "Down"), (0, weld.get("other_side"), "Up")):
        tile = tiles.get(row)
        if tile is None:
            continue
        tile.SymbolFile = _weld_file(name, side) if name else ""
        tile.LeftText = str(weld.get("size") or "") if name else ""
        tile.RightText = str(weld.get("length") or "") if name else ""
    page.Document.recompute()
    return symbol


TABLE_MAX_ROWS = 200


TABLE_MAX_COLUMNS = 26


_TABLE_CELL = re.compile(r"([A-Z]{1,2})([1-9][0-9]{0,5})\Z")


# TechDraw draws spreadsheet symbol units as CSS pixels (96 dpi): measured on 1.1.4 in a GUI SVG export, a 300 x 60
# unit table at Scale 1/3 printed as 26.45 x 5.29 mm and centered on X/Y.
SYMBOL_UNIT_MM = 25.4 / 96


_SVG_RECT = re.compile(r'<rect x="([-0-9.eE]+)" y="([-0-9.eE]+)" width="([-0-9.eE]+)" height="([-0-9.eE]+)"')


def _cell(text, label):
    match = _TABLE_CELL.fullmatch(text) if isinstance(text, str) else None
    if not match:
        raise BridgeError("invalid_arguments", f"{label} must be a cell address such as A1")
    letters = match.group(1)
    column = 0
    for letter in letters:
        column = column * 26 + ord(letter) - 64
    return column - 1, int(match.group(2))


def _table_range(sheet, cell_range):
    """Validated [start, end] cell addresses; default = the sheet's nonempty range."""
    if cell_range is None:
        extent = sheet.getNonEmptyRange()  # an empty sheet returns no range or an invalid address pair
        if not extent or len(extent) != 2 or not all(isinstance(cell, str) and _TABLE_CELL.fullmatch(cell) for cell in extent):
            raise BridgeError("empty_bom", "The source spreadsheet has no cells; create or refresh the BOM first",
                              [_reference(sheet)])
        start, end = extent
    else:
        if not isinstance(cell_range, str) or cell_range.count(":") != 1:
            raise BridgeError("invalid_arguments", "cell_range must look like A1:D20")
        start, end = cell_range.split(":")
    (first_column, first_row), (last_column, last_row) = _cell(start, "cell_range start"), _cell(end, "cell_range end")
    if last_column < first_column or last_row < first_row:
        raise BridgeError("invalid_arguments", "cell_range end must lie right of/below its start")
    rows, columns = last_row - first_row + 1, last_column - first_column + 1
    if rows > TABLE_MAX_ROWS or columns > TABLE_MAX_COLUMNS:
        raise BridgeError("limit_exceeded", f"Table of {rows} rows x {columns} columns exceeds "
                                            f"{TABLE_MAX_ROWS} x {TABLE_MAX_COLUMNS}", [_reference(sheet)])
    return start, end, rows, columns, first_column, first_row


def _symbol_extent(table):
    """Width/height of the rendered table in symbol units (printed size = units x Scale x SYMBOL_UNIT_MM)."""
    xs, ys = [], []
    for match in _SVG_RECT.finditer(table.Symbol or ""):
        x, y, width, height = (float(value) for value in match.groups())
        xs += [x, x + width]
        ys += [y, y + height]
    if not xs:
        raise BridgeError("drawing_not_ready", "The table produced no drawable cells", [_reference(table)])
    return max(xs) - min(xs), max(ys) - min(ys)


def _table_header(sheet, first_column, first_row, columns):
    from freecad_ai_bridge.assembly_ops import _cell_address, _cell_value

    return [_cell_value(sheet, _cell_address(first_column + offset, first_row)) for offset in range(columns)]


def _table_data(table):
    sheet = table.Source
    start, end = str(table.CellStart), str(table.CellEnd)
    (first_column, first_row), (last_column, last_row) = _cell(start, "CellStart"), _cell(end, "CellEnd")
    width, height = _symbol_extent(table)
    scale = float(table.Scale)
    factor = scale * SYMBOL_UNIT_MM
    first_height = float(sheet.getRowHeight(str(first_row))) if sheet is not None else 0.0
    columns = last_column - first_column + 1
    return {"reference": _reference(table), "name": table.Name, "type": table.TypeId,
            "source": _reference(sheet) if sheet is not None else None,
            "is_bom": bool(sheet is not None and sheet.isDerivedFrom("Assembly::BomObject")),
            "cell_range": f"{start}:{end}", "rows": last_row - first_row + 1, "columns": columns,
            "header": _table_header(sheet, first_column, first_row, columns) if sheet is not None else [],
            "position_mm": [float(table.X), float(table.Y)], "scale": scale,
            "size_mm": [width * factor, height * factor], "row_height_mm": first_height * factor,
            "text_size_mm": float(table.TextSize) * factor, "line_width": float(table.LineWidth)}


BALLOON_GAP_MM = 2.0


BALLOON_MARGIN_MM = 4.0


_BALLOON_PROPERTIES = (("MCPBomIndex", "BOM Index text"), ("MCPBomName", "BOM Name text"), ("MCPBomSource", "BOM object Name"),
                       ("MCPViewName", "Source view Name"), ("MCPAssembly", "Assembly Name"))


def _rotate(x, y, degrees):
    angle = math.radians(degrees)
    return x * math.cos(angle) - y * math.sin(angle), x * math.sin(angle) + y * math.cos(angle)


def _view_frame(view):
    """Paper center, scale and rotation of a model view. TechDraw positions balloon origins at
    center + R(rotation) * scale * origin (origin in the unrotated, unscaled view frame, Y up); measured in GUI SVG exports."""
    center = _paper_position(view)
    return center, float(view.getScale()), float(view.Rotation)


def _view_anchor_origin(view, point):
    """View-local origin of a global 3D point: its projection relative to the projection of the view's geometric center."""
    projected = view.projectPoint(point)
    reference = view.projectPoint(view.getGeometricCenter())
    return float(projected.x - reference.x), float(projected.y - reference.y)


def _anchor_paper(view, origin):
    (center_x, center_y), scale, rotation = _view_frame(view)
    rotated_x, rotated_y = _rotate(origin[0] * scale, origin[1] * scale, rotation)
    return center_x + rotated_x, center_y + rotated_y


def _bubble_position(view, bal):
    (center_x, center_y), scale, _ = _view_frame(view)
    return center_x + float(bal.X) * scale, center_y + float(bal.Y) * scale  # bubble offset is not rotated with the view


def _balloon_data(bal):
    view = bal.SourceView
    data = {"reference": _reference(bal), "name": bal.Name, "text": str(bal.Text),
            "view": _reference(view) if view is not None else None,
            "origin_view_mm": [float(bal.OriginX), float(bal.OriginY)],
            "bubble_shape": str(bal.BubbleShape), "end_type": str(bal.EndType)}
    if view is not None:
        data["anchor_mm"] = list(_anchor_paper(view, data["origin_view_mm"]))
        data["bubble_mm"] = list(_bubble_position(view, bal))
    if "MCPBomSource" in bal.PropertiesList:
        data["index"] = bal.MCPBomIndex
        data["bom"] = {"object": bal.MCPBomSource, "index": bal.MCPBomIndex, "name": bal.MCPBomName, "assembly": bal.MCPAssembly}
    return data


def _bom_top_rows(document, bom_name, refresh):
    from freecad_ai_bridge.assembly_ops import _bom_object, _bom_rows, _refresh_bom

    bom = _bom_object(document, bom_name)
    if type(refresh) is not bool:
        raise BridgeError("invalid_arguments", "refresh must be boolean")
    if refresh:
        _refresh_bom(document, bom)
        document.recompute()  # the refresh touches the owning assembly (a TechDraw source); settle it so page validation stays valid
    rows = _bom_rows(bom)
    if len(rows) < 2:
        raise BridgeError("empty_bom", "The BOM has no data rows; create or refresh it first", [_reference(bom)])
    header = [str(cell) for cell in rows[0]]
    if "Index" not in header or "Name" not in header:
        raise BridgeError("column_missing", "Balloons need the BOM columns Index and Name", [_reference(bom)])
    index_column, name_column = header.index("Index"), header.index("Name")
    top, nested = [], []
    for row in rows[1:]:
        entry = {"index": str(row[index_column]), "name": str(row[name_column])}
        (nested if "." in entry["index"] else top).append(entry)
    return bom, top, nested


def _bom_assembly(document, bom, assembly_name):
    if assembly_name is not None:
        assembly = _object(document.Name, assembly_name)
        if assembly.TypeId != "Assembly::AssemblyObject":
            raise BridgeError("invalid_arguments", f"Object '{assembly_name}' is not an Assembly::AssemblyObject", [_reference(assembly)])
        return assembly
    for group in bom.InList:
        if group.TypeId == "Assembly::BomGroup":
            for owner in group.InList:
                if owner.TypeId == "Assembly::AssemblyObject":
                    return owner
    raise BridgeError("invalid_arguments", "The BOM does not belong to an assembly; pass assembly_name", [_reference(bom)])


def _components_by_label(assembly):
    by_label = {}
    for child in assembly.Group:
        linked = getattr(child, "LinkedObject", None)
        if child.TypeId in {"App::Link", "Assembly::AssemblyLink"} and linked is not None:
            by_label.setdefault(linked.Label, []).append(child)
    return by_label


def _resolve_component(by_label, name):
    """(component, None) or (None, reason) for a BOM Name; the first link of one source object is the anchor."""
    candidates = by_label.get(name, [])
    if not candidates:
        return None, "component_not_found"
    if len({candidate.LinkedObject.Name for candidate in candidates}) > 1:
        return None, "ambiguous_name"
    shape = getattr(candidates[0], "Shape", None)
    if shape is None or shape.isNull():
        return None, "no_shape"
    return candidates[0], None


def _view_explosion(view, assembly):
    """{component Name: Vector} when the view shows the assembly itself ({}) or an MCP exploded view of it; else None."""
    from freecad_ai_bridge.assembly_ops import _stored_offsets

    if assembly in list(view.Source):
        return {}
    for source in view.Source:
        if "MCPExplodedAssembly" in source.PropertiesList and source.MCPExplodedAssembly == assembly.Name:
            return _stored_offsets(source)
    return None


def _row_point(assembly, rows_by_index, index, offsets=None):
    """(component, global bounding-box center, None) or (None, None, reason) of a BOM row, following nested Indexes
    ('3.1' = row '3' links a sub-assembly whose link '1' is searched there). Link placements compose from the top assembly."""
    parts = index.split(".")
    current, transform, shift = assembly, FreeCAD.Placement(), FreeCAD.Vector(0, 0, 0)
    for depth in range(len(parts)):
        prefix = ".".join(parts[:depth + 1])
        row = rows_by_index.get(prefix)
        if row is None:
            return None, None, "row_removed"
        component, reason = _resolve_component(_components_by_label(current), row["name"])
        if component is None:
            return None, None, reason
        if depth == 0 and offsets:
            shift = offsets.get(component.Name, shift)  # exploded view: the top-level component carries its nested parts along
        if depth == len(parts) - 1:
            point = transform.multVec(component.Shape.BoundBox.Center) if depth else component.Shape.BoundBox.Center
            return component, point + shift, None
        linked = component.LinkedObject
        if linked.TypeId != "Assembly::AssemblyObject":
            return None, None, "not_an_assembly"
        transform = transform.multiply(component.Placement) if depth else component.Placement
        current = linked
    return None, None, "component_not_found"


def _perimeter(center, half, point):
    """Clockwise perimeter coordinate (from the top-left corner) of a rectangle point relative to its center."""
    x, y = point[0] - center[0], point[1] - center[1]
    if abs(x) * half[1] > abs(y) * half[0]:
        return (2 * half[0] + (half[1] - y)) if x > 0 else (4 * half[0] + 2 * half[1] + (y + half[1]))
    return (x + half[0]) if y >= 0 else (2 * half[0] + 2 * half[1] + (half[0] - x))


def _perimeter_point(center, half, u):
    total = 4 * (half[0] + half[1])
    u %= total
    if u < 2 * half[0]:
        return center[0] - half[0] + u, center[1] + half[1]
    u -= 2 * half[0]
    if u < 2 * half[1]:
        return center[0] + half[0], center[1] + half[1] - u
    u -= 2 * half[1]
    if u < 2 * half[0]:
        return center[0] + half[0] - u, center[1] - half[1]
    u -= 2 * half[0]
    return center[0] - half[0], center[1] - half[1] + u


def _layout_bubbles(view, anchors, radius, paper):
    """Bubble centers on a frame around the view's drawn geometry, sorted by the anchor direction, at least one
    bubble diameter plus gap apart and inside the paper. Returns ({key: (x, y)}, {key: reason})."""
    (center_x, center_y), scale, rotation = _view_frame(view)
    edges = Part.makeCompound(view.getVisibleEdges()).BoundBox
    corners = [_rotate(x * scale, y * scale, rotation) for x in (edges.XMin, edges.XMax) for y in (edges.YMin, edges.YMax)]
    margin = radius + BALLOON_MARGIN_MM
    half = (max(abs(c[0]) for c in corners) + margin, max(abs(c[1]) for c in corners) + margin)
    center = (center_x, center_y)
    total = 4 * (half[0] + half[1])
    gap = 2 * radius + BALLOON_GAP_MM
    unplaced = {}
    entries = []
    for key, anchor in anchors.items():
        direction = (anchor[0] - center_x, anchor[1] - center_y)
        if math.hypot(*direction) < 1e-6:
            direction = (0.0, 1.0)
        hit = min(half[0] / abs(direction[0]) if direction[0] else math.inf, half[1] / abs(direction[1]) if direction[1] else math.inf)
        entries.append([_perimeter(center, half, (center_x + direction[0] * hit, center_y + direction[1] * hit)), key])
    entries.sort()
    capacity = int(total // gap)
    for _, key in entries[capacity:]:
        unplaced[key] = "no_room"
    entries = entries[:capacity]
    positions = [entry[0] for entry in entries]
    for _ in range(1000):
        changed = False
        for k in range(len(positions)):
            after = positions[(k + 1) % len(positions)] + (total if k + 1 == len(positions) else 0)
            deficit = gap - (after - positions[k])
            if len(positions) > 1 and deficit > 1e-9:
                positions[k] -= deficit / 2
                positions[(k + 1) % len(positions)] += deficit / 2
                changed = True
        if not changed:
            break
    width, height = paper
    placed = {}
    for u, (_, key) in zip(positions, entries):
        x, y = _perimeter_point(center, half, u)
        if radius <= x <= width - radius and radius <= y <= height - radius:
            placed[key] = (x, y)
        else:
            unplaced[key] = "out_of_paper"
    return placed, unplaced


def _check_view_has_assembly(view, assembly):
    offsets = _view_explosion(view, assembly)
    if offsets is None:
        raise BridgeError("not_in_view", f"View '{view.Name}' does not show assembly '{assembly.Name}' (or an exploded view of it) as a source",
                          [_reference(view), _reference(assembly)])
    return offsets


def _view_data(view):
    projected = Part.makeCompound(view.getVisibleEdges()).BoundBox
    return {"reference": _reference(view), "name": view.Name, "type": view.TypeId,
            "sources": [_reference(source) for source in view.Source],
            "direction": list((view.BaseView if view.TypeId == "TechDraw::DrawViewDetail" and view.BaseView else view).Direction),
            "position_mm": list(_paper_position(view)),
            "scale": float(view.Scale), "rotation_deg": float(view.Rotation),
            "visible_edges": len(view.getVisibleEdges()),
            "projected_bbox_mm": [projected.XLength / float(view.Scale), projected.YLength / float(view.Scale)],
            "source_bbox_mm": [[box.XLength, box.YLength, box.ZLength]
                               for box in (exact_bounds(source.Shape) for source in view.Source)]}


def _page_data(page):
    return {"reference": _reference(page), "name": page.Name, "paper_mm": _paper(page),
            "scale": float(page.Scale), "template": _reference(page.Template),
            "editable_texts": dict(page.Template.EditableTexts), "current": True,
            "views": [_view_data(view) for view in _model_views(page)],
            "dimensions": [_dimension_data(item) for item in page.Views if item.TypeId == "TechDraw::DrawViewDimension"],
            "annotations": [{"reference": _reference(item), "text": list(item.Text),
                             "position_mm": [float(item.X), float(item.Y)]}
                            for item in page.Views if item.TypeId == "TechDraw::DrawViewAnnotation"],
            "tables": [_table_data(item) for item in page.Views if item.TypeId == "TechDraw::DrawViewSpreadsheet"],
            "balloons": [_balloon_data(item) for item in page.Views if item.TypeId == "TechDraw::DrawViewBalloon"],
            "warnings": ["No automatic whole-sheet overlap validation or manufacturing assurance."]}


def _center_lines(view, directions):
    """Replace this tool's centre lines: dash-dot lines through the middle of the whole view."""
    if "MCPCenterLines" not in view.PropertiesList:
        view.addProperty("App::PropertyStringList", "MCPCenterLines", "MCP")
        view.setEditorMode("MCPCenterLines", 1)
    for tag in view.MCPCenterLines:
        view.removeCosmeticEdge(tag)
    view.MCPCenterLines = []
    if not directions:
        return
    view.Document.recompute()
    _finish_projection()
    scale = float(view.Scale)
    box = Part.makeCompound([edge for edge in view.getVisibleEdges()]).BoundBox
    # projected edges are scaled with y pointing down; cosmetic lines take model units with y pointing up
    cx, cy = box.Center.x / scale, -box.Center.y / scale
    tags = []
    for direction in directions:
        half = ((box.XLength if direction == "horizontal" else box.YLength) / 2 + 3.0) / scale
        dx, dy = (half, 0.0) if direction == "horizontal" else (0.0, half)
        tags.append(view.makeCosmeticLine(FreeCAD.Vector(cx - dx, cy - dy, 0), FreeCAD.Vector(cx + dx, cy + dy, 0),
                                          4, 0.18, (0.0, 0.0, 0.0, 1.0)))
    view.MCPCenterLines = _line_number(view, tags, CENTER_LINE)


def _off_sheet(page, view):
    """How far (mm, [x, y]; + is right/up) a view must move to lie on the sheet; None when it already does."""
    paper = _paper(page)
    position = _paper_position(view)
    box = Part.makeCompound(view.getVisibleEdges()).BoundBox
    shift = []
    for axis, length in enumerate((box.XLength, box.YLength)):
        low, high = position[axis] - length / 2, position[axis] + length / 2
        shift.append(round(-low if low < -1 else paper[axis] - high if high > paper[axis] + 1 else 0.0, 1))
    return shift if any(shift) else None


def _lint_page(page):
    """(code, severity, object, message) findings of one drawing page; never changes it."""
    found = []
    views = _model_views(page)
    for view in views:
        if _off_sheet(page, view):
            found.append(("view_off_sheet", "warning", view, "View reaches beyond the sheet; move it or reduce its scale"))
    dimensions = [item for item in page.Views if item.TypeId == "TechDraw::DrawViewDimension"]
    if views and not dimensions:
        found.append(("drawing_without_dimensions", "warning", page, "The page has views but no dimension"))
        return found
    measured = set()
    for dimension in dimensions:
        if dimension.Type in ("Radius", "Diameter"):
            value = float(dimension.getRawValue())
            measured.add(round(value / 2 if dimension.Type == "Diameter" else value, 3))
    for view in views:
        scale = float(view.Scale)
        radii = {round(edge.Curve.Radius / scale, 3) for edge in view.getVisibleEdges()
                 if type(edge.Curve).__name__ == "Circle" and edge.isClosed()}
        missing = sorted(radius for radius in radii if all(abs(radius - other) > 0.01 for other in measured))
        if missing:
            found.append(("circle_without_dimension", "info", view,
                          "No radius or diameter dimension for diameters " + ", ".join(f"{2 * radius:g}" for radius in missing) + " mm"))
    return found


def _center_marks(view, wanted):
    """Replace this tool's center marks: two dash-dot lines through every full visible circle."""
    if "MCPCenterMarks" not in view.PropertiesList:
        view.addProperty("App::PropertyStringList", "MCPCenterMarks", "MCP")
        view.setEditorMode("MCPCenterMarks", 1)
    for tag in view.MCPCenterMarks:
        view.removeCosmeticEdge(tag)
    view.MCPCenterMarks = []
    if not wanted:
        return
    view.Document.recompute()
    _finish_projection()
    scale = float(view.Scale)
    circles = {(round(edge.Curve.Center.x, 4), round(edge.Curve.Center.y, 4), round(edge.Curve.Radius, 4))
               for edge in view.getVisibleEdges() if type(edge.Curve).__name__ == "Circle" and edge.isClosed()}
    reach = {}
    for x, y, radius in circles:  # concentric circles share one mark as long as the largest
        reach[(x, y)] = max(radius, reach.get((x, y), 0.0))
    tags = []
    for (x, y), radius in sorted(reach.items()):
        # projected edges are scaled with y pointing down; cosmetic lines take model units with y pointing up
        cx, cy, half = x / scale, -y / scale, (radius + 2.0) / scale
        for dx, dy in ((half, 0.0), (0.0, half)):
            tags.append(view.makeCosmeticLine(FreeCAD.Vector(cx - dx, cy - dy, 0), FreeCAD.Vector(cx + dx, cy + dy, 0),
                                              4, 0.18, (0.0, 0.0, 0.0, 1.0)))
    view.MCPCenterMarks = _line_number(view, tags, CENTER_LINE)


@contextmanager
def _page_view_open(page, needed):
    """Keep the page's view open while it is exported as PDF.

    FreeCAD 26.3 crashes the PDF exporter (access violation) for a page without an open view, and 1.1 exports
    a nearly empty PDF then. A view opened here is closed again so the user's windows stay as they were."""
    area = None
    opened = []
    if needed and page.ViewObject is not None:
        import FreeCADGui
        from PySide import QtWidgets

        area = FreeCADGui.getMainWindow().findChild(QtWidgets.QMdiArea)
        if area is not None:
            before = set(area.subWindowList())
            page.ViewObject.doubleClicked()
            FreeCADGui.updateGui()
            opened = [window for window in area.subWindowList() if window not in before]
    try:
        yield
    finally:
        for window in opened:
            window.close()
        if opened:
            import FreeCADGui

            FreeCADGui.updateGui()
