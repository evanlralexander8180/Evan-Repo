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
  /** songs matched, but the query never named an artist, so none are shown */
  needArtist: boolean;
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

export interface VoteView {
  by: number;
  track: Track;
  claim: SampleKind;
  deadline: number;
  mode: 'spectators' | 'opponent';
  yes: number;
  no: number;
}

export type RoomStatus = 'waiting' | 'playing' | 'voting' | 'finished';

export interface RoomView {
  code: string;
  status: RoomStatus;
  players: PlayerView[];
  turn: number;
  freePlay: boolean;
  deadline: number | null;
  current: Track | null;
  feed: FeedEntry[];
  vote: VoteView | null;
  spectators: number;
  /** player index, -1 for a draw, null while the match is live */
  winner: number | null;
  ratingDelta: [number, number] | null;
  now: number;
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
