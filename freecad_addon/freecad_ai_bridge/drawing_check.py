"""Completeness check of one TechDraw page (techdraw_inspect_page with check=true): read only, no recompute.

Two questions: what is missing for manufacturing, and what is wrong on the sheet. Most answers are heuristics on the
projected geometry and are marked so; an empty result never means that a drawing is complete.
"""

import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import FreeCAD
import Part

from freecad_ai_bridge import techdraw_ops as ops
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _reference

CHECKED = [
    "page has model views",
    "views, dimension and annotation positions on the paper",
    "views overlapping each other or the title block fields (bounding rectangles)",
    "dimension references lost or stale, view sources lost or not recomputed",
    "full circles and arcs without a radius or diameter dimension (matched by value)",
    "overall X/Y/Z extent of the view sources dimensioned (matched by value and direction)",
    "model views along a model axis without any dimension",
    "empty title block fields and unchanged sample texts of the template",
]
NOT_CHECKED = [
    "positions of holes and features, chains that do not close, over-dimensioning and duplicates",
    "tolerances, fits, surface finish, threads, material and edge-condition callouts (and whether their values are right)",
    "features visible only as hidden lines, ellipses (tilted circles), slots, angles, chamfers",
    "whether enough views or sections exist to define the shape",
    "overlap of dimension texts, annotations, balloons, leaders and tables with anything",
    "title block values (scale field against view scales, part numbers) and custom SVG graphics",
]
STATEMENT = ("Heuristic check of the listed points only. No findings does not mean the drawing is complete or fit for "
             "manufacturing; have it reviewed by a person.")
_OVERLAP_MM = 0.5  # rectangles that only touch are not reported
_VALUE_MM = 0.01
_EDITABLE = "{https://www.freecad.org/wiki/index.php?title=Svg_Namespace}editable"


def _finding(kind, severity, obj, why, heuristic=False, **extra):
    return {"kind": kind, "severity": severity, "object": None if obj is None else _reference(obj), "why": why,
            "heuristic": heuristic, **extra}


def _collect_views(page):
    """(model views, unknown objects). Unlike techdraw_ops._model_views an unknown object does not end the check."""
    views, unknown = [], []
    for item in page.Views:
        if item.TypeId == "TechDraw::DrawProjGroup":
            views.extend(item.Views)
        elif item.isDerivedFrom("TechDraw::DrawViewPart"):
            views.append(item)
        elif item.TypeId not in {"TechDraw::DrawViewDimension", "TechDraw::DrawViewAnnotation", "TechDraw::DrawLeaderLine",
                                 "TechDraw::DrawViewSpreadsheet", "TechDraw::DrawViewBalloon",
                                 "TechDraw::DrawWeldSymbol", "TechDraw::DrawTileWeld"}:
            if not (item.TypeId == "TechDraw::DrawViewSymbol" and "MCPGdt" in item.PropertiesList):
                unknown.append(item)
    return views, unknown


def _view_problem(view):
    """Why the projection of this view cannot be trusted or read, or None."""
    sources = list(view.Source)
    if "MCPSourceNames" in view.PropertiesList and [source.Name for source in sources] != list(view.MCPSourceNames):
        return "view_source_lost", "A source of the view was removed or replaced"
    if not sources:
        return "view_source_lost", "The view has no source object"
    for source in sources:
        if "Invalid" in source.State or (hasattr(source, "Shape") and source.Shape.isNull()):
            return "view_source_lost", f"Source {source.Name} is invalid or empty"
    if any("Touched" in item.State for item in sources + [view]) or "Invalid" in view.State:
        return "view_not_current", "View or source needs a recompute (techdraw_update_page)"
    if not view.getVisibleEdges():
        return "view_without_geometry", "The view shows no visible edge"
    return None


