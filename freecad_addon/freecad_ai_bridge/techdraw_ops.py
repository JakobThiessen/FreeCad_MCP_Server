"""Structured native drawing operations, executed only by the GUI executor."""

from contextlib import contextmanager
from pathlib import Path
import io
import json
import math
import os
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import FreeCAD
import Part

from freecad_ai_bridge import gdt_symbols, iso_fits
from freecad_ai_bridge.contracts import BridgeError, exact_bounds
from freecad_ai_bridge.document_ops import _document, _object, _reference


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
TEXT_SIZE_RANGE = (0.1, 100.0)
LEADER_LIMIT = 1000.0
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


def list_templates() -> dict:
    directory = Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "Templates"
    return {"templates": [path.relative_to(directory).as_posix() for path in sorted(directory.rglob("*.svg"))],
            "directory": str(directory), "custom_templates": "absolute SVG paths only; trusted files"}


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


def create_page(doc_name: str, template: str, name: str = "Page", texts: dict = None, keep_sample_texts: bool = False) -> dict:
    document = _document(doc_name)
    path, dimensions = _template_path(template)
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise BridgeError("invalid_arguments", "A page Name of 1..128 characters is required")
    page = document.addObject("TechDraw::DrawPage", name)
    svg = document.addObject("TechDraw::DrawSVGTemplate", name + "Template")
    svg.Template = str(path)
    page.Template = svg
    page.Scale = 1.0
    document.recompute()
    try:
        _title_block(page, svg, texts, keep_sample_texts)
    except BridgeError:
        document.removeObject(page.Name)
        document.removeObject(svg.Name)
        raise
    document.recompute()
    return {"reference": _reference(page), "name": page.Name, "template": _reference(svg),
            "template_path": str(path), "paper_mm": dimensions, "scale": float(page.Scale),
            "editable_texts": dict(svg.EditableTexts)}


def create_view(doc_name: str, page_name: str, source_names: list, direction: list,
                x: float, y: float, scale: float = 1.0, name: str = "View") -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    if not isinstance(source_names, list) or not 1 <= len(source_names) <= 32 or any(
            not isinstance(source, str) or not source.strip() for source in source_names) or len(set(source_names)) != len(source_names):
        raise BridgeError("invalid_arguments", "source_names must contain 1..32 unique object Names")
    sources = [_object(doc_name, source) for source in source_names]
    for source in sources:
        if not hasattr(source, "Shape") or source.Shape.isNull() or not source.Shape.isValid():
            raise BridgeError("invalid_geometry", "Drawing source needs a valid nonempty Shape", [_reference(source)])
        if any(state in source.State for state in ("Touched", "Invalid")):
            raise BridgeError("geometry_not_ready", "Recompute the source first", [_reference(source)])
    direction = _vector(direction)
    x, y = _position(page, x, y)
    scale = _scale(scale)
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise BridgeError("invalid_arguments", "A view Name of 1..128 characters is required")
    view = page.Document.addObject("TechDraw::DrawViewPart", name)
    view.Source = sources
    view.Direction = direction
    view.ScaleType = "Custom"
    view.Scale = scale
    view.addProperty("App::PropertyStringList", "MCPSourceNames", "MCP")
    view.MCPSourceNames = source_names
    view.setEditorMode("MCPSourceNames", 1)
    page.addView(view)
    view.X, view.Y = x, y
    page.Document.recompute()
    _finish_projection()
    _validate_page(page)
    return _view_data(view)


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


def create_projection_group(doc_name: str, page_name: str, source_names: list, direction: list,
                            x: float, y: float, scale: float = 1.0, name: str = "ProjectionGroup") -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    seed = create_view(doc_name, page_name, source_names, direction, x, y, scale, name + "Seed")
    sources = list(page.Document.getObject(seed["name"]).Source)
    page.Document.removeObject(seed["name"])
    group = page.Document.addObject("TechDraw::DrawProjGroup", name)
    group.Source = sources
    group.ScaleType, group.Scale = "Custom", scale
    page.addView(group)
    group.X, group.Y = x, y
    front = group.addProjection("Front")
    front.Direction = _vector(direction)
    # The native default XDirection is global X; a front direction (nearly) along +-X leaves the projection group
    # undefined (12b-5). Only then, pick the global Y axis so every other direction keeps its previous layout.
    if (FreeCAD.Vector(1, 0, 0) - front.Direction * front.Direction.x).Length < 0.1:
        perpendicular = FreeCAD.Vector(0, 1, 0) - front.Direction * front.Direction.y
        perpendicular.normalize()
        front.XDirection = perpendicular
    _provenance(front, sources)
    for projection in ("Top", "Right"):
        item = group.addProjection(projection)
        _provenance(item, sources)
    page.Document.recompute()
    _finish_projection()
    _validate_page(page)
    warnings = []
    for item in group.Views:
        shift = _off_sheet(page, item)
        if shift:
            warnings.append(f"View '{item.Name}' ({item.Type}) reaches beyond the sheet: it needs {shift[0]:g} mm in x and "
                            f"{shift[1]:g} mm in y; move the group (techdraw_set_layout) or reduce the scale.")
    return {"reference": _reference(group), "name": group.Name,
            "views": [_view_data(item) for item in group.Views], "warnings": warnings}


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


