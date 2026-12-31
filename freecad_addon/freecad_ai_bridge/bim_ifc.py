"""Reading IFC files with IfcOpenShell for the BIM tools: needs no FreeCAD document."""

from freecad_ai_bridge.contracts import BridgeError

IFC_MAX_BYTES = 64 * 1024 * 1024
IFC_MAX_ELEMENTS = 2000
MAX_LISTED = 256          # bounded inspect answers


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


def _orient_breps(path) -> int:
    """Turn the faces of every faceted body in the file the same way (outwards); returns the number of repaired bodies.

    FreeCAD's exporter decides the loop direction from the face's centre of mass, which is wrong for non-convex faces
    (the chevron ends of a gable roof): the shell is then inconsistent and every reader gets a wrong volume. Shells whose
    edges are not shared by exactly two loops are left as they are."""
    import ifcopenshell

    model = ifcopenshell.open(str(path))
    repaired = 0
    for brep in model.by_type("IfcFacetedBrep"):
        faces = []
        for face in brep.Outer.CfsFaces:
            loops = []
            for bound in face.Bounds:
                points = [tuple(round(value, 6) for value in point.Coordinates) for point in bound.Bound.Polygon]
                loops.append(points if bound.Orientation else points[::-1])
            faces.append((face, loops))
        edges = {}
        for index, (_, loops) in enumerate(faces):
            for points in loops:
                for first, second in zip(points, points[1:] + points[:1]):
                    edges.setdefault(frozenset((first, second)), []).append((index, first))
        if any(len(uses) != 2 for uses in edges.values()):
            continue
        neighbours = [[] for _ in faces]
        for (one, start), (other, other_start) in edges.values():
            differ = start == other_start  # a consistent shell runs through a shared edge in opposite directions
            neighbours[one].append((other, differ))
            neighbours[other].append((one, differ))
        flip = [None] * len(faces)
        flipped = []
        for seed in range(len(faces)):
            if flip[seed] is not None:
                continue
            flip[seed], part, queue = False, [seed], [seed]
            while queue:
                current = queue.pop()
                for other, differ in neighbours[current]:
                    if flip[other] is None:
                        flip[other] = flip[current] != differ
                        part.append(other)
                        queue.append(other)
            volume = 0.0
            for index in part:
                for points in faces[index][1]:
                    points = points[::-1] if flip[index] else points
                    a = points[0]
                    for b, c in zip(points[1:], points[2:]):
                        volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                                   + a[2] * (b[0] * c[1] - b[1] * c[0]))
            if volume < 0:
                for index in part:
                    flip[index] = not flip[index]
            flipped.extend(index for index in part if flip[index])
        for index in flipped:
            for bound in faces[index][0].Bounds:
                bound.Orientation = not bound.Orientation
        repaired += bool(flipped)
    if repaired:
        model.write(str(path))
    return repaired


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
