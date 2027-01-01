"""Internal helpers of bim_ops; the public operations stay there."""

import math
import FreeCAD
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _object, _reference


MAX_COORDINATE = 1e9      # mm


MAX_LENGTH = 1e8          # mm


MIN_LENGTH = 1e-3         # mm; thinner or lower walls collapse in the kernel tolerance


MAX_POINTS = 64


_HOST_KINDS = ("wall", "structure")


_OPENING_FRAME = (50, 50, 0, 100, 50, 0, 50)  # h1, h2, h3, w1, w2, o1, o2 defaults of the native presets


_IFC_OF_KIND = {"building": "Building", "level": "Building Storey"}


_PARENT_KINDS = {"project": (), "site": ("project",), "building": ("site", "project"), "level": ("building",)}


def _arch():
    try:
        import Arch
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"The Arch/BIM module is not available in this FreeCAD: {error}") from error
    return Arch


def _arch_runtime() -> dict:
    """Availability of Arch and IfcOpenShell for get_capabilities; never raises."""
    info = {"arch_available": False, "ifcopenshell_version": None}
    try:
        import Arch  # noqa: F401
        info["arch_available"] = True
        info["make_functions"] = sum(1 for name in dir(Arch) if name.startswith("make"))
    except ImportError as error:
        info["arch_error"] = str(error)
    try:
        import ifcopenshell
        info["ifcopenshell_version"] = str(ifcopenshell.version)
    except Exception:  # missing or broken optional module
        pass
    return info


def _number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise BridgeError("invalid_arguments", f"{label} requires a finite number")
    return float(value)


def _length(value, label):
    value = _number(value, label)
    if not MIN_LENGTH <= value <= MAX_LENGTH:
        raise BridgeError("invalid_arguments", f"{label} must be between {MIN_LENGTH:g} and {MAX_LENGTH:g} mm")
    return value


def _vector(value, label):
    if not isinstance(value, list) or len(value) != 3:
        raise BridgeError("invalid_arguments", f"{label} requires three components")
    components = [_number(component, label) for component in value]
    if any(abs(component) > MAX_COORDINATE for component in components):
        raise BridgeError("invalid_arguments", f"{label} components must not exceed {MAX_COORDINATE:g} mm")
    return FreeCAD.Vector(*components)


def _name(value, label="name"):
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise BridgeError("invalid_arguments", f"{label} requires 1..128 characters")
    return value


def _kind(obj):
    """Semantic kind of an Arch object, or None for non-BIM objects."""
    mark = getattr(obj, "MCPBimKind", "")
    if mark in SPECIALIST_KINDS:
        return mark
    proxy = getattr(getattr(obj, "Proxy", None), "Type", None)
    if proxy in ("Axis", "AxisSystem", "Grid", "SectionPlane", "Schedule"):  # carry no IfcType property
        return {"Axis": "axis", "AxisSystem": "axis_system", "Grid": "grid", "SectionPlane": "section_plane",
                "Schedule": "schedule"}[proxy]
    if "IfcType" not in obj.PropertiesList:
        return None
    if proxy == "Pipe" and getattr(obj, "MCPBimKind", "") == "railing":
        return "railing"  # native railings are Pipe objects; the MCP mark tells them from ordinary pipes
    if proxy == "Project":
        return "project"
    if proxy == "Site":
        return "site"
    if proxy == "BuildingPart":
        return {"Building": "building", "Building Storey": "level"}.get(obj.IfcType, "building_part")
    if proxy == "Wall":
        return "wall"
    if proxy == "Window":
        return "door" if obj.IfcType == "Door" else "window"
    if proxy == "Structure":
        return "structure"
    if proxy == "CurtainWall":
        return "curtain_wall"
    return str(proxy or obj.IfcType).lower().replace(" ", "_")


def _mark(obj, kind):
    obj.addProperty("App::PropertyString", "MCPBimKind", "MCP")
    obj.MCPBimKind = kind
    obj.setEditorMode("MCPBimKind", 1)


def _container(doc_name, name, allowed, label):
    """Resolve a container reference and check its semantic kind before any mutation."""
    obj = _object(doc_name, _name(name, label))
    kind = _kind(obj)
    if kind not in allowed:
        raise BridgeError("invalid_arguments", f"{label} '{name}' is a {kind or 'non-BIM object'}; expected "
                          + " or ".join(allowed), [_reference(obj)])
    return obj


