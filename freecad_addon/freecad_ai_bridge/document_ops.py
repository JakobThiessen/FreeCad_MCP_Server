"""Explicit document editing operations; executed on the GUI thread."""

import math
import re
from pathlib import Path

import FreeCAD
import FreeCADGui

from freecad_ai_bridge import cancel
from freecad_ai_bridge.contracts import BridgeError, exact_bounds


def _document(doc_name):
    if not isinstance(doc_name, str) or not doc_name.strip():
        raise BridgeError("invalid_arguments", "An explicit document Name is required")
    document = FreeCAD.listDocuments().get(doc_name)
    if document is None:
        raise BridgeError("document_not_found", f"Document '{doc_name}' is not open", [{"document": doc_name}])
    return document


def _object(doc_name, obj_name):
    document = _document(doc_name)
    if not isinstance(obj_name, str) or not obj_name.strip():
        raise BridgeError("invalid_arguments", "An explicit object Name is required")
    obj = document.getObject(obj_name)
    if obj is None:
        raise BridgeError("object_not_found", f"Object '{obj_name}' is not in '{doc_name}'",
                          [{"document": doc_name, "object": obj_name}])
    return obj


def _reference(obj):
    return {"document": obj.Document.Name, "object": obj.Name}


def _validate_document(document):
    invalid = [obj for obj in document.Objects if "Invalid" in obj.State]
    if invalid:
        raise BridgeError("recompute_failed", "Invalid objects after recompute: " +
                          "; ".join(f"{obj.Name}: {obj.getStatusString()}" for obj in invalid),
                          [_reference(obj) for obj in invalid])


def inspect_document(doc_name: str) -> dict:
    document = _document(doc_name)
    return {"reference": {"document": doc_name}, "label": document.Label,
            "file_name": document.FileName,
            "modified": bool(FreeCADGui.getDocument(doc_name).Modified),
            "active": FreeCAD.ActiveDocument is document,
            "pending_transaction": bool(document.HasPendingTransaction),
            "objects": [{"reference": _reference(obj), "type": obj.TypeId, "label": obj.Label,
                         "state": list(obj.State),
                         "members": [_reference(member) for member in obj.Group] if "Group" in obj.PropertiesList else None,
                         "tip": _reference(obj.Tip) if "Tip" in obj.PropertiesList and obj.Tip else None}
                        for obj in document.Objects]}


def activate_document(doc_name: str) -> dict:
    _document(doc_name)
    FreeCAD.setActiveDocument(doc_name)
    return {"reference": {"document": doc_name}, "active": True}


def recompute_document(doc_name: str) -> dict:
    document = _document(doc_name)
    from freecad_ai_bridge.assembly_ops import _migrate_joint_viewproviders

    _migrate_joint_viewproviders(document)
    document.recompute()
    _validate_document(document)
    return {"reference": {"document": doc_name}, "recomputed": True}


def save_document_safe(doc_name: str, path: str = None, overwrite: bool = False) -> dict:
    document = _document(doc_name)
    if type(overwrite) is not bool:
        raise BridgeError("invalid_arguments", "overwrite must be boolean")
    target = Path(path or document.FileName)
    if not (path or document.FileName) or not target.is_absolute() or target.suffix.lower() != ".fcstd":
        raise BridgeError("invalid_arguments", "An absolute .FCStd path is required")
    target = target.resolve()
    if target.exists() and not target.is_file():
        raise BridgeError("invalid_arguments", "Destination must be a regular file, not a directory")
    if target.exists() and not overwrite:
        raise BridgeError("file_exists", "Existing destination requires overwrite=true")
    if not target.parent.is_dir():
        raise BridgeError("invalid_arguments", "Destination directory does not exist")
    for other in FreeCAD.listDocuments().values():
        if other is not document and other.FileName and Path(other.FileName).resolve() == target:
            raise BridgeError("dependency_conflict", "Destination belongs to another open document")
    try:
        document.saveAs(str(target)) if path else document.save()
        if not target.is_file() or target.stat().st_size == 0:
            raise OSError("No complete output file was produced")
    except Exception as error:
        failure = BridgeError("file_write_failed", f"Save failed; inspect possible partial artifact at {target}: {error}",
                              [{"document": doc_name}])
        failure.bridge_state = "unknown"
        raise failure from error
    FreeCADGui.getDocument(doc_name).Modified = False
    return {"reference": {"document": doc_name}, "file_name": str(target), "bytes": target.stat().st_size}


def close_document_safe(doc_name: str, discard_changes: bool = False) -> dict:
    _document(doc_name)
    if type(discard_changes) is not bool:
        raise BridgeError("invalid_arguments", "discard_changes must be boolean")
    if FreeCADGui.getDocument(doc_name).Modified and not discard_changes:
        raise BridgeError("unsaved_changes", "Document has unsaved changes; save or explicitly discard")
    external = [source for obj in _document(doc_name).Objects for source in obj.InList
                if source.Document.Name != doc_name]
    if external:
        raise BridgeError("dependency_conflict", "Close dependent documents first", [_reference(obj) for obj in external])
    FreeCAD.closeDocument(doc_name)
    return {"closed": doc_name}


def create_container(doc_name: str, name: str, kind: str = "group") -> dict:
    types = {"group": "App::DocumentObjectGroup", "body": "PartDesign::Body"}
    if kind not in types or not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "Expected a name and kind group or body")
    obj = _document(doc_name).addObject(types[kind], name)
    return {"reference": _reference(obj), "name": obj.Name, "type": obj.TypeId}


def set_container_members(doc_name: str, obj_name: str, members: list) -> dict:
    container = _object(doc_name, obj_name)
    if container.TypeId not in {"App::DocumentObjectGroup", "PartDesign::Body"}:
        raise BridgeError("invalid_arguments", "Expected a group or Body")
    if not isinstance(members, list) or len(members) > 100 or any(not isinstance(name, str) for name in members) or len(set(members)) != len(members):
        raise BridgeError("invalid_arguments", "members must contain at most 100 unique object Names")
    objects = [_object(doc_name, name) for name in members]
    for obj in objects:
        if obj is container or container in obj.OutListRecursive:
            raise BridgeError("dependency_cycle", "Container membership would create a cycle", [_reference(obj)])
        if container.TypeId == "App::DocumentObjectGroup" and any(
                parent.TypeId == "App::DocumentObjectGroup" and parent is not container and obj in parent.Group for parent in obj.InList):
            raise BridgeError("dependency_conflict", "Remove member from its current Group first", [_reference(obj)])  # was operation_failed
        if container.TypeId == "PartDesign::Body":
            if not (obj.isDerivedFrom("PartDesign::Feature") or obj.isDerivedFrom("Sketcher::SketchObject")):
                raise BridgeError("invalid_arguments", "Body members must be PartDesign features or sketches")
            if any(parent.TypeId == "PartDesign::Body" and parent is not container for parent in obj.InList):
                raise BridgeError("dependency_conflict", "Remove member from its current Body first")
    if container.TypeId == "PartDesign::Body" and container.Tip and container.Tip not in objects:
        raise BridgeError("dependency_conflict", "Clear or change Tip before removing it")
    container.Group = objects
    return {"reference": _reference(container), "members": [_reference(obj) for obj in container.Group]}


def set_body_tip(doc_name: str, obj_name: str, tip_name: str = None) -> dict:
    body = _object(doc_name, obj_name)
    if body.TypeId != "PartDesign::Body":
        raise BridgeError("invalid_arguments", "Expected a PartDesign Body")
    tip = _object(doc_name, tip_name) if tip_name is not None else None
    if tip is not None and (tip not in body.Group or not tip.isDerivedFrom("PartDesign::Feature")):
        raise BridgeError("invalid_arguments", "Tip must be a PartDesign feature in this Body")
    body.Tip = tip
    return {"reference": _reference(body), "tip": _reference(tip) if tip else None}


_SCALARS = {"App::PropertyBool": bool, "App::PropertyInteger": int,
            "App::PropertyIntegerConstraint": int, "App::PropertyFloat": float,
            "App::PropertyFloatConstraint": float, "App::PropertyString": str,
            "App::PropertyEnumeration": str}
_QUANTITIES = {"App::PropertyQuantity", "App::PropertyLength", "App::PropertyDistance",
               "App::PropertyAngle", "App::PropertyArea", "App::PropertyVolume", "App::PropertySpeed",
               "App::PropertyAcceleration", "App::PropertyPressure", "App::PropertyForce"}
_LISTS = {"App::PropertyBoolList": "App::PropertyBool", "App::PropertyIntegerList": "App::PropertyInteger",
          "App::PropertyFloatList": "App::PropertyFloat", "App::PropertyStringList": "App::PropertyString",
          "App::PropertyVectorList": "App::PropertyVector", "App::PropertyPlacementList": "App::PropertyPlacement",
          "App::PropertyLinkList": "App::PropertyLink", "App::PropertyLinkSubList": "App::PropertyLinkSub"}
_SUPPORTED = set(_SCALARS) | _QUANTITIES | set(_LISTS) | {"App::PropertyVector", "App::PropertyPlacement",
                                                       "App::PropertyLink", "App::PropertyLinkSub"}
