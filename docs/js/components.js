// Inspector text for every part. Hardware numbers come from config.py via data.js.
import { rig, netlist } from './data.js';
import { BUY, SMALL_PARTS } from './small-parts.js';
import { PARENT, childrenOf, espBoard, familyOf, inSetup, partShown, sensorsAway, state } from './state.js';

const { device, phone, taptic, sensors, esp32_pins: pins } = rig;
const lra = rig.phone.taptic_engine;
const lraFromBottom = Math.round(rig.phone.length_mm - (lra.y_min_mm + lra.y_max_mm) / 2);
const [foamMin, foamMax] = rig.mounting_modes.face_down_foam.foam_thickness_mm;
export const FOAM_MM = (foamMin + foamMax) / 2;
export const PHONE_SIZE = `${phone.length_mm} × ${phone.width_mm} × ${phone.depth_mm.toFixed(2)}`;
const BAND = `${taptic.core_haptics_min_hz}–${taptic.core_haptics_max_hz} Hz`;

const khz = (hz) => `${hz / 1000} kHz`;
function describeSensor(model) {
  const s = sensors[model];
  const bandwidth = s.bandwidth_hz === null ? 'bandwidth unconfirmed'
    : `${s.bandwidth_hz >= 1000 ? khz(s.bandwidth_hz) : `only ~${Math.round(s.bandwidth_hz)} Hz`} bandwidth`;
  return `${model}: ${khz(s.odr_hz)}, ±${s.full_scale_g} g at ${Number(s.sensitivity_mg_per_lsb.toFixed(3))} mg/LSB, ${bandwidth}`;
}

// 'esp32.J1-18' -> the silkscreen name of that header pin.
function espPinName(end) {
  const [header, number] = end.split('.')[1].split('-');
  const name = netlist.esp32_headers[header][Number(number) - 1];
  return /^\d+$/.test(name) ? `GPIO ${name}` : name === 'G' ? 'GND' : name;
}
function describeNet(name, memsLabel) {
  const end = netlist.nets.find((n) => n.name === name).ends.find((e) => e.startsWith('esp32.'));
  return `ESP32-S3 [${espPinName(end)}, ${end.split('.')[1]}]  <-->  hub  <-->  MEMS [${memsLabel}]`;
}

// Which of the sensor's axes each axis of the phone reads, from the placement's matrix.
const phoneAxes = rig.placement.sensor_to_phone.map((row, i) => { const k = row.findIndex(Boolean); return `${'XYZ'[i]} = ${row[k] < 0 ? '−' : ''}${'XYZ'[k]} of the sensor`; }).join(', ');

// Short text for the part card and the labels. A label is the card's title: at most three words.
// The line holds at most 12 words and there are at most three facts. *warn* is for real risk only.
// Everything longer lives in COMPONENT_DB below and appears under "More".
const parts = rig.parts, [disc, otherDisc] = rig.piezo_discs;
const SHORT = {
  phone: ['iPhone 14 Plus', 'The phone being measured, without a case.', [`${PHONE_SIZE} mm`, `${device.mass_g} g`]],
  taptic: ['Taptic Engine', 'Makes the vibration you feel.', ['Lower right from rear', `~${lra.x_max_mm - lra.x_min_mm} × ${lra.y_max_mm - lra.y_min_mm} mm`]],
  cradle_shell: ['Phone cradle', 'Holds the phone screen-up without hard contact.', ['Stands alone', 'Soft pads', 'No supports']],
  cradle_pads: ['Pads', 'Stop vibration reaching the shell.', [`Target ${rig.cradle.pad_resonance_hz.join('–')} Hz`]],
  cradle_hatch: ['Sensor hatch', 'Opens to reach the sensors from below.', ['Two turn-buttons', `${rig.cradle.min_clearance_mm} mm clearance`]],
  sensor_connector: ['Sensor plugs', 'Unplug the sensors so the phone lifts out.', ['6-way and 2-way', 'Keyed', 'JST XH']],
  foam: ['Foam block', 'Reference mount for comparison.', [`${FOAM_MM} mm`, 'Open-cell']],
  cloth: ['Microfibre cloth', 'Protects the screen when face-down.', ['Foam rig only']],
  desk: ['Desk', 'Hard surface. Distorts readings.', ['Comparison only']],
  mems: ['Accelerometer', 'Measures movement on three axes.', [rig.default_sensor, 'Path A · SPI', khz(sensors[rig.default_sensor].odr_hz)], `${pins.logic_voltage} V only.`],
  piezo: ['Piezo disc', 'Picks up fast surface vibration.', ['Path B', `Ø${parts.piezo.size_mm[0]} mm`]],
  esp32: ['ESP32-S3', 'Reads the accelerometer and streams to the laptop.', [`GPIO ${pins.cs}–${pins.miso}`], 'Do not use the 5V pin.'],
  breadboard: ['Breadboard', 'Holds the prototype circuit.', ['830 points']],
  sensor_hub: ['Sensor hub', 'Joins the sensor wires and protects both ends.', ['Fuse', 'Series resistors', 'Spike clamps']],
  cap_1uf: ['Capacitor C1', 'Blocks DC from the sound card.', [`${rig.piezo_audio.dc_block_uf} µF film`, 'Non-polarised']],
  trs_plug: ['TRS plug', 'Connects the piezo to the sound card.', ['Tip signal', 'Ring empty']],
  soundcard: ['Sound card', 'Records the piezo.', [khz(rig.piezo_audio.sample_rate_hz), `${rig.piezo_audio.bit_depth}-bit`]],
  pathc_circuit: ['Path C circuit', 'Lets the ESP32-S3 record the piezo, with protection.', [`GPIO ${rig.piezo_adc.adc_gpio}`, `${rig.piezo_adc.bias_voltage} V`], `Never connect the piezo directly to GPIO ${rig.piezo_adc.adc_gpio}.`],
  lightning_adapter: ['Lightning adapter', 'Sends audio out so the speaker stays silent.', ['Integrity rule 1', `About ${rig.adapter.overall_mm} mm long`]],
  usb_cable: ['USB cable', 'Power and data to the laptop.', ['Must carry data']],
  laptop: ['Laptop', 'Records both streams.', ['Windows']],
  wire_3v3: ['3V3 wire'], wire_gnd: ['GND wire'], wire_sck: ['SCK wire'], wire_mosi: ['MOSI wire'], wire_miso: ['MISO wire'], wire_cs: ['CS wire'],
  wires_b: ['Path B wires'], wires_c: ['Path C wires']
};

