/**
 * When two title words are the same word. "Playas", "Playaz" and "Players" all come out as "player".
 * The lists come from the spellings that turn up in the titles in data/samples.tsv.
 */

/** Other ways to write a word. The little words here ("tha", "da") end up ignored, the same as "the". */
const SAME: Record<string, string> = {
  luv: 'love', luvs: 'love', luvin: 'loving', luva: 'lover', luvas: 'lover', thang: 'thing', thangs: 'thing',
  nuthin: 'nothing', nuttin: 'nothing', nothin: 'nothing', sumthin: 'something', somethin: 'something',
  goin: 'going', doin: 'doing', bein: 'being', dyin: 'dying', lyin: 'lying', tryna: 'trying',
  tha: 'the', da: 'the', dat: 'that', dis: 'this', wit: 'with', wid: 'with', ov: 'of',
  cuz: 'because', coz: 'because', cause: 'because', til: 'until', till: 'until', bout: 'about', thru: 'through',
  nite: 'night', nites: 'night', tonite: 'tonight', lite: 'light', lites: 'light', skool: 'school', kool: 'cool',
  dawg: 'dog', dawgs: 'dog', dogg: 'dog', doggs: 'dog', doggz: 'dog', gurl: 'girl', gurls: 'girl', boi: 'boy', bois: 'boy', bwoy: 'boy',
  shawty: 'shorty', shawtys: 'shorty', lil: 'little', mo: 'more', gon: 'gonna', ol: 'old', ok: 'okay', xmas: 'christmas',
  hoe: 'ho', hoes: 'ho', hos: 'ho', babyz: 'baby', ladyz: 'lady', citiez: 'city',
  '1': 'one', '2': 'two', '3': 'three', '4': 'four', '5': 'five', '6': 'six', '7': 'seven', '8': 'eight', '9': 'nine', '10': 'ten',
  shes: 'she', men: 'man', women: 'woman', children: 'child', feet: 'foot', teeth: 'tooth', wolves: 'wolf', wives: 'wife', knives: 'knife', thieves: 'thief',
};

/** Words where a final "a" stands in for "er" or "or". A list, because "mama", "papa" and "kinda" are not. */
const A_FOR_ER = new Set((
  'playa gangsta hustla killa brotha sista motha fatha betta busta butta cypha dolla flava funksta gravedigga hata holla lova ' +
  'monsta murda neva eva foreva otha ova outa pimpa powa rappa ratha rida rolla rubba shoota smoka strippa struggla sucka supa ' +
  'thrilla trigga unda whateva wonda balla creepa controlla dwella fucka muthafucka swisha stabba riva'
).split(' '));
const IRREGULAR: Record<string, string> = { flava: 'flavor', dolla: 'dollar', muthafucka: 'motherfucker', swisha: 'swisher' };

/** Words that end in "s" or "z" without being plural. */
const NOT_PLURAL = new Set((
  'always christmas texas vegas dallas kansas arkansas mars news atlas alias canvas pancreas jaws series species mercedes ' +
  'paris elvis chris travis memphis genesis atlantis crisis hypnosis penis tennis oasis this lens hercules james charles ' +
  'spaz spritz cruz benz chez quiz waltz blitz ritz herz tanz diaz gomez lopez ortiz topaz hertz'
).split(' '));
/** "movies" is "movie", but "ladies" is "lady". */
const IE = new Set('movie cookie zombie homie oldie pixie genie rookie hoodie selfie junkie groupie hippie birdie calorie foodie sweetie cutie brownie bookie smoothie goodie baddie kiddie jackie jamie louie sophie susie ellie bessie minnie katie bernie freddie eddie charlie willie ronnie archie woadie townie hottie'.split(' '));

function singular(w: string): string {
  if (w.length <= 3 || NOT_PLURAL.has(w) || /(ss|us)$/.test(w)) return w;
  if (w.endsWith('ies') && w.length > 4) return IE.has(w.slice(0, -1)) ? w.slice(0, -1) : `${w.slice(0, -3)}y`;
  if (/(ss|x|sh|ch|zz)es$/.test(w) && !/(ache|axe)s$/.test(w)) return w.slice(0, -2);
  if (/^(hero|superhero|echo|tomato|potato|domino)es$/.test(w)) return w.slice(0, -2);
  return w.endsWith('s') ? w.slice(0, -1) : w;
}

/** How the word is written once slang spellings are set aside. Only whole-word swaps, so "tha" can be told apart as "the". */
export const plainSpelling = (w: string): string => SAME[w] ?? w;

/** The form two words are compared in. It's for matching, not for showing: "berlin" comes out as "berling". */
export function wordKey(word: string): string {
  let w = plainSpelling(word);
  if (w.length > 3 && w.endsWith('z') && !w.endsWith('zz') && !NOT_PLURAL.has(w)) w = `${w.slice(0, -1)}s`;
  w = singular(plainSpelling(w));
  if (A_FOR_ER.has(w)) w = IRREGULAR[w] ?? `${w.slice(0, -1)}er`;
  if (w.length > 4 && w.endsWith('in')) w += 'g'; // "rollin" is "rolling". Four letters and under stay, or "thin" would be "thing".
  return w;
}

/* ---------- parentheses ---------- */

/** What a recording is called rather than what the song is called. */
const LABELS = new Set((
  'remix mix rmx megamix version ver edit remaster remastered rework dub bootleg mashup mash instrumental acapella cappella vocal vocals ' +
  'radio club extended original album single lp ep inch main long short full clean dirty explicit edited censored uncensored dance street ' +
  'mono stereo digital acoustic demo live bonus track deluxe anniversary edition official video lyric audio cover soundtrack score title ' +
  'interlude intro outro skit reprise freestyle nightcore bpm part parts pt pts vol volume ii iii iv taylors recorded sessions session vault vivo'
).split(' '));
const RECORDING = /\b(re-?mix|mix|rmx|megamix|version|ver|edit|remaster(ed)?|rework|dub|bootleg|mash-?up)$/i;
/** "(Homecoming Live)" is a recording. "(The Way We Live)" isn't. */
const LIVE_CUT = /(?<!\b(i|we|you|they|to|wanna|gonna|can|long|and) )\blive$/i;
const CREDIT = /^\s*(feat|ft|featuring|prod|produced|with(?! (a|an|the|no|my|your|you|me|us|it|all|any\w*|every\w*|or|out)\b))\b/i;
const FILM = /^\s*(theme )?from\s+["“‘']|^\s*from the (original|motion|film|movie|series|netflix|album)|motion picture|soundtrack/i;
const CONCERT = /^\s*(recorded )?live (at|from|in|on)\b/i;
const SPEED = /^\s*(sped up|slowed)\b/i;

/**
 * The words in a title's parentheses that belong to the song's name.
 * Credits are left out because they already count as artists, and so are labels like "Remix" or "2011 Remaster".
 */
export function insideParens(title: string, norm: (s: string) => string, filler: (w: string) => boolean): string {
  const parts = [...title.matchAll(/\(([^()]*)\)|\[([^[\]]*)\]/g)].map((m) => (m[1] ?? m[2]).trim());
  return parts
    .map((p) => {
      if (CREDIT.test(p) || FILM.test(p) || CONCERT.test(p) || SPEED.test(p)) return '';
      const words = norm(p).split(' ');
      const own = words.filter((w) => w.length > 1 && !filler(w) && !LABELS.has(w) && !/^\d+$/.test(w));
      const recording = RECORDING.test(p) || LIVE_CUT.test(p) || own.length === 0;
      return recording ? own.join(' ') : p;
    })
    .join(' ');
}
