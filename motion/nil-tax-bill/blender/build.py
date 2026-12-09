"""PAC motion graphic: Blender scene template (Blender 5.3, Cycles).

Copied into motion/<slug>/blender/build.py by new_project.py. Builds the whole
scene from code and saves a .blend:

    blender -b --factory-startup -noaudio --python build.py -- /tmp/<slug>/scene.blend
    blender -b /tmp/<slug>/scene.blend -f 60          # one test still
    blender -b /tmp/<slug>/scene.blend -a             # full render to /tmp/<slug>/frames/

Layout convention: every scene is laid out in storyboard pixels (1080 x 1350,
origin top-left) and mapped onto a vertical plane in front of the camera, 108 px
per Blender unit, camera about 20 units back. Stations sit 16 units apart on x;
one camera rig travels between them. W(station, x_px, y_px) gives a position.

Object color drives the materials: alpha (index 3) fades a thing in and out, and
red (index 0) boosts its glow. Animate those with fade() and key(..., "color").

The example timeline is a stat hook, then the compass and end card (the PAC
sign-off). Replace the hook with the storyboard's scenes; keep the sign-off.
The worked example of a full piece is motion/nil-other-98/blender/build.py.
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix

try:
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
except ImportError:  # older Blender
    action_get_channelbag_for_slot = None

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAVE = os.path.abspath(argv[0]) if argv else "/tmp/pac-motion/scene.blend"
HERE = os.path.dirname(os.path.abspath(__file__))
FONTDIR = os.path.normpath(os.path.join(HERE, "..", "fonts"))
FRAMES_DIR = os.path.join(os.path.dirname(SAVE), "frames", "f_")

random.seed(98)
pi = math.pi
PX = 1 / 108
# ================================================================== TIMELINE
# Every frame number below is set here or measured from these, so re-timing a scene
# is one edit. Keep this table in step with the storyboard and with audio/build_audio.py.
# Scene windows: 01 hook 0-135, 02 the 1099 135-255, 03 the stack 255-405,
# 04 four deadlines 405-525, 05 states 525-645, 06 protect 645-795, 07 legacy from 795.
T_STAT = 48           # $7,400 slams in
T_DROP = 52           # first of 7 coins drops (one every 4 frames)
T_CRACK = 84          # 8th coin cracks; its 43% falls at T_CRACK + 6
T_HOOK_OUT = 122      # hook text starts leaving (frame 120 is the thumbnail)
T_MOVE_1 = 122        # camera A -> B
T_ZERO = 206          # "$0" pulses as "business." lands
T_MOVE_2A = 242       # camera B -> C
T_SLAB_1 = 302        # INCOME TAX slab sets down
T_SLAB_2 = 352        # SELF-EMPLOYMENT slab drops on top (biggest hit)
T_MOVE_3 = 392        # camera C -> G
T_TILE = 432          # first calendar tile flips up (then every 12 frames)
T_JAN = 474           # Jan 15 lights gold
T_NEXT = 490          # NEXT pill lands on Jan 15
T_MOVE_4 = 512        # camera G -> H
T_CARD = 560          # first return card leaves the deck (then every 15 frames, lands +15)
T_MOVE_5 = 632        # camera H -> P
T_SCAN = 676          # light line scans the coin stack at 30%
T_COIN = 692          # first coin lifts off (then every 12 frames, into the slot +22)
T_PILL = 748          # KEEP RECEIPTS pops; HIRE A CPA at T_PILL + 18
T_PROTECT_OUT = 781   # protect scene leaves
T_MOVE_6 = 784        # camera P -> D settle (28 frames)
T_LEGACY = 795        # compass starts dropping; it lands at T_LEGACY + 32
T_CTA = T_LEGACY + 150  # COMMENT TAX pops (frame 945)
F_END = T_LEGACY + 240  # 1035: end card holds 1.5 s after the call to action

# On-screen copy (passed the PAC ship gate). Storyboard pixels: 1080 x 1350, origin top-left.
LEGACY_1 = "Keep what you"
LEGACY_2 = "earned."
LEGACY_GOLD = ("earned.",)

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
COL = S.collection


# ------------------------------------------------------------------ color
def _s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin(hexs, a=1.0):
    h = hexs.lstrip("#")
    return (_s2l(int(h[0:2], 16) / 255), _s2l(int(h[2:4], 16) / 255), _s2l(int(h[4:6], 16) / 255), a)


NAVY_MID, NAVY_DEEP, NAVY_SLATE, NAVY_SURF = "#06101E", "#0B1B38", "#132347", "#1A2F5A"
GOLD, GOLD_LIGHT, GOLD_DEEP, GOLD_INK = "#D4AF37", "#F3E5AB", "#997715", "#7A5F22"
WHITE, MUTED, CHAMP, SOFT = "#F1F5F9", "#94A3B8", "#FBF3D5", "#CBD5E1"
GRAD = ("#FFF1BD", "#D4AF37", "#AA820A")


# ------------------------------------------------------------------ animation
def _fcurves(idb):
    ad = idb.animation_data
    if action_get_channelbag_for_slot:
        cb = action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return cb.fcurves if cb else []
    return ad.action.fcurves


def key(idb, path, frames, index=-1):
    """frames: [(frame, value, interp, easing), ...]; interp/easing apply to the segment after the key."""
    for item in frames:
        f, v = item[0], item[1]
        interp = item[2] if len(item) > 2 else "BEZIER"
        ease = item[3] if len(item) > 3 else "AUTO"
        if index >= 0:
            getattr(idb, path)[index] = v
        elif isinstance(v, (tuple, list, Vector)):
            prop = getattr(idb, path)
            for i, vv in enumerate(v):
                prop[i] = vv
        else:
            setattr(idb, path, v)
        idb.keyframe_insert(path, index=index, frame=f)
        for fc in _fcurves(idb):
            if fc.data_path == path and (index < 0 or fc.array_index == index):
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - f) < 1e-3:
                        kp.interpolation = interp
                        kp.easing = ease


def v3(s):
    return (s, s, s)


# ------------------------------------------------------------------ nodes
def sock(node, ident, out=False):
    for s in (node.outputs if out else node.inputs):
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def new_mat(name, emissive_only=False):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if emissive_only:
        try:
            m.cycles.emission_sampling = "NONE"
        except Exception:
            pass
    return m, nt.nodes, nt.links.new, out


def math_node(N, L, op, a=None, b=None, clamp=False):
    n = N.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            L(x, n.inputs[i])
    return n.outputs[0]


def fade_emission(N, L, out, color_socket, strength, oi):
    """Emission * strength * objcolor.r, faded by objcolor alpha."""
    sep = N.new("ShaderNodeSeparateColor")
    L(oi.outputs["Color"], sep.inputs[0])
    st = math_node(N, L, "MULTIPLY", sep.outputs["Red"], strength)
    em = N.new("ShaderNodeEmission")
    L(color_socket, em.inputs["Color"])
    L(st, em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    mx = N.new("ShaderNodeMixShader")
    L(oi.outputs["Alpha"], mx.inputs[0])
    L(tr.outputs[0], mx.inputs[1])
    L(em.outputs[0], mx.inputs[2])
    L(mx.outputs[0], out.inputs["Surface"])


def mat_text(name, front=None, side="#475569", gradient=None, strength=1.0):
    m, N, L, out = new_mat(name, True)
    oi = N.new("ShaderNodeObjectInfo")
    geo = N.new("ShaderNodeNewGeometry")
    sxyz = N.new("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], sxyz.inputs[0])
    facing = math_node(N, L, "MULTIPLY", sxyz.outputs["Y"], -1.0)
    is_front = math_node(N, L, "GREATER_THAN", facing, 0.72)
    if gradient:
        tc = N.new("ShaderNodeTexCoord")
        g = N.new("ShaderNodeSeparateXYZ")
        L(tc.outputs["Generated"], g.inputs[0])
        inv = math_node(N, L, "SUBTRACT", 1.0, g.outputs["Y"])
        add = math_node(N, L, "ADD", g.outputs["X"], inv)
        half = math_node(N, L, "MULTIPLY", add, 0.5)
        ramp = N.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.elements[0].color = lin(gradient[0])
        cr.elements[1].color = lin(gradient[2])
        cr.elements.new(0.5).color = lin(gradient[1])
        L(half, ramp.inputs[0])
        front_sock = ramp.outputs["Color"]
    else:
        rgb = N.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = lin(front)
        front_sock = rgb.outputs[0]
    sd = N.new("ShaderNodeRGB")
    sd.outputs[0].default_value = lin(side)
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(is_front, sock(mix, "Factor_Float"))
    L(sd.outputs[0], sock(mix, "A_Color"))
    L(front_sock, sock(mix, "B_Color"))
    fade_emission(N, L, out, sock(mix, "Result_Color", True), strength, oi)
    return m


def mat_glow(name, hexs, strength, radial=True):
    """For planes spanning -1..1 in local XZ: soft radial falloff, faded by object alpha."""
    m, N, L, out = new_mat(name, True)
    oi = N.new("ShaderNodeObjectInfo")
    tc = N.new("ShaderNodeTexCoord")
    vm = N.new("ShaderNodeVectorMath")
    vm.operation = "LENGTH"
    L(tc.outputs["Object"], vm.inputs[0])
    inv = math_node(N, L, "SUBTRACT", 1.0, vm.outputs["Value"], clamp=True)
    soft = math_node(N, L, "POWER", inv, 2.2)
    a = math_node(N, L, "MULTIPLY", soft, oi.outputs["Alpha"])
    sep = N.new("ShaderNodeSeparateColor")
    L(oi.outputs["Color"], sep.inputs[0])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = lin(hexs)
    L(math_node(N, L, "MULTIPLY", sep.outputs["Red"], strength), em.inputs["Strength"])
    tr = N.new("ShaderNodeBsdfTransparent")
    mx = N.new("ShaderNodeMixShader")
    L(a, mx.inputs[0])
    L(tr.outputs[0], mx.inputs[1])
    L(em.outputs[0], mx.inputs[2])
    L(mx.outputs[0], out.inputs["Surface"])
    return m


def mat_shaft(name):
    """Light beam on a trapezoid plane: soft across X, brighter toward the top."""
    m, N, L, out = new_mat(name, True)
    oi = N.new("ShaderNodeObjectInfo")
    tc = N.new("ShaderNodeTexCoord")
    g = N.new("ShaderNodeSeparateXYZ")
    L(tc.outputs["Generated"], g.inputs[0])
    dx = math_node(N, L, "ABSOLUTE", math_node(N, L, "SUBTRACT", g.outputs["X"], 0.5))
    across = math_node(N, L, "POWER", math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", dx, 2.0), clamp=True), 1.8)
    down = math_node(N, L, "ADD", 0.25, math_node(N, L, "MULTIPLY", g.outputs["Z"], 0.75))
    a = math_node(N, L, "MULTIPLY", math_node(N, L, "MULTIPLY", across, down), oi.outputs["Alpha"])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = lin("#B9CBF0")
    em.inputs["Strength"].default_value = 0.2
    tr = N.new("ShaderNodeBsdfTransparent")
    mx = N.new("ShaderNodeMixShader")
    L(a, mx.inputs[0])
    L(tr.outputs[0], mx.inputs[1])
    L(em.outputs[0], mx.inputs[2])
    L(mx.outputs[0], out.inputs["Surface"])
    return m


def mat_metal(name, base, rough=0.2):
    m, N, L, out = new_mat(name)
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = base
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = rough
    L(p.outputs[0], out.inputs["Surface"])
    return m


def mat_navy(name, base=NAVY_DEEP, edge=1.6, rough=0.38, spec=0.35, metal=0.15):
    """Soft-card navy with gold light on bevels and grazing edges."""
    m, N, L, out = new_mat(name)
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = lin(base)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Specular IOR Level"].default_value = spec
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    f = math_node(N, L, "POWER", lw.outputs["Facing"], 3.0)
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = lin(GOLD)
    L(math_node(N, L, "MULTIPLY", f, edge), em.inputs["Strength"])
    add = N.new("ShaderNodeAddShader")
    L(p.outputs[0], add.inputs[0])
    L(em.outputs[0], add.inputs[1])
    L(add.outputs[0], out.inputs["Surface"])
    return m


def mat_dot():
    """Grid dots: obj color R = gold amount, G = white (the pros)."""
    m, N, L, out = new_mat("dot", True)
    oi = N.new("ShaderNodeObjectInfo")
    sep = N.new("ShaderNodeSeparateColor")
    L(oi.outputs["Color"], sep.inputs[0])
    p = N.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = lin(NAVY_SLATE)
    p.inputs["Roughness"].default_value = 0.55
    p.inputs["Emission Color"].default_value = lin(NAVY_SLATE)
    p.inputs["Emission Strength"].default_value = 0.85
    lw = N.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.3
    rim = N.new("ShaderNodeEmission")
    rim.inputs["Color"].default_value = lin(GOLD)
    L(math_node(N, L, "MULTIPLY", math_node(N, L, "POWER", lw.outputs["Facing"], 3.0), 0.5), rim.inputs["Strength"])
    dim = N.new("ShaderNodeAddShader")
    L(p.outputs[0], dim.inputs[0])
    L(rim.outputs[0], dim.inputs[1])
    gm = N.new("ShaderNodeBsdfPrincipled")
    gm.inputs["Base Color"].default_value = (1.0, 0.74, 0.30, 1)
    gm.inputs["Metallic"].default_value = 1.0
    gm.inputs["Roughness"].default_value = 0.22
    gm.inputs["Emission Color"].default_value = lin(GOLD)
    gm.inputs["Emission Strength"].default_value = 0.55
    gold = gm
    white = N.new("ShaderNodeEmission")
    white.inputs["Color"].default_value = lin(CHAMP)
    white.inputs["Strength"].default_value = 2.6
    m1 = N.new("ShaderNodeMixShader")
    L(sep.outputs["Red"], m1.inputs[0])
    L(dim.outputs[0], m1.inputs[1])
    L(gold.outputs[0], m1.inputs[2])
    m2 = N.new("ShaderNodeMixShader")
    L(sep.outputs["Green"], m2.inputs[0])
    L(m1.outputs[0], m2.inputs[1])
    L(white.outputs[0], m2.inputs[2])
    L(m2.outputs[0], out.inputs["Surface"])
    return m


def mat_backdrop():
    """Brand dot grid: gold dots at 15 percent on midnight navy."""
    m, N, L, out = new_mat("backdrop", True)
    tc = N.new("ShaderNodeTexCoord")
    g = N.new("ShaderNodeSeparateXYZ")
    L(tc.outputs["Object"], g.inputs[0])
    c = N.new("ShaderNodeCombineXYZ")
    L(math_node(N, L, "MULTIPLY", g.outputs["X"], 2.0), c.inputs[0])
    L(math_node(N, L, "MULTIPLY", g.outputs["Z"], 2.0), c.inputs[1])
    fr = N.new("ShaderNodeVectorMath")
    fr.operation = "FRACTION"
    L(c.outputs[0], fr.inputs[0])
    sub = N.new("ShaderNodeVectorMath")
    sub.operation = "SUBTRACT"
    L(fr.outputs["Vector"], sub.inputs[0])
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    L(sub.outputs["Vector"], ln.inputs[0])
    mask = math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", ln.outputs["Value"], 0.055), 60.0), clamp=True)
    mix = N.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L(math_node(N, L, "MULTIPLY", mask, 0.17), sock(mix, "Factor_Float"))
    sock(mix, "A_Color").default_value = lin(NAVY_MID)
    sock(mix, "B_Color").default_value = lin(GOLD)
    em = N.new("ShaderNodeEmission")
    L(sock(mix, "Result_Color", True), em.inputs["Color"])
    L(em.outputs[0], out.inputs["Surface"])
    return m


MAT = {
    "white": mat_text("t_white", WHITE, "#64748B"),
    "muted": mat_text("t_muted", MUTED, "#334155"),
    "soft": mat_text("t_soft", SOFT, "#475569"),
    "champ": mat_text("t_champ", CHAMP, GOLD_DEEP, strength=1.15),
    "gold": mat_text("t_gold", gradient=GRAD, side=GOLD_INK),
    "goldsolid": mat_text("t_goldsolid", GOLD, GOLD_INK),
    "halo": mat_glow("halo", GOLD, 1.0),
    "halo_champ": mat_glow("halo_champ", GOLD_LIGHT, 1.4),
    "flashline": mat_text("flashline", "#FFF6D8", "#FFF6D8", strength=7.0),
    "goldemit": mat_text("goldemit", GOLD, GOLD, strength=2.5),
    "sparkle": mat_text("sparkle", CHAMP, CHAMP, strength=5.0),
    "mote": mat_text("mote", GOLD_LIGHT, GOLD_LIGHT, strength=0.8),
    "shaft": mat_shaft("shaft"),
    "metal": mat_metal("gold_metal", (1.0, 0.74, 0.30, 1), 0.2),
    "metal_dark": mat_metal("gold_metal_dark", (0.78, 0.52, 0.16, 1), 0.42),
    "metal_coin": mat_metal("gold_metal_coin", (1.0, 0.70, 0.26, 1), 0.3),
    "navy": mat_navy("navy"),
    "navy_ped": mat_navy("navy_ped", NAVY_SLATE, edge=0.9, rough=0.3),
    "navy_tile": mat_navy("navy_tile", "#0B1B38", edge=2.4, rough=0.5, spec=0.06, metal=0.0),
    "dot": mat_dot(),
    "backdrop": mat_backdrop(),
}
# Inner compass star: champagne metal that glows on cue (object color R)
_m, _N, _L, _out = new_mat("compass_inner", True)
_oi = _N.new("ShaderNodeObjectInfo")
_sep = _N.new("ShaderNodeSeparateColor")
_L(_oi.outputs["Color"], _sep.inputs[0])
_p = _N.new("ShaderNodeBsdfPrincipled")
_p.inputs["Base Color"].default_value = lin(CHAMP)
_p.inputs["Metallic"].default_value = 0.6
_p.inputs["Roughness"].default_value = 0.25
_p.inputs["Emission Color"].default_value = lin(CHAMP)
_L(math_node(_N, _L, "MULTIPLY", _sep.outputs["Red"], 0.55), _p.inputs["Emission Strength"])
_L(_p.outputs[0], _out.inputs["Surface"])
MAT["inner"] = _m


# ------------------------------------------------------------------ geometry
def mesh_obj(name, bm, mat=None, loc=(0, 0, 0), parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    if parent:
        ob.parent = parent
    ob.location = loc
    if mat:
        me.materials.append(mat)
    return ob


def share(name, mesh, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, mesh)
    COL.objects.link(ob)
    ob.location = loc
    return ob


def bevel(ob, w, seg=3):
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width = w
    md.segments = seg
    md.limit_method = "ANGLE"
    md.harden_normals = True
    return md


def prism(poly_xz, depth):
    bm = bmesh.new()
    verts = [bm.verts.new((x, -depth / 2, z)) for x, z in poly_xz]
    face = bm.faces.new(verts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    vs = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=vs, vec=(0, depth, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def box(w, h, d, origin="center"):
    """origin: center | left (x from 0) | bottom (z from 0)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    if origin == "left":
        bmesh.ops.translate(bm, vec=(w / 2, 0, 0), verts=bm.verts)
    elif origin == "bottom":
        bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    return bm


