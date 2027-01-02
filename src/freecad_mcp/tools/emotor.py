"""MCP tools: electric motor outlines, mounts and couplings (opt-in toolset "emotor")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Direction, Label, Position, _mech_call

Size = Annotated[Literal["NEMA14", "NEMA17", "NEMA23", "NEMA34", "IEC56", "IEC63", "IEC71", "IEC80"],
                 Field(description="NEMA stepper size or IEC frame size.")]
Flange = Annotated[Literal["face", "B5", "B14"] | None, Field(description="IEC flange B5 (default) or B14; leave out for NEMA.")]
Bore = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=3, le=100, description="Shaft diameter, mm.")]


@mcp.tool()
def motor_data(size: Size, flange: Flange = None) -> ContractResponse:
    """Interface dimensions of a motor: hole pattern, screws, pilot, shaft and key. Creates nothing."""
    return _mech_call("emotor_ops", "motor_data", size=size, flange=flange)


@mcp.tool()
def motor_create(
        doc_name: DrawingName, size: Size, flange: Flange = None,
        body_length: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=10, le=1000, description="Motor body length, mm.")] = None,
        position: Position = None, direction: Direction = None, name: Label = None,
) -> ContractResponse:
    """Create a simplified motor: flange face at the position, shaft along the direction, body behind it."""
    return _mech_call("emotor_ops", "create_motor", doc_name, ("name",), size=size, flange=flange, body_length=body_length,
                      position=position, direction=direction, name=name)


@mcp.tool()
def motor_mount_create(
        doc_name: DrawingName, size: Size, flange: Flange = None,
        style: Annotated[Literal["plate", "bracket"], Field(description="Flat plate, or angle bracket with a screw-down foot.")] = "plate",
        thickness: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=2, le=50, description="Plate thickness, mm.")] = 6.0,
        slot_travel: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=100, description="Slots that let the motor move, for belt tension, mm.")] = 0.0,
        axis_height: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Bracket: height of the motor axis above the foot, mm.")] = None,
        position: Position = None, direction: Direction = None, name: Label = None,
) -> ContractResponse:
    """Create a plate or bracket with the motor's hole pattern and pilot bore, optionally slotted for belt tensioning."""
    return _mech_call("emotor_ops", "create_mount", doc_name, ("name",), size=size, flange=flange, style=style,
                      thickness=thickness, slot_travel=slot_travel, axis_height=axis_height, position=position,
                      direction=direction, name=name)


@mcp.tool()
def coupling_create(
        doc_name: DrawingName, bore1: Bore, bore2: Bore,
        outer_diameter: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=9, le=300, description="Outside diameter, mm.")] = None,
        length: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=10, le=400, description="Length, mm.")] = None,
        position: Position = None, direction: Direction = None, name: Label = None,
) -> ContractResponse:
    """Create a slit clamp coupling that joins a motor shaft to another shaft, with clamp screw holes."""
    return _mech_call("emotor_ops", "create_coupling", doc_name, ("name",), bore1=bore1, bore2=bore2, outer_diameter=outer_diameter,
                      length=length, position=position, direction=direction, name=name)
