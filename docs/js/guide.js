// The build guide: the real assembly in order, one check per step.
// The first three steps use the foam rig, phone turned over; the rest use the cradle.
// *ids* are what the step is about; *fits* are the parts that appear with it.
import { netlist } from './data.js';
import { partOfNet } from './components.js';

const wiresOf = (path) => netlist.nets.filter((n) => n.path === path).map(partOfNet);
export const STEPS = [
  { title: 'Fix the sensors', text: 'Turn the phone over. Press thin Prestik on the board corners and the brass rim. Place both sensors below the MagSafe area.',
    check: 'No putty on the white ceramic', ids: ['mems', 'piezo'], fits: ['mems', 'piezo'], rig: 'foam' },
  { title: 'Wire the accelerometer', text: 'Unplug USB first. Connect the six wires, one per pin.',
    check: 'Red goes to 3V3, not 5V', ids: ['net:3V3', 'net:GND', 'net:SCK', 'net:MOSI', 'net:MISO', 'net:CS'],
    fits: ['esp32', 'breadboard', ...wiresOf('A')], rig: 'foam' },
  { title: 'Wire the piezo', text: { one_box: 'R1 goes across the piezo. Its lead goes to input 3, set to INST.', small_box: 'R1 goes across the piezo. C1 goes in line with the Tip.' },
    check: { one_box: 'The 48 V switch is off', small_box: 'The Ring terminal is empty' }, ids: ['passives_b', 'trs_plug', 'net:PIEZO+', 'net:PIEZO-', 'net:MIC', 'net:PIEZO+_ONE', 'net:PIEZO-_ONE'],
    fits: ['passives_b', 'cap_1uf', 'trs_plug', ...wiresOf('B'), 'pathc_circuit', ...wiresOf('C')], rig: 'foam' },
  { title: 'Seat the phone', text: 'Move the electronics into the bay. Lower the phone onto the pads. Until the cradle is printed, stay on the foam.',
    check: 'Only soft parts touch the phone', ids: ['phone', 'cradle_pads', 'esp32'], fits: [], rig: 'cradle', lower: true },
  { title: 'Connect power and audio', text: 'Plug in the ESP32-S3, the audio box, the sync cable and the Lightning adapter.',
    check: 'Windows lists the COM port and audio input', ids: ['usb_cable', 'esp32', 'umc404hd', 'uca222', 'soundcard', 'lightning_adapter', 'laptop'],
    fits: ['usb_cable', 'usb_audio', 'soundcard', 'card_holder', 'umc404hd', 'jack_plugs', 'uca222', 'rca_plugs', 'mixer_board', 'phone_lead', 'wires_audio', 'control_board', 'wires_sync', 'sync_lead', 'lightning_adapter', 'laptop'], rig: 'cradle' },
  { title: 'Record the first take', text: 'Keep still, tap once, play the haptics, then tap once more.',
    check: 'Both sync taps show on the trace', ids: ['phone', 'mems', 'piezo', 'laptop'], fits: [], rig: 'cradle', demo: 'take' }
];
// The parts that later steps will add.
export const missingAt = (index) => new Set(STEPS.slice(index + 1).flatMap((step) => step.fits));