_MANAGED = {"Group", "Tip", "Origin", "ExpressionEngine", "Label", "LinkedObject"}


def _property(obj, name):
    if name not in obj.PropertiesList:
        raise BridgeError("property_not_found", f"Property '{name}' does not exist", [_reference(obj)])
    return obj.getTypeIdOfProperty(name)


def _writable(obj, name):
    kind = _property(obj, name)
    status = obj.getPropertyStatus(name)
    writable = not ("ReadOnly" in status or "Immutable" in status or "ReadOnly" in obj.getEditorMode(name))
    return kind in _SUPPORTED and writable and name not in _MANAGED


def _unit(value):
    return "*".join(base if exponent == 1 else f"{base}^{exponent}"
                    for base, exponent in zip(("mm", "kg", "s", "A", "K", "mol", "cd", "deg"), value.Unit.Signature)
                    if exponent)


def _encode(kind, value):
    if kind in _LISTS:
        return [_encode(_LISTS[kind], item) for item in value]
    if kind in _QUANTITIES:
        return {"value": value.Value, "unit": _unit(value)}
    if kind == "App::PropertyVector":
        return [value.x, value.y, value.z]
    if kind == "App::PropertyPlacement":
        return {"position": _encode("App::PropertyVector", value.Base), "quaternion": list(value.Rotation.Q)}
    if kind == "App::PropertyLink":
        return _reference(value) if value else None
    if kind == "App::PropertyLinkSub":
        return {"reference": _reference(value[0]), "subelements": list(value[1])} if value and value[0] else None
    return value


def get_properties(doc_name: str, obj_name: str, properties: list = None) -> dict:
    obj = _object(doc_name, obj_name)
    names = properties if properties is not None else obj.PropertiesList
    if not isinstance(names, list) or len(names) > 256:
        raise BridgeError("invalid_arguments", "Select at most 256 property Names")
    result = []
    for name in names:
        kind = _property(obj, name)
        supported = kind in _SUPPORTED
        value = getattr(obj, name) if supported else None
        result.append({"name": name, "type": kind, "supported": supported,
                       "writable": _writable(obj, name), "status": list(obj.getPropertyStatus(name)),
                       "unit": _unit(value) if kind in _QUANTITIES else None,
                       "choices": list(obj.getEnumerationsOfProperty(name)) if kind == "App::PropertyEnumeration" else [],
                       "value": _encode(kind, value) if supported else None})
    return {"reference": _reference(obj), "properties": result}


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise BridgeError("invalid_arguments", "Expected a finite JSON number, not a string or boolean")
    return value


def _vector(value, size=3):
    if not isinstance(value, list) or len(value) != size:
        raise BridgeError("invalid_arguments", f"Expected {size} coordinates")
    return [_number(component) for component in value]


def _position(value):
    """XYZ in mm; 12b-5: |coordinate| <= 1e9 mm (1000 km) like the geometry filters."""
    vector = _vector(value)
    if any(abs(component) > 1e9 for component in vector):
        raise BridgeError("invalid_arguments", "Coordinates must satisfy |value| <= 1e9 mm")
    return vector


def _link(owner, value):
    if not isinstance(value, dict) or set(value) != {"document", "object"}:
        raise BridgeError("invalid_arguments", "Link requires document and object Names")
    target = _object(value["document"], value["object"])
    if target.Document is not owner.Document:
        raise BridgeError("invalid_reference", "Property links must be in the same document; use create_link for external links")
    if target is owner or owner in target.OutListRecursive:
        raise BridgeError("dependency_cycle", "Link would create a dependency cycle", [_reference(target)])
    return target


def _decode(obj, name, kind, value):
    if kind in _LISTS:
        if not isinstance(value, list) or len(value) > 256:
            raise BridgeError("invalid_arguments", "Property list is limited to 256 entries")
        return [_decode(obj, name, _LISTS[kind], item) for item in value]
    if kind in _SCALARS:
        expected = _SCALARS[kind]
        if expected is float:
            return _number(value)
        if type(value) is not expected:
            raise BridgeError("invalid_arguments", f"Wrong value type for {kind}")
        if kind == "App::PropertyEnumeration" and value not in obj.getEnumerationsOfProperty(name):
            raise BridgeError("invalid_enum", "Value is not an available enumeration choice")
        return value
    if kind in _QUANTITIES:
        if not isinstance(value, dict) or set(value) != {"value", "unit"} or not isinstance(value["unit"], str):
            raise BridgeError("invalid_arguments", "Quantity requires numeric value and unit string")
        try:
            quantity = FreeCAD.Units.Quantity(f"{_number(value['value'])} {value['unit']}")
        except Exception as error:
            raise BridgeError("invalid_unit", "Invalid native quantity/unit") from error
        if quantity.Unit != getattr(obj, name).Unit:
            raise BridgeError("invalid_unit", "Quantity dimension does not match property")
        return quantity
    if kind == "App::PropertyVector":
        return FreeCAD.Vector(*_position(value))
    if kind == "App::PropertyPlacement":
        if not isinstance(value, dict) or set(value) != {"position", "quaternion"}:
            raise BridgeError("invalid_arguments", "Placement requires position (mm) and quaternion [x,y,z,w] in parent coordinates")
        quaternion = _vector(value["quaternion"], 4)
        if abs(sum(component ** 2 for component in quaternion) - 1) > 1e-6:
            raise BridgeError("invalid_arguments", "Quaternion must have unit norm")
        return FreeCAD.Placement(FreeCAD.Vector(*_position(value["position"])), FreeCAD.Rotation(*quaternion))
    if kind == "App::PropertyLink":
        return _link(obj, value) if value is not None else None
    if kind == "App::PropertyLinkSub":
        if value is None:
            return None
        if not isinstance(value, dict) or set(value) != {"reference", "subelements"}:
            raise BridgeError("invalid_arguments", "LinkSub requires reference and subelements")
        target = _link(obj, value["reference"])
        elements = value["subelements"]
        if not isinstance(elements, list) or not elements or len(elements) > 256:
            raise BridgeError("invalid_reference", "Select 1..256 subelements")
        for element in elements:
            if not isinstance(element, str) or not hasattr(target, "Shape"):
                raise BridgeError("invalid_reference", "Expected a shape subelement Name")
            try:
                shape = target.Shape.getElement(element)
                if shape.isNull():
                    raise ValueError("Null subelement")
            except Exception as error:
                raise BridgeError("invalid_reference", f"Invalid subelement '{element}'") from error
        return (target, elements)
    raise BridgeError("unsupported_property", f"Unsupported property type {kind}")


def _decode_values(obj, values):
    """Validate and decode one property/value map without changing the object."""
    if not isinstance(values, dict) or not 1 <= len(values) <= 100:
        raise BridgeError("invalid_arguments", "values must contain 1..100 property/value pairs")
    decoded = {}
    for name, value in values.items():
        kind = _property(obj, name)
        if not _writable(obj, name):
            raise BridgeError("property_read_only", f"Property '{name}' is read-only, managed or unsupported", [_reference(obj)])
        if any(path == name or path.startswith(name + ".") for path, expression in obj.ExpressionEngine):
            raise BridgeError("expression_driven", f"Remove expression on '{name}' before assigning a value")
        decoded[name] = _decode(obj, name, kind, value)
    return decoded


def _assign_values(obj, decoded):
    for name, value in decoded.items():
        setattr(obj, name, value)
        if _property(obj, name) in _SCALARS and getattr(obj, name) != value:
            raise BridgeError("invalid_arguments", f"Native property constraints rejected the requested value for '{name}'")


def set_properties(doc_name: str, obj_name: str, values: dict) -> dict:
    obj = _object(doc_name, obj_name)
    decoded = _decode_values(obj, values)
    _assign_values(obj, decoded)
    obj.Document.recompute()
    _validate_document(obj.Document)
    return get_properties(doc_name, obj_name, list(values))


def set_properties_bulk(doc_name: str, items: list) -> dict:
    """Set typed properties on several objects of one document in one atomic, undoable step.

    items: 1..100 entries {obj_name, values} with unique obj_name and at most 500 values in total; every entry is validated
    like set_properties before anything is assigned; any failure leaves all objects unchanged.
    """
    document = _document(doc_name)
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise BridgeError("invalid_arguments", "items must contain 1..100 entries")
    prepared, seen, total = [], set(), 0
    for item in items:
        if not isinstance(item, dict) or set(item) != {"obj_name", "values"}:
            raise BridgeError("invalid_arguments", "Each item needs exactly obj_name and values")
        name = item["obj_name"]
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise BridgeError("invalid_arguments", "obj_name must be a nonempty Name, unique within the request")
        seen.add(name)
        obj = _object(doc_name, name)
        decoded = _decode_values(obj, item["values"])
        total += len(decoded)
        if total > 500:
            raise BridgeError("invalid_arguments", "At most 500 values per call")
        prepared.append((obj, decoded))
    for obj, decoded in prepared:
        _assign_values(obj, decoded)
    document.recompute()
    _validate_document(document)
    objects = [get_properties(doc_name, obj.Name, list(decoded)) for obj, decoded in prepared]
    return {"reference": {"document": document.Name}, "objects": objects,
            "references": [_reference(obj) for obj, _ in prepared]}


