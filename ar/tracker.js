// The camera and what MediaPipe sees in it: the body (Pose) and the hands (Hands), about 15 times a second.
// Everything runs on the phone: the picture is never saved and never leaves it.
//
// openTracker({ video }) asks for the front camera; openTracker({ fake: true }) is ?fakecam: a drawn person whose hand
// moves to where it is asked, so the camera guidance runs in the tests and in a practice run without a camera.
// Both give the same latest(): { t, w, h, pose: landmarks | null, hands: [landmarks], light: 0-1 (how bright the
// picture is, or null), mask: the body's outline when measure(true) }. hands(false): no hand search (the breathing).

export const MP_VERSION = "0.10.35";   // @mediapipe/tasks-vision; the copy in vendor/ is put there by the build (phone/build_web.py), same version
const MP_LOCAL = new URL("../vendor/mediapipe/", import.meta.url).href;
// Only for development on a laptop (the plain-http dev servers), which has no local copy, like ai/worker.js does for
// ONNX Runtime. The phone app and the website (https) only use their own copy.
const MP_CDN = location.protocol === "http:" ? `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP_VERSION}/` : null;
const MODELS = new URL("models/", import.meta.url).href;
const EVERY_MS = 66;   // about 15 pictures a second: smooth enough to follow a hand, light on the battery

export async function openTracker({ video, fake = false }) {
  return fake ? fakeTracker() : cameraTracker(video);
}

async function loadVision() {
  for (const base of [MP_LOCAL, MP_CDN].filter(Boolean)) {
    try {
      return { vision: await import(`${base}vision_bundle.mjs`), base };
    } catch (e) {
      console.warn(`MediaPipe not at ${base}:`, e.message);
    }
  }
  throw new Error("MediaPipe could not be loaded.");
}

// A step that may never finish (a GPU driver that hangs, a camera that sends no picture) fails after ms instead.
function within(ms, promise, what) {
  let timer;
  return Promise.race([promise, new Promise((_, reject) => {
    timer = setTimeout(() => reject(Object.assign(new Error(`${what}: no answer after ${ms / 1000} s.`), { name: "TimeoutError" })), ms);
  })]).finally(() => clearTimeout(timer));
}

async function landmarkers() {
  const { vision, base } = await within(20000, loadVision(), "Loading MediaPipe");
  const files = { wasmLoaderPath: `${base}wasm/vision_wasm_internal.js`, wasmBinaryPath: `${base}wasm/vision_wasm_internal.wasm` };
  // One after the other, the GPU first (fast on phones) for at most 10 s, else the CPU: some laptops' GPUs hang there.
  const make = async (Task, model, extra) => {
    for (const delegate of ["GPU", "CPU"]) {
      try {
        const task = await within(delegate === "GPU" ? 10000 : 30000,
          Task.createFromOptions(files, { baseOptions: { modelAssetPath: MODELS + model, delegate }, runningMode: "VIDEO", ...extra }), `MediaPipe ${model} (${delegate})`);
        console.info(`MediaPipe ${model}: ${delegate}`);
        return task;
      } catch (e) {
        if (delegate === "CPU") throw e;
        console.warn(`MediaPipe ${model} on the GPU failed, using the CPU:`, e.message);
      }
    }
  };
  const pose = await make(vision.PoseLandmarker, "pose_landmarker_lite.task", { numPoses: 1 });
  const hands = await make(vision.HandLandmarker, "hand_landmarker.task", { numHands: 2 });
  return { pose, hands };
}

// Resolves once the video has a picture (it plays even while hidden; play() itself is not waited for).
function firstPicture(video) {
  return within(10000, new Promise((resolve) => {
    if (video.readyState >= 2 && video.videoWidth) return resolve();
    const done = () => { if (video.videoWidth) { video.removeEventListener("loadeddata", done); video.removeEventListener("resize", done); resolve(); } };
    video.addEventListener("loadeddata", done);
    video.addEventListener("resize", done);
  }), "The camera's picture");
}

