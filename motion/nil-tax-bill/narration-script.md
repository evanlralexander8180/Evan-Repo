# Narration: The 1099 Tax Bill

Suggested read for Evan's voiceover, timed to the hits. About 70 words for 34.5 seconds. Evan is laying the voice in himself, so this is a guide: read it as written or swap in your own words, and keep each line inside its window so the key word lands on its hit.

> A forty-thousand-dollar NIL deal. About seventy-four hundred belongs to the IRS. Nobody takes taxes out of a 1099. You're the business now. That means both halves of Social Security and Medicare, stacked on income tax. The IRS wants it four times a year. Your home and school states may want returns too. Save twenty-five to thirty percent the day it lands. Keep what you earned. Comment TAX for the free checklist.

## Where each line lands

| Window | Line | Key word on the hit |
|---|---|---|
| 0:00.5 to 0:04.3 | A forty-thousand-dollar NIL deal. About seventy-four hundred belongs to the IRS. | "seventy-four hundred" as $7,400 slams in |
| 0:04.6 to 0:08.4 | Nobody takes taxes out of a 1099. You're the business now. | "business" as the gold word lands |
| 0:08.8 to 0:13.4 | That means both halves of Social Security and Medicare, stacked on income tax. | "stacked" as the top slab drops |
| 0:13.8 to 0:16.0 | The IRS wants it four times a year. | "four" as the fourth date lights |
| 0:18.0 to 0:21.0 | Your home and school states may want returns too. | "returns" as the fourth card lands |
| 0:22.2 to 0:25.0 | Save twenty-five to thirty percent the day it lands. | "lands" as the first coin drops into the tax account |
| 0:27.0 to 0:28.2 | Keep what you earned. | "earned" as the compass lands (0:27.6) |
| 0:31.4 to 0:33.0 | Comment TAX for the free checklist. | "TAX" as it pops under pivotpac.com (0:31.5) |

Leave 0:00 to 0:00.5 and the last 1.5 seconds without voice. The rise from 0:29.6 to 0:30.6 is silent on purpose: let the star carry it.

## Hit times as rendered

Measured from `blender/build.py` (TIMELINE block). Every hit sits inside its window.

| Hit | Frame | Time |
|---|---|---|
| $7,400 slams in | 48 | 0:01.6 |
| "$0" pulses, "business." lands | 206 | 0:06.9 |
| SELF-EMPLOYMENT slab drops | 352 | 0:11.7 |
| Jan 15 lights gold | 474 | 0:15.8 |
| Fourth return card lands | 620 | 0:20.7 |
| First coin drops into the tax account | 714 | 0:23.8 |
| Compass lands | 827 | 0:27.6 |
| COMMENT TAX pops | 945 | 0:31.5 |

## Laying the voice in

Use `export/pac-1099-tax-bill-bed-for-vo.wav` as the bed: it is the same mix with the music 8 dB lower, so the voice sits on top without ducking. Or start from the separate music and effects stems (`-music.wav`, `-sfx.wav`, both at the gain they have in the mix). The music is already cut out of the 1.5 to 4 kHz voice band. Master the finished cut to -14 LUFS with true peak at or under -1 dBTP.
