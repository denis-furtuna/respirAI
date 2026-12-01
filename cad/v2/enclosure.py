"""inhalAI enclosure (shape S3): every printed part, in place.

Parts
    tub          the shell you hold: ivory, with a black band at the bottom and the
                 logo inlaid in black (three bodies printed together with the AMS)
    base         the black plate that faces the chest; every holder grows from it
    port panel   the black end with USB-C, the ECG jack and the switch; XIAO, AD8232 and
                 switch are fitted into it on the bench, then it drops into the base
    sensor pad   the black pad under the index finger; the MAX30102 slides into it
    key          closes the slot the chest piece slides in through, and holds it: with the
                 base it forms a felt-lined ring round the waist; the two head-end screws of
                 the tub pass through it
    nose         the black bump under the microphone, glued into the base from below
    capsule      the microphone holder (capsule.py)

Frame (mm): x along the long side from the index-finger end, y + toward the
fingertips, z up from the chest face (z = 0).

    python enclosure.py          build, check, export STL files and pictures
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from manifold3d import Manifold, Mesh
from shapely import affinity
from shapely.geometry import Point, Polygon, box

import capsule as CAP
import concepts as K
import design as D
import logo
import soap
from concepts import v1

OUT = soap.OUT
CACHE = OUT / "cache"
f = soap.soap_c               # the outer surface (concept S3)
EDGE = 0.6

# ------------------------------------------------------------------ measured --
BIG_R, BIG_T = 46.7 / 2, 5.4
WAIST_R, WAIST_T = 21.3 / 2, 8.2
SMALL_R, SMALL_T = 29.8 / 2, 6.1
STEM_R = 6.7 / 2
STEM_EDGE_FROM_FACE = 7.4
X_TIP = WAIST_R + 34.8
BAT_L, BAT_W, BAT_T = 60.5, 50.0, 7.8
XIAO_L, XIAO_W, XIAO_PCB, XIAO_STACK = 21.3, 18.1, 1.9, 27.0
USB_W, USB_H, USB_OUT, USB_LEN = 9.0, 3.3, 1.7, 7.35
AD_L, AD_W, AD_T, AD_T_JACK = 35.6, 28.1, 2.7, 6.8
AD_HOLE_D, AD_HOLE_IN = 2.9, (3.3, 2.5)          # from the short and the long edge
AD_JACK_OUT, AD_JACK_D, AD_JACK_Z = 5.1, 5.0, 4.15
AD_JACK_FROM_CORNER = 11.0
MAX_L, MAX_W, MAX_PCB, MAX_PARTS = 18.5, 14.05, 1.6, 1.3
MAX_SENSOR = (5.7, 3.3)
MAX_SENSOR_FROM_LEFT, MAX_SENSOR_FROM_PINS = 5.55, 4.85
SW_L, SW_W, SW_H, SW_PINS = 8.6, 4.4, 4.6, 7.6
SW_KNOB_W, SW_KNOB_OUT, SW_TRAVEL = 2.0, 3.7, 3.5
USB_PLUG = (13.0, 7.4)      # room for a USB-C cable's plug body (z x y), so it seats fully
JACK_PLUG_R = 3.75          # radius of the ECG lead's plug body

# ------------------------------------------------------------------ chosen ----
FELT = 1.0                  # felt under the big head, round the waist, under the small head (to confirm)
PLATE = 2.4                 # base plate thickness
WALL = 2.0
SEAM = 0.25                 # gap between the tub and the black panels
CLR = 0.25                  # clearance round a held board
PORT_X = 78.0               # the port panel is the end beyond this
PORT_TOP = 29.5
SENS_X = (-13.0, 13.0)      # the sensor pad
SENS_TOP = 21.5
BAND_TOP = 8.4              # black band on the tub
SCREW_PILOT_R, SCREW_CLEAR_R, SCREW_HEAD_R = 1.35, 1.7, 3.2
COLUMNS = [(-19.2, -8.0), (-19.2, 8.0), (68.0, -23.0), (68.0, 25.4)]   # >= 1.2 mm from the screw seats to the rounded chest edge
RING_R = 17.5               # outer radius of the ring round the waist
TINY = 1.0                  # mm3: loose slivers smaller than this are dropped
COLUMN_R, COLUMN_BOTTOM = 3.2, 5.0
SCREW_L, SCREW_HEAD_H = 14.0, 3.0  # M3x14, cylinder head (DIN 912: 5.5 x 3.0)
HEAD_SEAT = SCREW_HEAD_H + 0.2      # the head sits 0.2 mm inside the chest face
RIDGE = 1.0                 # height of that ridge on the base; the panels have a matching groove

# ------------------------------------------------------------------ the stack --
Z_BIG_BACK = -FELT
Z_DIAPH = Z_BIG_BACK - BIG_T
Z_SMALL0 = Z_BIG_BACK + WAIST_T
Z_SMALL1 = Z_SMALL0 + SMALL_T
Z_STEM = Z_DIAPH + STEM_EDGE_FROM_FACE + STEM_R
DZ_CAP = Z_STEM - K.Z_STEM                      # capsule.py builds in the concept frame
Z_BAT0 = Z_SMALL1 + 1.4
BAT_X0, BAT_Y0 = -13.0, -24.35
XIAO_Z0 = PLATE + 0.2                            # board bottom edge
XIAO_ZC = XIAO_Z0 + XIAO_W / 2
Z_AD0 = XIAO_Z0 + XIAO_W + 0.5
USB_Y = -18.0
SWITCH_Y, SWITCH_Z = 12.0, 9.6
SENSOR_X, SENSOR_Z = 0.0, 13.0


# ------------------------------------------------------------- level sets ------
def level(lv: float) -> Manifold:
    """The S3 surface moved lv mm inward (negative: outward), cached on disk."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"S3_{lv:+.2f}_{EDGE:.2f}.npz"
    if p.exists():
        d = np.load(p)
        return Manifold(Mesh(vert_properties=d["v"], tri_verts=d["t"]))
    m = soap.solid(f, lv, EDGE)
    me = m.to_mesh()
    np.savez(p, v=np.array(me.vert_properties, dtype=np.float32, order="C"),
             t=np.array(me.tri_verts, dtype=np.uint32, order="C"))
    return m


