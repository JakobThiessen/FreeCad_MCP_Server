"""Named configurations and parameter management of one document; runs on the GUI thread.

Configurations (values of VarSet variables and Spreadsheet cells plus suppressed PartDesign features) and variable ranges are
stored as JSON in one App::FeaturePython object without a Python proxy, so they are saved with the document and undoable.
A parameter is addressed as 'Object.parameter': a VarSet variable, a Spreadsheet alias or cell address.
"""

import csv
import io
import json
import math
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import FreeCAD

from freecad_ai_bridge import cancel
from freecad_ai_bridge.contracts import BridgeError, has_shape
from freecad_ai_bridge.document_ops import (_PROPERTY_NAME, _QUANTITIES, _VARSET_DEFAULT_UNITS, _VARSET_SHORT, _VARSET_TYPES,
                                            _document, _object, _reference, _unit, _validate_document, _varset_value,
                                            _varset_variable_names)

STORE_NAME = "MCP_Parameters"
_STORE_PROPERTY = "MCPData"
_CONFIGURATION_NAME = re.compile(r"\w[\w .+-]{0,63}")
_CELL = re.compile(r"[A-Z]{1,2}[1-9][0-9]{0,4}")
# A cell content such as '=12 mm' is a typed constant, not a formula.
_CONSTANT = re.compile(r"=?\s*[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?\s*([A-Za-z\u00b0\u00b5][A-Za-z0-9\u00b0\u00b5^/*]*)?\s*")
_RANGE_KINDS = ("length", "angle", "area", "volume", "float", "integer")
_DIMENSIONAL = {"Distance": "length", "DistanceX": "length", "DistanceY": "length", "Radius": "length", "Diameter": "length",
                "Angle": "angle"}
_FEATURE_DIMENSIONS = ("Length", "Length2", "Width", "Height", "Radius", "Radius1", "Radius2", "Angle", "Angle2", "Diameter",
                       "Depth", "Size", "Size2", "Occurrences", "Offset", "Value", "Pitch", "Turns", "TaperAngle",
                       "HoleCutDiameter", "HoleCutDepth", "DrillPointAngle")
_PROPERTY_KINDS = {"App::PropertyLength": "length", "App::PropertyDistance": "length", "App::PropertyAngle": "angle",
                   "App::PropertyArea": "area", "App::PropertyVolume": "volume", "App::PropertyInteger": "integer",
                   "App::PropertyIntegerConstraint": "integer", "App::PropertyFloat": "float",
                   "App::PropertyFloatConstraint": "float", "App::PropertyBool": "bool",
                   "App::PropertyQuantityConstraint": "length"}
MAX_CONFIGURATIONS = 200
MAX_LISTED = 500


# --- store ---------------------------------------------------------------------------------------------------------------

def _load(document):
    store = document.getObject(STORE_NAME)
    data = {}
    if store is not None and _STORE_PROPERTY in store.PropertiesList:
        try:
            data = json.loads(getattr(store, _STORE_PROPERTY) or "{}")
        except ValueError as error:
            raise BridgeError("invalid_reference", f"The stored configuration data in '{STORE_NAME}' is damaged: {error}",
                              [_reference(store)]) from error
    data.setdefault("configurations", {})
    data.setdefault("ranges", {})
    return data


def _save(document, data):
    store = document.getObject(STORE_NAME)
    if store is None:
        store = document.addObject("App::FeaturePython", STORE_NAME)
        store.Label = "MCP configurations and ranges"
    if _STORE_PROPERTY not in store.PropertiesList:
        store.addProperty("App::PropertyString", _STORE_PROPERTY, "MCP", "Configurations and variable ranges (JSON)")
    setattr(store, _STORE_PROPERTY, json.dumps(data, allow_nan=False, separators=(",", ":")))


# --- parameters -----------------------------------------------------------------------------------------------------------

def _aliases(sheet):
    return {sheet.getAlias(cell): cell for cell in sheet.getUsedCells() if sheet.getAlias(cell)}


def _resolve(document, key):
    """(kind 'varset'|'cell', object, variable name or cell address) of 'Object.parameter'."""
    if not isinstance(key, str) or "." not in key:
        raise BridgeError("invalid_arguments", f"A parameter is written 'Object.parameter', got {key!r}")
    object_name, name = key.split(".", 1)
    obj = _object(document.Name, object_name)
    if obj.TypeId == "App::VarSet":
        if name in _varset_variable_names(obj):
            return "varset", obj, name
    elif obj.TypeId == "Spreadsheet::Sheet":
        cell = obj.getCellFromAlias(name) or (name if _CELL.fullmatch(name) else None)
        if cell:
            return "cell", obj, cell
    else:
        raise BridgeError("invalid_arguments", f"'{object_name}' is neither a VarSet nor a Spreadsheet", [_reference(obj)])
    raise BridgeError("property_not_found", f"'{object_name}' has no variable, alias or cell '{name}'", [_reference(obj)])


def _driven(kind, obj, name):
    if kind == "varset":
        return name in {path.lstrip(".") for path, _ in obj.ExpressionEngine}
    content = obj.getContents(name)
    return content.startswith("=") and not _CONSTANT.fullmatch(content)


def _current(kind, obj, name):
    """Value in the storable form: base units (mm, deg) for quantities, the constant content for cells."""
    if kind == "varset":
        value = getattr(obj, name)
        if obj.getTypeIdOfProperty(name) in _QUANTITIES:
            return float(value.Value)
        return str(value) if isinstance(value, str) else value
    content = obj.getContents(name)
    if content.startswith("=") and _CONSTANT.fullmatch(content):
        content = content[1:].strip()
    return content


