"""Designing for 3D printing: profile, check, orientation, fits, features, splitting, test pieces (toolset "printing")."""

import json
import math

import FreeCAD
import Part

from freecad_ai_bridge import print_math
from freecad_ai_bridge.mech_support import PROPERTY, calculate, fail, feature, number, one_solid, update
from freecad_ai_bridge.part_support import _get_doc, _get_object

V = FreeCAD.Vector
UP = V(0, 0, 1)


def _stored(doc):
    for obj in doc.Objects:
        if PROPERTY in obj.PropertiesList:
            data = json.loads(getattr(obj, PROPERTY) or "{}")
            if data.get("kind") == "print_profile":
                return obj, data
    return None, None


def _profile(doc, name=None):
    _obj, data = _stored(doc)
    if name:
        return calculate(print_math.profile, name)
    return data["values"] if data else print_math.profile()


def set_profile(profile: str = "fdm_pla", build: list = None, nozzle: float = None, layer: float = None,
                max_overhang: float = None, press: float = None, slide: float = None, loose: float = None,
                hole_allowance: float = None, shrink_percent: float = None, doc_name: str = None) -> dict:
    """Store the printer and material values in the document; the other print tools use them."""
    doc = _get_doc(doc_name)
    values = calculate(print_math.profile, profile, {"build": build, "nozzle": nozzle, "layer": layer,
                       "max_overhang": max_overhang, "press": press, "slide": slide, "loose": loose,
                       "hole_allowance": hole_allowance, "shrink_percent": shrink_percent})
    obj, _data = _stored(doc)
    if obj is None:
        obj = doc.addObject("App::FeaturePython", "PrintProfile")
        obj.addProperty("App::PropertyString", PROPERTY, "MCP")
        obj.setEditorMode(PROPERTY, 1)
    obj.Label = f"Print profile {values['name']}"
    setattr(obj, PROPERTY, json.dumps({"kind": "print_profile", "values": values}))
    doc.recompute()
    return {"name": obj.Name, "values": values, "warnings": []}


def _shape(doc, obj_name):
    obj = _get_object(obj_name, doc.Name)
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull() or len(shape.Solids) != 1:
        raise fail(f"'{obj_name}' needs exactly one solid", "precondition_failed", doc)
    return obj, shape


def _triangles(shape):
    points, faces = shape.tessellate(0.15)
    result = []
    for i, j, k in faces:
        a, b, c = points[i], points[j], points[k]
        cross = (b - a).cross(c - a)
        if cross.Length > 1e-9:
            result.append((a, b, c, cross.Length / 2, cross * (1 / cross.Length)))
    return points, result


def _rate(points, triangles, up, layer, max_overhang):
    """Support area, contact area, height and support volume with `up` as print direction."""
    heights = [p.dot(up) for p in points]
    low, high = min(heights), max(heights)
    limit = -math.sin(math.radians(max_overhang)) - 1e-3
    support = contact = volume = 0.0
    for a, b, c, area, normal in triangles:
        z = normal.dot(up)
        if z >= limit:
            continue
        top = max(a.dot(up), b.dot(up), c.dot(up))
        if top - low <= layer + 1e-6:
            if z < -0.999:
                contact += area
            continue
        support += area
        volume += area * abs(z) * ((a.dot(up) + b.dot(up) + c.dot(up)) / 3 - low)
    return {"support_area": support, "contact_area": contact, "height": high - low, "support_volume": volume}


def _walls(shape, limit_faces=600):
    """Smallest wall thickness found by shooting from the faces into the material."""
    smallest, where = None, None
    reach = shape.BoundBox.DiagonalLength + 1
    solid = shape.Solids[0]
    for index, face in enumerate(shape.Faces[:limit_faces], 1):
        u0, u1, v0, v1 = face.ParameterRange
        for fu in (0.31, 0.69):
            for fv in (0.31, 0.69):
                u, v = u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv
                point = face.valueAt(u, v)
                if not face.isInside(point, 1e-6, True):
                    continue
                inward = face.normalAt(u, v) * -1
                line = Part.makeLine(point + inward * 1e-3, point + inward * reach)
                pieces = [e for e in solid.common(line).Edges
                          if min((vertex.Point - point).Length for vertex in e.Vertexes) < 5e-3]
                if pieces:
                    thickness = pieces[0].Length + 1e-3
                    if smallest is None or thickness < smallest:
                        smallest, where = thickness, (f"Face{index}", [round(c, 2) for c in point])
    return smallest, where


