"""The grasshopper game's picture ("Hat Trick"): a sunny patch of meadow seen from above, and everything that
moves on it (grass clumps, flowers, grasshoppers, the straw hat). Nothing here goes in-world.

    blender -b -P meadow_film.py -- <_assets> ground|plants|hoppers|hat     -> web/public/img/gather/hat_<name>.webp

One camera for all: straight projection, 48 degrees down, 1.5 m = 700 px of the page.
"""
import sys, os, math, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, kit
from kit import *
import scenes, hush_film as hf
from scenes import R

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))
DOWN, PPM = 48, 700/1.5

def noon():
    sc = bpy.context.scene; bg = sc.world.node_tree.nodes['Background']; bg.inputs[0].default_value = (.50, .66, 1, 1); bg.inputs[1].default_value = .75
    s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = 4.0; s.data.angle = .012; s.data.color = (1, .93, .78); sc.collection.objects.link(s)
    s.rotation_euler = Vector((.5, .35, -1)).to_track_quat('-Z', 'Y').to_euler()           # from the left, a little towards us
    sc.view_settings.view_transform = 'Filmic'; sc.view_settings.look = 'Medium High Contrast'; sc.view_settings.exposure = .25
    sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 24; sc.render.image_settings.file_format = 'WEBP'

def shot(name, w, h, at=(0, 0, 0), samples=90, zoom=1.5, alpha=True, quality=84):
    """w x h page pixels round a place, `zoom` picture pixels each. x is right, y is away from us."""
    sc = bpy.context.scene; c = sc.camera or hf.camera(50); c.data.type = 'ORTHO'; c.data.ortho_scale = max(w, h)/PPM; c.data.clip_end = 50
    d = Vector((0, -math.cos(math.radians(DOWN)), math.sin(math.radians(DOWN)))); hf.aim(c, Vector(at)+d*6, at)
    sc.render.film_transparent = alpha; sc.render.image_settings.color_mode = 'RGBA' if alpha else 'RGB'; sc.render.image_settings.quality = quality; sc.cycles.samples = samples
    sc.render.resolution_x, sc.render.resolution_y = int(w*zoom), int(h*zoom); sc.render.filepath = os.path.join(OUTDIR, f'hat_{name}.webp'); bpy.ops.render.render(write_still=True); print('BIT', name)

def greens(sets):
    """Plants with their cut-out materials: {name: [(asset, objects)]} -> {name: object}"""
    o = finish('film', None, {'Item': [put(lump((.001,)*3, .1, 1, mat_noise((0, 0, 0), (0, 0, 0))), 0, 0, -1)]}, sets); return o

def ground_():
    random.seed(21); kit.TINT['grass_medium_02'] = (.92, .98, .55)
    P = [(R(-.95, .95), R(-.85, .9)) for _ in range(560)]
    tufts = scatter_(P[:520], ['grass_medium_02_'+c for c in 'abd'], (.25, .62))
    fl = [put(asset('flower_empodium', random.choice(['flower_empodium_d_LOD0', 'flower_empodium_c_LOD0']), 260), x, y, rot=(R(-8, 8), R(-8, 8), R(0, 360)), scale=R(.5, .8)) for x, y in P[520:540]]
    st = scenes.stones(9, .2, .8, (.35, .8)) + [put(asset('dry_branches_medium_01', 'dry_branches_medium_01_c', 260), .42, -.33, rot=(0, 0, 130), scale=.42, sink=.006)]
    o = greens({'A': [('grass_medium_02', tufts)], 'B': [('flower_empodium', fl)]}); hf.lit(); noon()
    bpy.ops.mesh.primitive_plane_add(size=4); m = mat_box(os.environ.get('GTEX', 'grass_ground'), .85, (.86, 1, .60), 1.05, 1.25); bpy.context.object.data.materials.append(m); hf.lit()
    shot('ground', 700, 500, samples=80, alpha=False, quality=70)

def scatter_(places, names, scale):
    return [put(asset('grass_medium_02', random.choice(names), 150), x, y, rot=(R(-10, 10), R(-10, 10), R(0, 360)), scale=R(*scale), sink=.006) for x, y in places]

def plants():
    random.seed(8); kit.TINT['grass_medium_02'] = (.90, 1, .50); sets = {}
    for i in range(4): sets[f'g{i}'] = [('grass_medium_02', [put(asset('grass_medium_02', 'grass_medium_02_'+random.choice('cde'), 700), R(-.03, .03), R(-.02, .02), rot=(R(-9, 9), R(-9, 9), R(0, 360)), scale=R(.9, 1.15), sink=.01) for _ in range(2)])]
    for i, (a, n) in enumerate([('flower_ursinia', 'flower_ursinia_c_LOD0'), ('flower_empodium', 'flower_empodium_d_LOD0')]): sets[f'f{i}'] = [(a, [put(asset(a, n, 2500), 0, 0, rot=(0, 0, 40+i*90), scale=1.5, sink=.01)])]
    o = greens(sets); noon()
    for n in sets:
        for k, x in o.items(): x.hide_render = k != n
        shot(n, 170, 190, (0, 0, .085), 120)