def create_section(doc_name: str, page_name: str, base_view: str, origin: list, normal: list,
                   x: float, y: float, scale: float = 1.0, name: str = "Section", symbol: str = "A") -> dict:
    if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z]{1,2}", symbol):
        raise BridgeError("invalid_arguments", "symbol takes one or two capital letters")
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    base = _page_view(page, base_view)
    if base.TypeId == "TechDraw::DrawViewSection":
        # FreeCAD 1.1 yields no projection for such a view; FreeCAD 26.3 would build one, so reject it explicitly.
        raise BridgeError("drawing_not_ready", "A section view cannot be the base of another section", [_reference(base)])
    normal = _vector(normal)
    if abs(normal.normalize().dot(base.Direction.normalize())) > 1e-7:
        raise BridgeError("invalid_arguments", "Orthogonal section normal must be perpendicular to the base viewing direction")
    if not isinstance(origin, list) or len(origin) != 3:
        raise BridgeError("invalid_arguments", "origin requires three document-global mm coordinates")
    origin = FreeCAD.Vector(*[_number(component, "origin") for component in origin])
    x, y = _position(page, x, y)
    scale = _scale(scale)
    unit = normal.normalize()
    distances = [unit.dot(FreeCAD.Vector(cx, cy, cz) - origin)
                 for source in base.Source for box in [source.Shape.BoundBox]
                 for cx in (box.XMin, box.XMax) for cy in (box.YMin, box.YMax) for cz in (box.ZMin, box.ZMax)]
    if not distances or min(distances) >= -1e-6 or max(distances) <= 1e-6:
        raise BridgeError("invalid_arguments", "Section plane does not cut through the source geometry", [_reference(base)])
    section = page.Document.addObject("TechDraw::DrawViewSection", name)
    section.BaseView, section.Source = base, base.Source
    section.SectionOrigin, section.SectionNormal = origin, normal
    section.Direction = normal
    section.SectionSymbol = symbol
    _hatch(section)
    section.ScaleType, section.Scale = "Custom", scale
    _provenance(section, base.Source)
    section.addProperty("App::PropertyString", "MCPBaseViewName", "MCP")
    section.MCPBaseViewName = base.Name
    section.setEditorMode("MCPBaseViewName", 1)
    page.addView(section)
    section.X, section.Y = x, y
    page.Document.recompute()
    _finish_projection()
    _set_paper_position(section, x, y)  # FreeCAD 26.3 does not center the section geometry on X/Y
    page.Document.recompute()
    _finish_projection()
    _validate_page(page)
    return _view_data(section)


def create_detail(doc_name: str, page_name: str, base_view: str, anchor: list, radius: float,
                  x: float, y: float, scale: float = 2.0, name: str = "Detail") -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    base = _page_view(page, base_view)
    if not isinstance(anchor, list) or len(anchor) != 2:
        raise BridgeError("invalid_arguments", "anchor requires two unscaled base-view coordinates in mm")
    anchor = FreeCAD.Vector(*[_number(component, "anchor") for component in anchor], 0)
    radius = _number(radius, "radius", positive=True)
    scale = _scale(scale)
    x, y = _position(page, x, y)
    detail = page.Document.addObject("TechDraw::DrawViewDetail", name)
    detail.BaseView, detail.Source = base, base.Source
    detail.AnchorPoint, detail.Radius = anchor, radius
    detail.ScaleType, detail.Scale = "Custom", scale
    _provenance(detail, base.Source)
    detail.addProperty("App::PropertyString", "MCPBaseViewName", "MCP")
    detail.MCPBaseViewName = base.Name
    detail.setEditorMode("MCPBaseViewName", 1)
    page.addView(detail)
    detail.X, detail.Y = x, y
    page.Document.recompute()
    _finish_projection()
    if base.TypeId == "TechDraw::DrawViewSection":
        _hatch_detail(detail, base)
        page.Document.recompute()
        _finish_projection()
    _validate_page(page)
    return _view_data(detail)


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


def list_geometry(doc_name: str, page_name: str, view_name: str) -> dict:
    from freecad_ai_bridge.geometry_ops import _revisions

    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    view = _page_view(page, view_name)
    revision = _revisions.token(page.Document)
    edges = []
    count = len(view.getVisibleEdges()) + len(view.getHiddenEdges())
    if count > 4096:
        raise BridgeError("unsupported_feature", "Projected geometry query is limited to 4096 edges")
    for index in range(count):
        edge = view.getEdgeByIndex(index)
        curve = edge.Curve
        item = {"selection": dict(document=doc_name, object=view.Name, revision=revision,
                                  subelement="Edge" + str(index)),
                "curve": type(curve).__name__, "length_mm": edge.Length,
                "points_mm": [list(vertex.Point) for vertex in edge.Vertexes]}
        if hasattr(curve, "Radius"):
            item.update(radius_mm=curve.Radius, center_mm=list(curve.Center))
        edges.append(item)
    vertices = [{"selection": dict(document=doc_name, object=view.Name, revision=revision,
                                   subelement="Vertex" + str(index)),
                 "point_mm": list(view.getVertexByIndex(index).Point)}
                for index in range(len(view.getVisibleVertexes()) + len(view.getHiddenVertexes()))]
    return {"reference": _reference(view), "revision": revision, "edges": edges, "vertices": vertices,
            "coordinates": "unscaled view XY in mm; origin at projection center"}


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


