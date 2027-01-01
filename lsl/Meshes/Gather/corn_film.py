"""The corn game's pictures ("Shuck"): looking down into the bucket, and one ear in layers: three sorts of cob, the
husk behind it, three strips that come off (outside and inside), three colours of silk. Nothing here goes in-world.

    blender -b -P corn_film.py -- <_assets> bucket|ear|finds     -> web/public/img/gather/corn_<name>.webp

Straight down. The ear's layers all have the same frame, 220 x 500 page pixels, so the page just stacks them.
"""
import sys, os, math, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, kit
from kit import *
import scenes, hush_film as hf, meadow_film as mf
from scenes import R

L, RAD, TOP = .190, .0235, .232        # the cob's length and thickness, and where the husk's tip is

def shot(name, *a, **k): mf.DOWN = 90; mf.shot('x_'+name, *a, **k); os.replace(os.path.join(mf.OUTDIR, f'hat_x_{name}.webp'), os.path.join(mf.OUTDIR, f'corn_{name}.webp'))

def light(sky=.55, sun=3.4):
    hf.lit(); mf.noon(); sc = bpy.context.scene; sc.world.node_tree.nodes['Background'].inputs[1].default_value = sky; sc.view_settings.exposure = -.05
    for l in bpy.data.objects:
        if l.type == 'LIGHT': l.data.energy = sun; l.data.angle = .12; l.rotation_euler = Vector((.62, -.45, -.75)).to_track_quat('-Z', 'Y').to_euler()

def cob_r(t): return RAD*(1-.42*max(0, 1-t/.16)**2.4)*(1 if t < .55 else 1-.62*((t-.55)/.45)**2.1)      # t: 0 at the stalk, 1 at the tip
def husk_r(t):                                                                                   # t runs on past the cob to the husk's point
    z = t*TOP; return max(.0022, (cob_r(min(1, z/L)) if z < L else cob_r(1)*(1-(z-L)/(TOP-L))**.8)+.0038)*(1-.30*max(0, 1-t/.07)**2)

def kernels(kind):
    """Lies along +Y, its front up. kind 2 full, 1 patchy, 0 a dud."""
    good = [(.86, .48, .030), (.90, .55, .050), (.80, .41, .022), (.92, .61, .10)]; poor = [(.66, .46, .17), (.50, .33, .12), (.72, .54, .24)]; dry = [(.26, .15, .06), (.36, .23, .10)]
    mats = []
    for c in good+poor+dry: m = mat_noise(tuple(v*.93 for v in c), c, 300); m['rough'] = .34 if c in good else .6; mats.append(m)
    core = mat_noise((.36, .20, .08), (.62, .44, .22), 420); o = [lathe([(cob_r(i/24)*.90 if i < 24 else .001, L*i/24) for i in range(25)], 40, core)]
    for x in o: x.data.transform(Matrix.Rotation(math.radians(-90), 4, 'X'))
    rows, per = 16, 36; buckets = {}
    for a_ in range(rows):
        a = 360/rows*a_+4
        if 110 < a % 360 < 250: continue                                        # the far side never shows
        for j in range(per):
            t = (j+.5+.25*(a_ % 2))/per
            if t > .985 or t < .10: continue
            q = math.radians(a+R(-.8, .8)); r = cob_r(t); z = t*L; f = noise.noise(Vector((a_*.33+kind*7, j*.19, 3)))+.35*noise.noise(Vector((a_*.9, j*.8, 9)))
            s, m = 1.0, R(0, 4)
            if kind == 2:
                if t > .94: s, m = R(.5, .8), R(3, 5)
            elif kind == 1:
                if f > .10+.10*(t < .3) or t > .86: continue
                if f > -.10: s, m = R(.55, .85), 4+R(0, 3)
            else:
                if f > -.22 and R(0, 1) > .07: continue
                s, m = R(.34, .6), 5+R(0, 4)
            w = 2*math.pi*r/rows*.53*min(1, s+.15); h = L/per*.53*min(1, s+.1); d = .0042*s
            buckets.setdefault(int(min(m, 8)), []).append((q, r*.93+d*.25, z, w, d, h))
    for m, l in buckets.items():
        V, F = [], []
        for q, r, z, w, d, h in l:
            k0 = len(V); n = 6; rings = 4                                       # a rounded brick: pushed-out ball
            for i in range(rings+1):
                p = math.pi/2*i/rings
                for k in range(n*2):
                    b = math.pi*k/n; sx, sz = math.cos(b), math.sin(b); e = (abs(sx)**3.2+abs(sz)**3.2)**(-1/3.2); c = math.cos(p)**.55; x, y_, up = sx*e*w*c, sz*e*h*c, d*math.sin(p)**.8
                    rr = r+up-(.0009*math.exp(-((x/w)**2+((y_-h*.15)/h)**2)*7) if i == rings else 0); V.append((rr*math.sin(q)+x*math.cos(q), z+y_, rr*math.cos(q)-x*math.sin(q)))
            for i in range(rings):
                for k in range(n*2): a0, b0 = k0+i*n*2+k, k0+i*n*2+(k+1) % (n*2); F.append((a0, b0, b0+n*2, a0+n*2))
        o.append(new_obj('k', V, F, None, mats[m]))
    return o

