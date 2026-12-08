#!/usr/bin/env bash
# Encodes the rendered frames into an Instagram-ready MP4 (H.264, yuv420p, 30 fps)
# and muxes in the sound as AAC. A silent copy is written alongside for
# editing under music.
#
# Sound: the PAC logo clip's audio fitted to the lock (python3 fit_clip_audio.py).
# Falls back to the synthesized design (python3 make_reveal_audio.py), or pass
# a WAV path as the first argument to use something else.
cd "$(dirname "$0")/../.." || exit 1
FRAMES=renders/reels/frames/pac_reveal_%04d.png
WAV=${1:-renders/reels/pivot_reveal_audio.wav}
[ -f "$WAV" ] || WAV=renders/reels/pivot_reveal_sfx.wav
VIDEO="-c:v libx264 -profile:v high -preset slow -crf 16 -pix_fmt yuv420p -movflags +faststart"

ffmpeg -y -framerate 30 -i "$FRAMES" $VIDEO renders/pivot_reveal_reels_1080x1920_silent.mp4
if [ -f "$WAV" ]; then
  ffmpeg -y -i renders/pivot_reveal_reels_1080x1920_silent.mp4 -i "$WAV" \
    -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -ar 48000 -shortest \
    -movflags +faststart renders/pivot_reveal_reels_1080x1920.mp4
else
  cp renders/pivot_reveal_reels_1080x1920_silent.mp4 renders/pivot_reveal_reels_1080x1920.mp4
fi
