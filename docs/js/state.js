// Mutable view state shared between modules, and which signal path each part belongs to.
import { rig } from './data.js';

const first = rig.builds[rig.default_build];
// The first cut runs through the middle of the sensors.
const CUT_AT = Math.round((rig.placement.mems.y_min_mm + rig.placement.mems.y_max_mm - rig.phone.length_mm) * 5) / 10;
export const DEFAULTS = {
  rig: 'cradle',            // 'cradle', 'foam' or 'desk'
  view: 'overview',         // a camera view, or null once the visitor has moved the camera
  labels: 'main',           // 'off', 'main' or 'all'
  audio: first.audio,   // a key of rig.audio_setups: how sound reaches the laptop
  hubBuild: first.hub_board, // 'breadboard' for the trial, 'soldered' for the finished hub
  espBoard: rig.default_esp32_board,   // a key of rig.esp32_boards. No build depends on it
  xrayMode: false,
  sectionCut: false,        // true: a flat cut through the rig, see cut.js
  cutAxis: 'y',             // the phone's axis that it moves along
  cutAt: CUT_AT,            // millimetres along that axis
  cutFlip: false,           // true: the other side of the cut is taken away
  showKeepOuts: false,
  showMagsafe: false,
  showTaptic: false,        // the Taptic Engine, seen through everything
  motorOpen: false,         // the same, opened, seen through the phone
  slowMotion: false,        // the phone moves as its motor makes it, slowly and enlarged, see vibration.js
  motionMap: false,         // how much each place of the phone moves, in colours on both its faces
  showArrows: true,         // the accelerometer's axes
  showSizes: false,         // the phone's length, width and thickness
  phoneOnly: false,         // true: hide everything but the phone
  phoneOut: false,          // true: the phone is lifted out of its cradle, or off the foam
  showSensors: false,       // true: the sensors stay on the phone while it is shown alone or lifted out
  noLaptop: false,          // true: the laptop is left out, for a view that looks past it
  shellOpacity: 1,          // cradle shell: 1, 0.3 or 0
  explodeTarget: 0,         // 0 to 1
  printColours: false,      // true: every print has a colour of its own
  flat: false,              // true: no perspective, as in a technical drawing
  softShade: true,          // corners a little darker, see shade.js
  dockOpen: false
};
// P is the phone's sound; S is the buttons and the sync pulse.
const pathsFor = (letters) => Object.fromEntries([...'ABCPS'].map((path) => [path, letters.includes(path)]));
const defaultPaths = () => pathsFor(first.paths);
export const state = {
  ...DEFAULTS,
  paths: defaultPaths(),
  explodeCurrent: 0,
  outCurrent: 0,            // 0 to 1 while the phone is being lifted out
  selected: null,           // a part ID, or 'net:SCK' for one wire
  focus: null,              // { parts: Set, nets: Set } that stay solid while the rest fades
  lent: {},                 // the visitor's own settings that a view has replaced for now
  spotlight: null,          // part IDs that a view keeps solid, or 'wires'
  stop: null,               // the stop of the phone tour that is shown, see phone-tour.js
  act: null,                // the place of "See it work" that is shown, see vibration.js
  compare: false,           // true: the same phone in all three rigs, on a stage of its own, see compare.js
  printFocus: null,         // the print that the Prints panel points out in the rig, as a part ID
  fx: {},                   // what a scene animation moves for as long as it plays, see scenes.js. Never a setting
  isolate: false,           // true: hide everything but the selected part
  measuring: false,         // true: taps set measuring points
  turning: null,            // the part that is being turned on its own, see turn.js
  viewing: null,            // the print that is shown alone, a key of rig.prints
  onBed: false,             // true: it lies on the printer's bed
  missing: null,            // part IDs that the build tour has not fitted yet
  aside: false,             // true: the tour has the phone face-down beside the cradle
  step: null,               // the step of the build tour that is shown, see build-tour.js
  stepParts: null,          // the parts it is about, named in the scene
  lowering: 0,              // 1 to 0 while the tour lowers the phone into the cradle
  below: false              // true while the camera is under the desk
};
// A view may switch settings on. The visitor's own ones are kept, and come back with the next view.
export function giveBack() { Object.assign(state, state.lent); state.lent = {}; }
export function lend(settings = {}) {
  giveBack();
  state.lent = Object.fromEntries(Object.keys(settings).map((key) => [key, state[key]]));
  Object.assign(state, settings);
}
// A setting that the visitor changes during such a view is theirs from then on.
export function takeOver(...keys) { keys.forEach((key) => { delete state.lent[key]; }); }
// What belongs in a link: with a named view the visitor's own settings, for the view brings its own.
export const linked = (key) => ((state.view || state.stop || state.act) && Object.hasOwn(state.lent, key) ? state.lent[key] : state[key]);
export const resetState = () => Object.assign(state, DEFAULTS, { lent: {}, stop: null, act: null, printFocus: null, isolate: false, measuring: false, aside: false, paths: defaultPaths() });

