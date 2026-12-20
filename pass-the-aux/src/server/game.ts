import { RULES, evaluate, score, songKey, elo } from '../shared/rules';
import type { Evaluation, LastLink, SampleGraph } from '../shared/rules';
import type { FeedEntry, LobbyRoom, RoomStatus, RoomView, SampleKind, Track } from '../shared/types';

interface Player {
  id: number;
  name: string;
  rating: number;
  score: number;
  strikes: number;
  turnsLeft: number;
  connected: boolean;
}

interface PendingVote {
  by: number;
  track: Track;
  claim: SampleKind;
  ev: Evaluation;
  elapsed: number;
  deadline: number;
  mode: 'spectators' | 'opponent';
  votes: Map<string, boolean>;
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
  current: Track | null = null;
  feed: FeedEntry[] = [];
  winner: number | null = null;
  ratingDelta: [number, number] | null = null;
  lastActive = Date.now();

  private used = new Set<string>();
  private lastLink: LastLink = null;
  private vote: PendingVote | null = null;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private turnStart = 0;
  private starter = 0;

  constructor(
    readonly code: string,
    private graph: SampleGraph,
    private hooks: RoomHooks,
  ) {}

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
    if (this.status === 'playing' || this.status === 'voting') {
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
    this.used.clear();
    this.current = null;
    this.lastLink = null;
    this.vote = null;
    this.winner = null;
    this.ratingDelta = null;
    this.freePlay = true;
    this.status = 'playing';
    this.beginTurn(this.starter);
    return null;
  }

  play(userId: number, track: Track, claim: SampleKind | null): string | null {
    if (this.status !== 'playing') return 'No turn is open right now.';
    const pi = this.indexOf(userId);
    if (pi !== this.turn) return "It's not your turn.";
    const key = songKey(track);
    if (this.used.has(key)) return 'That song was already played this match. Pick another.';
    const elapsed = (Date.now() - this.turnStart) / 1000;

    if (this.freePlay || !this.current) {
      this.accept(pi, track, 0, [{ label: 'Free aux', pts: 0 }], null, true);
      return null;
    }
    const ev = evaluate(this.current, track, this.lastLink, this.graph);
    if (!ev.sample && claim) {
      this.openVote(pi, track, claim, ev, elapsed);
      return null;
    }
    this.settle(pi, track, ev, elapsed, null);
    return null;
  }

  castVote(voterKey: string, userId: number | null, approve: boolean): string | null {
    const v = this.vote;
    if (this.status !== 'voting' || !v) return 'There is no vote open.';
    const pi = userId === null ? -1 : this.indexOf(userId);
    if (v.mode === 'opponent') {
      if (pi !== 1 - v.by) return 'Only the opponent rules on this claim.';
      v.votes.set(voterKey, approve);
      this.closeVote();
      return null;
    }
    if (pi >= 0) return 'The crowd rules on this one.';
    v.votes.set(voterKey, approve);
    this.changed();
    return null;
  }

  private beginTurn(pi: number): void {
    this.turn = pi;
    this.turnStart = Date.now();
    this.deadline = this.turnStart + RULES.turnSeconds * 1000;
    this.setTimer(RULES.turnSeconds * 1000, () => this.miss(pi, 'Ran out of time'));
    this.changed();
  }

  private openVote(pi: number, track: Track, claim: SampleKind, ev: Evaluation, elapsed: number): void {
    this.status = 'voting';
    this.deadline = Date.now() + RULES.voteSeconds * 1000;
    this.vote = {
      by: pi,
      track,
      claim,
      ev,
      elapsed,
      deadline: this.deadline,
      mode: this.spectators > 0 ? 'spectators' : 'opponent',
      votes: new Map(),
    };
    this.setTimer(RULES.voteSeconds * 1000, () => this.closeVote());
    this.changed();
  }

  private closeVote(): void {
    const v = this.vote;
    if (!v) return;
    const yes = [...v.votes.values()].filter(Boolean).length;
    const no = v.votes.size - yes;
    // The crowd needs a majority. A silent opponent lets the claim stand.
    const approved = v.mode === 'opponent' ? v.votes.size === 0 || yes > 0 : yes > no;
    this.vote = null;
    this.status = 'playing';
    this.settle(v.by, v.track, v.ev, v.elapsed, approved ? v.claim : null, approved ? null : 'Sample claim shot down');
  }

  private settle(
    pi: number,
    track: Track,
    ev: Evaluation,
    elapsed: number,
    approved: SampleKind | null,
    missReason: string | null = null,
  ): void {
    const s = score(ev, elapsed, approved);
    if (!s) {
      const why = missReason ?? (ev.blocked ? `Same link twice in a row (${ev.blocked})` : 'No connection');
      this.miss(pi, why, track);
      return;
    }
    this.accept(pi, track, s.points, s.breakdown, s.lastLink, false);
  }

  private accept(
    pi: number,
    track: Track,
    points: number,
    breakdown: FeedEntry['breakdown'],
    lastLink: LastLink,
    free: boolean,
  ): void {
    this.used.add(songKey(track));
    this.current = track;
    this.lastLink = lastLink;
    this.freePlay = false;
    this.players[pi].score += points;
    this.feed.push({ n: this.feed.length + 1, kind: 'play', by: pi, track, points, breakdown, free });
    this.endTurn(pi);
  }

  private miss(pi: number, reason: string, track?: Track): void {
    if (this.status !== 'playing') return;
    const p = this.players[pi];
    p.strikes += 1;
    this.feed.push({ n: this.feed.length + 1, kind: 'miss', by: pi, track, points: 0, breakdown: [], reason });
    if (p.strikes >= RULES.maxStrikes) {
      this.finish(1 - pi);
      return;
    }
    // A miss hands the opponent the aux with a free pick.
    this.freePlay = true;
    this.lastLink = null;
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
    this.vote = null;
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
    const v = this.vote;
    const yes = v ? [...v.votes.values()].filter(Boolean).length : 0;
    return {
      code: this.code,
      status: this.status,
      players: this.players.map((p) => ({ ...p })),
      turn: this.turn,
      freePlay: this.freePlay,
      deadline: this.deadline,
      current: this.current,
      feed: this.feed,
      vote: v
        ? { by: v.by, track: v.track, claim: v.claim, deadline: v.deadline, mode: v.mode, yes, no: v.votes.size - yes }
        : null,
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
