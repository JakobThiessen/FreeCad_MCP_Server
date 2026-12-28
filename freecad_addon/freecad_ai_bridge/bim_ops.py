"""Bounded native BIM/Arch operations (stage 14a): structure, walls and inspection.

`Arch` is imported lazily inside the operations so FreeCAD without the Arch/BIM module keeps working.
Coordinates are document-global mm; a Level only groups objects and carries its elevation (Placement z).
"""

import math
import re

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
    if kind == "fence":
        result["sections"], result["posts"] = int(obj.NumberOfSections), int(obj.NumberOfPosts)
    if kind == "pipe":
        result["diameter_mm"], result["wall_thickness_mm"] = _mm(obj.Diameter), _mm(obj.WallThickness)
        result["length_mm"] = _mm(obj.Length)
    if kind == "rebar":
        result["amount"], result["diameter_mm"] = int(obj.Amount), _mm(obj.Diameter)
        result["bar_length_mm"], result["total_length_mm"] = _mm(obj.Length), _mm(obj.TotalLength)
    if kind in _FLAT_KINDS and not obj.Shape.isNull():
        bounds = obj.Shape.BoundBox
        result["size_mm"] = [bounds.XLength, bounds.YLength]
        if kind == "panel_sheet":
            result["fill_ratio_percent"] = float(obj.FillRatio)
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


def create_opening(doc_name: str, host: str, preset: str, width: float, height: float, offset: float,
                   sill: float = 0.0, name: str = "Opening", level: str = None, sill_board: dict = None) -> dict:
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
    if sill_board is not None:
        board, side = _sill_board(document, wall, sill_board, start, direction, local, width, sill, name, container)
        result["sill_board"] = {"name": board.Name, "side": side}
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


def create_roof(doc_name: str, base: str, thickness: float, angle: float = None, run: float = None, edges: list = None,
                overhang: float = 0.0, name: str = "Roof", level: str = None, gable_walls: dict = None) -> dict:
    """Pitched roof on a closed planar wire object. Either one slope for every edge (`angle` degrees from horizontal
    and horizontal `run` mm; rise = run * tan(angle)) or `edges`: one {angle, run} per base edge in wire order,
    where angle 90 makes a vertical gable edge (run ignored)."""
    document = _document(doc_name)
    _name(name)
    thickness = _length(thickness, "thickness")
    overhang = _number(overhang, "overhang")
    if not 0 <= overhang <= MAX_LENGTH:
        raise BridgeError("invalid_arguments", "overhang must be 0 or positive")
    if (edges is None) == (angle is None and run is None) or (edges is None and (angle is None or run is None)):
        raise BridgeError("invalid_arguments", "Give either angle and run, or edges, not both or neither")
    container = _optional_level(doc_name, level)
    profile = _object(doc_name, base)
    shape = getattr(profile, "Shape", None)
    if shape is None or shape.isNull() or not shape.Edges:
        raise BridgeError("invalid_arguments", "base must be an object with wire geometry", [_reference(profile)])
    if len(shape.Wires) != 1 or not shape.Wires[0].isClosed():
        raise BridgeError("invalid_arguments", "base must be one closed wire (open or multiple profiles give no roof)",
                          [_reference(profile)])
    count = len(shape.Wires[0].Edges)
    if edges is None:
        angle = _number(angle, "angle")
        if not 0 < angle < 90:
            raise BridgeError("invalid_arguments", "angle must be greater than 0 and less than 90 degrees")
        edges = [{"angle": angle, "run": _length(run, "run")}] * count
    if not isinstance(edges, list) or len(edges) != count:
        raise BridgeError("invalid_arguments", f"edges requires exactly {count} entries (one per base edge)")
    angles, runs = [], []
    for entry in edges:
        if not isinstance(entry, dict) or set(entry) - {"angle", "run"} or "angle" not in entry:
            raise BridgeError("invalid_arguments", "Each edge needs angle and run")
        edge_angle = _number(entry["angle"], "angle")
        if not 0 < edge_angle <= 90:
            raise BridgeError("invalid_arguments", "Edge angles must be greater than 0 and at most 90 degrees")
        angles.append(edge_angle)
        runs.append(0.0 if edge_angle == 90 else _length(entry.get("run"), "run"))
    obj = _arch().makeRoof(profile, angles=angles, run=runs, idrel=[-1] * count, thickness=[thickness], overhang=[overhang])
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a roof in the requested document")
    obj.Label = name
    _place_in_level(container, obj)
    _mark(obj, "roof")
    document.recompute()
    _check_solid(obj, "roof")
    result = inspect(doc_name, obj.Name)
    expected = max(0.0 if a == 90 else r * math.tan(math.radians(a)) for a, r in zip(angles, runs))
    result["rise_expected_mm"] = expected
    heights = [_mm(item) for item in obj.Heights]
    result["rise_native_mm"] = max(heights) if heights else None
    if heights and abs(max(heights) - expected) > 1e-3 * max(expected, 1.0):
        result["warnings"].append("run is larger than the half span: native rise is lower than run*tan(angle)")
    result["roof_height_mm"] = result["quantities"]["bbox_mm"]["max"][2] - result["quantities"]["bbox_mm"]["min"][2]
    result["edges"] = [{"angle_deg": a, "run_mm": r} for a, r in zip(angles, runs)]
    result["thickness_mm"] = thickness
    if gable_walls is not None:
        walls = _gable_walls(document, shape.Wires[0], angles, runs, gable_walls, name, container)
        result["gable_walls"] = [wall.Name for wall in walls]
    return result


STAIR_FLIGHTS = ("Straight", "HalfTurnLeft", "HalfTurnRight")
STAIR_LANDINGS = ("None", "At center")


def create_stairs(doc_name: str, length: float, width: float, height: float, steps: int,
                  position: list = None, rotation: float = 0.0, name: str = "Stairs", level: str = None,
                  flight: str = "Straight", landing: str = "None") -> dict:
    """Stair flight: `length` is the horizontal run along local X, `width` along Y, `height` the total rise.
    flight HalfTurnLeft/Right with landing "At center" gives a U-turn stair with an intermediate landing."""
    if flight not in STAIR_FLIGHTS or landing not in STAIR_LANDINGS:
        raise BridgeError("invalid_arguments", f"flight must be one of {STAIR_FLIGHTS}, landing one of {STAIR_LANDINGS}")
    if flight != "Straight" and landing != "At center":
        raise BridgeError("invalid_arguments", "A half-turn flight needs landing 'At center' (native Arch ignores the turn otherwise)")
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
    obj.Flight, obj.Landings = flight, landing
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
    straight = flight == "Straight" and landing == "None"
    if abs(riser - height / steps) > 1e-6 * height or (straight and abs(tread - length / (steps - 1)) > 1e-6 * length):
        raise BridgeError("invalid_geometry", "Native Arch stairs deviate from riser=height/steps, tread=length/(steps-1)",
                          [_reference(obj)])
    result["flight"], result["landing"] = flight, landing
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


