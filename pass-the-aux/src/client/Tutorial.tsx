import { useEffect, useState } from 'react';
import { RULES } from '../shared/rules';
import type { FeedEntry, Track, User } from '../shared/types';
import { LESSONS } from './lessons';
import { Hearing, lead, MomentCard } from './Moment';
import { describe, type Moment } from './words';
import { fill } from './music';
import { practiceFeed } from './practice';
import { buzz, play } from './sfx';
import { Stage, Title } from './Stage';

const KEY = 'pc-learned';
let justLearned = false;

/** Has this player seen how the game works? Anyone with a battle on record has. */
export function learned(user: User): boolean {
  if (justLearned) return true;
  try {
    if (localStorage.getItem(KEY)) return true;
  } catch {
    return true; // storage is off, so don't make them sit through this every time
  }
  return user.wins + user.losses + user.draws > 0;
}

type Kind = 'battle' | 'solo';

/**
 * How to play, by playing. Two practice picks use the real scoring moment, then the clock and strikes get a line each.
 * It always comes before a round is joined or started, so no clock runs while someone learns.
 */
export function Tutorial({ kind, go, done }: { kind: Kind; go: string; done: () => void }) {
  const [step, setStep] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [songs, setSongs] = useState<Map<string, Track>>(new Map());
  const lesson = LESSONS[step];
  const full = (t: Track) => songs.get(t.id) ?? t;

  useEffect(() => {
    scrollTo(0, 0);
  }, [step]);
  useEffect(() => {
    let stale = false;
    fill(LESSONS.flatMap((l) => [l.on, ...l.picks.map((p) => p.track)])).then((all) => !stale && setSongs(new Map(all.map((t) => [t.id, t]))));
    return () => {
      stale = true;
    };
  }, []);

  function finish() {
    justLearned = true;
    try {
      localStorage.setItem(KEY, '1');
    } catch {
      // nothing to remember it with
    }
    scrollTo(0, 0);
    done();
  }

  function choose(i: number) {
    const { points } = lesson.picks[i];
    setPicked(i);
    play(points === 0 ? 'strike' : i === 0 && step === 1 ? 'cousins' : 'link');
    buzz(points === 0 ? [90, 50, 90] : 30);
  }

  const best = picked === 0;
  const pick = picked === null ? null : full(lesson.picks[picked].track);
  const on = lesson && full(lesson.on);
  const moment: Moment | null = best ? { kind: 'hit', prev: on, next: pick!, points: lesson.picks[0].points, cousins: step === 1, quick: false, time: 0, ...lessonWords(step, on, pick!) } : null;
  const current = best ? pick! : on;
  // The practice sample plays the original into the flip, the same as the real thing.
  const feed: FeedEntry[] = best ? practiceFeed(step, on, pick!) : [];

  return (
    <div className="tutorial" data-testid="tutorial">
      <Stage size="page" track={current?.preview ? current : lesson ? { ...current, preview: undefined } : null} chain={lesson && [on, ...(best ? [pick!] : [])]} lead={lead(feed)} burst={best ? { id: step + 1, power: step ? 1 : 0.7 } : null}>
        <div className="bar">
          <span className="dots" role="img" aria-label={`Step ${step + 1} of ${LESSONS.length + 1}`}>
            {Array.from({ length: LESSONS.length + 1 }, (_, i) => <i key={i} className={i === step ? 'on' : ''} />)}
          </span>
          <span>How to play</span>
          <button className="link skip" onClick={finish}>Skip</button>
        </div>
        <div className="middle">
          {moment ? (
            <MomentCard at={moment} />
          ) : lesson ? (
            <>
              <Title text={on.title} />
              <p className="artist">{on.artist}</p>
              <Hearing />
            </>
          ) : (
            <>
              <Title text={`${RULES.turnSeconds} seconds. ${RULES.maxStrikes} strikes.`} />
              <p className="artist">{kind === 'battle' ? `${RULES.turnsPerSide} turns each. Most points wins.` : `Build a chain ${RULES.soloLinks} links deep.`}</p>
            </>
          )}
        </div>
      </Stage>
      <div className="under">
        {lesson ? (
          <>
            <p className="heading" role="status">{best ? AFTER[step] : picked === null ? lesson.ask : lesson.nudge}</p>
            {best ? (
              <button className="primary wide" onClick={() => { setStep(step + 1); setPicked(null); }} data-testid="next">Next</button>
            ) : (
              <div className="picks">
                {(step ? [...lesson.picks.entries()].reverse() : [...lesson.picks.entries()]).map(([i, p]) => (
                  <button key={p.track.id} className="grey pickone" disabled={picked === i} onClick={() => choose(i)} data-testid={`pick-${i}`}>
                    {full(p.track).artwork ? <img className="art" src={full(p.track).artwork} alt="" width={52} height={52} /> : <i className="art blank">♪</i>}
                    <span><b>{p.track.title}</b><i>{p.track.artist}</i></span>
                  </button>
                ))}
              </div>
            )}
          </>
        ) : (
          <>
            <div className="lines">
              <div className="line"><span>Miss, or time runs out</span><span>Strike</span></div>
              <div className="line"><span>After a strike</span><span>{kind === 'battle' ? 'They get a free pick' : 'You get a new song'}</span></div>
              <div className="line"><span>Every {RULES.secondsPerPoint} seconds left</span><span>+1</span></div>
              <div className="line"><span>Answer in {RULES.speedBonusSeconds} seconds</span><span>+{RULES.points.speed}</span></div>
              <div className="line"><span>Same link twice</span><span>Rests {RULES.restTurns} turns</span></div>
            </div>
            <button className="primary wide" onClick={finish} data-testid="learned">{go}</button>
          </>
        )}
      </div>
    </div>
  );
}

const AFTER = [
  `Shared word, +${RULES.points.title}. Same artist, +${RULES.points.artist}. They add up.`,
  `“Juicy” is built on “Juicy Fruit.” Play the original for +${RULES.sampleBonus.direct}, or another song that samples it for +${RULES.sampleBonus.shared}.`,
];

const lessonWords = (step: number, on: Track, pick: Track) => describe(on, pick, practiceFeed(step, on, pick)[1]);
