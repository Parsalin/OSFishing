"""The leech game's pictures ("Hold Still"): the edge of the bog we sit on, and our own bare right foot.
Nothing here goes in-world. The water and the leeches are drawn by the page (web/public/hud/bog.js).

    blender -b -P bog_film.py -- <_assets> bank|foot   -> web/public/img/gather/bog_<name>.webp
"""
import sys, os, math, random, tempfile, json, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, kit
from kit import *
import scenes, hush_film as hf, meadow_film as mf, corn_film as cf
from scenes import R

def shot(name, *a, **k): mf.shot('x_'+name, *a, **k); os.replace(os.path.join(mf.OUTDIR, f'hat_x_{name}.webp'), os.path.join(mf.OUTDIR, f'bog_{name}.webp'))

def bank():
    """Dark mud and moss at our feet: the page lets the water run over its far half."""
    mf.DOWN = 56; mf.PPM = 700/1.25; random.seed(5); V, F, U = [], [], []; n, m = 110, 50; W, D = 1.0, .44
    kit_z = lambda x, y: .030*fbm(x, y, 2.6, 3)+.011*fbm(x, y, 10, 5)-.06*max(0, y-.04)
    for j in range(m+1):
        for i in range(n+1): x, y = -W+2*W*i/n, -D+2*D*j/m; V.append((x, y, kit_z(x, y))); U.append((x*1.2, y*1.2))
    for j in range(m):
        for i in range(n): q = j*(n+1)+i; F.append((q, q+1, q+n+2, q+n+1))
    new_obj('mud', V, F, U, mat_uv(f'{kit.ASSETS}/brown_mud_03/diff.jpg', (.62, .58, .44), 1, 1.0), solid=False); old = kit.ground_z; kit.ground_z = kit_z
    scenes.rocks([(-.50, -.06, 0), (.52, -.10, 0), (.40, .02, 0), (-.36, .03, 0)], (.07, .12), (.72, .78, .58), sink=.03)
    mats = hf.leaf_mats()
    for _ in range(46): q = R(.03, .055); put(hf.dead_leaf(q, q*R(.26, .4), random.choice(mats), R(.1, .5), R(-.4, .4)), R(-.62, .62), R(-.24, .06), rot=(R(-14, 14), R(-14, 14), R(0, 360)), sink=.006)
    for i in range(60): x, y = R(-.62, .62), R(-.24, .10); q = R(.010, .05); put(lump((q, q*R(.5, .9), q*.10), .7, 3, mat_noise((.030, .040, .010), (.085, .105, .026), 130)), x, y, None, (0, 0, R(0, 360)), 1, q*.03)
    reed = mat_noise((.10, .15, .035), (.25, .30, .09), 12)
    for x, y, k in ((-.56, .03, 9), (.58, .05, 9), (-.47, -.16, 5)): scenes.blades(x, y, k, .30, reed, .008, .5, .05)
    kit.ground_z = old; cf.light(.7, 2.6); hf.lit(); shot('bank', 700, 220, (0, 0, 0), samples=90, zoom=1.5, alpha=False, quality=76)

def foot():
    """Our right foot as we see it, toes away from us. From MakeHuman's base body (CC0), like the hand. Foot length = 1."""
    D = f'{kit.ASSETS}/makehuman/'; sk = json.load(open(D+'default.mhskel')); W_ = json.load(open(D+'default_weights.mhw'))['weights']; P, F, body = [], [], False
    for l in open(D+'base.obj'):
        q = l.split()
        if not q: continue
        if q[0] == 'v': P.append(Vector(map(float, q[1:4])))
        elif q[0] == 'g': body = q[1] == 'body'
        elif q[0] == 'f' and body: F.append([int(x.split('/')[0])-1 for x in q[1:]])
    J = lambda b, e: sum((P[i] for i in sk['joints'][sk['bones'][b][e]]), Vector())/len(sk['joints'][sk['bones'][b][e]])
    o = J('foot.R', 'head'); toes = [b for b in sk['bones'] if re.match(r'toe1-\d.R', b)]; size = (J(sorted(toes)[-1], 'tail')-o).length*1.28
    def loc(v): d = (v-o)/size; return Vector((-d.x, d.z, d.y))
    leg = Matrix.Rotation(math.radians(52), 3, 'X'); acc = {}
    for b in W_:
        if b.endswith('.R') and re.match('foot|toe|lowerleg', b):
            for i, w in W_[b]: a = acc.setdefault(i, [0, 0]); a[b.startswith('lowerleg')] += w
    real = {i for f in F for i in f}; keep = {i: k for k, i in enumerate(i for i in acc if i in real and loc(P[i]).z < 1.5)}; V = []
    for i in keep: f, l = acc[i]; v = loc(P[i]); V.append((v*f+(leg @ v)*l)/(f+l))
    skin = mat_noise((.47, .225, .130), (.58, .30, .185), 5); h = new_obj('foot', V, [[keep[i] for i in f] for f in F if all(i in keep for i in f)], mat=skin); skin['rough'] = .5
    m = h.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = 2; apply(h); h.data.polygons.foreach_set('use_smooth', [True]*len(h.data.polygons))
    A, B = (lambda z: (lambda c: (sum(c, Vector())/len(c), c))([V[keep[i]] for i in keep if acc[i][1] > acc[i][0] and abs(loc(P[i]).z-z) < .07]))(.95), (lambda z: (lambda c: (sum(c, Vector())/len(c), c))([V[keep[i]] for i in keep if acc[i][1] > acc[i][0] and abs(loc(P[i]).z-z) < .07]))(1.4)
    ax = (B[0]-A[0]).normalized(); rad = sorted((v-B[0]-ax*(v-B[0]).dot(ax)).length for v in B[1])[len(B[1])*3//4]; den = mat_noise((.050, .075, .125), (.085, .120, .185), 130, 260, (.035, .050, .085)); den['rough'] = .9      # a rolled-up trouser leg
    prof = [(1.02, .02), (1.13, -.01), (1.20, .04), (1.21, .12), (1.18, .19), (1.13, .20), (1.17, .24), (1.20, .60), (1.24, 1.3)]; cuff = lathe([(rad*a, b) for a, b in prof], 64, den)
    for v in cuff.data.vertices: a = math.atan2(v.co.y, v.co.x); k = 1+.035*noise.noise(Vector((math.cos(a)*2, math.sin(a)*2, v.co.z*7)))+.012*math.sin(a*9+v.co.z*20); v.co.x *= k; v.co.y *= k
    cuff.data.transform(Matrix.Translation(A[0]+ax*.02) @ ax.to_track_quat('Z', 'Y').to_matrix().to_4x4())
    print('FOOT cuff', rad)
    ys = [v.co.y for v in h.data.vertices]; print('FOOT', min(ys), max(ys)); cf.light(.8, 3.0); mf.DOWN = 74; mf.PPM = 250; shot('foot', 360, 470, (-.13, -.28, 0), samples=110, zoom=1.6, quality=88)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7); mf.OUTDIR = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))
    {'bank': bank, 'foot': foot}[a[1]]()
