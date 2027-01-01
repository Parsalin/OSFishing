"""The bread game's pictures ("Just Right"): looking straight down on a floured board, and the dough in every state.
Nothing here goes in-world.

    blender -b -P dough_film.py -- <_assets> board|dough0..dough4|ball   -> web/public/img/gather/dough_<name>.webp

dough0 (dry) to dough4 (wet): five pictures each, shaggy to worked too long, that `python dough_film.py sheet` joins
into dough_d.webp (5 across: smoothness, 5 down: wetness). `start` (in dough2) is the heap before the first fold.
"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.environ.get('HUSH_OUT') or os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather')); W, H = 360, 320

def sheet():
    from PIL import Image
    im = [[Image.open(f'{OUT}/dough_w{w}s{s}.webp').convert('RGBA') for s in range(5)] for w in range(5)]; a, b = im[0][0].size; o = Image.new('RGBA', (a*5, b*5))
    for w in range(5):
        for s in range(5): o.paste(im[w][s], (a*s, b*w))
    o.save(f'{OUT}/dough_d.webp', quality=82, method=6); [os.remove(f'{OUT}/dough_w{w}s{s}.webp') for w in range(5) for s in range(5)]; print(o.size, os.path.getsize(f'{OUT}/dough_d.webp'))

if 'bpy' not in sys.modules and len(sys.argv) > 1 and sys.argv[1] == 'sheet': sheet(); sys.exit()

import math, random, tempfile
sys.path.insert(0, HERE)
import bpy, bmesh, kit
from kit import *
import scenes, hush_film as hf, meadow_film as mf, corn_film as cf
from scenes import R
mf.PPM = 700/.42

def shot(name, *a, **k): mf.DOWN = 90; mf.shot('x_'+name, *a, **k); os.replace(os.path.join(mf.OUTDIR, f'hat_x_{name}.webp'), os.path.join(mf.OUTDIR, f'dough_{name}.webp'))

def crack(p, w):
    """1 in the middle of a crack between two cells, 0 away from it."""
    d = noise.voronoi(p)[0]; return math.exp(-((d[1]-d[0])/w)**2)

def dough(wet, smooth, sd=3, size=1.0):
    """wet -2 (dry, cracking) to 2 (slack, shining); smooth 0 (shaggy), 3 (right), 4 (worked too long)."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1); q = Vector((sd*7.1, sd*3.3, wet*2.7)); rough = [.34, .22, .11, .035, .05][smooth]; dry, wt = max(0, -wet), max(0, wet); rough *= 1-.24*wt
    rx = .070*(1+.025*wt)*(1+.03*dry); h = [.042, .043, .045, .048, .054][smooth]*(1-.14*wt)*size
    for v in bm.verts:
        c = v.co.copy(); big = noise.fractal(c*1.1+q, 1, 2, 3); mid = noise.fractal(c*3.1+q, 1, 2, 4); tear = abs(noise.fractal(c*4.3-q, .8, 2, 4))
        r = 1+rough*(.55*big+.50*mid)-rough*.9*max(0, .22-tear)/.22*.45
        up = max(0, c.z)
        if dry: r -= (.055+.045*dry)*crack(c*(1.7+.5*dry)+q, .07+.03*dry)*(.35+.65*(1-up*.5)); r += .012*dry*noise.fractal(c*16+q, 1, 2, 3)
        if wt: r += .05*wt*noise.noise(c*1.9+q)*(1-up); r -= .02*wt*max(0, noise.noise(c*7+q)-.25)*up*2
        if smooth == 4: r += .020*math.sin(c.x*13+3*noise.noise(c*2+q))*(.3+up)-.035*crack(c*1.3-q, .05)          # tight skin, puckered
        if smooth == 3: r -= .018*math.exp(-((c.x*.9+c.y*.35+.10*noise.noise(c*2+q))/.05)**2)*up                     # one soft seam
        z = c.z; p = c*r; flat = abs(z)**.75*(1 if z >= 0 else -.55)
        v.co = Vector((p.x*rx*size*(1+.05*wt*(1-abs(z))), p.y*rx*.92*size*(1+.06*wt*(1-abs(z))), max(0, h*(.42+flat*.62*(r if z > 0 else 1)))))
    me = bpy.data.meshes.new('dough'); bm.to_mesh(me); bm.free(); me.uv_layers.new(name='UVMap'); me.polygons.foreach_set('use_smooth', [True]*len(me.polygons)); o = bpy.data.objects.new('dough', me); bpy.context.scene.collection.objects.link(o)
    lo, hi = [((.74, .58, .36), (.86, .73, .51)), ((.76, .57, .33), (.86, .69, .45)), ((.77, .56, .30), (.85, .66, .39)), ((.72, .50, .25), (.80, .59, .32)), ((.63, .42, .19), (.73, .51, .25))][wet+2]
    m = mat_noise(lo, hi, 34); m['rough'] = [.95, .85, .62, .34, .17][wet+2]; o.data.materials.append(m); return o, m