def _dimension_problem(dimension):
    try:
        if "MCPDimensionReferences" in dimension.PropertiesList:
            ops._validate_dimension(dimension)
            return None
        references = list(dimension.References2D)
        if not references and not list(dimension.References3D):
            return "The dimension refers to no geometry any more"
        for view, names in references:
            for name in names:
                if name.startswith("Edge") and view.getEdgeBySelection(name).isNull():
                    return f"Referenced {name} of view {view.Name} no longer exists"
                if name.startswith("Vertex"):
                    view.getVertexBySelection(name)
        if "Invalid" in dimension.State or not math.isfinite(float(dimension.getRawValue())):
            return "The dimension is invalid"
    except BridgeError as error:
        return str(error)
    except Exception as error:  # native lookups of lost subelements raise various types
        return f"Referenced geometry cannot be resolved ({error})"
    return None


def _rectangle(view):
    """Paper rectangle [x0, y0, x1, y1] of the visible edges of a view."""
    box = Part.makeCompound(view.getVisibleEdges()).BoundBox
    x, y = ops._paper_position(view)
    return [x - box.XLength / 2, y - box.YLength / 2, x + box.XLength / 2, y + box.YLength / 2]


def _overlap(first, second):
    return all(min(first[axis + 2], second[axis + 2]) - max(first[axis], second[axis]) > _OVERLAP_MM for axis in (0, 1))


def _transform(text):
    matrix = FreeCAD.Matrix()
    for name, body in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        values = [float(value) for value in re.split(r"[\s,]+", body.strip()) if value]
        step = FreeCAD.Matrix()
        if name == "translate":
            step.A14, step.A24 = values[0], values[1] if len(values) > 1 else 0.0
        elif name == "scale":
            step.A11, step.A22 = values[0], values[-1]
        elif name == "matrix":
            step.A11, step.A21, step.A12, step.A22, step.A14, step.A24 = values
        else:
            raise ValueError("Unsupported transform " + name)
        matrix = matrix.multiply(step)
    return matrix


def _template_fields(path):
    """{key: (sample text, (x, y) in the SVG viewBox or None)} of the editable fields, and the viewBox."""
    root = ET.parse(path).getroot()
    fields = {}

    def walk(element, matrix):
        if matrix is not None:
            try:
                matrix = matrix.multiply(_transform(element.get("transform")))
            except ValueError:
                matrix = None
        key = element.get(_EDITABLE)
        if key is not None:
            point = None
            if matrix is not None:
                anchor = element if element.get("x") is not None else next(iter(element), element)
                try:
                    moved = matrix.multVec(FreeCAD.Vector(float(anchor.get("x")), float(anchor.get("y")), 0))
                    point = (moved.x, moved.y)
                except (TypeError, ValueError):
                    pass
            fields[key] = ("".join(element.itertext()).strip(), point)
        for child in element:
            walk(child, matrix)

    walk(root, FreeCAD.Matrix())
    box = [float(value) for value in re.split(r"[\s,]+", root.get("viewBox", "").strip()) if value]
    return fields, box if len(box) == 4 else None


def _title_block_area(fields, box, paper):
    """Paper rectangle spanned by the anchor points of the title fields: a lower bound of the title block."""
    points = [point for _, point in fields.values() if point]
    if len(points) < 3 or box is None:
        return None
    xs = [(x - box[0]) * paper[0] / box[2] for x, _ in points]
    ys = [paper[1] - (y - box[1]) * paper[1] / box[3] for _, y in points]
    return [min(xs), min(ys), max(xs), max(ys)]


