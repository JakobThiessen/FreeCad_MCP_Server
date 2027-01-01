"""MCP tools: sheet metal (opt-in toolset "sheetmetal", needs the SheetMetal workbench in FreeCAD)."""

import xmlrpc.client
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from freecad_mcp import app
from freecad_mcp.app import DrawingName, SubelementSelection, mcp
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure

SheetLength = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=10000, description="Length in mm.")]
SheetThickness = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=50, description="Sheet thickness in mm.")]
SheetRadius = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Inner bend radius in mm.")]
SheetGap = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10000, description="Flange set back from this end of the edge, mm.")]
SheetMiter = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-80, le=80, description="Extra miter cut at this end of the flange, degrees.")]
SheetRelief = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=100, description="Relief cut size in mm.")]


class ShapeRadii(BaseModel):
    """Own inner radius (mm) for single bends of a ready-made shape; bends left out use radius_mm."""
    model_config = ConfigDict(extra="forbid")

    plus_y: SheetRadius | None = None
    minus_y: SheetRadius | None = None
    plus_x: SheetRadius | None = None
    minus_x: SheetRadius | None = None
    flange_plus_y: SheetRadius | None = None
    flange_minus_y: SheetRadius | None = None
    flange_plus_x: SheetRadius | None = None
    flange_minus_x: SheetRadius | None = None


PressSize = Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=5000)]
PressAngle = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=20, le=170)]


class PressBrake(BaseModel):
    """Air bending tools for the collision check, mm and degrees; every value left out takes the default."""
    model_config = ConfigDict(extra="forbid")

    die_opening_mm: PressSize = Field(None, description="V opening; default 8 x thickness.")
    die_angle_deg: PressAngle = Field(None, description="Default 86.")
    die_width_mm: PressSize = Field(None, description="Default max(60, opening + 20).")
    die_height_mm: PressSize = Field(None, description="Die top to table, default 80.")
    table_width_mm: PressSize = Field(None, description="Lower beam, default 100.")
    punch: Literal["straight", "gooseneck"] | None = Field(None, description="Default straight.")
    punch_angle_deg: PressAngle = Field(None, description="Default 86.")
    punch_width_mm: PressSize = Field(None, description="Default 20.")
    punch_height_mm: PressSize = Field(None, description="Punch tip to upper beam, default 120.")
    gooseneck_depth_mm: PressSize = Field(None, description="Neck relief behind the tip line, default 30.")
    punch_profile_mm: list[Annotated[list[Annotated[float, Field(allow_inf_nan=False, ge=-5000, le=5000)]],
                                     Field(min_length=2, max_length=2)]] | None = Field(
        None, min_length=3, max_length=64, description="Own punch outline [[x, z], ...], tip at [0, 0], z up to the beam; replaces punch.")
    beam_width_mm: PressSize = Field(None, description="Upper beam, default 100.")


def _sheet_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.sheetmetal_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def sheetmetal_create_base(
        doc_name: DrawingName,
        sketch_name: Annotated[DrawingName, Field(description="Sketch: closed outline for a flat plate, open polyline for a bent profile.")],
        thickness_mm: SheetThickness, radius_mm: SheetRadius = 1.0,
        length_mm: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, le=10000, description="Extrusion length in mm; required for an open profile, ignored for a closed one.")] = None,
        bend_side: Annotated[Literal["Outside", "Inside", "Middle"], Field(description="Side of the profile the material is on (open profile).")] = "Outside",
        reverse: Annotated[bool, Field(strict=True, description="Extrude the other way.")] = False,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "BaseWall",
) -> ContractResponse:
    """Start a sheet metal part from a sketch (in a PartDesign Body if the sketch is in one). Needs the SheetMetal workbench."""
    return _sheet_call("create_base", doc_name=doc_name, sketch_name=sketch_name, thickness_mm=thickness_mm, radius_mm=radius_mm,
                       length_mm=length_mm, bend_side=bend_side, reverse=reverse, name=name)


