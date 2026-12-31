"""Rebuild fixed copies (frames, lettering, trimmed and blend surfaces, standard parts, weld bodies) from their arguments.

These results are plain Part features: FreeCAD does not update them when the skeleton, the lettered part or the cut
surfaces change. Each one stores its arguments; regenerate() runs the same builder again and puts the new shape into
the existing object, so its name, label, colour and the features built on it stay.
"""

import json

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError

_PROPERTY = "MCPRecipe"
CHANGEABLE = {"frame": ("path_name", "frame"),
              "lettering": ("text", "height", "depth", "offset", "tracking", "font_file", "line_spacing", "angle",
                            "align_x", "align_y"),
              "trim": ("keep",),
              "standard": ("kind", "size", "length"),
              "blend": ("continuity",),
              "weld": ("a_mm",)}


def _placement_list(placement):
    return [*placement.Base, *placement.Rotation.Q]


def face_mark(owner, face):
    """What identifies a face again after its part was rebuilt: surface type, centre and direction."""
    u_min, u_max, v_min, v_max = face.ParameterRange
    surface = face.Surface
    direction = surface.Axis if hasattr(surface, "Radius") else face.normalAt((u_min + u_max) / 2, (v_min + v_max) / 2)
    return {"object": owner.Name, "type": type(surface).__name__, "center": list(face.CenterOfMass), "direction": list(direction)}


def record(obj, kind, arguments, face=None, extra=None):
    """Store how a fixed copy was built."""
    if _PROPERTY not in obj.PropertiesList:
        obj.addProperty("App::PropertyString", _PROPERTY, "MCP")
        obj.setEditorMode(_PROPERTY, 2)
    data = {"kind": kind, "arguments": arguments, "placement": _placement_list(obj.Placement)}
    if face is not None:
        data["face"] = face
    if extra is not None:
        data.update(extra)
    obj.MCPRecipe = json.dumps(data)


def _find_face(doc, mark):
    from freecad_ai_bridge.geometry_ops import _revisions, _shape

    owner = doc.getObject(mark["object"])
    if owner is None:
        raise BridgeError("object_not_found", f"The part '{mark['object']}' no longer exists", [{"document": doc.Name}])
    _doc, owner, shape = _shape(doc.Name, owner.Name)
    center, direction = FreeCAD.Vector(*mark["center"]), FreeCAD.Vector(*mark["direction"])
    matches = []
    for index, face in enumerate(owner.Shape.Faces, 1):
        found = face_mark(owner, face)
        if found["type"] == mark["type"] and FreeCAD.Vector(*found["direction"]).dot(direction) > 0.99:
            matches.append((face.CenterOfMass.distanceToPoint(center), index))
    if not matches:
        raise BridgeError("selection_empty", f"'{owner.Name}' has no {mark['type']} face pointing the same way any more; "
                          "create the result again", [{"document": doc.Name, "object": owner.Name}])
    distance, index = min(matches)
    return ({"document": doc.Name, "object": owner.Name, "revision": _revisions.token(doc), "subelement": f"Face{index}"},
            distance)


def blend_mark(owner, edge_name, face_name):
    """What identifies the edge and face of a blend source again. Positions are relative to the source's bounding box,
    so a moved part is matched exactly."""
    shape = owner.Shape
    origin = shape.BoundBox.Center
    edge, face = shape.Edges[int(edge_name[4:]) - 1], shape.Faces[int(face_name[4:]) - 1]
    found = face_mark(owner, face)
    return {"obj_name": owner.Name,
            "edge": {"type": type(edge.Curve).__name__, "center": list(edge.CenterOfMass - origin), "length": edge.Length,
                     "at": list(edge.CenterOfMass)},
            "face": {"type": found["type"], "direction": found["direction"], "center": list(face.CenterOfMass - origin)}}


