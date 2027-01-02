"""Scalloped hammerhead. Skin is generated."""
from fishkit import *


def hide(s, v, shape, seed=1):
    """Bronze grey above, white below, with faint blotches. v: 0 back to 1 belly."""
    n, f, g = noise2(shape, 220, seed, 4, (2, 1)), noise2(shape, 26, seed + 1, 5, (2.5, 1)), noise2(shape, 3.2, seed + 2, 2, (1.6, 1)); k = sstep(.50, .70, v + .03 * n + .010 * f)[..., None]
    up = np.array([.40, .385, .345]) * (1 + .055 * n + .045 * f + .05 * g)[..., None]; up = up * (.74 + .26 * sstep(0, .4, v))[..., None]
    return up * (1 - k) + np.array([.80, .79, .755]) * (1 + .018 * n + .02 * f + .02 * g)[..., None] * k, .10 * g + .05 * f


def foil(s, m):
    """The hammer: a wing across the nose, its top and underside each with their own piece of the picture."""
    b = s.body; lo = getattr(s, "_low", False); ny, nc = (9, 4) if lo else (33, 9); span = 455.0; q = np.linspace(-1, 1, ny); q = np.sign(q) * np.abs(q) ** .9; c = np.linspace(0, 1, nc); cz = s.foil_z
    for up in (1, -1):
        P, UV = [], []
        for t in q:
            a = abs(t); lead = s.lead(t); back = s.trail(t); th = 46 * (1 - .32 * a) * np.sqrt(max(0, 1 - a ** 30)); ex = lead + (back - lead) * c
            sec = np.sqrt(np.clip(c, 0, 1)) * np.sqrt(np.clip(1 - c ** 3, 0, 1)) * 1.18
            z = cz + 22 * a ** 2 + up * th * sec * (1.25 if up > 0 else .8) * (1 + .15 * np.exp(-(t / .2) ** 2))
            P += list(np.stack([ex, np.full(nc, t * span), z], -1)); cx, cy, cw, ch = s.cells["foil_top" if up > 0 else "foil_low"]
            UV += list(np.stack([np.full(nc, cx + cw * (.01 + .98 * (t + 1) / 2)), 1 - (cy + ch * (.02 + .96 * c))], -1))
        F = np.array(grid_faces(ny, nc)); P = np.array(P); r = P[F]
        if np.cross(r[:, 1] - r[:, 0], r[:, 2] - r[:, 0]).sum(0)[2] * up < 0: F = F[:, ::-1]
        m.add(P, UV, F, s.chain(P[:, 0]), "a_skin")
    # the two halves share their edge, so the shading runs round it
    A, C = m.parts[-2], m.parts[-1]; e = np.linalg.norm(A["P"] - C["P"], axis=1) < .01; n = A["N"] + C["N"]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); A["N"][e] = n[e]; C["N"][e] = n[e]


