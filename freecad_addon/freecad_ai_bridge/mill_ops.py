"""Flat panels and plates laid out on a raw board with a CAM job for a 3-axis router (toolset "woodwork").

The sheet lies with its top at z = 0. Drilled holes and grooves in the upper face are machined, then the outlines with
holding tabs. What a 3-axis router cannot reach from above is reported, not silently left out.
"""

import math

import FreeCAD
import Part

from freecad_ai_bridge import wood_math
from freecad_ai_bridge.mech_support import calculate, fail, feature, lookup, number, one_solid
from freecad_ai_bridge.part_support import _get_doc, _get_object

V = FreeCAD.Vector
Z = V(0, 0, 1)
DRILL_UP_TO = 12.0


def _moved(shape, rotation):
    """The shape turned about the origin, with the rotation worked into its geometry."""
    turned = shape.copy()
    turned.transformShape(FreeCAD.Placement(V(), rotation).toMatrix(), True)
    return turned


def _flat(shape):
    """Turn a plate so that its largest flat faces are horizontal and its longer side runs along X."""
    planes = [f for f in shape.Faces if isinstance(f.Surface, Part.Plane)]
    if not planes:
        raise ValueError("a plate needs flat faces")
    normal = max(planes, key=lambda f: f.Area).normalAt(0, 0)
    if abs(normal.z) < 0.999999:
        shape = _moved(shape, FreeCAD.Rotation(normal, Z))
    box = shape.BoundBox
    if box.YLength > box.XLength + 1e-6:
        shape = _moved(shape, FreeCAD.Rotation(Z, 90))
    return shape


def _vertical_holes(shape):
    """Faces of round holes with a vertical axis: (face index, diameter, bottom, top, centre)."""
    found = []
    for index, face in enumerate(shape.Faces, 1):
        surface = face.Surface
        if surface.__class__.__name__ != "Cylinder" or abs(surface.Axis.z) < 0.999:
            continue
        u0, u1 = face.ParameterRange[:2]
        box = face.BoundBox
        probe = V(surface.Center.x, surface.Center.y, box.Center.z)
        if u1 - u0 < 1.8 or shape.isInside(probe, 1e-6, True):
            continue
        found.append((index, 2 * surface.Radius, box.ZMin, box.ZMax, probe))
    return found


def _floors(shape, holes):
    """Flat grounds of grooves and pockets seen from above: face index and depth."""
    box = shape.BoundBox
    result = []
    for index, face in enumerate(shape.Faces, 1):
        if not isinstance(face.Surface, Part.Plane) or face.normalAt(0, 0).z < 0.999:
            continue
        z = face.BoundBox.ZMax
        if not box.ZMin + 0.01 < z < box.ZMax - 0.01:
            continue
        centre = face.BoundBox.Center
        if any(math.hypot(centre.x - h[4].x, centre.y - h[4].y) < h[1] / 2 and abs(h[2] - z) < 0.01 for h in holes):
            continue  # the floor of a blind hole
        result.append((index, z))
    return result


def _side_up(shape):
    """Put the face with more blind holes and grooves on top; returns the shape and what stays on the underside."""
    def below(item):
        box = item.BoundBox
        holes = _vertical_holes(item)
        count = sum(1 for h in holes if h[2] - box.ZMin < 0.01 and box.ZMax - h[3] > 0.01)
        turned = _moved(item, FreeCAD.Rotation(V(1, 0, 0), 180))
        return count + len(_floors(turned, _vertical_holes(turned)))

    turned = _moved(shape, FreeCAD.Rotation(V(1, 0, 0), 180))
    first, second = below(shape), below(turned)
    return (turned, second) if second < first else (shape, first)


def _plates(doc, cabinet_name, object_names):
    if bool(cabinet_name) == bool(object_names):
        raise fail("give either cabinet_name or object_names")
    if cabinet_name:
        _group, data = lookup(doc, cabinet_name, "cabinet")
        objects = [doc.getObject(name) for name in data["parts"].values()]
    else:
        if not isinstance(object_names, list) or not 1 <= len(object_names) <= 100:
            raise fail("object_names must list 1..100 plates")
        objects = [_get_object(name, doc.Name) for name in object_names]
    plates = []
    for obj in objects:
        if obj is None:
            continue
        if not hasattr(obj, "Shape") or len(obj.Shape.Solids) != 1:
            raise fail(f"'{obj.Name}' is not a single solid plate")
        shape = calculate(_flat, obj.Shape)
        plates.append((obj, shape))
    return plates


