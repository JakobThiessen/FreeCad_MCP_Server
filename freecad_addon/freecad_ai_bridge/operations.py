"""Core FreeCAD operations callable from the RPC server.

These functions run on the GUI thread and have full access to FreeCAD/FreeCADGui.
"""


import FreeCAD
import FreeCADGui

from freecad_ai_bridge.contracts import BRIDGE_API_VERSION, CONTRACT_VERSION, BridgeError, has_shape

# Patch versions whose Draft/Mesh/exchange/TechDraw drawing gates passed (1.1.4 since W2).
TESTED_PATCH_VERSIONS = ("1.1.1", "1.1.4", "26.3.0")


def execute_batch(steps: list, atomic: bool = True, preview: bool = False, dry_run: bool = False, expect: list = None) -> dict:
    """Validate/preview/execute a bounded allowlisted batch on the GUI thread."""
    from freecad_ai_bridge.batch import run_batch

    return run_batch(steps, atomic, preview, dry_run, expect)


def _approval_capabilities() -> dict:
    """C7d: optional human approval dialogs (FREECAD_MCP_CONFIRM), off by default."""
    from freecad_ai_bridge import approval

    return approval.describe()


def _lock_capabilities() -> dict:
    """A2: opt-in advisory document locks (FREECAD_MCP_LOCKS=1), off by default."""
    from freecad_ai_bridge import locks

    return locks.describe()


def _auth_capabilities() -> dict:
    """A3: whether the bridge demands the shared secret (the value is never reported)."""
    from freecad_ai_bridge import auth

    return auth.describe()


def _bridge_install_identity() -> dict:
    """Loaded package directory and SHA-256 over its sorted relative .py names and bytes."""
    import hashlib
    from pathlib import Path

    root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    files = sorted(root.glob("*.py"))
    for path in files:
        digest.update(path.name.encode("utf-8") + b"\0" + path.read_bytes() + b"\0")
    return {"package_path": str(root), "file_count": len(files), "sha256": digest.hexdigest()}


def _bim_capabilities() -> dict:
    """Stage 14a (opt-in host toolset 'bim'): Arch/IfcOpenShell availability; Arch is imported lazily and never required."""
    from freecad_ai_bridge.bim_ops import _arch_runtime

    return {"stage": "14d", "host_toolset": "bim (opt-in: FREECAD_MCP_TOOLSETS=all,bim)",
            "tested_versions": ["1.1.4", "26.3.0"], **_arch_runtime(),
            "operations": ["bim_create_structure", "bim_create_wall", "bim_inspect", "bim_set_containment",
                           "bim_create_structure_element", "bim_create_opening", "bim_set_hosting", "bim_create_roof", "bim_create_stairs",
                           "bim_create_axes", "bim_edit_element", "bim_set_ifc", "bim_set_material", "bim_quantities",
                           "bim_create_axis_system", "bim_create_grid", "bim_create_space", "bim_create_schedule",
                           "bim_create_section_plane", "bim_create_section_view", "bim_export_ifc", "bim_inspect_ifc", "bim_import_ifc"],
            "ifc": {"schema": "IFC4", "export": "native exporter, staged + atomic, read back with IfcOpenShell",
                    "inspect": "IfcOpenShell read-only, no document needed", "import": "NativeIFC, geometry-only project object (documented loss)"},
            "spaces": "from a closed wall ring (inner faces) or a closed solid; open rooms rejected; area reported",
            "schedule": "native Arch schedule spreadsheet; count/volume/length/area verified against quantities",
            "section_plane": "native section plane; cut regions per element computed from the solids",
            "edit": "walls (width, height, align, generated-base points) and structure elements (length, width, height)",
            "materials": "single (reuse by label, color, density) or wall layers summing to the wall width",
            "quantities": "per element and totals by kind; wall volume net of openings",
            "roof": "closed planar wire base, uniform or per-edge angle/run (90 = gable); rise = run*tan(angle) reported",
            "stairs": "straight or half-turn (U) flight with landing; riser=height/steps, tread=length/(steps-1); extends to -Y of its placement",
            "axes": "parallel lines at absolute positions, direction x or y; end points returned",
            "structure_elements": ["column", "beam", "slab"],
            "openings": {"presets": "native ArchWindow presets (windows and doors)", "host": "straight wall segments",
                         "void": "width x height x wall thickness, verified after recompute"},
            "structure": ["project", "site", "building", "level"],
            "wall_bases": ["points", "object_edge_path", "object_solid"], "wall_alignments": ["Left", "Center", "Right"],
            "coordinates": "document_global mm; a level groups objects and carries its elevation, it does not move members",
            "limits": ["corner/spiral stairs are not available in native Arch (straight and U-turn only)", "non-convex rooms are solid snapshots, not live boundary spaces", "schedules cannot hold IFC property columns", "IFC schema IFC4 only", "IFC import via the legacy importer is broken on 1.1.4 (NativeIFC geometry-only import is used)",
                       "no structural, code-compliance or quantity-takeoff guarantee"]}


