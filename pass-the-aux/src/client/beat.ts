/** How hard a clip is hitting, frame by frame. Worked out once per song, then read at the playback position. */
export interface Beat {
  fps: number;
  /** low end: kick and bass, 0 to 1 */
  bass: Float32Array;
  /** everything, 0 to 1 */
  loud: Float32Array;
  /** how bright the light glows, 0 to 1. Swells on the hits, never more than three times in a second. */
  glow: Float32Array;
}

const FPS = 50;
/** Seconds between glows. Lights that flash faster than three times a second can trigger seizures. */
const GLOW_GAP = 0.34;

/** Turn bass hits into swells of light: up in about 60 ms, down over about half a second. */
function glowOf(bass: Float32Array): Float32Array {
  const out = new Float32Array(bass.length);
  const gap = Math.ceil(GLOW_GAP * FPS);
  const fall = Math.exp(-1 / (FPS * 0.24));
  let last = 0;
  let target = 0;
  let level = 0;
  for (let f = 1; f < bass.length; f++) {
    const rise = bass[f] - bass[f - 1];
    if (rise > 0.12 && f - last >= gap) {
      last = f;
      target = Math.max(...bass.subarray(f, f + 4)); // the top of this hit
    }
    level += (target - level) * (target > level ? 0.5 : 1);
    target *= fall;
    out[f] = level;
  }
  return out;
}

function percentile(values: Float32Array, p: number): number {
  const sorted = Float32Array.from(values).sort();
  return sorted[Math.floor((sorted.length - 1) * p)] ?? 0;
}

export function analyze(samples: Float32Array, rate: number): Beat {
  const size = Math.floor(rate / FPS);
  const frames = Math.floor(samples.length / size);
  const low = new Float32Array(frames);
  const all = new Float32Array(frames);
  const k = 1 - Math.exp((-2 * Math.PI * 140) / rate); // two gentle filters that keep what's under about 140 Hz
  let a = 0;
  let b = 0;
  for (let f = 0; f < frames; f++) {
    let sumLow = 0;
    let sumAll = 0;
    for (let i = f * size; i < (f + 1) * size; i++) {
      a += k * (samples[i] - a);
      b += k * (a - b);
      sumLow += b * b;
      sumAll += samples[i] * samples[i];
    }
    low[f] = Math.sqrt(sumLow / size);
    all[f] = Math.sqrt(sumAll / size);
  }

  const topLow = percentile(low, 0.97);
  const topAll = percentile(all, 0.97);
  const bass = new Float32Array(frames);
  const loud = new Float32Array(frames);
  const reach = FPS; // compare each moment to the second on either side of it
  const release = Math.exp(-1 / (FPS * 0.16));
  let held = 0;
  let smooth = 0;
  for (let f = 0; f < frames; f++) {
    let min = Infinity;
    let max = 0;
    for (let i = Math.max(0, f - reach); i < Math.min(frames, f + reach); i++) {
      min = Math.min(min, low[i]);
      max = Math.max(max, low[i]);
    }
    // A hit is a jump above its surroundings. Quiet passages stay quiet, and a steady hum isn't a beat.
    const jump = max > 0 ? (low[f] - min) / max : 0;
    const hit = topLow > 1e-4 ? Math.min(1, jump * Math.min(1, max / topLow)) : 0;
    held = Math.max(hit, held * release);
    bass[f] = held;
    const level = topAll > 1e-4 ? Math.min(1, all[f] / topAll) : 0;
    smooth += (level - smooth) * 0.2;
    loud[f] = smooth;
  }
  return { fps: FPS, bass, loud, glow: glowOf(bass) };
}

/** Turn a downloaded clip into its beat. */
export async function readBeat(clip: ArrayBuffer): Promise<Beat> {
  const audio = await new OfflineAudioContext(1, 1, 22050).decodeAudioData(clip);
  const left = audio.getChannelData(0);
  if (audio.numberOfChannels < 2) return analyze(left, audio.sampleRate);
  const right = audio.getChannelData(1);
  return analyze(left.map((v, i) => (v + right[i]) / 2), audio.sampleRate);
}
