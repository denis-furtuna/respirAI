// respirAI web app: one screen at a time. Connect → before we start → each place → analysing → results.
import { BleDevice, CMD } from "./device.js";
import { PacketStream, Recording, SAMPLE_RATE, play, stopPlayback, toWav } from "./audio.js";
import { fakeBluetooth } from "./fake-bluetooth.js";
import { LANGUAGES, current, dateTime, detect, percent, setLanguage, t } from "./i18n/index.js";
import { analyzeHere, healthHere } from "./ai/local.js";
import { native } from "./native.js";   // null in a browser; the phone app's own Bluetooth, speech... (see native.js)
import { playClip, preloadVoice, spokenText, stopClip } from "./voice.js";
import { guide } from "./guide.js";   // the voice guide: an ElevenLabs agent over this flow, when switched on and online
import { createAr } from "./ar/index.js";   // the camera guidance: where the chest piece is, from the phone's camera
import { DEFAULT_CAL, breathPhases, phaseAt, plausible } from "./ar/geometry.js";
import { quality } from "./ai/pipeline.js";   // the AI's own checks of a recording, here on the live sound

// n is the contract number (0-6). x/y place the dot on the front or back drawing; names are in i18n/ (point.Tc.title…).
// Left/right are the patient's: on the front view their left is on the viewer's right.
const POINTS = {
  Tc: { n: 0, view: "front", x: 80, y: 56 },
  Al: { n: 1, view: "front", x: 101, y: 76 },
  Ar: { n: 2, view: "front", x: 59, y: 76 },
  Pl: { n: 3, view: "back", x: 64, y: 88 },
  Pr: { n: 4, view: "back", x: 96, y: 88 },
  Ll: { n: 5, view: "front", x: 112, y: 110 },
  Lr: { n: 6, view: "front", x: 48, y: 110 },
};
const title = (code) => t(`point.${code}.title`);
const ORDER = ["Tc", "Al", "Ar", "Ll", "Lr"];  // front, then sides. The back (Pl, Pr) is left out of the check for now:
                                               // add it here again to bring it back (texts, drawing and device kept)
const QUICK = ["Al"];   // the quick test: one place, upper chest left, easy to reach alone
const BREATH_IN = 2.5, BREATH_OUT = 3.5;   // seconds: one breath in 6, so the default 12 s recording is breathe in, out, in, out
const BREATH = BREATH_IN + BREATH_OUT; // one breath; also the practice breath before the first recording of a check
const MIN_QUALITY = 0.4;               // contract 2: below this, ask for a re-record
const RING = 2 * Math.PI * 92;         // circumference of the dial's progress ring
const FINDINGS = ["normal", "crackles", "wheezes", "both", "unusable"];
const ICONS = {
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  alert: '<path d="M12 7v6m0 3.5v.5"/>',
  retry: '<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3M4.5 4.5v3.7h3.7"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z"/>',
  stop: '<rect x="7" y="7" width="10" height="10" rx="1.5"/>',
};
const icon = (name) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const calm = matchMedia("(prefers-reduced-motion: reduce)");

// ?fakebt puts a fake device behind "Connect the device" (options in fake-bluetooth.js).
const params = new URLSearchParams(location.search);
const bluetooth = params.has("fakebt") ? (window.fakeBt = fakeBluetooth(Object.fromEntries(params))) : native ? native.bluetooth : navigator.bluetooth;

// ---------- settings (remembered on this phone, behind the icon; voice is on the "before we start" screen) ----------
// server "": the AI runs on this phone (ai/local.js), no server or internet needed. An address: that AI server
// instead (contract 2: ai/server.py, or app/dev/dev_server.py), e.g. the laptop's own address when it serves the app.
const settings = { server: "", seconds: 12, demo: "", textSize: "100", theme: "auto", voice: false, camera: false, profiles: "off", person: null, agent: null, lang: "", welcomed: false, v: 2 };
try {
  const saved = JSON.parse(localStorage.getItem("respirai") || "{}");
  if (!saved.v && saved.seconds === 18) delete saved.seconds;   // the old default, never chosen by hand: take the new one
  Object.assign(settings, saved, { v: 2 });
} catch (e) { /* private mode */ }
settings.voice = false;   // spoken instructions start off every time the app opens; the switch turns them on for this visit
settings.agent = null;    // the AI guide: asked once per visit, on its own screen after connecting (null = not asked yet)
if (native) {   // the phone app always analyses on the phone: nothing it records ever leaves it (Google Play's data safety form)
  settings.server = "";
  $("server").closest("label").hidden = true;
}
const api = (path) => settings.server + path;

const darkSystem = matchMedia("(prefers-color-scheme: dark)");
function saveSettings() {
  try { localStorage.setItem("respirai", JSON.stringify(settings)); } catch (e) { /* not essential */ }
  document.documentElement.style.fontSize = `${settings.textSize}%`;
  const theme = settings.theme === "auto" ? (darkSystem.matches ? "dark" : "light") : settings.theme;
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#0b1620" : "#f3f6f9";
  native?.bars(theme);   // the phone app: light or dark status bar icons to match
  $("btnVoice").setAttribute("aria-pressed", settings.voice);
  $("btnCamera").setAttribute("aria-pressed", settings.camera);
}
saveSettings();
darkSystem.addEventListener("change", saveSettings);

for (const [id, parse] of [
  ["textSize", (v) => v],
  ["theme", (v) => v],
  ["server", (v) => v.trim().replace(/\/+$/, "")],
  ["seconds", (v) => Math.min(20, Math.max(5, Number(v) || 12))],   // 12 s = two whole breaths, ends at the bottom of one
  ["demo", (v) => v],
  ["profiles", (v) => v],   // "on": several people use this phone (profiles, below)
]) {
  $(id).value = settings[id];
  $(id).addEventListener("change", () => {
    $(id).value = settings[id] = parse($(id).value);   // show the value actually used (e.g. 50 s -> 20 s)
    saveSettings();
    if (!$("sReady").hidden) showReady();
  });
}

// ---------- spoken instructions (for when the eyes are not on the screen, e.g. watching the camera's picture) ----------
// Never while recording: the stethoscope would pick it up.
// say("point.Tc"): the recorded voice (voice.js; clips made with ElevenLabs by dev/make_voice.mjs) when this sentence
// has a clip in this language, else the phone's own voice (Android's in the phone app, the browser's otherwise).
function say(id, always = false) {   // always: even with the instructions not read aloud (the camera's directions)
  if (!settings.voice && !always) return Promise.resolve();
  const text = spokenText(id, t), lang = current();
  // One voice at a time: the phone's voice stops the clip and itself before speaking (speak(), playClip()), but a
  // clip would not stop the phone's voice, so a sentence it is still saying (one with no clip yet) would go on under it.
  const phoneQuiet = () => (native ? native.hush() : window.speechSynthesis?.cancel());
  return Promise.race([playClip(lang.code, id, text, phoneQuiet).then((played) => played || speak(text, lang.locale)), sleep(15000)]);
}
function speak(text, locale) {
  if (native) return Promise.race([native.speak(text, locale).catch(() => {}), sleep(8000)]);
  if (!window.speechSynthesis) return Promise.resolve();
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  Object.assign(u, { lang: locale, rate: 0.9 });
  const spoken = new Promise((r) => { u.onend = u.onerror = r; });
  speechSynthesis.speak(u);
  return Promise.race([spoken, sleep(8000)]);
}
function hush() {
  guide.stop();
  stopClip();
  if (native) native.hush();
  else window.speechSynthesis?.cancel();
}

// ---------- the voice guide (guide.js) ----------
// The AI guide is offered on its own screen right after connecting (sGuide: what it does, what data it takes; yes or
// no, settings.agent). No: the ready screen has a switch that reads the instructions aloud (settings.voice). Yes: no
// switch; a check that starts with the phone online and the microphone allowed is guided by the agent (guideOn): it says
// what say() would have said (told by tellGuide), answers questions in between, and may press "start now" and
// "stop" for the person. In every other case, and whenever the agent goes away, say() reads the instructions.
let guideOn = false, micOk = false, byVoice = false, voiceAt = 0;
const languageName = () => new Intl.DisplayNames(["en"], { type: "language" }).of(current().code);   // "Romanian"

const guideTools = {
  start_recording: () => {   // "it's in place": the same as the start-now button
    if ($("sPoint").hidden || $("btnNow").hidden) return "Not possible now: the app is not waiting for the chest piece to be placed.";
    skip = byVoice = true;
    voiceAt = performance.now();
    return `The recording starts as soon as you stop talking. Say this to the person in ${languageName()}, briefly, and nothing else: "${t(session.practised ? "point.sayBreatheNext" : "point.sayBreathe")}"`;
  },
  stop_check: () => {
    if (!running) return "No check is running.";
    setTimeout(stopSession, 0);
    return "The check is stopped.";
  },
};

function startGuide() {
  guide.start({ lang: current().code, name: languageName(), tools: guideTools, onChange: showGuide });
}

