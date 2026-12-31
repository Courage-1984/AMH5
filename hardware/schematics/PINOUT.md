# AMH5 Pinouts & Circuit Reference

Authoritative wiring for the three sensor paths, the buttons and the audio setups. Mirrors
`src/amh5/config.py`. The diagrams are drawn from the
netlist in `config.py` by `scripts/export_site_data.py`, which refuses to draw a wire
that the netlist does not contain.

[Sensor placement](sensor-placement.svg) shows where the sensors go. Sizes, holes and axes are in
[the sensors](../reference/SENSORS.md).

> **SAFETY:** 3.3 V logic ONLY for the MEMS breakout and ESP32-S3. Avoid PSRAM
> pins (GPIO 35–37) and strapping pins (0, 3, 45, 46).

## Path A — ESP32-S3 → 3-axis MEMS (SPI2)

![Path A wiring](path-a-mems-spi.svg)

| ESP32-S3 | On the sensor hub | 6-way plug | Wire | Accelerometer |
| --- | --- | --- | --- | --- |
| 3V3 (J1-1) | fuse F1, then C2 and C3 to GND | pin 6 | red | VIN / 3V3, **3.3 V only** |
| GPIO 10 (J1-16) | R13, 220 Ω | pin 5 | purple | CS / NCS |
| GPIO 11 (J1-17) | R11, 220 Ω | pin 4 | blue | SDA / SDI (MOSI) |
| GPIO 12 (J1-18) | R10, 220 Ω | pin 3 | orange | SCL / SCK (clock) |
| GPIO 13 (J1-19) | R12, 220 Ω | pin 2 | green | SDO / SA0 (MISO) |
| GND (J1-22) | straight through | pin 1 | black | GND, the hole in the row with SDO |
| — | — | — | — | INT1, INT2, 3Vo, the other GND: leave open |

Ready-made XH leads use their own colour order. Follow the pin numbers, not the colours.

- Bus: default **SPI2**. Wires and lengths are in [`../bom/BOM.md`](../bom/BOM.md).
- **LIS3DH:** 1.344 kHz ODR, 12-bit High-Resolution (1–2 mg/LSB). Bandwidth
  is only ODR/9 ≈ 149 Hz, inside the 80–300 Hz target band. Do **not** use the
  5.376 kHz 8-bit Low-Power mode.
- **ADXL345:** 3.2 kHz ODR, Full-Resolution (10–13 bit, 3.9 mg/LSB),
  1.6 kHz bandwidth. Preferred for ground truth. At this rate bit 0 is always 0, so
  the real step is 7.8 mg. The SPI clock must be 2 to 5 MHz at this rate, which the level shifters on
  the Adafruit 1231 may not manage: gate 5 of the [bench checks](../BENCH_CHECKS.md) decides.
- **MPU-6500:** up to 4 kHz via SPI with `ACCEL_FCHOICE_B = 1`.
- Host link: native **USB-CDC**, by the socket marked USB, to the laptop.
- The header pins are the same on all three boards to choose from: see [`ESP32_BOARDS.md`](../reference/ESP32_BOARDS.md).

## Sensor hub: what protects what

| Part | Protects against | Limit |
| --- | --- | --- |
| Cap on the 5V pin | 5 V reaching the accelerometer, which survives 3.9 V at most | — |
| F1, resettable fuse | A short in the sensor's supply | holds 50 mA and trips above 100 mA, but slowly: a dead short draws 0.30 to 0.45 A and takes about 2 to 8 s. Bourns promises only 5 s at 500 mA |
| R10–R13 | A shorted or wrongly driven signal wire | 15 mA. The ESP32-S3 pin can typically supply 40 mA and sink 28 mA |
| C2, C3 | Dips and noise on the supply | — |
| D3, D4 | Piezo spikes of 20–50 V reaching the audio input | about 1 V |
| R14, R15 | A button press while its pin is driven high by mistake | 3.3 mA |
| Two different keyed plugs | Swapped or reversed sensors | — |

- **The phone has no wire to any of this.** Its only electrical link is Apple's own audio
  adapter. The sensors touch glass, through tape and insulating film.
- The accelerometer's ground and the piezo's ground are **not** joined on the hub, which keeps hum
  out of the piezo. They meet further on: in the laptop, and with a UMC202HD or a UMC404HD also in
  that box, by way of the sync lead.
- These parts limit damage. They do not make it impossible, so do the checks before first
  power every time the wiring changes.

Every hole is on [the breadboard](board-hub-breadboard.svg) and [the soldered board](board-hub-soldered.svg), which show
the same parts in the same holes. The layout has 17 rows of five holes either side of the middle gap. Columns a–e face the
phone, and the six wires from the ESP32-S3 go into column i, rows 1 to 6:

