// Simulated events, sampled at the sensors' true rates. Not capture data.
// Pure: the same event gives the same samples whatever the frame rate.
const TAU = Math.PI * 2;

export const DURATION = { click: 0.2, typing: 0.4, sync: 0.15, music: 0.95, take: 2.2 };
// A whole take in miniature: Start tap, haptics, End tap, each with its start time.
const TAKE = [['sync', 0.2], ['music', 0.7], ['sync', 2.0]];
// Which signals each event makes, as path letters: A motion, B and C piezo, P the phone's sound, S the SYNC button.
// 'Sync' stands for what you do at both ends of a take: tap the phone and press SYNC, together.
const MAKES = { click: 'ABC', typing: 'ABC', sync: 'ABCS', music: 'ABCP' };
// Most events are over too fast for the eye, so their wires stay lit at least this long.
const LIT = 0.9;
export const litFor = (type) => (type === 'take' ? TAKE.at(-1)[1] + LIT : Math.max(DURATION[type], LIT));
// The signals on the wires *t* seconds into an event. In a take, each part lights its own.
export function signalsAt(type, t) {
  const [part, start] = type === 'take' ? TAKE.findLast(([, from]) => t >= from) ?? [null, 0] : [type, 0];
  return part && t >= start && t - start <= litFor(part) ? MAKES[part] : '';
}
// The simple event going on *t* seconds into *type*, and how far into it that is.
export function phaseAt(type, t) {
  if (type !== 'take') return { type, t };
  const [part, start] = TAKE.findLast(([, from]) => t >= from) ?? [null, 0];
  return part && t - start <= DURATION[part] ? { type: part, t: t - start } : { type: null, t: 0 };
}

// A repeatable noise value in ±0.5 for sample *n* of *channel*.
function noise(n, channel) {
  const s = Math.sin(n * 12.9898 + channel * 78.233) * 43758.5453;
  return s - Math.floor(s) - 0.5;
}
const decay = (t, rate) => (t < 0 ? 0 : Math.exp(-t * rate));

// [x, y, z] in g and the piezo in arbitrary units, *t* seconds after the event began.
export function eventAt(whole, elapsed, sim) {
  const { type, t } = phaseAt(whole, elapsed);
  const click = TAU * sim.click_hz;
  if (!type || t < 0 || t > DURATION[type]) return [0, 0, 0, 0];
  if (type === 'click') {
    const e = decay(t, 24);
    return [2 * e * Math.sin(click * t), 0, 0.2 * e * Math.sin(click * t), 1.9 * e * Math.sin(click * t)];
  }
  if (type === 'sync') {
    const e = decay(t, 42);
    return [0.5 * e * Math.sin(TAU * 310 * t), 0.35 * e * Math.sin(TAU * 260 * t), 2.4 * e * Math.sin(TAU * 420 * t), 2.6 * e * Math.sin(TAU * 1400 * t)];
  }
  if (type === 'typing') {
    const hit = t - sim.finger_contact_s, tap = hit - sim.typing_click_delay_s;
    const strike = decay(hit, 60), e = decay(tap, 30);
    return [1.8 * e * Math.sin(click * tap), 0, -2.4 * strike * Math.sin(TAU * 90 * hit),
      2.2 * strike * Math.sin(TAU * 700 * hit) + 1.1 * e * Math.sin(click * tap)];
  }
  const e = Math.min(1, t / 0.08, (DURATION.music - t) / 0.15) * (0.7 + 0.3 * Math.sin(TAU * 3 * t));
  return [1.5 * e * Math.sin(click * t), 0, 0.3 * e * Math.cos(click * t), 1.4 * e * Math.sin(click * t)];
}

// What a line input hears of the phone, in volts: a few plucked notes, nothing like the steady hum of the motion.
const NOTES = [523, 659, 784, 1047, 784, 988, 659, 523], NOTE = 0.12;
export function phoneSoundAt(whole, elapsed) {
  const { type, t } = phaseAt(whole, elapsed);
  if (type !== 'music' || t < 0 || t > DURATION.music) return 0;
  const n = Math.min(NOTES.length - 1, Math.floor(t / NOTE)), s = t - n * NOTE, f = TAU * NOTES[n];
  return 0.4 * Math.min(1, s / 0.006) * decay(s, 22) * (0.7 * Math.sin(f * s) + 0.3 * Math.sin(2 * f * s));
}

