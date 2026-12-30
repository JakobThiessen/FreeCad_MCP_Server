"""MCP tools: cam."""

import xmlrpc.client
from typing import Annotated, Any, Literal
from pydantic import Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    DrawingName,
    mcp,
)


# --- CAM (stage 13b; opt-in toolset "cam", see schema.OPT_IN_TOOLSETS): job, stock and tool controllers only ---
CamJobName = Annotated[DrawingName, Field(description="Internal Name of a CAM job created by cam_create_job.")]
CamControllerName = Annotated[DrawingName, Field(description="Internal Name of a CAM tool controller returned by cam_create_tool_controller or cam_inspect.")]
CamStockKind = Annotated[Literal["from_base", "box", "cylinder"], Field(
    description="from_base: model bounding box plus margin_mm on every side (default 1 mm); box: length_mm x width_mm x height_mm at origin_mm (default: model bbox minimum); cylinder: radius_mm x height_mm, axis Z, base centre at origin_mm (default: bbox centre XY, bbox minimum Z).")]
CamLength = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100000, description="Length in mm (>0, <=100000).")]
CamFixtures = Annotated[list[Literal["G54", "G55", "G56", "G57", "G58", "G59"]] | None, Field(min_length=1, max_length=6, description="Work offsets (setups/fixtures) the program is output for, each once and in this order, e.g. ['G54', 'G55'] repeats the whole toolpath per offset (one clamping each). Default ['G54'].")]
CamOutputOrder = Annotated[Literal["Fixture", "Tool", "Operation"] | None, Field(description="How the output is grouped: Fixture (per work offset), Tool (per tool controller) or Operation. Default Fixture.")]
CamHeightOffset = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=10000, description="Height offset in mm (>=0, <=10000) used by operations created afterwards; existing operations keep their values.")]
CamFeed = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100000, description="Feed rate in mm/min (>0, <=100000).")]
CamSpindleSpeed = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Spindle speed in 1/min (>0, <=1e6).")]
CamSpindleDirection = Annotated[Literal["Forward", "Reverse", "None"] | None, Field(description="Spindle direction.")]
CamToolNumber = Annotated[int | None, Field(strict=True, ge=1, le=9999, description="Tool number 1..9999, unique within the job.")]
CamDiameter = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=500, description="Cutting diameter in mm (>0, <=500).")]
CamFlutes = Annotated[int | None, Field(strict=True, ge=1, le=32, description="Number of flutes 1..32.")]
CamOrigin = Annotated[list[float] | None, Field(min_length=3, max_length=3, description="[x, y, z] in mm, global document coordinates.")]
CamOperationName = Annotated[DrawingName, Field(description="Internal Name of a CAM operation returned by cam_create_operation or cam_inspect.")]
CamOperationKind = Annotated[Literal["profile", "pocket", "face", "drilling", "engrave", "helix", "adaptive", "slot", "vcarve", "deburr", "thread_mill", "surface", "waterline", "tapping"], Field(
    description="profile: contour of faces/edges (side Outside/Inside); pocket: clear planar faces; face: face-mill planar faces; drilling: cylindrical hole faces; engrave: follow Edge<n> subelements; helix: helical-mill cylindrical hole faces; adaptive: adaptive clearing of planar faces (constant tool load, Clearing only); slot: one planar face (cut along its longest direction) or one Edge<n>; vcarve: engrave planar faces with a V-bit/chamfer tool (depth from the tool angle); deburr: chamfer the edges/faces' outline with width_mm (V-bit or chamfer tool); thread_mill: internal thread in cylindrical hole faces with a thread-mill tool (pitch_mm required); surface: 3D raster finishing of any (freeform) faces, use a ball-end tool; waterline: 3D finishing along constant-Z contours (one per step_down_mm layer) of any faces, use a ball-end tool; tapping: right-hand thread in cylindrical core holes with a tap (G84; export only with post linuxcnc or fanuc).")]
