<div align="center">

# inhal**AI**

### The stethoscope anyone can use.

A low-cost digital stethoscope. The phone's camera shows you where to put it,<br>
the app paces your breathing, and an AI model screens your lung sounds.

[![License: MIT](https://img.shields.io/badge/license-MIT-0F6E86?style=flat-square)](LICENSE)
![Status: working prototype](https://img.shields.io/badge/status-working%20prototype%20(TRL%204)-2E8B57?style=flat-square)
![Device: ESP32-S3](https://img.shields.io/badge/device-ESP32--S3-0F6E86?style=flat-square)
![Languages: 5](https://img.shields.io/badge/languages-RO%20%C2%B7%20EN%20%C2%B7%20ES%20%C2%B7%20FR%20%C2%B7%20DE-0F6E86?style=flat-square)
![UniHack 2026: 3 first places](https://img.shields.io/badge/UniHack%202026-3%20first%20places-D4A017?style=flat-square)

[**Try the app**](https://denis-furtuna.github.io/respirAI/) · [**Join the waitlist**](https://denis-furtuna.github.io/respirAI/waitlist.html) · [Architecture](docs/ARCHITECTURE.md) · [Project plan](docs/PLAN.md) · [Demo guide](docs/DEMO.md)

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assembly-dark.gif">
  <img src="docs/assembly-light.gif" alt="The device assembling itself: two 3D-printed halves close around a stethoscope chest piece, a microphone, a XIAO ESP32-S3 board and a battery, and three screws hold them together" width="640">
</picture>

<sub>The first enclosure: two printed halves, a pharmacy stethoscope's chest piece, a microphone, one small board, a battery, three screws.</sub>

</div>

<br>

> [!IMPORTANT]
> inhalAI is a student project and **not a medical device**. It does not diagnose and must not be used to make health decisions. If you are unwell, see a doctor. In an emergency, call 112.

> [!NOTE]
> The project started as **respirAI**, the name it won under at UniHack 2026. The product is now called **inhalAI**; the repository, the app's address and parts of the code still use the old name.

## Contents

- [Awards](#awards)
- [Why](#why)
- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Try it](#try-it)
- [Hardware](#hardware)
- [The AI, with its real numbers](#the-ai-with-its-real-numbers)
- [Project status](#project-status)
- [Repository](#repository)
- [Roadmap](#roadmap)
- [Team](#team)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Awards

At [UniHack 2026](https://unihack.eu/), the eighth edition of the hackathon organised by Liga AC in Timișoara (13–15 November 2026, 332 participants, over 100 teams), the device was assembled in 48 hours and the project won three first places:

- 🥇 **Medical Renaissance** track, in The Bloom quartier
- 🥇 **Entrepreneurship Track** by Vest Ventures, with a 500 € prize, for the project's business potential
- 🥇 **Best Use of ElevenLabs**, from Major League Hacking, for the voice guide

## Why

The stethoscope has barely changed since Laennec invented it in 1816, and using it still takes training: you have to know **where** to put it and **what** you are hearing. Digital stethoscopes exist, but they are built for clinicians, or they assume that the person at home already puts the chest piece in the right place.

inhalAI answers one question for someone at home: **do these lungs sound normal, or should you see a doctor?**

It does not name a disease. It listens for two kinds of abnormal lung sound, *crackles* and *wheezes*, and tells you when a recording is worth showing to a doctor.

## What it does

| | |
|---|---|
| **Shows where to listen, with the camera** | You see yourself on screen like in a mirror. The app finds your body and hands (MediaPipe, on your own phone or laptop), draws each chest position on your body and tells you out loud which way to move the chest piece until it is there. A two-touch calibration on the breastbone fits the map to your body. |
| **Starts recording by itself** | Only when the chest piece is still, on the right spot, and the sound shows good skin contact. If not, it says what to fix. |
| **Paces the breathing** | A circle grows and shrinks to show when to breathe in and out, while the camera notes the breathing phases from your shoulders. |
| **Talks you through it** | Spoken instructions in five languages, and an optional voice guide you can talk to while your hands hold the chest piece. |
| **Screens the sound with AI** | Each recording is analysed on our server: a finding per chest position and one answer for the whole check. |
| **Checks the recording itself** | Silence, clipping, lost packets and handling noise lower a quality score; a poor recording is asked for again instead of being judged. |
| **Shares with a doctor** | The recordings and a short summary, through the phone's share sheet. |

The camera picture is analysed on the user's own phone or laptop; it is never saved or sent anywhere.

## How it works

```mermaid
flowchart LR
    subgraph Device["Device, in the hand"]
        CP["Chest piece"] --> MIC["INMP441 microphone"]
        MIC -->|"I²S, 16 kHz"| MCU["XIAO ESP32-S3<br/>filter, downsample to 8 kHz"]
    end
    MCU -->|"Bluetooth Low Energy<br/>100 packets/s"| REC
    subgraph App["App: phone or laptop, in the browser, or Android"]
        CAM["Camera<br/>MediaPipe, on the device"] --> GUIDE["Guidance<br/>where, which way, how far"]
        GUIDE --> REC["Recording<br/>contact check, breathing phases"]
        RES["Result per position<br/>export for a doctor"]
    end
    subgraph Server["AI server"]
        NN["PANNs CNN14<br/>per position"] --> RF["Random Forest<br/>whole check"]
    end
    REC -->|"WAV + position"| NN
    RF --> RES
```

1. **The device** captures sound at 16 kHz from a MEMS microphone sealed against the chest piece's stem, removes DC, low-passes it and sends 8 kHz, 16-bit audio in 10 ms packets over Bluetooth Low Energy.
2. **The app** connects from Chrome on a phone or a laptop (Web Bluetooth), or from the Android app. It reassembles the packets by sequence number, fills any gap with silence, and guides the person through the chest positions.
3. **The AI server** classifies each recording as *normal*, *crackles*, *wheezes* or *both*, and gives one verdict for the whole check. For now we run the server on a laptop; it will be hosted in the cloud.

The parts meet at three fixed interfaces, so each could be built without waiting for the others:

| Interface | Contract |
|---|---|
| Firmware → App | BLE service `7b8c9d00-0001-…`; audio packets of a 2-byte sequence number + 80 samples of 8 kHz 16-bit mono PCM |
| App → AI | `POST /analyze` with one recording and a chest position code; `finding`, `confidence`, `quality` out |
| Electronics → CAD | measured part sizes in [`cad/components.csv`](cad/components.csv); the enclosure model reads its numbers from there |

Full specification: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Try it

**Without the device.** Open **<https://denis-furtuna.github.io/respirAI/>** and press *No device? Try a practice run*. The whole flow runs against a simulated device, through the real Bluetooth code.

**With the device.** Open the same page in Chrome on an Android phone or on a computer with Bluetooth, switch the device on and press *Connect the device*. iPhone is not supported yet: Safari has no Web Bluetooth.

**As an Android app.** The same web app, packaged with Capacitor and built on GitHub Actions. See [`phone/README.md`](phone/README.md).

**With the AI server.** See [`ai/README.md`](ai/README.md#run-the-server): one laptop, one phone, one command.

## Hardware

Everything is off the shelf; there is no custom board. Prices are what we paid, VAT included, buying one of each.

| Part | Role | Cost (lei) |
|---|---|---:|
| Seeed XIAO ESP32-S3 | microcontroller, Bluetooth, battery charging over USB-C | 48 |
| INMP441 | I²S MEMS microphone | 16 |
| LiPo 3.7 V, 2500 mAh | power | 39 |
| Switch, JST connector and cable, pin headers | power and wiring | 10 |
| Microlife ST-71 stethoscope (chest piece used) | acoustic front end | 25 |
| 3D print, 88 g of PLA | enclosure | 9 |
| **Total, base device** | | **≈ 150** |
| AD8232 ECG kit with electrodes, 3.5 mm jack | single-lead ECG | 49 |
| MAX30102 | pulse and SpO2, under the index finger | 12 |
| **Total, with ECG and SpO2** | | **≈ 210** |

- **Enclosure:** the first one is in [`cad/`](cad/), modelled as code ([`cad/case.py`](cad/case.py)) with automatic checks for collisions, assembly and printability. The second one, with room for the ECG and SpO2 sensors, is printed and in testing.
- **Firmware:** `respirai-fw 0.5`. Measured: 0 packets lost out of 57,000 on USB and 25,000 on battery.
- **Battery:** not measured yet.
- **Live listening (planned):** headphone speakers fitted into a stethoscope's ear tips, the cable run through its tube and plugged into the phone over USB-C, so a doctor hears the device in real time, like through a normal stethoscope.

## The AI, with its real numbers

Trained on the **ICBHI 2017 Respiratory Sound Database** (920 recordings, 126 participants, 6,898 labelled breathing cycles).

- **Sound labels, not disease labels.** About 86 % of ICBHI's patients have COPD, so a model trained on diagnoses scores well by always guessing one class.
- **Split by patient, never at random.** A random split puts the same patient in training and test, and inflates the score.
- **The model:** PANNs CNN14, pre-trained on millions of everyday sounds and fine-tuned on ICBHI, gives a finding per chest position; a Random Forest gives the verdict for the whole check.

What we measured (November 2026):

| Test | Result |
|---|---|
| PANNs, one healthy person recorded with our device | both checks: normal |
| PANNs, a real wheeze recording | found |
| PANNs, a real pneumonia crackle recording | **not found** |
| First model (ResNet18), new ICBHI patients | ICBHI score 49.7 %, AUC 0.67 |
| ResNet18, a stethoscope left out of training | AUC 0.53 to 0.87, depending on the stethoscope |

**What this means.** This is a first screening pass, far from clinical accuracy. Models trained on ICBHI do not carry well to a stethoscope they have not heard, and ours is one of those; the alarm threshold (0.87) was chosen on one healthy person. Closing that gap needs recordings from our own device, from healthy people and patients, labelled by a doctor. Details and raw numbers: [`ai/README.md`](ai/README.md), [`ai/results/`](ai/results/).

The public web app still carries the earlier on-phone model (ResNet18 in ONNX Runtime Web) for the practice run; the product analyses on the server.

## Project status

| Part | State |
|---|---|
| Device | assembled in its printed enclosure; streams over Bluetooth on battery |
| Second enclosure | printed, in testing; room for ECG and SpO2 |
| Firmware | working: capture, filtering, BLE stream, status |
| Web app | working: camera guidance, auto-start recording, breathing phases, five languages, profiles, results, sharing; published on GitHub Pages |
| Android app | builds on GitHub Actions from the same web app |
| AI | PANNs on the server, run from a laptop for now; honest numbers above |
| Voice | recorded spoken instructions and an optional voice guide (ElevenLabs) |
| Tests | browser test suites for the app (including the camera guidance, with a simulated person) run on every push |
| ECG and SpO2 | sensors fitted in the second enclosure; firmware and app next |
| Carrier PCB | designed early in [`pcb/`](pcb/), then dropped: the device stays hand-wired |

The camera guidance is developed on the `phone-app` branch, which the website is built from.

## Repository

```
firmware/   ESP32-S3: I²S capture, filtering, Bluetooth service
app/        web app: Web Bluetooth, guided recording, results
phone/      the web app packaged as an Android app (Capacitor)
ai/         preprocessing, training, evaluation, the AI server
cad/        the enclosure as code: model, checks, renders, STL files
pcb/        an early carrier board, no longer used
docs/       plan, architecture, enclosure design, add-ons, demo guide
```

Each folder has its own README with the details.

## Roadmap

- [ ] Host the AI server in the cloud
- [ ] ECG and SpO2 in the firmware and the app
- [ ] Ten devices in the second enclosure for a pilot
- [ ] Test the camera guidance on at least 20 people
- [ ] Record healthy people and patients with our own device, labelled by a doctor, and retrain on those recordings
- [ ] A practice mode for medical students learning auscultation
- [ ] Measure battery life
- [ ] iPhone app, through the same Capacitor project

## Team

**sanki**, four third-year students in Automatic Control and Computer Science:

| Name | University | Role |
|---|---|---|
| Denis-Andrei Furtună | Politehnica University of Timișoara | coordination; the app, the firmware, the enclosure; assembly |
| George Andrei Haragos | Politehnica University of Timișoara | assembly; integration; the voice guide |
| David Indru | Politehnica University of Timișoara | the pitch; CAD; documentation |
| Marian Diaconescu | Technical University of Cluj-Napoca | the AI: the PANNs model and the analysis server |

## Acknowledgements

- [ICBHI 2017 Respiratory Sound Database](https://bhichallenge.med.auth.gr/ICBHI_2017_Challenge), the data the model learned from
- [PANNs](https://github.com/qiuqiangkong/audioset_tagging_cnn), the pre-trained audio networks
- [MediaPipe](https://developers.google.com/mediapipe), which finds the body and hands for the camera guidance
- [ElevenLabs](https://elevenlabs.io/), for the recorded voice and the voice guide
- [Capacitor](https://capacitorjs.com/), for the Android app
- [Seeed Studio](https://www.seeedstudio.com/) XIAO ESP32-S3 and [NimBLE-Arduino](https://github.com/h2zero/NimBLE-Arduino)
- [UniHack](https://unihack.eu/) and Liga AC, Vest Ventures and Major League Hacking

## License

[MIT](LICENSE)
