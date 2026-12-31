// "On your desk": the chosen build at true size, through the camera of an iPhone or iPad. Apple's own viewer does all of it; the page only
// hands it a file, made by scripts/export_ar.py. A computer shows a QR code that opens the same window on the phone.
import { rig } from './data.js';
import { buildKey } from './diagrams.js';

const $ = (id) => document.getElementById(id);
// Safari says by itself whether it can do this.
const canShow = () => Boolean(document.createElement('a').relList?.supports?.('ar'));
let sizes = null;   // docs/ar/index.json, read when the window first opens
export async function openAr() {
  const key = buildKey(), here = canShow(), [long, wide] = rig.cradle.button_pod_mm;
  $('ar-title').textContent = `On your desk: ${rig.builds[key].title}`;
  $('ar-open').hidden = !here; $('ar-code').hidden = here;
  if (here) {
    $('ar-open').href = `ar/${key}.usdz#allowsContentScaling=0`;   // at true size only: that is the point of it
    $('ar-picture').src = `ar/${key}.jpg`;
  } else $('ar-code').src = `ar/${key}.svg`;
  $('ar-text').textContent = here ? 'Tap the picture, then point the camera at a free table.' : 'Scan this with the camera of an iPhone or iPad. Other phones cannot show it.';
  $('ar-check').textContent = `Trial: not tested on an iPhone yet. Lay a ruler beside the button pod. It must be ${wide} × ${long} mm.`;
  $('ar').showModal();
  try {
    sizes ??= await (await fetch('ar/index.json')).json();
    const [x, , z] = sizes[key].size_mm;
    $('ar-room').textContent = `It needs a table of about ${Math.ceil(x / 100) * 10} × ${Math.ceil(z / 100) * 10} cm.`;
  } catch { $('ar-room').textContent = ''; }
}
