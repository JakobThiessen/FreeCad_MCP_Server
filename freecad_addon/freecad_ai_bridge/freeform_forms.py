"""Freeform helpers for part_ops: B-splines through 3D points and sweeps that follow a guide curve.

Every guided result is measured against the guide before it is returned; a result that does not follow it is refused.
OCC's own contact modes for an auxiliary spine are not used: they fail or return shapes metres in size.
"""

import math
from bisect import bisect_right

import Part
from FreeCAD import Matrix, Placement, Rotation, Vector

GUIDE_TOLERANCE = 0.05          # mm, how closely a result has to follow its guide
_TABLE = 2000                   # chords per edge of the arc length table (getParameterByLength is far too slow)
_STATIONS = (8, 16, 32, 64, 128)


# =============================================================================
# B-splines
# =============================================================================


def _vector(label, value):
    if (not isinstance(value, (list, tuple)) or len(value) != 3
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value)):
        raise ValueError(f"{label} must be [x, y, z] with finite numbers")
    return Vector(*(float(v) for v in value))


def spline_wire(points, method, closed, start_tangent, end_tangent, tolerance):
    """Return (wire, curve, largest distance of the input points from the curve)."""
    if method not in ("interpolate", "approximate"):
        raise ValueError("method must be 'interpolate' or 'approximate'")
    minimum = 3 if closed or method == "approximate" else 2
    if not isinstance(points, list) or not minimum <= len(points) <= 1000:
        raise ValueError(f"points needs {minimum}..1000 [x, y, z] entries here")
    vectors = [_vector("every point", point) for point in points]
    pairs = list(zip(vectors, vectors[1:])) + ([(vectors[-1], vectors[0])] if closed else [])
    if any(a.distanceToPoint(b) < 1e-6 for a, b in pairs):
        raise ValueError("Neighbouring points must not coincide (closed: do not repeat the first point at the end)")
    tangents = [None if value is None else _vector(label, value)
                for label, value in (("start_tangent", start_tangent), ("end_tangent", end_tangent))]
    if any(t is not None and t.Length < 1e-9 for t in tangents):
        raise ValueError("A tangent must not be the zero vector")
    given = any(t is not None for t in tangents)
    if closed and given:
        raise ValueError("A closed spline is periodic and takes no start_tangent or end_tangent")
    curve = Part.BSplineCurve()
    try:
        if method == "approximate":
            if closed or given:
                raise ValueError("method 'approximate' builds open curves without end tangents")
            tolerance = 0.1 if tolerance is None else tolerance
            curve.approximate(Points=vectors, DegMin=3, DegMax=8, Tolerance=tolerance, Continuity="C2")
        else:
            if tolerance is not None:
                raise ValueError("tolerance is only used with method 'approximate'")
            if given:
                flags = [False] * len(vectors)
                values = [Vector(0, 0, 1)] * len(vectors)
                for index, tangent in zip((0, -1), tangents):
                    if tangent is not None:
                        flags[index], values[index] = True, tangent
                curve.interpolate(Points=vectors, Tangents=values, TangentFlags=flags)
            else:
                curve.interpolate(Points=vectors, PeriodicFlag=bool(closed))
        edge = curve.toShape()
        wire = Part.Wire([edge])
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"No B-spline can be built through these points ({error})") from error
    if wire.isNull() or not wire.isValid() or wire.Length <= 0:
        raise ValueError("No valid B-spline can be built through these points")
    miss = max(edge.distToShape(Part.Vertex(point))[0] for point in vectors)
    allowed = tolerance if method == "approximate" else 1e-5
    if miss > allowed * 1.01:
        raise ValueError(f"The curve misses a point by {miss:.3g} mm (allowed {allowed:g} mm)")
    for tangent, parameter in zip(tangents, (curve.FirstParameter, curve.LastParameter)):
        if tangent is not None and curve.tangent(parameter)[0].getAngle(tangent) > 1e-3:
            raise ValueError("The curve does not take the requested end tangent")
    return wire, curve, miss


# =============================================================================
# Paths by arc length
# =============================================================================


