"""Revision-checked geometric queries on the GUI thread, in document-global mm."""

import math
import base64
import os
import tempfile
import uuid
from contextlib import contextmanager

import FreeCAD
import FreeCADGui

from freecad_ai_bridge import face_colors, render
from freecad_ai_bridge.contracts import BridgeError, has_shape, exact_bounds


class _Revisions:
    def __init__(self):
        self.documents = {}
        self.solving = 0

    def token(self, doc):
        if doc.Name not in self.documents:
            self.documents[doc.Name] = [uuid.uuid4().hex, 0]
        identity, counter = self.documents[doc.Name]
        return f"{identity}:{counter}"

    def changed(self, doc):
        self.token(doc)
        self.documents[doc.Name][1] += 1

    def slotCreatedDocument(self, doc):
        self.documents.pop(doc.Name, None)
        self.token(doc)

    def slotDeletedDocument(self, doc):
        self.documents.pop(doc.Name, None)

    def slotCreatedObject(self, obj):
        self.changed(obj.Document)

    def slotDeletedObject(self, obj):
        self.changed(obj.Document)

    def slotChangedObject(self, obj, property_name):
        # Sketch.solve() rewrites this derived solver flag on every read; it is not a geometry change.
        if property_name == "FullyConstrained" and obj.TypeId == "Sketcher::SketchObject":
            return
        # FreeCAD 26.3 also reports Constraints/Geometry while the solver writes back derived values.
        if self.solving and obj.TypeId == "Sketcher::SketchObject" and property_name in {"Constraints", "Geometry"}:
            return
        self.changed(obj.Document)

    @contextmanager
    def solve_quietly(self):
        """Mark solver write-backs of a read as no geometry change."""
        self.solving += 1
        try:
            yield
        finally:
            self.solving -= 1

    def slotRecomputedDocument(self, doc):
        self.changed(doc)

    def slotUndoDocument(self, doc):
        self.changed(doc)

    def slotRedoDocument(self, doc):
        self.changed(doc)


_revisions = _Revisions()
FreeCAD.addDocumentObserver(_revisions)
_KINDS = {"face": "Faces", "edge": "Edges", "vertex": "Vertexes"}
_PREFIXES = {"face": "Face", "edge": "Edge", "vertex": "Vertex"}
_TYPES = {"Plane": "plane", "Cylinder": "cylinder", "Cone": "cone", "Sphere": "sphere",
          "Toroid": "torus", "ToroidalSurface": "torus", "BSplineSurface": "bspline_surface",
          "Line": "line", "LineSegment": "line", "Circle": "circle", "Ellipse": "ellipse",
          "BSplineCurve": "bspline_curve", "BezierCurve": "bezier_curve"}


def _fail(code, message, doc_name=None, obj_name=None):
    references = [{"document": doc_name, "object": obj_name}] if doc_name else []
    raise BridgeError(code, message, references)


