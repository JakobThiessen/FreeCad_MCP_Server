"""Structured native FreeCAD Assembly operations."""

import csv
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError
from freecad_ai_bridge.assembly_support import (
    COUPLING_JOINTS,
    MAX_DISTANCE,
    _EXPLODED_PROPERTIES,
    _SUBELEMENT,
    _apply_limits,
    _apply_value,
    _assembly,
    _bom_object,
    _bom_rows,
    _bom_table,
    _cell_address,
    _cell_value,  # noqa: F401 - used through this module
    _collision_pairs,
    _column_names,
    _component,
    _connector,  # noqa: F401 - used through this module
    _document,
    _explode_offsets,
    _explode_spec,
    _exploded_data,
    _exploded_shape,
    _is_component,
    _is_missing,
    _joint,
    _joint_dof,
    _joint_group,
    _joint_value,
    _limit_state,
    _limit_states,
    _limit_text,
    _load_joint_module,
    _migrate_joint_viewproviders,  # noqa: F401 - used through this module
    _normalize_bom_columns,
    _number,
    _object,
    _orient,
    _placement,
    _placement_data,
    _reference,
    _reference_data,
    _refresh_bom,
    _require_satisfied,
    _require_subelement,
    _rotation,
    _solve,
    _stored_offsets,  # noqa: F401 - used through this module
    _sweep_collisions,
    _tree_dof,
    _validate_limits,
    _validate_value,
    _vector,
    _write_xlsx,
)


JOINT_TYPES = {"fixed": 0, "revolute": 1, "cylindrical": 2, "slider": 3, "ball": 4,
               "distance": 5, "parallel": 6, "angle": 8,  # indices into FreeCAD's JointObject.JointTypes
               "rack_pinion": 9, "screw": 10, "gears": 11, "belt": 12}
LIMIT_KEYS = ("length_min", "length_max", "angle_min", "angle_max")


def create_assembly(doc_name: str, name: str = "Assembly") -> dict:
    document = _document(doc_name)
    if not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "Assembly name must be nonempty")
    _load_joint_module()
    assembly = document.addObject("Assembly::AssemblyObject", name)
    assembly.Type = "Assembly"
    joints = assembly.newObject("Assembly::JointGroup", "Joints")
    return {"reference": {"document": document.Name, "object": assembly.Name},
            "name": assembly.Name, "joint_group": joints.Name}


def add_component(doc_name: str, assembly_name: str, source_document: str, source_object: str,
                  name: str = "Component", position: list = None, rotation: list = None) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    source_doc = _document(source_document)
    source = _object(source_doc, source_object)
    if source is assembly or assembly in source.OutListRecursive:
        raise BridgeError("dependency_cycle", "Component source would introduce an Assembly dependency cycle")
    if source_doc is not document:
        if not source_doc.FileName or not document.FileName:
            raise BridgeError("invalid_reference", "Save both source and Assembly documents before inserting an external component")
        if source_doc.HasPendingTransaction:
            raise BridgeError("transaction_conflict", "Source document has a foreign pending transaction")
    if not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "Component name must be nonempty")
    link_type = "Assembly::AssemblyLink" if source.isDerivedFrom("Assembly::AssemblyObject") else "App::Link"
    component = assembly.newObject(link_type, name)
    component.LinkedObject = source
    if hasattr(component, "LinkTransform"):  # Assembly::AssemblyLink (sub-assembly) has none on FreeCAD 1.1.4
        component.LinkTransform = True
    component.Label = source.Label
    component.Placement = _placement(position or [0, 0, 0], rotation or [0, 0, 0])
    component.recompute()
    warnings = (["External source file must remain available and be saved separately."]
                if source_doc is not document else [])
    return {"reference": {"document": document.Name, "object": component.Name}, "name": component.Name,
            "source": {"document": source_doc.Name, "object": source.Name},
            "placement": _placement_data(component.Placement), "warnings": warnings}


