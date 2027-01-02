"""MCP tool annotations (title and behaviour hints) derived centrally from the tool name and signature.

Rules (hints only, never enforcement):
- readOnlyHint: tool is in READ_ONLY_TOOLS (explicit list) or has a read prefix (get_, list_, inspect_, ...).
- destructiveHint (only meaningful for non-read-only tools): deletes or removes data, discards unsaved changes,
  replaces files (tool has an ``overwrite`` or ``discard_changes`` parameter, or writes a file in place), reverts
  history, or runs free code. Creating and editing objects is not marked destructive.
- idempotentHint: read-only tools, set_* tools and a few explicit state setters; repeating the call with the same
  arguments has no further effect.
- openWorldHint: false for everything except execute_python (arbitrary code can reach outside FreeCAD).
"""

import inspect

from mcp.types import ToolAnnotations

READ_ONLY_TOOLS = frozenset({
    "assembly_check_collisions", "assembly_get_bom", "assembly_inspect",
    "bim_inspect", "bim_inspect_ifc", "bim_quantities",
    "cam_analyze_gcode", "cam_check", "cam_inspect",
    "capture_view", "compare_document_state", "check_interference", "draft_inspect",
    "fem_check", "fem_get_results", "fem_inspect", "fem_mesh_info", "fem_show_results", "fem_solve_status",
    "gear_check", "gear_design", "spring_design", "seal_design", "valve_design", "motor_data", "crank_design", "camshaft_design", "piston_valve_check", "cabinet_design", "cabinet_check", "stair_design", "timber_check", "steel_check", "print_check", "laser_check", "shaft_design", "bearing_select", "shaft_check",
    "get_activity_log", "get_console_log", "get_capabilities", "get_dependencies", "get_document_locks", "get_expressions",
    "get_job", "get_mass_properties", "get_properties", "get_skill", "get_status", "get_view_state",
    "inspect_document", "inspect_object", "inspect_varset", "lint_document", "list_objects", "list_objects_page",
    "list_subelements", "measure", "measure_angle", "measure_distance", "mesh_inspect",
    "part_validate", "preview_delete", "procurement_check_bom", "procurement_summarize_bom",
    "read_spreadsheet", "resolve_reference", "resolve_subelement", "screenshot", "sketch_info",
    "techdraw_inspect_page", "techdraw_list_geometry", "techdraw_list_templates",
})

DESTRUCTIVE_TOOLS = frozenset({
    "delete_object", "delete_objects", "cam_delete", "edit_varset", "remove_properties", "sketch_delete_constraint",
    "sketch_delete_external", "sketch_delete_geometry", "close_document", "close_document_safe", "undo", "redo",
    "execute_python", "save_document", "save_document_safe",
    "export_step", "export_stl", "export_obj",  # legacy exporters write the given path in place
    "exchange_export", "bim_export_ifc", "assembly_export_bom", "cam_export_gcode", "techdraw_export_page",
    "fem_cancel_solve", "cancel_job", "execute_batch", "start_batch_job",  # batches may contain delete_object steps
})

IDEMPOTENT_TOOLS = frozenset({
    "activate_document", "connect", "fit_view", "highlight_subelements", "select_subelement",
    "recompute_document", "open_document", "claim_document", "release_document",
})

ACRONYMS = {"bom": "BOM", "ifc": "IFC", "stl": "STL", "obj": "OBJ", "step": "STEP", "cam": "CAM", "fem": "FEM",
            "bim": "BIM", "2d": "2D", "gcode": "G-code", "id": "ID", "pdf": "PDF", "svg": "SVG", "3mf": "3MF",
            "iges": "IGES", "varset": "VarSet", "techdraw": "TechDraw", "partdesign": "PartDesign"}


def tool_title(name):
    words = name.split("_")
    text = " ".join(ACRONYMS.get(word, word) for word in words)
    return text[0].upper() + text[1:]


def tool_annotations(name, function=None):
    parameters = set(inspect.signature(function).parameters) if function is not None else set()
    read_only = name in READ_ONLY_TOOLS
    destructive = (not read_only) and (name in DESTRUCTIVE_TOOLS or bool({"overwrite", "discard_changes"} & parameters))
    idempotent = read_only or name.startswith("set_") or name in IDEMPOTENT_TOOLS
    return ToolAnnotations(
        title=tool_title(name),
        readOnlyHint=read_only,
        destructiveHint=destructive,
        idempotentHint=idempotent,
        openWorldHint=name == "execute_python",
    )
