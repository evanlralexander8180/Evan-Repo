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

/** What a sample link is made of, for the scoring moment. */
export interface SampleInfo {
  kind: SampleKind;
  /** direct only: which song does the sampling. An artist link leaves this out, since saying it would point at the biggest bonus. */
  by?: 'prev' | 'next';
  /** the record both songs sample. Left out while playing that record could still score. */
  record?: { title: string; artist: string };
}

export interface Breakdown {
  label: string;
  pts: number;
  link?: Link;
  /** points for time left on the clock, as opposed to points for the connection */
  time?: true;
  sample?: SampleInfo;
}

export interface FeedEntry {
  n: number;
  kind: 'play' | 'miss';
  /** which side played it */
  by: number;
  /** which teammate, in a team battle */
  who?: string;
  track?: Track;
  points: number;
  breakdown: Breakdown[];
  free?: boolean;
  reason?: string;
  /** solo only, on a strike: a record the song just missed samples, "Title by Artist" */
  missed?: string;
  /** songs this one samples, "Title by Artist". Only sent once the game is over, since it gives away answers. */
  samples?: string[];
}

export interface PlayerView {
  id: number;
  name: string;
  rating: number;
  connected: boolean;
  /** sat down after the match ended, so they're in for the next one */
  next?: true;
}

/** One half of a battle: a single player, or a team. */
export interface SideView {
  /** the player's name, or the team's. Empty while nobody has taken a one-on-one seat. */
  name: string;
  score: number;
  strikes: number;
  turnsLeft: number;
  players: PlayerView[];
}

/** A connection a pick scored with. "beyonce / destinys child" is a group link. */
export interface Link {
  kind: 'artist' | 'group' | 'title' | 'sample';
  value: string;
  /** the word as the title writes it, when that isn't the form it's matched in */
  say?: string;
  /** two songs scored for sharing this sample. That's used up, but the original can still score. */
  cousins?: true;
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
  teams: boolean;
  sides: [SideView, SideView];
  /** the side whose move it is */
  turn: number;
  /** id of the player whose move it is */
  up: number | null;
  /** id of the player who can start a team battle */
  host: number | null;
  freePlay: boolean;
  deadline: number | null;
  current: Track | null;
  feed: FeedEntry[];
  blocked: BlockedLink[];
  spectators: number;
  /** side index, -1 for a draw, null while the match is live */
  winner: number | null;
  /** the match ended because the other side walked out */
  forfeit: boolean;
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
  teams: boolean;
  sides: { name: string; score: number; players: { name: string; rating: number }[] }[];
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
  /** only the sender's team can see it */
  team?: boolean;
  at: number;
}
