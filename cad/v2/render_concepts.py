"""Pictures of the v2 shape concepts: one sheet per concept, plus a side-by-side.

    python render_concepts.py            all three
    python render_concepts.py A          only concept A
"""

from __future__ import annotations

import math
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon as MplPolygon
from PIL import Image, ImageDraw, ImageFont

import concepts
import soap

C = soap if "soap" in sys.argv else concepts
OUT = C.OUT
NAMES = {"Soap": "Săpun", "Oval soap": "Săpun oval", "Soap with finger grooves": "Săpun cu locuri pentru degete"}
BG = np.array([0.965, 0.965, 0.96])

COLORS = {
    "shell": (0.93, 0.91, 0.85),          # PLA Matte Ivory White
    "base": (0.16, 0.30, 0.66),           # PLA Basic Blue
    "chest piece": (0.78, 0.80, 0.83),
    "head clamp": (0.30, 0.30, 0.32),
    "mic capsule": (0.55, 0.35, 0.70),
    "mic plugs": (0.12, 0.12, 0.13),
    "battery": (0.88, 0.72, 0.25),
    "AD8232": (0.80, 0.16, 0.16),
    "XIAO": (0.10, 0.42, 0.33),
    "XIAO plugs": (0.12, 0.12, 0.13),
    "MAX30102": (0.18, 0.58, 0.28),
    "switch": (0.25, 0.25, 0.27),
    "power splices": (0.95, 0.50, 0.15),
}
SHINY = {"chest piece": 0.55, "shell": 0.12, "base": 0.18}
SMOOTH = {"shell", "base", "chest piece"}


def _view(az, el):
    az, el = math.radians(az), math.radians(el)
    fwd = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    up = np.array([0, 0, 1.0]) if abs(fwd[2]) < 0.99 else np.array([1.0, 0, 0])
    right = np.cross(up, fwd)
    right /= np.linalg.norm(right)
    up = np.cross(fwd, right)
    return np.vstack([right, up, fwd])


def _vertex_normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    vn = np.zeros_like(v)
    for k in range(3):
        np.add.at(vn, f[:, k], n)
    ln = np.linalg.norm(vn, axis=1)
    ln[ln == 0] = 1
    return vn / ln[:, None]


