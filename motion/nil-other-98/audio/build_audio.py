"""Score and sound design for 'The Other 98%'.

Everything is synthesized here, so there is nothing to license. Every cue is
placed on the frame where its visual hit lands in blender/build.py (30 fps).

    python3 audio/build_audio.py OUT_DIR

Writes music.wav (ambient bed), sfx.wav (hits), mix.wav (both, mastered) and
cues.json (the cue sheet) to OUT_DIR. Needs numpy, scipy, pedalboard,
pyloudnorm and soundfile. Deterministic: same input, same output.

Music: F major / D minor. Dm(add9) for the stat, Bbmaj9 for "something
better", Dm and Gm for the trap, a bare drone under the empty pedestal, Fmaj7
for the window, then Bb, Gm7 and Csus4 build into Fmaj9 as the compass lands.
A soft pulse at 97.3 BPM (one beat = 18.5 frames) runs through the build, so
the two slab drops at frames 728 and 764 land on the beat.
"""
import json
import os
import sys

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import Compressor, Limiter, Pedalboard, Reverb
from scipy.signal import butter, sosfilt, sosfiltfilt

SR = 48000
FPS = 30
F_END = 1019
DUR = (F_END + 1) / FPS
N = int(round(DUR * SR))
RNG = np.random.default_rng(98)
CUES = []


def fr(f):
    return f / FPS


def hz(note):
    """Note name like 'F#3' or 'Bb2' to Hz."""
    names = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    n = names[note[0]]
    i = 1
    while note[i] in "#b":
        n += 1 if note[i] == "#" else -1
        i += 1
    octave = int(note[i:])
    return 440.0 * 2 ** ((n + 12 * (octave + 1) - 69) / 12)


def track():
    return np.zeros((2, N))


def place(buf, sig, t, gain=1.0, pan=0.0):
    """Add a mono or stereo signal at time t (seconds), equal-power pan -1..1."""
    if sig.ndim == 1:
        a = (pan + 1) * np.pi / 4
        sig = np.vstack([sig * np.cos(a), sig * np.sin(a)]) * np.sqrt(2)
    i0 = int(round(t * SR))
    if i0 < 0:
        sig = sig[:, -i0:]
        i0 = 0
    n = min(sig.shape[1], N - i0)
    if n > 0:
        buf[:, i0:i0 + n] += sig[:, :n] * gain


def env_ar(n, attack, release, curve=1.0):
    """Attack (s) then exponential-ish release over the rest of n samples."""
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    r = np.exp(-np.maximum(t - attack, 0) / max(release, 1e-4)) ** curve
    return a * r


def lp(x, fc, order=2):
    return sosfilt(butter(order, min(fc, SR * 0.45), "low", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return sosfilt(butter(order, fc, "high", fs=SR, output="sos"), x)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, min(hi, SR * 0.45)], "band", fs=SR, output="sos"), x)