def _number_from_text(text, key):
    try:
        number = float(text)
    except ValueError as error:
        raise BridgeError("invalid_arguments", f"'{key}' needs a number, got '{text}'") from error
    if not math.isfinite(number):
        raise BridgeError("invalid_arguments", f"'{key}' needs a finite number")
    return number


def _canonical(kind, obj, name, value, key):
    """Validate a requested value and bring it into the storable form."""
    if isinstance(value, float) and not math.isfinite(value):
        raise BridgeError("invalid_arguments", f"'{key}' needs a finite number")
    if kind == "cell":
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise BridgeError("invalid_arguments", f"'{key}' takes a number or text")
        if isinstance(value, str) and (len(value) > 256 or value.startswith("=")):
            raise BridgeError("invalid_arguments", f"'{key}' takes a value of up to 256 characters, not a formula")
        return value
    short = _VARSET_SHORT[obj.getTypeIdOfProperty(name)]
    if short in _VARSET_DEFAULT_UNITS:
        base = _VARSET_DEFAULT_UNITS[short]
        if isinstance(value, str):
            try:
                quantity = FreeCAD.Units.Quantity(value)
            except Exception as error:
                raise BridgeError("invalid_unit", f"Cannot read '{value}' as a quantity for '{key}'") from error
            if quantity.Unit == FreeCAD.Units.Quantity(1).Unit:
                return float(quantity.Value)
            if quantity.Unit != FreeCAD.Units.Quantity(1, base).Unit:
                raise BridgeError("invalid_unit", f"'{value}' does not match the dimension of '{key}' ({short})")
            return float(quantity.Value)
        return float(_varset_value(short, None, value, None).Value)
    if isinstance(value, str) and short in ("float", "integer", "bool"):
        if short == "bool":
            if value.strip().lower() not in ("true", "false", "1", "0"):
                raise BridgeError("invalid_arguments", f"'{key}' needs true or false, got '{value}'")
            return value.strip().lower() in ("true", "1")
        value = _number_from_text(value, key)
        if short == "integer" and value.is_integer():
            value = int(value)
    return _varset_value(short, None, value, None, None, obj, name)


def _assign(kind, obj, name, value, key):
    if _driven(kind, obj, name):
        raise BridgeError("expression_driven", f"'{key}' is driven by an expression", [_reference(obj)])
    value = _canonical(kind, obj, name, value, key)
    if kind == "cell":
        obj.set(name, str(value))
        return
    setattr(obj, name, value)
    stored = _current(kind, obj, name)
    if isinstance(value, (int, float)) and not isinstance(value, bool) and abs(stored - value) > 1e-9 * max(1.0, abs(value)):
        raise BridgeError("invalid_arguments", f"'{key}' does not accept {value}; FreeCAD limits it to {stored}", [_reference(obj)])


def _driving(document):
    """Keys of all parameters that can be set directly: VarSet variables and aliased cells without formulas."""
    for obj in document.Objects:
        if obj.TypeId == "App::VarSet":
            for name in _varset_variable_names(obj):
                if not _driven("varset", obj, name):
                    yield f"{obj.Name}.{name}", "varset", obj, name
        elif obj.TypeId == "Spreadsheet::Sheet":
            for alias, cell in sorted(_aliases(obj).items()):
                if not _driven("cell", obj, cell):
                    yield f"{obj.Name}.{alias}", "cell", obj, cell


def _same(kind, obj, name, stored):
    current = _current(kind, obj, name)
    if kind == "cell":
        try:
            left, right = FreeCAD.Units.Quantity(str(current)), FreeCAD.Units.Quantity(str(stored))
            return left.Unit == right.Unit and abs(left.Value - right.Value) <= 1e-9 * max(1.0, abs(right.Value))
        except Exception:
            return str(current) == str(stored)
    if isinstance(current, float):
        return abs(current - stored) <= 1e-9 * max(1.0, abs(stored))
    return current == stored


# --- ranges ---------------------------------------------------------------------------------------------------------------

def _range_violations(document, numbers, ranges=None):
    """numbers: {'VarSet.variable': number}; returns messages for values outside their stored range."""
    ranges = _load(document)["ranges"] if ranges is None else ranges
    messages = []
    for key, value in numbers.items():
        limits = ranges.get(key)
        if not limits or isinstance(value, (bool, str)):
            continue
        low, high = limits.get("min"), limits.get("max")
        if (low is not None and value < low - 1e-9) or (high is not None and value > high + 1e-9):
            messages.append(f"{key}={value:g} is outside [{'-inf' if low is None else format(low, 'g')}, "
                            f"{'inf' if high is None else format(high, 'g')}]")
    return messages


def _enforce_ranges(document, numbers):
    """Used by edit_varset and configuration apply."""
    messages = _range_violations(document, numbers)
    if messages:
        raise BridgeError("range_violation", "; ".join(messages) + ". Change the range with manage_parameters set_range if intended.")


def _forget_ranges(document, keys):
    """Drop the ranges of removed variables so that a later variable of the same name does not inherit them."""
    if document.getObject(STORE_NAME) is None:
        return
    data = _load(document)
    if any(key in data["ranges"] for key in keys):
        for key in keys:
            data["ranges"].pop(key, None)
        _save(document, data)


# --- model checks ----------------------------------------------------------------------------------------------------------

