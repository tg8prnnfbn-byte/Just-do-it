"""THE HUMAN EXPERIMENT · Ep.1 — 500 г сиру щодня 30 днів. 2D-комікс стиль (toon + ink hull).

    bpy-venv/bin/python nox/ep01/scene.py -- --still 10,400 OUT
    bpy-venv/bin/python nox/ep01/scene.py -- --render 0 2069 OUT
Використовує набори сцен із syr/scene.py (анатомія) і персонажа nox/nox_char.py.
"""
import sys, os, math, json, random
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "syr")); sys.path.insert(0, os.path.join(ROOT, "nox"))
import bpy
import numpy as np
from mathutils import Vector
import scene as S            # syr/scene.py
import nox_char, toon

V = Vector
FPS = 30
TOTAL = 2070
RES = (720, 1280)
NL = V((1000, 0, 0))          # лабораторія Dr. Nox
RR = random.Random(5)

SHOTS = [("n01_slam", 0, 48), ("n02_stack", 48, 105), ("n03_welcome", 105, 168), ("n04_question", 168, 243),
         ("a05_scale", 243, 330), ("n06_kcal", 330, 400), ("a07_protein", 400, 480), ("a08_fat", 480, 552),
         ("a09_stomach", 552, 660), ("a10_plates", 660, 740), ("a11_gut", 740, 828), ("a12_salt", 828, 920),
         ("n13_salt", 920, 1014), ("a14_vessel", 1014, 1080), ("a15_artery", 1080, 1146), ("a16_cells", 1146, 1220),
         ("n17_belly", 1220, 1290), ("n18_twist", 1290, 1348), ("a19_cheddar", 1348, 1440),
         ("a20_cottage", 1440, 1550), ("a21_both", 1550, 1716), ("n22_sum", 1716, 1866), ("n23_end", 1866, 2070)]
SH = {n: (a, b) for n, a, b in SHOTS}
# вираз/поза Dr. Nox на кожен його кадр
NOX_SHOTS = {"n01_slam": ("serious", "stand"), "n02_stack": ("suspicious", "stand"), "n03_welcome": ("smirk", "stand"),
             "n04_question": ("fascinated", "explain"), "n06_kcal": ("serious", "explain"), "n13_salt": ("serious", "lab"),
             "n17_belly": ("suspicious", "hands_behind"), "n18_twist": ("suspicious", "stand"),
             "n22_sum": ("serious", "explain"), "n23_end": ("smirk", "stand")}


def flat(name, col):
    m = bpy.data.materials.new(name); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col + (1,) if len(col) == 3 else col
    b.inputs["Roughness"].default_value = 0.6
    return m


def glow(name, col, k=1.0):
    return S.emit_mat(name, col, k)


