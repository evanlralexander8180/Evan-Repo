#!/bin/bash
# One-time tool setup for the PAC motion graphic pipeline. Safe to re-run: skips what is there.
#   Blender 5.3.0 (official build, checksum verified) -> /opt, linked to /usr/local/bin/blender
#   ffmpeg and the software OpenGL libraries Blender needs headless
#   Python: numpy scipy pedalboard pyloudnorm soundfile pillow sherpa-onnx pocketsphinx
#   Whisper small.en (int8, sherpa-onnx build) -> $PAC_MOTION_MODELS (default ~/.cache/pac-motion)
# Hosts it needs: download.blender.org, github.com (release assets), the apt and PyPI mirrors.
# huggingface.co is not needed (and is blocked in the cloud sandbox).
set -u
MODELS="${PAC_MOTION_MODELS:-$HOME/.cache/pac-motion}"
SUDO=""; [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null && SUDO="sudo"

need_apt=0
for b in ffmpeg xz; do command -v $b >/dev/null || need_apt=1; done
ldconfig -p 2>/dev/null | grep -q libEGL.so.1 || need_apt=1
if [ $need_apt = 1 ] && command -v apt-get >/dev/null; then
  $SUDO apt-get update -qq
  DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq ffmpeg xz-utils libgl1 libegl1 libegl-mesa0 \
    libgl1-mesa-dri libglx-mesa0 libx11-6 libxext6 libxfixes3 libxi6 libxrender1 libsm6 libxkbcommon0 >/dev/null
fi

V=5.3.0; T=blender-$V-linux-x64; U=https://download.blender.org/release/Blender5.3
if ! blender --version 2>/dev/null | grep -q "Blender 5.3"; then
  if [ ! -x /opt/$T/blender ]; then
    ( cd /tmp && curl -sSfLO $U/$T.tar.xz \
      && curl -sSfL $U/blender-$V.sha256 | grep linux-x64 | sha256sum -c - \
      && $SUDO tar -xJf $T.tar.xz -C /opt; rm -f /tmp/$T.tar.xz ) || echo "WARNING: Blender download failed (is download.blender.org allowed?)"
  fi
  if [ -x /opt/$T/blender ]; then
    $SUDO ln -sfn /opt/$T /opt/blender && $SUDO ln -sf /opt/blender/blender /usr/local/bin/blender
  fi
fi

python3 -c "import numpy, scipy, pedalboard, pyloudnorm, soundfile, PIL, sherpa_onnx, pocketsphinx" 2>/dev/null || \
  pip install -q numpy scipy pedalboard pyloudnorm soundfile pillow sherpa-onnx pocketsphinx 2>&1 | grep -v WARNING | tail -2

W="$MODELS/sherpa-onnx-whisper-small.en"
if [ ! -f "$W/small.en-encoder.int8.onnx" ]; then
  mkdir -p "$MODELS" && ( cd "$MODELS" \
    && curl -sSfL --max-time 1200 -o whisper.tar.bz2 \
       https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-small.en.tar.bz2 \
    && tar -xjf whisper.tar.bz2 sherpa-onnx-whisper-small.en/small.en-encoder.int8.onnx \
       sherpa-onnx-whisper-small.en/small.en-decoder.int8.onnx sherpa-onnx-whisper-small.en/small.en-tokens.txt \
    ; rm -f whisper.tar.bz2 ) || echo "WARNING: Whisper model download failed (is github.com allowed?)"
fi

echo "--- pac-motion tools"
blender --version 2>/dev/null | head -1 || echo "blender: MISSING"
ffmpeg -version 2>/dev/null | head -1 | cut -d' ' -f1-3 || echo "ffmpeg: MISSING"
python3 -c "import sherpa_onnx, pocketsphinx, pedalboard; print('python audio libs: ok')" 2>/dev/null || echo "python audio libs: MISSING"
[ -f "$W/small.en-encoder.int8.onnx" ] && echo "whisper small.en: $W" || echo "whisper small.en: MISSING"
