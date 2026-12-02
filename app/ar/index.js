// Camera guidance: the person sees themselves (mirrored, like a mirror), the place to put the chest piece is drawn on
// their body, and the app says which way to move until the chest piece is on it. Front places only; the back needs a
// helper and keeps the drawing.
//
//   const ar = createAr({ box, video, canvas, fake })
//   await ar.open()            camera and MediaPipe (asks for the camera the first time); throws if not possible
//   ar.aim(goal)               what to look for: { kind: "frame" } (is the person well placed? status().framing),
//                              { kind: "notch" } or { kind: "tip", notch } (the calibration),
//                              { kind: "spot", code, cal, marks: [{ code, done }] } (a place),
//                              { kind: "breath" } (the shoulders' rise and fall while recording: ar.trace()),
//                              or null (pause: no work)
//   ar.trace()                 since aim({ kind: "breath" }): [{ t (performance.now() ms), y (shoulders' height, in
//                              shoulder widths, down is +) }]
//   ar.status()                what the camera sees now (below); called about 20 times a second by the app
//   ar.hold(part, slow)        a ring round the chest piece, part (0…1) full: how long it has been held still out of
//                              the time needed (slow: waiting longer, for a better sound; drawn amber)
//   ar.close()                 camera off
//
// status(): { person, hand, framing ("ok" or what is wrong: geometry.js framing()) } and, with a hand: at (body
// coordinates), still (ms it has held still);
// calibrating: near (where that bone could be); a place: cm, dir ("here", "up", "down", "left", "right"), far,
// along, side, and for a side place edge (true once the body's outline there has been measured).
import { SIDES, Steady, armOn, bodyEdge, bodyFrame, expected, framing, guidance, handPoint, shoulderWidth, spot, toBody, toImage, zoneRadius } from "./geometry.js";
import { openTracker } from "./tracker.js";

const SMOOTH = 0.35;      // how much of each new picture goes into the body frame and hand: steadier marks, a little lag
const EDGE_SMOOTH = 0.3;  // the same for the measured outline of the body
const SAME_HAND = 0.25;   // shoulder widths: a hand this close to the one followed so far is the same hand

