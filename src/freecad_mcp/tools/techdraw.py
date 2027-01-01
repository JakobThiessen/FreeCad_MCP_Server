"""MCP tools: techdraw."""

import xmlrpc.client
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    DrawingName,
    SubelementSelection,
    Vector3,
    _call,
    mcp,
)


@mcp.tool()
def techdraw_scrub_edges(
    doc_name: Annotated[str, Field(min_length=1, pattern=r"\S", description="Explicit target document Name.")],
    edges: Annotated[list[SubelementSelection], Field(min_length=1, max_length=256,
        description="Revision-checked edge selections from one document, in document-global coordinates (mm). Duplicates are allowed.")],
    name: Annotated[str, Field(min_length=1, pattern=r"\S", description="Requested internal Name of the static result compound.")] = "ScrubbedEdges",
) -> ContractResponse:
    """Clean face-boundary edges using native TechDraw.scrubEdges.

    Requires the runtime API exposed in FreeCAD 1.1.4. Creates an independent
    Part compound, not a drawing page or a parametric wire; sources stay unchanged.
    Native cleanup prunes open or dangling edges; it is not a geometric union.
    Unsupported runtimes return unsupported_feature, stale selections are rejected.
    """
    try:
        result = _call("freecad_ai_bridge.part_ops", "scrub_edges", doc_name=doc_name,
                       edges=[selection.model_dump() for selection in edges], name=name)
        return ContractResponse(status="success", data=result, references=[result["reference"]],
                    warnings=["Native TechDraw face-boundary cleanup may prune open or dangling edges; "
                          "result is not a geometric union."])
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


# =============================================================================
# Assembly
# =============================================================================


def _techdraw_call(function: str, **arguments) -> ContractResponse:
    try:
        arguments = {key: value for key, value in arguments.items() if value is not None}
        result = app._conn.call_function("freecad_ai_bridge.techdraw_ops", function, **arguments)
        return ContractResponse(status="success", data=result,
                                references=[result["reference"]] if result.get("reference") else [],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)
PaperCoordinate = Annotated[float, Field(allow_inf_nan=False, description="Paper position in mm from bottom left.")]
DrawingScale = Annotated[float, Field(ge=0.001, le=1000, allow_inf_nan=False, description="Paper/model scale ratio within 0.001..1000; 1 means 1:1.")]


class DrawingSelection(SubelementSelection):
    subelement: str = Field(pattern=r"^(Edge|Vertex)(0|[1-9][0-9]*)$",
                           description="Exact native zero-based projected name from techdraw_list_geometry.")


_Weld = Literal["fillet", "v", "square", "bead", "plug"]


class SurfaceFinish(BaseModel):
    """ISO 1302 surface symbol; ra or rz in micrometres, or neither."""
    model_config = ConfigDict(extra="forbid", strict=True)

    ra: float | None = Field(default=None, gt=0, le=1000)
    rz: float | None = Field(default=None, gt=0, le=1000)
    process: Literal["any", "removal_required", "removal_prohibited"] = "any"


class GeometricTolerance(BaseModel):
    """Exactly one of: characteristic with value; datum; finish."""
    model_config = ConfigDict(extra="forbid", strict=True)

    characteristic: Literal["straightness", "flatness", "circularity", "cylindricity", "profile_line", "profile_surface",
                            "parallelism", "perpendicularity", "angularity", "position", "concentricity", "symmetry",
                            "runout", "total_runout"] | None = None
    value: float | None = Field(default=None, gt=0, le=1000, description="Tolerance zone in mm.")
    diameter: bool = Field(default=False, description="Cylindrical zone (diameter sign).")
    material: Literal["M", "L"] | None = Field(default=None, description="Material condition of the value (features of size).")
    datums: list[str] | None = Field(default=None, max_length=3, description="Datum letters of the frame, e.g. A or B(M).")
    datum: str | None = Field(default=None, description="Instead of a frame: label a datum feature with this letter.")
    finish: SurfaceFinish | None = Field(default=None, description="Instead of a frame: surface finish symbol.")


