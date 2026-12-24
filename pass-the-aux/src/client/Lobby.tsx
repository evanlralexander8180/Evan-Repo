import { useEffect, useRef, useState } from 'react';
import { RULES } from '../shared/rules';
import type { LobbyRoom, User } from '../shared/types';
import { api, socket } from './net';

const seated = (r: LobbyRoom) => r.sides.flatMap((s) => s.players);

export function Lobby({ user, needLogin }: { user: User | null; needLogin: () => void }) {
  const [rooms, setRooms] = useState<LobbyRoom[]>([]);
  const [code, setCode] = useState('');
  const creating = useRef(false);

  useEffect(() => {
    const enter = () => socket.emit('lobby:enter');
    const created = (room: { code: string }) => {
      if (creating.current) location.hash = `#/room/${room.code}`;
    };
    socket.on('lobby', setRooms);
    socket.on('connect', enter);
    socket.on('room', created); // the server seats you, then we follow it there
    if (socket.connected) enter();
    return () => {
      socket.off('lobby', setRooms);
      socket.off('connect', enter);
      socket.off('room', created);
    };
  }, []);

  const open = rooms.filter((r) => r.status === 'waiting');
  const live = rooms.filter((r) => r.status === 'playing');

  function create(mode: 'solo' | 'teams') {
    if (!user) return needLogin();
    creating.current = true;
    socket.emit('room:create', mode);
  }

  return (
    <div className="lobby">
      <section className="hero">
        <h1>
          One song leads<br />to the next.
        </h1>
        <p>
          Trade songs back and forth. Every pick has to connect to the last one by artist or by a word in the title.
          Land a sample and the bonus is yours.
        </p>
        <div className="hero-actions">
          <button className="primary" data-testid="create" onClick={() => create('solo')}>Start a battle</button>
          <button className="ghost bigghost" data-testid="create-teams" onClick={() => create('teams')}>Team battle</button>
          <a className="ghost bigghost" href="#/solo" data-testid="solo-link">Play solo</a>
          <form
            className="join"
            onSubmit={(e) => {
              e.preventDefault();
              if (code.length === 4) location.hash = `#/room/${code.toUpperCase()}`;
            }}
          >
            <input
              aria-label="Room code"
              placeholder="CODE"
              value={code}
              maxLength={4}
              onChange={(e) => setCode(e.target.value.replace(/[^a-zA-Z]/g, '').toUpperCase())}
            />
            <button className="ghost" disabled={code.length !== 4}>Join</button>
          </form>
        </div>
      </section>

      <section className="cols">
        <div>
          <h2>Live now</h2>
          {live.length === 0 && <p className="empty">No battles on right now. Start one and send a friend the code.</p>}
          {live.map((r) => (
            <a key={r.code} className="roomcard live" href={`#/room/${r.code}`}>
              <span className="vs">
                <b className="p0">{r.sides[0].name}</b> <em>{r.sides[0].score}</em>
                <i>vs</i>
                <em>{r.sides[1].score}</em> <b className="p1">{r.sides[1].name}</b>
              </span>
              <span className="meta">{r.spectators} watching · Watch</span>
            </a>
          ))}
          <h2>Open rooms</h2>
          {open.length === 0 && <p className="empty">Nobody is waiting for an opponent. <a href="#/solo">Run today's chain</a> while you wait.</p>}
          {open.map((r) => (
            <a key={r.code} className="roomcard" href={`#/room/${r.code}`}>
              <span className="vs">
                <b className="p0">{seated(r)[0].name}</b> <i>{r.teams ? 'Team battle' : seated(r)[0].rating}</i>
              </span>
              <span className="meta">
                {r.teams
                  ? `${seated(r).length} of ${RULES.teamMax * 2} in · Join`
                  : seated(r).length < 2 ? 'Needs an opponent · Join' : 'About to start · Watch'}
              </span>
            </a>
          ))}
        </div>

        <div className="rules">
          <h2>How it scores</h2>
          <table>
            <tbody>
              <tr><td>Same artist, or a member of the group</td><td>+{RULES.points.artist}</td></tr>
              <tr><td>Shared word in the title</td><td>+{RULES.points.title}</td></tr>
              <tr><td>Answer inside {RULES.speedBonusSeconds} seconds</td><td>+{RULES.points.speed}</td></tr>
              <tr className="bonus"><td>Bonus: by an artist the last song sampled</td><td>+{RULES.sampleBonus.artist}</td></tr>
              <tr className="bonus"><td>Bonus: both songs sample the same record</td><td>+{RULES.sampleBonus.shared}</td></tr>
              <tr className="bonus"><td>Bonus: one song samples the other</td><td>+{RULES.sampleBonus.direct}</td></tr>
            </tbody>
          </table>
          <ul>
            <li>{RULES.turnSeconds} seconds a turn, {RULES.turnsPerSide} turns each.</li>
            <li>Team battles: up to {RULES.teamMax} a side. Teammates take turns and share the score, turns, and strikes. No rating change.</li>
            <li>No connection or no answer is a strike. {RULES.maxStrikes} strikes and you lose.</li>
            <li>Search by song or artist. Close spelling is fine.</li>
            <li>An artist or word can score {RULES.maxInARow === 2 ? 'twice' : `${RULES.maxInARow} times`} in a row. Then it's off limits for {RULES.restTurns} turns, for both of you.</li>
            <li>Samples and group links work once a match.</li>
            <li>Samples pay only when they're documented in MusicBrainz. No votes, no arguments.</li>
          </ul>
        </div>
      </section>
    </div>
  );
}

export function Ranks({ me }: { me: User | null }) {
  const [players, setPlayers] = useState<User[] | null>(null);
  useEffect(() => {
    api<{ players: User[] }>('/api/leaderboard').then((d) => setPlayers(d.players)).catch(() => setPlayers([]));
  }, []);
  return (
    <div className="ranks">
      <h1>Ranks</h1>
      {players?.length === 0 && <p className="empty">No finished battles yet. The top spot is open.</p>}
      {players && players.length > 0 && (
        <table>
          <thead>
            <tr><th>#</th><th>Player</th><th>Rating</th><th>W</th><th>L</th><th>D</th></tr>
          </thead>
          <tbody>
            {players.map((p, i) => (
              <tr key={p.id} className={p.id === me?.id ? 'mine' : ''}>
                <td>{i + 1}</td><td>{p.username}</td><td>{p.rating}</td><td>{p.wins}</td><td>{p.losses}</td><td>{p.draws}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