def strip(a0, a1, lift, mat, t0=.0, t1=1.0, tip=0.0, inner=False):
    """A piece of husk over the front between two angles (degrees from straight up), from the stalk to its point."""
    V, F, U = [], [], []; n, m = 60, 30; mid = (a0+a1)/2; sd = a0*.37
    for i in range(n+1):
        t = t0+(t1-t0)*i/n; sq = 1 if t < .80 else max(.03, 1-((t-.80)/(t1-.80))**2.2)
        for j in range(m+1):
            u = j/m; a = mid+(a0+(a1-a0)*u-mid)*sq+tip*max(0, t-.8)*60; q = math.radians(a)
            r = husk_r(t)+lift+.00042*math.cos(u*m*1.55)*(1 if not inner else .5)+.0009*noise.noise(Vector((u*3+sd, t*5, sd)))-.0012*(abs(2*u-1)**6)
            V.append((r*math.sin(q), t*TOP, r*math.cos(q))); U.append((u, t))
    for i in range(n):
        for j in range(m): k = i*(m+1)+j; F.append((k, k+1, k+m+2, k+m+1))
    return new_obj('strip', V, F, U, mat, solid=False)

def silk(cols, lush, sd):
    """A tuft out of the husk's point: fresh ones stand and fall over softly, dry ones hang in a tangle."""
    random.seed(sd); ms = [mat_noise(tuple(v*.8 for v in c), c, 90) for c in cols]; o = []; locks = [(R(-1, 1), R(.75, 1.1)) for _ in range(9)]
    for i in range(330 if lush else 240):
        k_, kl = locks[i % 9]; l = R(.042, .060)*kl*(1 if lush else .82); side = k_*.55+R(-.20, .20); x0 = R(-.0045, .0045); z0 = .003+R(0, .008); pts = []; w = R(0, 6.3)
        for k in range(11):
            t = k/10; a = side*(.35+(1.3 if lush else 2.0)*t**1.4); pts.append((x0+l*t*math.sin(a)*.9+.0012*math.sin(t*9+w)*t, TOP-.026+l*t*math.cos(a), z0+.004*math.sin(t*6+w)*t))
        o.append(tube(pts, [.00046*(1-.5*k/10) for k in range(11)], 4, ms[i % len(ms)], cap=False))
    return o

