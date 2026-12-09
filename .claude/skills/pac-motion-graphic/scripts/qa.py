"""Check a finished motion graphic before it goes to Evan.

    python3 qa.py VIDEO.mp4 [--narration narration.txt] [--sheet contact-sheet.png]

Checks the file against the delivery spec and prints PASS/WARN/FAIL per line:
1080 x 1350, 30 fps, H.264 yuv420p, AAC 48 kHz, audio as long as the picture,
-14 LUFS integrated (+-1), true peak at or under -1.0 dBTP, no black or frozen
stretches, size. --sheet writes one frame per second as a contact sheet to look
at (Read the PNG). --narration (one line per narration line) transcribes the
final mix with Whisper and compares it to the script, which proves every line
survived the cut, the ducking and the encode.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ok = True


def say(level, msg):
    global ok
    if level == "FAIL":
        ok = False
    print(f"{level:4}  {msg}")


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("video")
    p.add_argument("--narration")
    p.add_argument("--sheet")
    a = p.parse_args()

    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", a.video]).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    num, den = map(int, v["r_frame_rate"].split("/"))
    fps = num / den
    vdur = float(v.get("duration", info["format"]["duration"]))
    size_mb = int(info["format"]["size"]) / 1e6
    say("PASS" if (v["width"], v["height"]) == (1080, 1350) else "WARN", f"frame {v['width']} x {v['height']} (LinkedIn feed wants 1080 x 1350, 4:5)")
    say("PASS" if abs(fps - 30) < 0.01 else "WARN", f"{fps:g} fps")
    say("PASS" if v["codec_name"] == "h264" and v.get("pix_fmt") == "yuv420p" else "FAIL", f"video {v['codec_name']} {v.get('pix_fmt')}")
    say("PASS" if v.get("color_primaries") == "bt709" else "WARN", f"color tags {v.get('color_primaries')}/{v.get('color_transfer')}")
    say("PASS" if 15 <= vdur <= 60 else "WARN", f"length {vdur:.2f} s")
    if not au:
        say("FAIL", "no audio track")
    else:
        adur = float(au.get("duration", vdur))
        say("PASS" if au["codec_name"] == "aac" and au["sample_rate"] == "48000" else "WARN", f"audio {au['codec_name']} {au['sample_rate']} Hz {au.get('channels')} ch")
        say("PASS" if abs(adur - vdur) < 0.1 else "FAIL", f"audio {adur:.2f} s vs picture {vdur:.2f} s")
        e = run(["ffmpeg", "-nostats", "-i", a.video, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
        summary = e[e.rfind("Summary:"):]
        lufs = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))
        tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary).group(1))
        say("PASS" if abs(lufs + 14) <= 1 else "FAIL", f"loudness {lufs} LUFS (target -14)")
        say("PASS" if tp <= -1.0 else "FAIL", f"true peak {tp} dBTP (ceiling -1.0)")
    bd = run(["ffmpeg", "-nostats", "-i", a.video, "-map", "0:v", "-vf", "blackdetect=d=0.3:pix_th=0.04", "-an", "-f", "null", "-"]).stderr
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd)
    say("PASS" if not blacks else "WARN", "no black stretches" if not blacks else f"black at {blacks} (missing frames?)")
    fz = run(["ffmpeg", "-nostats", "-i", a.video, "-map", "0:v", "-vf", "freezedetect=n=0.0005:d=1.5", "-an", "-f", "null", "-"]).stderr
    frozen = re.findall(r"freeze_start: ([\d.]+)", fz)
    say("PASS" if not frozen else "WARN", "no frozen stretches over 1.5 s" if not frozen else f"picture frozen from {frozen} s (holds are fine if planned)")
    say("PASS" if size_mb < 200 else "WARN", f"{size_mb:.1f} MB" + (" (over the ~7 MB Google Drive connector limit: Evan uploads it directly)" if size_mb > 7 else ""))

    if a.sheet:
        cols = 6
        n = int(vdur)
        rows = (n + cols - 1) // cols
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", a.video, "-vf",
             f"fps=1,scale=270:-1,drawtext=text='%{{pts\\:hms}}':x=6:y=6:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.5,tile={cols}x{rows}",
             "-frames:v", "1", a.sheet])
        say("PASS" if os.path.exists(a.sheet) else "WARN", f"contact sheet {a.sheet} (one frame per second: look at it)")

    if a.narration:
        sys.path.insert(0, HERE)
        import vo_takes as vt
        x16 = vt.load(a.video, vt.SR16)
        heard = []
        for s0, s1 in vt.chunks(vt.speech_regions(x16), 25.0):
            t = vt.asr(x16, max(s0 - 0.2, 0), s1 + 0.2)
            heard.append(t)
            print(f"      {s0:6.2f}-{s1:6.2f}  {t}")
        ref = vt.normalize(" ".join(l.strip() for l in open(a.narration) if l.strip() and not l.startswith("#")))
        w = vt.wer(ref, vt.normalize(" ".join(heard)))
        say("PASS" if w <= 0.05 else "FAIL", f"narration reads back with word error rate {w:.2f} (0 = word for word)")

    print("RESULT:", "ALL CLEAR" if ok else "FIX THE FAILS")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
