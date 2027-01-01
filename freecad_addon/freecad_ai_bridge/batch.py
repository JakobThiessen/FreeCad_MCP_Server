"""Bounded structured modeling batches executed entirely on the GUI thread."""

import inspect
import json
import math
import re

import FreeCAD

from freecad_ai_bridge.contracts import BridgeError, error_response, exact_bounds
from freecad_ai_bridge.security import resolve_function
from freecad_ai_bridge import cancel
from freecad_ai_bridge.transactions import document_transaction


BATCH_OPERATIONS = {
    "part_box": ("part_ops", "make_box"),
    "part_cylinder": ("part_ops", "make_cylinder"),
    "part_sphere": ("part_ops", "make_sphere"),
    "part_cone": ("part_ops", "make_cone"),
    "part_torus": ("part_ops", "make_torus"),
    "move_object": ("part_ops", "move_object"),
    "set_placement": ("part_ops", "set_placement"),
    "boolean_cut": ("part_ops", "boolean_cut"),
    "part_fillet": ("part_ops", "part_fillet"),
    "part_chamfer": ("part_ops", "part_chamfer"),
    "delete_object": ("operations", "delete_object"),
    "sketch_add_profile": ("sketcher_ops", "add_profile"),
    # docs/BATCH_MODELING.md Q1: a complete PartDesign part in one batch; no face/edge selections (stale after the first step)
    "partdesign_body": ("partdesign_ops", "create_body"),
    "create_sketch": ("sketcher_ops", "create_sketch"),
    "partdesign_pad": ("partdesign_ops", "pad"),
    "partdesign_pocket": ("partdesign_ops", "pocket"),
    "partdesign_revolution": ("partdesign_ops", "revolution"),
    "partdesign_groove": ("partdesign_ops", "groove"),
    "partdesign_hole": ("partdesign_ops", "hole"),
    # Q2: variables, datums, patterns and lofts
    "create_varset": ("document_ops", "create_varset"),
    "partdesign_datum": ("partdesign_ops", "create_datum"),
    "partdesign_linear_pattern": ("partdesign_ops", "linear_pattern"),
    "partdesign_polar_pattern": ("partdesign_ops", "polar_pattern"),
    "partdesign_mirrored": ("partdesign_ops", "mirrored"),
    "partdesign_multi_transform": ("partdesign_ops", "multi_transform"),
    "partdesign_loft": ("partdesign_ops", "loft"),
    "partdesign_helix": ("partdesign_ops", "helix"),
    "partdesign_primitive": ("partdesign_ops", "primitive"),
    "partdesign_subtractive_loft": ("partdesign_ops", "subtractive_loft"),
    # docs/EDGE_FILTER.md K2: edges described by edge_filter, evaluated when the step runs
    "partdesign_fillet": ("partdesign_ops", "fillet"),
    "partdesign_chamfer": ("partdesign_ops", "chamfer"),
    # Stage 14a (host toolset "bim"): structured BIM operations; nested spec validated by the operation itself
    "bim_create_structure": ("bim_ops", "create_structure"),
    "bim_create_wall": ("bim_ops", "create_wall"),
    "bim_set_containment": ("bim_ops", "set_containment"),
    "bim_create_structure_element": ("bim_ops", "create_structure_element"),
    "bim_create_opening": ("bim_ops", "create_opening"),
    "bim_set_hosting": ("bim_ops", "set_hosting"),
    "bim_create_roof": ("bim_ops", "create_roof"),
    "bim_create_stairs": ("bim_ops", "create_stairs"),
    "bim_create_axes": ("bim_ops", "create_axes"),
    "bim_create_axis_system": ("bim_ops", "create_axis_system"),
    "bim_create_grid": ("bim_ops", "create_grid"),
    "bim_create_space": ("bim_ops", "create_space"),
    "bim_create_element": ("bim_ops", "create_element"),
    "bim_create_specialist": ("bim_ops", "create_specialist"),
    "bim_create_schedule": ("bim_ops", "create_schedule"),
    "bim_create_section_plane": ("bim_ops", "create_section_plane"),
    "bim_create_section_view": ("bim_ops", "create_section_view"),
    "bim_edit_element": ("bim_ops", "edit_element"),
    "bim_set_ifc": ("bim_ops", "set_ifc"),
    "bim_set_material": ("bim_ops", "set_material"),
}
REFERENCE_PARAMETERS = {"obj_name", "base_name", "tool_name", "parent", "container", "host", "level", "base", "sketch_name", "body_name",
                        "feature_name", "axis_name", "direction_name", "plane_name"}