def ear():
    random.seed(12); mf.PPM = 1800; lay = {}
    green = mat_noise((.30, .40, .11), (.56, .63, .27), 1, 0, None, 1, (26, 1.6)); pale = mat_noise((.70, .72, .43), (.90, .90, .68), 1, 0, None, 1, (30, 1.3)); stem = mat_noise((.36, .45, .16), (.55, .62, .28), 60)
    for m in (green, pale, stem): m['rough'] = .62
    for k in (0, 1, 2): random.seed(20+k); lay[f'cob{k}'] = kernels(k)
    back = [strip(-178, 178, -.0012, pale, 0, .97)]; lay['back'] = back+[strip(-118, -72, .0006, green, 0, .93), strip(72, 118, .0006, green, 0, .93)]
    lay['stalk'] = [tube([(0, .012, 0), (0, -.008, 0), (.002, -.034, -.002)], [.0135, .0105, .0088], 20, stem)]+[strip(-88, 88, .0012, green, 0, .15)]
    for i, (a0, a1, lift) in enumerate([(-97, -24, .0012), (-37, 37, .0030), (24, 97, .0012)]): lay[f's{i}'] = [strip(a0, a1, lift, green, 0, 1, (-.5, 0, .5)[i])]; lay[f'i{i}'] = [strip(a0, a1, lift, pale, 0, 1, (-.5, 0, .5)[i], True)]
    lay['silk0'] = silk([(.60, .70, .22), (.74, .78, .34), (.50, .62, .16)], True, 1); lay['silk1'] = silk([(.62, .34, .14), (.78, .55, .25), (.50, .22, .10)], True, 2); lay['silk2'] = silk([(.16, .075, .03), (.25, .12, .05), (.10, .045, .02)], False, 3)
    light(); sc = bpy.context.scene
    for k in lay:
        for n, l in lay.items():
            for x in l: x.hide_render = n != k
        shot(k, 220, 500, (0, .124, 0), samples=70, zoom=1.5, quality=86)

def bucket():
    random.seed(5); mf.PPM = 700/.40
    b = put(asset('wooden_bucket_02', gain=1.25), 0, 0, 0); bpy.context.view_layer.update(); P = [b.matrix_world@v.co for v in b.data.vertices]; w = max(p.x for p in P)-min(p.x for p in P); cx = (max(p.x for p in P)+min(p.x for p in P))/2; cy = (max(p.y for p in P)+min(p.y for p in P))/2; print('BIT size', w, max(p.y for p in P)-min(p.y for p in P), max(p.z for p in P))
    k = .46/w; b.scale = (k,)*3; b.location = (-cx*k, -cy*k, 0); bpy.ops.mesh.primitive_plane_add(size=3); bpy.context.object.data.materials.append(mat_box('dirt', .5, (.85, .72, .58), 1, 1.1))
    husk = mat_noise((.42, .44, .17), (.66, .64, .34), 30)
    for _ in range(7): x, y = R(-.15, .15), R(-.10, .10); a = R(0, 6.3); l = R(.02, .05); leaf([(x+math.cos(a)*l*(t-1), y+math.sin(a)*l*(t-1), .030+.004*t*(2-t)+R(0, .002)) for t in (0, .5, 1, 1.5, 2)], [.0008, .0028, .0036, .0026, .0005], husk, .2)
    light(.85, 3.6); shot('bucket', 700, 500, (0, 0, 0), samples=110, zoom=1.5, alpha=False, quality=76)

def finds():
    mf.PPM = 1050; kit.ground_z = lambda x, y: 0; o = {'berries': scenes.berries(0, 0), 'wax': scenes.honeycomb(0, 0, rot=(0, 0, 15))}
    for x in o['berries']: m = x.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = 2; x.data.polygons.foreach_set('use_smooth', [True]*len(x.data.polygons))
    light()
    for k in o:
        for n, l in o.items():
            for x in (l if isinstance(l, list) else [l]): x.hide_render = n != k
        shot(k, 170, 150, samples=80, zoom=1.5)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7)
    {'bucket': bucket, 'ear': ear, 'finds': finds}[a[1]]()
