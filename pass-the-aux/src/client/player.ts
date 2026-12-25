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

export async function playSong(track: Track | null) {
  if (!audio || (track?.id ?? null) === playing) return;
  load.abort();
  load = new AbortController();
  const { signal } = load;
  audio.pause();
  beat = null;
  playing = track?.id ?? null;
  if (url) URL.revokeObjectURL(url);
  url = '';
  if (!track?.preview) return changed();
  const slow = setTimeout(() => load.signal === signal && load.abort('slow'), 6000);
  try {
    const res = await fetch(track.preview, { signal });
    if (!res.ok) throw new Error(`clip ${res.status}`);
    const data = await res.arrayBuffer();
    if (load.signal !== signal) return;
    url = URL.createObjectURL(new Blob([data], { type: 'audio/mp4' }));
    audio.src = url;
    start();
    const found = await readBeat(data).catch(() => null);
    if (load.signal === signal) beat = found;
  } catch {
    if (load.signal !== signal) return; // a newer song took over
    audio.src = track.preview;
    start();
  } finally {
    clearTimeout(slow);
  }
}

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