def create_dimension(doc_name: str, page_name: str, kind: str, selections: list,
                     x: float = None, y: float = None, name: str = "Dimension", tolerance: dict = None, count: int = None) -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    _check_tolerance(kind, tolerance, count)
    kinds = {"length": "Distance", "distance": "Distance", "distance_x": "DistanceX",
             "distance_y": "DistanceY", "diameter": "Diameter", "radius": "Radius", "angle": "Angle"}
    if (x is None) != (y is None) or (x is None and kind not in {"diameter", "radius"}):
        raise BridgeError("invalid_arguments", "x and y are required (both may be omitted for diameter and radius)")
    if kind in SERIES_KINDS:
        if tolerance is not None or count is not None:
            raise BridgeError("invalid_arguments", "tolerance and count belong to a single dimension, not to a chain or ordinate series")
        return _dimension_series(page, kind, selections, x, y, name)
    if kind not in kinds or not isinstance(selections, list) or not 1 <= len(selections) <= 2:
        raise BridgeError("invalid_arguments", "Unsupported dimension kind or selection count")
    resolved = [_drawing_selection(page, selection) for selection in selections]
    base = resolved[0][0]
    names = [item[1] for item in resolved]
    if len({(item[0].Name, item[1]) for item in resolved}) != len(resolved):
        raise BridgeError("invalid_arguments", "Dimension selections must be distinct projected subelements")
    if kind == "length" and (len(resolved) != 1 or not names[0].startswith("Edge")):
        raise BridgeError("invalid_arguments", "length requires exactly one projected edge")
    if kind in {"distance", "distance_x", "distance_y"} and len(resolved) == 1 and not names[0].startswith("Edge"):
        raise BridgeError("invalid_arguments", "A single selection must be an edge for a distance dimension")
    if any(view is not base for view, subelement, geometry in resolved):
        raise BridgeError("invalid_arguments", "Dimension selections must belong to one view")
    if kind in {"diameter", "radius"}:
        if len(resolved) != 1 or not hasattr(getattr(resolved[0][2], "Curve", None), "Radius"):
            raise BridgeError("invalid_arguments", "Diameter/radius requires one circular edge")
    if kind == "angle" and (len(resolved) != 2 or any(
            len(geometry.Vertexes) != 2 or abs(geometry.Length -
                (geometry.Vertexes[1].Point - geometry.Vertexes[0].Point).Length) > 1e-7
            for view, subelement, geometry in resolved)):
        raise BridgeError("invalid_arguments", "Angle requires two straight edges")
    if x is None:
        x, y = _free_place(page, base, resolved[0][2].Curve)
    x, y = _position(page, x, y)
    return _add_dimension(page, base, [subelement for view, subelement, geometry in resolved], kinds[kind], kind, x, y, name,
                          tolerance, count)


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


def create_annotation(doc_name: str, page_name: str, text: list, x: float, y: float,
                      size: float = 3.5, name: str = "Annotation") -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    if not isinstance(text, list) or not 1 <= len(text) <= 32 or any(
            not isinstance(line, str) or not line.strip() or len(line) > 4096 for line in text):
        raise BridgeError("invalid_arguments", "text needs 1..32 nonempty lines of at most 4096 characters")
    x, y = _position(page, x, y)
    size = _number(size, "size", positive=True)
    if not TEXT_SIZE_RANGE[0] <= size <= TEXT_SIZE_RANGE[1]:
        raise BridgeError("invalid_arguments", f"size must be within {TEXT_SIZE_RANGE[0]}..{TEXT_SIZE_RANGE[1]} mm")
    annotation = page.Document.addObject("TechDraw::DrawViewAnnotation", name)
    annotation.Text, annotation.TextSize = text, size
    page.addView(annotation)
    annotation.X, annotation.Y = x, y
    page.Document.recompute()
    return {"reference": _reference(annotation), "name": annotation.Name, "text": list(annotation.Text)}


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


