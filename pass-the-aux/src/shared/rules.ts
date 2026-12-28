import { insideParens, outsideParens, plainSpelling, wordKey } from './spelling';
import type { BlockedLink, Breakdown, FeedEntry, Link, SampleInfo, SampleKind, Track } from './types';

export const RULES = {
  turnSeconds: 60,
  /** turns each side gets in a battle. A team shares them. */
  turnsPerSide: 10,
  /** most players on one team */
  teamMax: 4,
  maxStrikes: 5,
  /** times one artist or title word can score back to back before it has to rest */
  maxInARow: 2,
  /** turns it rests, counting both players */
  restTurns: 3,
  /** one point for each full stretch of this many seconds left on the clock */
  secondsPerPoint: 10,
  speedBonusSeconds: 10,
  /** links that complete a solo run */
  soloLinks: 10,
  points: { artist: 1, title: 2, speed: 1 },
  sampleBonus: { artist: 3, shared: 7, direct: 8 } as Record<SampleKind, number>,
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

/** Acts credited two ways that the general matching can't see are the same. */
const SAME_ACT: Record<string, string> = {
  'jackson five': 'jackson 5', 'underground kingz': 'ugk', 'evelyn champagne king': 'evelyn king', 'soul to soul': 'soul ii soul',
  'nyc peech boys': 'peech boys', kylie: 'kylie minogue',
};

export function normArtist(s: string): string {
  const name = norm(s).replace(/^the /, '');
  return SAME_ACT[name] ?? name;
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

function splitNames(credit: string): string[] {
  // "¥$" is Kanye West and Ty Dolla $ign. It has no letters in it, so on its own it would come out blank.
  const raw = credit.trim() === '¥$' ? 'Kanye West, Ty Dolla $ign' : credit;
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

/** A normalized artist name the way the song's credits write it: "beyonce" becomes "Beyoncé". */
export function creditName(t: Pick<Track, 'artist' | 'title'>, name: string): string | null {
  const credits = [t.artist, ...[...t.title.matchAll(FEAT_IN_TITLE)].map((m) => m[1])];
  return credits.flatMap((c) => [c, ...c.split(SEPARATORS)]).find((c) => normArtist(c) === name)?.trim() ?? null;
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
    'that this these those so but if as do dont does no not oh yeah ya la na da feat ft el de y en'
  ).split(' '),
);

const isFiller = (w: string): boolean => STOPWORDS.has(w) || STOPWORDS.has(plainSpelling(w));

/** Every word in a title that counts for a title link: the form it's matched in, and the way the title writes it. */
export function wordsIn(title: string): Map<string, string> {
  const whole = `${outsideParens(cleanTitle(title))} ${insideParens(title, norm, isFiller)}`.replace(/in['’](?=\s|$)/gi, 'ing');
  const out = new Map<string, string>();
  for (const w of norm(whole).split(' ')) {
    if (!w || isFiller(w)) continue;
    if (w.length === 1 && !/\d/.test(w)) continue;
    const key = wordKey(w);
    if (!out.has(key)) out.set(key, w);
  }
  return out;
}

/** The words in a title that count for a title link, in the form they're matched in. */
export const titleWords = (title: string): string[] => [...wordsIn(title).keys()];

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
  /** as credited, for people to read */
  record: { title: string; artist: string };
}

export interface SampleLink extends SampleInfo {
  /** the sampled record, or the sampled artist */
  value: string;
}

/**
 * The title used to match sample data. A remix often has its own samples, so it is kept apart from
 * the original. "Parts 1 & 2" endings are dropped, since streaming services usually leave them off.
 */
export function sampleTitle(title: string): string {
  const base = norm(cleanTitle(title)).replace(/ (parts?|pts?) ([0-9]+|i+)( (and )?([0-9]+|i+))*$/, '');
  return /\b(re-?mix|megamix|bootleg|mash-?up)\b/i.test(title) ? `${base} remix` : base;
}

function ref(artist: string, title: string): SongRef {
  return { artists: trackArtists({ artist, title }), title: sampleTitle(title), record: { title, artist } };
}

function overlap(a: string[], b: string[]): boolean {
  return a.some((x) => b.includes(x));
}

/**
 * Is this the same act under a longer or shorter credit? "Barry White" and "Barry White and His Orchestra" are.
 * The shorter one has to be at least two words, so "Prince" isn't "Prince Royce". Only used once the titles already match.
 */
function sameAct(a: string[], b: string[]): boolean {
  const longer = (x: string, y: string) => x.includes(' ') && y.startsWith(`${x} `);
  return a.some((x) => b.some((y) => longer(x, y) || longer(y, x)));
}

/** "Funkytown" and "Funky Town" are one title. */
const squash = (title: string) => title.replace(/ /g, '');

function isSong(r: SongRef, t: SongRef): boolean {
  return squash(r.title) === squash(t.title) && (overlap(r.artists, t.artists) || sameAct(r.artists, t.artists));
}

/** Documented samples only. If a sample isn't in the data, it doesn't exist as far as scoring goes. */
export class SampleGraph {
  private byTitle = new Map<string, { song: SongRef; source: SongRef; label: string }[]>();
  /** every sampled record, by title */
  private records = new Map<string, SongRef[]>();
  /** how many times each record has been sampled */
  private uses = new Map<string, number>();

  constructor(rows: Iterable<SampleRow>) {
    for (const [a, t, sa, st] of rows) {
      const entry = { song: ref(a, t), source: ref(sa, st), label: `${st} by ${sa}` };
      if (isSong(entry.source, entry.song)) continue; // another version of the same song, not a sample
      const known = this.records.get(squash(entry.source.title)) ?? this.records.set(squash(entry.source.title), []).get(squash(entry.source.title))!;
      if (!known.some((r) => isSong(r, entry.source))) known.push(entry.source);
      const source = this.recordName(entry.source);
      this.uses.set(source, (this.uses.get(source) ?? 0) + 1);
      const list = this.byTitle.get(squash(entry.song.title));
      if (list) list.push(entry);
      else this.byTitle.set(squash(entry.song.title), [entry]);
    }
  }

  /** One name per record, however it's credited, so a sample can't score twice in a match under two names. */
  private recordName(r: SongRef): string {
    const { title, artists } = this.records.get(squash(r.title))?.find((k) => isSong(k, r)) ?? r;
    return `${title} by ${artists[0]}`;
  }

  private sourcesOf(t: SongRef): SongRef[] {
    return (this.byTitle.get(squash(t.title)) ?? []).filter((e) => isSong(e.song, t)).map((e) => e.source);
  }

  /** The songs a track samples, written for people to read, most sampled source first. */
  sampledIn(t: Pick<Track, 'artist' | 'title'>): string[] {
    const song = ref(t.artist, t.title);
    const hits = (this.byTitle.get(squash(song.title)) ?? []).filter((e) => isSong(e.song, song));
    const labels = new Map(hits.map((e) => [this.recordName(e.source), e.label]));
    return [...labels].sort(([a], [b]) => this.uses.get(b)! - this.uses.get(a)!).map(([, label]) => label);
  }

  /** Every sample link from track `a` to the next one, `b`, strongest first. */
  links(a: Pick<Track, 'artist' | 'title'>, b: Pick<Track, 'artist' | 'title'>): SampleLink[] {
    const ra = ref(a.artist, a.title);
    const rb = ref(b.artist, b.title);
    const sa = this.sourcesOf(ra);
    const sb = this.sourcesOf(rb);
    const out: SampleLink[] = [];
    if (sa.some((s) => isSong(s, rb))) out.push({ kind: 'direct', by: 'prev', value: this.recordName(rb) });
    if (sb.some((s) => isSong(s, ra))) out.push({ kind: 'direct', by: 'next', value: this.recordName(ra) });
    for (const x of sa) if (sb.some((y) => isSong(x, y))) out.push({ kind: 'shared', value: this.recordName(x), record: x.record });
    for (const [sources, other] of [[sa, rb], [sb, ra]] as const) {
      for (const s of sources) {
        const artist = s.artists.find((n) => other.artists.includes(n));
        if (artist) out.push({ kind: 'artist', value: artist });
      }
    }
    return out;
  }
}

/** Adds what each played song samples, for a game that is over. */
export function withSamples(feed: FeedEntry[], graph: SampleGraph): FeedEntry[] {
  return feed.map((f) => {
    const samples = f.kind === 'play' && f.track ? graph.sampledIn(f.track) : [];
    return samples.length ? { ...f, samples } : f;
  });
}

/* ---------- group membership ---------- */

/** [group, member, member, ...]. Past and present members both count. */
export type GroupRow = [string, ...string[]];

export class GroupGraph {
  private members = new Map<string, Set<string>>();

  constructor(rows: GroupRow[]) {
    for (const [group, ...members] of rows) {
      const key = normArtist(group);
      const set = this.members.get(key) ?? new Set<string>();
      members.forEach((m) => set.add(normArtist(m)));
      this.members.set(key, set);
    }
  }

  /** Is one of these artists a current or former member of the other? */
  linked(a: string, b: string): boolean {
    return !!this.members.get(a)?.has(b) || !!this.members.get(b)?.has(a);
  }
}

/* ---------- linking and scoring ---------- */

export interface Graphs {
  samples: SampleGraph;
  groups: GroupGraph;
}

export interface Evaluation {
  artists: string[];
  /** member and group pairs, in alphabetical order so both directions are the same link */
  groups: string[];
  words: string[];
  /** how the new song's title writes each of those words */
  say: Map<string, string>;
  sample: SampleLink | null;
  /** links that existed but are off limits right now */
  blocked: string | null;
}

export const LINK_NAME: Record<Link['kind'], string> = {
  artist: 'artist',
  group: 'group',
  title: 'word',
  sample: 'sample',
};

/** `closed` holds the links that can't score this turn, for either player. */
export function evaluate(prev: Track, next: Track, closed: BlockedLink[], graphs: Graphs): Evaluation {
  const pa = trackArtists(prev);
  const na = trackArtists(next);
  const pw = wordsIn(prev.title);
  const nw = wordsIn(next.title);
  const blocked = new Set<string>();
  const open = (kind: Link['kind'], value: string, original = false) => {
    const hit = closed.find((l) => l.kind === kind && l.value === value && !(l.cousins && original));
    if (hit?.cousins) blocked.add('two songs already scored off that sample'); // no names: the original can still score
    else if (hit) {
      const wait = hit.turnsLeft === null ? '' : ` for ${hit.turnsLeft} more turn${hit.turnsLeft === 1 ? '' : 's'}`;
      blocked.add(`${LINK_NAME[kind]} "${hit.say ?? value}"${wait}`);
    }
    return !hit;
  };
  const pairs = new Set<string>();
  for (const a of pa) {
    for (const b of na) {
      if (graphs.groups.linked(a, b)) pairs.add([a, b].sort().join(' / '));
    }
  }
  return {
    artists: na.filter((a) => pa.includes(a) && open('artist', a)),
    groups: [...pairs].filter((p) => open('group', p)),
    words: [...nw.keys()].filter((w) => pw.has(w) && open('title', w)),
    say: nw,
    sample: graphs.samples.links(prev, next).find((l) => open('sample', l.value, l.kind === 'direct')) ?? null,
    blocked: blocked.size ? [...blocked].join(', ') : null,
  };
}

export interface Score {
  points: number;
  breakdown: Breakdown[];
  links: Link[];
}

/** Whole seconds left on the clock, the same number the player sees. */
export const secondsLeft = (elapsedSeconds: number): number =>
  Math.min(RULES.turnSeconds, Math.max(0, Math.ceil(RULES.turnSeconds - elapsedSeconds)));

/** Seconds since the turn began. A pick sent before it began was meant for the last turn, so it's timed from when it's judged. */
export const secondsInto = (turnStart: number, at: number): number => ((at < turnStart ? Date.now() : at) - turnStart) / 1000;

/** Every song a player puts down earns a point for each full RULES.secondsPerPoint left on the clock, free picks included. */
export const timePoints = (elapsedSeconds: number): Breakdown[] => {
  const pts = Math.floor(secondsLeft(elapsedSeconds) / RULES.secondsPerPoint);
  return pts > 0 ? [{ label: 'Time left', pts, time: true }] : [];
};

/** Returns null when there is no valid connection at all. */
export function score(ev: Evaluation, elapsedSeconds: number): Score | null {
  const breakdown: Breakdown[] = [];
  const links: Link[] = [];
  const add = (link: Link, label: string, pts: number, sample?: SampleInfo) => {
    links.push(link);
    breakdown.push({ label, pts, link, ...(sample && { sample }) });
  };
  if (ev.words.length) {
    const value = ev.words[0];
    const say = ev.say.get(value) ?? value;
    add({ kind: 'title', value, ...(say !== value && { say }) }, `Title word "${say}"`, RULES.points.title);
  }
  // A group link is a kind of artist link, so a pick scores one or the other, never both.
  if (ev.artists.length) add({ kind: 'artist', value: ev.artists[0] }, `Same artist: ${ev.artists[0]}`, RULES.points.artist);
  else if (ev.groups.length) add({ kind: 'group', value: ev.groups[0] }, `Group member: ${ev.groups[0]}`, RULES.points.artist);
  if (ev.sample) {
    const { value, ...sample } = ev.sample;
    add({ kind: 'sample', value, ...(sample.kind === 'shared' && { cousins: true as const }) }, `${SAMPLE_LABEL[sample.kind]}: ${value}`, RULES.sampleBonus[sample.kind], sample);
  }
  if (!breakdown.length) return null;
  if (elapsedSeconds <= RULES.speedBonusSeconds) breakdown.push({ label: 'Quick draw', pts: RULES.points.speed });
  breakdown.push(...timePoints(elapsedSeconds));
  return { points: breakdown.reduce((n, b) => n + b.pts, 0), breakdown, links };
}

/* ---------- search ---------- */

/** What people actually type for artists whose credited name is different. */
const NICKNAMES: Record<string, string> = {
  biggie: 'the notorious big',
  'biggie smalls': 'the notorious big',
  tupac: '2pac',
  pac: '2pac',
  hov: 'jay z',
  jayz: 'jay z',
  ye: 'kanye west',
  yeezy: 'kanye west',
  weezy: 'lil wayne',
  bey: 'beyonce',
  mj: 'michael jackson',
  'slim shady': 'eminem',
};

export function expandNicknames(query: string): string {
  let q = ` ${norm(query)} `;
  for (const [nick, name] of Object.entries(NICKNAMES)) q = q.replace(` ${nick} `, ` ${name} `);
  return q.trim();
}

/** Standard Elo, K=32. result is 1 for a win by A, 0 for a loss, 0.5 for a draw. */
export function elo(ra: number, rb: number, result: number): [number, number] {
  const expected = 1 / (1 + 10 ** ((rb - ra) / 400));
  const delta = Math.round(32 * (result - expected));
  return [delta, 0 - delta];
}
