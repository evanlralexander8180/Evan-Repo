import { useEffect, useRef, useState } from 'react';
import { RULES } from '../shared/rules';
import type { ChatMessage, RoomView, User } from '../shared/types';
import { socket } from './net';
import { Blocked, Feed, NowPlaying, Picker, Strikes, useSecondsLeft } from './pieces';
import { RecapButton } from './Recap';
import type { Recap } from './share';

const REACTIONS = ['🔥', '😂', '💀', '👏', '🗑️'];

interface Props {
  code: string;
  user: User | null;
  needLogin: () => void;
  onResult: () => void;
}

export function Battle({ code, user, needLogin, onResult }: Props) {
  const [room, setRoom] = useState<RoomView | null>(null);
  const [offset, setOffset] = useState(0);
  const [chat, setChat] = useState<ChatMessage[]>([]);
  const [floats, setFloats] = useState<{ id: number; emoji: string; x: number }[]>([]);
  const [gone, setGone] = useState(false);

  useEffect(() => {
    const join = () => socket.emit('room:join', code);
    const onRoom = (r: RoomView) => {
      if (r.code !== code) return;
      setOffset(r.now - Date.now());
      setRoom(r);
    };
    const onChat = (m: ChatMessage) => setChat((c) => [...c.slice(-80), m]);
    const onReact = (emoji: string) => {
      const id = Math.random();
      setFloats((f) => [...f.slice(-12), { id, emoji, x: 10 + Math.random() * 80 }]);
      setTimeout(() => setFloats((f) => f.filter((x) => x.id !== id)), 1800);
    };
    const onClosed = () => setGone(true);
    socket.on('connect', join);
    socket.on('room', onRoom);
    socket.on('chat', onChat);
    socket.on('react', onReact);
    socket.on('closed', onClosed);
    if (socket.connected) join();
    return () => {
      socket.off('connect', join);
      socket.off('room', onRoom);
      socket.off('chat', onChat);
      socket.off('react', onReact);
      socket.off('closed', onClosed);
    };
  }, [code, user?.id]);

  const finished = room?.status === 'finished';
  useEffect(() => {
    if (finished) onResult();
  }, [finished, onResult]);

  if (gone) {
    return (
      <div className="center">
        <h1>This room closed.</h1>
        <a className="primary btn" href="#/">Back to battles</a>
      </div>
    );
  }
  if (!room) {
    return (
      <div className="center">
        <p className="empty">Finding room {code}…</p>
        <a className="link" href="#/">Back to battles</a>
      </div>
    );
  }

  const me = sideOf(room, user);
  const live = room.status === 'playing';
  const myTurn = live && !!user && room.up === user.id;
  const upName = room.sides.flatMap((s) => s.players).find((p) => p.id === room.up)?.name ?? '';
  const lastBy = room.feed.filter((f) => f.kind === 'play').at(-1)?.by ?? 0;

  function leave() {
    const last = room!.sides[me]?.players.filter((p) => p.connected).length === 1;
    const warning = room!.teams && !last ? 'Your team plays on without you. Leave anyway?' : 'Leaving now forfeits the battle. Leave anyway?';
    if (me >= 0 && live && !confirm(warning)) return;
    socket.emit('room:leave');
    location.hash = '#/';
  }

  return (
    <div className="battle">
      <div className="stagecol">
        <div className="roombar">
          <button className="link" onClick={leave}>← Leave</button>
          <span>
            Room <b data-testid="code">{room.code}</b> · {room.spectators} watching
          </span>
        </div>

        <Scoreboard room={room} user={user} offset={offset} />

        {room.status === 'waiting' && room.teams && <PickTeams room={room} me={me} user={user} needLogin={needLogin} />}
        {room.status === 'waiting' && !room.teams && <Waiting room={room} me={me} user={user} needLogin={needLogin} />}
        {live && room.current && (
          <NowPlaying track={room.current} by={lastBy} chip={room.freePlay ? 'Free aux: any song goes' : undefined} />
        )}
        {live && !room.current && (
          <div className="now empty-now">
            <p>{upName} opens with any song.</p>
          </div>
        )}
        {myTurn && (
          <Picker
            key={room.feed.length}
            heading={room.freePlay ? 'You have the aux. Play anything.' : 'Your move. Connect it.'}
            event="game:play"
          />
        )}
        {live && !myTurn && (
          <p className="status">
            {me < 0
              ? `${upName} has the aux.`
              : me === room.turn
                ? `${upName} is up for your team. Drop ideas in team chat.`
                : room.teams
                  ? `${upName} is up for the other team. Get your next pick ready.`
                  : 'Their move. Get your next pick ready.'}
          </p>
        )}
        {finished && <Result room={room} me={me} user={user} />}

        {live && <Blocked links={room.blocked} />}
        <Feed feed={room.feed} names={room.sides.map((s) => s.name)} />
      </div>

      <aside className="crowd">
        <div className="floats" aria-hidden="true">
          {floats.map((f) => (
            <span key={f.id} style={{ left: `${f.x}%` }}>{f.emoji}</span>
          ))}
        </div>
        <h2>The room</h2>
        <div className="reactions">
          {REACTIONS.map((e) => (
            <button key={e} onClick={() => socket.emit('react', e)} aria-label={`React ${e}`}>{e}</button>
          ))}
        </div>
        <Chat chat={chat} user={user} needLogin={needLogin} canTeam={room.teams && me >= 0} />
      </aside>
    </div>
  );
}

