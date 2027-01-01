"""Part module operations running inside FreeCAD.

Provides primitive creation, boolean operations, and transforms.
"""

import math
from types import SimpleNamespace
import re

import FreeCAD
import FreeCADGui  # noqa: F401  (imported for its side effects / availability check)
import Part
from FreeCAD import Vector, Rotation, Placement

# A solid or surface smaller than this fraction of its bounding-box measure is a degenerate artifact.
_DEGENERATE_RELATIVE = 1e-9
_MAX_SCALE = 1e6


def _finite(label, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def _positive(label, value):
    if _finite(label, value) <= 0:
        raise ValueError(f"{label} must be greater than 0")
    return float(value)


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


def _shape_result(obj, hint=None) -> dict:
    state = getattr(obj, "State", ())
    # A failed native recompute keeps the previous (default) shape, so the state must be checked too.
    recompute_failed = isinstance(state, (list, tuple)) and "Invalid" in state
    if recompute_failed or not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.isValid():
        reason = " (native recompute failed)" if recompute_failed else ""
        raise RuntimeError(f"Feature '{obj.Name}' produced an empty or invalid shape{reason}"
                           + (f"; {hint}" if hint else ""))
    result = {
        "name": obj.Name,
        "label": obj.Label,
        "type": obj.TypeId,
    }
    if hasattr(obj, "Shape") and obj.Shape and not obj.Shape.isNull():
        result["shape_valid"] = obj.Shape.isValid()
        result["volume"] = obj.Shape.Volume
        result["num_faces"] = len(obj.Shape.Faces)
        result["num_edges"] = len(obj.Shape.Edges)
        result["num_vertices"] = len(obj.Shape.Vertexes)
        result["num_wires"] = len(obj.Shape.Wires)
        result["num_shells"] = len(obj.Shape.Shells)
        result["num_solids"] = len(obj.Shape.Solids)
        result["shape_type"] = obj.Shape.ShapeType
        result["closed"] = bool(obj.Shape.isClosed())
    return result


def _feature_from_shape(doc, name, shape, source_names=None):
    if shape is None or shape.isNull() or not shape.isValid():
        raise RuntimeError(f"Feature '{name}' produced an empty or invalid shape")
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    if source_names:
        obj.addProperty("App::PropertyStringList", "SourceNames", "Stage7")
        obj.SourceNames = list(source_names)
    doc.recompute()
    return obj


def _require_shape(obj, allowed_types=None):
    if not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.isValid():
        raise ValueError(f"Object '{obj.Name}' has no valid shape")
    if allowed_types and obj.Shape.ShapeType not in allowed_types:
        expected = ", ".join(sorted(allowed_types))
        raise ValueError(f"Object '{obj.Name}' must be one of: {expected}")
    return obj.Shape


def _shape_quality(shape):
    if shape is None or shape.isNull():
        return {"valid": False, "null": True, "shape_type": None}
    return {
        "valid": bool(shape.isValid()),
        "null": False,
        "shape_type": shape.ShapeType,
        "closed": bool(shape.isClosed()),
        "num_vertices": len(shape.Vertexes),
        "num_edges": len(shape.Edges),
        "num_wires": len(shape.Wires),
        "num_faces": len(shape.Faces),
        "num_shells": len(shape.Shells),
        "num_solids": len(shape.Solids),
        "area": float(shape.Area),
        "volume": float(shape.Volume),
    }


def _require_extent(shape, label, solid=True, hint=None):
    """Reject valid kernel results without volume (solids) or area (surfaces)."""
    diagonal = shape.BoundBox.DiagonalLength
    measure, scale, unit = ((abs(shape.Volume), diagonal ** 3, "volume") if solid
                            else (shape.Area, diagonal ** 2, "area"))
    if measure <= _DEGENERATE_RELATIVE * max(scale, 1e-12):
        raise ValueError(f"{label} is degenerate: the result has no {unit}" + (f"; {hint}" if hint else ""))


# =============================================================================
# Primitives
# =============================================================================


def make_box(length: float, width: float, height: float,
             x: float = 0, y: float = 0, z: float = 0,
             name: str = "Box", doc_name: str = None) -> dict:
    """Create a box primitive."""
    _positive("length", length)
    _positive("width", width)
    _positive("height", height)
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Box", name)
    obj.Length = length
    obj.Width = width
    obj.Height = height
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    return _shape_result(obj)


def make_cylinder(radius: float, height: float,
                  x: float = 0, y: float = 0, z: float = 0,
                  angle: float = 360.0, name: str = "Cylinder",
                  doc_name: str = None) -> dict:
    """Create a cylinder primitive; 0 < angle <= 360 degrees."""
    _positive("radius", radius)
    _positive("height", height)
    if not 0 < _finite("angle", angle) <= 360:
        raise ValueError("angle must be in (0, 360] degrees")
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Cylinder", name)
    obj.Radius = radius
    obj.Height = height
    obj.Angle = angle
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    return _shape_result(obj)


def make_sphere(radius: float, x: float = 0, y: float = 0, z: float = 0,
                name: str = "Sphere", doc_name: str = None) -> dict:
    """Create a sphere primitive."""
    _positive("radius", radius)
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Sphere", name)
    obj.Radius = radius
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    return _shape_result(obj)


def make_cone(radius1: float, radius2: float, height: float,
              x: float = 0, y: float = 0, z: float = 0,
              name: str = "Cone", doc_name: str = None) -> dict:
    """Create a cone primitive; one radius may be 0 (pointed), not both."""
    for label, value in (("radius1", radius1), ("radius2", radius2)):
        if _finite(label, value) < 0:
            raise ValueError(f"{label} must be greater than or equal to 0")
    if radius1 == 0 and radius2 == 0:
        raise ValueError("radius1 and radius2 must not both be 0")
    _positive("height", height)
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Cone", name)
    obj.Radius1 = radius1
    obj.Radius2 = radius2
    obj.Height = height
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    return _shape_result(obj)


def make_torus(radius1: float, radius2: float,
               x: float = 0, y: float = 0, z: float = 0,
               name: str = "Torus", doc_name: str = None) -> dict:
    """Create a torus; radius1 = major, radius2 = minor with 0 < radius2 <= radius1."""
    _positive("radius1", radius1)
    _positive("radius2", radius2)
    if radius2 > radius1:
        raise ValueError("radius2 (minor) must not exceed radius1 (major); a larger tube self-intersects")
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Torus", name)
    obj.Radius1 = radius1
    obj.Radius2 = radius2
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    return _shape_result(obj)


def _bounding_box(shape):
    box = shape.BoundBox
    return {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]}


def make_wedge(x_min: float, x_max: float, y_min: float, y_max: float, z_min: float, z_max: float,
               x2_min: float, x2_max: float, z2_min: float, z2_max: float,
               x: float = 0, y: float = 0, z: float = 0,
               name: str = "Wedge", doc_name: str = None) -> dict:
    """Create a Part::Wedge: a base rectangle at y_min (x_min..x_max, z_min..z_max) and a top rectangle at y_max
    (x2_min..x2_max, z2_min..z2_max). The top rectangle may shrink to a line or point (ridge, apex) but not be inverted."""
    values = {label: _finite(label, value) for label, value in (
        ("x_min", x_min), ("x_max", x_max), ("y_min", y_min), ("y_max", y_max), ("z_min", z_min), ("z_max", z_max),
        ("x2_min", x2_min), ("x2_max", x2_max), ("z2_min", z2_min), ("z2_max", z2_max))}
    for label, value in values.items():
        if abs(value) > 1e6:
            raise ValueError(f"{label} must be within +-1e6 mm")
    for label, low, high in (("x", "x_min", "x_max"), ("y", "y_min", "y_max"), ("z", "z_min", "z_max")):
        if not values[low] < values[high]:
            raise ValueError(f"{low} must be less than {high}")
    if values["x2_min"] > values["x2_max"] or values["z2_min"] > values["z2_max"]:
        raise ValueError("x2_min must not exceed x2_max and z2_min must not exceed z2_max")
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Wedge", name)
    obj.Xmin, obj.Xmax = values["x_min"], values["x_max"]
    obj.Ymin, obj.Ymax = values["y_min"], values["y_max"]
    obj.Zmin, obj.Zmax = values["z_min"], values["z_max"]
    obj.X2min, obj.X2max = values["x2_min"], values["x2_max"]
    obj.Z2min, obj.Z2max = values["z2_min"], values["z2_max"]
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    result = _shape_result(obj)
    result["bounding_box_mm"] = _bounding_box(obj.Shape)
    return result


_MAX_HELIX_TURNS = 1000
_MAX_HELIX_ANGLE = 80.0


def make_helix(pitch: float, height: float, radius: float, angle: float = 0.0, left_handed: bool = False,
               x: float = 0, y: float = 0, z: float = 0, name: str = "Helix", doc_name: str = None) -> dict:
    """Create a Part::Helix wire around +Z from (x, y, z); angle is the cone half-angle in degrees (0 = cylindrical)."""
    _positive("pitch", pitch)
    _positive("height", height)
    _positive("radius", radius)
    if not -_MAX_HELIX_ANGLE <= _finite("angle", angle) <= _MAX_HELIX_ANGLE:
        raise ValueError(f"angle must be within +-{_MAX_HELIX_ANGLE:g} degrees")
    if type(left_handed) is not bool:
        raise ValueError("left_handed must be boolean")
    if height / pitch > _MAX_HELIX_TURNS:
        raise ValueError(f"height / pitch must not exceed {_MAX_HELIX_TURNS} turns")
    if angle < 0 and radius + height * math.tan(math.radians(angle)) <= 0:
        raise ValueError("a negative angle must keep the radius above 0 along the whole height")
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    doc = _get_doc(doc_name)
    obj = doc.addObject("Part::Helix", name)
    obj.Pitch = pitch
    obj.Height = height
    obj.Radius = radius
    obj.Angle = angle
    obj.LocalCoord = "Left-handed" if left_handed else "Right-handed"
    obj.Placement.Base = Vector(x, y, z)
    doc.recompute()
    result = _shape_result(obj)
    result["length"] = obj.Shape.Length
    result["turns"] = height / pitch
    result["bounding_box_mm"] = _bounding_box(obj.Shape)
    return result


_FONT_SUFFIXES = {".ttf", ".otf", ".ttc"}
_FONT_SIGNATURES = (b"\x00\x01\x00\x00", b"true", b"OTTO", b"ttcf")
_MAX_FONT_BYTES = 64 * 1024 * 1024
_MAX_TEXT = 200
_MAX_LINES = 20
_ALIGN_X = {"left": "Left", "center": "Center", "right": "Right"}
_ALIGN_Y = {"top": "Top", "middle": "Middle", "bottom": "Bottom"}


def _bundled_font():
    """The font FreeCAD ships with TechDraw (fixed relative path in the FreeCAD resource directory, no search)."""
    from pathlib import Path

    candidate = Path(FreeCAD.getResourceDir()) / "Mod" / "TechDraw" / "Resources" / "fonts" / "osifont-lgpl3fe.ttf"
    if not candidate.is_file():
        from freecad_ai_bridge.contracts import BridgeError
        raise BridgeError("unsupported_feature",
                          "The bundled FreeCAD font was not found; pass an explicit absolute font_file (.ttf, .otf, .ttc)")
    return candidate