@mcp.tool()
def sheetmetal_add_flange(
        doc_name: DrawingName,
        selections: Annotated[list[SubelementSelection], Field(min_length=1, max_length=32, description="Edges (or thin side faces) of the current sheet metal feature, from list_subelements/select_subelement.")],
        length_mm: SheetLength,
        angle_deg: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=180, description="Bend angle in degrees.")] = 90.0,
        radius_mm: SheetRadius = 1.0,
        length_spec: Annotated[Literal["Leg", "Outer Sharp", "Inner Sharp", "Tangential"], Field(description="How length_mm is measured; Leg = straight part after the bend.")] = "Leg",
        bend_type: Annotated[Literal["Material Outside", "Material Inside", "Thickness Outside", "Offset"], Field(description="Where the flange sits relative to the edge.")] = "Material Outside",
        invert: Annotated[bool, Field(strict=True, description="Bend to the other side.")] = False,
        gap_left_mm: SheetGap = 0.0, gap_right_mm: SheetGap = 0.0,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "Flange",
        miter_left_deg: SheetMiter = 0.0, miter_right_deg: SheetMiter = 0.0,
        auto_miter: Annotated[bool, Field(strict=True, description="Cut neighbouring flanges at corners so they do not overlap; off as soon as a miter angle is given.")] = True,
        relief_type: Annotated[Literal["Rectangle", "Round"], Field(description="Shape of the relief cut at the ends of a flange that does not span the whole edge.")] = "Rectangle",
        relief_width_mm: SheetRelief = 0.8, relief_depth_mm: SheetRelief = 1.0,
) -> ContractResponse:
    """Bend a flange at edges of a sheet metal part. Edge numbers change afterwards: select again for the next flange."""
    return _sheet_call("add_flange", doc_name=doc_name, selections=[item.model_dump() for item in selections], length_mm=length_mm,
                       angle_deg=angle_deg, radius_mm=radius_mm, length_spec=length_spec, bend_type=bend_type, invert=invert,
                       gap_left_mm=gap_left_mm, gap_right_mm=gap_right_mm, name=name, miter_left_deg=miter_left_deg,
                       miter_right_deg=miter_right_deg, auto_miter=auto_miter, relief_type=relief_type,
                       relief_width_mm=relief_width_mm, relief_depth_mm=relief_depth_mm)


@mcp.tool()
def sheetmetal_add_hem(
        doc_name: DrawingName,
        selections: Annotated[list[SubelementSelection], Field(min_length=1, max_length=32, description="Edges of the current sheet metal feature.")],
        hem_type: Annotated[Literal["Flat", "Open", "Teardrop", "Rolled"], Field(description="Flat: folded back onto the sheet; Open: with a gap (opening_mm); Teardrop: loop with radius_mm; Rolled: rolled edge.")] = "Flat",
        width_mm: SheetLength = 10.0,
        opening_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Gap of an Open hem, mm.")] = 1.0,
        radius_mm: SheetRadius = 1.0,
        bend_type: Annotated[Literal["Material Outside", "Material Inside", "Thickness Outside"], Field(description="Where the hem sits relative to the edge.")] = "Material Outside",
        invert: Annotated[bool, Field(strict=True, description="Hem to the other side.")] = False,
        gap_left_mm: SheetGap = 0.0, gap_right_mm: SheetGap = 0.0,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "Hem",
) -> ContractResponse:
    """Hem (fold back or roll) edges of a sheet metal part. width_mm must be at least radius plus thickness for Teardrop/Open."""
    return _sheet_call("add_hem", doc_name=doc_name, selections=[item.model_dump() for item in selections], hem_type=hem_type,
                       width_mm=width_mm, opening_mm=opening_mm, radius_mm=radius_mm, bend_type=bend_type, invert=invert,
                       gap_left_mm=gap_left_mm, gap_right_mm=gap_right_mm, name=name)


@mcp.tool()
def sheetmetal_fold(
        doc_name: DrawingName,
        selection: Annotated[SubelementSelection, Field(description="Planar sheet face carrying the bend line (select it after creating the sketch).")],
        sketch_name: Annotated[DrawingName, Field(description="Sketch with one straight line on that face, reaching past both edges (e.g. create_sketch offset = thickness).")],
        angle_deg: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, lt=180, description="Bend angle in degrees.")] = 90.0,
        radius_mm: SheetRadius = 1.0,
        position: Annotated[Literal["middle", "backward", "forward", "intersection of planes"], Field(description="Where the bend zone lies relative to the line.")] = "middle",
        bend_down: Annotated[bool, Field(strict=True, description="Bend against the face normal instead of towards it.")] = False,
        move_other_side: Annotated[bool, Field(strict=True, description="Turn the other side of the line.")] = False,
        k_factor: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, lt=1, description="Neutral line used to size the bend zone.")] = 0.4,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "Fold",
) -> ContractResponse:
    """Bend a flat sheet along a sketch line; the flat size of the part stays what it was."""
    return _sheet_call("fold", doc_name=doc_name, selection=selection.model_dump(), sketch_name=sketch_name, angle_deg=angle_deg,
                       radius_mm=radius_mm, position=position, bend_down=bend_down, move_other_side=move_other_side,
                       k_factor=k_factor, name=name)


