/**
 * Deterministic procedural audio: sound effects and a placeholder music bed, synthesised in code.
 * No samples, no network, no licences required; identical bytes on every machine for the same inputs.
 */
import {seededRandom} from '../motion/particles';

export const SAMPLE_RATE = 48000;
import {SFX_IDS, type SfxId} from './sfx-ids';
export {SFX_IDS, type SfxId};

const buffer = (seconds: number) => new Float32Array(Math.round(seconds * SAMPLE_RATE));
const white = (n: number, seed: number) => { const r = seededRandom(seed); return Float32Array.from({length: n}, () => r() * 2 - 1); };
const brown = (n: number, seed: number) => { const w = white(n, seed), out = new Float32Array(n); let last = 0; for (let i = 0; i < n; i++) { last = (last + .02 * w[i]) / 1.02; out[i] = last * 3.5; } return out; };
const pink = (n: number, seed: number) => {
  const w = white(n, seed), out = new Float32Array(n); let b0 = 0, b1 = 0, b2 = 0;
  for (let i = 0; i < n; i++) { b0 = .99765 * b0 + w[i] * .099046; b1 = .963 * b1 + w[i] * .2965164; b2 = .57 * b2 + w[i] * 1.0526913; out[i] = (b0 + b1 + b2 + w[i] * .1848) * .25; }
  return out;
};
/** One-pole low-pass (cutoff may vary per sample). */
const lowpass = (x: Float32Array, cutoff: number | ((t: number) => number)) => {
  const out = new Float32Array(x.length); let y = 0;
  for (let i = 0; i < x.length; i++) { const fc = typeof cutoff === 'number' ? cutoff : cutoff(i / SAMPLE_RATE); const a = 1 - Math.exp(-2 * Math.PI * fc / SAMPLE_RATE); y += a * (x[i] - y); out[i] = y; }
  return out;
};
const highpass = (x: Float32Array, cutoff: number) => { const lp = lowpass(x, cutoff); return x.map((v, i) => v - lp[i]); };
const envelope = (x: Float32Array, fn: (t: number, d: number) => number) => { const d = x.length / SAMPLE_RATE; return x.map((v, i) => v * fn(i / SAMPLE_RATE, d)); };
const fade = (attack: number, release: number) => (t: number, d: number) => Math.min(1, t / Math.max(attack, 1e-4)) * Math.min(1, (d - t) / Math.max(release, 1e-4));
const normalize = (x: Float32Array, peak = .89) => { let m = 0; for (const v of x) m = Math.max(m, Math.abs(v)); return m ? x.map(v => v * peak / m) : x; };


