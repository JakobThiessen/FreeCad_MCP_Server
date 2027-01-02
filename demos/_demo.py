"""Shared helper of the demos: talk to a running FreeCAD through the MCP server, exactly as an AI assistant does.

Every demo calls only MCP tools (no FreeCAD Python). It creates a new document and leaves it open; existing documents are not
touched. Files (pictures, STEP, STL, drawings) go to ``--out``, by default a new folder in the temporary directory.
"""

import argparse
import asyncio
import base64
import math
import os
import re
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

    async def gif(self, name, document, frames, pose, ms=60, **options):
        """``await pose(i)``, take a picture for each of ``frames`` steps and join them to a GIF (needs Pillow).

        The parts are left in the pose of step 0."""
        try:
            from PIL import Image, ImageChops, ImageFilter
        except ImportError:
            print(f"  Pillow is not installed: {name} is skipped")
            return
        anchors = [] if "section" in options or "objects" in options else await self._anchors(document)
        images = []
        for number in range(frames):
            await pose(number)
            await self.picture(document, "frame.png", **{"width": 2048, "height": 1536, **options})
            images.append(Image.open(self.out / "frame.png").convert("RGB"))
        await pose(0)
        for anchor in anchors:
            await self("delete_object", doc_name=document, obj_name=anchor)
        (self.out / "frame.png").unlink()
        background = images[0].getpixel((0, 0))

        def drawn(image):
            return ImageChops.difference(image, Image.new("RGB", image.size, background))

        if anchors:  # the camera fits each pose anew: bring the two anchor specks of every picture onto those of the first
            reference = drawn(images[0]).getbbox()
            for number, image in enumerate(images):
                box = drawn(image).getbbox()
                if box != reference:
                    canvas = Image.new("RGB", image.size, background)
                    size = (reference[2] - reference[0], reference[3] - reference[1])
                    canvas.paste(image.crop(box).resize(size, Image.LANCZOS), reference[:2])
                    images[number] = canvas
        # crop all pictures alike to what any of them shows (without the specks of the anchors), keeping 4:3
        boxes = [drawn(image).filter(ImageFilter.MinFilter(9)).getbbox() for image in images]
        left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        width = max(right - left, (bottom - top) * 4 / 3) * 1.08
        x, y = (left + right - width) / 2, (top + bottom - width * 3 / 4) / 2
        area = (round(x), round(y), round(x + width), round(y + width * 3 / 4))
        cropped = []
        for image in images:
            canvas = Image.new("RGB", (area[2] - area[0], area[3] - area[1]), background)
            canvas.paste(image, (-area[0], -area[1]))
            cropped.append(canvas.resize((480, 360), Image.LANCZOS))
        palette = cropped[0].quantize(64, dither=Image.Dither.NONE)  # few colours keep the file small
        small = [image.quantize(palette=palette, dither=Image.Dither.NONE) for image in cropped]
        small[0].save(self.out / name, save_all=True, append_images=small[1:], duration=ms, loop=0, optimize=True)

    async def _anchors(self, document):
        """Two invisibly small boxes far outside the model, so that the camera does not zoom while parts move."""
        data = await self("list_objects", doc_name=document)
        items = data["objects"] if isinstance(data, dict) else data
        boxes = [item["bounding_box"] for item in items if item.get("bounding_box")]
        low = [min(b[f"{axis}_min"] for b in boxes) for axis in "xyz"]
        high = [max(b[f"{axis}_max"] for b in boxes) for axis in "xyz"]
        half = 1.4 * max(h - l for l, h in zip(low, high))
        anchors = []
        for sign in (-1, 1):
            corner = {axis: (l + h) / 2 + sign * half for axis, l, h in zip("xyz", low, high)}
            made = await self("part_box", doc_name=document, length=0.05, width=0.05, height=0.05, name="FrameAnchor", **corner)
            anchors.append(made["name"])
        return anchors

    async def spinner(self, document, name, axis, centre):
        """A function ``turn(angle, orbit=None)``: set the object to ``angle`` degrees about its own axis, and move its
        origin by ``orbit`` degrees (default: ``angle``) around ``centre``; ``axis`` is "x", "y" or "z"."""
        text = (await self("set_placement", doc_name=document, obj_name=name))["placement"]
        start = [float(value) for value in re.search(r"Pos=\(([^)]*)\)", text).group(1).split(",")]
        first, second = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
        vector = {f"axis_{key}": int(key == axis) for key in "xyz"}
        turned = [0.0]

        async def turn(angle, orbit=None):
            a = math.radians(angle if orbit is None else orbit)
            u, v = start[first] - centre[first], start[second] - centre[second]
            position = list(start)
            position[first] = centre[first] + u * math.cos(a) - v * math.sin(a)
            position[second] = centre[second] + u * math.sin(a) + v * math.cos(a)
            await self("rotate_object", doc_name=document, obj_name=name, angle=angle - turned[0], **vector)
            await self("set_placement", doc_name=document, obj_name=name, x=position[0], y=position[1], z=position[2])
            turned[0] = angle

        return turn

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
