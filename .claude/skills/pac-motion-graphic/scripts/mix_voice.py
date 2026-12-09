"""Cut the chosen voiceover takes, clean them, place each on its frame, duck the score, master.

    python3 mix_voice.py PICKS_JSON AUDIO_DIR

PICKS_JSON (usually audio/vo-picks.json) lists, for each narration line, the
piece(s) of the recording to use and the second it lands in the video. Paths in
it are relative to the JSON file. AUDIO_DIR must hold music.wav and sfx.wav from
build_audio.py. Writes voice.wav (cleaned, placed voice), mix_vo.wav (final mix,
-14 LUFS, true peak under -1.2 dBTP) and voice_cues.json.

    {
      "source": "source/vo-retakes.m4a",
      "frames": 1020, "fps": 30,
      "picks": [
        {"pieces": [[41.43, 43.90]], "at": 0.50, "line": "Fewer than 2% of college athletes go pro.",
         "take": "B", "why_take": "most lift, C drops 'college'", "why_here": "over the 2% stat"},
        {"pieces": [[85.40, 86.66], [86.88, 89.02]], "at": 13.95, "line": "...", "take": "C",
         "why_take": "two pieces = a long pause shortened", "why_here": "over the empty pedestal"}
      ]
    }

Optional keys (defaults shown): "highpass": 75, "eq": [[120, -3.5, 0.8], [240, -1.5, 1.0], [3400, 2.0, 0.9]]
(peaking filters as [Hz, dB, Q]), "high_shelf": [8000, -1.0], "phrase_lufs": -22, "voice_lufs": -17,
"mix_lufs": -14, "duck_music_db": -10, "duck_sfx_db": -6, "tp_ceiling": -1.2, "xfade": 0.012,
"fade_in": 0.015, "fade_out": 0.08.

Start each piece in the silence before the first word and end it in the silence
after the last (vo_takes.py gives word times). A mouth click right at a cut start
is the usual cause of a true-peak overshoot: move the cut past it. Nothing is
stretched or pitch-shifted. Needs numpy, scipy, pedalboard, pyloudnorm,
soundfile and ffmpeg.
"""
import json
import os
import subprocess
import sys

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import Compressor, HighShelfFilter, Limiter, Pedalboard, PeakFilter
from scipy.signal import butter, resample_poly, sosfiltfilt

SR = 48000


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def polish(x, cfg):
    """Phone memo to broadcast-ish voice: rumble cut and EQ now, compression after placement."""
    x = sosfiltfilt(butter(4, cfg.get("highpass", 75), "high", fs=SR, output="sos"), x)
    bands = cfg.get("eq", [[120, -3.5, 0.8], [240, -1.5, 1.0], [3400, 2.0, 0.9]])
    hs = cfg.get("high_shelf", [8000, -1.0])
    eq = Pedalboard([PeakFilter(cutoff_frequency_hz=f, gain_db=g, q=q) for f, g, q in bands]
                    + ([HighShelfFilter(cutoff_frequency_hz=hs[0], gain_db=hs[1])] if hs else []))
    comp = Pedalboard([
        Compressor(threshold_db=-22, ratio=3.0, attack_ms=6, release_ms=90),
        Compressor(threshold_db=-12, ratio=6.0, attack_ms=2, release_ms=50),
        Limiter(threshold_db=-3.0, release_ms=60),
    ])
    y = eq(x.astype(np.float32)[None, :], SR)[0].astype(np.float64)
    return y, comp


def join(x, pieces, xfade):
    out = None
    xf = int(xfade * SR)
    for s, e in pieces:
        seg = x[int(s * SR):int(e * SR)].copy()
        if out is None:
            out = seg
        else:
            ramp = np.linspace(0, 1, xf)
            out = np.concatenate([out[:-xf], out[-xf:] * (1 - ramp) + seg[:xf] * ramp, seg[xf:]])
    return out


