"""Sketch of how the S3 enclosure is split into printed parts (for agreeing on it, not for printing).

    python arch.py      writes out/arch.png
"""

from __future__ import annotations

from PIL import Image

import design as D
import logo
import render_concepts as R
import soap
from concepts import v1

PLATE = 2.4
SEAM = 0.3
PORT_X, PORT_TOP = 78.0, 28.0                 # port panel: the end below this height
SENSOR_X0, SENSOR_X1, SENSOR_TOP = -13.0, 13.0, 21.0


def main():
    c = soap.build("S3")
    skin_logo = c["outer"] - soap.solid(c["f"], D.ENGRAVE)
    big = 200.0
    port_box = v1.cube(PORT_X, big, -big, big, PLATE, PORT_TOP)
    sensor_box = v1.cube(SENSOR_X0, SENSOR_X1, 10.0, big, PLATE, SENSOR_TOP)
    grow = lambda lo, hi: v1.cube(*lo, *hi)
    port_cut = v1.cube(PORT_X - SEAM, big, -big, big, PLATE - 1, PORT_TOP + SEAM)
    sensor_cut = v1.cube(SENSOR_X0 - SEAM, SENSOR_X1 + SEAM, 10.0, big, PLATE - 1, SENSOR_TOP + SEAM)

    skin = c["shell"] + c["base"]
    base = skin.trim_by_plane([0, 0, -1], -PLATE) + c["base"].trim_by_plane([0, 0, -1], -PLATE)
    port = skin ^ port_box
    sensor = skin ^ sensor_box
    tub = skin.trim_by_plane([0, 0, 1], PLATE + SEAM) - port_cut - sensor_cut
    band = tub.trim_by_plane([0, 0, -1], -8.4)
    tub = tub.trim_by_plane([0, 0, 1], 8.4)

    # logo L3: lungs on top, the word on the thumb side, both filled black
    lungs = D.prism_top(logo.lungs(30), 36.0, 1.5) ^ skin_logo
    word = D.prism_near_side(logo.center(logo.word(6.5)), 58.0, 17.0) ^ skin_logo
    tub = tub - lungs - word

    black = D.BLACK
    R.COLORS.update({"tub": D.IVORY, "band": black, "base": black, "port": (0.10, 0.10, 0.11),
                     "sensor": (0.10, 0.10, 0.11), "inlay": black})
    bodies = {"tub": tub, "band": band, "base": base, "port": port, "sensor": sensor,
              "inlay": (lungs + word), "chest piece": c["parts"]["chest piece"]}
    imgs = [
        R.label(R.shade(bodies, -62, 30), "dinspre degetul mare și capătul cu porturi"),
        R.label(R.shade(bodies, 62, 24), "dinspre degete (pernuța neagră = senzorul SpO2)"),
    ]
    # exploded: base and panels pulled down / out
    ex = {"tub": (tub + band).translate([0, 0, 22]), "inlay": (lungs + word).translate([0, 0, 22]),
          "port": port.translate([16, 0, 8]), "sensor": sensor.translate([0, 14, 6]),
          "base": base, "chest piece": c["parts"]["chest piece"]}
    R.COLORS["tub"] = D.IVORY
    imgs.append(R.label(R.shade({**ex, "band": band.translate([0, 0, 22])}, -55, 22), "piesele, desfăcute"))
    im = Image.new("RGB", (900 * 3, 620), (255, 255, 255))
    for i, a in enumerate(imgs):
        im.paste(a, (900 * i, 0))
    im.save(soap.OUT / "arch.png")
    print("out/arch.png")


if __name__ == "__main__":
    main()
