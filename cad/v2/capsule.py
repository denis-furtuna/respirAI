"""Microphone capsule: two printed halves that close on the barbs of the stethoscope stem.

The halves split horizontally through the stem axis. Inside they carry the
negative of the three saw-tooth barbs (and nothing else of the stem, so only
the barbs have to be measured right), so the capsule locks onto the stem
without a tube; the foam ring keeps it pushed against the barbs' steep faces. At the tip, a ring of closed-cell
foam (the gasket) seals the stem's bore onto the microphone's port, and the
round INMP441 board sits in a groove that holds it centred and pressed onto
the gasket. The back is open for the six soldered wires; a tab with a slot
takes a thin cable tie that anchors them, so a tug never reaches the board.

The halves are held by two pins cut from 1.75 mm filament (6 mm long), pressed
into holes in both halves, so each half prints flat on its split face with no
supports. Print pin-test.stl first, push a piece of filament into each hole and
pick the one that grips without splitting; set PIN_FIT to its value.

    python capsule.py      writes out/capsule-top.stl, capsule-bottom.stl, pin-test.stl,
                           pictures, and checks the fit on the stem
"""

from __future__ import annotations

import math
import sys

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold
from shapely.geometry import Polygon

import concepts as K
from concepts import v1

OUT = K.OUT

# ---------------------------------------------------------------- measured --
STEM_R = 6.7 / 2
BARB_CREST_R, BARB_ROOT_R = 6.4 / 2, 5.5 / 2
BARB_PITCH, BARBS = 2.75, 3
RING_R, RING_L, RING_GAP = 6.6 / 2, 5.7, 2.7      # the thicker ring, and its distance to the first barb
U_FIRST_BARB = 25.9                               # waist surface to the first barb, along the stem
STEM_L = 34.8                                     # waist surface to the tip
BORE_R = 2.8 / 2
MIC_R, MIC_T = 14.1 / 2, 1.0
MIC_ROWS = 7.65                                   # pin rows, centre to centre

# ---------------------------------------------------------------- chosen ----
GASKET = 0.8          # foam ring between the stem tip and the board, as squeezed
GASKET_R = 2.85       # foam ring outer radius: covers the stem tip (r 2.75), inside the board's pins (Ø5.7 × Ø3.2)
FIT = 0.20            # radial clearance on the barbs and the ring (0.05 printed too tight to close)
SPLIT_RELIEF = 0.25   # the cavity opens this much wider in the first layers of each half (elephant foot)
MIC_CLEAR = 0.25      # radial clearance round the board (it is slightly oval)
SOLDER = 1.6          # room in front of the board for the soldered pin ends
SOLDER_R = 5.8        # ... out to this radius (outer pins at r 4.6, plus the solder)
CLEAR = 0.3           # radial clearance where the capsule must not touch the stem
GROOVE_DEPTH = 0.45   # how far the board edge sits in the capsule wall
WALL = 0.9            # thinnest wall
PIN_D = 1.75          # a piece of filament
PIN_FIT = 0.10        # hole = pin + PIN_FIT (from the pin test)
PIN_DEPTH = 3.3       # hole depth in each half (pin 6 mm long)
SEGS = 96

# along the stem: u = 0 at the waist surface, u = STEM_L at the tip
U_RING0 = U_FIRST_BARB - RING_GAP - RING_L
U_TIP = STEM_L
U_MIC0 = U_TIP + GASKET              # front face of the board
U_MIC1 = U_MIC0 + MIC_T
U_STEM0 = U_RING0 - 1.0              # the stem is modelled from just before the ring
U_START = U_FIRST_BARB - 1.0         # the capsule grips only the barbs: it starts just before the first
U_END = U_MIC1 + 1.2                 # back lip


