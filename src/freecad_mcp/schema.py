"""Parameter metadata shared by legacy MCP registrations."""

import functools
import inspect
import os
import threading
from typing import Annotated, get_args, get_origin

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.shared.exceptions import MCPError
from pydantic import Field

from freecad_mcp.annotations import tool_annotations


DESCRIPTIONS = {
    "base": "CAM operation base: list of {object: model object name, subelements: [Face<n>...]} on the job's model.",
    "doc_name": "Internal document Name, never Label/path. Omitted/null uses active document (legacy); pass explicitly.",
    "name": "Requested internal name for a new object/document; FreeCAD may uniquify it. Use the returned name.",
    "path": "File path on the FreeCAD host; FCStd/STEP/STL/OBJ as selected by this tool. File I/O is not undoable.",
    "host": "Trusted local bridge host; default IPv4 loopback. No remote security or authentication promised.",
    "port": "XML-RPC TCP port; default 9875, isolated tests may use another port.",
    "plane": "Plane XY, XZ or YZ; sketch plane is relative to its container, PartDesign mirror uses Body origin.",
    "plane_name": "Required neutral plane for draft: internal datum name or Object.FaceN in the same document.",
    "axis": "V/H/N sketch-local axes for revolution/groove; X/Y/Z Body-origin axes for polar pattern.",
    "second_angle": "Second-side rotation angle in degrees; mutually exclusive with symmetric.",
    "path_edges": "Optional ordered EdgeN names from the path object; null/empty uses the complete path object.",
    "orientation": "Pipe profile orientation: standard or frenet.",
    "transition": "Corner transition: transformed (tangent-continuous paths only), right (PartDesign) / right_corner (Part, mitre), or round.",
    "direction": "X/Y/Z Body-origin axis for linear pattern; isometric/front/back/top/bottom/left/right for set_view.",
    "view": "Optional camera preset: isometric, front, back, top, bottom, left, right; null keeps current camera.",
    "edges": "Nonempty edge list: issued {document,object,revision,subelement} selections are validated before mutation; legacy EdgeN strings (Part also 1-based integers) have no revision protection. Batch retains legacy selectors only.",
    "faces": "Nonempty face list: issued {document,object,revision,subelement} selections are validated before mutation; legacy FaceN strings have no revision protection.",
    "points": "Ordered [x,y] coordinate pairs in mm in sketch-local XY; control points for B-spline.",
    "obj_names": "Internal object Names in the explicit document; export null selects visible final objects, empty selects none.",
    "feature_names": "Additional internal PartDesign feature Names in the same Body; duplicates are ignored.",
    "profile_names": "Replacement sketch profile Names in the same Body; lofts require at least two, other supported features exactly one.",
    "hole_wire_names": "Optional internal Names of closed coplanar Wire objects defining holes inside the outer wire.",
    "plane_origin": "Three document-global coordinates [x,y,z] in mm locating the splitting plane.",
    "plane_normal": "Dimensionless nonzero document-global normal vector [x,y,z] for the splitting plane.",
    "parameters": "Bounded PartDesign parameter map: length, second_length, angle, second_angle, diameter, depth, occurrences, radius, size, second_size, or reversed as supported by the target feature.",
    "sketch_names": "Ordered internal profile sketch Names in the same document/Body; at least two for loft.",
    "construction": "True creates sketch construction geometry; false creates profile geometry.",
    "defining": "True imports external geometry as defining geometry; false uses construction geometry.",
    "intersection": "True imports the support intersection; false projects the selected edge.",
    "external_idx": "External geometry list index, zero-based; the corresponding sketch geometry index starts at -3.",
    "support_selection": "Revision-checked same-document support; sketch attachment requires a planar face, datum kind determines face/edge/vertex compatibility.",
    "target_selection": "Revision-checked target face in the same document; required only for up_to_face.",
    "selection": "Complete revision-checked subelement selection issued by a Stage 4 geometry query.",
    "kind": "Datum kind: plane, axis, or point.",
    "end_condition": "Extrusion end condition: dimension, through_all, up_to_first, up_to_face, or two_lengths as supported by the tool.",
    "second_length": "Second extrusion length in mm; required only for the two_lengths end condition.",
    "include_axes": "Whether trim may use sketch axes as cutters; unsupported and rejected by FreeCAD 1.1.",
    "clone": "True adds clone relationships for copies; false creates independent copied geometry.",
    "trim": "True trims source curves when creating the sketch fillet.",
    "create_corner": "True creates coincident/tangent corner constraints for the sketch fillet.",
    "reference_geo_idx": "Local or external sketch geometry index used as mirror line or point reference.",
    "reference_point_idx": "Mirror reference point position; 0 uses the reference geometry as a line.",
    "constraint_idx": "Sketch constraint index, zero-based in the current sketch state.",
    "driving": "True makes the dimensional constraint driving; false makes it a reference. Null leaves the mode unchanged.",
    "active": "True activates the constraint; false deactivates it. Null leaves the mode unchanged.",
    "close": "True adds a closing polygon segment; false leaves the polyline open.",
    "closed": "True connects the last loft section to the first; false leaves section sequence open.",
    "solid": "PartDesign supports only true (solid); false is rejected. Shells belong to Part.",
    "frenet": "True uses Frenet profile orientation along the sweep path; false uses standard transformed orientation.",
    "ruled": "True uses straight generators between loft sections; false uses smooth interpolation.",
    "reversed": "Reverse the feature direction relative to the profile/axis.",
    "symmetric": "Extrude symmetrically about the profile plane; length is the total span.",
    "through_all": "True cuts through all and ignores length; false uses the specified pocket length.",
    "threaded": "Enable simplified threaded-hole metadata; not a manufacturing or strength guarantee.",
    "thread_type": "ISO or UTS alias, or native FreeCAD ThreadType enumeration; unsupported values fail.",
    "thread_size": "Native thread size (e.g. M6x1.0); legacy M6 selects first matching diameter in runtime enum.",
    "cut_type": "Hole entry style: simple, counterbore, or countersink.",
    "join": "Thickness corner join: arc or intersection.",
    "fill": "True closes the offset where supported; false returns the offset skin or wire.",
    "pull_selection": "Optional revision-checked straight edge defining the draft pull direction.",
    "plane_selection": "Optional revision-checked planar face used as draft neutral plane instead of plane_name.",
    "visible": "True shows the object; false hides it.",
    "transparency": "Percent: 0 opaque, 100 transparent; legacy implementation clamps outside this interval.",
    "factor": "Dimensionless uniform scaling factor; creates a new independent shape copy.",
    "occurrences": "Integer count including original feature, at least two for a pattern.",
    "code": "Legacy developer Python executed in FreeCAD, not a sandbox. Excluded from structured CAD workflows.",
    "steps": "Ordered allowlisted batch steps, 1..100; only backward same-document result-name references.",
    "atomic": "True: one existing document, all-or-nothing. False: stop on first error, preserve prior successes.",
    "left_handed": "True creates a left-handed helix; false (default) a right-handed one.",
    "text": "Single-line text to convert to outline faces; at most 200 characters, no control characters.",
    "font_file": "Null uses the font bundled with FreeCAD; otherwise an absolute path to a .ttf, .otf or .ttc file named by the user (no search).",
    "relative_tolerance": "Relative tolerance for volume, area and mass comparisons; default 1e-6.",
    "length_tolerance_mm": "Absolute tolerance in mm for bounding box and center-of-mass comparisons; default 1e-4.",
    "preview": "True validates and reports effects without executing CAD operations; geometry success is not predicted.",
}


