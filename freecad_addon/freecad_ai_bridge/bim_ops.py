"""Bounded native BIM/Arch operations (stage 14a): structure, walls and inspection.

`Arch` is imported lazily inside the operations so FreeCAD without the Arch/BIM module keeps working.
Coordinates are document-global mm; a Level only groups objects and carries its elevation (Placement z).
"""

import math

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference


MAX_COORDINATE = 1e9      # mm
MAX_LENGTH = 1e8          # mm
MIN_LENGTH = 1e-3         # mm; thinner or lower walls collapse in the kernel tolerance
MAX_POINTS = 64
MAX_LISTED = 256          # bounded inspect answers
STRUCTURE_KINDS = ("project", "site", "building", "level")
ALIGNMENTS = ("Left", "Center", "Right")
STRUCTURE_ELEMENTS = {"column": "Column", "beam": "Beam", "slab": "Slab"}
OPENING_KINDS = ("window", "door")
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
    proxy = getattr(getattr(obj, "Proxy", None), "Type", None)
    if proxy == "Axis":  # axes carry no IfcType property
        return "axis"
    if "IfcType" not in obj.PropertiesList:
        return None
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


def _inspect_object(obj):
    result = _summary(obj)
    kind = result["kind"]
    result["name"] = obj.Name
    if "Group" in obj.PropertiesList:
        members = [_reference(member) for member in obj.Group]
        result["members"] = members[:MAX_LISTED]
        result["member_count"] = len(members)
        result["truncated"] = len(members) > MAX_LISTED
    if kind == "level":
        result["elevation_mm"] = _mm(obj.Elevation)
        result["height_mm"] = _mm(obj.Height)
    level, building = _ancestor(obj, "level"), _ancestor(obj, "building")
    result["level"] = _reference(level) if level else None
    result["building"] = _reference(building) if building else None
    if "Hosts" in obj.PropertiesList:
        result["hosts"] = [_reference(host) for host in obj.Hosts]
        result["width_mm"], result["height_mm"] = _mm(obj.Width), _mm(obj.Height)
        result["preset"] = obj.Preset
    if kind in {"wall", "structure"}:
        result["openings"] = [_reference(item) for item in obj.InList
                              if "Hosts" in item.PropertiesList and obj in item.Hosts]
    if kind == "structure":
        result["length_mm"], result["width_mm"], result["height_mm"] = _mm(obj.Length), _mm(obj.Width), _mm(obj.Height)
    if "Host" in obj.PropertiesList:
        result["host"] = _reference(obj.Host) if getattr(obj, "Host", None) else None
    if "Base" in obj.PropertiesList:
        result["base"] = _reference(obj.Base) if obj.Base is not None else None
    if "Material" in obj.PropertiesList:
        material = obj.Material
        result["material"] = {"name": material.Name, "label": material.Label} if material is not None else None
    if kind == "wall":
        result["width_mm"], result["height_mm"], result["length_mm"] = _mm(obj.Width), _mm(obj.Height), _mm(obj.Length)
        result["align"] = obj.Align
        result["side_area_mm2"] = _mm(obj.Area)
    quantities = _quantities(obj) if "Group" not in obj.PropertiesList else None
    if quantities:
        result["quantities"] = quantities
    result["warnings"] = []
    return result


def inspect(doc_name: str, obj_name: str = None, limit: int = 64) -> dict:
    """Bounded read of the BIM hierarchy (obj_name omitted) or one Arch object; no recompute."""
    document = _document(doc_name)
    if type(limit) is not int or not 1 <= limit <= MAX_LISTED:
        raise BridgeError("invalid_arguments", f"limit must be an integer within 1..{MAX_LISTED}")
    if obj_name is not None:
        obj = _object(doc_name, obj_name)
        if _kind(obj) is None:
            raise BridgeError("invalid_arguments", f"Object '{obj_name}' is not an Arch/BIM object",
                              [_reference(obj)])
        if "Touched" in obj.State:
            raise BridgeError("geometry_not_ready", "Recompute the document before inspecting this BIM object",
                              [_reference(obj)])
        return _inspect_object(obj)
    items = [obj for obj in document.Objects if _kind(obj) is not None]
    listed = [_summary(obj) | {"name": obj.Name} for obj in items[:limit]]
    for entry, obj in zip(listed, items):
        if "Group" in obj.PropertiesList:
            entry["member_count"] = len(obj.Group)
    return {"reference": {"document": doc_name}, "count": len(items), "objects": listed,
            "truncated": len(items) > limit, "warnings": []}


