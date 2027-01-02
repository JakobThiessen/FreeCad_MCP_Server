"""MCP tools: helical springs and O-ring grooves (opt-in toolset "springs")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Direction, Label, Position, _mech_call

Kind = Annotated[Literal["compression", "extension", "torsion"], Field(description="Kind of cylindrical helical spring.")]
Wire = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.5, le=12, description="Wire diameter in mm.")]
Mean = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=2, le=500, description="Mean coil diameter in mm.")]
Coils = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=2, le=200, description="Number of active coils.")]
Material = Annotated[Literal["spring_steel_SH", "stainless_1.4310"], Field(description="Spring wire.")]
Free = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=5000, description="Free length in mm (torsion: none).")]
Tension = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e5, description="Extension spring: initial tension in N.")]
Leg = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=500, description="Torsion spring: length of each straight leg, mm.")]
Force = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e6, description="Load point in N.")]
Cord = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=7, description="O-ring cord diameter in mm, e.g. 1.5, 2, 2.65, 3, 3.55, 5.3.")]
Arrangement = Annotated[Literal["shaft", "bore", "face"], Field(description="Groove in a shaft or piston, in a bore, or in a flat face.")]
SealDiameter = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=3, le=2000, description="Shaft or bore diameter; face: mean diameter of the groove, mm.")]
Dynamic = Annotated[bool, Field(strict=True, description="Radial seal between moving parts: less squeeze.")]


@mcp.tool()
def spring_design(
        wire_diameter: Wire, mean_diameter: Mean, active_coils: Coils, kind: Kind = "compression",
        material: Material = "spring_steel_SH", free_length: Free = None, force1: Force = None, force2: Force = None,
        initial_tension: Tension = None,
        torque_nm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e5, description="Torsion spring: torque in Nm.")] = None,
        leg_length: Leg = None,
) -> ContractResponse:
    """Calculate a compression, extension or torsion spring without creating it: rate, lengths, travel and stress at the load
    points, buckling and solid length (after EN 13906 with typical wire strength; check with the spring maker)."""
    return _mech_call("spring_ops", "design", kind=kind, wire_diameter=wire_diameter, mean_diameter=mean_diameter,
                      active_coils=active_coils, material=material, free_length=free_length, force1=force1, force2=force2,
                      initial_tension=initial_tension, torque_nm=torque_nm, leg_length=leg_length)


@mcp.tool()
def spring_create(
        doc_name: DrawingName, wire_diameter: Wire, mean_diameter: Mean, active_coils: Coils, kind: Kind = "compression",
        material: Material = "spring_steel_SH", free_length: Free = None, initial_tension: Tension = None, leg_length: Leg = None,
        left_hand: Annotated[bool, Field(strict=True, description="Wound left handed.")] = False,
        length: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=5000, description="Installed length (compressed or stretched), mm; default the free length.")] = None,
        position: Position = None, direction: Direction = None, name: Label = None,
) -> ContractResponse:
    """Create a spring as a solid: compression with closed ground ends, extension with end loops, torsion with straight legs.
    Change it later (e.g. the installed length) with part_regenerate."""
    return _mech_call("spring_ops", "create_spring", doc_name, ("name",), kind=kind, wire_diameter=wire_diameter,
                      mean_diameter=mean_diameter, active_coils=active_coils, material=material, free_length=free_length,
                      initial_tension=initial_tension, leg_length=leg_length, left_hand=left_hand, length=length,
                      position=position, direction=direction, name=name)


@mcp.tool()
def seal_design(cord_diameter: Cord, arrangement: Arrangement, diameter: SealDiameter, dynamic: Dynamic = False) -> ContractResponse:
    """O-ring groove dimensions (depth, width, squeeze, fill) and ring size for a shaft, bore or face seal. Creates nothing."""
    return _mech_call("spring_ops", "seal_design", cord_diameter=cord_diameter, arrangement=arrangement, diameter=diameter,
                      dynamic=dynamic)


@mcp.tool()
def seal_groove_create(
        doc_name: DrawingName, base_name: Annotated[DrawingName, Field(description="Internal Name of the solid that gets the groove.")],
        cord_diameter: Cord, arrangement: Arrangement, diameter: SealDiameter, dynamic: Dynamic = False,
        position: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="Middle of the groove on the axis (face: centre on the face), [x, y, z] mm.")] = None,
        direction: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="Axis of the shaft or bore; face: outward normal of the face. Default [0, 0, 1].")] = None,
        ring: Annotated[bool, Field(strict=True, description="Also create the O-ring.")] = True,
) -> ContractResponse:
    """Cut an O-ring groove into an existing solid (a Part::Cut, the original stays unchanged) and add the O-ring."""
    return _mech_call("spring_ops", "create_seal_groove", doc_name, ("name", "tool", "o_ring"), base_name=base_name,
                      cord_diameter=cord_diameter, arrangement=arrangement, diameter=diameter, dynamic=dynamic, position=position,
                      direction=direction, ring=ring)
