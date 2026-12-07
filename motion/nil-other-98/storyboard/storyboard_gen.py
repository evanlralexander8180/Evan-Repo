"""Generate the PAC storyboard page for the 'Other 98%' motion graphic.
Usage: python3 -I storyboard_gen.py <fonts_woff2_dir> <out_html>
"""
import base64, math, sys, html

FONT_DIR, OUT = sys.argv[1], sys.argv[2]

FONTS = [  # (family, weight, file)
    ("Outfit", 400, "fontsource-outfit-5.3.1/package/files/outfit-latin-400-normal.woff2"),
    ("Outfit", 600, "fontsource-outfit-5.3.1/package/files/outfit-latin-600-normal.woff2"),
    ("Outfit", 700, "fontsource-outfit-5.3.1/package/files/outfit-latin-700-normal.woff2"),
    ("Outfit", 900, "fontsource-outfit-5.3.1/package/files/outfit-latin-900-normal.woff2"),
    ("Doto", 900, "fontsource-doto-5.3.1/package/files/doto-latin-900-normal.woff2"),
    ("JetBrains Mono", 500, "fontsource-jetbrains-mono-5.3.1/package/files/jetbrains-mono-latin-500-normal.woff2"),
]
font_css = "\n".join(
    f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;"
    f"src:url(data:font/woff2;base64,{base64.b64encode(open(f'{FONT_DIR}/{p}','rb').read()).decode()}) format('woff2');}}"
    for fam, w, p in FONTS)

WHITE, GOLD, MUTED, CHAMP = "#F1F5F9", "#D4AF37", "#94A3B8", "#FBF3D5"

# ---------- SVG helpers (all frames drawn at 1080 x 1350) ----------
def t(x, y, s, size, fam="Outfit", w=900, fill=WHITE, anchor="start", ls=0):
    return (f'<text x="{x}" y="{y}" font-family="{fam}" font-weight="{w}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" letter-spacing="{ls}">{s}</text>')

def eyebrow(s, y=170, x=80, anchor="start"):
    return t(x, y, s, 34, "Doto", 900, GOLD, anchor, 7)

def gold(s):
    return f'<tspan fill="url(#g-gold)">{s}</tspan>'

def base(inner):
    return ('<svg viewBox="0 0 1080 1350" xmlns="http://www.w3.org/2000/svg" role="img">'
            '<rect width="1080" height="1350" fill="#06101E"/>'
            '<rect width="1080" height="1350" fill="url(#g-dots)"/>'
            '<rect width="1080" height="1350" fill="url(#g-vig)"/>'
            f'{inner}</svg>')

COMPASS = ('<circle cx="50" cy="50" r="32" stroke="#D4AF37" stroke-width="6" stroke-opacity="0.9" fill="none"/>'
           '<path d="M50 8 L57 43 L92 50 L57 57 L50 92 L43 57 L8 50 L43 43 Z" fill="url(#g-compass)"/>'
           '<path d="M50 24 L54 46 L76 50 L54 54 L50 76 L46 54 L24 50 L46 46 Z" fill="#FBF3D5" opacity="0.85"/>')

def compass(cx, cy, size):
    k = size / 100
    return f'<g transform="translate({cx-size/2},{cy-size/2}) scale({k})">{COMPASS}</g>'

PROS = {(2, 6), (6, 3)}

def dot_field(mode):
    out, sp, r = [], 58, 19
    x0, y0 = 540 - 9 * sp / 2, 730
    for row in range(10):
        for col in range(10):
            x, y = x0 + col * sp, y0 + row * sp
            pro = (row, col) in PROS
            if mode == "hook":
                if pro:
                    out.append(f'<circle cx="{x}" cy="{y}" r="46" fill="url(#g-glow)"/>')
                    out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#g-gold)"/>')
                else:
                    out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#132347" stroke="rgba(212,175,55,0.18)" stroke-width="2"/>')
            else:  # wave
                lit = col <= 6
                lift = -26 * math.sin(math.pi * min(col, 6) / 6) if lit else 0
                if pro:
                    out.append(f'<circle cx="{x}" cy="{y+lift}" r="{r}" fill="{CHAMP}"/>')
                elif lit:
                    out.append(f'<circle cx="{x}" cy="{y+lift}" r="{r}" fill="url(#g-gold)" opacity="{0.75 + 0.25*math.sin(math.pi*col/6)}"/>')
                else:
                    out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#132347" stroke="rgba(212,175,55,0.18)" stroke-width="2"/>')
    if mode == "wave":  # wave front streak
        out.insert(0, '<rect x="610" y="700" width="70" height="580" fill="url(#g-sweep)"/>')
    return "".join(out)