def surface_x(y, z, x0=40.0):
    """x of the outer surface at the port end, at (y, z)."""
    lo, hi = 0.0, 70.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(x0 + mid, y, z) < 0 else (lo, mid)
    return x0 + lo


def surface_y(x, z, sign=1):
    lo, hi = 0.0, 45.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(x, sign * mid, z) < 0 else (lo, mid)
    return sign * lo


cube, cyl_x, cyl_y, cyl_z, union = v1.cube, v1.cyl_x, v1.cyl_y, v1.cyl_z, v1.union


def rrect(x0, x1, y0, y1, r):
    return box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=8)


# ------------------------------------------------------------- components ------
def components():
    """Everything that is not printed, in its place."""
    c = {}
    c["chest piece"] = union([
        cyl_z(BIG_R, Z_DIAPH, Z_BIG_BACK),
        cyl_z(WAIST_R, Z_BIG_BACK - 0.01, Z_SMALL0 + 0.01),
        cyl_z(SMALL_R, Z_SMALL0, Z_SMALL1),
        cyl_x(STEM_R, 0.0, WAIST_R + CAP.U_STEM0 + 0.1, 0, Z_STEM),
        CAP.stem().translate([0, 0, DZ_CAP]),
    ])
    board, back = CAP.mic_board()
    c["mic"] = (board + back).translate([0, 0, DZ_CAP])
    x_back = WAIST_R + CAP.U_MIC1
    c["mic wires"] = cube(x_back + 1.4, x_back + 10.5, -5.2, 5.2, Z_STEM - 5.2, Z_STEM + 5.2)
    c["battery"] = cube(BAT_X0, BAT_X0 + BAT_L, BAT_Y0, BAT_Y0 + BAT_W, Z_BAT0, Z_BAT0 + BAT_T)

    x_end = surface_x(USB_Y, XIAO_ZC)
    bx1 = x_end + 0.3 - USB_OUT
    bx0 = bx1 - XIAO_L
    yb = USB_Y + USB_H / 2                     # board face on the USB side
    boxes = {}
    boxes["XIAO"] = [
        (bx0, bx1, yb, yb + XIAO_PCB, XIAO_Z0, XIAO_Z0 + XIAO_W),
        (bx1 + USB_OUT - USB_LEN, bx1 + USB_OUT, USB_Y - USB_H / 2, yb + 0.01, XIAO_ZC - USB_W / 2, XIAO_ZC + USB_W / 2),
        (bx0 + 5.0, bx0 + 15.0, yb - 2.4, yb + 0.01, XIAO_ZC - 5.0, XIAO_ZC + 5.0),          # shield
    ]
    c["XIAO"] = union([cube(*b) for b in boxes["XIAO"]])
    xm = (bx0 + bx1) / 2
    c["XIAO plugs"] = union([cube(xm - 8.9, xm + 8.9, yb + XIAO_PCB, USB_Y - USB_H / 2 + XIAO_STACK,
                                  XIAO_ZC + s * 7.62 - 1.3, XIAO_ZC + s * 7.62 + 1.3) for s in (-1, 1)])

    jy = AD_W / 2 - AD_JACK_FROM_CORNER
    jz = Z_AD0 + AD_JACK_Z
    # the jack mouth level with the highest point of the surface under the plug body, so the plug seats fully
    x_jack = max(surface_x(jy + r * math.cos(a), jz + r * math.sin(a))
                 for r in (0.0, JACK_PLUG_R / 2, JACK_PLUG_R) for a in np.linspace(0, 2 * math.pi, 17)) + 0.05
    ax1 = x_jack - AD_JACK_OUT
    ax0 = ax1 - AD_L
    boxes["AD8232"] = [(ax0, ax1, -AD_W / 2, AD_W / 2, Z_AD0, Z_AD0 + AD_T),
                       (ax1 - 9.0, ax1, jy - 3.0, jy + 3.0, Z_AD0 + 1.5, Z_AD0 + AD_T_JACK)]
    c["AD8232"] = union([cube(*boxes["AD8232"][0]), cyl_x(AD_JACK_D / 2, ax1 - 9.0, x_jack, jy, jz), cube(*boxes["AD8232"][1])])
    ad_holes = [(ax0 + AD_HOLE_IN[0], s * (AD_W / 2 - AD_HOLE_IN[1])) for s in (-1, 1)] + \
               [(ax1 - AD_HOLE_IN[0], s * (AD_W / 2 - AD_HOLE_IN[1])) for s in (-1, 1)]

    c["AD8232"] = c["AD8232"] - union([cyl_z(AD_HOLE_D / 2, Z_AD0 - 1, Z_AD0 + AD_T + 1, x, y) for x, y in ad_holes])
    # wires soldered into the header holes along the edge away from the jack (no pins: Dupont plugs do not
    # fit above or below): over the board to its finger-side edge, then down beside it to the base
    top = Z_AD0 + AD_T
    c["AD8232 wires"] = union([cube(ax0 + 0.4, ax0 + 1.9, -8.0, AD_W / 2 + 2.0, top, top + 2.5),       # past the peg, inside the pad
                               cube(ax0 - 0.5, ax0 + 3.6, AD_W / 2 + 1.0, AD_W / 2 + 4.5, PLATE + 0.6, top + 2.5)])
    # room for the jumper wires to bend after the XIAO's Dupont plugs
    c["XIAO wire bend"] = union([cube(xm - 8.9, xm + 8.9, USB_Y - USB_H / 2 + XIAO_STACK + 0.01, USB_Y - USB_H / 2 + XIAO_STACK + 5.0,
                                      XIAO_ZC + s * 7.62 - 1.3, XIAO_ZC + s * 7.62 + 1.3) for s in (-1, 1)])
    xs_out = min(surface_x(SWITCH_Y + dy, SWITCH_Z + dz) for dy in (-SW_L / 2, 0, SW_L / 2) for dz in (-SW_W / 2, SW_W / 2))
    sx1 = xs_out - WALL - 0.1                      # switch body against the inside of the panel
    c["switch"] = union([
        cube(sx1 - SW_H, sx1, SWITCH_Y - SW_L / 2, SWITCH_Y + SW_L / 2, SWITCH_Z - SW_W / 2, SWITCH_Z + SW_W / 2),
        cube(sx1 - SW_PINS, sx1 - SW_H, SWITCH_Y - SW_L / 2, SWITCH_Y + SW_L / 2, SWITCH_Z - 0.5, SWITCH_Z + 0.5),
        cube(sx1, xs_out + SW_KNOB_OUT - WALL - 0.1, SWITCH_Y - SW_KNOB_W / 2, SWITCH_Y + SW_KNOB_W / 2, SWITCH_Z - 0.75, SWITCH_Z + 0.75),
    ])

    # MAX30102 behind the sensor pad, parts facing out (+y), pins at the bottom;
    # seen from outside the board's left edge (in its photo) is at +x
    y_out = surface_y(SENSOR_X, SENSOR_Z, 1)
    y_front = y_out - 0.8 - MAX_PARTS                # board face; the parts reach 0.8 mm under the surface
    sx_c = SENSOR_X
    x_left = sx_c + MAX_SENSOR_FROM_LEFT + MAX_SENSOR[0] / 2
    z_pins = SENSOR_Z - MAX_SENSOR_FROM_PINS - MAX_SENSOR[1] / 2
    c["MAX30102"] = union([
        cube(x_left - MAX_L, x_left, y_front - MAX_PCB, y_front, z_pins, z_pins + MAX_W),
        cube(x_left - MAX_L + 1.0, x_left - 1.0, y_front - 0.01, y_front + MAX_PARTS, z_pins + 1.0, z_pins + MAX_W - 1.0),
        cube(x_left - MAX_L + 1.0, x_left - 1.0, y_front - MAX_PCB - 2.0, y_front - MAX_PCB, z_pins - 0.5, z_pins + 3.0),  # soldered wires
    ])
    c["power splices"] = cube(53.0, 63.0, 14.0, 22.0, PLATE + 0.5, PLATE + 6.5)
    # M3x14 from the chest side: head in its seat, the shank (core 2.6 mm: the thread cuts the pilot hole)
    c["screws"] = union([cyl_z(2.75, HEAD_SEAT - SCREW_HEAD_H, HEAD_SEAT, x, y) + cyl_z(1.3, HEAD_SEAT - 0.01, HEAD_SEAT + SCREW_L, x, y)
                         for x, y in COLUMNS])
    geo = dict(x_end=x_end, bx0=bx0, bx1=bx1, yb=yb, xm=xm, ax0=ax0, ax1=ax1, jy=jy, jz=jz, x_jack=x_jack,
               ad_holes=ad_holes, boxes=boxes, sx1=sx1, xs_out=xs_out, y_out=y_out, y_front=y_front, x_left=x_left, z_pins=z_pins)
    return c, geo


