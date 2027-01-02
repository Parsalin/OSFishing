"""Shared tools for the gathering-spot scenes (run inside Blender 4.0, headless).

A scene is a few objects: Base (ground + props), Plants, Item (what is gathered) and
Find_*. Solid pieces get one baked texture each (photo colour x soft shadow);
plants keep their own cut-out texture. Metres; 0,0 is the middle, where the
item is; the player is expected on the -X side, facing +X.
"""
import bpy, bmesh, math, os, random, re
import numpy as np
from mathutils import Vector, Matrix, noise, Euler

ASSETS = OUT = None

def start(assets, out, seed):
    global ASSETS, OUT, _imgs, _gltf
    ASSETS, OUT, _imgs, _gltf = assets, out, {}, {}
    random.seed(seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'HIP'; p.get_devices()
    for d in p.devices: d.use = (d.type == 'HIP')
    sc.cycles.device = 'GPU'
    sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
    sc.world.light_settings.distance = 0.3

# ---------------------------------------------------------------- images
def img(path):
    if path not in _imgs: _imgs[path] = bpy.data.images.load(path)
    return _imgs[path]

def pixels(im):
    a = np.empty(im.size[0]*im.size[1]*4, np.float32); im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)

def save(name, arr):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    im.filepath_raw = os.path.join(OUT, name + '.png'); im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)
    return bpy.data.images.load(os.path.join(OUT, name + '.png'))

# ---------------------------------------------------------------- materials (emission = plain colour, for baking)
def _mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(e.outputs[0], o.inputs[0])
    return m, nt, e