/* ---------- pieces ---------- */

function sideOf(room: RoomView, user: User | null): number {
  return user ? room.sides.findIndex((s) => s.players.some((p) => p.id === user.id)) : -1;
}

function Scoreboard({ room, user, offset }: { room: RoomView; user: User | null; offset: number }) {
  const left = useSecondsLeft(room.status === 'playing' ? room.deadline : null, offset);
  return (
    <div className="scoreboard">
      {room.sides.map((s, i) => {
        const active = room.status === 'playing' && room.turn === i;
        const solo = room.teams ? undefined : s.players[0];
        return (
          <div key={i} className={`side p${i} ${active ? 'active' : ''}`} data-testid={`side-${i}`}>
            {s.name ? (
              <>
                <div className="name">
                  {s.name}
                  {solo && solo.id === user?.id && <small> you</small>}
                  {solo && !solo.connected && <small className="away"> away</small>}
                </div>
                <div className="score" data-testid={`score-${i}`}>{s.score}</div>
                <div className="sub">
                  <Strikes n={s.strikes} />
                  <span>{s.turnsLeft} turns left</span>
                </div>
                {room.teams && room.status !== 'waiting' && (
                  <ul className="roster">
                    {s.players.map((p) => (
                      <li key={p.id} className={p.id === room.up ? 'up' : ''}>
                        {p.name}
                        {p.id === user?.id && <small> you</small>}
                        {!p.connected && <small className="away"> away</small>}
                      </li>
                    ))}
                  </ul>
                )}
              </>
            ) : (
              <div className="name open">Open seat</div>
            )}
          </div>
        );
      })}
      <div className={`clock ${room.status === 'playing' && left <= 10 ? 'hot' : ''}`} data-testid="clock">
        {room.status === 'playing' ? left : 'VS'}
      </div>
    </div>
  );
}

function PickTeams({ room, me, user, needLogin }: { room: RoomView; me: number; user: User | null; needLogin: () => void }) {
  const host = room.sides.flatMap((s) => s.players).find((p) => p.id === room.host);
  const ready = room.sides.every((s) => s.players.some((p) => p.connected));
  return (
    <div className="panel center">
      <h2>Pick your team</h2>
      <p>Up to {RULES.teamMax} a side. Send your people this code:</p>
      <div className="bigcode">{room.code}</div>
      <div className="teams">
        {room.sides.map((s, i) => (
          <div key={i} className={`team p${i}`} data-testid={`team-${i}`}>
            <b>{s.name}</b>
            <ul>
              {s.players.map((p) => (
                <li key={p.id}>
                  {p.name}
                  {p.id === user?.id && <small> you</small>}
                  {!p.connected && <small className="away"> away</small>}
                </li>
              ))}
              {s.players.length === 0 && <li className="empty">Nobody yet</li>}
            </ul>
            {me !== i && (
              <button
                className="ghost"
                data-testid={`join-${i}`}
                disabled={s.players.filter((p) => p.connected).length >= RULES.teamMax}
                onClick={() => (user ? socket.emit('room:side', i) : needLogin())}
              >
                {me < 0 ? 'Join' : 'Switch here'}
              </button>
            )}
          </div>
        ))}
      </div>
      {user && user.id === room.host ? (
        <>
          <button className="primary" data-testid="start" disabled={!ready} onClick={() => socket.emit('game:start')}>Start the battle</button>
          {!ready && <p className="hint">Each team needs at least one player.</p>}
        </>
      ) : (
        host && <p className="hint">{host.name} starts the battle when everyone is in.</p>
      )}
    </div>
  );
}

