"""DR. NOX — постійний 3D-персонаж каналу THE HUMAN EXPERIMENT.

Будується з базової моделі MakeHuman (CC0) + фіксований «рецепт» таргетів обличчя/тіла,
тож обличчя, зачіска, одяг і пропорції однакові в кожній сцені й кожному епізоді.

    import nox_char; nox = nox_char.build(gloves=True); nox_char.pose(nox, "lab"); nox_char.expression(nox, "smirk")
"""
import math, os
import bpy, numpy as np
from mathutils import Vector

MH = os.environ.get("MH_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "mh"))
if not os.path.isdir(os.path.join(MH, "targets")):
    MH = "/home/user/mh/repo/makehuman/data"

# ---------------- рецепт персонажа (НЕ змінювати між епізодами) ----------------
AGE_YOUNG, AGE_OLD = 0.8, 0.2           # ~38 років (MH: young=25, old=90)
HEIGHT = 1.83                           # м
RECIPE = [
    ("macrodetails/universal-male-young-averagemuscle-minweight.target", AGE_YOUNG * 0.55),
    ("macrodetails/universal-male-young-averagemuscle-averageweight.target", AGE_YOUNG * 0.45),
    ("macrodetails/universal-male-old-averagemuscle-minweight.target", AGE_OLD * 0.55),
    ("macrodetails/universal-male-old-averagemuscle-averageweight.target", AGE_OLD * 0.45),
    ("macrodetails/caucasian-male-young.target", AGE_YOUNG),
    ("macrodetails/caucasian-male-old.target", AGE_OLD),
    ("macrodetails/proportions/male-young-averagemuscle-minweight-idealproportions.target", 0.6),
    # обличчя: вузьке, видовжене, виразні вилиці, ніс з горбинкою, сильне підборіддя
    ("head/head-rectangular.target", 0.35),
    ("head/head-scale-horiz-decr.target", 0.2),
    ("head/head-scale-vert-incr.target", 0.15),
    ("cheek/l-cheek-bones-incr.target", 0.7), ("cheek/r-cheek-bones-incr.target", 0.7),
    ("cheek/l-cheek-volume-decr.target", 0.6), ("cheek/r-cheek-volume-decr.target", 0.6),
    ("cheek/l-cheek-inner-decr.target", 0.4), ("cheek/r-cheek-inner-decr.target", 0.4),
    ("chin/chin-prominent-incr.target", 0.45), ("chin/chin-width-decr.target", 0.15),
    ("chin/chin-height-incr.target", 0.25), ("chin/chin-bones-incr.target", 0.4),
    ("nose/nose-hump-incr.target", 0.45), ("nose/nose-scale-vert-incr.target", 0.3),
    ("nose/nose-point-width-decr.target", 0.35), ("nose/nose-width1-decr.target", 0.25),
    ("nose/nose-trans-forward.target", 0.2), ("nose/nose-greek-incr.target", 0.2),
    ("eyes/l-eye-bag-incr.target", 0.45), ("eyes/r-eye-bag-incr.target", 0.45),
    ("eyes/l-eye-height2-decr.target", 0.3), ("eyes/r-eye-height2-decr.target", 0.3),
    ("eyes/l-eye-eyefold-down.target", 0.35), ("eyes/r-eye-eyefold-down.target", 0.35),
    ("eyes/l-eye-trans-in.target", 0.1), ("eyes/r-eye-trans-in.target", 0.1),
    ("forehead/forehead-temple-decr.target", 0.4), ("forehead/forehead-trans-backward.target", 0.2),
    ("mouth/mouth-upperlip-volume-decr.target", 0.35), ("mouth/mouth-lowerlip-volume-decr.target", 0.2),
    ("mouth/mouth-scale-horiz-incr.target", 0.1), ("mouth/mouth-angles-down.target", 0.15),
    ("neck/neck-scale-horiz-decr.target", 0.15),
]
# вирази — комбінації одиниць міміки MakeHuman (FACS-подібні)
EXPRESSIONS = {
    "neutral": {},
    # фірмова напівусмішка: одна брова вгору, кутик рота
    "smirk": {"mouth-corner-puller": 0.45, "mouth-upward-retraction": 0.15, "eyebrows-left-up": 1.0,
              "eyebrows-left-extern-up": 0.4, "eye-right-slit": 0.45, "eyebrows-right-down": 0.35, "mouth-compression": 0.2},
    "suspicious": {"eye-left-slit": 0.9, "eye-right-slit": 0.9, "eyebrows-left-down": 0.9,
                   "eyebrows-right-down": 0.9, "mouth-compression": 0.6, "mouth-depression": 0.2},
    "fascinated": {"eyebrows-left-inner-up": 0.8, "eyebrows-right-inner-up": 0.8, "eyebrows-left-up": 0.7,
                   "eyebrows-right-up": 0.7, "eye-left-opened-up": 0.7, "eye-right-opened-up": 0.7,
                   "mouth-open": 0.25, "mouth-parling": 0.4, "mouth-corner-puller": 0.25},
    "serious": {"eyebrows-left-down": 0.55, "eyebrows-right-down": 0.55, "mouth-depression": 0.45,
                "mouth-compression": 0.4, "eye-left-slit": 0.35, "eye-right-slit": 0.35},
    "talk_a": {"mouth-open": 0.45, "mouth-parling": 0.4},
    "talk_o": {"mouth-open": 0.3, "mouth-pursing": 0.55, "mouth-protusion": 0.3},
    "talk_e": {"mouth-open": 0.2, "mouth-retraction": 0.5, "mouth-parling": 0.55},
    "blink": {"eye-left-closure": 1.0, "eye-right-closure": 1.0},
}

_TCACHE = {}


def _target(rel):
    if rel not in _TCACHE:
        ix, d = [], []
        for ln in open(os.path.join(MH, "targets", rel)):
            if ln[:1].isdigit():
                p = ln.split()
                ix.append(int(p[0])); d.append([float(p[1]), float(p[2]), float(p[3])])
        _TCACHE[rel] = (np.array(ix, dtype=int), np.array(d, dtype=float).reshape(-1, 3))
    return _TCACHE[rel]


def _load_base():
    V, F, groups, g = [], [], {}, None
    for ln in open(os.path.join(MH, "3dobjs", "base.obj")):
        if ln.startswith("v "):
            V.append([float(t) for t in ln.split()[1:4]])
        elif ln.startswith("g "):
            g = ln.split()[1]
        elif ln.startswith("f "):
            F.append([int(t.split("/")[0]) - 1 for t in ln.split()[1:]])
            groups.setdefault(g, []).append(len(F) - 1)
    return np.array(V), F, groups


def _to_blender(V):
    """MH (Y вгору, +Z вперед, дециметри) -> Blender (Z вгору, обличчя в -Y, метри)."""
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) * 0.1


