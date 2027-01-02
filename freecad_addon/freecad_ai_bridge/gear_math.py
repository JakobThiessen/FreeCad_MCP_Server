"""Involute cylindrical gear calculations. Pure Python (no FreeCAD), lengths in mm, angles in degrees at the interface.

Profile: involute flanks and the root curve that the rounded tip of a rack tool really generates (a trochoid), so that
undercut of small tooth numbers appears in the model instead of material that would jam in the mate.

The strength figures are a simplified calculation in the manner of DIN 3990 / ISO 6336 with an overall load factor. They
are estimates to compare designs, not a proof of load capacity.
"""

import math

# typical endurance values sigma_F_lim / sigma_H_lim in N/mm^2 (medium quality), density-free; check the data sheet
MATERIALS = {
    "16MnCr5_case_hardened": (430.0, 1470.0),
    "42CrMo4_quenched_tempered": (290.0, 750.0),
    "C45_normalized": (200.0, 550.0),
    "GJS600": (220.0, 600.0),
}
ELASTICITY_FACTOR_STEEL = 189.8  # sqrt(N/mm^2)


class GearError(ValueError):
    """Geometry that cannot exist."""


def inv(angle):
    return math.tan(angle) - angle


def inv_inverse(value):
    """Angle (rad) whose involute function is value >= 0."""
    if value < 0:
        raise GearError("these values give a negative working pressure angle: increase profile shift or centre distance")
    angle = min(1.4, (3 * value) ** (1 / 3)) if value > 0 else 0.0
    for _ in range(60):
        slope = math.tan(angle) ** 2
        if slope < 1e-15:
            break
        step = (inv(angle) - value) / slope
        angle = min(1.5, max(1e-9, angle - step))
        if abs(step) < 1e-14:
            break
    return angle


