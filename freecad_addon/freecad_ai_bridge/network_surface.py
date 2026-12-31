"""Curve-network (Gordon) surface: sections in one direction, guide curves in the other.

OCC offers no such surface in FreeCAD. It is built here from the poles of three tensor-product B-splines on one common
basis: loft of the sections + loft of the guides - surface through the crossing points. Every curve is first given the
same parameters at the crossings (monotone mapping of its arc length) and interpolated on the common basis. The result
is measured against every input curve and refused if one of them is not on it.
"""

import numpy as np
import Part
from FreeCAD import Vector

from freecad_ai_bridge.freeform_forms import GUIDE_TOLERANCE, _Path

MEET_TOLERANCE = 0.01           # mm, how closely a guide has to cross a section
_SPANS = (32, 64, 128)          # spans of the common basis per direction, coarse to fine
_SEARCH = 400


def network_loft(sections, guides, solid):
    """Return (shape, measurements) for section wires and guide wires (both lists in any sensible order)."""
    for label, wires in (("section", sections), ("guide", guides)):
        for index, wire in enumerate(wires):
            _require_smooth(wire, f"{label} {index + 1}")
    closed = [wire.isClosed() for wire in sections]
    if any(closed) != all(closed):
        raise ValueError("Sections must be all closed or all open")
    closed = closed[0]
    if any(wire.isClosed() for wire in guides):
        raise ValueError("Guide curves must be open curves from the first to the last section")
    if solid and not closed:
        raise ValueError("A solid needs closed sections")

    paths = [_Path(wire) for wire in sections]
    rails = [_Path(wire) for wire in guides]
    along, across = _crossings(sections, guides, paths, rails)       # section and guide distances, [guide][section]
    across = _guide_ends(rails, across)
    for j in range(1, len(sections)):
        if not (across[:, j] > across[:, j - 1] + MEET_TOLERANCE).all():
            raise ValueError("Every guide has to cross the sections in the listed order, each at its own place")
    paths, along, order = _orient(paths, along, closed)
    rails = [rails[i] for i in order]
    across = across[order]

    lengths = np.array([path.length for path in paths])
    u_nodes = np.mean(along / lengths, axis=1)
    v_nodes = np.mean(across / np.array([[rail.length] for rail in rails]), axis=0)
    v_nodes[0], v_nodes[-1] = 0.0, 1.0
    if not closed:
        for edge in (0.0, 1.0):
            touching = np.abs(along - lengths * edge) <= MEET_TOLERANCE
            for i in range(len(rails)):
                if touching[i].any():
                    if not touching[i].all():
                        raise ValueError("A guide that starts or ends at the end of one section must do so at all sections")
                    along[i] = lengths * edge
                    u_nodes[i] = edge
    if len(rails) > 1 and not (np.diff(u_nodes) > 1e-6).all():
        raise ValueError("Two guides cross the sections at the same place")

    miss = None
    for spans in _SPANS:
        surface = _gordon(paths, rails, along, across, u_nodes, v_nodes, closed, spans)
        face = surface.toShape()
        # each curve is held against its own parameter line of the result, which is stricter than "somewhere on it"
        miss = max([_distance(surface.vIso(float(v)), wire) for v, wire in zip(v_nodes, sections)]
                   + [_distance(surface.uIso(float(u)), guides[i]) for u, i in zip(u_nodes, order)])
        if miss <= GUIDE_TOLERANCE:
            break
    else:
        raise ValueError(f"The surface stays {miss:.3g} mm away from the curves (allowed {GUIDE_TOLERANCE:g} mm); "
                         "use smoother curves or split the shape")
    shape = _solid(surface, face) if solid else face
    if shape.isNull() or not shape.isValid():
        raise ValueError("The curves give an invalid surface; check that they do not fold over")
    try:
        shape.check(True)
    except Exception as error:
        raise ValueError(f"The surface intersects itself or is faulty; check the curves ({str(error)[:200]})") from error
    return shape, {"curve_check_mm": miss, "sections": len(sections), "guides": len(guides),
                   "poles": [surface.NbUPoles, surface.NbVPoles]}


# =============================================================================
# Input
# =============================================================================


def _require_smooth(wire, label):
    edges = list(wire.OrderedEdges)
    ends = [(edge.valueAt(p), edge.tangentAt(p), k) for k, edge in enumerate(edges)
            for p in (edge.FirstParameter, edge.LastParameter)]
    for first, (point, tangent, owner) in enumerate(ends):
        for other, other_tangent, other_owner in ends[first + 1:]:
            if owner != other_owner and point.distanceToPoint(other) <= 1e-6:
                if 1e-3 < tangent.getAngle(other_tangent) < np.pi - 1e-3:
                    raise ValueError(f"The {label} has a corner; a curve network needs curves without corners")