CamBaseEntry = Annotated[dict[str, Any], Field(description='{"object": "<model object name>", "subelements": ["Face5", ...]}; subelements as returned by list_subelements/select_subelement (profile also accepts Edge<n>).')]
CamDepth = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-100000, le=100000, description="Absolute Z in mm (document coordinates). Replaces the stock/face-derived default.")]
CamStepDown = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Step-down in mm per pass (>0, <=1000); not for drilling (use peck_depth_mm).")]
CamStepOver = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100, description="Step-over in percent of the tool diameter (pocket/face/adaptive/surface).")]
CamPeckDepth = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Peck depth in mm; enables peck drilling (drilling only).")]
CamOperationType = Annotated[Literal["Clearing", "Profiling"] | None, Field(description="Adaptive strategy: Clearing (default, clears the face area) or Profiling (cuts the contour; side Outside/Inside). Adaptive operations only.")]
CamWidth = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Chamfer width in mm (deburr only).")]
CamSampleInterval = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.05, le=10, description="Point spacing in mm along a scan line (surface and waterline; smaller = finer and slower, default 1).")]
CamPitch = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Thread pitch in mm (thread_mill; required on creation).")]
CamThreadDiameter = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Thread diameter in mm (thread_mill): minor defaults to the hole diameter, major to minor + 1.0825*pitch.")]
CamThreadPasses = Annotated[int | None, Field(strict=True, ge=1, le=20, description="Number of radial passes (thread_mill).")]
CamSide = Annotated[Literal["Outside", "Inside"] | None, Field(description="Side relative to the contour (profile, adaptive).")]
CamAllowance = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=50, description="Stock left on the wall for finishing, mm (profile, helix).")]
CamDirection = Annotated[Literal["CW", "CCW"] | None, Field(description="Cut direction (profile, pocket, face, helix).")]




