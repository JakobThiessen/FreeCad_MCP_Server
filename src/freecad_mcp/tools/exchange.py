"""MCP tools: exchange."""

import xmlrpc.client
from typing import Annotated, Literal
from pydantic import Field
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure
from freecad_mcp import app
from freecad_mcp.app import (
    DrawingName,
    GerberExchange,
    GlbExchange,
    IgesExchange,
    MjcfExchange,
    ObjExchange,
    PlanarExchange,
    PointsExchange,
    RhinoExchange,
    StepExchange,
    StlExchange,
    ThreeMfExchange,
    UrdfExchange,
    UsdExchange,
    Vector3,
    mcp,
)


ExchangeOptions = Annotated[StepExchange | StlExchange | ObjExchange | ThreeMfExchange | IgesExchange | PlanarExchange | GlbExchange | UrdfExchange
                            | UsdExchange | RhinoExchange | PointsExchange | GerberExchange | MjcfExchange,
                            Field(discriminator="format", description="Explicit format-specific options; no native-default schema fallback.")]


def _exchange_call(function: str, **arguments) -> ContractResponse:
    try:
        result = app._conn.call_function("freecad_ai_bridge.exchange_ops", function, **arguments)
        return ContractResponse(status="success", data=result, references=result["references"], warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)


@mcp.tool()
def exchange_export(doc_name: DrawingName,
                    obj_names: Annotated[list[DrawingName], Field(min_length=1, max_length=100, description="Explicit unique selection; do not include both parent container and child.")],
                    path: Annotated[str, Field(strict=True, description="Absolute matching output path with existing parent; atomic publication.")],
                    options: ExchangeOptions,
                    overwrite: Annotated[bool, Field(strict=True, description="Explicit overwrite; false protects existing files, including publication races.")] = False) -> ContractResponse:
    """Export explicit geometry with checked STEP schema, IGES, 3MF/STL/OBJ meshes (absolute triangulation tolerances) or bounded planar native formats, or URDF of one assembly (links, fixed/revolute/slider joints, STL meshes), ASCII USD scenes (export only), mesh-only Rhino .3dm, point clouds (XYZ/PLY/PCD), a Gerber board outline or MJCF of one assembly.

    3MF needs a FreeCAD build with the 3MF writer and IGES the native IGES writer; a missing writer fails with unsupported_feature."""
    return _exchange_call("export_model", doc_name=doc_name, obj_names=obj_names, path=path, options=options.model_dump(), overwrite=overwrite)


@mcp.tool()
def exchange_import(doc_name: DrawingName,
                    path: Annotated[str, Field(strict=True, description="Absolute matching nonempty input file, at most 64 MiB.")],
                    format: Annotated[Literal["step", "stl", "obj", "3mf", "iges", "dxf", "svg", "fcstd", "3dm", "xyz", "ply", "pcd", "gerber"], Field(description="Explicit native input format; extension must match (.3mf, .iges/.igs, .gbr/.gko/.gm1). xyz/ply/pcd give a point cloud (a PLY with faces a mesh), gerber the drawn outlines as wires. fcstd copies the finished solids of a part-library file; 3dm reads mesh objects only (optional rhino3dm library).")],
                    units: Annotated[Literal["mm"], Field(description="Explicit mm convention; STL/OBJ have no reliable intrinsic units.")] = "mm",
                    position: Annotated[Vector3 | None, Field(description="Put the imported parts there (x, y, z mm).")] = None,
                    rotation: Annotated[Vector3 | None, Field(description="XYZ Euler rotation in degrees, applied with position.")] = None) -> ContractResponse:
    """Import static geometry transactionally with metadata and loss diagnostics; malformed or unsupported geometry rolls back."""
    return _exchange_call("import_model", doc_name=doc_name, path=path, format=format, units=units, position=position, rotation=rotation)
