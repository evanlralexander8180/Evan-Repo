import { evaluate, score, songKey } from '../shared/rules';
import type { Graphs, Score } from '../shared/rules';
import type { Link, Track } from '../shared/types';

export type Attempt = { ok: true; score: Score } | { ok: false; reason: string };

/** The run of connected songs. Battles and solo runs share these rules. */
export class Chain {
  current: Track | null = null;
  /** Every link that has scored. Each one works once, for everybody. */
  burned: Link[] = [];
  private used = new Set<string>();

  constructor(private graphs: Graphs) {}

  played(track: Track): boolean {
    return this.used.has(songKey(track));
  }

  /** Put a song down with no connection needed: an opener or a free pick. */
  open(track: Track): void {
    this.used.add(songKey(track));
    this.current = track;
  }

  /** Try to connect a song to the current one. A failed try changes nothing. */
  connect(track: Track, elapsedSeconds: number): Attempt {
    if (!this.current) throw new Error('nothing to connect to');
    const ev = evaluate(this.current, track, this.burned, this.graphs);
    const s = score(ev, elapsedSeconds);
    if (!s) return { ok: false, reason: ev.blocked ? `Already burned: ${ev.blocked}` : 'No connection' };
    this.burned.push(...s.links);
    this.open(track);
    return { ok: true, score: s };
  }
}
