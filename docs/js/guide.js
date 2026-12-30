// The build guide: the real assembly on the cradle in order, one check per step.
// *ids* are what the step is about; *fits* are the parts that appear with it. A text, check or
// drawing that is a function follows the chosen build.
import { netlist, rig } from './data.js';
import { partOfNet } from './components.js';
import { espBoard } from './state.js';

const wiresOf = (path) => netlist.nets.filter((n) => n.path === path && !n.name.startsWith('USB')).map(partOfNet);
const pin = rig.controls, per = (two_input, small_box, one_box) => (state) => chosen({ two_input, small_box, one_box }[state.audio], state);
const orC = (pathC, pathB) => (state) => (state.paths.C ? pathC : pathB(state));   // Path C is the same with every audio box
export const chosen = (value, state) => (typeof value === 'function' ? value(state) : value);
const HUB_A = ['f1', 'r10', 'r11', 'r12', 'r13', 'c2', 'c3'];
const TEST = 'Test before fitting';
const SADDLE = `Plug the adapter in and lay its socket in the foam saddle, ${rig.adapter.slack_mm} mm short of full stretch. Tie the audio lead at the end of the arm.`;
// The prints that stand beside the cradle, in words.
const standing = ({ audio, paths }) => {
  const trays = [...(audio === 'one_box' ? [] : ['the mixer tray']), ...(audio === 'small_box' && !paths.C ? ['the sound card tray'] : [])];
  return trays.length ? `the base, ${trays.join(' and ')}`.replace(/^the base, ([^,]*)$/, (all, rest) => (rest.includes(' and ') ? all : `the base and ${rest}`)) : 'the base';
};
const PIEZO_HALF = 'Build the lower half of the hub. R1 goes across the piezo, then D3 and D4 facing opposite ways.';
// Which prints the present choice needs, also where it is no build but a mix of one's own.
export const printKeys = ({ audio, paths }) => {
  const needless = { mixer_tray: audio === 'one_box', card_tray: audio !== 'small_box' || paths.C, path_c_tray: !paths.C };
  return Object.keys(rig.cradle.modules_mm).filter((name) => !needless[name]);
};
export const printsNow = (state) => printKeys(state).length;
export const STEPS = [
  { title: 'Check the parts', text: (state) => `This is the finished rig. Lay out every part and measure the sizes that are still assumed. It needs ${printsNow(state)} different prints, each marked with its own name.`,
    check: 'Every part is here and measured', ids: ['cradle_shell', 'phone'], fits: [], finished: true },
  { title: 'Set out the prints', text: (state) => `Stick the rubber feet on. Fix the arm to the cradle\'s lip with two nylon screws. Drop the ${state.paths.C ? 'three' : 'two'} trays onto the electronics base and fix each with one nylon screw. Stand ${standing(state)} beside the cradle.`,
    check: 'Apart from its arm, nothing hard touches the cradle', ids: ['cradle_shell', 'cradle_arm', 'electronics_base', 'hub_tray', 'esp32_tray', 'path_c_tray', 'mixer_tray', 'card_tray'], fits: ['cradle_shell', 'cradle_arm', 'electronics_base', 'hub_tray', 'esp32_tray', 'path_c_tray', 'mixer_tray', 'card_tray'] },
  { title: 'Fit the pads', text: 'Set the six soft pads on the floor of the phone cradle and the six bumpers along its walls. Use the very soft foam here, never foam tape.',
    check: 'The foam passed the weight test', ids: ['cradle_shell', 'cradle_pads'], fits: ['cradle_pads', 'cradle_bumpers'] },
  { title: 'Seat the electronics', text: 'Stand the ESP32-S3 on its two rests, in front of the stops, and press it down until both side hooks click. Lay the sync board in the outer strip, on foam tape. Leave USB unplugged.',
    check: 'The USB sockets face away from the Lightning slot', ids: ['esp32', 'control_board'], fits: ['esp32', 'breadboard', 'control_board'] },
  { title: 'Wire the sync board', text: `Through its resistor, SYNC goes to GPIO ${pin.sync_gpio}, MARK to GPIO ${pin.mark_gpio} and the light to GPIO ${pin.led_gpio}. The pulse comes from GPIO ${pin.pulse_gpio}. Then join the two grounds.`,
    check: 'R6 is 10 kΩ and R7 is 1 kΩ', ids: ['control_board', 'esp32'], fits: wiresOf('sync'), drawing: 'buttons-and-sync' },
  { title: 'Build the button pod', text: `Solder both buttons and the light to the pod's board. Fit a soft lead of ${rig.cradle.button_pod_lead_mm.join(' to ')} mm with the 4-way plug, and tie it where it leaves the base.`,
    check: 'Each pin meets GND only while its button is pressed', ids: ['button_pod', 'pod_board', 'pod_lead', 'pod_plug'], fits: ['button_pod', 'pod_board', 'pod_lead'], drawing: 'buttons-and-sync' },
  { title: 'Wire the accelerometer', text: `Build this half of the hub on the breadboard first. Solder it once it has passed “${TEST}”, and always before you record anything that counts. Fit F1, C2, C3 and R10 to R13. Then run six wires to the ESP32-S3.`,
    check: 'Red goes to 3V3, and the 5V pin has its cap', ids: ['sensor_hub', 'sensor_connector', 'esp32', 'net:3V3', 'net:GND', 'net:SCK', 'net:MOSI', 'net:MISO', 'net:CS'],
    fits: ['sensor_hub', 'sensor_connector', ...HUB_A, ...wiresOf('A')], drawing: 'path-a-mems-spi' },
  { title: 'Wire the piezo', text: orC('Build the Path C board: R2, R3 and R4, then D1 and D2. Run its three wires to the ESP32-S3. The hub needs no piezo half.', per(PIEZO_HALF, `${PIEZO_HALF} C1 goes in line with the Tip.`, PIEZO_HALF)),
    check: orC('R2 and R3 read 1 MΩ each before the diodes went in', per('R1 read 1 MΩ before the diodes went in', 'R1 read 1 MΩ before the diodes, and Ring is empty', 'R1 read 1 MΩ before the diodes went in')), ids: ['pathc_circuit', 'path_c_tray', 'net:NODE_A', 'net:ADC', 'sensor_hub', 'trs_plug', 'r1', 'd3', 'd4', 'net:PIEZO+', 'net:PIEZO-', 'net:MIC', 'net:PIEZO+_ONE', 'net:PIEZO-_ONE', 'net:PIEZO+_TWO', 'net:PIEZO-_TWO'],
    fits: ['r1', 'd3', 'd4', 'cap_1uf', 'trs_plug', 'soundcard', 'card_holder', 'piezo_lead', ...wiresOf('B'), 'pathc_circuit', ...wiresOf('C')], drawing: orC('path-c-piezo-adc', per('audio-two-input', 'path-b-piezo-audio', 'audio-one-box')) },
  { title: TEST, text: (state) => `Do the checks before first power. Then plug the cable into ${espBoard().sockets.length > 1 ? 'the socket marked USB' : 'the board'} and measure pins 1 and 6 of the 6-way socket.${state.paths.C ? ' On the Path C board, node A must read about 1.6 V.' : ''}`,
    check: 'It reads 3.2 to 3.4 V, and nothing is warm', ids: ['esp32', 'sensor_hub', 'control_board', 'net:3V3'], fits: ['usb_cable', 'laptop'] },
  { title: 'Set the jig', text: 'Unplug USB. Turn the phone over on a clean cloth, with nothing in its Lightning port. Hook the jig over the bottom and volume-side edges.',
    check: 'The jig lies flat and touches both edges', ids: ['phone', 'sensor_jig'], fits: ['phone', 'sensor_jig'], aside: true, drawing: 'sensor-placement' },
  { title: 'Fix the sensors', text: 'Insulate the flat side of the board. Lay it chip up, with VIN beside the piezo. Push each sensor against its outer finger and the bar below it, tape it down, then slide the jig off towards the bottom edge.',
    check: 'The X arrow points at the bottom edge, and nothing presses on the ceramic', ids: ['phone', 'mems', 'piezo', 'sensor_jig'], fits: ['mems', 'piezo', 'mount_tape'], aside: true, drawing: 'sensor-placement' },
  { title: 'Lower the phone', text: 'Close the hatch from below and turn both buttons over it. Lower the phone onto the pads, screen up, with the sensor wires in the open slot. Push in both plugs and tie the wires to the rail.',
    check: 'Only soft parts touch the phone', ids: ['phone', 'cradle_pads', 'cradle_hatch', 'sensor_connector'], fits: ['cradle_hatch'], lower: true },
  { title: 'Connect the audio', text: per(`${SADDLE} Run it on to the mixer\'s PHONE socket, and the sync lead to its SYNC socket. The mixer goes to input 1 on LINE, and the piezo to input 2 on INST.`, ({ paths }) => `${SADDLE} Run it on to the mixer's socket. The mixer goes to the white input, and sync to the red one. ${paths.C ? 'The piezo needs no lead here: the ESP32-S3 reads it.' : 'Plug in the sound card too.'}`, `${SADDLE} Phone left and right go to inputs 1 and 2. The piezo goes to input 3, set to INST. Sync goes to input 4.`),
    check: per('The adapter\'s cable bows a little, and 48 V is off', ({ paths }) => (paths.C ? 'Windows lists the UCA222' : 'Windows lists both audio inputs'), 'The adapter\'s cable bows a little, and 48 V is off'), ids: ['adapter_saddle', 'umc202hd', 'umc404hd', 'uca222', 'mixer_board', 'soundcard', 'lightning_adapter'],
    fits: ['usb_audio', 'umc202hd', 'umc404hd', 'jack_plugs', 'uca222', 'rca_plugs', 'mixer_board', 'mixer_sync_jack', 'phone_lead', 'wires_audio', 'sync_lead', 'lightning_adapter'], drawing: per('audio-two-input', 'audio-small-box', 'audio-one-box') },
  { title: 'Confirm the build', text: 'Compare the rig with this model and finish the bench checks. The trace shows what a take will look like: the recording code is written only after you approve the rig.',
    check: 'The rig is built and confirmed', ids: ['phone', 'mems', 'piezo', 'laptop'], fits: [], demo: 'take' }
];
// The parts that later steps will add. The first step shows the finished rig.
export const missingAt = (index) => new Set(STEPS[index].finished ? [] : STEPS.slice(index + 1).flatMap((step) => step.fits));