def _cylinders(shape):
    for index, face in enumerate(shape.Faces, 1):
        surface = face.Surface
        if not isinstance(surface, Part.Cylinder):
            continue
        u0, u1, v0, v1 = face.ParameterRange
        point = face.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        axis = surface.Axis
        foot = surface.Center + axis * (point - surface.Center).dot(axis)
        yield f"Face{index}", face, surface, (point - foot).dot(face.normalAt((u0 + u1) / 2, (v0 + v1) / 2)) < 0


def check(obj_name: str, profile: str = None, doc_name: str = None) -> dict:
    """Overhangs, bridges, thin walls, small holes, build volume and bed contact of the part as it lies (+Z up)."""
    doc = _get_doc(doc_name)
    _obj, shape = _shape(doc, obj_name)
    values = _profile(doc, profile)
    points, triangles = _triangles(shape)
    rating = _rate(points, triangles, UP, values["layer"], values["max_overhang"])
    box = shape.BoundBox
    size = [box.XLength, box.YLength, box.ZLength]
    build = values["build"]
    fits = size[2] <= build[2] + 1e-6 and any(a <= build[0] + 1e-6 and b <= build[1] + 1e-6
                                              for a, b in (size[:2], size[1::-1]))
    problems = []
    if not fits:
        problems.append(f"The part ({size[0]:.0f} x {size[1]:.0f} x {size[2]:.0f} mm) does not fit the build volume "
                        f"{build[0]:g} x {build[1]:g} x {build[2]:g}: turn or split it (print_split).")
    if rating["support_area"] > 20:
        problems.append(f"{rating['support_area']:.0f} mm^2 hang more than {values['max_overhang']:g} deg from vertical and "
                        "need support (print_orient compares positions).")
    bridges = []
    for index, face in enumerate(shape.Faces, 1):
        if isinstance(face.Surface, Part.Plane) and face.normalAt(0, 0).z < -0.999 and face.BoundBox.ZMin > box.ZMin + values["layer"]:
            span = min(face.BoundBox.XLength, face.BoundBox.YLength)
            if span > values["max_bridge"]:
                bridges.append({"face": f"Face{index}", "span": round(span, 1)})
    if bridges:
        problems.append(f"{len(bridges)} flat ceiling(s) span more than {values['max_bridge']:g} mm.")
    wall, where = _walls(shape)
    if wall is not None and wall < values["min_wall"] - 1e-3:
        problems.append(f"Walls down to {wall:.2f} mm at {where[0]}: below two nozzle lines ({values['min_wall']:g} mm).")
    small = [{"face": name, "diameter": round(2 * s.Radius, 2)} for name, _f, s, hole in _cylinders(shape)
             if hole and 2 * s.Radius < 5 * values["nozzle"]]
    if small:
        problems.append(f"{len(small)} hole(s) smaller than {5 * values['nozzle']:g} mm may close up.")
    if rating["contact_area"] < 0.05 * max(1.0, size[0] * size[1]):
        problems.append("Very little area touches the bed: use a brim or another position.")
    return {"ok": not problems, "problems": problems, "size": [round(v, 2) for v in size],
            "support_area": round(rating["support_area"], 1), "contact_area": round(rating["contact_area"], 1),
            "smallest_wall": None if wall is None else round(wall, 3), "bridges": bridges, "small_holes": small,
            "volume_cm3": round(shape.Volume / 1000, 2), "profile": values["name"], "warnings": []}