def sweep_filter(x, f0, f1, q_width=0.6, blocks=96):
    """Band-pass noise whose center glides f0 -> f1 (log), block-wise with crossfades."""
    n = len(x)
    out = np.zeros(n)
    edges = np.linspace(0, n, blocks + 1).astype(int)
    win = np.zeros(n)
    for b in range(blocks):
        c = f0 * (f1 / f0) ** ((b + 0.5) / blocks)
        lo, hi = c * (1 - q_width / 2), c * (1 + q_width / 2)
        s, e = max(edges[b] - 512, 0), min(edges[b + 1] + 512, n)
        seg = bp(x[s:e], max(lo, 30), hi)
        w = np.ones(e - s)
        ramp = min(512, (e - s) // 2)
        if s > 0:
            w[:ramp] = np.linspace(0, 1, ramp)
        if e < n:
            w[-ramp:] = np.linspace(1, 0, ramp)
        out[s:e] += seg * w
        win[s:e] += w
    return out / np.maximum(win, 1e-6)


# ------------------------------------------------------------------ instruments
def pad_voice(f, n, bright=0.35, detune_cents=7.0, seed=0):
    """Warm additive pad note, three detuned voices, stereo."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    nh = int(min(14, (SR * 0.4) / f))
    for v, (dc, pan) in enumerate(((-detune_cents, -0.7), (0.0, 0.0), (detune_cents, 0.7))):
        fv = f * 2 ** (dc / 1200)
        sig = np.zeros(n)
        for h in range(1, nh + 1):
            amp = (1.0 / h ** 1.25) * np.exp(-(h - 1) * (1 - bright) * 0.9)
            ph = rng.uniform(0, 2 * np.pi)
            # slow vibrato per voice keeps the pad alive (0.15% pitch drift, integrated into phase)
            w = 2 * np.pi * (0.13 + 0.05 * v)
            drift = -0.0015 / w * np.cos(w * t + ph)
            sig += amp * np.sin(2 * np.pi * fv * h * (t + drift) + ph * h)
        a = (pan + 1) * np.pi / 4
        out[0] += sig * np.cos(a)
        out[1] += sig * np.sin(a)
    return out / 3.0


def chord(buf, notes, t0, t1, gain, attack=1.2, release=1.6, bright=0.35, seed=1):
    n = int((t1 - t0 + release) * SR)
    e = np.ones(n)
    ta = np.arange(n) / SR
    e *= np.clip(ta / attack, 0, 1) ** 1.5
    tail = np.clip((ta - (t1 - t0)) / release, 0, 1)
    e *= np.cos(tail * np.pi / 2) ** 2
    for k, nt in enumerate(notes):
        place(buf, pad_voice(hz(nt), n, bright, seed=seed * 31 + k) * e, t0, gain / np.sqrt(len(notes)))


def sub(f, n, attack=0.6, release=1.2):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * env_ar(n, attack, release)


def drone(buf, note, t0, t1, gain, fade_in=1.5, fade_out=1.5):
    n = int((t1 - t0) * SR)
    t = np.arange(n) / SR
    f = hz(note)
    sig = np.sin(2 * np.pi * f * t) + 0.45 * np.sin(2 * np.pi * 2 * f * t + 0.7) + 0.18 * np.sin(2 * np.pi * 3 * f * t + 1.9)
    e = np.clip(t / fade_in, 0, 1) * np.clip((t[-1] - t) / fade_out, 0, 1)
    place(buf, sig * e, t0, gain)


def bell(f, dur=3.0, bright=1.0, seed=0):
    """Soft tuned bell: slightly inharmonic partials, the high ones die first."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for ratio, amp, dec in ((1.0, 1.0, 1.0), (2.0, 0.35, 0.55), (2.76, 0.22 * bright, 0.35), (4.07, 0.12 * bright, 0.2), (5.4, 0.06 * bright, 0.12)):
        sig += amp * np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 6.28)) * np.exp(-t / (dur * 0.33 * dec))
    sig *= np.clip(t / 0.004, 0, 1)
    return sig / 1.6


def thump(f0=95, f1=42, dur=0.6, click=0.35, seed=0, knock=0.45):
    """Impact: pitch-dropping sine, a mid knock that phone speakers can play, and a short click."""
    rng = np.random.default_rng(seed)
    f1 = max(f1, 52.0)  # phones cannot play below this; it only eats headroom
    f0 = max(f0, f1 * 1.6)
    n = int(dur * SR)
    t = np.arange(n) / SR
    freq = f1 + (f0 - f1) * np.exp(-t / 0.05)
    body = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t / (dur * 0.35))
    kn = np.sin(2 * np.pi * (f0 * 2.1) * t) * np.exp(-t / 0.045) * knock
    nz = lp(rng.standard_normal(n), 2200) * np.exp(-t / 0.012) * click
    return body + kn + nz


