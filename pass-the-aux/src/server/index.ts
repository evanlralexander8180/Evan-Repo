import express from 'express';
import { createServer } from 'node:http';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { Server, type Socket } from 'socket.io';
import { GroupGraph, SampleGraph, withSamples } from '../shared/rules';
import type { ChatMessage, User } from '../shared/types';
import { dealer, starterTrack, today, warmStarters } from './daily';
import { loadGroups, loadSamples } from './data';
import { Accounts } from './db';
import { Room, ratingChange } from './game';
import { getTrack, provider, searchTracks } from './music';
import { Solo } from './solo';
import { page } from './page';
import { openStore } from './store';

const PORT = Number(process.env.PORT ?? 3000);
const PROD = process.env.NODE_ENV === 'production';
const COOKIE = 'pta_session';

const app = express();
app.set('trust proxy', 1);
app.use(express.json({ limit: '10kb' }));
const http = createServer(app);
const io = new Server(http, { destroyUpgrade: false }); // leave Vite's HMR socket alone in dev
const graphs = { samples: new SampleGraph(loadSamples()), groups: new GroupGraph(loadGroups()) };
const store = await openStore();
const db = new Accounts(store);
if (PROD && store.kind === 'sqlite') {
  console.warn('[db] DATABASE_URL is not set. Accounts are in a local file and may be lost when this host restarts.');
}

type Handler = (req: express.Request, res: express.Response) => Promise<unknown>;
/** Express 4 does not catch async errors on its own. */
const wrap = (fn: Handler): express.RequestHandler => (req, res) => {
  fn(req, res).catch((err) => {
    console.error(`[api] ${req.path}`, err);
    if (!res.headersSent) res.status(503).json({ error: "Can't reach the database. Try again in a moment." });
  });
};

/* ---------- auth ---------- */

function readCookie(header: string | undefined, name: string): string | undefined {
  for (const part of (header ?? '').split(';')) {
    const [k, ...v] = part.trim().split('=');
    if (k === name) return decodeURIComponent(v.join('='));
  }
  return undefined;
}

async function setSession(req: express.Request, res: express.Response, userId: number): Promise<void> {
  const token = await db.createSession(userId);
  const secure = req.secure ? '; Secure' : '';
  res.setHeader('Set-Cookie', `${COOKIE}=${token}; HttpOnly; SameSite=Lax; Path=/; Max-Age=${30 * 24 * 3600}${secure}`);
}

const attempts = new Map<string, { n: number; at: number }>();
function tooMany(ip: string): boolean {
  const now = Date.now();
  const a = attempts.get(ip);
  if (!a || now - a.at > 10 * 60 * 1000) {
    attempts.set(ip, { n: 1, at: now });
    return false;
  }
  a.n += 1;
  return a.n > 30;
}

function credentials(req: express.Request): { username: string; password: string } | string {
  const username = String(req.body?.username ?? '').trim();
  const password = String(req.body?.password ?? '');
  if (!/^[A-Za-z0-9_]{3,16}$/.test(username)) return 'Username must be 3 to 16 letters, numbers, or underscores.';
  if (password.length < 6 || password.length > 200) return 'Password must be at least 6 characters.';
  return { username, password };
}

app.post('/api/register', wrap(async (req, res) => {
  if (tooMany(req.ip ?? '')) return res.status(429).json({ error: 'Too many attempts. Try again in a few minutes.' });
  const c = credentials(req);
  if (typeof c === 'string') return res.status(400).json({ error: c });
  const user = await db.createUser(c.username, c.password);
  if (!user) return res.status(409).json({ error: 'That username is taken.' });
  await setSession(req, res, user.id);
  res.json({ user });
}));

app.post('/api/login', wrap(async (req, res) => {
  if (tooMany(req.ip ?? '')) return res.status(429).json({ error: 'Too many attempts. Try again in a few minutes.' });
  const user = await db.checkLogin(String(req.body?.username ?? '').trim(), String(req.body?.password ?? ''));
  if (!user) return res.status(401).json({ error: 'Wrong username or password.' });
  await setSession(req, res, user.id);
  res.json({ user });
}));

app.post('/api/logout', wrap(async (req, res) => {
  const token = readCookie(req.headers.cookie, COOKIE);
  if (token) await db.deleteSession(token);
  res.setHeader('Set-Cookie', `${COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0`);
  res.json({ ok: true });
}));

