"""Bind address of the AI Bridge; shared by the addon start-up and host tests (no FreeCAD import)."""

import os

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9875
HOST_ENVIRONMENT = "FREECAD_MCP_HOST"
PORT_ENVIRONMENT = "FREECAD_MCP_PORT"


def resolve_endpoint(preference_host: str = DEFAULT_HOST, preference_port: int = DEFAULT_PORT, environ=None):
    """Environment (FREECAD_MCP_HOST / FREECAD_MCP_PORT) overrides the stored preferences.

    One FreeCAD instance per agent: start each instance with its own FREECAD_MCP_PORT. An invalid port is an error
    rather than a silent fallback, so two agents never end up on the same bridge by accident.
    """
    environ = os.environ if environ is None else environ
    host = (environ.get(HOST_ENVIRONMENT) or preference_host or DEFAULT_HOST).strip()
    raw = (environ.get(PORT_ENVIRONMENT) or "").strip()
    if not raw:
        return host, int(preference_port)
    try:
        port = int(raw)
    except ValueError:
        raise ValueError(f"{PORT_ENVIRONMENT} must be an integer between 1 and 65535, got {raw!r}") from None
    if not 1 <= port <= 65535:
        raise ValueError(f"{PORT_ENVIRONMENT} must be between 1 and 65535, got {port}")
    return host, port