function showGuide(state) {
  const chip = $("btnGuideMic");
  chip.hidden = state === "off";
  if (state !== "off") chip.textContent = t(`guide.${state}`);
  chip.disabled = state === "connecting" || state === "held";
  // Gone in the middle of a check (no internet, or it never connected): say so once; the check goes on without it.
  if (state === "off" && running && !cancel && !$("sPoint").hidden) notice("guide.down");
}

// What say(id) says, said by the agent instead (how: the instruction around the text). false: no agent now.
const tellGuide = (message) => (guideOn ? guide.tell(message) : Promise.resolve(false));

// ---------- the camera guidance (ar/) ----------
// A switch on the ready screen (settings.camera, off unless chosen; remembered). On, the front places show the person
// in the camera, mirrored, with the place drawn on their body: once per check they show it their breastbone (the
// notch at the top, then the tip), then for each place the app says which way to move, and starts the recording once
// the chest piece has been held still on the place. "It's in place, start now" still works, and a back place (none for now) would keep
// the drawing. The picture is analysed on the phone (MediaPipe) and never saved or sent. ?fakecam: a drawn person
// instead of the camera, whose hand goes where it is asked (tests/ar.html, and a practice run without a camera).
const fakeCam = params.has("fakecam");
const canCamera = fakeCam || !!navigator.mediaDevices?.getUserMedia;
const ar = createAr({ box: $("cam"), video: $("camVideo"), canvas: $("camCanvas"), fake: fakeCam });
if (fakeCam) window.fakeAr = ar;   // the tests look at what it measured
const HOLD_MS = 1200;   // held still this long on a bone or a place: taken
const WEAK_MS = 5000;   // held still on the place this long with poor sound (contactNow): recorded anyway, marked weak contact
let camera = Promise.resolve(false);   // this check's camera: true once it works
let calStep = null;   // "notch" or "tip" while calibrating
let cameraStarting = false;   // the camera and MediaPipe are loading (a few seconds the first time)
let camPoint = false;   // the place on screen is guided by the camera

// The camera and MediaPipe; false (and the drawing instead) if that isn't possible here, said once.
function openCamera() {
  cameraStarting = true;
  return ar.open().finally(() => { cameraStarting = false; }).then(() => true, (e) => {
    if (e.name === "AbortError") return false;   // switched off again before it had started: nothing to say
    console.warn("Camera guidance:", e);
    notice(e.name === "NotAllowedError" || e.name === "SecurityError" ? "cam.denied" : "cam.unavailable");
    return false;
  });
}

// The words on the picture, from what the camera sees now. Calibrating: step; a place: none. poor: on the place,
// but the sound isn't good enough yet (contactNow).
function camHint(s, step, poor = false) {
  const here = !step && s.dir === "here" && !poor;
  const text = !s.person ? t("cam.noPerson") : !s.hand ? t("cam.noHand")
    : step ? t(s.near ? "cam.hold" : "cam.find")
    : poor ? t("cam.contact")
    : here ? t("cam.here") : t(`cam.${s.dir}`, { n: Math.max(1, Math.round(s.cm)) });
  showHint(text, here, s.hand && !step && !poor && s.dir ? s.dir : "");
}

// The words above the picture; dir: a big arrow for the way to move ("up", … or "here": a tick), "" for none.
function showHint(text, here = false, dir = "") {
  const el = $("camHint");
  el.classList.toggle("here", here);
  if ((el.dataset.dir || "") !== dir) dir ? (el.dataset.dir = dir) : delete el.dataset.dir;
  if (el.textContent !== text) el.textContent = text;   // only when it changes: it is read out by screen readers
}

// Which way to move, out loud, from where the camera sees the chest piece; the hands are busy and the eyes on the
// picture, so always with the camera, whether or not the instructions are read aloud. With the AI guide, the agent is
// told the way and the distance and says it in its own words; otherwise the recorded clips (fixed words: "Move it
// down" when far, "A little lower" when close; the distance is only on screen). When the way changes, not more often
// than every 2.5 s (5 s for the agent, which talks longer), and not over the place's own instruction. poor: on the
// place, but the sound is poor: "press it flat on the skin" instead (once, until the way changes).
const WAY = { up: "up, towards the head", down: "down, towards the feet", left: "to the person's own left", right: "to the person's own right" };
let saidWay = null, saidAt = 0, placingAt = 0, placeSaying = false, waySaying = Promise.resolve();
function sayWay(s, code, poor = false) {
  if (!s.hand || !s.dir) return;
  const way = poor ? "contact" : s.dir === "here" ? "here" : `${s.dir}${s.far ? "Far" : ""}`;
  const now = performance.now(), agent = guideOn && guide.connected;
  const wait = way === "here" ? 0 : agent ? 5000 : 2500;   // "That's the place" at once, over a direction still being said
  if (way === saidWay || now - saidAt < wait || placeSaying || (agent && now - placingAt < 4000)) return;
  saidWay = way;
  saidAt = now;
  if (agent) {
    tellGuide(poor
      ? "The chest piece is on the place, but the sound is poor: it is rubbing, on clothes, or not pressed flat. Tell the person in a few words to press it flat on bare skin and hold it still."
      : s.dir === "here"
      ? "The camera sees the chest piece on the place. Tell the person in a few words to hold it still: the recording starts by itself in a moment."
      : `The camera sees the chest piece about ${Math.round(s.cm)} cm from "${title(code)}". It has to move ${WAY[s.dir]}. Tell the person in a few words which way to move it.`);
  } else {
    waySaying = say(`cam.${way}`, true);
  }
}

// Once per check, before the camera setup: the person sits where the camera sees them well: enough light, both
// shoulders and the chest in the picture, not too far, facing it (geometry.js framing()). What is wrong is on the
// picture and said aloud (when it changes, and again every 10 s while it stays); 1 s of "ok", or "Continue anyway",
// ends it. Resolves false when stopped.
const FRAME_OK_MS = 1000;
async function frameCheck() {
  let okSince = 0, said = null, saidAt = 0;
  calStep = "frame";
  pointTexts();
  if (settled()) enter($("pointStep"), $("pointTitle"), $("pointWhere"));
  $("btnNow").hidden = true;
  $("btnFrameSkip").hidden = false;
  $("btnFrameSkip").onclick = () => { if (settled()) skip = true; };
  const told = tellGuide(`Camera setup. Say this to the person, briefly: "${t("cam.frame.where")}"`)
    .then((ok) => ok || cancel || calStep !== "frame" || say("cam.frame"));
  ar.aim({ kind: "frame" });
  try {
    return await countdown(Infinity, () => {
      const s = ar.status(), f = s.framing || "noPerson", now = performance.now();
      const text = t(`cam.frame.${f}`);
      showHint(text, f === "ok", f === "ok" ? "here" : "");
      okSince = f === "ok" ? okSince || now : 0;
      if (okSince && now - okSince >= FRAME_OK_MS) skip = true;
      if (f !== "ok" && (f !== said || now - saidAt > 10000) && now - saidAt > 4000) {
        said = f;
        saidAt = now;
        told.then(() => {
          if (calStep !== "frame" || cancel) return;
          tellGuide(`The camera does not see the person well: ${FRAME_WHY[f]}. Tell them in a few words: "${text}"`).then((ok) => ok || say(`cam.frame.${f}`, true));
        });
      }
    }, true);
  } finally {
    calStep = null;
    ar.aim(null);
    $("btnFrameSkip").hidden = true;
    showHint("");
  }
}
const FRAME_WHY = { dark: "the picture is too dark", noPerson: "nobody is in the picture", close: "part of the chest is out of the picture",
  far: "the person is too far away", turned: "the person is turned to one side, or leaning" };

// Once per check, before its first front place: the notch at the top of the breastbone, then its tip. Resolves when
// done or skipped (average proportions); session.cal is then set. Stop ends it like everything else.
async function calibrate() {
  let skipped = false, notch = null, tip = null;
  const began = performance.now();
  $("btnNow").hidden = true;
  $("btnCamSkip").hidden = false;
  $("btnCamSkip").onclick = () => { if (settled()) skipped = skip = true; };
  try {
    for (const step of ["notch", "tip"]) {
      calStep = step;
      $("sPoint").dataset.cal = step;   // the drawing of the breastbone marks this bone
      pointTexts();
      if (settled()) enter($("pointStep"), $("pointTitle"), $("pointWhere"));
      tellGuide(`Camera setup, step ${step === "notch" ? 1 : 2} of 2. Say this to the person, briefly: "${t(`cam.${step}.where`)}"`)
        .then((told) => told || cancel || calStep !== step || say(`cam.${step}`));
      ar.aim(step === "notch" ? { kind: "notch" } : { kind: "tip", notch });
      let at = null;
      const done = await countdown(Infinity, () => {
        const s = ar.status();
        camHint(s, step);
        ar.hold(s.hand && s.near ? s.still / HOLD_MS : 0);   // a ring round the chest piece fills while it is held still
        if (s.hand && s.near && s.still >= HOLD_MS) { at = s.at; skip = true; }
      }, true);
      if (!done || skipped) break;
      if (step === "notch") notch = at; else tip = at;
      if (native) native.vibrate(60); else navigator.vibrate?.(60);
    }
  } finally {
    calStep = null;
    delete $("sPoint").dataset.cal;
    ar.aim(null);
    $("btnCamSkip").hidden = true;
  }
  if (cancel) return;
  const cal = notch && tip ? { notch, tip } : null;
  if (cal && !plausible(cal)) notice("cam.calOff");
  session.cal = cal && plausible(cal) ? cal : DEFAULT_CAL;
  // For the team (the export's .json): how the calibration went.
  session.calInfo = { source: !cal ? "skipped" : plausible(cal) ? "measured" : "implausible", seconds: round1((performance.now() - began) / 1000) };
}
const round1 = (x) => Math.round(x * 10) / 10;

