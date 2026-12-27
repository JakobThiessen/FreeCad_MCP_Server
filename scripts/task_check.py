"""Runs inside freecadcmd for scripts/task_eval.py. Environment: TASK_MODE (setup, check, selftest), TASK_ID,
TASK_DIR (working folder), TASK_OUT (JSON result), TASK_ANSWER_FILE (final answer of the assistant)."""

import json
import math
import os
import re
import sys
import traceback
from pathlib import Path

import FreeCAD
import Part

sys.path.insert(0, os.environ["TASK_SCRIPTS"])
from task_defs import TASKS  # noqa: E402


def _results(doc):
    """The finished solids: bodies and shape objects that no other shape object is built from."""
    def has_solid(obj):
        shape = getattr(obj, "Shape", None)
        return (hasattr(shape, "Solids") and not shape.isNull() and bool(shape.Solids)
                and not obj.isDerivedFrom("App::Part") and not obj.isDerivedFrom("App::Link"))

    solids = [obj for obj in doc.Objects if has_solid(obj)]
    final = []
    for obj in solids:
        parent = obj.getParentGeoFeatureGroup()
        if parent is not None and parent.isDerivedFrom("PartDesign::Body"):
            continue
        if not any(user in solids for user in obj.InList):
            final.append(obj)
    return final


def _cylinders(shapes, radius):
    """Number of distinct cylinder axes with this radius (a split hole counts once)."""
    axes = set()
    for shape in shapes:
        for face in shape.Faces:
            surface = face.Surface
            if surface.TypeId != "Part::GeomCylinder" or abs(surface.Radius - radius) > 1e-3:
                continue
            direction = surface.Axis
            if max(direction, key=abs) < 0:
                direction = -direction
            foot = surface.Center - direction * surface.Center.dot(direction)
            axes.add(tuple(round(value, 2) + 0.0 for value in (*foot, *direction)))
    return len(axes)


def _bbox(shapes):
    box = FreeCAD.BoundBox()
    for shape in shapes:
        box.add(shape.optimalBoundingBox(False))
    return sorted((box.XLength, box.YLength, box.ZLength))


def _check(check, doc, out, answer):
    kind = check[0]
    if kind == "file":
        path = out / check[1]
        return path.is_file() and path.stat().st_size > 0, f"{check[1]} {'vorhanden' if path.is_file() else 'fehlt'}"
    if kind == "answer":
        numbers = [float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", answer)]
        return any(abs(n - check[1]) <= check[1] * 0.005 for n in numbers), f"Soll {check[1]:.1f}, genannt {numbers[:8]}"
    if doc is None:
        return False, "result.FCStd fehlt"
    if kind == "type":
        count = sum(obj.isDerivedFrom(check[1]) for obj in doc.Objects)
        return count >= check[2], f"{check[1]}: {count}"
    if kind in ("link_gap", "link_angle"):
        # plates in an assembly: the normal of each link's largest face, then distance or angle between pairs
        plates = []
        for obj in doc.Objects:
            if obj.TypeId == "App::Link":
                shape = Part.getShape(obj)
                face = max(shape.Faces, key=lambda item: item.Area)
                plates.append((face.normalAt(0, 0), shape.Vertexes))
        values = []
        for index, (first, points) in enumerate(plates):
            for second, others in plates[index + 1:]:
                angle = math.degrees(first.getAngle(second))
                angle = min(angle, 180 - angle)
                if kind == "link_angle":
                    values.append(round(angle, 2))
                elif angle < 0.05:
                    a = [vertex.Point.dot(first) for vertex in points]
                    b = [vertex.Point.dot(first) for vertex in others]
                    values.append(round(max(min(b) - max(a), min(a) - max(b)), 3))
        return any(abs(value - check[1]) <= 0.05 for value in values), f"{kind}: {values}, Soll {check[1]}"
    if kind == "joint":
        found = [obj.JointType for obj in doc.Objects if "JointType" in obj.PropertiesList]
        return check[1] in found, f"Gelenke: {found}"
    final = _results(doc)
    shapes = [obj.Shape for obj in final]
    if kind == "solids":
        count = sum(len(shape.Solids) for shape in shapes)
        return count == check[1], f"Volumenkoerper: {count} ({[obj.Name for obj in final]})"
    if not shapes:
        return False, "kein Volumenkoerper"
    if kind == "volume":
        volume = sum(shape.Volume for shape in shapes)
        return abs(volume - check[1]) <= check[1] * 0.005, f"Volumen {volume:.1f}, Soll {check[1]:.1f}"
    if kind == "bbox":
        size = _bbox(shapes)
        return all(abs(a - b) <= 0.05 for a, b in zip(size, check[1])), f"Masse {[round(v, 2) for v in size]}, Soll {check[1]}"
    if kind == "cylinders":
        count = _cylinders(shapes, check[1])
        return count == check[2], f"Zylinder r={check[1]}: {count}, Soll {check[2]}"
    if kind == "follows":
        _, name, prop, value, size = check
        source = doc.getObject(name) or next((obj for obj in doc.Objects if obj.Label == name), None)
        if source is None or prop not in source.PropertiesList:
            return False, f"{name}.{prop} fehlt"
        setattr(source, prop, value)
        doc.recompute()
        new = _bbox([obj.Shape for obj in _results(doc)])
        return all(abs(a - b) <= 0.05 for a, b in zip(new, size)), f"nach {prop}={value}: {[round(v, 2) for v in new]}"
    raise ValueError(kind)


def _run_checks(task, out, answer):
    path = out / "result.FCStd"
    doc = FreeCAD.openDocument(str(path)) if path.is_file() else None
    if doc is not None:
        doc.recompute()
    results = []
    for check in task["checks"]:
        try:
            ok, detail = _check(check, doc, out, answer)
        except Exception:
            ok, detail = False, traceback.format_exc()[-300:]
        results.append({"check": check[0], "ok": bool(ok), "detail": detail})
    if doc is not None:
        FreeCAD.closeDocument(doc.Name)
    return results


def _build(function, out, file_name):
    doc = FreeCAD.newDocument("Task")
    function(doc, out)
    doc.recompute()
    doc.saveAs(str(out / file_name))
    FreeCAD.closeDocument(doc.Name)


def main():
    mode, out = os.environ["TASK_MODE"], Path(os.environ["TASK_DIR"])
    if mode == "selftest":
        report = {}
        for task in TASKS:
            folder = out / task["id"]
            folder.mkdir(parents=True, exist_ok=True)
            try:
                _build(task["reference"], folder, "result.FCStd")
                answer = str(next((c[1] for c in task["checks"] if c[0] == "answer"), ""))
                report[task["id"]] = _run_checks(task, folder, answer)
            except Exception:
                report[task["id"]] = [{"check": "reference", "ok": False, "detail": traceback.format_exc()[-600:]}]
    else:
        task = next(t for t in TASKS if t["id"] == os.environ["TASK_ID"])
        if mode == "setup":
            if "setup" in task:
                _build(task["setup"], out, "start.FCStd")
            report = []
        else:
            answer_file = os.environ.get("TASK_ANSWER_FILE")
            report = _run_checks(task, out, Path(answer_file).read_text(encoding="utf-8") if answer_file else "")
    Path(os.environ["TASK_OUT"]).write_text(json.dumps(report, indent=1), encoding="utf-8")


main()