class _Path:
    """A connected wire addressed by the distance from its start."""

    def __init__(self, wire, near=None):
        edges = list(wire.OrderedEdges)
        if not edges:
            raise ValueError("The path has no edges")
        ends = [(edge.valueAt(edge.FirstParameter), edge.valueAt(edge.LastParameter)) for edge in edges]
        parts = []
        for index, edge in enumerate(edges):
            first, last = ends[index]
            if parts:
                reverse = last.distanceToPoint(parts[-1][2]) < first.distanceToPoint(parts[-1][2])
            elif len(edges) > 1:
                reverse = min(first.distanceToPoint(p) for p in ends[1]) < min(last.distanceToPoint(p) for p in ends[1])
            else:
                reverse = False
            parts.append((edge, reverse, first if reverse else last))
        self.parts = [(edge, reverse) for edge, reverse, _ in parts]
        self.length = sum(edge.Length for edge, _ in self.parts)
        if near is not None and self.point(self.length).distanceToPoint(near) < self.point(0).distanceToPoint(near):
            self.parts = [(edge, not reverse) for edge, reverse in reversed(self.parts)]

    def _locate(self, distance):
        distance = min(max(distance, 0.0), self.length)
        lengths = self.__dict__.setdefault("lengths", {})       # Edge.Length integrates on every access
        for index, (edge, reverse) in enumerate(self.parts):
            key = (edge.hashCode(), edge.FirstParameter, edge.LastParameter)
            length = lengths[key] if key in lengths else lengths.setdefault(key, edge.Length)
            if distance <= length or index == len(self.parts) - 1:
                local = min(distance, length)
                local = length - local if reverse else local
                if local <= 0:
                    return edge, reverse, edge.FirstParameter
                if local >= length:
                    return edge, reverse, edge.LastParameter
                return edge, reverse, self._parameter(edge, local)
            distance -= length
        raise ValueError("The path has no edges")

    def _parameter(self, edge, length):
        key = (edge.hashCode(), edge.FirstParameter, edge.LastParameter)
        table = self.__dict__.setdefault("tables", {}).get(key)
        if table is None:
            step = (edge.LastParameter - edge.FirstParameter) / _TABLE
            parameters = [edge.FirstParameter + step * i for i in range(_TABLE + 1)]
            points = [edge.valueAt(value) for value in parameters]
            lengths = [0.0]
            for first, second in zip(points, points[1:]):
                lengths.append(lengths[-1] + first.distanceToPoint(second))
            scale = edge.Length / lengths[-1]
            table = self.tables[key] = ([value * scale for value in lengths], parameters)
        lengths, parameters = table
        k = min(max(bisect_right(lengths, length) - 1, 0), _TABLE - 1)
        part = (length - lengths[k]) / (lengths[k + 1] - lengths[k] or 1.0)
        return parameters[k] + part * (parameters[k + 1] - parameters[k])

    def point(self, distance):
        edge, _, parameter = self._locate(distance)
        return edge.valueAt(parameter)

    def tangent(self, distance):
        edge, reverse, parameter = self._locate(distance)
        tangent = Vector(edge.tangentAt(parameter))
        tangent.normalize()
        step = (edge.LastParameter - edge.FirstParameter) * 1e-6
        low, high = max(parameter - step, edge.FirstParameter), min(parameter + step, edge.LastParameter)
        if tangent.dot(edge.valueAt(high) - edge.valueAt(low)) < 0:
            tangent = -tangent
        return -tangent if reverse else tangent


# =============================================================================
# Guided sweep
# =============================================================================


def _crossing(guide, samples, point, tangent, previous):
    """The point where the guide crosses the plane square to the path, closest to `previous`."""
    def height(distance):
        return (guide.point(distance) - point).dot(tangent)

    values = [(distance, (place - point).dot(tangent)) for distance, place in samples]
    roots = [distance for distance, value in values if abs(value) < 1e-6]
    for (low, first), (high, second) in zip(values, values[1:]):
        if first * second < 0 and abs(first) >= 1e-6 and abs(second) >= 1e-6:
            for _ in range(30):
                middle = (low + high) / 2
                if height(middle) * first > 0:
                    low = middle
                else:
                    high = middle
            roots.append((low + high) / 2)
    if not roots:
        raise ValueError("The guide does not reach along the whole path: at every point of the path it has to cross the "
                         "plane square to the path")
    return min((guide.point(distance) for distance in roots), key=lambda found: found.distanceToPoint(previous))