def _grade(nt, sock, tint, sat, gain):
    h = nt.nodes.new('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value = sat; h.inputs['Value'].default_value = gain
    nt.links.new(sock, h.inputs['Color'])
    x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1
    nt.links.new(h.outputs[0], x.inputs[6]); x.inputs[7].default_value = (*tint, 1)
    return x.outputs[2]

def mat_uv(path, tint=(1,1,1), sat=1, gain=1):
    m, nt, e = _mat('uv'); t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(path)
    u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = 'UVMap'; nt.links.new(u.outputs[0], t.inputs[0])
    nt.links.new(_grade(nt, t.outputs[0], tint, sat, gain), e.inputs[0]); return m

def mat_box(tex, size=1.0, tint=(1,1,1), sat=1, gain=1):
    """A ground/wood/cloth photo wrapped round anything; size = metres per repeat."""
    m, nt, e = _mat('box'); t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(f'{ASSETS}/{tex}/diff.jpg')
    t.projection = 'BOX'; t.projection_blend = .3
    c = nt.nodes.new('ShaderNodeTexCoord'); k = nt.nodes.new('ShaderNodeMapping'); k.inputs['Scale'].default_value = (1/size,)*3
    nt.links.new(c.outputs['Object'], k.inputs[0]); nt.links.new(k.outputs[0], t.inputs[0])
    nt.links.new(_grade(nt, t.outputs[0], tint, sat, gain), e.inputs[0]); return m

def mat_noise(c1, c2, scale=30, bands=0, c3=None, glow=1, grain=None):
    """Mottled colour; bands > 0 also adds rings along a tube."""
    m, nt, e = _mat('noise'); e.inputs[1].default_value = glow
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 6
    c = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(c.outputs['Object'], n.inputs[0])
    if grain:                                     # streaks: (round, up) scale on the piece's own surface
        u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = 'UVMap'; q = nt.nodes.new('ShaderNodeMapping'); q.inputs['Scale'].default_value = (*grain, 1)
        nt.links.new(u.outputs[0], q.inputs[0]); nt.links.new(q.outputs[0], n.inputs[0]); n.inputs['Scale'].default_value = 1
    r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .35; r.color_ramp.elements[1].position = .65
    r.color_ramp.elements[0].color = (*c1, 1); r.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(n.outputs[0], r.inputs[0]); out = r.outputs[0]
    if bands:
        u = nt.nodes.new('ShaderNodeUVMap'); u.uv_map = 'UVMap'
        w = nt.nodes.new('ShaderNodeTexWave'); w.bands_direction = 'Y'; w.inputs['Scale'].default_value = bands; w.inputs['Distortion'].default_value = .4
        nt.links.new(u.outputs[0], w.inputs[0])
        x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'
        q = nt.nodes.new('ShaderNodeMath'); q.operation = 'MULTIPLY'; q.inputs[1].default_value = .5
        nt.links.new(w.outputs[1], q.inputs[0]); nt.links.new(q.outputs[0], x.inputs[0])
        nt.links.new(out, x.inputs[6]); x.inputs[7].default_value = (*(c3 or c1), 1); out = x.outputs[2]
    nt.links.new(out, e.inputs[0]); return m

# ---------------------------------------------------------------- meshes
def new_obj(name, verts, faces, uvs=None, mat=None, smooth=True, solid=True):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if solid:
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    l = me.uv_layers.new(name='UVMap')
    if uvs:
        for lp in me.loops: l.data[lp.index].uv = uvs[lp.vertex_index]
    if smooth: me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o

def tube(pts, radii, sides=7, mat=None, cap=True, squash=1):
    """A round strip along points: worms, stems, rope, wire."""
    pts = [Vector(p) for p in pts]; n = len(pts)
    if not hasattr(radii, '__len__'): radii = [radii]*n
    V, F, U = [], [], []; up = Vector((0, 0, 1)); d = 0
    for i, p in enumerate(pts):
        t = (pts[min(i+1, n-1)] - pts[max(i-1, 0)]).normalized()
        a = t.cross(up); a = a.normalized() if a.length > .05 else Vector((1, 0, 0)); b = a.cross(t).normalized()
        if i: d += (p - pts[i-1]).length
        for s in range(sides+1):
            q = 2*math.pi*s/sides
            V.append(p + (a*math.cos(q) + b*math.sin(q)*squash)*radii[i]); U.append((s/sides, d))
    w = sides+1
    for i in range(n-1):
        for s in range(sides): F.append((i*w+s, i*w+s+1, (i+1)*w+s+1, (i+1)*w+s))
    if cap: F += [tuple(reversed(range(sides))), tuple((n-1)*w+s for s in range(sides))]
    return new_obj('tube', V, F, U, mat)

def spline(ctrl, n=24):
    """Smooth path through a few points."""
    c = [Vector(p) for p in ctrl]; c = [c[0]*2-c[1]] + c + [c[-1]*2-c[-2]]; out = []; seg = len(c)-3
    for k in range(n):
        u = k/(n-1)*seg; i = min(int(u), seg-1); t = u-i; p0, p1, p2, p3 = c[i:i+4]
        out.append(.5*((2*p1) + (p2-p0)*t + (2*p0-5*p1+4*p2-p3)*t*t + (3*p1-p0-3*p2+p3)*t**3))
    return out

def lathe(profile, sides=24, mat=None):
    V, F, U = [], [], []; w = sides+1
    for i, (r, z) in enumerate(profile):
        for s in range(w):
            a = 2*math.pi*s/sides; V.append((r*math.cos(a), r*math.sin(a), z)); U.append((s/sides, i/(len(profile)-1)))
    for i in range(len(profile)-1):
        for s in range(sides): F.append((i*w+s, i*w+s+1, (i+1)*w+s+1, (i+1)*w+s))
    return new_obj('lathe', V, F, U, mat)

def leaf(pts, widths, mat=None, fold=.25, side=None):
    """A flat strip along points, two-sided: blades, husks, seaweed, ribbons."""
    pts = [Vector(p) for p in pts]; n = len(pts); V, F, U = [], [], []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, n-1)]-pts[max(i-1, 0)]).normalized(); a = side or t.cross(Vector((0, 0, 1)))
        a = a.normalized() if a.length > .05 else Vector((1, 0, 0)); up = a.cross(t); w = widths[i] if hasattr(widths, '__len__') else widths
        for s, u in ((-1, 0), (0, .5), (1, 1)): V.append(p+a*w*s+up*w*fold*abs(s)); U.append((u, i/(n-1)))
    for i in range(n-1):
        for s in (0, 1): F.append((i*3+s, i*3+s+1, i*3+s+4, i*3+s+3))
    o = new_obj('leaf', V, F, U, mat, solid=False); double(o); return o

