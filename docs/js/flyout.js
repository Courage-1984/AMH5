// Small panels to the left of a tool. The mouse or the keyboard on the tool shows one for as long as it stays there.
// A press on the tool keeps it open; the next press, its cross or Escape closes it again.
const LINGER = 280;   // milliseconds: long enough to cross the gap between the tool and its panel
let open = null, kept = false, muted = false, timer = 0;

export function closeFlyout() {
  clearTimeout(timer);
  if (!open) return;
  open.panel.hidden = true;
  open.button.classList.remove('flying');
  open.button.setAttribute('aria-expanded', 'false');
  open = null; kept = false;
}
export const flyoutOpen = () => open !== null;
function place({ button, panel }) {
  const at = button.getBoundingClientRect(), strip = button.closest('#tool-strip').getBoundingClientRect(), low = document.getElementById('dock').getBoundingClientRect(), dock = low.height ? low.top : window.innerHeight;
  // Level with its tool, but clear of the camera's buttons and the dock. The place comes first: the height follows from it.
  const small = window.matchMedia('(max-width: 899px)').matches, camera = document.getElementById('camera-tools').getBoundingClientRect();
  const highest = small ? camera.bottom + 8 : camera.top;
  Object.assign(panel.style, { right: `${Math.round(window.innerWidth - Math.min(strip.left, camera.left) + 6)}px`, maxWidth: `${Math.round(strip.left - 14)}px`, maxHeight: `${Math.round(dock - highest - 8)}px` });
  panel.style.top = `${Math.round(Math.max(highest, Math.min(at.top + at.height / 2 - panel.offsetHeight / 2, dock - panel.offsetHeight - 8)))}px`;
}
function show(fly) {
  clearTimeout(timer);
  if (open === fly || document.body.classList.contains('menu-open')) return;
  closeFlyout();
  open = fly;
  fly.panel.hidden = false;
  fly.button.classList.add('flying');
  fly.button.setAttribute('aria-expanded', 'true');
  place(fly);
}
// *panel* comes straight after *button* in the page, so that Tab leads into it. *before* runs before a press opens it.
export function flyout(button, panel, before = () => {}) {
  const fly = { button, panel }, both = [button, panel];
  button.setAttribute('aria-expanded', 'false');
  const later = () => { clearTimeout(timer); timer = setTimeout(() => { if (open === fly && !kept && !panel.contains(document.activeElement)) closeFlyout(); }, LINGER); };
  both.forEach((el) => {
    el.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') show(fly); });
    el.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse' && open === fly) later(); });
    el.addEventListener('focusin', () => { if (!muted && document.activeElement.matches(':focus-visible')) show(fly); });
    el.addEventListener('focusout', (e) => { if (open === fly && !kept && !both.some((part) => part.contains(e.relatedTarget)) && !both.some((part) => part.matches(':hover'))) closeFlyout(); });
  });
  button.addEventListener('click', () => {
    if (open === fly && kept) { closeFlyout(); return; }
    before();
    show(fly);
    kept = open === fly;
  });
  panel.querySelector('[data-close-fly]').addEventListener('click', () => {
    closeFlyout();
    muted = true; button.focus({ preventScroll: true }); muted = false;   // back to its tool, without opening it again
  });
  panel.addEventListener('pointerdown', () => clearTimeout(timer));
}
document.addEventListener('pointerdown', (e) => { if (open && ![open.button, open.panel].some((el) => el.contains(e.target))) closeFlyout(); });
window.addEventListener('resize', closeFlyout);
