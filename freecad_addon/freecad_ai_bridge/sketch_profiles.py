"""Fully constrained sketch profiles with named, bindable dimensions (docs/SKETCH_PROFILES.md).

``sketcher_ops.add_profile`` is the bridge entry point. Lengths are mm, angles degrees, coordinates sketch-local.
"""

import math
import re

import FreeCAD
import Part
import Sketcher
from FreeCAD import Vector

from freecad_ai_bridge.contracts import BridgeError

_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
_ORIGIN = (-1, 1)
_X_AXIS, _Y_AXIS = -1, -2
MAX_HOLES = 100
_SUFFIXES = ("X", "Y", "Width", "Height", "CornerRadius", "CenterDistance", "Angle", "Diameter", "HoleDiameter", "PitchX", "PitchY",
             "PitchDiameter", "Circumdiameter", "AcrossFlats")


def _invalid(message):
    raise BridgeError("invalid_arguments", message)


class _Dim:
    """One dimension: a number or an expression; ``value`` is the number used for the initial geometry."""

    def __init__(self, label, unit, spec, positive):
        self.label, self.unit, self.positive = label, unit, positive
        self.value = self.expression = None
        if isinstance(spec, dict):
            if set(spec) != {"expression"}:
                _invalid(f"{label} must be a number or {{\"expression\": text}}")
            from freecad_ai_bridge.document_ops import _expression

            self.expression = _expression(spec["expression"])
        else:
            self._set(spec)

    def _set(self, value):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            _invalid(f"{self.label} must be a finite number")
        if self.positive and value <= 0:
            _invalid(f"{self.label} must be positive")
        self.value = float(value)

    def evaluate(self, sketch):
        if self.expression is None:
            return
        try:
            result = sketch.evalExpression(self.expression)
        except Exception as error:
            hint = (". A VarSet or variable name that is also a unit or constant (W, A, mm, Pa, pi, ...) cannot be used in "
                    "expressions; rename it" if "parse" in str(error) else "")
            raise BridgeError("invalid_expression", f"{self.label}: {error}{hint}",
                [{"document": sketch.Document.Name, "object": sketch.Name}]) from error
        value = getattr(result, "Value", result)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise BridgeError("invalid_expression", f"{self.label}: expression result is not a finite number")
        unit = getattr(result, "Unit", None)
        accepted = (FreeCAD.Units.Quantity(1).Unit, FreeCAD.Units.Quantity(f"1 {self.unit}").Unit)
        if unit is not None and not any(unit == item for item in accepted):
            raise BridgeError("invalid_expression", f"{self.label}: result {result} is not {'a length' if self.unit == 'mm' else 'an angle'}")
        self._set(value)

    @property
    def fixed_zero(self):
        return self.expression is None and self.value == 0


class _Spec:
    """Validated profile request. ``check`` compares start values and runs again after expressions are evaluated."""

    def __init__(self, profile):
        if not isinstance(profile, dict) or profile.get("kind") not in _KINDS:
            _invalid(f"profile.kind must be one of {', '.join(_KINDS)}")
        self.kind = profile["kind"]
        required, optional, self._check, self._build = _KINDS[self.kind]
        fields = {**required, **optional}
        unknown = sorted(set(profile) - set(fields) - {"kind", "position"})
        missing = sorted(set(required) - set(profile))
        if unknown or missing:
            _invalid(f"{self.kind}: unknown fields {unknown}, missing fields {missing}")
        self.dims, self.values = [], {}
        for field, kind in fields.items():
            raw = profile.get(field)
            if raw is None:
                raw = 0 if kind == "angle" else None
            if raw is None or not isinstance(kind, str):
                if raw is not None:
                    raw = kind(raw, field)
                self.values[field] = raw
                continue
            self.values[field] = dim = _Dim(field, "deg" if kind == "angle" else "mm", raw, kind != "angle")
            self.dims.append(dim)
        position = profile.get("position")
        position = [0, 0] if position is None else position
        if not isinstance(position, (list, tuple)) or len(position) != 2:
            _invalid("position must be [x, y]")
        self.x, self.y = (_Dim(f"position {axis}", "mm", raw, False) for axis, raw in zip("xy", position))
        self.dims += [self.x, self.y]
        self.static_check()

    def __getattr__(self, field):
        try:
            return self.__dict__["values"][field]
        except KeyError:
            raise AttributeError(field) from None

    def static_check(self):
        """Compare values as soon as every dimension of a condition is known."""
        self._check(self)

    def evaluate(self, sketch):
        for dim in self.dims:
            dim.evaluate(sketch)
        self._check(self)