def make(ref):
    body = Body(top=[(500, 52), (620, 62), (800, 92), (1100, 150), (1450, 205), (1850, 235), (2150, 222), (2400, 180), (2600, 130), (2760, 92), (2880, 62), (2940, 30)], bot=[(500, -42), (620, -52), (800, -85), (1100, -145), (1450, -195), (1850, -220), (2150, -212), (2400, -172), (2600, -112), (2760, -56), (2880, -22), (2940, 4)],
                width=[(500, 30), (620, 44), (800, 62), (1100, 105), (1450, 155), (1850, 190), (2150, 190), (2400, 170), (2600, 148), (2760, 130), (2880, 96), (2940, 30)], power=[(500, 2), (2300, 2.05), (2940, 2.2)], tail_x=500)
    fins = [dict(name="dorsal", cell=(.24, .2), base=[(2040, 205), (1900, 215), (1690, 205)], edge=[(1625, 655), (1606, 656), (1596, 640)], mid=[(1905, 480), (1775, 430), (1690, 370)], thick=26, round=True, res=(9, 6)),
            dict(name="tailtop", cell=(.24, .2), base=[(690, 58), (560, 20), (500, -30)], edge=[(8, 620), (0, 610), (70, 520)], mid=[(360, 345), (300, 285), (372, 190)], thick=22, round=True, res=(9, 8)),
            dict(name="taillow", cell=(.16, .14), base=[(700, -50), (580, -20), (490, 20)], edge=[(322, -345), (312, -343), (330, -290)], mid=[(520, -215), (455, -170), (430, -80)], thick=20, round=True, res=(7, 5)),
            dict(name="dorsal2", cell=(.14, .12), base=[(960, 105), (900, 92), (820, 78)], edge=[(812, 198), (796, 182), (768, 128), (690, 100)], mid=[(900, 168), (840, 150), (765, 98)], thick=11, round=True, res=(6, 4)),
            dict(name="anal", cell=(.14, .12), base=[(985, -110), (900, -95), (800, -75)], edge=[(812, -222), (796, -202), (772, -142), (705, -98)], mid=[(910, -185), (845, -160), (765, -98)], thick=11, round=True, res=(6, 4)),
            dict(name="pectoral", cell=(.24, .14), base=[(2230, -110), (2110, -130), (1960, -135)], edge=[(1815, -480), (1795, -482), (1788, -466)], mid=[(2110, -325), (2000, -295), (1905, -255)], thick=22, round=True, paired=True, angle=58, bone=True, res=(8, 6)),
            dict(name="pelvic", cell=(.16, .12), base=[(1270, -130), (1190, -135), (1090, -125)], edge=[(1085, -290), (1066, -266), (1050, -218), (1005, -185)], mid=[(1195, -222), (1130, -208), (1050, -170)], thick=12, round=True, paired=True, angle=42, y=45, res=(6, 4)),
            dict(name="foil_top", cell=(.38, .1), base=[(0, 0), (1, 0)], edge=[(0, -1), (1, -1)], ghost=True), dict(name="foil_low", cell=(.38, .1), base=[(0, 0), (1, 0)], edge=[(0, -1), (1, -1)], ghost=True)]
    def skin(s, X, V, Z, isl):
        b = s.body; c, h = hide(s, V, X.shape); W = np.abs(b.y(X, V)); dark = np.zeros(X.shape)
        for i in range(5):   # gill slits, the last ones over the pectoral fin
            x = 2395 - i * 52; vv = (V - (.52 + .012 * i)) / (.088 - .007 * i); d = (X - x + 20 * vv ** 2) / (6.2 * np.sqrt(np.clip(1.05 - vv ** 2, .02, 1))); L = 1 - sstep(.8, 1.05, np.abs(vv)); dark += np.exp(-d ** 2) * L
            h = h + .9 * np.exp(-((X - x + 15) / 12) ** 2) * L
        c = c * (1 - .66 * np.clip(dark, 0, 1))[..., None]; h = h - 2.2 * np.clip(dark, 0, 1)
        low = (V > .72); xm = 2700 - 120 * (W / 112) ** 2; inm = low * (W < 112); gap = 13 * np.sqrt(np.clip(1 - (W / 112) ** 2, 0, 1)) + 2; d = X - xm
        mouth = inm * (np.abs(d) < gap); tooth = inm * (np.abs(d) < gap) * (np.abs(d) > gap * (.25 + .7 * np.abs(((W / 9.5) % 1) - .5) * 2)); c = np.where(mouth[..., None], np.array([.13, .05, .05]), c); c = np.where(tooth[..., None], np.array([.88, .86, .8]), c)
        fold = inm * np.exp(-((np.abs(d) - gap - 9) / 7) ** 2); c = c * (1 - .28 * fold)[..., None]; h = h - 2.5 * ndi.gaussian_filter(mouth.astype(float), 2) + .8 * fold
        ll = np.exp(-((V - .40 - .02 * np.sin(X / 300)) / .004) ** 2) * (X < 2350); return c * (1 - .12 * ll)[..., None], h
    def finskin(s, f, S, T, P):
        nm = f["name"]
        if nm.startswith("foil"):
            up = nm == "foil_top"; c, h = hide(s, np.full(S.shape, .28 if up else .95), S.shape, 11); y = (S * 2 - 1)
            if up: c = c * (.94 + .06 * np.cos(y * 3))[..., None]; e = sstep(.9, 1, T)[..., None] * 0
            else:
                edge = (1 - sstep(.02, .16, T + .012 * noise2(S.shape, 60, 3)))[..., None]; g, _ = hide(s, np.full(S.shape, .35), S.shape, 11); c = c * (1 - edge) + g * edge
                pores = (1 - sstep(.5, 1, _pores(S, T))) * (np.abs(y) < .9); c = c * (1 - .22 * pores)[..., None]; h = h - .5 * pores
                nos = np.exp(-((np.abs(y) - .80) / .05) ** 2 - ((T - .10) / .03) ** 2); c = c * (1 - .85 * nos)[..., None]; h = h - 2 * nos
            groove = np.exp(-((T - .06 - .02 * np.abs(y)) / .010) ** 2) * (np.abs(y) > .35) * (np.abs(y) < .88); c = c * (1 - .35 * groove)[..., None]; return c, np.ones_like(S), h - groove
        v = {"pectoral": .34, "pelvic": .36, "taillow": .42, "anal": .44}.get(nm, .22); c, h = hide(s, np.full(S.shape, v), S.shape, 15)
        if nm in ("pectoral", "pelvic") and f["face"]: c, h = hide(s, np.full(S.shape, .95), S.shape, 15)
        tip = sstep(.72, 1, T + .03 * noise2(S.shape, 50, 9))[..., None]; c = c * (1 - .5 * tip) + np.array([.07, .07, .075]) * .5 * tip; tr = sstep(.9, 1, S)[..., None]; c = c * (1 - .22 * tr); return c, np.ones_like(S), h
    for f in fins:
        if f["name"] in ("pectoral", "pelvic"): f["two_faced"] = True
    lead = lambda t: 3000 - 150 * abs(t) ** 2.2 - 26 * np.exp(-(t / .07) ** 2) - 16 * np.exp(-((abs(t) - .42) / .06) ** 2) - 14 * np.exp(-((abs(t) - .78) / .05) ** 2)
    trail = lambda t: 2735 - 20 * np.exp(-(t / .3) ** 2) + 30 * abs(t) ** 4 - 45 * np.clip((abs(t) - .8) / .2, 0, 1) ** 2
    ends = lambda sd: (lead(.985) * .5 + trail(.985) * .5 + 14)
    f = Fish(name="scalloped_hammerhead", body=body, fins=fins, skin=skin, finskin=finskin, extra=foil, lead=lead, trail=trail, foil_z=34, length_px=3000, length=1.5, grip=(2420, -60), joints=[2050, 1720, 1400, 1110, 850, 590, 20], throat_at=(2150, 2420, 2680), bump=1.0, body_v=.42, detail=dict(nx=44, nu=9, nl=9),
             eye=dict(at=[(ends(1), 56, 447)], normal=[.12, 1, .12], r=19, bulge=.7, pupil=.55, iris=(.34, .32, .24), iris2=(.18, .17, .14), ring=(.5, .48, .36), lid=(.13, .13, .125)))
    return f


def _pores(S, T):
    r = np.random.default_rng(4); d = np.full(S.shape, 9.0)
    for _ in range(170): x, y = r.uniform(.08, .92), r.uniform(.12, .55); d = np.minimum(d, np.hypot((S - x) / .0034, (T - y) / .0100))
    return d