// ---------- device + audio ----------
let device = null, recording = null, lastAudioAt = 0, batteryWarned = false;
const ring = new Float32Array(SAMPLE_RATE);  // last second, for the small waveform
let ringPos = 0;
const recent = new Float32Array(2 * SAMPLE_RATE);   // last two seconds, for how the chest piece sounds (contactNow)
let recentPos = 0;

const stream = new PacketStream((samples) => {
  for (const s of samples) ring[ringPos++ % ring.length] = recent[recentPos++ % recent.length] = s / 32768;
  ringPos %= ring.length;
  recentPos %= recent.length;
  lastAudioAt = performance.now();
  if (recording) recording.add(samples);
});

// How the chest piece sounds now, by the checks the AI makes of a recording (ai/pipeline.js quality()) on the last
// two seconds: "none" (no sound arriving), "noise" (rubbing, knocks: clothes, or a hand moving), "quiet" (hardly
// any sound: not pressed on the skin), or "good". Recordings started on anything but "good" are marked weak contact.
function contactNow() {
  if (performance.now() - lastAudioAt > 1000) return "none";
  const last = new Float32Array(recent.length);
  last.set(recent.subarray(recentPos));
  last.set(recent.subarray(0, recentPos), recent.length - recentPos);
  const { checks } = quality(last, SAMPLE_RATE);
  return checks.clipping < 0.7 || checks.handling_noise < 0.7 ? "noise" : checks.level < 0.5 ? "quiet" : "good";
}

// Say up front when this phone can't connect, rather than after a tap.
let connectNoteKey = null;
function connectNote(key) {
  connectNoteKey = key;
  $("connectNote").textContent = key ? t(key) : "";
  $("connectNote").hidden = !key;
}
if (!bluetooth) {
  connectNote("connect.noBluetooth");
  $("btnConnect").disabled = true;
  console.info("Web Bluetooth needs Chrome, and https:// or localhost. For http:// on a phone, add the address to " +
    "chrome://flags/#unsafely-treat-insecure-origin-as-secure.");
} else if (bluetooth.getAvailability) {
  const off = (on) => connectNote(on ? null : "connect.bluetoothOff");
  bluetooth.getAvailability().then(off, () => {});
  bluetooth.addEventListener?.("availabilitychanged", (e) => off(e.value));
}

let latest = null;   // the last device the user connected; a reconnect gives up when they pick another
let battery = null;  // last level the device reported

function showBattery() {
  $("battery").hidden = battery === null || battery > 100;   // 255 = the device can't measure it (no battery sense wired)
  $("battery").textContent = t("device.battery", { pct: percent(battery / 100) });
  $("battery").classList.toggle("low", battery <= 15);
}

async function connect(bt, button) {
  notice();
  batteryWarned = false;
  const old = device;
  device = null;
  if (old) old.disconnect();
  const d = (latest = new BleDevice(bt, {
    onPacket: (view) => stream.push(view),
    onStatus: (status) => {
      battery = status.battery;
      showBattery();
      if (status.state === 2) notice("device.problem");   // the firmware's error: its microphone sends no sound
      else if (noticeShown[0] === "device.problem") notice();   // it hears again: the message goes away by itself
      else if (battery <= 15 && !batteryWarned) {
        batteryWarned = true;
        notice("device.lowBattery", { pct: percent(battery / 100) });
      }
    },
    onDisconnect: () => { if (d === device) lostDevice(d); },
  }));
  button.textContent = t("connect.connecting");
  $("btnConnect").disabled = $("btnPractice").disabled = true;
  try {
    await d.connect();
    await online(d);
  } catch (e) {
    if (device === d) device = null;
    d.disconnect();
    const message = connectError(e);
    if (message) notice(message);
  } finally {
    button.textContent = t(button.dataset.t);
    $("btnConnect").disabled = !bluetooth;
    $("btnPractice").disabled = false;
  }
}

// Plain words for the user (a text key); the details go to the console for the team.
function connectError(e) {
  console.warn("Could not connect:", e);
  if (/adapter/i.test(e.message)) return "error.bluetoothOff";
  if (e.name === "NotFoundError") return null;   // the device picker was closed
  if (e.name === "SecurityError" || e.name === "NotAllowedError") return native ? "error.notAllowedApp" : "error.notAllowed";
  return "error.connect";
}

async function online(d) {
  stream.reset();
  device = d;
  await d.send(CMD.start);              // stream all the time, so the signal is live while placing the chest piece
  d.send(CMD.status).catch(() => {});   // battery now, not in 2 s
  if (running) return;                  // still analysing: the results come next anyway
  if (session && !remaining().length) showResults();   // carry on where the user was
  else if (settings.agent === null && guide.available && navigator.onLine !== false) show("sGuide");   // asked once per visit
  else showReady();
}

// A dropped connection is retried for about 10 s before the user has to do anything.
async function lostDevice(d) {
  device = null;
  battery = null;
  showBattery();
  notice("device.reconnecting");
  if (running) stopSession();
  else if (!$("sReady").hidden || !$("sGuide").hidden) show("sConnect");   // results stay on screen if they are showing
  for (const wait of [500, 1500, 3000, 5000]) {
    await sleep(wait);
    if (latest !== d || device) return;   // the user connected something themselves
    try {
      await d.open();
      if (latest !== d || device) return d.disconnect();
      notice(session && remaining().length && remaining().length < places().length ? "device.backContinue" : "device.back");
      return await online(d);
    } catch (e) {
      console.warn("Reconnect failed:", e.message);
    }
  }
  if (latest === d && !device) notice("device.lost");
}

function needDevice() {
  if (device) return false;
  notice("device.first");
  show("sConnect");
  return true;
}

function send(bytes) {
  if (device) device.send(bytes).catch((e) => console.warn("Command failed:", e.message));
}

// ---------- people: optional profiles (Settings → Who uses this phone: "Several people") ----------
// Each person: { id (random), name, cal (their breastbone, body coordinates, from the camera calibration), edges
// (their sides, ar/), created }, in localStorage "respirai-people", on this phone only. With profiles on, a check is
// for the person chosen on the ready screen: the camera uses their saved breastbone and sides (no calibration; "Show
// the breastbone again" redoes it and saves it), and the earlier checks listed are theirs. Off: none of this is used.
const PEOPLE = "respirai-people";
function people() {
  try { return JSON.parse(localStorage.getItem(PEOPLE)) || []; } catch (e) { return []; }
}
function savePeople(list) {
  try { localStorage.setItem(PEOPLE, JSON.stringify(list)); } catch (e) { /* private mode: not kept */ }
}
const personNow = () => (settings.profiles === "on" ? people().find((p) => p.id === settings.person) || null : null);
const personOf = (s) => (s?.person ? people().find((p) => p.id === s.person) || null : null);
const updatePerson = (id, change) => savePeople(people().map((p) => (p.id === id ? { ...p, ...change } : p)));

// Profiles on but nobody chosen: choose first (the dialog opens; Begin again after).
function needPerson() {
  if (settings.profiles !== "on" || personNow()) return false;
  showPeople();
  return true;
}

let forgetArmed = null, forgetTimer = null;   // "Forget" asks for a second tap, like "Start a new check"
function showPeople() {
  const list = people();
  $("peopleList").replaceChildren(...list.map((p) => {
    const row = document.createElement("div");
    row.className = "person-row";
    const pick = Object.assign(document.createElement("button"), { type: "button", className: "language" });
    pick.append(Object.assign(document.createElement("span"), { textContent: p.name }));
    if (p.cal) pick.append(Object.assign(document.createElement("small"), { textContent: t("people.camera") }));
    pick.setAttribute("aria-pressed", p.id === settings.person);
    pick.addEventListener("click", () => {
      settings.person = p.id;
      saveSettings();
      $("people").close();
      if (!$("sReady").hidden) showReady();
    });
    const forget = Object.assign(document.createElement("button"), { type: "button", className: "btn link small", textContent: t(forgetArmed === p.id ? "people.forgetConfirm" : "people.forget") });
    forget.addEventListener("click", () => {
      clearTimeout(forgetTimer);
      if (forgetArmed !== p.id) {
        forgetArmed = p.id;
        forgetTimer = setTimeout(() => { forgetArmed = null; if ($("people").open) showPeople(); }, 4000);
      } else {
        forgetArmed = null;
        savePeople(people().filter((q) => q.id !== p.id));
        if (settings.person === p.id) settings.person = null;
        saveSettings();
        if (!$("sReady").hidden) showReady();
      }
      showPeople();
    });
    row.append(pick, forget);
    return row;
  }));
  if (!list.length) $("peopleList").replaceChildren(Object.assign(document.createElement("p"), { className: "muted small", textContent: t("people.none") }));
  $("personName").placeholder = t("people.name");
  if (!$("people").open) $("people").showModal();
}

