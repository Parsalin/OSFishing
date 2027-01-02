"""Blue marlin. Skin is generated."""
from fishkit import *


def make(ref):
    T = [(380, 48), (520, 62), (800, 110), (1200, 168), (1600, 212), (1900, 238), (2080, 245), (2220, 218), (2330, 165), (2430, 105), (2520, 66), (2620, 42), (2760, 27), (2900, 17), (3000, 9)]
    U = [(380, -46), (520, -60), (800, -115), (1200, -185), (1600, -222), (1900, -222), (2100, -200), (2250, -158), (2400, -104), (2500, -68), (2580, -38), (2640, -12), (2760, -4), (3000, -4)]
    body = Body(top=T, bot=U, width=[(380, 24), (520, 34), (800, 62), (1200, 102), (1600, 130), (1950, 138), (2150, 128), (2300, 106), (2430, 78), (2540, 52), (2640, 34), (2800, 22), (3000, 8)], power=[(380, 2), (1500, 2.1), (3000, 2.0)], tail_x=380,
                mid=[(380, 0), (1900, 0), (2300, 0), (2500, 2), (2640, 6), (3000, 2)], mouth=dict(upper=[(2385, -38), (2460, -20), (2560, -6), (2660, 3), (2800, 3), (3000, 1)], lower=[(2385, -38), (2460, -23), (2550, -13), (2630, -10)], round=5, bill=True))
    fins = [dict(name="dorsal", cell=(.77, .17), base=[(2270, 185), (2150, 218), (1900, 222), (1500, 188), (1100, 142), (860, 108)], edge=[(2060, 575), (1990, 530), (1830, 375), (1500, 282), (1100, 205), (790, 150)], mid=[(2195, 400), (2090, 385), (1868, 300), (1500, 236), (1100, 174), (825, 130)], thick=10, res=(26, 5)),
            dict(name="tailtop", cell=(.26, .2), base=[(480, 40), (420, 30), (385, -4)], edge=[(20, 620), (8, 622), (40, 560)], mid=[(300, 330), (262, 290), (282, 215)], thick=15, round=True, res=(8, 8)),
            dict(name="taillow", share="tailtop", base=[(480, -40), (420, -30), (385, 4)], edge=[(20, -600), (8, -602), (40, -540)], mid=[(300, -320), (262, -280), (282, -205)], thick=15, round=True, res=(8, 8)),
            dict(name="anal", cell=(.2, .2), base=[(1180, -165), (1060, -150), (880, -118)], edge=[(945, -440), (928, -420), (895, -290), (835, -180)], mid=[(1092, -325), (1010, -275), (865, -150)], thick=9, round=True, res=(8, 5)),
            dict(name="pectoral", cell=(.26, .12), base=[(2150, -75), (2110, -90), (2060, -92)], edge=[(1560, -190), (1548, -200), (1570, -212)], mid=[(1870, -110), (1840, -150), (1830, -178)], thick=7, round=True, paired=True, angle=26, bone=True, res=(6, 7)),
            dict(name="pelvic", cell=(.2, .05), base=[(2060, -195), (2050, -198), (2030, -200)], edge=[(1640, -300), (1635, -303), (1640, -306)], thick=4, round=True, paired=True, angle=10, y=22, res=(4, 6)),
            dict(name="dorsal2", cell=(.1, .05), base=[(690, 84), (600, 66)], edge=[(600, 152), (580, 118), (515, 88)], thick=6, round=True, res=(4, 3)),
            dict(name="anal2", share="dorsal2", base=[(700, -88), (610, -68)], edge=[(610, -154), (590, -120), (525, -90)], thick=6, round=True, res=(4, 3)),
            dict(name="keel", cell=(.1, .04), base=[(520, 18), (400, 14)], edge=[(480, 24), (385, 18)], thick=5, round=True, paired=True, angle=86, y=26, res=(4, 2)), dict(name="keel2", share="keel", base=[(520, -18), (400, -14)], edge=[(480, -24), (385, -18)], thick=5, round=True, paired=True, angle=86, y=26, res=(4, 2))]
    deep, sky, silver = np.array([.035, .085, .19]), np.array([.12, .33, .54]), np.array([.83, .85, .86])
    def skin(s, X, V, Z, isl):
        b = s.body; n, f, g = noise2(X.shape, 200, 51, 4, (3, 1)), noise2(X.shape, 22, 52, 4, (4, 1)), noise2(X.shape, 4, 53, 3, (7, 1)); v = V + .010 * n + .004 * f
        a, k = sstep(.20, .43, v)[..., None], sstep(.43, .54, v)[..., None]; c = (deep * (1 - a) + sky * .62 * a) * (1 - k) + silver * (1 - .14 * np.exp(-((V - .6) / .05) ** 2))[..., None] * k
        bars = np.zeros(X.shape)
        for i in range(15):
            x = 2120 - i * 108; bars += np.exp(-((X - x + 26 * np.sin(V * 9 + i) + 5 * n) / (12 + 4 * np.sin(i * 2.3))) ** 2) * (.65 + .35 * np.sin(i * 4.1))
        bars *= sstep(.10, .22, V) * (1 - sstep(.52, .68, V)); c = c * (1 - .42 * bars[..., None]) + np.array([.36, .62, .76]) * .42 * bars[..., None]
        copper = np.exp(-((v - .475) / .03) ** 2)[..., None] * .22 * sstep(500, 1200, X)[..., None]; c = c * (1 - copper) + np.array([.42, .36, .27]) * copper
        c = c * (1 + .03 * n + (.05 - .03 * k[..., 0]) * f + (.06 - .035 * k[..., 0]) * g)[..., None]
        gx = 2170 - 130 * ((V - .56) / .36) ** 2 + 90; gill = np.exp(-((X - gx) / 8) ** 2) * sstep(.20, .34, V) * (1 - sstep(.84, .97, V)); pre = np.exp(-((X - gx - 80) / 7) ** 2) * sstep(.34, .46, V) * (1 - sstep(.72, .88, V)); gill, pre = ndi.gaussian_filter(gill, 3), ndi.gaussian_filter(pre, 3)
        c = c * (1 - .6 * gill - .3 * pre)[..., None]; hd = sstep(2240, 2330, X)[..., None]; c = c * (1 - .12 * hd)
        bl = sstep(2540, 2700, X)[..., None]; c = c * (1 - bl) + np.array([.10, .11, .13]) * (1 + .12 * g + .15 * f)[..., None] * bl
        ll = np.exp(-((V - .36 - .05 * np.sin(np.clip((X - 1500) / 700, 0, 1) * np.pi)) / .0035) ** 2) * (X < 2200); c = c * (1 - .25 * ll)[..., None]
        sc = np.clip(g, -1.5, 1.5) * .16 * (1 - hd[..., 0] * .6); return c, sc + .05 * f - 1.8 * gill - .9 * pre - .3 * ll
    def finskin(s, f, S, T, P):
        n = noise2(S.shape, 30, 60, 4); nm = f["name"]; a = np.ones_like(S)
        cnt = {"dorsal": 46, "tailtop": 15, "anal": 14, "pectoral": 11}.get(nm, 5); u = S * cnt; fr = u - np.floor(u); ray = np.exp(-((fr - .5) / .18) ** 2)
        if nm == "dorsal":
            c = np.array([.04, .075, .165]) * (1 + .1 * n)[..., None]; c = c * (.8 + .5 * ray)[..., None]; d = np.full(S.shape, 9.0); r = np.random.default_rng(2)
            for _ in range(120): x, y = r.uniform(.03, .97), r.uniform(.1, .9); d = np.minimum(d, np.hypot((S - x) / .0042, (T - y) / .026))
            sp = (1 - sstep(.6, 1.1, d))[..., None]; c = c * (1 - .6 * sp) + np.array([.02, .025, .06]) * .6 * sp; a = (T < .965 + .015 * (ray - .5)).astype(float)
        else:
            base = {"pectoral": (.14, .18, .23), "pelvic": (.06, .08, .13), "anal": (.16, .20, .27), "keel": (.05, .08, .13)}.get(nm, (.055, .075, .125)); c = np.array(base) * (1 + .07 * n + .22 * (ray - .5) * sstep(.05, .4, T))[..., None]; c = c * (1 - .2 * T)[..., None]
        return c, a, ray * (.9 if nm == "dorsal" else .35)
    return Fish(name="blue_marlin", body=body, fins=fins, skin=skin, finskin=finskin, length_px=3000, length=1.9, grip=(2660, 8), joints=[2080, 1730, 1390, 1070, 760, 440, 20], jaw_soft=70, bump=.9, gum=(.55, .42, .40), lip=(.11, .12, .14), detail=dict(nx=46, nu=9, nl=9, nm=10),
                eye=dict(x=2405, z=38, r=29, bulge=.35, pupil=.47, iris=(.30, .42, .52), iris2=(.08, .13, .22), ring=(.6, .7, .75), lid=(.05, .07, .11)))
