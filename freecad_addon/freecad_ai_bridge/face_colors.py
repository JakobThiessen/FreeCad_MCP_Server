"""Keep per-face colours across modelling operations (GUI only).

FreeCAD numbers the faces of a new or changed shape afresh and gives a new feature one default colour. Faces are therefore
mapped by geometry: a face takes the colour of the old face on whose surface area it lies. Only objects that depend on a
multi-coloured object (or replace it) are touched, and nothing here may fail the operation itself.
"""

from collections import Counter

import FreeCAD

_MAX_FACES = 5000
_TOLERANCE = 1e-5


def _view_colors(obj):
    view = obj.ViewObject
    # PropertiesList: a link would answer for (and write to) its source; a Body would copy one list to all its features
    if view is None or obj.TypeId == "PartDesign::Body" or "ShapeAppearance" not in view.PropertiesList:
        return None
    colors = getattr(view, "DiffuseColor", None)  # sketches and datums have the material list only
    return None if colors is None else [tuple(color) for color in colors]


def _multi(colors):
    return colors is not None and len({tuple(round(c, 3) for c in color) for color in colors}) > 1


def _shape(obj):
    shape = getattr(obj, "Shape", None)
    return shape if shape is not None and hasattr(shape, "isNull") and not shape.isNull() else None


def _state(shape):
    return (shape.hashCode(), tuple(shape.Placement.toMatrix().A))


def report(obj):
    """{"face_colors": [{"color", "faces"}]} for an object with faces of different colours, else {}."""
    shape = _shape(obj)
    colors = _view_colors(obj) if shape is not None else None
    if not _multi(colors) or len(colors) != len(shape.Faces):
        return {}
    groups = {}
    for number, color in enumerate(colors, 1):
        groups.setdefault(tuple(round(channel, 4) for channel in color[:3]), []).append(f"Face{number}")
    return {"face_colors": [{"color": list(color), "faces": faces} for color, faces in groups.items()]}


def snapshot(doc):
    """State before a change, or None when no object of the document has faces of different colours."""
    if doc is None or not getattr(FreeCAD, "GuiUp", False):
        return None
    try:
        colored = {}
        for obj in doc.Objects:
            shape = _shape(obj)
            colors = _view_colors(obj) if shape is not None else None
            if colors:
                colored[obj.Name] = (shape, colors, obj.ViewObject.Visibility)
        if not any(_multi(colors) and len(colors) == len(shape.Faces) for shape, colors, _ in colored.values()):
            return None
        states = {obj.Name: _state(_shape(obj)) for obj in doc.Objects if _shape(obj) is not None}
        return colored, states
    except Exception as error:
        FreeCAD.Console.PrintWarning(f"AI Bridge: face colours not recorded ({error}).\n")
        return None


def _samples(face):
    """Up to three points on the face, away from its boundary (centres of the largest triangles)."""
    points, triangles = face.tessellate(max(face.BoundBox.DiagonalLength / 50.0, 0.01))
    sized = sorted(triangles, reverse=True,
                   key=lambda t: (points[t[1]] - points[t[0]]).cross(points[t[2]] - points[t[0]]).Length)
    result = []
    for triangle in sized[:3]:
        centre = (points[triangle[0]] + points[triangle[1]] + points[triangle[2]]) * (1.0 / 3.0)
        result.append(face.valueAt(*face.Surface.parameter(centre)))
    return result


def _lies_on(point, normal, source):
    import Part

    face, box = source
    if not (box.XMin - _TOLERANCE <= point.x <= box.XMax + _TOLERANCE
            and box.YMin - _TOLERANCE <= point.y <= box.YMax + _TOLERANCE
            and box.ZMin - _TOLERANCE <= point.z <= box.ZMax + _TOLERANCE):
        return False
    if face.distToShape(Part.Vertex(point))[0] > _TOLERANCE:
        return False
    return abs(face.normalAt(*face.Surface.parameter(point)).dot(normal)) > 0.999


def _match(face, sources):
    """Colour of the first source face that contains a point of ``face``, else None."""
    for point in _samples(face):
        normal = face.normalAt(*face.Surface.parameter(point))
        for group in sources:
            for source, box, color in group:
                if face.Surface.TypeId == source.Surface.TypeId and _lies_on(point, normal, (source, box)):
                    return color
    return None


def _faces(shape, colors):
    base = Counter(colors).most_common(1)[0][0]
    faces = shape.Faces
    if len(colors) != len(faces):
        colors = [base] * len(faces)
    return [(face, face.BoundBox, color) for face, color in zip(faces, colors)], base


def _local(shape):
    copy = shape.copy(False)
    copy.Placement = FreeCAD.Placement()
    return copy


def _ancestors(obj, colored):
    """Names of recorded objects this object is built from, nearest first."""
    queue, seen, found = list(obj.OutList), {obj.Name}, []
    while queue:
        item = queue.pop(0)
        if item.Name in seen or item.Document is not obj.Document:
            continue
        seen.add(item.Name)
        if item.Name in colored:
            found.append(item.Name)
        queue.extend(item.OutList)
    return found


def restore(doc, before):
    """Give changed and new objects the face colours of what they came from."""
    if before is None:
        return
    try:
        _restore(doc, *before)
    except Exception as error:
        FreeCAD.Console.PrintWarning(f"AI Bridge: face colours not kept ({error}).\n")


def _restore(doc, colored, states):
    # an input that this change hid or deleted was replaced, even without a link to it (rebuilt results)
    replaced = [name for name, (_, _, visible) in colored.items()
                if doc.getObject(name) is None or (visible and not doc.getObject(name).ViewObject.Visibility)]
    budget = _MAX_FACES
    for obj in doc.Objects:
        shape = _shape(obj)
        if shape is None or states.get(obj.Name) == _state(shape) or _view_colors(obj) is None:
            continue
        own = colored.get(obj.Name)
        if own is not None:
            old_shape, old_colors, _ = own
            if not _multi(old_colors):
                continue
            # only moved or resized (same faces in the same order): FreeCAD's numbering still fits
            if [f.Surface.TypeId for f in old_shape.Faces] == [f.Surface.TypeId for f in shape.Faces]:
                if _view_colors(obj) != old_colors:
                    obj.ViewObject.DiffuseColor = old_colors
                continue
            target, sources = _local(shape), [_faces(_local(old_shape), old_colors)]
        else:
            names = _ancestors(obj, colored)
            if not names and obj.Name not in states:
                names = replaced
            if not any(_multi(colored[name][1]) for name in names):
                continue
            target, sources = shape, [_faces(colored[name][0], colored[name][1]) for name in names]
        faces = target.Faces
        budget -= len(faces)
        if budget < 0:
            FreeCAD.Console.PrintWarning("AI Bridge: too many faces, face colours not kept.\n")
            return
        found = [_match(face, [group for group, _ in sources]) for face in faces]
        if any(color is not None for color in found):
            base = sources[0][1]
            obj.ViewObject.DiffuseColor = [base if color is None else color for color in found]