def create_structure(doc_name: str, kind: str, name: str = "Structure", parent: str = None,
                     elevation: float = None, height: float = None) -> dict:
    document = _document(doc_name)
    if kind not in STRUCTURE_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {', '.join(STRUCTURE_KINDS)}")
    _name(name)
    if kind != "level" and (elevation is not None or height is not None):
        raise BridgeError("invalid_arguments", "elevation and height apply to level only")
    container = _container(doc_name, parent, _PARENT_KINDS[kind], "parent") if parent is not None else None
    if parent is not None and not _PARENT_KINDS[kind]:
        raise BridgeError("invalid_arguments", "A project has no parent")
    if kind == "level":
        elevation = 0.0 if elevation is None else _number(elevation, "elevation")
        if abs(elevation) > MAX_COORDINATE:
            raise BridgeError("invalid_arguments", f"elevation must not exceed {MAX_COORDINATE:g} mm")
        height = 3000.0 if height is None else _length(height, "height")
    Arch = _arch()
    maker = {"project": Arch.makeProject, "site": Arch.makeSite, "building": Arch.makeBuilding,
             "level": Arch.makeFloor}[kind]
    obj = maker()
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create an object in the requested document")
    obj.Label = name
    if kind in _IFC_OF_KIND and obj.IfcType != _IFC_OF_KIND[kind]:
        obj.IfcType = _IFC_OF_KIND[kind]
    if kind == "level":
        obj.Placement = FreeCAD.Placement(FreeCAD.Vector(0, 0, elevation), FreeCAD.Rotation())
        obj.Height = height
    if container is not None:
        container.addObject(obj)
        if obj not in container.Group:
            raise BridgeError("operation_failed", "Native Arch did not add the object to its parent",
                              [_reference(container), _reference(obj)])
    _mark(obj, f"structure_{kind}")
    document.recompute()
    if "Invalid" in obj.State:
        raise BridgeError("invalid_geometry", "Native Arch recompute failed", [_reference(obj)])
    return inspect(doc_name, obj.Name)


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


def create_wall(doc_name: str, spec: dict, name: str = "Wall") -> dict:
    document = _document(doc_name)
    if not isinstance(spec, dict):
        raise BridgeError("invalid_arguments", "spec must be an object")
    unknown = set(spec) - {"base", "width", "height", "align", "level"}
    if unknown:
        raise BridgeError("invalid_arguments", f"Unsupported wall fields: {sorted(unknown)}")
    _name(name)
    base_kind, base = _wall_base(document, doc_name, spec)
    solid_base = base_kind == "object" and bool(base.Shape.Solids)
    if solid_base:
        if any(spec.get(key) is not None for key in ("width", "height", "align")):
            raise BridgeError("invalid_arguments", "width, height and align do not apply to a solid base", [_reference(base)])
        width = height = None
        align = None
    else:
        width, height = _length(spec.get("width"), "width"), _length(spec.get("height"), "height")
        align = spec.get("align") or "Center"
        if align not in ALIGNMENTS:
            raise BridgeError("invalid_arguments", f"align must be one of {', '.join(ALIGNMENTS)}")
    level = _container(doc_name, spec["level"], ("level",), "level") if spec.get("level") is not None else None
    Arch = _arch()
    helper = None
    if base_kind == "points":
        import Draft
        helper = Draft.make_line(*base) if len(base) == 2 else Draft.make_wire(base, closed=False, face=False)
        helper.Label = f"{name}Base"
        _mark(helper, "wall_base")
        base_object = helper
    else:
        base_object = base
    wall = Arch.makeWall(base_object) if solid_base else Arch.makeWall(base_object, width=width, height=height, align=align)
    if wall is None or wall.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a wall in the requested document")
    wall.Label = name
    if level is not None:
        level.addObject(wall)
        if helper is not None:
            level.addObject(helper)
        if wall not in level.Group:
            raise BridgeError("operation_failed", "Native Arch did not add the wall to the level",
                              [_reference(level), _reference(wall)])
    _mark(wall, "wall")
    document.recompute()
    if "Invalid" in wall.State or wall.Shape.isNull() or not wall.Shape.isValid() or not wall.Shape.Solids \
            or wall.Shape.Volume <= 0:
        raise BridgeError("invalid_geometry", "Native Arch produced an invalid or empty wall", [_reference(wall)])
    result = inspect(doc_name, wall.Name)
    if helper is not None:
        result["base_created"] = _reference(helper)
    return result