def _parents(obj):
    return [candidate for candidate in obj.InList
            if "Group" in candidate.PropertiesList and _kind(candidate) is not None and obj in candidate.Group]


def _ancestor(obj, kind):
    seen = set()
    queue = [obj]
    while queue:
        current = queue.pop(0)
        for parent in _parents(current):
            if parent.Name in seen:
                continue
            seen.add(parent.Name)
            if _kind(parent) == kind:
                return parent
            queue.append(parent)
    return None


def _mm(quantity):
    return float(getattr(quantity, "Value", quantity))


def _summary(obj):
    parents = _parents(obj)
    return {"reference": _reference(obj), "label": obj.Label, "kind": _kind(obj), "ifc_type": getattr(obj, "IfcType", None),
            "container": _reference(parents[0]) if parents else None}


def _quantities(obj):
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull() or not shape.Solids:
        return None
    shape = shape.copy()
    shape.Placement = obj.getGlobalPlacement()  # document-global box for placed objects
    bounds = shape.optimalBoundingBox(False, False)
    return {"volume_mm3": shape.Volume, "bbox_mm": {"min": [bounds.XMin, bounds.YMin, bounds.ZMin],
                                                    "max": [bounds.XMax, bounds.YMax, bounds.ZMax]},
            "solids": len(shape.Solids), "shape_valid": bool(shape.isValid())}


def _wall_base(document, doc_name, spec):
    """Validate the wall base and return (kind, points_or_object). Nothing is created here."""
    base = spec.get("base")
    if not isinstance(base, dict) or base.get("kind") not in {"points", "object"}:
        raise BridgeError("invalid_arguments", "A wall requires base.kind 'points' or 'object'; walls without a base are not supported")
    if base["kind"] == "points":
        if set(base) - {"kind", "points"}:
            raise BridgeError("invalid_arguments", "Unsupported base fields")
        points = base.get("points")
        if not isinstance(points, list) or not 2 <= len(points) <= MAX_POINTS:
            raise BridgeError("invalid_arguments", f"base.points requires 2..{MAX_POINTS} document-global XYZ points in mm")
        vectors = [_vector(point, "base.points") for point in points]
        if any((right - left).Length < MIN_LENGTH for left, right in zip(vectors, vectors[1:])):
            raise BridgeError("invalid_arguments", "Consecutive base points must be distinct (zero-length base segment)")
        return "points", vectors
    if set(base) - {"kind", "name"}:
        raise BridgeError("invalid_arguments", "Unsupported base fields")
    obj = _object(doc_name, base.get("name"))
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull():
        raise BridgeError("invalid_arguments", "Wall base requires an object with a nonempty shape", [_reference(obj)])
    if shape.Faces and not shape.Solids:
        raise BridgeError("unsupported_feature", "Wall base must be an edge path or a solid, not a face or shell",
                          [_reference(obj)])
    if not shape.Solids and (not shape.Edges or shape.Length < MIN_LENGTH):
        raise BridgeError("invalid_arguments", "Wall base has no usable edges", [_reference(obj)])
    if "Touched" in obj.State or "Invalid" in obj.State:
        raise BridgeError("geometry_not_ready", "Recompute a valid base object before creating a wall", [_reference(obj)])
    return "object", obj


def _remove_from(parent, obj):
    if hasattr(parent, "removeObject"):
        parent.removeObject(obj)
    if obj in parent.Group:  # container without a working removeObject: edit the group list directly
        parent.Group = [member for member in parent.Group if member is not obj]


def _is_inside(candidate, root):
    """True if candidate sits somewhere below root in the BIM group hierarchy."""
    seen, queue = set(), [candidate]
    while queue:
        current = queue.pop()
        for parent in _parents(current):
            if parent is root:
                return True
            if parent.Name not in seen:
                seen.add(parent.Name)
                queue.append(parent)
    return False


def _optional_level(doc_name, level):
    return _container(doc_name, level, ("level",), "level") if level is not None else None


