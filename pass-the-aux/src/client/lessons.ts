import type { Track } from '../shared/types';

/** The tutorial's songs and what each pick is worth. The scores are checked against the real rules in tests/tutorial.test.ts. */
const song = (id: number, title: string, artist: string): Track => ({ id: `it:${id}`, title, artist });

export interface Lesson {
  on: Track;
  ask: string;
  /** the first one is the pick to learn from */
  picks: { track: Track; points: number }[];
  /** shown after a pick that isn't the best one */
  nudge: string;
}

export const LESSONS: Lesson[] = [
  {
    on: song(201274644, 'Crazy in Love', 'Beyoncé'),
    ask: 'This song is on. Which one connects?',
    picks: [
      { track: song(626205216, 'Love On Top', 'Beyoncé'), points: 3 },
      { track: song(1440841730, 'Hotline Bling', 'Drake'), points: 0 },
    ],
    nudge: 'No shared word, no shared artist. That’s a strike. Try the other one.',
  },
  {
    on: song(217613305, 'Juicy', 'The Notorious B.I.G.'),
    ask: 'Both of these connect. One pays a lot more.',
    picks: [
      { track: song(192485479, 'Juicy Fruit', 'Mtume'), points: 10 },
      { track: song(204669732, 'Big Poppa', 'The Notorious B.I.G.'), points: 1 },
    ],
    nudge: 'Same artist, +1. Safe, but there’s more on the table. Try the other one.',
  },
];