def _remove_from(parent, obj):
    if hasattr(parent, "removeObject"):
        parent.removeObject(obj)
    if obj in parent.Group:  # container without a working removeObject: edit the group list directly
        parent.Group = [member for member in parent.Group if member is not obj]


def set_containment(doc_name: str, obj_name: str, container: str = None) -> dict:
    """Move a BIM object into a container (level/building/site/project by kind) or release it (container omitted)."""
    _document(doc_name)
    obj = _object(doc_name, _name(obj_name, "obj_name"))
    kind = _kind(obj)
    if kind is None:
        raise BridgeError("invalid_arguments", f"Object '{obj_name}' is not an Arch/BIM object", [_reference(obj)])
    target = None
    if container is not None:
        allowed = _PARENT_KINDS.get(kind) or (("building", "level") if kind == "building_part" else
                                              () if kind in _PARENT_KINDS else ("level", "building"))
        if not allowed:
            raise BridgeError("invalid_arguments", f"A {kind} cannot be placed in a container", [_reference(obj)])
        target = _container(doc_name, container, allowed, "container")
        if target is obj or _is_inside(target, obj):
            raise BridgeError("invalid_arguments", "A container cannot be placed inside itself or its own contents",
                              [_reference(obj), _reference(target)])
    members = [obj]
    base = getattr(obj, "Base", None) if "Base" in obj.PropertiesList else None
    if base is not None and "MCPBimKind" in base.PropertiesList and base.MCPBimKind == "wall_base":
        members.append(base)  # the generated wall base travels with its wall
    warnings = []
    current = _parents(obj)
    if target is None and not current:
        warnings.append("Object was not contained in any BIM container")
    elif target is not None and current == [target]:
        warnings.append("Object is already contained in the requested container")
    else:
        for member in members:
            for parent in _parents(member):
                if parent is not target:
                    _remove_from(parent, member)
            if target is not None and member not in target.Group:
                target.addObject(member)
                if member not in target.Group:
                    raise BridgeError("operation_failed", "Native Arch did not add the object to the container",
                                      [_reference(target), _reference(member)])
    obj.Document.recompute()
    result = inspect(doc_name, obj.Name)
    result["warnings"] = warnings
    return result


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


def create_structure_element(doc_name: str, kind: str, length: float, width: float, height: float,
                             position: list = None, rotation: float = 0.0, name: str = "Structure",
                             level: str = None) -> dict:
    """Column, beam or slab as a native Arch Structure box: length along local X, width along Y, height along Z.

    Native anchors (measured): column and slab are centred in XY on position and rise from its z; a beam starts at
    position along +X and is centred in Y and Z."""
    document = _document(doc_name)
    if kind not in STRUCTURE_ELEMENTS:
        raise BridgeError("invalid_arguments", f"kind must be one of {', '.join(STRUCTURE_ELEMENTS)}")
    _name(name)
    length, width, height = _length(length, "length"), _length(width, "width"), _length(height, "height")
    origin = _vector(position if position is not None else [0, 0, 0], "position")
    rotation = _number(rotation, "rotation")
    if abs(rotation) > 360:
        raise BridgeError("invalid_arguments", "rotation must be within +-360 degrees")
    container = _optional_level(doc_name, level)
    obj = _arch().makeStructure(length=length, width=width, height=height)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a structure in the requested document")
    obj.IfcType = STRUCTURE_ELEMENTS[kind]
    obj.Label = name
    obj.Placement = FreeCAD.Placement(origin, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), rotation))
    if container is not None:
        container.addObject(obj)
        if obj not in container.Group:
            raise BridgeError("operation_failed", "Native Arch did not add the element to the level",
                              [_reference(container), _reference(obj)])
    _mark(obj, f"structure_{kind}")
    document.recompute()
    if "Invalid" in obj.State or obj.Shape.isNull() or not obj.Shape.isValid() or not obj.Shape.Solids \
            or obj.Shape.Volume <= 0:
        raise BridgeError("invalid_geometry", "Native Arch produced an invalid or empty structure element", [_reference(obj)])
    local = obj.Shape.copy()
    local.Placement = FreeCAD.Placement()
    box = local.BoundBox
    if any(abs(actual - wanted) > 1e-6 * max(1.0, wanted) for actual, wanted in
           ((box.XLength, length), (box.YLength, width), (box.ZLength, height))):
        raise BridgeError("invalid_geometry", "Native Arch oriented the element differently from length x width x height",
                          [_reference(obj)])
    return inspect(doc_name, obj.Name)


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


