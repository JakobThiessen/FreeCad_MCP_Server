"""Editable B-splines and point surfaces, surfaces fitted to scan points, and surface quality analysis.

A spline, point surface or fitted surface stores its control data with the object; edit() rebuilds the shape inside the
same object, so features that reference it recompute. Curvature and continuity are sampled, not proven.
"""

import heapq
import itertools
import json
import math

import Part
from FreeCAD import Placement, Rotation, Vector

from freecad_ai_bridge.contracts import BridgeError

FREEFORM_KINDS = ("spline", "points", "fit")
EDITABLE = {"spline": ("points", "set_points", "set_poles", "method", "closed", "start_tangent", "end_tangent", "tolerance"),
            "points": ("points", "set_points", "set_poles", "thickness"),
            "fit": ("sources", "tolerance", "direction", "thickness", "set_poles")}

_MAX_POINTS = 150000
_FIT_STEPS = (4, 6, 8, 12, 16, 24, 32, 40)
_MAX_REPORTED_POLES = 2000
_GAP_MM, _ANGLE_DEG, _CURVATURE = 0.01, 0.1, 1e-3     # limits of G0, G1 and (with 5 % relative) G2


def _vector(label, value):
    if (not isinstance(value, (list, tuple)) or len(value) != 3
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)):
        raise ValueError(f"{label} must be [x, y, z] with finite numbers")
    return Vector(*(float(v) for v in value))


# =============================================================================
# Point grid surfaces and thickening
# =============================================================================


def thicken(shape, thickness):
    """One solid of the given thickness from a surface; negative grows against the surface normal."""
    if isinstance(thickness, bool) or not isinstance(thickness, (int, float)) or not 0.05 <= abs(thickness) <= 1000:
        raise ValueError("thickness must be 0.05..1000 mm, negative to grow against the surface normal")
    try:
        solid = shape.makeOffsetShape(thickness, 1e-3, fill=True)
    except Exception as error:
        raise ValueError(f"The surface cannot be thickened by {thickness:g} mm (too strongly curved?) ({error})") from error
    if len(solid.Solids) != 1 or not solid.isValid() or abs(solid.Solids[0].Volume) < 1e-9:
        raise ValueError(f"The surface cannot be thickened by {thickness:g} mm (too strongly curved?)")
    result = solid.Solids[0]
    if result.Volume < 0:
        result.reverse()
    return result


def grid_surface(points):
    """(surface face, B-spline surface, largest distance of the points) through a grid of points."""
    if (not isinstance(points, list) or not 2 <= len(points) <= 64 or not all(isinstance(row, list) for row in points)
            or not 2 <= len(points[0]) <= 64 or any(len(row) != len(points[0]) for row in points)):
        raise ValueError("points needs 2..64 rows of the same number (2..64) of [x, y, z] points")
    rows = [[_vector("every point", point) for point in row] for row in points]
    grid = rows + [list(column) for column in zip(*rows)]
    if any(a.distanceToPoint(b) < 1e-6 for line in grid for a, b in zip(line, line[1:])):
        raise ValueError("Neighbouring points of the grid must not coincide")
    try:
        surface = Part.BSplineSurface()
        surface.interpolate(rows)
        shape = surface.toShape()
    except Exception as error:
        raise ValueError(f"No smooth surface passes through these points ({error})") from error
    if shape.isNull() or not shape.isValid():
        raise ValueError("No valid surface passes through these points")
    return shape, surface, max(shape.distToShape(Part.Vertex(point))[0] for row in rows for point in row)


# =============================================================================
# Control data
# =============================================================================


def curve_control(curve):
    return {"form": "curve", "degree": curve.Degree, "periodic": bool(curve.isPeriodic()),
            "knots": list(curve.getKnots()), "mults": list(curve.getMultiplicities()),
            "poles": [list(pole) for pole in curve.getPoles()],
            "weights": list(curve.getWeights()) if curve.isRational() else None}


def surface_control(surface):
    return {"form": "surface", "degree": [surface.UDegree, surface.VDegree],
            "periodic": [bool(surface.isUPeriodic()), bool(surface.isVPeriodic())],
            "knots": [list(surface.getUKnots()), list(surface.getVKnots())],
            "mults": [list(surface.getUMultiplicities()), list(surface.getVMultiplicities())],
            "poles": [[list(pole) for pole in row] for row in surface.getPoles()]}


def _from_control(control):
    """The shape of stored control data."""
    try:
        if control["form"] == "curve":
            curve = Part.BSplineCurve()
            arguments = [[Vector(*pole) for pole in control["poles"]], control["mults"], control["knots"],
                         control["periodic"], control["degree"], control["weights"]]
            curve.buildFromPolesMultsKnots(*(arguments if control["weights"] else arguments[:-1]))
            shape = Part.Wire([curve.toShape()])
        else:
            surface = Part.BSplineSurface()
            surface.buildFromPolesMultsKnots([[Vector(*pole) for pole in row] for row in control["poles"]],
                                             control["mults"][0], control["mults"][1], control["knots"][0],
                                             control["knots"][1], control["periodic"][0], control["periodic"][1],
                                             control["degree"][0], control["degree"][1])
            shape = surface.toShape()
    except Exception as error:
        raise ValueError(f"These control points give no B-spline ({error})") from error
    if shape.isNull() or not shape.isValid():
        raise ValueError("These control points give an invalid shape")
    return shape


