# Parts and their specifications

Every part of the four builds that has a specification, with its source. Collected on 30/12/2026.
The phone has a page of its own: [iPhone 14 Plus](IPHONE_14_PLUS.md). The twelve prints and all quantities are in the
[parts list](../bom/BOM.md).

The audio boxes, the ESP32-S3 boards and the sensors have since been put into `config.py`, drawn and rebuilt in 3D:
see [audio boxes](AUDIO_BOXES.md), [ESP32-S3 boards](ESP32_BOARDS.md) and [sensors](SENSORS.md). What is still open is
under [what needs a decision](#what-needs-a-decision).

- [The list](#the-list)
- [What needs a decision](#what-needs-a-decision)
- Details: [audio boxes and computer](#details-audio-boxes-and-computer), [boards, sensors and chips](#details-boards-sensors-and-chips), [small parts, leads and materials](#details-small-parts-leads-and-materials)
- [Links](#links)
- [Not found](#not-found)
- [Conflicts](#conflicts)

## The list

Builds: **1** UMC202HD, **2** UCA222 + ESP32, **3** UCA222 + card, **4** UMC404HD. Sizes are in millimetres.
"Example" means that any brand will do, and one documented model stands in for it.

### Audio

- **Behringer UMC202HD** (1): 170 × 125 × 46.45, 0.5 kg. 2 inputs. Line +20 dBu, INST 1 MΩ and −3 dBu. 24-bit, 192 kHz. USB 2.0 type B, 2.5 W.
- **Behringer UMC404HD** (4): 292 × 130 × 45.81, 1.2 kg. 4 inputs with the same limits. USB 2.0 type B, plus a mains adapter.
- **Behringer UCA222** (2, 3): 88 × 60 × 22, 0.10 kg. RCA line in, 27 kΩ, 2 dBV at most. 16-bit, 48 kHz. Fixed USB cable, 0.1 A.
- **USB sound card** (3): StarTech ICUSBAUDIOB, chosen on 31/12/2026 because it is the best documented: 62 × 27 × 12, 14 g, CM108B chip, 48 kHz.
- **Apple Lightning to 3.5 mm adapter** (all): about 1 V RMS, about 1 Ω, 48 kHz at most, 79 to 82 long. No official size.

### Boards and sensors

- **ESP32-S3 board, N16R8** (all): three to choose from, in [ESP32_BOARDS.md](ESP32_BOARDS.md). YD-ESP32-S3 (default): 57.15 × 27.94, two USB-C. Espressif's DevKitC-1: 62.74 × 25.40, two Micro-B. Waveshare DEV-KIT: 63.30 × 25.40, one USB-C.
- **ESP32-S3-WROOM-1 module** (all): 18.0 × 25.5 × 3.1. 3.0 to 3.6 V, from 0.5 A or more. Keep 15 clear round the antenna.
- **ADXL345** (all, default): 3,200 Hz, 1,600 Hz bandwidth, 3.9 mg per count, 290 µg/√Hz on X and Y. SPI 2 to 5 MHz at this rate.
- **Adafruit 1231**, its board (all): 25.40 × 17.78, about 4.5 high, two rows of pins, X along the long side.
- **LIS3DH** (alternative): 1,344 Hz in 12 bits, 149 Hz bandwidth. Adafruit 2809 board: 25.40 × 17.78.
- **MPU-6500** (alternative): 4 kHz, about 1.13 kHz bandwidth, 300 µg/√Hz. No well-documented board.
- **Piezo disc** (all): Murata 7BB-27-4, 27.0 × 0.54, 20 nF ± 30 %, 4.6 kHz. Withdrawn by Murata. Stand-in: PUI AB2746B, 27.0 × 0.51, 16 nF.

### Protection and small electronics

- **F1, Bourns MF-R005** (all): holds 50 mA, trips at 100 mA, 7.3 to 11.1 Ω, 8.0 × 8.3 × 3.1.
- **D3 and D4, 1N4148** (1, 3, 4): 75 V, 25 nA at 20 V, DO-35 glass.
- **D1 and D2, 1N5819** (2): 40 V, DO-41. Leaks about 1.6 to 35 µA near 2 V.
- **BAT54S and BAV199** (2, alternatives): SOT-23. About 0.03 µA and 0.02 nA in the same place.
- **Resistors, 1/4 W** (all): example Yageo MFR-25, 6.3 × Ø 2.4, lead Ø 0.55, 250 V.
- **C1, 1 µF film** (3): WIMA MKS 2, 63 V, 7.2 × 5.0 × 10.0, 5 pitch.
- **C2, 10 µF, and C3, 100 nF ceramic** (all): examples at most 5.1 × 5.8 × 4.1 and 4.0 × 4.0 × 2.6.
- **LED, 3 mm green** (all): example Kingbright WP710A10GD, 2.0 V, 25 mA at most, flange Ø 3.2.
- **Buttons, 12 mm** (all): 12 × 12 × 7.3 is Omron's B3F, which clicks. No silent 12 mm type has a full drawing.
- **Buffer op-amp** (3, optional): MCP6001, TLV2371 or OPA340. 1 pA or less in typical use, all run from 3.3 V.

### Breadboards

- **Mini breadboard, 170 points** (all): 47 × 35, and 8 to 10 high by brand.
- **Breadboard, 830 points** (foam and desk rigs): example BusBoard BB830, 165.1 × 54.6 × 8.5, for 21 to 26 AWG wire.
- **Perfboard** (all): 2.54 pitch, holes Ø 1.0, 1.6 thick.

### Plugs and leads

- **JST XH plugs** (all): 2.5 pitch, 3 A with 22 AWG wire, 30 to 22 AWG, 0.9 or more across with insulation, 14.3 long when joined.
- **3.5 mm plug** (all): example REAN NYS231, 41.75 long, handle Ø 9.2, cable up to Ø 4.5.
- **3.5 mm screw-terminal plug** (3): example Adafruit 2790, 42.4 long, 26 to 16 AWG.
- **3.5 mm sockets** (all): examples Same Sky SJ1-3523N, 12 × 11 × 5, for a board, and MJ-3502, M6 thread, for a panel.
- **6.35 mm mono plug** (1, 4): example Neutrik NP2X, Ø 14.5, about 60 outside the socket.
- **RCA plug** (2, 3): example REAN NYS352, Ø 11.3, about 35 outside the socket.
- **Silicone wire** (all): 30 AWG Ø 0.8, 28 AWG Ø 1.3, 26 AWG Ø 1.5.
- **Shielded cable** (all): example Mogami W2330, Ø 3.0, 115 pF/m, quiet when moved.
- **4-core cable for the button pod** (all): example LAPP LiYY 4 × 0.14 mm², Ø 3.6, bends no tighter than 36 when moved.

### Foam, tape and screws

- **Foam for pads and bumpers** (all): ask for CV40 of about 3 to 4 kPa, open-cell polyurethane.
- **Acoustic foam** (foam rig): example 17 kg/m³, CV40 4.0 kPa.
- **Sensor tape, 3M 9425** (all): 0.15 thick, medium tack on the liner side, permanent on the other.
- **Polyimide tape, 3M 5413** (all): 0.07 thick, −73 to +260 °C.
- **Prestik** (trials only): 1.6 g/cm³, softens above 45 °C.
- **Rubber feet** (all): nearest 3M part SJ5076, Ø 8.0 × 2.8.
- **Thin foam tape** (all): example 3M 4116, 1.6 thick.
- **Hook-and-loop** (all): VELCRO ONE-WRAP. Its maker gives no thickness.
- **Nylon M3 screws** (all): 0.1 N·m at most. Countersunk head Ø 5.5 × 1.65.

### Printing

- **Bambu Lab A1**: bed 256 × 256, 0.4 nozzle. PLA, PETG and TPU, not ASA.
- **PETG** (first choice): about 1.25 g/cm³, softens at 64 to 78 °C under light load.
- **PLA+** (second choice): about 1.24 g/cm³, softens at 52 to 58 °C.
- **TPU 95A** (small grips only): 1.20 g/cm³, far too firm for phone pads.

## What needs a decision

The most important differences from our own files. The numbers and sources are under [Conflicts](#conflicts).

1. **Settled: the accelerometer's X and Y were swapped.** On the Adafruit board X runs along the 25.4 mm side, which lies along the phone. `sensor_to_phone`, the 3D board and the drawings now say so, and a test checks it. See [the sensors](SENSORS.md).
2. **Path C (build 2) has three problems.** The options are in the [bench checks](../BENCH_CHECKS.md). Its 1.65 V bias lies in the range that Espressif forbids on an ADC pin during start-up. The 1N5819 can leak more than the bias carries. Murata warns against steady DC on the disc.
3. **The Adafruit board may be too slow for 3,200 Hz.** Its level shifters are rated below 2 MHz elsewhere, and the sensor wants 2 MHz or more. Nobody was found who measured it. SparkFun SEN-09836 has no shifters. Gate 5 of the [bench checks](../BENCH_CHECKS.md) now tests it at 2, 4 and 5 MHz.
4. **The ESP32 tray: solved on 30/12/2026.** Each of three boards has a tray of its own, with no hook at the antenna. Buy and measure the board first.
5. **Foam: our 16–32 kPa is not the figure that shops use.** Ask for CV40 of 3 to 4 kPa. The parts list and the weight test now say so. The match rests on one published foam curve, so test before buying much.
6. **The piezo is withdrawn.** Both discs fit the placement. Buy a Murata 7BB-27-4 while there is stock, or use the PUI AB2746B.
7. **Tape: put the liner side on the glass.** The other side is the permanent one.
8. **Settled: our fuse note was too hopeful.** It is corrected everywhere. A dead short takes about 2 to 8 seconds to trip it.

### What can be redrawn and rebuilt in 3D

| Part | Source | Good to |
| --- | --- | --- |
| UMC202HD, UMC404HD, UCA222 | Undimensioned maker's drawings, scaled. **Done**: [our own sheets](AUDIO_BOXES.md) and the 3D page | About ± 1 mm |
| ESP32-S3 board | **Done**, for three boards: [ESP32_BOARDS.md](ESP32_BOARDS.md) | Exact, but heights are assumed for two |
| ESP32-S3-WROOM-1 | Maker's drawing and STEP file | Exact |
| Adafruit 1231 and 2809 | Maker's board files; STEP for the 2809 | Exact |
| Piezo, fuse, diodes, JST XH, sockets, LED | Dimensioned drawings | Exact |
| 6.35 mm, RCA and 3.5 mm plugs | Outline drawings of examples | About ± 1 mm |

## Details: audio boxes and computer

Checked on 30/12/2026. Source type is given in the Value column:

- **official**: the maker's own page, manual or datasheet.
- **third-party**: a shop, a forum, an encyclopaedia or a teardown.
- **measured**: measured by a reviewer.
- **read off**: we scaled it from an official drawing that carries no dimensions. Treat as ±1 mm. It needs a check with callipers.
- **sister model**: read from the service manual of the UMC204HD and worked out by us. Unconfirmed for our boxes.

Every panel is drawn in [Audio boxes: sizes and panels](AUDIO_BOXES.md), made from `AUDIO_BOXES` in `config.py`.

### Behringer UMC202HD (0805-AAR)

| Property | Value | Source |
| --- | --- | --- |
| Size, H × W × D | 46.45 × 170 × 125 mm (official) | [AU1] p. 62, [AU2] p. 44 |
| Mass | 0.5 kg (official) | [AU1] p. 62 |
| Inputs | 2 combo sockets, XLR and 6.35 mm TRS, each mic, line or instrument (official) | [AU1] p. 60 |
| Mic input impedance | 3 kΩ (official) | [AU1], [AU3] |
| INST input impedance | 1 MΩ (official) | [AU1], [AU3] |
| Line input impedance | not published. About **21 kΩ** from one contact to ground, so about 42 kΩ balanced (sister model), see [below](#line-input-impedance-worked-out) | [AU39] |
| Max input, mic / line / INST | −4 / +20 / −3 dBu, so 0.49 / 7.75 / 0.55 V RMS (official, volts are our sum) | [AU1], [AU3] |
| Input response | 10 Hz to 50 kHz, 0 / −3 dB (official) | [AU1], [AU3] |
| Pad | one switch per input (official). About 20 dB on the sister UMC404HD (measured) | [AU1], [AU9] |
| Phantom power | +48 V, one switch on the rear for the box (official) | [AU1] pp. 28, 33 |
| Where 48 V reaches | XLR only is likely, not confirmed for this model. Measured on the UMC404HD: none on the 6.35 mm sockets. In a UMC202HD, a modder joined the 6.35 mm sockets to the XLRs and then took out the 48 V resistors, which suggests they were separate (third-party). In the UMC204HD's circuit 48 V feeds the XLR pins only, and the 6.35 mm contacts have a path of their own (sister model) | [AU9], [AU10], [AU11], [AU39] |
| 48 V generator | keeps running with the switch off, and leaves a spike near 13 kHz that drifts with temperature (measured) | [AU11] |
| Preamps | 2, "Midas design" (official). Chip not published | [AU1] |
| Converter chip | Cirrus Logic CS4272, for both input and output (third-party, from an opened unit). 24-bit, 114 dB dynamic range on the chip itself (official for the chip) | [AU11], [AU12] |
| Other chips | AD8692 op-amps and a CD4066 switch on the 6.35 mm path; analogue supply 4.5 V (third-party) | [AU11] |
| 6.35 mm path | second harmonic at about −60 dBc, clearly worse than the XLR path (measured) | [AU11] |
| Dynamic range | 110 dB, A-weighted (official) | [AU1] p. 61 |
| Response, whole system | 10 Hz to 43 kHz, 0 / +0.3 dB (official) | [AU1] |
| Sample rates | 44.1, 48, 88.2, 96, 176.4, 192 kHz; 24-bit (official) | [AU1], [AU3] |
| Outputs | 1 × 6.35 mm phones, 2 × 6.35 mm TRS line, max +3 dBu (official). Line out measured at 1.0 V RMS | [AU1], [AU13] |
| USB and power | USB 2.0, type B socket; bus powered, 2.5 W at most (official). A-to-B cable in the box (third-party) | [AU1], [AU14] |
| Inserts, MIDI | none (official) | [AU1] p. 61 |
| Case | aluminium, with a plastic front (third-party) | [AU11] |

**Panel layout, read off the official drawing** ([AU1] p. 28). The drawing is vector art. Scaled to 170 mm wide, the
body is 44.5 mm high and 47.5 mm with its feet, against 46.45 mm published, so it is true to about 2 %.
X is measured from the left edge of the panel you are looking at. Y is measured down from the top of the body.

| Front | X | Y | Size |
| --- | --- | --- | --- |
| Input 1, input 2 (centres) | 23.5, 51.7 | 22.2 | flange 28.7 × 30, black ring 23.4 across |
| LINE/INST buttons 1, 2 | 73.5, 99.1 | 15.2 | 7.4 × 6 |
| PAD buttons 1, 2 | 86.3, 111.9 | 15.2 | 7.4 × 6 |
| GAIN knobs 1, 2 | 83.7, 109.3 | 30.8 | 12.5 across |
| DIRECT MONITOR button | 129.8 | 15.2 | 7.4 × 6 |
| OUTPUT knob | 129.8 | 30.8 | 12.5 across |
| PHONES knob | 152.9 | 13.6 | 12.5 across |
| Phones socket | 152.9 | 30.8 | nut 11 across |
| Feet, centres | 20.4, 149.4 | below the body | 10.4 wide, about 3 high |

| Rear, seen from behind | X | Y | Size |
| --- | --- | --- | --- |
| USB-B socket | 33.7 | 31.9 | 11.5 × 10.2 |
| +48 V slide switch | 94 | 30.2 | 9.8 × 4 |
| Lock slot | about 94 | about 16 | |
| OUTPUTS 2 (R), 1 (L) | 128, 146 | 30.7 | nut 10 across |
| Three screws | 5, 85, 165 | 24.5, 5.3, 24.5 | 5.7 across |

#### Line input impedance, worked out

Read from a sister model's service manual [AU39], **unconfirmed for the UMC202HD**. The two boxes share the same
published limits, and the parts named in an opened UMC202HD fit the same circuit [AU11].

1. Each 6.35 mm contact goes through a 10 µF capacitor. Behind it, 1 MΩ leads to the bias voltage, which is a ground
   for sound. A 20 kΩ resistor leads on to a buffer, whose own input is far higher.
2. On INST nothing else is connected, so the socket shows 1 MΩ. That is Behringer's own figure.
3. On LINE the button also connects 1.5 kΩ behind the 20 kΩ. The two divide the signal by 21.5 / 1.5 = 14.3, which is
   23.1 dB. Behringer's limits, +20 and −3 dBu, differ by 23 dB, so the values fit.
4. **One contact to ground:** 20 + 1.5 = 21.5 kΩ, with 1 MΩ beside it: **21.0 kΩ**.
5. **Balanced, tip to ring:** twice that, **42 kΩ**.

One step is a guess: the sheet with the button itself is not in the manual. We assume that it takes both 1.5 kΩ resistors
to the bias voltage. If it only joins them to each other, the balanced figure stays 42 kΩ, but a mono plug sees
20 + 1.5 + 1.5 + 20 = 43 kΩ, with 1 MΩ beside it: about 41 kΩ.

Either way the input barely loads the mixer: 323 Ω into 21 kΩ loses 0.13 dB. The 10 µF starts to cut below 1 Hz.

**48 V.** In the same circuit it reaches XLR pins 2 and 3 through 6.81 kΩ each. Capacitors stand between those pins and the
point where both paths meet, and the 6.35 mm path has its own capacitor, buffer and electronic switch. So the 48 V
supply has no DC path to tip or ring, also when it is on. A fault could still make one: keep 48 V off, and measure once.

### Behringer UMC404HD (0805-AAT)

| Property | Value | Source |
| --- | --- | --- |
| Size, H × W × D | 45.81 × 292 × 130 mm (official) | [AU1] p. 62, [AU2] p. 44 |
| Mass | 1.2 kg (official) | [AU1] p. 62 |
| Inputs | 4 combo sockets, XLR and 6.35 mm TRS; pad and LINE/INST switch on each (official) | [AU1], [AU4] |
| Mic / INST input impedance | 3 kΩ / 1 MΩ (official) | [AU1], [AU4] |
| Line input impedance | not published. Its limits are those of the UMC202HD, so about 21 kΩ is likely here too (our reasoning) | [AU39] |
| Max input, mic / line / INST | −4 / +20 / −3 dBu (official) | [AU1], [AU4] |
| Input response | 10 Hz to 50 kHz, 0 / −3 dB (official) | [AU1], [AU4] |
| INST switch, PAD switch | INST adds about 20 dB, PAD takes away about 20 dB and adds hiss (measured) | [AU9] |
| Level at lowest gain | 0 dBu into a line socket, pad out, reads −18 dBFS (measured) | [AU9] |
| Phantom power | +48 V, one switch for all four inputs (official) | [AU1] pp. 26, 33 |
| Where 48 V reaches | XLR only. A reviewer checked for it on the 6.35 mm sockets and found none (measured). A published signal diagram says the same (third-party) | [AU9], [AU10] |
| Preamps | 4, "Midas design" (official). Chip not published | [AU1] |
| Dynamic range | 100 dB, A-weighted (official), which is 10 dB less than the UMC202HD | [AU1] p. 61, [AU4] |
| Sample rates | 44.1 to 192 kHz, 24-bit (official) | [AU1], [AU4] |
| Insert sockets | 4 × 6.35 mm TRS; send 100 Ω, return 10 kΩ, max +3 dBu (official). Tip sends, ring returns (measured) | [AU1] p. 61, [AU9] |
| MIDI | 5-pin DIN, 1 in and 1 out (official) | [AU1] p. 61 |
| Outputs | 1 phones, 2 TRS and 2 XLR main, 4 TRS and 4 RCA playback, max +3 dBu (official) | [AU1], [AU4] |
| USB | USB 2.0, type B socket (official). Cable in the box (third-party) | [AU1], [AU15] |
| Power | USB bus power **and** a mains adapter, 2.5 W at most, 100–240 V mains (official) | [AU1] p. 62, [AU4] |
| Adapter voltage | 5 V DC (third-party, stated by a reviewer). 1 A comes from shop listings (search result only) | [AU9], [AU27] |
| Adapter plug polarity | opposite to the usual, so centre negative (third-party; the reviewer names no pin, a forum post does, search result only) | [AU9], [AU28] |
| With the adapter in | the box stops drawing its supply from USB (third-party) | [AU9] |

**Panel layout, read off the official drawing** ([AU1] p. 26). Scaled to 292 mm wide, the body is 43.9 mm high. No
feet are drawn, which probably explains the 2 mm that are missing.

| Front | X | Y | Size |
| --- | --- | --- | --- |
| Inputs 1 to 4 (centres) | 23.5, 51.5, 79.4, 107.4 | 22 | black ring 23.4 across |
| LINE/INST buttons 1 to 4 | 130.3, 155.6, 181.1, 206.4 | 14.6 | 7 × 5.6 |
| PAD buttons 1 to 4 | 142.8, 168.2, 193.6, 219 | 14.6 | 7 × 5.6 |
| GAIN knobs 1 to 4 | 140.5, 165.8, 191.3, 216.7 | 30 | 12.3 across |
| STEREO/MONO, MONITOR A/B buttons | 231.9, 260.9 | 14.6 | 7 × 5.7 |
| MIX knob, MAIN OUT knob | 245.8 (both) | 13, 30 | 12.3 across |
| PHONES knob, phones socket | 275 (both) | 13, 30.8 | 12.3 and 11 across |

| Rear, seen from behind | X | Y | Size |
| --- | --- | --- | --- |
| DC IN | 15.3 | 30.9 | 8 × 9.8 |
| USB-B socket | 33.2 | 31 | 11.1 × 9.8 |
| MIDI OUT, MIDI IN | 56.1, 77.1 | 26.4 | 15.9 across |
| +48 V slide switch | 101.3 | 29.6 | 9.7 × 4 |
| Playback TRS, two per column | 120.4, 166.1 | 14, 30.1 | 10 across |
| Playback RCA, two per column | 136.2, 150.3 | 14.4, 29.9 | 8 across |
| MAIN OUT TRS, two in one column | 183.1 | 14, 30.1 | 10 across |
| MAIN OUT XLR, R then L | 206.9, 232.8 | 23.5 | 21.5 across |
| Inserts, two per column (3/4, then 1/2) | 254.8, 272.9 | 14, 30.1 | 10 across |

### Behringer UCA222 (0805-AAG)

| Property | Value | Source |
| --- | --- | --- |
| Size | about 22 mm high, 88 mm along the side with the sockets, 60 mm deep (official) | [AU5] p. 77, [AU6], [AU8] |
| What the 60 mm covers | the RCA sockets are included: case 51 mm, sockets stick out about 8.7 mm (read off) | [AU5] p. 72 drawing |
| Mass | about 0.10 kg in the current manual (official); 0.12 kg in an older sheet | [AU5], [AU6], [AU8] |
| Line in | 2 RCA, unbalanced, about 27 kΩ, max 2 dBV = 1.26 V RMS (official) | [AU5], [AU6] |
| Line out | 2 RCA, about 400 Ω, max 2 dBV (official) | [AU5], [AU6] |
| Phones | 3.5 mm, about 50 Ω, 2 × 3.7 mW into 100 Ω (official) | [AU5], [AU6] |
| Digital out | Toslink, S/PDIF (official) | [AU5] |
| Converter | 16-bit; 32, 44.1 and 48 kHz (official) | [AU5], [AU6] |
| Response | 10 Hz to 22 kHz, ±1 dB, at 48 kHz (official) | [AU5] |
| Noise | recording 89 dB, playback 96 dB, both typical and A-weighted (official) | [AU5] p. 76 |
| Distortion, crosstalk | 0.05 % at −10 dBV; −77 dB at 0 dBV (official) | [AU5] |
| Codec chip | TI PCM2902 in the older UCA202 (third-party, two reviews). For the UCA222, forum posts name the PCM2902 or a copy called V2902 (search result only). TI's figures for the PCM2902, 89 and 96 dB, match Behringer's exactly | [AU16], [AU17], [AU18], [AU29] |
| USB | USB 1.1, type A plug on a fixed cable; 5 V, 100 mA at most (official) | [AU5] |
| Cable length | not published | |
| 48 V, gain knob, inserts | it has none (official) | [AU5] |

**Layout seen from above, read off the official drawing** ([AU5] p. 72). The 88 mm edge with the RCA sockets is at the
back. X runs from the left edge.

| Item | Where |
| --- | --- |
| Back edge: OFF/ON MONITOR switch | X 16.8 |
| Back edge: INPUT L, INPUT R | X 34.0, 48.7 |
| Back edge: OUTPUT L, OUTPUT R | X 61.9, 76.7 |
| Front edge: optical out, phones, volume wheel | X 34.1, 49.4, 69.4 |
| Left short side: USB cable | 34.8 mm forward of the back edge |
| Top: power light | X 25, about 36 mm forward of the back edge |
| RCA sockets | 8.2 mm across |

### USB sound card (StarTech ICUSBAUDIOB)

**What the usual chips do**

| Property | Value | Source |
| --- | --- | --- |
| CM108B, mic input | mono, 16-bit, 44.1 and 48 kHz; the chip's pin is 10 kΩ (official) | [AU19] |
| CM108B, mic bias | 3 V, from a pin with little drive (official) | [AU19] |
| CM108B, recording response | **100 Hz** to 20 kHz; its high-pass filter is on by default (official) | [AU19] p. 21 |
| CM108B, noise | signal to noise 90 dB, dynamic range 88.5 dB (official) | [AU19] p. 21 |
| CM108B, largest input | 2.88 V peak to peak, about 1.0 V RMS (official). At its default gain (8 dB, plus 12 dB of boost) it clips near 0.1 V RMS (our sum) | [AU19] p. 21 |
| CM108 (older), mic bias | 4.5 V (third-party, an opened dongle; the datasheet is a search result only) | [AU20], [AU30] |
| Bias resistor in a real CM108 dongle | 1.2 kΩ, then a 100 nF capacitor into the chip (third-party, opened) | [AU20] |
| PCM2912A, mic input | mono, 16-bit, up to 48 kHz; 20 kΩ; bias 0.75 × its supply, so 2.5 V at 3.3 V (official; volts are our sum) | [AU21] |
| SSS1629A5, mic input | 15 to 20 kΩ; dynamic range 83 dB; 48 kHz by default (official) | [AU22] |

**What the piezo sees.** The bias resistor and the chip's input act together. With a 20 nF disc, our sums give:

- 1.2 kΩ with 10 kΩ: 1.07 kΩ, a high-pass near 7.4 kHz.
- 2.2 kΩ with 10 kΩ: 1.8 kΩ, a high-pass near 4.4 kHz.

**Candidates with published figures**

| Model | Mic input | Size and mass | Source |
| --- | --- | --- | --- |
| Creative Sound Blaster Play! 3 | mono 3.5 mm; 16 or 24-bit at 44.1 or 48 kHz (official text, hosted by a shop) | 138 × 22 × 9.4 mm, 13 g | [AU23] |
| StarTech ICUSBAUDIOB | mono 3.5 mm; chip is the CM108B, so 16-bit at 48 kHz (official) | 62 × 27 × 12 mm, 14 g | [AU24], [AU19] |
| Plugable USB-AUDIO | mono, C-Media HS-100B, 16-bit at 48 kHz (search result only) | not found | [AU31] |

The StarTech is the best documented of the three, because its chip is named and that chip has a public datasheet. It
would fit the 96 × 35 mm card tray. The Play! 3 is longer than the tray; its 138 mm may include its cable, which the
sheet does not say.

### USB cabling for the boxes

| Property | Value | Source |
| --- | --- | --- |
| UMC202HD, UMC404HD | USB 2.0, type B socket on the box (official); A-to-B cable in the box (third-party) | [AU1], [AU14], [AU15] |
| UCA222 | fixed cable with a type A plug, USB 1.1 (official) | [AU5] |
| Sound card candidates | type A plug (official for the StarTech) | [AU24] |
| Current drawn | UMC202HD and UMC404HD 2.5 W, so 0.5 A at 5 V (volts and amps are our sum); UCA222 0.1 A (official) | [AU1], [AU5] |
| USB-C | none of the boxes has it. A laptop with USB-C only needs an A socket or a USB-C to B cable | [AU1], [AU5] |

### Apple Lightning to 3.5 mm headphone adapter (A1749, MMX62)

| Property | Value | Source |
| --- | --- | --- |
| Loudest output | about 1 V RMS; a full-scale square wave peaks at about 1.4 V (measured) | [AU25] |
| Output impedance | about 1 Ω at 1 kHz (measured) | [AU25] |
| Sample rate | 48 kHz at most; higher rates are converted down (measured) | [AU25] |
| Resolution | about 16.5 bits in a 24-bit, 48 kHz test (measured) | [AU25] |
| Dynamic range | 97.3 dB with a 16-bit file, against 99.1 dB at an iPhone 6s socket (measured by c't, quoted by iFixit) | [AU26] |
| Distortion | 0.0035 % into 37.5 Ω at full volume (search result only, the site refused us) | [AU32] |
| Chip | marked 338S00140, an Apple number; maker not confirmed. Holds the converter, the amplifier and a mic input (third-party) | [AU26], [AU33] |
| Overall length | 3 1/8 inches, about 79 mm; the teardown also says 8 cm (third-party) | [AU33] |
| Mass, piece-by-piece size | not published | |
| Apple on the converter | the adapter carries audio from the Lightning port, and its converter goes up to 24-bit, 48 kHz (Apple's words in May 2021, quoted by a news site). Today's Apple page no longer names the adapter and says only that rates above 48 kHz need an external converter (official) | [AU34], [AU35] |
| Apple on the plug that goes in | its 3.5 mm plug: 14.00 ±0.10 mm long and 3.50 mm across. The plug's body: 5.9 mm across at most for the first 11 mm. Written for headset makers (official) | [AU36] p. 406 |
| Lightning plug | 6.7 × 1.5 mm (third-party, Wikipedia, no source given there) | [AU37] |
| Sale | sold out in the US and most countries on 17/11/2024 (third-party) | [AU38] |

## Details: boards, sensors and chips

Read on 30/12/2026. "Official" means the maker's own document or design file. "Third-party" means anyone else. "Measured" means a reviewer or user measured it. "Read off" means taken from a graph or a drawing's geometry, not a printed figure. "Our calculation" is arithmetic on those figures. Sizes are in millimetres, L × W × H.

### ESP32-S3-DevKitC-1 v1.1 (Espressif's own board)

| Property | Value | Source |
| --- | --- | --- |
| USB sockets | **Two Micro-B sockets, not USB-C** | official [BD1], [BD4] |
| Board (PCB) | 62.74 × 25.40, corners 0.5 radius | official [BD2]; radius read off [BD3] |
| Antenna overhang | The module sticks out 6.3 past the end of the PCB (6.4 from the 62.74 mark) | official, read off [BD3] |
| USB overhang | Socket lips reach about 0.9 past the other end | official, read off [BD3] |
| Overall length, lip to antenna | about 70.0 | our calculation from [BD3] |
| Header rows | 22.86 apart, each 1.27 in from the long edge, 2 × 22 pins, 2.54 pitch | official [BD2] |
| Header position along the board | Pin 22 is 8.00 from the USB end. Pin 1 is about 1.6 from the antenna end | official [BD2]; pin 1 read off [BD3] |
| Header holes | 0.8 drill in Espressif's KiCad footprint | official [BD17] |
| Mounting holes | None drawn | official [BD2] |
| USB socket centres | 6.00 and 19.40 from the left edge, so ±6.70 from the centre line. UART left, USB right, antenna up | official, read off [BD3] |
| BOOT and RESET buttons | Centres (7.53, 13.96) and (17.91, 13.96) from the lower left corner, each 4.2 × 3.25 | official, read off [BD3] |
| RGB light | Centre (7.49, 29.08), 2.8 × 4.8, on GPIO 38 (GPIO 48 on v1.0) | official [BD1], [BD3] |
| Regulator | SGM2212-3.3, SOT-223, body about 6.4 × 6.7 at x 9.1–15.5, y 33.0–39.7 | official [BD3], [BD4] |
| Regulator limit | 800 mA, 2.7–20 V in, ±1 % at 25 °C | official [BD10], [BD11] |
| 5 V path | Each USB socket feeds the 5V rail through its own 1N5819HW diode | official [BD4] |
| Reset delay | EN has 10 kΩ and 1 µF | official [BD4] |
| USB-to-UART chip | CP2102N | official [BD4] |
| Pin map | J1 and J3 exactly as `ESP32_HEADERS` in `config.py` | official [BD1] |
| GPIO 35, 36, 37 | On the headers, but in use by the R8 module's memory: leave open | official [BD1] |

### Two-USB-C clones of the N16R8 class

| Property | Value | Source |
| --- | --- | --- |
| YD-ESP32-S3 (VCC-GND Studio), PCB | **57.15 × 27.94** | official drawing by the clone's maker [BD12] |
| YD, overall with antenna | 63.39 | official [BD12] |
| YD, header rows | **25.40 apart**, 1.27 in from the long edge | official [BD12] |
| YD, header position | First and last pins 1.91 from each end; 53.34 between them | official [BD12] |
| YD, USB-C centres | about ±6.0 from the centre line, front flush with the PCB end | official, read off [BD12] |
| YD, buttons and light | RST and BOOT are both right of centre, one above the other, about 33.5 and 28.2 from the USB end. RGB light about 5.1 left of centre and 18.4 from the USB end | official, read off [BD12] |
| YD, pin order | Same as DevKitC-1 on both sides | official [BD13] |
| YD, other parts | CH343P for UART, CJ6107A33GW regulator, WS2812B light on GPIO 48 through a solder jumper | official [BD13] |
| YD, 5 V pin | `5Vin` feeds the board through a diode. Bridging IN-OUT lets 5 V out as well | official [BD13] |
| "Classic" N16R8 board | 62.74 long, two USB-C | third-party [BD15] |
| osptek ESP32S3_DevKitc | 56.50 × 25.40, rows 22.86 apart, **one** USB-C | official for that board [BD15] |
| Waveshare ESP32-S3-DEV-KIT, PCB | **63.30 × 25.40 × 1.6**, corners 1.0 radius, four holes of Ø 2.0, 1.8 from both edges | official [BD76], [BD77] |
| Waveshare, header rows | 22.86 apart. Pin 1 is 4.91 from the antenna end, pin 22 5.05 from the USB end. Pins reach 8.5 below the board | official [BD76], [BD77] |
| Waveshare, module | Level with the end of the board: no overhang | official, read off [BD77] |
| Waveshare, USB | **One** USB-C on the centre line. A CH334F hub splits it to the ESP32-S3's own USB and a CH343P for UART. Lip about 0.5 past the end | official [BD78]; lip read off [BD77] |
| Waveshare, pin order | Same as DevKitC-1 on both sides | official [BD78] |
| Waveshare, 5 V pin | Joined to the 5 V rail, behind the socket's diode: it feeds 5 V out | official [BD78] |
| YD, which socket is which | With the antenna at the top, the ESP32-S3's own USB is on the **left** and the CH343P (marked COM) on the right: the other way round from the DevKitC-1 | official, read off [BD12] with [BD13] |

So "two USB-C, N16R8" does not fix a size. Lengths from 57.15 to 62.74, widths from 25.40 to 27.94 and rows of 22.86 or 25.40 all exist.

### ESP32-S3-WROOM-1 module (N16R8)

| Property | Value | Source |
| --- | --- | --- |
| Size | 18.0 ±0.2 × 25.5 ±0.2 × 3.1 ±0.15 | official [BD6] |
| Module PCB | 0.8 thick | official [BD6] |
| Metal can | 15.8 × 17.6, 1.05 from the lower edge and 1.0 from the sides | official [BD6] |
| Antenna area | Top 6.0, full width | official [BD6] |
| Edge pads | 40, at 1.27 pitch | official [BD6] |
| Antenna clearance on the base board | 15 or more on the open side; antenna best placed beyond the board edge | official [BD8] |
| Antenna clearance inside a housing | 15 or more in every direction | official [BD8] |
| Supply | 3.0–3.6 V, from a source of 0.5 A or more | official [BD6] |
| Current, radio off | About 33–108 mA at 240 MHz, by load. Eight-bit memory in the module may add to it | official [BD6], [BD7] |
| Current, Wi-Fi sending | 355 mA peak | official [BD6] |
| Air temperature | −40 to 65 °C for the R8 version | official [BD6] |
| Start-up (strapping) pins | GPIO 0, 3, 45, 46. GPIO 0 is pulled up, 45 and 46 down, 3 floats | official [BD6], [BD9] |
| Memory pins | Octal PSRAM takes GPIO 33–37 on the chip; only 35–37 reach the module's pads | official [BD6], [BD9] |
| CAD | Official STEP file of the module | official [BD17] |

### ESP32-S3 chip: limits that matter here

| Property | Value | Source |
| --- | --- | --- |
| Pin input, highest | VDD + 0.3 V | official [BD7] |
| Logic levels | High from 0.75 × VDD, low to 0.25 × VDD | official [BD7] |
| Pin current, typical at full drive | Source 40 mA, sink 28 mA | official [BD7] |
| Pin input current (digital test) | 50 nA at most, each way | official [BD7] |
| Pin capacitance | 2 pF typical | official [BD7] |
| SPI2 clock | Up to 80 MHz as master | official [BD7] |
| GPIO 4 | ADC1 channel 3 | official [BD1], [BD9] |
| ADC, highest attenuation | 0–2,900 mV usable, ±50 mV error after calibration | official [BD7], [BD9] |
| ADC, other ranges | 0–850, 0–1,100 and 0–1,600 mV (±5, ±6, ±10 mV) | official [BD9] |
| ADC speed | 100,000 samples per second at most | official [BD7] |
| ADC linearity | DNL ±4, INL ±8 counts, tested with 100 nF at the pin and Wi-Fi off | official [BD7] |
| ADC filter | Espressif asks for 0.1 µF from pin to ground | official [BD9] |
| **ADC pin at start-up** | **For the first 5 ms after EN rises, at every start, the pin must stay at or below 1.4 V, or above 2.0 V** | official [BD8], [BD9] |
| Date of that rule | Added in guideline v1.9, 27/11/2026 | official [BD8] |
| Errata | v1.4 lists nothing against ADC1 | official [BD19] |

### ADXL345 chip

| Property | Value | Source |
| --- | --- | --- |
| Package | 3.00 × 5.00 × 0.95 (1.00 max), 14 pads at 0.80, 30 mg | official [BD20] |
| Axes | +X runs along the 5 mm side, towards the pin 1 and pin 14 end. +Z comes out of the top | official [BD20] |
| Supply | 2.0–3.6 V; I/O 1.7 V up to the supply; 3.9 V absolute maximum | official [BD20] |
| Current | 140 µA typical at 3,200 Hz (90 µA at 1,600 Hz), at 2.5 V | official [BD20] |
| Data rate and bandwidth | 0.1–3,200 Hz; −3 dB at half the data rate, so 1,600 Hz | official [BD20] |
| Scale, Full-Resolution | 3.9 mg per count (3.5–4.3), 13 bit at ±16 g | official [BD20] |
| Bit 0 at 3,200 and 1,600 Hz | Always 0 in Full-Resolution, so the real step is 7.8 mg | official [BD20] |
| Noise density | 290 µg/√Hz on X and Y, 430 µg/√Hz on Z | official [BD20] |
| Noise at 100 Hz rate | 0.75 count RMS on X and Y, 1.1 on Z; grows by √2 per doubling of rate | official [BD20] |
| Noise at 3,200 Hz | about 17 mg RMS on X and Y, 24 mg on Z | our calculation from [BD20] |
| SPI | Mode 3, 5 MHz at most with 100 pF; 2 MHz or more advised at 3,200 and 1,600 Hz | official [BD20] |
| FIFO reads above 1.6 MHz | Raise CS between reads, to give 5 µs in total | official [BD20] |
| Logic input levels | High from 0.7 × I/O supply, low to 0.3 × | official [BD20] |
| Decoupling | 1 µF and 0.1 µF close to the pins; 10 µF may lower noise | official [BD20] |
| Shock survival | 10,000 g | official [BD20] |
| Sensor's own resonance | 5.5 kHz, one figure for all axes. Not in the datasheet | Analog Devices forum FAQ, search result only [BD33] |
| Mounting advice | Put it near a hard mounting point. An unsupported board area adds large false readings. More mounting points or a thicker board help | official [BD20] |

### Adafruit 1231 breakout (ADXL345)

Three layouts exist. Shops may still hold old stock under the same number.

| Property | Current, STEMMA QT (since 23/03/2022) | Older, 9-pin | Source |
| --- | --- | --- | --- |
| Board | **25.40 × 17.78** | 24.13 × 19.05 (an earlier layout: 25.40 × 20.32) | official [BD24], [BD25], [BD26] |
| Mounting holes | Four, 2.5 wide, 20.32 × 12.70 apart, 2.54 in from the edges | Two, 2.5 wide, 19.05 apart | official [BD24] |
| Pins | **Two rows.** Lower: VIN, 3Vo, GND, SCL, SDA, INT1. Upper: GND, INT2, SDO, CS | One row: VIN, 3V3, GND, CS, INT1, INT2, SDO, SDA, SCL | official [BD24] |
| Row position | Rows 12.70 apart, 2.54 in from the long edges, first pins 6.35 and 8.89 from the left | 2.54 in from the lower edge, first pin 2.16 from the left | official [BD24] |
| Chip centre from lower left | (12.70, 8.64), nearly the middle | (12.45, 12.83), 3.3 above the middle | official [BD24] |
| Printed axes | **X along the long side, parallel to the pin rows**; Y across, away from the VIN row | The same | official [BD25], [BD26] |
| Height | PCB 1.57; 2.97 without and 4.53 with the STEMMA sockets | 3.14 overall | sibling board's CAD [BD27]; third-party [BD30] |
| Weight | not found | 1.27 g without pins | third-party, search result only [BD30] |

| Property, both layouts | Value | Source |
| --- | --- | --- |
| Regulator | AP2112K-3.3 as drawn. Since 13/06/2022 another part may be fitted, good for 100 mA or more | official [BD21], [BD24] |
| Level shifting | SCL and SDA pass through BSS138 transistors with 10 kΩ pull-ups. CS passes through a 1N4148 with a 10 kΩ pull-up. SDO is direct, with 10 kΩ to ground | official [BD24] |
| SPI support | Adafruit does not actively support SPI on this board, and says not all SPI pins are 5 V safe | official [BD22] |
| Speed of the same shifter circuit | Adafruit sells the same circuit (BSS138, 10 kΩ) for SPI **below 2 MHz** | official, other product [BD29] |
| CAD | Eagle files, no 3D file of its own. The ADXL343 board (4097) has the same outline and an official STEP | official [BD24], [BD27] |

**SparkFun SEN-09836**, a simpler ADXL345 board: 20.32 × 15.24, one row of eight pins (GND, VCC, CS, INT1, INT2, SDO, SDA, SCL), two 3.3 holes 15.24 apart, X along the long side. Every signal goes straight to the chip: no regulator and no level shifter in its design file, so 3.6 V is the limit. Listed as in stock. Official [BD31], [BD32].

### LIS3DH chip

| Property | Value | Source |
| --- | --- | --- |
| Package | 3 × 3 × 1 max, 16 pads | official [BD34] |
| Supply | 1.71–3.6 V; 4.8 V absolute maximum | official [BD34] |
| Data rate | 1,344 Hz is the fastest in 12-bit; 5,376 Hz is 8-bit only | official [BD34] |
| Bandwidth | Data rate ÷ 9 in 12-bit mode, so 149 Hz; ÷ 2 in the 10-bit and 8-bit modes | official [BD34], [BD35] |
| Why ÷ 9 | An internal filter, active only in 12-bit mode | official, ST employee's reply [BD41] |
| Seen in use | Agreed with a piezo sensor below about 40 Hz and read clearly low at 80–100 Hz | measured by a user, no method given [BD42] |
| Scale, 12-bit | 1, 2, 4, 12 mg per count at ±2, 4, 8, 16 g | official [BD34] |
| Noise density | 220 µg/√Hz at ±2 g, 12-bit, above 1,300 Hz | official [BD34] |
| Current at 1,344 Hz, 12-bit | 185 µA | official [BD34] |
| SPI | 10 MHz at most | official [BD34] |
| Shock survival | 10,000 g for 0.2 ms | official [BD34] |

### Adafruit 2809 breakout (LIS3DH)

| Property | Current, STEMMA QT (since 21/08/2020) | Older | Source |
| --- | --- | --- | --- |
| Board | **25.40 × 17.78** | 20.32 × 20.32 | official [BD38], [BD40] |
| Holes | Four, 2.5 wide, 20.32 × 12.70 apart | Two, 2.5 wide, 15.24 apart | official [BD38] |
| Pins | Two rows of six, 12.70 apart. One: VIN, 3Vo, GND, SCL, SDA, INT1. Other: CS, SDO, A1, A2, A3, I2 | One row of eight, plus three for A1–A3 | official [BD38] |
| Printed axes | X along the long side | not checked | official [BD40] |
| Height | 4.53 overall, PCB 1.57 | 2.6 listed | official CAD [BD39]; third-party, search result only [BD43] |
| Weight | 1.5 g (page does not say which layout) | 1.5 g | official [BD36] |
| Level shifting, regulator | The same circuit as the current 1231; 100 mA from 3Vo | — | official [BD37], [BD38] |
| CAD | Official STEP, STL and Fusion files | — | official [BD39] |

### MPU-6500 chip

| Property | Value | Source |
| --- | --- | --- |
| Package | 3.00 × 3.00 × 0.90, 24 pads | official [BD44] |
| Supply | 1.71–3.45 V; 4 V absolute maximum | official [BD44] |
| Accelerometer rate | 4–4,000 Hz in low-noise mode | official [BD44] |
| Scale | 16 bit; 8,192 counts per g at ±4 g, or 0.122 mg | official [BD44] |
| Noise density | 300 µg/√Hz typical | official [BD44] |
| Bandwidth with the filter bypassed | 1.13 kHz, 0.75 ms delay, 4 kHz rate | official, but for the sibling MPU-9255 [BD45] |
| SPI | 1 MHz for all registers; 20 MHz only for reading sensor and interrupt registers | official [BD44] |
| Current, accelerometer only | 450 µA at 4 kHz | official [BD44] |
| Status | Not recommended for new designs | official, search result only [BD46] |
| Breakout | No well-documented one. The common module has VCC, GND, SCL, SDA, EDA, ECL, AD0, INT, NCS, FSYNC | third-party [BD47] |

### Piezo disc, Murata 7BB-27-4

| Property | Value | Source |
| --- | --- | --- |
| Brass plate | 27.0 wide, 0.30 thick | official [BD48] |
| Ceramic | 19.7 wide | official [BD48] |
| Silver electrode | 18.2 wide | official [BD48] |
| Total thickness | 0.54 | official [BD48] |
| Resonance (free disc) | 4.6 ±0.5 kHz, 200 Ω at most | official [BD48] |
| Capacitance | 20 nF ±30 % at 1 kHz, so 14–26 nF | official [BD48] |
| Weight | 2.26 g, for the 7BB-27-4CL0 with leads | official, sibling [BD50] |
| **Availability** | **Withdrawn. Last orders 31/03/2026, last shipments 31/03/2027** | official notice, distributor's copy [BD49] |
| Load on it | Pressing the middle may crack the ceramic. Load only the edge if it is held by the edge | official [BD48] |
| Touching | Not with bare hands: the electrode may corrode | official [BD48] |
| **DC voltage** | **Strictly avoid it for long periods: silver can migrate** | official [BD48] |
| Spikes | Force, a drop, a shock or a temperature change can make a surge; protect the circuit | official [BD48] |
| Leads | Do not pull or bend them. Ask Murata before soldering the bare disc | official [BD48], [BD51] |

**A documented stand-in: PUI Audio AB2746B.** Brass 27.0 ±0.1 × 0.25 ±0.02, ceramic 20.0 ±0.3, total 0.51 ±0.07, 4.6 ±0.5 kHz, 250 Ω at most, 16 nF ±30 %, 20 V peak to peak at most. Official drawing [BD52].

### Diodes

| Property | 1N4148 | 1N5819 | BAT54S | BAV199 |
| --- | --- | --- | --- | --- |
| Package | DO-35 glass | DO-41 | SOT-23, two in series | SOT-23, two in series |
| Body | 3.4 max × 1.5–1.75 | 4.1–5.2 × 2.0–2.7 | 2.90 × 1.30 × 1.00 | SOT-23 |
| Lead or pitch | 0.55 max | 0.71–0.86 | 1.90 pitch | 1.90 pitch |
| Reverse limit | 75 V | 40 V | 30 V | 70 V |
| Forward drop | 1 V max at 10 mA | about 0.25 V at 10 mA, read off | 0.35 V typical, 0.40 V max at 10 mA | 1.0 V max at 10 mA |
| Leakage limit, 25 °C | 25 nA at 20 V | 0.5 mA (ST) or 1 mA (onsemi, Diodes) at 40 V | 2 µA at 25 V | 5 nA at 70 V |
| **Typical leakage near 2 V, 25 °C, read off** | not given | **about 1.6 µA (ST), about 35 µA (onsemi)** | **about 0.03 µA** | about 0.02 nA |
| Warm | 50 µA max at 20 V, 150 °C | about 0.28 mA at 75 °C (onsemi); 0.3 mA at 100 °C (ST), read off | about 0.25 µA at 55 °C, read off | 80 nA max at 70 V, 150 °C |
| Capacitance | 4 pF max | about 150 pF near 2 V, read off | 10 pF max at 1 V | 2 pF max |
| Source, all official | [BD53] | [BD55], [BD56], [BD57] | [BD58], [BD59] | [BD60], [BD61] |

### Bourns MF-R005 and MF-R010 resettable fuses

| Property | MF-R005 | MF-R010 | Source |
| --- | --- | --- | --- |
| Hold / trip current, 23 °C | 50 / 100 mA | 100 / 200 mA | official [BD62] |
| Hold / trip current, 40 °C | 40 / 80 mA | 80 / 160 mA | official [BD62] |
| Resistance, new | 7.3–11.1 Ω | 2.5–4.5 Ω | official [BD62] |
| Resistance one hour after a trip | 22 Ω max | 7.5 Ω max | official [BD62] |
| Time to trip, guaranteed | 5.0 s max **at 0.5 A** | 4.0 s max at 0.5 A | official [BD62] |
| Time to trip, typical | About 8 s at 0.3 A, 2 s at 0.45 A. The curve starts near 0.16 A, at over 1,000 s | slightly slower | official, read off [BD62] |
| Voltage limit | 60 V | 60 V | official [BD62] |
| Width × height × thickness, max | 8.0 × 8.3 × 3.1 | 7.4 × **12.7** × 3.1 | official [BD62] |
| Leads | 5.1 ±0.7 pitch, 0.405 wide, 7.6 min long | 5.1 ±0.7 pitch, 0.51 wide | official [BD62] |

### Hi-Z buffer op-amps

All three are single-supply CMOS with rail-to-rail input and output, and run from 3.3 V.

| Property | MCP6001 / 6002 | TLV2371 / 2372 | OPA340 / OPA2340 |
| --- | --- | --- | --- |
| Supply | 1.8–6.0 V | 2.7–16 V | 2.7–5.0 V (works at 2.5–5.5 V) |
| Input current | ±1 pA typical | 1 pA typical, 60 pA max | ±0.2 pA typical, ±10 pA max |
| Bandwidth | 1 MHz | 3 MHz (2.4 MHz at 2.7 V) | 5.5 MHz |
| Noise at 1 kHz | 28 nV/√Hz | 39 nV/√Hz | 25 nV/√Hz |
| Supply current, each | 100 µA | 550 µA | 750 µA |
| Offset, max | ±4.5 mV | ±4.5 mV | not noted |
| Input range | 0.3 V past each rail | rail to rail | 0.3 V past each rail |
| Through-hole dual | not checked | PDIP-8 | PDIP-8 |
| Source, official | [BD63] | [BD64] | [BD65] |

Any of the three suits a 1 MΩ piezo load: 1 pA through 1 MΩ is 1 µV.

## Details: small parts, leads and materials

Collected on 30/12/2026. Group: everything that is not an audio box, a board, a sensor or a chip.

**How to read the marks**

- **O** = official: the maker's own page, data sheet or drawing. "O, copy" means the maker's own document, read from another site.
- **T** = third-party: a shop, a distributor or a technical site.
- **M** = measured by a reviewer.
- **C** = our own calculation from the sources named.
- **Example** = one documented model, chosen to stand in for a generic part. Another brand will differ.
- Maker's figures for foam, tape and filament are "typical", not guaranteed.

### Drawings good enough for a 3D rebuild

| Part | What there is | Source |
| --- | --- | --- |
| JST XH, 2-, 4- and 6-way | Fully dimensioned drawing of housing, header, contact, holes and the joined pair (O, copy). Free STEP model in the KiCad library (T) | [SM21] [SM22] [SM25] |
| 12 mm switch, Omron B3F-4050/4055 | Fully dimensioned drawing with holes (O) | [SM7] |
| 12 mm key top, Omron B32-13x0 | Fully dimensioned drawing with panel hole (O, copy) | [SM8] |
| 8 mm silent switch, Adafruit 3101 | Fully dimensioned drawing with holes (O of the seller) | [SM10] |
| 3 mm green LED, Kingbright WP710A10GD | Fully dimensioned drawing (O) | [SM6] |
| 1/4 W resistor, Yageo MFR-25 | Length, diameter, lead (O) | [SM2] |
| 1 µF film capacitor, WIMA MKS 2 | Box, pitch, pin (O) | [SM1] |
| 100 nF and 10 µF ceramic | Maximum outline, pitch, lead (O) | [SM4] [SM5] |
| 3.5 mm board socket, Same Sky SJ1-352xN and SJ1-353xNG | Fully dimensioned drawing, holes, link to a 3D model (O) | [SM30] [SM31] |
| 3.5 mm panel socket, Same Sky MJ-3502 | Fully dimensioned drawing, nut, link to a 3D model (O) | [SM32] |
| 3.5 mm plug, REAN NYS231 | Outline drawing; DXF and STEP offered (O) | [SM26] [SM27] |
| 3.5 mm screw-terminal plug, Adafruit 2790 | Dimensioned drawing (O of the seller) | [SM29] |
| 6.35 mm plug, Neutrik NP2X | Outline drawing; DXF offered (O) | [SM33] [SM34] |
| RCA plug, REAN NYS352 | Outline drawing; DXF and STEP offered (O) | [SM36] [SM37] |
| Nylon M3 screws | Head table (O of the seller); one pan-head drawing (T) | [SM67] [SM68] |

The DXF, STEP and linked 3D files were seen listed. They were not opened.

### Resistors, 1/4 W (R1, R5 to R15 and others)

Example: Yageo MFR-25, metal film. Second example, for noise: Vishay MBB 0207.

| Property | Value | Source |
| --- | --- | --- |
| Body, MFR-25 | 6.3 ± 0.5 mm long, Ø 2.4 ± 0.2 mm (O) | [SM2] |
| Lead, MFR-25 | Ø 0.55 ± 0.05 mm, 28 ± 2 mm long each side (O) | [SM2] |
| Power | 1/4 W at 70 °C, falling to zero at 155 °C (O) | [SM2] |
| Working voltage | 250 V (O) | [SM2] |
| Tolerances sold | ± 0.5, 1, 2 and 5 % (O) | [SM2] |
| Temperature drift | ± 50 or ± 100 ppm/°C (O) | [SM2] |
| Range | 1 Ω to 4.7 MΩ (O) | [SM2] |
| Smaller 1/4 W type, MFR25S | 3.4 × Ø 1.9 mm, lead Ø 0.45 mm. Easy to buy by mistake (O) | [SM2] |
| MBB 0207 body | 6.5 mm at most, Ø 2.5 mm at most, lead Ø 0.6 mm, 220 mg (O) | [SM3] |
| MBB 0207 current noise | About 0.025 µV per volt up to 10 kΩ, about 0.4 µV per volt at 1 MΩ. Read off a graph (O) | [SM3] |

Noise only matters at the 1 MΩ parts beside the piezo (R1 and the Path C pair). Metal film is already the quiet kind.

### C1, 1 µF film capacitor (WIMA MKS 2)

| Property | Value | Source |
| --- | --- | --- |
| Type | Metallised polyester (PET), red box (O) | [SM1] |
| 63 V DC / 40 V AC | 5 wide × 10 high × 7.2 long, mm. Part MKS2C041001F00 (O) | [SM1] |
| 100 V DC / 63 V AC | 7.2 × 13 × 7.2 mm. Part MKS2D041001K00 (O) | [SM1] |
| 250 V DC / 160 V AC | 11 × 18 × 7.2 mm. Part MKS2F041001O00 (O) | [SM1] |
| 400 V and 630 V | Not made in 1 µF (O) | [SM1] |
| Pin pitch | 5 ± 0.5 mm (O) | [SM1] |
| Pin | Ø 0.5 mm, 6 mm long, up to 2 mm shorter (O) | [SM1] |
| Tolerances sold | ± 5, 10 and 20 % (O) | [SM1] |
| Working temperature | −55 to +125 °C (O) | [SM1] |
| Sheet date | 03/2026 (O) | [SM1] |

Only the 63 V part fits the size we draw.

### C2, 10 µF ceramic

Example: KEMET C324C106K3R5TA.

| Property | Value | Source |
| --- | --- | --- |
| Rating | 10 µF ± 10 %, 25 V DC, X7R (O, copy) | [SM5] |
| Outline, at most | 5.08 long × 5.84 high × 4.07 thick, mm (O, copy) | [SM5] |
| Lead pitch | 2.54 ± 0.78 mm (O, copy) | [SM5] |
| Lead | Ø 0.51 mm, 7 mm or longer (O, copy) | [SM5] |

### C3, 100 nF ceramic

Example: Vishay K series, size 15, X7R, 50 V. K104K15X7RF5TL2 has 2.5 mm pitch; ending H5 has 5 mm.

| Property | Value | Source |
| --- | --- | --- |
| Outline, at most | 4.0 wide × 4.0 high × 2.6 thick, mm (O) | [SM4] |
| Height of body above the board, at most | 1.6 mm (straight leads), 2.6 mm (H5 bent leads) (O) | [SM4] |
| Lead pitch | 2.5 or 5.0, ± 0.8 mm (O) | [SM4] |
| Lead | Ø 0.50 ± 0.05 mm (O) | [SM4] |
| Colour | Black epoxy (O) | [SM4] |

### LED, 3 mm green

Example: Kingbright WP710A10GD.

| Property | Value | Source |
| --- | --- | --- |
| Dome | Ø 2.9 mm (O) | [SM6] |
| Flange | Ø 3.2 mm, 1 mm thick (O) | [SM6] |
| Height, flange to tip | 4.6 ± 0.3 mm; 5.4 ± 0.5 mm with the epoxy round the leads (O) | [SM6] |
| Leads | 0.5 mm square, 27 mm or longer, 2.54 mm apart. Cathode 1.5 mm shorter (O) | [SM6] |
| Voltage | 2.0 V typical, 2.4 V at most, at 10 mA (O) | [SM6] |
| Largest steady current | 25 mA (O) | [SM6] |
| Light | 568 nm, 25 mcd at 10 mA, 50° wide (O) | [SM6] |

### Tactile switch, 12 mm, with cap

Our size matches a clicking switch. No 12 mm silent switch with a full, readable data sheet was found.

**Omron B3F-4050 / 4055** (not silent: use for the size only)

| Property | Value | Source |
| --- | --- | --- |
| Body | 12 × 12 ± 0.2 mm (O) | [SM7] |
| Height to the top of the plunger | 7.3 ± 0.2 mm; body and dome 4.3 mm (O) | [SM7] |
| Plunger | 3.8 mm square, 1.8 mm tall, on a Ø 7.1 mm button (O) | [SM7] |
| Pins | Four, on 12.5 × 5.0 mm. Holes Ø 1.2 mm (O) | [SM7] |
| Two plastic pegs | Ø 1.6 mm, 9 mm apart. Holes Ø 1.8 mm (O) | [SM7] |
| Width over the pins | 13.8 ± 0.5 mm (O) | [SM7] |
| Force | 1.27 N (4050) or 2.55 N (4055) (O) | [SM7] |
| Travel to contact | 0.3 mm, + 0.2 / − 0.1 (O) | [SM7] |
| Mass | About 0.85 g (O) | [SM7] |
| Life | 3 million (4050), 1 million (4055) presses (O) | [SM7] |

The two pegs need holes of their own. Plain perfboard has none in those places: cut the pegs off.

**Omron B32-13x0 cap** (B32-1300 light grey, 1310 black, 1350 green)

| Property | Value | Source |
| --- | --- | --- |
| Size | 12 × 12 ± 0.15 mm, 5.5 mm tall (O, copy) | [SM8] |
| Top above the circuit board | 10.0 ± 0.2 mm (O, copy) | [SM8] |
| Hole in a panel | 12.2 mm square, + 0.05 / − 0 (O, copy) | [SM8] |
| Rise above the panel | 1 to 2 mm (O, copy) | [SM8] |

**Quieter choices**

| Model | Known | Not known | Source |
| --- | --- | --- | --- |
| Adafruit 3101, sold as "silent" | 7.8 × 7.8 × 5.5 mm (3 mm body), silicone cap Ø 3.5 mm, pins 8.0 × 4.5 mm, 120 ± 40 gf, 12 V 50 mA, 50,000 presses. Contact up to 200 Ω: harmless with our 1 kΩ in series | Loudness | [SM9] [SM10] |
| C&K SFS, "soft sound" | 12 × 12 mm, 360, 680 or 970 gf, 300,000 presses, made for holes and for surface (T) | Loudness and the full drawing. It is soft, not silent | [SM11] |
| RUCOE 12 × 12 "silent" | 12 × 12 mm, two pins, no audible click (seller's words) | Height, force, travel, loudness, drawing | [SM13] |

### Mini breadboard, 170 points

| Property | Value | Source |
| --- | --- | --- |
| RS PRO 303-732 | 47.2 × 35.2 × 8 mm, each ± 1 mm (O of the seller) | [SM14] |
| Pololu 1490 | 47 × 35 mm, 14 g, 17 rows, sticky back, two holes (T) | [SM15] |
| SparkFun 12043 | 47 × 35 × 10 mm, sticky back, two M2 holes (T) | [SM16] |

Height runs from 8 to 10 mm between brands.

### Breadboard, 830 points

Example: BusBoard BB830.

| Property | Value | Source |
| --- | --- | --- |
| Size | 165.1 × 54.6 × 8.5 mm (O) | [SM17] [SM19] |
| Layout | 630 points in the middle, two strips of 100 (O) | [SM18] |
| Contacts | Phosphor bronze, nickel plated, 50,000 insertions (O) | [SM18] |
| Rating | 36 V, 2 A (O) | [SM18] |
| Wire it accepts | 21 to 26 AWG, 0.4 to 0.7 mm thick (O) | [SM18] |

Stranded 28 to 30 AWG wire is thinner than this board accepts. It needs a tinned end, or a pin.

### Perfboard, 2.54 mm pitch

Example: DKS-SOLDERBREAD-02 (breadboard pattern).

| Property | Value | Source |
| --- | --- | --- |
| Pitch | 2.54 mm (O) | [SM20] |
| Holes | Ø 1.0 mm, plated through (O) | [SM20] |
| Thickness | 1.6 mm, FR4 (O) | [SM20] |
| Size of this model | 48.3 × 50.8 mm (O) | [SM20] |

### JST XH plugs and sockets

| Property | Value | Source |
| --- | --- | --- |
| Pitch | 2.5 mm (O, copy) | [SM21] [SM22] |
| Rating | 3 A with 22 AWG wire, 250 V. Less with thinner wire; no figure given (O, copy) | [SM21] |
| Contact resistance | 10 mΩ at most new, 20 mΩ after ageing (O, copy) | [SM21] |
| Temperature | −25 to +85 °C (O, copy) | [SM21] |
| Wire range of the family | 30 to 22 AWG (O, copy) | [SM21] |
| Contact SXH-001T-P0.6 | 28 to 22 AWG, insulation Ø 0.9 to 1.9 mm (O, copy) | [SM21] |
| Contact SXH-002T-P0.6 | 30 to 26 AWG, insulation Ø 0.9 to 1.3 mm (O, copy) | [SM21] |
| Contact length | 6.5 mm (O, copy) | [SM21] |
| Housing width, XHP-2 / 4 / 6 | 7.3 / 12.3 / 17.3 mm overall; 5.7 / 10.7 / 15.7 mm body (O, copy) | [SM21] |
| Housing length along the wires | 7.75 mm (O, copy) | [SM21] |
| Housing thickness | 5.7 mm (O, copy) | [SM21] |
| Side-entry header width, S2B / S4B / S6B-XH-A | 7.4 / 12.4 / 17.4 mm (O, copy) | [SM21] |
| Side-entry header, front to back | 11.5 mm (O, copy) | [SM21] |
| Side-entry header height | 6.1 mm above the board, pins 3.4 mm below (O, copy) | [SM21] |
| Pins behind the front face | 9.2 mm (S6B-XH-A) or 7.6 mm (S6B-XH-A-1) (O, copy) | [SM21] |
| Outer pin to the end of the header | 2.45 mm (O, copy) | [SM21] |
| Pin | 0.64 mm square. Holes Ø 0.9 mm, or 1.0 mm for the 2-way top-entry type (O, copy) | [SM21] |
| **Joined length, side entry** | **14.3 mm**, without the wires (O, copy) | [SM21] [SM22] |
| Material | Housing PA 6, header PA 66, both natural white (O, copy) | [SM21] |

### 3.5 mm plug

**REAN NYS231, stereo**

| Property | Value | Source |
| --- | --- | --- |
| Overall length | 41.75 mm, given for reference (O) | [SM27] |
| Handle | Ø 9.2 mm (O) | [SM27] |
| Cable | Ø 4.5 mm at most (O) | [SM26] |
| Length outside the socket | About 28 mm: 41.75 less a 14 mm finger (C) | [SM27] [SM30] |
| Life | More than 5,000 insertions (O) | [SM26] |
| Push and pull | 5 to 40 N (O) | [SM26] |

**Screw-terminal plug, Adafruit 2790** (stands in for the VELD023 type)

| Property | Value | Source |
| --- | --- | --- |
| Overall length | 42.4 mm on the drawing, 42.2 mm on the page (O) | [SM28] [SM29] |
| Body | 19 × 12.8 mm, 10 mm deep, then a 12 mm taper (O) | [SM29] |
| Terminal block | 15 × 10 mm, 5 mm pitch, 6 mm proud (O) | [SM29] |
| Finger | Ø 3.5 mm; 10 mm sleeve part plus 4.2 mm tip (O) | [SM29] |
| Marks | L, R and ground (O) | [SM29] |
| Wire | 26 to 16 AWG (O) | [SM28] |
| Mass | 8.5 g (O) | [SM28] |

### 3.5 mm sockets

**For perfboard: Same Sky SJ1-3523N, stereo**

| Property | Value | Source |
| --- | --- | --- |
| Body | 12.0 wide × 11.0 deep × 5.0 high, mm (O) | [SM30] |
| Nose | Ø 6.0 mm, 3.3 mm forward (O) | [SM30] |
| Hole | Ø 3.6 mm, centre 2.5 mm above the board (O) | [SM30] |
| Pins | 1.0 mm wide, 3 mm long. Rows 3.5 and 8.5 mm behind the nose; tip and ring 10.0 mm apart (O) | [SM30] |
| Contacts | 1 sleeve, 2 tip, 3 ring (O) | [SM30] |

The pins are within about 0.2 mm of the 2.54 mm grid, but the maker asks for 1.2 to 1.5 mm holes. In 1.0 mm perfboard holes they are tight: open the holes a little.

**Taller choice: Same Sky SJ1-3533NG, stereo.** Body 8.2 × 14.0 × 12.5 mm, nose Ø 6.0 × 4.0 mm, hole centre 7.0 mm up. Its pins are up to 1.5 mm wide, so it does not suit perfboard (O) [SM31].

**For a panel: Same Sky MJ-3502, mono, with switch**

| Property | Value | Source |
| --- | --- | --- |
| Body | 7.6 wide × 13.5 deep × 11.3 high, mm (O) | [SM32] |
| Thread | M6 × 0.5, 4 mm of thread on a 5 mm nose (O) | [SM32] |
| Collar behind the thread | Ø 7.0 mm (O) | [SM32] |
| Nut | Ø 8.0 mm (O) | [SM32] |
| Hole centre | 6.9 mm above the pin side (O) | [SM32] |
| Pins | 4 mm long, 1.2, 6.6 and 12.3 mm behind the front (O) | [SM32] |

### 6.35 mm mono plug

Example: Neutrik NP2X.

| Property | Value | Source |
| --- | --- | --- |
| Overall length | 92 mm or a little more: it depends on the cable (O) | [SM34] |
| Handle | Ø 14.5 mm (O) | [SM34] |
| Finger | Ø 6.29 mm (O) | [SM34] |
| Length outside the socket | About 60 mm, scaled from the drawing (C) | [SM34] |
| Cable | Ø 4 to 7 mm (O) | [SM33] [SM35] |
| Wire | 1 mm² or 18 AWG at most (O) | [SM35] |

A thin 3 mm cable is below its 4 mm grip. Build the handle up with heat-shrink, or choose another plug.

### RCA plug

Example: REAN NYS352.

| Property | Value | Source |
| --- | --- | --- |
| Overall length | 43.3 mm, given for reference (O) | [SM37] |
| Handle | Ø 11.3 ± 0.2 mm (O) | [SM37] |
| Centre pin | Ø 3.2 ± 0.1 mm, 8.2 mm beyond the outer ring (O) | [SM37] |
| Length outside the socket | About 35 mm (C) | [SM37] |
| Cable | Opening Ø 7.2 mm (O) | [SM37] |
| Push and pull | 5 to 20 N (O) | [SM36] |

### Silicone hook-up wire

| Wire | Outside | Other | Source |
| --- | --- | --- | --- |
| 30 AWG, Adafruit 2051 | Ø 0.8 mm | 331 Ω/km, 600 V, −60 to +200 °C (O of the seller) | [SM39] |
| 28 AWG, five-spool set | Ø 1.3 mm, wall 0.3 mm | Tinned copper, −60 to +200 °C (T) | [SM41] |
| 26 AWG, Adafruit 3927, four in a ribbon | Ø 1.5 ± 0.1 mm each | 123 Ω/km, 600 V (O of the seller) | [SM40] |

### Thin shielded audio cable

| Property | Mogami W2330 | Mogami W2368 | Source |
| --- | --- | --- | --- |
| Outside | Ø 3.0 mm | Ø 2.0 mm | [SM42] (O, copy) |
| Core | 16 strands of 0.08 mm, 0.08 mm² | the same | [SM42] |
| Capacitance | 115 pF/m | 350 pF/m | [SM42] |
| **Noise when it is moved**, into 50 kΩ, maker's own test | 30 mV at most | 1 V at most | [SM42] |
| Jacket | Flexible PVC | Flexible PVC | [SM42] |

W2330 is the better pick for the piezo. The thinner one makes far more noise of its own when it is touched.

### Soft 4-core cable for the button pod

| Property | Value | Source |
| --- | --- | --- |
| LAPP UNITRONIC LiYY 4 × 0.14 mm² | Ø 3.6 mm, PVC, article 0028204 (O, copy) | [SM43] [SM44] |
| Tightest bend, fixed | 4 × diameter, so 14.4 mm (O, copy; sum C) | [SM44] |
| Tightest bend, moved now and then | 10 × diameter, so 36 mm (O, copy; sum C) | [SM44] |
| Softer choice | Four-wire silicone ribbon, 26 AWG. See above | [SM40] |

### Foam for the pads and bumpers

**Two different figures share the unit kPa.**

- Our `16–32 kPa` is the foam's **stiffness (Young's modulus)** while it carries the phone.
- A shop's figure, "compression hardness" or CV40, is the **pressure that squashes it by 40 %**, on the fourth squeeze (ISO 3386-1). It is a much smaller number for the same foam.

| Property | Value | Source |
| --- | --- | --- |
| Flex2000 E 2032, polyether | 18 to 21 kg/m³, CV40 2.7 to 3.7 kPa, compression set below 5 % (O, copy) | [SM45] |
| Softpur, light grey | 26 ± 2.6 kg/m³, CV40 4 ± 0.5 kPa, 180 ± 20 N by ISO 2439 (O, copy) | [SM46] |
| Saarschaum K 3045 | 27 to 31 kg/m³, CV40 4.4 kPa ± 15 %, 190 N ± 15 % (O) | [SM47] |
| "Soft and hypersoft" foams in general | 23 to 40 kg/m³, hardness 1 to 2 kPa, method not named (T) | [SM48] |
| Nevotex Vega 70 N, hypersoft | 45 kg/m³, sold 20 and 30 mm thick, compression set 4.8 %. The "70 N" is only in the name (T) | [SM49] |
| Behaviour | Close to linear up to about 5 % squeeze, then the cells buckle and it gives way more easily (T, tested) | [SM51] |
| Behaviour, measured on one PUR foam at 10 Hz | Stiffness fell from about 1.9 MPa at 1 % squeeze to 0.6 MPa at 20 %. A firmer foam than ours; the shape is what matters (O of the test maker) | [SM50] |

**What to ask a shop for: CV40 of about 3 to 4 kPa** (C). How that was worked out:

1. Phone and sensors weigh 0.209 kg on 1,400 mm² of pads: 1.46 kPa.
2. The curve in [SM50] was scaled to foams of different CV40.
3. Results at 1.46 kPa:

| CV40 on the data sheet | Sink of a 15 mm pad | Stiffness at that point | In our 16–32 kPa? |
| --- | --- | --- | --- |
| 1.5 kPa | 5.8 mm | 8 kPa | No: too soft |
| 2 kPa | 3.8 mm | 8 kPa | No: too soft |
| 2.9 kPa | 1.4 mm | 16 kPa | Yes |
| 3.7 kPa | 0.8 mm | 28 kPa | Yes |
| 4.5 kPa | 0.5 mm | 41 kPa | No: a little firm |
| 6 kPa | 0.3 mm | 68 kPa | No: too firm |

This is one foam's curve, read off a graph. It is a guide for shopping, not proof. Test the real foam.

### Acoustic foam, 20 to 30 mm (Mode 1)

| Property | Value | Source |
| --- | --- | --- |
| Veenendaal HiLo-F, polyether, flame-retardant | 17 ± 1 kg/m³, CV40 4.0 ± 0.7 kPa, anthracite (O, copy) | [SM52] |
| Advanced Acoustics Tegular | Open-cell polyurethane, 30 kg/m³, 25 mm at the base of the 75 mm tile (O, copy) | [SM54] |
| Basotect G+, melamine, a firmer choice | 9 ± 1.5 kg/m³, above 9 kPa at 40 % (O, copy) | [SM53] |

### Sensor tape: 3M 9425 and others

| Property | Value | Source |
| --- | --- | --- |
| Thickness without liner | 0.15 mm (0.0058 in) (O, copy) | [SM55] |
| Carrier | 0.036 mm UPVC film, clear (O, copy) | [SM55] |
| **Liner side (outside of the roll)** | Medium tack, adhesive 1050: 13 N per 100 mm on steel (O, copy) | [SM55] |
| **Open side (inside of the roll)** | High tack, "permanent", adhesive 420: 49 N per 100 mm on steel (O, copy) | [SM55] |
| Heat limit | 52 °C (O, copy) | [SM55] |
| Put it on at | 0 °C or warmer; 21 to 38 °C is ideal (O, copy) | [SM55] |
| Clean first with | Isopropyl alcohol (O, copy) | [SM55] |
| 9425HT | 0.13 mm, PET carrier, 121 °C, same grip (O, copy) | [SM55] |
| 3M 665 | 0.089 mm, medium tack on both sides, 25 and 27 N per 100 mm (O, copy) | [SM55] |
| 3M 9415PC | 0.05 mm, PET, 54 N and a low 5.4 N per 100 mm (O, copy) | [SM55] |
| tesa 4917 | 0.09 mm, PP film; 8.2 and 4.5 N/cm on steel at first (O) | [SM58] |

**Put the liner side on the glass** and the open side on the sensor. The other way round, the permanent side is on the phone.

### Polyimide (Kapton) tape

Example: 3M 5413.

| Property | Value | Source |
| --- | --- | --- |
| Total thickness | 0.07 mm; film 0.03 mm (O, copy of 2001) | [SM59] |
| Adhesive | Silicone (O, copy of 2001) | [SM59] |
| Grip on steel | 24 N per 100 mm (O, copy of 2001) | [SM59] |
| Temperature | −73 to +260 °C (O, copy of 2001) | [SM59] |

### Prestik

| Property | Value | Source |
| --- | --- | --- |
| Base | Synthetic polymer, off-white, 100 % solids (O) | [SM61] |
| Density | 1.6 g/cm³ (O) | [SM61] |
| Heat | Softens above 45 °C (O) | [SM61] |
| Cold | Stays elastic to −30 °C (O) | [SM61] |
| Warning | Can leave an oily mark on some paints and papers (O) | [SM61] |
| Packs | 25, 50 and 100 g (O) | [SM61] |

### Rubber feet

| 3M Bumpon | Size | Shape and colour | Source |
| --- | --- | --- | --- |
| **SJ5076**, closest | Ø 8.0 × 2.8 mm | Round, flat top, black, natural rubber adhesive (O, copy) | [SM62] |
| SJ5302 | Ø 7.9 × 2.2 mm | Dome, clear, acrylic adhesive (O, copy) | [SM62] |
| SJ5012 | Ø 12.7 × 3.5 mm | Round, flat top (O, copy) | [SM62] |

### Thin foam tape, one sticky side

Example: 3M 4116, open-cell urethane.

| Property | Value | Source |
| --- | --- | --- |
| Thickness | 1.6 mm ± 20 % (O, copy) | [SM63] |
| Density | 288 kg/m³ (O, copy) | [SM63] |
| Pressure to squash it by 25 % | 83 kPa (O, copy) | [SM63] |
| Adhesive | Acrylic 350, medium-firm (O, copy) | [SM63] |

It takes over 50 times the phone's pressure to squash it by a quarter. Keep it away from the phone, as the parts list says.

### Hook-and-loop, back to back

Example: VELCRO ONE-WRAP, hook 888 with loop 3610.

| Property | Value | Source |
| --- | --- | --- |
| Material | Polyethylene hook, polyamide backing (O) | [SM64] |
| Peel | 0.5 lb per inch, about 0.9 N/cm (O; units C) | [SM64] |
| Shear | 23 psi, about 16 N/cm² (O; units C) | [SM64] |
| Thickness | Not given by the maker. A shop lists 2.35 mm (T, search result only) | [SM65] |
| Thinner type, 3M TB3000 | 0.66 mm open, 1.3 mm closed (O, search result only) | [SM66] |

### Nylon M3 screws

| Property | Value | Source |
| --- | --- | --- |
| Countersunk, DIN 963 / ISO 2009, RS PRO | Head Ø 5.5 mm, 1.65 mm high, 1 mm slot dimension; 6 to 30 mm long (O of the seller) | [SM67] |
| Cheese head, DIN 84 / ISO 1207, RS PRO | Head Ø 5.5 mm, 2 mm high (O of the seller) | [SM69] |
| Pan head, DIN 7985A / ISO 7045, Aspen | Head Ø 6.0 mm, 2.4 mm high, Phillips 1 (T drawing) | [SM68] |
| Material | Nylon 6,6 (O of the seller) | [SM67] |
| **Tightening limit, M3 in PA 6.6** | **0.1 N·m**, at 20 °C and normal humidity, from DIN 34810:2018 (T) | [SM70] [SM71] |
| Another supplier | 0.15 N·m, never above 0.25 N·m (T) | [SM72] |

0.1 N·m is fingertip tight. A long handle will shear the screw.

### Bambu Lab A1

| Property | Value | Source |
| --- | --- | --- |
| Build volume | 256 × 256 × 256 mm (O, copy) | [SM73] |
| Nozzle | 0.4 mm fitted, stainless steel; 0.2, 0.6 and 0.8 mm optional. 300 °C at most (O, copy) | [SM73] |
| Bed | 100 °C at most (O, copy) | [SM73] |
| Plates | Textured PEI, smooth PEI, Cool Plate (O, copy) | [SM73] |
| Speed | 500 mm/s, 10,000 mm/s² at most (O, copy) | [SM73] |
| Good for | PLA, PETG, TPU, PVA. ABS and ASA not recommended (O, copy) | [SM73] |
| Printer | 385 × 410 × 430 mm, 8.3 kg (O, copy) | [SM73] |
| Accuracy | None stated by the maker (O, copy) | [SM73] |
| Accuracy, one review | Sizes from 5 to 25 mm printed 0.05 to 0.17 mm too small. Average 0.07 mm in X, 0.12 mm in Y. Filament not named (M) | [SM74] |

### PETG

| Property | Bambu PETG Basic | PolyLite PETG | eSUN PETG |
| --- | --- | --- | --- |
| Density, g/cm³ | 1.25 | 1.25 | 1.23 |
| Bends under light load (0.45 MPa) | 69 °C | 78.4 °C | 64 °C |
| Bends under more load (1.8 MPa) | 65 °C | 74.8 °C | not given |
| Vicat softening | 78 °C | 84 °C | not given |
| Glass transition | 68 °C | 81 °C | not given |
| Stiffness in tension, flat | 1,460 ± 190 MPa | 1,472 ± 270 MPa | not given |
| Stiffness in tension, upright | 1,120 ± 130 MPa | 1,087 ± 79 MPa | not given |
| Stiffness in bending, flat | 1,790 ± 120 MPa | 1,174 ± 64 MPa | 1,170 MPa |
| Source (all O, copy) | [SM76] | [SM77] | [SM78] |

Upright walls stretch and break sooner: 5.7 % against 11.2 % for Bambu, 1.3 % against 6.8 % for PolyLite.

### PLA+

| Property | eSUN PLA+ | PolyTerra PLA+ |
| --- | --- | --- |
| Density, g/cm³ | 1.23 (2024 sheet), 1.25 (older table) | 1.24 |
| Bends under light load (0.45 MPa) | 53 °C, 52 °C | 58.4 °C |
| Bends under more load (1.8 MPa) | not given | 56.2 °C |
| Vicat / glass transition | not given | 62 / 59 °C |
| Stiffness in bending, flat | 2,888 MPa, 2,102 MPa | not noted |
| Source (all O, copy) | [SM79] [SM78] | [SM80] |

### TPU 95A

| Property | Bambu TPU 95A | UltiMaker TPU 95A |
| --- | --- | --- |
| Density, g/cm³ | 1.20 | not noted |
| Hardness | 95 Shore A | 96 Shore A, 48 Shore D |
| Stiffness, flat | 9.2 ± 0.4 MPa | 67 ± 6 MPa |
| Heat | Melts at 185 °C | Not above 116 °C |
| Source | [SM81] (O, copy) | [SM82] (O) |

Even the softer figure is about 300 times stiffer than the pads need. It is right to keep TPU away from the phone.

## Links

### Links: audio boxes and computer

"Opened" means that we read the page or file itself.

**UMC202HD and UMC404HD**

- [AU1] U-PHORIA series Quick Start Guide, 09/11/2022. https://cdn-media.empowertribe.com/3663810b762c4f599f7952daec956e72/QSG_BE_0805-AAR_U-PHORIA-Series_WW.pdf - official; manual, spec tables with sizes and masses, front and rear drawings without dimensions. Opened. The UMC404HD page links the identical file: https://cdn-media.empowertribe.com/22c46831a036466488c3ddb886985b41/QSG_BE_0805-AAT_U-PHORIA-Series_WW.pdf
- [AU2] The same guide, edition of 26/01/2017. https://www.markertek.com/Attachments/Manuals/Behringer/UMC202HD-Manual.pdf - official text on a shop's site; same sizes and masses. Opened.
- [AU3] UMC202HD product page. https://www.behringer.com/en/products/0805-AAR?tab=specifications - official; spec table, no size or mass, manual and driver links. Opened.
- [AU4] UMC404HD product page. https://www.behringer.com/en/products/0805-AAT - official; spec table, no size or mass, manual and driver links. Opened.
- [AU9] Review of a UMC404HD by Tim Seifert, 17/05/2017, updated 29/04/2025. https://www.cameratim.com/reviews/audio/behringer-u-phoria-umc404hd-audio-interface/ - third-party; measured 48 V, gain steps, insert wiring, supply. Opened.
- [AU10] UMC404HD signal path, revision 1.2.2, public domain. https://github.com/bugith/umc-404hd-signal-path - third-party; block diagram, states that 48 V goes to XLR pins only. Opened.
- [AU11] Elektor Labs, a modified UMC202HD, in German, 25/01/2025. https://www.elektormagazine.com/labs/audio-messgerat-fur-einsteiger-modifizierter-behringer-umc202hd - third-party; opened unit, chips, faults, changes. Text opened. Its schematic (Bild 3) needs a download we did not find a public link for.
- [AU12] Cirrus Logic CS4272 datasheet. https://statics.cirrus.com/pubs/proDatasheet/CS4272_F1.pdf - official for the chip. Opened.
- [AU13] Reference Audio Analyzer, UMC202HD line out. https://reference-audio-analyzer.pro/en/report/dac/behringer-umc202hd.php - third-party measurements; only the output level could be read, the rest is graphs. Opened.
- [AU14] Thomann, UMC202HD. https://www.thomann.ie/behringer_u_phoria_umc202hd.htm - third-party shop; 170 × 125 × 46 mm, cable in the box. Opened.
- [AU15] Thomann, UMC404HD. https://www.thomann.ie/behringer_umc404hd.htm - third-party shop; 292 × 130 × 45 mm, supply and cable in the box. Opened.
- [AU27] UpBright 5 V adapter for the UMC404HD. https://www.desertcart.com.au/products/40433171-5v-ac-dc-adapter-compatible-with-behringer-u-phoria-umc404hd - third-party shop; 5 V, 1 A. Search result only.
- [AU39] Service manual of the UMC204HD, a sister model: input circuit and parts list. Marked confidential, so it is neither linked, quoted nor stored here. Read on 30/12/2026 with the owner's leave.
- [AU28] Forum post on the UMC404HD's plug. https://redlib.astrial.org/r/Behringer/comments/1lwp1bp/behringer_uphoria_umc404hd_faulty - third-party; says centre negative. Search result only. The address gave "not found" on 30/12/2026.

**UCA222**

- [AU5] UCA222 user manual, 13/02/2024. https://cdn-media.empowertribe.com/7c03f5d418804014a83783efa735e2a5/M_BE_0805-AAG_UCA222_WW.pdf - official; specs, top view without dimensions. Opened.
- [AU6] UCA222 product page. https://www.behringer.com/en/products/0805-AAG?tab=specifications - official; spec table with size and mass. Opened.
- [AU8] UCA222 product sheet, older. https://www.farnell.com/datasheets/576375.pdf - official text on a distributor's site; 22 × 88 × 60 mm, 0.12 kg. Opened.
- [AU16] NwAvGuy, UCA202 review, 2011. https://nwavguy.blogspot.com/2011/02/behringer-uca202-review.html - third-party; measured outputs, names the chip family. Older model, not the UCA222. Opened.
- [AU17] M. Naganov, measuring the UCA202, 2018. https://mnaganov.github.io/2018/05/measuring-behringer-uca202.html - third-party; names the PCM2902. Older model. Opened.
- [AU18] TI PCM2902 datasheet. https://www.ti.com/lit/ds/symlink/pcm2902.pdf - official for the chip. Opened.
- [AU29] Vogons forum on UCA202 and UCA222 chips. https://www.vogons.org/viewtopic.php?p=1081695 - third-party. Search result only, the site refused us.

**USB sound card**

- [AU19] C-Media CM108B datasheet, revision 1.11. https://datasheet.lcsc.com/datasheet/pdf/92a695346383fe6151557ab91936577a.pdf?productCode=C371347 - official text on a distributor's site. Opened.
- [AU20] Dalmura, USB sound card changes, 29/12/2015. https://dalmura.com.au/static/Soundcard%20mods.pdf - third-party; opened CM108 dongle, bias resistor, how to raise the input impedance to about 900 kΩ. Opened.
- [AU21] TI PCM2912 datasheet. https://www.ti.com/lit/gpn/pcm2912 - official for the chip. Opened.
- [AU22] SSS1629A5 datasheet. https://files.waveshare.com/upload/2/29/SSS1629A5.PDF - official text on a board maker's site. Opened.
- [AU23] Creative Sound Blaster Play! 3 sheet. https://asset.conrad.com/media10/add/160267/c1/-/en/001592345DS04/datasheet-1592345-sound-blaster-play3-20-sound-card-external-external-headphone-jacks.pdf - official text on a distributor's site; rates, size, mass. Opened.
- [AU24] StarTech ICUSBAUDIOB sheet. https://media.startech.com/cms/pdfs/icusbaudiob_datasheet.pdf - official; chip, size, mass. Opened.
- [AU30] C-Media CM108 datasheet, version 1.6. https://mikrocontroller.net/attachment/192639/CM108_DataSheet_v1.6.pdf - official text on a forum. Search result only, the site refused us.
- [AU31] Plugable USB-AUDIO at Adorama. https://www.adorama.com/plugable-usb-a-audio-adapter-3-5-mm/p/plgusbaudio - third-party shop. Search result only.

**Apple adapter**

- [AU25] Archimago, 20/01/2018. https://archimago.blogspot.com/2018/01/measurements-apples-lightning-to-35mm.html - third-party measurements. Opened.
- [AU26] iFixit news on the adapter. https://www.ifixit.com/News/8448/apple-audio-adapter-teardown - third-party; chip, X-ray, c't's figures. Opened.
- [AU32] Ken Rockwell, adapter audio quality. https://kenrockwell.com/apple/lightning-adapter-audio-quality.htm - third-party measurements. Search result only, the site refused us.
- [AU33] iFixit teardown, 21/09/2016. https://www.ifixit.com/Teardown/Apple+Lightning+to+Headphone+Jack+Adapter+Teardown/67562 - third-party; length, chip marking, how it is built. Opened.
- [AU34] Apple, lossless audio in Apple Music, 12/11/2026. https://support.apple.com/en-ng/118295 - official. Opened.
- [AU35] iMore, 26/05/2021. https://imore.com/new-apple-support-doc-explains-what-does-and-doesnt-get-lossless-apple-music - third-party; quotes Apple's earlier wording on the adapter. Opened.
- [AU36] Apple Accessory Design Guidelines, 17/12/2026. https://developer.apple.com/accessories/Accessory-Design-Guidelines.pdf - official; section 64, the 3.5 mm plug. Section 9.1 names this kind of adapter but gives no figures. Opened.
- [AU37] Wikipedia, Lightning connector. https://en.wikipedia.org/wiki/Lightning_(connector) - third-party. Opened.
- [AU38] MacRumors, 17/11/2024. https://www.macrumors.com/2024/11/17/lightning-to-headphone-jack-adapter-sold-out/ - third-party. Opened.

### Links: boards, sensors and chips

Opened: "yes" means the page or file itself was read. PDFs were read from the maker unless a mirror is named.

**ESP32-S3-DevKitC-1 and clones**

- [BD1] ESP32-S3-DevKitC-1 v1.1 user guide. https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html. Official. Pin tables, versions, links to the drawings. Opened: yes.
- [BD2] Dimensions, PDF. https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.pdf. Official. **Dimensioned drawing.** Opened: yes.
- [BD3] Dimensions source, DXF. https://dl.espressif.com/dl/schematics/esp_idf/DXF_ESP32-S3-DevKitC-1_V1.1_20220429.dxf. Official. **CAD, 2D, every pad and part outline.** Opened: yes, coordinates read.
- [BD4] Schematic, 30/11/2022. https://dl.espressif.com/dl/schematics/SCH_ESP32-S3-DevKitC-1_V1.1_20221130.pdf. Official. Opened: yes.
- [BD5] PCB layout. https://dl.espressif.com/dl/schematics/PCB_ESP32-S3-DevKitC-1_V1.1_20220429.pdf. Official. Layers and part positions. Opened: yes, text only.
- [BD10] SGM2212 datasheet, July 2023. https://www.endrich.com/Datenbl%C3%A4tter/Aktive%20Komponenten/1690103353.pdf. Official document, distributor's copy. Opened: yes.
- [BD11] SGM2212 product page. https://sg-micro.com/product/SGM2212. Official. Opened: yes.
- [BD12] YD-ESP32-S3 metric drawing. https://github.com/vcc-gnd/YD-ESP32-S3 (file `5-public-YD-ESP32-S3-Hardware info/ESP32-S3-Metric.pdf`; the same folder has an inch drawing and a PCB file). Official for the clone. **Dimensioned drawing.** Opened: yes.
- [BD13] YD-ESP32-S3 schematic V1.4. Same folder, `YD-ESP32-S3-SCH-V1.4.pdf`. Official for the clone. Opened: yes.
- [BD14] espboards.dev, YD-ESP32-S3. https://www.espboards.dev/esp32/yd-esp32-s3/. Third-party. Size and pins. Opened: yes.
- [BD15] osptek ESP32S3_DevKitc. https://gitee.com/osptek/devboard-esp32s3_devkitc. Official for that board. Sizes and a comparison. Opened: yes.
- [BD16] Waveshare ESP32-S3-DEV-KIT-N8R8-M wiki. https://www.waveshare.com/wiki/ESP32-S3-DEV-KIT-N8R8-M. Official for that board. Links to a 3D and dimensions ZIP and a schematic. Opened: page yes, ZIP no.

- [BD76] Waveshare dimensions, picture. https://www.waveshare.com/w/upload/a/ab/ESP32-S3-DEV-KIT-N8R8-details-size.png. Official. **Dimensioned.** Drawn for the N8R8; the maker sells the N16R8 as the same board. Opened: yes.
- [BD77] Waveshare dimensions and 3D ZIP (PDF, DXF, STEP), 10/01/2026. https://files.waveshare.com/wiki/ESP32-S3-DEV-KIT-N8R8/ESP32-S3-DEV-KIT-N8R8_20260110.zip. Official. **CAD.** Opened: PDF and DXF yes, STEP only its part list.
- [BD78] Waveshare schematic. https://files.waveshare.com/wiki/ESP32-S3-DEV-KIT-N8R8/ESP32-S3-DEV-KIT-N8R8-schematic.pdf. Official. Opened: yes.

**ESP32-S3-WROOM-1 and the chip**

- [BD6] WROOM-1 and 1U datasheet v1.8. https://documentation.espressif.com/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf. Official. **Dimensioned drawing, figure 10-1.** Opened: yes.
- [BD7] ESP32-S3 series datasheet v2.2. https://documentation.espressif.com/esp32-s3_datasheet_en.pdf. Official. Opened: yes.
- [BD8] Hardware design guidelines v1.9. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf. Official. Antenna clearance, ADC start-up rule. Opened: yes.
- [BD9] The same, schematic checklist page. https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html. Official. Opened: yes.
- [BD17] Espressif KiCad library. https://github.com/espressif/kicad-libraries. Official. **STEP of the WROOM-1 module**; a footprint only for the DevKitC. Opened: file list and DevKitC footprint yes, STEP not opened.
- [BD18] ESP-FAQ, ADC. https://docs.espressif.com/projects/esp-faq/en/latest/software-framework/peripherals/adc.html. Official. Opened: yes.
- [BD19] ESP32-S3 errata v1.4. https://docs.espressif.com/projects/esp-chip-errata/en/latest/esp32s3/esp-chip-errata-en-master-esp32s3.pdf. Official. Opened: yes, searched for ADC entries.

**ADXL345 and its breakouts**

- [BD20] ADXL345 datasheet Rev. E (June 2015). https://cdn-learn.adafruit.com/assets/assets/000/110/160/original/ADXL345.pdf. Official document, Adafruit's copy. **Package drawing.** Opened: yes.
- [BD21] Adafruit 1231 product page. https://www.adafruit.com/product/1231. Official. Revision notes. Opened: yes.
- [BD22] Adafruit guide, pinouts. https://learn.adafruit.com/adxl345-digital-accelerometer/pinouts. Official. Opened: yes.
- [BD23] Adafruit guide, downloads. https://learn.adafruit.com/adxl345-digital-accelerometer/downloads. Official. Opened: yes.
- [BD24] Adafruit_ADXL345_PCB. https://github.com/adafruit/Adafruit_ADXL345_PCB. Official. **Eagle CAD, three layouts.** Opened: yes, coordinates read.
- [BD25] Fabrication print, STEMMA QT. https://cdn-learn.adafruit.com/assets/assets/000/110/163/original/adafruit_products_brd.png. Official. **Dimensioned drawing, inches.** Opened: yes.
- [BD26] Fabrication print, older. https://cdn-learn.adafruit.com/assets/assets/000/108/763/original/adafruit_products_ADXL345_fab_print.png. Official. **Dimensioned drawing, inches.** Opened: yes.
- [BD27] ADXL343 board 4097, STEP, STL, Fusion. https://github.com/adafruit/Adafruit_CAD_Parts/tree/main/4097%20ADXL343%20Accelerometer. Official, sibling board. **3D CAD.** Opened: yes, sizes read from the STL.
- [BD28] AP2112 datasheet. https://www.diodes.com/assets/Datasheets/AP2112.pdf. Official. 600 mA, 250 mV dropout at 600 mA, 55 µA idle. Opened: yes.
- [BD29] Adafruit 757 level shifter. https://www.adafruit.com/product/757. Official. States the SPI limit. Opened: yes.
- [BD30] Rapid Electronics, 1231. https://www.rapidonline.com/adafruit-1231-adxl345-triple-axis-accelerometer-73-5332. Third-party. 25 × 19 × 3.14, two holes. Opened: yes. The 1.27 g weight is from Arrow and buyzero.de listings, search result only.
- [BD31] SparkFun SEN-09836. https://www.sparkfun.com/sparkfun-triple-axis-accelerometer-breakout-adxl345.html. Official. Stock, supply. Opened: yes.
- [BD32] SparkFun ADXL345_Breakout. https://github.com/sparkfun/ADXL345_Breakout. Official. **Eagle CAD.** Opened: yes, coordinates read.
- [BD33] EngineerZone, ADXL345 resonance frequency. https://ez.analog.com/mems/w/documents/4212/adxl345---resonance-frequency. Analog Devices forum FAQ. Opened: no, timed out. Search result only.

**LIS3DH and its breakout**

- [BD34] LIS3DH datasheet, DocID17530 Rev 2. https://www.st.com/resource/en/datasheet/lis3dh.pdf. Official. **Package drawing.** Opened: yes.
- [BD35] AN3308 Rev 1. https://cdn.sparkfun.com/assets/learn_tutorials/5/9/6/LIS3DH_AppNote_DocID_18198rev1.pdf. Official document, SparkFun's copy. Opened: yes.
- [BD36] Adafruit 2809 product page. https://www.adafruit.com/product/2809. Official. Opened: yes.
- [BD37] Adafruit guide, pinouts. https://learn.adafruit.com/adafruit-lis3dh-triple-axis-accelerometer-breakout/pinouts. Official. Opened: yes.
- [BD38] Adafruit-LIS3DH-Breakout-PCB. https://github.com/adafruit/Adafruit-LIS3DH-Breakout-PCB. Official. **Eagle CAD, two layouts.** Opened: yes, coordinates read.
- [BD39] 2809 STEP, STL, Fusion. https://github.com/adafruit/Adafruit_CAD_Parts/tree/main/2809%20LIS3DH. Official. **3D CAD.** Opened: yes, sizes read from the STL.
- [BD40] Fabrication print, STEMMA QT. https://cdn-learn.adafruit.com/assets/assets/000/094/436/original/sensors_LIS3DH_fab_print.png. Official. **Dimensioned drawing, inches.** Opened: yes.
- [BD41] ST Community, why ODR/9. https://community.st.com/t5/mems-sensors/lis3dh-in-high-resolution-mode-12-bit-data-output-why-the-bw-is/td-p/374500. ST employee's reply. Opened: yes.
- [BD42] ST Community, low values in machine vibration. https://community.st.com/mems-sensors-48/lis3dh-low-peak-to-peak-values-for-machine-vibration-80684. A user's comparison. Opened: yes.
- [BD43] dhm-online listing, 20.62 × 20.32 × 2.6. https://dhm-online.com/adafruit/2597-adafruit-lis3dh-triple-axis-accelerometer-2g-4g-8g-16g.html. Third-party. Opened: no, refused. Search result only.

**MPU-6500**

- [BD44] Product specification PS-MPU-6500A-01 rev 1.3 (15/05/2020). https://cdn.eicom.ru/media/PDF/8196992.pdf. Official document, distributor's copy. **Package drawing.** Opened: yes.
- [BD45] MPU-9255 register map rev 1.0. https://web.stanford.edu/class/ee267/misc/MPU-9255-Register-Map.pdf. Official document for a sibling chip. Opened: yes.
- [BD46] TDK product page. https://invensense.tdk.com/en-us/products/inertial-sensors/mpu-6500. Official. Opened: no. Search result only.
- [BD47] mischianti.org, MPU-6500 module. https://mischianti.org/tdk-invensense-mpu-6500-module-high-resolution-pinout-datasheet-schema-and-specs/. Third-party. Pin names and a schematic image. Opened: yes.

**Piezo**

- [BD48] Murata catalogue P37E-24 (01/02/2012). https://www.murata.com/-/media/webrenewal/support/faqs/products/sound/sounder/char/sc0002/p37e.ashx?la=en. Official. **All diameters and thicknesses, handling notes.** Opened: yes.
- [BD49] Murata product withdrawal notice. https://www.farnell.com/datasheets/4406060.pdf. Official, Farnell's copy. Opened: yes.
- [BD50] Murata 7BB-27-4CL0 data sheet (28/11/2022). https://www.farnell.com/datasheets/3797182.pdf. Official, sibling part. Opened: yes.
- [BD51] Murata notice on diaphragms. https://www.murata.com/en-global/products/sound/library/notice/diaphragms01. Official. Opened: yes.
- [BD52] PUI Audio AB2746B. https://api.puiaudio.com/filename/AB2746B.pdf. Official. **Dimensioned drawing.** Opened: yes.

**Diodes, fuse, op-amps**

- [BD53] Vishay 1N4148, rev 1.6. https://www.vishay.com/docs/81857/1n4148.pdf. Official. **Package drawing.** Opened: yes.
- [BD54] onsemi 1N914 / 1N4148. https://www.onsemi.com/pdf/datasheet/1n914-d.pdf. Official. Same leakage limits. Opened: yes.
- [BD55] ST 1N5819, rev 5. https://www.st.com/resource/en/datasheet/1n5819.pdf. Official. Leakage curves, figure 12. Opened: yes.
- [BD56] onsemi 1N5817-D. https://www.onsemi.com/pdf/datasheet/1n5817-d.pdf. Official. Leakage curves, figure 9; **DO-41 drawing**. Opened: yes.
- [BD57] Diodes Inc. DS23001. https://www.diodes.com/assets/Datasheets/ds23001.pdf. Official. Capacitance, figure 4. Opened: yes.
- [BD58] onsemi BAT54SL. https://www.onsemi.com/pdf/datasheet/bat54slt1-d.pdf. Official. Leakage curves, figure 3; **SOT-23 drawing**. Opened: yes.
- [BD59] Diodes Inc. BAT54 family. https://www.diodes.com/assets/Datasheets/ds11005.pdf. Official. Opened: yes.
- [BD60] onsemi BAV199L. https://www.onsemi.com/pdf/datasheet/bav199lt1-d.pdf. Official. Opened: yes.
- [BD61] Philips BAV199, 11/05/1999. https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/BAV199%20Diode%20(PHILIPS).pdf. Official document, CERN's copy. 3 pA typical at 75 V. Opened: yes.
- [BD62] Bourns MF-R series. https://www.bourns.com/docs/product-datasheets/mfr.pdf. Official. **Dimensioned drawing.** Opened: yes.
- [BD63] Microchip MCP6001/2/4, DS20001733L. https://ww1.microchip.com/downloads/en/DeviceDoc/MCP6001-1R-1U-2-4-1-MHz-Low-Power-Op-Amp-DS20001733L.pdf. Official. Opened: yes.
- [BD64] TI TLV237x, SLOS270F. https://www.ti.com/lit/ds/symlink/tlv2371.pdf. Official. Opened: yes.
- [BD65] TI OPAx340, SBOS073C. https://www.ti.com/lit/ds/symlink/opa2340.pdf. Official. Opened: yes.

### Links: small parts, leads and materials

"Copy" means the maker's own document on somebody else's site. "Opened" means the page or file was read.

**Small electronics**

- [SM1] WIMA MKS 2, https://www.wima.de/wp-content/uploads/media/e_WIMA_MKS_2.pdf. Official. Data sheet with sizes and part numbers. Opened.
- [SM2] Yageo MFR metal film resistors, V.4, 03/04/2024, https://yageogroup.com/content/datasheet/asset/file/YAGEO-MFR_DATASHEET. Official. Data sheet with drawing. Opened.
- [SM3] Vishay MBA/MBB/MBE precision resistors, document 28767, https://www.vishay.com/docs/28767/mbsmapre.pdf. Official. Data sheet, drawing, noise graph. Opened.
- [SM4] Vishay K series ceramic capacitors, document 45171, https://www.vishay.com/docs/45171/kseries.pdf. Official. Data sheet with drawing. Opened.
- [SM5] KEMET C324C106K3R5TA, https://docs.rs-online.com/1b3c/0900766b81708f6e.pdf. Official, copy at RS. One-page specification with sizes. Opened.
- [SM6] Kingbright WP710A10GD, https://www.kingbrightusa.com/images/catalog/SPEC/WP710A10GD.pdf. Official. Data sheet with drawing. Opened.
- [SM7] Omron B3F switches, https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3f.pdf. Official. Data sheet with drawings. Opened.
- [SM8] Omron B32 key tops, https://static.datasheets.com/doc/28283911-omron-b32-1310-ds.pdf. Official, copy. Drawings. Opened.
- [SM9] Adafruit 3101 soft button, https://www.adafruit.com/product/3101. Third-party seller. Product page. Opened.
- [SM10] Drawing of the same button, https://cdn-shop.adafruit.com/product-files/3101/C4817-001+datasheet.png. Factory drawing at the seller. Opened.
- [SM11] C&K SFS switch, https://www.newequipment.com/product-directory/controls-instrumentation/switches/product/55121601/55611-sfs-series-mid-travel-tact-switch. Third-party. Summary. Opened.
- [SM12] C&K SFS data sheet, https://www.ckswitches.com/media/2982/sfs.pdf. Official. **Search result only**: the site refused the download.
- [SM13] RUCOE 12 × 12 silent switch, https://www.rucoe.com/product/12x12-silient-tact-switch.html. Seller. Product page without a drawing. Opened.
- [SM14] RS PRO 303-732 breadboard, https://docs.rs-online.com/1a55/A700000012886966.pdf. Seller's own brand. Sheet with sizes. Opened.
- [SM15] Pololu 1490 breadboard, https://www.pololu.com/product/1490/specs. Third-party. Product page. Opened.
- [SM16] SparkFun 12043 breadboard, https://www.sparkfun.com/products/12043. Third-party. Product page. Opened.
- [SM17] BusBoard BB830, https://www.busboard.com/BB830. Official. Product page. Opened.
- [SM18] BusBoard BB830 data sheet, revision 7, https://www.busboard.com/documents/datasheets/BPS-DAT-(BB830)-Datasheet.pdf. Official. Layout and ratings, no sizes. Opened.
- [SM19] BB830 size picture, https://www.busboard.com/images/products/BPS-BB830_dimensions.png. Official. Outline sizes. Opened.
- [SM20] DKS-SOLDERBREAD-02 perfboard, https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/6170/DKS-SOLDERBREAD-02-ND.pdf. Official at DigiKey. Data sheet. Opened.

**Plugs and leads**

- [SM21] JST XH catalogue pages, https://www.pololu.com/file/0J372/JST_eXH.pdf. Official, copy. Full drawings. Opened. **Best source for the XH parts.**
- [SM22] JST XH catalogue pages, another edition, https://pcb.mit.edu/labs/lab_01_KiCAD/eXH.pdf. Official, copy. Same key sizes. Opened.
- [SM23] JST XH, older edition at a South African shop, https://mantech.co.za/datasheets/products/XH-JST.pdf. Official, copy. Opened.
- [SM24] JST's own file, https://www.jst-mfg.com/product/pdf/eng/eXH.pdf. Official. **Not opened**: the site refused it.
- [SM25] KiCad footprint for S6B-XH-A, https://gitlab.com/kicad/libraries/kicad-footprints/-/raw/master/Connector_JST.pretty/JST_XH_S6B-XH-A_1x06_P2.50mm_Horizontal.kicad_mod. Third-party. Hole layout; names a STEP model in the same library. Footprint opened, model not.
- [SM26] REAN NYS231, https://rean-connectors.com/en/product/nys231-1. Official. Data, plus DXF and STEP to download. Page opened.
- [SM27] REAN NYS231 drawing, https://www.rean-connectors.com/media/14506/download/NYS231%28LINE%29.pdf?v=1. Official. Outline drawing. Opened.
- [SM28] Adafruit 2790 screw-terminal plug, https://www.adafruit.com/product/2790. Third-party seller. Product page. Opened.
- [SM29] Drawing of the same plug, https://cdn-shop.adafruit.com/product-files/2790/C4341++3.5.pdf. Factory drawing at the seller. Opened.
- [SM30] Same Sky SJ1-352xN socket, https://jp.sameskydevices.com/product/resource/sj1-352xn.pdf. Official. Data sheet, drawing, holes, 3D link. Opened.
- [SM31] Same Sky SJ1-353xNG socket, https://www.sameskydevices.com/product/resource/sj1-353xng.pdf. Official. The same kind of sheet. Opened.
- [SM32] Same Sky MJ-3502 panel socket, https://www.sameskydevices.com/product/resource/mj-3502.pdf. Official. The same kind of sheet. Opened.
- [SM33] Neutrik NP2X, https://www.neutrik.com/en/product/np2x. Official. Product page with DXF. Opened.
- [SM34] Neutrik NP2X drawing, https://www.neutrik.com/media/8522/download/np2x-1.pdf?v=1. Official. Outline drawing. Opened.
- [SM35] Neutrik NP2X data, https://www.neutrik.com/de/produkt/np2x.pdf. Official, in German. Data sheet. Opened.
- [SM36] REAN NYS352, https://www.rean-connectors.com/en/product/nys352-1. Official. Data, plus DXF and STEP. Page opened.
- [SM37] REAN NYS352 drawing, https://www.rean-connectors.com/media/14512/download/NYS352%28LINE%29.pdf?v=1. Official. Outline drawing. Opened.
- [SM38] REAN RCA catalogue pages, https://kyohritsu.com/eclib/OTHER/CATALOG/CONNECTOR/reanrca.pdf. Official, copy. Range and cable sizes. Opened.
- [SM39] Adafruit 2051, 30 AWG silicone wire, https://www.adafruit.com/product/2051. Seller. Product page. Opened.
- [SM40] Adafruit 3927, four-wire silicone ribbon, https://www.adafruit.com/product/3927. Seller. Product page. Opened.
- [SM41] Silicone wire set, 28 AWG, https://cdn.shopify.com/s/files/1/1509/1638/files/SiliconeWire_datasheet.pdf. Seller. Short data sheet. Opened.
- [SM42] Mogami W2330, W2333 and W2368, https://s3.amazonaws.com/tubedepot-com-production/spree/attached_files/w2330.pdf. Official, copy. Catalogue pages. Opened.
- [SM43] LAPP UNITRONIC LiYY, 21/10/2025, https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/7578/UNITRONIC-LiYY-Datasheet.pdf. Official, copy. Data sheet. Opened.
- [SM44] LAPP LiYY catalogue page, https://sg.c.misumi-ec.com/book/LAP1_ENG_E01/pdf/0282.pdf. Official, copy. Sizes and bends. Opened.

**Mechanical**

- [SM45] Flex2000 E 2032 foam, https://www.espumaamedida.com/media/pdf/D20kg-m3.pdf. Official, copy. Data sheet. Opened.
- [SM46] Softpur foam, 01/01/2024, https://media.hornbach.nl/hb/datasheet/as.179818272.pdf. Official, copy. Data sheet. Opened.
- [SM47] Saarschaum K 3045, https://www.saarschaum.de/media/pdf/aa/87/44/K-3045.pdf. Official. Data sheet. Opened.
- [SM48] PCC, soft and hypersoft foams, https://products.pcc.eu/en/products/function/flexible-foams/soft-hypersoft-foams. Third-party: a maker of raw materials. Typical ranges. Opened.
- [SM49] Nevotex Vega 70 N, https://nevotex.com/products/other/padding-material-foam/foam/supersoft-foam-45-kg-m3/hypersoft-foam-vega-70-n. Seller. Product page. Opened.
- [SM50] NETZSCH application note 260, stiffness of a PUR foam, https://analyzing-testing.netzsch.com/_Resources/Persistent/a/d/3/e/ad3e803f37565b5ecc527770eb17425812fc6c77/AN%20260_Mechanical%20Characterization%20of%20a%20PUR%20Foam%20by%20Means%20of%20DMA.pdf. Maker of the test machine. Measured curves. Opened.
- [SM51] "Microbuckling instability in elastomeric cellular solids", University of Wisconsin copy, https://silver.neep.wisc.edu/~lakes/FoamBucklReprint.pdf. Third-party, research paper. How open-cell foam gives way. Opened.
- [SM52] Veenendaal HiLo-F acoustic foam, 10/2014, https://images.static-thomann.de/pics/atg/atgdata/document/misc/leistungsverzeichnis_315575.pdf. Official, copy, in German. Data sheet. Opened.
- [SM53] BASF Basotect G+, 08/2024, https://techlite.com/cdn/shop/files/Basotect_G_Technical_Information_Sheets.pdf. Official, copy. Data sheet. Opened.
- [SM54] Advanced Acoustics Tegular 3", https://cdn.shopify.com/s/files/1/0381/4483/5723/files/TEG3_DataSheet.pdf. Official, copy. Data sheet. Opened.
- [SM55] 3M Repositionable Tapes, 09/2022, https://cdn.shopify.com/s/files/1/0075/5580/9346/files/datasheet_2045784749.pdf. Official, copy. Data sheet for 9425, 9425HT, 665, 9415PC and others. Opened.
- [SM56] 3M product pages for 9425, such as https://www.3m.com/3M/en_US/p/d/b40071901/. Official. **Search result only**: the site refused it.
- [SM58] tesa 4917, https://www.tesa.com/en-in/files/download/301615,18,4917-country-pi-ei.pdf. Official. Data sheet. Opened.
- [SM59] 3M 5413 polyimide tape, 06/12/2001, https://mtl.mit.edu/pipermail/labnetwork/attachments/20260811/a01c6922/attachment.pdf. Official, copy, old. Data sheet. Opened.
- [SM60] 3M 5413, 07/2021, https://multimedia.3m.com/mws/media/136011O/3m-polyimide-film-tape-5413-tds.pdf. Official. **Search result only**: the site refused it. It is quoted there with the same thickness.
- [SM61] Bostik Prestik, South Africa, 23/07/2024, https://diy.bostik.com/sites/default/files/2024-07/Bostik-DIY-south-africa-create-Prestik-tds.pdf. Official. Data sheet. Opened.
- [SM62] 3M Bumpon brochure, https://docs.rs-online.com/72f8/A700000014533095.pdf. Official, copy at RS. Size tables with outlines. Opened.
- [SM63] 3M single-coated foam tapes 4100 to 4700, https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/2473/4100,4300,4500,4700%20Series.pdf. Official, copy. Data sheet. Opened.
- [SM64] VELCRO ONE-WRAP, 08/2019, https://velcro.com/general-use-velcro-brand-one-wrap-tape-tds. Official. Data sheet. Opened.
- [SM65] RS listing 198-5461, https://uk.rs-online.com/web/p/hook-loop-tapes/1985461. Third-party. **Search result only**: the site refused it.
- [SM66] 3M TB3000, https://multimedia.3m.com/mws/media/1582626O/3m-fastener-tb3000.pdf. Official. **Search result only**.
- [SM67] RS PRO nylon countersunk screws, https://docs.rs-online.com/f1d7/A700000015366970.pdf. Seller's own brand. Head table. Opened.
- [SM68] Aspen Fasteners M3 nylon pan head, 20/02/2025, https://www.aspenfasteners.com/content/2D_PDF/product102/TP066-305X3.PDF. Seller. Dimensioned drawing. Opened.
- [SM69] RS PRO nylon cheese-head screws, https://docs.rs-online.com/10d6/A700000015421748.pdf. Seller's own brand. Head table. Opened.
- [SM70] Bossard tightening torques, 01/2025, https://assets.eu.ctfassets.net/0vp0u5uh75zd/3S40LEUM235Qk3rJk2phR1/c715f9f45232756c12b59aa681c7fede/060_074_Preload_tightening_torques_Fastening_EN_01_2025.pdf. Third-party, a fastener specialist. Table for PA 6.6 after DIN 34810. Opened.
- [SM71] DIN 34810 summary, https://fasten.it/en/norms/norm/din_34810. Third-party. The same torque. Opened.
- [SM72] Income Pultrusion nylon screws, https://incomepultrusion.com/product/nylon-screws/. Seller. Torque and moisture notes. Opened.

**Printing**

- [SM73] Bambu Lab A1 specification, https://cdn.shopify.com/s/files/1/0635/8247/0318/files/A1_Spec_EN_1.pdf. Official, copy. Data sheet. Opened.
- [SM74] TechRadar review of the A1, https://www.techradar.com/pro/bambu-labs-a1-review. Third-party. Measured sizes. Opened.
- [SM75] Bambu's own page, https://bambulab.com/en/a1/tech-specs. Official. **Not opened**: the site refused it.
- [SM76] Bambu PETG Basic, V2.0, https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330. Official, copy. Data sheet. Opened.
- [SM77] Polymaker PolyLite PETG, V5.2, https://cdn.shopify.com/s/files/1/0789/2979/files/PolyLite_PETG_TDS_V5.2.pdf. Official, copy. Data sheet; newer versions exist. Opened.
- [SM78] eSUN filament table, https://cdn.shopify.com/s/files/1/1745/6181/files/eSUN_3D_Printing_Filament_Datasheet.pdf. Official, copy, undated. One table for all materials. Opened.
- [SM79] eSUN PLA+, 07/2024, https://mc10318polyalkemi.blob.core.windows.net/mc10318no-polyalkemi-public/mc10318nopolyalkemi/2711/document/24472deb-3fe7-4f58-9faf-d9e5a331bbbc/tds%2b-%2besun%2bpla%252b.pdf. Official, copy. Data sheet. Opened.
- [SM80] Polymaker PolyTerra PLA+, V5.1, https://cdn.shopify.com/s/files/1/0789/2979/files/PolyTerra_PLA_Plus_EN_V5.1.pdf. Official, copy. Data sheet. Opened.
- [SM81] Bambu TPU 95A, V3.0, https://cdn.shopify.com/s/files/1/0645/5876/0155/files/Bambu_TPU_95A_Technical_Data_Sheet.pdf. Official, copy. Data sheet. Opened.
- [SM82] UltiMaker TPU 95A, V2.01, https://um-support-files.ultimaker.com/materials/2.85mm/tds/TPU-95A/TDS-TPU95A-V2.01-250915.pdf. Official. Data sheet. Opened.

(No SM57: it was dropped as a duplicate of SM55.)

## Not found

### Not found: audio boxes and computer

| Missing | What we tried |
| --- | --- |
| UMC202HD and UMC404HD: a published line input impedance. We [worked out](#line-input-impedance-worked-out) about 21 kΩ from a sister model | Product pages, both editions of the guide, Thomann, reviews, Elektor, forum searches. Behringer prints mic and INST only. On the bench: feed 1 kHz straight in, then through 10 kΩ, and compare the two levels |
| UMC202HD: a direct test that 48 V stays off the 6.35 mm contacts | Same sources. Only the UMC404HD was measured. On the bench: 48 V on, a bare 6.35 mm plug in the socket, multimeter on tip to sleeve and ring to sleeve |
| Dimensioned drawing or CAD for any of the three boxes | Maker's pages, guides, GrabCAD, MakerWorld, Printables. Only stands and brackets came up in the search, and we did not open those |
| Preamp chip in the UMC202HD and UMC404HD | Pages, guides, Elektor, a public parts list for the UMC404HD |
| Input noise (EIN) of the UMC202HD and UMC404HD | Pages, guides, reviews, Audio Science Review by search. No figure with a method |
| UMC404HD adapter: current, plug size and official polarity | Guide, product page, Thomann, spare-part shops. Read the label on the adapter |
| UCA222: length of the fixed cable | Both editions of the manual, product sheet, shops |
| UCA222: which chip is in a unit sold today | Manual, teardown searches. Forum posts only |
| Sound card: bias resistor of the two named models | Datasheets give the chip only. Measure from the mic tip to ground, open and then through 2.2 kΩ |
| Creative Play! 3: mic bias, mic impedance, length without its cable | Maker's page refused us; the sheet does not say |
| Plugable USB-AUDIO: anything first-hand | The maker's site limited our requests; the HS-100B datasheet was refused |
| USB type B plug body size | Three links to drawings failed or refused. Needed only to draw the plug |
| Apple adapter: official size, mass and drawing | Apple's shop and support pages by search, Accessory Design Guidelines, shops, GrabCAD. Shops give box sizes only |
| Apple adapter: official output level and impedance | No Apple page gives them. Reviewers' figures only |
| Apple adapter: whether Apple still sells it | News of 11/2024 only |

### Not found: boards, sensors and chips

| Missing | What was tried |
| --- | --- |
| DevKitC-1: PCB thickness, height, weight | User guide, drawing, DXF, layout PDF. None states them. `1.6` in `config.py` is an assumption |
| DevKitC-1: official 3D model | Espressif's KiCad library has a STEP of the module only. The guide's "Reference design" ZIP link returned a web page, not a ZIP. SnapMagic pages exist (search result only) |
| Clone (YD): PCB thickness | Maker's drawing and schematic. Its README gives 1 A for the regulator |
| Size of "the" two-USB-C N16R8 board | No single answer. It depends on the board bought. Shop pages mostly say about 57–63 long and 26–28 wide (search results only) |
| ESP32-S3 ADC input leakage and input resistance | Datasheet, design guide, FAQ. Only the 50 nA digital pin limit exists. The FAQ gives about 1 pF sampling capacitance, for the older ESP32 |
| ADXL345 datasheet newer than Rev. E | analog.com reset or timed out on every route. Rev. E was read instead. Check whether a newer one changes anything |
| ADXL345 resonance, official page | Two searches gave 5.5 kHz; the page itself timed out |
| ADXL345 or LIS3DH response against a reference sensor, 80–300 Hz | Two searches. Only one user's forum comparison for the LIS3DH |
| LIS3DH resonance | Datasheet and AN3308 |
| Adafruit 1231, current layout: weight and own 3D file | Product page, guide, GitHub, CAD library, two searches |
| Measured top SPI speed of the 1231 or 2809 | Two searches. Only Adafruit's figure for the same circuit on product 757 |
| MPU-6500 register map (RM-MPU-6500A-00) | TDK returned 503. A mirror gave a web page. The sibling MPU-9255 map was used |
| A well-documented MPU-6500 breakout | Shop figures for the GY-6500 disagree: 25 × 15 and 26.16 × 15.57 (search results only) |
| 7BB-27-4 soldering temperature | The catalogue says to ask Murata. The application manual P15E could not be opened |
| Bench measurements of 1N5819, BAT54S and BAV199 leakage near 1.65 V | Two searches. Only makers' curves |
| Nexperia datasheets (1N4148, BAT54S, BAV199) | Site refused (403). Other makers' sheets were used |

### Not found: small parts, leads and materials

| Missing | What was tried |
| --- | --- |
| A 12 mm silent switch for holes, with a full drawing | Six searches (Alps, Panasonic, C&K, Würth, Diptronics, E-Switch, "silent", "soft sound"). C&K SFS is the nearest; its data sheet was refused at C&K, Littelfuse and Farnell |
| Loudness in decibels of any small push switch | The same searches. Makers only write "soft" or "silent". Measure it on the bench |
| JST's own current XH file | JST's site refused it. Three copies of the maker's pages agree on every size used here |
| XH current rating with 28 or 30 AWG | JST gives only 3 A with 22 AWG |
| A foam sheet that states Young's modulus | Eight searches in English and German. Foam makers print CV40 or newtons, never a modulus |
| A polyurethane foam data sheet with CV40 below 2.7 kPa | "Hypersoft", "supersoft", Vita, Carpenter, Recticel, German terms. Only a general range [SM48] and a name [SM49] |
| Foam creep under a steady 1.5 kPa for weeks | Not in any sheet; they give compression set at 50 % or similar |
| How 3M 9425 behaves on iPhone glass | 3M gives steel only and asks users to test |
| Stiffness of 3M 9425 or of Prestik | No sheet states one. Our figures in `isolation.py` stay assumptions |
| Thickness of VELCRO ONE-WRAP from its maker | Two of its sheets leave it out. One shop figure, not opened |
| Breaking torque and pull strength of a nylon M3 screw | Bossard and DIN summaries give only the tightening value |
| Torque needed for a nylon screw to cut its own thread in PETG | One search. Only advice for metal screws was found |
| Accuracy figure from Bambu Lab, and the strip of the A1 bed it cannot print on | Specification sheet has neither. Bambu's site and wiki refused. Forum posts disagree |
| Loss of capacitance of the 10 µF ceramic at 3.3 V | Not on the one-page KEMET sheet |
| Current noise of the Yageo MFR resistor | Not in its data sheet. Vishay's graph is used instead |
| A drawing of the Velleman VELD023 screw plug | Not looked for beyond the general search. Adafruit 2790 stands in for it |
| Sheet for the owner's own parts | Generic parts: measure what arrives |

## Conflicts

### Conflicts: audio boxes and computer

| Topic | Figures | Which we trust, and why |
| --- | --- | --- |
| UMC202HD size | `config.py` and `BENCH_CHECKS.md`: 170 × 124 × 46 mm, "a shop's figure". Behringer's guide: 170 × 125 × 46.45 mm | The guide: official, and the same in 2017 and 2022. **Done:** `config.py` and `BENCH_CHECKS.md` now have it |
| UMC202HD, "Behringer's page gives neither: assumed" | True of the web page. The guide linked from that page gives both | **Done:** the note is changed and "size" is gone from `unconfirmed`. The 500 g is official |
| UMC404HD size | `config.py`: 292 × 130 × 46 mm. Guide: 292 × 130 × 45.81 mm | The guide. **Done** |
| UCA222, which way round | `config.py`: 88 × 60 × 22 mm, correct. But `docs/js/audio.js` puts the RCA sockets on a 60 mm end and the USB cable on the other 60 mm end | Behringer's drawing: the four RCA sockets are on an **88 mm side**, and the cable leaves from a **short side**. **Done:** the model is turned |
| UCA222, what 60 mm covers | Our model: a 60 mm case, with the sockets on top of that. Drawing: a case of about 51 mm, and 60 mm with the sockets | The drawing. Its proportions fit 88 × 60 mm only when the sockets are counted. Confirm with callipers. **Done:** case 51.3 mm, sockets 8.7 mm |
| UCA222 mass | `config.py`, the current manual and the web page: 0.10 kg. Older product sheet: 0.12 kg | 0.10 kg: newer, and in two official places. Weigh it |
| UMC202HD sockets in our 3D model | Our inputs are 40 mm apart. Drawing: 28.2 mm. The USB socket, the gain knobs and the buttons are also off | The drawing. **Done:** both panels are built from it |
| UMC404HD sockets in our 3D model | Our inputs are 40 mm apart. Drawing: 28 mm. Our USB socket is in the middle of the rear. Drawing: near one end, 33 mm in | The drawing. **Done** |
| UMC404HD power | Behringer: USB bus power and an adapter. A reviewer ran it from USB alone. Thomann: not bus powered | Behringer and the reviewer. Use the adapter all the same when 48 V is on or the hub is weak |
| "2.2 kΩ mic input" of a sound card (`config.py`, `BOM.md`) | CM108B pin: 10 kΩ. PCM2912A: 20 kΩ. An opened CM108 dongle: 1.2 kΩ bias resistor in parallel | None is wrong, since the bias resistor sets it and varies by model. 2.2 kΩ is a fair assumption, not a datasheet value. At 1.2 kΩ the high-pass moves from about 3.6 to 7.4 kHz, so the path is still onset-only |
| Mic bias, 2.5 to 4.5 V (`config.py`) | PCM2912A about 2.5 V, CM108B 3 V, CM108 4.5 V | Agrees. No change |
| "A Hi-Z buffer is required for any 80–300 Hz use" | True, but not enough with a CM108B card: the chip itself is specified only from 100 Hz up, with a high-pass filter on by default | The datasheet. Add it to the note on Path B |
| Lightning adapter length | `config.py`: 82 mm, read from photos, ±3 mm. iFixit: 3 1/8 inches, about 79 mm, also given as 8 cm | Neither is precise. Both fit the 78–86 mm saddle, but 79 mm is close to its lower end. Callipers decide |
| Lightning adapter output | `config.py`: 1.0 V RMS. Archimago: about 1 V RMS | Agrees. It is far below the +20 dBu line limit, and below the 1.26 V limit of the UCA222 by only about 2 dB before the mixer |
| Lightning plug, 6.7 × 1.5 mm | `config.py`: assumed. Wikipedia: the same, without a source | Agrees, but not proven |
| Levels in `AUDIO_SETUPS` | +20 dBu, −3 dBu, 2 dBV and 1 MΩ | All match the official tables. No change |
| Dynamic range of the two UMC boxes | UMC202HD 110 dB, UMC404HD 100 dB, in the same official table | Both as printed. The cheaper box has the better figure |

### Conflicts: boards, sensors and chips

#### Likely wrong in our files

1. **Settled. Sensor axes were swapped for the default board.** `PLACEMENT_A` put the 25 mm side along the phone's length and mapped sensor X to phone X. On every Adafruit 1231 layout, and on the SparkFun board, sensor X runs along the board's **long** side. Placed our way, X measures along the phone's length, and Y across it. Trust the fabrication prints, the design files and the datasheet's axis figure, which agree [BD20], [BD24], [BD25], [BD26], [BD32].
   - By our calculation, with the chip facing away from the glass, `sensor_to_phone` becomes `((0,-1,0),(-1,0,0),(0,0,-1))` if the VIN row faces phone +X, or `((0,1,0),(1,0,0),(0,0,-1))` if it faces phone −X. Or turn the board by 90° and keep the matrix.
   - Chosen: the long side stays along the phone and the VIN row faces the piezo, which is phone +X. The first of these matrices is now in `config.py`, and the 3D board and arrows are turned by it.

2. **1N5819 is a poor clamp for Path C.** `config.py`, BOM and PINOUT listed it first; they now prefer the BAT54S. The bias divider itself carries only 1.65 µA. The 1N5819 typically leaks 1.6 µA (ST) to 35 µA (onsemi) near 2 V at 25 °C, and far more when warm. BENCH_CHECKS says it leaks "far less at 3.3 V", which is true, but still not little enough. Trust the makers' curves [BD55], [BD56]. BAT54S typically leaks about 0.03 µA, which moves the bias by about 17 mV; BAV199 leaks less still [BD58], [BD60]. Suggest BAT54S or BAV199 as the first choice.

3. **Path C's 1.65 V bias falls in the range Espressif forbids at start-up.** The rule is at or below 1.4 V, or above 2.0 V, for the first 5 ms after EN rises, at every start [BD8], [BD9]. It is new (27/11/2026) and says the timing may affect start-up.
   - Pressing RESET with the power on breaks it for certain: the bias is already at 1.65 V.
   - At power-up the piezo's capacitance slows the bias. By our calculation it reaches about 1.40 V at the end of the window with a 20 nF disc on a DevKitC-1, and 1.54 V with a 14 nF one. That is on or over the limit.
   - Espressif's remedy is to power the outside circuit only after the chip has started.

4. **Path C keeps 1.65 V DC across the piezo.** Murata says strictly to avoid DC for long periods [BD48]. R2 and R3 hold node A, and so the disc, at 1.65 V whenever power is on. Our suggestion, not Murata's: a film capacitor in series with the disc would remove it, and the disc would then need its own discharge resistor. Trust Murata. Path B has no DC on the disc.

5. **5 MHz SPI through the Adafruit board is doubtful.** `config.py` sets 5 MHz, the chip's limit. On the 1231 the clock and data pass through BSS138 transistors with 10 kΩ pull-ups, and Adafruit rates that same circuit below 2 MHz [BD24], [BD29]. The ADXL345 wants 2 MHz or more at 3,200 Hz [BD20]. So the board may not reach the sensor's full rate at all. This is an inference: nobody was found who measured it. The SparkFun board has no such parts, and one row of pins [BD32].

6. **Settled. ADXL345 breakout size.** `config.py` had 25.0 × 19.0 × 3.1, a shop's rounding of the **older** layout (24.13 × 19.05). The board sold since 23/03/2022 is **25.40 × 17.78**, and about 4.5 high with its two sockets. Trust the design file [BD24]. The placement rectangle, the jig and the card text follow from it.

7. **Settled. ADXL345 pin layout.** The page drew six pins in one row on one long edge. On the current 1231, CS and SDO are on the **opposite** edge from VIN, GND, SCL and SDA. On the older board they are in one row of nine, in another order. Trust [BD24].

8. **Settled. LIS3DH breakout size.** `config.py` had 20.6 × 20.3 × 2.6, the layout before 21/08/2020. The current board is **25.40 × 17.78**, about 4.5 high. Trust [BD38], [BD39].

9. **Solved on 30/12/2026: the board size.** `config.py` had the size of Espressif's DevKitC-1, which has Micro-B sockets [BD1], [BD4], while our documents asked for two USB-C. `ESP32_BOARDS` now holds three boards, each with its own size, sockets and header place: the YD-ESP32-S3 (default) [BD12], the DevKitC-1 [BD2] and the Waveshare DEV-KIT [BD76]. PINOUT now says which pins have a free breadboard hole.

10. **Solved on 30/12/2026: the antenna overhang.** The module now sticks out as on the makers' drawings, and is level with the end on the Waveshare. The ESP32 tray has no hook there any more. Two corner stops end below the antenna, and hooks beside pin 12 hold the board down.

11. **Solved on 30/12/2026: the header's place.** It now follows each maker's drawing, and browser tests measure it.

12. **Settled. The fuse is slower than PINOUT said.** PINOUT had: "trips at 100 mA within seconds". Bourns guarantees 5 s at **500 mA**; at 100 mA it gives no time, and the typical curve needs over 1,000 s near 160 mA. A dead short at 3.3 V draws 0.30–0.45 A, which takes about 2–8 s [BD62]. The 100 mA figure in `config.py` is correct as a trip current.

13. **The piezo is being withdrawn.** BOM and `config.py` now name both discs. Last orders closed on 31/03/2026 [BD49]. The PUI AB2746B is close: 0.51 thick, 16 nF [BD52].

#### Smaller differences

| Topic | Figures | Trust |
| --- | --- | --- |
| Path C high-pass | `config.py` 16–19 Hz; with ±30 % capacitance it is 12–23 Hz | The wider range [BD48] |
| Path B corner with a sound card | Ours about 3.7 kHz; 3.6 kHz at 20 nF, 2.8–5.2 kHz with the tolerance | The range |
| Ceramic width (settled) | 3D page was 20 mm; Murata 19.7; PUI 20.0 | Murata for the 7BB, PUI for the AB2746B |
| ADC filter capacitor | Espressif asks for 0.1 µF; Path C has none. From a 500 kΩ source with a 20 nF disc it would cut the signal to about a sixth (our calculation) | Leave it out, or add a buffer first |
| MF-R010 as a stand-in | It also works; it is 12.7 mm tall against 8.3, and BOM now says so | Bourns [BD62]: check the space |
| YD-ESP32-S3 length | 57.15 (espboards.dev page), 63.5 (a search summary of the same page), 57.15 PCB and 63.39 overall (maker) | The maker [BD12]: both are right, one includes the antenna |
| DevKitC-1 length | 62.74 printed on the drawing; its outline measures 62.87 | 62.74, the printed figure |
| Memory pins | Ours 35–37; Espressif's chip guide 33–37 | Both. 33 and 34 do not reach the module's pads |
| 1N5819 leakage limit at 40 V | 0.5 mA (ST), 1 mA (onsemi, Diodes) | 1 mA, the worse one. BENCH_CHECKS already uses it |
| MPU-6500 bandwidth | `config.py` has none; the sibling MPU-9255 map says 1.13 kHz; a third-party MPU-9250 driver says 1,046 Hz (search result only) | 1.13 kHz as provisional |
| Mounting holes on the 1231 | Shop: two. Adafruit: four | Both, for different layouts |

#### Checked and correct

- ESP32-S3: header order, GPIO 4 as ADC1, start-up pins, 40 mA and 28 mA pin currents, 22.86 row spacing for the DevKitC-1.
- ADXL345: 3,200 Hz, 1,600 Hz bandwidth, 3.9 mg, bit 0 always 0, mode 3, 2–5 MHz, 3.9 V limit, 0.14 mA.
- LIS3DH: 1,344 Hz, data rate ÷ 9, scale factors, 4.8 V limit, 5,376 Hz only in 8-bit.
- MPU-6500: 4 kHz and the scale factors.
- Piezo: 27.0 × 0.54 and about 20 nF.
- MF-R005: 50 mA, 100 mA, 7.3 Ω, 22 Ω, 5.1 pitch and 8.0 × 3.1 × 8.3.
- 1N5819: 5.2 × 2.7 is the DO-41 maximum. BAV199: 5 nA and 1.0 V at 10 mA.

#### Good enough to rebuild a 3D model from

| Part | Drawing or CAD |
| --- | --- |
| ESP32-S3-DevKitC-1 | PDF and DXF [BD2], [BD3]. Heights are missing. Its sockets are Micro-B |
| YD-ESP32-S3 (two USB-C) | Dimensioned PDF [BD12]. Heights are missing |
| Waveshare ESP32-S3-DEV-KIT | PDF, DXF and STEP [BD77] |
| ESP32-S3-WROOM-1 | Drawing [BD6] and STEP [BD17] |
| Adafruit 1231 | Eagle file and fabrication print [BD24], [BD25]; heights from the 4097 STEP [BD27] |
| Adafruit 2809 | STEP, STL, Eagle file [BD38], [BD39] |
| SparkFun SEN-09836 | Eagle file [BD32]. Heights are missing |
| Murata 7BB-27-4, PUI AB2746B | Every diameter and thickness [BD48], [BD52] |
| MF-R005, 1N4148, 1N5819, SOT-23 | Package drawings [BD62], [BD53], [BD56], [BD58] |

### Conflicts: small parts, leads and materials

#### With our own files

| # | Ours | Found | Trust |
| --- | --- | --- | --- |
| 1 | `BOM.md`, `CLAUDE.md` and `small-parts.js` ask shops for "very soft" foam of **16–32 kPa** | That is a stiffness. Shops state CV40, where the matching foam reads about **3 to 4 kPa** (C from [SM50]). Foam sold as hypersoft, 1 to 2 kPa, would sink 4 to 7 mm instead of our 0.75 to 1.5 mm | The new wording. The 16–32 kPa itself is fine as a modulus. State both, and name CV40 (ISO 3386-1) |
| 2 | `BENCH_CHECKS.md` weight test: 1 kg on 50 × 50 × 15 mm should sink **1.8 to 3.7 mm** | 1 kg gives 3.9 kPa, but the phone gives only 1.46 kPa. Foam softens as it is squashed, so the test fits only a foam that is too firm: about 55 to 95 kPa under the phone. The right foam would sink about 6 to 7.5 mm and be rejected (C) | Neither yet. Suggested: use about **370 g** on the same block, and expect about **0.7 to 1.4 mm**. Based on one foam's curve, so confirm with the tap test |
| 3 | Settled. `sensor_connector` and `pod_connector` had **14.5 mm** joined length, marked as an assumption | **14.3 mm** on JST's drawing [SM21] [SM22] | JST. Width (17.4 and 12.4) and height (6.1) are right |
| 4 | "JST XH contacts take 30 AWG at the thinnest", so 28–30 AWG silicone wire is fine | Contacts also need insulation of **0.9 mm or more** [SM21]. A common 30 AWG silicone wire is only **0.8 mm** [SM39], so its insulation is not gripped. 28 AWG at 1.3 mm fits | JST. Prefer 28 AWG for the sensor lead, or buy 30 AWG that is 0.9 mm or thicker. Contact SXH-002T for 28–30 AWG, SXH-001T for 26 AWG |
| 5 | `MOUNT_LAYER_MM` note: 3M lists 9425 at **0.13 to 0.15 mm** | 9425 is **0.15 mm**. The 0.13 mm belongs to 9425HT in 3M's 2022 sheet [SM55]. A 3M web page is quoted with 0.13 mm for a 9425 roll, not opened [SM56] | 0.15 mm. Our value stays right; the note needs correcting |
| 6 | Our tape section does not say which side goes on the glass | One side is medium tack, the other "permanent" [SM55] | Add it: **liner side on the glass** |
| 7 | "They cut their own thread" for nylon M3 screws, with no torque limit | PA 6.6 M3 should be tightened to only **0.1 N·m** [SM70]. No source shows that a nylon screw can cut PETG within that | Add the limit. Safer: cut the thread first with a steel M3 screw |
| 8 | Button: "12 mm soft tactile switch", 12 × 12 × 7.3 mm | 12 × 12 × 7.3 mm is right for Omron's **clicking** B3F. The quiet part with a full drawing is 7.8 × 7.8 × 5.5 mm on 8.0 × 4.5 mm pins [SM10] | Size is right for the usual shape. Choose the real switch before the pod is final |
| 9 | Rubber feet 8 × **3 mm** (`foot_mm` 3.0) | The nearest 3M part is 8.0 × **2.8 mm** [SM62] | Either. With 2.8 mm feet the arm's foam foot is squeezed 0.2 mm more |
| 10 | LED 3 × 3 × **5 mm** | Flange Ø 3.2 mm; 4.6 mm from flange to tip, 5.4 mm with the epoxy [SM6] | Kingbright, for its own part. Leave the pod's hole at 3.2 mm or more if the flange must pass |
| 11 | `hub_breadboard` 47 × 35 × **8.5 mm**, with 0.4 mm of play in the tray | 8 mm [SM14] and 10 mm [SM16]. RS allows ± 1 mm on every side | Measure the real board before printing the hub tray |
| 12 | `foam_tape_mm` **1.5** | The standard thickness is 1.6 mm ± 20 % [SM63] | **Done:** 1.6 mm |
| 13 | `MIN_CABLE_BEND_MM` **10 mm** for all cables | A PVC 4-core lead of Ø 3.6 mm should not bend tighter than 14.4 mm, or 36 mm when it moves [SM44] | LAPP, for a PVC cable. **Done:** 14.4 mm, for every cable with a jacket. Silicone wires in a sleeve avoid the problem |
| 14 | Slots of 5 × **2.5 mm** for hook-and-loop | One shop lists ONE-WRAP at 2.35 mm thick [SM65], not opened | Unclear. Measure a strip first; 3M's thinner type is quoted at 0.66 mm |
| 15 | 3D page: 6.35 mm plug Ø 13 × 36 mm (`audio.js`) | Neutrik NP2X: Ø 14.5, about 60 mm outside the socket [SM34] | Neutrik, for this example. **Done:** the 3D plugs have this size |
| 16 | 3D page: RCA plug Ø 10 × 16 mm (`audio.js`) | REAN NYS352: Ø 11.3, about 35 mm outside the socket [SM37] | REAN, for this example. **Done** |
| 17 | 3D page: tray screw heads Ø 5.4 × 1.6 mm (`prints.js`) | Nylon cheese head Ø 5.5 × 2.0; pan head Ø 6.0 × 2.4 [SM68] [SM69] | **Done:** cheese heads, 5.5 × 2.0, in the page and in `BOM.md` |

#### Checked and right

- C1: 7.2 × 5.0 × 10.0 mm with 5 mm pitch is WIMA's 63 V part exactly [SM1]. The 100 V part is larger.
- 830-point breadboard: 165.1 × 54.6 × 8.5 mm [SM17].
- Countersunk screw head: Ø 5.5 × 1.65 mm [SM67].
- JST XH: 2.5 mm pitch, 3 A (with 22 AWG), 30 to 22 AWG [SM21].
- A1 bed: 256 × 256 mm [SM73]. Our 246 mm leaves 5 mm on each side.
- `lead_plug_mm` (24 drawn, 35 at most): NYS231 needs about 28 mm, so it fits the allowance. The drawn 24 mm is a little short for it [SM27].
- PETG softens at "about 65–75 °C": sheets give 64 to 78 °C under light load.
- PLA+ at "about 52–55 °C": right for eSUN (52 and 53). PolyTerra PLA+ manages 58.
- Foam tape is far too firm under the phone: 83 kPa for a quarter squeeze [SM63].

#### Between sources

| Subject | Figures | Trust |
| --- | --- | --- |
| eSUN PLA+ stiffness in bending | 2,888 MPa (07/2024) and 2,102 MPa (undated table), both from eSUN | The dated sheet [SM79] |
| TPU 95A stiffness | 9.2 MPa (Bambu) and 67 MPa (UltiMaker) | Neither as a constant: the tests differ. Both are far too firm for pads |
| PETG heat figures | 64 to 78 °C at the same load | All: brands differ. Use the sheet of the spool you buy |
| Nylon M3 torque | 0.1 N·m (Bossard, DIN) and 0.15 N·m (Income Pultrusion) | 0.1 N·m: it follows a standard |
| Adafruit 3101 height | 4.9 mm on the page, 5.5 mm on the drawing | The drawing [SM10] |
| Mini breadboard height | 8, 8.5 and 10 mm | None: measure |
| REAN NYS231 length | 41.75 mm on REAN's drawing, 39 mm at one shop (search result only) | REAN [SM27] |
| ONE-WRAP thickness | 2.35 mm at a shop; the maker is silent | Unclear: measure |