_ADDABLE_PROPERTY_TYPES = {
    "string": "App::PropertyString",
    "bool": "App::PropertyBool",
    "integer": "App::PropertyInteger",
    "float": "App::PropertyFloat",
    "enumeration": "App::PropertyEnumeration",
}
_PROPERTY_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_PROP_DYNAMIC = 21  # FreeCAD PropertyStatus::PropDynamic, reported as an integer by getPropertyStatus
PRESETS = {
    "procurement": {
        "group": "Procurement",
        "properties": [
            {"name": "PartNumber", "type": "string", "doc": "Part number / article number"},
            {"name": "Manufacturer", "type": "string", "doc": "Manufacturer"},
            {"name": "Description", "type": "string", "doc": "Short description"},
            {"name": "Material", "type": "string", "doc": "Material designation"},
            {"name": "Supplier", "type": "string", "doc": "Supplier"},
            {"name": "SupplierURL", "type": "string", "doc": "Supplier product page"},
            {"name": "UnitCost", "type": "float", "doc": "Cost per unit in Currency (no unit conversion)"},
            {"name": "Currency", "type": "string", "doc": "Currency code, e.g. EUR"},
            {"name": "DatasheetURL", "type": "string", "doc": "Datasheet link"},
            {"name": "ProcurementStatus", "type": "enumeration", "doc": "Procurement status",
             "choices": ["Draft", "Proposed", "Approved", "Ordered", "Received"]},
        ],
    },
}

STUDY_MAX_RUNS = 200
STUDY_MAX_PARAMETERS = 8
STUDY_MAX_OUTPUTS = 24
STUDY_METRICS = ("volume_mm3", "area_mm2", "bbox_x_mm", "bbox_y_mm", "bbox_z_mm",
                 "center_of_mass_x_mm", "center_of_mass_y_mm", "center_of_mass_z_mm", "mass_kg", "interference_volume_mm3")
_STUDY_METRIC_ARGUMENTS = {"mass_kg": "density_kg_m3", "interference_volume_mm3": "other_object"}


def _study_parameters(document, parameters, mode):
    if not isinstance(parameters, list) or not 1 <= len(parameters) <= STUDY_MAX_PARAMETERS:
        raise BridgeError("invalid_arguments", f"parameters must contain 1..{STUDY_MAX_PARAMETERS} entries")
    prepared, labels = [], set()
    for entry in parameters:
        if not isinstance(entry, dict) or not {"object", "values"} <= set(entry) or set(entry) - {"object", "property", "cell", "alias", "values", "label"}:
            raise BridgeError("invalid_arguments", "Each parameter needs object, values and property (or cell/alias for a Spreadsheet)")
        obj = _object(document.Name, entry["object"])
        values = entry["values"]
        if not isinstance(values, list) or not 1 <= len(values) <= STUDY_MAX_RUNS or any(
                isinstance(value, bool) or not (isinstance(value, (int, float, str))) or (isinstance(value, float) and not math.isfinite(value))
                or (isinstance(value, str) and not 1 <= len(value) <= 64) for value in values):
            raise BridgeError("invalid_arguments", f"values must be 1..{STUDY_MAX_RUNS} finite numbers or strings (e.g. '20 mm')")
        if obj.TypeId == "Spreadsheet::Sheet":
            if ("cell" in entry) == ("alias" in entry) or "property" in entry:
                raise BridgeError("invalid_arguments", "A Spreadsheet parameter needs exactly one of cell or alias")
            cell = _cell(entry["cell"]) if "cell" in entry else obj.getCellFromAlias(str(entry["alias"]))
            if not cell:
                raise BridgeError("invalid_alias", f"Alias '{entry['alias']}' does not exist in '{obj.Name}'", [_reference(obj)])
            target, default = ("cell", cell), f"{obj.Name}.{entry.get('alias', cell)}"
        else:
            if "property" not in entry or "cell" in entry or "alias" in entry or not isinstance(entry["property"], str):
                raise BridgeError("invalid_arguments", "A non-Spreadsheet parameter needs property")
            if entry["property"] not in obj.PropertiesList:
                raise BridgeError("property_not_found", f"'{obj.Name}' has no property '{entry['property']}'", [_reference(obj)])
            target, default = ("property", entry["property"]), f"{obj.Name}.{entry['property']}"
        label = entry.get("label", default)
        if not isinstance(label, str) or not label.strip() or len(label) > 96 or label in labels:
            raise BridgeError("invalid_arguments", "Parameter labels must be unique non-empty strings")
        labels.add(label)
        prepared.append({"object": obj, "target": target, "values": list(values), "label": label})
    lengths = {len(item["values"]) for item in prepared}
    if mode == "zip" and len(lengths) != 1:
        raise BridgeError("invalid_arguments", "mode 'zip' needs equally long values lists")
    return prepared


def _study_outputs(document, outputs):
    if not isinstance(outputs, list) or not 1 <= len(outputs) <= STUDY_MAX_OUTPUTS:
        raise BridgeError("invalid_arguments", f"outputs must contain 1..{STUDY_MAX_OUTPUTS} entries")
    prepared, labels = [], set()
    for entry in outputs:
        if not isinstance(entry, dict) or "object" not in entry \
                or set(entry) - {"object", "metric", "property", "label", "density_kg_m3", "other_object"} \
                or ("metric" in entry) == ("property" in entry):
            raise BridgeError("invalid_arguments", "Each output needs object and exactly one of metric or property")
        obj = _object(document.Name, entry["object"])
        if "metric" in entry:
            if entry["metric"] not in STUDY_METRICS:
                raise BridgeError("invalid_arguments", f"metric must be one of {STUDY_METRICS}")
            if getattr(obj, "Shape", None) is None:
                raise BridgeError("unsupported_geometry", f"'{obj.Name}' has no shape", [_reference(obj)])
            kind, name = "metric", entry["metric"]
            required = _STUDY_METRIC_ARGUMENTS.get(name)
            if {key for key in ("density_kg_m3", "other_object") if key in entry} != ({required} if required else set()):
                raise BridgeError("invalid_arguments", "mass_kg needs density_kg_m3, interference_volume_mm3 needs other_object; "
                                  "other metrics take neither")
        else:
            if {"density_kg_m3", "other_object"} & set(entry):
                raise BridgeError("invalid_arguments", "density_kg_m3 and other_object belong to metrics, not to a property")
            if not isinstance(entry["property"], str) or entry["property"] not in obj.PropertiesList:
                raise BridgeError("property_not_found", f"'{obj.Name}' has no property '{entry['property']}'", [_reference(obj)])
            kind, name = "property", entry["property"]
        density, other = None, None
        if "density_kg_m3" in entry:
            density = _number(entry["density_kg_m3"])
            if not 0 < density <= 30000:
                raise BridgeError("invalid_arguments", "density_kg_m3 must be within (0, 30000]")
        if "other_object" in entry:
            other = _object(document.Name, entry["other_object"])
            if other is obj or getattr(other, "Shape", None) is None:
                raise BridgeError("unsupported_geometry", "other_object must be a second object with a shape", [_reference(other)])
        label = entry.get("label", f"{obj.Name}.{name}" + (f".{other.Name}" if other is not None else ""))
        if not isinstance(label, str) or not label.strip() or len(label) > 96 or label in labels:
            raise BridgeError("invalid_arguments", "Output labels must be unique non-empty strings")
        labels.add(label)
        prepared.append({"object": obj, "kind": kind, "name": name, "label": label, "density": density, "other": other})
    return prepared


def _study_read(output):
    obj = output["object"]
    if output["kind"] == "property":
        value = getattr(obj, output["name"])
        value = getattr(value, "Value", value)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise BridgeError("unsupported_property", f"Property '{output['name']}' of '{obj.Name}' is not numeric", [_reference(obj)])
        return float(value)
    metric = output["name"]
    if metric == "interference_volume_mm3":
        from freecad_ai_bridge.geometry_ops import _shape

        shapes = [_shape(item.Document.Name, item.Name)[2] for item in (obj, output["other"])]
        for item, solid in zip((obj, output["other"]), shapes):
            if not solid.Solids:
                raise BridgeError("unsupported_geometry", f"'{item.Name}' has no solids", [_reference(item)])
        common = shapes[0].common(shapes[1])
        return 0.0 if common.isNull() else float(common.Volume)
    shape = obj.Shape
    if shape.isNull():
        raise BridgeError("unsupported_geometry", f"'{obj.Name}' has an empty shape", [_reference(obj)])
    if metric == "area_mm2":
        return float(shape.Area)
    if metric.startswith("bbox_"):
        box = exact_bounds(shape)
        return float({"x": box.XLength, "y": box.YLength, "z": box.ZLength}[metric[5]])
    if not shape.Solids:
        raise BridgeError("unsupported_geometry", f"'{obj.Name}' has no solids for {metric}", [_reference(obj)])
    if metric == "volume_mm3":
        return float(sum(solid.Volume for solid in shape.Solids))
    if metric == "mass_kg":
        return float(sum(solid.Volume for solid in shape.Solids)) * output["density"] * 1e-9
    from freecad_ai_bridge.geometry_ops import _solid_inertia

    center, _ = _solid_inertia(shape.Solids)
    return float({"x": center.x, "y": center.y, "z": center.z}[metric[15]])