def create_opening(doc_name: str, host: str, preset: str, width: float, height: float, offset: float,
                   sill: float = 0.0, name: str = "Opening", level: str = None) -> dict:
    """Window or door (native preset) hosted in a straight wall segment; offset is measured along the wall base."""
    document = _document(doc_name)
    _name(name)
    wall = _container(doc_name, host, ("wall",), "host")
    presets = _presets()
    if preset not in presets:
        raise BridgeError("invalid_arguments", f"preset must be one of {', '.join(presets)}")
    width, height = _length(width, "width"), _length(height, "height")
    offset, sill = _number(offset, "offset"), _number(sill, "sill")
    if offset < 0 or sill < 0:
        raise BridgeError("invalid_arguments", "offset and sill must not be negative")
    if "Touched" in wall.State or wall.Shape.isNull() or not wall.Shape.Solids:
        raise BridgeError("geometry_not_ready", "Recompute a valid wall before placing an opening", [_reference(wall)])
    if sill + height > _mm(wall.Height) + 1e-6:
        raise BridgeError("invalid_arguments", "Opening exceeds the wall height", [_reference(wall)])
    segments = _wall_segments(wall)
    cursor, chosen = 0.0, None
    for start, end, length in segments:
        if offset >= cursor - 1e-9 and offset + width <= cursor + length + 1e-6:
            chosen = (start, end, offset - cursor)
            break
        cursor += length
    if chosen is None:
        raise BridgeError("invalid_arguments", "Opening must lie completely within one straight segment of the wall",
                          [_reference(wall)])
    start, end, local = chosen
    direction = end - start
    direction.normalize()
    angle = math.degrees(math.atan2(direction.y, direction.x))
    rotation = FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), angle) * FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90)
    origin = start + direction * local + FreeCAD.Vector(0, 0, sill)
    container = _optional_level(doc_name, level) if level is not None else (_ancestor(wall, "level"))
    before = _host_volume(wall)
    window = _arch().makeWindowPreset(preset, width, height, *_OPENING_FRAME, FreeCAD.Placement(origin, rotation))
    if window is None or window.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create an opening in the requested document")
    window.Label = name
    window.Hosts = [wall]
    if container is not None:
        container.addObject(window)
    _mark(window, "opening")
    document.recompute()
    if "Invalid" in window.State or "Invalid" in wall.State or not wall.Shape.isValid() or not wall.Shape.Solids:
        raise BridgeError("invalid_geometry", "Native Arch produced an invalid opening or host", [_reference(window), _reference(wall)])
    void = before - _host_volume(wall)
    expected = width * height * _mm(wall.Width)
    if void <= 0 or abs(void - expected) > 1e-4 * expected + 1.0:
        raise BridgeError("invalid_geometry", f"Opening does not cut the expected void ({void:.6g} of {expected:.6g} mm^3)",
                          [_reference(window), _reference(wall)])
    result = inspect(doc_name, window.Name)
    result["void_volume_mm3"] = void
    result["host_volume_mm3"] = {"before": before, "after": _host_volume(wall)}
    return result


