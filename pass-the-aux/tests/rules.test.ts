import { describe, expect, it, vi } from 'vitest';
import { GroupGraph, RULES, SampleGraph, elo, evaluate, expandNicknames, score, songKey, titleWords, trackArtists } from '../src/shared/rules';
import { loadGroups, loadSamples } from '../src/server/data';
import { Chain } from '../src/server/chain';
import { Room } from '../src/server/game';
import { Solo } from '../src/server/solo';
import { STARTERS, type Starter } from '../data/starters';
import { dealer, starterFor, today } from '../src/server/daily';
import type { SampleRow } from '../src/shared/rules';
import type { BlockedLink, Link, Track } from '../src/shared/types';

const SAMPLES: SampleRow[] = [
  ['Kanye West', 'Stronger', 'Daft Punk', 'Harder, Better, Faster, Stronger'],
  ['Mariah Carey', 'Fantasy', 'Tom Tom Club', 'Genius of Love'],
  ['Latto', 'Big Energy', 'Tom Tom Club', 'Genius of Love'],
  ['Coolio', "Gangsta's Paradise", 'Stevie Wonder', 'Pastime Paradise'],
];
const graph = new SampleGraph(SAMPLES);
const graphs = {
  samples: graph,
  groups: new GroupGraph([
    ["Destiny's Child", 'Beyoncé', 'Kelly Rowland'],
    ['Fugees', 'Lauryn Hill'],
    ['N.W.A.', 'Ice Cube'],
  ]),
};
const closed = (links: Link[]): BlockedLink[] => links.map((l) => ({ ...l, turnsLeft: null }));
const t = (artist: string, title: string): Track => ({ id: `${artist}-${title}`, artist, title });

describe('artists', () => {
  it('splits collaborators and reads features from the title', () => {
    expect(trackArtists(t('Future', 'Life Is Good (feat. Drake)'))).toEqual(['future', 'drake']);
    expect(trackArtists(t('JAY-Z & Kanye West', 'Otis'))).toEqual(['jay z', 'kanye west']);
    expect(trackArtists(t('Usher', 'Yeah! (feat. Lil Jon & Ludacris)'))).toEqual(['usher', 'lil jon', 'ludacris']);
  });
  it('keeps group names whole', () => {
    expect(trackArtists(t('Earth, Wind & Fire', 'September'))).toEqual(['earth wind and fire']);
    expect(trackArtists(t('Tyler, The Creator', 'EARFQUAKE'))).toContain('tyler the creator');
    expect(trackArtists(t('Kool & The Gang', 'Celebration'))).toContain('kool and the gang');
    expect(trackArtists(t('The Isley Brothers', 'Shout'))).toEqual(['isley brothers']);
  });
});

describe('title words', () => {
  it('drops filler, features, and version tags', () => {
    expect(titleWords('Love the Way You Lie (feat. Rihanna)')).toEqual(['love', 'way', 'lie']);
    expect(titleWords('Billie Jean - 2012 Remaster')).toEqual(['billie', 'jean']);
    expect(titleWords("Wanna Be Startin' Somethin'")).toEqual(['wanna', 'starting', 'something']);
  });
  it('matches plurals', () => {
    expect(titleWords('Good Days')).toContain('day');
    expect(titleWords('It Was a Good Day')).toContain('day');
  });
  const same = (a: string, b: string) => titleWords(a).some((w) => titleWords(b).includes(w));
  it('hears past slang spellings', () => {
    for (const [a, b] of [
      ['Playas Gon Play', 'Players'], ['Playaz Club', 'Player'], ['Gangsta Nation', 'Gangsters'], ["Rollin'", 'Rolling Stone'], ['Rollin', 'Rolling Stone'],
      ['Luv U Better', 'Love On Top'], ['Boyz', 'Boy'], ['Ladies Night', 'Lady'], ['Hot in Herre Tonite', 'Tonight'], ['Shake Ya Thang', 'Wild Thing'],
      ['Killa Cam', 'Killers'], ['Brotha', 'Brothers'], ['2 Step', 'Two Weeks'], ['Kisses', 'Kiss'],
    ]) expect([a, b, same(a, b)]).toEqual([a, b, true]);
  });
  it("doesn't stretch it to different words", () => {
    for (const [a, b] of [['Mama', 'Mamer'], ['Thin', 'Thing'], ['Paris', 'Pari'], ["She's Gone", 'Sh Boom'], ['Tha Block', 'Da Way'], ['Kinda', 'Kinder'], ['Bus', 'Bu']])
      expect([a, b, same(a, b)]).toEqual([a, b, false]);
  });
  it('counts words in parentheses, but not labels or features', () => {
    expect(titleWords('(You Drive Me) Crazy')).toEqual(['crazy', 'drive']);
    expect(titleWords('Kiss Kiss [Bang Bang]')).toEqual(['kiss', 'bang']);
    expect(titleWords('Fool (The Way We Live)')).toEqual(['fool', 'way', 'live']);
    for (const label of ['(Remix)', '(Radio Edit)', '(2011 Remastered Version)', '(Live)', '[Live at Wembley]', '(feat. Drake)', '(A Cappella)', '(From "Frozen")', "(Taylor's Version)", '(Sped Up)', '(En Vivo)', '(with Drake)'])
      expect([label, titleWords(`Crazy ${label}`)]).toEqual([label, ['crazy']]);
  });
  it('counts a label word when it is part of what the song is called', () => {
    for (const [title, words] of [
      ['Turn It Up (On the Radio)', ['turn', 'up', 'radio']], ['Crazy (Dance With Me)', ['crazy', 'dance']], ['Crazy (Live for You)', ['crazy', 'live']],
      ['Crazy (Live Forever)', ['crazy', 'live', 'forever']], ['Crazy (Everybody Dance Now)', ['crazy', 'everybody', 'dance', 'now']],
      ['Crazy (In the Mix)', ['crazy', 'mix']], ['Crazy (Remix to Ignition)', ['crazy', 'remix', 'ignition']], ['Crazy (9 to 5)', ['crazy', 'nine', 'five']],
      ['Crazy (Dance, Dance, Dance)', ['crazy', 'dance']], ['Part of Me', ['part']], ['Part-Time Lover', ['part', 'time', 'lover']],
      ['Live Forever', ['live', 'forever']], ['Radio', ['radio']], ['Too Deep for the Intro', ['too', 'deep', 'intro']], ['Pt. 2', ['part', 'two']],
    ] as const) expect([title, titleWords(title)]).toEqual([title, words]);
  });
  it('still drops a label that only says which recording it is', () => {
    for (const label of [
      '(Live in Paris)', '(Remix 2003)', '(Part I)', '(Radio Remix 2)', '(The Remix)', '(Original)', '(Radio)', '(Extended Dance Mix)', '(Part 2)', '(Pt. II)', '(Main Title)',
      '(Bonus Track)', '(Interlude)', '[Remix feat. Drake]', '(Live, 1992)', '- Live', '- Radio Edit', 'Remix', 'Interlude', ', Pt. 2', 'Part II',
    ]) expect([label, titleWords(`Crazy ${label}`)]).toEqual([label, ['crazy']]);
    expect(titleWords('Intro')).toEqual([]);
    expect(titleWords('Intro / Crazy')).toEqual(['crazy']);
    expect(titleWords('Crazy (Drake Remix)')).toEqual(['crazy', 'drake']);
  });
  it('treats different releases as one song', () => {
    expect(songKey(t('Michael Jackson', 'Billie Jean - 2012 Remaster'))).toBe(songKey(t('Michael Jackson', 'Billie Jean')));
  });
});

