"""Snapping turtle. Skin is generated. The neck, head and tail are a Body like a fish's; the shell and legs are added."""
from fishkit import *
from moves import times, bump
NAMES = ["mPelvis", "mTail1", "mTail2", "mTail3", "mSpine1", "mSpine2", "mTorso", "mSpine3", "mHindLimbsRoot"] + [f"mHindLimb{i}{s}" for s in ("Left", "Right") for i in (1, 2, 3)] + [f"{a}{s}" for s in ("Left", "Right") for a in ("mHip", "mKnee", "mAnkle")]
I = {n: i for i, n in enumerate(NAMES)}
FRONT = [(1930, 330, -10), (2070, 560, -40), (2190, 665, -165), (2250, 690, -225), (2345, 715, -250)]; REAR = [(1060, 330, -20), (1000, 560, -50), (860, 655, -175), (810, 675, -225), (715, 700, -250)]
RX = [(125, 110), (112, 100), (80, 78), (82, 52), (66, 24)]


def scutes(x, y):
    """Shell plates: x, y in -1..1. Returns seam distance, distance from the plate's middle, plate number."""
    C = [(a, 0) for a in (.72, .37, 0, -.38, -.74)] + [(a, s * b) for s in (1, -1) for a, b in ((.52, .46), (.16, .55), (-.22, .55), (-.58, .44))] + [(.985 * math.cos(t), .985 * math.sin(t)) for t in np.arange(25) * 2 * math.pi / 25 + .12]
    C = np.array(C); w = np.r_[np.full(13, .0), np.full(25, -.185)]; d = np.stack([np.hypot(x - a, (y - b) * (1.0 if i > 4 else .92)) - q for i, ((a, b), q) in enumerate(zip(C, w))]); o = np.sort(d, 0); k = d.argmin(0); return o[1] - o[0], o[0] + np.where(k > 12, -.185, 0) + .0, k


def leather(shape, seed, cell=17):
    """Warty hide: colour and height."""
    n, f = noise2(shape, 150, seed, 4), noise2(shape, 12, seed + 1, 4); r = np.random.default_rng(seed); yy, xx = np.mgrid[0:shape[0], 0:shape[1]]; gy, gx = np.floor(yy / cell).astype(int), np.floor(xx / cell).astype(int); J = r.random((gy.max() + 4, gx.max() + 4, 2)); F = np.full(shape, 9.0); G = F.copy()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1): j = J[gy + a + 1, gx + b + 1]; d = np.hypot(yy / cell - gy - a - j[..., 0], xx / cell - gx - b - j[..., 1]); G = np.minimum(G, np.maximum(F, d)); F = np.minimum(F, d)
    k = np.clip((G - F) * 2.2, 0, 1); c = np.array([.265, .235, .175]) * (1 + .15 * n + .10 * f)[..., None] * (.62 + .45 * k)[..., None]; return c, k * 1.3 + .1 * f