def capsule_parts():
    p = CAP.build()
    return {"capsule top": p["top"].translate([0, 0, DZ_CAP]), "capsule bottom": p["bottom"].translate([0, 0, DZ_CAP])}


# ------------------------------------------------------------------ parts ------
def build():
    comp, g = components()
    cap = capsule_parts()
    O, I = level(0.0), level(WALL)
    Ig = level(WALL - 0.4)          # inside, reaching 0.4 mm into the wall: features fuse with it
    skin = O - I
    big = 300.0

    # ---------------------------------------------------------------- panels --
    wall_ring = ring2d(O, I, PLATE + 0.3)          # the wall's outline just above the plate
    port_box = box(PORT_X, -big, big, big)
    sens_box = box(SENS_X[0], 8.0, SENS_X[1], big)
    port = skin ^ cube(PORT_X, big, -big, big, PLATE, PORT_TOP)
    sensor = skin ^ cube(SENS_X[0], SENS_X[1], 8.0, big, PLATE, SENS_TOP)
    port, sensor = port_features(port, g, Ig), sensor_features(sensor, g, Ig)
    port = port - clearance(comp, ("XIAO", "XIAO plugs", "AD8232"), 0.25, g["boxes"]) - clearance(comp, ("XIAO wire bend",), 0.3)
    sensor = sensor - clearance(comp, ("battery",), 0.3)
    # a groove in the panels' flat bottom (they print on it) fits over a ridge on the base
    # port panel: a ridge in the middle of the wall (measured from the inner surface at the groove's top, where the
    # bottom fillet is thinnest), so the groove keeps a wall on both sides
    inside_top = slice2d(I, PLATE + RIDGE + 0.4)
    ridge2d = inside_top.buffer(2.0, quad_segs=6).difference(inside_top.buffer(1.2, quad_segs=6)).intersection(port_box)
    port = port - v1.prism_z(ridge2d.buffer(0.2, quad_segs=6), PLATE - 1.0, PLATE + RIDGE + 0.2)
    # sensor pad: its wall is too thin for a groove; a lip on the base stops it going in, and it is glued
    inside_low = slice2d(I, PLATE + 0.05)
    lip2d = inside_low.buffer(-0.1, quad_segs=6).difference(inside_low.buffer(-1.1, quad_segs=6)).intersection(
        box(SENS_X[0] + 0.5, 8.0, SENS_X[1] - 0.5, big))
    port, sensor = (max(m.decompose(), key=lambda q: q.volume()) for m in (port, sensor))   # no loose slivers

    # ---------------------------------------------------------------- tub ----
    tub = skin.trim_by_plane([0, 0, 1], PLATE)
    port_cut = cube(PORT_X - SEAM, big, -big, big, -5, PORT_TOP + SEAM)
    sens_cut = cube(SENS_X[0] - SEAM, SENS_X[1] + SEAM, 8.0, big, -5, SENS_TOP + SEAM)
    tub = tub - port_cut - sens_cut
    # no laps behind the panels: their tongues sit in grooves with an outer lip, the port panel is
    # tied to the base by the XIAO and AD8232, and the sensor pad is glued into its groove
    # screw columns, hanging from the ceiling down to the plate bosses
    cols = union([cyl_z(COLUMN_R, COLUMN_BOTTOM, 60.0, x, y) for x, y in COLUMNS]) ^ Ig
    holes = union([cyl_z(SCREW_PILOT_R, COLUMN_BOTTOM - 1, COLUMN_BOTTOM + 12.5, x, y) for x, y in COLUMNS])
    tub = tub + cols - holes
    # the screw heads reach a little above the plate, into the wall's inner bottom fillet
    tub = tub - union([cyl_z(SCREW_HEAD_R + 0.1, -1.0, HEAD_SEAT + 0.1, x, y) for x, y in COLUMNS])
    # ribs that press the battery down through a 1 mm felt pad
    z_press = Z_BAT0 + BAT_T + FELT
    ribs = union([cube(x - 0.8, x + 0.8, BAT_Y0 + 4, BAT_Y0 + BAT_W - 4, z_press, 60.0) for x in (2.0, 30.0)]) ^ Ig
    # pads that press the AD8232 onto its posts (round the pegs)
    z_ad_top = Z_AD0 + AD_T
    pads = union([cyl_z(3.0, z_ad_top + 0.1, 60.0, x, y) - cyl_z(1.6, z_ad_top, z_ad_top + 3.2, x, y)
                  for x, y in post_holes(g)]) ^ Ig
    tub = tub + ribs + pads
    # logo L3: lungs on top, the word on the thumb side
    skin_logo = level(-1.0) - level(D.ENGRAVE)        # from outside the surface down to the engraving floor
    close = lambda q: q.buffer(0.02, quad_segs=2).buffer(-0.02, quad_segs=2)     # strokes that touch at a point become one
    lungs = D.prism_top(close(logo.lungs(30)), 36.0, 1.5) ^ skin_logo
    word = D.prism_near_side(close(logo.center(logo.word(6.5))), 56.0, 17.0) ^ skin_logo
    tub = tub - clearance(comp, ("AD8232", "XIAO", "XIAO plugs", "battery", "AD8232 wires"), 0.3, g["boxes"])
    # the wall's inner bottom fillet must not reach under the battery, or the tub cannot pass it
    tub = tub - cube(BAT_X0 - 0.3, BAT_X0 + BAT_L + 0.3, BAT_Y0 - 0.3, BAT_Y0 + BAT_W + 0.3, -5.0, Z_BAT0 + BAT_T + 0.3)
    inlay = (lungs + word) ^ tub
    tub = tub - lungs - word
    band = tub.trim_by_plane([0, 0, -1], -BAND_TOP)
    tub_top = tub.trim_by_plane([0, 0, 1], BAND_TOP)

    # ---------------------------------------------------------------- base ----
    plate = O.trim_by_plane([0, 0, -1], -PLATE)
    inner_ring = ring2d(O, I, PLATE + 0.05)
    inside = Polygon(inner_ring.interiors[0]) if inner_ring.geom_type == "Polygon" and inner_ring.interiors else None
    if inside is None:
        inside = max(getattr(inner_ring, "geoms", [inner_ring]), key=lambda q: q.area)
        inside = Polygon(inside.interiors[0]) if inside.interiors else inside
    rim2d = inside.buffer(-0.25).difference(inside.buffer(-1.85))
    rim = v1.prism_z(rim2d, PLATE - 0.01, PLATE + 2.0)
    rim = rim - cube(PORT_X - SEAM - 0.3, big, -big, big, -5, big)               - cube(SENS_X[0] - SEAM - 0.3, SENS_X[1] + SEAM + 0.3, 8.0, big, -5, big)
    plate = plate + rim
    ridge = v1.prism_z(ridge2d, PLATE - 0.01, PLATE + RIDGE) + v1.prism_z(lip2d, PLATE - 0.01, PLATE + RIDGE)
    ridge = ridge - clearance(comp, ("XIAO", "XIAO plugs", "AD8232", "switch", "XIAO wire bend", "battery"), 0.25, g["boxes"])
    plate = plate + ridge
    # holders stay inside the narrowest section of the wall (at the plate), so the tub drops straight down
    within = v1.prism_z(inside.buffer(-0.3), PLATE - 0.02, 60.0)
    plate = plate + (base_holders(comp, g) ^ within)
    plate, nose = with_nose(plate, comp, cap)
    for x, y in COLUMNS:                                                   # screw bosses, heads below
        plate = plate + (cyl_z(4.8, PLATE - 0.01, COLUMN_BOTTOM - 0.1, x, y) ^ within)
    plate, key = with_head_slot(plate)
    for x, y in COLUMNS:
        cut = cyl_z(SCREW_HEAD_R, -1.0, HEAD_SEAT, x, y) + cyl_z(SCREW_CLEAR_R, -1.0, COLUMN_BOTTOM + 1, x, y)
        plate, key = plate - cut, key - cut
        if x < 0:      # in the key: open the head seat to the key's edge (the plate beyond walls it in)
            key = key - cube(x - SCREW_HEAD_R, x + SCREW_HEAD_R, min(y, math.copysign(14.0, y)), max(y, math.copysign(14.0, y)), -1.0, HEAD_SEAT)

    parts = {"tub": tub_top, "tub band": band, "tub logo": inlay, "base": plate, "key": key, "port panel": port,
             "sensor pad": sensor, "nose": nose, **cap}
    parts = {n: drop_tiny(m) for n, m in parts.items()}
    return parts, comp, g