def _wall_segments(wall):
    """Straight, connected base segments of a wall as [(start, end, length)]; anything else is unsupported."""
    base = getattr(wall, "Base", None)
    if base is None or getattr(base, "Shape", None) is None or base.Shape.isNull() or not base.Shape.Edges:
        raise BridgeError("unsupported_feature", "Opening placement needs a wall with an edge-path base", [_reference(wall)])
    if not wall.Placement.isIdentity(1e-9):
        raise BridgeError("unsupported_feature", "Opening placement needs a wall with identity placement", [_reference(wall)])
    segments = []
    for edge in base.Shape.Edges:
        start, end = edge.Vertexes[0].Point, edge.Vertexes[-1].Point
        if abs(edge.Length - (end - start).Length) > 1e-6 * max(1.0, edge.Length):
            raise BridgeError("unsupported_feature", "Opening placement supports straight wall segments only",
                              [_reference(wall)])
        if segments and not segments[-1][1].isEqual(start, 1e-6):
            raise BridgeError("unsupported_feature", "Wall base edges are not a connected ordered path", [_reference(wall)])
        segments.append((start, end, edge.Length))
    return segments


def _presets():
    import ArchWindow
    return list(ArchWindow.WindowPresets)


def _host_volume(host):
    return float(host.Shape.Volume)


def _sill_board(document, wall, spec, start, direction, local, width, sill, name, container):
    """Board under an opening, projecting from the outer wall face."""
    import Part

    if not isinstance(spec, dict) or set(spec) - {"projection_mm", "thickness_mm", "overlap_mm", "side"} or "projection_mm" not in spec:
        raise BridgeError("invalid_arguments", "sill_board takes projection_mm and optionally thickness_mm, overlap_mm, side")
    projection = _length(spec["projection_mm"], "projection_mm")
    thickness = _length(spec.get("thickness_mm", 40.0), "thickness_mm")
    overlap = _number(spec.get("overlap_mm", 40.0), "overlap_mm")
    side = spec.get("side", "auto")
    if side not in ("auto", "left", "right"):
        raise BridgeError("invalid_arguments", "sill_board.side is auto, left or right (seen along the wall base)")
    if sill < thickness or overlap < 0:
        raise BridgeError("invalid_arguments", "sill_board needs a sill at least as high as its thickness and overlap_mm >= 0")
    normal = FreeCAD.Vector(-direction.y, direction.x, 0)   # left of the wall direction
    probe = start + direction * (local + width / 2) + FreeCAD.Vector(0, 0, sill - 1.0)
    reach = 2 * _mm(wall.Width) + 1.0
    cut = wall.Shape.common(Part.makeLine(probe - normal * reach, probe + normal * reach))
    offsets = [(vertex.Point - probe).dot(normal) for vertex in cut.Vertexes]
    if not offsets:
        raise BridgeError("invalid_geometry", "No wall below the opening to carry a sill board", [_reference(wall)])
    if side == "auto":   # away from the middle of all walls
        middles = [item.Shape.BoundBox.Center for item in document.Objects if _kind(item) == "wall" and not item.Shape.isNull()]
        middle = FreeCAD.Vector()
        for point in middles:
            middle = middle + point
        middle.multiply(1.0 / len(middles))
        side = "left" if (middle - probe).dot(normal) < -1e-6 else "right"
    outward = normal if side == "left" else normal * -1
    face = max(offsets) if side == "left" else -min(offsets)
    origin = start + direction * (local - overlap) + outward * face + FreeCAD.Vector(0, 0, sill - thickness)
    corners = [origin, origin + direction * (width + 2 * overlap), origin + direction * (width + 2 * overlap) + outward * projection,
               origin + outward * projection]
    board = document.addObject("Part::Feature", f"{name}Sill")
    board.Shape = Part.Face(Part.makePolygon(corners + [corners[0]])).extrude(FreeCAD.Vector(0, 0, thickness))
    if container is not None:
        container.addObject(board)
    document.recompute()
    return board, side


def _place_in_level(container, obj):
    if container is not None:
        container.addObject(obj)
        if obj not in container.Group:
            raise BridgeError("operation_failed", "Native Arch did not add the object to the level",
                              [_reference(container), _reference(obj)])


def _check_solid(obj, what):
    if "Invalid" in obj.State or obj.Shape.isNull() or not obj.Shape.isValid() or not obj.Shape.Solids \
            or obj.Shape.Volume <= 0:
        raise BridgeError("invalid_geometry", f"Native Arch produced an invalid or empty {what}", [_reference(obj)])