def create_leader(doc_name: str, page_name: str, view_name: str, points: list, name: str = "Leader", weld: dict = None, gdt: dict = None) -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    view = _page_view(page, view_name)
    if weld is not None:
        _check_weld(weld)
    if gdt is not None:
        gdt_symbols.check(gdt)
    if not isinstance(points, list) or not 2 <= len(points) <= 32:
        raise BridgeError("invalid_arguments", "Leader requires 2..32 view-local paper-mm waypoints")
    # TechDraw puts the tip at X/Y (in the scale of the view, Y up) and counts the waypoints from there with Y down; both turn
    # with the view, while the contract says paper mm
    turn, first = math.radians(float(view.Rotation)), None
    vectors = []
    for point in points:
        if not isinstance(point, list) or len(point) != 2:
            raise BridgeError("invalid_arguments", "Leader waypoint needs x/y in mm")
        coordinates = [_number(value, "waypoint") for value in point]
        if any(abs(value) > LEADER_LIMIT for value in coordinates):
            raise BridgeError("invalid_arguments", f"Leader waypoints must lie within +-{LEADER_LIMIT:g} mm of the view")
        across = coordinates[0] * math.cos(turn) + coordinates[1] * math.sin(turn)
        up = coordinates[1] * math.cos(turn) - coordinates[0] * math.sin(turn)
        first = first or (across, up)
        vectors.append(FreeCAD.Vector(across - first[0], first[1] - up, 0))
    leader = page.Document.addObject("TechDraw::DrawLeaderLine", name)
    leader.LeaderParent, leader.WayPoints = view, vectors
    leader.LockPosition = False
    leader.X, leader.Y = first[0] / float(view.Scale), first[1] / float(view.Scale)
    if weld is None:  # keep the last segment as asked; a weld symbol needs the horizontal reference line
        leader.AutoHorizontal = False
    leader.addProperty("App::PropertyString", "MCPParentViewName", "MCP")
    leader.MCPParentViewName = view.Name
    leader.setEditorMode("MCPParentViewName", 1)
    page.addView(leader)
    page.Document.recompute()
    result = {"reference": _reference(leader), "name": leader.Name, "parent": _reference(view), "points_mm": points}
    if weld is not None:
        result["weld_symbol"] = _add_weld(page, leader, weld).Name
    if gdt is not None:
        result["gdt_symbol"] = gdt_symbols.place(page, leader, gdt, name + "Tolerance").Name
        missing = sorted(set(gdt_symbols.datum_letters(gdt.get("datums"))) - set(gdt_symbols.datum_labels(page)))
        if missing:
            result["warnings"] = [f"No datum label {', '.join(missing)} on this page yet; label the datum feature with gdt.datum."]
    return result


TABLE_MAX_ROWS = 200
TABLE_MAX_COLUMNS = 26
ROW_HEIGHT_RANGE = (2.0, 30.0)
LINE_WIDTH_RANGE = (0.05, 5.0)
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


def create_bom_table(doc_name: str, page_name: str, bom_name: str, x: float, y: float, cell_range: str = None,
                     row_height: float = 7.0, text_size: float = None, line_width: float = 0.35,
                     refresh: bool = True, name: str = "BOMTable") -> dict:
    """Place a native, source-linked spreadsheet table (Assembly::BomObject or Spreadsheet::Sheet) on a page.

    The view scale is chosen so that the first table row is row_height mm high; column widths keep the sheet's
    proportions (a BOM refresh resets them to FreeCAD's defaults, so they are not set here). x/y are the table
    center in paper mm. A BOM refresh runs first and outside the undo history; the table itself is one undoable step.
    """
    from freecad_ai_bridge.assembly_ops import _refresh_bom
    from freecad_ai_bridge.transactions import document_transaction

    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    document = page.Document
    sheet = _object(doc_name, bom_name)
    if not sheet.isDerivedFrom("Spreadsheet::Sheet"):
        raise BridgeError("invalid_arguments", f"Object '{bom_name}' is not an Assembly::BomObject or Spreadsheet",
                          [_reference(sheet)])
    is_bom = sheet.isDerivedFrom("Assembly::BomObject")
    if type(refresh) is not bool:
        raise BridgeError("invalid_arguments", "refresh must be boolean")
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise BridgeError("invalid_arguments", "A table Name of 1..128 characters is required")
    row_height = _number(row_height, "row_height", positive=True)
    if not ROW_HEIGHT_RANGE[0] <= row_height <= ROW_HEIGHT_RANGE[1]:
        raise BridgeError("invalid_arguments", f"row_height must be within {ROW_HEIGHT_RANGE[0]}..{ROW_HEIGHT_RANGE[1]} mm")
    text_size = round(row_height * 0.5, 3) if text_size is None else _number(text_size, "text_size", positive=True)
    if not TEXT_SIZE_RANGE[0] <= text_size <= row_height * 0.9:
        raise BridgeError("invalid_arguments", "text_size must be within 0.1 mm and 90 % of row_height")
    line_width = _number(line_width, "line_width", positive=True)
    if not LINE_WIDTH_RANGE[0] <= line_width <= LINE_WIDTH_RANGE[1]:
        raise BridgeError("invalid_arguments", f"line_width must be within {LINE_WIDTH_RANGE[0]}..{LINE_WIDTH_RANGE[1]} mm")
    x, y = _position(page, x, y)
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                          [{"document": document.Name}])
    if is_bom and refresh:
        _refresh_bom(document, sheet)
        document.recompute()  # the refresh touches the owning assembly (a TechDraw source); settle it
    start, end, rows, columns, first_column, first_row = _table_range(sheet, cell_range)
    unit_height = float(sheet.getRowHeight(str(first_row)))
    if unit_height <= 0:
        raise BridgeError("operation_failed", "Source row height is not positive", [_reference(sheet)])
    scale = row_height / (unit_height * SYMBOL_UNIT_MM)
    with document_transaction(document, "MCP: create_bom_table"):
        table = document.addObject("TechDraw::DrawViewSpreadsheet", name)
        page.addView(table)
        table.Source = sheet
        table.CellStart, table.CellEnd = start, end
        table.ScaleType = "Custom"
        table.Scale = scale
        table.TextSize = text_size / (scale * SYMBOL_UNIT_MM)
        table.LineWidth = line_width
        table.X, table.Y = x, y
        table.addProperty("App::PropertyString", "MCPTableSource", "MCP")
        table.MCPTableSource = sheet.Name
        table.setEditorMode("MCPTableSource", 1)
        document.recompute()
        if "Invalid" in table.State:
            raise BridgeError("recompute_failed", f"Table is invalid: {table.getStatusString()}", [_reference(table)])
        data = _table_data(table)
        paper_width, paper_height = _paper(page)
        width, height = data["size_mm"]
        if x - width / 2 < 0 or x + width / 2 > paper_width or y - height / 2 < 0 or y + height / 2 > paper_height:
            raise BridgeError("layout_out_of_paper",
                              f"Table of {width:.1f} x {height:.1f} mm centered at ({x:g}, {y:g}) leaves the "
                              f"{paper_width:g} x {paper_height:g} mm paper; move it, lower row_height or choose fewer "
                              "columns/rows (cell_range)", [_reference(page)])
    data["refreshed"] = bool(is_bom and refresh)
    data["warnings"] = ["Overlap with the title block or other views is not checked."]
    if is_bom:
        data["warnings"].append("The table shows the BOM snapshot; refresh the BOM (assembly_get_bom) and update the page "
                                "after model edits.")
    if not is_bom and refresh:
        data["warnings"].append("refresh applies only to Assembly::BomObject sources; the spreadsheet was used as is.")
    return data