describe('links and scoring', () => {
  it('scores artist and title links', () => {
    const artist = evaluate(t('Drake', "God's Plan"), t('Future', 'Life Is Good (feat. Drake)'), [], graphs);
    expect(score(artist, 60)!.points).toBe(1);
    const title = evaluate(t('SZA', 'Good Days'), t('Ice Cube', 'It Was a Good Day'), [], graphs);
    expect(score(title, 60)!.points).toBe(2);
    const both = evaluate(t('Beyoncé', 'Love On Top'), t('Beyoncé', 'Drunk in Love (feat. JAY-Z)'), [], graphs);
    expect(score(both, 60)!.points).toBe(3);
  });
  it('adds the quick draw bonus', () => {
    const ev = evaluate(t('Drake', "God's Plan"), t('Drake', 'Passionfruit'), [], graphs);
    expect(score(ev, 5)!.points).toBe(2 + 5); // artist, quick draw, 55 seconds left
  });
  it('adds a point for every full ten seconds left, the way the clock shows them', () => {
    const ev = evaluate(t('Drake', "God's Plan"), t('Drake', 'Passionfruit'), [], graphs);
    expect([18.5, 30, 30.5, 40, 50, 50.1, 51, 60, 63].map((s) => score(ev, s)!.points - 1)).toEqual([4, 3, 3, 2, 1, 1, 0, 0, 0]);
    expect(score(ev, 11)!.points).toBe(1 + 4);
    expect(score(ev, 18.5)!.breakdown.at(-1)).toEqual({ label: 'Time left', pts: 4, time: true });
  });
  it('returns null with no connection', () => {
    expect(score(evaluate(t('Drake', 'Passionfruit'), t('Queen', "Don't Stop Me Now"), [], graphs), 60)).toBeNull();
  });
  it('blocks a link that is off limits', () => {
    const ev = evaluate(t('Drake', "God's Plan"), t('Drake', 'Passionfruit'), closed([{ kind: 'artist', value: 'drake' }]), graphs);
    expect(score(ev, 60)).toBeNull();
    expect(ev.blocked).toContain('drake');
  });
  it('finds sample bonuses in either direction', () => {
    const stronger = t('Kanye West', 'Stronger');
    const hbfs = t('Daft Punk', 'Harder, Better, Faster, Stronger');
    expect(graph.links(stronger, hbfs)[0].kind).toBe('direct');
    expect(graph.links(hbfs, stronger)[0].kind).toBe('direct');
    expect(graph.links(t('Mariah Carey', 'Fantasy'), t('Latto', 'Big Energy'))[0].kind).toBe('shared');
    expect(graph.links(stronger, t('Daft Punk', 'One More Time'))[0].kind).toBe('artist');
    expect(graph.links(stronger, t('Drake', 'Passionfruit'))).toEqual([]);
    // direct sample + shared word "stronger" = 8 + 2
    expect(score(evaluate(stronger, hbfs, [], graphs), 60)!.points).toBe(10);
    // two songs built on one record, a point less than the original
    expect(score(evaluate(t('Mariah Carey', 'Fantasy'), t('Latto', 'Big Energy'), [], graphs), 60)!.points).toBe(7);
    // a sample alone is a valid connection
    expect(score(evaluate(t('Coolio', "Gangsta's Paradise"), t('Stevie Wonder', 'Superstition'), [], graphs), 60)!.points).toBe(3);
  });
  it("does not credit a remix's sample to the original", () => {
    const g = new SampleGraph([['2Pac', 'California Love (remix)', 'Kleeer', 'Intimate Connection']]);
    const source = t('Kleeer', 'Intimate Connection');
    expect(g.links(t('2Pac', 'California Love (feat. Dr. Dre)'), source)).toEqual([]);
    expect(g.links(t('2Pac', 'California Love (Remix)'), source)[0].kind).toBe('direct');
  });
  it('matches titles that differ only by a parts ending', () => {
    const g = new SampleGraph([['Ice Cube', 'It Was a Good Day', 'The Isley Brothers', 'Footsteps in the Dark, Parts 1 & 2']]);
    expect(g.links(t('Ice Cube', 'It Was a Good Day'), t('The Isley Brothers', 'Footsteps in the Dark'))[0].kind).toBe('direct');
  });
  it('burns a sampled record and a sampled artist', () => {
    const first = score(evaluate(t('Mariah Carey', 'Fantasy'), t('Latto', 'Big Energy'), [], graphs), 60)!;
    expect(first.links).toEqual([{ kind: 'sample', value: 'genius of love by tom tom club', cousins: true }]);
    expect(score(evaluate(t('Latto', 'Big Energy'), t('Mariah Carey', 'Fantasy'), closed(first.links), graphs), 60)).toBeNull();
    const artist = closed([{ kind: 'sample', value: 'stevie wonder' }]);
    expect(score(evaluate(t('Coolio', "Gangsta's Paradise"), t('Stevie Wonder', 'Superstition'), artist, graphs), 60)).toBeNull();
  });
  it('elo is zero-sum', () => {
    expect(elo(1000, 1000, 1)).toEqual([16, -16]);
    expect(elo(1000, 1000, 0.5)).toEqual([0, 0]);
  });
});

