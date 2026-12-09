---
name: pac-motion-graphic
description: Turn a Pivot Athletic Consulting (PAC) LinkedIn post, stat or idea into a finished 30-40 second narrated 3D motion graphic (Blender 5.3 Cycles, 1080x1350 4:5, navy and gold, compass sign-off), with a synthesized score and sound effects, Evan's own voiceover cut from the best takes, mastered to -14 LUFS, QA-checked and saved to the repo and Google Drive. Use this whenever Evan wants a video, motion graphic, animated or 3D version of a post, reel, explainer clip or LinkedIn video for PAC, or sends a voiceover recording or retakes to cut into a video, or asks to change copy, timing, music, sound or narration on an existing PAC motion graphic, even if the ask is just "make this post into a video" or "do another one like The Other 98%".
---

# PAC motion graphic

Turns one PAC idea into a 30 to 40 second LinkedIn video that works on mute and better with sound: a 3D scene built entirely from code in Blender, a synthesized score and sound design (nothing to license), and Evan's own narration cut from the best takes. The first one shipped is The Other 98% (`motion/nil-other-98/`). It is the worked example for every step: when in doubt, look at how it did it.

## The spec (defaults unless Evan says otherwise)

| | |
|---|---|
| Frame | 1080 x 1350 (4:5 LinkedIn feed), 30 fps, 30-40 s |
| Look | PAC brand (pac-brand skill): navy, gold, dot grid, bokeh, bloom. Outfit, Doto, JetBrains Mono |
| Render | Blender 5.3 Cycles CPU, 14 samples, denoised, motion blur. About 6 s per frame |
| Ending | Legacy line, the 8-point compass lands, end card: PIVOT ATHLETIC CONSULTING, pivotpac.com |
| Sound | Synthesized score in one key, one chord per scene, hits only where something lands or moves |
| Voice | Evan records it on a phone (3 passes). Cleaned, placed on the beats, never stretched |
| Mix | -14 LUFS integrated, true peak at or under -1.2 dBTP before encode (-1.0 after) |
| File | H.264 CRF 16, BT.709, AAC 256k 48 kHz. About 24 MB for 34 s |
| Words | Every word on screen, in the voiceover and in the post passes the PAC ship gate (pac-voice-enforcer skill, `scripts/ship.py`) |

## Phases and gates

Work in this order. A gate means stop and get Evan's answer before spending the next phase's time.

| # | Phase | Output | Gate | Read |
|---|---|---|---|---|
| 0 | Tools | Blender 5.3, ffmpeg, audio libs, Whisper model | | `scripts/setup.sh` |
| 1 | Concept and copy | Beats, on-screen copy, narration, post copy, all ship-gated | | `references/concept-and-copy.md` |
| 2 | Storyboard | HTML storyboard, open questions on top | **Evan approves** | same |
| 3 | Scene | `blender/build.py`, 4 full-size test stills | **Evan okays the stills** | `references/blender-scene.md` |
| 4 | Render + sound | Frames (background, about 1.5 h), score and effects | | `references/blender-scene.md`, `references/sound.md` |
| 5 | Voiceover | Recording brief, Evan's file, picks, voice mix | **Evan sends the recording** | `references/voiceover.md` |
| 6 | Finish | Encoded MP4, QA all clear, docs | | `references/finish-and-deliver.md` |
| 7 | Deliver | Commit and push, send the MP4, Drive folder | | same |

Phase 5 can start as soon as the narration is approved in phase 2: send the recording brief early so Evan's file arrives while the render runs. If Evan only wants music and effects, skip phase 5 and encode with `mix.wav`.

## Start a new one

```bash
bash .claude/skills/pac-motion-graphic/scripts/setup.sh
```

```bash
python3 .claude/skills/pac-motion-graphic/scripts/new_project.py <slug> "<Working title>"
```

The scaffold copies the Blender template (stat hook, compass, end card, already rendering), the audio template timed to it, the synth kit, the voice mixer, the fonts and doc stubs into `motion/<slug>/`. Each project keeps its own copy of the kit, so it rebuilds identically later even after the skill changes. Build the scenes from the storyboard by replacing the hook station and keeping the sign-off.

