"""MCP tools: gears and drive wheels (opt-in toolset "gear")."""

import xmlrpc.client
from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp import app
from freecad_mcp.app import DrawingName, Vector3, mcp
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure

Module = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.2, le=50, description="Normal module in mm.")]
Teeth = Annotated[int, Field(strict=True, ge=5, le=400, description="Number of teeth.")]
Width = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=2000, description="Face width in mm; default 10 x module.")]
PressureAngle = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=10, le=35, description="Normal pressure angle in degrees.")]
HelixAngle = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-45, le=45, description="Helix angle in degrees; 0 = straight, positive = right hand.")]
Shift = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-1, le=1, description="Profile shift coefficient x (times module).")]
Backlash = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10, description="Reduction of the tooth thickness on the pitch circle, mm (pairs: total, split between both gears).")]
Bore = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=4000, description="Bore diameter in mm.")]
Keyway = Annotated[bool, Field(strict=True, description="Cut a DIN 6885 hub keyway into the bore.")]
Rim = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Ring gear: material outside the tooth root, mm; default 2 x module.")]
Position = Annotated[Vector3 | None, Field(description="[x, y, z] in mm: centre of the face the part starts at.")]
Label = Annotated[DrawingName | None, Field(description="Label of the new object.")]


def _gear_call(function: str, doc_name: str | None = None, names: tuple = (), **arguments) -> ContractResponse:
    try:
        if doc_name is not None:
            arguments["doc_name"] = doc_name
        result = app._conn.call_function("freecad_ai_bridge.gear_ops", function, **arguments)
        made = []
        for key in names:
            value = result.get(key)
            made += value if isinstance(value, list) else [value] if value else []
        return ContractResponse(status="success", data=result, references=[{"document": doc_name, "object": item} for item in made],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def gear_design(
        module: Module, teeth1: Teeth, teeth2: Annotated[Teeth | None, Field(description="Second gear; leave out for a single gear.")] = None,
        pressure_angle: PressureAngle = 20.0, helix_angle: HelixAngle = 0.0, profile_shift1: Shift = None, profile_shift2: Shift = None,
        centre_distance: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100000, description="Wanted centre distance in mm; the profile shifts are then calculated.")] = None,
        backlash: Backlash = 0.0, internal: Annotated[bool, Field(strict=True, description="Gear 2 is a ring gear with internal teeth.")] = False,
        width: Width = None,
        torque_nm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e7, description="Torque on gear 1 in Nm: tooth forces and safety estimate.")] = None,
        speed_rpm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1e6, description="Speed of gear 1 in rpm.")] = None,
        material1: Annotated[Literal["16MnCr5_case_hardened", "42CrMo4_quenched_tempered", "C45_normalized", "GJS600"], Field(description="Material of gear 1.")] = "16MnCr5_case_hardened",
        material2: Annotated[Literal["16MnCr5_case_hardened", "42CrMo4_quenched_tempered", "C45_normalized", "GJS600"], Field(description="Material of gear 2.")] = "16MnCr5_case_hardened",
        load_factor: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=10, description="Overall load factor (application, dynamics, load distribution).")] = 1.5,
) -> ContractResponse:
    """Calculate a gear or gear pair without creating anything: diameters, centre distance, profile shifts, contact ratio, undercut,
    span and ball measures for inspection, forces and an estimated tooth root/flank safety (not a certified strength proof)."""
    return _gear_call("design", module=module, teeth1=teeth1, teeth2=teeth2, pressure_angle=pressure_angle, helix_angle=helix_angle,
                      profile_shift1=profile_shift1, profile_shift2=profile_shift2, centre_distance=centre_distance, backlash=backlash,
                      internal=internal, width=width, torque_nm=torque_nm, speed_rpm=speed_rpm, material1=material1,
                      material2=material2, load_factor=load_factor)


