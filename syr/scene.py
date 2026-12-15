"""«What happens if you eat 500 g of cheese every day for 30 days?» — 3D (bpy, Cycles), 9:16, 30 fps.

    ~/bpy-venv/bin/python syr/scene.py -- --still 30,200 syr/out/stills
    ~/bpy-venv/bin/python syr/scene.py -- --render 0 2009 syr/out/frames
Набори стоять далеко один від одного вздовж X; кожен кадр — своя камера (маркери таймлайну).
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector, Quaternion, noise

FPS = 30
RES = (540, 960)
R = random.Random(11)
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"

# (назва, перший кадр, кадр після останнього)
SHOTS = [("s01_pile", 0, 48), ("s02_hand", 48, 96), ("s03_holo", 96, 150), ("s04_dive", 150, 246),
         ("s05_stomach", 246, 330), ("s06_protein", 330, 417), ("s07_salt", 417, 495), ("s08_scale", 495, 558),
         ("s09_bloat", 558, 645), ("s10_gut", 645, 726), ("s11_gut_push", 726, 789), ("s12_plates", 789, 870),
         ("s13_kcal", 870, 960), ("s14_fat", 960, 1083), ("s15_vessel", 1083, 1170), ("s16_pressure", 1170, 1269),
         ("s17_mirror", 1269, 1383), ("s18_reveal", 1383, 1455), ("s19_three", 1455, 1569), ("s20_orbit", 1569, 1707),
         ("s21_two", 1707, 1785), ("s22_cottage", 1785, 1860), ("s23_cheddar", 1860, 1935), ("s24_both", 1935, 2010)]
SH = {n: (a, b) for n, a, b in SHOTS}

# центри наборів
KITCHEN = Vector((0, 0, 0))
LAB = Vector((100, 0, 0))        # голограма тіла (s03, s04, s09, s13)
STOM = Vector((200, 0, 0))       # шлунок зсередини
MOL = Vector((300, 0, 0))        # молекули
GUT = Vector((400, 0, 0))        # кишечник крупно
CELL = Vector((500, 0, 0))       # жирові клітини
VES = Vector((600, 0, 0))        # судина
MIRROR = Vector((700, 0, 0))
THREE = Vector((800, 0, 0))
STUDIO = Vector((900, 0, 0))


# ---------------- утиліти ----------------
def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def node_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]


def pbsdf(name, color, rough=0.5, sss=0.0, sss_r=(1.0, 0.4, 0.25), sss_s=0.02, coat=0.0, bump=0.0, bump_scale=30.0,
          emit=None, emit_k=0.0, trans=0.0, metal=0.0, noise_mix=0.0, color2=None, noise_scale=8.0, ior=1.45):
    m, nt, b = node_mat(name)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["IOR"].default_value = ior
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = sss_r
        b.inputs["Subsurface Scale"].default_value = sss_s
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if trans:
        b.inputs["Transmission Weight"].default_value = trans
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if noise_mix:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Detail"].default_value = 5
        nt.links.new(tc.outputs["Object"], tex.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        c2 = color2 or tuple(c * (1 - noise_mix) for c in color)
        ramp.color_ramp.elements[0].color = (*c2, 1)
        ramp.color_ramp.elements[1].color = (*color, 1)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        if sss:
            nt.links.new(ramp.outputs["Color"], b.inputs["Subsurface Radius"]) if False else None
    else:
        b.inputs["Base Color"].default_value = (*color, 1)
    if bump:
        tex2 = nt.nodes.new("ShaderNodeTexNoise")
        tex2.inputs["Scale"].default_value = bump_scale
        tex2.inputs["Detail"].default_value = 8
        nt.links.new(tc.outputs["Object"], tex2.inputs["Vector"])
        bn = nt.nodes.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        nt.links.new(tex2.outputs["Fac"], bn.inputs["Height"])
        nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_k
    return m


def emit_mat(name, color, k):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = k
    nt.links.new(e.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


def holo_mat(name, color, k=2.0, core=0.04):
    """Медична голограма: світиться край (Fresnel), всередині майже прозоро."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    out = nt.nodes["Material Output"]
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.2
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (core, core, core, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = k
    add = nt.nodes.new("ShaderNodeAddShader")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    # тонкі горизонтальні «скан-лінії»
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 60
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    ramp2 = nt.nodes.new("ShaderNodeValToRGB")
    ramp2.color_ramp.elements[0].position = 0.9
    ramp2.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp2.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(wave.outputs["Fac"], ramp2.inputs["Fac"])
    em2 = nt.nodes.new("ShaderNodeEmission")
    em2.inputs["Color"].default_value = (*color, 1)
    em2.inputs["Strength"].default_value = 0.06
    mix2 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ramp2.outputs["Color"], mix2.inputs["Fac"])
    nt.links.new(mix.outputs[0], mix2.inputs[1])
    nt.links.new(em2.outputs[0], add.inputs[0])
    nt.links.new(mix.outputs[0], add.inputs[1])
    nt.links.new(ramp2.outputs["Color"], mix2.inputs["Fac"])
    mix3 = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ramp2.outputs["Color"], mix3.inputs["Fac"])
    nt.links.new(mix.outputs[0], mix3.inputs[1])
    nt.links.new(add.outputs[0], mix3.inputs[2])
    nt.links.new(mix3.outputs[0], out.inputs["Surface"])
    return m