def duck_curve(track, n):
    """0..1 curve that rises under the voice. Looks ahead 150 ms, holds through breaths
    under 0.9 s (so the bed doesn't pump between phrases), ducks in 120 ms, recovers over ~0.6 s."""
    CR = 1000
    env = np.abs(track)
    w = int(0.05 * SR)
    env = np.convolve(env, np.ones(w) / w, "same")[:: SR // CR]
    active = (env > 10 ** (-45 / 20)).astype(float)
    on = np.where(active > 0)[0]
    for a, b in zip(on[:-1], on[1:]):
        if 1 < b - a < int(0.9 * CR):
            active[a:b] = 1.0
    look = int(0.15 * CR)
    active = np.concatenate([active[look:], np.zeros(look)])
    smooth = np.zeros_like(active)
    g = 0.0
    att, rel = np.exp(-1 / (0.12 * CR / 3)), np.exp(-1 / (0.6 * CR / 3))
    for i, a in enumerate(active):
        c = att if a > g else rel
        g = a + (g - a) * c
        smooth[i] = g
    return np.interp(np.arange(n) / SR, np.arange(len(smooth)) / CR, smooth)


def main():
    picks_path, audio_dir = sys.argv[1], sys.argv[2]
    cfg = json.load(open(picks_path))
    fps = cfg.get("fps", 30)
    n = int(round(cfg["frames"] / fps * SR))
    src = os.path.join(os.path.dirname(os.path.abspath(picks_path)), cfg["source"])
    meter = pyln.Meter(SR, block_size=0.2)
    x, comp = polish(load(src), cfg)

    track = np.zeros(n)
    cues = []
    fi, fo = int(cfg.get("fade_in", 0.015) * SR), int(cfg.get("fade_out", 0.08) * SR)
    for p in cfg["picks"]:
        seg = join(x, p["pieces"], cfg.get("xfade", 0.012))
        # every phrase to the same loudness before compression
        seg *= 10 ** ((cfg.get("phrase_lufs", -22) - meter.integrated_loudness(seg)) / 20)
        seg[:fi] *= np.linspace(0, 1, fi) ** 2
        seg[-fo:] *= np.linspace(1, 0, fo) ** 2
        i0 = int(p["at"] * SR)
        if np.any(track[i0:i0 + len(seg)]):
            sys.exit(f"overlap: '{p['line']}' at {p['at']} s runs into the line before it. Move it later.")
        if i0 + len(seg) > n:
            sys.exit(f"'{p['line']}' runs past the end of the video. Move it earlier or trim a pause.")
        track[i0:i0 + len(seg)] += seg
        cues.append({"line": p["line"], "pass": p.get("take"), "src": p["pieces"], "at": p["at"],
                     "end": round(p["at"] + len(seg) / SR, 2), "frame": round(p["at"] * fps),
                     "why_take": p.get("why_take"), "why_here": p.get("why_here")})
    track = comp(track.astype(np.float32)[None, :], SR)[0].astype(np.float64)
    track *= 10 ** ((cfg.get("voice_lufs", -17) - meter.integrated_loudness(track)) / 20)

    music, _ = sf.read(os.path.join(audio_dir, "music.wav"))
    sfx, _ = sf.read(os.path.join(audio_dir, "sfx.wav"))
    music, sfx = music.T[:, :n], sfx.T[:, :n]

    smooth = duck_curve(track, n)
    duck_m = 10 ** (cfg.get("duck_music_db", -10) * smooth / 20)
    duck_s = 10 ** (cfg.get("duck_sfx_db", -6) * smooth / 20)

    target = cfg.get("mix_lufs", -14)
    mix = music * duck_m + sfx * duck_s + np.vstack([track, track])
    mix *= 10 ** ((target - meter.integrated_loudness(mix.T)) / 20)
    mix = Pedalboard([Limiter(threshold_db=-1.6, release_ms=80)])(mix.astype(np.float32), SR).astype(np.float64)
    mix *= 10 ** ((target - meter.integrated_loudness(mix.T)) / 20)
    # true peak (4x oversampled) at or under the ceiling so the AAC encode stays under -1 dBTP
    ceil = 10 ** (cfg.get("tp_ceiling", -1.2) / 20)
    tp = np.max(np.abs(resample_poly(mix, 4, 1, axis=1)))
    if tp > ceil:
        mix *= ceil / tp

    sf.write(os.path.join(audio_dir, "voice.wav"), track.astype(np.float32), SR, subtype="PCM_24")
    sf.write(os.path.join(audio_dir, "mix_vo.wav"), mix.T.astype(np.float32), SR, subtype="PCM_24")
    with open(os.path.join(audio_dir, "voice_cues.json"), "w") as fh:
        json.dump(cues, fh, indent=1)
    print("mix LUFS", round(meter.integrated_loudness(mix.T), 2), "peak dBFS", round(20 * np.log10(np.max(np.abs(mix))), 2))
    for c in cues:
        print(f"  {c['at']:6.2f}-{c['end']:6.2f}  f{c['frame']:<5} {c['pass'] or '-'}  {c['line']}")


if __name__ == "__main__":
    main()