def clearance(comp, names, d, boxes=None):
    """The named components grown by d (box by box), to cut room for them."""
    out = []
    for n in names:
        if boxes and n in boxes:
            bs = boxes[n]
        else:
            bs = []
            for b in comp[n].decompose():
                x0, y0, z0, x1, y1, z1 = b.bounding_box()
                bs.append((x0, x1, y0, y1, z0, z1))
        for x0, x1, y0, y1, z0, z1 in bs:
            out.append(cube(x0 - d, x1 + d, y0 - d, y1 + d, z0 - d, z1 + d))
    return union(out)


def slice2d(m, z):
    """The solid's cross-section at height z, as a 2D shape."""
    out = Polygon()
    for c in m.slice(z).to_polygons():
        out = out.symmetric_difference(Polygon(np.asarray(c)).buffer(0))
    return out


def ring2d(O, I, z):
    """The wall's cross-section at height z, as a 2D ring."""
    return slice2d(O, z).difference(slice2d(I, z))


def drop_tiny(m):
    bodies = [b for b in m.decompose() if b.volume() > TINY]
    return union(bodies) if bodies else m


def with_head_slot(plate):
    """The chest piece slides in from the head end along a slot (waist first, stem leading);
    the key then fills the slot. Plate and key each carry half of a ring round the waist,
    lined with felt, that the small head sits on (through felt)."""
    r_in = WAIST_R + FELT + 0.2
    top = Z_SMALL0 - FELT - 0.3
    ring = cyl_z(RING_R, PLATE - 0.01, top) - cyl_z(r_in, -1.0, top + 1.0)
    notch = cube(WAIST_R - 1.0, 40.0, -(STEM_R + 1.0), STEM_R + 1.0, -1.0, Z_STEM + STEM_R + 1.0)
    ring = ring - notch
    slot = cube(-60.0, 0.0, -r_in, r_in, -1.0, PLATE + 5.0)
    hole = cyl_z(r_in, -1.0, PLATE + 5.0)
    full = plate + ring
    in_slot = cube(-60.0, 0.0, -r_in + 0.15, r_in - 0.15, -1.0, 60.0)
    key = (full ^ in_slot) - hole
    plate = full - slot - hole
    # a little room between the key's ring half and the plate's
    key = key - cube(-0.15, 0.15, -60, 60, -1, 60)
    # no knife-edge tips where the key's sides meet the round hole
    key = key - cube(-5.0, 1.0, r_in - 1.0, 60, -1, 60) - cube(-5.0, 1.0, -60, -(r_in - 1.0), -1, 60)
    return plate, key


