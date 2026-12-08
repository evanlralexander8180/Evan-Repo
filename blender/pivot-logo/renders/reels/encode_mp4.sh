#!/usr/bin/env bash
# Encodes the rendered frames into an Instagram-ready MP4 (H.264, yuv420p, 30 fps).
cd "$(dirname "$0")/../.." || exit 1
ffmpeg -y -framerate 30 -i renders/reels/frames/pac_reveal_%04d.png \
  -c:v libx264 -profile:v high -preset slow -crf 16 -pix_fmt yuv420p \
  -movflags +faststart renders/pivot_reveal_reels_1080x1920.mp4
