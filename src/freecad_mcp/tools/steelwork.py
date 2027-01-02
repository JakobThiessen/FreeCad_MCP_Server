"""MCP tools: steel members, bolted connections, checks and saw list (opt-in toolset "steelwork")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Label, _mech_call

Point = Annotated[list[float], Field(min_length=3, max_length=3, description="Point [x, y, z], mm.")]
Bolt = Annotated[Literal["M10", "M12", "M16", "M20", "M24", "M27", "M30"], Field(description="Bolt size.")]
Member = Annotated[DrawingName, Field(description="Internal Name of a member from steel_profile_create.")]
Miter = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-60, le=60, description="Saw angle across the height, degrees.")]
Plate = Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=3, le=2000, description="mm; chosen if omitted.")]


@mcp.tool()
def steel_profile_create(
        doc_name: DrawingName,
        profile: Annotated[str, Field(max_length=40, description="'IPE 200', 'HEA 160', 'HEB 200', 'UPN 120', 'SHS 80x4', 'RHS 120x60x5', 'CHS 88.9x4', 'L 60x6', 'FL 80x8'.")],
        start: Point, end: Point,
        roll: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-360, le=360, description="Turn about the member axis, degrees.")] = 0.0,
        miter_start: Miter = 0.0, miter_end: Miter = 0.0, name: Label = None,
) -> ContractResponse:
    """Create a steel member with its real cross section from one point to another; horizontal members stand web upright."""
    return _mech_call("steel_ops", "create_profile", doc_name, ("name",), profile=profile, start=start, end=end, roll=roll,
                      miter_start=miter_start, miter_end=miter_end, name=name)


@mcp.tool()
def steel_end_plate(
        doc_name: DrawingName, member_name: Member,
        end: Annotated[Literal["start", "end"], Field(description="Which end of the member.")] = "start",
        kind: Annotated[Literal["base_plate", "end_plate"], Field(description="Base plate with room for anchors, or end plate.")] = "base_plate",
        thickness: Plate = None, width: Plate = None, height: Plate = None, bolt: Bolt = "M16",
        columns: Annotated[int, Field(strict=True, ge=1, le=6, description="Bolt columns across the width.")] = 2,
        rows: Annotated[int, Field(strict=True, ge=1, le=6, description="Bolt rows across the height.")] = 2,
        pitch_x: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=2000, description="Column distance, mm.")] = None,
        pitch_y: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=0, le=2000, description="Row distance, mm.")] = None,
) -> ContractResponse:
    """Weld a base or end plate with bolt holes to one end of a member; reports distances that are too small."""
    return _mech_call("steel_ops", "connect_end", doc_name, ("name",), member_name=member_name, end=end, kind=kind,
                      thickness=thickness, width=width, height=height, bolt=bolt, columns=columns, rows=rows,
                      pitch_x=pitch_x, pitch_y=pitch_y)


@mcp.tool()
def steel_splice(
        doc_name: DrawingName, first_name: Member, second_name: Member, bolt: Bolt = "M16",
        plate_thickness: Annotated[float | None, Field(strict=True, allow_inf_nan=False, ge=3, le=40, description="mm.")] = None,
        rows: Annotated[int, Field(strict=True, ge=1, le=6, description="Bolt rows in the web.")] = 2,
) -> ContractResponse:
    """Splice two collinear I or U members end to end with bolted web plates; drills the webs."""
    return _mech_call("steel_ops", "splice", doc_name, ("plates",), first_name=first_name, second_name=second_name, bolt=bolt,
                      plate_thickness=plate_thickness, rows=rows)


@mcp.tool()
def steel_gusset(
        doc_name: DrawingName, first_name: Member, second_name: Member,
        thickness: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=3, le=40, description="Plate thickness, mm.")] = 10.0,
        leg: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=60, le=2000, description="Length along each member from the node, mm.")] = 250.0,
        bolt: Bolt = "M12",
        bolts_per_member: Annotated[int, Field(strict=True, ge=1, le=6, description="Bolts into each member.")] = 2,
) -> ContractResponse:
    """Bolt a gusset plate beside the webs of two members that meet at one end."""
    return _mech_call("steel_ops", "gusset", doc_name, ("name",), first_name=first_name, second_name=second_name,
                      thickness=thickness, leg=leg, bolt=bolt, bolts_per_member=bolts_per_member)


@mcp.tool()
def steel_check(doc_name: DrawingName) -> ContractResponse:
    """Check bolt edge and pitch distances, room to fit the bolts and collisions of all steel parts. No strength check."""
    return _mech_call("steel_ops", "check", doc_name)


@mcp.tool()
def steel_cut_list(doc_name: DrawingName, sheet_name: Label = None) -> ContractResponse:
    """Write saw list, plates, bolts, weight and paint area into a new spreadsheet."""
    return _mech_call("steel_ops", "cut_list", doc_name, ("name",), sheet_name=sheet_name)
