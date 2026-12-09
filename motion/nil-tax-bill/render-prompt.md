Build and render "The 1099 Tax Bill," a PAC motion graphic, with the pac-motion-graphic skill in this repo (.claude/skills/pac-motion-graphic). Read its SKILL.md and references before you start, and use motion/nil-other-98 as the worked example for code, timing and look.

## 0. Get the files

1. Run `git fetch origin claude/nil-tax-motion-1796781084`. If that branch exists, check it out. It has the scaffolded project at motion/nil-tax-bill (ship-gated copy, approved storyboard at storyboard/storyboard.html, narration timing, LinkedIn post) plus two skill updates: the 8-point compass rules and assets/compass-8pt.svg.
2. If it does not exist, check out `claude/blissful-pascal-akx5xn` (it has the skill and nil-other-98), create a branch `claude/nil-tax-motion-render`, run `python3 .claude/skills/pac-motion-graphic/scripts/new_project.py nil-tax-bill "The 1099 Tax Bill"`, and build from the spec below. Everything you need is in this prompt.
3. Note: motion/nil-tax-bill/blender/build.py is still the untouched template (its station A is the 98's demo "Fewer than 2%" hook). Do not render it as is. Replace station A with scenes 01 to 06 below and keep stations D and E.
4. Run `bash .claude/skills/pac-motion-graphic/scripts/setup.sh` and confirm `blender --version` prints Blender 5.3. If the Blender download fails, stop and tell me which host was refused. Do not try another source.

## 1. Decisions already made (do not reopen)

- Storyboard approved, with these changes already in it: 8-point compass everywhere, and an original Protect scene.
- The star is ALWAYS the 8-point compass rose (cardinal star, diagonal star, ring) exactly as templates/build.py station D builds it. Never the 4-point pac-brand compass-mark.svg, in any frame, still or thumbnail.
- Related to The Other 98% in style and taste, not a carbon copy. Same look: navy and gold, dot-grid wall, floating gold motes, bloom, soft-card slabs, Outfit/Doto/JetBrains Mono, per-word text rises, camera glides with motion blur. Do NOT reuse the 98's 2%/98% dot field, NIL coin on pedestal, cracked coin shards, spotlight cone or the CAPITAL/PROOF/RELATIONSHIPS stack.
- The ending is the same as the 98. Keep template stations D and E untouched: the compass drops with its 3-turn spin, lands, rays and glow flare, soft bob, then the camera cranes up while the star spins up into the navy tile, the gold rule draws, PIVOT ATHLETIC CONSULTING settles from wide spacing and pivotpac.com rises in. Only additions are listed in section 3, scenes 07 and 09.
- Voice: I'm laying my own voiceover in myself. Skip phase 5. No voice recording is coming.
- Numbers: $7,400 / $5,652 / $1,775 / $7,427 are a 2026 federal illustration (single filer, $40K profit, no other income, standard deduction and 20% business income deduction). Use them exactly. Do not change them without asking me.
- Keep the "NEXT" tag on Jan 15.
- Every word on screen is already ship-gated. If you change or add ANY on-screen word, run it through the pac-voice-enforcer skill (scripts/ship.py) first and tell me what changed.

## 2. Spec

1080 x 1350, 30 fps, 1,035 frames (34.5 s). Blender 5.3 Cycles CPU, template render settings (14 samples, denoise, motion blur, bloom). Storyboard pixels: origin top-left, headlines at x 80, same sizes and weights as the 98.

## 3. Scenes and timeline (frames at 30 fps)

Put these in the TIMELINE block of build.py and mirror them in audio/build_audio.py.

01 Hook, 0 to 135
- Eyebrow "2026 FEDERAL EXAMPLE" (Doto, flicker on). "$40K NIL deal." rises (Outfit 900, 104 px, y 290). "$7,400" slams in at frame ~48 (big gold stat, 230 px, y 500) with a small camera shake, then "tax bill." (72 px, y 590).
- Visual: 40 gold coins in an 8 x 5 grid, one per $1,000, rippling in from the center (lower half of frame, around y 760 to 1200). When $7,400 lands, 7 coins drop out of frame one after another and the 8th cracks and loses about 43% of itself.
- Mono source line at y 1312: "Single filer, no other income. State tax not shown."
- This is the thumbnail scene: export frame ~120.

02 The 1099, 135 to 255
- Eyebrow "THE 1099". "Nobody takes it out." (92 px). "To the IRS, you're" (72 px, soft #CBD5E1), then "a business." (112 px, "business." in gold).
- Visual: a soft-card form, "FORM 1099" header (Doto gold), row "PAID TO YOU" with "$40,000", and a highlighted row "TAX TAKEN OUT" with a gold "$0" that pulses once as "business." lands. One gold edge light sweeps the $0 row.

03 It stacks, 255 to 405
- Eyebrow "WHERE THE $7,400 GOES". "15.3% stacks" / "on top." (gold, 104 px). "Both halves of Social Security and Medicare." (46 px, soft, two lines).
- Visual: a thin slab "INCOME TAX $1,775" (80 px tall) sets down, then a slab "SELF-EMPLOYMENT $5,652" three times thicker (232 px) drops on top. Biggest hit and shake in the piece. Mono line "Total $7,427." at y 1312.

04 Four deadlines, 405 to 525
- Eyebrow "OWE $1,000 OR MORE?". "Pay four times" / "a year." ("year." gold).
- Visual: four calendar tiles APR 15, JUN 15, SEP 15, JAN 15 flip up left to right 0.4 s apart. Jan 15 lights gold and a "NEXT" pill drops onto it.

05 States count too, 525 to 645
- Eyebrow "STATES COUNT TOO". "One deal." / "Could be four returns." ("four returns." gold, 80 px).
- Visual: four return cards deal in from one deck, 0.5 s apart, into a 2 x 2 grid: FEDERAL, HOME STATE, SCHOOL STATE, WORK STATE, each with a small mono "RETURN".

06 Protect it, 645 to 795
- Eyebrow "PROTECT IT". "Save 25 to 30%" / "the day it lands." (gold, 84 px).
- Visual (original to this piece): a stack of the hook's gold coins on the left. A light line scans across it at 30%, the top coins lift off and arc one by one into the lit slot of a "TAX ACCOUNT" block on the right (one navy block in the same gold-edge material as the 98's slabs). Then pills "KEEP RECEIPTS" and "HIRE A CPA" pop in 0.6 s apart near y 1190.

07 Keep what you earned, T_LEGACY = 795
- The coin stack slides off and the camera settles on the TAX ACCOUNT block, centered. Its top face sits where the 98's stack top did (about y 866), so the landing reads the same.
- "Keep what you" / "earned." ("earned." gold, 96 px, y 230 and 340).
- Station D unchanged: the compass starts dropping at T, lands at T+32 (frame 827, 0:27.6).

08 The rise, T+92 to T+124 (887 to 919)
- Station E unchanged. The tax account block drops out of frame as the camera cranes up. Silent, no voice.

09 The close, 903 to 1035
- Station E unchanged: tile pops T+108, rule T+126, name T+128, pivotpac.com T+138.
- Add two rows under it: "COMMENT TAX" (Outfit 900, 84 px, "TAX" gold, centered at y 1110) pops in at T+150 (frame 945, 0:31.5) with the same rise as the url. "Get the free NIL tax checklist." (Outfit 400, 40 px, #CBD5E1, y 1178) fades in at T+158.
- Extend the end-card mote cleanup zone down to y 1220 so no motes cross the call to action.
- F_END = T_LEGACY + 240 = 1035.

## 4. Sound

Synthesized score and effects from the skill (nothing licensed). One chord per scene: a quiet minor pad under the hook, a darker chord under the stack and states, opening up for Protect, resolving to the home chord as the compass lands. Hits only where something lands: $7,400, the coin ticks, the $0 bell, the big slab, four rising blips for the tiles, card flicks, coin clinks into the tax account, the compass landing, the tile pop, the TAX pop. Phones can't play deep bass: keep hits above 52 Hz with a mid knock.

Because I'm adding the voice myself, leave room for it. Keep the music out of the 1.5 to 4 kHz voice band, and leave 0:00 to 0:00.5, the rise (0:29.6 to 0:30.6) and the last 1.5 s free of busy hits. My voice windows are in motion/nil-tax-bill/narration-script.md (if the branch is missing, they are: 0:00.5 to 0:04.3, 0:04.6 to 0:08.4, 0:08.8 to 0:13.4, 0:13.8 to 0:16.0, 0:18.0 to 0:21.0, 0:22.2 to 0:25.0, 0:27.0 to 0:28.2, 0:31.4 to 0:33.0).

## 5. Gates

1. Build the scene, then render 4 full-size test stills: frame 120 (hook with coins dropped), frame 380 (stack landed), frame 780 (protect with both pills), frame 1030 (close with COMMENT TAX). Look at them yourself first: the compass must show 8 points and nothing may clip or overlap. Send me all four and STOP until I say go.
2. After I say go: run the full render in the background (about 1 h 45 min), and build the audio while it runs.

## 6. Deliver

- export/pac-1099-tax-bill.mp4: frames plus mix.wav (score and effects), encoded with scripts/encode.sh to the skill's spec.
- export/pac-1099-tax-bill-music.wav and export/pac-1099-tax-bill-sfx.wav: separate stems for my voice edit. Also export/pac-1099-tax-bill-bed-for-vo.wav: the same mix with music 8 dB lower, so I can drop my voice straight on top without ducking.
- export/pac-1099-tax-bill-thumbnail.png from frame 120.
- Run scripts/qa.py on the MP4 (no --narration) with --sheet, and report the results as measured.
- Update README.md and narration-script.md, commit, and push the branch. Send me the MP4 and the contact sheet. For Drive, follow the skill (upload the thumbnail, make the folder, I drag the MP4 in).
- Keep my name, email and addresses out of files and commit messages.

Reply style: hard truth first, then next steps, then one direct challenge. Plain words, no em dashes. Say what you cut or changed and why, and what each change cost in render time.
