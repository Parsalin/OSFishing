"""The gathering spots. Run one (from this folder):
  blender -b -P scenes.py -- <assets folder> <scene name> [draft]
Writes <scene>/<scene>.dae, its textures and preview pictures.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import kit
R = random.uniform

def ring(n, r0, r1, a0=0, a1=360, cx=0, cy=0):
    """n random places between two distances round the scene's middle."""
    for i in range(n):
        a = math.radians(a0+(a1-a0)*(i+R(.15, .85))/n); d = R(r0, r1); yield cx+d*math.cos(a), cy+d*.85*math.sin(a), math.degrees(a)

def scatter(aid, names, places, scale=(.8, 1.1), sink=.008, tilt=6, tris=None):
    return [put(asset(aid, random.choice(names), tris), x, y, rot=(R(-tilt, tilt), R(-tilt, tilt), R(0, 360)), scale=R(*scale), sink=sink)
            for x, y, _ in places]

def clods(n, mat, r0, r1, size=(.005, .018), cx=0, cy=0):
    return [put(lump((s, s*R(.8, 1.2), s*R(.55, .8)), .75, 1 if s < .016 else 2, mat, 3.5), x, y, rot=(0, 0, R(0, 360)), sink=s*.3)
            for x, y, _ in ring(n, r0, r1, cx=cx, cy=cy) for s in [R(*size)]]

def stones(n, r0, r1, scale=(.5, .9), tint=(.9, .88, .84), a0=0, a1=360):
    return [put(asset('rock_moss_set_02', 'rock_moss_set_02_rock'+random.choice(['07', '08', '09', '10', '11', '12', '13']), 110, tint, .5, 1.1), x, y, rot=(R(-20, 20), R(-20, 20), R(0, 360)), scale=(k, k, k*.75), sink=.012)
            for x, y, _ in ring(n, r0, r1, a0, a1) for k in [.055*R(*scale)]]

def surf(x, y, objs):
    """Height of the top of these objects, or of the ground."""
    best = kit.ground_z(x, y)
    for o in objs:
        h, loc, _, _ = o.ray_cast(Vector((x, y, 2)), Vector((0, 0, -1)))
        if h: best = max(best, loc.z)
    return best

def clay_chunk(x, y, size, mat, z=None):
    """A torn handful: flat cuts and ridges, not a pebble."""
    o = lump((size, size*.82, size*.6), .5, 3, mat, 3.4)
    for _ in range(4):                                       # slice marks from fingers or a blade
        n = Vector((R(-1, 1), R(-1, 1), R(-.1, 1))).normalized(); d = size*R(.42, .6)
        for v in o.data.vertices:
            e = v.co.dot(n)-d
            if e > 0: v.co -= n*e*.92
    return put(o, x, y, z, rot=(0, 0, R(0, 360)), sink=size*.15 if z is None else 0)

def clay_lump(x, y, s=1):
    m = mat_box('clay_plaster', .28, (1, .88, .80), .62, .92)
    return [clay_chunk(x, y, .052*s, m), clay_chunk(x+.068*s, y+.03*s, .032*s, m), clay_chunk(x+.02*s, y-.06*s, .024*s, m)]

def worm_patch():
    def h(x, y):
        z = bump(x, y, .05, 0, .75, .1) - bump(x, y, 0, 0, .17, .075) + bump(x, y, .24, .2, .2, .06) + bump(x, y, .27, -.16, .2, .05) + bump(x, y, .0, .34, .17, .03)
        return z + .016*fbm(x, y, 7, 5)
    gr = ground('farm_soil', h, .8, tex2='mud_forest', mask=lambda x, y: min(1, max(0, 1.6-math.hypot(x, y)/.24)), relief=.03, tint=(.8, .74, .68), sat=.85)
    soil = mat_box('farm_soil', .35, (.72, .64, .57), .85); dark = mat_box('mud_forest', .5)
    base = clods(75, soil, .17, .4) + clods(45, dark, .05, .24, (.004, .013)) + clods(9, soil, .2, .36, (.02, .03)) + stones(6, .5, .68)
    tool = [put(asset('trowel_01', tris=1200), .17, -.17, rot=(58, 6, -50), sink=.075)]      # hidden while someone holds one
    base.append(put(asset('dry_branches_medium_01', 'dry_branches_medium_01_c', 300), .32, .5, rot=(0, 0, 75), scale=.5, sink=.02))
    worm = mat_noise((.235, .088, .066), (.36, .155, .12), 60, 22, (.16, .055, .042)); bait = []
    for x, y, a, n in [(-.05, .05, 20, .13), (.05, -.04, 100, .12), (-.07, -.06, 200, .1), (.05, .09, 320, .11), (0, 0, 150, .12), (.13, .03, 60, .09)]:
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); s = Vector((-d.y, d.x, 0)); p = Vector((x, y, 0)); pts = []
        for i in range(6): q = p + d*n*(i/5-.5) + s*R(-.022, .022); q.z = kit.ground_z(q.x, q.y)+.009; pts.append(q)
        pts[0].z -= .025; pts = spline(pts, 22)                                    # one end still in the soil
        bait.append(tube(pts, [.005*(1-.55*abs(2*i/21-1)**4)*(1.18 if 5 <= i <= 7 else 1) for i in range(22)], 7, worm))
    plants = [('shrub_sorrel_01', scatter('shrub_sorrel_01', ['shrub_sorrel_01_'+c for c in 'abde'], ring(9, .42, .66), (1.3, 2), tris=340)),
              ('dandelion_01', scatter('dandelion_01', ['dandelion_01_c_LOD0', 'dandelion_01_e_LOD0'], [(.55, .36, 0), (-.25, -.55, 0), (.6, -.3, 0)], (.9, 1.2), tris=700)),
              ('grass_medium_02', scatter('grass_medium_02', ['grass_medium_02_a', 'grass_medium_02_b'], ring(9, .58, .72), (.7, 1.1), tris=300))]
    return gr, {'Base': base, 'Tool': tool, 'Item': bait, 'Find_Clay': clay_lump(.2, .13)}, {'Plants': plants}, {}

def hand_trowel():
    """The trowel on its own, to hold: blade along +X, handle along -X, its face up."""
    return None, {'Trowel': [put(asset('trowel_01', tris=1200), 0, 0, 0)]}, {}, {}

# ---------------------------------------------------------------- things several scenes share
def honeycomb(x, y, rows=5, cols=8, size=.011, rot=(0, 0, 0), z=None, sink=0, seed=1):
    """A torn piece of comb with real cells."""
    wax = mat_noise((.50, .25, .04), (.72, .42, .10), 45); honey = mat_noise((.42, .13, .006), (.62, .25, .012), 25); V, F, MI = [], [], []; h = size*1.5
    for j in range(rows):
        for i in range(cols):
            cx, cy = (i+.5*(j % 2)-cols/2)*size*1.732, (j-rows/2)*size*1.5
            if math.hypot(cx/(cols*size*.9), cy/(rows*size*.85)) + .22*noise.noise(Vector((cx*40+seed, cy*40, seed))) > 1: continue
            b = len(V)
            for r, z_ in ((1, 0), (1, h), (.8, h), (.76, h*(.72 if noise.noise(Vector((cx*30, cy*30, seed+4))) > -.25 else .2))):
                for k in range(6): a = math.radians(60*k+30); V.append((cx+r*size*math.cos(a), cy+r*size*math.sin(a), z_+.002*noise.noise(Vector((cx*60, cy*60, 0)))))
            for l in range(3):
                for k in range(6): q = (k+1) % 6; F.append((b+l*6+k, b+l*6+q, b+l*6+6+q, b+l*6+6+k)); MI.append(0)
            F.append(tuple(b+18+k for k in range(6))); MI.append(1); F.append(tuple(b+5-k for k in range(6))); MI.append(0)
    o = new_obj('comb', V, F, mat=wax, smooth=False, solid=False); o.data.materials.append(honey)
    for p, m in zip(o.data.polygons, MI): p.material_index = m
    return [put(o, x, y, z, rot, sink=sink)]

def berries(x, y, n=12, spread=.035, r=.0085, z=None):
    m = mat_noise((.42, .012, .02), (.66, .04, .035), 50); out = []
    for i in range(n):
        a = R(0, 6.28); d = spread*math.sqrt(i/n); px, py = x+d*math.cos(a), y+d*math.sin(a); s = r*R(.85, 1.1)
        out.append(put(lump((s, s, s*.95), .05, 2 if n < 15 else 1, m), px, py, None if z is None else z+(.011 if i < n/3 else 0)+s, sink=.001 if i >= n/3 else -.011))
    return out

def herb_bunch(x, y, rot=30):
    """Cut stems lying together, tied with string."""
    g = [put(asset('shrub_03', 'shrub_03_'+c, 420), x+R(-.012, .012), y+R(-.012, .012), rot=(84+R(-5, 5), R(-15, 15), rot+R(-12, 12)), scale=.75, sink=.01) for c in 'cdc']
    return [('shrub_03', g)]

def strand(x, y, a, n=.3, w=.006, mat=None):
    """One limp, crinkled ribbon of weed."""
    d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); s = Vector((-d.y, d.x, 0)); pts = []
    for i in range(7): q = Vector((x, y, 0))+d*n*(i/6-.5)+s*R(-.035, .035); q.z = kit.ground_z(q.x, q.y)+.004+R(0, .016); pts.append(q)
    pts = [p+s*.004*math.sin(i*2.1+x*90)+Vector((0, 0, .003*math.sin(i*1.7+y*70))) for i, p in enumerate(spline(pts, 20))]
    return leaf(pts, [w*(.35+.75*math.sin(math.pi*(i+.8)/20.6))*R(.65, 1.25) for i in range(20)], mat, .5)

def seaweed(x, y, n=14, spread=.1, long=.28, cols=((.022, .026, .007), (.075, .07, .018))):
    m = mat_noise(*cols, 45); a = R(-30, 30)
    return [strand(x+random.gauss(0, spread*.5), y+random.gauss(0, spread*.4), a+random.gauss(0, 30), long*R(.5, 1.2), R(.0035, .0075), m) for _ in range(n)]

def blades(x, y, n, h, mat, w=.011, lean=.3, spread=.07):
    """Reeds and maize leaves: long blades curving out from one foot."""
    out = []
    for _ in range(n):
        a = R(0, 6.28); l = h*R(.65, 1.05); k = lean*R(.3, 1.2)*l; fx, fy = x+R(-spread, spread), y+R(-spread, spread); z = kit.ground_z(fx, fy)-.02
        pts = [(fx+k*t*t*math.cos(a), fy+k*t*t*math.sin(a), z+l*(t-.18*t**3)) for t in [i/8 for i in range(9)]]
        out.append(leaf(pts, [w*(1-(i/8)**2.5*.95) for i in range(9)], mat, .3))
    return out

def rocks(places, scale=(.1, .16), tint=(.95, .95, .9), sat=.9, tris=260, sink=.04, squash=.75):
    return [put(asset('rock_moss_set_02', 'rock_moss_set_02_rock'+random.choice(['07', '08', '09', '10', '12']), tris, tint, sat), x, y, rot=(R(-12, 12), R(-12, 12), R(0, 360)), scale=(s, s, s*squash), sink=sink)
            for x, y, _ in places for s in [R(*scale)]]

def grass(places, kinds='abc', scale=(.8, 1.2), tris=300):
    return ('grass_medium_02', scatter('grass_medium_02', ['grass_medium_02_'+c for c in kinds], places, scale, tris=tris))

# ---------------------------------------------------------------- the straw hat
def straw_skin():
    """Plaited straw: eight sewn rounds of braid up, a strand pattern across. Tiles both ways."""
    n = 1024; v, u = np.meshgrid((np.arange(n)+.5)/n*8, (np.arange(n)+.5)/n*16, indexing='ij'); row = v.astype(int); w = (v % 1)*2-1; rng = np.random.default_rng(5)
    def plait(shift):
        q = u+shift*(row % 2)*.5+np.where(w > 0, .5, 0)-np.abs(w)*.95; i = np.floor(q).astype(int) % 16; f = q % 1
        tone = rng.normal(0, 1, (8, 2, 16))[row, (w > 0).astype(int), i]; side = np.minimum(f, 1-f); return f, tone, side
    f, tone, side = plait(1); fib = np.sin((u*3.1+np.abs(w)*6.5)*9+tone*3)*.5+np.sin((u*7+np.abs(w)*15)*6)*.3
    k = (.90+.085*tone+.045*fib)*(.36+.64*np.clip(side/.13, 0, 1)**.7)*(.82+.28*np.sin(np.pi*f))
    edge = np.clip((1-np.abs(w))/.12, 0, 1)**.6; k *= (.42+.58*edge)*(1+.10*w)                                # each round lies over the next
    dry = np.clip(tone-.9, 0, 1)[..., None]; col = np.array([.93, .80, .53])*(1-dry)+np.array([.86, .66, .36])*dry
    return draw('straw', np.dstack([np.clip(k[..., None]*col, 0, 1), np.ones((n, n))]).astype(np.float32))

