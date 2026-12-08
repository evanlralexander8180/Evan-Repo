"""
PIVOT Athletic Consulting - 3D logo still (Blender 5.x, Cycles)

Builds the full scene from scratch: extruded PIVOT letters, the O ring,
the faceted gold compass star, the gold tagline, a navy wall, studio
lighting, camera and compositor glow.

Run headless:
    blender -b --factory-startup -P build_pivot_logo.py -- \
        --save pivot_logo.blend --render renders/pivot_still.png

Or open Blender, go to the Scripting tab, open this file and press Run.

Every object is named and parented to PAC_Logo_Root so the scene is ready
to animate next (star spin, ring draw-on, letter build, camera push).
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
FONT_PATH = os.path.join(HERE, "fonts", "Marcellus-Regular.ttf")

RES_X = 1080
RES_Y = 1080
SAMPLES = 160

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
STAR_HEIGHT = 0.07         # how far the faceted center rises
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


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"save": None, "render": None, "res": None, "samples": None}
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key in opts and i + 1 < len(argv):
            opts[key] = argv[i + 1]
            i += 2
        else:
            i += 1
    return opts


def hex_to_linear(hex_str, alpha=1.0):
    hex_str = hex_str.lstrip("#")
    srgb = [int(hex_str[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, alpha)


# --------------------------------------------------------------------------
# Scene reset
# --------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "PAC_Logo_Still"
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
def principled(name, color, metallic=0.0, roughness=0.5, coat=0.0, coat_rough=0.1,
               emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_to_linear(color)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = coat_rough
    if emission:
        bsdf.inputs["Emission Color"].default_value = hex_to_linear(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def gold_material(name, roughness=0.18):
    """Polished gold with a slight warm tint ramp so facets read rich, not brassy."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = hex_to_linear("#E3AC36")
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = roughness
    # Specular tint on the edge gives the champagne rim seen on the logo
    bsdf.inputs["Specular Tint"].default_value = hex_to_linear("#FFE7A6")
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
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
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
    obj.data.materials.append(mat)
    return obj


def make_ring(name, col, mat, outer_r, stroke, extrude, bevel, offset):
    """A 2D curve with an outer and inner circle: Blender fills it as an annulus,
    so it extrudes and bevels exactly like the letters."""
    cu = bpy.data.curves.new(name, type="CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 4
    cu.offset = offset
    segs = 256
    for r, direction in ((outer_r - offset, 1), (outer_r - stroke + offset, -1)):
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
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False

    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    # A hair of bevel so tips pick up a highlight line
    bev = obj.modifiers.new("Edge_Bevel", "BEVEL")
    bev.width = 0.003
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(20)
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
    mat_gold = gold_material("MAT_Gold_Polished", roughness=0.16)
    mat_gold_text = gold_material("MAT_Gold_Tagline", roughness=0.28)

    # Measure the font so CAP height is exactly 1.0
    probe = make_text("_probe", "P", 1.0, logo_col, mat_white, 0, 0)
    mn, mx = eval_bounds(probe)
    font_size = CAP / (mx.y - mn.y)
    bpy.data.objects.remove(probe)

    letters = {}
    for ch in "PIVT":
        letters[ch] = make_text(f"Letter_{ch}", ch, font_size, logo_col, mat_white,
                                LETTER_DEPTH, LETTER_BEVEL, offset=LETTER_WEIGHT)

    ring = make_ring("O_Ring", logo_col, mat_white, RING_OUTER_R * CAP, RING_STROKE * CAP,
                     LETTER_DEPTH, LETTER_BEVEL, offset=0.0)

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
    # Mounted flat on the wall: no ghost shadow, and real parallax when the camera moves
    tagline.location.z = WALL_Z + 0.014

    for obj in list(letters.values()) + [ring, star, tagline]:
        obj.parent = root

    return root, star, ring, tagline, pivot_width


def build_set(scene, star, pivot_width):
    set_col = get_collection("PAC_Set")

    # Wall
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, WALL_Z))
    wall = bpy.context.active_object
    wall.name = "Wall_Navy"
    wall.data.materials.append(wall_material())
    link(wall, set_col)

    # Camera: PIVOT spans ~81% of frame width like the reference
    cam_data = bpy.data.cameras.new("CAM_Main")
    cam_data.lens = 85
    cam_data.sensor_width = 36
    cam = bpy.data.objects.new("CAM_Main", cam_data)
    set_col.objects.link(cam)
    frame_w = pivot_width / 0.81
    dist = frame_w * cam_data.lens / cam_data.sensor_width
    # Reference: cap center sits slightly above frame center, tagline below
    cam.location = (0.0, 0.30, dist)
    cam.rotation_euler = (0, 0, 0)
    scene.camera = cam

    # Focus target (handy for a shallow-DOF push-in later)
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
    # Key: soft, from upper left
    key = add_light("LGT_Key", "AREA", key_pos, 1450, "#FFFBF6", size=3.0, target=aim)
    key.light_linking.receiver_collection = logo_col
    # Fill: low from the right to keep white letter sides readable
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

    # Gold glow: an additive glow card behind the star. A warm light on a
    # navy wall mixes to olive, so the halo is added on top instead, the
    # same way a motion designer would comp it. Animate its strength to fade it.
    bpy.ops.mesh.primitive_plane_add(size=1)
    glow = bpy.context.active_object
    glow.name = "FX_Star_Glow"
    glow.scale = (GLOW_RADIUS * 2, GLOW_RADIUS * 2, 1)
    glow.location = (star.location.x, star.location.y + 0.08, WALL_Z + 0.03)
    gm = bpy.data.materials.new("MAT_Star_Glow")
    gm.use_nodes = True
    gm.blend_method = "BLEND"
    nt = gm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    nt.links.new(tc.outputs["Object"], grad.inputs["Vector"])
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
    return light_col