def _explicit_font(font_file):
    from pathlib import Path

    from freecad_ai_bridge.contracts import BridgeError

    if not isinstance(font_file, str) or not font_file.strip():
        raise BridgeError("invalid_arguments", "font_file must be an absolute path string or null for the bundled font")
    path = Path(font_file)
    if not path.is_absolute() or path.suffix.lower() not in _FONT_SUFFIXES:
        raise BridgeError("invalid_arguments", "font_file must be an absolute path to a .ttf, .otf or .ttc file")
    if not path.is_file():
        raise BridgeError("invalid_arguments", "font_file does not exist or is not a regular file")
    size = path.stat().st_size
    if not 0 < size <= _MAX_FONT_BYTES:
        raise BridgeError("invalid_arguments", "font_file must be a nonempty file of at most 64 MiB")
    with path.open("rb") as handle:
        if handle.read(4) not in _FONT_SIGNATURES:
            raise BridgeError("invalid_arguments", "font_file is not a TrueType/OpenType font (signature mismatch)")
    return path.resolve()


def make_shapestring(text: str, height: float, font_file: str = None, tracking: float = 0.0,
                     x: float = 0, y: float = 0, z: float = 0, name: str = "ShapeString", doc_name: str = None,
                     face_selection: dict = None, depth: float = None, offset: list = None,
                     line_spacing: float = None, angle: float = 0.0, align_x: str = None, align_y: str = None,
                     editable: bool = False) -> dict:
    """Create text (Draft ShapeString, planar faces) in the XY plane at (x, y, z), or raise/engrave it on a face.

    height = capital height in mm. One ShapeString per line; several lines are collected in a Part::Compound. Draft fixes
    the internal Name; `name` becomes the Label, so use the returned `name` to reference the object."""
    from freecad_ai_bridge.contracts import BridgeError

    if not isinstance(text, str) or not text.strip() or len(text) > _MAX_TEXT or "\x00" in text:
        raise ValueError(f"text must be a nonempty string of at most {_MAX_TEXT} characters")
    lines = text.replace("\r\n", "\n").split("\n")
    if len(lines) > _MAX_LINES:
        raise ValueError(f"text must have at most {_MAX_LINES} lines")
    if any(ord(char) < 32 and char != "\t" for line in lines for char in line):
        raise ValueError("text must not contain control characters other than tab and line breaks")
    _positive("height", height)
    _finite("tracking", tracking)
    spacing = 1.6 * height if line_spacing is None else _positive("line_spacing", line_spacing)
    _finite("angle", angle)
    if align_x not in (None, *_ALIGN_X) or align_y not in (None, *_ALIGN_Y):
        raise ValueError("align_x is left, center or right; align_y is top, middle or bottom")
    if type(editable) is not bool:
        raise ValueError("editable must be boolean")
    for label, value in (("x", x), ("y", y), ("z", z)):
        _finite(label, value)
    if face_selection is None and (depth is not None or offset is not None or editable):
        raise BridgeError("invalid_arguments", "depth, offset and editable need face_selection (flat text without a face "
                          "is an editable ShapeString anyway)")
    font = _bundled_font() if font_file is None else _explicit_font(font_file)
    doc = _get_doc(doc_name)
    turn = Rotation(Vector(0, 0, 1), angle)
    if face_selection is None:
        made = _text_lines(doc, lines, height, font, tracking, spacing, align_x, align_y)
        for obj, shift in made["lines"]:
            obj.Placement = Placement(Vector(x, y, z), turn).multiply(Placement(Vector(0, shift, 0), Rotation()))
        obj = _text_profile(doc, made["lines"], name)
        obj.Label = name  # Draft fixes the internal Name ("ShapeString"); the requested name becomes the Label
        doc.recompute()
        result, area = _shape_result(obj), obj.Shape.Area
        if len(made["lines"]) > 1:
            result["text_objects"] = [item.Name for item, _shift in made["lines"]]
    else:
        from freecad_ai_bridge.face_forms import emboss, lettering_face, lettering_values

        target = lettering_face(doc, face_selection)
        along, around = lettering_values(depth, offset)
        if editable:
            _editable_target(target, depth)
        made = _text_lines(doc, lines, height, font, tracking, spacing, align_x or "center", align_y or "middle")
        if editable:
            obj, result, area = _editable_lettering(doc, target, face_selection["subelement"], made["lines"], depth,
                                                    along, around, turn, name)
        else:
            shapes = []
            for item, shift in made["lines"]:
                shape = item.Shape.copy()
                shape.translate(Vector(0, shift, 0))
                shapes.append(shape)
            letters = shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)
            letters.rotate(Vector(0, 0, 0), Vector(0, 0, 1), angle)
            area = letters.Area
            owner, shape = emboss(target, letters, depth, offset)
            for item, _shift in made["lines"]:
                doc.removeObject(item.Name)
            obj = doc.addObject("Part::Feature", "Lettering")
            obj.Label = name
            obj.Shape = shape
            if owner.ViewObject:
                owner.ViewObject.Visibility = False
            doc.recompute()
            from freecad_ai_bridge import recipes

            recipes.record(obj, "lettering", {"text": text, "height": height, "depth": depth, "offset": offset,
                                              "tracking": tracking, "font_file": font_file, "line_spacing": line_spacing,
                                              "angle": angle, "align_x": align_x, "align_y": align_y},
                           recipes.face_mark(*target))
            result = {**_shape_result(obj), "base": owner.Name, "volume_change": shape.Volume - owner.Shape.Volume,
                      "warnings": ["Lettering on a face is a fixed copy: after changing the base part run part_regenerate."]}
    result["font_file"] = str(font)
    result["bundled_font"] = font_file is None
    result["area"] = area
    result["text_box_mm"] = made["box"]
    result["bounding_box_mm"] = _bounding_box(obj.Shape)
    return result


def _text_lines(doc, lines, height, font, tracking, spacing, align_x, align_y):
    """One native ShapeString per non-blank line at the origin.

    Returns lines = [(object, y shift that puts it in the block around the anchor)] and box = [width, height] of the
    unrotated block. Horizontal alignment, and the vertical one of a single line, is the ShapeString's own
    Justification, so it stays when its String is edited.
    """
    from freecad_ai_bridge.contracts import BridgeError
    from freecad_ai_bridge.draft_ops import _active

    import Draft

    single = len(lines) == 1
    horizontal = _ALIGN_X[align_x or "left"]
    made = []
    for number, line in enumerate(lines):
        if not line.strip():
            continue
        with _active(doc):  # Draft creates the object in the active document
            obj = Draft.make_shapestring(String=line, FontFile=str(font), Size=height, Tracking=tracking)
        if obj is None or obj.Document is not doc:
            raise BridgeError("operation_failed", "Native Draft did not create a ShapeString in the requested document")
        if single and align_y:
            obj.Justification = f"{_ALIGN_Y[align_y]}-{horizontal}"
            obj.JustificationReference = "Shape Height"
        else:
            obj.Justification = f"Bottom-{horizontal}"
        doc.recompute()
        if obj.Shape.isNull() or not obj.Shape.Faces:
            doc.removeObject(obj.Name)
            raise BridgeError("operation_failed", "The font produced no outline for this text (missing glyphs?)")
        made.append((obj, -number * spacing, obj.Shape.BoundBox))
    bottom = min(base + box.YMin for _obj, base, box in made)
    top = max(base + box.YMax for _obj, base, box in made)
    for (_upper, upper_base, upper_box), (_lower, lower_base, lower_box) in zip(made, made[1:]):
        if upper_base + upper_box.YMin < lower_base + lower_box.YMax:
            raise BridgeError("invalid_arguments", "Lines of the text overlap; increase line_spacing")
    move = 0.0
    if align_y and not single:
        move = {"top": -top, "middle": -(top + bottom) / 2, "bottom": -bottom}[align_y]
    width = max(box.XMax for _obj, _base, box in made) - min(box.XMin for _obj, _base, box in made)
    return {"lines": [(obj, base + move) for obj, base, _box in made], "box": [width, top - bottom]}


def _text_profile(doc, lines, name):
    """The single ShapeString, or a Part::Compound over the line ShapeStrings."""
    if len(lines) == 1:
        return lines[0][0]
    compound = doc.addObject("Part::Compound", "TextBlock")
    compound.Links = [obj for obj, _shift in lines]
    for number, (obj, _shift) in enumerate(lines, 1):
        obj.Label = f"{name} line {number}"
        if obj.ViewObject:
            obj.ViewObject.Visibility = False
    doc.recompute()
    return compound


def _editable_target(target, depth):
    """Reject faces on which the native ShapeString chain cannot stay correct."""
    from freecad_ai_bridge.contracts import BridgeError

    owner, face = target
    surface = face.Surface
    if not isinstance(surface, (Part.Plane, Part.Cylinder)):
        raise BridgeError("unsupported_feature", "editable text needs a planar or cylindrical face; on a freeform face "
                          "use editable=false and change it with part_regenerate")
    if owner.getParentGeoFeatureGroup() is not None:
        raise BridgeError("unsupported_feature", "editable text needs a face of a top-level object: for a Body select the face "
                          "on the Body itself; parts inside a container are not supported")
    if isinstance(surface, Part.Cylinder) and depth < 0 and -depth >= surface.Radius:
        raise BridgeError("invalid_arguments", "The engraving is deeper than the radius")


def _cylinder_frame(face, along, around):
    """Anchor on the axis of the cylinder: X around it, Y along it, Z (the push direction) towards the face."""
    from freecad_ai_bridge.contracts import BridgeError

    surface = face.Surface
    u_min, u_max, v_min, v_max = face.ParameterRange
    angle, middle_v = (u_min + u_max) / 2 + math.radians(around), (v_min + v_max) / 2
    axis = Vector(surface.Axis)
    point = face.valueAt(angle, middle_v)
    middle = surface.Center + axis * (point - surface.Center).dot(axis)
    radial = point - middle
    radial.normalize()
    if face.normalAt(angle, middle_v).dot(radial) < 0:
        raise BridgeError("invalid_arguments", "Lettering goes on the outside of a cylinder, not into a bore")
    return Placement(middle + axis * along, Rotation(axis.cross(radial), axis, radial, "XYZ"))