def orient(obj_name: str, load_direction: list = None, apply: bool = False, profile: str = None,
           doc_name: str = None) -> dict:
    """Compare print positions (axes and large flat faces down) and optionally turn the part into the best one."""
    doc = _get_doc(doc_name)
    obj, shape = _shape(doc, obj_name)
    values = _profile(doc, profile)
    points, triangles = _triangles(shape)
    load = None
    if load_direction:
        load = V(*load_direction)
        if load.Length < 1e-9:
            raise fail("load_direction must not be zero")
        load.normalize()
    ups = [V(*d) for d in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))]
    for face in sorted((f for f in shape.Faces if isinstance(f.Surface, Part.Plane)), key=lambda f: -f.Area)[:8]:
        down = face.normalAt(0, 0) * -1
        if all((down - u).Length > 0.02 for u in ups):
            ups.append(down)
    rated = []
    for up in ups:
        r = _rate(points, triangles, up, values["layer"], values["max_overhang"])
        across = abs(load.dot(up)) if load is not None else 0.0
        score = r["support_volume"] / 1000 + r["support_area"] / 100 + r["height"] / 20 - math.sqrt(r["contact_area"]) / 10
        score += 40 * across
        rated.append((score, up, r, across))
    rated.sort(key=lambda item: item[0])
    choices = [{"up": [round(c, 3) for c in up], "support_area": round(r["support_area"], 1), "height": round(r["height"], 1),
                "contact_area": round(r["contact_area"], 1), "load_across_layers": round(across, 2), "score": round(score, 2)}
               for score, up, r, across in rated[:5]]
    warnings = []
    if apply:
        if obj.getPropertyByName("ExpressionEngine") and any("Placement" in e[0] for e in obj.ExpressionEngine):
            raise fail("the placement is bound to an expression", "precondition_failed")
        turn = FreeCAD.Placement(V(), FreeCAD.Rotation(rated[0][1], UP))
        obj.Placement = turn.multiply(obj.Placement)
        doc.recompute()
        box = obj.Shape.BoundBox
        obj.Placement.Base = obj.Placement.Base - V(0, 0, box.ZMin)
        doc.recompute()
    return {"name": obj.Name, "choices": choices, "applied": bool(apply), "warnings": warnings}


def _derived(doc, source, shape, label, data):
    place = FreeCAD.Placement()
    return feature(doc, "Print", label, one_solid(shape, label), data, place)


def fit(obj_name: str, fit: str = "slide", faces: list = None, profile: str = None, doc_name: str = None) -> dict:
    """A copy of the part with holes widened and pins slimmed by the clearance of the profile."""
    doc = _get_doc(doc_name)
    obj, shape = _shape(doc, obj_name)
    values = _profile(doc, profile)
    if fit not in ("press", "slide", "loose"):
        raise fail("fit must be press, slide or loose")
    clearance = values[fit]
    chosen = [(name, face, surface, hole) for name, face, surface, hole in _cylinders(shape) if not faces or name in faces]
    if faces and len(chosen) != len(set(faces)):
        raise fail("every entry of faces must be a cylindrical face like 'Face3'")
    if not chosen:
        raise fail("there is no cylindrical face", "precondition_failed", doc)
    result, changed = shape.copy(), []
    for name, face, surface, hole in chosen:
        axis = surface.Axis
        u0, u1, v0, v1 = face.ParameterRange
        start = surface.Center + axis * v0
        length = v1 - v0
        radius = surface.Radius
        if hole:
            target = radius + clearance / 2 + values["hole_allowance"] / 2
            result = result.cut(Part.makeCylinder(target, length, start, axis))
        else:
            target = radius - clearance / 2
            ring = Part.makeCylinder(radius + 0.01, length, start, axis).cut(Part.makeCylinder(target, length, start, axis))
            result = result.cut(ring)
        changed.append({"face": name, "type": "hole" if hole else "pin", "diameter_before": round(2 * radius, 3),
                        "diameter_after": round(2 * target, 3)})
    new = _derived(doc, obj, result.removeSplitter(), f"{obj.Label} {fit} fit", {"kind": "print_part", "source": obj.Name})
    if obj.ViewObject:
        obj.ViewObject.Visibility = False
    doc.recompute()
    return {"name": new.Name, "changed": changed, "clearance": clearance, "warnings": []}


