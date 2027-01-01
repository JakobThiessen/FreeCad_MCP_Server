"""Internal helpers of partdesign_ops; the public operations stay there."""

import math
import FreeCAD
from freecad_ai_bridge.contracts import BridgeError


MAX_PATTERN_OCCURRENCES = 100


MAX_TRANSFORM_INSTANCES = 100


_EXTRUSION_TYPES = {
    "dimension": "Length",
    "through_all": "ThroughAll",
    "up_to_first": "UpToFirst",
    "up_to_face": "UpToFace",
    "two_lengths": "Length",
}


def _get_doc(doc_name=None):
    doc = FreeCAD.getDocument(doc_name) if doc_name else FreeCAD.ActiveDocument
    if not doc:
        raise ValueError("No active document")
    return doc


def _get_object(name, doc_name=None):
    doc = _get_doc(doc_name)
    obj = doc.getObject(name)
    if not obj:
        raise ValueError(f"Object '{name}' not found")
    return obj


def _circular_boundary_edge(owner, face_name):
    shape = owner.Shape
    face = shape.getElement(face_name)
    for index, edge in enumerate(shape.Edges, 1):
        if type(edge.Curve).__name__ == "Circle" and any(edge.isSame(boundary) for boundary in face.Edges):
            return f"Edge{index}"
    raise ValueError(f"Cylindrical support {owner.Name}.{face_name} needs a circular boundary edge")


_EDIT_PARAMETERS = {
    "length": "Length", "second_length": "Length2",
    "angle": "Angle", "second_angle": "Angle2",
    "diameter": "Diameter", "depth": "Depth",
    "occurrences": "Occurrences", "radius": "Radius",
    "size": "Size", "second_size": "Size2", "value": "Value",
    "reversed": "Reversed",
    "width": "Width", "height": "Height", "radius2": "Radius2", "pitch": "Pitch", "turns": "Turns",
}


# Secondary dimensions belong to one feature family even when other types expose a same-named property.
_EDIT_SECOND_OWNERS = {
    "second_length": {"PartDesign::Pad", "PartDesign::Pocket"},
    "second_angle": {"PartDesign::Revolution", "PartDesign::Groove"},
    "second_size": {"PartDesign::Chamfer"},
}


# =============================================================================
# Helix, primitives and modelled external threads
# =============================================================================


# ISO 261 coarse pitches in mm by nominal diameter.
_ISO_COARSE = {1.6: 0.35, 2: 0.4, 2.5: 0.45, 3: 0.5, 3.5: 0.6, 4: 0.7, 5: 0.8, 6: 1.0, 7: 1.0, 8: 1.25, 10: 1.5, 12: 1.75,
               14: 2.0, 16: 2.0, 18: 2.5, 20: 2.5, 22: 2.5, 24: 3.0, 27: 3.0, 30: 3.5, 33: 3.5, 36: 4.0, 39: 4.0, 42: 4.5,
               45: 4.5, 48: 5.0, 52: 5.0, 56: 5.5, 60: 5.5, 64: 6.0}


_MAX_HELIX_TURNS = 200


_PRIMITIVES = {
    "box": ("Box", {"length": "Length", "width": "Width", "height": "Height"}),
    "cylinder": ("Cylinder", {"radius": "Radius", "height": "Height"}),
    "sphere": ("Sphere", {"radius": "Radius"}),
    "cone": ("Cone", {"radius": "Radius1", "radius2": "Radius2", "height": "Height"}),
    "torus": ("Torus", {"radius": "Radius1", "radius2": "Radius2"}),
    "prism": ("Prism", {"sides": "Polygon", "radius": "Circumradius", "height": "Height"}),
}