def set_grounded(doc_name: str, assembly_name: str, component_name: str, grounded: bool = True) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    component = _component(assembly, component_name)
    if type(grounded) is not bool:
        raise BridgeError("invalid_arguments", "grounded must be boolean")
    group = _joint_group(assembly)
    grounds = [item for item in group.Group
               if hasattr(item, "ObjectToGround") and item.ObjectToGround is component]
    if grounded and not grounds:
        grounded_names = {item.ObjectToGround.Name for item in group.Group
                          if hasattr(item, "ObjectToGround") and item.ObjectToGround is not None}
        graph = {}
        for joint in group.Group:
            if not hasattr(joint, "JointType") or bool(joint.Suppressed):
                continue
            first = _reference_data(joint.Reference1)
            second = _reference_data(joint.Reference2)
            if first and second:
                graph.setdefault(first["component"], set()).add(second["component"])
                graph.setdefault(second["component"], set()).add(first["component"])
        reachable = {component.Name}
        pending = [component.Name]
        while pending:
            current = pending.pop()
            for neighbor in graph.get(current, ()):
                if neighbor not in reachable:
                    reachable.add(neighbor)
                    pending.append(neighbor)
        if reachable & grounded_names:
            raise BridgeError("assembly_unsolved",
                              "Grounding this component would overconstrain its connected joint tree")
        joint_module = _load_joint_module()
        ground = group.newObject("App::FeaturePython", f"Ground_{component.Name}")
        joint_module.GroundedJoint(ground, component)
        if FreeCAD.GuiUp:
            joint_module.ViewProviderGroundedJoint(ground.ViewObject)
        grounds = [ground]
    elif not grounded:
        for ground in grounds:
            document.removeObject(ground.Name)
        grounds = []
    document.recompute()
    solver_code = _solve(assembly)
    return {"reference": {"document": document.Name, "object": component.Name}, "grounded": grounded,
            "ground_joint": grounds[0].Name if grounds else None, "solver_code": solver_code}


def create_joint(doc_name: str, assembly_name: str, joint_type: str, component1: str, component2: str,
                 subelement1: str = "", vertex1: str = "", subelement2: str = "", vertex2: str = "",
                 offset1_position: list = None, offset1_rotation: list = None,
                 offset2_position: list = None, offset2_rotation: list = None,
                 length_min: float = None, length_max: float = None,
                 angle_min: float = None, angle_max: float = None, name: str = "Joint",
                 distance: float = None, angle: float = None, distance2: float = None) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    if joint_type not in JOINT_TYPES:
        raise BridgeError("invalid_arguments", f"Unsupported joint type '{joint_type}'")
    first = _component(assembly, component1)
    second = _component(assembly, component2)
    if first is second:
        raise BridgeError("invalid_arguments", "A joint requires two different components")
    for label, value in (("subelement1", subelement1), ("vertex1", vertex1),
                         ("subelement2", subelement2), ("vertex2", vertex2)):
        if not isinstance(value, str):
            raise BridgeError("invalid_arguments", f"{label} must be a string")
        if value and not _SUBELEMENT.match(value):
            raise BridgeError("invalid_arguments",
                              f"{label} must be empty or FaceN/EdgeN/VertexN with N >= 1, got '{value}'")
    if not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "Joint name must be nonempty")
    for component, values in ((first, (subelement1, vertex1)), (second, (subelement2, vertex2))):
        for value in values:
            if value:
                _require_subelement(component, value)
    _validate_limits(joint_type, length_min, length_max, angle_min, angle_max)
    radii = COUPLING_JOINTS.get(joint_type)
    if radii:
        values = (distance, distance2)[:radii]
        if angle is not None or (radii == 1 and distance2 is not None) or any(
                type(value) not in (int, float) or not 0 < value <= MAX_DISTANCE for value in values):
            raise BridgeError("invalid_arguments", f"A {joint_type} joint needs " + (
                "distance and distance2 (the two radii in mm)" if radii == 2 else
                "distance (pinion radius or thread pitch in mm)") + " and no other value")
    else:
        if distance2 is not None:
            raise BridgeError("invalid_arguments", "distance2 applies only to gears and belt joints")
        _validate_value(joint_type, distance, angle)
    if joint_type == "distance" and distance is None:
        raise BridgeError("invalid_arguments", "A distance joint requires distance (mm)")
    if joint_type == "angle" and angle is None:
        raise BridgeError("invalid_arguments", "An angle joint requires angle (degrees)")
    document.recompute()
    joint_module = _load_joint_module()
    joint = _joint_group(assembly).newObject("App::FeaturePython", name)
    joint_module.Joint(joint, JOINT_TYPES[joint_type])
    if FreeCAD.GuiUp:
        joint_module.ViewProviderJoint(joint.ViewObject)
    joint.Offset1 = _placement(offset1_position or [0, 0, 0], offset1_rotation or [0, 0, 0],
                               "offset1_position", "offset1_rotation")
    joint.Offset2 = _placement(offset2_position or [0, 0, 0], offset2_rotation or [0, 0, 0],
                               "offset2_position", "offset2_rotation")
    _apply_limits(joint, length_min, length_max, angle_min, angle_max)
    refs = [[first, [subelement1, vertex1 or subelement1]],
            [second, [subelement2, vertex2 or subelement2]]]
    try:
        joint.Proxy.setJointConnectors(joint, refs)
        if joint_type in ("distance", "parallel", "angle"):
            if joint_type != "distance" or distance is not None:
                _orient(assembly, joint, angle)
        if radii:
            joint.Distance = distance
            if radii == 2:
                joint.Distance2 = distance2
        else:
            _apply_value(assembly, joint, distance, angle, first)  # after the connectors: FreeCAD solves on change
        document.recompute()
        solver_code = _solve(assembly)
        _require_satisfied(assembly, joint, angle)
    except BridgeError:
        raise
    except Exception as error:
        raise BridgeError("invalid_joint_reference", f"Joint connector resolution failed: {error}") from error
    from freecad_ai_bridge.motion_study import left_open

    still_open = left_open(assembly)
    return {"warnings": ["The solver reports success but these joints are not closed: " + "; ".join(still_open[:4])]
            if still_open else [],
            "reference": {"document": document.Name, "object": joint.Name}, "name": joint.Name,
            "joint_type": joint.JointType, "relative_dof": _joint_dof(joint), **_joint_value(assembly, joint),
            "reference1": _reference_data(joint.Reference1), "reference2": _reference_data(joint.Reference2),
            "solver_code": solver_code}