def post_holes(g):
    """AD8232 holes that get a post: the one over the XIAO's plugs is left free."""
    return [h for h in g["ad_holes"] if h[0] < g["ax0"] + 10]


def base_holders(comp, g):
    h = []
    # battery: four corner posts with L-shaped lips
    for cx, sx in ((BAT_X0, -1), (BAT_X0 + BAT_L, 1)):
        for cy, sy in ((BAT_Y0, -1), (BAT_Y0 + BAT_W, 1)):
            reach = 1.2 if (sx, sy) == (-1, 1) else 3.5        # the corner under the sensor pad stays short
            x0, x1 = sorted((cx - sx * reach, cx + sx * 1.4))
            y0, y1 = sorted((cy - sy * 3.5, cy + sy * 1.4))
            body = cube(x0, x1, y0, y1, PLATE - 0.01, Z_BAT0)
            lx0, lx1 = sorted((cx + sx * 0.3, cx + sx * 1.4))
            ly0, ly1 = sorted((cy + sy * 0.3, cy + sy * 1.4))
            lip = cube(x0, x1, ly0, ly1, Z_BAT0 - 0.01, Z_BAT0 + 2.5) + cube(lx0, lx1, y0, y1, Z_BAT0 - 0.01, Z_BAT0 + 2.5)
            h.append(body + lip)
    # XIAO: a post with a slot for the board's inner end, and two pads under its bottom edge
    bx0, bx1, yb = g["bx0"], g["bx1"], g["yb"]
    post = cube(bx0 - 2.6, bx0 + 1.2, yb - 2.6, yb + XIAO_PCB + 2.0, PLATE - 0.01, XIAO_Z0 + XIAO_W - 1.0)
    slot = cube(bx0 - CLR, bx0 + 1.3, yb - CLR, yb + XIAO_PCB + CLR, XIAO_Z0, 60.0)
    h.append(post - slot)
    for x in (bx0 + 0.2, bx1 - 4.2):
        h.append(cube(x, x + 1.5, yb - 1.0, yb + XIAO_PCB + 0.3, PLATE - 0.01, XIAO_Z0))
    # AD8232: posts with pegs through its holes
    for x, y in post_holes(g):
        h.append(cyl_z(2.0, PLATE - 0.01, Z_AD0, x, y) + cyl_z(1.25, Z_AD0 - 0.01, Z_AD0 + AD_T + 2.5, x, y))
    # cable-tie bridges for the mic wires and the battery wires
    for x, y in ((60.0, -11.0), (40.0, -18.0)):
        bridge = cube(x - 2.5, x + 2.5, y - 3.5, y + 3.5, PLATE - 0.01, PLATE + 3.5) - cube(x - 1.5, x + 1.5, y - 4, y + 4, PLATE + 0.6, PLATE + 2.4)
        h.append(bridge)
    return union(h)


