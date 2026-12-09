# Finish and deliver

Read this for phases 6 and 7: encode, QA, save, send.

## Encode

```bash
bash scripts/encode.sh /tmp/<slug>/frames /tmp/<slug>/audio/mix_vo.wav motion/<slug>/export/<slug>.mp4
```

H.264 high at CRF 16, BT.709 tagged, yuv420p, AAC 256k 48 kHz, faststart. CRF 16 keeps the navy gradients and gold glows free of banding. A 34 s piece is about 24 MB. For a splice, point it at the `final/` folder of symlinks.

## QA (every time, before Evan sees it)

```bash
python3 scripts/qa.py motion/<slug>/export/<slug>.mp4 --narration narration-lines.txt --sheet /tmp/<slug>/sheet.png
```

- Every line must PASS: 1080 x 1350, 30 fps, h264 yuv420p, audio as long as the picture, -14 LUFS plus or minus 1, true peak at or under -1.0 dBTP, no black stretches, narration reads back.
- Look at the contact sheet yourself (Read the PNG): one frame per second, every scene in order, no missing text, no stray motes over words.
- If a check fails, fix it and run QA again. Report what QA said, not what you expected.

## Save

1. Thumbnail: `export/<slug>-thumbnail.png` (the hook stat fully lit).
2. Docs: fill in README.md (files, rebuild commands, the score in two sentences, stat sources), narration-script.md (the take table), onscreen-copy.md and linkedin-post.md (both ship-gated).
3. Commit the project folder (build.py, the .blend, audio scripts, vo-picks.json, the recording, export MP4 and thumbnail, docs, storyboard, fonts) and push to the session's working branch. Never commit frames. No street address, email or model name in commit messages. Do not open a pull request unless Evan asks.
4. Google Drive: Evan keeps finals in the Drive folder **PAC Motion Studio Media**. Make a subfolder per video ("<Title> (Final)") with the Drive connector and upload the thumbnail. The connector refuses files over about 7 MB, so the MP4 cannot go up that way: give Evan the folder link and the steps to drag the MP4 in from the file card (on a phone: Drive app, open the folder, +, Upload). Do not shrink the video to squeeze it under the limit; a 70% bitrate cut shows as banding in the dark gradients.

## Send

- Send the MP4 with SendUserFile, display render, a one-line caption.
- Reply in Evan's preferred shape: the hard truth first (what's good, what was cut or changed and why), a short table (picks or changes), the levels, open decisions, then one direct challenge (usually: post it, and what to watch in the first hour).
- Keep the reply plain: no em dashes, no filler.

## Spectrogram check (optional)

When a mix sounds wrong in numbers (a hit buried, the bed too loud), draw it: a log-frequency spectrogram of mix.wav with a vertical line at every cue in cues.json and the short-term loudness of music, sfx and mix under it. Ten lines of scipy and PIL. It makes a masked hit or a pumping duck obvious at a glance.
