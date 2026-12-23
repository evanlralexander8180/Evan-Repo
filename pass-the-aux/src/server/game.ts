import { RULES, elo, withSamples } from '../shared/rules';
import type { Graphs } from '../shared/rules';
import type { FeedEntry, LobbyRoom, RoomStatus, RoomView, Track } from '../shared/types';
import { Chain } from './chain';

interface Player {
  id: number;
  name: string;
  rating: number;
  score: number;
  strikes: number;
  turnsLeft: number;
  connected: boolean;
}

export interface RoomHooks {
  onChange(room: Room): void;
  /** Called once when a match ends. Returns the rating change for each player. */
  onFinish(room: Room): [number, number] | null;
}

/** One live battle. All game rules run here on the server; clients only render snapshots. */
export class Room {
  status: RoomStatus = 'waiting';
  players: Player[] = [];
  spectators = 0;
  turn = 0;
  freePlay = true;
  deadline: number | null = null;
  feed: FeedEntry[] = [];
  winner: number | null = null;
  ratingDelta: [number, number] | null = null;
  lastActive = Date.now();

  private chain: Chain;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private turnStart = 0;
  private starter = 0;

  constructor(
    readonly code: string,
    private graphs: Graphs,
    private hooks: RoomHooks,
  ) {
    this.chain = new Chain(graphs);
  }

  /* ---------- seats ---------- */

  indexOf(userId: number): number {
    return this.players.findIndex((p) => p.id === userId);
  }

  join(user: { id: number; username: string; rating: number }): string | null {
    const i = this.indexOf(user.id);
    if (i >= 0) {
      this.players[i].connected = true;
      this.changed();
      return null;
    }
    if (this.status !== 'waiting') return 'That battle already started. You can watch it.';
    if (this.players.length >= 2) return 'That room is full. You can watch it.';
    this.players.push({
      id: user.id,
      name: user.username,
      rating: user.rating,
      score: 0,
      strikes: 0,
      turnsLeft: RULES.turnsPerPlayer,
      connected: true,
    });
    this.changed();
    return null;
  }

  setConnected(userId: number, connected: boolean): void {
    const i = this.indexOf(userId);
    if (i < 0) return;
    this.players[i].connected = connected;
    this.changed();
  }

  /** A player walks out. Mid-match that is a forfeit. Returns true when the room is now empty. */
  leave(userId: number): boolean {
    const i = this.indexOf(userId);
    if (i < 0) return false;
    if (this.status === 'playing') {
      this.players[i].connected = false;
      this.finish(1 - i);
      return false;
    }
    if (this.status === 'finished') {
      this.players[i].connected = false;
      this.changed();
      return this.players.every((p) => !p.connected);
    }
    this.players.splice(i, 1);
    this.changed();
    return this.players.length === 0;
  }

  /* ---------- match flow ---------- */

  start(userId: number): string | null {
    if (this.indexOf(userId) < 0) return 'Only players can start the battle.';
    if (this.status !== 'waiting' && this.status !== 'finished') return 'The battle is already on.';
    if (this.players.length < 2) return 'You need an opponent first.';
    if (this.players.some((p) => !p.connected)) return 'Your opponent left the room.';
    if (this.status === 'finished') this.starter = 1 - this.starter; // rematch: other player opens
    for (const p of this.players) {
      p.score = 0;
      p.strikes = 0;
      p.turnsLeft = RULES.turnsPerPlayer;
    }
    this.feed = [];
    this.chain = new Chain(this.graphs);
    this.winner = null;
    this.ratingDelta = null;
    this.freePlay = true;
    this.status = 'playing';
    this.beginTurn(this.starter);
    return null;
  }

  play(userId: number, track: Track): string | null {
    if (this.status !== 'playing') return 'No turn is open right now.';
    const pi = this.indexOf(userId);
    if (pi !== this.turn) return "It's not your turn.";
    if (this.chain.played(track)) return 'That song was already played this match. Pick another.';

    if (this.freePlay || !this.chain.current) {
      this.chain.open(track);
      this.accept(pi, track, 0, [{ label: 'Free aux', pts: 0 }], true);
      return null;
    }
    const result = this.chain.connect(track, (Date.now() - this.turnStart) / 1000);
    if (result.ok) this.accept(pi, track, result.score.points, result.score.breakdown, false);
    else this.miss(pi, result.reason, track);
    return null;
  }

  private beginTurn(pi: number): void {
    this.turn = pi;
    this.turnStart = Date.now();
    this.deadline = this.turnStart + RULES.turnSeconds * 1000;
    this.setTimer(RULES.turnSeconds * 1000, () => this.miss(pi, 'Ran out of time'));
    this.changed();
  }

  private accept(
    pi: number,
    track: Track,
    points: number,
    breakdown: FeedEntry['breakdown'],
    free: boolean,
  ): void {
    this.freePlay = false;
    this.players[pi].score += points;
    this.feed.push({ n: this.feed.length + 1, kind: 'play', by: pi, track, points, breakdown, free });
    this.endTurn(pi);
  }

  private miss(pi: number, reason: string, track?: Track): void {
    if (this.status !== 'playing') return;
    this.chain.pass();
    const p = this.players[pi];
    p.strikes += 1;
    this.feed.push({ n: this.feed.length + 1, kind: 'miss', by: pi, track, points: 0, breakdown: [], reason });
    if (p.strikes >= RULES.maxStrikes) {
      this.finish(1 - pi);
      return;
    }
    // A miss hands the opponent the aux with a free pick. Links that are off limits stay that way.
    this.freePlay = true;
    this.endTurn(pi);
  }

  private endTurn(pi: number): void {
    this.players[pi].turnsLeft -= 1;
    if (this.players.every((p) => p.turnsLeft <= 0)) {
      const [a, b] = this.players;
      this.finish(a.score === b.score ? -1 : a.score > b.score ? 0 : 1);
      return;
    }
    this.beginTurn(1 - pi);
  }

  private finish(winner: number): void {
    this.clearTimer();
    this.status = 'finished';
    this.winner = winner;
    this.deadline = null;
    this.ratingDelta = this.hooks.onFinish(this);
    if (this.ratingDelta) this.players.forEach((p, i) => (p.rating += this.ratingDelta![i]));
    this.changed();
  }

  /* ---------- plumbing ---------- */

  private setTimer(ms: number, fn: () => void): void {
    this.clearTimer();
    this.timer = setTimeout(fn, ms);
  }

  private clearTimer(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
  }

  dispose(): void {
    this.clearTimer();
  }

  changed(): void {
    this.lastActive = Date.now();
    this.hooks.onChange(this);
  }

  view(): RoomView {
    return {
      code: this.code,
      status: this.status,
      players: this.players.map((p) => ({ ...p })),
      turn: this.turn,
      freePlay: this.freePlay,
      deadline: this.deadline,
      current: this.chain.current,
      feed: this.status === 'finished' ? withSamples(this.feed, this.graphs.samples) : this.feed,
      blocked: this.chain.blocked(),
      spectators: this.spectators,
      winner: this.winner,
      ratingDelta: this.ratingDelta,
      now: Date.now(),
    };
  }

  lobbyView(): LobbyRoom {
    return {
      code: this.code,
      status: this.status,
      players: this.players.map((p) => ({ name: p.name, rating: p.rating, score: p.score })),
      spectators: this.spectators,
    };
  }
}

/** Rating change for a finished room, from each player's rating going in. */
export function ratingChange(room: Room): [number, number] {
  const [a, b] = room.players;
  const result = room.winner === -1 ? 0.5 : room.winner === 0 ? 1 : 0;
  return elo(a.rating, b.rating, result);
}
