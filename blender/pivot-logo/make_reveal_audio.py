"""
Sound design for the PIVOT Reels reveal, built from the animation itself.

Reads renders/reels/reveal_timing.json (written by build_pivot_logo.py
--timing) and writes renders/reels/pivot_reveal_sfx.wav (48 kHz, 24-bit
stereo, same length as the video). Needs only Python 3 and numpy.

    python3 make_reveal_audio.py

Layers, in order:
  Spin      Air whoosh that pulses each time a long arm passes. Pitch and
            level follow the star's spin speed, so it winds down with it.
  Ratchet   A tick every 30 degrees of rotation, from a fast freewheel buzz
            down to single ticks as the star slows.
  Lock      On the lock frame: a sharp metal click, a bolt-like clack, a low
            knock you can hear on a phone speaker, and a gold bell tone
            (E5) that rings out under the rest of the reveal.
  Ring      A soft shimmer that rises as the O draws itself, split left and
            right like the two halves of the ring.
  Letters   A soft push for each letter, panned to where it sits.
  Tagline   Five quiet chime notes (E major pentatonic) that follow the wipe
            from left to right.
  Bed       A soft warm chord (E major) that swells after the lock and fades out by
            the last frame, so the 2-second hold is not dead air.

Mastered to about -15 LUFS with peaks under -1 dBFS (Instagram plays
Reels at about -14 LUFS).
"""

import json
import math
import os
import subprocess
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TIMING = os.path.join(HERE, "renders", "reels", "reveal_timing.json")
OUT_WAV = os.path.join(HERE, "renders", "reels", "pivot_reveal_sfx.wav")

SR = 48000
TICK_EVERY_DEG = 30.0
LOCK_TONE_HZ = 659.26          # E5
TARGET_LUFS = -15.0
CEILING_DB = -1.2

# Mix: each layer is normalized to a peak of 1.0, then scaled by these (dB)
MIX = {
    "spin": -15.0,
    "ratchet": -11.0,
    "lock_hit": 0.0,
    "lock_knock": -4.0,
    "lock_tone": -9.0,
    "ring": -23.0,
    "letters": -19.0,
    "chimes": -25.0,
    "bed": -29.0,
}
REVERB_SEND = {
    "spin": 0.10, "ratchet": 0.12, "lock_hit": 0.20, "lock_knock": 0.03,
    "lock_tone": 0.30, "ring": 0.25, "letters": 0.15, "chimes": 0.40, "bed": 0.25,
}

rng = np.random.default_rng(1981)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def db(x):
    return 10 ** (x / 20.0)


def pan_gains(p):
    """Equal-power pan, p from -1 (left) to 1 (right)."""
    a = (np.clip(p, -1, 1) + 1) * math.pi / 4
    return np.cos(a), np.sin(a)


def place(buf, sig, t0, pan=0.0, gain=1.0):
    """Mix a mono or stereo signal into the stereo buffer at time t0."""
    i0 = int(round(t0 * SR))
    if sig.ndim == 1:
        gl, gr = pan_gains(pan)
        sig = np.stack([sig * gl, sig * gr])
    if i0 < 0:
        sig, i0 = sig[:, -i0:], 0
    n = min(sig.shape[1], buf.shape[1] - i0)
    if n > 0:
        buf[:, i0:i0 + n] += gain * sig[:, :n]


def modes(dur, partials, attack=0.0005):
    """Sum of decaying sines: partials = [(freq, amp, tau), ...]."""
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for f, a, tau in partials:
        out += a * np.exp(-t / tau) * np.sin(2 * math.pi * f * t + rng.uniform(0, 2 * math.pi))
    if attack > 0:
        out *= np.clip(t / attack, 0, 1)
    # Fade the last 25% so a long ring never ends in a click
    fade = int(len(t) * 0.25)
    out[-fade:] *= 0.5 + 0.5 * np.cos(np.linspace(0, math.pi, fade))
    return out


