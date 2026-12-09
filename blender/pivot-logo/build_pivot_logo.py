"""
PIVOT Athletic Consulting - 3D logo still and reveal (Blender 5.x, Cycles)

Builds the full scene from scratch: extruded PIVOT letters, the O ring,
the faceted gold compass star, the gold tagline, a navy wall, studio
lighting, camera, compositor glow and (optionally) the 5.5-second reveal.

Square still (the original first pass):
    blender -b --factory-startup -P build_pivot_logo.py -- \
        --save pivot_logo.blend --render renders/pivot_still.png

Vertical Reels reveal (1080 x 1920, 30 fps, 164 frames):
    blender -b --factory-startup -P build_pivot_logo.py -- \
        --format reels --animate --save pivot_reveal_reels.blend \
        --timing renders/reels/reveal_timing.json
    renders/reels/render_frames.sh
    python3 make_reveal_audio.py
    renders/reels/encode_mp4.sh

--timing writes the animation curves to JSON so make_reveal_audio.py can
build the sound from the same motion (ratchet ticks follow the spin).

Other flags: --samples N, --percent 50 (resolution scale for previews),
--frame N (frame used by --render), --frames A-B (range for --render-anim).

Or open Blender, go to the Scripting tab, open this file and press Run
(edit DEFAULTS below to pick the format and animation).
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
# Marcellus with the P and T tops snapped flat (see make_pivot_font.py)
FONT_PATH = os.path.join(HERE, "fonts", "PivotDisplay-Regular.ttf")

DEFAULTS = {"format": "square", "animate": False}

FORMATS = {
    # name: (width, height, PIVOT width as share of frame width)
    "square": (1080, 1080, 0.81),
    "reels": (1080, 1920, 0.80),
}
SAMPLES_STILL = 160
SAMPLES_ANIM = 32
FPS = 30
STAR_ARRIVE = 40          # star is in the O at logo size, still turning slowly
LOCK_FRAME = 46           # star stops dead at north: the lock (1.5 s)
TAGLINE_DONE = LOCK_FRAME + 58
CAMERA_SETTLE = TAGLINE_DONE + 24   # camera push-in comes to rest here
FRAME_END = TAGLINE_DONE + 60       # full logo holds for 2 seconds
SWIPE_START = LOCK_FRAME + 2        # the O starts splitting open right after the lock
SWIPE_HIT = LOCK_FRAME + 13         # blades leave the O on the clip's second hit (1.93 s)
SWIPE_END = SWIPE_HIT + 18          # P and T finish together
SWIPE_SLANT = 0.40                  # tan of the blade's lean from vertical (about 22 degrees, "/")
SWIPE_KNEE = 0.3                    # Reveal value when the blades clear the O

# Layout is in "cap units": PIVOT cap height = 1.0
CAP = 1.0
LETTER_DEPTH = 0.09        # half-depth of the extrusion (Blender extrude is +/-)
LETTER_BEVEL = 0.012
LETTER_WEIGHT = 0.028      # outline offset that thickens Marcellus to match the logo
GAPS = {"P-I": 0.10, "I-V": 0.07, "V-O": 0.11, "O-T": 0.04}

RING_OUTER_R = 0.52
RING_STROKE = 0.155

STAR_CARDINAL_R = 0.72     # N/E/S/W tips
STAR_DIAGONAL_R = 0.45     # NE/SE/SW/NW tips
STAR_VALLEY_R = 0.21       # inner notches between arms
STAR_HEIGHT = 0.09         # how far the faceted center rises (facets tilt 40 degrees)
STAR_GOLD = "#E4B868"      # champagne gold: pale highlights, bronze shadows
STAR_RIDGE_BEVEL = 0.006   # rounded arm ridges that catch the ridge light
STAR_RIDGE_LIGHT = 250     # watts, the light that only the star ridges catch
STAR_Z = LETTER_DEPTH + 0.03

TAGLINE = "ATHLETIC CONSULTING"
TAGLINE_CAP = 0.14
TAGLINE_GAP = 0.28         # PIVOT baseline to top of tagline caps
TAGLINE_WIDTH_RATIO = 0.98 # tagline width as share of PIVOT width

WALL_Z = -0.32

GLOW_RADIUS = 1.25         # warm halo behind the star
GLOW_STRENGTH = 0.45

# Brand colors (PAC design system)
NAVY_MIDNIGHT = "#06101E"
NAVY_DEEP = "#0B1B38"
NAVY_SLATE = "#132347"
PIVOT_GOLD = "#D4AF37"
CHAMPAGNE = "#F3E5AB"
WHITE_LETTER = "#FBFBFA"
EDGE_GOLD = "#FFCF6E"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"save": None, "render": None, "render-anim": None, "samples": None,
            "percent": None, "frame": None, "frames": None, "timing": None,
            "format": DEFAULTS["format"], "animate": DEFAULTS["animate"]}
    flags = {"animate"}
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key in flags:
            opts[key] = True
            i += 1
        elif key in opts and i + 1 < len(argv):
            opts[key] = argv[i + 1]
            i += 2
        else:
            i += 1
    if opts["render-anim"]:
        opts["animate"] = True
    if opts["format"] not in FORMATS:
        raise SystemExit(f"--format must be one of {list(FORMATS)}")
    return opts


def hex_to_linear(hex_str, alpha=1.0):
    hex_str = hex_str.lstrip("#")
    srgb = [int(hex_str[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, alpha)


# --------------------------------------------------------------------------
# Scene reset
# --------------------------------------------------------------------------
def reset_scene(fmt):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = f"PAC_Logo_{fmt}"
    return scene


def get_collection(name, parent=None):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    parent = parent or bpy.context.scene.collection
    if col.name not in parent.children:
        parent.children.link(col)
    return col


def link(obj, col):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


# --------------------------------------------------------------------------
# Materials
# --------------------------------------------------------------------------
def principled(name, color, metallic=0.0, roughness=0.5, coat=0.0, coat_rough=0.1):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_to_linear(color)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_rough
    return mat


def gold_material(name, roughness=0.18):
    """Polished gold with a champagne edge tint."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#E3AC36")
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular Tint"].default_value = hex_to_linear("#FFE7A6")
    return mat


