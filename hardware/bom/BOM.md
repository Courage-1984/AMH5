# AMH5 Bill of Materials

Part specifications for the dual-sensor capture rig. Quantities are for one rig.

## Core

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Target device | Bare iPhone 14 Plus (no case) | 1 | 160.84 × 78.07 × 7.80 mm, 203 g, Lightning. |
| MCU | ESP32-S3-N16R8 dev board, two USB-C | 1 | Use the socket marked USB (native USB-CDC); 3.3 V logic. |
| Capture host | Windows laptop/PC | 1 | Records motion and sound; RTX 4080 for Phase 2. |

## Audio — small box by default

> **Tested on 29/12/2026: passed.** With Apple's own Lightning-to-3.5 mm adapter and wired
> headphones plugged in, the phone's haptics stay active. Repeat it once with the audio box itself.
> See the [bench checks](../BENCH_CHECKS.md).

Prices are what South African shops listed on 29/12/2026. Check them again before buying.

| | Two inputs | Small box (default) | One box |
| --- | --- | --- | --- |
| Buy | Behringer UMC202HD | Behringer UCA222, plus the USB sound card, C1 and TRS plug under Path B | Behringer UMC404HD |
| Listed price | R1,850–R2,485 | R700–R899 | R2,720–R3,660 |
| Phone sound | Mixed to one channel (R8, R9) | Mixed to one channel (R8, R9) | Left and right |
| Piezo | Whole haptic band: 1 MΩ instrument input | Onsets only | Whole haptic band: 1 MΩ instrument input |
| Sync pulse | Mixed into input 1: press SYNC only while the music is stopped | Right channel | Input 4 |
| Clocks | One for all sound | Two: physical taps stay essential | One for all sound |
| Drawing | [UMC202HD](../schematics/audio-two-input.svg) | [UCA222](../schematics/audio-small-box.svg) | [UMC404HD](../schematics/audio-one-box.svg) |

The dearer **UMC204HD still has only two inputs**: its extra sockets are outputs. It gains nothing here.

