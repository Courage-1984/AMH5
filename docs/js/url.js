// Keeps the rig, layers, view and open panels in the address, so a link restores them.
import { DEFAULTS, applyBuild, buildNow, linked, setPathState, state } from './state.js';
import { COMPONENT_DB } from './components.js';
import { netlist, rig } from './data.js';
import { VIEW_NAMES } from './views.js';
import { STOP_NAMES } from './phone-tour.js';
import { ACT_NAMES } from './vibration.js';
import { framed, poseInWords } from './camera.js';

const FLAGS = { slow: 'slowMotion', map: 'motionMap', motor: 'motorOpen', colours: 'printColours', taptic: 'showTaptic', sizes: 'showSizes', phone: 'phoneOnly', out: 'phoneOut', sensors: 'showSensors', xray: 'xrayMode', keepouts: 'showKeepOuts', magsafe: 'showMagsafe', trace: 'dockOpen', flat: 'flat', only: 'isolate' };
const OWN = ['rig', 'view', 'build', 'paths', 'part', 'shell', 'explode', 'labels', 'audio', 'hub', 'board', 'hide', 'section', 'arrows', 'print', 'bed', 'inrig', 'cam', 'stop', 'act', 'compare', 'step', 'ar', ...Object.keys(FLAGS)];
// Prints that were renamed or merged, so that old links still open the right part.
const RENAMED = { hub_module: 'hub_tray', bay_module: 'electronics_base', audio_dock: 'mixer_tray', audio_tray: 'mixer_tray', dovetails: 'electronics_base', mixer_box: 'mixer_tray' };
const AUDIO = { two: 'two_input', small: 'small_box', one: 'one_box' };   // names in links
const validPart = (id) => Object.hasOwn(COMPONENT_DB, id) || netlist.nets.some((n) => `net:${n.name}` === id);

// Reads the address into the state. Unknown values are ignored. Returns whether there were any settings.
export function readUrl() {
  const q = new URLSearchParams(window.location.search);
  if (['cradle', 'foam', 'desk'].includes(q.get('rig'))) state.rig = q.get('rig');
  if (VIEW_NAMES.includes(q.get('view'))) state.view = q.get('view');
  // A build first; anything that the link says about its parts then goes on top.
  if (Object.hasOwn(rig.builds, q.get('build') ?? '')) applyBuild(q.get('build'));
  if (q.has('paths')) ['A', 'B', 'C'].forEach((p) => setPathState(p, q.get('paths').toUpperCase().includes(p)));
  if ((q.get('hide') ?? '').includes('p')) state.paths.P = false;
  if ((q.get('hide') ?? '').includes('s')) state.paths.S = false;
  if (Object.hasOwn(AUDIO, q.get('audio') ?? '')) state.audio = AUDIO[q.get('audio')];
  if (['breadboard', 'soldered'].includes(q.get('hub'))) state.hubBuild = q.get('hub');
  if (Object.hasOwn(rig.esp32_boards, q.get('board') ?? '')) state.espBoard = q.get('board');
  if (['off', 'main', 'all'].includes(q.get('labels'))) state.labels = q.get('labels');
  if (q.get('labels') === '1') state.labels = 'main';   // links from before 'All' existed
  const part = q.get('part') ?? '', known = Object.hasOwn(RENAMED, part) ? RENAMED[part] : part;
  if (validPart(known)) state.selected = known;
  if (['30', '0'].includes(q.get('shell'))) state.shellOpacity = Number(q.get('shell')) / 100;
  const explode = Number(q.get('explode'));
  if (explode > 0 && explode <= 100) state.explodeTarget = state.explodeCurrent = explode / 100;
  Object.entries(FLAGS).forEach(([name, key]) => { if (q.get(name) === '1') state[key] = true; });
  if (state.phoneOnly) state.phoneOut = false;
  if (STOP_NAMES.includes(q.get('stop'))) state.stop = q.get('stop');   // main.js goes there
  if (ACT_NAMES.includes(q.get('act'))) state.act = q.get('act');
  if (q.get('compare') === '1') state.compare = true;
  if (Object.hasOwn(rig.prints, q.get('print') ?? '')) Object.assign(state, { viewing: q.get('print'), onBed: q.get('bed') === '1', printFocus: q.get('inrig') === '1' ? rig.prints[q.get('print')].part : null });   // main.js opens it
  if (/^[a-z0-9-]{1,30}$/.test(q.get('step') ?? '')) state.step = q.get('step');   // main.js opens the tour there
  if (q.get('arrows') === '0') state.showArrows = false;
  // The section, as in y44.5 or x-12f: the axis, the place on it, and f when it is flipped. Older links only say 1.
  const cut = (q.get('section') ?? '').match(/^(?:1|([xyz])(-?\d{1,3}(?:\.\d)?)(f?))$/);
  if (cut) Object.assign(state, { sectionCut: true }, cut[1] && { cutAxis: cut[1], cutAt: Number(cut[2]), cutFlip: cut[3] === 'f' });
  if (!state.selected) state.isolate = false;
  return OWN.some((name) => q.has(name));
}