def star_gold_material(name, roughness=0.2):
    """Brushed champagne gold for the star. Fine streaks run out along each
    arm (radial in object space) with matching anisotropic highlights, like
    satin-finished metal."""
    mat = gold_material(name, roughness)
    nt = mat.node_tree
    n, l = nt.nodes, nt.links
    bsdf = n["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_to_linear(STAR_GOLD)
    bsdf.inputs["Specular Tint"].default_value = hex_to_linear("#FFF1D0")
    bsdf.inputs["Anisotropic"].default_value = 0.35
    tangent = n.new("ShaderNodeTangent")
    tangent.direction_type = "RADIAL"
    tangent.axis = "Z"
    l.new(tangent.outputs["Tangent"], bsdf.inputs["Tangent"])

    # Polar coordinates: high frequency around the star, low along each arm
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs[0])
    ang = n.new("ShaderNodeMath")
    ang.operation = "ARCTAN2"
    l.new(sep.outputs["Y"], ang.inputs[0])
    l.new(sep.outputs["X"], ang.inputs[1])
    rad = n.new("ShaderNodeVectorMath")
    rad.operation = "LENGTH"
    l.new(tc.outputs["Object"], rad.inputs[0])
    across = n.new("ShaderNodeMath")
    across.operation = "MULTIPLY"
    across.inputs[1].default_value = 90.0
    l.new(ang.outputs[0], across.inputs[0])
    along = n.new("ShaderNodeMath")
    along.operation = "MULTIPLY"
    along.inputs[1].default_value = 3.0
    l.new(rad.outputs["Value"], along.inputs[0])
    uv = n.new("ShaderNodeCombineXYZ")
    l.new(across.outputs[0], uv.inputs["X"])
    l.new(along.outputs[0], uv.inputs["Y"])
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    l.new(uv.outputs[0], noise.inputs["Vector"])
    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = roughness * 0.75
    rough.inputs["To Max"].default_value = roughness * 1.35
    l.new(noise.outputs["Fac"], rough.inputs["Value"])
    l.new(rough.outputs["Result"], bsdf.inputs["Roughness"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.3
    bump.inputs["Distance"].default_value = 0.002
    l.new(noise.outputs["Fac"], bump.inputs["Height"])
    l.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def add_reveal_mask(mat, mode, x_range=None, edge_width=0.035, edge_strength=7.0,
                    ref_obj=None, slant=0.0, knee=(0.5, 0.5), far=(1.0, 1.0)):
    """Wraps a material so it can be revealed by animating two Value nodes:
    "Reveal" (0 = hidden, 1 = fully shown) and "Edge_Glow" (gold line on the
    leading edge, 0 = off). LINEAR wipes left to right across x_range
    (object space).
    SPLIT opens from a slanted line through ref_obj's origin: two parallel
    diagonal blades sweep out left and right. Up to knee = (distance, Reveal)
    both blades move together, which opens the O evenly. Past it each side
    stretches to its own far distance (left, right), so both finish at
    Reveal 1. edge_width is in scene units for SPLIT, a share of the sweep
    for LINEAR."""
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes["Material Output"]
    bsdf = nodes["Principled BSDF"]

    tc = nodes.new("ShaderNodeTexCoord")
    if ref_obj is not None:
        tc.object = ref_obj
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(tc.outputs["Object"], sep.inputs[0])

    def math_node(op, a=None, b=None):
        n = nodes.new("ShaderNodeMath")
        n.operation = op
        for idx, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[idx].default_value = v
            else:
                links.new(v, n.inputs[idx])
        return n

    if mode == "SPLIT":
        # s: signed distance across the blade (x minus its lean); t: 0 at the
        # center line, 1 at the far end of each side
        s_ = math_node("SUBTRACT", sep.outputs["X"],
                       math_node("MULTIPLY", sep.outputs["Y"], slant).outputs[0])
        a = math_node("ABSOLUTE", s_.outputs[0])
        k_dist, k_val = knee
        on_left = math_node("LESS_THAN", s_.outputs[0], 0.0)
        # Outer stretch per side: (far - knee) / (1 - knee value), in units per Reveal
        stretch = math_node("ADD", math_node("MULTIPLY", on_left.outputs[0],
                                             (far[0] - far[1]) / (1 - k_val)).outputs[0],
                            (far[1] - k_dist) / (1 - k_val))
        t_in = math_node("MULTIPLY", a.outputs[0], k_val / k_dist)
        t_out = math_node("ADD", math_node("DIVIDE", math_node("SUBTRACT", a.outputs[0], k_dist)
                                           .outputs[0], stretch.outputs[0]).outputs[0], k_val)
        inner = math_node("LESS_THAN", a.outputs[0], k_dist)
        t = math_node("ADD", t_out.outputs[0], math_node(
            "MULTIPLY", inner.outputs[0],
            math_node("SUBTRACT", t_in.outputs[0], t_out.outputs[0]).outputs[0]).outputs[0])
        # Scene units per Reveal at this point, so the edge line has one width
        side_reach = math_node("ADD", math_node("MULTIPLY", inner.outputs[0],
                                                k_dist / k_val).outputs[0],
                               math_node("MULTIPLY", math_node("SUBTRACT", 1.0, inner.outputs[0])
                                         .outputs[0], stretch.outputs[0]).outputs[0])
    else:
        rng = nodes.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value = x_range[0]
        rng.inputs["From Max"].default_value = x_range[1]
        links.new(sep.outputs["X"], rng.inputs["Value"])
        t = rng

    reveal = nodes.new("ShaderNodeValue")
    reveal.name = reveal.label = "Reveal"
    reveal.outputs[0].default_value = 1.0
    edge = nodes.new("ShaderNodeValue")
    edge.name = edge.label = "Edge_Glow"
    edge.outputs[0].default_value = 0.0

    visible = math_node("LESS_THAN", t.outputs[0], reveal.outputs[0])
    dist = math_node("SUBTRACT", reveal.outputs[0], t.outputs[0])
    if mode == "SPLIT":
        dist = math_node("MULTIPLY", dist.outputs[0], side_reach.outputs[0])
    band = nodes.new("ShaderNodeMapRange")
    band.inputs["From Min"].default_value = 0.0
    band.inputs["From Max"].default_value = edge_width
    band.inputs["To Min"].default_value = 1.0
    band.inputs["To Max"].default_value = 0.0
    band.clamp = True
    links.new(dist.outputs[0], band.inputs["Value"])
    band_vis = math_node("MULTIPLY", band.outputs["Result"], visible.outputs[0])
    band_on = math_node("MULTIPLY", band_vis.outputs[0], edge.outputs[0])
    band_str = math_node("MULTIPLY", band_on.outputs[0], edge_strength)

    transparent = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(visible.outputs[0], mix.inputs["Fac"])
    links.new(transparent.outputs["BSDF"], mix.inputs[1])
    links.new(bsdf.outputs["BSDF"], mix.inputs[2])

    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_to_linear(EDGE_GOLD)
    links.new(band_str.outputs[0], em.inputs["Strength"])
    add = nodes.new("ShaderNodeAddShader")
    links.new(mix.outputs["Shader"], add.inputs[0])
    links.new(em.outputs["Emission"], add.inputs[1])
    links.new(add.outputs["Shader"], out.inputs["Surface"])
    return mat


def wall_material():
    mat = bpy.data.materials.new("MAT_Wall_Navy")
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    # Near-zero specular: otherwise the wall mirrors the gold's studio
    # environment and turns a grey haze instead of saturated navy
    bsdf.inputs["Specular IOR Level"].default_value = 0.04

    tex = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    links.new(tex.outputs["Object"], mapping.inputs["Vector"])

    # Fine brushed grain, matching the subtle texture on the reference
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 140.0
    grain.inputs["Detail"].default_value = 8.0
    grain.inputs["Roughness"].default_value = 0.65
    links.new(mapping.outputs["Vector"], grain.inputs["Vector"])

    # Large soft mottling so the navy is not flat
    mottle = nodes.new("ShaderNodeTexNoise")
    mottle.inputs["Scale"].default_value = 1.4
    mottle.inputs["Detail"].default_value = 3.0
    links.new(mapping.outputs["Vector"], mottle.inputs["Vector"])

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = hex_to_linear("#091832")
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = hex_to_linear(NAVY_DEEP)
    links.new(mottle.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------
def eval_bounds(obj):
    """World-space min/max of an object's evaluated geometry."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh()
    mw = obj.matrix_world
    pts = [mw @ v.co for v in mesh.vertices]
    ev.to_mesh_clear()
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def make_text(name, body, size, col, mat, extrude, bevel, offset=0.0, spacing=1.0):
    cu = bpy.data.curves.new(name, type="FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(FONT_PATH, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 4
    cu.offset = offset
    cu.space_character = spacing
    cu.resolution_u = 24
    cu.align_x = "LEFT"
    cu.align_y = "BOTTOM_BASELINE"
    obj = bpy.data.objects.new(name, cu)
    col.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    return obj


def make_ring(name, col, mat, outer_r, stroke, extrude, bevel):
    """A 2D curve with an outer and inner circle: Blender fills it as an annulus,
    so it extrudes and bevels exactly like the letters."""
    cu = bpy.data.curves.new(name, type="CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 4
    segs = 256
    for r, direction in ((outer_r, 1), (outer_r - stroke, -1)):
        sp = cu.splines.new("POLY")
        sp.points.add(segs - 1)
        for i in range(segs):
            a = direction * 2 * math.pi * i / segs
            sp.points[i].co = (r * math.cos(a), r * math.sin(a), 0.0, 1.0)
        sp.use_cyclic_u = True
    obj = bpy.data.objects.new(name, cu)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def make_compass_star(name, col, mat):
    """Faceted 8-point compass star. Each arm has a raised ridge so its two
    halves catch light differently, giving the light/dark split of the logo."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()

    apex = bm.verts.new((0, 0, STAR_HEIGHT))
    back = bm.verts.new((0, 0, -0.02))
    rim = []
    for k in range(8):
        ang = math.pi / 2 - k * math.pi / 4            # start at North, go clockwise
        r = STAR_CARDINAL_R if k % 2 == 0 else STAR_DIAGONAL_R
        # Diagonal arms sit a touch lower so the cardinal arms read on top
        tip_z = 0.004 if k % 2 == 0 else -0.012
        rim.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), tip_z)))
        va = ang - math.pi / 8
        rim.append(bm.verts.new((STAR_VALLEY_R * math.cos(va), STAR_VALLEY_R * math.sin(va), 0.0)))

    n = len(rim)
    for i in range(n):
        a, b = rim[i], rim[(i + 1) % n]
        bm.faces.new((apex, b, a))      # front facets
        bm.faces.new((back, a, b))      # back cap so the star is solid
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Bevel only the arm ridges (center to tip) fully and the silhouette a
    # little. The valleys stay sharp, so each arm reads as a crisp crease.
    weight = bm.edges.layers.float.new("bevel_weight_edge")
    tips = {rim[i] for i in range(0, n, 2)}
    for e in bm.edges:
        vs = set(e.verts)
        if apex in vs and vs & tips:
            e[weight] = 1.0
        elif apex not in vs and back not in vs:
            e[weight] = 0.4
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False

    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    bev = obj.modifiers.new("Edge_Bevel", "BEVEL")
    bev.width = STAR_RIDGE_BEVEL
    bev.segments = 3
    bev.limit_method = "WEIGHT"
    bev.harden_normals = True
    return obj


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------
def build_logo(scene):
    logo_col = get_collection("PAC_Logo")
    root = bpy.data.objects.new("PAC_Logo_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.5
    logo_col.objects.link(root)

    mat_white = principled("MAT_Letter_White", WHITE_LETTER, roughness=0.42,
                           coat=0.25, coat_rough=0.25)
    mat_gold = star_gold_material("MAT_Gold_Star", roughness=0.2)
    mat_gold_text = gold_material("MAT_Gold_Tagline", roughness=0.28)

    # Measure the font on the I (flat top, flat base) so CAP height is exactly 1.0
    probe = make_text("_probe", "I", 1.0, logo_col, None, 0, 0)
    mn, mx = eval_bounds(probe)
    font_size = CAP / (mx.y - mn.y)
    bpy.data.objects.remove(probe)

    letters = {ch: make_text(f"Letter_{ch}", ch, font_size, logo_col, mat_white,
                             LETTER_DEPTH, LETTER_BEVEL, offset=LETTER_WEIGHT)
               for ch in "PIVT"}

    ring = make_ring("O_Ring", logo_col, mat_white, RING_OUTER_R * CAP, RING_STROKE * CAP,
                     LETTER_DEPTH, LETTER_BEVEL)

    # Lay out P I V (O) T left to right using real glyph bounds
    def width_and_lsb(obj):
        obj.location = (0, 0, 0)
        a, b = eval_bounds(obj)
        return b.x - a.x, a.x

    order = [("P", letters["P"]), ("I", letters["I"]), ("V", letters["V"]),
             ("O", ring), ("T", letters["T"])]
    gaps = [GAPS["P-I"], GAPS["I-V"], GAPS["V-O"], GAPS["O-T"]]
    widths, lsbs = [], []
    for key, obj in order:
        if key == "O":
            widths.append(2 * RING_OUTER_R * CAP)
            lsbs.append(-RING_OUTER_R * CAP)
        else:
            w, l = width_and_lsb(obj)
            widths.append(w)
            lsbs.append(l)
    total = sum(widths) + sum(gaps)
    cursor = -total / 2
    for i, (key, obj) in enumerate(order):
        obj.location.x = cursor - lsbs[i]
        if key == "O":
            obj.location.y = CAP / 2
        cursor += widths[i] + (gaps[i] if i < len(gaps) else 0)

    pivot_width = total

    # PIVOT opens as one diagonal split from the O's center, measured on the
    # real geometry: the blades move together until they clear the O, then
    # each side stretches so P and T finish on the same frame.
    o = ring.location
    dg = bpy.context.evaluated_depsgraph_get()
    bpy.context.view_layer.update()

    def split_dists(obj):
        ev = obj.evaluated_get(dg)
        mesh = ev.to_mesh()
        pts = [obj.matrix_world @ v.co for v in mesh.vertices]
        ev.to_mesh_clear()
        return [(p.x - o.x) - SWIPE_SLANT * (p.y - o.y) for p in pts]

    ring_clear = max(abs(d) for d in split_dists(ring)) + 0.02
    far_left = max(-d for ch in "PIV" for d in split_dists(letters[ch])) + 0.04
    far_right = max(split_dists(letters["T"])) + 0.04
    print(f"[PAC] swipe clears the O at {ring_clear:.3f}, "
          f"reaches {far_left:.3f} left and {far_right:.3f} right")
    add_reveal_mask(mat_white, "SPLIT", ref_obj=ring, slant=SWIPE_SLANT,
                    knee=(ring_clear, SWIPE_KNEE), far=(far_left, far_right),
                    edge_width=0.09, edge_strength=4.0)

    # Compass star sits on the ring, slightly proud of the letters
    star = make_compass_star("Compass_Star", logo_col, mat_gold)
    star.location = (ring.location.x, ring.location.y, STAR_Z)

    # Tagline: size to cap height, then stretch tracking to match PIVOT width
    tagline = make_text("Tagline", TAGLINE, 1.0, logo_col, mat_gold_text, 0.012, 0.002,
                        offset=0.0045)
    a, b = eval_bounds(tagline)
    tagline.data.size = TAGLINE_CAP / (b.y - a.y)
    target = pivot_width * TAGLINE_WIDTH_RATIO
    lo, hi = 1.0, 4.0
    for _ in range(22):
        mid = (lo + hi) / 2
        tagline.data.space_character = mid
        a, b = eval_bounds(tagline)
        if (b.x - a.x) < target:
            lo = mid
        else:
            hi = mid
    a, b = eval_bounds(tagline)
    tagline.location.x = -(b.x - a.x) / 2 - a.x
    tagline.location.y = -TAGLINE_GAP - TAGLINE_CAP
    # Mounted just off the wall: no ghost shadow, and real parallax when the camera
    # moves. Its back face must not sit exactly on the wall: while the tagline is
    # transparent (before its wipe) a coplanar back face lets rays skip the wall.
    tagline.location.z = WALL_Z + 0.022
    # Left-to-right wipe across the tagline's own width (object space)
    add_reveal_mask(mat_gold_text, "LINEAR", x_range=(a.x - 0.01, b.x + 0.01),
                    edge_width=0.05, edge_strength=5.0)

    for obj in list(letters.values()) + [ring, star, tagline]:
        obj.parent = root

    block_top = ring.location.y + STAR_CARDINAL_R
    block_bottom = tagline.location.y
    return {"root": root, "star": star, "ring": ring, "tagline": tagline,
            "letters": letters, "pivot_width": pivot_width,
            "block_center_y": (block_top + block_bottom) / 2}


def build_set(scene, logo, fmt):
    set_col = get_collection("PAC_Set")
    star = logo["star"]
    res_x, res_y, width_frac = FORMATS[fmt]

    # Wall
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, WALL_Z))
    wall = bpy.context.active_object
    wall.name = "Wall_Navy"
    wall.data.materials.append(wall_material())
    link(wall, set_col)

    cam_data = bpy.data.cameras.new("CAM_Main")
    cam_data.lens = 85
    cam_data.sensor_width = 36
    cam_data.sensor_fit = "HORIZONTAL"
    cam = bpy.data.objects.new("CAM_Main", cam_data)
    set_col.objects.link(cam)
    frame_w = logo["pivot_width"] / width_frac
    frame_h = frame_w * res_y / res_x
    dist = frame_w * cam_data.lens / cam_data.sensor_width
    if fmt == "square":
        # Matches the reference: caps a touch above center, tagline below
        cam_y = 0.30
    else:
        # Reels: logo block sits 4% above center, clear of the caption and
        # button overlays at the bottom of the screen
        cam_y = logo["block_center_y"] - 0.04 * frame_h
    cam.location = (0.0, cam_y, dist)
    cam.rotation_euler = (0, 0, 0)
    scene.camera = cam

    # Focus target (for a shallow depth-of-field push-in)
    focus = bpy.data.objects.new("CAM_Focus", None)
    focus.location = (star.location.x, star.location.y, 0.0)
    set_col.objects.link(focus)
    cam_data.dof.use_dof = False
    cam_data.dof.focus_object = focus
    cam_data.dof.aperture_fstop = 2.8
    return cam


