"""Shared MCP client of all live gates (docs/V2_CONTRACT.md, V2b): one place that knows how tool results look.

The gates read results only through the functions below, which understand the mixed 1.x results (JSON text or envelope, contract
errors without isError) and the uniform 2.0 results (always an envelope, isError on every failure).

GateSession also guards the second 2.0 change: a call that leaves out the document of a tool that could fall back to the active
document fails the gate, even if the tool call itself is expected to fail. Tests of the fallback itself use document_omitted().

Environment (diagnosis only):
- FREECAD_GATE_DOCUMENT_LOG=<file>: append such calls as JSON lines instead of failing.
- FREECAD_GATE_SIMULATE_V2=1: convert every 1.x response to the planned 2.0 form first, to prove that the gates read both. It does not
  test the server; error codes of tools without an envelope are unknown in 1.x and appear as "legacy_error".
"""

import contextlib
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.types import CallToolResult, TextContent

SIMULATE_V2 = os.environ.get("FREECAD_GATE_SIMULATE_V2") == "1"
_omission_reasons = []


# --- Reading results ---------------------------------------------------------------------------------------------------------------

def text_of(response):
    return " ".join(getattr(content, "text", "") for content in response.content)


def envelope(response):
    """The structured contract envelope, or None (1.x JSON text tools, schema errors)."""
    found = response.structured_content
    if not found or "contract_version" not in found:
        return None
    if found["contract_version"].startswith("1."):
        assert not response.is_error, ("1.x reports contract errors without isError", response)
    else:
        assert response.is_error == (found["status"] == "error"), ("2.0 sets isError exactly for failures", response)
    return found


def failed(response):
    """True for a failed call in either format."""
    found = envelope(response)
    return bool(response.is_error or (found and found["status"] == "error"))


def rejected_by_schema(response):
    """Rejected before the tool ran: isError without an envelope (1.x tools without an envelope report all errors like this)."""
    return bool(response.is_error and envelope(response) is None)


def data_of(found):
    """Payload of a successful envelope in its 1.x shape: list_objects wraps its list as {"objects": [...]} in 2.0."""
    data = found["data"]
    return data["objects"] if isinstance(data, dict) and set(data) == {"objects"} else data


def result_of(response):
    """Envelope if there is one, else the JSON of a 1.x text result, else None (failed without an envelope)."""
    found = envelope(response)
    if found is not None:
        return found
    return None if response.is_error else json.loads(response.content[0].text)


def payload(response):
    """Data of a call that must have succeeded, in either format."""
    assert not failed(response), response.content
    found = envelope(response)
    return data_of(found) if found is not None else json.loads(response.content[0].text)


def connected(response):
    """Whether the connect tool succeeded: 1.x answers with a sentence for both outcomes."""
    found = envelope(response)
    return found["status"] == "success" if found is not None else text_of(response).startswith("Connected")


def bridge_connected(response):
    """What get_status says about the connection (1.x: plain sentence without a connection)."""
    found = envelope(response)
    return found["data"]["connected"] if found is not None else not text_of(response).startswith("Not connected")


# --- Calls without a document ------------------------------------------------------------------------------------------------------

@contextlib.contextmanager
def document_omitted(reason):
    """Allow calls without a document: only for tests of the 1.x fallback itself. V2d turns them into rejection tests."""
    _omission_reasons.append(reason)
    try:
        yield
    finally:
        _omission_reasons.pop()


def document_parameters(tools):
    """Tools whose document may be left out -> name of that parameter; empty from 2.0 on."""
    found = {}
    for tool in tools:
        schema = tool.input_schema
        name = "name" if tool.name == "save_document" else "doc_name"
        if name in schema.get("properties", {}) and name not in schema.get("required", []):
            found[tool.name] = name
    return found


def _caller():
    frame = sys._getframe(1)
    lines = []
    while frame is not None and len(lines) < 4:
        path = Path(frame.f_code.co_filename)
        if path.parent == Path(__file__).parent and path.name != Path(__file__).name:
            lines.append(f"{path.name}:{frame.f_lineno}")
        frame = frame.f_back
    return lines


class GateSession(ClientSession):
    """ClientSession that refuses calls without a document (see module text)."""

    _document_parameters = None

    async def call_tool(self, name, arguments=None, *args, **kwargs):
        if self._document_parameters is None:
            self._document_parameters = document_parameters((await self.list_tools()).tools)
        parameter = self._document_parameters.get(name)
        if parameter and (arguments or {}).get(parameter) is None and not _omission_reasons:
            log = os.environ.get("FREECAD_GATE_DOCUMENT_LOG")
            if not log:
                raise AssertionError(f"{name} called without {parameter}: 2.0 requires the document ({_caller()})")
            with open(log, "a", encoding="utf-8") as stream:
                stream.write(json.dumps({"tool": name, "at": _caller()}) + "\n")
        response = await super().call_tool(name, arguments, *args, **kwargs)
        return simulate_v2(name, response) if SIMULATE_V2 else response


# --- Planned 2.0 form --------------------------------------------------------------------------------------------------------------

def simulate_v2(tool, response):
    """The response as the 2.0 contract describes it (docs/V2_CONTRACT.md, tables of changes)."""
    found = envelope(response)
    images = [content for content in response.content if content.type == "image"]
    if found is None and tool == "capture_view" and not response.is_error:
        found = json.loads(response.content[0].text)
    if found is None:
        text = text_of(response)
        if response.is_error and ("validation error" in text or "Unknown tool" in text):
            return response
        found = {"status": "success", "data": None, "references": [], "warnings": [], "error": None}
        if response.is_error or (tool == "connect" and not text.startswith("Connected")):
            found.update(status="error", error={
                "code": "legacy_error", "message": text, "cause": "", "references": [], "retryable": False, "state": "unknown",
                "rollback_error": None, "diagnostics": None})
        elif tool == "connect":
            found["data"] = {"message": text}
        elif tool == "get_status":
            found["data"] = ({"connected": True, **json.loads(text)} if text.startswith("{")
                             else {"connected": False, "documents": {}, "active_document": None})
        elif images:
            found["data"] = {"format": "png"}
        else:
            data = json.loads(response.content[0].text)
            found["data"] = {"objects": data} if isinstance(data, list) else data
    found = {**found, "contract_version": "2.0"}
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(found)), *images], structured_content=found,
                          is_error=found["status"] == "error")
