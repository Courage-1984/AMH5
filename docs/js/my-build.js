// "My build": what to buy, what to measure, and how far along you are. The list and the limits come from shopping.py. The ticks and the
// sizes are kept in this browser only, and a link can carry them to another device. They never reach a server: they stand after the #.
import { rig, shopping } from './data.js';
import { buildKey } from './diagrams.js';
import { espBoard, state } from './state.js';
import { stepsDone, printsDone } from './rail.js';
import { stepsOf, printKeys } from './build-tour.js';

const $ = (id) => document.getElementById(id);
const make = (tag, className = '', text = '') => { const el = document.createElement(tag); el.className = className; el.textContent = text; return el; };
export const onMine = { show: () => {}, prints: () => {}, tour: () => {}, say: () => {}, copy: async () => false };   // what the page does for this window, see ui.js

// --- What you have ticked and typed ---
const STORE = 'amh5.mine', ITEMS = new Map(shopping.items.map((item) => [item.key, item])), SIZES = new Map(shopping.measures.map((m) => [m.key, m]));
const plain = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
// Keeps what we know and leaves out the rest, for a damaged store or a link that someone has changed.
function clean(raw) {
  const { bought, sizes } = plain(raw), mine = { bought: {}, sizes: {} };
  Object.entries(plain(bought)).forEach(([key, on]) => { if (ITEMS.has(key) && typeof on === 'boolean') mine.bought[key] = on; });
  Object.entries(plain(sizes)).forEach(([key, values]) => {
    const m = SIZES.get(key);
    if (m && Array.isArray(values)) mine.sizes[key] = m.sizes.map((_, i) => (Number.isFinite(values[i]) && values[i] > 0 && values[i] < 1000 ? values[i] : null));
  });
  return mine;
}
let mine = clean({});
try { mine = clean(JSON.parse(window.localStorage.getItem(STORE))); } catch { /* unreadable or not allowed: start empty */ }
const keep = () => { try { window.localStorage.setItem(STORE, JSON.stringify(mine)); } catch { /* for this visit only, then */ } };

const has = (item) => mine.bought[item.key] ?? item.have;
const itemsNow = () => shopping.items.filter((item) => item.needs[buildKey()] > 0), needed = () => itemsNow().filter((item) => !item.optional);
const measuresNow = () => shopping.measures.filter((m) => (!m.builds.length || m.builds.includes(buildKey())) && (!m.board || m.board === state.espBoard));
const sizesOf = (m) => mine.sizes[m.key] ?? m.sizes.map(() => null);
const measured = (m) => sizesOf(m).every((v) => v !== null);

// What a size means for the print around it. *kind* is 'ok', 'bad' or 'odd'; empty while nothing depends on it.
export function verdictOf({ assumed, low, high }, value) {
  if (value === null) return null;
  if (value < assumed / 2.5 || value > assumed * 2.5) return { kind: 'odd', text: `Far from ${assumed}. Is it in millimetres?` };
  if (high !== null && value > high) return { kind: 'bad', text: `${(value - high).toFixed(2)} mm too large` };
  if (low !== null && value < low) return { kind: 'bad', text: `${(low - value).toFixed(2)} mm too small` };
  return { kind: low === null && high === null ? '' : 'ok', text: low === null && high === null ? 'Noted' : 'Fits' };
}
const printNames = (m) => m.prints.filter((key) => printKeys(state).includes(key)).map((key) => rig.prints[key].name.replace(/^[A-Z](?=[a-z])/, (first) => first.toLowerCase())).join(' and ');
function resultOf(m) {
  const all = m.sizes.map((size, i) => verdictOf(size, sizesOf(m)[i])).filter(Boolean);
  if (all.some((v) => v.kind === 'odd')) return { kind: 'odd', text: 'Check the numbers' };
  if (all.some((v) => v.kind === 'bad')) return { kind: 'bad', text: printNames(m) ? `The ${printNames(m)} must change` : 'Choose another one' };
  if (!measured(m)) return { kind: '', text: '' };
  return printNames(m) ? { kind: 'ok', text: `Fits the ${printNames(m)}` } : { kind: 'ok', text: 'Noted' };
}