/** Two-pole resonator (band-pass) with a per-sample centre frequency: the building block of vowel formants. */
const resonate = (x: Float32Array, freq: (i: number) => number, bandwidth: number) => {
  const out = new Float32Array(x.length), r = Math.exp(-Math.PI * bandwidth / SAMPLE_RATE); let y1 = 0, y2 = 0;
  for (let i = 0; i < x.length; i++) { const w = 2 * Math.PI * freq(i) / SAMPLE_RATE, y = (1 - r) * x[i] + 2 * r * Math.cos(w) * y1 - r * r * y2; out[i] = y; y2 = y1; y1 = y; }
  return out;
};
const VOWELS = {a: [730, 1090, 2440], o: [570, 840, 2410], u: [300, 870, 2240], e: [530, 1840, 2480], i: [270, 2290, 3010], m: [250, 1000, 2200], r: [490, 1350, 1690]} as const;
type Vowel = keyof typeof VOWELS;
type Syllable = {v: Vowel; dur: number; f0: [number, number]; amp?: number; gap?: number; trem?: number};
/** Formant-synthesised gibberish: a buzzy glottal source through three vowel resonators, syllable by syllable. */
const mumble = (syls: Syllable[], voice: {f0: number; formant: number}, seed: number) => {
  const total = syls.reduce((t, s) => t + s.dur + (s.gap ?? .03), 0) + .15, out = buffer(total), jit = seededRandom(seed);
  const f0 = new Float32Array(out.length), amp = new Float32Array(out.length), fm = [new Float32Array(out.length), new Float32Array(out.length), new Float32Array(out.length)];
  let i = 0, prev: readonly number[] = VOWELS[syls[0].v];
  for (const s of syls) {
    const n = Math.round(s.dur * SAMPLE_RATE), g = Math.round((s.gap ?? .03) * SAMPLE_RATE), target = VOWELS[s.v], drift = 1 + (jit() - .5) * .04;
    for (let k = 0; k < n + g && i < out.length; k++, i++) {
      const t = Math.min(1, k / n), glide = Math.min(1, k / (n * .3));
      f0[i] = voice.f0 * drift * (s.f0[0] + (s.f0[1] - s.f0[0]) * t);
      for (let j = 0; j < 3; j++) fm[j][i] = (prev[j] + (target[j] - prev[j]) * glide) * voice.formant;
      const env = k < n ? Math.min(1, k / (SAMPLE_RATE * .025)) * Math.min(1, (n - k) / (SAMPLE_RATE * .04)) : 0;
      amp[i] = env * (s.amp ?? 1) * (s.trem ? .6 + .4 * Math.sin(2 * Math.PI * s.trem * k / SAMPLE_RATE) : 1);
    }
    prev = target;
  }
  const src = new Float32Array(out.length); let ph = 0;
  for (let k = 0; k < out.length; k++) { ph += (f0[k] || voice.f0) * (1 + .012 * Math.sin(2 * Math.PI * 5.5 * k / SAMPLE_RATE)) / SAMPLE_RATE; ph -= Math.floor(ph); src[k] = (1 - 2 * ph) * amp[k]; }
  const breath = highpass(white(out.length, seed + 7), 2500);
  for (let k = 0; k < out.length; k++) src[k] += breath[k] * amp[k] * .04;
  const f = [resonate(src, k => fm[0][k], 90), resonate(src, k => fm[1][k], 110), resonate(src, k => fm[2][k], 160)];
  for (let k = 0; k < out.length; k++) out[k] = f[0][k] + f[1][k] * .55 + f[2][k] * .2;
  return normalize(highpass(out, 90), .7);
};
const VOICES = {arka: {f0: 205, formant: 1.12}, rook: {f0: 128, formant: .9}, pip: {f0: 265, formant: 1.22}, nova: {f0: 238, formant: 1.18}} as const;
const talk = (n: number, seed: number, base: number, spread: number, vowels: Vowel[] = ['a', 'e', 'o', 'u', 'i']): Syllable[] => {
  const r = seededRandom(seed);
  return Array.from({length: n}, (_, i) => { const p = base + (r() - .5) * spread, last = i === n - 1;
    return {v: vowels[Math.floor(r() * vowels.length)], dur: last ? .3 : .1 + r() * .09, f0: [p, last ? p * .8 : p * (1 + (r() - .5) * .2)] as [number, number], gap: r() < .25 ? .09 : .025}; });
};
const MUMBLES: Record<string, (seed: number) => Syllable[]> = {
  hmm: () => [{v: 'm', dur: .14, f0: [1, 1]}, {v: 'm', dur: .4, f0: [1, 1.55], gap: .02}],
  huh: () => [{v: 'a', dur: .3, f0: [1.25, 1.7], amp: 1}],
  ah: () => [{v: 'a', dur: .55, f0: [1.15, .85]}],
  heh: () => [{v: 'e', dur: .09, f0: [1.2, 1.15], gap: .08}, {v: 'e', dur: .09, f0: [1.15, 1.1], gap: .08}, {v: 'e', dur: .16, f0: [1.1, .95]}],
  grr: () => [{v: 'r', dur: .55, f0: [.85, .8], trem: 28}],
  babble: seed => talk(9, seed, 1.15, .5, ['a', 'e', 'o', 'r']).map(s => ({...s, trem: 18})),
  nooo: () => [{v: 'u', dur: .12, f0: [1.5, 1.5], gap: .0}, {v: 'o', dur: 2.0, f0: [1.45, .65]}],
  talk: seed => talk(8, seed, 1.05, .35),
  laugh: seed => { const r = seededRandom(seed); return Array.from({length: 7}, (_, i) => ({v: (i % 3 === 2 ? 'e' : 'a') as Vowel, dur: .085 + r() * .03, f0: [1.45 - i * .06, 1.3 - i * .06] as [number, number], gap: .055 + r() * .03})); },
  scream: () => [{v: 'a', dur: 1.3, f0: [1.6, 1.95], trem: 7}],
  woo: () => [{v: 'u', dur: .2, f0: [1, 1.2], gap: .02}, {v: 'o', dur: .45, f0: [1.3, 1.7]}],
};