describe('group links', () => {
  const beyonce = t('Beyoncé', 'Halo');
  const dc = t("Destiny's Child", 'Say My Name');
  it('counts a current or former member, in both directions', () => {
    expect(score(evaluate(beyonce, dc, [], graphs), 60)!.points).toBe(1);
    expect(score(evaluate(dc, beyonce, [], graphs), 60)!.points).toBe(1);
    expect(score(evaluate(t('Fugees', 'Ready or Not'), t('Lauryn Hill', 'Ex-Factor'), [], graphs), 60)!.points).toBe(1);
    expect(score(evaluate(t('Ice Cube', 'Check Yo Self'), t('N.W.A.', 'Express Yourself'), [], graphs), 60)!.points).toBe(1);
  });
  it('does not count two members of the same group', () => {
    expect(score(evaluate(beyonce, t('Kelly Rowland', 'Motivation'), [], graphs), 60)).toBeNull();
  });
  it('blocks bouncing between a member and the group', () => {
    const first = score(evaluate(beyonce, dc, [], graphs), 60)!;
    const back = evaluate(dc, t('Beyoncé', 'Formation'), closed(first.links), graphs);
    expect(score(back, 30)).toBeNull();
    expect(back.blocked).toContain('group');
  });
});

describe('back to back limits', () => {
  const drake = (n: number) => t('Drake', `Song${n}`);
  function drakeTwice() {
    const chain = new Chain(graphs);
    chain.open(drake(0));
    expect(chain.connect(drake(1), 30).ok).toBe(true);
    expect(chain.blocked()).toEqual([]);
    expect(chain.connect(drake(2), 30).ok).toBe(true);
    return chain;
  }

  it('lets an artist score twice in a row, then rests it for exactly 3 turns', () => {
    const chain = drakeTwice();
    for (const turnsLeft of [3, 2, 1]) {
      expect(chain.blocked()).toEqual([{ kind: 'artist', value: 'drake', turnsLeft }]);
      const s = turnsLeft === 1 ? '' : 's';
      expect(chain.connect(drake(3), 30)).toEqual({
        ok: false,
        reason: `Off limits: artist "drake" for ${turnsLeft} more turn${s}`,
      });
      chain.pass();
    }
    expect(chain.blocked()).toEqual([]);
    expect(chain.connect(drake(3), 30).ok).toBe(true);
  });

  it('works the same for a title word', () => {
    const chain = new Chain(graphs);
    chain.open(t('A', 'Love One'));
    expect(chain.connect(t('B', 'Love Two'), 30).ok).toBe(true);
    expect(chain.connect(t('C', 'Love Three'), 30).ok).toBe(true);
    expect(chain.connect(t('D', 'Love Four'), 30).ok).toBe(false);
  });

  it('starts the count over when something else scores in between', () => {
    const chain = new Chain(graphs);
    chain.open(t('Drake', 'Alpha'));
    chain.connect(t('Drake', 'Bravo'), 30); // drake 1
    chain.connect(t('Future', 'Bravo Charlie'), 30); // the word, not drake
    chain.connect(t('Future & Drake', 'Delta'), 30);
    chain.connect(t('Drake', 'Echo'), 30); // drake 1 again
    expect(chain.blocked()).toEqual([]);
  });

  it('counts across a miss, since nothing else connected', () => {
    const chain = new Chain(graphs);
    chain.open(drake(0));
    chain.connect(drake(1), 30);
    chain.pass();
    chain.connect(drake(2), 30);
    expect(chain.blocked()).toMatchObject([{ value: 'drake', turnsLeft: 3 }]);
  });

  it('still allows a pick that has another open link', () => {
    const chain = drakeTwice();
    const result = chain.connect(t('Drake', 'Song2 Again'), 60);
    expect(result).toMatchObject({ ok: true, score: { points: 2 } }); // the word only
  });

  it('leaves the original open after two cousins score, without naming it', () => {
    const more = { ...graphs, samples: new SampleGraph([...SAMPLES, ['Third', 'Zebra', 'Tom Tom Club', 'Genius of Love']]) };
    const source = t('Tom Tom Club', 'Genius of Love');
    const start = () => {
      const chain = new Chain(more);
      chain.open(t('Mariah Carey', 'Fantasy'));
      const won = chain.connect(t('Latto', 'Big Energy'), 60);
      if (!won.ok) throw new Error('cousins should connect');
      return { chain, feed: [{ n: 2, kind: 'play' as const, by: 0, track: t('Latto', 'Big Energy'), points: 7, breakdown: won.score.breakdown }] };
    };
    const { chain, feed } = start();
    expect(JSON.stringify([chain.feedView(feed), chain.blockedView()])).not.toMatch(/genius|tom tom/i);
    expect(chain.connect(t('Third', 'Zebra'), 60)).toEqual({ ok: false, reason: 'Off limits: two songs already scored off that sample' });
    expect(chain.connect(source, 60)).toMatchObject({ ok: true, score: { points: 8 } });
    // now it's used up, so it can be named
    expect(chain.blockedView()).toEqual([{ kind: 'sample', value: 'genius of love by tom tom club', turnsLeft: null }]);
    expect(JSON.stringify(chain.feedView(feed))).toMatch(/genius of love/i);
    // a cousin can still link back to the original by its artist, at the smaller bonus
    expect(chain.connect(t('Third', 'Zebra'), 60)).toMatchObject({ ok: true, score: { points: RULES.sampleBonus.artist } });
    // the original first closes it for cousins too
    const other = new Chain(more);
    other.open(t('Mariah Carey', 'Fantasy'));
    expect(other.connect(source, 60).ok).toBe(true);
    expect(other.connect(t('Third', 'Zebra'), 60)).toMatchObject({ ok: true, score: { points: RULES.sampleBonus.artist } });
  });

  it('keeps samples and group links to once a match', () => {
    const chain = new Chain(graphs);
    chain.open(t('Kanye West', 'Stronger'));
    chain.connect(t('Daft Punk', 'Harder, Better, Faster, Stronger'), 30);
    chain.open(t('Beyoncé', 'Halo'));
    chain.connect(t("Destiny's Child", 'Say My Name'), 30);
    for (let i = 0; i < 10; i++) chain.pass();
    expect(chain.blocked().map((l) => [l.kind, l.turnsLeft])).toEqual([['sample', null], ['group', null]]);
  });
});