class Turtle(Fish):
    min_nx = 20; jaw_bone = I["mSpine3"]

    def chain(s, x):
        x = np.asarray(x, float); W = np.zeros((len(x), len(NAMES))); t = [1 - sstep(a - 110, a + 110, x) for a in (820, 540, 270)]; h = [sstep(a - 80, a + 80, x) for a in (2130, 2320, 2500)]
        W[:, I["mTail1"]], W[:, I["mTail2"]], W[:, I["mTail3"]] = t[0] - t[1], t[1] - t[2], t[2]; W[:, I["mSpine1"]], W[:, I["mSpine2"]], W[:, I["mTorso"]] = h[0] - h[1], h[1] - h[2], h[2]; W[:, 0] = 1 - t[0] - h[0]; return np.clip(W, 0, 1)

    def rig(s):
        g = np.array([s.grip[0], 0, s.grip[1]]); P = dict(mPelvis=g, mTail1=(820, 0, -40), mTail2=(540, 0, -50), mTail3=(270, 0, -60), mSpine1=(2130, 0, -35), mSpine2=(2320, 0, -30), mTorso=(2500, 0, 0), mSpine3=(2640, 0, -20), mHindLimbsRoot=(1900, 0, 0))
        for sd, k in (("Left", 1), ("Right", -1)):
            for i in range(3): P[f"mHindLimb{i+1}{sd}"] = np.array(FRONT[i]) * [1, k, 1]; P[("mHip", "mKnee", "mAnkle")[i] + sd] = np.array(REAR[i]) * [1, k, 1]
        return {n: (np.array(P[n], float) - g) * s.scale for n in NAMES}

    def pose(s, legs=(0, 0, 0, 0), lift=(0, 0, 0, 0), knee=(0, 0, 0, 0), head=0, nod=0, jaw=0, tail=0, body=(0, 0, 0)):
        """legs: front left, front right, rear left, rear right; + swings forward."""
        r = {n: (1.0, 0, 0, 0) for n in NAMES}; r["mPelvis"] = quat(*body); r["mSpine1"] = quat(yaw=head * .3, pitch=nod * .5); r["mSpine2"] = quat(yaw=head * .35, pitch=nod * .2); r["mTorso"] = quat(yaw=head * .35, pitch=-nod * .7); r["mSpine3"] = quat(pitch=jaw)
        for i in (1, 2, 3): r[f"mTail{i}"] = quat(yaw=tail * (.6 + .2 * i))
        for i, (up, lo, ft) in enumerate((("mHindLimb1Left", "mHindLimb2Left", "mHindLimb3Left"), ("mHindLimb1Right", "mHindLimb2Right", "mHindLimb3Right"), ("mHipLeft", "mKneeLeft", "mAnkleLeft"), ("mHipRight", "mKneeRight", "mAnkleRight"))):
            k = 1 if i % 2 == 0 else -1; r[up] = quat(yaw=-k * legs[i], roll=k * lift[i]); r[lo] = quat(yaw=-k * knee[i], roll=-k * lift[i] * .5); r[ft] = quat(yaw=-k * knee[i] * .5)
        return r

    def mount_pose(s): return s.pose(legs=(18, -8, -12, 14), knee=(8, 0, 0, 6), head=14, nod=-16, jaw=26, tail=14)

    def frames(s, J, P, W):
        out = dict(swim=[], held=[], flop=[]); floor = P[:, 2].min(); S = math.sin; w = 2 * math.pi
        for t in times(7.2):      # a slow paddle, opposite legs together
            a = w * t / 2.4; st = [S(a), S(a + math.pi), S(a + math.pi), S(a)]; c = [math.cos(a), -math.cos(a), -math.cos(a), math.cos(a)]
            out["swim"].append((t, s.pose([24 * v for v in st], [8 * max(0, v) for v in c], [14 * S(a + p - .8) for p in (0, math.pi, math.pi, 0)], head=5 * S(w * t / 7.2), nod=-4, jaw=2, tail=7 * S(a), body=(1.2 * S(a), 0, 1.5 * S(a))), np.zeros(3)))
        for t in times(6.4):
            b = w * t / 1.6; e = .35 + .65 * bump(t, 2.2, 5.0); g = bump(t, .5, 1.5) + bump(t, 3.0, 3.6) + bump(t, 3.9, 4.5)
            out["held"].append((t, s.pose([20 * e * S(b), 20 * e * S(b + 2.6), 18 * e * S(b + 3.4), 18 * e * S(b + .7)], [7 * e * S(b + 1)] * 4, [12 * e * S(b + p) for p in (4, 1, 2, 5)], head=20 * S(w * t / 6.4), nod=-10 * e, jaw=24 * min(1, g), tail=11 * S(w * t / 3.2)), np.zeros(3)))
        for t in times(5.2):      # scrabbling on the ground, rocking, with two snaps
            e = .15 + .85 * (bump(t, .1, 2.2) + bump(t, 2.9, 4.6)); b = w * t / .65; sn = bump(t, 1.0, 1.5) + bump(t, 3.5, 4.0)
            r = s.pose([17 * e * S(b), 17 * e * S(b + math.pi), 15 * e * S(b + math.pi), 15 * e * S(b)], [12 * e * max(0, math.cos(b)), 12 * e * max(0, -math.cos(b)), 10 * e * max(0, -math.cos(b)), 10 * e * max(0, math.cos(b))], head=22 * S(w * t / 2.6) * e, nod=-12 * sn, jaw=26 * bump(t, .8, 1.35) + 26 * bump(t, 3.3, 3.85), tail=16 * S(w * t / 1.3) * e, body=(4 * e * S(b / 2), -3 * sn, 5 * e * S(b / 2 + 1)))
            z = skin_points(P, W, matrices(J, r))[:, 2].min(); out["flop"].append((t, r, np.array([0, 0, floor - z])))
        return out