export function createAr({ box, video, canvas, fake = false }) {
  let tracker = null, opening = null, goal = null, frame = null, hand = null, seen = 0, status = { person: false, hand: false };
  let edges = {};       // measured outline per side place this check: { Ll, Lr } in shoulder widths
  let measured = {};    // how many pictures each of those comes from
  let generation = 0;   // a close() while the camera is still starting: it is switched off as soon as it has started
  let trace = [];       // the breathing, while goal is { kind: "breath" }
  let held = { part: 0, slow: false };   // ar.hold()
  const steady = new Steady();
  const ctx = canvas.getContext("2d");

  function open() {
    const mine = generation;
    opening ||= openTracker({ video, fake }).then((t) => {
      if (mine !== generation) {
        t.close();
        throw Object.assign(new Error("The camera was switched off while starting."), { name: "AbortError" });
      }
      tracker = t;
      video.hidden = t.fake;
      t.pause(!goal);
      return t;
    }, (e) => { if (mine === generation) opening = null; throw e; });
    return opening;
  }

  function close() {
    generation++;
    goal = null;
    tracker?.close();
    tracker = opening = frame = hand = null;
    edges = {};
    measured = {};
    status = { person: false, hand: false };
  }

  function aim(next) {
    if (next?.kind !== goal?.kind || next?.code !== goal?.code) {
      // Something else to look for: nothing from the last goal carries over (its "near" and "still" would be taken
      // at once), and the next status() works it out again from the latest picture.
      steady.clear();
      status = { person: false, hand: false };
      seen = 0;
      held = { part: 0, slow: false };
    }
    if (next?.kind === "breath" && goal?.kind !== "breath") trace = [];
    goal = next;
    tracker?.pause(!goal);
    tracker?.hands?.(goal?.kind !== "breath" && goal?.kind !== "frame");   // no hand search when none is needed
    tracker?.measure?.(!!(goal?.kind === "spot" && SIDES[goal.code]));   // the body's outline: only for the sides
    if (!goal) { frame = hand = null; status = { person: false, hand: false }; }
    else requestAnimationFrame(draw);
  }

  const blend = (old, now, k = SMOOTH) => (old ? { x: old.x + (now.x - old.x) * k, y: old.y + (now.y - old.y) * k } : now);
  const target = () => toImage(frame, spot(goal.cal, goal.code, edges));

  // Where the goal is in the picture (to pick the hand when it isn't known yet, and to send the practice person's hand there).
  function wanted() {
    if (!frame || !goal) return null;
    if (goal.kind === "spot") return target();
    return toImage(frame, expected(goal.kind, goal.notch).at);
  }

  function refresh() {
    const seenNow = tracker?.latest();
    if (!goal || !seenNow || seenNow.t === seen) return;
    seen = seenNow.t;
    const f = bodyFrame(seenNow.pose, seenNow.w, seenNow.h), placed = framing(seenNow.pose, seenNow.w, seenNow.h, seenNow.light ?? null);
    if (!f) {
      frame = hand = null;
      steady.clear();
      status = { person: false, hand: false, framing: placed };
      return;
    }
    const o = blend(frame?.o, f.o), uEnd = blend(frame && { x: frame.o.x + frame.u.x, y: frame.o.y + frame.u.y }, { x: f.o.x + f.u.x, y: f.o.y + f.u.y });
    const u = { x: uEnd.x - o.x, y: uEnd.y - o.y };
    frame = { o, u, v: { x: -u.y, y: u.x }, w: seenNow.w, h: seenNow.h };
    if (goal.kind === "frame" || goal.kind === "breath") {
      // The breathing: the height of the middle between the shoulders in this picture (not smoothed: the smoothing
      // would lag the breath), in shoulder widths so it doesn't depend on how far away the person is.
      if (goal.kind === "breath") trace.push({ t: seenNow.t, y: f.o.y / shoulderWidth(frame) });
      hand = null;
      status = { person: true, hand: false, framing: placed };
      return;
    }

    // A side place: how far out the body goes at its height (from the outline), smoothed. The sternum line at that
    // height is where the scan starts; the arm on that side must be lifted away from it (bodyEdge). Once the hand is
    // at the place, the edge stays as it is: the fingers round the side would push the outline out, and the place with it.
    const handThere = hand && measured[goal.code] >= 5 && (() => {
      const h = toBody(frame, hand), t = spot(goal.cal, goal.code, edges);
      return Math.hypot(h.a - t.a, h.b - t.b) <= 2 * zoneRadius(goal.cal);
    })();
    if (goal.kind === "spot" && SIDES[goal.code] && seenNow.mask && !handThere) {
      const at = spot(goal.cal, goal.code, {});
      const from = { a: goal.cal.notch.a + (at.b - goal.cal.notch.b) * ((goal.cal.tip.a - goal.cal.notch.a) / (goal.cal.tip.b - goal.cal.notch.b)), b: at.b };
      const arm = armOn(frame, seenNow.pose, SIDES[goal.code], seenNow.w, seenNow.h);
      const edge = bodyEdge(frame, seenNow.mask.inside, from, SIDES[goal.code], seenNow.w, seenNow.h, arm);
      if (edge !== null) {
        const old = edges[goal.code];
        if (!Number.isFinite(old)) console.info(`Camera guidance: the body's side at ${goal.code} is ${edge.toFixed(2)} shoulder widths out (average 0.51)`);
        edges[goal.code] = Number.isFinite(old) ? old + (edge - old) * EDGE_SMOOTH : edge;
        measured[goal.code] = (measured[goal.code] || 0) + 1;
      }
    }

    const want = wanted();
    if (tracker.fake) tracker.aim(goal.kind, want);
    // The hand holding the chest piece: the one followed so far if it is still there, else the one nearest the goal
    // (so the free hand resting near the place is not taken for it).
    const hands = seenNow.hands.map((lm) => handPoint(lm, seenNow.w, seenNow.h)).filter(Boolean);
    const dist = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);
    const sameAs = hand && hands.filter((p) => dist(p, hand) <= SAME_HAND * shoulderWidth(frame)).sort((p, q) => dist(p, hand) - dist(q, hand))[0];
    const next = sameAs || hands.sort((p, q) => dist(p, want) - dist(q, want))[0];
    if (!next) {
      hand = null;
      steady.clear();
      status = { person: true, hand: false, framing: placed };
      return;
    }
    hand = sameAs ? blend(hand, next) : next;
    const at = toBody(frame, hand);
    steady.push(seenNow.t, at);
    status = { person: true, hand: true, framing: placed, at, still: steady.for() };
    if (goal.kind === "spot") Object.assign(status, guidance(goal.cal, goal.code, at, edges), { edge: Number.isFinite(edges[goal.code]) });
    else {
      const ex = expected(goal.kind, goal.notch);
      status.near = Math.hypot(at.a - ex.at.a, at.b - ex.at.b) <= ex.within;
    }
  }

  // ---------- drawing, over the mirrored picture ----------
  let colours = null, coloursAt = 0;
  function palette() {
    if (!colours || performance.now() - coloursAt > 1000) {
      const css = getComputedStyle(document.documentElement), v = (name) => css.getPropertyValue(name).trim();
      colours = { here: v("--here") || "#d43f2f", ok: v("--ok") || "#1d7a4c", primary: v("--primary") || "#004565", bg: v("--bg") || "#f3f6f9" };
      coloursAt = performance.now();
    }
    return colours;
  }

  function draw() {
    if (!goal || !tracker) return;
    requestAnimationFrame(draw);
    refresh();
    const w = frame?.w || video.videoWidth || 640, h = frame?.h || video.videoHeight || 480;
    const ratio = `${w} / ${h}`;
    if (box.style.aspectRatio !== ratio) box.style.aspectRatio = ratio;   // the whole picture, as the camera gives it: nothing cut off at the edges
    const dpr = devicePixelRatio || 1, cw = Math.round(box.clientWidth * dpr), ch = Math.round(box.clientHeight * dpr);
    if (!cw || !ch) return;
    if (canvas.width !== cw || canvas.height !== ch) [canvas.width, canvas.height] = [cw, ch];
    ctx.clearRect(0, 0, cw, ch);
    const c = palette();
    const scale = Math.min(cw / w, ch / h), ox = (cw - w * scale) / 2, oy = (ch - h * scale) / 2;   // as object-fit: contain
    const map = (p) => ({ x: p.x * scale + ox, y: p.y * scale + oy });
    if (tracker.fake) {
      ctx.fillStyle = c.bg;
      ctx.fillRect(0, 0, cw, ch);
      tracker.draw(ctx, map);
    }
    if (!frame) return;
    const px = (bodyPoint) => map(toImage(frame, bodyPoint));
    const unit = shoulderWidth(frame) * scale;   // one shoulder width, on the canvas
    const dot = (p, r, fill, stroke, lineWidth = 3 * dpr) => {
      ctx.beginPath();
      ctx.arc(p.x, p.y, r, 0, 2 * Math.PI);
      if (fill) { ctx.fillStyle = fill; ctx.fill(); }
      if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lineWidth; ctx.stroke(); }
    };
    const dashed = (p, r) => {   // "about here"
      ctx.setLineDash([5 * dpr, 5 * dpr]);
      dot(p, r, "rgb(255 255 255 / 0.12)", "rgb(255 255 255 / 0.85)", 2 * dpr);
      ctx.setLineDash([]);
    };

    let aimAt = null;
    if (goal.kind === "spot") {
      const { cal } = goal;
      const [n, t] = [px(cal.notch), px(cal.tip)];   // the breastbone, as calibrated: shows the calibration was right
      ctx.setLineDash([6 * dpr, 6 * dpr]);
      ctx.strokeStyle = "rgb(255 255 255 / 0.7)";
      ctx.lineWidth = 2 * dpr;
      ctx.beginPath(); ctx.moveTo(n.x, n.y); ctx.lineTo(t.x, t.y); ctx.stroke();
      ctx.setLineDash([]);
      for (const m of goal.marks || []) if (m.code !== goal.code) dot(px(spot(cal, m.code, edges)), 5 * dpr, m.done ? c.primary : "rgb(255 255 255 / 0.75)", "rgb(0 0 0 / 0.25)", 1.5 * dpr);
      aimAt = map(target());
      const r = zoneRadius(cal) * unit, pulse = 1 + 0.08 * Math.sin(performance.now() / 260);
      const inside = status.dir === "here";
      dot(aimAt, r * pulse, inside ? "rgb(29 122 76 / 0.35)" : "rgb(212 63 47 / 0.28)", inside ? c.ok : c.here, 3 * dpr);
      dot(aimAt, 4 * dpr, inside ? c.ok : c.here);
    } else if (goal.kind === "notch" || goal.kind === "tip") {
      // Calibrating: where that bone usually is, from the shoulders, so the person knows roughly where to look.
      dashed(px(expected(goal.kind, goal.notch).at), 0.09 * unit);
      if (goal.kind === "tip") dot(px(goal.notch), 6 * dpr, c.primary, "#fff", 2 * dpr);   // the notch, already found
    }

    if (hand) {
      const hp = map(hand), inside = status.dir === "here";
      if (aimAt && !inside) {   // an arrow from the chest piece to the place
        const dx = aimAt.x - hp.x, dy = aimAt.y - hp.y, d = Math.hypot(dx, dy), r = zoneRadius(goal.cal) * unit;
        if (d > r + 14 * dpr) {
          const ux = dx / d, uy = dy / d, end = { x: aimAt.x - ux * r, y: aimAt.y - uy * r }, start = { x: hp.x + ux * 16 * dpr, y: hp.y + uy * 16 * dpr };
          ctx.strokeStyle = "#fff";
          ctx.lineWidth = 4 * dpr;
          ctx.lineCap = "round";
          ctx.beginPath(); ctx.moveTo(start.x, start.y); ctx.lineTo(end.x, end.y);
          ctx.moveTo(end.x - ux * 12 * dpr - uy * 8 * dpr, end.y - uy * 12 * dpr + ux * 8 * dpr); ctx.lineTo(end.x, end.y);
          ctx.lineTo(end.x - ux * 12 * dpr + uy * 8 * dpr, end.y - uy * 12 * dpr - ux * 8 * dpr);
          ctx.stroke();
        }
      }
      dot(hp, 12 * dpr, inside ? c.ok : "rgb(0 0 0 / 0.25)", "#fff", 3 * dpr);
      if (held.part > 0) {   // held still: the ring fills; full, the recording starts
        const r = 21 * dpr;
        dot(hp, r, null, "rgb(255 255 255 / 0.55)", 6 * dpr);
        ctx.beginPath();
        ctx.arc(hp.x, hp.y, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * held.part);
        ctx.strokeStyle = held.slow ? "#e9a23b" : c.ok;
        ctx.lineWidth = 6 * dpr;
        ctx.lineCap = "round";
        ctx.stroke();
      }
    }
  }

  return {
    open,
    close,
    aim,
    status() { refresh(); return status; },
    edges: () => ({ ...edges }),   // for the tests and the console
    setEdges(saved) { edges = { ...saved }; measured = {}; },   // a profile's sides, from an earlier check: measured again as it goes
    trace: () => trace.slice(),
    hold(part, slow = false) { held = { part: Math.max(0, Math.min(1, part || 0)), slow }; },
  };
}