# =============================================================================
# Surface fitted to scan points
# =============================================================================


def _cloud(doc, sources):
    """(points as N x 3 array, facet normals weighted by area or None, source objects)."""
    import numpy

    if not isinstance(sources, list) or not 1 <= len(sources) <= 16 or any(
            not isinstance(source, dict) or set(source) != {"obj_name"} for source in sources):
        raise ValueError("fit needs 1..16 sources {obj_name} of point clouds or meshes")
    points, normals, objects = [], [], []
    for source in sources:
        obj = doc.getObject(source["obj_name"])
        if obj is None:
            raise BridgeError("object_not_found", f"Object '{source['obj_name']}' does not exist", [{"document": doc.Name}])
        parent = obj.getParentGeoFeatureGroup()
        outer = Placement() if parent is None else parent.getGlobalPlacement()
        if obj.isDerivedFrom("Points::Feature"):
            found = obj.Points.Points
        elif obj.isDerivedFrom("Mesh::Feature"):
            found = [point.Vector for point in obj.Mesh.Points]
            turn = outer.Rotation
            normals += [(*turn.multVec(facet.Normal), facet.Area) for facet in obj.Mesh.Facets]
        else:
            raise ValueError(f"'{obj.Name}' is neither a point cloud nor a mesh")
        points += [tuple(outer.multVec(point)) for point in found]
        objects.append(obj)
        if len(points) > _MAX_POINTS:
            raise ValueError(f"fit takes at most {_MAX_POINTS} points; reduce the scan first")
    array = numpy.array(points, dtype=float).reshape(-1, 3)
    array = array[numpy.isfinite(array).all(axis=1)]
    if len(array) < 16:
        raise ValueError("fit needs at least 16 points")
    return array, numpy.array(normals) if normals else None, objects


def _basis(t, count):
    """Cubic clamped uniform B-spline basis at t in [0, 1]: (first control index, N x 4 values)."""
    import numpy

    segments = count - 3
    knots = numpy.concatenate(([0.0] * 3, numpy.linspace(0, 1, segments + 1), [1.0] * 3))
    span = numpy.clip((t * segments).astype(int), 0, segments - 1) + 3
    values = numpy.zeros((len(t), 4))
    values[:, 0] = 1
    for degree in range(1, 4):
        saved = numpy.zeros(len(t))
        for index in range(degree):
            right = knots[span + index + 1] - t
            left = t - knots[span + 1 - degree + index]
            term = values[:, index] / (right + left)
            values[:, index] = saved + right * term
            saved = left * term
        values[:, degree] = saved
    return span - 3, values


def _smoothing(count):
    """Second divided differences over the Greville abscissae: zero for every straight line of control heights."""
    import numpy

    knots = [0.0] * 3 + [i / (count - 3) for i in range(count - 2)] + [1.0] * 3
    greville = numpy.array([sum(knots[i + 1:i + 4]) / 3 for i in range(count)])
    rows = numpy.zeros((count - 2, count))
    for i in range(count - 2):
        low, high = greville[i + 1] - greville[i], greville[i + 2] - greville[i + 1]
        scale = 2 / (low + high) / (count - 1) ** 2
        rows[i, i:i + 3] = scale / low, -scale / low - scale / high, scale / high
    return greville, rows


def _heights(coefficients, s, t):
    import numpy

    first_u, values_u = _basis(s, coefficients.shape[0])
    first_v, values_v = _basis(t, coefficients.shape[1])
    result = numpy.zeros(len(s))
    for i in range(4):
        for j in range(4):
            result += values_u[:, i] * values_v[:, j] * coefficients[first_u + i, first_v + j]
    return result


def _solve(s, t, h, nu, nv):
    """Least squares control heights with a light smoothing that also carries them across gaps in the data."""
    import numpy

    size = nu * nv
    normal, right = numpy.zeros(size * size), numpy.zeros(size)
    offsets = (numpy.arange(4)[:, None] * nv + numpy.arange(4)).ravel()
    for start in range(0, len(h), 20000):      # every point touches 16 control heights only
        part = slice(start, start + 20000)
        first_u, values_u = _basis(s[part], nu)
        first_v, values_v = _basis(t[part], nv)
        columns = (first_u * nv + first_v)[:, None] + offsets
        values = (values_u[:, :, None] * values_v[:, None, :]).reshape(len(first_u), 16)
        normal += numpy.bincount((columns[:, :, None] * size + columns[:, None, :]).ravel(),
                                 (values[:, :, None] * values[:, None, :]).ravel(), size * size)
        right += numpy.bincount(columns.ravel(), (values * h[part][:, None]).ravel(), size)
    normal = normal.reshape(size, size)
    weight = 1e-3 * len(h) / size
    for smooth in (numpy.kron(_smoothing(nu)[1], numpy.eye(nv)), numpy.kron(numpy.eye(nu), _smoothing(nv)[1])):
        normal += weight * smooth.T @ smooth
    normal += numpy.eye(size) * 1e-9 * len(h) / size
    return numpy.linalg.solve(normal, right).reshape(nu, nv)