function addPerson() {
  const name = $("personName").value.trim().slice(0, 30);
  if (!name) return $("personName").focus();
  const p = { id: Math.random().toString(36).slice(2, 10), name, cal: null, edges: {}, created: Date.now() };
  savePeople([...people(), p]);
  settings.person = p.id;
  saveSettings();
  $("personName").value = "";
  showPeople();
  if (!$("sReady").hidden) showReady();
}

// ---------- session ----------
// { id, started, codes: the places of this check (ORDER, or QUICK), quick, results: {code: response}, audio: {code: Int16Array}, pending: [] }
let session = null;
let running = false, cancel = false, skip = false, lock = null;
let wake = () => {};   // cuts short the one wait that is not a countdown: the spoken instruction before a recording

// Stop button, back button, a lost device, the app going to the background: stop now, also mid-sentence.
function stopSession() {
  cancel = true;
  hush();
  wake();
}
const orStop = (wait) => Promise.race([wait, new Promise((r) => { wake = r; })]);

const places = () => (session ? session.codes : ORDER);
const remaining = () => places().filter((c) => !session?.results[c]);
const newSession = (codes = ORDER) => {
  session = { id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), started: Date.now(), codes, quick: codes.length < ORDER.length,
    results: {}, audio: {}, notes: {}, pending: [], practised: false,   // notes: {code: { contact, … }}, sent with the recording
    person: personNow()?.id ?? null };   // whose check (profiles), or null
};

// Keep the screen on during a session, also after switching away and back. Never waited for.
const keepAwake = () => native ? native.keepAwake(true)
  : navigator.wakeLock?.request("screen").then((l) => { if (running) lock = l; else l.release(); }).catch(() => {});

function away() {
  stopListening();
  hush();
  if (!running) ar.close();   // a running check stops below, and switches the camera off itself
  if (running && !$("sPoint").hidden) {   // a phone call, or the screen switched off: pause rather than record nothing
    stopSession();
    notice("device.paused");
  }
}
document.addEventListener("visibilitychange", () => { if (document.hidden) away(); else if (running) keepAwake(); });
native?.onPause(away);   // the phone app going to the background (its WebView may not report it as hidden)
native?.onResume(() => { if (running) keepAwake(); });

// Ask before leaving the page mid-check or with results that would be lost.
addEventListener("beforeunload", (e) => {
  if (running || (session && Object.keys(session.results).length)) { e.preventDefault(); e.returnValue = ""; }
});

// Android's back button stops a recording instead of leaving the page.
addEventListener("popstate", () => { if (running) stopSession(); });
const catchBack = () => { if (history.state !== "check") history.pushState("check", ""); };

async function runSession(codes) {
  if (running) return;
  running = true;
  cancel = false;
  let finished = false;
  notice();
  catchBack();
  show("sPoint");
  keepAwake();
  guideOn = settings.agent === true && settings.voice && micOk && guide.available && navigator.onLine !== false;
  if (guideOn) startGuide();
  // Started now, waited for at the first front place: the camera and MediaPipe take a moment the first time.
  camera = settings.camera && canCamera && codes.some((c) => POINTS[c].view === "front") ? openCamera() : Promise.resolve(false);
  try {
    for (const code of codes) if (!cancel) await recordPoint(code);
    if (!cancel) {
      finished = true;   // from here a disconnect no longer matters: everything is recorded
      show("sBusy");
      await Promise.all([...session.pending, sleep(1500)]);  // a short, calm pause even when the server is fast
      showResults();
    }
  } finally {
    running = false;
    recording = null;
    if (lock) lock.release();
    lock = null;
    native?.keepAwake(false);
    send(CMD.idle);
    if (!finished) hush();   // a finished check has just started saying its result: let it speak
    pointCode = null;
    const edges = ar.edges();   // a profile keeps its sides as measured, for the next check
    if (session.person && Object.keys(edges).length) updatePerson(session.person, { edges: { ...personOf(session)?.edges, ...edges } });
    ar.close();   // the camera is off whenever no check is running
    camera = Promise.resolve(false);
    camPoint = false;
    $("sPoint").classList.remove("breathing", "camera");
    if (!finished) !device ? show("sConnect") : remaining().length ? showReady() : showResults();
  }
}

let pointCode = null;   // the place being recorded
let placing = null;     // with the camera, while placing: { began, auto (the camera started it), last (its status) }
function pointTexts(code = pointCode) {
  // The places done and the one now (none while setting up the camera).
  $("progress").innerHTML = places().map((c) => `<i class="${!calStep && c === code ? "now" : session.results[c] ? "done" : ""}"></i>`).join("");
  if (calStep === "frame") {   // the camera setup starts with where to sit
    $("pointStep").textContent = t("cam.frame.step");
    $("pointTitle").textContent = t("cam.frame.title");
    $("pointWhere").textContent = t("cam.frame.where");
    return;
  }
  if (calStep) {   // the camera calibration, before the first front place
    $("pointStep").textContent = t("cam.setup", { n: calStep === "notch" ? 1 : 2 });
    $("pointTitle").textContent = t(`cam.${calStep}.title`);
    $("pointWhere").textContent = t(`cam.${calStep}.where`);
    return;
  }
  $("pointStep").textContent = t("point.step", { n: places().indexOf(code) + 1, total: places().length });
  // With the camera, a side place also needs the arm up a little: the camera then sees how far out the side is.
  if (camPoint && (code === "Ll" || code === "Lr")) {
    $("pointTitle").textContent = title(code);
    $("pointWhere").textContent = `${t(`point.${code}.where`)} ${t(`cam.arm.${code}`)}`;
    return;
  }
  $("pointTitle").textContent = title(code);
  $("pointWhere").textContent = t(`point.${code}.where`);
}