def _thread_dimensions(thread_size, thread_pitch):
    import re

    match = re.fullmatch(r"\s*[Mm]\s*(\d+(?:\.\d+)?)\s*(?:[xX]\s*(\d+(?:\.\d+)?))?\s*", str(thread_size))
    if not match:
        raise ValueError("thread_size must be a metric ISO size such as M8 or M8x1.0")
    diameter = float(match.group(1))
    stated = float(match.group(2)) if match.group(2) else None
    if stated is not None and thread_pitch is not None and abs(stated - thread_pitch) > 1e-9:
        raise ValueError("thread_pitch contradicts the pitch in thread_size")
    pitch = thread_pitch if thread_pitch is not None else stated
    if pitch is None:
        pitch = _ISO_COARSE.get(diameter)
        if pitch is None:
            raise ValueError(f"No coarse pitch known for M{diameter:g}; give thread_pitch")
    if not (_finite(pitch) and 0 < pitch < diameter / 2):
        raise ValueError("thread pitch must be positive and smaller than half the diameter")
    return diameter, float(pitch)


# =============================================================================
# Helpers
# =============================================================================


def _validate_extrusion(end_condition, length, symmetric, second_length,
                        target_selection, allow_through_all):
    condition = str(end_condition).lower()
    allowed = set(_EXTRUSION_TYPES)
    if not allow_through_all:
        allowed.remove("through_all")
    if condition not in allowed:
        raise ValueError(f"Unknown end condition '{end_condition}'; expected {', '.join(sorted(allowed))}")
    if length <= 0:
        raise ValueError("Extrusion length must be positive")
    if condition == "two_lengths" and (second_length is None or second_length <= 0):
        raise ValueError("two_lengths requires a positive second_length")
    if condition != "two_lengths" and second_length is not None:
        raise ValueError("second_length is only valid for two_lengths")
    if condition == "up_to_face" and target_selection is None:
        raise ValueError("up_to_face requires target_selection")
    if condition != "up_to_face" and target_selection is not None:
        raise ValueError("target_selection is only valid for up_to_face")
    if symmetric and condition in {"up_to_first", "up_to_face", "two_lengths"}:
        raise ValueError(f"symmetric is not supported with {condition}")
    return condition


def _validate_rotation(angle, symmetric, second_angle):
    if not 0 < angle <= 360:
        raise ValueError("Rotation angle must be in (0, 360]")
    if second_angle is not None and not 0 < second_angle <= 360:
        raise ValueError("Second rotation angle must be in (0, 360]")
    if symmetric and second_angle is not None:
        raise ValueError("symmetric and second_angle are mutually exclusive")
    if second_angle is not None and angle + second_angle > 360:
        raise ValueError("angle + second_angle must not exceed 360")


# Kind of a bound dimension: accepted unit besides a plain number, range check and its wording.
_DIMENSIONS = {
    "length": ("mm", lambda value: value > 0, "larger than 0"),
    "angle": ("deg", lambda value: 0 < value <= 360, "in (0, 360]"),
    "draft": ("deg", lambda value: value != 0 and abs(value) < 90, "nonzero with |angle| < 90"),
    "countersink": ("deg", lambda value: 0 < value < 180, "in (0, 180)"),
    "count": (None, lambda value: 2 <= value <= MAX_PATTERN_OCCURRENCES, f"a whole number 2..{MAX_PATTERN_OCCURRENCES}"),
}


def _evaluate(anchor, label, spec, unit):
    """(number, expression text, carries a unit) of an {"expression": text} evaluated on the object ``anchor``."""
    from freecad_ai_bridge.document_ops import _expression

    if set(spec) != {"expression"}:
        raise BridgeError("invalid_arguments", f'{label} must be a number or {{"expression": text}}')
    text = _expression(spec["expression"])
    try:
        result = anchor.evalExpression(text)
        number = float(getattr(result, "Value", result))
    except Exception as error:
        hint = (". A VarSet or variable name that is also a unit or constant (N, T, W, A, mm, pi, ...) cannot be used in "
                "expressions; rename it") if "parse" in str(error) else ""
        raise BridgeError("invalid_expression", f"{label}: {error}{hint}") from error
    if not math.isfinite(number):
        raise BridgeError("invalid_expression", f"{label}: expression result is not a finite number")
    found = getattr(result, "Unit", None)
    carries = found is not None and found != FreeCAD.Units.Quantity(1).Unit
    if carries and (unit is None or found != FreeCAD.Units.Quantity(f"1 {unit}").Unit):
        wanted = {"mm": "a length", "deg": "an angle", None: "a plain number"}[unit]
        raise BridgeError("invalid_expression", f"{label}: result {result} is not {wanted}")
    return number, text, carries