def fit_surface(doc, sources, tolerance=None, direction=None):
    """A height field B-spline surface over a plane, fitted to unordered points. Returns (face, surface, report)."""
    import numpy

    tolerance = 0.1 if tolerance is None else tolerance
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not 1e-4 <= tolerance <= 1000:
        raise ValueError("tolerance must be 0.0001..1000 mm")
    points, normals, objects = _cloud(doc, sources)
    center = points.mean(axis=0)
    local = points - center
    if direction is None:
        axis = numpy.linalg.eigh(local.T @ local)[1][:, 0]     # normal of the best-fit plane
        if (axis[2], axis[1], axis[0]) < (0, 0, 0):
            axis = -axis
        axis[numpy.abs(axis) < 1e-9] = 0.0
    else:
        axis = numpy.array(tuple(_vector("direction", direction)))
        if numpy.linalg.norm(axis) < 1e-9:
            raise ValueError("direction must not be the zero vector")
    axis = axis / numpy.linalg.norm(axis)
    if normals is not None:
        side, area = normals[:, :3] @ axis, normals[:, 3]
        above, below = area[side > 0.05].sum(), area[side < -0.05].sum()
        if min(above, below) > 0.01 * area.sum():
            raise BridgeError("invalid_geometry", "The mesh has faces turned both towards and away from the fit direction "
                              "(undercut, closed body or wrong direction): it is not a height field. Cut out the part to "
                              "fit or give another direction", [{"document": doc.Name}])
    flat = local - numpy.outer(local @ axis, axis)
    main = numpy.linalg.eigh(flat.T @ flat)[1][:, 2]
    main = main - axis * (main @ axis)
    main /= numpy.linalg.norm(main)
    for index in range(3):      # a stable sense, and exactly a document axis where the cloud is aligned with one
        if abs(abs(main[index]) - 1) < 1e-3:
            main = numpy.eye(3)[index] - axis * axis[index]
            main /= numpy.linalg.norm(main)
    if main[numpy.argmax(numpy.abs(main))] < 0:
        main = -main
    second = numpy.cross(axis, main)
    u, v, h = local @ main, local @ second, local @ axis
    low_u, low_v, length_u, length_v = u.min(), v.min(), numpy.ptp(u), numpy.ptp(v)
    if min(length_u, length_v) < 1e-3 or min(length_u, length_v) < 0.01 * max(length_u, length_v):
        raise ValueError("The points lie along a line; a surface needs an area")
    s, t = (u - low_u) / length_u, (v - low_v) / length_v
    coverage = len(set(zip(numpy.minimum((s * 12).astype(int), 11), numpy.minimum((t * 12).astype(int), 11)))) / 144

    def vector(array):
        return Vector(float(array[0]), float(array[1]), float(array[2]))

    best, tried = None, set()
    for step in _FIT_STEPS:
        longest = max(length_u, length_v)
        nu, nv = (max(4, round(step * length / longest)) for length in (length_u, length_v))
        if (nu, nv) in tried or (nu * nv > 4 * len(h) and tried):
            continue
        tried.add((nu, nv))
        coefficients = _solve(s, t, h, nu, nv)
        fitted = _heights(coefficients, s, t)
        slope_u = (_heights(coefficients, numpy.minimum(s + 1e-5, 1), t)
                   - _heights(coefficients, numpy.maximum(s - 1e-5, 0), t)) / (2e-5 * length_u)
        slope_v = (_heights(coefficients, s, numpy.minimum(t + 1e-5, 1))
                   - _heights(coefficients, s, numpy.maximum(t - 1e-5, 0))) / (2e-5 * length_v)
        distance = numpy.abs(h - fitted) / numpy.sqrt(1 + slope_u ** 2 + slope_v ** 2)     # first order, checked below
        best = min(best, float(distance.max())) if best is not None else float(distance.max())
        if distance.max() > 1.5 * tolerance:
            continue
        greville_u, greville_v = _smoothing(nu)[0], _smoothing(nv)[0]
        surface = Part.BSplineSurface()
        surface.buildFromPolesMultsKnots(
            [[vector(center + main * (low_u + length_u * greville_u[i]) + second * (low_v + length_v * greville_v[j])
                     + axis * coefficients[i, j]) for j in range(nv)] for i in range(nu)],
            [4] + [1] * (nu - 4) + [4], [4] + [1] * (nv - 4) + [4],
            [i / (nu - 3) for i in range(nu - 2)], [i / (nv - 3) for i in range(nv - 2)], False, False, 3, 3)
        face = surface.toShape()
        worst = max(face.distToShape(Part.Vertex(vector(points[index])))[0]
                    for index in numpy.argsort(distance)[-100:])
        best = min(best, worst)
        if worst > tolerance:
            continue
        warnings = []
        if coverage < 0.9:
            warnings.append(f"The points cover only {coverage:.0%} of the fitted rectangle; the rest of the surface is "
                            "extrapolated: trim it away with kind 'trim'.")
        span = float(numpy.ptp(h)) + tolerance
        if coefficients.min() < h.min() - 0.25 * span or coefficients.max() > h.max() + 0.25 * span:
            warnings.append("The surface swings beyond the height range of the points where data is missing; check the image.")
        report = {"points": int(len(h)), "max_deviation_mm": float(worst), "mean_deviation_mm": float(distance.mean()),
                  "rms_deviation_mm": float(math.sqrt((distance ** 2).mean())), "tolerance_mm": float(tolerance),
                  "control_points": [nu, nv], "direction": [float(value) for value in axis],
                  "coverage": round(coverage, 3), "warnings": warnings}
        if not face.isValid():
            raise ValueError("The fitted surface is invalid")
        return face, surface, report, objects
    raise BridgeError("invalid_geometry", f"No height field surface stays within {tolerance:g} mm of the points (best "
                      f"{best:.3g} mm). Raise tolerance above the scan noise, give the direction, remove outliers, or cut the "
                      "cloud into pieces without undercuts, double layers or steps", [{"document": doc.Name}])