## Scripts

| Script | Use |
|---|---|
| `scripts/setup.sh` | Installs or verifies Blender 5.3 (checksum verified), ffmpeg, Python audio libs, Whisper small.en. Re-runnable |
| `scripts/new_project.py SLUG "Title"` | Scaffolds `motion/<slug>/` |
| `scripts/audio_kit.py` | Synth instruments, cue sheet, mastering (`K.setup`, `K.render`). Copied into each project |
| `scripts/vo_takes.py check / find / transcribe` | Checks a recording (stops on silence), finds and scores every take of every line, reads audio back as text |
| `scripts/mix_voice.py PICKS_JSON AUDIO_DIR` | Cuts the chosen takes, cleans, places, ducks, masters. Copied into each project |
| `scripts/encode.sh FRAMES WAV OUT` | The LinkedIn MP4 |
| `scripts/qa.py MP4 --narration --sheet` | Spec checks, loudness, black or frozen frames, contact sheet, narration read-back |
| `templates/` | `build.py`, `build_audio.py`, `vo-picks.example.json` (The Other 98%'s real picks), project doc stubs |

## Lessons that cost time once (don't pay twice)

- **The compass is always the 8-point rose.** Cardinal star, diagonal star and ring, as `templates/build.py` station D builds it. The pac-brand `compass-mark.svg` is the older 4-point mark: never draw it in a storyboard, end card or still. Use `assets/compass-8pt.svg` (same geometry as the render).
- **Related, not a carbon copy.** A new piece shares the look (navy, gold, slabs, motes, type, camera moves) but gets its own visual ideas per scene. Only the sign-off is fixed: compass lands, rises into the tile, rule, name, pivotpac.com.
- **Storyboard before 3D.** Copy changes after the render cost about 1.5 hours of machine time; on the storyboard they cost a minute.
- **Cycles, not EEVEE**, in the cloud sandbox: with no graphics card EEVEE is about 40 s per frame against Cycles' 6 s.
- **Test stills, then the full render.** Render 4 full-size frames and look at them yourself before committing 1.5 hours.
- **Splice, don't re-render everything.** For a late change, render only from the first affected frame and splice with symlinks (`references/blender-scene.md`).
- **Phones can't play deep bass.** Keep hits above 52 Hz with a mid knock (`thump()` does it). The first mix lost most of its impact on a phone speaker.
- **Duck with hold.** Ducking that releases between phrases makes the music pump; the mixer holds through breaths under 0.9 s.
- **Clicks at cut points cause peak overshoots.** Start cuts in clean silence; the mixer checks true peak oversampled.
- **Check the recording before anything else.** One upload was two minutes of digital silence (the phone mic was held by another app). `vo_takes.py check` catches it; tell Evan straight and ask for a re-record.
- **Exact words beat nicer delivery.** Pick takes that say the script word for word; use the delivery signals to break ties. Never build a sentence from single words of different takes.
- **Private details stay out.** Phone memo filenames can contain a street address: rename recordings on intake and keep names, emails and addresses out of files and commit messages.
- **Whisper only hears 30 s at a time,** and huggingface.co is blocked in the sandbox. The scripts chunk audio at pauses, and setup.sh pulls the model from GitHub releases.
- **The Drive connector caps uploads at about 7 MB.** Upload the thumbnail, make the folder, and have Evan drag the MP4 in. Don't crush the video to fit.

## When Evan asks for a change to a finished video

1. Copy, timing or visuals: edit build.py, rebuild, render only from the first changed frame, splice, re-encode with the existing mix. Run copy changes through the ship gate first.
2. Music or effects: edit `audio/build_audio.py`, rebuild (seconds), re-run `mix_voice.py` so the voice sits on the new bed, re-encode.
3. Narration: new recording goes through check, find, picks, mix. Unchanged lines keep their picks.
4. QA again, update the docs, commit, send. Say what changed and what it cost in render time.

## Reply style for this work

Evan wants the hard truth first, then specific next steps, then a direct challenge. Plain words, short tables where they help, no em dashes. Say what was cut or changed and why without waiting to be asked, report QA results as measured, and name any open decision (like the compass on the end card) every time it still matters.
