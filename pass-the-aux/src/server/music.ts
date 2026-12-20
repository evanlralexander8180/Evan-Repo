import { DEMO_EXTRAS, SAMPLES } from '../../data/samples';
import { norm, songKey } from '../shared/rules';
import type { Track } from '../shared/types';

/**
 * Song search and lookup.
 * MUSIC_PROVIDER=itunes (default): Apple's public iTunes Search API, 30-second previews, no key.
 * MUSIC_PROVIDER=seed: the built-in demo catalog, no network, no audio.
 * If iTunes can't be reached the search falls back to the demo catalog and says so.
 */
const provider = process.env.MUSIC_PROVIDER === 'seed' ? 'seed' : 'itunes';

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

function seedSearch(q: string): Track[] {
  const tokens = norm(q).split(' ').filter(Boolean);
  if (!tokens.length) return [];
  return seedTracks.filter((t) => tokens.every((tok) => norm(`${t.artist} ${t.title}`).includes(tok))).slice(0, 12);
}

/* ---------- iTunes ---------- */

const known = new Map<string, Track>(seedTracks.map((t) => [t.id, t]));
const searchCache = new Map<string, { at: number; tracks: Track[] }>();
const CACHE_MS = 10 * 60 * 1000;

interface ItunesResult {
  kind?: string;
  trackId: number;
  trackName: string;
  artistName: string;
  collectionName?: string;
  artworkUrl100?: string;
  previewUrl?: string;
}

function fromItunes(r: ItunesResult): Track {
  return {
    id: `it:${r.trackId}`,
    title: r.trackName,
    artist: r.artistName,
    album: r.collectionName,
    artwork: r.artworkUrl100?.replace('100x100', '300x300'),
    preview: r.previewUrl,
  };
}

async function itunes(path: string): Promise<ItunesResult[]> {
  const res = await fetch(`https://itunes.apple.com/${path}`, { signal: AbortSignal.timeout(6000) });
  if (!res.ok) throw new Error(`iTunes ${res.status}`);
  const body = (await res.json()) as { results: ItunesResult[] };
  return body.results.filter((r) => r.kind === 'song' && r.trackId && r.trackName && r.artistName);
}

function remember(tracks: Track[]): void {
  if (known.size > 20000) {
    for (const id of known.keys()) {
      if (!id.startsWith('seed:')) known.delete(id);
      if (known.size < 10000) break;
    }
  }
  for (const t of tracks) known.set(t.id, t);
}

export async function searchTracks(q: string): Promise<{ tracks: Track[]; source: 'itunes' | 'demo' }> {
  q = q.trim().slice(0, 80);
  if (!q) return { tracks: [], source: provider === 'seed' ? 'demo' : 'itunes' };
  if (provider === 'seed') return { tracks: seedSearch(q), source: 'demo' };
  const key = q.toLowerCase();
  const hit = searchCache.get(key);
  if (hit && Date.now() - hit.at < CACHE_MS) return { tracks: hit.tracks, source: 'itunes' };
  try {
    const results = await itunes(`search?media=music&entity=song&limit=15&term=${encodeURIComponent(q)}`);
    // Collapse duplicate releases of the same song.
    const seen = new Set<string>();
    const tracks = results.map(fromItunes).filter((t) => {
      const k = songKey(t);
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
    if (searchCache.size > 2000) searchCache.clear();
    searchCache.set(key, { at: Date.now(), tracks });
    remember(tracks);
    return { tracks, source: 'itunes' };
  } catch (err) {
    console.warn('[music] iTunes search failed, using demo catalog:', (err as Error).message);
    return { tracks: seedSearch(q), source: 'demo' };
  }
}

/** Resolve a track id the client sent. The server never trusts track details from the client. */
export async function getTrack(id: string): Promise<Track | null> {
  const hit = known.get(id);
  if (hit) return hit;
  const m = /^it:(\d+)$/.exec(id);
  if (!m || provider === 'seed') return null;
  try {
    const [r] = await itunes(`lookup?id=${m[1]}`);
    if (!r) return null;
    const t = fromItunes(r);
    remember([t]);
    return t;
  } catch {
    return null;
  }
}
