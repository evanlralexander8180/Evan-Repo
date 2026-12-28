import { RULES, evaluate, score, songKey } from '../shared/rules';
import type { Graphs, Score } from '../shared/rules';
import type { BlockedLink, FeedEntry, Link, Track } from '../shared/types';

export type Attempt = { ok: true; score: Score } | { ok: false; reason: string };

const idOf = (l: Link) => `${l.kind}|${l.value}`;

/**
 * The run of connected songs. Battles and solo runs share these rules.
 *
 * Artists and words can score back to back up to RULES.maxInARow times, then rest for RULES.restTurns
 * turns. Group links and samples work once per match, except that after two songs score for sharing a sample,
 * the original can still score once.
 */
export class Chain {
  current: Track | null = null;
  private used = new Set<string>();
  /** turns finished so far, by anyone, hit or miss */
  private turns = 0;
  /** how many connections in a row each artist or word has scored, up to the latest one */
  private streaks = new Map<string, number>();
  /** `until` is the turn count at which the link opens up again, null for never */
  private closed: { link: Link; until: number | null }[] = [];

  constructor(private graphs: Graphs) {}

  played(track: Track): boolean {
    return this.used.has(songKey(track));
  }

  /** Links that can't score right now. */
  blocked(): BlockedLink[] {
    return this.closed
      .filter((c) => c.until === null || c.until > this.turns)
      .map((c) => ({ ...c.link, turnsLeft: c.until === null ? null : c.until - this.turns }));
  }

  /** What players see of `blocked`. A sample whose original can still score goes unnamed. */
  blockedView(): BlockedLink[] {
    return this.blocked().map((l, i) => (l.cousins ? { ...l, value: `cousins ${i}` } : l));
  }

  /** What players see of the feed mid-game. Naming a shared sample would hand the next player the original. */
  feedView(feed: FeedEntry[]): FeedEntry[] {
    const secret = new Set(this.closed.filter((c) => c.link.cousins).map((c) => c.link.value));
    if (!secret.size) return feed;
    return feed.map((f) => ({
      ...f,
      breakdown: f.breakdown.map((b) =>
        b.link?.cousins && secret.has(b.link.value)
          ? { label: 'Same sample', pts: b.pts, link: { kind: 'sample' as const, value: 'cousins', cousins: true as const }, sample: { kind: 'shared' as const } }
          : b,
      ),
    }));
  }

  /** A player puts a song down with no connection needed: an opener or a free pick. That ends any streak. */
  open(track: Track): void {
    this.deal(track);
    this.turns += 1;
  }

  /** The game puts a song down. Same as `open`, but nobody took a turn. */
  deal(track: Track): void {
    this.streaks.clear();
    this.place(track);
  }

  /** Try to connect a song to the current one. A failed try changes nothing. */
  connect(track: Track, elapsedSeconds: number): Attempt {
    if (!this.current) throw new Error('nothing to connect to');
    const ev = evaluate(this.current, track, this.blocked(), this.graphs);
    const s = score(ev, elapsedSeconds);
    if (!s) return { ok: false, reason: ev.blocked ? `Off limits: ${ev.blocked}` : 'No connection' };
    const streaks = new Map<string, number>();
    this.place(track);
    this.turns += 1;
    for (const link of s.links) {
      if (link.kind === 'group' || link.kind === 'sample') {
        this.closed = this.closed.filter((c) => idOf(c.link) !== idOf(link)); // the original closes what its cousins left open
        this.closed.push({ link, until: null });
        continue;
      }
      const run = (this.streaks.get(idOf(link)) ?? 0) + 1;
      if (run >= RULES.maxInARow) this.closed.push({ link, until: this.turns + RULES.restTurns });
      else streaks.set(idOf(link), run);
    }
    this.streaks = streaks;
    return { ok: true, score: s };
  }

  /** A turn went by with no song played: a strike. */
  pass(): void {
    this.turns += 1;
  }

  private place(track: Track): void {
    this.used.add(songKey(track));
    this.current = track;
  }
}
