"""respirAI enclosure v2: "bar of soap" shape concepts for the right hand.

Held from above like a bar of soap: the long side lies across the palm, the
thumb on the near long side, the index, middle, ring and little finger curled
over the far long side. The chest piece is at the index-finger end; the
MAX30102 sits in the far side under the index finger; every port (USB-C,
ECG jack, switch) is on the little-finger end.

Frame (mm)
    x  along the long side, from the index-finger end toward the little-finger end;
       the chest piece axis is x = 0 and the stem points to +x
    y  across: + toward the fingertips (far side), - toward the thumb (near side)
    z  up, away from the chest; z = 0 is the face that lies on the chest

    python soap.py --quick     checks that every part fits inside each shape (seconds)
"""

from __future__ import annotations

import math
import sys

import numpy as np
from manifold3d import Manifold

import concepts as K
from concepts import (AD_JACK_FROM_CORNER, AD_JACK_OUT, AD_L, AD_T, AD_T_JACK, AD_W, BAT_L, BAT_T, BAT_W,
                      CAPSULE_R, MAX_L, MAX_T, MAX_W, STEM_D, SWITCH, SWITCH_KNOB, SWITCH_PINS, WALL, X_TIP,
                      XIAO_L, XIAO_STACK, XIAO_W, Z_DIAPHRAGM, Z_STEM, cap, ell, smax, smin, super2, v1)

OUT = K.OUT
EDGE = K.EDGE
Z_BAT0 = K.Z_SMALL1 + 1.4
XIAO_PCB, USB_W, USB_H, USB_OUT = 1.9, 9.0, 3.3, 1.7   # measured

# where the ports and the sensor go; x of the end walls comes from each shape
SENSOR_X, SENSOR_Z = 0.0, 10.5          # MAX30102 sensor centre on the far side, under the index finger
USB_Y = -18.0                          # USB-C socket centre, near side of the end wall
SWITCH_Y, SWITCH_Z = 16.0, 8.0         # switch, far side of the end wall, low
Z_AD0 = 21.5                           # AD8232 board, above the XIAO, jack through the end wall


def layout():
    """Parts whose place does not depend on the shape."""
    cube, cyl_x, union = v1.cube, v1.cyl_x, v1.union
    base, _ = K.layout()
    p = {n: base[n] for n in ("chest piece", "head clamp", "mic capsule", "mic plugs", "mic wires")}
    p["battery"] = cube(-14.0, -14.0 + BAT_L, -BAT_W / 2 + 0.8, BAT_W / 2 + 0.8, Z_BAT0, Z_BAT0 + BAT_T)
    p["power splices"] = cube(50.0, 60.0, 12.0, 22.0, 2.5, 8.5)
    return p


def end_parts(x_end):
    """Parts placed from the inside of the little-finger end wall (x_end = outer surface)."""
    cube, union = v1.cube, v1.union
    p = {}
    # XIAO on its side, USB-C through the end wall 0.3 mm proud; USB and shield face the thumb side,
    # pins and Dupont plugs point toward the fingers
    bx1 = x_end + 0.3 - USB_OUT
    bx0 = bx1 - XIAO_L
    zc = 2.9 + XIAO_W / 2
    y_usb = USB_Y - USB_H / 2
    yb = y_usb + USB_H
    p["XIAO"] = union([
        cube(bx0, bx1, yb, yb + XIAO_PCB, zc - XIAO_W / 2, zc + XIAO_W / 2),
        cube(bx1 + USB_OUT - 7.35, bx1 + USB_OUT, y_usb, yb + 0.01, zc - USB_W / 2, zc + USB_W / 2),
    ])
    xm = (bx0 + bx1) / 2
    p["XIAO plugs"] = union([cube(xm - 8.9, xm + 8.9, yb + XIAO_PCB, y_usb + XIAO_STACK, zc + s * 7.62 - 1.3, zc + s * 7.62 + 1.3)
                             for s in (-1, 1)])
    # AD8232 flat above the XIAO, jack through the end wall
    jy = AD_W / 2 - AD_JACK_FROM_CORNER
    ax1 = x_end - 0.5 - AD_JACK_OUT
    p["AD8232"] = union([
        cube(ax1 - AD_L, ax1, -AD_W / 2, AD_W / 2, Z_AD0, Z_AD0 + AD_T),
        cube(ax1 - 9.0, ax1 + AD_JACK_OUT, jy - 3.2, jy + 3.2, Z_AD0 + AD_T - 0.01, Z_AD0 + AD_T_JACK),
    ])
    # switch lying behind the end wall, slider through it
    xs = x_end - WALL - 0.9
    p["switch"] = cube(xs - SWITCH_PINS, xs, SWITCH_Y - SWITCH[0] / 2, SWITCH_Y + SWITCH[0] / 2,
                       SWITCH_Z - SWITCH[1] / 2, SWITCH_Z + SWITCH[1] / 2)
    ports = dict(usb=(bx1 + USB_OUT, USB_Y, zc), jack=(ax1 + AD_JACK_OUT, jy, Z_AD0 + 4.15),
                 switch=(x_end, SWITCH_Y, SWITCH_Z))
    return p, ports


