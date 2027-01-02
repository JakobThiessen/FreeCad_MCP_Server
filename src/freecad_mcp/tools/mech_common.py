"""Shared forwarding and argument types of the machine element toolsets."""

import xmlrpc.client
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from freecad_mcp import app
from freecad_mcp.app import DrawingName, Vector3
from freecad_mcp.connection import FreeCADRemoteError
from freecad_mcp.contracts import ContractResponse, contract_failure


class Entry(BaseModel):
    """A nested argument: unknown keys and non-finite numbers are errors."""
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Position = Annotated[Vector3 | None, Field(description="[x, y, z] in mm where the part starts.")]
Direction = Annotated[Vector3 | None, Field(description="Direction of the part axis; default [0, 0, 1].")]
Label = Annotated[DrawingName | None, Field(description="Label of the new object.")]


def number(low, high, text, default=...):
    return Field(default, ge=low, le=high, description=text)


def dumped(entries):
    return None if entries is None else [entry.model_dump(exclude_none=True) for entry in entries]


def _mech_call(module: str, function: str, doc_name: str | None = None, names: tuple = (), **arguments) -> ContractResponse:
    try:
        if doc_name is not None:
            arguments["doc_name"] = doc_name
        result = app._conn.call_function(f"freecad_ai_bridge.{module}", function, **arguments)
        made = []
        for key in names:
            value = result.get(key)
            made += value if isinstance(value, list) else [value] if value else []
        return ContractResponse(status="success", data=result, references=[{"document": doc_name, "object": item} for item in made],
                                warnings=result.get("warnings", []))
    except (FreeCADRemoteError, OSError, xmlrpc.client.Error) as error:
        return contract_failure(error)