def build_lighting(scene, star):
    light_col = get_collection("PAC_Lighting")

    def add_light(name, kind, loc, energy, color="#FFFFFF", size=1.0, target=None,
                  spot_size=None, blend=None):
        ld = bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.color = hex_to_linear(color)[:3]
        if kind == "AREA":
            ld.shape = "DISK"
            ld.size = size
        elif kind in ("POINT", "SPOT"):
            ld.shadow_soft_size = size
        if kind == "SPOT":
            ld.spot_size = spot_size
            ld.spot_blend = blend
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        light_col.objects.link(ob)
        if target is not None:
            c = ob.constraints.new("TRACK_TO")
            c.target = target
            c.track_axis = "TRACK_NEGATIVE_Z"
            c.up_axis = "UP_Y"
        return ob

    aim = bpy.data.objects.new("LGT_Aim", None)
    aim.location = (0.0, 0.4, 0.0)
    light_col.objects.link(aim)

    # Light linking keeps the two jobs apart: the key and fill only light the
    # logo, while the wall gets its own lights. The wall stays a deep saturated
    # navy and the letters stay clean white.
    logo_col = bpy.data.collections["PAC_Logo"]
    wall = bpy.data.objects["Wall_Navy"]
    wall_only = bpy.data.collections.new("LL_Wall_Only")
    wall_only.objects.link(wall)

    key_pos = (-4.5, 5.5, 7.5)
    key = add_light("LGT_Key", "AREA", key_pos, 1450, "#FFFBF6", size=3.0, target=aim)
    key.light_linking.receiver_collection = logo_col
    fill = add_light("LGT_Fill", "AREA", (6.0, -2.0, 6.0), 110, "#F0F3FF", size=4.0, target=aim)
    fill.light_linking.receiver_collection = logo_col
    # Wall key: same direction as the key, so the letters drop a soft shadow
    wall_key = add_light("LGT_Wall_Key", "AREA", key_pos, 380, "#C8D4FF", size=3.0, target=aim)
    wall_key.light_linking.receiver_collection = wall_only

    pool_aim = bpy.data.objects.new("LGT_Pool_Aim", None)
    pool_aim.location = (star.location.x - 0.9, star.location.y + 0.35, WALL_Z)
    light_col.objects.link(pool_aim)
    pool = add_light("LGT_Wall_Pool", "SPOT", (star.location.x - 0.9, star.location.y + 0.9, 8.0),
                     5200, "#9FB6F7", size=1.5, target=pool_aim,
                     spot_size=math.radians(48), blend=1.0)
    pool.light_linking.receiver_collection = wall_only

    # Ridge light: a small soft box just above the camera that only the star
    # sees. The facets tilt away from it, so only the rounded ridges catch
    # it, which draws a crisp bright line down the crease of every arm.
    star_only = bpy.data.collections.new("LL_Star_Only")
    star_only.objects.link(star)
    ridge_aim = bpy.data.objects.new("LGT_Ridge_Aim", None)
    ridge_aim.location = star.location.copy()
    light_col.objects.link(ridge_aim)
    ridge = add_light("LGT_Star_Ridge", "AREA", (star.location.x - 0.6, star.location.y + 1.5, 9.0),
                      STAR_RIDGE_LIGHT, "#FFF6E6", size=1.0, target=ridge_aim)
    ridge.light_linking.receiver_collection = star_only

    # Gold glow: an additive glow card behind the star. A warm light on a
    # navy wall mixes to olive, so the halo is added on top instead.
    bpy.ops.mesh.primitive_plane_add(size=1)
    glow = bpy.context.active_object
    glow.name = "FX_Star_Glow"
    glow.scale = (GLOW_RADIUS * 2, GLOW_RADIUS * 2, 1)
    glow.location = (star.location.x, star.location.y + 0.08, WALL_Z + 0.03)
    gm = bpy.data.materials.new("MAT_Star_Glow")
    gm.use_nodes = True
    nt = gm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    # Plane is 1x1 before scale: object coords reach 0.5, so scale x2 for the gradient
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    falloff = nt.nodes.new("ShaderNodeMath")
    falloff.operation = "POWER"
    falloff.inputs[1].default_value = 2.6
    nt.links.new(grad.outputs["Fac"], falloff.inputs[0])
    amount = nt.nodes.new("ShaderNodeMath")
    amount.operation = "MULTIPLY"
    amount.name = "Glow_Strength"
    amount.label = "Glow Strength (animate me)"
    amount.inputs[1].default_value = GLOW_STRENGTH
    nt.links.new(falloff.outputs["Value"], amount.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_to_linear("#FFD58A")
    nt.links.new(amount.outputs["Value"], em.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(tr.outputs["BSDF"], add.inputs[0])
    nt.links.new(em.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], nt.nodes["Material Output"].inputs["Surface"])
    glow.data.materials.append(gm)
    glow.visible_diffuse = False
    glow.visible_glossy = False
    glow.visible_shadow = False
    glow.visible_transmission = False
    link(glow, light_col)

    # Sparkle: tiny hot point that the compositor turns into a star flare
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.008)
    spark = bpy.context.active_object
    spark.name = "FX_Sparkle"
    m = bpy.data.materials.new("MAT_Sparkle")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hex_to_linear("#FFE7A0")
    em.inputs["Strength"].default_value = 160.0
    nt.links.new(em.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    spark.data.materials.append(m)
    spark.visible_diffuse = False
    spark.visible_glossy = False
    spark.visible_shadow = False
    link(spark, light_col)
    spark.parent = star
    spark.location = (0.16, 0.21, STAR_HEIGHT * 0.5)
    return {"key": key, "wall_key": wall_key, "pool": pool, "glow": glow, "spark": spark}


def build_world(scene):
    """Dark navy for everything the camera and diffuse rays see, plus a studio
    gradient that only reflections see. The gold picks up bright upper-left
    light on one side of each facet and falls off on the other."""
    world = bpy.data.worlds.new("WLD_Studio")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes["World Output"]
    base = nodes["Background"]
    base.inputs["Color"].default_value = hex_to_linear(NAVY_MIDNIGHT)
    base.inputs["Strength"].default_value = 0.5

    coord = nodes.new("ShaderNodeTexCoord")
    norm = nodes.new("ShaderNodeVectorMath")
    norm.operation = "NORMALIZE"
    links.new(coord.outputs["Generated"], norm.inputs[0])

    key_dir = Vector((-0.9, 1.0, 0.75)).normalized()
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = key_dir
    links.new(norm.outputs["Vector"], dot.inputs[0])

    ramp = nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.004, 0.006, 0.012, 1)
    cr.elements[1].position = 1.0
    # Kept under about 1.6 so gold highlights stay champagne instead of
    # clipping to flat yellow, with warm mids for bronze shadow sides
    cr.elements[1].color = (1.6, 1.45, 1.2, 1)
    mid = cr.elements.new(0.55)
    mid.color = (0.3, 0.2, 0.08, 1)
    hot = cr.elements.new(0.85)
    hot.color = (1.0, 0.88, 0.7, 1)
    remap = nodes.new("ShaderNodeMapRange")
    remap.inputs["From Min"].default_value = -1.0
    remap.inputs["From Max"].default_value = 1.0
    links.new(dot.outputs["Value"], remap.inputs["Value"])
    links.new(remap.outputs["Result"], ramp.inputs["Fac"])

    studio = nodes.new("ShaderNodeBackground")
    studio.inputs["Strength"].default_value = 1.0
    links.new(ramp.outputs["Color"], studio.inputs["Color"])

    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Glossy Ray"], mix.inputs["Fac"])
    links.new(base.outputs["Background"], mix.inputs[1])
    links.new(studio.outputs["Background"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])