def spectral_filter(x, shape):
    """Static filter: shape(freqs) gives the gain per frequency."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X * shape(f), len(x))


def band(fc, octaves):
    """Gaussian band-pass in log frequency."""
    def shape(f):
        lf = np.log2(np.maximum(f, 1.0) / fc)
        return np.exp(-0.5 * (lf / octaves) ** 2)
    return shape


def highpass(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** (2 * order))


def lowpass(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order))


def stft_filter(x, gain_at, n=2048, hop=512):
    """Time-varying filter. gain_at(times, freqs) -> (frames, bins) gains."""
    win = np.hanning(n + 1)[:-1]
    xp = np.concatenate([np.zeros(n), x, np.zeros(n)])
    count = (len(xp) - n) // hop + 1
    idx = np.arange(n)[None, :] + hop * np.arange(count)[:, None]
    frames = xp[idx] * win
    spec = np.fft.rfft(frames, axis=1)
    centers = (hop * np.arange(count) + n / 2 - n) / SR
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec *= gain_at(centers, freqs)
    out_frames = np.fft.irfft(spec, n, axis=1) * win
    y = np.zeros(len(xp))
    np.add.at(y, idx, out_frames)
    y /= 1.5  # Hann analysis and synthesis at 75% overlap sum to 1.5
    return y[n:n + len(x)]


def normalize(x):
    peak = np.max(np.abs(x))
    return x / peak if peak > 0 else x


def reverb_ir(rt60=1.5, length=2.2, predelay=0.012):
    n = int(length * SR)
    t = np.arange(n) / SR
    ir = np.zeros((2, n))
    for ch in range(2):
        tail = rng.standard_normal(n) * np.exp(-6.91 * t / rt60)
        tail = spectral_filter(tail, lowpass(5200, 1))
        tail *= np.clip((t - predelay) / 0.03, 0, 1)
        # A few early reflections
        for d, a in ((0.017, 0.5), (0.023, 0.38), (0.031, 0.3), (0.043, 0.22)):
            tail[int((d + 0.002 * ch) * SR)] += a * (1 if ch == 0 else -1)
        ir[ch] = tail / np.sqrt(np.sum(tail ** 2))
    return ir


def convolve(x, h):
    n = len(x) + len(h) - 1
    size = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(h, size), size)[:len(x)]


# --------------------------------------------------------------------------
# Timing
# --------------------------------------------------------------------------
class Timeline:
    def __init__(self, path):
        d = json.load(open(path))
        self.d = d
        self.fps = d["fps"]
        self.duration = d["frame_end"] / self.fps
        self.n = int(round(self.duration * SR))
        self.frames = 1 + d["step"] * np.arange(len(d["curves"]["star_rot_z"]))
        self.curves = {k: np.asarray(v) for k, v in d["curves"].items()}
        self.beats = d["beats"]
        self.half_w = d["frame_w"] / 2

    def t(self, frame):
        """Time a frame first appears on screen."""
        return (frame - 1) / self.fps

    def curve(self, name, times):
        return np.interp(1 + np.asarray(times) * self.fps, self.frames, self.curves[name])

    def screen_pan(self, x, times):
        return np.clip((x - self.curve("cam_x", times)) / self.half_w, -1, 1)


# --------------------------------------------------------------------------
# Layers
# --------------------------------------------------------------------------
def layer_spin(tl):
    t = np.arange(tl.n) / SR
    theta = tl.curve("star_rot_z", t)
    omega = np.abs(np.gradient(theta, 1 / SR))
    t_lock = tl.t(tl.beats["lock"])
    omega[t >= t_lock] = 0.0
    w_max = omega.max()
    scale = tl.curve("star_scale", t)

    def gain_at(times, freqs):
        th = tl.curve("star_rot_z", times)
        w = np.abs(np.gradient(th, times)) if len(times) > 1 else np.zeros_like(times)
        w[times >= t_lock] = 0.0
        r = np.clip(w / w_max, 0, 1)
        fc = 380 * (1 + 6.5 * r)
        lf = np.log2(np.maximum(freqs[None, :], 1.0) / fc[:, None])
        return np.exp(-0.5 * (lf / 0.85) ** 2) * (r[:, None] ** 0.7)

    out = np.zeros((2, tl.n))
    # Four long arms: one "whoom" each time an arm sweeps past
    am = 0.4 + 0.6 * (0.5 + 0.5 * np.cos(4 * theta)) ** 1.5
    appear = np.clip(scale / 1.0, 0, 1) ** 0.5
    cut = np.clip((t_lock - t) / 0.006, 0, 1)
    pan = tl.screen_pan(tl.curve("star_x", t), t)
    gl, gr = pan_gains(pan * 0.6)
    for ch, g in enumerate((gl, gr)):
        noise = rng.standard_normal(tl.n)
        out[ch] = stft_filter(noise, gain_at) * am * appear * cut * g
    return normalize(out)


def tick_sound(variant):
    detune = 1.0 + (0.04 if variant else -0.03) + rng.uniform(-0.015, 0.015)
    dur = 0.03
    n = int(dur * SR)
    t = np.arange(n) / SR
    click = rng.standard_normal(n) * np.exp(-t / 0.0006)
    click = np.diff(click, prepend=0.0) * 0.6
    body = modes(dur, [(2350 * detune, 0.6, 0.009), (3900 * detune, 0.45, 0.006),
                       (5600 * detune, 0.3, 0.0035), (980 * detune, 0.22, 0.004)], attack=0.0002)
    return normalize(click + body)


def layer_ratchet(tl):
    fine = np.arange(0, tl.t(tl.beats["lock"]), 1 / 4000)
    deg = np.degrees(tl.curve("star_rot_z", fine))
    t_lock = tl.t(tl.beats["lock"])
    out = np.zeros((2, tl.n))
    # Speed at each tick, for level: ticks get clearer as the star slows
    speed = np.abs(np.gradient(deg, fine))
    s_max = speed.max()
    steps = np.floor(deg / TICK_EVERY_DEG)
    crossings = np.nonzero(np.diff(steps) != 0)[0]
    for i, c in enumerate(crossings):
        tc = fine[c + 1]
        if tc > t_lock - 0.045 or tc < 0.03:
            continue
        r = speed[c] / s_max
        appear = min(1.0, tl.curve("star_scale", [tc])[0]) ** 0.5
        g = appear * (0.35 + 0.65 * (1 - r)) * rng.uniform(0.88, 1.0)
        pan = tl.screen_pan(tl.curve("star_x", [tc])[0], [tc])[0] * 0.6 + (0.08 if i % 2 else -0.08)
        place(out, tick_sound(i % 2), tc, pan, g)
    return normalize(out)


def layer_lock(tl):
    t_lock = tl.t(tl.beats["lock"])
    hit = np.zeros((2, tl.n))
    knock = np.zeros((2, tl.n))
    tone = np.zeros((2, tl.n))

    # Sharp click and a bolt-like metal clack
    n = int(0.4 * SR)
    t = np.arange(n) / SR
    click = rng.standard_normal(n) * np.exp(-t / 0.0005)
    click = spectral_filter(click, highpass(2500, 2))
    clack = modes(0.4, [(1180, 0.7, 0.06), (1735, 0.55, 0.045), (2640, 0.45, 0.03),
                        (3960, 0.35, 0.02), (5210, 0.25, 0.012)], attack=0.0003)
    air = spectral_filter(rng.standard_normal(n), band(1600, 1.2)) * np.exp(-t / 0.05)
    hit_sig = normalize(click) * 1.0 + normalize(clack) * 0.75 + normalize(air) * 0.25
    place(hit, hit_sig, t_lock)

    # Low knock: pitch drop from 170 to 95 Hz, a 230 Hz knock for phone
    # speakers, and a sub for headphones
    n = int(0.8 * SR)
    t = np.arange(n) / SR
    f = 95 + 75 * np.exp(-t / 0.025)
    phase = 2 * math.pi * np.cumsum(f) / SR
    thump = np.sin(phase) * np.exp(-t / 0.09)
    mid = np.sin(2 * math.pi * 230 * t) * np.exp(-t / 0.04) * 0.4
    sub = np.sin(2 * math.pi * 52 * t) * np.exp(-t / 0.15) * np.clip(t / 0.004, 0, 1) * 0.25
    knock_sig = (thump + mid + sub) * np.clip(t / 0.0008, 0, 1)
    place(knock, knock_sig, t_lock)

    # Gold bell tone that rings out (slightly detuned pair for shimmer)
    f0 = LOCK_TONE_HZ
    ring_out = tl.duration - t_lock
    bell = modes(ring_out, [(f0, 1.0, 1.5), (f0 * 1.0023, 0.5, 1.5), (f0 * 2.0, 0.42, 0.85),
                       (f0 * 2.76, 0.30, 0.45), (f0 * 4.07, 0.16, 0.25), (f0 * 5.40, 0.12, 0.15),
                       (f0 * 0.5, 0.35, 1.2)], attack=0.002)
    bell2 = modes(ring_out, [(f0, 1.0, 1.5), (f0 * 0.9978, 0.5, 1.5), (f0 * 2.0, 0.42, 0.85),
                        (f0 * 2.76, 0.30, 0.45), (f0 * 4.07, 0.16, 0.25), (f0 * 5.40, 0.12, 0.15),
                        (f0 * 0.5, 0.35, 1.2)], attack=0.002)
    place(tone, np.stack([bell, bell2]) * 0.7, t_lock + 0.004)
    return normalize(hit), normalize(knock), normalize(tone)


def layer_ring(tl):
    a, b = tl.beats["ring"]
    t0, t1 = tl.t(a), tl.t(b)
    t = np.arange(tl.n) / SR

    def gain_at(times, freqs):
        pp = tl.curve("ring_reveal", times)
        sp = np.gradient(pp, times)
        sp = np.clip(sp / max(np.max(sp), 1e-9), 0, 1)
        fc = 2500 + 4000 * pp
        lf = np.log2(np.maximum(freqs[None, :], 1.0) / fc[:, None])
        return np.exp(-0.5 * (lf / 0.6) ** 2) * sp[:, None] ** 0.8

    out = np.zeros((2, tl.n))
    for ch in range(2):
        out[ch] = stft_filter(rng.standard_normal(tl.n), gain_at)
    # Starts in the middle and widens as the two halves draw down the sides
    width = np.clip((t - t0) / max(t1 - t0, 1e-6), 0, 1)
    mid = (out[0] + out[1]) / 2
    out[0] = mid * (1 - width) + out[0] * width
    out[1] = mid * (1 - width) + out[1] * width
    return normalize(out)


def layer_letters(tl):
    out = np.zeros((2, tl.n))
    pitch = {"T": 1.0, "V": 0.94, "I": 0.89, "P": 0.84}
    for ch, info in tl.d["letters"].items():
        t0 = tl.t(info["start"])
        dur = (info["end"] - info["start"]) / tl.fps
        n = int((dur + 0.3) * SR)
        t = np.arange(n) / SR
        u = np.clip(t / dur, 0, 1)
        vel = (1 - u) ** 2                     # cubic ease-out speed
        env = vel ** 1.2 * np.clip(t / 0.012, 0, 1)
        k = pitch[ch]
        push = spectral_filter(rng.standard_normal(n), band(420 * k, 0.9)) * env
        thump = (np.sin(2 * math.pi * 82 * k * t) + 0.45 * np.sin(2 * math.pi * 164 * k * t)) \
            * np.exp(-t / 0.11) * np.clip(t / 0.006, 0, 1)
        sig = normalize(push) * 0.8 + normalize(thump) * 0.55
        pan = tl.screen_pan(info["x"], [t0])[0] * 0.8
        place(out, sig, t0, pan)
    return normalize(out)


def layer_chimes(tl):
    a, b = tl.beats["tagline"]
    out = np.zeros((2, tl.n))
    t = np.arange(int(tl.t(a) * SR), int(tl.t(b + 4) * SR)) / SR
    q = tl.curve("tagline_reveal", t)
    notes = [659.26, 739.99, 830.61, 987.77, 1318.51]   # E5 F#5 G#5 B5 E6
    for i, f in enumerate(notes):
        thresh = 0.1 + 0.8 * i / (len(notes) - 1)
        hit = np.nonzero(q >= thresh)[0]
        if not len(hit):
            continue
        tc = t[hit[0]]
        sig = modes(1.6, [(f, 1.0, 0.7), (f * 2.0, 0.25, 0.35), (f * 2.76, 0.12, 0.18),
                          (f * 1.0019, 0.5, 0.7)], attack=0.003)
        place(out, sig, tc, pan=-0.75 + 1.5 * thresh, gain=0.8 + 0.2 * i / len(notes))
    # Soft swish under the wipe
    full_t = np.arange(tl.n) / SR

    def gain_at(times, freqs):
        qq = tl.curve("tagline_reveal", times)
        sp = np.gradient(qq, times)
        sp = np.clip(sp / max(np.max(sp), 1e-9), 0, 1)
        lf = np.log2(np.maximum(freqs[None, :], 1.0) / 5000)
        return np.exp(-0.5 * (lf / 0.7) ** 2) * sp[:, None]

    swish = stft_filter(rng.standard_normal(tl.n), gain_at)
    qq = tl.curve("tagline_reveal", full_t)
    gl, gr = pan_gains(-0.75 + 1.5 * qq)
    out[0] += normalize(swish) * gl * 0.35
    out[1] += normalize(swish) * gr * 0.35
    return normalize(out)


def layer_bed(tl):
    t_lock = tl.t(tl.beats["lock"])
    t = np.arange(tl.n) / SR
    rise = np.clip((t - t_lock) / 1.2, 0, 1) ** 2
    fall = np.clip((tl.duration - t) / 1.4, 0, 1)
    env = rise * fall * (t >= t_lock)
    out = np.zeros((2, tl.n))
    chord = [(246.94, 1.0), (329.63, 0.8), (415.30, 0.45), (493.88, 0.35)]  # B3 E4 G#4 B4
    for ch in range(2):
        sig = np.zeros(tl.n)
        for f, a in chord:
            det = 1 + (0.0015 if ch else -0.0015)
            sig += a * np.sin(2 * math.pi * f * det * t + rng.uniform(0, 6.28))
        trem = 1 + 0.08 * np.sin(2 * math.pi * 0.7 * t + ch)
        air = spectral_filter(rng.standard_normal(tl.n), band(900, 1.0)) * 0.15
        out[ch] = (sig * trem + air) * env
    return normalize(out)


# --------------------------------------------------------------------------
# Mastering
# --------------------------------------------------------------------------
def limiter(x, ceiling, lookahead=0.002, release=0.08):
    peak = np.max(np.abs(x), axis=0)
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-12))
    la = int(lookahead * SR)
    # Look-ahead: the gain drops before the peak arrives
    padded = np.concatenate([need, np.ones(la)])
    win_min = need.copy()
    for i in range(1, la + 1):
        np.minimum(win_min, padded[i:i + len(need)], out=win_min)
    coef = math.exp(-1 / (release * SR))
    g = np.empty_like(win_min)
    cur = 1.0
    for i, target in enumerate(win_min):
        cur = target if target < cur else target + (cur - target) * coef
        g[i] = cur
    return x * g


def measure_lufs(path):
    res = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True)
    lines = res.stderr.splitlines()
    lufs = peak = None
    for i, ln in enumerate(lines):
        if ln.strip().startswith("I:") and "LUFS" in ln:
            lufs = float(ln.split()[1])
        if ln.strip().startswith("Peak:") and "dBFS" in ln:
            peak = float(ln.split()[1])
    return lufs, peak


def write_wav(path, x):
    data = np.clip(x.T, -1, 1)
    ints = np.round(data * (2 ** 23 - 1)).astype("<i4")
    raw = ints.astype("<i4").tobytes()
    # Keep the low three bytes of each 32-bit sample
    b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(b)


def main():
    tl = Timeline(TIMING)
    print(f"[PAC] {tl.duration:.3f} s, lock at {tl.t(tl.beats['lock']):.3f} s")
    lock_hit, lock_knock, lock_tone = layer_lock(tl)
    layers = {
        "spin": layer_spin(tl),
        "ratchet": layer_ratchet(tl),
        "lock_hit": lock_hit,
        "lock_knock": lock_knock,
        "lock_tone": lock_tone,
        "ring": layer_ring(tl),
        "letters": layer_letters(tl),
        "chimes": layer_chimes(tl),
        "bed": layer_bed(tl),
    }
    dry = np.zeros((2, tl.n))
    send = np.zeros((2, tl.n))
    for name, sig in layers.items():
        dry += sig * db(MIX[name])
        send += sig * db(MIX[name]) * REVERB_SEND[name]
    ir = reverb_ir()
    wet = np.stack([convolve(send[0], ir[0]), convolve(send[1], ir[1])])
    mix = dry + wet
    mix = np.stack([spectral_filter(ch, highpass(40, 2)) for ch in mix])
    # Fade the very end so the loop back to the start is clean
    tail = int(0.05 * SR)
    mix[:, -tail:] *= np.linspace(1, 0, tail)

    # Two-pass loudness: measure, set gain, limit, measure again
    ceiling = db(CEILING_DB)
    tmp = OUT_WAV + ".tmp.wav"
    write_wav(tmp, limiter(mix / np.max(np.abs(mix)) * 0.5, ceiling))
    lufs, _ = measure_lufs(tmp)
    gain = 0.5 * db(TARGET_LUFS - lufs)
    for _ in range(3):
        out = limiter(mix / np.max(np.abs(mix)) * gain, ceiling)
        write_wav(tmp, out)
        lufs, peak = measure_lufs(tmp)
        if abs(lufs - TARGET_LUFS) < 0.3:
            break
        gain *= db(TARGET_LUFS - lufs)
    os.replace(tmp, OUT_WAV)
    print(f"[PAC] wrote {OUT_WAV}: {lufs:.1f} LUFS, sample peak {peak:.1f} dBFS")


if __name__ == "__main__":
    main()