def _editable_lettering(doc, target, subelement, lines, depth, along, around, turn, name):
    """Native features only, so a new String recomputes the part.

    Plane: ShapeStrings attached to the face -> Part::Extrusion -> Part::Fuse or Part::Cut with the part.
    Cylinder: ShapeStrings in a plane through the axis, attached to the part's placement -> Part::Extrusion radially
    outwards -> Part::Common with a thick shell of the face (SubShapeBinder -> Part::Offset, so the depth is radial and
    follows the radius) -> Part::Fuse or Part::Cut.
    """
    from freecad_ai_bridge import lettering_guard
    from freecad_ai_bridge.contracts import BridgeError
    from freecad_ai_bridge.face_forms import text_frame

    owner, face = target
    wrapped = isinstance(face.Surface, Part.Cylinder)
    frame = _cylinder_frame(face, along, around) if wrapped else text_frame(face, along, around)[0]
    frame = frame.multiply(Placement(Vector(0, 0, 0), turn))
    for obj, shift in lines:
        obj.AttachmentSupport = [(owner, "" if wrapped else subelement)]
        obj.MapMode = "ObjectXY" if wrapped else "FlatFace"
        doc.recompute()
        obj.AttachmentOffset = obj.Placement.inverse().multiply(frame.multiply(Placement(Vector(0, shift, 0), Rotation())))
        doc.recompute()
    profile = _text_profile(doc, lines, name)
    area = profile.Shape.Area
    prism = doc.addObject("Part::Extrusion", "TextPrism" if wrapped else "TextSolid")
    prism.Base = profile
    prism.DirMode = "Normal"
    # on a cylinder long enough to still reach the face after the radius has grown
    prism.LengthFwd = max(20 * face.Surface.Radius, 500.0) if wrapped else abs(float(depth))
    prism.Reversed = not wrapped and depth < 0
    prism.Solid = True
    prism.Label = f"{name} {'prism' if wrapped else 'solid'}"
    doc.recompute()
    tool, helpers = prism, [prism]
    if wrapped:
        import PartDesign  # noqa: F401  (registers PartDesign::SubShapeBinder)

        binder = doc.addObject("PartDesign::SubShapeBinder", "TextFace")
        binder.Support = [(owner, (subelement,))]
        binder.Label = f"{name} face"
        doc.recompute()
        shell = doc.addObject("Part::Offset", "TextShell")
        shell.Source = binder
        shell.Value = float(depth)
        shell.Fill = True
        shell.Label = f"{name} depth"
        doc.recompute()
        tool = doc.addObject("Part::Common", "TextSolid")
        tool.Base = prism
        tool.Tool = shell
        tool.Label = f"{name} solid"
        doc.recompute()
        helpers = [prism, binder, shell, tool]
    obj = doc.addObject("Part::Fuse" if depth > 0 else "Part::Cut", "Lettering")
    obj.Base = owner
    obj.Tool = tool
    obj.Refine = True
    obj.Label = name
    lettering_guard.mark(obj)
    doc.recompute()
    reason = lettering_guard.problem(obj)
    if reason:
        raise BridgeError("invalid_arguments", f"Lettering refused: {reason}")
    result = _shape_result(obj, "check offset, size and depth")
    for item in (owner, profile, *helpers, *(line for line, _shift in lines)):
        if item.ViewObject:
            item.ViewObject.Visibility = False
    result.update(base=owner.Name, volume_change=obj.Shape.Volume - owner.Shape.Volume, editable=True,
                  text_objects=[line.Name for line, _shift in lines],
                  warnings=["To change the text, set String (also Size or Tracking) of a text_objects entry with "
                            "set_properties: a text that leaves the face, overlaps another line or cannot be built is "
                            "refused. Changes made by hand in the FreeCAD GUI are not checked."])
    return obj, result, area


# =============================================================================
# Part and surface construction
# =============================================================================


def scrub_edges(doc_name: str, edges: list, name: str = "ScrubbedEdges") -> dict:
    """Create a static compound using native TechDraw face-boundary cleanup."""
    from freecad_ai_bridge.contracts import BridgeError
    from freecad_ai_bridge.geometry_ops import _resolve

    if not isinstance(doc_name, str) or not doc_name.strip():
        raise BridgeError("invalid_arguments", "An explicit document Name is required")
    if not isinstance(edges, list) or not 1 <= len(edges) <= 256:
        raise BridgeError("invalid_arguments", "Expected 1..256 revision-checked edge selections")
    if not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "A nonempty result name is required")
    doc = _get_doc(doc_name)
    selected = []
    sources = []
    for selection in edges:
        source_doc, obj, edge, kind = _resolve(selection)
        if source_doc.Name != doc.Name or kind != "edge":
            raise BridgeError("invalid_reference", "All selections must be edges in the target document",
                              [{"document": doc.Name}])
        selected.append(edge.copy())
        if obj.Name not in sources:
            sources.append(obj.Name)
    try:
        import TechDraw
    except ImportError as error:
        raise BridgeError("unsupported_feature", "TechDraw.scrubEdges is unavailable in this runtime") from error
    if not callable(getattr(TechDraw, "scrubEdges", None)):
        raise BridgeError("unsupported_feature", "TechDraw.scrubEdges is unavailable; use FreeCAD 1.1.4")
    cleaned = TechDraw.scrubEdges(selected)
    if not cleaned:
        raise BridgeError("operation_failed", "TechDraw.scrubEdges returned no edges")
    result = _shape_result(_feature_from_shape(doc, name, Part.makeCompound(cleaned), sources))
    result.update(reference={"document": doc.Name, "object": result["name"]},
                  input_edges=len(selected), output_edges=len(cleaned),
                  parametric=False, source_names=sources)
    return result


def make_wire(obj_name: str, edges: list, closed: bool = False,
              name: str = "Wire", doc_name: str = None) -> dict:
    """Build a wire from ordered, revision-checked edges of one object."""
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc.Name)
    _require_shape(obj)

    from freecad_ai_bridge.geometry_ops import _selection_names

    edge_names = _selection_names(doc.Name, obj.Name, edges, "edge")
    if len(set(map(str, edge_names))) != len(edge_names):
        raise ValueError("edges must not contain duplicates")
    selected = []
    for edge_name in edge_names:
        index = int("".join(filter(str.isdigit, str(edge_name))))
        if index < 1 or index > len(obj.Shape.Edges):
            raise ValueError(f"Edge index out of range: {edge_name}")
        selected.append(obj.Shape.Edges[index - 1])
    try:
        wire = Part.Wire(selected)
    except Exception as error:
        raise ValueError("Edges do not form a connected wire; list them in connected order "
                         f"({error})") from error
    if wire.isNull() or not wire.isValid():
        raise ValueError("Ordered edges do not form a valid wire")
    if closed and not wire.isClosed():
        raise ValueError("Ordered edges do not form a closed wire")
    result = _feature_from_shape(doc, name, wire, [obj.Name])
    obj.Visibility = False
    return _shape_result(result)


def make_face(outer_wire_name: str, hole_wire_names: list = None,
              name: str = "Face", doc_name: str = None) -> dict:
    """Build a planar face from a closed outer wire and optional hole wires."""
    doc = _get_doc(doc_name)
    names = [outer_wire_name] + list(hole_wire_names or [])
    wires = []
    for wire_name in names:
        obj = _get_object(wire_name, doc.Name)
        shape = _require_shape(obj, {"Wire"})
        if not shape.isClosed():
            raise ValueError(f"Wire '{wire_name}' is not closed")
        wires.append(shape)
    oriented_wires = [wires[0]]
    face = Part.Face(oriented_wires)
    for hole_wire in wires[1:]:
        candidates = [hole_wire.copy(), hole_wire.copy()]
        candidates[1].reverse()
        previous_area = face.Area
        accepted = None
        for candidate in candidates:
            attempted = Part.Face(oriented_wires + [candidate])
            if attempted.isValid() and attempted.Area < previous_area:
                accepted = (candidate, attempted)
                break
        if accepted is None:
            raise ValueError("Hole wire must be coplanar and strictly inside the outer wire")
        oriented_wires.append(accepted[0])
        face = accepted[1]
    result = _feature_from_shape(doc, name, face, names)
    for wire_name in names:
        _get_object(wire_name, doc.Name).Visibility = False
    return _shape_result(result)


def make_shell(face_names: list, name: str = "Shell",
               doc_name: str = None) -> dict:
    """Build a shell from individual face objects."""
    doc = _get_doc(doc_name)
    if not face_names:
        raise ValueError("At least one face is required")
    faces = []
    for face_name in face_names:
        obj = _get_object(face_name, doc.Name)
        shape = _require_shape(obj, {"Face"})
        faces.append(shape)
    shell = Part.makeShell(faces)
    if shell.ShapeType != "Shell" or len(shell.Faces) != len(set(face.hashCode() for face in faces)):
        raise ValueError("Faces do not form one connected shell; every face must share edges with the others")
    result = _feature_from_shape(doc, name, shell, face_names)
    for face_name in face_names:
        _get_object(face_name, doc.Name).Visibility = False
    return _shape_result(result)


def make_solid(shell_name: str, name: str = "Solid",
               doc_name: str = None) -> dict:
    """Convert one closed shell to a solid; open shells are rejected."""
    doc = _get_doc(doc_name)
    shell_obj = _get_object(shell_name, doc.Name)
    shell = _require_shape(shell_obj, {"Shell"})
    if not shell.isClosed():
        raise ValueError(f"Shell '{shell_name}' is not closed")
    solid = Part.makeSolid(shell)
    if solid.ShapeType != "Solid" or len(solid.Solids) != 1 or solid.Volume <= 0:
        raise RuntimeError("Closed shell did not produce exactly one solid")
    result = _feature_from_shape(doc, name, solid, [shell_name])
    shell_obj.Visibility = False
    return _shape_result(result)


def _only_faces(shape):
    """A compound of faces, possibly nested."""
    return (not shape.isNull() and shape.ShapeType == "Compound" and bool(shape.SubShapes)
            and all(item.ShapeType == "Face" or _only_faces(item) for item in shape.SubShapes))


def extrude(obj_name: str, vector_x: float, vector_y: float, vector_z: float,
            solid: bool = True, name: str = "Extrusion",
            doc_name: str = None) -> dict:
    """Extrude a wire, a face or a compound of faces along a non-zero vector."""
    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    faces_only = hasattr(source, "Shape") and _only_faces(source.Shape)
    # a compound that consists only of faces (ShapeString lettering, also several lines) extrudes face by face
    shape = _require_shape(source) if faces_only else _require_shape(source, {"Wire", "Face"})
    vector = Vector(_finite("vector_x", vector_x), _finite("vector_y", vector_y), _finite("vector_z", vector_z))
    if vector.Length <= 0:
        raise ValueError("Extrusion vector must be non-zero")
    if solid and shape.ShapeType == "Wire" and not shape.isClosed():
        raise ValueError("A solid extrusion requires a closed wire or face")
    if solid and shape.ShapeType == "Wire":
        shape = Part.Face(shape)
    extruded = shape.extrude(vector)
    if not solid and extruded.ShapeType == "Solid":
        extruded = Part.makeShell(extruded.Faces)
    if solid and not (bool(extruded.Solids) if faces_only else len(extruded.Solids) == 1):
        raise ValueError("Extrusion did not produce a solid; the vector must not lie in the profile plane")
    _require_extent(extruded, "Extrusion", solid, "the vector must not lie in the profile plane")
    result = _feature_from_shape(doc, name, extruded, [obj_name])
    source.Visibility = False
    return _shape_result(result)


def revolve(obj_name: str, axis_x: float = 0, axis_y: float = 0,
            axis_z: float = 1, angle: float = 360,
            center_x: float = 0, center_y: float = 0, center_z: float = 0,
            solid: bool = True, name: str = "Revolution",
            doc_name: str = None) -> dict:
    """Revolve a wire or face about an axis."""
    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    shape = _require_shape(source, {"Wire", "Face"})
    axis = Vector(_finite("axis_x", axis_x), _finite("axis_y", axis_y), _finite("axis_z", axis_z))
    center = Vector(_finite("center_x", center_x), _finite("center_y", center_y), _finite("center_z", center_z))
    if axis.Length <= 0:
        raise ValueError("Revolution axis must be non-zero")
    if not 0 < _finite("angle", angle) <= 360:
        raise ValueError("Revolution angle must be in (0, 360]")
    if solid and shape.ShapeType == "Wire" and not shape.isClosed():
        raise ValueError("A solid revolution requires a closed wire or face")
    if solid and shape.ShapeType == "Wire":
        shape = Part.Face(shape)
    try:
        revolved = shape.revolve(center, axis, angle)
    except Exception as error:
        raise ValueError("Revolution failed; the profile must not cross or touch the axis from both sides "
                         f"({error})") from error
    if not solid and revolved.ShapeType == "Solid":
        revolved = Part.makeShell(revolved.Faces)
    if solid and len(revolved.Solids) != 1:
        raise ValueError("Revolution did not produce a solid")
    _require_extent(revolved, "Revolution", solid, "the axis must lie in the plane of the profile")
    result = _feature_from_shape(doc, name, revolved, [obj_name])
    source.Visibility = False
    return _shape_result(result)


