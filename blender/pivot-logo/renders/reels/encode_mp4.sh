#!/usr/bin/env bash
# Encodes the rendered frames into an Instagram-ready MP4 (H.264, yuv420p, 30 fps).
# If the sound design WAV exists (python3 make_reveal_audio.py), it is muxed
# in as AAC. A silent copy is written alongside for editing under music.
cd "$(dirname "$0")/../.." || exit 1
FRAMES=renders/reels/frames/pac_reveal_%04d.png
WAV=renders/reels/pivot_reveal_sfx.wav
VIDEO="-c:v libx264 -profile:v high -preset slow -crf 16 -pix_fmt yuv420p -movflags +faststart"

ffmpeg -y -framerate 30 -i "$FRAMES" $VIDEO renders/pivot_reveal_reels_1080x1920_silent.mp4
if [ -f "$WAV" ]; then
  ffmpeg -y -i renders/pivot_reveal_reels_1080x1920_silent.mp4 -i "$WAV" \
    -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -ar 48000 -shortest \
    -movflags +faststart renders/pivot_reveal_reels_1080x1920.mp4
else
  cp renders/pivot_reveal_reels_1080x1920_silent.mp4 renders/pivot_reveal_reels_1080x1920.mp4
fi