describe('samples in the recap', () => {
  const graph = new SampleGraph([
    ['Biggie', 'Juicy', 'Mtume', 'Juicy Fruit'],
    ['Biggie', 'Juicy', 'Mtume', 'Juicy Fruit (live)'],
    ['Biggie', 'Juicy', 'Biggie', 'Juicy'],
    ['Biggie', 'Juicy (remix)', 'Someone', 'Else'],
  ]);

  it('names what a song samples, once, and never itself or a remix sample', () => {
    expect(graph.sampledIn(t('Biggie', 'Juicy'))).toHaveLength(1);
    expect(graph.sampledIn(t('Biggie', 'Juicy'))[0]).toMatch(/^Juicy Fruit.* by Mtume$/);
    expect(graph.sampledIn(t('Mtume', 'Juicy Fruit'))).toEqual([]);
  });

  it('leads with the source that gets sampled most', () => {
    const g = new SampleGraph([
      ['Star', 'Hit', 'Rare', 'Aaa'], ['Star', 'Hit', 'Legend', 'Break'], ['Other', 'Tune', 'Legend', 'Break'],
    ]);
    expect(g.sampledIn(t('Star', 'Hit'))).toEqual(['Break by Legend', 'Aaa by Rare']);
  });

  it('stays hidden until the game is over', () => {
    const solo = new Solo(1, null, t('Biggie', 'Juicy'), { ...graphs, samples: graph },
      { at: (n) => ['Artist', `Song ${n}`, n], load: async ([a, b]) => t(a, b) }, { onChange: () => {}, onFinish: () => {} });
    expect(JSON.stringify(solo.view())).not.toContain('Mtume');
    for (let i = 0; i < RULES.maxStrikes; i++) solo.play(t(`Nobody${i}`, `Zz${i}`));
    expect(solo.status).toBe('finished');
    expect(solo.view().feed[0].samples?.[0]).toMatch(/Mtume/);
    expect(solo.view().feed[1].samples).toBeUndefined();
  });
});

describe('search', () => {
  it('understands nicknames', () => {
    expect(expandNicknames('biggie juicy')).toBe('the notorious big juicy');
    expect(expandNicknames('Tupac changes')).toBe('2pac changes');
  });
});