export const COMPONENT_DB = {
  desk: {
    name: 'Solid Workbench Desk',
    path: 'mech', badge: 'Mechanical',
    role: 'Rigid reference work surface with a millimetre calibration grid. Resting the bare phone directly on a solid desk dumps Taptic energy into the table and adds high-frequency bounce chatter — use it only as the "bad" comparison.',
    spec: 'Surface: rigid matte slate\nGrid: 10 mm major / 2 mm minor',
    safety: 'Never capture real haptics directly on a hard desk — always isolate the phone on soft open-cell foam.'
  },
  foam: {
    name: `Open-Cell Acoustic Foam (${FOAM_MM} mm)`,
    path: 'mech', badge: 'Mechanical',
    role: 'Mechanically decouples the bare iPhone 14 Plus from the desk so the Taptic Engine (LRA) can vibrate freely without dumping energy into the table or bouncing.',
    spec: `Material: soft open-cell packaging/acoustic foam\nThickness: ${foamMin}–${foamMax} mm (${FOAM_MM} mm modelled)\nMode 1: one block under the screen, the measurement reference`,
    safety: 'Do NOT use hard closed-cell EVA foam — it behaves like a solid block and corrupts low-frequency readings.'
  },
  cloth: {
    name: 'Microfibre Cloth (Screen Protector)',
    path: 'mech', badge: 'Mode 1',
    role: 'Clean, lint-free microfibre layer between the Ceramic Shield screen and the foam in Mode 1 (face-down), protecting the glass without adding mechanical damping.',
    spec: 'Placement: over the foam, under the screen\nUsed in: Mode 1 (Face-Down) only',
    safety: 'Keep the cloth flat and grit-free — a trapped particle can scratch the Ceramic Shield.'
  },
  phone: {
    name: 'Bare iPhone 14 Plus (No Case)',
    path: 'mech', badge: 'Device Under Test',
    role: 'The capture target, measured bare so there is zero case damping between the Taptic Engine and the rear glass where the sensors sit. The LRA is assumed to oscillate laterally along the X-axis, across the width of the phone.',
    spec: `Size: ${PHONE_SIZE} mm | Mass: ${device.mass_g} g\nPort: ${device.port} | Front: ${device.front}\nRear: flat glass + internal MagSafe ring + top-left dual camera`,
    safety: 'Use X-Ray in the tool strip to see the Taptic Engine inside.'
  },
  taptic: {
    name: 'Taptic Engine (LRA)',
    path: 'mech', badge: 'Actuator',
    role: 'Custom Apple Linear Resonant Actuator at the lower right viewed from the rear, beside the battery and above the bottom loudspeaker. Its primary oscillation is assumed to be lateral (X-axis), across the device width; the first real take must confirm this.',
    spec: `Type: ${taptic.actuator_type}\nSize: ~${lra.x_max_mm - lra.x_min_mm} × ${lra.y_max_mm - lra.y_min_mm} mm | Centre: ~${lraFromBottom} mm above the bottom edge (±2 mm)\nPrimary axis: lateral ${taptic.primary_axis} (assumed)\nResonance: ~${taptic.resonance_min_hz}–${taptic.resonance_max_hz} Hz | Core Haptics band: ${BAND}`,
    safety: 'The lateral X-axis Taptic pulse must be cleanly separable from the vertical Z-axis finger strike — preserve all three MEMS axes.'
  },
  lightning_adapter: {
    name: 'Lightning → 3.5 mm Audio Adapter',
    path: 'mech', badge: 'Isolation',
    role: 'Plugged into the Lightning port to route stimulus audio out of the phone, silencing the bottom loudspeaker so it cannot bleed acoustically into the piezo contact mic. A Bluetooth headset is the wireless alternative.',
    spec: `From the phone outwards, in mm: tip ${rig.adapter.tip_mm} (inside the phone), plug housing ${rig.adapter.housing_mm}, sleeve ${rig.adapter.phone_sleeve_mm}, bendy cable ${rig.adapter.cable_mm}, sleeve ${rig.adapter.socket_sleeve_mm}, round socket ${rig.adapter.body_mm}\nAcross: housing ${rig.adapter.housing_width_mm}, sleeves ${rig.adapter.sleeve_diameter_mm}, cable ${rig.adapter.cable_diameter_mm}, socket ${rig.adapter.body_diameter_mm}\nRead from photos, not callipers: about 3 mm either way in all\nAssumed: ${rig.adapter.assumed.join(', ')}`,
    safety: 'Confirm that the speaker is truly silent before every session: record once with haptics off. The adapter must never pull on the phone.'
  },
  mems: {
    name: `${rig.default_sensor} 3-Axis MEMS Accelerometer`,
    path: 'A', badge: 'Path A: SPI',
    role: 'Captures calibrated 3-axis acceleration (g) on the lower rear glass close to the Taptic Engine, on thin double-sided tape. Separates lateral X Taptic pulses from vertical Z finger strikes. The chip faces away from the glass and the row with VIN is beside the piezo. The printed X arrow then points at the bottom edge and Y at the volume buttons: the axes are swapped into the phone\'s own afterwards.',
    spec: [`Board: ${rig.breakout.name}, ${rig.breakout.outline_mm.map((v) => v.toFixed(2)).join(' × ')} mm, ${rig.breakout.height_mm.toFixed(2)} mm high`, 'Two rows of holes. GND goes in the row with SDO', `Phone axes: ${phoneAxes}`, ...['ADXL345', 'LIS3DH', 'MPU-6500'].map(describeSensor)].join('\n'),
    safety: '3.3 V ONLY — 5 V exceeds the absolute maximum of both sensors (LIS3DH 4.8 V, ADXL345 3.9 V). LIS3DH High-Res rolls off inside the haptic band, so prefer the ADXL345 for ground truth. Never use the 8-bit Low-Power mode. The level shifters on the Adafruit board may be too slow for 3,200 Hz: test it before it goes on the phone.'
  },
  wire_3v3: {
    name: 'Red Silicone Wire — 3.3 V Power',
    path: 'A', badge: 'Path A: SPI',
    role: 'Supplies regulated 3.3 V from the ESP32-S3 to the MEMS breakout. Floppy 28–30 AWG silicone so it never tugs the phone.',
    spec: `${describeNet('3V3', 'VIN / 3V3')}\nGauge: 28–30 AWG slack silicone (~25 cm, cut to fit)`,
    safety: 'NEVER connect this wire to the ESP32 5V pin. Double-check with USB unplugged.'
  },
  wire_gnd: {
    name: 'Black Silicone Wire — Common Ground',
    path: 'A', badge: 'Path A: SPI',
    role: 'Shared electrical ground reference between the ESP32-S3 and the MEMS accelerometer.',
    spec: `${describeNet('GND', 'GND')}\nGauge: 28–30 AWG slack silicone (~25 cm, cut to fit)`,
    safety: 'A loose ground causes corrupted SPI readings — seat it firmly.'
  },
  wire_sck: {
    name: 'Orange Silicone Wire — SPI Clock (SCK)',
    path: 'A', badge: 'Path A: SPI',
    role: 'Carries the high-speed SPI clock from the ESP32-S3 to synchronise every data bit from the accelerometer.',
    spec: `${describeNet('SCK', 'SCL / SCK')}\nBus: default SPI2`,
    safety: 'Keep slack loops tidy to avoid picking up stray noise.'
  },
  wire_mosi: {
    name: 'Blue Silicone Wire — SPI MOSI (SDI)',
    path: 'A', badge: 'Path A: SPI',
    role: 'Sends register configuration commands (e.g. the 3,200 Hz rate and ±16 g range) from the ESP32-S3 to the sensor.',
    spec: `${describeNet('MOSI', 'SDA / SDI')}`,
    safety: 'Do not confuse SDA/SDI (MOSI) with SDO/SA0 (MISO).'
  },
  wire_miso: {
    name: 'Green Silicone Wire — SPI MISO (SDO)',
    path: 'A', badge: 'Path A: SPI',
    role: 'Streams raw 16-bit X, Y, Z acceleration samples back from the sensor to the ESP32-S3.',
    spec: `${describeNet('MISO', 'SDO / SA0')}`,
    safety: 'A legacy ESP32 DevKitC (non-S3) would use GPIO 19 instead of GPIO 13.'
  },
  wire_cs: {
    name: 'Purple Silicone Wire — Chip Select (CS)',
    path: 'A', badge: 'Path A: SPI',
    role: 'Driven LOW by the ESP32-S3 to switch the sensor into fast 4-wire SPI mode (instead of slow I²C).',
    spec: `${describeNet('CS', 'CS / NCS')}`,
    safety: 'CS must be driven actively by GPIO 10 for SPI mode to engage.'
  },
  breadboard: {
    name: '830-Point Solderless Breadboard',
    path: 'A', badge: 'Prototyping',
    role: 'Holds the ESP32-S3 dev board and the SPI wires while prototyping. The printed cradle uses soldered boards instead.',
    spec: 'Pitch: 2.54 mm | 830 tie-points\nPower rails: red (+3.3 V) & blue (GND)',
    safety: 'Each pin of the ESP32-S3 takes one wire: there is at most one free hole beside it.'
  },
  esp32: {
    name: rig.parts.esp32.name,
    path: 'A', badge: 'Path A: SPI',
    role: 'Reads the 3-axis MEMS over SPI thousands of times per second and streams live binary frames over native USB-CDC to the Windows laptop.',
    spec: `${pins.bus}: SCK=${pins.sck}, MOSI=${pins.mosi}, MISO=${pins.miso}, CS=${pins.cs} @ ${pins.logic_voltage} V\nAvoid: GPIO 35–37 (PSRAM) & 0, 3, 45, 46 (strapping)`,
    safety: 'The 5V pin (J1-21, marked red) sits directly beside GND. DO NOT USE. Always wire with USB unplugged.'
  },
  usb_cable: {
    name: 'USB Data Cable (ESP32-S3 → Laptop)',
    path: 'A', badge: 'Path A: SPI',
    role: 'Powers the ESP32-S3 and carries the high-speed USB-CDC acceleration stream to the laptop.',
    spec: 'Requirement: a cable that carries data',
    safety: 'Avoid charge-only cables — the board powers up but no COM port appears.'
  },
  piezo: {
    name: 'Passive Piezo Disc (27 mm)',
    path: 'B', badge: 'Path B: Piezo',
    role: 'Ultra-fast contact microphone on the lower rear glass (taped by its flat brass side), generating an analogue voltage proportional to surface flexing for 48 kHz transient/onset capture. Without a high-impedance buffer it is not a measure of the haptic band.',
    spec: [`Drawn: ${disc.name}, ${disc.plate_mm[0]} × ${disc.total_mm} mm, about ${disc.capacitance_nf} nF. Being withdrawn`, `Fits the same place: ${otherDisc.name}, ${otherDisc.plate_mm[0]} × ${otherDisc.total_mm} mm, about ${otherDisc.capacitance_nf} nF`, 'Red: silver centre (signal)', 'Black: outer brass rim (ground)', 'Use 27 mm: a 35 mm disc does not fit beside the MEMS board'].join('\n'),
    safety: 'Tape goes on the flat brass side. Press on the brass rim only: the ceramic cracks. Never buy an active DC buzzer.'
  },
  trs_plug: {
    name: '3.5 mm TRS Screw-Terminal Plug',
    path: 'B', badge: 'Path B: Piezo',
    role: 'A 1 MΩ parallel load across the piezo bleeds static charge; a 1 µF non-polarised film capacitor in series with the TRS Tip blocks the 2.5–4.5 V electret mic bias from cheap USB sound cards. Without a high-impedance buffer this path is for onsets only.',
    spec: 'Tip (L): piezo red → 1 MΩ node → 1 µF cap → Tip\nRing (R): N/C — LEAVE EMPTY\nSleeve (⏚): piezo black / ground\nDrawn: Adafruit 2790, 42.4 mm long, 19 mm wide\nParts: 1 MΩ 1/4 W + 1 µF non-polarised film',
    safety: 'Leave Ring (R) disconnected — many PC pink mic jacks carry bias power on Ring.'
  },
  cap_1uf: {
    name: '1 µF Non-Polarised Film Capacitor (C1)',
    path: 'B', badge: 'Path B: Piezo',
    role: 'Series DC-blocking capacitor between the 1 MΩ node and the 3.5 mm TRS Tip. It stops the USB sound card\'s 2.5–4.5 V electret bias reaching the piezo while passing fast onsets. Into a bare ~2.2 kΩ mic input the piezo itself rolls off below ~3.7 kHz, so this unbuffered path is onset-only.',
    spec: 'Value: 1 µF, non-polarised (film)\nPlacement: in series with TRS Tip (signal)\nResult: clean 48 kHz transient capture',
    safety: 'Use a non-polarised film cap — an electrolytic here will distort and may leak DC.'
  },
  soundcard: {
    name: 'USB Sound Card Dongle (Pink Mic Jack)',
    path: 'B', badge: 'Path B: Piezo',
    role: 'Provides a dedicated 3.5 mm pink microphone input at 48 kHz and isolates the laptop\'s built-in audio chip from piezo spikes.',
    spec: `Input: pink 3.5 mm TRS mic jack (~2.2 kΩ)\nSample rate: 48,000 Hz, 16-bit\nDrawn: StarTech ICUSBAUDIOB, ${rig.parts.soundcard.size_mm.join(' × ')} mm. The places of its sockets are assumed`,
    safety: 'Do NOT substitute a 1-to-2 headphone splitter — it will not break out the mic channel.'
  },
  pathc_circuit: {
    name: 'Path C: Piezo → ESP32-S3 ADC',
    path: 'C', badge: 'Path C: ADC',
    role: 'Lets the ESP32-S3 record the piezo itself, on the same clock as the motion. It holds the piezo at a 1.65 V midpoint (so ADC1 reads both halves) and clamps spikes with two Schottky diodes before GPIO 4. This circuit has open questions: see Path C in the bench checks before you buy its parts.',
    spec: 'R2 = 1 MΩ (3V3 → node A), R3 = 1 MΩ (node A → GND) → 1.65 V, ~16–19 Hz cutoff (NOT 100 kΩ)\nNo extra 1 MΩ load across the piezo: it would pull the bias down to 1.10 V\nR4 = 10 kΩ series protection\nD1/D2 = Schottky → 3V3 / GND: BAT54S rather than 1N5819\nOut: node B → ESP32-S3 GPIO 4 (ADC1)',
    safety: 'Bare piezo drops can hit 20–50 V. Diode leakage shifts the 1.65 V midpoint, so measure it before settling on a diode.'
  },
  cradle_shell: {
    name: 'Phone Cradle',
    path: 'mech', badge: 'Main Rig',
    role: 'Holds the phone screen-up and usable. The phone floats on soft pads and never touches hard plastic, which would damp it and add rattle. Nothing else touches it. The slot for the sensor wires is open at the top, so the phone lifts out with its plugs still on.',
    spec: `On the printer: ${rig.prints.phone_cradle.on_bed.toLowerCase()}, no supports\nPhone bay: ${rig.cradle.bay_outside_mm.map((v) => v.toFixed(0)).join(' × ')} mm outside | Height: ${rig.cradle.height_mm.toFixed(1)} mm\nWalls end ${rig.cradle.wall_drop_mm} mm lower than the model's glass: the real phone settles into its foam\nGap to phone: ${rig.cradle.wall_gap_mm} mm | Wall and floor: ${rig.cradle.wall_mm} mm\nCavity under the rear glass: ${rig.cradle.cavity_depth_mm} mm`,
    safety: 'Measure the real parts before you print. Use nylon or brass fasteners near the phone, never steel or magnets.'
  },
  cradle_pads: {
    name: 'Printed Cradle: Soft Pads',
    path: 'mech', badge: 'Main Rig',
    role: 'Replaceable open-cell foam strips that carry the phone near its perimeter, clear of the camera, the ports and the sensor cavity. The one in the middle of the bottom edge steadies the phone while you type. Soft bumpers at all four corners and on both long edges stop it sliding, also while the Lightning plug goes in.',
    spec: `Target resonance of phone on pads: ${rig.cradle.pad_resonance_hz.join('–')} Hz`,
    safety: 'Avoid the top right corner of the screen, above the camera: about half a newton, a normal light tap, starts to lift the phone there. Check the resonance with a tap test.'
  },
  cradle_hatch: {
    name: 'Printed Cradle: Sensor Hatch',
    path: 'mech', badge: 'Main Rig',
    role: 'A removable plate under the sensors, so they can be reached without lifting the phone out. It lies in a sloped seat, hooks over the floor at one end, and two turn-buttons hold the other. Turn them outwards with a finger, and it swings down and out.',
    spec: `Size: ${rig.cradle.modules_mm.sensor_hatch.map((v) => Math.round(v)).reverse().join(' × ')} mm\nOn the printer: ${rig.prints.sensor_hatch.on_bed.toLowerCase()}, no supports\nSeat: ${rig.cradle.hatch_ledge_mm} mm, sloped at 45°\nClearance around sensors and wires: at least ${rig.cradle.min_clearance_mm} mm`,
    safety: 'Nothing on the phone may touch the hatch: it would become part of the measurement.'
  },
  sensor_connector: {
    name: 'Keyed Plugs: Sensors to Hub',
    path: 'mech', badge: 'Sensor hub',
    role: 'The accelerometer has a 6-way plug and the piezo its own 2-way plug, which goes into the hub on Path B and into the Path C board on Path C. The two differ, so neither can go into the other\'s socket or in backwards. Pull both, open the tie on the rail, and the phone lifts out with its sensors still on.',
    spec: `JST XH, ${parts.sensor_connector.notes}\n6-way, pins 1 to 6: GND, SDO, SCL, SDA, CS, VIN\n2-way, pins 1 and 2: ceramic, brass`,
    safety: 'Unplug USB before joining or parting the 6-way plug. Check each pin against the drawing: ready-made leads differ in colour order.'
  },
  sensor_hub: {
    name: 'Sensor Hub: Fuse, Resistors and Clamps',
    path: 'A', badge: 'Sensor hub',
    role: 'All eight sensor wires land here. One half carries the accelerometer: a resettable fuse and two capacitors on its 3.3 V, and a resistor in each signal wire. On Path B the other half carries the piezo: R1 and two diodes that hold down spikes. The two halves do not share a ground. Try it on a 170-point breadboard first, then solder it in the same places.',
    spec: `Size: ${rig.hub.board_mm.join(' × ')} mm, 17 rows of holes\nFuse: holds ${rig.hub.fuse_hold_ma} mA, trips at ${rig.hub.fuse_trip_ma} mA\nWorst signal fault: ${(pins.logic_voltage / rig.hub.signal_series_ohms * 1000).toFixed(0)} mA`,
    safety: 'Do the checks before first power, in the bench list, every time you change a wire. They catch mistakes that a fuse cannot.'
  },
  wires_b: {
    name: 'Path B Wires',
    path: 'B', badge: 'Path B: Piezo',
    role: 'Piezo leads to the hub, then signal and ground to the audio box or the 3.5 mm plug.',
    spec: 'Red: piezo ceramic (signal)\nBlack: piezo brass (ground)\nWhite: C1 → Tip, only with the sound card',
    safety: 'Use thin shielded cable from the hub to the audio input: plain wire picks up hum.'
  },
  wires_c: {
    name: 'Path C Wires',
    path: 'C', badge: 'Path C: ADC',
    role: 'Bias, clamp and signal wiring from the piezo to the ESP32-S3 ADC. It replaces Path B while shown.',
    spec: 'Red: piezo ceramic → node A, and 3V3 (J1-2)\nBlack: piezo brass and GND (J3-1)\nYellow: node B → GPIO 4 (J1-4)',
    safety: 'GPIO 4 connects to node B, after the 10 kΩ resistor and clamp. Never to node A.'
  },
  laptop: {
    name: 'Windows Laptop (Dual-Stream Data Logger)',
    path: 'mech', badge: 'Data Logger',
    role: `Logs the ${khz(sensors[rig.default_sensor].odr_hz)} calibrated MEMS SPI stream and the 48 kHz piezo audio track together, corrected for clock drift via the Start and End sync taps.`,
    spec: 'Stream 1: motion, over USB\nStream 2: sound at 48 kHz\nSync: sharp tap at start AND end of every take',
    safety: 'Verify both the ESP32 COM port and the USB microphone appear in Windows before mounting the phone.'
  }
};
Object.entries(COMPONENT_DB).forEach(([id, meta]) => {
  const [title, line = '', facts = [], warn = ''] = SHORT[id];
  Object.assign(meta, { label: title, line, facts, warn, buy: BUY[id] ?? BUY.wire });
});
Object.entries(SMALL_PARTS).forEach(([id, { card: [title, line = '', facts = [], warn = ''], ...meta }]) => {
  COMPONENT_DB[id] = { ...meta, label: title, line, facts, warn, buy: meta.buy ?? `Comes with: ${COMPONENT_DB[PARENT[id]]?.label ?? 'the cradle'}` };
});

