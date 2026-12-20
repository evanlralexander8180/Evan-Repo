import type { Breakdown, SampleKind, Track } from './types';

export const RULES = {
  turnSeconds: 40,
  turnsPerPlayer: 10,
  maxStrikes: 3,
  speedBonusSeconds: 10,
  voteSeconds: 15,
  points: { artist: 1, title: 2, speed: 1 },
  sampleBonus: { artist: 3, shared: 4, direct: 5 } as Record<SampleKind, number>,
};

export const SAMPLE_LABEL: Record<SampleKind, string> = {
  direct: 'Direct sample',
  shared: 'Shared sample source',
  artist: 'Sample artist',
};

/* ---------- text normalizing ---------- */

export function norm(s: string): string {
  return s
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/&/g, ' and ')
    .replace(/['’`.]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

export function normArtist(s: string): string {
  return norm(s).replace(/^the /, '');
}

/** Groups whose names contain a separator and must not be split into "members". */
const WHOLE_NAMES = new Set(
  [
    'Earth, Wind & Fire',
    'Simon & Garfunkel',
    'Hall & Oates',
    'Daryl Hall & John Oates',
    'Brooks & Dunn',
    'Mumford & Sons',
    'Crosby, Stills & Nash',
    'Crosby, Stills, Nash & Young',
    'Blood, Sweat & Tears',
    'Emerson, Lake & Palmer',
    'Sam & Dave',
    'Ashford & Simpson',
    'Eric B. & Rakim',
    'Dan + Shay',
    'She & Him',
    'Captain & Tennille',
    'Ike & Tina Turner',
    'Peaches & Herb',
    'Tones and I',
    'Rob Base & DJ E-Z Rock',
    'Bell Biv DeVoe',
    'Mary Mary',
    'Florida Georgia Line',
  ].map(normArtist),
);

const SEPARATORS = /\s*(?:,|&|\+|\bfeat\.?(?=\s)|\bft\.?(?=\s)|\bfeaturing\b|\bvs\.?(?=\s))\s*/i;

function splitNames(raw: string): string[] {
  const whole = normArtist(raw);
  if (!whole) return [];
  if (WHOLE_NAMES.has(whole)) return [whole];
  const out = new Set<string>();
  // "Kool & The Gang", "Tyler, The Creator": the part after the separator belongs to the name.
  const theBand = raw.match(/^(.+?)\s*(?:,|&|\+)\s*the\s/i);
  if (theBand && !SEPARATORS.test(theBand[1])) {
    out.add(whole);
    out.add(normArtist(theBand[1]));
    return [...out];
  }
  for (const part of raw.split(SEPARATORS)) {
    const n = normArtist(part);
    if (n) out.add(n);
  }
  return [...out];
}

const FEAT_IN_TITLE = /[([]\s*(?:feat\.?|ft\.?|featuring|with)\s+([^)\]]+)[)\]]/gi;

/** Every credited artist on a track, lead and featured, normalized. */
export function trackArtists(t: Pick<Track, 'artist' | 'title'>): string[] {
  const out = new Set(splitNames(t.artist));
  for (const m of t.title.matchAll(FEAT_IN_TITLE)) {
    for (const n of splitNames(m[1])) out.add(n);
  }
  return [...out];
}

const VERSION_SUFFIX =
  /\s+-\s+[^-]*\b(remaster(ed)?|version|edit|mix|remix|live|mono|stereo|single|bonus|deluxe|explicit|clean|acoustic|instrumental|from)\b.*$/i;

export function cleanTitle(title: string): string {
  return title
    .replace(/\([^)]*\)|\[[^\]]*\]/g, ' ')
    .replace(VERSION_SUFFIX, '')
    .replace(/\s+/g, ' ')
    .trim();
}

const STOPWORDS = new Set(
  (
    'a an and the or of to in on at for with by from is it its im i me my you your u ur we us our be am are was ' +
    'that this these those so but if as do dont does no not oh yeah ya la na da feat ft pt part vol intro outro ' +
    'interlude skit el de y en'
  ).split(' '),
);

function stem(w: string): string {
  if (w.length > 3 && w.endsWith('s') && !w.endsWith('ss')) return w.slice(0, -1);
  return w;
}