def set_hosting(doc_name: str, obj_name: str, host: str = None) -> dict:
    """Attach an opening to a wall/structure host or release it (host omitted); reports the host volumes."""
    document = _document(doc_name)
    opening = _object(doc_name, _name(obj_name, "obj_name"))
    if _kind(opening) not in OPENING_KINDS:
        raise BridgeError("invalid_arguments", f"Object '{obj_name}' is not an opening (window or door)", [_reference(opening)])
    target = _container(doc_name, host, _HOST_KINDS, "host") if host is not None else None
    if target is not None and (target.Shape.isNull() or not target.Shape.Solids):
        raise BridgeError("geometry_not_ready", "Recompute a valid host before attaching an opening", [_reference(target)])
    old = list(opening.Hosts)
    affected = {item.Name: item for item in old + ([target] if target is not None else [])}
    before = {name: _host_volume(item) for name, item in affected.items()}
    warnings = []
    if target is None and not old:
        warnings.append("Opening has no host")
    elif target is not None and old == [target]:
        warnings.append("Opening is already hosted by the requested object")
    else:
        opening.Hosts = [target] if target is not None else []
        document.recompute()
    if any("Invalid" in item.State or not item.Shape.isValid() for item in affected.values()):
        raise BridgeError("invalid_geometry", "A host became invalid after changing the opening host",
                          [_reference(item) for item in affected.values()])
    after = {name: _host_volume(item) for name, item in affected.items()}
    if target is not None and old != [target] and abs(before[target.Name] - after[target.Name]) <= 1e-6:
        raise BridgeError("invalid_geometry", "The opening does not intersect the new host", [_reference(opening), _reference(target)])
    result = inspect(doc_name, opening.Name)
    result["host_volume_mm3"] = {name: {"before": before[name], "after": after[name]} for name in affected}
    result["warnings"] = warnings
    return result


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


def create_roof(doc_name: str, base: str, angle: float, run: float, thickness: float, overhang: float = 0.0,
                name: str = "Roof", level: str = None) -> dict:
    """Pitched roof on a closed planar wire object: every edge gets the same slope `angle` (degrees from
    horizontal) and horizontal `run` (mm). The rise of a fully developed slope is run * tan(angle)."""
    document = _document(doc_name)
    _name(name)
    angle = _number(angle, "angle")
    if not 0 < angle < 90:
        raise BridgeError("invalid_arguments", "angle must be greater than 0 and less than 90 degrees")
    run, thickness = _length(run, "run"), _length(thickness, "thickness")
    overhang = _number(overhang, "overhang")
    if not 0 <= overhang <= MAX_LENGTH:
        raise BridgeError("invalid_arguments", "overhang must be 0 or positive")
    container = _optional_level(doc_name, level)
    profile = _object(doc_name, base)
    shape = getattr(profile, "Shape", None)
    if shape is None or shape.isNull() or not shape.Edges:
        raise BridgeError("invalid_arguments", "base must be an object with wire geometry", [_reference(profile)])
    if len(shape.Wires) != 1 or not shape.Wires[0].isClosed():
        raise BridgeError("invalid_arguments", "base must be one closed wire (open or multiple profiles give no roof)",
                          [_reference(profile)])
    count = len(shape.Wires[0].Edges)
    obj = _arch().makeRoof(profile, angles=[angle] * count, run=[run] * count, idrel=[-1] * count,
                           thickness=[thickness], overhang=[overhang])
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a roof in the requested document")
    obj.Label = name
    _place_in_level(container, obj)
    _mark(obj, "roof")
    document.recompute()
    _check_solid(obj, "roof")
    result = inspect(doc_name, obj.Name)
    result["rise_expected_mm"] = run * math.tan(math.radians(angle))
    heights = [_mm(item) for item in obj.Heights]
    result["rise_native_mm"] = max(heights) if heights else None
    if heights and abs(max(heights) - result["rise_expected_mm"]) > 1e-3 * result["rise_expected_mm"]:
        result["warnings"].append("run is larger than the half span: native rise is lower than run*tan(angle)")
    result["roof_height_mm"] = result["quantities"]["bbox_mm"]["max"][2] - result["quantities"]["bbox_mm"]["min"][2]
    result["angle_deg"], result["run_mm"], result["thickness_mm"] = angle, run, thickness
    return result


