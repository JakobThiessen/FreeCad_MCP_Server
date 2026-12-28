"""MCP tools: sheet metal (opt-in toolset "sheetmetal", needs the SheetMetal workbench in FreeCAD)."""

import xmlrpc.client
from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp import app
from freecad_mcp.app import DrawingName, SubelementSelection, mcp
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure

SheetLength = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=10000, description="Length in mm.")]
SheetThickness = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=50, description="Sheet thickness in mm.")]
SheetRadius = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=1000, description="Inner bend radius in mm.")]
SheetGap = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10000, description="Flange set back from this end of the edge, mm.")]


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
) -> ContractResponse:
    """Bend a flange at edges of a sheet metal part. Edge numbers change afterwards: select again for the next flange."""
    return _sheet_call("add_flange", doc_name=doc_name, selections=[item.model_dump() for item in selections], length_mm=length_mm,
                       angle_deg=angle_deg, radius_mm=radius_mm, length_spec=length_spec, bend_type=bend_type, invert=invert,
                       gap_left_mm=gap_left_mm, gap_right_mm=gap_right_mm, name=name)


@mcp.tool()
def sheetmetal_unfold(
        doc_name: DrawingName,
        selection: Annotated[SubelementSelection, Field(description="Planar face of the part that stays in place while the bends open.")],
        k_factor: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, lt=1, description="ANSI k-factor (neutral line position / thickness), often 0.3..0.5; ask the bending shop.")],
        name: Annotated[DrawingName, Field(description="Label of the flat pattern.")] = "Unfold",
        dxf_path: Annotated[str | None, Field(max_length=1024, description="Also write the flat outline and bend lines to this absolute .dxf path on the FreeCAD host.")] = None,
        overwrite: Annotated[bool, Field(strict=True, description="Replace an existing DXF file.")] = False,
) -> ContractResponse:
    """Unfold a sheet metal part to its flat pattern (solid, sketches, flat_size_mm) and optionally export a DXF for cutting."""
    return _sheet_call("unfold", doc_name=doc_name, selection=selection.model_dump(), k_factor=k_factor, name=name,
                       dxf_path=dxf_path, overwrite=overwrite)