def build_compositor(scene):
    ng = bpy.data.node_groups.new("COMP_PAC_Logo", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-600, 0)

    bloom = ng.nodes.new("CompositorNodeGlare")
    bloom.location = (-300, 0)
    bloom.inputs["Type"].default_value = "Bloom"
    bloom.inputs["Quality"].default_value = "High"
    bloom.inputs["Threshold"].default_value = 1.8
    bloom.inputs["Strength"].default_value = 0.45
    bloom.inputs["Size"].default_value = 0.6

    flare = ng.nodes.new("CompositorNodeGlare")
    flare.location = (0, 0)
    flare.inputs["Type"].default_value = "Streaks"
    flare.inputs["Quality"].default_value = "High"
    flare.inputs["Threshold"].default_value = 12.0
    flare.inputs["Streaks"].default_value = 4
    flare.inputs["Streaks Angle"].default_value = math.radians(45)
    flare.inputs["Fade"].default_value = 0.88
    flare.inputs["Strength"].default_value = 0.6

    out = ng.nodes.new("NodeGroupOutput")
    out.location = (300, 0)
    ng.links.new(rl.outputs["Image"], bloom.inputs["Image"])
    ng.links.new(bloom.outputs["Image"], flare.inputs["Image"])
    ng.links.new(flare.outputs["Image"], out.inputs["Image"])
    scene.compositing_node_group = ng
    scene.render.use_compositing = True


