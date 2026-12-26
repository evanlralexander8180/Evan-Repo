import { useEffect, useRef, useState } from 'react';
import { RULES } from '../shared/rules';
import type { ChatMessage, RoomView, User } from '../shared/types';
import { invite } from './invite';
import { Ask, Count, Hearing, lead, MomentCard, useMoment, useTicks } from './Moment';
import { socket } from './net';
import { Blocked, Feed, Line, Picker, Strikes, useSecondsLeft } from './pieces';
import { RecapButton } from './Recap';
import { ReplayCard, useReplay } from './Replay';
import { clock, songs, Stage, Title } from './Stage';
import type { Recap } from './share';
import { learned, Tutorial } from './Tutorial';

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
  const [searching, setSearching] = useState(false);
  const [asking, setAsking] = useState(false);
  // New players learn the game before they take the seat, so nobody can start the clock on them.
  const [ready, setReady] = useState(() => !user || learned(user));
  const left = useSecondsLeft(room?.status === 'playing' ? room.deadline : null, offset);

  useEffect(() => {
    if (user && !learned(user)) return setReady(false);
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code, user?.id, ready]);

  const finished = room?.status === 'finished';
  const plays = room?.feed.length ?? 0;
  useEffect(() => setSearching(false), [plays, finished]);
  useEffect(() => {
    if (!finished) return;
    onResult();
    scrollTo(0, 0);
  }, [finished, onResult]);

  const me = room ? sideOf(room, user) : -1;
  // Someone who sat down after the final song didn't win or lose it.
  const played = room?.sides[me]?.players.some((p) => p.id === user?.id && !p.next) ? me : -1;
  const live = room?.status === 'playing';
  const myTurn = live && !!user && room.up === user.id;
  const [moment, skip] = useMoment(room?.feed, (f) => f.who ?? room?.sides[f.by].name ?? '');
  const replay = useReplay(room?.feed, finished, played >= 0 && room?.winner === played);
  useTicks(left, myTurn);

  if (!ready) return <Tutorial kind="battle" go={`Go to room ${code}`} done={() => setReady(true)} />;
  if (gone) {
    return (
      <Stage size="page">
        <Title text="This room closed." />
        <a className="primary btn" href="#/">Back to battles</a>
      </Stage>
    );
  }
  if (!room) {
    return (
      <Stage size="page">
        <p>Finding room {code}…</p>
        <a className="link" href="#/">Back to battles</a>
      </Stage>
    );
  }

  const upName = room.sides.flatMap((s) => s.players).find((p) => p.id === room.up)?.name ?? '';
  const chain = replay ? replay.list.slice(0, replay.i + 1).map((b) => b.track) : songs(room.feed);
  const card = live && moment && !(searching && matchMedia('(max-width: 860px)').matches) ? moment : null;
  const mine = me >= 0 && me === room.turn;
  // The light's color belongs to the song, so this pill is what says whose turn it is.
  const whose = myTurn ? 'Your turn' : mine ? `${upName} is up` : `${upName}’s turn`;

  const last = room.sides[me]?.players.filter((p) => p.connected).length === 1;
  function leave() {
    socket.emit('room:leave');
    location.hash = '#/';
  }

  return (
    <div className={`battle ${searching && myTurn ? 'searching' : ''}`}>
      <div className="stagecol">
        <Stage
          track={room.status === 'waiting' ? null : replay ? chain.at(-1) : (room.current ?? chain.at(-1))}
          silent={!live}
          size={live ? 'play' : 'page'}
          chain={room.status === 'waiting' ? undefined : chain}
          left={live ? left : null}
          lead={lead(room.feed)}
          burst={moment?.at.kind === 'hit' ? { id: moment.id, power: moment.at.cousins ? 1 : 0.7 } : null}
        >
          <div className="bar">
            <button className="link" onClick={() => (me >= 0 && live ? setAsking(true) : leave())} aria-label="Leave">Leave</button>
            {live && <span className={`whose ${myTurn ? 'me' : mine ? 'ours' : ''}`} data-testid="whose">{whose}</span>}
            <span className="clock" data-testid="clock">{live ? clock(left) : ''}</span>
          </div>
          <div className="middle">
            {room.status === 'waiting' && <WaitingTitle room={room} me={me} />}
            {card && <MomentCard key={card.id} at={card.at} skip={skip} />}
            {live && !card && room.current && (
              <>
                <Title text={room.current.title} id="current-title" />
                <p className="artist">{room.current.artist}</p>
                <Hearing />
                {room.freePlay && <p className="note">Free pick: any song goes</p>}
                {!room.current.preview && <p className="note">No audio clip for this one</p>}
              </>
            )}
            {live && !card && !room.current && <Title text={myTurn ? 'Open with any song.' : `${upName} opens with any song.`} />}
            {finished && (replay ? <ReplayCard run={replay} /> : <ResultTitle room={room} me={played} />)}
          </div>
        </Stage>

        <div className="under">
          {room.status === 'waiting' && room.teams && <PickTeams room={room} me={me} user={user} needLogin={needLogin} />}
          {room.status === 'waiting' && !room.teams && <Waiting room={room} me={me} user={user} needLogin={needLogin} />}
          {myTurn && (
            <Picker
              key={room.feed.length}
              heading={room.freePlay ? 'Free pick. Play anything.' : 'Your move. Connect it.'}
              event="game:play"
              open={searching}
              setOpen={setSearching}
            />
          )}
          {live && !myTurn && (
            <p className="status">
              {me < 0
                ? `${upName} is up.${room.teams ? '' : ' This one is one on one, so you’re watching.'}`
                : mine
                  ? 'Drop ideas in team chat.'
                  : 'Get your next pick ready.'}
            </p>
          )}
          {room.status !== 'waiting' && room.teams && me < 0 && <JumpIn room={room} user={user} needLogin={needLogin} />}
          {finished && <Result room={room} me={me} user={user} />}
          <div className="lines">
            {room.status !== 'waiting' && <Scores room={room} me={me} user={user} />}
            {live && <Blocked links={room.blocked} />}
            <Line label="Room"><b data-testid="code">{room.code}</b>, {room.spectators} watching</Line>
          </div>
          <Feed feed={room.feed} names={room.sides.map((s) => s.name)} />
        </div>
      </div>

      {asking && live && (
        <Ask
          title="Leave the battle?"
          text={room.teams && !last ? 'Your team plays on without you.' : 'Leaving now forfeits it.'}
          yes="Leave the battle"
          onYes={leave}
          close={() => setAsking(false)}
        />
      )}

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

function Scores({ room, me, user }: { room: RoomView; me: number; user: User | null }) {
  const order = me === 1 ? [1, 0] : [0, 1]; // you first
  return (
    <>
      {order.map((i) => {
        const s = room.sides[i];
        const active = room.status === 'playing' && room.turn === i;
        const solo = room.teams ? undefined : s.players[0];
        return (
          <div key={i} className={`line side p${i} ${active ? 'active' : ''}`} data-testid={`side-${i}`}>
            <span>
              <span className="name">{solo && solo.id === user?.id ? 'You' : s.name}</span>
              {solo && !solo.connected && <small className="away"> away</small>}
              {room.teams && (
                <small className="roster">
                  {s.players.map((p, k) => (
                    <span key={p.id} className={p.id === room.up ? 'up' : ''}>
                      {k > 0 && ', '}
                      {p.id === user?.id ? 'you' : p.name}
                      {!p.connected && <i className="away"> away</i>}
                      {p.next && ' (next one)'}
                    </span>
                  ))}
                </small>
              )}
            </span>
            <span>
              {room.status === 'playing' && <small>{s.turnsLeft} left</small>}
              <Strikes n={s.strikes} />
              <b className="score" data-testid={`score-${i}`}><Count to={s.score} /></b>
            </span>
          </div>
        );
      })}
    </>
  );
}

function WaitingTitle({ room, me }: { room: RoomView; me: number }) {
  const full = room.sides.every((s) => s.players.length > 0);
  if (room.teams || (!full && me >= 0)) {
    return (
      <>
        <p className="artist">{room.teams ? 'Pick your team' : 'Waiting for an opponent'}</p>
        <div className="bigcode">{room.code}</div>
      </>
    );
  }
  return <Title text={!full ? 'This seat is open.' : me >= 0 ? 'Both players are in.' : 'About to start.'} />;
}

function ResultTitle({ room, me }: { room: RoomView; me: number }) {
  const w = room.winner;
  const us = room.teams ? 'Your team' : 'You';
  const headline = w === -1 ? 'Dead even.' : me < 0 ? `${room.sides[w!].name} takes it.` : me === w ? `${us} took it.` : 'They got you.';
  const [a, b] = me === 1 ? [1, 0] : [0, 1];
  return (
    <>
      <Title text={headline} />
      <p className="final">{room.sides[a].score} to {room.sides[b].score}</p>
    </>
  );
}

function PickTeams({ room, me, user, needLogin }: { room: RoomView; me: number; user: User | null; needLogin: () => void }) {
  const host = room.sides.flatMap((s) => s.players).find((p) => p.id === room.host);
  const ready = room.sides.every((s) => s.players.some((p) => p.connected));
  return (
    <div className="center">
      {room.sides.some((s) => s.players.length < RULES.teamMax) && <Invite room={room} quiet={ready} />}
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
          <button className="primary wide" data-testid="start" disabled={!ready} onClick={() => socket.emit('game:start')}>Start the battle</button>
          {!ready && <p className="hint">Each team needs at least one player.</p>}
        </>
      ) : (
        host && <p className="hint">{host.name} starts the battle when everyone is in. Up to {RULES.teamMax} a side.</p>
      )}
    </div>
  );
}