def _gable_profile(length, before, after):
    """Points (distance along the gable edge, height) under the two neighbouring roof slopes; before/after are (angle, run)."""
    (a, run_a), (b, run_b) = before, after
    slope_a, slope_b = math.tan(math.radians(a)), math.tan(math.radians(b))

    def height(d):
        return min(min(d, run_a) * slope_a, min(length - d, run_b) * slope_b)

    steps = {0.0, length, min(run_a, length), max(length - run_b, 0.0), length * slope_b / (slope_a + slope_b)}
    points = [(d, height(d)) for d in sorted(steps)]
    return [points[0]] + [p for p, q in zip(points[1:], points) if p[0] - q[0] > 1e-6]


def _gable_walls(document, wire, angles, runs, spec, name, container):
    """One wall in the triangle under every vertical (90 degree) edge of the roof."""
    import Part

    if not isinstance(spec, dict) or set(spec) - {"thickness_mm", "offset_mm"} or "thickness_mm" not in spec:
        raise BridgeError("invalid_arguments", "gable_walls takes thickness_mm and optionally offset_mm")
    thickness = _length(spec["thickness_mm"], "thickness_mm")
    offset = _number(spec.get("offset_mm", 0.0), "offset_mm")
    if 90 not in angles:
        raise BridgeError("invalid_arguments", "gable_walls needs at least one edge with angle 90")
    points = [vertex.Point for vertex in wire.OrderedVertexes]
    center = FreeCAD.Vector()
    for point in points:
        center = center + point
    center.multiply(1.0 / len(points))
    count, walls = len(points), []
    for index, angle in enumerate(angles):
        if angle != 90:
            continue
        first, last = points[index], points[(index + 1) % count]
        previous, following = (index - 1) % count, (index + 1) % count
        if angles[previous] == 90 or angles[following] == 90:
            raise BridgeError("invalid_arguments", "A gable wall needs a sloped edge on both sides")
        along = last - first
        length = along.Length
        along.normalize()
        normal = FreeCAD.Vector(-along.y, along.x, 0)
        if (center - first).dot(normal) < 0:
            normal = normal * -1
        profile = _gable_profile(length, (angles[previous], runs[previous]), (angles[following], runs[following]))
        start = first + normal * (offset - thickness / 2)
        corners = [start + along * d + FreeCAD.Vector(0, 0, h) for d, h in profile]
        corners = [p for i, p in enumerate(corners) if i == 0 or (p - corners[i - 1]).Length > 1e-6]
        face = Part.Face(Part.makePolygon(corners + [corners[0]]))
        base = document.addObject("Part::Feature", f"{name}GableProfile")
        base.Shape = face.extrude(normal * thickness)
        wall = _arch().makeWall(base)
        wall.Label = f"{name}Gable"
        _place_in_level(container, wall)
        _mark(wall, "wall")
        document.recompute()
        _check_solid(wall, "gable wall")
        walls.append(wall)
    return walls


# ---- stage 14c-1: editing (B11), IFC type/properties (B22), materials (B21), quantities (B30) ----

_IFC_VALUE_TYPES = ("IfcLabel", "IfcText", "IfcIdentifier", "IfcBoolean", "IfcInteger", "IfcReal", "IfcLengthMeasure",
                    "IfcAreaMeasure", "IfcVolumeMeasure", "IfcPositiveLengthMeasure")


_EDIT_FIELDS = {"wall": ("width", "height", "align", "points"), "structure": ("length", "width", "height"),
                "level": ("elevation", "height")}


def _volume(obj):
    shape = getattr(obj, "Shape", None)
    return float(shape.Volume) if shape is not None and not shape.isNull() and shape.Solids else None


def _require_ready(obj):
    if "Touched" in obj.State:
        raise BridgeError("geometry_not_ready", "Recompute the document before editing this BIM object", [_reference(obj)])


def _ifc_types(obj):
    return list(obj.getEnumerationsOfProperty("IfcType"))


def _read_ifc_properties(obj):
    rows = []
    for key, value in sorted(dict(obj.IfcProperties).items()):
        name, _, pset = key.partition(";;")
        value_type, _, text = value.partition(";;")
        rows.append({"name": name, "pset": pset, "type": value_type, "value": text})
    return rows


def _material_object(document, label):
    for candidate in document.Objects:
        if candidate.TypeId == "App::MaterialObjectPython" and candidate.Label == label \
                and getattr(candidate.Proxy, "Type", None) != "MultiMaterial":
            return candidate
    return _arch().makeMaterial(label)


