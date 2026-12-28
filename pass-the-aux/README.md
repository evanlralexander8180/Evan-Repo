# Play Cousins

A live head-to-head music game. Two players, or two teams, trade songs. Every pick has to connect to the last one. Anyone can watch, chat, and react. No opponent around? Run the daily chain.

The folder, the Render service and the default database file still say `pass-the-aux`, the game's first name. Leave them: Render looks for them there.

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
| `DATABASE_URL` | not set | Postgres connection string. Set this on any real host so accounts survive restarts |
| `DB_PATH` | `data/pass-the-aux.db` | SQLite file used when `DATABASE_URL` is not set |
| `MUSIC_PROVIDER` | `itunes` | `itunes` for live search with 30-second clips, `seed` for the offline demo catalog |

Search runs in each player's browser, because Apple limits calls per IP address (roughly 20 a minute). If that fails the server tries, and after that the demo catalog, which the picker labels.

`GET /api/health` shows which account store is live: `postgres` (kept) or `sqlite` (lost on hosts without a disk).

To run the account tests against Postgres too: `TEST_DATABASE_URL=postgres://... npm test`, pointed at an empty throwaway database.

## Rules

| Connection | Points |
|---|---|
| Same artist (features count), or one is a current or former member of the other | +1 |
| Shared word in the title | +2 |
| Every full 10 seconds left on the clock when a song goes down, free picks included | +1 |
| Answer inside 10 seconds | +1 |
| Bonus: the pick is by an artist the last song sampled | +3 |
| Bonus: both songs sample the same record | +7 |
| Bonus: one song samples the other, the original | +8 |

- 60 seconds a turn, 10 turns each. The opener is a free pick.
- No connection, or no answer in time, is a strike. The opponent then gets a free pick. Five strikes loses the match.
- Search by song or artist. Apple handles close misspellings.
- No repeating a song in a match.
- The same artist or title word can score twice in a row, by either player. After that it is off limits to both for the next 3 turns, counting every turn (misses too), then it comes back.
- Samples and group links work once per match, with one exception: after two songs score for sharing a sample, the original can still score once. Until then the game doesn't name it, or the next player would get it for free.
- Spelling is loose for title words: "Playas" matches "Players", "Rollin'" matches "Rolling", "Luv" matches "Love". The rules are in `src/shared/spelling.ts`.
- Words in parentheses count. Labels that say which recording it is don't (Remix, Radio Edit, Live, Part 2, Interlude), in parentheses or on the end of a title, or every remix would connect to every other. The same words count when they're part of the song's name: "(On the Radio)", "(Dance With Me)", "Live Forever", "Part of Me". Featured artists in parentheses count as artists, not words.
- Time points use the moment the pick reaches the server, so a slow song lookup doesn't cost anything. Songs the game deals in solo earn nothing.
- Sample bonuses only come from documented samples in `data/samples.tsv` and `data/samples-extra.tsv`. If it isn't listed, it doesn't score. Rows where a song is listed as sampling another version of itself are ignored. A sample on a remix does not count for the original. A record matches under a longer or shorter credit ("Barry White" and "Barry White and His Orchestra") when the title is the same.
- Ratings use Elo (K=32), starting at 1000.

### Team battles

- Two teams, up to 4 a side. Uneven teams are fine. Everyone picks a side in the room, and the host starts it.
- Anyone watching can jump onto a team at any time, even mid-battle. After the last song, they're in for the next one.
- The host of a one-on-one room can switch it to teams before or after a battle, so a third person isn't stuck watching.
- Teammates take turns answering. The team shares its score, 10 turns, and 5 strikes.
- Team chat is private to the team. If whoever is up drops out, a teammate takes over on the same clock.
- A team forfeits only when all of its players have left.
- Team battles don't change ratings and aren't saved.

### Solo

- **Daily chain:** everyone gets the same starting song. 10 links, 60 seconds each, 5 strikes. A miss is a strike and the game deals a new song, in the same order for everyone. Every song the game deals samples another record, so there is always a bonus to find. One run per account per day, new song at midnight Eastern.
- **Practice:** same rules, random starting song, nothing recorded.

- After a strike, the game says what the song you missed samples, with a tap to hear it. That song can't come back, so it gives nothing away. Battles save this for the end.

### First time playing

New players get a short tutorial before their first battle or solo run: two practice picks, then the clock and strikes. It always comes before they take a seat or start a run, so no clock is running. It's remembered per device, and **How to play** on the home page brings it back. Its scores are checked against the real rules in `tests/tutorial.test.ts`.

### Inviting someone

**Invite a friend** opens the phone's share sheet with a `/r/CODE` link that goes straight into the room. The server fills in the preview that texts show. On a computer it copies the link.

### When points land

