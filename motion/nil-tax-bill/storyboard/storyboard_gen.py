"""Generate the PAC storyboard page for 'The 1099 Tax Bill' motion graphic.
Usage: python3 -I storyboard_gen.py <fonts_dir> <out_html>
Fonts are the project's own TTFs (motion/nil-tax-bill/fonts). SVG helpers follow nil-other-98.
"""
import base64, html, sys

FONT_DIR, OUT = sys.argv[1], sys.argv[2]

FONTS = [  # (family, weight, file)
    ("Outfit", 400, "outfit-400.ttf"), ("Outfit", 600, "outfit-600.ttf"), ("Outfit", 700, "outfit-700.ttf"),
    ("Outfit", 800, "outfit-800.ttf"), ("Outfit", 900, "outfit-900.ttf"),
    ("Doto", 900, "doto-900.ttf"), ("JetBrains Mono", 500, "jetbrains-mono-500.ttf"),
]
font_css = "\n".join(
    f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;"
    f"src:url(data:font/ttf;base64,{base64.b64encode(open(f'{FONT_DIR}/{p}','rb').read()).decode()}) format('truetype');}}"
    for fam, w, p in FONTS)

WHITE, GOLD, MUTED, CHAMP, SOFT = "#F1F5F9", "#D4AF37", "#94A3B8", "#FBF3D5", "#CBD5E1"


# ---------- SVG helpers (all frames drawn at 1080 x 1350) ----------
def t(x, y, s, size, fam="Outfit", w=900, fill=WHITE, anchor="start", ls=0):
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-weight="{w}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" letter-spacing="{ls}">{s}</text>')

def eyebrow(s, y=170, x=80, anchor="start"):
    return t(x, y, s, 34, "Doto", 900, GOLD, anchor, 7)

def gold(s):
    return f'<tspan fill="url(#g-gold)">{s}</tspan>'

def mono(x, y, s, size=24, fill=MUTED, anchor="start"):
    return t(x, y, s, size, "JetBrains Mono", 500, fill, anchor)

def base(inner):
    return ('<svg viewBox="0 0 1080 1350" xmlns="http://www.w3.org/2000/svg" role="img">'
            '<rect width="1080" height="1350" fill="#06101E"/>'
            '<rect width="1080" height="1350" fill="url(#g-dots)"/>'
            '<rect width="1080" height="1350" fill="url(#g-vig)"/>'
            f'{inner}</svg>')

def _rose(tip, waist, start):
    import math
    pts = []
    for k in range(8):
        ang = math.radians(start + k * 45)
        r = tip if k % 2 == 0 else waist
        pts.append(f"{50 + r*math.cos(ang):.2f} {50 - r*math.sin(ang):.2f}")
    return "M" + " L".join(pts) + " Z"

# 8-point compass rose: the geometry the Blender build renders (station D).
# Back to front: diagonal star, its light core, ring, cardinal star, its light core.
COMPASS = (f'<path d="{_rose(31, 7, 45)}" fill="url(#g-compass-dark)"/>'
           f'<path d="{_rose(19.5, 4.4, 45)}" fill="#F3E5AB" opacity="0.7"/>'
           '<circle cx="50" cy="50" r="32" stroke="#D4AF37" stroke-width="6" stroke-opacity="0.9" fill="none"/>'
           '<path d="M50 8 L57 43 L92 50 L57 57 L50 92 L43 57 L8 50 L43 43 Z" fill="url(#g-compass)"/>'
           '<path d="M50 24 L54 46 L76 50 L54 54 L50 76 L46 54 L24 50 L46 46 Z" fill="#FBF3D5" opacity="0.85"/>')

def compass(cx, cy, size, squash=1.0):
    k = size / 100
    return (f'<g transform="translate({cx},{cy}) scale({k*squash},{k}) translate(-50,-50)">{COMPASS}</g>')

def coin(cx, cy, r, dim=False):
    if dim:
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="rgba(212,175,55,0.22)" stroke-width="3" stroke-dasharray="6 8"/>'
    return (f'<circle cx="{cx+r*0.08}" cy="{cy+r*0.04}" r="{r}" fill="#7A5F22"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#g-gold)"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r*0.78}" fill="none" stroke="#997715" stroke-width="{r*0.05}"/>')