class DimensionTolerance(BaseModel):
    """Exactly one of: fit; upper with lower; exact."""
    model_config = ConfigDict(extra="forbid", strict=True)

    fit: str | None = Field(default=None, max_length=5, description="ISO 286 class, e.g. H7 (hole) or k6 (shaft); limits are printed too.")
    upper: float | None = Field(default=None, ge=-1000, le=1000, description="Signed upper deviation in mm (or degrees).")
    lower: float | None = Field(default=None, ge=-1000, le=1000, description="Signed lower deviation, below upper.")
    exact: bool = Field(default=False, description="Theoretically exact dimension (framed), for position tolerances.")
    stacked: bool = Field(default=False, description="Deviations above each other at half size instead of one line.")


class WeldSymbol(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    symbol: _Weld = Field(description="Weld on the arrow side.")
    other_side: _Weld | None = None
    size: str | None = Field(default=None, max_length=32, description="Text left of the symbols, e.g. 'a3' (both sides).")
    length: str | None = Field(default=None, max_length=32, description="Text right of the symbol.")
    all_around: bool = False
    field: bool = Field(default=False, description="Field weld flag.")
    tail: str | None = Field(default=None, max_length=64)


@mcp.tool()
def techdraw_list_templates() -> ContractResponse:
    """List installed named SVG drawing templates; custom trusted absolute SVG paths are also supported."""
    return _techdraw_call("list_templates")


@mcp.tool()
def techdraw_create_page(doc_name: DrawingName, template: Annotated[str, Field(strict=True, min_length=1,
                         description="Built-in SVG filename or trusted absolute SVG path; explicit width/height in mm.")],
                         name: DrawingName = "Page",
                         texts: Annotated[dict[str, str] | None, Field(description="Title block fields of this template to fill, key -> text.")] = None,
                         keep_sample_texts: Annotated[bool, Field(description="Keep the invented sample entries of the template (names, material).")] = False,
                         ) -> ContractResponse:
    """Create a native drawing page and SVG template at scale 1:1 in an explicit document.

    Sample entries of built-in title blocks are emptied; fill fields with texts (editable_texts lists the keys).
    """
    return _techdraw_call("create_page", doc_name=doc_name, template=template, name=name, texts=texts,
                          keep_sample_texts=keep_sample_texts)


@mcp.tool()
def techdraw_create_view(doc_name: DrawingName, page_name: DrawingName,
                         source_names: Annotated[list[DrawingName], Field(min_length=1, max_length=32,
                         description="Unique shape object Names in the page document; sources remain visible.")],
                         direction: Annotated[Vector3, Field(description="Nonzero dimensionless document-global viewing vector [x,y,z].")], x: PaperCoordinate, y: PaperCoordinate,
                         scale: DrawingScale = 1.0, name: DrawingName = "View") -> ContractResponse:
    """Create a native model-linked single projection. Direction is a nonzero document-global viewing vector.

    Coordinates locate the view center on paper; no automatic fit or overlap prevention is promised.
    """
    return _techdraw_call("create_view", doc_name=doc_name, page_name=page_name, source_names=source_names,
                         direction=direction, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_inspect_page(doc_name: DrawingName, page_name: DrawingName,
        check: Annotated[bool, Field(strict=True, description=(
            "true: add completeness = findings (missing for manufacturing, wrong on the sheet) and what was not checked."))] = False,
        ) -> ContractResponse:
    """Read bounded native views/layout/title fields without recompute; reject lost or unready sources.

    check=true reports such problems as findings instead (current=false, no view data). The findings are partly heuristics
    and never show that a drawing is complete.
    """
    return _techdraw_call("inspect_page", doc_name=doc_name, page_name=page_name, check=check or None)


@mcp.tool()
def techdraw_create_projection_group(doc_name: DrawingName, page_name: DrawingName,
    source_names: Annotated[list[DrawingName], Field(min_length=1, max_length=32, description="Unique shape source Names in the page document.")],
        direction: Annotated[Vector3, Field(description="Nonzero document-global front viewing vector.")],
        x: PaperCoordinate, y: PaperCoordinate, scale: DrawingScale = 1.0,
        name: DrawingName = "ProjectionGroup") -> ContractResponse:
    """Create a native first-angle Front/Top/Right projection group with linked model sources."""
    return _techdraw_call("create_projection_group", doc_name=doc_name, page_name=page_name,
                         source_names=source_names, direction=direction, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_create_section(doc_name: DrawingName, page_name: DrawingName, base_view: DrawingName,
        origin: Annotated[Vector3, Field(description="Cut plane origin in document-global mm.")],
        normal: Annotated[Vector3, Field(description="Nonzero cut normal perpendicular to base viewing direction.")],
        x: PaperCoordinate, y: PaperCoordinate, scale: DrawingScale = 1.0,
        name: DrawingName = "Section",
        symbol: Annotated[str, Field(pattern=r"^[A-Z]{1,2}$", description="Letter of the cutting line.")] = "A") -> ContractResponse:
    """Create a model-linked orthogonal native section; reject missing bases, invalid cuts and planes that miss the model."""
    return _techdraw_call("create_section", doc_name=doc_name, page_name=page_name, base_view=base_view,
                         origin=origin, normal=normal, x=x, y=y, scale=scale, name=name, symbol=symbol)


@mcp.tool()
def techdraw_create_detail(doc_name: DrawingName, page_name: DrawingName, base_view: DrawingName,
        anchor: Annotated[list[float], Field(min_length=2, max_length=2, description="Unscaled base-view XY mm, Y up, as listed by techdraw_list_geometry.")],
        radius: Annotated[float, Field(gt=0, allow_inf_nan=False, description="Detail circle radius in model mm.")],
        x: PaperCoordinate, y: PaperCoordinate, scale: DrawingScale = 2.0,
        name: DrawingName = "Detail") -> ContractResponse:
    """Create a native circular detail from a same-page model view at an explicit scale."""
    return _techdraw_call("create_detail", doc_name=doc_name, page_name=page_name, base_view=base_view,
                         anchor=anchor, radius=radius, x=x, y=y, scale=scale, name=name)


@mcp.tool()
def techdraw_list_geometry(doc_name: DrawingName, page_name: DrawingName,
                          view_name: DrawingName) -> ContractResponse:
    """Read projected edges/vertices and issue revision-checked selections; native indices are zero-based.

    Coordinates are unscaled view-local mm, Y up; includes native visible and hidden geometry.
    """
    return _techdraw_call("list_geometry", doc_name=doc_name, page_name=page_name, view_name=view_name)


@mcp.tool()
def techdraw_create_dimension(doc_name: DrawingName, page_name: DrawingName,
        kind: Annotated[Literal["length", "distance", "distance_x", "distance_y", "diameter", "radius", "angle",
                                "chain_x", "chain_y", "ordinate_x", "ordinate_y"],
                        Field(description="Native projected model dimension; mm or degrees for angle.")],
        selections: Annotated[list[DrawingSelection], Field(min_length=1, max_length=32,
                    description="Fresh projected selections from techdraw_list_geometry; one same-page view.")],
        x: PaperCoordinate = None, y: PaperCoordinate = None, name: DrawingName = "Dimension",
        tolerance: Annotated[DimensionTolerance | None, Field(description="Fit, limit deviations or exact frame; not for series.")] = None,
        count: Annotated[int | None, Field(ge=2, le=999, description="Prefix for repeated features: 6 prints '6\u00d7 '.")] = None,
        ) -> ContractResponse:
    """Create a genuine model-bound native dimension, never arbitrary text. No silent topology reassignment.

    length = exactly one edge; distance/distance_x/distance_y = one edge or two distinct subelements;
    diameter/radius = one circular edge; angle = two distinct straight edges. A zero-valued (degenerate) result is rejected.
    chain_x/chain_y = 3..32 vertices dimensioned end to end on one line at y (x); ordinate_x/ordinate_y = all from the first
    vertex, on stacked lines starting at y (x). For diameter/radius, x and y may both be omitted: the text then goes
    outside the view on the side that crosses the fewest other circles. techdraw_update_page recalculates the limits of a fit.
    """
    return _techdraw_call("create_dimension", doc_name=doc_name, page_name=page_name, kind=kind,
                         selections=[selection.model_dump() for selection in selections], x=x, y=y, name=name,
                         tolerance=None if tolerance is None else tolerance.model_dump(exclude_defaults=True), count=count)


@mcp.tool()
def techdraw_create_annotation(doc_name: DrawingName, page_name: DrawingName,
        text: Annotated[list[Annotated[str, Field(min_length=1, max_length=4096)]], Field(min_length=1, max_length=32, description="Nonempty printed annotation lines.")],
        x: PaperCoordinate, y: PaperCoordinate,
        size: Annotated[float, Field(ge=0.1, le=100, allow_inf_nan=False, description="Printed text height in mm, 0.1..100.")] = 3.5,
        name: DrawingName = "Annotation") -> ContractResponse:
    """Create native drawing text, separate from model-bound measurements."""
    return _techdraw_call("create_annotation", doc_name=doc_name, page_name=page_name, text=text,
                         x=x, y=y, size=size, name=name)


@mcp.tool()
def techdraw_create_leader(doc_name: DrawingName, page_name: DrawingName, view_name: DrawingName,
        points: Annotated[list[Annotated[list[Annotated[float, Field(ge=-1000, le=1000, allow_inf_nan=False)]], Field(min_length=2, max_length=2)]],
                Field(min_length=2, max_length=32, description="View-local paper-mm XY waypoints within +-1000 mm, Y up.")],
        name: DrawingName = "Leader",
        weld: Annotated[WeldSymbol | None, Field(description="Draw a weld symbol (AWS) on the leader.")] = None,
        gdt: Annotated[GeometricTolerance | None, Field(description="Tolerance frame, datum label or surface finish symbol.")] = None,
        ) -> ContractResponse:
    """Create a native leader attached to a same-page model view, optionally with a weld symbol or GD&T symbol (a placed
    drawing symbol that techdraw_set_layout and techdraw_update_page move along with the view). Label datums first."""
    return _techdraw_call("create_leader", doc_name=doc_name, page_name=page_name,
                         view_name=view_name, points=points, name=name,
                         weld=None if weld is None else weld.model_dump(exclude_none=True),
                         gdt=None if gdt is None else gdt.model_dump(exclude_none=True))


@mcp.tool()
def techdraw_create_bom_table(doc_name: DrawingName, page_name: DrawingName,
        bom_name: Annotated[DrawingName, Field(description="Assembly::BomObject (from assembly_create_bom) or Spreadsheet::Sheet Name in the page document.")],
        x: Annotated[PaperCoordinate, Field(description="Table center x in paper mm from bottom left.")],
        y: Annotated[PaperCoordinate, Field(description="Table center y in paper mm from bottom left.")],
        cell_range: Annotated[str | None, Field(strict=True, pattern=r"^[A-Z]{1,2}[1-9][0-9]{0,5}:[A-Z]{1,2}[1-9][0-9]{0,5}$",
            description="Rectangular range such as A1:D12; null = the source's nonempty range. At most 200 rows x 26 columns.")] = None,
        row_height: Annotated[float, Field(ge=2, le=30, allow_inf_nan=False,
            description="Printed height of the first table row in mm; sets the view scale. Column widths keep the sheet's proportions "
                        "(BOM columns are uniform: a BOM refresh resets widths).")] = 7.0,
        text_size: Annotated[float | None, Field(ge=0.1, le=27, allow_inf_nan=False,
            description="Printed text height in mm, at most 90 % of row_height; null = half the row height.")] = None,
        line_width: Annotated[float, Field(ge=0.05, le=5, allow_inf_nan=False, description="Grid line width in mm.")] = 0.35,
        refresh: Annotated[bool, Field(strict=True, description=(
            "true: update an Assembly::BomObject from the current model first (derived data, outside the undo history; "
            "transaction_conflict during a foreign transaction). Ignored for plain spreadsheets."))] = True,
        name: DrawingName = "BOMTable") -> ContractResponse:
    """Place a native source-linked table (TechDraw spreadsheet view) of a BOM or spreadsheet on a page; one undoable step.

    The whole table must fit on the paper (layout_out_of_paper otherwise); title-block overlap is not checked.
    Errors: empty_bom, limit_exceeded, layout_out_of_paper, transaction_conflict, invalid_arguments.
    """
    return _techdraw_call("create_bom_table", doc_name=doc_name, page_name=page_name, bom_name=bom_name, x=x, y=y,
                          cell_range=cell_range, row_height=row_height, text_size=text_size, line_width=line_width,
                          refresh=refresh, name=name)


@mcp.tool()
def techdraw_create_balloons(doc_name: DrawingName, page_name: DrawingName,
        view_name: Annotated[DrawingName, Field(description="Model view on the page that shows the assembly (the assembly must be one of its sources).")],
        bom_name: Annotated[DrawingName, Field(description="Assembly::BomObject whose Index/Name columns define the position numbers.")],
        items: Annotated[list[Annotated[str, Field(strict=True, min_length=1, max_length=16)]] | None, Field(
            min_length=1, max_length=100, description="BOM Index texts such as ['1','2'] (or '3.1' with level='detail'); null = every row of the level.")] = None,
        assembly_name: Annotated[DrawingName | None, Field(description="Assembly Name; null = the assembly owning the BOM (BomGroup).")] = None,
        level: Annotated[Literal["top", "detail"], Field(description="top = top-level rows only; detail = also sub-assembly rows ('3.1'), anchored at the component inside the sub-assembly.")] = "top",
        positions: Annotated[dict[str, Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=2, max_length=2)]] | None, Field(
            description="Optional bubble centers in paper mm (from bottom left) keyed by Index; others are placed automatically on a frame around the view.")] = None,
        anchors: Annotated[dict[str, Annotated[list[Annotated[float, Field(allow_inf_nan=False)]], Field(min_length=3, max_length=3)]] | None, Field(
            description="Optional global [x,y,z] mm anchor points keyed by Index; default = bounding-box center of the row's first component.")] = None,
        shape: Annotated[Literal["Circular", "None", "Triangle", "Inspection", "Hexagon", "Square", "Rectangle", "Line"], Field(description="Bubble shape.")] = "Circular",
        end_type: Annotated[Literal["Filled arrow", "Open arrow", "Tick", "Dot", "Open circle", "Fork", "Filled triangle", "None"], Field(description="Leader end at the anchor.")] = "Dot",
        shape_scale: Annotated[float, Field(ge=0.2, le=5, allow_inf_nan=False, description="Bubble size factor (1 = about 12.6 mm diameter).")] = 1.0,
        refresh: Annotated[bool, Field(strict=True, description="true: update the BOM from the current model first (outside the undo history).")] = True,
        name: DrawingName = "Balloon") -> ContractResponse:
    """Place native position-number balloons (text = BOM Index) anchored at the assembly components on a model view; one undoable step.

    One balloon per Index at the first component of that row. Rows whose component cannot be found are listed in `unmatched`,
    bubbles that find no room on the paper in `unplaced`; nothing is created for them. Occlusion is not checked.
    Errors: not_in_view, balloon_exists, empty_bom, column_missing, limit_exceeded, transaction_conflict, invalid_arguments.
    """
    return _techdraw_call("create_balloons", doc_name=doc_name, page_name=page_name, view_name=view_name, bom_name=bom_name,
                          items=items, assembly_name=assembly_name, level=level, positions=positions, anchors=anchors, shape=shape,
                          end_type=end_type, shape_scale=shape_scale, refresh=refresh, name=name)


@mcp.tool()
def techdraw_update_bom_annotations(doc_name: DrawingName, page_name: DrawingName,
        bom_name: Annotated[DrawingName, Field(description="Assembly::BomObject whose tables and MCP balloons on the page are updated.")],
        refresh: Annotated[bool, Field(strict=True, description="true: update the BOM from the current model first (outside the undo history).")] = True,
        relayout: Annotated[bool, Field(strict=True, description="true: also re-place all bubbles of the BOM's balloons automatically.")] = False,
        ) -> ContractResponse:
    """Refresh the BOM, recompute its tables and re-anchor/renumber the MCP balloons of that BOM on a page; one undoable step.

    Balloons follow their BOM Name (Index text and anchor are updated, the bubble stays unless relayout). Balloons whose
    component or row vanished are kept and listed in `orphaned`; rows without a balloon are listed in `rows_without_balloon`.
    """
    return _techdraw_call("update_bom_annotations", doc_name=doc_name, page_name=page_name, bom_name=bom_name,
                          refresh=refresh, relayout=relayout)


@mcp.tool()
def techdraw_update_page(doc_name: DrawingName, page_name: DrawingName) -> ContractResponse:
    """Recompute the page document and verify projected views and persistent source references."""
    return _techdraw_call("update_page", doc_name=doc_name, page_name=page_name)


@mcp.tool()
def techdraw_set_layout(doc_name: DrawingName, page_name: DrawingName,
                        view_name: Annotated[DrawingName | None, Field(description="Internal Name of a view belonging to this page; omitted for page scale/title fields.")] = None,
                        x: Annotated[PaperCoordinate | None, Field(description="View center x in paper mm from bottom left.", json_schema_extra={"unit": "mm", "coordinate_system": "paper_bottom_left"})] = None,
                        y: Annotated[PaperCoordinate | None, Field(description="View center y in paper mm from bottom left.", json_schema_extra={"unit": "mm", "coordinate_system": "paper_bottom_left"})] = None,
                        scale: Annotated[DrawingScale | None, Field(description="Positive paper/model scale ratio; null leaves unchanged.")] = None,
                        rotation: Annotated[float | None, Field(allow_inf_nan=False,
                        description="View rotation on paper in degrees; requires view_name.")] = None,
                        texts: Annotated[dict[str, str] | None, Field(description="Existing SVG editable-text keys to strings; null leaves unchanged.")] = None,
                        hidden_lines: Annotated[bool | None, Field(description="Show (true) or remove hidden edges of a model view; null leaves unchanged. Set before dimensioning.")] = None,
                        center_marks: Annotated[bool | None, Field(description="Draw (true) or remove dash-dot center marks on every full visible circle of a model view; null leaves unchanged.")] = None,
                        center_lines: Annotated[list[Literal["horizontal", "vertical"]] | None, Field(max_length=2,
                        description="Dash-dot lines through the middle of a model view (symmetry, turned parts); [] removes them.")] = None,
                        ) -> ContractResponse:
    """Partially edit a view's position/custom scale/rotation, hidden edges and circle center marks, or page scale and title-block fields."""
    return _techdraw_call("set_layout", doc_name=doc_name, page_name=page_name, view_name=view_name,
                         x=x, y=y, scale=scale, rotation=rotation, texts=texts,
                         hidden_lines=hidden_lines, center_marks=center_marks, center_lines=center_lines)


@mcp.tool()
def techdraw_export_page(doc_name: DrawingName, page_name: DrawingName,
                         path: Annotated[str, Field(strict=True, min_length=1,
                         description="Absolute output path matching format; parent must exist.")],
                         format: Annotated[Literal["pdf", "svg", "dxf"], Field(description="Native drawing output format.")],
                         overwrite: Annotated[bool, Field(strict=True,
                         description="Explicitly permit replacement of an existing file.")] = False) -> ContractResponse:
    """Export current native drawings through TechDrawGui, stage/validate output, and protect existing files.

    Export does not recompute or change document layout and is not document-undoable.
    """
    return _techdraw_call("export_page", doc_name=doc_name, page_name=page_name, path=path,
                         format=format, overwrite=overwrite)