# list parameters whose items (or, for transformations, their *_name fields) may be {"$ref": ...}
REFERENCE_LISTS = {"feature_names": "feature_name", "sketch_names": "sketch_name"}
_SKETCH_STEPS = {"create_sketch", "sketch_add_profile"}
_FEATURE_STEPS = {"partdesign_pad", "partdesign_pocket", "partdesign_revolution", "partdesign_groove", "partdesign_hole",
                  "partdesign_loft", "partdesign_subtractive_loft", "partdesign_helix", "partdesign_primitive"}
# numeric arguments that also take {"expression": "..."}, evaluated when the step runs (the operation checks the range)
_EXTRUDE = {"length", "second_length"}
_TURN = {"angle", "second_angle"}
EXPRESSION_PARAMETERS = {
    "partdesign_pad": _EXTRUDE, "partdesign_pocket": _EXTRUDE, "partdesign_revolution": _TURN, "partdesign_groove": _TURN,
    "partdesign_hole": {"diameter", "depth", "cut_diameter", "cut_depth", "countersink_angle"},
    "partdesign_fillet": {"radius"}, "partdesign_chamfer": {"size", "second_size"},
    "partdesign_linear_pattern": {"length", "occurrences"}, "partdesign_polar_pattern": {"angle", "occurrences"},
}
# parameters whose reference must point to a step returning this kind of object
REFERENCE_SOURCES = {"sketch_name": _SKETCH_STEPS, "body_name": {"partdesign_body"}, "feature_name": _FEATURE_STEPS,
                     "axis_name": {"partdesign_datum"}, "direction_name": {"partdesign_datum"}, "plane_name": {"partdesign_datum"}}
_DRESSUPS = {"part_fillet": "radius", "part_chamfer": "size", "partdesign_fillet": "radius", "partdesign_chamfer": "size"}
# base_name also names a Part object in boolean_cut, so its source steps are limited per operation
_DRESSUP_BASES = _FEATURE_STEPS | {"partdesign_linear_pattern", "partdesign_polar_pattern", "partdesign_mirrored",
                                   "partdesign_multi_transform", "partdesign_fillet", "partdesign_chamfer"}
_DATUM_KINDS = {"axis_name": "axis", "direction_name": "axis", "plane_name": "plane"}
_EFFECTS = {"delete_object": "delete leaf object", "set_placement": "replace placement", "move_object": "move object",
            "add_profile": "add constrained profile to an existing sketch", "create_body": "create PartDesign Body",
            "create_sketch": "create sketch", "create_varset": "create variable set", "create_datum": "create datum"}


def _spec_references(arguments):
    """(holder, key) pairs of Names inside a BIM wall spec that may be {'$ref': ...}: level and base.name."""
    spec = arguments.get("spec")
    if not isinstance(spec, dict):
        return []
    pairs = [(spec, "level")] if "level" in spec else []
    if isinstance(spec.get("base"), dict) and "name" in spec["base"]:
        pairs.append((spec["base"], "name"))
    return [(holder, key) for holder, key in pairs if isinstance(holder[key], dict)]


def _invalid(message):
    raise BridgeError("invalid_batch", message)


def _check_reference(operation, name, value, document, seen):
    """Check one {'$ref': id} for the object-name parameter ``name`` against the earlier steps."""
    if name not in REFERENCE_PARAMETERS or set(value) != {"$ref"} or not isinstance(value["$ref"], str):
        _invalid("Only object-name arguments accept {'$ref': 'earlier_step_id'}")
    source = seen.get(value["$ref"])
    if source is None or source["doc_name"] != document or source["operation"] == "delete_object":
        _invalid("Result references require an earlier same-document step returning name")
    allowed = (_DRESSUP_BASES if name == "base_name" and operation.startswith("partdesign_")
               else REFERENCE_SOURCES.get(name, {source["operation"]}))
    if source["operation"] not in allowed:
        _invalid(f"{operation}.{name} cannot refer to a {source['operation']} step; expected " + " or ".join(sorted(allowed)))
    kind = _DATUM_KINDS.get(name)
    if kind and str(source["arguments"].get("kind")).lower() != kind:
        _invalid(f"{operation}.{name} requires a datum of kind '{kind}'")