# --------------------------------------------------------------------------
# Animation: 5.5-second reveal at 30 fps
# --------------------------------------------------------------------------
def _fcurves(id_data):
    from bpy_extras import anim_utils
    ad = id_data.animation_data
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return cb.fcurves


def key(owner, prop, frame, value, index=-1, interp="BEZIER", easing="AUTO", back=None):
    """Set a value, keyframe it, and set the easing of the segment that starts here."""
    if index >= 0:
        getattr(owner, prop)[index] = value
    else:
        setattr(owner, prop, value)
    owner.keyframe_insert(prop, index=index, frame=frame)
    path = owner.path_from_id(prop)
    for fc in _fcurves(owner.id_data):
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.01:
                    kp.interpolation = interp
                    kp.easing = easing
                    if back is not None:
                        kp.back = back


def key_vec(owner, prop, frame, vec, **kw):
    for i, v in enumerate(vec):
        key(owner, prop, frame, v, index=i, **kw)


SPIN_START_SPEED = 30.0   # degrees per frame as the star appears (under 45 keeps it from strobing)
SPIN_LOCK_SPEED = 4.5     # degrees per frame in the last frame before it stops dead


def spin_angles(lock):
    """Clockwise Z rotation for frames 1..lock. Speed falls off smoothly from
    SPIN_START_SPEED to SPIN_LOCK_SPEED, and the star stops dead on north at
    the lock frame instead of easing to a stop."""
    n = lock - 1
    speeds = [SPIN_LOCK_SPEED + (SPIN_START_SPEED - SPIN_LOCK_SPEED) * (1 - k / n) ** 2
              for k in range(n)]
    remaining = sum(speeds)
    angles = []
    for k in range(lock):
        angles.append(math.radians(remaining))
        if k < n:
            remaining -= speeds[k]
    angles[-1] = 0.0
    return angles


