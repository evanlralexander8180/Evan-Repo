import express from 'express';
import { createServer } from 'node:http';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { Server, type Socket } from 'socket.io';
import { SAMPLES } from '../../data/samples';
import { SampleGraph } from '../shared/rules';
import type { ChatMessage, SampleKind, User } from '../shared/types';
import * as db from './db';
import { Room, ratingChange } from './game';
import { getTrack, searchTracks } from './music';

const PORT = Number(process.env.PORT ?? 3000);
const PROD = process.env.NODE_ENV === 'production';
const COOKIE = 'pta_session';

const app = express();
app.set('trust proxy', 1);
app.use(express.json({ limit: '10kb' }));
const http = createServer(app);
const io = new Server(http, { destroyUpgrade: false }); // leave Vite's HMR socket alone in dev
const graph = new SampleGraph(SAMPLES);

/* ---------- auth ---------- */

function readCookie(header: string | undefined, name: string): string | undefined {
  for (const part of (header ?? '').split(';')) {
    const [k, ...v] = part.trim().split('=');
    if (k === name) return decodeURIComponent(v.join('='));
  }
  return undefined;
}

function setSession(req: express.Request, res: express.Response, userId: number): void {
  const token = db.createSession(userId);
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

app.post('/api/register', (req, res) => {
  if (tooMany(req.ip ?? '')) return res.status(429).json({ error: 'Too many attempts. Try again in a few minutes.' });
  const c = credentials(req);
  if (typeof c === 'string') return res.status(400).json({ error: c });
  const user = db.createUser(c.username, c.password);
  if (!user) return res.status(409).json({ error: 'That username is taken.' });
  setSession(req, res, user.id);
  res.json({ user });
});

app.post('/api/login', (req, res) => {
  if (tooMany(req.ip ?? '')) return res.status(429).json({ error: 'Too many attempts. Try again in a few minutes.' });
  const user = db.checkLogin(String(req.body?.username ?? '').trim(), String(req.body?.password ?? ''));
  if (!user) return res.status(401).json({ error: 'Wrong username or password.' });
  setSession(req, res, user.id);
  res.json({ user });
});

app.post('/api/logout', (req, res) => {
  const token = readCookie(req.headers.cookie, COOKIE);
  if (token) db.deleteSession(token);
  res.setHeader('Set-Cookie', `${COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0`);
  res.json({ ok: true });
});

app.get('/api/me', (req, res) => {
  const user = db.userForSession(readCookie(req.headers.cookie, COOKIE));
  res.json({ user, matches: user ? db.recentMatches(user.id) : [] });
});

app.get('/api/leaderboard', (_req, res) => res.json({ players: db.leaderboard() }));

app.get('/api/search', async (req, res) => {
  res.json(await searchTracks(String(req.query.q ?? '')));
});

/* ---------- rooms ---------- */

const rooms = new Map<string, Room>();

function sendLobby(only?: Socket): void {
  const list = [...rooms.values()].filter((r) => r.players.length > 0).map((r) => r.lobbyView());
  if (only) only.emit('lobby', list);
  else io.to('lobby').emit('lobby', list);
}

const hooks = {
  onChange(room: Room) {
    io.to(`room:${room.code}`).emit('room', room.view());
    sendLobby();
  },
  onFinish(room: Room): [number, number] | null {
    const [a, b] = room.players;
    const deltas = ratingChange(room);
    try {
      db.recordMatch({
        p1: a.id,
        p2: b.id,
        s1: a.score,
        s2: b.score,
        winner: room.winner === -1 ? null : room.players[room.winner!].id,
        deltas,
        feed: room.feed,
      });
      return deltas;
    } catch (err) {
      console.error('[match] could not save result', err);
      return null;
    }
  },
};

function newRoom(): Room {
  const letters = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
  let code = '';
  do {
    code = Array.from({ length: 4 }, () => letters[Math.floor(Math.random() * letters.length)]).join('');
  } while (rooms.has(code));
  const room = new Room(code, graph, hooks);
  rooms.set(code, room);
  return room;
}

function dropRoom(room: Room): void {
  room.dispose();
  rooms.delete(room.code);
  io.to(`room:${room.code}`).emit('closed');
  sendLobby();
}

// Sweep rooms nobody is in anymore.
setInterval(() => {
  for (const room of rooms.values()) {
    const empty = (io.sockets.adapter.rooms.get(`room:${room.code}`)?.size ?? 0) === 0;
    const live = room.status === 'playing' || room.status === 'voting';
    if (empty && !live && Date.now() - room.lastActive > 60_000) dropRoom(room);
  }
}, 30_000).unref();

/* ---------- sockets ---------- */

interface Session {
  user: User | null;
  code: string | null;
  role: 'player' | 'spectator' | null;
  lastChat: number;
}

const KINDS: SampleKind[] = ['direct', 'shared', 'artist'];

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

io.on('connection', (socket) => {
  const s = socket.data as Session;
  // Read the user fresh from the session cookie on every connect.
  s.user = db.userForSession(readCookie(socket.handshake.headers.cookie, COOKIE));
  s.code = null;
  s.role = null;
  s.lastChat = 0;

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
      if (explicit) {
        if (r.leave(s.user.id)) return dropRoom(r);
      } else {
        const waitingAlone = r.status === 'waiting';
        if (waitingAlone ? r.leave(s.user.id) : (r.setConnected(s.user.id, false), false)) return dropRoom(r);
      }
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

  socket.on('room:create', () => {
    if (!s.user) return fail('Log in to start a battle.');
    const fresh = db.getUser(s.user.id)!;
    const r = newRoom();
    r.join(fresh);
    enter(r, 'player');
  });

  socket.on('room:join', (code: unknown) => {
    const r = rooms.get(String(code).toUpperCase());
    if (!r) return fail('No room with that code.');
    if (s.code === r.code) return void socket.emit('room', r.view());
    if (s.user) {
      const fresh = db.getUser(s.user.id)!;
      const err = r.join(fresh);
      if (!err) return enter(r, 'player');
      if (r.status === 'waiting' && r.players.length < 2) return fail(err);
    }
    enter(r, 'spectator'); // full room, live battle, or a guest: watch it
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

  socket.on('game:play', async (msg: { trackId?: unknown; claim?: unknown }) => {
    const r = room();
    if (!r || !s.user || s.role !== 'player') return;
    const track = await getTrack(String(msg?.trackId ?? ''));
    if (!track) return fail("Couldn't load that song. Search again.");
    const claim = KINDS.includes(msg?.claim as SampleKind) ? (msg.claim as SampleKind) : null;
    const err = r.play(s.user.id, track, claim);
    if (err) fail(err);
  });

  socket.on('vote', (approve: unknown) => {
    const r = room();
    if (!r) return;
    // Logged-in voters are keyed by account so a second tab can't vote twice.
    const err = r.castVote(s.user ? `u${s.user.id}` : socket.id, s.user?.id ?? null, approve === true);
    if (err) fail(err);
  });

  socket.on('chat', (text: unknown) => {
    const r = room();
    if (!r) return;
    if (!s.user) return fail('Log in to chat.');
    const clean = String(text ?? '').trim().slice(0, 200);
    if (!clean || Date.now() - s.lastChat < 700) return;
    s.lastChat = Date.now();
    const msg: ChatMessage = { name: s.user.username, text: clean, role: s.role ?? 'spectator', at: Date.now() };
    io.to(`room:${r.code}`).emit('chat', msg);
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
  app.use(express.static(dist));
  app.get('*', (_req, res) => res.sendFile(resolve(dist, 'index.html')));
} else {
  const { createServer: createVite } = await import('vite');
  const vite = await createVite({ server: { middlewareMode: true, hmr: { server: http } }, appType: 'spa' });
  app.use(vite.middlewares);
}

http.listen(PORT, () => console.log(`Pass the Aux is live on http://localhost:${PORT}`));