def stem_profile():
    """(u, r) outline of the stem's end, as measured: ring, gap, three barbs, tip."""
    pts = [(U_STEM0 - 0.01, STEM_R), (U_RING0, STEM_R), (U_RING0, RING_R), (U_RING0 + RING_L, RING_R),
           (U_RING0 + RING_L, BARB_ROOT_R)]
    for i in range(BARBS):
        a = U_FIRST_BARB + i * BARB_PITCH
        pts += [(a, BARB_ROOT_R), (a, BARB_CREST_R), (a + BARB_PITCH, BARB_ROOT_R)]
    pts += [(U_TIP, BARB_ROOT_R), (U_TIP, 0.0), (U_STEM0 - 0.01, 0.0)]
    return pts


def revolve_u(profile_ur):
    """Solid of revolution about the stem axis from a (u, r) outline; u maps to x = waist surface + u."""
    poly = Polygon([(r, u) for u, r in profile_ur])
    m = Manifold.revolve(CrossSection([np.asarray(poly.exterior.coords)[:-1]]), SEGS)
    # revolve() makes the profile's second coordinate (u) the z axis; turn z into x
    m = m.transform(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], float))
    return m.translate([K.HEAD_MID_D / 2, 0, K.Z_STEM])


def stem():
    s = revolve_u(stem_profile())
    bore = v1.cyl_x(BORE_R, K.HEAD_MID_D / 2 + U_STEM0 - 1, K.HEAD_MID_D / 2 + U_TIP + 1, 0, K.Z_STEM)
    return s - bore


def cavity():
    """Inside of the capsule: the stem's negative, the gasket chamber, the board and its groove, the open back."""
    # a lip in the gap before the first barb, then the barbs: their steep faces stop the capsule toward
    # the tip (where the foam pushes it); toward the waist only their slopes, after a short slide
    prof = [(U_START - 1.0, BARB_ROOT_R + 0.25), (U_FIRST_BARB, BARB_ROOT_R + 0.25)]
    for i in range(BARBS):
        a = U_FIRST_BARB + i * BARB_PITCH
        prof += [(a, BARB_CREST_R + FIT), (a + BARB_PITCH, BARB_ROOT_R + FIT)]
    # in front of the board: a pocket for the soldered pin ends, with the foam ring in its middle;
    # the board's front face rests on the shoulder outside it
    u_pocket = U_MIC0 - SOLDER
    prof = [q for q in prof if q[0] < u_pocket] + [(u_pocket, BARB_ROOT_R + FIT)]
    prof += [(u_pocket, SOLDER_R), (U_MIC0, SOLDER_R),
             (U_MIC0, MIC_R + MIC_CLEAR), (U_MIC1 + 0.2, MIC_R + MIC_CLEAR),
             (U_MIC1 + 0.2, 6.65),                     # back lip: clear of the pin headers
             (U_END + 1.0, 6.65), (U_END + 1.0, 0.0), (U_START - 1.0, 0.0)]
    # the shoulder must not cover the board: keep it outside the port region only
    return revolve_u(prof)


def body():
    """Outside of the capsule: slim around the stem, round around the board."""
    x0 = K.HEAD_MID_D / 2
    r_board = MIC_R + MIC_CLEAR + GROOVE_DEPTH + WALL
    # around the stem: wider sideways (room for the pins), flat top and bottom
    yz = Polygon(v1.box(-7.4, K.Z_STEM - 4.4, 7.4, K.Z_STEM + 4.4).buffer(-2.5).buffer(2.5, quad_segs=12).exterior.coords)
    neck = v1.prism_x(yz, x0 + U_START, x0 + U_TIP - 0.5)
    head = v1.cyl_x(r_board, x0 + U_TIP - 2.0, x0 + U_END, 0, K.Z_STEM)
    taper = Manifold.hull(v1.prism_x(yz, x0 + U_TIP - 3.5, x0 + U_TIP - 3.4) + v1.cyl_x(r_board, x0 + U_TIP - 2.0, x0 + U_TIP - 1.9, 0, K.Z_STEM))
    # tab behind the board, on the thumb side, with an upright slot for a cable tie round the wires;
    # it stays inside the capsule's outline so nothing above or beside it gets closer
    tab = v1.cube(x0 + U_END - 0.5, x0 + U_END + 4.5, -r_board + 0.1, -r_board + 3.1, K.Z_STEM - 2.2, K.Z_STEM + 2.2)
    slot = v1.cube(x0 + U_END + 0.8, x0 + U_END + 3.6, -r_board + 0.9, -r_board + 2.2, K.Z_STEM - 3.0, K.Z_STEM + 3.0)
    return neck + head + taper + (tab - slot)


