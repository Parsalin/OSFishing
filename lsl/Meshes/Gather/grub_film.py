"""The glow grub game's pictures ("Lights Out"): a den of stones by lamplight and in the dark, what glows there, and
the brass miner's lamp. Nothing here goes in-world.

    blender -b -P grub_film.py -- <_assets> den|bits|lamp     -> web/public/img/gather/grub_<name>.webp

The same camera as meadow_film.py: straight projection, 48 degrees down, 1.5 m = 700 px of the page.
"""
import sys, os, math, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, kit
from kit import *
import scenes, hush_film as hf, meadow_film as mf
from scenes import R

def light():
    """Lamplight: kit's materials lit, brass as metal, no sky."""
    metal = [m for m in bpy.data.materials if m.get('metal')]; hf.lit()
    for m in metal: b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Metallic'].default_value = 1; b.inputs['Roughness'].default_value = .27
    sc = bpy.context.scene; sc.view_settings.view_transform = 'Filmic'; sc.view_settings.look = 'Medium High Contrast'; sc.cycles.use_denoising = True; sc.render.image_settings.file_format = 'WEBP'; sc.cycles.transparent_max_bounces = 24

def sky(col, k): b = bpy.context.scene.world.node_tree.nodes['Background']; b.inputs[0].default_value = (*col, 1); b.inputs[1].default_value = k
def bulb(at, watts, col, size=.03):
    l = bpy.data.objects.new('bulb', bpy.data.lights.new('bulb', 'POINT')); l.data.energy = watts; l.data.color = col; l.data.shadow_soft_size = size; l.location = at; bpy.context.scene.collection.objects.link(l); return l

def shot(name, *a, down=48, **k):
    mf.DOWN = down; mf.shot('x_'+name, *a, **k); o = os.path.join(mf.OUTDIR, f'hat_x_{name}.webp'); os.replace(o, os.path.join(mf.OUTDIR, f'grub_{name}.webp'))

def den():
    random.seed(33); bpy.ops.mesh.primitive_grid_add(x_subdivisions=160, y_subdivisions=160, size=2.6); g = bpy.context.object
    for v in g.data.vertices: v.co.z = .016*fbm(v.co.x, v.co.y, 3.2, 4)+.006*fbm(v.co.x, v.co.y, 11, 2)
    g.data.materials.append(mat_box('river_small_rocks', .8, (.62, .62, .66), .6, 1.05)); g.data.polygons.foreach_set('use_smooth', [True]*len(g.data.polygons)); kit.ground_z = lambda x, y: .016*fbm(x, y, 3.2, 4)
    dk = (.55, .56, .60)
    big = [(-.50, .36, .36), (.02, .43, .44), (.50, .40, .38), (-.66, -.06, .24), (-.17, .10, .25), (.27, .12, .21), (-.36, -.34, .27), (.05, -.27, .18), (.68, .02, .22)]
    for x, y, s in big: scenes.rocks([(x, y, 0)], (s, s), dk, .5, 1500, .05, .9)
    scenes.rocks(list(scenes.ring(34, .12, .95)), (.035, .11), dk, .5, 220, .012); scenes.stones(40, .1, .95, (.3, .9), (.6, .6, .64))
    light(); sky((.45, .50, .9), .10); b = bulb((.50, -.66, .78), 62, (1, .66, .34), .05); b2 = bulb((-.5, -.9, 1.3), 34, (1, .70, .42), .2)
    shot('lit', 700, 500, samples=150, alpha=False, quality=80)
    bpy.data.objects.remove(b); bpy.data.objects.remove(b2); sky((.30, 1, .85), .55); shot('dark', 700, 500, samples=70, alpha=False, quality=64)

