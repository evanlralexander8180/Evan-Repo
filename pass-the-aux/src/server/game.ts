import { RULES, elo, secondsInto, timePoints, withSamples } from '../shared/rules';
import type { Graphs } from '../shared/rules';
import type { FeedEntry, LobbyRoom, RoomStatus, RoomView, SideView, Track } from '../shared/types';
import { Chain } from './chain';

interface Player {
  id: number;
  name: string;
  rating: number;
  side: number;
  connected: boolean;
  /** walked out, rather than lost their connection */
  left: boolean;
  /** sat down after the match ended, so they're in for the next one */
  next: boolean;
}

interface Side {
  score: number;
  strikes: number;
  turnsLeft: number;
  /** id of the teammate who went last, so the next one goes next */
  last: number | null;
}

export interface RoomHooks {
  onChange(room: Room): void;
  /** Called once when a match ends. Returns the rating change for each side, or null when it doesn't count. */
  onFinish(room: Room): [number, number] | null;
}

const TEAM_NAMES = ['Team Orange', 'Team Teal'];
const newSide = (): Side => ({ score: 0, strikes: 0, turnsLeft: RULES.turnsPerSide, last: null });

/**
 * One live battle between two sides: one player each, or teams that take turns answering.
 * All game rules run here on the server; clients only render snapshots.
 */