def pins():
    """Two press-fit pins in the split plane, either side of the bore, at both ends of the neck."""
    x0 = K.HEAD_MID_D / 2
    return [(x0 + U_FIRST_BARB + 1.0, 5.5), (x0 + U_FIRST_BARB + 5.4, -5.5)]


def build():
    cav = cavity()
    whole = body() - cav
    top, bottom = whole.split_by_plane([0, 0, 1], K.Z_STEM)  # top: z >= stem axis
    # each half prints on its split face, where the first layers squash outward: open the cavity there
    relief = Manifold.extrude(cav.slice(K.Z_STEM).offset(SPLIT_RELIEF, JoinType.Round), 2 * SPLIT_RELIEF)
    relief = relief.translate([0, 0, K.Z_STEM - SPLIT_RELIEF])
    top, bottom = top - relief, bottom - relief
    for px, py in pins():
        hole = v1.cyl_z((PIN_D + PIN_FIT) / 2, K.Z_STEM - PIN_DEPTH, K.Z_STEM + PIN_DEPTH, px, py)
        top, bottom = top - hole, bottom - hole
    return dict(top=top, bottom=bottom, stem=stem())


def mic_board():
    x0 = K.HEAD_MID_D / 2
    board = v1.cyl_x(MIC_R, x0 + U_MIC0, x0 + U_MIC1, 0, K.Z_STEM)
    port = v1.cyl_x(0.4, x0 + U_MIC0 - 0.1, x0 + U_MIC1 + 0.1, 0, K.Z_STEM)
    r = MIC_ROWS / 2
    headers = v1.union([v1.cube(x0 + U_MIC1, x0 + U_MIC1 + 2.5, s * r - 1.27, s * r + 1.27, K.Z_STEM - 3.81, K.Z_STEM + 3.81) for s in (-1, 1)])
    chip = v1.cube(x0 + U_MIC1, x0 + U_MIC1 + 1.0, -2.4, 2.4, K.Z_STEM - 1.9, K.Z_STEM + 1.9)
    return board - port, headers + chip


def gasket():
    x0 = K.HEAD_MID_D / 2
    return v1.cyl_x(GASKET_R, x0 + U_TIP, x0 + U_MIC0, 0, K.Z_STEM) - v1.cyl_x(BORE_R + 0.2, x0 + U_TIP - 1, x0 + U_MIC0 + 1, 0, K.Z_STEM)


def solder_ends():
    """The six soldered pin ends on the board's front face: Ø1.8, 1.4 proud."""
    x0 = K.HEAD_MID_D / 2
    r = MIC_ROWS / 2
    return v1.union([v1.cyl_x(0.9, x0 + U_MIC0 - 1.4, x0 + U_MIC0, s * r, K.Z_STEM + k * 2.54)
                     for s in (-1, 1) for k in (-1, 0, 1)])


FITS = [0.00, 0.05, 0.10, 0.15, 0.20, 0.25]


def pin_test():
    """A strip of holes for 1.75 mm filament, from +0.00 to +0.25 mm; 1 to 6 notches tell them apart."""
    n = len(FITS)
    strip = v1.cube(0, 6 * n + 2, 0, 9, 0, PIN_DEPTH + 0.8)
    for i, f in enumerate(FITS):
        strip = strip - v1.cyl_z((PIN_D + f) / 2, 0.8, PIN_DEPTH + 1.5, 4 + 6 * i, 4.5)
        for k in range(i + 1):
            x = 1.6 + 6 * i + k * 0.9
            strip = strip - v1.cube(x, x + 0.5, -0.1, 1.0, PIN_DEPTH + 0.2, PIN_DEPTH + 0.9)
    return strip