# =============================================================================
# Editing in place
# =============================================================================


def _changed_entries(label, entries, table, convert):
    """Apply [{index, point}] to a list or grid of points."""
    if not isinstance(entries, list) or not 1 <= len(entries) <= 1000:
        raise ValueError(f"{label} needs 1..1000 entries {{index, point}}")
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"index", "point"}:
            raise ValueError(f"Every entry of {label} is {{index, point}}")
        index = entry["index"] if isinstance(entry["index"], list) else [entry["index"]]
        grid = isinstance(table[0][0], list)
        if len(index) != (2 if grid else 1) or any(type(i) is not int or i < 0 for i in index):
            raise ValueError(f"{label}: index is {'[row, column]' if grid else 'a number'}, counted from 0")
        row = table
        for i in index[:-1]:
            if i >= len(row):
                raise ValueError(f"{label}: index {entry['index']} is out of range")
            row = row[i]
        if index[-1] >= len(row):
            raise ValueError(f"{label}: index {entry['index']} is out of range")
        row[index[-1]] = convert(entry["point"])


def _mapped(points, placement):
    """Points (a list or a grid) moved by a placement."""
    if isinstance(points[0][0], list):
        return [_mapped(row, placement) for row in points]
    return [list(placement.multVec(_vector("every point", point))) for point in points]


def _move(obj, data):
    """How the object was moved since its shape was built."""
    made = data["placement"]
    return obj.Placement.multiply(Placement(Vector(*made[:3]), Rotation(*made[3:])).inverse())


