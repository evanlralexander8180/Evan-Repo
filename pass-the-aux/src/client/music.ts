import { searchItunes } from '../shared/itunes';
import type { SearchResult } from '../shared/types';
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
