# Score and sound design

Read this for phase 4. The project's `audio/build_audio.py` (from `templates/build_audio.py`) imports `audio/audio_kit.py`. The full worked example is `motion/nil-other-98/audio/build_audio.py`: 9 scenes, a pulse, about 40 cues. `audio_kit.py` reproduces its output bit for bit.

Evan asked for "nothing too busy, just wanted to make sense." That is the brief every time: the sound explains the picture, it does not decorate it.

## Music

- One key per piece (The Other 98% used F major / D minor). One chord per scene, following the story: quiet and curious under the hook, darker under the trap, almost nothing under the empty moment, opening up for the answer, a build, then the home chord as the compass lands, held through the end card.
- `chord(buf, notes, t0, t1, gain, attack, release, bright, seed)`: give every chord its own seed. `drone()` for bare moments, `sub()` for a low swell on the resolve.
- `pulse(buf, start, stop, beat, roots)` for the build. Choose the beat length in frames so the big visual hits land on beats (18.5 frames = 97.3 BPM put both slab drops on the beat). Change roots with the chords.
- `music_finish()` adds the hall, dips the 1.8 to 4.2 kHz voice band a little and cuts rumble.

## Sound effects

- A hit only where something lands, moves or lights. Every hit gets a `cue(frame, "what", "sfx")` line; cues.json becomes the cue sheet in the README.
- Vocabulary: `thump` (impacts, into `dry`), `whoosh` and `pan_glide` (moves, falls), `camera_move` (every station change), `blip` (Doto labels), `bell` (gold, the compass, chimes), `clank` (coin on stone), `crackle` + `shatter` (breaking), `pluck` (counting, runs that follow a curve), `shimmer` (sparkle, light sweeps).
- Pan with the motion: things entering from the left start left.
- `sfx_finish(s, dry)`: room reverb on s, a short tight room on dry (impacts stay punchy).

## Levels and phones

- `render()` balances music at -22 LUFS and sfx at -24 before mastering the music-and-effects mix to -16 LUFS. That leaves 2 dB for the voice mix to land at -14.
- Phones cannot play below about 52 Hz. `thump()` already stays above it and adds a mid knock, which is what a phone speaker actually plays. Do not add deep sub hits: on a phone they vanish and only eat loudness.
- Sanity checks after a build: integrated loudness, peak (sample peak under -1.5 dBFS), and whether any hit is buried. A spectrogram with the cue lines drawn on it shows it quickly (see the end of `references/finish-and-deliver.md`).

## Without narration

`mix.wav` is a finished music-and-effects mix at -16 LUFS. For a cut with no voice, encode with it as is: -16 is fine on LinkedIn. QA will flag it against -14; say why in the report.