def _dimension(anchor, label, spec, kind="length"):
    """(number, expression) of a dimension given as a number (returned unchanged, expression None) or {"expression": text}.

    An expression is checked against the same range as a number, before anything is created.
    """
    if not isinstance(spec, dict):
        return spec, None
    unit, valid, wording = _DIMENSIONS[kind]
    number, text, _carries = _evaluate(anchor, label, spec, unit)
    if kind == "count":
        if abs(number - round(number)) > 1e-9:
            raise BridgeError("invalid_arguments", f"{label} must be {wording}, got {number:g}")
        number = int(round(number))
    if not valid(number):
        raise BridgeError("invalid_arguments", f"{label} must be {wording}, got {number:g}")
    return number, text


def _unused(label, spec, reason):
    """A number that the chosen mode ignores stays ignored; a binding that would never act is refused."""
    if isinstance(spec, dict):
        raise BridgeError("invalid_arguments", f"{label} cannot be bound to an expression: {reason}")


def _extrusion_lengths(sketch, condition, length, second_length):
    if condition not in {"dimension", "two_lengths"}:
        _unused("length", length, f"the end condition {condition} does not use it")
    return {"Length": _dimension(sketch, "length", length), "Length2": _dimension(sketch, "second_length", second_length)}


def _bind(feature, dimensions):
    """Bind {property: (number, expression)} of a feature; entries without an expression are left alone."""
    bound = {name: item for name, item in dimensions.items() if item[1] is not None}
    if not bound:
        return
    try:
        for name, (_number, text) in bound.items():
            feature.setExpression(name, text)
    except Exception as error:
        raise BridgeError("invalid_expression", f"Expression cannot be bound to {feature.Name}: {error}") from error
    feature.Document.recompute()
    for name, (number, text) in bound.items():
        value = getattr(feature, name)
        if abs(float(getattr(value, "Value", value)) - number) > 1e-6 * max(1.0, abs(number)):
            raise BridgeError("invalid_expression", f"'{text}' does not give {feature.Name}.{name} the value {number:g}")


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _positive_or_none(value):
    return float(value) if _finite(value) and value > 0 else None


def _positive(label, value):
    if _positive_or_none(value) is None:
        raise ValueError(f"{label} must be a positive finite number")
    return float(value)


def _valid_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 2


def _check_occurrence_limit(occurrences):
    if occurrences > MAX_PATTERN_OCCURRENCES:
        raise ValueError(f"occurrences must not exceed {MAX_PATTERN_OCCURRENCES} (got {occurrences})")


def _prepare_transform_steps(first, steps, doc):
    """Validate and resolve every MultiTransform step before any document mutation."""
    allowed = {"linear": {"direction", "direction_name", "length", "occurrences"},
               "polar": {"axis", "axis_name", "angle", "occurrences"},
               "mirrored": {"plane", "plane_name"}}
    if len(steps) > 16:
        raise ValueError("A MultiTransform chain accepts at most 16 transformations")
    prepared = []
    instances = 1
    for raw in steps:
        step = {key: value for key, value in raw.items() if value is not None} if isinstance(raw, dict) else None
        if step is None or step.get("type") not in allowed:
            raise ValueError("Each transformation requires type linear, polar, or mirrored")
        kind = step["type"]
        extra = sorted(set(step) - allowed[kind] - {"type"})
        if extra:
            raise ValueError(f"A {kind} transformation does not accept {', '.join(extra)}")
        prepared_step = {"type": kind}
        if kind == "linear":
            if not _positive_or_none(step.get("length")) or not _valid_count(step.get("occurrences")):
                raise ValueError("Linear transformation requires positive length and occurrences >= 2")
            if "direction" in step and "direction_name" in step:
                raise ValueError("Linear transformation takes either direction or direction_name")
            prepared_step.update(length=float(step["length"]), occurrences=step["occurrences"],
                                 reference=_pattern_reference(first, step.get("direction", "X"), step.get("direction_name"),
                                                              ("X", "Y", "Z"), "Axis", doc))
        elif kind == "polar":
            if not (_finite(step.get("angle")) and 0 < step["angle"] <= 360) or not _valid_count(step.get("occurrences")):
                raise ValueError("Polar transformation requires angle in (0, 360] and occurrences >= 2")
            if "axis" in step and "axis_name" in step:
                raise ValueError("Polar transformation takes either axis or axis_name")
            prepared_step.update(angle=float(step["angle"]), occurrences=step["occurrences"],
                                 reference=_pattern_reference(first, step.get("axis", "Z"), step.get("axis_name"),
                                                              ("X", "Y", "Z"), "Axis", doc))
        else:
            if "plane" in step and "plane_name" in step:
                raise ValueError("Mirrored transformation takes either plane or plane_name")
            prepared_step.update(reference=_pattern_reference(first, step.get("plane", "XY"), step.get("plane_name"),
                                                              ("XY", "XZ", "YZ"), "Plane", doc))
        if "occurrences" in prepared_step:
            _check_occurrence_limit(prepared_step["occurrences"])
            instances *= prepared_step["occurrences"]
        else:
            instances *= 2
        prepared.append(prepared_step)
    if instances > MAX_TRANSFORM_INSTANCES:
        raise ValueError(f"MultiTransform would create {instances} instances; the limit is {MAX_TRANSFORM_INSTANCES}")
    return prepared