def get_capabilities() -> dict:
    """Report loaded bridge contracts and runtime availability without recompute."""
    from freecad_ai_bridge.batch import BATCH_OPERATIONS
    from freecad_ai_bridge.document_ops import _SUPPORTED
    from freecad_ai_bridge.cam_ops import _probe_runtime as _probe_cam_runtime
    from freecad_ai_bridge.fem_ops import _probe_runtime
    from freecad_ai_bridge.security import raw_python_enabled

    try:
        import TechDraw
        scrub_edges_available = callable(getattr(TechDraw, "scrubEdges", None))
    except ImportError:
        scrub_edges_available = False
    tested_runtime = bool(FreeCAD.GuiUp) and ".".join(FreeCAD.Version()[:3]) in TESTED_PATCH_VERSIONS

    return {
        "contract_version": CONTRACT_VERSION,
        "bridge_api_version": BRIDGE_API_VERSION,
        "bridge_install": _bridge_install_identity(),
        "freecad_version": list(FreeCAD.Version()),
        "gui_available": bool(FreeCAD.GuiUp),
        "available_workbenches": sorted(FreeCADGui.listWorkbenches()) if FreeCAD.GuiUp else [],
        "fem_runtime": _probe_runtime(),
        "cam_runtime": _probe_cam_runtime(),
        "features": {
            "explicit_reference_resolution": True,
            "structured_errors": True,
            "atomic_batch": True,
            "multi_document_batch": True,
            "mutation_preview": True,
            "consistent_transactions": True,
            "document_editing": True,
            "typed_properties": True,
            "spreadsheet_expressions": True,
            "dependency_deletion_preview": True,
            "geometry_selection": True,
            "revision_checked_subelements": True,
            "geometric_measurement": True,
            "static_interference": True,
            "document_targeted_capture": True,
            "sketch_editing": True,
            "sketch_diagnostics": True,
            "sketch_external_geometry": True,
            "sketch_attachment": True,
            "partdesign_datums": True,
            "partdesign_end_conditions": True,
            "partdesign_multi_transform": True,
            "partdesign_feature_editing": True,
            "part_surface_modeling": True,
            "part_shape_validation_repair": True,
            "asynchronous_batch_jobs": True,
            "paginated_object_overview": True,
            "native_assembly": True,
            "techdraw_scrub_edges": scrub_edges_available,
            "techdraw_pages": bool(FreeCAD.GuiUp),
            "techdraw_drawings": tested_runtime,
            "draft_modeling": tested_runtime,
            "mesh_editing": tested_runtime,
            "structured_exchange": tested_runtime,
            "raw_python_enabled": raw_python_enabled(),
        },
        "approval": _approval_capabilities(),
        "document_locks": _lock_capabilities(),
        "authentication": _auth_capabilities(),
        "batch": {"operations": sorted(BATCH_OPERATIONS), "max_steps": 100, "max_bytes": 65536,
                  "references": "{'$ref': 'earlier_id'} resolves name; same document only",
                  "excluded": ["file_io", "document_lifecycle", "undo_redo", "nested_batch", "scripts"],
                  "preview": "validation and planned effects, not geometric simulation"},
            "jobs": {"operations": ["execute_batch"], "max_retained": 256,
                 "states": ["queued", "running", "succeeded", "failed", "cancelled", "unknown"],
                 "progress": "null when unavailable", "persistence": "current FreeCAD process only",
                 "cancellation": "queued only; running GUI/kernel work is not interruptible"},
        "options": {
            "source": "implemented bridge variants; native geometry/property compatibility checked during execution",
            "draft": {"stage": "11a", "tested_versions": list(TESTED_PATCH_VERSIONS),
                      "elements": ["line", "wire_open", "wire_closed", "rectangle", "circle", "arc", "text", "custom_label"],
                      "arrays": ["ortho_xyz", "polar_arbitrary_axis"], "max_instances": 1000,
                      "coordinates": "element-local XYZ mm with document-global position and normalized quaternion; global polar center/axis",
                      "editing": "complete same-kind specification; native parametric dependencies; nonfused arrays",
                      "limits": ["source provenance uses Names, not persistent UUIDs",
                                 "no automatic reassignment of removed or changed array sources",
                                            "other patch versions unverified"]},
                "mesh": {"stage": "11b", "tested_versions": list(TESTED_PATCH_VERSIONS), "max_facets": 100000,
                            "coordinates": "document-global mm; parent-aware inspection and static conversion",
                            "repair": ["duplicate_facets", "degenerate_facets", "normal_orientation", "bounded_hole_edges"],
                             "hole_edge_limit": 10000, "area_tolerance_unit": "mm2",
                            "triangulation": {"relative": False, "linear_unit": "mm", "angular_unit": "rad"},
                            "conversion_targets": ["shape", "single_closed_outward_solid"],
                            "limits": ["nonmanifold, invalid points and self-intersections are rejected",
                                          "no universal hole repair guarantee; source features are not parametric dependencies"]},
                "exchange": {"stage": "11c", "tested_versions": list(TESTED_PATCH_VERSIONS),
                                 "formats": ["step", "iges", "stl", "obj", "3mf", "dxf", "svg"], "units": "mm",
                                 "stl_encodings": ["ascii", "binary"], "max_import_bytes": 67108864,
                                 "max_selection": 100, "max_import_objects": 1000,
                                 "file_policy": "absolute matching suffix; no clobber unless explicit overwrite; atomic staged publication",
                                 "planar": "XY at Z=0: lines, open/closed polylines, circles and circular arcs",
                                 "limits": ["static geometry, no feature history or external link identity",
                                                "STEP uniform inherited RGB and simple hierarchy verified; per-face/link override palettes unverified",
                                                "mesh formats have no reliable units, materials or assembly hierarchy",
                                                "3MF export/import is one merged triangle mesh in mm; IGES is static BRep in mm without guaranteed colors or structure; a build without the 3MF or IGES writer fails with unsupported_feature",
                                                "DXF rebuilds connected edges as wires; labels and entity segmentation not preserved",
                                                "SVG paths allowed, no CSS, images or text roundtrip contract"]},
            "partdesign_datums": {"kinds": ["plane", "axis", "point"],
                                  "support": ["planar_face", "cylindrical_face", "edge", "vertex"],
                                  "attachment_offset": ["position_xyz_mm", "rotation_xyz_deg"]},
            "partdesign_pad": {"end_conditions": ["dimension", "up_to_first", "up_to_face", "two_lengths"],
                               "sides": ["one", "reversed", "symmetric", "two_lengths"]},
            "partdesign_pocket": {"end_conditions": ["dimension", "through_all", "up_to_first", "up_to_face", "two_lengths"],
                                  "sides": ["one", "reversed", "symmetric", "two_lengths"]},
            "revolution_groove": {"axes": ["V", "H", "N", "datum_axis"], "angle_unit": "deg",
                                  "sides": ["one", "reversed", "symmetric", "two_angles"]},
            "partdesign_loft_pipe": {"solid": [True], "shell": False, "loft": ["smooth", "ruled", "closed_additive"],
                                     "pipe_orientation": ["standard", "frenet"],
                                     "pipe_transition": ["transformed", "right", "round"],
                                     "path": ["whole_object", "EdgeN_list"]},
            "partdesign_hole": {"depth": ["dimension", "through_all"],
                                "cut": ["simple", "counterbore", "countersink"],
                                "threads": ["ISO_metric", "UNC"],
                                "thread_sizes": "validated against runtime enumeration; explicit size/pitch supported",
                                "thread_pitch": "ISO only (selects coarse or fine series)",
                                "requires_base_solid": True},
            "partdesign_dressup": {"fillet": ["constant"], "chamfer": ["equal", "two_distances"],
                                    "thickness_direction": ["inside", "outside"],
                                    "thickness_join": ["arc", "intersection"],
                                    "draft": ["neutral_plane", "pull_direction", "angle"],
                                    "selections": "revision_checked_only", "base": "body_tip",
                                    "draft_angle_deg": "nonzero, abs < 90"},
            "partdesign_patterns": {"types": ["linear", "polar", "mirrored", "multi_transform"],
                                    "references": ["body_origin", "datum"], "multiple_originals": True,
                                    "multi_transform_max_steps": 16, "max_occurrences": 100,
                                    "multi_transform_max_instances": 100},
            "partdesign_editing": {"profiles": True, "parameters": ["length", "second_length", "angle", "second_angle",
                                                                 "diameter", "depth", "occurrences", "radius", "size",
                                                                 "second_size", "value", "reversed"], "tip_preserved": True,
                                  "rolls_back_on_invalid_followers": True},
            "part_modeling": {"construction": ["wire", "face_with_holes", "shell", "solid", "extrusion",
                                                       "revolution", "loft", "constant_profile_sweep"],
                              "primitives": ["box", "cylinder", "sphere", "cone", "torus"],
                              "cylinder_angle_deg": "0 < angle <= 360",
                              "booleans": ["fuse", "cut", "common"],
                              "boolean_operands": "at least two distinct valid shapes; empty results rejected",
                              "dressups": {"fillet": "constant", "chamfer": "equal",
                                           "selections": "revision_checked (batch steps keep legacy EdgeN)"},
                              "transforms": ["set_placement", "move", "rotate", "scale", "mirror"],
                              "scale_factor": "0 < factor <= 1e6, about global origin, static copy",
                              "mirror_planes": ["XY", "XZ", "YZ"],
                              "loft": {"ruled": True, "smooth": True, "closed_min_sections": 3},
                              "sweep": {"orientation": ["standard", "frenet"],
                                        "transitions": ["transformed", "right_corner", "round"],
                                        "transformed": "tangent-continuous paths only"},
                              "section": True, "split": ["tool_shape", "plane"],
                              "offset": ["planar_wire_2d", "face_shell_solid_3d"],
                              "offset_joins": {"2d": ["arc", "tangent", "intersection"],
                                               "3d": ["arc", "intersection"],
                                               "3d_tangent": "unsupported_feature (kernel limitation)"},
                              "repair": ["validate", "refine", "sew", "bounded_shape_fix"],
                              "limits": ["no universal repair guarantee", "repair tolerance maximum 1 mm",
                                         "sewing verified for coincident faces, not geometric gap healing",
                                         "static derived Part features are not parametric source recomputations",
                                         "volume of non-solid shapes is not meaningful"]},
            "assembly": {"component_types": ["App::Link", "Assembly::AssemblyLink"],
                         "joint_types": ["fixed", "revolute", "slider", "cylindrical", "ball",
                                         "distance", "parallel", "angle"],
                         "relative_dof": {"fixed": 0, "revolute": 1, "slider": 1,
                                          "cylindrical": 2, "ball": 3, "parallel": 4, "angle": 5,
                                          "distance": "3 between two planar faces, otherwise not determined"},
                         "limits": {"length": ["slider", "cylindrical"],
                                    "angle": ["revolute", "cylindrical"]},
                         "dof_exact": "one grounded, connected, acyclic supported joint tree",
                         "motion": "discrete component pose followed by native solve",
                         "collision": "static discrete component-pair BRep check"},
            "planes": ["XY", "XZ", "YZ"],
            "sketch_angle_units": {"arc": "rad", "ellipse": "rad", "constraint": "deg"},
            "step": {"schema_selection": tested_runtime,
                     "schemas": ["AP214", "AP242"], "native_default_only": False,
                     "tool": "exchange_export", "legacy_export_step_native_default_only": True},
            "techdraw_scrub_edges": {"max_edges": 256, "revision_checked": True,
                                      "result": "static Part compound in document-global coordinates",
                                      "drawing_workflow": False},
            "techdraw_pages": {"stage": "10", "views": ["single_source_linked_part", "projection_group", "orthogonal_section", "detail"],
                               "readiness": "A5 and separate radius/angle fixtures verified on FreeCAD 1.1.1 and 1.1.4; other patch versions unverified",
                               "tested_versions": list(TESTED_PATCH_VERSIONS),
                               "dimensions": ["length", "distance", "distance_x", "distance_y", "diameter", "radius", "angle"],
                               "references": "revision-checked native zero-based Edge/Vertex selections; projected References2D, never Arbitrary",
                               "editing": "typed properties for annotation Text/TextSize and leader WayPoints",
                               "templates": "built-in relative paths or trusted absolute mm SVG",
                               "layout": ["paper_xy_mm", "scale_ratio", "rotation_deg", "editable_template_text"],
                               "export": ["pdf", "svg"], "overwrite": "explicit only",
                               "projection": "exact native HLR; two global Qt-pool waits of at most 10 seconds",
                               "limits": ["source provenance is object Names, not persistent UUID identity",
                                          "ordered geometry-rank provenance conservatively rejects projected topology changes; no automatic remapping",
                                          "no universal overlap validation or manufacturing assurance"]},
            "bim": _bim_capabilities(),
            "normal_mode": {"raw_python_disabled": not raw_python_enabled(),
                            "developer_opt_in": "FREECAD_MCP_ALLOW_RAW_PYTHON=1",
                            "sandbox": False},
            "geometry_selection": {"kinds": ["face", "edge", "vertex"], "max_page": 256, "max_subelements": 10000,
                                   "filters": ["geometry_type", "position", "bbox", "normal", "axis", "radius", "area", "length"],
                                   "coordinates": "document_global; position is center of mass or vertex point",
                                   "revision": "conservative session/document token; object changes, recompute, Undo/Redo and reopen invalidate; requery, never remap",
                                   "consumers": ["part_fillet", "part_chamfer", "partdesign_fillet", "partdesign_chamfer",
                                                 "partdesign_thickness", "partdesign_draft", "measure_distance", "measure_angle",
                                                 "highlight_subelements", "capture_view"],
                                   "legacy_selectors": "EdgeN/FaceN remain unprotected where a tool still accepts them (part_wire, sketch); batch steps keep EdgeN/integers; part_fillet/part_chamfer MCP tools require revision-checked selections"},
            "measurement": {"distance": "finite BRep minimum distance, <=32 closest point pairs",
                            "angle": "selected line/line, plane/plane, line/plane; smallest unoriented 0..90 deg",
                            "interference": "whole closed-solid objects in one document; static discrete only",
                            "contact_tolerance_mm": 0.001, "volume_tolerance_mm3": 0.000001},
            "capture_view": {"views": ["isometric", "front", "back", "top", "bottom", "left", "right"],
                             "options": ["direction", "objects", "section (capped, axis x/y/z)", "page_name (TechDraw page)"],
                             "min_dimension_px": 64, "max_dimension_px": 2048, "max_highlights": 100,
                             "recompute": False, "response": "ContractResponse JSON text plus native MCP PNG"},
            "document_editing": {"property_types": sorted(_SUPPORTED), "max_properties": 100,
                                 "max_property_list": 256, "containers": ["group", "body"],
                                 "copy": "recursive native copy; retained source dependencies rejected",
                                 "external_links": "both documents must be saved; explicitly recompute dependent documents",
                                 "safe_files": "save_document_safe/close_document_safe; legacy Save/Close retain old behavior",
                                 "deletion": "exact confirmed dependency/ownership set, single document only"},
            "spreadsheet": {"cells": "A1..ZZ99999", "max_cells": 256, "max_content_length": 4096,
                            "formulas": "native arithmetic and same-document object/cell references; no function calls",
                            "aliases": "native identifiers; reserved unit names such as W are rejected"},
            "sketcher": {"geometry_crud": ["move_point", "construction", "delete"],
                         "constraint_crud": ["value", "driving_reference", "active_inactive", "delete"],
                         "diagnostics": ["dof", "conflicting_ids", "redundant_ids", "partially_redundant_ids"],
                         "external_geometry": "revision-checked same-document edge selection",
                         "attachment": ["PartDesign::Plane", "revision-checked planar face", "offset_xyz", "rotation_xyz"],
                         "drawing": ["trim_line_arc", "extend_line_arc", "fillet_line_arc", "copy", "clone", "mirror"],
                         "limits": ["FreeCAD 1.1 trim cannot use axes", "no arbitrary spline edit suite"]},
        },
        "units": {"length": "mm", "area": "mm^2", "volume": "mm^3", "angle": "deg"},
        "coordinates": {
            "model": "document_global for top-level primitives; placements/transforms parent_local",
            "sketch_geometry": "sketch_local_xy",
            "legacy_exceptions": "See docs/CONTRACTS.md; existing angle parameters retain their units.",
        },
        "references": {
            "document": "internal Name, never Label or file path",
            "object": "internal Name within the explicit document, never Label",
            "lifetime": "name lookup in currently open documents; not a persistent identity token",
        },
    }


