"""The beeswax game's pictures ("A Little Smoke"): one sheet of comb in three states, the dark inside of the hive, a bee. Nothing here goes in-world.
The page (web/public/hud/hive.js) cuts the comb out of these cell by cell, so warp() and CELL must be the same there.

    blender -b -P hive_film.py -- <_assets> old|honey|new|back|bee   -> web/public/img/gather/hive_<name>.webp
"""
import sys, os, math, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, kit
from kit import *
import hush_film as hf, meadow_film as mf, clay_film as clf
from scenes import R
CELL = 13.0                                    # px, the middle of a cell to its corner
def shot(name, *a, **k): mf.shot('y_'+name, *a, **k); os.replace(os.path.join(mf.OUTDIR, f'hat_y_{name}.webp'), os.path.join(mf.OUTDIR, f'hive_{name}.webp'))
def warp(x, y): return x+5*math.sin(y/61+.7)+3*math.sin(x/47+y/83), y+5*math.sin(x/73)+3*math.sin(y/39+x/95)
P = lambda x, y, d: ((x-350)/700, -d, (250-y)/700)

def comb(kind):
    """The whole sheet, upright, looking at us. kind: old (dark, used), honey (full, most of it under lids), new (pale, thin, open)."""
    deep = .020; walls = {'old': mat_noise((.200, .088, .022), (.36, .180, .050), 40), 'honey': mat_noise((.50, .25, .050), (.70, .42, .12), 45), 'new': mat_noise((.90, .80, .56), (.98, .92, .73), 30)}[kind]
    floor = {'old': mat_noise((.050, .020, .008), (.115, .048, .016), 30), 'honey': mat_noise((.42, .130, .006), (.66, .27, .015), 25), 'new': mat_noise((.74, .61, .36), (.88, .76, .51), 30)}[kind]
    lid = mat_noise((.50, .235, .035), (.72, .40, .09), 60); floor['rough'] = .12 if kind == 'honey' else .6; walls['rough'] = .5; thick = {'old': .80, 'honey': .78, 'new': .86}[kind]
    V, F, MI = [], [], []; s3 = math.sqrt(3); random.seed(4)
    for j in range(-2, 30):
        for i in range(-2, 34):
            cx, cy = (i+.5*(j % 2))*CELL*s3, j*CELL*1.5; n = noise.noise(Vector((cx/90, cy/90, 3))); rise = .004*noise.noise(Vector((cx/130, cy/130, 9)))
            lidded = kind == 'honey' and n > -.22; b = len(V); hgt = .0016*R(-1, 1)
            rings = [(1, 0), (.985, 0), (thick, 0+hgt), (thick-.02, -.0022 if lidded else (-deep*.55 if kind == 'honey' else -deep*R(.75, 1)))]
            for r, d in rings:
                for k in range(6): a = math.radians(60*k+30); x, y = warp(cx+r*CELL*math.cos(a), cy+r*CELL*math.sin(a)); V.append(P(x, y, d+rise))
            for l in range(3):
                for k in range(6): q = (k+1) % 6; F.append((b+l*6+k, b+l*6+6+k, b+l*6+6+q, b+l*6+q)); MI.append(0)
            m = len(V); x, y = warp(cx, cy); V.append(P(x, y, rise+rings[3][1]+(R(.0018, .0042) if lidded else (.0012 if kind == 'honey' else -.002))))
            for k in range(6): F.append((b+18+k, m, b+18+(k+1) % 6)); MI.append(2 if lidded else 1)
    o = new_obj('comb', V, F, mat=walls, smooth=False, solid=False); o.data.materials.append(floor); o.data.materials.append(lid)
    for p, m in zip(o.data.polygons, MI): p.material_index = m; p.use_smooth = m == 2
    clf.light(); hf.lit(); shot(kind, 700, 500, (0, 0, 0), samples=90, zoom=1.5, alpha=False, quality=76)

def back():
    """The far wall of a straw hive: thick coils, in shadow."""
    straw = mat_noise((.11, .062, .020), (.28, .175, .066), 60, grain=(9, 260)); straw['rough'] = .8; random.seed(2); V, F = [], []; n, m = 260, 190
    for j in range(m+1):
        for i in range(n+1):
            x, y = -40+780*i/n, -40+580*j/m; row = (y+14*math.sin(x/230+1))/33; f = row % 1
            V.append(P(x, y, .020*math.sqrt(max(0, 1-(2*f-1)**2))+.0032*noise.noise(Vector((x/5, row//1*9, y/60)))+.004*noise.noise(Vector((x/70, y/70, 4)))))
    for j in range(m):
        for i in range(n): q = j*(n+1)+i; F.append((q, q+n+1, q+n+2, q+1))
    new_obj('back', V, F, mat=straw, solid=False); clf.light(); hf.lit(); shot('back', 700, 500, (0, 0, 0), samples=70, zoom=1, alpha=False, quality=60)

def bee():
    """Seen from above, head to the right. No wings: the page draws those, so they can whirr."""
    dark = mat_noise((.030, .017, .010), (.075, .042, .020), 60); fur = mat_noise((.34, .19, .062), (.62, .40, .16), 300); gold = mat_noise((.36, .165, .030), (.58, .31, .07), 120); dark['rough'] = .35; gold['rough'] = .4; random.seed(1)
    def ball(x, sx, sy, sz, m, rough=.0): return put(lump((sx, sy, sz), rough, 3, m, 9), x, 0, 0)
    for i in range(6):                                                   # the tail end, ring by ring
        t = i/5; r = .0098*math.sqrt(max(.06, 1-(t*1.03-.34)**2*1.55)); o = ball(-.0055-t*.0205, .0040, r, r, gold if i % 2 == 0 and i < 5 else dark)
    ball(.0035, .0084, .0088, .0088, fur, .10); ball(.0138, .0046, .0064, .0062, dark)
    for s in (1, -1):
        tube([(.0172, -.001, s*.0016), (.0212, -.003, s*.0042), (.0250, -.002, s*.0056)], .00055, 5, dark)
        for x, e, k in ((.0070, .0125, .0150), (.0035, .0010, .0170), (-.0005, -.0110, .0175)): tube([(x, .002, s*.0060), ((x+e)/2+.001, -.001, s*.0125), (e, .003, s*k)], [.0011, .0009, .0005], 5, dark)
    fl = mat_noise((.50, .31, .11), (.76, .54, .25), 300)
    for _ in range(420):                                                 # fur on its back
        a, b = R(0, 6.28), R(0, 1.35); d = Vector((math.cos(a)*math.sin(b), -math.cos(b), math.sin(a)*math.sin(b))); p = Vector((.0035+d.x*.0082, d.y*.0086, d.z*.0086)); q = p+(d+Vector((R(-.5, .5), 0, R(-.5, .5))))*.0024; tube([p, q], [.00028, .00008], 3, fl)
    clf.light(); hf.lit(); shot('bee', 44, 32, (-.002, 0, 0), samples=120, zoom=3, quality=90)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7); mf.PPM = clf.PPM; mf.DOWN = 0; mf.OUTDIR = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather')); w = a[1]
    back() if w == 'back' else bee() if w == 'bee' else comb(w)
