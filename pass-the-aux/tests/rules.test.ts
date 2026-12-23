import { describe, expect, it, vi } from 'vitest';
import { GroupGraph, RULES, SampleGraph, elo, evaluate, expandNicknames, namesArtist, score, songKey, titleWords, trackArtists } from '../src/shared/rules';
import { loadGroups, loadSamples } from '../src/server/data';
import { Room } from '../src/server/game';
import { Solo } from '../src/server/solo';
import { starterFor, today } from '../src/server/daily';
import type { SampleRow } from '../src/shared/rules';
import type { Track } from '../src/shared/types';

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
  it('treats different releases as one song', () => {
    expect(songKey(t('Michael Jackson', 'Billie Jean - 2012 Remaster'))).toBe(songKey(t('Michael Jackson', 'Billie Jean')));
  });
});

describe('links and scoring', () => {
  it('scores artist and title links', () => {
    const artist = evaluate(t('Drake', "God's Plan"), t('Future', 'Life Is Good (feat. Drake)'), [], graphs);
    expect(score(artist, 30)!.points).toBe(1);
    const title = evaluate(t('SZA', 'Good Days'), t('Ice Cube', 'It Was a Good Day'), [], graphs);
    expect(score(title, 30)!.points).toBe(2);
    const both = evaluate(t('Beyoncé', 'Love On Top'), t('Beyoncé', 'Drunk in Love (feat. JAY-Z)'), [], graphs);
    expect(score(both, 30)!.points).toBe(3);
  });
  it('adds the quick draw bonus', () => {
    const ev = evaluate(t('Drake', "God's Plan"), t('Drake', 'Passionfruit'), [], graphs);
    expect(score(ev, 5)!.points).toBe(2);
  });
  it('returns null with no connection', () => {
    expect(score(evaluate(t('Drake', 'Passionfruit'), t('Queen', "Don't Stop Me Now"), [], graphs), 30)).toBeNull();
  });
  it('blocks a burned link', () => {
    const ev = evaluate(t('Drake', "God's Plan"), t('Drake', 'Passionfruit'), [{ kind: 'artist', value: 'drake' }], graphs);
    expect(score(ev, 30)).toBeNull();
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
    // direct sample + shared word "stronger" = 5 + 2
    expect(score(evaluate(stronger, hbfs, [], graphs), 30)!.points).toBe(7);
    // a sample alone is a valid connection
    expect(score(evaluate(t('Coolio', "Gangsta's Paradise"), t('Stevie Wonder', 'Superstition'), [], graphs), 30)!.points).toBe(3);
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
    const first = score(evaluate(t('Mariah Carey', 'Fantasy'), t('Latto', 'Big Energy'), [], graphs), 30)!;
    expect(first.links).toEqual([{ kind: 'sample', value: 'genius of love by tom tom club' }]);
    expect(score(evaluate(t('Latto', 'Big Energy'), t('Mariah Carey', 'Fantasy'), first.links, graphs), 30)).toBeNull();
    const artist = [{ kind: 'sample' as const, value: 'stevie wonder' }];
    expect(score(evaluate(t('Coolio', "Gangsta's Paradise"), t('Stevie Wonder', 'Superstition'), artist, graphs), 30)).toBeNull();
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
    expect(score(evaluate(beyonce, dc, [], graphs), 30)!.points).toBe(1);
    expect(score(evaluate(dc, beyonce, [], graphs), 30)!.points).toBe(1);
    expect(score(evaluate(t('Fugees', 'Ready or Not'), t('Lauryn Hill', 'Ex-Factor'), [], graphs), 30)!.points).toBe(1);
    expect(score(evaluate(t('Ice Cube', 'Check Yo Self'), t('N.W.A.', 'Express Yourself'), [], graphs), 30)!.points).toBe(1);
  });
  it('does not count two members of the same group', () => {
    expect(score(evaluate(beyonce, t('Kelly Rowland', 'Motivation'), [], graphs), 30)).toBeNull();
  });
  it('blocks bouncing between a member and the group', () => {
    const first = score(evaluate(beyonce, dc, [], graphs), 30)!;
    const back = evaluate(dc, t('Beyoncé', 'Formation'), first.links, graphs);
    expect(score(back, 30)).toBeNull();
    expect(back.blocked).toContain('group');
  });
});

describe('burning', () => {
  it('burns every link a pick scored, not only the title word', () => {
    const last = score(evaluate(t('Beyoncé', 'Love On Top'), t('Beyoncé', 'Drunk in Love'), [], graphs), 30)!.links;
    expect(score(evaluate(t('Beyoncé', 'Drunk in Love'), t('Beyoncé', 'Halo'), last, graphs), 30)).toBeNull();
  });
});