def edit_element(doc_name: str, obj_name: str, changes: dict) -> dict:
    """Change native parameters of a wall (width, height, align, points of a generated base), a structure element
    (length, width, height) or a level (elevation, height; existing members move with it); validated before any change,
    recomputed, volume before/after reported (none for levels)."""
    document = _document(doc_name)
    obj = _object(doc_name, obj_name)
    kind = _kind(obj)
    if kind not in _EDIT_FIELDS:
        raise BridgeError("unsupported_feature", f"Editing supports walls and structure elements, not {kind or 'non-BIM objects'}",
                          [_reference(obj)])
    if not isinstance(changes, dict) or not changes:
        raise BridgeError("invalid_arguments", "changes requires at least one field")
    unknown = set(changes) - set(_EDIT_FIELDS[kind])
    if unknown:
        raise BridgeError("invalid_arguments", f"Unsupported {kind} fields {sorted(unknown)}; allowed: {list(_EDIT_FIELDS[kind])}")
    _require_ready(obj)
    values = {}
    for key, value in changes.items():
        if key == "align":
            if value not in ALIGNMENTS:
                raise BridgeError("invalid_arguments", f"align must be one of {', '.join(ALIGNMENTS)}")
            values[key] = value
        elif key == "elevation":
            values[key] = _number(value, key)
            if abs(values[key]) > MAX_COORDINATE:
                raise BridgeError("invalid_arguments", "elevation exceeds the coordinate limit")
        elif key == "points":
            if not isinstance(value, list) or not 2 <= len(value) <= MAX_POINTS:
                raise BridgeError("invalid_arguments", f"points requires 2..{MAX_POINTS} XYZ points in mm")
            vectors = [_vector(point, "points") for point in value]
            if any((b - a).Length < MIN_LENGTH for a, b in zip(vectors, vectors[1:])):
                raise BridgeError("invalid_arguments", "Consecutive points must be distinct")
            base = getattr(obj, "Base", None)
            if base is None or "MCPBimKind" not in base.PropertiesList or base.MCPBimKind != "wall_base":
                raise BridgeError("unsupported_feature", "points can only edit the base generated by bim_create_wall",
                                  [_reference(obj)])
            values[key] = vectors
        else:
            values[key] = _length(value, key)
    material = getattr(obj, "Material", None)
    if "width" in values and kind == "wall" and material is not None and getattr(material.Proxy, "Type", None) == "MultiMaterial":
        raise BridgeError("invalid_arguments", "The wall has layered material; its width equals the layer sum. Reassign layers instead",
                          [_reference(obj)])
    before = _volume(obj)
    if "align" in values:
        obj.Align = values["align"]
    if "points" in values:
        obj.Base.Points = values["points"]
    for key in ("length", "width", "height"):
        if key in values:
            setattr(obj, key.capitalize(), values[key])
    if "elevation" in values:  # a level's Elevation follows its Placement z
        placement = obj.Placement
        members = {}
        for member in getattr(obj, "Group", []):
            base = getattr(member, "Base", None)
            if base is not None and hasattr(base, "Placement") and hasattr(member, "Placement"):
                members[member] = (member.Placement, base.Placement)
        obj.Placement = FreeCAD.Placement(FreeCAD.Vector(placement.Base.x, placement.Base.y, values["elevation"]),
                                          placement.Rotation)
        shift = FreeCAD.Vector(0, 0, values["elevation"] - placement.Base.z)
        for member, (own, base_placement) in members.items():
            if not member.Placement.isSame(own, 1e-9):
                # FreeCAD 26.3 moves both the member's own Placement and its base when the level moves, which
                # lifts it twice. Keep the 1.1 result: own Placement unchanged, base shifted by the level change.
                member.Placement = own
                member.Base.Placement = FreeCAD.Placement(base_placement.Base + shift, base_placement.Rotation)
    document.recompute()
    if "Invalid" in obj.State:
        raise BridgeError("invalid_geometry", "The edit produced an invalid object", [_reference(obj)])
    if kind != "level" and (obj.Shape.isNull() or not obj.Shape.isValid() or not obj.Shape.Solids or obj.Shape.Volume <= 0):
        raise BridgeError("invalid_geometry", "The edit produced an invalid or empty shape", [_reference(obj)])
    result = inspect(doc_name, obj.Name)
    result["volume_before_mm3"], result["volume_after_mm3"] = before, _volume(obj)
    result["changed"] = sorted(values)
    return result


def _ifc_types(obj):
    return list(obj.getEnumerationsOfProperty("IfcType"))


def _read_ifc_properties(obj):
    rows = []
    for key, value in sorted(dict(obj.IfcProperties).items()):
        name, _, pset = key.partition(";;")
        value_type, _, text = value.partition(";;")
        rows.append({"name": name, "pset": pset, "type": value_type, "value": text})
    return rows


def set_ifc(doc_name: str, obj_name: str, ifc_type: str = None, properties: list = None, replace: bool = False) -> dict:
    """Read (no change fields) or set the IFC type and IFC properties of a BIM component.

    properties: [{"pset": "Pset_WallCommon", "name": "FireRating", "type": "IfcLabel", "value": "F30"}];
    an empty value removes the property; replace=True drops all properties not listed."""
    document = _document(doc_name)
    obj = _object(doc_name, obj_name)
    if "IfcType" not in obj.PropertiesList or "IfcProperties" not in obj.PropertiesList:
        raise BridgeError("invalid_arguments", "Object has no IFC data", [_reference(obj)])
    if type(replace) is not bool:
        raise BridgeError("invalid_arguments", "replace must be boolean")
    if ifc_type is not None and ifc_type not in _ifc_types(obj):
        choices = _ifc_types(obj)
        raise BridgeError("invalid_arguments", f"'{ifc_type}' is not a valid IfcType; {len(choices)} choices, e.g. {choices[:12]}",
                          [_reference(obj)])
    entries = {}
    if properties is not None:
        if not isinstance(properties, list) or len(properties) > MAX_LISTED:
            raise BridgeError("invalid_arguments", f"properties requires a list of at most {MAX_LISTED} entries")
        for entry in properties:
            if not isinstance(entry, dict) or set(entry) - {"pset", "name", "type", "value"} or "name" not in entry:
                raise BridgeError("invalid_arguments", "Each property needs name, optional pset, type and value")
            name, pset = entry["name"], entry.get("pset", "")
            if not isinstance(name, str) or not name.strip() or ";;" in name or not isinstance(pset, str) or ";;" in pset \
                    or len(name) > 128 or len(pset) > 128:
                raise BridgeError("invalid_arguments", "Property name/pset must be short strings without ';;'")
            value_type, value = entry.get("type", "IfcLabel"), entry.get("value", "")
            if value_type not in _IFC_VALUE_TYPES:
                raise BridgeError("invalid_arguments", f"type must be one of {', '.join(_IFC_VALUE_TYPES)}")
            if isinstance(value, bool):
                value = "True" if value else "False"
            elif type(value) in (int, float) and math.isfinite(value):
                value = repr(value)
            elif not isinstance(value, str) or ";;" in value or len(value) > 1024:
                raise BridgeError("invalid_arguments", "value must be a short string, number or boolean")
            entries[f"{name};;{pset}"] = f"{value_type};;{value}"
    changed = ifc_type is not None or properties is not None or replace
    if changed:
        if ifc_type is not None:
            obj.IfcType = ifc_type
        merged = {} if replace else dict(obj.IfcProperties)
        for key, value in entries.items():
            if value.partition(";;")[2] == "":
                merged.pop(key, None)
            else:
                merged[key] = value
        obj.IfcProperties = merged
        document.recompute()
    return {"reference": _reference(obj), "name": obj.Name, "ifc_type": obj.IfcType, "ifc_type_choices": len(_ifc_types(obj)),
            "properties": _read_ifc_properties(obj), "changed": changed, "warnings": []}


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