# --------------------------------------------------------------- shapes -----
def soap_a(x, y, z):
    """Classic bar: rounded rectangle, domed top, a thumb dip and a pad for the index finger."""
    plan = super2(x, y, 31.5, 1.2, 58.5, 31.6, 4.5)
    top = 33.0 - 0.0008 * (x - 31.5) ** 2 - 0.0035 * (y - 1.5) ** 2
    d = smax(plan, z - top, 8)
    d = smax(d, -z, 3.5)
    d = smax(d, -ell(x, y, z, (22, -38.0, 17), (22, 10, 12)), 10)          # thumb dip
    d = smax(d, -ell(x, y, z, (SENSOR_X, 40.5, SENSOR_Z + 1), (12, 10, 9)), 5)   # index finger pad
    return d


def soap_b(x, y, z):
    """Oval: an elliptical plan and a fuller dome under the palm, no grooves except the thumb and the index pad."""
    plan = super2(x, y, 31.5, 1.2, 63.0, 34.0, 3.0)
    top = 34.5 - 0.0011 * (x - 31.5) ** 2 - 0.0050 * (y - 1.5) ** 2
    d = smax(plan, z - top, 12)
    d = smax(d, -z, 4.0)
    d = smax(d, -ell(x, y, z, (22, -40, 15), (24, 10, 13)), 12)
    d = smax(d, -ell(x, y, z, (SENSOR_X, 41.5, SENSOR_Z + 1), (12, 10, 9)), 5)
    return d


def soap_c(x, y, z):
    """Finger grip: the same bar with a groove for each finger on the far side and a thumb rest."""
    plan = super2(x, y, 31.5, 1.2, 58.5, 31.6, 4.5)
    top = 33.0 - 0.0008 * (x - 31.5) ** 2 - 0.0035 * (y - 1.5) ** 2
    d = smax(plan, z - top, 8)
    d = smax(d, -z, 3.5)
    d = smax(d, -ell(x, y, z, (20, -37.5, 16), (20, 10, 12)), 8)            # thumb rest
    d = smax(d, -ell(x, y, z, (SENSOR_X, 41.0, SENSOR_Z + 1), (12, 10, 9)), 5)   # flat pad for the index finger
    for fx in (20.0, 39.0, 56.0):                                            # middle, ring, little finger
        d = smax(d, -cap(x, y, z, (fx, 40.0, 3.0), (fx, 37.5, 28.0), 10.0), 4)
    return d


CONCEPTS = {
    "S1": ("Soap", soap_a),
    "S2": ("Oval soap", soap_b),
    "S3": ("Soap with finger grooves", soap_c),
}
BOUNDS = [-40, -45, -0.5, 102, 45, 45]