def loft(section_names: list, solid: bool = True, ruled: bool = False,
         closed: bool = False, name: str = "Loft",
         doc_name: str = None, guide_names: list = None) -> dict:
    """Loft through ordered wire sections; closed=True needs at least three sections. With guide_names: curve network."""
    doc = _get_doc(doc_name)
    if len(section_names) < 2:
        raise ValueError("Loft requires at least two sections")
    if closed and len(section_names) < 3:
        raise ValueError("A closed loft requires at least three sections")
    if guide_names is not None:
        if ruled or closed:
            raise ValueError("A loft with guides is smooth and open in loft direction: leave ruled and closed false")
        if not 1 <= len(guide_names) <= 16 or len(set(guide_names) | set(section_names)) != \
                len(guide_names) + len(section_names) or len(section_names) > 32:
            raise ValueError("A loft with guides takes 2..32 sections and 1..16 guides, all different objects")
        from freecad_ai_bridge import network_surface

        curves = [[_require_shape(_get_object(item, doc.Name), {"Wire"}) for item in group]
                  for group in (section_names, guide_names)]
        shape, measured = network_surface.network_loft(curves[0], curves[1], solid)
        names = list(section_names) + list(guide_names)
        result = _feature_from_shape(doc, name, shape, names)
        for item in names:
            _get_object(item, doc.Name).Visibility = False
        answer = _shape_result(result)
        answer.update(measured, area=shape.Area)
        return answer
    sections = []
    for section_name in section_names:
        section = _get_object(section_name, doc.Name)
        shape = _require_shape(section, {"Wire"})
        if solid and not shape.isClosed():
            raise ValueError(f"Solid loft section '{section_name}' is not closed")
        sections.append(shape)
    lofted = Part.makeLoft(sections, solid, ruled, closed)
    if solid and len(lofted.Solids) != 1:
        raise ValueError("Loft did not produce exactly one solid")
    _require_extent(lofted, "Loft", solid, "the sections must enclose a volume")
    result = _feature_from_shape(doc, name, lofted, section_names)
    for section_name in section_names:
        _get_object(section_name, doc.Name).Visibility = False
    return _shape_result(result)


# OCC BRepBuilderAPI_TransitionMode values accepted by Shape.makePipeShell.
_SWEEP_TRANSITIONS = {"transformed": 0, "right_corner": 1, "round": 2}


def _tangent_continuous(path, tolerance=1e-7):
    """True when every joint between the path edges is G1 (no corner)."""
    ends = [(edge.valueAt(parameter), edge.tangentAt(parameter), index)
            for index, edge in enumerate(path.Edges) for parameter in (edge.FirstParameter, edge.LastParameter)]
    for first in range(len(ends)):
        for second in range(first + 1, len(ends)):
            point, tangent, owner = ends[first]
            other, other_tangent, other_owner = ends[second]
            if owner != other_owner and point.distanceToPoint(other) <= tolerance:
                if 1e-6 < tangent.getAngle(other_tangent) < math.pi - 1e-6:
                    return False
    return True


def make_spline(points: list, method: str = "interpolate", closed: bool = False, start_tangent: list = None,
                end_tangent: list = None, tolerance: float = None, name: str = "Spline", doc_name: str = None) -> dict:
    """A 3D B-spline wire through (or close to) points; editable with regenerate."""
    from freecad_ai_bridge import freeform_forms, recipes, surface_tools

    doc = _get_doc(doc_name)
    wire, curve, miss = freeform_forms.spline_wire(
        points, method, closed, start_tangent, end_tangent,
        None if tolerance is None else _positive("tolerance", tolerance))
    feature = _feature_from_shape(doc, name, wire)
    recipes.record(feature, "spline", {"points": points, "method": method, "closed": closed, "start_tangent": start_tangent,
                                       "end_tangent": end_tangent, "tolerance": tolerance},
                   extra={"control": surface_tools.curve_control(curve)})
    result = _shape_result(feature)
    result.update(length_mm=wire.Length, max_point_distance_mm=miss, degree=curve.Degree, poles=curve.NbPoles,
                  planar=wire.findPlane() is not None)
    return result


def sweep(profile_name: str, path_name: str, solid: bool = True,
          frenet: bool = False, transition: str = "transformed",
          name: str = "Sweep", doc_name: str = None, guide_names: list = None, guide_mode: str = None) -> dict:
    """Sweep one constant wire profile along a wire path, optionally following guide wires."""
    doc = _get_doc(doc_name)
    profile_obj = _get_object(profile_name, doc.Name)
    path_obj = _get_object(path_name, doc.Name)
    profile = _require_shape(profile_obj, {"Wire"})
    path = _require_shape(path_obj, {"Wire"})
    if solid and not profile.isClosed():
        raise ValueError("A solid sweep requires a closed profile")
    if transition not in _SWEEP_TRANSITIONS:
        raise ValueError("Transition must be transformed, right_corner, or round")
    if guide_names is not None:
        return _guided(doc, profile_obj, path_obj, [_get_object(item, doc.Name) for item in guide_names], solid, frenet,
                       transition, guide_mode or ("orientation" if len(guide_names) == 1 else "boundary"), name)
    if guide_mode is not None:
        raise ValueError("guide_mode is only used together with guide_names")
    if transition == "transformed" and not _tangent_continuous(path):
        # FreeCAD 1.1 silently sweeps only the first segment of a path with a non-tangent joint.
        raise ValueError("transition 'transformed' requires a tangent-continuous path; "
                         "use 'right_corner' or 'round' for paths with corners")
    try:
        swept = path.makePipeShell([profile], solid, bool(frenet), _SWEEP_TRANSITIONS[transition])
    except Exception as error:
        raise ValueError("Sweep failed; the profile must be roughly perpendicular to the path start "
                         f"({error})") from error
    if solid and len(swept.Solids) != 1:
        raise ValueError("Sweep did not produce one solid; the profile must be roughly perpendicular to the "
                         "path start and must not coincide with the path")
    _require_extent(swept, "Sweep", solid, "the profile must not lie along the path")
    result = _feature_from_shape(doc, name, swept, [profile_name, path_name])
    profile_obj.Visibility = False
    path_obj.Visibility = False
    return _shape_result(result)


def _guided(doc, profile_obj, path_obj, guide_objs, solid, frenet, transition, mode, name):
    from freecad_ai_bridge import freeform_forms

    items = [profile_obj, path_obj] + list(guide_objs)
    if len({item.Name for item in items}) != len(items):
        raise ValueError("Profile, path and guides must all be different objects")
    if frenet or transition != "transformed":
        raise ValueError("A guide sets the orientation itself: leave frenet and transition at their defaults")
    path = _require_shape(path_obj, {"Wire"})
    if not _tangent_continuous(path):
        raise ValueError("A guided sweep needs a tangent-continuous path")
    shape, measured = freeform_forms.guided_sweep(_require_shape(profile_obj, {"Wire"}), path,
                                                  [_require_shape(item, {"Wire"}) for item in guide_objs], solid, mode)
    if solid and len(shape.Solids) != 1:
        raise ValueError("Sweep did not produce one solid")
    _require_extent(shape, "Sweep", solid, "the profile must not lie along the path")
    result = _feature_from_shape(doc, name, shape, [item.Name for item in items])
    for item in items:
        item.Visibility = False
    answer = _shape_result(result)
    answer.update(measured, guide_mode=mode)
    return answer


# =============================================================================
# Part analysis, intersection, offsets, and repair
# =============================================================================


def validate_shape(obj_name: str, doc_name: str = None, curvature: bool = False, faces: list = None,
                   continuity_edges: list = None, control_points: bool = False) -> dict:
    """Return bounded BRep validity and topology diagnostics without mutation."""
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc.Name)
    if not hasattr(obj, "Shape"):
        return {"name": obj.Name, "quality": _shape_quality(None),
                "diagnostics": ["object_has_no_shape"]}
    shape = obj.Shape
    quality = _shape_quality(shape)
    diagnostics = []
    if quality["null"]:
        diagnostics.append("null_shape")
    elif not quality["valid"]:
        diagnostics.append("brep_invalid")
    if not quality.get("closed", False) and quality.get("num_shells", 0):
        diagnostics.append("open_shell")
    if quality.get("num_solids", 0) > 1:
        diagnostics.append("multiple_solids")
    answer = {"name": obj.Name, "quality": quality, "diagnostics": diagnostics}
    from freecad_ai_bridge import freeform_forms

    guides = None if quality["null"] else freeform_forms.filling_guide_state(obj)
    if guides is not None:
        answer["guide_check_mm"] = guides[0]
        if not guides[1]:
            diagnostics.append("guides_not_followed")
    if curvature or faces is not None or continuity_edges is not None or control_points:
        from freecad_ai_bridge.surface_tools import analyse

        answer.update(analyse(obj, curvature, faces, continuity_edges, control_points))
    return answer


def section(first_name: str, second_name: str, name: str = "Section",
            doc_name: str = None) -> dict:
    """Create intersection curves between two shapes."""
    doc = _get_doc(doc_name)
    first = _get_object(first_name, doc.Name)
    second = _get_object(second_name, doc.Name)
    first_shape = _require_shape(first)
    second_shape = _require_shape(second)
    result_shape = first_shape.section(second_shape)
    if result_shape.isNull() or not result_shape.isValid() or not result_shape.Edges:
        raise ValueError("Shapes do not produce section curves")
    result = _feature_from_shape(doc, name, result_shape, [first_name, second_name])
    return _shape_result(result)


def split_shape(obj_name: str, tool_name: str = None,
                plane_origin: list = None, plane_normal: list = None,
                name: str = "Split", doc_name: str = None) -> dict:
    """Split a shape with another shape or a sufficiently large planar face."""
    from BOPTools import SplitAPI

    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    source_shape = _require_shape(source)
    if not source_shape.Solids:
        raise ValueError("part_split requires a source with at least one solid")
    if (tool_name is None) == (plane_normal is None):
        raise ValueError("Specify exactly one of tool_name or plane_normal")
    if tool_name is not None:
        tool = _get_object(tool_name, doc.Name)
        tools = [_require_shape(tool)]
        source_names = [obj_name, tool_name]
    else:
        if not isinstance(plane_origin, list) or len(plane_origin) != 3:
            raise ValueError("plane_origin must contain three coordinates")
        if not isinstance(plane_normal, list) or len(plane_normal) != 3:
            raise ValueError("plane_normal must contain three components")
        origin = Vector(*(_finite("plane_origin", value) for value in plane_origin))
        normal = Vector(*(_finite("plane_normal", value) for value in plane_normal))
        if normal.Length <= 0:
            raise ValueError("plane_normal must be non-zero")
        # Part.makePlane chooses its own in-plane axes, so the sheet is re-centered on plane_origin afterwards.
        size = max(source_shape.BoundBox.DiagonalLength * 4, 1.0)
        sheet = Part.makePlane(size, size, Vector(), normal.normalize())
        sheet.translate(origin - sheet.CenterOfMass)
        tools = [sheet]
        source_names = [obj_name]
    split = SplitAPI.slice(source_shape, tools, "Split")
    solids = list(split.Solids)
    if len(solids) < 2:
        raise ValueError("Splitter did not divide the source into at least two solids; "
                         "the plane or tool must cut through the solid")
    result_shape = Part.makeCompound(solids)
    result = _feature_from_shape(doc, name, result_shape, source_names)
    source.Visibility = False
    if tool_name is not None:
        _get_object(tool_name, doc.Name).Visibility = False
    response = _shape_result(result)
    response["num_parts"] = len(solids)
    response["parts_volume"] = sum(solid.Volume for solid in solids)
    response["part_volumes"] = sorted(solid.Volume for solid in solids)
    return response


