# PIVOT Athletic Consulting: 3D logo (Blender)

A square still and a 5.5-second vertical reveal for Instagram Reels, with the sound from the PAC logo clip fitted to the lock. The whole scene is built by one script, so every look or timing change is a number you can tweak and re-run.

![Render](renders/pivot_still_preview.jpg)

## Files

| File | What it is |
|---|---|
| `renders/pivot_reveal_reels_1080x1920.mp4` | The Reels reveal with sound: 1080 x 1920, 30 fps, 5.47 seconds (164 frames), H.264 + AAC |
| `renders/pivot_reveal_reels_1080x1920_silent.mp4` | Same video with no sound, for cutting under your own music |
| `renders/reels/pivot_reveal_audio.wav` | The sound used in the MP4: the PAC logo clip's audio fitted to the reveal. 48 kHz, 24-bit stereo, same length as the video. |
| `renders/reels/pivot_reveal_sfx.wav` | Alternate sound: a synthesized design built from the motion (see "Sound" below) |
| `audio/pac_logo_clip_source.m4a` | The original audio track of the PAC logo clip (AAC, untouched) |
| `renders/pivot_still.png` | Square still, 1080 x 1080, 16-bit PNG |
| `pivot_reveal_reels.blend` | The animated Reels scene. Open in Blender 5.0 or newer (built in 5.3). |
| `pivot_logo.blend` | The square still scene |
| `build_pivot_logo.py` | Rebuilds either scene from scratch. Every setting is at the top of the file. |
| `make_pivot_font.py` | Builds the patched font (see "Font" below) |
| `fit_clip_audio.py` | Fits the clip's audio to the reveal (ffmpeg with Rubber Band, numpy) |
| `make_reveal_audio.py` | Builds the alternate synthesized sound from the animation timing (numpy only) |
| `renders/reels/reveal_timing.json` | The animation curves and beat frames the sound scripts read, written by the build |
| `renders/reels/render_frames.sh` | Renders the Reels frames. Safe to re-run: finished frames are skipped. |
| `renders/reels/encode_mp4.sh` | Turns the frames into the MP4s and adds the sound |
| `fonts/PivotDisplay-Regular.ttf` | The font the logo uses: Marcellus with a flat P and T top |

Both .blend files pack the font inside, so they open on any machine.

## Rebuild or re-render

Run these from this folder.

Square still (about 90 seconds on 4 CPU cores):

```bash
blender -b --factory-startup -P build_pivot_logo.py -- --save pivot_logo.blend --render renders/pivot_still.png
```

Reels scene, then frames (about 50 seconds a frame on 4 CPU cores, about 1 hour 50 minutes), then the sound and the MP4:

```bash
blender -b --factory-startup -P build_pivot_logo.py -- --format reels --animate --save pivot_reveal_reels.blend --timing renders/reels/reveal_timing.json
```

```bash
rm -f renders/reels/frames/*.png
```

```bash
renders/reels/render_frames.sh
```

```bash
python3 fit_clip_audio.py
```

```bash
renders/reels/encode_mp4.sh
```

Useful flags for `build_pivot_logo.py`: `--samples N`, `--percent 25` (fast low-res preview), `--frame 90 --render test.png` (one frame), `--frames 1-40` with `--render-anim DIR` (part of the clip).

In the Blender app: Scripting tab, open `build_pivot_logo.py`, set `DEFAULTS` at the top, press Run. It wipes the current scene and rebuilds it.

## The reveal (30 fps, 164 frames)

One continuous move into a hard lock, then everything builds out from the O. No overshoots or wobbles.

