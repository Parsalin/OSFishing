"""blender -b -P view.py -- shots.json    renders previews of shots written by build.py"""
import bpy, sys, json, math, numpy as np
from mathutils import Vector
J = json.load(open(sys.argv[sys.argv.index("--") + 1]))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = J.get("samples", 32); sc.cycles.use_denoising = True
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception as e: print("cpu", e)
sc.view_settings.view_transform = "Standard"; sc.render.resolution_x, sc.render.resolution_y = J["size"]
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (*J.get("bg", [.42, .5, .55]), 1); w.node_tree.nodes["Background"].inputs[1].default_value = .55
def light(loc, e, size, col=(1, 1, 1)):
    l = bpy.data.lights.new("l", "AREA"); l.energy = e; l.size = size; l.color = col; o = bpy.data.objects.new("l", l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
light((1.2, -2.2, 2.4), 75, 1.2, (1, .96, .9)); light((-2, -1, 1), 18, 2, (.8, .9, 1)); light((0, 2.5, 1.5), 40, 1.5)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 70
mats = {}
def mat(t, n):
    if (t, n) in mats: return mats[t, n]
    m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .32
    i = nt.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(t); nt.links.new(i.outputs[0], b.inputs["Base Color"])
    g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .45; nt.links.new(i.outputs[1], g.inputs[0]); f = nt.nodes.new("ShaderNodeNewGeometry"); h = nt.nodes.new("ShaderNodeMath"); h.operation = "SUBTRACT"; h.inputs[0].default_value = 1; nt.links.new(f.outputs["Backfacing"], h.inputs[1])      # the back of a face is not drawn, as in a viewer
    y = nt.nodes.new("ShaderNodeMath"); y.operation = "MULTIPLY"; nt.links.new(i.outputs[1] if "jelly" in t else g.outputs[0], y.inputs[0]); nt.links.new(h.outputs[0], y.inputs[1]); nt.links.new(y.outputs[0], b.inputs["Alpha"])
    k = nt.nodes.new("ShaderNodeTexImage"); k.image = bpy.data.images.load(n); k.image.colorspace_settings.name = "Non-Color"; q = nt.nodes.new("ShaderNodeNormalMap"); q.inputs[0].default_value = .8; nt.links.new(k.outputs[0], q.inputs[1]); nt.links.new(q.outputs[0], b.inputs["Normal"])
    mats[t, n] = m; return m
for s in J["shots"]:
    for o in [o for o in sc.objects if o.type == "MESH"]: bpy.data.objects.remove(o)
    lo, hi = np.full(3, 9e9), np.full(3, -9e9)
    for it in s["items"]:
        d = np.load(it["npz"]); me = bpy.data.meshes.new("x"); P = d[it.get("key", "P")] + np.array(it.get("at", [0, 0, 0])); me.from_pydata(P.tolist(), [], d["F"].tolist()); lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
        uv = me.uv_layers.new(); uv.data.foreach_set("uv", d["UV"][d["F"].ravel()].ravel()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.use_auto_smooth = True
        N = d[it["key"].replace("P", "N", 1)] if it.get("key") else d["N"]; me.normals_split_custom_set_from_vertices(N.tolist()); me.materials.append(mat(it["tex"], it["nor"])); o = bpy.data.objects.new("x", me); sc.collection.objects.link(o)
        if s.get("wire"): o.modifiers.new("w", "WIREFRAME").thickness = .0007
    c = Vector(s.get("look") or ((lo + hi) / 2).tolist()); d = Vector(s["dir"]).normalized(); ext = s.get("fit") or float(np.linalg.norm(hi - lo)) * .98
    cam.location = c + d * ext * 70 / 36; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler(); sc.render.filepath = s["out"]; bpy.ops.render.render(write_still=True)