def pedestal(cx=540, top=1050, w=230, dim=False):
    op = 0.45 if dim else 1
    return (f'<g opacity="{op}"><rect x="{cx-w}" y="{top}" width="{2*w}" height="170" fill="url(#g-slab)"/>'
            f'<ellipse cx="{cx}" cy="{top+170}" rx="{w}" ry="46" fill="#081429"/>'
            f'<ellipse cx="{cx}" cy="{top}" rx="{w}" ry="46" fill="#132347" stroke="rgba(212,175,55,0.35)" stroke-width="3"/></g>')

def coin(cx, cy, r, label=True):
    s = (f'<circle cx="{cx+r*0.08}" cy="{cy+r*0.03}" r="{r}" fill="#7A5F22"/>'
         f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#g-gold)"/>'
         f'<circle cx="{cx}" cy="{cy}" r="{r*0.8}" fill="none" stroke="#997715" stroke-width="{r*0.035}"/>')
    if label:
        s += t(cx, cy + r * 0.22, "NIL", r * 0.62, fill="#8A6A12", anchor="middle")
    return s

def sparkle(x, y, s):
    return (f'<path d="M{x} {y-s} L{x+s*0.22} {y-s*0.22} L{x+s} {y} L{x+s*0.22} {y+s*0.22} '
            f'L{x} {y+s} L{x-s*0.22} {y+s*0.22} L{x-s} {y} L{x-s*0.22} {y-s*0.22} Z" fill="{CHAMP}"/>')

def shard(cx, cy, r, rot, a0):
    a1 = a0 + 120
    p0 = (r * math.cos(math.radians(a0)), r * math.sin(math.radians(a0)))
    p1 = (r * math.cos(math.radians(a1)), r * math.sin(math.radians(a1)))
    return (f'<g transform="translate({cx},{cy}) rotate({rot})">'
            f'<path d="M0 0 L{p0[0]:.1f} {p0[1]:.1f} A{r} {r} 0 0 1 {p1[0]:.1f} {p1[1]:.1f} Z" fill="url(#g-gold)" stroke="#7A5F22" stroke-width="5"/></g>')

def streak(x, y0, y1):
    return f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" stroke="rgba(212,175,55,0.35)" stroke-width="4" stroke-dasharray="6 14"/>'

def slab(y, label, sub, w=780, h=118, lit=True):
    x = 540 - w / 2
    top = (f'<path d="M{x} {y} L{x+40} {y-34} L{x+w+40} {y-34} L{x+w} {y} Z" fill="#1A2F5A" '
           f'stroke="rgba(212,175,55,0.45)" stroke-width="2"/>')
    side = f'<path d="M{x+w} {y} L{x+w+40} {y-34} L{x+w+40} {y+h-34} L{x+w} {y+h} Z" fill="#081429"/>'
    front = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="url(#g-slab)" '
             f'stroke="rgba(212,175,55,{0.55 if lit else 0.2})" stroke-width="2"/>')
    txt = ""
    if label:
        txt = (t(x + 40, y + h / 2 + 13, label, 38, "Doto", 900, GOLD, ls=5) +
               t(x + w - 36, y + h / 2 + 13, sub, 36, "Outfit", 400, "#CBD5E1", "end"))
    return top + side + front + txt

# ---------- frames ----------
F = {}
F[1] = base(eyebrow("NCAA FOOTBALL") +
            t(80, 300, "Fewer than", 104) +
            t(72, 520, gold("2%"), 250) +
            t(80, 610, "get drafted.", 64, w=600) +
            dot_field("hook") +
            t(80, 1312, "Source: NCAA, 2025 NFL draft estimate", 24, "JetBrains Mono", 500, MUTED))

F[2] = base(t(80, 280, "The other", 104) +
            t(72, 500, gold("98%"), 250) +
            t(80, 590, "got something better.", 60, w=600) +
            t(80, 662, "Most don't know it.", 46, w=400, fill=MUTED) +
            dot_field("wave"))

F[3] = base(eyebrow("THE TRAP") +
            t(80, 300, "NIL money feels", 104) +
            t(80, 410, "like a " + gold("prize."), 104) +
            '<circle cx="540" cy="790" r="330" fill="url(#g-glow)"/>' +
            pedestal() + coin(540, 790, 200) +
            sparkle(760, 600, 26) + sparkle(330, 700, 18) + sparkle(700, 960, 14))

