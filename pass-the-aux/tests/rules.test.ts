import { describe, expect, it, vi } from 'vitest';
import { GROUPS } from '../data/groups';
import { SAMPLES } from '../data/samples';
import { GroupGraph, RULES, SampleGraph, elo, evaluate, expandNicknames, namesArtist, score, songKey, titleWords, trackArtists } from '../src/shared/rules';
import { Room } from '../src/server/game';
import type { Track } from '../src/shared/types';

const graph = new SampleGraph(SAMPLES);
const graphs = { samples: graph, groups: new GroupGraph(GROUPS) };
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
  it('blocks riding the same link twice in a row', () => {
    const ev = evaluate(t('Drake', "God's Plan"), t('Drake', 'Passionfruit'), [{ kind: 'artist', value: 'drake' }], graphs);
    expect(score(ev, 30)).toBeNull();
    expect(ev.blocked).toContain('drake');
  });
  it('finds sample bonuses in either direction', () => {
    const stronger = t('Kanye West', 'Stronger');
    const hbfs = t('Daft Punk', 'Harder, Better, Faster, Stronger');
    expect(graph.link(stronger, hbfs)).toBe('direct');
    expect(graph.link(hbfs, stronger)).toBe('direct');
    expect(graph.link(t('Mariah Carey', 'Fantasy'), t('Latto', 'Big Energy'))).toBe('shared');
    expect(graph.link(stronger, t('Daft Punk', 'One More Time'))).toBe('artist');
    expect(graph.link(stronger, t('Drake', 'Passionfruit'))).toBeNull();
    // direct sample + shared word "stronger" = 5 + 2
    expect(score(evaluate(stronger, hbfs, [], graphs), 30)!.points).toBe(7);
    // a sample alone is a valid connection
    expect(score(evaluate(t('Coolio', "Gangsta's Paradise"), t('Stevie Wonder', 'Superstition'), [], graphs), 30)!.points).toBe(3);
  });
  it('awards a voted-in claim', () => {
    const ev = evaluate(t('Drake', 'Passionfruit'), t('Queen', "Don't Stop Me Now"), [], graphs);
    expect(score(ev, 30, 'direct')!.points).toBe(5);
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

describe('no riding the same link', () => {
  it('blocks every link the last turn scored, not only the title word', () => {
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
    expect(room.play(2, t('Drake', 'Passionfruit'), null)).toMatch(/not your turn/i);
    room.play(1, t('Drake', "God's Plan"), null);
    expect(room.players[0].score).toBe(0); // opener is a free pick
    room.play(2, t('Future', 'Life Is Good (feat. Drake)'), null);
    expect(room.players[1].score).toBe(2); // artist + quick draw
    expect(room.play(1, t('Drake', "God's Plan"), null)).toMatch(/already played/i);
    room.play(1, t('Queen', "Don't Stop Me Now"), null);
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

  it('sends an unverified sample claim to the opponent and honors the ruling', () => {
    vi.useFakeTimers();
    const { room } = setup();
    room.start(1);
    room.play(1, t('Drake', 'Passionfruit'), null);
    room.play(2, t('Queen', "Don't Stop Me Now"), 'direct');
    expect(room.status).toBe('voting');
    expect(room.castVote('u2', 2, true)).toMatch(/opponent/i);
    room.castVote('u1', 1, false);
    expect(room.status).toBe('playing');
    expect(room.players[1].strikes).toBe(1);
    room.dispose();
    vi.useRealTimers();
  });

  it('forfeits when a player walks out mid-match', () => {
    const { room } = setup();
    room.start(1);
    room.leave(1);
    expect(room.status).toBe('finished');
    expect(room.winner).toBe(1);
  });
});