def _title_block(page, findings, skipped):
    template = page.Template
    values = dict(template.EditableTexts)
    if not values:
        skipped.append("title block: the template has no editable fields")
        return None
    empty = sorted(key for key, value in values.items() if not value.strip())
    if empty:
        findings.append(_finding("title_block_empty", "info", template,
                                 "Title block fields are empty; some may be optional", fields=empty))
    path = Path(str(template.Template))
    try:
        fields, box = _template_fields(path)
    except (OSError, ET.ParseError, ValueError):
        skipped.append("title block sample texts and area: the template file cannot be read")
        return None
    sample = sorted(key for key, value in values.items()
                    if value.strip() and key in fields and value.strip() == fields[key][0]
                    and not any(word in key.lower() for word in ("scale", "language")))
    if sample:
        findings.append(_finding("title_block_sample_text", "warning", template,
                                 "Fields still hold the invented sample text of the template", heuristic=True, fields=sample))
    area = _title_block_area(fields, box, ops._paper(page))
    if area is None:
        skipped.append("title block overlap: its area cannot be estimated from this template")
    return area


def _layout(page, views, area, findings):
    paper = ops._paper(page)
    rectangles = [(view, _rectangle(view)) for view in views]
    for index, (view, rectangle) in enumerate(rectangles):
        if rectangle[0] < -1 or rectangle[1] < -1 or rectangle[2] > paper[0] + 1 or rectangle[3] > paper[1] + 1:
            findings.append(_finding("view_off_paper", "error", view, "The view reaches beyond the sheet"))
        if area and _overlap(rectangle, area):
            findings.append(_finding("view_overlaps_title_block", "warning", view,
                                     "The view's bounding rectangle overlaps the area of the title block fields", heuristic=True))
        for other, second in rectangles[index + 1:]:
            if _overlap(rectangle, second):
                findings.append(_finding("views_overlap", "warning", view,
                                         f"Bounding rectangles of {view.Name} and {other.Name} overlap", heuristic=True,
                                         other=_reference(other)))
    for item in page.Views:
        if item.TypeId in {"TechDraw::DrawViewDimension", "TechDraw::DrawViewAnnotation"}:
            if item.TypeId == "TechDraw::DrawViewDimension" and not item.References2D:
                continue
            x, y = ops._paper_position(item)
            if not (0 <= x <= paper[0] and 0 <= y <= paper[1]):
                findings.append(_finding("text_off_paper", "error", item, "The text is placed outside the sheet"))


def _axes_on_page(view):
    """For the model axes X, Y, Z: their direction on the paper (a 2D unit vector when the axis lies in the view plane)."""
    zero = view.projectPoint(FreeCAD.Vector())
    result = []
    for axis in range(3):
        unit = [0.0, 0.0, 0.0]
        unit[axis] = 1.0
        moved = view.projectPoint(FreeCAD.Vector(*unit)) - zero
        result.append(ops._rotate(moved.x, moved.y, float(view.Rotation)))
    return result


def _principal(view):
    """True when the view looks along a model axis (not a pictorial view)."""
    lengths = sorted(math.hypot(*axis) for axis in _axes_on_page(view))
    return lengths[0] < 1e-4 and abs(lengths[1] - 1) < 1e-4


def _circles(views, dimensions, findings):
    measured = [float(item.getRawValue()) / (2 if item.Type == "Diameter" else 1)
                for item in dimensions if item.Type in ("Radius", "Diameter")]
    missing = {}  # (full circle?, radius) -> views
    for view in views:
        scale = float(view.getScale())
        for edge in view.getVisibleEdges()[:4096]:
            if type(edge.Curve).__name__ != "Circle":
                continue
            radius = edge.Curve.Radius / scale
            if all(abs(radius - other) > _VALUE_MM for other in measured):
                seen = missing.setdefault((bool(edge.isClosed()), round(radius, 3)), [])
                if view not in seen:
                    seen.append(view)
    for (full, radius), seen in sorted(missing.items(), key=lambda item: item[0]):
        if not full and (True, radius) in missing:
            continue
        what = f"Circle of diameter {2 * radius:g} mm" if full else f"Arc of radius {radius:g} mm"
        findings.append(_finding("circle_without_dimension" if full else "arc_without_dimension",
                                 "warning" if full else "info", seen[0],
                                 what + " has no radius or diameter dimension (a linear dimension or note is not recognised)",
                                 heuristic=True, radius_mm=radius, views=[view.Name for view in seen]))


