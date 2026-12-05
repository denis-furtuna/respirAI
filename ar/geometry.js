// Where the chest piece is on the body, from the camera: plain geometry, no camera or MediaPipe here (tests/ar.html).
//
// Image points are in pixels of the camera picture as the camera sees it (not mirrored). The person faces the camera,
// so their left is on the picture's right; the shoulders are told apart by where they are, not by MediaPipe's labels.
//
// Body coordinates follow the shoulders: origin between them, a towards the person's left, b down, both in shoulder
// widths. Leaning in or out, or turning a little, moves the picture but not the body coordinates.
//
// The calibration is where the person put the chest piece on two bones: the notch at the top of the breastbone and
// its lower tip. Every place is worked out from those two, so a tall or short sternum, or a hand that holds the chest
// piece a little off its centre, is taken into account. Without calibration, average proportions are used.

export const SHOULDERS = [11, 12];        // MediaPipe Pose: left and right shoulder
export const HAND_POINT = [5, 6, 9, 10];  // MediaPipe Hands: index and middle knuckles, where the hand rests on the chest piece
export const MIN_VISIBLE = 0.5;           // a shoulder less visible than this: no body in the picture
export const STERNUM_CM = 18;             // an adult's breastbone, notch to tip: turns lengths into centimetres for the person
export const ZONE = 0.14;                 // the place is a zone, not a point: radius in sternum lengths (about 2.5 cm)
export const DEFAULT_CAL = { notch: { a: 0, b: 0.06 }, tip: { a: 0, b: 0.52 }, guessed: true };   // average proportions

// Each front place from the sternum: along = sternum lengths down from the notch, side = shoulder widths towards the
// person's left (negative: their right). The texts in i18n/ say the same: just above the breastbone, below the
// collarbones (halfway to the shoulder), on the side a hand's width below the armpit.
export const SPOTS = {
  Tc: { along: -0.06, side: 0 },
  Al: { along: 0.22, side: 0.24 },
  Ar: { along: 0.22, side: -0.24 },
  Ll: { along: 0.8, side: 0.44 },
  Lr: { along: 0.8, side: -0.44 },
};

const sub = (p, q) => ({ x: p.x - q.x, y: p.y - q.y });
const len = (v) => Math.hypot(v.x, v.y);

// The body's frame in this picture, or null when the shoulders aren't both seen. pose: MediaPipe's normalised landmarks.
export function bodyFrame(pose, w, h) {
  if (!pose) return null;
  const [s1, s2] = SHOULDERS.map((i) => pose[i]);
  if (!s1 || !s2 || (s1.visibility ?? 1) < MIN_VISIBLE || (s2.visibility ?? 1) < MIN_VISIBLE) return null;
  const [p1, p2] = [s1, s2].map((s) => ({ x: s.x * w, y: s.y * h }));
  const [right, left] = p1.x < p2.x ? [p1, p2] : [p2, p1];   // the person's right shoulder is on the picture's left
  const u = sub(left, right);
  if (len(u) < 0.05 * Math.min(w, h)) return null;           // too far away to be useful
  return { o: { x: (left.x + right.x) / 2, y: (left.y + right.y) / 2 }, u, v: { x: -u.y, y: u.x } };   // v: u turned a quarter, pointing down
}

export function toBody(f, p) {
  const d = sub(p, f.o), w2 = f.u.x * f.u.x + f.u.y * f.u.y;
  return { a: (d.x * f.u.x + d.y * f.u.y) / w2, b: (d.x * f.v.x + d.y * f.v.y) / w2 };
}

export function toImage(f, { a, b }) {
  return { x: f.o.x + a * f.u.x + b * f.v.x, y: f.o.y + a * f.u.y + b * f.v.y };
}

export const shoulderWidth = (f) => len(f.u);

// Where the hand holding the chest piece is, in pixels: the middle of its knuckles.
export function handPoint(hand, w, h) {
  const pts = HAND_POINT.map((i) => hand[i]).filter(Boolean);
  if (!pts.length) return null;
  return { x: (pts.reduce((s, p) => s + p.x, 0) / pts.length) * w, y: (pts.reduce((s, p) => s + p.y, 0) / pts.length) * h };
}

// The sternum from a calibration: its length (shoulder widths), the unit vector down it, and the one across it (to the person's left).
export function sternum(cal) {
  const d = { a: cal.tip.a - cal.notch.a, b: cal.tip.b - cal.notch.b };
  const length = Math.hypot(d.a, d.b);
  const e = { a: d.a / length, b: d.b / length };
  return { length, e, n: { a: e.b, b: -e.a } };
}

