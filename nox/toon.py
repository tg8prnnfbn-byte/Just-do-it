"""2D-стиль «комікс-ілюстрація» (як обкладинки кримінальних ігор 2000-х): пласкі тіні в 3 тони,
товстий чорний контур (Freestyle), бірюзовий контровий відблиск. Працює в Cycles без Shader-to-RGB:
освітлення рахується як N·L від фіксованого «ключа».

    import toon; toon.toonify_scene(key_dir=(-0.5,-0.7,0.6)); toon.freestyle(sc, 2.2)
"""
import bpy
from mathutils import Vector


def _base_color_source(nt, bs):
    s = bs.inputs["Base Color"]
    if s.is_linked:
        return s.links[0].from_socket, None
    return None, tuple(s.default_value)


def toonify(mat, key_dir=(-0.5, -0.7, 0.6), rim_col=(0.35, 0.85, 1.0), rim=0.6, steps=(0.05, 0.42), tones=(0.30, 0.62, 1.0), keep_alpha=True):
    nt = mat.node_tree
    bs = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if bs is None or out is None:
        return
    src, col = _base_color_source(nt, bs)
    alpha_src = bs.inputs["Alpha"].links[0].from_socket if bs.inputs["Alpha"].is_linked else None
    emiss = bs.inputs["Emission Strength"].default_value
    N = nt.nodes
    geo = N.new("ShaderNodeNewGeometry")
    dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = Vector(key_dir).normalized()
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
    el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = (tones[0],) * 3 + (1,)
    el[1].position = steps[0]; el[1].color = (tones[1],) * 3 + (1,)
    e3 = el.new(steps[1]); e3.color = (tones[2],) * 3 + (1,)
    nt.links.new(dot.outputs["Value"], ramp.inputs["Fac"])
    mul = N.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
    if src is not None:
        nt.links.new(src, mul.inputs["A"])
    else:
        mul.inputs["A"].default_value = col
    nt.links.new(ramp.outputs["Color"], mul.inputs["B"])
    # контровий відблиск (жорсткий край)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.25
    rr = N.new("ShaderNodeMath"); rr.operation = "GREATER_THAN"; rr.inputs[1].default_value = 0.78
    nt.links.new(lw.outputs["Facing"], rr.inputs[0])
    back = N.new("ShaderNodeMath"); back.operation = "LESS_THAN"; back.inputs[1].default_value = -0.15
    nt.links.new(dot.outputs["Value"], back.inputs[0])
    rmul = N.new("ShaderNodeMath"); rmul.operation = "MULTIPLY"
    nt.links.new(rr.outputs[0], rmul.inputs[0]); nt.links.new(back.outputs[0], rmul.inputs[1])
    rmul2 = N.new("ShaderNodeMath"); rmul2.operation = "MULTIPLY"; rmul2.inputs[1].default_value = rim
    nt.links.new(rmul.outputs[0], rmul2.inputs[0])
    add = N.new("ShaderNodeMix"); add.data_type = "RGBA"; add.blend_type = "SCREEN"
    nt.links.new(rmul2.outputs[0], add.inputs["Factor"]); nt.links.new(mul.outputs[2], add.inputs["A"])
    add.inputs["B"].default_value = rim_col + (1,)
    em = N.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.0 + emiss
    nt.links.new(add.outputs[2], em.inputs["Color"])
    final = em.outputs[0]
    if alpha_src is not None and keep_alpha:
        tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
        hard = N.new("ShaderNodeMath"); hard.operation = "GREATER_THAN"; hard.inputs[1].default_value = 0.5
        nt.links.new(alpha_src, hard.inputs[0])
        nt.links.new(hard.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2])
        final = mx.outputs[0]
    if bs.inputs["Transmission Weight"].default_value > 0.5:     # скло: напівпрозора заливка
        tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.35
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); final = mx.outputs[0]
    nt.links.new(final, out.inputs["Surface"])


def toonify_scene(skip=(), **kw):
    h = bpy.data.materials.get("NoxHair")
    if h:   # у 2D — спокійніші пасма
        for n in h.node_tree.nodes:
            if n.type == "MIX" and n.data_type == "RGBA":
                n.inputs["A"].default_value = (0.010, 0.008, 0.007, 1); n.inputs["B"].default_value = (0.03, 0.022, 0.017, 1)
            if n.type == "MATH" and n.operation == "MULTIPLY" and abs(n.inputs[1].default_value - 900) < 1:
                n.inputs[1].default_value = 380
    for m in bpy.data.materials:
        if m.use_nodes and m.name not in skip:
            toonify(m, **kw)


def freestyle(sc, thickness=2.0, crease=134, exclude=()):
    sc.render.use_freestyle = True
    sc.render.line_thickness_mode = "ABSOLUTE"; sc.render.line_thickness = thickness
    vl = sc.view_layers[0]; vl.use_freestyle = True
    fs = vl.freestyle_settings; fs.crease_angle = __import__("math").radians(crease)
    ls = fs.linesets[0] if fs.linesets else fs.linesets.new("ink")
    ls.select_by_visibility = True; ls.select_by_edge_types = True
    ls.select_silhouette = True; ls.select_border = False; ls.select_crease = False
    ls.select_contour = True; ls.select_external_contour = True
    if ls.linestyle is None:
        ls.linestyle = bpy.data.linestyles.new("ink")
    st = ls.linestyle; st.color = (0.02, 0.015, 0.02); st.thickness = thickness
    st.caps = "ROUND"; st.chaining = "PLAIN"; st.use_chain_count = False
    if not any(m.type == "BEZIER_CURVE" for m in st.geometry_modifiers):
        bz = st.geometry_modifiers.new("smooth", "BEZIER_CURVE"); bz.error = 4.0
    if not any(m.type == "ALONG_STROKE" for m in st.thickness_modifiers):
        t = st.thickness_modifiers.new("taper", "ALONG_STROKE"); t.mapping = "CURVE"
        t.value_min, t.value_max = 0.5, 1.4
    if exclude:
        col = bpy.data.collections.get("NoInk") or bpy.data.collections.new("NoInk")
        if col.name not in sc.collection.children:
            sc.collection.children.link(col)
        for ob in exclude:
            col.objects.link(ob)
        ls.select_by_collection = True; ls.collection = col; ls.collection_negation = "EXCLUSIVE"
    return ls


def ink_material():
    m = bpy.data.materials.get("Ink")
    if m:
        return m
    m = bpy.data.materials.new("Ink"); nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = nt.nodes["Material Output"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.012, 0.01, 0.014, 1)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Backfacing"], mx.inputs[0])
    nt.links.new(em.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def ink_hull(objs, thickness=0.0035):
    """Рівний контур методом «вивернутої оболонки»: товщина в метрах світу."""
    ink = ink_material()
    for ob in objs:
        if ob.type != "MESH":
            continue
        if "Ink" not in [m.name for m in ob.data.materials if m]:
            ob.data.materials.append(ink)
        idx = [m.name if m else "" for m in ob.data.materials].index("Ink")
        s = ob.modifiers.new("ink", "SOLIDIFY")
        s.thickness = thickness; s.offset = 1.0; s.use_flip_normals = True
        s.use_rim = False; s.material_offset = idx
        s.use_quality_normals = True