def _mk_mesh(name, verts, faces, smooth=True):
    used = sorted({i for f in faces for i in f})
    remap = {o: n for n, o in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts[used].tolist(), [], [[remap[i] for i in f] for f in faces])
    me.update()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob, np.array(used)


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------- матеріали ----------------
def _node(nt, kind, loc=(0, 0), **kw):
    n = nt.nodes.new(kind); n.location = loc
    for k, v in kw.items():
        if k in n.inputs:
            n.inputs[k].default_value = v
        else:
            setattr(n, k, v)
    return n


def _skin_mat():
    m = bpy.data.materials.new("NoxSkin"); nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.48
    bs.inputs["Subsurface Weight"].default_value = 0.22
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    bs.inputs["Subsurface Scale"].default_value = 0.006
    bs.inputs["Specular IOR Level"].default_value = 0.45
    base = (0.50, 0.30, 0.21, 1)
    att = _node(nt, "ShaderNodeAttribute", (-1200, 300), attribute_name="tint")   # r=синці, g=щетина, b=брови
    lip = _node(nt, "ShaderNodeAttribute", (-1200, -50), attribute_name="lips")
    sep = _node(nt, "ShaderNodeSeparateColor", (-1000, 300))
    nt.links.new(att.outputs["Color"], sep.inputs[0])
    noi = _node(nt, "ShaderNodeTexNoise", (-1200, 600)); noi.inputs["Scale"].default_value = 60; noi.inputs["Detail"].default_value = 8
    ramp_skin = _node(nt, "ShaderNodeMix", (-800, 600), data_type="RGBA")
    nt.links.new(noi.outputs["Fac"], ramp_skin.inputs["Factor"])
    ramp_skin.inputs["A"].default_value = (0.43, 0.25, 0.18, 1); ramp_skin.inputs["B"].default_value = base
    # синці під очима
    c1 = _node(nt, "ShaderNodeMix", (-600, 450), data_type="RGBA", blend_type="MULTIPLY")
    nt.links.new(sep.outputs[0], c1.inputs["Factor"]); nt.links.new(ramp_skin.outputs[2], c1.inputs["A"])
    c1.inputs["B"].default_value = (0.58, 0.45, 0.47, 1)
    # губи
    c2 = _node(nt, "ShaderNodeMix", (-450, 300), data_type="RGBA")
    nt.links.new(lip.outputs["Fac"], c2.inputs["Factor"]); nt.links.new(c1.outputs[2], c2.inputs["A"])
    c2.inputs["B"].default_value = (0.42, 0.22, 0.19, 1)
    # щетина: дрібний шум * маска
    sn = _node(nt, "ShaderNodeTexNoise", (-1000, 0)); sn.inputs["Scale"].default_value = 2600; sn.inputs["Detail"].default_value = 2
    sr = _node(nt, "ShaderNodeMapRange", (-800, 0)); sr.inputs["From Min"].default_value = 0.5; sr.inputs["From Max"].default_value = 0.62
    nt.links.new(sn.outputs["Fac"], sr.inputs["Value"])
    sm = _node(nt, "ShaderNodeMath", (-600, 0), operation="MULTIPLY")
    nt.links.new(sr.outputs[0], sm.inputs[0]); nt.links.new(sep.outputs[1], sm.inputs[1])
    sm2 = _node(nt, "ShaderNodeMath", (-450, 100), operation="MULTIPLY_ADD")
    nt.links.new(sep.outputs[1], sm2.inputs[0]); sm2.inputs[1].default_value = 0.42; nt.links.new(sm.outputs[0], sm2.inputs[2])
    c3 = _node(nt, "ShaderNodeMix", (-300, 250), data_type="RGBA")
    nt.links.new(sm2.outputs[0], c3.inputs["Factor"]); nt.links.new(c2.outputs[2], c3.inputs["A"])
    c3.inputs["B"].default_value = (0.10, 0.08, 0.075, 1)
    # брови
    bn = _node(nt, "ShaderNodeTexNoise", (-1000, -250)); bn.inputs["Scale"].default_value = 1800; bn.inputs["Detail"].default_value = 1
    bm = _node(nt, "ShaderNodeMath", (-800, -250), operation="MULTIPLY")
    nt.links.new(sep.outputs[2], bm.inputs[0]); nt.links.new(bn.outputs["Fac"], bm.inputs[1])
    bm2 = _node(nt, "ShaderNodeMath", (-650, -250), operation="MULTIPLY", use_clamp=True); bm2.inputs[1].default_value = 1.7
    nt.links.new(bm.outputs[0], bm2.inputs[0])
    c4 = _node(nt, "ShaderNodeMix", (-150, 250), data_type="RGBA")
    nt.links.new(bm2.outputs[0], c4.inputs["Factor"]); nt.links.new(c3.outputs[2], c4.inputs["A"])
    c4.inputs["B"].default_value = (0.05, 0.035, 0.03, 1)
    hp = _node(nt, "ShaderNodeAttribute", (-300, 500), attribute_name="hairpaint")
    hn = _node(nt, "ShaderNodeTexNoise", (-300, 700)); hn.inputs["Scale"].default_value = 700
    hm = _node(nt, "ShaderNodeMath", (-120, 600), operation="MULTIPLY_ADD")
    nt.links.new(hn.outputs["Fac"], hm.inputs[0]); hm.inputs[1].default_value = 0.6; nt.links.new(hp.outputs["Fac"], hm.inputs[2])
    hm2 = _node(nt, "ShaderNodeMath", (0, 600), operation="MULTIPLY", use_clamp=True)
    nt.links.new(hm.outputs[0], hm2.inputs[0]); nt.links.new(hp.outputs["Fac"], hm2.inputs[1])
    c5 = _node(nt, "ShaderNodeMix", (100, 300), data_type="RGBA")
    nt.links.new(hm2.outputs[0], c5.inputs["Factor"]); nt.links.new(c4.outputs[2], c5.inputs["A"])
    c5.inputs["B"].default_value = (0.012, 0.009, 0.008, 1)
    nt.links.new(c5.outputs[2], bs.inputs["Base Color"])
    # пори + шорсткість
    pn = _node(nt, "ShaderNodeTexVoronoi", (-600, -500)); pn.inputs["Scale"].default_value = 1400
    bump = _node(nt, "ShaderNodeBump", (-300, -450)); bump.inputs["Strength"].default_value = 0.08; bump.inputs["Distance"].default_value = 0.0004
    nt.links.new(pn.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    rr = _node(nt, "ShaderNodeMapRange", (-300, -150)); rr.inputs["To Min"].default_value = 0.38; rr.inputs["To Max"].default_value = 0.58
    nt.links.new(noi.outputs["Fac"], rr.inputs["Value"]); nt.links.new(rr.outputs[0], bs.inputs["Roughness"])
    return m


def _fabric(name, col, rough, scale=900, rib=False, strength=0.25, sheen=0.3):
    m = bpy.data.materials.new(name); nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = col; bs.inputs["Roughness"].default_value = rough
    bs.inputs["Sheen Weight"].default_value = sheen
    if rib:
        tex = _node(nt, "ShaderNodeTexWave", (-500, -200), wave_type="BANDS", bands_direction="X")
        tex.inputs["Scale"].default_value = 260; tex.inputs["Distortion"].default_value = 0.6
        tc = _node(nt, "ShaderNodeTexCoord", (-700, -200)); nt.links.new(tc.outputs["Object"], tex.inputs["Vector"])
        out = tex.outputs["Fac"]
    else:
        tex = _node(nt, "ShaderNodeTexNoise", (-500, -200)); tex.inputs["Scale"].default_value = scale; tex.inputs["Detail"].default_value = 4
        out = tex.outputs["Fac"]
    b = _node(nt, "ShaderNodeBump", (-250, -200)); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = 0.0006
    nt.links.new(out, b.inputs["Height"]); nt.links.new(b.outputs["Normal"], bs.inputs["Normal"])
    return m


def _hair_mat(zc=1.72):
    m = bpy.data.materials.new("NoxHair"); nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tc = _node(nt, "ShaderNodeTexCoord", (-1300, 0))
    sx = _node(nt, "ShaderNodeSeparateXYZ", (-1100, 0)); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    zz = _node(nt, "ShaderNodeMath", (-950, -100), operation="SUBTRACT"); zz.inputs[1].default_value = zc
    nt.links.new(sx.outputs["Z"], zz.inputs[0])
    at = _node(nt, "ShaderNodeMath", (-800, 0), operation="ARCTAN2")
    nt.links.new(sx.outputs["X"], at.inputs[0]); nt.links.new(zz.outputs[0], at.inputs[1])
    nz = _node(nt, "ShaderNodeTexNoise", (-950, 250)); nz.inputs["Scale"].default_value = 25; nz.inputs["Detail"].default_value = 3
    ad = _node(nt, "ShaderNodeMath", (-650, 100), operation="MULTIPLY_ADD")
    nt.links.new(nz.outputs["Fac"], ad.inputs[0]); ad.inputs[1].default_value = 0.025; nt.links.new(at.outputs[0], ad.inputs[2])
    k = _node(nt, "ShaderNodeMath", (-500, 100), operation="MULTIPLY"); k.inputs[1].default_value = 900
    nt.links.new(ad.outputs[0], k.inputs[0])
    sn = _node(nt, "ShaderNodeMath", (-350, 100), operation="SINE"); nt.links.new(k.outputs[0], sn.inputs[0])
    k2 = _node(nt, "ShaderNodeMath", (-500, -100), operation="MULTIPLY"); k2.inputs[1].default_value = 97
    nt.links.new(ad.outputs[0], k2.inputs[0])
    sn2 = _node(nt, "ShaderNodeMath", (-350, -100), operation="SINE"); nt.links.new(k2.outputs[0], sn2.inputs[0])
    mx = _node(nt, "ShaderNodeMath", (-200, 0), operation="MULTIPLY_ADD")
    nt.links.new(sn.outputs[0], mx.inputs[0]); mx.inputs[1].default_value = 0.5; nt.links.new(sn2.outputs[0], mx.inputs[2])
    mr = _node(nt, "ShaderNodeMapRange", (-50, 200)); mr.inputs["From Min"].default_value = -1.5; mr.inputs["From Max"].default_value = 1.5
    nt.links.new(mx.outputs[0], mr.inputs["Value"])
    mix = _node(nt, "ShaderNodeMix", (150, 200), data_type="RGBA")
    nt.links.new(mr.outputs[0], mix.inputs["Factor"])
    mix.inputs["A"].default_value = (0.008, 0.006, 0.005, 1); mix.inputs["B"].default_value = (0.022, 0.016, 0.012, 1)
    nt.links.new(mix.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.5
    bs.inputs["Coat Weight"].default_value = 0.1; bs.inputs["Coat Roughness"].default_value = 0.35
    bs.inputs["Anisotropic"].default_value = 0.85
    b = _node(nt, "ShaderNodeBump", (150, -200)); b.inputs["Strength"].default_value = 0.25; b.inputs["Distance"].default_value = 0.0005
    nt.links.new(mr.outputs[0], b.inputs["Height"]); nt.links.new(b.outputs["Normal"], bs.inputs["Normal"])
    # м'який край лінії волосся: прозорість за маскою hairpaint + шум
    hp = _node(nt, "ShaderNodeAttribute", (-300, 500), attribute_name="hairpaint")
    hn = _node(nt, "ShaderNodeTexNoise", (-300, 700)); hn.inputs["Scale"].default_value = 900
    al = _node(nt, "ShaderNodeMapRange", (0, 600)); al.inputs["From Min"].default_value = 0.35; al.inputs["From Max"].default_value = 0.85
    ad2 = _node(nt, "ShaderNodeMath", (-120, 600), operation="MULTIPLY_ADD")
    nt.links.new(hn.outputs["Fac"], ad2.inputs[0]); ad2.inputs[1].default_value = 0.3; nt.links.new(hp.outputs["Fac"], ad2.inputs[2])
    nt.links.new(ad2.outputs[0], al.inputs["Value"]); nt.links.new(al.outputs[0], bs.inputs["Alpha"])
    return m


def _eye_mat():
    m = bpy.data.materials.new("NoxEye"); nt = m.node_tree; bs = nt.nodes["Principled BSDF"]
    tc = _node(nt, "ShaderNodeTexCoord", (-1100, 0))
    sx = _node(nt, "ShaderNodeSeparateXYZ", (-900, 0)); nt.links.new(tc.outputs["Object"], sx.inputs[0])
    # радіус від осі погляду (-Y): sqrt(x²+z²)
    vx = _node(nt, "ShaderNodeVectorMath", (-900, -200), operation="MULTIPLY"); vx.inputs[1].default_value = (1, 0, 1)
    nt.links.new(tc.outputs["Object"], vx.inputs[0])
    ln = _node(nt, "ShaderNodeVectorMath", (-700, -200), operation="LENGTH"); nt.links.new(vx.outputs[0], ln.inputs[0])
    front = _node(nt, "ShaderNodeMath", (-700, 50), operation="LESS_THAN"); front.inputs[1].default_value = 0
    nt.links.new(sx.outputs["Y"], front.inputs[0])
    iris = _node(nt, "ShaderNodeMath", (-500, -200), operation="LESS_THAN"); iris.inputs[1].default_value = 0.56
    nt.links.new(ln.outputs["Value"], iris.inputs[0])
    pup = _node(nt, "ShaderNodeMath", (-500, -350), operation="LESS_THAN"); pup.inputs[1].default_value = 0.24
    nt.links.new(ln.outputs["Value"], pup.inputs[0])
    im = _node(nt, "ShaderNodeMath", (-350, -100), operation="MULTIPLY"); nt.links.new(iris.outputs[0], im.inputs[0]); nt.links.new(front.outputs[0], im.inputs[1])
    pm = _node(nt, "ShaderNodeMath", (-350, -300), operation="MULTIPLY"); nt.links.new(pup.outputs[0], pm.inputs[0]); nt.links.new(front.outputs[0], pm.inputs[1])
    rad = _node(nt, "ShaderNodeTexNoise", (-700, -500)); rad.inputs["Scale"].default_value = 18
    irc = _node(nt, "ShaderNodeMix", (-350, -500), data_type="RGBA"); nt.links.new(rad.outputs["Fac"], irc.inputs["Factor"])
    irc.inputs["A"].default_value = (0.05, 0.03, 0.015, 1); irc.inputs["B"].default_value = (0.20, 0.12, 0.05, 1)
    c1 = _node(nt, "ShaderNodeMix", (-150, 0), data_type="RGBA"); nt.links.new(im.outputs[0], c1.inputs["Factor"])
    c1.inputs["A"].default_value = (0.78, 0.72, 0.68, 1); nt.links.new(irc.outputs[2], c1.inputs["B"])
    c2 = _node(nt, "ShaderNodeMix", (0, 0), data_type="RGBA"); nt.links.new(pm.outputs[0], c2.inputs["Factor"])
    nt.links.new(c1.outputs[2], c2.inputs["A"]); c2.inputs["B"].default_value = (0.005, 0.005, 0.005, 1)
    nt.links.new(c2.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.35
    bs.inputs["Coat Weight"].default_value = 1.0; bs.inputs["Coat Roughness"].default_value = 0.02
    return m


# ---------------- збірка ----------------
BONES = [  # name, head joint, tail joint, parent
    ("hips", "pelvis", "spine-3", None), ("spine", "spine-3", "spine-1", "hips"),
    ("chest", "spine-1", "neck", "spine"), ("neck", "neck", "head", "chest"), ("head", "head", "head-2", "neck"),
]
for s in "lr":
    S = s.upper()
    BONES += [(f"clavicle.{S}", f"{s}-clavicle", f"{s}-shoulder", "chest"),
              (f"upperarm.{S}", f"{s}-shoulder", f"{s}-elbow", f"clavicle.{S}"),
              (f"forearm.{S}", f"{s}-elbow", f"{s}-hand", f"upperarm.{S}"),
              (f"hand.{S}", f"{s}-hand", f"{s}-hand-3", f"forearm.{S}"),
              (f"thigh.{S}", f"{s}-upper-leg", f"{s}-knee", "hips"),
              (f"shin.{S}", f"{s}-knee", f"{s}-ankle", f"thigh.{S}"),
              (f"foot.{S}", f"{s}-ankle", f"{s}-foot-2", f"shin.{S}")]


class Nox:
    pass


def build(gloves=False, location=(0, 0, 0), coat=True):
    V0, F, G = _load_base()
    V = V0.copy()
    for rel, w in RECIPE:
        ix, d = _target(rel); V[ix] += w * d
    nox = Nox(); nox.V_neutral = V.copy(); nox.gloves = gloves
    Vb0 = _to_blender(V); bv = sorted({i for f in G["body"] for i in F[f]})
    zmin = Vb0[bv][:, 2].min(); hgt = Vb0[bv][:, 2].max() - zmin
    scl = HEIGHT / hgt

    def xf(Vmh):
        B = _to_blender(Vmh); B[:, 2] -= zmin
        return B * scl
    nox.xf = xf
    Vb = xf(V)
    J = {}
    for k, fl in G.items():
        if k.startswith("joint-"):
            J[k[6:]] = Vb[sorted({i for f in fl for i in F[f]})].mean(0)
    nox.J = J
    body, bidx = _mk_mesh("Nox_Body", Vb, [F[f] for f in G["body"]]); nox.body, nox.bidx = body, bidx
    # --- маски шкіри (у системі Blender)
    P = Vb[bidx]
    el, er = J["l-eye"], J["r-eye"]
    ut = Vb[sorted({i for f in G["helper-upper-teeth"] for i in F[f]})]
    mz = ut[:, 2].min() + 0.002
    mid = P[(np.abs(P[:, 0]) < 0.006) & (np.abs(P[:, 2] - mz) < 0.004)]
    mouth = np.array([0.0, mid[:, 1].min() if len(mid) else ut[:, 1].min() - 0.01, mz])
    J["lips"] = mouth
    tint = np.zeros((len(P), 4)); tint[:, 3] = 1; lips = np.zeros(len(P))
    frontish = P[:, 1] < el[1] + 0.035
    for e in (el, er):
        # синці під очима
        dx, dz = (P[:, 0] - e[0]) / 0.021, (P[:, 2] - (e[2] - 0.017)) / 0.011
        tint[:, 0] = np.maximum(tint[:, 0], (1 - _smooth(np.sqrt(dx**2 + dz**2), 0.35, 1.0)) * frontish * 0.55)
        # брови: дуга над оком, звужується до скроні
        side = np.sign(e[0]); u = (P[:, 0] - e[0]) * side / 0.026          # -1 до перенісся, +1 до скроні
        zc = e[2] + 0.019 + 0.0045 * (1 - u**2) - 0.002 * u
        thick = 0.0064 * (1 - 0.45 * np.clip(u, 0, 1.2))
        inside = (u > -1.05) & (u < 1.2)
        wb = (1 - _smooth(np.abs(P[:, 2] - zc) / thick, 0.55, 1.0)) * inside * (P[:, 1] < e[1] + 0.012)
        wb *= 1 - _smooth(u, 0.9, 1.2)
        tint[:, 2] = np.maximum(tint[:, 2], wb)
    # щетина: щелепа, підборіддя, над губою
    nose_base = mouth[2] + 0.022
    stub = (P[:, 2] < nose_base) & (P[:, 2] > mouth[2] - 0.085) & (P[:, 1] < mouth[1] + 0.075)
    stub &= np.abs(P[:, 0]) < 0.075
    w = stub.astype(float) * (1 - _smooth(P[:, 2], nose_base - 0.012, nose_base))
    lipd = np.sqrt(((P[:, 0] - mouth[0]) / 0.027)**2 + ((P[:, 2] - mouth[2]) / 0.0105)**2)
    lips = (1 - _smooth(lipd, 0.7, 1.0)) * (P[:, 1] < mouth[1] + 0.01)
    w *= _smooth(lipd, 1.0, 1.35)
    # під щелепою - тінь щетини слабшає до шиї
    w *= _smooth(P[:, 2], mouth[2] - 0.085, mouth[2] - 0.05)
    tint[:, 1] = w * 0.8
    ca = body.data.color_attributes.new("tint", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", tint.ravel())
    la = body.data.attributes.new("lips", "FLOAT", "POINT"); la.data.foreach_set("value", lips)
    body.data.materials.append(_skin_mat())
    # --- очі
    nox.eyes = []
    em = _eye_mat()
    for side in ("l", "r"):
        hv = Vb[sorted({i for f in G[f"helper-{side}-eye"] for i in F[f]})]
        c = hv.mean(0); r = float(np.linalg.norm(hv - c, axis=1).mean()) * 0.93
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=c, segments=48, ring_count=24)
        eo = bpy.context.object; eo.scale = (r, r, r); eo.name = f"Nox_Eye_{side}"; eo.data.shade_smooth(); eo.data.materials.append(em)
        nox.eyes.append(eo)
    # --- зуби (темні, щоб не світились при відкритому роті)
    teeth, _ = _mk_mesh("Nox_Teeth", Vb, [F[f] for f in G["helper-upper-teeth"] + G["helper-lower-teeth"]])
    tm = bpy.data.materials.new("NoxTeeth"); tm.diffuse_color = (0.6, 0.55, 0.5, 1)
    tm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.29, 0.25, 1)
    tm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.35
    teeth.data.materials.append(tm); nox.teeth = teeth
    # --- волосся: оболонка зі скальпа тіла, зализане назад, з «вдовиним мисом» і залисинами
    hcy = J["head"][1] + 0.012
    th = np.degrees(np.arctan2(np.abs(P[:, 0]), -(P[:, 1] - hcy)))          # 0 спереду, 180 ззаду
    knots_t = [0, 14, 30, 55, 80, 100, 125, 150, 180]
    knots_z = [0.050, 0.056, 0.062, 0.040, 0.022, 0.018, -0.005, -0.050, -0.072]
    hl = el[2] + np.interp(th, knots_t, knots_z)
    above = P[:, 2] - hl
    hpaint = _smooth(above, -0.006, 0.004) * (P[:, 2] > el[2] - 0.1)
    ha = body.data.attributes.new("hairpaint", "FLOAT", "POINT"); ha.data.foreach_set("value", hpaint)
    hthick = 0.0003 + 0.010 * _smooth(above, 0.0, 0.035) + 0.007 * _smooth(-(P[:, 1] - hcy), -0.02, 0.07) * _smooth(above, 0.015, 0.06)
    # --- риг
    arm = bpy.data.armatures.new("NoxRig"); rig = bpy.data.objects.new("Nox_Rig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, h, t, par in BONES:
        b = arm.edit_bones.new(name); b.head = Vector(J[h]); b.tail = Vector(J[t])
        if par:
            b.parent = arm.edit_bones[par]; b.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    nox.rig = rig
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    # домінантна кістка на кожну вершину
    names = [b[0] for b in BONES]
    W = np.zeros((len(body.data.vertices), len(names)))
    gi = {vg.index: names.index(vg.name) for vg in body.vertex_groups if vg.name in names}
    for v in body.data.vertices:
        for g in v.groups:
            if g.group in gi:
                W[v.index, gi[g.group]] = g.weight
    dom = np.array(names)[W.argmax(1)]; nox.dom = dom; nox.P = P
    # --- одяг (оболонки з тіла: однакові ваги → рухається разом)
    N = np.array([v.normal[:] for v in body.data.vertices])
    import bmesh

    def shell(name, mask_v, offset, mat, cuts=(), subd=1, thick=0.002):
        keep = [p for p in body.data.polygons if all(mask_v[i] for i in p.vertices)]
        ob = body.copy(); ob.data = body.data.copy(); ob.name = name
        bpy.context.scene.collection.objects.link(ob)
        me = ob.data
        off = np.broadcast_to(np.asarray(offset, float), (len(P),))
        co = P + N * off[:, None]
        me.vertices.foreach_set("co", co.ravel())
        bm = bmesh.new(); bm.from_mesh(me)
        kset = {p.index for p in keep}
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in kset], context="FACES")
        for c, n, region in cuts:
            fs = [f for f in bm.faces if region(np.array(f.calc_center_median()))]
            if not fs:
                continue
            geom = list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(c), plane_no=Vector(n).normalized(), clear_outer=True)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(me); bm.free()
        me.materials.clear(); me.materials.append(mat)
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        if thick > 0:
            s = ob.modifiers.new("solid", "SOLIDIFY"); s.thickness = thick; s.offset = 1
            ob.modifiers.move(len(ob.modifiers) - 1, 0)
        if subd:
            sd = ob.modifiers.new("sub", "SUBSURF"); sd.levels = 1; sd.render_levels = subd
        return ob
    z = P[:, 2]
    belt = J["pelvis"][2] + 0.035
    chin_z = mouth[2] - 0.062
    upper = np.isin(dom, ["spine", "chest", "clavicle.L", "clavicle.R", "upperarm.L", "upperarm.R",
                          "forearm.L", "forearm.R"]) | ((dom == "hips") & (z > belt))
    neckm = np.isin(dom, ["neck", "head"]) & (z < chin_z + 0.01) & (z > J["neck"][2] - 0.08)
    # хвилі волосся: шар зі скальпа
    scalp = (z > hl - 0.012) & (z > el[2] - 0.1) & np.isin(dom, ["head", "neck"])
    nox.hair = shell("Nox_Hair", scalp, hthick, _hair_mat(el[2] - 0.03), subd=2, thick=0.0)
    hands = {s_: J[f"{s_}-hand"] for s_ in "lr"}
    elb = {s_: J[f"{s_}-elbow"] for s_ in "lr"}
    def wrist_cut(s_, back, keep_hand=False):
        u = elb[s_] - hands[s_]; u /= np.linalg.norm(u)
        c = hands[s_] + u * back
        return (c, (u if keep_hand else -u), lambda p, h=hands[s_], u=u: np.linalg.norm(p - h) < 0.26 and np.dot(p - h, u) < 0.12)
    collar_c = (0, J["neck"][1], chin_z + 0.004)
    neck_region = lambda p: p[2] > J["neck"][2] - 0.07 and abs(p[0]) < 0.11
    tn_cuts = [(collar_c, (0, -0.15, 1), neck_region), wrist_cut("l", 0.012), wrist_cut("r", 0.012)]
    collar = neckm.astype(float) * _smooth(z, J["neck"][2] - 0.06, J["neck"][2] - 0.02)
    nox.turtleneck = shell("Nox_Turtleneck", upper | neckm, 0.0035 + 0.009 * collar,
                           _fabric("NoxKnit", (0.006, 0.006, 0.007, 1), 0.78, rib=True, strength=0.3, sheen=0.0),
                           cuts=tn_cuts, thick=0.0025)
    legs = np.isin(dom, ["thigh.L", "thigh.R", "shin.L", "shin.R", "foot.L", "foot.R"]) | ((dom == "hips") & (z <= belt + 0.01))
    ank = J["l-ankle"][2]
    nox.pants = shell("Nox_Pants", legs, 0.011, _fabric("NoxPants", (0.025, 0.025, 0.03, 1), 0.7, strength=0.15),
                      cuts=[((0, 0, ank + 0.02), (0, 0, -1), lambda p: True)])
    shoe = _fabric("NoxShoe", (0.008, 0.008, 0.009, 1), 0.25, strength=0.02, sheen=0)
    nox.shoes = []
    for S in "LR":
        fm = (np.isin(dom, [f"foot.{S}"]) | ((dom == f"shin.{S}") & (z < ank + 0.05))) & (z < ank + 0.05)
        pts = P[fm] + N[fm] * 0.008
        me = bpy.data.meshes.new(f"Nox_Shoe_{S}"); bm = bmesh.new()
        for p_ in pts:
            bm.verts.new(p_)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(me); bm.free(); me.shade_smooth()
        so = bpy.data.objects.new(f"Nox_Shoe_{S}", me); bpy.context.scene.collection.objects.link(so)
        so.data.materials.append(shoe)
        rm = so.modifiers.new("rm", "REMESH"); rm.mode = "SMOOTH"; rm.octree_depth = 6
        sm_ = so.modifiers.new("sm", "SMOOTH"); sm_.factor = 0.8; sm_.iterations = 6
        sd = so.modifiers.new("sub", "SUBSURF"); sd.levels = 1; sd.render_levels = 1
        so["bone"] = f"foot.{S}"
        nox.shoes.append(so)
    if gloves:
        gm = bpy.data.materials.new("NoxGlove"); gb = gm.node_tree.nodes["Principled BSDF"]
        gb.inputs["Base Color"].default_value = (0.008, 0.008, 0.01, 1); gb.inputs["Roughness"].default_value = 0.2
        gb.inputs["Coat Weight"].default_value = 0.4
        near = np.minimum(np.linalg.norm(P - hands["l"], axis=1), np.linalg.norm(P - hands["r"], axis=1))
        gmask = near < 0.25
        nox.gloves_ob = shell("Nox_Gloves", gmask, 0.0014, gm,
                              cuts=[wrist_cut("l", 0.065, keep_hand=True), wrist_cut("r", 0.065, keep_hand=True)])
    if coat:
        coatm = _fabric("NoxCoat", (0.62, 0.635, 0.65, 1), 0.66, scale=700, strength=0.14, sheen=0.1)
        fy = J["spine-1"][1] - 0.02
        z0, z1 = belt + 0.12, J["neck"][2] - 0.005
        cuts = [wrist_cut("l", 0.03), wrist_cut("r", 0.03)]
        for sg in (1, -1):
            x0, x1 = 0.012 * sg, 0.07 * sg
            n = (-(z1 - z0) * sg, 0, abs(x1 - x0))
            cuts.append(((x0, 0, z0), n, lambda p, sg=sg: p[1] < fy and p[0] * sg > -0.003 and p[2] > z0 - 0.01))
            cuts.append(((x0, 0, 0), (-sg, 0, 0), lambda p, sg=sg: p[1] < fy and p[0] * sg > -0.003 and p[2] <= z0 + 0.01))
        # комір: зріз навколо шиї
        cuts.append(((0, J["neck"][1], J["neck"][2] + 0.005), (0, -0.2, 1), lambda p: p[2] > J["neck"][2] - 0.08))
        cm = upper & (z < J["neck"][2] + 0.04)
        arms = np.isin(dom, ["forearm.L", "forearm.R", "upperarm.L", "upperarm.R", "hand.L", "hand.R"])
        nox.coat = shell("Nox_Coat", cm, 0.013 + 0.004 * arms, coatm, cuts=cuts, thick=0.003)
        # поли халата: helper-skirt від стегон до колін, розкритий спереду
        knee_z = J["l-knee"][2] - 0.04
        top_z = belt + 0.13
        zs = np.linspace(top_z, knee_z, 16)
        nseg = 72
        lowb = np.isin(dom, ["hips", "spine", "chest", "thigh.L", "thigh.R"]) & (np.abs(P[:, 0]) < 0.22)
        rows = []
        for i, zz in enumerate(zs):
            t = i / (len(zs) - 1)
            sel = lowb & (np.abs(z - zz) < 0.015)
            pts = P[sel] if sel.sum() > 8 else pts
            rx = np.abs(pts[:, 0]).max() + 0.028 + 0.05 * t
            yf, yb = pts[:, 1].min() - 0.03 - 0.015 * t, pts[:, 1].max() + 0.03 + 0.02 * t
            cy, ry = (yf + yb) / 2, (yb - yf) / 2
            gap = 0.016 / rx + 0.22 * t * t          # напіврозхил спереду (рад)
            ang = np.linspace(-math.pi / 2 + gap, 3 * math.pi / 2 - gap, nseg)
            ring = np.stack([rx * np.cos(ang), cy + ry * np.sin(ang), np.full(nseg, zz)], 1)
            # суперелiпс: трохи «квадратніший» силует
            ring[:, 0] = np.sign(ring[:, 0]) * np.abs(np.cos(ang)) ** 0.8 * rx
            rows.append(ring)
        sv = np.concatenate(rows)
        sfaces = [[r * nseg + j, r * nseg + j + 1, (r + 1) * nseg + j + 1, (r + 1) * nseg + j]
                  for r in range(len(zs) - 1) for j in range(nseg - 1)]
        sme = bpy.data.meshes.new("Nox_CoatSkirt"); sme.from_pydata(sv.tolist(), [], sfaces); sme.update(); sme.shade_smooth()
        skirt = bpy.data.objects.new("Nox_CoatSkirt", sme); bpy.context.scene.collection.objects.link(skirt)
        skirt.data.materials.append(coatm)
        s = skirt.modifiers.new("solid", "SOLIDIFY"); s.thickness = 0.003
        sd = skirt.modifiers.new("sub", "SUBSURF"); sd.levels = 1; sd.render_levels = 2
        nox.skirt = skirt
        # бейдж «DR. NOX» на нагрудній кишені
        bpy.ops.object.text_add(location=(J["l-clavicle"][0] * 0.0, 0, 0))
        tx = bpy.context.object; tx.name = "Nox_Badge"; tx.data.body = "DR. NOX"; tx.data.size = 0.016
        tx.data.align_x = "CENTER"; tx.data.extrude = 0.0004
        bm_ = bpy.data.materials.new("NoxBadge"); bb = bm_.node_tree.nodes["Principled BSDF"]
        bb.inputs["Base Color"].default_value = (0.02, 0.02, 0.025, 1); bb.inputs["Roughness"].default_value = 0.4
        tx.data.materials.append(bm_)
        # розташувати на лівих грудях (лівих для персонажа = +x)
        side = 1 if J["l-clavicle"][0] > 0 else -1
        bx = 0.085 * side; bz = J["spine-1"][2] + 0.065
        cvs = [i for i in range(len(P)) if cm[i] and abs(P[i, 0] - bx) < 0.02 and abs(z[i] - bz) < 0.02]
        by = (P[cvs, 1] + N[cvs, 1] * 0.0145).min() - 0.003 if cvs else J["spine-1"][1] - 0.1
        tx.location = (bx, by, bz); tx.rotation_euler = (math.radians(90), 0, 0)
        nox.badge = tx
    # --- прив'язка допоміжних об'єктів
    bpy.context.view_layer.update()
    for ob in [nox.teeth] + nox.eyes + nox.shoes + ([nox.badge] if coat else []):
        bone = "chest" if ob is getattr(nox, "badge", None) else ob.get("bone", "head")
        mw = ob.matrix_world.copy(); ob.parent = rig; ob.parent_type = "BONE"; ob.parent_bone = bone
        ob.matrix_world = mw
    if coat:
        vg = skirt.vertex_groups.new(name="hips"); vg.add(list(range(len(skirt.data.vertices))), 1.0, "REPLACE")
        am = skirt.modifiers.new("arm", "ARMATURE"); am.object = rig
        skirt.parent = rig
    for ob in [body] + [o for o in (getattr(nox, a, None) for a in ("turtleneck", "pants", "gloves_ob", "coat", "hair")) if o]:
        if ob is not body:
            ob.parent = rig
            if not any(m.type == "ARMATURE" for m in ob.modifiers):
                am = ob.modifiers.new("arm", "ARMATURE"); am.object = rig
        # Armature має бути до solidify/subsurf
        for i, m in enumerate(list(ob.modifiers)):
            if m.type == "ARMATURE":
                bpy.context.view_layer.objects.active = ob
                bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    sb = body.modifiers.new("sub", "SUBSURF"); sb.levels = 1; sb.render_levels = 2
    # --- шейп-кеї виразів на тілі
    body.shape_key_add(name="Basis")
    nox.keys = {}
    units = {}
    for ex in EXPRESSIONS.values():
        units.update({u: 1 for u in ex})
    for u in units:
        rel = f"expression/units/caucasian/{u}.target"
        if not os.path.exists(os.path.join(MH, "targets", rel)):
            continue
        ix, d = _target(rel)
        Vk = V.copy(); Vk[ix] += d
        Bk = xf(Vk)
        k = body.shape_key_add(name=u, from_mix=False); k.value = 0.0
        k.data.foreach_set("co", Bk[bidx].ravel())
        nox.keys[u] = k
    rig.location = location
    pose(nox, "stand")
    return nox


