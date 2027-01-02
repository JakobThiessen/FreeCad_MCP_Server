"""Connection manager for the FreeCAD XML-RPC bridge.

Handles connection, reconnection, and health checks to the FreeCAD addon.
"""

import json
import math
import os
import re
import threading
import uuid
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


# Calls that load solver results, mesh a part or run tools against it can exceed the normal limit; the addon waits
# equally long (rpc_server.LONG_CALLS).
LONG_CALL_TIMEOUT_SECONDS = 600.0
LONG_CALLS = frozenset({("freecad_ai_bridge.fem_ops", "solve_status"), ("freecad_ai_bridge.fem_ops", "get_results"),
                        ("freecad_ai_bridge.fem_ops", "show_results"), ("freecad_ai_bridge.fem_ops", "create_mesh"),
                        ("freecad_ai_bridge.cam_ops", "check_job"),
                        # 3D surface and waterline paths (OpenCAMLib) take longer than the normal limit on Linux
                        ("freecad_ai_bridge.cam_ops", "create_operation"), ("freecad_ai_bridge.cam_ops", "edit_operation"),
                        ("freecad_ai_bridge.assembly_ops", "check_collisions"),
                        ("freecad_ai_bridge.parameter_ops", "export_configurations"),
                        ("freecad_ai_bridge.parameter_ops", "check_parameter_ranges")})
# Lettering on a freeform face needs several booleans on curved solids (up to about a minute)
LONG_CALLS |= {("freecad_ai_bridge.part_ops", "make_shapestring"), ("freecad_ai_bridge.recipes", "regenerate")}
# The SheetMetal add-on's booleans take about 30 s per hat or box shape on 26.3.0 (1.1.4: under 1 s).
LONG_CALLS |= {("freecad_ai_bridge.sheetmetal_ops", name) for name in (
    "create_base add_flange add_hem fold create_shape from_solid "
    "rip corner_relief cutout add_forming bend_table unfold").split()}
# Helical and large gears are lofted solids; gear sets and the rolling check take up to a few minutes.
LONG_CALLS |= {("freecad_ai_bridge.gear_ops", name) for name in (
    "create_gear create_pair create_planetary check_pair create_wheel").split()}
LONG_CALLS |= {("freecad_ai_bridge.drivetrain_ops", name) for name in "create_shaft mount check".split()}
LONG_CALLS |= {("freecad_ai_bridge.laser_ops", name) for name in "set_profile box tabs engrave export coupon".split()}
LONG_CALLS |= {("freecad_ai_bridge.print_ops", name) for name in "set_profile orient fit add_feature split calibration".split()}
LONG_CALLS |= {("freecad_ai_bridge.steel_ops", name) for name in "create_profile connect_end splice gusset".split()}
LONG_CALLS |= {("freecad_ai_bridge.carpentry_ops", name) for name in "create_floor_plan create_stair".split()}
LONG_CALLS |= {("freecad_ai_bridge.roof_ops", name) for name in "create_roof_frame add_roof_window add_dormer create_covering".split()}
LONG_CALLS |= {("freecad_ai_bridge.wood_ops", name) for name in "create_cabinet joint check".split()}
LONG_CALLS |= {("freecad_ai_bridge.mill_ops", "create_milling")}
LONG_CALLS |= {("freecad_ai_bridge.engine_ops", name) for name in "create_crank create_inline_crank set_angle create_camshaft".split()}
LONG_CALLS |= {("freecad_ai_bridge.emotor_ops", name) for name in "create_motor create_mount".split()}
LONG_CALLS |= {("freecad_ai_bridge.valve_ops", name) for name in "create_valve set_opening".split()}
LONG_CALLS |= {("freecad_ai_bridge.spring_ops", name) for name in "create_spring create_seal_groove".split()}


class FreeCADRemoteError(RuntimeError):
    """Bridge failure with machine-readable details and legacy compatibility."""

    def __init__(self, message: str, code: str = "legacy_error", details: dict = None):
        super().__init__(f"FreeCAD error: {message}")
        self.code = code
        self.details = details or {}


AGENT_HEADER = "X-FreeCAD-MCP-Agent"
TOKEN_ENVIRONMENT = "FREECAD_MCP_TOKEN"
AUTH_HINT = ("the bridge requires a token: set the same FREECAD_MCP_TOKEN (16+ characters) in the environment of FreeCAD and of "
             "this MCP server")


def bearer_header():
    """Authorization header value for FREECAD_MCP_TOKEN (A3, opt-in), or None. Never logged or echoed in errors."""
    token = os.environ.get(TOKEN_ENVIRONMENT)
    if not token:
        return None
    if token != token.strip() or not token.isprintable() or " " in token or not 16 <= len(token) <= 512:
        raise ValueError(f"{TOKEN_ENVIRONMENT} must be 16..512 printable characters without spaces")
    return f"Bearer {token}"


def agent_id() -> str:
    """Identity of this MCP server process for document locks: FREECAD_MCP_AGENT_ID, else a random ID per process."""
    global _agent_id
    configured = (os.environ.get("FREECAD_MCP_AGENT_ID") or "").strip()
    if configured:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", configured):
            raise ValueError("FREECAD_MCP_AGENT_ID must be 1..64 characters of letters, digits, '.', '_' or '-'")
        return configured
    if _agent_id is None:
        _agent_id = "agent-" + uuid.uuid4().hex[:12]
    return _agent_id