def skin_to_holo_mat(name, skin, holo):
    """Тіло перед дзеркалом: непрозора шкіра → голограма (Fac анімується)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    out = nt.nodes["Material Output"]
    g1 = nt.nodes.new("ShaderNodeGroup") if False else None
    # копіюємо дерево голограми як групу: простіше — Mix з двох матеріальних гілок через групи
    grp = bpy.data.node_groups.new(name + "_holo", "ShaderNodeTree")
    grp.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    gout = grp.nodes.new("NodeGroupOutput")
    src = holo.node_tree
    remap = {}
    for n in src.nodes:
        if n.type == "OUTPUT_MATERIAL":
            continue
        nn = grp.nodes.new(n.bl_idname)
        for attr in ("wave_type", "bands_direction"):
            if hasattr(n, attr):
                setattr(nn, attr, getattr(n, attr))
        for i, s in enumerate(n.inputs):
            if hasattr(s, "default_value"):
                try:
                    nn.inputs[i].default_value = s.default_value
                except Exception:
                    pass
        if n.type == "VALTORGB":
            for j, el in enumerate(n.color_ramp.elements):
                if j >= len(nn.color_ramp.elements):
                    nn.color_ramp.elements.new(el.position)
                nn.color_ramp.elements[j].position = el.position
                nn.color_ramp.elements[j].color = el.color
        remap[n.name] = nn
    for l in src.links:
        if l.to_node.type == "OUTPUT_MATERIAL":
            grp.links.new(remap[l.from_node.name].outputs[l.from_socket.identifier], gout.inputs[0])
            continue
        fs = [s for s in remap[l.from_node.name].outputs if s.identifier == l.from_socket.identifier][0]
        ts = [s for s in remap[l.to_node.name].inputs if s.identifier == l.to_socket.identifier][0]
        grp.links.new(fs, ts)
    gnode = nt.nodes.new("ShaderNodeGroup")
    gnode.node_tree = grp
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*skin, 1)
    b.inputs["Roughness"].default_value = 0.45
    b.inputs["Subsurface Weight"].default_value = 0.35
    b.inputs["Subsurface Scale"].default_value = 0.02
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.name = "reveal"
    mix.inputs["Fac"].default_value = 0.0
    nt.links.new(b.outputs[0], mix.inputs[1])
    nt.links.new(gnode.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def obj_add(fn, name, m=None, **kw):
    fn(**kw)
    o = bpy.context.active_object
    o.name = name
    if m:
        o.data.materials.append(m)
    return o


def box(name, loc, size, m, bevel=0.0):
    o = obj_add(bpy.ops.mesh.primitive_cube_add, name, m, size=1, location=loc)
    o.scale = size
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 3
    return o


def sphere(name, loc, r, m, sub=3, smooth=True):
    o = obj_add(bpy.ops.mesh.primitive_ico_sphere_add, name, m, subdivisions=sub, radius=r, location=loc)
    if smooth:
        bpy.ops.object.shade_smooth()
    return o


def uvs(name, loc, r, m, seg=32, rings=16):
    o = obj_add(bpy.ops.mesh.primitive_uv_sphere_add, name, m, segments=seg, ring_count=rings, radius=r, location=loc)
    bpy.ops.object.shade_smooth()
    return o


def cyl(name, loc, r, depth, m, rot=(0, 0, 0), verts=48, smooth=True):
    o = obj_add(bpy.ops.mesh.primitive_cylinder_add, name, m, vertices=verts, radius=r, depth=depth, location=loc,
                rotation=rot)
    if smooth:
        bpy.ops.object.shade_smooth()
    return o


def light(kind, name, loc, energy, color=(1, 1, 1), size=0.3, target=None, spot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy, ld.color = energy, color
    if kind == "AREA":
        ld.size = size
    elif kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = size
    if kind == "SPOT" and spot:
        ld.spot_size, ld.spot_blend = spot
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    if target is not None:
        d = Vector(target) - Vector(loc)
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def curve_tube(name, pts, radii, m, bevel=1.0, res=4, cyclic=False, origin=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = bevel
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    cu.resolution_u = 12
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    org = Vector(origin) if origin is not None else Vector((0, 0, 0))
    for bp, p, r in zip(sp.bezier_points, pts, radii):
        bp.co = Vector(p) - org
        bp.radius = r
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    sp.use_cyclic_u = cyclic
    o = link(bpy.data.objects.new(name, cu))
    o.location = org
    o.data.materials.append(m)
    return o


def text3d(name, body, loc, size, m, rot=(math.pi / 2, 0, 0), extrude=0.0, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    o = link(bpy.data.objects.new(name, cu))
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(m)
    return o


def metaball_mesh(name, elements, m, res=0.012, loc=(0, 0, 0), threshold=0.6):
    """elements: [("ball", c, r) | ("caps", a, b, r) | ("ell", c, r, (sx, sy, sz))] → гладкий меш."""
    mb = bpy.data.metaballs.new(name + "_mb")
    mb.resolution = mb.render_resolution = res
    mb.threshold = threshold
    for e in elements:
        el = mb.elements.new()
        el.stiffness = 2.0
        if e[0] == "ball":
            el.type, el.co, el.radius = "BALL", e[1], e[2]
        elif e[0] == "ell":
            el.type, el.co, el.radius = "ELLIPSOID", e[1], e[2]
            el.size_x, el.size_y, el.size_z = e[3]
        else:
            a, b = Vector(e[1]), Vector(e[2])
            d = b - a
            el.type, el.co, el.radius = "CAPSULE", (a + b) / 2, e[3]
            el.size_x = d.length / 2
            el.rotation = Vector((1, 0, 0)).rotation_difference(d.normalized())
    tmp = link(bpy.data.objects.new(name + "_tmp", mb))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.metaballs.remove(mb)
    me.name = name
    o = link(bpy.data.objects.new(name, me))
    for p in me.polygons:
        p.use_smooth = True
    o.location = loc
    if m:
        me.materials.append(m)
    return o


def key(o, path, frame, value=None, index=-1):
    if value is not None:
        setattr(o, path, value)
    o.keyframe_insert(path, frame=frame, index=index)


def vis(o, show_from, hide_from=None):
    o.hide_render = True
    o.keyframe_insert("hide_render", frame=0)
    if show_from is not None:
        o.hide_render = False
        o.keyframe_insert("hide_render", frame=show_from)
    if hide_from is not None:
        o.hide_render = True
        o.keyframe_insert("hide_render", frame=hide_from)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---------------- люди й органи ----------------
def body_elements(fat=0.0):
    f = 1.0 + fat
    E = [("ell", (0, 0.005, 1.60), 0.15, (0.78, 0.88, 1.0)),
         ("caps", (0, 0, 1.42), (0, 0, 1.52), 0.075),
         ("ell", (0, 0, 1.28), 0.26 * f, (1.0, 0.6, 0.9)),
         ("ell", (0, 0, 1.06), 0.21 * f, (0.95, 0.66, 1.0)),
         ("ell", (0, 0.005, 0.92), 0.22 * f, (1.0, 0.68, 0.62)),
         ("caps", (-0.17, 0, 1.39), (0.17, 0, 1.39), 0.085)]
    for s in (-1, 1):
        E += [("caps", (0.205 * s, 0, 1.37), (0.25 * s, 0.01, 1.11), 0.062 * f),
              ("caps", (0.25 * s, 0.01, 1.11), (0.275 * s, -0.03, 0.88), 0.05),
              ("ell", (0.28 * s, -0.035, 0.81), 0.06, (0.45, 0.8, 1.3)),
              ("caps", (0.095 * s, 0, 0.86), (0.1 * s, 0.005, 0.5), 0.105 * f),
              ("caps", (0.1 * s, 0.005, 0.5), (0.1 * s, 0.02, 0.1), 0.07),
              ("caps", (0.1 * s, 0.015, 0.05), (0.11 * s, -0.12, 0.035), 0.05)]
    return E


def make_body(name, loc, m, belly_key=False, fat_key=False, res=0.012):
    o = metaball_mesh(name, body_elements(), m, res=res, loc=loc)
    if belly_key or fat_key:
        me = o.data
        o.shape_key_add(name="Basis")
        # нормалі для «набору ваги»
        normals = [v.normal.copy() for v in me.vertices]
        if belly_key:
            sk = o.shape_key_add(name="belly")
            for i, v in enumerate(me.vertices):
                c = v.co
                if c.y < 0.02:
                    w = math.exp(-((c.z - 1.0) / 0.1) ** 2) * math.exp(-(c.x / 0.15) ** 2)
                    sk.data[i].co = c + Vector((0, -0.075 * w, -0.01 * w))
        if fat_key:
            sk = o.shape_key_add(name="fat")
            for i, v in enumerate(me.vertices):
                c = v.co
                torso = math.exp(-((c.z - 1.02) / 0.22) ** 2)
                limbs = 0.35 if 0.4 < c.z < 1.4 else 0.1
                belly = math.exp(-((c.z - 1.0) / 0.1) ** 2) * (1 if c.y < 0 else 0.3)
                sk.data[i].co = c + normals[i] * (0.03 * torso + 0.012 * limbs + 0.04 * belly)
    return o


def organs(base, M, scale=1.0, prefix="o"):
    """Органи всередині голограми: шлунок, тонка й товста кишка, серце, аорта. Повертає dict."""
    b = Vector(base)

    def P(x, y, z):
        return b + Vector((x, y, z)) * scale
    out = {}
    st_pts = [P(0.01, 0.01, 1.42), P(0.03, 0.0, 1.27), P(0.075, -0.005, 1.2), P(0.075, -0.01, 1.12),
              P(0.035, -0.015, 1.07), P(-0.02, -0.015, 1.08), P(-0.045, -0.01, 1.1)]
    st_r = [0.012, 0.016, 0.055, 0.058, 0.045, 0.025, 0.018]
    out["stomach"] = curve_tube(prefix + "_stomach", st_pts, [r * scale for r in st_r], M["organ_st"], bevel=1.0)
    # тонка кишка: змійка в черевній порожнині
    pts, rr = [P(-0.045, -0.01, 1.1), P(-0.07, -0.02, 1.04)], [0.016, 0.016]
    rows = 6
    for i in range(rows):
        z = 1.0 - i * 0.022
        xs = (-0.08, 0.08) if i % 2 == 0 else (0.08, -0.08)
        for k in range(5):
            x = xs[0] + (xs[1] - xs[0]) * k / 4
            pts.append(P(x, -0.03 + 0.015 * math.sin(k * 1.7 + i), z + 0.008 * math.sin(k * 2.3 + i)))
            rr.append(0.014)
    out["small"] = curve_tube(prefix + "_small", pts, [r * scale for r in rr], M["organ_si"])
    # товста кишка: рамка з «гаустрами»
    frame = [(-0.115, 0.0, 0.86), (-0.12, 0.0, 0.95), (-0.12, 0.0, 1.04), (-0.06, -0.005, 1.055), (0.0, -0.01, 1.05),
             (0.06, -0.005, 1.055), (0.12, 0.0, 1.04), (0.12, 0.0, 0.95), (0.11, 0.0, 0.87), (0.05, 0.01, 0.84)]
    fp, fr = [], []
    for i in range(len(frame) - 1):
        a, c = Vector(frame[i]), Vector(frame[i + 1])
        for k in range(3):
            t = k / 3
            fp.append(P(*(a + (c - a) * t)))
            fr.append((0.026 if k % 3 != 1 else 0.021) * scale)
    fp.append(P(*frame[-1]))
    fr.append(0.02 * scale)
    out["large"] = curve_tube(prefix + "_large", fp, fr, M["organ_li"])
    out["heart"] = metaball_mesh(prefix + "_heart", [("ell", (0.0, 0, 0), 0.07, (0.9, 0.8, 1.1)),
                                                    ("ball", (0.02, -0.01, -0.035), 0.05)],
                                 M["heart"], res=0.008, loc=P(0.025, -0.015, 1.31))
    out["heart"].scale = (scale,) * 3
    out["aorta"] = curve_tube(prefix + "_aorta", [P(0.02, -0.01, 1.34), P(0.0, 0.02, 1.39), P(-0.015, 0.04, 1.33),
                                                  P(-0.01, 0.045, 1.15), P(-0.005, 0.045, 0.92)],
                              [0.012 * scale] * 5, M["vessel_out"])
    return out


def hand(name, m, loc=(0, 0, 0)):
    """Рука долонею донизу, пальці вздовж +X, трохи зігнуті (хапає)."""
    E = [("ell", (0, 0, 0), 0.068, (1.0, 0.9, 0.42)), ("caps", (-0.05, 0, 0.006), (-0.34, 0.0, 0.06), 0.048)]
    for y, L, bend in ((-0.033, 1.0, 0.32), (-0.011, 1.08, 0.36), (0.012, 1.02, 0.4), (0.033, 0.84, 0.45)):
        p = Vector((0.05, y, 0.0))
        ang = -0.05
        for seg in (0.042, 0.027, 0.021):
            ang += bend
            d = Vector((math.cos(ang), 0, -math.sin(ang))) * seg * L
            E.append(("caps", tuple(p), tuple(p + d), 0.0128))
            p = p + d
    p = Vector((0.005, -0.045, -0.01))
    for seg, d in ((0.042, Vector((0.6, -0.5, -0.4))), (0.032, Vector((0.85, -0.1, -0.45)))):
        q = p + d.normalized() * seg
        E.append(("caps", tuple(p), tuple(q), 0.0155))
        p = q
    return metaball_mesh(name, E, m, res=0.004, loc=loc)


def rbc(name, m, loc, r=1.0):
    """Еритроцит за формулою Еванса–Фанга (двоввігнутий диск)."""
    o = uvs(name, loc, 1.0, m, seg=32, rings=20)
    for v in o.data.vertices:
        x, y, z = v.co
        rho = min(1.0, math.hypot(x, y) / max(1e-6, math.hypot(x, y) + 0.0) if False else math.hypot(x, y))
        h = 0.5 * math.sqrt(max(0.0, 1 - rho * rho)) * (0.207 + 2.003 * rho ** 2 - 1.123 * rho ** 4)
        v.co = Vector((x, y, math.copysign(h, z)))
    o.scale = (r, r, r)
    return o


def cheese_wedge(name, loc, m, size=0.12, rot=0.0, holes=4, seed=0, h=0.07):
    """Клин сиру з дірками (булеві віднімання сфер, одразу застосовані)."""
    rr = random.Random(seed)
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=size, depth=h, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (1.0, 0.55, 1.0)
    o.rotation_euler = (0, 0, rot)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bev = o.modifiers.new("bev", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    cutters = []
    for i in range(holes):
        a = rr.uniform(0, 2 * math.pi)
        rad = rr.uniform(0.15, 0.6) * size * 0.5
        c = Vector(loc) + Vector((math.cos(a) * rad, math.sin(a) * rad * 0.5, rr.uniform(-1, 1) * h * 0.5))
        c2 = Vector(loc) + Vector((math.cos(a) * size * 0.45, math.sin(a) * size * 0.25, rr.choice((-1, 1)) * h * 0.5))
        for cc, s in ((c if i % 2 else c2, rr.uniform(0.014, 0.03) * size / 0.12),):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=s, location=cc, segments=16, ring_count=10)
            cutters.append(bpy.context.active_object)
    for cobj in cutters:
        md = o.modifiers.new("hole", "BOOLEAN")
        md.operation = "DIFFERENCE"
        md.object = cobj
        md.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)
    for cobj in cutters:
        bpy.data.objects.remove(cobj)
    o.data.materials.clear()
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.use_smooth = False
    return o


def cheese_block(name, loc, size, m, rot=0.0, bevel=0.006):
    o = box(name, loc, size, m, bevel=0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 3
    o.rotation_euler = (0, 0, rot)
    return o


# ---------------- побудова ----------------
def materials():
    M = {}
    M["emmental"] = pbsdf("emmental", (0.9, 0.6, 0.14), 0.42, sss=0.5, sss_r=(1, 0.75, 0.35), sss_s=0.01,
                          bump=0.15, bump_scale=60, noise_mix=0.08)
    M["cheddar"] = pbsdf("cheddar", (0.85, 0.3, 0.02), 0.5, sss=0.45, sss_r=(1, 0.5, 0.2), sss_s=0.01,
                         bump=0.35, bump_scale=160, noise_mix=0.18, noise_scale=40)
    M["rind"] = pbsdf("rind", (0.75, 0.45, 0.15), 0.6, bump=0.3, bump_scale=40)
    M["wax"] = pbsdf("wax", (0.6, 0.04, 0.03), 0.25, coat=0.3)
    M["cottage"] = pbsdf("cottage", (0.95, 0.93, 0.86), 0.3, sss=0.7, sss_r=(1, 0.9, 0.7), sss_s=0.008, coat=0.4,
                         bump=0.2, bump_scale=120)
    M["wood"] = pbsdf("wood", (0.32, 0.18, 0.09), 0.55, noise_mix=0.35, noise_scale=3, bump=0.1)
    M["wall"] = pbsdf("wall", (0.05, 0.05, 0.055), 0.85, bump=0.05)
    M["skin"] = pbsdf("skin", (0.78, 0.52, 0.4), 0.42, sss=0.6, sss_r=(1, 0.35, 0.2), sss_s=0.008, bump=0.08,
                      bump_scale=300)
    M["holo"] = holo_mat("holo", (0.25, 0.75, 1.0), 1.8, core=0.0)
    M["holo_orange"] = holo_mat("holo_orange", (1.0, 0.5, 0.15), 1.8, core=0.0)
    M["holo_green"] = holo_mat("holo_green", (0.35, 1.0, 0.6), 1.7, core=0.0)
    M["organ_st"] = pbsdf("organ_st", (0.85, 0.36, 0.38), 0.25, sss=0.3, coat=0.5, emit=(1.0, 0.35, 0.3), emit_k=0.8,
                          bump=0.2, bump_scale=60)
    M["organ_si"] = pbsdf("organ_si", (0.9, 0.55, 0.5), 0.25, sss=0.3, coat=0.5, emit=(1.0, 0.5, 0.4), emit_k=0.5,
                          bump=0.15)
    M["organ_li"] = pbsdf("organ_li", (0.8, 0.45, 0.42), 0.25, sss=0.3, coat=0.5, emit=(0.9, 0.4, 0.35), emit_k=0.5,
                          bump=0.15)
    M["heart"] = pbsdf("heart", (0.6, 0.06, 0.07), 0.3, sss=0.3, coat=0.5, emit=(1, 0.1, 0.1), emit_k=0.9)
    M["vessel_out"] = pbsdf("vessel_out", (0.7, 0.08, 0.08), 0.3, coat=0.4, emit=(1, 0.15, 0.1), emit_k=0.8)
    M["tissue"] = pbsdf("tissue", (0.72, 0.28, 0.3), 0.3, sss=0.35, sss_r=(1, 0.3, 0.25), sss_s=0.1, coat=0.7,
                        bump=0.6, bump_scale=8, noise_mix=0.25, noise_scale=4, color2=(0.45, 0.1, 0.14))
    M["acid"] = pbsdf("acid", (0.55, 0.6, 0.25), 0.03, trans=0.5, emit=(0.4, 0.45, 0.1), emit_k=0.25, coat=1.0)
    M["gut"] = pbsdf("gut", (0.8, 0.4, 0.4), 0.3, sss=0.35, sss_r=(1, 0.3, 0.25), sss_s=0.05, coat=0.8,
                     bump=0.7, bump_scale=30, noise_mix=0.35, noise_scale=12, color2=(0.5, 0.13, 0.18))
    M["vessel_in"] = pbsdf("vessel_in", (0.55, 0.05, 0.07), 0.25, sss=0.3, sss_r=(1, 0.2, 0.2), sss_s=0.2, coat=0.6,
                           bump=0.4, bump_scale=6, noise_mix=0.3, noise_scale=3, color2=(0.3, 0.02, 0.04))
    M["rbc"] = pbsdf("rbc", (0.75, 0.04, 0.05), 0.3, sss=0.5, sss_r=(1, 0.2, 0.15), sss_s=0.3, coat=0.4)
    M["artery"] = pbsdf("artery", (0.75, 0.2, 0.22), 0.3, sss=0.3, coat=0.6, bump=0.15, bump_scale=10,
                        emit=(0.7, 0.1, 0.1), emit_k=0.2)
    M["water"] = pbsdf("water", (0.6, 0.85, 1.0), 0.02, trans=1.0, ior=1.33, emit=(0.2, 0.5, 1.0), emit_k=0.4)
    M["fatcell"] = pbsdf("fatcell", (1.0, 0.82, 0.35), 0.15, sss=0.6, sss_r=(1, 0.85, 0.4), sss_s=0.3, coat=0.8,
                         emit=(1.0, 0.7, 0.2), emit_k=0.3)
    M["fatdrop"] = pbsdf("fatdrop", (1.0, 0.85, 0.3), 0.05, trans=0.7, emit=(1.0, 0.7, 0.15), emit_k=1.2)
    M["aa"] = [pbsdf(f"aa{i}", c, 0.25, coat=0.6, emit=c, emit_k=0.6) for i, c in
               enumerate(((0.3, 0.7, 1.0), (0.2, 0.9, 0.7), (0.9, 0.4, 1.0), (1.0, 0.6, 0.2)))]
    M["na"] = pbsdf("na", (0.55, 0.35, 1.0), 0.2, coat=0.6, emit=(0.5, 0.3, 1.0), emit_k=0.8)
    M["cl"] = pbsdf("cl", (0.3, 1.0, 0.45), 0.2, coat=0.6, emit=(0.25, 1.0, 0.4), emit_k=0.8)
    M["salt"] = pbsdf("salt", (0.95, 0.97, 1.0), 0.1, trans=0.8, ior=1.54)
    M["bokeh"] = emit_mat("bokeh", (0.4, 0.7, 1.0), 4)
    M["bokeh_w"] = emit_mat("bokeh_w", (1.0, 0.8, 0.5), 3)
    M["lcd"] = emit_mat("lcd", (0.4, 1.0, 0.5), 6)
    M["kcal"] = emit_mat("kcal", (1.0, 0.6, 0.15), 8)
    M["plate"] = pbsdf("plate", (0.92, 0.92, 0.9), 0.15, coat=0.5)
    M["steel"] = pbsdf("steel", (0.6, 0.6, 0.62), 0.25, metal=1.0)
    M["black"] = pbsdf("black", (0.02, 0.02, 0.025), 0.4)
    M["tomato"] = pbsdf("tomato", (0.8, 0.06, 0.03), 0.2, sss=0.3, coat=0.6)
    M["green"] = pbsdf("green", (0.12, 0.45, 0.08), 0.45, sss=0.3, bump=0.4, bump_scale=50)
    M["lettuce"] = pbsdf("lettuce", (0.35, 0.65, 0.15), 0.4, sss=0.4)
    M["carrot"] = pbsdf("carrot", (0.95, 0.4, 0.05), 0.35, sss=0.3, bump=0.2, bump_scale=60)
    M["apple"] = pbsdf("apple", (0.75, 0.08, 0.06), 0.25, coat=0.5, noise_mix=0.3, color2=(0.9, 0.7, 0.2))
    M["cucumber"] = pbsdf("cucumber", (0.75, 0.9, 0.55), 0.3, sss=0.5)
    M["mirror"] = pbsdf("mirror", (0.9, 0.9, 0.92), 0.02, metal=1.0)
    M["tile"] = pbsdf("tile", (0.55, 0.57, 0.6), 0.2, bump=0.05)
    M["floor"] = pbsdf("floor", (0.02, 0.03, 0.05), 0.15, metal=0.3)
    M["grid"] = emit_mat("grid", (0.15, 0.5, 1.0), 1.5)
    M["bowl"] = pbsdf("bowl", (0.85, 0.85, 0.83), 0.12, coat=0.6)
    M["cream"] = pbsdf("cream", (0.93, 0.92, 0.86), 0.12, sss=0.6, sss_r=(1, 0.9, 0.7), sss_s=0.01, coat=0.6)
    M["pedestal"] = pbsdf("pedestal", (0.05, 0.05, 0.06), 0.35)
    return M


def build_kitchen(M):
    K = KITCHEN
    box("table", K + Vector((0, 0, -0.025)), (2.4, 1.4, 0.05), M["wood"], bevel=0.01)
    box("wall", K + Vector((0, 0.9, 0.8)), (4, 0.05, 2.0), M["wall"])
    box("floor_k", K + Vector((0, 0, -0.8)), (6, 6, 0.02), M["black"])
    # вікно з холодним світлом
    light("AREA", "k_window", K + Vector((-1.2, 0.85, 0.9)), 14, (0.45, 0.6, 1.0), size=1.0, target=K)
    light("AREA", "k_key", K + Vector((0.6, -0.5, 1.0)), 9, (1.0, 0.78, 0.55), size=0.6, target=K)
    light("SPOT", "k_rim", K + Vector((-0.6, 0.7, 0.6)), 25, (1.0, 0.8, 0.55), size=0.1, target=K,
          spot=(0.9, 0.5))
    # гора сиру
    pile = []
    for i in range(26):
        a = R.uniform(0, 2 * math.pi)
        rad = R.uniform(0, 0.28) * (1 - i / 40)
        z = 0.035 + (26 - i) * 0.0 + max(0, 0.22 - rad) * 0.9 + R.uniform(-0.01, 0.01)
        z = 0.03 + (i / 26) * 0.24 * (1 - rad / 0.3)
        p = K + Vector((math.cos(a) * rad, math.sin(a) * rad * 0.8, z))
        kind = i % 3
        if kind == 0:
            o = cheese_wedge(f"pile{i}", p, M["emmental"], size=R.uniform(0.09, 0.14), rot=R.uniform(0, 6.28),
                             holes=4, seed=i)
        elif kind == 1:
            o = cheese_block(f"pile{i}", p, (R.uniform(0.1, 0.16), R.uniform(0.06, 0.09), R.uniform(0.05, 0.07)),
                             M["cheddar"], rot=R.uniform(0, 6.28))
        else:
            o = cyl(f"pile{i}", p, R.uniform(0.07, 0.1), 0.05, M["emmental"], verts=48)
            o.data.materials.append(M["rind"])
        o.rotation_euler.x = R.uniform(-0.35, 0.35)
        o.rotation_euler.y = R.uniform(-0.35, 0.35)
        pile.append(o)
    top = cheese_wedge("grab_piece", K + Vector((0.05, -0.12, 0.3)), M["emmental"], size=0.12, rot=0.3, holes=5,
                       seed=99)
    hnd = hand("hand", M["skin"])
    # кухонні ваги з бруском чеддеру (s08)
    S = K + Vector((1.8, 0, 0))
    box("scale_base", S + Vector((0, 0, 0.02)), (0.24, 0.24, 0.04), M["steel"], bevel=0.008)
    box("scale_panel", S + Vector((0, -0.125, 0.02)), (0.12, 0.012, 0.03), M["black"], bevel=0.002)
    text3d("lcd_500", "500 g", S + Vector((0, -0.132, 0.02)), 0.022, M["lcd"])
    cheese_block("scale_cheddar", S + Vector((0, 0, 0.1)), (0.16, 0.1, 0.12), M["cheddar"], rot=0.25)
    cheese_wedge("scale_wedge", S + Vector((0.2, 0.05, 0.035)), M["emmental"], size=0.11, rot=1.0, seed=5)
    box("wall2", S + Vector((0, 0.6, 0.6)), (1.5, 0.05, 1.5), M["wall"])
    light("AREA", "s_key", S + Vector((0.35, -0.45, 0.6)), 10, (1, 0.82, 0.6), size=0.4, target=S)
    light("SPOT", "s_rim", S + Vector((-0.3, 0.4, 0.4)), 20, (0.5, 0.7, 1.0), target=S, spot=(0.8, 0.5))
    # тарілки (s12)
    P = K + Vector((-1.8, 0, 0))
    for i, y in enumerate((0.17, -0.17)):
        cyl(f"plate{i}", P + Vector((0, y, 0.008)), 0.14, 0.016, M["plate"], verts=64)
    for i in range(9):
        a = i * 0.7
        p = P + Vector((math.cos(a) * 0.05 * (i % 3), 0.17 + math.sin(a) * 0.05 * (i % 3), 0.035 + 0.022 * (i // 4)))
        if i % 2:
            cheese_block(f"pc{i}", p, (0.06, 0.04, 0.03), M["cheddar"], rot=a)
        else:
            cheese_wedge(f"pc{i}", p, M["emmental"], size=0.055, rot=a, holes=2, seed=40 + i, h=0.03)
    q = P + Vector((0, -0.17, 0.03))
    for i in range(3):
        sphere(f"tom{i}", q + Vector((0.06 * math.cos(i * 2.1), 0.06 * math.sin(i * 2.1), 0.0)), 0.022,
               M["tomato"])
    for i in range(5):                                   # броколі: стебло + кулі
        c = q + Vector((-0.03 + 0.015 * i, -0.04 + 0.02 * (i % 2), 0.01))
        for k in range(5):
            sphere(f"broc{i}_{k}", c + Vector((R.uniform(-0.012, 0.012), R.uniform(-0.012, 0.012), 0.012 +
                                                R.uniform(0, 0.008))), 0.011, M["green"], sub=2)
    for i in range(4):
        o = cyl(f"carrot{i}", q + Vector((0.05, 0.03 + i * 0.012, 0.012)), 0.006, 0.08, M["carrot"],
                rot=(0, math.pi / 2, 0.3 + i * 0.1), verts=16)
    for i in range(4):
        cyl(f"cuc{i}", q + Vector((-0.07 + i * 0.022, 0.06, 0.01)), 0.016, 0.006, M["cucumber"], verts=32)
    sphere("apple", q + Vector((0.0, 0.0, 0.035)), 0.035, M["apple"], sub=4)
    box("wall3", P + Vector((0, 0.5, 0.5)), (1.5, 0.05, 1.2), M["wall"])
    light("AREA", "p_key", P + Vector((0.2, -0.3, 0.8)), 22, (1, 0.85, 0.7), size=0.5, target=P)
    light("SPOT", "p_rim", P + Vector((-0.4, 0.4, 0.3)), 14, (0.5, 0.65, 1.0), target=P, spot=(0.9, 0.5))
    return top, hnd


def lab_floor(C, M, name):
    cyl(name + "_floor", C + Vector((0, 0, -0.005)), 3.0, 0.01, M["floor"], verts=96)
    # кільця-сітка на підлозі
    for i, r in enumerate((0.35, 0.6, 0.9)):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.003, location=C + Vector((0, 0, 0.002)),
                                         major_segments=96, minor_segments=6)
        o = bpy.context.active_object
        o.name = f"{name}_ring{i}"
        o.data.materials.append(M["grid"])
    light("AREA", name + "_top", C + Vector((0, 0, 3.0)), 30, (0.4, 0.7, 1.0), size=2.0, target=C)
    # частинки-боке навколо
    for i in range(40):
        a = R.uniform(0, 2 * math.pi)
        rad = R.uniform(1.0, 2.5)
        sphere(f"{name}_bk{i}", C + Vector((math.cos(a) * rad, math.sin(a) * rad, R.uniform(0.2, 2.2))),
               R.uniform(0.006, 0.014), M["bokeh"], sub=1)


def build_lab(M):
    C = LAB
    lab_floor(C, M, "lab")
    body = make_body("holo_body", C, M["holo"], belly_key=True)
    org = organs(C, M, prefix="lab")
    # шматочки сиру, що падають стравоходом у шлунок (s04)
    bites = []
    for i in range(4):
        o = box(f"bite{i}", C + Vector((0, 0, 2)), (0.018, 0.014, 0.012), emit_mat(f"bite_m{i}", (1, 0.75, 0.2), 4))
        bites.append(o)
    # бульбашки газу в кишці (s09)
    bubbles = []
    for i in range(14):
        p = C + Vector((R.uniform(-0.09, 0.09), -0.035, R.uniform(0.88, 1.02)))
        o = sphere(f"gas{i}", p, R.uniform(0.008, 0.016), M["water"], sub=2)
        bubbles.append(o)
    # калорії навколо (s13)
    kc = []
    for i in range(5):
        a = -0.9 + i * 0.45
        o = text3d(f"kcal{i}", "+400 kcal", C + Vector(((0.3 if i % 2 else -0.3), -0.35, 0.65 + i * 0.22)), 0.085,
                   M["kcal"])
        kc.append(o)
    return body, org, bites, bubbles, kc


def build_stomach_inside(M):
    C = STOM
    # тунель-печера: циліндр, нормалі всередину, «складки» шлунка через Displace
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=96, radius=1.0, location=C)
    o = bpy.context.active_object
    o.name = "stomach_wall"
    o.scale = (1.2, 3.2, 1.1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(M["tissue"])
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    tex = bpy.data.textures.new("rugae", "STUCCI")
    tex.noise_scale = 0.35
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture = tex
    d.strength = 0.35
    tex2 = bpy.data.textures.new("rugae2", "MARBLE")
    tex2.noise_scale = 0.9
    tex2.turbulence = 4
    d2 = o.modifiers.new("disp2", "DISPLACE")
    d2.texture = tex2
    d2.strength = 0.15
    bpy.ops.object.shade_smooth()
    # шлунковий сік
    bpy.ops.mesh.primitive_plane_add(size=6, location=C + Vector((0, 0, -0.55)))
    pool = bpy.context.active_object
    pool.name = "acid"
    pool.data.materials.append(M["acid"])
    wv = pool.modifiers.new("wave", "WAVE")
    wv.height = 0.02
    wv.width = 0.4
    wv.speed = 0.02
    sb = pool.modifiers.new("sub", "SUBSURF")
    sb.levels = sb.render_levels = 4
    sb.subdivision_type = "SIMPLE"
    pool.modifiers.move(1, 0)
    l1 = light("POINT", "st_endo", C + Vector((0, -1.4, 0.1)), 40, (1.0, 0.85, 0.75), size=0.2)
    light("POINT", "st_deep", C + Vector((0, 1.8, 0.0)), 25, (1.0, 0.4, 0.3), size=0.5)
    chunks = []
    for i in range(7):
        if i % 2:
            ch = cheese_block(f"chunk{i}", C, (0.2, 0.14, 0.12), M["cheddar"], bevel=0.02)
        else:
            ch = cheese_wedge(f"chunk{i}", C, M["emmental"], size=0.18, holes=3, seed=70 + i, h=0.12)
        chunks.append(ch)
    return chunks, l1


def build_molecules(M):
    C = MOL
    light("AREA", "mol_key", C + Vector((1.5, -2, 2)), 120, (0.6, 0.8, 1.0), size=2, target=C)
    light("AREA", "mol_rim", C + Vector((-2, 2, 1)), 80, (1.0, 0.6, 0.3), size=2, target=C)
    # білковий ланцюг: спіраль із «амінокислот»
    chain = []
    n = 34
    for i in range(n):
        t = i / (n - 1)
        a = t * 5.5 * math.pi
        p = Vector((math.cos(a) * 0.35, (t - 0.5) * 3.0, math.sin(a) * 0.35))
        o = sphere(f"aa{i}", C + p, 0.12, M["aa"][i % 4], sub=3)
        chain.append((o, p))
    # жирові краплі
    drops = []
    for i in range(10):
        p = C + Vector((R.uniform(-1.3, 1.3), R.uniform(-1.5, 1.5), R.uniform(-1.6, 1.2)))
        drops.append(sphere(f"fdrop{i}", p, R.uniform(0.12, 0.28), M["fatdrop"], sub=3))
    for i in range(50):
        sphere(f"mol_bk{i}", C + Vector((R.uniform(-4, 4), R.uniform(2, 7), R.uniform(-4, 4))), R.uniform(0.02, 0.05),
               M["bokeh_w"] if i % 3 == 0 else M["bokeh"], sub=1)
    # кристалічна гратка NaCl (s07)
    S = C + Vector((0, 0, 20))
    lat = bpy.data.objects.new("lattice_root", None)
    link(lat)
    lat.location = S
    for i in range(4):
        for j in range(4):
            for k in range(4):
                p = Vector((i - 1.5, j - 1.5, k - 1.5)) * 0.42
                na = (i + j + k) % 2 == 0
                o = sphere(f"ion{i}{j}{k}", S + p, 0.13 if na else 0.19, M["na"] if na else M["cl"], sub=3)
                o.parent = lat
                o.location = p
    light("AREA", "salt_key", S + Vector((2, -3, 2)), 150, (0.8, 0.85, 1.0), size=2, target=S)
    light("AREA", "salt_rim", S + Vector((-2, 2, -1)), 90, (0.6, 0.4, 1.0), size=2, target=S)
    crystals = []
    for i in range(30):
        o = box(f"salt{i}", S + Vector((R.uniform(-2.5, 2.5), R.uniform(-1.0, 2.0), R.uniform(-3, 3))),
                (0.07, 0.07, 0.07), M["salt"], bevel=0.005)
        o.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), R.uniform(0, 3))
        crystals.append(o)
    for i in range(30):
        sphere(f"salt_bk{i}", S + Vector((R.uniform(-4, 4), R.uniform(3, 7), R.uniform(-4, 4))),
               R.uniform(0.02, 0.05), M["bokeh"], sub=1)
    return chain, drops, lat, crystals


def build_gut(M):
    C = GUT
    pts, rr = [], []
    for i in range(40):
        t = i / 39
        a = t * 4 * math.pi
        pts.append(C + Vector((math.cos(a) * 0.6 + (t - 0.5) * 0.4, math.sin(a) * 0.35 + (t - 0.5) * 2.6,
                               math.sin(a * 0.5) * 0.25)))
        rr.append(0.16)
    gut = curve_tube("gut", pts, rr, M["gut"], res=6)
    # друга петля позаду
    pts2 = [C + Vector((math.cos(i * 0.5) * 0.9 - 0.4, i * 0.12 - 1.0, -0.5 + math.sin(i * 0.7) * 0.2)) for i in
            range(24)]
    curve_tube("gut2", pts2, [0.15] * len(pts2), M["gut"], res=6)
    light("AREA", "gut_key", C + Vector((1.2, -1.8, 1.4)), 90, (1.0, 0.8, 0.7), size=1.5, target=C)
    light("AREA", "gut_rim", C + Vector((-1.5, 1.0, 0.5)), 70, (0.4, 0.6, 1.0), size=1.5, target=C)
    glow = light("POINT", "gut_glow", C + Vector((0.2, 0.0, 0.3)), 0, (1.0, 0.25, 0.15), size=0.4)
    box("gut_bg", C + Vector((0, 4, 0)), (10, 0.1, 10), M["black"])
    return gut, glow


def build_cells(M):
    C = CELL
    cells = []
    for i in range(46):
        p = Vector((R.uniform(-1.2, 1.2), R.uniform(-0.3, 1.2), R.uniform(-1.6, 1.6)))
        o = sphere(f"adipo{i}", C + p, 0.22, M["fatcell"], sub=3)
        o.scale = (R.uniform(0.8, 1.1), R.uniform(0.8, 1.1), R.uniform(0.8, 1.1))
        cells.append(o)
    light("AREA", "cell_key", C + Vector((1.5, -2.5, 1.5)), 140, (1.0, 0.85, 0.65), size=2, target=C)
    light("AREA", "cell_rim", C + Vector((-2, 2, 0)), 90, (0.4, 0.6, 1.0), size=2, target=C)
    box("cell_bg", C + Vector((0, 4, 0)), (12, 0.1, 12), M["black"])
    return cells


def build_vessel(M):
    C = VES
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1.0, depth=16, location=C, rotation=(math.pi / 2, 0, 0),
                                        end_fill_type="NOTHING")
    o = bpy.context.active_object
    o.name = "vessel_wall"
    o.data.materials.append(M["vessel_in"])
    s = o.modifiers.new("sub", "SUBSURF")
    s.levels = s.render_levels = 2
    tex = bpy.data.textures.new("ves", "CLOUDS")
    tex.noise_scale = 0.8
    d = o.modifiers.new("disp", "DISPLACE")
    d.texture = tex
    d.strength = 0.12
    bpy.ops.object.shade_smooth()
    light("POINT", "ves_l1", C + Vector((0, -5.5, 0.2)), 60, (1.0, 0.6, 0.5), size=0.3)
    light("POINT", "ves_l2", C + Vector((0, 3, 0)), 80, (1.0, 0.3, 0.25), size=0.5)
    cells = []
    for i in range(70):
        y = R.uniform(-8, 8)
        a = R.uniform(0, 2 * math.pi)
        rad = R.uniform(0, 0.7)
        c = rbc(f"rbc{i}", M["rbc"], C + Vector((math.cos(a) * rad, y, math.sin(a) * rad)), r=0.13)
        c.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), R.uniform(0, 3))
        cells.append(c)
    # зовнішній вигляд артерії (s16)
    A = C + Vector((0, 0, 30))
    art = curve_tube("artery", [A + Vector((x, 0, 0.15 * math.sin(x * 0.8))) for x in (-3, -1.5, 0, 1.5, 3)],
                     [0.32] * 5, M["artery"], res=8, origin=A)
    box("art_bg", A + Vector((0, 4, 0)), (14, 0.1, 14), M["black"])
    light("AREA", "art_key", A + Vector((1.0, -2.5, 1.8)), 110, (1.0, 0.8, 0.75), size=2, target=A)
    light("AREA", "art_rim", A + Vector((-1.5, 2, 1.2)), 90, (0.4, 0.6, 1.0), size=2, target=A)
    drops = []
    for i in range(24):
        a = R.uniform(0, 2 * math.pi)
        p = A + Vector((R.uniform(-2.5, 2.5), math.cos(a) * R.uniform(0.5, 1.0) - 0.3, math.sin(a) * R.uniform(0.5, 1.0)))
        drops.append(sphere(f"wdrop{i}", p, R.uniform(0.04, 0.08), M["water"], sub=3))
    return cells, art, drops


def build_mirror(M):
    C = MIRROR
    box("bath_wall", C + Vector((0, 1.0, 1.2)), (3, 0.05, 2.6), M["tile"])
    box("bath_floor", C + Vector((0, 0, -0.01)), (4, 4, 0.02), M["floor"])
    box("mirror_frame", C + Vector((0, 0.97, 1.35)), (0.8, 0.02, 1.2), M["black"], bevel=0.01)
    mir = box("mirror", C + Vector((0, 0.955, 1.35)), (0.74, 0.01, 1.14), M["mirror"])
    box("sink", C + Vector((0, 0.75, 0.82)), (0.6, 0.4, 0.1), M["plate"], bevel=0.03)
    vanity = light("AREA", "vanity", C + Vector((0, 0.85, 2.05)), 60, (1.0, 0.85, 0.7), size=0.8,
                   target=C + Vector((0, 0.3, 1.3)))
    light("AREA", "bath_fill", C + Vector((-1.0, -1.5, 1.6)), 25, (0.5, 0.6, 1.0), size=1, target=C + Vector((0, 0.3, 1.2)))
    skin_holo = skin_to_holo_mat("skin_holo", (0.62, 0.46, 0.38), M["holo"])
    person = make_body("person", C + Vector((0, 0.35, 0)), skin_holo)
    person.rotation_euler.z = math.pi            # обличчям до дзеркала (+Y)
    org = organs(C + Vector((0, 0.35, 0)), M, prefix="mir")
    for o in org.values():
        o.rotation_euler.z = math.pi
        # поворот навколо центру тіла
        rel = o.location - (C + Vector((0, 0.35, 0)))
        o.location = C + Vector((0, 0.35, 0)) + Vector((-rel.x, -rel.y, rel.z))
    return person, skin_holo, org


def build_three(M):
    C = THREE
    lab_floor(C, M, "three")
    bodies = []
    for i, (x, m) in enumerate(((-0.75, M["holo_orange"]), (0.0, M["holo"]), (0.75, M["holo_green"]))):
        b = make_body(f"three{i}", C + Vector((x, 0, 0)), m, fat_key=(i == 0))
        if i == 0:
            b.data.shape_keys.key_blocks["fat"].value = 1.0
        bodies.append(b)
    org = organs(C, M, prefix="thr")
    # «дискомфорт»: червоне світіння в животі середнього
    hot = light("POINT", "three_hot", C + Vector((0, -0.1, 1.0)), 0, (1.0, 0.15, 0.1), size=0.05)
    light("AREA", "three_front", C + Vector((0, -2.5, 1.6)), 40, (0.5, 0.7, 1.0), size=2, target=C + Vector((0, 0, 1)))
    return bodies, org, hot


def build_studio(M):
    C = STUDIO
    box("st_bg", C + Vector((0, 2.5, 1.0)), (8, 0.1, 6), M["black"])
    box("st_floor", C + Vector((0, 0, -0.01)), (8, 8, 0.02), M["floor"])
    for i, x in enumerate((-0.22, 0.22)):
        cyl(f"ped{i}", C + Vector((x, 0, 0.15)), 0.17, 0.3, M["pedestal"], verts=64)
    # сир кисломолочний: миска з зернами
    B = C + Vector((-0.22, 0, 0.3))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, location=B + Vector((0, 0, 0.1)), segments=64, ring_count=32)
    bowl = bpy.context.active_object
    bowl.name = "bowl"
    bowl.scale = (1, 1, 0.65)
    bpy.ops.object.shade_smooth()
    bm = bowl.modifiers.new("solid", "SOLIDIFY")
    bm.thickness = 0.01
    # обрізати верх миски: булеве віднімання
    bpy.ops.mesh.primitive_cube_add(size=1, location=B + Vector((0, 0, 0.3)))
    cut = bpy.context.active_object
    cut.scale = (0.5, 0.5, 0.3)
    bb = bowl.modifiers.new("cut", "BOOLEAN")
    bb.object = cut
    bb.operation = "DIFFERENCE"
    bb.solver = "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(bowl.evaluated_get(dg))
    old = bowl.data
    bowl.modifiers.clear()
    bowl.data = me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)
    bowl.data.materials.clear()
    bowl.data.materials.append(M["bowl"])
    cream = uvs("cream", B + Vector((0, 0, 0.13)), 0.13, M["cream"], seg=48, rings=24)
    cream.scale = (1, 1, 0.35)
    curds = []
    tex = bpy.data.textures.new("curd_n", "CLOUDS")
    tex.noise_scale = 0.01
    for i in range(320):
        a = R.uniform(0, 2 * math.pi)
        rad = math.sqrt(R.random()) * 0.12
        z = 0.13 + 0.045 * (1 - (rad / 0.13) ** 2) + R.uniform(-0.004, 0.012)
        o = sphere(f"curd{i}", B + Vector((math.cos(a) * rad, math.sin(a) * rad, z)), R.uniform(0.007, 0.012),
                   M["cottage"], sub=3)
        o.scale = (R.uniform(0.7, 1.3), R.uniform(0.7, 1.3), R.uniform(0.6, 0.9))
        o.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), R.uniform(0, 3))
        d = o.modifiers.new("lumpy", "DISPLACE")
        d.texture = tex
        d.strength = 0.004
        curds.append(o)
    # чеддер: брусок і клин
    D = C + Vector((0.22, 0, 0.3))
    cheese_block("ch_block", D + Vector((0.0, 0.02, 0.07)), (0.22, 0.13, 0.14), M["cheddar"], rot=-0.35, bevel=0.008)
    cheese_block("ch_wax", D + Vector((0.115, 0.06, 0.07)), (0.012, 0.135, 0.145), M["wax"], rot=-0.35, bevel=0.004)
    w = cheese_wedge("ch_wedge", D + Vector((-0.04, -0.11, 0.025)), M["cheddar"], size=0.07, rot=0.8, holes=0, h=0.05)
    light("AREA", "st_key", C + Vector((0.8, -1.2, 1.2)), 45, (1.0, 0.88, 0.75), size=0.6, target=C + Vector((0, 0, 0.4)))
    sweep = light("SPOT", "st_sweep", C + Vector((-1.2, 1.2, 1.2)), 200, (1.0, 0.8, 0.55), size=0.05,
                  target=C + Vector((0, 0, 0.4)), spot=(0.6, 0.4))
    light("SPOT", "st_rim2", C + Vector((1.2, 1.2, 1.0)), 140, (0.5, 0.65, 1.0), size=0.05,
          target=C + Vector((0, 0, 0.4)), spot=(0.6, 0.4))
    return sweep


# ---------------- камери ----------------
def camera(name, lens=35, dof=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24
    cd.clip_start = 0.005
    if dof:
        cd.dof.use_dof = True
        cd.dof.focus_distance = dof[0]
        cd.dof.aperture_fstop = dof[1]
    return link(bpy.data.objects.new(name, cd))


def aim(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def cam_keys(cam, f0, f1, keys, roll=0.0):
    """keys: [(t∈[0,1], loc, target)]; ключі Безьє, тож рух плавний з розгоном і гальмуванням."""
    prev = None
    for t, loc, tgt in keys:
        f = f0 + t * (f1 - 1 - f0)
        cam.location = Vector(loc)
        aim(cam, tgt)
        cam.rotation_euler.rotate_axis("Z", roll)
        e = cam.rotation_euler
        if prev is not None:                                    # без стрибків кута через ±π
            for i in range(3):
                while e[i] - prev[i] > math.pi:
                    e[i] -= 2 * math.pi
                while e[i] - prev[i] < -math.pi:
                    e[i] += 2 * math.pi
        cam.rotation_euler = e
        prev = e.copy()
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)


def cameras(sc, M):
    V = Vector
    C = {}

    def mk(name, lens, keys, dof=None, roll=0.0):
        f0, f1 = SH[name]
        c = camera("cam_" + name, lens, dof)
        cam_keys(c, f0, f1, keys, roll)
        C[name] = c
        sc.timeline_markers.new(name, frame=f0).camera = c
        return c

    K = KITCHEN
    mk("s01_pile", 40, [(0, K + V((0.55, -1.05, 0.55)), K + V((0, 0, 0.12))),
                        (1, K + V((0.35, -0.7, 0.36)), K + V((0, 0, 0.15)))], dof=(0.85, 2.8))
    mk("s02_hand", 45, [(0, K + V((0.15, -0.85, 0.42)), K + V((0.02, -0.1, 0.3))),
                        (1, K + V((0.1, -0.75, 0.5)), K + V((0.02, -0.12, 0.38)))], dof=(0.72, 3.5))
    L = LAB
    mk("s03_holo", 35, [(0, L + V((1.6, -2.6, 1.3)), L + V((0, 0, 0.95))),
                        (1, L + V((0.4, -2.4, 1.1)), L + V((0, 0, 1.0)))])
    mk("s04_dive", 35, [(0, L + V((0.2, -1.6, 1.25)), L + V((0, 0, 1.2))),
                        (0.6, L + V((0.12, -0.6, 1.22)), L + V((0.04, 0, 1.17))),
                        (1, L + V((0.07, -0.2, 1.17)), L + V((0.05, 0, 1.14)))])
    S = STOM
    mk("s05_stomach", 24, [(0, S + V((0, -2.0, 0.25)), S + V((0, 0.5, -0.2))),
                           (1, S + V((0.1, -1.2, 0.05)), S + V((0, 0.5, -0.35)))], dof=(1.4, 4))
    Mo = MOL
    mk("s06_protein", 30, [(0, Mo + V((2.6, -2.2, 0.8)), Mo + V((0, 0, 0))),
                           (1, Mo + V((1.4, -2.6, 0.3)), Mo + V((0, 0.3, 0)))], dof=(3.0, 2.0))
    Sa = MOL + V((0, 0, 20))
    mk("s07_salt", 32, [(0, Sa + V((3.4, -4.6, 2.0)), Sa), (1, Sa + V((-0.9, -5.2, 1.0)), Sa)], dof=(5.3, 3.5))
    Sc = KITCHEN + V((1.8, 0, 0))
    mk("s08_scale", 45, [(0, Sc + V((0.25, -0.75, 0.32)), Sc + V((0, 0, 0.08))),
                         (1, Sc + V((0.05, -0.62, 0.22)), Sc + V((0, 0, 0.08)))], dof=(0.65, 3.2))
    mk("s09_bloat", 40, [(0, L + V((-0.9, -0.9, 1.15)), L + V((0, 0, 1.0))),
                         (1, L + V((-1.0, -0.45, 1.05)), L + V((0, 0, 1.0)))])
    G = GUT
    mk("s10_gut", 30, [(0, G + V((1.8, -2.2, 1.0)), G), (1, G + V((0.6, -2.4, 0.5)), G + V((0, 0.3, 0)))],
       dof=(2.8, 3.0))
    mk("s11_gut_push", 30, [(0, G + V((0.3, -2.0, 0.6)), G + V((0, 0, 0))),
                            (1, G + V((0.2, -1.0, 0.3)), G + V((0, 0.1, 0)))], dof=(1.2, 2.5))
    P = KITCHEN + V((-1.8, 0, 0))
    mk("s12_plates", 32, [(0, P + V((0.05, -0.42, 0.78)), P + V((0, 0.05, 0.02))),
                          (1, P + V((-0.05, -0.5, 0.7)), P + V((0, -0.03, 0.02)))], dof=(0.85, 6))
    mk("s13_kcal", 30, [(0, L + V((0, -3.2, 1.0)), L + V((0, 0, 1.05))),
                        (1, L + V((0, -2.6, 1.2)), L + V((0, 0, 1.1)))])
    Ce = CELL
    mk("s14_fat", 30, [(0, Ce + V((1.2, -3.4, 0.6)), Ce), (1, Ce + V((0.2, -2.8, 0.2)), Ce)], dof=(2.9, 2.2))
    Ve = VES
    mk("s15_vessel", 26, [(0, Ve + V((0, -6.5, 0.1)), Ve + V((0, 0, 0))),
                          (1, Ve + V((0.15, -3.5, -0.1)), Ve + V((0, 2, 0)))], dof=(2.0, 3))
    A = VES + V((0, 0, 30))
    mk("s16_pressure", 32, [(0, A + V((-1.8, -3.8, 1.0)), A), (1, A + V((0.8, -3.2, 0.4)), A)], dof=(3.4, 4))
    Mi = MIRROR
    mk("s17_mirror", 32, [(0, Mi + V((0.55, -0.9, 1.55)), Mi + V((0, 0.9, 1.35))),
                          (1, Mi + V((0.35, -0.55, 1.5)), Mi + V((0, 0.9, 1.35)))])
    mk("s18_reveal", 35, [(0, Mi + V((0.9, -0.7, 1.3)), Mi + V((0, 0.35, 1.1))),
                          (1, Mi + V((-0.3, -0.9, 1.2)), Mi + V((0, 0.35, 1.1)))])
    T = THREE
    mk("s19_three", 30, [(0, T + V((-0.5, -5.6, 1.3)), T + V((-0.1, 0, 0.95))),
                         (1, T + V((0.5, -4.6, 1.15)), T + V((0.1, 0, 0.95)))])
    mk("s20_orbit", 32, [(0, T + V((0.0, -3.0, 1.1)), T + V((0, 0, 1.0))),
                         (0.5, T + V((-1.5, -2.6, 1.3)), T + V((0, 0, 1.0))),
                         (1, T + V((-2.2, -1.2, 1.5)), T + V((0, 0, 1.0)))])
    St = STUDIO
    mk("s21_two", 35, [(0, St + V((0, -2.3, 0.95)), St + V((0, 0, 0.36))),
                       (1, St + V((0, -1.9, 0.8)), St + V((0, 0, 0.38)))], dof=(2.0, 5))
    mk("s22_cottage", 55, [(0, St + V((-0.05, -0.42, 0.62)), St + V((-0.22, 0, 0.43))),
                           (1, St + V((-0.32, -0.38, 0.58)), St + V((-0.22, 0, 0.43)))], dof=(0.47, 2.8))
    mk("s23_cheddar", 50, [(0, St + V((0.55, -0.55, 0.6)), St + V((0.22, 0, 0.37))),
                           (1, St + V((0.1, -0.65, 0.52)), St + V((0.22, 0, 0.37)))], dof=(0.68, 3.2))
    mk("s24_both", 35, [(0, St + V((0.25, -1.9, 0.75)), St + V((0, 0, 0.38))),
                        (1, St + V((-0.25, -2.2, 0.9)), St + V((0, 0, 0.38)))], dof=(2.1, 5))
    return C


# ---------------- анімація ----------------
def animate(sc, M, top, hnd, lab, stom, mol, gut, cells, ves, mir, three, sweep):
    body, org, bites, bubbles, kc = lab
    # s02: рука заходить, бере шматок і піднімає
    a, b = SH["s02_hand"]
    piece0 = top.location.copy()
    grip = piece0 + Vector((-0.05, 0.0, 0.055))
    for f in range(a - 1, b + 1):
        t = (f - a) / (b - a)
        if t < 0.45:
            p = grip + Vector((-0.35, -0.05, 0.25)) * (1 - ease(t / 0.45))
        else:
            p = grip + Vector((-0.05, -0.03, 0.18)) * ease((t - 0.45) / 0.55)
        hnd.location = p
        hnd.rotation_euler = (0, 0.25, 0.1)
        hnd.keyframe_insert("location", frame=f)
        hnd.keyframe_insert("rotation_euler", frame=f)
        top.location = piece0 + (p - grip) if t >= 0.45 else piece0
        top.keyframe_insert("location", frame=f)
    vis(hnd, a, b)
    # s04: шматочки сиру падають у шлунок стравоходом
    a, b = SH["s04_dive"]
    path = [LAB + Vector(v) for v in ((0.01, 0.01, 1.48), (0.01, 0.01, 1.42), (0.03, 0.0, 1.27),
                                      (0.07, -0.005, 1.19), (0.06, -0.01, 1.12))]
    for i, o in enumerate(bites):
        st = a + 10 + i * 16
        for k, p in enumerate(path):
            o.location = p
            o.keyframe_insert("location", frame=st + k * 10)
        o.rotation_euler = (0, 0, 0)
        o.keyframe_insert("rotation_euler", frame=st)
        o.rotation_euler = (2, 1, 3)
        o.keyframe_insert("rotation_euler", frame=st + 40)
        vis(o, st, st + 46)
    # s05: шматки падають у шлунок і повільно тонуть у соку
    chunks, endo = stom
    a, b = SH["s05_stomach"]
    for i, o in enumerate(chunks):
        st = a + i * 9
        x = R.uniform(-0.5, 0.5)
        y = R.uniform(0.0, 1.4)
        o.location = STOM + Vector((x, y, 1.1))
        o.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), 0)
        key(o, "location", st)
        key(o, "rotation_euler", st)
        o.location = STOM + Vector((x * 0.9, y, -0.5))
        o.rotation_euler = (R.uniform(0, 6), R.uniform(0, 6), R.uniform(0, 3))
        key(o, "location", st + 22)
        key(o, "rotation_euler", st + 22)
        o.location = STOM + Vector((x * 0.9, y + 0.1, -0.62))
        o.scale = (0.7, 0.7, 0.7)
        key(o, "location", b)
        key(o, "scale", b)
        o.scale = (1, 1, 1)
        key(o, "scale", st + 22)
    for f, e in ((a, 30), (a + 40, 45), (b, 38)):
        endo.data.energy = e
        endo.data.keyframe_insert("energy", frame=f)
    # s06: ланцюг білка розпадається на шматки
    chain, drops, lat, crystals = mol
    a, b = SH["s06_protein"]
    for i, (o, p) in enumerate(chain):
        seg = i // 6
        cen = Vector((0, (seg * 6 + 3) / 33 * 3.0 - 1.5, 0))
        dirv = (cen - Vector((0, 0, 0))).normalized() if cen.length > 0.01 else Vector((0, 1, 0))
        dirv = Vector((math.cos(seg * 1.9), 0.6 * math.sin(seg * 1.3), math.sin(seg * 1.9))).normalized()
        key(o, "location", a, MOL + p)
        key(o, "location", a + 30, MOL + p)
        key(o, "location", b, MOL + p + dirv * 0.9 + Vector((0, 0, 0)))
    for i, o in enumerate(drops):
        p0 = o.location.copy()
        key(o, "location", a, p0)
        key(o, "location", b, p0 + Vector((R.uniform(-0.3, 0.3), R.uniform(-0.3, 0.3), 0.6)))
    # s07: гратка NaCl обертається, кристали солі падають
    a, b = SH["s07_salt"]
    key(lat, "rotation_euler", a, (0.3, 0, 0.2))
    key(lat, "rotation_euler", b, (0.6, 0.2, 1.3))
    for o in crystals:
        p0 = o.location.copy()
        key(o, "location", a, p0 + Vector((0, 0, 1.0)))
        key(o, "location", b, p0 + Vector((0, 0, -1.2)))
        r0 = o.rotation_euler.copy()
        key(o, "rotation_euler", a, r0)
        key(o, "rotation_euler", b, (r0.x + 2, r0.y + 1, r0.z))
    # s09: живіт роздувається, бульбашки газу
    a, b = SH["s09_bloat"]
    kb = body.data.shape_keys.key_blocks["belly"]
    key(kb, "value", a, 0.0)
    key(kb, "value", b - 5, 1.0)
    key(kb, "value", SH["s13_kcal"][0], 0.0)
    for i, o in enumerate(bubbles):
        st = a + 6 + i * 4
        o.scale = (0.01, 0.01, 0.01)
        key(o, "scale", st)
        o.scale = (1, 1, 1)
        key(o, "scale", st + 15)
        vis(o, a, b)
    for name in ("organ_si", "organ_li"):
        sock = M[name].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        sock.default_value = 0.5
        sock.keyframe_insert("default_value", frame=a)
        sock.default_value = 2.5
        sock.keyframe_insert("default_value", frame=b - 10)
        sock.default_value = 0.5
        sock.keyframe_insert("default_value", frame=b + 1)
    # s10–s11: перистальтика (хвиля радіуса вздовж кишки)
    g, glow = gut
    a, b = SH["s10_gut"][0], SH["s11_gut_push"][1]
    pts = g.data.splines[0].bezier_points
    for f in range(a, b + 1, 4):
        for i, p in enumerate(pts):
            ph = i * 0.55 - (f - a) * 0.09
            slow = 0.5 if f >= SH["s11_gut_push"][0] else 1.0
            p.radius = 0.16 * (1.0 + 0.22 * math.sin(ph) * slow)
            p.keyframe_insert("radius", frame=f)
    for f, e in ((SH["s11_gut_push"][0], 0), (SH["s11_gut_push"][0] + 20, 60), (b, 25)):
        glow.data.energy = e
        glow.data.keyframe_insert("energy", frame=f)
    # s13: калорії спливають довкола тіла
    a, b = SH["s13_kcal"]
    for i, o in enumerate(kc):
        st = a + 6 + i * 12
        p0 = o.location.copy()
        o.scale = (0.01, 0.01, 0.01)
        key(o, "scale", st)
        key(o, "location", st, p0 - Vector((0, 0, 0.08)))
        o.scale = (1, 1, 1)
        key(o, "scale", st + 10)
        key(o, "location", b, p0 + Vector((0, 0, 0.1)))
        vis(o, a, b)
    # s14: жирові клітини збільшуються
    a, b = SH["s14_fat"]
    for i, o in enumerate(cells):
        s0 = o.scale.copy()
        key(o, "scale", a, s0 * 0.75)
        key(o, "scale", b, s0 * (1.25 + 0.15 * (i % 3)))
    # s15: еритроцити течуть судиною
    rb, art, wdrops = ves
    a, b = SH["s15_vessel"]
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = "LINEAR"
    for i, o in enumerate(rb):
        p0 = o.location.copy()
        r0 = o.rotation_euler.copy()
        sp = R.uniform(2.5, 4.0)
        key(o, "location", a, p0)
        key(o, "location", b, p0 + Vector((0, sp, 0)))
        key(o, "rotation_euler", a, r0)
        key(o, "rotation_euler", b, (r0.x + R.uniform(1, 3), r0.y + R.uniform(-1, 1), r0.z))
    prefs.keyframe_new_interpolation_type = "BEZIER"
    # s16: артерія пульсує сильніше й сильніше, довкола збирається вода
    a, b = SH["s16_pressure"]
    period = 22
    for f in range(a, b + 1, 2):
        ph = ((f - a) % period) / period
        amp = 0.04 + 0.14 * (f - a) / (b - a)
        pulse = math.exp(-((ph - 0.15) / 0.08) ** 2) + 0.4 * math.exp(-((ph - 0.4) / 0.08) ** 2)
        s = 1 + amp * pulse
        art.scale = (1.0, s, s)
        art.keyframe_insert("scale", frame=f)
    for i, o in enumerate(wdrops):
        st = a + i * 3
        o.scale = (0.01,) * 3
        key(o, "scale", st)
        o.scale = (1,) * 3
        key(o, "scale", st + 20)
    # s17–s18: тіло перед дзеркалом стає голограмою
    person, skin_holo, morg = mir
    a, b = SH["s18_reveal"]
    rev = skin_holo.node_tree.nodes["reveal"].inputs["Fac"]
    rev.default_value = 0.0
    rev.keyframe_insert("default_value", frame=a + 4)
    rev.default_value = 1.0
    rev.keyframe_insert("default_value", frame=a + 40)
    # s19: три сценарії; дискомфорт — пульсує червоне
    bodies, torg, hot = three
    a, b = SH["s19_three"]
    for f in range(a, SH["s20_orbit"][1] + 1, 6):
        hot.data.energy = 3 + 3 * math.sin((f - a) * 0.35)
        hot.data.keyframe_insert("energy", frame=f)
    # s24: світловий промінь проходить по сирах
    a, b = SH["s21_two"][0], SH["s24_both"][1]
    S = STUDIO
    for f, x in ((a, -1.4), (SH["s22_cottage"][0], -0.6), (SH["s23_cheddar"][0], 0.6), (SH["s24_both"][0], 1.2),
                 (b, -1.2)):
        sweep.location = S + Vector((x, 1.0, 1.2))
        aim(sweep, S + Vector((0, 0, 0.4)))
        sweep.keyframe_insert("location", frame=f)
        sweep.keyframe_insert("rotation_euler", frame=f)


def setup(sc):
    sc.render.fps = FPS
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 10
    sc.cycles.adaptive_threshold = 0.05
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.transparent_max_bounces = 10
    sc.cycles.transmission_bounces = 4
    sc.cycles.volume_bounces = 0
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = True
    sc.render.use_overwrite = False
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.006, 0.012, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    setup(sc)
    M = materials()
    top, hnd = build_kitchen(M)
    lab = build_lab(M)
    stom = build_stomach_inside(M)
    mol = build_molecules(M)
    gut = build_gut(M)
    cells = build_cells(M)
    ves = build_vessel(M)
    mir = build_mirror(M)
    three = build_three(M)
    sweep = build_studio(M)
    cameras(sc, M)
    animate(sc, M, top, hnd, lab, stom, mol, gut, cells, ves, mir, three, sweep)
    sc.frame_start, sc.frame_end = 0, SHOTS[-1][2] - 1
    if "--save" in args:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args[args.index("--save") + 1]).resolve()))
    if "--still" in args:
        i = args.index("--still")
        out = Path(args[i + 2]).resolve()
        out.mkdir(parents=True, exist_ok=True)
        for f in [int(x) for x in args[i + 1].split(",")]:
            sc.frame_set(f)
            sc.render.filepath = str(out / f"still_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
    if "--render" in args:
        i = args.index("--render")
        f0, f1, out = int(args[i + 1]), int(args[i + 2]), Path(args[i + 3]).resolve()
        out.mkdir(parents=True, exist_ok=True)
        sc.frame_start, sc.frame_end = f0, f1
        sc.render.filepath = str(out) + "/f_"
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