// The part that owns a wire end, such as 'mems.SCL'.
const OWNERS = { c1: 'cap_1uf', trs: 'trs_plug', mixer: 'mixer_board', mixer_in: 'mixer_jack', mixer_plug: 'phone_lead', mixer_sync: 'mixer_sync_jack', mixer_sync_plug: 'sync_lead', base: 'control_board', pod: 'pod_plug', hub: 'sensor_hub', hub_a: 'sensor_connector', hub_b: 'sensor_connector', hub_c: 'sensor_connector', phone: 'lightning_adapter', phone_plug: 'phone_lead', sync_plug: 'sync_lead', sync: 'sync_socket',
  sw1: 'button_sync', sw2: 'button_mark', led1: 'status_led', umc: 'umc404hd', umc202: 'umc202hd', uca: 'uca222' };
export const partOfEnd = (end) => OWNERS[end.split('.')[0]] ?? end.split('.')[0];
// The inspector entry of a net's wires.
export const partOfNet = (net) => ({ USB_DATA: 'usb_cable', USB_AUDIO: 'usb_audio', USB_UMC: 'usb_audio', USB_UMC202: 'usb_audio', USB_UCA: 'usb_audio', AUDIO_OUT: 'lightning_adapter' })[net.name]
  ?? (net.path === 'A' ? `wire_${net.name.replace(/_S$/, '').toLowerCase()}` : `wires_${net.path.toLowerCase()}`);