def offset_2d(obj_name: str, distance: float, join: str = "arc",
              fill: bool = False, name: str = "Offset2D",
              doc_name: str = None) -> dict:
    """Offset a planar wire in its plane."""
    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    wire = _require_shape(source, {"Wire"})
    if _finite("distance", distance) == 0:
        raise ValueError("Offset distance must be non-zero")
    joins = {"arc": 0, "tangent": 1, "intersection": 2}
    if join not in joins:
        raise ValueError("Join must be arc, tangent, or intersection")
    try:
        offset = wire.makeOffset2D(distance, joins[join], bool(fill))
    except Exception as error:
        raise ValueError(f"2D offset of {distance:g} mm failed or collapsed the wire with join '{join}' "
                         f"({error})") from error
    result = _feature_from_shape(doc, name, offset, [obj_name])
    source.Visibility = False
    return _shape_result(result)


def offset_shape(obj_name: str, distance: float, tolerance: float = 0.01,
                 join: str = "arc", fill: bool = False,
                 name: str = "OffsetShape", doc_name: str = None) -> dict:
    """Create a 3D offset of a face, shell, or solid (join arc or intersection)."""
    from freecad_ai_bridge.contracts import BridgeError

    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    shape = _require_shape(source, {"Face", "Shell", "Solid"})
    if _finite("distance", distance) == 0 or _finite("tolerance", tolerance) <= 0:
        raise ValueError("Offset distance must be non-zero and tolerance positive")
    if shape.ShapeType == "Solid" and fill:
        raise ValueError("fill=true is not supported for an already closed solid")
    joins = {"arc": 0, "tangent": 1, "intersection": 2}
    if join not in joins:
        raise ValueError("Join must be arc, tangent, or intersection")
    if join == "tangent":
        raise BridgeError("unsupported_feature",
                          "join='tangent' is not supported by the OpenCASCADE 3D offset kernel "
                          "(verified to fail for planar, spherical, cylindrical, conical, toroidal faces, "
                          "shells and solids on FreeCAD 1.1.4); use 'arc' or 'intersection'",
                          [{"document": doc.Name, "object": source.Name}])
    try:
        offset = shape.makeOffsetShape(distance, tolerance, False, False, 0, joins[join], bool(fill))
    except Exception as error:
        raise ValueError(f"3D offset of {distance:g} mm failed or collapsed the shape with join '{join}' "
                         f"({error})") from error
    result = _feature_from_shape(doc, name, offset, [obj_name])
    source.Visibility = False
    return _shape_result(result)


def refine_shape(obj_name: str, name: str = "Refined",
                 doc_name: str = None) -> dict:
    """Remove redundant splitter edges without changing intended volume."""
    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    shape = _require_shape(source)
    before = _shape_quality(shape)
    refined = shape.removeSplitter()
    result = _feature_from_shape(doc, name, refined, [obj_name])
    source.Visibility = False
    response = _shape_result(result)
    response.update(before=before, after=_shape_quality(refined))
    return response


def _heal_axis_aligned_hexahedron(faces, tolerance):
    """Rebuild six near-rectangular axis-aligned faces when all gaps are bounded."""
    if len(faces) != 6:
        return None
    planes = {0: [], 1: [], 2: []}
    for face in faces:
        if type(face.Surface).__name__ != "Plane":
            return None
        normal = face.normalAt(0, 0)
        components = [abs(normal.x), abs(normal.y), abs(normal.z)]
        axis = components.index(max(components))
        if components[axis] < 1 - 1e-7 or any(components[index] > 1e-7 for index in range(3) if index != axis):
            return None
        coordinates = [vertex.Point[axis] for vertex in face.Vertexes]
        plane = sum(coordinates) / len(coordinates)
        if any(abs(coordinate - plane) > tolerance for coordinate in coordinates):
            return None
        planes[axis].append((plane, face))
    if any(len(entries) != 2 for entries in planes.values()):
        return None
    bounds = [[min(entry[0] for entry in planes[axis]), max(entry[0] for entry in planes[axis])]
              for axis in range(3)]
    if any(high - low <= tolerance for low, high in bounds):
        return None
    for axis, entries in planes.items():
        for _plane, face in entries:
            for vertex in face.Vertexes:
                for coordinate_axis in range(3):
                    if coordinate_axis == axis:
                        continue
                    coordinate = vertex.Point[coordinate_axis]
                    if min(abs(coordinate - bound) for bound in bounds[coordinate_axis]) > tolerance:
                        return None
    origin = Vector(bounds[0][0], bounds[1][0], bounds[2][0])
    return Part.makeBox(bounds[0][1] - bounds[0][0], bounds[1][1] - bounds[1][0],
                        bounds[2][1] - bounds[2][0], origin)


def sew_faces(face_names: list, tolerance: float = 0.01,
              name: str = "Sewing", doc_name: str = None) -> dict:
    """Sew faces within an explicit positive tolerance into a shell or solid."""
    doc = _get_doc(doc_name)
    if not face_names or _finite("tolerance", tolerance) <= 0 or tolerance > 1:
        raise ValueError("face_names must be nonempty and tolerance in (0, 1] mm")
    before = []
    faces = []
    for face_name in face_names:
        source = _require_shape(_get_object(face_name, doc.Name))
        # imported geometry arrives as a shell (STEP) or a compound of faces (IGES); its faces are sewn like single ones
        if source.ShapeType not in ("Face", "Shell") and not _only_faces(source):
            raise ValueError(f"Object '{face_name}' must be one of: Face, Shell or a compound of faces")
        before.append(_shape_quality(source))
        faces.extend(source.Faces)
    sewed = Part.makeCompound(faces)
    sewed.sewShape(tolerance)
    if sewed.isNull() or not sewed.isValid():
        raise ValueError("Faces could not be sewn into a valid shape within tolerance")
    healing_mode = "native_sewing"
    if sewed.ShapeType == "Shell" and sewed.isClosed():
        sewed = Part.makeSolid(sewed)
    if not sewed.Solids:
        healed = _heal_axis_aligned_hexahedron(faces, tolerance)
        if healed is not None:
            sewed = healed
            healing_mode = "axis_aligned_planar_hexahedron"
    result = _feature_from_shape(doc, name, sewed, face_names)
    for face_name in face_names:
        _get_object(face_name, doc.Name).Visibility = False
    response = _shape_result(result)
    response.update(tolerance=tolerance, healing_mode=healing_mode,
                    before=before, after=_shape_quality(sewed))
    return response


def _quality_changed(before, after):
    for key in ("valid", "closed", "num_vertices", "num_edges", "num_wires", "num_faces", "num_shells", "num_solids"):
        if before.get(key) != after.get(key):
            return True
    return any(abs(before[key] - after[key]) > 1e-9 * max(1.0, abs(before[key])) for key in ("area", "volume"))


def repair_shape(obj_name: str, tolerance: float = 0.01,
                 max_tolerance: float = 0.1, name: str = "Repaired",
                 doc_name: str = None) -> dict:
    """Run bounded OpenCascade shape fixing on a copy of one shape.

    `changed` compares validity, topology counts, area and volume before and after; the raw kernel flag is
    reported as `native_fix_reported` because it is true even for shapes that were already valid.
    """
    doc = _get_doc(doc_name)
    source = _get_object(obj_name, doc.Name)
    if (_finite("tolerance", tolerance) <= 0 or _finite("max_tolerance", max_tolerance) < tolerance
            or max_tolerance > 1):
        raise ValueError("Require 0 < tolerance <= max_tolerance <= 1 mm")
    shape = _require_shape(source).copy()
    before = _shape_quality(shape)
    native_changed = bool(shape.fix(tolerance, tolerance, max_tolerance))
    if shape.isNull() or not shape.isValid():
        raise ValueError("Shape is not repairable within max_tolerance")
    result = _feature_from_shape(doc, name, shape, [obj_name])
    source.Visibility = False
    response = _shape_result(result)
    after = _shape_quality(shape)
    response.update(changed=_quality_changed(before, after), native_fix_reported=native_changed,
                    tolerance=tolerance, max_tolerance=max_tolerance, before=before, after=after)
    return response


# =============================================================================
# Boolean Operations
# =============================================================================


def _boolean_operands(doc_name, names, label):
    doc = _get_doc(doc_name)
    if not isinstance(names, list) or len(names) < 2:
        raise ValueError(f"{label} requires at least two objects")
    if len(set(names)) != len(names):
        raise ValueError(f"{label} operands must be distinct objects")
    objects = [_get_object(n, doc.Name) for n in names]
    for obj in objects:
        _require_shape(obj)
    return doc, objects


def _boolean_result(feature, objects, empty_message):
    """Validate a recomputed Part boolean; a result without volume or elements is not a success."""
    quality_before = {obj.Name: _shape_quality(_require_shape(obj)) for obj in objects}
    result = _shape_result(feature)
    shape = feature.Shape
    if all(obj.Shape.Solids for obj in objects):
        reference = max(abs(obj.Shape.Volume) for obj in objects)
        if not shape.Solids or abs(shape.Volume) <= 1e-9 * max(reference, 1e-12):
            raise ValueError(empty_message)
    elif not shape.Vertexes:
        raise ValueError(empty_message)
    for obj in objects:
        obj.Visibility = False
    result["quality"] = {"inputs": quality_before, "output": _shape_quality(shape)}
    return result


def boolean_fuse(obj_names: list, name: str = "Fuse", doc_name: str = None) -> dict:
    """Fuse (union) two or more distinct objects."""
    doc, objects = _boolean_operands(doc_name, obj_names, "Fuse")
    fuse = doc.addObject("Part::MultiFuse", name)
    fuse.Shapes = objects
    doc.recompute()
    return _boolean_result(fuse, objects, "Fuse produced an empty result")


def boolean_cut(base_name: str, tool_name: str, name: str = "Cut",
                doc_name: str = None) -> dict:
    """Cut tool from base (subtraction); the base must not be consumed entirely."""
    if base_name == tool_name:
        raise ValueError("Cut base and tool must be different objects")
    doc = _get_doc(doc_name)
    base = _get_object(base_name, doc.Name)
    tool = _get_object(tool_name, doc.Name)
    _require_shape(base)
    _require_shape(tool)

    cut = doc.addObject("Part::Cut", name)
    cut.Base = base
    cut.Tool = tool
    doc.recompute()
    return _boolean_result(cut, [base, tool], "Cut removed the entire base; the tool covers the whole base solid")


def boolean_common(obj_names: list, name: str = "Common",
                   doc_name: str = None) -> dict:
    """Common (intersection) of two or more distinct objects; the operands must share volume."""
    doc, objects = _boolean_operands(doc_name, obj_names, "Common")
    common = doc.addObject("Part::MultiCommon", name)
    common.Shapes = objects
    doc.recompute()
    return _boolean_result(common, objects, "Common is empty; the operands share no volume")


# =============================================================================
# Part-level Fillet & Chamfer
# =============================================================================


def _dressup_edges(doc, obj, edges, edge_filter=None):
    """Resolve edge references or an edge filter to unique 1-based indices; legacy EdgeN/int stay valid for batch steps."""
    from freecad_ai_bridge.geometry_ops import _edges_by_filter, _selection_names

    if (edges is None) == (edge_filter is None):
        raise ValueError("Provide either edges or edge_filter" + ("" if edges is None else ", not both"))
    names = (_selection_names(doc.Name, obj.Name, edges, "edge") if edge_filter is None
             else _edges_by_filter(doc.Name, obj.Name, edge_filter))
    indices = []
    for edge in names:
        if type(edge) is int and edge >= 1:
            indices.append(edge)
        elif isinstance(edge, str) and re.fullmatch(r"Edge[1-9][0-9]*", edge):
            indices.append(int(edge[4:]))
        else:
            raise ValueError(f"Invalid edge reference {edge!r}; use revision-checked selections")
    if len(set(indices)) != len(indices):
        raise ValueError("edges must not contain duplicates")
    count = len(obj.Shape.Edges)
    for index in indices:
        if index > count:
            raise ValueError(f"Edge{index} does not exist on '{obj.Name}' ({count} edges)")
    return indices