def double(o, gap=.0004):
    """Viewers draw one side of a face only, so thin things need a back."""
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); bm.normal_update()
    g = bmesh.ops.duplicate(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:])['geom']
    fs = [f for f in g if isinstance(f, bmesh.types.BMFace)]; vs = [v for v in g if isinstance(v, bmesh.types.BMVert)]
    for v in vs: v.co -= v.normal*gap
    bmesh.ops.reverse_faces(bm, faces=fs); bm.to_mesh(me); bm.free(); return o

_cut = {}
def cut(name, arr):
    """Register a drawn cut-out texture (net, mesh) for use like a plant."""
    _cut[name] = arr

def net_tex(name, n=16, wire=.1, col=(.3, .3, .27), diamond=False, res=512):
    g = (np.arange(res)+.5)/res*n; X, Y = np.meshgrid(g, g)
    if diamond: X, Y = (X+Y), (X-Y)
    d = np.minimum(np.abs((X+.5) % 1-.5), np.abs((Y+.5) % 1-.5)); a = np.clip((wire/2-d)/(.02*n/16)+.5, 0, 1)
    c = np.array(col)*(1.25-.9*np.clip(d/(wire/2), 0, 1))[..., None]; cut(name, np.dstack([np.clip(c, 0, 1), a]))

def draw(name, arr):
    """A drawn texture for solid things (kernels, water)."""
    return save('_'+name, arr)