def solid(f, level=0.0, edge=None):
    return Manifold.level_set(lambda x, y, z: -f(x, y, z), BOUNDS, edge or EDGE, level)


def wall_along(f, start, direction, lo=0.0, hi=60.0):
    """Distance from start along direction to the outer surface."""
    for _ in range(40):
        mid = (lo + hi) / 2
        p = [start[i] + direction[i] * mid for i in range(3)]
        lo, hi = (mid, hi) if f(*p) < 0 else (lo, mid)
    return lo


def placed(key):
    f = CONCEPTS[key][1]
    p = layout()
    # the end wall where the USB socket comes out
    x_end = wall_along(f, (40.0, USB_Y, 2.9 + XIAO_W / 2), (1, 0, 0))
    x_end += 40.0
    ends, ports = end_parts(x_end)
    p.update(ends)
    # the jack and the switch must reach the same wall: report how far they are from it
    jx, jy, jz = ports["jack"]
    ports["jack_gap"] = 40.0 + wall_along(f, (40.0, jy, jz), (1, 0, 0)) - jx
    sx_, sy_, sz_ = ports["switch"]
    ports["switch_gap"] = 40.0 + wall_along(f, (40.0, sy_, sz_), (1, 0, 0)) - sx_
    # MAX30102 standing in the far side wall, sensor facing out under the index finger
    y_out = wall_along(f, (SENSOR_X, 0.0, SENSOR_Z), (0, 1, 0))
    ys = y_out - WALL + 1.2
    board = v1.cube(-MAX_L / 2, MAX_L / 2, -MAX_T, 0.0, -MAX_W / 2, MAX_W / 2)
    p["MAX30102"] = board.translate([SENSOR_X, ys, SENSOR_Z])
    ports.update(sensor=(SENSOR_X, ys, SENSOR_Z, y_out), x_end=x_end)
    return p, ports


def build(key, edge=None):
    name, f = CONCEPTS[key]
    parts, ports = placed(key)
    outer = solid(f, 0.0, edge)
    inner = solid(f, WALL, edge)
    sx, ys, sz, y_out = ports["sensor"]
    window = v1.cube(sx - 4.6, sx + 4.6, ys - 0.5, y_out + 3.0, sz - 3.4, sz + 3.4)
    ux, uy, uz = ports["usb"]
    usb = v1.cube(ux - 6, ux + 6, uy - 1.9, uy + 1.9, uz - 4.8, uz + 4.8)
    jx, jy, jz = ports["jack"]
    jack_hole = v1.cyl_x(3.2, jx - 3, jx + 8, jy, jz)
    wx, wy, wz = ports["switch"]
    half = (SWITCH_KNOB[0] + SWITCH_KNOB[2]) / 2 + 0.3
    slot = v1.cube(wx - WALL - 1.2, wx + 3, wy - half, wy + half, wz - 1.3, wz + 1.3)

    ridge_profile = v1.disc(0, Z_STEM, CAPSULE_R + 2.2)
    ridge = Manifold.hull(v1.prism_x(v1.disc(0, Z_STEM, STEM_D / 2 + 3.2), K.HEAD_BIG_D / 2, K.HEAD_BIG_D / 2 + 0.1)
                          + v1.prism_x(ridge_profile, X_TIP - 12, X_TIP + 6))
    ridge += Manifold.hull(v1.prism_x(ridge_profile, X_TIP + 6, X_TIP + 6.1)
                           + v1.prism_x(v1.disc(0, Z_STEM + 4, 6.0), X_TIP + 24, X_TIP + 24.1))
    ridge = ridge.trim_by_plane([0, 0, -1], -0.5).trim_by_plane([0, 0, 1], Z_DIAPHRAGM + 0.7)

    body = outer - inner
    body = body + (ridge - v1.cyl_x(CAPSULE_R + 0.8, X_TIP - 9.5, X_TIP + 3.5, 0, Z_STEM)
                   - v1.cyl_x(STEM_D / 2 + 1.2, 0, X_TIP, 0, Z_STEM))
    body = body - window - usb - jack_hole - slot
    body = body - v1.cyl_z(K.HEAD_MID_D / 2 + 0.3, -1.0, 2.5)
    shell, base = body.split_by_plane([0, 0, 1], 8.0)
    return dict(key=key, name=name, f=f, outer=outer, inner=inner, base=base, shell=shell, parts=parts, ports=ports)