| Rows | Use |
| --- | --- |
| 1 | GND |
| 2, 3, 4, 5 | MISO, SCK, MOSI, CS. Each resistor crosses the gap, from e to g |
| 6 | 3.3 V. F1 crosses the gap, C2 and C3 go from row 6 to row 7 |
| 7 | GND, joined to row 1 |
| 11 and 14, column j | The recorded signal and its ground leave here for the sound card (from row 9 for an instrument input) |
| 9 to 14 | Piezo: plug in rows 9 and 10; R1, D3 and D4 from row 9 to row 14; C1 from row 9 to row 11 |

On the 170-point breadboard, five jumper links replace the joints under the soldered board: f1 to
e1 and b1 to b7 (GND), d9 to f9 (piezo signal), d10 to d14 and e14 to f14 (piezo ground).

## Buttons, status light and sync pulse

![Buttons and sync](buttons-and-sync.svg)

| ESP32-S3 | Pin | Goes to |
| --- | --- | --- |
| GPIO 5 | J1-5 | R14 (1 kΩ), then the SYNC button to GND |
| GPIO 6 | J1-6 | R15 (1 kΩ), then the MARK button to GND |
| GPIO 7 | J1-7 | R5 (1 kΩ), then the green LED to GND |
| GPIO 15 | J1-8 | R6 (10 kΩ), then the SYNC socket's Tip; R7 (1 kΩ) from there to GND |
| GND | J3-22 | both buttons and the LED |
| GND | J3-21 | R7 and the SYNC socket's Sleeve |

- A press will be stored in the ESP32-S3's stream and sent as a 0.3 V pulse to the audio
  recording: 10 ms for SYNC, 2 ms for MARK.
- Physical Start and End taps stay required until the pulse passes its bench check.

- Boards, hole by hole: [sync board](board-sync.svg) and [button pod](board-pod.svg).

## Audio setups

The four builds, their prices and their cables are in [`../bom/BOM.md`](../bom/BOM.md). Build 1 is the
default.