def shell(s, m):
    lo = s._low; na, nr = (14, 4) if lo else (50, 15); cx, hx, hy = 1480, 720, 585
    for up in (True, False):
        c = s.cells["shell" if up else "belly"]; P, UV = [], []
        for i in range(nr + 1):
            r = (i / nr) ** .85
            for j in range(na + 1):
                t = 2 * math.pi * j / na; x, y = r * math.cos(t), r * math.sin(t); saw = 1 + (.028 * abs(math.sin(t * 6.5)) * sstep(-.2, -.7, math.cos(t)) if False else .03 * abs(math.sin(t * 6.25 + .2)) * float(sstep(.2, .8, -math.cos(t))) * float(sstep(.8, 1, r)))
                X, Y = cx + hx * x * saw * (1 if x < 0 else .97), hy * y * saw * (1 + .05 * x)
                if up:
                    Z = -45 + 345 * (1 - r ** 2.6) ** .62 + 30 * r ** 6; keel = sum(h * math.exp(-((y - a) / .075) ** 2) for a, h in ((0, 20), (.44, 15), (-.44, 15))) * (1 - r ** 4); Z += keel * (.5 + .5 * abs(math.cos((x + .18) * 8.6)))
                else: Z = -15 - 125 * (1 - r ** 2.2) ** .8
                P.append((X, Y, Z)); UV.append((c[0] + c[2] * (.5 + .485 * x), 1 - (c[1] + c[3] * (.5 - .485 * y))))
        P = np.array(P); F = np.array(grid_faces(nr + 1, na + 1)); q = P[F]
        if (np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]).sum(0)[2] > 0) != up: F = F[:, ::-1]
        W = np.zeros((len(P), len(NAMES))); k = .9 * sstep(1750, 2050, P[:, 0]); W[:, 0] = 1 - k; W[:, I["mHindLimbsRoot"]] = k; m.add(P, UV, F, W, "a_skin")
    c = s.cells["leg"]; hc = s.cells["claw"]
    for side, sd in ((1, "Left"), (-1, "Right")):
        for path, names, nclaw in ((FRONT, [f"mHindLimb{i}{sd}" for i in (1, 2, 3)], 5), (REAR, [a + sd for a in ("mHip", "mKnee", "mAnkle")], 4)):
            n = 6 if lo else 17; C = polyline(np.array(path) * [1, side, 1], n); u = np.linspace(0, 1, n); D = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.array(path, float), axis=0), axis=1))]; D /= D[-1]; R = PchipInterpolator(D, np.array(RX, float))(u)
            P, F, S = skin_hull(C, R, 6 if lo else 14); W = np.zeros((len(P), len(NAMES))); a, b = sstep(D[1] - .12, D[1] + .12, S[:, 0]), sstep(D[2] - .10, D[2] + .10, S[:, 0]); base = .0
            W[:, I[names[0]]], W[:, I[names[1]]], W[:, I[names[2]]] = 1 - a, a - b, b; m.add(P, np.stack([c[0] + c[2] * (.01 + .98 * S[:, 0]), 1 - (c[1] + c[3] * (.01 + .98 * S[:, 1]))], -1), F, W, "b_fins")
            # the toe end, closed
            o = (n - 1) * (S.shape[0] // n); ring = P[o:]; k = len(ring); Q = np.r_[ring, [C[-1] + (C[-1] - C[-2]) * .25]]; G = np.array([(j, (j + 1) % k, k) for j in range(k - 1)]); t = Q[G]
            if np.einsum("ij,ij->", np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), np.repeat([C[-1] - C[-2]], len(G), 0)) < 0: G = G[:, ::-1]
            Wf = np.zeros((k + 1, len(NAMES))); Wf[:, I[names[2]]] = 1; m.add(Q, np.tile([[c[0] + c[2] * .97, 1 - (c[1] + c[3] * .5)]], (k + 1, 1)), G, Wf, "b_fins")
            if nx_far(s): continue
            d = C[-1] - C[-3]; d[2] = 0; d /= np.linalg.norm(d); acr = np.array([-d[1], d[0], 0])
            for j in range(nclaw):
                v = (j - (nclaw - 1) / 2) / ((nclaw - 1) / 2); o = C[-1] + acr * v * R[-1, 0] * .8 - d * 14 * v * v; dr = d + acr * v * .35; K = np.array([o - d * 12 + [0, 0, 6], o + dr * 45 + [0, 0, 8], o + dr * 88 + [0, 0, -14]])
                P, F, S = skin_hull(K, [15, 10.5, 1.5], 3 if lo else 5); Wf = np.zeros((len(P), len(NAMES))); Wf[:, I[names[2]]] = 1; m.add(P, np.stack([hc[0] + hc[2] * (.1 + .8 * S[:, 0]), 1 - (hc[1] + hc[3] * (.1 + .8 * S[:, 1]))], -1), F, Wf, "b_fins")
def nx_far(s): return s._far


