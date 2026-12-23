import { RULES } from '../shared/rules';
import type { Graphs } from '../shared/rules';
import type { FeedEntry, SoloView, Track } from '../shared/types';
import { Chain } from './chain';

/**
 * One player against the clock, from a song they didn't pick.
 * A miss is a strike and you stay on the same song, so there is no free pick to hide behind.
 */
export class Solo {
  status: 'playing' | 'finished' = 'playing';
  score = 0;
  strikes = 0;
  links = 0;
  feed: FeedEntry[] = [];
  finishedAt = 0;
  private chain: Chain;
  private turnStart = 0;
  private deadline = 0;
  private timer: ReturnType<typeof setTimeout> | null = null;

  constructor(
    readonly userId: number,
    /** the date of the daily chain, or null for practice */
    readonly day: string | null,
    starter: Track,
    graphs: Graphs,
    private hooks: { onChange(run: Solo): void; onFinish(run: Solo): void },
  ) {
    this.chain = new Chain(graphs);
    this.chain.open(starter);
    this.feed.push({
      n: 1,
      kind: 'play',
      by: 0,
      track: starter,
      points: 0,
      breakdown: [{ label: day ? "Today's song" : 'Starting song', pts: 0 }],
      free: true,
    });
    this.beginTurn();
  }

  play(track: Track): string | null {
    if (this.status !== 'playing') return 'That run is over.';
    if (this.chain.played(track)) return 'That song is already in your chain. Pick another.';
    const result = this.chain.connect(track, (Date.now() - this.turnStart) / 1000);
    if (!result.ok) {
      this.miss(result.reason, track);
      return null;
    }
    const { points, breakdown } = result.score;
    this.score += points;
    this.links += 1;
    this.feed.push({ n: this.feed.length + 1, kind: 'play', by: 0, track, points, breakdown });
    if (this.links >= RULES.soloLinks) this.finish();
    else this.beginTurn();
    return null;
  }

  private miss(reason: string, track?: Track): void {
    this.chain.pass();
    this.strikes += 1;
    this.feed.push({ n: this.feed.length + 1, kind: 'miss', by: 0, track, points: 0, breakdown: [], reason });
    if (this.strikes >= RULES.maxStrikes) this.finish();
    else this.beginTurn();
  }

  private beginTurn(): void {
    this.turnStart = Date.now();
    this.deadline = this.turnStart + RULES.turnSeconds * 1000;
    this.dispose();
    this.timer = setTimeout(() => this.miss('Ran out of time'), RULES.turnSeconds * 1000);
    this.hooks.onChange(this);
  }

  private finish(): void {
    this.dispose();
    this.status = 'finished';
    this.finishedAt = Date.now();
    this.hooks.onFinish(this);
    this.hooks.onChange(this);
  }

  dispose(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
  }

  view(): SoloView {
    return {
      day: this.day,
      status: this.status,
      current: this.chain.current!,
      feed: this.feed,
      blocked: this.chain.blocked(),
      score: this.score,
      strikes: this.strikes,
      links: this.links,
      deadline: this.status === 'playing' ? this.deadline : null,
      now: Date.now(),
    };
  }
}