def whoosh(dur, f0, f1, seed=0, peak=0.55):
    """Air movement: band-passed noise gliding f0 -> f1, swelling to peak (0..1 of dur)."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    x = sweep_filter(rng.standard_normal(n), f0, f1, 0.9)
    t = np.linspace(0, 1, n)
    e = np.where(t < peak, (t / peak) ** 2.2, ((1 - t) / (1 - peak)) ** 1.6)
    return x * e


def pan_glide(sig, p0, p1):
    n = len(sig)
    p = np.linspace(p0, p1, n)
    a = (p + 1) * np.pi / 4
    return np.vstack([sig * np.cos(a), sig * np.sin(a)]) * np.sqrt(2)


def clank(f=820.0, dur=1.2, seed=0):
    """Gold coin on stone: circular-plate modes, fast decay."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for ratio, amp, dec in ((1.0, 1.0, 0.30), (1.59, 0.6, 0.22), (2.14, 0.45, 0.16), (2.30, 0.4, 0.14), (2.65, 0.3, 0.11), (3.16, 0.2, 0.08)):
        sig += amp * np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 6.28)) * np.exp(-t / dec)
    sig += hp(rng.standard_normal(n), 3000) * np.exp(-t / 0.006) * 0.5
    return sig / 2.5


def crackle(dur, density0, density1, seed=0):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    out = np.zeros(n)
    t = 0.0
    while t < dur:
        d = density0 + (density1 - density0) * t / dur
        t += rng.exponential(1.0 / d)
        i = int(t * SR)
        g = int(rng.uniform(0.0015, 0.005) * SR)
        if i + g >= n:
            break
        grain = rng.standard_normal(g) * np.exp(-np.arange(g) / (g * 0.3)) * rng.uniform(0.4, 1.0)
        out[i:i + g] += grain
    return hp(out, 1800)


def shatter(dur=1.6, seed=0):
    """Metal shard burst: many random high partials, staggered and decaying."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for _ in range(28):
        f = rng.uniform(1800, 7500)
        t0 = rng.exponential(0.05)
        dec = rng.uniform(0.04, 0.25)
        tt = np.maximum(t - t0, 0)
        sig += rng.uniform(0.2, 1.0) * np.sin(2 * np.pi * f * tt) * np.exp(-tt / dec) * (t >= t0)
    burst = bp(rng.standard_normal(n), 1500, 9000) * np.exp(-t / 0.05)
    return (sig / 8 + burst * 0.6)


def blip(f, dur=0.06):
    """Soft LED blip for Doto labels: a rounded square-ish tone."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.18 * np.sin(2 * np.pi * 3 * f * t)
    return sig * env_ar(n, 0.003, dur * 0.3)


def pluck(f, dur=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    sig = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.05)
    return sig * env_ar(n, 0.002, 0.12)