// Whether the SYNC button's pulse is high. It starts a moment after the tap, as a finger does.
export function syncPulseAt(whole, elapsed, pulseMs) {
  const { type, t } = phaseAt(whole, elapsed);
  return type === 'sync' && t >= 0.02 && t < 0.02 + pulseMs / 1000;
}

// Fingertip height above the glass during a typing event, in mm.
export function fingerHeight(t, sim, rest = 30) {
  const c = sim.finger_contact_s;
  if (t < 0 || t > c + 0.28) return rest;
  if (t < c) return rest * (1 - (t / c) ** 2);
  return t < c + 0.08 ? 0 : rest * ((t - c - 0.08) / 0.2);
}

export class Recorder {
  constructor(sim, memsRate, piezoRate) {
    Object.assign(this, { sim, memsRate, piezoRate, time: 0, event: null, held: 0, cleared: 0, window: sim.scope_window_s });
    const longest = Math.max(sim.scope_window_s, sim.take_window_s);
    this.mems = [0, 1, 2].map(() => new Float32Array(Math.round(longest * memsRate)));
    this.piezo = new Float32Array(Math.round(longest * piezoRate));
    this.phone = new Float32Array(this.piezo.length);   // the phone's sound, at the piezo's rate
    this.memsCount = 0; this.piezoCount = 0;   // samples taken so far; the buffers are rings
  }
  // *window* is how many seconds the traces show.
  start(type) {
    this.event = { type, start: this.time }; this.held = 0;
    this.window = type === 'take' ? this.sim.take_window_s : this.sim.scope_window_s;
  }
  clear() { [...this.mems, this.piezo, this.phone].forEach((ring) => ring.fill(0)); this.event = null; this.held = 0; this.cleared++; }
  get age() { return this.event ? this.time - this.event.start : Infinity; }
  // *input* is what reaches the phone's input: its sound or not, and the height of a sync pulse mixed into it, in volts.
  step(dt, onDesk = false, input = { sound: true, pulse: 0, pulseMs: 0 }) {
    this.time += dt;
    const heard = input.sound || input.pulse > 0;
    if (!heard) this.phone.fill(0);   // what was heard before it was taken away is not kept
    const { sim, event } = this;
    const at = (t) => (event ? eventAt(event.type, t - event.start, sim) : [0, 0, 0, 0]);
    const active = (t) => onDesk && event && t >= event.start && t - event.start < DURATION[event.type];
    for (const end = Math.floor(this.time * this.memsRate + 1e-6); this.memsCount < end; this.memsCount++) {
      const n = this.memsCount, t = n / this.memsRate, i = n % this.mems[0].length, s = at(t), rattle = active(t);
      this.mems[0][i] = s[0] * (rattle ? 0.55 : 1) + 0.015 * noise(n, 0);
      this.mems[1][i] = s[1] + 0.015 * noise(n, 1);
      this.mems[2][i] = s[2] + (rattle ? 1.4 : 0.015) * noise(n, 2);
      if (event) this.held = Math.max(this.held, this.magnitude(i));
    }
    for (const end = Math.floor(this.time * this.piezoRate + 1e-6); this.piezoCount < end; this.piezoCount++) {
      const n = this.piezoCount, t = n / this.piezoRate;
      this.piezo[n % this.piezo.length] = at(t)[3] + (active(t) ? 1.8 : 0.02) * noise(n, 3);
      this.phone[n % this.phone.length] = !heard ? 0 : 0.004 * noise(n, 4)
        + (event && input.sound ? phoneSoundAt(event.type, t - event.start) : 0)
        + (event && syncPulseAt(event.type, t - event.start, input.pulseMs) ? input.pulse : 0);
    }
    if (event && this.age > DURATION[event.type]) this.event = null;
  }
  magnitude(i) { return Math.hypot(this.mems[0][i], this.mems[1][i], this.mems[2][i]); }
  // Largest reading of the latest event, held until the next one starts.
  peak() { return this.held; }
  // Largest reading of the last 20 ms.
  live() {
    const size = this.mems[0].length;
    let best = 0;
    for (let n = Math.max(0, this.memsCount - Math.round(0.02 * this.memsRate)); n < this.memsCount; n++) best = Math.max(best, this.magnitude(n % size));
    return best;
  }
}