app.get('/api/me', wrap(async (req, res) => {
  const user = await db.userForSession(readCookie(req.headers.cookie, COOKIE));
  res.json({ user, matches: user ? await db.recentMatches(user.id) : [] });
}));

app.get('/api/leaderboard', wrap(async (_req, res) => res.json({ players: await db.leaderboard() })));

app.get('/api/daily', wrap(async (req, res) => {
  const user = await db.userForSession(readCookie(req.headers.cookie, COOKIE));
  const board = await db.daily(today(), user?.id ?? null);
  if (board.mine) board.mine.feed = withSamples(board.mine.feed, graphs.samples);
  res.json(board);
}));

// Host health check. Stays off the database so checks don't keep a sleeping one awake.
app.get('/api/health', (_req, res) => res.json({ ok: true, accounts: store.kind, music: provider }));

app.get('/api/search', async (req, res) => {
  res.json(await searchTracks(String(req.query.q ?? '')));
});

/* ---------- rooms ---------- */

const rooms = new Map<string, Room>();

function sendLobby(only?: Socket): void {
  const list = [...rooms.values()].filter((r) => r.players.some((p) => p.connected)).map((r) => r.lobbyView());
  if (only) only.emit('lobby', list);
  else io.to('lobby').emit('lobby', list);
}

const hooks = {
  onChange(room: Room) {
    io.to(`room:${room.code}`).emit('room', room.view());
    sendLobby();
  },
  onFinish(room: Room): [number, number] | null {
    if (room.teams) return null; // ranks are a one-on-one record
    const [a, b] = [room.on(0)[0], room.on(1)[0]];
    const deltas = ratingChange(room);
    db.recordMatch({
      p1: a.id,
      p2: b.id,
      s1: room.sides[0].score,
      s2: room.sides[1].score,
      winner: room.winner === -1 ? null : [a, b][room.winner!].id,
      deltas,
      feed: room.feed,
    });
    // Keep connected players' ratings current for the next room they open.
    for (const sock of io.sockets.sockets.values()) {
      const user = (sock.data as Session).user;
      const p = user && room.player(user.id);
      if (user && p) user.rating = p.rating + deltas[p.side];
    }
    return deltas;
  },
};

function newRoom(teams: boolean): Room {
  const letters = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
  let code = '';
  do {
    code = Array.from({ length: 4 }, () => letters[Math.floor(Math.random() * letters.length)]).join('');
  } while (rooms.has(code));
  const room = new Room(code, graphs, hooks, teams);
  rooms.set(code, room);
  return room;
}

function dropRoom(room: Room): void {
  room.dispose();
  rooms.delete(room.code);
  io.to(`room:${room.code}`).emit('closed');
  sendLobby();
}

// Sweep rooms nobody is in anymore. A waiting room is kept a while, since its host may be off texting the code.
setInterval(() => {
  for (const room of rooms.values()) {
    const empty = (io.sockets.adapter.rooms.get(`room:${room.code}`)?.size ?? 0) === 0;
    const keep = room.status === 'waiting' ? 10 * 60_000 : 60_000;
    if (empty && room.status !== 'playing' && Date.now() - room.lastActive > keep) dropRoom(room);
  }
  for (const [id, run] of solos) {
    if (run.finishedAt && Date.now() - run.finishedAt > 10 * 60_000) solos.delete(id);
  }
}, 30_000).unref();

/* ---------- solo runs ---------- */

/** One run per player at a time. The clock keeps going if they close the page. */
const solos = new Map<number, Solo>();

const soloHooks = {
  onChange(run: Solo) {
    io.to(`solo:${run.userId}`).emit('solo', run.view());
  },
  onFinish(run: Solo) {
    if (run.day) db.recordDaily(run.userId, run.day, run);
  },
};