async function recordPoint(code) {
  const p = POINTS[code];
  pointCode = code;
  $("sPoint").classList.remove("breathing");
  pointTexts(code);
  drawBody($("body"), p.view, (c) => (c === code ? "here" : ""));
  // The camera for the front places, once it works (it may still be starting for the first one: said on its picture,
  // with Stop working); the drawing otherwise.
  if (p.view === "front" && cameraStarting) {
    $("sPoint").classList.add("camera");
    showHint(t("cam.starting"));
    $("btnNow").hidden = true;
  }
  const useCam = p.view === "front" && (await orStop(camera)) === true && !cancel;
  if (cancel) return;
  $("sPoint").classList.toggle("camera", useCam);
  camPoint = useCam;
  showHint("");
  let placed = false;
  if (useCam && !session.framed) {   // where to sit, once per check
    if (!(await frameCheck())) return;
    session.framed = true;
  }
  for (let again = true; again;) {   // again: "Show the breastbone again", then this place
    again = false;
    // A profile's breastbone and sides from an earlier check: no calibration (once; "Show the breastbone again" redoes it).
    const saved = useCam && !session.cal && !session.savedTried && personOf(session);
    if (saved) {
      session.savedTried = true;
      if (saved.edges) ar.setEdges(saved.edges);
      if (saved.cal && plausible(saved.cal)) session.cal = saved.cal, session.calInfo = { source: "saved", seconds: 0 };
    }
    if (useCam && !session.cal) {
      await calibrate();
      if (cancel) return;
      if (session.calInfo?.source === "measured" && session.person) updatePerson(session.person, { cal: session.cal });
    }
    pointTexts(code);
    if (settled()) enter($("pointStep"), $("pointTitle"), $("pointWhere"), useCam ? $("cam") : $("body"));   // the next place (the first comes in with the screen)
    placeSaying = true;   // the camera's directions wait for the place's own instruction
    tellGuide(`Place ${places().indexOf(code) + 1} of ${places().length}: "${title(code)}". Where: "${$("pointWhere").textContent}" `
      + "Tell the person where to put the chest piece, then ask them to say when it is in place.")
      .then((told) => told || cancel || pointCode !== code || say(`point.${code}`))
      .finally(() => { placeSaying = false; });

    // 1. The chest piece is placed. No clock: it waits for "start now", or for the voice guide to hear it's in place,
    //    or (with the camera) for the chest piece to be held still on the place while sound arrives from the device.
    $("btnNow").hidden = false;
    $("btnRecal").hidden = !useCam;
    $("btnRecal").onclick = () => { if (settled()) again = skip = true; };
    $("breath").style.transform = "scale(0.62)";
    byVoice = false;
    if (useCam) {
      const front = places().filter((c) => POINTS[c].view === "front");
      ar.aim({ kind: "spot", code, cal: session.cal, marks: front.map((c) => ({ code: c, done: !!session.results[c] })) });
      saidWay = null;
      placingAt = performance.now();
    }
    let poorSince = 0;
    placing = { began: performance.now(), auto: false, last: null };
    placed = await countdown(Infinity, () => {
      dial(t("point.ready"), t("point.readySub"), 0);
      if (!useCam) return;
      const s = ar.status(), sound = settings.demo ? "good" : contactNow();
      // On the place, held still, sound coming: as if "start now" was tapped. With poor sound it waits for a better
      // one (and says so), but not for ever: after WEAK_MS still on the place it starts anyway, marked weak contact.
      const settledHere = s.dir === "here" && s.still >= HOLD_MS && sound !== "none";
      const poor = settledHere && sound !== "good";
      poorSince = poor ? poorSince || performance.now() : 0;
      camHint(s, null, poor);
      // The ring round the chest piece: held still on the place (green), then, with poor sound, the wait before it
      // starts anyway (amber).
      ar.hold(!s.hand || s.dir !== "here" || sound === "none" ? 0 : poor ? (performance.now() - poorSince) / WEAK_MS : s.still / HOLD_MS, poor);
      sayWay(s, code, poor);
      placing.last = s;
      if (settledHere && (!poor || performance.now() - poorSince >= WEAK_MS)) skip = placing.auto = true;
    }, true);
    if (useCam) ar.aim(null);   // until the recording: the camera then only follows the breathing
    $("btnNow").hidden = $("btnRecal").hidden = true;
    if (again && !cancel) session.cal = null;
  }
  if (!placed) return;
  // How the chest piece sounded when the recording was started: sent with it, and "weak contact" on the results.
  const sound = settings.demo ? "good" : contactNow();
  session.notes[code] = { contact: sound === "good" ? "good" : sound === "none" ? "none" : "weak" };
  // With the camera, for the team (the export's .json and the console): how long placing took, whether the camera
  // started the recording, and how far from the place the chest piece was then.
  if (useCam) {
    const s = placing.last, edge = ar.edges()[code];
    session.notes[code].camera = { seconds: round1((performance.now() - placing.began) / 1000), auto: placing.auto,
      cm: s?.hand && Number.isFinite(s.cm) ? round1(s.cm) : null, ...(Number.isFinite(edge) && { edge: Math.round(edge * 1000) / 1000 }) };
  }
  if (useCam) await orStop(Promise.race([waySaying, sleep(3000)]));   // "Hold it still" ends before anything is recorded
  if (cancel) return;
  // One practice breath per check, before its first recording: once the rhythm is known, later places (and a
  // Continue or Record again) start recording with the first breath.
  const practice = !session.practised;
  $("sPoint").classList.add("breathing");   // from here to the end of the recording the circle has the whole screen
  dial(t("point.getReady"), t("point.breatheSlowly"), 0);
  // The breathing instruction finishes before the recording starts, unless stopped. The agent says it when it is
  // there (it has just been told to, if it started the recording itself); then it is silent and the phone's
  // microphone is off until the recording ends, or the stethoscope would pick the voices up.
  const cue = practice ? "point.sayBreathe" : "point.sayBreatheNext";
  if (guide.connected) {
    const asked = byVoice ? voiceAt : performance.now();
    if (!byVoice) await guide.tell(`The recording starts now. Say this to the person, briefly, and nothing else: "${t(cue)}"`, 0);
    await orStop(guide.spoken(asked));   // to the end of its sentence: the recording never cuts the agent off
  } else {
    await orStop(say(practice ? "breathe" : "breatheNext"));
  }
  if (cancel) return;
  guide.hold(true);

  // 2. (The practice breath, then) record the next breaths. The device's lights start with the circle and loop on
  //    their own clock (contract 4.1), so the recording starts at the bottom of a breath, in step with them.
  send(CMD.guide(p.n));
  const started = breathe();
  const inhale = () => ((performance.now() - started) / 1000) % BREATH < BREATH_IN;
  let samples, recorded;
  try {
    if (practice) {
      const practised = await countdown(BREATH, (s, total) => dial(t(inhale() ? "point.in" : "point.out"), t("point.practice"), s / total));
      if (!practised) return;
      session.practised = true;
    }
    recording = new Recording(settings.seconds);
    // With the camera: the shoulders' rise and fall while recording, for when the breaths in and out were (ar/geometry.js
    // breathPhases(): sent with the recording, and shown while it is played back). No hand search meanwhile.
    const recStart = performance.now();
    if (useCam) ar.aim({ kind: "breath" });
    recorded = await countdown(settings.seconds, (s, total) => {
      dial(t(inhale() ? "point.in" : "point.out"), t("point.secondsLeft", { n: Math.ceil(total - s) }), s / total);
      if (useCam) ar.status();   // a new picture into the trace (the drawing loop also does it, while it runs)
    });
    samples = recording.samples.slice();
    recording = null;
    if (useCam) {
      const breath = breathPhases(ar.trace(), recStart, performance.now());
      if (breath) session.notes[code].breath = breath;
      console.info(`Camera guidance: breathing at ${code}:`, breath ? `${breath.phases.length} phases, ${breath.rate ?? "?"} a minute, depth ${breath.depth}` : "not seen");
    }
  } finally {
    breathe(false);
    guide.hold(false);
    if (useCam) ar.aim(null);
  }
  if (!recorded) return;
  send(CMD.done);
  if (!settings.demo && samples.length < 2 * SAMPLE_RATE) {   // demo mode sends no audio, so it needs none
    session.results[code] = { finding: "error", error: "error.noSound" };
  } else {
    analyze(code, samples);
  }

  // 3. A moment to see it worked, then the next place.
  if (native) native.vibrate(120);
  else navigator.vibrate?.(120);
  $("breath").style.transform = "scale(0.62)";
  dial(t("point.done"), t("point.wellDone"), 1);
  await countdown(1.2, () => {});
}

// The breathing circle, drawn every frame from the curve the device uses too: (1 - cos(pi k)) / 2 (contract 4.1).
// breathe() starts it and returns its start time; breathe(false) stops it. drawBreath() is also called by the
// countdown's ticks, so the circle keeps moving (in step) where the browser slows down animation frames.
let breathing = 0, breathStart = 0;
function drawBreath() {
  if (!breathStart) return;
  const phase = ((performance.now() - breathStart) / 1000) % BREATH;
  const k = phase < BREATH_IN ? phase / BREATH_IN : 1 - (phase - BREATH_IN) / BREATH_OUT;
  $("breath").style.transform = `scale(${0.62 + 0.38 * (1 - Math.cos(Math.PI * k)) / 2})`;
}
function breathe(on = true) {
  const run = ++breathing;
  breathStart = on ? performance.now() : 0;
  $("breath").style.transform = "scale(0.62)";
  const frame = () => {
    if (run !== breathing) return;
    drawBreath();
    requestAnimationFrame(frame);
  };
  if (on) requestAnimationFrame(frame);
  return breathStart;
}

// Runs onTick about 20 times a second; resolves false if the session was stopped. seconds can be Infinity:
// a wait that only a tap (skippable) or Stop ends.
async function countdown(seconds, onTick, skippable = false) {
  const start = performance.now();
  skip = false;
  for (let elapsed = 0; !cancel && elapsed < seconds && !(skippable && skip); elapsed = (performance.now() - start) / 1000) {
    onTick(elapsed, seconds);
    drawBreath();
    const sound = contactNow();
    $("signalText").textContent = t({ none: "signal.none", noise: "signal.loud", quiet: "signal.quiet", good: "signal.ok" }[sound]);
    $("signalText").parentElement.classList.toggle("none", sound !== "good" && !settings.demo);
    await sleep(50);
  }
  return !cancel;
}

function dial(main, sub, progress) {
  $("dialMain").textContent = main;
  $("dialMain").classList.toggle("word", typeof main === "string");
  $("dialSub").textContent = sub;
  $("ringBar").style.strokeDashoffset = RING * (1 - progress);
}

// ---------- the AI: on this phone, or an AI server (contract 2) ----------
// Analyses one place in the background. A late answer never lands in a newer recording or a new check.
function analyze(code, samples) {
  const s = session, mine = { finding: "pending" };
  s.audio[code] = samples;
  s.results[code] = mine;
  s.pending.push(request(code, samples, s.id).then((result) => {
    if (s.results[code] !== mine) return;
    s.results[code] = result;
    if (s === session && !$("sResults").hidden) renderResults();
  }));
}