BALLOON_RADIUS_MM = 6.28  # circular bubble at ShapeScale 1 (measured on 1.1.4 and 26.3.0 in a GUI SVG export, text "7")
BALLOON_GAP_MM = 2.0
BALLOON_MARGIN_MM = 4.0
BALLOON_LIMIT = 100
BALLOON_SHAPES = ("Circular", "None", "Triangle", "Inspection", "Hexagon", "Square", "Rectangle", "Line")
BALLOON_ENDS = ("Filled arrow", "Open arrow", "Tick", "Dot", "Open circle", "Fork", "Filled triangle", "None")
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


def create_balloons(doc_name: str, page_name: str, view_name: str, bom_name: str, items: list = None,
                    assembly_name: str = None, level: str = "top", positions: dict = None, anchors: dict = None, shape: str = "Circular",
                    end_type: str = "Dot", shape_scale: float = 1.0, refresh: bool = True, name: str = "Balloon") -> dict:
    """Place one native balloon per BOM row (position number = BOM Index) on a model view of the assembly.

    level "top" labels the top-level rows; "detail" also labels the rows of sub-assemblies ('3.1', ...), anchored at the
    component inside the sub-assembly.

    The anchor is the projected bounding-box center of the row's first component (or an explicit global point in
    anchors); bubbles go on a frame around the view's geometry unless positions gives paper centers. Occlusion is not checked.
    """
    from freecad_ai_bridge.transactions import document_transaction

    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    document = page.Document
    view = _page_view(page, view_name)
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                          [{"document": document.Name}])
    if shape not in BALLOON_SHAPES or end_type not in BALLOON_ENDS:
        raise BridgeError("invalid_arguments", f"shape must be one of {BALLOON_SHAPES}, end_type one of {BALLOON_ENDS}")
    shape_scale = _number(shape_scale, "shape_scale", positive=True)
    if not 0.2 <= shape_scale <= 5:
        raise BridgeError("invalid_arguments", "shape_scale must be within 0.2..5")
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise BridgeError("invalid_arguments", "A balloon Name of 1..128 characters is required")
    if level not in ("top", "detail"):
        raise BridgeError("invalid_arguments", "level must be 'top' or 'detail'")
    bom, top, nested = _bom_top_rows(document, bom_name, refresh)
    assembly = _bom_assembly(document, bom, assembly_name)
    explosion = _check_view_has_assembly(view, assembly)
    labeled_rows = top + nested if level == "detail" else top
    by_index = {row["index"]: row for row in labeled_rows}
    all_by_index = {row["index"]: row for row in top + nested}
    if items is None:
        wanted = [row["index"] for row in labeled_rows]
    else:
        if not isinstance(items, list) or not 1 <= len(items) <= BALLOON_LIMIT or any(not isinstance(i, str) for i in items) \
                or len(set(items)) != len(items):
            raise BridgeError("invalid_arguments", f"items must be 1..{BALLOON_LIMIT} unique Index texts or omitted")
        unknown = [i for i in items if i not in by_index]
        if unknown:
            raise BridgeError("invalid_arguments", f"Unknown BOM Index {unknown} for level '{level}'; available: {list(by_index)}",
                              [_reference(bom)])
        wanted = list(items)
    if len(wanted) > BALLOON_LIMIT:
        raise BridgeError("limit_exceeded", f"{len(wanted)} balloons exceed the limit of {BALLOON_LIMIT}")
    positions, anchors = positions or {}, anchors or {}
    if not isinstance(positions, dict) or not isinstance(anchors, dict) or set(positions) - set(wanted) or set(anchors) - set(wanted):
        raise BridgeError("invalid_arguments", "positions/anchors must be objects keyed by requested Index texts")
    existing = {(item.MCPBomIndex, item.MCPBomSource) for item in page.Views
                if item.TypeId == "TechDraw::DrawViewBalloon" and "MCPBomIndex" in item.PropertiesList
                and item.SourceView is not None and item.SourceView.Name == view.Name}
    duplicates = [i for i in wanted if (i, bom.Name) in existing]
    if duplicates:
        raise BridgeError("balloon_exists", f"Balloons for Index {duplicates} already exist on this view; use techdraw_update_bom_annotations",
                          [_reference(view)])
    _finish_projection()
    paper = _paper(page)
    radius = BALLOON_RADIUS_MM * shape_scale
    origins, unmatched, points = {}, [], {}
    for index in wanted:
        row = by_index[index]
        if index in anchors:
            point = anchors[index]
            if not isinstance(point, list) or len(point) != 3:
                raise BridgeError("invalid_arguments", "anchors values need three global mm coordinates")
            vector = FreeCAD.Vector(*[_number(value, "anchor") for value in point])
            component = None
        else:
            component, vector, reason = _row_point(assembly, all_by_index, index, explosion)
            if component is None:
                unmatched.append({"index": index, "name": row["name"], "reason": reason})
                continue
        origins[index] = _view_anchor_origin(view, vector)
        points[index] = (component.Name if component is not None else None)
    explicit = {}
    for index, position in positions.items():
        if index not in origins:
            continue
        if not isinstance(position, list) or len(position) != 2:
            raise BridgeError("invalid_arguments", "positions values need paper x/y in mm")
        x, y = _number(position[0], "position"), _number(position[1], "position")
        if not radius <= x <= paper[0] - radius or not radius <= y <= paper[1] - radius:
            raise BridgeError("invalid_arguments", f"Bubble for Index {index} would leave the paper")
        explicit[index] = (x, y)
    automatic = {index: _anchor_paper(view, origin) for index, origin in origins.items() if index not in explicit}
    placed, unplaced = _layout_bubbles(view, automatic, radius, paper) if automatic else ({}, {})
    placed.update(explicit)
    (center_x, center_y), scale, _ = _view_frame(view)
    created = []
    with document_transaction(document, "MCP: create_balloons"):
        for index in wanted:
            if index not in placed:
                continue
            row = by_index[index]
            bal = document.addObject("TechDraw::DrawViewBalloon", name)
            bal.SourceView = view
            page.addView(bal)
            bal.Text = index
            bal.BubbleShape, bal.EndType, bal.ShapeScale = shape, end_type, shape_scale
            bal.OriginX, bal.OriginY = origins[index]
            bal.X, bal.Y = (placed[index][0] - center_x) / scale, (placed[index][1] - center_y) / scale
            for prop, value in zip((p for p, _ in _BALLOON_PROPERTIES), (index, row["name"], bom.Name, view.Name, assembly.Name)):
                bal.addProperty("App::PropertyString", prop, "MCP")
                setattr(bal, prop, value)
                bal.setEditorMode(prop, 1)
            created.append(bal)
        document.recompute()
        for bal in created:
            if "Invalid" in bal.State:
                raise BridgeError("recompute_failed", f"Balloon is invalid: {bal.getStatusString()}", [_reference(bal)])
    balloons = [dict(_balloon_data(bal), component=points[bal.MCPBomIndex]) for bal in created]
    warnings = ["Anchors are the projected bounding-box centers of the first component per row; occlusion and overlap with "
                "other drawing items are not checked."]
    skipped = [row["index"] for row in nested] if level == "top" else []
    if skipped:
        warnings.append(f"Nested rows {skipped} are not labeled at level 'top'; use level='detail'.")
    return {"reference": _reference(view), "balloons": balloons, "unmatched": unmatched,
            "unplaced": [{"index": index, "reason": reason} for index, reason in unplaced.items()],
            "skipped_nested": skipped, "bubble_radius_mm": radius, "warnings": warnings}


