# Pass the Aux

A live head-to-head music game. Two players trade songs. Every pick has to connect to the last one. Anyone can watch, react, and vote on sample claims.

## Run it

```bash
npm install
npm run dev        # http://localhost:3000, hot reload
npm test           # rules and room tests
npm run build && npm start   # production
```

Environment variables, all optional:

| Variable | Default | What it does |
|---|---|---|
| `PORT` | `3000` | Port to listen on |
| `DB_PATH` | `data/pass-the-aux.db` | SQLite file for accounts, ratings, match history |
| `MUSIC_PROVIDER` | `itunes` | `itunes` for live search with 30-second clips, `seed` for the offline demo catalog |

If the iTunes Search API can't be reached, search falls back to the demo catalog and the picker says so.

## Rules

| Connection | Points |
|---|---|
| Same artist (features count) | +1 |
| Shared word in the title | +2 |
| Answer inside 10 seconds | +1 |
| Bonus: the pick is by an artist the last song sampled | +3 |
| Bonus: both songs sample the same record | +4 |
| Bonus: one song samples the other | +5 |

- 40 seconds a turn, 10 turns each. The opener is a free pick.
- No connection, or no answer in time, is a strike. The opponent then gets a free pick. Three strikes loses the match.
- No repeating a song in a match. No riding the same artist or the same title word twice in a row.
- Sample bonuses are checked against the sample graph. A player can also call a sample the graph doesn't know. Spectators vote on it. With no spectators, the opponent rules, and silence lets it stand. A rejected claim with no other link is a strike.
- Ratings use Elo (K=32), starting at 1000.

All numbers live in `RULES` in `src/shared/rules.ts`.

## Layout

```
src/shared/rules.ts   link detection, scoring, sample graph, Elo (pure, tested)
src/server/game.ts    Room: the turn state machine, timers, votes
src/server/index.ts   HTTP API, auth, Socket.IO events, lobby
src/server/music.ts   iTunes search and the demo catalog
src/server/db.ts      SQLite: users, sessions, matches
src/client/           React app: lobby, battle screen, ranks
data/samples.ts       starter sample graph and demo catalog
```

The server owns every rule. Clients send a track id and get back room snapshots.

## Known limits

- The sample graph is a hand-seeded starter list of about 40 well-known samples. Grow it from MusicBrainz "samples" relationships or the Genius API.
- Artist names are split on `,` `&` `feat.` to find collaborators. Groups with those characters in the name are protected by a short list in `rules.ts`; an unlisted group could be split wrongly.
- Accounts are username and password in local SQLite. Moving to Supabase or another hosted auth is the next step before a public launch.
- One server process holds all live rooms in memory. A restart ends live battles.
- Audio clips come from Apple's iTunes Search API. Check its terms before any commercial use.