def _station(path, guide, samples, distance, previous):
    """(point, rotation, distance to the guide, guide point) of the guide frame at this place of the path."""
    point, tangent = path.point(distance), path.tangent(distance)
    target = _crossing(guide, samples, point, tangent, previous)
    normal = target - point
    normal -= tangent * normal.dot(tangent)
    radius = normal.Length
    if radius < 10 * GUIDE_TOLERANCE:
        raise ValueError("The guide touches or crosses the path; keep it clearly beside the path")
    normal.normalize()
    return point, Rotation(normal, tangent.cross(normal), tangent, "ZXY"), radius, target


def _placed(profile, start, station, scale):
    """The profile as it has to sit at a station."""
    point, rotation, _, _ = station
    turn = rotation.multiply(start[1].inverted())
    shape = profile.copy()
    if abs(scale - 1) > 1e-12:
        shape.scale(scale, start[0])
    shape.Placement = Placement(point - turn.multVec(start[0]), turn).multiply(shape.Placement)
    return shape


def _samples_of(shape, count=16):
    return [edge.valueAt(edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * i / count)
            for edge in shape.Edges for i in range(count + 1)]


def _farthest(points, shape):
    """Largest distance of the points from the faces (not the inside) or edges of a shape."""
    target = Part.Compound(shape.Faces or shape.Edges)
    return max(target.distToShape(Part.Vertex(point))[0] for point in points)


def _samples_along(curve):
    return [(curve.length * i / 400, curve.point(curve.length * i / 400)) for i in range(401)]


def _loft_along(at, checks, solid, stations):
    """Loft through stations of the path until all check points are on the result."""
    miss = None
    for count in stations:
        try:
            shape = Part.makeLoft([at(i / count) for i in range(count + 1)], solid, False, False)
        except Exception as error:
            raise ValueError(f"Sweep along the guide failed ({error})") from error
        if shape.isNull() or not shape.isValid():
            raise ValueError("Sweep along the guide produced an invalid shape; the profile must be flat for a solid")
        target, miss = Part.Compound(shape.Faces), 0.0
        for point in checks:
            miss = max(miss, target.distToShape(Part.Vertex(point))[0])
            if miss > GUIDE_TOLERANCE and count != stations[-1]:
                break                                   # refine at once; the last try reports the largest miss
        if miss <= GUIDE_TOLERANCE:
            return shape, count, miss
    raise ValueError(f"The surface stays {miss:.3g} mm away from the guides (allowed {GUIDE_TOLERANCE:g} mm); "
                     "simplify them or split the path")


def _solve(rows, values):
    """Gaussian elimination for the few unknowns of a plane affine map."""
    size = len(rows)
    table = [list(row) + [value] for row, value in zip(rows, values)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda r: abs(table[r][column]))
        if abs(table[pivot][column]) < 1e-9:
            raise ValueError("The guide start points do not fix the profile; spread them around the path")
        table[column], table[pivot] = table[pivot], table[column]
        for row in range(size):
            if row != column:
                factor = table[row][column] / table[column][column]
                table[row] = [a - factor * b for a, b in zip(table[row], table[column])]
    return [table[row][size] / table[row][row] for row in range(size)]


def _plane_map(starts, targets):
    """((a, b, c, d, e, f), kind) with x' = a x + b y + c, y' = d x + e y + f taking starts onto targets."""
    if len(starts) == 3:
        rows = [(x, y, 1) for x, y in starts]
        a, b, c = _solve(rows, [x for x, _ in targets])
        d, e, f = _solve(rows, [y for _, y in targets])
        return (a, b, c, d, e, f), "3_guides"
    (x1, y1), (x2, y2) = starts
    if abs(x1 * y2 - x2 * y1) > 0.05 * math.hypot(x1, y1) * math.hypot(x2, y2):
        a, b = _solve([(x1, y1), (x2, y2)], [targets[0][0], targets[1][0]])
        d, e = _solve([(x1, y1), (x2, y2)], [targets[0][1], targets[1][1]])
        return (a, b, 0.0, d, e, 0.0), "path_and_2_guides"
    # guides in line with the path: the two guide points alone place, turn and scale the profile
    if math.hypot(x2 - x1, y2 - y1) < 10 * GUIDE_TOLERANCE:
        raise ValueError("The two guides start at the same place of the profile")
    turn = complex(targets[1][0] - targets[0][0], targets[1][1] - targets[0][1]) / complex(x2 - x1, y2 - y1)
    shift = complex(*targets[0]) - turn * complex(x1, y1)
    return (turn.real, -turn.imag, shift.real, turn.imag, turn.real, shift.imag), "2_guides"