def update_bom_annotations(doc_name: str, page_name: str, bom_name: str, refresh: bool = True, relayout: bool = False) -> dict:
    """Refresh the BOM, its tables and the anchors/texts of MCP balloons of that BOM on a page.

    Anchors and Index texts follow the model (matched by BOM Name); the bubble position stays unless relayout is true.
    Balloons whose component vanished are reported as orphaned and kept.
    """
    from freecad_ai_bridge.transactions import document_transaction

    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    document = page.Document
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                          [{"document": document.Name}])
    if type(relayout) is not bool:
        raise BridgeError("invalid_arguments", "relayout must be boolean")
    bom, top, nested = _bom_top_rows(document, bom_name, refresh)
    all_by_index = {row["index"]: row for row in top + nested}
    rows_by_name = {True: {}, False: {}}  # keyed by "nested row?"
    for row in top + nested:
        rows_by_name["." in row["index"]].setdefault(row["name"], []).append(row)
    tables = [item for item in page.Views if item.TypeId == "TechDraw::DrawViewSpreadsheet" and item.Source == bom]
    balloons = [item for item in page.Views if item.TypeId == "TechDraw::DrawViewBalloon"
                and "MCPBomSource" in item.PropertiesList and item.MCPBomSource == bom.Name]
    _finish_projection()
    updated, orphaned, covered = [], [], set()
    with document_transaction(document, "MCP: update_bom_annotations"):
        for table in tables:
            table.touch()
        by_view = {}
        for bal in balloons:
            view, assembly = bal.SourceView, document.getObject(bal.MCPAssembly)
            candidates = rows_by_name["." in bal.MCPBomIndex].get(bal.MCPBomName, [])
            reason = ("ambiguous_name" if len(candidates) > 1 else "row_removed" if not candidates else
                      "assembly_missing" if assembly is None else "not_in_view" if _view_explosion(view, assembly) is None else None)
            component = None
            if reason is None:
                component, point, reason = _row_point(assembly, all_by_index, candidates[0]["index"], _view_explosion(view, assembly))
            if reason is not None:
                orphaned.append({"balloon": bal.Name, "index": bal.MCPBomIndex, "name": bal.MCPBomName, "reason": reason})
                continue
            row = candidates[0]
            old_origin, old_text = (float(bal.OriginX), float(bal.OriginY)), str(bal.Text)
            origin = _view_anchor_origin(view, point)
            bal.OriginX, bal.OriginY = origin
            bal.Text = row["index"]
            bal.MCPBomIndex = row["index"]
            covered.add(row["index"])
            by_view.setdefault(view.Name, []).append(bal)
            updated.append({"balloon": bal.Name, "index": row["index"], "name": row["name"], "renumbered": old_text != row["index"],
                            "moved": math.hypot(origin[0] - old_origin[0], origin[1] - old_origin[1]) > 1e-6})
        if relayout:
            for view_name, members in by_view.items():
                view = document.getObject(view_name)
                radius = BALLOON_RADIUS_MM * max(float(m.ShapeScale) for m in members)
                placed, unplaced = _layout_bubbles(view, {m.Name: _anchor_paper(view, (float(m.OriginX), float(m.OriginY)))
                                                          for m in members}, radius, _paper(page))
                (center_x, center_y), scale, _ = _view_frame(view)
                for member in members:
                    if member.Name in placed:
                        member.X, member.Y = (placed[member.Name][0] - center_x) / scale, (placed[member.Name][1] - center_y) / scale
                    else:
                        orphaned.append({"balloon": member.Name, "index": member.MCPBomIndex, "name": member.MCPBomName,
                                         "reason": "relayout_" + unplaced[member.Name]})
        document.recompute()
    detail = any("." in index for index in covered) or any("." in str(bal.MCPBomIndex) for bal in balloons)
    return {"reference": _reference(bom), "bom": bom.Name, "tables": [table.Name for table in tables], "updated": updated,
            "orphaned": orphaned, "rows_without_balloon": [row["index"] for row in (top + nested if detail else top) if row["index"] not in covered],
            "relayout": relayout, "refreshed": refresh,
            "warnings": [] if updated or tables else ["No tables or MCP balloons of this BOM on the page."]}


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


