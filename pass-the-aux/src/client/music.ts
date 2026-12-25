import { lookupMany, searchItunes } from '../shared/itunes';
import { cleanTitle, sampleTitle, trackArtists } from '../shared/rules';
import type { SearchResult, Track } from '../shared/types';
import { api } from './net';

let provider: Promise<string> | null = null;

/** Search Apple from this browser. If that fails, ask our server, which has its own fallback. */
export async function search(q: string): Promise<SearchResult> {
  provider ??= api<{ music: string }>('/api/health').then((h) => h.music).catch(() => 'itunes');
  if ((await provider) === 'itunes') {
    try {
      return await searchItunes(q);
    } catch {
      // blocked or rate limited here
    }
  }
  return api<SearchResult>(`/api/search?q=${encodeURIComponent(q)}`);
}

const clips = new Map<string, Promise<Track | null>>();

/** Find the clip for a record named "Title by Artist". Null when Apple doesn't have it. */
export function findRecord(name: string): Promise<Track | null> {
  let found = clips.get(name);
  if (!found) {
    const [title, artist] = splitRecord(name);
    const same = (t: Track) =>
      sampleTitle(t.title) === sampleTitle(title) && trackArtists(t).some((a) => trackArtists({ artist, title: '' }).includes(a));
    found = search(`${cleanTitle(title)} ${artist}`).then(
      (r) => r.tracks.find((t) => t.preview && same(t)) ?? null,
      () => null,
    );
    clips.set(name, found);
    // A search that came back empty may just have been refused, so let the next tap try again.
    void found.then((t) => t || clips.delete(name));
  }
  return found;
}

export function splitRecord(name: string): [title: string, artist: string] {
  const at = name.lastIndexOf(' by ');
  return at < 0 ? [name, ''] : [name.slice(0, at), name.slice(at + 4)];
}

/** Artwork and clips for songs whose Apple ids we know. They come back as they went in if Apple can't be reached. */
export async function fill(songs: Track[]): Promise<Track[]> {
  const found = await lookupMany(songs.map((s) => Number(s.id.replace('it:', '')))).catch(() => []);
  return songs.map((s) => {
    const full = found.find((f) => f.id === s.id);
    return full ? { ...s, artwork: full.artwork, preview: full.preview } : s;
  });
}