async function request(code, samples, sessionId) {
  if (!settings.server) return requestHere(code, samples);
  const form = new FormData();
  form.append("point", code);
  form.append("session_id", sessionId);
  if (settings.demo) {
    form.append("demo", "true");
    form.append("demo_case", settings.demo);
  } else {
    form.append("audio", toWav(samples), `${code}.wav`);
  }
  const notes = session?.id === sessionId ? session.notes[code] : null;   // optional fields (contract 2): how it was recorded
  if (notes?.contact) form.append("contact", notes.contact);
  if (notes?.breath) form.append("breath", JSON.stringify(notes.breath));
  // retry: the recording is fine and can simply be sent again; otherwise it needs recording again.
  // error: a text key; the server's own words (English, technical) only go to the console.
  try {
    const res = await fetch(api("/analyze"), { method: "POST", body: form, signal: AbortSignal.timeout(30000) });
    const body = await res.json().catch(() => ({}));
    if (res.status >= 500) {   // the server's own words are for the team
      console.warn(`AI server error ${res.status}:`, body.error);
      return { finding: "error", error: "error.server", retry: true };
    }
    if (!res.ok) {
      console.warn(`AI server refused the recording (${res.status}):`, body.error);
      return { finding: "error", error: "error.rejected" };
    }
    if (!FINDINGS.includes(body.finding)) return { finding: "error", error: "error.badAnswer", retry: true };
    return body;
  } catch (e) {
    return { finding: "error", error: describeFetchError(e), retry: true };
  }
}

function describeFetchError(e) {
  console.warn("AI server:", e);
  return e.name === "TimeoutError" ? "error.timeout" : "error.unreachable";
}

// The same, on this phone (ai/local.js): the server's answers without a server. Its errors mean what the server's do:
// 4xx, this recording can't be used (record it again); otherwise a fault, and the same recording can be tried again.
async function requestHere(code, samples) {
  try {
    const body = await analyzeHere({ point: code, samples: settings.demo ? null : samples, demo: !!settings.demo, demoCase: settings.demo || null });
    return FINDINGS.includes(body.finding) ? body : { finding: "error", error: "error.badAnswer", retry: true };
  } catch (e) {
    console.warn("On-phone AI:", e);
    return e.status >= 400 && e.status < 500 ? { finding: "error", error: "error.rejected" } : { finding: "error", error: "error.local", retry: true };
  }
}

// ---------- screens ----------
let shownAt = 0;
const settled = () => performance.now() - shownAt > 400;   // a double-tap must not also press the next screen's button

function show(id) {
  stopListening();
  const screen = $(id);
  if (!screen.hidden) return;   // already showing: content updates in place, without jumping
  document.querySelectorAll(".screen").forEach((s) => { s.hidden = s !== screen; });
  $("btnLang").hidden = id !== "sWelcome" && id !== "sConnect";   // the language is chosen at the start (and in Settings)
  window.scrollTo(0, 0);
  enter(screen);
  screen.querySelector("h1").focus({ preventScroll: true });   // screen readers announce the new screen
  shownAt = performance.now();
}