// A build sets the audio box and the paths together. The key of the build that matches them now, or null. The hub's board and
// the ESP32 board are chosen apart from it.
export const buildNow = () => Object.keys(rig.builds).find((name) => {
  const b = rig.builds[name];
  return b.audio === state.audio && [...'ABCPS'].every((path) => state.paths[path] === b.paths.includes(path));
}) ?? null;
export function applyBuild(name) {
  const b = rig.builds[name];
  Object.assign(state, { audio: b.audio, paths: pathsFor(b.paths) });
}
// Path B and Path C share one piezo, so switching one on switches the other off.
export function setPathState(path, on) {
  state.paths[path] = on;
  if (on && 'BC'.includes(path)) state.paths[path === 'B' ? 'C' : 'B'] = false;
}

// Small items belong to a bigger part: they come and go with it.
export const PARENT = {
  esp32_usb: 'esp32', esp32_uart: 'esp32', esp32_5v: 'esp32',
  phone_cameras: 'phone', phone_port: 'phone', phone_speaker: 'phone', phone_mics: 'phone', phone_buttons: 'phone', sim_tray: 'phone', magsafe: 'phone', keep_outs: 'phone', taptic: 'phone',
  f1: 'sensor_hub', r10: 'sensor_hub', r11: 'sensor_hub', r12: 'sensor_hub', r13: 'sensor_hub', c2: 'sensor_hub', c3: 'sensor_hub', r1: 'sensor_hub', d3: 'sensor_hub', d4: 'sensor_hub', cap_1uf: 'sensor_hub',
  pathc_plug: 'pathc_circuit', r2: 'pathc_circuit', r3: 'pathc_circuit', r4: 'pathc_circuit', d1: 'pathc_circuit', d2: 'pathc_circuit',
  r8: 'mixer_board', r9: 'mixer_board', mixer_jack: 'mixer_board', mixer_sync_jack: 'mixer_board',
  hub_breadboard: 'sensor_hub', hub_jumpers: 'sensor_hub',
  button_sync: 'pod_board', button_mark: 'pod_board', status_led: 'pod_board', pod_plug: 'control_board', r5: 'control_board', r6: 'control_board', r7: 'control_board', r14: 'control_board', r15: 'control_board', sync_socket: 'control_board',
  adapter_saddle: 'cradle_arm', arm_foot: 'cradle_arm', cradle_vents: 'cradle_shell', cradle_feet: 'cradle_shell', hatch_buttons: 'cradle_shell', board_hooks: 'esp32_tray', module_foam: 'electronics_base', cable_clips: 'cradle_shell'
};
// Every print. They fade and hide together.
export const MODULES = ['cradle_shell', 'cradle_hatch', 'cradle_arm', 'electronics_base', 'hub_tray', 'esp32_tray', 'path_c_tray', 'button_pod', 'mixer_tray', 'card_tray', 'sensor_jig'];
export const inShell = (id) => MODULES.includes(id) || MODULES.includes(PARENT[id]);
// Parts of the hub that exist in one way of building it only.
export const BUILD_OF = { hub_breadboard: 'breadboard', hub_jumpers: 'breadboard' };
// Drawn only when switched on, or when selected.
export const OVERLAYS = ['taptic', 'magsafe', 'keep_outs'];
export const childrenOf = (id) => Object.keys(PARENT).filter((child) => PARENT[child] === id);
export const familyOf = (id) => [id, ...childrenOf(id)];

// Beside the rig, not part of it: left out when the whole rig is framed.
export const DESK_THINGS = /^(desk|laptop|usb_)/;