/** Starts a run, or picks a live one back up. Returns a message when it can't. */
async function startSolo(userId: number, daily: boolean): Promise<string | null> {
  const resume = () => {
    const live = solos.get(userId);
    // A daily run can't be dodged by starting practice. Practice can be dropped any time.
    if (live?.status !== 'playing' || (daily && !live.day)) return false;
    soloHooks.onChange(live);
    return true;
  };
  if (resume()) return null;
  const day = daily ? today() : null;
  if (day && (await db.daily(day, userId)).mine) return "You already ran today's chain. A new one drops at midnight Eastern.";
  const at = dealer(day);
  const starter = await starterTrack(at(0));
  if (resume()) return null; // a second tap got here first
  solos.get(userId)?.dispose();
  const run = new Solo(userId, day, starter, graphs, { at, load: starterTrack }, soloHooks);
  solos.set(userId, run);
  soloHooks.onChange(run);
  return null;
}

/* ---------- sockets ---------- */

interface Session {
  user: User | null;
  code: string | null;
  role: 'player' | 'spectator' | null;
  lastChat: number;
}

function countSpectators(room: Room): void {
  let n = 0;
  for (const id of io.sockets.adapter.rooms.get(`room:${room.code}`) ?? []) {
    if ((io.sockets.sockets.get(id)?.data as Session | undefined)?.role === 'spectator') n += 1;
  }
  room.spectators = n;
}

/** True when this user has no other socket seated in the room (a second tab, say). */
function lastSeat(socket: Socket, room: Room, userId: number): boolean {
  for (const id of io.sockets.adapter.rooms.get(`room:${room.code}`) ?? []) {
    if (id === socket.id) continue;
    const s = io.sockets.sockets.get(id)?.data as Session | undefined;
    if (s?.role === 'player' && s.user?.id === userId) return false;
  }
  return true;
}

// Read the user fresh from the session cookie on every connect, before any event is handled.
io.use((socket, next) => {
  db.userForSession(readCookie(socket.handshake.headers.cookie, COOKIE)).then(
    (user) => {
      (socket.data as Session).user = user;
      next();
    },
    (err) => {
      console.error('[socket] session lookup failed', err);
      next(new Error('database unavailable'));
    },
  );
});

