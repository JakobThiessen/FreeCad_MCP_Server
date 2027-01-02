"""Parameter metadata shared by legacy MCP registrations."""

import difflib
import functools
import inspect
import os
import math
import re
import threading
from contextlib import nullcontext
from typing import Annotated, get_args, get_origin

from mcp.server.mcpserver import MCPServer
from mcp.shared.exceptions import MCPError
from pydantic import Field

from freecad_mcp.annotations import tool_annotations
from freecad_mcp.contracts import ContractError, ContractResponse, ToolResult, contract_failure, tool_result
from freecad_mcp.vocabulary import FOREIGN, GERMAN, PHRASES


DESCRIPTIONS = {
    "base": "CAM operation base: list of {object: model object name, subelements: [Face<n>...]} on the job's model.",
    "name": "Requested internal name for a new object/document; FreeCAD may uniquify it. Use the returned name.",
    "path": "File path on the FreeCAD host; FCStd/STEP/STL/OBJ as selected by this tool. File I/O is not undoable.",
    "host": "Trusted local bridge host; default IPv4 loopback. No remote security or authentication promised.",
    "port": "XML-RPC TCP port; default 9875, isolated tests may use another port.",
    "z_up": "XZ/YZ sketch with local y = global +Z, like FreeCAD's origin planes (XZ normal is then -Y).",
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
    return description, metadata


# SDK 1.x ran synchronous tool handlers one at a time on the event loop; SDK 2.x runs them in worker threads.
# The shared XML-RPC connection (and the connect tool that replaces it) is not thread-safe, so keep the 1.x
# one-call-at-a-time behaviour explicitly.
_TOOL_LOCK = threading.Lock()
# cancel_job must be able to arrive while another tool call is still waiting; it only touches its own XML-RPC proxy.
_UNSERIALIZED_TOOLS = frozenset({"cancel_job"})


def _serialized(function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        try:
            with nullcontext() if function.__name__ in _UNSERIALIZED_TOOLS else _TOOL_LOCK:
                result = function(*args, **kwargs)
            return tool_result(result)
        except MCPError:
            raise
        except Exception as error:  # bridge errors, argument checks and lost connections of tools that do not catch them
            return tool_result(contract_failure(error))
    # functools.wraps lets inspect.signature see the parameters of the tool; the published result is the envelope.
    signature = inspect.signature(function)
    wrapper.__signature__ = signature.replace(return_annotation=ToolResult)
    return wrapper


TOOLSETS_ENVIRONMENT = "FREECAD_MCP_TOOLSETS"
OPTIONAL_TOOLSETS = ("sketch", "part", "partdesign", "assembly", "techdraw", "draft", "mesh")
OPT_IN_TOOLSETS = ("bim", "fem", "procurement", "cam", "coordination", "sheetmetal", "gear", "drivetrain", "laser", "printing", "steelwork", "carpentry", "woodwork", "engine", "emotor", "valve", "springs")  # not part of "all"/default; enabled only by naming them (e.g. FREECAD_MCP_TOOLSETS=all,bim,fem)
DEFAULT_TOOLSETS = ("core",) + OPTIONAL_TOOLSETS
# "basic" is a hand-picked selection across the default sets for normal parts; it replaces "core" instead of adding to it.
BASIC_TOOLSET = "basic"
BASIC_TOOLS = frozenset("""
    connect get_status get_capabilities get_skill create_document open_document save_document_safe close_document_safe
    list_objects inspect_object inspect_document
    execute_batch get_properties set_properties preview_delete delete_objects undo redo
    create_sketch sketch_add_profile sketch_info sketch_set_constraint_value sketch_set_attachment
    partdesign_body partdesign_pad partdesign_pocket partdesign_hole partdesign_revolution partdesign_groove
    partdesign_fillet partdesign_chamfer partdesign_thickness partdesign_linear_pattern partdesign_polar_pattern
    partdesign_mirrored partdesign_edit_feature partdesign_datum
    list_subelements select_subelement measure capture_view set_view
    export_step export_stl import_step
""".split())
# "search" lists only the basic selection plus find_tools/call_tool; every default tool (and named opt-in set) stays callable.
SEARCH_TOOLSET = "search"
SEARCH_TOOLS = ("find_tools", "call_tool")
TOOLSETS = ("core", BASIC_TOOLSET, SEARCH_TOOLSET) + OPTIONAL_TOOLSETS + OPT_IN_TOOLSETS
TOOLSET_PURPOSES = {
    "core": "jobs, spreadsheets, variables, expressions, links, placement, measuring and view helpers, STL/OBJ",
    "sketch": "free sketch geometry (lines, arcs, splines) and single constraints",
    "part": "Part primitives, booleans, surfaces and repair",
    "partdesign": "all PartDesign features, including loft, sweep, draft and shape binder",
    "assembly": "assemblies, joints and bills of materials",
    "techdraw": "technical drawings",
    "draft": "Draft objects and arrays",
    "mesh": "mesh inspection, repair and conversion",
}


COORDINATION_TOOLS = ("claim_document", "release_document", "get_document_locks", "get_activity_log")  # A2, opt-in toolset "coordination"


# Tool name prefixes that differ from the name of their opt-in toolset.
PREFIX_TOOLSETS = {
    "shaft": "drivetrain", "bearing": "drivetrain", "spring": "springs", "seal": "springs", "motor": "emotor",
    "coupling": "emotor", "crank": "engine", "camshaft": "engine", "piston": "engine", "cabinet": "woodwork",
    "wood": "woodwork", "stair": "carpentry", "roof": "carpentry", "timber": "carpentry", "floor": "carpentry",
    "steel": "steelwork", "print": "printing",
}


def toolset_of(tool_name):
    """Toolset of a tool: workbench prefix for optional workbench sets, otherwise core."""
    prefix = tool_name.split("_", 1)[0]
    prefix = PREFIX_TOOLSETS.get(prefix, prefix)
    if tool_name in SEARCH_TOOLS:
        return SEARCH_TOOLSET
    if tool_name in COORDINATION_TOOLS:
        return "coordination"
    if prefix == "boolean":
        return "part"
    if tool_name == "create_sketch":
        return "sketch"
    return prefix if prefix in OPTIONAL_TOOLSETS + OPT_IN_TOOLSETS else "core"


def enabled_toolsets(raw=None):
    """Parse FREECAD_MCP_TOOLSETS: unset/empty/'all' = every default tool; else comma list, core always included
    unless "basic" is named.

    'all' means the default sets only; opt-in sets (OPT_IN_TOOLSETS) must be named, e.g. 'all,bim'."""
    raw = os.environ.get(TOOLSETS_ENVIRONMENT) if raw is None else raw
    if raw is None or raw.strip() == "" or raw.strip().lower() == "all":
        return frozenset(DEFAULT_TOOLSETS)
    names = {item.strip().lower() for item in raw.split(",") if item.strip()}
    unknown = sorted(names - set(TOOLSETS) - {"all"})
    if unknown:
        raise ValueError(f"{TOOLSETS_ENVIRONMENT}: unknown toolset(s) {unknown}; valid: all, {', '.join(TOOLSETS)}")
    if SEARCH_TOOLSET in names:
        return frozenset(DEFAULT_TOOLSETS) | (names & set(OPT_IN_TOOLSETS)) | {SEARCH_TOOLSET}
    if "all" in names:
        return frozenset(DEFAULT_TOOLSETS) | (names & set(OPT_IN_TOOLSETS))
    return frozenset(names if BASIC_TOOLSET in names else names | {"core"})


def is_exposed(tool_name, enabled):
    return toolset_of(tool_name) in enabled or (BASIC_TOOLSET in enabled and tool_name in BASIC_TOOLS)


# Default tools left out of this process by FREECAD_MCP_TOOLSETS, per set; filled while the server registers its tools.
HIDDEN_TOOLS: dict[str, list[str]] = {}


def reduced_toolsets_notice():
    """What an assistant needs to know when only part of the default tools is loaded; None with the full list."""
    enabled = enabled_toolsets()
    missing = [name for name in DEFAULT_TOOLSETS if name not in enabled]
    if not missing:
        return None
    current = ",".join(sorted(enabled))
    return (f"Only part of this server's tools is loaded ({TOOLSETS_ENVIRONMENT}={current}). Not loaded or only partly loaded: "
            + "; ".join(f"{name} ({TOOLSET_PURPOSES[name]})" for name in missing)
            + f". The server does have these features. If the task needs one, do not work around it: ask the user to add the set to "
              f"{TOOLSETS_ENVIRONMENT} (for example {current},{'assembly' if 'assembly' in missing else missing[0]}; "
              "'all' loads every default tool) and to restart the MCP server. You cannot load tools yourself.")


def toolsets_report():
    enabled = enabled_toolsets()
    report = {"enabled": sorted(enabled), "opt_in": list(OPT_IN_TOOLSETS)}
    notice = reduced_toolsets_notice()
    if notice:
        report["not_loaded"] = {name: {"hidden_tools": len(HIDDEN_TOOLS[name]), "purpose": TOOLSET_PURPOSES[name]}
                                for name in DEFAULT_TOOLSETS if HIDDEN_TOOLS.get(name)}
        report["notice"] = notice
    return report


def search_mode():
    return SEARCH_TOOLSET in enabled_toolsets()


def listed_in_search_mode(tool):
    """Destructive tools stay listed, so a client's permission prompt always names the action."""
    return tool.name in BASIC_TOOLS or tool.name in SEARCH_TOOLS or bool(tool.annotations and tool.annotations.destructive_hint)


_STOP_WORDS = frozenset("a an and are as at be by can do does for from how i in into is it its leaving my of on or other so that the "
                        "then there this to two up use using want with without".split())
# Everyday words of a task -> words the tools use. General CAD vocabulary, not single tool names.
_SYNONYMS = {
    "bevel": "chamfer", "round": "fillet", "merge": "fuse union", "combine": "fuse union", "subtract": "cut", "hollow": "thickness shell",
    "heavy": "mass", "weight": "mass", "overlap": "interference collision", "picture": "screenshot image", "photo": "screenshot image",
    "measurement": "dimension", "hinge": "joint revolute", "cutter": "tool", "lettering": "text shapestring", "label": "annotation text",
    "house": "bim", "building": "bim", "printing": "stl", "paint": "color", "bubble": "balloon", "stock": "job",
    "raw": "job", "milling": "cam", "machining": "cam", "mill": "cam", "stress": "fem", "solver": "fem", "parts": "bom component",
    "list": "bom", "drawing": "techdraw page", "sheet": "page", "metal": "sheetmetal", "repeat": "pattern", "row": "linear",
    "ring": "polar", "enlarge": "detail", "staircase": "stairs", "start": "create",
    "new": "create", "make": "create", "add": "add create", "insert": "add", "draw": "add sketch", "remove": "delete cut pocket",
    "write": "export", "save": "save export", "file": "document", "project": "document", "look": "view", "variables": "varset",
}


def _stem(word):
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[:-len(suffix)]
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def _terms(text):
    return [_stem(word) for word in re.split(r"[^a-z0-9]+", text.lower()) if len(word) > 1 and word not in _STOP_WORDS]


_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def _wanted_terms(query):
    """term -> weight: the words of the query count fully, what they mean in the tools' vocabulary slightly less."""
    text = query.lower().translate(_UMLAUTS)
    words = [word for word in re.split(r"[^a-z0-9]+", text) if len(word) > 1 and word not in _STOP_WORDS]
    wanted = {}

    def mean(meaning, weight=0.8):
        for term in _terms(meaning):
            wanted[term] = max(weight, wanted.get(term, 0.0))

    plain = " ".join(words)
    for phrase, meaning in PHRASES.items():
        if " ".join(word for word in phrase.split() if word not in _STOP_WORDS) in plain:
            mean(meaning, 1.5)
    for word in words:
        wanted[_stem(word)] = max(0.3 if word in ("part", "parts") else 1.0, wanted.get(_stem(word), 0.0))
        mean(_SYNONYMS.get(word, ""))
        mean(FOREIGN.get(word, ""))
        for stem, meaning in GERMAN.items():
            if stem in word and (len(stem) >= 4 or word == stem):
                mean(meaning, 1.0)
    return wanted


def match_tools(tools, query, limit):
    """Best matches of the query words in tool names (weighted) and descriptions; rare words count more."""
    documents = []
    for tool in tools:
        if tool.name in SEARCH_TOOLS:
            continue
        description = tool.description or ""
        summary = description.split("\n", 1)[0]
        documents.append((tool, set(_terms(tool.name)), set(_terms(summary)), set(_terms(description))))
    wanted = _wanted_terms(query)
    rarity = {term: math.log(1 + len(documents) / (1 + sum(term in name or term in text for _, name, _summary, text in documents)))
              for term in wanted}
    scored = []
    for tool, name, summary, text in documents:
        score = 1000.0 if tool.name == query.strip().lower() else 0.0
        score += sum(weight * rarity[term] * (3.0 * (term in name) + 1.5 * (term in summary) + 0.5 * (term in text))
                     for term, weight in wanted.items())
        if score:
            scored.append((-score, len(tool.name), tool.name, tool))
    ordered = [item[-1] for item in sorted(scored, key=lambda item: item[:3])]
    return ordered[:limit], [tool.name for tool in ordered[limit:limit + 30]]


def refusal(message, cause):
    failure = ContractError(code="invalid_arguments", message=message, cause=cause, state="unchanged")
    return tool_result(ContractResponse(status="error", error=failure))


def unknown_arguments(tool_name, arguments, known):
    """Envelope naming the arguments a tool does not have, or None when all of them exist."""
    unknown = sorted(set(arguments) - set(known))
    if not unknown:
        return None
    hints = []
    for name in unknown:
        close = difflib.get_close_matches(name, known, n=1)
        hints.append(f"'{name}'" + (f" (did you mean '{close[0]}'?)" if close else ""))
    message = f"{tool_name} has no argument {', '.join(hints)}. Arguments: {', '.join(known) or 'none'}. Nothing was changed."
    failure = ContractError(code="invalid_arguments", message=message, cause="UnknownArgument", state="unchanged")
    return ContractResponse(status="error", error=failure)


# Holds for every tool; sent once in the server instructions instead of in every description.
CONTRACT_NOTES = (
    "Contract of every tool: documents and objects by internal Name, no active-document fallback. Length mm, area mm^2, volume mm^3; "
    "field units override defaults. Errors: invalid_arguments, document_not_found, object_not_found, transaction_conflict, "
    "operation_failed, execution_timeout; transport failures are possible. Timeout is not cancellation: never blindly retry "
    "mutations. Payload is in data; failures set isError and error.code.")

# Listed only in developer mode. It stays registered, so a call from an older configuration is answered by the bridge.
DEVELOPER_TOOLS = frozenset({"execute_python"})


def developer_mode():
    return os.environ.get("FREECAD_MCP_ALLOW_RAW_PYTHON") == "1"


class SchemaMCP(MCPServer):
    """Add field-level legacy metadata before MCPServer builds its input models."""

    def offered_tools(self):
        """Every registered tool that may be offered, including those search mode does not list."""
        return [tool for tool in self._tool_manager.list_tools() if developer_mode() or tool.name not in DEVELOPER_TOOLS]

    async def list_tools(self):
        offered = {tool.name for tool in self.offered_tools() if not search_mode() or listed_in_search_mode(tool)}
        return [tool for tool in await super().list_tools() if tool.name in offered]

    async def call_tool(self, name, arguments, context=None):
        """Reject arguments a tool does not have; the SDK would drop them and report success."""
        if name == "call_tool" and search_mode():
            return await self._forward(arguments or {}, context)
        tool = self._tool_manager.get_tool(name)
        if tool is not None:
            rejected = unknown_arguments(name, arguments or {}, tool.parameters.get("properties", {}))
            if rejected is not None:
                return tool_result(rejected)
        return await super().call_tool(name, arguments, context)

    async def _forward(self, arguments, context):
        """call_tool of search mode: run the named tool with the same checks as a direct call."""
        rejected = unknown_arguments("call_tool", arguments, ["name", "arguments"])
        if rejected is not None:
            return tool_result(rejected)
        name, inner = arguments.get("name"), arguments.get("arguments") or {}
        offered = {tool.name: tool for tool in self.offered_tools()}
        if name not in offered or name in SEARCH_TOOLS or not isinstance(inner, dict):
            return refusal("call_tool takes name (a tool reported by find_tools) and arguments (an object). Nothing was changed.",
                           "UnknownTool")
        if offered[name].annotations and offered[name].annotations.destructive_hint:
            return refusal(f"{name} can delete or overwrite data and is listed as its own tool: call it directly. "
                           "Nothing was changed.", "DestructiveTool")
        return await self.call_tool(name, inner, context)

    def tool(self, *args, **kwargs):
        def decorate(function):
            if not is_exposed(function.__name__, enabled_toolsets()):
                hidden = HIDDEN_TOOLS.setdefault(toolset_of(function.__name__), [])
                if function.__name__ not in hidden and (developer_mode() or function.__name__ not in DEVELOPER_TOOLS):
                    hidden.append(function.__name__)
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
            options = dict(kwargs)
            options.setdefault("annotations", tool_annotations(function.__name__, function))
            options.setdefault("title", options["annotations"].title)
            super(SchemaMCP, self).tool(*args, **options)(_serialized(function))
            return function

        return decorate
