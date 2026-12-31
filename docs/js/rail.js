// The left side of the screen: the steps of the build guide, or the prints to tick off. One at a time, or nothing.
import { rig } from './data.js';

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

const $ = (id) => document.getElementById(id);
const make = (tag, className, text = '') => { const el = document.createElement(tag); el.className = className; el.textContent = text; return el; };
const row = (mark, name) => { const button = make('button', ''); button.append(mark, make('span', 'name', name)); return button; };

export const onRail = { step: () => {}, print: () => {} };
let stepButtons = [];
// *steps* are the guide's, *at* is the open one or -1. *prints* belong to the open Prints panel, or it is null: the *keys* in their
// order, how many of them the build needs (*mine*), and the one that is shown (*at*).
export function drawRail(steps, at, prints) {
  const show = at >= 0 ? 'rail-steps' : prints ? 'rail-prints' : null;
  $('rail').hidden = !show;
  ['rail-steps', 'rail-prints'].forEach((id) => { $(id).hidden = id !== show; });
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
function drawPrints({ keys, mine, at }) {
  if (keys.join() + mine !== listed) {   // only for another build, so that the keyboard keeps its place in the list
    listed = keys.join() + mine;
    const lines = keys.map((key, i) => {
      const { name, quantity } = rig.prints[key], line = make('div', i < mine ? 'print' : 'print other'), tick = make('input', ''), button = row(make('i', 'number', String(i + 1)), quantity > 1 ? `${name} ×${quantity}` : name);
      tick.type = 'checkbox'; tick.checked = printsDone.has(key);
      tick.setAttribute('aria-label', `${name} is printed`); tick.dataset.printed = key; tick.dataset.tip = 'Tick it once it is printed';
      tick.addEventListener('change', () => { printsDone.put(key, tick.checked); count(keys.slice(0, mine)); });
      button.dataset.print = key; button.dataset.tip = `Show the ${name.toLowerCase()}`;
      button.addEventListener('click', () => onRail.print(key));
      line.append(tick, button);
      return line;
    });
    if (mine < keys.length) lines.splice(mine, 0, make('p', 'caption', 'Not in this build'));
    $('rail-prints').replaceChildren(make('p', 'caption'), ...lines);
    count(keys.slice(0, mine));
  }
  $('rail-prints').querySelectorAll('[data-print]').forEach((b) => { if (b.dataset.print === at) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
}
const count = (keys) => { $('rail-prints').querySelector('.caption').textContent = `Printed ${keys.filter((key) => printsDone.has(key)).length}/${keys.length}`; };
