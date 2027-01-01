"""The cricket game's picture ("Hush"): three slow creep-ins under the log at dusk, filmed in the real scene, and
the bits laid over them (cricket, leaf, hands, finds). Nothing here goes in-world.

    blender -b -P hush_film.py -- <_assets> take <0|1|2> [every]     -> hush_<take>_<frame>.webp and hush_<take>.json
    blender -b -P hush_film.py -- <_assets> bits                     -> hush_<name>.webp
"""
import sys, os, math, random, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, kit
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from kit import *
import scenes
from scenes import R

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))
W, H, N = 700, 500, 16
# where the cricket sits, where we start, and where a find lies beside the way
TAKES = [dict(c=(-.05, .235), s=(-.78, .38), side=1), dict(c=(-.07, -.02), s=(-.80, -.16), side=1), dict(c=(-.05, -.255), s=(-.72, -.56), side=-1)]

def lit():
    """kit's materials glow (made for baking): light them instead."""
    for m in bpy.data.materials:
        nt = m.node_tree; e = next((n for n in nt.nodes if n.type == 'EMISSION'), None) if nt else None
        if not e: continue
        b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.inputs['Roughness'].default_value = m.get('rough', .8); b.inputs['Specular IOR Level'].default_value = .3
        if e.inputs[0].links: nt.links.new(e.inputs[0].links[0].from_socket, b.inputs['Base Color'])
        nt.links.new(b.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0]); nt.nodes.remove(e)

def dead_leaf(n, w, mat, curl=.5, twist=.3):
    """One fallen leaf, curled, with a stem."""
    V, F, U = [], [], []; a, b = 26, 10; q = R(0, 6)
    for i in range(a+1):
        t = i/a; hw = w*(math.sin(math.pi*min(1, t*.97+.015)**.82)**.85)*(1+.035*math.sin(t*44+q))
        for j in range(b+1):
            u = 2*j/b-1; x = n*(t-.5); z = curl*n*.5*(2*t-1)**2+curl*w*1.1*u*u-.0009*math.exp(-(u/.14)**2)+.0012*math.sin(t*15+q)*abs(u)+.0007*math.sin(t*58-abs(u)*9)*abs(u)
            V.append((x, hw*u+twist*w*(t-.5)*u, z+twist*w*(t-.5)*u)); U.append((u*.5+.5, t))
    for i in range(a):
        for j in range(b): k = i*(b+1)+j; F.append((k, k+1, k+b+2, k+b+1))
    o = new_obj('deadleaf', V, F, U, mat, solid=False)
    return join([o, tube([(-n*.5, 0, curl*n*.5), (-n*.66, .002, curl*n*.62), (-n*.8, .005, curl*n*.6)], [.0008, .0007, .0009], 6, mat)])

def leaf_mats():
    """One drawn leaf skin with veins, in five autumn colours."""
    h, w = 768, 384; v, u = np.meshgrid((np.arange(h)+.5)/h, (np.arange(w)+.5)/w*2-1, indexing='ij'); au = abs(u)
    f = (v*11-au*3.2) % 1; d = np.minimum(f, 1-f); side = np.exp(-(d/(.035+.03*(1-au)))**2)*(1-.55*au); mid = np.exp(-(au/.035)**2)
    f2 = (v*46+au*17) % 1; fine = np.exp(-(np.minimum(f2, 1-f2)/.16)**2)*.25
    rng = np.random.default_rng(3); g = np.zeros((h, w))
    for s in (6, 14, 40, 110):
        c = rng.random((s*2+2, s+2)); y = np.linspace(0, s*2, h); x = np.linspace(0, s, w); yi, xi = y.astype(int), x.astype(int); fy, fx = (y-yi)[:, None], (x-xi)[None]
        g += ((c[yi][:, xi]*(1-fy)+c[yi+1][:, xi]*fy)*(1-fx)+(c[yi][:, xi+1]*(1-fy)+c[yi+1][:, xi+1]*fy)*fx-.5)/s**.35
    k = .62+.16*np.sin(np.pi*f)*(1-.4*au)+.75*g; spots = np.clip((g-.28)*6, 0, 1)*.45
    k = (k*(1-spots)*(1-.22*np.clip(au*6-5, 0, 1))+.20*side+.30*mid+.08*fine)[..., None]
    a = np.dstack([np.clip(k*np.array([1, .96, .9])+.02*g[..., None], 0, 1), np.ones((h, w))]).astype(np.float32); im = draw('leafskin', a); out = []
    for tint in [(.66, .27, .10), (.80, .55, .30), (.42, .22, .12), (.88, .60, .20), (.50, .40, .30)]:
        m = mat_uv(im.filepath_raw, tint, 1, 1.0); m['rough'] = .6; out.append(m)
    return out