const PATHS_OF = {
  mems: 'A', esp32: 'ACS', breadboard: 'ACS', usb_cable: 'ACS',
  piezo: 'BC', mount_tape: 'ABC', sensor_hub: 'AB', sensor_connector: 'ABC', r1: 'B', d3: 'B', d4: 'B', cap_1uf: 'B',
  f1: 'A', r10: 'A', r11: 'A', r12: 'A', r13: 'A', c2: 'A', c3: 'A', trs_plug: 'B', soundcard: 'B', card_holder: 'B', wires_b: 'B',
  wires_c: 'C', pathc_circuit: 'C', path_c_tray: 'C',
  control_board: 'S', pod_board: 'S', pod_lead: 'S', button_pod: 'S', piezo_lead: 'B', sync_lead: 'S', wires_sync: 'S', card_tray: 'B',
  umc404hd: 'BPS', umc202hd: 'BPS', jack_plugs: 'BPS', uca222: 'PS', rca_plugs: 'PS', mixer_board: 'P', mixer_tray: 'P', phone_lead: 'P', wires_audio: 'P', usb_audio: 'BPS'
};
// The audio setups that have a part. A part that is not listed belongs to all of them.
export const SETUPS_OF = {
  umc404hd: ['one_box'], umc202hd: ['two_input'], jack_plugs: ['two_input', 'one_box'], mixer_sync_jack: ['two_input'],
  mixer_board: ['two_input', 'small_box'], mixer_tray: ['two_input', 'small_box'],
  uca222: ['small_box'], rca_plugs: ['small_box'], cap_1uf: ['small_box'], trs_plug: ['small_box'], soundcard: ['small_box'], card_holder: ['small_box'], card_tray: ['small_box']
};
export const inSetup = (setups) => !setups?.length || setups.includes(state.audio);
// A board with one USB socket has no second one to leave empty.
export const onBoard = (id) => id !== 'esp32_uart' || espBoard().sockets.length > 1;
export const espBoard = () => rig.esp32_boards[state.espBoard];
export const audioSetup = () => rig.audio_setups[state.audio];
// Where the sync pulse goes through the mixer, the mixer stays while either of the two is shown.
const SHARED = ['mixer_board', 'wires_audio', 'mixer_tray'];
export const RIG_OF = {
  cradle_shell: 'cradle', cradle_arm: 'cradle', electronics_base: 'cradle', hub_tray: 'cradle', esp32_tray: 'cradle', path_c_tray: 'cradle', button_pod: 'cradle', mixer_tray: 'cradle', card_tray: 'cradle', sensor_jig: 'cradle', cradle_pads: 'cradle', cradle_bumpers: 'cradle', cradle_hatch: 'cradle', card_holder: 'cradle',
  foam: 'foam', cloth: 'foam', adapter_rest: 'foam', breadboard: 'bench'
};
export const pathsOf = (id) => (SHARED.includes(id) && audioSetup().sync_on_phone_input && 'PS') || (PATHS_OF[id] ?? (id.startsWith('wire_') ? 'A' : ''));
const inRig = (rig) => !rig || rig === state.rig || (rig === 'bench' && state.rig !== 'cradle');
// The jig is a tool, not a part of the finished rig: it shows while the tour sets the sensors, when chosen, and when exploded.
const jigOut = () => phoneAside() || state.selected === 'sensor_jig' || state.printFocus === 'sensor_jig' || state.explodeTarget > 0;
// Mechanical parts belong to no path and are always shown, unless the build tour has yet to fit them.
export function partShown(id) {
  if (state.missing?.has(id) || !inRig(RIG_OF[id]) || (id === 'sensor_jig' && !jigOut())) return false;
  if (BUILD_OF[id] && BUILD_OF[id] !== state.hubBuild) return false;
  if (!inSetup(SETUPS_OF[id]) || !onBoard(id)) return false;
  if (PARENT[id] && !partShown(PARENT[id])) return false;
  const paths = pathsOf(id);
  return paths === '' || [...paths].some((p) => state.paths[p]);
}
export const phoneAside = () => state.aside && state.rig === 'cradle';
// The bare phone: alone it has no sensors on it, unless they are asked for. Lifted out of the cradle it leaves them there. On the
// foam and the desk they lie on top of it, so there they go while it is lifted.
export const SENSOR_PARTS = ['mems', 'piezo', 'mount_tape'];
export const sensorsHidden = () => !state.showSensors && (state.phoneOnly || (state.phoneOut && state.rig !== 'cradle'));
// While the tour has no sensors in the cradle, their plugs and wires are away too.
export const sensorsAway = () => (state.rig === 'cradle' && (phoneAside() || Boolean(state.missing?.has('mems')))) || sensorsHidden();
export const pathKey = (net) => ({ audio: 'P', sync: 'S' })[net.path] ?? net.path;

export const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
