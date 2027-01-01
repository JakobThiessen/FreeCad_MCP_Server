"""Explicit, bounded exchange with atomic file publication and native parsers."""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

import FreeCAD
import Mesh
import Part

from freecad_ai_bridge import file_formats, scene_exchange
from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference
from freecad_ai_bridge.geometry_ops import _shape
from freecad_ai_bridge.mesh_ops import _check_extent, _deflections, _global_mesh, _mesh_shape, _stats


_SUFFIXES = {"step": {".step", ".stp"}, "stl": {".stl"}, "obj": {".obj"}, "3mf": {".3mf"}, "iges": {".iges", ".igs"},
             "dxf": {".dxf"}, "svg": {".svg"}, "glb": {".glb"}, "fcstd": {".fcstd"}, "urdf": {".urdf"},
             "usd": {".usda", ".usd"}, "3dm": {".3dm"}, "xyz": {".xyz", ".asc"}, "ply": {".ply"}, "pcd": {".pcd"},
             "gerber": {".gbr", ".gko", ".gm1"}, "mjcf": {".xml"}}
_POINT_FORMATS = {"xyz", "ply", "pcd"}


@contextmanager
def _settings(entries):
    previous = []
    try:
        for path, key, kind, value in entries:
            group = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/" + path)
            exists = any(entry[1] == key for entry in (group.GetContents() or []))
            old = getattr(group, "Get" + kind)(key)
            previous.append((group, key, kind, exists, old))
            getattr(group, "Set" + kind)(key, value)
        yield
    finally:
        for group, key, kind, exists, old in reversed(previous):
            if exists:
                getattr(group, "Set" + kind)(key, old)
            else:
                getattr(group, "Rem" + kind)(key)


def _path(path, format, writing=False):
    if format not in _SUFFIXES or not isinstance(path, str):
        raise BridgeError("invalid_arguments", "Explicit supported format and absolute path required")
    target = Path(path)
    if not target.is_absolute() or target.suffix.lower() not in _SUFFIXES[format]:
        raise BridgeError("invalid_arguments", "Absolute path must match explicit format")
    if writing:
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise BridgeError("invalid_arguments", "Existing parent and regular output file required")
    elif not target.is_file() or not 0 < target.stat().st_size <= 64 * 1024 * 1024:
        raise BridgeError("invalid_arguments", "Input must be a nonempty regular file of at most 64 MiB")
    return target.resolve()


def _options(options):
    if not isinstance(options, dict):
        raise BridgeError("invalid_arguments", "Structured format options required")
    format = options.get("format")
    allowed = {"step": {"format", "step_schema"}, "stl": {"format", "encoding", "linear_deflection", "angular_deflection"},
               "obj": {"format", "linear_deflection", "angular_deflection"}, "dxf": {"format"}, "svg": {"format"},
               "3mf": {"format", "linear_deflection", "angular_deflection"}, "iges": {"format"}, "glb": {"format"}, "urdf": {"format", "density"},
               "usd": {"format", "linear_deflection", "angular_deflection"}, "3dm": {"format", "linear_deflection", "angular_deflection"},
               "xyz": {"format", "linear_deflection"}, "ply": {"format", "linear_deflection"}, "pcd": {"format", "linear_deflection"},
               "gerber": {"format"}, "mjcf": {"format", "density"}}
    if format not in allowed or set(options) - allowed[format]:
        raise BridgeError("invalid_arguments", "Unsupported format option")
    result = dict(options)
    if format == "step" and result.get("step_schema") not in {"AP214", "AP242"}:
        raise BridgeError("invalid_arguments", "STEP requires explicit AP214 or AP242")
    if format == "stl" and result.get("encoding") not in {"ascii", "binary"}:
        raise BridgeError("invalid_arguments", "STL requires explicit ascii or binary encoding")
    if format in _POINT_FORMATS:
        result["linear_deflection"] = _deflections(result.get("linear_deflection", 0.1), 0.5)[0]
    if format in {"stl", "obj", "3mf", "usd", "3dm"}:
        result["linear_deflection"], result["angular_deflection"] = _deflections(
            result.get("linear_deflection", 0.1), result.get("angular_deflection", 0.5))
    return result