class Gear:
    """One cylindrical gear. module is the normal module, x the profile shift coefficient, backlash the reduction of the
    tooth thickness on the reference circle (transverse, mm). internal: a ring gear (teeth point inward)."""

    def __init__(self, module, teeth, pressure_angle=20.0, helix_angle=0.0, x=0.0, backlash=0.0, clearance=0.25,
                 addendum=1.0, root_radius=0.38, internal=False, tip_shortening=0.0):
        if not module > 0:
            raise GearError("module must be positive")
        if int(teeth) != teeth or teeth < 5:
            raise GearError("teeth must be a whole number of at least 5")
        if not -45 <= helix_angle <= 45:
            raise GearError("helix_angle must be within -45..45 degrees")
        if not 10 <= pressure_angle <= 35:
            raise GearError("pressure_angle must be within 10..35 degrees")
        if not -1.0 <= x <= 1.0:
            raise GearError("profile shift x must be within -1..1")
        if internal and x:
            raise GearError("profile shift of internal gears is not supported")
        self.mn, self.z, self.x, self.internal = float(module), int(teeth), float(x), bool(internal)
        self.alpha_n = math.radians(pressure_angle)
        self.beta = math.radians(helix_angle)  # signed: positive = right hand
        self.mt = self.mn / math.cos(self.beta)
        self.alpha_t = math.atan(math.tan(self.alpha_n) / math.cos(self.beta))
        self.beta_b = math.asin(math.sin(self.beta) * math.cos(self.alpha_n))
        self.d = self.mt * self.z
        self.r = self.d / 2
        self.rb = self.r * math.cos(self.alpha_t)
        self.pitch_t = math.pi * self.mt
        self.backlash = float(backlash)
        # transverse tooth thickness on the reference circle
        self.s = self.pitch_t / 2 + (0 if internal else 2 * self.x * self.mn * math.tan(self.alpha_t)) - self.backlash
        if self.s <= 0:
            raise GearError("backlash is larger than the tooth thickness")
        self.ha = self.mn * (addendum + (0 if internal else self.x)) - tip_shortening
        self.hf = self.mn * (addendum + clearance - (0 if internal else self.x))
        self.rho = root_radius * self.mn
        self.warnings = []
        if internal:
            self.ra = self.r - self.ha
            self.rf = self.r + self.hf
            if self.ra < self.rb:
                self.ra = self.rb
                self.warnings.append("The ring's tip circle would lie inside its base circle; the teeth were shortened to the "
                                     "base circle. Use more teeth (34 or more at 20 degrees).")
        else:
            self.ra = self.r + self.ha
            self.rf = self.r - self.hf
            if self.rf <= 0.5 * self.mn:
                raise GearError("the root circle is too small: use more teeth or less negative profile shift")
        self._flank = None
        self.undercut = False
        self.form_radius = None

    # half angle of the involute tooth (external) or involute space (internal) at a radius >= rb
    def _half0(self):
        width = self.s if not self.internal else self.pitch_t - self.s
        return width / (2 * self.r) + inv(self.alpha_t)

    def half_angle(self, radius):
        return self._half0() - inv(math.acos(min(1.0, self.rb / max(radius, self.rb))))

    def tip_thickness(self):
        """Transverse arc thickness of the tooth at the tip circle."""
        if self.internal:
            return 2 * self.ra * (math.pi / self.z - self.half_angle(self.ra))
        return 2 * self.ra * self.half_angle(self.ra)

    def _trochoid(self, samples=160):
        """[(radius, half angle of the tooth)] of the root curve, from the root circle outwards."""
        m, alpha = self.mt, self.alpha_t
        space = self.pitch_t - self.s  # tool tooth width on the rolling line
        depth = self.hf  # tool tip below the reference circle
        rho = min(self.rho, 0.95 * max(0.0, (space / 2 - depth * math.tan(alpha))) * math.cos(alpha) / (1 - math.sin(alpha)))
        rho = max(rho, 0.02 * self.mn)
        dc = max(depth - rho, 0.05 * m)
        rho = depth - dc
        u = space / 2 - dc * math.tan(alpha) - rho / math.cos(alpha)
        u = max(u, 0.0)
        start = -u / self.r
        end = (dc / math.tan(alpha) - u) / self.r
        points = []
        for i in range(samples + 1):
            theta = start + (end - start) * i / samples
            cx, cy = self.r - dc, u + self.r * theta
            nx, ny = cx - self.r, cy
            norm = math.hypot(nx, ny)
            px, py = cx + rho * nx / norm, cy + rho * ny / norm
            radius = math.hypot(px, py)
            angle = math.atan2(py, px) - theta  # from the centre of the tooth space
            points.append((radius, math.pi / self.z - angle))
        return points

    def flank(self, involute_points=16):
        """One flank as (root curve, involute), each a list of (radius, half angle from the tooth axis), root to tip.

        For an internal gear the values describe the cutter that forms the tooth space."""
        if self._flank is not None:
            return self._flank
        if self.internal:
            low = max(self.ra, self.rb)
            curve = []
            if self.ra < low:
                curve = [(self.ra, self.half_angle(low))]
            invo = self._involute(low, self.rf, involute_points)
            self.form_radius = low
            self._flank = (curve, invo)
            return self._flank
        root = self._trochoid()
        curve, below, join = [], False, None
        for radius, half in root:
            if radius >= self.rb:
                involute = self.half_angle(radius)
                if half < involute - 1e-7:
                    below = True
                elif below:
                    join = radius
                    break
            if curve and radius <= curve[-1][0]:
                continue
            curve.append((radius, half))
        if join is None:
            join = curve[-1][0]
            if below:  # the tool tip never comes back to the involute
                raise GearError("undercut removes the whole involute flank: use more teeth or more profile shift")
        self.undercut = below
        if join >= self.ra - 1e-6:
            raise GearError("no involute flank is left below the tip circle")
        join = max(join, self.rb)
        curve = [p for p in curve if p[0] < join - 1e-9] + [(join, self.half_angle(join))]
        self.form_radius = join
        self._flank = (curve, self._involute(join, self.ra, involute_points))
        return self._flank

    def _involute(self, low, high, count):
        # denser near the base circle, where the involute bends most
        return [(low + (high - low) * (i / count) ** 1.5, self.half_angle(low + (high - low) * (i / count) ** 1.5))
                for i in range(count + 1)]

    # ---- manufacturing measures (external gears) ----
    def span(self):
        """Base tangent length over k teeth: (k, W in mm). None for internal gears."""
        if self.internal:
            return None
        virtual = self.z * inv(self.alpha_t) / inv(self.alpha_n)
        k = max(2, int(round(virtual * self.alpha_n / math.pi + 0.5 + 2 * self.x * math.tan(self.alpha_n) / math.pi)))
        w = self.mn * math.cos(self.alpha_n) * ((k - 0.5) * math.pi + self.z * inv(self.alpha_t)) \
            + 2 * self.x * self.mn * math.sin(self.alpha_n) \
            - self.backlash * math.cos(self.beta) * math.cos(self.alpha_n)
        return k, w

    def over_pins(self, pin_diameter=None):
        """Measure over two balls in opposite gaps: (ball diameter, M, radius of the ball centre). None for internal gears."""
        if self.internal:
            return None
        pin = pin_diameter or round(1.75 * self.mn, 3)
        value = inv(self.alpha_t) + pin / (2 * self.rb * math.cos(self.beta_b)) - self.backlash / self.d \
            - (math.pi - 4 * self.x * math.tan(self.alpha_n)) / (2 * self.z)
        alpha_k = inv_inverse(value)
        dk = 2 * self.rb / math.cos(alpha_k)
        m = dk + pin if self.z % 2 == 0 else dk * math.cos(math.pi / (2 * self.z)) + pin
        return pin, m, dk / 2

    def data(self):
        """Nominal data of the gear."""
        self.flank()
        tip = self.tip_thickness()
        warnings = list(self.warnings)
        if self.undercut:
            warnings.append(f"Undercut: {self.z} teeth with x = {self.x:g} cuts into the flank; use profile shift of about "
                            f"{self.minimum_shift():.2f} or more.")
        if not self.internal and tip < 0.2 * self.mn:
            warnings.append(f"Pointed teeth: only {tip:.2f} mm thick at the tip; reduce profile shift.")
        if not self.internal and tip <= 0:
            raise GearError("the teeth are pointed below the tip circle: reduce profile shift")
        result = {"module": self.mn, "teeth": self.z, "internal": self.internal,
                  "pressure_angle": math.degrees(self.alpha_n), "helix_angle": math.degrees(self.beta), "profile_shift": self.x,
                  "transverse_module": self.mt, "pitch_diameter": self.d, "base_diameter": 2 * self.rb,
                  "tip_diameter": 2 * self.ra, "root_diameter": 2 * self.rf, "tooth_thickness_transverse": self.s,
                  "tip_thickness": tip, "undercut": self.undercut, "backlash_reduction": self.backlash}
        if not self.internal:
            k, w = self.span()
            pin, measure, _radius = self.over_pins()
            result.update(span_teeth=k, span_measure=w, ball_diameter=pin, measure_over_balls=measure)
        result = {key: round(value, 5) if isinstance(value, float) else value for key, value in result.items()}
        result["warnings"] = warnings
        return result

    def minimum_shift(self):
        """Smallest profile shift without undercut (rack tool with addendum 1)."""
        return 1.0 - self.z * math.sin(self.alpha_t) ** 2 / (2 * math.cos(self.beta))


