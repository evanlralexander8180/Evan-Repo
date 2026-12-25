import { describe, expect, it } from 'vitest';
import { analyze } from '../src/client/beat';
import { coverHue, distinct, nameHue, palette, turn } from '../src/client/color';

const RATE = 22050;
/** Eight seconds with a kick drum at 120 beats a minute under a steady high tone. */
function drums(kicks = true): Float32Array {
  return Float32Array.from({ length: RATE * 8 }, (_, i) => {
    const t = i / RATE;
    const since = t % 0.5;
    const kick = kicks ? Math.sin(2 * Math.PI * 60 * since) * Math.exp(-since * 14) * 0.8 : 0;
    return kick + Math.sin(2 * Math.PI * 3000 * t) * 0.1;
  });
}

describe('reading the beat', () => {
  it('jumps on every kick and falls in between', () => {
    const { bass, fps } = analyze(drums(), RATE);
    for (let beat = 2; beat < 14; beat++) {
      const at = beat * 0.5 * fps;
      const hit = Math.max(...bass.slice(at, at + 5));
      const rest = bass[Math.floor(at + 0.44 * fps)];
      expect(hit).toBeGreaterThan(0.8);
      expect(rest).toBeLessThan(hit * 0.4);
    }
  });
  it('stays still with no low end, in silence, and stays inside 0 to 1', () => {
    expect(Math.max(...analyze(drums(false), RATE).bass.slice(10))).toBeLessThan(0.35);
    expect(Math.max(...analyze(new Float32Array(RATE), RATE).bass)).toBe(0);
    const { bass, loud } = analyze(drums(), RATE);
    expect([...bass, ...loud].every((v) => v >= 0 && v <= 1)).toBe(true);
  });
});

/** Low kicks at a steady rate, twelve seconds of them. */
const kicksPerSecond = (n: number) =>
  Float32Array.from({ length: RATE * 12 }, (_, i) => {
    const since = (i / RATE) % (1 / n);
    return Math.sin(2 * Math.PI * 60 * since) * Math.exp(-since * 18) * 0.8;
  });

/** Frames where the light starts getting brighter. */
const swells = (glow: Float32Array) => [...glow.keys()].filter((f) => f > 1 && glow[f] - glow[f - 1] > 0.02 && glow[f - 1] <= glow[f - 2]);

describe('the glow on the beat', () => {
  it('swells once per kick and dims in between', () => {
    const { glow, fps } = analyze(kicksPerSecond(2), RATE);
    expect(swells(glow).length).toBeGreaterThanOrEqual(22);
    expect(swells(glow).length).toBeLessThanOrEqual(24);
    for (let k = 4; k < 20; k++) {
      const at = k * 0.5 * fps;
      expect(Math.max(...glow.slice(at, at + 8))).toBeGreaterThan(0.75);
      expect(glow[Math.floor(at + 0.46 * fps)]).toBeLessThan(0.35);
    }
  });
  it('never flashes more than three times in any second, however fast the song', () => {
    for (const rate of [3, 4, 5, 7, 10]) {
      const { glow, fps } = analyze(kicksPerSecond(rate), RATE);
      const at = swells(glow);
      expect(at.length).toBeGreaterThan(8);
      for (const f of at) expect(at.filter((x) => x >= f && x < f + fps).length).toBeLessThanOrEqual(3);
      expect([...glow].every((v) => v >= 0 && v <= 1)).toBe(true);
    }
  });
});

const fill = (...px: number[][]) => px.flatMap(([r, g, b]) => [r, g, b, 255]);

describe('song colors', () => {
  it('finds the color a cover is known for and skips black and white ones', () => {
    expect(Math.abs(turn(coverHue(fill([220, 30, 30], [210, 40, 30], [10, 10, 10]))!, 28))).toBeLessThan(20);
    expect(Math.abs(turn(coverHue(fill([20, 60, 230], [30, 70, 220], [250, 250, 250]))!, 264))).toBeLessThan(20);
    expect(coverHue(fill([20, 20, 20], [240, 240, 240], [128, 128, 128]))).toBeNull();
  });
  it('always changes enough to notice from one song to the next', () => {
    for (let last = 0; last < 360; last += 15)
      for (let h = 0; h < 360; h += 5) expect(Math.abs(turn(last, distinct(h, last)))).toBeGreaterThanOrEqual(55);
  });
  it('gives a song the same color every time', () => expect(nameHue('it:123')).toBe(nameHue('it:123')));

  it('keeps white text readable on every color', () => {
    const luminance = ([L, C, h]: number[]) => {
      const a = C * Math.cos((h * Math.PI) / 180);
      const b = C * Math.sin((h * Math.PI) / 180);
      const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
      const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
      const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
      const clip = (v: number) => Math.min(1, Math.max(0, v));
      return (
        0.2126 * clip(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s) +
        0.7152 * clip(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s) +
        0.0722 * clip(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)
      );
    };
    for (let h = 0; h < 360; h += 5) {
      const p = palette(h);
      expect(1.05 / (luminance(p.deep) + 0.05), `deep at ${h}`).toBeGreaterThan(4.5);
      expect(1.05 / (luminance(p.mid) + 0.05), `mid at ${h}`).toBeGreaterThan(3);
    }
  });
});