// Joints on the hub's own board. On the breadboard its metal strips and jumpers join them.
const ON_HUB = /^(hub|hub_[ab]|f1|r1|r1[0-3]|c[1-3]|d[34])\./;
// A wire is drawn when it, and the parts at both its ends, are in the scene.
// Without the phone's sound, the mixer keeps only what the sync pulse needs: the mix, its ground and the lead to the box.
const phonesOwn = (net) => net.path === 'audio' && !/^(PHONE_MIX_TWO|MIX_GND_TWO|USB_)/.test(net.name);
export const wireShown = ({ net, from, to }) => inSetup(net.setups) && !(phonesOwn(net) && !state.paths.P)
  && partShown(partOfNet(net)) && partShown(partOfEnd(from)) && partShown(partOfEnd(to))
  && !state.missing?.has(`wire:${from}>${to}`) && !(state.hubBuild === 'breadboard' && ON_HUB.test(from) && ON_HUB.test(to))
  && !(sensorsAway() && [from, to].some((end) => /^(mems|piezo)\./.test(end)));
export const netAvailable = (net) => net.ends.slice(1).some((to, i) => wireShown({ net, from: net.ends[net.star ? 0 : i], to }));

const END_NAMES = { 'piezo.ceramic': 'Piezo ceramic', 'piezo.brass': 'Piezo brass', 'trs.tip': 'Tip', 'trs.sleeve': 'Sleeve',
  'phone.lightning': 'Lightning port', 'lightning_adapter.plug': 'Adapter', 'led1.anode': 'Light long leg', 'led1.cathode': 'Light short leg',
  'hub.mic': 'Hub signal out', 'hub.inst': 'Hub signal out', 'hub.shield': 'Hub shield out', 'mixer.gnd': 'Mixer GND', 'uca.left': 'Left centre', 'uca.left_gnd': 'Left ring', 'uca.right': 'Right centre', 'uca.right_gnd': 'Right ring' };
