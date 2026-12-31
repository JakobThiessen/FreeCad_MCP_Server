"""MCP tools: named configurations and parameter management."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from freecad_mcp.app import InternalName, _call, mcp
from freecad_mcp.contracts import ContractResponse, success

ParameterKey = Annotated[str, Field(strict=True, min_length=3, max_length=200, pattern=r"^[^.\s]+\..+$")]
VariableName = Annotated[str, Field(strict=True, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=128)]


def _only(action: str, given: dict, allowed: tuple) -> None:
    extra = sorted(name for name, value in given.items() if value not in (None, False) and name not in allowed)
    if extra:
        raise ValueError(f"action '{action}' does not take {', '.join(extra)}")


@mcp.tool()
def manage_configurations(
    doc_name: InternalName,
    action: Annotated[Literal["list", "save", "apply", "delete", "export", "import_table"], Field(
        description="save, apply, delete and import_table change the document (one undoable step each); list (default) and export do not.")] = "list",
    name: Annotated[str | None, Field(min_length=1, max_length=64, description=(
        "Configuration name (letters, digits, space, _ . + -). Required for save, apply, delete; optional for export "
        "(default: every configuration)."))] = None,
    values: Annotated[dict[str, float | int | bool | str] | None, Field(max_length=256, description=(
        "save only: {'Object.parameter': value} with a VarSet variable, spreadsheet alias or cell address; quantities take a "
        "number in mm/deg or text such as '2 in'. Omit to store the current values of all driving parameters."))] = None,
    suppressed: Annotated[list[InternalName] | None, Field(max_length=100, description=(
        "save only: PartDesign features suppressed in this configuration ([] = none). Omit to store the features suppressed now."))] = None,
    overwrite: Annotated[bool, Field(strict=True, description="save/import_table: replace configurations of the same name; export: replace existing files.")] = False,
    path: Annotated[str | None, Field(min_length=1, description=(
        "import_table only: absolute .csv or .xlsx file (first sheet). First column 'name', further columns 'Object.parameter', "
        "optional column 'suppressed' with feature names separated by spaces; empty cells are left out."))] = None,
    directory: Annotated[str | None, Field(min_length=1, description="export only: existing absolute directory; files are named <Document>_<configuration>.<format>.")] = None,
    format: Annotated[Literal["step", "stl"] | None, Field(description="export only: step or stl (binary).")] = None,
    obj_names: Annotated[list[InternalName] | None, Field(min_length=1, max_length=100, description=(
        "export only: objects to export; default all PartDesign bodies, else all stand-alone solids."))] = None,
    step_schema: Annotated[Literal["AP214", "AP242"] | None, Field(description="export to step only; default AP214.")] = None,
) -> ContractResponse:
    """Design variants stored in the document: named sets of VarSet/spreadsheet values plus suppressed PartDesign features.

    save stores (overwrite=true to replace), list shows them with 'active' = the model matches now, apply switches the model
    (recompute and check, rolled back on failure), delete removes one, export writes one STEP/STL file per configuration and
    restores the current state, import_table creates them from a table. A feature that any configuration suppresses is
    unsuppressed by applying a configuration that does not list it. Values must respect manage_parameters set_range.
    Errors: configuration_not_found, configuration_exists, range_violation, expression_driven, property_not_found,
    recompute_failed, file_exists, unsupported_feature, invalid_arguments.
    """
    given = {"name": name, "values": values, "suppressed": suppressed, "overwrite": overwrite, "path": path,
             "directory": directory, "format": format, "obj_names": obj_names, "step_schema": step_schema}
    allowed = {"save": ("name", "values", "suppressed", "overwrite"), "list": (), "apply": ("name",), "delete": ("name",),
               "export": ("name", "directory", "format", "obj_names", "step_schema", "overwrite"),
               "import_table": ("path", "overwrite")}
    _only(action, given, allowed[action])
    if action == "list":
        data = _call("freecad_ai_bridge.parameter_ops", "list_configurations", doc_name=doc_name)
    elif action == "export":
        if directory is None or format is None:
            raise ValueError("action 'export' needs directory and format")
        data = _call("freecad_ai_bridge.parameter_ops", "export_configurations", doc_name=doc_name, directory=directory,
                     format=format, name=name, obj_names=obj_names, overwrite=overwrite, step_schema=step_schema)
    else:
        required = "path" if action == "import_table" else "name"
        if given[required] is None:
            raise ValueError(f"action '{action}' needs {required}")
        data = _call("freecad_ai_bridge.parameter_ops", "manage_configurations", doc_name=doc_name, action=action, name=name,
                     values=values, suppressed=suppressed, overwrite=overwrite, path=path)
    return success(data, doc_name)


class PromoteItem(BaseModel):
    """One fixed value to turn into a variable: a sketch constraint or an object property."""

    model_config = ConfigDict(extra="forbid", strict=True)
    object: InternalName
    constraint: Annotated[str | int | None, Field(description="Sketch constraint name or zero-based index (dimensional and driving).")] = None
    property: Annotated[str | None, Field(min_length=1, max_length=128, description="Numeric or boolean property, e.g. Length of a Pad.")] = None
    variable: Annotated[VariableName, Field(description="New variable name; an existing one with the same type and value is shared.")]


class ParameterRange(BaseModel):
    """Allowed interval of one numeric VarSet variable; both bounds omitted removes the range."""

    model_config = ConfigDict(extra="forbid", strict=True)
    parameter: Annotated[ParameterKey, Field(description="'VarSet.variable'.")]
    min: Annotated[float | None, Field(allow_inf_nan=False, description="Smallest allowed value in mm/deg (or plain number).")] = None
    max: Annotated[float | None, Field(allow_inf_nan=False, description="Largest allowed value in mm/deg (or plain number).")] = None


@mcp.tool()
def manage_parameters(
    doc_name: InternalName,
    action: Annotated[Literal["list", "promote", "set_range", "check_ranges"], Field(
        description="promote and set_range change the document (one undoable step each); list (default) and check_ranges do not.")] = "list",
    items: Annotated[list[PromoteItem] | None, Field(min_length=1, max_length=64, description="promote only: values to turn into variables.")] = None,
    ranges: Annotated[list[ParameterRange] | None, Field(min_length=1, max_length=64, description="set_range only: ranges to store or remove.")] = None,
    varset: Annotated[VariableName | None, Field(description="promote only: VarSet for the new variables, created if missing; default Variables.")] = None,
) -> ContractResponse:
    """Overview and management of the values that drive a model.

    list: VarSet variables (with min/max), spreadsheet aliases, dimensional sketch constraints and main feature dimensions
    with value, unit, expression and used_by. promote: turn a named or numbered constraint or a feature property into a VarSet
    variable bound by expression; the geometry must stay the same. set_range: allowed interval per variable, stored in the
    document and enforced by edit_varset and configuration apply. check_ranges: try each end of each range alone, recompute,
    report failures and restore. Errors: property_not_found, property_exists, expression_driven, unsupported_property,
    range_violation, recompute_failed, invalid_arguments.
    """
    allowed = {"list": (), "promote": ("items", "varset"), "set_range": ("ranges",), "check_ranges": ()}
    _only(action, {"items": items, "ranges": ranges, "varset": varset}, allowed[action])
    if action == "list":
        data = _call("freecad_ai_bridge.parameter_ops", "list_parameters", doc_name=doc_name)
    elif action == "check_ranges":
        data = _call("freecad_ai_bridge.parameter_ops", "check_parameter_ranges", doc_name=doc_name)
    else:
        if (items if action == "promote" else ranges) is None:
            raise ValueError(f"action '{action}' needs {'items' if action == 'promote' else 'ranges'}")
        data = _call("freecad_ai_bridge.parameter_ops", "manage_parameters", doc_name=doc_name, action=action,
                     items=[item.model_dump(exclude_none=True) for item in items] if items is not None else None,
                     ranges=[item.model_dump(exclude_none=True) for item in ranges] if ranges is not None else None,
                     varset=varset)
    return success(data, doc_name)