def _two_sided(feature):
    if "SideType" in feature.PropertiesList:
        return feature.SideType == "Two sides"
    return str(getattr(feature, "Type", "")) in {"TwoLengths", "TwoAngles"}


def _validate_edit_parameters(feature, parameters):
    """Check edit_feature parameters against the feature's type and current mode; returns property values."""
    type_id = feature.TypeId
    values = {}
    for key, value in parameters.items():
        property_name = _edit_property(feature, key)
        owners = _EDIT_SECOND_OWNERS.get(key)
        if (property_name is None or property_name not in feature.PropertiesList
                or (owners is not None and type_id not in owners)):
            raise ValueError(f"Parameter '{key}' is not editable for {type_id}")
        if key == "reversed":
            if not isinstance(value, bool):
                raise ValueError("reversed must be boolean")
        elif key == "occurrences":
            if not _valid_count(value):
                raise ValueError("occurrences must be an integer >= 2")
            _check_occurrence_limit(value)
        elif key == "angle" and type_id == "PartDesign::Draft":
            if not _finite(value) or value == 0 or abs(value) >= 90:
                raise ValueError("Draft angle must be nonzero with |angle| < 90 degrees")
        elif key in {"angle", "second_angle"}:
            if not (_finite(value) and 0 < value <= 360):
                raise ValueError(f"Parameter '{key}' must be positive and at most 360 degrees")
        elif _positive_or_none(value) is None:
            raise ValueError(f"Parameter '{key}' must be positive")
        values[key] = value
    two_sided = _two_sided(feature)
    if "second_length" in values and not two_sided:
        raise ValueError("second_length requires an end condition with two lengths")
    if "second_angle" in values and not two_sided:
        raise ValueError("second_angle requires a two-angle rotation")
    if "second_size" in values and feature.ChamferType != "Two distances":
        raise ValueError("second_size requires a two-distances chamfer")
    if "length" in values and type_id in {"PartDesign::Pad", "PartDesign::Pocket"} and feature.Type != "Length":
        raise ValueError(f"length is not used by the end condition {feature.Type}")
    if "depth" in values and feature.DepthType != "Dimension":
        raise ValueError("depth is not used by a through-all hole")
    if type_id in {"PartDesign::Revolution", "PartDesign::Groove"} and two_sided and ("angle" in values or "second_angle" in values):
        total = values.get("angle", feature.Angle.Value) + values.get("second_angle", feature.Angle2.Value)
        if total > 360 + 1e-9:
            raise ValueError("angle + second_angle must not exceed 360")
    if type_id.endswith("Helix"):
        unused = {"height", "pitch", "turns"} - set(feature.Mode.split("-"))
        if unused & set(values) or "angle" in values:
            raise ValueError(f"This helix is defined by {feature.Mode}; other parameters are not used")
    return {_edit_property(feature, key): value for key, value in values.items()}