// --- How far along you are ---
export function progress() {
  const items = needed(), sizes = measuresNow(), prints = printKeys(state), steps = stepsOf(state), key = buildKey();
  return {
    buy: [items.filter(has).length, items.length], measure: [sizes.filter(measured).length, sizes.length],
    print: [prints.filter((name) => printsDone.has(name)).length, prints.length], build: [steps.filter((step) => stepsDone.has(`${key}/${step.id}`)).length, steps.length]
  };
}
// The first thing that is still open, in the order of the gates in the bench checks.
function nextThing() {
  const item = needed().find((one) => !has(one)), size = measuresNow().find((m) => !measured(m)), wrong = measuresNow().find((m) => ['bad', 'odd'].includes(resultOf(m).kind));
  const print = printKeys(state).find((name) => !printsDone.has(name)), step = stepsOf(state).find((one) => !stepsDone.has(`${buildKey()}/${one.id}`));
  if (item) return { text: `Next, buy: ${item.name}`, act: () => { tab = 'buy'; draw(); point(`[data-item="${item.key}"]`); } };
  if (size) return { text: `Next, measure: ${size.name}`, act: () => { tab = 'measure'; draw(); point(`[data-measure="${size.key}"]`); } };
  if (wrong) return { text: `Look again at: ${wrong.name}`, act: () => { tab = 'measure'; draw(); point(`[data-measure="${wrong.key}"]`); } };
  if (print) return { text: `Next, print: ${rig.prints[print].name}`, act: () => { close(); onMine.prints(print); } };
  if (step) return { text: `Next, build: ${step.title}`, act: () => { close(); onMine.tour(step.id); } };
  return { text: 'All done: sign the bench checks', act: null };
}

// --- The window ---
let tab = 'buy', onlyOpen = false;
const close = () => $('mine').close();
const point = (selector) => { const row = $('mine-body').querySelector(selector); row?.scrollIntoView({ block: 'center' }); row?.querySelector('input')?.focus({ preventScroll: true }); };
const amount = (item) => { const n = item.needs[buildKey()]; return item.unit && n === 1 ? item.unit : `${n}${item.unit ? ` ${item.unit}s` : ''}`; };

function drawBuy() {
  const rows = [], items = itemsNow();
  shopping.groups.forEach((group) => {
    const here = items.filter((item) => item.group === group && !(onlyOpen && has(item)));
    if (!here.length) return;
    rows.push(make('h3', '', group), ...here.map((item) => {
      const row = make('div', 'line'), tick = make('input'), words = make('label'), about = make('small');
      row.dataset.item = item.key;
      tick.type = 'checkbox'; tick.checked = has(item); tick.id = `have-${item.key}`; words.htmlFor = tick.id;
      tick.addEventListener('change', () => { mine.bought[item.key] = tick.checked; keep(); drawTop(); if (onlyOpen) drawBody(); });
      const notes = [item.spec, item.buy ? `Buy ${item.buy}` : '', item.price ? `${item.price}, seen ${shopping.seen}` : '', item.note].filter(Boolean);
      about.textContent = notes.join('. ');
      words.append(make('b', '', item.name), about);
      row.append(tick, make('span', 'amount', amount(item)), words);
      if (item.part) { const show = make('button', '', 'Show'); show.dataset.tip = 'Show it in the rig'; show.addEventListener('click', () => { close(); onMine.show(item.part); }); row.append(show); }
      return row;
    }));
  });
  if (!rows.length) rows.push(make('p', 'none', 'Everything is ticked'));
  return rows;
}
function drawMeasure() {
  return [make('p', 'about', 'Use callipers, in millimetres. The grey figure is what the drawings assume now.'), ...measuresNow().map((m) => {
    const row = make('div', 'line measure'), words = make('div', 'words'), fields = make('div', 'fields'), result = make('span', 'result');
    row.dataset.measure = m.key;
    words.append(make('b', '', m.name)); if (m.how) words.append(make('small', '', m.how));
    const say = () => { const { kind, text } = resultOf(m); result.className = `result ${kind}`; result.textContent = text; };
    m.sizes.forEach((size, i) => {
      const field = make('label', 'field'), input = make('input'), verdict = make('small', 'verdict');
      Object.assign(input, { type: 'number', step: '0.01', min: '0', inputMode: 'decimal', placeholder: String(size.assumed), value: sizesOf(m)[i] ?? '' });
      const judge = () => { const v = verdictOf(size, sizesOf(m)[i]); verdict.className = `verdict ${v?.kind ?? ''}`; verdict.textContent = v?.text ?? ''; };
      input.addEventListener('input', () => {
        const value = input.value === '' ? null : Number(input.value), values = [...sizesOf(m)];
        values[i] = Number.isFinite(value) && value > 0 && value < 1000 ? value : null;
        mine.sizes[m.key] = values; keep(); judge(); say(); drawTop();
      });
      judge();
      field.append(make('span', '', size.name), input, verdict); fields.append(field);
    });
    say();
    row.append(words, fields, result);
    return row;
  })];
}
function drawTop() {
  const now = progress(), next = nextThing();
  $('mine-title').textContent = `My build: ${rig.builds[buildKey()].title}`;
  document.querySelectorAll('[data-mine]').forEach((b) => {
    const [done, all] = now[b.dataset.mine];
    b.querySelector('span').textContent = `${done}/${all}`;
    b.querySelector('i').style.width = `${100 * done / Math.max(1, all)}%`;
    b.classList.toggle('done', done === all);
    if (['buy', 'measure'].includes(b.dataset.mine)) b.setAttribute('aria-pressed', String(b.dataset.mine === tab));
  });
  $('mine-next').textContent = next.text; $('mine-next').disabled = !next.act;
  $('mine-next').onclick = next.act;
}
function drawBody() {
  $('mine-body').replaceChildren(...(tab === 'buy' ? drawBuy() : drawMeasure()));
  $('mine-open').hidden = tab !== 'buy'; $('mine-copy').hidden = tab !== 'measure';
  $('mine-open').setAttribute('aria-pressed', String(onlyOpen));
}
function draw() { drawTop(); drawBody(); }
export function openMine(which = tab) {
  tab = which; draw();
  if (!$('mine').open) $('mine').showModal();
  $('mine-body').scrollTop = 0;
}
document.querySelectorAll('[data-mine]').forEach((b) => b.addEventListener('click', () => {
  const which = b.dataset.mine;
  if (which === 'print') { close(); onMine.prints(); } else if (which === 'build') { close(); onMine.tour(); } else { tab = which; draw(); $('mine-body').scrollTop = 0; }
}));
$('mine-open').addEventListener('click', () => { onlyOpen = !onlyOpen; drawBody(); });

