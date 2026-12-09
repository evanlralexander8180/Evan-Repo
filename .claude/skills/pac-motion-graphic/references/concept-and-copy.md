# Concept, copy and storyboard

Read this for phases 1 and 2: turning a post or idea into beats, on-screen copy, narration, and the storyboard Evan approves.

## From post to beats

A PAC motion graphic makes one argument in about 30 to 40 seconds. Find it before designing anything:

1. **The hook stat or claim.** One number or one sharp line that stops the scroll. It needs a real source (name, year). No source, no stat: use a claim instead.
2. **The tension.** What the athlete gets wrong (the trap).
3. **The turn.** What a smarter athlete does instead (the CEO move).
4. **The proof or frame.** 2 to 4 concrete pieces (capital, proof, relationships; a timeline; a stack).
5. **The legacy line and sign-off.** The compass lands, then the end card. Every PAC video ends this way.

Map that to 6 to 10 scenes. Rough budget at 30 fps:

| Part | Seconds | Note |
|---|---|---|
| Hook | 3-5 | The stat lands in the first second. No logo intro. |
| Each middle scene | 3-5 | One idea per scene. A camera move (1 s) between ideas. |
| Legacy line + compass | 3 | Compass lands about 1 s after the line rises. |
| End card | 2.5-3 | Tile pops, name, pivotpac.com, hold 1.5 s. |

The Other 98% ran 9 scenes in 34 s (1020 frames). Its storyboard is the reference: `motion/nil-other-98/storyboard/`.

## On-screen copy (mute first)

Most people watch on mute. The screen alone must make the argument.

- One idea per scene, 2 to 3 short lines. Headline lines 4 to 7 words.
- Gold on the 1 to 3 words that carry the meaning ("off the field.", "input.", "prize.").
- Doto eyebrow labels in capitals for context ("NCAA FOOTBALL", "THE TRAP").
- A JetBrains Mono source line under any stat ("Source: NCAA, 2025 NFL draft estimate").
- Nothing smaller than about 24 px at 1080 wide; body lines 46 px and up.
- Write the copy into `onscreen-copy.md`, then run the PAC ship gate (pac-voice-enforcer skill, `scripts/ship.py`) on it, plus the post copy in `linkedin-post.md`. Fix everything it flags before it goes into build.py.

## Narration (sound on)

The narration is a second layer, not a reading of the screen.

- It says what the screen implies: "Most treat that money like a trophy" over a coin landing on a pedestal, not "NIL money feels like a prize."
- About 2.2 words per second leaves room for the hits: 34 s holds about 70 to 75 words.
- One line per beat, and the key word of each line lands on its visual hit ("trophy" as the coin lands, "five" as the 5 slams, "field" as the compass lands). Note those pairs: the voice mix places them.
- Leave the first 0.5 s and the last 1.5 s without voice.
- Write it in Evan's voice and run it through the ship gate like any other copy.
- Write it out one line per line in `narration-script.md`. That list is also the input to `vo_takes.py find`.

## The storyboard page

Build an HTML storyboard with the pac-brand skill (navy and gold, Outfit, Doto, JetBrains Mono, dot-grid backdrop). The Other 98% generator is `motion/nil-other-98/storyboard/storyboard_gen.py`: copy its SVG helpers.

- Open questions for Evan at the very top, numbered, each with a recommended default. The first storyboard asked 4.
- One card per scene: a 1080 x 1350 SVG frame at 4:5, then time range, on-screen copy, motion, and the Blender build notes.
- The narration lines and the sound cue for each scene under it.
- Show it with SendUserFile (display render) and commit it so it survives a recycled container.

**Gate:** Evan approves the storyboard (or answers the questions) before any 3D work. A storyboard change costs minutes; a render change costs an hour and a half.
