import { css, distinct, palette, songHue, turn } from './color';
import { MARK } from './mark';
import { beats, holdFor } from './Replay';
import { drawGlow, fit, FONT, H, MUTED, SIDES, W, type Recap } from './share';
import { step, write } from './sfx';

/**
 * The chain as a short vertical video: every cover in its own color, the way it was played.
 * It's recorded as it plays, so it takes as long as it runs. The sound is the game's own notes, not the songs,
 * because posting the clips would need a music license.
 */
const INTRO = 1.1;
const OUTRO = 2.8;
const SCALE = 2 / 3; // 720 by 1280, which phones can record without dropping frames

const TYPES = ['video/mp4;codecs=avc1.42E01F,mp4a.40.2', 'video/mp4', 'video/webm;codecs=vp9,opus', 'video/webm'];
const kind = (): string | undefined => (typeof MediaRecorder === 'undefined' ? undefined : TYPES.find((t) => MediaRecorder.isTypeSupported(t)));
export const canFilm = (): boolean => !!kind() && 'captureStream' in HTMLCanvasElement.prototype;

const ease = (p: number): number => 1 - (1 - Math.min(1, Math.max(0, p))) ** 3;

async function picture(src: string | undefined): Promise<HTMLImageElement | null> {
  if (!src) return null;
  const img = new Image();
  img.crossOrigin = 'anonymous';
  img.src = src;
  return Promise.race([img.decode().then(() => img, () => null), new Promise<null>((r) => setTimeout(() => r(null), 4000))]);
}

