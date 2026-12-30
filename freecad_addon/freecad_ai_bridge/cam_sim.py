"""3-axis material removal simulation on a height field (Z map).

The stock is a grid of cell centres, each with the height of the remaining material. Every toolpath move lowers the cells it
sweeps to the underside of the tool. At a cell centre the result is exact for the chord-approximated path; what lies between the
centres is not seen. A height field holds one height per (x, y): undercuts, side holes and overhangs cannot be represented.
Only numpy and plain geometry here; FreeCAD shapes enter through rasterize_shape.
"""

import math
import time

import numpy as np

SHAPES = ("endmill", "ballend", "bullnose", "drill", "chamfer", "v-bit")
TOLERANCE = 0.05          # mm below the model that counts as a gouge / mm of engagement that counts as a hit
LATERAL = 0.02            # mm the tool may graze a wall sideways (tessellation and path tolerance)
MIN_RESOLUTION, MAX_RESOLUTION = 0.02, 10.0
MAX_CELLS = 4_000_000
AUTO_CELLS = 400_000
AUTO_WORK = 4e8           # estimated cell updates the automatic resolution aims at
MAX_PIECES = 1_000_000
TIME_BUDGET_S = 240.0     # well below the 600 s call limit
MAX_REPORTS = 5


class Tool:
    """Rotationally symmetric cutter given by the height of its underside above the tip as a function of the radius."""

    def __init__(self, shape, diameter, corner_radius=0.0, angle_deg=None, tip_diameter=0.0, cutting_height=None,
                 shank_diameter=None):
        if shape not in SHAPES:
            raise ValueError(f"unsupported tool shape '{shape}'")
        if not diameter > 0:
            raise ValueError("tool diameter must be positive")
        self.shape = shape
        self.radius = diameter / 2.0
        self.corner = 0.0
        self.slope = 0.0
        self.tip = 0.0
        if shape == "ballend":
            self.corner = self.radius
        elif shape == "bullnose":
            self.corner = min(max(corner_radius, 0.0), self.radius)
        elif shape in ("drill", "chamfer", "v-bit"):
            if angle_deg is None or not 0 < angle_deg <= 180:
                raise ValueError(f"tool shape '{shape}' needs its point angle")
            self.slope = 0.0 if angle_deg >= 180 else 1.0 / math.tan(math.radians(angle_deg) / 2)
            self.tip = 0.0 if shape == "drill" else min(max(tip_diameter, 0.0) / 2.0, self.radius)
        self.cutting_height = cutting_height if cutting_height and cutting_height > 0 else None
        self.shank_radius = shank_diameter / 2.0 if shank_diameter and shank_diameter > 0 else None

    def profile(self, distance, radius):
        """Underside height above the tip at the given distances from the axis; inf outside radius."""
        if self.corner > 0:
            over = np.clip(distance - (self.radius - self.corner), 0.0, self.corner)
            height = self.corner - np.sqrt(self.corner * self.corner - over * over)
        elif self.slope > 0:
            height = np.maximum(distance - self.tip, 0.0) * self.slope
        else:
            height = np.zeros_like(distance)
        return np.where(distance <= radius, height, np.inf)


def tool_field(tool, radius, dx, dy, start, end):
    """Lowest underside of the tool on the straight move start -> end over the cells at (dx[j], dy[i]) relative to start."""
    ex, ey, dz = end[0] - start[0], end[1] - start[1], end[2] - start[2]
    length = math.hypot(ex, ey)
    xx, yy = dx[None, :], dy[:, None]
    if length < 1e-9:
        return min(start[2], end[2]) + tool.profile(np.sqrt(xx * xx + yy * yy), radius)
    ux, uy = ex / length, ey / length
    along = xx * ux + yy * uy
    across = xx * uy - yy * ux
    if abs(dz) < 1e-9:
        nearest = along - np.clip(along, 0.0, length)
        return start[2] + tool.profile(np.sqrt(nearest * nearest + across * across), radius)
    slope = dz / length
    half = np.sqrt(np.maximum(radius * radius - across * across, 0.0))
    low = np.maximum(along - half, 0.0)
    high = np.minimum(along + half, length)
    reached = (np.abs(across) <= radius) & (low <= high)
    if tool.corner == 0 and tool.slope == 0:
        position = low if slope > 0 else high
    elif tool.shape == "ballend":
        position = np.clip(along - slope * half / math.sqrt(1 + slope * slope), low, high)
    else:   # convex in the position: bisect on the sign of the slope
        lower, upper = low.copy(), high.copy()
        for _ in range(28):
            middle = (lower + upper) / 2
            step = 1e-6
            rising = (slope * step + tool.profile(np.hypot(along - middle - step, across), np.inf)
                      - tool.profile(np.hypot(along - middle, across), np.inf)) > 0
            upper = np.where(rising, middle, upper)
            lower = np.where(rising, lower, middle)
        position = (lower + upper) / 2
    distance = np.hypot(along - position, across)
    field = start[2] + slope * position + tool.profile(np.minimum(distance, radius), radius)
    return np.where(reached, field, np.inf)


