"""Shared pieces of the machine element toolsets (drivetrain, springs and seals, valve, motor mount, engine).

Every solid they create is a plain Part feature that stores what it is (MCPData) and how it was built (a "mech" recipe),
so part_regenerate rebuilds it with changed values.
"""

import importlib
import json
import math

import FreeCAD

from freecad_ai_bridge import recipes
from freecad_ai_bridge.contracts import BridgeError

PROPERTY = "MCPData"
Z = FreeCAD.Vector(0, 0, 1)
ORIGIN = FreeCAD.Vector(0, 0, 0)


def fail(message, code="invalid_arguments", doc=None, obj=None):
    reference = [] if doc is None else [{"document": doc.Name, **({"object": obj.Name} if obj is not None else {})}]
    return BridgeError(code, message, reference)


def calculate(function, *arguments, **keywords):
    """Run a calculation and report its ValueError as invalid arguments."""
    try:
        return function(*arguments, **keywords)
    except ValueError as error:
        raise BridgeError("invalid_arguments", str(error)) from error


def number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise fail(f"{name} must be a number within {low:g}..{high:g}")
    return float(value)


def placement(position, direction=None, angle=0.0):
    axis = FreeCAD.Vector(*(direction or [0, 0, 1]))
    if axis.Length < 1e-9:
        raise fail("direction must not be zero")
    return FreeCAD.Placement(FreeCAD.Vector(*(position or [0, 0, 0])),
                             FreeCAD.Rotation(Z, axis).multiply(FreeCAD.Rotation(Z, angle)))


def one_solid(shape, what):
    solids = shape.Solids
    if len(solids) != 1 or not solids[0].isValid() or solids[0].Volume <= 0:
        raise BridgeError("operation_failed", f"Could not build {what}: no single valid solid")
    return solids[0]


def feature(doc, name, label, shape, data, place=None, recipe=None):
    """A Part feature with its data; recipe = (module, function, arguments, changeable argument names)."""
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    obj.Label = label
    obj.addProperty("App::PropertyString", PROPERTY, "MCP")
    obj.setEditorMode(PROPERTY, 1)
    setattr(obj, PROPERTY, json.dumps(data))
    if place is not None:
        obj.Placement = place
    if recipe is not None:
        module, function, arguments, changeable = recipe
        recipes.record(obj, f"mech:{module}.{function}", arguments, extra={"changeable": list(changeable)})
    return obj


def lookup(doc, name, kind=None):
    """The object and its stored data; kind restricts what it must be."""
    obj = doc.getObject(name) if isinstance(name, str) else None
    if obj is None:
        raise BridgeError("object_not_found", f"Object '{name}' does not exist", [{"document": doc.Name}])
    data = json.loads(getattr(obj, PROPERTY)) if PROPERTY in obj.PropertiesList and getattr(obj, PROPERTY) else None
    if data is None or (kind and data.get("kind") != kind):
        raise fail(f"'{name}' is not a {kind or 'part'} made by this server", "precondition_failed", doc, obj)
    return obj, data


def update(obj, data):
    setattr(obj, PROPERTY, json.dumps(data))


def builder(kind):
    module, function = kind[len("mech:"):].split(".")
    return getattr(importlib.import_module(f"freecad_ai_bridge.{module}"), function)


def sheet(doc, name, label, rows):
    """A spreadsheet of text cells; rows are tuples of strings."""
    table = doc.addObject("Spreadsheet::Sheet", name)
    table.Label = label
    columns = "ABCDEFGH"
    width = max(len(row) for row in rows)
    for number_, values in enumerate(rows, 1):
        for column, value in zip(columns, values):
            if value not in ("", None):
                table.set(f"{column}{number_}", "'" + str(value))
    for index, column in enumerate(columns[:width]):
        table.setColumnWidth(column, 190 if index == 0 else 100)
    doc.recompute()
    return {"name": table.Name, "label": table.Label, "type": table.TypeId, "cell_range": f"A1:{columns[width - 1]}{len(rows)}",
            "rows": [list(row) for row in rows]}
