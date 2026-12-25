import type { FeedEntry, Track } from '../shared/types';

/** The practice picks, written the way the server would score them. */
export function practiceFeed(step: number, on: Track, pick: Track): FeedEntry[] {
  const breakdown: FeedEntry['breakdown'] = step === 0
    ? [
        { label: 'Title word "love"', pts: 2, link: { kind: 'title', value: 'love' } },
        { label: 'Same artist: beyonce', pts: 1, link: { kind: 'artist', value: 'beyonce' } },
      ]
    : [
        { label: 'Title word "juicy"', pts: 2, link: { kind: 'title', value: 'juicy' } },
        { label: 'Direct sample: juicy fruit by mtume', pts: 5, link: { kind: 'sample', value: 'juicy fruit by mtume' }, sample: { kind: 'direct', by: 'prev' } },
      ];
  return [
    { n: 1, kind: 'play', by: 0, track: on, points: 0, breakdown: [], free: true },
    { n: 2, kind: 'play', by: 0, track: pick, points: breakdown.reduce((n, b) => n + b.pts, 0), breakdown },
  ];
}