def inspect_page(doc_name: str, page_name: str, check: bool = False) -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    if type(check) is not bool:
        raise BridgeError("invalid_arguments", "check must be a boolean")
    if not check:
        _validate_page(page)
        return _page_data(page)
    from freecad_ai_bridge.drawing_check import check_page

    # a broken page is exactly what the check has to describe, so it is reported instead of refused
    try:
        _validate_page(page)
        data = _page_data(page)
    except BridgeError as error:
        data = {"reference": _reference(page), "name": page.Name, "current": False,
                "validation_error": {"code": error.code, "message": str(error)}}
    data["completeness"] = check_page(page)
    return data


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


def update_page(doc_name: str, page_name: str) -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    page.Document.recompute()
    _finish_projection()
    for view in page.Views:  # the hatching of details is drawn by this tool and has to follow the model
        if "MCPHatch" in view.PropertiesList and view.BaseView is not None:
            _hatch_detail(view, view.BaseView)
    fitted = [item for item in page.Views if "MCPTolerance" in item.PropertiesList]
    for dimension in fitted:  # the limits of a tolerance class depend on the size, which may have changed
        _apply_tolerance(dimension, **json.loads(dimension.MCPTolerance))
    if gdt_symbols.follow(page) or fitted:
        page.Document.recompute()
        _finish_projection()
    return inspect_page(doc_name, page_name)


