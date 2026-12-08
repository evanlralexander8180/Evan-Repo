#!/usr/bin/env bash
# Renders the Reels reveal to PNG frames. Safe to re-run: finished frames are skipped.
cd "$(dirname "$0")/../.." || exit 1
blender -b pivot_reveal_reels.blend --python-expr "
import bpy, os
s = bpy.context.scene
s.render.use_overwrite = False
s.render.use_placeholder = True
s.render.filepath = os.path.abspath('renders/reels/frames/pac_reveal_####')
bpy.ops.render.render(animation=True)
"
