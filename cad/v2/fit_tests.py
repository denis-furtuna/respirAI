"""Small test prints cut from the real enclosure parts, to check every holder before printing the box.

Each test piece is the exact geometry of the final part in that spot, so whatever fits here fits
in the enclosure. Print them, fit the real components, and report what is tight or loose.

    python fit_tests.py      writes out/tests/T*.stl and out/tests/fit-tests.png
"""

from __future__ import annotations

import sys

import numpy as np

from shapely.geometry import Point, box
from shapely.ops import unary_union

import enclosure as E
import generate as G
from concepts import v1

OUT = E.OUT / "tests"
BIG = 200.0


def on_bed(m, flip=False):
    if flip:
        m = m.transform(E.FLIP)
    x0, y0, z0, *_ = m.bounding_box()
    return m.translate([-x0, -y0, -z0])


def frame(m, region, z1=BIG):
    """The part, kept only over a 2D footprint (assembly coordinates): the holders at their true
    positions, joined by thin strips of plate instead of the whole plate."""
    return m ^ v1.prism_z(region, -1.0, z1)


def tests(parts, comp, g):
    """name -> (piece to print, or None for a group; pieces in place; components that go in)"""
    base, tub = parts["base"], parts["tub"] + parts["tub band"]
    t = {}

    # T1: the port end. The whole port panel (USB-C, ECG jack, switch, the XIAO's end), and from the
    # base only what holds the boards: the ridge the panel sits on, the XIAO's slotted post and pads,
    # the AD8232's posts, joined by 4 mm strips.
    bx0, yb = g["bx0"], g["yb"]
    band = box(E.PORT_X - 2.0, -BIG, BIG, BIG)
    xiao = box(bx0 - 3.0, yb - 3.0, E.PORT_X, yb + E.XIAO_PCB + 2.5)
    posts = [Point(x, y).buffer(3.0) for x, y in E.post_holes(g)]
    bars = [box(x - 2.0, y - 2.0, E.PORT_X, y + 2.0) for x, y in E.post_holes(g)]
    b1 = frame(base, unary_union([band, xiao, *posts, *bars]))
    t["T1-port-end-base"] = ([b1], [b1], [])
    t["T1-port-panel"] = ([parts["port panel"]], [parts["port panel"]], [])
    t["T1"] = (None, [b1, parts["port panel"]], ["XIAO", "XIAO plugs", "AD8232", "switch"])

    # T2: the sensor pad on its own (window, rails, stop)
    t["T2-sensor-pad"] = ([parts["sensor pad"]], [parts["sensor pad"]], [])
    t["T2"] = (None, [parts["sensor pad"]], ["MAX30102"])

    # T3: one screw. A column cut from the tub, and the disc of base under it with the head seat.
    col_x, col_y = E.COLUMNS[2]
    c3 = tub ^ E.cyl_z(E.COLUMN_R + 0.05, E.COLUMN_BOTTOM - 0.5, E.COLUMN_BOTTOM + 13.0, col_x, col_y)
    b3 = base ^ E.cyl_z(5.3, -BIG, E.COLUMN_BOTTOM, col_x, col_y)
    t["T3-screw-column"] = ([c3], [c3], [])
    t["T3-screw-seat"] = ([b3], [b3], [])
    t["T3"] = (None, [b3, c3], ["screws"])

    # T4: the stethoscope. The round hole and the felt ring the waist sits in, the slot it slides
    # along, the notch for the stem, and the key.
    r_in = E.WAIST_R + E.FELT + 0.2
    region = unary_union([Point(0, 0).buffer(E.RING_R + 2.5), box(-BIG, -(r_in + 3.0), 0.0, r_in + 3.0)])
    b4 = frame(base, region)
    # the hole, the slot and the opening under the stem split this piece in two; in the base the halves
    # meet far beyond it, so a plate-thick tie (not in the enclosure) joins them under the stem
    x_tie = E.RING_R + 2.5
    tie = E.cube(x_tie - 3.0, x_tie, -(r_in + 3.0), r_in + 3.0, 0.0, E.PLATE)
    b4 = b4 + (tie - comp["chest piece"])
    assert (b4 ^ comp["chest piece"]).volume() < 0.05
    t["T4-head-base"] = ([b4], [b4], [])
    t["T4-key"] = ([parts["key"]], [parts["key"]], [])
    t["T4"] = (None, [b4, parts["key"]], ["chest piece"])
    return t