def build_noxlab(M):
    C = NL
    floor = flat("nl_floor", (0.035, 0.07, 0.08)); wall = flat("nl_wall", (0.03, 0.075, 0.085))
    steel = flat("nl_steel", (0.10, 0.12, 0.13)); shelf = flat("nl_shelf", (0.06, 0.09, 0.10))
    S.box("nl_floor", C + V((0, 0, -0.01)), (12, 12, 0.02), floor)
    S.box("nl_wall", C + V((0, 1.7, 2.0)), (12, 0.05, 4.4), wall)
    # фірмові кільця світла за спиною
    rings = []
    for i, (r, col, k) in enumerate(((1.35, (0.20, 0.07, 0.025), 1.0), (0.98, (0.40, 0.14, 0.03), 1.0),
                                     (0.64, (0.66, 0.24, 0.04), 1.0), (0.34, (0.95, 0.40, 0.07), 1.0))):
        o = S.cyl(f"nl_ring{i}", C + V((0.25, 1.66 - i * 0.004, 1.95)), r, 0.004, glow(f"nl_ringm{i}", col, k),
                  rot=(math.pi / 2, 0, 0), verts=96)
        rings.append(o)
    # полиці з колбами
    cols = [(0.2, 0.9, 0.6), (1.0, 0.6, 0.1), (0.4, 0.6, 1.0), (0.9, 0.2, 0.3)]
    glass = S.pbsdf("nl_glass", (0.8, 0.95, 1.0), 0.05, trans=1.0)
    for side in (-1, 1):
        for k, zz in enumerate((1.15, 1.6, 2.05)):
            S.box(f"nl_shelf{side}{k}", C + V((side * 2.0, 1.45, zz)), (1.3, 0.35, 0.03), shelf)
            for j in range(4):
                x = side * 2.0 - 0.45 + j * 0.3
                h = 0.12 + 0.08 * ((j + k) % 3)
                S.cyl(f"nl_fl{side}{k}{j}", C + V((x, 1.42, zz + 0.015 + h / 2)), 0.05, h, glass, verts=24)
                S.cyl(f"nl_lq{side}{k}{j}", C + V((x, 1.42, zz + 0.015 + h * 0.3)), 0.045, h * 0.55,
                      glow(f"nl_lqm{side}{k}{j}", cols[(j + k + side) % 4], 0.9), verts=24)
    # стіл
    S.box("nl_table", C + V((0, -0.5, 0.9)), (1.7, 0.62, 0.05), steel, bevel=0.01)
    for x in (-0.8, 0.8):
        S.box(f"nl_leg{x}", C + V((x, -0.5, 0.45)), (0.05, 0.55, 0.9), steel)
    # монітор з графіком
    S.box("nl_mon", C + V((-0.55, -0.42, 1.18)), (0.5, 0.03, 0.32), flat("nl_monb", (0.02, 0.02, 0.025)), bevel=0.01)
    S.box("nl_screen", C + V((-0.55, -0.44, 1.18)), (0.46, 0.005, 0.28), glow("nl_scr", (0.1, 0.55, 0.65), 1.0))
    S.box("nl_monst", C + V((-0.55, -0.4, 1.0)), (0.04, 0.04, 0.18), steel)
    # мензурки на столі
    for i, x in enumerate((-0.15, 0.0)):
        S.cyl(f"nl_bk{i}", C + V((x, -0.62, 0.99)), 0.04, 0.13, glass, verts=24)
        S.cyl(f"nl_bkl{i}", C + V((x, -0.62, 0.96)), 0.036, 0.06, glow(f"nl_bklm{i}", cols[i], 0.8), verts=24)
    # чеддер, що падає на стіл (n01/n02)
    blocks = [S.cheese_block(f"nl_ched{i}", C + V((0.58, -0.55, 3.0)), (0.2, 0.13, 0.1), M["cheddar"], rot=0.2 * i)
              for i in range(4)]
    # голограма тіла на платформі
    H = C + V((-1.45, 0.1, 0))
    S.cyl("nl_plat", H + V((0, 0, 0.02)), 0.45, 0.04, steel, verts=64)
    for i, r in enumerate((0.42, 0.3)):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.006, location=H + V((0, 0, 0.045)),
                                         major_segments=96, minor_segments=6)
        o = bpy.context.active_object; o.name = f"nl_platring{i}"; o.data.materials.append(M["grid"])
    body = S.make_body("nl_holo", H, M["holo"], belly_key=True)
    org = S.organs(H, M, prefix="nlh")
    kc = []
    for i in range(4):
        o = S.text3d(f"nl_kcal{i}", "+500 kcal", H + V(((0.22 if i % 2 else -0.22), -0.3, 0.75 + i * 0.25)), 0.07, M["kcal"])
        kc.append(o)
    tube = S.cyl("nl_tube", C, 0.011, 0.15, glass, verts=24)
    tliq = S.cyl("nl_tubeliq", C, 0.0095, 0.07, glow("nl_tubel", (0.95, 0.95, 1.0), 1.2), verts=24)
    return dict(rings=rings, blocks=blocks, body=body, org=org, kc=kc, holo_c=H, tube=tube, tliq=tliq)


