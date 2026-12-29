"""Assembly of the cycloidal drive: 71 components, poses for any motor angle, collision check, check of the way every part takes when it is mounted."""
from math import cos, radians, sin

import design as d
from parts import SCREW_CIRCLE

STEEL, DARK, ALU = (0.72, 0.74, 0.77), (0.33, 0.35, 0.38), (0.80, 0.83, 0.87)
COLORS = {"Plate": (0.45, 0.52, 0.60), "Ring": ALU, "Cover": (0.45, 0.52, 0.60), "Retainer": ALU, "Shaft": (0.95, 0.66, 0.20),
          "DiscA": (0.20, 0.62, 0.52), "DiscB": (0.87, 0.42, 0.26), "Carrier": (0.25, 0.47, 0.78), "Motor": (0.22, 0.23, 0.25),
          "RingPin": STEEL, "OutPin": (0.60, 0.74, 0.92), "OutPin1": (0.10, 0.20, 0.55), "Bearing": (0.88, 0.89, 0.91), "Screw": DARK, "Set": DARK,
          "Washer": (0.72, 0.50, 0.22)}
SHAFT_ANGLE = 9.0   # in this position the two set screws can be reached through the holes in the plate


def spread(count, radius, start=0.0):
    return [(radius * cos(radians(start + 360 / count * i)), radius * sin(radians(start + 360 / count * i))) for i in range(count)]


def components(angle=SHAFT_ANGLE):
    """[(component name, part, position, rotation about X/Y/Z)] at a motor angle, in the order of mounting."""
    at = d.pose(angle)
    rows = [("Motor", "Motor", (0, 0, -56), (0, 0, 0)), ("Plate", "Plate", (0, 0, 0), (0, 0, 0))]
    rows += [(f"MotorScrew{i}", "ScrewM5x12", (x, y, 7), (180, 0, 0)) for i, (x, y) in enumerate(spread(4, 47.14 / 2 ** 0.5, 45), 1)]
    rows += [("Shaft", "Shaft", (0, 0, d.STACK["Shaft"]), (0, 0, at["Shaft"][2]))]
    rows += [(f"SetScrew{i}", "SetScrewM4x4", (4 * cos(radians(a)), 4 * sin(radians(a)), 7), (0, 90, a))
             for i, a in enumerate((angle, angle + 90), 1)]
    rows += [(f"RingPin{i}", "RingPin", (x, y, 10.6), (0, 0, 0)) for i, (x, y) in enumerate(spread(d.RING_PINS, d.PIN_CIRCLE), 1)]
    rows += [(f"Dowel{i}", "Dowel", (x, y, 9.6), (0, 0, 0)) for i, (x, y) in enumerate(spread(2, SCREW_CIRCLE), 1)]
    rows += [("Ring", "Ring", (0, 0, d.STACK["Ring"]), (0, 0, 0))]
    for name in ("DiscA", "DiscB"):
        x, y, turn = at[name]
        rows += [(f"Bearing{name}", "Bearing6804", (x, y, d.STACK[name] + 0.5), (0, 0, turn)),
                 (name, "Disc", (x, y, d.STACK[name]), (0, 0, turn))]
    rows += [(f"Washer{i}", "Washer", (0, 0, z), (0, 0, 0)) for i, z in enumerate((16, 25.2, 26, 35.2), 1)]
    slow = at["Carrier"][2]
    rows += [("Bearing608", "Bearing608", (0, 0, 38.5), (0, 0, slow))]
    rows += [(f"OutPin{i}", "OutPin", (x, y, 17), (0, 0, slow)) for i, (x, y) in enumerate(spread(d.OUT_PINS, d.OUT_CIRCLE, slow), 1)]
    rows += [("Carrier", "Carrier", (0, 0, d.STACK["Carrier"]), (0, 0, slow)), ("Circlip", "Circlip", (0, 0, 43.5), (0, 0, slow)),
             ("BearingLower", "Bearing6814", (0, 0, 46), (0, 0, 0)), ("SpacerInner", "SpacerInner", (0, 0, 56), (0, 0, slow)),
             ("SpacerOuter", "SpacerOuter", (0, 0, 56), (0, 0, 0)), ("BearingUpper", "Bearing6814", (0, 0, 61), (0, 0, 0)),
             ("Cover", "Cover", (0, 0, d.STACK["Cover"]), (0, 0, 0))]
    rows += [(f"MainScrew{i}", "ScrewM5x55", (x, y, 5), (0, 0, 0)) for i, (x, y) in enumerate(spread(8, SCREW_CIRCLE, 22.5), 1)]
    rows += [("Retainer", "Retainer", (0, 0, d.STACK["Retainer"]), (0, 0, 0))]
    rows += [(f"RetainerScrew{i}", "ScrewM4x12", (x, y, 64), (0, 0, 0)) for i, (x, y) in enumerate(spread(8, SCREW_CIRCLE), 1)]
    return rows


