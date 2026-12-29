// Mutable view state shared between modules, and which signal path each part belongs to.
export const DEFAULTS = {
  rig: 'cradle',            // 'cradle', 'foam' or 'desk'
  view: 'overview',         // a camera view, or null once the visitor has moved the camera
  showLabels: false,
  xrayMode: false,
  sectionCut: false,
  showKeepOuts: false,
  showMagsafe: false,
  shellOpacity: 1,          // cradle shell: 1, 0.3 or 0
  explodeTarget: 0,         // 0 to 1
  dockOpen: false
};
const defaultPaths = () => ({ A: true, B: true, C: false });
export const state = {
  ...DEFAULTS,
  paths: defaultPaths(),
  explodeCurrent: 0,
  selected: null,           // a part ID, or 'net:SCK' for one wire
  focus: null,              // { parts: Set, nets: Set } that stay solid while the rest fades
  spotlight: null,          // part IDs that the Sensors view keeps solid
  missing: null,            // part IDs that the build guide has not fitted yet
  lowering: 0,              // 1 to 0 while the guide lowers the phone into the cradle
  below: false              // true while the camera is under the desk
};
export const resetState = () => Object.assign(state, DEFAULTS, { paths: defaultPaths() });

// Path B and Path C share one piezo, so switching one on switches the other off.
export function setPathState(path, on) {
  state.paths[path] = on;
  if (on && path !== 'A') state.paths[path === 'B' ? 'C' : 'B'] = false;
}

const PATHS_OF = {
  mems: 'A', esp32: 'AC', breadboard: 'AC', usb_cable: 'AC',
  piezo: 'BC', wires_b: 'B', passives_b: 'B', cap_1uf: 'B', trs_plug: 'B', soundcard: 'B',
  wires_c: 'C', pathc_circuit: 'C'
};
// Mechanical parts belong to no path and are always shown, unless the build guide has yet to fit them.
export function partShown(partId) {
  if (state.missing?.has(partId)) return false;
  const paths = PATHS_OF[partId] ?? (partId.startsWith('wire_') ? 'A' : '');
  return paths === '' || [...paths].some((p) => state.paths[p]);
}

export const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
