"""MCP tools: designing parts for 3D printing (opt-in toolset "printing")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Position, _mech_call

Part_ = Annotated[DrawingName, Field(description="Internal Name of an object with one solid.")]
Profile = Annotated[Literal["fdm_pla", "fdm_petg", "fdm_abs", "resin"] | None, Field(description="Default: the profile stored in the document, else fdm_pla.")]
Point = Annotated[list[float] | None, Field(min_length=3, max_length=3, description="[x, y, z].")]
Value = Annotated[float | None, Field(strict=True, allow_inf_nan=False, description="mm; default from the profile.")]


@mcp.tool()
def print_profile(
        doc_name: DrawingName,
        profile: Annotated[Literal["fdm_pla", "fdm_petg", "fdm_abs", "resin"], Field(description="Starting values.")] = "fdm_pla",
        build: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="Build volume [x, y, z], mm.")] = None,
        nozzle: Value = None, layer: Value = None,
        max_overhang: Annotated[float | None, Field(strict=True, allow_inf_nan=False, description="Degrees from vertical that print without support.")] = None,
        press: Value = None, slide: Value = None, loose: Value = None, hole_allowance: Value = None,
        shrink_percent: Annotated[float | None, Field(strict=True, allow_inf_nan=False, description="Material shrinkage.")] = None,
) -> ContractResponse:
    """Store printer and material values (build volume, nozzle, clearances) in the document for the other print tools."""
    return _mech_call("print_ops", "set_profile", doc_name, ("name",), profile=profile, build=build, nozzle=nozzle, layer=layer,
                      max_overhang=max_overhang, press=press, slide=slide, loose=loose, hole_allowance=hole_allowance,
                      shrink_percent=shrink_percent)


@mcp.tool()
def print_check(doc_name: DrawingName, obj_name: Part_, profile: Profile = None) -> ContractResponse:
    """Check a part as it lies (+Z up) for 3D printing: overhangs, bridges, thin walls, small holes, size, bed contact."""
    return _mech_call("print_ops", "check", doc_name, obj_name=obj_name, profile=profile)


@mcp.tool()
def print_orient(
        doc_name: DrawingName, obj_name: Part_,
        load_direction: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="Direction of the main load; kept within the layers.")] = None,
        apply: Annotated[bool, Field(strict=True, description="Turn the part into the best position and set it on the bed.")] = False,
        profile: Profile = None,
) -> ContractResponse:
    """Compare print positions by support, height, bed contact and layer direction."""
    return _mech_call("print_ops", "orient", doc_name, ("name",), obj_name=obj_name, load_direction=load_direction, apply=apply,
                      profile=profile)


@mcp.tool()
def print_fit(
        doc_name: DrawingName, obj_name: Part_,
        fit: Annotated[Literal["press", "slide", "loose"], Field(description="How the mating part should sit.")] = "slide",
        faces: Annotated[list[str] | None, Field(max_length=100, description="Cylindrical faces like 'Face3'; default all.")] = None,
        profile: Profile = None,
) -> ContractResponse:
    """Make a copy of the part with holes widened and pins slimmed by the printer's clearance."""
    return _mech_call("print_ops", "fit", doc_name, ("name",), obj_name=obj_name, fit=fit, faces=faces, profile=profile)


@mcp.tool()
def print_feature(
        doc_name: DrawingName, obj_name: Part_,
        kind: Annotated[Literal["heat_insert", "nut_pocket", "snap_hook", "film_hinge", "bed_chamfer", "bridge_membrane"], Field(description="Feature.")],
        position: Point = None,
        direction: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="Into the material (hole, pocket, hinge) or where the hook points; default -Z.")] = None,
        size: Annotated[str | None, Field(max_length=10, description="Thread size M2..M8 for insert and nut.")] = None,
        length: Value = None, width: Value = None, thickness: Value = None,
        hook: Annotated[float | None, Field(strict=True, allow_inf_nan=False, description="Barb of the snap hook, mm.")] = None,
        diameter: Value = None,
        along: Annotated[list[float] | None, Field(min_length=3, max_length=3, description="Barb side (snap hook) or hinge line.")] = None,
        profile: Profile = None,
) -> ContractResponse:
    """Add a printing feature to a copy of the part: heat set insert hole, nut pocket, snap hook, film hinge, bed chamfer or bridge membrane."""
    return _mech_call("print_ops", "add_feature", doc_name, ("name",), obj_name=obj_name, kind=kind, position=position,
                      direction=direction, size=size, length=length, width=width, thickness=thickness, hook=hook,
                      diameter=diameter, along=along, profile=profile)


@mcp.tool()
def print_split(
        doc_name: DrawingName, obj_name: Part_,
        axis: Annotated[Literal["x", "y", "z"], Field(description="Normal of the cut plane.")] = "z",
        at: Annotated[float | None, Field(strict=True, allow_inf_nan=False, description="Coordinate of the cut; default the middle.")] = None,
        dowels: Annotated[int, Field(strict=True, ge=0, le=12, description="Number of dowels.")] = 2,
        dowel_diameter: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=2, le=30, description="mm.")] = 5.0,
        profile: Profile = None,
        connector: Annotated[Literal["dowel", "dovetail"], Field(description="Dowel pins or a sliding dovetail.")] = "dowel",
        key_width: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=3, le=100, description="Dovetail neck width in mm; default a third of the cut.")] = None,
        slide_axis: Annotated[Literal["x", "y", "z"] | None, Field(description="Direction the dovetail halves are pushed together.")] = None,
) -> ContractResponse:
    """Split a part that is too large into two halves with dowel pins or a sliding dovetail."""
    return _mech_call("print_ops", "split", doc_name, ("parts", "dowels"), obj_name=obj_name, axis=axis, at=at, dowels=dowels,
                      dowel_diameter=dowel_diameter, profile=profile, connector=connector, key_width=key_width,
                      slide_axis=slide_axis)


@mcp.tool()
def print_calibration(
        doc_name: DrawingName,
        kind: Annotated[Literal["clearance", "holes", "overhang"], Field(description="Test piece.")] = "clearance",
        position: Position = None,
) -> ContractResponse:
    """Create a test print whose measurements give the values for print_profile."""
    return _mech_call("print_ops", "calibration", doc_name, ("parts",), kind=kind, position=position)