def rasterize(triangles, x0, y0, resolution, nx, ny):
    """(top, bottom) height of triangles [(n, 3, 3)] at the cell centres; NaN where nothing is."""
    top = np.full((ny, nx), -np.inf)
    bottom = np.full((ny, nx), np.inf)
    for a, b, c in triangles:
        denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(denominator) < 1e-10:
            continue    # vertical or degenerate triangle: no area in the view from above
        i0 = max(int(math.ceil((min(a[0], b[0], c[0]) - x0) / resolution - 0.5 - 1e-7)), 0)
        i1 = min(int(math.floor((max(a[0], b[0], c[0]) - x0) / resolution - 0.5 + 1e-7)), nx - 1)
        j0 = max(int(math.ceil((min(a[1], b[1], c[1]) - y0) / resolution - 0.5 - 1e-7)), 0)
        j1 = min(int(math.floor((max(a[1], b[1], c[1]) - y0) / resolution - 0.5 + 1e-7)), ny - 1)
        if i1 < i0 or j1 < j0:
            continue
        x = x0 + (np.arange(i0, i1 + 1) + 0.5) * resolution - c[0]
        y = (y0 + (np.arange(j0, j1 + 1) + 0.5) * resolution - c[1])[:, None]
        first = ((b[1] - c[1]) * x + (c[0] - b[0]) * y) / denominator
        second = ((c[1] - a[1]) * x + (a[0] - c[0]) * y) / denominator
        inside = (first >= -1e-7) & (second >= -1e-7) & (first + second <= 1 + 1e-7)
        if not inside.any():
            continue
        z = first * a[2] + second * b[2] + (1 - first - second) * c[2]
        window = (slice(j0, j1 + 1), slice(i0, i1 + 1))
        np.copyto(top[window], np.maximum(top[window], z), where=inside)
        np.copyto(bottom[window], np.minimum(bottom[window], z), where=inside)
    top[top == -np.inf] = np.nan
    bottom[bottom == np.inf] = np.nan
    return top, bottom


def rasterize_shape(shape, x0, y0, resolution, nx, ny):
    points, facets = shape.copy().tessellate(max(0.002, min(0.01, resolution / 10)))
    if not facets:
        return np.full((ny, nx), np.nan), np.full((ny, nx), np.nan)
    vertices = [(p.x, p.y, p.z) for p in points]
    return rasterize([(vertices[i], vertices[j], vertices[k]) for i, j, k in facets], x0, y0, resolution, nx, ny)


def estimated_work(moves, resolution):
    """Rough number of cell updates of [(tool, rapid, start, end)]."""
    total = 0.0
    for tool, _rapid, start, end in moves:
        side = 2 * tool.radius / resolution + 2
        total += side * (side + math.hypot(end[0] - start[0], end[1] - start[1]) / resolution)
    return total


def auto_resolution(width, depth, moves):
    resolution = max(0.1, math.sqrt(width * depth / AUTO_CELLS))
    while resolution < MAX_RESOLUTION and estimated_work(moves, resolution) > AUTO_WORK:
        resolution *= 1.25
    return round(min(resolution, MAX_RESOLUTION), 3)