| Build | Audio box | Piezo |
| --- | --- | --- |
| 1. UMC202HD | [UMC202HD](#two-inputs-umc202hd) | its input 2 |
| 2. UCA222 + ESP32 | [UCA222](#small-box-uca222) | [Path C](#path-c--piezo--esp32-s3-adc1-gpio-4) |
| 3. UCA222 + card | [UCA222](#small-box-uca222) | [its own sound card](#path-b-with-a-sound-card--passive-piezo--35-mm-trs-48-khz) |
| 4. UMC404HD | [UMC404HD](#one-box-umc404hd) | its input 3 |

### Two inputs: UMC202HD

![UMC202HD](audio-two-input.svg)

| Input | Setting | Receives |
| --- | --- | --- |
| 1 | LINE | The mixer: phone left and right in one channel, plus the sync pulse |
| 2 | INST, 1 MΩ | The piezo, straight from the hub. No C1, 3.5 mm plug or sound card |

- **SYNC only while the music is stopped.** The pulse is about 0.1 V in the mix, and music covers it.
- A MARK pulse may be lost under loud music. The ESP32-S3 also logs each press, so the mark itself
  is not lost.
- A hard knock can overload input 2 even with D3 and D4 fitted: it accepts 0.55 V (−3 dBu). Set its
  GAIN and PAD with the tap test in the [bench checks](../BENCH_CHECKS.md).
- Keep 48 V off. Behringer does not say whether it reaches the 6.35 mm contacts.

### Small box: UCA222

![UCA222](audio-small-box.svg)

### One box: UMC404HD

![UMC404HD](audio-one-box.svg)

### The mixer

The UMC202HD and the UCA222 have one input for the phone, so R8 and R9 join its left and right. The
phone's sound goes: Lightning adapter, shielded 3.5 mm lead, the mixer's phone socket, R8 and R9, then
the box. The board sits in its own tray.

| Mixer contact | Goes to |
| --- | --- |
| Phone socket, Tip (left) | R8, 1 kΩ, then the mix |
| Phone socket, Ring (right) | R9, 1 kΩ, then the mix |
| SYNC socket, Tip (UMC202HD only) | Straight to the mix. R6 and R7 already hold it to 0.3 V behind 0.9 kΩ |
| Every Sleeve | The outer contact of the plug to the box |
| The mix | Input 1 of the UMC202HD (6.35 mm mono), or the white input of the UCA222 (RCA) |

With the UMC202HD the phone's sound also reaches GPIO 15 backwards, through R6. That is under 0.1 mA even
at full volume, which is harmless.

Hole by hole: [for the UMC202HD](board-mixer-umc202hd.svg) and [for the UCA222](board-mixer-uca222.svg).

The two sockets are on opposite sides of the board, and each is labelled. Calculated in
`MixerSpec` in `config.py`, before the input loads the mix:

| | UMC202HD, sync lead connected | UCA222 |
| --- | --- | --- |
| Sync pulse, phone connected and paused | 106 mV | not in the mix |
| Left of each phone channel | 0.32 | 0.50 |

The phone's sound comes from the Lightning-to-3.5 mm adapter at up to about 1 V, so it
needs a line input. A microphone input would distort.

## Path B with a sound card — passive piezo → 3.5 mm TRS (48 kHz)

![Path B wiring](path-b-piezo-audio.svg)

```text
Piezo(+) red ──┬────────┬───────┬───[ 1 µF film ]──── TIP    (signal)
               │        │       │
           [ 1 MΩ ]   [ D3 ▼ ] [ D4 ▲ ]               RING   (N/C — do not short)
               │        │       │
Piezo(−) blk ──┴────────┴───────┴──────────────────── SLEEVE (ground)
                            │
                            └► USB sound card dongle (~2.2 kΩ mic in) ─► laptop
```

- The **1 µF non-polarised** series capacitor blocks the 2.5–4.5 V electret mic
  bias present on cheap USB sound cards.
- The 1 MΩ load sits **across** the piezo, never in series with the signal.
- D3 and D4 (1N4148) face opposite ways across the piezo and hold a knock to about 1 V.
- With the UMC202HD or the UMC404HD the same hub parts are used, without C1.
- Role: 48 kHz transient / onset contact microphone. **Onset-only without a
  buffer:** a ~20 nF disc into the ~2.2 kΩ input is a high-pass near 3.7 kHz
  (about −28 dB at 150 Hz).

## Path C — piezo → ESP32-S3 ADC1 (GPIO 4)

![Path C wiring](path-c-piezo-adc.svg)

```text
         3V3                  3V3
          │                    │
      [ R2 1 MΩ ]          [ D1 BAT54S ]   cathode to 3V3
          │                    │
Piezo(+) ─┼───[ R4 10 kΩ ]─────┼──────────► ESP32-S3 GPIO 4 (ADC1)
        node A               node B
          │                    │
      [ R3 1 MΩ ]          [ D2 BAT54S ]   cathode to node B
          │                    │
Piezo(−) ─┴────────────────────┴────────── GND
```

- Hole by hole: [the Path C board](board-path-c.svg).
- R2/R3 form a **1.65 V** midpoint bias (~16–19 Hz high-pass cutoff — **not** the
  100 kΩ variant, which raises the cutoff and loses low-frequency haptics).
- There is deliberately no R1. A further 1 MΩ across the piezo sits in parallel
  with R3 and pulls the bias down to 1.10 V; R2/R3 already discharge the piezo.
- R4 (10 kΩ) is series pin protection.
- Board pins: 3V3 from **J1-2**, GND from **J3-1**, GPIO 4 is **J1-4**. The MEMS already
  uses J1-1 and J1-22. On a breadboard each pin takes one wire. The DevKitC-1 and the Waveshare leave a free hole beside
  every pin. The YD-ESP32-S3 leaves them beside J1 only: flat jumpers under the board bring J3-1, J3-21 and J3-22 out
  past its ends ([how](../reference/ESP32_BOARDS.md#on-a-breadboard)).
- Never connect Path B and Path C to the same piezo at once. For Path C, the piezo's 2-way plug
  moves from the hub to a socket on the Path C board.
- D1/D2 clamp spikes to about 0.3 V outside the rails. Piezos can emit 20–50 V spikes
  if tapped/dropped.
- The diode part is **not settled**. The bias source is 500 kΩ, so 1 µA of leakage
  imbalance moves the midpoint by 0.5 V. Prefer **BAT54S** (one part holds D1 and D2), or **BAV199** for the
  least leakage. A 1N5819, as drawn on the 3D page, typically leaks 1.6 to 35 µA: too much here. Measure it with
  [`../BENCH_CHECKS.md`](../BENCH_CHECKS.md) first.
- **Two open problems.** The 1.65 V bias lies in the band that Espressif forbids on an ADC pin while the
  chip starts, and it puts steady DC on the disc, which Murata warns against. The options are in the
  [bench checks](../BENCH_CHECKS.md). Decide before building Path C.

## Audio isolation (rule 1)

Mute the phone's bottom loudspeaker with a wired **Lightning-to-3.5 mm adapter**
(or Bluetooth headphones) to prevent acoustic bleed into the contact mic. Confirm
with a Haptics-OFF isolation take.