def coin_part(cx, cy, r, keep):
    """A coin with only `keep` (0-1) of it left: the rest is the dashed gap."""
    a = 360 * keep
    import math
    x1, y1 = cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a))
    big = 1 if a > 180 else 0
    return (coin(cx, cy, r, dim=True) +
            f'<path d="M{cx} {cy} L{cx} {cy-r} A{r} {r} 0 {big} 1 {x1:.1f} {y1:.1f} Z" fill="url(#g-gold)" stroke="#7A5F22" stroke-width="3"/>')

def streak(x, y0, y1):
    return f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" stroke="rgba(212,175,55,0.35)" stroke-width="4" stroke-dasharray="6 14"/>'

def slab(y, label, sub, w=780, h=118, lit=True, x=None):
    x = 540 - w / 2 if x is None else x
    top = (f'<path d="M{x} {y} L{x+40} {y-34} L{x+w+40} {y-34} L{x+w} {y} Z" fill="#1A2F5A" '
           f'stroke="rgba(212,175,55,0.45)" stroke-width="2"/>')
    side = f'<path d="M{x+w} {y} L{x+w+40} {y-34} L{x+w+40} {y+h-34} L{x+w} {y+h} Z" fill="#081429"/>'
    front = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="url(#g-slab)" '
             f'stroke="rgba(212,175,55,{0.55 if lit else 0.2})" stroke-width="2"/>')
    txt = ""
    if label:
        txt = (t(x + 40, y + h / 2 + 13, label, 36, "Doto", 900, GOLD, ls=5) +
               t(x + w - 36, y + h / 2 + 16, sub, 46, "Outfit", 800, WHITE, "end"))
    return top + side + front + txt

def pill(x, y, s, w, lit=True):
    stroke = "rgba(212,175,55,0.55)" if lit else "rgba(212,175,55,0.25)"
    return (f'<rect x="{x}" y="{y}" width="{w}" height="72" rx="36" fill="rgba(212,175,55,0.13)" stroke="{stroke}" stroke-width="2"/>'
            + t(x + w / 2, y + 47, s, 30, "Doto", 900, CHAMP, "middle", 5))

