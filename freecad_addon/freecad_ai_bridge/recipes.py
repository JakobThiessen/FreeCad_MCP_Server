"""Rebuild fixed copies (frames, lettering on faces, trimmed surfaces) from the arguments they were made with.

These results are plain Part features: FreeCAD does not update them when the skeleton, the lettered part or the cut
surfaces change. Each one stores its arguments; regenerate() runs the same builder again and puts the new shape into
the existing object, so its name, label, colour and the features built on it stay.
"""

import json

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError

_PROPERTY = "MCPRecipe"
CHANGEABLE = {"frame": ("path_name", "frame"),
              "lettering": ("text", "height", "depth", "offset", "tracking", "font_file"),
              "trim": ("keep",)}


def _placement_list(placement):
    return [*placement.Base, *placement.Rotation.Q]


def face_mark(owner, face):
    """What identifies a face again after its part was rebuilt: surface type, centre and direction."""
    u_min, u_max, v_min, v_max = face.ParameterRange
    surface = face.Surface
    direction = surface.Axis if hasattr(surface, "Radius") else face.normalAt((u_min + u_max) / 2, (v_min + v_max) / 2)
    return {"object": owner.Name, "type": type(surface).__name__, "center": list(face.CenterOfMass), "direction": list(direction)}


def record(obj, kind, arguments, face=None):
    """Store how a fixed copy was built."""
    if _PROPERTY not in obj.PropertiesList:
        obj.addProperty("App::PropertyString", _PROPERTY, "MCP")
        obj.setEditorMode(_PROPERTY, 2)
    data = {"kind": kind, "arguments": arguments, "placement": _placement_list(obj.Placement)}
    if face is not None:
        data["face"] = face
    obj.MCPRecipe = json.dumps(data)


def _find_face(doc, mark):
    from freecad_ai_bridge.geometry_ops import _revisions, _shape

    owner = doc.getObject(mark["object"])
    if owner is None:
        raise BridgeError("object_not_found", f"The lettered part '{mark['object']}' no longer exists", [{"document": doc.Name}])
    _doc, owner, shape = _shape(doc.Name, owner.Name)
    center, direction = FreeCAD.Vector(*mark["center"]), FreeCAD.Vector(*mark["direction"])
    matches = []
    for index, face in enumerate(owner.Shape.Faces, 1):
        found = face_mark(owner, face)
        if found["type"] == mark["type"] and FreeCAD.Vector(*found["direction"]).dot(direction) > 0.99:
            matches.append((face.CenterOfMass.distanceToPoint(center), index))
    if not matches:
        raise BridgeError("selection_empty", f"'{owner.Name}' has no {mark['type']} face pointing the same way any more; "
                          "create the lettering again", [{"document": doc.Name, "object": owner.Name}])
    distance, index = min(matches)
    return ({"document": doc.Name, "object": owner.Name, "revision": _revisions.token(doc), "subelement": f"Face{index}"},
            distance)


def _build(doc, kind, arguments):
    if kind == "frame":
        from freecad_ai_bridge.frame_ops import create_frame

        return create_frame(**arguments, name="Regenerated", doc_name=doc.Name)
    from freecad_ai_bridge.part_ops import create_surface, make_shapestring

    if kind == "trim":
        return create_surface("trim", **arguments, name="Regenerated", doc_name=doc.Name)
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
        raise BridgeError("precondition_failed", "Only frames, lettering on faces and trimmed surfaces made by this server "
                          "(since 2.7) can be regenerated", reference)
    data = json.loads(obj.MCPRecipe)
    kind, arguments = data["kind"], dict(data["arguments"])
    if changes is not None:
        unknown = sorted(set(changes) - set(CHANGEABLE[kind])) if isinstance(changes, dict) else ["?"]
        if unknown:
            raise BridgeError("invalid_arguments", f"changes of a {kind} may set {', '.join(CHANGEABLE[kind])}; "
                              f"not {', '.join(unknown)}", reference)
        arguments.update(changes)
    warnings, face = [], None
    doc.recompute()
    built = dict(arguments)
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
    for name in [item.Name for item in doc.Objects if item.Name not in before]:
        doc.removeObject(name)
    obj.Shape = shape
    record(obj, kind, arguments, face)
    obj.Placement = moved.multiply(obj.Placement)   # what was moved after creation stays moved
    for name, shown in visible.items():
        item = doc.getObject(name)
        if item.ViewObject.Visibility != shown:
            item.ViewObject.Visibility = shown
    doc.recompute()
    result.pop("warnings", None)
    result.update(name=obj.Name, label=obj.Label, regenerated=kind, warnings=warnings)
    return result