def expression(nox, name, w=1.0, frame=None):
    ex = EXPRESSIONS[name]
    for u, k in nox.keys.items():
        k.value = ex.get(u, 0) * w
        if frame is not None:
            k.keyframe_insert("value", frame=frame)


def blend_expr(nox, weights, frame=None):
    tot = {}
    for name, w in weights.items():
        for u, v in EXPRESSIONS[name].items():
            tot[u] = tot.get(u, 0) + v * w
    for u, k in nox.keys.items():
        k.value = min(1.0, tot.get(u, 0))
        if frame is not None:
            k.keyframe_insert("value", frame=frame)


# пози: світовий напрям кожної кістки (x — його ліва рука +X, -Y — вперед, Z — вгору)
POSES = {
    "stand": {"upperarm.L": (0.16, 0.02, -1), "forearm.L": (0.06, -0.12, -1), "hand.L": (0.02, -0.1, -1),
              "upperarm.R": (-0.16, 0.02, -1), "forearm.R": (-0.06, -0.12, -1), "hand.R": (-0.02, -0.1, -1)},
    # робоча поза: права рука тримає пробірку на рівні обличчя, ліва — планшет біля пояса
    "lab": {"upperarm.R": (-0.30, -0.30, -0.9), "forearm.R": (0.30, -0.55, 0.78), "hand.R": (0.15, -0.35, 0.9),
            "upperarm.L": (0.30, -0.12, -0.95), "forearm.L": (-0.45, -0.88, 0.05), "hand.L": (-0.6, -0.8, 0.0),
            "head": (0.03, -0.12, 1), "neck": (0.0, -0.05, 1)},
    # пояснює в камеру: ліва рука розкрита жестом
    "explain": {"upperarm.R": (-0.16, 0.02, -1), "forearm.R": (-0.06, -0.12, -1), "hand.R": (-0.02, -0.1, -1),
                "upperarm.L": (0.35, -0.2, -0.9), "forearm.L": (0.15, -0.85, 0.5), "hand.L": (0.25, -0.7, 0.65),
                "head": (-0.04, -0.06, 1)},
    "hands_behind": {"upperarm.L": (0.12, 0.30, -0.95), "forearm.L": (-0.55, 0.45, -0.7), "hand.L": (-0.7, 0.3, -0.6),
                     "upperarm.R": (-0.12, 0.30, -0.95), "forearm.R": (0.55, 0.45, -0.7), "hand.R": (0.7, 0.3, -0.6)},
}
ORDER = ["hips", "spine", "chest", "neck", "head"] + [f"{b}.{s}" for s in "LR" for b in ("clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot")]


def aim(nox, bone, d):
    """Повернути кістку так, щоб її вісь Y дивилась у світовий напрям d (з урахуванням батьків)."""
    pb = nox.rig.pose.bones[bone]
    bpy.context.view_layer.update()
    M = pb.matrix.copy()
    cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = cur.rotation_difference(Vector(d).normalized())
    R = q.to_matrix().to_4x4()
    loc = M.translation.copy()
    M2 = R @ M; M2.translation = loc
    pb.matrix = M2


def pose(nox, name, frame=None, **over):
    p = dict(POSES.get(name, {})); p.update(over)
    for pb in nox.rig.pose.bones:
        pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)
    for b in ORDER:
        if b in p:
            aim(nox, b, p[b])
    bpy.context.view_layer.update()
    if frame is not None:
        for pb in nox.rig.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=frame)


def _rot(nox, bone, xyz):
    aim(nox, bone, xyz)