def parameter_metadata(tool, parameter):
    name = parameter.name
    metadata = {}
    if name in {"x", "y", "z", "x1", "y1", "x2", "y2", "cx", "cy", "dx", "dy", "dz", "offset",
                "length", "width", "height", "depth", "diameter", "radius", "radius1", "radius2",
                "major_radius", "minor_radius", "size", "value", "offset_x", "offset_y", "offset_z",
                "near1_x", "near1_y", "near2_x", "near2_y", "increment", "second_length",
                "second_size", "cut_diameter", "cut_depth", "thread_pitch", "distance",
                "tolerance", "max_tolerance",
                "vector_x", "vector_y", "vector_z", "center_x", "center_y", "center_z",
                "x_min", "x_max", "y_min", "y_max", "z_min", "z_max", "x2_min", "x2_max", "z2_min", "z2_max",
                "pitch", "tracking"}:
        unit = "px" if tool == "screenshot" and name in {"width", "height"} else "mm"
        frame = "sketch_local_xy" if tool.startswith("sketch_") else "feature_local"
        if tool.startswith("part_"):
            frame = "document_global"
        if tool in {"set_placement", "move_object"}:
            frame = "parent_local (document_global for top-level objects)"
        if tool == "create_sketch":
            frame = "container_local; offset along positive global X/Y/Z for YZ/XZ/XY"
        if tool == "sketch_set_constraint_value" and name == "value":
            unit = "mm_or_deg_by_constraint_type"
            frame = "sketch_local"
        metadata = {"x-unit": unit, "x-coordinate-system": frame}
        description = f"{name}: {unit}, {frame}."
    elif name in {"angle", "start_angle", "end_angle", "rx", "ry", "rz",
                 "rotation_x", "rotation_y", "rotation_z", "second_angle", "countersink_angle"}:
        unit = "rad" if tool in {"sketch_add_arc", "sketch_add_ellipse"} else "deg"
        frame = "sketch_local" if tool.startswith("sketch_") else "feature_axis"
        if tool in {"set_placement", "rotate_object"}:
            frame = "parent_local; XYZ applied X then Y then Z for set_placement"
        metadata = {"x-unit": unit, "x-coordinate-system": frame}
        description = f"{name}: {unit}, {frame}."
    elif name in {"axis_x", "axis_y", "axis_z"}:
        description = "Dimensionless rotation-axis vector component in parent coordinates; vector must be nonzero."
    elif name in {"r", "g", "b"}:
        description = "Dimensionless RGB color channel in [0,1]."
    elif name.startswith("geo_idx") or name in {"sym_geo", "target_geo_idx"}:
        description = "Sketch geometry index, zero-based; FreeCAD external axis indices may be negative."
    elif name.startswith("point_idx") or name == "sym_point":
        description = "Sketch point position: 1=start, 2=end, 3=center where supported; symmetry 0 selects line."
    elif name.endswith("_name") and name not in DESCRIPTIONS:
        description = "Internal object Name in the selected document, never Label; must have the type required by this tool."
    else:
        description = DESCRIPTIONS[name]
    if name == "name" and tool in {"save_document", "close_document"}:
        description = "Existing internal document Name; save null uses active document, close requires a name."
    return description, metadata