F[4] = base(t(80, 250, "Treat it like a prize", 92) +
            t(80, 355, "and you " + gold("spend") + " it", 92) +
            t(80, 460, "like one.", 92) +
            pedestal(top=1150, dim=True) +
            streak(210, 540, 620) + shard(210, 680, 110, -20, 200) +
            t(360, 690, "DESIGNER SHOES", 34, "Doto", 900, CHAMP, ls=5) +
            streak(880, 690, 790) + shard(880, 850, 110, 35, 320) +
            t(730, 860, "DESIGNER SHADES", 34, "Doto", 900, CHAMP, "end", 5) +
            streak(250, 880, 960) + shard(250, 1020, 110, 140, 80) +
            t(400, 1030, "A NIGHT OUT", 34, "Doto", 900, CHAMP, ls=5))

F[5] = base(pedestal(top=1080, dim=True) +
            t(540, 560, "None of it is wrong on its own.", 50, w=400, fill=MUTED, anchor="middle") +
            t(540, 700, "All of it is wrong", 96, anchor="middle") +
            t(540, 812, "as the " + gold("whole plan."), 96, anchor="middle"))

arc = []
for i in range(0, 43):
    x = 100 + i * 21.5
    y = 1030 - 250 * math.exp(-((x - 600) / 240) ** 2)
    arc.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="7" fill="url(#g-gold)" opacity="{0.35 + 0.65*math.exp(-((x-600)/300)**2):.2f}"/>')
years = "".join(
    f'<rect x="{80 + k*188}" y="1070" width="172" height="56" rx="8" fill="url(#g-slab)" stroke="rgba(212,175,55,0.55)" stroke-width="2"/>'
    + t(80 + k * 188 + 86, 1180, f"Y{k+1}", 28, "JetBrains Mono", 500, MUTED, "middle") for k in range(5))
F[6] = base(t(64, 540, gold("5"), 440) +
            t(370, 540, "years", 130) +
            t(80, 660, "to build while", 62, w=600) +
            t(80, 735, "the attention peaks.", 62, w=600) +
            '<circle cx="600" cy="790" r="90" fill="url(#g-glow)"/>' + "".join(arc) + years)

F[7] = base(t(80, 250, "A CEO sees NIL money", 88) +
            t(80, 355, "as an " + gold("input."), 88) +
            slab(1090, "CAPITAL", "to deploy") +
            slab(930, "PROOF", "to pitch") +
            slab(770, "RELATIONSHIPS", "that outlast the deal") +
            coin(150, 640, 52, label=False) +
            '<path d="M150 705 L150 740" stroke="rgba(212,175,55,0.6)" stroke-width="4" stroke-dasharray="6 8"/>')

rays = "".join(
    f'<line x1="540" y1="660" x2="{540 + 330*math.cos(math.radians(a)):.0f}" y2="{660 + 330*math.sin(math.radians(a)):.0f}" '
    f'stroke="rgba(243,229,171,0.10)" stroke-width="6"/>' for a in range(0, 360, 20))
F[8] = base(t(80, 230, "Legacy is what you", 96) +
            t(80, 340, "build " + gold("off the field."), 96) +
            rays + '<circle cx="540" cy="660" r="240" fill="url(#g-glow)"/>' +
            slab(1160, "", "", lit=False) + slab(1030, "", "", lit=False) + slab(900, "", "") +
            compass(540, 680, 300))

F[9] = base('<circle cx="540" cy="560" r="300" fill="url(#g-glow)" opacity="0.6"/>' +
            '<rect x="390" y="410" width="300" height="300" rx="56" fill="#0B1B38" stroke="rgba(212,175,55,0.4)" stroke-width="3"/>' +
            compass(540, 560, 220) +
            '<line x1="240" y1="800" x2="840" y2="800" stroke="rgba(212,175,55,0.2)" stroke-width="2"/>' +
            t(540, 880, "PIVOT ATHLETIC CONSULTING", 42, "Outfit", 700, WHITE, "middle", 6) +
            t(540, 960, "pivotpac.com", 40, "JetBrains Mono", 500, GOLD, "middle"))