def set_material(doc_name: str, obj_name: str, name: str = None, layers: list = None, color: list = None,
                 density: str = None) -> dict:
    """Assign a single material (by name; created or reused), a layered material (walls: layer thicknesses must sum
    to the wall width) or, with neither, release the material."""
    document = _document(doc_name)
    obj = _object(doc_name, obj_name)
    if "Material" not in obj.PropertiesList or _kind(obj) is None or "Group" in obj.PropertiesList:
        raise BridgeError("invalid_arguments", "Object cannot carry a material", [_reference(obj)])
    if name is not None and layers is not None:
        raise BridgeError("invalid_arguments", "Give either name or layers, not both")
    if name is not None:
        _name(name)
    if color is not None and (not isinstance(color, list) or len(color) != 3
                              or any(type(item) not in (int, float) or not 0 <= item <= 1 for item in color)):
        raise BridgeError("invalid_arguments", "color requires three components within 0..1")
    if density is not None and (not isinstance(density, str) or not re.fullmatch(r"\d+(\.\d+)? kg/m\^3", density)):
        raise BridgeError("invalid_arguments", "density must look like '2400 kg/m^3'")
    parsed = None
    if layers is not None:
        if _kind(obj) != "wall":
            raise BridgeError("unsupported_feature", "Layered materials are supported on walls only", [_reference(obj)])
        if not isinstance(layers, list) or not 2 <= len(layers) <= 16:
            raise BridgeError("invalid_arguments", "layers requires 2..16 entries {name, thickness}")
        parsed = []
        for layer in layers:
            if not isinstance(layer, dict) or set(layer) != {"name", "thickness"}:
                raise BridgeError("invalid_arguments", "Each layer requires exactly name and thickness")
            parsed.append((_name(layer["name"], "layer name"), _length(layer["thickness"], "layer thickness")))
        total = sum(thickness for _, thickness in parsed)
        if abs(total - _mm(obj.Width)) > 1e-6 * max(1.0, total):
            raise BridgeError("invalid_arguments", f"Layer thicknesses sum to {total:g} mm but the wall width is {_mm(obj.Width):g} mm",
                              [_reference(obj)])
    before = _volume(obj)
    if parsed is not None:
        multi = _arch().makeMultiMaterial(f"{obj.Label}Layers")
        multi.Materials = [_material_object(document, layer_name) for layer_name, _ in parsed]
        multi.Thicknesses = [thickness for _, thickness in parsed]
        obj.Material = multi
    elif name is not None:
        material = _material_object(document, name)
        if color is not None:
            material.Color = tuple(float(item) for item in color) + (1.0,)
        if density is not None:
            data = dict(material.Material)
            data["Density"] = density
            material.Material = data
        obj.Material = material
    else:
        obj.Material = None
    document.recompute()
    if _volume(obj) is not None and (obj.Shape.isNull() or not obj.Shape.isValid()):
        raise BridgeError("invalid_geometry", "The material assignment produced an invalid shape", [_reference(obj)])
    return {"reference": _reference(obj), "name": obj.Name, "material": _material_summary(obj.Material),
            "volume_before_mm3": before, "volume_after_mm3": _volume(obj),
            "solids": len(obj.Shape.Solids) if _volume(obj) is not None else 0, "warnings": []}


def _leaves(root, seen=None):
    seen = set() if seen is None else seen
    if "Group" in root.PropertiesList and _kind(root) in {"project", "site", "building", "level", "building_part"}:
        for member in root.Group:
            if member.Name not in seen:
                seen.add(member.Name)
                yield from _leaves(member, seen)
    elif _kind(root) is not None and "Group" not in root.PropertiesList:
        yield root


def quantities(doc_name: str, obj_name: str = None, limit: int = 64) -> dict:
    """Quantities of one element or of everything under a project/site/building/level (document when omitted):
    per element rows (bounded) and totals by kind. Wall volume is net of openings; walls also report length and side area."""
    document = _document(doc_name)
    if type(limit) is not int or not 1 <= limit <= MAX_LISTED:
        raise BridgeError("invalid_arguments", f"limit must be an integer within 1..{MAX_LISTED}")
    if obj_name is None:
        roots = [obj for obj in document.Objects if _kind(obj) in {"project"} or (
            _kind(obj) in {"site", "building", "level", "building_part"} and not _parents(obj))]
        elements = [leaf for root in roots for leaf in _leaves(root)]
        loose = [obj for obj in document.Objects if _kind(obj) is not None and "Group" not in obj.PropertiesList
                 and not _parents(obj)]
        elements += [obj for obj in loose if obj not in elements]
        scope = {"document": doc_name}
    else:
        root = _object(doc_name, obj_name)
        if _kind(root) is None:
            raise BridgeError("invalid_arguments", "Object is not an Arch/BIM object", [_reference(root)])
        elements = list(_leaves(root))
        scope = _reference(root)
    rows, totals = [], {}
    for obj in elements:
        _require_ready(obj)
        kind = _kind(obj)
        row = {"reference": _reference(obj), "label": obj.Label, "kind": kind, "volume_mm3": _volume(obj)}
        total = totals.setdefault(kind, {"count": 0, "volume_mm3": 0.0})
        total["count"] += 1
        total["volume_mm3"] += row["volume_mm3"] or 0.0
        if kind == "wall":
            row["length_mm"], row["side_area_mm2"] = _mm(obj.Length), _mm(obj.Area)
            total["length_mm"] = total.get("length_mm", 0.0) + row["length_mm"]
            total["side_area_mm2"] = total.get("side_area_mm2", 0.0) + row["side_area_mm2"]
        rows.append(row)
    return {"scope": scope, "element_count": len(rows), "elements": rows[:limit], "truncated": len(rows) > limit,
            "totals": totals, "warnings": []}


def create_axis_system(doc_name: str, axes: list, name: str = "AxisSystem") -> dict:
    """Group existing axes objects (made by bim_create_axes) into a native Arch axis system."""
    document = _document(doc_name)
    _name(name)
    if not isinstance(axes, list) or not 1 <= len(axes) <= 16 or len(set(axes)) != len(axes):
        raise BridgeError("invalid_arguments", "axes requires 1..16 distinct axes object names")
    members = []
    for item in axes:
        axis = _object(doc_name, _name(item, "axes"))
        if _kind(axis) != "axis":
            raise BridgeError("invalid_arguments", f"'{item}' is not an axes object", [_reference(axis)])
        members.append(axis)
    obj = _arch().makeAxisSystem(members, name=name)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create an axis system in the requested document")
    obj.Label = name
    _mark(obj, "axis_system")
    document.recompute()
    if "Invalid" in obj.State or [axis.Name for axis in obj.Axes] != [axis.Name for axis in members]:
        raise BridgeError("invalid_geometry", "Native Arch did not keep the requested axes", [_reference(obj)])
    return {"reference": _reference(obj), "name": obj.Name, "kind": "axis_system",
            "axes": [_reference(axis) for axis in obj.Axes], "warnings": []}


def _sizes(values, count, total, label):
    if values is None:
        return None
    if not isinstance(values, list) or len(values) != count:
        raise BridgeError("invalid_arguments", f"{label} requires exactly {count} sizes")
    sizes = [_length(item, label) for item in values]
    if abs(sum(sizes) - total) > 1e-6 * total:
        raise BridgeError("invalid_arguments", f"{label} sum to {sum(sizes):g} mm but the grid spans {total:g} mm")
    return sizes


def create_grid(doc_name: str, width: float, height: float, rows: int, columns: int, position: list = None,
                name: str = "Grid", row_sizes: list = None, column_sizes: list = None) -> dict:
    """Native Arch grid: `rows` x `columns` cells spanning width (X) x height (Y) mm from position. Optional
    row_sizes/column_sizes (mm, summing to height/width) give unequal cells; rows are listed top-down towards -Y from the origin."""
    document = _document(doc_name)
    _name(name)
    width, height = _length(width, "width"), _length(height, "height")
    for label, value in (("rows", rows), ("columns", columns)):
        if type(value) is not int or not 1 <= value <= 200:
            raise BridgeError("invalid_arguments", f"{label} must be an integer within 1..200")
    origin = _vector(position if position is not None else [0, 0, 0], "position")
    row_sizes, column_sizes = _sizes(row_sizes, rows, height, "row_sizes"), _sizes(column_sizes, columns, width, "column_sizes")
    obj = _arch().makeGrid(name=name)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a grid in the requested document")
    obj.Rows, obj.Columns, obj.Width, obj.Height = rows, columns, width, height
    if row_sizes is not None:
        obj.RowSize = row_sizes
    if column_sizes is not None:
        obj.ColumnSize = column_sizes
    obj.Placement = FreeCAD.Placement(origin, FreeCAD.Rotation())
    obj.Label = name
    _mark(obj, "grid")
    document.recompute()
    box = obj.Shape.BoundBox
    if "Invalid" in obj.State or obj.Shape.isNull() or abs(box.XLength - width) > 1e-6 * width \
            or abs(box.YLength - height) > 1e-6 * height:
        raise BridgeError("invalid_geometry", "Native Arch grid does not span the requested width x height", [_reference(obj)])
    x_lines = sorted({round(vertex.Point.x, 6) for edge in obj.Shape.Edges for vertex in edge.Vertexes})
    y_lines = sorted({round(vertex.Point.y, 6) for edge in obj.Shape.Edges for vertex in edge.Vertexes})
    return {"reference": _reference(obj), "name": obj.Name, "kind": "grid", "rows": rows, "columns": columns,
            "x_lines_mm": x_lines, "y_lines_mm": y_lines, "bbox_mm": {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]}, "warnings": []}