def set_layout(doc_name: str, page_name: str, view_name: str = None, x: float = None,
               y: float = None, scale: float = None, rotation: float = None,
               texts: dict = None, hidden_lines: bool = None, center_marks: bool = None, center_lines: list = None) -> dict:
    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    view = _object(doc_name, view_name) if view_name is not None else None
    manual_position = x is not None or y is not None
    if view is not None and view not in page.Views and view not in _model_views(page):
        raise BridgeError("invalid_reference", "Drawing item does not belong to the page", [_reference(view)])
    if view is None and any(value is not None for value in (x, y, rotation)):
        raise BridgeError("invalid_arguments", "Position/rotation require view_name")
    if center_lines is not None and (not isinstance(center_lines, list) or len(set(center_lines)) != len(center_lines)
                                     or set(center_lines) - {"horizontal", "vertical"}):
        raise BridgeError("invalid_arguments", "center_lines is a list of horizontal and/or vertical; [] removes them")
    if all(value is None for value in (x, y, scale, rotation, texts, hidden_lines, center_marks, center_lines)):
        raise BridgeError("invalid_arguments", "At least one layout field is required")
    if hidden_lines is not None or center_marks is not None or center_lines is not None:
        if view is None or not view.isDerivedFrom("TechDraw::DrawViewPart"):
            raise BridgeError("invalid_arguments", "hidden_lines/center_marks/center_lines require view_name of a model view")
    if view is not None:
        current_x, current_y = _paper_position(view)
        x, y = _position(page, current_x if x is None else x, current_y if y is None else y)
    if scale is not None:
        if view is not None and not view.isDerivedFrom("TechDraw::DrawViewPart") and view.TypeId not in {
                "TechDraw::DrawProjGroup", "TechDraw::DrawViewSpreadsheet"}:
            raise BridgeError("invalid_arguments", "Custom scale is only supported for model views and tables")
        scale = _scale(scale)
    if rotation is not None:
        rotation = _number(rotation, "rotation")
        if abs(rotation) > 360:
            rotation = math.fmod(rotation, 360)  # native Rotation is limited to +-360; wrap instead of clamping silently
    editable = dict(page.Template.EditableTexts)
    if texts is not None:
        if not isinstance(texts, dict) or not 1 <= len(texts) <= 100 or any(
                key not in editable or not isinstance(value, str) or len(value) > 4096 for key, value in texts.items()):
            raise BridgeError("invalid_arguments", "texts requires existing template keys and strings of at most 4096 characters")
        editable.update(texts)
    if view is not None:
        if manual_position and view.TypeId == "TechDraw::DrawProjGroupItem":
            for parent in view.InList:
                if parent.TypeId == "TechDraw::DrawProjGroup":
                    parent.AutoDistribute = False
        _set_paper_position(view, x, y)
        if rotation is not None:
            view.Rotation = rotation
    if scale is not None:
        target = view if view is not None else page
        if view is not None:
            view.ScaleType = "Custom"
        target.Scale = scale
    if texts is not None:
        page.Template.EditableTexts = editable
    if hidden_lines is not None:
        view.HardHidden = bool(hidden_lines)
    page.Document.recompute()
    _finish_projection()
    if view is not None and "MCPGdtLeader" in view.PropertiesList and manual_position:
        gdt_symbols.keep_shift(view)  # a frame moved by hand keeps that offset to its leader
    elif gdt_symbols.follow(page):  # tolerance frames are plain symbols and have to be moved with their views
        page.Document.recompute()
        _finish_projection()
    if center_marks is not None or (scale is not None and view is not None and "MCPCenterMarks" in view.PropertiesList
                                    and view.MCPCenterMarks):
        _center_marks(view, center_marks is not False)
        page.Document.recompute()
        _finish_projection()
    if center_lines is not None:
        _center_lines(view, center_lines)
        page.Document.recompute()
        _finish_projection()
    return inspect_page(doc_name, page_name)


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


def export_page(doc_name: str, page_name: str, path: str, format: str, overwrite: bool = False) -> dict:
    import TechDrawGui

    page = _typed(doc_name, page_name, "TechDraw::DrawPage")
    _validate_page(page)
    if not page.Views:
        raise BridgeError("drawing_not_ready", "Cannot export a page without model views", [_reference(page)])
    if format not in {"pdf", "svg", "dxf"} or type(overwrite) is not bool or not isinstance(path, str):
        raise BridgeError("invalid_arguments", "Expected pdf/svg/dxf format, absolute path and boolean overwrite")
    target = Path(path)
    if not target.is_absolute() or target.suffix.lower() != "." + format or not target.parent.is_dir():
        raise BridgeError("invalid_arguments", "Expected an absolute format-matching output path with an existing parent")
    target = target.resolve()
    if target.exists() and not target.is_file():
        raise BridgeError("invalid_arguments", "Output must be a regular file")
    if target.exists() and not overwrite:
        raise BridgeError("file_exists", "Existing output requires overwrite=true")
    if format == "dxf":
        import TechDraw

        exporter = getattr(TechDraw, "writeDXFPage", None)
    else:
        exporter = getattr(TechDrawGui, "exportPageAsPdf" if format == "pdf" else "exportPageAsSvg", None)
    if not callable(exporter):
        raise BridgeError("unsupported_feature", "Native TechDraw GUI exporter is unavailable")
    try:
        with tempfile.TemporaryDirectory(prefix="freecad-drawing-", dir=target.parent) as directory, \
                _page_view_open(page, format == "pdf"):
            staged = Path(directory) / ("page." + format)
            exporter(page, str(staged))
            content = staged.read_bytes()
            if not content:
                raise ValueError("Empty drawing export")
            if format == "svg":
                if ET.fromstring(content).tag != "{http://www.w3.org/2000/svg}svg":
                    raise ValueError("Invalid SVG output")
            elif format == "dxf":
                if b"ENTITIES" not in content or not content.rstrip().endswith(b"EOF"):
                    raise ValueError("Incomplete DXF output")
            elif not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
                raise ValueError("Incomplete PDF output")
            if overwrite:
                os.replace(staged, target)
            else:
                os.link(staged, target)
    except FileExistsError as error:
        raise BridgeError("file_exists", "Output appeared during export; not overwritten") from error
    except Exception as error:
        failure = BridgeError("file_write_failed", f"Drawing export failed at {target}: {error}", [_reference(page)])
        failure.bridge_state = "unknown"
        raise failure from error
    return {"reference": _reference(page), "file_name": str(target), "format": format,
            "bytes": target.stat().st_size, "paper_mm": _paper(page), "scale": float(page.Scale)}