def _dressup_effect(feature, base, hint):
    result = _shape_result(feature, hint)
    if base.Shape.Solids and abs(feature.Shape.Volume - base.Shape.Volume) <= max(
            1e-9, 1e-9 * abs(base.Shape.Volume)):
        raise ValueError(f"'{feature.Name}' had no effect on the solid; {hint}")
    return result


def part_fillet(obj_name: str, edges: list = None, radius: float = None,
                name: str = "Fillet", doc_name: str = None, edge_filter: dict = None, radius_end: float = None) -> dict:
    """Add a fillet (constant radius, or radius to radius_end along each edge) to edges of a Part object (parametric Part::Fillet).

    Args:
        obj_name: Object name
        edges: Revision-checked edge selections (batch steps may use legacy EdgeN names or 1-based integers)
        radius: Fillet radius in mm, greater than 0
        edge_filter: Alternative to edges: {'filters', 'expected_count'} (docs/EDGE_FILTER.md)
    """
    radius = _positive("radius", radius)
    radius_end = radius if radius_end is None else _positive("radius_end", radius_end)
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc.Name)
    _require_shape(obj)
    indices = _dressup_edges(doc, obj, edges, edge_filter)

    fillet = doc.addObject("Part::Fillet", name)
    fillet.Base = obj
    fillet.Edges = [(index, radius, radius_end) for index in indices]
    doc.recompute()

    result = _dressup_effect(fillet, obj, f"radius {radius:g} mm may be too large for the selected edges")
    obj.Visibility = False
    return {**result, "selected_edges": [f"Edge{index}" for index in indices]}


def part_chamfer(obj_name: str, edges: list = None, size: float = None,
                 name: str = "Chamfer", doc_name: str = None, edge_filter: dict = None) -> dict:
    """Add an equal-distance chamfer to edges of a Part object (parametric Part::Chamfer)."""
    size = _positive("size", size)
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc.Name)
    _require_shape(obj)
    indices = _dressup_edges(doc, obj, edges, edge_filter)

    chamfer = doc.addObject("Part::Chamfer", name)
    chamfer.Base = obj
    chamfer.Edges = [(index, size, size) for index in indices]
    doc.recompute()

    result = _dressup_effect(chamfer, obj, f"chamfer size {size:g} mm may be too large for the selected edges")
    obj.Visibility = False
    return {**result, "selected_edges": [f"Edge{index}" for index in indices]}


# =============================================================================
# Transform Operations
# =============================================================================


def _placement_state(obj):
    placement = obj.Placement
    return {"position": [placement.Base.x, placement.Base.y, placement.Base.z],
            "quaternion": [float(value) for value in placement.Rotation.Q]}


def set_placement(obj_name: str, x: float = None, y: float = None, z: float = None,
                  rx: float = None, ry: float = None, rz: float = None,
                  doc_name: str = None) -> dict:
    """Set position and rotation of an object; omitted values keep their current value.

    Args:
        rx, ry, rz: X/Y/Z rotation angles in degrees, applied X then Y then Z
    """
    values = [None if value is None else _finite(label, value) for label, value in
              (("x", x), ("y", y), ("z", z), ("rx", rx), ("ry", ry), ("rz", rz))]
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc_name)

    base = obj.Placement.Base
    position = [old if new is None else new for new, old in zip(values[:3], (base.x, base.y, base.z))]
    rotation = obj.Placement.Rotation
    if any(value is not None for value in values[3:]):
        yaw, pitch, roll = rotation.toEuler()
        rx, ry, rz = (old if new is None else new for new, old in zip(values[3:], (roll, pitch, yaw)))
        rotation = Rotation(rz, ry, rx)
    obj.Placement = Placement(Vector(*position), rotation)
    doc.recompute()
    return {"name": obj.Name, "placement": str(obj.Placement), **_placement_state(obj)}


def move_object(obj_name: str, dx: float = 0, dy: float = 0, dz: float = 0,
                doc_name: str = None) -> dict:
    """Move an object by a relative offset."""
    offset = Vector(*(_finite(label, value) for label, value in (("dx", dx), ("dy", dy), ("dz", dz))))
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc_name)

    obj.Placement.Base = obj.Placement.Base + offset
    doc.recompute()
    return {"name": obj.Name, "position": {"x": obj.Placement.Base.x, "y": obj.Placement.Base.y, "z": obj.Placement.Base.z}}


def rotate_object(obj_name: str, axis_x: float = 0, axis_y: float = 0,
                  axis_z: float = 1, angle: float = 0,
                  doc_name: str = None) -> dict:
    """Rotate an object about its own placement origin around a parent-frame axis.

    Args:
        axis_x, axis_y, axis_z: Nonzero rotation axis vector
        angle: Rotation angle in degrees, applied after the existing rotation
    """
    axis = Vector(_finite("axis_x", axis_x), _finite("axis_y", axis_y), _finite("axis_z", axis_z))
    if axis.Length <= 0:
        raise ValueError("Rotation axis must be non-zero")
    _finite("angle", angle)
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc_name)

    rot = Rotation(axis, angle)
    obj.Placement.Rotation = rot.multiply(obj.Placement.Rotation)
    doc.recompute()
    return {"name": obj.Name, "rotation": str(obj.Placement.Rotation), **_placement_state(obj)}


def scale_object(obj_name: str, factor: float, name: str = None,
                 doc_name: str = None) -> dict:
    """Scale an object uniformly about the global origin (creates an independent copy); 0 < factor <= 1e6."""
    if not 0 < _finite("factor", factor) <= _MAX_SCALE:
        raise ValueError(f"factor must be greater than 0 and at most {_MAX_SCALE:g}")
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc_name)
    shape = _require_shape(obj)

    if not name:
        name = f"{obj.Name}_Scaled"

    scaled_shape = shape.copy()
    scaled_shape.scale(factor)

    new_obj = doc.addObject("Part::Feature", name)
    new_obj.Shape = scaled_shape
    doc.recompute()

    return _shape_result(new_obj)


def mirror_object(obj_name: str, plane: str = "XY", name: str = None,
                  doc_name: str = None) -> dict:
    """Mirror an object across a global coordinate plane through the origin (parametric Part::Mirroring).

    Args:
        plane: 'XY', 'XZ', or 'YZ' (case-insensitive)
    """
    plane_map = {
        "XY": Vector(0, 0, 1),
        "XZ": Vector(0, 1, 0),
        "YZ": Vector(1, 0, 0),
    }
    if not isinstance(plane, str) or plane.upper() not in plane_map:
        raise ValueError("plane must be XY, XZ, or YZ")
    doc = _get_doc(doc_name)
    obj = _get_object(obj_name, doc_name)
    _require_shape(obj)

    if not name:
        name = f"{obj.Name}_Mirrored"

    mirror_obj = doc.addObject("Part::Mirroring", name)
    mirror_obj.Source = obj
    mirror_obj.Normal = plane_map[plane.upper()]
    doc.recompute()

    return _shape_result(mirror_obj)


SURFACE_KINDS = ("filling", "geom_fill", "sections", "extend", "trim", "blend", "untrim", "points", "fit")
SURFACE_FILL_TYPES = ("Stretched", "Coons", "Curved")


def _side_curve(first, second, order):
    """A smooth curve from the end of one edge to the end of another, continuing the faces they border.

    first and second are (point, direction out of the face, face). For G2 the curve also takes over the curvature the
    face has in that direction; else the filling cannot be curvature continuous at the corners.
    """
    (start, out_start, face_start), (end, out_end, face_end) = first, second
    span = start.distanceToPoint(end)
    if span < 1e-6:
        return None
    curve = Part.BezierCurve()
    if order == 1:
        curve.setPoles([start, start + out_start * (span / 3), end + out_end * (span / 3), end])
        return curve.toShape()
    handle = span / 5

    def third(point, out, face):
        normal = face.normalAt(*face.Surface.parameter(point))
        step = span * 0.001
        near = face.Surface.value(*face.Surface.parameter(point - out * step))
        bend = 2 * (near - point).dot(normal) / step ** 2       # normal curvature of the face along out
        return point + out * (2 * handle) + normal * (1.25 * bend * handle ** 2)

    curve.setPoles([start, start + out_start * handle, third(start, out_start, face_start),
                    third(end, out_end, face_end), end + out_end * handle, end])
    return curve.toShape()


_BLEND_SAMPLES = (64, 128, 256, 512)   # sections across; more until the edges are met closely enough to be sewn


def _leaving_sign(face, edge, length):
    """+1 or -1 so that sign * (edge tangent x face normal) points out of the face, the same way along the whole edge."""
    for fraction in (0.5, 0.25, 0.75, 0.1):
        parameter = edge.getParameterByLength(edge.Length * fraction)
        point = edge.valueAt(parameter)
        direction = edge.tangentAt(parameter).cross(face.normalAt(*face.Surface.parameter(point)))
        direction.normalize()
        step = length * 0.001
        inward = face.distToShape(Part.Vertex(point - direction * step))[0]
        outward = face.distToShape(Part.Vertex(point + direction * step))[0]
        if abs(inward - outward) > step * 0.1:
            return 1.0 if outward > inward else -1.0
    raise ValueError("Cannot tell which side of the edge the face is on")


def _cross_sample(face, edge, sign, fraction):
    """(point, direction out of the face) at a fraction of the edge length."""
    parameter = edge.getParameterByLength(edge.Length * fraction)
    point = edge.valueAt(parameter)
    direction = edge.tangentAt(parameter).cross(face.normalAt(*face.Surface.parameter(point))) * sign
    direction.normalize()
    return point, direction


def _pairing(edges, closed):
    """The running direction and start of the second edge that give the shortest connections to the first."""
    count = _BLEND_SAMPLES[0]
    points = [[edge.valueAt(edge.getParameterByLength(edge.Length * index / count)) for index in range(count + (not closed))]
              for edge in edges]
    if not closed:
        straight = points[0][0].distanceToPoint(points[1][0]) + points[0][-1].distanceToPoint(points[1][-1])
        crossed = points[0][0].distanceToPoint(points[1][-1]) + points[0][-1].distanceToPoint(points[1][0])
        return (1, 0) if straight <= crossed else (-1, 0)
    return min(((turn, shift) for turn in (1, -1) for shift in range(count)),
               key=lambda pair: sum(points[0][index].distanceToPoint(points[1][(pair[1] + pair[0] * index) % count]) ** 2
                                    for index in range(count)))


def _cross_surface(rows, closed):
    """The B-spline surface whose sections across are the given Bezier curves (rows of poles, one row per sample)."""
    count = len(rows) - 1
    parameters = [index / count for index in range(count + 1)]
    columns = []
    for column in range(len(rows[0])):
        curve = Part.BSplineCurve()
        points = [row[column] for row in rows]
        if closed:
            curve.interpolate(Points=points[:count], Parameters=parameters, PeriodicFlag=True)   # the last repeats
        else:
            curve.interpolate(Points=points, Parameters=parameters)
        columns.append(curve)
    degree = len(rows[0]) - 1
    surface = Part.BSplineSurface()
    surface.buildFromPolesMultsKnots(
        [[column.getPole(index) for column in columns] for index in range(1, columns[0].NbPoles + 1)],
        columns[0].getMultiplicities(), [degree + 1, degree + 1], columns[0].getKnots(), [0.0, 1.0],
        closed, False, columns[0].Degree, degree)
    return surface


