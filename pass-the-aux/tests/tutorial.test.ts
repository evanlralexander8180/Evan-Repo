import { describe as group, expect, it } from 'vitest';
import { practiceFeed } from '../src/client/practice';
import { LESSONS } from '../src/client/lessons';
import { before, describe, leadIn, momentOf } from '../src/client/words';
import { creditName, evaluate, GroupGraph, SampleGraph, score } from '../src/shared/rules';
import type { FeedEntry, Track } from '../src/shared/types';
import { loadGroups, loadSamples } from '../src/server/data';
import { page, preview } from '../src/server/page';
import type { LobbyRoom } from '../src/shared/types';

const graphs = { samples: new SampleGraph(loadSamples()), groups: new GroupGraph(loadGroups()) };
const t = (artist: string, title: string): Track => ({ id: title, artist, title });
const rate = (a: Track, b: Track) => score(evaluate(a, b, [], graphs), 60);
const feedOf = (a: Track, b: Track): FeedEntry[] => {
  const s = rate(a, b)!;
  return [
    { n: 1, kind: 'play', by: 0, track: a, points: 0, breakdown: [], free: true },
    { n: 2, kind: 'play', by: 1, track: b, points: s.points, breakdown: s.breakdown },
  ];
};

group('tutorial', () => {
  it('teaches the same scores the game gives', () => {
    for (const l of LESSONS) for (const p of l.picks) expect([p.track.title, rate(l.on, p.track)?.points ?? 0]).toEqual([p.track.title, p.points]);
  });

  it('writes its practice picks the way the server would', () => {
    LESSONS.forEach((l, i) => {
      expect(practiceFeed(i, l.on, l.picks[0].track)[1].breakdown).toEqual(rate(l.on, l.picks[0].track)!.breakdown);
    });
  });
});

group('scoring moment', () => {
  const words = (a: Track, b: Track) => {
    const f = feedOf(a, b);
    return describe(a, b, f[1]);
  };

  it('names the link in plain words', () => {
    expect(words(t('Beyoncé', 'Crazy in Love (feat. JAY-Z)'), t('Beyoncé', 'Love On Top'))).toEqual({ headline: 'Both say “love”', line: 'And both by Beyoncé' });
    expect(words(t('Beyoncé', 'Halo'), t('Beyoncé', 'Formation'))).toEqual({ headline: 'Same artist', line: 'Beyoncé' });
    expect(words(t('Beyoncé', 'Halo'), t('Destiny’s Child', 'Bills, Bills, Bills'))).toMatchObject({ headline: 'Same family' });
  });

  it('shows both spellings when they differ', () => {
    expect(words(t('Dreezy', 'Playas'), t('Coi Leray', 'Players')).headline).toBe('“playas” meets “players”');
    expect(words(t('A', "Rollin'"), t('B', 'Rolling')).headline).toBe('Both say “rolling”');
  });

  it('gets the direction of a sample right both ways', () => {
    const flip = t('The Notorious B.I.G.', 'Juicy');
    const original = t('Mtume', 'Juicy Fruit');
    const line = '“Juicy” samples “Juicy Fruit”';
    expect(words(flip, original)).toEqual({ headline: 'They’re cousins.', line });
    expect(words(original, flip)).toEqual({ headline: 'They’re cousins.', line });
    expect(leadIn(feedOf(flip, original)).songs.map((s) => s.title)).toEqual(['Juicy Fruit', 'Juicy']);
    expect(leadIn(feedOf(original, flip)).songs.map((s) => s.title)).toEqual(['Juicy Fruit']);
  });

  it('names a shared source, but never points at one that could still score', () => {
    const g = new SampleGraph([['Star', 'Hit', 'Legend', 'The Break'], ['Other', 'Tune', 'Legend', 'The Break']]);
    const shared = score(evaluate(t('Star', 'Hit'), t('Other', 'Tune'), [], { ...graphs, samples: g }), 60)!;
    expect(describe(t('Star', 'Hit'), t('Other', 'Tune'), shared).line).toBe('Both sample “The Break”');
    const hidden = { breakdown: shared.breakdown.map((b) => (b.sample ? { ...b, sample: { kind: 'shared' as const } } : b)) };
    expect(describe(t('Star', 'Hit'), t('Other', 'Tune'), hidden).line).toBe('Same sample. Play the original for +8.');
    // "Hit" is on the table now and samples "The Break". Playing that would be the biggest bonus, so nothing sent may name it.
    const artist = score(evaluate(t('Legend', 'Zebra'), t('Star', 'Hit'), [], { ...graphs, samples: g }), 60)!;
    expect(artist.breakdown[0].pts).toBe(3);
    expect(JSON.stringify(artist)).not.toMatch(/the break|"by"/i);
  });

  it('never counts a song as sampling itself', () => {
    const g = new SampleGraph([['Star', 'Hit', 'Star', 'Hit (Remastered)']]);
    expect(g.links(t('Star', 'Hit'), t('Star', 'Zebra'))).toEqual([]);
  });

  it('skips free picks and finds the newest move', () => {
    const feed = feedOf(t('Beyoncé', 'Halo'), t('Beyoncé', 'Formation'));
    expect(momentOf(feed, feed.slice(0, 1))).toBeNull();
    expect(momentOf(feed, feed.slice(1))).toMatchObject({ kind: 'hit', headline: 'Same artist' });
    expect(before(feed, feed[1])!.title).toBe('Halo');
  });

  it('writes artist names the way the credits do', () => {
    expect(creditName(t('Beyoncé & JAY-Z', 'x'), 'beyonce')).toBe('Beyoncé');
    expect(creditName(t('Drake', 'x (feat. Rihanna)'), 'rihanna')).toBe('Rihanna');
    expect(creditName(t('Drake', 'x'), 'adele')).toBeNull();
  });
});

group('invite links', () => {
  const room = (over: Partial<LobbyRoom> = {}): LobbyRoom => ({
    code: 'ABCD', status: 'waiting', teams: false, spectators: 0,
    sides: [{ name: 'ace', score: 0, players: [{ name: 'ace', rating: 1000 }] }, { name: '', score: 0, players: [] }],
    ...over,
  });
  it('says who is waiting, and nothing about rooms that are gone', () => {
    expect(preview(room()).title).toBe('ace wants a battle');
    expect(preview(room({ teams: true })).title).toBe('ace wants you on a team');
    expect(preview().title).toBe('Play Cousins');
  });
  it('escapes names in the page', () => {
    const bad = room();
    bad.sides[0].players[0].name = '"><script>$&';
    const html = page('<head><!-- link preview --></head>', 'https://x.test', bad);
    expect(html).not.toContain('<script>');
    expect(html).toContain('content="https://x.test/og.png"');
  });
});