def port_features(port, g, I):
    """USB-C opening, board-end recess, jack hole, switch slot and pocket."""
    yb, bx1 = g["yb"], g["bx1"]
    usb = v1.prism_x(rrect(USB_Y - USB_H / 2 - 0.25, USB_Y + USB_H / 2 + 0.25, XIAO_ZC - USB_W / 2 - 0.25, XIAO_ZC + USB_W / 2 + 0.25, 1.4),
                     g["bx1"] - 3.0, g["x_end"] + 5.0)
    # a shallow bay round the USB-C opening: the plug body sits in it and the plug seats fully
    bay = v1.prism_x(rrect(USB_Y - USB_PLUG[1] / 2, USB_Y + USB_PLUG[1] / 2, XIAO_ZC - USB_PLUG[0] / 2, XIAO_ZC + USB_PLUG[0] / 2, 2.0),
                     bx1 + USB_OUT - 0.1, g["x_end"] + 5.0)
    recess = cube(bx1 - 0.5, bx1 + 0.4, yb - CLR, yb + XIAO_PCB + CLR, XIAO_Z0 - 0.1, XIAO_Z0 + XIAO_W + 0.1)
    jack = cyl_x(AD_JACK_D / 2 + 0.2, g["x_jack"] - 8.0, g["x_jack"] + 5.0, g["jy"], g["jz"])
    half = (SW_KNOB_W + SW_TRAVEL) / 2 + 0.3
    slot = cube(g["sx1"] - 1.0, g["xs_out"] + 3.0, SWITCH_Y - half, SWITCH_Y + half, SWITCH_Z - 0.75 - 0.25, SWITCH_Z + 0.75 + 0.25)
    # pocket for the switch body on the inside of the panel: rails above, below and at the ends,
    # a low wall behind its lower edge (the pins pass above it), open at the top for fitting
    sx1 = g["sx1"]
    x0 = sx1 - SW_H - 1.6
    frame = cube(x0, sx1 + 0.5, SWITCH_Y - SW_L / 2 - 1.4, SWITCH_Y + SW_L / 2 + 1.4, SWITCH_Z - SW_W / 2 - 1.4, SWITCH_Z + SW_W / 2)
    body = cube(sx1 - SW_H - 0.1, sx1 + 1.0, SWITCH_Y - SW_L / 2 - 0.15, SWITCH_Y + SW_L / 2 + 0.15, SWITCH_Z - SW_W / 2 - 0.1, 60.0)
    pins_way = cube(x0 - 1, sx1 - SW_H + 0.01, SWITCH_Y - SW_L / 2 - 0.2, SWITCH_Y + SW_L / 2 + 0.2, SWITCH_Z - 1.2, 60.0)
    # a 45 degree wedge under the frame, down to the plate, so it prints without support
    z_fb = SWITCH_Z - SW_W / 2 - 1.4
    x_w = g["x_end"] + 1.0
    wedge_xz = Polygon([(x0, z_fb), (x0 + (z_fb - PLATE), PLATE), (x_w, PLATE), (x_w, z_fb)])
    plugs_top = XIAO_ZC - 7.62 + 1.3
    wedge = v1.prism_y(wedge_xz, 7.8, SWITCH_Y + SW_L / 2 + 1.4)
    pocket = (frame + wedge - body - pins_way) ^ I
    seat = cube(sx1 - SW_H - 0.15, sx1 + 0.15, SWITCH_Y - SW_L / 2 - 0.15, SWITCH_Y + SW_L / 2 + 0.15,
                SWITCH_Z - SW_W / 2 - 0.1, SWITCH_Z + SW_W / 2 + 0.15)
    return port + pocket - usb - bay - recess - jack - slot - seat


