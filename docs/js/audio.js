// The two ways to record sound: one 4-input box, or a small stereo box with a mixer board. Millimetres.
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, box, cylinder, group, label, leg, mat, metal, perfboard, pin, resistor, rounded } from './parts.js';
import { adapterSocket } from './bench.js';
import { addAnchor, registerComp } from './registry.js';

// The two conductors of a lead leave a plug one above the other, this far from its axis.
export const PAIR = 1.2;
const facing = (mesh) => { mesh.rotation.x = Math.PI / 2; return mesh; };   // a cylinder along Z
const panelText = (parent, text, w, h, x, y, z, colour) => { label(parent, text, w, h, x, y, z, colour).rotation.x = 0; };

// --- One box: Behringer UMC404HD. Its sockets face +Z. ---
const [umcW, umcD, umcH] = rig.parts.umc404hd.size_mm;
export const umc = group(world);
const front = umcD / 2, midY = 25, black = mat(0x23242f, 0.45, 0.4);
export const umcBody = rounded(umc, umcW, umcH - 4, umcD, 3, black, 0, umcH / 2 + 2, 0);
[-1, 1].forEach((sx) => [-1, 1].forEach((sz) => cylinder(umc, 7, 4, mat(0x11111b, 0.9), sx * (umcW / 2 - 18), 2, sz * (umcD / 2 - 18))));
panelText(umc, 'UMC404HD', 40, 6, 95, 38, front + 0.2, '#e6e9ef');
const plugs = group(umc);
rig.audio_setups.one_box.inputs.forEach(({ socket }, i) => {
  const x = -120 + 40 * i;
  facing(cylinder(umc, 12.5, 3, mat(0x11111b, 0.5), x, midY, front + 0.6, 32));
  facing(cylinder(umc, 5, 8, metal(0x9399b2), x + 19.5, 33, front + 3, 20));                    // gain knob
  box(umc, 5, 3, 2, mat(socket.includes('INST') ? 0xfab387 : 0x585b70, 0.5), x + 19.5, 17, front + 0.6);   // INST / LINE switch
  panelText(umc, `${i + 1} ${socket.split(', ')[1]}`, 13, 3, x + 19.5, 11.5, front + 0.2, socket.includes('INST') ? '#fab387' : '#cdd6f4');
  facing(cylinder(plugs, 6.5, 36, mat(0x3a3b4d, 0.5), x, midY, front + 20, 20));                // 6.35 mm plug
  facing(cylinder(plugs, 3.2, 8, mat(0x11111b, 0.8), x, midY, front + 41, 16));                 // strain relief
  pin(`umc.in${i + 1}_tip`, plugs, x, midY + PAIR, front + 45);
  pin(`umc.in${i + 1}_sleeve`, plugs, x, midY - PAIR, front + 45);
});
facing(cylinder(umc, 9, 9, metal(0xbac2de), 60, 24, front + 4, 28));                            // main volume
const powerLight = facing(cylinder(umc, 1.6, 1, mat(0x89b4fa, 0.4, 0, { emissive: 0x89b4fa, emissiveIntensity: 1.2 }), 85, 24, front + 0.4, 12));
powerLight.name = 'power light';
registerComp(plugs, 'jack_plugs');
registerComp(rounded(umc, 12, 10, 16, 1.5, mat(0x313244, 0.6), 0, 20, -front - 8), 'usb_audio');
pin('umc.USB', umc, 0, 20, -front - 18);
registerComp(umc, 'umc404hd');
addAnchor('umc404hd', umcBody, 60, 20, 20);

// --- Small box: Behringer UCA222. Its input sockets face +Z. ---
const [ucaD, ucaW, ucaH] = rig.parts.uca222.size_mm;
export const uca = group(world);
export const ucaBody = rounded(uca, ucaW, ucaH, ucaD, 3, mat(0xa3304a, 0.5, 0.1), 0, ucaH / 2, 0);
label(uca, 'UCA222', 34, 7, 0, ucaH + 0.1, 4);
const rca = group(uca);
[['left', -12, 0xe6e9ef], ['right', 12, 0xd32f2f]].forEach(([name, x, colour]) => {
  facing(cylinder(uca, 4.2, 6, metal(0xc0c5ce), x, 11, ucaD / 2 + 2, 20));
  facing(cylinder(rca, 5, 16, mat(colour, 0.5), x, 11, ucaD / 2 + 11, 20));
  pin(`uca.${name}`, rca, x, 11 + PAIR, ucaD / 2 + 20);
  pin(`uca.${name}_gnd`, rca, x, 11 - PAIR, ucaD / 2 + 20);
});
registerComp(rca, 'rca_plugs');
registerComp(uca, 'uca222');
registerComp(facing(cylinder(uca, 3.4, 8, mat(0x313244, 0.6), 0, 11, -ucaD / 2 - 3, 16)), 'usb_audio');
pin('uca.USB', uca, 0, 11, -ucaD / 2 - 8);
addAnchor('uca222', ucaBody, 0, ucaH / 2, 0);

