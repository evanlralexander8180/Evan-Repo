import { cleanTitle, creditName, RULES, wordsIn } from '../shared/rules';
import type { FeedEntry, Track } from '../shared/types';

export interface Hit {
  kind: 'hit';
  prev: Track;
  next: Track;
  points: number;
  headline: string;
  line: string;
  /** a sample landed, the biggest thing that can happen */
  cousins: boolean;
  quick: boolean;
  /** points from the clock, already counted in `points` */
  time: number;
}
export interface Miss {
  kind: 'miss';
  who?: string;
  reason: string;
}
export type Moment = Hit | Miss;

const q = (title: string) => `“${cleanTitle(title)}”`;
const credit = (name: string, ...songs: Track[]) => songs.map((s) => creditName(s, name)).find(Boolean) ?? name;

/** “Playas” and “Players” match, so show how each title writes it. */
function sayWord(word: string, prev: Track, next: Track): string {
  const a = wordsIn(prev.title).get(word) ?? word;
  const b = wordsIn(next.title).get(word) ?? word;
  return a === b ? `Both say “${b}”` : `“${a}” meets “${b}”`;
}

/** Say how two songs connect, in words. The biggest link leads. */
export function describe(prev: Track, next: Track, f: Pick<FeedEntry, 'breakdown'>): { headline: string; line: string } {
  const by = (kind: string) => f.breakdown.find((b) => b.link?.kind === kind);
  const word = by('title')?.link?.value;
  const artist = by('artist')?.link?.value;
  const group = by('group')?.link?.value;
  const sample = by('sample');
  if (sample?.sample) {
    const { kind, by: who, record } = sample.sample;
    const [flip, original] = who === 'prev' ? [prev, next] : [next, prev];
    const line =
      kind === 'direct' ? `${q(flip.title)} samples ${q(original.title)}`
      : kind === 'shared' && record ? `Both sample ${q(record.title)}`
      : kind === 'shared' ? `Same sample. Play the original for +${RULES.sampleBonus.direct}.`
      : `Linked by a ${credit(sample.link!.value, next, prev)} sample`;
    return { headline: 'They’re cousins.', line };
  }
  const family = group?.split(' / ').map((n) => credit(n, next, prev)).join(' and ');
  if (word) return { headline: sayWord(word, prev, next), line: artist ? `And both by ${credit(artist, next, prev)}` : family ? `And it’s family: ${family}` : '' };
  if (artist) return { headline: 'Same artist', line: credit(artist, next, prev) };
  return { headline: 'Same family', line: family ?? '' };
}

/** The moment for the newest move, if a player just made one. `fresh` is what the feed gained. */
export function momentOf(feed: FeedEntry[], fresh: FeedEntry[], name?: (f: FeedEntry) => string): Moment | null {
  const f = fresh.find((e) => !e.free);
  if (!f) return null;
  if (f.kind === 'miss') return { kind: 'miss', reason: f.reason ?? '', who: name?.(f) };
  const prev = before(feed, f);
  if (!prev) return null;
  return {
    kind: 'hit',
    prev,
    next: f.track!,
    points: f.points,
    ...describe(prev, f.track!, f),
    cousins: f.breakdown.some((b) => b.sample),
    quick: f.breakdown.some((b) => b.label === 'Quick draw'),
    time: f.breakdown.find((b) => b.time)?.pts ?? 0,
  };
}

/** The song that was on when this move was made. */
export function before(feed: FeedEntry[], f: FeedEntry): Track | undefined {
  return feed.slice(0, feed.indexOf(f)).filter((e) => e.kind === 'play').at(-1)?.track;
}

/** What to hear before the song that just scored: the original first, then the flip. Empty unless a sample landed. */
export function leadIn(feed: FeedEntry[]): { songs: Track[]; record?: string } {
  const f = feed.at(-1);
  const s = f?.breakdown.find((b) => b.sample)?.sample;
  const prev = f && before(feed, f);
  if (!f || !s || !prev) return { songs: [] };
  if (s.kind === 'shared' && s.record) return { songs: [], record: `${cleanTitle(s.record.title)} by ${s.record.artist}` };
  if (s.kind !== 'direct') return { songs: [] };
  return { songs: s.by === 'prev' ? [f.track!, prev] : [prev] };
}
