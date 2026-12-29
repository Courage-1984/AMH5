// Inspector text for the small parts, the buttons and the audio boxes, and what to buy for every part.
// card: [title of at most 3 words, line of at most 12 words, at most 3 facts, warning only for real risk].
import { rig } from './data.js';

const { controls, hub, parts, cradle, phone, audio_setups: setups } = rig;
const mm = (size) => `${size.join(' × ')} mm`;
const rand = ([low, high]) => `R${low.toLocaleString('en-GB')}–R${high.toLocaleString('en-GB')} (checked 29/12/2026)`;
const kilo = (ohms) => `${ohms / 1000} kΩ`;
const inputs = (setup) => setup.inputs.map(({ socket, source }) => `${socket}: ${source}`).join('\n');
const one = setups.one_box, small = setups.small_box;
const resistor = (name, value, line, role, bands, path, safety = 'Measure it with a multimeter before soldering.') => ({
  card: [`Resistor ${name}`, line, [value]], path, name: `${name}: ${value} Resistor`, role,
  spec: `Value: ${value}, 1/4 W\nColour bands: ${bands}\nEither way round is correct`, buy: `One ${value} resistor, 1/4 W`, safety
});
const diode = (name, line, role, safety) => ({
  card: [`Diode ${name}`, line, ['1N5819', 'Not final']], path: 'C', name: `${name}: Schottky Clamp Diode`, role,
  spec: 'Type: 1N5819\nThe light band marks the cathode\nAlternatives: BAT54S, or BAV199 for low leakage', buy: 'One 1N5819. Buy a BAV199 too, to compare on the bench', safety
});

const capacitor = (name, value, line, role) => ({
  card: [`Capacitor ${name}`, line, [value, 'Ceramic']], path: 'A', name: `${name}: ${value} Ceramic Capacitor`, role,
  spec: `Value: ${value}, 10 V or more\nEither way round is correct`, buy: `One ${value} ceramic capacitor, 10 V or more`, safety: 'Do not use an electrolytic: it fails if it is fitted backwards.'
});
const clamp = (name, way) => ({
  card: [`Diode ${name}`, 'Holds piezo spikes to about one volt.', [hub.piezo_clamp_diode]], path: 'B', name: `${name}: Spike Clamp Diode`,
  role: 'A knock on a piezo can make 20–50 V. D3 and D4 sit across it in opposite directions, so a spike either way is carried off before the audio input sees it. Normal signals are far below their opening voltage.',
  spec: `Type: ${hub.piezo_clamp_diode}\nThis one: ${way}\nThe black band marks the cathode`, buy: `One ${hub.piezo_clamp_diode}`, safety: 'The two bands must point opposite ways. The same way round would clip half of every spike only.'
});

