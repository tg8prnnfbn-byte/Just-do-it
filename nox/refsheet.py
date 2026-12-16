"""Рендер панелей референс-листа Dr. Nox.
    bpy-venv/bin/python nox/refsheet.py -- OUTDIR
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import nox_char

out = sys.argv[sys.argv.index("--") + 1]
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
nox = nox_char.build(gloves=True)
J = nox.J
eye = (J["l-eye"] + J["r-eye"]) / 2

w = bpy.data.worlds.new("w"); sc.world = w
w.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.014, 0.018, 1)


def area(name, loc, rot, size, e, col=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = e; l.color = col
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]
    sc.collection.objects.link(o); return o


# студійне світло (референс): нейтральне
key = area("key", (-1.4, -2.0, 2.4), (55, 0, -35), 1.6, 220, (1, 0.96, 0.92))
fill = area("fill", (1.8, -1.8, 1.5), (72, 0, 45), 2.5, 90, (0.85, 0.9, 1))
rim = area("rim", (0.9, 1.8, 2.3), (-58, 0, 155), 1.0, 260, (0.7, 0.85, 1))
rim2 = area("rim2", (-1.0, 1.6, 1.9), (-60, 0, -150), 0.8, 140, (0.55, 0.85, 1))
# циклорама
bpy.ops.mesh.primitive_plane_add(size=30); fl = bpy.context.object
m = bpy.data.materials.new("floor"); bs = m.node_tree.nodes["Principled BSDF"]
bs.inputs["Base Color"].default_value = (0.03, 0.032, 0.036, 1); bs.inputs["Roughness"].default_value = 0.6
fl.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 6, 0), rotation=(math.radians(90), 0, 0)); wall = bpy.context.object
wall.data.materials.append(m)

# пробірка для робочої пози
bpy.ops.mesh.primitive_cylinder_add(radius=0.0085, depth=0.13, vertices=32); tube = bpy.context.object; tube.name = "Tube"
gm = bpy.data.materials.new("glass"); gb = gm.node_tree.nodes["Principled BSDF"]
gb.inputs["Transmission Weight"].default_value = 1; gb.inputs["Roughness"].default_value = 0.03; gb.inputs["IOR"].default_value = 1.45
tube.data.materials.append(gm)
bpy.ops.mesh.primitive_cylinder_add(radius=0.0075, depth=0.06, vertices=32); liq = bpy.context.object; liq.name = "Liquid"
lm = bpy.data.materials.new("liq"); lb = lm.node_tree.nodes["Principled BSDF"]
lb.inputs["Base Color"].default_value = (1.0, 0.62, 0.08, 1); lb.inputs["Emission Color"].default_value = (1.0, 0.55, 0.05, 1)
lb.inputs["Emission Strength"].default_value = 3.0; lb.inputs["Transmission Weight"].default_value = 0.5
liq.data.materials.append(lm)
for o in (tube, liq):
    o.hide_render = True

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 64
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"


def shoot(name, loc, target, lens, res, dof=None):
    cam.location = loc; cam.data.lens = lens
    d = Vector(target) - Vector(loc); cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.dof.use_dof = dof is not None
    if dof:
        cam.data.dof.focus_distance = d.length; cam.data.dof.aperture_fstop = dof
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(out, name); bpy.ops.render.render(write_still=True)


def gloves(on):
    nox.gloves_ob.hide_render = not on


# 1) розворот: спереду, 3/4, збоку, ззаду
gloves(False); nox_char.pose(nox, "stand"); nox_char.expression(nox, "neutral")
R, H = 4.6, 0.93
for name, ang in (("turn_front", 0), ("turn_34", -40), ("turn_side", -90), ("turn_back", 180)):
    a = math.radians(ang)
    shoot(name, (R * math.sin(a), -R * math.cos(a), 1.0), (0, 0, H), 50, (600, 1000))
# 2) вирази
for ex in ("neutral", "smirk", "suspicious", "fascinated", "serious"):
    nox_char.expression(nox, ex)
    shoot(f"ex_{ex}", (-0.22, eye[1] - 0.62, eye[2] + 0.01), (0, eye[1] + 0.02, eye[2] - 0.035), 85, (520, 600))
# 3) пози: пояснює і робоча (з рукавичками та пробіркою)
nox_char.expression(nox, "smirk"); nox_char.pose(nox, "explain")
shoot("pose_explain", (-1.3, -3.9, 1.05), (0, 0, 0.98), 50, (600, 1000))
gloves(True); nox_char.expression(nox, "fascinated"); nox_char.pose(nox, "lab")
bpy.context.view_layer.update()
hb = nox.rig.pose.bones["hand.R"]
mw = nox.rig.matrix_world
tip = mw @ hb.tail; base = mw @ hb.head
dvec = (tip - base).normalized()
pos = tip + dvec * 0.02 + Vector((0, -0.02, 0.0))
for o in (tube, liq):
    o.hide_render = False; o.location = pos; o.rotation_euler = (math.radians(-12), math.radians(8), 0)
liq.location = pos - Vector((0, 0, 0.03))
shoot("pose_lab", (-1.3, -3.9, 1.05), (0, 0, 0.98), 50, (600, 1000))
# 4) кінематографічний портрет: теплий ключ, бірюзовий контур, мала ГРІП
key.data.energy = 120; fill.data.energy = 18; rim.data.energy = 420; rim.data.color = (0.35, 0.8, 1.0); rim2.data.energy = 260
tube.hide_render = liq.hide_render = True
nox_char.expression(nox, "smirk"); nox_char.pose(nox, "explain", head=(0.05, -0.1, 1))
shoot("portrait", (-0.42, eye[1] - 0.95, eye[2] - 0.02), (0, eye[1], eye[2] - 0.06), 75, (900, 1200), dof=2.0)
# крупно бейдж
key.data.energy = 220; fill.data.energy = 90; rim.data.energy = 260; rim.data.color = (0.7, 0.85, 1); rim2.data.energy = 140
nox_char.pose(nox, "stand"); nox_char.expression(nox, "neutral")
b = nox.badge.matrix_world.translation
shoot("badge", (b.x - 0.05, b.y - 0.45, b.z + 0.05), tuple(b), 85, (500, 400))
print("DONE")
