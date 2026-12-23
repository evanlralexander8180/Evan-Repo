import { expandNicknames, namesArtist, songKey } from './rules';
import type { SearchResult, Track } from './types';

/**
 * Apple's public iTunes Search API. Runs in the browser and on the server.
 *
 * Apple allows roughly 20 calls a minute per IP address and answers 403 past that,
 * sometimes sooner. So each player's browser searches for itself, and refused calls are retried.
 */
interface ItunesResult {
  kind?: string;
  trackId: number;
  trackName: string;
  artistName: string;
  collectionName?: string;
  artworkUrl100?: string;
  previewUrl?: string;
}

function toTrack(r: ItunesResult): Track {
  return {
    id: `it:${r.trackId}`,
    title: r.trackName,
    artist: r.artistName,
    album: r.collectionName,
    artwork: r.artworkUrl100?.replace('100x100', '300x300'),
    preview: r.previewUrl,
  };
}

async function call(path: string, attempts = 4): Promise<Track[]> {
  for (let i = 1; ; i++) {
    const res = await fetch(`https://itunes.apple.com/${path}`, { signal: AbortSignal.timeout(6000) });
    if (res.ok) {
      const body = (await res.json()) as { results: ItunesResult[] };
      return body.results.filter((r) => r.kind === 'song' && r.trackId && r.trackName && r.artistName).map(toTrack);
    }
    if (i >= attempts || (res.status !== 403 && res.status !== 429 && res.status < 500)) {
      throw new Error(`iTunes ${res.status}`);
    }
    await new Promise((done) => setTimeout(done, 250 * i));
  }
}

const cache = new Map<string, { at: number; tracks: Track[] }>();
const CACHE_MS = 10 * 60 * 1000;
const MAX_RESULTS = 12;

/** Only show songs by an artist the player actually named. */
export function gate(query: string, tracks: Track[], source: SearchResult['source']): SearchResult {
  const allowed = tracks.filter((t) => namesArtist(query, t));
  return { tracks: allowed.slice(0, MAX_RESULTS), source, needArtist: tracks.length > 0 && allowed.length === 0 };
}

export async function searchItunes(raw: string): Promise<SearchResult> {
  const q = expandNicknames(raw.slice(0, 80));
  if (!q) return { tracks: [], source: 'itunes', needArtist: false };
  let hit = cache.get(q);
  if (!hit || Date.now() - hit.at > CACHE_MS) {
    const found = await call(`search?media=music&entity=song&limit=40&term=${encodeURIComponent(q)}`);
    // Collapse duplicate releases of the same song.
    const bySong = new Map<string, Track>();
    for (const t of found) if (!bySong.has(songKey(t))) bySong.set(songKey(t), t);
    hit = { at: Date.now(), tracks: [...bySong.values()] };
    if (cache.size > 2000) cache.clear();
    cache.set(q, hit);
  }
  return gate(q, hit.tracks, 'itunes');
}

export async function lookupItunes(trackId: string): Promise<Track | null> {
  return (await call(`lookup?id=${trackId}`))[0] ?? null;
}