def edit(doc, obj, data, changes):
    """Rebuild a spline, point surface or fitted surface inside the same object."""
    from freecad_ai_bridge import freeform_forms, recipes

    kind = data["kind"]
    reference = [{"document": doc.Name, "object": obj.Name}]
    changes = {} if changes is None else changes
    unknown = sorted(set(changes) - set(EDITABLE[kind])) if isinstance(changes, dict) else ["?"]
    if unknown:
        raise BridgeError("invalid_arguments", f"changes of a {kind} may set {', '.join(EDITABLE[kind])}; "
                          f"not {', '.join(unknown)}", reference)
    move = _move(obj, data)
    back = move.inverse()
    arguments, control, edited = dict(data["arguments"]), data["control"], data.get("edited", False)
    warnings, report = [], {}
    by_points = [key for key in ("points", "set_points", "method", "closed", "start_tangent", "end_tangent") if key in changes]
    if "set_poles" in changes and (by_points or (kind != "points" and set(changes) - {"set_poles"}) ):
        raise BridgeError("invalid_arguments", "set_poles edits the current control points; combine it with no other change "
                          "except thickness", reference)
    # changes come in document coordinates, the stored data is in the frame the shape was built in
    for key in ("points", "set_points", "set_poles"):
        if key in changes and not isinstance(changes[key], list):
            raise ValueError(f"{key} must be a list")
    if "points" in changes:
        arguments["points"] = _mapped(changes["points"], back)
    if "set_points" in changes:
        arguments["points"] = json.loads(json.dumps(arguments["points"]))
        _changed_entries("set_points", changes["set_points"], arguments["points"],
                         lambda point: list(back.multVec(_vector("point", point))))
    for key in ("start_tangent", "end_tangent"):
        if key in changes:
            arguments[key] = None if changes[key] is None else list(back.Rotation.multVec(_vector(key, changes[key])))
    arguments.update({key: changes[key] for key in ("method", "closed", "tolerance", "sources", "direction", "thickness")
                      if key in changes})
    if "set_poles" in changes:
        control = json.loads(json.dumps(control))
        _changed_entries("set_poles", changes["set_poles"], control["poles"],
                         lambda point: list(back.multVec(_vector("point", point))))
        edited = True
    keep_control = "set_poles" in changes or (edited and set(changes) <= {"thickness"})
    if keep_control:
        shape = _from_control(control)
    else:
        if edited:
            warnings.append("Earlier set_poles edits were replaced by the rebuilt shape.")
            edited = False
        if kind == "spline":
            shape, curve, miss = freeform_forms.spline_wire(
                arguments["points"], arguments["method"], arguments["closed"], arguments["start_tangent"],
                arguments["end_tangent"], arguments["tolerance"])
            control = curve_control(curve)
            report["max_point_distance_mm"] = miss
        elif kind == "points":
            shape, surface, miss = grid_surface(arguments["points"])
            control = surface_control(surface)
            report["max_point_distance_mm"] = miss
        else:
            shape, surface, report, _objects = fit_surface(doc, arguments["sources"], arguments["tolerance"],
                                                           arguments["direction"])
            warnings += report.pop("warnings")
            control = surface_control(surface)
    if arguments.get("thickness") is not None:
        shape = thicken(shape, arguments["thickness"])
    obj.Shape = shape
    recipes.record(obj, kind, arguments, extra={"control": control, "edited": edited})
    obj.Placement = move.multiply(obj.Placement)
    doc.recompute()
    dependents = [item for item in obj.InListRecursive if hasattr(item, "State")]
    broken = [item.Name for item in dependents if "Invalid" in item.State]
    if broken:
        raise BridgeError("operation_failed", f"With this change {', '.join(broken)} cannot be computed any more", reference)
    if dependents:
        warnings.append("Features referencing it were recomputed; check their selected edges and faces and their volume.")
    stale = [item.Name for item in doc.Objects if obj.Name in getattr(item, "SourceNames", [])]
    if stale:
        warnings.append(f"Fixed copies made from it did not follow: {', '.join(stale)}; delete and create them again.")
    result = {"name": obj.Name, "label": obj.Label, "regenerated": kind, "dependents": [item.Name for item in dependents],
              "stale_copies": stale,
              "bounding_box_mm": [obj.Shape.BoundBox.XLength, obj.Shape.BoundBox.YLength, obj.Shape.BoundBox.ZLength],
              "area": obj.Shape.Area, "length_mm": obj.Shape.Length, "warnings": warnings, **report}
    if obj.Shape.Solids:
        result["volume"] = obj.Shape.Volume
    return result


# =============================================================================
# Analysis
# =============================================================================


def control_points(obj):
    """The control data of a B-spline object in document coordinates (read only)."""
    from freecad_ai_bridge import recipes

    stored = getattr(obj, recipes._PROPERTY, "")
    data = json.loads(stored) if stored else {}
    if data.get("kind") in FREEFORM_KINDS:
        move = _move(obj, data)
        control, result = data["control"], {"kind": data["kind"], "editable": True, "poles_edited": data.get("edited", False)}
        if data["kind"] != "fit":
            result["points"] = _mapped(data["arguments"]["points"], move)
        poles = _mapped(control["poles"], move)
    else:
        shape = obj.Shape
        if len(shape.Faces) == 1 and isinstance(shape.Faces[0].Surface, Part.BSplineSurface):
            control = surface_control(shape.Faces[0].Surface)
        elif not shape.Faces and len(shape.Edges) == 1 and isinstance(shape.Edges[0].Curve, Part.BSplineCurve):
            control = curve_control(shape.Edges[0].Curve)
        else:
            raise BridgeError("unsupported_feature", "Control points exist for a single B-spline edge or face, or a spline or "
                              "point surface made by this server", [{"document": obj.Document.Name, "object": obj.Name}])
        result, poles = {"editable": False}, control["poles"]
    count = len(poles) * len(poles[0]) if control["form"] == "surface" else len(poles)
    result.update(form=control["form"], degree=control["degree"], knots=control["knots"], mults=control["mults"],
                  pole_count=count)
    if count <= _MAX_REPORTED_POLES:
        result["poles"] = poles
    return result


def _oriented(face, u, v):
    """1 if the face normal equals the normal of its surface, else -1."""
    return 1 if face.normalAt(u, v).dot(face.Surface.normal(u, v)) >= 0 else -1


def _principal(face, u, v):
    """Principal curvatures relative to the face normal: positive = concave, negative = convex."""
    sign = _oriented(face, u, v)
    return [sign * face.Surface.curvature(u, v, which) for which in ("Max", "Min")]


