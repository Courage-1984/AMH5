// Inspector text for the small parts, the buttons and the audio boxes, and what to buy for every part.
// card: [title of at most 3 words, line of at most 12 words, at most 3 facts, warning only for real risk].
import { rig } from './data.js';

const { controls, hub, parts, cradle, phone, mixer, mini_socket: mini, audio_setups: setups } = rig;
const mm = (size) => `${size.join(' × ')} mm`;
const rand = ([low, high]) => `R${low.toLocaleString('en-GB')}–R${high.toLocaleString('en-GB')} (checked 29/12/2026)`;
const kilo = (ohms) => `${ohms / 1000} kΩ`;
const inputs = (setup) => setup.inputs.map(({ socket, source }) => `${socket}: ${source}`).join('\n');
const one = setups.one_box, small = setups.small_box, two = setups.two_input;
const plugs = rig.audio_plugs, size = (plug) => `${plug.diameter_mm} mm across, about ${plug.outside_mm} mm outside the socket`;
const boardSize = (key) => { const [across, along] = rig.boards[key].size_mm; return `${along} × ${across} mm, holes ${rig.breadboard_pitch_mm} mm apart`; };
const volts = (v) => `${v.toFixed(2)} V`;
const resistor = (name, value, line, role, bands, path, safety = 'Measure it with a multimeter before soldering.') => ({
  card: [`Resistor ${name}`, line, [value]], path, name: `${name}: ${value} Resistor`, role,
  spec: `Value: ${value}, 1/4 W\nColour bands: ${bands}\nBody: ${parts.resistor.size_mm[0]} mm long, ${parts.resistor.size_mm[1]} mm across (Yageo MFR-25)\nEither way round is correct`, buy: `One ${value} resistor, 1/4 W`, safety
});
const diode = (name, line, role, safety) => ({
  card: [`Diode ${name}`, line, ['Better: BAT54S', 'Not final']], path: 'C', name: `${name}: Schottky Clamp Diode`, role,
  spec: 'Drawn: 1N5819. The light band marks the cathode\nBetter: one BAT54S, which holds D1 and D2 together\nLeast leakage: BAV199, also a pair', buy: 'One BAT54S for D1 and D2 together, on an SOT-23 adapter board. Buy a BAV199 too, to compare on the bench. A 1N5819 leaks more than this circuit can bear', safety
});

const capacitor = (name, value, line, role) => ({
  card: [`Capacitor ${name}`, line, [value, 'Ceramic']], path: 'A', name: `${name}: ${value} Ceramic Capacitor`, role,
  spec: `Value: ${value}, 10 V or more\nDrawn: ${parts[name.toLowerCase()].name.match(/\((.*)\)/)[1]}, ${mm(parts[name.toLowerCase()].size_mm)} at most\nEither way round is correct`, buy: `One ${value} ceramic capacitor, 10 V or more`, safety: 'Do not use an electrolytic: it fails if it is fitted backwards.'
});
const clamp = (name, way) => ({
  card: [`Diode ${name}`, 'Holds piezo spikes to about one volt.', [hub.piezo_clamp_diode]], path: 'B', name: `${name}: Spike Clamp Diode`,
  role: 'A knock on a piezo can make 20–50 V. D3 and D4 sit across it in opposite directions, so a spike either way is carried off before the audio input sees it. Normal signals are far below their opening voltage.',
  spec: `Type: ${hub.piezo_clamp_diode}\nThis one: ${way}\nThe black band marks the cathode`, buy: `One ${hub.piezo_clamp_diode}`, safety: 'The two bands must point opposite ways. The same way round would clip half of every spike only.'
});

const PRINTED = 'Printed: PETG first choice, PLA+ second';
const sizeOf = (module) => `${cradle.modules_mm[module].map((v) => Math.round(v)).reverse().join(' × ')} mm\nOn the printer: ${rig.prints[module].on_bed.toLowerCase()}, no supports`;
const TIE = 'a strip of hook-and-loop tape, cut 4 mm wide';

