"""HTTP transport: loopback only, token required. Starts the real server process, no FreeCAD needed."""

import asyncio
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from freecad_mcp import http_transport

TOKEN = "test-token-0123456789"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class HttpTransport(unittest.TestCase):
    def test_token_is_required_and_long_enough(self):
        for bad in ({}, {"FREECAD_MCP_HTTP_TOKEN": "short"}, {"FREECAD_MCP_HTTP_TOKEN": "has a space in the token"}):
            with self.assertRaises(SystemExit):
                http_transport.token_from_environment(bad)

    def test_server_answers_only_with_token(self):
        port = free_port()
        server = subprocess.Popen([sys.executable, "-c", f"from freecad_mcp import cli; cli.main(['serve','--http','--port','{port}'])"],
                                  env={**os.environ, "FREECAD_MCP_HTTP_TOKEN": TOKEN},
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            url = f"http://127.0.0.1:{port}/mcp"
            deadline = time.monotonic() + 60
            while True:
                try:
                    urllib.request.urlopen(urllib.request.Request(url, data=b"{}", method="POST"), timeout=5)
                    self.fail("request without token was accepted")
                except urllib.error.HTTPError as error:
                    self.assertEqual(error.code, 401)
                    break
                except OSError:
                    self.assertLess(time.monotonic(), deadline, "server did not start")
                    time.sleep(0.2)

            async def tools():
                async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"}) as http:
                    async with streamable_http_client(url, http_client=http) as streams:
                        async with ClientSession(streams[0], streams[1]) as session:
                            await session.initialize()
                            return (await session.list_tools()).tools

            self.assertIn("get_capabilities", [tool.name for tool in asyncio.run(tools())])
        finally:
            server.terminate()
            server.wait(timeout=30)


if __name__ == "__main__":
    unittest.main()