// --- The sizes as text, to enter in config.py ---
export function sizesAsText() {
  const lines = measuresNow().filter((m) => sizesOf(m).some((v) => v !== null)).map((m) => {
    const values = m.sizes.map((size, i) => (sizesOf(m)[i] === null ? null : `${size.name.toLowerCase()} ${sizesOf(m)[i]} (assumed ${size.assumed})`)).filter(Boolean);
    return `${m.key}: ${values.join(', ')}${resultOf(m).text ? `. ${resultOf(m).text}` : ''}`;
  });
  return lines.length ? [`AMH5 sizes in mm, build ${rig.builds[buildKey()].title}, board ${espBoard().name}`, ...lines].join('\n') : '';
}
$('mine-copy').addEventListener('click', async () => {
  const text = sizesAsText();
  if (!text) { say('Nothing is measured yet'); return; }
  say(await onMine.copy(text) ? 'Sizes copied' : 'The browser did not allow copying');
});
let timer = 0;
function say(text) { clearTimeout(timer); $('mine-say').textContent = text; timer = setTimeout(() => { $('mine-say').textContent = ''; }, 5000); }

// --- To another device: everything in one link ---
const pack = (value) => btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(value)))).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
const unpack = (text) => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(text.replaceAll('-', '+').replaceAll('_', '/')), (c) => c.charCodeAt(0))));
export const linkOfMine = () => {
  const address = new URL(window.location.href);
  address.search = `?build=${buildKey()}&board=${state.espBoard}`;
  address.hash = `mine=${pack({ ...mine, prints: printsDone.all(), steps: stepsDone.all() })}`;
  return address.href;
};
$('mine-send').addEventListener('click', async () => say(await onMine.copy(linkOfMine()) ? 'Link copied. Open it on the other device' : 'The browser did not allow copying'));
// A link that carries them asks before it replaces anything.
export function takeFromLink() {
  const found = window.location.hash.match(/^#mine=([\w-]+)$/);
  if (!found) return;
  window.history.replaceState(null, '', window.location.pathname + window.location.search);
  let brought = null;
  try { brought = unpack(found[1]); } catch { onMine.say('This link is damaged'); return; }
  const known = clean(brought), lists = [['prints', printsDone, (key) => Object.hasOwn(rig.prints, key)], ['steps', stepsDone, (key) => /^[a-z0-9-]{1,30}\/[a-z0-9-]{1,30}$/.test(key)]];
  const ticks = Object.values(known.bought).filter(Boolean).length, sizes = Object.keys(known.sizes).length;
  $('mine-brought').textContent = `It carries ${ticks} bought parts, ${sizes} measured parts and your ticks for prints and steps. Replace what this device has?`;
  $('mine-take').onclick = () => {
    mine = known; keep();
    lists.forEach(([name, store, good]) => store.replace((Array.isArray(brought[name]) ? brought[name] : []).filter((key) => typeof key === 'string' && good(key))));
    $('mine-asks').close(); openMine('buy');
  };
  $('mine-asks').showModal();
}