def hopper(pose):
    """A meadow grasshopper, 1 long along +X. pose: sit, or leap (legs thrown back)."""
    green = mat_noise((.085, .20, .016), (.19, .34, .04), 9); green['rough'] = .38; wing = mat_noise((.24, .22, .07), (.40, .36, .13), 7, 0, None, 1, (3, 60)); wing['rough'] = .45; leg = mat_noise((.13, .24, .025), (.26, .37, .06), 12); leg['rough'] = .4; eye = mat_noise((.03, .012, .006), (.06, .02, .01), 30); eye['rough'] = .1; shin = mat_noise((.42, .16, .05), (.55, .24, .08), 20)
    def body(pts, rad, mat, sq=1): return tube(spline(pts, 16), [np.interp(i/15, np.linspace(0, 1, len(rad)), rad) for i in range(16)], 16, mat, squash=sq)
    o = [body([(-.46, 0, .11), (-.25, 0, .135), (0, 0, .15), (.18, 0, .165)], [.018, .05, .068, .078], green, 1.1), body([(.10, 0, .185), (.2, 0, .185), (.3, 0, .18)], [.082, .092, .072], green, 1.15),
         body([(.28, 0, .185), (.36, 0, .175), (.415, 0, .13), (.42, 0, .08)], [.066, .078, .062, .03], green, 1.1)]
    for s in (-1, 1):
        o.append(put(lump((.026, .016, .034), 0, 3, eye), .375, s*.062, .212)); w = leaf([(.14, s*.058, .225), (-.1, s*.060, .212), (-.35, s*.045, .18), (-.58, s*.020, .15)], [.028, .052, .050, .012], wing, .35, Vector((0, .45, .9*s)).normalized()); o.append(w)
        pts = [(.395, s*.018, .225), (.52, s*.06, .33), (.68, s*.13, .36), (.80, s*.2, .33)]; o.append(tube(spline(pts, 12), [.0075-.0004*i for i in range(12)], 6, shin))
        if pose == 'sit':
            o.append(tube(spline([(.02, s*.085, .13), (-.14, s*.15, .25), (-.30, s*.17, .36)], 10), [.030, .044, .046, .042, .036, .030, .025, .021, .018, .017], 10, leg)); o.append(tube(spline([(-.30, s*.17, .36), (-.27, s*.185, .18), (-.22, s*.19, .012), (-.13, s*.20, .006)], 10), .0115, 7, shin))
            for x, dx in ((.13, -.06), (.25, .10)): o.append(tube(spline([(x, s*.07, .12), (x+dx*.6, s*.16, .15), (x+dx, s*.20, .008), (x+dx+.05, s*.215, .005)], 8), .0115, 6, leg))
        else:
            o.append(tube(spline([(.02, s*.085, .12), (-.17, s*.12, .10), (-.36, s*.13, .09)], 10), [.030, .044, .046, .042, .036, .030, .025, .021, .018, .017], 10, leg)); o.append(tube(spline([(-.36, s*.13, .09), (-.56, s*.14, .05), (-.78, s*.15, .02)], 8), .0115, 7, shin))
            for x, dx in ((.13, -.10), (.25, .08)): o.append(tube(spline([(x, s*.07, .12), (x+dx*.6, s*.13, .07), (x+dx, s*.15, .01)], 8), .0115, 6, leg))
    return join(o)

def hoppers():
    a = {p: hopper(p) for p in ('sit', 'leap')}; hf.lit(); noon(); S = .125
    for p, o in a.items(): o.data.transform(Matrix.Diagonal((S, S, S, 1)))
    for p, o in a.items():
        for q in a.values(): q.hide_render = q is not o
        for k, deg in enumerate((-90, -45, 0, 45, 90)):                                                         # towards us ... away from us; the page mirrors the rest
            o.rotation_euler = (0, 0, math.radians(deg)); shot(f'{p}_{k}', 110, 90, (0, 0, .02), 100, 2)

def hat():
    h = join(scenes.straw_hat()); hf.lit(); noon(); z = Euler((0, 0, math.radians(-62))).to_matrix().to_4x4()
    for n, tilt, up in (('flat', 0, 0), ('tip', -16, 0), ('up', -32, 0)):                                         # the near edge lifted, to look under
        h.matrix_world = Matrix.Translation((0, .2, 0)) @ Euler((math.radians(tilt), 0, 0)).to_matrix().to_4x4() @ Matrix.Translation((0, -.2, 0)) @ z
        shot(n, 260, 270, (0, 0, .07), 120)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7)
    {'ground': ground_, 'plants': plants, 'hoppers': hoppers, 'hat': hat}[a[1]]()