_agent_id = None


class _TimeoutTransport(xmlrpc.client.Transport):
    def __init__(self, timeout):
        super().__init__()
        self.timeout = timeout

    def send_headers(self, connection, headers):
        super().send_headers(connection, headers)
        connection.putheader(AGENT_HEADER, agent_id())
        authorization = bearer_header()
        if authorization is not None:
            connection.putheader("Authorization", authorization)

    def make_connection(self, host):
        connection = super().make_connection(host)
        connection.timeout = self.timeout
        return connection


def default_endpoint() -> tuple[str, int]:
    """Bridge address: FREECAD_MCP_HOST / FREECAD_MCP_PORT, else 127.0.0.1:9875 (one FreeCAD instance per agent)."""
    host = (os.environ.get("FREECAD_MCP_HOST") or "127.0.0.1").strip()
    raw = (os.environ.get("FREECAD_MCP_PORT") or "").strip()
    if not raw:
        return host, 9875
    try:
        port = int(raw)
    except ValueError:
        raise ValueError(f"FREECAD_MCP_PORT must be an integer between 1 and 65535, got {raw!r}") from None
    if not 1 <= port <= 65535:
        raise ValueError(f"FREECAD_MCP_PORT must be between 1 and 65535, got {port}")
    return host, port


def connect_failure(error, timeout) -> str:
    """Say in words why the bridge did not answer: nobody listening and a busy FreeCAD need different remedies."""
    if isinstance(error, ConnectionRefusedError):
        return "connection refused: nothing is listening on this port"
    if isinstance(error, TimeoutError):  # socket.timeout
        return f"no answer within {timeout:g} s: FreeCAD is listening but busy or blocked"
    return f"{type(error).__name__}: {error}"


class FreeCADConnection:
    """Manages the XML-RPC connection to the FreeCAD AI Bridge addon."""

    def __init__(self, host: str | None = None, port: int | None = None, timeout: float | None = None):
        default_host, default_port = default_endpoint()
        self.host = default_host if host is None else host
        self.port = default_port if port is None else port
        self.timeout = default_timeout() if timeout is None else timeout
        # xmlrpc.client.ServerProxy shares one HTTP connection and is not thread-safe, while the MCP SDK runs
        # synchronous tool handlers in worker threads. One proxy per thread keeps parallel calls apart.
        self._local = threading.local()
        self._connected = False
        self.auth_failed = False  # the bridge answered 401: token missing or wrong (A3)
        self.failure = ""  # why the last connect() failed, in words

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
            self.auth_failed = False
            self.failure = "" if self._connected else "the server at this address is not the AI Bridge"
            return self._connected
        except xmlrpc.client.ProtocolError as error:
            self._connected = False
            self.auth_failed = error.errcode == 401
            self.failure = f"the server answered with HTTP {error.errcode}"
            return False
        except Exception as error:
            self._connected = False
            self.failure = connect_failure(error, self.timeout)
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
        bearer_header()  # a malformed FREECAD_MCP_TOKEN is reported by name instead of as "cannot connect"
        if not self.is_connected:
            if not self.connect():
                if self.auth_failed:
                    raise ConnectionError(f"FreeCAD AI Bridge at {self.url} rejected the connection: {AUTH_HINT}.")
                raise ConnectionError(
                    f"Cannot connect to FreeCAD AI Bridge at {self.url}. "
                    f"Make sure FreeCAD is running with the AI Bridge addon enabled. Reason: {self.failure}."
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

    def call_function(self, module: str, function: str, /, **kwargs) -> Any:
        """Call a specific function in FreeCAD via the RPC bridge.

        This is the primary method for MCP tools - type-safe and validated.
        """
        self.ensure_connected()
        args_json = json.dumps(kwargs)
        proxy = self._proxy
        if (module, function) in LONG_CALLS:
            proxy = xmlrpc.client.ServerProxy(self.url, allow_none=True, transport=_TimeoutTransport(
                max(self.timeout, LONG_CALL_TIMEOUT_SECONDS)))
        response = proxy.execute_function(module, function, args_json)
        return self._parse_response(response)

    def claim_document(self, document: str, ttl_seconds: int) -> dict:
        """A2: claim a document for this agent (bridge started with FREECAD_MCP_LOCKS=1)."""
        self.ensure_connected()
        return self._parse_response(self._proxy.claim_document(document, ttl_seconds))

    def release_document(self, document: str) -> dict:
        self.ensure_connected()
        return self._parse_response(self._proxy.release_document(document))

    def get_activity_log(self, limit: int, agent: str) -> dict:
        """A4: recent changing calls with the agent ID that made them."""
        self.ensure_connected()
        return self._parse_response(self._proxy.get_activity_log(limit, agent))

    def get_document_locks(self) -> dict:
        self.ensure_connected()
        return self._parse_response(self._proxy.get_document_locks())

    def start_job(self, module: str, function: str, **kwargs) -> dict:
        """Queue a structured bridge operation and return its process-local job record."""
        self.ensure_connected()
        response = self._proxy.start_job(module, function, json.dumps(kwargs))
        return self._parse_response(response)

    def get_job(self, job_id: str) -> dict:
        """Read a job without replaying its operation."""
        self.ensure_connected()
        return self._parse_response(self._proxy.get_job(job_id))

    def cancel_job(self, job_id: str | None = None) -> dict:
        """Cancel queued work or ask running work to stop at its next checkpoint."""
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