def straw_hat(seg=56):
    """An old fishing hat, front along +X: creased crown, wavy brim, a blue ribbon and a fly stuck in it."""
    prof = [(.0, 1)]+[(k, 1) for k in (.25, .5, .7, .86)]+[(.95, .985), (1.0, .93), (1.03, .84), (1.06, .70), (1.09, .54), (1.12, .38), (1.145, .22), (1.165, .10), (1.20, .035), (1.27, .008)]; H_ = .118
    brim = [.018, .034, .05, .066, .082, .098, .112]
    def at(i, a, off=0):
        ca, sa = math.cos(a), math.sin(a)
        if i < len(prof):
            k, h = prof[i]; k += off/.085; x, y, z = .086*k*ca, .068*k*sa, H_*h
            top = max(0, min(1, (h-.5)/.45)); z -= .024*math.exp(-(y/.020)**2)*top*(1-.35*(x/.086)) - .007*top*x/.086             # the crease, lower at the front
            pin = math.exp(-((abs(math.degrees(math.atan2(sa, ca)))-42)/17)**2)*max(0, 1-abs(h-.84)/.34); x -= .011*pin*ca; y -= .013*pin*sa   # two thumb dents
        else:
            d = brim[i-len(prof)]; r = (d/.112); x, y = (.109+d)*ca, (.0864+d)*sa
            z = .0005+.010*r*r*abs(sa)**2*1.9 - .017*r*r*abs(ca)**1.5 + r**2*(.0055*math.sin(3*a+.6)+.003*math.sin(5*a+2))           # sides up, front and back down
        return Vector((x, y, z))
    rows = len(prof)+len(brim); V, F, U, s, dist = [], [], [], seg+1, 0
    for i in range(rows):
        if i: dist += (at(i, .7)-at(i-1, .7)).length
        for j in range(s): a = 2*math.pi*j/seg; V.append(at(i, a)); U.append((j/seg*9, -dist/.066))
    for i in range(rows-1):
        for j in range(seg): F.append((i*s+j, (i+1)*s+j, (i+1)*s+j+1, i*s+j+1))
    straw = mat_uv(straw_skin().filepath_raw, (1, .93, .78), 1.05, 1.0); straw['rough'] = .62
    hat = new_obj('hat', V, F, U, straw, solid=False); b = bmesh.new(); b.from_mesh(hat.data); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5); b.to_mesh(hat.data); b.free(); hat.data.polygons.foreach_set('use_smooth', [True]*len(hat.data.polygons)); m = hat.modifiers.new('t', 'SOLIDIFY'); m.thickness = .0034; m.offset = -1; apply(hat)
    rim = tube([at(rows-1, 2*math.pi*j/seg) for j in range(seg+1)], .0034, 6, straw, cap=False)
    for l in rim.data.uv_layers[0].data: l.uv = (l.uv[1]*11, l.uv[0]*.25+.1)
    out = [hat, rim]; blue = mat_noise((.028, .070, .155), (.042, .100, .205), 300, 0, None, 1, (2, 700)); blue['rough'] = .7
    def side(h, a, off):                                                                                       # a place on the crown's wall
        i = next(k for k in range(5, len(prof)-1) if prof[k+1][1] <= h); f = (prof[i][1]-h)/(prof[i][1]-prof[i+1][1]); return at(i, a, off).lerp(at(i+1, a, off), f)
    hs = [.065, .09, .17, .25, .30, .31]; of = [-.001, .0022, .0026, .0026, .0022, -.001]; V, F, U = [], [], []
    for i, h in enumerate(hs):
        for j in range(s): a = 2*math.pi*j/seg; V.append(side(h+.006*math.sin(2*a+1), a, of[i])); U.append((j/seg, h*.1))
    for i in range(len(hs)-1):
        for j in range(seg): F.append((i*s+j, i*s+j+1, (i+1)*s+j+1, (i+1)*s+j))
    out.append(new_obj('ribbon', V, F, U, blue))
    def strip(pts, w, mat):                                                                                    # lies on the wall: points (angle, height, away)
        P = [side(h, math.radians(a), o) for a, h, o in pts]; return leaf(P, w, mat, 0, Vector((0, 0, 1)))
    b = 104
    for sgn in (-1, 1): out.append(strip([(b, .18, .004), (b+sgn*8, .21, .012), (b+sgn*19, .19, .013), (b+sgn*25, .18, .006), (b+sgn*17, .165, .0045), (b, .175, .004)], [.005, .010, .012, .011, .010, .005], blue))
    out.append(strip([(b-4.5, .18, .005), (b-3, .18, .010), (b+3, .18, .010), (b+4.5, .18, .005)], .0085, blue))
    for a1, h1 in ((b-15, .075), (b+13, .07)): out.append(strip([(b, .16, .005), (b+(a1-b)*.6, .115, .006), (a1, h1, .007)], [.005, .0075, .0085], blue))
    fa = math.radians(-52); p = side(.2, fa, .006); n_ = Vector((math.cos(fa), math.sin(fa), 0)).normalized(); tn = Vector((0, 0, 1)).cross(n_)    # the fly
    steel = mat_noise((.30, .30, .32), (.55, .55, .58), 60); steel['rough'] = .25; red = mat_noise((.42, .035, .02), (.62, .07, .035), 400)
    q = lambda x, z, o=0: p+tn*x+Vector((0, 0, z))+n_*o
    out.append(tube([q(.016, .004), q(0, .003), q(-.012, .001), q(-.017, -.004), q(-.013, -.009), q(-.007, -.008)], .0007, 5, steel)); out.append(tube([q(.013, .0036), q(.004, .0033), q(-.006, .002)], [.0011, .0024, .0013], 7, red))
    for k, (ang, ln, c1, c2) in enumerate([(62, .052, (.36, .19, .07), (.62, .40, .19)), (84, .045, (.55, .52, .46), (.78, .75, .68)), (40, .038, (.05, .16, .20), (.09, .30, .34))]):
        A = math.radians(ang); d = -tn*math.cos(A)+Vector((0, 0, 1))*math.sin(A); P = [q(.012, .004, .002+.0012*k)+d*ln*t+n_*(.010*t*t) for t in (0, .15, .35, .6, .82, 1)]
        out.append(leaf(P, [.0006, .0036, .0052, .0050, .0032, .0004], mat_noise(c1, c2, 240), .25, d.cross(n_)))
    return out

def hand_hat():
    """The straw hat on its own, to hold: crown up, front along +X."""
    return None, {'Tool': [join(straw_hat())]}, {}, {'sizes': {'Tool': 1024}}

def brass(dark=.0):
    """Old brass: warm where hands rub it, brown in the corners, streaks running down."""
    k = 1-dark; m = mat_noise((.40*k, .225*k, .055*k), (.66*k, .42*k, .125*k), 24, 0, None, 1, None); m['rough'] = .3; m['metal'] = 1; return m

def miner_lamp(shut=False):
    """An old brass miner's lamp standing on the ground, 23 cm, with a ring to hold it by.
    Returns its brass, its flame and its glass. shut: the sleeve is down over the glass."""
    b, d = brass(), brass(.42); o = []
    o.append(lathe([(0, 0), (.040, 0), (.043, .003), (.043, .010), (.0405, .012), (.0405, .040), (.043, .042), (.0445, .046), (.043, .050), (.036, .054), (.030, .060), (.0, .060)], 40, b))      # the oil pot
    for z in (.018, .024, .030): o.append(lathe([(.0405, z-.0015), (.0417, z), (.0405, z+.0015)], 40, b))
    o.append(lathe([(.0, .058), (.046, .058), (.0475, .061), (.046, .066), (.034, .068), (.0, .068)], 40, b))                                                                                     # the plate the glass stands on
    o.append(lathe([(.0, .129), (.033, .129), (.046, .131), (.0475, .135), (.046, .139), (.036, .142), (.0, .142)], 40, b))
    for k in range(5): a = 2*math.pi*(k+.5)/5; x, y = .0425*math.cos(a), .0425*math.sin(a); o.append(tube([(x, y, .062), (x, y, .136)], .0026, 8, b)); o.append(put(lump((.0042,)*3, 0, 2, d), x, y, .1415))
    o.append(lathe([(.0335, .140), (.0335, .184), (.0365, .187), (.0375, .190), (.0365, .193), (.029, .200), (.016, .2065), (.006, .209), (.006, .214), (.0, .215)], 40, b))                        # the bonnet
    for k in range(10):                                                                                                                                                                          # its air slots
        a = 2*math.pi*k/10; n = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-n.y, n.x, 0)); V = [n*.0338+s*w+Vector((0, 0, z)) for z in (.160, .178) for w in (-.0032, .0032)]; o.append(new_obj('slot', V, [(0, 1, 3, 2)], None, mat_noise((.02, .012, .005), (.03, .018, .008)), solid=False))
    z0, z1 = (.069, .128) if shut else (.1405, .157); o.append(lathe([(.0372, z0), (.0388, z0+.001), (.0388, z1), (.0372, z1)], 40, b)); o.append(lathe([(.0388, z1-.004), (.0398, z1-.002), (.0388, z1)], 40, d))
    knob = .5*(z0+z1); o.append(put(lump((.004, .004, .004), 0, 2, d), .0425, 0, knob))
    pts = [(0, .0215*math.sin(q), .2325-.0215*math.cos(q)) for q in [2*math.pi*i/28 for i in range(29)]]; o.append(tube(pts, .0023, 8, d, cap=False))                                             # the ring
    o.append(tube([(0, -.006, .2105), (0, 0, .2145), (0, .006, .2105)], .003, 6, d)); o.append(tube([(0, 0, .066), (0, 0, .080)], .0035, 8, d))
    fl = lathe([(.0, .078), (.0045, .082), (.0068, .089), (.0058, .098), (.0028, .109), (.0, .118)], 12); gl = lathe([(.0315, .068), (.0325, .080), (.0325, .118), (.0315, .129)], 28)
    return o, fl, gl

def lamp_piece():
    """The lamp ready to go out: brass is one face, the flame another, the glass a third."""
    o, fl, gl = miner_lamp(); n = 64; v, u = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n*2-1, indexing='ij')
    cut('flame', np.dstack([np.full((n, n), 1.0), .62+.33*np.clip(1.2-v, 0, 1), .16+.62*np.clip(.75-v, 0, 1), np.ones((n, n))]).astype(np.float32))
    a = .10+.28*np.exp(-((u+.45)/.07)**2)+.14*np.exp(-((u-.3)/.13)**2); cut('glass', np.dstack([np.full((n, n), 1.0), np.full((n, n), .95), np.full((n, n), .84), a]).astype(np.float32))
    return [join(o)], [('flame', [fl]), ('glass', [gl])]

def hand_lamp():
    """The miner's lamp on its own, to hold by its ring."""
    o, g = lamp_piece(); return None, {'Tool': o}, {'Tool': g}, {'sizes': {'Tool': 1024}, 'ao': .85, 'soft': {'Tool': .6}}

# ---------------------------------------------------------------- bait spots
def grasshopper_meadow():
    kit.TINT['grass_medium_02'] = (.82, .95, .62)
    gr = ground('sparse_grass', lambda x, y: .05*bump(x, y, 0, 0, .7, 1)+.015*fbm(x, y, 5, 2), .8, gain=1.7, tint=(.82, 1, .7), tex2='dirt', mask=lambda x, y: .9-math.hypot(x+.1, y)/.35, tint2=(.8, .72, .6), size=.8)
    base = stones(4, .3, .6) + rocks([(.2, .32, 0), (.33, .24, 0)], (.1, .15), sink=.03) + [put(asset('dry_branches_medium_01', 'dry_branches_medium_01_c', 260), -.3, .45, rot=(0, 0, 20), scale=.5, sink=.01)]
    plants = [grass(ring(12, .2, .48, -125, 125), 'e', (.9, 1.3), 420), grass(ring(12, .45, .72), 'cd', (.9, 1.25), 300),
              ('flower_ursinia', scatter('flower_ursinia', ['flower_ursinia_d_LOD0', 'flower_ursinia_c_LOD0'], ring(5, .25, .55, -100, 130), (1.1, 1.5), tris=700)),
              ('flower_empodium', scatter('flower_empodium', ['flower_empodium_d_LOD0', 'flower_empodium_e_LOD0', 'flower_empodium_c_LOD0'], ring(6, .25, .6, -110, 150), (1.1, 1.5), tris=300))]
    hat = put(join(straw_hat()), -.06, -.43, rot=(-9, 7, 118), sink=.014)
    return gr, {'Base': base, 'Tool': [hat], 'Find_Beeswax': honeycomb(.1, -.12, rot=(0, 0, 25))}, {'Plants': merge(plants), 'Find_Herbs': herb_bunch(-.12, .1)}, {'sizes': {'Base': 1024, 'Tool': 1024}}

def merge(sets):
    d = {}
    for a, o in sets: d.setdefault(a, []).extend(o)
    return list(d.items())

def cob_tex():
    w, h = 512, 512; X, Y = np.meshgrid((np.arange(w)+.5)/w*14, (np.arange(h)+.5)/h*26); row = np.floor(X); Y = Y+.5*(row % 2)
    fx, fy = X % 1-.5, Y % 1-.5; d = np.clip(1-(np.abs(fx)*2)**3.2-(np.abs(fy)*2)**3.2, 0, 1)**.5
    rnd = np.sin(row*12.9+np.floor(Y)*78.2)*43758.5; rnd -= np.floor(rnd); c = np.array([.97, .76, .2])*(.86+.16*rnd)[..., None]*np.array([1, 1, 1])
    c = c*(.38+.66*d)[..., None]+np.clip(d-.9, 0, 1)[..., None]*.6; return draw('corn', np.dstack([c, np.ones((h, w))]))

def cob(x, y, rot, tex, husk, z=None, l=.17, husks=5, sink=.004):
    prof = [(.004, 0), (.02, .004), (.0235, .03), (.024, l*.45), (.021, l*.75), (.013, l*.94), (.003, l)]; m = mat_uv_img(tex)
    o = [lathe(prof, 12, m)]
    for i in range(husks):
        a = math.radians(360*i/husks+R(-15, 15)); c, s = math.cos(a), math.sin(a); k = R(.6, 1.3)
        o.append(leaf([(c*r_*k**(.5 if j > 1 else 0), s*r_*k**(.5 if j > 1 else 0), z_) for j, (r_, z_) in enumerate([(.012, -.012), (.03, .012), (.05, .03), (.075, .03), (.1, .01)])], [.01, .02, .022, .016, .003], husk, .2, side=Vector((-s, c, 0))))
    return put(join(o), x, y, z, rot, sink=sink)

def husk_mats():
    h = mat_noise((.33, .37, .085), (.62, .64, .24), 1, 0, None, 1, (22, 1.6)); return h, mat_noise((.60, .62, .34), (.82, .82, .56), 1, 0, None, 1, (24, 1.4)), [mat_noise(tuple(v*.7 for v in c), c, 60) for c in ((.20, .095, .035), (.50, .27, .10), (.62, .62, .26))]

def husk_ear(mats, silk=0, fat=1.0, l=.205):
    """An ear of corn still in its husk, standing on its stalk: ribbed, pointed, a tuft of silk."""
    green, _, silks = mats; n = 18; V, F, U = [], [], []; prof = [(.011, -.022), (.0095, -.002), (.019, .006), (.0262, .024), (.0282, .055), (.0278, .10), (.0240, .145), (.0165, .178), (.0088, l-.008), (.002, l+.006)]; sd = R(0, 99)
    for i, (r, z) in enumerate(prof):
        for s in range(n+1): a = 2*math.pi*(s % n)/n; k = fat*(1+(.05 if s % 2 else -.03)*(1 < i < 9)+.05*noise.noise(Vector((math.cos(a)*1.5, math.sin(a)*1.5, z*22+sd)))); V.append((r*k*math.cos(a), r*k*math.sin(a), z)); U.append((s/n, i/9))
    for i in range(9):
        for s in range(n): F.append((i*(n+1)+s, i*(n+1)+s+1, (i+1)*(n+1)+s+1, (i+1)*(n+1)+s))
    o = [new_obj('husk', V, F, U, green)]
    for j in range(3):                                                                              # the outer leaves come loose at the tip
        a = math.radians(120*j+R(-25, 25)); c, s = math.cos(a), math.sin(a); k = R(.7, 1.4)*fat
        o.append(leaf([(c*r, s*r, z) for r, z in ((.0150*fat, .172), (.0125*fat, .186), (.0095*fat+.003*k, .202), (.008+.011*k, .218), (.010+.022*k, .226))], [.0085, .0090, .0070, .0048, .0006], green, .12, side=Vector((-s, c, 0))))
    for j in range(20):
        a, q, d = R(0, 6.3), R(.25, 1.0), R(.034, .054); o.append(tube([(math.cos(a)*(.002+q*.030*t*t), math.sin(a)*(.002+q*.030*t*t), l-.006+d*t*(1.35-q*.75*t)) for t in (0, .35, .7, 1)], [.0015, .0014, .0011, .0005], 3, silks[silk], cap=False))
    return join(o)