def _study_value(obj, name, value):
    """Quantity properties accept a plain number (in the property's current unit) or a string with unit ('20 mm')."""
    if obj.getTypeIdOfProperty(name) not in _QUANTITIES:
        return value
    unit = _unit(getattr(obj, name))
    if isinstance(value, str):
        try:
            quantity = FreeCAD.Units.Quantity(value)
            number = quantity.getValueAs(unit)
        except Exception as error:
            raise BridgeError("invalid_unit", f"Cannot read '{value}' as a quantity in {unit}", [_reference(obj)]) from error
        value = float(number)
    return {"value": float(value), "unit": unit}


def _study_assign(document, parameters, values):
    for item, value in zip(parameters, values):
        kind, name = item["target"]
        obj = item["object"]
        if kind == "cell":
            obj.set(name, str(value))
        else:
            _assign_values(obj, _decode_values(obj, {name: _study_value(obj, name, value)}))
    document.recompute()
    _validate_document(document)


def run_parameter_study(doc_name: str, parameters: list, outputs: list, mode: str = "grid", max_runs: int = 100,
                        apply_run: int = None) -> dict:
    """Evaluate output quantities for sets of parameter values; the document is restored afterwards.

    parameters: Spreadsheet cell/alias or object property with a values list; mode grid = all combinations, zip = element-wise.
    Every run assigns, recomputes and validates; failed runs are reported, not fatal. The whole study runs in a transaction that
    is rolled back (baseline restored). apply_run keeps the values of one run (own undoable step).
    """
    document = _document(doc_name)
    if mode not in ("grid", "zip"):
        raise BridgeError("invalid_arguments", "mode must be 'grid' or 'zip'")
    if isinstance(max_runs, bool) or not isinstance(max_runs, int) or not 1 <= max_runs <= STUDY_MAX_RUNS:
        raise BridgeError("invalid_arguments", f"max_runs must be an integer within 1..{STUDY_MAX_RUNS}")
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller", [{"document": document.Name}])
    parameters = _study_parameters(document, parameters, mode)
    outputs = _study_outputs(document, outputs)
    import itertools

    combos = list(itertools.product(*[item["values"] for item in parameters])) if mode == "grid" \
        else list(zip(*[item["values"] for item in parameters]))
    if len(combos) > max_runs:
        raise BridgeError("limit_exceeded", f"{len(combos)} runs exceed max_runs={max_runs}")
    if apply_run is not None and (isinstance(apply_run, bool) or not isinstance(apply_run, int) or not 0 <= apply_run < len(combos)):
        raise BridgeError("invalid_arguments", f"apply_run must be an index within 0..{len(combos) - 1}")

    def evaluate():
        result = {}
        for output in outputs:
            try:
                result[output["label"]] = _study_read(output)
            except BridgeError as error:
                result[output["label"]] = {"error": error.code, "message": str(error)}
        return result

    document.recompute()
    baseline = evaluate()
    runs = []
    document.UndoMode = 1
    document.openTransaction("MCP: parameter_study")
    try:
        for index, combo in enumerate(combos):
            cancel.checkpoint(done=index)  # the enclosing finally rolls the study back
            entry = {"index": index, "values": {item["label"]: value for item, value in zip(parameters, combo)}}
            try:
                _study_assign(document, parameters, combo)
                entry["results"], entry["error"] = evaluate(), None
            except BridgeError as error:
                entry["results"], entry["error"] = None, {"code": error.code, "message": str(error)}
            except Exception as error:  # FreeCAD raises plain exceptions for rejected values/expressions
                entry["results"], entry["error"] = None, {"code": "assignment_failed", "message": str(error)}
            runs.append(entry)
    finally:
        document.abortTransaction()
        document.recompute()
    restored = evaluate() == baseline
    applied = None
    if apply_run is not None:
        if runs[apply_run]["error"] is not None:
            raise BridgeError("invalid_arguments", f"Run {apply_run} failed and cannot be applied: {runs[apply_run]['error']['message']}")
        from freecad_ai_bridge.transactions import document_transaction

        with document_transaction(document, "MCP: parameter_study apply"):
            _study_assign(document, parameters, combos[apply_run])
        applied = apply_run
    warnings = [] if restored else ["The baseline results differ after the rollback; check the document before continuing."]
    if any(run["error"] for run in runs):
        warnings.append(f"{sum(1 for run in runs if run['error'])} of {len(runs)} runs failed; see run.error.")
    return {"reference": {"document": document.Name}, "mode": mode, "runs_total": len(runs),
            "parameters": [{"label": item["label"], "object": item["object"].Name, "target": item["target"][1],
                            "values": item["values"]} for item in parameters],
            "outputs": [output["label"] for output in outputs], "baseline": baseline, "runs": runs,
            "restored": restored, "applied": applied, "warnings": warnings}



def _property_definition(obj, entry, names, default_group):
    """Validate one property definition; returns (name, TypeId, group, doc, choices)."""
    if not isinstance(entry, dict):
        raise BridgeError("invalid_arguments", "Each property definition must be an object")
    if set(entry) - {"name", "type", "group", "doc", "choices"}:
        raise BridgeError("invalid_arguments", "Unsupported property definition field")
    name = entry.get("name")
    kind = entry.get("type")
    group = entry.get("group", default_group)
    doc = entry.get("doc", "")
    choices = entry.get("choices")
    if not isinstance(name, str) or not _PROPERTY_NAME.fullmatch(name):
        raise BridgeError("invalid_arguments", "Property name must match [A-Za-z_][A-Za-z0-9_]*")
    if name in _MANAGED:
        raise BridgeError("invalid_arguments", f"Property '{name}' is managed and cannot be added", [_reference(obj)])
    if name in obj.PropertiesList:
        raise BridgeError("property_exists", f"Property '{name}' already exists", [_reference(obj)])
    if name in names:
        raise BridgeError("invalid_arguments", f"Duplicate property name '{name}' in request")
    if kind not in _ADDABLE_PROPERTY_TYPES:
        raise BridgeError("invalid_arguments", "type must be one of: string, bool, integer, float, enumeration")
    if not isinstance(group, str) or not group.strip() or len(group) > 128:
        raise BridgeError("invalid_arguments", "group must be a nonempty string up to 128 characters")
    if not isinstance(doc, str) or len(doc) > 1024:
        raise BridgeError("invalid_arguments", "doc must be a string up to 1024 characters")
    if kind == "enumeration":
        if (not isinstance(choices, list) or not 1 <= len(choices) <= 64 or
                any(not isinstance(choice, str) or not choice or len(choice) > 256 for choice in choices) or
                len(set(choices)) != len(choices)):
            raise BridgeError("invalid_arguments", "enumeration requires 1..64 unique nonempty choice strings")
    elif choices is not None:
        raise BridgeError("invalid_arguments", "choices are only valid for enumeration properties")
    return name, _ADDABLE_PROPERTY_TYPES[kind], group, doc, choices


def add_properties(doc_name: str, obj_name: str, properties: list = None, preset: str = None) -> dict:
    """Create typed dynamic properties (no values; use set_properties) and optionally a named preset.

    Based on the proposal in pull request 3 by calebcsimmons. properties: 1..32 definitions with name and type
    (string|bool|integer|float|enumeration), optional group (default Custom), doc, choices. preset
    "procurement" adds a standard procurement property set; preset names that already exist are skipped and reported.
    """
    obj = _object(doc_name, obj_name)
    if properties is None and preset is None:
        raise BridgeError("invalid_arguments", "Give properties and/or a preset")
    if properties is not None and (not isinstance(properties, list) or not 1 <= len(properties) <= 32):
        raise BridgeError("invalid_arguments", "properties must contain 1..32 property definitions")
    if preset is not None and preset not in PRESETS:
        raise BridgeError("invalid_arguments", f"preset must be one of: {', '.join(sorted(PRESETS))}")
    names, prepared, skipped = [], [], []
    for entry in properties or []:
        definition = _property_definition(obj, entry, names, "Custom")
        names.append(definition[0])
        prepared.append(definition)
    if preset is not None:
        spec = PRESETS[preset]
        for entry in spec["properties"]:
            if entry["name"] in obj.PropertiesList or entry["name"] in names:
                skipped.append(entry["name"])
                continue
            definition = _property_definition(obj, {**entry, "group": spec["group"]}, names, spec["group"])
            names.append(definition[0])
            prepared.append(definition)
    if len(prepared) > 64:
        raise BridgeError("invalid_arguments", "At most 64 properties per call")
    created = []
    try:
        for name, typeid, group, doc, choices in prepared:
            obj.addProperty(typeid, name, group, doc)
            created.append(name)
            if choices is not None:
                setattr(obj, name, list(choices))
        obj.Document.recompute()
        _validate_document(obj.Document)
    except Exception as error:
        for name in created:
            if name in obj.PropertiesList:
                try:
                    obj.removeProperty(name)
                except Exception:
                    pass
        if isinstance(error, BridgeError):
            raise
        raise BridgeError("operation_failed", f"Failed to add properties: {error}", [_reference(obj)]) from error
    result = get_properties(doc_name, obj_name, created)
    result["skipped"] = skipped
    if skipped:
        result["warnings"] = [f"Preset properties already present and left unchanged: {', '.join(skipped)}"]
    return result


