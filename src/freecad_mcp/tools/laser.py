"""MCP tools: parts for laser cutting (opt-in toolset "laser")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Label, Position, _mech_call

Plate_ = Annotated[DrawingName, Field(description="Internal Name of a flat plate.")]


@mcp.tool()
def laser_profile(
        doc_name: DrawingName,
        material: Annotated[Literal["plywood_3", "plywood_4", "plywood_6", "mdf_3", "mdf_6", "acrylic_3", "acrylic_5", "cardboard_2"], Field(description="Material with starting values.")] = "plywood_3",
        thickness: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.3, le=25, description="Measured thickness, mm.")] = None,
        kerf: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=1, description="Width of the cut, mm.")] = None,
        sheet: Annotated[list[float] | None, Field(min_length=2, max_length=2, description="Sheet [length, width], mm.")] = None,
        min_web: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.3, le=50, description="Narrowest web, mm.")] = None,
        clearance: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=-0.3, le=1, description="Play of slots per side, mm.")] = None,
) -> ContractResponse:
    """Store material and machine values for the other laser tools. Power and speed are set in the laser software."""
    return _mech_call("laser_ops", "set_profile", doc_name, ("name",), material=material, thickness=thickness, kerf=kerf,
                      sheet=sheet, min_web=min_web, clearance=clearance)


@mcp.tool()
def laser_check(doc_name: DrawingName, obj_name: Plate_) -> ContractResponse:
    """Can the part be laser cut: flat, right thickness, square edges, no pockets, webs, small openings, sheet size."""
    return _mech_call("laser_ops", "check", doc_name, obj_name=obj_name)


@mcp.tool()
def laser_box_create(
        doc_name: DrawingName,
        length: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=5, le=2000, description="Outer X, mm.")],
        width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=5, le=2000, description="Outer Y, mm.")],
        height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=5, le=2000, description="Outer Z, mm.")],
        finger: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0.5, le=500, description="Finger width; default 3 x thickness.")] = None,
        lid: Annotated[bool, Field(strict=True, description="With a top plate.")] = True,
        position: Position = None, name: Label = None,
) -> ContractResponse:
    """Create a box from plates with finger joints, material thickness from the laser profile."""
    return _mech_call("laser_ops", "box", doc_name, ("name",), length=length, width=width, height=height, finger=finger,
                      lid=lid, position=position, name=name or "Box")


@mcp.tool()
def laser_tabs(
        doc_name: DrawingName,
        first_name: Annotated[DrawingName, Field(description="Plate whose edge stands on the other; gets the tabs.")],
        second_name: Annotated[DrawingName, Field(description="Plate that gets the slots.")],
        count: Annotated[int | None, Field(strict=True, ge=1, le=50, description="Number of tabs; default by length.")] = None,
        tab_width: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=2, le=500, description="mm.")] = None,
) -> ContractResponse:
    """Plug two plates together at a right angle: tabs on the first, matching slots in the second (also for sheet metal)."""
    return _mech_call("laser_ops", "tabs", doc_name, ("first", "second"), first_name=first_name, second_name=second_name,
                      count=count, tab_width=tab_width)


@mcp.tool()
def laser_engrave(
        doc_name: DrawingName, obj_name: Plate_,
        text: Annotated[str | None, Field(max_length=200, description="Text; default the object's label (e.g. a cut list name).")] = None,
        height: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1, le=300, description="Letter height, mm.")] = 6.0,
        offset: Annotated[list[float] | None, Field(min_length=2, max_length=2, description="Shift from the middle of the face, mm.")] = None,
) -> ContractResponse:
    """Put text on a plate (also wood panels) as outlines on a separate engraving layer for laser_export."""
    return _mech_call("laser_ops", "engrave", doc_name, ("name",), obj_name=obj_name, text=text, height=height, offset=offset)


@mcp.tool()
def laser_export(
        doc_name: DrawingName,
        path: Annotated[str, Field(max_length=1000, description="Absolute .dxf or .svg file.")],
        obj_names: Annotated[list[str] | None, Field(max_length=200, description="Plates; default all laser plates.")] = None,
        overwrite: Annotated[bool, Field(strict=True, description="Replace existing files.")] = False,
        gap: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=50, description="Distance between parts, mm.")] = 2.0,
) -> ContractResponse:
    """Write the cutting file: outlines corrected by half the kerf, laid out on sheets, engravings on layer ENGRAVE."""
    return _mech_call("laser_ops", "export", doc_name, path=path, obj_names=obj_names, overwrite=overwrite, gap=gap)


@mcp.tool()
def laser_test_coupon(doc_name: DrawingName, position: Position = None) -> ContractResponse:
    """Create a test strip with slots of different widths to find kerf and fit on the own machine."""
    return _mech_call("laser_ops", "coupon", doc_name, ("name",), position=position)