def _check_list_references(operation, name, value, document, seen):
    if name in REFERENCE_LISTS:
        for item in value:
            if isinstance(item, dict):
                _check_reference(operation, REFERENCE_LISTS[name], item, document, seen)
            elif not isinstance(item, str) or not item.strip():
                _invalid(f"{operation}.{name} takes object names or {{'$ref': 'earlier_step_id'}}")
    elif name == "transformations":
        for item in value:
            for key, entry in item.items() if isinstance(item, dict) else ():
                if isinstance(entry, dict):
                    _check_reference(operation, key, entry, document, seen)


def _resolve_references(name, value, outputs):
    if isinstance(value, dict) and set(value) == {"$ref"}:
        return outputs[value["$ref"]]["name"]
    if name in REFERENCE_LISTS and isinstance(value, list):
        return [_resolve_references(None, item, outputs) for item in value]
    if name == "transformations" and isinstance(value, list):
        return [{key: _resolve_references(None, entry, outputs) for key, entry in item.items()} if isinstance(item, dict) else item
                for item in value]
    return value


def _validate_profile(step_id, arguments):
    from freecad_ai_bridge.sketch_profiles import validate

    try:
        validate(arguments["name"], arguments["profile"], arguments.get("construction", False))
    except BridgeError as error:
        _invalid(f"Step {step_id}: {error}")


def _validate_dressup(step_id, operation, arguments):
    """Fillet and chamfer: a size and exactly one edge description; selections of a Body are stale after the first step."""
    from freecad_ai_bridge.geometry_ops import _edge_filter

    if _DRESSUPS[operation] not in arguments:
        _invalid(f"Step {step_id}: {operation} requires {_DRESSUPS[operation]}")
    if operation.startswith("partdesign_") and "edges" in arguments:
        _invalid(f"{operation}.edges: edge selections are not available in a batch because the first step makes them stale; use edge_filter")
    if ("edges" in arguments) == ("edge_filter" in arguments):
        _invalid(f"Step {step_id}: {operation} requires either edges or edge_filter")
    if "edge_filter" in arguments:
        try:
            _edge_filter(arguments["edge_filter"])
        except BridgeError as error:
            _invalid(f"Step {step_id}: {error}")