# ---- stage 14c-2: spaces (B20), schedules (B31), section planes (B32) ----

SCHEDULE_QUANTITIES = {"count": ("count", ""), "volume": ("Shape.Volume", "m^3"), "length": ("Length", "m"),
                       "area": ("Area", "m^2")}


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


def create_space(doc_name: str, name: str = "Space", walls: list = None, base: str = None, level: str = None) -> dict:
    """Room from either `walls` (a closed ring of >= 3 walls, convex or not; their inner faces bound the room) or a closed solid
    `base`. The room must be enclosed: a space reaching the outer extent of the walls is rejected as open."""
    document = _document(doc_name)
    _name(name)
    if (walls is None) == (base is None):
        raise BridgeError("invalid_arguments", "Give either walls or base")
    container = _optional_level(doc_name, level)
    boundaries, outer, mode_note = None, None, None
    if walls is not None:
        if not isinstance(walls, list) or not 3 <= len(walls) <= 64 or len(set(walls)) != len(walls):
            raise BridgeError("invalid_arguments", "walls requires 3..64 distinct wall names")
        objects = [_object(doc_name, _name(item, "walls")) for item in walls]
        for item in objects:
            if _kind(item) != "wall":
                raise BridgeError("invalid_arguments", f"'{item.Name}' is not a wall", [_reference(item)])
            _require_ready(item)
        outer = FreeCAD.BoundBox()
        for item in objects:
            outer.add(item.Shape.BoundBox)
        boundaries, outline, convex = _wall_inner_faces(objects)
        if not convex:
            # Arch cuts a room with the infinite planes of its boundary faces, which is only right for convex rooms:
            # a non-convex ring becomes a room solid (outline minus the walls), a snapshot that is not parametric.
            import Part  # noqa: F401  (imported for its side effects / availability check)
            floor = min(item.Shape.BoundBox.ZMin for item in objects)
            top = min(item.Shape.BoundBox.ZMax for item in objects)
            if top - floor <= MIN_LENGTH:
                raise BridgeError("invalid_geometry", "The walls have no common height range")
            prism = outline.copy()
            prism.translate(FreeCAD.Vector(0, 0, floor - prism.BoundBox.ZMin))
            prism = prism.extrude(FreeCAD.Vector(0, 0, top - floor))
            cutter = objects[0].Shape.copy()
            for item in objects[1:]:
                cutter = cutter.fuse(item.Shape)
            rooms = [solid for solid in prism.cut(cutter).Solids if solid.Volume > 1.0]
            if len(rooms) != 1:
                raise BridgeError("invalid_geometry", f"The walls enclose {len(rooms)} separate rooms; expected exactly one",
                                  [_reference(item) for item in objects])
            solid = document.addObject("Part::Feature", f"{name}Base")
            solid.Shape = rooms[0]
            _mark(solid, "space_base")
            boundaries, mode_note = None, "non-convex ring: room is a solid snapshot, not parametric to the walls"
    else:
        solid = _object(doc_name, _name(base, "base"))
        if getattr(solid, "Shape", None) is None or solid.Shape.isNull() or not solid.Shape.Solids \
                or len(solid.Shape.Solids) != 1 or not solid.Shape.isValid():
            raise BridgeError("invalid_arguments", "base must be one valid closed solid", [_reference(solid)])
    obj = _arch().makeSpace(None if boundaries else solid)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a space in the requested document")
    if boundaries:
        obj.Boundaries = boundaries
    obj.Label = name
    _place_in_level(container, obj)
    _mark(obj, "space")
    document.recompute()
    if "Invalid" in obj.State or obj.Shape.isNull() or not obj.Shape.Solids or not obj.Shape.isValid():
        raise BridgeError("invalid_geometry", "No closed room could be computed (open or inconsistent boundaries)",
                          [_reference(obj)])
    box = obj.Shape.BoundBox
    if outer is not None and (box.XMin <= outer.XMin + 1e-6 or box.XMax >= outer.XMax - 1e-6
                              or box.YMin <= outer.YMin + 1e-6 or box.YMax >= outer.YMax - 1e-6):
        raise BridgeError("invalid_geometry", "The room is open: the walls do not enclose it", [_reference(obj)])
    result = inspect(doc_name, obj.Name)
    result["area_mm2"] = _mm(obj.Area)
    result["area_m2"] = _mm(obj.Area) / 1e6
    result["mode"] = "walls" if walls is not None else "base"
    result["boundary_count"] = len(boundaries) if boundaries else 0
    if mode_note:
        result["warnings"].append(mode_note)
    return result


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


def create_schedule(doc_name: str, name: str, rows: list) -> dict:
    """Native Arch schedule written to a spreadsheet. rows: [{label, quantity: count|volume|length|area, objects: [names or
    containers], kind / ifc_type / material: optional element filters (IFC property columns are not supported)}]. length/area need walls (side area). The sheet values are
    verified against the element quantities (native output is rounded to 2 decimals)."""
    document = _document(doc_name)
    _name(name)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 32:
        raise BridgeError("invalid_arguments", "rows requires 1..32 entries")
    plan = []
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"label", "quantity", "objects", "kind", "ifc_type", "material"} or row.get("quantity") not in SCHEDULE_QUANTITIES:
            raise BridgeError("invalid_arguments", f"Each row needs label, objects and quantity one of {list(SCHEDULE_QUANTITIES)}")
        label = _name(row.get("label"), "label")
        elements = _schedule_objects(doc_name, row)
        if not elements:
            raise BridgeError("invalid_arguments", f"Row '{label}' selects no elements")
        quantity = row["quantity"]
        for element in elements:
            _require_ready(element)
            if quantity in ("length", "area") and _kind(element) != "wall":
                raise BridgeError("invalid_arguments", f"Row '{label}': {quantity} is only available for walls; use kind 'wall'",
                                  [_reference(element)])
            if quantity == "volume" and _volume(element) is None:
                raise BridgeError("invalid_arguments", f"Row '{label}': '{element.Label}' has no solid volume", [_reference(element)])
        plan.append((label, quantity, elements))

    def expected(quantity, elements):
        if quantity == "count":
            return float(len(elements))
        if quantity == "volume":
            return sum(_volume(element) for element in elements) / 1e9
        if quantity == "length":
            return sum(_mm(element.Length) for element in elements) / 1e3
        return sum(_mm(element.Area) for element in elements) / 1e6

    schedule = _arch().makeSchedule()
    schedule.AutoUpdate = False
    schedule.Operation = [label for label, _, _ in plan]
    schedule.Value = [SCHEDULE_QUANTITIES[quantity][0] for _, quantity, _ in plan]
    schedule.Unit = [SCHEDULE_QUANTITIES[quantity][1] for _, quantity, _ in plan]
    schedule.Objects = [";".join(element.Name for element in elements) for _, _, elements in plan]
    schedule.Filter = [""] * len(plan)
    schedule.CreateSpreadsheet = True
    schedule.Label = name
    _mark(schedule, "schedule")
    schedule.Proxy.execute(schedule)
    schedule.Proxy.setSpreadsheetData(schedule, force=True)
    document.recompute()
    sheet = schedule.Proxy.getSpreadSheet(schedule)
    if sheet is None or sheet.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not write the schedule spreadsheet", [_reference(schedule)])
    sheet.Label = f"{name}Sheet"
    result_rows = []
    for index, (label, quantity, elements) in enumerate(plan, start=2):
        raw = sheet.getContents(f"B{index}")
        try:
            value = float(sheet.get(f"B{index}"))
        except (ValueError, TypeError) as error:
            raise BridgeError("invalid_geometry", f"Schedule row '{label}' produced no number ({raw})", [_reference(sheet)]) from error
        wanted = expected(quantity, elements)
        if abs(value - wanted) > 0.005 + 1e-6 * abs(wanted):
            raise BridgeError("invalid_geometry", f"Schedule row '{label}' = {value} deviates from quantities {wanted}",
                              [_reference(sheet)])
        result_rows.append({"label": label, "quantity": quantity, "value": value, "unit": SCHEDULE_QUANTITIES[quantity][1],
                            "element_count": len(elements)})
    return {"reference": _reference(schedule), "name": schedule.Name, "kind": "schedule", "sheet": _reference(sheet),
            "rows": result_rows, "warnings": []}