def _locations(values, x0, y0, resolution, surface, spacing, owner=None, names=None):
    """Up to MAX_REPORTS worst cells of values (> 0), at least spacing apart."""
    values = values.copy()
    found = []
    reach = max(1, int(spacing / resolution))
    for _ in range(MAX_REPORTS):
        row, column = np.unravel_index(int(np.argmax(values)), values.shape)
        worst = float(values[row, column])
        if worst <= TOLERANCE:
            break
        item = {"point_mm": [round(x0 + (column + 0.5) * resolution, 3), round(y0 + (row + 0.5) * resolution, 3),
                             round(float(surface[row, column]), 3)], "depth_mm": round(worst, 3)}
        if owner is not None and owner[row, column] >= 0:
            item["operation"] = names[owner[row, column]]
        found.append(item)
        values[max(row - reach, 0):row + reach + 1, max(column - reach, 0):column + reach + 1] = 0
    return found


class Simulation:
    """Height field of one stock. top/bottom: stock heights per cell (NaN outside); model: model top (NaN where no model)."""

    def __init__(self, x0, y0, resolution, top, bottom, model):
        self.x0, self.y0, self.resolution = x0, y0, resolution
        self.ny, self.nx = top.shape
        self.stock = ~np.isnan(top)
        self.floor = np.where(self.stock, bottom, 0.0)
        self.start = np.where(self.stock, top, self.floor)
        self.height = self.start.copy()
        self.model = np.where(self.stock, model, np.nan)
        self.part = ~np.isnan(self.model)
        self._model_or_low = np.where(self.part, self.model, -np.inf)
        self.graze = self.start.copy()            # like height, but with a slimmer tool: only used to find gouges
        self.owner = np.full(top.shape, -1, dtype=np.int16)
        self.x = x0 + (np.arange(self.nx) + 0.5) * resolution
        self.y = y0 + (np.arange(self.ny) + 0.5) * resolution
        self.rapids, self.hits = [], {}
        self.rapid_count = 0
        self.pieces = 0

    def _window(self, start, end, radius):
        i0 = max(int(math.floor((min(start[0], end[0]) - radius - self.x0) / self.resolution)), 0)
        i1 = min(int(math.ceil((max(start[0], end[0]) + radius - self.x0) / self.resolution)), self.nx)
        j0 = max(int(math.floor((min(start[1], end[1]) - radius - self.y0) / self.resolution)), 0)
        j1 = min(int(math.ceil((max(start[1], end[1]) + radius - self.y0) / self.resolution)), self.ny)
        return None if i1 <= i0 or j1 <= j0 else (slice(j0, j1), slice(i0, i1))

    def _record(self, kind, index, start, end, depth, window):
        row, column = np.unravel_index(int(np.argmax(depth)), depth.shape)
        entry = self.hits.setdefault((kind, index), {"depth_mm": 0.0, "moves": 0})
        entry["moves"] += 1
        if float(depth[row, column]) > entry["depth_mm"]:
            entry["depth_mm"] = round(float(depth[row, column]), 3)
            entry["point_mm"] = [round(float(self.x[window[1]][column]), 3), round(float(self.y[window[0]][row]), 3),
                                 round(min(start[2], end[2]), 3)]

    def move(self, tool, index, rapid, start, end):
        """Apply one straight move of the tool of operation number index."""
        radius = tool.radius
        step = max(2 * radius, 16 * self.resolution)
        length = math.hypot(end[0] - start[0], end[1] - start[1])
        parts = max(1, math.ceil(length / step))       # short pieces keep the windows of diagonal moves small
        self.pieces += parts
        previous = start
        for number in range(1, parts + 1):
            current = tuple(start[k] + (end[k] - start[k]) * number / parts for k in range(3))
            self._piece(tool, index, rapid, previous, current)
            previous = current

    def _piece(self, tool, index, rapid, start, end):
        reach = max(tool.radius, tool.shank_radius or 0.0)
        window = self._window(start, end, reach)
        if window is None:
            return
        low = min(start[2], end[2])
        height = self.height[window]
        if low >= height.max() - 1e-9:
            return                                      # entirely above the remaining material
        dx, dy = self.x[window[1]] - start[0], self.y[window[0]] - start[1]
        slim = max(tool.radius - LATERAL, tool.radius / 2)
        floor = self.floor[window]
        if tool.cutting_height is not None and tool.shank_radius is not None and tool.shank_radius > tool.radius:
            shank = tool_field(Tool("endmill", 2 * tool.shank_radius), tool.shank_radius - LATERAL, dx, dy, start, end)
            depth = height - np.maximum(shank + tool.cutting_height, floor)
            depth[~self.stock[window]] = 0
            field = tool_field(tool, tool.radius, dx, dy, start, end)
            depth[np.isfinite(field)] = 0               # the flutes clear this area; engagement is checked below
            if depth.max() > TOLERANCE:
                self._record("shank", index, start, end, depth, window)
        else:
            field = tool_field(tool, tool.radius, dx, dy, start, end)
        after = np.minimum(height, np.maximum(field, floor))
        removed = height - after
        if rapid:
            slim_field = tool_field(tool, slim, dx, dy, start, end)
            hit = height - np.maximum(slim_field, floor)
            if hit.max() > TOLERANCE:
                self.rapid_count += 1
                self._record("rapid", index, start, end, hit, window)
        if tool.cutting_height is not None and removed.max() > tool.cutting_height + TOLERANCE:
            self._record("engagement", index, start, end, removed, window)
        model = self._model_or_low[window]
        if low < model.max() - TOLERANCE:
            graze = self.graze[window]
            cut = np.maximum(tool_field(tool, slim, dx, dy, start, end), floor)
            lower = cut < graze
            np.copyto(self.owner[window], np.int16(index), where=lower & (cut < model - TOLERANCE))
            np.copyto(graze, cut, where=lower)
        self.height[window] = after

    def run(self, moves, deadline=None):
        """moves: iterable of (tool, operation index, rapid, start, end); False if the time budget ran out."""
        deadline = time.monotonic() + TIME_BUDGET_S if deadline is None else deadline
        for number, (tool, index, rapid, start, end) in enumerate(moves):
            if number % 256 == 0 and time.monotonic() > deadline:
                return False
            self.move(tool, index, rapid, start, end)
        return True

    def report(self, names, spacing):
        area = self.resolution * self.resolution
        removed = np.where(self.stock, self.start - self.height, 0.0)
        excess = np.where(self.part, self.height - self.model, 0.0)
        excess = np.maximum(excess, 0.0)
        gouge = np.where(self.part, self.model - self.graze, 0.0)
        gouge = np.where(gouge > TOLERANCE, gouge, 0.0)
        waste = np.where(self.stock & ~self.part, self.height - self.floor, 0.0)
        cells = int(self.part.sum())
        result = {
            "removed_volume_mm3": round(float(removed.sum()) * area, 3),
            "remaining_on_part": {
                "max_mm": round(float(excess.max()), 3),
                "mean_mm": round(float(excess.sum()) / cells, 4) if cells else 0.0,
                "volume_mm3": round(float(excess.sum()) * area, 3),
                "area_above_tolerance_mm2": round(float((excess > TOLERANCE).sum()) * area, 3),
                "worst": _locations(excess, self.x0, self.y0, self.resolution, self.height, spacing)},
            "remaining_outside_part": {"volume_mm3": round(float(waste.sum()) * area, 3),
                                       "area_mm2": round(float((waste > TOLERANCE).sum()) * area, 3),
                                       "note": "stock beside the part footprint (margin, offcuts, hole cores); not necessarily an error"},
            "gouges": {"max_depth_mm": round(float(gouge.max()), 3), "volume_mm3": round(float(gouge.sum()) * area, 3),
                       "area_mm2": round(float((gouge > 0).sum()) * area, 3),
                       "worst": _locations(gouge, self.x0, self.y0, self.resolution, self.graze, spacing, self.owner, names)},
        }
        for kind, key in (("rapid", "rapid_through_material"), ("engagement", "deeper_than_cutting_edge"), ("shank", "shank_collisions")):
            found = sorted(((index, entry) for (name, index), entry in self.hits.items() if name == kind),
                           key=lambda item: -item[1]["depth_mm"])
            result[key] = [{"operation": names[index], **entry} for index, entry in found[:MAX_REPORTS]]
        return result