def finish_(m, wet, smooth):
    """After hf.lit(): a fine grain in the surface, some light through it, a shine when wet."""
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 190; n.inputs['Detail'].default_value = 5; c = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(c.outputs['Object'], n.inputs[0])
    k = nt.nodes.new('ShaderNodeBump'); k.inputs['Strength'].default_value = [.55, .42, .28, .14, .16][smooth]*(1.25 if wet < 0 else .55 if wet > 0 else 1); k.inputs['Distance'].default_value = .0022; nt.links.new(n.outputs[0], k.inputs['Height']); nt.links.new(k.outputs[0], b.inputs['Normal'])
    b.inputs['Subsurface Weight'].default_value = .22; b.inputs['Subsurface Radius'].default_value = (.010, .006, .003); b.inputs['Specular IOR Level'].default_value = [.15, .2, .3, .5, .65][wet+2]

def states(w):
    wet = w-2; cf.light(.55, 3.3)
    for s in range(5):
        o, m = dough(wet, s); hf.lit(); finish_(m, wet, s); shot(f'w{w}s{s}', W, H, (0, 0, 0), samples=60, zoom=1.15, quality=92); bpy.data.objects.remove(o)
    if w == 2:                                                                                   # before the first fold: a heap of wet flour
        random.seed(4); o = []
        for _ in range(46): a, d = R(0, 6.3), R(0, 1)**.7*.062; s = R(.010, .021); o.append(put(lump((s, s*R(.7, 1), s*R(.6, .9)), .5, 3, mat_noise(*random.choice([((.84, .76, .60), (.93, .87, .74)), ((.68, .53, .32), (.82, .68, .46))]), 60)), d*math.cos(a), d*.9*math.sin(a), .010+.022*(1-d/.065)*R(.4, 1.3)))
        hf.lit(); shot('start', W, H, samples=60, zoom=1.15, quality=82)

def ball():
    cf.light(.55, 3.3); o, m = dough(0, 3, 5, .36); hf.lit(); finish_(m, 0, 3); shot('ball', 130, 120, samples=80, zoom=1.5)