def _exempt(n, ports):
    """Bits of a part that go through a wall on purpose: (axis, keep below this value)."""
    if n == "XIAO":
        return (0, ports["usb"][0] - 7.0)
    if n == "AD8232":
        return (0, ports["jack"][0] - 9.0)
    return None


def quick_fit(key, margin=WALL):
    f = CONCEPTS[key][1]
    parts, ports = placed(key)
    res = {}
    for n, m in parts.items():
        v = np.asarray(m.to_mesh().vert_properties)[:, :3].astype(float)
        ex = _exempt(n, ports)
        if ex:
            v = v[v[:, ex[0]] < ex[1]]
        if n == "MAX30102":
            v = v - np.array([0, 1.2, 0])
        if n == "switch":
            v = v[v[:, 0] < ports["x_end"] - WALL - 0.9 - 0.5]
        v = v[v[:, 2] > 2.0]
        if n == "chest piece":
            v = v[v[:, 0] > K.HEAD_MID_D / 2]
        if len(v):
            vals = [f(*q) for q in v]
            i = int(np.argmax(vals))
            res[n] = (vals[i] + margin, tuple(round(float(c), 1) for c in v[i]))
    return res


def fit_report(c):
    out = {}
    for n, m in c["parts"].items():
        inside = m.trim_by_plane([0, 0, 1], 2.0)
        if n == "chest piece":
            inside = inside.trim_by_plane([1, 0, 0], K.HEAD_MID_D / 2 + 0.01)
        ex = _exempt(n, c["ports"])
        if ex:
            inside = inside.trim_by_plane([-1, 0, 0], -ex[1])
        if n == "MAX30102":
            inside = inside.translate([0, -1.2, 0])
        out[n] = (inside - c["inner"]).volume()
    return out


def finger_marks(c):
    sx, ys, sz, y_out = c["ports"]["sensor"]
    return [
        ((sx, y_out), "arătătorul\npe senzorul SpO2"),
        ((20, 33), "mijlociul"),
        ((39, 33), "inelarul"),
        ((56, 33), "degetul mic"),
        ((22, -30), "degetul mare"),
        ((28, 2), "palma"),
    ]


VIEWS = [
    (62, 26, "dinspre degete (senzorul SpO2)"),
    (-58, 26, "dinspre degetul mare și capătul cu porturi"),
    (0, 4, "capătul cu porturi (USB-C, EKG, întrerupător)"),
    (-90, -70, "dedesubt (fața de pe piept)"),
]
CUT = ([0, -1, 0], 90, 16, "secțiune: piesele înăuntru")


if __name__ == "__main__":
    for k in CONCEPTS:
        print(k, CONCEPTS[k][0])
        parts, ports = placed(k)
        print(f"    end wall x={ports['x_end']:.1f}, jack {ports['jack_gap']:+.1f} mm from the wall, switch {ports['switch_gap']:+.1f}")
        names = list(parts)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if {a, b} in ({"XIAO", "XIAO plugs"}, {"chest piece", "mic capsule"}, {"chest piece", "head clamp"},
                              {"mic capsule", "mic plugs"}, {"mic plugs", "mic wires"}):   # the capsule's back lip rings the pin header
                    continue
                v = (parts[a] ^ parts[b]).volume()
                if v > 0.05:
                    print(f"    COLLISION {a} / {b}: {v:.1f} mm3")
        for n, (d, p) in quick_fit(k).items():
            if d > 0 or "--all" in sys.argv:
                print(f"    {n:14s} {'ok ' if d <= 0 else 'OUT'} {d:+6.1f} mm at {p}")
