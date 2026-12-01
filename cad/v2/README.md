# cad/v2 — inhalAI enclosure

A soap-shaped body, 117 × 63 × 33 mm, held from above in the right hand. The thumb rests on the near side, the fingers lie in three grooves on the far side, and the index finger sits on the SpO2 pad. The stethoscope head is at the index-finger end and the ports are at the little-finger end. Colours: ivory shell, black base and panels, and the logo inlaid in black (lungs on top, "inhalAI" on the thumb side).

![enclosure](out/enclosure.png)

| File | What it is |
|---|---|
| `soap.py` | the outer shape (concept S3, final) |
| `capsule.py` | the microphone holder on the stem: two halves, filament pins, foam gasket |
| `enclosure.py` | every printed part in place; `python enclosure.py` writes the STL files and `out/enclosure.png` |
| `fit_tests.py` | small test pieces cut from the real parts, to check every holder before printing the box |
| `check_enclosure.py` | collisions, sound clearances, held boards and panels, assembly order. Print only if it ends with every check passed |
| `logo.py`, `design.py` | logo geometry, colour and logo studies |
| `concepts.py`, `render_concepts.py`, `arch.py` | earlier concepts, the renderer, the part-split sketch |

```
../.venv/Scripts/python enclosure.py
../.venv/Scripts/python check_enclosure.py
```

The first run builds offset surfaces into `out/cache/`, which takes a few minutes. Later runs take about 30 s.

## Parts

| Part | Colour | File |
|---|---|---|
| tub (the shell you hold) | ivory | `out/A1-tub-ivory.stl` |
| black band round the bottom of the tub | black | `out/A2-tub-band-black.stl` |
| logo inlay | black | `out/A3-tub-logo-black.stl` |
| base (the plate against the chest; every holder grows from it) | black | `out/B1-base.stl` |
| key (closes the slot the chest piece slides in through) | black | `out/B2-key.stl` |
| port panel (USB-C, ECG jack, switch) | black | `out/B3-port-panel.stl` |
| sensor pad (SpO2, under the index finger) | black | `out/B4-sensor-pad.stl` |
| nose (covers the microphone from the chest side, glued) | black | `out/B5-nose.stl` |
| capsule halves, pin test | any | `out/capsule-top.stl`, `out/capsule-bottom.stl`, `out/pin-test.stl`, or all three on one plate: `out/capsule-plate.3mf` |

Every STL is already in its print orientation.

## Fit tests: print these first

`python fit_tests.py` cuts small pieces out of the real parts, so a component that fits a test piece fits the enclosure. Everything is on one plate, `out/tests/fit-tests-plate.3mf`: 20 objects, about 22 cm³ of PLA (roughly 20 g). Print it in black with the plate B settings below. Turn supports on only for the object `T1-port-panel` (tree, build plate only).

