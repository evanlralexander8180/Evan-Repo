"""Score and sound design for The 1099 Tax Bill.

    python3 audio/build_audio.py OUT_DIR

Writes music.wav (bed), sfx.wav (hits), mix.wav (both, -16 LUFS) and cues.json
to OUT_DIR, plus the stems for a voice edit done outside this pipeline:
music_stem.wav and sfx_stem.wav (each at the gain it has inside mix.wav) and
bed_for_vo.wav (the same mix with the music 8 dB lower, for laying a voice on
top without ducking). Every cue sits on the frame where its visual hit lands in
blender/build.py, so keep TIMELINE below in step with the one there.

Key: A minor, home on C major. One chord per scene: a quiet Am(add9) under the
hook, Fmaj7 under the 1099, darker Dm7 and Bb/D under the stack and the states,
opening up to F(add9) then G for Protect, and resolving to Cmaj9 as the compass
lands, held through the end card. The music is notched hard in the 1.5 to 4 kHz
voice band because the narration is laid in separately with no ducking.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio_kit as K  # noqa: E402
from audio_kit import (bell, blip, camera_move, chord, clank, crackle, cue, drone, fr, hz, pan_glide,  # noqa: E402
                       place, pluck, shimmer, sub, thump, whoosh)

# TIMELINE: copy of the one in blender/build.py
T_STAT = 48
T_DROP = 52
T_CRACK = 84
T_MOVE_1 = 122
T_ZERO = 206
T_MOVE_2A = 242
T_SLAB_1 = 302
T_SLAB_2 = 352
T_MOVE_3 = 392
T_TILE = 432
T_JAN = 474
T_NEXT = 490
T_MOVE_4 = 512
T_CARD = 560
T_MOVE_5 = 632
T_SCAN = 676
T_COIN = 692
T_PILL = 748
T_MOVE_6 = 784
T_LEGACY = 795
T_CTA = T_LEGACY + 150
F_END = T_LEGACY + 240  # 1035 frames, 34.5 s

K.setup(frames=F_END, fps=30, seed=1099)


def build_music():
    m = K.track()
    # 01 hook: Am(add9), quiet. Starts soft so 0:00 to 0:00.5 stays clear
    chord(m, ["A2", "E3", "B3", "C4"], 0.3, fr(140), 0.22, attack=1.8, bright=0.3, seed=1)
    drone(m, "A2", 0.3, fr(140), 0.06, fade_in=2.0)
    cue(0, "Am(add9) pad in", "music")
    # 02 the 1099: Fmaj7
    chord(m, ["F2", "C3", "E3", "A3"], fr(128), fr(262), 0.24, attack=0.9, bright=0.35, seed=2)
    cue(128, "Fmaj7", "music")
    # 03 the stack: Dm7, darker
    chord(m, ["D2", "A2", "F3", "C4"], fr(250), fr(410), 0.27, attack=0.8, bright=0.3, seed=3)
    drone(m, "D2", fr(250), fr(410), 0.05, fade_in=0.8, fade_out=0.8)
    cue(250, "Dm7", "music")
    # 04 deadlines: Em7, tension
    chord(m, ["E2", "B2", "G3", "D4"], fr(398), fr(530), 0.24, attack=0.8, bright=0.35, seed=4)
    cue(398, "Em7", "music")
    # 05 states: Bb/D, darkest
    chord(m, ["D2", "Bb2", "F3", "Bb3"], fr(518), fr(650), 0.26, attack=0.8, bright=0.28, seed=5)
    cue(518, "Bb/D", "music")
    # 06 protect: opens up, F(add9) then G
    chord(m, ["F2", "C3", "G3", "A3"], fr(640), fr(745), 0.27, attack=0.7, bright=0.5, seed=6)
    chord(m, ["G2", "D3", "B3", "D4"], fr(738), fr(T_LEGACY + 34), 0.28, attack=0.6, bright=0.55, seed=7)
    cue(640, "F(add9)", "music")
    cue(738, "G lift", "music")
    # 07 to the end: Cmaj9 as the compass lands, held through the end card
    chord(m, ["C2", "G2", "E3", "B3", "D4"], fr(T_LEGACY + 30), fr(F_END - 8), 0.36, attack=0.35, release=0.3, bright=0.5, seed=8)
    chord(m, ["C5", "G5"], fr(T_LEGACY + 108), fr(F_END - 8), 0.08, attack=1.2, release=0.3, bright=0.3, seed=9)
    place(m, sub(hz("C3"), int(5.0 * K.SR), 0.2, 2.4), fr(T_LEGACY + 30), 0.09)
    cue(T_LEGACY + 30, "Cmaj9 resolve", "music")
    m = K.music_finish(m)
    # leave the voice its pocket: pull most of 1.5 to 4 kHz out of the music
    m = m - 0.72 * K.bp(m, 1500, 4000, order=3)
    return m


def build_sfx():
    s, dry = K.track(), K.track()
    # 01 hook (nothing before 0:00.5)
    place(s, shimmer(0.8, 5000, 9000, seed=1), fr(18), 0.025)
    cue(18, "coins ripple in (soft shimmer)", "sfx")
    place(dry, thump(90, 52, 0.55, 0.3, seed=2), fr(T_STAT), 0.34)
    place(s, shimmer(0.9, 4500, 9000, seed=3), fr(T_STAT + 8), 0.035)
    cue(T_STAT, "$7,400 slams in", "sfx")
    for k in range(7):  # coins 39..33 fall, right to left
        place(s, pluck(hz(["E6", "D6", "C6", "B5", "A5", "G5", "E5"][k]), 0.25), fr(T_DROP + k * 4), 0.05, 0.6 - k * 0.15)
    cue(T_DROP, "7 coin ticks", "sfx")
    place(s, crackle(0.25, 40, 160, seed=4), fr(T_CRACK), 0.08, -0.5)
    place(s, clank(1250, 0.5, seed=5), fr(T_CRACK + 5), 0.05, -0.5)
    cue(T_CRACK, "8th coin cracks", "sfx")
    camera_move(s, T_MOVE_1, seed=6)
    # 02 the 1099
    place(s, whoosh(0.5, 400, 1200, seed=7), fr(140), 0.06)
    cue(140, "form slides up", "sfx")
    place(s, shimmer(0.7, 5000, 9500, seed=8), fr(T_ZERO - 4), 0.03)
    place(s, bell(hz("A5"), 2.5, 0.6, seed=9), fr(T_ZERO), 0.08)
    place(s, bell(hz("E6"), 2.0, 0.4, seed=10), fr(T_ZERO + 2), 0.035)
    cue(T_ZERO, "$0 bell", "sfx")
    camera_move(s, T_MOVE_2A, seed=11)
    # 03 the stack
    place(dry, thump(85, 55, 0.4, 0.2, seed=12, knock=0.35), fr(T_SLAB_1), 0.18)
    cue(T_SLAB_1, "INCOME TAX sets down", "sfx")
    place(s, whoosh(fr(18), 900, 300, seed=13, peak=0.9), fr(T_SLAB_2 - 18), 0.08)
    place(dry, thump(80, 52, 0.8, 0.35, seed=14, knock=0.6), fr(T_SLAB_2), 0.5)
    place(s, crackle(0.35, 120, 20, seed=15), fr(T_SLAB_2), 0.04)
    cue(T_SLAB_2, "SELF-EMPLOYMENT drops: biggest hit", "sfx")
    camera_move(s, T_MOVE_3, seed=16)
    # 04 four deadlines: four rising blips, the fourth resolves up
    for k, note in enumerate(["C5", "E5", "G5", "C6"]):
        place(s, blip(hz(note), 0.09), fr(T_TILE + k * 12 + 5), 0.07, -0.5 + k * 0.33)
    cue(T_TILE + 5, "four rising tile blips", "sfx")
    place(s, bell(hz("C6"), 2.0, 0.5, seed=17), fr(T_JAN), 0.05, 0.5)
    cue(T_JAN, "Jan 15 lights", "sfx")
    place(dry, thump(110, 70, 0.25, 0.3, seed=18, knock=0.5), fr(T_NEXT), 0.12)
    cue(T_NEXT, "NEXT lands", "sfx")
    camera_move(s, T_MOVE_4, seed=19)
    # 05 states: a card flick for each
    for k in range(4):
        place(s, whoosh(0.18, 2000, 6000, seed=20 + k, peak=0.3), fr(T_CARD + k * 15), 0.07, (-1) ** k * 0.4)
        place(s, pluck(hz("A4"), 0.12), fr(T_CARD + k * 15 + 12), 0.03, (-1) ** k * 0.4)
    cue(T_CARD, "four card flicks", "sfx")
    camera_move(s, T_MOVE_5, seed=24)
    # 06 protect
    for k in range(10):
        place(s, clank(900 + 40 * k, 0.25, seed=30 + k), fr(660 + k * 2), 0.018, -0.6)
    cue(660, "coin stack builds", "sfx")
    place(s, shimmer(0.6, 4500, 9000, seed=41), fr(T_SCAN), 0.04, -0.5)
    cue(T_SCAN, "scan line at 30%", "sfx")
    for j in range(3):
        place(s, whoosh(0.5, 600, 1400, seed=42 + j, peak=0.4), fr(T_COIN + j * 12), 0.035, -0.3)
        place(s, clank(1400 - 120 * j, 0.6, seed=45 + j), fr(T_COIN + j * 12 + 22), 0.06, 0.25)
    cue(T_COIN + 22, "3 coin clinks into the tax account", "sfx")
    for k in range(2):
        place(s, blip(hz(["G5", "C6"][k]), 0.07), fr(T_PILL + k * 18), 0.05, -0.2 + 0.4 * k)
    cue(T_PILL, "KEEP RECEIPTS, HIRE A CPA pop", "sfx")
    place(s, whoosh(0.9, 300, 800, seed=48, peak=0.5), fr(T_MOVE_6), 0.05)
    # 07 compass spins down and lands (as the 98, in C)
    T = T_LEGACY
    place(s, whoosh(fr(32), 5000, 1800, seed=50, peak=0.8), fr(T), 0.05)
    place(s, shimmer(1.2, 5000, 9500, seed=51), fr(T + 4), 0.03)
    cue(T, "compass spins down", "sfx")
    place(dry, thump(80, 52, 0.7, 0.2, seed=52), fr(T + 32), 0.26)
    for k, note in enumerate(["C5", "E5", "G5", "C6"]):
        place(s, bell(hz(note), 4.0, 0.5, seed=53 + k), fr(T + 32 + k * 2), 0.055, -0.3 + 0.2 * k)
    cue(T + 32, "compass lands: C major bells", "sfx")
    # 08 the rise: one soft whoosh and a quiet tile pop, nothing busy
    place(s, whoosh(fr(34), 300, 1100, seed=60, peak=0.6), fr(T + 92), 0.06)
    cue(T + 92, "camera rises (soft)", "sfx")
    place(dry, thump(85, 55, 0.4, 0.12, seed=61), fr(T + 108), 0.09)
    cue(T + 108, "tile pops", "sfx")
    # 09 the close
    place(s, bell(hz("G5"), 2.0, 0.4, seed=62), fr(T + 138), 0.035)
    cue(T + 138, "pivotpac.com", "sfx")
    place(dry, thump(100, 60, 0.35, 0.3, seed=63, knock=0.55), fr(T_CTA), 0.2)
    place(s, bell(hz("C6"), 2.5, 0.5, seed=64), fr(T_CTA + 2), 0.05)
    cue(T_CTA, "COMMENT TAX pops", "sfx")
    return K.sfx_finish(s, dry)


def stems(music, sfx, out_dir):
    """Stems at the gain they have inside mix.wav, and the mix with the music 8 dB lower."""
    import pyloudnorm as pyln
    import soundfile as sf
    from pedalboard import Limiter, Pedalboard
    meter = pyln.Meter(K.SR)
    g = 10 ** ((-16.0 - meter.integrated_loudness((music + sfx).T)) / 20)
    bed = (music * 10 ** (-8 / 20) + sfx) * g
    bed = Pedalboard([Limiter(threshold_db=-1.5, release_ms=120)])(bed.astype(np.float32), K.SR).astype(np.float64)
    ceiling = 10 ** (-1.5 / 20)
    for name, x in (("music_stem", music * g), ("sfx_stem", sfx * g), ("bed_for_vo", bed)):
        pk = np.max(np.abs(x))
        if pk > ceiling:
            x = x * ceiling / pk
        sf.write(os.path.join(out_dir, f"{name}.wav"), x.T.astype(np.float32), K.SR, subtype="PCM_24")
        print(name, "LUFS", round(meter.integrated_loudness(x.T), 2), "peak dBFS", round(20 * np.log10(np.max(np.abs(x))), 2))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    music, sfx, mix = K.render(build_music, build_sfx, out)
    stems(music, sfx, out)