def _circular_radius(edge):
    try:
        curve = edge.Curve
    except (TypeError, ValueError, RuntimeError, Part.OCCError):
        return None
    if isinstance(curve, Part.Circle):
        return curve.Radius
    if isinstance(curve, Part.Ellipse) and abs(curve.MajorRadius - curve.MinorRadius) <= 1e-7:
        return curve.MajorRadius
    return None


def _curve_kind(edge):
    """Edge curve description; degenerated edges (sphere poles, cone apex) have no curve."""
    try:
        curve = edge.Curve
    except (TypeError, ValueError, RuntimeError, Part.OCCError):
        return "degenerated", None
    radius = _circular_radius(edge)
    return ("circle" if radius is not None else "line" if isinstance(curve, Part.Line) else type(curve).__name__), radius


def _svg_units(path):
    """importSVG opens a modal dialog for SVG files without absolute units; require them up front."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise BridgeError("invalid_arguments", f"Malformed SVG: {error}") from error
    if not root.tag.endswith("}svg") and root.tag != "svg":
        raise BridgeError("invalid_arguments", "SVG root element required")
    width = root.get("width", "").strip()
    if "{http://www.inkscape.org/namespaces/inkscape}version" in root.attrib:
        raise BridgeError("unsupported_feature", "Inkscape-specific SVG metadata is not supported; export plain SVG with an mm width")
    if len(root.get("viewBox", "").split()) != 4 and len(root.get("viewBox", "").replace(",", " ").split()) != 4:
        raise BridgeError("invalid_arguments", "SVG root viewBox (four numbers) is required; the importer produces splines without it")
    if not re.fullmatch(r"[0-9]*\.?[0-9]+(?:[eE][+-]?[0-9]+)?\s*(mm|cm|in)", width):
        raise BridgeError("invalid_arguments", "SVG root width must carry an absolute mm, cm or in unit; otherwise the importer would wait for a dialog")


def _planar(shape):
    if shape.Solids or shape.Faces or abs(shape.BoundBox.ZMin) > 1e-7 or abs(shape.BoundBox.ZMax) > 1e-7:
        raise BridgeError("unsupported_geometry", "DXF/SVG require wire geometry in document XY at Z=0")
    if not shape.Edges or any(_curve_kind(edge)[0] not in {"line", "circle"} for edge in shape.Edges):
        raise BridgeError("unsupported_geometry", "Only planar lines, polylines, circles and circular arcs are supported",
                          diagnostics={"edges": len(shape.Edges), "curves": [_curve_kind(edge)[0] for edge in shape.Edges]})


def _objects(document, objects):
    result = []
    for obj in objects:
        if obj.TypeId == "App::Part":
            result.append({"reference": _reference(obj), "label": obj.Label, "type": obj.TypeId,
                           "children": [_reference(child) for child in obj.Group if child.TypeId == "App::Part" or child.isDerivedFrom("Part::Feature")]})
        elif obj.isDerivedFrom("Part::Feature"):
            shape = _shape(document.Name, obj.Name)[2]
            box = shape.optimalBoundingBox(False, False)
            result.append({"reference": _reference(obj), "label": obj.Label, "type": obj.TypeId,
                           "volume_mm3": shape.Volume, "solids": len(shape.Solids), "length_mm": shape.Length,
                           "bbox_mm": {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]},
                           "color": list(obj.ViewObject.ShapeColor) if obj.ViewObject else None,
                           "closed_wires": sum(wire.isClosed() for wire in shape.Wires) +
                           sum(edge.isClosed() and not any(edge.isSame(member) for wire in shape.Wires for member in wire.Edges) for edge in shape.Edges),
                           "curves": [{"type": _curve_kind(edge)[0],
                                       "radius_mm": _curve_kind(edge)[1],
                                       "closed": edge.isClosed(), "length_mm": edge.Length} for edge in shape.Edges]})
        elif obj.isDerivedFrom("Points::Feature"):
            box = obj.Points.BoundBox
            result.append({"reference": _reference(obj), "label": obj.Label, "type": obj.TypeId, "points": obj.Points.CountPoints,
                           "bbox_mm": {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]}})
        elif hasattr(obj, "Mesh"):
            if obj.Mesh.CountFacets > 100000:
                raise BridgeError("mesh_limit", "At most 100000 facets are supported")
            result.append(dict(_stats(obj.Mesh), reference=_reference(obj), label=obj.Label, type=obj.TypeId))
    return result


@contextmanager
def _proxies(document, objects, format):
    proxy = FreeCAD.newDocument("MCP_Exchange", hidden=True, temp=True)
    try:
        def copy(source, parent=None):
            if source.TypeId == "App::DocumentObjectGroup" or source.isDerivedFrom("App::Part"):   # also assemblies
                target = proxy.addObject("App::Part", source.Name)
                target.Label = source.Label
                if parent:
                    parent.addObject(target)
                for child in source.Group:
                    if child.TypeId == "App::Origin":
                        continue
                    # an assembly also holds joint, BOM and view groups, which have nothing to export
                    if source.TypeId == "Assembly::AssemblyObject" and (getattr(child, "Shape", None) is None
                                                                       or child.Shape.isNull()):
                        continue
                    copy(child, target)
            else:
                shape = _shape(document.Name, source.Name)[2]
                if format in {"dxf", "svg"}:
                    _planar(shape)
                target = proxy.addObject("Part::Feature", source.Name)
                target.Label = source.Label
                target.Shape = shape
                color_source = source.getLinkedObject(True) if source.TypeId == "App::Link" else source
                if hasattr(color_source.ViewObject, "ShapeColor"):
                    target.ViewObject.ShapeColor = color_source.ViewObject.ShapeColor
                if parent:
                    parent.addObject(target)
            return target

        roots = [copy(obj) for obj in objects]
        proxy.recompute()
        yield roots
    finally:
        FreeCAD.closeDocument(proxy.Name)


def _step_module():
    """STEP/IGES through the GUI module keeps colors; without a GUI the App module transfers geometry and structure only."""
    if FreeCAD.GuiUp:
        import ImportGui

        return ImportGui
    import Import

    return Import


def export_model(doc_name, obj_names, path, options, overwrite=False):
    import Import
    import importSVG

    step = _step_module()

    document = _document(doc_name)
    options = _options(options)
    format = options["format"]
    target = _path(path, format, True)
    if type(overwrite) is not bool or not isinstance(obj_names, list) or not 1 <= len(obj_names) <= 100:
        raise BridgeError("invalid_arguments", "Explicit 1..100 object Names and boolean overwrite required")
    if len(set(obj_names)) != len(obj_names):
        raise BridgeError("invalid_arguments", "Duplicate selections are not supported")
    objects = [_object(doc_name, name) for name in obj_names]
    for obj in objects:
        if any(parent.Name in obj_names for parent in obj.InList if hasattr(parent, "Group") and obj in parent.Group):
            raise BridgeError("invalid_arguments", "Do not select both a container and its children")
    if target.exists() and not overwrite:
        raise BridgeError("file_exists", "Existing output requires overwrite=true")
    if format in {"urdf", "mjcf"}:
        from freecad_ai_bridge.urdf_export import export_robot

        if len(objects) != 1 or objects[0].TypeId != "Assembly::AssemblyObject":
            raise BridgeError("invalid_arguments", f"{format.upper()} export takes exactly one assembly")
        result = export_robot(document, objects[0], target, options.get("density", 1000.0), overwrite, format)
        result.update(path=str(target), format=format,
                      references=[{"document": document.Name, "object": objects[0].Name}],
                      warnings=["Joint zero is the exported pose; check the limit directions in your simulator.",
                                "One density for all parts; effort and velocity limits are placeholders."])
        return result
    warnings = ["Static exchange; feature history, expressions, constraints and joints are not retained."]
    with tempfile.TemporaryDirectory(prefix="freecad-exchange-", dir=target.parent) as directory:
        staged = Path(directory) / ("model" + target.suffix)
        if format in {"stl", "obj", "3mf"}:
            mesh = Mesh.Mesh()
            for obj in objects:
                if hasattr(obj, "Mesh"):
                    part_mesh = _global_mesh(obj)
                else:
                    shape = _shape(doc_name, obj.Name)[2]
                    part_mesh = _mesh_shape(shape, options["linear_deflection"], options["angular_deflection"])
                points, triangles = part_mesh.Topology
                mesh.addMesh(Mesh.Mesh([tuple(tuple(points[index]) for index in triangle) for triangle in triangles]))
            if not 1 <= mesh.CountFacets <= 100000:
                raise BridgeError("mesh_limit", "Export requires 1..100000 facets")
            if format == "3mf":
                try:
                    mesh.write(str(staged), "3MF")
                except Exception as error:  # the 3MF writer is optional in the FreeCAD build
                    raise BridgeError("unsupported_feature", f"This FreeCAD build cannot write 3MF: {error}") from error
                warnings.append("3MF is written in millimeter; all selected objects become one merged triangle mesh, "
                                "colors, hierarchy, materials and object names are not retained.")
            else:
                mesh.write(str(staged), "OBJ" if format == "obj" else "AST" if options["encoding"] == "ascii" else "STL")
                warnings.append("mm convention only: mesh format has no reliable units; colors, hierarchy and materials are not retained.")
        elif format in _POINT_FORMATS:
            points = [point for obj in objects for point in file_formats.points_of(obj, options["linear_deflection"], 0.5)]
            file_formats.write_points(points, staged, format)
            warnings.append(f"{len(points)} points in mm, no normals or colors; shapes give the vertices of their triangulation.")
        elif format == "gerber":
            count = file_formats.write_gerber(objects, staged)
            warnings.append(f"Gerber outline with {count} edges in mm (0.1 mm draws): no copper, mask, drill or paste layers.")
        elif format in {"usd", "3dm"}:
            roots, notes = scene_exchange.collect(objects, options["linear_deflection"], options["angular_deflection"])
            if format == "usd":
                scene_exchange.write_usda(document, roots, staged)
                warnings.append("ASCII USD with triangle meshes in mm (metersPerUnit 0.001, Z up): no exact geometry or joints.")
            else:
                scene_exchange.write_3dm(roots, staged)
                warnings.append("Mesh-only .3dm in mm: no NURBS/BRep geometry; containers become layers, transparency is not retained.")
            warnings.extend(notes)
        else:
            with _proxies(document, objects, format) as roots:
                if format == "step":
                    with _settings([("Part/STEP", "Scheme", "String", options["step_schema"] + ("IS" if options["step_schema"] == "AP214" else "DIS")),
                                    ("Part/STEP", "Unit", "Int", 0)]):
                        step.export(roots, str(staged), exportHidden=False, legacy=False, keepPlacement=True)
                    header = staged.read_text(errors="strict").split("ENDSEC;", 1)[0]
                    expected = "AUTOMOTIVE_DESIGN" if options["step_schema"] == "AP214" else "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING"
                    if not re.search(r"FILE_SCHEMA\s*\(.*" + expected, header, re.DOTALL):
                        raise BridgeError("unsupported_feature", "Native exporter did not honor requested STEP schema")
                    warnings.append("Linked components become static labeled colored components; external link identity is not retained.")
                elif format == "glb":
                    if not FreeCAD.GuiUp:
                        raise BridgeError("unsupported_feature", "glTF export needs a FreeCAD with GUI")
                    step.export(roots, str(staged))
                    if staged.read_bytes()[:4] != b"glTF":
                        raise BridgeError("unsupported_feature", "This FreeCAD build cannot write binary glTF")
                    warnings.append("glTF is a triangle view for web and rendering: no exact geometry, tolerances or history.")
                elif format == "iges":
                    with _settings([("Part/IGES", "Unit", "Int", 0)]):
                        try:
                            step.export(roots, str(staged))
                        except Exception as error:
                            raise BridgeError("unsupported_feature", f"This FreeCAD build cannot write IGES: {error}") from error
                    header = staged.read_text(errors="replace").replace("\n", "").replace("\r", "")[:2400] if staged.is_file() else ""
                    if "2HMM" not in header:
                        raise BridgeError("unsupported_feature", "Native exporter did not write millimeter IGES units")
                    warnings.append("IGES is written in millimeter as static trimmed surfaces/solids; colors, assembly structure, "
                                    "names and tolerances are not guaranteed to be retained.")
                elif format == "dxf":
                    Import.writeDXFObject(roots, str(staged), 14, True)
                else:
                    importSVG.export(roots, str(staged))
                    tree = ET.parse(staged)
                    root = tree.getroot()
                    boxes = [obj.Shape.BoundBox for obj in roots[0].Document.Objects if obj.isDerivedFrom("Part::Feature")]
                    minimum_x = min(box.XMin for box in boxes)
                    minimum_y = min(box.YMin for box in boxes)
                    maximum_x = max(box.XMax for box in boxes)
                    maximum_y = max(box.YMax for box in boxes)
                    width = max(maximum_x - minimum_x, 1.0)
                    height = max(maximum_y - minimum_y, 1.0)
                    root.set("width", str(width) + "mm")
                    root.set("height", str(height) + "mm")
                    root.set("viewBox", f"{minimum_x} {-maximum_y} {width} {height}")
                    for group in root:
                        if group.tag == "{http://www.w3.org/2000/svg}g":
                            group.set("transform", "scale(1,-1)")
                    ET.register_namespace("", "http://www.w3.org/2000/svg")
                    tree.write(staged, encoding="utf-8", xml_declaration=True)
        if not staged.is_file() or not staged.stat().st_size:
            raise BridgeError("file_write_failed", "Native exporter produced no file")
        try:
            if overwrite:
                os.replace(staged, target)
            else:
                os.link(staged, target)
        except FileExistsError as error:
            raise BridgeError("file_exists", "Output appeared during export; not overwritten") from error
    return {"references": [_reference(obj) for obj in objects], "file_name": str(target), "format": format,
            "options": options, "units": "mm", "bytes": target.stat().st_size, "warnings": warnings}


def _insert_fcstd(document, path):
    """Static copies of the finished solids of an FCStd file (a part library); the file is not changed."""
    opened = [doc for doc in FreeCAD.listDocuments().values() if doc.FileName and Path(doc.FileName) == path]
    source = opened[0] if opened else FreeCAD.openDocument(str(path), hidden=True)
    try:
        results = []
        for obj in source.Objects:
            shape = getattr(obj, "Shape", None)
            if shape is None or obj.isDerivedFrom("App::Origin") or obj.getParentGeoFeatureGroup() is not None \
                    or obj.isDerivedFrom("App::Part") or shape.isNull() or not shape.Solids:
                continue
            if any(hasattr(user, "Shape") and not user.isDerivedFrom("App::Part") for user in obj.InList):
                continue  # input of another feature, not a finished part
            results.append(obj)
        for obj in results:
            copy = document.addObject("Part::Feature", obj.Name)
            copy.Label = obj.Label
            copy.Shape = obj.Shape.copy()
    finally:
        if not opened:
            FreeCAD.closeDocument(source.Name)
            FreeCAD.setActiveDocument(document.Name)


def import_model(doc_name, path, format, units="mm", position=None, rotation=None):
    import Import
    import importSVG

    step = _step_module()

    document = _document(doc_name)
    path = _path(path, format)
    if units != "mm":
        raise BridgeError("invalid_arguments", "Only explicit mm imports are supported")
    for label, value in (("position", position), ("rotation", rotation)):
        if value is not None and (not isinstance(value, list) or len(value) != 3
                                  or any(type(item) not in (int, float) or not -1e7 <= item <= 1e7 for item in value)):
            raise BridgeError("invalid_arguments", f"{label} takes three finite numbers")
    original = {obj.Name for obj in document.Objects}
    iges_note = None
    flashes = 0
    requested = format
    if format == "ply" and file_formats.has_faces(path):
        format = "stl"     # a PLY with faces is a mesh: read it like one
    if format == "iges":
        # ImportGui/Import.insert create no objects for IGES in the GUI session; Part.read returns the translated BRep.
        try:
            shape = Part.read(str(path))
        except Exception as error:
            raise BridgeError("invalid_geometry", f"Cannot read IGES: {error}") from error
        if shape.isNull() or not shape.Faces:
            raise BridgeError("empty_import", "The IGES file contains no faces or solids")
        if not shape.Solids:  # IGES carries loose trimmed faces: sew them; a closed shell becomes a solid again
            try:
                shell = Part.Shell(shape.Faces)
                if shell.isClosed():
                    solid = Part.Solid(shell)
                    if solid.Volume < 0:
                        solid.reverse()
                    shape = Part.makeCompound([solid])
                    iges_note = "IGES faces were sewn into one closed solid."
                else:
                    iges_note = "IGES faces do not form a closed shell; imported as open surfaces."
            except Exception:
                iges_note = "IGES faces could not be sewn into one shell; imported as separate faces."
        obj = document.addObject("Part::Feature", path.stem)
        obj.Shape = shape
    elif format == "fcstd":
        _insert_fcstd(document, path)
    elif format in {"glb", "usd"}:
        raise BridgeError("unsupported_feature", f"{'glTF' if format == 'glb' else 'USD'} can only be exported")
    elif format == "3dm":
        scene_exchange.read_3dm(document, path)
    elif format in _POINT_FORMATS:
        file_formats.read_points(document, path, format)
    elif format == "gerber":
        flashes = file_formats.read_gerber(document, path)
    elif format == "mjcf":
        raise BridgeError("unsupported_feature", "MJCF can only be exported")
    elif format == "step":
        step.insert(str(path), document.Name, importHidden=False, merge=False, useLinkGroup=False)
    elif format in {"stl", "obj", "3mf"}:
        try:
            mesh = Mesh.Mesh(str(path))
        except Exception as error:
            raise BridgeError("invalid_mesh" if format != "3mf" else "unsupported_feature",
                              f"Cannot read {format.upper()}: {error}") from error
        if not mesh.CountFacets or mesh.CountFacets > 100000 or mesh.hasInvalidPoints():
            raise BridgeError("invalid_mesh", "Imported mesh requires 1..100000 finite facets")
        _check_extent(mesh, "Imported mesh")
        obj = document.addObject("Mesh::Feature", path.stem)
        obj.Mesh = mesh
    elif format == "dxf":
        Import.readDXF(str(path), document.Name, False)
        imported_shapes = [obj for obj in document.Objects if obj.Name not in original and hasattr(obj, "Shape")]
        edges = []
        for obj in imported_shapes:
            shape = _shape(document.Name, obj.Name)[2]
            _planar(shape)
            edges.extend(shape.Edges)
        for edge_group in Part.sortEdges(edges):
            wire = Part.Wire(edge_group)
            if not wire.isValid():
                raise BridgeError("invalid_geometry", "DXF edges cannot form valid unbranched planar wires.")
            obj = document.addObject("Part::Feature", "DXFWire")
            obj.Shape = wire
        for obj in imported_shapes:
            document.removeObject(obj.Name)
    else:
        _svg_units(path)
        importSVG.insert(str(path), document.Name)
    document.recompute()
    created = [obj for obj in document.Objects if obj.Name not in original]
    if len(created) > 1000:
        raise BridgeError("exchange_limit", "Import exceeds 1000 objects")
    geometries = [obj for obj in created if obj.isDerivedFrom("Part::Feature") or hasattr(obj, "Mesh")
                  or obj.isDerivedFrom("Points::Feature")]
    if not geometries:
        raise BridgeError("empty_import", "No supported geometry imported")
    if position is not None or rotation is not None:
        angles = rotation or [0, 0, 0]
        move = FreeCAD.Placement(FreeCAD.Vector(*(position or [0, 0, 0])), FreeCAD.Rotation(angles[2], angles[1], angles[0]))
        for obj in created:
            if obj.getParentGeoFeatureGroup() is None and hasattr(obj, "Placement"):
                obj.Placement = move.multiply(obj.Placement)
        document.recompute()
    if format in {"dxf", "svg"}:
        for obj in geometries:
            _planar(_shape(doc_name, obj.Name)[2])
    result = _objects(document, created)
    return {"references": [_reference(obj) for obj in geometries], "objects": result, "format": requested,
            "file_name": str(path), "units": "mm", "warnings": ["Static imported geometry; feature history and source dependencies are not reconstructed."] +
            (["mm is an explicit assumption; mesh format does not carry reliable units or structure."] if format in {"stl", "obj"} else []) +
            (["3MF is read as one merged triangle mesh; mm is assumed, a non-millimeter unit in the file is not converted, and "
              "build items, colors and materials are not retained."] if format == "3mf" else []) +
            (["IGES is read as one static BRep compound; units come from the file and are converted to mm by the native reader, "
              "colors, names and structure are not retained."] if format == "iges" else []) +
            ([iges_note] if iges_note else []) +
            ([f"Gerber outlines only; {flashes} flashed pads and all layer information are not imported."] if format == "gerber" else []) +
            (["Point coordinates are taken as mm; normals and colors are not kept."] if format in _POINT_FORMATS else []) +
            (["Rhino meshes only, converted to mm; layers and materials are not reconstructed."] if format == "3dm" else []) +
            (["Connected DXF edges are rebuilt as static wires; original entity segmentation and labels are not preserved."] if format == "dxf" else [])}