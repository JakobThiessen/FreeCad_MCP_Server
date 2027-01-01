"""Structured native drawing operations, executed only by the GUI executor."""

from pathlib import Path
import json
import math
import os
import re
import tempfile
import xml.etree.ElementTree as ET

import FreeCAD

from freecad_ai_bridge import gdt_symbols
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference
from freecad_ai_bridge.techdraw_support import (
    SERIES_KINDS,
    SYMBOL_UNIT_MM,
    _BALLOON_PROPERTIES,
    _add_dimension,
    _add_weld,
    _anchor_paper,
    _apply_tolerance,
    _balloon_data,
    _bom_assembly,
    _bom_top_rows,
    _center_lines,
    _center_marks,
    _check_tolerance,
    _check_view_has_assembly,
    _check_weld,
    _dimension_series,
    _drawing_selection,
    _finish_projection,
    _free_place,
    _hatch,
    _hatch_detail,
    _layout_bubbles,
    _lint_page,  # noqa: F401 - used through this module
    _model_views,
    _number,
    _off_sheet,
    _page_data,
    _page_view,
    _page_view_open,
    _paper,
    _paper_position,
    _position,
    _provenance,
    _rotate,  # noqa: F401 - used through this module
    _row_point,
    _scale,
    _set_paper_position,
    _table_data,
    _table_range,
    _template_path,
    _title_block,
    _typed,
    _validate_dimension,  # noqa: F401 - used through this module
    _validate_page,
    _vector,
    _view_anchor_origin,
    _view_data,
    _view_explosion,
    _view_frame,
)
TEXT_SIZE_RANGE = (0.1, 100.0)
LEADER_LIMIT = 1000.0


def list_templates() -> dict:
    directory = Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "Templates"
    return {"templates": [path.relative_to(directory).as_posix() for path in sorted(directory.rglob("*.svg"))],
            "directory": str(directory), "custom_templates": "absolute SVG paths only; trusted files"}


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
ROW_HEIGHT_RANGE = (2.0, 30.0)
LINE_WIDTH_RANGE = (0.05, 5.0)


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
BALLOON_LIMIT = 100
BALLOON_SHAPES = ("Circular", "None", "Triangle", "Inspection", "Hexagon", "Square", "Rectangle", "Line")
BALLOON_ENDS = ("Filled arrow", "Open arrow", "Tick", "Dot", "Open circle", "Fork", "Filled triangle", "None")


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
