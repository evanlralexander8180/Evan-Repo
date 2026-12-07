# The Other 98%: NIL motion graphic

A 34-second LinkedIn video for Pivot Athletic Consulting. 1080 x 1350 (4:5), 30 fps, built to play on mute.

## Files

| Path | What it is |
|---|---|
| `linkedin-post.md` | Post copy, passed the PAC ship gate |
| `onscreen-copy.md` | Every line that appears in the video, passed the PAC ship gate |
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

Frames land in `/tmp/nil/frames/`. Encode them:

```bash
ffmpeg -framerate 30 -start_number 0 -i /tmp/nil/frames/f_%04d.png -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.1 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart export/pac-the-other-98.mp4
```

## Changing copy

Every line is set in `build.py` by scene, in storyboard pixels (1080 x 1350). Change the string, rebuild, re-render. Run new copy through the PAC ship gate first.

## Source

Fewer than 2% of NCAA football players get drafted: NCAA, Estimated Probability of Competing in Professional Athletics, 2025 NFL draft (1.4%).
