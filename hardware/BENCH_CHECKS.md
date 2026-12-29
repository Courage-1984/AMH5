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
