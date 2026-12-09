# The 1099 Tax Bill

A LinkedIn motion graphic for Pivot Athletic Consulting. 1080 x 1350 (4:5), 30 fps, 1,035 frames (34.5 s). Built to work on mute, with a synthesized score and sound design. The voiceover is laid in separately, so this folder ships the score and effects plus stems for that edit.

## Files

| Path | What it is |
|---|---|
| `linkedin-post.md` | Post copy, passed the PAC ship gate |
| `onscreen-copy.md` | Every line that appears in the video, passed the PAC ship gate |
| `narration-script.md` | Suggested voiceover and the window each line must land in |
| `storyboard/` | The approved storyboard |
| `blender/build.py` | Builds the whole Blender scene from code (TIMELINE block at the top) |
| `audio/build_audio.py` | Synthesizes the score and sound effects, each cue on its frame, plus the stems (uses `audio/audio_kit.py`) |
| `fonts/` | Outfit, Doto, JetBrains Mono (SIL Open Font License) |
| `export/pac-1099-tax-bill.mp4` | Final video: frames plus score and effects (no voice) |
| `export/pac-1099-tax-bill-music.wav` | Music stem, at the gain it has inside the mix |
| `export/pac-1099-tax-bill-sfx.wav` | Effects stem, at the gain it has inside the mix (peaks held at -1.5 dBFS) |
| `export/pac-1099-tax-bill-bed-for-vo.wav` | The mix with the music 8 dB lower: drop a voice straight on top, no ducking needed |
| `export/pac-1099-tax-bill-thumbnail.png` | LinkedIn thumbnail, frame 120 |

## Scenes

| # | Scene | Frames | Station |
|---|---|---|---|
| 01 | Hook: $40K deal, $7,400 slams in, 7 of 40 coins drop, the 8th cracks and loses 43% | 0 to 135 | A |
| 02 | The 1099: form card, TAX TAKEN OUT $0 pulses as "business." lands | 135 to 255 | B |
| 03 | It stacks: INCOME TAX $1,775 sets down, SELF-EMPLOYMENT $5,652 drops on top | 255 to 405 | C |
| 04 | Four deadlines: APR, JUN, SEP, JAN 15 flip up, Jan 15 lights, NEXT drops | 405 to 525 | G |
| 05 | States count too: four return cards deal from one deck | 525 to 645 | H |
| 06 | Protect it: scan line at 30%, top 3 of 10 coins arc into the TAX ACCOUNT slot, two pills | 645 to 795 | P (D shifted left) |
| 07 | Keep what you earned: the 8-point compass lands on the tax account | 795 to 887 | D (template) |
| 08 | The rise into the tile | 887 to 919 | D to E (template) |
| 09 | End card plus COMMENT TAX and the checklist line | 903 to 1035 | E (template plus CTA) |

## Rebuild and render

Needs Blender 5.3, ffmpeg and `pip install numpy scipy pedalboard pyloudnorm soundfile` (or run the pac-motion-graphic skill's `scripts/setup.sh`).

```bash
blender -b --factory-startup -noaudio --python blender/build.py -- /tmp/nil-tax-bill/scene.blend
```

```bash
blender -b /tmp/nil-tax-bill/scene.blend -a
```

```bash
python3 audio/build_audio.py /tmp/nil-tax-bill/audio
```

```bash
bash ../../.claude/skills/pac-motion-graphic/scripts/encode.sh /tmp/nil-tax-bill/frames /tmp/nil-tax-bill/audio/mix.wav export/pac-1099-tax-bill.mp4
```

Render: Cycles CPU, 14 samples, denoised, motion blur, bloom. About 4 to 6 s a frame on 4 cores.

## Audio

A minor, home on C major, one chord per scene: a quiet Am(add9) under the hook, Fmaj7 under the 1099, darker Dm7 under the stack and Bb/D under the states, opening to F(add9) then G for Protect, and resolving to Cmaj9 as the compass lands, held through the end card. Hits only where something lands; the first 0.5 s, the rise (0:29.6 to 0:30.6) and the last 1.5 s carry no busy hits. The music is notched hard in the 1.5 to 4 kHz voice band (measured: 0.04% of its energy sits there) because the voice goes on without ducking. All hits stay above 52 Hz with a mid knock for phone speakers. Everything is synthesized, so there is nothing to license.

`mix.wav` (and the MP4) is mastered to -16 LUFS, the skill's level for a music-and-effects mix with no voice. After the voice goes on, master the final to -14 LUFS, true peak at or under -1 dBTP.

### Cue sheet

| Frame | Time | Layer | Cue |
|---|---|---|---|
| 0 | 0.0 s | music | Am(add9) pad in |
| 18 | 0.6 s | sfx | coins ripple in (soft shimmer) |
| 48 | 1.6 s | sfx | $7,400 slams in |
| 52 | 1.7 s | sfx | 7 coin ticks |
| 84 | 2.8 s | sfx | 8th coin cracks |
| 128 | 4.3 s | music | Fmaj7 |
| 140 | 4.7 s | sfx | form slides up |
| 206 | 6.9 s | sfx | $0 bell |
| 250 | 8.3 s | music | Dm7 |
| 302 | 10.1 s | sfx | INCOME TAX sets down |
| 352 | 11.7 s | sfx | SELF-EMPLOYMENT drops: biggest hit |
| 398 | 13.3 s | music | Em7 |
| 437 | 14.6 s | sfx | four rising tile blips |
| 474 | 15.8 s | sfx | Jan 15 lights |
| 490 | 16.3 s | sfx | NEXT lands |
| 518 | 17.3 s | music | Bb/D |
| 560 | 18.7 s | sfx | four card flicks |
| 640 | 21.3 s | music | F(add9) |
| 660 | 22.0 s | sfx | coin stack builds |
| 676 | 22.5 s | sfx | scan line at 30% |
| 714 | 23.8 s | sfx | 3 coin clinks into the tax account |
| 738 | 24.6 s | music | G lift |
| 748 | 24.9 s | sfx | KEEP RECEIPTS, HIRE A CPA pop |
| 795 | 26.5 s | sfx | compass spins down |
| 825 | 27.5 s | music | Cmaj9 resolve |
| 827 | 27.6 s | sfx | compass lands: C major bells |
| 887 | 29.6 s | sfx | camera rises (soft) |
| 903 | 30.1 s | sfx | tile pops |
| 933 | 31.1 s | sfx | pivotpac.com |
| 945 | 31.5 s | sfx | COMMENT TAX pops |

## Changing copy

Every line is set in `build.py` by scene, in storyboard pixels (1080 x 1350). Change the string, rebuild, re-render from the first changed frame and splice (see the skill's `references/blender-scene.md`). Run new copy through the PAC ship gate first.

## Source

All dollar figures are a 2026 federal illustration, not a published statistic: single filer, $40,000 of NIL profit, no other income, standard deduction and the 20% qualified business income deduction. Self-employment tax $5,652 (15.3% on 92.35% of profit), federal income tax $1,775, total $7,427, shown rounded as $7,400. State tax not shown. Estimated payments apply when the year's tax owed is $1,000 or more (IRS Form 1040-ES), due April 15, June 15, September 15 and January 15.
