"""The beach game's pictures ("What the Wave Left"). Nothing here goes in-world. The page (web/public/hud/beach.js) puts them together.

    blender -b -P beach_film.py -- <_assets> <tmp> sand|dug|edges|things|crab   -> <tmp>/hat_*.webp
    python beach_film.py save <tmp>                                             -> web/public/img/gather/beach_*.webp

Seen from straight above. Shells are uncoloured here: the page tints them, all in the same colours, so a colour never gives one away.
"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))
CELL = 110

def film(assets, tmp, what):
    import math, random, tempfile; sys.path.insert(0, HERE); import bpy, kit, scenes, meadow_film as mf, hush_film as hf, clay_film as clf; globals().update({k: v for k, v in vars(kit).items() if k[0] != "_"}); from mathutils import Vector
    kit.start(assets, tempfile.mkdtemp(), 7); mf.OUTDIR = tmp; mf.DOWN = 89; random.seed(5); R = random.uniform
    wipe = lambda: [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type == 'MESH']
    if what in ('sand', 'dug'):
        mf.PPM = 700; n, m = 420, 300; V, F = [], []; dug = what == 'dug'
        for j in range(m+1):
            for i in range(n+1):
                x, y = (i/n-.5)*1.06, (j/m-.5)*.78
                z = .016*fbm(x, y, 2.2, 3)+.0022*math.sin(y*46+5*fbm(x, y, 3, 8))*(.5+fbm(x, y, 2, 5))
                if dug: z += .0020*math.sin(x*190+y*60+9*fbm(x, y, 4, 2))*(.5+.8*fbm(x, y, 7, 4))+.0062*fbm(x, y, 26, 6)
                V.append((x, y, z))
        for j in range(m):
            for i in range(n): k = j*(n+1)+i; F.append((k, k+1, k+n+2, k+n+1))
        new_obj('sand', V, F, mat=mat_box('damp_beach_sand', .8, (1.34, 1.16, .92) if not dug else (.98, .83, .65), 1.0, 1.25), solid=False); clf.light(); hf.lit(); mf.shot('sand' if not dug else 'dug', 700, 500, (0, 0, 0), samples=70, alpha=False, quality=90)
        return
    mf.PPM = 1000
    def shell(jag, ridge, seed, gone=None, ears=True):
        """A scallop, hinge towards us. jag 0-4: chips out of its edge. ridge 0-3: how far out its ridges run. gone: a part broken off (from, to, how deep)."""
        rnd = random.Random(seed); L = .088; n, m = 240, 44; ribs = 13; V, F, C = [], [], []; top = math.radians(63)
        cuts = []; a = -1.1
        while a < 1.1: cuts.append((a, rnd.uniform(.15, 1))); a += rnd.uniform(.05, .20)
        def chip(q):
            for (a, d), (b, e) in zip(cuts, cuts[1:]):
                if a <= q < b: return d+(e-d)*(q-a)/(b-a)
            return .5
        reach = (0, .70, .86, 1.2)[ridge]
        for j in range(m+1):
            for i in range(n+1):
                q = (i/n*2-1)*top; t = j/m; full = L*math.cos(q)**.62; r = full*(1+(.014*math.cos(ribs*2*math.pi*(i/n)) if ridge == 3 else 0))*(1-.062*jag*chip(q))
                if gone and gone[0] < q < gone[1]: r *= gone[2]+.12*chip(q*1.7)
                r *= t; s = r/full; wave = math.cos(ribs*2*math.pi*(i/n)); k = max(0, min(1, (reach+.05*math.sin(q*9+seed)-s)/.10)) if ridge else 0; h = .020*math.sin(math.pi*min(1, .10+.82*s))*(1-.4*math.sin(q)**2)+.0018*wave*k*min(1, s*3)
                V.append((r*math.sin(q), r*math.cos(q)-L*.5, h)); band = .5+.5*math.sin(s*23+.6*math.sin(q*3+seed)); g = (.80-.16*band-.10*(1-wave)*.5*k)*(1-.10*rnd.random()); C.append((g, g*.97, g*.92, 1))
        for j in range(m):
            for i in range(n): k = j*(n+1)+i; F.append((k, k+1, k+n+2, k+n+1))
        o = paint('shell', V, F, C)
        if ears: V = [(-.019, -L*.5-.002, .002), (.019, -L*.5-.002, .002), (.013, -L*.5+.018, .006), (-.013, -L*.5+.018, .006)]; paint('ears', V, [(0, 1, 2, 3)], [(.68, .66, .62, 1)]*4)
    def paint(name, V, F, C, rough=.5):
        me = bpy.data.meshes.new(name); me.from_pydata([Vector(v) for v in V], [], F); ca = me.color_attributes.new('c', 'FLOAT_COLOR', 'POINT'); [setattr(ca.data[i], 'color', c) for i, c in enumerate(C)]; [setattr(p, 'use_smooth', True) for p in me.polygons]
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); q = bpy.data.materials.new('p'); q.use_nodes = True; b = next(x for x in q.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'); n = q.node_tree.nodes.new('ShaderNodeVertexColor'); n.layer_name = 'c'; q.node_tree.links.new(n.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = rough; me.materials.append(q); return o
    def go(name, w=CELL, h=CELL, at=(0, 0, 0)): clf.light(); mf.shot(name, w, h, at, samples=70, zoom=2)
    if what == 'edges':
        for j in range(5):
            for r in range(4): wipe(); shell(j, r, 3+j*4+r); go(f'e{j}{r}')
    if what == 'things':
        wipe(); shell(0, 3, 2); go('t0')
        wipe(); shell(3, 3, 5, (-.05, 1.3, .48)); go('t1'); wipe(); shell(4, 2, 9, (-1.3, -.25, .36)); go('t2')
        for i, s in ((3, (.040, .030, .016)), (4, (.033, .036, .018))): wipe(); put(lump(s, .20, 5, mat_noise((.50, .48, .45), (.74, .72, .68), 45)), 0, 0, 0); clf.light(); hf.lit(); mf.shot(f't{i}', CELL, CELL, samples=70, zoom=2)
        wipe(); c = mat_noise((.03, .24, .17), (.10, .46, .34), 40); c['rough'] = .25; put(lump((.019, .014, .007), .22, 4, c), 0, 0, 0); clf.light(); hf.lit(); mf.shot('t5', CELL, CELL, samples=70, zoom=2)
        wipe(); scenes.ground_z = kit.ground_z = lambda x, y: 0; [o.data.transform(Matrix.Scale(.32, 4)) for o in scenes.seaweed_green(0, 0)]; clf.light(); hf.lit(); mf.shot('t6', CELL, CELL, samples=70, zoom=2)
    if what == 'crab':
        col = mat_noise((.50, .17, .06), (.74, .34, .15), 90); pale = mat_noise((.72, .46, .28), (.84, .62, .44), 60); dark = mat_noise((.01, .01, .01), (.02, .02, .02), 20); dark['rough'] = .1; wipe(); h = scenes.Heap(); h.ball(Vector((0, 0, 0)), 1, 48, 24)
        h.V = [Vector((v.x*(.0200-.0035*v.y), v.y*.0150, v.z*.0075+.0012*math.sin(v.x*7)*math.cos(v.y*6))) for v in h.V]; h.done('body', col)
        for s in (-1, 1):
            tube([Vector((s*.006, .0125, .003)), Vector((s*.0068, .0185, .008))], [.0012, .0010], 8, col); e = scenes.Heap(); e.ball(Vector((s*.0070, .0196, .0085)), .0021, 14, 8); e.done('eye', dark)
            tube(spline([Vector((s*.016, .008, 0)), Vector((s*.027, .013, 0)), Vector((s*.027, .022, .001))], 12), [.0030-.0004*math.sin(i*.3) for i in range(12)], 10, col)
            k = 1.25 if s > 0 else .9; c = scenes.Heap(); c.ball(Vector((0, 0, 0)), 1, 24, 14); c.V = [Vector((s*.0255+v.x*.0055*k, .0265+v.y*.0078*k, v.z*.0042)) for v in c.V]; c.done('claw', col)
            for a, b in ((-.0042, -.0010), (.0040, .0012)): tube(spline([Vector((s*.0255+a*k, .0300, 0)), Vector((s*.0255+a*1.25*k, .0300+.007*k, 0)), Vector((s*.0255+b*k, .0300+.0125*k, 0))], 8), [.0024*k*(1-i/8.5) for i in range(8)], 8, pale)
        clf.light(); hf.lit(); mf.PPM = 1500; mf.shot('crab', 110, 110, (0, .007, 0), samples=100, zoom=2)

def save(tmp):
    import random, math
    from PIL import Image, ImageFilter, ImageEnhance, ImageChops
    P = lambda n: Image.open(os.path.join(tmp, f'hat_{n}.webp')); S = lambda im, n, q=86: im.save(os.path.join(OUT, f'beach_{n}.webp'), quality=q, method=6)
    S(P('sand').convert('RGB'), 'sand', 72); S(P('dug').convert('RGB'), 'dug', 72); c = CELL*2
    e = Image.new('RGBA', (c*5, c*4)); [e.paste(P(f'e{j}{r}').convert('RGBA'), (c*j, c*r)) for j in range(5) for r in range(4)]; S(e, 'edges')
    t = Image.new('RGBA', (c*7, c)); [t.paste(P(f't{i}').convert('RGBA'), (c*i, 0)) for i in range(7)]; S(t, 'things'); S(P('crab').convert('RGBA'), 'crab')
    # foam: the gaps between bubbles of three sizes, and it repeats
    n = 256; rnd = random.Random(4); out = Image.new('L', (n, n)); px = [0.0]*(n*n)
    for count, v in ((70, .75), (260, .5)):
        pts = [(rnd.random()*n, rnd.random()*n) for _ in range(count)]; cell = n/8; grid = {}
        for p in pts: grid.setdefault((int(p[0]//cell), int(p[1]//cell)), []).append(p)
        for y in range(n):
            for x in range(n):
                gx, gy = int(x//cell), int(y//cell); d = sorted(math.hypot((x-a+n/2) % n-n/2, (y-b+n/2) % n-n/2) for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b in grid.get(((gx+i) % 8, (gy+j) % 8), ()))[:2]
                if len(d) == 2: w = d[1]-d[0]; px[y*n+x] = max(px[y*n+x], v*max(0, 1-w/(5.5 if count < 100 else 3)))
    out.putdata([int(255*min(1, p)) for p in px]); w = Image.new('RGBA', (n, n), (255, 255, 255, 0)); w.putalpha(out.filter(ImageFilter.GaussianBlur(.7))); S(w, 'foam', 80)
    q = Image.new('RGB', (1540, 1900), (150, 120, 85)); q.paste(P('sand').convert('RGB').resize((770, 550)), (0, 0)); q.paste(P('dug').convert('RGB').resize((770, 550)), (770, 0)); q.paste(e, (0, 560), e); q.paste(t, (0, 1450), t); k = P('crab').convert('RGBA'); q.paste(k, (1200, 600), k); q.paste(w, (1200, 900), w); q.save(os.path.join(tmp, 'q3.png'))

if __name__ == '__main__' and '--' in sys.argv: film(*sys.argv[sys.argv.index('--')+1:])
elif __name__ == '__main__': save(*sys.argv[2:])