def _known(*dims):
    return all(dim is None or dim.value is not None for dim in dims)


class _Builder:
    """Collects constraints so the solver runs once; geometry indices are real sketch indices."""

    def __init__(self, sketch, name, construction):
        self.sketch, self.name, self.construction = sketch, name, construction
        self.contour, self.helpers, self.constraints, self.named = [], [], [], []

    def add(self, geometry, helper=False):
        index = self.sketch.addGeometry(geometry, True if helper else self.construction)
        (self.helpers if helper else self.contour).append(index)
        return index

    def line(self, start, end, helper=False):
        return self.add(Part.LineSegment(Vector(*start, 0), Vector(*end, 0)), helper)

    def circle(self, center, radius, helper=False):
        return self.add(Part.Circle(Vector(*center, 0), Vector(0, 0, 1), radius), helper)

    def arc(self, center, radius, start, end):
        return self.add(Part.ArcOfCircle(Part.Circle(Vector(*center, 0), Vector(0, 0, 1), radius), start, end))

    def constrain(self, *arguments):
        self.constraints.append(Sketcher.Constraint(*arguments))

    def dimension(self, suffix, dim, *arguments):
        assert suffix in _SUFFIXES  # keeps the uniqueness check of profile names complete
        self.named.append((len(self.constraints), f"{self.name}_{suffix}", dim))
        self.constrain(*arguments, math.radians(dim.value) if dim.unit == "deg" else dim.value)

    def locate(self, geometry, point, x, y):
        """Fix one point at (x, y): a fixed 0 lies on the axis, everything else is a named signed dimension."""
        if x.fixed_zero and y.fixed_zero:
            self.constrain("Coincident", geometry, point, *_ORIGIN)
            return
        for dim, axis, kind, suffix in ((x, _Y_AXIS, "DistanceX", "X"), (y, _X_AXIS, "DistanceY", "Y")):
            if dim.fixed_zero:
                self.constrain("PointOnObject", geometry, point, axis)
            else:
                self.dimension(suffix, dim, kind, *_ORIGIN, geometry, point)

    def center(self, first, second, spec):
        """Make the midpoint of two points the profile position."""
        middle = _ORIGIN
        if not (spec.x.fixed_zero and spec.y.fixed_zero):
            middle = (self.add(Part.Point(Vector(spec.x.value, spec.y.value, 0)), True), 1)
            self.locate(*middle, spec.x, spec.y)
        self.constrain("Symmetric", *first, *second, *middle)

    def orient(self, line, angle):
        """Direction of a helper line from local +X; fixed multiples of 90 degrees need no dimension."""
        if angle.expression is None and angle.value % 180 == 0:
            self.constrain("Horizontal", line)
        elif angle.expression is None and angle.value % 90 == 0:
            self.constrain("Vertical", line)
        else:
            self.dimension("Angle", angle, "Angle", *_ORIGIN, line, 1)

    def finish(self):
        base = self.sketch.ConstraintCount
        self.sketch.addConstraint(self.constraints)
        for offset, name, _dim in self.named:
            self.sketch.renameConstraint(base + offset, name)
        for _offset, name, dim in self.named:
            if dim.expression is not None:
                self.sketch.setExpression(f"Constraints.{name}", dim.expression)
        return base


def _count(minimum, maximum):
    def convert(raw, field):
        if type(raw) is not int or not minimum <= raw <= maximum:
            _invalid(f"{field} must be an integer from {minimum} to {maximum}")
        return raw
    return convert