| Item | Spec | Qty | For |
| --- | --- | --- | --- |
| Lightning-to-3.5 mm adapter | Apple genuine, about 1 V at full volume. **Appears discontinued: check stock first** ([MacRumors, November 2024](https://www.macrumors.com/2024/11/17/lightning-to-headphone-jack-adapter-sold-out/)) | 1 | all |
| Y-cable, 3.5 mm stereo to 2 × 6.35 mm mono | 1–2 m, shielded | 1 | one box |
| Cable, 3.5 mm mono to 6.35 mm mono | 1–2 m, shielded | 1 | one box, sync |
| Cable, 6.35 mm mono plug to bare ends | under 1 m, shielded | 1 | one box and two inputs, piezo |
| Cable, 6.35 mm mono plug to bare ends | shielded, cut to about 15 cm | 1 | two inputs: mixer to input 1 |
| Cable, 3.5 mm mono plug to plug | 0.5–1 m, shielded | 1 | two inputs: sync board to mixer |
| Cable, 3.5 mm **stereo** plug to plug | 0.5–1 m, shielded | 1 | small box and two inputs: adapter to mixer |
| Socket, 3.5 mm stereo, for perfboard | — | 1 (two inputs: 2) | small box and two inputs, on the mixer |
| Perfboard | 2.54 mm pitch, 32 × 28 mm | 1 | small box and two inputs, the mixer: R8, R9 and its sockets |
| Lead, RCA plug to bare ends | shielded | 1 | small box |
| Cable, 3.5 mm mono to RCA | 1–2 m, shielded | 1 | small box, sync |
| Resistors R8 and R9 | 1 kΩ | 2 | small box and two inputs |
| USB hub, powered | 3 or more ports | 1 | small box, if the laptop lacks ports |

## Buttons and sync pulse

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Resistor | 1 kΩ | 2 | R14 and R15, one in series with each button. They stay on the sync board, next to the pins they protect. |
| Tactile switch | 12 × 12 mm, momentary, soft or silent, with cap | 2 | SYNC and MARK. A clicking type would be recorded. |
| LED | 3 mm, green | 1 | Lit while samples flow. |
| Resistor | 1 kΩ | 2 | R5 for the LED, R7 for the pulse. |
| Resistor | 10 kΩ | 1 | R6. |
| Panel socket | 3.5 mm mono or stereo | 1 | SYNC socket on the sync board. |
| Perfboard | 2.54 mm pitch, 77 × 18 mm | 1 | The sync board: the resistors, the socket and the pod's plug. |
| Perfboard | 2.54 mm pitch, 54 × 36 mm | 1 | The pod board: both buttons and the LED. |
| Plug and socket, 4-way | JST XH, 2.5 mm, side-entry header, keyed | 1 | The pod's lead to the sync board. It fits neither of the hub's sockets. Buy a spare set. |
| Lead for the button pod | 4 wires, 26–28 AWG, soft: silicone wires in a sleeve, or flexible 4-core cable | 0.5 m | 300–500 mm long, so a press does not travel back to the rig. |

## Sensor hub

One small board between the sensor plugs and the ESP32-S3. Build it on the breadboard first.
Once every check in [bench checks](../BENCH_CHECKS.md) passes, solder the same layout, hole for
hole, onto perfboard. A breadboard's grip can loosen with vibration, so it is not the final board.

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Mini breadboard | 170 points, 47 × 35 mm | 1 | For the trial. |
| Perfboard | 2.54 mm pitch, 47 × 35 mm | 1 | For the final board. |
| Fuse F1 | Resettable, 50 mA hold, 60 V, wire legs: Bourns MF-R005 | 2 | One spare. A 100 mA part (MF-R010, about R6 each at DigiKey) also works, but trips at 200 mA. |
| Resistors R10–R13 | 220 Ω, 1/4 W | 4 | One in each signal wire. |
| Capacitor C2 | 10 µF ceramic, 10 V or more | 1 | |
| Capacitor C3 | 100 nF ceramic | 1 | |
| Diodes D3 and D4 | 1N4148 | 2 | Hold piezo spikes to about 1 V. |
| Plug and socket, 6-way | JST XH, 2.5 mm, side-entry header, keyed | 1 | Accelerometer. |
| Plug and socket, 2-way | JST XH, 2.5 mm, side-entry header, keyed | 1 | Piezo. Buy a spare set of each. |
| Cap for the 5V pin | Heat-shrink or an empty jumper housing | 1 | Fit it before anything else. |

RS South Africa sells the JST XH housings, headers and contacts separately. Leads that come
already crimped are easier: good crimps need the right tool. A side-entry XH header has 2.5 mm
spacing, not 2.54 mm. Over six pins the difference is 0.2 mm, so it still fits the board.

## Path A — digital MEMS (choose one sensor)

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| ADXL345 breakout | 3.2 kHz, Full-Res 10–13 bit, 3.9 mg/LSB | 1 | AMH5 default, for ground truth: 1.6 kHz bandwidth. |
| LIS3DH breakout | 1.344 kHz, 12-bit High-Res, 1–2 mg/LSB | alt | Fallback. Bandwidth only ~149 Hz. No 8-bit low-power. |
| MPU-6500 breakout | 4 kHz (ACCEL_FCHOICE_B = 1) | alt | Alternative; DLPF bypassed. |
| Silicone hook-up wire | see the cable table | 6 | Slack and flexible, so it does not tug the phone. |
| Insulating film | Polyimide (Kapton) tape, one layer | 1 | Under the board, so its solder joints cannot touch anything. |

## Path B — analogue piezo (48 kHz contact mic)

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Piezo disc | 27 mm brass/ceramic, passive | 1 | A 35 mm disc does not fit beside the MEMS board. Tape on its flat brass side; never an active buzzer. |
| Load resistor | 1 MΩ | 1 | Parallel load across piezo; bleeds static charge. |
| DC-block capacitor | **1 µF non-polarised film** | 1 | Series with TRS Tip; blocks 2.5–4.5 V electret bias. |
| 3.5 mm TRS plug | Screw-terminal breakout (e.g. VELD023) | 1 | Tip = signal, Sleeve = GND, Ring = N/C. |
| USB sound card | ~2.2 kΩ mic input, 48 kHz | 1 | Pink mic jack. With C1 and the TRS plug. Not with the UMC202HD or UMC404HD. |
| Hi-Z buffer op-amp (optional) | Single-supply, rail-to-rail CMOS, very low input current | 1 | Sound card only: required for any 80–300 Hz use. A 1 MΩ instrument input does not need it. Not a classic TL072. |

## Path C — optional piezo → ESP32-S3 ADC backup

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Bias resistors | 1 MΩ (×2) | 2 | 1.65 V midpoint divider; ~16–19 Hz cutoff. NOT 100 kΩ. No third 1 MΩ across the piezo. |
| Series resistor | 10 kΩ | 1 | ADC pin protection. |
| Clamping diodes | 1N5819 (or BAT54S) Schottky | 2 | Dual clamp to 3V3 / GND. Not final: leakage may shift the bias. |
| Low-leakage diode | BAV199 dual, SOT-23 | 1 | Compare on the bench; needs an SOT-23 adapter board. |
| Breadboard + jumpers | — | 1 | Feeds ADC1 on GPIO 4. |

## Printed parts

Ten separate prints, of which no setup needs all. Nothing joins them to the phone cradle, so a knock or a tug on one does not
reach the phone through plastic. Sizes are starting values: there are no print files yet. All of
them fit the Bambu Lab A1's 256 mm bed.

| Print | Size (W × L) | Holds |
| --- | --- | --- |
| Phone cradle | 94 × 222 mm | The phone, on foam. The slot for the sensor wires is open at the top |
| Sensor hatch | 61 × 40 mm | Closes the opening under the sensors |
| Hatch catch | 24 × 12 mm | Slides under the floor to hold the hatch |
| Electronics base | 114 × 118 mm | Both trays and the sync board |
| Hub tray | 51 × 61 mm | The breadboard, later the soldered board |
| ESP32 tray | 34 × 111 mm | The ESP32-S3 |
| Button pod | 62 × 46 mm | SYNC, MARK and the light. Stands on its own |
| Mixer tray, not with the UMC404HD | 50 × 48 mm | The mixer |
| Card tray, sound card only | 35 × 96 mm | The USB sound card |
| Sensor jig | 72 × 45 mm | Nothing: it sets both sensors in place, and comes off before a take |

Leave 20 mm between the cradle's wall and the electronics base (15 mm at the wire rail). Every audio box
stands on the desk by itself, with its inputs towards you and its USB cable towards the laptop.

**Sync between the phone's sound and the piezo.** With the sound card these two have separate clocks, so
the physical taps stay essential. Two ways round it already exist: Path C, which records the piezo with the
accelerometer, or a UMC202HD or UMC404HD, which record all sound on one clock. No extra circuit is planned.

Buy these with the rig, so that the design uses their real sizes.

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Foam for pads and bumpers | open-cell polyurethane, very soft: 16–32 kPa, at least 15 mm thick, 200 × 200 mm | 1 | Shops rarely state this, so buy two or three soft kinds and test them (gate 2, foam). |
| Soft foam pads | cut to size, 15 mm tall | 6 | Under the rear glass. The phone touches only these and the bumpers. |
| Soft bumpers | same foam, cut to size | 6 | Four corners, two long edges. Clear of the ports and the Lightning plug. |
| Rubber feet | 3 mm high, 8 mm wide, self-adhesive | 13 to 21 | Four under each print that stands on the desk, and one under the cable arm. Buy 25. They stop sliding and let air reach the vents. |
| Thin foam tape | single-sided, 1.5–2 mm thick, about 10 mm wide | 1 roll | Under the sync board and the mixer. |
| Reusable cable ties | hook-and-loop, 10 mm wide | 10 | One at each tie slot, where a cable leaves a print. |
| Screws | Nylon, M3 × 6 mm | 2 | One holds each tray to the electronics base. Buy 10. Non-magnetic. |
| Clear lid | 1 mm clear plastic, about 38 × 44 mm | 1 | Over the mixer. |

### What holds each part

| Part | Held by |
| --- | --- |
| Phone | Six foam pads and six foam bumpers. Nothing hard touches it. |
| Sensors | Thin removable double-sided tape |
| Hub board | Four printed tabs on its tray |
| ESP32-S3 | Two rests and three printed hooks on its tray |
| Both trays | Two pegs and one nylon screw each |
| Sync board | Foam tape, in its strip of the electronics base |
| Hatch | A 2 mm ledge, two tongues and a slide catch |
| UMC202HD, UCA222, UMC404HD | Their own weight, on the desk |
| USB sound card | Two printed clips |
| Mixer | Foam tape, in its own tray |
| Cables | One printed clip and one tie each, on the print the cable leaves |

### Where foam tape helps, and where it does harm

| Place | Foam tape? |
| --- | --- |
| Under the mixer and the sync board | **Yes.** It stops them sliding and buzzing. |
| Under the phone | **No.** It is far firmer than the 16–32 kPa the pads need. |
| Between a sensor and the glass | **No.** It is made to absorb the vibration we want to measure. |

There are six pads and six bumpers. None of them covers Apple's three patches on the rear or the
window in the side wall, where even plastic and foam should have the same thickness everywhere. The
foam's softness matters most: do the weight test in the [bench checks](../BENCH_CHECKS.md).

### Print material

| Choice | Use it for | Why |
| --- | --- | --- |
| **PETG**, first choice | All prints | Tough, slightly springy, so hooks and catches do not snap. Softens at about 65–75 °C. |
| **PLA+**, second choice | Test pieces and the sensor jig, or everything if PETG gives trouble | Easiest to print, stiff and accurate. Softens at about 52–55 °C and can sag slowly under a steady load, so keep it out of the sun and a hot car. |
| **TPU 95A**, small parts only | Cable grips and liners | Rubbery. **Not** for phone pads: it is much too firm. |

ASA stands the most heat, but the A1 has an open frame and ASA warps without a closed one. The
rig stays indoors, so it is not needed. Brands differ: follow the temperatures on the spool.

One 1 kg spool is planned for all of them; the slicer will show the real weight once the
print files exist. South African shops listed PETG at about R250–R350 per kilogram on 29/12/2026.

## Mechanical / isolation

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Open-cell acoustic foam | 20–30 mm thick | 1 | Mode 1 pad, the measurement reference. |
| Microfibre cloth | clean, lint-free | 1 | Protects screen in Mode 1. |
| Mounting tape | Thin, clear, double-sided, **removable**, about 0.15 mm: 3M 9425 or similar | 1 | Holds both sensors on the glass. See below. |
| Prestik (adhesive putty) | thin dabs | — | Quick trials only. |
| Bluetooth headphones (alt) | — | 1 | Silences the speaker (rule 1), but the sound cannot be recorded. |

## Cables and wires

Lengths are for the cradle on a desk. Cut wires long and trim them once they are routed.

| From → to | Use | Length | Why |
| --- | --- | --- | --- |
| Accelerometer → hub | 6 silicone wires, 28–30 AWG, stranded | ~12 cm | Soft enough not to pull on the phone. JST XH contacts take 30 AWG at the thinnest. |
| Piezo → hub | The disc's own leads, or 30 AWG silicone, twisted together | ~12 cm | Twisting keeps hum out. |
| Hub → ESP32-S3 | 6 silicone wires, 26–28 AWG | ~8 cm | Short wires keep the fast clock clean. |
| Hub → sound card, or the INST input | Thin **shielded** audio cable, screen to the piezo's ground | under 1 m | The weakest signal on the rig. |
| Sync board → button pod | Soft 4-wire lead, keyed plug | 300–500 mm | A stiff or short lead would carry each press back to the rig. |
| Phone adapter → mixer | Shielded, 3.5 mm **stereo** plug at both ends | 0.5–1 m | Unplugs at both ends, so a tug never reaches a soldered joint. |
| Mixer → audio box | Shielded lead, cut short: 6.35 mm mono (UMC202HD) or RCA (UCA222, white input) | ~15 cm | Its screen goes to the mixer's ground. |
| Phone adapter → UMC404HD | Shielded Y-cable | 1–2 m | |
| SYNC socket → mixer (UMC202HD), or audio box | Shielded, 3.5 mm **mono** plug | 0.5–2 m | |
| ESP32-S3 → laptop | USB-C cable that carries **data** | 1 m or less | A charge-only cable gives power but no COM port. |
| Audio box → laptop | The cable that comes with it | — | |

Tie each cable to the print it leaves, and leave a loose curve before the phone: at least 60 mm of free
Lightning cable. Keep the piezo cable at least 20 mm away from the buttons.

**Only if you hear hum** in the phone-sound check: a 3.5 mm ground-loop isolator in the phone's
audio cable. South African shops listed them at R215–R377 on 29/12/2026. Small ones can weaken
the lowest notes, so do not fit one unless it is needed.

## Which tape for the sensors?

| Option | Verdict |
| --- | --- |
| Thin removable double-sided tape, ~0.15 mm | **Best.** An even, thin layer passes vibration on, and it comes off again. |
| Prestik | Quick trials only. It is thick and soft, so the sensor can swing on it. |
| Double-sided foam tape | No. It is made to absorb vibration. |
| Superglue or epoxy | No. The best grip, but removing it risks the glass. |

A thin, stiff layer matters because the sensor swings on it like a weight on a spring. With an
assumed stiffness, four 1 mm putty dabs put that swing near 280 Hz, inside the 80–300 Hz band
we want to measure. Tape under the whole board puts it near 2,000 Hz. Real putty and tape vary,
so trust the comparison and not the exact figures (`mount_resonance_hz` in `isolation.py`).

RS South Africa listed 3M 9425 at about R1,410 for a 66 m roll on 29/12/2026, far more than
this rig needs. A small roll of any tape sold as thin, clear and *removable* is a fair
substitute if it passes the tape test in the bench checks. Not confirmed: how any of them
behaves on iPhone glass.