def set_joint(doc_name: str, assembly_name: str, joint_name: str, suppressed: bool = None,
              offset1_position: list = None, offset1_rotation: list = None,
              offset2_position: list = None, offset2_rotation: list = None,
              length_min: float = None, length_max: float = None,
              angle_min: float = None, angle_max: float = None, clear_limits: list = None,
              distance: float = None, angle: float = None) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    joint = _joint(assembly, joint_name)
    joint_type = joint.JointType.lower()
    updates_given = {"length_min": length_min, "length_max": length_max,
                     "angle_min": angle_min, "angle_max": angle_max}
    if clear_limits is not None:
        if (not isinstance(clear_limits, list) or any(key not in LIMIT_KEYS for key in clear_limits) or
                len(set(clear_limits)) != len(clear_limits)):
            raise BridgeError("invalid_arguments", f"clear_limits must be unique entries of {list(LIMIT_KEYS)}")
        if any(updates_given[key] is not None for key in clear_limits):
            raise BridgeError("invalid_arguments", "A limit cannot be set and cleared in the same call")
    if suppressed is not None and type(suppressed) is not bool:
        raise BridgeError("invalid_arguments", "suppressed must be boolean or null")
    current_limits = {
        "length_min": joint.LengthMin.Value if joint.EnableLengthMin else None,
        "length_max": joint.LengthMax.Value if joint.EnableLengthMax else None,
        "angle_min": joint.AngleMin.Value if joint.EnableAngleMin else None,
        "angle_max": joint.AngleMax.Value if joint.EnableAngleMax else None,
    }
    updates = {"length_min": length_min, "length_max": length_max,
               "angle_min": angle_min, "angle_max": angle_max}
    limits = {key: None if key in (clear_limits or ()) else (updates[key] if updates[key] is not None else value)
              for key, value in current_limits.items()}
    _validate_limits(joint_type, **limits)
    _validate_value(joint_type, distance, angle)
    if suppressed is not None:
        joint.Suppressed = suppressed
    if offset1_position is not None or offset1_rotation is not None:
        position = _vector(offset1_position, "offset1_position") if offset1_position is not None else joint.Offset1.Base
        rotation = _rotation(offset1_rotation, "offset1_rotation") if offset1_rotation is not None else joint.Offset1.Rotation
        joint.Offset1 = FreeCAD.Placement(position, rotation)
    if offset2_position is not None or offset2_rotation is not None:
        position = _vector(offset2_position, "offset2_position") if offset2_position is not None else joint.Offset2.Base
        rotation = _rotation(offset2_rotation, "offset2_rotation") if offset2_rotation is not None else joint.Offset2.Rotation
        joint.Offset2 = FreeCAD.Placement(position, rotation)
    _apply_limits(joint, **limits)
    if angle is not None:
        _orient(assembly, joint, angle)
    _apply_value(assembly, joint, distance, angle)
    document.recompute()
    solver_code = _solve(assembly)
    _require_satisfied(assembly, joint, angle)
    return {"reference": {"document": document.Name, "object": joint.Name}, "joint_type": joint.JointType,
            "suppressed": bool(joint.Suppressed), **_joint_value(assembly, joint), "solver_code": solver_code}


def set_component_pose(doc_name: str, assembly_name: str, component_name: str,
                       position: list, rotation: list, solve: bool = True) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    component = _component(assembly, component_name)
    component.Placement = _placement(position, rotation)
    warnings = []
    if solve:
        document.recompute()
        solver_code = _solve(assembly)
        # FreeCAD stores limits but its static solve does not hold a set pose inside them: say so
        warnings = ["The pose passes a joint limit: " + _limit_text(name, kind, data)
                    for name, state in _limit_states(assembly).items() for kind, data in state["exceeded"].items()]
    else:
        solver_code = None
        warnings = ["Assembly was not solved after setting the component pose."]
    return {"reference": {"document": document.Name, "object": component.Name},
            "placement": _placement_data(component.Placement), "solver_code": solver_code, "warnings": warnings}