export const SMALL_PARTS = {
  // On the phone
  phone_cameras: {
    card: ['Rear cameras', 'Raised lenses that no pad may touch.', [`${phone.camera_lens_height_mm} mm proud`]], path: 'mech', name: 'Rear Cameras and Flash',
    role: 'The two lenses and the flash stand proud of the rear glass. The cradle leaves a pocket around them, so the phone never rests on a lens.',
    spec: `Lens height above the glass: ${phone.camera_lens_height_mm} mm\nPlateau height: ${phone.camera_plateau_height_mm} mm\nPocket in the cradle: ${cradle.camera_pocket_mm.join(' × ')} mm`,
    safety: 'Look from below: nothing may touch the lenses.'
  },
  phone_port: {
    card: ['Lightning port', 'Takes the adapter that carries sound out.', ['Digital, not analogue', 'Also charges']], path: 'mech', name: 'Lightning Port',
    role: 'The only wired way in or out of this phone. The port itself is digital: a small converter inside the adapter makes the analogue sound. It offers no vibration signal, so haptics must be measured with sensors.',
    spec: `Clear space needed around the plug: ${phone.lightning_keepout_mm[0]} × ${phone.lightning_keepout_mm[1]} mm, ${phone.lightning_keepout_mm[2]} mm outwards`,
    safety: 'Push the plug in before the phone goes into the cradle, or hold the phone while you do.'
  },
  phone_speaker: {
    card: ['Bottom loudspeaker', 'Must stay silent during a take.', ['Integrity rule 1']], path: 'mech', name: 'Bottom Loudspeaker Holes',
    role: 'Sound from this speaker shakes the glass and would be recorded as if it were haptics. Plugging in the Lightning adapter sends the sound elsewhere.',
    spec: `Holes: ${phone.bottom_ports_speaker_x_mm[2]}, each ${phone.bottom_port_diameter_mm} mm wide`,
    safety: 'Record once with haptics off. The piezo trace must stay flat.'
  },
  phone_mics: {
    card: ['Microphones', 'Keep pads and tape off these holes.', ['Bottom and rear']], path: 'mech', name: 'Phone Microphones',
    role: 'Small holes at the bottom edge and beside the cameras. They are not used for the capture, but they must not be blocked.',
    spec: `Bottom holes: ${phone.bottom_ports_mic_x_mm[2]}, each ${phone.bottom_port_diameter_mm} mm wide\nRear hole: ${phone.rear_mic.diameter_mm} mm wide`,
    safety: 'No foam or tape over the holes.'
  },
  phone_buttons: {
    card: ['Phone buttons', 'The cradle wall dips so you can press them.', ['Volume, mute, side']], path: 'mech', name: 'Side, Volume and Mute Controls',
    role: 'The volume buttons and mute switch are on one long edge, the side button on the other. The cradle walls are lower beside them.',
    spec: `Lowered wall by the volume buttons: ${cradle.button_scallop_y_mm.join('–')} mm from the top\nLowered wall by the side button: ${cradle.side_button_scallop_y_mm.join('–')} mm from the top`,
    safety: 'Set the mute switch the same way for every take: it can change which haptics play.'
  },
  sim_tray: {
    card: ['SIM tray', 'Not used. Shown so you can find your bearings.', []], path: 'mech', name: 'SIM Tray',
    role: 'A flat tray on the volume-button edge. The capture does not use it.', spec: 'Sits level with the frame', safety: 'Keep the tray fully in: a loose one can rattle.'
  },
  magsafe: {
    card: ['MagSafe ring', 'Magnets inside the phone, behind the glass.', ['Switch: Layers menu']], path: 'mech', name: 'MagSafe Magnet Ring',
    role: 'A ring of magnets under the rear glass. Steel or magnets near it would pull on the phone and disturb the measurement, so the sensors sit below it.',
    spec: "Drawn inside Apple's 57.5 mm keep-out circle", safety: 'Use nylon or brass screws near the phone, never steel.'
  },
  keep_outs: {
    card: ['Keep-out zones', 'Areas where Apple allows no metal or magnets.', ['Red: no metal', 'Purple: no magnets']], path: 'mech', name: "Apple's Keep-Out Zones",
    role: 'Antennas, wireless charging and the compass sit behind these areas. The sensors and their wires stay outside every one.',
    spec: `Zones on the rear: ${rig.keep_outs.length}\nZone on the camera-side edge: ${rig.side_wall_keepout_y_mm.join('–')} mm from the top`,
    safety: 'Turn on Keep-outs in the Layers menu before moving a sensor.'
  },
  mount_tape: {
    card: ['Mounting tape', 'Thin tape that holds the sensors to the glass.', [`${rig.mount_layer_mm} mm thick`, 'Comes off cleanly']], path: 'mech', name: 'Removable Double-Sided Tape',
    role: 'A thin, even layer passes vibration to the sensor. Thick, soft layers such as putty or foam tape act as a spring, so Prestik is for quick trials only.',
    spec: `Thickness: about ${rig.mount_layer_mm} mm\nUnder the whole accelerometer board, over its insulating film\nUnder the whole brass side of the piezo`,
    buy: '3M 9425 or another thin, clear, removable double-sided tape. Not foam tape',
    safety: 'Removable side on the phone. Test it on spare glass for a day first. To take it off, slide thread or dental floss behind the sensor: never lever against the glass.'
  },
  // On the ESP32-S3
  esp32_usb: {
    card: ['USB socket', 'The correct socket: plug the laptop in here.', ['Marked USB']], path: 'A', name: 'ESP32-S3 USB Socket (native)',
    role: 'Connects straight to the chip, fast enough for the full accelerometer stream. It also powers the board.',
    spec: 'Type: USB-C\nAppears in Windows as a COM port', safety: 'Read the print on your own board: the two sockets may be the other way round.'
  },
  esp32_uart: {
    card: ['UART socket', 'Leave this one empty.', ['Marked UART or COM']], path: 'A', name: 'ESP32-S3 UART Socket',
    role: 'Goes through a slower converter chip. It is only a fallback for loading firmware.',
    spec: 'Type: USB-C\nNot used while recording', safety: 'If no data arrives, check that the cable is not in this socket.'
  },
  esp32_5v: {
    card: ['5V pin', 'Capped, because it sits right beside GND.', ['J1-21', 'Never connect'], 'Would destroy the accelerometer.'], path: 'A', name: '5V Pin: Do Not Use',
    role: 'Carries 5 V from the USB cable. The accelerometer and every signal here run at 3.3 V.', spec: 'Position: J1-21, between GPIO 14 and GND',
    buy: 'A piece of heat-shrink or an empty jumper housing', safety: 'Fit the cap before you wire anything else.'
  },
  // Path B and C components
  r1: resistor('R1', '1 MΩ', 'Lets charge drain away from the piezo.', 'Sits across the two piezo leads. Without it, charge builds up on the disc and the signal drifts.', 'brown, black, green', 'B'),
  f1: {
    card: ['Fuse F1', 'Cuts the accelerometer supply if something shorts.', [`Trips at ${hub.fuse_trip_ma} mA`, 'Resets itself']], path: 'A', name: 'F1: Resettable Fuse',
    role: 'Sits in the red 3.3 V wire. A short makes it hot, and its resistance shoots up until the power is off and it has cooled. The accelerometer needs far less than 1 mA, so it never trips in normal use.',
    spec: `Holds: ${hub.fuse_hold_ma} mA\nTrips: ${hub.fuse_trip_ma} mA, within seconds\nResistance: ${hub.fuse_min_ohms}–${hub.fuse_max_ohms} Ω\nEither way round is correct`,
    buy: `One ${hub.fuse_model}, with wire legs`, safety: 'It takes seconds to act, so it limits damage and does not replace the checks before first power.'
  },
  ...Object.fromEntries([['r10', 'SCK', 'clock'], ['r11', 'MOSI', 'command'], ['r12', 'MISO', 'data'], ['r13', 'CS', 'select']].map(([id, net, what]) => [id,
    resistor(id.toUpperCase(), `${hub.signal_series_ohms} Ω`, `Protects the ${what} wire if it is shorted.`, `Sits in the ${net} wire. If that wire touches ground or 3.3 V, the ESP32-S3 pin carries about ${Math.round(3300 / hub.signal_series_ohms)} mA, which it can take. It also calms the sharp edges of the signal.`, 'red, red, brown', 'A')])),
  c2: capacitor('C2', '10 µF', 'Steadies the accelerometer supply.', 'Holds a small reserve, so slow dips in the 3.3 V do not reach the accelerometer.'),
  c3: capacitor('C3', '100 nF', 'Removes fast noise from the supply.', 'Works beside C2 and catches the fast noise that C2 is too slow for.'),
  d3: clamp('D3', 'anode towards the ceramic wire'),
  d4: clamp('D4', 'cathode towards the ceramic wire'),
  r2: resistor('R2', '1 MΩ', 'Pulls the piezo signal up towards 3.3 V.', 'With R3 it holds the signal halfway, at 1.65 V, so the input can see both directions of movement.', 'brown, black, green', 'C'),
  r3: resistor('R3', '1 MΩ', 'Pulls the piezo signal down towards ground.', 'With R2 it holds the signal halfway, at 1.65 V.', 'brown, black, green', 'C', 'Do not add a third 1 MΩ across the piezo: the midpoint would fall to 1.10 V.'),
  r4: resistor('R4', '10 kΩ', 'Limits the current into the input pin.', 'Sits between the piezo and GPIO 4, so a voltage spike cannot push much current into the pin.', 'brown, black, orange', 'C'),
  d1: diode('D1', 'Sends spikes above 3.3 V to the supply.', 'When a knock drives the signal above 3.3 V, this diode opens and carries the spike away from the pin.', 'The band faces 3V3.'),
  d2: diode('D2', 'Sends spikes below zero to ground.', 'When a knock drives the signal below 0 V, this diode opens and protects the pin.', 'The band faces the GPIO 4 side, not ground.'),
  // Cradle details
  cradle_bumpers: {
    card: ['Bumpers', 'Stop the phone sliding sideways.', ['Four corners', 'Two long edges']], path: 'mech', name: 'Printed Cradle: Soft Bumpers',
    role: 'Six soft pieces hold the phone on every side, also while the Lightning plug is pushed in. They leave the ports and buttons free.',
    spec: `Height: ${cradle.bumper_height_mm} mm\nDepth: ${cradle.wall_gap_mm} mm, the gap between phone and wall`, buy: 'Cut from the same soft foam as the pads', safety: 'They should just touch the phone, not squeeze it.'
  },
  cradle_vents: {
    card: ['Vents', 'Slots that let heat out under the phone.', [`${cradle.vent_y_mm.length} slots`]], path: 'mech', name: 'Printed Cradle: Vents',
    role: 'A phone that gets hot slows down and may weaken its haptics. Air passes through these slots, helped by the raised feet.',
    spec: `Slots: ${cradle.vent_y_mm.length}, each ${mm(cradle.vent_slot_mm)}`, safety: 'Do not stand the cradle on a cloth: it blocks the air.'
  },
  cradle_feet: {
    card: ['Rubber feet', 'Stop sliding and let air in underneath.', [`${cradle.foot_mm} mm high`]], path: 'mech', name: 'Rubber Feet',
    role: 'Lift the cradle off the desk for air, and keep desk vibration out.', spec: `Quantity: 5\nHeight: ${cradle.foot_mm} mm`, buy: `Five self-adhesive rubber feet, ${cradle.foot_mm} mm high`, safety: 'All five must touch the desk.'
  },
  board_hooks: {
    card: ['Board hooks', 'Hold the ESP32-S3 without screws.', ['Three hooks', 'Two rests']], path: 'mech', name: 'Printed Hooks for the ESP32-S3',
    role: 'The board stands on two rests and clips under three small hooks, clear of its antenna and USB sockets.', spec: 'Printed with the shell', safety: 'Measure your own board first: sizes differ between makers.'
  },
  cable_clips: {
    card: ['Cable clips', 'Take the strain off wires and cables.', ['Sensor wires', 'USB and Lightning']], path: 'mech', name: 'Printed Cable Clips',
    role: 'A tugged cable would move the phone and spoil the take. The clips hold the sensor wires, the USB cable and the Lightning cable.',
    spec: 'Printed with the shell\nThree places', safety: 'Leave a loose curve of cable between the clip and the phone.'
  },
  card_holder: {
    card: ['Card holder', 'Keeps the sound card still on the desk.', ['Small box only']], path: 'B', name: 'Sound Card Holder',
    role: 'A separate printed clip, so the piezo lead cannot drag the sound card about.', spec: 'Printed separately from the cradle', safety: 'Measure the sound card before printing it.'
  },
  // Buttons and sync
  control_board: {
    card: ['Button board', 'Carries the buttons, light and sync circuit.', ['On the electronics bay', '3.3 V']], path: 'S', name: 'Button and Sync Board',
    role: 'A strip of perfboard along the outer edge of the electronics bay. It holds both buttons, the light and the small circuit that makes the sync pulse.',
    spec: `Strip width: ${cradle.button_shelf_width_mm} mm\nPins: GPIO ${controls.sync_gpio}, ${controls.mark_gpio}, ${controls.led_gpio} and ${controls.pulse_gpio}`,
    buy: 'Perfboard with 2.54 mm holes, cut to fit', safety: 'With USB unplugged, each button must join its pin to GND only while pressed.'
  },
  button_sync: {
    card: ['Sync button', 'Press at the start and end of a take.', [`GPIO ${controls.sync_gpio}`, `${controls.sync_pulse_ms} ms pulse`]], path: 'S', name: 'SYNC Button',
    role: 'Puts the same moment into both recordings: an event in the accelerometer stream and a short pulse in the audio. The software lines the two up with it.',
    spec: `Size: ${mm(parts.button.size_mm)}, without cap\nPulse: ${controls.sync_pulse_ms} ms\nPresses closer than ${controls.debounce_ms} ms count as one`,
    buy: 'One 12 × 12 mm tactile switch with cap, soft or silent', safety: 'Keep tapping the phone at both ends too, until the pulse has passed its bench check.'
  },
  button_mark: {
    card: ['Mark button', 'Press when something worth finding happens.', [`GPIO ${controls.mark_gpio}`, `${controls.mark_pulse_ms} ms pulse`]], path: 'S', name: 'MARK Button',
    role: 'Leaves a bookmark in the recording, for example at the start of a new sound. Its pulse is shorter, so software can tell it from SYNC.',
    spec: `Size: ${mm(parts.button.size_mm)}, without cap\nPulse: ${controls.mark_pulse_ms} ms`, buy: 'One 12 × 12 mm tactile switch with cap, soft or silent',
    safety: `Pressing shakes the cradle a little: the software ignores ${controls.press_blank_s * 1000} ms around each press.`
  },
  status_led: {
    card: ['Status light', 'Lit while the accelerometer is sending data.', [`GPIO ${controls.led_gpio}`, 'Green']], path: 'S', name: 'Status Light',
    role: 'Shows at a glance that samples are flowing before you start a take.', spec: `Size: ${parts.led.size_mm[0]} mm LED\nSeries resistor: R5`, buy: 'One 3 mm green LED', safety: 'The short leg goes to GND.'
  },
  r5: resistor('R5', kilo(controls.led_resistor_ohms), 'Limits the current through the status light.', 'Keeps the light dim and the pin safe.', 'brown, black, red', 'S'),
  r6: resistor('R6', kilo(controls.pulse_series_ohms), 'With R7, shrinks the sync pulse.', 'The pin gives 3.3 V, far too loud for an audio input. R6 and R7 divide it down to about 0.3 V.', 'brown, black, orange', 'S'),
  r7: resistor('R7', kilo(controls.pulse_shunt_ohms), 'With R6, shrinks the sync pulse.', 'The lower half of the divider: the pulse is taken across it.', 'brown, black, red', 'S', 'Swapping R6 and R7 gives 3 V instead of 0.3 V. Check the colour bands.'),
  r14: resistor('R14', kilo(controls.button_series_ohms), 'Keeps a SYNC press safe for the pin.', 'Sits between GPIO 5 and the button. If a program drove that pin high by mistake, a press would draw 3 mA instead of a short circuit.', 'brown, black, red', 'S'),
  r15: resistor('R15', kilo(controls.button_series_ohms), 'Keeps a MARK press safe for the pin.', 'Does for GPIO 6 what R14 does for GPIO 5.', 'brown, black, red', 'S'),
  sync_socket: {
    card: ['Sync socket', 'Sends the pulse to the audio box.', ['3.5 mm', 'About 0.3 V']], path: 'S', name: 'SYNC OUT Socket',
    role: 'Takes the cable that carries the sync pulse to its own channel on the audio box.', spec: 'Type: 3.5 mm, mono or stereo\nTip: pulse | Sleeve: ground', buy: 'One 3.5 mm socket', safety: 'Never plug headphones or the phone in here.'
  },
  sync_lead: {
    card: ['Sync cable', 'Carries the sync pulse to the audio box.', ['3.5 mm mono']], path: 'S', name: 'Sync Cable',
    role: 'Goes from the SYNC OUT socket to input 4 of the one box, or to the right channel of the small box.', spec: 'Plug: 3.5 mm mono\nOther end: 6.35 mm mono (one box) or RCA (small box)',
    buy: 'One shielded cable, 1–2 m, to suit the box you choose', safety: 'Use a mono plug: a stereo one can leave the box input floating.'
  },
  wires_sync: {
    card: ['Button wires'], path: 'S', name: 'Button and Sync Wires', role: 'Join the ESP32-S3 to the buttons, the light and the sync circuit.', spec: '28–30 AWG silicone wire', buy: 'The same wire as for the accelerometer', safety: 'Wire with USB unplugged.'
  },
  // Audio
  phone_lead: {
    card: ['Phone audio cable', "Carries the phone's sound to the audio box.", ['3.5 mm stereo']], path: 'P', name: 'Phone Audio Cable',
    role: 'Plugs into the Lightning adapter, so the recording holds exactly what the phone played beside what it did.', spec: 'Tip: left | Ring: right | Sleeve: ground\nLevel: about 1 V at full volume',
    buy: 'One box: 3.5 mm stereo to 2 × 6.35 mm mono, 1–2 m\nSmall box: 3.5 mm stereo plug to bare ends', safety: 'Play a Music Haptics song with it plugged in: the phone must still vibrate.'
  },
  umc404hd: {
    card: ['UMC404HD', 'Records phone sound, piezo and sync together.', ['4 inputs', 'One clock'], 'Keep 48 V switched off.'], path: 'P', name: `One Box: ${one.model}`,
    role: 'One box for all sound. Its instrument input suits the piezo, so the piezo can measure the whole haptic band and not only onsets. All four channels share a clock, so they never drift apart.',
    spec: `${inputs(one)}\nPiezo input: ${one.piezo_input_ohms / 1e6} MΩ\nLoudest line input: ${one.line_max_vrms} V\nSize: ${mm(parts.umc404hd.size_mm)}`,
    buy: `${one.model}\nListed at ${rand(one.price_zar)}`, safety: 'Input 3 on INST, the others on LINE. Check the 48 V switch before plugging in the piezo.'
  },
  jack_plugs: {
    card: ['Jack plugs', 'Plug into the front of the audio box.', ['6.35 mm mono', 'Four']], path: 'P', name: '6.35 mm Plugs',
    role: 'From left to right: phone left, phone right, piezo, sync pulse.', spec: 'Type: 6.35 mm mono (TS)\nTip: signal | Sleeve: ground', buy: 'They come with the cables. The piezo needs one plug to bare ends, under 1 m', safety: 'Label the plugs before you connect them.'
  },
  uca222: {
    card: ['UCA222', 'Records phone sound and the sync pulse.', ['2 channels', 'Lower cost']], path: 'P', name: `Small Box: ${small.model}`,
    role: 'A small stereo box. The phone is mixed to one channel because the other carries the sync pulse. The piezo keeps its own sound card, so there are two audio clocks to line up.',
    spec: `${inputs(small)}\nLoudest line input: ${small.line_max_vrms} V\nSize: ${mm(parts.uca222.size_mm)}`,
    buy: `${small.model}\nListed at ${rand(small.price_zar)}\nAlso needs the sound card, C1 and the TRS plug`, safety: 'Tap the phone at the start and end of every take: it is what lines up the two clocks.'
  },
  rca_plugs: {
    card: ['RCA plugs', 'White is phone sound, red is sync.', ['Two']], path: 'P', name: 'RCA Plugs', role: 'White goes to the left input and red to the right.', spec: 'Centre pin: signal | Outer ring: ground',
    buy: 'They come with the cables', safety: 'Use the sockets marked INPUT, not OUTPUT.'
  },
  mixer_board: {
    card: ['Mixer board', 'Joins left and right into one channel.', ['Small box only']], path: 'P', name: 'Phone Mixer Board',
    role: 'Two equal resistors add the phone\'s left and right together, which leaves the second channel free for the sync pulse.', spec: `R8 and R9: ${kilo(1000)} each`, buy: 'A small piece of perfboard',
    safety: 'Never twist left and right together without the resistors.'
  },
  r8: resistor('R8', '1 kΩ', "Feeds the phone's left channel into the mix.", 'With R9 it mixes left and right without shorting them together.', 'brown, black, red', 'P'),
  r9: resistor('R9', '1 kΩ', "Feeds the phone's right channel into the mix.", 'With R8 it mixes left and right without shorting them together.', 'brown, black, red', 'P'),
  wires_audio: {
    card: ['Phone audio wires'], path: 'P', name: 'Phone Audio Conductors', role: 'The separate conductors inside the phone audio cable, drawn apart so you can follow them.', spec: 'White: left | Red: right | Black: ground', buy: 'Part of the phone audio cable', safety: 'Use shielded cable: plain wire picks up hum.'
  },
  usb_audio: {
    card: ['Audio USB cable', 'Takes the recorded sound to the laptop.', []], path: 'P', name: 'USB Cable for Audio', role: 'Carries the sound and powers the smaller devices.',
    spec: 'UMC404HD: USB-B socket, plus its own power supply\nUCA222 and sound card: fixed USB cable or plug', buy: 'Comes with the box', safety: 'Plug straight into the laptop, or into a powered hub.'
  }
};

