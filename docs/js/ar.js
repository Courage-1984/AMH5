// "On your desk": the chosen build at true size, through the camera of an iPhone or iPad. All of it happens on a small page of its own,
// docs/ar/index.html, which loads no 3D. An iPhone goes straight there; a computer shows a QR code that leads to it.
import { rig } from './data.js';
import { buildKey } from './diagrams.js';
import { isIphone } from './iphone.js';

const $ = (id) => document.getElementById(id);
export function openAr() {
  const key = buildKey();
  if (isIphone()) { window.location.href = `ar/?build=${key}`; return; }
  $('ar-title').textContent = `On your desk: ${rig.builds[key].title}`;
  $('ar-code').src = `ar/${key}.svg`;
  $('ar').showModal();
}