def peeled_ear(mats):
    """The ear in the hand: a bare cob under three bands of kernels (each a face of its own, eaten from the tip down), its husk hanging."""
    _, pale, silks = mats; green = mats[0]; l = .195; rad = lambda z: .0250*(1-.34*max(0, 1-z/.035)**2.4)*(1 if z < l*.55 else 1-.60*((z/l-.55)/.45)**2.1); core = mat_noise((.40, .25, .11), (.66, .50, .28), 300)
    o = [lathe([(rad(l*i/14)*.84 if i < 14 else .002, l*i/14) for i in range(15)], 14, core), tube([(0, 0, .006), (0, 0, -.02), (.002, 0, -.045)], [.0135, .0105, .0095], 12, green)]
    for j in range(7):
        a = math.radians(360*j/7+R(-12, 12)); c, s = math.cos(a), math.sin(a); k = R(.85, 1.2); m = pale if j % 3 else green
        o.append(leaf([(c*r, s*r, z) for r, z in ((.017, -.002), (.030, .014), (.041, .012), (.050*k, -.012), (.054*k, -.045*k), (.047*k, -.080*k), (.042*k, -.108*k))], [.010, .0155, .0175, .0165, .014, .009, .001], m, .16, side=Vector((-s, c, 0))))
    im = pixels(cob_tex()).copy(); im[:, :, :3] = np.clip(im[:, :, :3]*np.array([.98, .88, .62]), 0, 1); im[:, :, 3] = 1; kern = []
    for n, (z0, z1) in zip('abc', ((.128, l), (.070, .128), (.016, .070))):
        cut('kern_'+n, im); P = [(max(.0022, rad(z0+(z1-z0)*i/6)+.0012), z0+(z1-z0)*i/6) for i in range(7)]; q = lathe([(P[0][0]-.0045, z0)]+P, 20); me = q.data
        for lp in me.loops: v = me.vertices[lp.vertex_index].co; u = me.uv_layers[0].data[lp.index]; u.uv = (u.uv[0], v.z/l)
        kern.append(('kern_'+n, [q]))
    return o, kern

def hand_corn():
    """The ear of corn on its own, to hold by its stalk (and to munch)."""
    o, k = peeled_ear(husk_mats()); return None, {'Tool': o}, {'Tool': k}, {'sizes': {'Tool': 1024}, 'ao': .8, 'soft': {'Tool': .6}}

def mat_uv_img(im):
    kit._imgs['mem:'+im.name] = im; return mat_uv('mem:'+im.name)

def corn_basket():
    gr = ground('dirt', lambda x, y: .035*bump(x, y, .1, 0, .8, 1)+.012*fbm(x, y, 6, 2), .78, tint=(.85, .72, .58), tex2='sparse_grass', mask=lambda x, y: math.hypot(x, y)/.5-.9, gain2=1.5)
    tex = cob_tex(); husk = mat_noise((.50, .52, .22), (.72, .68, .40), 25); green = mat_noise((.10, .19, .035), (.20, .31, .07), 18); stem = mat_noise((.17, .25, .06), (.30, .36, .12), 20, 9, (.12, .16, .04))
    b = put(asset('wooden_bucket_02', tris=1500, gain=1.15), .16, .05, rot=(0, 73, 200), scale=.72, sink=.02); base = [b]
    for x, y, h in [(.42, .34, 1.25), (.55, .05, 1.4), (.5, -.3, 1.15), (.3, .55, .95)]:
        z = kit.ground_z(x, y)-.02; lx, ly = R(-.06, .06), R(-.06, .06); base.append(tube([(x+lx*t*t, y+ly*t*t, z+h*t) for t in [i/7 for i in range(8)]], [.013*(1-.6*i/7) for i in range(8)], 6, stem))
        a0 = R(0, 360)
        for i in range(7):
            t = .12+.8*i/6; a = math.radians(a0+180*i+R(-25, 25)); l = R(.34, .48)*(1-.45*abs(t-.45)); zz = z+h*t; c, s = math.cos(a), math.sin(a)
            base.append(leaf([(x+lx*t*t+c*l*u, y+ly*t*t+s*l*u, zz+l*(.75*u-1.15*u*u)) for u in [j/7 for j in range(8)]], [.024*min(1, .45+2*j/7)*(1-(j/7)**3*.95) for j in range(8)], green, .35))
    mats = husk_mats(); item = [put(husk_ear(mats, s, f), x, y, z, r, sink=k) for x, y, z, r, s, f, k in [(0.01, -0.03, None, (92, 0, -102), 2, 1.08, 0.0), (-0.19, -0.17, None, (89, 0, -62), 0, 0.96, 0.0), (-0.20, 0.12, None, (89, 0, -128), 1, 1.0, 0.0), (-0.02, 0.3, None, (89, 0, -62), 0, 0.9, 0.004), (0.2, 0.03, None, (94, 0, -84), 2, 1.05, -0.014), (0.19, -0.05, None, (94, 0, -104), 1, 1.0, -0.01), (0.19, 0.11, None, (93, 0, -70), 0, 0.98, -0.012)]]
    held, kern = peeled_ear(mats); M = Matrix.Translation((-.02, -.30, kit.ground_z(-.08, -.30)+.040)) @ Matrix.Rotation(math.radians(200), 4, 'Z') @ Matrix.Rotation(math.radians(86), 4, 'Y')
    for q in held+[x for _, l in kern for x in l]: q.data.transform(M)
    plants = [grass(ring(7, .5, .68), 'abc')]
    return gr, {'Base': base+clods(25, mat_box('dirt', .4, (.7, .58, .45)), .2, .6), 'Item': item, 'Tool': held, 'Find_Berries': berries(-.40, .24), 'Find_Beeswax': honeycomb(-.38, -.06, rot=(0, 0, 15))}, {'Plants': plants, 'Tool': kern}, {'sizes': {'Base': 1024, 'Item': 1024, 'Tool': 1024}, 'soft': {'Tool': .6}}

def fish(x, y, z, a, s=1):
    m = mat_noise((.13, .15, .12), (.36, .39, .35), 90); prof = [(.0005, 0), (.0045, .006), (.0075, .018), (.007, .032), (.0035, .046), (.0022, .052)]
    o = lathe(prof, 8, m); t = leaf([(0, 0, .05), (0, 0, .057), (0, 0, .066)], [.002, .006, .0095], m, 0, side=Vector((0, 1, 0)))
    o = join([o, t]); o.data.transform(Matrix.Diagonal((.55, 1, 1, 1))); return put(turned(o, a), x, y, z, scale=s)

def turned(o, a):
    """Lay a thing drawn standing up on its side edge, pointing along angle a."""
    o.data.transform(Matrix.Rotation(math.radians(a), 4, 'Z') @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Rotation(math.radians(90), 4, 'Z')); return o

def dip_net(p0, p1, r=.11, depth=.17, tilt=(0, 0, 0)):
    """Handle from p0 to p1, hoop and bag beyond p1."""
    wood = mat_noise((.30, .18, .09), (.47, .31, .17), 14); metal = mat_noise((.12, .11, .1), (.26, .24, .22), 40)
    a, b = Vector(p0), Vector(p1); d = (b-a).normalized(); c = b+d*r; side = d.cross(Vector((0, 0, 1))).normalized(); n = side.cross(d)
    hoop = tube([c+(d*math.cos(q)+side*math.sin(q))*r for q in [2*math.pi*i/28 for i in range(29)]], .004, 6, metal, cap=False)
    V, F, U = [], [], []; w = 21
    for i in range(7):
        t = i/6; rr = r*math.sqrt(max(0, 1-t**2.4))*.99+.004; sag = Vector((0, 0, -1))*depth*t
        for s in range(w): q = 2*math.pi*s/(w-1); p = c+(d*math.cos(q)+side*math.sin(q))*rr+sag; p.z = max(p.z, kit.ground_z(p.x, p.y)+.006+.01*(1-t)); V.append(p); U.append((s/(w-1)*3, t))
    for i in range(6):
        for s in range(w-1): F.append((i*w+s, i*w+s+1, (i+1)*w+s+1, (i+1)*w+s))
    return [tube([a, a.lerp(b, .5), b], [.011, .012, .01], 8, wood), hoop], new_obj('net', V, F, U, solid=False)

# The next three stand in shallow water (land or sea bed); none of them has water of its own.
def minnow_shallows():
    gr = ground('river_small_rocks', lambda x, y: .03*bump(x, y, 0, 0, .8, 1)-.02*bump(x, y, 0, 0, .3, 1)+.02*fbm(x, y, 5, 1), .85, size=.8, tint=(.9, .88, .8), gain=1.1)
    base = rocks(ring(7, .4, .5, 20, 250), (.1, .17), sink=.05)+rocks(ring(9, .5, .7), (.05, .09), sink=.02)+stones(22, .08, .6, (.35, .8), (.8, .79, .7))
    tool, net = dip_net((-.47, -.51, .29), (-.255, -.275, .1), .1, .13); net_tex('net', 12, .16, (.42, .42, .36), True)    # hidden while someone holds one
    item = [fish(x, y, kit.ground_z(x, y)+.035+R(0, .03), a, 1.3) for x, y, a in [(.05, .05, 30), (.11, .1, 40), (.0, .12, 20), (.13, .01, 50), (-.1, .13, 200), (.17, .13, 35), (-.05, -.01, 15), (.07, -.1, 320), (.2, -.05, 70)]]
    plants = [('weed_plant_02', scatter('weed_plant_02', ['weed_plant_02_b_LOD0', 'weed_plant_02_c_LOD0'], [(.45, .3, 0), (.5, -.25, 0), (-.25, .48, 0)], (.9, 1.2), tris=600))]
    glass = [put(lump((a, b, .0055), .38, 2, mat_noise(c1, c2, 40)), x, y, rot=(R(-8, 8), R(-8, 8), r), sink=.0015)       # worn river glass
             for x, y, r, a, b, c1, c2 in [(-.235, .15, 30, .023, .014, (.02, .13, .08), (.05, .24, .16)), (-.2, .195, 110, .016, .012, (.02, .09, .16), (.05, .2, .3)), (-.19, .145, 75, .014, .01, (.26, .36, .32), (.4, .5, .46))]]
    return gr, {'Base': base, 'Item': item, 'Tool': tool, 'Find_Glass': glass}, {'Plants': plants, 'Tool': [('net', [net])]}, {}

def hand_net():
    """The dip net on its own, to hold in one hand: hoop along -Y, handle along +Y, the bag hanging down."""
    tool, net = dip_net((0, .30, .3), (0, -.06, .3), .1, .13); net_tex('net', 12, .16, (.42, .42, .36), True)
    return None, {'Tool': tool}, {'Tool': [('net', [net])]}, {}

def shrimp(x, y, a, s=1, z=None):
    m = mat_noise((.36, .22, .17), (.52, .36, .29), 40, 22, (.33, .14, .1)); n = 14; pts, rad = [], []
    for i in range(n): q = math.radians(-35+215*i/(n-1)); rr = .021-.004*i/n; pts.append((rr*math.cos(q), rr*math.sin(q), 0)); rad.append([.002, .0055, .0072, .008, .0082, .0078, .0074, .007, .0064, .0058, .005, .0042, .0032, .0022][i])
    o = [tube(pts, rad, 7, m)]; e = Vector(pts[-1])
    for k in (-35, 0, 35): d = Vector((math.cos(math.radians(-90+k)), math.sin(math.radians(-90+k)), 0)); o.append(leaf([e, e+d*.007, e+d*.014], [.0015, .0035, .002], m, .1))
    h = Vector(pts[0])
    for k in (-.006, .006): o.append(tube([h, h+Vector((.02, -.012, k)), h+Vector((.05, -.008, k*3))], [.0008, .0006, .0003], 3, m))
    return put(join(o), x, y, z, (R(-10, 10), R(-10, 10), a), s, sink=.001)

def rope_coil(x, y, turns=3.4, r=.1, mat=None, tail=None):
    m = mat or mat_noise((.24, .18, .10), (.42, .33, .2), 60, 60, (.13, .09, .05)); pts = []; n = int(turns*18)
    for i in range(n): t = i/18*2*math.pi; rr = r*(.62+.38*i/n)+.006*noise.noise(Vector((t, 2, 0))); px, py = x+rr*math.cos(t), y+rr*math.sin(t)*.9; pts.append((px, py, kit.ground_z(px, py)+.008+.012*(1-i/n)*(i % 36 < 18)+.004*math.sin(t*1.7)))
    if tail: pts = pts[:-1]+[tuple(p) for p in spline([pts[-1]]+tail, 16)]
    return tube(pts, .0075, 6, m)

def shrimp_trap():
    gr = ground('damp_beach_sand', lambda x, y: .03*bump(x, y, 0, 0, .8, 1)+.014*fbm(x, y, 4, 2)-.03*bump(x, y, 0, 0, .28, 1), .82, tint=(1, .93, .8), gain=1.0, size=1.3, relief=.01)
    net_tex('wire', 18, .11, (.34, .32, .28)); metal = mat_noise((.16, .12, .09), (.33, .25, .18), 35); L, W, H = .27, .17, .2; z = kit.ground_z(0, 0)-.014
    V, F, U = [], [], []; fl = [((-L, -W, 0), (2*L, 0, 0), (0, 0, H)), ((-L, W, 0), (2*L, 0, 0), (0, 0, H)), ((-L, -W, H), (2*L, 0, 0), (0, 2*W, 0)), ((L, -W, 0), (0, 2*W, 0), (0, 0, H))]
    for o, a, b in fl:
        o, a, b = map(Vector, (o, a, b)); k = len(V); V += [o, o+a, o+a+b, o+b]; U += [(0, 0), (a.length/.27, 0), (a.length/.27, b.length/.27), (0, b.length/.27)]; F.append((k, k+1, k+2, k+3))
    k = len(V); w = 17                                                                 # the funnel they swim in by
    for i, (r_, x_) in enumerate([(1, 0), (.6, .07), (.34, .15)]):
        for s in range(w): q = 2*math.pi*s/(w-1); V.append((-L+x_, W*r_*.98*math.cos(q), H/2+H/2*r_*.98*math.sin(q))); U.append((s/(w-1)*3, i*.35))
    for i in range(2):
        for s in range(w-1): F.append((k+i*w+s, k+i*w+s+1, k+(i+1)*w+s+1, k+(i+1)*w+s))
    cage = new_obj('cage', V, F, U, solid=False, smooth=False); fr = []
    for a, b in [((-1, -1, 0), (1, -1, 0)), ((-1, 1, 0), (1, 1, 0)), ((-1, -1, 1), (1, -1, 1)), ((-1, 1, 1), (1, 1, 1))] + [((s, -1, t), (s, 1, t)) for s in (-1, 1) for t in (0, 1)] + [((s, t, 0), (s, t, 1)) for s in (-1, 1) for t in (-1, 1)]:
        fr.append(tube([(a[0]*L, a[1]*W, a[2]*H), (b[0]*L, b[1]*W, b[2]*H)], .0055, 6, metal))
    fr.append(tube([(-L, W*.98*math.cos(q), H/2+H/2*.98*math.sin(q)) for q in [2*math.pi*i/20 for i in range(21)]], .004, 5, metal, cap=False))
    T = Matrix.Translation((.06, .04, z)) @ Matrix.Rotation(math.radians(24), 4, 'Z')
    for o in fr+[cage]: o.data.transform(T)
    top = T @ Vector((-L, -W, H)); m = mat_noise((.24, .18, .10), (.42, .33, .2), 60, 60, (.13, .09, .05)); rope = rope_coil(-.28, -.34, mat=m); g = kit.ground_z; coil = (-.361, -.287, g(-.361, -.287)+.012)
    tail = tube([tuple(p) for p in spline([coil, (-.3, -.2, g(-.3, -.2)+.01), (top.x-.04, top.y-.03, z+.09), tuple(top)], 16)], .0075, 6, m)      # goes and comes with the trap
    line = tube([tuple(p) for p in spline([coil, (-.37, -.19, .16), (-.33, -.07, .47), (-.26, .0, .50), (-.16, .04, .47), (.16, .05, .24), (.52, .05, .075), (.84, .06, .012), (1.02, .07, -.10)], 44)], .0075, 6, m)   # through their hands and out into the water, while the trap is down there
    base = [rope, put(asset('dry_branches_medium_01', 'dry_branches_medium_01_b', 500, (1.5, 1.45, 1.35), .5), .1, .5, rot=(0, 0, 80), scale=.8, sink=.03)]+stones(9, .4, .65, (.3, .7))+seaweed(.42, -.3, 18)+seaweed(-.3, .36, 12)
    item = []
    for i in range(9): p = T @ Vector((R(-.06, .22), R(-.12, .12), .006+R(0, .01))); item.append(shrimp(p.x, p.y, R(0, 360), 1.35, p.z+.008))
    item += [shrimp(-.2, -.12, 40, 1.35), shrimp(-.13, -.2, 190, 1.3)]
    shell = [put(asset('lambis_shell', tris=900), -.36, .1, rot=(0, 0, 50), scale=.8, sink=.008)]
    home = [(e, a_, l, h+('Line',)) for e, a_, l, h in (FRONT, PLAYER, CLOSE)]
    return gr, {'Base': base, 'Trap': fr+[tail], 'Line': [line], 'Item': item, 'Find_Shell': shell, 'Find_Clay': clay_lump(-.02, -.36)}, {'Trap': [('wire', [cage])]}, {'shots': home+[PLAYER[:3]+(('Trap', 'Item', 'Find_Shell', 'Find_Clay'),)], 'sizes': {'Line': 256}}