async function cameraTracker(video) {
  if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error("No camera in this browser."), { name: "NotSupportedError" });
  const marksLoading = landmarkers();   // at the same time as the camera starts
  marksLoading.catch(() => {});        // (its error is thrown below, once waited for)
  const media = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user", width: { ideal: 960 }, height: { ideal: 720 } }, audio: false });
  let marks;
  try {
    video.muted = true;
    video.playsInline = true;
    video.srcObject = media;
    video.play().catch((e) => console.warn("Camera video:", e.message));
    await firstPicture(video);
    console.info(`Camera: ${video.videoWidth} × ${video.videoHeight}`);
    marks = await marksLoading;
  } catch (e) {
    media.getTracks().forEach((track) => track.stop());
    video.srcObject = null;
    throw e;
  }
  // About 15 pictures a second, on the screen's own clock (requestVideoFrameCallback stops while the video is hidden).
  let latest = null, paused = false, closed = false, last = 0, failures = 0, wantHands = true;
  // How bright the picture is (0-1), twice a second, from a 16 × 12 copy: too dark and MediaPipe finds no one.
  const probe = Object.assign(document.createElement("canvas"), { width: 16, height: 12 }).getContext("2d", { willReadFrequently: true });
  let light = null, lightAt = 0;
  const step = () => {
    if (closed) return;
    requestAnimationFrame(step);
    const now = performance.now();
    if (paused || video.readyState < 2 || now - last < EVERY_MS) return;
    last = now;
    try {
      const pose = marks.pose.detectForVideo(video, now), hands = wantHands ? marks.hands.detectForVideo(video, now) : { landmarks: [] };
      if (now - lightAt > 500) {
        lightAt = now;
        probe.drawImage(video, 0, 0, 16, 12);
        const px = probe.getImageData(0, 0, 16, 12).data;
        let sum = 0;
        for (let i = 0; i < px.length; i += 4) sum += 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2];
        light = sum / (px.length / 4) / 255;
      }
      const w = video.videoWidth, h = video.videoHeight;
      // The body's outline, when asked for (measure(true), the side places): copied out about 4 times a second.
      const m = pose.segmentationMasks?.[0];
      if (m && now - maskAt > 250) {
        maskAt = now;
        const data = m.getAsFloat32Array(), mw = m.width, mh = m.height;
        mask = { t: now, inside: (x, y) => data[Math.min(mh - 1, Math.floor((y * mh) / h)) * mw + Math.min(mw - 1, Math.floor((x * mw) / w))] > 0.5 };
      }
      pose.close?.();   // frees the masks (copies made for this call), every time
      latest = { t: now, w, h, pose: pose.landmarks[0] || null, hands: hands.landmarks || [], mask: measuring ? mask : null, light };
    } catch (e) {
      if (failures++ < 3) console.warn("MediaPipe:", e.message);
    }
  };
  let measuring = false, mask = null, maskAt = 0;
  step();
  return {
    fake: false,
    latest: () => latest,
    pause(on) { paused = on; if (on) latest = null; },
    hands(on) { wantHands = on; },
    aim() {},
    // The body's outline costs time on every picture: only while a side place is being looked for.
    measure(on) {
      if (on === measuring) return;
      measuring = on;
      mask = null;
      marks.pose.setOptions({ outputSegmentationMasks: on }).catch((e) => console.warn("MediaPipe outline:", e.message));
    },
    close() {
      closed = true;
      media.getTracks().forEach((track) => track.stop());
      video.srcObject = null;
      marks.pose.close();
      marks.hands.close();
    },
  };
}