def picture(t, comp):
    import render_concepts as R
    from PIL import Image
    R.COLORS.update({"test": (0.20, 0.20, 0.22), "XIAO": (0.10, 0.36, 0.22), "XIAO plugs": (0.10, 0.10, 0.10),
                     "AD8232": (0.62, 0.12, 0.16), "switch": (0.45, 0.45, 0.47), "MAX30102": (0.42, 0.20, 0.55),
                     "screws": (0.70, 0.70, 0.72), "chest piece": (0.80, 0.82, 0.85)})
    R.SMOOTH.update({"test", "chest piece"})
    views = {"T1": (-55, 30, "T1: capătul cu porturi (USB-C, jack EKG, switch, XIAO, AD8232)"),
             "T2": (40, 25, "T2: pernuța senzorului (MAX30102)"),
             "T3": (-40, 20, "T3: un șurub (coloana din tub + locașul din bază)"),
             "T4": (-50, 35, "T4: stetoscopul (fanta, inelul cu pâslă, cheia)")}
    tiles = []
    for k, (az, el, label) in views.items():
        _, placed, names = t[k]
        scene = {"test": E.union(placed), **{n: comp[n] for n in names}}
        tiles.append(R.label(R.shade(scene, az, el, 900, 620), label))
    im = Image.new("RGB", (1800, 1240), (255, 255, 255))
    for i, a in enumerate(tiles):
        im.paste(a if isinstance(a, Image.Image) else Image.fromarray(a), (900 * (i % 2), 620 * (i // 2)))
    im.save(OUT / "fit-tests.png")


def write_3mf(path, named, bed=256.0, gap=6.0):
    """Lay the pieces out in rows on the bed and write them as separate objects of one 3MF plate."""
    import zipfile
    objs, items, x, y, row_h = [], [], gap, gap, 0.0
    for i, (name, m) in enumerate(named, start=1):
        x0, y0, z0, x1, y1, z1 = m.bounding_box()
        w, d = x1 - x0, y1 - y0
        if x + w > bed - gap:
            x, y, row_h = gap, y + row_h + gap, 0.0
        assert y + d <= bed - gap, "the pieces do not fit on one plate"
        tm = G.to_trimesh(m.translate([x - x0, y - y0, -z0]))
        x, row_h = x + w + gap, max(row_h, d)
        v = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in tm.vertices)
        t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tm.faces)
        objs.append(f'<object id="{i}" name="{name}" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object>')
        items.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>' + "".join(objs)
             + "</resources><build>" + "".join(items) + "</build></model>")
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def main():
    parts, comp, g = E.build()
    pose = E.print_pose(parts)
    t = tests(parts, comp, g)
    OUT.mkdir(parents=True, exist_ok=True)
    ok = True
    total = 0.0
    plate = []
    for name, (pieces, _, _) in t.items():
        if pieces is None:
            continue
        m = E.union(pieces)
        # whole parts print as they will in the enclosure; cut pieces of base and tub lie as their parent does
        whole = {"T1-port-panel": "port panel", "T2-sensor-pad": "sensor pad", "T4-key": "key"}
        m = pose[whole[name]] if name in whole else on_bed(m)
        bodies = len(m.decompose())
        tm = G.to_trimesh(m)
        tm.export(OUT / f"{name}.stl")
        plate.append((name, m))
        bb = m.bounding_box()
        good = tm.is_watertight and bodies == 1
        ok &= good
        total += m.volume()
        print(f"  {'ok  ' if good else 'FAIL'} {name:20s} {bb[3]:.1f} x {bb[4]:.1f} x {bb[5]:.1f} mm  {m.volume() / 1000:.1f} cm3"
              f"  bodies={bodies} watertight={tm.is_watertight}")
    # everything for one print at home: the fit tests, the capsule's grip and board-seat tests in three
    # clearances each (1, 2, 3 teeth), and the pin test
    import capsule as CAP
    for name, m in CAP.fit_test_pieces() + [("pin-test", CAP.pin_test())]:
        tm = G.to_trimesh(m)
        tm.export(OUT / f"{name}.stl")
        ok &= tm.is_watertight and len(m.decompose()) == 1
        plate.append((name, m))
    plate.sort(key=lambda nm: -(nm[1].bounding_box()[4] - nm[1].bounding_box()[1]))
    write_3mf(OUT / "fit-tests-plate.3mf", plate)
    print(f"  out/tests/fit-tests-plate.3mf: {len(plate)} objects on one 256 mm plate")
    print(f"  total {total / 1000:.1f} cm3 of plastic (about {total / 1000 * 1.24 * 0.6:.0f} g at the usual infill)")
    col_x, col_y = E.COLUMNS[2]
    shown = {**comp, "screws": comp["screws"] ^ E.cyl_z(4.0, -BIG, BIG, col_x, col_y)}   # only the tested one
    picture(t, shown)
    print("out/tests/*.stl, out/tests/fit-tests.png")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