def resolve_reference(doc_name: str, obj_name: str = None) -> dict:
    """Resolve exact internal names without active-document or label fallback."""
    if not isinstance(doc_name, str) or not doc_name.strip():
        raise BridgeError("invalid_arguments", "doc_name must be a nonempty internal document name")
    if obj_name is not None and (not isinstance(obj_name, str) or not obj_name.strip()):
        raise BridgeError("invalid_arguments", "obj_name must be a nonempty internal object name")
    reference = {"document": doc_name}
    if obj_name is not None:
        reference["object"] = obj_name
    doc = FreeCAD.listDocuments().get(doc_name)
    if doc is None:
        raise BridgeError("document_not_found", f"Document '{doc_name}' is not open", [reference])
    if obj_name is None:
        return {"reference": reference, "label": doc.Label, "type": "App::Document"}
    obj = doc.getObject(obj_name)
    if obj is None:
        raise BridgeError("object_not_found", f"Object '{obj_name}' is not in '{doc_name}'", [reference])
    return {"reference": reference, "label": obj.Label, "type": obj.TypeId}


# =============================================================================
# Document Operations
# =============================================================================


def get_document_state() -> dict:
    """Get state of all open documents and their objects."""
    docs = {}
    for name, doc in FreeCAD.listDocuments().items():
        objects = []
        for obj in doc.Objects:
            obj_info = {
                "name": obj.Name,
                "label": obj.Label,
                "type": obj.TypeId,
            }
            if hasattr(obj, "Shape") and obj.Shape:
                obj_info["shape_type"] = obj.Shape.ShapeType
                obj_info["is_valid"] = obj.Shape.isValid()
            objects.append(obj_info)
        docs[name] = {"objects": objects, "file_name": doc.FileName}

    return {
        "documents": docs,
        "active_document": FreeCAD.ActiveDocument.Name if FreeCAD.ActiveDocument else None,
    }