io.on('connection', (socket) => {
  const s = socket.data as Session;
  s.code = null;
  s.role = null;
  s.lastChat = 0;
  if (s.user) socket.join(`solo:${s.user.id}`);

  const fail = (msg: string) => socket.emit('oops', msg);
  const room = () => (s.code ? rooms.get(s.code) : undefined);

  function exit(explicit: boolean): void {
    const r = room();
    const role = s.role;
    if (s.code) socket.leave(`room:${s.code}`);
    s.code = null;
    s.role = null;
    if (!r) return;
    if (role === 'player' && s.user && lastSeat(socket, r, s.user.id)) {
      if (!explicit) r.setConnected(s.user.id, false);
      else if (r.leave(s.user.id)) return dropRoom(r);
    }
    countSpectators(r);
    r.changed();
  }

  function enter(r: Room, role: 'player' | 'spectator'): void {
    exit(true);
    socket.leave('lobby');
    socket.join(`room:${r.code}`);
    s.code = r.code;
    s.role = role;
    countSpectators(r);
    r.changed();
  }

  socket.on('lobby:enter', () => {
    exit(true);
    socket.join('lobby');
    sendLobby(socket);
  });

  socket.on('room:create', (mode: unknown) => {
    if (!s.user) return fail('Log in to start a battle.');
    const r = newRoom(mode === 'teams');
    r.join(s.user);
    enter(r, 'player');
  });

  socket.on('room:join', (code: unknown) => {
    const r = rooms.get(String(code).toUpperCase());
    if (!r) return fail('No room with that code.');
    if (s.code === r.code) return void socket.emit('room', r.view());
    if (s.user && !r.join(s.user)) return enter(r, 'player');
    enter(r, 'spectator'); // full room, live battle, or a guest: watch it
  });

  /** In a team battle: pick a side, switch sides before it starts, or step in from the crowd at any time. */
  socket.on('room:side', (side: unknown) => {
    const r = room();
    if (!r?.teams || (side !== 0 && side !== 1)) return;
    if (!s.user) return fail('Log in to join a team.');
    const err = r.join(s.user, side);
    if (err) return fail(err);
    s.role = 'player';
    countSpectators(r);
    r.changed();
  });

  socket.on('room:regroup', () => {
    const r = room();
    if (!r || !s.user) return;
    const err = r.regroup(s.user.id);
    if (err) fail(err);
  });

  socket.on('room:leave', () => {
    exit(true);
    socket.join('lobby');
    sendLobby(socket);
  });

  socket.on('game:start', () => {
    const r = room();
    if (!r || !s.user) return;
    const err = r.start(s.user.id);
    if (err) fail(err);
  });

  // The client sends this as soon as a song is selected, so the lookup is done before Play is pressed.
  socket.on('game:pick', (trackId: unknown) => {
    if (s.user) void getTrack(String(trackId ?? ''));
  });

  socket.on('game:play', async (trackId: unknown) => {
    const r = room();
    if (!r || !s.user || s.role !== 'player') return;
    const at = Date.now();
    const track = await getTrack(String(trackId ?? ''));
    if (!track) return fail("Couldn't load that song. Search again.");
    const err = r.play(s.user.id, track, at);
    if (err) fail(err);
  });

  socket.on('solo:start', async (mode: unknown) => {
    if (!s.user) return fail('Log in to run a chain.');
    try {
      const err = await startSolo(s.user.id, mode === 'daily');
      if (err) fail(err);
    } catch (err) {
      console.error('[solo] could not start', err);
      fail("Can't reach the database. Try again in a moment.");
    }
  });

  /** Sent when the page opens: shows a run that is still going, or null. */
  socket.on('solo:resume', () => {
    const run = s.user ? solos.get(s.user.id) : undefined;
    socket.emit('solo', run?.status === 'playing' ? run.view() : null);
  });

  socket.on('solo:play', async (trackId: unknown) => {
    const run = s.user ? solos.get(s.user.id) : undefined;
    if (!run) return fail('That run is over. Start a new one.');
    const at = Date.now();
    const track = await getTrack(String(trackId ?? ''));
    if (!track) return fail("Couldn't load that song. Search again.");
    const err = run.play(track, at);
    if (err) fail(err);
  });

  socket.on('chat', (text: unknown, teamOnly: unknown) => {
    const r = room();
    if (!r) return;
    if (!s.user) return fail('Log in to chat.');
    const clean = String(text ?? '').trim().slice(0, 200);
    if (!clean || Date.now() - s.lastChat < 700) return;
    s.lastChat = Date.now();
    const msg: ChatMessage = { name: s.user.username, text: clean, role: s.role ?? 'spectator', at: Date.now() };
    const side = r.teams && teamOnly === true ? r.player(s.user.id)?.side : undefined;
    if (side === undefined) return void io.to(`room:${r.code}`).emit('chat', msg);
    for (const id of io.sockets.adapter.rooms.get(`room:${r.code}`) ?? []) {
      const sock = io.sockets.sockets.get(id);
      const reader = (sock?.data as Session | undefined)?.user;
      if (reader && r.player(reader.id)?.side === side) sock!.emit('chat', { ...msg, team: true });
    }
  });

  socket.on('react', (emoji: unknown) => {
    const r = room();
    if (!r || !['🔥', '😂', '💀', '👏', '🗑️'].includes(String(emoji))) return;
    if (Date.now() - s.lastChat < 300) return;
    s.lastChat = Date.now();
    io.to(`room:${r.code}`).emit('react', emoji);
  });

  socket.on('disconnect', () => exit(false));
});

/* ---------- client ---------- */

if (PROD) {
  const dist = resolve('dist');
  if (!existsSync(dist)) throw new Error('Run "npm run build" before "npm start".');
  const html = readFileSync(resolve(dist, 'index.html'), 'utf8');
  app.use(express.static(dist, { index: false }));
  // An invite link is /r/CODE. The page sends the player to the room, and the tags make the preview in a text message.
  app.get('*', (req, res) => {
    const origin = process.env.RENDER_EXTERNAL_URL ?? `${req.protocol}://${req.get('host')}`;
    const code = /^\/r\/([A-Za-z]{4})$/.exec(req.path)?.[1].toUpperCase();
    const room = code ? rooms.get(code) : undefined;
    res.set('Cache-Control', 'no-cache').type('html').send(page(html, origin, room?.lobbyView()));
  });
} else {
  const { createServer: createVite } = await import('vite');
  const vite = await createVite({ server: { middlewareMode: true, hmr: { server: http } }, appType: 'spa' });
  app.use(vite.middlewares);
}

http.listen(PORT, () => console.log(`Play Cousins is live on http://localhost:${PORT}`));
void warmStarters();
