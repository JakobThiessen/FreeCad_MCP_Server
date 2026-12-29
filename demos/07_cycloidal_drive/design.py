"""Dimensions of the 19:1 cycloidal drive and the geometry that follows from them. All lengths in mm.

Assembly axis = Z, z = 0 is the mounting face of the motor. Every part is modelled with its own lowest face at z = 0; ``STACK``
says how far it is moved up in the assembly.
"""
from math import cos, hypot, pi, radians, sin

RING_PINS, PIN_CIRCLE, PIN_RADIUS = 20, 40.0, 3.0   # housing pins: number, radius of their circle, radius
ECCENTRICITY = 1.25
RATIO = RING_PINS - 1                               # one lobe less than pins: 19 motor turns = 1 output turn, reversed
CLEARANCE = 0.05                                    # the disc profile is cut back by this much all around
OUT_PINS, OUT_CIRCLE, OUT_RADIUS = 6, 26.0, 4.0     # output pins
OUT_HOLE = 2 * OUT_RADIUS + 2 * ECCENTRICITY + 2 * CLEARANCE   # holes in the discs: 10.6

WASHER = (73.8, 61.0, 0.8)   # thrust washers beside the discs: outer (guided by the housing pins), inner (clear of the output pins), thickness

STACK = {"Plate": 0.0, "Shaft": 2.5, "Ring": 16.0, "DiscA": 17.0, "DiscB": 27.0, "Cover": 36.0, "Carrier": 36.5,
         "Retainer": 71.0, "SpacerOuter": 56.0, "SpacerInner": 56.0}


def disc_point(t, offset):
    """Point of the disc edge: path of a housing pin seen from the disc, moved inwards by pin radius plus clearance."""
    n = RING_PINS
    x, y = PIN_CIRCLE * cos(t) - ECCENTRICITY * cos(n * t), PIN_CIRCLE * sin(t) - ECCENTRICITY * sin(n * t)
    dx, dy = -PIN_CIRCLE * sin(t) + ECCENTRICITY * n * sin(n * t), PIN_CIRCLE * cos(t) - ECCENTRICITY * n * cos(n * t)
    length = hypot(dx, dy)
    return x - dy / length * offset, y + dx / length * offset


def disc_profile(points_per_lobe=40):
    """Closed list of points of the disc edge (the last point repeats the first)."""
    count = points_per_lobe * RATIO
    points = [[round(value, 6) for value in disc_point(2 * pi * i / count, PIN_RADIUS + CLEARANCE)] for i in range(count)]
    return points + [points[0]]


def pose(motor_angle):
    """Assembly poses (x, y, rotation about Z in degrees) of the moving parts at a motor angle in degrees."""
    x, y = ECCENTRICITY * cos(radians(motor_angle)), ECCENTRICITY * sin(radians(motor_angle))
    slow = -motor_angle / RATIO
    # disc B sits on the opposite eccentric; the same part fits when it is turned by exactly half a turn
    return {"Shaft": (0.0, 0.0, motor_angle), "DiscA": (x, y, slow), "DiscB": (-x, -y, slow + 180), "Carrier": (0.0, 0.0, slow)}
