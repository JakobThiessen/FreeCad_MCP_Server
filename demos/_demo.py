"""Shared helper of the demos: talk to a running FreeCAD through the MCP server, exactly as an AI assistant does.

Every demo calls only MCP tools (no FreeCAD Python). It creates a new document and leaves it open; existing documents are not
touched. Files (pictures, STEP, STL, drawings) go to ``--out``, by default a new folder in the temporary directory.
"""

import argparse
import asyncio
import base64
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class DemoError(RuntimeError):
    pass


class Cad:
    def __init__(self, session, out):
        self.session, self.out = session, out

    async def __call__(self, tool, /, **arguments):
        """Call one MCP tool and return its data; stop the demo with the tool's message if it fails."""
        response = await self.session.call_tool(tool, arguments)
        envelope = response.structured_content or {}
        text = " ".join(getattr(item, "text", "") for item in response.content)
        if response.is_error or envelope.get("status") == "error":
            raise DemoError(f"{tool}: {envelope.get('error') or text}")
        return envelope.get("data", text)

    def step(self, text):
        print(f"- {text}", flush=True)

    def path(self, name):
        return str(self.out / name)

    async def picture(self, document, name, view="isometric", **options):
        """Save what FreeCAD shows as a PNG file."""
        response = await self.session.call_tool("capture_view", {"doc_name": document, "view": view,
                                                                 "width": 1200, "height": 900, **options})
        images = [item for item in response.content if getattr(item, "type", "") == "image"]
        if not images:
            raise DemoError(f"capture_view: {' '.join(getattr(item, 'text', '') for item in response.content)}")
        (self.out / name).write_bytes(base64.b64decode(images[0].data))

    async def select(self, document, obj, kind, **filters):
        """The one face or edge of ``obj`` that matches the geometric filters (no hard-coded element numbers)."""
        data = await self("select_subelement", doc_name=document, obj_name=obj, kind=kind, filters=filters)
        return data["selection"]


def run(demo, title, toolsets=""):
    """Parse the options, connect to FreeCAD and run ``demo(cad)``."""
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument("--port", type=int, default=9875, help="port of the FreeCAD AI Bridge (default 9875)")
    parser.add_argument("--out", default="", help="folder for the result files (default: a new temporary folder)")
    args = parser.parse_args()
    out = Path(args.out).resolve() if args.out else Path(tempfile.mkdtemp(prefix="freecad-mcp-demo-"))
    out.mkdir(parents=True, exist_ok=True)

    async def main():
        environment = dict(os.environ)
        if toolsets:
            environment["FREECAD_MCP_TOOLSETS"] = toolsets
        server = StdioServerParameters(command=sys.executable, args=["-m", "freecad_mcp.server"], env=environment)
        async with stdio_client(server) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            cad = Cad(session, out)
            try:
                connected = await cad("connect", port=args.port)
                if "Connected" not in str(connected) and not isinstance(connected, dict):
                    raise DemoError(str(connected))
                print(title, flush=True)
                await demo(cad)
            except DemoError as error:
                return str(error)
        return ""

    failure = asyncio.run(main())
    if failure:
        print(f"FAILED: {failure}", file=sys.stderr)
        sys.exit(1)
    print(f"Done. Files: {out}")
