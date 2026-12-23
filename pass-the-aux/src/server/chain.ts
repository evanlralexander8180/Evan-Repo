import { RULES, evaluate, score, songKey } from '../shared/rules';
import type { Graphs, Score } from '../shared/rules';
import type { BlockedLink, Link, Track } from '../shared/types';

export type Attempt = { ok: true; score: Score } | { ok: false; reason: string };

const idOf = (l: Link) => `${l.kind}|${l.value}`;

/**
 * The run of connected songs. Battles and solo runs share these rules.
 *
 * Artists and words can score back to back up to RULES.maxInARow times, then rest for RULES.restTurns
 * turns. Group links and samples work once per match.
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
