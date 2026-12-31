"""Bounded native mesh diagnostics, repair and conversion on the GUI executor."""

import math

import FreeCAD
import Mesh
import MeshPart
import Part

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.document_ops import _document, _object, _reference
from freecad_ai_bridge.geometry_ops import _shape


MAX_COORDINATE = 1e6
MIN_LINEAR_DEFLECTION = 1e-3
MAX_LINEAR_DEFLECTION = 1e6
MIN_RELATIVE_DEFLECTION = 1e-4
MIN_ANGULAR_DEFLECTION = 0.05
MAX_AREA_TOLERANCE = 1e12
MIN_SEWING_TOLERANCE = 1e-6
MAX_SEWING_TOLERANCE = 100.0


def _number(value, name, positive=True, minimum=None, maximum=None):
    if type(value) not in (int, float) or not math.isfinite(value) or (value <= 0 if positive else value < 0):
        raise BridgeError("invalid_arguments", f"{name} must be finite and {'positive' if positive else 'nonnegative'}")
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        raise BridgeError("invalid_arguments", f"{name} must be within {minimum if minimum is not None else 0}..{maximum} ")
    return float(value)


def _check_extent(mesh, label="Mesh"):
    box = mesh.BoundBox
    if max(abs(value) for value in (box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax)) > MAX_COORDINATE:
        raise BridgeError("mesh_limit", f"{label} coordinates must stay within +-{MAX_COORDINATE:g} mm")


def _deflections(linear, angular):
    linear = _number(linear, "linear_deflection", minimum=MIN_LINEAR_DEFLECTION, maximum=MAX_LINEAR_DEFLECTION)
    angular = _number(angular, "angular_deflection", minimum=MIN_ANGULAR_DEFLECTION, maximum=math.pi)
    return linear, angular


def _mesh_shape(shape, linear, angular):
    """Triangulate with bounded tolerances; very fine settings can block the GUI for minutes."""
    linear, angular = _deflections(linear, angular)
    box = shape.BoundBox
    diagonal = box.DiagonalLength
    if linear < MIN_RELATIVE_DEFLECTION * diagonal:
        raise BridgeError("invalid_arguments", "linear_deflection must be at least 1e-4 of the shape bounding box diagonal "
                          f"({MIN_RELATIVE_DEFLECTION * diagonal:.6g} mm for this shape)")
    return MeshPart.meshFromShape(Shape=shape, LinearDeflection=linear, AngularDeflection=angular, Relative=False)


def _mesh(doc_name, obj_name):
    obj = _object(doc_name, obj_name)
    if not hasattr(obj, "Mesh") or not obj.Mesh.CountFacets:
        raise BridgeError("invalid_mesh", "A nonempty native Mesh object is required", [_reference(obj)])
    if obj.Mesh.CountFacets > 100000:
        raise BridgeError("mesh_limit", "At most 100000 facets are supported", [_reference(obj)])
    return obj


def _global_mesh(obj, mesh=None):
    result = (mesh if mesh is not None else obj.Mesh).copy()
    result.Placement = obj.getGlobalPlacement()
    return result


def _defects(mesh, area_tolerance):
    seen, duplicates, degenerate, edges = set(), [], [], {}
    for index, facet in enumerate(mesh.Facets):
        points = [tuple(point) for point in facet.Points]
        key = tuple(sorted(points))
        if key in seen:
            duplicates.append(index)
        seen.add(key)
        vectors = [FreeCAD.Vector(*point) for point in points]
        if (vectors[1] - vectors[0]).cross(vectors[2] - vectors[0]).Length / 2 <= area_tolerance:
            degenerate.append(index)
        for start, end in ((0, 1), (1, 2), (2, 0)):
            edge = tuple(sorted((points[start], points[end])))
            edges[edge] = edges.get(edge, 0) + 1
    return duplicates, degenerate, sum(count == 1 for count in edges.values()), sum(count > 2 for count in edges.values())


def _signed_volume(mesh):
    origin = mesh.BoundBox.Center
    return sum((FreeCAD.Vector(*facet.Points[0]) - origin).dot(
        (FreeCAD.Vector(*facet.Points[1]) - origin).cross(FreeCAD.Vector(*facet.Points[2]) - origin))
        for facet in mesh.Facets) / 6