def create_document(name: str) -> dict:
    """Create a new document."""
    doc = FreeCAD.newDocument(name)
    return {"name": doc.Name, "label": doc.Label}


def open_document(path: str) -> dict:
    """Open a document from file."""
    doc = FreeCAD.openDocument(path)
    from freecad_ai_bridge.assembly_ops import _migrate_joint_viewproviders

    migrated = _migrate_joint_viewproviders(doc)
    from freecad_ai_bridge.headless import mark_clean

    mark_clean(doc.Name)
    result = {"name": doc.Name, "label": doc.Label, "file_name": doc.FileName}
    if migrated:
        result["migrated_joint_viewproviders"] = migrated
    return result


def save_document(name: str = None, path: str = None, overwrite: bool = False) -> dict:
    """Save a document with the same protections as save_document_safe.

    Saving to the document's own file needs no overwrite flag; any other existing destination does.
    """
    from pathlib import Path

    from freecad_ai_bridge.document_ops import save_document_safe

    doc = FreeCAD.getDocument(name) if name else FreeCAD.ActiveDocument
    if not doc:
        raise ValueError("No document to save")
    if type(overwrite) is not bool:
        raise BridgeError("invalid_arguments", "overwrite must be boolean")
    own = bool(doc.FileName) and (not path or (Path(path).is_absolute() and Path(path).resolve() == Path(doc.FileName).resolve()))
    result = save_document_safe(doc.Name, path or None, overwrite or own)
    return {"name": doc.Name, "file_name": result["file_name"], "bytes": result["bytes"]}


