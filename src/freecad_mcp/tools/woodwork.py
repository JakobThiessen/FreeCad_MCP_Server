"""MCP tools: cabinets, board joints, cut list and sheet layout (opt-in toolset "woodwork")."""

from typing import Annotated, Literal

from pydantic import Field

from freecad_mcp.app import DrawingName, mcp
from freecad_mcp.contracts import ContractResponse
from freecad_mcp.tools.mech_common import Label, Position, _mech_call

Width = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=5000, description="Outer width, mm.")]
Height = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=5000, description="Outer height, mm.")]
Depth = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=5000, description="Outer depth of the carcass, mm.")]
Board = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=6, le=60, description="Board thickness, mm.")]
Material = Annotated[Literal["chipboard", "mdf", "birch_plywood", "spruce_glulam", "beech_glulam"], Field(description="Board material.")]
Back = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=3, le=25, description="Back panel thickness, mm.")]
Shelves = Annotated[int, Field(strict=True, ge=0, le=20, description="Number of shelves.")]
Doors = Annotated[int, Field(strict=True, ge=0, le=2, description="Number of doors.")]
Drawers = Annotated[int, Field(strict=True, ge=0, le=10, description="Number of drawers (then no shelves and doors).")]
Plinth = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=300, description="Plinth height, mm.")]
Cabinet = Annotated[DrawingName | None, Field(description="Internal Name of a cabinet group; default all panels of the document.")]


@mcp.tool()
def cabinet_design(
        width: Width, height: Height, depth: Depth, thickness: Board = 18.0, material: Material = "chipboard",
        back_thickness: Back = 8.0, shelves: Shelves = 1, doors: Doors = 0, drawers: Drawers = 0, plinth: Plinth = 0.0,
        shelf_load_kg: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1000, description="Load per shelf, kg.")] = 20.0,
) -> ContractResponse:
    """Plan a cabinet without creating it: panel list with sizes and edge banding, weight and how far the shelves sag."""
    return _mech_call("wood_ops", "design", width=width, height=height, depth=depth, thickness=thickness, material=material,
                      back_thickness=back_thickness, shelves=shelves, doors=doors, drawers=drawers, plinth=plinth,
                      shelf_load_kg=shelf_load_kg)


@mcp.tool()
def cabinet_create(
        doc_name: DrawingName, width: Width, height: Height, depth: Depth, thickness: Board = 18.0, material: Material = "chipboard",
        back_thickness: Back = 8.0, shelves: Shelves = 1, doors: Doors = 0, drawers: Drawers = 0, plinth: Plinth = 0.0,
        hole_rows: Annotated[bool, Field(strict=True, description="Rows of shelf holes in the sides (system 32).")] = True,
        position: Position = None, name: Label = None,
) -> ContractResponse:
    """Create a cabinet as separate panels in a group: sides, bottom, top, back in a groove, shelves, doors or drawers."""
    return _mech_call("wood_ops", "create_cabinet", doc_name, ("name",), width=width, height=height, depth=depth,
                      thickness=thickness, material=material, back_thickness=back_thickness, shelves=shelves, doors=doors,
                      drawers=drawers, plinth=plinth, hole_rows=hole_rows, position=position, name=name or "Cabinet")


@mcp.tool()
def wood_joint(
        doc_name: DrawingName,
        first_name: Annotated[DrawingName, Field(description="Panel whose end meets the other.")],
        second_name: Annotated[DrawingName, Field(description="Panel whose face is met.")],
        kind: Annotated[Literal["dowel", "cam", "tenon", "dovetail"], Field(description="Dowels, cam fitting holes, tenons or dovetails.")] = "dowel",
        count: Annotated[int | None, Field(strict=True, ge=1, le=40, description="Number of fittings or tenons; default by length.")] = None,
) -> ContractResponse:
    """Join two touching panels: drills both for dowels or cam fittings, or cuts tenons or dovetails into them."""
    return _mech_call("wood_ops", "joint", doc_name, ("first", "second", "fittings"), first_name=first_name,
                      second_name=second_name, kind=kind, count=count)


@mcp.tool()
def cabinet_check(
        doc_name: DrawingName, cabinet_name: Annotated[DrawingName, Field(description="Internal Name of the cabinet group.")],
) -> ContractResponse:
    """Collisions between the panels when closed, with the doors open and with the drawers pulled out. Read-only."""
    return _mech_call("wood_ops", "check", doc_name, cabinet_name=cabinet_name)


@mcp.tool()
def wood_cut_list(doc_name: DrawingName, cabinet_name: Cabinet = None, sheet_name: Label = None) -> ContractResponse:
    """Write the cut list (quantity, length along the grain, width, thickness, edges) into a new spreadsheet."""
    return _mech_call("wood_ops", "cut_list", doc_name, ("name",), cabinet_name=cabinet_name, sheet_name=sheet_name)


@mcp.tool()
def wood_nesting(
        doc_name: DrawingName, cabinet_name: Cabinet = None,
        sheet_length: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=10000, description="Raw board length (grain), mm.")] = 2800.0,
        sheet_width: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=100, le=5000, description="Raw board width, mm.")] = 2070.0,
        kerf: Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=10, description="Saw cut, mm.")] = 3.2,
        keep_grain: Annotated[bool, Field(strict=True, description="Do not turn pieces against the grain.")] = True,
) -> ContractResponse:
    """Distribute the panels on raw boards in saw strips, per material and thickness, with the waste."""
    return _mech_call("wood_ops", "nesting", doc_name, cabinet_name=cabinet_name, sheet_length=sheet_length,
                      sheet_width=sheet_width, kerf=kerf, keep_grain=keep_grain)
