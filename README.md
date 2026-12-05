<a id="readme-top"></a>

<div align="center">

# inhal**AI**

**The stethoscope anyone can use.**

A low-cost digital stethoscope. The phone's camera shows you where to put it,<br>
and an AI model tells you whether your lungs sound normal or you should see a doctor.

[![License: MIT](https://img.shields.io/badge/license-MIT-0F6E86?style=flat-square)](LICENSE)
![Working prototype](https://img.shields.io/badge/status-working%20prototype-2E8B57?style=flat-square)
![UniHack 2026: 3 first places](https://img.shields.io/badge/UniHack%202026-3%20first%20places-D4A017?style=flat-square)
![Languages](https://img.shields.io/badge/languages-RO%20%C2%B7%20EN%20%C2%B7%20ES%20%C2%B7%20FR%20%C2%B7%20DE-0F6E86?style=flat-square)

[**Try the app »**](https://denis-furtuna.github.io/respirAI/)

[Join the waitlist](https://denis-furtuna.github.io/respirAI/waitlist.html) · [Report a bug](https://github.com/denis-furtuna/respirAI/issues) · [Architecture](docs/ARCHITECTURE.md)

<br>

<img src="docs/images/enclosure-v2.png" alt="The inhalAI device, second enclosure: a cream and black hand-held body with the inhalAI logo, seen from the thumb side, from the finger side with the SpO2 pad, and opened" width="860">

</div>

> [!IMPORTANT]
> inhalAI is a student project and **not a medical device**. It does not diagnose and must not be used to make health decisions. If you are unwell, see a doctor. In an emergency, call 112.

<details>
<summary>Table of contents</summary>

1. [About the project](#about-the-project)
2. [How it works](#how-it-works)
3. [Getting started](#getting-started)
4. [Hardware](#hardware)
5. [The AI, with its real numbers](#the-ai-with-its-real-numbers)
6. [Roadmap](#roadmap)
7. [Contributing](#contributing)
8. [Team](#team)
9. [License](#license)
10. [Acknowledgements](#acknowledgements)

</details>

## About the project

The stethoscope has barely changed since 1816, and using it still takes training: you have to know **where** to put it and **what** you are hearing. Home digital stethoscopes exist, but they assume you already put the chest piece in the right place.

inhalAI answers one question for someone at home: **do these lungs sound normal, or should you see a doctor?** It does not name a disease; it listens for *crackles* and *wheezes*.

- **The camera shows where to listen.** You see yourself like in a mirror; the app finds your body and hands, draws each chest position on you and tells you out loud which way to move the chest piece. The picture is analysed on your own phone or laptop and never leaves it.
- **Recording starts by itself**, only when the chest piece is still, on the right spot, with good skin contact.
- **The breathing is paced and tracked**: a circle shows when to breathe in and out, and the camera notes the breathing phases from your shoulders.
- **AI screens every recording** on our server: a finding per chest position and one answer for the whole check.
- **A voice talks you through it**, in five languages, so your hands stay on the chest piece.
- **The recordings can go to a doctor**, with a short summary.

<div align="center">
<img src="docs/images/app-notch.png" alt="Calibration on the breastbone" width="200">
<img src="docs/images/app-place.png" alt="Holding the chest piece on a chest position" width="200">
<img src="docs/images/app-breathing.png" alt="Paced breathing while recording" width="200">
<img src="docs/images/app-results.png" alt="Results per chest position" width="200">
<br>
<sub>Calibration, holding a position, paced breathing, results. Captured with the simulated person from the tests; the real app shows the camera picture.</sub>
</div>

### Awards

At [UniHack 2026](https://unihack.eu/) (Timișoara, 13–15 November 2026, organised by Liga AC), where the device was assembled in 48 hours, the project, then called respirAI, won three first places:

- 🥇 **Medical Renaissance** track
- 🥇 **Entrepreneurship Track** by Vest Ventures, a 500 € prize for the project's business potential
- 🥇 **Best Use of ElevenLabs**, from Major League Hacking

> [!NOTE]
> The project is now called **inhalAI**. The repository, the app's address and parts of the code still use the old name, respirAI.

### Built with

ESP32-S3 (Arduino, NimBLE) · Web Bluetooth · MediaPipe · PyTorch and PANNs · FastAPI · Capacitor · ElevenLabs · Python for the enclosure, as code

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## How it works

```mermaid
flowchart LR
    subgraph Device["Device, in the hand"]
        CP["Chest piece"] --> MIC["INMP441 microphone"]
        MIC -->|"I²S, 16 kHz"| MCU["XIAO ESP32-S3<br/>filter, 8 kHz"]
    end
    MCU -->|"Bluetooth LE"| REC
    subgraph App["App: phone or laptop, or Android"]
        CAM["Camera, MediaPipe<br/>on the device"] --> GUIDE["Guidance"]
        GUIDE --> REC["Recording<br/>contact, breathing"]
        RES["Results<br/>export for a doctor"]
    end
    subgraph Server["AI server"]
        NN["PANNs CNN14<br/>per position"] --> RF["Random Forest<br/>whole check"]
    end
    REC -->|"WAV + position"| NN
    RF --> RES
```

The device streams 8 kHz audio over Bluetooth Low Energy to the app, which runs in Chrome on a phone or laptop, or as an Android app. The app sends each recording to the AI server; for now we run the server on a laptop, and it will be hosted in the cloud. Interfaces and packet formats: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Getting started

**Try it without the device.** Open <https://denis-furtuna.github.io/respirAI/> and press *No device? Try a practice run*. The whole flow runs against a simulated device.

**With the device.** Open the same page in Chrome on an Android phone or on a computer with Bluetooth, switch the device on and press *Connect the device*. iPhone is not supported yet: Safari has no Web Bluetooth.

**Build your own:**

| Step | Guide |
|---|---|
| Wire the microphone, battery and switch to the XIAO | [`docs/PLAN.md`](docs/PLAN.md#3-wiring-reference) |
| Flash the firmware | [`firmware/README.md`](firmware/README.md) |
| Print and assemble the enclosure | [`cad/README.md`](cad/README.md) |
| Run the AI server | [`ai/README.md`](ai/README.md#run-the-server) |
| Build the Android app | [`phone/README.md`](phone/README.md) |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Hardware

Off the shelf, with no custom board. Prices are what we paid, VAT included, buying one of each.

| Part | Role | Lei |
|---|---|---:|
| Seeed XIAO ESP32-S3 | microcontroller, Bluetooth, USB-C charging | 48 |
| INMP441 | I²S MEMS microphone | 16 |
| LiPo 3.7 V, 2500 mAh | power | 39 |
| Switch, JST connector and cable, pin headers | power and wiring | 10 |
| Microlife ST-71 stethoscope | the chest piece | 25 |
| 88 g of PLA | the printed enclosure | 9 |
| **Base device** | | **≈ 150** |
| AD8232 ECG kit, 3.5 mm jack | single-lead ECG | 49 |
| MAX30102 | pulse and SpO2, under the index finger | 12 |
| **With ECG and SpO2** | | **≈ 210** |

<div align="center">
<img src="docs/images/enclosure-v2-views.png" alt="The second enclosure: closed from the thumb side and from the fingers, the chest-side face with the stethoscope head, the parts in assembly order, the inside with battery, XIAO, AD8232, switch and MAX30102, and a cross-section" width="860">
<br>
<sub>The second enclosure, with room for the ECG and SpO2 sensors: closed, from the fingers (SpO2 pad under the index finger), the chest side, the parts in assembly order, the inside, and a cross-section.</sub>
</div>

Measured: **0 packets lost out of 57,000** over Bluetooth on USB power, and 0 out of 25,000 on battery.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## The AI, with its real numbers

The model is trained on the public **ICBHI 2017** respiratory sound database (920 recordings, 126 people), on sound labels rather than diagnoses, and split by patient, never at random. **PANNs CNN14**, pre-trained on millions of everyday sounds, gives a finding per chest position; a Random Forest gives the verdict for the whole check.

| Test | Result |
|---|---|
| PANNs, one healthy person recorded with our device | both checks: normal |
| PANNs, a real wheeze recording | found |
| PANNs, a real pneumonia crackle recording | **not found** |
| First model (ResNet18), new ICBHI patients | ICBHI score 49.7 %, AUC 0.67 |
| ResNet18, a stethoscope left out of training | AUC 0.53 to 0.87 |

This is a first screening pass, far from clinical accuracy. Models trained on ICBHI do not carry well to a stethoscope they have not heard, and ours is one of those. The next step is recordings from our own device, from healthy people and patients, labelled by a doctor. Raw numbers: [`ai/results/`](ai/results/).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Roadmap

- [x] Device streaming over Bluetooth, in a printed enclosure
- [x] Web and Android app in five languages
- [x] Camera guidance, automatic recording start, breathing phases
- [x] AI server with PANNs
- [ ] Host the AI server in the cloud
- [ ] ECG and SpO2 in the firmware and the app
- [ ] Ten devices in the second enclosure for a pilot
- [ ] Recordings with a doctor, and a model retrained on our own device
- [ ] A practice mode for medical students learning auscultation
- [ ] Live listening: headphone speakers in a stethoscope's ear tips, plugged into the phone over USB-C

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## Contributing

Found a bug or have an idea? [Open an issue](https://github.com/denis-furtuna/respirAI/issues). Pull requests are welcome: fork the repository, make your change on a branch, and open a pull request against `main`.

## Team

**sanki**, four third-year students in Automatic Control and Computer Science:

| Name | University | Role |
|---|---|---|
| Denis-Andrei Furtună | Politehnica University of Timișoara | coordination; the app, the firmware, the enclosure; assembly |
| George Andrei Haragos | Politehnica University of Timișoara | assembly; integration; the voice guide |
| David Indru | Politehnica University of Timișoara | the pitch; CAD; documentation |
| Marian Diaconescu | Technical University of Cluj-Napoca | the AI: the PANNs model and the analysis server |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

## License

Distributed under the MIT License. See [`LICENSE`](LICENSE).

## Acknowledgements

- [ICBHI 2017 Respiratory Sound Database](https://doi.org/10.1088/1361-6579/ab03ea) (Rocha et al., 2019)
- [PANNs](https://github.com/qiuqiangkong/audioset_tagging_cnn), the pre-trained audio networks
- [MediaPipe](https://developers.google.com/mediapipe)
- [ElevenLabs](https://elevenlabs.io/), for the voice
- [Capacitor](https://capacitorjs.com/)
- [UniHack](https://unihack.eu/), Liga AC, Vest Ventures and Major League Hacking

<p align="right">(<a href="#readme-top">back to top</a>)</p>