def card(x, y, w, h, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="url(#g-slab)" stroke="rgba(212,175,55,0.45)" stroke-width="2"/>' + extra)

def lines(x, y, w, n, gap=34):
    return "".join(f'<rect x="{x}" y="{y + i*gap}" width="{w - (i % 2) * w * 0.3:.0f}" height="10" rx="5" fill="rgba(148,163,184,0.22)"/>' for i in range(n))


# ---------- frames ----------
F = {}

# 01 Hook: 40 gold coins, one per $1,000. 7.4 of them leave.
grid = []
sp, r = 108, 42
x0, y0 = 540 - 3.5 * sp, 760
for i in range(40):
    row, col = divmod(i, 8)
    x, y = x0 + col * sp, y0 + row * sp
    if i >= 33:            # last 7 coins: gone
        grid.append(coin(x, y, r, dim=True))
    elif i == 32:          # 8th coin: 0.43 of it gone (7,427 / 1,000)
        grid.append(coin_part(x, y, r, 0.57))
    else:
        grid.append(coin(x, y, r))
F[1] = base(eyebrow("2026 FEDERAL EXAMPLE") +
            t(80, 290, "$40K NIL deal.", 104) +
            t(68, 500, gold("$7,400"), 230) +
            t(80, 590, "tax bill.", 72, w=800) +
            '<circle cx="740" cy="1190" r="170" fill="url(#g-glow)" opacity="0.5"/>' +
            "".join(grid) +
            mono(80, 1312, "Single filer, no other income. State tax not shown."))

# 02 The 1099: the form with nothing taken out
form = card(150, 700, 780, 470,
            t(200, 775, "FORM 1099", 40, "Doto", 900, GOLD, ls=6) +
            lines(200, 810, 520, 2) +
            f'<line x1="200" y1="900" x2="880" y2="900" stroke="rgba(255,255,255,0.08)" stroke-width="2"/>' +
            t(200, 965, "PAID TO YOU", 30, "Doto", 900, MUTED, ls=4) +
            t(880, 968, "$40,000", 52, "Outfit", 800, WHITE, "end") +
            '<rect x="180" y="1010" width="720" height="110" rx="14" fill="rgba(212,175,55,0.12)" stroke="rgba(212,175,55,0.6)" stroke-width="2"/>' +
            t(210, 1078, "TAX TAKEN OUT", 30, "Doto", 900, CHAMP, ls=4) +
            t(870, 1088, gold("$0"), 76, "Outfit", 900, WHITE, "end"))
F[2] = base(eyebrow("THE 1099") +
            t(80, 290, "Nobody takes it out.", 92) +
            t(80, 410, "To the IRS, you're", 72, w=700, fill=SOFT) +
            t(80, 530, "a " + gold("business."), 112) +
            '<circle cx="740" cy="1065" r="210" fill="url(#g-glow)" opacity="0.6"/>' + form)

# 03 The stack: self-employment tax drops on top of income tax
F[3] = base(eyebrow("WHERE THE $7,400 GOES") +
            t(80, 290, "15.3% stacks", 104) +
            t(80, 400, gold("on top."), 104) +
            t(80, 500, "Both halves of Social Security", 46, w=400, fill=SOFT) +
            t(80, 558, "and Medicare.", 46, w=400, fill=SOFT) +
            streak(260, 650, 760) + streak(820, 650, 760) +
            slab(840, "SELF-EMPLOYMENT", "$5,652", h=232) +
            slab(1146, "INCOME TAX", "$1,775", h=80, lit=False) +
            mono(80, 1312, "Total $7,427."))

# 04 Four deadlines
tiles = []
for k, (mon, lit) in enumerate([("APR", False), ("JUN", False), ("SEP", False), ("JAN", True)]):
    x = 80 + k * 236
    stroke = "rgba(212,175,55,0.9)" if lit else "rgba(212,175,55,0.4)"
    tiles.append(
        (f'<circle cx="{x+106}" cy="915" r="200" fill="url(#g-glow)"/>' if lit else "") +
        f'<rect x="{x}" y="760" width="212" height="290" rx="18" fill="url(#g-slab)" stroke="{stroke}" stroke-width="{3 if lit else 2}"/>'
        f'<rect x="{x}" y="760" width="212" height="76" rx="18" fill="{"#D4AF37" if lit else "#1A2F5A"}"/>'
        f'<rect x="{x}" y="810" width="212" height="26" fill="{"#D4AF37" if lit else "#1A2F5A"}"/>' +
        t(x + 106, 812, mon, 36, "Doto", 900, "#06101E" if lit else CHAMP, "middle", 6) +
        t(x + 106, 990, "15", 130, "Outfit", 900, WHITE, "middle"))
F[4] = base(eyebrow("OWE $1,000 OR MORE?") +
            t(80, 290, "Pay four times", 104) +
            t(80, 400, "a " + gold("year."), 104) +
            "".join(tiles) +
            pill(80 + 3 * 236 + 36, 650, "NEXT", 140) +
            '<path d="M858 722 L858 752" stroke="rgba(212,175,55,0.7)" stroke-width="3"/>')

# 05 States: up to four returns
ret = []
for k, lab in enumerate(["FEDERAL", "HOME STATE", "SCHOOL STATE", "WORK STATE"]):
    x, y = 80 + (k % 2) * 470, 620 + (k // 2) * 330
    ret.append(card(x, y, 450, 290,
                    t(x + 36, y + 74, lab, 36, "Doto", 900, GOLD, ls=5) +
                    lines(x + 36, y + 120, 340, 3, 40) +
                    mono(x + 414, y + 262, "RETURN", 22, MUTED, "end")))
F[5] = base(eyebrow("STATES COUNT TOO") +
            t(80, 290, "One deal.", 104) +
            t(80, 400, "Could be " + gold("four returns."), 80) +
            "".join(ret))

# 06 Protect it: the stack splits and the top 30% goes into the tax account
def vault(cx=540, top=866, w=400, h=250, lit=True):
    x = cx - w / 2
    glow = '<rect x="{:.0f}" y="{:.0f}" width="160" height="16" rx="8" fill="#F3E5AB" opacity="0.9"/>'.format(cx - 80, top - 26)
    return (f'<path d="M{x} {top} L{x+40} {top-34} L{x+w+40} {top-34} L{x+w} {top} Z" fill="#1A2F5A" stroke="rgba(212,175,55,0.55)" stroke-width="2"/>'
            + (glow if lit else "") +
            f'<path d="M{x+w} {top} L{x+w+40} {top-34} L{x+w+40} {top+h-34} L{x+w} {top+h} Z" fill="#081429"/>'
            f'<rect x="{x}" y="{top}" width="{w}" height="{h}" rx="8" fill="url(#g-slab)" stroke="rgba(212,175,55,0.55)" stroke-width="2"/>'
            + t(cx, top + h / 2 + 4, "TAX", 64, "Doto", 900, GOLD, "middle", 8)
            + t(cx, top + h / 2 + 58, "ACCOUNT", 32, "Doto", 900, CHAMP, "middle", 6))

def coin_stack(cx, base, n, rx=96, ry=26, gap=26):
    return "".join(
        f'<ellipse cx="{cx}" cy="{base - i*gap + 8}" rx="{rx}" ry="{ry}" fill="#7A5F22"/>'
        f'<ellipse cx="{cx}" cy="{base - i*gap}" rx="{rx}" ry="{ry}" fill="url(#g-gold)" stroke="#997715" stroke-width="3"/>'
        for i in range(n))

flying = "".join(
    f'<g transform="translate({x},{y}) rotate({r})"><ellipse rx="70" ry="22" fill="#7A5F22" cy="6"/><ellipse rx="70" ry="22" fill="url(#g-gold)" stroke="#997715" stroke-width="3"/></g>'
    for x, y, r in [(300, 690, -18), (420, 650, 8), (520, 760, 24)])
F[6] = base(eyebrow("PROTECT IT") +
            t(80, 290, "Save 25 to 30%", 104) +
            t(80, 395, gold("the day it lands."), 84) +
            '<circle cx="540" cy="900" r="260" fill="url(#g-glow)" opacity="0.45"/>' +
            coin_stack(190, 1150, 7) +
            '<line x1="70" y1="975" x2="310" y2="975" stroke="#F3E5AB" stroke-width="3" stroke-dasharray="10 8" opacity="0.8"/>' +
            '<path d="M190 950 C 230 640, 470 600, 540 830" fill="none" stroke="rgba(212,175,55,0.5)" stroke-width="4" stroke-dasharray="8 12"/>' +
            vault(top=880, w=380, h=230, cx=640) + flying +
            pill(220, 1190, "KEEP RECEIPTS", 360) + pill(610, 1190, "HIRE A CPA", 300))

# 07 Keep what you earned: the compass lands on the tax account (template station D)
import math as _m
rays = "".join(
    f'<line x1="540" y1="680" x2="{540 + 330*_m.cos(_m.radians(a)):.0f}" y2="{680 + 330*_m.sin(_m.radians(a)):.0f}" '
    f'stroke="rgba(243,229,171,0.10)" stroke-width="6"/>' for a in range(0, 360, 20))
F[7] = base(t(80, 230, "Keep what you", 96) +
            t(80, 340, gold("earned."), 96) +
            rays + '<circle cx="540" cy="680" r="240" fill="url(#g-glow)"/>' +
            vault(top=866, lit=False) +
            compass(540, 680, 300))

# 08 The rise: camera cranes up, the tax account drops away, the star spins up into the tile (station E)
F[8] = base('<circle cx="540" cy="560" r="300" fill="url(#g-glow)" opacity="0.35"/>' +
            '<g opacity="0.55"><rect x="450" y="470" width="180" height="180" rx="34" fill="#0B1B38" stroke="rgba(212,175,55,0.4)" stroke-width="3"/></g>' +
            compass(540, 770, 240, squash=0.3) +
            streak(540, 900, 1040) + streak(505, 920, 1010) + streak(575, 920, 1010) +
            '<g opacity="0.7">' + vault(top=1240, lit=False) + '</g>')

# 09 End card: the 98 close, plus the call to action under it
F[9] = base('<circle cx="540" cy="560" r="300" fill="url(#g-glow)" opacity="0.6"/>' +
            '<rect x="390" y="410" width="300" height="300" rx="56" fill="#0B1B38" stroke="rgba(212,175,55,0.4)" stroke-width="3"/>' +
            compass(540, 560, 220) +
            '<line x1="240" y1="800" x2="840" y2="800" stroke="rgba(212,175,55,0.2)" stroke-width="2"/>' +
            t(540, 880, "PIVOT ATHLETIC CONSULTING", 42, "Outfit", 700, WHITE, "middle", 6) +
            t(540, 960, "pivotpac.com", 40, "JetBrains Mono", 500, GOLD, "middle") +
            t(540, 1110, "COMMENT " + gold("TAX"), 84, anchor="middle") +
            t(540, 1178, "Get the free NIL tax checklist.", 40, w=400, fill=SOFT, anchor="middle"))

# ---------- scene notes ----------
# (n, title, time, on screen, motion, blender, voice, sound)
SCENES = [
    (1, "Hook", "0:00 to 0:04.5",
     ["2026 FEDERAL EXAMPLE", "$40K NIL deal.", "$7,400 tax bill.", "Single filer, no other income. State tax not shown."],
     "40 gold coins ripple in, one per $1,000. At 1.6 s \"$7,400\" slams in and 7 coins drop out of frame. The 8th cracks and loses its share.",
     "Instanced coins (like the 98's dot field). Keyed drops with motion blur, the cracked coin reuses the 98's shard pieces.",
     "A forty-thousand-dollar NIL deal. About seventy-four hundred belongs to the IRS.",
     "Quiet minor pad. Low knock as $7,400 lands, a soft tick for each coin that falls."),
    (2, "The 1099", "0:04.5 to 0:08.5",
     ["THE 1099", "Nobody takes it out.", "To the IRS, you're a business.", "FORM 1099 · PAID TO YOU $40,000 · TAX TAKEN OUT $0"],
     "Camera glides to a form card. The $0 row lights gold and pulses once as \"business.\" rises.",
     "Soft-card slab with extruded text. One gold edge light sweeps across the $0 row.",
     "Nobody takes taxes out of a 1099. You're the business now.",
     "Whoosh on the camera move. Bell on \"$0\"."),
    (3, "It stacks", "0:08.5 to 0:13.5",
     ["WHERE THE $7,400 GOES", "15.3% stacks on top.", "Both halves of Social Security and Medicare.", "INCOME TAX $1,775", "SELF-EMPLOYMENT $5,652"],
     "The thin income tax slab sets down first. The self-employment slab, three times thicker, drops on top and the stack shudders.",
     "Two soft-card slabs, heights true to the dollars (80 and 232 px). Camera shake on the landing.",
     "That means both halves of Social Security and Medicare, stacked on income tax.",
     "Small thump for the first slab, the biggest hit in the piece for the second."),
    (4, "Four deadlines", "0:13.5 to 0:17.5",
     ["OWE $1,000 OR MORE?", "Pay four times a year.", "APR 15 · JUN 15 · SEP 15 · JAN 15", "NEXT (on Jan 15)"],
     "Four calendar tiles flip up left to right, 0.4 s apart. Jan 15 lights gold and the NEXT tag drops onto it.",
     "Tiles are slabs with a hinged top. Gold emission on the last one only.",
     "The IRS wants it four times a year.",
     "Four rising blips, one per tile, the fourth resolves up."),
    (5, "States count too", "0:17.5 to 0:21.5",
     ["STATES COUNT TOO", "One deal.", "Could be four returns.", "FEDERAL · HOME STATE · SCHOOL STATE · WORK STATE"],
     "Four return cards deal in from a single deck, one every 0.5 s, and settle into a 2 x 2 grid.",
     "Cards fan from one point with a keyed arc. First cut if the piece runs long: saves 4 s.",
     "Your home and school states may want returns too.",
     "A paper flick for each card. Darker chord under the scene."),
    (6, "Protect it", "0:21.5 to 0:26.5",
     ["PROTECT IT", "Save 25 to 30% the day it lands.", "TAX ACCOUNT", "KEEP RECEIPTS", "HIRE A CPA"],
     "A stack of the hook's gold coins stands left. A light line scans across it at 30%, the top coins lift off and arc one by one into the tax account's lit slot. Then the two chips pop in, 0.6 s apart.",
     "New for this piece. The tax account is one block in the same navy and gold-edge material as the 98's slabs, so the landing in 07 reads the same.",
     "Save twenty-five to thirty percent the day it lands.",
     "Chord opens up. A coin clink as each one drops in, two light ticks for the chips."),
    (7, "Keep what you earned", "0:26.5 to 0:29.6",
     ["Keep what you earned."],
     "The coin stack slides off, the camera settles on the tax account. The line rises, then the 8-point compass spins down, lands on it and flares out in rays.",
     "Template station D, untouched: same drop, 3-turn spin, rays and glow as the 98. The block's top sits where the 98's stack did.",
     "Keep what you earned.",
     "Resolve to the home chord as the compass lands. Shimmer on the flare."),
    (8, "The rise", "0:29.6 to 0:30.6",
     ["(no text)"],
     "The line leaves. The camera cranes up, the tax account drops out of frame and the star spins edge-on as it rises into the navy tile popping in above it.",
     "Template station E, untouched: the 98's 1-second rise, full turn and 220/300 scale-down.",
     "(silence)",
     "Whoosh up with the crane, a soft tick as the tile pops."),
    (9, "The close", "0:30.6 to 0:34.5",
     ["PIVOT ATHLETIC CONSULTING", "pivotpac.com", "COMMENT TAX", "Get the free NIL tax checklist."],
     "Exactly the 98 close: gold rule draws, the name settles from wide spacing, pivotpac.com rises in. Then COMMENT TAX pops underneath and the checklist line fades up. Holds 1.5 s.",
     "Station E plus two text rows at y 1110 and 1178. The floating motes are cleared from that area too.",
     "Comment TAX for the free checklist.",
     "Pop on TAX, then the pad rings out. Last 1.5 s has no voice."),
]

cards = []
for n, title, time, onscreen, motion, blender, voice, sound in SCENES:
    lis = "".join(f"<li>{html.escape(s)}</li>" for s in onscreen)
    cards.append(f"""
<article class="card">
  <div class="frame">{F[n]}</div>
  <div class="meta">
    <div class="row"><span class="num">{n:02d}</span><span class="title">{title}</span><span class="time">{time}</span></div>
    <div class="lab">On screen</div><ul>{lis}</ul>
    <div class="lab">Motion</div><p>{html.escape(motion)}</p>
    <div class="lab">In Blender</div><p>{html.escape(blender)}</p>
    <div class="lab">Your voice</div><p class="vo">"{html.escape(voice)}"</p>
    <div class="lab">Sound</div><p>{html.escape(sound)}</p>
  </div>
</article>""")

DEFS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<pattern id="g-dots" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="18" cy="18" r="2.4" fill="#D4AF37" opacity="0.15"/></pattern>
<radialGradient id="g-vig" cx="50%" cy="45%" r="75%"><stop offset="55%" stop-color="#06101E" stop-opacity="0"/><stop offset="100%" stop-color="#02060D" stop-opacity="0.85"/></radialGradient>
<linearGradient id="g-gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF1BD"/><stop offset="0.5" stop-color="#D4AF37"/><stop offset="1" stop-color="#AA820A"/></linearGradient>
<linearGradient id="g-compass" x1="8" y1="8" x2="92" y2="92" gradientUnits="userSpaceOnUse"><stop stop-color="#FFF0BE"/><stop offset="0.5" stop-color="#D4AF37"/><stop offset="1" stop-color="#997715"/></linearGradient>
<linearGradient id="g-compass-dark" x1="8" y1="8" x2="92" y2="92" gradientUnits="userSpaceOnUse"><stop stop-color="#E5C158"/><stop offset="0.5" stop-color="#997715"/><stop offset="1" stop-color="#7A5F22"/></linearGradient>
<radialGradient id="g-glow"><stop offset="0" stop-color="#D4AF37" stop-opacity="0.45"/><stop offset="1" stop-color="#D4AF37" stop-opacity="0"/></radialGradient>
<linearGradient id="g-slab" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0D1E3D"/><stop offset="1" stop-color="#081429"/></linearGradient>
</defs></svg>"""

PAGE = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storyboard: The 1099 Tax Bill (LinkedIn motion graphic)</title>
<style>
{font_css}
:root{{--mid:#06101E;--deep:#0B1B38;--slate:#132347;--gold:#D4AF37;--champ:#F3E5AB;--text:#F1F5F9;--muted:#94A3B8;--bord:rgba(212,175,55,.2)}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--mid);color:var(--text);font:400 16px/1.5 Outfit,system-ui,sans-serif;
  background-image:radial-gradient(rgba(212,175,55,.12) 1.2px,transparent 1.3px);background-size:18px 18px}}
main{{max-width:1280px;margin:0 auto;padding:48px 28px 80px}}
.eyebrow{{font:900 13px Doto,monospace;letter-spacing:.24em;color:var(--gold);text-transform:uppercase}}
h1{{font:900 clamp(34px,5vw,56px)/1.05 Outfit,sans-serif;letter-spacing:-.02em;margin:10px 0 12px}}
h1 span{{background:linear-gradient(135deg,#FFF1BD,#D4AF37,#AA820A);-webkit-background-clip:text;background-clip:text;color:transparent}}
.lede{{color:#CBD5E1;max-width:820px;font-size:18px;margin:0}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 34px}}
.chip{{font:500 13px 'JetBrains Mono',monospace;color:var(--champ);background:rgba(212,175,55,.12);border:1px solid rgba(212,175,55,.3);padding:6px 12px;border-radius:999px}}
.panel{{background:linear-gradient(145deg,#0D1E3D,#081429);border:1px solid var(--bord);border-radius:16px;padding:26px 28px;
  box-shadow:0 10px 30px -5px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.08);margin-bottom:22px}}
.panel h2{{font:800 24px Outfit,sans-serif;margin:6px 0 14px}}
.decide{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}}
.dec{{border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:16px 18px;background:rgba(6,16,30,.5)}}
.dec b{{display:block;font-weight:700;margin-bottom:6px}}
.dec p{{margin:6px 0 0;color:#CBD5E1;font-size:15px}}
.rec{{font:500 13px 'JetBrains Mono',monospace;color:var(--gold)}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:22px;margin-top:8px}}
.card{{background:linear-gradient(145deg,#0D1E3D,#081429);border:1px solid var(--bord);border-radius:16px;overflow:hidden;
  box-shadow:0 10px 30px -5px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.08)}}
.frame svg{{display:block;width:100%;height:auto;border-bottom:1px solid var(--bord)}}
.meta{{padding:16px 18px 18px}}
.row{{display:flex;align-items:baseline;gap:10px;margin-bottom:8px}}
.num{{font:900 22px Doto,monospace;color:var(--gold)}}
.title{{font:800 19px Outfit,sans-serif;flex:1}}
.time{{font:500 12px 'JetBrains Mono',monospace;color:var(--muted)}}
.lab{{font:900 11px Doto,monospace;letter-spacing:.22em;color:var(--gold);text-transform:uppercase;margin-top:10px}}
.meta ul{{margin:4px 0 0;padding-left:18px;color:var(--text);font-size:15px}}
.meta p{{margin:4px 0 0;color:#CBD5E1;font-size:15px}}
.meta p.vo{{color:var(--champ);font-style:italic}}
table{{width:100%;border-collapse:collapse;font-size:15px}}
td{{padding:9px 0;border-bottom:1px solid rgba(255,255,255,.08);vertical-align:top}}
td:first-child{{font:500 13px 'JetBrains Mono',monospace;color:var(--muted);width:170px;padding-right:14px}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:22px;margin-top:22px}}
.two ul{{margin:0;padding-left:18px;color:#CBD5E1}} .two li{{margin:6px 0}}
footer{{margin-top:36px;font:500 13px 'JetBrains Mono',monospace;color:var(--muted);display:flex;justify-content:space-between;
  border-top:1px solid var(--bord);padding-top:18px}}
</style></head><body>{DEFS}<main>
<div class="eyebrow">Storyboard · For approval</div>
<h1>The 1099 <span>Tax Bill</span></h1>
<p class="lede">A 34.5-second motion graphic to run with the NIL tax post, related to The Other 98% in look and taste, and identical to it at the close. One argument: a $40K deal comes with a $7,400 federal bill nobody took out, so protect the money before April finds it. Built in Blender, read on mute, voice laid in by Evan.</p>
<div class="chips"><span class="chip">1080 × 1350 · 4:5</span><span class="chip">34.5 s · 30 fps</span><span class="chip">9 scenes</span><span class="chip">Ending identical to The Other 98%</span><span class="chip">8-point compass</span><span class="chip">Score + effects, your voice</span><span class="chip">Blender 5.3 · Cycles</span><span class="chip">Copy: PAC ship gate passed</span></div>

<section class="panel"><div class="eyebrow">Your calls</div><h2>Four things to settle before I render</h2><div class="decide">
  <div class="dec"><b>1 · The checklist</b><p>"Comment TAX" promises a free NIL tax checklist. If it doesn't exist yet, the first 50 comments turn into 50 broken promises.</p>
    <span class="rec">Recommended: I build it with the PAC PDF kit before the post goes live. One page: the four protections, the four dates, the state question and what to ask a CPA.</span></div>
  <div class="dec"><b>2 · The numbers</b><p>$5,652 + $1,775 = $7,427, shown as $7,400. That's my 2026 federal math (single filer, $40K profit, no other income, standard deduction and the 20% business income deduction). No published source, so the brand rule needs your sign-off.</p>
    <span class="rec">Recommended: your CPA confirms them before the render. A fix after costs about 1.5 hours.</span></div>
  <div class="dec"><b>3 · Your voice</b><p>You're laying it in yourself. I deliver the video with score and effects plus separate music and effects files, so you can pull the music down under your voice. Each card below has a suggested line timed to its hit.</p>
    <span class="rec">Option: send me three phone passes instead. The pipeline cuts the best takes, lands each line on its hit, ducks the music and masters it.</span></div>
  <div class="dec"><b>4 · "NEXT" on Jan 15</b><p>It makes the video urgent this week and dated after January 15.</p>
    <span class="rec">Recommended: keep it and post this week. Drop it if you plan to reuse the video in the spring.</span></div>
</div></section>

<div class="grid">{''.join(cards)}</div>

<div class="two">
<section class="panel"><div class="eyebrow">Production plan</div><h2>After you approve</h2><table>
<tr><td>01 · Look test</td><td>Four full-size stills (scenes 01, 03, 06, 09) so you can check the look before the full render.</td></tr>
<tr><td>02 · Full render</td><td>1,035 frames in Cycles at about 6 s a frame: roughly 1 h 45 min.</td></tr>
<tr><td>03 · Sound</td><td>Synthesized score and effects on the same frames as the hits. Nothing to license.</td></tr>
<tr><td>04 · Deliver</td><td>MP4 for LinkedIn (score and effects), music and effects WAVs for your voice edit, a thumbnail from the hook (frame 120) and the build files, committed to the repo.</td></tr>
</table></section>
<section class="panel"><div class="eyebrow">Risks</div><h2>Where this could go wrong</h2><ul>
<li>Nine scenes in 34.5 seconds is dense on mute. Scene 05 is the first cut and saves 4 seconds.</li>
<li>Copy changes after the render cost about 1.5 hours. Lock the words on this page first.</li>
<li>Laid in by hand, your voice won't duck the score. Use the music file and pull it down about 10 dB under each line.</li>
<li>Storyboard frames are flat sketches. Blender adds depth, light and motion blur, so the final will look richer.</li>
</ul></section>
</div>

<footer><span>PIVOT ATHLETIC CONSULTING</span><span>pivotpac.com</span></footer>
</main></body></html>"""

open(OUT, "w").write(PAGE)
print("wrote", OUT, len(PAGE) // 1024, "KB")
