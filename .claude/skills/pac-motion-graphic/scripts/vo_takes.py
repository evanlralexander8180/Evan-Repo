"""Voiceover tools: check a recording, find and score every take of every line, transcribe.

    python3 vo_takes.py check RECORDING
    python3 vo_takes.py find RECORDING SCRIPT_TXT OUT_DIR [--word "pradas=P R AA D AH Z"] [--picks-source source/vo.m4a]
    python3 vo_takes.py transcribe AUDIO [START-END ...]

check       Duration, level, clipping and noise floor, and it stops on a silent file
            (a phone mic blocked by another app records pure digital silence).
find        SCRIPT_TXT has one narration line per line. The recording can hold any
            number of passes and retakes in any order. Every stretch of speech is
            transcribed (Whisper small.en), force-aligned word by word (PocketSphinx),
            and every place a line was read is scored. Writes:
              takes.md          per line: every take ranked, with what Whisper heard
              takes.json        the same, machine-readable, with word times
              picks-draft.json  the top take of each line in vo-picks.json format,
                                "at" left null: set it from the beat sheet
transcribe  Whisper text of a file, whole and per START-END span (seconds). Use it
            on the final mix to prove every line reads back right.

Whisper only takes 30 s at a time, so audio is cut at pauses into chunks under
25 s. Models: $PAC_MOTION_MODELS (default ~/.cache/pac-motion), filled by setup.sh.
The aligner needs every word in its dictionary: acronyms in capitals (NIL, CEO)
are spelled as letters, numbers become words, and anything else unknown is
dropped from the alignment with a warning. Add a pronunciation with --word.

The ranking is a starting point, not the verdict. Read takes.md, then choose with
the rubric in references/voiceover.md: exact words first, then delivery.
"""
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np

SR16 = 16000
SR48 = 48000
MODELS = os.environ.get("PAC_MOTION_MODELS", os.path.expanduser("~/.cache/pac-motion"))
WHISPER = os.path.join(MODELS, "sherpa-onnx-whisper-small.en", "small.en-")


def load(path, sr):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def db(v):
    return 20 * np.log10(max(float(v), 1e-10))


# ------------------------------------------------------------------ check
def check(path, quiet=False):
    x = load(path, SR48)
    dur = len(x) / SR48
    peak = np.max(np.abs(x)) if len(x) else 0.0
    if peak < 1e-4:
        sys.exit(f"SILENT: {path} is {dur:.1f} s of digital silence (peak {db(peak):.0f} dBFS). "
                 "Nothing reached the mic. Ask for a new recording; check the phone's mic permission "
                 "and that no other app had the mic.")
    w = int(0.02 * SR48)
    fr = x[: len(x) // w * w].reshape(-1, w)
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-10)
    floor, speech = np.percentile(rms, 10), np.percentile(rms, 90)
    clipped = int(np.sum(np.abs(x) > 0.999))
    info = {"duration_s": round(dur, 1), "peak_dbfs": round(db(peak), 1), "noise_floor_db": round(float(floor), 1),
            "speech_level_db": round(float(speech), 1), "snr_db": round(float(speech - floor), 1),
            "clipped_samples": clipped}
    if not quiet:
        print(json.dumps(info, indent=1))
        if clipped > 50:
            print("WARNING: clipping. Ask Evan to hold the phone a little further away for the next take.")
        if speech - floor < 25:
            print("WARNING: noisy room (speech is less than 25 dB above the floor). Usable, but a quieter room helps.")
        if speech < -40:
            print("WARNING: very quiet recording. It will clean up, but the noise comes up with it.")
    return x, info


