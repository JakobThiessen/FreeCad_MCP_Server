"""MCP tools: crank drive, camshaft and piston to valve clearance (opt-in toolset "engine")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Direction, Entry, Label, Position, _mech_call, dumped, number

BoreD = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=20, le=500, description="Cylinder bore, mm.")]
Stroke = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=10, le=800, description="Piston stroke, mm.")]
Rod = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=15, le=2000, description="Connecting rod length between pin centres, mm.")]
Law = Annotated[Literal["cycloidal", "polynomial_345", "harmonic"], Field(description="Motion law of rise and fall.")]
Base = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=3, le=500, description="Cam base circle radius, mm.")]
Lift = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.1, le=200, description="Follower lift, mm.")]
Sweep = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=20, le=300, description="Cam angle in degrees.")]
Dwell = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=300, description="Cam angle held open, degrees.")]
Roller = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.5, le=200, description="Roller radius of the follower, mm.")]


class Lobe(Entry):
    position: float = number(0, 3000, "Start of this cam along the shaft, mm.")
    phase: float = number(-360, 360, "Turn of this cam, degrees.", 0.0)


class Valve(Entry):
    name: str | None = Field(None, max_length=40, description="e.g. intake or exhaust.")
    opens: float = number(-360, 720, "Crank angle where it starts to open; 0 = firing top dead centre, 720 deg per cycle.")
    closes: float = number(-360, 1080, "Crank angle where it is closed again.")
    lift: float = number(0.1, 100, "Largest valve lift, mm.")


@mcp.tool()
def crank_design(
        bore: BoreD, stroke: Stroke, rod_length: Rod,
        speed_rpm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=1, le=30000, description="Crank speed, rpm.")] = None,
        reciprocating_mass_kg: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.001, le=1000, description="Piston, pin and part of the rod: gives the inertia force.")] = None,
        gas_pressure_bar: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=300, description="Pressure on the crown: gives gas and side force.")] = None,
        clearance_volume_cm3: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.01, le=1e6, description="Volume above the piston at top dead centre: gives the compression ratio.")] = None,
        cylinders: Annotated[int, Field(strict=True, ge=1, le=24, description="Number of equal cylinders, for the total displacement.")] = 1,
) -> ContractResponse:
    """Kinematics of a crank drive without creating it: displacement, piston motion, speed, acceleration, forces."""
    return _mech_call("engine_ops", "design", bore=bore, stroke=stroke, rod_length=rod_length, speed_rpm=speed_rpm,
                      reciprocating_mass_kg=reciprocating_mass_kg, gas_pressure_bar=gas_pressure_bar,
                      clearance_volume_cm3=clearance_volume_cm3, cylinders=cylinders)


@mcp.tool()
def crank_create(
        doc_name: DrawingName, bore: BoreD, stroke: Stroke, rod_length: Rod,
        angle: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-720, le=720, description="Crank angle, degrees.")] = 0.0,
        liner: Annotated[bool, Field(strict=True, description="Also create the cylinder liner.")] = True,
        position: Position = None,
) -> ContractResponse:
    """Create crankshaft, connecting rod, piston with ring grooves, wrist pin and liner of one cylinder, placed at a crank angle.
    A model for layout and motion, not a strength design."""
    return _mech_call("engine_ops", "create_crank", doc_name, ("name",), bore=bore, stroke=stroke, rod_length=rod_length,
                      angle=angle, liner=liner, position=position)


@mcp.tool()
def crank_inline_create(
        doc_name: DrawingName, bore: BoreD, stroke: Stroke, rod_length: Rod,
        cylinders: Annotated[int, Field(strict=True, ge=2, le=12, description="Cylinders in a row.")] = 4,
        spacing: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=20, le=2000, description="Bore pitch in mm; default 1.25 x bore.")] = None,
        phases: Annotated[list[float] | None, Field(description="Crank pin angle per cylinder in degrees; default the usual crankshaft for the count.", min_length=2, max_length=12)] = None,
        angle: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-720, le=720, description="Crank angle, degrees.")] = 0.0,
        liner: Annotated[bool, Field(strict=True, description="Also create the cylinder liners.")] = True,
        position: Position = None,
) -> ContractResponse:
    """Create a multi-cylinder inline crank drive: one crankshaft, rod, piston, wrist pin and liner per cylinder.
    crank_set_angle turns it. A model for layout and motion, without balancing or strength design."""
    return _mech_call("engine_ops", "create_inline_crank", doc_name, ("name",), bore=bore, stroke=stroke, rod_length=rod_length,
                      cylinders=cylinders, spacing=spacing, phases=phases, angle=angle, liner=liner, position=position)


@mcp.tool()
def crank_set_angle(
        doc_name: DrawingName, crank_name: Annotated[DrawingName, Field(description="Internal Name of the crankshaft from crank_create.")],
        angle: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-720, le=720, description="Crank angle, degrees.")],
        sweep: Annotated[bool, Field(strict=True, description="First check a whole turn in 20 degree steps for collisions.")] = False,
) -> ContractResponse:
    """Turn a crank drive to a crank angle; crankshaft, rod and piston follow exactly."""
    return _mech_call("engine_ops", "set_angle", doc_name, ("name",), crank_name=crank_name, angle=angle, sweep=sweep)


@mcp.tool()
def camshaft_design(
        base_radius: Base, lift: Lift, rise_angle: Sweep, fall_angle: Sweep, dwell_angle: Dwell = 0.0, law: Law = "cycloidal",
        roller_radius: Roller = 8.0,
        speed_rpm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=1, le=30000, description="Camshaft speed, rpm.")] = None,
) -> ContractResponse:
    """Check a disc cam with a radial roller follower without creating it: pressure angle, curvature, undercut, acceleration."""
    return _mech_call("engine_ops", "design_cam", base_radius=base_radius, lift=lift, rise_angle=rise_angle, fall_angle=fall_angle,
                      dwell_angle=dwell_angle, law=law, roller_radius=roller_radius, speed_rpm=speed_rpm)


@mcp.tool()
def camshaft_create(
        doc_name: DrawingName, base_radius: Base, lift: Lift, rise_angle: Sweep, fall_angle: Sweep, dwell_angle: Dwell = 0.0,
        law: Law = "cycloidal", roller_radius: Roller = 8.0,
        width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=200, description="Width of each cam, mm.")] = 10.0,
        shaft_diameter: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=2, le=1000, description="Shaft diameter; default 1.4 x base radius.")] = None,
        lobes: Annotated[list[Lobe] | None, Field(max_length=32, description="One entry per cam; default one at 0.")] = None,
        position: Position = None, direction: Direction = None, name: Label = None,
) -> ContractResponse:
    """Create a camshaft with disc cams for a roller follower. Change it later with part_regenerate."""
    return _mech_call("engine_ops", "create_camshaft", doc_name, ("name",), base_radius=base_radius, lift=lift,
                      rise_angle=rise_angle, fall_angle=fall_angle, dwell_angle=dwell_angle, law=law, roller_radius=roller_radius,
                      width=width, shaft_diameter=shaft_diameter, lobes=dumped(lobes), position=position, direction=direction,
                      name=name)


@mcp.tool()
def piston_valve_check(
        bore: BoreD, stroke: Stroke, rod_length: Rod,
        clearance_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=100, description="Gap between crown and closed valve at top dead centre, mm.")],
        valves: Annotated[list[Valve], Field(min_length=1, max_length=8, description="Valves of one cylinder with their timing.")],
        law: Law = "cycloidal",
) -> ContractResponse:
    """Smallest gap between piston and valves over a four stroke cycle from the valve timing. Calculation only."""
    return _mech_call("engine_ops", "check_valves", bore=bore, stroke=stroke, rod_length=rod_length, clearance_mm=clearance_mm,
                      valves=dumped(valves), law=law)