def _solids(document):
    """Volume of every body and stand-alone solid; features inside a body are covered by the body."""
    result = {}
    for obj in document.Objects:
        if obj.isDerivedFrom("PartDesign::Feature") or not has_shape(obj) or not obj.Shape.Solids:
            continue
        result[obj.Name] = float(sum(solid.Volume for solid in obj.Shape.Solids))
    return result


def _check_model(document, before):
    _validate_document(document)
    broken = []
    for name in before:
        obj = document.getObject(name)
        if obj is None or not has_shape(obj) or not obj.Shape.Solids or not obj.Shape.isValid():
            broken.append(name)
    if broken:
        raise BridgeError("recompute_failed", "No valid solid after recompute: " + ", ".join(broken),
                          [{"document": document.Name, "object": name} for name in broken])


def _unchanged(document, before):
    after = _solids(document)
    return set(after) == set(before) and all(abs(after[name] - value) <= 1e-6 * max(1.0, abs(value)) for name, value in before.items())


def _no_open_transaction(document):
    if document.HasPendingTransaction or FreeCAD.getActiveTransaction():
        raise BridgeError("transaction_conflict", "Document has an open transaction owned by another caller",
                          [{"document": document.Name}])


def _rolled_back(document, label, change):
    """Run change() in a transaction that is always aborted; returns (result, error)."""
    document.UndoMode = 1
    document.openTransaction(label)
    try:
        return change(), None
    except BridgeError as error:
        return None, {"code": error.code, "message": str(error)}
    except Exception as error:  # FreeCAD raises plain exceptions for rejected values and failing kernels
        return None, {"code": "operation_failed", "message": str(error)}
    finally:
        document.abortTransaction()
        document.recompute()
        stuck = [obj for obj in document.Objects if "Invalid" in obj.State]
        if stuck:
            for obj in stuck:
                obj.touch()
            document.recompute()


# --- configurations --------------------------------------------------------------------------------------------------------

def _configuration_name(name):
    if not isinstance(name, str) or not _CONFIGURATION_NAME.fullmatch(name):
        raise BridgeError("invalid_arguments", "A configuration name has 1..64 characters: letters, digits, space, _ . + -")
    return name


def _configuration(data, name):
    if name not in data["configurations"]:
        available = ", ".join(data["configurations"]) or "none"
        raise BridgeError("configuration_not_found", f"No configuration '{name}'; available: {available}")
    return data["configurations"][name]


def _suppressible(document, name):
    obj = _object(document.Name, name)
    if not obj.isDerivedFrom("PartDesign::Feature") or "Suppressed" not in obj.PropertiesList:
        raise BridgeError("unsupported_feature", f"'{name}' is not a PartDesign feature that can be suppressed", [_reference(obj)])
    return obj


def _managed(data):
    """Features any configuration suppresses; apply unsuppresses those its own list does not name."""
    return sorted({name for item in data["configurations"].values() for name in item["suppressed"]})


def _numbers(values):
    return {key: value for key, value in values.items() if isinstance(value, (int, float)) and not isinstance(value, bool)}


def _apply(document, data, name):
    """Assign one configuration, recompute and check; the caller owns the transaction."""
    configuration = _configuration(data, name)
    before = _solids(document)
    resolved = [(key, _resolve(document, key), value) for key, value in configuration["values"].items()]
    _enforce_ranges(document, _numbers({key: _canonical(*target, value, key) for key, target, value in resolved}))
    for key, target, value in resolved:
        _assign(*target, value, key)
    suppressed = set(configuration["suppressed"])
    for feature in sorted(set(_managed(data)) | suppressed):
        if document.getObject(feature) is None and feature not in suppressed:
            continue  # a feature of another configuration that has been deleted meanwhile
        obj = _suppressible(document, feature)
        wanted = feature in suppressed
        if bool(obj.Suppressed) != wanted:
            if "Suppressed" in {path.lstrip(".") for path, _ in obj.ExpressionEngine}:
                raise BridgeError("expression_driven", f"'{feature}.Suppressed' is driven by an expression", [_reference(obj)])
            obj.Suppressed = wanted
    document.recompute()
    _check_model(document, before)


def _summary(document, data):
    managed = _managed(data)
    result = []
    for name, item in data["configurations"].items():
        missing, active = [], True
        for key, value in item["values"].items():
            try:
                active = _same(*_resolve(document, key), value) and active
            except BridgeError:
                missing.append(key)
                active = False
        for feature in managed:
            obj = document.getObject(feature)
            if obj is None:
                if feature in item["suppressed"]:
                    missing.append(feature)
                    active = False
            elif bool(getattr(obj, "Suppressed", False)) != (feature in item["suppressed"]):
                active = False
        entry = {"name": name, "values": item["values"], "suppressed": item["suppressed"], "active": active}
        if missing:
            entry["missing"] = missing
        result.append(entry)
    return result


def list_configurations(doc_name: str) -> dict:
    """Stored configurations with their values, suppressed features and whether the model currently matches them."""
    document = _document(doc_name)
    return {"reference": {"document": document.Name}, "configurations": _summary(document, _load(document))}


