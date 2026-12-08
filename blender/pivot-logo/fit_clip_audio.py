"""
Fits the sound from the PAC logo clip to the Blender reveal.

The clip's sound has three beats: a ticking wind-up while its star spins,
a sharp click when the star stops (2.35 s), and an impact with a long swell
when the flare hits (2.78 s). The reveal locks at 1.5 s, so this lines the
click up with the lock. Everything else keeps the clip's own spacing: the
ticks stop about 0.75 s before the lock, as in the clip, and the impact
lands 0.43 s after it, as the letters start pushing out.

The clip's audio is 5.06 s and ends on a hard cut; after the shift it would
stop 1.25 s before the video does. So the ring-out after 4.0 s (clip time)
is stretched with Rubber Band (pitch unchanged) to fill the 2-second hold,
then faded to silence on the last frame so the Reel loops cleanly.

    python3 fit_clip_audio.py

Reads audio/pac_logo_clip_source.m4a (the clip's original AAC track) and
renders/reels/reveal_timing.json; writes renders/reels/pivot_reveal_audio.wav
(48 kHz, 24-bit stereo, same length as the video). Needs ffmpeg built with
librubberband, and numpy.
"""

import json
import os
import subprocess
import tempfile

import numpy as np

from make_reveal_audio import SR, measure_lufs, write_wav

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "audio", "pac_logo_clip_source.m4a")
TIMING = os.path.join(HERE, "renders", "reels", "reveal_timing.json")
OUT_WAV = os.path.join(HERE, "renders", "reels", "pivot_reveal_audio.wav")

CLICK_SEARCH = (2.25, 2.45)  # clip seconds: the click where the clip's star stops
TAIL_FROM = 4.0              # clip seconds: the ring-out is stretched from here
SOURCE_END_TRIM = 0.04       # drop the hard cut at the very end of the clip
CROSSFADE = 0.08
FADE_IN = 0.008
FADE_OUT = 0.5
TARGET_LUFS = -15.0
CEILING_DB = -1.0            # no limiting: the gain stops before peaks pass this


def decode(path, af=None):
    filters = "aresample=48000:resampler=soxr" + (f",{af}" if af else "")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-af", filters,
                          "-f", "f32le", "-ac", "2", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).T.astype(np.float64)


def onset(x, lo, hi):
    """First sample in [lo, hi] seconds that reaches 20% of the window's peak."""
    seg = np.abs(x[:, int(lo * SR):int(hi * SR)]).max(axis=0)
    return lo + np.argmax(seg >= 0.2 * seg.max()) / SR


def stretch(x, factor):
    """Time-stretch by factor (2.0 = twice as long) with Rubber Band, pitch unchanged."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "seg.wav")
        write_wav(path, x)
        return decode(path, f"rubberband=tempo={1 / factor:.6f}:transients=smooth:window=long")


def main():
    d = json.load(open(TIMING))
    fps = d["fps"]
    lock_t = (d["beats"]["lock"] - 1) / fps
    n = int(round(d["frame_end"] / fps * SR))

    src = decode(SOURCE)
    src_end = src.shape[1] / SR - SOURCE_END_TRIM
    click = onset(src, *CLICK_SEARCH)
    offset = click - lock_t
    print(f"[PAC] clip click at {click:.4f} s -> lock at {lock_t:.4f} s (clip starts {offset:.4f} s in)")

    out = np.zeros((2, n))
    # Head: the clip, shifted, up to where the ring-out starts
    join = int(round((TAIL_FROM - offset) * SR))
    head = src[:, int(round(offset * SR)):int(round(TAIL_FROM * SR))]
    out[:, :join] = head[:, :join]

    # Tail: the ring-out, stretched to reach the last frame, crossfaded in
    xf = int(CROSSFADE * SR)
    seg = src[:, int(round(TAIL_FROM * SR)) - xf:int(round(src_end * SR))]
    target = n - join + xf
    tail = stretch(seg, target / seg.shape[1])
    if tail.shape[1] < target:
        tail = np.pad(tail, ((0, 0), (0, target - tail.shape[1])))
    tail = tail[:, :target]
    ramp = np.sin(np.linspace(0, np.pi / 2, xf)) ** 2
    out[:, join - xf:join] = out[:, join - xf:join] * (1 - ramp) + tail[:, :xf] * ramp
    out[:, join:] = tail[:, xf:]
    print(f"[PAC] ring-out from {TAIL_FROM:.2f}-{src_end:.2f} s of the clip stretched "
          f"{target / seg.shape[1]:.2f}x to fill {(n - join) / SR:.2f} s")

    # Edges: no click at the start, a clean fade into the loop at the end
    fi, fo = int(FADE_IN * SR), int(FADE_OUT * SR)
    out[:, :fi] *= np.linspace(0, 1, fi)
    out[:, -fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2

    # Level: toward Instagram's loudness, but never past the peak ceiling
    with tempfile.TemporaryDirectory() as tmp:
        probe = os.path.join(tmp, "probe.wav")
        write_wav(probe, out)
        lufs, _ = measure_lufs(probe)
    peak = np.abs(out).max()
    gain = min(10 ** ((TARGET_LUFS - lufs) / 20), 10 ** (CEILING_DB / 20) / peak)
    out *= gain
    write_wav(OUT_WAV, out)
    lufs, peak_db = measure_lufs(OUT_WAV)
    print(f"[PAC] wrote {OUT_WAV}: {n / SR:.3f} s, {lufs:.1f} LUFS, peak {peak_db:.1f} dBFS")


if __name__ == "__main__":
    main()