SECTION_PLANES = {"xy": (0, 0, 1), "xz": (0, 1, 0), "yz": (1, 0, 0)}


def create_section_plane(doc_name: str, plane: str, offset: float, objects: list, name: str = "Section") -> dict:
    """Section plane through the given objects/containers at `offset` mm along the plane normal (xy: z, xz: y, yz: x).
    Reports the cut regions per element (area and extents) computed from the solids."""
    document = _document(doc_name)
    _name(name)
    if plane not in SECTION_PLANES:
        raise BridgeError("invalid_arguments", f"plane must be one of {', '.join(SECTION_PLANES)}")
    offset = _number(offset, "offset")
    if abs(offset) > MAX_COORDINATE:
        raise BridgeError("invalid_arguments", "offset exceeds the coordinate limit")
    elements = _schedule_objects(doc_name, {"objects": objects})
    if not elements:
        raise BridgeError("invalid_arguments", "objects select no elements")
    normal = FreeCAD.Vector(*SECTION_PLANES[plane])
    import Part
    regions, total = [], 0.0
    for element in elements:
        _require_ready(element)
        shape = element.Shape
        if shape.isNull() or not shape.Solids:
            continue
        wires = shape.slice(normal, offset)
        faces = [Part.Face(wire) for wire in wires if wire.isClosed()]
        if not faces:
            continue
        fused = faces[0].fuse(faces[1:]) if len(faces) > 1 else faces[0]
        area = sum(face.Area for face in fused.Faces)
        box = fused.BoundBox
        total += area
        regions.append({"reference": _reference(element), "kind": _kind(element), "area_mm2": area,
                        "extent_mm": [box.XLength, box.YLength, box.ZLength]})
    if not regions:
        raise BridgeError("invalid_arguments", "The plane does not cut any of the selected elements",
                          [_reference(element) for element in elements[:8]])
    obj = _arch().makeSectionPlane(elements)
    if obj is None or obj.Document is not document:
        raise BridgeError("operation_failed", "Native Arch did not create a section plane in the requested document")
    centre = obj.Placement.Base
    anchor = FreeCAD.Vector(centre)
    anchor = anchor + normal * (offset - anchor.dot(normal))
    obj.Placement = FreeCAD.Placement(anchor, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), normal))
    obj.Label = name
    _mark(obj, "section_plane")
    document.recompute()
    return {"reference": _reference(obj), "name": obj.Name, "kind": "section_plane", "plane": plane, "offset_mm": offset,
            "regions": regions[:MAX_LISTED], "region_count": len(regions), "total_area_mm2": total,
            "objects": [_reference(element) for element in elements[:MAX_LISTED]], "warnings": []}


def create_section_view(doc_name: str, page: str, section_plane: str, scale: float = 1.0, x: float = 100.0,
                        y: float = 100.0, name: str = "SectionView") -> dict:
    """TechDraw view of a BIM section plane on an existing TechDraw page (native DrawViewArch). Needs the FreeCAD GUI
    session (the Arch section drawing is rendered there); an empty drawing fails with invalid_geometry."""
    import re
    document = _document(doc_name)
    _name(name)
    scale = _number(scale, "scale")
    if not 0.001 <= scale <= 1000:
        raise BridgeError("invalid_arguments", "scale must be within 0.001..1000")
    x, y = _number(x, "x"), _number(y, "y")
    if abs(x) > 1e5 or abs(y) > 1e5:
        raise BridgeError("invalid_arguments", "x and y must be within +-1e5 mm")
    page_object = _object(doc_name, _name(page, "page"))
    if page_object.TypeId != "TechDraw::DrawPage":
        raise BridgeError("invalid_arguments", "page must be a TechDraw page", [_reference(page_object)])
    plane = _object(doc_name, _name(section_plane, "section_plane"))
    if _kind(plane) != "section_plane":
        raise BridgeError("invalid_arguments", "section_plane must be a BIM section plane", [_reference(plane)])
    view = document.addObject("TechDraw::DrawViewArch", name)
    page_object.addView(view)
    view.Source = plane
    view.Scale = scale
    view.X, view.Y = x, y
    view.Label = name
    document.recompute()
    drawing = view.Symbol or ""
    paths = re.findall(r'<path[^>]* d=" ([^"]*)"', drawing)
    numbers = [float(item) for path in paths for item in re.findall(r"-?\d+(?:\.\d+)?", path)]
    if "Invalid" in view.State or not paths:
        raise BridgeError("invalid_geometry", "The section view is empty (no GUI session or the plane cuts nothing)",
                          [_reference(view), _reference(plane)])
    xs = numbers[0::2]
    ys = numbers[1::2]
    return {"reference": _reference(view), "name": view.Name, "kind": "section_view", "page": _reference(page_object),
            "section_plane": _reference(plane), "scale": scale, "path_count": len(paths),
            "extent_mm": [max(xs) - min(xs), max(ys) - min(ys)], "warnings": []}


# --- Stage 14d: IFC4 export, inspection (IfcOpenShell, read-only) and NativeIFC import --------------------------

IFC_MAX_BYTES = 64 * 1024 * 1024
IFC_MAX_ELEMENTS = 2000
IFC_VOLUME_TOLERANCE = 0.005   # relative deviation between model and IFC geometry that is still reported as verified
IFC_IMPORT_LOSSES = ("NativeIFC import creates one geometry-only IFC project object: Arch walls, levels, openings, "
                     "materials and IFC properties are not recreated as editable bim_* objects",
                     "bim_edit_element/bim_set_* do not apply to the imported object")


def _ifc_path(path, writing=False):
    from pathlib import Path

    if not isinstance(path, str):
        raise BridgeError("invalid_arguments", "An absolute .ifc path is required")
    target = Path(path)
    if not target.is_absolute() or target.suffix.lower() != ".ifc":
        raise BridgeError("invalid_arguments", "path must be absolute and end in .ifc")
    if writing:
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise BridgeError("invalid_arguments", "Existing parent directory and regular output file required")
    elif not target.is_file() or not 0 < target.stat().st_size <= IFC_MAX_BYTES:
        raise BridgeError("invalid_arguments", "Input must be a nonempty regular .ifc file of at most 64 MiB")
    return target.resolve()


def _mesh_volume(verts, faces):
    total = 0.0
    for index in range(0, len(faces), 3):
        a, b, c = (verts[faces[index + k] * 3: faces[index + k] * 3 + 3] for k in range(3))
        total += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    return abs(total)