def _material_summary(material):
    if material is None:
        return None
    result = {"name": material.Name, "label": material.Label}
    if getattr(material.Proxy, "Type", None) == "MultiMaterial":
        result["layers"] = [{"material": layer.Label, "thickness_mm": _mm(thickness)}
                            for layer, thickness in zip(material.Materials, material.Thicknesses)]
        result["total_thickness_mm"] = sum(layer["thickness_mm"] for layer in result["layers"])
    else:
        result["density"] = dict(material.Material).get("Density")
        result["color"] = list(material.Color)[:3]
    return result


def _refresh_spaces(document, wall):
    """Spaces bound a room by face numbers of their walls; layers, openings and edits renumber them (a space then has a
    null shape or cuts with the wrong face). Pick the faces again for every space of `wall` and refuse a broken one."""
    for space in document.Objects:
        if _kind(space) != "space" or not getattr(space, "Boundaries", None):
            continue
        walls = [item[0] for item in space.Boundaries]
        if wall not in walls or any(_kind(item) != "wall" for item in walls):
            continue
        try:
            boundaries, _, convex = _wall_inner_faces(walls)
        except BridgeError:  # the ring is no longer closed (or was never built from base lines): only the check below
            convex = False
        if convex:
            space.Boundaries = boundaries
            document.recompute()
        if "Invalid" in space.State or space.Shape.isNull() or not space.Shape.Solids or not space.Shape.isValid():
            raise BridgeError("invalid_geometry", f"The change would break space '{space.Label}'", [_reference(space)])


def _leaves(root, seen=None):
    seen = set() if seen is None else seen
    if "Group" in root.PropertiesList and _kind(root) in {"project", "site", "building", "level", "building_part"}:
        for member in root.Group:
            if member.Name not in seen:
                seen.add(member.Name)
                yield from _leaves(member, seen)
    elif _kind(root) is not None and "Group" not in root.PropertiesList:
        yield root


def _sizes(values, count, total, label):
    if values is None:
        return None
    if not isinstance(values, list) or len(values) != count:
        raise BridgeError("invalid_arguments", f"{label} requires exactly {count} sizes")
    sizes = [_length(item, label) for item in values]
    if abs(sum(sizes) - total) > 1e-6 * total:
        raise BridgeError("invalid_arguments", f"{label} sum to {sum(sizes):g} mm but the grid spans {total:g} mm")
    return sizes


def _wall_inner_faces(walls):
    """Vertical long faces of the walls that face the room enclosed by the walls' base lines (any simple ring,
    convex or not). The room outline is the closed polygon of the wall base edges."""
    import Part
    edges = []
    for wall in walls:
        base = getattr(wall, "Base", None)
        if base is None or getattr(base, "Shape", None) is None or base.Shape.isNull() or not base.Shape.Edges:
            raise BridgeError("unsupported_feature", "Spaces from walls need walls with an edge-path base", [_reference(wall)])
        edges.extend(edge.copy() for edge in base.Shape.Edges)
    try:
        ordered = Part.__sortEdges__(edges)
    except Exception as error:  # native sorting failure on degenerate input
        raise BridgeError("invalid_geometry", "The wall base lines do not form a ring") from error
    if len(ordered) != len(edges):
        raise BridgeError("invalid_geometry", "The wall base lines do not form a ring")
    wire = Part.Wire(ordered)
    if not wire.isClosed():
        raise BridgeError("invalid_geometry", "The room is open: the wall base lines do not form a closed ring",
                          [_reference(wall) for wall in walls])
    outline = Part.Face(wire)
    boundaries = []
    for wall in walls:
        width, found = _mm(wall.Width), []
        for index, face in enumerate(wall.Shape.Faces):
            normal = face.normalAt(0, 0)
            box = face.BoundBox
            if abs(normal.z) > 1e-6 or math.hypot(box.XLength, box.YLength) <= width * 1.01:
                continue  # horizontal faces and end caps
            probe = face.CenterOfMass + normal * (width / 2.0 + 1.0)
            probe.z = outline.BoundBox.ZMin
            if outline.isInside(probe, 1e-6, True):
                found.append(f"Face{index + 1}")
        if not found:
            raise BridgeError("invalid_geometry", "A wall has no face towards the room", [_reference(wall)])
        boundaries.append((wall, found))
    points = [vertex.Point for vertex in wire.OrderedVertexes]
    signs = set()
    for index in range(len(points)):
        a, b, c = points[index - 1], points[index], points[(index + 1) % len(points)]
        cross = (b - a).cross(c - b).z
        if abs(cross) > 1e-6:
            signs.add(cross > 0)
    return boundaries, outline, len(signs) <= 1


