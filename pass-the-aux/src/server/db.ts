import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import type { DailyBoard, DailyResult, FeedEntry, User } from '../shared/types';
import type { Statement, Store } from './store';

const USER_COLS = 'id, username, rating, wins, losses, draws';
const SESSION_MS = 30 * 24 * 60 * 60 * 1000;

function hash(password: string, salt: string): Buffer {
  return scryptSync(password, salt, 64);
}

export interface MatchRecord {
  p1: number;
  p2: number;
  s1: number;
  s2: number;
  /** user id of the winner, null for a draw */
  winner: number | null;
  deltas: [number, number];
  feed: unknown;
}

/** Accounts, sessions, and results, on whichever store is configured. */
export class Accounts {
  private saving: Promise<void> = Promise.resolve();

  constructor(private store: Store) {}

  async createUser(username: string, password: string): Promise<User | null> {
    const salt = randomBytes(16).toString('hex');
    const [user] = await this.store.query<User>(
      `INSERT INTO users (username, pass_hash, salt, created_at) VALUES ($1, $2, $3, $4)
       ON CONFLICT DO NOTHING RETURNING ${USER_COLS}`,
      [username, hash(password, salt).toString('hex'), salt, Date.now()],
    );
    return user ?? null; // null: username taken
  }

  async checkLogin(username: string, password: string): Promise<User | null> {
    const [row] = await this.store.query<User & { pass_hash: string; salt: string }>(
      `SELECT ${USER_COLS}, pass_hash, salt FROM users WHERE lower(username) = lower($1)`,
      [username],
    );
    if (!row) return null;
    const { pass_hash, salt, ...user } = row;
    return timingSafeEqual(hash(password, salt), Buffer.from(pass_hash, 'hex')) ? user : null;
  }

  async createSession(userId: number): Promise<string> {
    const token = randomBytes(32).toString('hex');
    await this.store.query('INSERT INTO sessions (token, user_id, created_at) VALUES ($1, $2, $3)', [
      token,
      userId,
      Date.now(),
    ]);
    return token;
  }

  async userForSession(token: string | undefined): Promise<User | null> {
    if (!token) return null;
    await this.saving; // a match may have just ended; don't hand back the old rating
    const [user] = await this.store.query<User>(
      `SELECT ${USER_COLS} FROM users
       WHERE id = (SELECT user_id FROM sessions WHERE token = $1 AND created_at > $2)`,
      [token, Date.now() - SESSION_MS],
    );
    return user ?? null;
  }

  async deleteSession(token: string): Promise<void> {
    await this.store.query('DELETE FROM sessions WHERE token = $1', [token]);
  }

  async leaderboard(): Promise<User[]> {
    await this.saving;
    return this.store.query<User>(
      `SELECT ${USER_COLS} FROM users WHERE wins + losses + draws > 0 ORDER BY rating DESC LIMIT 50`,
    );
  }

  /** Saves in the background so a slow database never holds up a live battle. */
  recordMatch(m: MatchRecord): void {
    const statements: Statement[] = [
      [
        'INSERT INTO matches (p1, p2, s1, s2, winner, feed, created_at) VALUES ($1, $2, $3, $4, $5, $6, $7)',
        [m.p1, m.p2, m.s1, m.s2, m.winner, JSON.stringify(m.feed), Date.now()],
      ],
      ...[m.p1, m.p2].map((id, i): Statement => {
        const draw = m.winner === null;
        return [
          'UPDATE users SET rating = rating + $1, wins = wins + $2, losses = losses + $3, draws = draws + $4 WHERE id = $5',
          [m.deltas[i], !draw && m.winner === id ? 1 : 0, !draw && m.winner !== id ? 1 : 0, draw ? 1 : 0, id],
        ];
      }),
    ];
    this.save(statements);
  }

  private save(statements: Statement[]): void {
    this.saving = this.saving
      .then(() => this.store.transaction(statements))
      .catch((err) => console.error('[db] could not save a result:', err));
  }

  /** One run per player per day. A second one is ignored. */
  recordDaily(userId: number, day: string, run: Omit<DailyResult, 'username'> & { feed: FeedEntry[] }): void {
    this.save([
      [
        `INSERT INTO daily_runs (user_id, day, score, links, strikes, feed, created_at)
         VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT DO NOTHING`,
        [userId, day, run.score, run.links, run.strikes, JSON.stringify(run.feed), Date.now()],
      ],
    ]);
  }

  async daily(day: string, userId: number | null): Promise<DailyBoard> {
    await this.saving;
    const players = await this.store.query<DailyResult>(
      `SELECT u.username, d.score, d.links, d.strikes FROM daily_runs d JOIN users u ON u.id = d.user_id
       WHERE d.day = $1 ORDER BY d.score DESC, d.links DESC, d.strikes, d.created_at LIMIT 50`,
      [day],
    );
    const [mine] = await this.store.query<DailyResult & { feed: string }>(
      `SELECT u.username, d.score, d.links, d.strikes, d.feed FROM daily_runs d JOIN users u ON u.id = d.user_id
       WHERE d.day = $1 AND d.user_id = $2`,
      [day, userId],
    );
    return { day, players, mine: mine ? { ...mine, feed: JSON.parse(mine.feed) as FeedEntry[] } : null };
  }

  async recentMatches(userId: number): Promise<unknown[]> {
    return this.store.query(
      `SELECT m.id, m.s1, m.s2, m.winner, m.created_at, m.p1, m.p2, a.username AS n1, b.username AS n2
       FROM matches m JOIN users a ON a.id = m.p1 JOIN users b ON b.id = m.p2
       WHERE m.p1 = $1 OR m.p2 = $1 ORDER BY m.id DESC LIMIT 20`,
      [userId],
    );
  }
}
