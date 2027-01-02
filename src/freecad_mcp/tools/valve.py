"""MCP tools: seat and ball valves (opt-in toolset "valve")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Direction, Position, _mech_call

Kind = Annotated[Literal["poppet", "ball"], Field(description="Angle seat valve with a poppet, or a straight ball valve.")]
Size = Annotated[Literal[6, 8, 10, 15, 20, 25, 32, 40, 50], Field(description="Nominal size DN, the bore in mm.")]
Opening = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1, description="0 = closed, 1 = fully open.")]
Closing = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.01, le=400, description="Pressure under the seat the spring must hold, bar (poppet).")]


@mcp.tool()
def valve_design(
        dn: Size, kind: Kind = "poppet", opening: Opening = 1.0,
        pressure_drop: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Pressure drop in bar: gives the flow.")] = None,
        flow_m3h: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e5, description="Flow in m^3/h: gives the pressure drop.")] = None,
        density: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=5000, description="Liquid density, kg/m^3.")] = 1000.0,
        closing_pressure: Closing = None,
) -> ContractResponse:
    """Estimate a valve without creating it: free flow area, Kv, flow or pressure drop, closing force and a fitting spring.
    Orifice estimate for liquids, not a measured characteristic; not for safety valves."""
    return _mech_call("valve_ops", "design", kind=kind, dn=dn, opening=opening, pressure_drop=pressure_drop, density=density,
                      closing_pressure=closing_pressure, flow_m3h=flow_m3h)


@mcp.tool()
def valve_create(
        doc_name: DrawingName, dn: Size, kind: Kind = "poppet", opening: Opening = 0.0, closing_pressure: Closing = 3.0,
        position: Position = None, direction: Direction = None,
) -> ContractResponse:
    """Create a valve as separate solids: poppet valve with body, cap, poppet and closing spring, or ball valve with body, ball
    and handle. Inlet from below (poppet) or along X (ball); threads and seals are not modelled."""
    return _mech_call("valve_ops", "create_valve", doc_name, ("name",), kind=kind, dn=dn, opening=opening,
                      closing_pressure=closing_pressure, position=position, direction=direction)


@mcp.tool()
def valve_set_opening(
        doc_name: DrawingName, body_name: Annotated[DrawingName, Field(description="Internal Name of the valve body from valve_create.")],
        opening: Opening,
) -> ContractResponse:
    """Open or close a valve from valve_create: moves the poppet and compresses the spring, or turns ball and handle."""
    return _mech_call("valve_ops", "set_opening", doc_name, ("name",), body_name=body_name, opening=opening)