def sensor_features(sensor, g, I):
    """Window for the optical sensor, a pocket for the board's parts, rails the board slides down."""
    x_left, z_pins, y_front, y_out = g["x_left"], g["z_pins"], g["y_front"], g["y_out"]
    xs0 = x_left - MAX_L
    window = cube(SENSOR_X - 3.6, SENSOR_X + 3.6, y_front, y_out + 3.0, SENSOR_Z - 2.6, SENSOR_Z + 2.6)
    parts_pocket = cube(xs0 + 0.6, x_left - 0.6, y_front - 0.01, y_out - 0.8, z_pins + 0.6, z_pins + MAX_W - 0.6)
    yb0 = y_front - MAX_PCB
    rails = union([cube(xs0 - 1.2, xs0 + 0.8, yb0 - 1.4, y_out - 0.5, z_pins - 1.0, z_pins + MAX_W),
                   cube(x_left - 0.8, x_left + 1.2, yb0 - 1.4, y_out - 0.5, z_pins - 1.0, z_pins + MAX_W)])
    board_way = cube(xs0 - 0.15, x_left + 0.15, yb0 - 0.15, y_front + 0.15, z_pins - 0.15, 60.0)
    lips = cube(xs0 + 0.8, x_left - 0.8, yb0 - 1.5, yb0 - 0.14, z_pins - 1.0, 60.0)     # front of the rails is open
    rails = (rails - board_way - lips) ^ I
    stop = (cube(xs0 - 1.2, xs0 + 0.9, yb0 - 1.4, y_out - 0.5, z_pins - 1.6, z_pins - 0.15)
            + cube(x_left - 0.9, x_left + 1.2, yb0 - 1.4, y_out - 0.5, z_pins - 1.6, z_pins - 0.15)) ^ I
    return sensor + rails + stop - window - parts_pocket


def with_nose(plate, comp, cap):
    """Open the plate under the stem and the capsule; the nose closes it from below."""
    capsule = cap["capsule top"] + cap["capsule bottom"]
    zone = capsule + comp["mic"] + comp["mic wires"]
    stem_zone = cyl_x(STEM_R, WAIST_R, WAIST_R + CAP.U_START + 1.0, 0, Z_STEM)

    def grow(r):
        bb = capsule.bounding_box()
        a = Manifold.hull(cyl_x(STEM_R + r, WAIST_R + 0.5, WAIST_R + 0.6, 0, Z_STEM)
                          + v1.prism_x(rrect(-7.4 - r, 7.4 + r, Z_STEM - 4.4 - r, Z_STEM + 4.4 + r, 2.5 + r), bb[0] + 2, bb[0] + 3))
        b = Manifold.hull(v1.prism_x(rrect(-7.4 - r, 7.4 + r, Z_STEM - 4.4 - r, Z_STEM + 4.4 + r, 2.5 + r), bb[0] + 2, bb[0] + 3)
                          + cyl_x(8.6 + r, X_TIP - 2.0, X_TIP + 3.2, 0, Z_STEM))
        w = comp["mic wires"].bounding_box()
        c = Manifold.hull(cyl_x(8.6 + r, X_TIP - 2.0, X_TIP + 3.2, 0, Z_STEM)
                          + cube(w[0], w[3] + r, -8.6 - r, 5.2 + r, Z_STEM - 5.2 - r, Z_STEM + 2.0))
        return a + b + c

    cavity = grow(1.2)
    outer = grow(2.2)
    nose_body = (outer - cavity).trim_by_plane([0, 0, -1], 0.0)
    # opening through the plate and a 1 mm deep rebate on the chest side for the nose's flange
    opening = (cavity ^ cube(-50, 200, -50, 50, -0.5, PLATE + 0.5)).project()
    open_poly = Polygon()
    for c in opening.to_polygons():
        open_poly = open_poly.union(Polygon(np.asarray(c)).buffer(0))
    open_poly = open_poly.buffer(0.2)
    # no flange over the big head: there the head (through felt) closes the opening, and the nose must
    # pass the head when it goes in from the chest side after the chest piece
    head = Point(0.0, 0.0).buffer(BIG_R + 1.0, quad_segs=32)
    flange_poly = open_poly.buffer(2.0)
    plate = plate - v1.prism_z(open_poly, -1.0, PLATE + 1.0) - v1.prism_z(flange_poly.buffer(0.15).difference(head), -1.0, 1.0)
    flange = v1.prism_z(flange_poly.difference(open_poly).difference(head), 0.0, 1.0)
    nose = nose_body + flange - cavity
    nose = nose - cyl_z(BIG_R + 0.8, -20.0, 0.01) - cyl_z(WAIST_R + FELT + 1.5, -20.0, 5.0)
    return plate, nose


# ------------------------------------------------------------- print & pictures --
FLIP = np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 0]], float)
PLATE_A = ("tub", "tub band", "tub logo")                       # ivory + black, one object with three parts
PLATE_B = ("base", "key", "port panel", "sensor pad", "nose")    # all black