const OWNER_NAMES = { base: 'Base GND', hub: 'Hub GND', sw1: 'SYNC button', sw2: 'MARK button', esp32: 'ESP32-S3', umc: 'UMC404HD', umc202: 'UMC202HD', uca: 'UCA222', soundcard: 'Sound card', laptop: 'Laptop' };
const PLUG_NAMES = { pod: 'Pod pin', mixer_plug: 'Mixer plug', mixer_in: 'Mixer socket', mixer_sync_plug: 'Mixer plug', mixer_sync: 'Mixer sync socket', hub_a: '6-way pin', hub_b: '2-way pin', hub_c: '2-way pin', phone_plug: 'Plug', sync_plug: 'Plug', sync: 'Socket' };
function endName(end) {
  if (END_NAMES[end]) return END_NAMES[end];
  const [owner, contact] = end.split('.');
  if (PLUG_NAMES[owner]) return `${PLUG_NAMES[owner]} ${contact}`;
  if (/^in\d/.test(contact)) return `Input ${contact[2]} ${contact.slice(4)}`;
  if (contact.startsWith('USB')) return `${OWNER_NAMES[owner]} USB`;
  return owner === 'esp32' ? espPinName(end) : owner === 'mems' ? contact : OWNER_NAMES[owner] ?? owner.toUpperCase();
}
export const netTitle = (name) => `${name.replace(/^BTN_(\w+)_S$/, '$1 button').replace(/_S$/, ' sensor').replace(/_(C|ONE|SMALL|TWO)$/, '').replaceAll('_', ' ')} wire`;
// Card text for one wire: its net name and the pins it joins.
export function netCard(name) {
  const net = netlist.nets.find((n) => n.name === name);
  const warn = name.startsWith('3V3') ? `${pins.logic_voltage} V only.` : name === 'ADC' ? SHORT.pathc_circuit[3] : '';
  // A card has little room, so it leaves out the joints between a board and its lead.
  const ends = net.ends.filter((end) => !/^(hub\.(mic|inst|shield)|base\.gnd)$/.test(end));
  return { ...COMPONENT_DB[partOfNet(net)], name: netTitle(name), line: ends.map(endName).join(' → '), facts: [], warn };
}
// Card text for any selection: a part ID, or 'net:SCK' for one wire.
// A print that has to fit a bought part says so until that part is measured, in PARTS in config.py.
export const measureFirst = (print) => { const wait = rig.prints[print]?.measure_first ?? []; return wait.length ? `Measure first: ${wait.join(', ')}.` : ''; };
export function cardFor(id) {
  if (id.startsWith('net:')) return netCard(id.slice(4));
  const card = { ...detailsFor(id), name: COMPONENT_DB[id].label };
  if (id === 'piezo') card.facts = [`Path ${state.paths.C ? 'C' : 'B'}`, ...card.facts.slice(1)];
  card.warn ||= measureFirst(Object.keys(rig.prints).find((key) => rig.prints[key].part === id));
  return card;
}
// The long text of a part. The piezo feeds either the sound card or the ESP32-S3.
export const detailsFor = (id) => (id === 'piezo' && state.paths.C ? { ...COMPONENT_DB.piezo, role: PIEZO_ON_PATH_C } : { ...COMPONENT_DB[id], ...ofBoard[id]?.(espBoard()) });
// What the chosen ESP32-S3 board changes. Every figure comes from its entry in config.py.
const sideOf = ({ sockets }) => { const { x_mm: x } = sockets.find((s) => s.native); return x < 0 ? 'left' : x > 0 ? 'right' : 'middle'; };
const cableOf = (b) => (b.connector === 'USB-C' ? 'USB-C' : 'Micro-USB');
const ONE_SOCKET = 'The one socket carries both: a hub chip on the board splits it, so Windows shows two COM ports.';
const ofBoard = {
  esp32: (b) => ({
    facts: [b.name, `GPIO ${pins.cs}–${pins.miso}`, `${b.sockets.length > 1 ? 'Two' : 'One'} ${b.connector}`],
    name: `ESP32-S3-N16R8 board: ${b.name}`,
    spec: `Board: ${b.name}, by ${b.maker}\nSize: ${b.size_mm[0].toFixed(2)} × ${b.size_mm[1].toFixed(2)} mm, ${b.overall_mm.toFixed(1)} with ${b.antenna_overhang_mm ? 'the antenna' : 'the socket'}\nHeader rows: ${b.row_spacing_mm.toFixed(2)} mm apart\n${COMPONENT_DB.esp32.spec}\nLight: GPIO ${b.light_gpio} | Regulator: ${b.regulator_type}\nMeasure the board in your hand`,
    safety: `The 5V pin (J1-21, marked red) sits directly beside GND. DO NOT USE. ${b.five_volt} Always wire with USB unplugged.`,
    buy: `One ${b.name} by ${b.maker}, version N16R8, with its header pins soldered on`
  }),
  esp32_usb: (b) => ({
    ...(b.sockets.length > 1 ? {} : { facts: ['The only socket'] }),
    spec: `Type: ${b.connector}\nPlace: ${sideOf(b)}, with the antenna at the top\nAppears in Windows as a COM port`,
    safety: b.sockets.length > 1 ? 'Read the print on your own board. The two sockets are the other way round on some boards.' : `${ONE_SOCKET} Use the one named USB JTAG/serial.`
  }),
  esp32_uart: (b) => ({ facts: [`Marked ${b.sockets.find((s) => !s.native)?.label ?? 'UART'}`], spec: `Type: ${b.connector}\nConverter: ${b.uart_chip}\nNot used while recording` }),
  esp32_5v: (b) => ({ role: `${b.five_volt} The accelerometer and every signal here run at 3.3 V.` }),
  usb_cable: (b) => ({
    facts: [cableOf(b), 'Must carry data'], spec: `Board end: ${cableOf(b)}\nLaptop end: whatever your laptop takes\nRequirement: a cable that carries data`,
    buy: `One ${cableOf(b)} cable that carries data, not only power, 1 m or less`
  }),
  esp32_tray: (b) => ({
    facts: [`For the ${b.title}`, 'Two hooks', 'End stops'],
    spec: `Size: ${[b.tray_mm[1], b.tray_mm[0]].map(Math.round).join(' × ')} mm, for the ${b.name}\nMarked: ${rig.prints.esp32_tray.label} ${b.tray_mark}\nOn the printer: floor down, no supports\nAnother board needs only another tray: the base stays the same`
  }),
  breadboard: (b) => ({
    safety: b.free_holes[1] ? COMPONENT_DB.breadboard.safety
      : 'This ESP32-S3 board is wide. Only the side with 3V3 has free holes. On the other side, three flat jumpers under it bring GND out past its ends.'
  })
};
const PIEZO_ON_PATH_C = `Contact microphone on the lower rear glass (taped by its flat brass side). On Path C the ESP32-S3 reads it on GPIO ${rig.piezo_adc.adc_gpio}, through the bias and clamp circuit.`;

