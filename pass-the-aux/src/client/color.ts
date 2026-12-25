import type { Track } from '../shared/types';

/** Hue of a color in OKLCH, with how colorful it is. */
function toHue(r: number, g: number, b: number): { hue: number; chroma: number; light: number } {
  const lin = (v: number) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  const [R, G, B] = [lin(r), lin(g), lin(b)];
  const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  const x = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const y = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return {
    hue: ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360,
    chroma: Math.hypot(x, y),
    light: 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
  };
}

/** The color a cover is known for, as a hue. Null when it's basically black and white. */
export function coverHue(rgba: ArrayLike<number>): number | null {
  const bins = new Float32Array(24);
  let total = 0;
  for (let i = 0; i < rgba.length; i += 4) {
    const { hue, chroma, light } = toHue(rgba[i], rgba[i + 1], rgba[i + 2]);
    if (chroma < 0.04 || light < 0.15) continue;
    bins[Math.floor(hue / 15) % 24] += chroma;
    total += chroma;
  }
  if (total / (rgba.length / 4) < 0.012) return null;
  let best = 0;
  let score = -1;
  for (let i = 0; i < 24; i++) {
    const s = bins[i] + 0.6 * (bins[(i + 1) % 24] + bins[(i + 23) % 24]);
    if (s > score) [best, score] = [i, s];
  }
  return best * 15 + 7.5;
}

/** A steady hue for songs without a usable cover. */
export function nameHue(id: string): number {
  let h = 7;
  for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return (h % 24) * 15;
}

/** Signed shortest way around the wheel from a to b. */
export const turn = (a: number, b: number): number => ((b - a + 540) % 360) - 180;

/** Keep a song's hue unless it's too close to the last one to notice. Then push it away. */
export function distinct(hue: number, last: number | null): number {
  if (last === null) return hue;
  const gap = turn(last, hue);
  return Math.abs(gap) >= 55 ? hue : (last + (gap < 0 ? -75 : 75) + 360) % 360;
}

/** OKLCH [lightness, chroma, hue] for each part of the glow. Lightness is fixed, so white text reads on every hue. */
export function palette(hue: number): Record<'deep' | 'mid' | 'rim' | 'tint' | 'halo' | 'halo2', [number, number, number]> {
  const muddy = hue > 50 && hue < 118; // dark yellow is brown, so those songs glow from burnt orange to gold
  const base = muddy ? 38 : hue;
  const rim = muddy ? 88 : hue > 185 && hue < 300 ? hue - 55 : hue + 42;
  return {
    deep: [0.44, 0.22, base],
    mid: [0.55, 0.22, muddy ? 46 : hue],
    rim: [0.82, 0.17, rim],
    tint: [0.86, 0.11, hue + 75],
    halo: [0.5, 0.18, rim],
    halo2: [0.42, 0.25, base + (muddy ? -18 : 18)],
  };
}

export const css = ([l, c, h]: [number, number, number]): string => `oklch(${l} ${c} ${((h % 360) + 360) % 360})`;

/** Read a song's hue off its cover. */
export async function songHue(track: Track): Promise<number> {
  const fallback = nameHue(track.id);
  if (!track.artwork) return fallback;
  try {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.src = track.artwork.replace('300x300', '100x100');
    await Promise.race([img.decode(), new Promise((_, no) => setTimeout(() => no(new Error('slow')), 2500))]);
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 32;
    const c = canvas.getContext('2d', { willReadFrequently: true })!;
    c.drawImage(img, 0, 0, 32, 32);
    return coverHue(c.getImageData(0, 0, 32, 32).data) ?? fallback;
  } catch {
    return fallback;
  }
}
