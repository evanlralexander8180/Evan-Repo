import { useCallback, useEffect, useState } from 'react';
import { RULES } from '../shared/rules';
import type { DailyBoard, FeedEntry, SoloView, User } from '../shared/types';
import { api, socket } from './net';
import { Blocked, Feed, NowPlaying, Picker, Strikes, useSecondsLeft } from './pieces';
import { RecapButton } from './Recap';
import { symbols, type Recap } from './share';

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
    caption: `Pass the Aux ${label.toLowerCase()}: ${r.score} points\n${symbols(r.feed)}`,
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

  const start = (mode: 'daily' | 'practice') => (user ? socket.emit('solo:start', mode) : needLogin());

  if (run?.status === 'playing') return <Run run={run} offset={offset} />;

  const mine = board?.mine;
  return (
    <div className="solo">
      {run ? (
        <section className="panel center result" data-testid="solo-result">
          <h2>{run.links >= RULES.soloLinks ? 'Full chain.' : 'Chain broken.'}</h2>
          <p className="final">
            <b className="p0">{run.score}</b> points, {run.links} of {RULES.soloLinks} links
          </p>
          <div className="recap-actions">
            <RecapButton recap={soloRecap(user?.username ?? '', run.day, run)} />
            <button className="primary" onClick={() => start('practice')}>Practice run</button>
          </div>
        </section>
      ) : (
        <section className="hero">
          <h1>The daily chain.</h1>
          <p>
            Everybody gets the same song. Build off it {RULES.soloLinks} links deep, {RULES.turnSeconds} seconds a link.{' '}
            Miss and you get a strike and a new song. {RULES.maxStrikes} strikes ends it. One shot a day, new song at midnight Eastern.
          </p>
          <div className="hero-actions">
            {mine ? (
              <>
                <span className="done">
                  Today: <b>{mine.score}</b> points, {mine.links} links
                </span>
                <RecapButton recap={soloRecap(mine.username, board.day, mine)} />
              </>
            ) : (
              <button className="primary" data-testid="daily" onClick={() => start('daily')}>Run today's chain</button>
            )}
            <button className="ghost" data-testid="practice" onClick={() => start('practice')}>Practice run</button>
          </div>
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
  );
}

function Run({ run, offset }: { run: SoloView; offset: number }) {
  const left = useSecondsLeft(run.deadline, offset);
  return (
    <div className="solo">
      <div className="roombar">
        <span>{run.day ? `Daily chain, ${dateLabel(run.day)}` : 'Practice run'}</span>
        <span>The clock keeps running if you leave</span>
      </div>
      <div className="solobar">
        <div>
          <span className="score p0" data-testid="solo-score">{run.score}</span>
          <Strikes n={run.strikes} />
        </div>
        <div className={`clock still ${left <= 10 ? 'hot' : ''}`}>{left}</div>
        <div className="linkcount">
          <b data-testid="solo-links">{run.links}</b> of {RULES.soloLinks} links
        </div>
      </div>
      <NowPlaying track={run.current} by={0} />
      <Picker key={run.feed.length} heading={run.feed.at(-2)?.kind === 'miss' ? 'Strike. New song, connect it.' : 'Connect it.'} event="solo:play" />
      <Blocked links={run.blocked} />
      <Feed feed={run.feed} names={['you']} />
    </div>
  );
}
