"""Read-only model lint: structured findings for sketches, shapes and object states (CI plan C6).

Nothing here modifies the document. The only side effect is the sketch solver run that
``sketcher_ops.get_sketch_info`` also performs; it restores the untouched state.
"""

import math

import FreeCAD  # noqa: F401  (imported for its side effects / availability check)

from freecad_ai_bridge.contracts import BridgeError, exact_bounds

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


COMPARE_DEFAULT_LIMIT = 200
_MAX_FILE_BYTES = 512 * 1024 * 1024
_MAX_XML_BYTES = 64 * 1024 * 1024
_MAX_SHAPE_BYTES = 256 * 1024 * 1024
_MAX_TOTAL_SHAPE_BYTES = 1024 * 1024 * 1024
_MAX_COMPARED_OBJECTS = 5000


def _fcstd_path(path, doc_name):
    from pathlib import Path

    if not isinstance(path, str) or not path.strip():
        raise BridgeError("invalid_arguments", "An absolute .FCStd path is required")
    target = Path(path)
    if not target.is_absolute() or target.suffix.lower() != ".fcstd":
        raise BridgeError("invalid_arguments", "path must be an absolute path to a .FCStd file")
    if not target.is_file() or not 0 < target.stat().st_size <= _MAX_FILE_BYTES:
        raise BridgeError("invalid_arguments", "path must name an existing nonempty regular file of at most 512 MiB",
                          [{"document": doc_name}])
    return target.resolve()


def _shape_metrics(shape):
    """Comparable, order-independent facts of one shape; None for a missing or null shape."""
    if shape is None or shape.isNull():
        return None
    try:
        box = shape.optimalBoundingBox(False, False)  # exact geometry; BoundBox would follow any cached tessellation
    except (AttributeError, TypeError, RuntimeError):
        box = shape.BoundBox
    metrics = {"shape_type": shape.ShapeType,
               "volume": float(shape.Volume) if shape.Solids else 0.0,
               "area": float(shape.Area),
               "bounding_box": [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax] if box.isValid() else None,
               "center_of_mass": None,
               "num_solids": len(shape.Solids), "num_faces": len(shape.Faces), "num_edges": len(shape.Edges)}
    if shape.Solids:
        try:  # volume-weighted over the solids (Part.Shape itself has no CenterOfMass)
            weights = [(solid.Volume, solid.CenterOfMass) for solid in shape.Solids]
            total = sum(weight for weight, _ in weights)
            if total:
                metrics["center_of_mass"] = [sum(weight * center[axis] for weight, center in weights) / total
                                             for axis in range(3)]
        except Exception:  # noqa: BLE001  (degenerate solids have no center of mass; the volume comparison still reports them)
            pass
    return metrics


def _stored_state(target):
    """Read object types and shape metrics straight from the FCStd archive without opening a document."""
    import io
    import xml.etree.ElementTree as ET
    import zipfile

    import Part

    try:
        archive = zipfile.ZipFile(target)
    except (zipfile.BadZipFile, OSError) as error:
        raise BridgeError("invalid_arguments", f"Not a readable FCStd archive: {error}") from error
    with archive:
        try:
            info = archive.getinfo("Document.xml")
        except KeyError as error:
            raise BridgeError("invalid_arguments", "The archive has no Document.xml") from error
        if info.file_size > _MAX_XML_BYTES:
            raise BridgeError("invalid_arguments", "Document.xml exceeds 64 MiB")
        try:
            root = ET.fromstring(archive.read(info))
        except ET.ParseError as error:
            raise BridgeError("invalid_arguments", f"Malformed Document.xml: {error}") from error
        types = {item.get("name"): item.get("type") for item in root.findall("./Objects/Object")}
        if len(types) > _MAX_COMPARED_OBJECTS:
            raise BridgeError("invalid_arguments", f"The file has more than {_MAX_COMPARED_OBJECTS} objects")
        members = {entry.filename: entry for entry in archive.infolist()}
        stored, total = {}, 0
        for item in root.findall("./ObjectData/Object"):
            name = item.get("name")
            if name not in types:
                continue
            record = {"type": types[name], "has_shape_property": False, "metrics": None, "problem": None}
            stored[name] = record
            for prop in item.findall("./Properties/Property"):
                if prop.get("name") != "Shape":
                    continue
                record["has_shape_property"] = True
                part = prop.find("./Part")
                file_name = part.get("file") if part is not None else None
                if not file_name:
                    break  # a null shape was stored
                entry = members.get(file_name)
                if entry is None or entry.file_size > _MAX_SHAPE_BYTES:
                    record["problem"] = "stored_shape_unreadable"
                    break
                total += entry.file_size
                if total > _MAX_TOTAL_SHAPE_BYTES:
                    raise BridgeError("invalid_arguments", "The stored shapes exceed 1 GiB in total")
                try:
                    shape = Part.Shape()
                    shape.importBrep(io.BytesIO(archive.read(entry)))
                    record["metrics"] = _shape_metrics(shape)
                except Exception as error:  # noqa: BLE001  (a damaged BRep must not abort the whole comparison)
                    record["problem"] = f"stored_shape_unreadable: {error}"
                break
    for name, type_id in types.items():
        stored.setdefault(name, {"type": type_id, "has_shape_property": False, "metrics": None, "problem": None})
    return stored