def _choice(*choices):
    def convert(raw, field):
        if raw not in choices:
            _invalid(f"{field} must be one of {', '.join(choices)}")
        return raw
    return convert


# --- rectangle -------------------------------------------------------------------------------------------------------


def _check_rectangle(spec):
    radius = spec.corner_radius
    if radius is None or radius.value is None:
        return
    for side in (spec.width, spec.height):
        if side.value is not None and radius.value * 2 >= side.value:
            _invalid("corner_radius must be smaller than half of the shorter side (use kind slot for full round ends)")


def _build_rectangle(build, spec):
    width, height = spec.width.value, spec.height.value
    corner = spec.anchor == "corner"
    left = spec.x.value - (0 if corner else width / 2)
    bottom = spec.y.value - (0 if corner else height / 2)
    right, top = left + width, bottom + height
    radius = spec.corner_radius.value if spec.corner_radius else 0.0
    sides = [build.line((left + radius, bottom), (right - radius, bottom)),
             build.line((right, bottom + radius), (right, top - radius)),
             build.line((right - radius, top), (left + radius, top)),
             build.line((left, top - radius), (left, bottom + radius))]
    if spec.corner_radius:
        centers = ((right - radius, bottom + radius, 3), (right - radius, top - radius, 0),
                   (left + radius, top - radius, 1), (left + radius, bottom + radius, 2))
        arcs = [build.arc((x, y), radius, quarter * math.pi / 2, (quarter + 1) * math.pi / 2) for x, y, quarter in centers]
        for index in range(4):
            build.constrain("Tangent", sides[index], 2, arcs[index], 1)
            build.constrain("Tangent", arcs[index], 2, sides[(index + 1) % 4], 1)
        for arc in arcs[1:]:
            build.constrain("Equal", arcs[0], arc)
        build.dimension("CornerRadius", spec.corner_radius, "Radius", arcs[0])
        opposite = ((arcs[3], 3), (arcs[1], 3))
    else:
        for index in range(4):
            build.constrain("Coincident", sides[index], 2, sides[(index + 1) % 4], 1)
        opposite = ((sides[0], 1), (sides[1], 2))
    for index, kind in enumerate(("Horizontal", "Vertical", "Horizontal", "Vertical")):
        build.constrain(kind, sides[index])
    build.dimension("Width", spec.width, "DistanceX", sides[3], 2, sides[1], 1)
    build.dimension("Height", spec.height, "DistanceY", sides[0], 1, sides[2], 2)
    if not corner:
        build.center(*opposite, spec)
        return
    for dim, point, axis, kind, suffix in ((spec.x, (sides[3], 2), _Y_AXIS, "DistanceX", "X"),
                                           (spec.y, (sides[0], 1), _X_AXIS, "DistanceY", "Y")):
        if dim.fixed_zero:
            build.constrain("PointOnObject", *point, axis)
        else:
            build.dimension(suffix, dim, kind, *_ORIGIN, *point)


# --- slot and circle -------------------------------------------------------------------------------------------------


def _polar(center, distance, angle):
    return center[0] + distance * math.cos(angle), center[1] + distance * math.sin(angle)


def _build_slot(build, spec):
    center = (spec.x.value, spec.y.value)
    angle, radius = math.radians(spec.angle.value), spec.width.value / 2
    start = _polar(center, -spec.center_distance.value / 2, angle)
    end = _polar(center, spec.center_distance.value / 2, angle)
    quarter = math.pi / 2
    upper = build.line(_polar(start, radius, angle + quarter), _polar(end, radius, angle + quarter))
    lower = build.line(_polar(end, radius, angle - quarter), _polar(start, radius, angle - quarter))
    end_arc = build.arc(end, radius, angle - quarter, angle + quarter)
    start_arc = build.arc(start, radius, angle + quarter, angle + 3 * quarter)
    axis = build.line(start, end, helper=True)
    build.constrain("Tangent", upper, 2, end_arc, 2)
    build.constrain("Tangent", end_arc, 1, lower, 1)
    build.constrain("Tangent", lower, 2, start_arc, 2)
    build.constrain("Tangent", start_arc, 1, upper, 1)
    build.constrain("Equal", end_arc, start_arc)
    build.constrain("Coincident", axis, 1, start_arc, 3)
    build.constrain("Coincident", axis, 2, end_arc, 3)
    build.orient(axis, spec.angle)
    build.dimension("CenterDistance", spec.center_distance, "Distance", axis)
    build.dimension("Width", spec.width, "Diameter", end_arc)
    build.center((axis, 1), (axis, 2), spec)