def _ifc_summary(path, geometry=True) -> dict:
    """Read an IFC file with IfcOpenShell only (no FreeCAD document): schema, entity counts, spatial structure and, per
    element, the volume of its (triangulated) geometry in mm^3."""
    from collections import Counter

    try:
        import ifcopenshell
        import ifcopenshell.geom
        import ifcopenshell.util.element as element_util
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"IfcOpenShell is not available: {error}") from error
    try:
        model = ifcopenshell.open(str(path))
    except Exception as error:  # IfcOpenShell raises its own error types for damaged or foreign files
        raise BridgeError("invalid_ifc", f"Not a readable IFC file: {error}") from error
    projects = model.by_type("IfcProject")
    if not projects:
        raise BridgeError("invalid_ifc", "The file contains no IfcProject")
    elements = [item for item in model.by_type("IfcElement") if not item.is_a("IfcOpeningElement")]
    counts = Counter(item.is_a() for item in elements)
    spatial = []

    def walk(node, parent, depth):
        count = sum(len(rel.RelatedElements) for rel in getattr(node, "ContainsElements", None) or [])
        spatial.append({"type": node.is_a(), "name": node.Name, "parent": parent, "element_count": count})
        if depth < 12:
            for rel in getattr(node, "IsDecomposedBy", None) or []:
                for child in rel.RelatedObjects:
                    walk(child, node.Name, depth + 1)

    walk(projects[0], None, 0)
    settings = ifcopenshell.geom.settings()
    rows, totals, failed = [], {}, 0
    for item in elements[:IFC_MAX_ELEMENTS]:
        container = element_util.get_container(item)
        row = {"id": item.id(), "global_id": item.GlobalId, "type": item.is_a(), "name": item.Name,
               "container": container.Name if container else None}
        if geometry:
            try:
                shape = ifcopenshell.geom.create_shape(settings, item)
                row["volume_mm3"] = _mesh_volume(shape.geometry.verts, shape.geometry.faces) * 1e9
                total = totals.setdefault(item.is_a(), {"count": 0, "volume_mm3": 0.0})
                total["count"] += 1
                total["volume_mm3"] += row["volume_mm3"]
            except Exception:  # elements without a body representation
                row["volume_mm3"] = None
                failed += 1
        rows.append(row)
    warnings = []
    if len(elements) > IFC_MAX_ELEMENTS:
        warnings.append(f"Only the first {IFC_MAX_ELEMENTS} of {len(elements)} elements are listed")
    if failed:
        warnings.append(f"{failed} elements have no computable body geometry")
    return {"schema": model.schema, "entity_count": len(list(model)), "element_count": len(elements),
            "element_types": dict(counts), "spatial_structure": spatial, "elements": rows[:MAX_LISTED],
            "elements_listed": min(len(rows), MAX_LISTED), "totals": totals,
            "total_volume_mm3": sum(item["volume_mm3"] for item in totals.values()), "units": "mm (volumes in mm^3)",
            "warnings": warnings, "_all_elements": rows}


def inspect_ifc(path: str, doc_name: str = None) -> dict:
    """Inspect an IFC file without importing it (IfcOpenShell): schema, entity counts per type, spatial structure and
    per-element geometry volumes in mm^3. A damaged or foreign file fails with invalid_ifc."""
    target = _ifc_path(path)
    summary = _ifc_summary(target)
    summary.pop("_all_elements")
    summary["file_name"] = str(target)
    summary["bytes"] = target.stat().st_size
    return summary


def export_ifc(doc_name: str, objects: list, path: str, overwrite: bool = False) -> dict:
    """IFC4 export of BIM objects/containers (project, site, building, level or elements) with the native exporter. The
    file is staged beside the target and published atomically (no clobber unless overwrite=true) and then read back:
    schema, element counts and per-element volumes are compared with the model."""
    import os
    import tempfile

    _document(doc_name)  # validates the document reference
    target = _ifc_path(path, writing=True)
    if type(overwrite) is not bool:
        raise BridgeError("invalid_arguments", "overwrite must be boolean")
    if not isinstance(objects, list) or not 1 <= len(objects) <= 64 or len(set(objects)) != len(objects):
        raise BridgeError("invalid_arguments", "objects requires 1..64 distinct object or container names")
    roots = []
    for item in objects:
        root = _object(doc_name, _name(item, "objects"))
        if _kind(root) is None:
            raise BridgeError("invalid_arguments", f"'{item}' is not an Arch/BIM object", [_reference(root)])
        roots.append(root)
    leaves = [leaf for root in roots for leaf in _leaves(root)]
    solids = []
    for leaf in leaves:
        _require_ready(leaf)
        if _volume(leaf) is not None and leaf not in solids:
            solids.append(leaf)
    if not solids:
        raise BridgeError("invalid_arguments", "The selection contains no BIM element with a solid", [_reference(root) for root in roots])
    if target.exists() and not overwrite:
        raise BridgeError("file_exists", "Existing output requires overwrite=true")
    try:
        import importers.exportIFC as exporter
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"The native IFC exporter is not available: {error}") from error
    with tempfile.TemporaryDirectory(prefix="freecad-ifc-", dir=target.parent) as directory:
        from pathlib import Path

        staged = Path(directory) / "model.ifc"
        preferences = exporter.getPreferences()
        preferences["SCHEMA"] = "IFC4"
        exporter.export(roots, str(staged), preferences=preferences)
        if not staged.is_file() or not staged.stat().st_size:
            raise BridgeError("file_write_failed", "The native IFC exporter produced no file")
        summary = _ifc_summary(staged)
        if summary["schema"] != "IFC4":
            raise BridgeError("unsupported_feature", f"The exporter wrote {summary['schema']}, not IFC4")
        try:
            if overwrite:
                os.replace(staged, target)
            else:
                os.link(staged, target)
        except FileExistsError as error:
            raise BridgeError("file_exists", "Output appeared during export; not overwritten") from error
    rows = summary.pop("_all_elements")
    by_name = {}
    for row in rows:
        by_name.setdefault(row["name"], []).append(row)
    comparison, unmatched = [], []
    for element in solids:
        candidates = by_name.get(element.Label) or []
        if len(candidates) != 1 or candidates[0]["volume_mm3"] is None:
            unmatched.append(_reference(element))
            continue
        expected, actual = _volume(element), candidates[0]["volume_mm3"]
        comparison.append({"reference": _reference(element), "ifc_type": candidates[0]["type"], "model_volume_mm3": expected,
                           "ifc_volume_mm3": actual, "deviation": abs(actual - expected) / expected if expected else 0.0})
    deviating = [item for item in comparison if item["deviation"] > IFC_VOLUME_TOLERANCE]
    warnings = list(summary["warnings"])
    if unmatched:
        warnings.append(f"{len(unmatched)} model elements could not be matched one-to-one to an IFC element by name")
    if deviating:
        warnings.append(f"{len(deviating)} elements deviate more than {IFC_VOLUME_TOLERANCE:.1%} in volume from the IFC geometry")
    return {"file_name": str(target), "bytes": target.stat().st_size, "schema": summary["schema"],
            "element_count": summary["element_count"], "element_types": summary["element_types"],
            "spatial_structure": summary["spatial_structure"], "totals": summary["totals"],
            "total_volume_mm3": summary["total_volume_mm3"],
            "model_element_count": len(solids), "model_volume_mm3": sum(_volume(item) for item in solids),
            "verified": not unmatched and not deviating, "comparison": comparison[:MAX_LISTED], "unmatched": unmatched[:MAX_LISTED],
            "references": [_reference(root) for root in roots], "units": "mm (volumes in mm^3)", "warnings": warnings}