def _face_curvature(face, count):
    u_min, u_max, v_min, v_max = face.ParameterRange
    lowest, highest, gauss, tightest, place, samples = math.inf, -math.inf, 0.0, 0.0, None, 0
    for i in range(count + 1):
        for j in range(count + 1):
            u, v = u_min + (u_max - u_min) * i / count, v_min + (v_max - v_min) * j / count
            try:
                if not face.isPartOfDomain(u, v):
                    continue
                first, second = _principal(face, u, v)
            except Exception:       # singular points such as the pole of a sphere
                continue
            if not (math.isfinite(first) and math.isfinite(second)):
                continue
            samples += 1
            lowest, highest = min(lowest, first, second), max(highest, first, second)
            gauss = max(gauss, first * second, key=abs)
            if max(abs(first), abs(second)) > tightest:
                tightest, place = max(abs(first), abs(second)), list(face.valueAt(u, v))
    if not samples:
        return None
    return {"samples": samples, "min_curvature_per_mm": lowest, "max_curvature_per_mm": highest,
            "extreme_gauss_curvature": gauss, "min_radius_mm": 1 / tightest if tightest > 1e-9 else None,
            "min_radius_at": place,
            "min_concave_radius_mm": 1 / highest if highest > 1e-9 else None,
            "min_convex_radius_mm": -1 / lowest if lowest < -1e-9 else None}


def _normal_curvature(surface, u, v, direction, normal):
    """Curvature of the normal section of the surface along a direction in its tangent plane, towards `normal`."""
    du, dv = surface.getDN(u, v, 1, 0), surface.getDN(u, v, 0, 1)
    e, f, g = du.dot(du), du.dot(dv), dv.dot(dv)
    determinant = e * g - f * f
    if determinant <= 1e-18 * max(e, g, 1) ** 2:
        return None
    a = (direction.dot(du) * g - direction.dot(dv) * f) / determinant
    b = (direction.dot(dv) * e - direction.dot(du) * f) / determinant
    length = (du * a + dv * b).Length
    if length < 1e-9:
        return None
    second = surface.getDN(u, v, 2, 0) * (a * a) + surface.getDN(u, v, 1, 1) * (2 * a * b) + surface.getDN(u, v, 0, 2) * (b * b)
    return second.dot(normal) / length ** 2


def _continuity(shape, name):
    edge = shape.Edges[int(name[4:]) - 1]
    faces = [(index, face) for index, face in enumerate(shape.Faces, 1) if any(edge.isSame(other) for other in face.Edges)]
    if len(faces) != 2:
        return {"edge": name, "faces": [f"Face{index}" for index, _face in faces], "continuity": None,
                "note": "needs exactly two faces at the edge (sew separate surfaces with part_sew first)"}
    gap, angle, curvature, relative, compared = 0.0, 0.0, 0.0, 0.0, 0
    for i in range(21):
        parameter = edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * (0.001 + 0.998 * i / 20)
        point, tangent = edge.valueAt(parameter), edge.tangentAt(parameter)
        tangent.normalize()
        found = []
        for _index, face in faces:
            u, v = face.Surface.parameter(point)
            found.append((face, u, v, face.Surface.value(u, v), face.normalAt(u, v)))
        first, second = found
        gap = max(gap, first[3].distanceToPoint(second[3]), point.distanceToPoint(first[3]), point.distanceToPoint(second[3]))
        between = math.degrees(first[4].getAngle(second[4]))
        angle = max(angle, min(between, 180 - between))
        across = tangent.cross(first[4])
        across.normalize()
        values = [_normal_curvature(face.Surface, u, v, across, first[4]) for face, u, v, _value, _normal in found]
        if None not in values:
            compared += 1
            difference = abs(values[0] - values[1])
            curvature = max(curvature, difference)
            relative = max(relative, difference / max(abs(values[0]), abs(values[1]), _CURVATURE))
    if gap > _GAP_MM:
        level = None
    elif angle > _ANGLE_DEG:
        level = "G0"
    elif not compared or (curvature > _CURVATURE and relative > 0.05):
        level = "G1"
    else:
        level = "G2"
    return {"edge": name, "faces": [f"Face{index}" for index, _face in faces], "continuity": level,
            "max_gap_mm": gap, "max_normal_angle_deg": angle,
            "max_curvature_difference_per_mm": curvature if compared else None}


def _names(label, given, prefix, total, most=100):
    if (not isinstance(given, list) or not 1 <= len(given) <= most
            or any(not isinstance(name, str) or not name.startswith(prefix) or not name[len(prefix):].isdigit()
                   or not 1 <= int(name[len(prefix):]) <= total for name in given)):
        raise ValueError(f"{label} needs 1..{most} names {prefix}1..{prefix}{total}")
    return given


def analyse(obj, curvature=False, faces=None, continuity_edges=None, poles=False):
    """The optional parts of part_validate."""
    result = {}
    if poles:
        result["control"] = control_points(obj)
    if not (curvature or faces is not None or continuity_edges is not None):
        return result
    shape = obj.Shape
    if shape.isNull() or not shape.Faces:
        raise ValueError("Curvature and continuity need a shape with faces")
    if curvature or faces is not None:
        names = (_names("faces", faces, "Face", len(shape.Faces)) if faces is not None
                 else [f"Face{index}" for index in range(1, min(len(shape.Faces), 100) + 1)])
        count = 40 if len(names) <= 10 else 12
        rows = []
        for name in names:
            face = shape.Faces[int(name[4:]) - 1]
            found = _face_curvature(face, count)
            rows.append({"face": name, "surface": type(face.Surface).__name__, **(found or {"samples": 0})})
        summary = {"faces": rows, "note": "sampled on a grid per face; positive = concave, negative = convex"}
        for key in ("min_radius_mm", "min_concave_radius_mm", "min_convex_radius_mm"):
            values = [row[key] for row in rows if row.get(key) is not None]
            summary[key] = min(values) if values else None
        if faces is None and len(shape.Faces) > 100:
            summary["truncated"] = f"first 100 of {len(shape.Faces)} faces"
        result["curvature"] = summary
    if continuity_edges is not None:
        result["continuity"] = [_continuity(shape, name)
                                for name in _names("continuity_edges", continuity_edges, "Edge", len(shape.Edges), 50)]
    return result