def board():
    random.seed(8); bpy.ops.mesh.primitive_plane_add(size=1.2); c = bpy.context.object
    for l in c.data.uv_layers.active.data: l.uv = (l.uv[0]*2.3+.13, l.uv[1]*2.3+.05)
    c.data.uv_layers.active.name = 'UVMap'; c.rotation_euler.z = .10; c.data.materials.append(mat_uv(f'{kit.ASSETS}/gingham_check/diff.jpg', (1, 1, 1), 1, .92))
    b = asset('wooden_cutting_board', gain=1.15); bpy.context.view_layer.update(); P = [v.co for v in b.data.vertices]; sx, sy = (max(p[i] for p in P)-min(p[i] for p in P) for i in (0, 1)); print('BIT board', sx, sy)
    if sy > sx: b.rotation_euler.z = math.pi/2; sx, sy = sy, sx
    b.scale = (.352/sx, .245/sy, .8) if b.rotation_euler.z == 0 else (.245/sy, .352/sx, .8); b.location = (0, -.022, -.004)
    top = .8*max(p.z for p in P)-.004; bw = put(asset('wooden_bowl_01', gain=1.1), 0, 0, 0); bpy.context.view_layer.update(); Q = [v.co for v in bw.data.vertices]; w = max(p.x for p in Q)-min(p.x for p in Q); hb = max(p.z for p in Q); k = .112/w; bw.scale = (k,)*3; bw.location = (-.152, .088, top*.4)
    white = mat_noise((.86, .82, .74), (.95, .92, .86), 40); f = put(lump((.046, .046, .020), .22, 5, white, 3), -.152, .088, top*.4+hb*k*.66)
    clay = mat_noise((.50, .25, .14), (.64, .35, .21), 26); cup = put(lathe([(.001, 0), (.030, .002), (.040, .02), (.044, .055), (.046, .060), (.043, .061), (.040, .055), (.036, .02), (.001, .012)], 48, clay), .155, .090, top*.3)
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=.0405, fill_type='NGON', location=(.155, .090, top*.3+.046)); wa = bpy.context.object; wm = mat_noise((.16, .26, .28), (.20, .31, .33), 5); wm['rough'] = .03; wa.data.materials.append(wm)
    V, F = [], []                                                                                              # flour over the middle of the board: a veil and fine specks
    for i in range(5200):
        a, d = R(0, 6.3), abs(random.gauss(0, .060)); s = R(.00022, .00075)*(1.25 if R(0, 1) < .05 else .8); x, y = d*1.2*math.cos(a), -.02+d*.85*math.sin(a)
        if abs(x) < .165 and abs(y+.022) < .112: k = len(V); q = R(0, 6.3); V += [(x+s*math.cos(q+u), y+s*R(.7, 1)*math.sin(q+u), top+.0004) for u in (0, 1.26, 2.51, 3.77, 5.03)]; F.append(tuple(range(k, k+5)))
    new_obj('specks', V, F, None, white, solid=False)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=2, y_subdivisions=2, size=.34, location=(0, -.02, top+.0006)); veil = bpy.context.object; vm = bpy.data.materials.new('veil'); vm.use_nodes = True; nt = vm.node_tree; N = nt.nodes; L = nt.links; b_ = next(n for n in N if n.type == 'BSDF_PRINCIPLED'); b_.inputs['Base Color'].default_value = (.93, .90, .84, 1); b_.inputs['Roughness'].default_value = 1
    tc = N.new('ShaderNodeTexCoord'); g = N.new('ShaderNodeTexGradient'); g.gradient_type = 'SPHERICAL'; mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (8.5, 11.5, 8.5); L.new(tc.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], g.inputs[0])
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 42; nz.inputs['Detail'].default_value = 9; nz.inputs['Roughness'].default_value = .75; L.new(tc.outputs['Object'], nz.inputs[0]); rp = N.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].position = .40; rp.color_ramp.elements[1].position = .72; L.new(nz.outputs[0], rp.inputs[0])
    mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; L.new(g.outputs[1], mu.inputs[0]); L.new(rp.outputs[0], mu.inputs[1]); L.new(mu.outputs[0], b_.inputs['Alpha']); veil.data.materials.append(vm)
    cf.light(.85, 3.5); hf.lit(); shot('board', 700, 500, (0, 0, 0), samples=100, zoom=1.5, alpha=False, quality=78)

if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--')+1:]; start(a[0], tempfile.mkdtemp(), 7)
    states(int(a[1][5:])) if a[1].startswith('dough') else {'ball': ball, 'board': board}[a[1]]()