def _frame(position, direction):
    if not position or len(position) != 3:
        raise fail("position is a point [x, y, z]")
    axis = V(*(direction or [0, 0, -1]))
    if axis.Length < 1e-9:
        raise fail("direction must not be zero")
    axis.normalize()
    return V(*position), axis


def add_feature(obj_name: str, kind: str = None, position: list = None, direction: list = None, size: str = None,
                length: float = None, width: float = None, thickness: float = None, hook: float = None,
                diameter: float = None, along: list = None, profile: str = None, doc_name: str = None) -> dict:
    """A printing feature as a copy of the part: insert hole, nut pocket, snap hook, film hinge, bed chamfer or membrane."""
    doc = _get_doc(doc_name)
    obj, shape = _shape(doc, obj_name)
    values = _profile(doc, profile)
    warnings, info = [], {}
    if kind == "bed_chamfer":
        c = number(thickness if thickness is not None else 2 * values["layer"], "thickness", 0.05, 3)
        low = shape.BoundBox.ZMin
        edges = [e for e in shape.Edges if e.BoundBox.ZMax - low < 1e-6]
        result = shape.makeChamfer(c, edges)
        info = {"chamfer": c, "edges": len(edges)}
    else:
        point, axis = _frame(position, direction)
        if kind in ("heat_insert", "nut_pocket"):
            table = print_math.INSERTS if kind == "heat_insert" else print_math.NUTS
            if size not in table:
                raise fail(f"size must be one of {', '.join(table)}")
        if kind == "heat_insert":
            hole, depth = print_math.INSERTS[size]
            tool = Part.makeCylinder(hole / 2, depth + 1, point - axis * 0, axis)
            lead = Part.makeCone(hole / 2 + 0.6, hole / 2, 0.6, point, axis)
            result = shape.cut(tool.fuse(lead))
            info = {"hole": hole, "depth": depth + 1}
        elif kind == "nut_pocket":
            flats, height, through = print_math.NUTS[size]
            flats += 2 * values["slide"]
            side = axis.cross(UP if abs(axis.z) < 0.9 else V(1, 0, 0))
            side.normalize()
            other = axis.cross(side)
            corner = flats / math.sqrt(3)
            corners = [point + side * (corner * math.cos(math.radians(60 * k))) + other * (corner * math.sin(math.radians(60 * k)))
                       for k in range(7)]
            pocket = Part.Face(Part.makePolygon(corners)).extrude(axis * (height + values["layer"]))
            depth = number(length if length is not None else 3 * height, "length", 1, 500)
            result = shape.cut(pocket.fuse(Part.makeCylinder((through + values["hole_allowance"]) / 2, depth, point, axis)))
            info = {"across_flats": round(flats, 2), "depth": round(height + values["layer"], 2)}
        elif kind == "snap_hook":
            # direction is where the hook points; along is the side the barb faces
            reach = number(length if length is not None else 15, "length", 3, 200)
            wide = number(width if width is not None else 6, "width", 1, 100)
            thick = number(thickness if thickness is not None else 1.6, "thickness", 0.4, 20)
            barb = number(hook if hook is not None else 0.8, "hook", 0.1, 10)
            side = V(*(along or [1, 0, 0]))
            side = side - axis * side.dot(axis)
            if side.Length < 1e-6:
                raise fail("along must not be parallel to direction")
            side.normalize()
            across = axis.cross(side)
            base = point - across * (wide / 2) - axis * 0.2
            outline = [base, base + side * thick, base + side * thick + axis * (reach - 2 * barb + 0.2),
                       base + side * (thick + barb) + axis * (reach - 2 * barb + 0.2), base + side * thick + axis * (reach + 0.2),
                       base + axis * (reach + 0.2)]
            body = Part.Face(Part.makePolygon(outline + outline[:1])).extrude(across * wide)
            result = shape.fuse(body)
            strain = print_math.snap_strain(reach - 2 * barb, thick, barb)
            info = {"strain": round(strain, 4), "allowed": values["strain"]}
            if strain > values["strain"]:
                warnings.append(f"The hook would be strained {strain:.1%} ({values['name']} takes {values['strain']:.1%}): "
                                "make it longer or thinner.")
        elif kind == "film_hinge":
            run = V(*(along or [0, 1, 0]))
            run = run - axis * run.dot(axis)
            if run.Length < 1e-6:
                raise fail("along must not be parallel to direction")
            run.normalize()
            across = axis.cross(run)
            web = number(thickness if thickness is not None else max(2 * values["layer"], 0.4), "thickness", 0.1, 3)
            wide = number(width if width is not None else 1.6, "width", 0.4, 20)
            line = Part.makeLine(point + axis * 1e-3, point + axis * (shape.BoundBox.DiagonalLength + 1))
            inside = [e for e in shape.Solids[0].common(line).Edges]
            if not inside:
                raise fail("position must lie on the face, direction pointing into the material")
            full = inside[0].Length
            if full <= web:
                raise fail("the plate is already thinner than the hinge")
            span = number(length if length is not None else shape.BoundBox.DiagonalLength, "length", 1, 5000)
            corner = point - run * (span / 2) - across * (wide / 2) - axis * 0.1
            outline = [corner, corner + across * wide, corner + across * wide + axis * (full - web + 0.1),
                       corner + axis * (full - web + 0.1)]
            groove = Part.Face(Part.makePolygon(outline + outline[:1])).extrude(run * span)
            result = shape.cut(groove)
            info = {"web": web, "plate": round(full, 2)}
        elif kind == "bridge_membrane":
            across = number(diameter, "diameter", 0.5, 200)
            thick = number(thickness if thickness is not None else values["layer"], "thickness", 0.05, 2)
            result = shape.fuse(Part.makeCylinder(across / 2 + 0.05, thick, point, axis))
            info = {"thickness": thick, "note": "Pierce it after printing."}
        else:
            raise fail("kind must be heat_insert, nut_pocket, snap_hook, film_hinge, bed_chamfer or bridge_membrane")
    new = _derived(doc, obj, result.removeSplitter(), f"{obj.Label} {kind.replace('_', ' ')}",
                   {"kind": "print_part", "source": obj.Name})
    if obj.ViewObject:
        obj.ViewObject.Visibility = False
    doc.recompute()
    return dict(info, name=new.Name, kind=kind, warnings=warnings)