# ---------- scene notes ----------
SCENES = [
    (1, "Hook", "0:00 to 0:04",
     ["NCAA FOOTBALL", "Fewer than 2% get drafted.", "Source: NCAA, 2025 NFL draft estimate"],
     "100 dots ripple in from the center. Headline rises in. At 2.0s two dots ignite gold with a soft bloom.",
     "Instanced spheres, one emission shader per dot. Slow camera push-in."),
    (2, "The other 98%", "0:04 to 0:08",
     ["The other 98% got something better.", "Most don't know it. (enters at 6.5s)"],
     "A wave sweeps left to right. The 98 dots lift and turn gold. The two pros stay white.",
     "Dot height and color driven by one moving wave."),
    (3, "The trap", "0:08 to 0:11.5",
     ["THE TRAP", "NIL money feels like a prize."],
     "Camera glides right. A gold NIL coin drops onto a pedestal, settles with a half spin and catches light like a trophy.",
     "Real metallic gold lit by a studio HDRI. Embossed NIL."),
    (4, "Spent like one", "0:11.5 to 0:14.5",
     ["Treat it like a prize and you spend it like one.", "DESIGNER SHOES", "DESIGNER SHADES", "A NIGHT OUT"],
     "The coin cracks into three pieces. Each one drops out of frame as its label flashes.",
     "Fractured coin pieces with keyed tumbles and motion blur."),
    (5, "The whole plan", "0:14.5 to 0:17.5",
     ["None of it is wrong on its own.", "All of it is wrong as the whole plan."],
     "Empty pedestal. The warm light drops to one cool key light. Stillness after the fall. Text holds.",
     "Lighting change only. Cheapest scene to cut if we need time."),
    (6, "The window", "0:17.5 to 0:21.5",
     ["5 years to build while the attention peaks."],
     "Five year slabs draw in left to right. A dotted attention curve rises over them, peaks mid-window and falls.",
     "Curve built from dots so it matches the hook."),
    (7, "Think like a CEO", "0:21.5 to 0:27.5",
     ["A CEO sees NIL money as an input.", "CAPITAL to deploy", "PROOF to pitch", "RELATIONSHIPS that outlast the deal"],
     "A new coin drops in and becomes the base. Three slabs stack, one every 1.2s, each label typing on in Doto.",
     "Soft-card slabs: navy faces, gold edge light."),
    (8, "Legacy", "0:27.5 to 0:31",
     ["Legacy is what you build off the field."],
     "The gold compass mark lowers onto the top of the stack. Light flares out. Camera cranes up and back.",
     "Compass mark extruded from the brand SVG in gold metal."),
    (9, "End card", "0:31 to 0:34",
     ["PIVOT ATHLETIC CONSULTING", "pivotpac.com"],
     "Compass settles into its navy tile. Holds 2s so the last frame works as a thumbnail.",
     "Final frame also exported as the LinkedIn thumbnail."),
]

cards = []
for n, title, time, onscreen, motion, blender in SCENES:
    lines = "".join(f"<li>{html.escape(s)}</li>" for s in onscreen)
    cards.append(f"""
<article class="card">
  <div class="frame">{F[n]}</div>
  <div class="meta">
    <div class="row"><span class="num">{n:02d}</span><span class="title">{title}</span><span class="time">{time}</span></div>
    <div class="lab">On screen</div><ul>{lines}</ul>
    <div class="lab">Motion</div><p>{motion}</p>
    <div class="lab">In Blender</div><p>{blender}</p>
  </div>
</article>""")