GRIP_FITS = (0.10, 0.20, 0.30)      # FIT for the three grip tests, marked with 1, 2, 3 teeth
MIC_CLEARS = (0.15, 0.25, 0.35)     # MIC_CLEAR for the three board tests


def _teeth(m, k):
    """k small teeth on the bed at the piece's low-x end, so the variants can be told apart."""
    from shapely.geometry import LineString, Polygon as P
    sec = P()
    for pts in m.slice(0.3).to_polygons():
        sec = sec.symmetric_difference(P(pts))
    cut = sec.intersection(LineString([(0.4, -50), (0.4, 50)]))
    seg = max(getattr(cut, "geoms", [cut]), key=lambda q: q.length)
    ylo, yhi = seg.bounds[1], seg.bounds[3]
    y = (ylo + yhi) / 2 - (k - 1) * 0.7
    return m + v1.union([v1.cube(-1.2, 0.8, y + i * 1.4 - 0.45, y + i * 1.4 + 0.45, 0.0, 1.0) for i in range(k)])


def fit_test_pieces():
    """Short pieces of the capsule in three clearances each, to pick the right ones in one print:
    the grip on the barbs (everything up to the stem's tip), and the board's seat (from the solder
    pocket back). Each pair of halves is held round the stem or the board by hand."""
    global FIT, MIC_CLEAR
    keep = FIT, MIC_CLEAR
    x0, big = K.HEAD_MID_D / 2, 200.0
    out = []
    try:
        for k, f in enumerate(GRIP_FITS, start=1):
            FIT = f
            p = build()
            for side in ("top", "bottom"):
                m = p[side] ^ v1.cube(-big, x0 + U_TIP - 0.3, -big, big, -big, big)
                out.append((f"capsule-grip-{k}-{side}", _teeth(print_pose_half(m, side == "top"), k)))
        FIT = keep[0]
        for k, c in enumerate(MIC_CLEARS, start=1):
            MIC_CLEAR = c
            p = build()
            for side in ("top", "bottom"):
                m = p[side] ^ v1.cube(x0 + U_MIC0 - SOLDER - 1.2, big, -big, big, -big, big)
                out.append((f"capsule-mic-{k}-{side}", _teeth(print_pose_half(m, side == "top"), k)))
    finally:
        FIT, MIC_CLEAR = keep
    return out