def _new_configuration(document, values, suppressed):
    if values is None:
        values = {key: _current(kind, obj, name) for key, kind, obj, name in _driving(document)}
    else:
        if not isinstance(values, dict) or len(values) > 256:
            raise BridgeError("invalid_arguments", "values must map up to 256 'Object.parameter' names to values")
        canonical = {}
        for key, value in values.items():
            kind, obj, name = _resolve(document, key)
            if _driven(kind, obj, name):
                raise BridgeError("expression_driven", f"'{key}' is driven by an expression", [_reference(obj)])
            canonical[key] = _canonical(kind, obj, name, value, key)
        values = canonical
    if suppressed is None:
        suppressed = [obj.Name for obj in document.Objects
                      if obj.isDerivedFrom("PartDesign::Feature") and getattr(obj, "Suppressed", False)]
    if not isinstance(suppressed, list) or len(suppressed) > 100 or any(not isinstance(item, str) for item in suppressed) \
            or len(set(suppressed)) != len(suppressed):
        raise BridgeError("invalid_arguments", "suppressed must list up to 100 unique feature Names")
    for feature in suppressed:
        _suppressible(document, feature)
    if not values and not suppressed:
        raise BridgeError("invalid_arguments", "Nothing to store: no driving VarSet variable or spreadsheet alias and no "
                          "suppressed feature; use manage_parameters promote first or give values/suppressed")
    return {"values": values, "suppressed": list(suppressed)}


def _range_warnings(document, data, names):
    return [f"Configuration '{name}': {message}" for name in names
            for message in _range_violations(document, _numbers(data["configurations"][name]["values"]), data["ranges"])]


def manage_configurations(doc_name: str, action: str, name: str = None, values: dict = None, suppressed: list = None,
                          overwrite: bool = False, path: str = None) -> dict:
    """save, apply, delete or import_table; one undoable step each, rolled back on failure."""
    document = _document(doc_name)
    data = _load(document)
    result = {"reference": {"document": document.Name}, "action": action}
    if action == "save":
        _configuration_name(name)
        exists = name in data["configurations"]
        if exists and not overwrite:
            raise BridgeError("configuration_exists", f"Configuration '{name}' exists; pass overwrite=true to replace it")
        if not exists and len(data["configurations"]) >= MAX_CONFIGURATIONS:
            raise BridgeError("limit_exceeded", f"At most {MAX_CONFIGURATIONS} configurations per document")
        data["configurations"][name] = _new_configuration(document, values, suppressed)
        _save(document, data)
        result.update(name=name, replaced=exists, configuration=data["configurations"][name],
                      warnings=_range_warnings(document, data, [name]))
    elif action == "apply":
        _configuration(data, name)
        _apply(document, data, name)
        result.update(name=name, volumes_mm3=_solids(document))
    elif action == "delete":
        _configuration(data, name)
        del data["configurations"][name]
        _save(document, data)
        result.update(name=name, remaining=list(data["configurations"]))
    elif action == "import_table":
        imported = _read_configurations(document, path)
        replaced = sorted(set(imported) & set(data["configurations"]))
        if replaced and not overwrite:
            raise BridgeError("configuration_exists", f"Configurations exist: {', '.join(replaced)}; pass overwrite=true")
        data["configurations"].update(imported)
        if len(data["configurations"]) > MAX_CONFIGURATIONS:
            raise BridgeError("limit_exceeded", f"At most {MAX_CONFIGURATIONS} configurations per document")
        _save(document, data)
        result.update(imported=list(imported), replaced=replaced, warnings=_range_warnings(document, data, imported))
    else:
        raise BridgeError("invalid_arguments", "action must be save, apply, delete or import_table")
    return result


# --- table import ----------------------------------------------------------------------------------------------------------

def _xlsx_rows(path):
    """First worksheet of an XLSX file (cached values), read with the standard library only."""
    main = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    try:
        with zipfile.ZipFile(path) as archive:
            if sum(item.file_size for item in archive.infolist()) > 16 * 1024 * 1024:
                raise BridgeError("limit_exceeded", "XLSX file is too large")
            names = archive.namelist()
            shared = []
            if "xl/sharedStrings.xml" in names:
                for item in ET.fromstring(archive.read("xl/sharedStrings.xml")).findall(f"{main}si"):
                    shared.append("".join(node.text or "" for node in item.iter(f"{main}t")))
            sheets = sorted((name for name in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)),
                            key=lambda name: int(re.sub(r"\D", "", name)))
            if not sheets:
                raise BridgeError("invalid_arguments", "XLSX file has no worksheet")
            rows = []
            for row in ET.fromstring(archive.read(sheets[0])).iter(f"{main}row"):
                cells = {}
                for cell in row.findall(f"{main}c"):
                    letters = re.match(r"[A-Z]*", cell.get("r", "")).group()
                    column = 0
                    for letter in letters:
                        column = column * 26 + ord(letter) - 64
                    column = column - 1 if column else len(cells)
                    if column >= 256:
                        continue
                    kind, value = cell.get("t"), cell.find(f"{main}v")
                    if kind == "inlineStr":
                        text = "".join(node.text or "" for node in cell.iter(f"{main}t"))
                    elif value is None:
                        text = ""
                    elif kind == "s":
                        text = shared[int(value.text)]
                    elif kind == "b":
                        text = "true" if value.text == "1" else "false"
                    else:
                        text = value.text or ""
                        if text.endswith(".0"):
                            text = text[:-2]
                    cells[column] = text
                # spreadsheet programs keep formatted or cleared cells, which are not table rows
                if any(text.strip() for text in cells.values()):
                    rows.append([cells.get(index, "") for index in range(max(cells) + 1)])
            return rows, False
    except (zipfile.BadZipFile, ET.ParseError, ValueError, IndexError, KeyError) as error:
        if isinstance(error, BridgeError):
            raise
        raise BridgeError("invalid_arguments", f"Cannot read the XLSX file: {error}") from error