def make(ref):
    body = Body(top=[(0, -62), (300, -25), (700, 30), (900, 60), (1500, 90), (2100, 62), (2300, 48), (2430, 84), (2580, 150), (2740, 146), (2875, 90), (2965, 30), (3000, -6)], bot=[(0, -76), (300, -92), (700, -112), (900, -125), (1500, -120), (2100, -128), (2300, -112), (2480, -128), (2700, -130), (2900, -92), (2985, -50), (3000, -46)],
                width=[(0, 6), (300, 30), (700, 78), (900, 110), (1500, 200), (2100, 190), (2300, 140), (2420, 160), (2560, 222), (2700, 200), (2860, 120), (2950, 64), (3000, 36)], power=2.15, tail_x=0, mouth=dict(upper=[(2660, -28), (2800, -14), (2930, -10), (3000, -34)], lower=[(2660, -28), (2800, -19), (2930, -22), (2978, -30)], round=4))
    g = lambda n, w, h: dict(name=n, cell=(w, h), base=[(0, 0), (1, 0)], edge=[(0, 1), (1, 1)], ghost=True)
    def skin(s, X, V, Z, isl):
        c, h = leather(X.shape, 3, 15); low = sstep(.52, .8, V)[..., None]; c = c * (1 - low) + (c * 1.25 + np.array([.16, .14, .09])) * low; hd = sstep(2450, 2600, X)[..., None]; c = c * (1 + .12 * hd)
        beak = sstep(2860, 2930, X)[..., None]; n = noise2(X.shape, 30, 9, 4, (1, 4)); c = c * (1 - .7 * beak) + np.array([.40, .34, .22]) * (1 + .1 * n)[..., None] * .7 * beak; h = h * (1 - .8 * beak[..., 0])
        rid = np.exp(-(V / .06) ** 2) * (X < 820) * (.5 + .5 * np.cos(X / 20)); c = c * (1 - .3 * rid)[..., None]; st = np.exp(-((V - .36 - .05 * np.sin(X / 90)) / .018) ** 2) * sstep(2500, 2600, X) * (1 - sstep(2780, 2850, X)); return c + .14 * st[..., None], h + 2 * rid
    def finskin(s, f, S, T, P):
        nm = f["name"]; sh = S.shape
        if nm in ("shell", "belly"):
            x, y = (S - .5) / .485, (T - .5) / .485; n, g2, k = noise2(sh, 120, 5, 5), noise2(sh, 9, 6, 3), noise2(sh, 40, 7, 4)
            if nm == "shell":
                seam, d, i = scutes(x + .006 * k, y + .006 * n); an = np.arctan2(y, x); ring = .5 + .5 * np.sin((d + .006 * k) * 190); groove = 1 - sstep(.0, .022, seam); rad = noise2(sh, 10, 8, 3, (4, 1))
                c = np.array([.225, .185, .115]) * (1 + .17 * n + .11 * k + .07 * g2 + .10 * (ring - .5))[..., None]; moss = np.clip(noise2(sh, 90, 11, 5) - .25, 0, 1)[..., None]; c = c * (1 - .42 * moss) + np.array([.17, .20, .075]) * (1 + .15 * g2)[..., None] * .42 * moss
                c = c * (1 - .62 * groove)[..., None]; c = c * (.86 + .3 * sstep(.25, 0, d))[..., None]; return c, np.ones(sh), ring * .22 + .5 * g2 * .5 - 2.6 * groove + .25 * rad
            c = np.array([.56, .47, .30]) * (1 + .1 * n + .05 * g2)[..., None]; sm = np.minimum(abs(y), np.minimum(abs(x - .35), np.minimum(abs(x), abs(x + .4)))); gr = 1 - sstep(0, .014, sm); e = sstep(.72, .95, np.hypot(x, y))[..., None]; l, lh = leather(sh, 21); return (c * (1 - .5 * gr)[..., None]) * (1 - e) + l * 1.2 * e, np.ones(sh), .3 * g2 - 2 * gr + lh * e[..., 0]
        if nm == "claw": return np.array([.22, .18, .13]) * (1.25 - .7 * S)[..., None] + .05, np.ones(sh), 0 * S
        c, h = leather(sh, 13, 19); return c, np.ones(sh), h * 1.2
    t = Turtle(name="snapping_turtle", body=body, fins=[g("shell", .37, .30), g("belly", .37, .30), g("leg", .37, .17), g("claw", .05, .05)], skin=skin, finskin=finskin, extra=shell, length_px=3000, length=.78, grip=(1480, 40), joints=[0] * 7, jaw_soft=70, body_v=.30, gum=(.70, .50, .46), lip=(.4, .33, .22), detail=dict(nx=54, nu=8, nl=8, nm=8),
               eye=dict(x=2835, z=72, r=25, bulge=.5, pupil=.34, iris=(.50, .42, .20), iris2=(.22, .17, .08), ring=(.62, .55, .3), lid=(.12, .10, .07))); t.fins_done = True; return t