def hand_shell():
    """A seashell to hold and listen to."""
    s = asset('lambis_shell', tris=2400); bpy.context.view_layer.update(); P = [v.co for v in s.data.vertices]; k = .15/max(max(p[i] for p in P)-min(p[i] for p in P) for i in range(3))
    return None, {'Tool': [put(s, 0, 0, 0, scale=k)]}, {}, {'sizes': {'Tool': 1024}, 'ao': .5}

def bread_picnic():
    gr = ground('sparse_grass', lambda x, y: .01, .72, gain=1.9, tint=(.72, 1, .62), ragged=.3)
    n = 30; s = .47; V, F, U = [], [], []; rot = math.radians(12)
    for j in range(n+1):
        for i in range(n+1):
            x, y = s*(2*i/n-1), s*(2*j/n-1); e = max(abs(x), abs(y))/s; z = .024+.010*fbm(x, y, 4, 9)+.016*max(0, fbm(x, y, 2.5, 4))*e-.008*max(0, e-.9)*10
            X, Y = x*math.cos(rot)-y*math.sin(rot), x*math.sin(rot)+y*math.cos(rot); V.append((X+.01*fbm(x, y, 3, 1), Y+.01*fbm(x, y, 3, 2), max(.024, z+.005))); U.append((i/n*1.6, j/n*1.6))
    for j in range(n):
        for i in range(n): q = j*(n+1)+i; F.append((q, q+1, q+n+2, q+n+1))
    cloth = new_obj('cloth', V, F, U, mat_uv(f'{kit.ASSETS}/gingham_check/diff.jpg', (1, 1, 1), 1, .92), solid=False); double(cloth, .002)
    sack_m = mat_box('hessian_230', .3, (1.1, 1.02, .88), .8); flour = mat_noise((.58, .54, .46), (.74, .70, .62), 20); dough = mat_noise((.50, .36, .18), (.66, .51, .30), 30)
    sack = lathe([(.001, 0), (.085, .004), (.1, .03), (.105, .09), (.098, .15), (.08, .18), (.045, .2), (.032, .208), (.04, .222), (.068, .25), (.06, .246), (.03, .212), (.001, .205)], 22, sack_m)
    for v in sack.data.vertices: a = math.atan2(v.co.y, v.co.x); k = 1+.05*math.sin(a*5+1)*(.4+v.co.z*6)+.05*noise.noise(v.co*14); v.co.x *= k; v.co.y *= k*.88
    T = .034; base = [cloth, put(sack, .3, .22, .024, (0, -4, 0)), put(tube([(.034*math.cos(q), .031*math.sin(q), 0) for q in [6.283*i/16 for i in range(17)]], .0045, 5, mat_noise((.35, .25, .14), (.5, .38, .22), 60), cap=False), .288, .22, .23), put(asset('wooden_cutting_board', tris=300), .14, -.2, T-.008, (0, 0, 30), .9), put(asset('wooden_bowl_01', tris=900), .05, .2, T-.01, (0, 0, 0), .78)]
    base += [put(asset('hamburger_buns', 'hamburger_buns_01', 500, (.92, .74, .5), 1.05), .17, -.17, T+.028, (0, 0, 40), (2, 1.7, 1.5)), put(asset('hamburger_buns', 'hamburger_buns_03', 400, (.95, .78, .55)), .05, -.28, T+.026, (0, 0, 100), 1.1)]
    board = put(asset('wooden_cutting_board', tris=300, gain=1.1), -.15, -.02, T-.008, (0, 0, 84), (1.0, 1.15, .9)); B = max(v.co.z for v in board.data.vertices)       # the board they knead on
    base += [board, put(lump((.085, .07, .003), .5, 3, flour), -.16, -.02, B-.001), put(lump((.058, .056, .022), .3, 3, flour), .05, .2, T+.032)]
    clay = mat_noise((.42, .20, .11), (.56, .29, .17), 26); base += [put(lathe([(.001, 0), (.026, .002), (.034, .02), (.038, .050), (.040, .054), (.037, .055), (.034, .048), (.030, .018), (.001, .012)], 18, clay), -.02, .31, T-.004)]
    def ball(x, y, r, z=T): return put(lump((r*1.12, r*R(.95, 1.1), r*.58), .26, 3, dough, 2.0), x, y, z+r*.44, (0, 0, R(0, 360)))
    item = [put(lump((.070, .064, .044), .16, 4, dough, 1.6), -.17, -.02, B+.030), ball(-.03, .05, .028, B-.004), ball(-.02, -.02, .026, B-.004), ball(-.035, -.09, .027, B-.004)]
    bz = .036; plants = [grass(ring(10, .56, .68), 'abc')]
    return gr, {'Base': base, 'Item': item, 'Find_Berries': berries(-.24, .25, 14, z=bz), 'Find_Beeswax': honeycomb(-.10, -.31, rot=(0, 0, 40), z=bz)}, {'Plants': plants}, {'sizes': {'Base': 1024}, 'soft': {'Item': .55, 'Base': .7}}

def roll_skin():
    """One picture for all of the bread roll: crust on the left half (round it, along it), crumb on the right."""
    n = 512; rng = np.random.default_rng(4); im = np.ones((n, n, 4), np.float32)
    def cloud(c, seed):
        r = np.random.default_rng(seed); o = np.zeros((n, n)); k = c; a = 1.0
        while k <= 128: g = r.random((k, k)); g = np.pad(g, ((0, 1), (0, 1)), 'wrap'); y = np.linspace(0, k, n, endpoint=False); i = y.astype(int); f = y-i; f = f*f*(3-2*f); q = g[i]*(1-f)[:, None]+g[i+1]*f[:, None]; o += a*((q[:, i])*(1-f)+(q[:, i+1])*f); k *= 2; a *= .55
        return (o-o.min())/(o.max()-o.min())
    v, u = np.mgrid[0:n, 0:n]/n; c1, c2 = cloud(4, 1), cloud(24, 2); top = .5+.5*np.cos((u*2-.25)*2*np.pi)        # darkest along its top
    t = np.clip(.10+.95*top**.7*(.60+.6*c1)+.35*(c2-.5), 0, 1)[..., None]; crust = np.array([.86, .62, .30])*(1-t)+np.array([.50, .23, .07])*t
    cut_ = np.exp(-(((v*3.3+(u*2-.25)*1.9) % 1-.5)/.17)**4)*np.clip(top*2.6-1.25, 0, 1)*(.6+.6*c2); crust = crust*(1-.9*cut_[..., None])+np.array([.95, .79, .50])*.9*cut_[..., None]; flour_ = (c2 > .72)*top*.25; crust = crust*(1-flour_[..., None])+.95*flour_[..., None]
    x, y = (u-.75)*4, (v-.5)*2; d = np.hypot(x, y); crumb = np.array([.96, .89, .73])*(.93+.10*c2[..., None]); pores = np.zeros((n, n))
    for _ in range(420): a, r = rng.random()*6.3, rng.random()**.6*.93; s = .012+.045*rng.random()**3; pores = np.maximum(pores, np.exp(-(((x-r*np.cos(a))/s)**2+((y-r*np.sin(a))/(s*rng.uniform(.6, 1.2)))**2)*1.2)*rng.uniform(.35, .9))
    crumb = crumb*(1-.34*pores[..., None]); e = np.clip((d-.90)/.10, 0, 1)[..., None]; crumb = crumb*(1-e)+np.array([.70, .44, .18])*e
    im[:, :, :3] = np.where((u < .5)[..., None], crust, crumb); return im.astype(np.float32)

def hand_roll():
    """A bread roll to hold and eat: standing on its end, three bites (a face each, from the top down) over what stays in the hand."""
    random.seed(6); L = .112; im = roll_skin(); cuts = [0, .046, .068, .090, L]; d = .011
    def rad(z): t = 2*z/L-1; return max(.0002, .0335*max(0, 1-abs(t)**2.5)**.55)
    def p(a, z, f=1.0): r = rad(z)*(1+.05*noise.noise(Vector((math.cos(a)*1.3, math.sin(a)*1.3, z*26)))-.045*math.exp(-((((z/L*3.3+(a/6.2832-.25)*1.9) % 1)-.5)/.17)**4)*max(0, math.sin(a))**1.5)*f; return (r*math.cos(a)*.86, r*math.sin(a)*1.06, z)
    def piece(z0, z1, mat):
        """Crust between two bites, and the crumb in the bite above it: hollow, with the marks of teeth round its edge."""
        V, F, U = [], [], []; n, m = 36, 10
        lip = lambda a, z: 0 if z in (0, L) else .0022*abs(math.sin(a*4+z*90))-.0015
        for i in range(m+1):
            for k in range(n+1): a = 2*math.pi*k/n; z = (z0+lip(a, z0))*(1-i/m)+(z1+lip(a, z1))*i/m; V.append(p(a, z)); U.append((.006+.488*k/n, z/L))
        for i in range(m):
            for k in range(n): q = i*(n+1)+k; F.append((q, q+1, q+n+2, q+n+1))
        if z1 < L:
            b = len(V); R_ = 5
            for i in range(R_+1):
                f = 1-i/R_
                for k in range(n): a = 2*math.pi*k/n; x, y, _ = p(a, z1, f); V.append((x, y, z1+lip(a, z1)*f*f-d*(1-f*f)+.0012*noise.noise(Vector((x*260, y*260, z1*70)))*(0 < i))); U.append((.75+.243*f*math.cos(a), .5+.486*f*math.sin(a)))
            for i in range(R_):
                for k in range(n): F.append((b+i*n+k, b+i*n+(k+1) % n, b+(i+1)*n+(k+1) % n, b+(i+1)*n+k))
        return new_obj('roll', V, F, U, mat)
    cut('bite_c', im); cut('bite_b', im); cut('bite_a', im); i_ = bpy.data.images.new('rollskin', 512, 512); i_.pixels.foreach_set(im.ravel())
    return None, {'Tool': [piece(cuts[0], cuts[1], mat_uv_img(i_))]}, {'Tool': [('bite_'+c, [piece(cuts[k], cuts[k+1], None)]) for c, k in (('a', 3), ('b', 2), ('c', 1))]}, {'sizes': {'Tool': 512}, 'ao': .5, 'soft': {'Tool': .35}}

def cricket_log():
    gr = ground('mud_forest', lambda x, y: .05*bump(x, y, .1, 0, .7, 1)+.015*fbm(x, y, 5, 2), .85, tint=(1.15, 1.1, 1), tex2='forest_leaves_03', mask=lambda x, y: .55+.9*fbm(x, y, 2, 6), gain2=.95, size2=.7)
    log = put(asset('dead_tree_trunk', tris=2600, gain=1.1), .14, .02, rot=(20, 0, 82), scale=(.44, .95, .95), sink=.05)
    flat = [put(asset('rock_moss_set_02', 'rock_moss_set_02_rock'+n, 320), x, y, rot=(R(-5, 5), R(-5, 5), a), scale=(s, s, s*.45), sink=.02) for n, x, y, a, s in [('10', -.2, .12, 20, .14), ('07', -.22, -.2, 80, .13), ('12', -.38, -.02, 140, .11), ('08', .38, -.35, 30, .15)]]
    base = [log]+flat+stones(6, .35, .65, (.4, .8))+[put(asset('dry_branches_medium_01', 'dry_branches_medium_01_b', 360), -.1, -.5, rot=(0, 0, 65), scale=.6, sink=.01)]
    cap = mat_noise((.42, .24, .11), (.60, .40, .22), 40); stalk = mat_noise((.45, .36, .25), (.6, .52, .4), 30)
    for x, y, s in [(.0, .33, 1), (.035, .36, .7), (-.02, .39, .8), (.01, -.3, .75), (.03, -.33, .55)]:
        m = join([lathe([(.001, .05), (.02, .047), (.027, .036), (.026, .033), (.006, .037)], 12, cap), tube([(0, 0, 0), (.002, 0, .02), (0, 0, .039)], [.007, .0055, .005], 7, stalk)]); base.append(put(m, x, y, rot=(R(-9, 9), R(-9, 9), 0), scale=s*1.25, sink=.006))
    plants = [('fern_02', scatter('fern_02', ['fern_02_a', 'fern_02_d'], [(.5, .3, 0), (.45, -.1, 0), (.1, .62, 0), (.15, -.6, 0)], (.6, .85))), ('shrub_sorrel_01', scatter('shrub_sorrel_01', ['shrub_sorrel_01_'+c for c in 'abe'], ring(7, .35, .68, 90, 270), (1.2, 1.9), tris=340)), grass(ring(5, .6, .75), 'ab')]
    return gr, {'Base': base, 'Find_Beeswax': honeycomb(-.06, -.07, rot=(0, 0, 70))}, {'Plants': plants, 'Find_Herbs': herb_bunch(-.1, .28, 80)}, {}

def leech_jar():
    """An old glass leech jar, 15 cm: a cork, twine round its neck, and two that are not for sale. Returns (solid parts, glass)."""
    m = mat_noise((.022, .025, .009), (.075, .070, .024), 35, 70, (.10, .055, .018)); cork = mat_noise((.30, .19, .10), (.50, .35, .20), 90, 160, (.16, .09, .045)); tw = mat_noise((.34, .27, .16), (.54, .45, .30), 200); moss = mat_noise((.05, .07, .018), (.14, .18, .045), 80)
    o = [lathe([(0, .126), (.0255, .126), (.0275, .133), (.0290, .149), (.0280, .152), (0, .153)], 28, cork), put(lump((.028, .028, .010), .4, 3, moss), 0, 0, .008)]
    for z in (.1135, .1160, .1185): o.append(tube([(.0315*math.cos(q), .0315*math.sin(q), z+.0006*math.sin(q*3)) for q in [2*math.pi*i/28 for i in range(29)]], .0016, 6, tw, cap=False))
    o.append(tube(spline([(.031, 0, .116), (.039, .005, .111), (.043, .010, .098), (.0435, .013, .086)], 12), .0014, 6, tw)); o.append(tube(spline([(.031, -.002, .116), (.038, -.007, .110), (.043, -.010, .100), (.0435, -.012, .092)], 12), .0014, 6, tw))
    for a0, a1, z0, z1, k in ((20, 78, .030, .074, 1), (200, 250, .066, .050, .8)):                                  # on the inside of the glass
        pts = [Vector((.0345*math.cos(math.radians(a0+(a1-a0)*t)), .0345*math.sin(math.radians(a0+(a1-a0)*t)), z0+(z1-z0)*t+.005*math.sin(t*6))) for t in [i/13 for i in range(14)]]
        o.append(tube(pts, [w*k for w in (.0016, .003, .0042, .0052, .0060, .0066, .0069, .0070, .0067, .0060, .0050, .0038, .0034, .0026)], 9, m, squash=.8))
    n = 64; v, u = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n*2-1, indexing='ij'); a = .07+.26*np.exp(-((u+.45)/.06)**2)+.10*np.exp(-((u-.3)/.10)**2)+.14*(v < .08)+.16*(v > .92)
    cut('glass', np.dstack([np.full((n, n), .74), np.full((n, n), .88), np.full((n, n), .80), np.clip(a, 0, .7)]).astype(np.float32))
    return join(o), lathe([(.001, .001), (.034, .001), (.0395, .006), (.0410, .016), (.0410, .088), (.0385, .100), (.0305, .109), (.0300, .122), (.0330, .126), (.0330, .131), (.0300, .1325)], 32)