def _different(first, second, relative, absolute):
    return abs(first - second) > max(absolute, relative * max(abs(first), abs(second)))


def _compare_metrics(stored, current, relative, length_tolerance, density):
    """List of (kind, stored, current, delta, tolerance) differences between two metric dicts."""
    found = []

    def scalar(kind, first, second, tolerance, absolute):
        if _different(first, second, tolerance, absolute):
            found.append({"kind": kind, "stored": first, "current": second, "delta": second - first,
                          "tolerance": {"relative": tolerance, "absolute": absolute}})

    if stored["shape_type"] != current["shape_type"]:
        found.append({"kind": "shape_type", "stored": stored["shape_type"], "current": current["shape_type"]})
    scalar("volume", stored["volume"], current["volume"], relative, 1e-9)
    scalar("area", stored["area"], current["area"], relative, 1e-9)
    if density is not None:
        scalar("mass_kg", stored["volume"] * density * 1e-9, current["volume"] * density * 1e-9, relative, 1e-15)
    for kind in ("num_solids", "num_faces", "num_edges"):
        if stored[kind] != current[kind]:
            found.append({"kind": kind, "stored": stored[kind], "current": current[kind],
                          "delta": current[kind] - stored[kind], "tolerance": {"absolute": 0}})
    for kind, key in (("bounding_box", "bounding_box"), ("center_of_mass", "center_of_mass")):
        first, second = stored[key], current[key]
        if first is None or second is None:
            if first != second:
                found.append({"kind": kind, "stored": first, "current": second})
            continue
        deltas = [b - a for a, b in zip(first, second)]
        if any(abs(delta) > length_tolerance for delta in deltas):
            found.append({"kind": kind, "stored": first, "current": second, "delta": deltas,
                          "tolerance": {"absolute_mm": length_tolerance}})
    return found


def compare_document_state(doc_name: str, path: str, object_names: list = None, relative_tolerance: float = 1e-6,
                           length_tolerance_mm: float = 1e-4, density_kg_m3: float = None,
                           limit: int = COMPARE_DEFAULT_LIMIT) -> dict:
    """Compare the shapes stored in a .FCStd file with the current state of an open document (read-only).

    The file is read as an archive and never opened as a document. The open document is not recomputed;
    touched objects are reported because their shapes may be stale.
    """
    from freecad_ai_bridge.document_ops import _document, _object

    document = _document(doc_name)
    target = _fcstd_path(path, doc_name)
    for label, value, upper in (("relative_tolerance", relative_tolerance, 1.0), ("length_tolerance_mm", length_tolerance_mm, 1e6)):
        if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                or not 0 <= value <= upper):
            raise BridgeError("invalid_arguments", f"{label} must be a finite number from 0 to {upper:g}")
    if density_kg_m3 is not None and (isinstance(density_kg_m3, bool) or not isinstance(density_kg_m3, (int, float))
                                      or not 0 < density_kg_m3 <= 30000):
        raise BridgeError("invalid_arguments", "density_kg_m3 must be a number in (0, 30000] or null")
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise BridgeError("invalid_arguments", f"limit must be an integer from 1 to {MAX_LIMIT}")
    wanted = None
    if object_names is not None:
        if (not isinstance(object_names, list) or not object_names or len(object_names) > 500
                or any(not isinstance(name, str) for name in object_names)):
            raise BridgeError("invalid_arguments", "object_names must be a non-empty list of at most 500 object Names")
        wanted = list(dict.fromkeys(object_names))
        for name in wanted:
            if document.getObject(name) is None:
                _object(doc_name, name)  # raises the standard object_not_found error

    stored = _stored_state(target)
    current = {obj.Name: obj for obj in document.Objects}
    names = wanted if wanted is not None else sorted(set(stored) | set(current))

    entries, differences = [], []
    counts = {"compared": 0, "equal": 0, "different": 0, "only_in_file": 0, "only_in_document": 0, "not_comparable": 0}
    touched = []
    for name in names:
        before, obj = stored.get(name), current.get(name)
        entry = {"object": name}
        found = []
        if before is None and obj is None:
            continue
        if before is None:
            if "Shape" not in obj.PropertiesList and wanted is None:
                continue
            entry["status"] = "only_in_document"
            entry["current_type"] = obj.TypeId
            counts["only_in_document"] += 1
            found.append({"kind": "object_added", "current": obj.TypeId})
        elif obj is None:
            if not before["has_shape_property"] and wanted is None:
                continue
            entry["status"] = "only_in_file"
            entry["stored_type"] = before["type"]
            counts["only_in_file"] += 1
            found.append({"kind": "object_missing", "stored": before["type"]})
        else:
            if "Touched" in obj.State:
                touched.append(name)
            if before["type"] != obj.TypeId:
                found.append({"kind": "type", "stored": before["type"], "current": obj.TypeId})
            has_shape = "Shape" in obj.PropertiesList
            if not before["has_shape_property"] and not has_shape and not found:
                continue  # neither side has geometry: nothing to compare
            now = _shape_metrics(obj.Shape) if has_shape else None
            if before["problem"]:
                found.append({"kind": "stored_shape_unreadable", "detail": before["problem"]})
                entry["status"] = "not_comparable"
                counts["not_comparable"] += 1
            elif before["metrics"] is None and now is None:
                pass
            elif before["metrics"] is None or now is None:
                found.append({"kind": "shape_presence", "stored": before["metrics"] is not None, "current": now is not None})
            else:
                found.extend(_compare_metrics(before["metrics"], now, relative_tolerance, length_tolerance_mm, density_kg_m3))
            counts["compared"] += 1
            entry["stored"] = before["metrics"]
            entry["current"] = now
            if "status" not in entry:
                entry["status"] = "different" if found else "equal"
            if entry["status"] in ("equal", "different"):
                counts[entry["status"]] += 1
        entry["differences"] = found
        for item in found:
            differences.append({"object": name, **item})
        entries.append(entry)

    entries.sort(key=lambda item: (item["status"] == "equal", item["object"]))
    return {"reference": {"document": doc_name}, "file": str(target), "document_file": document.FileName or None,
            "tolerances": {"relative": relative_tolerance, "length_mm": length_tolerance_mm, "density_kg_m3": density_kg_m3},
            "summary": {**counts, "differences": len(differences)},
            "matches": not differences, "touched_objects": touched,
            "differences": differences[:limit], "objects": entries[:limit],
            "truncated": len(differences) > limit or len(entries) > limit}


