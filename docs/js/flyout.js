// Small panels to the left of a tool. They open while the mouse or the keyboard is on the tool, and after a tap on it.
const LINGER = 280;   // milliseconds: long enough to cross the gap between the tool and its panel
let open = null, timer = 0;

export function closeFlyout() {
  clearTimeout(timer);
  if (!open) return;
  open.panel.hidden = true;
  open.button.classList.remove('flying');
  open = null;
}
export const flyoutOpen = () => open !== null;
function place({ button, panel }) {
  const at = button.getBoundingClientRect(), strip = button.closest('#tool-strip').getBoundingClientRect(), dock = document.getElementById('dock').getBoundingClientRect().top;
  // Level with its tool, but clear of the camera's buttons above and the dock below. The place comes first: the height follows from it.
  const highest = document.getElementById('camera-tools').getBoundingClientRect().bottom + 8;
  Object.assign(panel.style, { right: `${Math.round(window.innerWidth - strip.left + 6)}px`, maxWidth: `${Math.round(strip.left - 14)}px`, maxHeight: `${Math.round(dock - highest - 8)}px` });
  panel.style.top = `${Math.round(Math.max(highest, Math.min(at.top + at.height / 2 - panel.offsetHeight / 2, dock - panel.offsetHeight - 8)))}px`;
}
function show(fly) {
  clearTimeout(timer);
  if (open === fly || document.body.classList.contains('menu-open')) return;
  closeFlyout();
  open = fly;
  fly.panel.hidden = false;
  fly.button.classList.add('flying');
  place(fly);
}
// *panel* comes straight after *button* in the page, so that Tab leads into it.
export function flyout(button, panel) {
  const fly = { button, panel }, both = [button, panel];
  let tapped = false;
  const later = () => { clearTimeout(timer); timer = setTimeout(() => { if (open === fly && !tapped && !panel.contains(document.activeElement)) closeFlyout(); }, LINGER); };
  both.forEach((el) => {
    el.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') { tapped = false; show(fly); } });
    el.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse' && open === fly) later(); });
    el.addEventListener('focusin', () => { if (document.activeElement.matches(':focus-visible')) show(fly); });
    el.addEventListener('focusout', (e) => { if (open === fly && !both.some((part) => part.contains(e.relatedTarget)) && !both.some((part) => part.matches(':hover'))) closeFlyout(); });
  });
  button.addEventListener('pointerup', (e) => { if (e.pointerType !== 'mouse') { tapped = true; show(fly); } });
  panel.addEventListener('pointerdown', () => clearTimeout(timer));
}
document.addEventListener('pointerdown', (e) => { if (open && ![open.button, open.panel].some((el) => el.contains(e.target))) closeFlyout(); });
window.addEventListener('resize', closeFlyout);
