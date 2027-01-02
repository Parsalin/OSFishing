"""Summer flounder. Modelled upright, like any fish; lay it on its white (right) side in-world. Skin is generated."""
from fishkit import *


def spots(X, Z, n, seed, box, size):
    # soft shapes: worked out at a third of the size
    g = np.mgrid[0:X.shape[0], 0:X.shape[1]] / 3.0
    return ndi.map_coordinates(_spots(X[::3, ::3], Z[::3, ::3], n, seed, box, size), g, order=1, mode="nearest")


def _spots(X, Z, n, seed, box, size):
    r = np.random.default_rng(seed); d = np.full(X.shape, 9.0)
    for _ in range(n):
        x, z = r.uniform(box[0], box[1]), r.uniform(box[2], box[3]); s = size * r.uniform(.6, 1.35); d = np.minimum(d, np.hypot((X - x) / s, (Z - z) / (s * r.uniform(.8, 1.1))))
    return d


def mottle(X, Z, shape):
    """Sand-coloured camouflage: big soft blotches, pale flecks, dark ringed spots, a fine grain."""
    jx, jz = 15 * noise2(shape, 34, 24, 3), 15 * noise2(shape, 34, 25, 3); SX, SZ = X + jx, Z + jz      # nothing in nature is a clean circle
    a, b, c = noise2(shape, 190, 21, 4, (2.0, 1)), noise2(shape, 55, 22, 5, (2.0, 1)), noise2(shape, 9, 23, 3, (1.6, 1))
    base = np.array([.345, .28, .18]); col = base * (1 + .10 * a + .12 * b + .11 * c)[..., None]
    col = col + np.array([.05, .03, .0]) * np.clip(a, -1.5, 1.5)[..., None]
    pale = 1 - sstep(.35, 1.15, spots(SX, SZ, 210, 5, (300, 2950, -760, 760), 26)); col = col * (1 - .30 * pale[..., None]) + np.array([.62, .54, .40]) * .30 * pale[..., None]
    d = np.minimum(spots(SX, SZ, 26, 9, (350, 2300, -680, 680), 30), 9)
    for x, z in [(1150, 330), (1150, -330), (1500, 10), (1900, 320), (1880, -330)]: d = np.minimum(d, np.hypot((SX - x) / 62, (SZ - z) / 56))
    rim = np.exp(-((d - 1.12) / .22) ** 2)[..., None]; dark = (1 - sstep(.45, 1.05, d))[..., None]
    col = col * (1 - .22 * rim) + np.array([.62, .54, .41]) * .22 * rim; col = col * (1 - .52 * dark) + np.array([.12, .09, .06]) * .52 * dark
    return col


def scales(X, Z, w, h):
    r = np.floor(Z / h); u = X / w + .5 * (r % 2); fx = u - np.floor(u) - .5; fz = Z / h - r - .5
    return np.clip(1 - (fx * 1.6) ** 2 - (fz * 1.5) ** 2, 0, 1)