def build_world(scene):
    """Dark navy for everything the camera and diffuse rays see, plus a studio
    gradient that only reflections see. The gold picks up bright upper-left
    light on one side of each facet and falls off on the other, which gives
    the compass star its light/dark split."""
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
    cr.elements[1].color = (3.4, 3.1, 2.6, 1)
    mid = cr.elements.new(0.55)
    mid.color = (0.22, 0.19, 0.15, 1)
    hot = cr.elements.new(0.85)
    hot.color = (1.35, 1.2, 1.0, 1)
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


def configure_render(scene, res_x, res_y, samples):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.glossy_bounces = 6
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "16"
    vs = scene.view_settings
    # Standard keeps the navy saturated and lets the letters hit true white,
    # which matches a flat brand logo better than AgX's filmic roll-off.
    vs.view_transform = "Standard"
    vs.look = "None"
    vs.exposure = 0.0
    scene.frame_start = 1
    scene.frame_end = 150
    scene.render.fps = 30


def main():
    opts = parse_args()
    scene = reset_scene()
    res = int(opts["res"]) if opts["res"] else RES_X
    samples = int(opts["samples"]) if opts["samples"] else SAMPLES

    root, star, ring, tagline, pivot_width = build_logo(scene)
    build_set(scene, star, pivot_width)
    build_lighting(scene, star)
    build_world(scene)
    build_compositor(scene)
    configure_render(scene, res, res, samples)

    if opts["save"]:
        # Pack the font into the .blend so the file opens anywhere
        for f in bpy.data.fonts:
            if f.filepath and f.filepath != "<builtin>" and not f.packed_file:
                f.pack()
        path = os.path.abspath(opts["save"])
        bpy.ops.wm.save_as_mainfile(filepath=path, relative_remap=True)
        print(f"[PAC] saved {path}")
    if opts["render"]:
        scene.render.filepath = os.path.abspath(opts["render"])
        bpy.ops.render.render(write_still=True)
        print(f"[PAC] rendered {scene.render.filepath}")


if __name__ == "__main__":
    main()
