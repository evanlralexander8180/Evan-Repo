import Database from 'better-sqlite3';
import { mkdirSync } from 'node:fs';
import { dirname } from 'node:path';
import pg from 'pg';

/**
 * The SQL connection. DATABASE_URL set: hosted Postgres, data survives restarts.
 * Not set: a local SQLite file, which is fine on your own machine but is wiped
 * on hosts without a saved disk (Render's free plan, for one).
 *
 * Queries are written once in SQL both understand, with $1, $2 placeholders.
 */
export type Statement = [sql: string, params: unknown[]];

export interface Store {
  kind: 'postgres' | 'sqlite';
  query<T>(sql: string, params?: unknown[]): Promise<T[]>;
  /** Run every statement or none of them. */
  transaction(statements: Statement[]): Promise<void>;
  close(): Promise<void>;
}

function schema(id: string): string {
  return `
  CREATE TABLE IF NOT EXISTS users (
    id ${id},
    username TEXT NOT NULL,
    pass_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    rating INTEGER NOT NULL DEFAULT 1000,
    wins INTEGER NOT NULL DEFAULT 0,
    losses INTEGER NOT NULL DEFAULT 0,
    draws INTEGER NOT NULL DEFAULT 0,
    created_at BIGINT NOT NULL
  );
  CREATE UNIQUE INDEX IF NOT EXISTS users_name ON users (lower(username));
  CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at BIGINT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS matches (
    id ${id},
    p1 INTEGER NOT NULL REFERENCES users(id),
    p2 INTEGER NOT NULL REFERENCES users(id),
    s1 INTEGER NOT NULL,
    s2 INTEGER NOT NULL,
    winner INTEGER,
    feed TEXT NOT NULL,
    created_at BIGINT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS daily_runs (
    user_id INTEGER NOT NULL REFERENCES users(id),
    day TEXT NOT NULL,
    score INTEGER NOT NULL,
    links INTEGER NOT NULL,
    strikes INTEGER NOT NULL,
    feed TEXT NOT NULL,
    created_at BIGINT NOT NULL,
    PRIMARY KEY (user_id, day)
  );`;
}

async function openPostgres(url: string): Promise<Store> {
  pg.types.setTypeParser(pg.types.builtins.INT8, Number); // our bigints are timestamps
  const pool = new pg.Pool({ connectionString: url, max: 5, connectionTimeoutMillis: 10_000 });
  // Hosted databases drop idle connections. Without a listener that would crash the server.
  pool.on('error', (err) => console.warn('[db] idle connection dropped:', err.message));
  await pool.query(schema('SERIAL PRIMARY KEY'));
  return {
    kind: 'postgres',
    async query<T>(sql: string, params: unknown[] = []) {
      return (await pool.query(sql, params)).rows as T[];
    },
    async transaction(statements) {
      const client = await pool.connect();
      let broken: Error | undefined;
      try {
        await client.query('BEGIN');
        for (const [sql, params] of statements) await client.query(sql, params);
        await client.query('COMMIT');
      } catch (err) {
        await client.query('ROLLBACK').catch((e: Error) => (broken = e));
        throw err;
      } finally {
        client.release(broken);
      }
    },
    close: () => pool.end(),
  };
}

function openSqlite(path: string): Store {
  if (path !== ':memory:') mkdirSync(dirname(path), { recursive: true });
  const db = new Database(path);
  db.pragma('journal_mode = WAL');
  db.exec(schema('INTEGER PRIMARY KEY'));
  const run = ([sql, params]: Statement): unknown[] => {
    const ordered: unknown[] = [];
    const stmt = db.prepare(sql.replace(/\$(\d+)/g, (_, n) => (ordered.push(params[Number(n) - 1]), '?')));
    if (stmt.reader) return stmt.all(...ordered);
    stmt.run(...ordered);
    return [];
  };
  return {
    kind: 'sqlite',
    async query<T>(sql: string, params: unknown[] = []) {
      return run([sql, params]) as T[];
    },
    async transaction(statements) {
      db.transaction(() => statements.forEach(run))();
    },
    async close() {
      db.close();
    },
  };
}

export async function openStore(url = process.env.DATABASE_URL, path = process.env.DB_PATH): Promise<Store> {
  return url ? openPostgres(url) : openSqlite(path ?? 'data/pass-the-aux.db');
}