// --- The full window: wiring with pin names, and the parts it joins ---
const inUse = (net) => inSetup(net.setups) && (net.path !== 'B' || !state.paths.C) && (net.path !== 'C' || state.paths.C);
function netsOf(id) {
  if (id.startsWith('net:')) return netlist.nets.filter((n) => `net:${n.name}` === id);
  const family = familyOf(id);
  const mine = netlist.nets.filter((n) => family.includes(partOfNet(n)) || n.ends.some((end) => family.includes(partOfEnd(end))));
  const active = mine.filter(inUse);
  return active.length ? active : mine;   // a part of the other setup or path still shows its own wiring
}
const pinCode = (end) => (end.startsWith('esp32.J') ? ` (${end.split('.')[1]})` : '');
export const wiringOf = (id) => netsOf(id).map((net) => [netTitle(net.name).replace(/ wire$/, ''), net.ends.map((end) => endName(end) + pinCode(end)).join(' → ')]);
export function relatedTo(id) {
  const part = id.startsWith('net:') ? null : id;
  const linked = netsOf(id).flatMap((n) => n.ends.map(partOfEnd));
  const own = part ? [PARENT[part], ...childrenOf(part)] : [];
  return [...new Set([...own, ...linked])].filter((other) => other && other !== part && COMPONENT_DB[other]);
}