// The sides (Ll, Lr) depend on how wide the body is there, not only on the shoulders: a broader or heavier body has
// its side further out. When the camera has measured the body's edge at that height (edges: { Ll, Lr }, in shoulder
// widths from the sternum line), the place is just inside it; otherwise the average proportion in SPOTS.
export const SIDES = { Ll: 1, Lr: -1 };          // which way each side is, along a
export const EDGE_INSET = 0.07;                   // from the body's outline in to the chest piece's centre (shoulder widths, about 2.5 cm)
export const EDGE_RANGE = [0.3, 0.85];            // an edge measured outside this (shoulder widths from the middle) is not believed

export function sideOffset(code, edges) {
  const edge = edges?.[code];
  if (!SIDES[code] || !Number.isFinite(edge)) return SPOTS[code].side;
  return SIDES[code] * Math.min(EDGE_RANGE[1], Math.max(EDGE_RANGE[0], Math.abs(edge))) - SIDES[code] * EDGE_INSET;
}

// A place, in body coordinates.
export function spot(cal, code, edges) {
  const { length, e, n } = sternum(cal), s = SPOTS[code], side = sideOffset(code, edges);
  return { a: cal.notch.a + s.along * length * e.a + side * n.a, b: cal.notch.b + s.along * length * e.b + side * n.b };
}

// The arm on one side (side: 1 the person's left, -1 their right) in body coordinates: [shoulder, elbow, wrist], or
// null. Told apart by which shoulder it hangs from, as the shoulders are. pose: MediaPipe's normalised landmarks.
export const ARMS = [[11, 13, 15], [12, 14, 16]];   // MediaPipe Pose: shoulder, elbow, wrist of each arm
export const ARM_RADIUS = 0.15;                     // shoulder widths around the arm's bones that are arm (about 5.5 cm)

export function armOn(frame, pose, side, w, h) {
  for (const ids of ARMS) {
    const pts = ids.map((i) => pose?.[i]);
    if (pts.some((p) => !p)) continue;
    const arm = pts.map((p) => toBody(frame, { x: p.x * w, y: p.y * h }));
    if (Math.sign(arm[0].a) === side) return arm;
  }
  return null;
}

// How far a point (body coordinates) is from the arm's bones: shoulder to elbow, elbow to wrist.
export function fromArm(arm, p) {
  let best = Infinity;
  for (let i = 0; i < arm.length - 1; i++) {
    const [s, e] = [arm[i], arm[i + 1]], d = { a: e.a - s.a, b: e.b - s.b }, l2 = d.a * d.a + d.b * d.b;
    const k = l2 ? Math.max(0, Math.min(1, ((p.a - s.a) * d.a + (p.b - s.b) * d.b) / l2)) : 0;
    best = Math.min(best, Math.hypot(p.a - s.a - k * d.a, p.b - s.b - k * d.b));
  }
  return best;
}

// Where the body ends, going out to one side from a point on the sternum line: the first place the body's outline
// (inside(x, y) in picture pixels: MediaPipe's segmentation mask, > 0.5 = body) stays outside for a few steps. Returns
// that distance in shoulder widths along the body's left-right axis, or null (no outline there, or it runs off the
// picture: the person is too close).
// arm (armOn): an arm hanging down lies against the side, and the outline then goes on round the arm to the elbow.
// Reaching the arm before the outline ends means the edge can't be seen: null, until the arm is lifted away.
export function bodyEdge(frame, inside, from, side, w, h, arm = null) {
  const steps = 120, stepA = 1.2 / steps;   // out to 1.2 shoulder widths
  let outside = 0;
  for (let i = 1; i <= steps; i++) {
    const q = { a: from.a + side * i * stepA, b: from.b }, p = toImage(frame, q);
    if (p.x < 0 || p.y < 0 || p.x >= w || p.y >= h) return null;
    if (arm && fromArm(arm, q) < ARM_RADIUS) return null;
    if (inside(p.x, p.y)) outside = 0;
    else if (++outside >= 3) {
      const edge = (i - 3) * stepA;
      return edge >= EDGE_RANGE[0] && edge <= EDGE_RANGE[1] ? edge : null;
    }
  }
  return null;
}

export const zoneRadius = (cal) => ZONE * sternum(cal).length;   // shoulder widths

// Is the person well placed for the camera, before anything else? "dark", "noPerson", "close" (part of the chest
// out of the picture: too close, or the phone aimed too high), "far" (too small to follow a hand), "turned" (half
// turned away, or leaning to one side) or "ok". light: how bright the picture is (0-1, the tracker), or null.
export const FRAMING = {
  dark: 0.15,       // a picture darker than this: MediaPipe finds no one, or wobbles
  far: 0.16,        // shoulders narrower than this part of the picture's width
  turned: 0.5,      // one shoulder this much further away than the other (shoulder widths, MediaPipe's depth)
  tilt: 15,         // the shoulders' line more than this many degrees off level
  // These body points must be in the picture: out past the sides, from just above the shoulders to below the side places.
  needs: [[-0.85, -0.1], [0.85, -0.1], [-0.85, 0.75], [0.85, 0.75]],
};