def create_milling(cabinet_name: str = None, object_names: list = None, thickness: float = None, sheet_number: int = 1,
                   sheet_length: float = 2800.0, sheet_width: float = 2070.0, tool_diameter: float = 6.0,
                   step_down: float = None, tabs: bool = True, keep_grain: bool = True, post: str = "grbl",
                   spindle_rpm: float = 18000.0, feed_mm_min: float = 3000.0, plunge_mm_min: float = 900.0,
                   doc_name: str = None) -> dict:
    """Lay the plates of one thickness on a raw board and create the CAM job for one board."""
    from freecad_ai_bridge import cam_ops
    from freecad_ai_bridge.cam_support import BridgeError

    doc = _get_doc(doc_name)
    tool = number(tool_diameter, "tool_diameter", 3, 8)
    speeds = {"spindle_speed_rpm": number(spindle_rpm, "spindle_rpm", 1000, 60000),
              "horizontal_feed_mm_min": number(feed_mm_min, "feed_mm_min", 50, 30000),
              "vertical_feed_mm_min": number(plunge_mm_min, "plunge_mm_min", 20, 10000)}
    plates = _plates(doc, cabinet_name, object_names)
    groups = {}
    for obj, shape in plates:
        groups.setdefault(round(shape.BoundBox.ZLength, 1), []).append((obj, shape))
    if thickness is None:
        if len(groups) != 1:
            raise fail(f"the plates have different thicknesses: give thickness, one of {sorted(groups)}")
        thickness = next(iter(groups))
    thickness = number(thickness, "thickness", 1, 100)
    chosen = next((group for value, group in groups.items() if abs(value - thickness) < 0.05), None)
    if chosen is None:
        raise fail(f"no plate is {thickness:g} mm thick: there are {sorted(groups)}")
    pieces = [(obj.Name, round(shape.BoundBox.XLength, 2), round(shape.BoundBox.YLength, 2)) for obj, shape in chosen]
    plan = calculate(wood_math.nest, pieces, sheet_length, sheet_width, min(tool + 2, 10), keep_grain, max(10.0, tool + 4))
    if isinstance(sheet_number, bool) or not isinstance(sheet_number, int) or not 1 <= sheet_number <= plan["sheets"]:
        raise fail(f"sheet_number must be 1..{plan['sheets']}")
    shapes = {obj.Name: (obj, shape) for obj, shape in chosen}
    warnings, models, drills, helices, grooves, bottoms = [], [], {}, {}, {}, []
    edge_holes = below = curved = cutouts = 0
    group = doc.addObject("App::DocumentObjectGroup", "MillingSheet")
    group.Label = f"Milling sheet {sheet_number} ({thickness:g} mm)"
    for place in (p for p in plan["layout"] if p["sheet"] == sheet_number):
        obj, shape = shapes[place["name"]]
        if place["turned"]:
            shape = _moved(shape, FreeCAD.Rotation(Z, 90))
        shape, hidden = _side_up(shape)
        below += hidden
        box = shape.BoundBox
        shape = shape.copy()
        shape.translate(V(place["x"] - box.XMin, place["y"] - box.YMin, -box.ZMax))
        made = feature(doc, "MillPart", f"Mill {obj.Label}", one_solid(shape, obj.Label),
                       {"kind": "mill_part", "source": obj.Name}, shape.Placement)
        group.addObject(made)
        models.append(made.Name)
        shape = made.Shape
        holes = _vertical_holes(shape)
        for index, diameter, low, high, _centre in holes:
            through = low < -thickness + 0.01
            if high < -0.01:
                continue  # opens to the underside, counted with the hidden side
            target = drills if diameter <= DRILL_UP_TO else helices
            key = (round(diameter, 2), round(-thickness - 0.5 if through else low, 2))
            target.setdefault(key, {}).setdefault(made.Name, []).append(f"Face{index}")
        for index, z in _floors(shape, holes):
            grooves.setdefault(round(z, 2), {}).setdefault(made.Name, []).append(f"Face{index}")
        for face in shape.Faces:
            surface = face.Surface
            if surface.__class__.__name__ == "Cylinder" and abs(surface.Axis.z) < 0.01:
                u0, u1 = face.ParameterRange[:2]
                if u1 - u0 < 1.8:
                    curved += 1
                else:
                    edge_holes += 1
        floor = [i for i, f in enumerate(shape.Faces, 1) if isinstance(f.Surface, Part.Plane)
                 and f.normalAt(0, 0).z < -0.999 and abs(f.BoundBox.ZMin + thickness) < 0.01]
        if not floor:
            raise fail(f"'{obj.Name}' has no flat underside", "precondition_failed")
        cutouts += sum(1 for i in floor for w in shape.Faces[i - 1].Wires[1:]
                       if not all(isinstance(e.Curve, Part.Circle) for e in w.Edges))
        bottoms.append({"object": made.Name, "subelements": [f"Face{i}" for i in floor]})
    for source, _shape in plates:
        if source.ViewObject:
            source.ViewObject.Visibility = False
    doc.recompute()

    job = cam_ops.create_job(doc.Name, models, f"Milling sheet {sheet_number}", post, "box", length_mm=float(sheet_length),
                             width_mm=float(sheet_width), height_mm=thickness, origin_mm=[0.0, 0.0, -thickness])
    job_name = job["reference"]["object"]
    default = list(doc.getObject(job_name).Tools.Group)
    step = number(step_down if step_down is not None else min(tool, thickness), "step_down", 0.2, 20)
    mill = cam_ops.create_tool_controller(doc.Name, job_name, "endmill", tool, name=f"End mill {tool:g}", **speeds)
    mill_name = mill["reference"]["object"]
    operations = []

    def operation(kind, base, controller, label, **values):
        entries = base if isinstance(base, list) else [{"object": o, "subelements": s} for o, s in base.items()]
        batches, batch, size = [], [], 0
        for entry in entries:  # one operation takes at most 64 faces
            faces = list(entry["subelements"])
            while faces:
                take, faces = faces[:64 - size], faces[64 - size:]
                batch.append({"object": entry["object"], "subelements": take})
                size += len(take)
                if size == 64:
                    batches.append(batch)
                    batch, size = [], 0
        if batch:
            batches.append(batch)
        made = None
        for number_, part in enumerate(batches, 1):
            made = single(kind, part, controller, label if len(batches) == 1 else f"{label} ({number_})", **values)
        return made

    def single(kind, entries, controller, label, **values):
        try:
            made = cam_ops.create_operation(doc.Name, job_name, kind, entries, controller, label, **values)
        except BridgeError as error:
            warnings.append(f"{label} was not created: {error}")
            return None
        operations.append(made["reference"]["object"])
        return made["reference"]["object"]

    controllers = {}
    for (diameter, depth), base in sorted(drills.items()):
        if diameter not in controllers:
            made = cam_ops.create_tool_controller(doc.Name, job_name, "drill", diameter, name=f"Drill {diameter:g}", **speeds)
            controllers[diameter] = made["reference"]["object"]
        operation("drilling", base, controllers[diameter], f"Drill {diameter:g} to {-depth:g}", start_depth_mm=0.0,
                  final_depth_mm=depth)
    for (diameter, depth), base in sorted(helices.items()):
        operation("helix", base, mill_name, f"Bore {diameter:g}", start_depth_mm=0.0, final_depth_mm=depth,
                  step_down_mm=min(step, 3.0))
    for depth, base in sorted(grooves.items()):
        operation("pocket", base, mill_name, f"Groove {-depth:g} deep", start_depth_mm=0.0, final_depth_mm=depth,
                  step_down_mm=step)
    outline = operation("profile", bottoms, mill_name, "Outlines", side="Outside", start_depth_mm=0.0,
                        final_depth_mm=-thickness - 0.5, step_down_mm=step)
    if outline is None:
        raise fail("the outline toolpath could not be created: " + warnings[-1], "operation_failed")
    if tabs:
        try:
            cam_ops.add_dressup(doc.Name, outline, "tags", width_mm=8.0, height_mm=round(min(3.0, thickness / 3), 2),
                                angle_deg=45.0)
        except BridgeError as error:
            warnings.append(f"No holding tabs were added: {error}")
    for controller in default:  # the job's own default tool is not used
        bit = getattr(controller, "Tool", None)
        doc.removeObject(controller.Name)
        if bit is not None and bit.Name in [o.Name for o in doc.Objects]:
            doc.removeObject(bit.Name)
    doc.recompute()
    if edge_holes:
        warnings.append(f"{edge_holes} hole(s) in board edges cannot be milled from above: drill them with a jig.")
    if below:
        warnings.append(f"{below} feature(s) are on the underside and need a second setup after turning the part.")
    if curved:
        warnings.append("Curved slot grounds are not machined: cut them with the biscuit jointer.")
    if cutouts:
        warnings.append(f"{cutouts} inner cut-out(s) that are not round are not machined: add a pocket operation.")
    return {"name": group.Name, "job": job_name, "sheet": sheet_number, "sheets": plan["sheets"], "thickness": thickness,
            "parts": models, "operations": len(operations),
            "holes": sum(len(s) for table in (drills, helices) for base in table.values() for s in base.values()),
            "drills": sorted(controllers), "warnings": warnings}
