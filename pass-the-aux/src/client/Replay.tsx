import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { FeedEntry, Track } from '../shared/types';
import { before, describe } from './words';
import { still } from './Moment';
import { play, step } from './sfx';

export interface Beat { track: Track; prev?: Track; f: FeedEntry; words: { headline: string; line: string } | null }

/** The chain as steps to play back, each with how it connected. Games finished before links were stored have no words. */
export function beats(feed: FeedEntry[]): Beat[] {
  return feed.filter((f) => f.kind === 'play').map((f) => {
    const prev = f.free ? undefined : before(feed, f);
    return { track: f.track!, prev, f, words: prev && f.breakdown.some((b) => b.link) ? describe(prev, f.track!, f) : null };
  });
}

/** How long each song holds. Never under 0.42 seconds, so colors change fewer than three times a second. */
export const holdFor = (songs: number): number => Math.min(0.95, Math.max(0.42, 8 / songs));

export interface Replaying { i: number; list: Beat[]; skip: () => void }

/** When a game you were in ends, run the whole chain back before the result. */
export function useReplay(feed: FeedEntry[] | undefined, finished: boolean, won: boolean): Replaying | null {
  const live = useRef(false);
  const [i, setI] = useState<number | null>(null);
  const list = finished && feed ? beats(feed) : [];

  useLayoutEffect(() => {
    if (!feed) return;
    if (!finished) {
      live.current = true;
      return setI(null);
    }
    if (!live.current) return;
    live.current = false;
    if (list.length > 1 && !still()) setI(0);
    else play(won ? 'win' : 'end');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [finished, !feed]);

  useEffect(() => {
    if (i === null) return;
    if (i >= list.length) {
      play(won ? 'win' : 'end');
      return setI(null);
    }
    if (i > 0) play(step(i));
    const id = setTimeout(() => setI(i + 1), holdFor(list.length) * 1000);
    return () => clearTimeout(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [i]);

  if (i === null || i >= list.length) return null;
  return { i, list, skip: () => setI(list.length) };
}

export function ReplayCard({ run }: { run: Replaying }) {
  const { track, f, words } = run.list[run.i];
  return (
    <button className="moment replay" onClick={run.skip} data-testid="replay" aria-label="Skip the replay">
      <span className="bigcover" key={run.i}>{track.artwork ? <img src={track.artwork} alt="" /> : <i className="nocover">♪</i>}</span>
      <span className="replaytitle">{track.title}</span>
      <span className="linkline">{words ? words.headline : (f.breakdown[0]?.label ?? '')}{f.points > 0 && <b> +{f.points}</b>}</span>
    </button>
  );
}