def _cam_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.cam_ops", function, **arguments)
        references = [result["reference"]] if "reference" in result else []
        return ContractResponse(status="success", data=result, references=references, warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def cam_create_job(
        doc_name: DrawingName,
        model_names: Annotated[list[DrawingName], Field(min_length=1, max_length=16, description="Internal Names of 1..16 shape objects (solids or faces) to machine, in the same document.")],
        name: Annotated[DrawingName, Field(description="Label of the job.")] = "Job",
        post: Annotated[str, Field(description="Postprocessor name from get_capabilities.cam_runtime.postprocessors; grbl is the supported and verified target.")] = "grbl",
        stock_kind: CamStockKind = "from_base", margin_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Stock margin in mm for from_base (default 1).")] = None,
        length_mm: CamLength = None, width_mm: CamLength = None, height_mm: CamLength = None, radius_mm: CamLength = None,
        origin_mm: CamOrigin = None, clearance_height_offset_mm: CamHeightOffset = None, safe_height_offset_mm: CamHeightOffset = None,
        fixtures: CamFixtures = None, order_output_by: CamOutputOrder = None,
) -> ContractResponse:
    """Create a CAM job (FreeCAD CAM workbench, units mm) for model objects with stock, postprocessor and one default tool controller.

    Setup only: no operation, toolpath or G-code yet; the default controller is a 5 mm endmill with spindle speed and feeds 0 and
    is reported with a warning until set (cam_edit_tool_controller). Several fixtures output the program once per work offset (setups). The job machines a clone of each model; later model changes
    propagate on recompute. Heights are offsets above the stock top that new operations inherit. Errors: invalid_arguments
    (stock values, post), invalid_reference (model without geometry), limit_exceeded (16 jobs per document), unsupported_feature.
    """
    return _cam_call("create_job", doc_name=doc_name, model_names=model_names, name=name, post=post, stock_kind=stock_kind,
                     margin_mm=margin_mm, length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, radius_mm=radius_mm,
                     origin_mm=origin_mm, clearance_height_offset_mm=clearance_height_offset_mm,
                     safe_height_offset_mm=safe_height_offset_mm, fixtures=fixtures, order_output_by=order_output_by)


@mcp.tool()
def cam_inspect(doc_name: DrawingName, job_name: CamJobName) -> ContractResponse:
    """Read a CAM job: models, stock (kind, size, bounding box), postprocessor, height offsets, tool controllers with tool values, operations.

    Read-only, no recompute, bounded answer. Warnings name missing controllers or postprocessor and controllers with spindle speed or feed 0.
    """
    return _cam_call("inspect_job", doc_name=doc_name, job_name=job_name)


@mcp.tool()
def cam_edit_job(
        doc_name: DrawingName, job_name: CamJobName, name: Annotated[DrawingName | None, Field(description="New Label.")] = None,
        post: Annotated[str | None, Field(description="Postprocessor name from get_capabilities.cam_runtime.postprocessors.")] = None,
        stock_kind: Annotated[Literal["from_base", "box", "cylinder"] | None, Field(description="Set to change the stock; same rules as cam_create_job. A different kind replaces the stock object.")] = None,
        margin_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Stock margin in mm for from_base.")] = None,
        length_mm: CamLength = None, width_mm: CamLength = None, height_mm: CamLength = None, radius_mm: CamLength = None,
        origin_mm: CamOrigin = None, clearance_height_offset_mm: CamHeightOffset = None, safe_height_offset_mm: CamHeightOffset = None,
        fixtures: CamFixtures = None, order_output_by: CamOutputOrder = None,
) -> ContractResponse:
    """Change label, postprocessor, stock, height offsets, fixtures (work offsets) or output order of a job; at least one field is required.

    Stock values need stock_kind. Height offsets apply to operations created afterwards. Invalid values are rejected before any change.
    To delete a job use cam_delete.
    """
    return _cam_call("edit_job", doc_name=doc_name, job_name=job_name, name=name, post=post, stock_kind=stock_kind,
                     margin_mm=margin_mm, length_mm=length_mm, width_mm=width_mm, height_mm=height_mm, radius_mm=radius_mm,
                     origin_mm=origin_mm, clearance_height_offset_mm=clearance_height_offset_mm,
                     safe_height_offset_mm=safe_height_offset_mm, fixtures=fixtures, order_output_by=order_output_by)


@mcp.tool()
def cam_create_tool_controller(
        doc_name: DrawingName, job_name: CamJobName,
        tool_type: Annotated[Literal["endmill", "ballend", "bullnose", "drill", "chamfer", "v-bit", "thread-mill", "tap"], Field(description="Tool bit shape (tap needs pitch_mm; chamfer 60 deg and v-bit 90 deg for vcarve/deburr, thread-mill for thread_mill); the tool lives in the document (no tool library file is read or written).")] = "endmill",
        diameter_mm: CamDiameter = 6.0, flutes: CamFlutes = None, name: Annotated[DrawingName | None, Field(description="Label of the controller (default 'TC: <diameter>mm <type>').")] = None,
        tool_number: CamToolNumber = None, spindle_speed_rpm: CamSpindleSpeed = None, spindle_direction: CamSpindleDirection = None,
        horizontal_feed_mm_min: CamFeed = None, vertical_feed_mm_min: CamFeed = None,
        pitch_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=20, description="Thread pitch in mm of a tap (required for tool_type 'tap').")] = None,
) -> ContractResponse:
    """Create a tool bit and a tool controller (tool number, spindle speed, feeds) and add it to a job.

    Quantities are set with units (mm, mm/min, 1/min). The tool number defaults to the next free number; a used number is rejected.
    Without spindle speed and feeds the controller keeps 0 and the result warns. Maximum 64 controllers per job.
    """
    return _cam_call("create_tool_controller", doc_name=doc_name, job_name=job_name, tool_type=tool_type, diameter_mm=diameter_mm,
                     flutes=flutes, name=name, tool_number=tool_number, spindle_speed_rpm=spindle_speed_rpm,
                     spindle_direction=spindle_direction, horizontal_feed_mm_min=horizontal_feed_mm_min,
                     vertical_feed_mm_min=vertical_feed_mm_min, pitch_mm=pitch_mm)


