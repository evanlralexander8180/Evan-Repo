import { STARTERS, type Starter } from '../../data/starters';
import { lookupMany, searchItunes } from '../shared/itunes';
import { songKey } from '../shared/rules';
import type { Track } from '../shared/types';
import { provider } from './music';

/** The date in New York, as YYYY-MM-DD. A new daily chain starts at midnight Eastern. */
export function today(now = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/New_York',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(now);
}

/** Everyone gets the same song on the same day. Steps through the whole list before any repeat. */
export function starterFor(day: string): Starter {
  const n = Math.floor(Date.parse(`${day}T00:00:00Z`) / 86_400_000);
  return STARTERS[n % STARTERS.length];
}

/** How far apart in the list the songs of one daily run sit, so a strike never gives away tomorrow's song. */
const STEP = 13;

/** The songs a run deals, in order: the opener, then a new one after each strike. */
export function dealer(day: string | null): (n: number) => Starter {
  if (day) {
    const first = STARTERS.indexOf(starterFor(day));
    return (n) => STARTERS[(first + n * STEP) % STARTERS.length];
  }
  const shuffled = STARTERS.map((song) => ({ song, at: Math.random() })).sort((a, b) => a.at - b.at);
  return (n) => shuffled[n % shuffled.length].song;
}

const resolved = new Map<string, Track>();

/** A starter before its clip and artwork are looked up. */
export function plainStarter([artist, title]: Starter): Track {
  return { id: `starter:${songKey({ artist, title })}`, artist, title };
}

let warmed = provider !== 'itunes';
let warming: Promise<void> | null = null;

/** Get every clip and cover in one call, so a new song after a strike never runs into Apple's rate limit. */
export function warmStarters(): Promise<void> {
  if (warmed) return Promise.resolve();
  warming ??= lookupMany(STARTERS.map(([, , id]) => id))
    .then((tracks) => {
      const byId = new Map(tracks.map((t) => [t.id, t]));
      for (const [artist, title, id] of STARTERS) {
        const track = byId.get(`it:${id}`);
        if (track?.preview && songKey(track) === songKey({ artist, title })) resolved.set(songKey(track), track);
      }
      warmed = true;
      console.log(`[daily] ${resolved.size} of ${STARTERS.length} songs ready to deal`);
    })
    .catch((err) => console.warn('[daily] could not load the songs to deal, will retry:', (err as Error).message))
    .finally(() => (warming = null));
  return warming;
}

/** The clip and artwork for a song. If Apple won't answer, the run still works without audio. */
export async function starterTrack(song: Starter): Promise<Track> {
  const [artist, title] = song;
  const key = songKey({ artist, title });
  await warmStarters();
  const hit = resolved.get(key);
  if (hit) return hit;
  if (provider === 'itunes') {
    try {
      const track = (await searchItunes(`${artist} ${title}`)).tracks.find((t) => songKey(t) === key);
      if (track) {
        resolved.set(key, track);
        return track;
      }
    } catch (err) {
      console.warn('[daily] no clip for the starter:', (err as Error).message);
    }
  }
  return plainStarter(song);
}
