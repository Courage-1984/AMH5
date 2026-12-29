# Bench checks before printing

Work down the gates in order. **No print files are made until gates 1 to 3 pass.**
Dates are `DD/MM/YYYY`.

| Gate | Pass condition | Passed on |
| --- | --- | --- |
| 1. Parts locked | Every part below is bought, measured and entered in `config.py` | |
| 2. Circuits proven | Every chosen path works on the breadboard and records a clean take | |
| 3. Placement proven | Placement A repeats after removing and refitting the sensors three times | |
| 4. Fit coupons | Small prints fit: a phone corner, the Lightning slot, a button scallop, a board standoff | |
| 5. Cradle proven | A cradle take is within 1.5 dB of a Mode 1 take from 80 to 300 Hz, same stimulus, no rattle | |

## Before buying an audio box: does the phone still vibrate?

Needs only the phone, the Lightning-to-3.5 mm adapter and wired headphones.

1. Turn on Music Haptics (Settings, Accessibility) and play a song that supports it.
2. With nothing plugged in, feel the vibration.
3. Plug the headphones in through the adapter and play the same part again.

Still vibrates with the adapter: ____ (yes / no). Date: ____

If it stops, do not buy a box yet: the audio setup relies on this.

## Gate 1: measure the parts

Use callipers, in millimetres. "Assumed" is what `PARTS` in `config.py` uses now.

| Part | Assumed (L × W × H) | Measured | Exact model bought |
| --- | --- | --- | --- |
| ESP32-S3 board | 62.74 × 25.40 | | |
| ADXL345 breakout | 25.0 × 19.0 × 3.1 | | |
| Piezo disc, diameter | 27.0 | | |
| Sound card | not set | | |
| 3.5 mm screw terminal | not set | | |
| Lightning adapter plug | not set | | |
| Keyed connector | not chosen | | |
| Tactile switch, without cap | 12.0 × 12.0 × 7.3 | | |
| SYNC socket | not set | | |

After entering new sizes, run `uv run python scripts/export_site_data.py`.

## Gate 2: prove the circuits

### Path A

1. With USB unplugged, check there is no connection between 3V3 and GND.
2. Plug in USB. Measure 3.2–3.4 V at the sensor's VIN pin **before** connecting the
   SPI wires.
3. Flash the firmware. A serial monitor must not show `no ADXL345 found`.
4. Record 60 s at rest. `measure_timing()` must report 0 gaps. Write down the rate: ____ Hz.
5. The axis pointing up must read about 1 g. Turn the board to check all three.
6. Compare the axis arrows printed on the board with Placement A: X across the phone, Y
   towards the bottom edge, Z away from the glass. If they differ, change
   `sensor_to_phone` in `config.py`. Software cannot notice X and Y being swapped.
7. Tilt test, with the sensor fitted and the phone screen-up: raise the phone's top edge.
   Y must change clearly while X stays almost the same. If X changes instead, the two are
   swapped, so correct `sensor_to_phone`.

### Path B

1. Check that Ring is open and that R1 reads 1 MΩ across the piezo.
2. Tap the disc. The recording must show a sharp onset without clipping.

### Buttons and sync pulse

1. With USB unplugged, each button must join its pin to GND only while pressed.
2. Plug in USB. The green light comes on once the accelerometer answers.
3. Record the sync channel and press SYNC, then MARK. Each press must give one clean
   pulse, about 0.3 V high: 10 ms for SYNC, 2 ms for MARK.
4. Press each button 20 times. The recording and the event stream must both hold 20.
5. Compare: record a take with physical taps **and** a SYNC press at each end. The two
   ways must agree within 1 ms. Until they do, the physical taps stay required.
6. With the phone in the cradle, press both buttons during a stillness recording. Write
   down how long the shaking lasts: ____ ms. If it is over 250 ms, raise
   `press_blank_s` in `config.py`.

### Phone sound

1. Set the phone to full volume. The recording must not clip on a loud song.
2. Pause the song. Listen for hum, with and without the laptop's charger.
3. One box: input 3 on INST, the others on LINE, 48 V off.

### Foam: is it soft enough?

The phone swings on its pads in six ways. All six should lie between 10 and 25 Hz, so the
foam must be neither too firm nor too soft. This is calculated in `amh5.isolation`:

| Foam firmness | Slowest and fastest swing | Verdict |
| --- | --- | --- |
| 20 kPa | 11 and 18 Hz | good |
| 30 kPa | 13 and 22 Hz | good |
| 40 kPa | 16 and 26 Hz | just too firm |
| 100 kPa | 25 and 40 Hz | too firm |
| 300 kPa | 43 and 70 Hz | disturbs the haptic band |

Firm packing foam is often above 100 kPa. Sorbothane is firmer still: a published figure for
its hardest grade is about 830 kPa. Its softest grade was not found, so it is not
recommended here.

1. **Weight test.** Cut a block 50 × 50 mm and 15 mm tall. Rest a 1 kg weight on it (a
   full 1-litre bottle on a flat plate). It should sink between 1.5 and 3.5 mm.
2. **Tap test.** Lay the phone in the pads with the sensor on, and tap its edge lightly
   from the side, the end and above. The ringing must stay between 10 and 25 Hz each time.
3. Repeat the tap test after a week. Foam slackens: replace the pads if it has moved by
   more than 3 Hz.

At 25 Hz the pads raise the level at 80 Hz by about 0.9 dB, inside gate 5's 1.5 dB.

### Path C: which diode?

The bias comes from a 500 kΩ source, so leakage in D1 and D2 can move it. The 1N5819
is a 1 A power diode, rated to leak up to 1 mA at 40 V. It leaks far less at 3.3 V, but
even 1 µA is 0.5 V here.

A normal 10 MΩ multimeter also loads this circuit. It reads about 1.57 V when the true
value is 1.65 V. So compare readings, and do not look for exactly 1.65 V.

Leave GPIO 4 disconnected and let the readings settle.

| Reading at node A | 1N5819 | BAT54S | BAV199 |
| --- | --- | --- | --- |
| Without diodes | | | |
| With diodes, room temperature | | | |
| With diodes, warmed by a hand | | | |

- **Suggested limit:** fitting the diodes moves node A by no more than 0.1 V, warm or
  cold. This is the project's choice, not a datasheet figure.
- The BAV199 leaks at most 5 nA, but it clamps less tightly: it can drop about 1.0 V at
  10 mA, against about 0.3 V for a Schottky. If you choose it, check the ESP32-S3's pin
  limits and put a second 10 kΩ resistor between node B and GPIO 4.
- Record the choice in `PiezoAdcSpec.clamp_diodes`.

## Gate 3: prove the placement

Play the same stimulus each time. Remove and refit both sensors between takes.

| Refit | RMS, X axis (g) | Peak frequency (Hz) | Notes |
| --- | --- | --- | --- |
| 1 | | | |
| 2 | | | |
| 3 | | | |

**Suggested limit:** RMS within 1.5 dB across all three, matching gate 5.

The first good take also confirms two assumptions: that the main axis is X, and that
the resonance is between 110 and 170 Hz.

## After gate 3

`hardware/cad/` then gets the parametric source, STEP, STL and 3MF files, and a one-page
print sheet: material, orientation, layer height, walls, infill, supports and quantities.
Start with PETG and 0.2–0.4 mm of clearance per side, then adjust from the gate 4 coupons.