@mcp.tool()
def cam_edit_tool_controller(
        doc_name: DrawingName, controller_name: CamControllerName, name: Annotated[DrawingName | None, Field(description="New Label.")] = None,
        tool_number: CamToolNumber = None, spindle_speed_rpm: CamSpindleSpeed = None,
        spindle_direction: CamSpindleDirection = None, horizontal_feed_mm_min: CamFeed = None, vertical_feed_mm_min: CamFeed = None,
        diameter_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=500, description="New tool diameter in mm (replaces the tool bit).")] = None,
        flutes: CamFlutes = None,
) -> ContractResponse:
    """Change label, tool number, spindle, feeds, tool diameter and flutes of a tool controller; at least one field is required.

    A tool number already used in the same job is rejected. Changing diameter or flutes builds a replacement tool bit and removes the old one
    in the same undo step; operations using the controller are recomputed with the new tool, so their toolpaths change. The tool type cannot
    be changed: create a new controller with cam_create_tool_controller and delete the old one with cam_delete.
    """
    return _cam_call("edit_tool_controller", doc_name=doc_name, controller_name=controller_name, name=name, tool_number=tool_number,
                     spindle_speed_rpm=spindle_speed_rpm, spindle_direction=spindle_direction,
                     horizontal_feed_mm_min=horizontal_feed_mm_min, vertical_feed_mm_min=vertical_feed_mm_min,
                     diameter_mm=diameter_mm, flutes=flutes)


@mcp.tool()
def cam_create_operation(
        doc_name: DrawingName, job_name: CamJobName, kind: CamOperationKind, base: Annotated[list[CamBaseEntry], Field(min_length=1, max_length=16)],
        controller_name: Annotated[DrawingName | None, Field(description="Tool controller of the same job; default: the job's first controller.")] = None,
        name: Annotated[DrawingName | None, Field(description="Label of the operation.")] = None, side: CamSide = None,
        direction: CamDirection = None, step_down_mm: CamStepDown = None, start_depth_mm: CamDepth = None, final_depth_mm: CamDepth = None,
        step_over_percent: CamStepOver = None, peck_depth_mm: CamPeckDepth = None, operation_type: CamOperationType = None, width_mm: CamWidth = None,
        pitch_mm: CamPitch = None, major_diameter_mm: CamThreadDiameter = None, minor_diameter_mm: CamThreadDiameter = None, passes: CamThreadPasses = None, sample_interval_mm: CamSampleInterval = None,
        allowance_mm: CamAllowance = None,
) -> ContractResponse:
    """Create a 2.5D milling operation (profile, pocket, face, drilling, engrave, helix, adaptive, slot, vcarve, deburr) on faces of the job's model and compute its toolpath.

    base names model objects of the job and their Face<n> subelements; kind-specific geometry is checked (pocket/face: planar faces,
    drilling/helix: cylindrical faces; adaptive: planar faces; slot: exactly one planar face or one edge). Depths are absolute Z in mm; without them the depth comes from the stock and the face. The result reports
    toolpath metrics (commands, cutting length, Z/X/Y extent); no G-code is produced and nothing is machine-checked. An operation that yields
    no toolpath is rejected and not kept.
    """
    return _cam_call("create_operation", doc_name=doc_name, job_name=job_name, kind=kind, base=base, controller_name=controller_name,
                     name=name, side=side, direction=direction, step_down_mm=step_down_mm, start_depth_mm=start_depth_mm,
                     final_depth_mm=final_depth_mm, step_over_percent=step_over_percent, peck_depth_mm=peck_depth_mm,
                     operation_type=operation_type, width_mm=width_mm, pitch_mm=pitch_mm, major_diameter_mm=major_diameter_mm,
                     minor_diameter_mm=minor_diameter_mm, passes=passes, sample_interval_mm=sample_interval_mm,
                     allowance_mm=allowance_mm)


