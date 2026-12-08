"""Clean Evan's voiceover, place each phrase on its moment, and mix it over the score.

    python3 audio/mix_voice.py VOICE_FILE AUDIO_DIR

AUDIO_DIR must hold music.wav and sfx.wav from build_audio.py. Writes voice.wav
(the cleaned, placed voice), mix_vo.wav (the final mix, -14 LUFS, -1 dBTP) and
voice_cues.json. Needs numpy, scipy, pedalboard, pyloudnorm, soundfile and
noisereduce. The voice file is decoded with ffmpeg.

The take runs 28.7 s against a 34 s cut, so it is not stretched. Each phrase is
cut in the silence around it and moved to the frame where its picture lands.
The words and their delivery are untouched.
"""
import json
import os
import subprocess
import sys

import noisereduce as nr
import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import Compressor, HighShelfFilter, Limiter, Pedalboard, PeakFilter
from scipy.signal import butter, resample_poly, sosfiltfilt

SR = 48000
FPS = 30
DUR = 1020 / FPS
N = int(round(DUR * SR))

# (source start, source end, where it lands in the video, line, why it lands there), seconds.
# Source times come from a forced alignment of the take (Recording 6). Cut starts skip the
# mouth clicks in the pauses at 7.25, 18.52 and 22.37.
PHRASES = [
    (1.48, 3.95, 0.55, "Fewer than 2% of college athletes go pro.", "over the 2% stat"),
    (4.30, 7.00, 4.30, "NIL handed the other 98% something better.", "right after 98% lands"),
    (7.29, 9.20, 7.71, "Most treat that money like a trophy.", "'trophy' starts as the coin lands on the pedestal (frame 266)"),
    (9.30, 11.75, 9.75, "The check clears and it feels like a finish line.", "under 'NIL money feels like a prize', ends as the coin cracks"),
    (12.25, 14.10, 12.40, "So they spend it like a prize.", "while the shoes, shades and night out fall away"),
    (15.50, 18.35, 20.43, "Think like a CEO and that money becomes input.", "'input' ends as the coin hits and 'input.' glows (frame 690)"),
    (18.56, 19.98, 23.46, "Capital to deploy.", "as CAPITAL lights (frame 708)"),
    (20.04, 21.95, 25.50, "Relationships that outlast the deal.", "right after the RELATIONSHIPS slab lands (frame 764)"),
    (22.39, 24.05, 27.94, "Your legacy starts on the field.", "'field' starts as the compass lands (frame 868)"),
    (24.22, 26.75, 29.95, "What you build off of it is what lasts.", "'what lasts' lands as the end card tile pops (frame 944)"),
]
# "the deal" trails off about 12 dB under the rest of the read: lift it (source seconds, dB)
SPOT_GAIN = [(21.38, 21.88, 9.0)]
NOISE_CLIP = (0.20, 1.45)  # room tone before the first word


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def clean(x):
    x = sosfiltfilt(butter(4, 75, "high", fs=SR, output="sos"), x)
    a, b = (int(t * SR) for t in NOISE_CLIP)
    x = nr.reduce_noise(y=x, sr=SR, y_noise=x[a:b], stationary=True, prop_decrease=0.75, n_fft=2048)
    for s, e, db in SPOT_GAIN:
        g = np.ones(len(x))
        i0, i1, r = int(s * SR), int(e * SR), int(0.04 * SR)
        g[i0:i1] = 10 ** (db / 20)
        g[i0 - r:i0] = np.linspace(1, 10 ** (db / 20), r)
        g[i1:i1 + r] = np.linspace(10 ** (db / 20), 1, r)
        x = x * g
    return x


def polish(x):
    """Phone-memo voice to broadcast-ish voice: less boom, more presence, even level."""
    eq = Pedalboard([
        PeakFilter(cutoff_frequency_hz=240, gain_db=-2.5, q=1.0),
        PeakFilter(cutoff_frequency_hz=3400, gain_db=3.0, q=0.9),
        HighShelfFilter(cutoff_frequency_hz=7500, gain_db=2.0),
    ])
    comp = Pedalboard([
        Compressor(threshold_db=-22, ratio=3.0, attack_ms=6, release_ms=90),
        Compressor(threshold_db=-12, ratio=6.0, attack_ms=2, release_ms=50),
        Limiter(threshold_db=-3.0, release_ms=60),
    ])
    y = eq(x.astype(np.float32)[None, :], SR)[0].astype(np.float64)
    return y, comp


def main():
    voice_path, audio_dir = sys.argv[1], sys.argv[2]
    meter = pyln.Meter(SR, block_size=0.2)
    x = clean(load(voice_path))
    x, comp = polish(x)

    track = np.zeros(N)
    cues = []
    for s, e, dst, line, why in PHRASES:
        seg = x[int(s * SR):int(e * SR)].copy()
        # every phrase to the same loudness before compression
        seg *= 10 ** ((-22 - meter.integrated_loudness(seg)) / 20)
        fi, fo = int(0.03 * SR), int(0.08 * SR)
        seg[:fi] *= np.linspace(0, 1, fi) ** 2
        seg[-fo:] *= np.linspace(1, 0, fo) ** 2
        i0 = int(dst * SR)
        track[i0:i0 + len(seg)] += seg[:N - i0]
        cues.append({"line": line, "src": [s, e], "at": dst, "frame": round(dst * FPS), "why": why})
    track = comp(track.astype(np.float32)[None, :], SR)[0].astype(np.float64)
    track *= 10 ** ((-17 - meter.integrated_loudness(track)) / 20)

    music, _ = sf.read(os.path.join(audio_dir, "music.wav"))
    sfx, _ = sf.read(os.path.join(audio_dir, "sfx.wav"))
    music, sfx = music.T, sfx.T

    # Ducking: music down 10 dB and effects down 6 dB under the voice. It looks ahead 150 ms,
    # holds through breaths shorter than 0.9 s, ducks in 120 ms and recovers over about 0.6 s.
    CR = 1000  # control rate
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
    smooth = np.interp(np.arange(N) / SR, np.arange(len(smooth)) / CR, smooth)
    duck_m = 10 ** (-10 * smooth / 20)
    duck_s = 10 ** (-6 * smooth / 20)

    voice_st = np.vstack([track, track])
    mix = music * duck_m + sfx * duck_s + voice_st
    mix *= 10 ** ((-14 - meter.integrated_loudness(mix.T)) / 20)
    mix = Pedalboard([Limiter(threshold_db=-1.6, release_ms=80)])(mix.astype(np.float32), SR).astype(np.float64)
    mix *= 10 ** ((-14 - meter.integrated_loudness(mix.T)) / 20)
    # true peak (4x oversampled) at or under -1.2 dBTP so the AAC encode stays under -1
    tp = np.max(np.abs(resample_poly(mix, 4, 1, axis=1)))
    if tp > 10 ** (-1.2 / 20):
        mix *= 10 ** (-1.2 / 20) / tp

    sf.write(os.path.join(audio_dir, "voice.wav"), track.astype(np.float32), SR, subtype="PCM_24")
    sf.write(os.path.join(audio_dir, "mix_vo.wav"), mix.T.astype(np.float32), SR, subtype="PCM_24")
    with open(os.path.join(audio_dir, "voice_cues.json"), "w") as fh:
        json.dump(cues, fh, indent=1)
    print("mix LUFS", round(meter.integrated_loudness(mix.T), 2), "peak dBFS", round(20 * np.log10(np.max(np.abs(mix))), 2))


if __name__ == "__main__":
    main()