def pair(module, teeth1, teeth2, pressure_angle=20.0, helix_angle=0.0, x1=None, x2=None, centre_distance=None,
         backlash=0.0, internal=False, clearance=0.25, root_radius=0.38):
    """A meshing pair. teeth2 is the ring gear if internal. Give the profile shifts, or the centre distance (x1 then
    optional). backlash is the total circumferential backlash, split between the two gears. Returns (gear1, gear2, data)."""
    beta = math.radians(helix_angle)
    mt = module / math.cos(beta)
    alpha_t = math.atan(math.tan(math.radians(pressure_angle)) / math.cos(beta))
    tan_n = math.tan(math.radians(pressure_angle))
    warnings = []
    if internal:
        if teeth2 - teeth1 < 10:
            raise GearError("an internal pair needs at least 10 teeth difference (tip interference)")
        if x1 or x2:
            raise GearError("profile shift of internal pairs is not supported")
        a = mt * (teeth2 - teeth1) / 2
        if centre_distance is not None and abs(centre_distance - a) > 1e-3:
            raise GearError(f"an internal pair without profile shift has the centre distance {a:.4f} mm")
        x1 = x2 = 0.0
        alpha_w, shortening, a0 = alpha_t, 0.0, a
    else:
        total = teeth1 + teeth2
        a0 = mt * total / 2
        if centre_distance is not None:
            ratio = a0 * math.cos(alpha_t) / centre_distance
            if not 0 < ratio <= 1:
                raise GearError(f"centre distance {centre_distance:g} mm is too small; the reference distance is {a0:.4f} mm")
            alpha_w = math.acos(ratio)
            sum_x = (inv(alpha_w) - inv(alpha_t)) * total / (2 * tan_n)
            if x1 is None and x2 is None:
                x1 = sum_x * teeth2 / total  # the pinion gets the larger share
                x2 = sum_x - x1
            elif x1 is None:
                x1 = sum_x - x2
            elif x2 is None:
                x2 = sum_x - x1
            elif abs(x1 + x2 - sum_x) > 1e-4:
                raise GearError(f"x1 + x2 must be {sum_x:.4f} for this centre distance")
            if not -1 <= x1 <= 1 or not -1 <= x2 <= 1:
                raise GearError(f"this centre distance needs x1 + x2 = {sum_x:.3f}; change teeth, module or helix angle")
            a = centre_distance
        else:
            x1, x2 = x1 or 0.0, x2 or 0.0
            value = inv(alpha_t) + 2 * tan_n * (x1 + x2) / total
            alpha_w = inv_inverse(value) if abs(x1 + x2) > 1e-12 else alpha_t
            a = a0 * math.cos(alpha_t) / math.cos(alpha_w)
        shortening = max(0.0, (x1 + x2) * module - (a - a0))
    common = dict(module=module, pressure_angle=pressure_angle, backlash=backlash / 2, clearance=clearance,
                  root_radius=root_radius)
    first = Gear(teeth=teeth1, helix_angle=helix_angle, x=x1, tip_shortening=shortening, **common)
    # external gears of a helical pair have opposite hands; a ring has the same hand as its pinion
    second = Gear(teeth=teeth2, helix_angle=helix_angle if internal else -helix_angle, x=x2, tip_shortening=shortening,
                  internal=internal, **common)
    ring_shortening = shortening
    if internal:
        # the ring's tip must not reach into the pinion's root curve (involute interference): shorten the ring teeth
        first.flank()
        reach = a * math.sin(alpha_w) + math.sqrt(max(0.0, first.form_radius ** 2 - first.rb ** 2))
        smallest = math.hypot(second.rb, reach) + 0.02 * module
        if second.ra < smallest:
            ring_shortening = smallest - second.ra
            if smallest > second.r - 0.4 * module:
                raise GearError("this internal pair interferes: use a pinion with more teeth")
            second = Gear(teeth=teeth2, helix_angle=helix_angle, internal=True, tip_shortening=ring_shortening, **common)
            warnings.append(f"The ring's teeth are {ring_shortening:.2f} mm shorter than standard to avoid interference with "
                            "the pinion.")
    base_pitch = math.pi * mt * math.cos(alpha_t)
    path1 = math.sqrt(first.ra ** 2 - first.rb ** 2)
    if internal:
        path = path1 - math.sqrt(second.ra ** 2 - second.rb ** 2) + a * math.sin(alpha_w)
    else:
        path = path1 + math.sqrt(second.ra ** 2 - second.rb ** 2) - a * math.sin(alpha_w)
    contact = path / base_pitch
    return first, second, {"centre_distance": a, "reference_centre_distance": a0,
                           "working_pressure_angle": math.degrees(alpha_w), "x1": x1, "x2": x2,
                           "tip_shortening": shortening,
                           "tip_shortening_ring": ring_shortening if internal else None, "transverse_contact_ratio": contact, "ratio": teeth2 / teeth1,
                           "backlash_circumferential": backlash, "warnings": warnings}