def hand_jar():
    """The leech jar on its own, to hold up to the light."""
    o, g = leech_jar(); return None, {'Tool': [o]}, {'Tool': [('glass', [g])]}, {'sizes': {'Tool': 1024}, 'soft': {'Tool': .6}}

def mossy(tex, size, tint, sat):
    """A rock photo with moss grown over what faces up, in patches."""
    m = mat_box(tex, size, tint, sat); nt = m.node_tree; e = next(n for n in nt.nodes if n.type == 'EMISSION'); rock = e.inputs[0].links[0].from_socket
    N = lambda k, **v: (lambda n: ([setattr(n, a, b) for a, b in v.items()], n)[1])(nt.nodes.new('ShaderNode'+k)); L = nt.links.new
    co = N('TexCoord'); big, fine = N('TexNoise'), N('TexNoise')
    for n, s in ((big, 6.5), (fine, 110)): n.inputs['Scale'].default_value = s; n.inputs['Detail'].default_value = 7; L(co.outputs['Object'], n.inputs[0])
    xyz = N('SeparateXYZ'); L(N('NewGeometry').outputs['Normal'], xyz.inputs[0])
    up = N('MapRange'); up.inputs[1].default_value, up.inputs[2].default_value, up.inputs[3].default_value, up.inputs[4].default_value = .0, 1.0, -.16, .16; L(xyz.outputs[2], up.inputs[0])
    s1 = N('Math', operation='ADD'); L(up.outputs[0], s1.inputs[0]); L(big.outputs[0], s1.inputs[1])
    s2 = N('Math', operation='MULTIPLY_ADD'); L(fine.outputs[0], s2.inputs[0]); s2.inputs[1].default_value = .25; L(s1.outputs[0], s2.inputs[2])
    f = N('MapRange'); f.inputs[1].default_value, f.inputs[2].default_value, f.inputs[4].default_value = .66, .80, .88; L(s2.outputs[0], f.inputs[0])
    c = N('ValToRGB'); c.color_ramp.elements[0].position, c.color_ramp.elements[1].position = .32, .68; c.color_ramp.elements[0].color, c.color_ramp.elements[1].color = (.016, .024, .006, 1), (.085, .105, .024, 1); L(fine.outputs[0], c.inputs[0])
    x = N('MixRGB'); L(f.outputs[0], x.inputs[0]); L(rock, x.inputs[1]); L(c.outputs[0], x.inputs[2]); L(x.outputs[0], e.inputs[0]); return m

def boulder(x, y, wx, wy, top, turn=0, cuts=7, detail=3, n=3.2):
    """A mossy rock with a top flat enough to sit or stand on, this far above the ground's zero. Broader at the foot."""
    o = lump((1, 1, 1), 0, detail, mossy('rock_pitted_mossy', .55, (.185, .205, .165), .42)); off = Vector((x*7, y*5, top*3)); planes = []
    for i in range(cuts): a = 2*math.pi*(i+R(-.3, .3))/cuts; planes.append((Vector((math.cos(a), math.sin(a), R(-.1, .14))).normalized(), R(.84, .98)))
    for v in o.data.vertices:
        p = v.co.normalized(); p = p/(sum(abs(c)**n for c in p)**(1/n)); h = math.hypot(p.x, p.y)
        if p.z < 0 and h > .05: f = h/(abs(p.x/h)**n+abs(p.y/h)**n)**(-1/n); f = max(1, min(1, (1+p.z)/.12)/f); p.x *= f; p.y *= f        # no overhang at the foot
        for m, d in planes:
            e = p.dot(m)-d
            if e > 0: p = p-m*e*.85
        t = (p.z+1)/2; k = 1.14-.16*t; q = Vector((p.x*k, p.y*k, 0)); s = noise.fractal(Vector((p.x*1.6, p.y*1.6, t*1.4))+off, 1, 2, 4); q *= 1+.13*s
        c, r_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        v.co = (x+(q.x*c-q.y*r_)*wx/2, y+(q.x*r_+q.y*c)*wy/2, -.06+(top+.06)*t+.018*noise.fractal(p*2.2+off, 1, 2, 4)*min(1, t*3))
    return o

def leech_bog():
    gr = ground('brown_mud_03', lambda x, y: .04*bump(x, y, .1, 0, .8, 1)+.025*fbm(x, y, 5, 1), .88, tint=(.66, .6, .49), size=.9, tex2='forest_leaves_03', mask=lambda x, y: .25+.9*fbm(x, y, 2.5, 2), gain2=.6)
    reed = mat_noise((.16, .2, .06), (.33, .35, .13), 12); head = mat_noise((.14, .06, .03), (.24, .12, .06), 60); base = []
    for x, y, n, h in [(.36, .3, 9, .8), (.5, .05, 8, .95), (.3, -.38, 8, .7), (-.05, .5, 6, .55)]: base += blades(x, y, n, h, reed, .009, .28, .06)
    for x, y, h in [(.42, .26, .85), (.5, .12, 1.0), (.36, -.33, .75), (.46, .0, .8)]:
        z = kit.ground_z(x, y)-.02; lx = R(-.05, .05); base += [tube([(x+lx*t*t, y, z+h*t) for t in (0, .35, .7, 1)], [.005, .0045, .004, .002], 5, reed), tube([(x+lx*t*t, y, z+h*t) for t in (.76, .775, .83, .9, .915)], [.005, .012, .013, .012, .004], 8, head)]
    branch = put(asset('dry_branches_medium_01', 'dry_branches_medium_01_a', 2400, (.62, .55, .46)), .22, .06, rot=(8, 0, 118), scale=(.72, .72, .6), sink=.03); base += [branch]
    base += stones(5, .5, .7)+rocks([(-.34, .26, 0), (-.24, .42, 0), (.1, .48, 0), (.3, .2, 0), (.05, -.46, 0)], (.1, .15), (.8, .8, .68), sink=.03)
    # The bed lies under 20 to 35 cm of water: a boulder to sit on, 60 cm up and dry, and a lower one (34 cm) for the foot that stays out
    seat = boulder(-.68, -.07, .64, .92, .60, 6); ledge = boulder(-.20, .19, .36, .36, .34, 20, 6); bpy.context.view_layer.update()
    base.insert(0, ledge); base.insert(0, seat); top = lambda x, y: surf(x, y, [seat, ledge])
    jar, glass = leech_jar(); J = Matrix.Translation((-.76, -.35, top(-.76, -.35)-.006)) @ Matrix.Rotation(math.radians(40), 4, 'Z')
    for o in [jar, glass]: o.data.transform(J)
    m = mat_noise((.010, .012, .004), (.040, .040, .012), 35, 70, (.022, .016, .005)); item = []; bpy.context.view_layer.update(); big = base[-5:]
    for x, y, a, l in [(-.1, .17, 10, .12), (-.2, -.05, 60, .1), (-.33, .25, 120, .1), (.12, -.2, 30, .11), (-.2, .28, 85, .1), (.06, -.3, 150, .1), (-.37, .22, 40, .08)]:
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); s = Vector((-d.y, d.x, 0)); pts = []
        for i in range(5): q = Vector((x, y, 0))+d*l*(i/4-.5)+s*R(-.016, .016); q.z = surf(q.x, q.y, big)+.008; pts.append(q)
        item.append(tube(spline(pts, 14), [.0025, .005, .007, .0085, .0098, .0112, .0122, .0125, .012, .0105, .0088, .0066, .006, .0045], 8, m, squash=.62))
    clay = clay_lump(-.60, -.30, .75)                                                                  # put down on the boulder, not under water
    for c in clay: xs, ys, zs = zip(*(c.matrix_world @ v.co for v in c.data.vertices)); c.data.transform(Matrix.Translation((0, 0, top((min(xs)+max(xs))/2, (min(ys)+max(ys))/2)-min(zs)-.008)))
    return gr, {'Base': base, 'Item': item, 'Find_Clay': clay, 'Jar': [jar]}, {'Jar': [('glass', [glass])], 'Plants': [('fern_02', scatter('fern_02', ['fern_02_a', 'fern_02_d'], [(.62, -.25, 0), (-.25, .6, 0)], (.55, .75))), grass([p for p in ring(7, .6, .78) if p[0] > -.4], 'abc')]}, {'soft': {'Jar': .6}}

def glow_grubs():
    dk = (.42, .44, .5)
    gr = ground('river_small_rocks', lambda x, y: .05*bump(x, y, .2, 0, .6, 1)+.02*fbm(x, y, 5, 2), .85, tint=(.45, .47, .53), sat=.5, size=.8)
    base = rocks([(.34, .05, 0)], (.34, .34), dk, .4, 1300, .05, .9)+rocks([(.22, .36, 0), (.28, -.33, 0)], (.2, .24), dk, .4, 700, .05)+rocks(ring(9, .2, .6), (.05, .09), dk, .4, 200, .02)+stones(10, .1, .5, (.4, .9), (.4, .42, .48))
    g = mat_noise((.06, .62, .5), (.35, 1, .78), 50, 32, (.02, .38, .34)); item = []
    bpy.context.view_layer.update()
    for x, y, a in [(.18, .02, 20), (.22, .12, 100), (.16, -.08, 200), (.26, -.02, 310), (.02, .04, 50), (-.05, -.1, 160), (.05, .18, 250), (.14, .3, 80), (.2, -.26, 30), (-.1, .08, 340), (.3, .08, 140)]:
        pts = []; l = R(.038, .052)
        for i in range(9): q = math.radians(a+(i-4)*17); d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); p = Vector((x, y, 0))+l*.55*Vector((math.cos(q), math.sin(q), 0))-d*l*.55; p.z = surf(p.x, p.y, base[:3])+.007; pts.append(p)
        z = sorted(p.z for p in pts)[4]
        for p in pts: p.z = min(max(p.z, z-.012), z+.012)
        item.append(tube(pts, [.004, .0075, .0092, .01, .0102, .0098, .009, .0075, .004], 9, g))
    dark = ((1.0, -1.15, .8), (.12, 0, .1), 42, ())
    brass_, lampglass = lamp_piece(); k = kit.ground_z(-.12, -.42)-.004
    for o in brass_+[x for _, v in lampglass for x in v]: o.data.transform(Matrix.Translation((-.12, -.42, k)) @ Matrix.Rotation(math.radians(35), 4, 'Z'))
    return gr, {'Base': base, 'Item': item, 'Tool': brass_, 'Find_Clay': clay_lump(-.2, -.02)}, {'Tool': lampglass}, {'glow': {'Item': 1.0}, 'sizes': {'Tool': 1024}, 'soft': {'Tool': .6}, 'dark': True, 'shots': [dark, PLAYER, CLOSE, EMPTY]}

# ---------------------------------------------------------------- part spots
def clay_wire():
    """A clay cutter for one hand: a turned handle along -X, a bow of steel rod, and a wire strung across its open end."""
    wood = mat_noise((.20, .105, .045), (.40, .24, .12), 26, grain=(5, 60)); steel = mat_noise((.16, .16, .155), (.34, .33, .31), 70, c3=(.24, .13, .07)); wire = mat_noise((.42, .41, .38), (.66, .65, .60), 120); brass = mat_noise((.34, .22, .07), (.58, .42, .16), 60)
    h = lathe([(.001, -.128), (.008, -.1275), (.0125, -.122), (.0138, -.110), (.0125, -.086), (.0118, -.060), (.0132, -.034), (.0126, -.018), (.0102, -.008), (.0095, .002)], 18, wood); c = lathe([(.0100, -.010), (.0104, -.009), (.0104, .004), (.0060, .006), (.001, .0062)], 18, brass)
    for o in (h, c): o.data.transform(Matrix.Rotation(math.radians(90), 4, 'Y'))
    bow = [(.004, 0), (.020, 0), (.034, .010), (.044, .034), (.056, .060), (.078, .070), (.110, .072), (.142, .072)]
    parts = [h, c]+[tube(spline([(x, s*y, 0) for x, y in bow], 18), .0026, 8, steel) for s in (1, -1)]
    parts.append(tube([(.137, -.0745, 0), (.137, 0, .0004), (.137, .0745, 0)], .0009, 5, wire))
    for s in (1, -1): parts.append(tube([(.1335+.0012*i, s*(.072+.0034*math.cos(i*1.9)), .0034*math.sin(i*1.9)) for i in range(9)], .0009, 4, wire))      # wound round the ends
    return parts

def fish_skin():
    """What was pressed into the clay fish, seen from the side: nail marks for scales, lines in tail and fins, eyes, thumbprints."""
    w, h = 1024, 640; X, Z = np.meshgrid((np.arange(w)+.5)/w*.16-.08, (np.arange(h)+.5)/h*.10-.05); rng = np.random.default_rng(3); k = np.ones((h, w)); lit = np.zeros((h, w))
    def groove(d, wide, deep):                                          # a pressed line: dark inside, a soft light rim
        nonlocal k, lit; k *= 1-.72*deep*np.exp(-(d/wide)**2); lit += deep*.28*np.exp(-((np.abs(d)-wide*1.9)/(wide*.8))**2)
    for c in range(9):
        for r_ in range(-4, 5):
            x, z = .034-c*.0092+rng.normal(0, .0005), (r_+.5*(c % 2))*.0098+.001+rng.normal(0, .0005); H = .027*(1-((x-.008)/.052)**2)
            if abs(z) > H-.002 or math.hypot(x-.006, z+.004) < .010: continue
            a = np.arctan2(Z-z, -(X-x)); d = np.hypot(X-x, (Z-z)*.92)-.0050; groove(np.where(np.abs(a) < 1.25, d, 1), .00042, .62)
    for i in range(-4, 5): groove(np.where((X < -.051) & (X > -.069), (Z-.002)-i*.0052*(-X-.036)/.026, 1), .00045, .55)
    for i in range(5): groove(np.where((Z > .030) & (Z < .043), X-(-.008+i*.0072)+(Z-.03)*.35, 1), .00042, .5)
    for x, z in ((.0445, .0075),): q = np.hypot(X-x, Z-z); k *= 1-.80*np.exp(-(q/.0026)**4); groove(q-.0058, .0005, .5)
    groove(np.where(X > .051, (Z+.0045)-.16*(X-.064)-.0012*np.sin(X*900), 1), .00055, .75); groove(np.where(np.abs(Z) < .017, X-.0335+.9*Z**2/.03, 1), .0006, .6)
    for x, z, r_ in ((.006, -.004, .0085), (.060, .018, .005)): q = np.hypot((X-x)/1.25, Z-z-.002*np.sin((X-x)*300)); k *= 1-.16*(.5+.5*np.sin(q*9200))*(q < r_)*np.clip((r_-q)/.002, 0, 1)
    f = np.array([[noise.fractal(Vector((x*60, z*60, 2)), 1, 2, 4) for x in np.linspace(-.08, .08, 128)] for z in np.linspace(-.05, .05, 80)]).repeat(8, 0).repeat(8, 1)
    col = np.array([.60, .475, .375])*(1+.13*f[..., None]+rng.normal(0, .012, (h, w, 1))); return draw('clayfish', np.dstack([np.clip(col*(k+lit)[..., None], 0, 1), np.ones((h, w))]).astype(np.float32))