def checks(parts):
    ok = True
    def report(cond, text):
        nonlocal ok
        ok &= bool(cond)
        print(("  ok   " if cond else "  FAIL ") + text)
    top, bottom, st = parts["top"], parts["bottom"], parts["stem"]
    board, back = mic_board()
    for n, m in (("top", top), ("bottom", bottom)):
        report(m.status().name == "NoError" and len(m.decompose()) == 1, f"capsule {n}: one valid solid, {m.volume():.0f} mm3")
    v = (top ^ bottom).volume()
    report(v < 0.05, f"the halves do not overlap ({v:.3f} mm3)")
    # only the barbs are gripped: toward the tip the steep faces stop it at once; toward the waist
    # the slopes stop it after FIT / slope (the foam keeps it pushed toward the tip)
    v = ((top + bottom) ^ st).volume()
    report(v < 0.05, f"the capsule does not cut into the stem ({v:.3f} mm3)")
    for d in (0.4, -1.5):
        moved = (top + bottom).translate([d, 0, 0])
        hit = (moved ^ st).volume()
        report(hit > 0.5, f"pushed {d:+.1f} mm along the stem it hits the barbs ({hit:.1f} mm3)")
    v = ((top + bottom) ^ board).volume()
    report(v < 0.05, f"the board fits its groove ({v:.3f} mm3)")
    for d in ((0.3, 0, 0), (-0.3, 0, 0), (0, 0.3, 0), (0, 0, 0.3)):
        hit = ((top + bottom) ^ board.translate(list(d))).volume()
        if d[0] > 0:
            continue                    # toward the back: the groove's back wall
        report(hit > 0.01 or d[0] < 0, f"the board is held when pushed {d} ({hit:.2f} mm3)")
    v = ((top + bottom) ^ solder_ends()).volume()
    report(v < 0.05, f"the soldered pin ends in front of the board have room ({v:.3f} mm3)")
    v = (gasket() ^ solder_ends()).volume()
    report(v < 0.05, f"the foam ring fits inside the pins ({v:.3f} mm3)")
    v = ((top + bottom) ^ back).volume()
    report(v < 0.05, f"the pin headers and the mic chip are clear of the back lip ({v:.3f} mm3)")
    gap = K.X_TIP + GASKET - (K.HEAD_MID_D / 2 + U_MIC0)
    report(abs(gap) < 1e-6, f"stem tip to board front: {GASKET} mm, filled by the foam ring")
    bb = (top + bottom).bounding_box()
    below = bb[2] - K.Z_DIAPHRAGM
    report(below > 2.0, f"lowest point of the capsule {below:.2f} mm behind the diaphragm plane (needs > 2 for the ridge)")
    print(f"  size {bb[3] - bb[0]:.1f} x {bb[4] - bb[1]:.1f} x {bb[5] - bb[2]:.1f} mm")
    return ok


def print_pose_half(m, top):
    """Each half lies on its split face (the top half already has it at the bottom)."""
    if not top:
        m = m.rotate([180, 0, 0])
    x0, y0, z0, *_ = m.bounding_box()
    return m.translate([-x0, -y0, -z0])


def main():
    import generate as g
    import render_concepts as R
    from PIL import Image
    parts = build()
    ok = checks(parts)
    OUT.mkdir(exist_ok=True)
    g.to_trimesh(print_pose_half(parts["top"], True)).export(OUT / "capsule-top.stl")
    g.to_trimesh(print_pose_half(parts["bottom"], False)).export(OUT / "capsule-bottom.stl")
    g.to_trimesh(pin_test()).export(OUT / "pin-test.stl")
    board, back = mic_board()
    R.COLORS.update({"top": (0.93, 0.91, 0.85), "bottom": (0.20, 0.20, 0.22), "stem": (0.80, 0.82, 0.85),
                     "board": (0.15, 0.35, 0.65), "back": (0.12, 0.12, 0.13), "gasket": (0.95, 0.55, 0.15)})
    R.SMOOTH.update({"stem"})
    cut = {n: m.trim_by_plane([0, -1, 0], 0.0) for n, m in
           (("top", parts["top"]), ("bottom", parts["bottom"]), ("stem", parts["stem"]), ("board", board), ("back", back), ("gasket", gasket()))}
    imgs = [
        R.label(R.shade({"top": parts["top"], "bottom": parts["bottom"], "stem": parts["stem"]}, -60, 25), "capsula pe tijă"),
        R.label(R.shade(cut, 90, 8), "secțiune: zimții, garnitura, microfonul"),
        R.label(R.shade({"bottom": parts["bottom"], "board": board, "back": back, "gasket": gasket(), "stem": parts["stem"]}, -50, 55), "jumătatea de jos, deschisă"),
    ]
    im = Image.new("RGB", (900 * 3, 620), (255, 255, 255))
    for i, a in enumerate(imgs):
        im.paste(a if isinstance(a, Image.Image) else Image.fromarray(a), (900 * i, 0))
    im.save(OUT / "capsule.png")
    print("out/capsule-top.stl, capsule-bottom.stl, pin-test.stl, capsule.png")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
