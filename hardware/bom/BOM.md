# AMH5 Bill of Materials

Part specifications for the dual-sensor capture rig. Quantities are for one rig.

## Core

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Target device | Bare iPhone 14 Plus (no case) | 1 | 160.84 × 78.07 × 7.80 mm, 203 g, Lightning. |
| MCU | ESP32-S3-N16R8 dev board: YD-ESP32-S3, or one of [two others](#which-esp32-s3-board) | 1 | Use the socket marked USB (native USB-CDC); 3.3 V logic. With its header pins soldered on. |
| Capture host | Windows laptop/PC | 1 | Records motion and sound; RTX 4080 for Phase 2. |

## Which ESP32-S3 board

Pick one before you print the ESP32 tray: each has a tray of its own. The pins are the same on all three, so the wiring
does not change. Sizes and pins: [`ESP32_BOARDS.md`](../reference/ESP32_BOARDS.md). The page's **Wiring** menu switches between them.

| Board | For | Against | In South Africa, 30/12/2026 (search results, pages not opened) |
| --- | --- | --- | --- |
| **YD-ESP32-S3** N16R8, VCC-GND Studio (default) | Two USB-C sockets. Its 5V pin gives nothing out | Wide: on a breadboard one side has no free holes | Not found under this name. The maker sells through AliExpress. Unnamed two-USB-C N16R8 boards: Fruugo R229 + R306 postage, Ubuy R624 for three. Compare the sizes first |
| **ESP32-S3-DevKitC-1** N16R8, Espressif | The original, with the best documents | Two Micro-B sockets, so it needs another cable | Nothing from a local distributor. Boards sold under this name at Desertcart (diymore, R502) and Bob Shop (R618) are clones |
| **ESP32-S3-DEV-KIT-N16R8**, Waveshare | One USB-C socket: no wrong one to choose. Fully dimensioned by its maker | A hub chip sits between the laptop and the ESP32-S3 | Bob Shop lists Waveshare boards. The N8R8 version was R525. Check for N16R8 before you order |

## Choose a build

> **Tested on 29/12/2026: passed.** With Apple's own Lightning-to-3.5 mm adapter and wired
> headphones plugged in, the phone's haptics stay active. Repeat it once with the mixer and the audio
> box itself. See the [bench checks](../BENCH_CHECKS.md).

Four builds, in the order of preference. They are defined in `BUILDS` in `config.py`, and the page's
**Wiring** menu switches between them. Every build starts with the hub on the breadboard: solder it
before recording anything that counts.

| | 1. UMC202HD (default) | 2. UCA222 + ESP32, **not recommended** | 3. UCA222 + card | 4. UMC404HD |
| --- | --- | --- | --- | --- |
| Paths | A and B | A and C | A and B | A and B |
| Phone sound | One channel | One channel | One channel | Left and right |
| Piezo | Whole haptic band, 1 MΩ input | Whole haptic band, once Path C passes its bench check | Onsets only | Whole haptic band, 1 MΩ input |
| Sync pulse | Mixed into input 1: press SYNC only while the music is stopped | Right channel | Right channel | Input 4 |
| Clocks to line up | ESP32-S3 and one box | ESP32-S3 (motion and piezo) and one box | ESP32-S3, box and sound card | ESP32-S3 and one box |
| Audio box, listed price | R1,960–R2,485 | R700–R899 | R700–R899, plus a sound card | R2,950–R3,660 |
| Printed pieces | 10 | 11 | 11 | 9 |
| Drawing | [audio](../schematics/audio-two-input.svg) | [audio](../schematics/audio-small-box.svg), [Path C](../schematics/path-c-piezo-adc.svg) | [audio](../schematics/audio-small-box.svg), [piezo](../schematics/path-b-piezo-audio.svg) | [audio](../schematics/audio-one-box.svg) |

The dearer **UMC204HD still has only two inputs**: its extra sockets are outputs. It gains nothing here.

### Shopping list: what differs per build

Everything in the other sections of this page is needed for every build, except Path B and Path C, which
say so themselves. A dash means: do not buy it.

| Item | Spec | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- | --- |
| Behringer UMC202HD | USB-B cable included, powered by the laptop | 1 | — | — | — |
| Behringer UCA222 | fixed USB cable | — | 1 | 1 | — |
| Behringer UMC404HD | with its own power supply | — | — | — | 1 |
| USB sound card | mic input, 48 kHz. See Path B | — | — | 1 | — |
| C1 and the 3.5 mm TRS plug | see Path B | — | — | 1 | — |
| Path C parts | see Path C | — | 1 set | — | — |
| R1, D3 and D4 | 1 MΩ, 2 × 1N4148. See Path B and the hub | 1 set | — | 1 set | 1 set |
| Resistors R8 and R9 | 1 kΩ, metal film, 1 % | 2 | 2 | 2 | — |
| Perfboard for the mixer | 2.54 mm pitch, 33 × 27.4 mm: 13 × 11 holes | 1 | 1 | 1 | — |
| Socket, 3.5 mm stereo, for perfboard: Same Sky SJ1-3523N | on the mixer: PHONE, and with the UMC202HD also SYNC | 2 | 1 | 1 | — |
| Lead, 3.5 mm **stereo** plug to plug | shielded, 0.75–1 m: adapter to mixer. It runs about 63 cm on the drawing | 1 | 1 | 1 | — |
| Y-lead, 3.5 mm stereo to 2 × 6.35 mm mono | shielded, 1–2 m: adapter to inputs 1 and 2 | — | — | — | 1 |
| Lead, 6.35 mm **mono** plug to plug | shielded, about 1.5 m. Cut it in two: a short end from the mixer to input 1, the rest from the hub to input 2 | 1 | — | — | — |
| Lead, 6.35 mm mono plug to bare ends | shielded, under 1 m: hub to input 3 | — | — | — | 1 |
| Thin shielded cable, single core | under 1 m: hub to the TRS plug | — | — | 1 | — |
| Lead, RCA plug to bare ends | shielded, cut to about 15 cm: mixer to the white input | — | 1 | 1 | — |
| Sync lead, 3.5 mm plug to plug | shielded, 0.5–1 m: sync board to mixer. Mono or stereo both work here | 1 | — | — | — |
| Sync lead, 3.5 mm mono to RCA | shielded, 1–2 m: sync board to the red input | — | 1 | 1 | — |
| Sync lead, 3.5 mm mono to 6.35 mm mono | shielded, 1–2 m: sync board to input 4 | — | — | — | 1 |
| Powered USB hub | 3 or more ports, only if the laptop lacks them | 2 ports | 2 ports | 3 ports | 2 ports |

The UMC202HD needs two alike 3.5 mm leads. Label both ends of each: PHONE and SYNC.

The page and the drawings show plugs that you can solder yourself: REAN NYS231 (3.5 mm), REAN NYS352 (RCA) and
Neutrik NP2X (6.35 mm). Ready-made leads work as well. One sheet per build shows every lead with its length and
which wire goes to which contact: see [the drawings](../reference/DRAWINGS.md).

You already have Apple's Lightning-to-3.5 mm adapter, which every build uses. Apple's own **appears
discontinued** ([MacRumors, November 2024](https://www.macrumors.com/2024/11/17/lightning-to-headphone-jack-adapter-sold-out/)),
so look after it.

### Where the prices come from

South African shops, seen on 29/12/2026. "Page" means the shop's page was read. "Search" means that only
the search result was seen, because the shop blocks automatic reading. Check both before buying.

| Item | Shop | Price | Stock | Seen as |
| --- | --- | --- | --- | --- |
| UMC202HD | [A1 Sound](https://a1sound.co.za/product/behringer-umc202hd-audio-interface) | R1,960 | in stock | search |
| UMC202HD | [Bob Shop](https://www.bobshop.co.za/behringer-u-phoria-umc202hd-2x2-usb-audio-interface/p/661015065) | R2,158 with delivery | one left, in one of its two listings | search |
| UMC202HD | [Bounce Online](https://www.bounceonline.co.za/product/behringer-umc202hd/) | R2,485 | out of stock | page |
| UCA222 | [Bounce Online](https://bounceonline.co.za/product/behringer-uca222-usb-audio-interface) | R700 | out of stock | page |
| UCA222 | [Station Vibration](https://www.stationvibration.co.za/products/behringer-uca222-u-control-audio-interface-with-digital-out-put) | R899 | low stock | search |
| UMC404HD | [Station Vibration](https://www.stationvibration.co.za/products/behringer-u-phoria-umc404hd-4-channel-soundcard) | R2,950 | in stock | search |
| UMC404HD | [Bob Shop](https://www.bobshop.co.za/behringer-umc404hd-audio-interface/p/606391189) | R3,148 | 7 left, in one of its two listings | search |
| UMC404HD | [Desertcart](https://www.desertcart.co.za/products/264654072-behringer-umc404hd-audiophile-4x4-24-bit-192-khz-usb-audio.md) | R3,657 | in stock, imported | search |
| 3.5 mm stereo lead, 1 m | [RS South Africa](https://za.rs-online.com/web/p/aux-cables/1924405) | about R34 | not seen | search |
| 6.35 mm mono to 3.5 mm mono lead, 5 m | [RS South Africa](https://za.rs-online.com/web/p/aux-cables/2368991) | about R83 | not seen | search |

No South African price was found for the short 6.35 mm mono lead, the RCA lead or the Y-lead. Any music
shop sells them.

## Small parts

The page, the drawings and the build tour all use these exact models. Another one works too if it has the same
value and its legs fit the same holes.

| Part | Model | Know it by |
| --- | --- | --- |
| All resistors | Yageo MFR-25, 1/4 W, metal film, **1 %** | Five colour bands. A 5 % one has four, and other colours: see its card on the page |
| C1, 1 µF film | WIMA MKS 2, 63 V, legs 5 mm apart | A box, usually red |
| C2, 10 µF ceramic | KEMET C324C106K3R5TA | 106 |
| C3, 100 nF ceramic | Vishay K104K15X7RF5TL2 | 104 |
| LED, 3 mm green | Kingbright WP710A10GD | The long leg is + |
| Links under the boards | Bare tinned copper wire, 0.5 to 0.6 mm, about 1 m | |
| Feet under the boards | Nylon, 3 mm high, four for each board | |

## Buttons and sync pulse

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Resistor | 1 kΩ | 2 | R14 and R15, one in series with each button. They stay on the sync board, next to the pins they protect. |
| Tactile switch | 12 × 12 mm, momentary, soft or silent, with cap | 2 | SYNC and MARK. A clicking type would be recorded. No silent one has a full drawing, so the holes are those of the Omron B3F-4050, which clicks: pins 12.5 × 5.0 mm apart. Check yours against that. |
| LED | 3 mm, green | 1 | Lit while samples flow. |
| Resistor | 1 kΩ | 2 | R5 for the LED, R7 for the pulse. |
| Resistor | 10 kΩ | 1 | R6. |
| Socket for perfboard | 3.5 mm: Same Sky SJ1-3523N | 1 | SYNC OUT on the sync board. |
| Perfboard | 2.54 mm pitch, 76.2 × 17.2 mm: 30 × 7 holes | 1 | The sync board: the resistors, the socket and the pod's plug. |
| Perfboard | 2.54 mm pitch, 53.3 × 35.6 mm: 21 × 14 holes | 1 | The pod board: both buttons and the LED. |
| Plug and socket, 4-way | JST XH, 2.5 mm, side-entry header, keyed | 1 | The pod's lead to the sync board. It fits neither of the hub's sockets. Buy a spare set. |
| Lead for the button pod | 4 wires, 26–28 AWG, soft: silicone wires in a sleeve, or flexible 4-core cable | 0.5 m | 300–500 mm long, so a press does not travel back to the rig. |

## Sensor hub

One small board between the sensor plugs and the ESP32-S3. Build it on the breadboard first.
Once every check in [bench checks](../BENCH_CHECKS.md) passes, solder the same layout, hole for
hole, onto perfboard. A breadboard's grip can loosen with vibration, so it is not the final board.

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Mini breadboard | 170 points, 47 × 35 mm | 1 | For the trial. |
| Perfboard | 2.54 mm pitch, 47 × 35 mm: 17 rows of holes, used like the breadboard's | 1 | For the final board. |
| Fuse F1 | Resettable, 50 mA hold, 60 V, wire legs: Bourns MF-R005 | 2 | One spare. 8.0 × 8.3 × 3.1 mm. Slow: a dead short takes about 2 to 8 s. A 100 mA part (MF-R010, about R6 each at DigiKey) also works, but trips at 200 mA and is 12.7 mm tall. |
| Resistors R10–R13 | 220 Ω, 1/4 W | 4 | One in each signal wire. |
| Capacitor C2 | 10 µF ceramic, 10 V or more | 1 | At most 4.1 mm thick: C3 stands right beside it. |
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
| ADXL345 breakout | 3.2 kHz, Full-Res 10–13 bit, 3.9 mg/LSB | 1 | AMH5 default, for ground truth: 1.6 kHz bandwidth. Adafruit 1231. Its level shifters may be too slow for the full rate: see gate 5 of the [bench checks](../BENCH_CHECKS.md). The way out is the SparkFun SEN-09836, without shifters or regulator: 3.3 V only. |
| LIS3DH breakout | 1.344 kHz, 12-bit High-Res, 1–2 mg/LSB | alt | Fallback. Bandwidth only ~149 Hz. No 8-bit low-power. |
| MPU-6500 breakout | 4 kHz (ACCEL_FCHOICE_B = 1) | alt | Alternative; DLPF bypassed. |
| Silicone hook-up wire | see the cable table | 6 | Slack and flexible, so it does not tug the phone. |
| Insulating film | Polyimide (Kapton) tape, one layer | 1 | Under the board, so its solder joints cannot touch anything. |

## Path B — analogue piezo (builds 1, 3 and 4)

The piezo disc itself is needed for every build. C1, the TRS plug and the sound card are for build 3 only.

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Piezo disc | 27 mm brass/ceramic, passive: Murata 7BB-27-4, or PUI Audio AB2746B | 1 | Murata has withdrawn its disc, so buy it while shops have stock. The PUI one fits the same place, at 16 nF instead of 20 nF. A 35 mm disc does not fit beside the MEMS board. Tape on its flat brass side; never an active buzzer. |
| Load resistor | 1 MΩ | 1 | Parallel load across piezo; bleeds static charge. |
| DC-block capacitor | **1 µF non-polarised film** | 1 | Series with TRS Tip; blocks 2.5–4.5 V electret bias. |
| 3.5 mm TRS plug | With screw terminals: Adafruit 2790 | 1 | Tip = signal, Sleeve = GND, Ring = N/C. |
| USB sound card | ~2.2 kΩ mic input, 48 kHz: StarTech ICUSBAUDIOB, 62 × 27 × 12 mm | 1 | Pink mic jack. Measure it before you print the card tray. With C1 and the TRS plug. Not with the UMC202HD or UMC404HD. |
| Hi-Z buffer op-amp (optional) | Single-supply, rail-to-rail CMOS, very low input current | 1 | Sound card only: required for any 80–300 Hz use. A 1 MΩ instrument input does not need it. Not a classic TL072. |

## Path C — piezo → ESP32-S3 ADC (build 2)

**Not recommended** (owner, 30/12/2026): it has three open problems. See the [bench checks](../BENCH_CHECKS.md). Do not buy
these parts unless you settle them first.

**Do not buy these yet.** The bias has two open problems: see Path C in the [bench checks](../BENCH_CHECKS.md).

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Bias resistors | 1 MΩ (×2) | 2 | 1.65 V midpoint divider; ~16–19 Hz cutoff. NOT 100 kΩ. No third 1 MΩ across the piezo. |
| Series resistor | 10 kΩ | 1 | ADC pin protection. |
| Clamping diodes | BAT54S, two Schottky in one SOT-23 | 1 | Dual clamp to 3V3 / GND, on an SOT-23 adapter board. Not final. Not a 1N5819: it leaks too much here. |
| Low-leakage diode | BAV199 dual, SOT-23 | 1 | Compare on the bench; same adapter board. |
| Perfboard | 2.54 mm pitch, 40.6 × 27.9 mm: 16 × 11 holes | 1 | Try the circuit on a breadboard first. It feeds ADC1 on GPIO 4. |
| Socket, 2-way | JST XH, 2.5 mm, side-entry header, keyed | 1 | Takes the piezo's own plug, which then does not go into the hub. |

## Printed parts

Twelve separate prints, of which no build needs all. Only the arm for the Lightning adapter is joined to the phone
cradle, so a knock or a tug on any other one does not reach the phone through plastic. Every print is marked with its own name, is
one piece, and needs no supports. All fit the Bambu Lab A1's 256 mm bed. Sizes may still change once the real
parts are measured (gate 1).

| Print | Size (W × L) | Builds | Holds | Lies on the printer |
| --- | --- | --- | --- | --- |
| Phone cradle | 94 × 193 mm | all | The phone, on foam. The slot for the sensor wires is open at the top | Floor down |
| Cradle arm | 30 × 120 mm | all | The Lightning adapter in a foam saddle, and the audio lead at its end | Flat underside down |
| Sensor hatch | 61 × 40 mm | all | Closes the opening under the sensors | Outside face down |
| Hatch button, print two | 8 × 16 mm | all | Turns over the hatch to hold it shut | Plain face down, countersink up |
| Electronics base | 115 × 118 mm | all | Its trays and the sync board | Floor down |
| Hub tray | 51 × 61 mm | all | The breadboard, later the soldered board | Floor down |
| ESP32 tray | 34 × 94 mm | all | The ESP32-S3 | Floor down. 34 × 100 mm for the DevKitC-1 or the Waveshare. It is marked with its board |
| Path C tray | 49 × 40 mm | 2 | The Path C board, away from the ESP32-S3's antenna | Floor down |
| Button pod | 68 × 46 mm | all | SYNC, MARK and the light. Stands on its own | Floor down |
| Mixer tray | 50 × 49 mm | 1, 2, 3 | The mixer | Floor down |
| Card tray | 37 × 106 mm | 3 | The USB sound card | Floor down |
| Sensor jig | 72 × 45 mm | all | Nothing: it sets both sensors in place, and comes off before a take | Flat plate down, hooks up |

Leave 20 mm between the cradle's wall and the electronics base (12 mm at the wire rail). Every audio box
stands on the desk by itself, with its inputs towards you and its USB cable towards the laptop.

**Sync between the phone's sound and the piezo.** With the sound card these two have separate clocks, so
the physical taps stay essential. Two ways round it already exist: Path C, which records the piezo with the
accelerometer, or a UMC202HD or UMC404HD, which record all sound on one clock. No extra circuit is planned.

Buy these with the rig, so that the design uses their real sizes.

| Item | Spec | Qty | Notes |
| --- | --- | --- | --- |
| Foam for pads and bumpers | open-cell polyurethane, very soft: **CV40 of about 3 to 4 kPa**, at least 15 mm thick, 200 × 200 mm | 1 | CV40 (ISO 3386-1) is the figure that shops use. The 16–32 kPa in our calculations is another one, the foam's stiffness. The match rests on one published curve, so buy two or three kinds and test them (gate 2, foam). |
| Soft foam pads | cut to size, 15 mm tall | 6 | Under the rear glass. The phone touches only these and the bumpers. |
| Soft bumpers | same foam, cut to size | 6 | Four corners, two long edges. Clear of the ports and the Lightning plug. |
| Rubber feet | 3 mm high, 8 mm wide, self-adhesive | 12 to 20 | Four under each print that stands on the desk. Buy 25. They stop sliding and let air reach the vents. |
| Foam saddle and foam foot | same foam: 15 × 6 mm, two of 4 × 4 mm, all 11.5 mm long; and 12 × 12 mm, 6.5 mm tall | 1 set | For the arm. The saddle holds the adapter's socket; the foot steadies the arm while the rubber feet carry the cradle. |
| Thin foam tape | single-sided, 1.5–2 mm thick, about 10 mm wide | 1 roll | Under the sync board and the mixer. |
| Hook-and-loop tape | the kind that sticks to itself, any width | 0.5 m | Cut into strips 4 mm wide and about 100 mm long, to fit the 5 × 2.5 mm slots. Up to seven are needed: one wherever a cable is tied down. |
| Screws | Nylon, M3 × 6 mm | 4 or 5 | One holds each tray to the electronics base, and two hold the arm to the cradle. Turn a steel M3 screw in and out first to cut the thread, then fit the nylon one fingertip tight: 0.1 N·m at most. Buy 10. Non-magnetic. |
| Screws, countersunk | Nylon, M3 × 8 mm | 2 | One for each hatch button. The hole is about 2.6 mm: cut its thread with a steel screw first, as above. Buy 10. |

### What holds each part

| Part | Held by |
| --- | --- |
| Phone | Six foam pads and six foam bumpers. Nothing hard touches it. |
| Lightning adapter | Its plug in the phone, and its socket loosely in a foam saddle. Nothing hard touches it |
| Cradle arm | Two pegs and two nylon screws, on the cradle's lip |
| Sensors | Thin removable double-sided tape |
| Hub board, Path C board | Printed stops on all four sides, on their trays |
| ESP32-S3 | Two rests, a hook on each long side, four guides, and stops at both ends. Those beside the plug take the pull of the cable |
| Trays on the base | Two pegs and one nylon screw each |
| Sync board | Foam tape under it, between the base's outer wall and printed stops |
| Hatch | A sloped seat, a hook at one end and two turn-buttons at the other |
| Hatch buttons | A nylon screw each, up into a boss inside the cradle. They stay on when open |
| UMC202HD, UCA222, UMC404HD | Their own weight, on the desk |
| USB sound card | Two clips with lips, and a stop at each corner |
| Mixer | Foam tape under it, between printed stops |
| Pod board | Printed stops in the pod |
| Cables | One rail or U-shaped block each, and a strip of hook-and-loop, on the print the cable leaves or enters |

### Where foam tape helps, and where it does harm

| Place | Foam tape? |
| --- | --- |
| Under the mixer and the sync board | **Yes.** It stops them sliding and buzzing. |
| Under the phone | **No.** It is far firmer than the pads need. |
| Between a sensor and the glass | **No.** It is made to absorb the vibration we want to measure. |

There are six pads and six bumpers. None of them covers Apple's three patches on the rear or the
window in the side wall, where even plastic and foam should have the same thickness everywhere. The
foam's softness matters most: do the weight test in the [bench checks](../BENCH_CHECKS.md).

### Printer and filament at hand

Known since 31/12/2026. The printer is the one that every print is designed for.

| What | At hand | Use it like this |
| --- | --- | --- |
| Printer | Bambu Lab A1, 256 × 256 mm bed | Every print fits with a margin for a brim |
| Nozzles | 0.4 and 0.2 mm | **0.4 mm for everything.** The thinnest walls are 1.2 mm: three lines side by side. The 0.2 mm only takes longer |
| PETG | Clear, Creality, kept with desiccant and seldom used | For the final prints **and for their test pieces**. Dry it first, as its maker says: damp PETG strings and gets weak |
| PLA | Creality and unbranded, in nearly every colour | For the sensor jig only, which is its own test piece. **Not for the test pieces of PETG parts:** PLA shrinks differently, so a piece that fits in PLA proves nothing about PETG |
| Accuracy | Well under a millimetre by experience, not measured | The gate 3 test pieces give the figure. Our tightest play is 0.1 mm, at the ESP32's hooks, then 0.2 mm around the sensors |

The page shows the prints in lavender so that they stand out. It is not a filament to look for.

### Print material

| Choice | Use it for | Why |
| --- | --- | --- |
| **PETG**, first choice | All prints | Tough, slightly springy, so hooks and catches do not snap. Softens at about 65–75 °C. |
| **PLA+**, second choice | The sensor jig, or everything if PETG gives trouble. Then its test pieces are PLA+ as well | Easiest to print, stiff and accurate. Softens at about 52–55 °C and can sag slowly under a steady load, so keep it out of the sun and a hot car. |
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
| Mounting tape | Thin, clear, double-sided, **removable**, about 0.15 mm: 3M 9425 or similar | 1 | Holds both sensors on the glass. **3M 9425: put the liner side on the glass.** The other side is permanent. See below. |
| Prestik (adhesive putty) | thin dabs | — | Quick trials only. |
| Bluetooth headphones (alt) | — | 1 | Silences the speaker (rule 1), but the sound cannot be recorded. |

## Cables and wires

Lengths are for the cradle on a desk. Cut wires long and trim them once they are routed.

| From → to | Use | Length | Why |
| --- | --- | --- | --- |
| Accelerometer → hub | 6 silicone wires, 28–30 AWG, stranded | ~12 cm | Soft enough not to pull on the phone. 28 AWG is the safer choice: JST XH contacts need insulation at least 0.9 mm across, and some 30 AWG silicone wire is 0.8 mm. |
| Piezo → hub | The disc's own leads, or 30 AWG silicone, twisted together | ~12 cm | Twisting keeps hum out. |
| Hub → ESP32-S3 | 6 silicone wires, 26–28 AWG | ~8 cm | Short wires keep the fast clock clean. |
| Hub → sound card, or the INST input | Thin **shielded** audio cable, screen to the piezo's ground | under 1 m | The weakest signal on the rig. |
| Sync board → button pod | Soft 4-wire lead, keyed plug | 300–500 mm | A stiff or short lead would carry each press back to the rig. |
| Phone adapter → mixer | Shielded, 3.5 mm **stereo** plug at both ends. Its plug may be 35 mm long at most | 0.75–1 m | Tied at the end of the cradle's arm, so a tug stops there. |
| Mixer → audio box | Shielded lead, cut short: 6.35 mm mono (UMC202HD) or RCA (UCA222, white input) | ~15 cm | Its screen goes to the mixer's ground. |
| Phone adapter → UMC404HD | Shielded Y-cable | 1–2 m | |
| SYNC socket → mixer (UMC202HD), or audio box | Shielded, 3.5 mm **mono** plug | 0.5–2 m | To the mixer a stereo lead works as well: the ring touches nothing. |
| ESP32-S3 → laptop | Cable that carries **data**: USB-C at the board, or Micro-USB for the DevKitC-1. Plug body at most 12 × 18 mm | 1 m or less | A charge-only cable gives power but no COM port. A longer plug body runs into its tie. |
| Audio box → laptop | The cable that comes with it | — | |

Tie each cable to the print it leaves. The adapter's own cable is only 28.5 mm long, so it runs straight out:
lay its socket in the saddle 4 mm short of full stretch, so that the cable bows and never pulls. Keep the piezo cable at least 20 mm away from the buttons.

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