def _stats(mesh, area_tolerance=1e-12):
    duplicates, degenerate, boundary, nonmanifold = _defects(mesh, area_tolerance)
    closed = mesh.isSolid()
    inconsistent = mesh.hasNonUniformOrientedFacets()
    box = mesh.BoundBox
    components = mesh.getSeparateComponents()
    orientations = ["outward" if _signed_volume(component) > 0 else "inward" for component in components if component.isSolid()]
    orientation = ("inconsistent" if inconsistent else "open" if not closed else
                   orientations[0] if len(set(orientations)) == 1 else "mixed")
    return {"facets": mesh.CountFacets, "points": mesh.CountPoints, "components": len(components),
            "closed": closed, "orientation": orientation, "area_mm2": mesh.Area,
            "volume_mm3": mesh.Volume if closed else None,
            "bbox_mm": {"min": [box.XMin, box.YMin, box.ZMin], "max": [box.XMax, box.YMax, box.ZMax]},
            "defects": {"duplicate_facets": len(duplicates), "degenerate_facets": len(degenerate),
                        "boundary_edges": boundary, "nonmanifold_edges": nonmanifold,
                        "nonmanifold": mesh.hasNonManifolds(), "inconsistent_normals": inconsistent,
                        "self_intersections": mesh.hasSelfIntersections(), "invalid_points": mesh.hasInvalidPoints()},
            "area_tolerance_mm2": area_tolerance}


def _store(document, mesh, name, warnings):
    if not mesh.CountFacets or mesh.CountFacets > 100000 or mesh.hasInvalidPoints():
        raise BridgeError("invalid_mesh", "Result must have 1..100000 facets with finite coordinates")
    _check_extent(mesh, "Result")
    obj = document.addObject("Mesh::Feature", name)
    obj.Mesh = mesh
    document.recompute()
    result = inspect_mesh(document.Name, obj.Name)
    result["warnings"] = warnings
    return result


def create_mesh(doc_name, facets, name="Mesh"):
    document = _document(doc_name)
    if not isinstance(facets, list) or not 1 <= len(facets) <= 100000:
        raise BridgeError("invalid_arguments", "facets requires 1..100000 triangles")
    for facet in facets:
        if not isinstance(facet, list) or len(facet) != 3:
            raise BridgeError("invalid_arguments", "Each facet requires three XYZ points")
        for point in facet:
            if not isinstance(point, list) or len(point) != 3 or any(type(value) not in (int, float) or not math.isfinite(value) for value in point):
                raise BridgeError("invalid_arguments", "XYZ coordinates must be finite numbers in mm")
            if any(abs(value) > MAX_COORDINATE for value in point):
                raise BridgeError("invalid_arguments", f"XYZ coordinates must stay within +-{MAX_COORDINATE:g} mm")
    return _store(document, Mesh.Mesh(facets), name, ["Input facets may be defective; inspect or repair before solid conversion."])


def _inspect_cloud(doc_name, obj_name, compare_to):
    """Point cloud facts, and the deviation from a reference solid; None if the object is not a point cloud."""
    from freecad_ai_bridge import file_formats

    document = FreeCAD.listDocuments().get(doc_name)
    obj = document.getObject(obj_name) if document else None
    if obj is None or not (obj.isDerivedFrom("Points::Feature") or compare_to):
        return None
    reference = None
    if compare_to:
        reference = document.getObject(compare_to)
        if reference is None:
            raise BridgeError("object_not_found", f"compare_to '{compare_to}' does not exist", [{"document": doc_name}])
    points = file_formats.points_of(obj, 0.1, 0.5)
    low = [min(point[i] for point in points) for i in range(3)]
    high = [max(point[i] for point in points) for i in range(3)]
    result = {"reference": {"document": doc_name, "object": obj.Name}, "label": obj.Label, "type": obj.TypeId,
              "points": len(points), "bbox_mm": {"min": low, "max": high}}
    if reference is not None:
        result["deviation"] = file_formats.deviation(points, reference)
    return result