def _csv_rows(path):
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    header = text.splitlines()[0] if text.strip() else ""
    delimiter = max((";", ",", "\t"), key=header.count)
    rows = [row for row in csv.reader(io.StringIO(text), delimiter=delimiter) if any(cell.strip() for cell in row)]
    return rows, delimiter != ","


def _read_configurations(document, path):
    """{name: configuration} from a table: first column 'name', then 'Object.parameter' columns and optionally 'suppressed'."""
    if not isinstance(path, str) or not Path(path).is_absolute() or Path(path).suffix.lower() not in (".csv", ".xlsx"):
        raise BridgeError("invalid_arguments", "path must be an absolute .csv or .xlsx file")
    source = Path(path)
    if not source.is_file() or not 0 < source.stat().st_size <= 1024 * 1024:
        raise BridgeError("invalid_arguments", "The table must be a nonempty file of at most 1 MiB")
    rows, decimal_comma = _xlsx_rows(source) if source.suffix.lower() == ".xlsx" else _csv_rows(source)
    if len(rows) < 2:
        raise BridgeError("invalid_arguments", "The table needs a header row and at least one configuration row")
    if len(rows) - 1 > MAX_CONFIGURATIONS:
        raise BridgeError("limit_exceeded", f"At most {MAX_CONFIGURATIONS} configurations")
    header = [cell.strip() for cell in rows[0]]
    while header and not header[-1]:
        header.pop()
    if len(header) < 2 or header[0].lower() not in ("name", "configuration") or len(set(header)) != len(header):
        raise BridgeError("invalid_arguments", "The first column must be 'name', followed by unique 'Object.parameter' "
                          "columns and optionally 'suppressed'")
    result = {}
    for number, row in enumerate(rows[1:], 2):
        cells = [cell.strip() for cell in row] + [""] * (len(header) - len(row))
        if any(cells[len(header):]):
            raise BridgeError("invalid_arguments", f"Row {number} has more cells than the header")
        name = _configuration_name(cells[0])
        if name in result:
            raise BridgeError("invalid_arguments", f"Row {number}: configuration '{name}' occurs twice")
        values, suppressed = {}, []
        for column, text in zip(header[1:], cells[1:]):
            if column.lower() == "suppressed":
                suppressed = [item for item in re.split(r"[\s|;,]+", text) if item]
            elif text:
                if decimal_comma:
                    text = re.sub(r"^([-+]?\d+),(\d+)(?=\s*[^\d,]*$)", r"\1.\2", text)
                values[column] = text
        try:
            result[name] = _new_configuration(document, values, suppressed)
        except BridgeError as error:
            raise BridgeError(error.code, f"Row {number} ('{name}'): {error}", error.references) from error
    return result


# --- export ----------------------------------------------------------------------------------------------------------------

def _export_objects(document):
    bodies = [obj.Name for obj in document.Objects if obj.TypeId == "PartDesign::Body" and has_shape(obj) and obj.Shape.Solids]
    if bodies:
        return bodies
    return [obj.Name for obj in document.Objects
            if obj.isDerivedFrom("Part::Feature") and not obj.isDerivedFrom("PartDesign::Feature") and has_shape(obj)
            and obj.Shape.Solids and not any(user.isDerivedFrom("Part::Feature") for user in obj.InList)]


def _export_snapshot(document, obj_names):
    """Copies of the current shapes in global coordinates with label and color."""
    from freecad_ai_bridge.geometry_ops import _shape

    result = []
    for name in obj_names:
        _, obj, shape = _shape(document.Name, name)
        view = obj.ViewObject
        color = view.ShapeColor if view is not None and hasattr(view, "ShapeColor") else None
        result.append((obj.Name, obj.Label, shape, color))
    return result


def _write_snapshot(export_model, shapes, target, options, overwrite):
    """Export from a scratch document: exporting creates documents itself, which must not happen inside the trial transaction."""
    scratch = FreeCAD.newDocument("MCP_Configuration", hidden=True, temp=True)
    try:
        names = []
        for name, label, shape, color in shapes:
            obj = scratch.addObject("Part::Feature", name)
            obj.Label = label
            obj.Shape = shape
            if color is not None and obj.ViewObject is not None:
                obj.ViewObject.ShapeColor = color
            names.append(obj.Name)
        scratch.recompute()
        return export_model(scratch.Name, names, target, options, overwrite)
    finally:
        FreeCAD.closeDocument(scratch.Name)