def inspect_assembly(doc_name: str, assembly_name: str) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    group = _joint_group(assembly)
    components = [item for item in assembly.Group if _is_component(item)]
    grounded = {item.ObjectToGround.Name for item in group.Group
                if hasattr(item, "ObjectToGround") and item.ObjectToGround is not None}
    joints = [item for item in group.Group if hasattr(item, "JointType")]
    joint_data = []
    edges = []
    for joint in joints:
        first = _reference_data(joint.Reference1)
        second = _reference_data(joint.Reference2)
        active = not bool(joint.Suppressed)
        state = _limit_state(joint)
        joint_data.append({**({"position": {"angle_deg": round(state["angle_deg"], 4), "length_mm": round(state["length_mm"], 4)},
                               "limits_exceeded": state["exceeded"]} if state else {}),
                           "name": joint.Name, "joint_type": joint.JointType,
                           "relative_dof": _joint_dof(joint), **_joint_value(assembly, joint), "suppressed": not active,
                           "reference1": first, "reference2": second,
                           "limits": {"length_min": joint.LengthMin.Value if joint.EnableLengthMin else None,
                                      "length_max": joint.LengthMax.Value if joint.EnableLengthMax else None,
                                      "angle_min": joint.AngleMin.Value if joint.EnableAngleMin else None,
                                      "angle_max": joint.AngleMax.Value if joint.EnableAngleMax else None}})
        if active and first and second:
            edges.append((first["component"], second["component"], _joint_dof(joint)))
    dof, warning = _tree_dof([item.Name for item in components], grounded, edges)
    warnings = [warning] if warning else []
    return {"reference": {"document": document.Name, "object": assembly.Name},
            "components": [{"name": item.Name,
                            "source": {"document": item.LinkedObject.Document.Name,
                                       "object": item.LinkedObject.Name} if item.LinkedObject else None,
                            "grounded": item.Name in grounded, "placement": _placement_data(item.Placement),
                            "resolved": item.LinkedObject is not None} for item in components],
            "joints": joint_data, "independent_dof": dof, "dof_exact": dof is not None,
            "solver_state": list(assembly.State), "warnings": warnings}


def check_collisions(doc_name: str, assembly_name: str, contact_tolerance: float = 0.001,
                     volume_tolerance: float = 0.000001, motion: dict = None, interference_only=False, between: list = None) -> dict:
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    if (isinstance(contact_tolerance, bool) or not isinstance(contact_tolerance, (int, float)) or
            not math.isfinite(contact_tolerance) or contact_tolerance < 0 or
            isinstance(volume_tolerance, bool) or not isinstance(volume_tolerance, (int, float)) or
            not math.isfinite(volume_tolerance) or volume_tolerance < 0):
        raise BridgeError("invalid_arguments", "Collision tolerances must be finite and nonnegative")
    if between is not None:
        if motion is not None:
            raise BridgeError("invalid_arguments", "between is for the current pose, not together with motion")
        known = {item.Name for item in assembly.Group if _is_component(item)}
        if (not isinstance(between, list) or len(between) != 2 or not all(isinstance(group, list) and group for group in between)
                or not all(isinstance(name, str) for group in between for name in group)):
            raise BridgeError("invalid_arguments", "between takes two non-empty lists of component names")
        unknown = sorted({name for group in between for name in group} - known)
        if unknown:
            raise BridgeError("invalid_reference", f"Not a component of '{assembly.Name}': {', '.join(unknown)}")
        if set(between[0]) & set(between[1]):
            raise BridgeError("invalid_arguments", "A component can only be in one of the two groups")
    if motion is not None:
        swept = _sweep_collisions(document, assembly, motion, contact_tolerance, volume_tolerance)
        return {"reference": {"document": document.Name, "object": assembly.Name}, "motion": swept,
                "contact_tolerance": contact_tolerance, "volume_tolerance": volume_tolerance,
                "warnings": ["Collisions are checked at discrete steps only; a thin part can pass between two steps.",
                             *swept.pop("coupling_warnings")]}
    pairs = _collision_pairs(assembly, contact_tolerance, volume_tolerance, bool(interference_only), between)
    return {"reference": {"document": document.Name, "object": assembly.Name}, "pairs": pairs,
            "interferences": [pair for pair in pairs if pair["interference"]],
            "contact_tolerance": contact_tolerance, "volume_tolerance": volume_tolerance,
            "warnings": ["Static discrete collision check only; no continuous motion or safety guarantee."]}
