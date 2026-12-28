import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { RULES } from '../shared/rules';
import type { BlockedLink, FeedEntry, Link, Track } from '../shared/types';
import { search } from './music';
import { socket } from './net';
import { SampleTap } from './Moment';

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

/** Words first, then artists, then samples. */
const BLOCK_GROUPS: { kinds: Link['kind'][] }[] = [{ kinds: ['title'] }, { kinds: ['artist', 'group'] }, { kinds: ['sample'] }];

/** Links that can't score right now, with how many turns until they come back. */
export function Blocked({ links }: { links: BlockedLink[] }) {
  if (!links.length) return null;
  return (
    <div className="line blocked" data-testid="blocked">
      <span>Off limits</span>
      <span>
        {BLOCK_GROUPS.flatMap(({ kinds }) => links.filter((l) => kinds.includes(l.kind))).map((l) => (
          <span className="link-off" key={l.kind + l.value}>
            {l.kind === 'title' ? `“${l.say ?? l.value}”` : l.cousins ? <>that shared sample, <b>original still open</b></> : <b>{l.value}</b>}
            {l.turnsLeft === null ? '' : ` for ${l.turnsLeft} turn${l.turnsLeft === 1 ? '' : 's'}`}
          </span>
        ))}
      </span>
    </div>
  );
}

/** One plain row: what it is on the left, the answer on the right. */
export function Line({ label, children }: { label: ReactNode; children: ReactNode }) {
  return <div className="line"><span>{label}</span><span>{children}</span></div>;
}

function Art({ track, size }: { track: Track; size: number }) {
  return track.artwork ? (
    <img className="art" src={track.artwork} width={size} height={size} alt="" />
  ) : (
    <div className="art blank" style={{ width: size, height: size }} aria-hidden="true">♪</div>
  );
}

/** Search for a song and play it. `event` is where the pick is sent. */
export function Picker({ heading, event, open, setOpen }: {
  heading: string;
  event: 'game:play' | 'solo:play';
  /** on a phone, searching shrinks the light to make room for the keyboard */
  open: boolean;
  setOpen: (open: boolean) => void;
}) {
  const [q, setQ] = useState('');
  const [results, setResults] = useState<Track[]>([]);
  const [source, setSource] = useState<'itunes' | 'demo'>('itunes');
  const [searching, setSearching] = useState(false);
  const [pick, setPick] = useState<Track | null>(null);
  const [sent, setSent] = useState(false);
  const box = useRef<HTMLInputElement>(null);

  // Ready to type with a mouse and keyboard. On a phone, wait for a tap so the keyboard doesn't jump up.
  useEffect(() => {
    if (matchMedia('(pointer: fine)').matches) box.current?.focus({ preventScroll: true });
  }, []);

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
    <div className="picker">
      <p className="heading">{heading}</p>
      <div className="searchbar">
      <input
        ref={box}
        data-testid="search"
        aria-label="Search a song or artist"
        placeholder="Find a song"
        enterKeyHint="search"
        autoComplete="off"
        autoCorrect="off"
        value={q}
        onFocus={() => {
          setOpen(true);
          if (matchMedia('(max-width: 860px)').matches) scrollTo(0, 0);
        }}
        onChange={(e) => {
          setQ(e.target.value);
          setPick(null);
        }}
      />
      {open && (q || matchMedia('(pointer: coarse)').matches) ? (
        <button className="icon" aria-label="Close search" onClick={() => { setQ(''); setPick(null); setOpen(false); }}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
        </button>
      ) : (
        <svg className="lens" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
      )}
      </div>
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
              <Art track={t} size={42} />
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
      {pick && (
        <button className="primary wide" data-testid="play" disabled={sent} onClick={send}>Play {pick.title}</button>
      )}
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
          {f.missed && <SampleTap name={f.missed}>You missed </SampleTap>}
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
              <span key={i} className={b.pts >= 3 && !b.time ? 'tag gold' : 'tag'}>
                {b.label}
                {b.pts > 0 ? ` +${b.pts}` : ''}
              </span>
            ))}
          </span>
          {f.samples?.slice(0, 3).map((s) => <SampleTap key={s} name={s}>Samples </SampleTap>)}
        </div>
        <div className="pts">{f.points > 0 || !f.free ? `+${f.points}` : ''}</div>
      </div>
    </li>
  );
}
