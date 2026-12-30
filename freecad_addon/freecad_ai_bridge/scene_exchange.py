"""Triangle scene exchange: ASCII USD (written without the pxr library) and Rhino .3dm (optional rhino3dm).

Both formats take the same node tree: containers keep their hierarchy and placement, every solid becomes one named mesh.
"""

import os
import re
import sys

import FreeCAD
import Mesh
import Part

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.mesh_ops import _check_extent, _global_mesh, _mesh_shape


MAX_FACETS = 100000
_EXTRA_LIBS = "FREECAD_MCP_PYLIBS"
_DATUMS = {"PartDesign::Plane", "PartDesign::Line", "PartDesign::Point"}


class _Node:
    def __init__(self, obj, placement):
        self.name, self.label = obj.Name, obj.Label
        self.placement = placement
        self.children = []
        self.meshes = []  # (name, points in node coordinates, triangles)
        self.color = None
        self.opacity = 1.0


def _is_container(obj):
    return obj.isDerivedFrom("App::Part") or obj.TypeId == "App::DocumentObjectGroup"


def _expandable_link(obj):
    """The linked container, when a link can keep its hierarchy (no array, no scaling); otherwise None."""
    if not obj.isDerivedFrom("App::Link") or getattr(obj, "ElementCount", 0):
        return None
    scale = getattr(obj, "ScaleVector", None)
    if scale is not None and any(abs(value - 1.0) > 1e-9 for value in scale):
        return None
    target = obj.getLinkedObject(True)
    return target if target is not None and target is not obj and _is_container(target) else None


def _consumed(obj):
    """Hidden objects (inputs of other features) are not part of a container's visible content."""
    if obj.ViewObject is not None:
        return not obj.ViewObject.Visibility
    return any(hasattr(user, "Shape") and not _is_container(user) and not user.isDerivedFrom("App::Link")
               for user in obj.InList)


def _appearance(obj, node, notes):
    source = obj.getLinkedObject(True) if obj.isDerivedFrom("App::Link") else obj
    view = source.ViewObject
    if view is None:
        return
    color = getattr(view, "ShapeColor", None)
    transparency = getattr(view, "Transparency", 0)
    if obj.isDerivedFrom("App::Link") and getattr(obj.ViewObject, "OverrideMaterial", False):
        material = obj.ViewObject.ShapeMaterial
        color, transparency = material.DiffuseColor, round(material.Transparency * 100)
    elif len({tuple(item[:3]) for item in getattr(view, "DiffuseColor", [])}) > 1:
        notes.add("Per-face colors are not retained; each object gets its one shape color.")
    if color is not None:
        node.color = tuple(float(value) for value in color[:3])
        node.opacity = 1.0 - transparency / 100.0


def _tessellate(mesh, inverse):
    points, triangles = mesh.Topology
    return [inverse.multVec(point) for point in points], [tuple(triangle) for triangle in triangles]


def _leaf(obj, linear, angular, notes):
    node = _Node(obj, FreeCAD.Placement(obj.Placement) if hasattr(obj, "Placement") else FreeCAD.Placement())
    inverse = node.placement.inverse()
    if hasattr(obj, "Mesh"):
        if obj.Mesh.CountFacets:
            node.meshes.append((obj.Label,) + _tessellate(obj.Mesh, inverse))
    else:
        if "Invalid" in obj.State or "Touched" in obj.State:
            raise BridgeError("geometry_not_ready", f"'{obj.Name}' is not computed; recompute the document first")
        shape = Part.getShape(obj)
        if shape.isNull() or not shape.Faces:
            return None
        if not shape.isValid():
            raise BridgeError("invalid_geometry", f"'{obj.Name}' has no valid BRep shape")
        parts = list(shape.Solids) or [shape]
        if shape.Solids and len(shape.Faces) > sum(len(solid.Faces) for solid in shape.Solids):
            notes.add("Loose faces beside the solids of one object are not exported.")
        for index, part in enumerate(parts, 1):
            name = obj.Label if len(parts) == 1 else f"{obj.Label}_{index}"
            node.meshes.append((name,) + _tessellate(_mesh_shape(part, linear, angular), inverse))
    if not node.meshes:
        return None
    _appearance(obj, node, notes)
    return node


def _node(obj, linear, angular, notes, budget):
    linked = _expandable_link(obj)
    if linked is None and not _is_container(obj):
        if not (obj.isDerivedFrom("Part::Feature") or obj.isDerivedFrom("App::Link") or hasattr(obj, "Mesh")
                or hasattr(obj, "ElementList")):  # link groups
            return None
        node = _leaf(obj, linear, angular, notes)
        if node:
            budget[0] -= sum(len(triangles) for _, _, triangles in node.meshes)
            if budget[0] < 0:
                raise BridgeError("mesh_limit", f"Export allows at most {MAX_FACETS} facets; raise linear_deflection "
                                                "or export fewer objects")
        return node
    if linked is None:
        placement = FreeCAD.Placement(obj.Placement) if hasattr(obj, "Placement") else FreeCAD.Placement()
        content = linked = obj
    else:
        content = linked
        placement = FreeCAD.Placement(obj.LinkPlacement)
        if obj.LinkTransform and hasattr(linked, "Placement"):
            placement = placement.multiply(linked.Placement)
    node = _Node(obj, placement)
    for child in content.Group:
        if child.TypeId == "App::Origin" or child.TypeId in _DATUMS or _consumed(child):
            continue
        entry = _node(child, linear, angular, notes, budget)
        if entry:
            node.children.append(entry)
    return node if node.children else None


