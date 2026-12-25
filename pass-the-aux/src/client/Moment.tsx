import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from 'react';
import type { FeedEntry, Track } from '../shared/types';
import { leadIn, momentOf, type Moment } from './words';
import { findRecord, splitRecord } from './music';
import { nowHearing, onPlayer, peek, stopPeek } from './player';
import { buzz, play } from './sfx';

export const still = (): boolean => matchMedia('(prefers-reduced-motion: reduce)').matches;

export interface Shown { id: number; at: Moment }
const LASTS = { cousins: 3600, hit: 2400, miss: 1500 };

/** Watches the feed and holds up the newest move for a moment. Moves made before you arrived are skipped. */
export function useMoment(feed: FeedEntry[] | undefined, name?: (f: FeedEntry) => string): [Shown | null, () => void] {
  const seen = useRef<number | null>(null);
  const [shown, setShown] = useState<Shown | null>(null);
  const size = feed?.length;
  useLayoutEffect(() => {
    const from = seen.current;
    seen.current = size ?? null;
    if (from === null || !feed || size! <= from) return;
    const at = momentOf(feed, feed.slice(from), name);
    setShown(at && { id: size!, at });
    if (!at) return;
    const cousins = at.kind === 'hit' && at.cousins;
    play(at.kind === 'miss' ? 'strike' : cousins ? 'cousins' : 'link');
    buzz(at.kind === 'miss' ? [90, 50, 90] : cousins ? [30, 40, 30, 40, 80] : 30);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [size]);
  useEffect(() => {
    if (!shown) return;
    const id = setTimeout(() => setShown(null), LASTS[shown.at.kind === 'miss' ? 'miss' : shown.at.cousins ? 'cousins' : 'hit']);
    return () => clearTimeout(id);
  }, [shown]);
  return [shown, () => setShown(null)];
}

/** Clips to hear before the current song, when a sample just landed. */
export function lead(feed: FeedEntry[]): () => Promise<Track | null>[] {
  return () => {
    const { songs, record } = leadIn(feed);
    return [...songs.map((s) => Promise.resolve(s)), ...(record ? [findRecord(record)] : [])];
  };
}

/** The scoring moment: two covers slide together, the link gets named, the points land. Tap to skip it. */
export function MomentCard({ at, skip }: { at: Moment; skip?: () => void }) {
  if (at.kind === 'miss') {
    return (
      <button className="moment miss" onClick={skip} data-testid="moment">
        <span className="headline">Strike{at.who ? ` on ${at.who}` : ''}.</span>
        <span className="linkline">{at.reason}</span>
      </button>
    );
  }
  const extras = [at.time > 0 && `${at.time} for time`, at.quick && 'Quick draw'].filter(Boolean).join(' · ');
  return (
    <button className={`moment ${at.cousins ? 'cousins' : ''}`} onClick={skip} data-testid="moment">
      <span className="pair" aria-hidden="true"><Cover track={at.prev} /><Cover track={at.next} /></span>
      <span className="headline">{at.headline}</span>
      <span className="linkline">{at.line}</span>
      <span className="slam">+<Count to={at.points} from={0} />{extras && <small>{extras}</small>}</span>
      <Hearing />
    </button>
  );
}

function Cover({ track }: { track: Track }) {
  return track.artwork ? <img src={track.artwork} alt="" /> : <i className="nocover">♪</i>;
}

/** A number that counts to its new value. */
export function Count({ to, from = to }: { to: number; from?: number }) {
  const [n, setN] = useState(() => (still() ? to : from));
  const now = useRef(n);
  useEffect(() => {
    const start = now.current;
    if (start === to) return;
    if (still()) return void setN((now.current = to));
    const began = performance.now();
    let id = requestAnimationFrame(function tick(t) {
      const p = Math.min(1, Math.max(0, t - began - 200) / 500);
      setN((now.current = Math.round(start + (to - start) * p)));
      if (p < 1) id = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(id);
  }, [to]);
  return <>{n}</>;
}

/** Ticks through the last ten seconds of a turn. */
export function useTicks(left: number, mine: boolean): void {
  useEffect(() => {
    if (!mine || left < 1 || left > 10) return;
    play(left <= 3 ? 'last' : 'tick');
    if (left === 10 || left <= 3) buzz(20);
  }, [left, mine]);
}

const useGuest = () => useSyncExternalStore(onPlayer, nowHearing);

/** Says what's playing while the original behind a sample cuts in. */
export function Hearing() {
  const guest = useGuest();
  if (!guest) return null;
  return <span className="note" data-testid="hearing">Hearing {guest.title}, {guest.artist}</span>;
}

/** A sampled record you can tap to hear. */
export function SampleTap({ name, children }: { name: string; children?: ReactNode }) {
  const guest = useGuest();
  const [mine, setMine] = useState<string | null>(null);
  const [none, setNone] = useState(false);
  const [title, artist] = splitRecord(name);
  const on = !!guest && guest.id === mine;
  async function tap() {
    if (on) return stopPeek();
    const song = findRecord(name);
    void peek(song);
    const found = await song;
    setMine(found?.id ?? null);
    setNone(!found);
  }
  return (
    <button className="sampletap" onClick={tap} aria-label={`${on ? 'Stop' : 'Hear'} ${title} by ${artist}`}>
      <svg viewBox="0 0 24 24" aria-hidden="true">{on ? <path d="M8 6v12M16 6v12" /> : <path className="solid" d="M8 5l11 7-11 7z" />}</svg>
      <span>{children}{title}, {artist}{none && <small> No clip found</small>}</span>
    </button>
  );
}

/** A yes or no question, in the game's own style. */
export function Ask({ title, text, yes, onYes, close }: { title: string; text: string; yes: string; onYes: () => void; close: () => void }) {
  const box = useRef<HTMLDialogElement>(null);
  useEffect(() => box.current?.showModal(), []);
  return (
    <dialog className="modal ask" ref={box} onClose={close} onClick={(e) => e.target === box.current && close()} aria-labelledby="ask">
      <h2 id="ask">{title}</h2>
      <p>{text}</p>
      <button className="primary wide" onClick={close} autoFocus>Stay</button>
      <button className="grey wide" onClick={onYes}>{yes}</button>
    </dialog>
  );
}