function Waiting({ room, me, user, needLogin }: { room: RoomView; me: number; user: User | null; needLogin: () => void }) {
  const full = room.sides.every((s) => s.players.length > 0);
  return (
    <div className="panel center">
      {!full && me >= 0 && (
        <>
          <h2>Waiting for an opponent</h2>
          <p>Send them this code:</p>
          <div className="bigcode">{room.code}</div>
        </>
      )}
      {!full && me < 0 && !user && (
        <>
          <h2>This seat is open</h2>
          <button className="primary" onClick={needLogin}>Log in to take it</button>
        </>
      )}
      {full && me >= 0 && (
        <>
          <h2>Both players are in</h2>
          <button className="primary" data-testid="start" onClick={() => socket.emit('game:start')}>Start the battle</button>
        </>
      )}
      {full && me < 0 && <h2>About to start</h2>}
    </div>
  );
}

function battleRecap(room: RoomView): Recap {
  const [a, b] = room.sides;
  const w = room.winner;
  const headline = w === null || w === -1 ? 'Dead even.' : `${room.sides[w].name} takes it.`;
  return {
    kicker: room.teams ? 'Team battle' : 'Battle recap',
    headline,
    scores: room.sides.map((s) => ({
      name: s.name,
      score: s.score,
      roster: room.teams ? s.players.map((p) => p.name).join(', ') : undefined,
    })),
    feed: room.feed,
    hideSongs: false,
    caption: `Pass the Aux: ${a.name} ${a.score}, ${b.name} ${b.score}. ${headline}`,
  };
}

function Result({ room, me, user }: { room: RoomView; me: number; user: User | null }) {
  const w = room.winner;
  const us = room.teams ? 'Your team' : 'You';
  const headline = w === -1 ? 'Dead even.' : me < 0 ? `${room.sides[w!].name} takes it.` : me === w ? `${us} took it.` : 'They got you.';
  const here = room.sides.every((s) => s.players.some((p) => p.connected));
  const isHost = !!user && user.id === room.host;
  const mine = room.sides[me]?.players.find((p) => p.id === user?.id);
  return (
    <div className="panel center result" data-testid="result-panel">
      <h2>{headline}</h2>
      <p className="final">
        <b className="p0">{room.sides[0].score}</b> to <b className="p1">{room.sides[1].score}</b>
      </p>
      {room.ratingDelta && mine && (
        <p className="hint">
          Rating {room.ratingDelta[me] >= 0 ? '+' : ''}
          {room.ratingDelta[me]} → {mine.rating}
        </p>
      )}
      <div className="recap-actions">
        {mine && here && (!room.teams || isHost) && (
          <button className="primary" data-testid="again" onClick={() => socket.emit('game:start')}>Run it back</button>
        )}
        {room.teams && isHost && (
          <button className="ghost" data-testid="regroup" onClick={() => socket.emit('room:regroup')}>Change teams</button>
        )}
        <RecapButton recap={battleRecap(room)} />
      </div>
      {mine && !here && <p className="hint">{room.teams ? 'The other team left the room.' : 'Your opponent left the room.'}</p>}
    </div>
  );
}

function Chat({ chat, user, needLogin, canTeam }: { chat: ChatMessage[]; user: User | null; needLogin: () => void; canTeam: boolean }) {
  const [text, setText] = useState('');
  const [teamOnly, setTeamOnly] = useState(true);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [chat.length]);
  return (
    <>
      <div className="chatlog" ref={box}>
        {chat.length === 0 && <p className="empty">Quiet in here. Say something.</p>}
        {chat.map((m, i) => (
          <p key={i} className={m.team ? 'teamonly' : ''}>
            {m.team && <span className="tag gold">team</span>} <b className={m.role}>{m.name}</b> {m.text}
          </p>
        ))}
      </div>
      {canTeam && (
        <div className="chatto" role="group" aria-label="Who sees your message">
          <button className={teamOnly ? 'on' : ''} aria-pressed={teamOnly} onClick={() => setTeamOnly(true)}>My team</button>
          <button className={teamOnly ? '' : 'on'} aria-pressed={!teamOnly} onClick={() => setTeamOnly(false)}>Everyone</button>
        </div>
      )}
      {user ? (
        <form
          className="chatform"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim()) socket.emit('chat', text, canTeam && teamOnly);
            setText('');
          }}
        >
          <input aria-label="Message" placeholder={canTeam && teamOnly ? 'Only your team sees this' : 'Talk your talk'} value={text} maxLength={200} onChange={(e) => setText(e.target.value)} />
          <button className="ghost">Send</button>
        </form>
      ) : (
        <button className="link" onClick={needLogin}>Log in to chat</button>
      )}
    </>
  );
}