def _schedule_objects(doc_name, row):
    scope = row.get("objects")
    if not isinstance(scope, list) or not 1 <= len(scope) <= 256:
        raise BridgeError("invalid_arguments", "objects requires 1..256 object or container names")
    elements = []
    for item in scope:
        root = _object(doc_name, _name(item, "objects"))
        if _kind(root) is None:
            raise BridgeError("invalid_arguments", f"'{item}' is not an Arch/BIM object", [_reference(root)])
        for leaf in _leaves(root):
            if leaf not in elements:
                elements.append(leaf)
    kind = row.get("kind")
    if kind is not None:
        elements = [leaf for leaf in elements if _kind(leaf) == kind]
    ifc_type = row.get("ifc_type")
    if ifc_type is not None:
        elements = [leaf for leaf in elements if getattr(leaf, "IfcType", None) == _name(ifc_type, "ifc_type")]
    material = row.get("material")
    if material is not None:
        wanted = _name(material, "material")
        elements = [leaf for leaf in elements if getattr(leaf, "Material", None) is not None
                    and wanted in (leaf.Material.Label, leaf.Material.Name)]
    return elements


# B19 and the B16 fence: built from existing objects or points; marked so that inspect also knows parts without an IfcType.
SPECIALIST_KINDS = {"fence": {"section_name", "post_name", "path_name"},
                    "truss": {"points", "height_start", "height_end", "rod_diameter", "strut_width", "strut_height", "rod_sections"},
                    "pipe": {"points", "diameter", "wall_thickness"},
                    "pipe_connector": {"pipe_names", "radius"},
                    "rebar": {"host_name", "sketch_name", "diameter", "amount", "offset"},
                    "structural_system": {"base_name", "axis_names"},
                    "panel_cut": {"panel_name"},
                    "panel_sheet": {"panel_cut_names", "sheet_width", "sheet_height"}}


_SPECIALIST_OPTIONAL = {"height_start", "height_end", "rod_diameter", "strut_width", "strut_height", "rod_sections",
                        "wall_thickness", "radius", "amount", "offset", "sheet_width", "sheet_height"}


_FLAT_KINDS = ("panel_cut", "panel_sheet")


def _element_points(points, minimum, label="points"):
    if not isinstance(points, list) or not minimum <= len(points) <= 256:
        raise BridgeError("invalid_arguments", f"{label} needs {minimum}..256 XYZ points")
    vectors = [_vector(point, f"{label} entry") for point in points]
    for first, second in zip(vectors, vectors[1:]):
        if first.distanceToPoint(second) < MIN_LENGTH:
            raise BridgeError("invalid_arguments", f"{label} must not contain coincident neighbours")
    return vectors


def _hide(*objects):
    for obj in objects:
        if obj is not None and hasattr(obj, "Visibility"):
            obj.Visibility = False


def _specialist_names(value, label, minimum, maximum):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum or len(set(value)) != len(value):
        raise BridgeError("invalid_arguments", f"{label} needs {minimum}..{maximum} different object Names")
    return value


def _require_type(doc_name, name, label, types, what):
    obj = _object(doc_name, _name(name, label))
    if getattr(getattr(obj, "Proxy", None), "Type", None) not in types:
        raise BridgeError("invalid_arguments", f"{label} '{obj.Name}' is not {what}", [_reference(obj)])
    return obj


def _require_shape(doc_name, name, label, need_solid=True):
    obj = _object(doc_name, _name(name, label))
    shape = getattr(obj, "Shape", None)
    if shape is None or not hasattr(shape, "isNull") or shape.isNull() or (need_solid and not shape.Solids) \
            or (not need_solid and not shape.Edges):
        raise BridgeError("invalid_arguments", f"{label} '{obj.Name}' has no {'solid' if need_solid else 'edge'} geometry",
                          [_reference(obj)])
    return obj


def _count(value, label, high):
    if type(value) is not int or not 1 <= value <= high:
        raise BridgeError("invalid_arguments", f"{label} must be an integer within 1..{high}")
    return value


def _discard(document, before):
    for item in reversed([item for item in document.Objects if item.Name not in before]):
        try:
            document.removeObject(item.Name)
        except Exception:
            pass
    document.recompute()