export class Room {
  status: RoomStatus = 'waiting';
  players: Player[] = [];
  sides: [Side, Side] = [newSide(), newSide()];
  spectators = 0;
  turn = 0;
  /** the player whose move it is */
  up: number | null = null;
  freePlay = true;
  deadline: number | null = null;
  feed: FeedEntry[] = [];
  winner: number | null = null;
  forfeit = false;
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
    public teams = false,
  ) {
    this.chain = new Chain(graphs);
  }

  /* ---------- seats ---------- */

  player(userId: number): Player | undefined {
    return this.players.find((p) => p.id === userId);
  }

  on(side: number): Player[] {
    return this.players.filter((p) => p.side === side);
  }

  /** The longest-seated player still here. In a team battle they decide when to start. */
  get host(): number | null {
    return this.players.find((p) => p.connected)?.id ?? null;
  }

  /**
   * Take a seat, come back to one, or (before a team battle starts) switch to the side given.
   * Once a team battle is on, anyone can still jump in by naming a side. The score, turns, and strikes belong to the team, so it's fair.
   */
  join(user: { id: number; username: string; rating: number }, side?: number): string | null {
    const seated = this.player(user.id);
    const moving = this.teams && this.status === 'waiting' && side !== undefined && side !== seated?.side;
    if (seated && !moving) {
      seated.connected = true;
      seated.left = false;
      this.cover();
      this.changed();
      return null;
    }
    if (this.status !== 'waiting' && !(this.teams && side !== undefined)) return 'That battle already started. You can watch it.';
    const smaller = this.on(1).length < this.on(0).length ? 1 : 0;
    const spot = [side ?? smaller, ...(side === undefined ? [1 - smaller] : [])].find((s) => this.makeRoom(s));
    if (spot === undefined) return side === undefined ? 'That room is full. You can watch it.' : 'That team is full.';
    if (seated) seated.side = spot;
    else {
      this.players.push({ id: user.id, name: user.username, rating: user.rating, side: spot, connected: true, left: false, next: this.status === 'finished' });
    }
    this.cover();
    this.changed();
    return null;
  }

  /** Is there a seat on this side? Someone who lost their connection gives theirs up if it's needed, but mid-battle only if they walked out. */
  private makeRoom(side: number): boolean {
    const seats = this.teams ? RULES.teamMax : 1;
    if (this.on(side).length < seats) return true;
    const away = this.on(side).find((p) => (this.status === 'playing' ? p.left : !p.connected));
    if (away) this.players.splice(this.players.indexOf(away), 1);
    return !!away;
  }

  setConnected(userId: number, connected: boolean): void {
    const p = this.player(userId);
    if (!p) return;
    p.connected = connected;
    this.cover();
    this.changed();
  }

  /** A player walks out. Mid-match, a side with nobody left forfeits. Returns true when the room is now empty. */
  leave(userId: number): boolean {
    const p = this.player(userId);
    if (!p) return false;
    if (this.status === 'waiting') {
      this.players.splice(this.players.indexOf(p), 1);
      this.changed();
      return this.players.length === 0;
    }
    p.connected = false;
    p.left = true;
    if (this.status === 'playing') {
      if (this.on(p.side).every((q) => q.left)) {
        this.forfeit = true;
        this.finish(1 - p.side);
      }
      else {
        this.cover();
        this.changed();
      }
      return false;
    }
    this.changed();
    return this.players.every((q) => !q.connected);
  }

  /* ---------- match flow ---------- */

  start(userId: number): string | null {
    if (!this.player(userId)) return 'Only players can start the battle.';
    if (this.status === 'playing') return 'The battle is already on.';
    if (this.teams) {
      if (userId !== this.host) return 'The host starts the battle.';
      if ([0, 1].some((s) => !this.on(s).some((p) => p.connected))) return 'Each team needs at least one player.';
      this.players = this.players.filter((p) => p.connected);
    } else {
      if (this.players.length < 2) return 'You need an opponent first.';
      if (this.players.some((p) => !p.connected)) return 'Your opponent stepped away.';
    }
    if (this.status === 'finished') this.starter = 1 - this.starter; // rematch: other side opens
    this.reset();
    this.players.forEach((p) => (p.next = false));
    this.status = 'playing';
    this.beginTurn(this.starter);
    return null;
  }

  /** Go to picking teams: after a team battle, or to turn a one-on-one room into a team battle. Anyone watching can take a seat. */
  regroup(userId: number): string | null {
    if (this.status === 'playing') return 'Finish this battle first.';
    if (userId !== this.host) return 'The host sets the teams.';
    if (this.teams && this.status === 'waiting') return null;
    this.teams = true;
    this.reset();
    this.players = this.players.filter((p) => p.connected);
    this.players.forEach((p) => (p.next = false));
    this.status = 'waiting';
    this.changed();
    return null;
  }

  private reset(): void {
    this.sides = [newSide(), newSide()];
    this.feed = [];
    this.chain = new Chain(this.graphs);
    this.winner = null;
    this.forfeit = false;
    this.ratingDelta = null;
    this.freePlay = true;
    this.up = null;
  }

  /** `at` is when the pick reached the server, so a slow song lookup never costs the player points. */
  play(userId: number, track: Track, at = Date.now()): string | null {
    if (this.status !== 'playing') return 'No turn is open right now.';
    if (userId !== this.up) return "It's not your turn.";
    const pi = this.turn;
    if (this.chain.played(track)) return 'That song was already played this match. Pick another.';

    const elapsed = secondsInto(this.turnStart, at);
    if (this.freePlay || !this.chain.current) {
      this.chain.open(track);
      const time = timePoints(elapsed);
      this.accept(pi, track, time[0]?.pts ?? 0, [{ label: 'Free pick', pts: 0 }, ...time], true);
      return null;
    }
    const result = this.chain.connect(track, elapsed);
    if (result.ok) this.accept(pi, track, result.score.points, result.score.breakdown, false);
    else this.miss(pi, result.reason, track);
    return null;
  }

  private beginTurn(pi: number): void {
    this.turn = pi;
    this.up = this.nextUp(pi);
    this.turnStart = Date.now();
    this.deadline = this.turnStart + RULES.turnSeconds * 1000;
    this.setTimer(RULES.turnSeconds * 1000, () => this.miss(pi, 'Ran out of time'));
    this.changed();
  }

  /** Teammates take turns, skipping anyone who isn't here. */
  private nextUp(side: number): number {
    const team = this.on(side);
    const from = team.findIndex((p) => p.id === this.sides[side].last) + 1;
    const order = [...team.slice(from), ...team.slice(0, from)];
    return (order.find((p) => p.connected) ?? order[0]).id;
  }

  /** If the player who is up drops out, a teammate takes over on the same clock. */
  private cover(): void {
    if (this.status === 'playing' && !this.player(this.up!)?.connected) this.up = this.nextUp(this.turn);
  }

  private accept(
    pi: number,
    track: Track,
    points: number,
    breakdown: FeedEntry['breakdown'],
    free: boolean,
  ): void {
    this.freePlay = false;
    this.sides[pi].score += points;
    this.feed.push({ n: this.feed.length + 1, kind: 'play', by: pi, ...this.credit(), track, points, breakdown, free });
    this.endTurn(pi);
  }

  private miss(pi: number, reason: string, track?: Track): void {
    if (this.status !== 'playing') return;
    this.chain.pass();
    const side = this.sides[pi];
    side.strikes += 1;
    this.feed.push({ n: this.feed.length + 1, kind: 'miss', by: pi, ...this.credit(), track, points: 0, breakdown: [], reason });
    if (side.strikes >= RULES.maxStrikes) {
      this.finish(1 - pi);
      return;
    }
    // A miss hands the opponent a free pick. Links that are off limits stay that way.
    this.freePlay = true;
    this.endTurn(pi);
  }

  private credit(): { who?: string } {
    return this.teams ? { who: this.player(this.up!)?.name } : {};
  }

  private endTurn(pi: number): void {
    this.sides[pi].turnsLeft -= 1;
    this.sides[pi].last = this.up;
    if (this.sides.every((s) => s.turnsLeft <= 0)) {
      const [a, b] = this.sides;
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
    this.up = null;
    this.ratingDelta = this.hooks.onFinish(this);
    if (this.ratingDelta) this.players.forEach((p) => (p.rating += this.ratingDelta![p.side]));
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

  private sideName(side: number): string {
    return this.teams ? TEAM_NAMES[side] : (this.on(side)[0]?.name ?? '');
  }

  private sideView(side: number): SideView {
    const { score, strikes, turnsLeft } = this.sides[side];
    const players = this.on(side).map(({ id, name, rating, connected, next }) => ({ id, name, rating, connected, ...(next && { next }) }));
    return { name: this.sideName(side), score, strikes, turnsLeft, players };
  }

  view(): RoomView {
    return {
      code: this.code,
      status: this.status,
      teams: this.teams,
      sides: [this.sideView(0), this.sideView(1)],
      turn: this.turn,
      up: this.up,
      host: this.host,
      freePlay: this.freePlay,
      deadline: this.deadline,
      current: this.chain.current,
      feed: this.status === 'finished' ? withSamples(this.feed, this.graphs.samples) : this.chain.feedView(this.feed),
      blocked: this.chain.blockedView(),
      spectators: this.spectators,
      winner: this.winner,
      forfeit: this.forfeit,
      ratingDelta: this.ratingDelta,
      now: Date.now(),
    };
  }

  lobbyView(): LobbyRoom {
    return {
      code: this.code,
      status: this.status,
      teams: this.teams,
      sides: [0, 1].map((s) => ({
        name: this.sideName(s),
        score: this.sides[s].score,
        players: this.on(s).map((p) => ({ name: p.name, rating: p.rating })),
      })),
      spectators: this.spectators,
    };
  }
}

/** Rating change for a finished one-on-one, from each player's rating going in. */
export function ratingChange(room: Room): [number, number] {
  const [a, b] = [room.on(0)[0], room.on(1)[0]];
  const result = room.winner === -1 ? 0.5 : room.winner === 0 ? 1 : 0;
  return elo(a.rating, b.rating, result);
}