export const SMALL_PARTS = {
  // On the phone
  phone_cameras: {
    card: ['Rear cameras', 'Raised lenses that no pad may touch.', [`${phone.camera_lens_height_mm} mm proud`]], path: 'mech', name: 'Rear Cameras and Flash',
    role: 'The two lenses and the flash stand proud of the rear glass. The cradle leaves a pocket around them, so the phone never rests on a lens.',
    spec: `Lens height above the glass: ${phone.camera_lens_height_mm} mm\nLenses: ${phone.cameras[0].diameter_mm} mm across, both\nPlateau: ${(phone.camera_plateau.x_max_mm - phone.camera_plateau.x_min_mm).toFixed(2)} mm square, ${phone.camera_plateau_height_mm} mm high\nPocket in the cradle: ${cradle.camera_pocket_mm.join(' × ')} mm`,
    safety: 'Look from below: nothing may touch the lenses.'
  },
  phone_port: {
    card: ['Lightning port', 'Takes the adapter that carries sound out.', ['Digital, not analogue', 'Also charges']], path: 'mech', name: 'Lightning Port',
    role: 'The only wired way in or out of this phone. The port itself is digital: a small converter inside the adapter makes the analogue sound. It offers no vibration signal, so haptics must be measured with sensors.',
    spec: `Opening: ${(phone.lightning_x_mm[1] - phone.lightning_x_mm[0]).toFixed(2)} × ${phone.lightning_height_mm.toFixed(2)} mm\nClear space needed around the plug: ${phone.lightning_keepout_mm[0]} × ${phone.lightning_keepout_mm[1]} mm, ${phone.lightning_keepout_mm[2]} mm outwards`,
    safety: 'Push the plug in before the phone goes into the cradle, or hold the phone while you do. The adapter lifts out together with the phone.'
  },
  phone_speaker: {
    card: ['Bottom loudspeaker', 'Must stay silent during a take.', ['Integrity rule 1']], path: 'mech', name: 'Bottom Loudspeaker Holes',
    role: 'Sound from this speaker shakes the glass and would be recorded as if it were haptics. Plugging in the Lightning adapter sends the sound elsewhere.',
    spec: `Holes: ${phone.bottom_ports_speaker_x_mm[2] - 1}, each ${phone.bottom_port_diameter_mm} mm wide\nThe sixth hole in the row is a microphone`,
    safety: 'Record once with haptics off. The piezo trace must stay flat.'
  },
  phone_mics: {
    card: ['Microphones', 'Keep pads and tape off these holes.', ['Front, bottom, rear']], path: 'mech', name: 'Phone Microphones',
    role: 'Two holes at the bottom edge, one beside the cameras, and one in the earpiece slot. They are not used for the capture, but they must not be blocked.',
    spec: `Microphone 1: second hole from the volume-button side\nMicrophone 2: last hole of the row of six\nBottom holes: ${phone.bottom_port_diameter_mm} mm wide\nEarpiece slot: ${phone.receiver_mm[0]} × ${phone.receiver_mm[1]} mm\nRear hole: ${phone.rear_mic.diameter_mm} mm wide`,
    safety: 'No foam or tape over the holes.'
  },
  phone_buttons: {
    card: ['Phone buttons', 'The cradle wall dips so you can press them.', ['Volume, mute, side']], path: 'mech', name: 'Side, Volume and Mute Controls',
    role: 'The volume buttons and mute switch are on one long edge, the side button on the other. The cradle walls are lower beside them.',
    spec: `Stand out: buttons ${phone.edge_feature_out_mm[1]} mm, switch ${phone.edge_feature_out_mm[0].toFixed(2)} mm\nLowered wall by the volume buttons: ${cradle.button_scallop_y_mm.join('–')} mm from the top\nLowered wall by the side button: ${cradle.side_button_scallop_y_mm.join('–')} mm from the top`,
    safety: 'Set the mute switch the same way for every take: it can change which haptics play.'
  },
  sim_tray: {
    card: ['SIM tray', 'Not used. Shown so you can find your bearings.', []], path: 'mech', name: 'SIM Tray',
    role: 'A flat tray on the volume-button edge. The capture does not use it.', spec: 'Sits level with the frame', safety: 'Keep the tray fully in: a loose one can rattle.'
  },
  magsafe: {
    card: ['MagSafe ring', 'Magnets inside the phone, behind the glass.', ['Switch: tool strip']], path: 'mech', name: 'MagSafe Magnet Ring',
    role: 'A ring of magnets under the rear glass. Steel or magnets near it would pull on the phone and disturb the measurement, so the sensors sit below it. The size drawn here is a sketch: Apple prints none.',
    spec: "Drawn inside Apple's 57.5 mm keep-out circle", safety: 'Use nylon or brass screws near the phone, never steel.'
  },
  keep_outs: {
    card: ['Keep-out zones', 'Areas to keep clear of metal, other conductors or magnets.', ['Red: nothing conductive', 'Purple: nothing magnetic', 'Yellow: leave open']], path: 'mech', name: "Apple's Keep-Out Zones",
    role: 'Antennas, wireless charging and the compass sit behind these areas. Red also rules out carbon fibre, graphite and conductive foam; purple also rules out plain steel screws. The sensors and their wires stay outside every red zone. They do overlap the large purple one, so nothing on them may be steel or magnetic. Yellow shows what must stay open: the views of the cameras and sensors, and the space around the Lightning plug.',
    spec: `Zones on the rear: ${rig.keep_outs.length}\nZone on the camera-side edge: ${rig.side_wall_keepout_y_mm.join('–')} mm from the top, ${rig.side_wall_keepout_width_mm} mm wide\nRear cones: cut off here ${(rig.cone_cut_mm - phone.depth_mm).toFixed(1)} mm out. Apple gives no length`,
    safety: 'Turn on Keep-outs in the tool strip before moving a sensor.'
  },
  mount_tape: {
    card: ['Mounting tape', 'Thin tape that holds the sensors to the glass.', [`${rig.mount_layer_mm} mm thick`, 'Comes off cleanly']], path: 'mech', name: 'Removable Double-Sided Tape',
    role: 'A thin, even layer passes vibration to the sensor. Thick, soft layers such as putty or foam tape act as a spring, so Prestik is for quick trials only.',
    spec: `Thickness: about ${rig.mount_layer_mm} mm\nUnder the whole accelerometer board, over its insulating film\nUnder the whole brass side of the piezo`,
    buy: '3M 9425 or another thin, clear, removable double-sided tape. Not foam tape. Its liner side goes on the glass: the other side is permanent',
    safety: 'Removable side on the phone. Test it on spare glass for a day first. To take it off, slide thread or dental floss behind the sensor: never lever against the glass.'
  },
  // On the ESP32-S3
  esp32_usb: {
    card: ['USB socket', 'The correct socket: plug the laptop in here.', ['Marked USB']], path: 'A', name: 'ESP32-S3 USB Socket (native)',
    role: 'Connects straight to the chip, fast enough for the full accelerometer stream. It also powers the board.',
    spec: 'Appears in Windows as a COM port', safety: 'Read the print on your own board: the two sockets may be the other way round.'
  },
  esp32_uart: {
    card: ['UART socket', 'Leave this one empty.', ['Marked UART or COM']], path: 'A', name: 'ESP32-S3 UART Socket',
    role: 'Goes through a slower converter chip. It is only a fallback for loading firmware.',
    spec: 'Not used while recording', safety: 'If no data arrives, check that the cable is not in this socket.'
  },
  esp32_5v: {
    card: ['5V pin', 'Capped, because it sits right beside GND.', ['J1-21', 'Never connect'], 'Would destroy the accelerometer.'], path: 'A', name: '5V Pin: Do Not Use',
    role: 'Carries 5 V from the USB cable. The accelerometer and every signal here run at 3.3 V.', spec: 'Position: J1-21, between GPIO 14 and GND',
    buy: 'A piece of heat-shrink or an empty jumper housing', safety: 'Fit the cap before you wire anything else.'
  },
  // Path B and C components
  r1: resistor('R1', '1 MΩ', 'Lets charge drain away from the piezo.', 'Sits across the two piezo leads. Without it, charge builds up on the disc and the signal drifts. Push its body towards row 14: the back of the piezo\'s socket needs the room.', 'brown, black, green', 'B'),
  f1: {
    card: ['Fuse F1', 'Cuts the accelerometer supply if something shorts.', [`Trips at ${hub.fuse_trip_ma} mA`, 'Resets itself']], path: 'A', name: 'F1: Resettable Fuse',
    role: 'Sits in the red 3.3 V wire. A short makes it hot, and its resistance shoots up until the power is off and it has cooled. The accelerometer needs far less than 1 mA, so it never trips in normal use.',
    spec: `Holds: ${hub.fuse_hold_ma} mA\nTrips: above ${hub.fuse_trip_ma} mA, but slowly\nDead short: ${hub.fuse_short_a.map((v) => v.toFixed(2)).join('–')} A, cut off after about ${hub.fuse_short_trip_s.join('–')} s\nResistance: ${hub.fuse_min_ohms}–${hub.fuse_max_ohms} Ω\nSize: ${mm(parts.fuse.size_mm)}\nEither way round is correct`,
    buy: `One ${hub.fuse_model}, with wire legs`, safety: 'It is slow, so it limits damage and does not replace the checks before first power.'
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
  // The other prints
  cradle_arm: {
    card: ['Cradle arm', 'Carries the Lightning adapter straight out from the port.', ['Screws to the cradle', 'Foam saddle', 'Strain relief']], path: 'mech', name: 'Arm for the Lightning Adapter',
    role: 'The adapter has too little cable to bend aside, so it runs straight out. The arm is a print of its own, because in one piece with the cradle it would not fit the printer. It sits over two pegs on the cradle\'s lip, and two nylon screws close to the wall hold it. Its ribs run over that joint, where a push on the far end bends it most. The audio lead is tied at its far end, beyond its own plug, so a tug stops there and not at the phone.',
    spec: `Size: ${sizeOf('cradle_arm')}\nStrain relief: ${cradle.arm_clamp_mm} mm from the phone, which leaves room for a plug of up to ${rig.adapter.lead_plug_mm[1]} mm`, buy: PRINTED, safety: 'Nothing hard may touch the adapter. To lift the phone out, pull the audio lead out of the adapter first; the adapter lifts out with the phone.'
  },
  adapter_saddle: {
    card: ['Adapter saddle', "Holds the adapter's socket loosely in soft foam.", ['Open at the top', `Fits ${rig.adapter.overall_range_mm.join('–')} mm adapters`]], path: 'mech', name: 'Foam Saddle for the Adapter',
    role: 'A trough of the same soft foam as the pads. Only the round socket lies in it, at the height of the port once the phone has settled, so the adapter pushes the port neither up nor down. It is open at both ends, so you can slide the socket to where its own length asks for.',
    spec: `Length: ${(cradle.arm_saddle_mm[1] - cradle.arm_saddle_mm[0]).toFixed(1)} mm\nMiddle of the socket: ${cradle.port_height_mm.toFixed(1)} mm above the desk\nSet the socket ${rig.adapter.slack_mm} mm short of full stretch (${rig.adapter.slack_range_mm.join(' to ')} mm)`, buy: 'Cut from the same soft foam as the pads', safety: 'The cable must bow a little and never pull tight. A tight cable acts as a spring and shows up in the recording.'
  },
  arm_foot: {
    card: ['Foam foot', 'Steadies the arm without lifting the cradle.', ['Soft foam', `Cut ${cradle.arm_foot_mm[2]} mm tall`]], path: 'mech', name: 'Soft Foot Under the Arm',
    role: 'Five hard feet on a stiff print would rock. This one is soft foam, so the four rubber feet at the corners always carry the cradle, and the foam only keeps the long arm from trembling.',
    spec: `Size: ${mm(cradle.arm_foot_mm)}, squeezed to ${(cradle.foot_mm + cradle.floor_mm).toFixed(0)} mm`, buy: 'Cut from the same soft foam as the pads', safety: 'All four corner feet must touch the desk. If one lifts, cut this foot shorter.'
  },
  adapter_rest: {
    card: ['Adapter rest', "Carries the adapter's socket at the port's height.", ['Foam rig only', 'Offcut of foam']], path: 'mech', name: 'Foam Rest for the Adapter',
    role: 'On the foam block the port is about 30 mm above the desk, and the adapter\'s cable is too short to reach down. A piece of the same foam holds the socket level with it.',
    spec: 'Size: about 34 × 26 mm, as thick as the foam block', buy: 'An offcut of the same foam', safety: 'Set the socket about 4 mm short of full stretch, as on the cradle.'
  },
  electronics_base: {
    card: ['Electronics base', 'Holds the swappable trays and the sync board.', ['Clear of the cradle']], path: 'mech', name: 'Electronics Base',
    role: 'One plate for all the electronics. It never touches the phone cradle, so a tug or a knock here cannot reach the phone through plastic. The trays lift out, so a board of another size costs one small reprint. Path C adds a third tray, in the corner away from the antenna.',
    spec: `Size: ${sizeOf('electronics_base')}\nLeast gap to the cradle: ${cradle.cradle_gap_mm} mm`, buy: PRINTED, safety: 'Keep the gap to the cradle open. Only the loose sensor wires may cross it.'
  },
  hub_tray: {
    card: ['Hub tray', 'Holds the sensor hub beside the phone.', ['Lifts out', 'Breadboard or soldered']], path: 'mech', name: 'Hub Tray',
    role: 'Stops at all four corners keep the hub in place, also when you pull a sensor plug. The 170-point breadboard and the soldered board have the same outline, so either drops into the same place. The tray sits on two pegs and one nylon screw holds it.',
    spec: `Size: ${sizeOf('hub_tray')}`, buy: PRINTED, safety: 'Trim a breadboard\'s side lugs if it has any: they would not fit between the stops.'
  },
  esp32_tray: {
    card: ['ESP32 tray', 'Holds the ESP32-S3, also when you unplug USB.', ['Two hooks', 'End stops']], path: 'mech', name: 'ESP32-S3 Tray',
    role: 'A small print of its own, because makers cut these boards to different sizes. A hook on each long side holds the board down, and guides hold its sides. Stops beside the plug take the pull when you unplug the USB cable, which is tied down on the tray. The tray sits on two pegs and one nylon screw holds it.',
    spec: `Size: ${sizeOf('esp32_tray')}`, buy: PRINTED, safety: 'Measure your own board first, and see which socket is marked USB. The stop stands on the other half.'
  },
  path_c_tray: {
    card: ['Path C tray', 'Holds the Path C board by its ends.', ['Path C only', 'Lifts out']], path: 'mech', name: 'Path C Tray',
    role: 'Stops on all sides hold the board, clear of the ESP32-S3\'s antenna. The piezo\'s plug goes in on the side of the phone. The tray sits on two pegs and one nylon screw holds it.',
    spec: `Size: ${sizeOf('path_c_tray')}`, buy: PRINTED, safety: 'Print it only if the ESP32-S3 records the piezo.'
  },
  pathc_plug: {
    card: ['Path C socket', "Takes the piezo's own plug.", ['2-way', 'Keyed', 'JST XH']], path: 'C', name: 'Path C Socket for the Piezo',
    role: 'The same 2-way socket as on the hub, so changing between Path B and Path C means moving one plug. The piezo has only one, so it can never be connected to both.', spec: 'JST XH, 2.5 mm pitch\nPins 1 and 2: ceramic, brass',
    buy: 'One 2-way JST XH side-entry header', safety: 'Unplug USB before moving the plug.'
  },
  button_pod: {
    card: ['Button pod', 'Keeps button presses away from the phone.', ['Stands on its own', `Lead ${cradle.button_pod_lead_mm.join('–')} mm`]], path: 'S', name: 'Button Pod',
    role: 'A small box on the desk with SYNC, MARK and the light. Only its soft lead joins it to the rig, so a press should hardly reach the phone. The bench check measures how much still does. Its lead is tied down where it comes in.',
    spec: `Size: ${sizeOf('button_pod')}`, buy: PRINTED, safety: 'Put it where your hand rests, and never lean it against the cradle.'
  },
  mixer_tray: {
    card: ['Mixer tray', 'Holds the mixer board, away from the phone.', ['Not with UMC404HD']], path: 'mech', name: 'Mixer Tray',
    role: 'Keeps the mixer still on the desk. Its two walls dip where the plugs go in, so the phone\'s lead and the sync lead arrive from opposite sides. Stops keep the board in place when you pull a plug. The mixed sound leaves at the back, where its lead is tied down before it reaches the solder.',
    spec: `Size: ${sizeOf('mixer_tray')}\nLow at the back, where the lead leaves`, buy: PRINTED, safety: 'The UMC404HD needs no mixer, so do not print this for it.'
  },
  card_tray: {
    card: ['Card tray', 'Holds the sound card and its plug.', ['Sound card only']], path: 'mech', name: 'Sound Card Tray',
    role: 'Keeps the piezo\'s own sound card still: two clips hold it down, and a stop at each corner keeps it there when a plug is pulled. The USB cable leaves at the back.',
    spec: `Size: ${sizeOf('card_tray')}\nLow at the back, where the cable leaves`, buy: PRINTED, safety: 'Measure your sound card before printing it.'
  },
  sensor_jig: {
    card: ['Sensor jig', 'Sets both sensors in the same place every time.', ['Off before a take', `${cradle.jig_gap_mm} mm play`]], path: 'mech', name: 'Sensor Placement Jig',
    role: 'Hooks over the bottom and volume-side edges of the phone while it lies face down. Push each sensor against its outer finger and the bar below it. A short stub keeps the two apart. The accelerometer sits only about a millimetre from a no-metal corner, which is too close to place by eye.',
    spec: `Size: ${sizeOf('sensor_jig')}\nWindows open towards the top edge, so it slides off past the wires`, buy: PRINTED, safety: 'Unplug the Lightning adapter first, wipe the jig clean, and take it off before the phone goes into the cradle.'
  },
  module_foam: {
    card: ['Foam tape', 'Lies under the sync board and the mixer.', [`${cradle.foam_tape_mm} mm thick`]], path: 'mech', name: 'Thin Foam Tape',
    role: 'Stops the two loose boards sliding and buzzing. It is far too firm to go under the phone.',
    spec: `Thickness: ${cradle.foam_tape_mm} mm once pressed`, buy: 'One roll of thin single-sided foam tape, 1.5 to 2 mm, about 10 mm wide', safety: 'Never use it as a phone pad: it would pass vibration straight through.'
  },
  hub_breadboard: {
    card: ['Mini breadboard', 'For trying the hub before you solder it.', ['170 points', 'Trial only']], path: 'mech', name: '170-Point Mini Breadboard',
    role: 'The hub is laid out for its 17 rows, so that every part goes in the same hole later on the soldered board. The five holes in each half-row are already joined inside.',
    spec: `Size: ${mm(parts.hub_breadboard.size_mm)}\nIt is ${(parts.hub_breadboard.size_mm[2] - 4.6).toFixed(1)} mm higher than the soldered board`, buy: 'One 170-point mini breadboard',
    safety: 'Its grip can loosen with vibration. Solder the hub before recording anything that counts.'
  },
  hub_jumpers: {
    card: ['Jumper links', 'Join the rows that belong together.', ['Five links', 'Breadboard only']], path: 'mech', name: 'Breadboard Jumper Links',
    role: 'These five links replace the joints under the soldered board. On Path C you need only the first two.', spec: 'f1 to e1, b1 to b7: accelerometer ground\nd9 to f9: piezo signal\nd10 to d14, e14 to f14: piezo ground',
    buy: 'Short solid jumper wires, or a jumper kit', safety: 'Never link row 1 or 7 to row 10 or 14: the two grounds must stay apart.'
  },
  // Cradle details
  cradle_bumpers: {
    card: ['Bumpers', 'Stop the phone sliding sideways.', ['Four corners', 'Two long edges']], path: 'mech', name: 'Printed Cradle: Soft Bumpers',
    role: 'Six soft pieces hold the phone on every side, also while the Lightning plug is pushed in. They leave the ports and buttons free.',
    spec: `Height: ${cradle.bumper_height_mm} mm\nDepth: ${cradle.wall_gap_mm} mm, the gap between phone and wall`, buy: 'Cut from the same soft foam as the pads', safety: 'They should just touch the phone, not squeeze it.'
  },
  hatch_buttons: {
    card: ['Hatch buttons', 'Turn over the hatch to hold it shut.', ['Two', 'No tool needed', 'Stay on when open']], path: 'mech', name: 'Turn-Buttons for the Hatch',
    role: 'Each button turns on a countersunk nylon screw that goes up into a boss inside the cradle, in a gap between two foam pads. The screw holds the button for good, so it cannot fall out, open or shut. One on each side keeps the hatch from tilting.',
    spec: `Size: ${mm(cradle.hatch_button_mm)}, two of them\nGap to the desk: ${(cradle.foot_mm - 0.1 - cradle.hatch_button_mm[2]).toFixed(1)} mm\nBoss: ${cradle.hatch_boss_mm[1]} mm high inside, at least 8 mm below the phone\nPilot hole: about 2.6 mm, so the screw cuts its own thread`,
    buy: `${PRINTED}\nTwo nylon M3 × ${cradle.hatch_screw_mm[0]} mm countersunk screws`, safety: 'Tighten each screw until the button just drags. Its head must sit level with the button or below: nothing may touch the desk.'
  },
  cradle_vents: {
    card: ['Vents', 'Slots that let heat out under the phone.', [`${cradle.vent_y_mm.length} slots`]], path: 'mech', name: 'Printed Cradle: Vents',
    role: 'A phone that gets hot slows down and may weaken its haptics. Air passes through these slots, helped by the raised feet.',
    spec: `Slots: ${cradle.vent_y_mm.length}, each ${mm(cradle.vent_slot_mm)}`, safety: 'Do not stand the cradle on a cloth: it blocks the air.'
  },
  cradle_feet: {
    card: ['Rubber feet', 'Stop sliding and let air in underneath.', [`${cradle.foot_mm} mm high`, 'Four per print']], path: 'mech', name: 'Rubber Feet',
    role: 'Lift every standing print off the desk for air, stop it creeping, and keep some desk vibration out.', spec: `Quantity: 12, and 4 more for each tray beside the base\nHeight: ${cradle.foot_mm} mm\nWidth: 8 mm`,
    buy: `One sheet of at least 25 self-adhesive rubber feet, 8 mm wide and ${cradle.foot_mm} mm high`, safety: 'Every foot must touch the desk. Keep them clear of the vents.'
  },
  board_hooks: {
    card: ['Board hooks', 'Hold the ESP32-S3 without screws.', ['Two hooks', 'Four guides', 'End stops']], path: 'mech', name: 'Printed Hooks for the ESP32-S3',
    role: 'The board stands on two rests and clicks under a hook on each long side, sloped on top and flat below. Guides and end stops keep it from sliding or swinging when the cable is pulled. No hook stands at the antenna\'s end, where the module sticks out.', spec: `Printed with the ESP32 tray\nPosts: ${rig.esp32_tray.post_mm} mm thick, wider at the root`, safety: 'Measure your own board first: sizes differ between makers.'
  },
  cable_clips: {
    card: ['Cable clips', 'Take the strain off wires and cables.', ['USB', 'Pod and piezo', 'Sensor wires']], path: 'mech', name: 'Printed Cable Clips',
    role: `A tugged cable would move the phone and spoil the take, or tear a soldered joint. Each cable is tied down once, by the print it leaves: the sensor wires on the rail outside the cradle, the audio lead at the end of the cradle's arm, the USB cable on the ESP32 tray, and the pod lead and piezo cable each in a block on the electronics base. The button pod and the mixer tray have one too. Slots beside each take ${TIE}.`,
    spec: 'Printed with the cradle, its arm and the base', safety: 'Leave loose curves in the sensor wires: a tight wire acts as a spring.'
  },
  card_holder: {
    card: ['Card holder', 'Keeps the sound card still in its tray.', ['Two clips']], path: 'B', name: 'Sound Card Holder',
    role: 'Two clips on the floor of the card tray, so the piezo lead cannot drag the sound card about.', spec: `Printed with the card tray\nMade for a card of ${mm(parts.soundcard.size_mm)}`, safety: 'Measure the sound card before printing it.'
  },
  // Buttons and sync
  control_board: {
    card: ['Sync board', 'Makes the sync pulse and guards the pins.', ['On the base', '3.3 V']], path: 'S', name: 'Sync Board',
    role: 'A strip of perfboard on the electronics base. It holds the circuit that makes the sync pulse, its socket, the socket for the button pod, and the three resistors that protect the pins.',
    spec: `Size: ${boardSize('sync')}\nPins: GPIO ${controls.sync_gpio}, ${controls.mark_gpio}, ${controls.led_gpio} and ${controls.pulse_gpio}`,
    buy: 'Perfboard with 2.54 mm holes, cut to size', safety: 'With USB unplugged, each button must join its pin to GND only while pressed.'
  },
  pod_plug: {
    card: ['Pod plug', 'Joins the button pod to the sync board.', ['4-way', 'Keyed', 'JST XH']], path: 'S', name: 'Keyed Plug: Pod to Sync Board',
    role: 'A 4-way plug fits neither the 6-way nor the 2-way socket of the hub, so nothing can go in the wrong place.', spec: 'JST XH, 2.5 mm pitch\nPins 1 to 4: GND, SYNC, MARK, light',
    buy: 'One 4-way JST XH set: side-entry header, housing and crimped leads', safety: 'Unplug USB before joining or parting it.'
  },
  pod_board: {
    card: ['Pod board', 'Carries the two buttons and the light.', ['In the pod']], path: 'S', name: 'Pod Board',
    role: 'A small piece of perfboard inside the button pod. It has no resistors: those stay on the base, next to the pins they protect.', spec: `Size: ${boardSize('pod')}`, buy: 'Perfboard with 2.54 mm holes, cut to size',
    safety: 'Use soft or silent buttons: a click would be recorded.'
  },
  pod_lead: {
    card: ['Pod lead', 'Soft lead from the base to the buttons.', ['4 wires', `${cradle.button_pod_lead_mm.join('–')} mm`]], path: 'S', name: 'Button Pod Lead',
    role: 'Long and soft, so that a press or a nudge of the pod does not travel back to the rig.', spec: `Length: ${cradle.button_pod_lead_mm.join(' to ')} mm\nFour wires: ground, SYNC, MARK, light`, buy: 'Flexible 4-core cable, 26–28 AWG, or four silicone wires in a sleeve',
    safety: 'Tie it at the base, and keep it away from the piezo cable.'
  },
  piezo_lead: {
    card: ['Piezo cable', "Carries the piezo's weak signal to its input.", ['Shielded', 'Under 1 m']], path: 'B', name: 'Shielded Piezo Cable',
    role: 'One cable with the signal inside and the ground around it. It leaves the base on the side away from the button pod, so that a finger never comes near it. At a 1 MΩ input the signal is easily disturbed, so the shield matters most with the UMC202HD and the UMC404HD.',
    spec: 'Inner wire: signal\nShield: piezo ground\nEnds: 6.35 mm mono for input 2 (UMC202HD) or input 3 (UMC404HD), or the 3.5 mm plug of the sound card', buy: 'Thin shielded audio cable, single core, under 1 m', safety: 'Join the shield to the piezo ground only, never to the ESP32-S3 ground.'
  },
  button_sync: {
    card: ['Sync button', 'Press at the start and end of a take.', [`GPIO ${controls.sync_gpio}`, `${controls.sync_pulse_ms} ms pulse`]], path: 'S', name: 'SYNC Button',
    role: 'Puts the same moment into both recordings: an event in the accelerometer stream and a short pulse in the audio. The software lines the two up with it.',
    spec: `Size: ${mm(parts.button.size_mm)}, without cap\nPins: ${rig.switch.pins_mm.join(' × ')} mm apart. Cut off the two plastic pegs\nPulse: ${controls.sync_pulse_ms} ms\nPresses closer than ${controls.debounce_ms} ms count as one`,
    buy: 'One 12 × 12 mm tactile switch with cap, soft or silent', safety: 'Keep tapping the phone at both ends too, until the pulse has passed its bench check.'
  },
  button_mark: {
    card: ['Mark button', 'Press when something worth finding happens.', [`GPIO ${controls.mark_gpio}`, `${controls.mark_pulse_ms} ms pulse`]], path: 'S', name: 'MARK Button',
    role: 'Leaves a bookmark in the recording, for example at the start of a new sound. Its pulse is shorter, so software can tell it from SYNC.',
    spec: `Size: ${mm(parts.button.size_mm)}, without cap\nPulse: ${controls.mark_pulse_ms} ms`, buy: 'One 12 × 12 mm tactile switch with cap, soft or silent',
    safety: `Press gently. Until the bench check shows that presses do not reach the phone, ${controls.press_blank_s * 1000} ms around each one is ignored.`
  },
  status_led: {
    card: ['Status light', 'Lit while the accelerometer is sending data.', [`GPIO ${controls.led_gpio}`, 'Green']], path: 'S', name: 'Status Light',
    role: 'Shows at a glance that samples are flowing before you start a take.', spec: `Lens: 3 mm, legs ${rig.led.leg_pitch_mm} mm apart\nDrawn: ${rig.led.model}\nSeries resistor: R5`, buy: 'One 3 mm green LED', safety: 'The short leg goes to GND.'
  },
  r5: resistor('R5', kilo(controls.led_resistor_ohms), 'Limits the current through the status light.', 'Keeps the light dim and the pin safe.', 'brown, black, red', 'S'),
  r6: resistor('R6', kilo(controls.pulse_series_ohms), 'With R7, shrinks the sync pulse.', 'The pin gives 3.3 V, far too loud for an audio input. R6 and R7 divide it down to about 0.3 V.', 'brown, black, orange', 'S'),
  r7: resistor('R7', kilo(controls.pulse_shunt_ohms), 'With R6, shrinks the sync pulse.', 'The lower half of the divider: the pulse is taken across it.', 'brown, black, red', 'S', 'Swapping R6 and R7 gives 3 V instead of 0.3 V. Check the colour bands.'),
  r14: resistor('R14', kilo(controls.button_series_ohms), 'Keeps a SYNC press safe for the pin.', 'Sits between GPIO 5 and the button. If a program drove that pin high by mistake, a press would draw 3 mA instead of a short circuit.', 'brown, black, red', 'S'),
  r15: resistor('R15', kilo(controls.button_series_ohms), 'Keeps a MARK press safe for the pin.', 'Does for GPIO 6 what R14 does for GPIO 5.', 'brown, black, red', 'S'),
  sync_socket: {
    card: ['Sync socket', 'Sends the pulse to the audio box.', ['3.5 mm', 'About 0.3 V']], path: 'S', name: 'SYNC OUT Socket',
    role: 'Takes the cable that carries the sync pulse to its own channel on the audio box.', spec: `Type: 3.5 mm, for perfboard\nDrawn: ${mini.model}, ${mm(mini.body_mm)}\nTip: pulse | Sleeve: ground | Ring: free`, buy: `One 3.5 mm stereo socket for perfboard: ${mini.model}`, safety: 'Never plug headphones or the phone in here.'
  },
  sync_lead: {
    card: ['Sync cable', 'Carries the sync pulse towards the audio box.', ['3.5 mm mono']], path: 'S', name: 'Sync Cable',
    role: 'Goes from the SYNC OUT socket to the mixer\'s SYNC socket (UMC202HD), to the red input (UCA222) or to input 4 (UMC404HD).', spec: 'Plug: 3.5 mm mono\nOther end: 3.5 mm mono (UMC202HD), RCA (UCA222) or 6.35 mm mono (UMC404HD)',
    buy: 'One shielded cable, 1–2 m, to suit the box you choose', safety: 'Use a mono plug: a stereo one can leave the box input floating.'
  },
  wires_sync: {
    card: ['Button wires'], path: 'S', name: 'Button and Sync Wires', role: 'Join the ESP32-S3 to the sync board, and the sync board to the button pod.', spec: '28–30 AWG silicone wire', buy: 'The same wire as for the accelerometer', safety: 'Wire with USB unplugged.'
  },
  // Audio
  phone_lead: {
    card: ['Phone audio cable', "Carries the phone's sound to the audio box.", ['3.5 mm stereo']], path: 'P', name: 'Phone Audio Cable',
    role: 'Plugs into the Lightning adapter, so the recording holds exactly what the phone played beside what it did.', spec: `Tip: left | Ring: right | Sleeve: ground\nLevel: about 1 V at full volume\nDrawn: ${plugs.mini.example}, ${size(plugs.mini)}`,
    buy: 'UMC202HD and UCA222: 3.5 mm stereo plug to plug, shielded, 0.5–1 m\nUMC404HD: 3.5 mm stereo to 2 × 6.35 mm mono, 1–2 m', safety: 'Haptics stayed active with wired headphones on the adapter. Check once more with the audio box.'
  },
  umc202hd: {
    card: ['UMC202HD', 'Records phone sound, sync and piezo on two inputs.', ['2 inputs', 'One clock'], 'Keep 48 V switched off.'], path: 'P', name: `Two Inputs: ${two.model}`,
    role: 'One box for all sound. Its instrument input suits the piezo, so the piezo can measure the whole haptic band and not only onsets. There is no third input, so the mixer adds the sync pulse to the phone\'s sound. Press SYNC only while the music is stopped. Loud music can bury a MARK pulse, but the ESP32-S3 also logs it.',
    spec: `${inputs(two)}\nPiezo input: ${two.piezo_input_ohms / 1e6} MΩ, up to ${volts(two.inst_max_vrms)}\nLoudest line input: ${volts(two.line_max_vrms)}\nSize: ${mm(parts.umc202hd.size_mm)}, ${parts.umc202hd.mass_g / 1000} kg\nLine input: about ${two.line_input_ohms / 1000} kΩ, from a sister model\nNot stated by Behringer: ${two.unconfirmed.join(', ')}`,
    buy: `${two.model}\nListed at ${rand(two.price_zar)}\nThe dearer UMC204HD still has only two inputs`, safety: 'Input 1 on LINE, input 2 on INST. Set input 2\'s GAIN and PAD with a firm tap: a hard knock can overload it even with D3 and D4.'
  },
  umc404hd: {
    card: ['UMC404HD', 'Records phone sound, piezo and sync together.', ['4 inputs', 'One clock'], 'Keep 48 V switched off.'], path: 'P', name: `Four Inputs: ${one.model}`,
    role: 'One box for all sound. Its instrument input suits the piezo, so the piezo can measure the whole haptic band and not only onsets. All four channels share a clock, so they never drift apart.',
    spec: `${inputs(one)}\nPiezo input: ${one.piezo_input_ohms / 1e6} MΩ, up to ${volts(one.inst_max_vrms)}\nLoudest line input: ${volts(one.line_max_vrms)}\nSize: ${mm(parts.umc404hd.size_mm)}, ${parts.umc404hd.mass_g / 1000} kg`,
    buy: `${one.model}\nListed at ${rand(one.price_zar)}`, safety: 'Input 3 on INST, the others on LINE. Check the 48 V switch before plugging in the piezo.'
  },
  jack_plugs: {
    card: ['Jack plugs', 'Plug into the front of the audio box.', ['6.35 mm mono']], path: 'P', name: '6.35 mm Plugs',
    role: 'UMC202HD, two plugs: the mixer on input 1, the piezo on input 2. UMC404HD, four plugs: phone left, phone right, piezo, sync pulse.', spec: `Type: 6.35 mm mono (TS)\nTip: signal | Sleeve: ground\nDrawn: ${plugs.jack.example}, ${size(plugs.jack)}`, buy: 'They come with the cables. The piezo needs one plug to bare ends, under 1 m', safety: 'Label the plugs before you connect them.'
  },
  uca222: {
    card: ['UCA222', 'Records phone sound and the sync pulse.', ['2 channels', 'Lower cost']], path: 'P', name: `Small Box: ${small.model}`,
    role: 'A small stereo box. The phone is mixed to one channel because the other carries the sync pulse. It has no input that suits the piezo: either the ESP32-S3 records that (Path C), or a USB sound card does, which adds a second sound clock.',
    spec: `${inputs(small)}\nLine input: ${small.line_input_ohms / 1000} kΩ, up to ${volts(small.line_max_vrms)}\nSize: ${mm(parts.uca222.size_mm)} with its sockets, ${parts.uca222.mass_g / 1000} kg`,
    buy: `${small.model}\nListed at ${rand(small.price_zar)}\nWith Path B it also needs the sound card, C1 and the TRS plug`, safety: 'Tap the phone at the start and end of every take: that is what lines up the clocks.'
  },
  rca_plugs: {
    card: ['RCA plugs', 'White is phone sound, red is sync.', ['Two']], path: 'P', name: 'RCA Plugs', role: 'White goes to the left input and red to the right.', spec: `Centre pin: signal | Outer ring: ground\nDrawn: ${plugs.rca.example}, ${size(plugs.rca)}`,
    buy: 'They come with the cables', safety: 'Use the sockets marked INPUT, not OUTPUT.'
  },
  mixer_board: {
    card: ['Mixer', 'Joins left and right into one channel.', ['Not with UMC404HD']], path: 'P', name: 'Phone Mixer Board',
    role: 'Two equal resistors add the phone\'s left and right together, so that they need one input only. With the UMC202HD the sync pulse joins them here, without a resistor of its own: R6 and R7 already make it small. A short lead goes on to the audio box.', spec: `R8 and R9: ${kilo(mixer.channel_ohms)} each\nSync pulse in the mix: ${Math.round(mixer.sync_volts * 1000)} mV, with the phone connected\nLeft of each phone channel: ${mixer.phone_gain.toFixed(2)} with the sync lead, 0.50 without\nLead to the box: 6.35 mm mono (UMC202HD) or RCA (UCA222)`, buy: `A small piece of perfboard, ${boardSize('mixer')}`,
    safety: 'Never twist left and right together without the resistors.'
  },
  mixer_jack: {
    card: ['Mixer socket', "Takes the phone's audio cable.", ['3.5 mm stereo']], path: 'P', name: 'Mixer Input Socket',
    role: 'A proper socket instead of bare wire ends, so the phone\'s lead can be unplugged and never pulls on a soldered joint.', spec: `Drawn: ${mini.model}, ${mm(mini.body_mm)}\nTip: left | Ring: right | Sleeve: ground`, buy: `One 3.5 mm stereo socket for perfboard: ${mini.model}`,
    safety: 'Do not plug it into the SYNC socket by mistake: label both.'
  },
  mixer_sync_jack: {
    card: ['Mixer sync socket', 'Adds the sync pulse to the mix.', ['3.5 mm', 'UMC202HD only']], path: 'S', name: 'Mixer Sync Socket',
    role: 'Takes the sync lead where the audio box has no input to spare. It sits on the side opposite the phone\'s socket, so the two plugs are hard to swap.', spec: `Drawn: ${mini.model}, ${mm(mini.body_mm)}\nTip: pulse | Sleeve: ground | Ring: free`, buy: `One 3.5 mm stereo socket for perfboard: ${mini.model}`,
    safety: 'Label it SYNC. The phone\'s plug here would miss R8 and lose its right channel.'
  },
  r8: resistor('R8', kilo(mixer.channel_ohms), "Feeds the phone's left channel into the mix.", 'With R9 it mixes left and right without shorting them together.', 'brown, black, red', 'P'),
  r9: resistor('R9', kilo(mixer.channel_ohms), "Feeds the phone's right channel into the mix.", 'With R8 it mixes left and right without shorting them together.', 'brown, black, red', 'P'),
  wires_audio: {
    card: ['Phone audio wires'], path: 'P', name: 'Phone Audio Conductors', role: 'The conductors inside the phone audio cable, drawn apart so you can follow them, and the short lead from the mixer to the audio box.', spec: 'White: left | Red: right | Black: ground\nGreen: both mixed', buy: 'Part of the phone audio cable', safety: 'Use shielded cable: plain wire picks up hum.'
  },
  usb_audio: {
    card: ['Audio USB cable', 'Takes the recorded sound to the laptop.', []], path: 'P', name: 'USB Cable for Audio', role: 'Carries the sound and powers the smaller devices.',
    spec: 'UMC202HD: USB-B socket, powered by the laptop\nUMC404HD: USB-B socket, plus its own power supply\nUCA222 and sound card: fixed USB cable or plug', buy: 'Comes with the box', safety: 'Plug straight into the laptop, or into a powered hub.'
  }
};

// What to buy for the parts described in components.js.
export const BUY = {
  phone: 'Your own phone, without its case',
  taptic: 'Built into the phone',
  cradle_shell: 'Printed: PETG first choice, PLA+ second. Two nylon M3 × 6 mm screws for the arm',
  cradle_pads: 'Very soft open-cell foam, at least 15 mm thick. Ask for a compression hardness (CV40) of about 3 to 4 kPa. Buy two or three kinds and test them',
  cradle_hatch: 'Printed. Its two turn-buttons are listed under their own name',
  sensor_connector: 'JST XH: one 6-way and one 2-way set, each with a side-entry header, housing and crimped leads. Buy ready-crimped leads unless you own the crimping tool',
  foam: 'Open-cell acoustic foam, 20–30 mm thick',
  cloth: 'One clean, lint-free microfibre cloth',
  desk: 'Any steady desk',
  mems: 'One ADXL345 breakout board: Adafruit 1231 with two rows of holes. Shops may still have the older one with a single row, which the jig does not fit. Also a piece of polyimide (Kapton) tape to insulate its underside',
  piezo: 'One passive 27 mm brass piezo disc: Murata 7BB-27-4 while shops have it, or PUI Audio AB2746B. Buy a spare: the ceramic cracks easily',
  esp32: 'One ESP32-S3-N16R8 development board',
  breadboard: 'One 830-point breadboard',
  sensor_hub: 'One 170-point mini breadboard to try it, then perfboard of the same size. The fuse, resistors, capacitors and diodes are listed under their own names',
  cap_1uf: 'One 1 µF film capacitor, non-polarised',
  trs_plug: 'One 3.5 mm stereo plug with screw terminals: Adafruit 2790',
  soundcard: 'One USB sound card with a microphone input that records at 48 kHz: StarTech ICUSBAUDIOB. Another one needs another card tray',
  pathc_circuit: 'Two 1 MΩ resistors, one 10 kΩ resistor, one BAT54S on an adapter board, and perfboard',
  lightning_adapter: "Apple's own Lightning to 3.5 mm headphone adapter. It appears to be discontinued, so check stock early",
  usb_cable: 'One USB cable that carries data, not only power',
  laptop: 'Your own Windows laptop',
  wire: '28–30 AWG silicone wire, stranded, in several colours. JST XH contacts need wire at least 0.9 mm across, insulation included: 28 AWG fits, thin 30 AWG may not'
};
