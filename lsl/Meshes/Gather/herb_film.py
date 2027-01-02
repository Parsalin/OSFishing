"""The herb game's leaves ("The Look-Alike") and the soil they grow in. Nothing here goes in-world.
Drawn with numpy (Blender's python has it), saved with PIL (the ordinary one). The page (web/public/hud/herb.js) puts the sprigs together.

    <blender python> herb_film.py leaves <tmp>     -> <tmp>/leaves.rgba
    python herb_film.py save <tmp> <_assets>       -> web/public/img/gather/herb_leaves.webp, herb_soil.webp
    blender -b -P herb_film.py -- <_assets> snips  -> herb_snips.webp: the garden snips, open and nearly shut

herb_leaves: columns smooth, toothed, nettle; rows top, pale underside, green underside. Each leaf lies along +X, its foot at FOOT.
"""
import sys, os
CW, CH, S = 224, 136, 3                        # a cell, and how much finer it is drawn
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.normpath(os.path.join(HERE, '../../../web/public/img/gather'))

def leaves(tmp):
    import numpy as np
    rng = np.random.default_rng(3); W, H = CW*S, CH*S
    def noise(sx, sy, seed):
        g = np.random.default_rng(seed).random((int(H/sy)+3, int(W/sx)+3)); y, x = np.mgrid[0:H, 0:W]; fx, fy = x/sx, y/sy; i, j = fx.astype(int), fy.astype(int); a, b = fx-i, fy-j; a, b = a*a*(3-2*a), b*b*(3-2*b)
        return ((g[j, i]*(1-a)+g[j, i+1]*a)*(1-b)+(g[j+1, i]*(1-a)+g[j+1, i+1]*a)*b)*2-1
    def smooth(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
    def leaf(shape, side, seed):
        y, x = np.mgrid[0:H, 0:W].astype(float); L = W*.88; u = (x-W*.07)/L; v = (y-H/2)/L; v = v-.020*np.sin(u*3.0+seed); a = np.abs(v); un = np.clip(u, 0, 1)
        if shape == 'nettle': w = .315*np.clip(un*9, 0, 1)**.55*(1-un)**.72*(1+.12*np.sin(un*3)); n, amp, nv = 9, .40, 7
        else: w = .255*np.sin(np.pi*un**.86)**.80; n, amp, nv = (11, .25, 7) if shape == 'toothed' else (1, 0, 7)
        if amp: f = (un*n+.15*np.sign(v)) % 1; w = w*(1-amp*.5+amp*f**1.15)
        inside = (u > 0) & (u < 1); d = np.where(inside, w-a, -1); alpha = smooth(-.0035, .0035, d)
        foot = (u > -.055) & (u <= .05); alpha = np.maximum(alpha, foot*smooth(.013, .008, a))
        q = (un-a*.95-a*a*1.1)*nv; f = q % 1; near = np.minimum(f, 1-f)/nv; rib = np.exp(-(a/(.011*(1.15-un)+.0022))**2); lat = np.exp(-(near/.0062)**2)*smooth(0, .03, a)*(q > 0)*np.clip(d/.02, 0, 1)
        f2 = ((a*.9+un*.35)*nv*3.1+.3*noise(40, 40, seed+5)) % 1; net = np.exp(-(np.minimum(f2, 1-f2)/.13)**2)*.35
        pucker = np.sin(np.pi*f)*np.clip(a/.05, 0, 1)*(1 if shape != 'smooth' else .62); under = side != 'top'; sign = -1 if not under else 1
        h = sign*(rib*.011+lat*.0062+net*.0011)+(-.6 if under else 1)*pucker*.0085+.0035*noise(60, 46, seed+1)+.0011*noise(9, 9, seed+2)-.045*a*a*8*(1 if not under else -.6)
        gy, gx = np.gradient(h*L); n_ = np.dstack([-gx, -gy, np.ones_like(gx)]); n_ /= np.linalg.norm(n_, axis=2, keepdims=True); l = np.array([-.38, -.50, .78]); l /= np.linalg.norm(l); lit = np.clip((n_*l).sum(2), 0, 1); half = l+np.array([0, 0, 1]); half /= np.linalg.norm(half); spec = np.clip((n_*half).sum(2), 0, 1)**26
        base, vein, gloss = {('top', 0): ((.235, .350, .135), (.42, .52, .25), .11), ('top', 1): ((.170, .285, .120), (.30, .41, .20), .07), ('pale', 0): ((.655, .705, .575), (.80, .82, .68), .03), ('green', 0): ((.500, .590, .255), (.74, .79, .46), .03)}[(side, 1 if shape == 'nettle' and side == 'top' else 0)]
        tone = 1+.10*noise(70, 50, seed+3)+.05*noise(14, 14, seed+4); c = np.array(base)*tone[..., None]; k = np.clip(rib*.95+lat*(.75 if under else .5)+net*.18, 0, 1)[..., None]; c = c*(1-k)+np.array(vein)*k
        c = c*(1-.10*np.exp(-np.clip(d, 0, 1)/.006))[..., None]; c = c*(.34+.90*lit)[..., None]+gloss*spec[..., None]
        if side == 'pale': c = c+.035*noise(3, 3, seed+6)[..., None]                                        # a soft down
        out = np.dstack([np.clip(c, 0, 1), alpha])
        if shape == 'nettle':                                                                              # stinging hairs, along the edge and over the face
            r = np.random.default_rng(seed+8); hair = np.zeros((H, W))
            for _ in range(150):
                t = r.uniform(.04, .95); s = r.choice([-1, 1]); e = .315*min(1, t*9)**.55*(1-t)**.72*(1+.12*np.sin(t*3)); z = s*e*(1 if r.random() < .6 else r.uniform(.1, .9)); z += .020*np.sin(t*3.0+seed); ln = r.uniform(.022, .038); an = s*r.uniform(.6, 1.5)
                for g in np.linspace(0, 1, 26):
                    X = int(W*.07+(t+ln*g*np.cos(an))*L); Y = int(H/2+(z+ln*g*np.sin(an))*L)
                    if 1 <= X < W-2 and 1 <= Y < H-2: hair[Y:Y+(2 if g < .5 else 1), X:X+(2 if g < .5 else 1)] = 1
            out[..., :3] = out[..., :3]*(1-.75*hair[..., None])+np.array([.86, .90, .74])*.75*hair[..., None]; out[..., 3] = np.maximum(out[..., 3], hair*.8)
        p = out.copy(); p[..., :3] *= p[..., 3:]; p = p.reshape(CH, S, CW, S, 4).mean((1, 3)); p[..., :3] /= np.maximum(p[..., 3:], 1e-4); return p
    sheet = np.vstack([np.hstack([leaf(s, side, 11+i) for i, s in enumerate(('smooth', 'toothed', 'nettle'))]) for side in ('top', 'pale', 'green')])
    open(os.path.join(tmp, 'leaves.rgba'), 'wb').write((np.clip(sheet, 0, 1)*255+.5).astype(np.uint8).tobytes())

def save(tmp, assets):
    import random; from PIL import Image, ImageFilter, ImageEnhance, ImageDraw
    im = Image.frombytes('RGBA', (CW*3, CH*3), open(os.path.join(tmp, 'leaves.rgba'), 'rb').read()); im.save(os.path.join(OUT, 'herb_leaves.webp'), quality=88, method=6)
    random.seed(8); W, H = 1050, 750; d = Image.open(os.path.join(assets, 'farm_soil', 'diff.jpg')).convert('RGB'); k = min(d.size); d = d.crop((0, 0, k, k*H//W)).resize((W, H), Image.LANCZOS); d = ImageEnhance.Brightness(ImageEnhance.Color(d).enhance(.85)).enhance(.66)
    small = lambda c, r: im.crop((c*CW, r*CH, (c+1)*CW, (r+1)*CH))
    for lay, (n, lo, hi, dark, blur) in enumerate(((620, .22, .42, .31, 2.6), (480, .18, .34, .47, 1.5))):      # low growth, out of focus: it is a patch, not a tray
        g = Image.new('RGBA', (W, H)); sh = Image.new('L', (W, H))
        for _ in range(n):
            s = random.uniform(lo, hi); q = small(0, 0).resize((int(CW*s), int(CH*s*random.uniform(.55, .9))), Image.LANCZOS); q = q.rotate(random.uniform(0, 360), expand=True, resample=Image.BICUBIC); x, y = random.randint(-20, W), random.randint(-20, H)
            b = ImageEnhance.Brightness(q).enhance(dark*random.uniform(.75, 1.25)); g.alpha_composite(b, (max(0, x), max(0, y))) if x < W-q.width and y < H-q.height else None; sh.paste(110, (max(0, x)+5, max(0, y)+7), q.split()[3])
        d = Image.composite(Image.new('RGB', (W, H), (10, 7, 4)), d, sh.filter(ImageFilter.GaussianBlur(7))); g = g.filter(ImageFilter.GaussianBlur(blur)); d.paste(g, (0, 0), g)
    d.save(os.path.join(OUT, 'herb_soil.webp'), quality=66, method=6)

def snips(assets):
    import tempfile; sys.path.insert(0, HERE); import bpy, kit, meadow_film as mf, hush_film as hf, clay_film as clf; from scenes import garden_snips
    kit.start(assets, tempfile.mkdtemp(), 7); mf.PPM = clf.PPM; mf.DOWN = 0; mf.OUTDIR = OUT
    for name, a in (('open', 30), ('shut', -3)):
        for o in [o for o in bpy.data.objects if o.type == 'MESH']: bpy.data.objects.remove(o)
        garden_snips(a); clf.light(); hf.lit(); mf.shot('s_'+name, 92, 140, (0, 0, -.032), samples=110, zoom=2, quality=88); os.replace(os.path.join(OUT, f'hat_s_{name}.webp'), os.path.join(OUT, f'herb_snips_{name}.webp'))

if __name__ == '__main__' and '--' in sys.argv: snips(sys.argv[sys.argv.index('--')+1])
elif __name__ == '__main__': (leaves if sys.argv[1] == 'leaves' else save)(*sys.argv[2:])
