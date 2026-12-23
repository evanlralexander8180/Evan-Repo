export interface Track {
  id: string;
  title: string;
  artist: string;
  album?: string;
  artwork?: string;
  preview?: string;
}

export interface SearchResult {
  tracks: Track[];
  source: 'itunes' | 'demo';
}

/** direct: one song samples the other. shared: both sample the same record. artist: one song is by an artist the other sampled. */
export type SampleKind = 'direct' | 'shared' | 'artist';

export interface Breakdown {
  label: string;
  pts: number;
}

export interface FeedEntry {
  n: number;
  kind: 'play' | 'miss';
  by: number;
  track?: Track;
  points: number;
  breakdown: Breakdown[];
  free?: boolean;
  reason?: string;
  /** songs this one samples, "Title by Artist". Only sent once the game is over, since it gives away answers. */
  samples?: string[];
}

export interface PlayerView {
  id: number;
  name: string;
  rating: number;
  score: number;
  strikes: number;
  turnsLeft: number;
  connected: boolean;
}

/** A connection a pick scored with. "beyonce / destinys child" is a group link. */
export interface Link {
  kind: 'artist' | 'group' | 'title' | 'sample';
  value: string;
}

/** A link that can't score right now. */
export interface BlockedLink extends Link {
  /** turns until it opens up again, or null if it's gone for the match */
  turnsLeft: number | null;
}

export type RoomStatus = 'waiting' | 'playing' | 'finished';

export interface RoomView {
  code: string;
  status: RoomStatus;
  players: PlayerView[];
  turn: number;
  freePlay: boolean;
  deadline: number | null;
  current: Track | null;
  feed: FeedEntry[];
  blocked: BlockedLink[];
  spectators: number;
  /** player index, -1 for a draw, null while the match is live */
  winner: number | null;
  ratingDelta: [number, number] | null;
  now: number;
}

export interface SoloView {
  day: string | null;
  status: 'playing' | 'finished';
  current: Track;
  feed: FeedEntry[];
  blocked: BlockedLink[];
  score: number;
  strikes: number;
  links: number;
  deadline: number | null;
  now: number;
}

export interface DailyResult {
  username: string;
  score: number;
  links: number;
  strikes: number;
}

export interface DailyBoard {
  day: string;
  players: DailyResult[];
  /** the logged-in player's finished run, with its chain */
  mine: (DailyResult & { feed: FeedEntry[] }) | null;
}

export interface LobbyRoom {
  code: string;
  status: RoomStatus;
  players: { name: string; rating: number; score: number }[];
  spectators: number;
}

export interface User {
  id: number;
  username: string;
  rating: number;
  wins: number;
  losses: number;
  draws: number;
}

export interface ChatMessage {
  name: string;
  text: string;
  role: 'player' | 'spectator';
  at: number;
}
