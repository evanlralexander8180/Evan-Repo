import { useCallback, useEffect, useState } from 'react';
import { RULES } from '../shared/rules';
import type { DailyBoard, FeedEntry, SoloView, User } from '../shared/types';
import { Count, Hearing, lead, MomentCard, SampleTap, useMoment, useTicks } from './Moment';
import { api, socket } from './net';
import { Blocked, Feed, Line, Picker, Strikes, useSecondsLeft } from './pieces';
import { RecapButton } from './Recap';
import { ReplayCard, useReplay } from './Replay';
import { clock, Sleeves, songs, Stage, Title } from './Stage';
import { symbols, type Recap } from './share';
import { learned, Tutorial } from './Tutorial';

function dateLabel(day: string): string {
  return new Date(`${day}T12:00:00Z`).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
}

function soloRecap(name: string, day: string | null, r: { score: number; links: number; feed: FeedEntry[] }): Recap {
  const label = day ? `Daily chain, ${dateLabel(day)}` : 'Practice run';
  return {
    kicker: label,
    headline: r.links >= RULES.soloLinks ? 'Full chain.' : `${r.links} link${r.links === 1 ? '' : 's'} deep.`,
    scores: [{ name, score: r.score }],
    feed: r.feed,
    hideSongs: !!day,
    caption: `Play Cousins, ${label.toLowerCase()}: ${r.score} points\n${symbols(r.feed)}`,
  };
}