def inspect_mesh(doc_name, obj_name, area_tolerance=1e-12, compare_to=None):
    cloud = _inspect_cloud(doc_name, obj_name, compare_to)
    if cloud is not None:
        if cloud["type"] != "Points::Feature":
            cloud["mesh"] = inspect_mesh(doc_name, obj_name, area_tolerance)
        return cloud
    area_tolerance = _number(area_tolerance, "area_tolerance", False, maximum=MAX_AREA_TOLERANCE)
    obj = _mesh(doc_name, obj_name)
    return dict(_stats(_global_mesh(obj), area_tolerance), reference=_reference(obj), name=obj.Name,
                label=obj.Label, warnings=[], units="mm")


def from_shape(doc_name, obj_name, linear_deflection=0.1, angular_deflection=0.5, name="Mesh"):
    linear, angular = _deflections(linear_deflection, angular_deflection)
    document = _document(doc_name)
    _, obj, shape = _shape(document.Name, obj_name)
    mesh = _mesh_shape(shape, linear, angular)
    if shape.Solids:
        stats = _stats(mesh)
        defects = stats["defects"]
        if not stats["closed"] or defects["nonmanifold"] or defects["duplicate_facets"] or defects["degenerate_facets"] or stats["orientation"] != "outward":
            raise BridgeError("triangulation_failed", "Tolerances are too coarse: the triangulation of this solid is not a closed manifold; "
                              "use a smaller linear_deflection or angular_deflection", [_reference(obj)], stats)
    result = _store(document, mesh, name, ["Static triangulation; feature history and source dependencies are not retained."])
    result.update(source=_reference(obj), linear_deflection_mm=linear, angular_deflection_rad=angular, relative=False)
    return result


def repair_mesh(doc_name, obj_name, remove_duplicates=True, remove_degenerate=True,
                orient_normals=True, max_hole_edges=0, area_tolerance=1e-12, require_closed=False):
    area = _number(area_tolerance, "area_tolerance", False, maximum=MAX_AREA_TOLERANCE)
    if any(type(value) is not bool for value in (remove_duplicates, remove_degenerate, orient_normals, require_closed)):
        raise BridgeError("invalid_arguments", "Repair flags must be boolean")
    if type(max_hole_edges) is not int or not 0 <= max_hole_edges <= 10000:
        raise BridgeError("invalid_arguments", "max_hole_edges must be an integer in 0..10000; zero disables hole filling")
    obj = _mesh(doc_name, obj_name)
    mesh = obj.Mesh.copy()
    placement = mesh.Placement
    before = _stats(_global_mesh(obj, mesh), area)
    duplicate_indices, degenerate_indices, _, _ = _defects(mesh, area)
    indices = set(duplicate_indices if remove_duplicates else []) | set(degenerate_indices if remove_degenerate else [])
    if indices:
        mesh = Mesh.Mesh([facet.Points for index, facet in enumerate(mesh.Facets) if index not in indices])
    if not mesh.CountFacets or mesh.hasNonManifolds() or mesh.hasInvalidPoints() or mesh.hasSelfIntersections():
        raise BridgeError("mesh_not_repairable", "Empty, nonmanifold, invalid or self-intersecting mesh is outside bounded repair", [_reference(obj)], {"before": before})
    if orient_normals:
        mesh.harmonizeNormals()
        combined = Mesh.Mesh()
        for component in mesh.getSeparateComponents():
            if component.isSolid() and _signed_volume(component) < 0:
                component.flipNormals()
            combined.addMesh(component)
        mesh = combined
    if max_hole_edges:
        mesh.fillupHoles(max_hole_edges)
        if orient_normals:
            mesh.harmonizeNormals()
            if mesh.isSolid() and _signed_volume(mesh) < 0:
                mesh.flipNormals()
    mesh.Placement = placement
    after = _stats(_global_mesh(obj, mesh), area)
    if after["defects"]["nonmanifold"] or after["defects"]["self_intersections"] or (require_closed and not after["closed"]):
        raise BridgeError("mesh_not_repairable", "Requested bounded repair did not meet the target", [_reference(obj)], {"before": before, "after": after})
    obj.Mesh = mesh
    obj.Document.recompute()
    return {"reference": _reference(obj), "before": before, "after": after,
            "removed_facets": len(indices), "max_hole_edges": max_hole_edges,
            "area_tolerance_mm2": area, "warnings": ["No general healing, remeshing or self-intersection repair is promised."]}