DEFS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
<pattern id="g-dots" width="36" height="36" patternUnits="userSpaceOnUse"><circle cx="18" cy="18" r="2.4" fill="#D4AF37" opacity="0.15"/></pattern>
<radialGradient id="g-vig" cx="50%" cy="45%" r="75%"><stop offset="55%" stop-color="#06101E" stop-opacity="0"/><stop offset="100%" stop-color="#02060D" stop-opacity="0.85"/></radialGradient>
<linearGradient id="g-gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF1BD"/><stop offset="0.5" stop-color="#D4AF37"/><stop offset="1" stop-color="#AA820A"/></linearGradient>
<linearGradient id="g-compass" x1="8" y1="8" x2="92" y2="92" gradientUnits="userSpaceOnUse"><stop stop-color="#FFF0BE"/><stop offset="0.5" stop-color="#D4AF37"/><stop offset="1" stop-color="#997715"/></linearGradient>
<radialGradient id="g-glow"><stop offset="0" stop-color="#D4AF37" stop-opacity="0.45"/><stop offset="1" stop-color="#D4AF37" stop-opacity="0"/></radialGradient>
<linearGradient id="g-sweep" x1="0" x2="1"><stop offset="0" stop-color="#F3E5AB" stop-opacity="0"/><stop offset="0.6" stop-color="#F3E5AB" stop-opacity="0.22"/><stop offset="1" stop-color="#F3E5AB" stop-opacity="0"/></linearGradient>
<linearGradient id="g-slab" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0D1E3D"/><stop offset="1" stop-color="#081429"/></linearGradient>
</defs></svg>"""

PAGE = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Storyboard: The Other 98% (LinkedIn motion graphic)</title>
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
.opt{{font:500 13px 'JetBrains Mono',monospace;color:var(--gold)}}
.rec{{color:var(--gold);font-weight:600}}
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
table{{width:100%;border-collapse:collapse;font-size:15px}}
td{{padding:9px 0;border-bottom:1px solid rgba(255,255,255,.08);vertical-align:top}}
td:first-child{{font:500 13px 'JetBrains Mono',monospace;color:var(--muted);width:170px;padding-right:14px}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:22px;margin-top:22px}}
.two ul{{margin:0;padding-left:18px;color:#CBD5E1}} .two li{{margin:6px 0}}
footer{{margin-top:36px;font:500 13px 'JetBrains Mono',monospace;color:var(--muted);display:flex;justify-content:space-between;
  border-top:1px solid var(--bord);padding-top:18px}}
</style></head><body>{DEFS}<main>
<div class="eyebrow">Storyboard · For approval</div>
<h1>The Other <span>98%</span></h1>
<p class="lede">A 34-second motion graphic to run with the LinkedIn post on NIL money as an input. Built in Blender, read on mute, in the PAC navy and gold system.</p>
<div class="chips"><span class="chip">1080 × 1350 · 4:5</span><span class="chip">34 s · 30 fps</span><span class="chip">9 scenes</span><span class="chip">Silent, text-led</span><span class="chip">Blender 5.3 · Cycles</span><span class="chip">Copy: PAC ship gate passed</span></div>

<section class="panel"><div class="eyebrow">Your calls</div><h2>Four things to approve before I render</h2><div class="decide">
  <div class="dec"><b>1 · The 2% stat</b>
    <span class="opt">A · As posted</span><p>"Fewer than 2% of NCAA athletes turn pro." The NCAA has no single overall figure. Its sport-by-sport estimates run higher in baseball (4.9% drafted) and men's hockey (7.5%).</p>
    <span class="opt">B · Scoped</span> <span class="rec">Recommended</span><p>"NCAA football: fewer than 2% get drafted." The NCAA puts the 2025 NFL draft at 1.4%. It's on screen and sourced, so nobody can poke a hole in it. The 98% still works.</p></div>
  <div class="dec"><b>2 · Brand names</b><p>Pradas and Cartier stay in the post. On screen they become "Designer shoes" and "Designer shades," which keeps other companies' trademarks out of a PAC-branded video.</p></div>
  <div class="dec"><b>3 · Length and format</b><p>34 seconds at 4:5, the format that fills the most of a phone screen in the LinkedIn feed. If you want it shorter, scene 05 goes first and saves 3 seconds.</p></div>
  <div class="dec"><b>4 · Sound</b><p>Built to work on mute. No music, because I have no licensed track to use here. Add one in an editor if you want it.</p></div>
</div></section>

<div class="grid">{''.join(cards)}</div>

<div class="two">
<section class="panel"><div class="eyebrow">Production plan</div><h2>After you approve</h2><table>
<tr><td>01 · Look test</td><td>Render 4 full-size stills (scenes 01, 03, 07, 09) so you can check the look before the full render.</td></tr>
<tr><td>02 · Full render</td><td>About 1,020 frames in Cycles. My estimate is 45 to 75 minutes on this machine, which has no graphics card.</td></tr>
<tr><td>03 · Deliver</td><td>MP4 for LinkedIn, a thumbnail PNG, the .blend file and the build script, committed to the repo.</td></tr>
<tr><td>Build method</td><td>One Blender scene and one continuous camera path, all built from a Python script. Copy changes are a re-run, not a rebuild.</td></tr>
</table></section>
<section class="panel"><div class="eyebrow">Risks</div><h2>Where this could go wrong</h2><ul>
<li>Every change after the full render costs another hour or so. Lock the copy before I start.</li>
<li>Nine scenes in 34 seconds is dense for viewers on mute. If it feels rushed, cut scene 05.</li>
<li>Badly lit 3D gold looks cheap. The look test is where we catch that.</li>
<li>Storyboard frames are flat sketches. Blender adds depth, light and motion blur, so the final will look different.</li>
</ul></section>
</div>

<footer><span>PIVOT ATHLETIC CONSULTING</span><span>pivotpac.com</span></footer>
</main></body></html>"""

open(OUT, "w").write(PAGE)
print("wrote", OUT, len(PAGE) // 1024, "KB")