/** The words in a title that count for a title link. */
export function titleWords(title: string): string[] {
  const cleaned = cleanTitle(title).replace(/in['’](?=\s|$)/gi, 'ing');
  const out = new Set<string>();
  for (const w of norm(cleaned).split(' ')) {
    if (!w || STOPWORDS.has(w)) continue;
    if (w.length === 1 && !/\d/.test(w)) continue;
    out.add(stem(w));
  }
  return [...out];
}

/** Identity used for the no-repeats rule: different releases of one song are the same song. */
export function songKey(t: Pick<Track, 'artist' | 'title'>): string {
  return `${trackArtists({ artist: t.artist, title: '' })[0] ?? ''}|${norm(cleanTitle(t.title))}`;
}

/* ---------- sample graph ---------- */

/** [sampling artist, sampling title, source artist, source title] */
export type SampleRow = [string, string, string, string];

interface SongRef {
  artists: string[];
  title: string;
}

function ref(artist: string, title: string): SongRef {
  return { artists: trackArtists({ artist, title }), title: norm(cleanTitle(title)) };
}

function overlap(a: string[], b: string[]): boolean {
  return a.some((x) => b.includes(x));
}

function isSong(r: SongRef, t: SongRef): boolean {
  return r.title === t.title && overlap(r.artists, t.artists);
}

export class SampleGraph {
  private byTitle = new Map<string, { song: SongRef; source: SongRef }[]>();

  constructor(rows: SampleRow[]) {
    for (const [a, t, sa, st] of rows) {
      const entry = { song: ref(a, t), source: ref(sa, st) };
      const list = this.byTitle.get(entry.song.title) ?? [];
      list.push(entry);
      this.byTitle.set(entry.song.title, list);
    }
  }

  private sourcesOf(t: SongRef): SongRef[] {
    return (this.byTitle.get(t.title) ?? []).filter((e) => isSong(e.song, t)).map((e) => e.source);
  }

  /** The strongest verified sample link between two tracks, if any. */
  link(a: Track, b: Track): SampleKind | null {
    const ra = ref(a.artist, a.title);
    const rb = ref(b.artist, b.title);
    const sa = this.sourcesOf(ra);
    const sb = this.sourcesOf(rb);
    if (sa.some((s) => isSong(s, rb)) || sb.some((s) => isSong(s, ra))) return 'direct';
    if (sa.some((x) => sb.some((y) => isSong(x, y)))) return 'shared';
    if (sa.some((s) => overlap(s.artists, rb.artists)) || sb.some((s) => overlap(s.artists, ra.artists))) {
      return 'artist';
    }
    return null;
  }
}

/* ---------- linking and scoring ---------- */

/** The base link the previous turn rode on. You can't ride the same one twice in a row. */
export type LastLink = { kind: 'artist' | 'title'; value: string } | null;

export interface Evaluation {
  artists: string[];
  words: string[];
  sample: SampleKind | null;
  /** a link existed but was blocked by the no-repeat-link rule */
  blocked: string | null;
}

export function evaluate(prev: Track, next: Track, last: LastLink, graph: SampleGraph): Evaluation {
  const pa = trackArtists(prev);
  const pw = titleWords(prev.title);
  let artists = trackArtists(next).filter((a) => pa.includes(a));
  let words = titleWords(next.title).filter((w) => pw.includes(w));
  let blocked: string | null = null;
  if (last?.kind === 'artist' && artists.includes(last.value)) {
    artists = artists.filter((a) => a !== last.value);
    blocked = `artist "${last.value}"`;
  }
  if (last?.kind === 'title' && words.includes(last.value)) {
    words = words.filter((w) => w !== last.value);
    blocked = `word "${last.value}"`;
  }
  return { artists, words, sample: graph.link(prev, next), blocked };
}

export interface Score {
  points: number;
  breakdown: Breakdown[];
  lastLink: LastLink;
}

/** Returns null when there is no valid connection at all. */
export function score(ev: Evaluation, elapsedSeconds: number, approvedClaim: SampleKind | null = null): Score | null {
  const sample = ev.sample ?? approvedClaim;
  if (!ev.artists.length && !ev.words.length && !sample) return null;
  const breakdown: Breakdown[] = [];
  if (ev.words.length) breakdown.push({ label: `Title word "${ev.words[0]}"`, pts: RULES.points.title });
  if (ev.artists.length) breakdown.push({ label: `Same artist: ${ev.artists[0]}`, pts: RULES.points.artist });
  if (sample) {
    breakdown.push({
      label: SAMPLE_LABEL[sample] + (ev.sample ? '' : ' (voted in)'),
      pts: RULES.sampleBonus[sample],
    });
  }
  if (elapsedSeconds <= RULES.speedBonusSeconds) breakdown.push({ label: 'Quick draw', pts: RULES.points.speed });
  const lastLink: LastLink = ev.words.length
    ? { kind: 'title', value: ev.words[0] }
    : ev.artists.length
      ? { kind: 'artist', value: ev.artists[0] }
      : null;
  return { points: breakdown.reduce((n, b) => n + b.pts, 0), breakdown, lastLink };
}

/** Standard Elo, K=32. result is 1 for a win by A, 0 for a loss, 0.5 for a draw. */
export function elo(ra: number, rb: number, result: number): [number, number] {
  const expected = 1 / (1 + 10 ** ((rb - ra) / 400));
  const delta = Math.round(32 * (result - expected));
  return [delta, 0 - delta];
}