def build_reveal(scene, logo, lights, cam):
    """Beat sheet (frames at 30 fps). One continuous move into a hard lock,
    then everything builds out from the O with no overshoots.
      1-12    Star appears at frame center, spinning fast and tilted back.
      8-40    It glides into the O, drops to logo size and lays flat, all
              while the spin winds down.
      40-46   In place, still turning slowly.
      46      LOCK (1.5 s): the star stops dead on north. Halo flash, glint,
              and a small pop in scale.
      48-59   PIVOT starts splitting open from the O: two diagonal blades
              ease apart from the star and open the O evenly.
      59-77   On the clip's second hit the blades leave the O and sweep out
              left and right, so P and T land on the same frame.
      84-104  Tagline wipes on left to right.
      104-128 Camera eases to rest on the full logo.
      128-164 Still hold, so the full logo reads for 2 seconds from 104.
    """
    star = logo["star"]
    ring = logo["ring"]
    tagline = logo["tagline"]
    letters = logo["letters"]
    L = LOCK_FRAME

    # Camera: slow push-in and a small drift for parallax
    home = cam.location.copy()
    start = Vector((home.x - 0.10, home.y - 0.10, home.z * 1.14))
    key_vec(cam, "location", 1, start, interp="SINE", easing="EASE_OUT")
    key_vec(cam, "location", CAMERA_SETTLE, home)

    # Wall comes up out of the dark as the star spins in
    for lt in (lights["pool"], lights["wall_key"]):
        full = lt.data.energy
        key(lt.data, "energy", 1, full * 0.25, interp="SINE", easing="EASE_IN_OUT")
        key(lt.data, "energy", L, full)

    # Star glides from frame center into the O, starting from rest and
    # arriving at rest, so there is no stop-and-go
    star_home = star.location.copy()
    star_start = Vector((0.0, star_home.y, star_home.z + 0.35))
    key_vec(star, "location", 1, star_start, interp="CONSTANT")
    key_vec(star, "location", 8, star_start, interp="SINE", easing="EASE_IN_OUT")
    key_vec(star, "location", STAR_ARRIVE, star_home)

    # Scale: grows in, peaks, eases down to logo size. Small pop on the lock.
    for frame, s, interp, easing in ((1, 0.0, "CUBIC", "EASE_OUT"),
                                     (12, 1.3, "SINE", "EASE_IN_OUT"),
                                     (STAR_ARRIVE, 1.0, "LINEAR", "AUTO"),
                                     (L, 1.0, "QUAD", "EASE_OUT"),
                                     (L + 3, 1.04, "SINE", "EASE_IN_OUT"),
                                     (L + 10, 1.0, "LINEAR", "AUTO")):
        key_vec(star, "scale", frame, (s, s, s), interp=interp, easing=easing)

    # Spin: baked one key per frame so the speed curve is exact
    for frame, rz in enumerate(spin_angles(L), start=1):
        key(star, "rotation_euler", frame, rz, index=2,
            interp="CONSTANT" if frame == L else "LINEAR")
    # Coin-like tilt that lays flat as it arrives
    key(star, "rotation_euler", 1, 1.0, index=0, interp="CUBIC", easing="EASE_OUT")
    key(star, "rotation_euler", STAR_ARRIVE, 0.0, index=0, interp="CONSTANT")

    # Lock accents: halo flash that settles to the still's level, and a glint
    glow_val = lights["glow"].active_material.node_tree.nodes["Glow_Strength"].inputs[1]
    key(glow_val, "default_value", 1, 0.0, interp="CONSTANT")
    key(glow_val, "default_value", L, 0.0, interp="QUAD", easing="EASE_OUT")
    key(glow_val, "default_value", L + 3, 1.0, interp="SINE", easing="EASE_IN_OUT")
    key(glow_val, "default_value", L + 26, GLOW_STRENGTH)

    spark = lights["spark"]
    key_vec(spark, "scale", 1, (0, 0, 0), interp="CONSTANT")
    key_vec(spark, "scale", L, (0, 0, 0), interp="QUAD", easing="EASE_OUT")
    key_vec(spark, "scale", L + 3, (2.6, 2.6, 2.6), interp="SINE", easing="EASE_IN_OUT")
    key_vec(spark, "scale", L + 18, (1.0, 1.0, 1.0))

    # PIVOT: one diagonal split out of the O. Ease in through the O, ease
    # out through the letters; the right blade keeps its speed as it leaves
    # the O and the left one speeds up in the gap before the V, so it reads
    # as one move. The letters wait behind the wall
    # until the split starts, so the frames before it don't change.
    hidden_z = WALL_Z - LETTER_DEPTH - LETTER_BEVEL - LETTER_WEIGHT - 0.03
    for ob in letters.values():
        key(ob, "location", 1, hidden_z, index=2, interp="CONSTANT")
        key(ob, "location", SWIPE_START, 0.0, index=2, interp="CONSTANT")
    l_nodes = ring.active_material.node_tree.nodes
    l_reveal, l_edge = l_nodes["Reveal"].outputs[0], l_nodes["Edge_Glow"].outputs[0]
    key(l_reveal, "default_value", 1, 0.0, interp="CONSTANT")
    key(l_reveal, "default_value", SWIPE_START, 0.0, interp="QUAD", easing="EASE_IN")
    key(l_reveal, "default_value", SWIPE_HIT, SWIPE_KNEE, interp="QUAD", easing="EASE_OUT")
    key(l_reveal, "default_value", SWIPE_END, 1.0)
    key(l_edge, "default_value", 1, 1.0, interp="CONSTANT")
    key(l_edge, "default_value", SWIPE_END - 4, 1.0, interp="SINE", easing="EASE_OUT")
    key(l_edge, "default_value", SWIPE_END + 8, 0.0)

    # Tagline wipe
    tag_nodes = tagline.active_material.node_tree.nodes
    t_reveal, t_edge = tag_nodes["Reveal"].outputs[0], tag_nodes["Edge_Glow"].outputs[0]
    key(t_reveal, "default_value", 1, 0.0, interp="CONSTANT")
    key(t_reveal, "default_value", TAGLINE_DONE - 20, 0.0, interp="SINE", easing="EASE_IN_OUT")
    key(t_reveal, "default_value", TAGLINE_DONE, 1.0)
    key(t_edge, "default_value", 1, 1.0, interp="CONSTANT")
    key(t_edge, "default_value", TAGLINE_DONE - 1, 1.0, interp="SINE", easing="EASE_OUT")
    key(t_edge, "default_value", TAGLINE_DONE + 8, 0.0)