def modify_mesh(doc_name, obj_name, operation, reduction=0.5, tolerance=0.1, iterations=3):
    """Simplify (fewer facets) or smooth a mesh in place."""
    if operation not in ("decimate", "smooth"):
        raise BridgeError("invalid_arguments", "operation must be decimate or smooth")
    reduction = _number(reduction, "reduction", minimum=0.01, maximum=0.99)
    tolerance = _number(tolerance, "tolerance", minimum=1e-6, maximum=MAX_COORDINATE)
    if type(iterations) is not int or not 1 <= iterations <= 100:
        raise BridgeError("invalid_arguments", "iterations must be an integer in 1..100")
    obj = _mesh(doc_name, obj_name)
    mesh = obj.Mesh.copy()
    before = _stats(_global_mesh(obj, mesh))
    if operation == "decimate":
        mesh.decimate(tolerance, reduction)
    else:
        mesh.smooth("Laplace", iterations)
    after = _stats(_global_mesh(obj, mesh))
    if not mesh.CountFacets or mesh.hasInvalidPoints() or (before["closed"] and not after["closed"]):
        raise BridgeError("invalid_mesh", "The result would be empty or no longer closed; use a smaller reduction or tolerance",
                          [_reference(obj)], {"before": before, "after": after})
    obj.Mesh = mesh
    obj.Document.recompute()
    warning = ("Simplification changes the surface; check volume and bounding box." if operation == "decimate"
               else "Laplace smoothing shrinks the body and rounds edges; check the volume.")
    return {"reference": _reference(obj), "operation": operation, "before": before, "after": after, "warnings": [warning]}


def to_shape(doc_name, obj_name, target="solid", tolerance=0.01, name="MeshShape"):
    tolerance = _number(tolerance, "tolerance", minimum=MIN_SEWING_TOLERANCE, maximum=MAX_SEWING_TOLERANCE)
    if target not in {"shape", "solid"}:
        raise BridgeError("invalid_arguments", "target must be shape or solid")
    obj = _mesh(doc_name, obj_name)
    diagnostics = _stats(_global_mesh(obj))
    defects = diagnostics["defects"]
    if any(defects[key] for key in ("duplicate_facets", "degenerate_facets", "nonmanifold", "self_intersections", "invalid_points", "inconsistent_normals")):
        raise BridgeError("invalid_mesh", "Repair mesh defects before conversion", [_reference(obj)], diagnostics)
    if target == "solid" and (not diagnostics["closed"] or diagnostics["components"] != 1 or diagnostics["orientation"] != "outward"):
        raise BridgeError("mesh_not_solid", "Solid requires one closed outward-oriented component", [_reference(obj)], diagnostics)
    shape = Part.Shape()
    shape.makeShapeFromMesh(obj.Mesh.Topology, tolerance)
    if target == "solid":
        if len(shape.Shells) != 1 or not shape.Shells[0].isClosed():
            raise BridgeError("mesh_not_solid", "Native conversion did not produce one closed shell")
        shape = Part.makeSolid(shape.Shells[0])
    shape.Placement = obj.getGlobalPlacement().multiply(obj.Placement.inverse()).multiply(shape.Placement)
    if shape.isNull() or not shape.isValid() or (target == "solid" and (not shape.Solids or shape.Volume <= 0)):
        raise BridgeError("conversion_failed", "Native mesh conversion produced invalid geometry")
    result = obj.Document.addObject("Part::Feature", name)
    result.Shape = shape
    obj.Document.recompute()
    return {"reference": _reference(result), "name": result.Name, "source": _reference(obj),
            "shape_valid": True, "solids": len(shape.Solids), "volume_mm3": shape.Volume,
            "tolerance_mm": tolerance, "diagnostics": diagnostics,
            "warnings": ["Static faceted BRep; original curved surfaces and feature history cannot be reconstructed."]}