describe('room', () => {
  const users = [
    { id: 1, username: 'ace', rating: 1000 },
    { id: 2, username: 'bo', rating: 1000 },
  ];
  function setup() {
    const onFinish = vi.fn(() => [16, -16] as [number, number]);
    const room = new Room('TEST', graphs, { onChange: () => {}, onFinish });
    users.forEach((u) => room.join(u));
    return { room, onFinish };
  }

  it('runs a turn cycle with free picks, scoring, and repeats refused', () => {
    vi.useFakeTimers();
    const { room } = setup();
    expect(room.start(1)).toBeNull();
    expect(room.play(2, t('Drake', 'Passionfruit'))).toMatch(/not your turn/i);
    room.play(1, t('Drake', "God's Plan"));
    expect(room.sides[0].score).toBe(6); // a free pick earns its time and nothing else
    room.play(2, t('Future', 'Life Is Good (feat. Drake)'));
    expect(room.sides[1].score).toBe(8); // artist, quick draw, 60 seconds left
    expect(room.play(1, t('Drake', "God's Plan"))).toMatch(/already played/i);
    room.play(1, t('Queen', "Don't Stop Me Now"));
    expect(room.sides[0].strikes).toBe(1);
    expect(room.freePlay).toBe(true);
    room.dispose();
    vi.useRealTimers();
  });

  it('times a pick from when it was sent, but never from the turn before', () => {
    vi.useFakeTimers();
    const { room } = setup();
    room.start(1);
    vi.advanceTimersByTime(10_000);
    const sent = Date.now();
    vi.advanceTimersByTime(3_000); // the song lookup was slow
    room.play(1, t('Drake', "God's Plan"), sent);
    expect(room.sides[0].score).toBe(5);
    vi.advanceTimersByTime(20_000);
    room.play(2, t('Drake', 'Passionfruit'), sent); // sent before this turn began
    expect(room.sides[1].score).toBe(1 + 4);
    room.dispose();
    vi.useRealTimers();
  });

  it('strikes on timeout and ends the match at five strikes', () => {
    vi.useFakeTimers();
    const { room, onFinish } = setup();
    room.start(1);
    // player 0 times out five times; player 1 times out four times in between
    expect(RULES.maxStrikes).toBe(5);
    for (let i = 0; i < 8; i++) vi.advanceTimersByTime(RULES.turnSeconds * 1000);
    expect(room.status).toBe('playing');
    for (let i = 0; i < 1; i++) vi.advanceTimersByTime(RULES.turnSeconds * 1000 + 5);
    expect(room.status).toBe('finished');
    expect(room.winner).toBe(1);
    expect(room.view().forfeit).toBe(false); // struck out, didn't walk out
    expect(onFinish).toHaveBeenCalledOnce();
    vi.useRealTimers();
  });

  it('holds a link off limits for both players, through misses and free picks', () => {
    vi.useFakeTimers();
    const { room } = setup();
    room.start(1);
    room.play(1, t('Drake', "God's Plan"));
    room.play(2, t('Drake', 'Passionfruit'));
    room.play(1, t('Drake', 'Controlla')); // second in a row
    room.play(2, t('Drake', 'Nonstop')); // strike, turn 1 of the rest
    expect(room.feed.at(-1)!.reason).toBe('Off limits: artist "drake" for 3 more turns');
    room.play(1, t('Drake', 'Laugh Now')); // free pick, turn 2
    room.play(2, t('Drake', 'Nonstop')); // strike, turn 3
    expect(room.sides[1].strikes).toBe(2);
    expect(room.view().blocked).toEqual([]);
    room.dispose();
    vi.useRealTimers();
  });

  it('opens everything up on a rematch', () => {
    const { room } = setup();
    room.start(1);
    room.play(1, t('Kanye West', 'Stronger'));
    room.play(2, t('Daft Punk', 'Harder, Better, Faster, Stronger'));
    expect(room.view().blocked).toHaveLength(1);
    room.leave(2);
    expect(room.view().forfeit).toBe(true);
    room.join(users[1]);
    room.start(1);
    expect(room.view().forfeit).toBe(false);
    expect(room.view().blocked).toEqual([]);
    room.dispose();
  });

  it('forfeits when a player walks out mid-match', () => {
    const { room } = setup();
    room.start(1);
    room.leave(1);
    expect(room.status).toBe('finished');
    expect(room.winner).toBe(1);
  });

  it('gives every turn a full minute', () => {
    expect(RULES.turnSeconds).toBe(60);
  });

  it('keeps a waiting seat through a dropped connection, but gives it up to someone who shows up', () => {
    const room = new Room('TEST', graphs, { onChange: () => {}, onFinish: () => null });
    room.join(users[0]);
    room.setConnected(1, false); // off texting the code
    room.join(users[1]);
    expect(room.start(2)).toMatch(/stepped away/i);
    room.join(users[0]);
    expect(room.players).toHaveLength(2);
    room.setConnected(1, false);
    expect(room.join({ id: 3, username: 'cy', rating: 1000 })).toBeNull();
    expect(room.players.map((p) => p.name).sort()).toEqual(['bo', 'cy']);
  });
});