- The two covers slide together, the link is named, and the points count up. Tap to skip. The clock and the rules don't wait for it.
- On a direct sample, or a shared one whose original is no longer open, a few seconds of the original play first. The clip is Apple's 30-second preview, so it may not include the exact part that was sampled.
- When a game ends, the chain plays back, then **Share recap** can turn it into a video.

### Recaps

After a battle or a solo run, **Share recap** makes a story-sized picture. Songs with a documented sample say what they sample. Daily recaps hide the songs and only say "Contains a sample", so they don't give away answers. **Make a video** records the chain in the browser, in real time. Its sound is the game's own notes, not the songs, since posting the clips would need a music license.

### The glow

- The light moves with the song. Each clip is scanned once for its low end (kick and bass), and the glow follows that at the playback position. It grows on every hit and lights up on the beat. Pause the song and the light settles.
- The brightness is capped at three swells a second, because faster flashing can trigger seizures. Points landing is one swell that replaces the beat for a second. Keep that cap.
- Each song's color comes from its album cover. If two songs in a row would look alike, the second is pushed to a clearly different color. Color never means whose turn it is; the pill at the top says that.
- Clips are 30 seconds and turns are 60, so clips loop. In the last 10 seconds the light speeds up.
- Songs without a clip still get a color, but no pulse. The phone's Reduce Motion setting turns the movement off.

All numbers live in `RULES` in `src/shared/rules.ts`.

## Layout

```
src/shared/spelling.ts  when two title words count as the same word, and what counts in parentheses
src/shared/rules.ts   link detection, scoring, sample graph, Elo (pure, tested)
src/server/chain.ts   which links are off limits, song repeats, shared by battles and solo
src/server/game.ts    Room: a live battle, turns and timers
src/server/solo.ts    a solo run
src/server/daily.ts   the daily starting song
src/server/index.ts   HTTP API, auth, Socket.IO events, lobby
src/server/music.ts   backup search, song lookup, demo catalog
src/server/db.ts      accounts, sessions, match results
src/server/store.ts   the SQL connection: Postgres or SQLite
src/shared/itunes.ts  iTunes search, used by browser and server
src/client/           React app: lobby, battle, solo, ranks, recap picture
src/client/Stage.tsx  the glow, the turn clock, the songs on the curve
src/client/player.ts  plays the clip and reports how hard it's hitting
src/client/beat.ts    finds the beat in a clip (pure, tested)
src/client/words.ts   says how two songs connect, in plain words (pure, tested)
src/client/Moment.tsx the scoring moment, sample reveals, countdown ticks
src/client/Tutorial.tsx  how to play
src/client/Replay.tsx the chain played back at the end
src/client/film.ts    records the chain as a video
src/client/sfx.ts     the game's sounds, made in code
src/client/mark.ts    the logo. After changing it, run `npx tsx scripts/brand.ts`
src/server/page.ts    link previews
src/client/color.ts   cover colors and palettes (pure, tested)
data/samples.tsv      23,000 documented samples (generated, don't edit)
data/groups.tsv       who has been in which group (generated, don't edit)
data/groups-extra.tsv members the build leaves out (edit this one)
data/samples-wikidata.tsv  song samples from Wikidata that MusicBrainz is missing
data/samples-extra.tsv  documented samples MusicBrainz is missing, kept by hand with where each is documented
data/starters.ts      every song a solo run deals, each with a documented sample
data/demo.ts          offline demo catalog
```

The server owns every rule. Clients send a track id and get back room snapshots.

## Refreshing the music data

Samples and group members come from [MusicBrainz](https://musicbrainz.org), whose core data is public domain (CC0). To rebuild with their latest export (about 8 GB), follow the steps at the top of `scripts/build-data.ts`. A missing sample can be added on MusicBrainz by anyone, and it shows up on the next rebuild.

`data/samples-wikidata.tsv` adds the song samples [Wikidata](https://www.wikidata.org/wiki/Property:P5707) (also CC0) has and MusicBrainz doesn't. `data/samples-extra.tsv` is kept by hand, with where each one is documented.

Don't import WhoSampled data. It is the biggest list, but the copies of it on GitHub have no license, and the [130k research set](https://github.com/MTG/whosampled-130k-dataset) is for non-commercial scientific research only.

## Known limits

- MusicBrainz is documented by volunteers and is not complete. Some famous samples are missing, and those score no bonus.
- Artist names are split on `,` `&` `feat.` to find collaborators. Groups with those characters in the name are protected by a short list in `rules.ts`; an unlisted group could be split wrongly.
- Two members of the same group don't link to each other.
- Accounts are username and password with no email, so there is no password reset yet.
- One server process holds all live rooms in memory. A restart ends live battles.
- Audio clips come from Apple's iTunes Search API. Check its terms before any commercial use.
