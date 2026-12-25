import { isQuiet } from './player';

/**
 * The game's own sounds, made on the spot so there are no files to load.
 * The signature is the logo in sound: two notes slide in from either side and land together.
 */
export type Sound = 'link' | 'cousins' | 'strike' | 'tick' | 'last' | 'win' | 'end';

let ctx: AudioContext | null = null;
if (typeof document !== 'undefined') {
  // Phones keep sound off until a tap.
  document.addEventListener('click', () => {
    ctx ??= new AudioContext();
    if (ctx.state !== 'running') void ctx.resume();
  }, { capture: true });
}

const hz = (semitones: number) => 440 * 2 ** (semitones / 12);
/** a bright, easy scale, so any run of notes sounds like a tune */
const SCALE = [0, 2, 4, 7, 9];
export const step = (i: number): number => SCALE[i % 5] + 12 * Math.floor(i / 5) - 9;

interface Note { at: number; from?: number; to: number; long: number; loud: number; shape?: OscillatorType }

function note(c: BaseAudioContext, out: AudioNode, start: number, n: Note) {
  const osc = c.createOscillator();
  const vol = c.createGain();
  const t = start + n.at;
  osc.type = n.shape ?? 'triangle';
  osc.frequency.setValueAtTime(hz(n.from ?? n.to), t);
  if (n.from !== undefined) osc.frequency.exponentialRampToValueAtTime(hz(n.to), t + 0.13);
  vol.gain.setValueAtTime(0.0001, t);
  vol.gain.exponentialRampToValueAtTime(n.loud, t + 0.012);
  vol.gain.exponentialRampToValueAtTime(0.0001, t + n.long);
  osc.connect(vol).connect(out);
  osc.start(t);
  osc.stop(t + n.long + 0.02);
}

const SOUNDS: Record<Sound, Note[]> = {
  link: [
    { at: 0, from: -12, to: -5, long: 0.42, loud: 0.2 },
    { at: 0, from: 7, to: -5, long: 0.42, loud: 0.14 },
    { at: 0.15, to: 2, long: 0.5, loud: 0.16 },
  ],
  cousins: [
    { at: 0, from: -12, to: -5, long: 0.5, loud: 0.2 },
    { at: 0, from: 7, to: -5, long: 0.5, loud: 0.14 },
    ...[-1, 2, 7, 11, 14].map((to, i) => ({ at: 0.15 + i * 0.075, to, long: 0.7, loud: 0.15 })),
    { at: 0.15, to: -17, long: 0.9, loud: 0.24, shape: 'sine' as const },
  ],
  strike: [
    { at: 0, from: -14, to: -29, long: 0.4, loud: 0.34, shape: 'sine' },
    { at: 0, from: -13, to: -26, long: 0.22, loud: 0.05, shape: 'sawtooth' },
  ],
  tick: [{ at: 0, to: 15, long: 0.05, loud: 0.07, shape: 'square' }],
  last: [{ at: 0, to: 22, long: 0.08, loud: 0.1, shape: 'square' }],
  win: [
    ...[-5, -1, 2, 7].map((to, i) => ({ at: i * 0.11, to, long: 0.35, loud: 0.18 })),
    ...[-17, -5, -1, 2, 7, 11].map((to) => ({ at: 0.48, to, long: 1.6, loud: 0.1 })),
  ],
  end: [{ at: 0, from: 2, to: -1, long: 0.5, loud: 0.14 }, { at: 0.2, to: -10, long: 0.9, loud: 0.16 }],
};

/** Put a sound into any audio graph at a set time. The video uses this too. */
export function write(c: BaseAudioContext, out: AudioNode, at: number, sound: Sound | number): void {
  const notes = typeof sound === 'number' ? [{ at: 0, to: sound, long: 0.45, loud: 0.16 }] : SOUNDS[sound];
  for (const n of notes) note(c, out, at, n);
}

/** Play a sound now. A number is a single note. Someone who paused the music gets silence here too. */
export function play(sound: Sound | number): void {
  if (!ctx || ctx.state !== 'running' || isQuiet()) return;
  write(ctx, ctx.destination, ctx.currentTime + 0.01, sound);
}

/** A light buzz on phones that allow it. iPhones don't. */
export function buzz(pattern: number | number[]): void {
  navigator.vibrate?.(pattern);
}
