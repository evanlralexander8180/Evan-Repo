"""Build Evan's narration from the best retakes, place each phrase on its moment, mix it over the score.

    python3 audio/mix_voice.py VOICE_FILE AUDIO_DIR

VOICE_FILE is audio/source/vo-retakes.m4a: three passes of the script, read
back to back (pass A about 2-39 s, pass B 41-73 s, pass C 74-111 s). AUDIO_DIR
must hold music.wav and sfx.wav from build_audio.py. Writes voice.wav (the
cleaned, placed voice), mix_vo.wav (the final mix, -14 LUFS, under -1 dBTP) and
voice_cues.json. Needs numpy, scipy, pedalboard, pyloudnorm and soundfile. The
voice file is decoded with ffmpeg.

Every take of every line was transcribed (Whisper small.en), force-aligned
(PocketSphinx) and scored on transcription accuracy, level, how much the last
word trails off, pitch movement and mouth clicks. PICKS lists the winner for
each line and why. Phrases are cut in the silence around them and moved to the
frame where their picture lands. Nothing is stretched or pitch-shifted.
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
FPS = 30
DUR = 1020 / FPS
N = int(round(DUR * SR))

# (pieces in the source as (start, end) seconds, where the first piece lands in the video,
#  line, pass, why this take, why it lands there). Two pieces = a pause shortened.
PICKS = [
    ([(41.43, 43.90)], 0.50, "Fewer than 2% of college athletes go pro.", "B",
     "Clean read with the most lift; pass A trails off 10 dB on 'pro', pass C drops 'college'",
     "over the 2% stat"),
    ([(44.40, 47.20)], 4.25, "NIL handed the other 98% something better.", "B",
     "Clearest 'NIL handed' of the three", "right after 98% lands"),
    ([(81.14, 82.96)], 7.71, "Most treat that money like a trophy.", "C",
     "Only take with 'that money', and 'Most' can't be heard as 'You must'",
     "'trophy' starts as the coin lands on the pedestal (frame 266)"),
    ([(11.03, 12.92)], 9.63, "They spend it like a prize.", "A",
     "Only complete take (pass B flubs it, pass C stops at 'they spend it'); starts right on 'they' "
     "so no tail of 'trophy' leaks in",
     "under 'NIL money feels like a prize', clear of the crack so the break hits alone"),
    ([(85.40, 86.66), (86.88, 89.02)], 13.95, "It's fine on its own, but completely wrong if it's the only plan.", "C",
     "Only clean take with 'completely' (A flubs, B garbles 'on its own'); pause after 'own' "
     "trimmed from 0.48 to 0.26 s, which also removes a mouth click", "over the empty pedestal"),
    ([(89.95, 91.60), (91.82, 93.38)], 17.60, "You've got about a 5-year window while the spotlight is brightest.", "C",
     "Only take with 'about a five-year window'; pause after 'window' trimmed from 0.48 to 0.26 s",
     "'five' as the 5 settles and 'years' slides in"),
    ([(61.33, 63.95)], 20.97, "Think like a CEO and that money becomes input.", "B",
     "Fluent read that fits before CAPITAL; all three takes transcribe clean",
     "'input' starts as the coin hits and the word 'input.' glows (frame 690)"),
    ([(64.23, 68.00)], 23.70, "Capital to deploy and relationships that outlast the deal.", "B",
     "Only take with 'that outlast' (A says 'to outlast', C says 'outlasts'); kept as one piece",
     "'Capital' as CAPITAL lights, 'relationships' as the RELATIONSHIPS label lands (frame 770)"),
    ([(68.50, 72.86)], 27.76, "Your legacy starts on the field. What you build off of it is what lasts.", "B",
     "Most pitch movement of the three, with a beat before 'is what lasts'; kept as one piece",
     "'field' as the compass lands (frame 868), 'what lasts' as the end card tile pops"),
]
XFADE = 0.012  # seconds, where a trimmed pause is joined


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def polish(x):
    """Phone memo to broadcast-ish voice. This take sits close to the mic: less boom, a touch of presence."""
    x = sosfiltfilt(butter(4, 75, "high", fs=SR, output="sos"), x)
    eq = Pedalboard([
        PeakFilter(cutoff_frequency_hz=120, gain_db=-3.5, q=0.8),
        PeakFilter(cutoff_frequency_hz=240, gain_db=-1.5, q=1.0),
        PeakFilter(cutoff_frequency_hz=3400, gain_db=2.0, q=0.9),
        HighShelfFilter(cutoff_frequency_hz=8000, gain_db=-1.0),
    ])
    comp = Pedalboard([
        Compressor(threshold_db=-22, ratio=3.0, attack_ms=6, release_ms=90),
        Compressor(threshold_db=-12, ratio=6.0, attack_ms=2, release_ms=50),
        Limiter(threshold_db=-3.0, release_ms=60),
    ])
    y = eq(x.astype(np.float32)[None, :], SR)[0].astype(np.float64)
    return y, comp


def join(x, pieces):
    out = None
    xf = int(XFADE * SR)
    for s, e in pieces:
        seg = x[int(s * SR):int(e * SR)].copy()
        if out is None:
            out = seg
        else:
            ramp = np.linspace(0, 1, xf)
            out = np.concatenate([out[:-xf], out[-xf:] * (1 - ramp) + seg[:xf] * ramp, seg[xf:]])
    return out


def main():
    voice_path, audio_dir = sys.argv[1], sys.argv[2]
    meter = pyln.Meter(SR, block_size=0.2)
    x, comp = polish(load(voice_path))

    track = np.zeros(N)
    cues = []
    for pieces, dst, line, take, why_take, why_here in PICKS:
        seg = join(x, pieces)
        # every phrase to the same loudness before compression
        seg *= 10 ** ((-22 - meter.integrated_loudness(seg)) / 20)
        fi, fo = int(0.015 * SR), int(0.08 * SR)
        seg[:fi] *= np.linspace(0, 1, fi) ** 2
        seg[-fo:] *= np.linspace(1, 0, fo) ** 2
        i0 = int(dst * SR)
        assert not np.any(track[i0:i0 + len(seg)]), f"overlap at {line}"
        track[i0:i0 + len(seg)] += seg[:N - i0]
        cues.append({"line": line, "pass": take, "src": pieces, "at": dst, "end": round(dst + len(seg) / SR, 2),
                     "frame": round(dst * FPS), "why_take": why_take, "why_here": why_here})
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
