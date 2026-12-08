"""
Builds fonts/PivotDisplay-Regular.ttf from fonts/Marcellus-Regular.ttf.

Marcellus draws the top of the capital P with a dip at the stem corner and a
rise into the bowl, and curls the ends of the T bar slightly up. The PIVOT
logo has a flat cap line, so this snaps every outline point of P and T that
sits within SNAP_TOL font units of the cap height onto it. The cap height is
taken from the I, which Marcellus draws dead flat.

Fixing the font (rather than the 3D geometry) keeps the letters as live text
in Blender, so its outline thickening still works.

Marcellus is under the SIL Open Font License with the Reserved Font Name
"Marcellus", so the modified font is renamed "Pivot Display".

Run with any Python that has fontTools (pip install fonttools):
    python3 make_pivot_font.py
"""

import os

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "fonts", "Marcellus-Regular.ttf")
DST = os.path.join(HERE, "fonts", "PivotDisplay-Regular.ttf")

FIX_GLYPHS = "PT"
SNAP_TOL = 14          # font units (2048 per em); the P's dip is 7, its bowl overshoot 12
NEW_FAMILY = "Pivot Display"
NEW_PS_NAME = "PivotDisplay-Regular"


def snap_glyph(glyf, name, cap):
    g = glyf[name]
    coords, ends, flags = g.getCoordinates(glyf)
    new_coords, new_flags, new_ends = [], [], []
    start = 0
    moved = 0
    for end in ends:
        pts = []
        for i in range(start, end + 1):
            x, y = coords[i]
            if y != cap and abs(y - cap) <= SNAP_TOL:
                y = cap
                moved += 1
            on_curve = flags[i] & 1
            # Drop an on-curve point that now sits on top of the previous one
            if pts and pts[-1][2] and on_curve and pts[-1][:2] == (x, y):
                continue
            pts.append((x, y, on_curve, flags[i]))
        if len(pts) > 1 and pts[0][2] and pts[-1][2] and pts[0][:2] == pts[-1][:2]:
            pts.pop()
        for x, y, _, fl in pts:
            new_coords.append((x, y))
            new_flags.append(fl)
        new_ends.append(len(new_coords) - 1)
        start = end + 1

    g.coordinates = GlyphCoordinates(new_coords)
    g.flags = bytearray(new_flags)
    g.endPtsOfContours = new_ends
    # Hinting instructions reference point numbers, so drop them for this glyph
    g.program = ttProgram.Program()
    g.program.fromBytecode(b"")
    g.recalcBounds(glyf)
    return moved, len(coords) - len(new_coords)


def rename(font):
    for rec in font["name"].names:
        if rec.nameID in (1, 16):
            rec.string = NEW_FAMILY
        elif rec.nameID == 4:
            rec.string = f"{NEW_FAMILY} Regular"
        elif rec.nameID == 6:
            rec.string = NEW_PS_NAME
        elif rec.nameID == 3:
            rec.string = f"{NEW_PS_NAME}; modified from Marcellus (flat P and T cap line)"


def main():
    font = TTFont(SRC)
    glyf = font["glyf"]
    cmap = font.getBestCmap()
    i_coords, _, _ = glyf[cmap[ord("I")]].getCoordinates(glyf)
    cap = max(y for _, y in i_coords)
    for ch in FIX_GLYPHS:
        moved, dropped = snap_glyph(glyf, cmap[ord(ch)], cap)
        print(f"{ch}: snapped {moved} points to cap {cap}, dropped {dropped} duplicates")
    rename(font)
    font.save(DST)
    print(f"saved {DST}")


if __name__ == "__main__":
    main()