function enter(...elements) {   // a gentle fade-up for new content
  if (calm.matches) return;
  for (const el of elements) el.animate([{ opacity: 0.35, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], { duration: 320, easing: "ease-out" });
}

let noticeShown = [null];
function notice(key, vars) {   // no key: hide it. Kept as a key, so it follows a change of language.
  noticeShown = [key, vars];
  $("notice").textContent = key ? t(key, vars) : "";
  $("notice").hidden = !key;
}

function showReady() {
  const left = remaining().length;
  const partial = session && left > 0 && left < places().length;
  $("readyTitle").textContent = t(partial ? "ready.titleContinue" : "ready.title");
  $("btnBegin").textContent = partial ? t("ready.continue", { n: left }) : t("ready.begin");
  $("step2").innerHTML = t("ready.step2", { n: settings.seconds, places: ORDER.length });
  $("btnQuick").hidden = partial;   // a quick test would start over and lose the places already recorded
  $("btnVoice").hidden = settings.agent === true;   // with the AI guide there is nothing to switch: it speaks (and reads, if it goes away)
  $("btnPerson").hidden = settings.profiles !== "on";
  $("personText").textContent = personNow() ? t("ready.who", { name: personNow().name }) : t("ready.whoNone");
  $("btnCamera").hidden = !canCamera;
  $("cameraHint").hidden = !canCamera || !settings.camera;
  $("readyNote").hidden = !settings.demo;
  $("readyNote").textContent = settings.demo ? t("ready.demo", { case: t(`case.${settings.demo}`) }) : "";
  show("sReady");
}

function verdict(r) {
  if (!r) return { cls: "todo", chip: t("chip.notRecorded") };
  if (r.finding === "pending") return { cls: "todo", chip: t("chip.analysing"), pending: true };
  if (r.finding === "error") return { cls: "unclear", chip: t(r.retry ? "chip.notChecked" : "chip.again"), detail: t(r.error), retry: r.retry };
  if (r.finding === "unusable" || r.quality < MIN_QUALITY) return { cls: "unclear", chip: t("chip.again"), detail: t("detail.unclear") };
  const detail = [Number.isFinite(r.confidence) && t("detail.confidence", { pct: percent(r.confidence) }), r.demo && t("detail.example")].filter(Boolean).join(" · ");
  return r.finding === "normal" ? { cls: "ok", chip: t("chip.clear"), detail } : { cls: "warn", chip: t(`finding.${r.finding}`), detail };
}

const MARK = { ok: "check", warn: "alert", unclear: "retry", todo: "retry" };
const STYLE = { warn: "warn", pending: "unclear", retry: "unclear", unclear: "unclear", ok: "ok" };   // overall answer → colour
const SHORT = { warn: "short.warn", retry: "short.unfinished", unclear: "short.unfinished", ok: "short.ok" };   // for earlier checks
// Also with a demo result (an example's answer, said on the row): the recording made is still worth hearing.
const listenable = (code) => session.audio[code]?.length > 0;

let overallKey = "ok";   // the overall answer on the results screen: warn, pending, retry, unclear or ok
function showResults() {
  resetRestart();
  show("sResults");
  renderResults();
  logCameraCheck();
  (guideOn && guide.connected
    ? guide.finish(`The check is finished. Tell the person the result: say exactly this and nothing more, do not interpret it and do not name any illness: "${t(`overall.${overallKey}.title`)}. ${t(`overall.${overallKey}.text`)}"`)
    : Promise.resolve(false)).then((told) => told || $("sResults").hidden || say(`overall.${overallKey}`));
}

function renderResults() {
  const codes = places();
  const verdicts = Object.fromEntries(codes.map((c) => [c, verdict(session.results[c])]));
  const all = Object.values(verdicts);
  const any = (test) => all.some(test);
  const key = any((v) => v.cls === "warn") ? "warn" : any((v) => v.pending) ? "pending" : any((v) => v.retry) ? "retry"
    : any((v) => v.cls !== "ok") ? "unclear" : "ok";
  overallKey = key;
  const cls = STYLE[key];
  $("overall").className = `overall ${cls}`;
  $("overallIcon").innerHTML = icon(MARK[cls]);
  $("overallTitle").textContent = t(`overall.${key}.title`);
  $("overallText").textContent = t(`overall.${key}.text`);
  $("checkDate").textContent = t("results.checked", { date: dateTime(session.started) }) + (personOf(session) ? ` · ${personOf(session).name}` : "");
  $("quickNote").hidden = !session.quick;
  $("quickNote").textContent = t("results.quickNote", { places: ORDER.length });
  for (const [id, view] of [["mapFront", "front"], ["mapBack", "back"]]) {   // a quick test shows only the side it recorded
    drawBody($(id), view, (c) => verdicts[c].cls, codes);
    $(id).toggleAttribute("hidden", !codes.some((c) => POINTS[c].view === view));   // an <svg> has no .hidden property
  }
  $("mapFront").parentElement.classList.toggle("one", !codes.some((c) => POINTS[c].view === "back"));   // one drawing: centred

  $("resultList").replaceChildren(...codes.map((code) => {
    const v = verdicts[code], audio = session.audio[code];
    const li = document.createElement("li");
    li.className = v.cls;
    li.innerHTML = `<span class="mark">${icon(MARK[v.cls])}</span><div class="what"><b></b><span class="chip"></span><small></small></div>` +
      (listenable(code) ? `<div class="wave" aria-hidden="true">${breathBands(code, audio)}${waveform(audio)}<b class="breath-now" hidden></b></div>` : "") + `<div class="acts"></div>`;
    [li.querySelector("b").textContent, li.querySelector(".chip").textContent, li.querySelector("small").textContent] = [title(code), v.chip, detailOf(code, v)];
    const acts = li.querySelector(".acts");
    if (listenable(code)) {
      const b = button("play", t("action.listen"), () => listen(code));
      b.dataset.listen = code;
      acts.append(b);
    }
    if (v.retry) acts.append(button("retry", t("action.retry"), () => { analyze(code, audio); renderResults(); }));
    acts.append(button("retry", t("action.record"), () => { if (!needDevice()) runSession([code]); }));
    return li;
  }));
  listenButtons();
  $("breathLegend").hidden = !codes.some((c) => listenable(c) && session.notes[c]?.breath);   // what the light bands are

  const earlier = pastChecks(key === "pending" ? null : { id: session.id, started: session.started, key, quick: session.quick, who: session.person })
    .filter((c) => c.id !== session.id && SHORT[c.key] && (!session.person || c.who === session.person)).sort((a, b) => b.started - a.started).slice(0, 3);
  $("earlier").hidden = !earlier.length;
  $("earlierList").innerHTML = earlier.map((c) => `<li><i class="dot ${STYLE[c.key]}"></i><span>${dateTime(c.started)}${c.quick ? ` · ${t("short.quick")}` : ""}</span><b>${t(SHORT[c.key])}</b></li>`).join("");
}

// The small line under a place's answer: the verdict's detail, and "weak contact" when the recording was started
// with poor sound (contactNow).
function detailOf(code, v) {
  const weak = session.notes[code]?.contact === "weak" && v.cls !== "todo";
  return [v.detail, weak && t("detail.weakContact")].filter(Boolean).join(" · ");
}

// The breaths in the camera saw while this place was recorded (notes.breath), as bands on its waveform.
function breathBands(code, samples) {
  const breath = session.notes[code]?.breath, seconds = samples.length / SAMPLE_RATE;
  if (!breath || !seconds) return "";
  const pct = (s) => `${Math.min(100, (100 * s) / seconds).toFixed(2)}%`;
  return `<div class="bands">${breath.phases.filter((p) => p.phase === "in").map((p) => `<i style="left:${pct(p.from)};width:${pct(p.to - p.from)}"></i>`).join("")}</div>`;
}

// A recording's outline (min/max per column), worked out once per recording.
const waves = new WeakMap();
function waveform(samples) {
  if (!waves.has(samples)) {
    const cols = 120, step = samples.length / cols, peak = samples.reduce((m, v) => Math.max(m, Math.abs(v)), 1);
    let d = "";
    for (let x = 0; x < cols; x++) {
      let lo = 0, hi = 0;
      for (let i = Math.floor(x * step); i < Math.floor((x + 1) * step); i++) { lo = Math.min(lo, samples[i]); hi = Math.max(hi, samples[i]); }
      d += `M${x + 0.5} ${(20 - (19 * hi) / peak).toFixed(1)}V${(20.5 - (19 * lo) / peak).toFixed(1)}`;
    }
    waves.set(samples, `<svg viewBox="0 0 ${cols} 40" preserveAspectRatio="none"><path d="${d}"/></svg><i class="played"></i>`);
  }
  return waves.get(samples);
}

// Earlier checks on this phone: the date and the overall answer only, never the audio.
function pastChecks(update) {
  let list = [];
  try { list = JSON.parse(localStorage.getItem("respirai-checks")) || []; } catch (e) { /* none yet */ }
  if (update) {
    list = [update, ...list.filter((c) => c.id !== update.id)].slice(0, 20);
    try { localStorage.setItem("respirai-checks", JSON.stringify(list)); } catch (e) { /* not essential */ }
  }
  return list;
}

// "Share with a doctor": a short summary and the recordings, through the phone's own share sheet
// (email, WhatsApp…). Where sharing files isn't possible, the summary alone; on a computer, print / save as PDF.
async function share() {
  const lines = places().map((c) => {
    const v = verdict(session.results[c]);
    const detail = v.cls === "unclear" ? (session.notes[c]?.contact === "weak" ? t("detail.weakContact") : "") : detailOf(c, v);
    return `• ${title(c)}: ${v.chip}${detail ? ` (${detail})` : ""}`;
  });
  const text = [t("share.heading", { date: dateTime(session.started) }), ...(session.quick ? [t("results.quickNote", { places: ORDER.length })] : []), `${$("overallTitle").textContent}.`, ...lines, "", t("results.disclaimer")].join("\n");
  const day = new Date(session.started).toISOString().slice(0, 10);
  const files = places().filter(listenable).map((c) => new File([toWav(session.audio[c])], `respirAI ${day} ${title(c).replace(/[^\p{L}\p{N} -]+/gu, "")}.wav`, { type: "audio/wav" }));
  // How it was recorded, for the team (checkJson): a .json beside the recordings. Browsers that won't share a .json
  // get it as .txt; if they won't share that either, the recordings go without it.
  const details = JSON.stringify(checkJson(), null, 2), named = (ext, type) => new File([details], `respirAI ${day} details.${ext}`, { type });
  const withJson = files.length ? [...files, named("json", "application/json")] : files;
  const sheet = { title: t("share.title"), text };
  if (native) {   // the phone app: Android's share sheet, with the recordings (else the summary alone)
    try {
      await native.share({ ...sheet, files: withJson });
    } catch (e) {
      if (e.name !== "AbortError") { console.warn("Share failed:", e); await native.share(sheet).catch(() => {}); }
    }
    return;
  }
  try {
    const asText = files.length ? [...files, named("txt", "text/plain")] : files;
    const best = [withJson, asText, files].find((f) => f.length && navigator.canShare?.({ files: f }));
    if (best) await navigator.share({ ...sheet, files: best });
    else if (navigator.share) await navigator.share(sheet);
    else print();
  } catch (e) {
    if (e.name !== "AbortError") { console.warn("Share failed:", e); print(); }   // AbortError: the share sheet was closed
  }
}

// What the team needs to look at a check afterwards (shared as a .json with the recordings): per place, the answer,
// how the chest piece sounded when the recording started (contact), and with the camera the breaths it saw (breath)
// and how placing went (camera: seconds, auto = the camera started it, cm from the place then, edge for the sides);
// for the check, how the camera calibration went. Never the picture or the sound itself.
function checkJson() {
  return {
    app: "respirAI", started: new Date(session.started).toISOString(), quick: session.quick, seconds: settings.seconds, demo: settings.demo || null,
    person: session.person,   // a profile's random id (never its name), or null
    camera: session.calInfo ? { calibration: session.calInfo } : null,
    places: Object.fromEntries(places().filter((c) => session.results[c] || session.notes[c]).map((c) => {
      const r = session.results[c] || {};
      return [c, { finding: r.finding ?? null, confidence: r.confidence ?? null, quality: r.quality ?? null, ...session.notes[c] }];
    })),
  };
}

// In the console, after a check with the camera: how each place went (the same numbers as in the .json).
function logCameraCheck() {
  const rows = Object.fromEntries(places().filter((c) => session.notes[c]?.camera).map((c) => {
    const n = session.notes[c];
    return [c, { ...n.camera, contact: n.contact, breaths: n.breath ? n.breath.phases.length : 0, rate: n.breath?.rate ?? null }];
  }));
  if (!Object.keys(rows).length) return;
  console.info("Camera guidance, this check:", session.calInfo);
  console.table(rows);
}

// Listen / Stop: one recording at a time, with the waveform showing how far it has played.
let playing = null;   // { code, started, seconds }

function listen(code) {
  const again = playing && playing.code === code;
  stopListening();
  if (!again) {
    const seconds = play(session.audio[code], () => { playing = null; listenButtons(); });
    playing = { code, started: performance.now(), seconds };
    followBreath(playing);
  }
  listenButtons();
}

// While a recording plays: "Breathing in" / "Breathing out" on its waveform, as the camera saw it at that moment
// (not the AI's answer: where the breaths were, to listen for what happens in each).
function followBreath(now) {
  const breath = session.notes[now.code]?.breath;
  if (!breath) return;
  const tick = () => {   // the row is looked up each time: an answer arriving meanwhile draws the list again
    const label = document.querySelector(`[data-listen="${now.code}"]`)?.closest("li").querySelector(".breath-now");
    if (!label) return;
    if (playing !== now) { label.hidden = true; return; }
    const phase = phaseAt(breath, (performance.now() - now.started) / 1000);
    label.hidden = !phase;
    const text = phase ? t(`results.breath.${phase}`) : "";
    if (label.textContent !== text) label.textContent = text;
    setTimeout(tick, 100);   // a timer, not animation frames: those can stop (a phone saving battery, a hidden page)
  };
  tick();
}

function stopListening() {
  stopPlayback();
  playing = null;
  listenButtons();
}

function listenButtons() {
  document.querySelectorAll("[data-listen]").forEach((b) => {
    const on = !!playing && b.dataset.listen === playing.code;
    b.innerHTML = on ? `${icon("stop")} ${t("action.stop")}` : `${icon("play")} ${t("action.listen")}`;
    b.setAttribute("aria-pressed", on);
    b.classList.toggle("playing", on);
    const li = b.closest("li");
    li.classList.toggle("playing", on);
    if (on) {
      li.style.setProperty("--dur", `${playing.seconds}s`);
      li.style.setProperty("--delay", `${-(performance.now() - playing.started) / 1000}s`);
    }
  });
}

// "Start a new check" clears the results, so it asks for a second, separate tap.
let armedAt = -Infinity, disarm = null;
function resetRestart() {
  clearTimeout(disarm);
  armedAt = -Infinity;
  $("btnRestart").textContent = t("results.restart");
}

function button(iconName, label, onClick) {
  const b = document.createElement("button");
  b.className = "btn secondary small";
  b.innerHTML = `${icon(iconName)} ${label}`;
  b.addEventListener("click", onClick);
  return b;
}

// Front or back outline with its points (codes: which places to mark); stateOf(code) gives each dot's class.
function drawBody(svg, view, stateOf, codes = ORDER) {
  const [left, right] = (view === "front" ? ["body.right", "body.left"] : ["body.left", "body.right"]).map((k) => t(k));
  svg.innerHTML = `<use href="#silhouette" class="sil"/><text x="0" y="14" class="side l">${left}</text><text x="160" y="14" class="side r">${right}</text>
    <text x="80" y="187" class="view">${t(view === "front" ? "body.front" : "body.back")}</text>` +
    codes.filter((c) => POINTS[c].view === view).map((c) => {
      const { x, y } = POINTS[c], s = stateOf(c);
      return `<g class="pt ${s}"><circle class="halo" cx="${x}" cy="${y}" r="8"/><circle cx="${x}" cy="${y}" r="${s === "here" ? 8 : 6}"/></g>`;
    }).join("");
}

// ---------- small live waveform: shows sound is coming through ----------
const canvas = $("wave"), ctx = canvas.getContext("2d");
let gain = 1;

(function drawWave() {
  requestAnimationFrame(drawWave);
  if ($("sPoint").hidden) return;
  const w = Math.round(canvas.clientWidth * devicePixelRatio), h = Math.round(canvas.clientHeight * devicePixelRatio);
  if (canvas.width !== w || canvas.height !== h) [canvas.width, canvas.height] = [w, h];
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = getComputedStyle(canvas).color;
  ctx.lineWidth = devicePixelRatio;
  ctx.beginPath();
  let peak = 0;
  for (let x = 0; x < w; x++) {   // min/max per pixel column
    let lo = 0, hi = 0;
    for (let i = Math.floor((x * ring.length) / w); i < Math.floor(((x + 1) * ring.length) / w); i++) {
      const v = ring[(ringPos + i) % ring.length];
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
    peak = Math.max(peak, hi, -lo);
    ctx.moveTo(x + 0.5, h / 2 - (hi * gain * h) / 2);
    ctx.lineTo(x + 0.5, h / 2 - (lo * gain * h) / 2 + 1);
  }
  ctx.stroke();
  gain += (Math.min(50, 0.9 / Math.max(peak, 1e-4)) - gain) * 0.05;  // auto-gain: quiet breath sounds stay visible
})();

function showStats() {
  $("stats").textContent = stream.received
    ? t("settings.stats", { received: stream.received, lost: stream.lost, bytes: stream.packetSamples * 2 + 2 })
    : t("settings.noSignal");
}
setInterval(showStats, 1000);

// ---------- buttons ----------
$("btnConnect").addEventListener("click", () => connect(bluetooth, $("btnConnect")));
$("btnPractice").addEventListener("click", () => {   // window.fakeBt: the tests and the console can make it rub (fake-bluetooth.js)
  const bt = fakeBluetooth({ battery: 255, drop: 0.005 });   // 255: like the real device, which has no battery sense, so no battery shows
  if (!params.has("fakebt")) window.fakeBt = bt;
  connect(bt, $("btnPractice"));
});
$("btnBegin").addEventListener("click", () => {
  if (!settled() || needDevice() || needPerson()) return;
  if (!session || !remaining().length || session.quick || session.person !== (personNow()?.id ?? null)) newSession();
  runSession(remaining());
});
$("btnQuick").addEventListener("click", () => {   // one place, then its result
  if (!settled() || needDevice() || needPerson()) return;
  newSession(QUICK);
  runSession(QUICK);
});
$("btnNow").addEventListener("click", () => { if (settled()) skip = true; });
$("btnStop").addEventListener("click", () => { if (settled() && running) stopSession(); });
$("btnRestart").addEventListener("click", () => {
  const since = performance.now() - armedAt;
  if (since < 400) return;   // the two taps of a double-tap count as one
  if (since > 4000) {
    armedAt = performance.now();
    $("btnRestart").textContent = t("results.restartConfirm");
    disarm = setTimeout(resetRestart, 4000);
    return;
  }
  resetRestart();
  newSession();
  showReady();
});
$("notice").addEventListener("click", () => notice());   // tap to dismiss
$("btnShare").addEventListener("click", share);
$("btnVoice").addEventListener("click", () => {
  settings.voice = !settings.voice;
  saveSettings();
  if (settings.voice) {
    preloadVoice(current().code);
    say("voiceOn");
  } else {
    guideOn = false;
    hush();
  }
});
// The camera guidance. On: the camera is asked for now, at the tap (and MediaPipe loaded once, so the first place
// doesn't wait), then switched off again until a check starts. Refused or impossible here: the switch goes back off.
$("btnCamera").addEventListener("click", () => {
  settings.camera = !settings.camera;
  saveSettings();
  showReady();
  if (!settings.camera) return;
  if (noticeShown[0]?.startsWith("cam.")) notice();
  openCamera().then((ok) => {
    if (!running) ar.close();
    if (!ok && !running) {
      settings.camera = false;
      saveSettings();
      if (!$("sReady").hidden) showReady();
    }
  });
});
$("btnGuideMic").addEventListener("click", () => guide.toggleMic());
// The AI guide's own screen. Yes: the agent guides the checks of this visit; it needs the microphone, asked for here, at
// the tap. Refused, or the agent away: the instructions are read aloud instead (settings.voice is on with it).
$("btnGuideYes").addEventListener("click", () => {
  settings.agent = settings.voice = true;
  saveSettings();
  preloadVoice(current().code);
  guide.allow().then(() => { micOk = true; if (noticeShown[0] === "guide.noMic") notice(); }, () => notice("guide.noMic"));
  showReady();
});
$("btnGuideNo").addEventListener("click", () => {
  settings.agent = false;
  showReady();
});
$("btnPerson").addEventListener("click", () => showPeople());
$("btnAddPerson").addEventListener("click", addPerson);
$("personName").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addPerson(); } });
$("btnForget").addEventListener("click", () => {
  try { localStorage.removeItem("respirai-checks"); } catch (e) { /* nothing stored */ }
  $("earlier").hidden = true;
});
$("btnSettings").addEventListener("click", () => $("settings").showModal());
$("micTest").href = `mic-test.html${location.search}`;   // the team's microphone test, with the same options (e.g. ?fakebt)
$("btnLang").addEventListener("click", chooseLanguage);
$("btnLangRow").addEventListener("click", chooseLanguage);
$("btnWelcome").addEventListener("click", () => {
  settings.welcomed = true;
  saveSettings();
  show("sConnect");
});
for (const d of [$("settings"), $("languages"), $("people")]) d.addEventListener("click", (e) => { if (e.target === d) d.close(); });   // tap outside closes
$("btnTest").addEventListener("click", async () => {
  $("btnTest").disabled = true;
  $("testResult").textContent = t("settings.checking");
  try {   // the AI on this phone, or the server in the setting
    const h = settings.server ? await (await fetch(api("/health"), { signal: AbortSignal.timeout(5000) })).json() : await healthHere();
    $("testResult").textContent = t("settings.testOk", { model: h.model_version, dummy: h.dummy ? t("settings.dummy") : "", clips: h.demo_clips });
  } catch (e) {
    $("testResult").textContent = !settings.server ? t("error.local") : e.name === "TimeoutError" ? t("error.timeout") : t("settings.unreachable", { server: settings.server });
  } finally {
    $("btnTest").disabled = false;
  }
});