def _blend_sources(doc, marks, warnings):
    sources = []
    for mark in marks:
        owner = doc.getObject(mark["obj_name"])
        if owner is None:
            raise BridgeError("object_not_found", f"The source '{mark['obj_name']}' no longer exists", [{"document": doc.Name}])
        shape = owner.Shape
        origin = shape.BoundBox.Center
        wanted = mark["edge"]
        matches = []
        for index, edge in enumerate(shape.Edges, 1):
            if type(edge.Curve).__name__ != wanted["type"]:
                continue
            offset = (edge.CenterOfMass - origin).distanceToPoint(FreeCAD.Vector(*wanted["center"]))
            matches.append((offset + abs(edge.Length - wanted["length"]), index, edge))
        faces = []
        if matches:
            _distance, number, chosen = min(matches, key=lambda item: item[:2])
            direction = FreeCAD.Vector(*mark["face"]["direction"])
            for position, face in enumerate(shape.Faces, 1):
                found = face_mark(owner, face)
                if (found["type"] == mark["face"]["type"] and FreeCAD.Vector(*found["direction"]).dot(direction) > 0.9
                        and any(chosen.isSame(other) for other in face.Edges)):
                    offset = (face.CenterOfMass - origin).distanceToPoint(FreeCAD.Vector(*mark["face"]["center"]))
                    faces.append((offset, position))
        if not faces:
            raise BridgeError("selection_empty", f"The blended edge of '{owner.Name}' is not there any more; create the blend "
                              "again", [{"document": doc.Name, "object": owner.Name}])
        moved = chosen.CenterOfMass.distanceToPoint(FreeCAD.Vector(*wanted["at"]))
        if moved > 1e-6:
            warnings.append(f"An edge of '{owner.Name}' moved {moved:.3g} mm; the transition follows it.")
        sources.append({"obj_name": owner.Name, "edges": [f"Edge{number}"], "faces": [f"Face{min(faces)[1]}"]})
    return sources


def _weld(doc, obj, data, arguments, warnings):
    """A weld body keeps its name; it is placed where the two faces meet now."""
    from freecad_ai_bridge import weld_ops

    throat = arguments["a_mm"]
    if isinstance(throat, bool) or not isinstance(throat, (int, float)) or not 0.5 <= throat <= 100:
        raise BridgeError("invalid_arguments", "a_mm (throat thickness) must be 0.5..100 mm")
    faces = []
    for mark in data["faces"]:
        selection, moved = _find_face(doc, mark)
        if moved > 1e-6:
            warnings.append(f"A face of '{mark['object']}' moved {moved:.3g} mm; the seam follows it.")
        faces.append((selection, weld_ops._face(doc, selection)[1]))
    paths = weld_ops._seam_edges(faces[0][1], faces[1][1])
    old = FreeCAD.Vector(*data["center"])
    path = min(paths, key=lambda item: item.CenterOfMass.distanceToPoint(old))
    solid, leg = weld_ops._bead(path, faces[0][1], faces[1][1], float(throat))
    obj.Shape = solid
    marks = [face_mark(doc.getObject(selection["object"]),
                       doc.getObject(selection["object"]).Shape.Faces[int(selection["subelement"][4:]) - 1])
             for selection, _face in faces]
    record(obj, "weld", arguments, extra={"faces": marks, "center": list(path.CenterOfMass)})
    doc.recompute()
    if any(item.TypeId == "Spreadsheet::Sheet" and item.Name.startswith("WeldList") for item in doc.Objects):
        warnings.append("The weld list spreadsheet is a snapshot and was not updated.")
    return {"name": obj.Name, "label": obj.Label, "regenerated": "weld", "a_mm": float(throat), "leg_mm": round(leg, 3),
            "length_mm": round(path.Length, 2), "volume_mm3": round(solid.Volume, 1), "warnings": warnings,
            "reference": {"document": doc.Name, "object": obj.Name}}


def _build(doc, kind, arguments):
    if kind == "frame":
        from freecad_ai_bridge.frame_ops import create_frame

        return create_frame(**arguments, name="Regenerated", doc_name=doc.Name)
    from freecad_ai_bridge.part_ops import create_surface, make_shapestring

    if kind == "standard":
        from freecad_ai_bridge.standard_ops import create_standard_part

        return create_standard_part(**arguments, name="Regenerated", doc_name=doc.Name)
    if kind in ("trim", "blend"):
        return create_surface(kind, **arguments, name="Regenerated", doc_name=doc.Name)
    return make_shapestring(**arguments, name="Regenerated", doc_name=doc.Name)