def _validate(steps, atomic):
    if type(atomic) is not bool or not isinstance(steps, list) or not 1 <= len(steps) <= 100:
        _invalid("Batch requires 1..100 steps and a boolean atomic flag")
    if len(json.dumps(steps, allow_nan=False).encode("utf-8")) > 65536:
        _invalid("Batch payload exceeds 65536 UTF-8 bytes")
    seen = {}
    planned = []
    for step in steps:
        if not isinstance(step, dict) or set(step) != {"id", "operation", "doc_name", "arguments"}:
            _invalid("Each step requires exactly id, operation, doc_name and arguments")
        step_id = step["id"]
        if not isinstance(step_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", step_id) or step_id in seen:
            _invalid("Step IDs must be unique identifiers of 1..64 characters")
        operation = step["operation"]
        if not isinstance(operation, str) or operation not in BATCH_OPERATIONS:
            _invalid("Operation is not batch-allowlisted; lifecycle, file I/O, undo/redo and scripts are excluded")
        document = step["doc_name"]
        if not isinstance(document, str) or not document.strip():
            _invalid("Every step requires an explicit internal document name")
        arguments = step["arguments"]
        if not isinstance(arguments, dict) or "doc_name" in arguments:
            _invalid("arguments must be an object without doc_name; use the step's doc_name")
        module, function = BATCH_OPERATIONS[operation]
        module = "freecad_ai_bridge." + module
        target = resolve_function(module, function)
        signature = inspect.signature(target)
        try:
            bound = signature.bind(**arguments, doc_name=document)
        except TypeError as error:
            _invalid(str(error))
        if operation == "sketch_add_profile":
            _validate_profile(step_id, arguments)
        if operation in _DRESSUPS:
            _validate_dressup(step_id, operation, arguments)
        for name, value in arguments.items():
            if (operation == "sketch_add_profile" and name == "profile") or (operation in _DRESSUPS and name == "edge_filter"):
                continue
            if isinstance(value, dict) and operation.startswith("bim_") and signature.parameters[name].annotation is dict:
                for holder, key in _spec_references(arguments):
                    reference = holder[key]
                    source = seen.get(reference.get("$ref")) if set(reference) == {"$ref"} else None
                    if source is None or source["doc_name"] != document or source["operation"] == "delete_object":
                        _invalid("Result references require an earlier same-document step returning name")
                continue
            if name.endswith("_selection"):
                _invalid(f"{operation}.{name}: face and edge selections are not available in a batch because the first step makes "
                         "them stale; use the single tool")
            if isinstance(value, dict) and set(value) == {"expression"} and name in EXPRESSION_PARAMETERS.get(operation, ()):
                if not isinstance(value["expression"], str) or not value["expression"].strip():
                    _invalid(f"{operation}.{name}.expression must be a nonempty text")
                continue
            if isinstance(value, dict):
                _check_reference(operation, name, value, document, seen)
                continue
            expected = signature.parameters[name].annotation
            valid = ((expected is float and type(value) in {int, float} and math.isfinite(value))
                     or (expected is int and type(value) is int)
                     or (expected is bool and type(value) is bool)
                     or (expected is str and isinstance(value, str) and bool(value.strip()))
                     or (expected is list and isinstance(value, list)))
            if not valid:
                _invalid(f"Invalid type/value for {operation}.{name}")
            if isinstance(value, list):
                _check_list_references(operation, name, value, document, seen)
            if name in {"length", "width", "height", "radius", "size", "second_size", "second_length", "diameter", "depth", "cut_diameter", "cut_depth",
                        "thread_pitch"} and value <= 0:
                _invalid(f"{name} must be positive in mm")
            if name in {"radius1", "radius2"} and value < 0:
                _invalid(f"{name} must be nonnegative in mm")
            if name == "angle" and not 0 < value <= 360:
                _invalid("angle must be in (0,360] deg")
            if name == "edges" and not operation.startswith("bim_") and (not value or any(
                    not ((type(edge) is int and edge > 0) or (isinstance(edge, str) and re.fullmatch(r"Edge[1-9][0-9]*", edge)))
                    for edge in value)):
                _invalid("edges requires nonempty EdgeN or positive integer selections")
        bound.apply_defaults()
        planned.append((step, module, function, dict(bound.arguments)))
        seen[step_id] = step
    documents = {step["doc_name"] for step in steps}
    if atomic and len(documents) != 1:
        _invalid("Atomic batch requires exactly one existing document")
    for name in documents:
        doc = FreeCAD.listDocuments().get(name)
        if doc is None:
            raise BridgeError("document_not_found", f"Document '{name}' is not open", [{"document": name}])
        if doc.HasPendingTransaction:
            raise BridgeError("transaction_conflict", f"Document '{name}' has a foreign open transaction",
                              [{"document": name}])
    return planned


class _DryRun(Exception):
    """Raised at the end of a dry run so that the transaction is rolled back."""


_EXPECT_KEYS = {"object", "volume_mm3", "size_mm", "solids", "relative_tolerance", "length_tolerance_mm"}


def _number(value):
    return type(value) in {int, float} and math.isfinite(value)


def _validate_expect(expect, steps):
    if expect is None:
        return []
    ids = {step["id"] for step in steps if step["operation"] != "delete_object"}
    if not isinstance(expect, list) or not 1 <= len(expect) <= 50:
        _invalid("expect takes 1..50 entries")
    for item in expect:
        if not isinstance(item, dict) or not set(item) <= _EXPECT_KEYS or "object" not in item:
            _invalid(f"An expect entry takes object and any of {sorted(_EXPECT_KEYS - {'object'})}")
        target = item["object"]
        if isinstance(target, dict):
            if set(target) != {"$ref"} or target["$ref"] not in ids:
                _invalid("expect.object {'$ref': id} must name a step of this batch")
        elif not isinstance(target, str) or not target.strip():
            _invalid("expect.object is an object Name or {'$ref': 'step_id'}")
        if not {"volume_mm3", "size_mm", "solids"} & set(item):
            _invalid("An expect entry needs volume_mm3, size_mm or solids")
        size = item.get("size_mm")
        if size is not None and not (isinstance(size, list) and len(size) == 3 and all(_number(v) for v in size)):
            _invalid("expect.size_mm is [x, y, z] in mm")
        if "volume_mm3" in item and not _number(item["volume_mm3"]):
            _invalid("expect.volume_mm3 must be a finite number")
        if "solids" in item and type(item["solids"]) is not int:
            _invalid("expect.solids must be an integer")
        for key in ("relative_tolerance", "length_tolerance_mm"):
            if key in item and not (_number(item[key]) and item[key] >= 0):
                _invalid(f"expect.{key} must be a number >= 0")
    return expect


def _measure(obj):
    """Volume, bounding box size and solid count of an object's shape, or None for objects without geometry."""
    shape = getattr(obj, "Shape", None)
    if shape is None or not hasattr(shape, "isNull") or shape.isNull() or not shape.BoundBox.isValid():
        return None
    box = exact_bounds(shape)
    return {"volume_mm3": round(float(shape.Volume) if shape.Solids else 0.0, 6),
            "size_mm": [round(box.XLength, 6), round(box.YLength, 6), round(box.ZLength, 6)], "solids": len(shape.Solids)}


def _check_expect(doc, expect, outputs):
    mismatches = []
    for item in expect:
        name = item["object"]
        if isinstance(name, dict):
            name = outputs[name["$ref"]]["name"]
        obj = doc.getObject(name)
        actual = _measure(obj) if obj is not None else None
        if actual is None:
            mismatches.append({"object": name, "problem": "no such object with geometry"})
            continue
        relative = item.get("relative_tolerance", 1e-3)
        length = item.get("length_tolerance_mm", 0.01)
        wrong = {}
        if "volume_mm3" in item and abs(actual["volume_mm3"] - item["volume_mm3"]) > max(1e-6, relative * abs(item["volume_mm3"])):
            wrong["volume_mm3"] = {"expected": item["volume_mm3"], "actual": actual["volume_mm3"]}
        if "size_mm" in item and any(abs(a - e) > length for a, e in zip(actual["size_mm"], item["size_mm"])):
            wrong["size_mm"] = {"expected": item["size_mm"], "actual": actual["size_mm"]}
        if "solids" in item and actual["solids"] != item["solids"]:
            wrong["solids"] = {"expected": item["solids"], "actual": actual["solids"]}
        if wrong:
            mismatches.append({"object": name, **wrong})
    if mismatches:
        text = "; ".join(f"{m['object']}: " + ", ".join(
            f"{k} expected {v['expected']} got {v['actual']}" if isinstance(v, dict) else str(v) for k, v in m.items() if k != "object")
            for m in mismatches)
        raise BridgeError("expectation_failed", f"The result is not the expected one: {text}",
                          [{"document": doc.Name}], {"mismatches": mismatches})


def run_batch(steps, atomic=True, preview=False, dry_run=False, expect=None):
    if type(preview) is not bool or type(dry_run) is not bool:
        _invalid("preview and dry_run must be boolean")
    if (dry_run or expect is not None) and (preview or not atomic):
        _invalid("dry_run and expect need atomic=true and preview=false")
    planned = _validate(steps, atomic)
    expect = _validate_expect(expect, steps)
    if preview:
        effects = []
        for step, module, function, arguments in planned:
            references = [{"document": step["doc_name"], "object": value}
                          for name, value in arguments.items() if name in REFERENCE_PARAMETERS and isinstance(value, str)]
            references += [{"document": step["doc_name"], "object": item} for name in REFERENCE_LISTS
                           for item in arguments.get(name) or [] if isinstance(item, str)]
            effects.append({"id": step["id"], "status": "planned", "operation": step["operation"],
                            "document": step["doc_name"], "references": references,
                            "effect": _EFFECTS.get(function, "create feature; source objects may be hidden")})
        return {"status": "preview", "atomic": atomic, "steps": effects,
                "warnings": ["No geometry executed; object existence, dependency and kernel failures may occur at execution."]}

    from freecad_ai_bridge.gui_executor import GuiExecutor

    executor = GuiExecutor()
    results = [{"id": step["id"], "status": "not_executed", "data": None, "error": None, "references": []} for step in steps]
    outputs = {}
    current = 0

    def execute_steps():
        nonlocal current
        for current, (step, module, function, arguments) in enumerate(planned):
            cancel.checkpoint()
            resolved = {name: _resolve_references(name, value, outputs) for name, value in arguments.items()}
            if isinstance(resolved.get("spec"), dict):  # BIM spec: resolve nested level/base references
                resolved["spec"] = json.loads(json.dumps(resolved["spec"]))
                for holder, key in _spec_references(resolved):
                    holder[key] = outputs[holder[key]["$ref"]]["name"]
            doc = FreeCAD.listDocuments()[step["doc_name"]]
            if function == "delete_object":
                obj = doc.getObject(resolved["obj_name"])
                if obj is not None and obj.InList:
                    raise BridgeError("dependency_conflict", "Batch deletion is limited to unreferenced leaf objects",
                                      [{"document": doc.Name, "object": obj.Name}])
            source = resolved.get("base_name") or resolved.get("obj_name")
            previous = doc.getObject(source) if isinstance(source, str) else None
            before = _measure(previous) if previous is not None else None
            data = executor._execute_function(module, function, json.dumps(resolved, allow_nan=False))
            outputs[step["id"]] = data
            name = data.get("name", data.get("deleted"))
            references = [{"document": step["doc_name"], "object": name}] if name else []
            results[current].update(status="succeeded", data=data, references=references)
            obj = doc.getObject(name) if name else None
            measure = _measure(obj) if obj is not None else None
            if measure:
                results[current]["measure"] = measure
                # change against what the step worked on: the feature below it, else the object named as input
                base = getattr(obj, "BaseFeature", None)
                earlier = _measure(base) if base is not None else before
                if earlier:
                    results[current]["delta_volume_mm3"] = round(measure["volume_mm3"] - earlier["volume_mm3"], 6)
        if expect:
            doc = FreeCAD.listDocuments()[steps[0]["doc_name"]]
            doc.recompute()
            _check_expect(doc, expect, outputs)
        if dry_run:
            raise _DryRun()

    try:
        if atomic:
            doc = FreeCAD.listDocuments()[steps[0]["doc_name"]]
            with document_transaction(doc, "MCP: atomic batch"):
                executor._transaction_owner = doc
                execute_steps()
        else:
            execute_steps()
    except _DryRun as done:
        if getattr(done, "bridge_state", None) != "rolled_back":
            raise BridgeError("operation_failed", f"Dry run could not be rolled back: {getattr(done, 'rollback_error', '')}; "
                              "inspect the document", [{"document": steps[0]["doc_name"]}]) from done
        for result in results:
            result.update(status="dry_run", references=[])
        return {"status": "dry_run", "atomic": True, "steps": results,
                "warnings": ["Dry run: everything was executed and rolled back; the document is unchanged."]}
    except Exception as error:
        failure = error_response(error)["error_details"]
        results[current].update(status="failed", error=failure, data=None, references=failure["references"])
        if atomic:
            for result in results:
                if result["status"] == "succeeded":
                    result.update(status="rolled_back" if failure["state"] == "rolled_back" else "unknown", data=None, references=[])
                    result.pop("measure", None)
                    result.pop("delta_volume_mm3", None)
        return {"status": "rolled_back" if atomic and failure["state"] == "rolled_back" else
                "partial" if not atomic and outputs else "error", "atomic": atomic, "steps": results,
                "error": failure, "warnings": []}
    finally:
        executor._transaction_owner = None
    return {"status": "succeeded", "atomic": atomic, "steps": results, "warnings": []}
