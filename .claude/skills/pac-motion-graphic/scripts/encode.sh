#!/bin/bash
# Frames + mix -> the LinkedIn MP4 (H.264 high, BT.709 tagged, yuv420p, AAC 256k 48 kHz, faststart).
#   encode.sh FRAMES_DIR AUDIO_WAV OUT_MP4 [FPS=30] [START_NUMBER=0]
# FRAMES_DIR holds f_0000.png, f_0001.png ... (Blender's output). To splice a partial
# re-render, make a folder of symlinks: frames before the change from the old render,
# frames from the change on from the new one (see references/finish-and-deliver.md).
# CRF 16 keeps the dark gradients and glows clean; the file lands around 20-30 MB for 30-40 s.
set -euo pipefail
F="$1"; A="$2"; O="$3"; FPS="${4:-30}"; START="${5:-0}"
mkdir -p "$(dirname "$O")"
ffmpeg -y -loglevel error -framerate "$FPS" -start_number "$START" -i "$F/f_%04d.png" -i "$A" -map 0:v -map 1:a \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 16 -profile:v high \
  -level 4.1 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a aac -b:a 256k -ar 48000 -shortest \
  -movflags +faststart "$O"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,duration -show_entries format=size -of compact "$O"
