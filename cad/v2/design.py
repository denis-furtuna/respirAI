"""Colour schemes and logo placements for the S3 enclosure.

The logo is engraved ENGRAVE mm into the surface. In the pictures the
engraving is either left empty (shadow only) or filled flush with a second
colour, which the P2S prints in one go with the AMS.

    python design.py        writes out/design-colors.png and out/design-logo.png
"""

from __future__ import annotations

import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import affinity
from shapely.geometry import box

import logo
import render_concepts as R
import soap
from concepts import v1

ENGRAVE = 0.6
KEY = "S3"
OUT = soap.OUT

# filament colours (approximate renders of the spools the user has)
IVORY = (0.93, 0.91, 0.85)      # PLA Matte Ivory White
BLACK = (0.14, 0.14, 0.15)      # PLA Basic Black
BLUE = (0.16, 0.30, 0.66)       # PLA Basic Blue
RED = (0.78, 0.15, 0.15)        # PLA Basic Red
YELLOW = (0.98, 0.78, 0.15)     # PLA Basic Sunflower Yellow
MISTY = (0.55, 0.66, 0.78)      # PETG Misty Blue (base only: PETG does not bond to a PLA shell)


def prism_top(shape2d, cx, cy, angle=0.0):
    """The 2D shape placed on the top (seen from above), extruded straight down through the whole body."""
    s = affinity.rotate(shape2d, angle, origin=(0, 0))
    s = affinity.translate(s, cx, cy)
    return v1.prism_z(s, -1.0, 60.0)


def prism_near_side(shape2d, cx, cz):
    """The 2D shape on the thumb side, reading left to right when you face that side."""
    s = affinity.translate(shape2d, cx, cz)
    m = v1.prism_y(s, -60.0, 0.0)
    return m


def prism_far_side(shape2d, cx, cz):
    s = affinity.scale(shape2d, -1, 1, origin=(0, 0))
    s = affinity.translate(s, cx, cz)
    return v1.prism_y(s, 0.0, 60.0)


def engrave(c, skin, prism):
    """Split the shell: the shell with the engraving cut out, and the inlay that fills it."""
    inlay = prism ^ skin
    return c["shell"] - inlay, inlay


def placements(c, skin):
    """Logo layouts: name -> list of prisms (all engraved into the shell)."""
    sx, ys, sz, y_out = c["ports"]["sensor"]
    top_mid = (36.0, 1.5)
    out = {}
    out["L1"] = ("sigla stivuită, pe mijlocul spatelui", [prism_top(logo.stacked(36), *top_mid)])
    out["L2"] = ("pe un rând, de-a lungul spatelui", [prism_top(logo.lockup(16), *top_mid)])
    word = logo.center(logo.word(6.5))
    out["L3"] = ("plămânii pe spate, inhalAI pe latura degetului mare",
                 [prism_top(logo.lungs(30), *top_mid), prism_near_side(word, 58.0, 17.0)])
    return out


def sensor_ring(c):
    """A thin ring around the SpO2 window, so the finger finds it."""
    sx, ys, sz, y_out = c["ports"]["sensor"]
    outer = box(-6.2, -5.0, 6.2, 5.0).buffer(0.8, quad_segs=6)
    inner = box(-4.6, -3.4, 4.6, 3.4).buffer(0.3, quad_segs=6)
    ring = affinity.translate(outer.difference(inner), sx, sz)
    return v1.prism_y(ring, 0.0, 60.0)


SCHEMES = {
    "C1": ("Alb minimal", dict(shell=IVORY, base=IVORY, inlay=BLACK, ring=BLACK)),
    "C2": ("Alb + negru", dict(shell=IVORY, base=BLACK, inlay=BLACK, ring=BLACK)),
    "C3": ("Negru", dict(shell=BLACK, base=BLACK, inlay=IVORY, ring=IVORY)),
    "C4": ("Alb + albastru", dict(shell=IVORY, base=BLUE, inlay=BLUE, ring=BLUE)),
    "C5": ("Doar gravat (fără culoare)", dict(shell=IVORY, base=IVORY, inlay=None, ring=None)),
    "C6": ("Alb + bază Misty Blue", dict(shell=IVORY, base=MISTY, inlay=BLUE, ring=BLUE)),
}


def picture(bodies, colors, az, el, w=900, h=620):
    R.COLORS.update({k: v for k, v in colors.items() if v is not None})
    shown = {k: m for k, m in bodies.items() if not (k in colors and colors[k] is None)}
    return R.shade(shown, az, el, w, h)


def grid(images, titles, cols, w, h, title, path):
    rows = (len(images) + cols - 1) // cols
    head = 70
    im = Image.new("RGB", (cols * w, rows * h + head), (255, 255, 255))
    for i, (a, t) in enumerate(zip(images, titles)):
        tile = R.label(Image.fromarray(a), t, 26)
        im.paste(tile, ((i % cols) * w, head + (i // cols) * h))
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arialbd.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    d.text((20, 16), title, fill=(20, 20, 20), font=font)
    im.save(path)
    print(path.name)


def main():
    c = soap.build(KEY)
    skin = c["outer"] - soap.solid(c["f"], ENGRAVE)
    chest = c["parts"]["chest piece"]
    ring = sensor_ring(c) ^ skin
    places = placements(c, skin)

    # 1. logo placements, one colour scheme (C2)
    imgs, titles = [], []
    colors = SCHEMES["C2"][1]
    for key, (text, prisms) in places.items():
        shell, inlay = c["shell"], None
        for p in prisms:
            shell, part = engrave(dict(c, shell=shell), skin, p)
            inlay = part if inlay is None else inlay + part
        bodies = {"shell": shell - ring, "base": c["base"], "inlay": inlay, "ring": ring, "chest piece": chest}
        imgs.append(picture(bodies, colors, -90, 89.0))
        titles.append(f"{key}: {text} (de sus)")
        imgs.append(picture(bodies, colors, -58, 30))
        titles.append(f"{key}: dinspre degetul mare")
    grid(imgs, titles, 2, 900, 620, "Unde stă sigla (gravată 0,6 mm, umplută cu negru)", OUT / "design-logo.png")

    # 2. colour schemes, logo L1
    text, prisms = places["L1"]
    shell, inlay = engrave(c, skin, prisms[0])
    bodies = {"shell": shell - ring, "base": c["base"], "inlay": inlay, "ring": ring, "chest piece": chest}
    imgs, titles = [], []
    for key, (name, colors) in SCHEMES.items():
        b = dict(bodies)
        if colors["inlay"] is None:          # engraving left empty
            b.pop("inlay")
            b["shell"] = shell
            b.pop("ring")
        imgs.append(picture(b, colors, -62, 34, 700, 480))
        titles.append(f"{key}: {name}")
    grid(imgs, titles, 3, 700, 480, "Culori (forma S3, sigla L1)", OUT / "design-colors.png")


if __name__ == "__main__":
    main()