def shade(bodies, az, el, w_px=900, h_px=620, frame=None):
    """Smooth-shaded picture of {name: Manifold}, scaled to fit w_px x h_px. Returns an RGB array."""
    rot = _view(az, el)
    tris, tnorm, cols, shiny, smooth = [], [], [], [], []
    for name, m in bodies.items():
        if m.is_empty():
            continue
        mesh = m.to_mesh()
        v = np.asarray(mesh.vert_properties)[:, :3].astype(float)
        f = np.asarray(mesh.tri_verts)
        vn = _vertex_normals(v, f)
        tris.append(v[f] @ rot.T)
        tnorm.append(vn[f] @ rot.T)
        cols.append(np.tile(COLORS.get(name, (0.8, 0.8, 0.8)), (len(f), 1)))
        shiny.append(np.full(len(f), SHINY.get(name, 0.05)))
        smooth.append(np.full(len(f), name in SMOOTH))
    tris, tnorm, cols, shiny, smooth = map(np.concatenate, (tris, tnorm, cols, shiny, smooth))
    pts = tris.reshape(-1, 3)
    lo, hi = (pts.min(0), pts.max(0)) if frame is None else frame
    pad = 0.06
    scale = min(w_px * (1 - 2 * pad) / (hi[0] - lo[0]), h_px * (1 - 2 * pad) / (hi[1] - lo[1]))
    ox = (w_px - (hi[0] - lo[0]) * scale) / 2
    oy = (h_px - (hi[1] - lo[1]) * scale) / 2
    sx = (tris[:, :, 0] - lo[0]) * scale + ox
    sy = (hi[1] - tris[:, :, 1]) * scale + oy
    sz = tris[:, :, 2]
    fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    keep = fn[:, 2] > 0
    sx, sy, sz, tnorm, cols, shiny, smooth, fn = sx[keep], sy[keep], sz[keep], tnorm[keep], cols[keep], shiny[keep], smooth[keep], fn[keep]
    fn /= np.linalg.norm(fn, axis=1)[:, None]

    light = np.array([-0.45, 0.55, 0.70])
    light /= np.linalg.norm(light)
    half = light + np.array([0, 0, 1.0])
    half /= np.linalg.norm(half)
    img = np.tile(BG, (h_px, w_px, 1))
    zbuf = np.full((h_px, w_px), -np.inf)
    for i in range(len(sx)):
        x0, x1 = max(int(sx[i].min()), 0), min(int(sx[i].max()) + 1, w_px - 1)
        y0, y1 = max(int(sy[i].min()), 0), min(int(sy[i].max()) + 1, h_px - 1)
        if x1 < x0 or y1 < y0:
            continue
        ax, ay, bx, by, cx, cy = sx[i][0], sy[i][0], sx[i][1], sy[i][1], sx[i][2], sy[i][2]
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-12:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        l1 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        l2 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        l3 = 1 - l1 - l2
        inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        if not inside.any():
            continue
        z = l1 * sz[i][0] + l2 * sz[i][1] + l3 * sz[i][2]
        zb = zbuf[y0:y1 + 1, x0:x1 + 1]
        upd = inside & (z > zb)
        if not upd.any():
            continue
        if smooth[i]:
            n = l1[..., None] * tnorm[i][0] + l2[..., None] * tnorm[i][1] + l3[..., None] * tnorm[i][2]
            n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
            if (fn[i] @ np.array([0, 0, 1.0])) > 0:
                n = np.where((n @ fn[i])[..., None] < 0.3, fn[i], n)
        else:
            n = np.broadcast_to(fn[i], l1.shape + (3,))
        diff = np.clip(n @ light, 0, 1)
        spec = np.clip(n @ half, 0, 1) ** 40 * shiny[i]
        amb = 0.38 + 0.12 * np.clip(n[..., 2], 0, 1)
        c = cols[i] * (amb + 0.62 * diff)[..., None] + spec[..., None]
        zb[upd] = z[upd]
        img[y0:y1 + 1, x0:x1 + 1][upd] = np.clip(c[upd], 0, 1)
    # outlines where depth jumps
    zz = np.where(np.isinf(zbuf), -1e3, zbuf)
    edge = (np.abs(np.diff(zz, axis=0, prepend=zz[:1])) > 2.0) | (np.abs(np.diff(zz, axis=1, prepend=zz[:, :1])) > 2.0)
    img[edge] *= 0.45
    return (img * 255).astype(np.uint8)


