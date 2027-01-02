"""Atlantic mackerel. Skin is generated."""
from fishkit import *


def make(ref):
    T = [(420, 34), (560, 42), (800, 88), (1150, 170), (1500, 232), (1850, 262), (2150, 252), (2400, 212), (2600, 164), (2780, 112), (2900, 68), (2975, 24), (3000, 6)]; U = [(420, -34), (560, -42), (800, -92), (1150, -185), (1500, -252), (1850, -280), (2150, -268), (2400, -222), (2600, -172), (2780, -122), (2900, -82), (2985, -42), (3000, -30)]
    body = Body(top=T, bot=U, width=[(420, 18), (560, 30), (800, 62), (1150, 126), (1500, 172), (1850, 196), (2150, 192), (2400, 168), (2600, 138), (2780, 98), (2900, 64), (3000, 26)], power=2.05, tail_x=420, mouth=dict(upper=[(2760, -72), (2860, -44), (2940, -22), (2994, -8)], lower=[(2760, -72), (2860, -50), (2940, -30), (3000, -16)], round=3.2))
    fl = lambda x, d, s: dict(name=f"let{'a' if s > 0 else 'b'}{x}", base=[(x + 45, s * d), (x - 15, s * (d - 8))], edge=[(x - 30, s * (d + 46)), (x - 62, s * (d + 24))], thick=4, res=(3, 3))
    lets = [fl(x, d, s) for s in (1, -1) for x, d in ((1000, 128), (900, 106), (800, 84), (700, 62), (610, 46))]
    for i, f in enumerate(lets): f.update(cell=(.04, .04)) if i == 0 else f.update(share=lets[0]["name"])
    fins = [dict(name="tail", cell=(.28, .2), base=[(470, 24), (440, 0), (470, -24)], edge=[(20, 365), (150, 130), (235, 0), (150, -130), (20, -365)], mid=[(285, 215), (300, 80), (325, 0), (300, -80), (285, -215)], thick=9, res=(13, 7)),
            dict(name="dorsal", cell=(.24, .16), base=[(2130, 240), (1950, 248), (1720, 240)], edge=[(2000, 480), (1900, 420), (1700, 268)], thick=8, res=(10, 5)), dict(name="dorsal2", cell=(.16, .09), base=[(1290, 186), (1200, 168), (1060, 140)], edge=[(1185, 318), (1120, 250), (1010, 178)], thick=7, res=(6, 4)),
            dict(name="anal", cell=(.16, .09), base=[(1260, -200), (1180, -184), (1050, -152)], edge=[(1160, -330), (1095, -262), (995, -190)], thick=7, res=(6, 4)), dict(name="pectoral", cell=(.18, .12), base=[(2330, -10), (2310, -78)], edge=[(2040, 34), (2020, -10), (2110, -78)], thick=4, paired=True, angle=24, curl=8, bone=True, res=(6, 5)),
            dict(name="pelvic", cell=(.14, .1), base=[(2230, -252), (2150, -256)], edge=[(2040, -385), (1990, -350)], thick=4, paired=True, angle=16, y=45, res=(5, 4)), *lets]
    def skin(s, X, V, Z, isl):
        n, f, g = noise2(X.shape, 200, 61, 4, (3, 1)), noise2(X.shape, 18, 62, 4, (3, 1)), noise2(X.shape, 3.5, 63, 3, (4, 1)); v = V + .008 * n; k = sstep(.40, .52, v)[..., None]
        back = np.array([.075, .215, .235]) * (1 - sstep(.05, .38, V)[..., None]) + np.array([.15, .40, .36]) * sstep(.05, .38, V)[..., None]; belly = np.array([.80, .83, .82]) * (1 - .18 * np.exp(-((v - .56) / .05) ** 2))[..., None]; pearl = np.sin(X / 260 + 9 * V + n)[..., None] * sstep(.5, .6, V)[..., None]
        c = back * (1 - k) + (belly + np.array([.035, -.01, .025]) * pearl) * k
        u = (X + 30 * np.sin(V * 21 + .8 * np.sin(X / 170)) + 20 * n + 130 * V) / 88; bar = sstep(.10, .42, np.cos(u * 2 * math.pi) + .14 * f) * sstep(.02, .06, V + .02) * (1 - sstep(.37, .45, V + .03 * np.sin(u * math.pi * 1.7) + .012 * f)) * (1 - sstep(2420, 2560, X)); crown = sstep(2440, 2560, X) * (1 - sstep(.22, .36, V)) * (.55 + .12 * f)
        c = c * (1 - .82 * np.clip(bar + crown, 0, 1))[..., None] + np.array([.02, .045, .06]) * .82 * np.clip(bar + crown, 0, 1)[..., None]; c = c * (1 + .03 * n + .045 * f + .05 * g)[..., None]
        gx = 2385 + 60 - 120 * ((V - .55) / .38) ** 2; gill = ndi.gaussian_filter(np.exp(-((X - gx) / 8) ** 2) * sstep(.2, .32, V) * (1 - sstep(.86, .97, V)), 2); pre = ndi.gaussian_filter(np.exp(-((X - gx - 105) / 7) ** 2) * sstep(.36, .46, V) * (1 - sstep(.74, .86, V)), 2); c = c * (1 - .36 * gill - .14 * pre)[..., None]
        ll = np.exp(-((V - .44 - .012 * np.sin(X / 120)) / .0035) ** 2) * (X < 2350); return c * (1 - .25 * ll)[..., None], .25 * g + .1 * f - 1.2 * gill - .5 * pre - .3 * ll
    def finskin(s, f, S, T, P):
        n = noise2(S.shape, 24, 64, 4); cnt = {"tail": 26, "dorsal": 11, "dorsal2": 11, "anal": 11, "pectoral": 14, "pelvic": 6}.get(f["name"], 4); u = S * cnt; ray = np.exp(-((u - np.floor(u) - .5) / .2) ** 2)
        base = (.60, .60, .56) if f["name"] in ("anal", "pelvic") else (.22, .25, .25); c = np.array(base) * (.78 + .38 * ray + .05 * n)[..., None] * (1 - .25 * T)[..., None]; return c, (T < .955 + .03 * (ray - .5) + .008 * n).astype(float), ray * .8
    f = Fish(name="mackerel", body=body, fins=fins, skin=skin, finskin=finskin, length_px=3000, length=.42, grip=(2880, -70), joints=[2330, 1950, 1580, 1210, 850, 500, 20], jaw_soft=150, bump=1, detail=dict(nx=46, nu=9, nl=9), eye=dict(x=2735, z=30, r=42, bulge=.3, pupil=.44, iris=(.74, .72, .58), iris2=(.46, .48, .42), ring=(.9, .86, .66), lid=(.12, .16, .17)))
    f.style = "tuna_small"; f.jaw_open = 15; return f