def make(ref):
    T = [(330, 95), (480, 105), (640, 190), (900, 400), (1250, 560), (1650, 615), (2050, 570), (2400, 455), (2620, 345), (2780, 255), (2900, 150), (2965, 50), (2988, -8), (3000, -38)]
    U = [(330, -95), (480, -105), (640, -190), (900, -400), (1250, -560), (1650, -610), (2050, -560), (2350, -450), (2560, -350), (2740, -270), (2880, -185), (2965, -118), (3000, -64)]
    body = Body(top=T, bot=U, width=[(330, 14), (480, 34), (700, 62), (1100, 108), (1700, 150), (2200, 158), (2500, 140), (2700, 112), (2850, 80), (2950, 52), (3000, 38)], mid=[(330, 0), (2500, 10), (3000, -30)], power=[(330, 2), (1200, 1.75), (2600, 1.9), (3000, 2.1)], flat=(1.0, .55), tail_x=330,
                mouth=dict(upper=[(2640, -165), (2740, -105), (2850, -60), (2950, -35), (2985, -22)], lower=[(2640, -165), (2760, -112), (2880, -75), (2970, -55), (3000, -45)], round=3.0))
    fins = [dict(name="dorsal", cell=(.49, .1), two_faced=True, base=[(2800, 228), (2450, 410), (2050, 545), (1650, 588), (1250, 535), (900, 375), (610, 160)], edge=[(2850, 290), (2480, 580), (2050, 760), (1600, 835), (1150, 770), (780, 555), (560, 235)], thick=14, res=(24, 3)),
            dict(name="anal", cell=(.49, .1), two_faced=True, base=[(2270, -465), (2000, -550), (1650, -585), (1250, -535), (900, -375), (610, -160)], edge=[(2250, -560), (2000, -745), (1600, -830), (1150, -770), (780, -555), (560, -235)], thick=14, res=(20, 3)),
            dict(name="tail", cell=(.18, .1), two_faced=True, base=[(400, 95), (372, 0), (400, -95)], edge=[(40, 270), (-20, 120), (-55, 0), (-20, -120), (40, -270)], thick=12, res=(9, 5)),
            dict(name="pectoral", cell=(.11, .1), two_faced=True, base=[(2230, 30), (2220, -70)], edge=[(1960, 130), (1880, 60), (1890, -20), (1960, -90), (2060, -125)], thick=5, paired=True, angle=22, curl=10, bone=True, res=(6, 4)),
            dict(name="pelvic", cell=(.08, .1), two_faced=True, base=[(2480, -385), (2380, -430)], edge=[(2400, -530), (2330, -555), (2250, -530)], thick=5, paired=True, angle=14, y=24, res=(5, 3))]
    def skin(s, X, V, Z, isl):
        b = s.body; n = noise2(X.shape, 90, 31, 5); lat = np.where(X > 2050, 40 + 130 * np.sin(np.clip((X - 2050) / 330, 0, 1) * np.pi), 40 * sstep(330, 2050, X))
        sc = scales(X, Z, 21, 15); head = sstep(2280, 2420, X); sc = sc * (.75 + .25 * np.clip(noise2(X.shape, 60, 77, 3), -1.5, 1.5)); h = sc * .35 * (1 - .7 * head) + .03 * n
        gill = np.exp(-((X - (2290 + 190 * (Z / 430) ** 2)) / 13) ** 2) * (np.abs(Z + 20) < 400); gs = ndi.gaussian_filter(gill, (4, 4)); ll = np.exp(-((Z - lat) / 7) ** 2) * (X < 2420)
        pre = np.exp(-((X - (2490 + 150 * ((Z + 60) / 330) ** 2)) / 11) ** 2) * (np.abs(Z + 60) < 260)
        if isl == 0:
            c = mottle(X, Z, X.shape); c = c * (.93 + .12 * sc[..., None] * (1 - head[..., None])); c = c * (1 - .55 * gs - .25 * pre)[..., None]; c = c * (1 - .3 * ll)[..., None]; c = c * (.72 + .28 * sstep(0, .12, np.minimum(V, 1 - V)))[..., None]
            lip = np.exp(-((Z - b.mu(np.maximum(X, 2640))) / 16) ** 2) * sstep(2600, 2680, X); c = c * (1 - .3 * lip[..., None])
        else:
            c = np.array([.86, .82, .76]) * (1 + .025 * n + .025 * (sc - .5))[..., None]; pink = noise2(X.shape, 260, 41, 3); c = c * (1 - np.clip(pink, 0, 2)[..., None] * np.array([.0, .05, .05])); c = c * (1 - .22 * gs - .1 * pre - .08 * ll)[..., None]
            e = (1 - sstep(0, .07, np.minimum(V, 1 - V)))[..., None]; c = c * (1 - e) + np.array([.62, .54, .43]) * e
        return c, h * 1.6 - 1.5 * gs - .6 * pre + .3 * ll
    def finskin(s, f, S, T, P):
        cnt = {"dorsal": 88, "anal": 68, "tail": 17, "pectoral": 11, "pelvic": 6}[f["name"]]; fr = S * cnt - np.floor(S * cnt); ray = np.exp(-((fr - .5) / .17) ** 2); n = noise2(S.shape, 24, 7, 4)
        if f["face"] == 0:
            c = mottle(P[..., 0] * 1.0, P[..., 1], S.shape) * (1.08 - .12 * T)[..., None]; c = c * (.78 + .42 * ray)[..., None]
        else: c = np.array([.80, .74, .66]) * (.88 + .14 * ray + .03 * n)[..., None] * (1 - .12 * T)[..., None]
        edge = .93 + .05 * (ray - .5) + .02 * n; a = (T < edge).astype(float); c = c * (1 - .25 * sstep(.8, 1, T))[..., None]; return c, a, ray * 1.1
    return Fish(name="summer_flounder", body=body, fins=fins, skin=skin, finskin=finskin, two_sided=True, length_px=3050, length=.52, grip=(2860, -70), joints=[2180, 1800, 1440, 1080, 740, 410, -50], jaw_soft=110, bump=1.3, gum=(.72, .58, .52), detail=dict(nx=42, nu=8, nl=8, nm=7),
                eye=dict(at=[(2590, 175, None, 1), (2700, 5, None, 1)], r=47, bulge=.80, lift=.06, pupil=.48, iris=(.45, .37, .20), iris2=(.27, .21, .12), ring=(.72, .62, .35), lid=(.22, .17, .10)))