export async function film(r: Recap, canvas: HTMLCanvasElement, progress: (p: number) => void, signal: AbortSignal): Promise<File> {
  const type = kind();
  if (!type) throw new Error('no recorder');
  // With songs hidden, the ones dealt after a strike have nothing to say.
  const list = beats(r.feed).filter((b, i) => !r.hideSongs || i === 0 || !b.f.free);
  const hold = holdFor(list.length);
  const total = INTRO + list.length * hold + OUTRO;

  // Sound graph first, while the tap that got us here still counts.
  const ctx = new AudioContext();
  await ctx.resume();
  const [covers, hues, mark] = await Promise.all([
    Promise.all(list.map((b, i) => (r.hideSongs && i > 0 ? null : picture(b.track.artwork)))),
    Promise.all(list.map((b) => songHue(b.track))),
    picture(`data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="400" height="400">${MARK}</svg>`)}`),
  ]);
  for (let i = 1; i < hues.length; i++) hues[i] = distinct(hues[i], hues[i - 1]);

  canvas.width = W * SCALE;
  canvas.height = H * SCALE;
  const c = canvas.getContext('2d')!;
  const out = ctx.createMediaStreamDestination();
  const stream = canvas.captureStream(30);
  stream.addTrack(out.stream.getAudioTracks()[0]);
  const recorder = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 5_000_000 });
  const parts: Blob[] = [];
  recorder.ondataavailable = (e) => e.data.size && parts.push(e.data);

  const start = ctx.currentTime + 0.1;
  write(ctx, out, start + 0.2, 'link');
  list.forEach((b, i) => {
    const at = start + INTRO + i * hold;
    write(ctx, out, at, step(i));
    if (b.f.breakdown.some((x) => x.sample)) write(ctx, out, at + 0.04, step(i) + 7);
  });
  write(ctx, out, start + INTRO + list.length * hold, 'win');

  const frame = painter(c, r, list, covers, hues, mark, hold);
  try {
    frame(0);
    recorder.start(500);
    await new Promise<void>((done, fail) => {
      const hidden = () => document.hidden && fail(new Error('hidden'));
      document.addEventListener('visibilitychange', hidden);
      signal.addEventListener('abort', () => fail(new Error('closed')));
      const tick = () => {
        if (signal.aborted || document.hidden) return;
        const t = ctx.currentTime - start;
        frame(Math.max(0, t));
        progress(Math.min(1, t / total));
        if (t < total) return void requestAnimationFrame(tick);
        document.removeEventListener('visibilitychange', hidden);
        done();
      };
      requestAnimationFrame(tick);
    });
    await new Promise<void>((done) => {
      recorder.onstop = () => done();
      recorder.stop();
    });
  } finally {
    if (recorder.state !== 'inactive') recorder.stop();
    stream.getTracks().forEach((t) => t.stop());
    void ctx.close();
  }
  const plain = type.split(';')[0];
  return new File(parts, `play-cousins.${plain === 'video/mp4' ? 'mp4' : 'webm'}`, { type: plain });
}

/** Returns a function that draws the video at a given second. */
function painter(
  c: CanvasRenderingContext2D, r: Recap, list: ReturnType<typeof beats>,
  covers: (HTMLImageElement | null)[], hues: number[], mark: HTMLImageElement | null, hold: number,
) {
  const text = (s: string, x: number, y: number, size: number, color = '#fff', weight = 600, max = W - 140) => {
    c.font = `${weight} ${size}px ${FONT}`;
    c.fillStyle = color;
    c.fillText(fit(c, s, max), x, y);
  };
  const disc = (i: number, x: number, y: number, radius: number) => {
    c.save();
    c.beginPath();
    c.arc(x, y, radius, 0, Math.PI * 2);
    c.clip();
    const cover = covers[i];
    if (cover) c.drawImage(cover, x - radius, y - radius, radius * 2, radius * 2);
    else {
      c.fillStyle = css(palette(hues[i]).mid);
      c.fillRect(x - radius, y - radius, radius * 2, radius * 2);
      c.textBaseline = 'middle';
      text(r.hideSongs && i > 0 ? '?' : '♪', x, y, radius * 0.9);
      c.textBaseline = 'alphabetic';
    }
    c.restore();
  };
  const two = r.scores.length > 1;

  return (t: number) => {
    c.setTransform(SCALE, 0, 0, SCALE, 0, 0);
    c.globalAlpha = 1;
    c.fillStyle = '#000';
    c.fillRect(0, 0, W, H);
    const at = (t - INTRO) / hold;
    const i = Math.min(list.length - 1, Math.max(0, Math.floor(at)));
    const into = at < 0 ? 1 : ease(((at - i) * hold) / 0.34);
    const from = hues[Math.max(0, i - 1)];
    drawGlow(c, 1130, from + turn(from, hues[i]) * into);
    c.textAlign = 'center';
    if (mark) c.drawImage(mark, W / 2 - 190, 60, 90, 90);
    c.textAlign = 'left';
    text('Play Cousins', W / 2 - 92, 121, 42);
    c.textAlign = 'center';

    const over = at >= list.length;
    if (t < INTRO) {
      text(r.kicker, W / 2, 520, 74);
      text(two ? r.scores.map((s) => s.name).join(' vs ') : r.scores[0].name, W / 2, 610, 48);
    } else if (over) {
      const p = ease((at - list.length) * hold * 2);
      c.globalAlpha = p;
      let size = r.headline.length > 18 ? 74 : 104;
      do c.font = `600 ${size}px ${FONT}`;
      while (c.measureText(r.headline).width > W - 140 && (size -= 4) > 40);
      text(r.headline, W / 2, 480, size);
      r.scores.forEach((s, k) => {
        const x = two ? W * (k ? 0.7 : 0.3) : W / 2;
        text(s.name, x, 640, 42, '#fff', 600, 420);
        text(String(s.score), x, 800, 160);
      });
      c.globalAlpha = 1;
    } else {
      const b = list[i];
      const hide = r.hideSongs && i > 0;
      const size = 190 * (0.72 + 0.28 * into);
      if (i > 0) {
        c.globalAlpha = 1 - into;
        disc(i - 1, W / 2 - 300 * into, 450, 190 * (1 - 0.4 * into));
        c.globalAlpha = 1;
      }
      disc(i, W / 2 + 260 * (1 - into), 450, size);
      text(hide ? `Link ${i}` : b.track.title, W / 2, 740, 64, '#fff', 600, W - 180);
      if (!hide) text(b.track.artist, W / 2, 796, 38, '#fff', 500, W - 220);
      if (b.words) text(`${hide ? HIDDEN[b.f.breakdown.find((x) => x.sample) ? 'sample' : (b.f.breakdown[0].link?.kind ?? 'title')] : b.words.headline}  +${b.f.points}`, W / 2, 880, 44);
    }

    // The songs so far, riding the edge of the light.
    if (t >= INTRO) {
      for (let back = 0; back < 5; back++) {
        const k = (over ? list.length - 1 : i) - back;
        if (k < 0) break;
        const a = ((over ? back : back + into - 1) * 8 * Math.PI) / 180;
        disc(k, W / 2 - Math.sin(a) * 980, 230 + Math.cos(a) * 980, Math.max(24, 58 - back * 7));
      }
    }
    if (!over && t >= INTRO) {
      const played = list.slice(0, i + 1);
      r.scores.forEach((s, k) => {
        const x = two ? W * (k ? 0.72 : 0.28) : W / 2;
        const sum = played.reduce((n, b) => n + (b.f.by === k ? b.f.points : 0), 0);
        text(s.name, x, 1470, 42, two ? SIDES[k] : MUTED, 600, 420);
        text(String(sum), x, 1620, 150);
      });
    }
    text(`Think you can beat that?  ${location.host}`, W / 2, H - 100, 38, '#fff', 600);
  };
}

/** What a daily run's video says about a link, since the songs would be spoilers. */
const HIDDEN = { sample: 'They’re cousins.', title: 'Shared word', artist: 'Same artist', group: 'Same family' };