export function framing(pose, w, h, light = null) {
  if (light !== null && light < FRAMING.dark) return "dark";
  const f = bodyFrame(pose, w, h);
  if (!f) return "noPerson";
  const off = (p) => p.x < 0 || p.y < 0 || p.x > w || p.y > h;
  if (FRAMING.needs.some(([a, b]) => off(toImage(f, { a, b })))) return "close";
  if (shoulderWidth(f) < FRAMING.far * w) return "far";
  const tilt = (Math.abs(Math.atan2(f.u.y, f.u.x)) * 180) / Math.PI;
  const [s1, s2] = SHOULDERS.map((i) => pose[i]);
  const depth = (Math.abs((s1.z ?? 0) - (s2.z ?? 0)) * w) / shoulderWidth(f);   // MediaPipe's z is on the picture's x scale
  return tilt > FRAMING.tilt || depth > FRAMING.turned ? "turned" : "ok";
}

// A calibration the body could have: the tip below the notch by a plausible length, the sternum near upright, the
// notch near the middle between the shoulders. Anything else was a hand somewhere else.
export function plausible(cal) {
  const { length, e } = sternum(cal);
  return length > 0.25 && length < 0.85 && e.b > 0.85 && Math.abs(cal.notch.a) < 0.25 && cal.notch.b > -0.25 && cal.notch.b < 0.35;
}

// Where a calibration step expects the chest piece, and how far from it a steady hand still counts (shoulder widths).
export function expected(step, notch) {
  if (step === "notch") return { at: DEFAULT_CAL.notch, within: 0.3 };
  return { at: { a: notch.a, b: notch.b + (DEFAULT_CAL.tip.b - DEFAULT_CAL.notch.b) }, within: 0.3 };
}

// From the hand to the place: how far (cm) and which way to move, in the person's own terms.
// dir: "here" (inside the zone), "down", "up", "left" or "right" (the person's left and right).
export function guidance(cal, code, hand, edges) {
  const { length, e, n } = sternum(cal), target = spot(cal, code, edges);
  const d = { a: target.a - hand.a, b: target.b - hand.b };
  const along = (d.a * e.a + d.b * e.b) / length * STERNUM_CM;   // + : further down the body
  const side = (d.a * n.a + d.b * n.b) / length * STERNUM_CM;    // + : towards the person's left
  const cm = Math.hypot(along, side);
  const dir = cm <= ZONE * STERNUM_CM ? "here" : Math.abs(along) >= Math.abs(side) ? (along > 0 ? "down" : "up") : side > 0 ? "left" : "right";
  return { cm, along, side, dir, far: cm > FAR_CM };
}
export const FAR_CM = 6;   // further than this: "Move it down", closer: "A little lower"

// Is the hand still? Keeps the last points (body coordinates) with their times.
export class Steady {
  constructor() { this.points = []; }
  push(t, p) {
    this.points.push({ t, ...p });
    while (this.points.length && this.points[0].t < t - 3000) this.points.shift();
  }
  clear() { this.points = []; }
  // How long (ms) the hand has stayed within tol (shoulder widths) of where it is now.
  for(tol = 0.03) {
    const last = this.points.at(-1);
    if (!last) return 0;
    let since = last.t;
    for (let i = this.points.length - 1; i >= 0 && Math.hypot(this.points[i].a - last.a, this.points[i].b - last.b) <= tol; i--) since = this.points[i].t;
    return last.t - since;
  }
}

// ---------- the breathing, from the shoulders ----------
// While a place is recorded, the camera follows the height of the middle between the shoulders (ar.trace(): [{ t ms,
// y in shoulder widths, down is +}]). Breathing in lifts them a little, breathing out lets them down. From that:
// when each breath in and out was, in seconds from the start of the recording, for the AI (sent with the recording,
// contract 2) and for the label shown while it is played back. Not a measurement for the person: no result is shown.
export const BREATH = {
  hz: 10,            // the trace is put on an even clock first
  smooth: 0.7,       // seconds averaged over, against the landmarks' jitter
  minDepth: 0.006,   // shoulder widths (about 2 mm): less than this from deepest in to deepest out is not seen
  turn: 0.3,         // a turn counts once the shoulders have come back this part of the whole depth
};

