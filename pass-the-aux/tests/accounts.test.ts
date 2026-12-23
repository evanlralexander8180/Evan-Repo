import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { Accounts } from '../src/server/db';
import { openStore, type Store } from '../src/server/store';

// SQLite always runs. Set TEST_DATABASE_URL to an empty Postgres database to run the same checks there.
const targets: [string, string | undefined][] = [['sqlite', undefined]];
if (process.env.TEST_DATABASE_URL) targets.push(['postgres', process.env.TEST_DATABASE_URL]);

describe.each(targets)('accounts on %s', (_name, url) => {
  let store: Store;
  let db: Accounts;
  const tag = Date.now().toString(36);
  const ace = `Ace_${tag}`;

  beforeAll(async () => {
    store = await openStore(url, ':memory:');
    db = new Accounts(store);
  });
  afterAll(() => store.close());

  it('registers once per name, ignoring case', async () => {
    expect(await db.createUser(ace, 'secret123')).toMatchObject({ username: ace, rating: 1000 });
    expect(await db.createUser(ace.toLowerCase(), 'secret123')).toBeNull();
  });

  it('logs in with the right password only and never returns the hash', async () => {
    const user = await db.checkLogin(ace.toUpperCase(), 'secret123');
    expect(Object.keys(user!).sort()).toEqual(['draws', 'id', 'losses', 'rating', 'username', 'wins']);
    expect(await db.checkLogin(ace, 'wrong')).toBeNull();
    expect(await db.checkLogin('nobody', 'secret123')).toBeNull();
  });

  it('keeps a session until logout', async () => {
    const user = (await db.checkLogin(ace, 'secret123'))!;
    const token = await db.createSession(user.id);
    expect((await db.userForSession(token))!.username).toBe(ace);
    await db.deleteSession(token);
    expect(await db.userForSession(token)).toBeNull();
  });

  it('saves a match and both ratings', async () => {
    const a = (await db.checkLogin(ace, 'secret123'))!;
    const b = (await db.createUser(`Bo_${tag}`, 'secret123'))!;
    const token = await db.createSession(a.id);
    db.recordMatch({ p1: a.id, p2: b.id, s1: 9, s2: 4, winner: a.id, deltas: [16, -16], feed: [] });
    expect(await db.userForSession(token)).toMatchObject({ rating: 1016, wins: 1, losses: 0 });
    expect(await db.recentMatches(b.id)).toMatchObject([{ s1: 9, s2: 4, winner: a.id, n1: ace }]);
    expect((await db.leaderboard()).map((u) => u.id)).toEqual(expect.arrayContaining([a.id, b.id]));
  });

  it('keeps one daily run per player per day', async () => {
    const a = (await db.checkLogin(ace, 'secret123'))!;
    const day = `test-${tag}`;
    db.recordDaily(a.id, day, { score: 12, links: 6, strikes: 3, feed: [] });
    db.recordDaily(a.id, day, { score: 99, links: 10, strikes: 0, feed: [] });
    const board = await db.daily(day, a.id);
    expect(board.players).toEqual([{ username: ace, score: 12, links: 6, strikes: 3 }]);
    expect(board.mine).toMatchObject({ score: 12, feed: [] });
    expect((await db.daily(day, null)).mine).toBeNull();
  });
});
