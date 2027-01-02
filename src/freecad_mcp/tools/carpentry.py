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
def roof_frame_create(
        doc_name: DrawingName, span: Span, length: Length, pitch: Pitch, spacing: Spacing = 800.0, rafter_width: RafterW = 80.0,
        rafter_height: RafterH = 180.0,
        overhang: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=2000, description="Horizontal eave overhang, mm.")] = 500.0,
        plate: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=60, le=300, description="Wall plate section (square), mm.")] = 140.0,
        ridge_width: RidgeW = 140.0, ridge_height: RidgeH = 200.0, position: Position = None, name: Label = None,
        gable_thickness: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=30, le=800, description="Also build both gable walls of this thickness up to the rafters (position z = top of the walls).")] = None,
) -> ContractResponse:
    """Create a timber gable roof: wall plates, ridge purlin and notched rafters as separate solids, optionally the gable walls.
    On a floor plan give position z = wall height and gable_thickness = outer wall thickness, else the gable ends stay open."""
    return _mech_call("carpentry_ops", "create_roof_frame", doc_name, ("name",), span=span, length=length, pitch=pitch,
                      spacing=spacing, rafter_width=rafter_width, rafter_height=rafter_height, overhang=overhang, plate=plate,
                      ridge_width=ridge_width, ridge_height=ridge_height, position=position, name=name or "Roof frame", gable_thickness=gable_thickness)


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