describe('team battles', () => {
  const people = Array.from({ length: 9 }, (_, i) => ({ id: i + 1, username: `p${i + 1}`, rating: 1000 }));
  /** Orange: 1, 3, 5. Teal: 2, 4. */
  function setup(n = 5) {
    const onFinish = vi.fn(() => null);
    const room = new Room('TEAM', graphs, { onChange: () => {}, onFinish }, true);
    people.slice(0, n).forEach((u) => room.join(u));
    return { room, onFinish };
  }
  const names = (room: Room, side: number) => room.on(side).map((p) => p.name);

  it('fills the smaller team, allows switching, and stops at four a side', () => {
    const { room } = setup();
    expect([names(room, 0), names(room, 1)]).toEqual([['p1', 'p3', 'p5'], ['p2', 'p4']]);
    expect(room.join(people[0], 1)).toBeNull();
    expect([names(room, 0), names(room, 1)]).toEqual([['p3', 'p5'], ['p1', 'p2', 'p4']]);
    const { room: full } = setup(8);
    expect(full.join(people[8])).toMatch(/full/i);
    expect(full.join(people[0], 1)).toMatch(/full/i);
    expect(names(full, 0)).toContain('p1'); // a refused switch leaves you where you were
  });

  it('lets only the host start, and needs both teams', () => {
    const { room } = setup(2);
    expect(room.start(2)).toMatch(/host/i);
    room.join(people[1], 0);
    expect(room.start(1)).toMatch(/at least one/i);
    room.join(people[1], 1);
    expect(room.start(1)).toBeNull();
    expect(room.join(people[2])).toMatch(/already started/i);
    room.dispose();
  });

  it('rotates teammates and shares the score and strikes', () => {
    const { room } = setup();
    room.start(1);
    const order: number[] = [];
    for (let i = 0; i < 8; i++) {
      order.push(room.up!);
      expect(room.play(room.up! === 1 ? 3 : 1, t('X', 'Y'))).toMatch(/not your turn/i);
      room.play(room.up!, t(`Artist ${i}`, i % 2 ? `Zed${i}` : `Word${i}`)); // alternates free picks and misses
    }
    expect(order).toEqual([1, 2, 3, 4, 5, 2, 1, 4]);
    expect(room.sides[1].strikes).toBe(4); // two each from p2 and p4
    expect(room.feed[2].who).toBe('p3');
    expect(room.sides.map((s) => s.turnsLeft)).toEqual([6, 6]);
    room.dispose();
  });

  it('hands the turn to a teammate when the player who is up drops, on the same clock', () => {
    vi.useFakeTimers();
    const { room } = setup();
    room.start(1);
    const deadline = room.deadline;
    vi.advanceTimersByTime(20_000);
    room.setConnected(1, false);
    expect(room.up).toBe(3);
    expect(room.deadline).toBe(deadline);
    room.play(3, t('Drake', "God's Plan"));
    room.play(2, t('Drake', 'Passionfruit'));
    expect(room.up).toBe(5); // p1 is still away
    room.dispose();
    vi.useRealTimers();
  });

  it('forfeits only when a whole team has left', () => {
    const { room, onFinish } = setup();
    room.start(1);
    room.leave(2);
    expect(room.status).toBe('playing');
    room.leave(4);
    expect(room.status).toBe('finished');
    expect(room.winner).toBe(0);
    expect(onFinish).toHaveBeenCalledOnce();
    expect(room.ratingDelta).toBeNull();
    expect(room.view().forfeit).toBe(true);
  });

  it('lets someone jump onto a team mid-battle, and gives them a turn', () => {
    const { room } = setup(2);
    room.join(people[1], 1);
    room.start(1);
    expect(room.join(people[2])).toMatch(/already started/i); // opening the room only watches
    expect(room.join(people[2], 1)).toBeNull();
    const order: number[] = [];
    for (let i = 0; i < 4; i++) {
      order.push(room.up!);
      room.play(room.up!, t(`Artist ${i}`, i % 2 ? `Zed${i}` : `Word${i}`));
    }
    expect(order.filter((id) => id !== 1)).toEqual([people[1].id, people[2].id]);
    expect(room.sides.map((s) => s.turnsLeft)).toEqual([8, 8]); // a bigger team gets no extra turns
    expect(room.join(people[2], 0)).toBeNull();
    expect(names(room, 1)).toContain(people[2].username); // no switching sides once it's on
    room.dispose();
  });

  it('keeps a seat for someone who lost their connection mid-battle, but not for someone who left', () => {
    const { room } = setup();
    for (const p of [people[5], people[6]]) room.join(p, 1);
    room.start(1);
    const [side, id] = [1, room.on(1)[0].id];
    while (room.on(side).length < RULES.teamMax) room.join({ id: 100 + room.on(side).length, username: 'x', rating: 1000 }, side);
    room.setConnected(id, false);
    expect(room.join({ id: 200, username: 'late', rating: 1000 }, side)).toMatch(/full/i);
    room.leave(id);
    expect(room.join({ id: 200, username: 'late', rating: 1000 }, side)).toBeNull();
    room.dispose();
  });

  it('seats someone after the last song for the next battle only', () => {
    const { room } = setup(2);
    room.join(people[1], 1);
    room.start(1);
    room.leave(people[1].id);
    expect(room.join(people[2], 1)).toBeNull();
    expect(room.view().sides[1].players.find((p) => p.id === people[2].id)!.next).toBe(true);
    expect(room.start(1)).toBeNull(); // their seat is enough to go again
    expect(room.view().sides[1].players.map((p) => [p.id, p.next])).toEqual([[people[2].id, undefined]]);
    room.dispose();
  });

  it('turns a one-on-one room into teams, but not mid-battle', () => {
    const room = new Room('SOLO', graphs, { onChange: () => {}, onFinish: () => null });
    for (const p of people.slice(0, 2)) room.join(p);
    expect(room.join(people[2], 0)).toMatch(/full/i);
    expect(room.regroup(people[1].id)).toMatch(/host/i);
    room.start(people[0].id);
    expect(room.join(people[2], 0)).toMatch(/already started/i);
    expect(room.regroup(people[0].id)).toMatch(/finish/i);
    room.leave(people[1].id);
    expect(room.regroup(people[0].id)).toBeNull();
    expect(room.view()).toMatchObject({ teams: true, status: 'waiting' });
    expect(room.join(people[2], 1)).toBeNull();
    expect(room.start(people[0].id)).toBeNull();
    room.dispose();
  });

  it('can go back to picking teams, with room for new people', () => {
    const { room } = setup();
    room.start(1);
    room.leave(2);
    room.leave(4);
    expect(room.regroup(3)).toMatch(/host/i);
    expect(room.regroup(1)).toBeNull();
    expect(room.status).toBe('waiting');
    expect([names(room, 0), names(room, 1)]).toEqual([['p1', 'p3', 'p5'], []]);
    expect(room.join(people[6], 1)).toBeNull();
    expect(room.start(1)).toBeNull();
    expect(room.feed).toEqual([]);
    room.dispose();
  });
});