// ?fakecam: a person facing the camera in a 640 × 480 picture, swaying a little, with a sternum a bit longer than
// average and a broad body (so the calibration and the measured outline change something). aim(kind, point) says
// where the app wants the chest piece: the hand goes to its own notch or tip when asked to calibrate, else to the
// point, at a hand's pace, then holds still. Its arms hang against its sides (the outline goes round them to the
// elbows) until a side place is asked for: a second later that side's arm goes up. Its shoulders rise and fall with
// its breathing (in 2.5 s, out 3.5 s, from when the page opened). ?fakecam=noedge: no outline. window.fakeScene
// changes the room from the tests or the console: { light: 0-1, turned: true (half turned away) }.
function fakeTracker() {
  const w = 640, h = 480, sw = 240, half = 0.62;   // the torso: 0.62 shoulder widths each side of the middle (average: about 0.5)
  const body = (t) => ({ x: 320 + 6 * Math.sin(t / 1300), y: 150 + 1 * Math.sin(t / 1700) });   // sways, mostly sideways
  const bone = (t, b) => { const o = body(t); return { x: o.x, y: o.y + b * sw }; };
  const anatomy = { notch: 0.1, tip: 0.62 };
  const outline = new URLSearchParams(location.search).get("fakecam") !== "noedge";
  const scene = (window.fakeScene ||= { light: 0.6, turned: false });
  // How far the shoulders are up (px) at time t: the breathing, 6 s a breath, in 2.5 s then out 3.5 s.
  const rise = (t) => { const p = (t / 1000) % 6, k = p < 2.5 ? p / 2.5 : 1 - (p - 2.5) / 3.5; return 5 * (1 - Math.cos(Math.PI * k)) / 2; };
  let hand = { x: 560, y: 430 }, goal = null, latest = null, paused = false, measuring = false, lift = { side: 0, at: 0 };
  // An arm (side 1: the person's left, on the picture's right): shoulder, elbow, wrist, and the box drawn and outlined for it.
  const armOf = (o, side, up) => {
    const x = (k) => o.x + side * k * sw, y = (k) => o.y + k * sw;
    const pts = up ? [[0.5, 0], [0.6, -0.45], [0.4, -0.9]] : [[0.5, 0], [0.72, 0.8], [0.74, 1.45]];
    const box = up ? [x(0.48), x(0.7), y(-0.95), y(0.05)] : [x(half), x(0.84), y(0), y(1.5)];
    return { pts: pts.map(([a, b]) => ({ x: x(a), y: y(b) })), box: [Math.min(box[0], box[1]), Math.max(box[0], box[1]), box[2], box[3]] };
  };
  const arms = (t, o) => [1, -1].map((side) => armOf(o, side, lift.side === side && t >= lift.at));
  const tick = () => {
    if (paused) return;
    const t = performance.now(), o = body(t);
    const want = !goal ? { x: 560, y: 430 } : goal.kind === "notch" || goal.kind === "tip" ? bone(t, anatomy[goal.kind]) : goal.point;
    const d = { x: want.x - hand.x, y: want.y - hand.y }, dist = Math.hypot(d.x, d.y), stepPx = 260 * (EVERY_MS / 1000);
    hand = dist <= stepPx ? want : { x: hand.x + (d.x / dist) * stepPx, y: hand.y + (d.y / dist) * stepPx };
    const lm = (x, y, visibility = 0.99) => ({ x: x / w, y: y / h, z: 0, visibility });
    const pose = Array.from({ length: 33 }, () => lm(o.x, o.y, 0.2));
    const [left, right] = arms(t, o);
    [11, 13, 15].forEach((i, k) => (pose[i] = lm(left.pts[k].x, left.pts[k].y)));    // the person's left arm: on the picture's right
    [12, 14, 16].forEach((i, k) => (pose[i] = lm(right.pts[k].x, right.pts[k].y)));
    for (const [i, z] of [[11, 0.25], [12, -0.25]]) {   // breathing in lifts the shoulders; turned: one shoulder further away
      pose[i].y -= rise(t) / h;
      pose[i].z = scene.turned ? z : 0;
    }
    pose[23] = lm(o.x + 0.38 * sw, o.y + 1.5 * sw, 0.6);
    pose[24] = lm(o.x - 0.38 * sw, o.y + 1.5 * sw, 0.6);
    pose[0] = lm(o.x, o.y - 0.55 * sw);
    const fingers = Array.from({ length: 21 }, () => lm(hand.x, hand.y));   // all on the hand's centre: the knuckles' middle is where it is
    const inArm = (x, y) => [left, right].some(({ box: [x0, x1, y0, y1] }) => x >= x0 && x <= x1 && y >= y0 && y <= y1);
    const mask = measuring && outline ? { t, inside: (x, y) => (y > o.y - 0.05 * sw && y < o.y + 1.7 * sw && Math.abs(x - o.x) < half * sw) || inArm(x, y) } : null;
    latest = { t, w, h, pose, hands: [fingers], mask, light: scene.light };
  };
  const timer = setInterval(tick, EVERY_MS);
  tick();
  return {
    fake: true,
    latest: () => latest,
    pause(on) { paused = on; if (on) latest = null; },
    aim(kind, point) {
      goal = kind ? { kind, point } : null;
      const o = body(performance.now()), side = kind === "spot" && point && Math.abs(point.x - o.x) > 0.35 * sw ? Math.sign(point.x - o.x) : 0;
      if (side !== lift.side) lift = { side, at: performance.now() + 1000 };   // a side place: that arm goes up a second later
    },
    measure(on) { measuring = on; },
    hands() {},
    close() { clearInterval(timer); },
    // The drawn person behind the overlay, so the practice run shows something to follow.
    draw(ctx, map) {
      const t = performance.now(), o = body(t), p = (x, y) => map({ x, y }), s = map({ x: o.x + sw, y: o.y }).x - map(o).x;
      ctx.fillStyle = "#c9d6df";
      const head = p(o.x, o.y - 0.55 * sw);
      ctx.beginPath(); ctx.arc(head.x, head.y, 0.22 * s, 0, 2 * Math.PI); ctx.fill();
      const [a, b] = [p(o.x - half * sw, o.y - 0.05 * sw), p(o.x + half * sw, o.y + 1.7 * sw)];
      ctx.fillRect(a.x, a.y, b.x - a.x, b.y - a.y);
      for (const { box: [x0, x1, y0, y1] } of arms(t, o)) {
        const [c, d] = [p(x0, y0), p(x1, y1)];
        ctx.fillRect(Math.min(c.x, d.x), c.y, Math.abs(d.x - c.x), d.y - c.y);
      }
      const hp = p(hand.x, hand.y);
      ctx.fillStyle = "#e7b89c";
      ctx.beginPath(); ctx.ellipse(hp.x, hp.y, 0.14 * s, 0.1 * s, 0, 0, 2 * Math.PI); ctx.fill();
    },
  };
}