def import_ifc(doc_name: str, path: str, separate_elements: bool = False) -> dict:
    """With separate_elements every IFC element becomes its own object below building and storey containers.

    Import an IFC file with the NativeIFC importer (the legacy importer is broken on FreeCAD 1.1.4). The result is one
    geometry-only IFC project object; the geometry volume is compared with the IFC file read by IfcOpenShell."""
    document = _document(doc_name)
    if type(separate_elements) is not bool:
        raise BridgeError("invalid_arguments", "separate_elements must be boolean")
    target = _ifc_path(path)
    summary = _ifc_summary(target)
    summary.pop("_all_elements")
    if separate_elements and summary["element_count"] > IFC_MAX_ELEMENTS:
        raise BridgeError("limit_exceeded", f"separate_elements is limited to {IFC_MAX_ELEMENTS} elements")
    try:
        from nativeifc import ifc_import
    except ImportError as error:
        raise BridgeError("unsupported_feature", f"NativeIFC is not available: {error}") from error
    before = {obj.Name for obj in document.Objects}
    try:
        # silent + explicit options: the interactive option dialog of NativeIFC must never open (it would block the GUI);
        # singledoc=False adds an IFC project object instead of converting/locking the whole document
        ifc_import.insert(str(target), document.Name, strategy=2 if separate_elements else 0, shapemode=0, switchwb=False, silent=True, singledoc=False)
    except Exception as error:
        raise BridgeError("operation_failed", f"NativeIFC import failed: {error}") from error
    document.recompute()
    created = [obj for obj in document.Objects if obj.Name not in before]
    solids = [obj for obj in created if hasattr(obj, "Shape") and not obj.Shape.isNull() and obj.Shape.Solids]
    if not solids:
        raise BridgeError("invalid_geometry", "The IFC import produced no solid geometry", [_reference(obj) for obj in created[:8]])
    volume = sum(obj.Shape.Volume for obj in solids)
    expected = summary["total_volume_mm3"]
    deviation = abs(volume - expected) / expected if expected else 0.0
    warnings = list(IFC_IMPORT_LOSSES) + summary["warnings"]
    if deviation > IFC_VOLUME_TOLERANCE:
        warnings.append(f"Imported volume deviates {deviation:.2%} from the IFC geometry")
    result = {"reference": _reference(solids[0]), "references": [_reference(obj) for obj in created[:MAX_LISTED]],
            "file_name": str(target), "schema": summary["schema"], "element_count": summary["element_count"],
            "element_types": summary["element_types"], "volume_mm3": volume, "ifc_volume_mm3": expected,
            "deviation": deviation, "verified": deviation <= IFC_VOLUME_TOLERANCE, "units": "mm (volumes in mm^3)",
            "losses": list(IFC_IMPORT_LOSSES), "warnings": warnings}
    if separate_elements:
        losses = ["Elements are NativeIFC objects (own geometry, IFC class, level), not parametric Arch walls or windows",
                  "bim_edit_element/bim_set_* do not apply to the imported objects"]
        result["losses"], result["warnings"] = losses, losses + warnings[len(IFC_IMPORT_LOSSES):]
        # everything with faces except containers and axis annotations; windows arrive as faces without a solid
        elements = [obj for obj in created if getattr(obj, "IfcClass", "") not in ("IfcProject", "IfcAnnotation")
                    and hasattr(obj, "Shape") and not obj.Shape.isNull() and obj.Shape.Faces]
        result["elements"] = []
        for obj in elements[:MAX_LISTED]:
            parent = next((item for item in obj.InList if getattr(item, "IfcType", "") == "Building Storey"
                           or getattr(item, "IfcClass", "") == "IfcBuildingStorey"), None)
            result["elements"].append({"reference": _reference(obj), "label": obj.Label,
                                       "ifc_class": getattr(obj, "IfcClass", None),
                                       "volume_mm3": obj.Shape.Volume if obj.Shape.Solids else None,
                                       "level": parent.Label if parent else None})
        result["listed_elements"] = len(result["elements"])
        result["element_objects"] = len(elements)
    return result


ELEMENT_KINDS = ("panel", "curtain_wall", "frame", "equipment", "railing")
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


def create_element(doc_name: str, kind: str, position: list = None, rotation: float = 0.0, length: float = None,
                   width: float = None, height: float = None, thickness: float = None, points: list = None,
                   profile_width: float = None, profile_height: float = None, vertical_sections: int = None,
                   horizontal_sections: int = None, stairs_name: str = None, name: str = "Element",
                   level: str = None) -> dict:
    """Native Arch panel, curtain wall, frame, equipment or stair railing (B16-B18).

    panel: length x width plate of `thickness` (position = corner, local X/Y); equipment: box length x width x height;
    curtain_wall: polyline `points`, `height`, optional `vertical_sections`/`horizontal_sections` (>=1);
    frame: closed polygon `points` swept with a rectangular profile `profile_width` x `profile_height`;
    railing: native railings (Pipe parts: upper and lower rail on both sides, listed in `parts`) along the existing Arch
    Stairs object `stairs_name`; `volume_mm3_total` sums all parts.
    """
    document = _document(doc_name)
    if kind not in ELEMENT_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {', '.join(ELEMENT_KINDS)}")
    _name(name)
    rotation = _number(rotation, "rotation")
    if abs(rotation) > 360:
        raise BridgeError("invalid_arguments", "rotation must be within +-360 degrees")
    origin = _vector(position if position is not None else [0, 0, 0], "position")
    container = _optional_level(doc_name, level)
    allowed = {"panel": {"length", "width", "thickness"}, "equipment": {"length", "width", "height"},
               "curtain_wall": {"points", "height", "vertical_sections", "horizontal_sections"},
               "frame": {"points", "profile_width", "profile_height"}, "railing": {"stairs_name"}}[kind]
    given = {"length": length, "width": width, "height": height, "thickness": thickness, "points": points,
             "profile_width": profile_width, "profile_height": profile_height, "vertical_sections": vertical_sections,
             "horizontal_sections": horizontal_sections, "stairs_name": stairs_name}
    stray = sorted(key for key, value in given.items() if value is not None and key not in allowed)
    missing = sorted(key for key in allowed if given[key] is None and not key.endswith("_sections"))
    if stray or missing:
        raise BridgeError("invalid_arguments", f"kind '{kind}' needs {sorted(k for k in allowed if not k.endswith('_sections'))}"
                          f" and accepts {sorted(allowed)}; missing {missing}, not allowed {stray}")
    arch = _arch()
    import Draft

    helpers, before = [], {item.Name for item in document.Objects}
    try:
        if kind == "panel":
            outline = Draft.make_rectangle(_length(length, "length"), _length(width, "width"), face=True)
            helpers.append(outline)
            obj = arch.makePanel(outline, thickness=_length(thickness, "thickness"))
        elif kind == "equipment":
            box = document.addObject("Part::Box", name + "Shape")
            box.Length, box.Width, box.Height = _length(length, "length"), _length(width, "width"), _length(height, "height")
            helpers.append(box)
            obj = arch.makeEquipment(box)
        elif kind == "curtain_wall":
            path = Draft.make_wire(_element_points(points, 2), closed=False)
            helpers.append(path)
            obj = arch.makeCurtainWall(path)
            obj.Height = _length(height, "height")
            for label, attribute in (("vertical_sections", "VerticalSections"), ("horizontal_sections", "HorizontalSections")):
                value = given[label]
                if value is not None:
                    if type(value) is not int or not 1 <= value <= 200:
                        raise BridgeError("invalid_arguments", f"{label} must be an integer within 1..200")
                    setattr(obj, attribute, value)
        elif kind == "frame":
            vectors = _element_points(points, 3)
            path = Draft.make_wire(vectors, closed=True)
            profile = Draft.make_rectangle(_length(profile_width, "profile_width"), _length(profile_height, "profile_height"), face=True)
            helpers += [path, profile]
            obj = arch.makeFrame(path, profile)
        else:
            stairs = _object(doc_name, _name(stairs_name, "stairs_name"))
            if getattr(getattr(stairs, "Proxy", None), "Type", None) != "Stairs":
                raise BridgeError("invalid_arguments", f"'{stairs.Name}' is not an Arch Stairs object", [_reference(stairs)])
            arch.makeRailing([stairs])  # native Arch returns nothing: it creates Pipe objects along both stair sides
            parts = [item for item in document.Objects if item.Name not in before
                     and getattr(getattr(item, "Proxy", None), "Type", None) == "Pipe"]
            if not parts:
                raise BridgeError("operation_failed", "Native Arch created no railing for these stairs", [_reference(stairs)])
            for number, part in enumerate(parts, start=1):
                part.Label = f"{name} {number}"
                _place_in_level(container, part)
                _mark(part, "railing")
            document.recompute()
            for part in parts:
                if "Invalid" in part.State or part.Shape.isNull() or not part.Shape.isValid() or part.Shape.Volume <= 0:
                    raise BridgeError("invalid_geometry", "Native Arch produced an invalid or empty railing part", [_reference(part)])
            result = inspect(doc_name, parts[0].Name)
            result["parts"] = [part.Name for part in parts]
            result["volume_mm3_total"] = sum(part.Shape.Volume for part in parts)
            return result
        if obj is None or obj.Document is not document:
            raise BridgeError("operation_failed", "Native Arch did not create the element in the requested document")
        obj.Label = name
        obj.Placement = FreeCAD.Placement(origin, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), rotation))
        _hide(*helpers)
        _place_in_level(container, obj)
        _mark(obj, kind)
        document.recompute()
        invalid = ("Invalid" in obj.State or obj.Shape.isNull() or not obj.Shape.isValid() or obj.Shape.Volume <= 0
                   or not (obj.Shape.Solids or kind in ("curtain_wall", "frame") and obj.Shape.Faces))
        if invalid:
            raise BridgeError("invalid_geometry", f"Native Arch produced an invalid or empty {kind}", [_reference(obj)])
    except BridgeError:
        _discard(document, before)
        raise
    except Exception as error:
        _discard(document, before)
        raise BridgeError("operation_failed", f"Native Arch could not create the {kind}: {error}") from error
    return inspect(doc_name, obj.Name)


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