describe('shipped data', () => {
  const real = { samples: new SampleGraph(loadSamples()), groups: new GroupGraph(loadGroups()) };
  it('has the documented samples', () => {
    expect(real.samples.links(t('The Notorious B.I.G.', 'Juicy'), t('Mtume', 'Juicy Fruit'))[0].kind).toBe('direct');
    expect(real.samples.links(t('Kanye West', 'Stronger'), t('Daft Punk', 'Harder, Better, Faster, Stronger'))[0].kind).toBe('direct');
  });
  it('counts songs as cousins even when their sample is credited two ways', () => {
    for (const [a, b] of [
      [t('A Tribe Called Quest', 'The Love'), t('Biz Markie', 'Young Girl Bluez')], // "Doug E. Fresh & M.C. Ricky D", and with "and"
      [t('Shawty Lo', 'Dey Know'), t('Kirk Franklin & GloRilla', 'This Time')],
    ]) expect([a.title, real.samples.links(a, b)[0]?.kind]).toEqual([a.title, 'shared']);
    const g = new SampleGraph([
      ['X', 'One', 'Barry White', 'Playing'], ['Y', 'Two', 'Barry White and His Orchestra', 'Playing'],
      ['Z', 'Three', 'Prince', 'Kiss'], ['W', 'Four', 'Prince Royce', 'Kiss'], ['V', 'Five', 'Lipps, Inc.', 'Funkytown'], ['U', 'Six', 'Lipps, Inc.', 'Funky Town'],
    ]);
    expect(g.links(t('X', 'One'), t('Y', 'Two'))[0].kind).toBe('shared');
    expect(g.links(t('V', 'Five'), t('U', 'Six'))[0].kind).toBe('shared');
    expect(g.links(t('Z', 'Three'), t('W', 'Four'))).toEqual([]);
    // one name per record, so it can't score twice in a match
    expect(g.links(t('Y', 'Two'), t('Barry White and His Orchestra', 'Playing'))[0].value).toBe(g.links(t('X', 'One'), t('Barry White', 'Playing'))[0].value);
    expect(real.samples.links(t('¥$, Kanye West & Ty Dolla $ign', 'GOOD (DON’T DIE)'), t('Donna Summer', 'I Feel Love'))[0]?.kind).toBe('direct');
  });
  it('knows famous samples added from Wikidata and by hand', () => {
    for (const [a, b] of [
      [t('Kris Kross', 'Jump'), t('The Jackson 5', 'I Want You Back')],
      [t('Big Daddy Kane', "Ain't No Half-Steppin'"), t('The Emotions', 'Blind Alley')],
      [t('2Pac', 'Keep Ya Head Up (feat. Dave Hollister)'), t('The Five Stairsteps', 'O-o-h Child')],
      [t('Mos Def', 'Ms. Fat Booty'), t('Aretha Franklin', 'One Step Ahead')],
    ]) expect([a.title, real.samples.links(a, b)[0]?.kind]).toEqual([a.title, 'direct']);
    // Biz Markie and Fat Joe both use the same Lee Dorsey record
    expect(real.samples.links(t('Biz Markie', 'Just a Friend'), t('Fat Joe', 'Flow Joe'))[0]?.kind).toBe('shared');
  });
  it('adds documented samples MusicBrainz is missing', () => {
    const dey = t('Shawty Lo', 'Dey Know');
    for (const now of [t('Kirk Franklin & GloRilla', 'This Time'), t('Kirk Franklin', 'This Time (feat. GloRilla)')]) {
      for (const [a, b] of [[dey, now], [now, dey]]) expect(score(evaluate(a, b, [], real), 60)).toMatchObject({ points: RULES.sampleBonus.shared });
    }
    expect(score(evaluate(dey, t('Mandrill', 'Children of the Sun'), [], real), 60)!.points).toBe(RULES.sampleBonus.direct);
    expect(score(evaluate(dey, t('John Legend', 'This Time'), [], real), 60)).toBeNull(); // same title, different song
  });
  it('has group members, without mixing up acts that share a name', () => {
    expect(real.groups.linked('beyonce', 'destinys child')).toBe(true);
    expect(real.groups.linked('method man', 'wu tang clan')).toBe(true);
    expect(real.groups.linked('jojo', 'jodeci')).toBe(false); // JoJo the solo singer
  });
});