def lump(size, rough=.3, detail=3, mat=None, freq=2.2):
    """An uneven ball: clods, clay, stones, dough."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    off = Vector([random.uniform(-50, 50) for _ in range(3)])
    for v in bm.verts:
        v.co *= 1 + rough*noise.fractal(v.co*freq*.5 + off, 1, 2, 4)
        v.co = Vector(a*b for a, b in zip(v.co, size))
    me = bpy.data.meshes.new('lump'); bm.to_mesh(me); bm.free(); me.uv_layers.new(name='UVMap')
    me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new('lump', me); bpy.context.scene.collection.objects.link(o); return o

def asset(aid, obj=None, tris=None, tint=(1,1,1), sat=1, gain=1):
    """A fresh copy of a scanned model (or one object of a set), centred on its foot."""
    if aid not in _gltf:
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{ASSETS}/{aid}/{aid}.gltf')
        bpy.context.view_layer.update(); _gltf[aid] = {}
        for o in [o for o in bpy.data.objects if o not in before]:
            if o.type == 'MESH':
                me = o.data.copy(); me.transform(o.matrix_world); _gltf[aid][o.name.split('.')[0]] = me
        for o in [o for o in bpy.data.objects if o not in before]: bpy.data.objects.remove(o)
    names = [obj] if obj else list(_gltf[aid])
    out = []
    for n in names:
        o = bpy.data.objects.new(n, _gltf[aid][n].copy()); bpy.context.scene.collection.objects.link(o); out.append(o)
    o = join(out); me = o.data
    for l in me.uv_layers: l.name = 'UVMap'; break
    while len(me.uv_layers) > 1: me.uv_layers.remove(me.uv_layers[1])
    while me.color_attributes: me.color_attributes.remove(me.color_attributes[0])
    co = np.array([v.co for v in me.vertices]); lo, hi = co.min(0), co.max(0)
    me.transform(Matrix.Translation((-(lo[0]+hi[0])/2, -(lo[1]+hi[1])/2, -lo[2])))
    diff = [f for f in sorted(os.listdir(f'{ASSETS}/{aid}/textures')) if '_diff' in f][0]
    me.materials.clear(); me.materials.append(mat_uv(f'{ASSETS}/{aid}/textures/{diff}', tint, sat, gain))
    for p in me.polygons: p.material_index = 0
    if tris: decimate(o, tris)
    return o

def decimate(o, tris):
    n = sum(len(p.vertices)-2 for p in o.data.polygons)
    if n <= tris: return o
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = tris/n; apply(o); return o

def apply(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me

def join(objs):
    if len(objs) == 1: return objs[0]
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); return objs[0]

def put(o, x=0, y=0, z=None, rot=(0, 0, 0), scale=1, sink=0.0, on=None):
    """Turn, size and stand an object on the ground (or at height z); degrees."""
    s = scale if hasattr(scale, '__len__') else (scale,)*3
    o.data.transform(Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1)))
    if z is None:
        low = min(v.co.z for v in o.data.vertices); z = (on or ground_z)(x, y) - low - sink
    o.data.transform(Matrix.Translation((x, y, z))); return o

# ---------------------------------------------------------------- the ground
ground_z = lambda x, y: 0.0
def fbm(x, y, f, seed=0, o=4): return noise.fractal(Vector((x*f+seed, y*f-seed, seed*.37)), 1, 2, o)
def bump(x, y, cx, cy, r, h, flat=0):
    d = math.hypot(x-cx, y-cy)/r
    return h*math.exp(-d*d*2.2) if not flat else h*(1-min(1, max(0, (d-flat)/(1-flat)))**2*(3-2*min(1, max(0, (d-flat)/(1-flat)))))

def ground(tex, height, radius=.95, size=1.1, tex2=None, mask=None, relief=.02, gain=1, tint=(1,1,1), sat=1, res=1024, cells=64, ragged=.22, centre=(0, 0), squash=.85, seed=None, tint2=(1,1,1), gain2=1, size2=None):
    """A patch that fades out at a ragged edge, so it sits on any land.
    height(x, y) in metres; tex2 shows where mask(x, y) is 1."""
    global ground_z
    seed = sum(map(ord, os.path.basename(OUT))) % 97 if seed is None else seed
    cx, cy = centre; R = radius*1.42
    edge = lambda x, y: math.hypot(x-cx, (y-cy)/squash)/radius + ragged*fbm(x, y, 2.6, seed) + max(0, max(abs(x-cx), abs(y-cy))/R-.86)*3
    fade = lambda x, y: min(1, max(0, (1-edge(x, y))/.12))
    def hz(x, y):
        k = min(1, max(0, (1.02-edge(x, y))/.45)); k = k*k*(3-2*k)
        return max(.01, .01 + k*height(x, y))
    ground_z = hz
    def tile(name, s, gn, tn, rotk):
        a = pixels(img(f'{ASSETS}/{name}/diff.jpg'))[:, :, :3]; d = pixels(img(f'{ASSETS}/{name}/disp.png'))[:, :, 0]
        d = (d-d.min())/(d.max()-d.min()+1e-6); h, w = d.shape
        g = (np.arange(res)+.5)/res*2*R-R; X, Y = np.meshgrid(g+cx, g+cy)
        ca, sa = math.cos(rotk), math.sin(rotk); u = ((X*ca-Y*sa)/s % 1*w).astype(int) % w; v = ((X*sa+Y*ca)/s % 1*h).astype(int) % h
        c = a[v, u]; l = c.mean(2, keepdims=True); c = (l+(c-l)*sat)*gn*np.array(tn)
        return c*(.72+.5*d[v, u][..., None]), d[v, u]
    col, disp = tile(tex, size, gain, tint, .5)
    low = 128; g = (np.arange(low)+.5)/low*2*R-R
    def field(f):
        a = np.array([[f(x+cx, y+cy) for x in g] for y in g], np.float32)
        i = np.clip((np.arange(res)+.5)/res*low-.5, 0, low-1.001); k = i.astype(int); t = (i-k)[:, None]; a = a[k]*(1-t)+a[k+1]*t; t = t.T
        return a[:, k]*(1-t)+a[:, k+1]*t
    if tex2:
        c2, d2 = tile(tex2, size2 or size, gain2, tint2, 1.1); m = np.clip(field(mask)+(disp-.5)*.8*(1-abs(2*field(mask)-1)), 0, 1)
        col = col*(1-m[..., None])+c2*m[..., None]; disp = disp*(1-m)+d2*m
    a = field(fade); alpha = np.clip(a*1.6-.6*(1-disp)*(a < .98), 0, 1); alpha[:3] = alpha[-3:] = 0; alpha[:, :3] = alpha[:, -3:] = 0
    V, F, U = [], [], []; n = cells
    for j in range(n+1):
        for i in range(n+1):
            x, y = cx+R*(2*i/n-1), cy+R*(2*j/n-1); px, py = min(res-1, i*res//n), min(res-1, j*res//n)
            V.append((x, y, max(.006, hz(x, y)+relief*(disp[py, px]-.5)*fade(x, y)))); U.append((i/n, j/n))
    for j in range(n):
        for i in range(n):
            if alpha[j*res//n:(j+1)*res//n+1, i*res//n:(i+1)*res//n+1].max() > .02:
                q = j*(n+1)+i; F.append((q, q+1, q+n+2, q+n+1))
    o = new_obj('Ground', V, F, U, solid=False); bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); bm.to_mesh(o.data); bm.free()
    o['col'] = 1; o.data.uv_layers[0].name = 'UVMap'; o['_'] = 0
    return o, np.dstack([col, alpha]), res

# ---------------------------------------------------------------- baking and finishing
def _bake(o, kind, size, samples, margin=6):
    sc = bpy.context.scene; im = bpy.data.images.new('b', size, size, float_buffer=True); im.colorspace_settings.name = 'sRGB' if kind == 'EMIT' else 'Non-Color'
    for m in o.data.materials:
        nt = m.node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; t.name = 'T'; nt.nodes.active = t
        for n in nt.nodes: n.select = (n == t)
    bpy.ops.object.select_all(action='DESELECT'); o.hide_render = False; o.select_set(True); bpy.context.view_layer.objects.active = o
    sc.cycles.samples = samples; bpy.ops.object.bake(type=kind, margin=margin, use_clear=True)
    a = pixels(im).copy()
    for m in o.data.materials: m.node_tree.nodes.remove(m.node_tree.nodes['T'])
    bpy.data.images.remove(im); return a

def to_srgb(a): return np.where(a <= .0031308, a*12.92, 1.055*np.clip(a, 1e-6, None)**(1/2.4)-.055)
def smooth(a):
    return (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1))/5

def final_mat(name, image, alpha=None, glow=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = .85; b.inputs['Specular IOR Level'].default_value = .2
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = image; nt.links.new(t.outputs[0], b.inputs['Base Color'])
    if glow: nt.links.new(t.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = glow
    if alpha == 'mask':
        q = nt.nodes.new('ShaderNodeMath'); q.operation = 'GREATER_THAN'; q.inputs[1].default_value = .4
        nt.links.new(t.outputs[1], q.inputs[0]); nt.links.new(q.outputs[0], b.inputs['Alpha']); m.blend_method = 'CLIP'
    elif alpha: nt.links.new(t.outputs[1], b.inputs['Alpha']); m.blend_method = 'BLEND'
    return m

TINT = {'grass_medium_02': (.72, .86, .46), 'shrub_03': (.66, .86, .62)}
def finish(scene, gr, solids, greens={}, sizes={}, glow={}, ao=.85, soft={}):
    """solids: {'Base': [...], 'Item': [...], 'Find_Clay': [...]}: baked pieces.
    greens: {'Plants': [(asset id, [objects])], ...}: cut-outs; may share a name with a solid."""
    sc = bpy.context.scene; objs = {}; gmat = {}; green = {}
    for part, sets in greens.items():
        for aid, os_ in sets:
            if not os_: continue
            o = join(os_); double(o); o.data.materials.clear()
            for p in o.data.polygons: p.material_index = 0
            if aid not in gmat:
                if aid in _cut: d = _cut[aid]
                else:
                    f = [f for f in sorted(os.listdir(f'{ASSETS}/{aid}/textures')) if '_diff' in f][0]; d = pixels(img(f'{ASSETS}/{aid}/textures/{f}')).copy()
                    m = f'{ASSETS}/{aid}/alpha.png'
                    if os.path.exists(m): d[:, :, 3] = pixels(img(m))[:, :, 0]
                    d[:, :, :3] = np.clip(d[:, :, :3]*np.array(TINT.get(aid, (1, 1, 1))), 0, 1)
                gmat[aid] = final_mat(f'{scene}_{aid}', save(f'{scene}_{aid}', d), 'blend' if aid == 'glass' else 'mask')
            o.data.materials.append(gmat[aid]); green.setdefault(part, []).append(o)
    green = {p: join(v) for p, v in green.items()}
    for p, o in green.items(): o.hide_render = (p != 'Plants')
    for k, v in solids.items(): o = join(v); o.name = k; objs[k] = o
    extras = [o for k, o in objs.items() if k != 'Base']
    for e in extras: e.hide_render = True
    if gr:                                                                   # a lone tool has no ground
        gobj, gcol, gres = gr; tmp, nt, e = _mat('g'); gobj.data.materials.append(tmp)
        a = smooth(smooth(_bake(gobj, 'AO', 512, 96)[:, :, 0])).repeat(gres//512, 0).repeat(gres//512, 1)
        gcol = gcol.copy(); gcol[:, :, :3] *= (1-ao+ao*np.clip(a*1.08, 0, 1))[..., None]
        gobj.data.materials.clear(); gobj.data.materials.append(final_mat(f'{scene}_ground', save(f'{scene}_ground', gcol), 'blend'))
    for k, o in objs.items():
        me = o.data; bl = me.uv_layers.new(name='bake'); me.uv_layers.active = bl; bl.active_render = True
        bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o; o.hide_render = False
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.004); bpy.ops.object.mode_set(mode='OBJECT')
        for x in extras: x.hide_render = (x is not o)
        ao_ = soft.get(k, ao if k == 'Base' else .5)
        s = sizes.get(k, 1024 if k == 'Base' else 512)
        c = _bake(o, 'EMIT', s, 4); a = smooth(smooth(_bake(o, 'AO', s, 96)[:, :, 0]))
        c[:, :, :3] = to_srgb(np.clip(c[:, :, :3], 0, 1))*(np.ones_like(a) if k in glow else 1-ao_+ao_*np.clip(a*1.08, 0, 1))[..., None]
        c[:, :, 3] = 1
        me.uv_layers.remove(me.uv_layers['UVMap']); me.uv_layers[0].name = 'UVMap'
        me.materials.clear(); me.materials.append(final_mat(f'{scene}_{k.lower()}', save(f'{scene}_{k.lower()}', c), None, glow.get(k, 0)))
        for p in me.polygons: p.material_index = 0
    for x in extras: x.hide_render = False
    if gr:
        b = join([gobj, objs['Base']]) if 'Base' in objs else gobj
        b.name = 'Base'; objs['Base'] = b
    for p, o in green.items(): o.hide_render = False; o.data.uv_layers[0].name = 'UVMap'; o = join([objs[p], o]) if p in objs else o; o.name = p; objs[p] = o
    for n, o in objs.items(): o.data.name = n
    order = ['Base', 'Plants', 'Item', 'Tool', 'Trowel', 'Trap', 'Line', 'Jar', 'Fish', 'Candle'] + [k for k in objs if k.startswith('Find')]
    print('SCENE', scene, {k: sum(len(p.vertices)-2 for p in objs[k].data.polygons) for k in order if k in objs},
          'size', [round(v, 3) for v in objs[[k for k in order if k in objs][0]].dimensions])
    export(scene, [objs[k] for k in order if k in objs]); return objs

def in_order(t, names):
    """Blender writes the pieces in an order of its own; the first one becomes the root, so Base must lead."""
    for tag in ('geometry', 'node'):
        found = list(re.finditer(rf'[ \t]*<{tag} id="[^"]*" name="([^"]*)".*?</{tag}>\n', t, re.S))
        assert sorted(m.group(1) for m in found) == sorted(names), (tag, names)
        block = ''.join(next(m.group(0) for m in found if m.group(1) == n) for n in names)
        t = t[:found[0].start()] + block + t[found[-1].end():]
    return t

def export(scene, objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.wm.collada_export(filepath=os.path.join(OUT, scene + '.dae'), selected=True, apply_modifiers=True, triangulate=True, use_texture_copies=False, sort_by_name=False)
    p = os.path.join(OUT, scene + '.dae'); t = open(p, encoding='utf-8').read()          # textures by name only, so the folder can move
    t = in_order(t, [o.name for o in objs])
    open(p, 'w', encoding='utf-8').write(re.sub(r'<init_from>[^<]*/([^/<]+\.png)</init_from>', r'<init_from>\1</init_from>', t))

def preview(scene, objs, shots, samples=48, dark=False):
    """Renders with exactly what is exported, on plain grass under a noon sun."""
    sc = bpy.context.scene; keep = list(objs.values())
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0)); g = bpy.context.object; g.name = 'preview_land'
    m = final_mat('preview_land', img(f'{ASSETS}/{"dark_rock_02" if dark else "leafy_grass"}/diff.jpg')); g.data.materials.append(m)
    for l in g.data.uv_layers[0].data: l.uv *= 7
    if not dark:
        nt = m.node_tree; b = nt.nodes['Principled BSDF']; lk = b.inputs['Base Color'].links[0]; s = lk.from_socket
        nt.links.new(_grade(nt, s, (.62, .85, .42), 1.1, .8), b.inputs['Base Color'])
    bg = sc.world.node_tree.nodes['Background']; bg.inputs[0].default_value = (.5, .62, .85, 1); bg.inputs[1].default_value = .12 if dark else .9
    s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = .35 if dark else 3.2; s.data.angle = .02; s.data.color = (1, .95, .86); s.rotation_euler = (math.radians(38), math.radians(18), 0.6); sc.collection.objects.link(s)
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); sc.camera = c
    sc.view_settings.view_transform = 'Standard'; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1000, 720; sc.cycles.transparent_max_bounces = 24
    for n, (eye, at, lens, hide) in enumerate(shots):
        for k, o in objs.items(): o.hide_render = k in hide or (hide == ('all',) and (k == 'Item' or k.startswith('Find')))
        c.location = eye; c.data.lens = lens; c.rotation_euler = (Vector(at)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(OUT, 'preview', f'{scene}_{n+1}.jpg'); sc.render.image_settings.file_format = 'JPEG'; bpy.ops.render.render(write_still=True)
    for o in keep: o.hide_render = False

FRONT = ((-1.6, -1.45, 1.1), (0, 0, .1), 40, ())
PLAYER = ((-1.05, 0, 1.35), (.02, 0, .05), 32, ())
CLOSE = ((-.52, -.42, .5), (0, 0, .03), 36, ())
EMPTY = (*PLAYER[:3], ('all',))
