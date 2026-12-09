# Voiceover: recording brief, take selection, mix

Read this for phase 5. Evan records the narration on a phone. The tools are `scripts/vo_takes.py` (check, find, transcribe) and the project's `audio/mix_voice.py` (reads `audio/vo-picks.json`). The worked example is The Other 98%: `motion/nil-other-98/narration-script.md` and `templates/vo-picks.example.json` (its exact picks).

## 1. The recording brief (send this to Evan)

Adapt the wording, keep the substance:

> Record it on your phone's voice memo app, phone about a hand's width from your mouth, in a quiet room with soft stuff around (a closet or a car works). Read the whole script top to bottom three times. Leave a one-second pause between lines. If you stumble, stop, pause, and say the whole line again; don't restart the pass. Talk like you're telling one athlete across a table, not announcing. It doesn't need to be exactly 34 seconds; I fit it to the picture. Send the file here.

Three full passes gave enough choice on The Other 98% that every line had a clean take.

## 2. Intake

1. Save the file into the project as `audio/source/vo-<n>.m4a`. Phone memo filenames can carry a street address or a contact name: never keep the original name, and never put it in a commit message.
2. `python3 vo_takes.py check audio/source/vo-1.m4a`. It stops on a silent file. That happened once: the phone's mic was held by another app and the memo was 2 minutes of digital silence. Tell Evan plainly, say the likely cause, and ask for a new recording. Never fake or pad audio.
3. Read the warnings: clipping, noisy room, very quiet. Usable recordings go ahead; say what you noticed.

## 3. Find and score every take

```bash
python3 vo_takes.py find audio/source/vo-1.m4a narration-lines.txt /tmp/<slug>/vo --picks-source source/vo-1.m4a
```

`narration-lines.txt` is one narration line per line. Add `--word "pradas=P R AA D AH Z"` for any brand or slang word the aligner does not know (it warns which ones; CMU phone set). It takes about a minute for a 2-minute recording and writes `takes.md`, `takes.json` and `picks-draft.json`.

Read `takes.md`. For each line it ranks every take it found by:

| Signal | Meaning |
|---|---|
| WER | Words heard versus the script, 0 = exact. The better of Whisper hearing the take in context and cut out alone. |
| Heard | What Whisper heard on the cut alone. Read it: it shows flubs ("the total or...") and swaps ("outlasts" for "outlast"). |
| Level | Loudness of the take (dB). A take 4+ dB quieter than the others was usually read with less energy. |
| Tail | How far the last word drops below the line. Under -6 dB the line trails off. |
| Pitch range | Semitones between low and high pitch. More range = more expressive. Under 2.5 st reads flat. |
| Clicks | Mouth clicks. They clean up, but a click at a cut point causes a peak overshoot. |
| Long pauses | Gaps over 0.3 s inside the line, which can be trimmed. |

## 4. Choose (the rubric)

The ranking is a starting point. Decide line by line, in this order:

1. **Exact words first.** A take that says the script word for word beats a better-sounding take with a changed word. Watch for small swaps: "that outlast" against "to outlast" or "outlasts" was the deciding factor on one line.
2. **No flubs, no restarts inside the cut.**
3. **Delivery:** lift and pitch movement, energy (level), no trailing off on the last word.
4. **Fit:** the take must fit the gap before the next beat. A slightly better take that runs into the next line loses.
5. **Mixing passes is fine.** The Other 98% used passes A, B and C. Level and tone are evened in the mix.

If a script line has no clean take anywhere, either use the closest take and tell Evan what changed, or drop the line if the picture carries it (The Other 98% dropped "Some Pradas, a night out on the town": only one weak take existed and the falling shoes and shades showed it). Never splice single words from different takes into a sentence Evan did not say.

## 5. Place each line on its beat

Copy `picks-draft.json` to `audio/vo-picks.json`, set `"frames"` to the video length (F_END + 1), and fill each pick:

- `pieces`: `[[start, end]]` from takes.md. Start in the silence before the first word, end in the silence after the last. If the cut starts on a click, move it past the click.
- To shorten a long pause, use two pieces around it: `[[85.40, 86.66], [86.88, 89.02]]` (12 ms crossfade, inside silence). Pauses of 0.4 to 0.5 s trimmed to about 0.25 s read naturally.
- `at`: the second where the cut starts in the video. To land a key word on a visual hit: `at = hit_frame / 30 - (word_start - cut_start)`, with `word_start` from `word_times` in takes.json.
- `take`, `why_take`, `why_here`: one line each. These become the table in narration-script.md.

Rules: lines must not overlap (the script stops and says which), at least 0.15 s between lines, first line at about 0.5 s, last line done 1.5 s before the end.

## 6. Mix

```bash
python3 audio/mix_voice.py audio/vo-picks.json /tmp/<slug>/audio
```

It applies the cleanup, places the lines, and ducks music 10 dB and effects 6 dB under the voice. The duck looks ahead 150 ms and holds through breaths under 0.9 s so the bed doesn't pump. Then it masters to -14 LUFS with true peak at or under -1.2 dBTP. Default cleanup: high-pass 75 Hz, -3.5 dB at 120 Hz and -1.5 dB at 240 Hz (phone proximity boom), +2 dB at 3.4 kHz (presence), -1 dB shelf above 8 kHz, two-stage compression, every phrase evened to the same loudness. Change `eq` in vo-picks.json if the mic or room differs. Noise reduction is off: Evan's phone recordings sat about 80 dB below the voice. Only add it if `check` shows a noise floor within 45 dB of the speech.

## 7. Verify by listening through the transcript

- `python3 vo_takes.py transcribe /tmp/<slug>/audio/voice.wav` reads back the placed voice line by line.
- After encoding, `qa.py --narration narration-lines.txt` transcribes the final MP4 and compares it to the script.
- Check each join sits in silence (no click), and that the key words land on their frames: `voice_cues.json` lists every line's start and end.
- Update `narration-script.md` with the take table: lands at, line, take, why, synced to. Tell Evan what was dropped or changed and why, without waiting to be asked.