def _dovetail(halves, k, cut_at, low, high, width, slide_axis, values):
    """Tongue on the second half, socket through the first: pushed together along the slide axis."""
    others = [i for i in range(3) if i != k]
    if slide_axis is not None:
        if slide_axis not in ("x", "y", "z") or "xyz".index(slide_axis) == k:
            raise fail("slide_axis is one of the two axes in the cut plane")
        along = "xyz".index(slide_axis)
    else:  # a vertical tongue prints without support; in a flat cut take the shorter way
        along = 2 if 2 in others else min(others, key=lambda i: high[i] - low[i])
    wide = next(i for i in others if i != along)
    extent = high[wide] - low[wide]
    width = number(width if width is not None else min(max(extent / 3, 5.0), 30.0), "key_width", 3, 100)
    angle = math.tan(math.radians(15))
    depth = min(0.6 * width, cut_at - low[k] - 2 * values["min_wall"], high[k] - cut_at - 1)
    if depth < 2:
        raise fail("the part is too thin at this cut for a dovetail: use dowels", "precondition_failed")
    tip = width + 2 * depth * angle
    if tip + values["slide"] + 2 * values["min_wall"] > extent:
        raise fail(f"the dovetail needs {tip + 2 * values['min_wall']:.1f} mm, the cut is only {extent:.1f} mm wide",
                   "precondition_failed")
    middle = (low[wide] + high[wide]) / 2

    def prism(gap):
        def point(w, n):
            p = [0.0, 0.0, 0.0]
            p[wide], p[k], p[along] = middle + w, n, low[along] - 1
            return V(*p)
        neck, end = width / 2 + gap, width / 2 + depth * angle + gap
        corners = [point(-neck, cut_at), point(neck, cut_at), point(end, cut_at - depth - gap),
                   point(-end, cut_at - depth - gap)]
        face = Part.Face(Part.makePolygon(corners + corners[:1]))
        step = [0.0, 0.0, 0.0]
        step[along] = high[along] - low[along] + 2
        return face.extrude(V(*step))

    tongue = halves[0].common(prism(0.0))
    first = halves[0].cut(prism(values["slide"] / 2))
    second = halves[1].fuse(tongue).removeSplitter()
    if len(first.Solids) != 1 or len(second.Solids) != 1:
        raise fail("the dovetail would split a half into pieces: choose another plane or use dowels", "precondition_failed")
    return [first.Solids[0], second.Solids[0]], {"width": round(width, 2), "depth": round(depth, 2), "slide_axis": "xyz"[along]}


