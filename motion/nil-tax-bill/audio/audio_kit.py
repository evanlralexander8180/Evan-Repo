"""Synth kit for PAC motion graphics: score, sound effects, cue sheet, master.

Everything is synthesized, so there is nothing to license. A project's
audio/build_audio.py imports this, writes build_music() and build_sfx() with
each cue placed on the frame where its visual hit lands, then calls render().

    import audio_kit as K
    K.setup(frames=1020, fps=30, seed=98)
    def build_music(): m = K.track(); K.chord(m, ["D3", "A3", "E4"], 0, K.fr(120), 0.26); ...; return K.music_finish(m)
    def build_sfx():   s, dry = K.track(), K.track(); K.place(dry, K.thump(), K.fr(8), 0.3); ...; return K.sfx_finish(s, dry)
    K.render(build_music, build_sfx, out_dir)

Writes music.wav, sfx.wav, mix.wav (both, -16 LUFS) and cues.json.
Deterministic: same input, same output. Needs numpy, scipy, pedalboard,
pyloudnorm, soundfile.

Rules baked in (each one fixed a real problem):
- thump() never goes below 52 Hz and carries a mid knock: phone speakers
  cannot play deep sub, it only eats headroom and the hit vanishes on a phone.
- music_finish() dips 1.8-4.2 kHz a little so narration has a pocket, and
  high-passes at 38 Hz. sfx_finish() high-passes at 45 Hz.
- pad_voice() drifts pitch through integrated phase, not a growing phase
  offset (that bug made the vibrato get wider every second).
"""
import json
import os

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from pedalboard import Compressor, Limiter, Pedalboard, Reverb
from scipy.signal import butter, sosfilt

SR = 48000
FPS = 30
N = int(round(1020 / FPS * SR))
RNG = np.random.default_rng(0)
CUES = []


def setup(frames, fps=30, seed=0):
    """Total frame count of the video (last frame + 1), frame rate, and the seed for RNG."""
    global FPS, N, RNG
    FPS = fps
    N = int(round(frames / fps * SR))
    RNG = np.random.default_rng(seed)
    CUES.clear()


def fr(f):
    """Frame number to seconds."""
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


def cue(frame, name, layer):
    """Log a cue for cues.json (layer: 'music' or 'sfx')."""
    CUES.append({"frame": frame, "time": round(fr(frame), 3), "cue": name, "layer": layer})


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


# ------------------------------------------------------------------ music instruments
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
    """Pad chord from t0 to t1 seconds (plus release). Give each chord its own seed."""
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


def pulse(buf, start, stop, beat, roots, g0=0.10, g1=0.26):
    """Soft low pulse from frame start to stop, one hit every `beat` frames, growing g0 -> g1.
    roots: [(frame, note), ...] the root changes; a None note keeps the last one.
    Pick beat so the big visual hits land on it (97.3 BPM at 30 fps = 18.5 frames)."""
    f = float(start)
    k = 0
    while f < stop:
        root = [r for b, r in roots if b <= f and r][-1]
        prog = (f - start) / (stop - start)
        g = g0 + (g1 - g0) * prog
        accent = 1.25 if k % 4 == 0 else 1.0
        n = int(0.45 * SR)
        t = np.arange(n) / SR
        fq = hz(root) * 2 * (1 + 0.6 * np.exp(-t / 0.02))
        ph = 2 * np.pi * np.cumsum(fq) / SR
        body = (np.sin(ph) + 0.5 * np.sin(2 * ph) * np.exp(-t / 0.08) + 0.22 * np.sin(3 * ph) * np.exp(-t / 0.05)) * np.exp(-t / 0.16)
        place(buf, body, fr(f), g * accent)
        f += beat
        k += 1


# ------------------------------------------------------------------ sound effects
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
    """Mono signal to stereo, panning p0 -> p1 over its length (camera moves)."""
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
    """Grainy cracking that speeds up from density0 to density1 grains per second."""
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


def camera_move(buf, frame, frames=32, seed=0, gain=0.12):
    """The standard soft whoosh for a camera move between stations, panning left to right."""
    place(buf, pan_glide(whoosh(fr(frames), 250, 900, seed=seed), -0.6, 0.6), fr(frame), gain)


# ------------------------------------------------------------------ finishing
def music_finish(m):
    """Hall reverb, a small dip in the voice band, rumble cut, fade out the last 0.5 s."""
    board = Pedalboard([Reverb(room_size=0.88, damping=0.55, wet_level=0.32, dry_level=0.78, width=1.0)])
    m = board(m.astype(np.float32), SR).astype(np.float64)
    # keep the 1.5 to 4 kHz voice band a little open for narration
    m = m - 0.15 * bp(m, 1800, 4200)
    m = hp(m, 38, order=4)
    fo = int(0.5 * SR)
    m[:, -fo:] *= np.linspace(1, 0, fo) ** 2
    return m


def sfx_finish(s, dry):
    """Room reverb on s, a tight short room on dry (impacts), rumble cut, end fade."""
    verb = Pedalboard([Reverb(room_size=0.6, damping=0.6, wet_level=0.22, dry_level=0.85, width=0.9)])
    tight = Pedalboard([Reverb(room_size=0.25, damping=0.7, wet_level=0.10, dry_level=0.95, width=0.6)])
    out = verb(s.astype(np.float32), SR) + tight(dry.astype(np.float32), SR)
    out = out.astype(np.float64)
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


def render(build_music, build_sfx, out_dir, music_lufs=-22, sfx_lufs=-24, mix_lufs=-16.0):
    """Build both layers, balance (bed under the hits), master, write wavs and cues.json."""
    os.makedirs(out_dir, exist_ok=True)
    music = build_music()
    sfx = build_sfx()
    meter = pyln.Meter(SR)
    music *= 10 ** ((music_lufs - meter.integrated_loudness(music.T)) / 20)
    sfx *= 10 ** ((sfx_lufs - meter.integrated_loudness(sfx.T)) / 20)
    mix = master(music + sfx, mix_lufs)
    for name, x in (("music", music), ("sfx", sfx), ("mix", mix)):
        sf.write(os.path.join(out_dir, f"{name}.wav"), x.T.astype(np.float32), SR, subtype="PCM_24")
    with open(os.path.join(out_dir, "cues.json"), "w") as fh:
        json.dump(sorted(CUES, key=lambda c: c["frame"]), fh, indent=1)
    print("mix LUFS", round(meter.integrated_loudness(mix.T), 2), "peak dBFS", round(20 * np.log10(np.max(np.abs(mix))), 2))
    return music, sfx, mix
