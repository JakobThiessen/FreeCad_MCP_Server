"""Read-only model lint: structured findings for sketches, shapes and object states (CI plan C6).

Nothing here modifies the document. The only side effect is the sketch solver run that
``sketcher_ops.get_sketch_info`` also performs; it restores the untouched state.
"""

import math

import FreeCAD  # noqa: F401  (imported for its side effects / availability check)

from freecad_ai_bridge.contracts import BridgeError

DEFAULT_LIMIT = 200
MAX_LIMIT = 1000
MAX_SKETCH_GEOMETRY = 2000  # the open-profile check is quadratic
MAX_POINT_SAMPLES = 10
JOIN_TOLERANCE = 1e-6  # mm; endpoints closer than this count as joined
DEGENERATE_LENGTH = 1e-9

SEVERITIES = ("error", "warning", "info")
_SKETCH = "Sketcher::SketchObject"
_ENDPOINT_TYPES = {"LineSegment", "ArcOfCircle", "ArcOfEllipse", "ArcOfHyperbola", "ArcOfParabola", "BSplineCurve"}
_CLOSED_TYPES = {"Circle", "Ellipse"}
_DATUM_WORDS = ("Datum", "CoordinateSystem", "Origin")
_DATUM_SUFFIXES = ("::Plane", "::Line", "::Point")
_SHAPE_PREFIXES = ("PartDesign::", "Part::")


def _ref(obj):
    return {"document": obj.Document.Name, "object": obj.Name}


class _Findings:
    def __init__(self, limit):
        self.limit = limit
        self.items = []
        self.counts = {severity: 0 for severity in SEVERITIES}

    def add(self, severity, code, obj, message, **details):
        self.counts[severity] += 1
        if len(self.items) < self.limit:
            item = {"severity": severity, "code": code, "reference": _ref(obj), "type": obj.TypeId, "message": message}
            if details:
                item["details"] = details
            self.items.append(item)

    @property
    def truncated(self):
        return sum(self.counts.values()) > len(self.items)


def _consumers(obj):
    """Objects that depend on obj, ignoring containers that only group it."""
    return [other for other in obj.InList if "Group" not in other.PropertiesList]