export function SoloPage({ user, needLogin }: { user: User | null; needLogin: () => void }) {
  const [run, setRun] = useState<SoloView | null>(null);
  const [offset, setOffset] = useState(0);
  const [board, setBoard] = useState<DailyBoard | null>(null);

  const loadBoard = useCallback(() => {
    api<DailyBoard>('/api/daily').then(setBoard, () => {});
  }, []);

  useEffect(() => {
    const onRun = (v: SoloView | null) => {
      if (v) setOffset(v.now - Date.now());
      // "Nothing live" must not wipe a finished run off the screen after a reconnect.
      setRun((old) => v ?? (old?.status === 'finished' ? old : null));
      if (v?.status === 'finished') loadBoard();
    };
    const resume = () => socket.emit('solo:resume');
    socket.emit('lobby:enter'); // step out of any room this tab was in
    socket.on('solo', onRun);
    socket.on('connect', resume);
    if (socket.connected) resume();
    loadBoard();
    return () => {
      socket.off('solo', onRun);
      socket.off('connect', resume);
    };
  }, [user?.id, loadBoard]);

  const [learning, setLearning] = useState<'daily' | 'practice' | null>(null);
  const replay = useReplay(run?.feed, run?.status === 'finished', (run?.links ?? 0) >= RULES.soloLinks);
  const over = run?.status === 'finished';
  useEffect(() => {
    if (over) scrollTo(0, 0);
  }, [over]);

  // The server starts the clock with the run, so anyone new learns the game before it's asked for.
  function start(mode: 'daily' | 'practice') {
    if (!user) return needLogin();
    if (!learned(user)) return setLearning(mode);
    socket.emit('solo:start', mode);
  }

  if (run?.status === 'playing') return <Run run={run} offset={offset} />;

  if (learning) {
    return (
      <Tutorial
        kind="solo"
        go={learning === 'daily' ? "Run today's chain" : 'Start practice'}
        done={() => {
          setLearning(null);
          socket.emit('solo:start', learning);
        }}
      />
    );
  }

  const mine = board?.mine;
  const shown = replay ? replay.list.slice(0, replay.i + 1).map((b) => b.track) : run ? songs(run.feed) : undefined;
  return (
    <div className="solo">
      <Stage size="page" track={replay ? shown!.at(-1) : run?.current} silent chain={shown} curve={run ? undefined : <Sleeves />}>
        <div className="bar"><a className="link" href="#/">Home</a><span>{run ? 'Final' : 'Solo'}</span></div>
        <div className="middle">
          {replay ? (
            <ReplayCard run={replay} />
          ) : run ? (
            <>
              <Title text={run.links >= RULES.soloLinks ? 'Full chain.' : 'Chain broken.'} />
              <p className="final">{run.score} points, {run.links} of {RULES.soloLinks} links</p>
            </>
          ) : (
            <Title text="The daily chain." />
          )}
        </div>
      </Stage>
      <div className="under">
        {run ? (
          <section className="center" data-testid="solo-result">
            <button className="primary wide" onClick={() => start('practice')}>Practice run</button>
            <RecapButton recap={soloRecap(user?.username ?? '', run.day, run)} />
          </section>
        ) : (
          <section className="center">
            {mine ? (
              <>
                <p className="done">Today: <b>{mine.score}</b> points, {mine.links} links</p>
                <button className="primary wide" data-testid="practice" onClick={() => start('practice')}>Practice run</button>
                <RecapButton recap={soloRecap(mine.username, board.day, mine)} />
              </>
            ) : (
              <>
                <button className="primary wide" data-testid="daily" onClick={() => start('daily')}>Run today's chain</button>
                <button className="grey wide" data-testid="practice" onClick={() => start('practice')}>Practice run</button>
              </>
            )}
            <p className="hint">
              Everybody gets the same song. Build off it {RULES.soloLinks} links deep, {RULES.turnSeconds} seconds a link.{' '}
              Miss and you get a strike and a new song. Every song you're dealt samples another record. Play that record for +{RULES.sampleBonus.direct}.{' '}
              {RULES.maxStrikes} strikes ends it. One shot a day, new song at midnight Eastern.
            </p>
          </section>
        )}
      <section className="ranks">
        <h2>Today's board</h2>
        {board?.players.length === 0 && <p className="empty">Nobody has run it yet. Set the mark.</p>}
        {!!board?.players.length && (
          <table>
            <thead>
              <tr><th>#</th><th>Player</th><th>Points</th><th>Links</th><th>Strikes</th></tr>
            </thead>
            <tbody>
              {board.players.map((p, i) => (
                <tr key={p.username} className={p.username === user?.username ? 'mine' : ''}>
                  <td>{i + 1}</td><td>{p.username}</td><td>{p.score}</td><td>{p.links}</td><td>{p.strikes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
        {run && <Feed feed={run.feed} names={[user?.username ?? 'you']} />}
      </div>
    </div>
  );
}

function Run({ run, offset }: { run: SoloView; offset: number }) {
  const left = useSecondsLeft(run.deadline, offset);
  const [searching, setSearching] = useState(false);
  useEffect(() => setSearching(false), [run.feed.length]);
  useTicks(left, true);
  const [moment, skip] = useMoment(run.feed);
  const card = moment && !(searching && matchMedia('(max-width: 860px)').matches) ? moment : null;
  const struck = run.feed.at(-2)?.kind === 'miss' ? run.feed.at(-2) : undefined;
  return (
    <div className={`solo ${searching ? 'searching' : ''}`}>
      <Stage
        size="play"
        track={run.current}
        chain={songs(run.feed)}
        left={left}
        lead={lead(run.feed)}
        burst={moment?.at.kind === 'hit' ? { id: moment.id, power: moment.at.cousins ? 1 : 0.7 } : null}
      >
        <div className="bar">
          <a className="link" href="#/">Home</a>
          <span>{run.day ? `Daily, ${dateLabel(run.day)}` : 'Practice run'}</span>
          <span className="clock" data-testid="clock">{clock(left)}</span>
        </div>
        <div className="middle">
          {card ? (
            <MomentCard key={card.id} at={card.at} skip={skip} />
          ) : (
            <>
              <Title text={run.current.title} id="current-title" />
              <p className="artist">{run.current.artist}</p>
              <Hearing />
              {!run.current.preview && <p className="note">No audio clip for this one</p>}
            </>
          )}
        </div>
      </Stage>
      <div className="under">
        <Picker
          key={run.feed.length}
          heading={struck ? `Strike. New song. Play its sample for +${RULES.sampleBonus.direct}.` : 'Connect it.'}
          event="solo:play"
          open={searching}
          setOpen={setSearching}
        />
        {struck?.missed && !searching && <SampleTap name={struck.missed}>That last one samples </SampleTap>}
        <div className="lines">
          <Line label="Score"><b className="score" data-testid="solo-score"><Count to={run.score} /></b></Line>
          <Line label="Links"><b data-testid="solo-links">{run.links}</b> of {RULES.soloLinks}</Line>
          <Line label="Strikes"><Strikes n={run.strikes} /></Line>
          <Blocked links={run.blocked} />
        </div>
        <Feed feed={run.feed} names={['you']} />
        <p className="hint">The clock keeps running if you leave.</p>
      </div>
    </div>
  );
}