def _number(value, name, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        _fail("invalid_arguments", f"{name} must be a finite number")
    if minimum is not None and value < minimum:
        _fail("invalid_arguments", f"{name} must be >= {minimum}")
    return float(value)


def _vector(value, name):
    if not isinstance(value, list) or len(value) != 3:
        _fail("invalid_arguments", f"{name} must be three document-global coordinates")
    return [_number(component, name) for component in value]


def _xyz(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def _shape(doc_name, obj_name):
    if not isinstance(doc_name, str) or not doc_name.strip() or not isinstance(obj_name, str) or not obj_name.strip():
        _fail("invalid_arguments", "Explicit document and object Names are required")
    doc = FreeCAD.listDocuments().get(doc_name)
    if doc is None:
        _fail("document_not_found", "Document is not open", doc_name, obj_name)
    obj = doc.getObject(obj_name)
    if obj is None:
        _fail("object_not_found", "Object does not exist", doc_name, obj_name)
    if "Invalid" in obj.State:
        _fail("geometry_not_ready", "This object failed to compute, so a recompute alone will not help; "
              "check its inputs with inspect_object and get_console_log", doc_name, obj_name)
    if "Touched" in obj.State:
        _fail("geometry_not_ready", "Recompute the document (recompute_document) before querying geometry", doc_name, obj_name)
    if not has_shape(obj) or not obj.Shape.isValid():
        _fail("invalid_geometry", "Object must have a nonempty valid BRep shape", doc_name, obj_name)
    shape = obj.Shape.copy()
    if hasattr(obj, "getGlobalPlacement"):
        shape.Placement = obj.getGlobalPlacement().multiply(obj.Placement.inverse()).multiply(shape.Placement)
    else:
        parents = [parent for parent in obj.InList if hasattr(parent, "getGlobalPlacement")
                   and hasattr(parent, "Group") and obj in parent.Group]
        if len(parents) > 1:
            _fail("coordinate_system_mismatch", "Object has multiple geometric owners", doc_name, obj_name)
        if parents:
            shape.Placement = parents[0].getGlobalPlacement().multiply(shape.Placement)
    return doc, obj, shape


def _descriptor(element, kind):
    bounds = element.BoundBox
    result = {"kind": kind, "geometry_type": "vertex", "position": _xyz(element.Point if kind == "vertex" else element.CenterOfMass),
              "bbox": {"min": [bounds.XMin, bounds.YMin, bounds.ZMin], "max": [bounds.XMax, bounds.YMax, bounds.ZMax]},
              "normal": None, "axis": None, "radius": None, "area": None, "length": None}
    if kind == "vertex":
        return result
    geometry = element.Surface if kind == "face" else element.Curve
    result["geometry_type"] = _TYPES.get(type(geometry).__name__, "other")
    result["area" if kind == "face" else "length"] = element.Area if kind == "face" else element.Length
    if hasattr(geometry, "Radius"):
        result["radius"] = float(geometry.Radius)
    if hasattr(geometry, "Axis"):
        result["axis"] = _xyz(geometry.Axis)
    if kind == "face" and result["geometry_type"] == "plane":
        lower_u, upper_u, lower_v, upper_v = element.ParameterRange
        result["normal"] = _xyz(element.normalAt((lower_u + upper_u) / 2, (lower_v + upper_v) / 2))
    if kind == "edge" and result["geometry_type"] == "line":
        result["axis"] = _xyz(element.tangentAt(element.FirstParameter))
    return result


_EDGE_FILTERS = {"convexity", "on_face"}  # need the neighbouring faces, evaluated after the descriptor filters


def _filters(filters, tolerance, angular_tolerance, kind=None):
    _number(tolerance, "tolerance", 0)
    _number(angular_tolerance, "angular_tolerance", 0)
    if angular_tolerance > 180:
        _fail("invalid_arguments", "angular_tolerance must be <= 180 deg")
    filters = {} if filters is None else filters
    allowed = {"geometry_type", "position", "bbox", "normal", "axis", "radius", "area", "length"} | (_EDGE_FILTERS if kind == "edge" else set())
    if not isinstance(filters, dict) or set(filters) - allowed:
        _fail("invalid_arguments", "convexity and on_face are edge filters" if kind != "edge" and isinstance(filters, dict)
              and set(filters) & _EDGE_FILTERS else "Unknown geometric filter")
    for name, value in filters.items():
        if name == "convexity":
            if value not in {"convex", "concave"}:
                _fail("invalid_arguments", "convexity must be convex or concave")
        elif name == "on_face":
            if not isinstance(value, dict) or not value:
                _fail("invalid_arguments", "on_face requires at least one face filter")
            _filters(value, tolerance, angular_tolerance, "face")
        elif name == "geometry_type":
            if value not in set(_TYPES.values()) | {"vertex", "other"}:
                _fail("invalid_arguments", "Unknown geometry_type")
        elif name in {"position", "normal", "axis"}:
            coordinates = _vector(value, name)
            if name != "position" and sum(component * component for component in coordinates) == 0:
                _fail("invalid_arguments", f"{name} must not be zero")
        elif name == "bbox":
            if not isinstance(value, dict) or set(value) != {"min", "max"}:
                _fail("invalid_arguments", "bbox requires min and max vectors")
            minimum = _vector(value["min"], "bbox.min")
            maximum = _vector(value["max"], "bbox.max")
            if any(low > high for low, high in zip(minimum, maximum)):
                _fail("invalid_arguments", "bbox min must not exceed max")
        else:
            if not isinstance(value, dict) or not value or set(value) - {"min", "max"}:
                _fail("invalid_arguments", f"{name} requires min and/or max")
            for bound in value.values():
                _number(bound, name, 0)
            if value.get("min", 0) > value.get("max", math.inf):
                _fail("invalid_arguments", f"{name} min must not exceed max")
    return filters


def _angle(first, second, unoriented=False):
    first = FreeCAD.Vector(*first)
    second = FreeCAD.Vector(*second)
    angle = math.degrees(first.getAngle(second))
    return min(angle, 180 - angle) if unoriented else angle


def _matches(item, filters, tolerance, angular_tolerance):
    for name, value in filters.items():
        if name in _EDGE_FILTERS:
            continue
        actual = item[name]
        if actual is None:
            return False
        if name == "geometry_type":
            if actual != value:
                return False
        elif name == "position":
            if math.sqrt(sum((left - right) ** 2 for left, right in zip(actual, value))) > tolerance:
                return False
        elif name in {"normal", "axis"}:
            if _angle(actual, value, unoriented=name == "axis") > angular_tolerance:
                return False
        elif name == "bbox":
            if any(actual["min"][index] < value["min"][index] - tolerance or
                   actual["max"][index] > value["max"][index] + tolerance for index in range(3)):
                return False
        elif actual < value.get("min", -math.inf) - tolerance or actual > value.get("max", math.inf) + tolerance:
            return False
    return True


class _EdgeNeighbours:
    """Faces next to each edge of a shape, collected once."""

    def __init__(self, shape):
        self.solids = shape.Solids
        self.faces = {}
        for face in shape.Faces:
            for edge in face.Edges:
                self.faces.setdefault(edge.hashCode(), []).append((edge, face))

    def of(self, edge):
        return [face for other, face in self.faces.get(edge.hashCode(), []) if other.isSame(edge)]

    def convexity(self, edge):
        """convex or concave; None for seams, tangent transitions and edges that do not join two faces of a solid."""
        faces = self.of(edge)
        if len(faces) != 2 or faces[0].isSame(faces[1]) or not self.solids:
            return None
        point = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        first, second = (face.normalAt(*face.Surface.parameter(point)) for face in faces)
        if math.degrees(first.getAngle(second)) < 0.01:
            return None
        probe = first - second
        probe.normalize()
        # beside a concave edge this point is still inside the material, beside a convex edge it is outside
        point = point + probe * 1e-3
        return "concave" if any(solid.isInside(point, 1e-7, False) for solid in self.solids) else "convex"


def _matching(shape, kind, filters, tolerance, angular_tolerance, doc_name, obj_name, dressable=False):
    """Yield (index, descriptor) of matching subelements. dressable: only edges that a fillet or chamfer can change."""
    elements = getattr(shape, _KINDS[kind])
    if len(elements) > 10000:
        _fail("query_limit", "At most 10000 subelements per query", doc_name, obj_name)
    neighbours = _EdgeNeighbours(shape) if dressable or set(filters) & _EDGE_FILTERS else None
    boundary = None
    if "on_face" in filters:
        faces = [face for face in shape.Faces if _matches(_descriptor(face, "face"), filters["on_face"], tolerance, angular_tolerance)]
        if len(faces) != 1:
            _fail("selection_ambiguous" if faces else "selection_empty",
                  f"on_face must match exactly one face, found {len(faces)}", doc_name, obj_name)
        boundary = faces[0].Edges
    for index, element in enumerate(elements, 1):
        item = _descriptor(element, kind)
        if not _matches(item, filters, tolerance, angular_tolerance):
            continue
        if boundary is not None and not any(element.isSame(edge) for edge in boundary):
            continue
        if dressable or "convexity" in filters:
            convexity = neighbours.convexity(element)
            if convexity is None or filters.get("convexity", convexity) != convexity:
                continue
            item["convexity"] = convexity
        yield index, item


def _edge_filter(edge_filter):
    """Validate an edge filter without a document; returns filters, expected count and both tolerances."""
    if not isinstance(edge_filter, dict) or not {"filters", "expected_count"} <= set(edge_filter) <= {
            "filters", "expected_count", "tolerance", "angular_tolerance"}:
        _fail("invalid_arguments", "edge_filter requires filters and expected_count; tolerance and angular_tolerance are optional")
    expected = edge_filter["expected_count"]
    if type(expected) is not int or not 1 <= expected <= 256:
        _fail("invalid_arguments", "expected_count must be an integer in 1..256")
    tolerance, angular_tolerance = edge_filter.get("tolerance", 0.001), edge_filter.get("angular_tolerance", 0.001)
    return _filters(edge_filter["filters"], tolerance, angular_tolerance, "edge"), expected, tolerance, angular_tolerance


def _edges_by_filter(doc_name, obj_name, edge_filter):
    """Edge names described by {'filters', 'expected_count'}; seams and tangent transitions never match."""
    filters, expected, tolerance, angular_tolerance = _edge_filter(edge_filter)
    _, _, shape = _shape(doc_name, obj_name)
    found = list(_matching(shape, "edge", filters, tolerance, angular_tolerance, doc_name, obj_name, dressable=True))
    if len(found) != expected:
        listed = "; ".join(f"Edge{index} {item['geometry_type']} {item['convexity']} length {item['length']:.4g} at "
                           f"({', '.join(f'{value:.4g}' for value in item['position'])})" for index, item in found[:16])
        _fail("selection_count_mismatch" if found else "selection_empty",
              f"edge_filter matches {len(found)} edges, expected {expected}" + (f": {listed}" if found else "")
              + (" ..." if len(found) > 16 else ""), doc_name, obj_name)
    return [f"Edge{index}" for index, _ in found]


def list_subelements(doc_name: str, obj_name: str, kind: str, filters: dict = None,
                     tolerance: float = 0.001, angular_tolerance: float = 0.001,
                     offset: int = 0, limit: int = 100) -> dict:
    """List a bounded page of matching subelements; no recompute or document mutation."""
    filters = _filters(filters, tolerance, angular_tolerance, kind)
    if kind not in _KINDS:
        _fail("invalid_arguments", "kind must be face, edge or vertex")
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 256:
        _fail("invalid_arguments", "offset >= 0 and limit 1..256 must be integers")
    doc, obj, shape = _shape(doc_name, obj_name)
    revision = _revisions.token(doc)
    matches = []
    count = 0
    for index, item in _matching(shape, kind, filters, tolerance, angular_tolerance, doc_name, obj_name):
        if offset <= count < offset + limit:
            item["selection"] = {"document": doc.Name, "object": obj.Name, "revision": revision,
                                 "subelement": f"{_PREFIXES[kind]}{index}"}
            matches.append(item)
        count += 1
    return {"reference": {"document": doc.Name, "object": obj.Name}, "revision": revision,
            "coordinate_system": "document_global", "units": {"length": "mm", "area": "mm^2", "angle": "deg"},
            "total": count, "items": matches, "next_offset": offset + limit if offset + limit < count else None}


def select_subelement(doc_name: str, obj_name: str, kind: str, filters: dict = None,
                      tolerance: float = 0.001, angular_tolerance: float = 0.001) -> dict:
    """Require exactly one geometric match; never guess among multiple matches."""
    result = list_subelements(doc_name, obj_name, kind, filters, tolerance, angular_tolerance, limit=1)
    if result["total"] != 1:
        _fail("selection_empty" if result["total"] == 0 else "selection_ambiguous",
              f"Expected exactly one match, found {result['total']}", doc_name, obj_name)
    return dict(result["items"][0], reference=result["reference"])


def _resolve(selection):
    if not isinstance(selection, dict) or set(selection) != {"document", "object", "revision", "subelement"}:
        _fail("invalid_arguments", "selection requires document, object, revision and subelement")
    doc_name, obj_name = selection["document"], selection["object"]
    if not isinstance(doc_name, str) or not doc_name.strip() or not isinstance(obj_name, str) or not obj_name.strip():
        _fail("invalid_arguments", "Selection requires explicit document and object Names")
    doc = FreeCAD.listDocuments().get(doc_name)
    if doc is None:
        _fail("document_not_found", "Document is not open", doc_name, obj_name)
    if selection["revision"] != _revisions.token(doc):
        _fail("stale_selection", "Document changed; query geometry again", doc_name, obj_name)
    doc, obj, shape = _shape(doc_name, obj_name)
    name = selection["subelement"]
    for kind, prefix in _PREFIXES.items():
        suffix = name[len(prefix):] if isinstance(name, str) and name.startswith(prefix) else ""
        if suffix.isascii() and suffix.isdigit() and not suffix.startswith("0"):
            index = int(suffix)
            elements = getattr(shape, _KINDS[kind])
            if 1 <= index <= len(elements):
                return doc, obj, elements[index - 1], kind
    _fail("invalid_reference", "Subelement does not exist", doc_name, obj_name)


def _feature_support(owner, subelement, body, consumer=None):
    """Return (support, redirect) for something inside ``body`` that refers to ``owner``.

    A Body depends on everything inside it, so a sketch, datum or feature referring to its own Body closes a dependency cycle that
    FreeCAD computes correctly only by chance. The same subelement of the Body Tip is used instead; redirect names both objects.
    ``consumer``: existing object that must not already be used by the support (sketch attached to a feature built from it).
    """
    redirect = None
    if body is not None and owner == body:
        tip = body.Tip
        if tip is None:
            _fail("invalid_reference", f"Body '{body.Name}' has no Tip feature to refer to", body.Document.Name, body.Name)
        kind = next(kind for kind, prefix in _PREFIXES.items() if subelement.startswith(prefix))
        index = int(subelement[len(_PREFIXES[kind]):]) - 1
        (_, _, body_shape), (_, _, tip_shape) = (_shape(body.Document.Name, item.Name) for item in (body, tip))
        elements, candidates = getattr(body_shape, _KINDS[kind]), getattr(tip_shape, _KINDS[kind])
        if len(elements) != len(candidates) or not _same_place(elements[index], candidates[index], kind):
            _fail("invalid_reference", f"Select the {kind} on feature '{tip.Name}' instead of its Body '{body.Name}'",
                  body.Document.Name, tip.Name)
        redirect = {"from": body.Name, "to": tip.Name}
        owner = tip
    if consumer is not None and (owner == consumer or consumer in owner.OutListRecursive):
        _fail("dependency_conflict", f"'{owner.Name}' is built from '{consumer.Name}'; attaching it there would be a dependency cycle",
              owner.Document.Name, owner.Name)
    return owner, redirect


def _same_place(first, second, kind):
    first, second = _descriptor(first, kind), _descriptor(second, kind)
    return first["geometry_type"] == second["geometry_type"] and all(
        abs(left - right) <= 1e-6 for left, right in zip(first["position"], second["position"]))


def resolve_subelement(selection: dict) -> dict:
    """Validate revision before resolving the exact issued subelement name."""
    doc, obj, element, kind = _resolve(selection)
    return dict(_descriptor(element, kind), selection=selection,
                reference={"document": doc.Name, "object": obj.Name})


def _selection_names(doc_name, obj_name, selections, kind):
    if not isinstance(selections, list) or not selections:
        _fail("invalid_arguments", "A nonempty subelement list is required", doc_name, obj_name)
    names = []
    for selection in selections:
        if isinstance(selection, dict):
            doc, obj, element, actual_kind = _resolve(selection)
            if (doc.Name, obj.Name, actual_kind) != (doc_name, obj_name, kind):
                _fail("invalid_reference", "Selection belongs to a different object or subelement kind", doc_name, obj_name)
            names.append(selection["subelement"])
        else:
            names.append(selection)
    return names


def _target(reference):
    if isinstance(reference, dict) and "revision" in reference:
        return _resolve(reference)
    if not isinstance(reference, dict) or set(reference) != {"document", "object"}:
        _fail("invalid_arguments", "Target must be an object reference or complete revision-checked selection")
    doc, obj, shape = _shape(reference["document"], reference["object"])
    return doc, obj, shape, "shape"


def _pair(first, second):
    left, right = _target(first), _target(second)
    if left[0].Name != right[0].Name:
        _fail("coordinate_system_mismatch", "Targets must belong to the same document", left[0].Name, left[1].Name)
    references = [{"document": target[0].Name, "object": target[1].Name} for target in (left, right)]
    return left, right, references


def measure_distance(first: dict, second: dict) -> dict:
    """Kernel minimum distance between finite BRep objects or selected subelements."""
    left, right, references = _pair(first, second)
    distance, pairs, details = left[2].distToShape(right[2])
    return {"distance": distance, "unit": "mm", "coordinate_system": "document_global",
            "closest_points": [{"first": _xyz(pair[0]), "second": _xyz(pair[1])} for pair in pairs[:32]],
            "solution_count": len(pairs), "truncated": len(pairs) > 32,
            "revision": _revisions.token(left[0]), "references": references}


def measure_angle(first: dict, second: dict) -> dict:
    """Smallest unoriented line/line, plane/plane or line/plane angle (0..90 deg)."""
    left, right, references = _pair(first, second)
    descriptors = []
    for target in (left, right):
        if target[3] not in {"face", "edge"}:
            _fail("unsupported_geometry", "Angle needs selected straight edges or planar faces", target[0].Name, target[1].Name)
        item = _descriptor(target[2], target[3])
        if item["geometry_type"] not in {"line", "plane"}:
            _fail("unsupported_geometry", "Angle supports only lines and planes", target[0].Name, target[1].Name)
        descriptors.append(item)
    first_item, second_item = descriptors
    first_vector = first_item["normal"] if first_item["geometry_type"] == "plane" else first_item["axis"]
    second_vector = second_item["normal"] if second_item["geometry_type"] == "plane" else second_item["axis"]
    angle = _angle(first_vector, second_vector, unoriented=True)
    if first_item["geometry_type"] != second_item["geometry_type"]:
        angle = 90 - angle
    return {"angle": angle, "unit": "deg", "convention": "smallest_unoriented_0_to_90",
            "types": [item["geometry_type"] for item in descriptors], "references": references,
            "revision": _revisions.token(left[0])}


def check_interference(first: dict, second: dict, contact_tolerance: float = 0.001,
                       volume_tolerance: float = 0.000001) -> dict:
    """Static solid intersection volume and minimum distance; never continuous collision assurance."""
    _number(contact_tolerance, "contact_tolerance", 0)
    _number(volume_tolerance, "volume_tolerance", 0)
    left, right, references = _pair(first, second)
    for target in (left, right):
        shape = target[2]
        if target[3] != "shape" or not shape.Solids or any(not solid.isClosed() for solid in shape.Solids):
            _fail("unsupported_geometry", "Interference requires whole objects containing closed solids", target[0].Name, target[1].Name)
        if len(shape.Faces) != sum(len(solid.Faces) for solid in shape.Solids):
            _fail("unsupported_geometry", "Mixed solid/surface shapes are unsupported", target[0].Name, target[1].Name)
    common = left[2].common(right[2])
    if not common.isNull() and not common.isValid():
        _fail("invalid_geometry", "Kernel intersection is invalid", left[0].Name, left[1].Name)
    volume = 0.0 if common.isNull() else common.Volume
    distance = left[2].distToShape(right[2])[0]
    interference = volume > volume_tolerance
    within_contact = distance <= contact_tolerance
    return {"distance": distance, "intersection_volume": volume, "interference": interference,
            "within_contact_tolerance": within_contact,
            "classification": "interference" if interference else "contact" if within_contact else "separated",
            "contact_tolerance": contact_tolerance, "volume_tolerance": volume_tolerance,
            "units": {"distance": "mm", "volume": "mm^3"}, "references": references,
            "revision": _revisions.token(left[0]), "warnings": ["Static discrete state only; no continuous collision or manufacturing safety assurance."]}


MASS_OBJECT_LIMIT = 50
MASS_DENSITY_MAX = 30000.0  # kg/m^3 (osmium is about 22590)


def _solid_inertia(solids):
    """(center of mass, unit-density inertia tensor in mm^5 about it) of solids; per-solid values combined by the parallel-axis theorem."""
    volumes = [float(solid.Volume) for solid in solids]
    total = sum(volumes)
    centers = [solid.CenterOfMass for solid in solids]
    center = [sum(v * c[axis] for v, c in zip(volumes, centers)) / total for axis in range(3)]
    tensor = [[0.0] * 3 for _ in range(3)]
    for solid, volume, solid_center in zip(solids, volumes, centers):
        matrix = solid.MatrixOfInertia  # about the solid's own center of mass
        local = [[matrix.A11, matrix.A12, matrix.A13], [matrix.A21, matrix.A22, matrix.A23], [matrix.A31, matrix.A32, matrix.A33]]
        r = [solid_center[axis] - center[axis] for axis in range(3)]
        square = sum(value * value for value in r)
        for i in range(3):
            for j in range(3):
                tensor[i][j] += local[i][j] + volume * ((square if i == j else 0.0) - r[i] * r[j])
    return FreeCAD.Vector(*center), tensor


def _principal_axes(tensor):
    """Eigenvalues (ascending) and unit eigenvectors of a symmetric 3x3 tensor by Jacobi rotations."""
    a = [list(map(float, row)) for row in tensor]
    v = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for _ in range(60):
        p, q = max(((0, 1), (0, 2), (1, 2)), key=lambda pair: abs(a[pair[0]][pair[1]]))
        if abs(a[p][q]) < 1e-15 * (abs(a[p][p]) + abs(a[q][q]) + 1e-300):
            break
        theta = (a[q][q] - a[p][p]) / (2 * a[p][q])
        t = math.copysign(1.0, theta) / (abs(theta) + math.sqrt(theta * theta + 1))
        c = 1 / math.sqrt(t * t + 1)
        sn = t * c
        for k in range(3):
            akp, akq = a[k][p], a[k][q]
            a[k][p], a[k][q] = c * akp - sn * akq, sn * akp + c * akq
        for k in range(3):
            apk, aqk = a[p][k], a[q][k]
            a[p][k], a[q][k] = c * apk - sn * aqk, sn * apk + c * aqk
        for k in range(3):
            vkp, vkq = v[k][p], v[k][q]
            v[k][p], v[k][q] = c * vkp - sn * vkq, sn * vkp + c * vkq
    order = sorted(range(3), key=lambda i: a[i][i])
    return [a[i][i] for i in order], [[v[k][i] for k in range(3)] for i in order]


def _mass_item(document, name, density):
    obj = document.getObject(name)
    if obj is None:
        _fail("object_not_found", f"Object '{name}' is not in '{document.Name}'", document.Name, name)
    shape = obj.Shape if has_shape(obj) else None
    if shape is None:
        _fail("unsupported_geometry", "The object has no shape", document.Name, name)
    if not shape.Solids or any(not solid.isClosed() for solid in shape.Solids) \
            or len(shape.Faces) != sum(len(solid.Faces) for solid in shape.Solids):
        _fail("unsupported_geometry", "Mass properties need whole objects made of closed solids only", document.Name, name)
    volume = float(sum(solid.Volume for solid in shape.Solids))
    if not volume > 0:
        _fail("invalid_geometry", "The solids have zero or negative volume", document.Name, name)
    center, unit = _solid_inertia(shape.Solids)
    box = exact_bounds(shape)
    item = {"reference": {"document": document.Name, "object": obj.Name}, "label": obj.Label, "solids": len(shape.Solids),
            "volume_mm3": volume, "area_mm2": float(shape.Area), "center_of_mass_mm": [center.x, center.y, center.z],
            "bounding_box_mm": {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]},
            "density_kg_m3": density}
    if density is not None:
        factor = density * 1e-9  # kg/mm^3
        item["mass_kg"] = volume * factor
        item["inertia_kg_mm2"] = [[value * factor for value in row] for row in unit]
        moments, axes = _principal_axes(item["inertia_kg_mm2"])
        item["principal_moments_kg_mm2"], item["principal_axes"] = moments, axes
    return item


def get_mass_properties(doc_name: str, obj_names: list, density_kg_m3: float = None, densities: dict = None,
                        combine: bool = True) -> dict:
    """Volume, area, center of mass and (with a density) mass and inertia of whole solid objects, document-global mm.

    Density in kg/m^3 per object (densities) or one default (density_kg_m3); mass = volume x density, inertia tensor about
    the center of mass in the global axes in kg*mm^2. combine adds the total over all objects (parallel-axis theorem).
    """
    if not isinstance(doc_name, str) or not doc_name.strip():
        _fail("invalid_arguments", "An explicit document Name is required")
    document = FreeCAD.listDocuments().get(doc_name)
    if document is None:
        _fail("document_not_found", "Document is not open", doc_name)
    if not isinstance(obj_names, list) or not 1 <= len(obj_names) <= MASS_OBJECT_LIMIT \
            or any(not isinstance(name, str) or not name.strip() for name in obj_names) or len(set(obj_names)) != len(obj_names):
        _fail("invalid_arguments", f"Select 1..{MASS_OBJECT_LIMIT} unique object Names", doc_name)
    if not isinstance(combine, bool):
        _fail("invalid_arguments", "combine must be boolean", doc_name)
    densities = {} if densities is None else densities
    if not isinstance(densities, dict) or set(densities) - set(obj_names):
        _fail("invalid_arguments", "densities must be an object keyed by the requested object Names", doc_name)

    def checked(value, label):
        value = _number(value, label)
        if not 0 < value <= MASS_DENSITY_MAX:
            _fail("invalid_arguments", f"{label} must be within (0, {MASS_DENSITY_MAX}] kg/m^3", doc_name)
        return value

    default = None if density_kg_m3 is None else checked(density_kg_m3, "density_kg_m3")
    items = []
    for name in obj_names:
        density = checked(densities[name], f"densities[{name}]") if name in densities else default
        items.append(_mass_item(document, name, density))
    warnings = ["Solids that overlap (or an assembly listed together with its parts) are counted twice; no manufacturing or "
                "strength assurance."]
    result = {"reference": {"document": document.Name}, "objects": items, "units": {
        "length": "mm", "volume": "mm^3", "area": "mm^2", "mass": "kg", "density": "kg/m^3", "inertia": "kg*mm^2"},
        "references": [item["reference"] for item in items], "warnings": warnings}
    if combine and len(items) > 1:
        volume = sum(item["volume_mm3"] for item in items)
        total = {"volume_mm3": volume, "objects": len(items)}
        if all(item["density_kg_m3"] is not None for item in items):
            mass = sum(item["mass_kg"] for item in items)
            center = [sum(item["mass_kg"] * item["center_of_mass_mm"][axis] for item in items) / mass for axis in range(3)]
            tensor = [[0.0] * 3 for _ in range(3)]
            for item in items:
                r = [item["center_of_mass_mm"][axis] - center[axis] for axis in range(3)]
                square = sum(value * value for value in r)
                for i in range(3):
                    for j in range(3):
                        tensor[i][j] += item["inertia_kg_mm2"][i][j] + item["mass_kg"] * ((square if i == j else 0.0) - r[i] * r[j])
            total.update({"mass_kg": mass, "center_of_mass_mm": center, "inertia_kg_mm2": tensor})
        else:
            total["center_of_volume_mm"] = [sum(item["volume_mm3"] * item["center_of_mass_mm"][axis] for item in items) / volume
                                            for axis in range(3)]
            warnings.append("Mass, center of mass and inertia of the total need a density for every object; only volume and "
                            "center of volume are given.")
        result["total"] = total
    return result


def _gui_document(doc_name):
    if not isinstance(doc_name, str) or not doc_name.strip():
        _fail("invalid_arguments", "An explicit document Name is required")
    doc = FreeCAD.listDocuments().get(doc_name)
    if doc is None:
        _fail("document_not_found", "Document is not open", doc_name)
    if not FreeCAD.GuiUp:
        _fail("gui_unavailable", "A GUI view is required", doc_name)
    return doc, FreeCADGui.getDocument(doc.Name).activeView()


def highlight_subelements(doc_name: str, selections: list) -> dict:
    """Replace only this document's GUI selection after validating every token; empty clears."""
    doc, active_view = _gui_document(doc_name)
    if not isinstance(selections, list) or len(selections) > 100:
        _fail("invalid_arguments", "At most 100 selections are allowed", doc_name)
    for selection in selections:
        target_doc, obj, element, kind = _resolve(selection)
        if target_doc.Name != doc.Name:
            _fail("coordinate_system_mismatch", "Highlight selections must belong to the target document", doc_name)
    requested = {(selection["object"], selection["subelement"]) for selection in selections}
    if len(requested) != len(selections):
        _fail("invalid_arguments", "Duplicate highlight selections are not allowed", doc_name)
    previous = [(entry.DocumentName, entry.ObjectName, list(entry.SubElementNames))
                for entry in FreeCADGui.Selection.getSelectionEx(doc.Name)]
    try:
        FreeCADGui.Selection.clearSelection(doc.Name)
        for selection in selections:
            FreeCADGui.Selection.addSelection(doc.Name, selection["object"], selection["subelement"])
        FreeCADGui.updateGui()
        actual = {(entry.ObjectName, name) for entry in FreeCADGui.Selection.getSelectionEx(doc.Name) for name in entry.SubElementNames}
        if actual != requested:
            _fail("selection_failed", "GUI rejected one or more selections", doc_name)
    except Exception:
        FreeCADGui.Selection.clearSelection(doc.Name)
        for document, name, subelements in previous:
            for subelement in subelements or [""]:
                FreeCADGui.Selection.addSelection(document, name, subelement)
        raise
    return {"reference": {"document": doc.Name}, "selections": selections, "count": len(selections),
            "warnings": ["GUI selection only; hidden objects are not made visible. Not a document Undo operation."]}


def get_view_state(doc_name: str, obj_names: list) -> dict:
    """Read camera orientation and bounded appearance values for restoration via view tools."""
    doc, active_view = _gui_document(doc_name)
    if not isinstance(obj_names, list) or len(obj_names) > 256 or any(not isinstance(name, str) for name in obj_names):
        _fail("invalid_arguments", "obj_names must contain at most 256 internal Names", doc_name)
    objects = []
    for name in obj_names:
        obj = doc.getObject(name)
        if obj is None:
            _fail("object_not_found", "Object does not exist", doc_name, name)
        provider = obj.ViewObject
        objects.append({"name": name, "visible": bool(provider.Visibility),
                        "color": list(provider.ShapeColor) if hasattr(provider, "ShapeColor") else None,
                        "transparency": provider.Transparency if hasattr(provider, "Transparency") else None,
                        **face_colors.report(obj)})
    selection = [{"object": entry.ObjectName, "subelements": list(entry.SubElementNames)}
                 for entry in FreeCADGui.Selection.getSelectionEx(doc.Name)]
    return {"reference": {"document": doc.Name}, "objects": objects, "selection": selection,
            "camera_quaternion": list(active_view.getCameraOrientation().Q)}


def capture_view(doc_name: str, width: int = 800, height: int = 600, view: str = "isometric",
                 selections: list = None, direction: list = None, objects: list = None, section: dict = None,
                 page_name: str = None, perspective: bool = False, edges: bool = True, views: list = None,
                 shading: str = None) -> dict:
    """Capture an explicit document without recompute, preserving geometry revision; replace highlight only when supplied.

    objects/section draw shape copies (user view untouched); page_name draws a TechDraw page instead of the 3D model."""
    previous_document = FreeCAD.ActiveDocument
    doc, active_view = _gui_document(doc_name)
    if type(width) is not int or type(height) is not int or not 64 <= width <= 2048 or not 64 <= height <= 2048:
        _fail("invalid_arguments", "Image dimensions must be integer pixels in 64..2048", doc_name)
    methods = {"isometric": "viewIsometric", "front": "viewFront", "back": "viewRear", "top": "viewTop",
               "bottom": "viewBottom", "left": "viewLeft", "right": "viewRight"}
    if view not in methods:
        _fail("invalid_arguments", "Unknown view preset", doc_name)
    if direction is not None:
        if (not isinstance(direction, list) or len(direction) != 3
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in direction)
                or not any(direction)):
            _fail("invalid_arguments", "direction must be three finite numbers, not all zero", doc_name)
    if section is not None and (not isinstance(section, dict) or section.get("axis") not in ("x", "y", "z")
                                or section.get("keep") not in (None, "below", "above")):
        _fail("invalid_arguments", "section needs axis x/y/z and optionally offset and keep below/above", doc_name)
    if page_name is not None and any(value is not None for value in (direction, objects, section, selections)):
        _fail("invalid_arguments", "page_name cannot be combined with direction, objects, section or selections", doc_name)
    if selections is not None and (objects is not None or section is not None):
        _fail("invalid_arguments", "selections cannot be highlighted in an objects/section image", doc_name)
    if any("Touched" in obj.State or "Invalid" in obj.State for obj in doc.Objects):
        _fail("geometry_not_ready", "Explicitly recompute before capturing a current image", doc_name)
    if type(perspective) is not bool or type(edges) is not bool:
        _fail("invalid_arguments", "perspective and edges must be boolean", doc_name)
    if views is not None and (not isinstance(views, list) or not 2 <= len(views) <= 4 or any(item not in methods for item in views)
                              or direction is not None):
        _fail("invalid_arguments", "views takes 2..4 presets and replaces view and direction", doc_name)
    styled = perspective or not edges or views is not None
    if styled and (selections is not None or page_name is not None):
        _fail("invalid_arguments", "perspective, edges and views cannot be combined with selections or page_name", doc_name)
    if shading is not None and (shading not in ("zebra", "curvature")
                                or any(value is not None for value in (section, page_name, selections, views))):
        _fail("invalid_arguments", "shading is zebra or curvature, without section, page_name, selections and views", doc_name)
    look = direction if direction is not None else render.DIRECTIONS[view]
    label = "custom" if direction is not None else view
    if page_name is not None:
        image, width, height, paper, warnings = render.render_page(doc.Name, page_name, width)
        return {"reference": {"document": doc.Name, "object": page_name}, "revision": _revisions.token(doc),
                "image_base64": image, "format": "png", "width": width, "height": height, "paper_mm": paper,
                "warnings": warnings}
    if views is not None:
        rows = (len(views) + 1) // 2
        shots = [render.render_copy(doc, width // 2, height // rows, render.DIRECTIONS[item], objects, section, perspective, edges)
                 for item in views]
        return {"reference": {"document": doc.Name}, "revision": _revisions.token(doc), "views": views,
                "image_base64": render.render_grid([shot[0] for shot in shots], width, height), "format": "png",
                "width": width, "height": height, "objects": objects, "warnings": shots[0][3]}
    if objects is not None or section is not None or styled or shading is not None:
        image, quaternion, report, warnings = render.render_copy(doc, width, height, look, objects, section, perspective, edges,
                                                                 shading)
        return {"reference": {"document": doc.Name}, "revision": _revisions.token(doc), "view": label,
                "image_base64": image, "format": "png", "width": width, "height": height,
                "camera_quaternion": quaternion, "objects": objects, "warnings": warnings,
                **({"section": report} if shading is None else {"shading": report})}
    if selections is not None:
        highlight_subelements(doc.Name, selections)
    selected = [(entry.DocumentName, entry.ObjectName, list(entry.SubElementNames))
                for document in FreeCAD.listDocuments()
                for entry in FreeCADGui.Selection.getSelectionEx(document)]
    previous_view = (FreeCADGui.getDocument(previous_document.Name).activeView()
                     if previous_document is not None and previous_document != doc else None)
    previous_camera = previous_view.getCameraOrientation() if previous_view is not None else None
    previous_animation = previous_view.isAnimationEnabled() if previous_view is not None else None
    animation_enabled = active_view.isAnimationEnabled()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as image_file:
        path = image_file.name
    try:
        if previous_view is not None:
            previous_view.setAnimationEnabled(False)
        FreeCAD.setActiveDocument(doc.Name)
        FreeCADGui.setActiveDocument(doc.Name)
        FreeCADGui.updateGui()
        active_view.setAnimationEnabled(False)
        if direction is None:
            getattr(active_view, methods[view])()
        else:
            active_view.setCameraOrientation(render.look_rotation(direction).Q)
        active_view.redraw()
        FreeCADGui.updateGui()
        active_view.fitAll()
        FreeCADGui.updateGui()
        for document, name, subelements in selected:
            for subelement in subelements or [""]:
                FreeCADGui.Selection.addSelection(document, name, subelement)
        active_view.redraw()
        FreeCADGui.updateGui()
        active_view.saveImage(path, width, height, "Current")
        with open(path, "rb") as image_file:
            image = base64.b64encode(image_file.read()).decode("ascii")
    finally:
        os.remove(path)
        active_view.setAnimationEnabled(animation_enabled)
        if previous_document is not None:
            FreeCAD.setActiveDocument(previous_document.Name)
            FreeCADGui.setActiveDocument(previous_document.Name)
            FreeCADGui.updateGui()
        for document, name, subelements in selected:
            for subelement in subelements or [""]:
                FreeCADGui.Selection.addSelection(document, name, subelement)
        FreeCADGui.updateGui()
        if previous_view is not None:
            previous_view.setCameraOrientation(previous_camera.Q)
            previous_view.setAnimationEnabled(previous_animation)
        if previous_document is not None:
            FreeCAD.setActiveDocument(previous_document.Name)
            FreeCADGui.setActiveDocument(previous_document.Name)
    active_document = FreeCAD.ActiveDocument
    return {"reference": {"document": doc.Name}, "revision": _revisions.token(doc), "view": label,
            "image_base64": image, "format": "png", "width": width, "height": height,
            "camera_quaternion": list(active_view.getCameraOrientation().Q),
            "active_document_before": previous_document.Name if previous_document is not None else None,
            "active_document": active_document.Name if active_document is not None else None,
            "warnings": ["Camera and optional GUI selection changed; no document recompute or Undo entry."]}