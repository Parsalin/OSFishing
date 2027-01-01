"""The game page's pictures of a gathering spot: the patch from above, 4 places across and 3 down,
drawn once for everything a place can look like. All share one light and one soil, so the page can
mix places from different pictures with no seam.

    blender -b -P page_art.py -- <_assets> worm_patch      -> web/public/img/gather/worm_patch_<look>.webp
"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, kit
from mathutils import Vector
from kit import *
import scenes
from scenes import clods, clay_chunk, R

CELL, COLS, ROWS, PX = .16, 4, 3, 210
OUTDIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../web/public/img/gather'))
where = lambda i: ((i % COLS-1.5)*CELL, (1-i//COLS)*CELL)

def soil(look, rnd):
    """The bed, with whatever this look does to the ground in every place."""
    W, H, n = CELL*COLS+.12, CELL*ROWS+.12, 260; m = int(n*H/W); V, F, U = [], [], []
    spots = [(x+rnd.uniform(-.02, .02), y+rnd.uniform(-.02, .02), rnd.uniform(.85, 1.15)) for x, y in map(where, range(COLS*ROWS))]
    def z(x, y):
        v = .010*fbm(x, y, 9, 5)+.004*fbm(x, y, 38, 2)
        for cx, cy, k in spots:
            d = math.hypot(x-cx, y-cy)
            if d > .1: continue
            if look in ('empty', 'bait', 'clay'): v += -.036*k*math.exp(-(d/.034)**4)+.010*math.exp(-((d-.052)/.012)**2)*(1+fbm(x, y, 40, 9))
            elif look == 'loose': v += .013*k*math.exp(-(d/.042)**2)*(1+.9*fbm(x, y, 45, 7))
            elif look == 'wriggle': v += .006*math.exp(-(d/.03)**2)*(1+fbm(x, y, 50, 3))
            elif look == 'hole': v += -.03*math.exp(-(d/.0075)**4)+.006*math.exp(-((d-.015)/.007)**2)*(1+fbm(x, y, 60, 4))
            elif look == 'lump': v += .010*math.exp(-(d/.03)**2)
        return v
    for j in range(m+1):
        for i in range(n+1): x, y = W*(i/n-.5), H*(j/m-.5); V.append((x, y, z(x, y))); U.append((x/.62, y/.62))
    for j in range(m):
        for i in range(n): q = j*(n+1)+i; F.append((q, q+1, q+n+2, q+n+1))
    o = new_obj('bed', V, F, U, solid=False); o.data.uv_layers[0].name = 'UVMap'
    o.data.materials.append(mat_uv(f'{kit.ASSETS}/farm_soil/diff.jpg', (.80, .74, .68), .85)); kit.ground_z = z
    return spots

def worm(x, y, a, n, up=0):
    m = mat_noise((.30, .115, .088), (.45, .20, .155), 60, 22, (.20, .07, .055))
    d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0)); pts = []
    for i in range(7): q = Vector((x, y, 0))+d*n*(i/6-.5)+s*.011*math.sin(i*1.5+a*5); q.z = kit.ground_z(q.x, q.y)+.005; pts.append(q)
    if up: pts[0].z -= .02; pts[1].z -= .004; pts[3].z += up; pts[2].z += up*.7; pts[4].z += up*.4; pts[6].z -= .018
    pts = spline(pts, 26); tube(pts, [.0046*(1-.55*abs(2*i/25-1)**4)*(1.2 if 6 <= i <= 8 else 1) for i in range(26)], 8, m)

def peek(x, y, a):
    """Something small breaking the surface: could be a worm, could be a root."""
    d = Vector((math.cos(a), math.sin(a), 0)); g = kit.ground_z(x, y); m = mat_noise((.26, .10, .078), (.38, .17, .13), 60, 22, (.18, .065, .05))
    pts = spline([Vector((x, y, g))+d*.021*(i/4-.5)+Vector((0, 0, [-.008, .0005, .0045, .001, -.008][i])) for i in range(5)], 16)
    tube(pts, [.0036]*16, 8, m)

def draw_look(look):
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    random.seed(3); rnd = random.Random(11); spots = soil(look, rnd)
    crumb = mat_box('farm_soil', .35, (.72, .64, .57), .85); clay = mat_box('clay_plaster', .28, (1.02, .92, .86), .55, 1.0)
    random.seed(21)                                          # the same crumbs lie about in every picture
    for _ in range(90): clods(1, crumb, 0, .01, (.0022, .0055), R(-.34, .34), R(-.26, .26))
    for i, (x, y, k) in enumerate(spots):
        random.seed(100+i); a = R(0, 6.28)
        if look == 'loose': clods(16, crumb, 0, .05, (.004, .011), x, y)
        if look == 'wriggle': clods(5, crumb, .02, .045, (.003, .006), x, y); peek(x, y, a)
        if look == 'hole': clods(7, crumb, .012, .03, (.002, .004), x, y)
        if look == 'lump': put(clay_chunk(0, 0, R(.017, .022), clay, 0), x, y, sink=.012); clods(6, crumb, .018, .04, (.003, .007), x, y)
        if look in ('empty', 'bait', 'clay'): clods(13, crumb, .045, .068, (.003, .009), x, y)
        if look == 'bait': worm(x, y, a, .068); worm(x+.006, y-.004, a+1.9, .045) if 0 else None
        if look == 'clay': clay_chunk(x, y, .024, clay); clay_chunk(x+.022*math.cos(a), y+.022*math.sin(a), .013, clay)
    for m in bpy.data.materials:                             # kit's materials glow (made for baking): light them
        nt = m.node_tree; e = next((n for n in nt.nodes if n.type == 'EMISSION'), None) if nt else None
        if not e: continue
        b = nt.nodes.new('ShaderNodeBsdfPrincipled'); b.inputs['Roughness'].default_value = .38 if 'noise' in m.name else .9
        if e.inputs[0].links: nt.links.new(e.inputs[0].links[0].from_socket, b.inputs['Base Color'])
        nt.links.new(b.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0]); nt.nodes.remove(e)
    sc = bpy.context.scene
    bg = sc.world.node_tree.nodes['Background']; bg.inputs[0].default_value = (.62, .72, .9, 1); bg.inputs[1].default_value = .8
    s = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); s.data.energy = 4.2; s.data.angle = .03; s.data.color = (1, .93, .82); s.rotation_euler = (math.radians(46), 0, math.radians(38)); sc.collection.objects.link(s)
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(c); sc.camera = c
    c.data.type = 'ORTHO'; c.data.ortho_scale = CELL*COLS; c.location = (0, 0, 1)
    sc.view_settings.view_transform = 'Standard'; sc.cycles.samples = 40; sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = COLS*PX, ROWS*PX
    sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 72
    sc.render.filepath = os.path.join(OUTDIR, f'worm_patch_{look}.webp'); bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    os.makedirs(OUTDIR, exist_ok=True); kit.start(sys.argv[sys.argv.index('--')+1], OUTDIR, 7)
    for look in sys.argv[sys.argv.index('--')+3:] or ('bare', 'loose', 'wriggle', 'lump', 'hole', 'empty', 'bait', 'clay'): draw_look(look); print('DREW', look)