CSV_DELIMITERS = {"comma": ",", "semicolon": ";", "tab": "\t"}
CSV_ENCODINGS = {"utf-8": "utf-8", "utf-8-sig": "utf-8-sig"}


def create_exploded_view(doc_name: str, assembly_name: str, mode: str = "radial", factor: float = 0.5, distance: float = 30.0,
                         axis: list = None, offsets: dict = None, name: str = "Exploded") -> dict:
    """Create an exploded view of the top-level components as a static Part feature (usable as a TechDraw source).

    mode radial: every component moves away from the assembly center by factor x its distance from it; axis: components
    are ordered along the axis and spaced by distance mm; manual: explicit {component Name: [dx, dy, dz]} offsets in mm.
    """
    document = _document(doc_name)
    assembly = _assembly(document, assembly_name)
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise BridgeError("invalid_arguments", "A feature Name of 1..128 characters is required")
    spec = _explode_spec(mode, factor, distance, axis, offsets)
    items, computed = _explode_offsets(assembly, spec)
    feature = document.addObject("Part::Feature", name)
    feature.Shape = _exploded_shape(items, computed)
    store = {key: [value.x, value.y, value.z] for key, value in computed.items()}
    for prop, value in zip(_EXPLODED_PROPERTIES, (assembly.Name, json.dumps(spec), json.dumps(store))):
        feature.addProperty("App::PropertyString", prop, "MCP")
        setattr(feature, prop, value)
        feature.setEditorMode(prop, 1)
    document.recompute()
    return _exploded_data(feature, computed, assembly)


def update_exploded_view(doc_name: str, exploded_name: str) -> dict:
    """Recompute an MCP exploded view from the current assembly state with its stored mode and parameters."""
    document = _document(doc_name)
    feature = _object(document, exploded_name)
    if feature.TypeId != "Part::Feature" or "MCPExplodedAssembly" not in feature.PropertiesList:
        raise BridgeError("invalid_reference", f"Object '{exploded_name}' is not an MCP exploded view", [_reference(feature)])
    assembly = document.getObject(feature.MCPExplodedAssembly)
    if assembly is None:
        raise BridgeError("drawing_reference_lost", "The assembly of this exploded view was removed", [_reference(feature)])
    spec = json.loads(feature.MCPExplodedSpec)
    old = json.loads(feature.MCPExplodedOffsets)
    items, computed = _explode_offsets(assembly, spec)
    feature.Shape = _exploded_shape(items, computed)
    feature.MCPExplodedOffsets = json.dumps({key: [value.x, value.y, value.z] for key, value in computed.items()})
    document.recompute()
    data = _exploded_data(feature, computed, assembly)
    data["moved"] = sorted(key for key, value in computed.items()
                           if key not in old or FreeCAD.Vector(*old[key]).distanceToPoint(value) > 1e-6)
    data["removed_components"] = sorted(set(old) - set(computed))
    return data


def create_bom(doc_name: str, name: str = "BillOfMaterials", columns: list = None, assembly_name: str = None,
               detail_parts: bool = True, detail_sub_assemblies: bool = True, only_parts: bool = False) -> dict:
    """Create a native Assembly::BomObject (columns starting with '.' read that property of each part).

    With assembly_name the BOM is created under the assembly's BomGroup like the GUI does, otherwise at the document root.
    The BOM is a snapshot: it is filled now and updated by refresh (get_bom/export_bom), not by later model edits.
    """
    document = _document(doc_name)
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise BridgeError("invalid_arguments", "BOM name must be a nonempty string up to 128 characters")
    for flag, label in ((detail_parts, "detail_parts"), (detail_sub_assemblies, "detail_sub_assemblies"),
                        (only_parts, "only_parts")):
        if type(flag) is not bool:
            raise BridgeError("invalid_arguments", f"{label} must be boolean")
    column_names = _normalize_bom_columns(columns)
    if assembly_name is not None:
        if not isinstance(assembly_name, str) or not assembly_name.strip():
            raise BridgeError("invalid_arguments", "assembly_name must be a nonempty string when provided")
        assembly = _assembly(document, assembly_name)
        assembly_path = FreeCAD.getResourceDir() + "Mod/Assembly"
        if assembly_path not in sys.path:
            sys.path.insert(0, assembly_path)
        try:
            import UtilsAssembly
        except Exception as error:
            raise BridgeError("assembly_unavailable", f"Native Assembly utilities are unavailable: {error}") from error
        bom = UtilsAssembly.getBomGroup(assembly).newObject("Assembly::BomObject", name)
    else:
        bom = document.addObject("Assembly::BomObject", name)
    bom.columnsNames = column_names
    bom.detailParts = detail_parts
    bom.detailSubAssemblies = detail_sub_assemblies
    bom.onlyParts = only_parts
    bom.touch()
    document.recompute()
    return {"reference": {"document": document.Name, "object": bom.Name}, "name": bom.Name,
            "columns": list(bom.columnsNames), "assembly": assembly_name, "detail_parts": bool(bom.detailParts),
            "detail_sub_assemblies": bool(bom.detailSubAssemblies), "only_parts": bool(bom.onlyParts),
            "warnings": ["The BOM is a snapshot of the model at creation; later edits appear after get_bom/export_bom with refresh=true."]}


