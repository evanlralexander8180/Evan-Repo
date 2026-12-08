#!/usr/bin/env bash
# Renders the Reels reveal to PNG frames. Safe to re-run: finished frames are skipped.
#
# The end of the clip is a still hold. Once the last keyframe has passed,
# nothing moves and Cycles uses the same noise seed every frame, so those
# frames come out identical. This renders the first static frame once and
# copies it through the hold, which saves about 25 minutes.
cd "$(dirname "$0")/../.." || exit 1
# An interrupted run leaves an empty placeholder for the frame it was on: clear it
mkdir -p renders/reels/frames
find renders/reels/frames -name "*.png" -size 0 -delete
blender -b pivot_reveal_reels.blend --python-expr "
import bpy, os, shutil
s = bpy.context.scene
s.render.use_overwrite = False
s.render.use_placeholder = True
out = os.path.abspath('renders/reels/frames')
s.render.filepath = os.path.join(out, 'pac_reveal_####')

last_key = s.frame_start
for act in bpy.data.actions:
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    last_key = max(last_key, max(kp.co.x for kp in fc.keyframe_points))
# One frame past the last key, motion blur sees no movement either
hold_start = int(last_key) + 1
frame_end = s.frame_end
static_hold = not s.cycles.use_animated_seed and hold_start < frame_end
if static_hold:
    s.frame_end = hold_start
print(f'[PAC] last keyframe {last_key:g}, rendering {s.frame_start}-{s.frame_end} of {frame_end}')
bpy.ops.render.render(animation=True)

if static_hold:
    src = os.path.join(out, f'pac_reveal_{hold_start:04d}.png')
    for f in range(hold_start + 1, frame_end + 1):
        dst = os.path.join(out, f'pac_reveal_{f:04d}.png')
        if not os.path.exists(dst) or os.path.getsize(dst) == 0:
            shutil.copyfile(src, dst)
    print(f'[PAC] copied frame {hold_start} through {frame_end} for the still hold')
"