def close_document(name: str, discard_changes: bool = False) -> dict:
    """Close a document; unsaved changes and cross-document dependents are refused like close_document_safe."""
    from freecad_ai_bridge.document_ops import close_document_safe

    return close_document_safe(name, discard_changes)


def list_objects(doc_name: str = None) -> list:
    """List all objects in a document."""
    doc = FreeCAD.getDocument(doc_name) if doc_name else FreeCAD.ActiveDocument
    if not doc:
        raise ValueError("No active document")

    objects = []
    for obj in doc.Objects:
        info = {
            "name": obj.Name,
            "label": obj.Label,
            "type": obj.TypeId,
            "visibility": obj.ViewObject.Visibility if hasattr(obj, "ViewObject") and obj.ViewObject else None,
        }
        if has_shape(obj):
            info["shape_type"] = obj.Shape.ShapeType
            bb = obj.Shape.BoundBox
            info["bounding_box"] = {
                "x_min": bb.XMin, "y_min": bb.YMin, "z_min": bb.ZMin,
                "x_max": bb.XMax, "y_max": bb.YMax, "z_max": bb.ZMax,
            }
        objects.append(info)
    return objects


def list_objects_page(doc_name: str, offset: int = 0, limit: int = 100) -> dict:
    """List a bounded page of objects from an explicit document."""
    if not isinstance(doc_name, str) or not doc_name.strip():
        raise BridgeError("invalid_arguments", "doc_name must be a nonempty internal document name")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise BridgeError("invalid_arguments", "offset must be a nonnegative integer")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 256:
        raise BridgeError("invalid_arguments", "limit must be an integer from 1 to 256")
    doc = FreeCAD.listDocuments().get(doc_name)
    if doc is None:
        raise BridgeError("document_not_found", f"Document '{doc_name}' is not open", [{"document": doc_name}])
    objects = doc.Objects
    page = []
    for obj in objects[offset:offset + limit]:
        info = {"name": obj.Name, "label": obj.Label, "type": obj.TypeId}
        if has_shape(obj):
            info["shape_type"] = obj.Shape.ShapeType
            info["is_valid"] = obj.Shape.isValid()
        page.append(info)
    return {
        "reference": {"document": doc.Name},
        "offset": offset,
        "limit": limit,
        "total": len(objects),
        "has_more": offset + len(page) < len(objects),
        "objects": page,
    }