def collect(objects, linear, angular):
    """Node trees of the selected objects in document coordinates, plus loss notes."""
    notes, budget, roots = set(), [MAX_FACETS], []
    for obj in objects:
        node = _node(obj, linear, angular, notes, budget)
        if not node:
            raise BridgeError("unsupported_geometry", f"'{obj.Name}' contains no faces or mesh to export")
        parent = obj.getParentGeoFeatureGroup()
        if parent is not None:
            node.placement = parent.getGlobalPlacement().multiply(node.placement)
        roots.append(node)
    return roots, sorted(notes)


# --- USD ---------------------------------------------------------------------------------------------------------------

def _text(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "\\r").replace("\n", "\\n") + '"'


def _identifier(label, used):
    base = re.sub(r"[^A-Za-z0-9_]", "_", label) or "Object"
    if base[0].isdigit():
        base = "_" + base
    name, index = base, 1
    while name in used:
        index += 1
        name = f"{base}_{index}"
    used.add(name)
    return name


def _number(value):
    return "0" if abs(value) < 1e-9 else f"{value:.9g}"


def _tuple(values):
    return "(" + ", ".join(_number(value) for value in values) + ")"


def _linear_color(value):
    """USD display colors are linear; FreeCAD colors are sRGB display values."""
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _usd_prim(lines, indent, kind, name, label, object_name):
    pad = "    " * indent
    lines += [f'{pad}def {kind} "{name}" (', f"{pad}    customData = {{",
              f"{pad}        string freecadLabel = {_text(label)}", f"{pad}        string freecadName = {_text(object_name)}",
              f"{pad}    }}", f"{pad})", f"{pad}{{"]


def _usd_node(lines, indent, node, used):
    _usd_prim(lines, indent, "Xform", _identifier(node.label, used), node.label, node.name)
    pad = "    " * (indent + 1)
    if not node.placement.isIdentity():
        m = node.placement.toMatrix()  # USD matrices are row-vector: the translation is the last row
        rows = [(m.A11, m.A21, m.A31, 0), (m.A12, m.A22, m.A32, 0), (m.A13, m.A23, m.A33, 0), (m.A14, m.A24, m.A34, 1)]
        lines += [f"{pad}matrix4d xformOp:transform = ( {', '.join(_tuple(row) for row in rows)} )",
                  f'{pad}uniform token[] xformOpOrder = ["xformOp:transform"]']
    names = set()
    for name, points, triangles in node.meshes:
        _usd_prim(lines, indent + 1, "Mesh", _identifier(name, names), name, node.name)
        inner = "    " * (indent + 2)
        low = [min(point[axis] for point in points) for axis in range(3)]
        high = [max(point[axis] for point in points) for axis in range(3)]
        lines += [f"{inner}uniform bool doubleSided = 0",
                  f"{inner}float3[] extent = [{_tuple(low)}, {_tuple(high)}]",
                  f"{inner}int[] faceVertexCounts = [{', '.join(['3'] * len(triangles))}]",
                  f"{inner}int[] faceVertexIndices = [{', '.join(str(i) for triangle in triangles for i in triangle)}]",
                  f"{inner}point3f[] points = [{', '.join(_tuple(point) for point in points)}]"]
        if node.color is not None:
            lines += [f"{inner}color3f[] primvars:displayColor = [{_tuple(map(_linear_color, node.color))}] (",
                      f'{inner}    interpolation = "constant"', f"{inner})"]
            if node.opacity < 1.0:
                lines += [f"{inner}float[] primvars:displayOpacity = [{_number(node.opacity)}] (",
                          f'{inner}    interpolation = "constant"', f"{inner})"]
        lines += [f'{inner}uniform token subdivisionScheme = "none"', f"{pad}}}"]
    for child in node.children:
        _usd_node(lines, indent + 1, child, names)
    lines.append("    " * indent + "}")


def write_usda(document, roots, path):
    model = _identifier(document.Name, set())
    lines = ["#usda 1.0", "(", f'    defaultPrim = "{model}"', "    metersPerUnit = 0.001", '    upAxis = "Z"', ")", ""]
    _usd_prim(lines, 0, "Xform", model, document.Label, document.Name)
    used = set()
    for node in roots:
        _usd_node(lines, 1, node, used)
    lines += ["}", ""]
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines))


# --- Rhino -------------------------------------------------------------------------------------------------------------

def _rhino3dm():
    try:
        import rhino3dm
    except ImportError:
        extra = os.environ.get(_EXTRA_LIBS)
        if extra and os.path.isdir(extra) and extra not in sys.path:
            sys.path.append(extra)
        try:
            import rhino3dm
        except ImportError as error:
            version = "%d.%d" % sys.version_info[:2]
            raise BridgeError("unsupported_feature",
                              "Rhino .3dm needs the optional Python library rhino3dm, which is not part of FreeCAD. "
                              f"Run 'python -m pip install --target <folder> rhino3dm' with Python {version}, set the "
                              f"environment variable {_EXTRA_LIBS}=<folder> and restart FreeCAD.") from error
    return rhino3dm


