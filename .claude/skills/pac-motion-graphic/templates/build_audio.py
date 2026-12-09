"""Score and sound design for this motion graphic.

    python3 audio/build_audio.py OUT_DIR

Writes music.wav (bed), sfx.wav (hits), mix.wav (both, -16 LUFS) and cues.json
to OUT_DIR. Every cue sits on the frame where its visual hit lands in
blender/build.py, so keep TIMELINE below in step with the one there.
audio_kit.py (next to this file) has the instruments; read its docstring.

Story-first scoring: one chord per scene, quiet under the stat, darker under the
problem, opening up for the answer, resolving to the home chord as the compass
lands. Hits only where something lands, moves or lights. Less is more: the bed
sits about 6 dB under the hits, and narration ducks both later.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio_kit as K  # noqa: E402
from audio_kit import bell, blip, camera_move, chord, cue, drone, fr, hz, place, shimmer, sub, thump, whoosh  # noqa: E402

# TIMELINE: copy of the one in blender/build.py
T_HOOK_OUT = 110
T_MOVE_1 = 126
T_LEGACY = 160
F_END = T_LEGACY + 183

K.setup(frames=F_END + 1, fps=30, seed=7)


def build_music():
    m = K.track()
    # Hook: Dm(add9), quiet and curious under the stat
    chord(m, ["D3", "A3", "E4", "F4"], 0.0, fr(T_MOVE_1 + 20), 0.26, attack=1.4, bright=0.35, seed=1)
    drone(m, "D2", 0.0, fr(T_MOVE_1 + 20), 0.07, fade_in=1.6)
    cue(0, "Dm(add9) pad in", "music")
    # Lift into the answer: Bb(add9) -> C
    chord(m, ["Bb2", "F3", "C4", "D4"], fr(T_MOVE_1), fr(T_LEGACY + 10), 0.30, attack=0.8, bright=0.5, seed=2)
    chord(m, ["C3", "E3", "G3", "C4"], fr(T_LEGACY), fr(T_LEGACY + 32), 0.30, attack=0.4, bright=0.55, seed=3)
    cue(T_MOVE_1, "Bb build", "music")
    # Home: Fmaj9 as the compass lands, held through the end card
    chord(m, ["F2", "C3", "A3", "E4", "G4"], fr(T_LEGACY + 30), fr(F_END - 7), 0.38, attack=0.35, release=0.25, bright=0.55, seed=4)
    chord(m, ["C5", "F5"], fr(T_LEGACY + 108), fr(F_END - 7), 0.10, attack=1.2, release=0.25, bright=0.3, seed=5)
    place(m, sub(hz("F2"), int(5.2 * K.SR), 0.2, 2.4), fr(T_LEGACY + 30), 0.10)
    cue(T_LEGACY + 30, "Fmaj9 resolve", "music")
    return K.music_finish(m)


def build_sfx():
    s, dry = K.track(), K.track()  # dry = impacts that stay tight (short room only)
    # Hook
    place(s, blip(hz("A5")), fr(0), 0.05, -0.2)
    place(s, blip(hz("D6")), fr(3), 0.04, 0.1)
    cue(0, "eyebrow blips", "sfx")
    place(dry, thump(80, 45, 0.5, 0.25, seed=1), fr(8), 0.30)
    cue(8, "stat lands", "sfx")
    place(s, shimmer(0.9, 2500, 7000, seed=2), fr(30), 0.04)
    cue(30, "stat glows", "sfx")
    # Camera A -> D
    camera_move(s, T_MOVE_1, seed=3)
    cue(T_MOVE_1, "camera move", "sfx")
    # Compass spins down and lands
    T = T_LEGACY
    place(s, whoosh(fr(32), 5000, 1800, seed=4, peak=0.8), fr(T), 0.06)
    place(s, shimmer(1.2, 4000, 9000, seed=5), fr(T + 4), 0.04)
    cue(T, "compass spins down", "sfx")
    place(dry, thump(80, 40, 0.7, 0.2, seed=6), fr(T + 32), 0.24)
    for k, note in enumerate(["F5", "A5", "C6", "F6"]):
        place(s, bell(hz(note), 4.0, 0.6, seed=7 + k), fr(T + 32 + k * 2), 0.06, -0.3 + 0.2 * k)
    cue(T + 32, "compass lands: F major bells", "sfx")
    # End card
    place(s, whoosh(fr(34), 300, 1300, seed=12, peak=0.6), fr(T + 92), 0.09)
    cue(T + 92, "camera rises to the end card", "sfx")
    place(dry, thump(75, 45, 0.5, 0.15, seed=13), fr(T + 112), 0.16)
    cue(T + 112, "tile pops", "sfx")
    place(s, bell(hz("C6"), 2.5, 0.4, seed=14), fr(T + 138), 0.04)
    cue(T + 138, "pivotpac.com", "sfx")
    return K.sfx_finish(s, dry)


if __name__ == "__main__":
    K.render(build_music, build_sfx, sys.argv[1] if len(sys.argv) > 1 else ".")
