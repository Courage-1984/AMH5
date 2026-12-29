// Keeps the rig, layers, view and open panels in the address, so a link restores them.
import { DEFAULTS, setPathState, state } from './state.js';
import { COMPONENT_DB } from './components.js';
import { netlist } from './data.js';
import { VIEW_NAMES } from './camera.js';

const FLAGS = { labels: 'showLabels', xray: 'xrayMode', section: 'sectionCut', keepouts: 'showKeepOuts', magsafe: 'showMagsafe', trace: 'dockOpen' };
const OWN = ['rig', 'view', 'paths', 'part', 'shell', 'explode', ...Object.keys(FLAGS)];
const validPart = (id) => Object.hasOwn(COMPONENT_DB, id) || netlist.nets.some((n) => `net:${n.name}` === id);

// Reads the address into the state. Unknown values are ignored. Returns whether there were any settings.
export function readUrl() {
  const q = new URLSearchParams(window.location.search);
  if (['cradle', 'foam', 'desk'].includes(q.get('rig'))) state.rig = q.get('rig');
  if (VIEW_NAMES.includes(q.get('view'))) state.view = q.get('view');
  if (q.has('paths')) ['A', 'B', 'C'].forEach((p) => setPathState(p, q.get('paths').toUpperCase().includes(p)));
  if (validPart(q.get('part') ?? '')) state.selected = q.get('part');
  if (['30', '0'].includes(q.get('shell'))) state.shellOpacity = Number(q.get('shell')) / 100;
  const explode = Number(q.get('explode'));
  if (explode > 0 && explode <= 100) state.explodeTarget = state.explodeCurrent = explode / 100;
  Object.entries(FLAGS).forEach(([name, key]) => { if (q.get(name) === '1') state[key] = true; });
  return OWN.some((name) => q.has(name));
}

let timer = 0;
export function writeUrl() {
  clearTimeout(timer);   // browsers limit how often the address may change
  timer = setTimeout(() => {
    const q = new URLSearchParams(window.location.search);
    OWN.forEach((name) => q.delete(name));
    if (state.rig !== DEFAULTS.rig) q.set('rig', state.rig);
    if (state.view && state.view !== DEFAULTS.view) q.set('view', state.view);
    const paths = ['A', 'B', 'C'].filter((p) => state.paths[p]).join('');
    if (paths !== 'AB') q.set('paths', paths.toLowerCase());
    if (state.selected) q.set('part', state.selected);
    if (state.shellOpacity !== 1) q.set('shell', String(state.shellOpacity * 100));
    if (state.explodeTarget > 0) q.set('explode', String(Math.round(state.explodeTarget * 100)));
    Object.entries(FLAGS).forEach(([name, key]) => { if (state[key]) q.set(name, '1'); });
    const query = q.toString();
    window.history.replaceState(null, '', `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`);
  }, 150);
}