LEVELS = (("MotorScrew", -95), ("Motor", -60), ("Plate", 0), ("RingPin", 40), ("Dowel", 40), ("Ring", 55), ("Washer1", 80),
          ("BearingDiscA", 85), ("DiscA", 100), ("SetScrew", 133), ("Shaft", 133), ("Washer2", 162), ("Washer3", 168),
          ("BearingDiscB", 174), ("DiscB", 187), ("Washer4", 194), ("OutPin", 221), ("Bearing608", 256), ("Circlip", 281),
          ("BearingLower", 291), ("Spacer", 311), ("BearingUpper", 326), ("Carrier", 346), ("Cover", 406), ("MainScrew", 456),
          ("RetainerScrew", 506), ("Retainer", 476))


def exploded(links):
    """Offsets along the axis for the exploded view."""
    return {link: [0, 0, next(up for start, up in LEVELS if name.startswith(start))] for name, link in links.items()}


def color(name):
    if name in COLORS:
        return COLORS[name]
    return next((value for start, value in COLORS.items() if name.startswith(start)), DARK if "Screw" in name else STEEL)


async def build(cad, parts_doc, bodies, path):
    doc = (await cad("create_document", name="Drive"))["name"]
    await cad("save_document_safe", doc_name=doc, path=path)
    assembly = (await cad("assembly_create", doc_name=doc, name="CycloidalDrive"))["name"]
    links = {}
    for name, part, position, rotation in components():
        links[name] = (await cad("assembly_add_component", doc_name=doc, assembly_name=assembly, source_document=parts_doc,
                                 source_object=bodies[part], name=name, position=list(position), rotation=list(rotation)))["name"]
        await cad("set_color", doc_name=doc, obj_name=links[name], **dict(zip("rgb", color(name))))
    await cad("assembly_set_grounded", doc_name=doc, assembly_name=assembly, component_name=links["Plate"])
    await cad("save_document_safe", doc_name=doc, path=path, overwrite=True)
    return doc, assembly, links


async def turn(cad, doc, assembly, links, angle, before=SHAFT_ANGLE):
    """Move all rotating components to a motor angle; returns nothing. The poses are exact, no solver is involved."""
    old = {row[0]: row for row in components(before)}
    for name, _part, position, rotation in components(angle):
        if name in links and (position, rotation) != old[name][2:]:
            await cad("assembly_set_component_pose", doc_name=doc, assembly_name=assembly, component_name=links[name],
                      position=list(position), rotation=list(rotation), solve=False)


async def overlaps(cad, doc, assembly, between=None):
    """Pairs of components that share volume (more than 0.001 mm3), all or only those between two groups."""
    found = await cad("assembly_check_collisions", doc_name=doc, assembly_name=assembly, volume_tolerance=0.001,
                      interference_only=True, **({"between": between} if between else {}))
    return [(pair["first"], pair["second"], round(pair["intersection_volume"], 4)) for pair in found["interferences"]], found


OUTPUT = ("Carrier", "Bearing608", "OutPin", "Circlip", "BearingLower", "Spacer", "BearingUpper")
ROTOR = ("Shaft", "BearingDisc", "Disc", "Washer2", "Washer3")
HOUSING = ("Plate", "RingPin", "Dowel", "Ring", "Washer1")
# (what is moved into place, side it comes from: 1 = above, -1 = below, 0 = radially, what is already there), as name beginnings
MOUNTING = (
    (("BearingDiscA", "DiscA"), -1, ("Shaft",)),
    (("BearingDiscB", "DiscB"), 1, ("Shaft", "BearingDiscA", "DiscA", "Washer2", "Washer3")),
    (ROTOR, 1, HOUSING),
    (("Bearing608", "OutPin", "BearingLower", "Spacer", "BearingUpper"), -1, ("Carrier",)),   # the circlip is sprung open over the end
    (OUTPUT, 1, ("Cover",)),
    ((*OUTPUT, "Cover"), 1, (*HOUSING, *ROTOR, "Washer4")),
    (("MainScrew",), 1, ("Cover", "Ring", "Plate", *OUTPUT)),
    (("Retainer",), 1, ("Cover", "MainScrew", *OUTPUT)),
    (("Motor",), -1, ("Plate", "Shaft")),
    (("SetScrew",), 0, ("Plate", "Shaft")))


async def blocked_ways(cad, doc, assembly, links, distances=(1, 3, 6, 10, 15, 21, 28, 36)):
    """Move every group back along its mounting direction; returns [(group, distance, part, part, volume)] where something is in the way.

    A collision check of the finished assembly cannot see a part that fits in its place but cannot get there.
    """
    rows, found = components(), []

    def members(starts):
        return [row for row in rows if row[0].startswith(tuple(starts))]

    for moving, side, there in MOUNTING:
        group = members(moving)
        between = [[links[row[0]] for row in group], [links[row[0]] for row in members(there) if row not in group]]
        for distance in (*distances, 0):
            for name, _part, (x, y, z), rotation in group:
                angle = radians(rotation[2])
                offset = (0, 0, side * distance) if side else (distance * cos(angle), distance * sin(angle), 0)
                await cad("assembly_set_component_pose", doc_name=doc, assembly_name=assembly, component_name=links[name],
                          position=[x + offset[0], y + offset[1], z + offset[2]], rotation=list(rotation), solve=False)
            if distance:
                hits, _all = await overlaps(cad, doc, assembly, between)
                found += [(moving[0], distance, *hit) for hit in hits]
    return found
