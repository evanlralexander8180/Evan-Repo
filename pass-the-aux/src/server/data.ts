import { readFileSync } from 'node:fs';
import type { GroupRow, SampleRow } from '../shared/rules';

/** Tab-separated files built from MusicBrainz by scripts/build-data.ts. */
function rows(name: string): string[][] {
  const text = readFileSync(new URL(`../../data/${name}`, import.meta.url), 'utf8');
  return text
    .split('\n')
    .filter((line) => line && !line.startsWith('#'))
    .map((line) => line.split('\t'));
}

/** samples.tsv is MusicBrainz. The other two add documented samples it is missing: from Wikidata, and by hand. */
export const loadSamples = () => [...rows('samples.tsv'), ...rows('samples-wikidata.tsv'), ...rows('samples-extra.tsv')] as SampleRow[];
/** groups-extra.tsv is a short hand-kept list of members the MusicBrainz build leaves out. */
export const loadGroups = () => [...rows('groups.tsv'), ...rows('groups-extra.tsv')] as GroupRow[];