def remove_properties(doc_name: str, obj_name: str, names: list) -> dict:
    """Remove dynamic properties of the addable types (string, bool, integer, float, enumeration).

    Built-in, managed, read-only, expression-bound and other dynamic types (e.g. links) are rejected; removal is
    all-or-nothing and Undo restores the properties with their values. Dynamic properties that a workbench created with
    one of these five types cannot be told apart from user-created ones and are removable.
    """
    obj = _object(doc_name, obj_name)
    if (not isinstance(names, list) or not 1 <= len(names) <= 32 or
            any(not isinstance(name, str) or not name for name in names) or len(set(names)) != len(names)):
        raise BridgeError("invalid_arguments", "names must contain 1..32 unique property Names")
    addable = set(_ADDABLE_PROPERTY_TYPES.values())
    for name in names:
        kind = _property(obj, name)
        status = obj.getPropertyStatus(name)
        if name in _MANAGED or _PROP_DYNAMIC not in status:
            raise BridgeError("property_not_removable", f"Property '{name}' is built in or managed", [_reference(obj)])
        if kind not in addable or "ReadOnly" in status or "Immutable" in status:
            raise BridgeError("property_not_removable",
                              f"Property '{name}' ({kind}) is not a removable custom property", [_reference(obj)])
        if any(path == name or path.startswith(name + ".") for path, _expression in obj.ExpressionEngine):
            raise BridgeError("expression_driven", f"Remove the expression on '{name}' first", [_reference(obj)])
    for name in names:
        obj.removeProperty(name)
    obj.Document.recompute()
    _validate_document(obj.Document)
    return {"reference": _reference(obj), "removed": list(names)}


def _expression(expression):
    if not isinstance(expression, str) or not expression.strip() or len(expression) > 4096:
        raise BridgeError("invalid_expression", "Expected 1..4096 characters of arithmetic expression")
    if not re.fullmatch(r"[A-Za-z0-9_.$+*/^()\s-]+", expression) or re.search(r"[A-Za-z_]\w*\s*\(", expression):
        raise BridgeError("invalid_expression", "Only arithmetic, units and same-document cell/object references; no function calls")
    return expression


def get_expressions(doc_name: str, obj_name: str) -> dict:
    obj = _object(doc_name, obj_name)
    return {"reference": _reference(obj), "expressions": [{"property": path, "expression": expression}
                                                         for path, expression in obj.ExpressionEngine]}


def set_expression(doc_name: str, obj_name: str, property_name: str, expression: str = None) -> dict:
    obj = _object(doc_name, obj_name)
    if not isinstance(property_name, str) or not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*|\[\d+\])*", property_name):
        raise BridgeError("invalid_arguments", "Invalid property path")
    root = re.split(r"[.\[]", property_name)[0]
    _property(obj, root)
    if root in _MANAGED or any(status in obj.getPropertyStatus(root) for status in ("ReadOnly", "Immutable")) or "ReadOnly" in obj.getEditorMode(root):
        raise BridgeError("property_read_only", "Expression target is read-only or managed", [_reference(obj)])
    if expression is not None:
        _expression(expression)
        if root == "AttachmentOffset" and getattr(obj, "MapMode", None) == "Deactivated":
            raise BridgeError("invalid_arguments", f"'{obj.Name}' is not attached (MapMode Deactivated), so AttachmentOffset has "
                              "no effect. Bind Placement.Base.x/y/z instead, or attach the object first", [_reference(obj)])
    expected_unit = _target_unit(obj, property_name)  # before the binding can change what the property holds
    try:
        if expression is not None:
            # Checked before the binding exists: a rolled-back binding would leave the property holding the wrong unit.
            _check_expression_result(obj, property_name, expression, expected_unit)
        obj.setExpression(property_name, expression)
        obj.Document.recompute()
        _validate_document(obj.Document)
    except Exception as error:
        raise BridgeError("invalid_expression", f"Expression failed: {error}", [_reference(obj)]) from error
    return get_expressions(doc_name, obj_name)


_NESTED_UNITS = {"Placement.Base.x": "Length", "Placement.Base.y": "Length", "Placement.Base.z": "Length",
                 "Placement.Rotation.Angle": "Angle"}


_TYPE_UNITS = {"App::PropertyLength": "mm", "App::PropertyDistance": "mm", "App::PropertyAngle": "deg", "App::PropertyArea": "mm^2",
               "App::PropertyVolume": "mm^3", "App::PropertySpeed": "mm/s", "App::PropertyAcceleration": "mm/s^2",
               "App::PropertyPressure": "MPa", "App::PropertyForce": "N"}


def _target_unit(obj, property_name):
    """Unit the target must carry (None = unknown, skip the unit check), read from the property type before any binding."""
    target = _NESTED_UNITS.get(property_name)
    if target is not None:
        return FreeCAD.Units.Quantity(1, "mm" if target == "Length" else "deg").Unit
    if not re.fullmatch(r"\w+", property_name):
        return None
    kind = obj.getTypeIdOfProperty(property_name)
    if kind in _TYPE_UNITS:
        return FreeCAD.Units.Quantity(1, _TYPE_UNITS[kind]).Unit
    if kind in {"App::PropertyFloat", "App::PropertyFloatConstraint", "App::PropertyInteger", "App::PropertyIntegerConstraint"}:
        return FreeCAD.Units.Quantity(1).Unit
    return None


def _check_expression_result(obj, property_name, expression, expected):
    """12b-5: a result must be finite and, if it carries a unit, match the unit of the target property."""
    result = obj.evalExpression(expression)
    value = float(getattr(result, "Value", result))
    if not math.isfinite(value):
        raise ValueError("Expression result is not finite")
    unit = getattr(result, "Unit", None)
    dimensionless = FreeCAD.Units.Quantity(1).Unit
    if unit is None or unit == dimensionless:
        return
    if expected is None:
        return
    if expected == dimensionless:
        raise ValueError("Expression result has a unit but the target property is dimensionless")
    if not (unit == expected):
        raise ValueError(f"Unit mismatch: result {result} does not fit {property_name}")


def create_spreadsheet(doc_name: str, name: str = "Parameters") -> dict:
    if not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "Expected nonempty sheet Name")
    sheet = _document(doc_name).addObject("Spreadsheet::Sheet", name)
    return {"reference": _reference(sheet), "name": sheet.Name}


def _sheet(doc_name, obj_name):
    sheet = _object(doc_name, obj_name)
    if sheet.TypeId != "Spreadsheet::Sheet":
        raise BridgeError("invalid_arguments", "Expected a Spreadsheet::Sheet")
    return sheet


def _cell(address):
    if not isinstance(address, str) or not re.fullmatch(r"[A-Z]{1,2}[1-9][0-9]{0,4}", address):
        raise BridgeError("invalid_arguments", "Cell must be A1..ZZ99999 (uppercase)")
    return address


def _range(cell_range):
    if not isinstance(cell_range, str):
        raise BridgeError("invalid_arguments", "Expected A1 or A1:B2 range")
    bounds = cell_range.split(":")
    if len(bounds) not in (1, 2):
        raise BridgeError("invalid_arguments", "Expected A1 or A1:B2 range")
    coords = []
    for address in bounds:
        _cell(address)
        letters, row = re.fullmatch(r"([A-Z]+)(\d+)", address).groups()
        column = 0
        for letter in letters:
            column = column * 26 + ord(letter) - 64
        coords.append((column, int(row)))
    left, top = coords[0]
    right, bottom = coords[-1]
    if right < left or bottom < top or (right - left + 1) * (bottom - top + 1) > 256:
        raise BridgeError("invalid_arguments", "Range must be ordered and contain at most 256 cells")
    cells = []
    for row in range(top, bottom + 1):
        for column in range(left, right + 1):
            prefix, suffix = divmod(column - 1, 26)
            letters = (chr(64 + prefix) if prefix else "") + chr(65 + suffix)
            cells.append(f"{letters}{row}")
    return cells


def read_spreadsheet(doc_name: str, obj_name: str, cell_range: str) -> dict:
    sheet = _sheet(doc_name, obj_name)
    nonempty = set(sheet.getNonEmptyCells())
    cells = []
    for address in _range(cell_range):
        value = sheet.get(address) if address in nonempty else None
        if hasattr(value, "Unit"):
            value = {"value": value.Value, "unit": _unit(value)}
        if value is not None and not isinstance(value, (str, int, float, bool, dict)):
            raise BridgeError("unsupported_property", "Cell value cannot be represented as a typed scalar")
        cells.append({"address": address, "content": sheet.getContents(address) if address in nonempty else "",
                      "alias": sheet.getAlias(address) or None, "value": value})
    return {"reference": _reference(sheet), "cells": cells}


