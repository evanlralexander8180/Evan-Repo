# Blender scene: build.py, test stills, render

Read this for phase 3. The template is `templates/build.py` (copied into the project as `blender/build.py`). The full worked example is `motion/nil-other-98/blender/build.py` (9 scenes, coin, pedestal, dot field, timeline curve, slab stack): lift pieces from it.

## How the scene is built

- **The whole scene is code.** `blender -b --factory-startup -noaudio --python blender/build.py -- /tmp/<slug>/scene.blend` builds it from nothing and saves a .blend with fonts and images packed. Never hand-edit the .blend: change build.py and rebuild (about 25 s).
- **Storyboard pixels.** Every position is given in storyboard pixels (1080 x 1350, origin top-left) through `W(station, x_px, y_px)`. 108 px = 1 Blender unit. The camera sits about 20 units back, so what the storyboard shows is what renders.
- **Stations.** Each idea lives at a station `St(x, z)` 16 units apart on x (A, B, C, D) plus E above D for the end card. One camera rig flies between them with a 30-frame CUBIC EASE_IN_OUT move and a small dolly pull-back in the middle of the move. Slow tilt, yaw and distance drift keep every hold alive.
- **TIMELINE block at the top.** All frame numbers come from named constants (`T_HOOK_OUT`, `T_LEGACY`, `F_END`). Keep the same names in `audio/build_audio.py`.
- **Object color drives the materials.** Alpha (`color[3]`) fades things in and out; red (`color[0]`) boosts glow on gold and emissive materials. Use `fade(ob, [(frame, value), ...])` and `key(ob, "color", [...], 0)`.

## Helpers you will use

| Helper | Does |
|---|---|
| `key(idb, path, [(frame, value, interp, easing), ...], index)` | Keyframes with interpolation per segment (Blender 5.3 channelbag aware) |
| `words(st, x, y, text, font, size, mat, gold=(...))` | A line of text as one object per word, gold on chosen words |
| `chars(st, x, y, text, "doto", 34)` | Letter by letter (eyebrows), for `flicker_on` / `flicker_off` |
| `big(st, x, y, "98%", 250)` | A big glyph run pivoted at its center, for flips and pops |
| `mk_text(...)` | A single text object (source lines, URL) |
| `rise`, `leave`, `flicker_on`, `flicker_off`, `tumble_off`, `fade` | The motion vocabulary: text rises in with a tilt, leaves upward, eyebrows flicker |
| `mesh_obj`, `prism`, `box`, `cylinder`, `torus`, `sphere`, `rounded_rect`, `bevel` | Geometry |
| `glow_plane`, `light(...)`, `shake(t, amp)` | Halos, lights (AREA key per station), camera shake on impacts |

Fonts: `o400 o600 o700 o900` (Outfit), `doto`, `mono`. Materials (`MAT[...]`): white, muted, soft, champ, gold (gradient), goldsolid, goldemit, halo, halo_champ, flashline, sparkle, metal, metal_dark, metal_coin, navy, navy_ped, navy_tile, inner (compass glow), dot, backdrop.

## Brand rules in 3D

- Navy backdrop with the gold dot grid, gold bokeh motes in front, bloom in the compositor. No other colors.
- Gold is for the words and objects that carry meaning. White for headlines, muted grey-blue for secondary lines.
- The compass is the 8-point rose (long cardinal star, shorter darker intercardinal star, ring) as shipped in The Other 98%. Evan has not yet decided whether the end-card tile should keep the 8-point rose or go back to the 4-point mark; check before shipping and update this line once Evan decides.
- End every video with the legacy line, the compass landing and the end card (PIVOT ATHLETIC CONSULTING, pivotpac.com).

## Test stills before the full render

1. Build the .blend.
2. Render 4 full-size stills at the moments that matter (the hook, the busiest scene, the compass landing, the end card): `blender -b scene.blend -f 60,266,868,990`. Frames land in `/tmp/<slug>/frames/`.
3. Look at every still yourself (Read the PNG) for clipped text, text off the 4:5 safe area, motes over text, dark or blown-out areas.
4. Send Evan a contact sheet of the stills and wait for a yes before the full render.

## Full render

- Cycles on CPU, 14 samples, adaptive, OpenImageDenoise, motion blur 0.5, bloom. Do not switch to EEVEE: with no graphics card it is the slow engine here (about 40 s per frame against Cycles' 4 to 8 s).
- Budget about 6 s per frame: 1020 frames is about 1.5 to 1.7 hours. Say the estimate before starting.
- Run it in the background so the session stays responsive, and do the audio while it renders:
  `nohup blender -b /tmp/<slug>/scene.blend -a > /tmp/<slug>/render.log 2>&1 &`
  Check progress with `ls /tmp/<slug>/frames | wc -l`, and Monitor the log if a wait is needed.
- Frames live in `/tmp` or the scratchpad, never in the repo (1020 PNGs is about 1.5 GB).

## Changing something after the render

Re-render only what changed, then splice:

1. Edit build.py, rebuild the .blend to a new folder (`/tmp/<slug>/render2/scene.blend`).
2. Find the first frame the change can affect, and render from there: `blender -b render2/scene.blend -s 644 -e 1019 -a`.
3. Prove the frames just before the change still match the old render (compare a few with PIL: a max difference of a few levels is noise).
4. Make a `final/` folder of symlinks (old frames before, new frames from the change on) and encode from it.

The compass change on The Other 98% took 376 frames this way instead of 1020.

## Blender 5.3 notes

- Animation curves live in channelbags: `key()` handles it through `action_get_channelbag_for_slot`.
- The compositor is a node group: `S.compositing_node_group = ng`, and Glare settings are input sockets (`gl.inputs["Type"]`).
- Text objects are curves: set `align_x`, `space_character`, `extrude`, `bevel_depth` on `ob.data`.
- The visibility pass at the end hides fully faded objects from the render. It saves a lot of render time with many text objects; keep it.
- Mote cleanup removes bokeh motes that drift over text zones; add a zone for every scene with dense text.

## Thumbnail

Pick the frame where the hook stat is fully lit (frame 218 on The Other 98%), save it as `export/<slug>-thumbnail.png`. LinkedIn shows it before play.