@mcp.tool()
def sheetmetal_create_shape(
        doc_name: DrawingName,
        shape_type: Annotated[Literal["Flat", "L-Shape", "U-Shape", "Tub", "Hat", "Box"], Field(description="Tub: four walls; Hat: walls with flanges turned outwards; Box: walls with flanges turned inwards.")],
        thickness_mm: SheetThickness, length_mm: SheetLength, width_mm: SheetLength,
        height_mm: SheetLength = 10.0, flange_width_mm: SheetLength = 5.0, radius_mm: SheetRadius = 1.0,
        fill_gaps: Annotated[bool, Field(strict=True, description="Extend walls and flanges to close the corners.")] = True,
        name: Annotated[DrawingName, Field(description="Label of the new part.")] = "Shape",
        radii_mm: Annotated[ShapeRadii | None, Field(description="Different radius per bend: walls by side (L-Shape: plus_y; U-Shape: plus_y, minus_y; Tub/Hat/Box: all four), flange_* for the upper flanges of Hat/Box.")] = None,
) -> ContractResponse:
    """A ready-made sheet metal shape with outer sizes: length along X, width along Y, centred, base at z = 0.

    With radii_mm the shape is a plate plus flange features; corners between different features stay open.
    """
    return _sheet_call("create_shape", doc_name=doc_name, shape_type=shape_type, thickness_mm=thickness_mm, length_mm=length_mm,
                       width_mm=width_mm, height_mm=height_mm, flange_width_mm=flange_width_mm, radius_mm=radius_mm,
                       fill_gaps=fill_gaps, name=name, radii_mm=None if radii_mm is None else radii_mm.model_dump())


@mcp.tool()
def sheetmetal_from_solid(
        doc_name: DrawingName,
        selections: Annotated[list[SubelementSelection], Field(min_length=1, max_length=64, description="Faces to remove (at least one, the opening) and edges to rip, all of one solid.")],
        thickness_mm: SheetThickness, radius_mm: SheetRadius = 1.0,
        invert: Annotated[bool, Field(strict=True, description="Put the material on the other side of the solid's faces.")] = False,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "SolidToSheet",
) -> ContractResponse:
    """Turn a solid (e.g. a box) into a bent sheet part that can be unfolded; unselected edges between kept faces become bends."""
    return _sheet_call("from_solid", doc_name=doc_name, selections=[item.model_dump() for item in selections],
                       thickness_mm=thickness_mm, radius_mm=radius_mm, invert=invert, name=name)


@mcp.tool()
def sheetmetal_rip(
        doc_name: DrawingName,
        selections: Annotated[list[SubelementSelection], Field(min_length=1, max_length=32, description="Edges where two walls of a thin-walled solid meet.")],
        gap_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=100, description="Width of the opening, mm.")] = 1.0,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "Rip",
) -> ContractResponse:
    """Cut open corners of a thin-walled solid (junction) so that it can be unfolded."""
    return _sheet_call("rip", doc_name=doc_name, selections=[item.model_dump() for item in selections], gap_mm=gap_mm, name=name)


@mcp.tool()
def sheetmetal_corner_relief(
        doc_name: DrawingName,
        selections: Annotated[list[SubelementSelection], Field(min_length=2, max_length=2, description="One straight edge of each of the two bends that meet at the corner.")],
        relief_type: Annotated[Literal["Circle", "Circle-Scaled", "Square", "Square-Scaled", "Weld", "Weld-Scaled"], Field(description="Shape of the relief; -Scaled uses size_ratio instead of size_mm.")] = "Circle",
        size_mm: SheetRelief = 3.0,
        size_ratio: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=20, description="For -Scaled types.")] = 1.5,
        k_factor: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, lt=1, description="Neutral line used to place the relief.")] = 0.4,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "CornerRelief",
) -> ContractResponse:
    """Add a relief cut where two bends meet at a corner."""
    return _sheet_call("corner_relief", doc_name=doc_name, selections=[item.model_dump() for item in selections],
                       relief_type=relief_type, size_mm=size_mm, size_ratio=size_ratio, k_factor=k_factor, name=name)


@mcp.tool()
def sheetmetal_cutout(
        doc_name: DrawingName,
        selection: Annotated[SubelementSelection, Field(description="Sheet face to cut into (select it after creating the sketch).")],
        sketch_name: Annotated[DrawingName, Field(description="Sketch with closed outlines, projected along its normal through the sheet.")],
        outside: Annotated[bool, Field(strict=True, description="Keep what is inside the outline instead of removing it.")] = False,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "Cutout",
) -> ContractResponse:
    """Cut holes or openings through a sheet metal part, also across bends, so that it still unfolds."""
    return _sheet_call("cutout", doc_name=doc_name, selection=selection.model_dump(), sketch_name=sketch_name,
                       outside=outside, name=name)


