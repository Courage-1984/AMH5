# Bench checks

Work down the gates in order. Dates are `DD/MM/YYYY`.

**No code is written until the rig is built, gates 1 to 4 pass and the owner signs below.**
Until then use a multimeter, callipers and free recording software such as Audacity.

| Gate | Needs code | Pass condition | Passed on |
| --- | --- | --- | --- |
| 1. Parts locked | no | Every part below is bought, measured and entered in `config.py`, so that no print says “Measure first” | |
| 2. Circuits checked | no | Every no-code check below passes | |
| 3. Fit coupons | no | Small prints fit: see [the coupons](#gate-3-fit-coupons) | |
| 4. Rig built | no | Every step of the page's **Build tour** is ticked off, and only soft parts touch the phone | |
| **Owner's approval** | | **The rig is built and confirmed. Coding may start.** Signed: ____ | |
| 5. Circuits proven | yes | Every chosen path records a clean take | |
| 6. Placement proven | yes | Placement A repeats after removing and refitting the sensors three times | |
| 7. Cradle proven | yes | A cradle take is within 1.5 dB of a Mode 1 take from 80 to 300 Hz, same stimulus, no rattle | |

**One gap to decide on.** The accelerometer only answers to a program, so before approval a
multimeter can check its wiring and voltage but not whether it works. A faulty sensor or a
swapped data wire could stay hidden until the rig is finished. The owner may allow one
exception: a tiny test program that only shows whether the sensor answers, run on the
breadboard before the hub is soldered. Until that is allowed here, it is not written.
Allowed: ____ (yes / no). Date: ____

Print files are made after gates 1 and 2. Gates 6 and 7 can only follow the build, so they
may still show that the cradle needs a second print.

## Before buying an audio box: does the phone still vibrate?

Needs only the phone, the Lightning-to-3.5 mm adapter and wired headphones.

1. Turn on Music Haptics (Settings, Accessibility) and play a song that supports it.
2. With nothing plugged in, feel the vibration.
3. Plug the headphones in through the adapter and play the same part again.

Still vibrates with the adapter: **yes**. Date: 29/12/2026

**Passed.** The owner tested it with Apple's own Lightning-to-3.5 mm adapter and wired headphones:
the haptics stayed active. The audio setup relies on this, so an audio box may now be chosen.
Repeat step 3 once with the mixer and the audio box in place of the headphones, as soon as they arrive.

## Gate 1: measure the parts

Use callipers, in millimetres. "Assumed" is what `PARTS` in `config.py` uses now: the maker's
figure for the model that we chose. Your own part may differ.

The page's **My build → Measure** takes the same sizes, for your build only. It says at once whether a part fits its print, and
**Copy sizes** gives them all as text, to enter in `config.py`.

| Part | Assumed (L × W × H) | Measured | Exact model bought |
| --- | --- | --- | --- |
| ESP32-S3 board: YD-ESP32-S3 | 57.15 × 27.94 | | |
| or DevKitC-1 | 62.74 × 25.40 | | |
| or Waveshare DEV-KIT | 63.30 × 25.40 | | |
| ESP32-S3 board, between the header rows | 25.40 (YD), 22.86 (the others) | | |
| ESP32-S3 board, thickness | 1.6 | | |
| USB plug's body at the board | 12.0 × 18.0 × 6.4 | | |
| ADXL345 breakout | 25.40 × 17.78 × 4.53, two rows of holes 12.70 apart | | |
| Piezo disc, across × thick | 27.0 × 0.54 | | |
| Sound card (StarTech ICUSBAUDIOB) | 62.0 × 27.0 × 12.0, its USB plug included | | |
| Behringer UCA222 | 88.0 × 60.0 × 22.0, with its sockets | | |
| Behringer UMC202HD | 170.0 × 125.0 × 46.45 | | |
| Rubber feet, height | 3.0 | | |
| Foam tape, thickness once pressed | 1.5 | | |
| 3.5 mm screw plug (Adafruit 2790) | 42.4 × 19.0 × 12.8 | | |
| JST XH 6-way pair, joined | 17.4 × 14.3 × 6.1 | | |
| JST XH 2-way pair, joined | 7.4 × 14.3 × 6.1 | | |
| Mini breadboard | 47.0 × 35.0 × 8.5 | | |
| Mounting tape, thickness | 0.15 | | |
| Tactile switch, without cap | 12.0 × 12.0 × 7.3 | | |
| 3.5 mm sockets: SYNC OUT and the mixer's (Same Sky SJ1-3523N) | 14.3 × 12.0 × 5.0, with the round nose | | |
| 3.5 mm plugs of the leads (REAN NYS231) | 41.8 long, 9.2 across | | |

### The Lightning adapter, piece by piece

These come from photos of the owner's own Apple adapter beside a steel ruler: about 1 to 2 mm per piece and
3 mm overall. They are **not** final. Measure each piece with callipers, from the phone outwards, and enter
it in `AdapterSpec` in `config.py`.

| Piece | Length, from photos | Across, from photos | Length, measured | Across, measured |
| --- | --- | --- | --- | --- |
| Metal tip, inside the phone | 6 | assumed 6.7 × 1.5 | | |
| Plug housing | 15 | 8.5 to 9 wide; thickness assumed 5.0 | | |
| Sleeve, plug end | 5.5 | 3.5 | | |
| Bendy cable | 28.5 | 2 | | |
| Sleeve, socket end | 6 | 3.5 | | |
| Socket body, round | 21 | 7 | | |
| Overall, laid out straight | 82 | | | |
| Plug of the audio lead that goes into it | assumed 24, 35 at most | | | |

The arm's saddle takes any adapter from 78 to 86 mm. Outside that range, change `arm_saddle_mm` first.

After entering a size, set `measured=True` on the same part in `config.py`. Its prints then lose their “Measure
first” mark. Then run these two, which draw everything again:

```powershell
uv run python scripts/export_shapes.py      # needs the e2e extra
uv run python scripts/export_site_data.py
```

## Gate 2: check the circuits, no code

### Before first power, and after every wiring change

USB unplugged, nothing on the phone. Set the multimeter to beep for a connection.

1. The 5V pin has its cap, and no wire goes near it. No solder bridges the pads marked IN-OUT or USB-OTG
   on a YD-ESP32-S3.
2. No beep between 3V3 and GND, on the ESP32-S3 and on the hub. The capacitors may give one
   short beep; a steady one means a short.
3. No beep between any two neighbouring pins of the 6-way socket.
4. From each ESP32-S3 pin to its pin on the 6-way socket: GND beeps, the four signals read
   about 220 Ω, and 3V3 reads 7–22 Ω (the fuse).
5. No beep between the accelerometer's ground and the piezo's ground on the hub. Unplug every
   USB cable, the sync lead and the piezo's lead first: the grounds meet in the laptop, and with
   a UMC202HD or a UMC404HD in that box as well. (Not for build 2: on Path C the piezo shares the
   ESP32-S3's ground.)
6. Builds 1, 3 and 4: the bands of D3 and D4 point opposite ways.
   Build 2: D1's band faces 3V3 and D2's band faces the GPIO 4 side. From node A to the GPIO 4 pin reads
   about 10 kΩ (R4). If it beeps, the wire is on the wrong side of R4: do not plug in.

Then plug in USB with **no sensor connected**:

7. Pin 6 to pin 1 of the 6-way socket reads 3.2–3.4 V. Every other pin stays below 3.4 V.
8. After one minute nothing is warm to the touch. If something is, unplug at once.
9. Unplug USB, connect the accelerometer, plug in again. Pin 6 still reads 3.2–3.4 V.
10. Build 2: node A on the Path C board reads about 1.6 V with a normal multimeter.

The fuse is slow: with a dead short it needs about 2 to 8 seconds, and a smaller fault may never trip it.
So unplug at the first odd reading. If it does trip, the voltage at pin 6 collapses. Find the short, and
wait a few minutes for the fuse to cool.

### Accelerometer wiring

1. Look at the board: it must have two rows of holes, with SDO and CS in the row opposite VIN. An older
   board has one row, and neither the jig nor these steps fit it. See [the sensors](reference/SENSORS.md).
2. Solder the six wires in from the chip's side. Trim the other side flush: it lies on 0.15 mm of tape.
   GND goes in the hole that is in the row with SDO.
3. Compare the axis arrows printed on the board with [Placement A](schematics/sensor-placement.svg): with
   the VIN row beside the piezo, X points at the phone's bottom edge, Y at the volume buttons and Z away
   from the glass. If they differ, change `sensor_to_phone` in `config.py`.

### Mounting tape

1. Stick a spare board to a clean piece of ordinary glass with the tape. Leave it for a day
   somewhere warm, as the phone also gets warm.
2. Slide thread or dental floss behind it to take it off. Nothing may be left on the glass that
   a dry cloth cannot remove.
3. On the phone: clean the glass with a dry microfibre cloth, removable side to the phone. Press
   on the board's edges and the piezo's brass rim, never on the white ceramic.
4. Use a fresh piece each time a sensor is refitted.

### Piezo

1. Builds 1, 3 and 4: R1 reads 1 MΩ **before** D3 and D4 are fitted. Build 3: Ring is open.
   For build 2, see [which diode](#path-c-which-diode).
2. Record in Audacity and tap the disc. The onset must be sharp, without clipping.
3. UMC202HD (input 2) and UMC404HD (input 3), set to INST. Set the level with a **firm** tap,
   harder than any you will use in a take:
   - Start with GAIN at its lowest and PAD off. Turn GAIN up until the firm tap peaks between
     −12 and −6 dB in Audacity.
   - If it clips even at the lowest GAIN, press PAD and start again. Behringer does not say by how
     much PAD lowers the level.
   - The input takes 0.55 V, and D3 and D4 let through a little more than that. So a hard knock can
     still overload it, and that take has to be repeated.
   - Mark the knob with tape. Write down: PAD ____, GAIN at ____ o'clock.

### Buttons

With USB unplugged, each button must join its pin to GND only while pressed, through 1 kΩ. Check it
with the pod's lead plugged in, and again while you bend the lead at both ends.

### Phone sound

1. The mixer (UMC202HD and UCA222), with nothing plugged into it. "Out" is the plug at the end of
   its lead to the audio box.

   | Between | Reads |
   | --- | --- |
   | Phone socket, Tip and Ring | about 2 kΩ |
   | Phone socket Tip and Out centre; Ring and Out centre | about 1 kΩ each |
   | Every Sleeve and Out's outer contact | beeps |
   | Phone socket Tip or Ring, and Sleeve | no beep |
   | UMC202HD: SYNC socket Tip and Out centre | beeps: there is no resistor here |
   | UMC202HD: the same with the sync lead plugged in at both ends and USB unplugged, Out centre to Sleeve | about 1 kΩ (R7) |

2. Set the phone to full volume. The recording must not clip on a loud song.
3. Pause the song. Listen for hum, with and without the laptop's charger. If it hums only with
   the charger, record on battery. If that does not help, add the isolator from the parts list.
4. UMC202HD: input 1 on LINE, input 2 on INST. UMC404HD: input 3 on INST, the others on LINE.
   48 V off on both.
5. **Haptics with the real mixer.** Repeat the [first test](#before-buying-an-audio-box-does-the-phone-still-vibrate)
   with the mixer and the audio box connected in place of the headphones. The phone may treat this
   load differently. Still vibrates: ____ (yes / no). Date: ____
6. **Can the sync pulse be seen? UMC202HD only.** No program is needed. The pulse is small, because it shares input 1 with the phone:
   - Take the GPIO 15 wire (J1-8) off at the ESP32-S3's end, so that it goes to R6 only: unsolder it there.
   - Connect the phone and pause it. Plug in USB, and record input 1 in Audacity, with GAIN set for a
     loud song.
   - Touch the loose end to a 3V3 pin for a moment, ten times. R6 keeps this safe.
   - Every touch must stand clearly above the noise. It should be about 0.1 V, or about a third of
     what a loud song reaches.
   - Do it again while a loud song plays. Expect to lose some: that is why SYNC is pressed only
     while the music is stopped.
   - Put the wire back, and repeat the checks before first power.

### Foam: is it soft enough?

The phone swings on its pads in six ways. All six should lie between 10 and 25 Hz, so the
foam must be neither too firm nor too soft. This is calculated in `amh5.isolation`:

| Foam stiffness | Slowest and fastest swing | Verdict |
| --- | --- | --- |
| 16 kPa | 10 and 18 Hz | softest that passes |
| 20 kPa | 11 and 20 Hz | good |
| 30 kPa | 14 and 24 Hz | good |
| 40 kPa | 16 and 28 Hz | just too firm |
| 100 kPa | 25 and 44 Hz | too firm |
| 300 kPa | 43 and 76 Hz | disturbs the haptic band |

Firm packing foam is often above 100 kPa. Sorbothane is firmer still: a published figure for
its hardest grade is about 830 kPa. Its softest grade was not found, so it is not
recommended here.

These are stiffnesses, not the hardness on a shop's label. Ask a shop for a CV40 of about 3 to 4 kPa.

1. **Weight test.** Cut a block 50 × 50 mm and 15 mm tall. Rest **370 g** on it, plate included. That
   presses as hard as the phone does on its pads. It should sink between 0.7 and 1.4 mm: measure with
   callipers. Do not use more weight: foam gives way faster under a heavier load, so the result would
   mislead.
2. Repeat it after a week. Foam slackens, so replace pads that have changed clearly.

The tap test in gate 5 confirms the result once the accelerometer can be read.

### The adapter's cable: does it hold the phone?

The foam calculation counts the pads and the bumpers. The adapter is one more spring: its cable is only
28.5 mm long, and its far end rests on the cradle. By calculation, a cable that pushes back with up to
100 N/m, or 10 g for each millimetre, leaves all six swings between 10 and 25 Hz on foam from 16 to 30 kPa.
Your own cable's stiffness is not known. **Do both checks before printing the cradle.**

1. **Kitchen scale.** Tape the adapter's socket to the edge of a box, so that the plug hangs level in the
   air. Slide the scale under it until the plug housing just rests on it, and set it to zero. Now push
   something 5 mm thick under the scale. It must read **50 g or less**: ____ g.
2. **By hand.** Lay the phone on its six pads, cut to size, on any flat board. Push it a few millimetres
   sideways, then endways, then down at the bottom edge, and let go. Plug in the adapter and lay its socket
   on foam at the same height, 4 mm short of full stretch. Push again in the same way. The phone must move
   as far and come back as freely as before. Feels the same: ____ (yes / no). Date: ____

If either fails, do not print the cradle yet: the foam, the saddle or the adapter needs another look.

At 25 Hz the pads raise the level at 80 Hz by about 0.9 dB, inside gate 7's 1.5 dB.

The phone is not fixed to its pads, so a hard enough press near an edge makes it rock. These are
calculated figures, for a phone resting on six pads:

| Press here | Force that starts to lift the phone |
| --- | --- |
| Letter Q, left side of the screen | 2.7 N |
| Letter P, right side of the screen | 3.9 N |
| Space bar | 7.5 N |
| Bottom corners of the screen | 1.4 N |
| Top right corner of the screen, above the camera | **0.5 N: avoid** |

A light tap is about 0.5 N, so a tap or swipe at the top right corner may rock the phone and spoil
the take. Leave actions that start there, such as opening Control Centre, out of the cradle
recordings. For vibrations that need no touch, Mode 1 also works. The top edge rests 0.4 to 0.8 mm lower than the bottom edge, which the
stillness baseline before each take measures.

### Path C: which diode?

The bias comes from a 500 kΩ source, so leakage in D1 and D2 can move it: 1 µA is 0.5 V here. The two
resistors themselves carry only 1.65 µA. Makers' curves near 2 V at 25 °C give:

- **BAT54S: about 0.03 µA. Try this one first.** One part holds both diodes.
- **BAV199:** about 0.02 nA. The one to use if the BAT54S still moves the bias.
- **1N5819:** 1.6 to 35 µA, by maker. That is as much as the bias carries or more, so expect it to fail.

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

### Path C: decide before building it (build 2)

Two more problems come from the bias itself, and no diode solves them. The circuit is not changed yet.

1. **Start-up.** Since 27/11/2026 Espressif asks that an ADC pin stays at or below 1.4 V, or above 2.0 V,
   for the first 5 ms of every start. The 1.65 V bias lies between them, and pressing RESET always breaks
   the rule. Espressif says that it may disturb the start.
2. **Steady voltage on the disc.** Murata says to avoid DC on it for long, because the silver can creep
   through the ceramic. Path C keeps 1.65 V on it whenever the power is on.

| Option | Solves | Cost |
| --- | --- | --- |
| A. Use build 1, 3 or 4 | Both | Path B needs none of this |
| B. Lower the bias: 1.8 MΩ for R2 gives about 1.18 V | Start-up | About 1.2 V of swing downwards instead of 1.65 V. The DC on the disc stays, a little lower |
| C. A film capacitor in series with the disc, and a resistor across the disc | DC on the disc | Two more parts, and the low-frequency limit must be worked out again |
| D. B and C together | Both | As above |
| E. Power the bias from a spare pin, switched on after the start | Start-up | One more pin. DC stays while recording |
| F. Leave it as it is and unplug the piezo between sessions | Neither, but limits the DC | The chip may start badly after a RESET |

B to E are our own suggestions, worked out and not tested. Owner's choice: **A**. Date: 30/12/2026. Build 2 stays on
the page, marked "not recommended". Choose again here before building it.

## Gate 3: fit coupons

Small test prints, **in the same plastic as the final part**, dried the same way and with the 0.4 mm nozzle. Each one replaces a
guess before a big print is made. A test in PLA says nothing about a part in PETG.

**First, the printer itself.** Print a plain block of 20 × 20 × 10 mm with a 3.8 mm hole through it, once in each material that you
will use. PETG and PLA shrink differently, so one does not stand for the other.

| Measure with callipers | Drawn | PETG | PLA |
| --- | --- | --- | --- |
| Across, both ways | 20.0 × 20.0 | | |
| Height | 10.0 | | |
| Hole, across | 3.8 | | |

Up to 0.1 mm off is fine. More than that goes into the clearances before anything else is printed.

| Coupon | Passes when | Best clearance |
| --- | --- | --- |
| A phone corner, with its foam | The phone sits in the foam and touches no plastic | |
| The Lightning slot | The adapter's plug goes in without touching the edge | |
| A button scallop | Each side button can be pressed | |
| 30 mm of the open slot, with its rail | Both plugs pass through, and the floor beside it does not flex | |
| One end of the hatch in its sloped seat, with one turn-button on its boss | The hatch swings in, lies flush and stays shut when shaken. The button turns with one finger, twenty times, without the screw working loose, and stays on when open | |
| The same coupon, stood on its rubber feet | A sheet of thin card, about 0.5 mm, slides freely between the button and the desk | |
| One ESP32-S3 hook on a piece of tray | The board clicks in and out ten times without a crack, and the lip touches no soldered wire | |
| The ESP32 tray, whole | Plug the USB cable in and pull it out ten times: the board stays where it is, the plug comes all the way out without touching the stop beside it or the tie behind it, and nothing touches the antenna | |
| One cable block with its two slots | A 4 mm strip of hook-and-loop goes through both slots and holds the cable | |
| One tray corner with its peg | The tray drops on by hand and does not rattle | |
| The sensor jig, whole | It slides on and off without scratching. Each sensor sits against its outer finger and the bar below it, and the stub does not bend | |
| The cradle with its arm, whole | It does not rock. Slip a sheet of paper under each corner foot in turn: all four hold it. If one does not, cut the foam foot under the arm shorter | |
| The arm's root on the cradle's lip | It drops over both pegs, and does not move once both screws are in | |
| The saddle, with its foam | The adapter's socket lies loosely in it, lifts out straight up, and slides by hand | |
| The strain relief at the arm's end | The audio lead cannot slide when pulled gently, and is not squashed | |

**Never clip, screw or glue anything to the phone.** Take the jig off before the phone goes into the
cradle.

## Gate 5: prove the circuits, after approval

### Accelerometer

1. Record 60 s at rest. No samples may be missing. Write down the true rate: ____ Hz.
   **Do this before the sensor goes on the phone: it decides whether the Adafruit 1231 can be used.** Its
   level shifters may be too slow for the 2 to 5 MHz that the ADXL345 needs at 3,200 Hz. That is worked
   out from the data sheets, not measured. Try three clock speeds, reading the sensor's fixed identity
   number (`0xE5`) 10,000 times at each. Every reading must be right, and no sample may be missing:

   | Clock | Wrong identity readings | Missing samples in 60 s |
   | --- | --- | --- |
   | 2 MHz | ____ | ____ |
   | 4 MHz | ____ | ____ |
   | 5 MHz | ____ | ____ |

   Use the fastest clock that is faultless, and correct the clock in `config.py`. If 2 MHz already
   fails, change to the SparkFun SEN-09836, which has no level shifters. It has no regulator either:
   it must only ever get 3.3 V.
2. The axis pointing up must read about 1 g. Turn the board to check all three.
3. Tilt test, with the sensor fitted and the phone screen-up: raise the phone's top edge.
   The phone's Y must change clearly while its X stays almost the same. In the sensor's own readings
   that is X, because the board lies along the phone. If it is the other way round, the two are
   swapped, so correct `sensor_to_phone`.
4. Foam tap test: tap the phone's edge lightly from the side, the end and above. The
   ringing must stay between 10 and 25 Hz each time.
5. Do the tap test again with the Lightning adapter unplugged. If any of the three rings more than 10 %
   slower without it, the adapter's cable is holding the phone.

### Buttons and sync pulse

1. The green light comes on once the accelerometer answers.
2. Record the sync channel and press SYNC, then MARK. Each press must give one clean
   pulse: 10 ms for SYNC, 2 ms for MARK. It is about 0.3 V high on a channel of its own, and about
   0.1 V where it shares input 1 of the UMC202HD with the phone. Keep the music stopped.
3. Press each button 20 times. The recording and the event stream must both hold 20.
4. Compare: record a take with physical taps **and** a SYNC press at each end. The two
   ways must agree within 1 ms. Until they do, the physical taps stay required.
5. With the phone in the cradle, press both buttons during a stillness recording. Write
   down how long the shaking lasts: ____ ms, and its peak: ____ g. Do it once with the pod on
   the desk beside the rig, and once with the pod in your hand. If it lasts over 250 ms, raise
   `press_blank_s` in `config.py`. If nothing can be seen above the noise, it may be shortened.

## Gate 6: prove the placement

Play the same stimulus each time. Remove and refit both sensors between takes.

| Refit | RMS, X axis (g) | Peak frequency (Hz) | Notes |
| --- | --- | --- | --- |
| 1 | | | |
| 2 | | | |
| 3 | | | |

**Suggested limit:** RMS within 1.5 dB across all three, matching gate 7.

The first good take also confirms two assumptions: that the main axis is X, and that
the resonance is between 110 and 170 Hz.

## Print files, after gates 1 and 2

`hardware/cad/` gets the parametric source, STEP, STL and 3MF files, and a one-page
print sheet: material, orientation, layer height, walls, infill, supports and quantities.
One file per print, for a Bambu Lab A1. Start with PETG and 0.2–0.4 mm of clearance per side,
then adjust from the gate 3 coupons. Materials are compared in the [parts list](bom/BOM.md).