def overlap_ratio(module, helix_angle, width):
    return width * abs(math.sin(math.radians(helix_angle))) / (math.pi * module)


def forces(torque_nm, gear, working_angle_deg=None, working_diameter=None):
    """Tooth forces in N from the torque on this gear."""
    diameter = working_diameter or gear.d
    ft = 2000.0 * torque_nm / diameter
    alpha = math.radians(working_angle_deg) if working_angle_deg else gear.alpha_t
    return {"tangential": ft, "radial": ft * math.tan(alpha), "axial": ft * abs(math.tan(gear.beta))}


def strength(first, second, mesh, torque1_nm, width, material1, material2, load_factor=1.5):
    """Estimated safety factors for tooth root and flank of an external pair."""
    if first.internal or second.internal:
        raise GearError("the strength estimate covers external pairs only")
    for name in (material1, material2):
        if name not in MATERIALS:
            raise GearError(f"material must be one of {', '.join(MATERIALS)}")
    alpha_w = math.radians(mesh["working_pressure_angle"])
    contact = mesh["transverse_contact_ratio"]
    overlap = overlap_ratio(first.mn, math.degrees(first.beta), width)
    force = forces(torque1_nm, first)
    ft = force["tangential"]
    ratio = second.z / first.z
    zone = math.sqrt(2 * math.cos(first.beta_b) / (math.cos(first.alpha_t) ** 2 * math.tan(alpha_w)))
    if overlap < 1:
        z_contact = math.sqrt(max(0.0, (4 - contact) / 3 * (1 - overlap) + overlap / contact))
    else:
        z_contact = math.sqrt(1 / contact)
    sigma_h = zone * ELASTICITY_FACTOR_STEEL * z_contact * math.sqrt(math.cos(first.beta)) * math.sqrt(
        ft / (width * first.d) * (ratio + 1) / ratio * load_factor)
    y_contact = 0.25 + 0.75 / contact
    y_helix = max(0.75, 1 - min(overlap, 1.0) * min(abs(math.degrees(first.beta)), 30) / 120)
    result = {"tooth_forces_N": {k: round(v, 1) for k, v in force.items()}, "load_factor": load_factor,
              "flank_stress_N_mm2": round(sigma_h, 1), "overlap_ratio": round(overlap, 4), "gears": []}
    for gear, material in ((first, material1), (second, material2)):
        virtual = gear.z / math.cos(gear.beta) ** 3
        y_form = 3.47 + 13.2 / virtual - 27.9 * gear.x / virtual + 0.092 * gear.x ** 2
        sigma_f = ft / (width * gear.mn) * y_form * y_contact * y_helix * load_factor
        root_limit, flank_limit = MATERIALS[material]
        result["gears"].append({"teeth": gear.z, "material": material, "root_stress_N_mm2": round(sigma_f, 1),
                                "root_safety": round(2 * root_limit / sigma_f, 2),
                                "flank_safety": round(flank_limit / sigma_h, 2)})
    result["note"] = ("Estimate in the manner of DIN 3990 with one overall load factor and typical material values; "
                      "not a verification of load capacity.")
    return result
