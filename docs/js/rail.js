// The left side of the screen: what the wire colours mean, the steps of the build guide, or the prints to tick off. One at a time.
import { rig } from './data.js';
import { state } from './state.js';

// Ticks are kept in this browser only. Where it does not allow that, they last for this visit.
function ticks(name) {
  let kept = [];
  try { kept = JSON.parse(window.localStorage.getItem(name)) ?? []; } catch { /* unreadable or not allowed: start empty */ }
  const set = new Set(Array.isArray(kept) ? kept.filter((item) => typeof item === 'string') : []);
  return {
    has: (item) => set.has(item),
    put(item, on) {
      if (on) set.add(item); else set.delete(item);
      try { window.localStorage.setItem(name, JSON.stringify([...set])); } catch { /* as above */ }
    }
  };
}
export const stepsDone = ticks('amh5.steps'), printsDone = ticks('amh5.prints');

const SIGNALS = { A: ['Motion', 'From the accelerometer'], B: ['Piezo', 'Piezo to an audio input'], C: ['Path C', 'Piezo to the ESP32-S3'], S: ['Buttons', 'SYNC, MARK and the sync pulse'], P: ['Phone audio', "The phone's own sound"] };
const $ = (id) => document.getElementById(id);
const make = (tag, className, text = '') => { const el = document.createElement(tag); el.className = className; el.textContent = text; return el; };
const row = (mark, name) => { const button = make('button', ''); button.append(mark, make('span', 'name', name)); return button; };

export const onRail = { signal: () => {}, step: () => {}, print: () => {} };
const signalButtons = Object.entries(SIGNALS).map(([path, [name, meaning]]) => {
  const button = row(make('i', `dot path-${path.toLowerCase()}`), name);
  button.dataset.signal = path; button.dataset.tip = `${name}: ${meaning}`; button.setAttribute('aria-label', name);
  button.addEventListener('click', () => onRail.signal(path));
  return button;
});
$('rail-signals').append(make('p', 'caption', 'Signals'), ...signalButtons);

let stepButtons = [];
// *steps* are the guide's, *at* is the open one or -1, and *prints* are those of the open Prints panel, or null.
export function drawRail(steps, at, prints) {
  const show = at >= 0 ? 'rail-steps' : prints ? 'rail-prints' : 'rail-signals';
  ['rail-signals', 'rail-steps', 'rail-prints'].forEach((id) => { $(id).hidden = id !== show; });
  signalButtons.forEach((b) => b.setAttribute('aria-pressed', String(state.paths[b.dataset.signal])));
  if (show === 'rail-steps') {
    if (!stepButtons.length) {
      stepButtons = steps.map(({ title }, i) => {
        const button = row(make('i', 'number', String(i + 1)), title);
        button.dataset.step = String(i);
        button.addEventListener('click', () => onRail.step(i));
        return button;
      });
      $('rail-steps').append(make('p', 'caption', 'Build steps'), ...stepButtons);
    }
    stepButtons.forEach((button, i) => {
      const done = stepsDone.has(steps[i].title);
      button.classList.toggle('done', done);
      button.dataset.tip = `${steps[i].title}${done ? ', checked' : ''}`;
      if (i === at) button.setAttribute('aria-current', 'step'); else button.removeAttribute('aria-current');
    });
    stepButtons[at].scrollIntoView({ block: 'nearest' });
  }
  if (show === 'rail-prints') drawPrints(prints);
}
let listed = '';
function drawPrints(keys) {
  if (keys.join() !== listed) {   // only for another set of prints, so that the keyboard keeps its place in the list
    listed = keys.join();
    $('rail-prints').replaceChildren(make('p', 'caption'), ...keys.map((key, i) => {
      const { name, quantity } = rig.prints[key], line = make('div', 'print'), tick = make('input', ''), button = row(make('i', 'number', String(i + 1)), quantity > 1 ? `${name} ×${quantity}` : name);
      tick.type = 'checkbox'; tick.checked = printsDone.has(key);
      tick.setAttribute('aria-label', `${name} is printed`); tick.dataset.printed = key; tick.dataset.tip = 'Tick it once it is printed';
      tick.addEventListener('change', () => { printsDone.put(key, tick.checked); count(keys); });
      button.dataset.print = key; button.dataset.tip = `Show the ${name.toLowerCase()} alone`;
      button.addEventListener('click', () => onRail.print(key));
      line.append(tick, button);
      return line;
    }));
    count(keys);
  }
  $('rail-prints').querySelectorAll('[data-print]').forEach((b) => { if (b.dataset.print === state.viewing) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
}
const count = (keys) => { $('rail-prints').querySelector('.caption').textContent = `Printed ${keys.filter((key) => printsDone.has(key)).length}/${keys.length}`; };