# ------------------------------------------------------------------ text normalization
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def num_words(n):
    if n < 20:
        return [ONES[n]]
    if n < 100:
        return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        return [ONES[n // 100], "hundred"] + (num_words(n % 100) if n % 100 else [])
    if 1100 <= n < 2100 and n % 100:  # years: 2025 -> twenty twenty five
        return num_words(n // 100) + num_words(n % 100)
    return num_words(n // 1000) + ["thousand"] + (num_words(n % 1000) if n % 1000 else [])


def normalize(text):
    """Text to the spoken words the aligner knows: '98%' -> ninety eight percent, 'NIL' -> n i l."""
    out = []
    text = text.replace("%", " percent ").replace("&", " and ").replace("—", " ").replace("–", " ")
    for tok in re.split(r"[\s\-/]+", text):
        tok = tok.strip(".,!?;:\"()[]…“”‘’").replace("’", "'")
        if not tok:
            continue
        m = re.fullmatch(r"(\d+)(?:\.(\d+))?(s|st|nd|rd|th)?", tok)
        if m:
            out += num_words(int(m.group(1)))
            if m.group(2):
                out += ["point"] + [ONES[int(c)] for c in m.group(2)]
            continue
        if re.fullmatch(r"[A-Z]{2,5}s?", tok):  # acronym: spell it
            out += [c.lower() for c in tok.rstrip("s")] + (["s"] if tok.endswith("s") and len(tok) > 2 else [])
            continue
        out.append(tok.lower())
    return out


def wer(ref, hyp):
    r, h = ref, hyp
    d = np.zeros((len(r) + 1, len(h) + 1), int)
    d[:, 0] = range(len(r) + 1)
    d[0, :] = range(len(h) + 1)
    for i in range(1, len(r) + 1):
        for j in range(1, len(h) + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (r[i - 1] != h[j - 1]))
    return d[-1, -1] / max(len(r), 1)


# ------------------------------------------------------------------ speech recognition
_rec = None


def recognizer():
    global _rec
    if _rec is None:
        import sherpa_onnx
        if not os.path.exists(WHISPER + "encoder.int8.onnx"):
            sys.exit(f"Whisper model missing at {WHISPER}*. Run scripts/setup.sh (or set PAC_MOTION_MODELS).")
        _rec = sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=WHISPER + "encoder.int8.onnx", decoder=WHISPER + "decoder.int8.onnx", tokens=WHISPER + "tokens.txt",
            language="en", task="transcribe", num_threads=max(1, (os.cpu_count() or 2)))
    return _rec


def asr(x16, a, b):
    s = recognizer().create_stream()
    s.accept_waveform(SR16, x16[max(int(a * SR16), 0):int(b * SR16)].astype(np.float32))
    recognizer().decode_stream(s)
    return s.result.text.strip()


def speech_regions(x16, min_gap=0.35):
    """[(start, end)] seconds of speech, split at pauses of at least min_gap."""
    w = int(0.02 * SR16)
    fr = x16[: len(x16) // w * w].reshape(-1, w)
    rms = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-10)
    floor, top = np.percentile(rms, 10), np.percentile(rms, 95)
    thr = max(floor + 0.3 * (top - floor), top - 38)
    on = rms > thr
    regs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and on[j]:
                j += 1
            regs.append([i * 0.02, j * 0.02])
            i = j
        else:
            i += 1
    merged = []
    for a, b in regs:
        if merged and a - merged[-1][1] < min_gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged if b - a > 0.12]


def chunks(regs, max_len=25.0):
    """Group speech regions into chunks under max_len, cutting at the pauses."""
    out, cur = [], None
    for a, b in regs:
        if cur and b - cur[0] <= max_len:
            cur[1] = b
        else:
            if cur:
                out.append(tuple(cur))
            cur = [a, b]
    if cur:
        out.append(tuple(cur))
    return out


# ------------------------------------------------------------------ alignment
def align(x16, a, b, words, extra):
    """Force-align words to x16[a:b]. Returns [(word, start, end)] in absolute seconds, '<sil>' for pauses."""
    from pocketsphinx import Decoder
    d = Decoder(samprate=SR16, bestpath=False)
    for w, ph in extra.items():
        d.add_word(w, ph, True)
    known = []
    for w in words:
        try:
            ok = d.lookup_word(w) is not None
        except Exception:
            ok = False
        if ok:
            known.append(w)
        else:
            print(f"  aligner: no pronunciation for '{w}', skipped (add one with --word '{w}=...')")
    if not known:
        return []
    pcm = (np.clip(x16[int(a * SR16):int(b * SR16)], -1, 1) * 32767).astype(np.int16)
    d.set_align_text(" ".join(known))
    d.start_utt()
    d.process_raw(pcm.tobytes(), full_utt=True)
    d.end_utt()
    return [(s.word.split("(")[0], round(a + s.start_frame / 100, 2), round(a + (s.end_frame + 1) / 100, 2))
            for s in d.seg() if s.word not in ("<s>", "</s>")]


# ------------------------------------------------------------------ delivery metrics
def metrics(x48, a, b, last):
    from scipy.ndimage import median_filter
    from scipy.signal import butter, sosfilt
    seg = x48[int(a * SR48):int(b * SR48)]
    lvl = db(np.sqrt(np.mean(seg ** 2)))
    ls = x48[int(last[0] * SR48):int(last[1] * SR48)]
    tail = db(np.sqrt(np.mean(ls ** 2))) - lvl if len(ls) else 0.0
    # pitch: autocorrelation f0 every 10 ms on voiced frames
    w, hop, f0s = int(0.04 * SR48), int(0.01 * SR48), []
    for i in range(0, len(seg) - w, hop):
        f = seg[i:i + w] * np.hanning(w)
        if np.sqrt(np.mean(f ** 2)) < 10 ** (-40 / 20):
            continue
        ac = np.correlate(f, f, "full")[w - 1:]
        lo, hi = int(SR48 / 300), int(SR48 / 70)
        k = lo + np.argmax(ac[lo:hi])
        if ac[k] / ac[0] > 0.5:
            f0s.append(SR48 / k)
    if len(f0s) >= 5:
        st = 12 * np.log2(np.array(f0s) / np.median(f0s))
        f0, rng = round(float(np.median(f0s))), round(float(np.percentile(st, 95) - np.percentile(st, 5)), 1)
    else:
        f0, rng = 0, 0.0
    # mouth clicks: sharp bursts above 5 kHz well over the local level
    hf = sosfilt(butter(4, 5000, "high", fs=SR48, output="sos"), seg)
    ww = int(0.002 * SR48)
    nb = len(hf) // ww
    clicks = 0
    if nb > 40:
        e = 20 * np.log10(np.sqrt((hf[: nb * ww].reshape(-1, ww) ** 2).mean(1)) + 1e-10)
        ev = np.where(e - median_filter(e, 31) > 16)[0]
        clicks = int(np.sum(np.diff(np.r_[-10, ev]) > 3)) if len(ev) else 0
    return round(lvl, 1), round(tail, 1), f0, rng, clicks


# ------------------------------------------------------------------ find
def find(args):
    extra = dict(w.split("=", 1) for w in args.word)
    print("checking", args.recording)
    x48, info = check(args.recording, quiet=True)
    print(json.dumps(info))
    x16 = load(args.recording, SR16)
    lines = [l.strip() for l in open(args.script) if l.strip() and not l.lstrip().startswith("#")]

    regs = speech_regions(x16)
    chs = chunks(regs)
    print(f"{len(regs)} speech regions in {len(chs)} chunks")
    stream = []  # (word, start, end)
    sil = []     # (start, end) pauses inside chunks
    for a, b in chs:
        a0, b0 = max(a - 0.2, 0), min(b + 0.25, len(x16) / SR16)
        text = asr(x16, a0, b0)
        print(f"  {a0:7.2f}-{b0:7.2f}  {text}")
        for w, s, e in align(x16, a0, b0, normalize(text), extra):
            if w == "<sil>":
                sil.append((s, e))
            else:
                stream.append((w, s, e))
    words = [w for w, _, _ in stream]

    # every window of the stream that reads like the line
    cands = {}
    for li, line in enumerate(lines):
        ref = normalize(line)
        m = len(ref)
        found = []
        for i in range(len(words)):
            best = None
            for j in range(i + max(1, m - 4), min(len(words), i + m + 4) + 1):
                d = wer(ref, words[i:j])
                if best is None or d < best[0]:
                    best = (d, j)
            if best and best[0] <= 0.45:
                found.append((best[0], i, best[1]))
        found.sort()
        taken, keep = set(), []
        for d, i, j in found:
            if taken.isdisjoint(range(i, j)):
                keep.append((d, i, j))
                taken.update(range(i, j))
        cands[li] = sorted(keep, key=lambda c: c[1])

    # passes: each read of line 1 starts a new pass (A, B, C...)
    starts = sorted(stream[i][1] for _, i, _ in cands.get(0, []))

    def pass_of(t):
        k = sum(1 for s in starts if s <= t + 0.01)
        return chr(64 + k) if k else "pre"

    report = []
    for li, line in enumerate(lines):
        ref = normalize(line)
        takes = []
        for d, i, j in cands[li]:
            w0, w1 = stream[i], stream[j - 1]
            prev_end = stream[i - 1][2] if i > 0 else 0.0
            next_start = stream[j][1] if j < len(stream) else len(x16) / SR16
            cut0 = round(max(w0[1] - 0.06, (prev_end + w0[1]) / 2), 2)
            cut1 = round(min(w1[2] + 0.12, (w1[2] + next_start) / 2), 2)
            heard = asr(x16, cut0 - 0.1, cut1 + 0.1)
            # Whisper hears a line better with the sentences around it, so a take counts as
            # exact if either hearing (in context or cut out alone) matches the script
            acc = min(wer(ref, normalize(heard)), d)
            lvl, tail, f0, rng, clicks = metrics(x48, w0[1], w1[2], (w1[1], w1[2]))
            pauses = [(round(s, 2), round(e, 2)) for s, e in sil if w0[1] < s and e < w1[2] and e - s >= 0.3]
            takes.append({"pass": pass_of(w0[1]), "start": cut0, "end": cut1, "words": " ".join(words[i:j]),
                          "heard": heard, "wer": round(acc, 2), "wer_in_context": round(d, 2), "level_db": lvl,
                          "tail_db": tail, "f0_hz": f0, "pitch_range_st": rng, "clicks": clicks,
                          "dur": round(cut1 - cut0, 2), "long_pauses": pauses,
                          "word_times": [(w, s, e) for w, s, e in stream[i:j]]})
        if takes:
            med = float(np.median([t["level_db"] for t in takes]))
            for t in takes:
                # lower is better: exact words dominate, then clicks, a trailing last word, flat pitch, a quiet read
                t["score"] = round(100 * t["wer"] + 1.0 * t["clicks"] + 1.5 * max(0.0, -t["tail_db"] - 6)
                                   - 1.0 * t["pitch_range_st"] - 0.5 * (t["level_db"] - med), 1)
            takes.sort(key=lambda t: t["score"])
        report.append({"line": line, "takes": takes})

    os.makedirs(args.out, exist_ok=True)
    json.dump(report, open(os.path.join(args.out, "takes.json"), "w"), indent=1)
    md = [f"# Takes found in {os.path.basename(args.recording)}", "",
          f"{info['duration_s']} s, speech {info['speech_level_db']} dB, noise floor {info['noise_floor_db']} dB, "
          f"{len(starts)} pass(es) detected. Lower score is better. WER is what Whisper heard on the cut "
          "versus the script (0 = exact), the better of the take heard in context and cut out alone; "
          "Heard is the cut alone. Tail is how far the last word drops below the line (under -6 dB trails off).", ""]
    for li, r in enumerate(report):
        md += [f"## L{li + 1}. {r['line']}", ""]
        if not r["takes"]:
            md += ["No take found. Check the transcript chunks above or ask for a pickup line.", ""]
            continue
        md += ["| # | Pass | Cut (s) | WER | Heard | Level | Tail | Pitch range | Clicks | Long pauses | Score |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
        for k, t in enumerate(r["takes"]):
            ps = ", ".join(f"{a}-{b}" for a, b in t["long_pauses"]) or "-"
            md.append(f"| {'**1**' if k == 0 else k + 1} | {t['pass']} | {t['start']}-{t['end']} | {t['wer']} | {t['heard']} | "
                      f"{t['level_db']} | {t['tail_db']:+} | {t['pitch_range_st']} st | {t['clicks']} | {ps} | {t['score']} |")
        md.append("")
    open(os.path.join(args.out, "takes.md"), "w").write("\n".join(md))
    draft = {"source": args.picks_source or os.path.abspath(args.recording), "frames": None, "fps": 30,
             "picks": [{"pieces": [[r["takes"][0]["start"], r["takes"][0]["end"]]], "at": None, "line": r["line"],
                        "take": r["takes"][0]["pass"], "why_take": "", "why_here": ""}
                       for r in report if r["takes"]]}
    json.dump(draft, open(os.path.join(args.out, "picks-draft.json"), "w"), indent=1)
    print("\n".join(md[4:]))
    print("wrote", os.path.join(args.out, "takes.md"), "takes.json", "picks-draft.json")


def transcribe(args):
    x16 = load(args.audio, SR16)
    dur = len(x16) / SR16
    spans = [tuple(map(float, s.split("-"))) for s in args.spans]
    if not spans:
        spans = [(a, min(a + 25.0, dur)) for a in np.arange(0, dur, 25.0)]
        spans = [(max(a - 0.2, 0), b) for a, b in chunks(speech_regions(x16), 25.0)] or spans
    for a, b in spans:
        print(f"{a:7.2f}-{b:7.2f}: {asr(x16, a, b)}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("check")
    c.add_argument("recording")
    f = sp.add_parser("find")
    f.add_argument("recording")
    f.add_argument("script")
    f.add_argument("out")
    f.add_argument("--word", action="append", default=[], help="extra pronunciation, 'word=PH O N E S' (CMU phones)")
    f.add_argument("--picks-source", help="source path to write into picks-draft.json, relative to where vo-picks.json will live")
    t = sp.add_parser("transcribe")
    t.add_argument("audio")
    t.add_argument("spans", nargs="*")
    a = p.parse_args()
    if a.cmd == "check":
        check(a.recording)
    elif a.cmd == "find":
        find(a)
    else:
        transcribe(a)


if __name__ == "__main__":
    main()