def _extents(page, views, dimensions, findings, skipped):
    groups = {}
    for view in views:
        sources = [source for source in view.Source if hasattr(source, "Shape") and not source.Shape.isNull()]
        if sources:
            groups.setdefault(tuple(sorted(source.Name for source in sources)), (sources, []))[1].append(view)
    if not groups:
        skipped.append("overall extents: no view source has a shape")
    for names, (sources, _) in sorted(groups.items()):
        box = Part.makeCompound([source.Shape for source in sources]).optimalBoundingBox(False, False)
        lengths = [box.XLength, box.YLength, box.ZLength]
        covered = set()
        for dimension in dimensions:
            if not dimension.References2D:
                continue
            view = dimension.References2D[0][0]
            if not {source.Name for source in view.Source} & set(names):
                continue
            value = float(dimension.getRawValue())
            axes = _axes_on_page(view)
            flat = [axis for axis in range(3) if abs(math.hypot(*axes[axis]) - 1) < 1e-4]
            fits = [axis for axis in flat if abs(abs(value) - lengths[axis]) <= _VALUE_MM]
            if dimension.Type == "DistanceX":
                covered.update(axis for axis in fits if abs(axes[axis][1]) < 1e-4)
            elif dimension.Type == "DistanceY":
                covered.update(axis for axis in fits if abs(axes[axis][0]) < 1e-4)
            elif dimension.Type == "Distance":
                covered.update(fits)
            elif dimension.Type == "Diameter" and len(flat) == 2 and fits == flat:
                covered.update(fits)  # the outer diameter is both extents across the axis of the view
        for axis, name in enumerate("XYZ"):
            if axis not in covered and lengths[axis] > _VALUE_MM:
                findings.append(_finding(
                    "overall_extent_missing", "warning", page,
                    f"No dimension found for the overall {name} extent of {lengths[axis]:g} mm of {', '.join(names)}",
                    heuristic=True, axis=name, value_mm=round(lengths[axis], 4), sources=list(names)))


def check_page(page):
    findings, skipped = [], []
    views, unknown = _collect_views(page)
    for item in unknown:
        skipped.append(f"object {item.Name} ({item.TypeId}) is of a type this check does not read")
    if not views:
        findings.append(_finding("page_without_views", "error", page, "The page shows no model view"))
    readable = []
    for view in views:
        problem = _view_problem(view)
        if problem:
            findings.append(_finding(problem[0], "error", view, problem[1]))
        else:
            readable.append(view)
    dimensions = []
    for dimension in (item for item in page.Views if item.TypeId == "TechDraw::DrawViewDimension"):
        problem = _dimension_problem(dimension)
        if problem:
            findings.append(_finding("dimension_reference_broken", "error", dimension, problem))
            continue
        dimensions.append(dimension)
        if dimension.Arbitrary:
            findings.append(_finding("dimension_text_overridden", "warning", dimension,
                                     "The printed text is typed in and does not follow the model"))
    if len(readable) != len(views):
        skipped.append("geometry of views reported with an error")
    area = None
    if page.Template is None:
        findings.append(_finding("page_without_template", "error", page, "The page has no template"))
        skipped.append("layout and title block: no template")
    else:
        area = _title_block(page, findings, skipped)
        _layout(page, readable, area, findings)
    _circles(readable, dimensions, findings)
    _extents(page, readable, [item for item in dimensions if not item.Arbitrary], findings, skipped)
    dimensioned = {view.Name for item in dimensions for view, _ in item.References2D}
    for view in readable:
        if view.Name not in dimensioned and _principal(view):
            findings.append(_finding("view_without_dimension", "info", view,
                                     "No dimension refers to this view; that can be intended", heuristic=True))
    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda item: order[item["severity"]])
    return {"findings": findings,
            "coverage": {"checked": CHECKED, "not_checked": NOT_CHECKED, "skipped_on_this_page": skipped,
                         "statement": STATEMENT}}