/** A team battle that's already going: anyone watching can pick a side. */
function JumpIn({ room, user, needLogin }: { room: RoomView; user: User | null; needLogin: () => void }) {
  const open = (i: number) => room.sides[i].players.filter((p) => p.connected).length < RULES.teamMax;
  if (!open(0) && !open(1)) return <p className="hint status">Both teams are full, so you’re watching.</p>;
  return (
    <div className="center jumpin" data-testid="jumpin">
      <p className="heading">{room.status === 'playing' ? 'Jump in. Pick a team.' : 'Pick a team for the next one.'}</p>
      <div className="teams">
        {room.sides.map((s, i) => (
          <button key={i} className={`grey p${i}`} data-testid={`join-${i}`} disabled={!open(i)} onClick={() => (user ? socket.emit('room:side', i) : needLogin())}>
            {s.name}{!open(i) && ', full'}
          </button>
        ))}
      </div>
    </div>
  );
}

/** Turns a one-on-one room into a team battle, so more than two can play. */
const ToTeams = () => (
  <button className="grey wide" data-testid="to-teams" onClick={() => socket.emit('room:regroup')}>Switch to teams</button>
);
const oneOnOne = (room: RoomView) => {
  const host = room.sides.flatMap((s) => s.players).find((p) => p.id === room.host);
  return <p className="hint status">This room is one on one.{host && ` ${host.name} can switch it to teams so you can play.`}</p>;
};

