"""The berry game's pictures ("Shake and Catch"). Nothing here goes in-world. The page (web/public/hud/berry.js) puts them together.

    blender -b -P berry_film.py -- <_assets> <tmp> bush|grass|fruit|basket|bird   -> <tmp>/hat_*.webp
    python berry_film.py save <tmp>                                               -> web/public/img/gather/berry_*.webp

700 page pixels are one metre, so the basket, the bunches and the bush are in scale with each other.
"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))

def film(assets, tmp, what):
    import math, random, tempfile; sys.path.insert(0, HERE); import bpy, kit, scenes, meadow_film as mf, hush_film as hf, clay_film as clf; globals().update({k: v for k, v in vars(kit).items() if k[0] != "_"}); from mathutils import Vector
    kit.start(assets, tempfile.mkdtemp(), 7); mf.PPM = 700; mf.OUTDIR = tmp; mf.DOWN = 6; random.seed(5); R = random.uniform
    wipe = lambda: [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type == 'MESH']
    if what == 'bush':
        st, lf, _, _ = scenes.berry_canes(34, .44, .66, seed=8, clusters=0); cut('bush_leaf', scenes.herb_leaf_tex(0, 2, (.80, .92, .80))); mf.greens({'A': [('bush_leaf', [lf])]}); clf.light(); hf.lit(); mf.shot('bush', 700, 500, (0, 0, .29), samples=70, zoom=1.5)
    if what == 'grass':
        P = [(R(-.56, .56), R(-.10, .10)) for _ in range(230)]; t = mf.scatter_(P, ['grass_medium_02_'+c for c in 'abd'], (.10, .26)); mf.greens({'A': [('grass_medium_02', t)]}); clf.light(); hf.lit(); mf.shot('grass', 700, 110, (0, 0, .055), samples=70, zoom=1.5)
    if what == 'fruit':
        for ripe in (1, 0):
            col = mat_noise((.27, .003, .010), (.46, .016, .018), 60) if ripe else mat_noise((.30, .40, .10), (.48, .55, .20), 60); col['rough'] = .22; stalk = mat_noise((.20, .22, .08), (.33, .33, .14), 60)
            for shape in range(4):
                wipe(); rnd = random.Random(shape+3); n = (8, 9, 7, 1)[shape]; h = scenes.Heap(); top = Vector((0, 0, 0))
                for q in range(n):
                    t = q/max(1, n-1); a = q*2.4+shape; r = .0150*math.sin(.45+2.3*t) if n > 1 else 0; p = Vector((r*math.cos(a), r*math.sin(a), -.018-.050*t)) if n > 1 else Vector((0, 0, 0)); h.ball(p, .0098*(1-.20*t)*rnd.uniform(.93, 1.06), 24, 14)
                    if n > 1: k = Vector((0, 0, min(0, p.z+.014))); tube([k, (k+p)/2+Vector((0, 0, .002)), p], .0009, 6, stalk)
                if n > 1: tube([top, Vector((.001, 0, -.03)), Vector((0, 0, -.055))], .0011, 6, stalk)
                h.done('b', col); clf.light(); hf.lit(); mf.shot(f'f{shape}_{ripe}', *((48, 64) if n > 1 else (18, 18)), (0, 0, -.036 if n > 1 else 0), samples=80, zoom=2.5)
    if what == 'basket':
        mf.DOWN = 16; rnd = random.Random(2)
        for fill, (m, r0) in enumerate(((0, 0), (70, .044), (150, .048), (420, .050))):
            wipe(); scenes.berry_basket(); [bpy.data.objects.remove(o) for o in [o for o in bpy.data.objects if o.name.startswith('b.')]]; h = scenes.Heap(); at = []; col = mat_noise((.27, .003, .010), (.46, .016, .018), 60); col['rough'] = .22
            for _ in range(m*6):
                a, r = rnd.uniform(0, 6.28), r0*math.sqrt(rnd.random()); z = (.062, .075, .086)[fill-1]; p = Vector((r*math.cos(a), r*math.sin(a), z+.014*(1-(r/.06)**2)+rnd.uniform(-.004, .004)))
                if all((p-q).length > .0150 for q in at): at.append(p); h.ball(p, rnd.uniform(.0085, .0098), 16, 10)
            if at: h.done('heap', col)
            clf.light(); hf.lit(); mf.shot(f'b{fill}', 124, 160, (0, 0, .098), samples=80, zoom=2)
    if what == 'bird':
        mf.DOWN = 4; mf.PPM = 700*1.0
        import numpy as np
        # a robin from the side, facing right: rings along its back, coloured by where they sit
        S = [(-.082, .040, .0015, .0060), (-.070, .0435, .0032, .0080), (-.055, .047, .0056, .0098), (-.042, .050, .0105, .0135), (-.026, .0520, .0205, .0195), (-.008, .0545, .0270, .0240), (.010, .0590, .0285, .0250), (.022, .0665, .0272, .0240), (.030, .0745, .0235, .0210), (.0365, .0815, .0198, .0185), (.043, .0852, .0175, .0165), (.050, .0858, .0135, .0125), (.0550, .0850, .0072, .0068), (.057, .0845, .0020, .0020)]
        P = spline([Vector((a, b, 0)) for a, b, _, _ in S], 90); Q = spline([Vector((c, d, 0)) for _, _, c, d in S], 90); V, F, C = [], [], []; m = 28; rnd = random.Random(1)
        back, belly, red, edge = (.155, .115, .070), (.72, .68, .60), (.72, .215, .045), (.40, .42, .42)
        mixc = lambda a, b, t: tuple(x+(y-x)*max(0, min(1, t)) for x, y in zip(a, b))
        for i in range(90):
            for j in range(m):
                a = 2*math.pi*j/m; x, z = P[i].x+.0, P[i].y; u = math.sin(a); V.append((x-u*Q[i].x*.30*(.4 if x < .03 else 0), math.cos(a)*Q[i].y, z+u*Q[i].x)); n = rnd.uniform(-.06, .06)
                c = mixc(belly, back, (u+.18+n)*3.2); d = (math.hypot((x-.034)/.029, (z+u*Q[i].x-.066)/.033)+n)
                if u < .62: c = mixc(red, mixc(c, edge, .5 if d < 1.35 else 0), (d-.92)*6)
                C.append(tuple(v*(1+rnd.uniform(-.10, .10)) for v in c)+(1,))
        for i in range(89):
            for j in range(m): k = (j+1) % m; F.append((i*m+j, i*m+k, (i+1)*m+k, (i+1)*m+j))
        me = bpy.data.meshes.new('bird'); me.from_pydata(V, [], F); ca = me.color_attributes.new('c', 'FLOAT_COLOR', 'POINT'); [setattr(ca.data[i], 'color', c) for i, c in enumerate(C)]; [setattr(p, 'use_smooth', True) for p in me.polygons]; o = bpy.data.objects.new('bird', me); bpy.context.scene.collection.objects.link(o)
        def plain(col, rough=.7):
            q = bpy.data.materials.new('p'); q.use_nodes = True; b = next(n for n in q.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; return q, b
        q, b = plain((1, 1, 1), .85); n = q.node_tree.nodes.new('ShaderNodeVertexColor'); n.layer_name = 'c'; no = q.node_tree.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 260; bu = q.node_tree.nodes.new('ShaderNodeBump'); bu.inputs['Distance'].default_value = .0016; q.node_tree.links.new(no.outputs['Fac'], bu.inputs['Height']); q.node_tree.links.new(bu.outputs[0], b.inputs['Normal']); q.node_tree.links.new(n.outputs[0], b.inputs['Base Color']); me.materials.append(q)
        for side in (-1,):                                                                            # the folded wing: three rows of feathers, longest at the bottom
            for row, (n_, x0, z0, L, w, g) in enumerate(((6, .002, .0500, .060, .0085, .085), (6, .006, .0545, .034, .0085, .125), (7, .010, .0590, .020, .0080, .16))):
                for i in range(n_):
                    t = i/(n_-1); a = math.radians(168+10*t); s = Vector((x0-.012*t+.004*row, side*(.0262-.002*row+.0015*(n_-i)/n_), z0+.0125*t-.004)); l = L*(1-.30*t); vs = []; 
                    for k in range(7):
                        e = k/6; c = s+Vector((math.cos(a)*l*e, side*-.010*e*e*(l/.06), -math.sin(a)*l*e*.9)); wi = w*.5*(1-abs(e*2-.9)**3*.75 if e > .45 else .8+.4*e); vs += [c+Vector((0, 0, wi)), c-Vector((0, side*-.0016, wi))]
                    me2 = bpy.data.meshes.new('f'); me2.from_pydata(vs, [], [(k*2, k*2+1, k*2+3, k*2+2) for k in range(6)]); sh = g*(.85+.3*rnd.random()); me2.materials.append(plain((sh*1.25, sh*.95, sh*.62))[0]); oo = bpy.data.objects.new('f', me2); bpy.context.scene.collection.objects.link(oo)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=1, location=(.004, -.0185, .0560)); q = bpy.context.object; q.scale = (.0155, .0095, .0125); q.rotation_euler = (0, math.radians(14), 0); bpy.ops.object.shade_smooth(); q.data.materials.append(plain((.165, .122, .076), .85)[0])      # the shoulder, over the feathers' roots
        bk = tube([Vector((.053, 0, .0846)), Vector((.062, 0, .0834)), Vector((.0680, 0, .0815))], [.0036, .0022, .0004], 10); bk.data.materials.clear(); bk.data.materials.append(plain((.06, .05, .045), .35)[0])
        ball = lambda x, y, z, r, c, rough: (bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z)), bpy.context.object.data.materials.append(plain(c, rough)[0]), bpy.ops.object.shade_smooth())
        ball(.0455, -.0128, .0885, .0030, (.008, .006, .005), .06)
        clf.light(); mf.shot('bird', 120, 80, (-.006, 0, .060), samples=120, zoom=3)

def save(tmp):
    from PIL import Image, ImageFilter, ImageEnhance, ImageDraw
    P = lambda n: Image.open(os.path.join(tmp, f'hat_{n}.webp')).convert('RGBA'); S = lambda im, n, q=88: im.save(os.path.join(OUT, f'berry_{n}.webp'), quality=q, method=6); W, H = 1050, 750
    bush, grass = P('bush'), P('grass'); bg = Image.new('RGB', (1, H)); [bg.putpixel((0, y), tuple(int(a+(b-a)*min(1, y/600)) for a, b in zip((150, 168, 120), (62, 82, 38)))) for y in range(H)]; bg = bg.resize((W, H)).convert('RGBA')
    def dim(im, v, c=1): a = im.split()[3]; q = ImageEnhance.Brightness(ImageEnhance.Color(im.convert('RGB')).enhance(c)).enhance(v).convert('RGBA'); q.putalpha(a); return q
    d = ImageDraw.Draw(bg); d.rectangle((0, 610, W, H), fill=(52, 66, 26)); bg = bg.filter(ImageFilter.GaussianBlur(26))
    for i, (x, y, k) in enumerate(((-430, -60, 1.0), (440, -40, 1.0), (-120, -190, 1.05))): q = dim(bush.resize((int(W*k), int(H*k))), .62).filter(ImageFilter.GaussianBlur(11)); bg.paste(q, (x, y), q)
    for m, v, bl in ((1, .34, 5), (0, .62, .8)): q = dim(bush.transpose(Image.FLIP_LEFT_RIGHT) if m else bush, v, .9).filter(ImageFilter.GaussianBlur(bl)); bg.alpha_composite(q)
    for y, v, bl in ((545, .50, 2.5), (572, .68, 1.2), (596, .82, .6)): q = dim(grass if y != 572 else grass.transpose(Image.FLIP_LEFT_RIGHT), v).filter(ImageFilter.GaussianBlur(bl)); bg.alpha_composite(q, (0, y))
    d = ImageDraw.Draw(bg); d.rectangle((0, 744, W, H), fill=(38, 48, 20)); S(bg.convert('RGB'), 'bush', 74); S(dim(grass, 1.0), 'grass', 82)
    f = Image.new('RGBA', (120*3+45, 320)); [f.paste(P(f's'.replace('s', 'f')+f'{s}_{r}'), (120*s, 160*(1-r))) for s in range(4) for r in (1, 0)]; S(f, 'fruit')
    b = Image.new('RGBA', (248*4, 320)); [b.paste(P(f'b{i}'), (248*i, 0)) for i in range(4)]; S(b, 'basket'); S(P('bird'), 'bird')
    l = Image.open(os.path.join(OUT, 'herb_leaves.webp')).convert('RGBA'); k = Image.new('RGBA', (224, 272)); k.paste(l.crop((0, 0, 224, 136)), (0, 0)); k.paste(l.crop((0, 272, 224, 408)), (0, 136)); r, g, bb, a = k.split(); S(Image.merge('RGBA', (r.point(lambda v: int(v*.84)), g, bb.point(lambda v: int(v*.84)), a)), 'leaf')
    t = Image.new('RGB', (1500, 1000), (120, 140, 90)); t.paste(bg.convert('RGB'), (0, 0)); t.paste(f, (1070, 20), f); t.paste(b, (20, 700), b); q = P('bird'); t.paste(q, (1080, 400), q); t.save(os.path.join(tmp, 'q2.png'))

if __name__ == '__main__' and '--' in sys.argv: film(*sys.argv[sys.argv.index('--')+1:])
elif __name__ == '__main__': save(*sys.argv[2:])