# =============================================================================
# Zebra stripes and curvature colours for capture_view
# =============================================================================


def _nodes(face, deflection):
    """Tessellation of a face as ([(u, v, singular), ...], triangles).

    The parameters of each node are found by Newton steps from the nearest point of a grid: Surface.parameter() takes
    milliseconds per point on B-splines, and getUVNodes() does not follow the order of tessellate().
    """
    import numpy

    points, triangles = face.tessellate(deflection)
    u_min, u_max, v_min, v_max = face.ParameterRange
    surface = face.Surface
    grid = [(u_min + (u_max - u_min) * i / 24, v_min + (v_max - v_min) * j / 24) for i in range(25) for j in range(25)]
    places = numpy.array([tuple(surface.value(*uv)) for uv in grid])
    nodes = []
    for point in points:
        u, v = grid[int(((places - tuple(point)) ** 2).sum(axis=1).argmin())]
        singular = False
        for _step in range(8):
            off = surface.value(u, v) - point
            if off.Length < 1e-7:
                break
            du, dv = surface.getDN(u, v, 1, 0), surface.getDN(u, v, 0, 1)
            e, f, g = du.dot(du), du.dot(dv), dv.dot(dv)
            determinant = e * g - f * f
            if determinant <= 1e-12 * max(e, g) ** 2:
                break
            u = min(max(u - (off.dot(du) * g - off.dot(dv) * f) / determinant, u_min), u_max)
            v = min(max(v - (off.dot(dv) * e - off.dot(du) * f) / determinant, v_min), v_max)
        du, dv = surface.getDN(u, v, 1, 0), surface.getDN(u, v, 0, 1)
        singular = du.cross(dv).Length <= 1e-6 * max(du.dot(du), dv.dot(dv))
        nodes.append((u, v, singular))
    return nodes, triangles


def _near(corner, first, periods):
    """The same parameters shifted by whole periods next to `first` (triangles across the seam of a closed surface)."""
    return tuple(value if not period else value - period * round((value - start) / period)
                 for value, start, period in zip(corner, first, periods))


def _triangles(shape, size, limit):
    """(face, three corners as (u, v, point)) of a tessellation whose triangle sides are at most about `size`."""
    stack = []
    deflection = max(shape.BoundBox.DiagonalLength / 1000, 1e-3)
    for face in shape.Faces:
        surface = face.Surface
        periods = (surface.UPeriod() if surface.isUPeriodic() else 0, surface.VPeriod() if surface.isVPeriodic() else 0)
        nodes, triangles = _nodes(face, deflection)
        for triangle in triangles:
            corners = [nodes[i] for i in triangle]
            regular = [corner for corner in corners if not corner[2]] or corners
            first = regular[0][:2]
            placed = []
            for u, v, singular in corners:
                uv = _near((u, v), first, periods)
                if singular:     # at a pole one parameter is arbitrary: take the middle of the neighbours
                    others = [_near(corner[:2], first, periods) for corner in regular]
                    mean = tuple(sum(values) / len(others) for values in zip(*others))
                    uv = (mean[0], uv[1]) if face.Surface.getDN(u, v, 1, 0).Length < 1e-6 else (uv[0], mean[1])
                placed.append((*uv, face.valueAt(*uv)))
            stack.append((face, *placed))
    def longest(face, a, b, c):
        sides = ((a[2].distanceToPoint(b[2]), a, b, c), (b[2].distanceToPoint(c[2]), b, c, a),
                 (c[2].distanceToPoint(a[2]), c, a, b))
        length, first, second, third = max(sides, key=lambda item: item[0])
        return -length, next(order), face, first, second, third

    order = itertools.count()
    queue = [longest(*item) for item in stack]
    heapq.heapify(queue)
    while -queue[0][0] > size and len(queue) < limit:
        _length, _order, face, first, second, third = heapq.heappop(queue)
        u, v = (first[0] + second[0]) / 2, (first[1] + second[1]) / 2
        middle = (u, v, face.valueAt(u, v))
        heapq.heappush(queue, longest(face, first, middle, third))
        heapq.heappush(queue, longest(face, middle, second, third))
    return [item[2:] for item in queue]