// ---------- language ----------
function chooseLanguage() {
  $("languageList").replaceChildren(...LANGUAGES.map((l) => {
    const b = document.createElement("button");
    Object.assign(b, { type: "button", className: "language", lang: l.code, textContent: l.name });
    b.setAttribute("aria-pressed", l.code === current().code);
    b.addEventListener("click", async () => {
      $("languages").close();
      settings.lang = l.code;
      saveSettings();
      await setLanguage(l.code);
      refreshTexts();
    });
    return b;
  }));
  $("languages").showModal();
}

// Everything on screen that code wrote, in the current language (setLanguage does the fixed text in index.html).
function refreshTexts() {
  $("langCode").textContent = current().code.toUpperCase();
  $("langName").textContent = current().name;
  $("server").placeholder = t("settings.onPhone");
  native?.pickerTexts({ scanning: t("picker.scanning"), cancel: t("picker.cancel"), availableDevices: t("picker.devices"), noDeviceFound: t("picker.none") });
  for (const o of $("demo").options) o.textContent = o.value ? t("settings.demo.on", { case: t(`case.${o.value}`) }) : t("settings.demo.off");
  notice(...noticeShown);
  connectNote(connectNoteKey);
  showBattery();
  showStats();
  resetRestart();
  if (!$("sReady").hidden) showReady();
  if (!$("sResults").hidden) renderResults();
  if (pointCode) pointTexts(pointCode);
  if ($("people").open) showPeople();
}

await setLanguage(settings.lang || detect());   // the phone's language until the user picks one
refreshTexts();
if (!settings.welcomed) show("sWelcome");
document.documentElement.classList.remove("loading");

// Works without a connection once opened (the AI on the phone too), and can be installed. Not in the phone app:
// its files are on the phone already, and an old cached copy must never outlive an app update.
if ("serviceWorker" in navigator && isSecureContext && !native) navigator.serviceWorker.register("sw.js").catch((e) => console.warn("No offline mode:", e.message));