def _build_circle(build, spec):
    circle = build.circle((spec.x.value, spec.y.value), spec.diameter.value / 2)
    build.dimension("Diameter", spec.diameter, "Diameter", circle)
    build.locate(circle, 3, spec.x, spec.y)


def _no_check(_spec):
    pass


# --- hole patterns and polygon ---------------------------------------------------------------------------------------


def _check_hole_grid(spec):
    if spec.count_x * spec.count_y > MAX_HOLES:
        raise BridgeError("limit_exceeded", f"hole_grid is limited to {MAX_HOLES} holes; use a PartDesign pattern for more")
    if spec.count_x * spec.count_y < 2:
        _invalid("hole_grid needs at least 2 holes (use kind circle for one)")
    for axis, count, pitch in (("x", spec.count_x, spec.pitch_x), ("y", spec.count_y, spec.pitch_y)):
        if (count > 1) != (pitch is not None):
            _invalid(f"pitch_{axis} is required for count_{axis} > 1 and not allowed for count_{axis} = 1")
        if _known(pitch, spec.hole_diameter) and pitch is not None and pitch.value <= spec.hole_diameter.value:
            _invalid(f"pitch_{axis} must be larger than hole_diameter")


def _build_hole_grid(build, spec):
    pitch_x, pitch_y = (pitch.value if pitch else 0.0 for pitch in (spec.pitch_x, spec.pitch_y))

    def place(column, row):
        return (spec.x.value + (column - (spec.count_x - 1) / 2) * pitch_x, spec.y.value + (row - (spec.count_y - 1) / 2) * pitch_y)

    holes = {(column, row): build.circle(place(column, row), spec.hole_diameter.value / 2)
             for row in range(spec.count_y) for column in range(spec.count_x)}
    first = holes[0, 0]
    for key, hole in holes.items():
        if key != (0, 0):
            build.constrain("Equal", first, hole)
    build.dimension("HoleDiameter", spec.hole_diameter, "Diameter", first)
    # the first row and column carry the pitches as chains of equal helper lines
    for keys, direction, suffix, pitch in (([(column, 0) for column in range(spec.count_x)], "Horizontal", "PitchX", spec.pitch_x),
                                           ([(0, row) for row in range(spec.count_y)], "Vertical", "PitchY", spec.pitch_y)):
        chain = []
        for start, end in zip(keys, keys[1:]):
            chain.append(build.line(place(*start), place(*end), helper=True))
            build.constrain("Coincident", chain[-1], 1, holes[start], 3)
            build.constrain("Coincident", chain[-1], 2, holes[end], 3)
            build.constrain(direction, chain[-1])
        if chain:
            build.dimension(suffix, pitch, "Distance", chain[0])
        for line in chain[1:]:
            build.constrain("Equal", chain[0], line)
    for column in range(1, spec.count_x):
        for row in range(1, spec.count_y):
            build.constrain("Horizontal", holes[0, row], 3, holes[column, row], 3)
            build.constrain("Vertical", holes[column, 0], 3, holes[column, row], 3)
    build.center((first, 3), (holes[spec.count_x - 1, spec.count_y - 1], 3), spec)


def _check_bolt_circle(spec):
    pitch, hole = spec.pitch_diameter, spec.hole_diameter
    if _known(pitch, hole) and pitch.value * math.sin(math.pi / spec.count) <= hole.value:
        _invalid("The holes overlap: the distance between neighbouring hole centers must be larger than hole_diameter")