describe('search gate', () => {
  it('needs an artist, not only a title word', () => {
    expect(namesArtist('love', t('Beyoncé', 'Love On Top'))).toBe(false);
    expect(namesArtist('crazy in love', t('Beyoncé', 'Crazy in Love (feat. JAY-Z)'))).toBe(false);
    expect(namesArtist('beyonce', t('Beyoncé', 'Love On Top'))).toBe(true);
    expect(namesArtist('kanye stronger', t('Kanye West', 'Stronger'))).toBe(true);
    expect(namesArtist('halo beyo', t('Beyoncé', 'Halo'))).toBe(true);
    expect(namesArtist('jay z umbrella', t('Rihanna', 'Umbrella (feat. JAY-Z)'))).toBe(true);
  });
  it('is not fooled by an act named after the word', () => {
    expect(namesArtist('love', t('Love', 'Love Is All'))).toBe(false);
    expect(namesArtist('black sabbath', t('Black Sabbath', 'Black Sabbath'))).toBe(true);
  });
  it('understands nicknames', () => {
    expect(namesArtist(expandNicknames('biggie juicy'), t('The Notorious B.I.G.', 'Juicy'))).toBe(true);
    expect(namesArtist(expandNicknames('Tupac changes'), t('2Pac', 'Changes'))).toBe(true);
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

  it('runs a turn cycle with free aux, scoring, and repeats refused', () => {
    vi.useFakeTimers();
    const { room } = setup();
    expect(room.start(1)).toBeNull();
    expect(room.play(2, t('Drake', 'Passionfruit'))).toMatch(/not your turn/i);
    room.play(1, t('Drake', "God's Plan"));
    expect(room.players[0].score).toBe(0); // opener is a free pick
    room.play(2, t('Future', 'Life Is Good (feat. Drake)'));
    expect(room.players[1].score).toBe(2); // artist + quick draw
    expect(room.play(1, t('Drake', "God's Plan"))).toMatch(/already played/i);
    room.play(1, t('Queen', "Don't Stop Me Now"));
    expect(room.players[0].strikes).toBe(1);
    expect(room.freePlay).toBe(true);
    room.dispose();
    vi.useRealTimers();
  });

  it('strikes on timeout and ends the match at three strikes', () => {
    vi.useFakeTimers();
    const { room, onFinish } = setup();
    room.start(1);
    // player 0 times out three times; player 1 times out twice in between
    for (let i = 0; i < 5; i++) vi.advanceTimersByTime(RULES.turnSeconds * 1000 + 5);
    expect(room.status).toBe('finished');
    expect(room.winner).toBe(1);
    expect(onFinish).toHaveBeenCalledOnce();
    vi.useRealTimers();
  });

  it('keeps a link burned for both players for the whole match, even after a free pick', () => {
    vi.useFakeTimers();
    const { room } = setup();
    room.start(1);
    room.play(1, t('Drake', "God's Plan"));
    room.play(2, t('Drake', 'Passionfruit')); // burns drake
    room.play(1, t('Queen', "Don't Stop Me Now")); // strike
    room.play(2, t('Drake', 'Controlla')); // free pick
    room.play(1, t('Drake', 'Nonstop')); // drake is dead
    expect(room.players[0].strikes).toBe(2);
    expect(room.feed.at(-1)!.reason).toBe('Already burned: artist "drake"');
    expect(room.view().burned).toEqual([{ kind: 'artist', value: 'drake' }]);
    room.dispose();
    vi.useRealTimers();
  });

  it('clears burned links on a rematch', () => {
    const { room } = setup();
    room.start(1);
    room.play(1, t('Drake', "God's Plan"));
    room.play(2, t('Drake', 'Passionfruit'));
    room.leave(2);
    room.join(users[1]);
    room.start(1);
    expect(room.view().burned).toEqual([]);
    room.dispose();
  });

  it('forfeits when a player walks out mid-match', () => {
    const { room } = setup();
    room.start(1);
    room.leave(1);
    expect(room.status).toBe('finished');
    expect(room.winner).toBe(1);
  });
});

describe('shipped data', () => {
  const real = { samples: new SampleGraph(loadSamples()), groups: new GroupGraph(loadGroups()) };
  it('has the documented samples', () => {
    expect(real.samples.links(t('The Notorious B.I.G.', 'Juicy'), t('Mtume', 'Juicy Fruit'))[0].kind).toBe('direct');
    expect(real.samples.links(t('Kanye West', 'Stronger'), t('Daft Punk', 'Harder, Better, Faster, Stronger'))[0].kind).toBe('direct');
  });
  it('has group members, without mixing up acts that share a name', () => {
    expect(real.groups.linked('beyonce', 'destinys child')).toBe(true);
    expect(real.groups.linked('method man', 'wu tang clan')).toBe(true);
    expect(real.groups.linked('jojo', 'jodeci')).toBe(false); // JoJo the solo singer
  });
});

describe('solo', () => {
  function run(day: string | null = '2026-12-23') {
    const onFinish = vi.fn();
    const solo = new Solo(1, day, t('Drake', "God's Plan"), graphs, { onChange: () => {}, onFinish });
    return { solo, onFinish };
  }

  it('stays on the same song after a miss and ends on three strikes', () => {
    vi.useFakeTimers();
    const { solo, onFinish } = run();
    solo.play(t('Queen', "Don't Stop Me Now"));
    expect(solo.view().current.title).toBe("God's Plan");
    solo.play(t('Drake', 'Passionfruit'));
    expect(solo.view()).toMatchObject({ score: 2, links: 1, strikes: 1 });
    expect(solo.play(t('Drake', "God's Plan"))).toMatch(/already in your chain/i);
    vi.advanceTimersByTime(RULES.turnSeconds * 2000 + 5);
    expect(solo.status).toBe('finished');
    expect(onFinish).toHaveBeenCalledOnce();
    expect(solo.play(t('Drake', 'Nonstop'))).toMatch(/over/i);
    vi.useRealTimers();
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
