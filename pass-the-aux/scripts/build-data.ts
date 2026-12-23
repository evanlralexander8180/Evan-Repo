/**
 * Builds data/samples.tsv and data/groups.tsv from a MusicBrainz export (core data is CC0).
 *
 *   npx tsx scripts/build-data.ts <folder holding the extracted mbdump tables>
 *
 * Get mbdump.tar.bz2 from https://data.metabrainz.org/pub/musicbrainz/data/fullexport/ and extract
 * these tables: artist artist_credit_name link link_type l_artist_artist l_recording_recording recording artist_credit
 */
import { createReadStream, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { norm, normArtist, sampleTitle } from '../src/shared/rules';

const dir = resolve(process.argv[2] ?? '');
/** Skip groups and members with fewer credits than this: nobody will play them, and they collide with real names. */
const MIN_GROUP_CREDITS = 60;
const MIN_MEMBER_CREDITS = 15;

async function each(table: string, fn: (cols: string[]) => void): Promise<void> {
  const lines = createInterface({ input: createReadStream(join(dir, table), { highWaterMark: 1 << 20 }), crlfDelay: Infinity });
  for await (const line of lines) fn(line.split('\t'));
}
const clean = (s: string) => s.replace(/\\[tnr]/g, ' ').replace(/\\\\/g, '\\').replace(/\s+/g, ' ').trim();

// Which link rows are "samples material" and "member of band"?
const types = new Map<string, string>();
await each('link_type', (c) => {
  const [id, , , , e0, e1, name] = c;
  if (e0 === 'recording' && e1 === 'recording' && name === 'samples material') types.set(id, 'sample');
  if (e0 === 'artist' && e1 === 'artist' && name === 'member of band') types.set(id, 'member');
});
if (new Set(types.values()).size !== 2) throw new Error('link types not found');
const links = new Map<string, string>();
await each('link', (c) => {
  const t = types.get(c[1]);
  if (t) links.set(c[0], t);
});

/* ---------- groups ---------- */

const pairs: [member: string, group: string][] = [];
await each('l_artist_artist', (c) => links.get(c[1]) === 'member' && pairs.push([c[2], c[3]]));

const credits = new Map<string, number>(); // credit id -> how many things use it
const creditName = new Map<string, string>();
await each('artist_credit', (c) => {
  credits.set(c[0], Number(c[3]));
  creditName.set(c[0], c[1]);
});
// How often each artist is credited, under which names, and who owns a name when several artists share it.
const wanted = new Set(pairs.flat());
const total = new Map<string, number>();
const names = new Map<string, Map<string, number>>();
const owner = new Map<string, { id: string; n: number }>();
const byName = new Map<string, number>();
await each('artist_credit_name', (c) => {
  const [credit, , artist, name] = c;
  const n = credits.get(credit) ?? 0;
  total.set(artist, (total.get(artist) ?? 0) + n);
  const key = normArtist(clean(name));
  const combo = `${artist}|${key}`;
  const sum = (byName.get(combo) ?? 0) + n;
  byName.set(combo, sum);
  const top = owner.get(key);
  if (!top || top.id === artist || sum > top.n) owner.set(key, { id: artist, n: sum });
  if (!wanted.has(artist)) return;
  const mine = names.get(artist) ?? names.set(artist, new Map()).get(artist)!;
  mine.set(clean(name), (mine.get(clean(name)) ?? 0) + n);
});
byName.clear();

const skipTypes = new Set(['5', '6']); // orchestra, choir
const skip = new Set<string>();
await each('artist', (c) => {
  if (skipTypes.has(c[10])) skip.add(c[0]);
});

/** Names an artist is really credited under, leaving out any that belong to a bigger act. */
function namesOf(id: string, min: number): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const [name, n] of [...(names.get(id) ?? [])].sort((a, b) => b[1] - a[1])) {
    const key = normArtist(name);
    if (!key || seen.has(key) || n < min || owner.get(key)?.id !== id) continue;
    seen.add(key);
    out.push(name);
  }
  return out;
}

const groups = new Map<string, Set<string>>();
for (const [member, group] of pairs) {
  if (skip.has(group) || (total.get(group) ?? 0) < MIN_GROUP_CREDITS) continue;
  const set = groups.get(group) ?? groups.set(group, new Set()).get(group)!;
  for (const n of namesOf(member, MIN_MEMBER_CREDITS)) set.add(n);
}
const groupRows: string[] = [];
for (const [id, members] of groups) {
  if (!members.size) continue;
  for (const name of namesOf(id, MIN_MEMBER_CREDITS)) groupRows.push([name, ...[...members].sort()].join('\t'));
}
groupRows.sort();

/* ---------- samples ---------- */

// entity0 samples entity1
const sampled: [string, string][] = [];
await each('l_recording_recording', (c) => links.get(c[1]) === 'sample' && sampled.push([c[2], c[3]]));
const need = new Set(sampled.flat());
const recording = new Map<string, { title: string; artist: string }>();
await each('recording', (c) => {
  if (need.has(c[0])) recording.set(c[0], { title: clean(c[2]), artist: clean(creditName.get(c[3]) ?? '') });
});
const rows = new Map<string, string>();
for (const [a, b] of sampled) {
  const x = recording.get(a);
  const y = recording.get(b);
  if (!x || !y || /^\[/.test(x.artist) || /^\[/.test(y.artist) || /^\[/.test(y.title)) continue;
  const id = (r: typeof x) => `${norm(r.artist)}|${sampleTitle(r.title)}`;
  if (id(x) === id(y) || id(x).endsWith('|') || id(y).endsWith('|')) continue; // a remix sampling its own song
  const key = `${id(x)}>${id(y)}`;
  if (!rows.has(key)) rows.set(key, [x.artist, x.title, y.artist, y.title].join('\t'));
}

const out = (file: string, note: string, list: string[]) =>
  writeFileSync(new URL(`../data/${file}`, import.meta.url), `# ${note}. From MusicBrainz (CC0). Built by scripts/build-data.ts\n${list.join('\n')}\n`);
out('samples.tsv', 'sampling artist, sampling title, source artist, source title', [...rows.values()].sort());
out('groups.tsv', 'group, member, member, ...', groupRows);
console.log(`${rows.size} documented samples (${sampled.length} raw), ${groupRows.length} group rows`);