def export_configurations(doc_name: str, directory: str, format: str, name: str = None, obj_names: list = None,
                          overwrite: bool = False, step_schema: str = "AP214") -> dict:
    """One STEP or STL file per configuration; each is built in a transaction that is aborted again, then written."""
    from freecad_ai_bridge import approval
    from freecad_ai_bridge.exchange_ops import export_model

    document = _document(doc_name)
    data = _load(document)
    if format not in ("step", "stl"):
        raise BridgeError("invalid_arguments", "format must be step or stl")
    if not isinstance(directory, str) or not Path(directory).is_absolute() or not Path(directory).is_dir():
        raise BridgeError("invalid_arguments", "directory must be an existing absolute directory")
    if name is not None:
        _configuration(data, name)
    names = [name] if name is not None else list(data["configurations"])
    if not names:
        raise BridgeError("configuration_not_found", "The document has no configurations")
    obj_names = _export_objects(document) if obj_names is None else obj_names
    if not obj_names:
        raise BridgeError("invalid_arguments", "No solid object to export; name them in obj_names")
    for obj_name in obj_names:
        _object(doc_name, obj_name)
    options = {"format": format, "step_schema": step_schema} if format == "step" else {"format": format, "encoding": "binary"}
    targets = {item: Path(directory) / f"{document.Name}_{item}.{format}" for item in names}
    existing = [str(path) for path in targets.values() if path.exists()]
    if existing and not overwrite:
        raise BridgeError("file_exists", f"Existing output requires overwrite=true: {', '.join(existing[:5])}")
    if existing and approval.mode() != "off":
        approval.require(f"Overwrite existing files: {', '.join(existing[:5])}")
    _no_open_transaction(document)
    document.recompute()
    before = _solids(document)
    files, warnings = [], []
    for item, target in targets.items():
        cancel.checkpoint(done=[entry["file_name"] for entry in files if "file_name" in entry])  # written files stay
        def change(item=item):
            _apply(document, data, item)
            return _export_snapshot(document, obj_names), _solids(document)

        snapshot, error = _rolled_back(document, "MCP: export_configurations", change)
        if error is None:
            shapes, volumes = snapshot
            try:
                written = _write_snapshot(export_model, shapes, str(target), options, overwrite)
                files.append({"configuration": item, "file_name": written["file_name"], "bytes": written["bytes"],
                              "volumes_mm3": volumes})
                continue
            except BridgeError as failure:
                error = {"code": failure.code, "message": str(failure)}
        files.append({"configuration": item, "error": error})
    restored = _unchanged(document, before)
    failed = [entry["configuration"] for entry in files if "error" in entry]
    if failed:
        warnings.append(f"Not exported: {', '.join(failed)}; see files[].error.")
    if not restored:
        warnings.append("The model differs from its state before the export; check it before continuing.")
    return {"reference": {"document": document.Name}, "action": "export", "format": format, "objects": list(obj_names),
            "files": files, "restored": restored, "warnings": warnings}


# --- parameter overview ----------------------------------------------------------------------------------------------------

def _consumers(document):
    """(object, property path or cell, expression) of every expression and spreadsheet formula."""
    result = []
    for obj in document.Objects:
        for path, expression in getattr(obj, "ExpressionEngine", None) or []:
            result.append((obj, path.lstrip("."), expression))
        if obj.TypeId == "Spreadsheet::Sheet":
            for cell in obj.getUsedCells():
                content = obj.getContents(cell)
                if content.startswith("=") and not _CONSTANT.fullmatch(content):
                    result.append((obj, cell, content))
    return result


def _used_by(consumers, owner, names, local=()):
    """names: parameter spellings behind 'Object.'; local: spellings usable without prefix inside the owner."""
    qualified = [re.compile(rf"(?<![\w.])(?:{re.escape(owner.Name)}|<<{re.escape(owner.Label)}>>)\.{re.escape(name)}(?![\w])")
                 for name in names]
    bare = [re.compile(rf"(?<![\w.>])\.?{re.escape(name)}(?![\w.(])") for name in local]
    return [{"object": obj.Name, "property": path, "expression": expression} for obj, path, expression in consumers
            if any(pattern.search(expression) for pattern in qualified)
            or (obj is owner and path not in local and any(pattern.search(expression) for pattern in bare))]


def _entry(identifier, kind, obj, kind_of_value, value, unit, expression, used):
    return {"id": identifier, "kind": kind, "object": obj.Name, "type": kind_of_value, "value": value, "unit": unit,
            "expression": expression, "used_by": used[:16], "used_by_count": len(used)}


def _constraint_expression(obj, index, name):
    paths = {f"Constraints[{index}]"} | ({f"Constraints.{name}"} if name else set())
    return next((expression for path, expression in obj.ExpressionEngine if path.lstrip(".") in paths), None)