@mcp.tool()
def gear_create(
        doc_name: DrawingName, module: Module,
        teeth: Annotated[int, Field(strict=True, ge=1, le=400, description="Number of teeth (rack: number of pitches).")],
        kind: Annotated[Literal["external", "internal", "rack"], Field(description="External gear, ring gear or rack.")] = "external",
        width: Width = None, pressure_angle: PressureAngle = 20.0, helix_angle: HelixAngle = 0.0, profile_shift: Shift = None,
        backlash: Backlash = 0.0,
        double_helical: Annotated[bool, Field(strict=True, description="Herringbone teeth; needs helix_angle.")] = False,
        bore_diameter: Bore = None, keyway: Keyway = False,
        hub_diameter: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=5000, description="Hub diameter in mm (with hub_length).")] = None,
        hub_length: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=2000, description="Hub length beyond the face width, mm.")] = None,
        rim_thickness: Rim = None,
        base_height: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=500, description="Rack: material below the tooth root, mm; default 2 x module.")] = None,
        position: Position = None,
        direction: Annotated[Vector3 | None, Field(description="Direction of the gear axis; default [0, 0, 1].")] = None,
        rotation: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Turn about the own axis in degrees; tooth 1 points to +X at 0.")] = 0.0,
        name: Label = None,
) -> ContractResponse:
    """Create one gear with exact involute flanks and the root curve of a rack tool (undercut shows in the model): external,
    internal or rack, straight, helical or herringbone, with bore, keyway and hub. Change it later with part_regenerate."""
    return _gear_call("create_gear", doc_name, ("name",), module=module, teeth=teeth, kind=kind, width=width,
                      pressure_angle=pressure_angle, helix_angle=helix_angle, profile_shift=profile_shift or 0.0,
                      backlash=backlash, double_helical=double_helical, bore_diameter=bore_diameter, keyway=keyway,
                      hub_diameter=hub_diameter, hub_length=hub_length, rim_thickness=rim_thickness, base_height=base_height,
                      position=position, direction=direction, rotation=rotation, name=name)


@mcp.tool()
def gear_create_pair(
        doc_name: DrawingName, module: Module, teeth1: Teeth, teeth2: Teeth, width: Width = None,
        pressure_angle: PressureAngle = 20.0, helix_angle: HelixAngle = 0.0, profile_shift1: Shift = None, profile_shift2: Shift = None,
        centre_distance: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=100000, description="Wanted centre distance in mm; the profile shifts are then calculated.")] = None,
        backlash: Backlash = 0.0, internal: Annotated[bool, Field(strict=True, description="Gear 2 is a ring gear around gear 1.")] = False,
        bore1: Bore = None, bore2: Bore = None, keyway: Keyway = False, rim_thickness: Rim = None, position: Position = None,
        name: Label = None,
) -> ContractResponse:
    """Create two gears that mesh: placed at the right centre distance along +X, teeth phased, helix hands matched, ring teeth
    shortened where they would interfere. Axes are parallel to Z. Check with gear_check."""
    return _gear_call("create_pair", doc_name, ("gear1", "gear2"), module=module, teeth1=teeth1, teeth2=teeth2, width=width,
                      pressure_angle=pressure_angle, helix_angle=helix_angle, profile_shift1=profile_shift1,
                      profile_shift2=profile_shift2, centre_distance=centre_distance, backlash=backlash, internal=internal,
                      bore1=bore1, bore2=bore2, keyway=keyway, rim_thickness=rim_thickness, position=position, name=name)


