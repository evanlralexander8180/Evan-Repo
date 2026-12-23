import { useEffect, useRef, useState } from 'react';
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

  const me = user ? room.players.findIndex((p) => p.id === user.id) : -1;
  const live = room.status === 'playing';
  const myTurn = live && me === room.turn;
  const lastBy = room.feed.filter((f) => f.kind === 'play').at(-1)?.by ?? 0;

  function leave() {
    if (me >= 0 && live && !confirm('Leaving now forfeits the battle. Leave anyway?')) return;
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

        <Scoreboard room={room} me={me} offset={offset} />

        {room.status === 'waiting' && <Waiting room={room} me={me} user={user} needLogin={needLogin} />}
        {live && room.current && (
          <NowPlaying track={room.current} by={lastBy} chip={room.freePlay ? 'Free aux: any song goes' : undefined} />
        )}
        {live && !room.current && (
          <div className="now empty-now">
            <p>{room.players[room.turn].name} opens with any song.</p>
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
            {me >= 0 ? 'Their move. Get your next pick ready.' : `${room.players[room.turn].name} has the aux.`}
          </p>
        )}
        {finished && <Result room={room} me={me} />}

        {live && <Blocked links={room.blocked} />}
        <Feed feed={room.feed} names={room.players.map((p) => p.name)} />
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
        <Chat chat={chat} user={user} needLogin={needLogin} />
      </aside>
    </div>
  );
}

/* ---------- pieces ---------- */

function Scoreboard({ room, me, offset }: { room: RoomView; me: number; offset: number }) {
  const left = useSecondsLeft(room.status === 'playing' ? room.deadline : null, offset);
  return (
    <div className="scoreboard">
      {[0, 1].map((i) => {
        const p = room.players[i];
        const active = room.status === 'playing' && room.turn === i;
        return (
          <div key={i} className={`side p${i} ${active ? 'active' : ''}`} data-testid={`side-${i}`}>
            {p ? (
              <>
                <div className="name">
                  {p.name}
                  {me === i && <small> you</small>}
                  {!p.connected && <small className="away"> away</small>}
                </div>
                <div className="score" data-testid={`score-${i}`}>{p.score}</div>
                <div className="sub">
                  <Strikes n={p.strikes} />
                  <span>{p.turnsLeft} turns left</span>
                </div>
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

function Waiting({ room, me, user, needLogin }: { room: RoomView; me: number; user: User | null; needLogin: () => void }) {
  const full = room.players.length === 2;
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
  const [a, b] = room.players;
  const w = room.winner;
  const headline = w === null || w === -1 ? 'Dead even.' : `${room.players[w].name} takes it.`;
  return {
    kicker: 'Battle recap',
    headline,
    scores: [a, b],
    feed: room.feed,
    hideSongs: false,
    caption: `Pass the Aux: ${a.name} ${a.score}, ${b.name} ${b.score}. ${headline}`,
  };
}

function Result({ room, me }: { room: RoomView; me: number }) {
  const w = room.winner;
  const headline = w === -1 ? 'Dead even.' : me < 0 ? `${room.players[w!].name} takes it.` : me === w ? 'You took it.' : 'They got you.';
  const full = room.players.length === 2 && room.players.every((p) => p.connected);
  return (
    <div className="panel center result" data-testid="result-panel">
      <h2>{headline}</h2>
      <p className="final">
        <b className="p0">{room.players[0].score}</b> to <b className="p1">{room.players[1].score}</b>
      </p>
      {room.ratingDelta && me >= 0 && (
        <p className="hint">
          Rating {room.ratingDelta[me] >= 0 ? '+' : ''}
          {room.ratingDelta[me]} → {room.players[me].rating}
        </p>
      )}
      <div className="recap-actions">
        {me >= 0 && full && <button className="primary" onClick={() => socket.emit('game:start')}>Run it back</button>}
        <RecapButton recap={battleRecap(room)} />
      </div>
      {me >= 0 && !full && <p className="hint">Your opponent left the room.</p>}
    </div>
  );
}

function Chat({ chat, user, needLogin }: { chat: ChatMessage[]; user: User | null; needLogin: () => void }) {
  const [text, setText] = useState('');
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [chat.length]);
  return (
    <>
      <div className="chatlog" ref={box}>
        {chat.length === 0 && <p className="empty">Quiet in here. Say something.</p>}
        {chat.map((m, i) => (
          <p key={i}>
            <b className={m.role}>{m.name}</b> {m.text}
          </p>
        ))}
      </div>
      {user ? (
        <form
          className="chatform"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim()) socket.emit('chat', text);
            setText('');
          }}
        >
          <input aria-label="Message" placeholder="Talk your talk" value={text} maxLength={200} onChange={(e) => setText(e.target.value)} />
          <button className="ghost">Send</button>
        </form>
      ) : (
        <button className="link" onClick={needLogin}>Log in to chat</button>
      )}
    </>
  );
}
