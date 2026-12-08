"""The Other 98%: LinkedIn motion graphic for Pivot Athletic Consulting.

Builds the whole 34-second scene from scratch and saves a .blend.
Run:  blender -b --factory-startup -noaudio --python build.py -- out.blend
Then: blender -b out.blend -a            (full render to frames/)

Layout convention: every scene is laid out in storyboard pixels (1080 x 1350)
and mapped onto a vertical plane in front of the camera, 108 px per unit,
camera 20 units back. One continuous camera rig travels between stations.
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix

try:
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
except ImportError:  # older Blender
    action_get_channelbag_for_slot = None

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAVE = os.path.abspath(argv[0]) if argv else "/tmp/nil-other-98.blend"
HERE = os.path.dirname(os.path.abspath(__file__))
FONTDIR = os.path.normpath(os.path.join(HERE, "..", "fonts"))
FRAMES_DIR = os.path.join(os.path.dirname(SAVE), "frames", "f_")

random.seed(98)
pi = math.pi
PX = 1 / 108
F_END = 1019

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
    "o400": "outfit-400.ttf", "o600": "outfit-600.ttf", "o700": "outfit-700.ttf", "o900": "outfit-900.ttf",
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


A, B, C, D, E = St(0, 0), St(16, 0), St(32, 0), St(48, 0), St(48, 6.0)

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
_vs = [bd.verts.new((x, 0, z)) for x, z in ((-22, -18), (72, -18), (72, 26), (-22, 26))]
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
for i in range(240):
    p = Vector((random.uniform(-7, 55), random.uniform(-16.0, -9.0), random.uniform(-7.5, 13.5)))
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


key(rig, "location", [
    (0, stv(A), "LINEAR"), (226, stv(A), "CUBIC", "EASE_IN_OUT"), (256, stv(B), "LINEAR"),
    (508, stv(B), "CUBIC", "EASE_IN_OUT"), (538, stv(C), "LINEAR"),
    (628, stv(C), "CUBIC", "EASE_IN_OUT"), (658, stv(D), "LINEAR"),
    (928, stv(D), "CUBIC", "EASE_IN_OUT"), (962, stv(E), "LINEAR"), (F_END, stv(E))])
for f, tilt, yaw in [(0, -3, 8), (120, 0, 2), (226, 2, -4), (256, -4, 7), (345, -3, 3), (435, -2, -2), (508, -1, -5),
                     (538, 2, -6), (628, 0, 3), (658, -7, 6), (825, -6, 1), (928, -3, -3), (962, 0, 0), (F_END, 0, 0)]:
    key(rig, "rotation_euler", [(f, (math.radians(tilt), 0, math.radians(yaw)))])
for f, dist in [(0, 23.5), (120, 21.0), (226, 20.0), (241, 24.0), (256, 20.5), (345, 19.8), (435, 20.2), (508, 19.2),
                (523, 23.0), (538, 20.5), (628, 19.5), (643, 23.0), (658, 21.0), (825, 19.8), (928, 20.5), (945, 22.5),
                (962, 20.6), (F_END, 19.7)]:
    key(cam, "location", [(f, -dist)], 1)


def shake(t, amp):
    seq = [(0, 0), (2, 1), (4, -0.8), (6, 0.5), (8, -0.25), (11, 0)]
    key(cam, "location", [(t + dt, amp * s, "SINE", "EASE_IN_OUT") for dt, s in seq], 0)
    key(cam, "location", [(t + dt, -amp * s * 0.7, "SINE", "EASE_IN_OUT") for dt, s in seq], 2)


# ================================================================== STATION A: the hook
light("A_key", "AREA", (-2, -11, 8), (0, 0, -2), 900, "#FFF3DD", 9)

dot_me = bpy.data.meshes.new("dot")
_b = sphere(0.176)
_b.to_mesh(dot_me)
_b.free()
for p in dot_me.polygons:
    p.use_smooth = True
dot_me.materials.append(MAT["dot"])
PROS = {(2, 6), (6, 3)}
dots = {}
for r in range(10):
    for c in range(10):
        ob = share(f"dot{r}{c}", dot_me, W(A, 540 + (c - 4.5) * 58, 991 + (r - 4.5) * 58))
        ob.color = (0, 0, 0, 1)
        ob.visible_shadow = False
        dots[(r, c)] = ob
        d = math.hypot(r - 4.5, c - 4.5)
        t0 = round(4 + d * 2.4)
        key(ob, "scale", [(t0, v3(0.0), "BACK", "EASE_OUT"), (t0 + 14, v3(1.0))])

for (r, c) in PROS:
    ob = dots[(r, c)]
    key(ob, "color", [(30, 0.0, "EXPO", "EASE_OUT"), (40, 1.0)], 0)
    key(ob, "scale", [(30, v3(1.0), "BACK", "EASE_OUT"), (44, v3(1.35)), (124, v3(1.35), "SINE", "EASE_IN_OUT"), (140, v3(1.15))])
    key(ob, "location", [(30, 0.0, "EXPO", "EASE_OUT"), (46, -0.45)], 1)
    key(ob, "color", [(124, 0.0, "SINE", "EASE_IN_OUT"), (140, 1.0)], 1)

for (r, c), ob in dots.items():
    if (r, c) in PROS:
        continue
    t = round(128 + c * 5 + r * 1.0)
    key(ob, "color", [(t, 0.0, "EXPO", "EASE_OUT"), (t + 10, 1.0)], 0)
    key(ob, "scale", [(t, v3(1.0), "SINE", "EASE_OUT"), (t + 8, v3(1.25), "SINE", "EASE_IN_OUT"), (t + 20, v3(1.0))])
    ys = [(t, 0.0, "SINE", "EASE_OUT"), (t + 8, -0.6, "SINE", "EASE_IN_OUT"), (t + 22, -0.15)]
    for f in range(t + 32, 236, 10):
        ys.append((f, -0.15 - 0.12 * math.sin(2 * pi * f / 45 - c * 0.55 - r * 0.25)))
    key(ob, "location", ys, 1)

sweep = glow_plane("sweep", W(A, 0, 991, -0.9), 0.35, 3.4, "halo_champ")
key(sweep, "location", [(126, A.x - 3.4, "LINEAR"), (184, A.x + 3.6)], 0)
fade(sweep, [(126, 0.0), (134, 0.6), (176, 0.6), (186, 0.0)])

# Scene 01 text
s1_eb = chars(A, 80, 170, "NCAA FOOTBALL", "doto", 34)
flicker_on(s1_eb, 0, 0.8)
s1_l1 = words(A, 80, 300, "Fewer than", "o900", 104)
rise(s1_l1, 2, 4)
n2 = big(A, 72, 520, "2%", 250)
key(n2, "rotation_euler", [(8, pi / 2 - 1.5, "BACK", "EASE_OUT"), (24, pi / 2)], 0)
key(n2, "scale", [(8, v3(0.85), "EXPO", "EASE_OUT"), (22, v3(1.0))])
fade(n2, [(8, 0.0), (14, 1.0)])
key(n2, "color", [(30, 1.0), (36, 1.7), (54, 1.0)], 0)
s1_l3 = words(A, 80, 610, "get drafted.", "o600", 64)
rise(s1_l3, 16, 4)
src = mk_text("source", "Source: NCAA, 2025 NFL draft estimate", "mono", 24, MAT["muted"], extrude=0.005)
src.location = W(A, 80, 1312)
fade(src, [(28, 0.0), (40, 1.0), (222, 1.0), (232, 0.0)])

flicker_off(s1_eb, 110)
leave(s1_l1, 114)
leave(s1_l3, 117)
key(n2, "rotation_euler", [(116, pi / 2, "CUBIC", "EASE_IN"), (127, pi / 2 + 1.5)], 0)
fade(n2, [(120, 1.0), (127, 0.0)])

# Scene 02 text
s2_l1 = words(A, 80, 300, "The other", "o900", 104)
rise(s2_l1, 122, 4)
n98 = big(A, 72, 520, "98%", 250)
key(n98, "rotation_euler", [(125, pi / 2 - 1.5, "BACK", "EASE_OUT"), (141, pi / 2)], 0)
fade(n98, [(125, 0.0), (131, 1.0)])
s2_l3 = words(A, 80, 598, "got something better.", "o600", 60)
rise(s2_l3, 134, 3)
s2_l4 = words(A, 80, 692, "Most don't know it.", "o400", 46, mat="muted")
rise(s2_l4, 192, 3)
leave(s2_l1 + [n98] + s2_l3 + s2_l4, 220, 1)

# ================================================================== STATION B: the trap
B_key = light("B_key", "AREA", (B.x - 7, -7, 6), (B.x, 0, -1.6), 750, "#FFE9C7", 3)
B_rim = light("B_rim", "AREA", (B.x + 5, 4, 3), (B.x, 0, -1.6), 900, "#FFD58A", 3)
B_top = light("B_top", "AREA", (B.x, -2, 6), (B.x, 0, -3.5), 220, "#FFF1DA", 4)
B_spot = light("B_spot", "SPOT", (B.x, -1.5, 8.5), (B.x, 0, -3.5), 0, "#A9C0F0", 0.3, spot=32)
B_flash = light("B_flash", "POINT", W(B, 540, 850, -1.2), None, 0, "#FFE7B0", 0.4)

ped_top = (675 - 1050) * PX
ped = mesh_obj("pedestal", cylinder(2.13, 1.57), MAT["navy_ped"], (B.x, 0, ped_top - 0.785), smooth=True)
bevel(ped, 0.03)
trim = mesh_obj("ped_trim", torus(2.13, 0.025), MAT["metal"], (B.x, 0, ped_top), smooth=True)

COIN_R, COIN_Z = 1.85, ped_top + 1.85
coin = mesh_obj("coin", cylinder(COIN_R, 0.26, axis="Y"), MAT["metal_coin"], (B.x, 0, 10.0), smooth=True)
bevel(coin, 0.035)
coin_parts = [coin]
for sgn in (-1, 1):
    rg = mesh_obj("coin_ring", torus(COIN_R * 0.8, 0.035, axis="Y"), MAT["metal_dark"], (0, sgn * 0.13, 0), coin, smooth=True)
    nil = mk_text("NIL", "NIL", "o900", 124, MAT["metal_dark"], extrude=0.025)
    nil.data.align_x = "CENTER"
    nil.data.align_y = "CENTER"
    nil.parent = coin
    nil.location = (0, sgn * 0.15, 0)
    nil.rotation_euler = (pi / 2, 0, 0 if sgn < 0 else pi)
    nil.color = (1, 1, 1, 1)
    nil.visible_shadow = True
    coin_parts += [rg, nil]
CRACK_ANGLES = (90, 210, 330)
for k, a in enumerate(CRACK_ANGLES):
    cr = mesh_obj("crack", box(COIN_R * 0.98, 0.028, 0.01, "left"), MAT["flashline"], (0, -0.17, 0), coin)
    cr.rotation_euler = (0, -math.radians(a), 0)
    cr.color = (1, 1, 1, 0)
    key(cr, "scale", [(349 + k, (0.0, 1, 1), "EXPO", "EASE_OUT"), (357 + k, (1.0, 1, 1))])
    fade(cr, [(349 + k, 0.0, "CONSTANT"), (350 + k, 1.0, "CONSTANT")])
    coin_parts.append(cr)

key(coin, "location", [(248, 10.0, "QUAD", "EASE_IN"), (266, COIN_Z, "QUAD", "EASE_OUT"), (272, COIN_Z + 0.32, "QUAD", "EASE_IN"),
                       (278, COIN_Z, "QUAD", "EASE_OUT"), (281, COIN_Z + 0.08, "QUAD", "EASE_IN"), (284, COIN_Z)], 2)
key(coin, "rotation_euler", [(248, 3 * pi, "CUBIC", "EASE_OUT"), (296, 0.0, "SINE", "EASE_IN_OUT"), (330, 0.14, "SINE", "EASE_IN_OUT"), (352, 0.0)], 2)
for ob in coin_parts:
    key(ob, "hide_render", [(0, False, "CONSTANT"), (360, True, "CONSTANT")])
shake(266, 0.05)

shock = mesh_obj("shock", torus(1.0, 0.02, 64, 8), MAT["goldemit"], (B.x, 0, ped_top + 0.02))
shock.color = (1, 1, 1, 0)
shock.visible_shadow = False
key(shock, "scale", [(266, (0.4, 0.4, 1), "EXPO", "EASE_OUT"), (286, (2.7, 2.7, 1))])
fade(shock, [(265, 0.0, "CONSTANT"), (266, 1.0, "SINE", "EASE_OUT"), (286, 0.0)])

coin_halo = glow_plane("coin_halo", W(B, 540, 850, 1.3), 3.8, 3.8)
fade(coin_halo, [(266, 0.0), (292, 0.6), (356, 0.6), (361, 1.0), (378, 0.0)])
key(coin_halo, "color", [(356, 1.0), (361, 1.7), (376, 1.0)], 0)

for k, (xp, yp, s) in enumerate([(820, 690, 0.32), (300, 790, 0.22), (760, 1010, 0.18)]):
    sp = mesh_obj("sparkle", star4(1.0), MAT["sparkle"], W(B, xp, yp, -0.4))
    sp.color = (1, 1, 1, 1)
    sp.visible_shadow = False
    t = 286 + k * 7
    key(sp, "scale", [(t, v3(0.0), "BACK", "EASE_OUT"), (t + 8, v3(s), "SINE", "EASE_IN"), (t + 22, v3(0.0))])
    key(sp, "rotation_euler", [(t, 0.0), (t + 22, 1.3)], 1)

key(B_flash.data, "energy", [(357, 0.0, "EXPO", "EASE_OUT"), (361, 1100.0, "EXPO", "EASE_OUT"), (374, 0.0)])
shake(360, 0.07)

# Shards: the coin cracks into three and falls away
coin_center = Vector((B.x, 0, COIN_Z))
fall_order = [1, 0, 2]
shards = []
for k, a0 in enumerate(CRACK_ANGLES):
    a1 = a0 + 120
    pts = [(0.0, 0.0)] + [(COIN_R * math.cos(math.radians(a0 + (a1 - a0) * i / 40)), COIN_R * math.sin(math.radians(a0 + (a1 - a0) * i / 40))) for i in range(41)]
    cx = sum(p[0] for p in pts[1:]) / 41 * 0.66
    cz = sum(p[1] for p in pts[1:]) / 41 * 0.66
    pts = [(x - cx, z - cz) for x, z in pts]
    sh = mesh_obj(f"shard{k}", prism(pts, 0.26), MAT["metal_coin"], coin_center + Vector((cx, 0, cz)))
    bevel(sh, 0.03)
    key(sh, "hide_render", [(0, True, "CONSTANT"), (360, False, "CONSTANT")])
    u = (Vector((cx, 0, cz)).normalized() * 0.6 + Vector((0, -0.7, 0.7))).normalized()
    p0 = sh.location.copy()
    tf = 370 + fall_order.index(k) * 15
    p1, p2 = p0 + u * 0.5, p0 + u * 0.75
    away = {0: Vector((-2.6, -1.4, -11.0)), 1: Vector((0.9, -5.5, -9.0)), 2: Vector((2.8, -1.2, -11.0))}[k]
    key(sh, "location", [(360, p0, "EXPO", "EASE_OUT"), (368, p1, "SINE", "EASE_IN_OUT"), (tf, p2, "QUAD", "EASE_IN"),
                         (tf + 24, p2 + away)])
    rx, ry = random.uniform(1.5, 3.0) * random.choice((-1, 1)), random.uniform(1.0, 2.5)
    key(sh, "rotation_euler", [(360, (0, 0, 0), "SINE", "EASE_OUT"), (tf, (rx * 0.12, ry * 0.15, 0), "QUAD", "EASE_IN"), (tf + 24, (rx, ry, 0.4))])
    shards.append((sh, tf))

# Scene 03 text
s3_eb = chars(B, 80, 170, "THE TRAP", "doto", 34)
flicker_on(s3_eb, 254, 1.1)
s3_l1 = words(B, 80, 300, "NIL money feels", "o900", 104)
rise(s3_l1, 258, 4)
s3_l2 = words(B, 80, 410, "like a prize.", "o900", 104, gold=("prize.",))
rise(s3_l2, 268, 4)
key(s3_l2[-1], "color", [(296, 1.0), (304, 1.9), (322, 1.0)], 0)
flicker_off(s3_eb, 330)
leave(s3_l1 + s3_l2, 332)

# Scene 04 text
s4 = (words(B, 80, 250, "Treat it like a prize", "o900", 92)
      + words(B, 80, 355, "and you spend it", "o900", 92, gold=("spend",))
      + words(B, 80, 460, "like one.", "o900", 92))
rise(s4, 348, 2)
labels = []
for k, (txt, yp) in enumerate([("DESIGNER SHOES", 770), ("DESIGNER SHADES", 840), ("A NIGHT OUT", 910)]):
    lab = chars(B, 540, yp, txt, "doto", 40, "champ", 1.3, "CENTER", y=-0.3)
    flicker_on(lab, shards[fall_order[k]][1] + 2, 0.8)
    labels += lab
leave(s4, 428, 1)
tumble_off(labels, 426)

# Scene 05: the empty pedestal
key(B_key.data, "energy", [(430, 750.0, "SINE", "EASE_IN_OUT"), (452, 160.0)])
key(B_rim.data, "energy", [(430, 900.0, "SINE", "EASE_IN_OUT"), (452, 220.0)])
key(B_spot.data, "energy", [(432, 0.0, "SINE", "EASE_IN_OUT"), (456, 2600.0)])
shp = bmesh.new()
shp.faces.new([shp.verts.new(v) for v in ((-2.4, 0, ped_top - 0.05), (2.4, 0, ped_top - 0.05), (0.45, 0, 7.5), (-0.45, 0, 7.5))])
shaft = mesh_obj("shaft", shp, MAT["shaft"], (B.x, 0.6, 0))
shaft.color = (1, 1, 1, 0)
shaft.visible_shadow = shaft.visible_diffuse = shaft.visible_glossy = False
fade(shaft, [(436, 0.0, "SINE", "EASE_IN_OUT"), (462, 0.9), (506, 0.9), (520, 0.0)])

s5_a = words(B, 540, 560, "None of it is wrong on its own.", "o400", 50, mat="muted", align="CENTER")
s5_b = words(B, 540, 700, "All of it is wrong", "o900", 96, align="CENTER")
s5_c = words(B, 540, 812, "as the whole plan.", "o900", 96, align="CENTER", gold=("whole", "plan."))
rise(s5_a, 438, 2)
rise(s5_b, 452, 3)
rise(s5_c, 462, 3)
leave(s5_a + s5_b + s5_c, 504, 1)

# ================================================================== STATION C: the window
light("C_key", "AREA", (C.x - 3, -10, 6), (C.x, 0, -3), 700, "#FFF1DA", 8)
five = big(C, 64, 540, "5", 440, extrude=0.24)
key(five, "scale", [(534, v3(1.7), "EXPO", "EASE_OUT"), (550, v3(1.0))])
key(five, "rotation_euler", [(534, -0.3, "EXPO", "EASE_OUT"), (552, 0.0)], 1)
fade(five, [(534, 0.0), (539, 1.0)])
yrs = mk_text("years", "years", "o900", 130, MAT["white"])
yrs.location = W(C, 370, 540)
key(yrs, "location", [(542, yrs.location.x + 1.6, "EXPO", "EASE_OUT"), (558, yrs.location.x)], 0)
fade(yrs, [(542, 0.0), (550, 1.0)])
s6_l = words(C, 80, 660, "to build while", "o600", 62) + words(C, 80, 735, "the attention peaks.", "o600", 62)
rise(s6_l, 552, 3)

slab_me = bpy.data.meshes.new("yslab")
_b = box(172 * PX, 56 * PX, 0.5, "left")
_b.to_mesh(slab_me)
_b.free()
slab_me.materials.append(MAT["navy"])
year_objs = []
for k in range(5):
    x0 = 80 + k * 188
    sl = share(f"year{k}", slab_me, W(C, x0, 1098))
    bevel(sl, 0.03, 3)
    t = 556 + k * 5
    key(sl, "scale", [(t - 1, (0.0, 0.0, 0.0), "CONSTANT"), (t, (0.001, 1, 1), "EXPO", "EASE_OUT"), (t + 14, (1, 1, 1))])
    lab = mk_text(f"Y{k+1}", f"Y{k+1}", "mono", 28, MAT["muted"], extrude=0.005, align="CENTER")
    lab.location = W(C, x0 + 86, 1180)
    fade(lab, [(t + 4, 0.0), (t + 14, 1.0)])
    year_objs += [sl, lab]

curve_me = bpy.data.meshes.new("cdot")
_b = sphere(0.065, 16, 8)
_b.to_mesh(curve_me)
_b.free()
curve_me.materials.append(MAT["goldemit"])
peak = None
for i in range(43):
    xp = 100 + i * 21.5
    yp = 1030 - 230 * math.exp(-((xp - 600) / 240) ** 2)
    cd = share(f"cdot{i}", curve_me, W(C, xp, yp, -0.2))
    cd.visible_shadow = False
    rest = 0.18 + 0.32 * math.exp(-((xp - 600) / 300) ** 2)
    t = round(574 + i * 0.95)
    cd.color = (1, 1, 1, 1)
    key(cd, "scale", [(t, v3(0.0), "BACK", "EASE_OUT"), (t + 8, v3(1.0))])
    key(cd, "color", [(t, 1.6, "EXPO", "EASE_OUT"), (t + 14, rest)], 0)
    if abs(xp - 600) < 11:
        peak = cd
pk_halo = glow_plane("peak_halo", peak.location + Vector((0, 0.3, 0)), 0.9, 0.9)
fade(pk_halo, [(598, 0.0, "EXPO", "EASE_OUT"), (606, 0.9), (632, 0.5)])
key(pk_halo, "scale", [(598, (0.3, 1, 0.3), "BACK", "EASE_OUT"), (612, (0.9, 1, 0.9))])
leave([five, yrs] + s6_l, 624, 1)

# ================================================================== STATION D: think like a CEO
light("D_key", "AREA", (D.x - 5, -10, 7), (D.x, 0, -2.5), 1700, "#FFEBCB", 8)
light("D_rim", "AREA", (D.x + 6, 5, 4), (D.x, 0, -1), 1600, "#FFD58A", 4)
D_flash = light("D_flash", "POINT", W(D, 540, 1120, -1.6), None, 0, "#FFE2A0", 0.4)

SW, SH, SD = 780 * PX, 118 * PX, 2.2
base_bottom = (675 - 1208) * PX
slab_z = [base_bottom + k * SH for k in range(3)]
stack = []
for k, nm in enumerate(("CAPITAL", "PROOF", "RELATIONSHIPS")):
    sl = mesh_obj(nm.lower(), box(SW, SH, SD, "bottom"), MAT["navy"], (D.x, 0, slab_z[k]))
    bevel(sl, 0.04, 3)
    stack.append(sl)
# CAPITAL grows out of the coin's impact; the others drop in
key(stack[0], "scale", [(689, (0.0, 0.0, 0.0), "CONSTANT"), (690, (0.25, 1, 0.01), "EXPO", "EASE_OUT"), (706, (1, 1, 1))])
for k, t_land in ((1, 728), (2, 764)):
    z = slab_z[k]
    key(stack[k], "location", [(t_land - 18, z + 16, "QUAD", "EASE_IN"), (t_land, z, "QUAD", "EASE_OUT"), (t_land + 3, z + 0.12, "QUAD", "EASE_IN"), (t_land + 6, z)], 2)
    shake(t_land, 0.05)

mini = mesh_obj("mini_coin", cylinder(0.48, 0.08, 64, "Y"), MAT["metal"], (D.x, 0, 9.0), smooth=True)
bevel(mini, 0.015)
key(mini, "location", [(672, 9.0, "QUAD", "EASE_IN"), (690, base_bottom + 0.48)], 2)
key(mini, "rotation_euler", [(672, 4 * pi, "QUAD", "EASE_IN"), (690, 0.0)], 2)
key(mini, "scale", [(689, v3(1.0), "EXPO", "EASE_OUT"), (693, v3(0.0))])
key(D_flash.data, "energy", [(688, 0.0, "EXPO", "EASE_OUT"), (691, 1800.0, "EXPO", "EASE_OUT"), (706, 0.0)])
shake(690, 0.04)

for k, t in ((0, 690), (1, 728), (2, 764)):
    seam = mesh_obj("seam", box(SW + 0.04, 0.035, SD + 0.04), MAT["goldemit"], (D.x, 0, slab_z[k] + 0.01))
    seam.color = (1.6, 1, 1, 0)
    seam.visible_shadow = False
    fade(seam, [(t - 1, 0.0, "CONSTANT"), (t, 1.0, "EXPO", "EASE_OUT"), (t + 18, 0.0)])

front_y = -SD / 2 - 0.035
for k, (nm, sub, tl) in enumerate((("CAPITAL", "to deploy", 708), ("PROOF", "to pitch", 734), ("RELATIONSHIPS", "that outlast the deal", 770))):
    cz_px = 675 - (slab_z[k] + SH / 2) * 108
    lab = chars(D, 190, cz_px + 13, nm, "doto", 38, "goldsolid", 1.28, y=front_y)
    flicker_on(lab, tl, 0.9)
    sb = words(D, 894, cz_px + 13, sub, "o400", 36, mat="soft", align="RIGHT", y=front_y, extrude=0.008)
    rise(sb, tl + 8, 2, dz=0.15, tilt=-0.5)

s7 = words(D, 80, 250, "A CEO sees NIL money", "o900", 88) + words(D, 80, 355, "as an input.", "o900", 88, gold=("input.",))
rise(s7, 648, 3)
key(s7[-1], "color", [(690, 1.0), (696, 2.2), (716, 1.0)], 0)
leave(s7, 816, 1)

# ================================================================== Scene 08: legacy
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


# Intercardinal points: shorter, darker and set behind the cardinal star, tips landing in the ring
d_star = mesh_obj("c_diag", prism([((x - 50) * k_, (50 - y) * k_) for x, y in rose_pts(31, 7, 45)], 0.10), MAT["metal_dark"], (0, 0, 0), comp)
bevel(d_star, 0.015, 2)
di_star = mesh_obj("c_diag_inner", prism([((x - 50) * k_, (50 - y) * k_) for x, y in rose_pts(19.5, 4.4, 45)], 0.13), MAT["inner"], (0, 0, 0), comp)
bevel(di_star, 0.01, 2)
DIAG_GLOW = 0.7
di_star.color = (DIAG_GLOW, 1, 1, 1)
c_ring =mesh_obj("c_ring", torus(32 * k_, 3 * k_, 128, 16, "Y"), MAT["metal"], (0, 0, 0), comp, smooth=True)
comp.location = (D.x, 0, 8.0)
key(comp, "location", [(836, (D.x, 0, 8.0), "CUBIC", "EASE_OUT"), (868, (D.x, 0, comp_z))])
key(comp, "rotation_euler", [(836, 3 * pi, "CUBIC", "EASE_OUT"), (884, 0.0)], 2)
key(comp, "location", [(884, comp_z, "SINE", "EASE_IN_OUT"), (902, comp_z + 0.07, "SINE", "EASE_IN_OUT"), (920, comp_z - 0.02)], 2)
key(i_star, "color", [(866, 1.0, "EXPO", "EASE_OUT"), (872, 2.6), (902, 1.2)], 0)
key(di_star, "color", [(866, DIAG_GLOW, "EXPO", "EASE_OUT"), (874, 2.6 * DIAG_GLOW), (904, 1.2 * DIAG_GLOW)], 0)
D_comp = light("D_comp", "POINT", (D.x - 1.5, -3.0, comp_z + 1.0), None, 0, "#FFE7B0", 0.8)
key(D_comp.data, "energy", [(864, 0.0, "EXPO", "EASE_OUT"), (872, 420.0), (910, 120.0), (930, 0.0)])

rays_bm = bmesh.new()
for a in range(0, 360, 20):
    a0, a1 = math.radians(a - 2.2), math.radians(a + 2.2)
    vs = [rays_bm.verts.new((0, 0, 0)), rays_bm.verts.new((math.cos(a0), 0, math.sin(a0))), rays_bm.verts.new((math.cos(a1), 0, math.sin(a1)))]
    rays_bm.faces.new(vs)
rays = mesh_obj("rays", rays_bm, MAT["halo_champ"], (D.x, 0.7, comp_z))
rays.scale = (3.4, 1, 3.4)
rays.color = (0.6, 1, 1, 0)
rays.visible_shadow = rays.visible_diffuse = rays.visible_glossy = False
fade(rays, [(862, 0.0, "SINE", "EASE_OUT"), (886, 0.8), (926, 0.8), (940, 0.0)])
key(rays, "rotation_euler", [(862, 0.0, "LINEAR"), (940, 0.45)], 1)
comp_halo = glow_plane("comp_halo", (D.x, 0.5, comp_z), 2.6, 2.6)
fade(comp_halo, [(860, 0.0), (880, 0.65), (926, 0.65), (940, 0.0)])

s8 = words(D, 80, 230, "Legacy is what you", "o900", 96) + words(D, 80, 340, "build off the field.", "o900", 96, gold=("off", "the", "field."))
rise(s8, 832, 3)
leave(s8, 922, 1)

# ================================================================== Scene 09: end card
END_Z = E.z + (675 - 560) * PX
key(comp, "location", [(928, (D.x, 0, comp_z), "CUBIC", "EASE_IN_OUT"), (960, (D.x, -0.14, END_Z))])
key(comp, "rotation_euler", [(928, 0.0, "CUBIC", "EASE_IN_OUT"), (964, -2 * pi)], 2)
key(comp, "scale", [(928, v3(1.0), "CUBIC", "EASE_IN_OUT"), (960, v3(220 / 300))])
key(i_star, "color", [(950, 1.2, "SINE", "EASE_IN_OUT"), (968, 1.9), (990, 1.1)], 0)
key(di_star, "color", [(950, 1.2 * DIAG_GLOW, "SINE", "EASE_IN_OUT"), (970, 1.9 * DIAG_GLOW), (992, 1.1 * DIAG_GLOW)], 0)

E_key = light("E_key", "AREA", (E.x - 7, -6, END_Z + 6), (E.x, 0, END_Z), 380, "#FFEBCB", 4)
light("E_rim", "AREA", (E.x + 5, 4, END_Z + 3), (E.x, 0, END_Z), 900, "#FFD58A", 3)
hw = 150 * PX
tile = mesh_obj("tile", prism(rounded_rect(hw, hw, 56 * PX), 0.25), MAT["navy_tile"], (E.x, 0.125, END_Z))
bevel(tile, 0.02, 2)
border = mesh_obj("tile_border", ring_strip(rounded_rect(hw, hw, 56 * PX), rounded_rect(hw - 3 * PX, hw - 3 * PX, 53 * PX)), MAT["goldsolid"], (0, -0.13, 0), tile)
border.color = (1, 1, 1, 0.45)
border.visible_shadow = False
key(tile, "scale", [(944, v3(0.0), "BACK", "EASE_OUT"), (962, v3(1.0))])
end_halo = glow_plane("end_halo", (E.x, 1.0, END_Z), 3.0, 3.0)
fade(end_halo, [(948, 0.0), (972, 0.45)])
rule = mesh_obj("rule", box(600 * PX, 2 * PX, 0.01), MAT["goldsolid"], W(E, 540, 800))
rule.color = (1, 1, 1, 0.3)
key(rule, "scale", [(962, (0.0, 1, 1), "EXPO", "EASE_OUT"), (982, (1, 1, 1))])
name = mk_text("pac_name", "PIVOT ATHLETIC CONSULTING", "o700", 42, MAT["white"], 1.28, 0.01, "CENTER")
name.location = W(E, 540, 880)
key(name.data, "space_character", [(964, 1.9, "EXPO", "EASE_OUT"), (996, 1.28)])
fade(name, [(964, 0.0), (976, 1.0)])
url = mk_text("pac_url", "pivotpac.com", "mono", 40, MAT["goldsolid"], 1.0, 0.01, "CENTER")
url.location = W(E, 540, 960)
key(url, "location", [(974, url.location.z - 0.2, "EXPO", "EASE_OUT"), (990, url.location.z)], 2)
fade(url, [(974, 0.0), (984, 1.0)])

# ================================================================== MOTE CLEANUP
from bpy_extras.object_utils import world_to_camera_view
ZONES = [  # (frames, x0, x1, y0, y1) in output pixels, top-left origin
    (range(20, 112, 15), 30, 760, 110, 660),
    (range(976, F_END + 1, 10), 150, 930, 380, 1010),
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
S.frame_start, S.frame_end = 0, F_END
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
