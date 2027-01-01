"""The clay game's pictures ("A Clean Cut"): the face of the bank, clay, stones, a worm. Nothing here goes in-world.
The page (web/public/hud/clay.js) lays the clay over the earth wherever it shows, and draws the wire and the cuts.

    blender -b -P clay_film.py -- <_assets> wall|clay|bits   -> web/public/img/gather/cut_<name>.webp
"""
import sys, os, math, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, kit
from kit import *
import scenes, hush_film as hf, meadow_film as mf, corn_film as cf
from scenes import R
PPM = 700/1.0
def shot(name, *a, **k): mf.shot('x_'+name, *a, **k); os.replace(os.path.join(mf.OUTDIR, f'hat_x_{name}.webp'), os.path.join(mf.OUTDIR, f'cut_{name}.webp'))

def face(depth, mat, n=300):
    """An upright sheet, 1.1 x .8 m, looking at us (-y); depth(x, z) is how far it comes out."""
    V, F, U = [], [], []; m = int(n*.73)
    for j in range(m+1):
        for i in range(n+1): x, z = -.55+1.1*i/n, -.40+.80*j/m; V.append((x, -depth(x, z), z)); U.append((x*1.25, z*1.25))
    for j in range(m):
        for i in range(n): q = j*(n+1)+i; F.append((q, q+1, q+n+2, q+n+1))
    return new_obj('face', V, F, U, mat, solid=False)

def light():
    """Low sun from the upper left, across the face, so every lump throws a shadow."""
    cf.light(.1, .1)
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o)
    l = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); l.data.energy = 5.2; l.data.angle = .05; l.data.color = (1, .93, .82); bpy.context.scene.collection.objects.link(l)
    l.rotation_euler = Vector((.62, .50, -.72)).to_track_quat('-Z', 'Y').to_euler()
    w = bpy.context.scene.world.node_tree
    for n in w.nodes:
        if n.type == 'BACKGROUND':
            for k in list(n.inputs[0].links): w.links.remove(k)
            n.inputs[0].default_value = (1, .95, .88, 1); n.inputs[1].default_value = .42
    bpy.context.scene.view_settings.view_transform = 'Standard'; bpy.context.scene.view_settings.look = 'None'

def wall():
    """Dug earth: lumpy, crumbs stuck in it, a few fine roots."""
    random.seed(8); d = lambda x, z: .020*fbm(x, z, 3.1, 3)+.010*fbm(x, z, 11, 6)+.005*fbm(x, z, 34, 2)
    mud = mat_uv(f'{kit.ASSETS}/brown_mud_02/diff.jpg', (1.62, 1.20, .88), 1.0, 1.25); face(d, mud)
    crumb = mat_box('brown_mud_02', .3, (1.50, 1.10, .80), 1, 1.2); grit = mat_noise((.26, .22, .18), (.50, .44, .37), 60)
    for _ in range(520): x, z = R(-.53, .53), R(-.38, .38); s = R(.002, .0085)*R(.6, 1); put(lump((s, s*.8, s*R(.6, 1)), .6, 2, crumb if random.random() < .85 else grit, 3.2), x, -d(x, z)-s*.25, z, (R(0, 360), R(0, 360), 0))
    root = mat_noise((.20, .13, .07), (.44, .31, .19), 60)
    for _ in range(15):
        x, z, a = R(-.5, .5), R(.02, .36), R(200, 340); pts = []
        for i in range(8): pts.append((x, -d(x, z)-.001+.003*math.sin(i*2.1), z)); a += R(-38, 38); q = R(.012, .024); x += q*math.cos(math.radians(a)); z += q*math.sin(math.radians(a))
        tube(spline(pts, 30), [R(.0007, .0018)*(1-i/33) for i in range(30)], 5, root)
    light(); hf.lit(); shot('wall', 700, 500, (0, 0, 0), samples=90, zoom=1.5, alpha=False, quality=76)

def clay():
    """The same bank where it is all clay: smooth, damp, faint drag marks."""
    d = lambda x, z: .007*fbm(x, z, 2.6, 4)+.0016*fbm(x*.22, z, 46, 3)+.0010*fbm(x, z, 20, 8)
    m = mat_uv(f'{kit.ASSETS}/clay_plaster/diff.jpg', (1.34, 1.36, 1.34), .34, 1.5); m['rough'] = .36; face(d, m)
    light(); hf.lit(); shot('clay', 700, 500, (0, 0, 0), samples=90, zoom=1.2, alpha=False, quality=72)

def worm(pts, r=.0052):
    m = mat_noise((.30, .115, .085), (.48, .23, .175), 60, 30, (.22, .075, .058)); m['rough'] = .34; n = 46
    return tube(spline([Vector(p) for p in pts], n), [r*(1-.6*abs(2*i/(n-1)-1)**5)*(1+.10*math.exp(-((i/(n-1)-.27)/.05)**2)) for i in range(n)], 12, m)

def bits():
    light(); kit.ground_z = lambda x, y: 0
    def one(name, f, w, h, **k):
        for x in list(bpy.data.objects):
            if x.type == 'MESH': bpy.data.objects.remove(x)
        f(); hf.lit(); shot(name, w, h, (0, 0, 0), samples=90, zoom=2, quality=86, **k)
    for i, rock in enumerate(('08', '11', '13')):
        def st():
            o = put(asset('rock_moss_set_02', 'rock_moss_set_02_rock'+rock, 2400, (1.0, .93, .84), .45, 1.25), 0, 0, 0, rot=(90+20*i, 25*i, 40*i)); bpy.context.view_layer.update(); P = [o.matrix_world @ v.co for v in o.data.vertices]
            c = Vector([(min(p[a] for p in P)+max(p[a] for p in P))/2 for a in range(3)]); k = .070/max(max(p.x for p in P)-min(p.x for p in P), max(p.z for p in P)-min(p.z for p in P))
            M = o.matrix_world.inverted()
            for v, p in zip(o.data.vertices, P): v.co = M @ ((p-c)*k)
        one(f's{i}', st, 60, 60)
    one('worm', lambda: worm([(-.045, 0, -.008), (-.026, -.004, .014), (-.006, 0, .004), (.006, -.003, -.018), (.026, 0, -.012), (.036, -.002, .010), (.050, 0, .014)]), 84, 50)
    one('tail', lambda: worm([(-.010, .012, -.004), (-.006, -.002, .000), (.003, -.010, .005), (.013, -.013, .000), (.018, -.014, -.011)], .0050), 44, 36)
    def lump_():
        m = mat_box('clay_plaster', .3, (1.34, 1.36, 1.34), .34, 1.5); m['rough'] = .4; random.seed(6); join([put(o, 0, 0, 0) for o in [scenes.clay_chunk(0, 0, .040, m, 0), scenes.clay_chunk(.030, -.01, .024, m, -.012), scenes.clay_chunk(-.030, -.012, .017, m, -.018)]])
    one('lump', lump_, 66, 60)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7); mf.PPM = PPM; mf.DOWN = 0; mf.OUTDIR = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))
    {'wall': wall, 'clay': clay, 'bits': bits}[a[1]]()