def cameras(sc):
    C = {}

    def mk(name, lens, keys, dof=None):
        f0, f1 = SH[name]
        c = S.camera("cam_" + name, lens, dof)
        S.cam_keys(c, f0, f1, keys)
        C[name] = c
        sc.timeline_markers.new(name, frame=f0).camera = c

    N = NL; H = NL + V((-1.45, 0.1, 0))
    mk("n01_slam", 40, [(0, N + V((1.1, -1.7, 1.08)), N + V((0.55, -0.55, 1.02))),
                        (1, N + V((0.95, -1.5, 1.05)), N + V((0.55, -0.55, 1.04)))])
    mk("n02_stack", 40, [(0, N + V((0.55, -1.9, 1.2)), N + V((0.25, -0.4, 1.15))),
                         (1, N + V((0.3, -2.7, 1.6)), N + V((0.1, 0, 1.4)))])
    mk("n03_welcome", 50, [(0, N + V((-0.3, -1.15, 1.66)), N + V((0, -0.1, 1.64))),
                           (1, N + V((-0.2, -0.92, 1.67)), N + V((0, -0.1, 1.64)))])
    mk("n04_question", 26, [(0, N + V((0.5, -3.5, 1.5)), N + V((-0.7, 0, 1.2))),
                            (1, N + V((0.1, -3.7, 1.42)), N + V((-0.72, 0, 1.15)))])
    Sc = S.KITCHEN + V((1.8, 0, 0))
    mk("a05_scale", 45, [(0, Sc + V((0.3, -0.78, 0.34)), Sc + V((0, 0, 0.08))),
                         (1, Sc + V((0.05, -0.6, 0.22)), Sc + V((0, 0, 0.08)))])
    mk("n06_kcal", 32, [(0, H + V((0.5, -2.4, 1.35)), H + V((0, 0, 1.1))),
                        (1, H + V((0.1, -2.0, 1.2)), H + V((0, 0, 1.05)))])
    Mo = S.MOL
    mk("a07_protein", 30, [(0, Mo + V((2.6, -2.2, 0.8)), Mo), (1, Mo + V((1.4, -2.6, 0.3)), Mo + V((0, 0.3, 0)))])
    mk("a08_fat", 34, [(0, Mo + V((-0.4, -3.4, -0.4)), Mo + V((0, 0, -0.2))), (1, Mo + V((0.3, -2.6, 0.1)), Mo + V((0, 0.2, 0)))])
    St = S.STOM
    mk("a09_stomach", 24, [(0, St + V((0, -2.0, 0.25)), St + V((0, 0.5, -0.2))),
                           (1, St + V((0.1, -1.2, 0.05)), St + V((0, 0.5, -0.35)))])
    P = S.KITCHEN + V((-1.8, 0, 0))
    mk("a10_plates", 32, [(0, P + V((0.05, -0.42, 0.78)), P + V((0, 0.05, 0.02))),
                          (1, P + V((-0.05, -0.5, 0.7)), P + V((0, -0.03, 0.02)))])
    G = S.GUT
    mk("a11_gut", 30, [(0, G + V((1.8, -2.2, 1.0)), G), (1, G + V((0.5, -1.8, 0.4)), G + V((0, 0.2, 0)))])
    Sa = S.MOL + V((0, 0, 20))
    mk("a12_salt", 32, [(0, Sa + V((3.4, -4.6, 2.0)), Sa), (1, Sa + V((-0.9, -5.2, 1.0)), Sa)])
    mk("n13_salt", 42, [(0, N + V((0.6, -1.5, 1.55)), N + V((0, -0.2, 1.48))),
                        (1, N + V((0.35, -1.25, 1.6)), N + V((0, -0.2, 1.5)))])
    Ve = S.VES
    mk("a14_vessel", 26, [(0, Ve + V((0, -6.5, 0.1)), Ve), (1, Ve + V((0.15, -3.8, -0.1)), Ve + V((0, 2, 0)))])
    A = S.VES + V((0, 0, 30))
    mk("a15_artery", 32, [(0, A + V((-1.8, -3.8, 1.0)), A), (1, A + V((0.8, -3.2, 0.4)), A)])
    Ce = S.CELL
    mk("a16_cells", 30, [(0, Ce + V((1.2, -3.4, 0.6)), Ce), (1, Ce + V((0.2, -2.8, 0.2)), Ce)])
    mk("n17_belly", 30, [(0, H + V((0.35, -1.9, 1.4)), H + V((0, 0, 1.0))),
                         (1, H + V((0.15, -1.5, 1.25)), H + V((0, 0, 0.95)))])
    mk("n18_twist", 36, [(0, N + V((0.14, -0.85, 1.68)), N + V((0, -0.1, 1.65))),
                         (1, N + V((0.05, -0.6, 1.68)), N + V((0, -0.1, 1.66)))])
    Stu = S.STUDIO
    mk("a19_cheddar", 50, [(0, Stu + V((0.55, -0.55, 0.6)), Stu + V((0.22, 0, 0.37))),
                           (1, Stu + V((0.1, -0.65, 0.52)), Stu + V((0.22, 0, 0.37)))])
    mk("a20_cottage", 55, [(0, Stu + V((-0.05, -0.42, 0.62)), Stu + V((-0.22, 0, 0.43))),
                           (1, Stu + V((-0.32, -0.38, 0.58)), Stu + V((-0.22, 0, 0.43)))])
    mk("a21_both", 35, [(0, Stu + V((0.3, -1.9, 0.75)), Stu + V((0, 0, 0.38))),
                        (0.5, Stu + V((0, -2.1, 0.85)), Stu + V((0, 0, 0.38))),
                        (1, Stu + V((-0.3, -2.0, 0.9)), Stu + V((0, 0, 0.38)))])
    mk("n22_sum", 38, [(0, N + V((-0.6, -2.1, 1.5)), N + V((0, 0, 1.38))),
                       (1, N + V((-0.3, -1.7, 1.55)), N + V((0, 0, 1.42)))])
    mk("n23_end", 50, [(0, N + V((0.25, -1.2, 1.7)), N + V((0, -0.1, 1.64))),
                       (0.7, N + V((0.12, -0.95, 1.68)), N + V((0, -0.1, 1.64))),
                       (1, N + V((0.1, -0.9, 1.68)), N + V((0, -0.1, 1.64)))])
    return C


