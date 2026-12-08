# Narration: The Other 98%

Evan's script, built from the best of three recorded passes (`audio/source/vo-retakes.m4a`). The words passed the PAC ship gate. `audio/mix_voice.py` holds the picks, the cleanup and the mix.

> Fewer than 2% of college athletes go pro. NIL handed the other 98% something better. Most treat that money like a trophy. They spend it like a prize. It's fine on its own, but completely wrong if it's the only plan. You've got about a 5-year window while the spotlight is brightest. Think like a CEO and that money becomes input. Capital to deploy and relationships that outlast the deal. Your legacy starts on the field. What you build off of it is what lasts.

## Which take, and where it lands

| Lands at | Line | Take | Why this take | Synced to |
|---|---|---|---|---|
| 0:00.6 | Fewer than 2% of college athletes go pro. | B | Most lift; A trails off on "pro", C drops "college" | The 2% stat |
| 0:04.4 | NIL handed the other 98% something better. | B | Clearest "NIL handed" | Right after 98% lands |
| 0:07.8 | Most treat that money like a trophy. | C | Only take with "that money", and "Most" can't be heard as "You must" | "Trophy" as the coin lands |
| 0:09.6 | They spend it like a prize. | A | Only complete take | "NIL money feels like a prize" on screen |
| 0:14.0 | It's fine on its own, but completely wrong if it's the only plan. | C | Only clean take with "completely" | The empty pedestal |
| 0:17.7 | You've got about a 5-year window while the spotlight is brightest. | C | Only take with "about a five-year window" | "Five" as the 5 settles |
| 0:21.1 | Think like a CEO and that money becomes input. | B | Fluent, fits before CAPITAL | "Input" as the coin hits |
| 0:23.8 | Capital to deploy and relationships that outlast the deal. | B | Only take with "that outlast" | "Capital" and "relationships" as their labels light |
| 0:27.9 | Your legacy starts on the field. What you build off of it is what lasts. | B | Most pitch movement, a beat before "is what lasts" | "Field" as the compass lands, "what lasts" as the end card pops |

Left out: "Some Pradas, a night out on the town." It only exists in pass A, it's the quietest and least clear take in the file, and passes B and C dropped it. The falling shoes, shades and night out still carry that beat on screen.

## How each take was judged

Every take of every line was transcribed with Whisper, force-aligned word by word with PocketSphinx, then scored on transcription accuracy, level, how much the last word trails off, pitch movement and mouth clicks. Flubs ("the total or...", "so they spend like, it's prize money", "build what's off of it") were thrown out first.

## Cleanup

- The recording is clean (noise floor about -80 dB), so there's no noise reduction. Rumble filter at 75 Hz.
- EQ for a close phone mic: less boom at 120 and 240 Hz, a little presence at 3.4 kHz, a touch less top above 8 kHz. Two-stage compression, then each phrase evened to the same loudness.
- Two pauses shortened from 0.48 to 0.26 s (after "own" and after "window"). The first trim also removes a mouth click. Each join is a 12 ms crossfade in silence.
- Music dips 10 dB and effects dip 6 dB under the voice, holding through short breaths so the bed doesn't pump.
- Final mix: -14 LUFS, -1.7 dBTP, AAC 256k.