/** Short, readable recipes. Every sound is a pure function of its id. */
export const synthSfx = (id: SfxId): Float32Array => {
  switch (id) {
    case 'rumble': { // low tremor building and fading: tension
      const n = buffer(2.4).length, x = lowpass(lowpass(brown(n, 11), 160), 120);
      return normalize(envelope(x, (t, d) => fade(.6, 1)(t, d) * (.6 + .4 * Math.sin(2 * Math.PI * 8 * t))), .8);
    }
    case 'whoosh': { // band-limited noise with a rising then falling filter sweep
      const n = buffer(.85).length, x = lowpass(highpass(pink(n, 12), 250), t => 400 + 3200 * Math.sin(Math.PI * Math.min(1, t / .85)));
      return normalize(envelope(x, (t, d) => Math.sin(Math.PI * Math.min(1, t / d)) ** 1.5), .7);
    }
    case 'boom': { // sub thump + noise burst with exponential decay
      const b = buffer(2.2), noise = lowpass(lowpass(lowpass(brown(b.length, 13), 180), 180), 180);
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, f = 38 + 50 * Math.exp(-t * 9); b[i] = (Math.sin(2 * Math.PI * f * t) * .9 + noise[i] * 1.4) * Math.exp(-t * 2.2) * Math.min(1, t / .006); }
      return normalize(b, .95);
    }
    case 'pop': { // bright chirp for labels appearing
      const b = buffer(.12); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; b[i] = Math.sin(2 * Math.PI * (650 * t + 3600 * t * t)) * Math.exp(-t * 32) * Math.min(1, t / .002); }
      return normalize(b, .6);
    }
    case 'bubble': { // rising blip for gas bubbles
      const b = buffer(.16); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; b[i] = Math.sin(2 * Math.PI * (380 * t + 4200 * t * t)) * Math.exp(-t * 20) * Math.min(1, t / .004); }
      return normalize(b, .5);
    }
    case 'sizzle': { // crackling hiss for flowing lava
      const n = buffer(3).length, crackle = seededRandom(14), x = highpass(white(n, 15), 2400);
      return normalize(envelope(x, (t, d) => fade(.3, 1)(t, d) * (.35 + .65 * (crackle() > .997 ? 1 : .35))), .35);
    }
    case 'tick': { // dry clock tick for countdowns
      const b = buffer(.06), x = highpass(white(b.length, 21), 1800); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; b[i] = (x[i] * .7 + Math.sin(2 * Math.PI * 2100 * t) * .5) * Math.exp(-t * 90); }
      return normalize(b, .55);
    }
    case 'heartbeat': { // lub-dub: two soft low thumps
      const b = buffer(.75); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, beat = (t0: number, a: number) => t < t0 ? 0 : a * Math.sin(2 * Math.PI * (52 + 30 * Math.exp(-(t - t0) * 30)) * (t - t0)) * Math.exp(-(t - t0) * 16); b[i] = beat(0, 1) + beat(.26, .75); }
      return normalize(lowpass(b, 400), .8);
    }
    case 'chime': { // the Gahanarka brand chime: three soft bell notes rising (A5, C#6, E6) with a long shimmer
      const b = buffer(1.9), notes = [[0, 880], [.11, 1108.73], [.22, 1318.51]];
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; let v = 0;
        for (const [t0, f] of notes) { if (t < t0) continue; const u = t - t0, env = Math.exp(-u * 2.6) * Math.min(1, u / .004);
          v += env * (Math.sin(2 * Math.PI * f * u) + .32 * Math.sin(2 * Math.PI * f * 2.76 * u) * Math.exp(-u * 6) + .18 * Math.sin(2 * Math.PI * f * 5.4 * u) * Math.exp(-u * 12)); }
        b[i] = v; }
      return normalize(lowpass(b, 7000), .55);
    }
    case 'crack': { // rock splitting: a sharp broadband snap with a few crackles and a low groan
      const b = buffer(1.2), x = highpass(white(b.length, 31), 900), g = lowpass(brown(b.length, 32), 140), r = seededRandom(33), hits = [0, .05, .11, .2, .32].map(t => t + r() * .02);
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; let v = 0; for (const h of hits) if (t >= h) v += x[i] * Math.exp(-(t - h) * 70) * (h ? .55 : 1); b[i] = v + g[i] * 2.2 * Math.exp(-t * 2.5) * Math.min(1, t / .02); }
      return normalize(b, .85);
    }
    case 'splash': { // big water: a noisy crash that settles into a hiss
      const n = buffer(2).length, x = lowpass(highpass(pink(n, 41), 180), t => 5000 * Math.exp(-t * 1.6) + 600);
      return normalize(envelope(x, (t, d) => Math.min(1, t / .015) * Math.exp(-t * 1.8) * Math.min(1, (d - t) / .3)), .8);
    }
    case 'tear': { // paper tearing: rough fibrous noise
      const n = buffer(.55).length, x = highpass(white(n, 51), 1500), r = seededRandom(52);
      return normalize(envelope(x, (t, d) => Math.sin(Math.PI * t / d) * (.4 + .6 * r())), .5);
    }
    case 'wind': { // a gust: slowly swept band of noise
      const n = buffer(2.6).length, x = lowpass(highpass(pink(n, 61), 200), t => 500 + 900 * Math.sin(Math.PI * t / 2.6));
      return normalize(envelope(x, fade(.8, 1.2)), .45);
    }
    case 'ding': { // a small bright bell: one ring
      const b = buffer(1.2); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, e = Math.exp(-t * 3.5) * Math.min(1, t / .003); b[i] = e * (Math.sin(2 * Math.PI * 1568 * t) + .4 * Math.sin(2 * Math.PI * 1568 * 2.76 * t) * Math.exp(-t * 8)); }
      return normalize(b, .5);
    }
    case 'rewind': { // tape rewinding: a fast falling-then-rising warble with hiss
      const b = buffer(1.1), x = highpass(white(b.length, 71), 3000);
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, f = 900 + 1400 * Math.sin(2 * Math.PI * 3 * t) ** 2; b[i] = (Math.sin(2 * Math.PI * f * t) * .5 + x[i] * .3) * Math.min(1, t / .05) * Math.min(1, (1.1 - t) / .08); }
      return normalize(b, .45);
    }
    case 'slam': { // a heavy title slam: short low thud with a bright click on top
      const b = buffer(.7); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, f = 60 + 90 * Math.exp(-t * 25); b[i] = Math.sin(2 * Math.PI * f * t) * Math.exp(-t * 7) * Math.min(1, t / .002) + (t < .01 ? (Math.sin(2 * Math.PI * 3000 * t) * (1 - t / .01)) * .4 : 0); }
      return normalize(b, .9);
    }
    case 'boing': { // cartoon spring: a wobbling pitch that decays
      const b = buffer(.9); let ph = 0; for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, f = 220 + 160 * Math.sin(2 * Math.PI * 9 * t) * Math.exp(-t * 3) + 60 * Math.exp(-t * 6); ph += 2 * Math.PI * f / SAMPLE_RATE; b[i] = (Math.sin(ph) + .3 * Math.sin(2 * ph)) * Math.exp(-t * 3.2) * Math.min(1, t / .004); }
      return normalize(b, .6);
    }
    case 'slide-up': case 'slide-down': { // slide whistle: a breathy sine gliding up (or down) an octave and a half
      const up = id === 'slide-up', b = buffer(.75), air = highpass(white(b.length, 83), 4000); let ph = 0;
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, k = t / .75, f = up ? 500 * 2 ** (1.5 * k) : 1400 * 2 ** (-1.5 * k); ph += 2 * Math.PI * f / SAMPLE_RATE; b[i] = (Math.sin(ph) * (1 + .03 * Math.sin(2 * Math.PI * 6 * t)) + air[i] * .06) * Math.min(1, t / .04) * Math.min(1, (.75 - t) / .08); }
      return normalize(b, .45);
    }
    case 'scratch': { // record scratch: filtered noise pushed back and forth
      const b = buffer(.45), x = white(b.length, 89);
      const y = lowpass(x, t => 900 + 2600 * Math.abs(Math.sin(2 * Math.PI * 4.5 * t)));
      return normalize(envelope(highpass(y, 300), fade(.005, .06)), .55);
    }
    case 'bonk': { // a hollow knock on a helmet: two damped partials
      const b = buffer(.5); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; b[i] = (Math.sin(2 * Math.PI * 520 * t) + .6 * Math.sin(2 * Math.PI * 1310 * t) * Math.exp(-t * 30)) * Math.exp(-t * 14) * Math.min(1, t / .001); }
      return normalize(b, .7);
    }
    case 'zip': { // a quick zip past camera: fast rising filtered noise
      const b = buffer(.35), x = white(b.length, 97);
      return normalize(envelope(lowpass(highpass(x, 800), t => 1500 + 9000 * t / .35), fade(.01, .1)), .45);
    }
    case 'drone': { // black-hole hum: low detuned tones that slowly beat, with a dark noise bed
      const b = buffer(6), bed = lowpass(white(b.length, 121), 160);
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; b[i] = (Math.sin(2 * Math.PI * 41 * t) + Math.sin(2 * Math.PI * 41.7 * t) * .8 + Math.sin(2 * Math.PI * 82.3 * t) * .3) * .4 + bed[i] * 1.6; }
      return normalize(envelope(b, fade(1.2, 1.5)), .6);
    }
    case 'swirl': { // whooshing loop around the hole: noise swept up and down with a rising pitch
      const b = buffer(3), x = white(b.length, 123);
      const y = resonate(x, i => { const t = i / SAMPLE_RATE; return 500 + 1400 * Math.abs(Math.sin(Math.PI * t * 1.3)) + 600 * t; }, 300);
      return normalize(envelope(y, fade(.2, .6)), .55);
    }
    case 'chase': { // original comic chase: oom-pah bass plus a honky lead line, 168 bpm, about 6 s (our own melody)
      const bpm = 168, beat = 60 / bpm, b = buffer(6.4);
      const tone = (at: number, len: number, f: number, gain: number, bright: number) => { const i0 = Math.round(at * SAMPLE_RATE), n = Math.round(len * SAMPLE_RATE), t0 = new Float32Array(n); let ph = 0;
        for (let i = 0; i < n; i++) { const t = i / SAMPLE_RATE; ph += f * (1 + .006 * Math.sin(2 * Math.PI * 6 * t)) / SAMPLE_RATE; ph -= Math.floor(ph); t0[i] = ((ph < .5 ? 1 : -1) * .6 + (1 - 2 * ph) * .4) * Math.min(1, t / .006) * Math.min(1, (len - t) / .03); }
        const f2 = lowpass(t0, bright); for (let i = 0; i < n && i0 + i < b.length; i++) b[i0 + i] += f2[i] * gain; };
      const N = (semi: number) => 261.63 * 2 ** (semi / 12);
      // bass: root-fifth oom-pah over C, F, G, C (two bars each), staccato
      const roots = [0, 0, 5, 5, 7, 7, 0, 0];
      roots.forEach((r, bar) => { for (let q = 0; q < 4; q++) tone((bar * 4 + q) * beat, beat * .4, N(r - 24 + (q % 2 ? 7 : 0)), q % 2 ? .5 : .7, 900); });
      // lead: a scurrying run up, a honk, and a tumbling run down, repeated with variation
      const lead: Array<[number, number, number]> = [];
      const run = [0, 2, 4, 5, 7, 9, 11, 12], down = [12, 11, 9, 7, 5, 4, 2, 0];
      const phrase = (start: number, notes: number[], shift: number) => notes.forEach((n2, i) => lead.push([start + i * .5, .42, n2 + shift]));
      phrase(0, run, 0); lead.push([4, 1.5, 16]); lead.push([5.5, .5, 14]); phrase(6, down, 5); lead.push([10, .5, 7]); lead.push([10.5, .5, 9]); lead.push([11, 1, 7]);
      phrase(12, run, 7); lead.push([16, 1, 19]); lead.push([17, .5, 17]); phrase(18, down, 0); lead.push([22, .5, -1]); lead.push([22.5, .5, 0]); lead.push([23, 1, 12]);
      lead.forEach(([at, len, n2]) => tone(at * beat, len * beat, N(n2 + 12), .55, 3200));
      for (let q = 0; q < 32; q++) { const i0 = Math.round(q * beat * SAMPLE_RATE), hat = highpass(white(1500, 125 + q), 6000); for (let i = 0; i < 1500 && i0 + i < b.length; i++) b[i0 + i] += hat[i] * Math.exp(-i / 250) * (q % 2 ? .25 : .12); }
      return normalize(envelope(b, fade(.01, .3)), .75);
    }
    case 'thruster': { // suit thruster: a sharp valve pop, then a hissing gas jet with a slight sputter, 1.4 s
      const b = buffer(1.4), x = white(b.length, 131), r = seededRandom(133);
      const hiss = resonate(highpass(x, 1200), () => 3200, 2600); let g = 1;
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; if (i % 2400 === 0) g = .75 + r() * .25; b[i] = hiss[i] * g * Math.min(1, t / .015) * Math.min(1, (1.4 - t) / .35); }
      const pop = lowpass(white(1800, 135), 1500); for (let i = 0; i < 1800; i++) b[i] += pop[i] * Math.exp(-i / 300) * 1.5;
      return normalize(b, .55);
    }
    case 'click': { // a firm button press
      const b = buffer(.08), x = highpass(white(b.length, 137), 2000); for (let i = 0; i < b.length; i++) b[i] = x[i] * Math.exp(-i / 120) + Math.sin(2 * Math.PI * 1800 * i / SAMPLE_RATE) * Math.exp(-i / 200) * .4;
      return normalize(b, .45);
    }
    case 'shutter': { // phone camera: two short mechanical clicks
      const b = buffer(.22), x = highpass(white(b.length, 111), 1800);
      for (const at of [0, .07]) { const i0 = Math.round(at * SAMPLE_RATE); for (let i = 0; i < 900 && i0 + i < b.length; i++) b[i0 + i] += x[i0 + i] * Math.exp(-i / 140); }
      return normalize(b, .5);
    }
    case 'ping': { // incoming message: two soft rising sine notes
      const b = buffer(.45);
      for (const [at, f] of [[0, 880], [.09, 1320]] as const) { const i0 = Math.round(at * SAMPLE_RATE); for (let i = 0; i0 + i < b.length; i++) { const t = i / SAMPLE_RATE; b[i0 + i] += Math.sin(2 * Math.PI * f * t) * Math.exp(-t * 14) * Math.min(1, t / .003); } }
      return normalize(b, .45);
    }
    case 'send': { // message sent: a short airy swoosh up
      const b = buffer(.3), x = white(b.length, 113);
      return normalize(envelope(lowpass(highpass(x, 600), t => 800 + 5000 * t / .3), fade(.01, .12)), .35);
    }
    case 'thud': { // flagpole into dust: a dull low knock with grit
      const b = buffer(.5), grit = lowpass(white(b.length, 115), 900);
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE; b[i] = Math.sin(2 * Math.PI * (70 + 50 * Math.exp(-t * 30)) * t) * Math.exp(-t * 12) + grit[i] * Math.exp(-t * 18) * .5; }
      return normalize(b, .7);
    }
    case 'sting': { // dramatic "dun-dun-DUN": three low brass-like chords, the last one held
      const b = buffer(1.9), notes: Array<[number, number, number]> = [[0, .22, 1], [.26, .22, 1], [.52, 1.35, .79]];
      for (const [at, len, k] of notes) { const i0 = Math.round(at * SAMPLE_RATE), n = Math.round(len * SAMPLE_RATE);
        for (const f of [110 * k, 164.8 * k, 220 * k * 1.06]) { let ph = 0; for (let i = 0; i < n && i0 + i < b.length; i++) { const t = i / SAMPLE_RATE; ph += f / SAMPLE_RATE; ph -= Math.floor(ph);
          b[i0 + i] += (1 - 2 * ph) * Math.min(1, t / .01) * Math.exp(-t * (len > 1 ? 1.6 : 6)) * .33; } } }
      return normalize(lowpass(lowpass(b, 1400), 2200), .75);
    }
    case 'meme-boom': { // deep booming sting for awkward moments: pitch-dropping sub with a soft click and a long tail
      const b = buffer(1.6); let ph = 0;
      for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, f = 45 + 75 * Math.exp(-t * 9); ph += f / SAMPLE_RATE; b[i] = Math.tanh(2.2 * Math.sin(2 * Math.PI * ph)) * Math.exp(-t * 2.4) * Math.min(1, t / .002); }
      const click = lowpass(white(b.length, 101), 2500); for (let i = 0; i < 1200; i++) b[i] += click[i] * (1 - i / 1200) * .5;
      return normalize(b, .85);
    }
    case 'slurp': { // straw slurp: gurgling band-limited noise sweeping up, broken into bubbles
      const n = buffer(1.0).length, r = seededRandom(103), x = white(n, 104);
      let gate = 1; const y = resonate(x, i => 700 + 1600 * (i / n) + 200 * Math.sin(i / SAMPLE_RATE * 2 * Math.PI * 9), 260);
      for (let i = 0; i < n; i++) { if (i % 1600 === 0) gate = .3 + r() * .7; y[i] *= gate; }
      return normalize(envelope(y, fade(.03, .12)), .6);
    }
    case 'crickets': { // awkward silence: two chirping crickets
      const b = buffer(2.6);
      for (const [f, off] of [[4300, 0], [4700, .45]] as const) for (let c = 0; c < 4; c++) for (let p = 0; p < 3; p++) {
        const at = off + c * .62 + p * .045, i0 = Math.round(at * SAMPLE_RATE), n = Math.round(.03 * SAMPLE_RATE);
        for (let i = 0; i < n && i0 + i < b.length; i++) b[i0 + i] += Math.sin(2 * Math.PI * f * i / SAMPLE_RATE) * Math.sin(Math.PI * i / n) * .5; }
      return normalize(b, .4);
    }
    case 'trombone': { // sad "wah wah wah waaah": four falling brass notes with a wah filter, the last one wobbling
      const b = buffer(2.9), notes: Array<[number, number, number]> = [[0, .42, 293.7], [.48, .42, 277.2], [.96, .42, 261.6], [1.44, 1.35, 246.9]];
      for (const [at, len, f] of notes) { const i0 = Math.round(at * SAMPLE_RATE), n = Math.round(len * SAMPLE_RATE), tone = new Float32Array(n); let ph = 0;
        for (let i = 0; i < n; i++) { const t = i / SAMPLE_RATE, bend = len > 1 ? (1 - .06 * Math.min(1, t / .8)) * (1 + .025 * Math.sin(2 * Math.PI * 6 * t)) : 1; ph += f * bend / SAMPLE_RATE; ph -= Math.floor(ph); tone[i] = (1 - 2 * ph) * Math.min(1, t / .03) * Math.min(1, (len - t) / .08); }
        const wah = lowpass(lowpass(tone, t => 300 + 1500 * Math.sin(Math.PI * Math.min(1, t / Math.min(len, .45)))), 2600);
        for (let i = 0; i < n && i0 + i < b.length; i++) b[i0 + i] += wah[i]; }
      return normalize(b, .7);
    }
    case 'riser': { // pitch rise into the payoff
      const b = buffer(1.4); for (let i = 0; i < b.length; i++) { const t = i / SAMPLE_RATE, ph = 2 * Math.PI * (110 * t + 160 * t * t); b[i] = (Math.sin(ph) + .35 * Math.sin(2 * ph) + .15 * Math.sin(3 * ph)) * Math.min(1, t / 1.1) * Math.min(1, (1.4 - t) / .08); }
      return normalize(lowpass(b, 2400), .5);
    }
  }
  // Mumble voices: "<who>-<kind>", e.g. rook-grr. The seed comes from the id, so each line is repeatable.
  const [who, kind] = id.split('-') as [keyof typeof VOICES, string];
  const seed = [...id].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) >>> 0, 7);
  return mumble(MUMBLES[kind](seed), VOICES[who], seed);
};