def set_spreadsheet_cells(doc_name: str, obj_name: str, cells: dict) -> dict:
    sheet = _sheet(doc_name, obj_name)
    if not isinstance(cells, dict) or not 1 <= len(cells) <= 256:
        raise BridgeError("invalid_arguments", "Expected 1..256 cell/content pairs; null clears a cell")
    for address, content in cells.items():
        _cell(address)
        if content is not None:
            if not isinstance(content, str) or len(content) > 4096:
                raise BridgeError("invalid_arguments", "Cell content must be a string up to 4096 characters or null")
            stripped = content.lstrip()
            if stripped.startswith("="):
                _expression(stripped[1:])
    try:
        for address, content in cells.items():
            sheet.clear(address) if content is None else sheet.set(address, content)
            if content is not None and content.lstrip().startswith("=") and sheet.getContents(address).startswith("'"):
                raise ValueError(f"Formula in {address} has a syntax error (it would be stored as text)")
        sheet.Document.recompute()
        _validate_document(sheet.Document)
    except Exception as error:
        raise BridgeError("invalid_expression", f"Spreadsheet edit failed: {error}", [_reference(sheet)]) from error
    return {"reference": _reference(sheet), "cells": [read_spreadsheet(doc_name, obj_name, address)["cells"][0]
                                                     for address in cells]}


def set_spreadsheet_alias(doc_name: str, obj_name: str, cell: str, alias: str = None) -> dict:
    sheet = _sheet(doc_name, obj_name)
    _cell(cell)
    if alias is not None:
        if not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", alias) or re.fullmatch(r"[A-Za-z]{1,2}\d+", alias):
            raise BridgeError("invalid_alias", "Alias must be an identifier, not a cell address")
        existing = sheet.getCellFromAlias(alias)
        if existing and existing != cell:
            raise BridgeError("invalid_alias", "Alias already belongs to another cell")
    try:
        sheet.setAlias(cell, alias or "")
        sheet.Document.recompute()
        _validate_document(sheet.Document)
    except Exception as error:
        raise BridgeError("invalid_alias", f"Alias edit failed: {error}", [_reference(sheet)]) from error
    return read_spreadsheet(doc_name, obj_name, cell)


def rename_object(doc_name: str, obj_name: str, label: str) -> dict:
    obj = _object(doc_name, obj_name)
    if not isinstance(label, str) or not label.strip() or len(label) > 256:
        raise BridgeError("invalid_arguments", "Label must contain 1..256 characters")
    obj.Label = label
    return {"reference": _reference(obj), "name": obj.Name, "label": obj.Label}


def get_dependencies(doc_name: str, obj_name: str) -> dict:
    obj = _object(doc_name, obj_name)
    return {"reference": _reference(obj), "dependencies": [_reference(target) for target in obj.OutList],
            "dependents": [_reference(target) for target in obj.InList],
            "affected": [_reference(target) for target in obj.InListRecursive],
            "warnings": ["Dependency graph only; geometric success of a proposed change is not predicted."]}


def copy_object(doc_name: str, obj_name: str) -> dict:
    obj = _object(doc_name, obj_name)
    document = obj.Document
    before = {item.Name for item in document.Objects}
    if obj.TypeId == "App::Link":
        raise BridgeError("invalid_arguments", "Copy the source object, not an App::Link")
    copied = document.copyObject(obj, True)
    created = [item for item in document.Objects if item.Name not in before]
    if any(target.Document is not document or target.Name in before
           for item in created for target in item.OutList):
        raise BridgeError("dependency_conflict", "Native copy retained source dependencies; independent copy rejected")
    document.recompute()
    _validate_document(document)
    return {"reference": _reference(copied), "name": copied.Name,
            "references": [_reference(item) for item in created], "independent": True}


def create_link(doc_name: str, name: str, source_document: str, source_object: str) -> dict:
    document = _document(doc_name)
    source = _object(source_document, source_object)
    if not isinstance(name, str) or not name.strip():
        raise BridgeError("invalid_arguments", "Expected a nonempty link Name")
    if source.Document is not document:
        if not source.Document.FileName or not document.FileName:
            raise BridgeError("invalid_reference", "Save both source and owner documents before creating an external link")
        if source.Document.HasPendingTransaction:
            raise BridgeError("transaction_conflict", "Source document has a foreign pending transaction")
        if any(target.Document is document for target in source.OutListRecursive):
            raise BridgeError("dependency_cycle", "External link would introduce a document dependency cycle")
    link = document.addObject("App::Link", name)
    link.setLink(source)
    return {"reference": _reference(link), "name": link.Name, "source": _reference(source),
            "warnings": ["External source file must remain available and be saved separately."] if source.Document is not document else []}


def _is_bim_container_of(parent, child):
    if "Group" not in parent.PropertiesList or child not in parent.Group:
        return False
    if parent.TypeId == "Fem::FemAnalysis":  # FEM analysis membership is containment, not a dependency
        return True
    proxy = getattr(getattr(parent, "Proxy", None), "Type", None)
    return proxy in ("Project", "Site", "BuildingPart")


def _deletion_set(doc_name, obj_names):
    if not isinstance(obj_names, list) or not 1 <= len(obj_names) <= 100 or any(not isinstance(name, str) for name in obj_names) or len(set(obj_names)) != len(obj_names):
        raise BridgeError("invalid_arguments", "Select 1..100 unique object Names")
    pending = [_object(doc_name, name) for name in obj_names]
    objects = {}
    while pending:
        obj = pending.pop()
        key = (obj.Document.Name, obj.Name)
        if key in objects:
            continue
        objects[key] = obj
        # BIM containment (Group links of project/site/building/level) is not a dependency: deleting a member must
        # not delete its container or the siblings; an explicitly requested container still takes its members.
        pending.extend(parent for parent in obj.InList if not _is_bim_container_of(parent, obj))
        base = getattr(obj, "Base", None) if "MCPBimKind" in obj.PropertiesList else None
        if base is not None and "MCPBimKind" in base.PropertiesList and base.MCPBimKind == "wall_base"                 and all(parent is obj or _is_bim_container_of(parent, base) for parent in base.InList):
            pending.append(base)  # the base line generated for this wall goes with it
        if "Group" in obj.PropertiesList:
            pending.extend(obj.Group)
        if "Origin" in obj.PropertiesList and obj.Origin:
            pending.append(obj.Origin)
        if "OriginFeatures" in obj.PropertiesList:
            pending.extend(obj.OriginFeatures)
    return [objects[key] for key in sorted(objects)]


# A Body whose first solid feature is one of these has a solid of its own; a cut or dress-up would silently turn into one.
_ADDING_TYPES = {"PartDesign::Pad", "PartDesign::Revolution", "PartDesign::AdditiveLoft", "PartDesign::AdditivePipe",
                 "PartDesign::AdditiveHelix"}


def _links_to(holder, target):
    """Names of the properties of holder that refer to target, by link or expression."""
    found = []
    for name in holder.PropertiesList:
        if not holder.getTypeIdOfProperty(name).startswith(("App::PropertyLink", "App::PropertyXLink")):
            continue
        pending = [getattr(holder, name)]
        while pending:
            value = pending.pop()
            if value is target:
                found.append(name)
                break
            if isinstance(value, (list, tuple)):
                pending.extend(value)
    pattern = rf"(?<![A-Za-z0-9_])(?:{re.escape(target.Name)}(?![A-Za-z0-9_])|<<{re.escape(target.Label)}>>)"
    found.extend(path for path, expression, *_ in getattr(holder, "ExpressionEngine", ()) if re.search(pattern, expression))
    return found


def _single_features(doc_name, obj_names):
    """The features themselves and everything that keeps them from leaving their Body alone."""
    if not isinstance(obj_names, list) or not 1 <= len(obj_names) <= 100 or any(not isinstance(name, str) for name in obj_names) or len(set(obj_names)) != len(obj_names):
        raise BridgeError("invalid_arguments", "Select 1..100 unique object Names")
    objects = [_object(doc_name, name) for name in obj_names]
    blockers = []
    for obj in objects:
        body = obj.getParentGeoFeatureGroup()
        if not obj.isDerivedFrom("PartDesign::Feature") or body is None or body.TypeId != "PartDesign::Body":
            raise BridgeError("invalid_arguments", f"features_only takes solid features of a PartDesign Body, not '{obj.Name}' "
                              f"({obj.TypeId})", [_reference(obj)])
        for holder in {item.Document.Name + "#" + item.Name: item for item in obj.InList}.values():
            if holder in objects:
                continue
            allowed = {"BaseFeature"} if holder is not body else {"Group", "Tip"}
            # the next feature follows its predecessor through BaseFeature; the Body re-links that itself
            used = sorted(set(_links_to(holder, obj)) - allowed)
            if used or holder.Document is not obj.Document:
                blockers.append({"object": holder.Name, "uses": obj.Name, "properties": used})
    return objects, sorted(blockers, key=lambda item: (item["object"], item["uses"]))