def _bands(corners):
    """Cut a triangle [(point, value), ...] at whole numbers of its value: (band number, triangle points)."""
    values = [value for _point, value in corners]
    for band in range(math.floor(min(values)), math.floor(max(values)) + 1):
        polygon = corners
        for limit, sense in ((band, 1), (band + 1, -1)):
            clipped = []
            for first, second in zip(polygon, polygon[1:] + polygon[:1]):
                inside, next_inside = (first[1] - limit) * sense >= 0, (second[1] - limit) * sense >= 0
                if inside:
                    clipped.append(first)
                if inside != next_inside:
                    part = (limit - first[1]) / (second[1] - first[1])
                    clipped.append((first[0] + (second[0] - first[0]) * part, limit))
            polygon = clipped
        for index in range(1, len(polygon) - 1):
            points = [polygon[0][0], polygon[index][0], polygon[index + 1][0]]
            if (points[1] - points[0]).cross(points[2] - points[0]).Length > 1e-12:
                yield band, points


def _colour_of(value):
    """-1 blue (convex) .. 0 light grey (flat) .. 1 red (concave)."""
    end = (0.85, 0.1, 0.1) if value > 0 else (0.1, 0.25, 0.85)
    weight = min(abs(value), 1.0)
    return tuple(0.85 + (part - 0.85) * weight for part in end)


def shade(scratch, shapes, shading, rotation, edges):
    """Draw the shapes as coloured triangles in the scratch document of a capture. Returns the legend."""
    import Mesh

    if shading not in ("zebra", "curvature"):
        raise BridgeError("invalid_arguments", "shading is 'zebra' or 'curvature'")
    everything = Part.Compound(shapes)
    if not everything.Faces:
        raise BridgeError("invalid_geometry", "shading needs faces")
    size = everything.BoundBox.DiagonalLength / 100
    forward, up = rotation.multVec(Vector(0, 0, -1)), rotation.multVec(Vector(0, 1, 0))
    known = {}

    def stripe(face, corner, flat):
        """Position of a corner in stripe widths, from the reflection of the viewing ray."""
        key = (face.hashCode(), corner[0], corner[1])
        if key not in known:
            try:
                known[key] = face.normalAt(corner[0], corner[1])
            except Exception:
                known[key] = Vector(flat).normalize()
        normal = known[key]
        mirrored = forward - normal * (2 * forward.dot(normal))
        return math.asin(max(-1.0, min(1.0, mirrored.dot(up)))) / math.radians(7.5) + 1e-7

    cells = []
    for face, first, second, third in _triangles(everything, size, 16000):
        a, b, c = first[2], second[2], third[2]
        flat = (b - a).cross(c - a)
        if flat.Length < 1e-12:
            continue
        u, v = (first[0] + second[0] + third[0]) / 3, (first[1] + second[1] + third[1]) / 3
        try:
            normal = face.normalAt(u, v)
            value = sum(_principal(face, u, v)) / 2 if shading == "curvature" else None
        except Exception:
            normal, value = Vector(flat).normalize(), 0.0
        turned = flat.dot(normal) < 0
        if shading == "zebra":
            corners = [(corner[2], stripe(face, corner, flat)) for corner in (first, second, third)]
            if turned:
                corners = [corners[0], corners[2], corners[1]]
            cells += [(band % 2, points) for band, points in _bands(corners)]
        else:
            cells.append((value, (a, c, b) if turned else (a, b, c)))
    bins = {}
    if shading == "zebra":
        legend = {"shading": "zebra", "stripe_deg": 7.5,
                  "reading": "across an edge: stripes jump = only touching (G0), meet with a kink = G1, run through smoothly = G2"}
        for value, corners in cells:
            bins.setdefault((0.05, 0.05, 0.05) if value else (0.95, 0.95, 0.95), []).extend(corners)
    else:
        sizes = sorted(abs(value) for value, _corners in cells if value is not None and math.isfinite(value))
        scale = max(sizes[int(0.98 * (len(sizes) - 1))] if sizes else 0.0, 1e-6)
        legend = {"shading": "curvature", "full_colour_per_mm": scale, "full_colour_radius_mm": 1 / scale,
                  "reading": "mean curvature: red = concave, blue = convex, grey = flat or saddle"}
        for value, corners in cells:
            step = round(10 * max(-1.0, min(1.0, value / scale))) if math.isfinite(value) else 0
            bins.setdefault(_colour_of(step / 10), []).extend(corners)
    for index, (colour, corners) in enumerate(bins.items()):
        item = scratch.addObject("Mesh::Feature", f"Shade{index}")
        item.Mesh = Mesh.Mesh(corners)
        provider = item.ViewObject
        provider.Visibility = True
        provider.DisplayMode = "Shaded"
        provider.ShapeColor = colour
        provider.Lighting = "Two side"
    if edges:
        item = scratch.addObject("Part::Feature", "ShadeEdges")
        item.Shape = Part.Compound(everything.Edges)
        item.ViewObject.Visibility = True
        item.ViewObject.LineColor = (0.1, 0.6, 0.2) if shading == "zebra" else (0.0, 0.0, 0.0)
        item.ViewObject.LineWidth = 2
        item.ViewObject.PointSize = 1
    return legend