@mcp.tool()
def cam_edit_operation(
        doc_name: DrawingName, operation_name: CamOperationName, name: Annotated[DrawingName | None, Field(description="New Label.")] = None,
        controller_name: Annotated[DrawingName | None, Field(description="Another tool controller of the same job.")] = None,
        active: Annotated[bool | None, Field(strict=True, description="Disable or enable the operation in the job.")] = None,
        side: CamSide = None, direction: CamDirection = None, step_down_mm: CamStepDown = None, start_depth_mm: CamDepth = None,
        final_depth_mm: CamDepth = None, step_over_percent: CamStepOver = None, peck_depth_mm: CamPeckDepth = None, operation_type: CamOperationType = None, width_mm: CamWidth = None,
        pitch_mm: CamPitch = None, major_diameter_mm: CamThreadDiameter = None, minor_diameter_mm: CamThreadDiameter = None, passes: CamThreadPasses = None, sample_interval_mm: CamSampleInterval = None,
        allowance_mm: CamAllowance = None,
) -> ContractResponse:
    """Change an operation and recompute its toolpath; at least one field is required.

    The base faces cannot be changed: create a new operation and delete the old one with cam_delete. The result reports the new toolpath metrics.
    """
    return _cam_call("edit_operation", doc_name=doc_name, operation_name=operation_name, name=name, controller_name=controller_name,
                     active=active, side=side, direction=direction, step_down_mm=step_down_mm, start_depth_mm=start_depth_mm,
                     final_depth_mm=final_depth_mm, step_over_percent=step_over_percent, peck_depth_mm=peck_depth_mm,
                     operation_type=operation_type, width_mm=width_mm, pitch_mm=pitch_mm, major_diameter_mm=major_diameter_mm,
                     minor_diameter_mm=minor_diameter_mm, passes=passes, sample_interval_mm=sample_interval_mm,
                     allowance_mm=allowance_mm)


@mcp.tool()
def cam_add_dressup(
        doc_name: DrawingName, operation_name: CamOperationName,
        kind: Annotated[Literal["tags", "ramp_entry", "lead_in_out", "dogbone", "boundary"], Field(description="boundary: clip the toolpath to a rectangle region_mm (inside=false: keep the outside); tags: holding tags (profile only; 4 auto-placed tags); ramp_entry: ramped plunge; lead_in_out: lead-in/out moves; dogbone: corner reliefs (profile/pocket).")],
        width_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag width in mm (tags).")] = None,
        height_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag height in mm (tags).")] = None,
        angle_deg: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=90, description="tags: flank angle. ramp_entry: angle between ramp and TOOL AXIS as in FreeCAD, default 60: "
                             "87 = gentle 3 degree ramp, small values plunge almost straight down; ramp_slope_deg in the result.")] = None,
        radius_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag corner radius or lead-in/out radius in mm (tags, lead_in_out).")] = None,
        method: Annotated[Literal["RampMethod1", "RampMethod2", "RampMethod3", "Helix"] | None, Field(description="Ramp method (ramp_entry).")] = None,
        style_in: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-in style (lead_in_out).")] = None,
        style_out: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-out style (lead_in_out).")] = None,
        lead_in: Annotated[bool | None, Field(strict=True, description="Enable the lead-in (lead_in_out); default both on.")] = None,
        lead_out: Annotated[bool | None, Field(strict=True, description="Enable the lead-out (lead_in_out); default both on.")] = None,
        style: Annotated[Literal["Dogbone", "T-bone horizontal", "T-bone vertical", "T-bone long edge", "T-bone short edge"] | None, Field(description="Relief style (dogbone).")] = None,
        incision: Annotated[Literal["adaptive", "fixed", "custom"] | None, Field(description="Relief depth rule (dogbone).")] = None,
        region_mm: Annotated[list[float] | None, Field(min_length=4, max_length=4, description="[x_min, y_min, x_max, y_max] in mm, document coordinates (boundary; required there).")] = None,
        inside: Annotated[bool | None, Field(strict=True, description="boundary: true (default) keeps the toolpath inside region_mm, false keeps what lies outside.")] = None,
) -> ContractResponse:
    """Wrap a CAM operation (or another dressup) of a job into a dressup and compute its toolpath; option fields apply per kind.

    The dressup is a new object that follows its base; the base operation stays in the job and shows under dressed_by in cam_inspect.
    To change a dressup use cam_edit_dressup. Deleting an operation deletes the dressups that wrap it. Drag-knife
    dressups are not offered. Nothing is machine-checked.
    """
    return _cam_call("add_dressup", doc_name=doc_name, operation_name=operation_name, kind=kind, width_mm=width_mm, height_mm=height_mm,
                     angle_deg=angle_deg, radius_mm=radius_mm, method=method, style_in=style_in, style_out=style_out,
                     lead_in=lead_in, lead_out=lead_out, style=style, incision=incision, region_mm=region_mm, inside=inside)