// What to buy for the parts described in components.js.
export const BUY = {
  phone: 'Your own phone, without its case',
  taptic: 'Built into the phone',
  cradle_shell: 'Printed: no print files yet. Nylon or brass M2–M3 screws',
  cradle_pads: 'Very soft open-cell foam, 17–38 kPa, at least 15 mm thick. Shops rarely state this, so buy two or three soft kinds and test them',
  cradle_hatch: 'Printed with the cradle',
  sensor_connector: 'JST XH: one 6-way and one 2-way set, each with a side-entry header, housing and crimped leads. Buy ready-crimped leads unless you own the crimping tool',
  foam: 'Open-cell acoustic foam, 20–30 mm thick',
  cloth: 'One clean, lint-free microfibre cloth',
  desk: 'Any steady desk',
  mems: 'One ADXL345 breakout board. Avoid boards marked 5 V only. Also a piece of polyimide (Kapton) tape to insulate its underside',
  piezo: 'One passive 27 mm brass piezo disc with leads. Buy a spare: the ceramic cracks easily',
  esp32: 'One ESP32-S3-N16R8 development board with two USB-C sockets',
  breadboard: 'One 830-point breadboard',
  sensor_hub: 'One 170-point mini breadboard to try it, then perfboard of the same size. The fuse, resistors, capacitors and diodes are listed under their own names',
  cap_1uf: 'One 1 µF film capacitor, non-polarised',
  trs_plug: 'One 3.5 mm TRS plug with screw terminals',
  soundcard: 'One USB sound card with a microphone input that records at 48 kHz',
  pathc_circuit: 'Two 1 MΩ resistors, one 10 kΩ resistor, two diodes and perfboard',
  lightning_adapter: "Apple's own Lightning to 3.5 mm headphone adapter",
  usb_cable: 'One USB-C cable that carries data, not only power',
  laptop: 'Your own Windows laptop',
  wire: '28–30 AWG silicone wire, stranded, in several colours. JST XH contacts take 30 AWG at the thinnest'
};