def _normal_curvature(surface, u, v, direction):
    """Curvature of a surface in the given tangent direction, signed along its own normal."""
    du, dv = surface.getDN(u, v, 1, 0), surface.getDN(u, v, 0, 1)
    normal = du.cross(dv)
    normal.normalize()
    e, f, g = du.dot(du), du.dot(dv), dv.dot(dv)
    a, b = direction.dot(du), direction.dot(dv)
    x, y = (a * g - b * f) / (e * g - f * f), (b * e - a * f) / (e * g - f * f)
    second = (surface.getDN(u, v, 2, 0).dot(normal) * x * x + 2 * surface.getDN(u, v, 1, 1).dot(normal) * x * y
              + surface.getDN(u, v, 0, 2).dot(normal) * y * y)
    return second / (e * x * x + 2 * f * x * y + g * y * y), normal


def _blend_errors(surface, faces, edges, order):
    """Largest gap, angle and curvature difference between the patch and both faces, between the sample points."""
    gap = angle = curvature = 0.0
    for index in range(_BLEND_SAMPLES[0]):
        u = (index + 0.5) / _BLEND_SAMPLES[0]
        for side, (face, edge) in enumerate(zip(faces, edges)):
            point = surface.value(u, float(side))
            gap = max(gap, Part.Vertex(point).distToShape(edge)[0])
            normal = face.normalAt(*face.Surface.parameter(point))
            own = surface.getDN(u, float(side), 1, 0).cross(surface.getDN(u, float(side), 0, 1))
            own.normalize()
            angle = max(angle, math.acos(min(1.0, abs(own.dot(normal)))))
            if order == 2:
                across = surface.getDN(u, float(side), 0, 1)
                across = across - normal * across.dot(normal)
                across.normalize()
                mine, own = _normal_curvature(surface, u, float(side), across)
                parameters = face.Surface.parameter(point)
                theirs, facing = _normal_curvature(face.Surface, *parameters, across) \
                    if hasattr(face.Surface, "getDN") else (0.0, normal)
                curvature = max(curvature, abs(mine - theirs * (1 if own.dot(facing) > 0 else -1)))
    return gap, angle, curvature


def _blend_patch(doc, sources, order, name):
    """Transition surface between one edge of each of two faces, tangent or curvature continuous to both.

    Built from cross curves: at 64 places along the edges a curve leaves one face and enters the other. Open edges and
    closed ones (a round boss on a plate) work the same way.
    """
    links = _surface_links(doc, [{key: value for key, value in source.items() if key != "faces"} for source in sources],
                           "edge", 2, 2, "blend")
    if [len(edges) for _obj, edges in links] != [1, 1]:
        raise ValueError("blend needs two sources with one edge each")
    support = _tangent_faces(links, [source.get("faces") for source in sources])
    edges = [obj.Shape.Edges[int(names[0][4:]) - 1] for obj, names in links]
    faces = [obj.Shape.Faces[int(face[4:]) - 1] for (obj, _names), face in zip(links, support)]
    closed = [edge.isClosed() for edge in edges]
    if closed[0] != closed[1]:
        raise ValueError("A closed edge can only be blended with another closed edge")
    closed = closed[0]
    turn, shift = _pairing(edges, closed)
    span = edges[0].valueAt(edges[0].FirstParameter).distanceToPoint(edges[1].valueAt(edges[1].FirstParameter))
    signs = [_leaving_sign(face, edge, max(edge.Length, span)) for face, edge in zip(faces, edges)]
    for count in _BLEND_SAMPLES:
        rows = []
        for index in range(count + 1):
            fraction = index / count
            if closed:
                start_at = shift / _BLEND_SAMPLES[0]
                other = (start_at + turn * fraction) % 1.0
                fraction = fraction % 1.0
            else:
                other = fraction if turn == 1 else 1 - fraction
            (start, out_start), (end, out_end) = (_cross_sample(face, edge, sign, value) for face, edge, sign, value
                                                  in zip(faces, edges, signs, (fraction, other)))
            curve = _side_curve((start, out_start, faces[0]), (end, out_end, faces[1]), order)
            if curve is None:
                raise ValueError("The two edges touch; use filling for a corner")
            rows.append(curve.Curve.getPoles())
        surface = _cross_surface(rows, closed)
        miss = max(Part.Vertex(surface.value((index + 0.5) / count, float(side))).distToShape(edge)[0]
                   for index in range(count) for side, edge in enumerate(edges))
        if miss < 2e-6:
            break
    patch = surface.toShape()
    gap, angle, curvature = _blend_errors(surface, faces, edges, order)
    previous = None
    for index in range(_BLEND_SAMPLES[0] + 1):   # a fold turns the surface normal over, along or across
        normals = [surface.normal(index / _BLEND_SAMPLES[0], step / 16) for step in range(17)]
        if (any(one.dot(other) < 0 for one, other in zip(normals, normals[1:]))
                or previous and any(one.dot(other) < 0 for one, other in zip(previous, normals))):
            raise ValueError("No transition surface fits between these edges: it would fold over itself; check which "
                             "faces the edges belong to")
        previous = normals
    measured = SimpleNamespace(G0Error=lambda: gap, G1Error=lambda: angle, G2Error=lambda: curvature)
    return links, patch, measured


def _patch_fits(patch, filling, order):
    return not (patch.isNull() or not patch.isValid() or filling.G0Error() > 0.01 or filling.G1Error() > 0.02
                or (order == 2 and filling.G2Error() > 0.1))


def _checked_patch(doc, patch, filling, order, links, name, kind):
    gap, angle = filling.G0Error(), filling.G1Error()
    curvature = filling.G2Error() if order == 2 else 0.0
    if not _patch_fits(patch, filling, order):
        raise ValueError(f"No G{order} surface fits these edges (gap {gap:.3g} mm, angle {angle:.3g} rad, "
                         f"curvature {curvature:.3g})")
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = patch
    if kind == "filling":
        for obj, _edges in links:
            obj.Visibility = False
    doc.recompute()
    result = _shape_result(feature)
    result.update(area=feature.Shape.Area, kind=kind, continuity=f"G{order}", tangent_error_rad=angle, gap_mm=gap)
    if order == 2:
        result["curvature_error"] = curvature
    return result


def _untrim(doc, sources, name):
    """The underlying surface of a face in its full parameter rectangle: holes and cut outlines are gone."""
    links = _surface_links(doc, sources, "face", 1, 1, "untrim")
    if len(links[0][1]) != 1:
        raise ValueError("untrim needs exactly one face")
    source = links[0][0]
    face = source.Shape.Faces[int(links[0][1][0][4:]) - 1]
    patch = face.Surface.toShape(*face.ParameterRange)
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = patch
    source.Visibility = False
    doc.recompute()
    result = _shape_result(feature)
    result.update(area=feature.Shape.Area, kind="untrim", area_before=face.Area)
    return result


def _tangent_patch(doc, sources, name, order=1):
    """A patch that continues the neighbouring faces smoothly (OCC filling; the native feature cannot). Fixed copy."""
    if not isinstance(sources, list):
        raise ValueError("filling needs 1..16 sources")
    sources = [dict(source) if isinstance(source, dict) else source for source in sources]
    neighbours = [source.pop("faces", None) if isinstance(source, dict) else None for source in sources]
    links = _surface_links(doc, sources, "edge", 1, 16, "filling")
    support = iter(_tangent_faces(links, neighbours))
    try:
        filling = Part.BRepOffsetAPI.MakeFilling()
        if order == 2:
            filling.setResolParam(NbPtsOnCur=30, NbIter=4)
            filling.setApproxParam(MaxDegree=10, MaxSegments=20)
        for obj, edges in links:
            for edge_name in edges:
                face = obj.Shape.Faces[int(next(support)[4:]) - 1]
                filling.add(obj.Shape.Edges[int(edge_name[4:]) - 1], face, order)
        filling.build()
        patch = filling.shape()
    except Exception as error:
        raise ValueError(f"No tangent patch fits these edges ({error})") from error
    result = _checked_patch(doc, patch, filling, order, links, name, "filling")
    from freecad_ai_bridge import recipes

    support = iter(_tangent_faces(links, neighbours))
    marks = [recipes.blend_mark(obj, edge_name, next(support)) for obj, edges in links for edge_name in edges]
    recipes.record(doc.getObject(result["name"]), "tangent_filling", {"continuity": f"G{order}"}, extra={"edges": marks})
    return result


def _tangent_faces(links, neighbours):
    """For every boundary edge the face the patch continues smoothly: given explicitly or the only one at that edge."""
    support = []
    for (obj, edges), given in zip(links, neighbours):
        shape = obj.Shape
        if given is not None and len(given) != len(edges):
            raise ValueError(f"faces of '{obj.Name}' must name one face per edge")
        for index, edge_name in enumerate(edges):
            edge = shape.Edges[int(edge_name[4:]) - 1]
            touching = [f"Face{number + 1}" for number, face in enumerate(shape.Faces)
                        if any(edge.isSame(other) for other in face.Edges)]
            chosen = given[index] if given is not None else (touching[0] if len(touching) == 1 else None)
            if chosen not in touching:
                raise ValueError(f"tangent: name the face next to {edge_name} of '{obj.Name}' in faces (one of {touching})")
            support.append(chosen)
    return support


def _cutting_shape(cutter, shape, direction):
    """What the surface is split with: the tool itself, or its curves swept both ways along direction (projection)."""
    if direction is None:
        return Part.makeCompound(cutter.Faces) if cutter.Faces else cutter
    vector = Vector(*(_finite("direction", value) for value in direction))
    if vector.Length < 1e-9:
        raise ValueError("direction must not be zero")
    vector.normalize()
    if cutter.Faces or not cutter.Edges:
        raise ValueError("With direction the second source gives curves to project: a sketch, a wire or edges")
    box = shape.BoundBox
    box.add(cutter.BoundBox)
    reach = 2 * box.DiagonalLength + 1
    walls = []
    for group in Part.sortEdges(cutter.Edges):
        wire = Part.Wire(group).copy()
        wire.translate(vector * -reach)
        walls.append(wire.extrude(vector * (2 * reach)))
    return Part.makeCompound(walls)


def _trim_pieces(shape, cutting, point, what):
    """The faces of shape that stay: the one next to point and everything reached from it without crossing the cut."""
    from BOPTools import SplitAPI

    if len(shape.Faces) > 1:
        shape = Part.makeCompound(shape.Faces).copy()
        shape.sewShape()
    pieces = SplitAPI.slice(shape, [cutting], "Split").Faces
    if not pieces:
        raise ValueError(f"The cutting shape does not divide the {what}")

    def open_edge(edge):
        if edge.Degenerated:
            return False
        middle = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
        return Part.Vertex(middle).distToShape(cutting)[0] > 1e-5

    edges = [[edge for edge in face.Edges if open_edge(edge)] for face in pieces]
    near = Part.Vertex(point)
    kept = {min(range(len(pieces)), key=lambda index: pieces[index].distToShape(near)[0])}
    waiting = list(kept)
    while waiting:
        current = waiting.pop()
        for index in range(len(pieces)):
            if index not in kept and any(one.isSame(other) for one in edges[current] for other in edges[index]):
                kept.add(index)
                waiting.append(index)
    if len(kept) == len(pieces):
        raise ValueError(f"The cutting shape does not divide the {what}")
    return [pieces[index] for index in sorted(kept)], len(pieces)