@mcp.tool()
def sheetmetal_add_forming(
        doc_name: DrawingName,
        selection: Annotated[SubelementSelection, Field(description="Planar sheet face to stamp into (select it last, after tool and sketch exist).")],
        tool_selections: Annotated[list[SubelementSelection], Field(min_length=1, max_length=16, description="Faces of a separate tool solid: first the planar mounting face, then faces to leave open in the stamp.")],
        sketch_name: Annotated[DrawingName | None, Field(description="Sketch on the sheet face; one stamp at every point or circle centre. Without it one stamp at the face centre plus offset.")] = None,
        offset_x_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-10000, le=10000, description="Global X offset from the face centre, mm.")] = 0.0,
        offset_y_mm: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-10000, le=10000, description="Global Y offset from the face centre, mm.")] = 0.0,
        angle_deg: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Turn of the tool about the face normal.")] = 0.0,
        name: Annotated[DrawingName, Field(description="Label of the new feature.")] = "Forming",
) -> ContractResponse:
    """Emboss the shape of a tool solid into the sheet; it protrudes on the side opposite the selected face.

    Returns stretch_percent and mean_thickness_mm (estimate from the solid): a large stretch means the part cannot be made so.
    """
    return _sheet_call("add_forming", doc_name=doc_name, selection=selection.model_dump(),
                       tool_selections=[item.model_dump() for item in tool_selections], sketch_name=sketch_name,
                       offset_x_mm=offset_x_mm, offset_y_mm=offset_y_mm, angle_deg=angle_deg, name=name)


@mcp.tool()
def sheetmetal_bend_table(
        doc_name: DrawingName,
        selection: Annotated[SubelementSelection, Field(description="Planar reference face; up/down is seen with this face on top.")],
        k_factor: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, lt=1, description="ANSI k-factor for allowance and deduction; or give material_sheet; without both only geometry.")] = None,
        material_sheet: Annotated[DrawingName | None, Field(description="Material spreadsheet as for sheetmetal_unfold.")] = None,
        csv_path: Annotated[str | None, Field(max_length=1024, description="Also write the table to this absolute .csv path (semicolon separated) on the FreeCAD host.")] = None,
        overwrite: Annotated[bool, Field(strict=True, description="Replace an existing CSV file.")] = False,
        press_brake: Annotated[PressBrake | None, Field(description="Check the bend order for collisions on this press brake; {} uses the default tools.")] = None,
) -> ContractResponse:
    """List every bend of a sheet part and suggest a bend order. Changes nothing.

    Per bend: direction, angle, inner radius, bend line length, flange length, allowance, deduction and, with a k-factor, the
    bend line in the flat pattern (flat_line_mm, origin at the lower left corner of flat_size_mm, seen from the selected face).
    bend_order is a heuristic from the geometry (outermost bends first) with a reason per step. With press_brake, each step
    is checked against punch, die and beams and another order is searched on collision (only parts with parallel bends;
    otherwise press_brake.status is not_checked, which does not mean free). Different radii per flange: one sheetmetal_add_flange call per radius.
    """
    return _sheet_call("bend_table", doc_name=doc_name, selection=selection.model_dump(), k_factor=k_factor,
                       material_sheet=material_sheet, csv_path=csv_path, overwrite=overwrite,
                       press_brake=press_brake.model_dump(exclude_none=True) if press_brake else None)


@mcp.tool()
def sheetmetal_unfold(
        doc_name: DrawingName,
        selection: Annotated[SubelementSelection, Field(description="Planar face of the part that stays in place while the bends open.")],
        k_factor: Annotated[float | None, Field(strict=True, allow_inf_nan=False, gt=0, lt=1, description="ANSI k-factor (neutral line position / thickness), often 0.3..0.5; ask the bending shop. Or give material_sheet.")] = None,
        name: Annotated[DrawingName, Field(description="Label of the flat pattern.")] = "Unfold",
        dxf_path: Annotated[str | None, Field(max_length=1024, description="Also write the flat outline and bend lines to this absolute .dxf path on the FreeCAD host.")] = None,
        overwrite: Annotated[bool, Field(strict=True, description="Replace an existing DXF file.")] = False,
        material_sheet: Annotated[DrawingName | None, Field(description="Instead of k_factor: spreadsheet with A1 'Radius / Thickness', B1 'K-factor (ANSI)' or '(DIN)', then ascending radius/thickness in A and k in B. Between rows the result's table_rule applies (linear, or next higher row).")] = None,
) -> ContractResponse:
    """Unfold a sheet metal part to its flat pattern (solid, sketches, flat_size_mm) and optionally export a DXF for cutting."""
    return _sheet_call("unfold", doc_name=doc_name, selection=selection.model_dump(), k_factor=k_factor, name=name,
                       dxf_path=dxf_path, overwrite=overwrite, material_sheet=material_sheet)
