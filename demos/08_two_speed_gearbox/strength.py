"""Rough hand check of the three gear pairs (after ISO 6336 / Niemann) and of the countershaft bearing loads. N, mm, MPa.

An estimate with assumed factors, not a proof of strength. Runs without FreeCAD: python strength.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gears import Gear  # noqa: E402

P, n1 = 11000.0, 1500.0
T1 = P / (2 * math.pi * n1 / 60)          # Nm
T2 = T1 * 53 / 25
pairs = [("1A/2A", 25, 53, T1, 25), ("2B/3A (1. Gang)", 31, 47, T2, 30), ("2C/3B (2. Gang)", 49, 29, T2, 25)]
KA, KV, KFb, KHb, KHa = 1.25, 1.10, 1.25, 1.25, 1.10
result = []
for name, z1, z2, T, b in pairs:
    g1, g2 = Gear(z1, backlash=0), Gear(z2, backlash=0)
    a = g1.r + g2.r
    alpha = g1.at
    beta_b = math.asin(math.sin(g1.beta) * math.cos(math.radians(20)))
    Ft = 2000 * T / (2 * g1.r)
    path = math.sqrt(g1.ra ** 2 - g1.rb ** 2) + math.sqrt(g2.ra ** 2 - g2.rb ** 2) - a * math.sin(alpha)
    eps_a = path / (math.pi * g1.mt * math.cos(alpha))
    eps_b = b * math.sin(g1.beta) / (math.pi * g1.mn)
    # flank pressure
    ZH = math.sqrt(2 * math.cos(beta_b) / (math.cos(alpha) ** 2 * math.tan(alpha)))
    Ze = math.sqrt(1 / max(1.0, eps_a)) if eps_b >= 1 else math.sqrt((4 - eps_a) / 3 * (1 - eps_b) + eps_b / eps_a)
    Zb = math.sqrt(math.cos(g1.beta))
    u = max(z2, z1) / min(z2, z1)
    d_small = 2 * min(g1.r, g2.r)
    sH0 = ZH * 189.8 * Ze * Zb * math.sqrt(Ft / (b * d_small) * (u + 1) / u)
    sH = sH0 * math.sqrt(KA * KV * KHb * KHa)
    # tooth root (Niemann tables, approximate)
    zv = [z / math.cos(g1.beta) ** 3 for z in (z1, z2)]
    Yeps = 0.25 + 0.75 / eps_a
    Ybeta = max(0.75, 1 - min(eps_b, 1) * math.degrees(g1.beta) / 120)
    rows = []
    for z, v in zip((z1, z2), zv):
        yfs = 4.28 if v < 30 else 4.10 if v < 40 else 4.00      # Y_Fa*Y_Sa at the tip, no profile shift
        sF0 = Ft / (b * g1.mn) * yfs * Yeps * Ybeta
        sF = sF0 * KA * KV * KFb
        rows.append((z, v, sF0, sF, 860 * 0.9 * 0.7 / sF))
    result.append((name, Ft, eps_a, eps_b, sH0, sH, 1500 * 0.9 / sH, rows))

for name, Ft, ea, eb, sH0, sH, SH, rows in result:
    print(f"{name}: Ft={Ft:.0f} N  eps_a={ea:.2f} eps_b={eb:.2f}  sigma_H0={sH0:.0f} sigma_H={sH:.0f} MPa  S_H={SH:.2f}")
    for z, v, s0, s, S in rows:
        print(f"    z={z} zv={v:.1f}: sigma_F0={s0:.0f} sigma_F={s:.0f} MPa  S_F={S:.2f}")


# bearing loads: shaft with point loads (x, Fy, Fz, moment_y, moment_z) on two supports
def supports(loads, xa, xb):
    L = xb - xa
    Ry = Rz = Sy = Sz = 0.0
    for x, Fy, Fz, My, Mz in loads:
        # moment balance about A: sum((x-xa)*F + M) + L*R_B = 0
        by = -((x - xa) * Fy + Mz) / L
        bz = -((x - xa) * Fz - My) / L
        Sy += by
        Sz += bz
        Ry += -Fy - by
        Rz += -Fz - bz
    return math.hypot(Ry, Rz), math.hypot(Sy, Sz)


def gear_load(x, z, T, side, sense, hand):
    """Force on the countershaft gear at x; `side` +1 = mesh at +Z of the countershaft. sense/hand set the signs."""
    g = Gear(z, backlash=0)
    Ft = 2000 * T / (2 * g.r)
    Fr, Fa = Ft * math.tan(g.at), Ft * math.tan(g.beta)
    Fa *= sense * hand
    # mesh point at (0, 0, +r): tangential along Y, radial towards the axis (-Z), axial along X
    return (x, sense * Ft, -Fr, Fa * g.r, 0.0), Fa


for label, z_out, x_out, T_out in [("1. Gang", 31, 136.0, T2), ("2. Gang", 49, 55.0, T2)]:
    worst = [0, 0, 0]
    for sense in (1, -1):
        l1, fa1 = gear_load(0.0, 53, T2, 1, sense, 1)
        l2, fa2 = gear_load(x_out, z_out, T_out, 1, -sense, 1)
        A, Bq = supports([l1, l2], -39.5, 180.5)
        Fa = abs(fa1 + fa2)
        worst = [max(worst[0], A), max(worst[1], Bq), max(worst[2], Fa)]
    print(f"Vorgelege {label}: Fr_links={worst[0]:.0f} N  Fr_rechts={worst[1]:.0f} N  Fa_netto={worst[2]:.0f} N")


# bearing life L10h from the load rating C (N); catalogue values as commonly listed, check them for the part you buy
def life_h(C, P, rpm, exponent=3.0):
    return (C / P) ** exponent * 1e6 / (60 * rpm)


def combined(first, second):
    return 1 / (0.4 / first + 0.6 / second)       # time shares of 1st and 2nd speed


# pilot bearing between input and output shaft: reaction from the idler gear and the relative speed
for name, C, exponent in (("Rillenkugellager 6002", 5600, 3.0), ("Nadelkranz 22x30x13", 18000, 10 / 3)):
    hours = combined(life_h(C, 1530, 1500 - 466.7, exponent), life_h(C, 2180, 1500 - 1195.5, exponent))
    print(f"Pilotlager {name}: L10h = {hours:.0f} h (gefordert 15000 h)")