@mcp.tool()
def cam_edit_dressup(
        doc_name: DrawingName, dressup_name: CamOperationName,
        width_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag width in mm (tags).")] = None,
        height_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag height in mm (tags).")] = None,
        angle_deg: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=90, description="tags: flank angle. ramp_entry: angle between ramp and TOOL AXIS as in FreeCAD, default 60: "
                             "87 = gentle 3 degree ramp, small values plunge almost straight down; ramp_slope_deg in the result.")] = None,
        radius_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Tag corner radius or lead-in/out radius in mm (tags, lead_in_out).")] = None,
        method: Annotated[Literal["RampMethod1", "RampMethod2", "RampMethod3", "Helix"] | None, Field(description="Ramp method (ramp_entry).")] = None,
        style_in: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-in style (lead_in_out).")] = None,
        style_out: Annotated[Literal["Arc", "Line", "Perpendicular", "Tangent", "Arc3d", "ArcZ", "Helix", "Line3d", "LineZ", "NoRetract", "Vertical"] | None, Field(description="Lead-out style (lead_in_out).")] = None,
        lead_in: Annotated[bool | None, Field(strict=True, description="Enable the lead-in (lead_in_out); default both on.")] = None,
        lead_out: Annotated[bool | None, Field(strict=True, description="Enable the lead-out (lead_in_out); default both on.")] = None,
        style: Annotated[Literal["Dogbone", "T-bone horizontal", "T-bone vertical", "T-bone long edge", "T-bone short edge"] | None, Field(description="Relief style (dogbone).")] = None,
        incision: Annotated[Literal["adaptive", "fixed", "custom"] | None, Field(description="Relief depth rule (dogbone).")] = None,
        region_mm: Annotated[list[float] | None, Field(min_length=4, max_length=4, description="[x_min, y_min, x_max, y_max] in mm, document coordinates (boundary; required there).")] = None,
        inside: Annotated[bool | None, Field(strict=True, description="boundary: true (default) keeps the toolpath inside region_mm, false keeps what lies outside.")] = None,
) -> ContractResponse:
    """Change the options of an existing CAM dressup (tags, ramp_entry, lead_in_out, dogbone or boundary); at least one field is required.

    Same fields and per-kind rules as cam_add_dressup (the kind cannot change); invalid values are rejected before any change. A
    boundary dressup gets a new mask when region_mm changes. The base operation and other dressups stay untouched; one undo step.
    Errors: invalid_arguments (not a dressup, field not valid for this kind), unsupported_feature. Nothing is machine-checked.
    """
    return _cam_call("edit_dressup", doc_name=doc_name, dressup_name=dressup_name, width_mm=width_mm, height_mm=height_mm,
                     angle_deg=angle_deg, radius_mm=radius_mm, method=method, style_in=style_in, style_out=style_out,
                     lead_in=lead_in, lead_out=lead_out, style=style, incision=incision, region_mm=region_mm, inside=inside)


@mcp.tool()
def cam_check(doc_name: DrawingName, job_name: CamJobName,
              gouge: Annotated[bool, Field(strict=True, description="Also sweep the tools along the toolpaths and report cuts into "
                                           "the finished part (slower; holder, fixtures and stock are not checked).")] = False,
              simulate: Annotated[bool, Field(strict=True, description="Also simulate the material removal on a height field of the "
                                              "stock: remaining material and gouges against the model, rapids through material, "
                                              "cutting edge and shank hits (data.simulation).")] = False,
              resolution_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.02, le=10, description="simulate: grid "
                                       "spacing; default automatic (0.1 mm or coarser). At most 4 million cells.")] = None,
              operations: Annotated[list[CamOperationName] | None, Field(min_length=1, max_length=64, description="simulate: only these "
                                    "operations or dressups of the job (a dressed operation by its dressup); default all.")] = None,
              ) -> ContractResponse:
    """Check a CAM job before export (read-only): missing tool controller or operations, zero spindle speed or feed, empty or invalid toolpaths,
    depths outside the stock, unavailable postprocessor. Each issue has severity (error/warning/info), code, message and object; ok is false when an error exists.
    Nothing is written. A passing check is not a machine-safety statement.

    simulate=true adds a 3-axis material removal simulation (needs numpy in FreeCAD). Tool shapes: endmill, ballend, bullnose, drill,
    chamfer, v-bit; operations with other tools are skipped with a warning (refused when named in operations). Gouges, rapids through
    material and shank hits are errors. Undercuts cannot be represented, holder and clamps are not checked, and features narrower than
    resolution_mm can be missed.
    """
    return _cam_call("check_job", doc_name=doc_name, job_name=job_name, gouge=gouge, simulate=simulate,
                     resolution_mm=resolution_mm, operations=operations)