def inspect_object(obj_name: str, doc_name: str = None) -> dict:
    """Get detailed information about an object."""
    doc = FreeCAD.getDocument(doc_name) if doc_name else FreeCAD.ActiveDocument
    if not doc:
        raise ValueError("No active document")

    obj = doc.getObject(obj_name)
    if not obj:
        raise ValueError(f"Object '{obj_name}' not found")

    info = {
        "name": obj.Name,
        "label": obj.Label,
        "type": obj.TypeId,
        "properties": {},
    }

    for prop in obj.PropertiesList:
        try:
            val = getattr(obj, prop)
            # Convert FreeCAD types to serializable values
            if hasattr(val, "x") and hasattr(val, "y") and hasattr(val, "z"):
                info["properties"][prop] = {"x": val.x, "y": val.y, "z": val.z}
            elif isinstance(val, (int, float, str, bool)):
                info["properties"][prop] = val
            else:
                info["properties"][prop] = str(val)
        except Exception:
            pass

    if has_shape(obj):
        shape = obj.Shape
        info["shape"] = {
            "type": shape.ShapeType,
            "is_valid": shape.isValid(),
            "volume": shape.Volume if hasattr(shape, "Volume") else None,
            "area": shape.Area if hasattr(shape, "Area") else None,
            "num_faces": len(shape.Faces),
            "num_edges": len(shape.Edges),
            "num_vertices": len(shape.Vertexes),
        }

    return info


def delete_object(obj_name: str, doc_name: str = None) -> dict:
    """Delete an object from a document."""
    doc = FreeCAD.getDocument(doc_name) if doc_name else FreeCAD.ActiveDocument
    if not doc:
        raise ValueError("No active document")

    from freecad_ai_bridge.document_ops import _deletion_set

    targets = _deletion_set(doc.Name, [obj_name])
    if len(targets) != 1 or targets[0].Name != obj_name:
        raise BridgeError("dependency_conflict", "Use preview_delete/delete_objects to confirm dependent or owned objects",
                          [{"document": target.Document.Name, "object": target.Name} for target in targets])
    doc.removeObject(obj_name)
    return {"deleted": obj_name}
