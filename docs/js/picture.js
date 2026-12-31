// Saves what is on the screen, with its labels, as a PNG file.
import { drawScene } from './skins.js';
import { renderer } from './stage.js';
import { state } from './state.js';

export function drawPicture() {
  drawScene();   // the picture is only readable straight after drawing
  const source = renderer.domElement, scale = source.width / source.clientWidth;
  const canvas = document.createElement('canvas');
  canvas.width = source.width; canvas.height = source.height;
  const g = canvas.getContext('2d');
  g.drawImage(source, 0, 0);
  g.scale(scale, scale);
  g.textBaseline = 'middle'; g.lineWidth = 1; g.strokeStyle = '#a6adc8';
  document.querySelectorAll('#label-lines line').forEach((line) => {
    if (line.style.display === 'none' || !line.hasAttribute('x1')) return;
    g.beginPath(); g.moveTo(line.getAttribute('x1'), line.getAttribute('y1')); g.lineTo(line.getAttribute('x2'), line.getAttribute('y2')); g.stroke();
  });
  document.querySelectorAll('#label-layer .label:not([hidden])').forEach((el) => {
    const r = el.getBoundingClientRect(), style = window.getComputedStyle(el);
    g.fillStyle = style.backgroundColor; g.fillRect(r.x, r.y, r.width, r.height);
    g.fillStyle = style.borderLeftColor; g.fillRect(r.x, r.y, 3, r.height);
    g.fillStyle = style.color; g.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    g.fillText(el.textContent, r.x + 11, r.y + r.height / 2 + 1);
  });
  return canvas;
}
export function savePicture() {
  return new Promise((done) => drawPicture().toBlob((blob) => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `amh5-${state.rig}-${state.selected?.replace(/\W+/g, '-') ?? state.view ?? 'view'}.png`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    done(link.download);
  }, 'image/png'));
}