def list_parameters(doc_name: str) -> dict:
    """VarSet variables, spreadsheet aliases, dimensional sketch constraints and main feature dimensions of a document."""
    document = _document(doc_name)
    consumers = _consumers(document)
    ranges = _load(document)["ranges"]
    entries = []
    for obj in document.Objects:
        if obj.TypeId == "App::VarSet":
            own = {path.lstrip("."): expression for path, expression in obj.ExpressionEngine}
            for name in _varset_variable_names(obj):
                kind = obj.getTypeIdOfProperty(name)
                entry = _entry(f"{obj.Name}.{name}", "variable", obj, _VARSET_SHORT[kind], _current("varset", obj, name),
                               _unit(getattr(obj, name)) if kind in _QUANTITIES else None, own.get(name),
                               _used_by(consumers, obj, [name], [name]))
                entry.update(ranges.get(entry["id"], {}))
                entries.append(entry)
        elif obj.TypeId == "Spreadsheet::Sheet":
            for alias, cell in sorted(_aliases(obj).items()):
                content = obj.getContents(cell)
                try:
                    value = obj.get(cell)
                except ValueError:
                    value = None
                unit = None
                if hasattr(value, "Value"):
                    value, unit = float(value.Value), _unit(value)
                elif not isinstance(value, (bool, int, float, str, type(None))):
                    value = str(value)
                entry = _entry(f"{obj.Name}.{alias}", "cell", obj, "cell", value, unit,
                               content if _driven("cell", obj, cell) else None,
                               _used_by(consumers, obj, [alias, cell], [alias, cell]))
                entry["cell"] = cell
                entries.append(entry)
        elif obj.isDerivedFrom("Sketcher::SketchObject"):
            for index, constraint in enumerate(obj.Constraints):
                kind = _DIMENSIONAL.get(constraint.Type)
                if kind is None:
                    continue
                name = constraint.Name
                value = math.degrees(constraint.Value) if kind == "angle" else float(constraint.Value)
                spellings = [f"Constraints.{name}"] if name else []
                entry = _entry(f"{obj.Name}.Constraints.{name}" if name else f"{obj.Name}.Constraints[{index}]", "constraint", obj,
                               constraint.Type, value, "deg" if kind == "angle" else "mm",
                               _constraint_expression(obj, index, name),
                               _used_by(consumers, obj, spellings, spellings))
                entry.update(index=index, name=name or None, driving=bool(constraint.Driving))
                entries.append(entry)
        elif obj.isDerivedFrom("Part::Feature"):  # PartDesign features and Part primitives
            own = {path.lstrip("."): expression for path, expression in obj.ExpressionEngine}
            for name in _FEATURE_DIMENSIONS:
                if name not in obj.PropertiesList or obj.getTypeIdOfProperty(name) not in _PROPERTY_KINDS \
                        or {"Hidden", "ReadOnly"} & set(obj.getEditorMode(name)):
                    continue
                value = getattr(obj, name)
                unit = _unit(value) if hasattr(value, "Value") else None
                entry = _entry(f"{obj.Name}.{name}", "property", obj, _PROPERTY_KINDS[obj.getTypeIdOfProperty(name)],
                               float(value.Value) if hasattr(value, "Value") else value, unit, own.get(name),
                               _used_by(consumers, obj, [name], [name]))
                entries.append(entry)
    warnings = [] if len(entries) <= MAX_LISTED else [f"Only the first {MAX_LISTED} of {len(entries)} values are listed."]
    return {"reference": {"document": document.Name}, "total": len(entries), "parameters": entries[:MAX_LISTED],
            "warnings": warnings}


# --- promote and ranges ----------------------------------------------------------------------------------------------------

def _promotion_source(document, item):
    """(object, expression target path, variable kind, value) of one constraint or property to promote."""
    obj = _object(document.Name, item["object"])
    constraint, prop = item.get("constraint"), item.get("property")
    if (constraint is None) == (prop is None):
        raise BridgeError("invalid_arguments", "Each item needs exactly one of constraint or property")
    if constraint is not None:
        if not obj.isDerivedFrom("Sketcher::SketchObject"):
            raise BridgeError("invalid_arguments", f"'{obj.Name}' is not a sketch", [_reference(obj)])
        constraints = obj.Constraints
        if isinstance(constraint, int):
            index = constraint if 0 <= constraint < len(constraints) else None
        else:
            index = next((i for i, value in enumerate(constraints) if value.Name == constraint), None)
        if index is None:
            raise BridgeError("property_not_found", f"'{obj.Name}' has no constraint {constraint!r}", [_reference(obj)])
        found = constraints[index]
        kind = _DIMENSIONAL.get(found.Type)
        if kind is None or not found.Driving:
            raise BridgeError("invalid_arguments", f"Constraint {constraint!r} is not a driving dimension", [_reference(obj)])
        if _constraint_expression(obj, index, found.Name) is not None:
            raise BridgeError("expression_driven", f"Constraint {constraint!r} already has an expression", [_reference(obj)])
        value = math.degrees(found.Value) if kind == "angle" else float(found.Value)
        return obj, f"Constraints[{index}]", kind, value
    if prop not in obj.PropertiesList:
        raise BridgeError("property_not_found", f"'{obj.Name}' has no property '{prop}'", [_reference(obj)])
    kind = _PROPERTY_KINDS.get(obj.getTypeIdOfProperty(prop))
    if kind is None:
        raise BridgeError("unsupported_property", f"'{obj.Name}.{prop}' is not a number, quantity or boolean", [_reference(obj)])
    if "ReadOnly" in obj.getEditorMode(prop) or "ReadOnly" in obj.getPropertyStatus(prop):
        raise BridgeError("property_read_only", f"'{obj.Name}.{prop}' is read-only", [_reference(obj)])
    if prop in {path.lstrip(".") for path, _ in obj.ExpressionEngine}:
        raise BridgeError("expression_driven", f"'{obj.Name}.{prop}' already has an expression", [_reference(obj)])
    value = getattr(obj, prop)
    return obj, prop, kind, value.Value if hasattr(value, "Value") else value


