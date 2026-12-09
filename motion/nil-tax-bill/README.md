# The 1099 Tax Bill

A LinkedIn motion graphic for Pivot Athletic Consulting. 1080 x 1350 (4:5), 30 fps. Built to work on mute, with Evan's narration, a synthesized score and sound design for sound-on viewers.

## Files

| Path | What it is |
|---|---|
| `linkedin-post.md` | Post copy, passed the PAC ship gate |
| `onscreen-copy.md` | Every line that appears in the video, passed the PAC ship gate |
| `narration-script.md` | The narration, which take of each line was used and why, where it lands |
| `storyboard/` | The approved storyboard |
| `blender/build.py` | Builds the whole Blender scene from code |
| `audio/build_audio.py` | Synthesizes the score and sound effects, each cue on its frame (uses `audio/audio_kit.py`) |
| `audio/mix_voice.py` | Cuts the chosen takes, cleans them, places them, ducks the score, masters (reads `audio/vo-picks.json`) |
| `audio/source/` | Evan's voiceover recording |
| `fonts/` | Outfit, Doto, JetBrains Mono (SIL Open Font License) |
| `export/` | Final MP4 and LinkedIn thumbnail |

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
python3 audio/mix_voice.py audio/vo-picks.json /tmp/nil-tax-bill/audio
```

```bash
ffmpeg -framerate 30 -start_number 0 -i /tmp/nil-tax-bill/frames/f_%04d.png -i /tmp/nil-tax-bill/audio/mix_vo.wav -map 0:v -map 1:a -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.1 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -ar 48000 -shortest -movflags +faststart export/nil-tax-bill.mp4
```

## Audio

(Describe the score: key, the chord per scene, where the pulse runs and why.)

## Source

(Every stat on screen, with its source and year.)
