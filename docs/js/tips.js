// Tooltips: one line about the control under the mouse or the keyboard, from its data-tip, with its shortcut from data-key.
const WAIT = 450;   // milliseconds of rest before one shows
const tip = document.createElement('div');
tip.id = 'tip'; tip.setAttribute('role', 'tooltip'); tip.hidden = true;
let timer = 0, owner = null;

// Beside the control and away from its neighbours: left of the tools and menus, right of the left side, else above or below.
function place(el) {
  const at = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight, gap = 8;
  const middle = [at.left + at.width / 2 - w / 2, at.top + at.height / 2 - h / 2], group = el.closest('.menu, .panel, .fly, .side');
  let x = middle[0], y = at.bottom + gap;
  if (el.closest('#rail')) [x, y] = [at.right + gap, middle[1]];
  else if (group || el.closest('#tools')) [x, y] = [(group ?? el).getBoundingClientRect().left - w - gap, middle[1]];
  else if (el.closest('#dock')) y = at.top - h - gap;
  if (x < gap || y + h > window.innerHeight - gap) [x, y] = [middle[0], at.top - h - gap];   // no room there
  if (y < gap) y = at.bottom + gap;
  tip.style.left = `${Math.round(Math.max(gap, Math.min(x, window.innerWidth - w - gap)))}px`;
  tip.style.top = `${Math.round(y)}px`;
}
export function hideTip() {
  clearTimeout(timer);
  owner?.removeAttribute('aria-describedby');
  owner = null; tip.hidden = true;
}
function show(el) {
  // A tool whose list is open is explained by that list.
  if (!el.isConnected || !el.dataset.tip || el.classList.contains('flying') || !el.getClientRects().length) return;
  const { tip: text, key } = el.dataset;
  tip.textContent = text;
  if (key) { const kbd = document.createElement('kbd'); kbd.textContent = key; tip.append(kbd); }
  (el.closest('dialog') ?? document.body).append(tip);   // a dialog covers everything outside it
  tip.hidden = false;
  owner = el; el.setAttribute('aria-describedby', 'tip');
  place(el);
}
const soon = (el, wait) => { hideTip(); if (el) timer = setTimeout(show, wait, el); };
let over = null;
document.addEventListener('pointerover', (e) => {
  const el = e.pointerType === 'mouse' ? e.target.closest?.('[data-tip]') ?? null : null;
  if (el !== over) { over = el; soon(el, WAIT); }
});
document.documentElement.addEventListener('pointerleave', () => { over = null; hideTip(); });
// A window that opens by itself puts the focus on its cross: nobody asked for a hint there. Only the keyboard asks.
let byKey = false;
document.addEventListener('keydown', () => { byKey = true; }, { capture: true, passive: true });
document.addEventListener('pointerdown', () => { byKey = false; }, { capture: true, passive: true });
document.addEventListener('focusin', (e) => { if (byKey && e.target.matches('[data-tip]:focus-visible')) soon(e.target, WAIT); });
document.addEventListener('focusout', hideTip);
['pointerdown', 'keydown', 'wheel'].forEach((type) => document.addEventListener(type, hideTip, { capture: true, passive: true }));
window.addEventListener('resize', hideTip);
