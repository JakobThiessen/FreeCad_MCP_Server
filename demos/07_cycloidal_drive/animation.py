"""Pictures for the README: the drive is put together, then it runs. Writes PNG frames and, with Pillow, a GIF."""
import assembly as a
import design as d

VIEW = [-0.55, 0.62, -0.75]        # looking down on the drive
STEPS = [  # caption, components (by the start of their name) that arrive together, height they come from
    ("Plate", ("Plate",), 0),
    ("20 housing pins", ("RingPin", "Dowel"), 45),
    ("Ring", ("Ring", "Washer1"), 50),
    ("Eccentric shaft with disc A", ("Shaft", "BearingDiscA", "DiscA"), 60),
    ("Disc B, half a turn apart", ("Washer2", "Washer3", "DiscB", "BearingDiscB"), 55),
    ("Output flange with 6 pins", ("Washer4", "Carrier", "OutPin", "Bearing608", "Circlip", "BearingLower", "SpacerInner", "SpacerOuter",
                                   "BearingUpper"), 60),
    ("Cover", ("Cover", "MainScrew"), 60),
    ("Retainer", ("Retainer", "RetainerScrew"), 40),
    ("Motor", ("Motor", "MotorScrew", "SetScrew"), 0),
]


def members(links, starts):
    def belongs(name):
        rest = [name[len(start):] for start in starts if name.startswith(start)]
        return any(not text or text.isdigit() for text in rest)
    return [name for name in links if belongs(name)]


async def markers(cad, doc, low, high):
    """Two specks at the corners of the picture space, so that every frame has the same scale."""
    names = []
    for number, corner in enumerate((low, high)):
        made = (await cad("part_box", doc_name=doc, name=f"Speck{number}", length=0.05, width=0.05, height=0.05))["name"]
        await cad("set_placement", doc_name=doc, obj_name=made, x=corner[0], y=corner[1], z=corner[2])
        names.append(made)
    return names


async def build_up(cad, doc, assembly, links, folder, specks, steps=STEPS, first=0, drops=(0.55, 0.18, 0)):
    """Frames of the assembly sequence, starting with step number ``first``."""
    rest = {row[0]: row for row in a.components()}
    shown, frames = [], []
    for number, (caption, starts, height) in enumerate(steps):
        group = members(links, starts)
        for part, lift in enumerate(drops if height else (0,)):
            if number < first:
                continue
            for name in group:
                _n, _p, (x, y, z), rotation = rest[name]
                await cad("assembly_set_component_pose", doc_name=doc, assembly_name=assembly, component_name=links[name],
                          position=[x, y, z + lift * height], rotation=list(rotation), solve=False)
            await cad("recompute_document", doc_name=doc)
            picture = f"{folder}/b{number:02d}_{part}.png"
            await cad.picture(doc, picture, objects=[links[name] for name in shown + group] + specks, direction=VIEW, edges=True)
            frames.append((picture, caption))
        shown += group
    return frames


RUNNING = ("Plate", "Shaft", "RingPin", "Ring", "DiscA", "DiscB", "BearingDiscA", "BearingDiscB", "OutPin")


async def running(cad, doc, assembly, links, folder, specks, start, stop, count, before=a.SHAFT_ANGLE):
    """Frames of the open drive from motor angle ``start`` to ``stop`` (the last angle is left out)."""
    group = [links[name] for name in members(links, RUNNING)]
    for index in range(count):
        angle = start + (stop - start) * index / count
        await a.turn(cad, doc, assembly, links, angle, before)
        before = angle
        await cad("recompute_document", doc_name=doc)
        await cad.picture(doc, f"{folder}/r{round(angle):05d}.png", objects=group + specks, direction=[-0.28, 0.32, -1], edges=True)
    await a.turn(cad, doc, assembly, links, a.SHAFT_ANGLE, before)


def output_angle(motor_angle):
    return motor_angle / d.RATIO


def save_gif(path, build_frames, run_frames, size=(560, 420)):
    """Captioned GIF: every assembly step with a short stop, then the running drive. Needs Pillow; False without it."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 20)
    except OSError:
        font = ImageFont.load_default(20)

    def page(picture, box, specks, caption):
        image = Image.open(picture).convert("RGB")
        for x, y in specks:  # wipe out the two size markers; the camera is the same in all frames
            image.paste(image.getpixel((5, 5)), (x - 5, y - 5, x + 6, y + 6))
        image = image.crop(box).resize(size, Image.LANCZOS)
        ImageDraw.Draw(image).text((16, 12), caption, fill=(40, 44, 52), font=font)
        return image

    images, times = [], []
    for index, (picture, caption) in enumerate(build_frames):
        last = index + 1 == len(build_frames) or build_frames[index + 1][1] != caption
        images.append(page(picture, (150, 125, 1050, 800), ((306, 713), (894, 185)), caption))
        times.append(1800 if index + 1 == len(build_frames) else 650 if last else 90)
    for picture, angle in run_frames:
        images.append(page(picture, (150, 112, 1050, 787), ((267, 499), (933, 375)),
                           f"19 : 1    motor {angle:4.0f}°    output {-output_angle(angle) or 0.0:6.1f}°"))
        times.append(90)
    small = [image.quantize(48, dither=Image.Dither.NONE) for image in images]
    small[0].save(path, save_all=True, append_images=small[1:], duration=times, loop=0, optimize=True)
    return True
