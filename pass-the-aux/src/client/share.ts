import type { FeedEntry } from '../shared/types';
import { css, palette } from './color';
import { MARK } from './mark';
import { shownHue } from './Stage';

export interface Recap {
  /** small line at the top, e.g. "Battle recap" */
  kicker: string;
  headline: string;
  /** big numbers, one per side */
  scores: { name: string; score: number; roster?: string }[];
  feed: FeedEntry[];
  /** daily chains hide the songs, since everyone gets the same starting song */
  hideSongs: boolean;
  /** text that goes with the picture */
  caption: string;
}

export const W = 1080;
export const H = 1920;
export const SIDES = ['#ff8a5c', '#35e0c8'];
export const MUTED = '#b4b4bf';
const BAD = '#ff6b81';
export const FONT = "-apple-system, BlinkMacSystemFont, 'SF Pro Display', Inter, system-ui, 'Segoe UI', Roboto, sans-serif";

/** Shorten text with an ellipsis until it fits. */
export function fit(c: CanvasRenderingContext2D, text: string, max: number): string {
  if (c.measureText(text).width <= max) return text;
  let t = text;
  while (t && c.measureText(`${t}…`).width > max) t = t.slice(0, -1);
  return `${t.trimEnd()}…`;
}

/** "Title word "love"" becomes "Title word" when songs are hidden. */
function linkNames(f: FeedEntry, hide: boolean): string {
  return f.breakdown.map((b) => (b.time ? `${b.pts} sec left` : hide ? b.label.replace(/(:| ").*$/, '') : b.label)).join('  ·  ');
}

/** "Samples Juicy Fruit by Mtume, +1 more" */
export function sampleLine(samples: string[], max = 1): string {
  const more = samples.length - max;
  return `Samples ${samples.slice(0, max).join(', ')}${more > 0 ? `, +${more} more` : ''}`;
}

/** The same light as the game. */
export function drawGlow(c: CanvasRenderingContext2D, bottom: number, hue: number) {
  const p = palette(hue);
  const r = 900;
  const y = bottom - r;
  const clear = (l: number, ch: number, h: number) => css([l, ch, h]).replace(')', ' / 0)');
  const under = c.createRadialGradient(W / 2, bottom - 60, 0, W / 2, bottom - 60, 620);
  under.addColorStop(0, css(p.halo2));
  under.addColorStop(1, clear(...p.halo2));
  c.globalAlpha = 0.7;
  c.fillStyle = under;
  c.fillRect(0, 0, W, bottom + 600);
  c.globalAlpha = 1;
  c.save();
  c.beginPath();
  c.arc(W / 2, y, r, 0, Math.PI * 2);
  c.clip();
  const ball = c.createRadialGradient(W / 2, y - 60, 0, W / 2, y, r);
  ball.addColorStop(0, css(p.deep));
  ball.addColorStop(0.62, css(p.deep));
  ball.addColorStop(0.82, css(p.mid));
  ball.addColorStop(1, css(p.rim));
  c.fillStyle = ball;
  c.fillRect(0, 0, W, bottom);
  const band = c.createRadialGradient(W / 2 - 90, y - 40, r * 0.84, W / 2 - 90, y - 40, r * 1.02);
  band.addColorStop(0, 'rgba(255, 255, 255, 0)');
  band.addColorStop(0.5, 'rgba(255, 255, 255, 0.92)');
  band.addColorStop(1, 'rgba(255, 255, 255, 0)');
  c.fillStyle = band;
  c.fillRect(0, 0, W, bottom);
  c.restore();
}

const mark = typeof Image === 'undefined' ? null : new Image();
if (mark) mark.src = `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">${MARK}</svg>`)}`;

/** A story-sized picture of the chain. */
export function drawRecap(r: Recap): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = W;
  canvas.height = H;
  const c = canvas.getContext('2d')!;
  const text = (s: string, x: number, y: number, size: number, color: string, weight = 700, max = W - 160) => {
    c.font = `${weight} ${size}px ${FONT}`;
    c.fillStyle = color;
    c.fillText(fit(c, s, max), x, y);
  };
  c.fillStyle = '#000';
  c.fillRect(0, 0, W, H);
  drawGlow(c, 630, shownHue());

  if (mark?.complete) c.drawImage(mark, 66, 72, 64, 64);
  text('Play Cousins', 136, 116, 36, '#fff', 600);
  c.textAlign = 'right';
  text(r.kicker, W - 80, 116, 36, '#fff', 600, 460);
  c.textAlign = 'center';
  let size = 88;
  do c.font = `600 ${size}px ${FONT}`;
  while (c.measureText(r.headline).width > W - 200 && (size -= 4) > 48);
  text(r.headline, W / 2, 226, size, '#fff', 600, W - 200);

  const two = r.scores.length > 1;
  r.scores.forEach((s, i) => {
    const x = two ? W * (i ? 0.7 : 0.3) : W / 2;
    text(s.name, x, 296, 34, '#fff', 600, 400);
    if (s.roster) text(s.roster, x, 332, 26, '#fff', 500, 400);
    text(String(s.score), x, s.roster ? 440 : 420, 116, '#fff', 600);
  });
  c.textAlign = 'left';

  // With songs hidden, the ones dealt after a strike have nothing to say.
  const feed = r.hideSongs ? r.feed.filter((f, i) => i === 0 || !f.free) : r.feed;
  const top = 676;
  const bottom = H - 150;
  // A song with a sample gets a third line and a taller row. In a long game the sample replaces the link line.
  const crowded = feed.length > 12;
  const tall = (f: FeedEntry) => (f.samples && !crowded ? 1.35 : 1);
  const row = Math.min(118, (bottom - top) / Math.max(1, feed.reduce((sum, f) => sum + tall(f), 0)));
  const big = Math.min(36, row * 0.36);
  const small = Math.min(26, row * (crowded ? 0.31 : 0.27));
  let y = top;
  feed.forEach((f, i) => {
    const miss = f.kind === 'miss';
    if (i > 0) {
      c.fillStyle = 'rgba(255, 255, 255, 0.16)';
      c.fillRect(80, y - 5, W - 160, 2);
    }
    if (two) {
      c.fillStyle = miss ? BAD : SIDES[f.by];
      c.beginPath();
      c.arc(88, y + row * 0.42 - big * 0.34, 8, 0, Math.PI * 2);
      c.fill();
    }
    const showSong = !miss && (!r.hideSongs || i === 0);
    const main = miss ? 'Strike' : showSong ? `${f.track!.title}, ${f.track!.artist}` : `Link ${feed.slice(1, i + 1).filter((x) => x.kind === 'play').length}`;
    const who = f.who ? `${f.who}  ·  ` : '';
    const sub = who + (miss ? (r.hideSongs ? '' : (f.reason ?? '')) : linkNames(f, r.hideSongs));
    text(main, (two ? 116 : 80), y + row * 0.42, big, miss ? BAD : '#fff', 600, W - 330);
    const sample = f.breakdown.some((b) => b.pts >= 3 && !b.time);
    if (!(crowded && f.samples)) text(sub, (two ? 116 : 80), y + row * 0.76, small, sample ? '#fff' : MUTED, sample ? 600 : 500, W - 330);
    if (!miss && (f.points > 0 || !f.free)) {
      c.textAlign = 'right';
      text(`+${f.points}`, W - 80, y + row * 0.58, big * 1.2, two ? SIDES[f.by] : '#fff', 600);
      c.textAlign = 'left';
    }
    // Naming the sample would hand a friend today's answer, so daily recaps only say there is one.
    if (f.samples) text(r.hideSongs ? 'Contains a sample' : (crowded ? who : '') + sampleLine(f.samples), (two ? 116 : 80), y + row * (crowded ? 0.76 : 1.1), small, '#fff', 600, W - 330);
    y += row * tall(f);
  });

  c.textAlign = 'center';
  text(`Think you can beat that?  ${location.host}`, W / 2, H - 70, 36, '#fff', 600);
  return canvas;
}

/** One symbol per turn, so the caption shows the shape of a run and none of the answers. */
export function symbols(feed: FeedEntry[]): string {
  return feed
    .filter((f) => !f.free)
    .map((f) => (f.kind === 'miss' ? '❌' : f.breakdown.some((b) => b.pts >= 3 && !b.time) ? '💎' : '🔗'))
    .join('');
}

export function toBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((ok, no) => canvas.toBlob((b) => (b ? ok(b) : no(new Error('no image'))), 'image/png'));
}