def _distance_along(path, samples, point):
    """Arc length of the place of a path closest to a point; samples are its points at equal steps."""
    step = path.length / _SEARCH
    best = min(range(_SEARCH + 1), key=lambda k: samples[k].distanceToPoint(point))
    low, high = max(best - 1, 0) * step, min(best + 1, _SEARCH) * step
    for _ in range(40):
        first, second = low + (high - low) / 3, high - (high - low) / 3
        if path.point(first).distanceToPoint(point) < path.point(second).distanceToPoint(point):
            high = second
        else:
            low = first
    return (low + high) / 2


def _crossings(sections, guides, paths, rails):
    along = np.zeros((len(guides), len(sections)))
    across = np.zeros_like(along)
    on_sections, on_guides = ([[path.point(path.length * k / _SEARCH) for k in range(_SEARCH + 1)] for path in group]
                              for group in (paths, rails))
    for i, guide in enumerate(guides):
        for j, section in enumerate(sections):
            gap, pairs, _ = section.distToShape(guide)
            if gap > MEET_TOLERANCE:
                raise ValueError(f"Guide {i + 1} does not cross section {j + 1} (gap {gap:.3g} mm, "
                                 f"allowed {MEET_TOLERANCE:g}); every guide has to cross every section")
            if any(a.distanceToPoint(pairs[0][0]) > 10 * MEET_TOLERANCE for a, _b in pairs):
                raise ValueError(f"Guide {i + 1} meets section {j + 1} more than once")
            along[i, j] = _distance_along(paths[j], on_sections[j], pairs[0][0])
            across[i, j] = _distance_along(rails[i], on_guides[i], pairs[0][1])
    return along, across


def _guide_ends(rails, across):
    """Turn every guide so that it runs from the first to the last section, and require it to end there."""
    across = across.copy()
    for i, rail in enumerate(rails):
        if across[i, 0] > across[i, -1]:
            rail.parts = [(edge, not reverse) for edge, reverse in reversed(rail.parts)]
            across[i] = rail.length - across[i]
        if across[i, 0] > MEET_TOLERANCE or rail.length - across[i, -1] > MEET_TOLERANCE:
            raise ValueError(f"Guide {i + 1} has to start on the first section and end on the last one; "
                             "the part sticking out would be ignored")
        across[i, 0], across[i, -1] = 0.0, rail.length
    return across


def _reversed(path, values, closed):
    turned = _Path.__new__(_Path)
    turned.parts = [(edge, not reverse) for edge, reverse in reversed(path.parts)]
    turned.length = path.length
    flipped = path.length - values
    return turned, np.mod(flipped, path.length) if closed else flipped


def _orient(paths, along, closed):
    """Give all sections the same direction. Returns (paths, along, guide order along the sections)."""
    paths, along = list(paths), along.copy()
    count = len(along)
    if closed:
        for j in range(1, len(paths)):
            if paths[j].tangent(along[0, j]).dot(paths[j - 1].tangent(along[0, j - 1])) < 0:
                paths[j], along[:, j] = _reversed(paths[j], along[:, j], True)

        def cyclic(j):
            return list(np.argsort(np.mod(along[:, j] - along[0, j], paths[j].length), kind="stable"))

        order = cyclic(0)
        if any(cyclic(j) != order for j in range(1, len(paths))):
            raise ValueError("The guides cross the sections in a different order; guides must not cross each other")
        along = along[order]
        for j, path in enumerate(paths):        # arc lengths rising from the first guide, less than once around
            along[:, j] = along[0, j] + np.mod(along[:, j] - along[0, j], path.length)
        return paths, along, order

    if count == 1:
        previous = paths[0]
        for j in range(1, len(paths)):
            start, end, first = paths[j].point(0), paths[j].point(paths[j].length), previous.point(0)
            last = previous.point(previous.length)
            if start.distanceToPoint(last) + end.distanceToPoint(first) < \
                    start.distanceToPoint(first) + end.distanceToPoint(last):
                paths[j], along[:, j] = _reversed(paths[j], along[:, j], False)
            previous = paths[j]
        return paths, along, [0]
    order = list(np.argsort(along[:, 0], kind="stable"))
    along = along[order]
    for j in range(1, len(paths)):
        if not (np.diff(along[:, j]) > 0).all():
            if not (np.diff(along[:, j]) < 0).all():
                raise ValueError("The guides cross the sections in a different order; guides must not cross each other")
            paths[j], along[:, j] = _reversed(paths[j], along[:, j], False)
    return paths, along, order