def _multi_guided(profile, path, guides, solid):
    """Two or three guides: at every station the profile is mapped affinely so that it meets all of them."""
    curves = [_Path(guide, near=path.point(0)) for guide in guides]
    samples = [_samples_along(curve) for curve in curves]
    origin, tangent = path.point(0), path.tangent(0)
    if any(abs((point - origin).dot(tangent)) > 1e-4 for point in _samples_of(profile)):
        raise ValueError("With several guides the profile has to lie in the plane square to the path start")
    starts = [_station(path, curve, known, 0.0, path.point(0))[3] for curve, known in zip(curves, samples)]
    for index, start in enumerate(starts):
        if _farthest([start], profile) > GUIDE_TOLERANCE:
            raise ValueError(f"Guide {index + 1} has to start on the profile; it is {_farthest([start], profile):.3g} mm away")
    first = starts[0] - origin - tangent * (starts[0] - origin).dot(tangent)
    first.normalize()
    cache = {0.0: (starts, first)}

    def station(fraction):
        if fraction not in cache:
            before = max(key for key in cache if key < fraction)
            points, across = cache[before]
            found = [_crossing(curve, known, path.point(path.length * fraction), path.tangent(path.length * fraction),
                               point) for curve, known, point in zip(curves, samples, points)]
            normal = path.tangent(path.length * fraction)
            across = across - normal * across.dot(normal)
            across.normalize()
            cache[fraction] = (found, across)
        return cache[fraction]

    def flat(fraction, points):
        place, across = path.point(path.length * fraction), station(fraction)[1]
        up = path.tangent(path.length * fraction).cross(across)
        return [((p - place).dot(across), (p - place).dot(up)) for p in points]

    base = flat(0.0, starts)
    maps = {}

    def mapping(fraction):
        if fraction not in maps:
            found, kind = _plane_map(base, flat(fraction, station(fraction)[0]))
            a, b, _, d, e, _ = found
            if a * e - b * d < 1e-4:
                raise ValueError("The guides fold the profile up or turn it inside out; keep them apart")
            maps[fraction] = (found, kind)
        return maps[fraction]

    def frame(fraction):
        place, across = path.point(path.length * fraction), station(fraction)[1]
        normal = path.tangent(path.length * fraction)
        up = normal.cross(across)
        return Matrix(across.x, up.x, normal.x, place.x, across.y, up.y, normal.y, place.y,
                      across.z, up.z, normal.z, place.z, 0, 0, 0, 1)

    home = frame(0.0).inverse()

    def at(fraction):
        a, b, c, d, e, f = mapping(fraction)[0]
        matrix = frame(fraction).multiply(Matrix(a, b, 0, c, d, e, 0, f, 0, 0, 1, 0, 0, 0, 0, 1)).multiply(home)
        return profile.transformGeometry(matrix)

    checks = [point for i in range(129) for point in station(i / 128)[0]]
    shape, count, miss = _loft_along(at, checks, solid, _STATIONS)
    return shape, {"guide_check_mm": miss, "sections": count + 1, "follows": mapping(1.0)[1]}


