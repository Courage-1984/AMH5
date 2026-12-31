// The left side of the screen: the chapters of the build tour, or the prints to tick off. One at a time, or nothing.
import { rig } from './data.js';
import { CHAPTERS } from './build-tour.js';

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
export const stepsDone = ticks('amh5.tour.done'), printsDone = ticks('amh5.prints');
// The step at which each build's tour was left.
export const tourPlace = {
  all() { try { return JSON.parse(window.localStorage.getItem('amh5.tour.at')) ?? {}; } catch { return {}; } },
  get(build) { return this.all()[build]; },
  put(build, id) { try { window.localStorage.setItem('amh5.tour.at', JSON.stringify({ ...this.all(), [build]: id })); } catch { /* not allowed: it starts at the beginning */ } }
};

const $ = (id) => document.getElementById(id);
const make = (tag, className, text = '') => { const el = document.createElement(tag); el.className = className; el.textContent = text; return el; };
const row = (mark, name) => { const button = make('button', ''); button.append(mark, make('span', 'name', name)); return button; };

export const onRail = { step: () => {}, print: () => {} };
// *tour* is { steps, at, build } while the build tour is open, or null. *prints* belong to the open Prints panel, or it is null: the
// *keys* in their order, how many of them the build needs (*mine*), and the one that is shown (*at*).
export function drawRail(tour, prints) {
  const show = tour ? 'rail-steps' : prints ? 'rail-prints' : null;
  $('rail').hidden = !show;
  ['rail-steps', 'rail-prints'].forEach((id) => { $(id).hidden = id !== show; });
  if (tour) drawTour(tour);
  if (show === 'rail-prints') drawPrints(prints);
}
let drawn = '';
// The chapters with how many of their steps are ticked off. The open one shows its steps.
function drawTour({ steps, at, build }) {
  const open = steps[at].chapter, chapters = [...new Set(steps.map((step) => step.chapter))], done = (step) => stepsDone.has(`${build}/${step.id}`);
  const key = [build, open, ...steps.map((step) => step.id)].join();
  if (key !== drawn) {   // only then, so that the keyboard keeps its place in the list
    drawn = key;
    $('rail-steps').replaceChildren(make('p', 'caption', 'Build tour'), ...chapters.flatMap((chapter, n) => {
      const inside = steps.filter((step) => step.chapter === chapter), head = row(make('i', 'number', String(n + 1)), CHAPTERS[chapter]);
      head.className = 'chapter'; head.dataset.chapter = chapter; head.append(make('small', ''));
      head.setAttribute('aria-expanded', String(chapter === open));
      head.addEventListener('click', () => onRail.step(inside[0].index));
      if (chapter !== open) return [head];
      return [head, ...inside.map((step, i) => {
        const button = row(make('i', 'number', String(i + 1)), step.title);
        button.dataset.step = step.id; button.className = 'step';
        button.addEventListener('click', () => onRail.step(step.index));
        return button;
      })];
    }));
  }
  chapters.forEach((chapter) => {
    const inside = steps.filter((step) => step.chapter === chapter), ticked = inside.filter(done).length, head = $('rail-steps').querySelector(`[data-chapter=${chapter}]`);
    head.querySelector('small').textContent = `${ticked}/${inside.length}`;
    head.classList.toggle('done', ticked === inside.length);
    head.dataset.tip = `${CHAPTERS[chapter]}, ${ticked} of ${inside.length} checked`;
  });
  steps.filter((step) => step.chapter === open).forEach((step) => {
    const button = $('rail-steps').querySelector(`[data-step="${step.id}"]`);
    button.classList.toggle('done', done(step));
    button.dataset.tip = `${step.title}${done(step) ? ', checked' : ''}`;
    if (step.index === at) { button.setAttribute('aria-current', 'step'); button.scrollIntoView({ block: 'nearest' }); } else button.removeAttribute('aria-current');
  });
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