def create_specialist(doc_name: str, kind: str, section_name: str = None, post_name: str = None, path_name: str = None,
                      points: list = None, height_start: float = None, height_end: float = None, rod_diameter: float = None,
                      strut_width: float = None, strut_height: float = None, rod_sections: int = None, diameter: float = None,
                      wall_thickness: float = None, pipe_names: list = None, radius: float = None, host_name: str = None,
                      sketch_name: str = None, amount: int = None, offset: float = None, base_name: str = None,
                      axis_names: list = None, panel_name: str = None, panel_cut_names: list = None, sheet_width: float = None,
                      sheet_height: float = None, name: str = "Part", level: str = None) -> dict:
    """Fence (B16) and specialist parts (B19): truss, pipe, pipe connector, rebar, structural system, panel cut and sheet."""
    given = {key: value for key, value in locals().items() if key not in ("doc_name", "kind", "name", "level") and value is not None}
    document = _document(doc_name)
    if kind not in SPECIALIST_KINDS:
        raise BridgeError("invalid_arguments", f"kind must be one of {', '.join(SPECIALIST_KINDS)}")
    _name(name)
    allowed = SPECIALIST_KINDS[kind]
    stray = sorted(set(given) - allowed)
    missing = sorted(allowed - _SPECIALIST_OPTIONAL - set(given))
    if stray or missing:
        raise BridgeError("invalid_arguments", f"kind '{kind}' accepts {sorted(allowed)}; missing {missing}, not allowed {stray}")
    container = _optional_level(doc_name, level)
    arch = _arch()
    import Draft

    # Resolve and check everything before the first object is created.
    if kind == "fence":
        section = _require_shape(doc_name, section_name, "section_name")
        post = _require_shape(doc_name, post_name, "post_name")
        path = _require_shape(doc_name, path_name, "path_name", need_solid=False)
    elif kind in ("truss", "pipe"):
        vectors = _element_points(points, 2)
        if kind == "truss" and len(vectors) != 2:
            raise BridgeError("invalid_arguments", "A truss needs exactly 2 points (start and end)")
    elif kind == "pipe_connector":
        pipes = [_require_type(doc_name, item, "pipe_names entry", ("Pipe",), "an Arch pipe")
                 for item in _specialist_names(pipe_names, "pipe_names", 2, 3)]
    elif kind == "rebar":
        host = _require_shape(doc_name, host_name, "host_name")
        sketch = _object(doc_name, _name(sketch_name, "sketch_name"))
        if sketch.TypeId != "Sketcher::SketchObject" or sketch.Shape.isNull():
            raise BridgeError("invalid_arguments", f"sketch_name '{sketch.Name}' is not a sketch with geometry", [_reference(sketch)])
    elif kind == "structural_system":
        base = _require_shape(doc_name, base_name, "base_name")
        axes = [_require_type(doc_name, item, "axis_names entry", ("Axis",), "an Arch axis object")
                for item in _specialist_names(axis_names, "axis_names", 1, 3)]
    elif kind == "panel_cut":
        panel = _require_type(doc_name, panel_name, "panel_name", ("Panel",), "an Arch panel")
    else:
        cuts = [_require_type(doc_name, item, "panel_cut_names entry", ("PanelCut",), "a panel cut")
                for item in _specialist_names(panel_cut_names, "panel_cut_names", 1, 64)]

    before = {item.Name for item in document.Objects}
    warnings = []
    try:
        if kind == "fence":
            obj = arch.makeFence(section, post, path)
        elif kind == "truss":
            line = Draft.make_line(*vectors)
            obj = arch.makeTruss(line)
            _hide(line)
            for value, attribute, label in ((height_start, "HeightStart", "height_start"), (height_end, "HeightEnd", "height_end"),
                                            (rod_diameter, "RodSize", "rod_diameter"), (strut_width, "StrutWidth", "strut_width"),
                                            (strut_height, "StrutHeight", "strut_height")):
                if value is not None:
                    setattr(obj, attribute, _length(value, label))
            if rod_sections is not None:
                obj.RodSections = _count(rod_sections, "rod_sections", 200)
        elif kind == "pipe":
            wire = Draft.make_wire(vectors, closed=False)
            size = _length(diameter, "diameter")
            obj = arch.makePipe(wire, size)
            _hide(wire)
            if wall_thickness is not None:
                thickness = _length(wall_thickness, "wall_thickness")
                if thickness >= size / 2:
                    raise BridgeError("invalid_arguments", "wall_thickness must be smaller than half the diameter")
                obj.WallThickness = thickness
        elif kind == "pipe_connector":
            obj = arch.makePipeConnector(pipes, radius=_length(radius, "radius") if radius is not None else 0)
            warnings.append("The connector shortens the connected pipes.")
        elif kind == "rebar":
            obj = arch.makeRebar(host, sketch, diameter=_length(diameter, "diameter"),
                                 amount=_count(amount if amount is not None else 1, "amount", 1000),
                                 offset=_number(offset, "offset") if offset is not None else 30.0)
        elif kind == "structural_system":
            obj = arch.makeStructuralSystem([base], axes)
            obj = obj[0] if isinstance(obj, list) and obj else obj
        elif kind == "panel_cut":
            obj = arch.makePanelCut(panel)
        else:
            obj = arch.makePanelSheet(cuts)
            for value, attribute, label in ((sheet_width, "Width", "sheet_width"), (sheet_height, "Height", "sheet_height")):
                if value is not None:
                    setattr(obj, attribute, _length(value, label))
        if not obj or obj.Document is not document:
            raise BridgeError("operation_failed", "Native Arch did not create the part in the requested document")
        obj.Label = name
        _place_in_level(container, obj)
        _mark(obj, kind)
        document.recompute()
        shape = obj.Shape
        content = shape.Edges if kind in _FLAT_KINDS else shape.Solids
        if "Invalid" in obj.State or shape.isNull() or not shape.isValid() or not content \
                or (kind not in _FLAT_KINDS and shape.Volume <= 0):
            raise BridgeError("invalid_geometry", f"Native Arch produced an invalid or empty {kind}", [_reference(obj)])
    except BridgeError:
        _discard(document, before)
        raise
    except Exception as error:
        _discard(document, before)
        raise BridgeError("operation_failed", f"Native Arch could not create the {kind}: {error}") from error
    result = inspect(doc_name, obj.Name)
    result["warnings"] = warnings
    return result


def _discard(document, before):
    for item in reversed([item for item in document.Objects if item.Name not in before]):
        try:
            document.removeObject(item.Name)
        except Exception:
            pass
    document.recompute()
