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

from freecad_ai_bridge import gdt_symbols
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
    "positions of full round holes and bosses with an axis along a model axis that a view looks at (dimension chains to an "
    "end or the middle of the part; symmetry about the middle is assumed)",
    "width, length and position of straight slots along a model axis",
    "angle or both legs of chamfers, inclined faces and cones (inclined in one plane)",
    "the same size dimensioned twice and closed (over-determined) chains of linear dimensions in views along a model axis",
    "a text naming the size of each threaded PartDesign hole",
    "overlap of dimension texts, annotations and tolerance symbols among each other (estimated text sizes)",
    "datum letters of tolerance frames have a datum label on the page",
]
NOT_CHECKED = [
    "positions of pockets, steps, ribs, free shapes and of features along axes that are not model axes",
    "dimensions of detail and pictorial views and oblique dimensions for positions and duplicates",
    "tolerances, fits, surface finish, material and edge-condition callouts (and whether their values are right)",
    "thread callouts of modelled or imported threads and of external threads; thread depth",
    "fillet radii beyond the match by value, ellipses (tilted circles), hole depths, compound angles",
    "whether enough views or sections exist to define the shape",
    "overlap of texts with view geometry, leaders, balloons and tables; overlap of balloons and tables",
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


def _frame(view, box):
    """For a view along a model axis: {model axis: (page axis, sign, offset)} with model = offset + sign * view coordinate."""
    if view.TypeId == "TechDraw::DrawViewDetail" or not _principal(view):
        return None
    centre, lengths = box.Center, (box.XLength, box.YLength, box.ZLength)
    frame = {}
    for axis, direction in enumerate(_axes_on_page(view)):
        flat = next((number for number in (0, 1) if abs(abs(direction[number]) - 1) < 1e-4), None)
        if flat is None:
            continue
        sign = 1.0 if direction[flat] > 0 else -1.0
        offset = centre[axis]
        if view.TypeId == "TechDraw::DrawViewSection":  # FreeCAD 26.3 does not centre a section on the model
            used = [view.getVertexByIndex(index).Point[flat] for index in
                    range(len(view.getVisibleVertexes()) + len(view.getHiddenVertexes()))]
            if used and abs(max(used) - min(used) - lengths[axis]) <= _VALUE_MM:
                offset -= sign * (max(used) + min(used)) / 2
        frame[axis] = (flat, sign, offset)
    return frame if len(frame) == 2 else None


class _Part:
    """What the dimensions of the views of one source group say, in model coordinates."""

    def __init__(self, names, sources):
        self.names = names
        self.sources = sources
        self.box = Part.makeCompound([source.Shape for source in sources]).optimalBoundingBox(False, False)
        self.low = (self.box.XMin, self.box.YMin, self.box.ZMin)
        self.high = (self.box.XMax, self.box.YMax, self.box.ZMax)
        self.views = []  # (view, frame)
        self.values = ([], [], [])  # distinct coordinates per axis
        self.parent = ([], [], [])  # union-find over them: connected = dimensioned against each other
        self.pairs = ([], [], [])  # dimensioned (node, node)
        self.round = []  # (radius, dimension) of radius and diameter dimensions
        self.angles = []

    def node(self, axis, value):
        for number, other in enumerate(self.values[axis]):
            if abs(other - value) <= 0.02:
                return number
        self.values[axis].append(value)
        self.parent[axis].append(len(self.parent[axis]))
        return len(self.values[axis]) - 1

    def root(self, axis, number):
        while self.parent[axis][number] != number:
            number = self.parent[axis][number]
        return number

    def same(self, axis, first, second):
        return self.root(axis, self.node(axis, first)) == self.root(axis, self.node(axis, second))

    def connect(self, axis, first, second):
        self.parent[axis][self.root(axis, first)] = self.root(axis, second)
        self.pairs[axis].append((first, second))

    def located(self, axis, value):
        """True when the coordinate is the middle or an end of the part, or a chain of dimensions leads to one."""
        datums = [self.low[axis], (self.low[axis] + self.high[axis]) / 2, self.high[axis]]
        root = self.root(axis, self.node(axis, value))
        if any(abs(value - datum) <= 0.02 for datum in datums) or any(
                self.root(axis, self.node(axis, datum)) == root for datum in datums):
            return True
        # a dimension between two places that lie symmetrically to the middle fixes both
        middle = self.low[axis] + self.high[axis]
        return any(abs(self.values[axis][first] + self.values[axis][second] - middle) <= 0.02 and self.root(axis, first) == root
                   for first, second in self.pairs[axis])


def _parts(views):
    parts = {}
    for view in views:
        sources = [source for source in view.Source if hasattr(source, "Shape") and not source.Shape.isNull()]
        if not sources:
            continue
        names = tuple(sorted(source.Name for source in sources))
        part = parts.get(names)
        if part is None:
            part = parts[names] = _Part(names, sources)
        frame = _frame(view, part.box)
        if frame:
            part.views.append((view, frame))
    return [parts[names] for names in sorted(parts)]


def _reference_point(view, name):
    """(point in view coordinates, is an axis-parallel line: the page axis it fixes)."""
    if name.startswith("Vertex"):
        return view.getVertexBySelection(name).Point, None
    edge = view.getEdgeBySelection(name)
    if hasattr(edge.Curve, "Center"):
        return edge.Curve.Center, None
    first, second = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
    flat = next((axis for axis in (0, 1) if abs(first[axis] - second[axis]) < 1e-6), None)
    return (first + second) * 0.5, flat


def _linear_points(view, dimension, names):
    """The two measured points of a linear dimension and the page axis it measures, or None (oblique, unreadable)."""
    value = abs(float(dimension.getRawValue()))
    if len(names) == 1:
        if not names[0].startswith("Edge"):
            return None
        vertexes = view.getEdgeBySelection(names[0]).Vertexes
        first, second, fixed = vertexes[0].Point, vertexes[-1].Point, None
    else:
        (first, one), (second, two) = (_reference_point(view, name) for name in names[:2])
        fixed = one if one is not None else two
    wanted = {"DistanceX": (0,), "DistanceY": (1,)}.get(dimension.Type, (0, 1) if fixed is None else (fixed,))
    for axis in wanted:
        if abs(abs(second[axis] - first[axis]) - value) <= _VALUE_MM:
            return first, second, axis
    return None


def _read_dimensions(parts, dimensions, findings, skipped):
    """Fill the coordinate graphs and report dimensions that say the same twice or close a chain."""
    seen = {}
    unread = []
    for dimension in dimensions:
        references = list(dimension.References2D)
        if not references:
            continue
        view, names = references[0]
        part, frame = next(((part, frame) for part in parts for item, frame in part.views if item == view), (None, None))
        if part is None:
            unread.append(dimension.Name)
            continue
        value = float(dimension.getRawValue())
        # a framed (theoretically exact) or bracketed (reference) value may repeat others
        informative = not dimension.TheoreticalExact and not dimension.FormatSpec.startswith("(")
        if dimension.Type in ("Radius", "Diameter"):
            radius = value / 2 if dimension.Type == "Diameter" else value
            part.round.append((radius, dimension))
            centre = view.getEdgeBySelection(names[0]).Curve.Center
            key = (part.names, "round", tuple((axis, round(offset + sign * centre[flat], 2))
                                              for axis, (flat, sign, offset) in sorted(frame.items())), round(radius, 2))
        elif dimension.Type == "Angle":
            part.angles.append(value)
            continue
        else:
            measured = _linear_points(view, dimension, list(names))
            if measured is None:
                unread.append(dimension.Name)
                continue
            first, second, flat = measured
            axis, (_, sign, offset) = next((axis, item) for axis, item in frame.items() if item[0] == flat)
            ends = sorted(offset + sign * point[flat] for point in (first, second))
            key = (part.names, axis, round(ends[0], 2), round(ends[1], 2))
            nodes = [part.node(axis, end) for end in ends]
            closes = part.root(axis, nodes[0]) == part.root(axis, nodes[1])
            if informative:
                part.connect(axis, *nodes)
                if closes and key not in seen:
                    findings.append(_finding(
                        "dimension_chain_closed", "warning", dimension,
                        f"The {'XYZ'[axis]} distance follows from other dimensions already (over-determined chain); "
                        "remove one or put it in brackets", heuristic=True, axis="XYZ"[axis]))
        if not informative:
            continue
        if key in seen:
            findings.append(_finding("dimension_duplicate", "warning", dimension,
                                     f"The same size is already dimensioned by {seen[key].Name}", heuristic=True,
                                     other=_reference(seen[key])))
        else:
            seen[key] = dimension
    if unread:
        skipped.append("not used for positions and duplicates (oblique, pictorial or detail view): " + ", ".join(unread[:20]))


def _model_features(part, skipped):
    """Round holes and bosses, slots, inclined faces and cones of the sources, found on the model itself."""
    shape = Part.makeCompound([source.Shape for source in part.sources])
    faces = shape.Faces
    if len(faces) > 3000:
        skipped.append(f"hole positions, slots and inclined faces of {', '.join(part.names)}: more than 3000 faces")
        return {}, [], [], []
    rounds, planes, cones, tilted = {}, [], [], 0
    for face in faces:
        surface = face.Surface
        kind = type(surface).__name__
        if kind not in ("Cylinder", "Cone", "Plane"):
            continue
        u0, u1, v0, v1 = face.ParameterRange
        if kind == "Plane":
            normal = face.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
            zero = [axis for axis in range(3) if abs(normal[axis]) < 1e-6]
            if len(zero) == 1 and min(abs(normal[axis]) for axis in range(3) if axis != zero[0]) > 1e-3:
                planes.append((zero[0], normal, face.BoundBox))
            elif not zero:
                tilted += 1
            continue
        axis = next((number for number in range(3) if abs(abs(surface.Axis[number]) - 1) < 1e-6), None)
        if axis is None:
            tilted += 1
            continue
        if kind == "Cone":
            cones.append((axis, surface, face))
            continue
        point = face.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        radial = point - surface.Center - surface.Axis * (point - surface.Center).dot(surface.Axis)
        inner = face.normalAt((u0 + u1) / 2, (v0 + v1) / 2).dot(radial) < 0
        others = [number for number in range(3) if number != axis]
        key = (axis, round(surface.Center[others[0]], 2), round(surface.Center[others[1]], 2), round(surface.Radius, 3), inner)
        rounds[key] = rounds.get(key, 0.0) + (u1 - u0)
    if tilted:
        skipped.append(f"{tilted} faces of {', '.join(part.names)} are inclined in two directions or not along a model axis")
    full, half = {}, []
    lengths = [part.high[axis] - part.low[axis] for axis in range(3)]
    for key, span in rounds.items():
        axis, first, second, radius, inner = key
        across = [lengths[number] for number in range(3) if number != axis]
        if span >= 2 * math.pi - 0.01 and (inner or 2 * radius < min(across) - 0.02):  # not the part's own outline
            full[key] = "hole" if inner else "boss"
        elif inner and abs(span - math.pi) < 0.01:
            half.append(key)
    slots, used = [], set()
    for index, first in enumerate(half):
        for second in half[index + 1:]:
            if first in used or second in used or (first[0], first[3]) != (second[0], second[3]):
                continue
            differ = [number for number in (1, 2) if abs(first[number] - second[number]) > 0.02]
            if len(differ) == 1:
                used.update((first, second))
                axes = [number for number in range(3) if number != first[0]]
                long = differ[0] - 1
                ends = sorted((first[differ[0]], second[differ[0]]))
                slots.append((first[0], axes[long], axes[1 - long], ends[0], ends[1], first[3 - differ[0]], first[3]))
    return full, slots, planes, cones


def _has_view(part, axis):
    return any(axis not in frame for _, frame in part.views)


def _feature_positions(page, part, full, notes, findings):
    missing = {}
    centre = part.box.Center
    circle_note = re.search(r"(?i)\b(PCD|BCD?|LK|Lochkreis|Teilkreis|bolt circle|pitch circle)\b", notes)
    pitch = {}
    for (axis, first, second, radius, inner) in full:
        others = [number for number in range(3) if number != axis]
        distance = round(math.hypot(first - centre[others[0]], second - centre[others[1]]), 2)
        pitch.setdefault((axis, radius, distance), []).append((first, second))
    for (axis, first, second, radius, inner), what in sorted(full.items()):
        if not _has_view(part, axis):
            continue
        others = [number for number in range(3) if number != axis]
        distance = round(math.hypot(first - centre[others[0]], second - centre[others[1]]), 2)
        if circle_note and distance > 0.02 and len(pitch[(axis, radius, distance)]) >= 3:
            continue
        for number, value in zip(others, (first, second)):
            if not part.located(number, value):
                missing.setdefault((what, number, round(value - part.low[number], 3)), []).append(round(2 * radius, 3))
    for (what, axis, offset), diameters in sorted(missing.items()):
        findings.append(_finding(
            "position_missing", "warning", page,
            f"No dimension chain fixes the {'XYZ'[axis]} position of the {what} at {offset:g} mm from the {'XYZ'[axis]} minimum "
            f"of {', '.join(part.names)} (a bolt circle note PCD/LK is accepted for 3 or more holes)", heuristic=True,
            feature=what, axis="XYZ"[axis], offset_mm=offset, diameters_mm=sorted(set(diameters)), count=len(diameters),
            sources=list(part.names)))


def _slots(page, part, slots, notes, findings):
    for axis, long, across, start, end, middle, radius in slots:
        if not _has_view(part, axis):
            continue
        length, width, missing = end - start, 2 * radius, []
        if not (any(abs(value - radius) <= _VALUE_MM for value, _ in part.round) or part.same(across, middle - radius, middle + radius)):
            missing.append("width")
        if not (part.same(long, start, end) or part.same(long, start - radius, end + radius)):
            missing.append("length")
        places = (start, end, (start + end) / 2, start - radius, end + radius)
        if not any(part.located(long, value) for value in places):
            missing.append(f"{'XYZ'[long]} position")
        if not any(part.located(across, value) for value in (middle, middle - radius, middle + radius)):
            missing.append(f"{'XYZ'[across]} position")
        if missing and not re.search(rf"(?<![\d.,]){width:g}\s*[x×]\s*(?:{length:g}|{length + width:g})(?![\d.,])", notes):
            findings.append(_finding(
                "slot_dimension_missing", "warning", page,
                f"Slot {width:g} x {length + width:g} mm of {', '.join(part.names)}: {', '.join(missing)} not dimensioned",
                heuristic=True, width_mm=round(width, 3), length_mm=round(length + width, 3), missing=missing,
                sources=list(part.names)))


def _inclined(page, part, planes, cones, notes, findings):
    lengths = [part.high[axis] - part.low[axis] for axis in range(3)]

    def angle_given(angles):
        return any(abs(value - angle) <= 0.05 for value in part.angles for angle in angles) or any(
            re.search(rf"(?<![\d.,]){angle:.4g}\s*°", notes) for angle in angles)

    noted_chamfer = re.search(r"(?i)chamfer|fase|(?<![\d.,])\d+(?:[.,]\d+)?\s*[x×]\s*45(?![\d])|\bC\s?\d", notes)
    found = {}
    for axis, normal, box in planes:
        if not _has_view(part, axis):
            continue
        first, second = [number for number in range(3) if number != axis]
        spans = {first: (box.XMin, box.YMin, box.ZMin)[first], second: (box.XMin, box.YMin, box.ZMin)[second]}
        tops = {first: (box.XMax, box.YMax, box.ZMax)[first], second: (box.XMax, box.YMax, box.ZMax)[second]}
        legs = [tops[number] - spans[number] for number in (first, second)]
        angle = math.degrees(math.atan2(abs(normal[first]), abs(normal[second])))
        small = max(legs) <= 0.2 * max(lengths)  # a short face next to the size of the part
        if angle_given((angle, 90 - angle, 90 + angle, 180 - angle)) or (noted_chamfer and abs(angle - 45) < 0.5) or all(
                part.located(number, spans[number]) and part.located(number, tops[number]) for number in (first, second)):
            continue
        key = ("chamfer" if small else "angle", round(min(angle, 90 - angle), 1), tuple(sorted(round(leg, 2) for leg in legs)))
        found[key] = found.get(key, 0) + 1
    for axis, surface, face in cones:
        if not _has_view(part, axis):
            continue
        _, _, v0, v1 = face.ParameterRange
        half = abs(math.degrees(surface.SemiAngle))
        radii = [surface.Radius + v * math.sin(surface.SemiAngle) for v in (v0, v1)]
        if min(radii) < 1e-3:  # drill point
            continue
        height = (v1 - v0) * math.cos(surface.SemiAngle)
        bottom = (face.BoundBox.XMin, face.BoundBox.YMin, face.BoundBox.ZMin)[axis]
        top = (face.BoundBox.XMax, face.BoundBox.YMax, face.BoundBox.ZMax)[axis]
        sized = any(abs(value - radius) <= _VALUE_MM for value, _ in part.round for radius in radii)
        if angle_given((half, 2 * half, 90 - half)) or (noted_chamfer and abs(half - 45) < 0.5) or (
                sized and part.same(axis, bottom, top)):
            continue
        key = ("chamfer" if height <= 0.2 * max(lengths) else "angle", round(half, 1),
               (round(height, 2), round(abs(radii[1] - radii[0]), 2)))
        found[key] = found.get(key, 0) + 1
    for (what, angle, legs), count in sorted(found.items()):
        findings.append(_finding(
            f"{what}_without_dimension", "warning", page,
            f"{count} inclined face(s) of {', '.join(part.names)} at {angle:g}° with legs {legs[0]:g} x {legs[1]:g} mm: "
            "neither the angle nor both legs are dimensioned (a note such as 2x45° also counts)", heuristic=True,
            angle_deg=angle, legs_mm=list(legs), count=count, sources=list(part.names)))


def _threads(page, part, notes, findings):
    holes, stack, seen = [], list(part.sources), set()
    while stack:
        item = stack.pop()
        if item.Name in seen:
            continue
        seen.add(item.Name)
        stack.extend(item.OutList)
        if item.TypeId == "PartDesign::Hole" and item.Threaded:
            holes.append(item)
    for hole in sorted(holes, key=lambda item: item.Name):
        size = str(hole.ThreadSize)
        metric = re.match(r"M\d+(?:\.\d+)?", size)
        size = metric.group(0) if metric else size
        if not re.search(rf"(?<![A-Za-z0-9]){re.escape(size)}(?![\d.,/])", notes):
            findings.append(_finding(
                "thread_without_callout", "warning", hole,
                f"Threaded hole {size}: no annotation or dimension text names the thread (techdraw_create_annotation)",
                heuristic=True, thread=size))


def _text_rectangles(page):
    """(object, paper rectangle) of dimension texts, annotations and tolerance symbols; sizes are estimated."""
    result = []
    for item in page.Views:
        if item.TypeId == "TechDraw::DrawViewDimension" and item.References2D:
            height = float(item.ViewObject.Fontsize) if item.ViewObject else 3.0
            spec = item.FormatSpec
            value = f"{float(item.getRawValue()):.2f}"
            text = re.sub(r"%[-+ 0#]*\d*(?:\.\d+)?[a-zA-Z]", value.rstrip("0").rstrip(".") if "w" in spec else value, spec)
            width = 0.55 * height * len(text)
            if item.Type == "DistanceY":  # the text may stand upright or lie along the line: take the common square
                width = height
        elif item.TypeId == "TechDraw::DrawViewAnnotation":
            size, lines = float(item.TextSize), list(item.Text)
            width, height = 0.5 * size * max(len(line) for line in lines), size * (1.2 * len(lines) - 0.2)
        elif "MCPGdtSize" in item.PropertiesList:
            width, height = item.MCPGdtSize
        else:
            continue
        x, y = ops._paper_position(item)
        result.append((item, [x - width / 2, y - height / 2, x + width / 2, y + height / 2]))
    return result


def _text_overlaps(page, findings):
    rectangles = _text_rectangles(page)
    for index, (item, rectangle) in enumerate(rectangles):
        for other, second in rectangles[index + 1:]:
            if _overlap(rectangle, second):
                findings.append(_finding("text_overlap", "warning", item,
                                         f"The texts of {item.Name} and {other.Name} overlap (estimated text sizes)",
                                         heuristic=True, other=_reference(other)))


def _features(page, views, dimensions, findings, skipped):
    parts = _parts(views)
    _read_dimensions(parts, dimensions, findings, skipped)
    notes = "\n".join([line for item in page.Views if item.TypeId == "TechDraw::DrawViewAnnotation" for line in item.Text]
                      + [item.FormatSpec for item in dimensions])
    for part in parts:
        full, slots, planes, cones = _model_features(part, skipped)
        _feature_positions(page, part, full, notes, findings)
        _slots(page, part, slots, notes, findings)
        _inclined(page, part, planes, cones, notes, findings)
        _threads(page, part, notes, findings)
    for frame, letters in gdt_symbols.missing_datums(page):
        findings.append(_finding("datum_reference_missing", "error", frame,
                                 f"The frame refers to datum {', '.join(letters)}, but no datum label with that letter is on the page",
                                 datums=letters))
    _text_overlaps(page, findings)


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
    _features(page, readable, [item for item in dimensions if not item.Arbitrary], findings, skipped)
    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda item: order[item["severity"]])
    return {"findings": findings,
            "coverage": {"checked": CHECKED, "not_checked": NOT_CHECKED, "skipped_on_this_page": skipped,
                         "statement": STATEMENT}}
