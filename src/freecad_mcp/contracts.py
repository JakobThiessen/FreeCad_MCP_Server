"""Result contract 2.0 (docs/archive/V2_CONTRACT.md): every tool answers with the same envelope, built only here."""

import json
import os
import xmlrpc.client
from typing import Annotated, Any, Literal

from mcp.server.mcpserver import Image
from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel, Field

from freecad_mcp.connection import FreeCADRemoteError

CONTRACT_VERSION = "2.0"
NON_FINITE_WARNING = "The result contained numbers that are not finite (NaN or infinity); they are reported as null."


class Reference(BaseModel):
    """Exact names in currently open documents, not persistent identity tokens."""

    document: str = Field(description="Internal document Name, not Label or file path.")
    object: str | None = Field(default=None, description="Internal object Name within document, not Label.")


class ContractError(BaseModel):
    code: str
    message: str
    cause: str
    references: list[Reference] = Field(default_factory=list)
    retryable: bool = False
    state: Literal["unchanged", "rolled_back", "unknown"] = "unknown"
    rollback_error: str | None = None
    diagnostics: dict[str, Any] | None = None


class ContractResponse(BaseModel):
    """Envelope of every tool result; status describes the call, data holds the payload."""

    contract_version: Literal["2.0"] = CONTRACT_VERSION
    status: Literal["success", "error"]
    data: dict[str, Any] | None = None
    references: list[Reference] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: ContractError | None = None


# Published for every tool instead of the full model schema: the tool list stays small, docs/CONTRACTS.md has the details (V8).
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "contract_version": {"const": CONTRACT_VERSION},
        "status": {"enum": ["success", "error"]},
        "data": {"type": ["object", "null"]},
        "references": {"type": "array", "items": {"type": "object"}},
        "warnings": {"type": "array", "items": {"type": "string"}},
        "error": {"type": ["object", "null"]},
    },
    "required": ["contract_version", "status", "data", "references", "warnings", "error"],
}


class PublishedResponse(ContractResponse):
    """The envelope as the SDK validates and publishes it."""

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema, handler):
        return OUTPUT_SCHEMA


ToolResult = Annotated[CallToolResult, PublishedResponse]


SELECTION_PROVIDER = None  # set by app.py: document name -> selection list


def success(data, document=None, obj=None):
    """Successful result; references name the affected object, else the document."""
    references = [Reference(document=document, object=obj)] if document else []
    if document and SELECTION_PROVIDER and os.environ.get("FREECAD_MCP_SELECTION") == "1":
        try:
            data = {**data, "user_selection": SELECTION_PROVIDER(document)}
        except Exception:  # the hint must never turn a finished change into an error
            pass
    return ContractResponse(status="success", data=data, references=references, warnings=data.get("warnings") or [])


def contract_failure(error: Exception) -> ContractResponse:
    """The envelope of a failed call. Errors without details keep state "unknown": nobody can say whether the model changed."""
    if isinstance(error, FreeCADRemoteError):
        details = error.details
        failure = ContractError(
            code=error.code, message=details.get("message", str(error)),
            cause=details.get("cause", type(error).__name__),
            references=details.get("references", []),
            retryable=details.get("retryable", False), state=details.get("state", "unknown"),
            rollback_error=details.get("rollback_error"),
            diagnostics=details.get("diagnostics"),
        )
    else:
        if isinstance(error, (OSError, xmlrpc.client.Error)):
            code = "transport_error"
        elif isinstance(error, (ValueError, TypeError)) and not isinstance(error, json.JSONDecodeError):
            code = "invalid_arguments"
        else:
            code = "operation_failed"
        failure = ContractError(code=code, message=str(error) or type(error).__name__, cause=type(error).__name__)
    return ContractResponse(status="error", error=failure, references=failure.references)


def _all_finite(value):
    try:
        json.dumps(value, allow_nan=False)
        return True
    except ValueError:
        return False


def tool_result(result):
    """MCP result of an envelope or of [envelope, image]: the same JSON as structured content and as text, then the image."""
    response, *images = result if isinstance(result, list) else [result]
    if not isinstance(response, ContractResponse):
        raise TypeError(f"Tools must return ContractResponse, not {type(response).__name__}")
    if not _all_finite(response.model_dump()):
        response = response.model_copy(update={"warnings": [*response.warnings, NON_FINITE_WARNING]})
    text = response.model_dump_json()  # writes NaN and infinity as null
    return CallToolResult(
        content=[TextContent(type="text", text=text), *(image.to_image_content() for image in images if isinstance(image, Image))],
        structured_content=json.loads(text), is_error=response.status == "error")
