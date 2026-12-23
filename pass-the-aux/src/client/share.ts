import type { FeedEntry } from '../shared/types';

export interface Recap {
  /** small line at the top, e.g. "Battle recap" */
  kicker: string;
  headline: string;
  /** big numbers, one per side */
  scores: { name: string; score: number }[];
  feed: FeedEntry[];
  /** daily chains hide the songs, since everyone gets the same starting song */
  hideSongs: boolean;
  /** text that goes with the picture */
  caption: string;
}

const W = 1080;
const H = 1920;
const COLORS = ['#ff6a3d', '#35e0c8'];
const GOLD = '#ffd23f';
const FONT = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";

/** Shorten text with an ellipsis until it fits. */
function fit(c: CanvasRenderingContext2D, text: string, max: number): string {
  if (c.measureText(text).width <= max) return text;
  let t = text;
  while (t && c.measureText(`${t}…`).width > max) t = t.slice(0, -1);
  return `${t.trimEnd()}…`;
}

/** "Title word "love"" becomes "Title word" when songs are hidden. */
function linkNames(f: FeedEntry, hide: boolean): string {
  return f.breakdown.map((b) => (hide ? b.label.replace(/(:| ").*$/, '') : b.label)).join('  ·  ');
}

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
  c.fillStyle = '#0d0b10';
  c.fillRect(0, 0, W, H);

  text('PASS THE AUX', 80, 130, 44, GOLD, 900);
  c.textAlign = 'right';
  text(r.kicker, W - 80, 130, 34, '#a39cb0', 600, 460);
  c.textAlign = 'left';
  text(r.headline, 80, 240, 76, '#f4f0ea', 900);

  r.scores.forEach((s, i) => {
    const right = i === 1;
    c.textAlign = right ? 'right' : 'left';
    const x = right ? W - 80 : 80;
    text(s.name, x, 320, 38, COLORS[i], 700, 440);
    text(String(s.score), x, 450, 130, COLORS[i], 900);
  });
  c.textAlign = 'left';

  // With songs hidden, the ones dealt after a strike have nothing to say.
  const feed = r.hideSongs ? r.feed.filter((f, i) => i === 0 || !f.free) : r.feed;
  const top = 510;
  const bottom = H - 150;
  const row = Math.min(118, (bottom - top) / Math.max(1, feed.length));
  const big = Math.min(36, row * 0.36);
  const small = Math.min(26, row * 0.27);
  feed.forEach((f, i) => {
    const y = top + i * row;
    const miss = f.kind === 'miss';
    c.fillStyle = '#17141c';
    c.fillRect(80, y, W - 160, row - 8);
    c.fillStyle = miss ? '#ff4d6d' : COLORS[f.by];
    c.fillRect(80, y, 8, row - 8);
    const showSong = !miss && (!r.hideSongs || i === 0);
    const main = miss ? 'Strike' : showSong ? `${f.track!.title}, ${f.track!.artist}` : `Link ${feed.slice(1, i + 1).filter((x) => x.kind === 'play').length}`;
    const sub = miss ? (r.hideSongs ? '' : (f.reason ?? '')) : linkNames(f, r.hideSongs);
    text(main, 112, y + row * 0.42, big, miss ? '#ff4d6d' : '#f4f0ea', 800, W - 330);
    const sample = f.breakdown.some((b) => b.pts >= 3);
    text(sub, 112, y + row * 0.76, small, sample ? GOLD : '#a39cb0', 600, W - 330);
    if (!miss && !f.free) {
      c.textAlign = 'right';
      text(`+${f.points}`, W - 104, y + row * 0.58, big * 1.2, sample ? GOLD : COLORS[f.by], 900);
      c.textAlign = 'left';
    }
  });

  c.textAlign = 'center';
  text(`Think you can beat that?  ${location.host}`, W / 2, H - 70, 36, '#f4f0ea', 700);
  return canvas;
}

/** One symbol per turn, so the caption shows the shape of a run and none of the answers. */
export function symbols(feed: FeedEntry[]): string {
  return feed
    .filter((f) => !f.free)
    .map((f) => (f.kind === 'miss' ? '❌' : f.breakdown.some((b) => b.pts >= 3) ? '💎' : '🔗'))
    .join('');
}

export function toBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((ok, no) => canvas.toBlob((b) => (b ? ok(b) : no(new Error('no image'))), 'image/png'));
}
