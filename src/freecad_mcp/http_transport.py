"""Streamable HTTP transport: loopback only, every request needs the bearer token.

stdio stays the default. There is deliberately no option to listen on other interfaces; for remote use put an SSH
tunnel in front.
"""

from __future__ import annotations

import hmac
import os

HOST = "127.0.0.1"
TOKEN_VARIABLE = "FREECAD_MCP_HTTP_TOKEN"
MIN_TOKEN_LENGTH = 16


def token_from_environment(environ=None) -> str:
    token = (os.environ if environ is None else environ).get(TOKEN_VARIABLE, "")
    if len(token) < MIN_TOKEN_LENGTH or not token.isascii() or not token.isprintable() or " " in token:
        raise SystemExit(f"Set {TOKEN_VARIABLE} to a secret of at least {MIN_TOKEN_LENGTH} characters without spaces.")
    return token


def require_token(app, token: str):
    """ASGI wrapper answering 401 unless the request carries 'Authorization: Bearer <token>'."""
    expected = f"Bearer {token}".encode("ascii")

    async def guarded(scope, receive, send):
        if scope["type"] == "lifespan":
            return await app(scope, receive, send)
        given = dict(scope.get("headers") or []).get(b"authorization", b"")
        if scope["type"] != "http" or not hmac.compare_digest(given, expected):
            await send({"type": "http.response.start", "status": 401,
                        "headers": [(b"www-authenticate", b"Bearer"), (b"content-length", b"0")]})
            return await send({"type": "http.response.body", "body": b""})
        return await app(scope, receive, send)

    return guarded


def serve_http(port: int) -> None:
    token = token_from_environment()
    import uvicorn

    from freecad_mcp.server import mcp

    application = require_token(mcp.streamable_http_app(host=HOST), token)
    print(f"freecad-mcp: http://{HOST}:{port}/mcp (bearer token from {TOKEN_VARIABLE})", flush=True)
    uvicorn.run(application, host=HOST, port=port, log_level="warning")