def shimmer(dur, f_lo=3000, f_hi=9000, seed=0):
    """Sparkle bed: a cloud of tiny high sine grains."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    out = np.zeros(n)
    for _ in range(int(dur * 40)):
        f = f_lo * (f_hi / f_lo) ** rng.uniform()
        g = int(rng.uniform(0.03, 0.12) * SR)
        i = rng.integers(0, max(n - g, 1))
        tt = np.arange(g) / SR
        out[i:i + g] += np.sin(2 * np.pi * f * tt) * np.sin(np.pi * tt / tt[-1]) ** 2 * rng.uniform(0.3, 1)
    return out


def cue(frame, name, layer):
    CUES.append({"frame": frame, "time": round(fr(frame), 3), "cue": name, "layer": layer})


# ================================================================== MUSIC
def build_music():
    m = track()
    # Hook: Dm(add9), quiet and curious
    chord(m, ["D3", "A3", "E4", "F4"], 0.0, fr(124), 0.26, attack=1.4, bright=0.35, seed=1)
    drone(m, "D2", 0.0, fr(236), 0.07, fade_in=1.6)
    cue(0, "Dm(add9) pad in", "music")
    # The other 98%: Bbmaj9 lifts
    chord(m, ["Bb2", "D4", "F4", "A4", "C5"], fr(122), fr(240), 0.30, attack=1.0, bright=0.45, seed=2)
    cue(122, "Bbmaj9 lift", "music")
    # The trap: back to D minor, darker, tension rising into the crack
    chord(m, ["D3", "F3", "A3", "D4"], fr(236), fr(360), 0.28, attack=1.2, bright=0.32, seed=3)
    drone(m, "D2", fr(236), fr(362), 0.08)
    cue(236, "Dm trap", "music")
    # After the break: Gm/Bb, falling
    chord(m, ["Bb2", "G3", "D4", "Bb3"], fr(360), fr(432), 0.24, attack=0.4, bright=0.32, seed=4)
    cue(360, "Gm/Bb after the break", "music")
    # Empty pedestal: almost nothing
    drone(m, "D2", fr(430), fr(526), 0.05, fade_in=0.8, fade_out=1.2)
    chord(m, ["A4"], fr(440), fr(510), 0.03, attack=1.5, bright=0.2, seed=5)
    cue(430, "drone only", "music")
    # The window: Fmaj7 opens up, add the 9th at the peak
    chord(m, ["F2", "C4", "E4", "A4"], fr(528), fr(652), 0.30, attack=0.8, bright=0.5, seed=6)
    chord(m, ["G4"], fr(598), fr(652), 0.12, attack=0.5, bright=0.4, seed=7)
    cue(528, "Fmaj7 window", "music")
    # Think like a CEO: Bb(add9) -> Gm7 -> Csus4 -> C
    chord(m, ["Bb2", "F3", "C4", "D4"], fr(648), fr(728), 0.31, attack=0.6, bright=0.5, seed=8)
    chord(m, ["G2", "F3", "Bb3", "D4"], fr(726), fr(764), 0.33, attack=0.25, bright=0.52, seed=9)
    chord(m, ["C3", "F3", "G3", "C4"], fr(762), fr(832), 0.35, attack=0.25, bright=0.55, seed=10)
    chord(m, ["C3", "E3", "G3", "C4"], fr(830), fr(866), 0.30, attack=0.4, bright=0.55, seed=11)
    cue(648, "Bb build", "music")
    cue(728, "Gm7", "music")
    cue(764, "Csus4", "music")
    # Legacy: resolve to Fmaj9 as the compass lands, hold through the end card
    chord(m, ["F2", "C3", "A3", "E4", "G4"], fr(866), fr(1012), 0.38, attack=0.35, release=0.25, bright=0.55, seed=12)
    chord(m, ["C5", "F5"], fr(944), fr(1012), 0.10, attack=1.2, release=0.25, bright=0.3, seed=13)
    place(m, sub(hz("F2"), int(5.2 * SR), 0.2, 2.4), fr(866), 0.10)
    cue(866, "Fmaj9 resolve", "music")

    # Pulse: one soft low beat every 18.5 frames, building from the window into the legacy line
    beat = 18.5
    roots = [(542, "F1"), (648, "Bb0"), (726, "G1"), (762, "C1"), (850, None)]
    f = 542.0
    k = 0
    while f < 850:
        root = [r for b, r in roots if b <= f][-1]
        prog = (f - 542) / (850 - 542)
        g = 0.10 + 0.16 * prog
        accent = 1.25 if k % 4 == 0 else 1.0
        n = int(0.45 * SR)
        t = np.arange(n) / SR
        fq = hz(root) * 2 * (1 + 0.6 * np.exp(-t / 0.02))
        ph = 2 * np.pi * np.cumsum(fq) / SR
        body = (np.sin(ph) + 0.5 * np.sin(2 * ph) * np.exp(-t / 0.08) + 0.22 * np.sin(3 * ph) * np.exp(-t / 0.05)) * np.exp(-t / 0.16)
        place(m, body, fr(f), g * accent)
        f += beat
        k += 1
    cue(542, "pulse starts, 97.3 BPM", "music")
    cue(850, "pulse stops", "music")

    board = Pedalboard([Reverb(room_size=0.88, damping=0.55, wet_level=0.32, dry_level=0.78, width=1.0)])
    m = board(m.astype(np.float32), SR).astype(np.float64)
    # Gentle tilt: keep the 1.5 to 4 kHz voice band a little open for narration later
    m = m - 0.15 * bp(m, 1800, 4200)
    m = hp(m, 38, order=4)
    # Fade the very end so a loop does not click
    fo = int(0.5 * SR)
    m[:, -fo:] *= np.linspace(1, 0, fo) ** 2
    return m


# ================================================================== SFX
def build_sfx():
    s = track()
    dry = track()  # hits that should stay tight (no long reverb)

    # Scene 01: the stat
    place(s, shimmer(0.9, 2500, 7000, seed=1), fr(4), 0.05)
    cue(4, "dot field assembles: soft shimmer", "sfx")
    place(s, blip(hz("A5")), fr(0), 0.05, -0.2)
    place(s, blip(hz("D6")), fr(3), 0.04, 0.1)
    cue(0, "NCAA FOOTBALL blips", "sfx")
    place(dry, thump(80, 45, 0.5, 0.25, seed=2), fr(8), 0.30)
    cue(8, "2% lands", "sfx")
    place(s, bell(hz("A5"), 2.4, 0.8, seed=3), fr(30), 0.11, -0.25)
    place(s, bell(hz("D6"), 2.4, 0.8, seed=4), fr(33), 0.09, 0.25)
    cue(30, "two gold dots: two-note chime", "sfx")

    # Scene 02: the other 98%
    place(dry, thump(70, 38, 0.8, 0.3, seed=5), fr(125), 0.40)
    place(s, whoosh(0.5, 300, 1600, seed=6, peak=0.85), fr(110), 0.05)
    cue(125, "98% lands", "sfx")
    sw = whoosh(fr(60), 2500, 6500, seed=7, peak=0.5)
    place(s, pan_glide(sw, -0.8, 0.8), fr(126), 0.05)
    place(s, shimmer(2.0, 3000, 8000, seed=8), fr(128), 0.06)
    cue(126, "light sweep + 98 dots light up", "sfx")

    # Camera A -> B
    place(s, pan_glide(whoosh(fr(32), 250, 900, seed=9), -0.6, 0.6), fr(226), 0.12)
    cue(226, "camera move", "sfx")

    # Scene 03: the coin
    place(s, blip(hz("F5")), fr(254), 0.04, -0.3)
    place(s, blip(hz("A5")), fr(258), 0.035, -0.2)
    cue(254, "THE TRAP blips", "sfx")
    place(s, whoosh(fr(18), 1200, 380, seed=10, peak=0.9), fr(248), 0.09)
    place(dry, thump(110, 48, 0.7, 0.4, seed=11), fr(266), 0.40)
    place(s, clank(780, 1.3, seed=12), fr(266), 0.16)
    place(s, clank(800, 0.6, seed=13), fr(278), 0.06)
    place(s, clank(810, 0.4, seed=14), fr(284), 0.025)
    cue(266, "coin lands, bounces at 278 and 284", "sfx")
    for k, (t, p) in enumerate(((286, 0.45), (293, -0.4), (300, 0.35))):
        place(s, bell(hz(["E7", "A6", "C7"][k]), 0.9, 0.3, seed=20 + k), fr(t), 0.025, p)
    cue(286, "sparkle glints", "sfx")

    # Scene 04: crack, break, the three things fall away
    place(s, crackle(fr(11), 15, 140, seed=30), fr(349), 0.10)
    cue(349, "coin cracks", "sfx")
    place(dry, thump(120, 40, 0.9, 0.5, seed=31), fr(360), 0.42)
    place(s, shatter(1.6, seed=32), fr(360), 0.18)
    cue(360, "coin breaks", "sfx")
    for k, t in enumerate((370, 385, 400)):
        w = whoosh(fr(26), 1400, 260, seed=40 + k, peak=0.35)
        place(s, pan_glide(w, [0.0, -0.4, 0.4][k], [0.1, -0.7, 0.7][k]), fr(t), 0.07)
        place(s, blip(hz(["D5", "C5", "A4"][k])), fr(t + 2), 0.035)
    cue(370, "shards fall: shoes 370, shades 385, night out 400", "sfx")
    place(s, whoosh(fr(20), 900, 300, seed=50), fr(426), 0.05)
    cue(426, "labels tumble off", "sfx")

    # Scene 05: the spotlight on the empty pedestal
    n = int(0.25 * SR)
    clunk = lp(RNG.standard_normal(n), 2500) * np.exp(-np.arange(n) / (0.01 * SR)) + thump(70, 50, 0.25, 0.0, seed=51)
    place(dry, clunk, fr(434), 0.16)
    cue(434, "spotlight clunk", "sfx")

    # Camera B -> C
    place(s, pan_glide(whoosh(fr(32), 250, 900, seed=52), -0.6, 0.6), fr(508), 0.12)
    cue(508, "camera move", "sfx")

    # Scene 06: the 5-year window
    place(dry, thump(90, 42, 0.7, 0.35, seed=53), fr(534), 0.38)
    place(s, whoosh(fr(10), 600, 2400, seed=54, peak=0.95), fr(526), 0.05)
    cue(534, "5 slams in", "sfx")
    place(s, pan_glide(whoosh(fr(14), 1800, 700, seed=55), 0.6, 0.0), fr(542), 0.04)
    cue(542, "years slides in", "sfx")
    for k, note in enumerate(["F5", "G5", "A5", "C6", "D6"]):
        place(s, pluck(hz(note), 0.5), fr(556 + k * 5), 0.06, -0.6 + k * 0.3)
    cue(556, "five year blocks", "sfx")
    scale = ["F5", "G5", "A5", "C6", "D6", "F6", "G6", "A6"]
    for i in range(43):
        xp = 100 + i * 21.5
        h = np.exp(-((xp - 600) / 240) ** 2)
        note = scale[int(round(h * (len(scale) - 1)))]
        place(s, pluck(hz(note), 0.35), fr(574 + i * 0.95), 0.018, -0.8 + 1.6 * i / 42)
    cue(574, "curve draws: harp run follows its height", "sfx")
    place(s, bell(hz("C6"), 2.5, 0.7, seed=56), fr(598), 0.08)
    place(s, bell(hz("G6"), 2.0, 0.5, seed=57), fr(600), 0.04)
    cue(598, "peak chime", "sfx")

    # Camera C -> D
    place(s, pan_glide(whoosh(fr(32), 250, 900, seed=58), -0.6, 0.6), fr(628), 0.12)
    cue(628, "camera move", "sfx")

    # Scene 07: the stack
    place(s, whoosh(fr(18), 1600, 450, seed=60, peak=0.9), fr(672), 0.08)
    place(dry, thump(105, 44, 0.8, 0.4, seed=61), fr(690), 0.40)
    place(s, clank(880, 1.0, seed=62), fr(690), 0.10)
    place(s, whoosh(fr(16), 300, 1400, seed=63, peak=0.2), fr(690), 0.05)
    cue(690, "coin hits, CAPITAL grows", "sfx")
    for t in (728, 764):
        place(s, whoosh(fr(18), 700, 220, seed=t, peak=0.95), fr(t - 18), 0.06)
        place(dry, thump(62, 34, 0.9, 0.55, seed=t + 1), fr(t), 0.50)
    cue(728, "PROOF slab lands (on the beat)", "sfx")
    cue(764, "RELATIONSHIPS slab lands (on the beat)", "sfx")
    for t, note in ((708, "F5"), (734, "A5"), (770, "C6")):
        place(s, blip(hz(note)), fr(t), 0.04, -0.4)
    cue(708, "label blips: CAPITAL 708, PROOF 734, RELATIONSHIPS 770", "sfx")

    # Scene 08: the compass
    n = int(fr(32) * SR)
    tt = np.arange(n) / SR
    spin = whoosh(fr(32), 5000, 1800, seed=70, peak=0.8) * (0.6 + 0.4 * np.sin(2 * np.pi * np.cumsum(14 * np.exp(-tt / 0.6) + 2) / SR))
    place(s, spin, fr(836), 0.06)
    place(s, shimmer(1.2, 4000, 9000, seed=71), fr(840), 0.04)
    cue(836, "compass spins down", "sfx")
    place(dry, thump(80, 40, 0.7, 0.2, seed=72), fr(868), 0.24)
    for k, note in enumerate(["F5", "A5", "C6", "F6"]):
        place(s, bell(hz(note), 4.0, 0.6, seed=73 + k), fr(868 + k * 2), 0.06, -0.3 + 0.2 * k)
    cue(868, "compass lands: F major bells", "sfx")

    # Scene 09: end card
    place(s, whoosh(fr(34), 300, 1300, seed=80, peak=0.6), fr(928), 0.09)
    cue(928, "camera rises to the end card", "sfx")
    place(dry, thump(75, 45, 0.5, 0.15, seed=81), fr(948), 0.16)
    cue(948, "tile pops", "sfx")
    place(s, pan_glide(whoosh(fr(20), 3500, 6000, seed=82, peak=0.5), -0.7, 0.7), fr(962), 0.03)
    cue(962, "gold rule draws", "sfx")
    place(s, bell(hz("C6"), 2.5, 0.4, seed=83), fr(974), 0.04)
    cue(974, "pivotpac.com", "sfx")

    verb = Pedalboard([Reverb(room_size=0.6, damping=0.6, wet_level=0.22, dry_level=0.85, width=0.9)])
    tight = Pedalboard([Reverb(room_size=0.25, damping=0.7, wet_level=0.10, dry_level=0.95, width=0.6)])
    out = verb(s.astype(np.float32), SR) + tight(dry.astype(np.float32), SR)
    out = out.astype(np.float64)
    # Keep everything out of the sub-rumble zone
    out = hp(out, 45, order=4)
    fo = int(0.5 * SR)
    out[:, -fo:] *= np.linspace(1, 0, fo) ** 2
    return out


def master(x, target_lufs):
    meter = pyln.Meter(SR)
    lufs = meter.integrated_loudness(x.T)
    x = x * 10 ** ((target_lufs - lufs) / 20)
    board = Pedalboard([Compressor(threshold_db=-14, ratio=2.0, attack_ms=15, release_ms=200), Limiter(threshold_db=-1.5, release_ms=120)])
    y = board(x.astype(np.float32), SR).astype(np.float64)
    lufs2 = meter.integrated_loudness(y.T)
    y = y * 10 ** ((target_lufs - lufs2) / 20)
    peak = np.max(np.abs(y))
    ceiling = 10 ** (-1.5 / 20)  # sample-peak margin so the AAC encode stays under -1 dBTP
    if peak > ceiling:
        y = y * ceiling / peak
    return y


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out_dir, exist_ok=True)
    music = build_music()
    sfx = build_sfx()
    # Balance before mastering: the bed sits under the hits
    meter = pyln.Meter(SR)
    music *= 10 ** ((-22 - meter.integrated_loudness(music.T)) / 20)
    sfx *= 10 ** ((-24 - meter.integrated_loudness(sfx.T)) / 20)
    mix = master(music + sfx, -16.0)
    for name, x in (("music", music), ("sfx", sfx), ("mix", mix)):
        sf.write(os.path.join(out_dir, f"{name}.wav"), x.T.astype(np.float32), SR, subtype="PCM_24")
    with open(os.path.join(out_dir, "cues.json"), "w") as fh:
        json.dump(sorted(CUES, key=lambda c: c["frame"]), fh, indent=1)
    print("mix LUFS", round(meter.integrated_loudness(mix.T), 2), "peak dBFS", round(20 * np.log10(np.max(np.abs(mix))), 2))


if __name__ == "__main__":
    main()