def _edit_property(feature, key):
    """Native property for an edit_feature key; cones and tori call their first radius Radius1, prisms Circumradius."""
    if key == "radius":
        for property_name in ("Radius", "Radius1", "Circumradius"):
            if property_name in feature.PropertiesList:
                return property_name
    return _EDIT_PARAMETERS.get(key)


def _settle_element_names(doc, base, edges):
    """Recompute the base until its internal element names no longer change.

    FreeCAD 1.1 renames edges raised from sketch vertices during the first two recomputes; a dress-up feature that stored an early
    name loses its edges at the first later change ("Invalid edge link"). FreeCAD 26.3 names are stable at once.
    """
    if int(FreeCAD.Version()[0]) > 1:
        return
    features = [obj for obj in [*base.OutListRecursive, base] if obj.isDerivedFrom("PartDesign::Feature")]

    def names():
        return [{key: str(value) for key, value in obj.Shape.ElementReverseMap.items()} for obj in features]

    before = [base.Shape.getElement(edge).CenterOfMass for edge in edges]
    known = names()
    for _ in range(5):
        for obj in features:
            obj.touch()
        doc.recompute()
        current = names()
        if current == known:
            break
        known = current
    if any((base.Shape.getElement(edge).CenterOfMass - point).Length > 1e-6 for edge, point in zip(edges, before)):
        raise ValueError(f"Edges of '{base.Name}' changed while recomputing; query the geometry again")


def _dressup_selection(doc, base, selections, kind, edge_filter=None):
    """Resolve revision-checked edge/face selections or an edge filter and require the base to be the Body Tip."""
    from freecad_ai_bridge.geometry_ops import _edges_by_filter, _selection_names

    if edge_filter is not None and selections is not None:
        raise ValueError("Provide either edges or edge_filter, not both")
    if edge_filter is None and selections is None:
        raise ValueError(f"{kind} selections are required" + (" (edges or edge_filter)" if kind == "edge" else ""))
    if isinstance(selections, list) and any(not isinstance(item, dict) for item in selections):
        raise ValueError(f"{kind} entries must be revision-checked selections from select_subelement or "
                         "list_subelements; bare names are not accepted")
    if edge_filter is None:
        names = _selection_names(doc.Name, base.Name, selections, kind)
        if len(set(names)) != len(names):
            raise ValueError(f"{kind} selections must not contain duplicates")
    body = base.getParentGeoFeatureGroup()
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError(f"Feature '{base.Name}' must belong to a PartDesign Body")
    if body.Tip != base:
        raise ValueError(f"Base '{base.Name}' must be the Tip of Body '{body.Name}' "
                         f"(current Tip: {body.Tip.Name if body.Tip else None})")
    return names if edge_filter is None else _edges_by_filter(doc.Name, base.Name, edge_filter)


def _dressup_base_volume(base):
    shape = getattr(base, "Shape", None)
    return 0.0 if shape is None or shape.isNull() else shape.Volume


def _dressup_effect(result, obj, base_volume, label):
    if abs(obj.Shape.Volume - base_volume) <= max(1e-9, 1e-9 * abs(base_volume)):
        raise ValueError(f"{label} '{obj.Name}' had no effect on the solid")
    return result


def _draft_plane(doc, base, plane_name, plane_selection, faces):
    import re

    if plane_name and plane_selection is not None:
        raise ValueError("Provide either plane_name or plane_selection, not both")
    if plane_selection is not None:
        from freecad_ai_bridge.geometry_ops import _resolve

        plane_doc, owner, _shape, kind = _resolve(plane_selection)
        if plane_doc.Name != doc.Name or kind != "face":
            raise ValueError("plane_selection must be a same-document face selection")
        element = plane_selection["subelement"]
    elif plane_name:
        object_name, separator, element = str(plane_name).partition(".")
        owner = _get_object(object_name, doc.Name)
        element = element if separator else ""
    else:
        raise ValueError("A neutral plane is required: plane_name ('Object.FaceN' or a datum plane name) "
                         "or plane_selection")
    if element:
        if not re.fullmatch(r"Face[1-9][0-9]*", element):
            raise ValueError(f"Neutral plane '{plane_name}' must name a face as Object.FaceN")
        shape_faces = owner.Shape.Faces
        if int(element[4:]) > len(shape_faces):
            raise ValueError(f"'{element}' is not a face of '{owner.Name}'")
        if getattr(shape_faces[int(element[4:]) - 1].Surface, "TypeId", "") != "Part::GeomPlane":
            raise ValueError("The neutral plane face must be planar")
        if owner == base and element in faces:
            raise ValueError("The neutral plane face must not be one of the drafted faces")
        return owner, [element]
    if owner.TypeId not in {"PartDesign::Plane", "App::Plane"}:
        raise ValueError(f"Neutral plane '{owner.Name}' must be a datum plane or a face (Object.FaceN)")
    return owner, []


