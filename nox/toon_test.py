import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
import nox_char, toon

out = sys.argv[sys.argv.index("--") + 1]; os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
nox = nox_char.build(gloves=True)
J = nox.J; eye = (J["l-eye"] + J["r-eye"]) / 2
# фон: стіна лабораторії плоским кольором + підлога
w = bpy.data.worlds.new("w"); sc.world = w; w.node_tree.nodes["Background"].inputs[0].default_value = (0.03, 0.09, 0.11, 1)
bpy.ops.mesh.primitive_plane_add(size=30); fl = bpy.context.object
m = bpy.data.materials.new("floor"); m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.12, 0.14, 1)
fl.data.materials.append(m)
bpy.ops.mesh.primitive_cylinder_add(radius=0.0085, depth=0.13, vertices=24); tube = bpy.context.object
gm = bpy.data.materials.new("glass"); gb = gm.node_tree.nodes["Principled BSDF"]
gb.inputs["Base Color"].default_value = (0.8, 0.95, 1, 1); gb.inputs["Transmission Weight"].default_value = 1; tube.data.materials.append(gm)
bpy.ops.mesh.primitive_cylinder_add(radius=0.0076, depth=0.06, vertices=24); liq = bpy.context.object
lm = bpy.data.materials.new("liq"); lb = lm.node_tree.nodes["Principled BSDF"]; lb.inputs["Base Color"].default_value = (1.0, 0.7, 0.1, 1)
lb.inputs["Emission Strength"].default_value = 0.6; liq.data.materials.append(lm)
toon.toonify_scene(key_dir=(-0.55, -0.75, 0.45))
for mn in ("floor",):
    pass
toon.ink_hull([o for o in sc.objects if o.name.startswith("Nox_") and o.type == "MESH" and not o.name.startswith(("Nox_Eye", "Nox_Teeth"))], 0.0028)
toon.ink_hull([tube], 0.0015)
sc.render.film_transparent = True
fl.hide_render = True
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = "CYCLES"; sc.cycles.samples = 32; sc.cycles.use_denoising = False
sc.view_settings.view_transform = "Standard"


def shoot(name, loc, target, lens, res):
    cam.location = loc; cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(out, name); bpy.ops.render.render(write_still=True)


nox.gloves_ob.hide_render = True; tube.hide_render = liq.hide_render = True
nox_char.expression(nox, "smirk"); nox_char.pose(nox, "explain", head=(0.05, -0.1, 1))
shoot("t_portrait", (-0.42, eye[1] - 0.95, eye[2] - 0.02), (0, eye[1], eye[2] - 0.06), 75, (1080, 1440))
shoot("t_full", (-1.3, -3.9, 1.05), (0, 0, 0.98), 50, (1080, 1920))
nox.gloves_ob.hide_render = False; tube.hide_render = liq.hide_render = False
nox_char.expression(nox, "fascinated", 0.7); nox_char.pose(nox, "lab")
bpy.context.view_layer.update()
hb = nox.rig.pose.bones["hand.R"]; tip = nox.rig.matrix_world @ hb.tail
tube.location = tip + Vector((0.0, -0.03, 0.02)); liq.location = tube.location - Vector((0, 0, 0.03))
shoot("t_lab", (0.55, eye[1] - 1.3, eye[2] - 0.15), (0, eye[1], eye[2] - 0.15), 55, (1080, 1440))
print("DONE")