function Waiting({ room, me, user, needLogin }: { room: RoomView; me: number; user: User | null; needLogin: () => void }) {
  const full = room.sides.every((s) => s.players.length > 0);
  if (!full && me < 0 && !user) return <button className="primary wide" onClick={needLogin}>Log in to take it</button>;
  const host = !!user && user.id === room.host;
  if (full && me < 0) return oneOnOne(room);
  return (
    <div className="center">
      {full ? <button className="primary wide" data-testid="start" onClick={() => socket.emit('game:start')}>Start the battle</button> : <Invite room={room} />}
      {host && <ToTeams />}
      {host && full && room.spectators > 0 && <p className="hint">{room.spectators} more in the room. Switch to teams to let them play.</p>}
    </div>
  );
}

/** Opens the phone's share sheet with a link straight into the room. */
function Invite({ room, quiet }: { room: RoomView; quiet?: boolean }) {
  const [note, setNote] = useState('');
  return (
    <>
      <button className={`${quiet ? 'grey' : 'primary'} wide`} data-testid="invite" onClick={async () => setNote(await invite(room.code, room.teams))}>
        {room.teams ? 'Invite your people' : 'Invite a friend'}
      </button>
      {note && <p className="hint" role="status">{note}</p>}
    </>
  );
}

function battleRecap(room: RoomView): Recap {
  const [a, b] = room.sides;
  const w = room.winner;
  const headline = w === null || w === -1 ? 'Dead even.' : `${room.sides[w].name} ${room.forfeit ? 'wins by forfeit' : 'takes it'}.`;
  return {
    kicker: room.teams ? 'Team battle' : 'Battle recap',
    headline,
    scores: room.sides.map((s) => ({
      name: s.name,
      score: s.score,
      roster: room.teams ? s.players.filter((p) => !p.next).map((p) => p.name).join(', ') : undefined,
    })),
    feed: room.feed,
    hideSongs: false,
    caption: `Play Cousins: ${a.name} ${a.score}, ${b.name} ${b.score}. ${headline}`,
  };
}

function Result({ room, me, user }: { room: RoomView; me: number; user: User | null }) {
  const here = room.sides.every((s) => s.players.some((p) => p.connected));
  const isHost = !!user && user.id === room.host;
  const mine = room.sides[me]?.players.find((p) => p.id === user?.id);
  return (
    <div className="center result" data-testid="result-panel">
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
        {!room.teams && isHost && <ToTeams />}
        <RecapButton recap={battleRecap(room)} />
      </div>
      {!room.teams && me < 0 && oneOnOne(room)}
      {mine?.next && !isHost && <p className="hint">You’re in for the next one. The host starts it.</p>}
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
