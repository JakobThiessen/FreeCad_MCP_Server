"""How often does find_tools put the wanted tool in its first 1 / 5 matches? Offline, no FreeCAD, no language model.

    python scripts/measure_tool_search.py [--misses]

The task sentences are fixed below (written before the search was tuned, in everyday words rather than tool names).
"dev" was used while tuning; "check" was not looked at then and shows whether a change generalizes.
"""

import os
import sys
from pathlib import Path

os.environ["FREECAD_MCP_TOOLSETS"] = "all,bim,fem,procurement,cam,sheetmetal,coordination,gear,drivetrain,laser,printing,steelwork,carpentry,woodwork,engine,emotor,valve,springs"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from freecad_mcp import server  # noqa: E402 - the toolsets must be set first
from freecad_mcp.schema import match_tools  # noqa: E402

# (words of the task, tool names that solve it)
DEV = [
    ("make a new empty file", "create_document"),
    ("drill a ring of holes", "partdesign_hole partdesign_hole_pattern partdesign_polar_pattern"),
    ("round off sharp edges", "partdesign_fillet part_fillet"),
    ("bevel an edge", "partdesign_chamfer part_chamfer"),
    ("cut one solid out of another", "boolean_cut"),
    ("merge two bodies into one", "boolean_fuse"),
    ("hollow out a box leaving thin walls", "partdesign_thickness partdesign_enclosure"),
    ("how heavy is this part", "get_mass_properties"),
    ("distance between two faces", "measure_distance measure"),
    ("do two parts overlap", "check_interference assembly_check_collisions"),
    ("save a picture of the model", "screenshot capture_view"),
    ("export for 3d printing", "export_stl exchange_export"),
    ("write a step file", "export_step exchange_export"),
    ("drawing sheet with title block", "techdraw_create_page"),
    ("add a measurement to the drawing", "techdraw_create_dimension"),
    ("save the drawing as pdf", "techdraw_export_page"),
    ("connect two parts with a hinge", "assembly_create_joint"),
    ("parts list of the assembly", "assembly_create_bom assembly_get_bom"),
    ("stress analysis of a bracket", "fem_create_analysis"),
    ("fix a face so it cannot move", "fem_add_constraint"),
    ("generate g-code for the mill", "cam_export_gcode"),
    ("define the milling cutter", "cam_create_tool_controller"),
    ("add a wall to the house", "bim_create_wall"),
    ("put a window into a wall", "bim_create_opening"),
    ("bend a metal flange", "sheetmetal_add_flange"),
    ("unfold the sheet metal part", "sheetmetal_unfold"),
    ("named variables for dimensions", "create_varset create_spreadsheet edit_varset"),
    ("take back the last change", "undo"),
    ("engrave lettering on a surface", "part_shapestring"),
    ("thread on a shaft", "partdesign_external_thread"),
]
CHECK = [
    ("start a fresh project", "create_document"),
    ("extrude a sketch into a solid", "partdesign_pad part_extrude"),
    ("remove material with a pocket", "partdesign_pocket"),
    ("turn a profile around an axis", "partdesign_revolution part_revolve"),
    ("copy a feature mirrored to the other side", "partdesign_mirrored mirror_object"),
    ("repeat a feature in a row", "partdesign_linear_pattern"),
    ("draw a rectangle in a sketch", "sketch_add_rectangle sketch_add_profile"),
    ("make the line horizontal", "sketch_constrain_horizontal"),
    ("set the radius of the circle", "sketch_constrain_radius sketch_constrain_diameter"),
    ("change the length of a box", "set_properties partdesign_edit_feature"),
    ("paint the part red", "set_color"),
    ("hide an object", "set_visibility"),
    ("look from the top", "set_view"),
    ("move a part to a position", "set_placement move_object"),
    ("section view in the drawing", "techdraw_create_section"),
    ("enlarge a small area of the drawing", "techdraw_create_detail"),
    ("item numbers bubbles on the drawing", "techdraw_create_balloons"),
    ("exploded view of the assembly", "assembly_create_exploded_view"),
    ("insert a component into the assembly", "assembly_add_component"),
    ("mesh for finite elements", "fem_create_mesh"),
    ("run the solver", "fem_solve"),
    ("maximum von mises result", "fem_get_results"),
    ("pocket milling operation", "cam_create_operation"),
    ("define the raw stock for machining", "cam_create_job cam_edit_job"),
    ("export the building as ifc", "bim_export_ifc exchange_export"),
    ("staircase between floors", "bim_create_stairs"),
    ("open an existing file", "open_document"),
    ("import a step model", "import_step exchange_import"),
    ("smooth surface between curves", "part_surface part_loft"),
    ("weld symbol", "techdraw_create_leader techdraw_create_annotation"),
]


def measure(tasks, tools, show=False):
    first = five = 0
    for words, wanted in tasks:
        wanted = set(wanted.split())
        missing = wanted - {tool.name for tool in tools}
        if missing == wanted:
            raise SystemExit(f"no such tool: {sorted(missing)}")
        found = [tool.name for tool in match_tools(tools, words, 5)[0]]
        first += bool(found[:1] and found[0] in wanted)
        hit = bool(wanted & set(found))
        five += hit
        if show and not hit:
            print(f"  miss: {words!r} -> {found}")
    return first, five


def main():
    tools = server.mcp.offered_tools()
    for label, tasks in (("dev", DEV), ("check", CHECK)):
        first, five = measure(tasks, tools, "--misses" in sys.argv and label == "dev")
        print(f"{label}: first place {first}/{len(tasks)}, in the first five {five}/{len(tasks)}")


if __name__ == "__main__":
    main()