def _ring(center, radius, count, angle):
    return [_polar(center, radius, math.radians(angle) + 2 * math.pi * index / count) for index in range(count)]


def _spoke(build, circle, center, target, point, angle):
    """Helper line from the circle center to one point; its direction is the profile angle."""
    spoke = build.line(center, target, helper=True)
    build.constrain("Coincident", spoke, 1, circle, 3)
    build.constrain("Coincident", spoke, 2, *point)
    build.orient(spoke, angle)


def _build_bolt_circle(build, spec):
    center, count = (spec.x.value, spec.y.value), spec.count
    points = _ring(center, spec.pitch_diameter.value / 2, count, spec.start_angle.value)
    pitch = build.circle(center, spec.pitch_diameter.value / 2, helper=True)
    build.dimension("PitchDiameter", spec.pitch_diameter, "Diameter", pitch)
    build.locate(pitch, 3, spec.x, spec.y)
    holes = [build.circle(point, spec.hole_diameter.value / 2) for point in points]
    build.dimension("HoleDiameter", spec.hole_diameter, "Diameter", holes[0])
    for hole in holes[1:]:
        build.constrain("Equal", holes[0], hole)
    build.constrain("PointOnObject", holes[0], 3, pitch)
    _spoke(build, pitch, center, points[0], (holes[0], 3), spec.start_angle)
    if count == 2:
        build.constrain("Symmetric", holes[0], 3, holes[1], 3, pitch, 3)
        return
    chords = [build.line(points[index], points[(index + 1) % count], helper=True) for index in range(count)]
    for index, chord in enumerate(chords):
        build.constrain("Coincident", chord, 1, holes[index], 3)
        build.constrain("Coincident", chord, 2, holes[(index + 1) % count], 3)
    for index in range(1, count):
        build.constrain("PointOnObject", holes[index], 3, pitch)
        build.constrain("Equal", chords[0], chords[index])


def _check_polygon(spec):
    if (spec.circumdiameter is None) == (spec.across_flats is None):
        _invalid("polygon needs exactly one of circumdiameter and across_flats")


def _build_polygon(build, spec):
    center, sides = (spec.x.value, spec.y.value), spec.sides
    inner = spec.across_flats
    radius = spec.circumdiameter.value / 2 if inner is None else inner.value / 2 / math.cos(math.pi / sides)
    points = _ring(center, radius, sides, spec.angle.value)
    outer = build.circle(center, radius, helper=True)
    build.locate(outer, 3, spec.x, spec.y)
    lines = [build.line(points[index], points[(index + 1) % sides]) for index in range(sides)]
    for index, line in enumerate(lines):
        build.constrain("Coincident", line, 2, lines[(index + 1) % sides], 1)
        build.constrain("PointOnObject", line, 1, outer)
        if index:
            build.constrain("Equal", lines[0], line)
    _spoke(build, outer, center, points[0], (lines[0], 1), spec.angle)
    if inner is None:
        build.dimension("Circumdiameter", spec.circumdiameter, "Diameter", outer)
        return
    flats = build.circle(center, inner.value / 2, helper=True)
    build.constrain("Coincident", flats, 3, outer, 3)
    build.constrain("Tangent", lines[0], flats)
    build.dimension("AcrossFlats", inner, "Diameter", flats)


# kind -> (required fields, optional fields, start value check, builder); field kinds: "length", "angle" or a converter
_KINDS = {
    "rectangle": ({"width": "length", "height": "length"},
                  {"corner_radius": "length", "anchor": _choice("center", "corner")}, _check_rectangle, _build_rectangle),
    "slot": ({"center_distance": "length", "width": "length"}, {"angle": "angle"}, _no_check, _build_slot),
    "circle": ({"diameter": "length"}, {}, _no_check, _build_circle),
    "hole_grid": ({"count_x": _count(1, MAX_HOLES), "count_y": _count(1, MAX_HOLES), "hole_diameter": "length"},
                  {"pitch_x": "length", "pitch_y": "length"}, _check_hole_grid, _build_hole_grid),
    "bolt_circle": ({"count": _count(2, MAX_HOLES), "pitch_diameter": "length", "hole_diameter": "length"},
                    {"start_angle": "angle"}, _check_bolt_circle, _build_bolt_circle),
    "polygon": ({"sides": _count(3, 64)}, {"circumdiameter": "length", "across_flats": "length", "angle": "angle"},
                _check_polygon, _build_polygon),
}