def preview_delete(doc_name: str, obj_names: list, features_only: bool = False) -> dict:
    if features_only:
        objects, blockers = _single_features(doc_name, obj_names)
        profiles = sorted({obj.Profile[0].Name for obj in objects if getattr(obj, "Profile", None)})
        return {"reference": {"document": doc_name}, "requested": obj_names, "references": [_reference(obj) for obj in objects],
                "can_delete": not blockers, "confirmation": None if blockers else sorted(obj.Name for obj in objects),
                "blockers": blockers, "kept_profiles": profiles,
                "warnings": ["Other objects use these features (blockers): delete them too, move their references, or delete "
                             "the whole set without features_only."] if blockers else
                            ["The following features are built anew on the feature before; the call rolls back if one fails.",
                             *(["Profile sketches stay in the Body."] if profiles else [])]}
    objects = _deletion_set(doc_name, obj_names)
    references = [_reference(obj) for obj in objects]
    external = any(obj.Document.Name != doc_name for obj in objects)
    return {"reference": {"document": doc_name}, "requested": obj_names, "references": references,
            "can_delete": not external,
            "confirmation": [obj.Name for obj in objects] if not external else None,
            "warnings": ["External dependents prevent deletion; remove those links explicitly first."] if external else
                        ["Execution recalculates this set; pass every Name in confirmation explicitly."]}


def _delete_features(document, obj_names, confirmed_objects):
    objects, blockers = _single_features(document.Name, obj_names)
    if blockers:
        raise BridgeError("dependency_conflict", "Other objects use these features: " + "; ".join(
            f"{item['object']}.{'/'.join(item['properties'])} -> {item['uses']}" for item in blockers),
            [_reference(obj) for obj in objects])
    if not isinstance(confirmed_objects, list) or sorted(map(str, confirmed_objects)) != sorted(obj_names):
        raise BridgeError("confirmation_required", "Confirm the exact current preview deletion set", [_reference(obj) for obj in objects])
    bodies = {obj.getParentGeoFeatureGroup() for obj in objects}
    shown = {body.Name: bool(body.Tip and body.Tip.ViewObject and body.Tip.ViewObject.Visibility) for body in bodies
             if FreeCAD.GuiUp}
    for obj in objects:
        name = obj.Name
        obj.getParentGeoFeatureGroup().removeObject(obj)  # re-links the next feature and the Tip
        document.removeObject(name)
    document.recompute()
    for body in bodies:
        features = [item for item in body.Group if item.isDerivedFrom("PartDesign::Feature")]
        for item in features:
            if "Invalid" in item.State or item.Shape.isNull() or len(item.Shape.Solids) != 1:
                raise BridgeError("operation_failed", f"Without the deleted features '{item.Name}' cannot be built: "
                                  f"{item.getStatusString()}", [_reference(item)])
        if features and body.BaseFeature is None and features[0].TypeId not in _ADDING_TYPES \
                and not features[0].TypeId.split("::")[1].startswith("Additive"):
            raise BridgeError("dependency_conflict", f"'{features[0].Name}' would become the first feature but needs a solid "
                              "before it", [_reference(features[0])])
        if shown.get(body.Name) and body.Tip:
            body.Tip.ViewObject.Visibility = True
    return {"reference": {"document": document.Name}, "deleted": sorted(obj_names),
            "tips": {body.Name: body.Tip.Name if body.Tip else None for body in bodies}}


def delete_objects(doc_name: str, obj_names: list, confirmed_objects: list, features_only: bool = False) -> dict:
    document = _document(doc_name)
    if features_only:
        return _delete_features(document, obj_names, confirmed_objects)
    objects = _deletion_set(doc_name, obj_names)
    if any(obj.Document is not document for obj in objects):
        raise BridgeError("dependency_conflict", "External dependents prevent single-document deletion",
                          [_reference(obj) for obj in objects])
    expected = {obj.Name for obj in objects}
    if not isinstance(confirmed_objects, list) or any(not isinstance(name, str) for name in confirmed_objects) or len(set(confirmed_objects)) != len(confirmed_objects) or set(confirmed_objects) != expected:
        raise BridgeError("confirmation_required", "Confirm the exact current preview deletion set", [_reference(obj) for obj in objects])
    before = {obj.Name for obj in document.Objects}
    remaining = set(expected)
    while remaining:
        candidates = [name for name in remaining if document.getObject(name) is None or
                      not any(parent.Name in remaining for parent in document.getObject(name).InList)]
        if not candidates:
            raise BridgeError("dependency_cycle", "Cannot order deletion of cyclic dependencies")
        for name in candidates:
            if document.getObject(name) is not None:
                document.removeObject(name)
            remaining.remove(name)
    removed = before - {obj.Name for obj in document.Objects}
    if removed != expected:
        raise BridgeError("dependency_conflict", "Native deletion affected a different object set; rolled back")
    return {"reference": {"document": doc_name}, "deleted": sorted(removed)}


# --- VarSet (App::VarSet, FreeCAD 1.1): named design variables with units -----------------------------------------
_VARSET_TYPES = {
    "string": "App::PropertyString", "bool": "App::PropertyBool", "integer": "App::PropertyInteger",
    "float": "App::PropertyFloat", "enumeration": "App::PropertyEnumeration", "length": "App::PropertyLength",
    "angle": "App::PropertyAngle", "area": "App::PropertyArea", "volume": "App::PropertyVolume",
}
_VARSET_SHORT = {typeid: short for short, typeid in _VARSET_TYPES.items()}
_VARSET_DEFAULT_UNITS = {"length": "mm", "angle": "deg", "area": "mm^2", "volume": "mm^3"}
_VARSET_GROUP = "Variables"
_VARSET_FIELDS = {"name", "type", "value", "unit", "group", "doc", "choices"}


def _varset(doc_name, varset_name):
    obj = _object(doc_name, varset_name)
    if obj.TypeId != "App::VarSet":
        raise BridgeError("invalid_arguments", f"Object '{varset_name}' is not an App::VarSet", [_reference(obj)])
    return obj


def _varset_variable_names(varset):
    return [name for name in varset.PropertiesList
            if _PROP_DYNAMIC in varset.getPropertyStatus(name) and varset.getTypeIdOfProperty(name) in _VARSET_SHORT
            and name not in _MANAGED]


def _varset_value(kind, typeid, value, unit, choices=None, obj=None, name=None):
    """Decode one variable value (JSON number/string/bool) into what the property accepts."""
    if kind in _VARSET_DEFAULT_UNITS:
        if unit is not None and (not isinstance(unit, str) or not unit.strip() or len(unit) > 32):
            raise BridgeError("invalid_unit", "unit must be a short unit string such as mm, in, deg or rad")
        try:
            quantity = FreeCAD.Units.Quantity(f"{_number(value)} {unit or _VARSET_DEFAULT_UNITS[kind]}")
        except BridgeError:
            raise
        except Exception as error:
            raise BridgeError("invalid_unit", f"Invalid unit '{unit}'") from error
        if quantity.Unit != FreeCAD.Units.Quantity(1, _VARSET_DEFAULT_UNITS[kind]).Unit:
            raise BridgeError("invalid_unit", f"Unit '{unit}' does not match the dimension of a {kind} variable")
        return quantity
    if unit is not None:
        raise BridgeError("invalid_arguments", f"unit is only valid for {', '.join(_VARSET_DEFAULT_UNITS)} variables")
    if kind == "float":
        return float(_number(value))
    if kind == "integer":
        if type(value) is not int:
            raise BridgeError("invalid_arguments", "integer variable requires a JSON integer")
        return value
    if kind == "bool":
        if type(value) is not bool:
            raise BridgeError("invalid_arguments", "bool variable requires true or false")
        return value
    if kind == "string":
        if not isinstance(value, str) or len(value) > 4096:
            raise BridgeError("invalid_arguments", "string variable requires text up to 4096 characters")
        return value
    available = choices if choices is not None else list(obj.getEnumerationsOfProperty(name))
    if value not in available:
        raise BridgeError("invalid_enum", f"Value is not an available choice: {', '.join(available)}")
    return value


def _varset_definition(varset, entry, names):
    if not isinstance(entry, dict) or set(entry) - _VARSET_FIELDS:
        raise BridgeError("invalid_arguments", f"A variable definition allows only: {', '.join(sorted(_VARSET_FIELDS))}")
    name, kind = entry.get("name"), entry.get("type")
    group, doc, choices = entry.get("group", _VARSET_GROUP), entry.get("doc", ""), entry.get("choices")
    if not isinstance(name, str) or not _PROPERTY_NAME.fullmatch(name) or len(name) > 128:
        raise BridgeError("invalid_arguments", "Variable name must match [A-Za-z_][A-Za-z0-9_]*")
    if name in names or name in varset.PropertiesList:
        raise BridgeError("property_exists", f"Variable or property '{name}' already exists", [_reference(varset)])
    if kind not in _VARSET_TYPES:
        raise BridgeError("invalid_arguments", f"type must be one of: {', '.join(_VARSET_TYPES)}")
    if not isinstance(group, str) or not group.strip() or len(group) > 128 or not isinstance(doc, str) or len(doc) > 1024:
        raise BridgeError("invalid_arguments", "group must be 1..128 characters and doc at most 1024 characters")
    if kind == "enumeration":
        if (not isinstance(choices, list) or not 1 <= len(choices) <= 64 or
                any(not isinstance(choice, str) or not choice or len(choice) > 256 for choice in choices) or
                len(set(choices)) != len(choices)):
            raise BridgeError("invalid_arguments", "enumeration requires 1..64 unique nonempty choice strings")
    elif choices is not None:
        raise BridgeError("invalid_arguments", "choices are only valid for enumeration variables")
    value = None
    if "value" in entry and entry["value"] is not None:
        value = _varset_value(kind, _VARSET_TYPES[kind], entry["value"], entry.get("unit"), choices)
    elif entry.get("unit") is not None and kind not in _VARSET_DEFAULT_UNITS:
        raise BridgeError("invalid_arguments", "unit is only valid for length, angle, area and volume variables")
    return {"name": name, "kind": kind, "group": group, "doc": doc, "choices": choices, "value": value}