def create_stairs(doc_name: str, length: float, width: float, height: float, steps: int,
                  position: list = None, rotation: float = 0.0, name: str = "Stairs", level: str = None) -> dict:
    """Straight flight: `length` is the horizontal run along local X, `width` along Y, `height` the total rise."""
    document = _document(doc_name)
    _name(name)
    length, width, height = _length(length, "length"), _length(width, "width"), _length(height, "height")
    if type(steps) is not int or not 2 <= steps <= 200:
        raise BridgeError("invalid_arguments", "steps must be an integer within 2..200")
    origin = _vector(position if position is not None else [0, 0, 0], "position")
    rotation = _number(rotation, "rotation")
    if abs(rotation) > 360:
        raise BridgeError("invalid_arguments", "rotation must be within +-360 degrees")
    container = _optional_level(doc_name, level)
    obj = _arch().makeStairs(length=length, width=width, height=height, steps=steps)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create stairs in the requested document")
    obj.Label = name
    obj.Placement = FreeCAD.Placement(origin, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), rotation))
    _place_in_level(container, obj)
    _mark(obj, "stairs")
    document.recompute()
    _check_solid(obj, "stairs")
    result = inspect(doc_name, obj.Name)
    riser, tread = _mm(obj.RiserHeight), _mm(obj.TreadDepth)
    result["steps"] = int(obj.NumberOfSteps)
    result["riser_height_mm"], result["tread_depth_mm"] = riser, tread
    result["blondel_2r_plus_t_mm"] = 2 * riser + tread
    if abs(riser - height / steps) > 1e-6 * height or abs(tread - length / (steps - 1)) > 1e-6 * length:
        raise BridgeError("invalid_geometry", "Native Arch stairs deviate from riser=height/steps, tread=length/(steps-1)",
                          [_reference(obj)])
    warnings = result["warnings"]
    if not 580 <= 2 * riser + tread <= 660:
        warnings.append("Blondel rule 2*riser+tread is outside 580..660 mm (comfort guide only)")
    if container is not None and _mm(container.Height) > 0:
        result["level_height_mm"] = _mm(container.Height)
        result["matches_level_height"] = abs(_mm(container.Height) - height) <= 1e-6 * max(1.0, height)
        if not result["matches_level_height"]:
            warnings.append("stair height differs from the level height")
    return result


def create_axes(doc_name: str, positions: list, length: float, direction: str = "x", name: str = "Axes") -> dict:
    """Parallel structural axes at absolute positions (mm, strictly ascending) along `direction` (x: lines run
    parallel to Y at x=position; y: lines run parallel to X at y=position). Native Distances are incremental;
    the answer returns the global end points of every axis line so walls can be aligned to them."""
    document = _document(doc_name)
    _name(name)
    if direction not in ("x", "y"):
        raise BridgeError("invalid_arguments", "direction must be 'x' or 'y'")
    if not isinstance(positions, list) or not 1 <= len(positions) <= MAX_POINTS:
        raise BridgeError("invalid_arguments", f"positions requires 1..{MAX_POINTS} numbers")
    values = [_number(item, "positions") for item in positions]
    if any(abs(item) > MAX_COORDINATE for item in values) or any(b <= a for a, b in zip(values, values[1:])):
        raise BridgeError("invalid_arguments", "positions must be strictly ascending and within the coordinate limit")
    length = _length(length, "length")
    obj = _arch().makeAxis(num=len(values), size=length, name=name)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create axes in the requested document")
    obj.Distances = [values[0]] + [b - a for a, b in zip(values, values[1:])]
    obj.Angles = [0.0] * len(values)
    obj.Length = length
    if direction == "y":
        obj.Placement = FreeCAD.Placement(FreeCAD.Vector(), FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), 90))
    obj.Label = name
    _mark(obj, "axes")
    document.recompute()
    edges = obj.Shape.Edges
    if "Invalid" in obj.State or len(edges) != len(values):
        raise BridgeError("invalid_geometry", "Native Arch produced a different number of axis lines", [_reference(obj)])
    lines = []
    for edge, wanted in zip(edges, values):
        start, end = edge.Vertexes[0].Point, edge.Vertexes[-1].Point  # shape vertices are already document-global
        actual = start.x if direction == "x" else start.y
        if abs(actual - wanted) > 1e-6 * max(1.0, abs(wanted)) or abs((end - start).Length - length) > 1e-6 * length:
            raise BridgeError("invalid_geometry", "Axis line deviates from the requested position or length",
                              [_reference(obj)])
        lines.append({"position_mm": wanted, "start_mm": [start.x, start.y, start.z], "end_mm": [end.x, end.y, end.z]})
    return {"reference": _reference(obj), "name": obj.Name, "kind": "axis", "direction": direction,
            "count": len(lines), "lines": lines, "warnings": []}