def voice_env():
    import soundfile as sf_
    return None


def lipsync_curve(wav):
    """RMS-обвідна голосу на кадр (0..1)."""
    import wave
    w = wave.open(wav); n = w.getnframes(); sr = w.getframerate()
    x = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
    hop = sr // FPS
    env = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) if (i + 1) * hop <= len(x) else 0 for i in range(TOTAL)])
    env = env / (np.percentile(env[env > 0.01], 95) + 1e-6)
    return np.clip(env, 0, 1.2)


def animate(sc, M, lab, nox, stom, mol, gut, cells, ves, sweep):
    key = S.key
    # --- n01/n02: бруски чеддеру падають і складаються
    tops = [0.92 + 0.05, 0.92 + 0.15, 0.92 + 0.25, 0.92 + 0.35]
    drops = [10, 52, 66, 80]
    for i, (o, z, f) in enumerate(zip(lab["blocks"], tops, drops)):
        x = 0.58 + RR.uniform(-0.015, 0.015)
        key(o, "location", 0, NL + V((x, -0.55, 3.0)))
        key(o, "location", f - 9, NL + V((x, -0.55, z + 0.9)))
        key(o, "location", f, NL + V((x, -0.55, z)))
        key(o, "location", f + 3, NL + V((x, -0.55, z + 0.02)))
        key(o, "location", f + 6, NL + V((x, -0.55, z)))
        key(o, "rotation_euler", f - 9, (0.3, 0.2, 0.2 * i + 0.5))
        key(o, "rotation_euler", f, (0, 0, 0.2 * i + (0.08 if i % 2 else -0.05)))
    # --- голограма: з'являється в n04, калорії в n06, живіт роздувається в n17
    body = lab["body"]
    a, b = SH["n04_question"]
    for o in [body] + list(lab["org"].values()):
        key(o, "scale", 0, (1, 1, 0.001)); key(o, "scale", a + 4, (1, 1, 0.001)); key(o, "scale", a + 24, (1, 1, 1))
    a, b = SH["n06_kcal"]
    for i, o in enumerate(lab["kc"]):
        st = a + 4 + i * 12
        p0 = o.location.copy()
        key(o, "scale", st, (0.01,) * 3); key(o, "location", st, p0 - V((0, 0, 0.08)))
        key(o, "scale", st + 10, (1,) * 3); key(o, "location", b, p0 + V((0, 0, 0.1)))
        S.vis(o, a, b)
    kb = body.data.shape_keys.key_blocks["belly"]
    a, b = SH["n17_belly"]
    key(kb, "value", a, 0.0); key(kb, "value", b - 6, 1.0)
    # --- кільця за спиною: «твіст» — блимають червоним
    a, b = SH["n18_twist"]
    for i, r in enumerate(lab["rings"]):
        em = r.data.materials[0].node_tree.nodes.get("Emission")
        if em is None:
            continue
        c0 = tuple(em.inputs["Color"].default_value)
        for f, col in ((a - 1, c0), (a + 2, (0.9, 0.06, 0.04, 1)), (a + 8, (0.5, 0.03, 0.02, 1)),
                       (a + 12, (1.0, 0.08, 0.05, 1)), (b, (0.7, 0.05, 0.03, 1)), (b + 1, c0)):
            em.inputs["Color"].default_value = col
            em.inputs["Color"].keyframe_insert("default_value", frame=f)
    # --- шлунок
    chunks, endo = stom
    a, b = SH["a09_stomach"]
    for i, o in enumerate(chunks):
        st = a + i * 10
        x = RR.uniform(-0.5, 0.5); y = RR.uniform(0.0, 1.4)
        key(o, "location", st, S.STOM + V((x, y, 1.1))); key(o, "rotation_euler", st, (RR.uniform(0, 3), RR.uniform(0, 3), 0))
        key(o, "location", st + 24, S.STOM + V((x * 0.9, y, -0.5)))
        key(o, "rotation_euler", st + 24, (RR.uniform(0, 6), RR.uniform(0, 6), RR.uniform(0, 3)))
        key(o, "location", b, S.STOM + V((x * 0.9, y + 0.1, -0.6)))
    # --- молекули: білок розпадається, жир дрейфує
    chain, fdrops, lat, crystals = mol
    a, b = SH["a07_protein"]
    for i, (o, p) in enumerate(chain):
        seg = i // 6
        d = V((math.cos(seg * 1.9), 0.6 * math.sin(seg * 1.3), math.sin(seg * 1.9))).normalized()
        key(o, "location", a, S.MOL + p); key(o, "location", a + 25, S.MOL + p); key(o, "location", b, S.MOL + p + d * 0.9)
    a, b = SH["a08_fat"]
    for o in fdrops:
        p0 = o.location.copy()
        key(o, "location", a, p0); key(o, "location", b, p0 + V((RR.uniform(-0.3, 0.3), RR.uniform(-0.3, 0.3), 0.5)))
        key(o, "scale", a, (0.8,) * 3); key(o, "scale", b, (1.15,) * 3)
    a, b = SH["a12_salt"]
    key(lat, "rotation_euler", a, (0.3, 0, 0.2)); key(lat, "rotation_euler", b, (0.6, 0.2, 1.3))
    for o in crystals:
        p0 = o.location.copy(); r0 = o.rotation_euler.copy()
        key(o, "location", a, p0 + V((0, 0, 1.0))); key(o, "location", b, p0 + V((0, 0, -1.2)))
        key(o, "rotation_euler", a, r0); key(o, "rotation_euler", b, (r0.x + 2, r0.y + 1, r0.z))
    # --- кишка: перистальтика
    g, gl = gut
    a, b = SH["a11_gut"]
    for f in range(a, b + 1, 4):
        for i, p in enumerate(g.data.splines[0].bezier_points):
            p.radius = 0.16 * (1.0 + 0.22 * math.sin(i * 0.55 - (f - a) * 0.09))
            p.keyframe_insert("radius", frame=f)
    # --- жирові клітини
    a, b = SH["a16_cells"]
    for i, o in enumerate(cells):
        s0 = o.scale.copy(); key(o, "scale", a, s0 * 0.75); key(o, "scale", b, s0 * (1.25 + 0.15 * (i % 3)))
    # --- судина і артерія
    rb, art, wd = ves
    a, b = SH["a14_vessel"]
    pr = bpy.context.preferences.edit; pr.keyframe_new_interpolation_type = "LINEAR"
    for o in rb:
        p0 = o.location.copy(); r0 = o.rotation_euler.copy(); sp = RR.uniform(2.5, 4.0)
        key(o, "location", a, p0); key(o, "location", b, p0 + V((0, sp, 0)))
        key(o, "rotation_euler", a, r0); key(o, "rotation_euler", b, (r0.x + RR.uniform(1, 3), r0.y, r0.z))
    pr.keyframe_new_interpolation_type = "BEZIER"
    a, b = SH["a15_artery"]
    for f in range(a, b + 1, 2):
        ph = ((f - a) % 22) / 22; amp = 0.04 + 0.14 * (f - a) / (b - a)
        s = 1 + amp * (math.exp(-((ph - 0.15) / 0.08) ** 2) + 0.4 * math.exp(-((ph - 0.4) / 0.08) ** 2))
        art.scale = (1.0, s, s); art.keyframe_insert("scale", frame=f)
    for i, o in enumerate(wd):
        st = a + i * 2
        o.scale = (0.01,) * 3; key(o, "scale", st); o.scale = (1,) * 3; key(o, "scale", st + 20)
    # --- студія: промінь світла (у toon не впливає, лишаємо)
    # --- Dr. Nox: пози, вирази, губи, кліпання
    env = lipsync_curve(os.path.join(HERE, "voice", "voice.wav"))
    tube, tliq = lab["tube"], lab["tliq"]
    tube.hide_render = tliq.hide_render = True
    for name, (ex, ps) in NOX_SHOTS.items():
        a, b = SH[name]
        for k, f in enumerate(range(a, b, 18)):
            dx = 0.05 * math.sin(f * 0.13) ; dz = 0.03 * math.sin(f * 0.07 + 1)
            hd = (dx, -0.08 + dz, 1)
            p = ps
            if name == "n22_sum" and f > a + 80:
                p = "stand"
            nox_char.pose(nox, p, frame=f, head=hd)
        nox_char.pose(nox, ps if name != "n22_sum" else "stand", frame=b - 1, head=(0.0, -0.08, 1))
        nox.gloves_ob.hide_render = False
        if name == "n13_salt":
            bpy.context.view_layer.update()
    # рукавички тільки в n13 (дослід із сіллю)
    S.vis(nox.gloves_ob, SH["n13_salt"][0], SH["n13_salt"][1])
    # пробірка в правій руці: прив'язати до кістки
    nox_char.pose(nox, "lab"); bpy.context.view_layer.update()
    for o, off in ((tube, V((0, 0.02, 0.06))), (tliq, V((0, 0.02, 0.035)))):
        o.parent = nox.rig; o.parent_type = "BONE"; o.parent_bone = "hand.R"
        o.location = (0, 0.06, 0) ; o.location = V((0.0, 0.03, -0.0)) + off * 0
        o.rotation_euler = (math.radians(90), 0, 0)
    shot_of = np.full(TOTAL, "", dtype=object)
    for n, a, b in SHOTS:
        shot_of[a:b] = n
    blink_at = set()
    f = 20
    while f < TOTAL:
        blink_at.update(range(f, f + 4)); f += RR.randint(70, 120)
    talk = ("talk_a", "talk_e", "talk_o")
    for f in range(TOTAL):
        n = shot_of[f]
        base = NOX_SHOTS.get(n, ("neutral", None))[0]
        w = {base: 1.0}
        if n == "n22_sum" and f > SH[n][0] + 110:
            w = {"smirk": 1.0}
        e = float(env[f]) if f < len(env) else 0
        if e > 0.08:
            w[talk[(f // 3) % 3]] = min(1.0, e * 1.1)
            # під час мови рот не стиснутий
        if f in blink_at:
            w["blink"] = 1.0
        nox_char.blend_expr(nox, w, frame=f)


def ink_all(sc, nox):
    skip = ("stomach_wall", "acid", "vessel_wall", "nl_floor", "nl_wall", "floor", "_bg", "wall", "_bk", "nl_holo",
            "holo", "kcal", "lcd", "nl_ring", "nl_screen", "nl_lq", "nl_bkl", "nl_tubeliq", "Nox_Eye", "Nox_Teeth",
            "table", "plat", "lab_", "three", "person", "mirror", "bath", "st_floor", "gas", "bite", "ring", "lat")
    objs = []
    for o in sc.objects:
        if o.type not in ("MESH", "CURVE") or any(s in o.name for s in skip):
            continue
        if o.type == "CURVE":
            continue
        objs.append(o)
    for o in objs:
        d = max(o.dimensions) if o.dimensions.length > 0 else 1
        t = 0.0028 if o.name.startswith("Nox_") else min(0.03, max(0.0015, 0.018 * d))
        toon.ink_hull([o], t)


def setup(sc):
    sc.render.fps = FPS
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"
    sc.cycles.samples = 10; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.05
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 2; sc.cycles.transparent_max_bounces = 12
    sc.render.use_persistent_data = True; sc.render.use_overwrite = False
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.05, 0.06, 1)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    setup(sc)
    M = S.materials()
    S.build_kitchen(M)
    stom = S.build_stomach_inside(M)
    mol = S.build_molecules(M)
    gut = S.build_gut(M)
    cells = S.build_cells(M)
    ves = S.build_vessel(M)
    sweep = S.build_studio(M)
    lab = build_noxlab(M)
    nox = nox_char.build(gloves=True, location=tuple(NL))
    # без зайвого в кухні: рука/гора не потрібні в кадрах
    for o in sc.objects:
        if o.name.startswith(("hand", "pile", "grab_piece")):
            o.hide_render = True
    cameras(sc)
    animate(sc, M, lab, nox, stom, mol, gut, cells, ves, sweep)
    toon.toonify_scene(key_dir=(-0.55, -0.75, 0.45))
    ink_all(sc, nox)
    sc.frame_start, sc.frame_end = 0, TOTAL - 1
    if "--still" in args:
        i = args.index("--still"); out = os.path.abspath(args[i + 2]); os.makedirs(out, exist_ok=True)
        for f in [int(x) for x in args[i + 1].split(",")]:
            sc.frame_set(f); sc.render.filepath = os.path.join(out, f"still_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
    if "--render" in args:
        i = args.index("--render"); f0, f1, out = int(args[i + 1]), int(args[i + 2]), os.path.abspath(args[i + 3])
        os.makedirs(out, exist_ok=True)
        sc.frame_start, sc.frame_end = f0, f1
        sc.render.filepath = out + "/f_"
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