let timer = 0;
export function writeUrl() {
  if (!timer) timer = setTimeout(writeNow, 150);   // browsers limit how often the address may change. One that waits is never put off
}
export function writeNow() {
  clearTimeout(timer); timer = 0;
  const q = new URLSearchParams(window.location.search);
  OWN.forEach((name) => q.delete(name));
  if (state.rig !== DEFAULTS.rig) q.set('rig', state.rig);
  if (state.view && state.view !== DEFAULTS.view) q.set('view', state.view);
  const build = buildNow();
  if (build && build !== rig.default_build) q.set('build', build);
  if (!build) {   // a mix of one's own is written out in full, so that it means the same whatever the defaults become
    q.set('paths', ['A', 'B', 'C'].filter((p) => state.paths[p]).join('').toLowerCase());
    const hidden = ['P', 'S'].filter((p) => !state.paths[p]).join('');
    if (hidden) q.set('hide', hidden.toLowerCase());
    q.set('audio', Object.keys(AUDIO).find((name) => AUDIO[name] === state.audio));
  }
  if (state.step) q.set('step', state.step);
  if (state.hubBuild !== DEFAULTS.hubBuild && !state.step) q.set('hub', state.hubBuild);
  if (state.espBoard !== DEFAULTS.espBoard) q.set('board', state.espBoard);
  if (state.labels !== DEFAULTS.labels) q.set('labels', state.labels);
  if (state.selected) q.set('part', state.selected);
  if (linked('shellOpacity') !== 1) q.set('shell', String(linked('shellOpacity') * 100));
  if (linked('explodeTarget') > 0) q.set('explode', String(Math.round(linked('explodeTarget') * 100)));
  Object.entries(FLAGS).forEach(([name, key]) => { if (linked(key) && !(state.step && key === 'printColours')) q.set(name, '1'); });
  if (state.stop) q.set('stop', state.stop);
  if (state.act) q.set('act', state.act);
  if (state.compare) q.set('compare', '1');
  if (state.viewing) q.set('print', state.viewing);
  if (state.viewing && state.onBed) q.set('bed', '1');
  if (state.printFocus) { q.set('print', Object.keys(rig.prints).find((key) => rig.prints[key].part === state.printFocus)); q.set('inrig', '1'); }
  if (!state.showArrows) q.set('arrows', '0');
  if (linked('sectionCut')) q.set('section', `${linked('cutAxis')}${linked('cutAt')}${linked('cutFlip') ? 'f' : ''}`);
  const cam = state.step && !state.selected && framed() ? '' : poseInWords();   // only once the camera has left the named views
  if (cam) q.set('cam', cam);
  const query = q.toString(), address = `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`;
  if (address !== `${window.location.pathname}${window.location.search}${window.location.hash}`) window.history.replaceState(null, '', address);
}