def _float_or_none(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _thread_pitch(size):
    return _float_or_none(size.partition("x")[2]) if "x" in size else None


def _thread_size_match(sizes, requested, pitch):
    base, _separator, explicit = requested.partition("x")
    explicit_pitch = _float_or_none(explicit) if explicit else None
    if explicit and explicit_pitch is None:
        return None
    if explicit_pitch is not None and pitch is not None and abs(explicit_pitch - pitch) > 1e-9:
        raise ValueError(f"thread_size '{requested}' and thread_pitch {pitch:g} disagree")
    wanted = explicit_pitch if explicit_pitch is not None else pitch
    for size in sizes:
        size_base, _separator, size_pitch = size.partition("x")
        if size_base != base:
            continue
        if wanted is None:
            return size
        actual = _float_or_none(size_pitch)
        if actual is not None and abs(actual - wanted) <= 1e-9:
            return size
    return None


def _profile_sketch(name, doc_name, role="Profile"):
    sketch = _get_object(name, doc_name)
    if sketch.TypeId != "Sketcher::SketchObject":
        raise ValueError(f"{role} '{sketch.Name}' must be a Sketcher sketch")
    body = sketch.getParentGeoFeatureGroup()
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError(f"{role} sketch '{sketch.Name}' must belong to a PartDesign Body")
    return sketch, body


def _require_base_solid(body, feature_kind):
    # FreeCAD 1.1 turns Pocket/Groove/SubtractiveLoft without a base into added material.
    base = body.Tip or getattr(body, "BaseFeature", None)
    shape = getattr(base, "Shape", None)
    if shape is None or shape.isNull() or not shape.Solids:
        raise ValueError(f"{feature_kind} requires an existing solid in Body '{body.Name}'")


def _rotation_axis_reference(sketch, body, axis, axis_name, doc):
    if axis_name:
        reference = _get_object(axis_name, doc.Name)
        if reference.TypeId != "PartDesign::Line":
            raise ValueError(f"Axis '{axis_name}' is not a datum axis")
        if reference.getParentGeoFeatureGroup() != body:
            raise ValueError(f"Datum axis '{axis_name}' must belong to Body '{body.Name}'")
        return reference, [""]
    axis_map = {"V": "V_Axis", "H": "H_Axis", "N": "N_Axis"}
    normalized = str(axis).upper()
    if normalized not in axis_map:
        raise ValueError("Rotation axis must be V, H, or N, or axis_name must name a datum axis")
    return sketch, [axis_map[normalized]]


def _loft_profiles(sketch_names, solid, closed, ruled, doc_name):
    if not solid:
        raise ValueError("PartDesign lofts must be solid; use Part for shells")
    if not isinstance(sketch_names, list) or len(sketch_names) < 2:
        raise ValueError("A loft requires at least two profiles")
    if len(set(sketch_names)) != len(sketch_names):
        raise ValueError("Loft profiles must be distinct sketches")
    if closed and len(sketch_names) < 3:
        raise ValueError("A closed loft requires at least three profiles")
    if closed and ruled:
        raise ValueError("FreeCAD 1.1 produces invalid geometry for closed ruled lofts; use ruled=False")
    profiles = [_profile_sketch(sketch_name, doc_name) for sketch_name in sketch_names]
    return [sketch for sketch, _body in profiles], profiles[0][1]


_PIPE_MODES = {"standard": ["Standard"], "frenet": ["Frenet"]}


_PIPE_TRANSITIONS = {"transformed": ["Transformed"], "right": ["Right corner", "RightCorner"],
                     "round": ["Round corner", "RoundCorner"]}


def _pipe_path(profile, spine_name, path_edges, orientation, transition, doc):
    """Resolve and validate the swept path before any document mutation."""
    import math

    spine = _get_object(spine_name, doc.Name)
    if spine == profile:
        raise ValueError("The spine must differ from the profile sketch")
    if "Touched" in spine.State:
        spine.recompute()
    shape = getattr(spine, "Shape", None)
    if shape is None or shape.isNull() or not shape.Edges:
        raise ValueError(f"Spine '{spine.Name}' has no edges")
    if path_edges is None:
        names = []
    else:
        if not isinstance(path_edges, list):
            raise ValueError("path_edges must be a list of EdgeN names or edge selections")
        from freecad_ai_bridge.geometry_ops import _selection_names

        names = _selection_names(doc.Name, spine.Name, path_edges, "edge") if path_edges else []
    for edge_name in names:
        suffix = edge_name[4:] if isinstance(edge_name, str) and edge_name.startswith("Edge") else ""
        if not (suffix.isdigit() and not suffix.startswith("0") and 1 <= int(suffix) <= len(shape.Edges)):
            raise ValueError(f"path_edges entry '{edge_name}' is not an edge of '{spine.Name}'")
    if len(set(names)) != len(names):
        raise ValueError("path_edges must not contain duplicates")
    if str(orientation).lower() not in _PIPE_MODES:
        raise ValueError(f"Unsupported Mode '{orientation}'; expected {', '.join(sorted(_PIPE_MODES))}")
    if str(transition).lower() not in _PIPE_TRANSITIONS:
        raise ValueError(f"Unsupported Transition '{transition}'; expected {', '.join(sorted(_PIPE_TRANSITIONS))}")
    edges = [shape.Edges[int(edge_name[4:]) - 1] for edge_name in names] if names else list(shape.Edges)
    if str(transition).lower() == "transformed":
        # FreeCAD 1.1 silently sweeps only the first segment of a path with a non-tangent joint.
        ends = [(edge.valueAt(parameter), edge.tangentAt(parameter), index)
                for index, edge in enumerate(edges) for parameter in (edge.FirstParameter, edge.LastParameter)]
        for first in range(len(ends)):
            for second in range(first + 1, len(ends)):
                (point, tangent, owner), (other, other_tangent, other_owner) = ends[first], ends[second]
                if owner != other_owner and point.distanceToPoint(other) <= 1e-7:
                    angle = tangent.getAngle(other_tangent)
                    if 1e-6 < angle < math.pi - 1e-6:
                        raise ValueError("transition 'transformed' requires a tangent-continuous path; "
                                         "use 'right' or 'round' for paths with corners")
    return spine, names


def _configure_pipe(feature, spine, edges, orientation, transition):
    feature.Spine = (spine, edges)
    _set_enum(feature, "Mode", orientation, _PIPE_MODES)
    _set_enum(feature, "Transition", transition, _PIPE_TRANSITIONS)


def _configure_rotation_sides(feature, symmetric, second_angle):
    if "Type" in feature.PropertiesList:
        # FreeCAD 26.3 marks "TwoAngles" as obsolete ("?TwoAngles"); the two-sided mode is SideType there.
        two_angles = second_angle is not None and "TwoAngles" in feature.getEnumerationsOfProperty("Type")
        feature.Type = "TwoAngles" if two_angles else "Angle"
    # FreeCAD 26.3 keeps Midplane only as a legacy flag that is not saved; SideType is authoritative there.
    if "Midplane" in feature.PropertiesList and "SideType" not in feature.PropertiesList:
        feature.Midplane = symmetric
    if "Angle2" in feature.PropertiesList and second_angle is not None:
        feature.Angle2 = second_angle
    if "SideType" in feature.PropertiesList:
        feature.SideType = "Symmetric" if symmetric else ("Two sides" if second_angle is not None else "One side")


def _set_enum(obj, property_name, requested, aliases):
    normalized = str(requested).lower()
    if normalized not in aliases:
        raise ValueError(f"Unsupported {property_name} '{requested}'; expected {', '.join(sorted(aliases))}")
    if property_name not in obj.PropertiesList:
        if normalized != next(iter(aliases)):
            raise ValueError(f"FreeCAD runtime does not expose {property_name}")
        return
    available = obj.getEnumerationsOfProperty(property_name)
    for candidate in aliases[normalized]:
        if candidate in available:
            setattr(obj, property_name, candidate)
            return
    raise ValueError(f"FreeCAD runtime does not support {property_name} '{requested}'; available: {available}")


def _configure_extrusion(feature, condition, length, symmetric, reversed,
                         second_length, target, doc):
    feature.Length = length
    if "SideType" in feature.PropertiesList:
        feature.SideType = "Symmetric" if symmetric else ("Two sides" if condition == "two_lengths" else "One side")
    elif "Midplane" in feature.PropertiesList:
        feature.Midplane = symmetric
    if "Reversed" in feature.PropertiesList:
        feature.Reversed = reversed
    feature.Type = _EXTRUSION_TYPES[condition]
    if condition == "two_lengths":
        feature.Length2 = second_length
        if "Type2" in feature.PropertiesList:
            feature.Type2 = "Length"
    elif condition == "up_to_face":
        owner, subelement = target
        feature.UpToFace = (owner, [subelement])


def _resolve_extrusion_target(selection, doc, body):
    from freecad_ai_bridge.geometry_ops import _resolve, _feature_support

    target_doc, owner, _shape, kind = _resolve(selection)
    if target_doc.Name != doc.Name:
        raise ValueError("Target face must be in the feature document")
    if kind != "face":
        raise ValueError(f"up_to_face target must be a face, not a {kind}")
    owner, redirect = _feature_support(owner, selection["subelement"], body)
    return (owner, selection["subelement"]), redirect


def _origin_reference(feature, selection, allowed, kind):
    selection = selection.upper()
    if selection not in allowed:
        raise ValueError(f"Unknown {kind.lower()} '{selection}'; expected {', '.join(allowed)}")
    body = feature.getParentGeoFeatureGroup()
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError(f"Feature '{feature.Name}' must belong to a PartDesign Body")
    role = f"{selection}_{kind}"
    for origin_feature in body.Origin.OriginFeatures:
        if origin_feature.Role == role:
            return origin_feature
    raise ValueError(f"Body origin has no {role}")


def _pattern_originals(first, additional_names, doc):
    body = first.getParentGeoFeatureGroup()
    if body is None or body.TypeId != "PartDesign::Body":
        raise ValueError(f"Feature '{first.Name}' must belong to a PartDesign Body")
    originals = [first]
    for name in additional_names or []:
        obj = _get_object(name, doc.Name)
        if obj.getParentGeoFeatureGroup() != body:
            raise ValueError("All pattern originals must belong to the same PartDesign Body")
        if obj not in originals:
            originals.append(obj)
    return originals, body


def _pattern_reference(feature, selection, datum_name, allowed, kind, doc):
    if datum_name:
        reference = _get_object(datum_name, doc.Name)
        expected = "PartDesign::Line" if kind == "Axis" else "PartDesign::Plane"
        if reference.TypeId != expected or reference.getParentGeoFeatureGroup() != feature.getParentGeoFeatureGroup():
            raise ValueError(f"{datum_name} must be a {expected} in the same Body")
        return reference
    return _origin_reference(feature, selection, allowed, kind)


def _add_to_body(reference_obj, new_obj, doc):
    """Add new_obj to the same body as reference_obj."""
    for obj in doc.Objects:
        if obj.TypeId == "PartDesign::Body":
            if hasattr(obj, "Group") and reference_obj in obj.Group:
                previous_tip = obj.Tip
                obj.addObject(new_obj)
                if previous_tip:
                    previous_tip.Visibility = False
                return
    # If reference is itself in the model tree, try to find body through InList
    if hasattr(reference_obj, "InList"):
        for parent in reference_obj.InList:
            if parent.TypeId == "PartDesign::Body":
                previous_tip = parent.Tip
                parent.addObject(new_obj)
                if previous_tip:
                    previous_tip.Visibility = False
                return


_CUT_TYPES = {"PartDesign::Pocket", "PartDesign::Groove", "PartDesign::SubtractiveLoft", "PartDesign::SubtractivePipe"}
