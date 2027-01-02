"""MCP tools: stairs, timber roof and floor plan (opt-in toolset "carpentry")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Entry, Label, Position, _mech_call, dumped, number

Span = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1500, le=20000, description="Building width between the outer faces of the wall plates, mm.")]
Length = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=500, le=60000, description="Length along the ridge, mm.")]
Pitch = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=10, le=65, description="Roof pitch, degrees.")]
Spacing = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=300, le=1500, description="Largest rafter spacing, mm.")]
RafterW = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=40, le=200, description="Rafter width, mm.")]
RafterH = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=80, le=360, description="Rafter height, mm.")]
RidgeW = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=60, le=300, description="Ridge purlin width, mm.")]
RidgeH = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=80, le=500, description="Ridge purlin height, mm.")]


class Room(Entry):
    name: str | None = Field(None, max_length=60, description="Room name.")
    x: float = number(-1e6, 1e6, "Lower left wall axis corner, mm.")
    y: float = number(-1e6, 1e6, "Lower left wall axis corner, mm.")
    width: float = number(600, 50000, "Along X between wall axes, mm.")
    depth: float = number(600, 50000, "Along Y between wall axes, mm.")


class Opening(Entry):
    room: str = Field(max_length=60, description="Room name.")
    side: Literal["south", "north", "west", "east"] = Field(description="Wall of the room (south = smaller y).")
    type: Literal["door", "window"] = Field(description="Door or window.")
    offset: float = number(0, 50000, "From the room's lower left corner along the wall, mm.")
    width: float = number(300, 10000, "Width, mm.")
    height: float | None = number(300, 5000, "Height; door 2100, window 1200.", None)
    sill: float | None = number(0, 3000, "Window sill height, default 900.", None)


@mcp.tool()
def stair_design(
        floor_height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=200, le=6000, description="Total rise, mm.")],
        available_run: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=300, le=20000, description="Horizontal space, mm.")] = None,
        steps: Annotated[int | None, Field(strict=True, ge=2, le=40, description="Number of risers; default chosen.")] = None,
        step_length: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=590, le=660, description="2 x riser + going, mm.")] = 630.0,
        width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=500, le=3000, description="Stair width, mm.")] = 900.0,
) -> ContractResponse:
    """Riser, going and run of a stair from the floor height by the step rule, with the arguments for bim_create_stairs."""
    return _mech_call("carpentry_ops", "design_stair", floor_height=floor_height, available_run=available_run, steps=steps,
                      step_length=step_length, width=width)


@mcp.tool()
def stair_create(
        doc_name: DrawingName,
        floor_height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=200, le=6000, description="Floor to floor, mm.")],
        shape: Annotated[Literal["straight", "quarter_left", "quarter_right", "half_left", "half_right"], Field(description="Straight, 90 or 180 degree turn.")] = "straight",
        turn: Annotated[Literal["landing", "winder"], Field(description="How it turns: flat landing or winding treads.")] = "landing",
        width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=500, le=3000, description="Stair width, mm.")] = 900.0,
        steps: Annotated[int | None, Field(strict=True, ge=2, le=40, description="Number of risers; default by the step rule.")] = None,
        step_length: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=590, le=660, description="2 x riser + going, mm.")] = 630.0,
        first_flight: Annotated[int | None, Field(strict=True, ge=0, le=40, description="Treads before the turn; default half.")] = None,
        winders: Annotated[int | None, Field(strict=True, ge=2, le=12, description="Winding treads in the turn.")] = None,
        gap: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Well between the flights of a 180 degree stair, mm.")] = 100.0,
        construction: Annotated[Literal["timber", "massive"], Field(description="Timber treads with stringers, or solid steps.")] = "timber",
        tread_thickness: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=20, le=200, description="mm.")] = 50.0,
        slab: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=50, le=800, description="Thickness of the upper floor, mm.")] = 250.0,
        headroom: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1800, le=2600, description="Required clear height, mm.")] = 2000.0,
        position: Position = None,
        rotation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Turn about Z, degrees.")] = 0.0,
        name: Label = None,
) -> ContractResponse:
    """Create a straight, 90 degree or 180 degree stair (landing or winders) and report the opening the upper floor
    needs for the headroom."""
    return _mech_call("carpentry_ops", "create_stair", doc_name, ("name",), floor_height=floor_height, shape=shape, turn=turn,
                      width=width, steps=steps, step_length=step_length, first_flight=first_flight, winders=winders, gap=gap,
                      construction=construction, tread_thickness=tread_thickness, slab=slab, headroom=headroom,
                      position=position, rotation=rotation, name=name or "Stair")


@mcp.tool()
def roof_frame_create(
        doc_name: DrawingName, span: Span, length: Length,
        pitch: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=75, description="Roof pitch in degrees, 10..65; mansard lower slope 30..75; flat roof: the fall, 0..5.")],
        spacing: Spacing = 800.0, rafter_width: RafterW = 80.0, rafter_height: RafterH = 180.0,
        overhang: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=2000, description="Horizontal eave overhang, mm.")] = 500.0,
        plate: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=60, le=300, description="Wall plate section (square), mm.")] = 140.0,
        ridge_width: RidgeW = 140.0, ridge_height: RidgeH = 200.0, position: Position = None, name: Label = None,
        gable_thickness: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=30, le=800, description="Also build both gable walls of this thickness up to the rafters (position z = top of the walls).")] = None,
        shape: Annotated[Literal["gable", "shed", "hip", "half_hip", "mansard", "flat"], Field(description="Roof form: gable, shed (one slope), hip, half_hip (hipped gable tops), mansard or flat.")] = "gable",
        collar_height: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=20000, description="Gable only: underside of collar beams above the walls, mm.")] = None,
        collar_section: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=60, le=300, description="Collar beam height, mm.")] = 160.0,
        upper_pitch: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=10, le=50, description="Mansard: pitch of the upper slopes (pitch is the lower one).")] = 30.0,
        break_width: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=300, le=10000, description="Mansard: horizontal distance from the wall to the break; default span/5.")] = None,
        hip_start: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=20000, description="Half hip: height above the walls where the hipped ends start; default 60 % of the roof height.")] = None,
) -> ContractResponse:
    """Create a timber roof (gable, shed, hip, half-hip, mansard or flat): wall plates, purlins and notched rafters as separate solids.
    On a floor plan give position z = wall height and gable_thickness = outer wall thickness, else the gable ends stay open."""
    return _mech_call("roof_ops", "create_roof_frame", doc_name, ("name",), span=span, length=length, pitch=pitch,
                      spacing=spacing, rafter_width=rafter_width, rafter_height=rafter_height, overhang=overhang, plate=plate,
                      ridge_width=ridge_width, ridge_height=ridge_height, position=position, name=name or "Roof frame", gable_thickness=gable_thickness, shape=shape, collar_height=collar_height,
                      collar_section=collar_section, upper_pitch=upper_pitch, break_width=break_width, hip_start=hip_start)


Frame = Annotated[DrawingName, Field(description="Internal Name of the roof frame group from roof_frame_create.")]
Side = Annotated[str, Field(max_length=20, description="Slope: left, right, main (shed), front/back (hip), 'left upper' (mansard).")]
Along = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=60000, description="Start along the ridge from the gable, mm.")]


@mcp.tool()
def roof_window_create(
        doc_name: DrawingName, frame_name: Frame, position: Along, side: Side = "left",
        width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=300, le=3000, description="Window width, mm.")] = 780.0,
        height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=300, le=3000, description="Window length along the slope, mm.")] = 1180.0,
        distance: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-2000, le=20000, description="Horizontal distance of the sill from the outer wall face, mm.")] = 900.0,
) -> ContractResponse:
    """Put a roof window into a slope: trims the rafters, adds the trimmers (Wechsel), frame and glass."""
    return _mech_call("roof_ops", "add_roof_window", doc_name, ("name",), frame_name=frame_name, side=side, position=position,
                      width=width, height=height, distance=distance)


@mcp.tool()
def roof_dormer_create(
        doc_name: DrawingName, frame_name: Frame, position: Along, side: Side = "left",
        width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=800, le=8000, description="Dormer width, mm.")] = 1800.0,
        kind: Annotated[Literal["shed", "gable"], Field(description="Shed dormer (flat slope) or gable dormer.")] = "shed",
        distance: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1000, le=20000, description="Horizontal distance of the dormer front from the outer wall face, mm.")] = 800.0,
        front_height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=500, le=3000, description="Front wall above the roof surface, mm.")] = 1200.0,
        dormer_pitch: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=3, le=60, description="Pitch of the dormer roof; shed 15, gable like the roof.")] = None,
) -> ContractResponse:
    """Build a dormer: opening with trimmers, front posts and header, cheeks, dormer rafters and window."""
    return _mech_call("roof_ops", "add_dormer", doc_name, ("name",), frame_name=frame_name, side=side, position=position,
                      width=width, kind=kind, distance=distance, front_height=front_height, dormer_pitch=dormer_pitch)


@mcp.tool()
def roof_covering_create(
        doc_name: DrawingName, frame_name: Frame,
        insulation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=400, description="Insulation between the rafters, mm; 0 = none.")] = 0.0,
        batten_spacing: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=600, description="Tile batten spacing along the slope, mm.")] = 340.0,
        tiles_per_m2: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=100, description="Tiles needed per m2.")] = 10.0,
        sheet_name: Label = None,
) -> ContractResponse:
    """Add counter battens, tile battens and insulation, and a quantity list (area, battens, tiles, insulation).
    Add windows and dormers first."""
    return _mech_call("roof_ops", "create_covering", doc_name, ("name",), frame_name=frame_name, insulation=insulation,
                      batten_spacing=batten_spacing, tiles_per_m2=tiles_per_m2, sheet_name=sheet_name)


@mcp.tool()
def timber_check(
        span: Span, length: Length, pitch: Pitch, spacing: Spacing = 800.0, rafter_width: RafterW = 80.0,
        rafter_height: RafterH = 180.0,
        dead_load: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10, description="Roof build-up, kN/m2 of roof area.")] = 1.0,
        snow_load: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=20, description="Snow on the ground, kN/m2.")] = 0.85,
        wind_load: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10, description="Wind pressure on the roof, kN/m2.")] = 0.5,
        ridge_width: RidgeW = 140.0, ridge_height: RidgeH = 200.0,
        posts: Annotated[int, Field(strict=True, ge=0, le=20, description="Posts under the ridge purlin between the gables.")] = 1,
) -> ContractResponse:
    """Estimate bending and deflection of rafters and ridge purlin (C24). Not a structural verification."""
    return _mech_call("carpentry_ops", "check_timber", span=span, length=length, pitch=pitch, spacing=spacing,
                      rafter_width=rafter_width, rafter_height=rafter_height, dead_load=dead_load, snow_load=snow_load,
                      wind_load=wind_load, ridge_width=ridge_width, ridge_height=ridge_height, posts=posts)


@mcp.tool()
def timber_list(doc_name: DrawingName, sheet_name: Label = None) -> ContractResponse:
    """Write the cutting list of all timbers (quantity, section, length, cuts, volume) into a new spreadsheet."""
    return _mech_call("carpentry_ops", "list_timber", doc_name, ("name",), sheet_name=sheet_name)


@mcp.tool()
def floor_plan_create(
        doc_name: DrawingName,
        rooms: Annotated[list[Room], Field(min_length=1, max_length=40, description="Rectangular rooms on the wall axes; neighbours share a wall.")],
        openings: Annotated[list[Opening] | None, Field(max_length=100, description="Doors and windows.")] = None,
        height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1500, le=8000, description="Wall height, mm.")] = 2600.0,
        outer_thickness: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=50, le=800, description="Outer walls, mm.")] = 300.0,
        inner_thickness: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=50, le=500, description="Inner walls, mm.")] = 115.0,
        spaces: Annotated[bool, Field(strict=True, description="Also create room objects with their area.")] = True,
) -> ContractResponse:
    """Create a floor plan in one call: native BIM walls, doors, windows and rooms from rectangles, with the floor areas."""
    return _mech_call("carpentry_ops", "create_floor_plan", doc_name, ("walls", "openings"), rooms=dumped(rooms),
                      openings=dumped(openings), height=height, outer_thickness=outer_thickness, inner_thickness=inner_thickness,
                      spaces=spaces)