def _add_varset_variable(varset, definition):
    varset.addProperty(_VARSET_TYPES[definition["kind"]], definition["name"], definition["group"], definition["doc"])
    if definition["choices"] is not None:
        setattr(varset, definition["name"], list(definition["choices"]))
    if definition["value"] is not None:
        setattr(varset, definition["name"], definition["value"])


def _expression_uses(document):
    """Yield (object, property path, expression, VarSet reference name, variable) for every VarSet variable reference."""
    varsets = [obj for obj in document.Objects if obj.TypeId == "App::VarSet"]
    if not varsets:
        return
    pattern = re.compile(r"(?<![\w.])(?:(\w+)|<<([^>]+)>>)\.(\w+)")
    by_name = {vs.Name: vs for vs in varsets}
    by_label = {vs.Label: vs for vs in varsets}
    for obj in document.Objects:
        for path, expression in getattr(obj, "ExpressionEngine", []) or []:
            for match in pattern.finditer(expression):
                target = by_label.get(match.group(2)) if match.group(2) else by_name.get(match.group(1))
                if target is not None and match.group(3) in target.PropertiesList:
                    yield obj, path, expression, target, match.group(3)


def _varset_summary(varset, uses):
    variables = []
    own = {path: expression for path, expression in varset.ExpressionEngine}
    for name in _varset_variable_names(varset):
        kind = varset.getTypeIdOfProperty(name)
        value = getattr(varset, name)
        consumers = [{"object": obj.Name, "property": path, "expression": expression}
                     for obj, path, expression, target, variable in uses if target is varset and variable == name]
        variables.append({
            "name": name, "type": _VARSET_SHORT[kind], "group": varset.getGroupOfProperty(name),
            "doc": varset.getDocumentationOfProperty(name),
            "unit": _unit(value) if kind in _QUANTITIES else None,
            "choices": list(varset.getEnumerationsOfProperty(name)) if kind == "App::PropertyEnumeration" else [],
            "value": _encode(kind, value), "expression": own.get(name), "used_by": consumers[:64],
            "used_by_count": len(consumers)})
    return {"reference": _reference(varset), "label": varset.Label, "variables": variables}


def create_varset(doc_name: str, name: str = "Variables", variables: list = None) -> dict:
    """Create an App::VarSet and optionally its typed variables (string, bool, integer, float, enumeration, length,
    angle, area, volume) with values; bind object properties to them with set_expression (e.g. 'Variables.Width * 2')."""
    document = _document(doc_name)
    if not isinstance(name, str) or not _PROPERTY_NAME.fullmatch(name) or len(name) > 128:
        raise BridgeError("invalid_arguments", "VarSet name must match [A-Za-z_][A-Za-z0-9_]*")
    if variables is not None and (not isinstance(variables, list) or not 1 <= len(variables) <= 64):
        raise BridgeError("invalid_arguments", "variables must contain 1..64 definitions")
    if document.getObject(name) is not None:
        raise BridgeError("object_exists", f"Object '{name}' already exists", [{"document": doc_name, "object": name}])
    probe = _VarSetProbe(document, name)
    names, prepared = [], []
    for entry in variables or []:
        definition = _varset_definition(probe, entry, names)
        names.append(definition["name"])
        prepared.append(definition)
    varset = document.addObject("App::VarSet", name)
    try:
        for definition in prepared:
            _add_varset_variable(varset, definition)
        document.recompute()
        _validate_document(document)
    except Exception as error:
        try:
            document.removeObject(varset.Name)
        except Exception:
            pass
        if isinstance(error, BridgeError):
            raise
        raise BridgeError("operation_failed", f"Failed to create VarSet: {error}") from error
    return _varset_summary(varset, list(_expression_uses(document)))


class _VarSetProbe:
    """Name-collision probe used before the VarSet exists (a fresh VarSet only has the standard properties)."""

    PropertiesList = ["ExpressionEngine", "Label", "Label2", "Visibility", "Proxy"]

    def __init__(self, document, name):
        self.Document, self.Name = document, name


def edit_varset(doc_name: str, varset_name: str, add: list = None, set_values: dict = None, remove: list = None) -> dict:
    """Atomically add variables, change values and remove variables of an App::VarSet (order: add, set_values, remove)."""
    varset = _varset(doc_name, varset_name)
    if add is None and set_values is None and remove is None:
        raise BridgeError("invalid_arguments", "Give add, set_values and/or remove")
    existing = _varset_variable_names(varset)
    driven = {path for path, _expression in varset.ExpressionEngine}
    names, prepared = [], []
    if add is not None:
        if not isinstance(add, list) or not 1 <= len(add) <= 64:
            raise BridgeError("invalid_arguments", "add must contain 1..64 definitions")
        for entry in add:
            definition = _varset_definition(varset, entry, names)
            names.append(definition["name"])
            prepared.append(definition)
    changes = {}
    if set_values is not None:
        if not isinstance(set_values, dict) or not 1 <= len(set_values) <= 64:
            raise BridgeError("invalid_arguments", "set_values must map 1..64 variable names to values; quantities may use {value, unit}")
        for variable, spec in set_values.items():
            if variable not in existing:
                raise BridgeError("property_not_found", f"'{variable}' is not a variable of this VarSet", [_reference(varset)])
            if variable in driven:
                raise BridgeError("expression_driven", f"Remove the expression on '{variable}' before assigning a value", [_reference(varset)])
            kind = _VARSET_SHORT[varset.getTypeIdOfProperty(variable)]
            value, unit = spec, None
            if isinstance(spec, dict):
                if set(spec) - {"value", "unit"} or "value" not in spec:
                    raise BridgeError("invalid_arguments", "A quantity value takes only value and unit")
                value, unit = spec["value"], spec.get("unit")
            changes[variable] = _varset_value(kind, None, value, unit, None, varset, variable)
    if changes:
        from freecad_ai_bridge.parameter_ops import _enforce_ranges

        _enforce_ranges(varset.Document, {f"{varset.Name}.{variable}": getattr(value, "Value", value)
                                          for variable, value in changes.items()})
    removals = []
    if remove is not None:
        if (not isinstance(remove, list) or not 1 <= len(remove) <= 64 or
                any(not isinstance(item, str) for item in remove) or len(set(remove)) != len(remove)):
            raise BridgeError("invalid_arguments", "remove must contain 1..64 unique variable names")
        uses = list(_expression_uses(varset.Document))
        for variable in remove:
            if variable not in existing:
                raise BridgeError("property_not_found", f"'{variable}' is not a variable of this VarSet", [_reference(varset)])
            if variable in driven:
                raise BridgeError("expression_driven", f"Remove the expression on '{variable}' first", [_reference(varset)])
            consumers = [obj for obj, _path, _expression, target, used in uses if target is varset and used == variable]
            if consumers:
                raise BridgeError("dependency_conflict",
                                  f"Variable '{variable}' is referenced by expressions of: " + ", ".join(sorted({o.Name for o in consumers})),
                                  [_reference(obj) for obj in consumers[:20]])
            if variable in changes:
                raise BridgeError("invalid_arguments", f"'{variable}' cannot be changed and removed in one call")
            removals.append(variable)
    for definition in prepared:
        _add_varset_variable(varset, definition)
    for variable, value in changes.items():
        setattr(varset, variable, value)
    for variable in removals:
        varset.removeProperty(variable)
    if removals:
        from freecad_ai_bridge.parameter_ops import _forget_ranges

        _forget_ranges(varset.Document, [f"{varset.Name}.{variable}" for variable in removals])
    varset.Document.recompute()
    _validate_document(varset.Document)
    result = _varset_summary(varset, list(_expression_uses(varset.Document)))
    result.update({"added": names, "changed": list(changes), "removed": removals})
    return result


def inspect_varset(doc_name: str, varset_name: str = None) -> dict:
    """List the variables (type, unit, value, own expression) of one or all VarSets and the expressions that use them."""
    document = _document(doc_name)
    uses = list(_expression_uses(document))
    if varset_name is not None:
        return {"varsets": [_varset_summary(_varset(doc_name, varset_name), uses)]}
    return {"varsets": [_varset_summary(obj, uses) for obj in document.Objects if obj.TypeId == "App::VarSet"]}
