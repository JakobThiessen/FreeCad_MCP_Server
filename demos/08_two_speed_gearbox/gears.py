"""Involute tooth geometry (external gear, no profile shift) with a circular root fillet."""
import math

inv = lambda a: math.tan(a) - a


class Gear:
    def __init__(self, z, mn=2.5, beta=15.0, alpha_n=20.0, backlash=0.06, rho_f=0.38):
        self.z, self.mn, self.beta = z, mn, math.radians(beta)
        self.mt = mn / math.cos(self.beta)
        self.at = math.atan(math.tan(math.radians(alpha_n)) / math.cos(self.beta))
        self.r = z * self.mt / 2
        self.rb = self.r * math.cos(self.at)
        self.ra = self.r + mn
        self.rf = self.r - 1.25 * mn
        self.rho = rho_f * mn
        self.half0 = math.pi / (2 * z) - (backlash / 2) / (2 * self.r) + inv(self.at)

    def half(self, radius):
        """Half tooth angle at a radius (involute; radial below the base circle)."""
        return self.half0 - inv(math.acos(min(1.0, self.rb / max(radius, self.rb))))

    def flank(self, n):
        """Upper flank from root to tip as [(radius, half angle)], including the fillet onto the root circle."""
        rs = max(self.rb, self.rf)
        dense = [self.rf + (rs - self.rf) * i / 20 for i in range(20)]
        dense += [rs + (self.ra - rs) * (i / 200) ** 1.6 for i in range(201)]
        pts = [(rad * math.cos(self.half(rad)), rad * math.sin(self.half(rad)), rad) for rad in dense]
        rc = self.rf + self.rho

        def nearest(phi):
            cx, cy = rc * math.cos(phi), rc * math.sin(phi)
            return min((math.hypot(x - cx, y - cy), i) for i, (x, y, _) in enumerate(pts))

        lo, hi = self.half(self.rf), self.half(self.rf) + 2 * self.rho / self.rf + 0.2
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if nearest(mid)[0] < self.rho else (lo, mid)
        phi, index = hi, nearest(hi)[1]
        tx, ty, tr = pts[index]
        cx, cy = rc * math.cos(phi), rc * math.sin(phi)
        a0 = math.atan2(cy - self.rf * math.sin(phi), cx - self.rf * math.cos(phi)) + math.pi  # towards root
        a0 = math.atan2(self.rf * math.sin(phi) - cy, self.rf * math.cos(phi) - cx)
        a1 = math.atan2(ty - cy, tx - cx)
        turn = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        fillet = []
        for i in range(5):
            a = a0 + turn * i / 4
            x, y = cx + self.rho * math.cos(a), cy + self.rho * math.sin(a)
            fillet.append((math.hypot(x, y), math.atan2(y, x)))
        upper = [(tr + (self.ra - tr) * i / n, self.half(tr + (self.ra - tr) * i / n)) for i in range(1, n + 1)]
        return fillet + upper

    def tooth(self, n=7, embed=0.6):
        """Closed (x, y) outline of one tooth centred on +X, base sunk `embed` mm into the root cylinder."""
        flank = self.flank(n)
        base = flank[0]
        outline = [(self.rf - embed, -base[1])]
        outline += [(rad, -h) for rad, h in flank]
        outline += [(self.ra, 0.0)]
        outline += [(rad, h) for rad, h in reversed(flank)]
        outline += [(self.rf - embed, base[1])]
        return [(rad * math.cos(a), rad * math.sin(a)) for rad, a in outline]