# SDK 1.x ran synchronous tool handlers one at a time on the event loop; SDK 2.x runs them in worker threads.
# The shared XML-RPC connection (and the connect tool that replaces it) is not thread-safe, so keep the 1.x
# one-call-at-a-time behaviour explicitly.
_TOOL_LOCK = threading.Lock()


def _serialized(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        try:
            with _TOOL_LOCK:
                return function(*args, **kwargs)
        except (ToolError, MCPError):
            raise
        except Exception as error:
            # SDK 2.x hides the text of unexpected exceptions; SDK 1.x returned "Error executing tool X: <text>".
            # Keep the 1.x client-visible message (bridge errors, validation hints) by marking it as a ToolError.
            raise ToolError(str(error)) from error
    return wrapper


TOOLSETS_ENVIRONMENT = "FREECAD_MCP_TOOLSETS"
OPTIONAL_TOOLSETS = ("sketch", "part", "partdesign", "assembly", "techdraw", "draft", "mesh")
OPT_IN_TOOLSETS = ("bim", "fem", "procurement", "cam", "coordination")  # not part of "all"/default; enabled only by naming them (e.g. FREECAD_MCP_TOOLSETS=all,bim,fem)
TOOLSETS = ("core",) + OPTIONAL_TOOLSETS + OPT_IN_TOOLSETS
DEFAULT_TOOLSETS = ("core",) + OPTIONAL_TOOLSETS


COORDINATION_TOOLS = ("claim_document", "release_document", "get_document_locks", "get_activity_log")  # A2, opt-in toolset "coordination"


def toolset_of(tool_name):
    """Toolset of a tool: workbench prefix for optional workbench sets, otherwise core."""
    prefix = tool_name.split("_", 1)[0]
    if tool_name in COORDINATION_TOOLS:
        return "coordination"
    if prefix == "boolean":
        return "part"
    if tool_name == "create_sketch":
        return "sketch"
    return prefix if prefix in OPTIONAL_TOOLSETS + OPT_IN_TOOLSETS else "core"


def enabled_toolsets(raw=None):
    """Parse FREECAD_MCP_TOOLSETS: unset/empty/'all' = every default tool; else comma list, core always included.

    'all' means the default sets only; opt-in sets (OPT_IN_TOOLSETS) must be named, e.g. 'all,bim'."""
    raw = os.environ.get(TOOLSETS_ENVIRONMENT) if raw is None else raw
    if raw is None or raw.strip() == "" or raw.strip().lower() == "all":
        return frozenset(DEFAULT_TOOLSETS)
    names = {item.strip().lower() for item in raw.split(",") if item.strip()}
    unknown = sorted(names - set(TOOLSETS) - {"all"})
    if unknown:
        raise ValueError(f"{TOOLSETS_ENVIRONMENT}: unknown toolset(s) {unknown}; valid: all, {', '.join(TOOLSETS)}")
    return frozenset(DEFAULT_TOOLSETS) | (names & set(OPT_IN_TOOLSETS)) if "all" in names else frozenset(names | {"core"})


class SchemaMCP(MCPServer):
    """Add field-level legacy metadata before MCPServer builds its input models."""

    def tool(self, *args, **kwargs):
        def decorate(function):
            if toolset_of(function.__name__) not in enabled_toolsets():
                return function  # not exposed: opt-in reduction of the tool list
            for parameter in inspect.signature(function).parameters.values():
                if get_origin(parameter.annotation) is Annotated:
                    base, *extras = get_args(parameter.annotation)
                    if any(getattr(extra, "description", None) for extra in extras):
                        continue
                    # Constrained scalars (Field(gt=...)) still receive the shared unit/description metadata.
                    description, metadata = parameter_metadata(function.__name__, parameter)
                    annotation = base | None if parameter.default is None else base
                    function.__annotations__[parameter.name] = Annotated[
                        (annotation, *extras, Field(description=description, json_schema_extra=metadata))]
                    continue
                description, metadata = parameter_metadata(function.__name__, parameter)
                annotation = parameter.annotation
                if parameter.default is None:
                    annotation = annotation | None
                function.__annotations__[parameter.name] = Annotated[
                    annotation, Field(description=description, json_schema_extra=metadata)
                ]
            function.__doc__ = (function.__doc__ or "") + (
                "\n\nContract: explicit internal names recommended. Length mm, area mm^2, volume mm^3; "
                "field units override defaults. Errors: invalid_arguments, document_not_found, object_not_found, "
                "transaction_conflict, operation_failed, execution_timeout; transport failures are possible. "
                "Timeout is not cancellation: never blindly retry mutations. Legacy return shape preserved."
            )
            options = dict(kwargs)
            options.setdefault("annotations", tool_annotations(function.__name__, function))
            options.setdefault("title", options["annotations"].title)
            super(SchemaMCP, self).tool(*args, **options)(_serialized(function))
            return function

        return decorate
