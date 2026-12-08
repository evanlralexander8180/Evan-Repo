# PIVOT Athletic Consulting: 3D logo (Blender)

Still image first, motion graphic next. The whole scene is built by one script, so every look change is a number you can tweak and re-run.

![Render](renders/pivot_still_preview.jpg)

## Files

| File | What it is |
|---|---|
| `pivot_logo.blend` | The scene. Open it in Blender 5.0 or newer (built in 5.3). The font is packed inside. |
| `build_pivot_logo.py` | Rebuilds the scene from scratch. Every setting is at the top of the file. |
| `renders/pivot_still.png` | Final still, 1080 x 1080, 16-bit PNG, Cycles at 160 samples |
| `renders/compare_reference_vs_render.jpg` | Side by side with the 2D reference logo |
| `fonts/Marcellus-Regular.ttf` | Stand-in font (SIL Open Font License, see `fonts/OFL.txt`) |

## Rebuild or re-render

Run from this folder:

```bash
blender -b --factory-startup -P build_pivot_logo.py -- --save pivot_logo.blend --render renders/pivot_still.png
```

Flags: `--res 1080` (square size in px), `--samples 160`. A 720 px preview at 48 samples renders in about 20 seconds on 4 CPU cores. The final takes about 90 seconds.

In the Blender app: Scripting tab, open `build_pivot_logo.py`, press Run. It wipes the current scene and rebuilds it.

## Scene map (built for animation)

Everything in the logo is parented to `PAC_Logo_Root`. Move or scale that one empty to move the whole mark.

| Object | Animation use |
|---|---|
| `Letter_P`, `Letter_I`, `Letter_V`, `Letter_T` | Separate live text objects. Stagger them in one by one. |
| `O_Ring` | Its own curve. Animate Bevel > Start/End Mapping for a draw-on. |
| `Compass_Star` | Origin at its center. Spin on Z, or tumble in on X/Y. |
| `FX_Sparkle` | Child of the star. Hide or scale it to time the glint. |
| `FX_Star_Glow` | Additive halo. Keyframe the material node "Glow Strength (animate me)" to fade it. |
| `Tagline` | Sits flat on the wall, so camera moves give real parallax against PIVOT. |
| `CAM_Main` | 85 mm lens. `CAM_Focus` is already set as the focus target for a depth-of-field push-in. |
| `LGT_Key`, `LGT_Fill` | Light only the logo (light linking) |
| `LGT_Wall_Key`, `LGT_Wall_Pool` | Light only the wall. The navy is controlled here. |

Timeline is preset to 150 frames at 30 fps (5 seconds).

## How the look is made

- **Navy wall**: a separate set of lights hits the wall only, so the navy stays deep and saturated while the letters stay true white. The wall's specular is almost zero so it doesn't pick up a grey haze.
- **Gold star**: each arm has a raised ridge. The world shows a bright upper-left light to reflections only, so one half of each arm catches light and the other falls off. Change `key_dir` in `build_world()` to move where the light hits.
- **Glow**: an additive card, not a light. A warm light on a navy wall mixes to olive green, so the glow is laid on top instead.
- **Color**: Standard view transform (not AgX) so white reads as pure white and gold stays rich, matching a flat brand logo.

## Known gaps vs the reference

1. **Font is a stand-in.** Marcellus is the closest free flared serif. If you have the original logo font file, drop it in `fonts/`, point `FONT_PATH` at it and re-run.
2. The reference wall has a brushed, diagonal texture and a stronger corner vignette. This one is smoother.
3. The reference star has a softer lens flare. This one uses a tighter four-point glint.

## Next: motion

Decide the format before keyframing:

- **Square 1080 x 1080 or vertical 1080 x 1920** for Instagram and Reels
- **16:9 1920 x 1080** for YouTube, presentations and website hero sections

A 5-second reveal that fits the current scene: the star spins in (frames 1 to 40), the ring draws on around it (30 to 60), the letters stagger in from the wall (45 to 90), the glow and glint hit (90 to 100), the tagline fades up (100 to 120), then a slow camera push holds to frame 150.