@mcp.tool()
def cam_export_gcode(
        doc_name: DrawingName, job_name: CamJobName,
        path: Annotated[str, Field(min_length=1, max_length=1024, description="Absolute output path on the FreeCAD host ending in .nc, .gcode, .ngc, .tap, .cnc or .txt; the parent directory must exist.")],
        overwrite: Annotated[bool, Field(strict=True, description="Replace an existing file; default false refuses to overwrite.")] = False,
        post: Annotated[str | None, Field(description="Postprocessor name from get_capabilities.cam_runtime.postprocessors; default: the job's postprocessor. Verified: grbl (target), linuxcnc, mach3_mach4, fanuc, centroid, smoothie, plus generic, marlin, haas, masso_g3 on FreeCAD 26.x (get_capabilities.cam_runtime.verified_postprocessors); other shipped posts export with a warning.")] = None,
        split_tools: Annotated[bool | None, Field(description="One file per tool change (name_1_T1.nc, name_2_T2.nc; result.files lists them). Default: only when the post cannot change tools itself, like GRBL.")] = None,
) -> ContractResponse:
    """Post-process a CAM job to G-code and write it atomically; the result holds the analysis of the written code (extents, depths, feeds, length, time).

    Refused while cam_check reports errors. The file write is not undoable; the document is not changed. The G-code is not machine-checked: verify it in a
    simulator and with a dry run before cutting. Needs the FreeCAD GUI session; legacy postprocessors run without their editor dialog.
    """
    return _cam_call("export_gcode", doc_name=doc_name, job_name=job_name, path=path, overwrite=overwrite, post=post, split_tools=split_tools)


@mcp.tool()
def cam_analyze_gcode(
        path: Annotated[str, Field(min_length=1, max_length=1024, description="Absolute path of a G-code file on the FreeCAD host (.nc, .gcode, .ngc, .tap, .cnc, .txt; at most 8 MiB).")],
) -> ContractResponse:
    """Analyze a G-code file (read-only): lines, move counts, X/Y/Z extents of all and of cutting moves, feed and spindle ranges, cutting and rapid length and a rough
    cutting-time estimate. Understands G0-G3, G20/G21, G90/G91, canned drilling cycles; it is a text analysis, not a simulation.
    """
    return _cam_call("analyze_gcode", path=path)


@mcp.tool()
def cam_delete(
        doc_name: DrawingName,
        obj_name: Annotated[DrawingName, Field(description="Internal Name of a CAM job, tool controller or operation.")],
        confirmed_objects: Annotated[list[DrawingName] | None, Field(max_length=256, description="Omit to preview. To delete, pass exactly the would_delete list of the preview.")] = None,
) -> ContractResponse:
    """Preview or delete a CAM job, tool controller or operation together with the objects it owns (clone of the model, groups, stock, tool bits).

    Without confirmed_objects nothing is changed: data.would_delete lists every object that would go. With confirmed_objects equal to
    that list the set is deleted in one undoable step. The model objects you machine are never deleted. A tool controller used by an
    operation is refused (precondition_failed). Generic delete_objects must not be used for CAM objects: it would also remove the job
    that owns a controller or leave the job's helper objects behind.
    """
    if confirmed_objects is None:
        return _cam_call("preview_delete", doc_name=doc_name, obj_name=obj_name)
    return _cam_call("delete", doc_name=doc_name, obj_name=obj_name, confirmed_objects=confirmed_objects)