def cylinder(r, depth, seg=96, axis="Z"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=depth)
    if axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, "X"))
    return bm


def torus(R, r, seg=96, rseg=14, axis="Z"):
    bm = bmesh.new()
    grid = []
    for i in range(seg):
        a = 2 * pi * i / seg
        row = []
        for j in range(rseg):
            b = 2 * pi * j / rseg
            row.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        grid.append(row)
    for i in range(seg):
        for j in range(rseg):
            bm.faces.new((grid[i][j], grid[(i + 1) % seg][j], grid[(i + 1) % seg][(j + 1) % rseg], grid[i][(j + 1) % rseg]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, "X"))
    return bm


def sphere(r, seg=24, rings=12):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    return bm


def plane_xz(w=2.0, h=2.0):
    bm = bmesh.new()
    vs = [bm.verts.new((x * w / 2, 0, z * h / 2)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(vs)
    return bm


def rounded_rect(hw, hh, rad, seg=10):
    pts = []
    for cx, cz, a0 in ((hw - rad, hh - rad, 0), (-hw + rad, hh - rad, 90), (-hw + rad, -hh + rad, 180), (hw - rad, -hh + rad, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + rad * math.cos(a), cz + rad * math.sin(a)))
    return pts


def ring_strip(outer, inner):
    bm = bmesh.new()
    o = [bm.verts.new((x, 0, z)) for x, z in outer]
    i = [bm.verts.new((x, 0, z)) for x, z in inner]
    n = len(o)
    for k in range(n):
        bm.faces.new((o[k], o[(k + 1) % n], i[(k + 1) % n], i[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def star4(s):
    pts = []
    for k in range(8):
        a = pi / 2 + k * pi / 4
        rr = s if k % 2 == 0 else s * 0.2
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, 0, z)) for x, z in pts])
    return bm


def aim(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# ------------------------------------------------------------------ text
FONTS = {k: bpy.data.fonts.load(os.path.join(FONTDIR, f)) for k, f in {
    "o400": "outfit-400.ttf", "o600": "outfit-600.ttf", "o700": "outfit-700.ttf", "o800": "outfit-800.ttf", "o900": "outfit-900.ttf",
    "doto": "doto-900.ttf", "mono": "jetbrains-mono-500.ttf"}.items()}


class St:
    def __init__(self, x, z):
        self.x, self.z = x, z


def W(st, xpx, ypx, y=0.0):
    return Vector((st.x + (xpx - 540) * PX, y, st.z + (675 - ypx) * PX))


def mk_text(name, body, font, size_px, mat, spacing=1.0, extrude=0.03, align="LEFT"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = FONTS[font]
    cu.size = size_px * PX
    cu.space_character = spacing
    cu.extrude = extrude
    cu.bevel_depth = min(0.006, extrude * 0.25)
    cu.align_x = align
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    COL.objects.link(ob)
    ob.rotation_euler = (pi / 2, 0, 0)
    ob.color = (1, 1, 1, 0)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    return ob


_mc = {}


def measure(body, font, size_px, spacing=1.0):
    k = (body, font, size_px, spacing)
    if k not in _mc:
        ob = mk_text("__m", body, font, size_px, MAT["white"], spacing, 0.0)
        bpy.context.view_layer.update()
        _mc[k] = ob.dimensions.x
        cu = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
    return _mc[k]


def pen(prefix, font, size_px, spacing=1.0):
    """Pen position after `prefix`: measure prefix + H, minus H alone."""
    return measure(prefix + "H", font, size_px, spacing) - measure("H", font, size_px, spacing)


def words(st, xpx, ypx, text, font, size_px, mat="white", gold=(), gold_mat="gold", align="LEFT", y=0.0, extrude=0.03):
    ws = text.split(" ")
    full = measure(text, font, size_px)
    base = W(st, xpx, ypx, y)
    if align == "CENTER":
        base.x -= full / 2
    elif align == "RIGHT":
        base.x -= full
    objs = []
    for i, w in enumerate(ws):
        start = pen(" ".join(ws[:i]) + " ", font, size_px) if i else 0.0
        ob = mk_text(w, w, font, size_px, MAT[gold_mat if w in gold else mat], extrude=extrude)
        ob.location = base + Vector((start, 0, 0))
        objs.append(ob)
    return objs


def chars(st, xpx, ypx, text, font, size_px, mat="goldsolid", spacing=1.3, align="LEFT", y=0.0):
    full = measure(text, font, size_px, spacing)
    base = W(st, xpx, ypx, y)
    if align == "CENTER":
        base.x -= full / 2
    elif align == "RIGHT":
        base.x -= full
    objs = []
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        start = pen(text[:i], font, size_px, spacing) if i else 0.0
        ob = mk_text(ch, ch, font, size_px, MAT[mat], spacing, extrude=0.015)
        ob.location = base + Vector((start, 0, 0))
        objs.append(ob)
    return objs


def big(st, xpx, ypx, body, size_px, mat="gold", extrude=0.14):
    """Single big glyph run with its pivot moved to the visual center, for flips and pops."""
    ob = mk_text(body, body, "o900", size_px, MAT[mat], extrude=extrude)
    w, cap = measure(body, "o900", size_px), 0.7 * size_px * PX
    ob.data.offset_x = -w / 2
    ob.data.offset_y = -cap / 2
    ob.location = W(st, xpx, ypx) + Vector((w / 2, 0, cap / 2))
    return ob


# animation presets -------------------------------------------------
def rise(objs, t, stagger=3, dur=16, dz=0.35, tilt=-0.9):
    for i, ob in enumerate(objs):
        t0 = t + i * stagger
        z = ob.location.z
        key(ob, "location", [(t0, z - dz, "EXPO", "EASE_OUT"), (t0 + dur, z)], 2)
        key(ob, "rotation_euler", [(t0, pi / 2 + tilt, "EXPO", "EASE_OUT"), (t0 + dur, pi / 2)], 0)
        key(ob, "color", [(t0, 0.0, "SINE", "EASE_OUT"), (t0 + dur * 0.55, 1.0)], 3)


def leave(objs, t, stagger=1, dur=10, dz=0.3):
    for i, ob in enumerate(objs):
        t0 = t + i * stagger
        z = ob.location.z
        key(ob, "location", [(t0, z, "QUAD", "EASE_IN"), (t0 + dur, z + dz)], 2)
        key(ob, "color", [(t0, 1.0, "SINE", "EASE_IN"), (t0 + dur, 0.0)], 3)


def flicker_on(objs, t, gap=1.2):
    for i, ob in enumerate(objs):
        t0 = round(t + i * gap)
        key(ob, "color", [(t0, 0.0, "CONSTANT"), (t0 + 1, 1.0, "CONSTANT"), (t0 + 2, 0.3, "CONSTANT"), (t0 + 3, 1.0, "CONSTANT")], 3)


def flicker_off(objs, t, gap=0.6):
    for i, ob in enumerate(reversed(objs)):
        t0 = round(t + i * gap)
        key(ob, "color", [(t0, 1.0, "CONSTANT"), (t0 + 1, 0.3, "CONSTANT"), (t0 + 2, 1.0, "CONSTANT"), (t0 + 3, 0.0, "CONSTANT")], 3)


def tumble_off(objs, t):
    for ob in objs:
        t0 = t + random.randint(0, 9)
        z = ob.location.z
        key(ob, "location", [(t0, z, "QUAD", "EASE_IN"), (t0 + 16, z - 1.6)], 2)
        key(ob, "rotation_euler", [(t0, 0.0, "QUAD", "EASE_IN"), (t0 + 16, random.uniform(-1.2, 1.2))], 1)
        key(ob, "color", [(t0 + 4, 1.0, "SINE", "EASE_IN"), (t0 + 16, 0.0)], 3)


def fade(ob, frames):
    key(ob, "color", frames, 3)


def glow_plane(name, loc, sx, sz, mat="halo"):
    ob = mesh_obj(name, plane_xz(), MAT[mat], loc)
    ob.scale = (sx, 1, sz)
    ob.color = (1, 1, 1, 0)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    return ob


def light(name, kind, loc, target=None, energy=1000, color="#FFFFFF", size=2.0, spot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = lin(color)[:3]
    if kind == "AREA":
        ld.size = size
    elif kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    if spot:
        ld.spot_size = math.radians(spot)
        ld.spot_blend = 0.6
    ob = bpy.data.objects.new(name, ld)
    COL.objects.link(ob)
    ob.location = loc
    if target:
        aim(ob, target)
    return ob


A, B, C, G, H, D, E = St(0, 0), St(16, 0), St(32, 0), St(48, 0), St(64, 0), St(80, 0), St(80, 6.0)
P = St(D.x - 100 * PX, D.z + 14 * PX)  # protect: the tax account sits right of center, then the camera settles on it

# ================================================================== WORLD
world = bpy.data.worlds.new("world")
S.world = world
try:
    world.use_nodes = True
except Exception:
    pass
wN, wL = world.node_tree.nodes, world.node_tree.links.new
wN.clear()
wout = wN.new("ShaderNodeOutputWorld")
env = wN.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", "studio.exr"))
bg_env = wN.new("ShaderNodeBackground")
bg_env.inputs["Strength"].default_value = 0.6
wL(env.outputs["Color"], bg_env.inputs["Color"])
bg_dark = wN.new("ShaderNodeBackground")
bg_dark.inputs["Color"].default_value = lin(NAVY_MID)
bg_dark.inputs["Strength"].default_value = 0.6
lp = wN.new("ShaderNodeLightPath")
wmix = wN.new("ShaderNodeMixShader")
wL(lp.outputs["Is Glossy Ray"], wmix.inputs[0])
wL(bg_dark.outputs[0], wmix.inputs[1])
wL(bg_env.outputs[0], wmix.inputs[2])
wL(wmix.outputs[0], wout.inputs["Surface"])

# Backdrop: one long dot-grid wall behind every station
bd = bmesh.new()
_vs = [bd.verts.new((x, 0, z)) for x, z in ((-22, -18), (104, -18), (104, 26), (-22, 26))]
bd.faces.new(_vs)
backdrop = mesh_obj("backdrop", bd, MAT["backdrop"], (0, 10, 0))
backdrop.visible_shadow = False
backdrop.visible_diffuse = False

# Floating motes between camera and scene: out-of-focus gold bokeh
mote_bm = bmesh.new()
bmesh.ops.create_icosphere(mote_bm, subdivisions=2, radius=1.0)
mote_me = bpy.data.meshes.new("mote")
mote_bm.to_mesh(mote_me)
mote_bm.free()
mote_me.materials.append(MAT["mote"])
for i in range(400):
    p = Vector((random.uniform(-7, 87), random.uniform(-16.0, -9.0), random.uniform(-7.5, 13.5)))
    mo = share(f"mote{i}", mote_me, p)
    mo.scale = v3(random.uniform(0.018, 0.05))
    mo.color = (random.uniform(0.35, 1.3), 1, 1, 1)
    mo.visible_shadow = mo.visible_diffuse = mo.visible_glossy = False
    key(mo, "location", [(0, p.z, "LINEAR"), (F_END, p.z + random.uniform(0.6, 1.4))], 2)
    key(mo, "location", [(0, p.x, "LINEAR"), (F_END, p.x + random.uniform(-0.5, 0.5))], 0)

# ================================================================== CAMERA RIG
rig = bpy.data.objects.new("rig", None)
COL.objects.link(rig)
cam_d = bpy.data.cameras.new("cam")
cam_d.sensor_fit = "VERTICAL"
cam_d.sensor_height = 24
cam_d.lens = 38.4
cam_d.clip_start = 0.5
cam_d.clip_end = 200
cam_d.dof.use_dof = True
cam_d.dof.focus_object = rig
cam_d.dof.aperture_fstop = 0.16
cam_d.dof.aperture_blades = 7
cam = bpy.data.objects.new("cam", cam_d)
COL.objects.link(cam)
cam.parent = rig
cam.rotation_euler = (pi / 2, 0, 0)
S.camera = cam


def stv(st):
    return Vector((st.x, 0, st.z))


T_MOVE_2 = T_LEGACY + 92  # camera D -> E (the end card) starts
MOVES = [(T_MOVE_1, A, B), (T_MOVE_2A, B, C), (T_MOVE_3, C, G), (T_MOVE_4, G, H), (T_MOVE_5, H, P)]
rig_keys = [(0, stv(A), "LINEAR")]
for t, s0, s1 in MOVES:
    rig_keys += [(t, stv(s0), "CUBIC", "EASE_IN_OUT"), (t + 30, stv(s1), "LINEAR")]
rig_keys += [(T_MOVE_6, stv(P), "CUBIC", "EASE_IN_OUT"), (T_MOVE_6 + 28, stv(D), "LINEAR"),
             (T_MOVE_2, stv(D), "CUBIC", "EASE_IN_OUT"), (T_MOVE_2 + 34, stv(E), "LINEAR"), (F_END, stv(E))]
key(rig, "location", rig_keys)
# slow drift keeps every hold alive: (frame, tilt deg, yaw deg) and (frame, camera distance)
for f, tilt, yaw in [(0, -3, 8), (T_MOVE_1, 0, 2), (T_MOVE_1 + 30, -2, -4), (T_MOVE_2A, -1, 3),
                     (T_MOVE_2A + 30, -5, 6), (T_MOVE_3, -4, 1), (T_MOVE_3 + 30, -3, -5), (T_MOVE_4, -2, 2),
                     (T_MOVE_4 + 30, -2, 5), (T_MOVE_5, -1, -2), (T_MOVE_5 + 30, -7, 5), (T_MOVE_6, -7, 3),
                     (T_MOVE_6 + 28, -7, 4), (T_LEGACY + 60, -6, 1),
                     (T_MOVE_2, -3, -3), (T_MOVE_2 + 34, 0, 0), (F_END, 0, 0)]:
    key(rig, "rotation_euler", [(f, (math.radians(tilt), 0, math.radians(yaw)))])
_dist = [(0, 23.5), (T_HOOK_OUT - 12, 21.0)]
for t, _, _ in MOVES:
    _dist += [(t, 19.8), (t + 15, 23.0), (t + 30, 20.8)]
_dist[2] = (T_MOVE_1, 20.0)
_dist += [(T_MOVE_6, 20.2), (T_MOVE_6 + 28, 21.0),
          (T_LEGACY + 60, 19.8), (T_MOVE_2, 20.5), (T_MOVE_2 + 17, 22.5), (T_MOVE_2 + 34, 20.6), (F_END, 19.7)]
for f, dist in _dist:
    key(cam, "location", [(f, -dist)], 1)


def shake(t, amp):
    """Small camera shake on an impact at frame t (amp ~0.03-0.08)."""
    seq = [(0, 0), (2, 1), (4, -0.8), (6, 0.5), (8, -0.25), (11, 0)]
    key(cam, "location", [(t + dt, amp * s, "SINE", "EASE_IN_OUT") for dt, s in seq], 0)
    key(cam, "location", [(t + dt, -amp * s * 0.7, "SINE", "EASE_IN_OUT") for dt, s in seq], 2)


# ================================================================== SCENE HELPERS
def parent_to(ob, root):
    """Parent keeping the world position (root has identity rotation and scale when this runs)."""
    wl = ob.location.copy()
    ob.parent = root
    ob.location = wl - root.location
    return ob


def empty(name, loc):
    e = bpy.data.objects.new(name, None)
    COL.objects.link(e)
    e.location = loc
    return e


def lit(ob, a=1.0, r=1.0):
    ob.color = (r, 1, 1, a)
    return ob


def label(st, xpx, ypx, body, font, size_px, mat, spacing=1.0, align="LEFT", y=0.0, extrude=0.008):
    ob = mk_text(body, body, font, size_px, MAT[mat], spacing, extrude, align)
    ob.location = W(st, xpx, ypx, y)
    return ob


def flat(st, xpx, ypx, wpx, hpx, mat, y=0.0, a=1.0, depth=0.01):
    """A thin box centred on storyboard (x, y): rules, placeholder lines, light lines."""
    ob = mesh_obj("flat", box(wpx * PX, hpx * PX, depth), MAT[mat], W(st, xpx, ypx, y))
    ob.color = (1, 1, 1, a)
    ob.visible_shadow = False
    return ob


def pill(st, cx, cy, body, wpx, y=-0.3):
    """Gold-tinted rounded chip with a Doto label; returns its root (animate the root's scale)."""
    root = empty("pill_" + body, W(st, cx, cy, y))
    hw, hh = wpx / 2 * PX, 36 * PX
    fill = mesh_obj("pill_fill", prism(rounded_rect(hw, hh, hh * 0.999, 12), 0.02), MAT["goldsolid"], (0, 0.01, 0), root)
    lit(fill, 0.07)
    fill.visible_shadow = False
    rim = mesh_obj("pill_rim", ring_strip(rounded_rect(hw, hh, hh * 0.999, 12), rounded_rect(hw - 2 * PX, hh - 2 * PX, hh - 2 * PX, 12)), MAT["goldsolid"], (0, -0.005, 0), root)
    lit(rim, 0.6)
    rim.visible_shadow = False
    t = mk_text("pill_t", body, "doto", 30, MAT["champ"], 1.3, 0.008, "CENTER")
    t.parent = root
    t.location = (0, -0.02, -11 * PX)
    lit(t)
    root.scale = v3(0.0)
    return root


def top_round_rect(hw, hh, rad, seg=8):
    """Rectangle with rounded top corners only (a tile's header band)."""
    pts = []
    for cx, cz, a0 in ((hw - rad, hh - rad, 0), (-hw + rad, hh - rad, 90)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + rad * math.cos(a), cz + rad * math.sin(a)))
    return pts + [(-hw, -hh), (hw, -hh)]


def pop(root, t, dur=12, s=1.0):
    key(root, "scale", [(t - 1, v3(0.0), "CONSTANT"), (t, v3(0.0), "BACK", "EASE_OUT"), (t + dur, v3(s))])


coin_me = bpy.data.meshes.new("coin")
_b = cylinder(42 * PX, 0.09, 48, "Y")
_b.to_mesh(coin_me)
_b.free()
for _p in coin_me.polygons:
    _p.use_smooth = abs(_p.normal.y) < 0.5  # smooth rim, flat faces (reads as a coin, not a ball)
coin_me.materials.append(MAT["metal_coin"])
coin_ring_me = bpy.data.meshes.new("coin_ring")
_b = torus(42 * PX * 0.78, 0.012, 48, 6, "Y")
_b.to_mesh(coin_ring_me)
_b.free()
coin_ring_me.materials.append(MAT["metal_dark"])
ghost_me = bpy.data.meshes.new("ghost")
_b = torus(42 * PX, 0.008, 48, 6, "Y")
_b.to_mesh(ghost_me)
_b.free()
ghost_me.materials.append(MAT["goldsolid"])

# ================================================================== STATION A: 01 the hook
light("A_key", "AREA", (-2, -11, 8), (0, 0, -2), 900, "#FFF3DD", 9)
light("A_rim", "AREA", (5, 4, -2), (0, 0, -4), 500, "#FFD58A", 4)

coins = []
for i in range(40):
    row, col = divmod(i, 8)
    pos = W(A, 540 + (col - 3.5) * 108, 760 + row * 108)
    if i == 32:
        coins.append(None)
        continue
    cn = share(f"hcoin{i}", coin_me, pos)
    bevel(cn, 0.012, 2)
    rg = share(f"hcoin_ring{i}", coin_ring_me, (0, -0.045, 0))
    rg.parent = cn
    d = math.hypot(row - 2, col - 3.5)
    t0 = round(4 + d * 2.4)
    key(cn, "scale", [(t0, v3(0.0), "BACK", "EASE_OUT"), (t0 + 14, v3(1.0))])
    key(cn, "rotation_euler", [(t0, pi / 2, "EXPO", "EASE_OUT"), (t0 + 16, 0.0)], 2)
    coins.append(cn)
coin_halo = glow_plane("coin_halo", W(A, 540, 980, 1.2), 5.2, 3.2)
fade(coin_halo, [(10, 0.0), (40, 0.35), (T_MOVE_1 + 20, 0.35)])

# Seven coins drop out of frame, last one first
for k, i in enumerate(range(39, 32, -1)):
    cn = coins[i]
    t = T_DROP + k * 4
    p0 = cn.location.copy()
    key(cn, "location", [(t, p0, "QUAD", "EASE_IN"), (t + 22, p0 + Vector((random.uniform(-0.5, 0.5), -0.6, -9.5)))])
    key(cn, "rotation_euler", [(t, (0, 0, 0), "QUAD", "EASE_IN"), (t + 22, (random.uniform(-2.5, 2.5), random.uniform(-1.5, 1.5), 0))])
    gh = share(f"ghost{i}", ghost_me, p0)
    gh.color = (1, 1, 1, 0)
    gh.visible_shadow = False
    fade(gh, [(t + 4, 0.0), (t + 12, 0.28)])

# The 8th coin cracks: 57% stays, 43% falls (7,427 is 7.43 coins)
c8 = W(A, 540 - 3.5 * 108, 760 + 4 * 108)
R8 = 42 * PX


def wedge(a0, a1, n=28):
    return [(0.0, 0.0)] + [(R8 * math.cos(math.radians(a0 + (a1 - a0) * j / n)), R8 * math.sin(math.radians(a0 + (a1 - a0) * j / n))) for j in range(n + 1)]


KEEP_A0, CUT_A = -115.0, 90.0          # clockwise from 12 o'clock: 205 deg (57%) kept
keep = mesh_obj("c8_keep", prism(wedge(KEEP_A0, CUT_A), 0.09), MAT["metal_coin"], c8)
lost = mesh_obj("c8_lost", prism(wedge(CUT_A, 360 + KEEP_A0), 0.09), MAT["metal_coin"], c8)
for pc in (keep, lost):
    bevel(pc, 0.012, 2)
    key(pc, "scale", [(14, v3(0.0), "BACK", "EASE_OUT"), (28, v3(1.0))])
    key(pc, "rotation_euler", [(14, pi / 2, "EXPO", "EASE_OUT"), (30, 0.0)], 2)
gh8 = share("ghost32", ghost_me, c8)
gh8.color = (1, 1, 1, 0)
gh8.visible_shadow = False
fade(gh8, [(T_CRACK + 10, 0.0), (T_CRACK + 18, 0.28)])
for k, a in enumerate((CUT_A, KEEP_A0)):
    cr = mesh_obj("crack", box(R8 * 0.98, 0.02, 0.01, "left"), MAT["flashline"], c8 + Vector((0, -0.06, 0)))
    cr.rotation_euler = (0, -math.radians(a), 0)
    cr.color = (1, 1, 1, 0)
    key(cr, "scale", [(T_CRACK + k, (0.0, 1, 1), "EXPO", "EASE_OUT"), (T_CRACK + k + 5, (1.0, 1, 1))])
    fade(cr, [(T_CRACK + k, 0.0, "CONSTANT"), (T_CRACK + k + 1, 1.0, "SINE", "EASE_IN"), (T_CRACK + 14, 0.0)])
mid = math.radians((CUT_A + 360 + KEEP_A0) / 2)
u = Vector((math.cos(mid), 0, math.sin(mid)))
key(lost, "location", [(T_CRACK + 5, c8, "EXPO", "EASE_OUT"), (T_CRACK + 11, c8 + u * 0.12 + Vector((0, -0.1, 0.05)), "QUAD", "EASE_IN"),
                       (T_CRACK + 33, c8 + u * 0.4 + Vector((0, -0.8, -8.0)))])
key(lost, "rotation_euler", [(T_CRACK + 5, (0, 0, 0), "QUAD", "EASE_IN"), (T_CRACK + 33, (1.8, -2.2, 0.3))])

s1_eb = chars(A, 80, 170, "2026 FEDERAL EXAMPLE", "doto", 34)
flicker_on(s1_eb, 0, 0.8)
s1_l1 = words(A, 80, 290, "$40K NIL deal.", "o900", 104)
rise(s1_l1, 2, 4)
stat = big(A, 68, 500, "$7,400", 230)
key(stat, "scale", [(T_STAT, v3(1.7), "EXPO", "EASE_OUT"), (T_STAT + 12, v3(1.0))])
key(stat, "rotation_euler", [(T_STAT, -0.3, "EXPO", "EASE_OUT"), (T_STAT + 14, 0.0)], 1)
fade(stat, [(T_STAT, 0.0), (T_STAT + 4, 1.0)])
key(stat, "color", [(T_STAT + 6, 1.0), (T_STAT + 12, 1.8), (T_STAT + 34, 1.0)], 0)
shake(T_STAT + 2, 0.04)
s1_l3 = words(A, 80, 590, "tax bill.", "o800", 72)
rise(s1_l3, T_STAT + 8, 4)
src = mk_text("source", "Single filer, no other income. State tax not shown.", "mono", 24, MAT["muted"], extrude=0.005)
src.location = W(A, 80, 1312)
fade(src, [(28, 0.0), (40, 1.0), (T_MOVE_1, 1.0), (T_MOVE_1 + 8, 0.0)])

flicker_off(s1_eb, T_HOOK_OUT)
leave(s1_l1, T_HOOK_OUT + 2)
leave(s1_l3, T_HOOK_OUT + 5)
key(stat, "rotation_euler", [(T_HOOK_OUT + 4, pi / 2, "CUBIC", "EASE_IN"), (T_HOOK_OUT + 15, pi / 2 + 1.5)], 0)
fade(stat, [(T_HOOK_OUT + 8, 1.0), (T_HOOK_OUT + 15, 0.0)])

# ================================================================== STATION B: 02 the 1099
light("B_key", "AREA", (B.x - 4, -10, 6), (B.x, 0, -2), 800, "#FFF1DA", 8)
light("B_rim", "AREA", (B.x + 6, 4, 3), (B.x, 0, -2), 900, "#FFD58A", 3)
FD = 0.3
form = mesh_obj("form", prism(rounded_rect(390 * PX, 235 * PX, 18 * PX), FD), MAT["navy"], W(B, 540, 935))
bevel(form, 0.02, 2)
fz = form.location.z
key(form, "location", [(140, fz - 7.0, "EXPO", "EASE_OUT"), (164, fz)], 2)
key(form, "rotation_euler", [(140, 0.5, "EXPO", "EASE_OUT"), (166, 0.0)], 0)
form_halo = glow_plane("form_halo", W(B, 700, 1050, 1.0), 3.6, 3.0)
fade(form_halo, [(150, 0.0), (176, 0.45)])
FY = -FD / 2 - 0.02
f_head = chars(B, 200, 775, "FORM 1099", "doto", 40, "goldsolid", 1.3, y=FY)
flicker_on(f_head, 164, 0.9)
f_lines = [flat(B, 200 + 260, 815, 520, 10, "muted", FY, 0.0), flat(B, 200 + 182, 849, 364, 10, "muted", FY, 0.0),
           flat(B, 540, 900, 680, 2, "muted", FY, 0.0)]
for k, ln in enumerate(f_lines):
    fade(ln, [(168 + k * 2, 0.0), (178 + k * 2, 0.35 if k < 2 else 0.25)])
f_paid = chars(B, 200, 965, "PAID TO YOU", "doto", 30, "muted", 1.3, y=FY)
flicker_on(f_paid, 172, 0.7)
f_amt = words(B, 880, 968, "$40,000", "o800", 52, align="RIGHT", y=FY, extrude=0.01)
rise(f_amt, 176, 2, dz=0.15, tilt=-0.5)
row_fill = mesh_obj("row_fill", prism(rounded_rect(360 * PX, 55 * PX, 14 * PX), 0.01), MAT["goldsolid"], W(B, 540, 1065, FY))
row_rim = mesh_obj("row_rim", ring_strip(rounded_rect(360 * PX, 55 * PX, 14 * PX), rounded_rect(358 * PX, 53 * PX, 12 * PX)), MAT["goldsolid"], W(B, 540, 1065, FY - 0.006))
for ob, a in ((row_fill, 0.12), (row_rim, 0.6)):
    ob.color = (1, 1, 1, 0)
    ob.visible_shadow = False
    fade(ob, [(180, 0.0), (190, a)])
key(row_fill, "color", [(T_ZERO, 1.0), (T_ZERO + 5, 2.4), (T_ZERO + 24, 1.0)], 0)
f_tax = chars(B, 210, 1078, "TAX TAKEN OUT", "doto", 30, "champ", 1.3, y=FY - 0.01)
flicker_on(f_tax, 184, 0.7)
zero = big(B, 870 - measure("$0", "o900", 76) / PX, 1088, "$0", 76, extrude=0.05)
zero.location.y = FY - 0.03
key(zero, "scale", [(190, v3(0.0), "BACK", "EASE_OUT"), (202, v3(1.0)), (T_ZERO, v3(1.0), "SINE", "EASE_OUT"),
                    (T_ZERO + 5, v3(1.28), "SINE", "EASE_IN_OUT"), (T_ZERO + 16, v3(1.0))])
fade(zero, [(190, 0.0), (194, 1.0)])
key(zero, "color", [(T_ZERO, 1.0), (T_ZERO + 5, 2.2), (T_ZERO + 26, 1.1)], 0)
zero_halo = glow_plane("zero_halo", W(B, 838, 1062, FY + 0.3), 1.0, 0.7, "halo_champ")
fade(zero_halo, [(T_ZERO, 0.0), (T_ZERO + 5, 0.9), (T_ZERO + 30, 0.25)])
edge = glow_plane("edge_sweep", W(B, 180, 1065, FY - 0.05), 0.22, 0.62, "halo_champ")
key(edge, "location", [(T_ZERO - 4, W(B, 190, 1065).x, "SINE", "EASE_IN_OUT"), (T_ZERO + 22, W(B, 890, 1065).x)], 0)
fade(edge, [(T_ZERO - 4, 0.0), (T_ZERO + 2, 0.9), (T_ZERO + 16, 0.9), (T_ZERO + 24, 0.0)])

s2_eb = chars(B, 80, 170, "THE 1099", "doto", 34)
flicker_on(s2_eb, 142, 1.0)
s2_l1 = words(B, 80, 290, "Nobody takes it out.", "o900", 92)
rise(s2_l1, 144, 3)
s2_l2 = words(B, 80, 410, "To the IRS, you're", "o700", 72, mat="soft")
rise(s2_l2, 176, 3)
s2_l3 = words(B, 80, 530, "a business.", "o900", 112, gold=("business.",))
rise(s2_l3, T_ZERO - 12, 4)
key(s2_l3[-1], "color", [(T_ZERO, 1.0), (T_ZERO + 6, 2.0), (T_ZERO + 24, 1.0)], 0)
flicker_off(s2_eb, T_MOVE_2A - 6)
leave(s2_l1 + s2_l2 + s2_l3, T_MOVE_2A - 4, 1)

# ================================================================== STATION C: 03 it stacks
light("C_key", "AREA", (C.x - 5, -10, 7), (C.x, 0, -2.5), 1500, "#FFEBCB", 8)
light("C_rim", "AREA", (C.x + 6, 5, 4), (C.x, 0, -1), 1500, "#FFD58A", 4)
C_flash = light("C_flash", "POINT", W(C, 540, 1150, -1.6), None, 0, "#FFE2A0", 0.4)
SW, SD = 780 * PX, 2.2
SLABS = (("INCOME TAX", "$1,775", 80, T_SLAB_1), ("SELF-EMPLOYMENT", "$5,652", 232, T_SLAB_2))
z_floor = (675 - 1190) * PX
zb = z_floor
slab_obs = []
for k, (nm, amt, hpx, t_land) in enumerate(SLABS):
    sl = mesh_obj(nm.lower(), box(SW, hpx * PX, SD, "bottom"), MAT["navy"], (C.x, 0, zb))
    bevel(sl, 0.04, 3)
    drop = 3.0 if k == 0 else 16.0
    key(sl, "location", [(t_land - (12 if k == 0 else 18), zb + drop, "QUAD", "EASE_IN"), (t_land, zb, "QUAD", "EASE_OUT"),
                         (t_land + 3, zb + (0.05 if k == 0 else 0.14), "QUAD", "EASE_IN"), (t_land + 6, zb)], 2)
    t_fall = t_land - (12 if k == 0 else 18)
    key(sl, "scale", [(t_fall - 1, v3(0.0), "CONSTANT"), (t_fall, v3(1.0), "CONSTANT")])
    seam = mesh_obj("seam", box(SW + 0.04, 0.035, SD + 0.04), MAT["goldemit"], (C.x, 0, zb + 0.01))
    seam.color = (1.6, 1, 1, 0)
    seam.visible_shadow = False
    fade(seam, [(t_land - 1, 0.0, "CONSTANT"), (t_land, 1.0, "EXPO", "EASE_OUT"), (t_land + 18, 0.0)])
    cz_px = 675 - (zb + hpx * PX / 2) * 108
    fy = -SD / 2 - 0.035
    lab = chars(C, 190, cz_px + 13, nm, "doto", 36, "goldsolid", 1.28, y=fy)
    flicker_on(lab, t_land + 4, 0.8)
    val = words(C, 894, cz_px + 16, amt, "o800", 46, align="RIGHT", y=fy, extrude=0.01)
    rise(val, t_land + 10, 2, dz=0.15, tilt=-0.5)
    slab_obs.append(sl)
    zb += hpx * PX
shake(T_SLAB_1, 0.025)
shake(T_SLAB_2, 0.085)
key(C_flash.data, "energy", [(T_SLAB_2 - 2, 0.0, "EXPO", "EASE_OUT"), (T_SLAB_2 + 1, 1800.0, "EXPO", "EASE_OUT"), (T_SLAB_2 + 16, 0.0)])
stack_halo = glow_plane("stack_halo", W(C, 540, 1040, 1.6), 5.0, 3.0)
fade(stack_halo, [(T_SLAB_1, 0.0), (T_SLAB_2, 0.3), (T_SLAB_2 + 4, 0.7), (T_SLAB_2 + 30, 0.4)])

s3_eb = chars(C, 80, 170, "WHERE THE $7,400 GOES", "doto", 34)
flicker_on(s3_eb, 262, 0.7)
s3_l1 = words(C, 80, 290, "15.3% stacks", "o900", 104)
rise(s3_l1, 264, 4)
s3_l2 = words(C, 80, 400, "on top.", "o900", 104, gold=("on", "top."))
rise(s3_l2, 272, 4)
s3_l3 = words(C, 80, 500, "Both halves of Social Security", "o400", 46, mat="soft") + words(C, 80, 558, "and Medicare.", "o400", 46, mat="soft")
rise(s3_l3, 284, 2)
key(s3_l2[-1], "color", [(T_SLAB_2, 1.0), (T_SLAB_2 + 6, 1.9), (T_SLAB_2 + 26, 1.0)], 0)
total = mk_text("total", "Total $7,427.", "mono", 24, MAT["muted"], extrude=0.005)
total.location = W(C, 80, 1312)
fade(total, [(T_SLAB_2 + 16, 0.0), (T_SLAB_2 + 28, 1.0), (T_MOVE_3, 1.0), (T_MOVE_3 + 8, 0.0)])
flicker_off(s3_eb, T_MOVE_3 - 8)
leave(s3_l1 + s3_l2 + s3_l3, T_MOVE_3 - 6, 1)

# ================================================================== STATION G: 04 four deadlines
light("G_key", "AREA", (G.x - 4, -10, 6), (G.x, 0, -2), 900, "#FFF1DA", 8)
light("G_rim", "AREA", (G.x + 6, 4, 3), (G.x, 0, -2), 800, "#FFD58A", 3)
MAT["navy_surf"] = mat_navy("navy_surf", NAVY_SURF, edge=0.8, rough=0.35)
MAT["ink"] = mat_text("t_ink", NAVY_MID, NAVY_DEEP)
TD = 0.3
for k, mon in enumerate(("APR", "JUN", "SEP", "JAN")):
    x = 80 + k * 236
    t = T_TILE + k * 12
    piv = empty(f"tile_{mon}", W(G, x + 106, 1050))
    body = parent_to(mesh_obj("tbody", prism(rounded_rect(106 * PX, 145 * PX, 18 * PX), TD), MAT["navy"], W(G, x + 106, 905)), piv)
    bevel(body, 0.015, 2)
    head = parent_to(mesh_obj("thead", prism(top_round_rect(105 * PX, 38 * PX, 17 * PX), TD + 0.02), MAT["navy_surf"], W(G, x + 106, 798)), piv)
    mt = parent_to(label(G, x + 106, 812, mon, "doto", 36, "champ", 1.3, "CENTER", y=-TD / 2 - 0.03), piv)
    lit(mt)
    dd = parent_to(label(G, x + 106, 990, "15", "o900", 130, "white", 1.0, "CENTER", y=-TD / 2 - 0.02, extrude=0.03), piv)
    lit(dd)
    key(piv, "scale", [(t - 1, v3(0.0), "CONSTANT"), (t, v3(1.0))])
    key(piv, "rotation_euler", [(t, -pi / 2, "BACK", "EASE_OUT"), (t + 14, 0.0)], 0)
    if mon == "JAN":
        gold_head = parent_to(mesh_obj("thead_gold", prism(top_round_rect(106 * PX, 39 * PX, 18 * PX), TD + 0.03), MAT["goldsolid"], W(G, x + 106, 798)), piv)
        gold_head.color = (1.15, 1, 1, 0)
        gold_head.visible_shadow = False
        fade(gold_head, [(T_JAN, 0.0), (T_JAN + 6, 1.0)])
        ink = parent_to(label(G, x + 106, 812, mon, "doto", 36, "ink", 1.3, "CENTER", y=-TD / 2 - 0.045), piv)
        fade(ink, [(T_JAN, 0.0), (T_JAN + 6, 1.0)])
        fade(mt, [(T_JAN, 1.0), (T_JAN + 6, 0.0)])
        rim_j = parent_to(mesh_obj("jan_rim", ring_strip(rounded_rect(108 * PX, 147 * PX, 19 * PX), rounded_rect(105 * PX, 144 * PX, 17 * PX)), MAT["goldsolid"], W(G, x + 106, 905, -TD / 2 - 0.01)), piv)
        rim_j.color = (1.2, 1, 1, 0)
        rim_j.visible_shadow = False
        fade(rim_j, [(T_JAN, 0.0), (T_JAN + 6, 0.9)])
        key(dd, "color", [(T_JAN, 1.0), (T_JAN + 6, 1.6), (T_JAN + 24, 1.0)], 0)
        jan_halo = glow_plane("jan_halo", W(G, x + 106, 915, 0.6), 2.4, 2.4)
        fade(jan_halo, [(T_JAN, 0.0), (T_JAN + 10, 0.8), (T_JAN + 40, 0.55)])
nxt = pill(G, 894, 686, "NEXT", 140, y=-0.3)
nz = nxt.location.z
key(nxt, "scale", [(T_NEXT - 13, v3(0.0), "CONSTANT"), (T_NEXT - 12, v3(1.0))])
key(nxt, "location", [(T_NEXT - 12, nz + 4.0, "QUAD", "EASE_IN"), (T_NEXT, nz, "QUAD", "EASE_OUT"), (T_NEXT + 3, nz + 0.08, "QUAD", "EASE_IN"), (T_NEXT + 6, nz)], 2)
stem = flat(G, 894, 741, 3, 38, "goldsolid", -0.3, 0.0)
fade(stem, [(T_NEXT + 2, 0.0), (T_NEXT + 8, 0.7)])

s4_eb = chars(G, 80, 170, "OWE $1,000 OR MORE?", "doto", 34)
flicker_on(s4_eb, 410, 0.7)
s4 = words(G, 80, 290, "Pay four times", "o900", 104) + words(G, 80, 400, "a year.", "o900", 104, gold=("year.",))
rise(s4, 414, 3)
key(s4[-1], "color", [(T_JAN, 1.0), (T_JAN + 6, 1.8), (T_JAN + 24, 1.0)], 0)
flicker_off(s4_eb, T_MOVE_4 - 8)
leave(s4, T_MOVE_4 - 6, 1)

# ================================================================== STATION H: 05 states count too
light("H_key", "AREA", (H.x - 4, -10, 6), (H.x, 0, -2), 900, "#FFF1DA", 8)
light("H_rim", "AREA", (H.x + 6, 4, 3), (H.x, 0, -2), 800, "#FFD58A", 3)
deck = W(H, 540, 1720, -1.2)
for k, lab in enumerate(("FEDERAL", "HOME STATE", "SCHOOL STATE", "WORK STATE")):
    x, y = 80 + (k % 2) * 470, 620 + (k // 2) * 330
    cx, cy = x + 225, y + 145
    root = empty("card_" + lab, W(H, cx, cy))
    cb = parent_to(mesh_obj("cbody", prism(rounded_rect(225 * PX, 145 * PX, 18 * PX), 0.2), MAT["navy"], W(H, cx, cy)), root)
    bevel(cb, 0.015, 2)
    fy = -0.12
    t1 = parent_to(label(H, x + 36, y + 74, lab, "doto", 36, "goldsolid", 1.28, y=fy), root)
    lit(t1)
    for j in range(3):
        wl = 340 - (j % 2) * 102
        ln = parent_to(flat(H, x + 36 + wl / 2, y + 125 + j * 40, wl, 10, "muted", fy, 0.35), root)
    rt = parent_to(label(H, x + 414, y + 262, "RETURN", "mono", 22, "muted", 1.0, "RIGHT", y=fy), root)
    lit(rt)
    t = T_CARD + k * 15
    tgt = root.location.copy()
    spin = (-1) ** k * 0.35
    key(root, "location", [(t - 1, deck, "CONSTANT"), (t, deck, "EXPO", "EASE_OUT"), (t + 15, tgt)])
    key(root, "rotation_euler", [(t, (0.5, spin, 0), "EXPO", "EASE_OUT"), (t + 16, (0, 0, 0))])
    key(root, "scale", [(t - 1, v3(0.0), "CONSTANT"), (t, v3(0.85), "EXPO", "EASE_OUT"), (t + 15, v3(1.0))])
cards_halo = glow_plane("cards_halo", W(H, 540, 935, 1.0), 5.0, 3.4)
fade(cards_halo, [(T_CARD, 0.0), (T_CARD + 60, 0.35)])

s5_eb = chars(H, 80, 170, "STATES COUNT TOO", "doto", 34)
flicker_on(s5_eb, 530, 0.8)
s5_l1 = words(H, 80, 290, "One deal.", "o900", 104)
rise(s5_l1, 534, 4)
s5_l2 = words(H, 80, 400, "Could be four returns.", "o900", 80, gold=("four", "returns."))
rise(s5_l2, 546, 3)
flicker_off(s5_eb, T_MOVE_5 - 8)
leave(s5_l1 + s5_l2, T_MOVE_5 - 6, 1)

# ================================================================== STATION P: 06 protect it
# The tax account is built on station D's centre line: P is D shifted so it sits right of centre,
# then the camera settles on it for the compass landing (its top face at y 866, where the 98's stack was).
light("P_rim", "AREA", (D.x + 5, 4, 3), (D.x, 0, -2.5), 1100, "#FFD58A", 3)
light("P_fill", "AREA", (D.x - 6, -9, 2), (D.x - 3, 0, -3), 500, "#FFF1DA", 6)
VW, VH, VD = 400 * PX, 250 * PX, 1.6
v_top = D.z + (675 - 866) * PX
vroot = empty("vault_root", (D.x, 0, v_top))
vault = parent_to(mesh_obj("vault", box(VW, VH, VD, "bottom"), MAT["navy"], (D.x, 0, v_top - VH)), vroot)
bevel(vault, 0.04, 3)
VY = -VD / 2 - 0.035
vt = parent_to(label(D, 540, 866 + 125 + 4, "TAX", "doto", 64, "goldsolid", 1.3, "CENTER", y=VY), vroot)
va = parent_to(label(D, 540, 866 + 125 + 58, "ACCOUNT", "doto", 32, "champ", 1.3, "CENTER", y=VY), vroot)
for ob in (vt, va):
    lit(ob)
slot = parent_to(mesh_obj("slot", box(160 * PX, 0.05, 0.5), MAT["goldemit"], (D.x, -0.1, v_top + 0.004)), vroot)
slot.color = (0.7, 1, 1, 0)
slot.visible_shadow = False
fade(slot, [(T_SCAN - 6, 0.0), (T_SCAN + 4, 1.0)])
vz = vroot.location.z
key(vroot, "location", [(650, vz - 8.0, "EXPO", "EASE_OUT"), (674, vz)], 2)
key(vroot, "location", [(T_LEGACY + 92, vz, "QUAD", "EASE_IN"), (T_LEGACY + 118, vz - 5.0)], 2)
vault_halo = glow_plane("vault_halo", (D.x, 1.2, v_top - 0.6), 3.2, 2.4)
fade(vault_halo, [(670, 0.0), (700, 0.4), (T_LEGACY + 92, 0.4), (T_LEGACY + 104, 0.0)])

# Coin stack on the left: ten coins, the top three (30%) go into the tax account
CR, CT, CG = 96 * PX, 0.2, 0.235
flat_coin_me = bpy.data.meshes.new("flat_coin")
_b = cylinder(CR, CT, 64)
_b.to_mesh(flat_coin_me)
_b.free()
for _p in flat_coin_me.polygons:
    _p.use_smooth = abs(_p.normal.z) < 0.5
flat_coin_me.materials.append(MAT["metal_coin"])
sroot = empty("stack_root", W(P, 190, 1150))
stack = []
for k in range(10):
    cn = share(f"scoin{k}", flat_coin_me, sroot.location + Vector((0, 0, k * CG + CT / 2)))
    if k < 7:
        parent_to(cn, sroot)  # the 70% that stays slides off with the stack
    t = 652 + k * 2
    z = cn.location.z
    key(cn, "location", [(t, z + 2.5, "QUAD", "EASE_IN"), (t + 8, z, "QUAD", "EASE_OUT"), (t + 10, z + 0.04, "QUAD", "EASE_IN"), (t + 12, z)], 2)
    key(cn, "scale", [(t - 1, v3(0.0), "CONSTANT"), (t, v3(1.0))])
    stack.append(cn)
key(sroot, "location", [(T_PROTECT_OUT + 1, sroot.location.x, "QUAD", "EASE_IN"), (T_PROTECT_OUT + 19, sroot.location.x - 7.0)], 0)
cut_z = sroot.location.z + 7 * CG - (CG - CT) / 2
scan = mesh_obj("scan", box(260 * PX, 3 * PX, 2.0), MAT["flashline"], (sroot.location.x, 0, cut_z))
scan.color = (1, 1, 1, 0)
scan.visible_shadow = False
key(scan, "scale", [(T_SCAN, (0.0, 1, 1), "EXPO", "EASE_OUT"), (T_SCAN + 10, (1.0, 1, 1))])
fade(scan, [(T_SCAN, 0.0, "CONSTANT"), (T_SCAN + 1, 1.0), (T_SCAN + 14, 1.0), (T_COIN + 20, 0.0)])
scan_glow = glow_plane("scan_glow", (sroot.location.x, -1.3, cut_z), 1.6, 0.25, "halo_champ")
key(scan_glow, "location", [(T_SCAN, sroot.location.x - 1.2, "SINE", "EASE_IN_OUT"), (T_SCAN + 14, sroot.location.x + 1.2)], 0)
fade(scan_glow, [(T_SCAN, 0.0), (T_SCAN + 4, 0.9), (T_SCAN + 12, 0.9), (T_SCAN + 18, 0.0)])
slot_w = Vector((D.x, -0.1, v_top))
for j, k in enumerate((9, 8, 7)):
    cn = stack[k]
    t = T_COIN + j * 12
    p0 = cn.location.copy()
    apex = Vector(((p0.x + slot_w.x) / 2 - 0.3, -0.4, max(p0.z, slot_w.z) + 2.2))
    above = slot_w + Vector((0, 0, 0.9))
    key(cn, "location", [(t, p0, "SINE", "EASE_OUT"), (t + 9, apex, "SINE", "EASE_IN"), (t + 18, above, "QUAD", "EASE_IN"), (t + 22, slot_w + Vector((0, 0, -0.35)))])
    key(cn, "rotation_euler", [(t, (0, 0, 0), "SINE", "EASE_IN_OUT"), (t + 18, (pi / 2, 0, 0.0))])
    key(cn, "scale", [(t - 1, v3(1.0), "CONSTANT"), (t + 21, v3(1.0), "QUAD", "EASE_IN"), (t + 23, v3(0.0))])
    key(slot, "color", [(t + 21, 0.7, "EXPO", "EASE_OUT"), (t + 24, 2.4), (t + 34, 0.8)], 0)

pills = [pill(P, 400, 1226, "KEEP RECEIPTS", 360), pill(P, 760, 1226, "HIRE A CPA", 300)]
for k, pl in enumerate(pills):
    key(pl, "scale", [(T_PILL + k * 18 - 1, v3(0.0), "CONSTANT"), (T_PILL + k * 18, v3(0.0), "BACK", "EASE_OUT"), (T_PILL + k * 18 + 12, v3(1.0)),
                      (T_PROTECT_OUT + 1 + k * 2, v3(1.0), "QUAD", "EASE_IN"), (T_PROTECT_OUT + 11 + k * 2, v3(0.0))])

s6_eb = chars(P, 80, 170, "PROTECT IT", "doto", 34)
flicker_on(s6_eb, 650, 1.0)
s6_l1 = words(P, 80, 290, "Save 25 to 30%", "o900", 104)
rise(s6_l1, 654, 3)
s6_l2 = words(P, 80, 395, "the day it lands.", "o900", 84, gold=("the", "day", "it", "lands."))
rise(s6_l2, 666, 3)
flicker_off(s6_eb, T_PROTECT_OUT + 1)
leave(s6_l1 + s6_l2, T_PROTECT_OUT, 1, dur=9)

# ================================================================== STATION D: legacy, the compass lands
# The PAC sign-off. 8-point compass rose: long cardinal star, short darker intercardinal star, ring.
T = T_LEGACY
COMP = 300 * PX
comp = bpy.data.objects.new("compass", None)
COL.objects.link(comp)
comp_z = (675 - 680) * PX
k_ = COMP / 100
outer = [(50, 8), (57, 43), (92, 50), (57, 57), (50, 92), (43, 57), (8, 50), (43, 43)]
inner = [(50, 24), (54, 46), (76, 50), (54, 54), (50, 76), (46, 54), (24, 50), (46, 46)]
o_star = mesh_obj("c_outer", prism([((x - 50) * k_, (50 - y) * k_) for x, y in outer], 0.16), MAT["metal"], (0, 0, 0), comp)
bevel(o_star, 0.02, 2)
i_star = mesh_obj("c_inner", prism([((x - 50) * k_, (50 - y) * k_) for x, y in inner], 0.24), MAT["inner"], (0, 0, 0), comp)
bevel(i_star, 0.012, 2)
i_star.color = (1, 1, 1, 1)


def rose_pts(tip, waist, start):
    """Four-point star in mark units (0-100, y down): tips every 90 degrees from start, waists between."""
    out = []
    for k in range(8):
        a = math.radians(start + k * 45)
        r = tip if k % 2 == 0 else waist
        out.append((50 + r * math.cos(a), 50 - r * math.sin(a)))
    return out


d_star = mesh_obj("c_diag", prism([((x - 50) * k_, (50 - y) * k_) for x, y in rose_pts(31, 7, 45)], 0.10), MAT["metal_dark"], (0, 0, 0), comp)
bevel(d_star, 0.015, 2)
di_star = mesh_obj("c_diag_inner", prism([((x - 50) * k_, (50 - y) * k_) for x, y in rose_pts(19.5, 4.4, 45)], 0.13), MAT["inner"], (0, 0, 0), comp)
bevel(di_star, 0.01, 2)
DIAG_GLOW = 0.7
di_star.color = (DIAG_GLOW, 1, 1, 1)
c_ring = mesh_obj("c_ring", torus(32 * k_, 3 * k_, 128, 16, "Y"), MAT["metal"], (0, 0, 0), comp, smooth=True)
comp.location = (D.x, 0, 8.0)
key(comp, "location", [(T, (D.x, 0, 8.0), "CUBIC", "EASE_OUT"), (T + 32, (D.x, 0, comp_z))])
key(comp, "rotation_euler", [(T, 3 * pi, "CUBIC", "EASE_OUT"), (T + 48, 0.0)], 2)
key(comp, "location", [(T + 48, comp_z, "SINE", "EASE_IN_OUT"), (T + 66, comp_z + 0.07, "SINE", "EASE_IN_OUT"), (T + 84, comp_z - 0.02)], 2)
key(i_star, "color", [(T + 30, 1.0, "EXPO", "EASE_OUT"), (T + 36, 2.6), (T + 66, 1.2)], 0)
key(di_star, "color", [(T + 30, DIAG_GLOW, "EXPO", "EASE_OUT"), (T + 38, 2.6 * DIAG_GLOW), (T + 68, 1.2 * DIAG_GLOW)], 0)
D_comp = light("D_comp", "POINT", (D.x - 1.5, -3.0, comp_z + 1.0), None, 0, "#FFE7B0", 0.8)
key(D_comp.data, "energy", [(T + 28, 0.0, "EXPO", "EASE_OUT"), (T + 36, 420.0), (T + 74, 120.0), (T + 94, 0.0)])
light("D_key", "AREA", (D.x - 3, -10, 6), (D.x, 0, 0), 700, "#FFF3DD", 8)

rays_bm = bmesh.new()
for a in range(0, 360, 20):
    a0, a1 = math.radians(a - 2.2), math.radians(a + 2.2)
    vs = [rays_bm.verts.new((0, 0, 0)), rays_bm.verts.new((math.cos(a0), 0, math.sin(a0))), rays_bm.verts.new((math.cos(a1), 0, math.sin(a1)))]
    rays_bm.faces.new(vs)
rays = mesh_obj("rays", rays_bm, MAT["halo_champ"], (D.x, 0.7, comp_z))
rays.scale = (3.4, 1, 3.4)
rays.color = (0.6, 1, 1, 0)
rays.visible_shadow = rays.visible_diffuse = rays.visible_glossy = False
fade(rays, [(T + 26, 0.0, "SINE", "EASE_OUT"), (T + 50, 0.8), (T + 90, 0.8), (T + 104, 0.0)])
key(rays, "rotation_euler", [(T + 26, 0.0, "LINEAR"), (T + 104, 0.45)], 1)
comp_halo = glow_plane("comp_halo", (D.x, 0.5, comp_z), 2.6, 2.6)
fade(comp_halo, [(T + 24, 0.0), (T + 44, 0.65), (T + 90, 0.65), (T + 104, 0.0)])

s8 = words(D, 80, 230, LEGACY_1, "o900", 96) + words(D, 80, 340, LEGACY_2, "o900", 96, gold=LEGACY_GOLD)
rise(s8, T - 4, 3)
leave(s8, T + 86, 1)

# ================================================================== STATION E: end card
END_Z = E.z + (675 - 560) * PX
key(comp, "location", [(T + 92, (D.x, 0, comp_z), "CUBIC", "EASE_IN_OUT"), (T + 124, (D.x, -0.14, END_Z))])
key(comp, "rotation_euler", [(T + 92, 0.0, "CUBIC", "EASE_IN_OUT"), (T + 128, -2 * pi)], 2)
key(comp, "scale", [(T + 92, v3(1.0), "CUBIC", "EASE_IN_OUT"), (T + 124, v3(220 / 300))])
key(i_star, "color", [(T + 114, 1.2, "SINE", "EASE_IN_OUT"), (T + 132, 1.9), (T + 154, 1.1)], 0)
key(di_star, "color", [(T + 114, 1.2 * DIAG_GLOW, "SINE", "EASE_IN_OUT"), (T + 134, 1.9 * DIAG_GLOW), (T + 156, 1.1 * DIAG_GLOW)], 0)

light("E_key", "AREA", (E.x - 7, -6, END_Z + 6), (E.x, 0, END_Z), 380, "#FFEBCB", 4)
light("E_rim", "AREA", (E.x + 5, 4, END_Z + 3), (E.x, 0, END_Z), 900, "#FFD58A", 3)
hw = 150 * PX
tile = mesh_obj("tile", prism(rounded_rect(hw, hw, 56 * PX), 0.25), MAT["navy_tile"], (E.x, 0.125, END_Z))
bevel(tile, 0.02, 2)
border = mesh_obj("tile_border", ring_strip(rounded_rect(hw, hw, 56 * PX), rounded_rect(hw - 3 * PX, hw - 3 * PX, 53 * PX)), MAT["goldsolid"], (0, -0.13, 0), tile)
border.color = (1, 1, 1, 0.45)
border.visible_shadow = False
key(tile, "scale", [(T + 108, v3(0.0), "BACK", "EASE_OUT"), (T + 126, v3(1.0))])
end_halo = glow_plane("end_halo", (E.x, 1.0, END_Z), 3.0, 3.0)
fade(end_halo, [(T + 112, 0.0), (T + 136, 0.45)])
rule = mesh_obj("rule", box(600 * PX, 2 * PX, 0.01), MAT["goldsolid"], W(E, 540, 800))
rule.color = (1, 1, 1, 0.3)
key(rule, "scale", [(T + 126, (0.0, 1, 1), "EXPO", "EASE_OUT"), (T + 146, (1, 1, 1))])
name = mk_text("pac_name", "PIVOT ATHLETIC CONSULTING", "o700", 42, MAT["white"], 1.28, 0.01, "CENTER")
name.location = W(E, 540, 880)
key(name.data, "space_character", [(T + 128, 1.9, "EXPO", "EASE_OUT"), (T + 160, 1.28)])
fade(name, [(T + 128, 0.0), (T + 140, 1.0)])
url = mk_text("pac_url", "pivotpac.com", "mono", 40, MAT["goldsolid"], 1.0, 0.01, "CENTER")
url.location = W(E, 540, 960)
key(url, "location", [(T + 138, url.location.z - 0.2, "EXPO", "EASE_OUT"), (T + 154, url.location.z)], 2)
fade(url, [(T + 138, 0.0), (T + 148, 1.0)])

# Call to action under the end card (addition to the 98 close): same rise as the url
cta = words(E, 540, 1110, "COMMENT TAX", "o900", 84, gold=("TAX",), align="CENTER", extrude=0.02)
for ob in cta:
    key(ob, "location", [(T_CTA, ob.location.z - 0.2, "EXPO", "EASE_OUT"), (T_CTA + 16, ob.location.z)], 2)
    fade(ob, [(T_CTA, 0.0), (T_CTA + 10, 1.0)])
key(cta[-1], "color", [(T_CTA + 8, 1.0), (T_CTA + 14, 1.7), (T_CTA + 34, 1.0)], 0)
checklist = mk_text("checklist", "Get the free NIL tax checklist.", "o400", 40, MAT["soft"], 1.0, 0.008, "CENTER")
checklist.location = W(E, 540, 1178)
fade(checklist, [(T_CTA + 8, 0.0, "SINE", "EASE_OUT"), (T_CTA + 22, 1.0)])

# ================================================================== MOTE CLEANUP
from bpy_extras.object_utils import world_to_camera_view
ZONES = [  # (frames, x0, x1, y0, y1) in output pixels, top-left origin
    (range(20, T_HOOK_OUT, 15), 30, 880, 110, 660),            # 01 hook text
    (range(160, T_MOVE_2A, 15), 30, 900, 110, 560),             # 02 the 1099
    (range(280, T_MOVE_3, 15), 30, 900, 110, 590),              # 03 the stack
    (range(430, T_MOVE_4, 15), 30, 760, 110, 420),              # 04 deadlines
    (range(550, T_MOVE_5, 15), 30, 1000, 110, 420),             # 05 states
    (range(670, T_PROTECT_OUT, 15), 30, 900, 110, 420),         # 06 protect
    (range(T_LEGACY + 20, T_LEGACY + 86, 15), 30, 900, 110, 360),  # 07 legacy line
    (range(T_LEGACY + 140, F_END + 1, 10), 150, 930, 380, 1220),  # end card, down through the call to action
]
doomed = set()
for frames, x0, x1, y0, y1 in ZONES:
    for f in frames:
        S.frame_set(f)
        for ob in [o for o in bpy.data.objects if o.name.startswith("mote")]:
            v = world_to_camera_view(S, cam, ob.matrix_world.translation)
            px, py = v.x * 1080, (1 - v.y) * 1350
            if v.z > 0 and x0 - 60 < px < x1 + 60 and y0 - 60 < py < y1 + 60:
                doomed.add(ob.name)
for nm in doomed:
    bpy.data.objects.remove(bpy.data.objects[nm])
S.frame_set(0)
print("motes culled:", len(doomed))

# ================================================================== VISIBILITY PASS
# Anything fully faded out is removed from the render, so rays stop wading through invisible text.
hidden_keys = 0
for ob in bpy.data.objects:
    ad = ob.animation_data
    if not ad or not ad.action:
        continue
    fcs = list(_fcurves(ob))
    if any(fc.data_path == "hide_render" for fc in fcs):
        continue
    alpha = [fc for fc in fcs if fc.data_path == "color" and fc.array_index == 3]
    if not alpha:
        continue
    prev = None
    for f in range(0, F_END + 1):
        vis = max(alpha[0].evaluate(f - 0.5), alpha[0].evaluate(f), alpha[0].evaluate(f + 0.5)) > 0.002
        if vis != prev:
            ob.hide_render = not vis
            ob.keyframe_insert("hide_render", frame=f)
            hidden_keys += 1
            prev = vis
print("visibility keys:", hidden_keys)

# ================================================================== RENDER + COMPOSITOR
S.frame_start, S.frame_end = 0, F_END - 1  # 1,035 frames, 34.5 s
S.render.fps = 30
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 1080, 1350, 100
S.render.engine = "CYCLES"
cy = S.cycles
cy.device = "CPU"
cy.samples = 14
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.02
cy.use_denoising = True
for attr, val in (("denoising_prefilter", "FAST"), ("denoising_quality", "BALANCED")):
    try:
        setattr(cy, attr, val)
    except Exception as e:
        print("denoise", attr, e)
cy.max_bounces = 6
cy.diffuse_bounces = 2
cy.glossy_bounces = 3
cy.transmission_bounces = 0
cy.volume_bounces = 0
cy.transparent_max_bounces = 24
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.sample_clamp_indirect = 4.0
S.render.use_motion_blur = True
S.render.motion_blur_shutter = 0.5
S.render.use_persistent_data = True
S.view_settings.view_transform = "Standard"
S.view_settings.look = "None"
S.render.image_settings.file_format = "PNG"
S.render.image_settings.color_mode = "RGB"
S.render.image_settings.compression = 15
S.render.filepath = FRAMES_DIR

ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = ng.nodes.new("CompositorNodeRLayers")
gl = ng.nodes.new("CompositorNodeGlare")
go = ng.nodes.new("NodeGroupOutput")
for ident in ("Bloom", "BLOOM"):
    try:
        gl.inputs["Type"].default_value = ident
        break
    except Exception:
        pass
for nm, val in (("Quality", "High"), ("Threshold", 0.92), ("Smoothness", 0.25), ("Strength", 0.55), ("Size", 0.62), ("Saturation", 1.0)):
    try:
        gl.inputs[nm].default_value = val
    except Exception as e:
        print("glare", nm, e)
ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
ng.links.new(gl.outputs["Image"], go.inputs[0])
S.compositing_node_group = ng
S.render.use_compositing = True
print("glare type:", gl.inputs["Type"].default_value)

for f in bpy.data.fonts:
    if f.filepath and f.filepath != "<builtin>":
        f.pack()
for im in bpy.data.images:
    if im.filepath:
        im.pack()
bpy.ops.wm.save_as_mainfile(filepath=SAVE)
print("SAVED", SAVE, "objects:", len(bpy.data.objects))