| Frames | Time | Beat | Sound (from the clip) |
|---|---|---|---|
| 1 to 12 | 0.0 s | The star appears at frame center, spinning fast and tilted back like a coin. The wall lights up from 25%. | Ticking wind-up |
| 8 to 40 | 0.25 s | It glides into the O, shrinks to logo size and lays flat while the spin winds down. | Ticks stop at 0.75 s; low hum while the star slows |
| 40 to 46 | 1.3 s | In place, still turning slowly. | Hum |
| **46** | **1.5 s** | **Lock: the star stops dead on north. Halo flash, glint, a 4% pop in scale.** | **The click** |
| 48 to 59 | 1.57 s | The O splits open: two diagonal blades ease apart from the star and open it evenly. | Near silence, then the impact at 1.93 s |
| 59 to 77 | 1.93 s | On the impact the same blades leave the O and sweep out through the letters, left and right at once, so the whole word lands together. The left blade has further to go, so it speeds up in the gap before the V and both sides finish on the same frame. | The impact, then the swell under the word, peaking around 2.8 s |
| 84 to 104 | 2.77 s | The tagline wipes on left to right with a gold leading edge. | Swell starts to decay |
| 104 to 128 | 3.43 s | The camera eases to rest on the full logo. | Ring-out (stretched from the clip's tail) |
| 128 to 164 | 4.23 s | Still hold. The full logo reads for 2 seconds (frames 104 to 164) before the Reel loops. | Ring-out fades to silence on the last frame |

The spin is baked as one key per frame so the speed curve is exact: it falls from 30 to 4.5 degrees a frame and then stops dead, which is what makes the lock read as a lock instead of a soft landing. Change `SPIN_START_SPEED`, `SPIN_LOCK_SPEED` and `LOCK_FRAME` at the top of the builder; keep the start speed under 45 or the 8-point star starts to look like it spins backwards.

The logo sits 4% above center. That keeps it clear of the Reels caption and buttons at the bottom of the screen and the action icons on the right.

The still hold renders once: `render_frames.sh` finds the last keyframe, renders one frame past it and copies that frame through the end of the clip, since nothing moves and the noise pattern is the same every frame. The frames folder is not cleared for you (finished frames are skipped), so delete old frames after any timing change.

To change timing, edit the beat constants at the top of `build_pivot_logo.py` (`STAR_ARRIVE`, `LOCK_FRAME`, `SWIPE_START`, `SWIPE_HIT`, `SWIPE_END`, `SWIPE_SLANT`, `TAGLINE_DONE`) and re-run the build with `--timing`, then `fit_clip_audio.py`. The click follows `LOCK_FRAME` on its own.

## Sound

The MP4 uses the audio from the PAC logo clip. In that clip the click is the star stopping (2.35 s) and the impact is the flare (2.78 s). `fit_clip_audio.py` finds the click and slides the audio so it lands on the lock at 1.5 s, which keeps the clip's own spacing: the ticks stop about 0.75 s before the lock and the impact lands 0.43 s after it, right as PIVOT swipes open. After the shift the clip's audio would end 1.25 s before the video, so its ring-out (from 4.0 s in the clip) is time-stretched about 2.2x with Rubber Band, pitch unchanged, to carry the hold, then faded to silence on the last frame. It is levelled to about -16 LUFS with peaks at -1 dBFS and no limiting, so the clip's transients stay intact.

### Alternate: synthesized sound

`make_reveal_audio.py` synthesizes every sound from the exported animation curves, so nothing drifts out of sync: the ratchet ticks land on the star's actual 30-degree steps and the lock lands on frame 46 to the sample. Levels for each layer are in `MIX` at the top of the file. It is mastered to about -15 LUFS with peaks under -1 dBFS; Instagram plays Reels at about -14 LUFS.

To use it instead, run `make_reveal_audio.py`, then `renders/reels/encode_mp4.sh renders/reels/pivot_reveal_sfx.wav`. To put music under either, use the silent MP4 in your editor and put the music hit at 1.5 s.

## Scene map

Everything in the logo is parented to `PAC_Logo_Root`. Move or scale that one empty to move the whole mark.

| Object | What drives it |
|---|---|
| `Letter_P`, `Letter_I`, `Letter_V`, `Letter_T` | Live text objects. They share `MAT_Letter_White` with the O and wait behind the wall until the split starts. |
| `O_Ring` | Shares `MAT_Letter_White`. Its `Reveal` value (0 to 1) drives the split for the whole word: the O is open at 0.3, P and T land at 1. `Edge_Glow` is the blade's gold edge. The split is measured from the O's center, so it follows the logo if you move it. |
| `Compass_Star` | Location, scale and rotation. Origin at its center. |
| `FX_Sparkle` | Child of the star. Its scale times the glint. |
| `FX_Star_Glow` | Additive halo. Material node `Glow_Strength`. |
| `Tagline` | Material `MAT_Gold_Tagline`: `Reveal` and `Edge_Glow` values, same as the ring |
| `CAM_Main` | 85 mm lens with a push-in. `CAM_Focus` is set up for depth of field if you want it. |
| `LGT_Key`, `LGT_Fill` | Light only the logo (light linking) |
| `LGT_Wall_Key`, `LGT_Wall_Pool` | Light only the wall. Their energy ramps up until the lock. |
| `LGT_Star_Ridge` | Lights only the star (light linking), for the bright line down each arm's ridge |

## How the look is made

- **Navy wall**: a separate set of lights hits the wall only, so the navy stays deep and saturated while the letters stay true white. The wall's specular is almost zero so it doesn't pick up a grey haze.
- **Gold star**: brushed champagne gold (`STAR_GOLD`) with fine streaks running out along each arm. Each arm is a ridge with facets tilted 40 degrees, so one side catches the upper-left studio light and the other falls to bronze. The ridges are rounded and the valleys left sharp, and a small light that only the star sees (`LGT_Star_Ridge`) catches just the ridges, which draws a crisp line down every arm. The studio reflection peaks at about 1.6 so gold highlights stay champagne instead of clipping to flat yellow. Change `key_dir` in `build_world()` to move where the light hits.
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
