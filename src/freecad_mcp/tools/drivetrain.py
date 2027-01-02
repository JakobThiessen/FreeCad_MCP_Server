"""MCP tools: shafts, bearings and what sits on a shaft (opt-in toolset "drivetrain")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Direction, Entry, Label, Position, _mech_call, dumped, number


class ShaftSpline(Entry):
    module: float = number(0.25, 10, "Spline module in mm.")
    teeth: int = number(6, 120, "Spline teeth; the segment diameter must be module x (teeth + 1).")


class ShaftSegment(Entry):
    diameter: float = number(2, 1000, "Diameter in mm.")
    length: float = number(0.2, 5000, "Length in mm.")
    radius: float | None = number(0, 100, "Radius of the shoulder at the end of this segment; default up to 0.6 mm.", None)
    spline: ShaftSpline | None = Field(None, description="Cut involute spline teeth into this segment.")


class ShaftFeature(Entry):
    type: Literal["keyway", "circlip_groove", "relief", "center_bore"] = Field(
        description="keyway (DIN 6885 form A), circlip_groove (DIN 471), relief groove at a shoulder, center_bore.")
    position: float | None = number(0, 100000, "Along the axis from the start face, mm: keyway start, shoulder of the relief, "
                                    "or the face of the retaining ring that touches the held part.", None)
    length: float | None = number(2, 1000, "Keyway length in mm.", None)
    angle: float | None = number(-360, 360, "Keyway direction, degrees from +X.", None)
    side: Literal["before", "after"] | None = Field(None, description="circlip_groove: the held part lies before (smaller position) or after.")
    end: Literal["start", "end", "both"] | None = Field(None, description="center_bore: which end.")


class ShaftSupport(Entry):
    position: float = number(0, 100000, "Middle of the bearing along the axis, mm.")
    bearing: str | None = Field(None, max_length=8, description="Deep groove ball bearing such as 6004, 6204, 6304.")
    fixed: bool | None = Field(None, description="This bearing takes the axial force; default the first.")


class ShaftLoad(Entry):
    type: Literal["gear", "belt", "force", "torque"] = Field(
        description="gear or belt (forces follow from torque_nm), free force, or torque of a coupling.")
    position: float = number(0, 100000, "Along the axis, mm.")
    torque_nm: float | None = number(-1e7, 1e7, "Torque this element applies to the shaft about +Z, Nm; all add up to zero. "
                                     "One torque load may leave it out and takes the rest.", None)
    angle: float | None = number(-360, 360, "gear: direction of the mating gear; belt: pull direction; degrees from +X.", None)
    module: float | None = number(0.2, 50, "gear: normal module.", None)
    teeth: int | None = number(5, 400, "gear: teeth of the wheel on this shaft.", None)
    helix_angle: float | None = number(-45, 45, "gear: helix angle, positive = right hand.", None)
    pressure_angle: float | None = number(10, 35, "gear: pressure angle, default 20.", None)
    pitch_diameter: float | None = number(5, 5000, "belt: pitch diameter of the pulley, mm.", None)
    pretension_factor: float | None = number(1, 10, "belt: shaft pull / tangential force, default 2.5.", None)
    fx: float | None = number(-1e7, 1e7, "force: N.", None)
    fy: float | None = number(-1e7, 1e7, "force: N.", None)
    fz: float | None = number(-1e7, 1e7, "force: N.", None)


class MountedPart(Entry):
    obj_name: str = Field(min_length=1, max_length=128, description="Internal Name of a gear, pulley or other part with a bore; "
                          "its axis is its own Z.")
    position: float = number(0, 100000, "Where its lower face sits along the shaft, mm.")
    angle: float | None = number(-360, 360, "Turn about the shaft, degrees; default lines up with the keyway.", None)


class Spacer(Entry):
    position: float = number(0, 100000, "Start along the shaft, mm.")
    length: float = number(0.2, 5000, "Length in mm.")
    outer_diameter: float = number(3, 2000, "Outer diameter in mm; the bore is the shaft diameter there.")


Segments = Annotated[list[ShaftSegment], Field(min_length=1, max_length=40, description="The steps of the shaft from z = 0.")]
Features = Annotated[list[ShaftFeature] | None, Field(max_length=40, description="Keyways, grooves and centre bores.")]
Supports = Annotated[list[ShaftSupport], Field(min_length=2, max_length=2, description="The two bearings.")]
Loads = Annotated[list[ShaftLoad], Field(min_length=1, max_length=20, description="Gears, pulleys, forces and couplings.")]
Material = Annotated[Literal["S355", "C45_quenched_tempered", "42CrMo4_quenched_tempered", "16MnCr5_case_hardened"],
                     Field(description="Shaft material.")]
HollowBore = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.5, le=500, description="Through bore of a hollow shaft, mm.")]
Chamfer = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10, description="45 degree chamfer at both ends, mm.")]
Speed = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="Speed in rpm, for the bearing life in hours.")]


@mcp.tool()
def shaft_design(
        segments: Segments, supports: Supports, loads: Loads, features: Features = None, bore_diameter: HollowBore = None,
        chamfer: Chamfer = 0.5, material: Material = "C45_quenched_tempered",
        load_factor: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=10, description="Factor on all stresses.")] = 1.5,
        speed_rpm: Speed = None,
        required_safety: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=10, description="Safety below which a section is reported.")] = 1.5,
) -> ContractResponse:
    """Calculate a shaft on two bearings without creating it: bearing forces and life, fatigue and yield safety of every shoulder,
    groove and keyway with the diameter it would need, deflection at wheels, slope in bearings, key pressure. An estimate, not a proof."""
    return _mech_call("drivetrain_ops", "design", segments=dumped(segments), supports=dumped(supports), loads=dumped(loads),
                      features=dumped(features), bore_diameter=bore_diameter, chamfer=chamfer, material=material,
                      load_factor=load_factor, speed_rpm=speed_rpm, required_safety=required_safety)


@mcp.tool()
def bearing_select(
        bore_diameter: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=3, le=50, description="Shaft diameter at the bearing, mm.")],
        radial_load_n: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e6, description="Radial load, N.")],
        axial_load_n: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e6, description="Axial load, N.")] = 0.0,
        speed_rpm: Speed = None,
        required_hours: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1e7, description="Wanted L10h; needs speed_rpm.")] = None,
        required_static_safety: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.5, le=10, description="Wanted static safety.")] = 1.0,
) -> ContractResponse:
    """Deep groove ball bearings for a shaft diameter with their basic rating life (ISO 281) and the smallest one that is enough,
    plus fit suggestions for shaft and housing. Load ratings are typical catalog values; check the maker's data."""
    return _mech_call("drivetrain_ops", "select_bearing", bore_diameter=bore_diameter, radial_load_n=radial_load_n,
                      axial_load_n=axial_load_n, speed_rpm=speed_rpm, required_hours=required_hours,
                      required_static_safety=required_static_safety)