# =============================================================================
# Splines on a common basis
# =============================================================================


def _monotone(nodes, values, at):
    """Monotone C1 interpolation (Fritsch-Carlson); used to move arc lengths onto common parameters."""
    h = np.diff(nodes)
    delta = np.diff(values) / h
    slope = np.empty(len(nodes))
    slope[0], slope[-1] = delta[0], delta[-1]
    for k in range(1, len(nodes) - 1):
        first, second = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
        slope[k] = (first + second) / (first / delta[k - 1] + second / delta[k])
    k = np.clip(np.searchsorted(nodes, at, side="right") - 1, 0, len(h) - 1)
    t = (at - nodes[k]) / h[k]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * values[k] + (t ** 3 - 2 * t ** 2 + t) * h[k] * slope[k]
            + (-2 * t ** 3 + 3 * t ** 2) * values[k + 1] + (t ** 3 - t ** 2) * h[k] * slope[k + 1])


def _lengths_at(nodes, distances, length, closed, at):
    """Arc length of one curve at common parameters, so that parameter nodes[k] lands on distances[k]."""
    if closed:
        base, distances = nodes[0], np.asarray(distances)
        knots = np.concatenate([nodes - 1, nodes, nodes + 1])
        values = np.concatenate([distances - length, distances, distances + length])
        shifted = base + np.mod(at - base, 1.0)
        return np.mod(_monotone(knots, values, shifted), length)
    knots, values = list(nodes), list(distances)
    if knots[0] > 1e-9:
        knots.insert(0, 0.0)
        values.insert(0, 0.0)
    if knots[-1] < 1 - 1e-9:
        knots.append(1.0)
        values.append(length)
    if not (np.diff(values) > 0).all():
        raise ValueError("Guides sit too close to the ends of the sections to give a common parametrisation")
    return _monotone(np.array(knots), np.array(values), at)


def _cardinals(nodes, at, periodic):
    """Matrix [len(at), len(nodes)]: the cubic splines that are 1 at one node and 0 at the others."""
    m = len(nodes)
    if m == 1:
        return np.ones((len(at), 1))
    knots = np.append(nodes, nodes[0] + 1) if periodic else np.asarray(nodes)
    h = np.diff(knots)
    values = np.eye(m)
    values = np.vstack([values, values[:1]]) if periodic else values
    system, right = np.zeros((m, m)), np.zeros((m, m))
    for k in range(m):
        if not periodic and k in (0, m - 1):
            system[k, k] = 1
            continue
        before, after = h[k - 1], h[k]
        system[k, k - 1] += before
        system[k, k] += 2 * (before + after)
        system[k, (k + 1) % m] += after
        right[k] = 6 * ((values[k + 1] - values[k]) / after - (values[k] - values[(k - 1) % m]) / before)
    second = np.linalg.solve(system, right)
    second = np.vstack([second, second[:1]]) if periodic else second
    x = nodes[0] + np.mod(at - nodes[0], 1.0) if periodic else np.clip(at, knots[0], knots[-1])
    k = np.clip(np.searchsorted(knots, x, side="right") - 1, 0, len(h) - 1)
    step = h[k][:, None]
    b = ((x - knots[k]) / h[k])[:, None]
    a = 1 - b
    result = a * values[k] + b * values[k + 1] + ((a ** 3 - a) * second[k] + (b ** 3 - b) * second[k + 1]) * step ** 2 / 6
    if not periodic:                                    # straight continuation outside the outer guides
        start = (values[1] - values[0]) / h[0] - h[0] * second[1] / 6
        end = (values[-1] - values[-2]) / h[-1] + h[-1] * second[-2] / 6
        result += np.outer(np.minimum(at - knots[0], 0), start) + np.outer(np.maximum(at - knots[-1], 0), end)
    return result


