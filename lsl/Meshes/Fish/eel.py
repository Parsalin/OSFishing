"""American eel. Skin: US Fish & Wildlife Service photo, public domain."""
from fishkit import *
from bass import Photo
H = 960
def z(pts): return [(x, H - y) for x, y in pts]
TOP = z([(1350, 420), (1500, 440), (1700, 446), (1900, 445), (2100, 426), (2200, 425), (2400, 416), (2600, 420), (2800, 440), (2950, 466), (3050, 489), (3150, 510), (3300, 545), (3400, 575), (3450, 591), (3490, 608), (3508, 636)])
BOT = z([(1350, 700), (1500, 718), (1700, 726), (1900, 728), (2100, 722), (2200, 708), (2400, 676), (2600, 664), (2800, 662), (2950, 686), (3050, 696), (3150, 705), (3300, 703), (3400, 696), (3450, 682), (3490, 665), (3508, 650)])


def make(ref):
    ph = Photo(os.path.join(ref, "eel.jpg")); pt, pb = curve(TOP), curve(BOT)
    body = Body(top=z([(-960, 575), (-800, 540), (-400, 485), (200, 445), (900, 425), (1600, 418)]) + TOP[5:], bot=z([(-960, 590), (-800, 625), (-400, 665), (200, 690), (900, 700), (1600, 704)]) + BOT[5:],
                width=[(-960, 5), (-800, 22), (-400, 52), (200, 88), (900, 112), (1600, 124), (2300, 124), (2800, 118), (3100, 108), (3250, 92), (3362, 74), (3430, 60), (3490, 44), (3508, 38)],
                power=2.05, tail_x=-960, mouth=dict(upper=z([(3362, 653), (3420, 641), (3460, 631), (3488, 619)]), lower=z([(3362, 653), (3430, 648), (3480, 639), (3508, 643)]), round=3.4))
    fins = [dict(name="dorsal", cell=(.77, .12), base=z([(2165, 432), (1400, 425), (600, 440), (-200, 475), (-700, 535), (-940, 585)]), edge=z([(2090, 372), (1300, 345), (500, 345), (-300, 385), (-800, 450), (-1060, 582)]), thick=12, res=(30, 3)),
            dict(name="vent", cell=(.77, .1), base=z([(1560, 700), (900, 695), (200, 680), (-400, 655), (-750, 625), (-940, 582)]), edge=z([(1470, 748), (800, 758), (100, 750), (-450, 735), (-820, 690), (-1060, 584)]), thick=12, res=(24, 3)),
            dict(name="pectoral", cell=(.2, .16), base=z([(2935, 590), (2925, 625)]), edge=z([(2800, 560), (2778, 590), (2775, 625), (2800, 655), (2850, 668)]), thick=5, paired=True, angle=24, curl=8, bone=True, res=(6, 4))]
    def skin(s, X, V, Z, isl):
        b = s.body; t, o = b.top(X), b.bot(X); pr = (t - Z) / (t - o); k = .5 * (1 - sstep(3000, 3250, X)); rel = pr * (1 - k) + V * k
        L = 620.0; q = (1980 - X) / L; w = np.abs((q % 2) - 1); xm = 1380 + w * L          # the picture's clean stretch, back and forth down the tail
        def take(xx): return ph.at(xx, np.clip(pt(xx) - rel * (pt(xx) - pb(xx)), pb(xx) + 14, pt(xx) - 12))
        m = sstep(1900, 2250, X)[..., None]; c = take(np.clip(X, 2000 - 100, 3508)) * m + take(xm) * (1 - m)
        p = (sstep(2770, 2810, X) * (1 - sstep(2960, 3000, X)) * sstep(.42, .55, rel) * (1 - sstep(.95, .99, rel)))[..., None]; c = c * (1 - p) + take(np.clip(X - 190, 2000, 3508)) * p
        c = s.head_ends(c, X, V, 2900, 3200, 5, top=.16, low=.82); n = noise2(X.shape, 40, 8, 5, (2.5, 1))
        c = c * (1 + .05 * n[..., None]) * np.where(V < .5, 1, 1)[..., None]
        dark = sstep(300, -900, X)[..., None] if False else (1 - sstep(-900, 400, X))[..., None]; c = c * (1 - .28 * dark)
        g = c.mean(2); f = noise2(X.shape, 7, 2, 2, (3, 1)); return c ** 1.25, (ndi.gaussian_filter(g, 1) - ndi.gaussian_filter(g, 10)) * 7 + f * .05
    def finskin(s, f, S, T, P):
        n = noise2(S.shape, 30, 4, 4, (.5, 3)); rays = np.sin(S * (900 if f["name"] != "pectoral" else 75) + 3 * T + n * .8) * .5 + .5; t = T[..., None]
        a0, a1 = (np.array([.36, .31, .17]), np.array([.66, .50, .22])) if f["name"] == "dorsal" else (np.array([.52, .45, .30]), np.array([.72, .50, .30])) if f["name"] == "vent" else (np.array([.42, .37, .24]), np.array([.66, .58, .40]))
        c = a0 * (1 - t) + a1 * t; c = c * (.92 + .11 * rays[..., None] + .05 * n[..., None]); e = sstep(.86, 1, T)[..., None]; c = c * (1 - .35 * e)
        a = np.where(T > .955 + .03 * np.sin(S * 260 + n), 0.0, 1.0); return c, a, rays * .1
    return Fish(name="american_eel", body=body, fins=fins, skin=skin, finskin=finskin, length_px=4560, length=.9, grip=(2980, H - 590), joints=[2760, 2130, 1490, 840, 180, -430, -1050], jaw_soft=70, bump=.8,
                detail=dict(nx=70, nu=8, nl=8, nm=8), eye=dict(x=3376, z=H - 603, r=19.5, bulge=.4, pupil=.34, iris=(.72, .6, .48), iris2=(.28, .2, .15), ring=(.85, .75, .6), lid=(.16, .14, .09)))