def export_timing(path, logo, lights, cam, fmt):
    """Writes the animation curves (sampled every 0.1 frame) and the beat
    frames to JSON, so the sound design follows the exact motion."""
    import json

    def curve(owner, prop, index=-1):
        p = owner.path_from_id(prop)
        for fc in _fcurves(owner.id_data):
            if fc.data_path == p and (index < 0 or fc.array_index == index):
                return fc
        raise KeyError(p)

    step = 0.1
    frames = [1 + i * step for i in range(int(round((FRAME_END - 1) / step)) + 1)]

    def sample(owner, prop, index=-1):
        fc = curve(owner, prop, index)
        return [round(fc.evaluate(f), 6) for f in frames]

    star = logo["star"]
    nodes = lambda ob: ob.active_material.node_tree.nodes
    res_x, _, width_frac = FORMATS[fmt]
    frame_w = logo["pivot_width"] / width_frac
    swipe = sample(nodes(logo["ring"])["Reveal"].outputs[0], "default_value")
    letters = {}
    for ch, ob in logo["letters"].items():
        mn, mx = eval_bounds(ob)
        letters[ch] = {"x": (mn.x + mx.x) / 2, "start": SWIPE_HIT, "end": SWIPE_END}
    data = {
        "fps": FPS, "frame_end": FRAME_END, "step": step,
        "frame_w": frame_w,
        "beats": {"arrive": STAR_ARRIVE, "lock": LOCK_FRAME,
                  "ring": [SWIPE_START, SWIPE_HIT],
                  "swipe": [SWIPE_START, SWIPE_HIT, SWIPE_END],
                  "tagline": [TAGLINE_DONE - 20, TAGLINE_DONE],
                  "camera_settle": CAMERA_SETTLE},
        "letters": letters,
        "curves": {
            "star_rot_z": sample(star, "rotation_euler", 2),
            "star_scale": sample(star, "scale", 0),
            "star_x": sample(star, "location", 0),
            "cam_x": sample(cam, "location", 0),
            # The O is open once the shared reveal reaches the knee
            "ring_reveal": [min(v / SWIPE_KNEE, 1.0) for v in swipe],
            "tagline_reveal": sample(nodes(logo["tagline"])["Reveal"].outputs[0], "default_value"),
            "swipe_reveal": swipe,
            "glow": sample(lights["glow"].active_material.node_tree.nodes["Glow_Strength"].inputs[1],
                           "default_value"),
        },
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(data, fh)
    print(f"[PAC] wrote timing to {path}")


def configure_render(scene, fmt, samples, percent, animate):
    res_x, res_y, _ = FORMATS[fmt]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 8
    scene.cycles.glossy_bounces = 6
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = percent
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8" if animate else "16"
    if animate:
        scene.cycles.adaptive_threshold = 0.015
        scene.render.use_persistent_data = True
        scene.render.use_motion_blur = True
        scene.render.motion_blur_shutter = 0.5
    # Standard keeps the navy saturated and lets the letters hit true white,
    # which matches a flat brand logo better than AgX's filmic roll-off.
    vs = scene.view_settings
    vs.view_transform = "Standard"
    vs.look = "None"
    vs.exposure = 0.0
    scene.frame_start = 1
    scene.frame_end = FRAME_END
    scene.render.fps = FPS


def main():
    opts = parse_args()
    fmt = opts["format"]
    animate = bool(opts["animate"])
    scene = reset_scene(fmt)
    samples = int(opts["samples"]) if opts["samples"] else (SAMPLES_ANIM if animate else SAMPLES_STILL)
    percent = int(opts["percent"]) if opts["percent"] else 100

    logo = build_logo(scene)
    cam = build_set(scene, logo, fmt)
    lights = build_lighting(scene, logo["star"])
    build_world(scene)
    build_compositor(scene)
    configure_render(scene, fmt, samples, percent, animate)
    if animate:
        build_reveal(scene, logo, lights, cam)
        scene.frame_set(FRAME_END)
        if opts["timing"]:
            export_timing(opts["timing"], logo, lights, cam, fmt)

    if opts["save"]:
        # Pack the font into the .blend so the file opens anywhere
        for f in bpy.data.fonts:
            if f.filepath and f.filepath != "<builtin>" and not f.packed_file:
                f.pack()
        path = os.path.abspath(opts["save"])
        bpy.ops.wm.save_as_mainfile(filepath=path, relative_remap=True)
        print(f"[PAC] saved {path}")
    if opts["render"]:
        if opts["frame"]:
            scene.frame_set(int(opts["frame"]))
        scene.render.filepath = os.path.abspath(opts["render"])
        bpy.ops.render.render(write_still=True)
        print(f"[PAC] rendered {scene.render.filepath}")
    if opts["render-anim"]:
        if opts["frames"]:
            a, b = (int(v) for v in opts["frames"].split("-"))
            scene.frame_start, scene.frame_end = a, b
        out_dir = os.path.abspath(opts["render-anim"])
        os.makedirs(out_dir, exist_ok=True)
        scene.render.filepath = os.path.join(out_dir, "pac_reveal_####")
        bpy.ops.render.render(animation=True)
        print(f"[PAC] rendered frames to {out_dir}")


if __name__ == "__main__":
    main()