def get_bom(doc_name: str, bom_name: str, refresh: bool = True, offset: int = 0, limit: int = 200) -> dict:
    """Read BOM rows (header + data) as structured values; refresh=true updates the stored snapshot first (not undoable)."""
    document = _document(doc_name)
    bom = _bom_object(document, bom_name)
    if type(refresh) is not bool:
        raise BridgeError("invalid_arguments", "refresh must be boolean")
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 1000:
        raise BridgeError("invalid_arguments", "offset must be >= 0 and limit 1..1000")
    if refresh:
        _refresh_bom(document, bom)
    rows = _bom_rows(bom)
    header, data = (rows[0], rows[1:]) if rows else ([], [])
    page = data[offset:offset + limit]
    return {"reference": {"document": document.Name, "object": bom.Name}, "columns": header, "rows": page,
            "total_rows": len(data), "offset": offset, "limit": limit, "has_more": offset + len(page) < len(data),
            "refreshed": refresh,
            "warnings": [] if refresh else ["refresh=false: rows are the stored snapshot and may not reflect later model edits."]}


def export_bom(doc_name: str, bom_name: str, path: str, overwrite: bool = False, refresh: bool = True,
               delimiter: str = "comma", encoding: str = "utf-8", format: str = "csv") -> dict:
    """Write the BOM as CSV, JSON or XLSX (atomic, no clobber unless overwrite); refresh=true first updates the stored snapshot.

    format json writes {"columns": [...], "rows": [{column: value}]} (delimiter is ignored); csv honours delimiter; xlsx writes one
    sheet (numbers as numbers, text as text, never formulas; delimiter and encoding are ignored).
    """
    document = _document(doc_name)
    bom = _bom_object(document, bom_name)
    for flag, label in ((overwrite, "overwrite"), (refresh, "refresh")):
        if type(flag) is not bool:
            raise BridgeError("invalid_arguments", f"{label} must be boolean")
    if delimiter not in CSV_DELIMITERS or encoding not in CSV_ENCODINGS or format not in ("csv", "json", "xlsx"):
        raise BridgeError("invalid_arguments", "delimiter must be comma|semicolon|tab, encoding utf-8|utf-8-sig, format csv|json|xlsx")
    if not isinstance(path, str) or not path:
        raise BridgeError("invalid_arguments", f"An absolute .{format} path is required")
    target = Path(path)
    if not target.is_absolute() or target.suffix.lower() != "." + format:
        raise BridgeError("invalid_arguments", f"An absolute .{format} path matching format={format} is required")
    target = target.resolve()
    if not target.parent.is_dir() or (target.exists() and not target.is_file()):
        raise BridgeError("invalid_arguments", "Existing parent directory and regular output file required")
    if target.exists() and not overwrite:
        raise BridgeError("file_exists", "Existing output requires overwrite=true")
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Cannot export during another caller's transaction",
                          [{"document": document.Name}])
    if refresh:
        _refresh_bom(document, bom)
    rows = _bom_rows(bom)
    if not rows:
        raise BridgeError("empty_bom", "The BOM has no cells; create or refresh it first",
                          [{"document": document.Name, "object": bom.Name}])
    formula_like = (sum(1 for row in rows[1:] for cell in row if isinstance(cell, str) and cell[:1] in ("=", "+", "@"))
                    if format == "csv" else 0)
    try:
        with tempfile.TemporaryDirectory(prefix="freecad-bom-", dir=target.parent) as directory:
            staged = Path(directory) / ("bom." + format)
            if format == "xlsx":
                _write_xlsx(staged, rows, bom.Label[:31] or "BOM")
            else:
                with staged.open("w", newline="", encoding=CSV_ENCODINGS[encoding]) as sink:
                    if format == "json":
                        json.dump({"columns": rows[0], "rows": [dict(zip(rows[0], row)) for row in rows[1:]]}, sink,
                                  ensure_ascii=False, indent=2, allow_nan=False)
                        sink.write("\n")
                    else:
                        csv.writer(sink, delimiter=CSV_DELIMITERS[delimiter], lineterminator="\n").writerows(rows)
            if not staged.is_file() or not staged.stat().st_size:
                raise OSError("No complete output was produced")
            try:
                if overwrite:
                    os.replace(staged, target)
                else:
                    os.link(staged, target)
            except FileExistsError as error:
                raise BridgeError("file_exists", "Output appeared during export; not overwritten") from error
    except BridgeError:
        raise
    except Exception as error:
        failure = BridgeError("file_write_failed", f"BOM export failed at {target}: {error}",
                              [{"document": document.Name, "object": bom.Name}])
        failure.bridge_state = "unknown"
        raise failure from error
    warnings = ["File export is not undoable."]
    if formula_like:
        warnings.append(f"{formula_like} cell(s) start with '=', '+' or '@'; spreadsheet programs may read them as formulas.")
    return {"reference": {"document": document.Name, "object": bom.Name}, "path": str(target),
            "bytes": target.stat().st_size, "rows": len(rows) - 1, "columns": rows[0], "format": format,
            "delimiter": delimiter if format == "csv" else None, "encoding": encoding if format != "xlsx" else None, "refreshed": refresh,
            "warnings": warnings}


