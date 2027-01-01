"""Part module operations running inside FreeCAD.

Provides primitive creation, boolean operations, and transforms.
"""

import math

import Part
from FreeCAD import Vector, Rotation, Placement
from freecad_ai_bridge.part_support import (
    _ALIGN_X,
    _ALIGN_Y,
    _MAX_HELIX_ANGLE,
    _MAX_HELIX_TURNS,
    _MAX_LINES,
    _MAX_SCALE,
    _MAX_TEXT,
    _SWEEP_TRANSITIONS,
    _blend_patch,
    _boolean_operands,
    _boolean_result,
    _bounding_box,
    _bundled_font,
    _checked_patch,
    _dressup_edges,
    _dressup_effect,
    _editable_lettering,
    _editable_target,
    _explicit_font,
    _feature_from_shape,
    _finite,
    _fit_surface,
    _get_doc,
    _get_object,
    _guided,
    _heal_axis_aligned_hexahedron,
    _only_faces,
    _placement_state,
    _points_surface,
    _positive,
    _quality_changed,
    _require_extent,
    _require_shape,
    _shape_quality,
    _shape_result,
    _surface_links,
    _tangent_continuous,
    _tangent_faces,
    _tangent_patch,
    _text_lines,
    _text_profile,
    _trim_surface,
    _untrim,
)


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