def split(obj_name: str, axis: str = "z", at: float = None, dowels: int = 2, dowel_diameter: float = 5.0,
          profile: str = None, doc_name: str = None, connector: str = "dowel", key_width: float = None,
          slide_axis: str = None) -> dict:
    """Cut a part into two at a plane and join the halves with dowel pins or a sliding dovetail."""
    doc = _get_doc(doc_name)
    obj, shape = _shape(doc, obj_name)
    values = _profile(doc, profile)
    if axis not in ("x", "y", "z"):
        raise fail("axis is x, y or z")
    k = "xyz".index(axis)
    box = shape.BoundBox
    low, high = [box.XMin, box.YMin, box.ZMin], [box.XMax, box.YMax, box.ZMax]
    cut_at = number(at if at is not None else (low[k] + high[k]) / 2, "at", low[k] + 0.5, high[k] - 0.5)
    if not isinstance(dowels, int) or not 0 <= dowels <= 12:
        raise fail("dowels must be 0..12")
    diameter = number(dowel_diameter, "dowel_diameter", 2, 30)
    size = [high[i] - low[i] + 2 for i in range(3)]
    halves = []
    for side in (0, 1):
        origin = [low[i] - 1 for i in range(3)]
        extent = list(size)
        if side == 0:
            extent[k] = cut_at - origin[k]
        else:
            origin[k] = cut_at
            extent[k] = high[k] + 1 - cut_at
        halves.append(shape.common(Part.makeBox(*extent, V(*origin))))
        if len(halves[-1].Solids) != 1:
            raise fail("the cut would leave more than two pieces: choose another plane", "precondition_failed")
    if connector not in ("dowel", "dovetail"):
        raise fail("connector is dowel or dovetail")
    normal = V(*[1 if i == k else 0 for i in range(3)])
    key = None
    if connector == "dovetail":
        dowels = 0
        halves, key = _dovetail(halves, k, cut_at, low, high, key_width, slide_axis, values)
    section = [f for f in halves[0].Faces if isinstance(f.Surface, Part.Plane)
               and abs([f.CenterOfMass.x, f.CenterOfMass.y, f.CenterOfMass.z][k] - cut_at) < 1e-6
               and f.normalAt(0, 0).dot(normal) > 0.999]
    depth = min(1.5 * diameter, (cut_at - low[k]) - 1, (high[k] - cut_at) - 1)
    places = []
    if dowels and section:
        face = max(section, key=lambda f: f.Area)
        fb = face.BoundBox
        others = [i for i in range(3) if i != k]
        lo, hi = [fb.XMin, fb.YMin, fb.ZMin], [fb.XMax, fb.YMax, fb.ZMax]
        candidates = []
        margin = diameter / 2 + 2 * values["min_wall"]
        for a in range(13):
            for b in range(13):
                p = [cut_at, cut_at, cut_at]
                p[others[0]] = lo[others[0]] + (hi[others[0]] - lo[others[0]]) * a / 12
                p[others[1]] = lo[others[1]] + (hi[others[1]] - lo[others[1]]) * b / 12
                point = V(*p)
                if face.isInside(point, 1e-6, True) and face.OuterWire.distToShape(Part.Vertex(point))[0] >= margin \
                        and all(w.distToShape(Part.Vertex(point))[0] >= margin for w in face.Wires):
                    candidates.append(point)
        if candidates and depth >= 2:
            centre = face.CenterOfMass
            places = [max(candidates, key=lambda p: (p - centre).Length)]
            while len(places) < min(dowels, len(candidates)):
                best = max(candidates, key=lambda p: min((p - q).Length for q in places))
                if min((best - q).Length for q in places) < 2 * diameter:
                    break
                places.append(best)
    warnings = []
    if dowels and len(places) < dowels:
        warnings.append(f"Only {len(places)} dowel(s) fit into the cut face.")
    names, pins = [], []
    for side in (0, 1):
        half = halves[side]
        direction = normal * (-1 if side == 0 else 1)
        for point in places:
            half = half.cut(Part.makeCylinder(diameter / 2 + values["slide"] / 2 + values["hole_allowance"] / 2, depth + 0.5,
                                              point, direction))
        names.append(_derived(doc, obj, half, f"{obj.Label} part {side + 1}", {"kind": "print_part", "source": obj.Name}).Name)
    for number_, point in enumerate(places, 1):
        pin = Part.makeCylinder(diameter / 2 - values["press"] / 2, 2 * depth, point - normal * depth, normal)
        pins.append(_derived(doc, obj, pin, f"{obj.Label} dowel {number_}", {"kind": "print_part", "source": obj.Name}).Name)
    if obj.ViewObject:
        obj.ViewObject.Visibility = False
    doc.recompute()
    return {"name": names[0], "parts": names, "dowels": pins, "depth": key["depth"] if key else round(depth, 2),
            "at": round(cut_at, 3), "dovetail": key, "warnings": warnings}


