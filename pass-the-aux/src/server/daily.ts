import { STARTERS } from '../../data/starters';
import { searchItunes } from '../shared/itunes';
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
export function starterFor(day: string): [string, string] {
  const n = Math.floor(Date.parse(`${day}T00:00:00Z`) / 86_400_000);
  return STARTERS[n % STARTERS.length];
}

/** How far apart in the list the songs of one daily run sit, so a strike never gives away tomorrow's song. */
const STEP = 13;

/** The songs a run deals, in order: the opener, then a new one after each strike. */
export function dealer(day: string | null): (n: number) => [string, string] {
  if (day) {
    const first = STARTERS.indexOf(starterFor(day));
    return (n) => STARTERS[(first + n * STEP) % STARTERS.length];
  }
  const shuffled = STARTERS.map((song) => ({ song, at: Math.random() })).sort((a, b) => a.at - b.at);
  return (n) => shuffled[n % shuffled.length].song;
}

const resolved = new Map<string, Track>();

/** A starter before its clip and artwork are looked up. */
export function plainStarter([artist, title]: [string, string]): Track {
  return { id: `starter:${songKey({ artist, title })}`, artist, title };
}

/** Look up the clip and artwork. If Apple won't answer, the run still works without audio. */
export async function starterTrack([artist, title]: [string, string]): Promise<Track> {
  const key = songKey({ artist, title });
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
  return plainStarter([artist, title]);
}
