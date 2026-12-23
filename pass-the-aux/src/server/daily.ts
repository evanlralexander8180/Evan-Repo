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

export function randomStarter(): [string, string] {
  return STARTERS[Math.floor(Math.random() * STARTERS.length)];
}

const resolved = new Map<string, Track>();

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
  return { id: `starter:${key}`, artist, title };
}