@mcp.tool()
def gear_create_planetary(
        doc_name: DrawingName, module: Module, sun_teeth: Teeth, planet_teeth: Teeth,
        planets: Annotated[int, Field(strict=True, ge=1, le=12, description="Number of equally spaced planets.")] = 3,
        width: Width = None, pressure_angle: PressureAngle = 20.0, helix_angle: HelixAngle = 0.0, backlash: Backlash = 0.0,
        sun_bore: Bore = None, planet_bore: Bore = None, rim_thickness: Rim = None, position: Position = None,
) -> ContractResponse:
    """Create a planetary set (sun, planets, ring with sun + 2 x planet teeth), phased to mesh; refuses tooth numbers that cannot be
    assembled or planets that would touch. Returns the ratios. Carrier and bearings are not created."""
    return _gear_call("create_planetary", doc_name, ("sun", "planets", "ring"), module=module, sun_teeth=sun_teeth,
                      planet_teeth=planet_teeth, planets=planets, width=width, pressure_angle=pressure_angle,
                      helix_angle=helix_angle, backlash=backlash, sun_bore=sun_bore, planet_bore=planet_bore,
                      rim_thickness=rim_thickness, position=position)


@mcp.tool()
def gear_check(
        doc_name: DrawingName,
        gear1_name: Annotated[DrawingName, Field(description="Internal Name of a gear made by this server.")],
        gear2_name: Annotated[DrawingName, Field(description="Internal Name of the mating gear (may be a ring gear).")],
        steps: Annotated[int, Field(strict=True, ge=1, le=48, description="Positions checked within one tooth pitch.")] = 8,
) -> ContractResponse:
    """Do two gears work together as they are placed? Compares module, angle, helix hand, axes and centre distance and turns both
    through one pitch to find colliding teeth. Read-only."""
    return _gear_call("check_pair", doc_name, gear1_name=gear1_name, gear2_name=gear2_name, steps=steps)


@mcp.tool()
def gear_data_table(
        doc_name: DrawingName,
        obj_name: Annotated[DrawingName, Field(description="Internal Name of a gear, rack or drive wheel made by this server.")],
        sheet_name: Label = None,
) -> ContractResponse:
    """Write the gear data (teeth, module, diameters, span and ball measure) into a new spreadsheet; put it on a drawing with
    techdraw_create_bom_table (cell_range from the result)."""
    return _gear_call("data_table", doc_name, ("name",), obj_name=obj_name, sheet_name=sheet_name)


@mcp.tool()
def gear_create_wheel(
        doc_name: DrawingName,
        kind: Annotated[Literal["sprocket", "pulley", "spline_shaft", "spline_hub"], Field(description="Chain sprocket, timing belt pulley, involute spline shaft or hub.")],
        teeth: Annotated[int, Field(strict=True, ge=6, le=200, description="Number of teeth.")],
        chain: Annotated[Literal["06B", "08B", "10B", "12B", "16B"] | None, Field(description="Sprocket: ISO 606 chain.")] = None,
        profile: Annotated[Literal["gt2", "htd3m", "htd5m"] | None, Field(description="Pulley: belt profile.")] = None,
        module: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.25, le=10, description="Spline: module in mm.")] = None,
        width: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.5, le=1000, description="Width in mm; a default per kind.")] = None,
        flanges: Annotated[bool, Field(strict=True, description="Pulley: 1 mm flanges on both sides.")] = True,
        outer_diameter: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=2000, description="Spline hub: outside diameter in mm.")] = None,
        clearance: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1, description="Spline hub: play per flank side in mm.")] = 0.05,
        bore_diameter: Bore = None, keyway: Keyway = False, position: Position = None,
        direction: Annotated[Vector3 | None, Field(description="Direction of the axis; default [0, 0, 1].")] = None,
        name: Label = None,
) -> ContractResponse:
    """Create a chain sprocket, a timing belt pulley (GT2, HTD) or an involute spline shaft or hub. Simplified tooth forms, see the
    warnings of the result. Change it later with part_regenerate."""
    return _gear_call("create_wheel", doc_name, ("name",), kind=kind, teeth=teeth, chain=chain, profile=profile, module=module,
                      width=width, flanges=flanges, outer_diameter=outer_diameter, clearance=clearance,
                      bore_diameter=bore_diameter, keyway=keyway, position=position, direction=direction, name=name)
