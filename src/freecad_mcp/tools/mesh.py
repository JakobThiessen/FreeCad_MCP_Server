"""MCP tools: mesh."""

import xmlrpc.client
from typing import Annotated, Literal
from pydantic import Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    DrawingName,
    MeshAngle,
    MeshLinear,
    MeshTriangle,
    mcp,
)


MeshFacets = Annotated[list[MeshTriangle], Field(min_length=1, max_length=100000, description="Explicit triangular mesh; defects are allowed for diagnosis/repair.")]
MeshAreaTolerance = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e12, description="Degenerate facet area threshold in mm squared, 0..1e12.")]
MeshSewing = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=1e-6, le=100, description="Sewing tolerance in mm, 1e-6..100.")]


def _mesh_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.mesh_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=[result["reference"]], warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def mesh_create(doc_name: DrawingName, facets: MeshFacets, name: DrawingName = "Mesh") -> ContractResponse:
    """Create a native mesh from bounded document-global triangles in mm; open/defective input stays diagnosable."""
    return _mesh_call("create_mesh", doc_name=doc_name, facets=facets, name=name)


@mcp.tool()
def mesh_inspect(doc_name: DrawingName, obj_name: DrawingName, area_tolerance: MeshAreaTolerance = 1e-12,
                 compare_to: Annotated[DrawingName | None, Field(description="Solid or surface to measure the deviation of the points (scan) from.")] = None,
) -> ContractResponse:
    """Read facet/point/component counts, global bbox, closure, orientation and defect counts without recompute.

    Also takes a point cloud; with compare_to it reports max/mean/rms distance of up to 2000 points to that shape.
    """
    return _mesh_call("inspect_mesh", doc_name=doc_name, obj_name=obj_name, area_tolerance=area_tolerance, compare_to=compare_to)


@mcp.tool()
def mesh_from_shape(doc_name: DrawingName, obj_name: DrawingName, linear_deflection: MeshLinear = 0.1,
                    angular_deflection: MeshAngle = 0.5, name: DrawingName = "Mesh") -> ContractResponse:
    """Triangulate valid Shape with absolute linear mm/angular rad tolerances; static result, no source dependency."""
    return _mesh_call("from_shape", doc_name=doc_name, obj_name=obj_name, linear_deflection=linear_deflection,
                      angular_deflection=angular_deflection, name=name)


@mcp.tool()
def mesh_repair(doc_name: DrawingName, obj_name: DrawingName,
                remove_duplicates: Annotated[bool, Field(strict=True, description="Remove geometrically identical triangles regardless of winding.")] = True,
                remove_degenerate: Annotated[bool, Field(strict=True, description="Remove triangles at or below area_tolerance in mm squared.")] = True,
                orient_normals: Annotated[bool, Field(strict=True, description="Harmonize facet normals and orient closed components outward.")] = True,
                max_hole_edges: Annotated[int, Field(strict=True, ge=0, le=10000, description="Maximum boundary edges per filled hole; zero disables filling.")] = 0,
                area_tolerance: MeshAreaTolerance = 1e-12,
                require_closed: Annotated[bool, Field(strict=True, description="Reject and roll back repair if any component remains open.")] = False) -> ContractResponse:
    """Repair on a copy then replace original inside transaction; report before/after defects and bounds. Reject nonmanifold/self-intersection repair."""
    return _mesh_call("repair_mesh", doc_name=doc_name, obj_name=obj_name, remove_duplicates=remove_duplicates,
                      remove_degenerate=remove_degenerate, orient_normals=orient_normals, max_hole_edges=max_hole_edges,
                      area_tolerance=area_tolerance, require_closed=require_closed)


@mcp.tool()
def mesh_modify(doc_name: DrawingName, obj_name: DrawingName,
                operation: Annotated[Literal["decimate", "smooth"], Field(description="decimate: fewer triangles; smooth: Laplace smoothing.")],
                reduction: Annotated[float, Field(strict=True, ge=0.01, le=0.99, description="decimate: share of triangles to remove at most.")] = 0.5,
                tolerance: Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=1e6, description="decimate: largest allowed surface error in mm.")] = 0.1,
                iterations: Annotated[int, Field(strict=True, ge=1, le=100, description="smooth: passes.")] = 3) -> ContractResponse:
    """Simplify or smooth a mesh in place (one Undo step); reports statistics before and after.

    A closed mesh that would no longer be closed is refused.
    """
    return _mesh_call("modify_mesh", doc_name=doc_name, obj_name=obj_name, operation=operation, reduction=reduction,
                      tolerance=tolerance, iterations=iterations)


@mcp.tool()
def mesh_to_shape(doc_name: DrawingName, obj_name: DrawingName,
                  target: Annotated[Literal["shape", "solid"], Field(description="Faceted BRep target; solid requires one closed outward-oriented component.")] = "solid",
                  tolerance: MeshSewing = 0.01, name: DrawingName = "MeshShape") -> ContractResponse:
    """Create static faceted BRep; solid requires one closed outward-oriented defect-free component. Sewing tolerance in mm."""
    return _mesh_call("to_shape", doc_name=doc_name, obj_name=obj_name, target=target, tolerance=tolerance, name=name)