describe('solo', () => {
  const DEALT = ([
    ['Drake', "God's Plan"], ['TLC', 'No Scrubs'], ['Queen', 'Bohemian Rhapsody'],
    ['Usher', 'Yeah!'], ['Adele', 'Hello'], ['Prince', 'Kiss'], ['Nas', 'One Mic'],
  ] as const).map(([artist, title], i): Starter => [artist, title, i]);
  function run(day: string | null = '2026-12-23') {
    const onFinish = vi.fn();
    const at = (n: number) => DEALT[n];
    const load = async ([artist, title]: Starter) => t(artist, title);
    const solo = new Solo(1, day, t('Drake', "God's Plan"), graphs, { at, load }, { onChange: () => {}, onFinish });
    return { solo, onFinish };
  }

  it('deals a new song after each strike and ends on five', () => {
    vi.useFakeTimers();
    const { solo, onFinish } = run();
    solo.play(t('Queen', "Don't Stop Me Now")); // no link
    expect(solo.view()).toMatchObject({ strikes: 1, links: 0, current: { title: 'No Scrubs' } });
    expect(solo.feed.map((f) => [f.kind, !!f.free])).toEqual([['play', true], ['miss', false], ['play', true]]);
    solo.play(t('TLC', 'Waterfalls')); // links to the new song
    expect(solo.view()).toMatchObject({ score: 8, links: 1, strikes: 1 });
    expect(solo.play(t('TLC', 'No Scrubs'))).toMatch(/already in your chain/i);
    vi.advanceTimersByTime(RULES.turnSeconds * 1000 + 5); // timing out deals one too
    expect(solo.view()).toMatchObject({ strikes: 2, current: { title: 'Bohemian Rhapsody' } });
    vi.advanceTimersByTime(RULES.turnSeconds * 2000);
    expect(solo.status).toBe('playing');
    vi.advanceTimersByTime(RULES.turnSeconds * 1000);
    expect(solo.status).toBe('finished');
    expect(solo.feed.at(-1)!.kind).toBe('miss'); // no song after the last strike
    expect(onFinish).toHaveBeenCalledOnce();
    vi.useRealTimers();
  });

  it('never deals a song that is already in the chain', () => {
    const { solo } = run();
    solo.play(t('Drake', 'No Plan'));
    solo.play(t('TLC', 'No Scrubs')); // the song that was up next
    solo.play(t('Nobody', 'Zzz'));
    expect(solo.view().current.title).toBe('Bohemian Rhapsody');
    solo.dispose();
  });

  it('counts a strike as one turn of rest, not two', () => {
    const { solo } = run();
    solo.play(t('Drake', 'Passionfruit'));
    solo.play(t('Drake', 'Controlla'));
    expect(solo.view().blocked).toMatchObject([{ value: 'drake', turnsLeft: 3 }]);
    solo.play(t('Nobody', 'Zzz'));
    expect(solo.view().blocked).toMatchObject([{ value: 'drake', turnsLeft: 2 }]);
    solo.dispose();
  });

  it('deals everyone the same daily songs, with no repeats and no peek at the days ahead', () => {
    const a = dealer('2026-12-23');
    const b = dealer('2026-12-23');
    const songs = Array.from({ length: RULES.maxStrikes }, (_, n) => a(n).join());
    expect(songs).toEqual(Array.from({ length: RULES.maxStrikes }, (_, n) => b(n).join()));
    expect(songs[0]).toBe(starterFor('2026-12-23').join());
    expect(new Set(songs).size).toBe(songs.length);
    for (const day of ['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-30']) expect(songs).not.toContain(starterFor(day).join());
  });

  it('only deals songs with a documented sample, so every new song after a strike has a bonus in it', () => {
    const samples = new SampleGraph(loadSamples());
    const seen = new Set<string>();
    expect(new Set(STARTERS.map(([, , id]) => id)).size).toBe(STARTERS.length);
    for (const [artist, title] of STARTERS) {
      const sources = samples.sampledIn({ artist, title });
      expect(sources, `${artist}, ${title}`).not.toEqual([]);
      // A sample bonus works once per run, so two dealt songs can't lean on the same record.
      for (const s of sources) expect(seen, `${title}: ${s}`).not.toContain(s);
      sources.forEach((s) => seen.add(s));
      // A song listed as sampling itself would hand out the bonus for any pick by the same artist.
      expect(samples.links({ artist, title }, { artist, title: 'zzz' }), title).toEqual([]);
    }
  });

  it('never deals the same artist twice in a daily run', () => {
    for (let d = 0; d < STARTERS.length; d++) {
      const deal = dealer(new Date(Date.UTC(2027, 0, 1 + d)).toISOString().slice(0, 10));
      const artists = Array.from({ length: RULES.maxStrikes }, (_, n) => deal(n)[0]);
      expect(new Set(artists).size, artists.join()).toBe(artists.length);
    }
  });

  it('finishes at the last link', () => {
    const { solo, onFinish } = run(null);
    // Each pair shares one new word with the song before it.
    const titles = ['Plan One', 'One Two', 'Two Three', 'Three Four', 'Four Five', 'Five Six', 'Six Seven', 'Seven Eight', 'Eight Nine', 'Nine Ten'];
    titles.forEach((title, i) => solo.play(t(`Artist ${i}`, title)));
    expect(solo.links).toBe(RULES.soloLinks);
    expect(solo.status).toBe('finished');
    expect(onFinish).toHaveBeenCalledOnce();
  });

  it('changes day at midnight Eastern and gives everyone the same starter', () => {
    expect(today(new Date('2026-12-24T04:59:00Z'))).toBe('2026-12-23');
    expect(today(new Date('2026-12-24T05:01:00Z'))).toBe('2026-12-24');
    expect(starterFor('2026-12-23')).toEqual(starterFor('2026-12-23'));
    expect(starterFor('2026-12-23')).not.toEqual(starterFor('2026-12-24'));
  });
});