def clay_fish():
    """Pressed together by hand, 13 cm: lopsided, poked eyes, scales from a fingernail, thumbprints left in. Nose along +X, standing on its belly."""
    m = mat_uv(fish_skin().filepath_raw); n, k = 60, 32; V, F = [], []; L = .134
    def lerp(t, pts): i = max(j for j in range(len(pts)) if pts[j][0] <= t); a = pts[i]; b = pts[min(i+1, len(pts)-1)]; q = (t-a[0])/(b[0]-a[0]) if b[0] > a[0] else 0; q = q*q*(3-2*q); return a[1]+(b[1]-a[1])*q
    HT = [(0, .004), (.05, .0135), (.16, .0235), (.36, .0300), (.56, .0240), (.74, .0115), (.82, .0125), (.92, .0270), (1, .0300)]; BT = [(0, .0035), (.05, .0095), (.18, .0165), (.38, .0185), (.58, .0135), (.74, .0078), (.84, .0060), (1, .0042)]
    for i in range(n+1):
        t = i/n; H, B = lerp(t, HT), lerp(t, BT); cy = .004*math.sin(t*3.4+.4); cz = .002*math.sin(t*5)
        for j in range(k):
            a = 2*math.pi*j/k; c, s = math.cos(a), math.sin(a); y = B*math.copysign(abs(c)**.9, c); z = H*math.copysign(abs(s)**.95, s); x = L*(.5-t)
            if t > .84: x += .020*(t-.84)/.16*(1-abs(z)/H)**1.4*1.1                                   # the tail's notch
            p = Vector((x, y+cy, z+cz)); w = p+Vector((0, 0, 0)); nrm = Vector((0, c/B, s/H)).normalized(); d = .0011*noise.fractal(p*70, 1, 2, 3)+.0016*noise.noise(p*28)
            side = 1 if c > 0 else -1
            for ex, ez, r_, dep in ((.0445, .0075, .0036, .0048), ):                                 # eyes poked with a stick
                q = math.hypot(x-ex, z-ez); d -= dep*math.exp(-(q/r_)**4)*(abs(c) > .2); d += .0013*math.exp(-((q-.0062)/.0017)**2)*(abs(c) > .2)
            for ex, ez, r_, dep, sd in ((.006, -.004, .0125, .0052, 1), (-.016, .004, .0115, .0042, -1), (.060, .018, .006, .001, 1)):   # thumbs
                if sd == side: q = math.hypot((x-ex)/1.25, z-ez)/r_; d -= dep*math.exp(-q**2*1.3)-.0009*math.exp(-((q-1.25)/.3)**2); d -= .00035*math.sin(q*26)*math.exp(-q**2)     # and the print
            if x > .052: d -= .0022*math.exp(-((z+.0035-.10*(x-.064))/.0013)**2)                      # a mouth
            V.append(w+nrm*d)
    for i in range(n):
        for j in range(k): a, b = i*k+j, i*k+(j+1) % k; F.append((a, b, b+k, a+k))
    F.append(tuple(range(k))[::-1]); F.append(tuple(n*k+j for j in range(k))); body = new_obj('fish', [tuple(v) for v in V], F, mat=m); o = [body]
    for x, y, z, sx, sy, sz, rx, ry in ((.006, .001, .0325, .024, .0042, .0125, 0, 8), (.020, .0165, -.011, .0125, .0036, .0085, 42, 20), (.018, -.0165, -.012, .0135, .0038, .0080, -38, 26), (-.012, 0, -.0265, .011, .0040, .0075, 0, 30)):      # fins pinched on
        f = lump((sx, sy, sz), .16, 2, m, 2.0); f.data.transform(Matrix.Translation((x, y+.002, z)) @ Matrix.Rotation(math.radians(ry), 4, 'Y') @ Matrix.Rotation(math.radians(rx), 4, 'X')); o.append(f)
    o = join(o); uv = o.data.uv_layers.active or o.data.uv_layers.new(name='UVMap')
    for l in o.data.loops: c = o.data.vertices[l.vertex_index].co; uv.data[l.index].uv = (c.x/.16+.5, c.z/.10+.5)
    return [o]

def hand_wire():
    """The clay cutter on its own, to hold: handle along -X, bow along +X."""
    return None, {'Tool': clay_wire()}, {}, {'sizes': {'Tool': 512}}

def hand_fish():
    """The clay fish on its own, to keep."""
    return None, {'Tool': clay_fish()}, {}, {'sizes': {'Tool': 1024}, 'ao': .8, 'soft': {'Tool': .75}}

def clay_bank():
    def h(x, y):
        z = .34*min(1, max(0, (x+.02)/.42))**1.3*max(0, 1-(y/.78)**2)*(1 if x < .42 else max(0, 1-(x-.42)/.42)) + .03*bump(x, y, -.1, 0, .5, 1)
        z -= .1*bump(x, y, .2, .1, .15, 1)+.08*bump(x, y, .22, -.2, .13, 1); return z+.022*fbm(x, y, 6, 2)
    gr = ground('brown_mud_02', h, .88, tint=(1.5, 1.14, .92), sat=.9, size=.75, relief=.022, gain=1.12, tex2='farm_soil', mask=lambda x, y: max((x-.36)/.2, math.hypot(x, y)/.34-1.75)+.5*fbm(x, y, 4, 3), tint2=(.85, .78, .7))
    m = mat_box('clay_plaster', .45, (.96, .8, .69), .8); wet = mat_box('clay_plaster', .28, (1, .87, .78), .68, .95)
    def heap(x, y, s, z=None): return clay_chunk(x, y, .052*s, wet, z)
    b = put(asset('wooden_bucket_01', tris=1300), -.12, .36, rot=(0, 0, 30), scale=.68, sink=.015); bz = kit.ground_z(-.12, .36)
    base = [b]+clods(40, m, .08, .45, (.006, .02))+stones(5, .45, .65)
    base.append(put(asset('rusted_spade_01', tris=1100), .12, -.36, rot=(14, -10, 60), scale=.85, sink=.14))
    item = [heap(-.06, .02, 1), heap(-.15, -.08, .8), heap(.03, -.06, .9), heap(-.17, .08, .7), heap(.0, .1, .75), heap(-.05, -.15, .65), heap(-.12, .36, 1.45, bz+.19), heap(-.09, .385, .9, bz+.222)]
    worm = mat_noise((.235, .088, .066), (.36, .155, .12), 60, 22, (.16, .055, .042)); ws = []
    for x, y, a in [(-.03, -.39, 30), (.01, -.32, 120), (-.06, -.31, 80)]:         # not under the knees
        d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); s = Vector((-d.y, d.x, 0)); pts = []
        for i in range(6): q = Vector((x, y, 0))+d*.12*(i/5-.5)+s*R(-.022, .022); q.z = kit.ground_z(q.x, q.y)+.009; pts.append(q)
        ws.append(tube(spline(pts, 20), [.005*(1-.55*abs(2*i/19-1)**4) for i in range(20)], 7, worm))
    plants = [grass([(.5, .1, 0), (.46, -.2, 0), (.55, .3, 0), (.6, -.05, 0), (.4, .42, 0), (.1, .62, 0), (-.5, -.35, 0)], 'bcd', (.8, 1.1), 380), ('dandelion_01', scatter('dandelion_01', ['dandelion_01_e_LOD0'], [(-.45, .4, 0), (.3, -.55, 0)], (1, 1.2), tris=700))]
    tool = clay_wire(); fish = clay_fish(); bpy.context.view_layer.update()
    for o, x, y, a, up in [(o, -.27, -.33, 52, .012) for o in tool]+[(o, -.42, .17, 290, .029) for o in fish]:      # laid down by the right hand; drying beside the bucket
        o.data.transform(Matrix.Translation((x, y, kit.ground_z(x, y)+up)) @ Matrix.Rotation(math.radians(a), 4, 'Z'))
    return gr, {'Base': base, 'Item': item, 'Tool': tool, 'Fish': fish, 'Find_Worms': ws}, {'Plants': plants}, {'soft': {'Fish': .75, 'Tool': .6}}

def smoke_bundle(count=50):
    """A bundle of dried grass tied for one hand, smouldering at its upper end. Upright: smoke leaves along +Z."""
    rnd = random.Random(12); dry = [mat_noise(a, b, 40, grain=(3, 90)) for a, b in (((.30, .20, .075), (.56, .41, .19)), ((.22, .155, .065), (.44, .32, .15)), ((.27, .24, .09), (.47, .42, .19)))]; char = mat_noise((.012, .010, .009), (.075, .062, .052), 120); ember = mat_noise((.60, .085, .008), (1, .30, .03), 160); o = []
    for i in range(count):
        a, k = i*2.39996, math.sqrt((i+.5)/count); c, s = math.cos(a), math.sin(a); top = .118+rnd.uniform(-.018, .012)-.012*k; low = -.130+rnd.uniform(-.010, .016); tw = rnd.uniform(-.25, .25); P = []
        for z, r in ((low, .0155), (-.075, .0125), (-.030, .0118), (.012, .0125), (.060, .0165), (top, .0205)):
            q = a+tw*(z+.13)/.25; P.append((k*r*math.cos(q)+rnd.uniform(-.0009, .0009), k*r*math.sin(q)+rnd.uniform(-.0009, .0009), z))
        o.append(tube(spline(P, 9), [rnd.uniform(.0013, .0021)]*9, 4, dry[i % 3]))
        e = Vector(P[-1]); d = (e-Vector(P[-2])).normalized(); n = rnd.uniform(.008, .022); o.append(tube([e-d*n, e-d*n*.4, e+d*.002], [.0023, .0025, .0016], 4, char))      # burnt ends
        if i % 4 == 1: o.append(tube([e-d*n*1.05, e-d*(n*1.05-.003)], [.0026, .0026], 4, ember))
    twine = mat_noise((.30, .21, .11), (.52, .40, .23), 300, grain=(60, 6))
    for z0, turns in ((-.062, 7), (.016, 4)):
        o.append(tube([((.0141+.0004*math.sin(j*2.1))*math.cos(j*.52), (.0141+.0004*math.sin(j*2.1))*math.sin(j*.52), z0+j/12*.0030) for j in range(turns*12+1)], .0016, 5, twine))
    o.append(tube(spline([(.014, 0, .024), (.021, .004, .020), (.024, .009, .004), (.021, .012, -.012)], 8), .0013, 4, twine)); return [join(o)]

def beeswax_candle():
    """A stubby candle, dipped by hand: never quite round, a few runs down its side. Returns the candle and its flame."""
    wax = mat_noise((.60, .345, .085), (.78, .50, .165), 26, 0, None, 1, (2, 5)); wax['rough'] = .42; dark = mat_noise((.02, .015, .012), (.07, .05, .035), 200)
    b = lathe([(.0, 0), (.0250, .0), (.0268, .002), (.0262, .010), (.0254, .030), (.0258, .050), (.0250, .066), (.0246, .076), (.0238, .0805), (.0215, .0822), (.0180, .0812), (.0120, .0785), (.0, .0770)], 36, wax)
    for v in b.data.vertices: q = noise.fractal(v.co*38, 1, 2, 3)*.0011; v.co += Vector((v.co.x, v.co.y, 0)).normalized()*q if v.co.xy.length > .004 else Vector((0, 0, 0)); v.co.z += .0014*noise.noise(v.co*30)*(v.co.z > .07)
    o = [b]
    for a, n, r in ((.5, .046, .0031), (.95, .022, .0026), (2.7, .034, .0029), (4.1, .058, .0032), (5.4, .018, .0024)):
        f = lambda z: (.0252*math.cos(a), .0252*math.sin(a), z); o.append(tube(spline([f(.0812), f(.0812-n*.5), f(.0812-n)], 9), [r*(.75+.5*(i/8)**3) for i in range(9)], 7, wax)); o.append(put(lump((r*1.3, r*1.3, r*1.6), .05, 2, wax), *f(.0812-n)))
    o.append(tube(spline([(0, 0, .076), (.0005, 0, .083), (.0022, .0006, .0895)], 6), .0011, 5, dark))
    return join(o), lathe([(.0, .0840), (.0038, .0870), (.0056, .0930), (.0050, .1010), (.0026, .1110), (.0, .1200)], 12)

def hand_smoke():
    """The smouldering grass on its own, to hold."""
    return None, {'Tool': smoke_bundle()}, {}, {'sizes': {'Tool': 1024}, 'ao': .9}

def hand_candle():
    """The candle on its own, to keep: its flame is one face, the wax the other."""
    o, fl = beeswax_candle(); n = 64; v = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n, indexing='ij')[0]
    cut('flame', np.dstack([np.full((n, n), 1.0), .62+.33*np.clip(1.2-v, 0, 1), .16+.62*np.clip(.75-v, 0, 1), np.ones((n, n))]).astype(np.float32))
    return None, {'Tool': [o]}, {'Tool': [('flame', [fl])]}, {'sizes': {'Tool': 1024}, 'ao': .8, 'soft': {'Tool': .7}}