def print_pose(parts):
    """Every part as it lies on the bed. The tub's three bodies keep their places relative to each other."""
    out = {}
    tub = parts["tub"] + parts["tub band"] + parts["tub logo"]
    x0, y0, z0, *_ = tub.bounding_box()
    for n in PLATE_A:
        out[n] = parts[n].translate([-x0, -y0, -z0])                # open side down
    for n in PLATE_B:
        m = parts[n].transform(FLIP) if n == "nose" else parts[n]   # the nose on its flange
        x0, y0, z0, *_ = m.bounding_box()
        out[n] = m.translate([-x0, -y0, -z0])
    return out


def pictures(parts, comp):
    import render_concepts as R
    from PIL import Image
    ivory, black = D.IVORY, D.BLACK
    R.COLORS.update({"tub": ivory, "tub band": black, "tub logo": black, "base": black, "key": (0.18, 0.18, 0.19),
                     "port panel": (0.11, 0.11, 0.12), "sensor pad": (0.11, 0.11, 0.12), "nose": (0.18, 0.18, 0.19),
                     "capsule top": ivory, "capsule bottom": (0.22, 0.22, 0.24),
                     "chest piece": (0.80, 0.82, 0.85), "battery": (0.62, 0.66, 0.72), "XIAO": (0.10, 0.36, 0.22),
                     "XIAO plugs": (0.10, 0.10, 0.10), "AD8232": (0.62, 0.12, 0.16), "switch": (0.25, 0.25, 0.27),
                     "MAX30102": (0.42, 0.20, 0.55), "mic": (0.15, 0.35, 0.65), "screws": (0.70, 0.70, 0.72)})
    R.SMOOTH.update({"tub", "tub band", "base", "key", "port panel", "sensor pad", "nose", "chest piece"})
    shown = ("chest piece", "battery", "XIAO", "XIAO plugs", "AD8232", "switch", "MAX30102", "mic", "screws")
    inside = {n: comp[n] for n in shown}
    closed = {**parts, "chest piece": comp["chest piece"]}
    w, h = 900, 620
    tiles = [
        (R.shade(closed, -62, 28, w, h), "închis: dinspre degetul mare și porturi"),
        (R.shade(closed, 58, 24, w, h), "dinspre degete: pernuța SpO2 sub arătător"),
        (R.shade(closed, 180, -60, w, h), "fața de pe piept: capul stetoscopului, nasul, șuruburile"),
    ]
    # exploded, in assembly order
    up = lambda m, dz, dx=0.0, dy=0.0: m.translate([dx, dy, dz])
    ex = {"base": parts["base"], "key": up(parts["key"], 0, -28), "nose": up(parts["nose"], -14),
          "chest piece": up(comp["chest piece"], 0, -28), "capsule top": up(parts["capsule top"], 0, -28),
          "capsule bottom": up(parts["capsule bottom"], 0, -28), "mic": up(comp["mic"], 0, -28),
          "port panel": up(parts["port panel"], 10, 22), "XIAO": up(comp["XIAO"], 10, 22),
          "XIAO plugs": up(comp["XIAO plugs"], 10, 22), "AD8232": up(comp["AD8232"], 10, 22), "switch": up(comp["switch"], 10, 22),
          "sensor pad": up(parts["sensor pad"], 12, 0, 22), "MAX30102": up(comp["MAX30102"], 12, 0, 22),
          "battery": up(comp["battery"], 22), "tub": up(parts["tub"], 52), "tub band": up(parts["tub band"], 52),
          "tub logo": up(parts["tub logo"], 52), "screws": up(comp["screws"], -12)}
    tiles.append((R.shade(ex, -58, 22, w, h), "piesele, în ordinea montajului"))
    # without the tub: what sits on the base
    tiles.append((R.shade({n: parts[n] for n in ("base", "key", "port panel", "sensor pad", "nose")} | inside
                          | {"capsule top": parts["capsule top"], "capsule bottom": parts["capsule bottom"]}, -55, 40, w, h),
                  "fără tub: baterie, XIAO, AD8232, switch, MAX30102"))
    cut = {n: m.trim_by_plane([0, 1, 0], 0.0) for n, m in {**parts, **inside}.items() if not m.is_empty()}
    tiles.append((R.shade(cut, -90, 4, w, h), "secțiune prin mijloc (y = 0)"))
    im = Image.new("RGB", (w * 3, h * 2), (255, 255, 255))
    for k, (a, t) in enumerate(tiles):
        tile = R.label(Image.fromarray(a) if not isinstance(a, Image.Image) else a, t)
        im.paste(tile, ((k % 3) * w, (k // 3) * h))
    im.save(OUT / "enclosure.png")
    print("out/enclosure.png")


def main():
    import time
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import generate as G
    t = time.time()
    parts, comp, g = build()
    print(f"built in {time.time() - t:.0f} s")
    posed = print_pose(parts)
    names = {"tub": "A1-tub-ivory", "tub band": "A2-tub-band-black", "tub logo": "A3-tub-logo-black",
             "base": "B1-base", "key": "B2-key", "port panel": "B3-port-panel", "sensor pad": "B4-sensor-pad", "nose": "B5-nose"}
    for n, m in posed.items():
        tm = G.to_trimesh(m)
        tm.export(OUT / f"{names[n]}.stl")
        bb = m.bounding_box()
        print(f"  {names[n]:20s} watertight={tm.is_watertight}  {bb[3]:.1f} x {bb[4]:.1f} x {bb[5]:.1f} mm  {m.volume() / 1000:.1f} cm3")
    if "--no-pictures" not in sys.argv:
        pictures(parts, comp)


if __name__ == "__main__":
    main()