def write_3dm(roots, path):
    """Meshes in document coordinates; containers become nested layers."""
    rhino = _rhino3dm()
    model = rhino.File3dm()
    model.Settings.ModelUnitSystem = rhino.UnitSystem.Millimeters
    used = {}

    def layer(label, parent):
        layer_object = rhino.Layer()
        siblings = used.setdefault(None if parent is None else parent[0], set())
        base = label.replace(":", "_").strip() or "Object"
        name, index = base, 1
        while name.lower() in siblings:
            index += 1
            name = f"{base}_{index}"
        siblings.add(name.lower())
        layer_object.Name = name
        if parent is not None:
            layer_object.ParentLayerId = parent[1]
        model.Layers.Add(layer_object)
        position = len(model.Layers) - 1
        return position, model.Layers[position].Id

    top = []

    def add(node, placement, parent):
        world = placement.multiply(node.placement)
        if node.children:
            current = layer(node.label, parent)
            for child in node.children:
                add(child, world, current)
            return
        if parent is None:
            if not top:
                top.append(layer("FreeCAD", None))
            parent = top[0]
        for name, points, triangles in node.meshes:
            mesh = rhino.Mesh()
            for point in points:
                moved = world.multVec(point)
                mesh.Vertices.Add(moved.x, moved.y, moved.z)
            for triangle in triangles:
                mesh.Faces.AddFace(*triangle)
            mesh.Normals.ComputeNormals()
            mesh.Compact()
            attributes = rhino.ObjectAttributes()
            attributes.Name = name
            attributes.LayerIndex = parent[0]
            if node.color is not None:
                attributes.ObjectColor = tuple(round(value * 255) for value in node.color) + (255,)
                attributes.ColorSource = rhino.ObjectColorSource.ColorFromObject
            model.Objects.AddMesh(mesh, attributes)

    for node in roots:
        add(node, FreeCAD.Placement(), None)
    if not model.Write(str(path), 7):
        raise BridgeError("file_write_failed", "rhino3dm could not write the file")


def read_3dm(document, path):
    """Mesh objects only: any other geometry is refused, because it could not be converted without loss."""
    rhino = _rhino3dm()
    model = rhino.File3dm.Read(str(path))
    if model is None:
        raise BridgeError("invalid_arguments", "Not a readable Rhino .3dm file")
    units = {rhino.UnitSystem.Millimeters: 1.0, rhino.UnitSystem.Centimeters: 10.0, rhino.UnitSystem.Meters: 1000.0,
             rhino.UnitSystem.Inches: 25.4, rhino.UnitSystem.Feet: 304.8}
    scale = units.get(model.Settings.ModelUnitSystem)
    if scale is None:
        raise BridgeError("unsupported_feature", f"Unsupported model unit: {model.Settings.ModelUnitSystem}")
    entries = list(model.Objects)
    other = sorted({type(entry.Geometry).__name__ for entry in entries if not isinstance(entry.Geometry, rhino.Mesh)}
                   | {"block definition" for entry in entries if entry.Attributes.IsInstanceDefinitionObject})
    if other:
        raise BridgeError("unsupported_geometry", "Only mesh objects of a .3dm can be imported; the file also contains: "
                          + ", ".join(other) + ". Export STEP from Rhino for exact geometry.")
    if not entries:
        raise BridgeError("empty_import", "The .3dm file contains no objects")
    if len(entries) > 1000:
        raise BridgeError("exchange_limit", "Import exceeds 1000 objects")
    facets = 0
    for number, entry in enumerate(entries, 1):
        geometry, attributes = entry.Geometry, entry.Attributes
        points = [FreeCAD.Vector(point.X * scale, point.Y * scale, point.Z * scale)
                  for point in (geometry.Vertices[i] for i in range(len(geometry.Vertices)))]
        triangles = []
        for index in range(geometry.Faces.Count):
            a, b, c, d = geometry.Faces[index]
            triangles.append((points[a], points[b], points[c]))
            if d != c:
                triangles.append((points[a], points[c], points[d]))
        facets += len(triangles)
        if not triangles or facets > MAX_FACETS:
            raise BridgeError("invalid_mesh", f"Imported meshes require 1..{MAX_FACETS} facets in total")
        mesh = Mesh.Mesh(triangles)
        _check_extent(mesh, "Imported mesh")
        obj = document.addObject("Mesh::Feature", f"RhinoMesh{number}")
        obj.Label = attributes.Name or f"RhinoMesh{number}"
        obj.Mesh = mesh
        if obj.ViewObject is not None:
            own = attributes.ColorSource == rhino.ObjectColorSource.ColorFromObject
            color = attributes.ObjectColor if own else model.Layers[attributes.LayerIndex].Color
            obj.ViewObject.ShapeColor = tuple(value / 255 for value in color[:3])