def regenerate(doc_name: str, obj_name: str, changes: dict = None) -> dict:
    """Build a recorded fixed copy again from the current sources, optionally with changed arguments."""
    from freecad_ai_bridge.part_ops import _get_doc

    doc = _get_doc(doc_name)
    obj = doc.getObject(obj_name) if isinstance(obj_name, str) else None
    if obj is None:
        raise BridgeError("object_not_found", "Object does not exist", [{"document": doc.Name}])
    reference = [{"document": doc.Name, "object": obj.Name}]
    if _PROPERTY not in obj.PropertiesList or not obj.MCPRecipe:
        raise BridgeError("precondition_failed", "Only frames, lettering on faces, trimmed, blend, point and fitted surfaces, "
                          "splines, standard parts and weld bodies made by this server can be regenerated", reference)
    data = json.loads(obj.MCPRecipe)
    kind, arguments = data["kind"], dict(data["arguments"])
    from freecad_ai_bridge import surface_tools

    if kind in surface_tools.FREEFORM_KINDS:
        doc.recompute()
        return {**surface_tools.edit(doc, obj, data, changes), "reference": {"document": doc.Name, "object": obj.Name}}
    if changes is not None:
        unknown = sorted(set(changes) - set(CHANGEABLE[kind])) if isinstance(changes, dict) else ["?"]
        if unknown:
            raise BridgeError("invalid_arguments", f"changes of a {kind} may set {', '.join(CHANGEABLE[kind])}; "
                              f"not {', '.join(unknown)}", reference)
        arguments.update(changes)
    warnings, face, extra = [], None, None
    doc.recompute()
    if kind == "weld":
        return _weld(doc, obj, data, arguments, warnings)
    built = dict(arguments)
    if kind == "blend":
        built["sources"] = _blend_sources(doc, data["edges"], warnings)
        extra = {"edges": data["edges"]}
    if kind == "lettering":
        built["face_selection"], distance = _find_face(doc, data["face"])
        if distance > 1e-6:
            warnings.append(f"The lettered face moved {distance:.3g} mm; the text follows the closest matching face.")
        from freecad_ai_bridge.face_forms import lettering_face

        face = face_mark(*lettering_face(doc, built["face_selection"]))
    before = {item.Name for item in doc.Objects}
    visible = {item.Name: item.ViewObject.Visibility for item in doc.Objects if item.ViewObject}
    result = _build(doc, kind, built)
    temporary = doc.getObject(result["name"])
    made = data["placement"]
    moved = obj.Placement.multiply(FreeCAD.Placement(FreeCAD.Vector(*made[:3]), FreeCAD.Rotation(*made[3:])).inverse())
    shape = temporary.Shape.copy()
    designation = temporary.Designation if kind == "standard" else None
    old_designation = obj.Designation if kind == "standard" else None
    if kind == "blend":   # what the new shape was built from, for the next time
        extra = {"edges": [blend_mark(doc.getObject(source["obj_name"]), source["edges"][0], source["faces"][0])
                           for source in built["sources"]]}
    for name in [item.Name for item in doc.Objects if item.Name not in before]:
        doc.removeObject(name)
    obj.Shape = shape
    if designation is not None:
        obj.Designation = designation
        if obj.Label == old_designation:
            obj.Label = designation
    record(obj, kind, arguments, face, extra)
    obj.Placement = moved.multiply(obj.Placement)   # what was moved after creation stays moved
    for name, shown in visible.items():
        item = doc.getObject(name)
        if item.ViewObject.Visibility != shown:
            item.ViewObject.Visibility = shown
    doc.recompute()
    result.pop("warnings", None)
    result.update(name=obj.Name, label=obj.Label, regenerated=kind, warnings=warnings)
    return result