class _Basis:
    """Cubic B-spline basis with knots at the parameters; interpolate() turns samples there into poles."""

    def __init__(self, nodes, spans, periodic):
        fixed = np.unique(np.round(np.concatenate([nodes, [0.0, 1.0]]), 12))
        points = [fixed[0]]
        for low, high in zip(fixed, fixed[1:]):
            count = max(1, int(np.ceil((high - low) * spans - 1e-9)))
            points += list(np.linspace(low, high, count + 1)[1:])
        points = np.array(points)
        self.periodic = periodic
        self.samples = points[:-1] if periodic else points
        self.knots = [float(v) for v in points]
        self.mults = [1] * len(points) if periodic else [4] + [1] * (len(points) - 2) + [4]
        size = len(self.samples) + (0 if periodic else 2)
        matrix = np.zeros((size, size))
        unit = [Vector(0, 0, 0)] * size
        for pole in range(size):
            unit[pole] = Vector(1, 0, 0)
            curve = Part.BSplineCurve()
            curve.buildFromPolesMultsKnots(unit, self.mults, self.knots, periodic, 3)
            unit[pole] = Vector(0, 0, 0)
            matrix[:len(self.samples), pole] = [curve.value(float(t)).x for t in self.samples]
            if not periodic:                            # natural ends: no curvature in the parameter
                matrix[-2:, pole] = [curve.getDN(self.knots[0], 2).x, curve.getDN(self.knots[-1], 2).x]
        self.matrix = matrix

    def interpolate(self, samples):
        """samples[len(self.samples), ...] -> poles[len(self.matrix), ...]."""
        rows = np.zeros((len(self.matrix),) + samples.shape[1:])
        rows[:len(samples)] = samples
        flat = rows.reshape(len(rows), -1)
        return np.linalg.solve(self.matrix, flat).reshape(rows.shape)


def _points(path, distances):
    return np.array([tuple(path.point(float(s))) for s in distances])


def _flattened(poles):
    """Poles that are flat apart from the noise of the kernel's interpolation, put exactly into their plane."""
    offset = poles - poles.mean(axis=0)
    normal = np.linalg.svd(offset, full_matrices=False)[2][-1]
    height = offset @ normal
    return poles - np.outer(height, normal) if np.abs(height).max() <= 1e-4 else poles


def _gordon(paths, rails, along, across, u_nodes, v_nodes, closed, spans):
    u = _Basis(u_nodes, spans, closed)
    v = _Basis(v_nodes, spans, False)
    section_poles = np.stack([u.interpolate(_points(path, _lengths_at(u_nodes, along[:, j], path.length, closed,
                                                                      u.samples)))
                              for j, path in enumerate(paths)])                       # [section, u, xyz]
    guide_poles = np.stack([v.interpolate(_points(rail, _lengths_at(v_nodes, across[i], rail.length, False, v.samples)))
                            for i, rail in enumerate(rails)])                         # [guide, v, xyz]
    blend_v = v.interpolate(_cardinals(v_nodes, v.samples, False))                    # [v, section]
    blend_u = u.interpolate(_cardinals(u_nodes, u.samples, closed))                   # [u, guide]
    crossing = np.array([[(np.array(tuple(paths[j].point(float(along[i, j] % paths[j].length if closed else along[i, j]))))
                           + np.array(tuple(rails[i].point(float(across[i, j]))))) / 2
                          for j in range(len(paths))] for i in range(len(rails))])    # [guide, section, xyz]
    poles = (np.einsum("jkx,lj->klx", section_poles, blend_v) + np.einsum("ki,ilx->klx", blend_u, guide_poles)
             - np.einsum("ki,ijx,lj->klx", blend_u, crossing, blend_v))
    poles[:, 0], poles[:, -1] = _flattened(section_poles[0]), _flattened(section_poles[-1])     # exact end sections
    surface = Part.BSplineSurface()
    surface.buildFromPolesMultsKnots([[Vector(*(float(c) for c in pole)) for pole in row] for row in poles],
                                     u.mults, v.mults, u.knots, v.knots, closed, False, 3, 3)
    return surface


# =============================================================================
# Result
# =============================================================================


def _distance(line, wire):
    """Largest distance of points of an input curve from a parameter line of the surface."""
    path = _Path(wire)
    points = [path.point(path.length * k / 120) for k in range(121)]
    return max(line.value(line.parameter(point)).distanceToPoint(point) for point in points)


def _solid(surface, face):
    """Close a surface that is periodic in u with a flat cap at each end."""
    caps = []
    for label, parameter in (("first", surface.VKnotSequence[0]), ("last", surface.VKnotSequence[-1])):
        try:
            caps.append(Part.Face(Part.Wire([surface.vIso(parameter).toShape()])))
        except Exception as error:
            raise ValueError(f"A solid needs a flat {label} section ({error})") from error
    shell = Part.makeShell([face] + caps)
    shell.sewShape()
    if len(shell.Shells) != 1 or not shell.Shells[0].isClosed():
        raise ValueError("The surface and its end caps do not close; first and last section must be flat")
    solid = Part.makeSolid(shell.Shells[0])
    if solid.Volume < 0:
        solid.reverse()
    if solid.Volume <= 0:
        raise ValueError("The curves do not enclose a volume")
    return solid