// The 3.5 mm plug that carries the phone's sound out of the Lightning adapter.
export function plug35(parent, name, part, ends) {
  facing(cylinder(parent, 4, 18, mat(0x181825, 0.6), 0, 0, 9, 20));
  facing(cylinder(parent, 2, 6, mat(0x11111b, 0.8), 0, 0, 21, 12));
  facing(cylinder(parent, 1.75, 6, metal(0xcdd6f4), 0, 0, -3, 16));
  ends.forEach(([end, x, y]) => pin(`${name}.${end}`, parent, x, y, 24));
  registerComp(parent, part);
}
export const phonePlug = group(adapterSocket, 0, 3.5, 13);
plug35(phonePlug, 'phone_plug', 'phone_lead', [['tip', 1.5, PAIR], ['ring', -1.5, PAIR], ['sleeve', 0, -PAIR]]);
addAnchor('phone_lead', phonePlug, 0, 3, 8);

// R8 and R9 mix the phone's left and right into one channel, in a small box of their own.
// The phone's lead plugs in on the -Z side; the mixed sound leaves over the low wall on the +X side.
export const mixer = group(world);
perfboard(mixer);
const onMixer = group(mixer, 0, BOARD_TOP, 0);
[['r8', -5.08], ['r9', 5.08]].forEach(([name, z]) => {
  registerComp(resistor(onMixer, -5.08, 5.08, z, 2), name);
  label(onMixer, `${name.toUpperCase()} 1k`, 8, 2.2, 0, 0.1, z - 3.2);
  leg(`${name}.1`, mixer, -5.08, z); leg(`${name}.2`, mixer, 5.08, z);
});
const mixerJack = group(onMixer, 0, 0, -14);
box(mixerJack, 11, 9, 10, mat(0x181825, 0.6), 0, 4.5, 0);
facing(cylinder(mixerJack, 3.6, 1.4, metal(0xc0c5ce), 0, 4.5, -5.5, 20));
registerComp(mixerJack, 'mixer_jack');
leg('mixer_in.tip', mixer, -7.62, -12.7); leg('mixer_in.ring', mixer, -10.16, -10.16); leg('mixer_in.sleeve', mixer, 7.62, -12.7);
leg('mixer.gnd', mixer, 10.16, 10.16);
const mixerBox = group(mixer), plastic = mat(0x7086b8, 0.75);
box(mixerBox, 40, 0.8, 38, plastic, 0, 0.4, 0);
box(mixerBox, 2, 15, 38, plastic, -19, 8.3, 0); box(mixerBox, 36, 15, 2, plastic, 0, 8.3, 18);
box(mixerBox, 2, 3, 38, plastic, 19, 2.3, 0);
[-1, 1].forEach((side) => box(mixerBox, 12, 15, 2, plastic, side * 12, 8.3, -18));
box(mixerBox, 40, 1.2, 38, mat(0xcdd6f4, 0.2, 0, { transparent: true, opacity: 0.18, depthWrite: false }), 0, 16.4, 0);   // clear lid
registerComp(mixerBox, 'mixer_box');
registerComp(mixer, 'mixer_board');
addAnchor('mixer_board', onMixer, 0, 3, 5);
addAnchor('mixer_box', mixerBox, -14, 17, 14);

const mixerPlug = group(mixer, 0, BOARD_TOP + 4.5, -20.4);
mixerPlug.rotation.y = Math.PI;
plug35(mixerPlug, 'mixer_plug', 'phone_lead', [['tip', -1.5, PAIR], ['ring', 1.5, PAIR], ['sleeve', 0, -PAIR]]);