def beehive():
    gr = ground('leafy_grass', lambda x, y: .03*bump(x, y, .1, 0, .7, 1)+.012*fbm(x, y, 5, 2), .82, tint=(.78, .88, .58), gain=1.05, tex2='mud_forest', mask=lambda x, y: 1.5-math.hypot(x-.1, y)/.3, size=.9)
    st = put(asset('tree_stump_01', tris=1800), .12, 0, rot=(0, 0, 40), scale=(.46, .46, .7), sink=.1); base = [st]; top = max(v.co.z for v in st.data.vertices); n = 15; prof = []
    R0, H = .175, .33
    for i in range(n):
        t = i/(n-1); r_ = R0*(1-.10*(1-t)**3)*math.sqrt(max(0, 1-(max(0, t-.28)/.72)**2.3)); z = H*t*.94; prof += [(max(.003, r_), z), (max(.003, r_+.010*(1-t*.3)), z+H*.94/n*.5)]
    prof.append((.001, H)); straw = mat_noise((.26, .15, .045), (.56, .37, .14), grain=(26, 330)); hive = lathe(prof, 30, straw)
    for v in hive.data.vertices: v.co += v.co.normalized()*.004*noise.noise(v.co*18)
    hz = top-.05; base.append(put(hive, .12, 0, hz)); dark = mat_noise((.02, .012, .006), (.05, .03, .015), 30)
    d = lathe([(.001, 0), (.022, .002), (.026, .0)], 14, dark); d.data.transform(Matrix.Diagonal((1.25, .8, 1, 1))); ex = R0*.985+.004
    d.data.transform(Matrix.Rotation(math.radians(90), 4, 'Z') @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Rotation(math.radians(180), 4, 'Y')); base.append(put(d, .12-ex-.007, 0, hz+.055))
    board = new_obj('board', [(x, y, z) for z in (0, .012) for x, y in ((-.21, -.17), (.21, -.17), (.21, .17), (-.21, .17))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat=mat_box('moss_wood', .5, (1.3, .95, .8), .25, .9), smooth=False); base.append(put(board, .1, 0, hz-.011))
    item = honeycomb(-.22, .13, 7, 10, rot=(0, 0, 20), seed=2)+honeycomb(-.21, -.13, 6, 8, rot=(0, 8, 75), seed=5)+honeycomb(-.12, .27, 5, 7, rot=(0, 0, 110), seed=9)+honeycomb(-.16, -.02, 8, 9, rot=(0, -62, 8), seed=4, sink=-.045)
    plants = [('flower_gazania', scatter('flower_gazania', ['flower_gazania_'+c+'_LOD0' for c in 'bcd'], [(.1, .46, 0), (.42, .3, 0), (.06, -.57, 0), (.5, -.15, 0)], (.9, 1.15), tris=700)), ('periwinkle_plant', scatter('periwinkle_plant', ['periwinkle_plant_06_LOD0', 'periwinkle_plant_05_LOD0'], [(.34, .46, 0), (.28, -.44, 0), (.55, .1, 0), (-.25, .5, 0)], (1, 1.3), tris=900)), grass(ring(7, .5, .68), 'abc')]
    tool = smoke_bundle(28); can, _ = beeswax_candle(); bpy.data.objects.remove(_); x, y = -.40, -.36; bpy.context.view_layer.update()
    for o in tool: o.data.transform(Matrix.Translation((x, y, kit.ground_z(x, y)+.021)) @ Matrix.Rotation(math.radians(28), 4, 'Z') @ Matrix.Rotation(math.radians(88), 4, 'Y'))      # laid down by the right hand
    can.data.transform(Matrix.Translation((-.072, .132, hz+.0005)))                                                                                                        # on the corner of the hive's board
    return gr, {'Base': base+stones(4, .4, .6), 'Item': item, 'Tool': tool, 'Candle': [can]}, {'Plants': plants, 'Find_Herbs': herb_bunch(-.03, -.40, 70)}, {'sizes': {'Tool': 512, 'Candle': 256}, 'soft': {'Candle': .7}}

def garden_snips(open_=16):
    """Small garden snips for one hand, blades along +Z, handles down. open_: degrees between the blades."""
    steel = mat_noise((.30, .31, .32), (.52, .53, .54), 90, grain=(4, 120)); steel['rough'] = .28; steel['metal'] = 1; edge = mat_noise((.66, .67, .68), (.80, .81, .82), 120); edge['rough'] = .2; edge['metal'] = 1
    wood = mat_noise((.120, .046, .018), (.270, .115, .046), 30, 14, (.075, .027, .011), 1, (3, 60)); wood['rough'] = .5; brass_ = brass(); out = []
    def upright(P, *k, **q):
        """tube() twists where a path runs straight up, so draw it lying down and stand it up."""
        o = tube([(z, y, x) for x, y, z in P], *k, **q)
        for v in o.data.vertices: v.co = Vector((v.co.z, v.co.y, v.co.x))
        o.data.flip_normals(); return o
    def half(s):
        o = []; prof = [(-.0075, -.004), (-.0066, .012), (-.0010, .040), (.0012, .058), (.0026, .0565), (.0060, .040), (.0082, .020), (.0080, .004), (.0050, -.010), (-.0040, -.012)]; n = len(prof); t = .0011
        y0 = .0012*s; V = [(-x*s, y0+d, z) for d in (-t, t) for x, z in prof]; f = [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]+[tuple(range(n))[::-1], tuple(range(n, 2*n))]
        o.append(new_obj('blade', V, f if s > 0 else [q[::-1] for q in f], mat=steel, smooth=False))
        o.append(tube([(.0070*s, y0, .002), (.0060*s, y0, .014), (.0012*s, y0, .038), (-.0010*s, y0, .056)], [.0009, .0010, .0009, .0004], 4, edge))                   # the ground edge: inside, where the blades meet
        H = spline([(.002*s, y0, -.006), (.0085*s, y0*.6, -.022), (.0165*s, 0, -.046), (.0185*s, 0, -.078), (.0140*s, 0, -.108), (.0120*s, 0, -.120)], 20)
        o.append(upright(H[:6], [.0040, .0042, .0044, .0046, .0050, .0052], 8, steel)); o.append(upright(H[4:], [.0054+.0016*math.sin(math.pi*(i/15)**.8)+(.0010 if i > 13 else 0) for i in range(16)], 10, wood, squash=1))
        o.append(upright(H[3:6], [.0060, .0062, .0060], 10, brass_))
        for q in o: q.data.transform(Matrix.Rotation(math.radians(-s*open_/2), 4, 'Y'))
        return o
    out = half(1)+half(-1)
    out.append(put(lathe([(.0, -.0040), (.0042, -.0040), (.0048, -.0032), (.0048, .0032), (.0042, .0040), (.0, .0040)], 14, brass_), 0, 0, 0)); out[-1].data.transform(Matrix.Rotation(math.radians(90), 4, 'X'))
    w = .0068+.030*math.sin(math.radians(open_/2)); out.append(tube([(-w+2*w*i/70, .0034*math.cos(i*.72), -.030+.0034*math.sin(i*.72)) for i in range(71)], .00062, 4, steel))         # the spring between the handles
    return [join(out)]

def herb_leaf_tex(col=1, back=1, tint=(1.06, 1.06, 1.06)):
    """The page's own leaves (herb_film.py), face and back, as one cut-out: the left half the face, the right the back. col: 0 smooth, 1 toothed."""
    im = pixels(bpy.data.images.load(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../web/public/img/gather/herb_leaves.webp')))).copy(); ch = im.shape[0]//3; cw = im.shape[1]//3; n = 256
    def cell(c, r): a = im[(2-r)*ch:(3-r)*ch, c*cw:(c+1)*cw]; y = (np.arange(n)*ch//n); x = (np.arange(n)*cw//n); return a[y][:, x]
    a = np.hstack([cell(col, 0), cell(col, back)]); rgb = a[..., :3]; m = a[..., 3:] > .5; mean = [(rgb[:, i*n:(i+1)*n]*m[:, i*n:(i+1)*n]).sum((0, 1))/max(1, m[:, i*n:(i+1)*n].sum()) for i in (0, 1)]
    for i in (0, 1): q = rgb[:, i*n:(i+1)*n]; q[~m[:, i*n:(i+1)*n, 0]] = mean[i]                          # no dark fringe where it is cut out
    return np.dstack([np.clip(rgb*np.array(tint), 0, 1), a[..., 3]])

def herb_sprig(s=1.0):
    """A short sprig to tuck behind an ear: stem along +Z. Returns the stem and its leaves (each has a face and a paler back)."""
    rnd = random.Random(5); stem = mat_noise((.16, .050, .040), (.34, .115, .085), 60, grain=(4, 90)); P = spline([(0, 0, -.045), (.002, .001, -.01), (.006, .0, .03), (.014, -.001, .066)], 16); o = [tube(P, [.0019-.0010*i/15 for i in range(16)], 6, stem)]; lv = []
    def leaf_(at, a, up, L, roll=0):
        d = Vector((math.cos(a)*math.cos(up), math.sin(a)*math.cos(up), math.sin(up))); side = d.cross(Vector((0, 0, 1))).normalized(); nrm = side.cross(d).normalized(); side = (side*math.cos(roll)+nrm*math.sin(roll)).normalized(); nrm = side.cross(d).normalized(); w = L*.62; n, m = 5, 2
        for back in (0, 1):
            V, F, U = [], [], []
            for i in range(n+1):
                for j in range(m+1):
                    t, q = i/n, j/m*2-1; p = at+d*(L*t)-Vector((0, 0, 1))*(L*.34*t*t)+side*(q*w/2)+nrm*(abs(q)*w*.20-.10*L*math.sin(t*3)*.3); V.append(p-nrm*(.0009*back)); U.append(((.045+.95*t)*.5+.5*back, .02+.96*(q*.5+.5)))
            for i in range(n):
                for j in range(m): k = i*(m+1)+j; f = (k, k+m+1, k+m+2, k+1); F.append(f if back else f[::-1])
            ob = new_obj('hl', V, F, uvs=U, smooth=True, solid=False); lv.append(ob)
    for i, (k, L) in enumerate(((5, .036), (8, .040), (11, .033), (13, .024))):
        a = i*1.57+.5
        for h in (0, 1): leaf_(Vector(P[k]), a+h*math.pi+rnd.uniform(-.2, .2), .42+.12*i+rnd.uniform(-.12, .12), L*rnd.uniform(.92, 1.08), rnd.uniform(-.25, .25))
    leaf_(Vector(P[15]), .3, 1.1, .022); leaf_(Vector(P[15]), 3.3, .95, .019)
    return o, lv

def hand_snips():
    """The garden snips on their own, to hold."""
    return None, {'Tool': garden_snips()}, {}, {'sizes': {'Tool': 1024}, 'ao': .8, 'soft': {'Tool': .7}}

def hand_sprig():
    """The sprig of herbs on its own, to keep and wear behind an ear."""
    o, lv = herb_sprig(); cut('herb_leaf', herb_leaf_tex()); return None, {'Tool': o}, {'Tool': [('herb_leaf', lv)]}, {'sizes': {'Tool': 256}, 'soft': {'Tool': .5}}

def herb_patch():
    gr = ground('farm_soil', lambda x, y: .05*bump(x, y, .05, 0, .75, 1)+.018*fbm(x, y, 6, 2), .8, tint=(.85, .78, .7), tex2='sparse_grass', mask=lambda x, y: math.hypot(x, y)/.42-.95+.5*fbm(x, y, 3, 1), gain2=1.5)
    base = clods(50, mat_box('farm_soil', .35, (.72, .64, .57), .85), .1, .55, (.004, .014))+stones(8, .4, .66)+[put(asset('wicker_basket_02', 'wicker_basket_02_base', 1100), -.38, .3, rot=(0, 0, 25), scale=.8, sink=.005)]
    spots = []
    while len(spots) < 16:                                                                                # nobody's rows
        q = (R(-.17, .31), R(-.34, .34))
        if all(math.hypot(q[0]-a, q[1]-b) > .108 for a, b in spots): spots.append(q)
    tall = [put(asset('shrub_03', 'shrub_03_'+random.choice('aabcd'), 430), x, y, rot=(R(-12, 12), R(-12, 12), R(0, 360)), scale=(k*1.35, k*1.35, k), sink=.06) for x, y in spots for k in [R(.75, 1.0)]]
    low = [put(asset('nettle_plant', 'nettle_plant_'+n+'_LOD0', 480), x, y, rot=(R(-6, 6), R(-6, 6), R(0, 360)), scale=R(1.1, 1.5), sink=.01) for x, y, n in [(.42, .1, 'medium_a'), (.38, -.32, 'medium_b'), (.05, .36, 'medium_a'), (-.3, -.36, 'small_a'), (.44, -.08, 'medium_b')]]
    plants = [('nettle_plant', low), ('periwinkle_plant', scatter('periwinkle_plant', ['periwinkle_plant_06_LOD0'], [(.45, .3, 0), (-.05, -.48, 0), (.2, .48, 0)], (1, 1.3), tris=700)), ('shrub_sorrel_01', scatter('shrub_sorrel_01', ['shrub_sorrel_01_'+c for c in 'abe'], ring(6, .5, .68), (1.2, 1.8), tris=300))]
    tool = garden_snips(); x, y = -.37, -.33; bpy.context.view_layer.update()
    for o in tool: o.data.transform(Matrix.Translation((x, y, kit.ground_z(x, y)+.0085)) @ Matrix.Rotation(math.radians(128), 4, 'Z') @ Matrix.Rotation(math.radians(90), 4, 'X'))      # laid down by the right hand
    return gr, {'Base': base, 'Tool': tool, 'Find_Beeswax': honeycomb(-.12, -.43, rot=(0, 0, 60))}, {'Plants': plants, 'Item': [('shrub_03', tall)]}, {'sizes': {'Tool': 512}, 'soft': {'Tool': .7}}

class Heap:
    """Many small shapes in one mesh: a thousand leaves as a thousand objects takes minutes."""
    def __init__(s): s.V, s.F, s.U = [], [], []
    def leaf(s, at, d, L, w, roll=0, droop=.3, back=0):
        d = d.normalized(); side = d.cross(Vector((0, 0, 1))); side = side.normalized() if side.length > .1 else Vector((1, 0, 0)); nrm = side.cross(d); side = side*math.cos(roll)+nrm*math.sin(roll); b = len(s.V)
        for i in range(3):
            t = i/2
            for q in (-1, 1): s.V.append(at+d*(L*t)-Vector((0, 0, 1))*(L*droop*t*t)+side*(q*w/2)); s.U.append(((.03+.94*t)*.5+.5*back, .5+.48*q))
        for i in (0, 1): k = b+i*2; s.F.append((k, k+1, k+3, k+2))
    def ball(s, at, r, seg=7, rings=4):
        b = len(s.V)
        for j in range(rings+1):
            a = math.pi*j/rings
            for i in range(seg): q = 2*math.pi*i/seg; s.V.append(at+Vector((math.sin(a)*math.cos(q), math.sin(a)*math.sin(q), math.cos(a)))*r); s.U.append((i/seg, 1-j/rings))
        for j in range(rings):
            for i in range(seg): k = (i+1) % seg; s.F.append((b+j*seg+i, b+(j+1)*seg+i, b+(j+1)*seg+k, b+j*seg+k))
    def done(s, name, mat=None, solid=False): return new_obj(name, s.V, s.F, s.U, mat, True, solid)

def berry_canes(n=15, wide=.36, tall=.62, seed=3, thick=1, leaves=1, clusters=30, front=None):
    """A berry bush on its own: woody canes that arch outwards, whole leaves, bunches hanging from the twigs.
    Returns (stems, leaf mesh, berry mesh, where the bunches hang). front: only bunches on that side."""
    rnd = random.Random(seed); R_ = rnd.uniform; bark = mat_noise((.10, .062, .038), (.27, .185, .12), 60, grain=(3, 40)); stems, lf, br, ends = [], Heap(), Heap(), []
    def dress(P, r0, L, every):
        n_ = len(P)
        for i in range(2, n_):
            if (i % every) or rnd.random() > leaves: continue
            d = (P[i]-P[i-1]).normalized(); a = i*2.4+R_(-.5, .5); side = d.cross(Vector((math.cos(a), math.sin(a), .3))).normalized(); v = d*R_(.25, .7)+side+Vector((0, 0, R_(.0, .5))); l = L*R_(.75, 1.15); lf.leaf(P[i], v, l, l*.56, R_(-.5, .5), R_(.15, .55), rnd.random() < .12)
    for i in range(n):
        a = i*2.39996+R_(-.3, .3); k = math.sqrt((i+.6)/n); out = Vector((math.cos(a), math.sin(a), 0)); far = wide*(.35+.65*k)*R_(.85, 1.1); top = tall*(1.05-.42*k*k)*R_(.88, 1.06); b = out*R_(.01, .07)
        P = spline([b-Vector((0, 0, .04)), b+out*far*.22+Vector((0, 0, top*.45)), b+out*far*.62+Vector((0, 0, top*.88)), b+out*far+Vector((0, 0, top*.92))], 20); P = [q+Vector((R_(-.004, .004), R_(-.004, .004), 0)) for q in P]
        stems.append(tube(P, [thick*(.0068*(1-j/24)) for j in range(20)], 5, bark)); dress(P, 0, .062, 1)
        for j in (6, 9, 11, 13, 15, 17):
            s = P[j]; w = a+R_(-1.5, 1.5); d = Vector((math.cos(w), math.sin(w), R_(.05, .9))).normalized(); ln = R_(.09, .17)*(1.1-.02*j); Q = spline([s, s+d*ln*.5+Vector((0, 0, .012)), s+d*ln-Vector((0, 0, ln*.12))], 9); stems.append(tube(Q, [thick*.0030*(1-.6*q/8) for q in range(9)], 3, bark)); dress(Q, 0, .058, 1); ends.append(Q[-2])
    rnd.shuffle(ends); hung = []
    for e in ends:
        if len(hung) >= clusters: break
        if (front and (e-front).length > front.length) or e.z < .13 or any((e-h).length < .075 for h in hung): continue
        hung.append(e); m = rnd.randint(6, 9)
        for q in range(m): t = q/(m-1); a = q*2.4; r = .0105*math.sin(.5+2.3*t); br.ball(e+Vector((r*math.cos(a), r*math.sin(a), -.016-.040*t)), .0078*(1-.28*t)*R_(.92, 1.06), 6, 3)
    return stems, lf.done('leaves'), br, hung

def berry_bed():
    """Where the berries of the lower layer sit in the basket: the same for its bumps and its picture."""
    rnd = random.Random(9); low = []
    for i in range(4000):
        a, r = rnd.uniform(0, 6.28), .062*math.sqrt(rnd.random()); p = (r*math.cos(a), r*math.sin(a))
        if all(math.hypot(p[0]-x, p[1]-y) > .0112 for x, y in low): low.append(p)
    return low

def berry_basket():
    """A small basket for one hand, its handle over the top. Returns the basket and the berries in it."""
    o = asset('wicker_basket_02', 'wicker_basket_02_base', 900); s = o.dimensions.copy(); k = .145/max(s.x, s.y); o.data.transform(Matrix.Diagonal((k, k, .098/s.z, 1))); cane = mat_noise((.26, .145, .060), (.50, .32, .15), 50, grain=(4, 60)); z0 = min(v.co.z for v in o.data.vertices); o.data.transform(Matrix.Translation((0, 0, -z0))); out = [o]
    for ph in (0, math.pi):                                                                          # two canes wound round each other
        P = []
        for i in range(41): a = math.pi*i/40; w = ph+i*.62; r = .0031; P.append(((.0685+r*math.cos(w))*math.cos(a), r*math.sin(w)*1.1, .070+(.128+r*math.cos(w))*math.sin(a)))
        out.append(tube([(z, y, x) for x, y, z in P], .0034, 6, cane)); q = out[-1]
        for v in q.data.vertices: v.co = Vector((v.co.z, v.co.y, v.co.x))
        q.data.flip_normals()
    h = Heap(); rnd = random.Random(4); at = []
    for i in range(700):
        a, r = rnd.uniform(0, 6.28), .056*math.sqrt(rnd.random()); p = Vector((r*math.cos(a), r*math.sin(a), .082+.016*(1-(r/.056)**2)+rnd.uniform(-.003, .003)))
        if all((p-q).length > .0122 for q in at): at.append(p); h.ball(p, rnd.uniform(.0066, .0080), 8, 5)
    # the berries below those: one bumpy sheet to the wall, so no gap shows from above
    h.U = [(u*.5, v) for u, v in h.U]; low = berry_bed()
    b, rings, seg = len(h.V), 15, 44
    for j in range(rings+1):
        for i in range(seg):
            a, r = 2*math.pi*(i+.5*(j % 2))/seg, .0615*j/rings; x, y = r*math.cos(a), r*math.sin(a); d = min(math.hypot(x-p, y-q) for p, q in low); k = math.sqrt(max(0, 1-(d/.0078)**2))
            h.V.append(Vector((x, y, .0765+.014*(1-(r/.0615)**2)+.0055*k))); h.U.append((.75+.24*x/.0615, .5+.48*y/.0615))
    for j in range(rings):
        for i in range(seg): k = (i+1) % seg; h.F.append((b+j*seg+i, b+(j+1)*seg+i, b+(j+1)*seg+k, b+j*seg+k))
    return out, h

def berry_tex():
    """Red berries. Left half: one berry, light from above, a soft shine, a darker foot. Right half: the packed layer below, from above."""
    n = 256; v, u = np.meshgrid((np.arange(n)+.5)/n, (np.arange(n)+.5)/n, indexing='ij'); k = .42+.58*np.clip(v*1.15, 0, 1); shine = np.exp(-(((u-.3)/.10)**2+((v-.80)/.07)**2)); c = np.array([.80, .045, .060])*k[..., None]+np.array([.9, .7, .7])*(.55*shine)[..., None]
    x, y = (u-.5)/.48*.0615, (v-.5)/.48*.0615; P = np.array(berry_bed()); D = np.hypot(x[..., None]-P[:, 0], y[..., None]-P[:, 1]); q = D.argmin(2); d = np.clip(D.min(2)/.0072, 0, 1); dx, dy = (x-P[q, 0])/.0072, (y-P[q, 1])/.0072
    tone = (.80+.35*np.random.default_rng(2).random(len(P)))[q]; lit = (.10+.72*np.sqrt(1-d*d))*tone*(1-.55*np.clip((d-.72)/.28, 0, 1)); sh = np.exp(-(((dx+.28)/.20)**2+((dy-.30)/.20)**2)); bed = np.array([.80, .045, .060])*lit[..., None]+np.array([.9, .7, .7])*(.38*sh)[..., None]
    return np.dstack([np.clip(np.hstack([c, bed]), 0, 1), np.ones((n, n*2))]).astype(np.float32)

def hand_basket():
    """The berry basket on its own, to hold and to keep: face 0 the berries, face 1 the basket."""
    o, h = berry_basket(); cut('berries', berry_tex()); return None, {'Tool': o}, {'Tool': [('berries', [h.done('b')])]}, {'sizes': {'Tool': 1024}, 'ao': .85, 'soft': {'Tool': .6}}

def berry_bush():
    gr = ground('leafy_grass', lambda x, y: .035*bump(x, y, .12, 0, .7, 1)+.012*fbm(x, y, 5, 2), .82, tint=(.78, .88, .58), gain=1.05, tex2='mud_forest', mask=lambda x, y: 1.5-math.hypot(x-.14, y)/.24, size=.9)
    stems, lf, br, hung = berry_canes(); at = Matrix.Translation((.15, 0, kit.ground_z(.15, 0))); red = mat_noise((.42, .012, .02), (.68, .05, .04), 50)
    for o in stems+[lf]: o.data.transform(at)
    it = br.done('berries', red); it.data.transform(at); cut('bush_leaf', herb_leaf_tex(0, 2, (.80, .92, .80)))
    tool, _ = berry_basket(); x, y = -.36, -.35; bpy.context.view_layer.update()
    for o in tool: o.data.transform(Matrix.Translation((x, y, kit.ground_z(x, y)-.002)) @ Matrix.Rotation(math.radians(35), 4, 'Z'))
    clear = lambda P: [p for p in P if math.hypot(p[0]-x, p[1]-y) > .17]           # no grass through the basket
    fallen = [put(lump((.0078,)*3, .04, 1, red), a, b, sink=.001) for a, b in ((-.17, .16), (-.12, -.20), (-.20, -.05), (.05, .36), (-.06, .30))]      # nobody caught these
    plants = [('bush_leaf', [lf]), ('shrub_sorrel_01', scatter('shrub_sorrel_01', ['shrub_sorrel_01_'+c for c in 'abe'], clear(ring(6, .45, .65)), (1.2, 1.8), tris=300)), grass(clear(ring(7, .52, .68)), 'abc')]
    return gr, {'Base': stones(5, .45, .65)+stems+fallen, 'Item': [it], 'Tool': tool}, {'Plants': plants, 'Find_Herbs': herb_bunch(-.14, .40, 60)}, {'sizes': {'Tool': 512}, 'soft': {'Tool': .6}}

def scallop_mesh(col):
    """One scallop shell, hinge at the middle, the fan along +X, its back up."""
    V, F = [(0, 0, 0)], []; n, m = 26, 5
    for j in range(1, m+1):
        for i in range(n+1): q = math.radians(-68+136*i/n); r = .038*j/m*(1+.035*math.cos(i*math.pi)*j/m); V.append((r*math.cos(q)*(1.04-.1*abs(math.sin(q))), r*math.sin(q), .016*math.sin(math.pi*(.12+.76*(j/m)))*(1-.35*math.sin(q)**2)+(.0016*(1 if i % 2 else -1)*j/m)))
    for i in range(n): F.append((0, i+1, i+2))
    for j in range(m-1):
        for i in range(n): k = 1+j*(n+1)+i; F.append((k, k+n+1, k+n+2, k+1))
    o = new_obj('scallop', V, F, mat=col, smooth=False, solid=False); double(o, .0012); return o

SHELLS = ((.42, .19, .11), (.68, .42, .3)), ((.5, .43, .34), (.74, .68, .58)), ((.3, .15, .13), (.58, .36, .3))

def hand_necklace():
    """A cord with five shells, to keep and wear. x is the wearer's left, -y the front; the middle of the neck's foot is the middle."""
    cord = mat_noise((.13, .075, .040), (.30, .19, .105), 90, grain=(5, 260)); pearl = mat_noise((.62, .54, .46), (.84, .78, .70), 120); wood = mat_noise((.16, .085, .045), (.33, .19, .10), 120); o = []
    def at(a):                                                                              # a = 0 in front, going round by the left
        f = .5+.5*math.cos(a); return Vector((.092*math.sin(a)*(1-.10*f*f), -.078*math.cos(a)-.010*f**3, -.088*f**2.1+.012*(1-f)))
    P = [at(2*math.pi*i/56) for i in range(57)]; o.append(tube([p for p in P], .0016, 6, cord)); o.append(tube([p+Vector((0, 0, .0013))+.0012*Vector((math.cos(i*2.1), math.sin(i*2.1), 0)) for i, p in enumerate(P)], .0011, 5, cord))
    knot = lump((.0042, .0036, .0036), .2, 2, cord); knot.data.transform(Matrix.Translation(at(math.pi))); o.append(knot)
    for a, s, c in ((0, 1.02, 1), (.34, .70, 0), (-.34, .70, 0), (.64, .52, 2), (-.64, .52, 2)):
        p = at(a); q = scallop_mesh(mat_noise(*SHELLS[c], 60)); lean = math.radians(12)
        M = Matrix(((0, 1, 0), (0, 0, -1), (-1, 0, 0))).to_4x4()                                # hanging, its back to the front
        q.data.transform(Matrix.Translation(p+Vector((0, -.0025, .001))) @ Matrix.Rotation(-a*.85, 4, 'Z').inverted() @ Matrix.Rotation(lean, 4, 'X').inverted() @ M @ Matrix.Scale(s, 4)); o.append(q)
        loop = lump((.0032, .0032, .0032), .1, 2, cord); loop.data.transform(Matrix.Translation(p)); o.append(loop)
    for i, a in enumerate((.17, .49, .80, .90)):
        for s in (-1, 1): b = lump((.0046,)*3 if i != 3 else (.0036,)*3, .05, 2, pearl if i % 2 == 0 else wood); b.data.transform(Matrix.Translation(at(a*s))); o.append(b)
    return None, {'Tool': o}, {}, {'sizes': {'Tool': 1024}, 'ao': .8, 'soft': {'Tool': .7}}

def beach_pile():
    gr = ground('damp_beach_sand', lambda x, y: .05*bump(x, y, .1, 0, .7, 1)+.016*fbm(x, y, 4, 2), .85, tint=(1.12, 1.03, .88), size=1.3, relief=.01)
    pale = (1.55, 1.5, 1.4); base = [put(asset('dry_branches_medium_01', 'dry_branches_medium_01_a', 3000, pale, .45), .20, .05, rot=(0, 0, 65), scale=.85, sink=.03), put(asset('dry_branches_medium_01', 'dry_branches_medium_01_b', 1400, pale, .45), .26, -.08, rot=(4, 0, 110), scale=.8, sink=.0), put(asset('dry_branches_medium_01', 'dry_branches_medium_01_c', 1000, pale, .45), .04, .36, rot=(0, 0, 20), scale=.7, sink=.02)]
    base += stones(14, .2, .68, (.3, .8), (.95, .92, .88))+seaweed(.24, .18, 22, .16)+seaweed(.28, -.3, 16, .13)
    item = []; A, B, C = SHELLS
    # all of them in front of the knees, where the hands go
    for x, y, a, s, t in [(-.10, .05, 40, 1.1, A), (-.05, -.1, 150, 1, B), (-.15, -.05, 260, .9, C), (-.13, .17, 310, 1, B), (.03, .11, 80, .8, A), (-.17, .09, 10, .8, B), (-.09, -.21, 200, .9, A)]: item.append(put(scallop_mesh(mat_noise(*t, 14)), x, y, rot=(R(-8, 8), R(-8, 8), a), scale=s, sink=.003))
    item += [put(asset('lambis_shell', tris=800), .05, -.2, rot=(0, 0, 120), scale=.9, sink=.008), put(asset('lambis_shell', tris=600, tint=(1.1, 1.05, 1)), -.16, -.30, rot=(160, 0, 30), scale=.6, sink=.008)]
    glass = []
    for x, y, c1, c2 in [(-.10, -.40, (.03, .17, .10), (.08, .30, .19)), (-.05, -.35, (.03, .13, .24), (.09, .27, .4)), (-.02, -.43, (.30, .42, .38), (.48, .6, .55)), (-.15, -.46, (.12, .05, .01), (.24, .11, .02))]:
        glass.append(put(lump((R(.016, .022), R(.012, .016), .0075), .22, 2, mat_noise(c1, c2, 40)), x, y, rot=(0, 0, R(0, 360)), sink=.001))
    return gr, {'Base': base, 'Item': item, 'Find_Glass': glass, 'Find_Waterweed': seaweed_green(-.12, .42)}, {'Plants': [grass([(.5, .35, 0), (.58, .2, 0), (.5, -.4, 0), (.62, -.2, 0)], 'cd', (.8, 1.1), 420)]}, {}

def seaweed_green(x, y):
    return seaweed(x, y, 14, .08, .22, ((.05, .11, .012), (.13, .22, .04)))

ALL = ['worm_patch', 'grasshopper_meadow', 'corn_basket', 'minnow_shallows', 'shrimp_trap', 'bread_picnic', 'cricket_log', 'leech_bog', 'glow_grubs', 'clay_bank', 'beehive', 'herb_patch', 'berry_bush', 'beach_pile']

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; name = a[1]; here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, '-' + name); out = out if os.path.isdir(out) else os.path.join(here, name)   # '-' = finished
    os.makedirs(out+'/preview', exist_ok=True)
    start(a[0], out, 7); gr, solids, greens, o = globals()[name]()
    shots = o.pop('shots', [FRONT, PLAYER, CLOSE, EMPTY]); dark = o.pop('dark', False)
    objs = finish(name, gr, solids, greens, **o)
    if gr: preview(name, objs, shots, dark=dark)