@mcp.tool()
def shaft_create(
        doc_name: DrawingName, segments: Segments, features: Features = None, bore_diameter: HollowBore = None, chamfer: Chamfer = 0.5,
        supports: Annotated[list[ShaftSupport] | None, Field(min_length=2, max_length=2, description="The two bearings, stored for mounting and checking.")] = None,
        loads: Annotated[list[ShaftLoad] | None, Field(max_length=20, description="Loads, stored for checking.")] = None,
        material: Material = "C45_quenched_tempered", position: Position = None, direction: Direction = None, name: Label = None,
) -> ContractResponse:
    """Create a stepped shaft as one solid with shoulder radii, chamfers, keyways, retaining ring grooves, relief grooves, centre
    bores, splines or a through bore. Change it later with part_regenerate."""
    return _mech_call("drivetrain_ops", "create_shaft", doc_name, ("name",), segments=dumped(segments), features=dumped(features),
                      bore_diameter=bore_diameter, chamfer=chamfer, supports=dumped(supports), loads=dumped(loads),
                      material=material, position=position, direction=direction, name=name)


@mcp.tool()
def shaft_mount(
        doc_name: DrawingName,
        shaft_name: Annotated[DrawingName, Field(description="Internal Name of a shaft from shaft_create.")],
        parts: Annotated[list[MountedPart] | None, Field(max_length=20, description="Gears, pulleys or other bored parts to put on the shaft.")] = None,
        spacers: Annotated[list[Spacer] | None, Field(max_length=20, description="Spacer sleeves to create.")] = None,
        bearings: Annotated[bool, Field(strict=True, description="Create the bearings of the supports.")] = True,
        circlips: Annotated[bool, Field(strict=True, description="Create a retaining ring for every groove.")] = True,
        keys: Annotated[bool, Field(strict=True, description="Create a parallel key for every keyway.")] = True,
) -> ContractResponse:
    """Put bearings, keys, retaining rings, spacers and existing wheels onto their places on a shaft. Then run shaft_check."""
    return _mech_call("drivetrain_ops", "mount", doc_name, ("name",), shaft_name=shaft_name, parts=dumped(parts),
                      spacers=dumped(spacers), bearings=bearings, circlips=circlips, keys=keys)


@mcp.tool()
def shaft_check(
        doc_name: DrawingName,
        shaft_name: Annotated[DrawingName, Field(description="Internal Name of a shaft from shaft_create.")],
) -> ContractResponse:
    """Check an assembled shaft: every part sits on a fitting diameter, can be pushed on past the steps, is held axially on both
    sides, nothing overlaps, bearings are at the supports and wheels at the loads. Read-only."""
    return _mech_call("drivetrain_ops", "check", doc_name, shaft_name=shaft_name)


@mcp.tool()
def shaft_data_table(
        doc_name: DrawingName,
        shaft_name: Annotated[DrawingName, Field(description="Internal Name of a shaft from shaft_create.")],
        sheet_name: Label = None,
) -> ContractResponse:
    """Write the steps with tolerance classes, grooves and keyways of a shaft into a new spreadsheet for the drawing."""
    return _mech_call("drivetrain_ops", "data_table", doc_name, ("name",), shaft_name=shaft_name, sheet_name=sheet_name)
