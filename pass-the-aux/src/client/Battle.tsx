import { useEffect, useMemo, useRef, useState } from 'react';
import { RULES, SAMPLE_LABEL } from '../shared/rules';
import type { ChatMessage, FeedEntry, RoomView, SampleKind, Track, User } from '../shared/types';
import { search } from './music';
import { socket } from './net';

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
  const live = room.status === 'playing' || room.status === 'voting';
  const myTurn = room.status === 'playing' && me === room.turn;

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
        {live && <NowPlaying room={room} />}
        {room.status === 'voting' && room.vote && <Vote room={room} me={me} offset={offset} />}
        {myTurn && <Picker key={room.feed.length} room={room} />}
        {live && !myTurn && room.status === 'playing' && (
          <p className="status">
            {me >= 0 ? 'Their move. Get your next pick ready.' : `${room.players[room.turn].name} has the aux.`}
          </p>
        )}
        {finished && <Result room={room} me={me} />}

        <Feed room={room} />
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

function useSecondsLeft(deadline: number | null, offset: number): number {
  const [, tick] = useState(0);
  useEffect(() => {
    if (!deadline) return;
    const id = setInterval(() => tick((n) => n + 1), 250);
    return () => clearInterval(id);
  }, [deadline]);
  return deadline ? Math.max(0, Math.ceil((deadline - (Date.now() + offset)) / 1000)) : 0;
}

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
                  <span className="strikes" aria-label={`${p.strikes} strikes`}>
                    {Array.from({ length: RULES.maxStrikes }, (_, k) => (
                      <i key={k} className={k < p.strikes ? 'hit' : ''} />
                    ))}
                  </span>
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
        {room.status === 'playing' ? left : room.status === 'voting' ? '?' : 'VS'}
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

function Art({ track, size }: { track: Track; size: number }) {
  return track.artwork ? (
    <img className="art" src={track.artwork} width={size} height={size} alt="" />
  ) : (
    <div className="art blank" style={{ width: size, height: size }} aria-hidden="true">♪</div>
  );
}

function NowPlaying({ room }: { room: RoomView }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [muted, setMuted] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const track = room.current;

  useEffect(() => {
    const el = audio.current;
    if (!el || !track?.preview) return;
    el.src = track.preview;
    el.play().then(() => setBlocked(false), () => setBlocked(true));
    return () => el.pause();
  }, [track?.id, track?.preview]);

  if (!track) {
    return (
      <div className="now empty-now">
        <p>{room.players[room.turn].name} opens with any song.</p>
      </div>
    );
  }
  const by = room.feed.filter((f) => f.kind === 'play').at(-1)?.by ?? 0;
  return (
    <div className={`now p${by}`}>
      <Art track={track} size={96} />
      <div className="nowtext">
        <small>On the aux</small>
        <div className="title" data-testid="current-title">{track.title}</div>
        <div className="artist">{track.artist}</div>
        {room.freePlay && room.status === 'playing' && <div className="chip">Free aux: any song goes</div>}
      </div>
      <audio ref={audio} muted={muted} />
      {track.preview ? (
        <button
          className="ghost"
          onClick={() => {
            if (blocked) audio.current?.play().then(() => setBlocked(false), () => {});
            else setMuted(!muted);
          }}
        >
          {blocked ? 'Tap for sound' : muted ? 'Unmute' : 'Mute'}
        </button>
      ) : (
        <span className="chip dim">No audio clip</span>
      )}
    </div>
  );
}