MISSING_MARKERS = ("n/a", "keine angaben")  # what the native BOM writes for a property the part does not have (localized)


def check_bom(doc_name: str, bom_name: str, required: list = None, refresh: bool = True, missing_markers: list = None) -> dict:
    """Check BOM rows: required properties present and nonempty, duplicate part numbers, quantities, empty entries.

    required: property Names (default PartNumber, Material) that must exist as BOM columns '.<Name>' and be nonempty in every row.
    Read-only on the model; refresh=true updates the stored BOM first. Findings are reported, never repaired.
    A value counts as missing when it is empty or the marker FreeCAD writes for a property the part does not have
    ("N/A", German "Keine Angaben"); other locales: pass their text in missing_markers.
    """
    document = _document(doc_name)
    if missing_markers is not None:
        _column_names(missing_markers, "missing_markers")
    markers = set(MISSING_MARKERS) | {item.strip().lower() for item in missing_markers or []}
    required = _column_names(["PartNumber", "Material"] if required is None else required, "required")
    bom, header, data = _bom_table(document, bom_name, refresh)
    index = {name: position for position, name in enumerate(header)}
    name_at, quantity_at = index.get("Name"), index.get("Quantity")
    issues = []

    def add(code, row, message, column=None):
        issues.append({"code": code, "row": row, "name": data[row - 1][name_at] if row and name_at is not None else None,
                       "column": column, "message": message})

    for item in required:
        if "." + item not in index:
            add("column_missing", None, f"The BOM has no column '.{item}'; add it with assembly_create_bom columns", "." + item)
    property_columns = [position for name, position in index.items() if name.startswith(".")]
    seen_numbers = {}
    for number, row in enumerate(data, start=1):
        for item in required:
            position = index.get("." + item)
            if position is not None and _is_missing(row[position], markers):
                add("missing_value", number, f"Property '{item}' is empty", "." + item)
        if quantity_at is not None:
            quantity = _number(row[quantity_at])
            if quantity is None or quantity <= 0:
                add("invalid_quantity", number, f"Quantity {row[quantity_at]!r} is not a positive number", "Quantity")
        if property_columns and all(_is_missing(row[position], markers) for position in property_columns):
            add("empty_entry", number, "No property value is set for this part")
        part_number_at = index.get(".PartNumber")
        if part_number_at is not None and not _is_missing(row[part_number_at], markers):
            seen_numbers.setdefault(str(row[part_number_at]).strip(), []).append(number)
    for part_number, numbers in seen_numbers.items():
        if len(numbers) > 1:
            for number in numbers:
                add("duplicate_part_number", number, f"Part number '{part_number}' is used by rows {numbers}", ".PartNumber")
    counts = {}
    for issue in issues:
        counts[issue["code"]] = counts.get(issue["code"], 0) + 1
    return {"reference": {"document": document.Name, "object": bom.Name}, "ok": not issues, "rows_checked": len(data),
            "required": required, "missing_markers": sorted(markers), "issue_counts": counts, "issues": issues[:500], "truncated": len(issues) > 500,
            "refreshed": refresh, "warnings": ["Findings are reported only; nothing is changed."]}


