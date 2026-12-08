# PIVOT Athletic Consulting: 3D logo (Blender)

A square still and a 6-second vertical reveal for Instagram Reels. The whole scene is built by one script, so every look or timing change is a number you can tweak and re-run.

![Render](renders/pivot_still_preview.jpg)

## Files

| File | What it is |
|---|---|
| `renders/pivot_reveal_reels_1080x1920.mp4` | The Reels reveal: 1080 x 1920, 30 fps, about 6 seconds (182 frames), H.264 |
| `renders/pivot_still.png` | Square still, 1080 x 1080, 16-bit PNG |
| `pivot_reveal_reels.blend` | The animated Reels scene. Open in Blender 5.0 or newer (built in 5.3). |
| `pivot_logo.blend` | The square still scene |
| `build_pivot_logo.py` | Rebuilds either scene from scratch. Every setting is at the top of the file. |
| `make_pivot_font.py` | Builds the patched font (see "Font" below) |
| `renders/reels/render_frames.sh` | Renders the Reels frames. Safe to re-run: finished frames are skipped. |
| `renders/reels/encode_mp4.sh` | Turns the frames into the MP4 |
| `fonts/PivotDisplay-Regular.ttf` | The font the logo uses: Marcellus with a flat P and T top |

Both .blend files pack the font inside, so they open on any machine.

## Rebuild or re-render

Run these from this folder.

Square still (about 90 seconds on 4 CPU cores):

```bash
blender -b --factory-startup -P build_pivot_logo.py -- --save pivot_logo.blend --render renders/pivot_still.png
```

Reels scene, then frames (about 50 seconds a frame on 4 CPU cores, a little over 2 hours), then the MP4:

```bash
blender -b --factory-startup -P build_pivot_logo.py -- --format reels --animate --save pivot_reveal_reels.blend
```

```bash
renders/reels/render_frames.sh
```

```bash
renders/reels/encode_mp4.sh
```

Useful flags for `build_pivot_logo.py`: `--samples N`, `--percent 25` (fast low-res preview), `--frame 90 --render test.png` (one frame), `--frames 1-40` with `--render-anim DIR` (part of the clip).

In the Blender app: Scripting tab, open `build_pivot_logo.py`, set `DEFAULTS` at the top, press Run. It wipes the current scene and rebuilds it.

## The reveal (30 fps, 182 frames)

| Frames | Beat |
|---|---|
| 1 to 40 | The wall lights up from 25%. The gold star tumbles in at frame center, spinning 1.5 turns and tilting like a coin. |
| 36 to 57 | The star settles like a compass needle finding north: past it, back, and still. |
| 58 to 80 | The star glides into the O and shrinks to logo size, leaning so its facets flash. |
| 70 to 92 | The ring draws itself from 12 o'clock down both sides, led by a gold edge. |
| 84 to 113 | The letters push out of the wall in a ripple from the O: T, V, I, then P. |
| 80 to 118 | The gold halo blooms behind the star. The glint flashes at frame 106. |
| 104 to 122 | The tagline wipes on left to right with a gold leading edge. |
| 122 to 150 | The camera eases to rest on the full logo. |
| 150 to 182 | Still hold. The full logo reads for 2 seconds (frames 122 to 182) before the Reel loops. |

The logo sits 4% above center. That keeps it clear of the Reels caption and buttons at the bottom of the screen and the action icons on the right.

The still hold renders once: `render_frames.sh` finds the last keyframe, renders one frame past it and copies that frame through the end of the clip, since nothing moves and the noise pattern is the same every frame.

To change timing, edit the frame numbers in `build_reveal()` (and `FRAME_END` for the hold length) and re-run the build. Every key sets its own easing (`SINE`, `CUBIC`, `QUART`, `BACK` for the overshoot), so the motion keeps its feel when you move it.

## Scene map

Everything in the logo is parented to `PAC_Logo_Root`. Move or scale that one empty to move the whole mark.

| Object | What drives it |
|---|---|
| `Letter_P`, `Letter_I`, `Letter_V`, `Letter_T` | Live text objects. Z location pushes them out of the wall. |
| `O_Ring` | Material `MAT_Ring_White`: animate its `Reveal` value (0 to 1) and `Edge_Glow` value |
| `Compass_Star` | Location, scale and rotation. Origin at its center. |
| `FX_Sparkle` | Child of the star. Its scale times the glint. |
| `FX_Star_Glow` | Additive halo. Material node `Glow_Strength`. |
| `Tagline` | Material `MAT_Gold_Tagline`: `Reveal` and `Edge_Glow` values, same as the ring |
| `CAM_Main` | 85 mm lens with a push-in. `CAM_Focus` is set up for depth of field if you want it. |
| `LGT_Key`, `LGT_Fill` | Light only the logo (light linking) |
| `LGT_Wall_Key`, `LGT_Wall_Pool` | Light only the wall. Their energy ramps up in the first 40 frames. |

## How the look is made

- **Navy wall**: a separate set of lights hits the wall only, so the navy stays deep and saturated while the letters stay true white. The wall's specular is almost zero so it doesn't pick up a grey haze.
- **Gold star**: each arm has a raised ridge. The world shows a bright upper-left light to reflections only, so one half of each arm catches light and the other falls off. Change `key_dir` in `build_world()` to move where the light hits.
- **Glow**: an additive card, not a light. A warm light on a navy wall mixes to olive green, so the glow is laid on top instead.
- **Draw-ons**: the ring and tagline are revealed by a mask inside their materials, with a thin gold emission line on the leading edge.
- **Color**: Standard view transform (not AgX) so white reads as pure white and gold stays rich, matching a flat brand logo.

## Font

The logo uses Marcellus, the closest free flared serif to the original. Marcellus draws the top of its capital P with a dip at the stem corner and a rise into the bowl, and curls the ends of the T bar up a little. That showed as a wave on top of the P.

`make_pivot_font.py` snaps those points onto the flat cap line taken from the I and saves the result as `PivotDisplay-Regular.ttf`. The fix lives in the font rather than the 3D geometry, so the letters stay editable text and Blender's outline thickening still works. Marcellus's license (SIL Open Font License, `fonts/OFL.txt`) does not allow a modified version to keep the Marcellus name, hence "Pivot Display".

If you have the original logo font file, drop it in `fonts/`, point `FONT_PATH` at it and re-run.

## Known gaps vs the reference

1. The font is a close stand-in, not the original (see above).
2. The reference wall has a brushed, diagonal texture and a stronger corner vignette. This one is smoother.
3. The reference star has a softer lens flare. This one uses a tighter four-point glint.
