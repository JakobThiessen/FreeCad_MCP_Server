"""MCP tools: draft."""

import xmlrpc.client
from typing import Annotated
from pydantic import Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    DraftArc,
    DraftCircle,
    DraftEllipse,
    DraftLabel,
    DraftLine,
    DraftOrthoArray,
    DraftPathArray,
    DraftPolarArray,
    DraftPolygon,
    DraftRectangle,
    DraftTextElement,
    DraftWire,
    DrawingName,
    mcp,
)


DraftElementSpec = Annotated[DraftLine | DraftWire | DraftRectangle | DraftCircle | DraftArc | DraftTextElement | DraftLabel
                             | DraftPolygon | DraftEllipse,
                             Field(discriminator="kind", description="Native Draft element variant; no scripts or arbitrary properties.")]


DraftArraySpec = Annotated[DraftOrthoArray | DraftPolarArray | DraftPathArray, Field(discriminator="kind", description="Nonfused native parametric array.")]


def _draft_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.draft_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=[result["reference"]],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def draft_create_element(doc_name: DrawingName, spec: DraftElementSpec,
                         name: DrawingName = "DraftElement") -> ContractResponse:
    """Create a native parametric Draft line/wire/rectangle/circle/arc/polygon/ellipse/text/custom label in an explicit document.

    Element coordinates are local mm transformed by position/quaternion. Name sets Label;
    use returned internal name for follow-up. Sources and other active documents remain unchanged.
    """
    return _draft_call("create_element", doc_name=doc_name, spec=spec.model_dump(), name=name)


@mcp.tool()
def draft_edit_element(doc_name: DrawingName, obj_name: DrawingName, spec: DraftElementSpec) -> ContractResponse:
    """Replace the complete same-kind specification, retaining identity and native array dependencies.

    Defaults reset placement and text size when omitted; invalid geometry rolls back.
    Delete through existing delete_object or confirmed delete_objects, not implicit cascading.
    """
    return _draft_call("edit_element", doc_name=doc_name, obj_name=obj_name, spec=spec.model_dump())


@mcp.tool()
def draft_create_array(doc_name: DrawingName, base_name: DrawingName, spec: DraftArraySpec,
                       name: DrawingName = "DraftArray") -> ContractResponse:
    """Create a nonfused native rectangular, polar or path array of a valid same-document Shape source.

    Includes source instance, at most 1000 copies; keeps source visibility and reports its reference.
    """
    return _draft_call("create_array", doc_name=doc_name, base_name=base_name, spec=spec.model_dump(), name=name)


@mcp.tool()
def draft_edit_array(doc_name: DrawingName, obj_name: DrawingName, spec: DraftArraySpec) -> ContractResponse:
    """Replace array parameters of the same kind; missing/replaced sources fail without reassignment."""
    return _draft_call("edit_array", doc_name=doc_name, obj_name=obj_name, spec=spec.model_dump())


@mcp.tool()
def draft_inspect(doc_name: DrawingName, obj_name: DrawingName) -> ContractResponse:
    """Read bounded native Draft geometry, placement, annotation or array diagnostics without recompute."""
    return _draft_call("inspect_element", doc_name=doc_name, obj_name=obj_name)
