"""The inhalAI logo as 2D outlines (mm), ready to be engraved into the enclosure.

The lungs come from the app's icon (app/img/lungs.png on main), traced and
thickened so that no line is thinner than a 0.4 mm nozzle can print. The word
is set in Century Gothic, the closest font on this machine to the one in the
logo: "inhal" regular, "AI" bold.

    python logo.py      writes out/logo-preview.png
"""

from __future__ import annotations

import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from contourpy import contour_generator
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from PIL import Image
from scipy import ndimage
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = HERE / "out"
LUNGS_PNG = HERE / "lungs.png"
FONT_REGULAR = Path("C:/Windows/Fonts/GOTHIC.TTF")
FONT_BOLD = Path("C:/Windows/Fonts/GOTHICB.TTF")
MIN_LINE = 0.9          # mm: thinnest line after thickening


def _even_odd(rings):
    """Polygons with holes from a set of closed rings (even-odd rule)."""
    polys = []
    for r in rings:
        if len(r) >= 4:
            p = Polygon(r)
            polys.append(p if p.is_valid else p.buffer(0))
    polys.sort(key=lambda p: -p.area)
    out = Polygon()
    for p in polys:
        out = out.symmetric_difference(p)
    return out


def _lungs_png():
    if not LUNGS_PNG.exists():
        data = subprocess.run(["git", "-C", str(REPO), "show", "origin/main:app/img/lungs.png"],
                              capture_output=True, check=True).stdout
        LUNGS_PNG.write_bytes(data)
    return LUNGS_PNG


def _thin(mask):
    """Zhang-Suen thinning: the one-pixel centre line of every stroke."""
    img = np.pad(mask.astype(np.uint8), 1)
    while True:
        changed = False
        for step in (0, 1):
            p = img
            n = [np.roll(np.roll(p, dy, 0), dx, 1) for dy, dx in
                 ((1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1))]
            # neighbours P2..P9 clockwise from north: north is row - 1
            P2, P3, P4, P5, P6, P7, P8, P9 = n
            B = sum(n)
            seq = [P2, P3, P4, P5, P6, P7, P8, P9, P2]
            A = sum(((seq[i] == 0) & (seq[i + 1] == 1)).astype(np.uint8) for i in range(8))
            if step == 0:
                cond = (P2 * P4 * P6 == 0) & (P4 * P6 * P8 == 0)
            else:
                cond = (P2 * P4 * P8 == 0) & (P2 * P6 * P8 == 0)
            rm = (p == 1) & (B >= 2) & (B <= 6) & (A == 1) & cond
            if rm.any():
                img = img.copy()
                img[rm] = 0
                changed = True
        if not changed:
            return img[1:-1, 1:-1]


@lru_cache(maxsize=None)
def _lungs_centrelines():
    """The icon's strokes as centre lines, in image pixels (x right, y up), and the stroke width."""
    a = np.asarray(Image.open(_lungs_png()).convert("RGBA")).astype(float)
    up = 2
    mask = ndimage.zoom((a[..., 3] > 128).astype(float), up, order=1) > 0.5
    mask = ndimage.binary_opening(mask, iterations=1)
    skel = _thin(mask)
    ys, xs = np.nonzero(skel)
    on = set(zip(ys.tolist(), xs.tolist()))
    segs = []
    for y, x in on:
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            if (y + dy, x + dx) in on:
                segs.append(((x / up, -y / up), ((x + dx) / up, -(y + dy) / up)))
    return segs


@lru_cache(maxsize=None)
def lungs(width: float, line: float = MIN_LINE):
    """The lungs icon, `width` mm wide, drawn with an even `line` mm stroke, centred on the origin."""
    from shapely.geometry import MultiLineString
    segs = _lungs_centrelines()
    pts = np.array([p for s in segs for p in s])
    s = width / (pts[:, 0].max() - pts[:, 0].min() + 6.5)       # the original strokes are ~6.5 px wide
    lines = MultiLineString([[(a[0] * s, a[1] * s), (b[0] * s, b[1] * s)] for a, b in segs])
    shape = unary_union(lines).buffer(line / 2, quad_segs=8)
    shape = shape.simplify(0.02)
    return center(shape)


def _glyphs(text, font, size):
    path = TextPath((0, 0), text, size=size, prop=FontProperties(fname=str(font)))
    return _even_odd([np.asarray(p) for p in path.to_polygons()]), path.get_extents().width


@lru_cache(maxsize=None)
def word(cap_height: float):
    """'inhalAI' with the capital A about `cap_height` mm tall, baseline at y = 0, starting at x = 0."""
    size = cap_height / 0.72
    a, wa = _glyphs("inhal", FONT_REGULAR, size)
    b, _ = _glyphs("AI", FONT_BOLD, size)
    gap = size * 0.06
    b = affinity.translate(b, a.bounds[2] + gap - b.bounds[0], 0)
    shape = unary_union([a, b])
    return shape.simplify(0.02)


def center(shape):
    x0, y0, x1, y1 = shape.bounds
    return affinity.translate(shape, -(x0 + x1) / 2, -(y0 + y1) / 2)


def stacked(width: float):
    """Lungs above the word, `width` mm wide overall."""
    lu = lungs(width * 0.80)
    w = word(width * 0.155)
    w = affinity.scale(w, width / (w.bounds[2] - w.bounds[0]), width / (w.bounds[2] - w.bounds[0]), origin=(0, 0))
    w = center(w)
    lu = center(lu)
    gap = width * 0.08
    lu = affinity.translate(lu, 0, (w.bounds[3] - w.bounds[1]) / 2 + gap + (lu.bounds[3] - lu.bounds[1]) / 2)
    return center(unary_union([lu, w]))


def lockup(height: float):
    """Lungs left of the word, `height` mm tall (the lungs' height)."""
    lu = center(lungs(height * 407 / 300))
    w = word(height * 0.62)
    w = affinity.translate(w, -w.bounds[0], -(w.bounds[1] + w.bounds[3]) / 2)
    w = affinity.translate(w, lu.bounds[2] + height * 0.35, 0)
    return center(unary_union([lu, w]))


def _plot(ax, shape, title):
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MPath
    geoms = shape.geoms if isinstance(shape, MultiPolygon) else [shape]
    for g in geoms:
        verts, codes = [], []
        for ring in [g.exterior, *g.interiors]:
            c = np.asarray(ring.coords)
            verts += list(c)
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(verts, codes), fc="#16325c", ec="none"))
    ax.set_aspect("equal")
    ax.autoscale()
    ax.set_title(title, fontsize=10)
    ax.grid(True, lw=0.3, alpha=0.4)


if __name__ == "__main__":
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    OUT.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), dpi=110)
    _plot(axes[0], lungs(30), "plămânii, 30 mm lățime, linie de 0,9 mm")
    _plot(axes[1], stacked(36), "stivuit, 36 mm")
    _plot(axes[2], lockup(15), "pe un rând, 15 mm înălțime")
    fig.tight_layout()
    fig.savefig(OUT / "logo-preview.png")
    print("out/logo-preview.png")
