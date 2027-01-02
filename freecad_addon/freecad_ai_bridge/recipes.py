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
              "trim": ("keep", "keep_tool", "direction"),
              "tangent_filling": ("continuity",),
              "standard": ("kind", "size", "length"),
              "blend": ("continuity",),
              "weld": ("a_mm",),
              "gear": ("module", "teeth", "width", "pressure_angle", "helix_angle", "profile_shift", "backlash", "double_helical",
                       "clearance", "root_radius", "bore_diameter", "keyway", "hub_diameter", "hub_length", "rim_thickness",
                       "base_height"),
              "gear_wheel": ("teeth", "chain", "profile", "module", "width", "flanges", "outer_diameter", "clearance",
                             "bore_diameter", "keyway")}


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


def _own_shape(owner):
    """The shape in the object's own coordinates, so moving and turning the object changes nothing."""
    shape = owner.Shape.copy()
    shape.Placement = FreeCAD.Placement()
    return shape


def _edge_place(shape, edge):
    """(centre relative to the bounding box in mm, the same as fractions of the box, chord direction)."""
    box = shape.BoundBox
    offset = edge.CenterOfMass - box.Center
    fraction = [value / size if size > 1e-6 else 0.0 for value, size in zip(offset, (box.XLength, box.YLength, box.ZLength))]
    chord = edge.valueAt(edge.LastParameter) - edge.valueAt(edge.FirstParameter)
    if chord.Length > 1e-6:
        chord.normalize()
    return list(offset), fraction, list(chord)


def blend_mark(owner, edge_name, face_name):
    """What identifies the edge and face of a blend source again: position and direction in the object's own frame."""
    shape = _own_shape(owner)
    edge, face = shape.Edges[int(edge_name[4:]) - 1], shape.Faces[int(face_name[4:]) - 1]
    found = face_mark(owner, face)
    center, fraction, chord = _edge_place(shape, edge)
    return {"obj_name": owner.Name,
            "edge": {"type": type(edge.Curve).__name__, "center": center, "fraction": fraction, "chord": chord,
                     "length": edge.Length, "at": list(owner.Shape.Edges[int(edge_name[4:]) - 1].CenterOfMass)},
            "face": {"type": found["type"], "direction": found["direction"],
                     "center": list(face.CenterOfMass - shape.BoundBox.Center)}}