def top_view(c, path):
    """Top view with the outline, the parts inside and where each finger goes."""
    fig, ax = plt.subplots(figsize=(9.0, 6.2), dpi=100)
    for poly in c["outer"].project().to_polygons():
        ax.add_patch(MplPolygon(np.asarray(poly), closed=True, facecolor=COLORS["shell"], edgecolor="#555", lw=1.2))
    for n in ("battery", "AD8232", "XIAO", "XIAO plugs", "MAX30102", "mic capsule", "mic plugs", "switch", "chest piece"):
        for poly in c["parts"][n].project().to_polygons():
            ax.add_patch(MplPolygon(np.asarray(poly), closed=True, facecolor=(*COLORS[n], 0.22),
                                    edgecolor=COLORS[n], lw=0.9, ls="--"))
    sx, sy = c["ports"]["sensor"][:2]
    marks = C.finger_marks(c) if hasattr(C, "finger_marks") else [
        ((8, 0), "palma\n(apasă pe membrană)"),
        ((sx, sy), "arătătorul\npe senzorul SpO2"),
        ((sx - 4, -9), "mijlociul"),
        ((40, 31), "degetul mare"),
        ((42, -31), "inelarul +\ndegetul mic"),
    ]
    for (x, y), t in marks:
        ax.plot(x, y, "o", ms=9, mfc="#d33", mec="white", mew=1.5, zorder=5)
        ax.annotate(t, (x, y), xytext=(6, 6), textcoords="offset points", fontsize=9.5, color="#222", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.85))
    ux, uy, _ = c["ports"]["usb"]
    jx, jy, _ = c["ports"]["jack"]
    wx, wy, _ = c["ports"]["switch"]
    front = C is soap      # ports on the +x end: labels to the right of the marks
    for (x, y), t, d in (((ux, uy), "USB-C", (8, -14)), ((jx, jy), "mufa EKG", (8, 4) if front else (-70, 10)),
                         ((wx, wy), "întrerupător", (8, 6) if front else (-82, -20))):
        ax.plot(x, y, "s", ms=7, mfc="#1d4ed8", mec="white", zorder=5)
        ax.annotate(t, (x, y), xytext=d, textcoords="offset points", fontsize=9.5, color="#1d4ed8", zorder=6)
    if C is soap:
        ax.annotate("", xy=(-48, 42), xytext=(-48, 20), arrowprops=dict(arrowstyle="->", color="#777"))
        ax.text(-60, 44, "spre vârful degetelor", fontsize=8.5, color="#777")
        ax.set_xlim(-62, 125)
    else:
        ax.annotate("", xy=(112, -40), xytext=(85, -40), arrowprops=dict(arrowstyle="->", color="#777"))
        ax.text(84, -44.5, "spre vârful degetelor", fontsize=8.5, color="#777")
        ax.set_xlim(-55, 120)
    ax.set_aspect("equal")
    ax.set_ylim(-48, 48)
    ax.axis("off")
    ax.set_title("de sus (mâna dreaptă)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def label(img, text, size=26):
    im = Image.fromarray(img) if isinstance(img, np.ndarray) else img
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", size)
    except OSError:
        font = ImageFont.load_default()
    d.text((18, 12), text, fill=(40, 40, 40), font=font)
    return im


def sheet(key):
    c = C.build(key)
    shell = c["shell"]
    base = c["base"]
    chest = c["parts"]["chest piece"]
    outside = {"shell": shell, "base": base, "chest piece": chest}
    view_list = getattr(C, "VIEWS", [(35, 28, "din față, stânga"), (215, 24, "din spate, dreapta"),
                                      (90, 2, "din stânga (partea degetului mare)"), (20, -75, "dedesubt (fața de pe piept)")])
    views = [(label(shade(outside, az, el), t), t) for az, el, t in view_list]
    # cut-away: half of the case removed, parts shown
    normal, caz, cel, ctext = getattr(C, "CUT", ([0, 1, 0], -90, 18, "secțiune: piesele înăuntru"))
    cut = {"shell": shell.trim_by_plane(normal, 0.0), "base": base.trim_by_plane(normal, 0.0)}
    cut.update({n: m for n, m in c["parts"].items()})
    views.append((label(shade(cut, caz, cel), ctext), "cut"))
    tv = OUT / f"_top-{key}.png"
    top_view(c, tv)
    views.append((Image.open(tv).convert("RGB").resize((900, 620)), "top"))

    w, h = 900, 620
    title_h = 70
    im = Image.new("RGB", (w * 3, h * 2 + title_h), (255, 255, 255))
    for i, (v, _) in enumerate(views):
        im.paste(v if isinstance(v, Image.Image) else Image.fromarray(v), ((i % 3) * w, title_h + (i // 3) * h))
    bb = c["outer"].bounding_box()
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arialbd.ttf", 36)
    except OSError:
        font = ImageFont.load_default()
    d.text((20, 14), f"Varianta {key}: {NAMES.get(c['name'], c['name'])}  —  {bb[3] - bb[0]:.0f} × {bb[4] - bb[1]:.0f} × {bb[5]:.0f} mm "
                     f"(+ membrana {abs(C.Z_DIAPHRAGM):.1f} mm dedesubt)", fill=(20, 20, 20), font=font)
    path = OUT / f"concept-{key}.png"
    im.save(path)
    tv.unlink()
    az, el, _ = view_list[0]
    hero = shade(outside, az, el, 700, 480)
    return c, path, hero


def main():
    OUT.mkdir(exist_ok=True)
    keys = [k for k in sys.argv[1:] if k in C.CONCEPTS] or list(C.CONCEPTS)
    heroes = []
    for k in keys:
        c, path, hero = sheet(k)
        fit = C.fit_report(c)
        bad = {n: round(v, 1) for n, v in fit.items() if v > 1.0}
        print(f"{path.name}: fit {'ok' if not bad else bad}")
        heroes.append(label(hero, f"{k}: {NAMES.get(c['name'], c['name'])}", 30))
    if len(heroes) > 1:
        im = Image.new("RGB", (700 * len(heroes), 480), (255, 255, 255))
        for i, h in enumerate(heroes):
            im.paste(h, (700 * i, 0))
        name = "soap-side-by-side.png" if C is soap else "concepts-side-by-side.png"
        im.save(OUT / name)
        print(name)


if __name__ == "__main__":
    main()
