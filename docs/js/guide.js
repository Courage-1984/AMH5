// The build guide: the real assembly on the cradle in order, one check per step.
// *ids* are what the step is about; *fits* are the parts that appear with it. A text, check or
// drawing with one_box and small_box follows the chosen audio setup.
import { netlist, rig } from './data.js';
import { partOfNet } from './components.js';

const wiresOf = (path) => netlist.nets.filter((n) => n.path === path && !n.name.startsWith('USB')).map(partOfNet);
const pin = rig.controls, both = (one_box, small_box) => ({ one_box, small_box });
const HUB_A = ['f1', 'r10', 'r11', 'r12', 'r13', 'c2', 'c3'];
export const STEPS = [
  { title: 'Check the parts', text: 'This is the finished rig. Lay out every part and measure the sizes that are still assumed. The cradle has no print files yet.',
    check: 'Every part is here and measured', ids: ['cradle_shell', 'phone'], fits: [], finished: true },
  { title: 'Set out the prints', text: both('Stick the rubber feet on. Drop the two trays onto the electronics base and fix each with one nylon screw. Stand the base beside the cradle.', 'Stick the rubber feet on. Drop the two trays onto the electronics base and fix each with one nylon screw. Stand the base and the audio tray beside the cradle.'),
    check: 'Nothing hard touches the cradle', ids: ['cradle_shell', 'electronics_base', 'hub_tray', 'esp32_tray', 'audio_tray'], fits: ['cradle_shell', 'electronics_base', 'hub_tray', 'esp32_tray', 'audio_tray'] },
  { title: 'Fit the pads', text: 'Set the six soft pads on the floor of the phone cradle and the six bumpers along its walls. Use the very soft foam here, never foam tape.',
    check: 'The foam passed the weight test', ids: ['cradle_shell', 'cradle_pads'], fits: ['cradle_pads', 'cradle_bumpers'] },
  { title: 'Seat the electronics', text: 'Clip the ESP32-S3 under its three hooks. Lay the sync board in the outer strip, on foam tape. Leave USB unplugged.',
    check: 'The USB sockets face away from the Lightning slot', ids: ['esp32', 'control_board'], fits: ['esp32', 'breadboard', 'control_board'] },
  { title: 'Wire the sync board', text: `Through its resistor, SYNC goes to GPIO ${pin.sync_gpio}, MARK to GPIO ${pin.mark_gpio} and the light to GPIO ${pin.led_gpio}. The pulse comes from GPIO ${pin.pulse_gpio}. Then join the two grounds.`,
    check: 'R6 is 10 kΩ and R7 is 1 kΩ', ids: ['control_board', 'esp32'], fits: wiresOf('sync'), drawing: 'buttons-and-sync' },
  { title: 'Build the button pod', text: `Solder both buttons and the light to the pod's board. Fit a soft lead of ${rig.cradle.button_pod_lead_mm.join(' to ')} mm with the 4-way plug, and tie it where it leaves the base.`,
    check: 'Each pin meets GND only while its button is pressed', ids: ['button_pod', 'pod_board', 'pod_lead', 'pod_plug'], fits: ['button_pod', 'pod_board', 'pod_lead'], drawing: 'buttons-and-sync' },
  { title: 'Wire the accelerometer', text: 'Build this half of the hub on the breadboard first, and solder it once it passes step 9. Fit F1, C2, C3 and R10 to R13. Then run six wires to the ESP32-S3.',
    check: 'Red goes to 3V3, and the 5V pin has its cap', ids: ['sensor_hub', 'sensor_connector', 'esp32', 'net:3V3', 'net:GND', 'net:SCK', 'net:MOSI', 'net:MISO', 'net:CS'],
    fits: ['sensor_hub', 'sensor_connector', ...HUB_A, ...wiresOf('A')], drawing: 'path-a-mems-spi' },
  { title: 'Wire the piezo', text: both('Build the lower half of the hub. R1 goes across the piezo, then D3 and D4 facing opposite ways.', 'Build the lower half of the hub. R1 goes across the piezo, then D3 and D4 facing opposite ways. C1 goes in line with the Tip.'),
    check: both('R1 read 1 MΩ before the diodes went in', 'R1 read 1 MΩ before the diodes, and Ring is empty'), ids: ['sensor_hub', 'trs_plug', 'r1', 'd3', 'd4', 'net:PIEZO+', 'net:PIEZO-', 'net:MIC', 'net:PIEZO+_ONE', 'net:PIEZO-_ONE'],
    fits: ['r1', 'd3', 'd4', 'cap_1uf', 'trs_plug', 'soundcard', 'card_holder', 'piezo_lead', ...wiresOf('B'), 'pathc_circuit', ...wiresOf('C')], drawing: both('audio-one-box', 'path-b-piezo-audio') },
  { title: 'Test before fitting', text: 'Do the checks before first power. Then plug in the socket marked USB and measure pins 1 and 6 of the 6-way socket.',
    check: 'It reads 3.2 to 3.4 V, and nothing is warm', ids: ['esp32', 'sensor_hub', 'control_board', 'net:3V3'], fits: ['usb_cable', 'laptop'] },
  { title: 'Set the jig', text: 'Unplug USB. Turn the phone over on a clean cloth, with nothing in its Lightning port. Hook the jig over the bottom and volume-side edges.',
    check: 'The jig lies flat and touches both edges', ids: ['phone', 'sensor_jig'], fits: ['phone', 'sensor_jig'], aside: true, drawing: 'sensor-placement' },
  { title: 'Fix the sensors', text: 'Insulate the underside of the board. Tape each sensor down inside its window, then slide the jig off towards the bottom edge.',
    check: 'No tape or pressure on the white ceramic', ids: ['phone', 'mems', 'piezo', 'sensor_jig'], fits: ['mems', 'piezo', 'mount_tape'], aside: true, drawing: 'sensor-placement' },
  { title: 'Lower the phone', text: 'Lower the phone onto the pads, screen up, with the sensor wires in the open slot. Push in both plugs, tie the wires to the rail, then slide the hatch catch shut.',
    check: 'Only soft parts touch the phone', ids: ['phone', 'cradle_pads', 'sensor_connector'], fits: ['cradle_hatch'], lower: true },
  { title: 'Connect the audio', text: both('Phone left and right go to inputs 1 and 2. The piezo goes to input 3, set to INST. Sync goes to input 4.', 'Run the lead from the adapter to the mixer socket. The mixer goes to the white input, and sync to the red one. Plug in the sound card too.'),
    check: both('The 48 V switch is off', 'Windows lists both audio inputs'), ids: ['umc404hd', 'uca222', 'mixer_board', 'soundcard', 'lightning_adapter'],
    fits: ['usb_audio', 'umc404hd', 'jack_plugs', 'uca222', 'rca_plugs', 'mixer_board', 'phone_lead', 'wires_audio', 'sync_lead', 'lightning_adapter'], drawing: both('audio-one-box', 'audio-small-box') },
  { title: 'Confirm the build', text: 'Compare the rig with this model and finish the bench checks. The trace shows what a take will look like: the recording code is written only after you approve the rig.',
    check: 'The rig is built and confirmed', ids: ['phone', 'mems', 'piezo', 'laptop'], fits: [], demo: 'take' }
];
// The parts that later steps will add. The first step shows the finished rig.
export const missingAt = (index) => new Set(STEPS[index].finished ? [] : STEPS.slice(index + 1).flatMap((step) => step.fits));