def backdrop():
    """Woods beyond, out of focus, under the last of the light."""
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -.01)); bpy.context.object.data.materials.append(mat_box('mud_forest', 1.4, (.5, .5, .5)))
    green = mat_noise((.004, .006, .005), (.011, .014, .009), 9); bark = mat_noise((.02, .016, .013), (.05, .04, .03), 12); rs = random.Random(5)
    for i in range(70): a = rs.uniform(-1.25, 1.25); d = rs.uniform(2.6, 5); r = rs.uniform(.2, .5); put(lump((r, r, r*rs.uniform(.6, 1.1)), 1.1, 4, green, 5), d*math.cos(a), d*math.sin(a), -.1)
    for i in range(22): a = rs.uniform(-1.2, 1.2); d = rs.uniform(3, 6.5); x, y = d*math.cos(a), d*math.sin(a); w = rs.uniform(.05, .13); tube([(x, y, -.1), (x+rs.uniform(-.1, .1), y+rs.uniform(-.15, .15), 2), (x, y+rs.uniform(-.3, .3), 5)], [w, w*.85, w*.6], 8, bark)

def dusk(power=1):
    sc = bpy.context.scene; col = sc.collection
    nt = sc.world.node_tree; bg = nt.nodes['Background']; bg.inputs[1].default_value = .6*power
    co = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); r = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(co.outputs['Generated'], sp.inputs[0]); nt.links.new(sp.outputs[2], r.inputs[0]); nt.links.new(r.outputs[0], bg.inputs[0])
    e = r.color_ramp.elements; e[0].position = 0; e[0].color = (.62, .33, .20, 1); e[1].position = .75; e[1].color = (.045, .09, .22, 1); m = e.new(.16); m.color = (.36, .27, .33, 1); m = e.new(.36); m.color = (.11, .16, .32, 1)
    def light(kind, name, energy, color, loc, at, **k):
        l = bpy.data.objects.new(name, bpy.data.lights.new(name, kind)); l.data.energy = energy; l.data.color = color; l.location = loc
        l.rotation_euler = (Vector(at)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); col.objects.link(l)
        for a, v in k.items(): setattr(l.data, a, v)
    light('SUN', 'last light', 2.3*power, (1, .58, .30), (-2.2, 2.6, .9), (0, 0, 0), angle=.06)     # low and warm, from behind on the left
    light('AREA', 'sky', 5*power, (.45, .62, 1), (-.6, -1, 1.6), (0, 0, 0), size=1.6)
    sc.view_settings.view_transform = 'Filmic'; sc.view_settings.look = 'Medium High Contrast'; sc.view_settings.exposure = .55
    sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 16; sc.render.image_settings.file_format = 'WEBP'
    sc.render.resolution_x, sc.render.resolution_y = W, H

def camera(lens=30):
    sc = bpy.context.scene; c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); sc.camera = c; c.data.lens = lens; c.data.clip_start = .005; return c