def summarize_bom(doc_name: str, bom_name: str, value_columns: list = None, group_by: str = None, refresh: bool = True) -> dict:
    """Sum Quantity x value per column (default '.UnitCost'), optionally grouped by another column such as '.Currency'.

    No unit or currency conversion: values are summed as stored. Rows whose value is empty or not a number are skipped and listed.
    A mass total needs a numeric mass column (e.g. a custom float property Mass in kg, column '.Mass'); it is not derived from volume.
    """
    document = _document(doc_name)
    value_columns = _column_names([".UnitCost"] if value_columns is None else value_columns, "value_columns", 8)
    if group_by is not None and (not isinstance(group_by, str) or not group_by.strip()):
        raise BridgeError("invalid_arguments", "group_by must be a column name")
    bom, header, data = _bom_table(document, bom_name, refresh)
    index = {name: position for position, name in enumerate(header)}
    for name in ["Quantity"] + value_columns + ([group_by] if group_by else []):
        if name not in index:
            raise BridgeError("column_missing", f"The BOM has no column '{name}'", [{"document": document.Name, "object": bom.Name}])
    totals = {name: {} for name in value_columns}
    skipped = {name: [] for name in value_columns}
    total_quantity = 0
    for number, row in enumerate(data, start=1):
        quantity = _number(row[index["Quantity"]])
        if quantity is None or quantity <= 0:
            for name in value_columns:
                skipped[name].append({"row": number, "reason": "invalid_quantity"})
            continue
        total_quantity += quantity
        group = (str(row[index[group_by]]).strip() or "(none)") if group_by else "all"
        for name in value_columns:
            value = _number(row[index[name]])
            if value is None:
                skipped[name].append({"row": number, "reason": "no_numeric_value"})
            else:
                totals[name][group] = totals[name].get(group, 0) + quantity * value
    return {"reference": {"document": document.Name, "object": bom.Name}, "rows": len(data), "total_quantity": total_quantity,
            "group_by": group_by, "totals": {name: {group: round(value, 10) for group, value in groups.items()}
                                              for name, groups in totals.items()},
            "skipped": {name: items[:100] for name, items in skipped.items()}, "refreshed": refresh,
            "warnings": ["Values are summed as stored; there is no unit or currency conversion and no price or strength guarantee."]}


def bom_to_spreadsheet(doc_name: str, bom_name: str, sheet_name: str = "BOMSheet", overwrite: bool = False,
                       refresh: bool = True) -> dict:
    """Copy the BOM into a Spreadsheet::Sheet (header in row 1; text cells forced to text, numbers as numbers).

    The sheet is a static copy (not linked to the BOM); overwrite=true replaces an existing, unreferenced Spreadsheet of that Name.
    The refresh is outside the undo history, the sheet itself is one undoable transaction.
    """
    from freecad_ai_bridge.transactions import document_transaction

    document = _document(doc_name)
    if not isinstance(sheet_name, str) or not sheet_name.strip() or len(sheet_name) > 128 or type(overwrite) is not bool:
        raise BridgeError("invalid_arguments", "sheet_name must be a nonempty string and overwrite boolean")
    bom, header, data = _bom_table(document, bom_name, refresh)
    cells = len(header) * (len(data) + 1)
    if cells > 20000:
        raise BridgeError("limit_exceeded", f"{cells} cells exceed the limit of 20000")
    existing = document.getObject(sheet_name)
    if existing is not None and not existing.isDerivedFrom("Spreadsheet::Sheet"):
        raise BridgeError("invalid_arguments", f"Object '{sheet_name}' exists and is not a Spreadsheet",
                          [{"document": document.Name, "object": sheet_name}])
    if existing is not None and not overwrite:
        raise BridgeError("object_exists", f"Spreadsheet '{sheet_name}' exists; pass overwrite=true to replace its content",
                          [{"document": document.Name, "object": sheet_name}])
    if existing is not None and existing.InList:
        raise BridgeError("dependency_conflict", f"Spreadsheet '{sheet_name}' is referenced by {[item.Name for item in existing.InList]}",
                          [{"document": document.Name, "object": sheet_name}])
    with document_transaction(document, "MCP: bom_to_spreadsheet"):
        if existing is not None:  # replace the object: Undo restores an object, but not cells cleared in place (empty sheet)
            document.removeObject(existing.Name)
        sheet = document.addObject("Spreadsheet::Sheet", sheet_name)
        for row_number, row in enumerate([header] + data, start=1):
            for column, value in enumerate(row):
                address = _cell_address(column, row_number)
                if isinstance(value, str):
                    sheet.set(address, "'" + value)
                else:
                    sheet.set(address, repr(value))
    return {"reference": {"document": document.Name, "object": sheet.Name}, "name": sheet.Name, "bom": bom.Name,
            "rows": len(data), "columns": header, "cells": cells, "refreshed": refresh,
            "warnings": ["Static copy; refresh it by calling again with overwrite=true."]}
