"""The shrimp game's pictures ("Feel the Line"): the bank we stand on, the trap, and what can come up in it.
Nothing here goes in-world. The water and the rope are drawn by the page (web/public/hud/rope.js).

    blender -b -P rope_film.py -- <_assets> bank|trap|bits   -> web/public/img/gather/rope_<name>.webp
"""
import sys, os, math, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, kit
from kit import *
import scenes, hush_film as hf, meadow_film as mf, corn_film as cf
from scenes import R
mf.PPM = 700/1.25

def shot(name, *a, **k): mf.shot('x_'+name, *a, **k); os.replace(os.path.join(mf.OUTDIR, f'hat_x_{name}.webp'), os.path.join(mf.OUTDIR, f'rope_{name}.webp'))

def bank():
    """Wet sand seen from where we kneel: the page lets the water run over its far half."""
    mf.DOWN = 52; random.seed(12); V, F, U = [], [], []; n, m = 90, 44; W, D = 1.0, .44
    kit_z = lambda x, y: .020*fbm(x, y, 2.2, 3)+.006*fbm(x, y, 9, 5)-.05*max(0, y-.05)
    for j in range(m+1):
        for i in range(n+1): x, y = -W+2*W*i/n, -D+2*D*j/m; V.append((x, y, kit_z(x, y))); U.append((x*1.1, y*1.1))
    for j in range(m):
        for i in range(n): q = j*(n+1)+i; F.append((q, q+1, q+n+2, q+n+1))
    tex = next(p for p in (f'{kit.ASSETS}/damp_beach_sand/diff.jpg',) if os.path.exists(p)); new_obj('sand', V, F, U, mat_uv(tex, (1, .93, .80), 1, 1.0), solid=False)
    old = kit.ground_z; kit.ground_z = kit_z
    scenes.seaweed(-.44, -.10, 20, .10); scenes.seaweed(.50, .02, 14, .08); scenes.rope_coil(.33, -.20, r=.085)
    for _ in range(26): s = R(.006, .020); put(lump((s, s*R(.7, 1), s*.55), .25, 2, mat_noise(*random.choice([((.20, .19, .17), (.36, .34, .30)), ((.42, .36, .27), (.58, .50, .38))]), 40)), R(-.62, .62), R(-.22, .22), None, (0, 0, R(0, 360)), 1, .004)
    put(asset('lambis_shell', tris=900), -.17, -.17, rot=(0, 0, 200), scale=.45, sink=.005); kit.ground_z = old
    cf.light(.75, 3.0); hf.lit(); shot('bank', 700, 210, (0, 0, 0), samples=90, zoom=1.5, alpha=False, quality=76)

def trap():
    """The trap alone, its opening towards us. Its wire lets what is inside show through: the page draws that first."""
    mf.DOWN = 50; net_tex('wire', 18, .13, (.42, .40, .34)); gr, solids, greens, o = scenes.shrimp_trap()
    for x in list(bpy.data.objects):
        if x.type == 'MESH' and x not in solids['Trap'] and x not in greens['Trap'][0][1]: bpy.data.objects.remove(x)
    keep = solids['Trap'][:-1]; bpy.data.objects.remove(solids['Trap'][-1])
    s = finish('film', None, {'Trap': keep}, {'Trap': greens['Trap']}, {'Trap': 1024}); t = s['Trap']; t.rotation_euler.z = math.radians(-24-62); bpy.context.view_layer.update()
    P = [t.matrix_world @ v.co for v in t.data.vertices]; c = [(min(p[i] for p in P)+max(p[i] for p in P))/2 for i in range(3)]; t.location = (-c[0], -c[1], -min(p.z for p in P))
    cf.light(.8, 3.2); mf.PPM = 700/1.25; shot('trap', 340, 360, (0, 0, .105), samples=110, zoom=1.6, quality=88)

def shrimp():
    """Closer up than the ones in the scene: rings round its body, legs, eyes and long feelers."""
    m = mat_noise((.62, .40, .30), (.80, .58, .46), 60, 300, (.50, .24, .16)); m['rough'] = .28; n = 40; pts, rad = [], []
    for i in range(n): u = i/(n-1); q = math.radians(-30+205*u); r = .030-.006*u; pts.append((r*math.cos(q), r*math.sin(q), .009)); rad.append((.0030+.0085*math.sin(math.pi*min(1, u*1.5+.10))**.7 if u < .6 else .0113*(1-(u-.6)/.4)**.75+.0016)*(1+.07*abs(math.sin(u*26))))
    o = [tube(pts, rad, 18, m)]; e = Vector(pts[-1]); h = Vector(pts[0]); thin = mat_noise((.56, .26, .17), (.72, .40, .28), 60); thin['rough'] = .35
    for k in (-48, -16, 16, 48): d = Vector((math.cos(math.radians(-78+k)), math.sin(math.radians(-78+k)), 0)); o.append(leaf([e, e+d*.009, e+d*.019], [.0016, .0046, .0014], m, .15))
    for i in range(9): u = .10+.07*i; q = math.radians(-30+205*u); a = Vector((.022*math.cos(q), .022*math.sin(q), .006)); c = Vector((-math.cos(q+.5), -math.sin(q+.5), 0)); o.append(tube([a, a+c*.007+Vector((0, 0, -.001)), a+c*.014+Vector((.002, -.001, -.003))], [.0011, .0009, .0004], 5, thin))
    for s, b in ((.004, .05), (-.003, -.03)): o.append(tube([h, h+Vector((.016, -.018, s)), h+Vector((.012+b*.4, -.045, s)), h+Vector((b, -.068+abs(b)*.3, s))], [.0009, .0007, .0005, .0002], 4, thin))
    dark = mat_noise((.01, .01, .01), (.03, .03, .03), 5); dark['rough'] = .08
    for z in (.0155, .005): put(lump((.0024,)*3, .02, 2, dark), h.x+.0018, h.y+.005, z)
    return join(o)

def bits():
    cf.light(.8, 3.2); mf.DOWN = 58; kit.ground_z = lambda x, y: 0
    def one(name, f, w, h, ppm, z=0):
        for x in list(bpy.data.objects):
            if x.type == 'MESH': bpy.data.objects.remove(x)
        f(); hf.lit(); mf.PPM = ppm; shot(name, w, h, (0, 0, z), samples=90, zoom=2, quality=88)
    random.seed(3); one('shrimp', shrimp, 130, 150, 1000)
    one('shell', lambda: put(asset('lambis_shell', tris=6000), 0, 0, rot=(0, 0, 70), scale=.8), 110, 100, 700, .02)
    one('clay', lambda: scenes.clay_lump(0, 0), 110, 100, 620, .02)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7); mf.OUTDIR = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))
    {'bank': bank, 'trap': trap, 'bits': bits}[a[1]]()
