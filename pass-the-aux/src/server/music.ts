import { DEMO_EXTRAS, SAMPLES } from '../../data/samples';
import { gate, lookupItunes, searchItunes } from '../shared/itunes';
import { expandNicknames, norm, songKey } from '../shared/rules';
import type { SearchResult, Track } from '../shared/types';

/**
 * Song search and lookup.
 * MUSIC_PROVIDER=itunes (default): Apple's public iTunes Search API, 30-second previews, no key.
 * Players normally search straight from the browser. This is the backup, plus the lookup of each played song.
 * MUSIC_PROVIDER=seed: the built-in demo catalog, no network, no audio.
 */
export const provider = process.env.MUSIC_PROVIDER === 'seed' ? 'seed' : 'itunes';

/* ---------- demo catalog ---------- */

const seedTracks: Track[] = [];
{
  const seen = new Set<string>();
  const add = (artist: string, title: string) => {
    const key = songKey({ artist, title });
    if (seen.has(key)) return;
    seen.add(key);
    seedTracks.push({ id: `seed:${seedTracks.length + 1}`, artist, title });
  };
  for (const [a, t, sa, st] of SAMPLES) {
    add(a, t);
    add(sa, st);
  }
  for (const [a, t] of DEMO_EXTRAS) add(a, t);
}

function seedSearch(raw: string): SearchResult {
  const q = expandNicknames(raw.slice(0, 80));
  const tokens = q.split(' ').filter(Boolean);
  const found = tokens.length
    ? seedTracks.filter((t) => tokens.every((tok) => norm(`${t.artist} ${t.title}`).includes(tok)))
    : [];
  return gate(q, found, 'demo');
}

export async function searchTracks(q: string): Promise<SearchResult> {
  if (provider === 'seed') return seedSearch(q);
  try {
    return await searchItunes(q);
  } catch (err) {
    console.warn('[music] iTunes search failed, using demo catalog:', (err as Error).message);
    return seedSearch(q);
  }
}

/* ---------- lookup ---------- */

const known = new Map<string, Track>(seedTracks.map((t) => [t.id, t]));
const pending = new Map<string, Promise<Track | null>>();

/** Resolve a track id the client sent. The server never trusts track details from the client. */
export async function getTrack(id: string): Promise<Track | null> {
  const hit = known.get(id);
  if (hit) return hit;
  const m = /^it:(\d{1,15})$/.exec(id);
  if (!m || provider === 'seed') return null;
  let job = pending.get(id);
  if (!job) {
    job = lookupItunes(m[1])
      .then((t) => {
        if (t) {
          if (known.size > 20000) for (const k of known.keys()) if (!k.startsWith('seed:')) known.delete(k);
          known.set(id, t);
        }
        return t;
      })
      .catch((err) => {
        console.warn('[music] iTunes lookup failed:', (err as Error).message);
        return null;
      })
      .finally(() => pending.delete(id));
    pending.set(id, job);
  }
  return job;
}
