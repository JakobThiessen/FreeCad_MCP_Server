"""A3: opt-in shared secret between the MCP server and the bridge.

With FREECAD_MCP_TOKEN set in the FreeCAD environment every XML-RPC request must carry `Authorization: Bearer <token>`; anything else is
answered with HTTP 401 before the body is processed. The MCP server sends the same variable from its own environment. Unset = no
authentication (unchanged default). A token that is set but too short is a startup error, never a silent fallback to "no authentication".
The token is compared in constant time and is never written to logs, errors or tool results. No FreeCAD import (host-testable).
This protects against other local processes and browsers guessing the port; it is not encryption (plain HTTP on loopback).
"""

import hmac
import os

TOKEN_ENVIRONMENT = "FREECAD_MCP_TOKEN"
HEADER = "Authorization"
MIN_LENGTH = 16
MAX_LENGTH = 512
MAX_DRAIN_BYTES = 1 << 20


def required_token(environ=None):
    """The configured token, or None when authentication is off. A malformed token raises ValueError (message never shows it)."""
    raw = (os.environ if environ is None else environ).get(TOKEN_ENVIRONMENT)
    if raw is None or raw == "":
        return None
    if raw != raw.strip() or not raw.isprintable() or " " in raw:
        raise ValueError(f"{TOKEN_ENVIRONMENT} must not contain spaces or control characters")
    if not MIN_LENGTH <= len(raw) <= MAX_LENGTH:
        raise ValueError(f"{TOKEN_ENVIRONMENT} must have {MIN_LENGTH}..{MAX_LENGTH} characters (for example: python -c \"import secrets; print(secrets.token_urlsafe(24))\")")
    return raw


def enabled(environ=None):
    return required_token(environ) is not None


def bearer_header(environ=None):
    """Header value a client sends for its configured token, or None without a token."""
    token = required_token(environ)
    return None if token is None else f"Bearer {token}"


def is_authorized(header_value, environ=None):
    """True when authentication is off or the header carries the configured token (constant-time comparison)."""
    token = required_token(environ)
    if token is None:
        return True
    if not isinstance(header_value, str):
        return False
    scheme, _, supplied = header_value.partition(" ")
    if scheme.lower() != "bearer":
        return False
    return hmac.compare_digest(supplied.encode("utf-8"), token.encode("utf-8"))


def reject_unauthorized(handler, environ=None):
    """Request-handler guard: answers 401 and returns True when the request must not be processed."""
    if is_authorized(handler.headers.get(HEADER), environ):
        return False
    try:  # read the body first so that the client sees the 401 and not a connection reset
        remaining = min(int(handler.headers.get("Content-Length") or 0), MAX_DRAIN_BYTES)
        while remaining > 0:
            chunk = handler.rfile.read(min(remaining, 65536))
            if not chunk:
                break
            remaining -= len(chunk)
    except (ValueError, OSError):
        pass
    handler.send_response(401, "Unauthorized")
    handler.send_header("WWW-Authenticate", "Bearer")
    handler.send_header("Content-Length", "0")
    handler.end_headers()
    return True


def describe(environ=None):
    return {"token_required": enabled(environ), "scheme": "Bearer", "transport": "plain HTTP on loopback"}
