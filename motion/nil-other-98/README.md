# The Other 98%: NIL motion graphic

A 34-second LinkedIn video for Pivot Athletic Consulting. 1080 x 1350 (4:5), 30 fps. Built to work on mute, with Evan's narration, a synthesized score and sound design for sound-on viewers.

## Files

| Path | What it is |
|---|---|
| `linkedin-post.md` | Post copy, passed the PAC ship gate |
| `onscreen-copy.md` | Every line that appears in the video, passed the PAC ship gate |
| `narration-script.md` | The narration, which take of each line was used and why, where it lands, how it was cleaned |
| `audio/build_audio.py` | Synthesizes the score and sound effects, each cue on its frame |
| `audio/mix_voice.py` | Picks the best take of each line, cleans it, places it on its moment, ducks the score and masters the mix |
| `audio/source/vo-retakes.m4a` | Evan's recording: three passes of the narration |
| `storyboard/storyboard.html` | The approved storyboard |
| `blender/build.py` | Builds the whole Blender scene from code |
| `blender/nil-other-98.blend` | The built scene, fonts packed in |
| `fonts/` | Outfit, Doto, JetBrains Mono (SIL Open Font License) |
| `export/` | Final MP4 (`pac-the-other-98.mp4`) and LinkedIn thumbnail (frame 218) |

## Rebuild and render

Needs Blender 5.3 and ffmpeg.

```bash
blender -b --factory-startup -noaudio --python blender/build.py -- /tmp/nil/nil.blend
```

```bash
blender -b /tmp/nil/nil.blend -a
```

Frames land in `/tmp/nil/frames/`. Build the audio (needs `pip install numpy scipy pedalboard pyloudnorm soundfile`, takes about 15 seconds):

```bash
python3 audio/build_audio.py /tmp/nil/audio
```

That writes `music.wav`, `sfx.wav`, `mix.wav` (music and effects only, mastered to -16 LUFS) and `cues.json`, the cue sheet. Add the narration:

```bash
python3 audio/mix_voice.py audio/source/vo-retakes.m4a /tmp/nil/audio
```

That writes `voice.wav`, `mix_vo.wav` (-14 LUFS) and `voice_cues.json`. Encode the frames with the narrated mix (use `mix.wav` instead for a music-only cut):

```bash
ffmpeg -framerate 30 -start_number 0 -i /tmp/nil/frames/f_%04d.png -i /tmp/nil/audio/mix_vo.wav -map 0:v -map 1:a -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.1 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -ar 48000 -shortest -movflags +faststart export/pac-the-other-98.mp4
```

## Audio

The score sits in F major and D minor and follows the story: a quiet Dm(add9) under the stat, a lift for "something better", darker under the trap, a bare drone under the empty pedestal, then a pulse that builds through the window and the CEO stack and resolves to Fmaj9 as the compass lands. The pulse runs at 97.3 BPM so the two slab drops land on the beat. The music leaves room in the 1.5 to 4 kHz voice band for narration. Everything is synthesized, so there is nothing to license.

## Changing copy

Every line is set in `build.py` by scene, in storyboard pixels (1080 x 1350). Change the string, rebuild, re-render. Run new copy through the PAC ship gate first.

## Source

Fewer than 2% of NCAA football players get drafted: NCAA, Estimated Probability of Competing in Professional Athletics, 2025 NFL draft (1.4%).
