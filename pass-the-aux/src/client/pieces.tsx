import { useEffect, useMemo, useRef, useState } from 'react';
import { RULES } from '../shared/rules';
import type { BlockedLink, FeedEntry, Link, Track } from '../shared/types';
import { search } from './music';
import { socket } from './net';
import { sampleLine } from './share';

export function useSecondsLeft(deadline: number | null, offset: number): number {
  const [, tick] = useState(0);
  useEffect(() => {
    if (!deadline) return;
    const id = setInterval(() => tick((n) => n + 1), 250);
    return () => clearInterval(id);
  }, [deadline]);
  return deadline ? Math.max(0, Math.ceil((deadline - (Date.now() + offset)) / 1000)) : 0;
}

export function Strikes({ n }: { n: number }) {
  return (
    <span className="strikes" aria-label={`${n} strikes`}>
      {Array.from({ length: RULES.maxStrikes }, (_, k) => (
        <i key={k} className={k < n ? 'hit' : ''} />
      ))}
    </span>
  );
}

const BLOCK_GROUPS: { title: string; kinds: Link['kind'][] }[] = [
  { title: 'Words', kinds: ['title'] },
  { title: 'Artists', kinds: ['artist', 'group'] },
  { title: 'Samples', kinds: ['sample'] },
];

/** Links that can't score right now, with how many turns until they come back. */
export function Blocked({ links }: { links: BlockedLink[] }) {
  if (!links.length) return null;
  return (
    <div className="blocked" data-testid="blocked">
      <b>Off limits</b>
      {BLOCK_GROUPS.map(({ title, kinds }) => {
        const values = links.filter((l) => kinds.includes(l.kind));
        return values.length ? (
          <span key={title}>
            {title}: {values.map((l) => (
              <span className="link-off" key={l.kind + l.value}>
                <s>{l.value}</s> {l.turnsLeft === null ? '' : `${l.turnsLeft} turn${l.turnsLeft === 1 ? '' : 's'}`}
              </span>
            ))}
          </span>
        ) : null;
      })}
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

export function NowPlaying({ track, by, chip }: { track: Track; by: number; chip?: string }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [muted, setMuted] = useState(false);
  const [blocked, setBlocked] = useState(false);

  useEffect(() => {
    const el = audio.current;
    if (!el || !track.preview) return;
    el.src = track.preview;
    el.play().then(() => setBlocked(false), () => setBlocked(true));
    return () => el.pause();
  }, [track.id, track.preview]);

  return (
    <div className={`now p${by}`}>
      <Art track={track} size={96} />
      <div className="nowtext">
        <small>On the aux</small>
        <div className="title" data-testid="current-title">{track.title}</div>
        <div className="artist">{track.artist}</div>
        {chip && <div className="chip">{chip}</div>}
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

/** Search for a song and play it. `event` is where the pick is sent. */
export function Picker({ heading, event }: { heading: string; event: 'game:play' | 'solo:play' }) {
  const [q, setQ] = useState('');
  const [results, setResults] = useState<Track[]>([]);
  const [source, setSource] = useState<'itunes' | 'demo'>('itunes');
  const [searching, setSearching] = useState(false);
  const [pick, setPick] = useState<Track | null>(null);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    if (q.trim().length < 2) {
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
        })
        .catch(() => {
          if (stale) return;
          setResults([]);
          setSource('demo'); // shows "search is busy"
        })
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
    socket.emit(event, pick.id);
  }

  return (
    <div className="panel picker">
      <h2>{heading}</h2>
      <input
        autoFocus
        data-testid="search"
        placeholder="Search a song or artist"
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setPick(null);
        }}
      />
      {source === 'demo' && results.length > 0 && <p className="hint">Demo catalog. Live search is offline.</p>}
      {searching && <p className="hint">Searching…</p>}
      {/* Until the new results land, the old ones are dimmed so nobody taps the wrong song. */}
      <ul className={searching ? 'results old' : 'results'}>
        {results.map((t) => (
          <li key={t.id}>
            <button disabled={searching} className={pick?.id === t.id ? 'on' : ''} onClick={() => {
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
      {q.trim().length >= 2 && !searching && results.length === 0 && (
        <p className="hint">
          {source === 'demo' ? 'Song search is busy. Give it a second, then type again.' : 'No songs found.'}
        </p>
      )}
      <div className="send">
        <button className="primary" data-testid="play" disabled={!pick || sent} onClick={send}>
          {pick ? `Play "${pick.title}"` : 'Pick a song'}
        </button>
      </div>
    </div>
  );
}

export function Feed({ feed, names }: { feed: FeedEntry[]; names: string[] }) {
  const entries = useMemo(() => [...feed].reverse(), [feed]);
  if (!entries.length) return null;
  return (
    <ol className="feed">
      {entries.map((f) => (
        <FeedRow key={f.n} f={f} name={f.who ?? names[f.by] ?? ''} />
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
            {f.who && <span className="tag who">{f.who}</span>}
            {f.breakdown.map((b, i) => (
              <span key={i} className={b.pts >= 3 ? 'tag gold' : 'tag'}>
                {b.label}
                {b.pts > 0 ? ` +${b.pts}` : ''}
              </span>
            ))}
          </span>
          {f.samples && <span className="sampled">{sampleLine(f.samples, 3)}</span>}
        </div>
        <div className="pts">{f.free ? '' : `+${f.points}`}</div>
      </div>
    </li>
  );
}
