"""Motion GIF of demo 8: the shafts turn with their real ratios and the sliding sleeve changes gear. Needs Pillow.

Run after run.py with the same --out folder: it opens gearbox.FCStd there, writes the frames and motion.gif and does not save
the moved model. Kinematic display only: parts are posed per frame, no contact or dynamics are computed.
"""
import math
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1])]
import _demo  # noqa: E402

STEP = 4.8        # input angle per frame in degrees: a third of the pitch of the 25 tooth pinion
TRAVEL = 10.0     # shift travel of sleeve, fork and rod, the spacing of the detent notches
A1 = -25 / 53                     # countershaft angle per input angle
LOOSE = {"G3B": -A1 * 49 / 29,    # 2nd speed gear
         "G3A": -A1 * 31 / 47}    # 1st speed gear
INPUT = ("G1A", "Welle1")
COUNTER = ("G2A", "G2C", "G2B")
SPEED = {"2": LOOSE["G3B"], "0": 0.0, "1": LOOSE["G3A"]}
HOUSING = ("Gehaeuse", "D1", "D3", "D2a_o", "D2b_o", "W1", "W3")
SHAFT_Z = {"countershaft": -100.939}     # height of the countershaft axis; all other axes are z = 0
SPECKS = ((-225, -150, -215), (300, 150, 120))     # two specks keep the camera the same in all frames
CAPTIONS = {"2": "2nd speed   i = 1.25", "0": "shifting", "1": "1st speed   i = 3.21"}

# (sleeve position in units of TRAVEL, engaged speed)
SEQUENCE = ([(-1.0, "2")] * 30 + [(x, "0") for x in (-0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75)]
            + [(1.0, "1")] * 30 + [(x, "0") for x in (0.75, 0.5, 0.25, 0.0, -0.25, -0.5, -0.75)])


async def demo(cad):
    cad.step("open the gearbox of run.py and triangulate the parts (turning meshes is fast, turning gear solids is not)")
    doc = (await cad("open_document", path=cad.path("gearbox.FCStd")))["name"]
    listing = await cad("list_objects", doc_name=doc)
    shown = []
    names = [item["name"] for item in (listing["objects"] if isinstance(listing, dict) else listing)]
    states = await cad("get_view_state", doc_name=doc, obj_names=names)
    for state in states["objects"]:
        name = state["name"]
        if not state["visible"]:
            continue
        await cad("set_visibility", doc_name=doc, obj_name=name, visible=False)
        if name in HOUSING:
            continue
        mesh = await cad("mesh_from_shape", doc_name=doc, obj_name=name, linear_deflection=0.15, name=f"M_{name}")
        shown.append((name, mesh.get("name") or mesh["reference"]["object"], state["color"]))
        print(f"  {name}", flush=True)
    meshes = {}
    for name, mesh, colour in shown:
        meshes[name] = mesh
        await cad("set_color", doc_name=doc, obj_name=mesh, r=colour[0], g=colour[1], b=colour[2])
    for number, (x, y, z) in enumerate(SPECKS):
        speck = (await cad("part_box", doc_name=doc, name=f"Speck{number}", length=0.05, width=0.05, height=0.05))["name"]
        await cad("set_placement", doc_name=doc, obj_name=speck, x=x, y=y, z=z)

    async def pose(name, degrees, shift=0.0, z0=0.0):
        """Turn a mesh by ``degrees`` about the axis along X at height ``z0`` and move it ``shift`` along X."""
        a = math.radians(degrees)
        await cad("set_placement", doc_name=doc, obj_name=meshes[name], x=shift, y=z0 * math.sin(a), z=z0 * (1 - math.cos(a)),
                  rx=(degrees + 180) % 360 - 180, ry=0, rz=0)

    cad.step(f"{len(SEQUENCE)} frames")
    frames, output = [], 0.0
    for index, (position, speed) in enumerate(SEQUENCE):
        angle = index * STEP
        if index:
            output += STEP * SPEED[speed]
        for name in ("Muffe", "Gabel", "Stange2"):
            await pose(name, 0, shift=position * TRAVEL)
        for name in INPUT + ("Passfeder1",):
            await pose(name, angle)
        for name in COUNTER + ("Welle2",):
            await pose(name, angle * A1, z0=SHAFT_Z["countershaft"])
        for name in ("G3B", "DogB"):
            await pose(name, angle * LOOSE["G3B"])
        for name in ("G3A", "DogA"):
            await pose(name, angle * LOOSE["G3A"])
        for name in ("Welle3", "Passfeder3"):
            await pose(name, output)
        await cad.picture(doc, f"frame{index:03d}.png")
        frames.append((cad.out / f"frame{index:03d}.png", CAPTIONS[speed]))
        if index % 10 == 0:
            print(f"  frame {index}", flush=True)
    await cad("close_document_safe", doc_name=doc, discard_changes=True)

    cad.step("motion.gif")
    save_gif(cad.out / "motion.gif", frames)


def speck_positions(image):
    """Pixel positions of the two specks: the left-most and the right-most dark pixel."""
    dark = image.convert("L").point(lambda value: 255 if value < 90 else 0)
    left, _, right, _ = dark.getbbox()
    found = []
    for column in (left, right - 1):
        top, bottom = dark.crop((column, 0, column + 1, image.height)).getbbox()[1::2]
        found.append((column, (top + bottom - 1) / 2))
    return found


def save_gif(path, frames):
    """Captioned GIF. The view is fitted anew for every frame (turned parts change the bounding box), so each frame is
    scaled and shifted until its two specks lie where they lie in the frame with the largest zoom; then they are erased."""
    from PIL import Image, ImageChops, ImageDraw, ImageFont

    images = [Image.open(picture).convert("RGB") for picture, _ in frames]
    marks = [speck_positions(image) for image in images]
    reference = max(marks, key=lambda pair: pair[1][0] - pair[0][0])
    background = images[0].getpixel((2, 2))
    aligned = []
    for image, ((x0, y0), (x1, _)) in zip(images, marks):
        draw = ImageDraw.Draw(image)
        for x, y in marks[len(aligned)]:
            draw.rectangle((x - 4, y - 4, x + 4, y + 4), fill=background)
        ratio = (x1 - x0) / (reference[1][0] - reference[0][0])     # source pixels per target pixel
        matrix = (ratio, 0, x0 - ratio * reference[0][0], 0, ratio, y0 - ratio * reference[0][1])
        aligned.append(image.transform(image.size, Image.AFFINE, matrix, resample=Image.BICUBIC, fillcolor=background))

    boxes = [ImageChops.difference(i, Image.new("RGB", i.size, background)).getbbox() for i in aligned]
    box = (min(b[0] for b in boxes) - 10, min(b[1] for b in boxes) - 40, max(b[2] for b in boxes) + 10, max(b[3] for b in boxes) + 10)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 20)
    except OSError:
        font = ImageFont.load_default(20)
    pages = []
    for image, (_, caption) in zip(aligned, frames):
        page = image.crop(box)
        ImageDraw.Draw(page).text((12, 10), caption, fill=(40, 44, 52), font=font)
        pages.append(page.quantize(128, dither=Image.Dither.NONE))
    pages[0].save(path, save_all=True, append_images=pages[1:], duration=90, loop=0, optimize=True)


if __name__ == "__main__":
    _demo.run(demo, "Demo 8: motion GIF")