def aim(c, eye, at): c.location = eye; c.rotation_euler = (Vector(at)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.view_layer.update()

def take(k, every=1):
    t = TAKES[k]; gr, solids, greens, _ = scenes.cricket_log(); tmp = kit.ground_z
    for key in ('Find_Beeswax',):
        x = solids.pop(key); [bpy.data.objects.remove(o) for o in (x if isinstance(x, list) else [x])]
    for aid, os_ in greens.pop('Find_Herbs'): [bpy.data.objects.remove(o) for o in os_]
    base = solids['Base']
    for o in base: o['keep'] = 1
    finish('film', None, {'Item': [put(lump((.001,)*3, .1, 1, mat_noise((0, 0, 0), (0, 0, 0))), 0, 0, -1)]}, greens)      # the plants' cut-out materials
    g = gr[0]; g.data.materials.clear(); g.data.materials.append(mat_box('forest_leaves_03', .55, (.95, .86, .78), .95, .95)); g.hide_render = False
    mats = leaf_mats(); random.seed(40+k); cx, cy = t['c']; sx, sy = t['s']
    for i in range(330):                                                                    # litter, thickest along the way in
        u = R(0, 1)**.7; x = sx+(cx-sx)*u+R(-.1, .12); y = sy+(cy-sy)*u+R(-.34, .34)*(1-.45*u)
        if x > -.02 or math.hypot(x-cx, y-cy) < .035: continue
        n = R(.028, .062); d = abs((y-sy)-(cy-sy)*u)
        put(dead_leaf(n, n*R(.24, .36), random.choice(mats), R(.1, .7), R(-.5, .5)), x, y, rot=(R(-22, 22), R(-22, 22), R(0, 360)), sink=.006 if d > .04 else .009)
    for i in range(16): a = R(0, 6.28); x, y = R(-.6, -.05), cy+R(-.3, .3); put(tube([(0, 0, 0), (.05, .006, .004), (.1, -.004, .002)], [.0022, .0018, .001], 6, mat_noise((.12, .08, .05), (.25, .18, .11), 60)), x, y, rot=(0, R(-6, 6), R(0, 360)), sink=.001)
    backdrop(); lit(); dusk(); c = camera(26); sc = bpy.context.scene; sc.cycles.samples = 56; sc.render.image_settings.quality = 62
    c.data.dof.use_dof = True; c.data.dof.aperture_fstop = 5.6
    goal = Vector((cx, cy, tmp(cx, cy)+.016)); fx = Vector((sx+(cx-sx)*.80, sy+(cy-sy)*.80+t['side']*.075, 0)); fx.z = tmp(fx.x, fx.y)+.008
    way = Vector((cx-sx, cy-sy, 0)); far, near = way.length, .135; way.normalize(); out = []
    for i in range(N):
        d = far*(near/far)**(i/(N-1)); p = (far-d)/(far-near);          # every step grows the picture by the same bit
        hgt = .20*(1-p)**1.3+.052; e = goal-way*d; e.z = tmp(e.x, e.y)*.6+goal.z*.4+hgt
        aim(c, e, goal+Vector((0, 0, .035*(1-p)+.006))); c.data.dof.focus_distance = (goal-e).length; c.data.dof.aperture_fstop = 1.6+4*p
        def at(v): q = world_to_camera_view(sc, c, v); return [round(q.x*W, 1), round((1-q.y)*H, 1), round(W*c.data.lens/36/max(.02, q.z), 1)]      # x, y, px a metre
        out.append({'c': at(goal), 'f': at(fx) if (fx-e).dot(way) > .05 else None})
        if i % every: continue
        sc.render.filepath = os.path.join(OUTDIR, f'hush_{k}_{i}.webp'); bpy.ops.render.render(write_still=True)
    json.dump(out, open(os.path.join(OUTDIR, f'hush_{k}.json'), 'w'), separators=(',', ':')); print('TAKE', k)

def cricket():
    """A field cricket from the front left, peeping out."""
    shell = mat_noise((.030, .018, .010), (.085, .048, .024), 220); shell['rough'] = .28; leg = mat_noise((.05, .028, .014), (.12, .07, .035), 200); leg['rough'] = .4
    o = [lathe([(.0001, -.0115), (.0026, -.0105), (.0040, -.007), (.0044, -.002), (.0042, .003), (.0044, .0042), (.0045, .0078), (.0041, .0085)], 24, shell), lathe([(.0038, .0083), (.0043, .0098), (.0040, .0122), (.0026, .0139), (.0001, .0145)], 24, shell)]
    for b in o: b.data.transform(Matrix.Rotation(math.radians(90), 4, 'Y'))                  # along +X
    for s in (-1, 1):
        o.append(put(lump((.0009, .0006, .0011), 0, 2, mat_noise((.004, .003, .002), (.01, .008, .006))), .0122, s*.0032, .0014)); o[-1].data.materials[0]['rough'] = .08
        o.append(tube([(-.002, s*.0040, .000), (-.0075, s*.0078, .0085), (-.0105, s*.0088, .0100)], [.0021, .0016, .0008], 10, leg)); o.append(tube([(-.0105, s*.0088, .0100), (-.0135, s*.0090, .0015), (-.0150, s*.0092, -.0042)], [.0008, .0006, .0005], 8, leg))
        for x, dx in ((.0035, .003), (.008, .0065)): o.append(tube([(x, s*.0036, -.001), (x+dx*.5, s*.0075, .0012), (x+dx, s*.0105, -.0042)], [.0008, .0006, .0004], 8, leg))
        o.append(tube([(.0138, s*.0008, -.002), (.0150, s*.0012, -.0036)], [.0005, .0003], 6, leg))
    return join(o)

def hand():
    """A cupped left hand as you see your own: wrist below, back of the hand up, thumb to the right.
    Cut from MakeHuman's base body (CC0) and bent with its own bones. Hand length = 1."""
    D = f'{kit.ASSETS}/makehuman/'; sk = json.load(open(D+'default.mhskel')); W_ = json.load(open(D+'default_weights.mhw'))['weights']; P, F, body = [], [], False
    for l in open(D+'base.obj'):
        q = l.split()
        if not q: continue
        if q[0] == 'v': P.append(Vector(map(float, q[1:4])))
        elif q[0] == 'g': body = q[1] == 'body'
        elif q[0] == 'f' and body: F.append([int(x.split('/')[0])-1 for x in q[1:]])
    J = lambda b, e: sum((P[i] for i in sk['joints'][sk['bones'][b][e]]), Vector())/len(sk['joints'][sk['bones'][b][e]])
    o = J('wrist.L', 'head'); y = (J('finger3-1.L', 'head')-o).normalized(); x = J('finger2-1.L', 'head')-J('finger5-1.L', 'head'); x = (x-y*x.dot(y)).normalized(); z = x.cross(y); size = (J('finger3-3.L', 'tail')-o).length
    M = Matrix((x, y, z)); loc = lambda v: M @ (v-o)/size
    turn = {'finger1-1.L': (18, 0, -4), 'finger1-2.L': (0, 0, 8), 'finger1-3.L': (0, 0, 16), 'wrist.L': (-4, 0, 0)}
    for n, (sp, a, b, c) in {2: (-2, 6, 20, 12), 3: (0, 10, 24, 14), 4: (2, 14, 26, 15), 5: (5, 18, 28, 16)}.items():
        turn[f'finger{n}-1.L'] = (-a, 0, sp); turn[f'finger{n}-2.L'] = (-b, 0, 0); turn[f'finger{n}-3.L'] = (-c, 0, 0)
    G = {}
    def glob(b):
        if b is None: return Matrix.Identity(4)
        if b not in G:
            h = loc(J(b, 'head')); e = Euler([math.radians(v) for v in turn.get(b, (0, 0, 0))]).to_matrix().to_4x4()
            G[b] = glob(sk['bones'][b]['parent'] if b != 'wrist.L' else None) @ Matrix.Translation(h) @ e @ Matrix.Translation(-h)
        return G[b]
    use = [b for b in W_ if b.endswith('.L') and re.match('finger|metacarpal|wrist|lowerarm', b)]; acc = {}
    for b in use:
        m = Matrix.Identity(4) if b.startswith('lowerarm') else glob(b)
        for i, w in W_[b]: acc.setdefault(i, []).append((w, m))
    keep = {i: k for k, i in enumerate(i for i in acc if loc(P[i]).y > -1.25)}; V = []
    for i in keep: w = sum(a for a, _ in acc[i]); v = loc(P[i]); V.append(sum(((m @ v)*a for a, m in acc[i]), Vector())/w)
    h = new_obj('hand', V, [[keep[i] for i in f] for f in F if all(i in keep for i in f)], mat=mat_noise((.50, .285, .19), (.60, .365, .255), 5)); h.data.materials[0]['rough'] = .5
    m = h.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = 2; apply(h); h.data.polygons.foreach_set('use_smooth', [True]*len(h.data.polygons)); return h

def bits():
    sc = bpy.context.scene; sc.render.film_transparent = True; mats = leaf_mats()
    def shot(name, objs, eye, at, size, lens=50):
        for o in bpy.data.objects:
            if o.type == 'MESH': o.hide_render = o not in objs
        aim(c, eye, at); c.data.lens = lens; sc.render.resolution_x, sc.render.resolution_y = size; sc.render.filepath = os.path.join(OUTDIR, f'hush_{name}.webp'); bpy.ops.render.render(write_still=True); print('BIT', name)
    random.seed(4); cr = cricket(); cr.data.transform(Matrix.Rotation(math.radians(206), 4, 'Z'))
    random.seed(9); lf = dead_leaf(.058, .0125, mats[3], .5, .3); put(lf, -.0085, .0105, -.0035, rot=(-34, 16, 62)); l2 = dead_leaf(.05, .015, mats[0], .6, -.4); put(l2, .012, -.014, -.004, rot=(18, -10, 20)); l3 = dead_leaf(.055, .018, mats[2], .4, .2); put(l3, .014, .012, .004, rot=(50, 8, 100))
    hd = hand(); kit.ground_z = lambda x, y: 0
    random.seed(1); wax = honeycomb_(); herbs = scenes.herb_bunch(0, 0, 60)
    plant = finish('bits', None, {'Item': [put(lump((.001,)*3, .1, 1, mat_noise((0, 0, 0), (0, 0, 0))), 0, 0, -1)]}, {'Herbs': herbs})['Herbs']
    lit(); dusk(1.15); c = camera(50); sc.cycles.samples = 120; sc.render.image_settings.color_mode = 'RGBA'; sc.render.image_settings.quality = 84; sc.cycles.film_exposure = 1
    if 'handonly' in sys.argv: shot('hand', [hd], (.0, -.75, 2.35), (.03, .2, .0), (520, 640), 60); return
    # cricket bits share one camera: 600 px = .117 m, the cricket's middle is the middle
    E, A = (-.19, 0, .062), (0, 0, .004); L = 36*(Vector(E)-Vector(A)).length/.1167
    cr.data.transform(Matrix.Scale(1.75, 4))
    for name, objs in (('cricket', [cr]), ('front', [lf]), ('back', [l2, l3])): shot(name, objs, E, A, (600, 600), L)
    if 'cricketonly' in sys.argv: return
    shot('hand', [hd], (.0, -.75, 2.35), (.03, .2, .0), (520, 640), 60)
    shot('wax', wax, (-.3, 0, .2), (0, 0, .006), (360, 260), 80); shot('herbs', [plant], (-.45, 0, .32), (0, 0, .02), (420, 300), 62)

# After filming, hush_wax and hush_herbs are cropped to what shows.
def honeycomb_():
    h = scenes.honeycomb(0, 0, rot=(0, 0, 70)); return h if isinstance(h, list) else [h]

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; os.makedirs(OUTDIR, exist_ok=True); tmpd = tempfile.mkdtemp(); start(a[0], tmpd, 7)
    bits() if a[1] == 'bits' else take(int(a[2]), int(a[3]) if len(a) > 3 else 1)