def calibration(kind: str = "clearance", position: list = None, doc_name: str = None) -> dict:
    """A small test print: clearance (pin and holes), holes (diameters) or overhang (angles)."""
    doc = _get_doc(doc_name)
    values = _profile(doc)
    base = FreeCAD.Placement(V(*(position or [0, 0, 0])), FreeCAD.Rotation())
    parts, legend = [], []
    if kind == "clearance":
        plate = Part.makeBox(98, 16, 6)
        for index, gap in enumerate((0.0, 0.1, 0.2, 0.3, 0.4, 0.5)):
            d = 8 + gap
            plate = plate.cut(Part.makeCylinder(d / 2, 8, V(9 + 16 * index, 8, -1)))
            legend.append({"hole": index + 1, "diameter": round(d, 2), "clearance_per_side": round(gap / 2, 3)})
        pin = Part.makeCylinder(6, 2, V(-14, 8, 0)).fuse(Part.makeCylinder(4, 14, V(-14, 8, 0)))
        parts = [("Clearance plate", plate), ("Test pin 8 mm", pin.removeSplitter())]
    elif kind == "holes":
        diameters = (2, 3, 4, 5, 6, 8, 10)
        plate = Part.makeBox(16 * len(diameters), 16, 5)
        for index, d in enumerate(diameters):
            plate = plate.cut(Part.makeCylinder(d / 2, 7, V(8 + 16 * index, 8, -1)))
            legend.append({"hole": index + 1, "diameter": d})
        parts = [("Hole plate", plate)]
    elif kind == "overhang":
        angles = (30, 40, 45, 50, 60, 70)
        body = Part.makeBox(4, 10 * len(angles), 22)
        for index, angle in enumerate(angles):
            run = min(18.0, 18 * math.tan(math.radians(angle)) / math.tan(math.radians(70)) + 4)
            rise = run / math.tan(math.radians(angle))
            low = max(0.0, 20 - rise)
            y = 10 * index + 1
            points = [V(4, y, low), V(4 + (20 - low) * math.tan(math.radians(angle)), y, 20), V(4, y, 20)]
            body = body.fuse(Part.Face(Part.makePolygon(points + points[:1])).extrude(V(0, 8, 0)))
            legend.append({"tongue": index + 1, "degrees_from_vertical": angle})
        parts = [("Overhang piece", body.removeSplitter())]
    else:
        raise fail("kind must be clearance, holes or overhang")
    names = [feature(doc, "Calibration", label, one_solid(shape, label), {"kind": "print_part"}, base).Name
             for label, shape in parts]
    doc.recompute()
    return {"name": names[0], "parts": names, "legend": legend, "profile": values["name"],
            "next": "Print, measure, then store the values with print_profile.", "warnings": []}
