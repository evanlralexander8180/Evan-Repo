import { readBeat, type Beat } from './beat';
import type { Track } from '../shared/types';

/**
 * One audio element for the whole app. Phones only let a page play sound after a tap, and they remember that
 * per element, so sharing one means a single tap covers every song after it.
 *
 * The clip plays the ordinary way and the beat is read from a second copy of the data.
 * If reading the beat fails, the music is untouched and the glow just doesn't pulse.
 */
const audio = typeof Audio === 'undefined' ? null : new Audio();
let beat: Beat | null = null;
let playing: string | null = null;
let quiet = false; // the player paused on purpose, so the next song stays paused too
let blocked = false;
let url = '';
let load = new AbortController();
const listeners = new Set<() => void>();
const changed = () => listeners.forEach((f) => f());

const SILENCE = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=';

if (audio) {
  audio.loop = true; // clips run 30 seconds and a turn is 60
  audio.addEventListener('play', changed);
  audio.addEventListener('pause', changed);
  const unlock = (e: MouseEvent) => {
    if (!audio.src) {
      audio.src = SILENCE;
      audio.play().then(() => audio.src === SILENCE && audio.pause(), () => {});
    } else if (blocked && !(e.target as Element).closest?.('.now')) start(); // the play button handles itself
  };
  document.addEventListener('click', unlock, { capture: true });
}

function start() {
  if (!audio || quiet || !playing) return changed();
  audio.play().then(
    () => {
      blocked = false;
      changed();
    },
    (err: Error) => {
      if (err.name === 'NotAllowedError') blocked = true;
      changed();
    },
  );
}

/** The page's song, which plays again after anything that cuts in. */
let want: Track | null = null;
/** A song cutting in: the original behind a sample, or one the player tapped. */
export interface Guest { id: string; title: string; artist: string }
let guest: Guest | null = null;

type Clip = { data: ArrayBuffer | null; preview: string } | null;

/** Download a clip. A slow or refused download falls back to letting the audio element stream it. */
async function clip(song: Track | null, signal: AbortSignal): Promise<Clip> {
  if (!song?.preview) return null;
  const stop = new AbortController();
  const quit = () => stop.abort();
  signal.addEventListener('abort', quit);
  const slow = setTimeout(quit, 6000);
  try {
    const res = await fetch(song.preview, { signal: stop.signal });
    return { data: res.ok ? await res.arrayBuffer() : null, preview: song.preview };
  } catch {
    return { data: null, preview: song.preview };
  } finally {
    clearTimeout(slow);
    signal.removeEventListener('abort', quit);
  }
}

/** Put a clip on. Resolves true once it's playing. */
async function putOn(song: Clip, signal: AbortSignal): Promise<boolean> {
  if (!audio || !song) return false;
  beat = null;
  if (url) URL.revokeObjectURL(url);
  url = song.data ? URL.createObjectURL(new Blob([song.data], { type: 'audio/mp4' })) : '';
  audio.src = url || song.preview;
  start();
  if (song.data) {
    readBeat(song.data).then((b) => !signal.aborted && (beat = b), () => {});
  }
  return true;
}

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** Play each guest for a few seconds, then the page's song. */
async function run(guests: Promise<Track | null>[], seconds: number) {
  if (!audio) return;
  load.abort();
  load = new AbortController();
  const { signal } = load;
  audio.pause();
  beat = null;
  guest = null;
  playing = want?.id ?? null;
  changed();
  const main = clip(want, signal); // fetched now, so there's no gap when the guests are done
  for (const one of guests) {
    const song = await one.catch(() => null);
    const sound = await clip(song, signal);
    if (signal.aborted) return;
    if (!song || !sound || quiet || blocked) continue;
    playing = song.id;
    guest = { id: song.id, title: song.title, artist: song.artist };
    await putOn(sound, signal);
    changed();
    await wait(seconds * 1000);
    if (signal.aborted) return;
  }
  const last = await main;
  if (signal.aborted) return;
  audio.pause();
  guest = null;
  playing = want?.id ?? null;
  await putOn(last, signal);
  changed();
}

/** Set the page's song. `lead` holds clips to hear first, a few seconds each. */
export async function playSong(track: Track | null, lead: Promise<Track | null>[] = []) {
  if (!audio || (track?.id === want?.id && (track || !guest))) return;
  want = track;
  await run(lead, 3.4);
}

/** Play a song the player tapped, then go back to the page's song. A second tap stops it. */
export async function peek(song: Promise<Track | null>) {
  quiet = false;
  await run([song], 12);
}
export const stopPeek = () => run([], 0);

export const nowHearing = (): Guest | null => guest;
export const isQuiet = (): boolean => quiet;

export function toggleSong() {
  if (!audio) return;
  if (audio.paused) {
    quiet = false;
    start();
  } else {
    quiet = true;
    audio.pause();
  }
}

export const isPlaying = (): boolean => !!audio && !audio.paused && !!playing;

export function onPlayer(f: () => void): () => void {
  listeners.add(f);
  return () => void listeners.delete(f);
}

/** What the song is doing right now, 0 to 1. Zero whenever nothing is audible. */
export function levels(): { bass: number; loud: number; glow: number } {
  if (!audio || !beat || !isPlaying()) return { bass: 0, loud: 0, glow: 0 };
  const f = Math.floor(audio.currentTime * beat.fps);
  return { bass: beat.bass[f] ?? 0, loud: beat.loud[f] ?? 0, glow: beat.glow[f] ?? 0 };
}