const NOTE = (semitones: number) => 220 * 2 ** (semitones / 12); // relative to A3
/** A minor - F - C - G, a neutral explainer progression. Root, third, fifth, octave + sub bass. */
const PROGRESSION = [[0, 3, 7, 12], [-4, 0, 3, 8], [3, 7, 10, 15], [-2, 2, 5, 10]];

/** Gentle pad with slow chord crossfades, soft eighth-note pulse, low-pass and a short feedback-delay space. */
export const synthMusicBed = (seconds: number, seed = 1): Float32Array => {
  const out = buffer(seconds), chord = seconds / PROGRESSION.length, xf = Math.min(.6, chord / 4), jitter = seededRandom(seed);
  const detune = PROGRESSION.map(c => c.map(() => 1 + (jitter() - .5) * .004));
  for (let i = 0; i < out.length; i++) {
    const t = i / SAMPLE_RATE; let v = 0;
    PROGRESSION.forEach((notes, k) => {
      const start = k * chord, end = start + chord, w = Math.min(1, Math.max(0, (t - start + xf) / (2 * xf))) * Math.min(1, Math.max(0, (end + xf - t) / (2 * xf)));
      if (w <= 0) return;
      notes.forEach((s, j) => { const f = NOTE(s) * detune[k][j], ph = 2 * Math.PI * f * t; v += w * (Math.sin(ph) + .25 * Math.sin(2 * ph)) * (j === 0 ? .22 : .14); });
      v += w * Math.sin(2 * Math.PI * NOTE(notes[0] - 12) * t) * .2;
    });
    out[i] = v * (.82 + .18 * Math.cos(2 * Math.PI * 4 * t));
  }
  const filtered = lowpass(out, 1800), delay = Math.round(.19 * SAMPLE_RATE), wet = new Float32Array(filtered.length);
  for (let i = 0; i < wet.length; i++) wet[i] = filtered[i] + (i >= delay ? wet[i - delay] * .38 : 0);
  return normalize(envelope(wet, fade(.8, 1.6)), .7);
};

/** 16-bit PCM mono WAV. */
export const encodeWav = (samples: Float32Array, sampleRate = SAMPLE_RATE) => {
  const data = Buffer.alloc(samples.length * 2);
  samples.forEach((v, i) => data.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(v * 32767))), i * 2));
  const header = Buffer.alloc(44);
  header.write('RIFF', 0); header.writeUInt32LE(36 + data.length, 4); header.write('WAVE', 8); header.write('fmt ', 12);
  header.writeUInt32LE(16, 16); header.writeUInt16LE(1, 20); header.writeUInt16LE(1, 22); header.writeUInt32LE(sampleRate, 24);
  header.writeUInt32LE(sampleRate * 2, 28); header.writeUInt16LE(2, 32); header.writeUInt16LE(16, 34); header.write('data', 36); header.writeUInt32LE(data.length, 40);
  return Buffer.concat([header, data]);
};