def bits():
    """Grubs (they glow: no light falls on them), moss as the lamp shows it, clay."""
    random.seed(4); g = mat_noise((.16, .78, .62), (.62, 1, .88), 50, 26, (.05, .50, .42)); o = {}
    for n, bend in (('g0', 21), ('g1', 11)):
        pts = []; l = .060
        for i in range(13): q = math.radians((i-6)*bend*.72); pts.append((l*.62*math.sin(q)*(1 if bend > 15 else 1.35), -l*.62*math.cos(q)*(1 if bend > 15 else 1.35)+l*(.5 if bend > 15 else .8), .012+.003*math.sin(i*1.3)))
        o[n] = tube(pts, [.0045, .0085, .0108, .0124, .0132, .0136, .0136, .0132, .0124, .0112, .0094, .0070, .0032], 16, g)
    moss = mat_noise((.10, .26, .17), (.34, .56, .40), 60)
    for n, sd in (('m0', 3), ('m1', 9)):                                                                        # a crusty patch: many small cushions
        q = []
        for _ in range(420):
            x, y = R(-.06, .06), R(-.06, .06); e = math.hypot(x, y)/.06+.55*noise.noise(Vector((x*38, y*38, sd)))
            if e < .82: s = R(.0035, .0075)*(1.15-.5*max(0, e)); q.append(put(lump((s, s, s*.9), .35, 1, moss), x, y, .002))
        o[n] = join(q)
    kit.ground_z = lambda x, y: 0; o['clay'] = join(scenes.clay_lump(0, 0, 1.0))
    sc = bpy.context.scene; sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'WEBP'; sc.cycles.use_denoising = True
    def only(n):
        for k, x in o.items(): x.hide_render = k != n
    for n in ('g0', 'g1'): only(n); shot(n, 60, 50, (0, 0, .01), samples=40, zoom=3)
    light(); sky((.35, .45, 1), .05); bulb((.45, -.45, .45), 22, (1, .68, .38))
    for n, w in (('m0', 80), ('m1', 80), ('clay', 90)): only(n); shot(n, w, 70, (0, 0, .015), samples=90, zoom=2)

def lamp():
    for n in ('on', 'off'):
        for x in list(bpy.data.objects): bpy.data.objects.remove(x)
        o, fl, gl = scenes.miner_lamp(n == 'off'); light(); sc = bpy.context.scene; sky((.55, .62, .85), .30)
        m = bpy.data.materials.new('fl'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (1, .6, .15, 1); b.inputs['Emission Color'].default_value = (1, .62, .20, 1); b.inputs['Emission Strength'].default_value = 26 if n == 'on' else 0; fl.data.materials.append(m)
        m = bpy.data.materials.new('gl'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (1, .95, .85, 1); b.inputs['Alpha'].default_value = .13; b.inputs['Roughness'].default_value = .05; gl.data.materials.append(m)
        k = bpy.data.objects.new('key', bpy.data.lights.new('key', 'AREA')); k.data.energy = 1.5 if n == 'on' else 1.1; k.data.size = .25; k.data.color = (1, .86, .66); sc.collection.objects.link(k); k.location = (-.45, -.5, .5); k.rotation_euler = (Vector((0, 0, .1))-k.location).to_track_quat('-Z', 'Y').to_euler()
        k = bpy.data.objects.new('rim', bpy.data.lights.new('rim', 'AREA')); k.data.energy = .9; k.data.size = .12; k.data.color = (.6, .8, 1); sc.collection.objects.link(k); k.location = (.4, .25, .3); k.rotation_euler = (Vector((0, 0, .1))-k.location).to_track_quat('-Z', 'Y').to_euler()
        if n == 'on': bulb((0, 0, .098), .8, (1, .62, .28), .008)
        for x in o+[fl, gl]: x.rotation_euler = (0, 0, math.radians(-50)) if x.location.length < 1e-6 else x.rotation_euler
        shot(f'lamp_{n}', 80, 140, (0, 0, .118), down=24, samples=160, zoom=4, quality=86)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7)
    {'den': den, 'bits': bits, 'lamp': lamp}[a[1]]()
