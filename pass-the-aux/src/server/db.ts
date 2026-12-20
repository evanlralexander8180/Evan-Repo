import Database from 'better-sqlite3';
import { randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import type { User } from '../shared/types';

const path = process.env.DB_PATH ?? 'data/pass-the-aux.db';
if (path !== ':memory:') mkdirSync(dirname(path), { recursive: true });
const db = new Database(path);
db.pragma('journal_mode = WAL');
db.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    pass_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    rating INTEGER NOT NULL DEFAULT 1000,
    wins INTEGER NOT NULL DEFAULT 0,
    losses INTEGER NOT NULL DEFAULT 0,
    draws INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
  );
  CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at INTEGER NOT NULL
  );
  CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY,
    p1 INTEGER NOT NULL REFERENCES users(id),
    p2 INTEGER NOT NULL REFERENCES users(id),
    s1 INTEGER NOT NULL,
    s2 INTEGER NOT NULL,
    winner INTEGER,
    feed TEXT NOT NULL,
    created_at INTEGER NOT NULL
  );
`);

const USER_COLS = 'id, username, rating, wins, losses, draws';
const SESSION_MS = 30 * 24 * 60 * 60 * 1000;

function hash(password: string, salt: string): Buffer {
  return scryptSync(password, salt, 64);
}

export function createUser(username: string, password: string): User | null {
  const salt = randomBytes(16).toString('hex');
  try {
    const info = db
      .prepare('INSERT INTO users (username, pass_hash, salt, created_at) VALUES (?, ?, ?, ?)')
      .run(username, hash(password, salt).toString('hex'), salt, Date.now());
    return getUser(Number(info.lastInsertRowid));
  } catch {
    return null; // username taken
  }
}

export function checkLogin(username: string, password: string): User | null {
  const row = db.prepare('SELECT id, pass_hash, salt FROM users WHERE username = ?').get(username) as
    | { id: number; pass_hash: string; salt: string }
    | undefined;
  if (!row) return null;
  const ok = timingSafeEqual(hash(password, row.salt), Buffer.from(row.pass_hash, 'hex'));
  return ok ? getUser(row.id) : null;
}

export function getUser(id: number): User | null {
  return (db.prepare(`SELECT ${USER_COLS} FROM users WHERE id = ?`).get(id) as User | undefined) ?? null;
}

export function createSession(userId: number): string {
  const token = randomBytes(32).toString('hex');
  db.prepare('INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)').run(token, userId, Date.now());
  return token;
}

export function userForSession(token: string | undefined): User | null {
  if (!token) return null;
  const row = db.prepare('SELECT user_id, created_at FROM sessions WHERE token = ?').get(token) as
    | { user_id: number; created_at: number }
    | undefined;
  if (!row || Date.now() - row.created_at > SESSION_MS) return null;
  return getUser(row.user_id);
}

export function deleteSession(token: string): void {
  db.prepare('DELETE FROM sessions WHERE token = ?').run(token);
}

export function leaderboard(): User[] {
  return db
    .prepare(`SELECT ${USER_COLS} FROM users WHERE wins + losses + draws > 0 ORDER BY rating DESC LIMIT 50`)
    .all() as User[];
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

export const recordMatch = db.transaction((m: MatchRecord) => {
  db.prepare('INSERT INTO matches (p1, p2, s1, s2, winner, feed, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)').run(
    m.p1,
    m.p2,
    m.s1,
    m.s2,
    m.winner,
    JSON.stringify(m.feed),
    Date.now(),
  );
  const bump = db.prepare(
    'UPDATE users SET rating = rating + ?, wins = wins + ?, losses = losses + ?, draws = draws + ? WHERE id = ?',
  );
  [m.p1, m.p2].forEach((id, i) => {
    const draw = m.winner === null;
    bump.run(m.deltas[i], !draw && m.winner === id ? 1 : 0, !draw && m.winner !== id ? 1 : 0, draw ? 1 : 0, id);
  });
});

export function recentMatches(userId: number) {
  return db
    .prepare(
      `SELECT m.id, m.s1, m.s2, m.winner, m.created_at, m.p1, m.p2, a.username AS n1, b.username AS n2
       FROM matches m JOIN users a ON a.id = m.p1 JOIN users b ON b.id = m.p2
       WHERE m.p1 = ? OR m.p2 = ? ORDER BY m.id DESC LIMIT 20`,
    )
    .all(userId, userId);
}