function Picker({ room }: { room: RoomView }) {
  const [q, setQ] = useState('');
  const [results, setResults] = useState<Track[]>([]);
  const [source, setSource] = useState<'itunes' | 'demo'>('itunes');
  const [needArtist, setNeedArtist] = useState(false);
  const [searching, setSearching] = useState(false);
  const [pick, setPick] = useState<Track | null>(null);
  const [claim, setClaim] = useState<SampleKind | ''>('');
  const [sent, setSent] = useState(false);
  const canClaim = !room.freePlay && !!room.current;

  useEffect(() => {
    if (q.trim().length < 2) {
      setNeedArtist(false);
      setSearching(false);
      return setResults([]);
    }
    let stale = false;
    setSearching(true);
    const id = setTimeout(() => {
      search(q)
        .then((d) => {
          if (stale) return;
          setResults(d.tracks);
          setSource(d.source);
          setNeedArtist(d.needArtist);
        })
        .catch(() => {})
        .finally(() => !stale && setSearching(false));
    }, 400);
    return () => {
      stale = true;
      clearTimeout(id);
    };
  }, [q]);

  // A refused pick (a repeat, say) leaves the turn open, so unlock the button again.
  useEffect(() => {
    const unlock = () => setSent(false);
    socket.on('oops', unlock);
    return () => void socket.off('oops', unlock);
  }, []);

  function send() {
    if (!pick || sent) return;
    setSent(true);
    socket.emit('game:play', { trackId: pick.id, claim: canClaim && claim ? claim : null });
  }

  return (
    <div className="panel picker">
      <h2>{canClaim ? 'Your move. Connect it.' : 'You have the aux. Play anything.'}</h2>
      <input
        autoFocus
        data-testid="search"
        placeholder="Artist and song, like: outkast hey ya"
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setPick(null);
        }}
      />
      {source === 'demo' && results.length > 0 && <p className="hint">Demo catalog. Live search is offline.</p>}
      <ul className="results">
        {results.map((t) => (
          <li key={t.id}>
            <button className={pick?.id === t.id ? 'on' : ''} onClick={() => {
                setPick(t);
                socket.emit('game:pick', t.id);
              }} data-testid="result">
              <Art track={t} size={40} />
              <span>
                <b>{t.title}</b>
                <i>{t.artist}</i>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {q.trim().length >= 2 && results.length === 0 && (
        <p className="hint">
          {searching
            ? 'Searching…'
            : needArtist
            ? 'Whose song is it? Add the artist to see it.'
            : source === 'demo'
              ? 'Song search is busy. Give it a second, then type again.'
              : 'No songs found.'}
        </p>
      )}
      <div className="send">
        {canClaim && (
          <label>
            Calling a sample?
            <select value={claim} onChange={(e) => setClaim(e.target.value as SampleKind | '')}>
              <option value="">No</option>
              <option value="artist">{SAMPLE_LABEL.artist} (+{RULES.sampleBonus.artist})</option>
              <option value="shared">{SAMPLE_LABEL.shared} (+{RULES.sampleBonus.shared})</option>
              <option value="direct">{SAMPLE_LABEL.direct} (+{RULES.sampleBonus.direct})</option>
            </select>
          </label>
        )}
        <button className="primary" data-testid="play" disabled={!pick || sent} onClick={send}>
          {pick ? `Play "${pick.title}"` : 'Pick a song'}
        </button>
      </div>
    </div>
  );
}

function Vote({ room, me, offset }: { room: RoomView; me: number; offset: number }) {
  const v = room.vote!;
  const left = useSecondsLeft(v.deadline, offset);
  const [voted, setVoted] = useState(false);
  const canVote = v.mode === 'opponent' ? me === 1 - v.by : me < 0;
  const cast = (ok: boolean) => {
    setVoted(true);
    socket.emit('vote', ok);
  };
  return (
    <div className="panel vote">
      <h2>Sample claim · {left}s</h2>
      <p>
        <b className={`p${v.by}`}>{room.players[v.by].name}</b> says <b>{v.track.title}</b> by {v.track.artist} is a{' '}
        <b>{SAMPLE_LABEL[v.claim].toLowerCase()}</b> link to <b>{room.current?.title}</b>.
      </p>
      {canVote && !voted && (
        <div className="votebtns">
          <button className="primary" data-testid="vote-yes" onClick={() => cast(true)}>It's real</button>
          <button className="ghost" data-testid="vote-no" onClick={() => cast(false)}>Cap</button>
        </div>
      )}
      {canVote && voted && <p className="hint">Vote in.</p>}
      {!canVote && <p className="hint">{v.mode === 'opponent' ? 'The opponent is ruling on it.' : 'The crowd is voting.'}</p>}
      {v.mode === 'spectators' && <p className="hint">Real {v.yes} · Cap {v.no}</p>}
    </div>
  );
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
      {me >= 0 && full && <button className="primary" onClick={() => socket.emit('game:start')}>Run it back</button>}
      {me >= 0 && !full && <p className="hint">Your opponent left the room.</p>}
    </div>
  );
}

function Feed({ room }: { room: RoomView }) {
  const entries = useMemo(() => [...room.feed].reverse(), [room.feed]);
  if (!entries.length) return null;
  return (
    <ol className="feed">
      {entries.map((f) => (
        <FeedRow key={f.n} f={f} name={room.players[f.by]?.name ?? ''} />
      ))}
    </ol>
  );
}

function FeedRow({ f, name }: { f: FeedEntry; name: string }) {
  if (f.kind === 'miss') {
    return (
      <li className={`row miss p${f.by}`}>
        <div className="card">
          <b>Strike on {name}</b>
          <span>
            {f.reason}
            {f.track ? `: ${f.track.title}, ${f.track.artist}` : ''}
          </span>
        </div>
      </li>
    );
  }
  const t = f.track!;
  return (
    <li className={`row p${f.by}`}>
      <div className="card">
        <Art track={t} size={48} />
        <div className="cardtext">
          <b>{t.title}</b>
          <i>{t.artist}</i>
          <span className="links">
            {f.breakdown.map((b, i) => (
              <span key={i} className={b.pts >= 3 ? 'tag gold' : 'tag'}>
                {b.label}
                {b.pts > 0 ? ` +${b.pts}` : ''}
              </span>
            ))}
          </span>
        </div>
        <div className="pts">{f.free ? '' : `+${f.points}`}</div>
      </div>
    </li>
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
