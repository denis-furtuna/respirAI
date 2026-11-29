"""respirAI enclosure v2: shape concepts for the right hand.

Three outer shapes around the same inside layout, built as smooth surfaces
(signed distance functions). This is a look-and-fit study, not a printable
model: walls, screws, clips and the split are only sketched.

Frame (mm)
    x  forward, from the wrist toward the fingertips; the chest piece axis is x = 0
    y  to the left, the thumb side of a right hand
    z  up, away from the chest; z = 0 is the face that lies on the chest

    python concepts.py --quick  checks that every part fits inside each shape (seconds)
    python concepts.py          builds the shapes and checks the fit on the real meshes
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from manifold3d import Manifold

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import case as v1  # noqa: E402  (geometry helpers only)

OUT = HERE / "out"
WALL = 2.0
EDGE = 0.7                       # mesh edge length of the smooth surfaces

# ---------------------------------------------------------------- measured --
HEAD_BIG_D, HEAD_BIG_T = 46.7, 5.4
HEAD_MID_D, HEAD_MID_T = 21.3, 8.2      # waist, 8.2 since the last measurement
HEAD_SMALL_D, HEAD_SMALL_T = 29.8, 6.1
STEM_D, STEM_L = 6.7, 34.8
MIC_D, MIC_T = 14.1, 1.0
XIAO_L, XIAO_W, XIAO_STACK = 21.3, 18.1, 27.0
BAT_L, BAT_W, BAT_T = 60.5, 50.0, 7.8
MAX_L, MAX_W, MAX_T = 18.5, 14.05, 2.9                  # MAX30102 board
MAX_SENSOR = (5.7, 3.3)                                 # the optical window
AD_L, AD_W, AD_T, AD_T_JACK = 35.6, 28.1, 2.7, 6.8      # AD8232; jack on a 28.1 edge
AD_JACK_OUT, AD_JACK_FROM_CORNER = 5.1, 11.0
SWITCH = (8.6, 4.4, 4.6)                # body: length, width, height without pins
SWITCH_PINS = 7.6                       # height with the pins and the side ears
SWITCH_KNOB = (2.0, 3.7, 3.5)           # slider: width, how far it sticks out, travel

# ---------------------------------------------------------------- assumed ---
STEM_EDGE_FROM_FACE = 7.4               # diaphragm face to the nearest edge of the stem (measured)
STEM_OFFSET = STEM_EDGE_FROM_FACE + STEM_D / 2 - HEAD_BIG_T   # stem axis above the back of the big head
CAPSULE_R = MIC_D / 2 + 1.2             # mic capsule outer radius
MIC_ROWS = 7.65                         # the mic's two pin rows, centre to centre (measured)
MIC_BACK = 22.5                         # board face to the end of the Dupont plugs (measured)
MIC_WIRE_BEND = 5.0                     # room for the wires to turn after the plugs

# ------------------------------------------------------------- the layout ---
Z_DIAPHRAGM = -(HEAD_BIG_T + 0.2)
Z_WAIST0 = -0.2
Z_SMALL0 = Z_WAIST0 + HEAD_MID_T
Z_SMALL1 = Z_SMALL0 + HEAD_SMALL_T
Z_STEM = Z_WAIST0 + STEM_OFFSET
X_TIP = HEAD_MID_D / 2 + STEM_L
Z_BAT0 = Z_SMALL1 + 1.4
Z_AD0 = Z_BAT0 + BAT_T + 1.0


def layout():
    """The parts inside, as simple solids, in their places. Same for every concept."""
    cube, cyl_x, cyl_z, union = v1.cube, v1.cyl_x, v1.cyl_z, v1.union
    p = {}
    p["chest piece"] = union([
        cyl_z(HEAD_BIG_D / 2, Z_DIAPHRAGM, Z_WAIST0),
        cyl_z(HEAD_MID_D / 2, Z_WAIST0 - 0.01, Z_SMALL0 + 0.01),
        cyl_z(HEAD_SMALL_D / 2, Z_SMALL0, Z_SMALL1),
        cyl_x(STEM_D / 2, 0, X_TIP, 0, Z_STEM),
    ])
    # felt-lined clamp ring around the waist, screwed to the base
    p["head clamp"] = cyl_z(HEAD_MID_D / 2 + 4.5, 2.0, Z_SMALL0 - 0.4) - cyl_z(HEAD_MID_D / 2 + 1.0, 1.0, Z_SMALL0)
    x_mic = X_TIP + 0.5
    p["mic capsule"] = cyl_x(CAPSULE_R, X_TIP - 9.0, x_mic + MIC_T + 1.0, 0, Z_STEM)
    xp = x_mic + MIC_T
    r = MIC_ROWS / 2
    p["mic plugs"] = union([cube(xp, x_mic + MIC_BACK, s * r - 1.3, s * r + 1.3, Z_STEM - 3.81, Z_STEM + 3.81) for s in (-1, 1)])
    p["mic wires"] = cube(x_mic + MIC_BACK, x_mic + MIC_BACK + MIC_WIRE_BEND, -r - 1.3, r + 1.3, Z_STEM - 3.81, Z_STEM + 3.81)
    p["battery"] = cube(-14.0, -14.0 + BAT_L, -BAT_W / 2, BAT_W / 2, Z_BAT0, Z_BAT0 + BAT_T)
    # AD8232 flat on top of the battery, jack out through the back wall
    ax0 = -9.0
    jy = AD_W / 2 - AD_JACK_FROM_CORNER
    p["AD8232"] = union([
        cube(ax0, ax0 + AD_L, -AD_W / 2, AD_W / 2, Z_AD0, Z_AD0 + AD_T),
        cube(ax0 - AD_JACK_OUT, ax0 + 9.0, jy - 3.2, jy + 3.2, Z_AD0 + AD_T - 0.01, Z_AD0 + AD_T_JACK),
    ])
    # XIAO on its side at the front, USB-C out through the front wall; its top
    # (USB, shield) faces left, the pins and Dupont plugs point to the right
    bx1 = 93.0
    bx0 = bx1 - XIAO_L
    zc = 12.6
    y_usb = 12.8
    yb = y_usb - 3.2
    p["XIAO"] = union([
        cube(bx0, bx1, yb - 1.6, yb, zc - XIAO_W / 2, zc + XIAO_W / 2),
        cube(bx1 + 1.4 - 7.35, bx1 + 1.4, yb - 0.01, y_usb, zc - 4.47, zc + 4.47),
    ])
    xm = (bx0 + bx1) / 2
    p["XIAO plugs"] = union([cube(xm - 8.9, xm + 8.9, y_usb - XIAO_STACK, yb - 1.6, zc + s * 7.62 - 1.3, zc + s * 7.62 + 1.3)
                             for s in (-1, 1)])
    p["power splices"] = cube(64.5, 71.5, -17.0, -7.0, 2.5, 8.5)
    ports = dict(usb=(bx1 + 1.4, yb + 1.6, zc), jack=(ax0 - AD_JACK_OUT, jy, Z_AD0 + AD_T + 2.0))
    return p, ports


# ----------------------------------------------------- signed distances -----
# negative inside, the usual convention; turned round for manifold3d
def ell(x, y, z, c, r):
    px, py, pz = (x - c[0]) / r[0], (y - c[1]) / r[1], (z - c[2]) / r[2]
    k0 = math.sqrt(px * px + py * py + pz * pz)
    k1 = math.sqrt((px / r[0]) ** 2 + (py / r[1]) ** 2 + (pz / r[2]) ** 2)
    return k0 * (k0 - 1.0) / k1 if k1 > 1e-9 else -min(r)


def cap(x, y, z, a, b, r):
    pa = (x - a[0], y - a[1], z - a[2])
    ba = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    h = max(0.0, min(1.0, (pa[0] * ba[0] + pa[1] * ba[1] + pa[2] * ba[2]) / (ba[0] ** 2 + ba[1] ** 2 + ba[2] ** 2)))
    return math.sqrt((pa[0] - ba[0] * h) ** 2 + (pa[1] - ba[1] * h) ** 2 + (pa[2] - ba[2] * h) ** 2) - r


def smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def super2(x, y, cx, cy, a, b, n):
    """Superellipse in plan (top view): n = 2 is an ellipse, higher n is boxier."""
    g = (abs(x - cx) / a) ** n + (abs(y - cy) / b) ** n
    return (g ** (1.0 / n) - 1.0) * min(a, b)


def hump(x, y, peak, x_peak, back, front, crown):
    """Height of the top: highest at x_peak, falling toward the wrist and the fingertips."""
    dx = x - x_peak
    return peak - (back if dx < 0 else front) * dx * dx - crown * y * y


def edge_round(x, back, front):
    """Rounding of the top edge: soft at the back under the palm, tighter at the front where the boards are."""
    t = min(1.0, max(0.0, (x - 40.0) / 35.0))
    return back + (front - back) * t


def concept_a(x, y, z):
    """Mouse: a hump under the palm, thumb groove left, two finger lanes on top, ring and little finger on the right."""
    plan = smin(super2(x, y, 12, 0, 43, 30, 3.2), super2(x, y, 60, -0.5, 38, 28, 4.2), 18)
    d = smax(plan, z - hump(x, y, 38.5, 14, 0.0058, 0.0016, 0.0046), edge_round(x, 9, 4.5))
    d = smax(d, -z, 3.5)
    d = smax(d, -ell(x, y, z, (34, 37.5, 16), (30, 9, 11)), 9)            # thumb
    d = smax(d, -ell(x, y, z, (40, -37.5, 18.5), (30, 9, 12)), 10)       # ring + little finger
    d = smax(d, -cap(x, y, z, (52, 14, 41.5), (108, 14, 32.5), 10), 4)  # index finger lane
    d = smax(d, -cap(x, y, z, (52, -6, 41.5), (108, -6, 32.5), 10), 4)  # middle finger lane
    return d


def concept_b(x, y, z):
    """Pebble: one smooth body, only a soft dip for the thumb and a pad for the index finger."""
    plan = smin(super2(x, y, 14, 0, 45, 31.5, 3.0), super2(x, y, 60, 0, 39, 28.5, 3.8), 26)
    d = smax(plan, z - hump(x, y, 39, 16, 0.0052, 0.0016, 0.0048), edge_round(x, 12, 5.5))
    d = smax(d, -z, 4.5)
    d = smax(d, -ell(x, y, z, (36, 38.5, 15), (32, 8, 13)), 14)          # soft thumb dip
    d = smax(d, -ell(x, y, z, (78, 13.5, 34.8), (14, 9.5, 8)), 5)          # index finger pad
    return d


def concept_c(x, y, z):
    """Sculpted grip: a ledge the thumb rests on, a wing for the little finger, deeper finger lanes."""
    plan = smin(super2(x, y, 12, 0, 43, 30, 3.2), super2(x, y, 60, -0.5, 38, 28, 4.2), 18)
    d = smax(plan, z - hump(x, y, 39.5, 12, 0.0058, 0.0015, 0.0044), edge_round(x, 8, 4.5))
    d = smin(d, ell(x, y, z, (32, 26, 3.0), (34, 14, 6.5)), 12)          # thumb ledge
    d = smin(d, ell(x, y, z, (36, -27, 3.0), (32, 12, 6.5)), 12)         # little-finger wing
    d = smax(d, -z, 3)
    d = smax(d, -ell(x, y, z, (34, 38.5, 20), (30, 9.5, 11)), 8)         # thumb groove above the ledge
    d = smax(d, -ell(x, y, z, (38, -38, 21.5), (30, 9.5, 12)), 9)        # ring finger groove above the wing
    d = smax(d, -cap(x, y, z, (50, 14, 43), (108, 14, 32.5), 10), 5)
    d = smax(d, -cap(x, y, z, (50, -6, 43), (108, -6, 32.5), 10), 5)
    return d


CONCEPTS = {
    "A": ("Mouse", concept_a),
    "B": ("Pebble", concept_b),
    "C": ("Sculpted grip", concept_c),
}
BOUNDS = [-45, -48, -0.5, 112, 48, 48]


def solid(f, level=0.0, edge=None):
    return Manifold.level_set(lambda x, y, z: -f(x, y, z), BOUNDS, edge or EDGE, level)


def surface_z(f, x, y):
    """Height of the top surface at (x, y)."""
    lo, hi = 0.0, 47.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(x, y, mid) < 0 else (lo, mid)
    return lo


def wall_x(f, y, z, sign):
    """Where the outer wall is along x at (y, z): sign +1 front, -1 back."""
    lo, hi = (40.0, 112.0) if sign > 0 else (-45.0, -10.0)
    inside_at_lo = f(lo, y, z) < 0
    for _ in range(40):
        mid = (lo + hi) / 2
        if (f(mid, y, z) < 0) == inside_at_lo:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def placed(key):
    """The layout plus the parts whose place depends on the shape (sensor, switch)."""
    f = CONCEPTS[key][1]
    parts, ports = layout()
    jx, jy, jz = ports["jack"]                  # AD8232: jack mouth 0.5 mm inside the back surface
    dx = wall_x(f, jy, jz, -1) + 0.5 - jx
    for n in ("AD8232",):
        parts[n] = parts[n].translate([dx, 0, 0])
    ports["jack"] = (jx + dx, jy, jz)
    ux, uy, uz = ports["usb"]                   # XIAO: USB-C socket 0.3 mm proud of the front surface
    dx = wall_x(f, uy, uz, 1) + 0.3 - ux
    for n in ("XIAO", "XIAO plugs"):
        parts[n] = parts[n].translate([dx, 0, 0])
    ports["usb"] = (ux + dx, uy, uz)
    sx, sy = 74.5, 12.0                         # MAX30102 sensor under the index finger pad
    top = surface_z(f, sx, sy)
    zt = top - WALL + 1.2                       # sensor 0.8 mm under the surface; the wall is thinned there
    tilt = math.degrees(math.atan2(surface_z(f, sx - 4, sy) - surface_z(f, sx + 4, sy), 8.0))   # follow the slope
    roll = math.degrees(math.atan2(surface_z(f, sx, sy + 4) - surface_z(f, sx, sy - 4), 8.0))
    board = v1.cube(-MAX_L / 2, MAX_L / 2, -MAX_W / 2, MAX_W / 2, -MAX_T, 0.0)
    parts["MAX30102"] = board.rotate([roll, 0, 0]).rotate([0, tilt, 0]).translate([sx, sy, zt])
    sw_y, sw_z = 3.0, 11.0                      # switch low in the middle of the back wall
    xb = max(wall_x(f, sw_y + s * SWITCH[0] / 2, sw_z + t * SWITCH[1] / 2, -1) for s in (-1, 1) for t in (-1, 1))
    parts["switch"] = v1.cube(xb + WALL + 0.9, xb + WALL + 0.9 + SWITCH_PINS, sw_y - SWITCH[0] / 2, sw_y + SWITCH[0] / 2,
                              sw_z - SWITCH[1] / 2, sw_z + SWITCH[1] / 2)
    ports.update(sensor=(sx, sy, top, zt, tilt, roll), switch=(xb, sw_y, sw_z))
    return parts, ports


def build(key, edge=None):
    name, f = CONCEPTS[key]
    parts, ports = placed(key)
    outer = solid(f, 0.0, edge)
    inner = solid(f, WALL, edge)

    sx, sy, top, zt, tilt, roll = ports["sensor"]
    window = v1.cube(-4.6, 4.6, -3.4, 3.4, -0.5, 6.0).rotate([roll, 0, 0]).rotate([0, tilt, 0]).translate([sx, sy, zt])
    xb, sw_y, sw_z = ports["switch"]
    half = (SWITCH_KNOB[0] + SWITCH_KNOB[2]) / 2 + 0.3
    slot = v1.cube(xb - 3, xb + WALL + 1.2, sw_y - half, sw_y + half, sw_z - 1.3, sw_z + 1.3)
    ux, uy, uz = ports["usb"]
    usb = v1.cube(ux - 6, ux + 6, uy - 1.9, uy + 1.9, uz - 4.8, uz + 4.8)
    jx, jy, jz = ports["jack"]
    jack_hole = v1.cyl_x(3.2, jx - 8, jx + 3, jy, jz)

    # ridge on the chest face over the stem and the microphone (sketched)
    ridge_profile = v1.disc(0, Z_STEM, CAPSULE_R + 2.2)
    ridge = Manifold.hull(v1.prism_x(v1.disc(0, Z_STEM, STEM_D / 2 + 3.2), HEAD_BIG_D / 2, HEAD_BIG_D / 2 + 0.1)
                          + v1.prism_x(ridge_profile, X_TIP - 12, X_TIP + 6))
    ridge += Manifold.hull(v1.prism_x(ridge_profile, X_TIP + 6, X_TIP + 6.1)
                           + v1.prism_x(v1.disc(0, Z_STEM + 4, 6.0), X_TIP + 24, X_TIP + 24.1))
    ridge = ridge.trim_by_plane([0, 0, -1], -0.5).trim_by_plane([0, 0, 1], Z_DIAPHRAGM + 0.7)

    body = outer - inner
    body = body + (ridge - v1.cyl_x(CAPSULE_R + 0.8, X_TIP - 9.5, X_TIP + 3.5, 0, Z_STEM)
                   - v1.cyl_x(STEM_D / 2 + 1.2, 0, X_TIP, 0, Z_STEM))
    body = body - window - slot - usb - jack_hole
    body = body - v1.cyl_z(HEAD_MID_D / 2 + 0.3, -1.0, 2.5)          # hole for the waist
    shell, base = body.split_by_plane([0, 0, 1], 8.0)
    return dict(key=key, name=name, f=f, outer=outer, inner=inner, base=base, shell=shell, parts=parts, ports=ports)


def quick_fit(key, margin=WALL):
    """Fast check: the worst corner of each part, in mm inside (-) or outside (+) the inner wall."""
    f = CONCEPTS[key][1]
    parts, ports = placed(key)
    res = {}
    for n, m in parts.items():
        v = np.asarray(m.to_mesh().vert_properties)[:, :3].astype(float)
        if n in ("XIAO",):            # the USB socket goes through the front wall on purpose
            v = v[v[:, 0] < ports["usb"][0] - 7.0]
        if n == "AD8232":             # so does the jack, through the back wall
            v = v[v[:, 0] > ports["jack"][0] + 6.0]
        if n == "switch":             # its slider goes through the back wall
            pass
        v = v[v[:, 2] > 2.0]
        if n == "chest piece":
            v = v[v[:, 0] > HEAD_MID_D / 2]
        if len(v):
            vals = [f(*p) for p in v]
            i = int(np.argmax(vals))
            res[n] = (vals[i] + margin, tuple(np.round(v[i], 1)))
    return res


def fit_report(c):
    """Volume of each part outside the inside of the shell, on the real meshes (should be ~0)."""
    out = {}
    for n, m in c["parts"].items():
        inside = m.trim_by_plane([0, 0, 1], 2.0)
        if n == "chest piece":
            inside = inside.trim_by_plane([1, 0, 0], HEAD_MID_D / 2 + 0.01)
        if n == "XIAO":
            inside = inside.trim_by_plane([-1, 0, 0], -(c["ports"]["usb"][0] - 7.0))
        if n == "AD8232":
            inside = inside.trim_by_plane([1, 0, 0], c["ports"]["jack"][0] + 6.0)
        if n == "MAX30102":           # its top sits 1.2 mm into the wall, which is thinned around the window
            inside = inside.translate([0, 0, -1.2])
        out[n] = (inside - c["inner"]).volume()
    return out


if __name__ == "__main__":
    if "--quick" in sys.argv:
        for k in CONCEPTS:
            print(k, CONCEPTS[k][0])
            for n, (d, p) in quick_fit(k).items():
                print(f"    {n:14s} {'ok ' if d <= 0 else 'OUT'} {d:+6.1f} mm at {p}")
        sys.exit()
    for k in CONCEPTS:
        c = build(k)
        bb = c["outer"].bounding_box()
        print(f"{k} {c['name']}: {bb[3] - bb[0]:.0f} x {bb[4] - bb[1]:.0f} x {bb[5]:.0f} mm")
        for n, v in fit_report(c).items():
            print(f"    {n:14s} outside the inner wall: {v:8.1f} mm3")