def validate(name, profile, construction):
    """Check everything that needs no document; returns the parsed request."""
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        _invalid("name must match [A-Za-z][A-Za-z0-9_]* with at most 64 characters")
    if not isinstance(construction, bool):
        _invalid("construction must be true or false")
    return _Spec(profile)


def _angle_error(actual, expected):
    return abs((actual - expected + 180) % 360 - 180)


def add_profile(sketch, name, profile, construction):
    from freecad_ai_bridge.sketcher_ops import _get_constraint_status

    spec = validate(name, profile, construction)
    document = sketch.Document
    reference = [{"document": document.Name, "object": sketch.Name}]
    before = _get_constraint_status(sketch, raise_on_failure=False)
    if (before["solver_status"] != 0 or before["conflicting_constraint_indices"] or before["redundant_constraint_indices"]
            or before["partially_redundant_constraint_indices"]):
        raise BridgeError("precondition_failed", "The sketch already has conflicting, redundant or unsolvable constraints; "
                          "see sketch_info", reference)
    used = sorted({constraint.Name for constraint in sketch.Constraints} & {f"{name}_{suffix}" for suffix in _SUFFIXES})
    if used:
        raise BridgeError("precondition_failed", f"The profile name '{name}' is already used in the sketch ({', '.join(used)}); "
                          "choose another name", reference)
    spec.evaluate(sketch)
    invalid_before = {obj.Name for obj in document.Objects if "Invalid" in obj.State}

    build = _Builder(sketch, name, construction)
    spec._build(build, spec)
    try:
        base = build.finish()
    except Exception as error:
        code = "invalid_expression" if any(dim.expression for _, _, dim in build.named) else "operation_failed"
        raise BridgeError(code, f"Profile could not be constrained: {error}", reference) from error
    document.recompute()

    after = _get_constraint_status(sketch, raise_on_failure=False)
    added = after["degrees_of_freedom"] - before["degrees_of_freedom"]
    dimensions, wrong = [], []
    for offset, constraint_name, dim in build.named:
        value = sketch.getDatum(constraint_name).Value
        error = _angle_error(value, dim.value) if dim.unit == "deg" else abs(value - dim.value)
        if error > 1e-6 * max(1.0, abs(dim.value)):
            wrong.append(constraint_name)
        dimensions.append({"constraint_name": constraint_name, "constraint_index": base + offset, "value": value,
                           "unit": dim.unit, "expression": dim.expression})
    if (after["solver_status"] != 0 or after["conflicting_constraint_indices"] or after["redundant_constraint_indices"]
            or after["partially_redundant_constraint_indices"] or added != 0 or wrong or "Invalid" in sketch.State):
        raise BridgeError("operation_failed", f"Profile check failed: solver {after['solver_status']}, added degrees of freedom "
                          f"{added}, wrong dimensions {wrong}", reference)
    broken = [obj for obj in document.Objects if "Invalid" in obj.State and obj.Name not in invalid_before]
    if broken:
        raise BridgeError("recompute_failed", "The profile makes dependent objects invalid: " +
                          "; ".join(f"{obj.Name}: {obj.getStatusString()}" for obj in broken),
                          [{"document": document.Name, "object": obj.Name} for obj in broken])
    warnings = []
    if after["degrees_of_freedom"]:
        warnings.append(f"The sketch keeps {after['degrees_of_freedom']} degrees of freedom from geometry outside this profile")
    return {"name": sketch.Name, "profile_name": name, "kind": spec.kind, "geometry_indices": build.contour,
            "construction_indices": build.helpers, "dimensions": dimensions, "added_degrees_of_freedom": added,
            "references": reference, "warnings": warnings, **after}