| Piece | What goes in | Check |
|---|---|---|
| `out/tests/T1-port-panel.stl` (the real port panel) and `T1-port-end-base.stl` (the base's ridge, XIAO post and AD8232 posts, on thin strips) | XIAO with the Dupont plugs, AD8232, switch | The panel's groove sits on the ridge. The XIAO's end goes in the recess, its other end in the slotted post, and a USB-C cable plugs in all the way. The ECG jack goes through its hole and an ECG cable plugs in all the way. The AD8232 holes go over the pegs. The switch knob slides its full travel. |
| `T2-sensor-pad.stl` (the real sensor pad) | MAX30102 | The board slides down the rails to the stop, and the optical part is centred in the window. |
| `T3-screw-column.stl` and `T3-screw-seat.stl` | one M3×14 | The head sits flush in the seat, and the screw cuts its thread into the column without splitting it. |
| `capsule-grip-1/2/3-top/bottom.stl`: the capsule up to the stem's tip, with barb clearance 0.10, 0.20 and 0.30 mm (1, 2, 3 teeth) | the stem, two pieces of filament as pins | Close each pair round the barbs. The right one closes with no gap, does not turn on the stem, and does not slide toward the tip. Set `FIT` in `capsule.py` to its value. |
| `capsule-mic-1/2/3-top/bottom.stl`: the capsule's board seat, with clearance 0.15, 0.25 and 0.35 mm round the board (1, 2, 3 teeth) | the mic board, wires soldered | Close each pair round the board, held by hand. The right one takes the board without forcing, with the soldered pins in the pocket, and does not let it rattle. Set `MIC_CLEAR` to its value. |
| `pin-test.stl` | a piece of 1.75 mm filament | Find the hole that grips the filament firmly without splitting (1 to 6 notches = +0.00 to +0.25 mm), and set `PIN_FIT`. |
| `T4-head-base.stl` and `T4-key.stl` (the real key) | the bare chest piece, with felt | The waist slides along the slot into the round hole, the key slides in behind it, and the small head rests on the felt ring. The plate-thick bar under the stem only holds this piece together; the enclosure does not have it. |

The port panel, sensor pad and key are final parts, so keep them if they fit. Report what is tight or loose, measured if you can; the fix is a value at the top of `enclosure.py`.

## Printing (Bambu Lab P2S + AMS, PLA)

**Plate A, the tub.**
1. Drag `A1`, `A2` and `A3` into Bambu Studio together. When it asks, choose **load as a single object with multiple parts**. This keeps the three pieces aligned and fused.
2. In the object list, set A1 to ivory, and A2 and A3 to black.
3. Supports: **tree, on build plate only**. They sit inside the tub, under the ceiling, the screw columns and the ribs, and come out through the open bottom.
4. Use a prime tower. The word on the side needs a colour change on every layer for about 7 mm of height, and the lungs need a few more at the top. This adds time and purge filament; Bambu Studio shows how much.

**Plate B, all black.** Load `B1` to `B5`.
- Turn supports on only for the **port panel** and the **nose**: right-click the part, then *Add settings → Support*, and choose tree, build plate only.
  - The port panel needs them under the bit of roof at its top and under the switch frame.
  - The nose prints on its flange, so its supports stand inside the trough.
- The base, key and sensor pad print without support. Both panels stand on their flat bottom; the port panel's groove prints as a 1.2 mm bridge.

Settings for both plates: 0.16 or 0.20 mm layers, 3 walls, 15–20 % infill.

Print plate B first and fit the electronics into it. That way a problem shows up before the long, multicolour tub.

## Assembly

The order matters: `check_enclosure.py` tests exactly this sequence.

1. **Soldering, on the bench.**
   - Mic: silicone wires on its pins.
   - MAX30102: 4–5 wires (VIN, GND, SCL, SDA, INT).
   - AD8232: 5 wires (3.3V, GND, OUTPUT, LO+, LO−), soldered into the header holes on the edge away from the jack. Dupont plugs do not fit on this board: pins pointing up hit the tub's ceiling, and pins pointing down leave no room for the wires.
   - The 3V3 and GND Y splices, with heat-shrink.
   - The switch, in the battery's + wire.
2. **Felt.** Stick 1 mm felt to the chest face round the hole (under the big head), inside the ring round the waist, and on top of the ring (under the small head). 1 mm double-sided foam tape works instead: stick it down by one side and leave the liner on the other, so it does not stick to the stethoscope or the battery. `out/tape-pads.png` (from `tape_pads.py`) shows every pad on the parts and how to cut them all from about 20 cm of 19 mm tape.
3. **Chest piece.** Slide it, bare, from the head end along the slot in the base, stem first, then slide the key in behind it. The capsule cannot go on first, because only the stem passes the narrow neck of the opening.
4. **Capsule.** The two halves are held together by two 6 mm pieces of 1.75 mm filament, pressed into the round holes in both halves like dowels. The tab with the slot at the back is not a clip: a thin cable tie goes through it round the mic wires, so a tug on the wires never reaches the solder joints.
   - Cut the foam ring, Ø5.7 outside and Ø3.2 inside, and stick it on the stem's tip.
   - Lower the top half onto the stem from above.
   - From the chest side, through the nose opening, bring up the bottom half with the mic in it. The board's soldered pins face the stem, and the wires go out the back.
   - Push in the two filament pins, then tie the wires to the tab.
5. **Nose.** Glue it into its rebate on the chest side (CA gel, on the flange only).
6. **Port module, on the bench.**
   - XIAO: its end goes into the recess, with the USB-C through the opening.
   - Switch: tilt it over the low back wall into its pocket, so the knob goes into the slot.
   - AD8232: its jack goes through the hole.
   - Plug the Dupont jumpers onto the XIAO, then lower the panel so its groove goes over the ridge on the base. The XIAO's inner end drops into the slotted post, and the AD8232 sits on the two pegs.
   - Run the AD8232 wires over the board to its finger-side edge and down beside it.
7. **Sensor pad.** Slide the MAX30102 (parts facing out, pins at the bottom) down the rails behind the window. Put a little CA gel on the base where the pad stands, then lower the pad against the lip on the base.
8. **Battery.** Put a 1 mm felt pad on top, then lower it onto its four corner posts. Tie the wires to the two cable-tie bridges, and tuck the Y splices beside the AD8232 on the finger side.
9. **Antenna.** Stick it to the inside of the thumb-side wall near the port end, away from the battery and the metal head.
10. **Tub.** Lower it straight down, then drive 4 × M3×14 from the chest side into the columns (2.5 mm hex key).

## Measurements the fit depends on

"Play" is how far the part moves, each way, before it touches plastic. A real part bigger than the model by more than twice the play does not fit, so measure the tight ones first.

| Part | In the model (mm) | Play each way | Tight? |
|---|---|---|---|
| Switch body | 8.6 × 4.4 × 4.6; knob 2.0 wide, 3.7 out of the body, 3.5 travel | 0.15 | **yes** |
| MAX30102 | board 18.5 × 14.05, PCB 1.6, parts 1.3 high; optical part 5.7 × 3.3, 5.55 from the left edge and 4.85 from the pin edge | 0.10 (along 18.5), 0.15 otherwise | **yes** |
| XIAO ESP32-S3 | board 21.3 × 18.1, **1.9 thick** in its slot; USB-C 9.0 × 3.3, 1.7 past the board edge; shield 2.4 high | 0.25 (0.4 towards the end) | yes |
| AD8232 | board 35.6 × 28.1, 2.7 high at the holes; holes Ø2.9, 3.3 from the short edge and 2.5 from the long edge; jack Ø5.0, 5.1 out of the edge, centre 11.0 from the corner and 4.15 above the board's underside; 6.8 high at the jack | 0.20 | yes |
| Battery | 60.5 × 50.0 × 7.8, plus 1.0 felt on top | 0.30 | yes |
| Stethoscope head | big Ø46.7 × 5.4, waist Ø21.3 × 8.2, small Ø29.8 × 6.1; stem Ø6.7, its edge 7.4 above the diaphragm, tip 34.8 from the waist | felt-lined | |
| Mic board | Ø14.1 × 1.0 (groove Ø14.6, for a slightly oval board); pin rows 7.65 apart; soldered pin ends up to Ø1.8 × 1.4 on the stem side | 0.25 round the edge | |
| Stem barbs (the only part of the stem the capsule grips) | 3 barbs, crest Ø6.4, root Ø5.5, pitch 2.75; first barb to tip 8.9 | 0.20 | |
| Screw heads | max Ø5.5 × 3.0 (seat Ø6.4 × 3.2) | | |
| Felt (or foam tape, liner left on) / gasket foam | 1.0 / 0.8 thick; foam ring Ø5.7 × Ø3.2 | | |
| Cable ties | max 2.5 wide × 1.0 thick (tunnel 3.0 × 1.8) | | |
| Cable plugs | USB-C body up to 13 × 7.4; ECG plug body up to Ø7.5 | | |

Change a value at the top of `enclosure.py` (or `capsule.py`), rerun both scripts, and print only when every check passes. `PIN_FIT` in `capsule.py` still comes from the pin-test print.