def _trim_surface(doc, sources, keep, name, direction=None, keep_tool=None):
    """Cut a surface and keep the part connected to the point keep; with keep_tool trim both and sew them (fixed copy)."""
    if not isinstance(sources, list) or len(sources) != 2 or any(set(source) != {"obj_name"} for source in sources):
        raise ValueError("trim needs exactly two sources: {obj_name} of the surface, then {obj_name} of the cutting shape")
    for label, value in (("keep", keep), ("keep_tool", keep_tool)):
        if (value is not None or label == "keep") and (not isinstance(value, list) or len(value) != 3):
            raise ValueError(f"{label} must be [x, y, z]")
    if direction is not None and keep_tool is not None:
        raise ValueError("keep_tool trims two surfaces against each other; it cannot be combined with direction")
    point = Vector(*(_finite("keep", value) for value in keep))
    surface, tool = (_get_object(source["obj_name"], doc.Name) for source in sources)
    shape, cutter = _require_shape(surface), _require_shape(tool)
    if shape.Solids or not shape.Faces:
        raise ValueError("trim works on a face or shell; use part_split or a boolean cut for solids")
    faces, count = _trim_pieces(shape, _cutting_shape(cutter, shape, direction), point, "surface")
    result_shape = Part.makeShell(faces) if len(faces) > 1 else faces[0]
    if keep_tool is not None:
        if cutter.Solids or not cutter.Faces:
            raise ValueError("keep_tool needs a face or shell as the second source")
        other, _count = _trim_pieces(cutter, _cutting_shape(shape, cutter, None),
                                     Vector(*(_finite("keep_tool", value) for value in keep_tool)), "second surface")
        joined = Part.makeCompound(faces + other)
        joined.sewShape()
        if len(joined.Shells) != 1 or len(joined.Shells[0].Faces) != len(faces) + len(other):
            raise ValueError("The two kept parts do not meet along the cut; check the points keep and keep_tool")
        result_shape = joined.Shells[0]
        faces = result_shape.Faces
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = result_shape
    surface.Visibility = False
    tool.Visibility = False
    doc.recompute()
    from freecad_ai_bridge import recipes

    arguments = {"sources": sources, "keep": keep}
    arguments.update({key: value for key, value in (("direction", direction), ("keep_tool", keep_tool)) if value is not None})
    recipes.record(feature, "trim", arguments)
    result = _shape_result(feature)
    result.update(area=feature.Shape.Area, kind="trim", pieces=count, faces=len(faces))
    return result


def _points_surface(doc, points, thickness, name):
    """A smooth B-spline surface through a grid of points, optionally thickened to a solid; editable with regenerate."""
    from freecad_ai_bridge import surface_tools

    if thickness is not None:
        thickness = _finite("thickness", thickness)
    shape, surface, miss = surface_tools.grid_surface(points)
    result = _freeform_feature(doc, name, shape, thickness, "points", {"points": points, "thickness": thickness}, surface)
    result["max_point_distance_mm"] = miss
    return result


def _fit_surface(doc, sources, tolerance, direction, thickness, name):
    """A surface fitted to scanned points, with its measured deviation; editable with regenerate."""
    from freecad_ai_bridge import surface_tools

    shape, surface, report, objects = surface_tools.fit_surface(doc, sources, tolerance, direction)
    arguments = {"sources": sources, "tolerance": tolerance, "direction": direction, "thickness": thickness}
    result = _freeform_feature(doc, name, shape, thickness, "fit", arguments, surface)
    result.update(report)
    for obj in objects:
        obj.Visibility = False
    return result


def _freeform_feature(doc, name, shape, thickness, kind, arguments, surface):
    from freecad_ai_bridge import recipes, surface_tools

    if thickness is not None:
        shape = surface_tools.thicken(shape, thickness)
    feature = doc.addObject("Part::Feature", name)
    feature.Shape = shape
    recipes.record(feature, kind, arguments, extra={"control": surface_tools.surface_control(surface)})
    doc.recompute()
    result = _shape_result(feature)
    result.update(kind=kind, area=feature.Shape.Area)
    if thickness is not None:
        result["volume"] = feature.Shape.Volume
    return result


def _surface_links(doc, sources, element, minimum, maximum, label):
    """Resolve [{obj_name, edges|face}] to [(object, (subelement, ...))] with index checks; at most maximum entries."""
    if not isinstance(sources, list) or not minimum <= len(sources) <= maximum:
        raise ValueError(f"{label} needs {minimum}..{maximum} sources")
    from freecad_ai_bridge.geometry_ops import _selection_names

    key = "edges" if element == "edge" else "faces"
    links, seen = [], set()
    for source in sources:
        if not isinstance(source, dict) or set(source) != {"obj_name", key}:
            raise ValueError(f"Each source needs exactly obj_name and {key}")
        obj = _get_object(source["obj_name"], doc.Name)
        shape = _require_shape(obj)
        names = [str(item) for item in _selection_names(doc.Name, obj.Name, source[key], element)]
        count = len(shape.Edges if element == "edge" else shape.Faces)
        for item in names:
            digits = "".join(filter(str.isdigit, item))
            prefix = "Edge" if element == "edge" else "Face"
            if not item.startswith(prefix) or not digits or not 1 <= int(digits) <= count:
                raise ValueError(f"{element.capitalize()} '{item}' of '{obj.Name}' does not exist")
            if (obj.Name, item) in seen:
                raise ValueError(f"{item} of '{obj.Name}' is listed twice")
            seen.add((obj.Name, item))
        links.append((obj, tuple(names)))
    return links


def create_surface(kind: str, sources: list, fill_type: str = "Stretched", extend_ratio: float = 0.0,
                   name: str = "Surface", doc_name: str = None, tangent: bool = False, keep: list = None,
                   continuity: str = None, points: list = None, thickness: float = None, guides: list = None,
                   tolerance: float = None, direction: list = None, keep_tool: list = None) -> dict:
    """Create a native Surface workbench face (filling, geom_fill, sections), extend a face, or trim a surface."""
    doc = _get_doc(doc_name)
    if kind not in SURFACE_KINDS:
        raise ValueError(f"kind must be one of {SURFACE_KINDS}")
    if fill_type not in SURFACE_FILL_TYPES:
        raise ValueError(f"fill_type must be one of {SURFACE_FILL_TYPES}")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("A feature name is required")
    if isinstance(extend_ratio, bool) or not isinstance(extend_ratio, (int, float)) or not 0 <= extend_ratio <= 5:
        raise ValueError("extend_ratio must be a number within 0..5")
    if kind == "extend" and not extend_ratio > 0:
        raise ValueError("kind 'extend' needs extend_ratio > 0 (fraction of the face size added on every side)")
    if kind != "extend" and extend_ratio:
        raise ValueError("extend_ratio is only used with kind 'extend'")
    if kind != "geom_fill" and fill_type != "Stretched":
        raise ValueError("fill_type is only used with kind 'geom_fill'")
    if tangent and kind != "filling":
        raise ValueError("tangent is only used with kind 'filling'")
    if continuity not in (None, "G1", "G2") or (continuity is not None and not (kind == "blend" or tangent)):
        raise ValueError("continuity is 'G1' or 'G2', for kind 'blend' or a tangent filling")
    order = 2 if continuity == "G2" else 1
    if guides is not None and (kind != "filling" or tangent):
        raise ValueError("guides are only used with kind 'filling' without tangent")
    if (points is not None) != (kind == "points"):
        raise ValueError("points (a grid of [x, y, z]) is used exactly with kind 'points'")
    if thickness is not None and kind not in ("points", "fit"):
        raise ValueError("thickness is only used with kind 'points' or 'fit'")
    if tolerance is not None and kind != "fit":
        raise ValueError("tolerance is only used with kind 'fit'")
    if direction is not None and kind not in ("fit", "trim"):
        raise ValueError("direction is only used with kind 'fit' or 'trim'")
    if keep_tool is not None and kind != "trim":
        raise ValueError("keep_tool is only used with kind 'trim'")
    if kind == "fit":
        return _fit_surface(doc, sources, tolerance, direction, thickness, name)
    if kind == "points":
        if sources:
            raise ValueError("kind 'points' takes no sources")
        return _points_surface(doc, points, thickness, name)
    if kind == "untrim":
        return _untrim(doc, sources, name)
    if kind == "blend":
        if not isinstance(sources, list) or len(sources) != 2:
            raise ValueError("blend needs two sources: {obj_name, edges: [edge], faces: [face]} each")
        links, patch, filling = _blend_patch(doc, sources, order, name)
        support = _tangent_faces(links, [source.get("faces") for source in sources])
        result = _checked_patch(doc, patch, filling, order, links, name, "blend")
        from freecad_ai_bridge import recipes

        edges = [recipes.blend_mark(obj, names[0], face) for (obj, names), face in zip(links, support)]
        recipes.record(doc.getObject(result["name"]), "blend", {"sources": sources, "continuity": f"G{order}"},
                       extra={"edges": edges})
        return result
    if (keep is not None) != (kind == "trim"):
        raise ValueError("keep (a point on the piece that stays) is used exactly with kind 'trim'")
    if kind == "trim":
        return _trim_surface(doc, sources, keep, name, direction, keep_tool)
    if tangent:
        return _tangent_patch(doc, sources, name, order)
    if kind == "extend":
        links = _surface_links(doc, sources, "face", 1, 1, "extend")
        if len(links[0][1]) != 1:
            raise ValueError("extend needs exactly one face")
        feature = doc.addObject("Surface::Extend", name)
        feature.Face = (links[0][0], list(links[0][1]))
        for side in ("UNeg", "UPos", "VNeg", "VPos"):
            setattr(feature, "Extend" + side, float(extend_ratio))
    elif kind == "filling":
        links = _surface_links(doc, sources, "edge", 1, 16, "filling")
        guide_links = [] if guides is None else _surface_links(doc, guides, "edge", 1, 16, "guides")
        boundary = {(obj.Name, item) for obj, items in links for item in items}
        if any((obj.Name, item) in boundary for obj, items in guide_links for item in items):
            raise ValueError("A guide edge must not also be a boundary edge")
        feature = doc.addObject("Surface::Filling", name)
        feature.BoundaryEdges = links
        if guide_links:
            feature.UnboundEdges = guide_links
    elif kind == "geom_fill":
        links = _surface_links(doc, sources, "edge", 1, 4, "geom_fill")
        if sum(len(item[1]) for item in links) not in (3, 4):
            raise ValueError("geom_fill needs 3 or 4 boundary edges in total")
        feature = doc.addObject("Surface::GeomFillSurface", name)
        feature.BoundaryList = [(obj, (edge,)) for obj, edges in links for edge in edges]
        feature.FillType = fill_type
    else:
        links = _surface_links(doc, sources, "edge", 1, 32, "sections")
        flat = [(obj, (edge,)) for obj, edges in links for edge in edges]
        if len(flat) < 2:
            raise ValueError("sections needs at least two curves")
        feature = doc.addObject("Surface::Sections", name)
        feature.NSections = flat
    measured = None
    try:
        doc.recompute()
        result = _shape_result(feature, "check that the boundary edges form a closed, connected loop (or the section curves are compatible)")
        if kind == "filling" and guides is not None:
            from freecad_ai_bridge import freeform_forms

            measured = freeform_forms.check_guides(feature.Shape, guide_links)
    except Exception as error:
        doc.removeObject(feature.Name)
        doc.recompute()
        raise ValueError(str(error)) from error
    result["area"] = feature.Shape.Area
    result["kind"] = kind
    if measured is not None:
        result["guide_check_mm"] = measured
        links = links + guide_links
    for obj, _ in links:
        obj.Visibility = False
    return result
