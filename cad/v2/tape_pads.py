"""Where the felt (or 1 mm double-sided foam tape) goes, and how to cut it from a 19 mm roll.

The pads are sized from the model so each one lies fully on plastic. The picture shows them on the
real parts, plus a cutting plan for one 19 mm wide strip of tape.

    python tape_pads.py      writes out/tape-pads.png
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFont
from shapely import affinity
from shapely.geometry import Point, Polygon, box

import capsule as CAP
import enclosure as E
import render_concepts as R
from concepts import v1

TAPE_W = 19.0
T = 1.0                 # pad thickness as drawn
ORANGE = (0.95, 0.52, 0.12)


def rect(ang, r, length, width):
    """A pad length (along the circle) x width (across it), centred at radius r and angle ang."""
    p = Polygon([(-width / 2, -length / 2), (width / 2, -length / 2), (width / 2, length / 2), (-width / 2, length / 2)])
    a = math.radians(ang)
    return affinity.translate(affinity.rotate(p, ang, origin=(0, 0)), r * math.cos(a), r * math.sin(a))


def pads():
    """name -> (pieces as 3D solids in place, size label, how many)"""
    r_in = E.WAIST_R + E.FELT + 0.2
    top = E.Z_SMALL0 - E.FELT - 0.3
    under_big = [rect(a, 17.4, 8, 9) for a in (50, 90, 270, 310)]      # 8 along the circle: two side by side do not touch
    on_key = box(-21.5, -4.0, -12.5, 4.0)
    ring_top = [rect(a, 13.4, 10, 3) for a in (70, 290, 180)]
    wall = Point(0, 0).buffer(r_in, quad_segs=64).difference(Point(0, 0).buffer(r_in - T, quad_segs=64))
    walls = [wall.intersection(box(-1, 4.5, 30, 30)), wall.intersection(box(-1, -30, 30, -4.5)),
             wall.intersection(box(-30, -11.6, -5, 11.6))]
    bx0, by0, bz = E.BAT_X0, E.BAT_Y0, E.Z_BAT0 + E.BAT_T
    battery = [box(bx0 + 1.5 + i * 19.2, by0 + 1.0, bx0 + 1.5 + i * 19.2 + TAPE_W, by0 + 49.0) for i in range(3)]
    z = v1.prism_z
    return {
        "A": ([z(p, -T, 0.0) for p in under_big], "8 × 9", 4),
        "B": ([z(on_key, -T, 0.0)], "9 × 8", 1),
        "C": ([z(p, top, top + T) for p in ring_top], "10 × 3", 3),
        "D": ([z(walls[0], E.PLATE, top), z(walls[1], E.PLATE, top)], "16 × 3,5", 2),
        "E": ([z(walls[2], E.PLATE, top)], "27 × 3,5", 1),
        "F": ([z(p, bz, bz + T) for p in battery], "48 × 19", 3),
    }


def views(parts, comp):
    P = pads()
    base, key = parts["base"], parts["key"]
    clip = v1.cube(-30, 30, -30, 30, -10, 40)
    R.COLORS.update({"base": (0.30, 0.30, 0.32), "key": (0.45, 0.45, 0.48), "pad": ORANGE,
                     "battery": (0.62, 0.66, 0.72), "stem": (0.80, 0.82, 0.85), "capsule": (0.30, 0.30, 0.32),
                     "mic": (0.15, 0.35, 0.65)})
    R.SMOOTH.update({"base", "key", "stem"})
    pad = lambda *ks: E.union([m for k in ks for m in P[k][0]])
    tiles = [
        (R.shade({"base": base ^ clip, "key": key, "pad": pad("A", "B")}, 160, -55, 900, 620),
         "1. Dedesubt, pe fața dinspre piept (sub capul mare): A ×4 pe bază, B ×1 pe cheie"),
        (R.shade({"base": base ^ clip, "key": key, "pad": pad("C", "D", "E")}, -30, 50, 900, 620),
         "2. Pe inel (sub capul mic): C ×3. Pe interiorul inelului: D ×2 pe bază, E ×1 pe cheie"),
        (R.shade({"battery": comp["battery"], "pad": pad("F")}, -35, 45, 900, 620),
         "3. Peste baterie: F ×3, una lângă alta"),
    ]
    # the mic gasket, in the cut capsule
    p = CAP.build()
    half = v1.cube(-100, 100, 0, 100, -100, 100)
    gasket = CAP.gasket()
    board, back = CAP.mic_board()
    tiles.append((R.shade({"capsule": p["bottom"] - half, "stem": p["stem"] - half, "pad": gasket - half,
                           "mic": (board + back) - half}, -90, 10, 900, 620),
                  "4. Garnitura microfonului: G, inel Ø5,7 / Ø3,2, pe vârful tijei"))
    return [R.label(img, text, 22) for img, text in tiles]


def cutting_plan(P):
    """The pieces laid out on a 19 mm strip, to scale."""
    s = 9.0
    pieces = []          # (x, y, length along the tape, width across it, label)
    x = 0.0
    for i in range(2):                                   # A: 4 pads, two across the tape
        pieces += [(x + i * 8.5, 0.0, 8, 9, "A"), (x + i * 8.5, 9.6, 8, 9, "A")]
    x += 17.5
    pieces += [(x, 0.0, 9, 8, "B")] + [(x, 8.4 + k * 3.4, 10, 3, "C") for k in range(3)]
    x += 11.0
    pieces += [(x, 0.0, 27, 3.5, "E"), (x, 3.9, 16, 3.5, "D"), (x, 7.8, 16, 3.5, "D"), (x + 17, 4.2, 6, 6, "G")]
    x += 28.0
    f_start = x
    for i in range(3):
        pieces.append((x + i * 48.5, 0.0, 48, 19, "F"))
    length = x + 3 * 48.5
    margin, top = 40, 70
    W = int(3 * 48.5 * s + 2 * margin)
    im = Image.new("RGB", (W, 520), (255, 255, 255))
    d = ImageDraw.Draw(im)
    try:
        f, fs = ImageFont.truetype("arial.ttf", 22), ImageFont.truetype("arial.ttf", 16)
    except OSError:
        f = fs = ImageFont.load_default()
    d.text((margin, 15), f"5. Cum tai: totul iese din ~{length / 10:.0f} cm de bandă lată de 19 mm (desen la scară, mm)", fill=(0, 0, 0), font=f)
    # two rows: the small pads first, then the battery pieces
    split = f_start
    rows = [(0.0, split), (split, length)]
    for r, (a, b) in enumerate(rows):
        y0 = top + r * 220
        d.rectangle([margin, y0, margin + (b - a) * s, y0 + TAPE_W * s], outline=(120, 120, 120), fill=(245, 236, 220))
        for px, py, L, w, t in pieces:
            if not (a <= px < b):
                continue
            x0, yy = margin + (px - a) * s, y0 + py * s
            if t == "G":
                d.ellipse([x0, yy, x0 + L * s, yy + w * s], fill=(242, 133, 31), outline=(0, 0, 0))
                d.ellipse([x0 + 1.25 * s, yy + 1.25 * s, x0 + 4.75 * s, yy + 4.75 * s], fill=(245, 236, 220), outline=(0, 0, 0))
            else:
                d.rectangle([x0, yy, x0 + L * s, yy + w * s], fill=(242, 133, 31), outline=(0, 0, 0))
            size = P[t][1] if t != "G" else "Ø5,7"
            d.text((x0 + L * s / 2, yy + w * s / 2), t if w < 6 else f"{t}\n{size}", fill=(0, 0, 0), font=fs, anchor="mm", align="center")
    legend = "  ".join(f"{k} = {P[k][1]} ×{P[k][2]}" for k in "ABCDEF") + "   G = inel Ø5,7 / Ø3,2"
    d.text((margin, top + 2 * 220 - 30), legend, fill=(0, 0, 0), font=fs)
    return im


def main():
    parts, comp, g = E.build()
    P = pads()
    tiles = views(parts, comp)
    plan = cutting_plan(P)
    W = max(1800, plan.width)
    im = Image.new("RGB", (W, 2 * 620 + plan.height + 120), (255, 255, 255))
    for i, t in enumerate(tiles):
        im.paste(t if isinstance(t, Image.Image) else Image.fromarray(t), (900 * (i % 2), 620 * (i // 2)))
    im.paste(plan, (0, 2 * 620))
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        f = ImageFont.load_default()
    rules = ("Lipește fiecare bucată cu o față și LASĂ hârtia de protecție pe fața de sus (să nu se lipească de stetoscop sau baterie). "
             "Excepție: garnitura G, fără hârtie pe nicio față.")
    d.text((40, 2 * 620 + plan.height + 30), rules, fill=(0, 0, 0), font=f)
    d.text((40, 2 * 620 + plan.height + 65), "Taie cu cutterul pe lângă o riglă, cu hârtia în sus; fâșiile D și E (3,5 mm) se taie mai ușor cu foarfeca. "
           "Gaura din G: un cui de ~3 mm încălzit.", fill=(0, 0, 0), font=f)
    im.save(E.OUT / "tape-pads.png")
    print("out/tape-pads.png", im.size)


if __name__ == "__main__":
    main()