def _blend_sources(doc, marks, warnings):
    sources, used = [], set()
    for mark in marks:
        owner = doc.getObject(mark["obj_name"])
        if owner is None:
            raise BridgeError("object_not_found", f"The source '{mark['obj_name']}' no longer exists", [{"document": doc.Name}])
        wanted = mark["edge"]
        # recipes of 2.9.0 and older stored global coordinates and no direction
        own = "fraction" in wanted
        shape = _own_shape(owner) if own else owner.Shape
        matches = []
        for index, edge in enumerate(shape.Edges, 1):
            if type(edge.Curve).__name__ != wanted["type"] or (owner.Name, index) in used:
                continue
            center, fraction, chord = _edge_place(shape, edge)
            offset = FreeCAD.Vector(*center).distanceToPoint(FreeCAD.Vector(*wanted["center"]))
            length = abs(edge.Length - wanted["length"])
            if own:
                turned = 1 - abs(FreeCAD.Vector(*chord).dot(FreeCAD.Vector(*wanted["chord"]))) \
                    if FreeCAD.Vector(*wanted["chord"]).Length > 0.5 else 0.0
                key = (round(turned, 3), round(FreeCAD.Vector(*fraction).distanceToPoint(
                    FreeCAD.Vector(*wanted["fraction"])), 3), offset + length)
            else:
                key = (offset + length,)
            matches.append((key, index, edge))
        faces = []
        if matches:
            _key, number, chosen = min(matches, key=lambda item: item[:2])
            direction = FreeCAD.Vector(*mark["face"]["direction"])
            for position, face in enumerate(shape.Faces, 1):
                found = face_mark(owner, face)
                if (found["type"] == mark["face"]["type"] and FreeCAD.Vector(*found["direction"]).dot(direction) > 0.9
                        and any(chosen.isSame(other) for other in face.Edges)):
                    offset = (face.CenterOfMass - shape.BoundBox.Center).distanceToPoint(FreeCAD.Vector(*mark["face"]["center"]))
                    faces.append((offset, position))
        if not faces:
            raise BridgeError("selection_empty", f"An edge of '{owner.Name}' used here is not there any more; create the "
                              "surface again", [{"document": doc.Name, "object": owner.Name}])
        moved = owner.Shape.Edges[number - 1].CenterOfMass.distanceToPoint(FreeCAD.Vector(*wanted["at"]))
        if moved > 1e-6:
            warnings.append(f"An edge of '{owner.Name}' moved {moved:.3g} mm; the surface follows it.")
        used.add((owner.Name, number))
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
    if kind.startswith("mech:"):
        from freecad_ai_bridge.mech_support import builder

        return builder(kind)(**arguments, name="Regenerated", doc_name=doc.Name)
    if kind == "frame":
        from freecad_ai_bridge.frame_ops import create_frame

        return create_frame(**arguments, name="Regenerated", doc_name=doc.Name)
    if kind in ("gear", "gear_wheel"):
        from freecad_ai_bridge import gear_ops

        build = gear_ops.create_gear if kind == "gear" else gear_ops.create_wheel
        return build(**arguments, name="Regenerated", doc_name=doc.Name)
    from freecad_ai_bridge.part_ops import create_surface, make_shapestring

    if kind == "standard":
        from freecad_ai_bridge.standard_ops import create_standard_part

        return create_standard_part(**arguments, name="Regenerated", doc_name=doc.Name)
    if kind == "tangent_filling":
        return create_surface("filling", tangent=True, **arguments, name="Regenerated", doc_name=doc.Name)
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
        raise BridgeError("precondition_failed", "Only frames, lettering on faces, trimmed, blend, tangent filling, point and fitted "
                          "surfaces, splines, standard parts, gears, machine elements and weld bodies made by this server can be regenerated", reference)
    data = json.loads(obj.MCPRecipe)
    kind, arguments = data["kind"], dict(data["arguments"])
    from freecad_ai_bridge import surface_tools

    if kind in surface_tools.FREEFORM_KINDS:
        doc.recompute()
        return {**surface_tools.edit(doc, obj, data, changes), "reference": {"document": doc.Name, "object": obj.Name}}
    if changes is not None:
        allowed = data["changeable"] if kind.startswith("mech:") else CHANGEABLE[kind]
        unknown = sorted(set(changes) - set(allowed)) if isinstance(changes, dict) else ["?"]
        if unknown:
            raise BridgeError("invalid_arguments", f"changes of a {kind.split('.')[-1]} may set {', '.join(allowed)}; "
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
    if kind == "tangent_filling":
        grouped = {}
        for source in _blend_sources(doc, data["edges"], warnings):
            entry = grouped.setdefault(source["obj_name"], {"obj_name": source["obj_name"], "edges": [], "faces": []})
            entry["edges"] += source["edges"]
            entry["faces"] += source["faces"]
        built["sources"] = list(grouped.values())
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
    gear_data = temporary.MCPGear if kind in ("gear", "gear_wheel") else None
    if kind in ("blend", "tangent_filling"):   # what the new shape was built from, for the next time
        extra = {"edges": [blend_mark(doc.getObject(source["obj_name"]), edge, face)
                           for source in built["sources"] for edge, face in zip(source["edges"], source["faces"])]}
    mech_data = json.loads(temporary.MCPData) if kind.startswith("mech:") else None
    if kind.startswith("mech:"):
        extra = {"changeable": data["changeable"]}
    for name in [item.Name for item in doc.Objects if item.Name not in before]:
        doc.removeObject(name)
    obj.Shape = shape
    if designation is not None:
        obj.Designation = designation
        if obj.Label == old_designation:
            obj.Label = designation
    if gear_data is not None:
        if obj.Label == json.loads(obj.MCPGear).get("auto_label"):
            obj.Label = json.loads(gear_data)["auto_label"]
        obj.MCPGear = gear_data
    if mech_data is not None:
        stored = json.loads(obj.MCPData)
        if obj.Label == stored.get("auto_label"):
            obj.Label = mech_data.get("auto_label", obj.Label)
        if "mounted" in stored:   # what sits on a shaft stays listed
            mech_data["mounted"] = stored["mounted"]
        obj.MCPData = json.dumps(mech_data)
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