MAX_PLAUSIBILITY_PARTS = 60
CONTACT_TOLERANCE = 0.01  # mm
OVERLAP_VOLUME = 1e-3  # mm^3


def _bbox_gap(first, second):
    return max(first.XMin - second.XMax, second.XMin - first.XMax, first.YMin - second.YMax, second.YMin - first.YMax,
               first.ZMin - second.ZMax, second.ZMin - first.ZMax, 0.0)


def _lint_parts(objects, findings):
    """Plausibility of the finished parts against each other: solids that interpenetrate and parts that touch nothing."""
    parts = [obj for obj in objects
             if _is_result_object(obj) and (obj.TypeId == "PartDesign::Body" or not _consumers(obj))
             and getattr(obj.ViewObject, "Visibility", True) and not obj.Shape.isNull() and obj.Shape.Solids]
    if len(parts) < 2:
        return
    if len(parts) > MAX_PLAUSIBILITY_PARTS:
        findings.add("info", "part_check_skipped", parts[0],
                     f"Overlap check skipped: {len(parts)} parts exceed {MAX_PLAUSIBILITY_PARTS}; pass object_names")
        return
    shapes = [obj.Shape for obj in parts]
    touching = [False] * len(parts)
    for i, first in enumerate(shapes):
        for j in range(i + 1, len(shapes)):
            second = shapes[j]
            if _bbox_gap(exact_bounds(first), exact_bounds(second)) > CONTACT_TOLERANCE:
                continue
            if first.distToShape(second)[0] > CONTACT_TOLERANCE:
                continue
            touching[i] = touching[j] = True
            volume = first.common(second).Volume
            if volume > OVERLAP_VOLUME:
                findings.add("warning", "solids_overlap", parts[i], f"Overlaps {parts[j].Name} by {volume:.3f} mm^3",
                             other=parts[j].Name, volume_mm3=round(volume, 6))
    for part, touches in zip(parts, touching):
        if not touches:
            findings.add("info", "part_disconnected", part, "Part touches no other part (floating or deliberately separate)")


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
        if obj.TypeId == "Surface::Filling" and not obj.Shape.isNull():
            from freecad_ai_bridge import freeform_forms

            guides = freeform_forms.filling_guide_state(obj)
            if guides is not None and not guides[1]:
                findings.add("warning", "guide_not_followed", obj, "Filling surface no longer runs through its guide curves"
                             if guides[0] is not None else "A guide reference of the filling surface is lost",
                             distance_mm=guides[0])
        if _is_result_object(obj) and (obj.TypeId == "PartDesign::Body" or not _consumers(obj)):
            _lint_shape(obj, findings)
    _lint_parts(objects, findings)
    for page in (obj for obj in objects if obj.TypeId == "TechDraw::DrawPage"):
        from freecad_ai_bridge.techdraw_ops import _lint_page

        try:
            for code, severity, obj, message in _lint_page(page):
                findings.add(severity, code, obj, message)
        except BridgeError as error:
            findings.add("warning", "drawing_problem", page, str(error))

    return {"reference": {"document": doc_name},
            "summary": {**{f"{severity}s": findings.counts[severity] for severity in SEVERITIES},
                        "objects_checked": checked},
            "clean": not any(findings.counts[severity] for severity in ("error", "warning")),
            "findings": findings.items, "truncated": findings.truncated}
