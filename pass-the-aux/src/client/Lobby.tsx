import { useEffect, useRef, useState } from 'react';
import { RULES } from '../shared/rules';
import type { LobbyRoom, User } from '../shared/types';
import { api, socket } from './net';
import { Sleeves, Stage, Title } from './Stage';
import { learned, Tutorial } from './Tutorial';

const seated = (r: LobbyRoom) => r.sides.flatMap((s) => s.players);

export function Lobby({ user, needLogin }: { user: User | null; needLogin: () => void }) {
  const [rooms, setRooms] = useState<LobbyRoom[]>([]);
  const [code, setCode] = useState('');
  const creating = useRef(false);
  const [learning, setLearning] = useState<'solo' | 'teams' | 'just looking' | null>(null);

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
    if (!learned(user)) return setLearning(mode);
    creating.current = true;
    socket.emit('room:create', mode);
  }

  if (learning) {
    const looking = learning === 'just looking';
    return (
      <Tutorial
        kind="battle"
        go={looking ? 'Got it' : learning === 'teams' ? 'Open the team room' : 'Start a battle'}
        done={() => {
          setLearning(null);
          if (looking) return;
          creating.current = true;
          socket.emit('room:create', learning);
        }}
      />
    );
  }

  return (
    <div className="lobby">
      <Stage size="page" curve={<Sleeves />}>
        <div className="middle"><Title text="One song leads to the next." /></div>
      </Stage>
      <div className="under">
        <button className="primary wide" data-testid="create" onClick={() => create('solo')}>Start a battle</button>
        <div className="lines tap">
          <button className="line" data-testid="create-teams" onClick={() => create('teams')}><span>Team battle</span><span>Up to {RULES.teamMax} a side</span></button>
          <a className="line" href="#/solo" data-testid="solo-link"><span>Play solo</span><span>Today’s chain</span></a>
          <form
            className="line join"
            onSubmit={(e) => {
              e.preventDefault();
              if (code.length === 4) location.hash = `#/room/${code.toUpperCase()}`;
            }}
          >
            <label htmlFor="code">Join a room</label>
            <span>
              <input
                id="code"
                aria-label="Room code"
                placeholder="CODE"
                autoComplete="off"
                value={code}
                maxLength={4}
                onChange={(e) => setCode(e.target.value.replace(/[^a-zA-Z]/g, '').toUpperCase())}
              />
              <button className="ghost" disabled={code.length !== 4}>Join</button>
            </span>
          </form>
          <a className="line" href="#/ranks"><span>Ranks</span><span>{user ? `You’re at ${user.rating}` : 'Who’s on top'}</span></a>
          <button className="line" data-testid="howto" onClick={() => setLearning('just looking')}><span>How to play</span><span>30 seconds</span></button>
        </div>

        {live.length > 0 && <h2>Live now</h2>}
        <div className="lines tap">
          {live.map((r) => (
            <a key={r.code} className="line" href={`#/room/${r.code}`}>
              <span>{r.sides[0].name} <b>{r.sides[0].score}</b>, {r.sides[1].name} <b>{r.sides[1].score}</b></span>
              <span>{r.teams && seated(r).length < RULES.teamMax * 2 ? 'Join or watch' : 'Watch'}</span>
            </a>
          ))}
        </div>
        {open.length > 0 && <h2>Open rooms</h2>}
        <div className="lines tap">
          {open.map((r) => (
            <a key={r.code} className="line" href={`#/room/${r.code}`}>
              <span>{seated(r)[0].name}{r.teams ? '’s team battle' : `, ${seated(r)[0].rating}`}</span>
              <span>
                {r.teams ? `${seated(r).length} of ${RULES.teamMax * 2} in, join` : seated(r).length < 2 ? 'Join' : 'About to start'}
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
              <tr><td>Every {RULES.secondsPerPoint} seconds left when you play a song</td><td>+1</td></tr>
              <tr><td>Answer inside {RULES.speedBonusSeconds} seconds</td><td>+{RULES.points.speed}</td></tr>
              <tr className="bonus"><td>Bonus: by an artist the last song sampled</td><td>+{RULES.sampleBonus.artist}</td></tr>
              <tr className="bonus"><td>Bonus: both songs sample the same record</td><td>+{RULES.sampleBonus.shared}</td></tr>
              <tr className="bonus"><td>Bonus: one song samples the other, the original</td><td>+{RULES.sampleBonus.direct}</td></tr>
            </tbody>
          </table>
          <ul>
            <li>{RULES.turnSeconds} seconds a turn, {RULES.turnsPerSide} turns each.</li>
            <li>Team battles: up to {RULES.teamMax} a side. Teammates take turns and share the score, turns, and strikes. No rating change.</li>
            <li>No connection or no answer is a strike. {RULES.maxStrikes} strikes and you lose.</li>
            <li>Search by song or artist. Close spelling is fine.</li>
            <li>An artist or word can score {RULES.maxInARow === 2 ? 'twice' : `${RULES.maxInARow} times`} in a row. Then it's off limits for {RULES.restTurns} turns, for both of you.</li>
            <li>Samples and group links work once a match. After two songs score for sharing a sample, the original can still score.</li>
            <li>Samples pay only when they're documented in MusicBrainz. No votes, no arguments.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}

export function Ranks({ me, logout }: { me: User | null; logout: () => void }) {
  const [players, setPlayers] = useState<User[] | null>(null);
  useEffect(() => {
    api<{ players: User[] }>('/api/leaderboard').then((d) => setPlayers(d.players)).catch(() => setPlayers([]));
  }, []);
  return (
    <div className="page">
      <Stage size="small">
        <div className="bar"><a className="link" href="#/">Home</a></div>
        <div className="middle"><Title text="Ranks" /></div>
      </Stage>
      <div className="under ranks">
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
      {me && <button className="grey wide" onClick={logout}>Log out</button>}
      </div>
    </div>
  );
}