def guided_sweep(profile, spine, guides, solid, mode):
    """Sweep the profile along the spine so that it follows the guides. Returns (shape, measurements).

    orientation (one guide): the profile keeps facing the guide (its size stays). boundary: the guides start on the
    profile and stay on the surface; one guide turns and scales it evenly, two or three deform it affinely.
    """
    if mode not in ("orientation", "boundary"):
        raise ValueError("guide_mode must be 'orientation' or 'boundary'")
    if not 1 <= len(guides) <= 3:
        raise ValueError("A sweep takes 1..3 guides (an affine map of the profile has no more freedom); for more curves "
                         "use part_loft with guide_names")
    if len(guides) > 1 and mode != "boundary":
        raise ValueError("Several guides need guide_mode 'boundary'; one guide already fixes the orientation")
    path = _Path(spine, near=profile.BoundBox.Center)
    if len(guides) > 1:
        return _multi_guided(profile, path, guides, solid)
    guide = guides[0]
    curve = _Path(guide, near=path.point(0))
    samples = _samples_along(curve)
    start = _station(path, curve, samples, 0.0, path.point(0))
    cache = {0.0: start}

    def station(fraction):
        if fraction not in cache:
            before = max(key for key in cache if key < fraction)
            cache[fraction] = _station(path, curve, samples, path.length * fraction, cache[before][3])
        return cache[fraction]

    def at(fraction):
        found = station(fraction)
        scale = found[2] / start[2] if mode == "boundary" else 1.0
        return _placed(profile, start, found, scale)

    if mode == "orientation":
        axis = path.tangent(0)
        turned = profile.copy()
        turned.rotate(path.point(0), axis, 37.0)
        radius = max(((point - path.point(0)).cross(axis)).Length for point in _samples_of(profile))
        if _farthest(_samples_of(turned), profile) <= max(GUIDE_TOLERANCE, 0.02 * radius):   # a spline circle is not exact
            raise ValueError("The profile is round about the path: turning it changes nothing, so the guide would have no "
                             "effect; use guide_mode 'boundary' or no guide")
        expected = [at(i / 8) for i in range(1, 9)]     # first: refuses a guide that does not span the path
        pipe = Part.BRepOffsetAPI.MakePipeShell(spine)
        try:
            pipe.setAuxiliarySpine(guide, False, 0)
            pipe.add(profile)
            pipe.build()
            if solid:
                pipe.makeSolid()
            shape = pipe.shape()
        except Exception as error:
            raise ValueError(f"Sweep with guide failed; the profile must be square to the path start ({error})") from error
        if shape.isNull() or not shape.isValid():
            raise ValueError("Sweep with guide produced an invalid shape")
        miss = max(_farthest(_samples_of(wire), shape) for wire in expected)
        if miss > GUIDE_TOLERANCE:
            raise ValueError(f"The result does not turn with the guide (off by {miss:.3g} mm); simplify path or guide")
        turn = start[1].multiply(station(1.0)[1].inverted())
        return shape, {"guide_check_mm": miss, "turn_between_ends_deg": math.degrees(turn.Angle)}

    if _farthest([start[3]], profile) > GUIDE_TOLERANCE:
        raise ValueError(f"guide_mode 'boundary' needs the guide to start on the profile; it is "
                         f"{_farthest([start[3]], profile):.3g} mm away")
    checks = [station(i / 256)[3] for i in range(257)]
    shape, count, miss = _loft_along(at, checks, solid, _STATIONS)
    scales = [station(i / count)[2] / start[2] for i in range(count + 1)]
    return shape, {"guide_check_mm": miss, "sections": count + 1,
                   "scale_range": [round(min(scales), 4), round(max(scales), 4)]}


def guide_miss(surface, links):
    """Largest distance of the edges named in links [(object, edge names)] from a surface."""
    points = []
    for obj, names in links:
        for name in names:
            edge = obj.Shape.Edges[int(name[4:]) - 1]
            points += [edge.valueAt(edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * i / 40)
                       for i in range(41)]
    return _farthest(points, surface)


def filling_guide_state(obj):
    """For a Surface::Filling with interior guide curves: (distance in mm or None if a reference is lost, followed)."""
    if obj.TypeId != "Surface::Filling" or not obj.UnboundEdges:
        return None
    try:
        miss = guide_miss(obj.Shape, obj.UnboundEdges)
    except Exception:
        return None, False
    return miss, miss <= GUIDE_TOLERANCE


def check_guides(surface, links):
    """Largest distance of the interior guide edges from a surface; refuse if one is not followed."""
    miss = guide_miss(surface, links)
    if miss > GUIDE_TOLERANCE:
        raise ValueError(f"The surface does not follow the guides (off by {miss:.3g} mm, allowed {GUIDE_TOLERANCE:g}); "
                         "a guide has to run inside the boundary and must not contradict it")
    return miss
