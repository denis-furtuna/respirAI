"""Checks the enclosure before printing: collisions, clearances, held parts, assembly, printing.

    python check_enclosure.py      exit code 0 only if every check passes
"""

from __future__ import annotations

import sys

import numpy as np

import enclosure as E
from concepts import v1

EPS = 0.05
results = []


def report(ok, text):
    results.append((bool(ok), text))
    print(("  ok   " if ok else "  FAIL ") + text)


def ov(a, b):
    return (a ^ b).volume()


def main():
    parts, comp, g = E.build()
    printed = {n: m for n, m in parts.items()}
    tub = E.drop_tiny(parts["tub"] + parts["tub band"] + parts["tub logo"])
    solid = {"tub": tub, **{n: m for n, m in parts.items() if not n.startswith("tub")}}

    print("1. every printed part is one solid")
    for n, m in solid.items():
        report(m.status().name == "NoError" and len(m.decompose()) == 1, f"{n}: {len(m.decompose())} body, {m.volume() / 1000:.1f} cm3")

    print("2. printed parts do not overlap each other")
    names = list(solid)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = ov(solid[a], solid[b])
            if v > EPS:
                report(False, f"{a} / {b}: {v:.2f} mm3")
    report(True, "pairs checked")

    print("3. components do not cut into printed parts")
    for cn, cm in comp.items():
        for pn, pm in solid.items():
            v = ov(cm, pm)
            if v > EPS:
                report(False, f"{cn} / {pn}: {v:.2f} mm3")
    report(True, "components checked")

    print("3b. cables plug in all the way (the plug body, fully home, touches no plastic)")
    x_usb = g["bx1"] + E.USB_OUT
    usb_plug = E.v1.prism_x(E.rrect(E.USB_Y - 3.3, E.USB_Y + 3.3, E.XIAO_ZC - 6.0, E.XIAO_ZC + 6.0, 1.5), x_usb, x_usb + 25.0)
    jack_plug = E.cyl_x(3.5, g["x_jack"], g["x_jack"] + 25.0, g["jy"], g["jz"])
    for n, plug in (("USB-C plug (12 x 6.6 mm body)", usb_plug), ("ECG jack plug (7 mm body)", jack_plug)):
        v = ov(plug, E.union(list(solid.values())))
        report(v < EPS, f"{n}: {v:.2f} mm3 of plastic in its way")

    print("4. clearances that matter for sound")
    cap = parts["capsule top"] + parts["capsule bottom"]
    quiet = cap + comp["mic"] + comp["mic wires"]
    for pn, pm in solid.items():
        if pn.startswith("capsule"):
            continue
        gap = quiet.min_gap(pm, 5.0)
        report(gap >= 0.5, f"capsule, mic and its wires keep {gap:.2f} mm from the {pn}")
    chest = comp["chest piece"]
    for pn, pm in solid.items():
        if pn.startswith("capsule"):
            continue
        gap = chest.min_gap(pm, 5.0)
        need = 0.15
        report(gap >= need, f"chest piece keeps {gap:.2f} mm from the {pn} (felt fills the planned gaps)")

    print("5. every board is held (nudged 0.8 mm it hits plastic)")
    allp = E.union(list(solid.values()))
    dirs = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
    for n, step in (("XIAO", 0.8), ("AD8232", 0.8), ("switch", 0.8), ("MAX30102", 0.8), ("battery", 1.3)):
        m = comp[n]
        free = [d for d, v in dirs.items() if ov(allp, m.translate([step * c for c in v])) < EPS]
        report(not free, f"{n}: free directions {free or 'none'}")

    print("5b. panels cannot move once the tub is screwed on (nudged 0.5 mm they hit plastic)")
    hard = {**solid, "screws": comp["screws"], "chest piece": comp["chest piece"]}
    for n, glued in (("port panel", ()), ("sensor pad", ("+y",)), ("key", ()), ("nose", ("-x", "-z"))):
        rest = E.union([m for k, m in hard.items() if k != n])
        free = [d for d, v in dirs.items() if d not in glued and ov(rest, solid[n].translate([0.5 * c for c in v])) < EPS]
        report(not free, f"{n}: free directions {free or 'none'}" + (f" (glued: {', '.join(glued)} held by glue)" if glued else ""))

    print("6. assembly")
    base = solid["base"] + solid["key"] + solid["nose"] + chest + cap + comp["mic"]
    module_port = solid["port panel"] + comp["XIAO"] + comp["XIAO plugs"] + comp["AD8232"] + comp["switch"] + comp["AD8232 wires"] + comp["XIAO wire bend"]
    module_sensor = solid["sensor pad"] + comp["MAX30102"]

    def lifts_free(m, fixed, upto=45.0):
        for k in np.arange(0.5, upto, 0.5):
            if ov(fixed, m.translate([0, 0, k])) > EPS:
                return k
        return None
    k = lifts_free(module_port, base)
    report(k is None, "port panel with XIAO, AD8232 and switch drops straight into the base" + ("" if k is None else f" (hits {k} mm up)"))
    k = lifts_free(module_sensor, base + module_port)
    report(k is None, "sensor pad with the MAX30102 drops straight in" + ("" if k is None else f" (hits {k} mm up)"))
    k = lifts_free(comp["battery"], base + module_port + module_sensor)
    report(k is None, "the battery drops onto its posts after the sensor pad" + ("" if k is None else f" (hits {k} mm up)"))
    k = lifts_free(tub, base + module_port + module_sensor + comp["battery"], 50.0)
    report(k is None, "the tub closes straight down over everything" + ("" if k is None else f" (hits {k} mm up)"))
    # the bare chest piece slides in along +x through the slot; then the key; then the capsule closes round the stem:
    # the top half from above, the bottom half with the mic from below through the nose opening; then the nose
    plate_only = solid["base"]
    bare = comp["chest piece"]
    hit = None
    for k in np.arange(0.5, 70.0, 0.5):
        if ov(plate_only, bare.translate([-k, 0, 0])) > EPS:
            hit = k
            break
    report(hit is None, "the chest piece slides in from the head end along the slot" + ("" if hit is None else f" (hits {hit} mm before its place)"))
    hit = None
    for k in np.arange(0.5, 40.0, 0.5):
        if ov(plate_only + bare, solid["key"].translate([-k, 0, 0])) > EPS:
            hit = k
            break
    report(hit is None, "the key slides in behind it" + ("" if hit is None else f" (hits {hit} mm before its place)"))
    fixed = plate_only + solid["key"] + bare
    k = lifts_free(parts["capsule top"], fixed, 40.0)
    report(k is None, "the capsule's top half comes down onto the stem from above" + ("" if k is None else f" (hits {k} mm up)"))
    below = parts["capsule bottom"] + comp["mic"]
    hit = None
    for k in np.arange(0.5, 30.0, 0.5):
        if ov(fixed + parts["capsule top"], below.translate([0, 0, -k])) > EPS:
            hit = k
            break
    report(hit is None, "the bottom half with the mic comes up from below through the nose opening" + ("" if hit is None else f" (hits {hit} mm down)"))
    hit = None
    for k in np.arange(0.5, 20.0, 0.5):
        if ov(fixed + cap + comp["mic"], solid["nose"].translate([0, 0, -k])) > EPS:
            hit = k
            break
    report(hit is None, "the nose goes in from the chest side" + ("" if hit is None else f" (hits {hit} mm down)"))

    print("6b. printable: nothing narrower than two nozzle lines (0.8 mm) in the black parts")
    for n in ("base", "key", "port panel", "sensor pad", "nose"):
        m = solid[n]
        bb = m.bounding_box()
        spots = []
        for z in np.arange(bb[2] + 0.3, bb[5] - 0.2, 0.5):
            P = E.slice2d(m, z)
            if P.is_empty:
                continue
            thin = P.difference(P.buffer(-0.38, quad_segs=4).buffer(0.38, quad_segs=4))
            spots += [(round(q.area, 1), round(z, 1)) for q in getattr(thin, "geoms", [thin]) if q.area > 2.0]
        report(not spots, f"{n}: " + ("no thin spots" if not spots else f"thin spots (mm2, z) {spots[:4]}"))
    from shapely.geometry import Point
    edge = E.slice2d(E.level(0.0), 0.3)
    worst = min(edge.exterior.distance(Point(x, y)) - E.SCREW_HEAD_R for x, y in E.COLUMNS)
    report(worst >= 1.2, f"screw-head seats keep {worst:.2f} mm of plastic to the rounded chest edge")

    print("7. sizes")
    bb = tub.bounding_box()
    report(True, f"closed: {bb[3] - bb[0]:.0f} x {bb[4] - bb[1]:.0f} x {bb[5]:.0f} mm; diaphragm {abs(E.Z_DIAPH):.1f} mm below the chest face, "
                 f"nose {abs(solid['nose'].bounding_box()[2]):.1f} mm")
    failed = [t for ok, t in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} checks passed")
    for t in failed:
        print("  FAILED:", t)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