def _promote(document, items, varset_name):
    if not isinstance(items, list) or not 1 <= len(items) <= 64:
        raise BridgeError("invalid_arguments", "items must contain 1..64 entries")
    if not isinstance(varset_name, str) or not _PROPERTY_NAME.fullmatch(varset_name):
        raise BridgeError("invalid_arguments", "varset must match [A-Za-z_][A-Za-z0-9_]*")
    varset = document.getObject(varset_name)
    if varset is not None and varset.TypeId != "App::VarSet":
        raise BridgeError("object_exists", f"'{varset_name}' exists and is not a VarSet", [_reference(varset)])
    _validate_document(document)
    before = _solids(document)
    if varset is None:
        varset = document.addObject("App::VarSet", varset_name)
    promoted = []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"object", "constraint", "property", "variable"} \
                or not {"object", "variable"} <= set(item):
            raise BridgeError("invalid_arguments", "Each item takes object, variable and constraint or property")
        variable = item["variable"]
        if not isinstance(variable, str) or not _PROPERTY_NAME.fullmatch(variable) or len(variable) > 128:
            raise BridgeError("invalid_arguments", "variable must match [A-Za-z_][A-Za-z0-9_]*")
        obj, path, kind, value = _promotion_source(document, item)
        # Lengths cannot be negative in FreeCAD: the variable holds the magnitude and the expression carries the sign.
        negative = kind in ("length", "angle") and value < 0
        magnitude = abs(value) if negative else value
        reused = variable in varset.PropertiesList
        if reused:
            if variable not in _varset_variable_names(varset) or varset.getTypeIdOfProperty(variable) != _VARSET_TYPES[kind] \
                    or abs(float(_current("varset", varset, variable)) - float(magnitude)) > 1e-9:
                raise BridgeError("property_exists", f"'{varset.Name}.{variable}' exists with another type or value",
                                  [_reference(varset)])
        else:
            varset.addProperty(_VARSET_TYPES[kind], variable, "Variables", f"Promoted from {obj.Name}.{path}")
            setattr(varset, variable, magnitude)
        expression = f"{'-' if negative else ''}{varset.Name}.{variable}"
        obj.setExpression(path, expression)
        promoted.append({"object": obj.Name, "target": path, "variable": f"{varset.Name}.{variable}", "type": kind,
                         "value": magnitude, "expression": expression, "shared": reused})
    document.recompute()
    _check_model(document, before)
    if not _unchanged(document, before):
        raise BridgeError("recompute_failed", "Promoting changed the geometry; rolled back")
    return {"reference": {"document": document.Name}, "action": "promote", "varset": varset.Name, "promoted": promoted}


def _set_ranges(document, ranges):
    if not isinstance(ranges, list) or not 1 <= len(ranges) <= 64:
        raise BridgeError("invalid_arguments", "ranges must contain 1..64 entries")
    data = _load(document)
    changed, warnings = [], []
    for item in ranges:
        if not isinstance(item, dict) or "parameter" not in item or set(item) - {"parameter", "min", "max"}:
            raise BridgeError("invalid_arguments", "Each range takes parameter, min and max")
        key, low, high = item["parameter"], item.get("min"), item.get("max")
        kind, obj, name = _resolve(document, key)
        if kind != "varset" or _VARSET_SHORT[obj.getTypeIdOfProperty(name)] not in _RANGE_KINDS:
            raise BridgeError("invalid_arguments", f"Ranges are only for numeric VarSet variables, not '{key}'", [_reference(obj)])
        for bound in (low, high):
            if bound is not None and (isinstance(bound, bool) or not isinstance(bound, (int, float)) or not math.isfinite(bound)):
                raise BridgeError("invalid_arguments", "min and max must be finite numbers (mm, deg)")
        if low is not None and high is not None and low > high:
            raise BridgeError("invalid_arguments", f"min exceeds max for '{key}'")
        if low is None and high is None:
            data["ranges"].pop(key, None)
        else:
            data["ranges"][key] = {bound: value for bound, value in (("min", low), ("max", high)) if value is not None}
            warnings += [f"Current value {message}" for message in
                         _range_violations(document, {key: _current(kind, obj, name)}, data["ranges"])]
        changed.append(key)
    _save(document, data)
    return {"reference": {"document": document.Name}, "action": "set_range", "changed": changed, "ranges": data["ranges"],
            "warnings": warnings}


def manage_parameters(doc_name: str, action: str, items: list = None, ranges: list = None, varset: str = "Variables") -> dict:
    """promote or set_range; one undoable step, rolled back on failure."""
    document = _document(doc_name)
    if action == "promote":
        return _promote(document, items, varset)
    if action == "set_range":
        return _set_ranges(document, ranges)
    raise BridgeError("invalid_arguments", "action must be promote or set_range")


def check_parameter_ranges(doc_name: str) -> dict:
    """Try both ends of every stored range, one variable at a time; the model is restored after every trial."""
    document = _document(doc_name)
    ranges = _load(document)["ranges"]
    if not ranges:
        raise BridgeError("invalid_arguments", "No ranges stored; use manage_parameters set_range first")
    _no_open_transaction(document)
    document.recompute()
    _validate_document(document)
    before = _solids(document)
    checks = []
    for key, limits in ranges.items():
        for bound in ("min", "max"):
            if bound not in limits:
                continue

            cancel.checkpoint(done=len(checks))
            def change(key=key, value=limits[bound]):
                kind, obj, name = _resolve(document, key)
                if _VARSET_SHORT[obj.getTypeIdOfProperty(name)] == "integer":
                    value = int(value)
                _assign(kind, obj, name, value, key)
                document.recompute()
                _check_model(document, before)
                return _solids(document)

            volumes, error = _rolled_back(document, "MCP: check_ranges", change)
            entry = {"parameter": key, "bound": bound, "value": limits[bound], "ok": error is None}
            entry.update({"volumes_mm3": volumes} if error is None else {"error": error})
            checks.append(entry)
    restored = _unchanged(document, before) and not any("Invalid" in obj.State for obj in document.Objects)
    failed = sum(1 for entry in checks if not entry["ok"])
    warnings = [] if restored else ["The model differs from its state before the check; inspect it before continuing."]
    if failed:
        warnings.append(f"{failed} of {len(checks)} range ends fail; see checks[].error.")
    return {"reference": {"document": document.Name}, "action": "check_ranges", "checks": checks, "failed": failed,
            "restored": restored, "warnings": warnings}