// trace: from ar.trace(); from, to: the recording's start and end (performance.now() ms). Returns
// { source: "camera", phases: [{ from, to, phase: "in" | "out" }], rate (breaths a minute, or null), depth } or null
// (too few pictures, or no breathing seen).
export function breathPhases(trace, from, to) {
  const pts = (trace || []).filter((p) => p.t >= from - 1000 && p.t <= to + 1000 && Number.isFinite(p.y));
  const seconds = (to - from) / 1000;
  if (pts.length < 10 || seconds < 2) return null;
  // On an even clock, up = +.
  const n = Math.floor(seconds * BREATH.hz) + 1, s = new Float64Array(n);
  for (let i = 0, j = 0; i < n; i++) {
    const t = from + (i * 1000) / BREATH.hz;
    while (j < pts.length - 2 && pts[j + 1].t < t) j++;
    const [p, q] = [pts[j], pts[j + 1] || pts[j]];
    const k = q.t > p.t ? Math.max(0, Math.min(1, (t - p.t) / (q.t - p.t))) : 0;
    s[i] = -(p.y + k * (q.y - p.y));
  }
  // Leaning slowly in or out is not breathing: the straight line through it all is taken out.
  const mt = (n - 1) / 2, ms = s.reduce((a, v) => a + v, 0) / n;
  let num = 0, den = 0;
  for (let i = 0; i < n; i++) { num += (i - mt) * (s[i] - ms); den += (i - mt) ** 2; }
  const slope = den ? num / den : 0;
  const half = Math.max(1, Math.round((BREATH.smooth * BREATH.hz) / 2));
  const flat = Array.from(s, (v, i) => v - ms - slope * (i - mt));
  const sm = flat.map((_, i) => {
    let sum = 0, c = 0;
    for (let k = Math.max(0, i - half); k <= Math.min(n - 1, i + half); k++) { sum += flat[k]; c++; }
    return sum / c;
  });
  const sorted = [...sm].sort((a, b) => a - b), depth = sorted[Math.floor(0.95 * (n - 1))] - sorted[Math.floor(0.05 * (n - 1))];
  if (!(depth >= BREATH.minDepth)) return null;
  // The turns, with some give: deepest in (a peak) and deepest out (a trough), each only once the shoulders have come
  // back BREATH.turn of the depth from it.
  const give = BREATH.turn * depth, turns = [];
  let dir = 0, hi = 0, lo = 0;
  for (let i = 1; i < n; i++) {
    if (dir >= 0 && sm[i] > sm[hi]) hi = i;
    if (dir <= 0 && sm[i] < sm[lo]) lo = i;
    if (dir >= 0 && sm[hi] - sm[i] > give && (dir > 0 || hi > lo)) { turns.push({ i: hi, top: true }); dir = -1; lo = i; }
    else if (dir <= 0 && sm[i] - sm[lo] > give && (dir < 0 || lo > hi)) { turns.push({ i: lo, top: false }); dir = 1; hi = i; }
  }
  // The last turn, near the end: taken once the shoulders have come back half as far (the recording stops before more).
  const end = n - 1, nearEnd = 0.15 * depth;
  if (dir > 0 && hi < end - 2 && sm[hi] - sm[end] > nearEnd) turns.push({ i: hi, top: true });
  else if (dir < 0 && lo < end - 2 && sm[end] - sm[lo] > nearEnd) turns.push({ i: lo, top: false });
  if (!turns.length) return null;
  const at = (i) => Math.round((i / BREATH.hz) * 100) / 100;
  const phases = [];
  const add = (a, b, phase) => { if (b > a) phases.push({ from: at(a), to: at(b), phase }); };
  add(0, turns[0].i, turns[0].top ? "in" : "out");   // before the first turn: towards it
  for (let k = 1; k < turns.length; k++) add(turns[k - 1].i, turns[k].i, turns[k - 1].top ? "out" : "in");
  const last = turns.at(-1);
  add(last.i, n - 1, last.top ? "out" : "in");
  const gaps = (top) => turns.filter((x) => x.top === top).map((x) => x.i).map((i, k, all) => (k ? i - all[k - 1] : null)).filter((g) => g);
  const g = gaps(true).length ? gaps(true) : gaps(false);
  const rate = g.length ? Math.round((60 * BREATH.hz) / (g.reduce((a, b) => a + b, 0) / g.length) * 10) / 10 : null;
  return { source: "camera", phases, rate, depth: Math.round(depth * 1000) / 1000 };
}

// The phase at a time (seconds from the recording's start), for the label while it is played back: "in", "out" or null.
export const phaseAt = (breath, s) => breath?.phases.find((p) => s >= p.from && s < p.to)?.phase || null;
