"""Connection manager for the FreeCAD XML-RPC bridge.

Handles connection, reconnection, and health checks to the FreeCAD addon.
"""

import json
import math
import os
import threading
import xmlrpc.client
from typing import Any

DEFAULT_TIMEOUT_SECONDS = 30.0
TIMEOUT_ENVIRONMENT = "FREECAD_MCP_TIMEOUT_SECONDS"


def default_timeout() -> float:
    """Per-request transport timeout; FREECAD_MCP_TIMEOUT_SECONDS overrides 30 s (finite, 0.1..3600)."""
    raw = os.environ.get(TIMEOUT_ENVIRONMENT)
    if raw is None or raw.strip() == "":
        return DEFAULT_TIMEOUT_SECONDS
    try:
        value = float(raw)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or not 0.1 <= value <= 3600:
        raise ValueError(f"{TIMEOUT_ENVIRONMENT} must be a finite number of seconds in 0.1..3600, got {raw!r}")
    return value


class FreeCADRemoteError(RuntimeError):
    """Bridge failure with machine-readable details and legacy compatibility."""

    def __init__(self, message: str, code: str = "legacy_error", details: dict = None):
        super().__init__(f"FreeCAD error: {message}")
        self.code = code
        self.details = details or {}


class _TimeoutTransport(xmlrpc.client.Transport):
    def __init__(self, timeout):
        super().__init__()
        self.timeout = timeout

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = self.timeout
        return connection


class FreeCADConnection:
    """Manages the XML-RPC connection to the FreeCAD AI Bridge addon."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9875, timeout: float | None = None):
        self.host = host
        self.port = port
        self.timeout = default_timeout() if timeout is None else timeout
        # xmlrpc.client.ServerProxy shares one HTTP connection and is not thread-safe, while the MCP SDK runs
        # synchronous tool handlers in worker threads. One proxy per thread keeps parallel calls apart.
        self._local = threading.local()
        self._connected = False

    @property
    def _proxy(self):
        return getattr(self._local, "proxy", None)

    @_proxy.setter
    def _proxy(self, value):
        self._local.proxy = value

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/RPC2"

    def connect(self) -> bool:
        """Establish connection to FreeCAD."""
        try:
            self._proxy = xmlrpc.client.ServerProxy(
                self.url,
                allow_none=True,
                transport=_TimeoutTransport(self.timeout),
            )
            result = self._proxy.ping()
            self._connected = result == "pong"
            return self._connected
        except Exception:
            self._connected = False
            return False

    @property
    def is_connected(self) -> bool:
        """Check if connection is alive."""
        if not self._proxy:
            if not self._connected:
                return False
            # connect() ran in another worker thread: proxies are per thread, so build this thread's own.
            self._proxy = xmlrpc.client.ServerProxy(
                self.url, allow_none=True, transport=_TimeoutTransport(self.timeout))
        try:
            return self._proxy.ping() == "pong"
        except Exception:
            self._connected = False
            return False

    def ensure_connected(self):
        """Ensure connection is established, attempt reconnect if needed."""
        if not self.is_connected:
            if not self.connect():
                raise ConnectionError(
                    f"Cannot connect to FreeCAD AI Bridge at {self.url}. "
                    "Make sure FreeCAD is running with the AI Bridge addon enabled."
                )

    def get_version(self) -> str:
        """Get FreeCAD version."""
        self.ensure_connected()
        return self._proxy.get_version()

    def execute(self, code: str) -> Any:
        """Execute arbitrary Python code in FreeCAD."""
        self.ensure_connected()
        response = self._proxy.execute(code)
        return self._parse_response(response)

    def call_function(self, module: str, function: str, **kwargs) -> Any:
        """Call a specific function in FreeCAD via the RPC bridge.

        This is the primary method for MCP tools - type-safe and validated.
        """
        self.ensure_connected()
        args_json = json.dumps(kwargs)
        response = self._proxy.execute_function(module, function, args_json)
        return self._parse_response(response)

    def start_job(self, module: str, function: str, **kwargs) -> dict:
        """Queue a structured bridge operation and return its process-local job record."""
        self.ensure_connected()
        response = self._proxy.start_job(module, function, json.dumps(kwargs))
        return self._parse_response(response)

    def get_job(self, job_id: str) -> dict:
        """Read a job without replaying its operation."""
        self.ensure_connected()
        return self._parse_response(self._proxy.get_job(job_id))

    def cancel_job(self, job_id: str) -> dict:
        """Cancel queued work or report that running work cannot be interrupted."""
        self.ensure_connected()
        return self._parse_response(self._proxy.cancel_job(job_id))

    def get_document_state(self) -> dict:
        """Get current document state."""
        self.ensure_connected()
        response = self._proxy.get_document_state()
        return self._parse_response(response)

    def _parse_response(self, response: str) -> Any:
        """Parse JSON response from RPC server."""
        data = json.loads(response)
        if "error" in data:
            error_msg = data.get("error_details", data["error"])
            if isinstance(error_msg, dict):
                raise FreeCADRemoteError(
                    error_msg["message"], error_msg["code"], error_msg,
                )
            if "traceback" in data:
                error_msg += f"\n{data['traceback']}"
            raise FreeCADRemoteError(error_msg)
        return data.get("result")
