# app/

The app. One web app, used three ways: in Chrome on the phone (demo device: Samsung S25 Ultra) or on a computer, from GitHub Pages (`https://denis-furtuna.github.io/respirAI/`, see [`pages.yml`](../.github/workflows/pages.yml)), and as the Android app built from it ([`phone/`](../phone/README.md)). The AI runs on the phone, so none of them needs a laptop or a server. No build step for the web app itself. Not on iPhone: Safari has no Web Bluetooth.

Wording rule: the UI never says "diagnosis". Use "finding", "screening", "possible abnormal sounds, see a doctor".

## Files

| File | What it does | Tasks |
|---|---|---|
| `index.html`, `style.css` | the page. No CDNs or web fonts, so it works offline on the hotspot | — |
| `img/`, `manifest.webmanifest`, `sw.js` | the logo (made from `docs/brand/`) and icons; the app can be added to the home screen and opens without a connection once loaded | — |
| `device.js` | the device over Web Bluetooth ([contract 1](../docs/ARCHITECTURE.md#1-firmware--app-ble)) | A1, A9 |
| `fake-bluetooth.js` | a fake device behind a fake Web Bluetooth API, so the real Bluetooth code runs without hardware (practice run, `?fakebt`) | — |
| `audio.js` | packets → audio (sequence numbers, gap filling, packet size learned from the first packet), WAV encoding, playback | A2, A6, A11 |
| `tests/` | browser tests and their runner, see *Automated tests* | — |
| `i18n/` | translations: English, Română, Español, Français, Deutsch (see *Languages* below) | — |
| `app.js` | waveform, torso diagram, guided flow, analysis (on the phone, or `/analyze` on an AI server: [contract 2](../docs/ARCHITECTURE.md#2-app--ai-http)), results | A3–A8 |
| `ai/` | **the AI on the phone**: `pipeline.js` is `ai/preprocess.py`, `ai/quality.py` and the window combining of `ai/inference.py` in JavaScript; `worker.js` runs it with the model (ONNX Runtime Web) off the main thread and answers like `POST /analyze`; `local.js` is the app's side | — |
| `model/` | the trained model for `ai/` (see its README); empty until trained: dummy answers, like the server without weights | — |
| `native.js`, `native-bluetooth.js` | only in the Android app: the phone's own Bluetooth (behind the Web Bluetooth calls `device.js` uses), speech, wake lock, share sheet ([`phone/`](../phone/README.md)) | — |
| `voice.js`, `voice/` | the **recorded voice** for the spoken instructions: clips made once with ElevenLabs, played from the app's own files (see *Spoken instructions* below) | — |
| `guide.js`, `guide-config.js`, `guide-sdk/` | the **voice guide**: an ElevenLabs conversational agent over the guided flow, which talks the person through the check and answers questions (see *Voice guide* below); `guide-sdk/` is ElevenLabs' client library in one file | — |
| `ar/` | the **camera guidance**: `geometry.js` (the body from the shoulders, the breastbone calibration, the places, which way to move), `tracker.js` (the front camera and MediaPipe Pose + Hands, or the drawn person of `?fakecam`), `index.js` (what the camera sees now, drawn over the picture); `models/` holds MediaPipe's two models (see *Camera guidance* below) | — |
| `mic-test.html`, `mic-test.js` | the team's **microphone test**: the device's mic and Bluetooth stream, live (see *Microphone test* below) | F2–F6, E3 |
| `privacy.html` | the privacy policy (English, Română), for Google Play | — |
| `waitlist.html` | the **waitlist page**: borrow the device for free and help the AI learn; one standalone page, English only, not part of the app's flow. The Google Form link and the contact email are set at the bottom of the file | — |

## Languages

The app opens in the phone's language when it has it (else English); the globe button on the first screens and *Settings → Language* change it, and the choice is remembered. Dates, percentages and plurals follow the language (Romanian: „15 secunde”, „20 de secunde”), and the spoken instructions use it too.

All text is in `i18n/<code>.js`, one file per language, loaded only when chosen. `en.js` is the reference: a missing text falls back to English, and the tests check every language has every text with the same `{placeholders}` and all the plural forms it needs. To add a language: copy `en.js`, translate the values, add a line to `LANGUAGES` in `i18n/index.js`. The AI server's own messages are never shown; the app shows its own words, in the user's language.

## Spoken instructions

With *Read the instructions aloud* on, the app says where to place the chest piece, when to breathe, and the result. Everything it says is fixed text, so each sentence is recorded once per language with an [ElevenLabs](https://elevenlabs.io) voice and kept in `voice/<language>/<clip>.mp3`. The app only plays these files: it never calls ElevenLabs, so there is no API key in it, it works offline, and nothing leaves the phone.

```bash
# once, and again after changing a spoken text in i18n/ (only what changed is recorded)
ELEVENLABS_API_KEY=... node app/dev/make_voice.mjs --voice "<name or voice id>"
node app/dev/make_voice.mjs --list        # the voices of your ElevenLabs account, with their ids
node app/dev/make_voice.mjs --dry-run     # what would be recorded and how many characters, no key needed
```

Then commit `app/voice/`. The key is read from the environment only: **never put it in the repository** (it is public). The voice must be among your account's voices (*My Voices*); the script remembers it in `voice/manifest.json`, so later runs need no `--voice`.

`voice/manifest.json` also holds the text each clip was recorded from. The app plays a clip only while that is exactly the text on screen; for a sentence with no clip, a text changed since, or a language not recorded, it uses the phone's own voice (Android's in the phone app, the browser's otherwise), as it did before. So a missing or outdated clip is never wrong, only less pleasant. The sentences are listed in `CLIPS` in `voice.js` (33 per language).

## Voice guide

An optional layer over the check: an [ElevenLabs agent](https://elevenlabs.io/docs/eleven-agents/overview) the person can talk to while their hands hold the chest piece. It says where to put it, hears "ready" and starts the recording, answers questions like "where exactly?", and says the result. It is offered on its own screen, *AI guide*, right after the device connects, once per visit: what it does, what data it takes (what the person says goes to ElevenLabs; the lung recordings stay on the phone), then *Yes, use the guide* or *No, thanks*. Yes: the ready screen has no voice switch, the agent guides the check (and the app reads the instructions aloud itself if the agent can't be used: no internet, no microphone). No: the ready screen has the switch *Read the instructions aloud*. The screen is skipped when there is no agent or no internet.

What stays in the app: the timer, the breathing circle, the device's lights, the AI, every screen and button. The agent only speaks and presses two buttons. While the stethoscope records, the phone's microphone is off and the agent is silent, so neither voice ends up in the recording. If the agent can't be reached, or goes away mid-check, the app says so once and goes on with its own spoken instructions.

Unlike the rest of the app, it needs internet, and what the person says goes to ElevenLabs, together with the place and result texts the agent is told (`privacy.html` says so). The stethoscope's recordings never go to it.

**Setting up the agent** (once, in ElevenLabs → Agents → new blank agent):

1. **System prompt**: paste [`dev/voice-guide-agent.md`](dev/voice-guide-agent.md). **First message**: leave empty, so the agent waits for the app.
2. **Voice**: the one the clips in `voice/` were made with, so both sound the same. **Languages**: add every language the app has (English, Romanian, Spanish, French, German).
3. **Tools → Add tool → Client**, twice, both without parameters and with **Wait for response** on:
   - `start_recording`: "The person says the chest piece is in place. Starts the recording. The answer says what to tell the person."
   - `stop_check`: "The person wants to stop or cancel the check."
4. **Security → Overrides**: allow **Agent language** (the app asks for the person's language; without this the agent uses its default language). Leave authentication off: the app connects with the agent id alone.
5. Copy the **agent id** into `guide-config.js`, or try it first with `?agent=<id>` on the web app.

How the app talks to the agent: messages starting with `[APP]` (`tellGuide` in `app.js`) name the language to speak and carry the on-screen texts in that language, and the prompt tells the agent these come from the app. The agent's tools are `guideTools` in `app.js`; their names must match the ones in ElevenLabs.

In the Android app the guide needs the microphone permission (`phone/android_setup.py` adds it), which Android asks for at the first use.

## Camera guidance

An optional switch on the ready screen, *Use the camera to find each place* (off unless chosen; remembered). With it on, the front places show the person in the front camera, mirrored like a mirror, with the place drawn on their body (the back places, left out of the check for now, would keep the drawing: they need a helper). The phone stands on a stand facing the person.

0. **Where to sit, once per check, first:** the picture and the voice say what is wrong until the person is well placed for 1 s: too dark (the picture's brightness), nobody there, part of the chest out of the picture (too close, or the phone aimed too high), too far (shoulders under 16 % of the picture's width), or turned or leaning (MediaPipe's depth of the two shoulders, the shoulders' slope). *Continue anyway* skips it. `framing()` in `ar/geometry.js` has the limits.
1. **Once per check, after that:** the person puts the chest piece on the notch at the top of the breastbone and holds it still, then on its lower tip. Every place is worked out from these two points and the shoulders, so the person's size and the way the hand holds the chest piece are taken into account. *Skip* uses average proportions instead.
2. **Each front place:** a red zone about 2.5 cm across, an arrow from the hand to it, and the way to go in the person's own terms on the picture ("Move it down (6 cm)"). The way is also said aloud, whether or not the instructions are read aloud: by the AI guide, when it is on, which is told the way and the distance and says it in its own words; otherwise by the recorded clips ("Move it down" when further than 6 cm, "A little lower" when close; the phone's voice until the clips are recorded). Held still in the zone for 1.2 s while sound arrives from the device, the recording starts as if *It's in place, start now* had been tapped (after "That's the place. Hold it still." has been said); the button still works. *Show the breastbone again* repeats step 1.
   **The sound has to be good too.** The live sound is checked as the AI checks a recording (`quality()` in `ai/pipeline.js`, on the last 2 s: level, clipping, rubbing and knocks). On the place but with poor sound (rubbing, clothes, not pressed flat), the picture and the voice say "Press it flat on bare skin and hold it still" and the recording waits; held still there for 5 s with the sound still poor, it starts anyway and the place is marked *weak contact* on the results and in what is sent with the recording (`contact` in contract 2). The thresholds are a first guess: tune them with the real device.
3. **The sides (Ll, Lr)** depend on how wide the body is, not only on the shoulders: there the camera also takes the body's outline (MediaPipe's segmentation mask, only while a side place is looked for) and puts the place just inside the body's edge at that height, so a broader body gets it further out. The person is asked to lift that arm a little, so the side is seen: an arm hanging against the side would take the outline round to the elbow, so while the scan meets that arm (from Pose's shoulder, elbow and wrist) nothing is measured. Once the hand is at the place the edge is kept as it is (the fingers round the side would push it out). Without an outline (arm down, too close), average proportions.
4. **While recording** the camera only follows the breathing: the height of the middle between the shoulders, about 15 times a second, no hand search, the picture kept playing out of sight. `breathPhases()` in `ar/geometry.js` turns that into when each breath in and out was (seconds from the recording's start; the straight-line lean taken out, smoothed over 0.7 s, a turn counted once the shoulders come back 30 % of the depth). It is sent with the recording (`breath` in contract 2) and, for checking it by ear, the results show the breaths in as light bands on the waveform and "Breathing in · camera" / "Breathing out · camera" while it plays. Nothing about it is shown as a result. After the check the camera is switched off.

How: MediaPipe Pose finds the shoulders, MediaPipe Hands the hand (the middle of the index and middle knuckles stands for the chest piece; the same hand is followed from picture to picture, so the free hand is not taken for it). Body coordinates follow the shoulders, so leaning in or out doesn't move the places, and the picture is shown whole, in its own shape. Everything runs on the phone; the picture is never saved or sent (`privacy.html` says so).

Files: MediaPipe's library (`@mediapipe/tasks-vision`, Apache-2.0) comes from npm like ONNX Runtime: `phone/build_web.py` copies it into `vendor/mediapipe/` (the version in `ar/tracker.js` must match `phone/package.json`); the plain-http dev servers fall back to jsDelivr. The two models are committed in `ar/models/`, from Google's MediaPipe model storage (Apache-2.0): `pose_landmarker_lite.task` (float16, v1) and `hand_landmarker.task` (float16, v1). In the Android app the camera needs the CAMERA permission (`phone/android_setup.py` adds it), asked at the first use.

**Profiles** (optional, Settings → *Who uses this phone* → *Several people*; off unless chosen): the ready screen then says whose check it is (*Change* opens the list: choose, add a name, *Forget*). A person's breastbone (from their calibration) and sides (the measured edges) are kept on the phone (`respirai-people` in localStorage), so their next check skips the calibration (*Show the breastbone again* redoes it and keeps the new one), and the results list only their earlier checks. The details shared with the recordings carry the profile's random id, never the name.

Without a camera, `?fakecam` draws a person whose hand moves where it is asked: the whole guidance runs in a practice run and in `tests/ar.html`.

## How a screening runs

Designed so an elderly person can follow it: one screen at a time, large text and buttons, plain words.

0. **Welcome** (first time only): the language, what the app is and isn't (not a diagnosis), privacy in one line, and what to do in an emergency (112).
1. **Connect:** one button. "Try a practice run" connects to the fake device instead.
2. **Before we start:** three short instructions, a switch to **read the instructions aloud** (spoken only before each recording, never during it, so the stethoscope doesn't pick it up; off every time the app opens), then *Begin*, or **Quick test: one place**, which records only the upper chest, left, and shows its result alone (marked as a quick test on the results, in the shared summary and under earlier checks). The device streams all the time from here, so the app can tell when no sound is arriving.
3. **Each of the 5 places** (front → sides; the back is left out of the check for now, see `ORDER` in app.js): the body drawing and plain words say where. There is no clock for placing the chest piece: the recording starts at *It's in place, start now* (or when the voice guide hears that it is in place), then 12 s of recording (two whole breaths of 6 s: in 2.5 s, out 3.5 s, so it ends at the bottom of a breath) while a circle paces the breathing: 4 s in, 5 s out. The first place starts with one practice breath, so the rhythm is known; later places (and *Continue* or *Record again*) record from the first breath. The app sends `0x10 n` when the breathing circle starts and the device's lungs light up in the same rhythm and curve ([contract 1, breathing sync](../docs/ARCHITECTURE.md)). The circle is drawn every frame from that curve, never with CSS easing, and only the recording itself is uploaded.
4. Each recording is analysed in the background while the next place is recorded: on the phone, or uploaded as a WAV when an AI server is set. A short *Done* (and a buzz) marks the end of each place.
5. **Results:** one sentence at the top with the date, a coloured body map, and one row per place with its waveform, *Listen* (tap again to stop; one at a time; the waveform shows how far it has played) and *Record again*. Quality below 0.4, a rejected recording, or no sound from the device asks for a re-record. If the analysis failed (on the phone, or the AI server couldn't be reached: timeout, 5xx), the row offers *Try again*, which analyses the same recording again.

**Share with a doctor** sends a short summary and the recordings (WAV) through the phone's share sheet (email, WhatsApp…), with `respirAI <date> details.json` for the team: per place the answer, how the sound was when the recording started (`contact`), and with the camera the breaths it saw (`breath`) and how placing went (`camera`: seconds, whether the camera started it, cm from the place then, the sides' edge), plus how the calibration went (`checkJson()` in app.js; `.txt` where the browser won't share a `.json`; the same numbers as a table in the console after a check with the camera); on a computer without sharing it opens print / save as PDF. **Earlier checks** on this phone (date and overall answer only, never audio) are listed under the results.

During placing and recording the signal line also warns about the sound, by the same checks as the AI's: rubbing, knocks or clipping ("Too loud. Hold the chest piece still"), or hardly any sound ("Very quiet. Press the chest piece flat on bare skin"). Every recording is sent with how it sounded when it started (`contact`: good, weak or none). If the Bluetooth connection drops, the app reconnects by itself for about 10 s before asking the user.

The check can be paused and continued without losing anything: *Stop*, the phone's back button, leaving the app, or the device disconnecting all keep the finished places, and *Continue* records only what is left. The page asks before closing if there are results. "Start a new check" needs two separate taps.

**Settings** (the sliders icon, top right; remembered on the phone): **language**, **text size** and **appearance** (automatic / light / dark) for the user; for the team: an AI server's address (empty: the AI runs on the phone; not shown in the Android app), the seconds per place, and **demo mode**. Demo mode answers for the chosen case's example recording instead of the audio: on the phone from `model/demo_clips/` (a fixed example answer until there is a model), or `demo=true` to an AI server.

## Microphone test

For the team, while building and wiring the device: *Settings → Microphone test*, or open `mic-test.html` directly (in Chrome, on GitHub Pages, or in the Android app). It connects like the app, asks the device to stream, and shows:

- the **level** in dBFS (now, peak of the last 2 s, background noise, clipped samples) and the **waveform** of the last 3 s, with auto zoom or at real scale;
- **checks** with plain advice: packets per second, packet size (a small MTU), lost packets, a silent microphone (with the pins to check), clipping or a level that is too quiet (`MIC_GAIN`), a background too loud to be sound (SCK and WS swapped), the battery;
- a **10 s test clip** to listen to, or to save as a WAV (8 kHz, 16-bit, the AI's format; the share sheet in the Android app) for comparing our microphone with the dataset (task D9).

Nothing is analysed or uploaded. English only: it is a bench tool, not part of a check. `?fakebt` and its options work here too. To test the mic before the app or Bluetooth are involved, use the serial test sketch on the `firmware` branch (`firmware/mic_test/`).

## Testing without the hardware

Three fakes, from quickest to most realistic:

| Fake | How | What it tests |
|---|---|---|
| Practice run | the *No device? Try a practice run* button | the screens, recording, upload and results, through the real Bluetooth code with a fake device. |
| Fake Web Bluetooth | open the page with **`?fakebt`**, then *Connect the device* | the real Bluetooth code (`BleDevice`): UUIDs, subscribing, commands, packet sizes, disconnects. **`&wav=crackles.wav`** or **`&wav=wheeze.wav`** streams a real lung recording (from [`dev/recordings/`](dev/recordings/CREDITS.md)) instead of generated breathing. Other options: `&mtu=25` (small packets), `&drop=0.02` (lost packets), `&disconnectAfter=30`, `&battery=64`. In the browser console: `fakeBt.disconnect()`. |
| Fake device over real Bluetooth | on a Windows laptop with Bluetooth: `python dev/fake_device.py --file dev/recordings/crackles.wav` (or no `--file` for generated breathing). Install its packages first; the list is at the top of the file. | everything, over the air: the phone's Chrome connects to the laptop as if it were the device. Windows advertises under the computer's name, so pick that name in the device list. The laptop can't connect to itself, so use the phone. |

## Run it

**Nothing to run:** open the GitHub Pages site in Chrome on the phone, or install the Android app ([`phone/README.md`](../phone/README.md)).

**Development, on one computer, one command, plain Python (works where FastAPI is blocked):**
```bash
python app/dev/dev_server.py      # then open http://localhost:8000/?fakebt&wav=crackles.wav
```
It serves the app, which analyses on the phone (here: in the browser). It also answers the AI's API: put its address in Settings → *AI server address* to use that instead. If the AI code (`ai/`) is in the same checkout it runs it (the real model, or the AI's dummy mode); otherwise it gives clearly fake answers ("dev-fake"), so every result says *Clear*. `localhost` counts as secure, so Web Bluetooth works with no extra setup.

**With the real AI server:** `cd ai && uvicorn server:app --host 0.0.0.0 --port 8000`. Once `ai/` and `app/` are in the same checkout it serves the app too.

Either server also answers the API. The app uses it only when its address is in Settings → *AI server address* (for example `http://10.39.40.62:8000` below); empty, the AI runs on the phone.

### On a phone

Two safe ways, both without internet and without putting anything online. Never use a public tunnel (ngrok, Cloudflare and the like): it puts the laptop's server on the internet for anyone with the address.

**A. Your own hotspot (easiest).** Only the phone and the laptop are on the network.
1. Turn on the **phone's hotspot** (with a password) and connect the laptop to it. Not the hackathon or café Wi-Fi: there, everyone on the network could reach the server.
2. On the laptop: `python app/dev/dev_server.py --host 0.0.0.0` (or `uvicorn server:app --host 0.0.0.0 --port 8000` in `ai/`). Find the laptop's address on the hotspot: `ipconfig` → *Wireless LAN adapter Wi-Fi* → *IPv4 Address*, e.g. `10.39.40.62`.
3. On the phone, once: open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`, type `http://10.39.40.62:8000` (your address), set it to **Enabled**, tap **Relaunch**. This lets that one address use Bluetooth; nothing else changes. (The practice run works without it.)
4. Open `http://10.39.40.62:8000` on the phone. Check the AI with the settings icon → **Test the AI server**, and press **Connect the device** once, so Chrome asks for the *Nearby devices* permission now and not during the demo.
5. Afterwards, stop the server (Ctrl+C). Without `--host 0.0.0.0` it only listens to the laptop itself.

**B. USB cable (safest: nothing on any network).** The phone reaches the laptop through the cable, and the server never leaves the laptop.
1. On the phone, once: *Settings → About phone → Software information*, tap *Build number* 7 times; then *Settings → Developer options → USB debugging* on.
2. On the laptop: `python app/dev/dev_server.py` (no `--host`: it stays on the laptop). In Chrome open `chrome://inspect/#devices`, connect the phone by USB and accept the prompt on the phone.
3. Click **Port forwarding…**, add port `8000` → `localhost:8000`, tick *Enable port forwarding*, **Done**.
4. On the phone open `http://localhost:8000`. `localhost` counts as secure, so Bluetooth works with no Chrome flag, and the app can be added to the home screen.
5. Afterwards, turn *USB debugging* off again. Windows may need Samsung's USB driver to see the phone (a work laptop may not allow installing it); if the phone never appears in `chrome://inspect`, use A.

Both servers only ever serve files from `app/` (the dev server's file paths are checked, FastAPI does it itself).

## Automated tests

```bash
python app/tests/run.py                               # 141 checks, each suite against a fresh stand-in AI server
python app/tests/run.py --real http://localhost:8000  # a whole check against a running real AI server (15 checks)
```
Plain Python and the installed Chrome (set `CHROME` if it isn't found); nothing to install. The suites in [`tests/`](tests/) drive the real app in headless Chrome, fast-forwarding time, so a 7-place check takes seconds:
`flow` (the whole check, results, Listen, share, restart, back button, settings), `bluetooth` (small packets, lost packets, reconnect, device switched off), `no-audio`, `mic-test` (the microphone test page: its checks, a mic fault, small MTU, lost packets, a clip, disconnects), `languages` (every language complete, a check in Romanian, dark mode), `on-phone` (the AI's sound processing behaves as designed; a whole check with no server), `native` (the Android app's Bluetooth under `device.js`, with a stand-in plugin), `ar` (the camera guidance with a drawn person: the geometry, where to sit, calibration, the places and the sides, the sound check, the breathing, the details shared, profiles) and `real-server` (contract 2, checked on every answer of a real server, with or without a model).

On GitHub ([`web-app.yml`](../.github/workflows/web-app.yml)) one more suite runs, `ai`: [`make_golden.py`](tests/make_golden.py) runs the Python AI on a set of recordings with a stand-in model, and the JavaScript must give the same numbers at every stage (resampled and filtered audio, spectrograms, quality, model output, the final answer). It needs NumPy, SciPy and ONNX, so it is skipped on a laptop. The Android app is also started in an emulator on every build and checked from inside ([`phone/emulator_check.py`](../phone/emulator_check.py)).
