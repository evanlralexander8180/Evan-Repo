import { RULES, secondsInto, withSamples } from '../shared/rules';
import type { Starter } from '../../data/starters';
import type { Graphs } from '../shared/rules';
import type { FeedEntry, SoloView, Track } from '../shared/types';
import { Chain } from './chain';
import { plainStarter } from './daily';

/**
 * One player against the clock, from a song they didn't pick.
 * A miss is a strike, and the game deals a new song to connect to.
 */
export class Solo {
  status: 'playing' | 'finished' = 'playing';
  score = 0;
  strikes = 0;
  links = 0;
  feed: FeedEntry[] = [];
  finishedAt = 0;
  private chain: Chain;
  /** the song waiting to be dealt after the next strike */
  private next!: Track;
  private dealt = 0;
  private turnStart = 0;
  private deadline = 0;
  private timer: ReturnType<typeof setTimeout> | null = null;

  constructor(
    readonly userId: number,
    /** the date of the daily chain, or null for practice */
    readonly day: string | null,
    starter: Track,
    private graphs: Graphs,
    private songs: {
      /** the nth song this run deals; 0 is the starter */
      at(n: number): Starter;
      /** adds the clip and artwork */
      load(song: Starter): Promise<Track>;
    },
    private hooks: { onChange(run: Solo): void; onFinish(run: Solo): void },
  ) {
    this.chain = new Chain(graphs);
    this.deal(starter, day ? "Today's song" : 'Starting song');
    this.beginTurn();
  }

  /** `at` is when the pick reached the server, so a slow song lookup never costs the player points. */
  play(track: Track, at = Date.now()): string | null {
    if (this.status !== 'playing') return 'That run is over.';
    if (this.chain.played(track)) return 'That song is already in your chain. Pick another.';
    const result = this.chain.connect(track, secondsInto(this.turnStart, at));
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
    // That song is off the table for good, so naming a record it samples gives nothing away.
    const missed = this.graphs.samples.sampledIn(this.chain.current!)[0];
    this.feed.push({ n: this.feed.length + 1, kind: 'miss', by: 0, track, points: 0, breakdown: [], reason, ...(missed && { missed }) });
    if (this.strikes >= RULES.maxStrikes) return this.finish();
    while (this.chain.played(this.next)) this.lineUp();
    this.deal(this.next, 'New song');
    this.beginTurn();
  }

  private deal(track: Track, label: string): void {
    this.chain.deal(track);
    this.feed.push({ n: this.feed.length + 1, kind: 'play', by: 0, track, points: 0, breakdown: [{ label, pts: 0 }], free: true });
    this.lineUp();
  }

  /** Get the next song ready early, so a strike never waits on Apple. */
  private lineUp(): void {
    const song = this.songs.at(++this.dealt);
    const plain = (this.next = plainStarter(song));
    this.songs.load(song).then((full) => {
      if (this.next === plain) this.next = full;
    }, () => {});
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
      feed: this.status === 'finished' ? withSamples(this.feed, this.graphs.samples) : this.chain.feedView(this.feed),
      blocked: this.chain.blockedView(),
      score: this.score,
      strikes: this.strikes,
      links: this.links,
      deadline: this.status === 'playing' ? this.deadline : null,
      now: Date.now(),
    };
  }
}