def _cluster_degrees(points):
    """Return (index, degree) pairs for points joined within JOIN_TOLERANCE; degree = size of the cluster."""
    parent = list(range(len(points)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, first in enumerate(points):
        for j in range(i + 1, len(points)):
            if math.hypot(first[0] - points[j][0], first[1] - points[j][1]) <= JOIN_TOLERANCE:
                parent[find(i)] = find(j)
    sizes = {}
    for i in range(len(points)):
        root = find(i)
        sizes[root] = sizes.get(root, 0) + 1
    return [(i, sizes[find(i)]) for i in range(len(points))]


def _lint_sketch(sketch, findings):
    from freecad_ai_bridge.sketcher_ops import _get_constraint_status

    status = _get_constraint_status(sketch, raise_on_failure=False)
    if status["solver_status"] != 0:
        findings.add("error", "sketch_solver_failed", sketch, f"Sketch solver status {status['solver_status']}",
                     solver_status=status["solver_status"])
    if status["conflicting_constraint_indices"]:
        findings.add("error", "sketch_conflicting_constraints", sketch, "Sketch has conflicting constraints",
                     constraint_indices=status["conflicting_constraint_indices"])
    redundant = sorted(set(status["redundant_constraint_indices"]) | set(status["partially_redundant_constraint_indices"]))
    if redundant:
        findings.add("warning", "sketch_redundant_constraints", sketch, "Sketch has redundant constraints",
                     constraint_indices=redundant)
    if status["degrees_of_freedom"] > 0 and status["geometry_count"]:
        findings.add("warning", "sketch_underconstrained", sketch,
                     f"Sketch has {status['degrees_of_freedom']} degrees of freedom",
                     degrees_of_freedom=status["degrees_of_freedom"])

    count = sketch.GeometryCount
    geometry = [(index, sketch.Geometry[index]) for index in range(count) if not sketch.getConstruction(index)]
    if not geometry:
        findings.add("warning", "sketch_empty", sketch, "Sketch has no non-construction geometry")
        return
    if count > MAX_SKETCH_GEOMETRY:
        findings.add("info", "sketch_check_skipped", sketch,
                     f"Open-profile and point checks skipped: {count} geometries exceed {MAX_SKETCH_GEOMETRY}")
        return

    referenced = set()
    for constraint in sketch.Constraints:
        referenced.update(index for index in (constraint.First, constraint.Second) if index >= 0)

    degenerate, isolated, endpoints = [], [], []
    for index, geo in geometry:
        kind = type(geo).__name__
        if kind == "Point":
            if index not in referenced:
                isolated.append(index)
            continue
        if kind == "LineSegment" and geo.StartPoint.distanceToPoint(geo.EndPoint) <= DEGENERATE_LENGTH:
            degenerate.append(index)
            continue
        if kind in ("Circle", "ArcOfCircle") and geo.Radius <= DEGENERATE_LENGTH:
            degenerate.append(index)
            continue
        if kind in _CLOSED_TYPES or (kind == "BSplineCurve" and geo.isPeriodic()):
            continue
        if kind in _ENDPOINT_TYPES:
            endpoints.append((index, (geo.StartPoint.x, geo.StartPoint.y)))
            endpoints.append((index, (geo.EndPoint.x, geo.EndPoint.y)))
    if degenerate:
        findings.add("error", "sketch_degenerate_geometry", sketch, "Sketch has zero-length or zero-radius geometry",
                     geometry_indices=degenerate)
    if isolated:
        findings.add("warning", "sketch_isolated_point", sketch, "Sketch has points without any constraint",
                     geometry_indices=isolated)
    dangling = [(endpoints[i][0], endpoints[i][1]) for i, size in _cluster_degrees([p for _, p in endpoints]) if size == 1]
    if dangling:
        findings.add("warning", "sketch_open_profile", sketch,
                     f"Sketch has {len(dangling)} unconnected endpoint(s); a profile needs closed wires",
                     geometry_indices=sorted({index for index, _ in dangling}),
                     endpoints=[{"geometry_index": index, "x": round(point[0], 6), "y": round(point[1], 6)}
                                for index, point in dangling[:MAX_POINT_SAMPLES]])


def _is_datum(obj):
    return obj.TypeId.endswith(_DATUM_SUFFIXES) or any(word in obj.TypeId for word in _DATUM_WORDS)


def _is_result_object(obj):
    """Objects whose shape is a model result worth validating (not datums, origins or intermediate sketches)."""
    if not obj.TypeId.startswith(_SHAPE_PREFIXES) or _is_datum(obj):
        return False
    if obj.TypeId.startswith("PartDesign::") and obj.TypeId != "PartDesign::Body":
        return False  # features are covered through their Body
    return "Shape" in obj.PropertiesList


def _lint_shape(obj, findings):
    shape = obj.Shape
    if shape.isNull():
        if obj.TypeId == "PartDesign::Body":
            findings.add("warning", "body_empty", obj, "Body has no features with a shape")
        else:
            findings.add("error", "null_shape", obj, "Object has a null shape")
        return
    if not shape.isValid():
        findings.add("error", "brep_invalid", obj, "Shape fails the BRep validity check")
    if shape.Shells and not shape.isClosed() and shape.ShapeType in ("Shell", "Compound", "CompSolid"):
        findings.add("warning", "open_shell", obj, "Shape contains a shell that is not closed")
    if len(shape.Solids) > 1:
        findings.add("warning", "multiple_solids", obj, f"Shape contains {len(shape.Solids)} separate solids",
                     num_solids=len(shape.Solids))
    if shape.Solids and abs(shape.Volume) <= 1e-9:
        findings.add("error", "zero_volume", obj, "Solid has no volume")


def lint_document(doc_name: str, object_names: list = None, limit: int = DEFAULT_LIMIT) -> dict:
    """Return structured model-quality findings for a document without modifying it."""
    from freecad_ai_bridge.document_ops import _document, _object

    document = _document(doc_name)
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise BridgeError("invalid_arguments", f"limit must be an integer from 1 to {MAX_LIMIT}")
    if object_names is None:
        objects = list(document.Objects)
    else:
        if (not isinstance(object_names, list) or not object_names or len(object_names) > 500
                or any(not isinstance(name, str) for name in object_names)):
            raise BridgeError("invalid_arguments", "object_names must be a non-empty list of at most 500 object Names")
        objects = [_object(doc_name, name) for name in dict.fromkeys(object_names)]

    findings = _Findings(limit)
    checked = 0
    for obj in objects:
        checked += 1
        if "Invalid" in obj.State:
            findings.add("error", "object_invalid", obj, f"Object is invalid after recompute: {obj.getStatusString()}",
                         status=obj.getStatusString())
        elif "Touched" in obj.State:
            findings.add("info", "object_touched", obj, "Object is touched and needs a recompute")
        if obj.TypeId == _SKETCH:
            _lint_sketch(obj, findings)
            if not _consumers(obj):
                findings.add("info", "sketch_unused", obj, "No feature uses this sketch")
            continue
        if obj.TypeId == "PartDesign::Body":
            features = [member for member in obj.Group if member.TypeId.startswith("PartDesign::")
                        and not _is_datum(member)]
            if features and obj.Tip is None:
                findings.add("warning", "body_without_tip", obj, "Body has features but no Tip")
            elif features and obj.Tip is not features[-1]:
                findings.add("info", "tip_not_last", obj, "Body Tip is not the last feature; later features are not part of the result",
                             tip=obj.Tip.Name if obj.Tip else None, last_feature=features[-1].Name)
        if _is_result_object(obj) and (obj.TypeId == "PartDesign::Body" or not _consumers(obj)):
            _lint_shape(obj, findings)

    return {"reference": {"document": doc_name},
            "summary": {**{f"{severity}s": findings.counts[severity] for severity in SEVERITIES},
                        "objects_checked": checked},
            "clean": not any(findings.counts[severity] for severity in ("error", "warning")),
            "findings": findings.items, "truncated": findings.truncated}
