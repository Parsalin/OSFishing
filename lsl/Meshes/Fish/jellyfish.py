"""Spectral jellyfish: a ghostly moon jelly. Skin is generated; both faces want alpha blending and a little glow.
Five sectors of the bell each have a chain of bones: the rim, then the tentacles under it. mGroin: the arms in the middle."""
from fishkit import *
from moves import times, bump
CH = [["mTail1", "mTail2", "mTail3", "mTail4"], ["mSpine1", "mSpine2", "mTorso", "mSpine3"], ["mHipLeft", "mKneeLeft", "mAnkleLeft", "mFootLeft"], ["mHipRight", "mKneeRight", "mAnkleRight", "mFootRight"], ["mHindLimbsRoot", "mHindLimb1Left", "mHindLimb2Left", "mHindLimb3Left"]]
NAMES = ["mPelvis"] + [n for c in CH for n in c] + ["mGroin"]; I = {n: i for i, n in enumerate(NAMES)}
ANG = [2 * math.pi * k / 5 for k in range(5)]; R0, LEV = 430, (40, -150, -620, -1120)      # where each chain's bones sit


def sector(a):
    """How much each of the five sectors has at angle a."""
    d = (np.asarray(a)[..., None] - np.array(ANG) + math.pi) % (2 * math.pi) - math.pi; return np.clip(1 - np.abs(d) / (2 * math.pi / 5), 0, 1)


class Jelly(Fish):
    def __init__(s, **k):
        s.__dict__.update(name="spectral_jellyfish", length_px=2000, length=.95, grip=(0, 120), scale=.95 / 2000, fins=[], two_sided=False, body_v=0, bump=.6)
        s.cells = dict(bell=(0, 0, .5, .5), under=(.5, 0, .5, .5), arm=(0, .51, .45, .48), strand=(.47, .51, .06, .48))

    def rig(s):
        g = np.array([0, 0, s.grip[1]]); P = dict(mPelvis=np.zeros(3))
        for c, a in zip(CH, ANG):
            for n, z, r in zip(c, LEV, (R0, 640, 620, 600)): P[n] = (np.array([r * math.cos(a), r * math.sin(a), z]) - g) * s.scale
        P["mGroin"] = (np.array([0, 0, 40]) - g) * s.scale; return {n: P[n] for n in NAMES}

    def build(s, nx=46, **k):
        m = Mesh(); lv = 0 if nx > 30 else 1 if nx > 20 else 2 if nx > 10 else 3; na, nr = ((64, 13), (32, 7), (16, 4), (10, 3))[lv]
        for up in (True, False):
            c = s.cells["bell" if up else "under"]; P, UV, A, Q = [], [], [], []
            for i in range(nr + 1):
                r = (i / nr) ** .9
                for j in range(na + 1):
                    a = 2 * math.pi * j / na; lob = 1 + .022 * math.cos(16 * a) * r ** 8; x, y = math.cos(a), math.sin(a); R = 690 * r * lob; top = 40 + 400 * math.sqrt(max(0, 1 - (r * .97) ** 2.3)) - 75 * r ** 5
                    z = top if up else top - (150 * (1 - r ** 2) ** .8 + 1); P.append((R * x, R * y, z)); UV.append((c[0] + c[2] * (.5 + .485 * r * x), 1 - (c[1] + c[3] * (.5 - .485 * r * y)))); A.append(a); Q.append(r)
            P = np.array(P); F = np.array(grid_faces(nr + 1, na + 1)); q = P[F]
            if (np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]).sum(0)[2] > 0) != up: F = F[:, ::-1]
            W = np.zeros((len(P), len(NAMES))); k = sstep(.38, .95, np.array(Q)); S = sector(np.array(A)); W[:, 0] = 1 - k
            for t in range(5): W[:, I[CH[t][0]]] = k * S[:, t]
            m.add(P, UV, F, W, "a_skin")
        r = np.random.default_rng(8); c = s.cells["strand"]; n = (26, 20, 14, 10)[lv]; seg = (13, 7, 5, 4)[lv]
        for i in range(n):
            a = 2 * math.pi * (i + .5 * r.random()) / n; L = r.uniform(900, 1560); w1, w2 = r.uniform(0, 6.28, 2); t = np.linspace(0, 1, seg); z = 66 - L * t; rr = 668 - 60 * t + 34 * np.sin(t * 7 + w1) * t; aa = a + .07 * np.sin(t * 6 + w2) * t
            C = np.stack([rr * np.cos(aa), rr * np.sin(aa), z], -1); P, F, S = skin_hull(C, 8.5 * (1 - .75 * t), 3); W = np.zeros((len(P), len(NAMES))); zz = P[:, 2]; l = [1 - sstep(q - 130, q + 130, zz) for q in LEV[1:]]; lev = [1 - l[0], l[0] - l[1], l[1] - l[2], l[2]]; sc = sector(np.repeat(a, len(P)))
            for q in range(5):
                for e in range(4): W[:, I[CH[q][e]]] = sc[:, q] * lev[e]
            # no more than four bones on a point: the two nearest sectors, two levels
            m.add(P, np.stack([c[0] + c[2] * (.1 + .8 * S[:, 1]), 1 - (c[1] + c[3] * (.01 + .98 * S[:, 0]))], -1), F, top4(W), "b_fins")
        c = s.cells["arm"]; ns, nt = ((19, 4), (9, 3), (6, 2), (4, 2))[lv]
        for i in range(4):      # frilled arms, each a wavy ribbon seen from both sides
            a = math.pi / 4 + i * math.pi / 2; t = np.linspace(0, 1, ns); u = np.linspace(-1, 1, nt); T, U = np.meshgrid(t, u, indexing="ij"); wd = 120 * np.sin(np.pi * np.clip(T * .9 + .12, 0, 1)) ** .7 * (1 - .55 * T) + 8
            rad = 70 + 120 * np.sin(T * 2.2) + U * wd; sway = 46 * np.sin(T * 17 + i * 2) * np.abs(U) ** 1.2 + 60 * np.sin(T * 4 + i) * T; P = np.stack([rad * math.cos(a) - sway * math.sin(a), rad * math.sin(a) + sway * math.cos(a), 190 - 1080 * T], -1).reshape(-1, 3)
            UV = np.stack([c[0] + c[2] * (.02 + .96 * (U + 1) / 2), 1 - (c[1] + c[3] * (.01 + .98 * T))], -1).reshape(-1, 2); W = np.zeros((len(P), len(NAMES))); W[:, I["mGroin"]] = 1; F = np.array(grid_faces(ns, nt)); m.add(P, UV, F, W, "b_fins", weld=False); m.add(P, UV, F[:, ::-1], W, "b_fins", weld=False)
        for p in m.parts: p["W"] /= p["W"].sum(1, keepdims=True)
        return m

    def paint(s):
        N = s.TEX; col = np.zeros((N, N, 3)); col[:] = (.72, .86, .95); al = np.zeros((N, N)); h = np.zeros((N, N)); M = N // 2
        y, x = (np.mgrid[0:M, 0:M] + .5) / M - .5; r, a = np.hypot(x, y) / .485, np.arctan2(-y, x); n, f = noise2((M, M), 130, 1, 4), noise2((M, M), 12, 2, 4)
        aw = a + .03 * n; canal = np.exp(-(np.sin(aw * 16) / (.16 + .10 * r)) ** 2) * sstep(.30, .42, r) * (1 - sstep(.93, .97, r)); fork = np.exp(-(np.sin(aw * 32) / .22) ** 2) * sstep(.62, .78, r) * (1 - sstep(.93, .97, r)) * .6; rim = np.exp(-((r - .955) / .018) ** 2)
        gon = np.zeros((M, M))      # the four horseshoes
        for i in range(4):
            t = math.pi / 4 + i * math.pi / 2; X, Y = r * np.cos(a) - .235 * math.cos(t), r * np.sin(a) - .235 * math.sin(t); d = np.hypot(X, Y); q = (np.arctan2(Y, X) - t + math.pi) % (2 * math.pi) - math.pi; gon = np.maximum(gon, np.exp(-((d - .105 - .006 * np.sin(q * 15)) / .024) ** 2) * (np.abs(q) > .55))
        dots = np.clip(f - 1.1, 0, 1) * .5; glow = np.clip(.62 * canal + .5 * fork + .85 * rim + dots, 0, 1)[..., None]; base = np.array([.50, .70, .90]) * (1 + .05 * n[..., None]) * (.85 + .25 * r[..., None]); c = base * (1 - glow) + np.array([.90, .98, 1.0]) * glow; g = gon[..., None]; c = c * (1 - .85 * g) + np.array([.78, .62, .96]) * .85 * g
        A = np.clip(.30 + .22 * r ** 3 + .04 * n + .34 * glow[..., 0] + .5 * gon, 0, .95); col[:M, :M] = c; al[:M, :M] = A; h[:M, :M] = .5 * glow[..., 0]
        col[:M, M:] = c * .92; al[:M, M:] = np.clip(.16 + .25 * glow[..., 0] + .45 * gon, 0, .9)
        cx, cy, cw, ch = [int(v * N) for v in s.cells["arm"]]; yy, xx = np.mgrid[0:ch, 0:cw]; U, T = xx / cw * 2 - 1, yy / ch; n = noise2((ch, cw), 40, 5, 5, (1, 2)); fr = np.exp(-((np.abs(U) - .84) / .10) ** 2); c = np.array([.66, .76, .95]) * (1 + .10 * n)[..., None] + np.array([.16, .10, .04]) * fr[..., None]
        col[cy:cy + ch, cx:cx + cw] = c; al[cy:cy + ch, cx:cx + cw] = np.clip(.42 + .12 * n + .4 * fr + .2 * np.exp(-(U / .1) ** 2), 0, .95) * (1 - sstep(.90, .99, np.abs(U) + .05 * n)) * (1 - .55 * T)
        cx, cy, cw, ch = [int(v * N) for v in s.cells["strand"]]; T = (np.mgrid[0:ch, 0:cw][0]) / ch; bead = .5 + .5 * np.sin(T * 260); col[cy:cy + ch, cx:cx + cw] = np.array([.74, .86, 1.0]) * (.94 + .06 * bead)[..., None]; al[cy:cy + ch, cx:cx + cw] = (.66 + .07 * bead) * (1 - .55 * T)
        return np.clip(col, 0, 1), np.clip(al, 0, 1), h

    def textures(s, out, size=1024):
        col, al, h = s.paint(); k = s.TEX // size; box = lambda a: a.reshape(size, k, size, k, *a.shape[2:]).mean((1, 3)); Image.fromarray((np.dstack([box(col), box(al)]) * 255 + .5).astype("u1"), "RGBA").save(os.path.join(out, s.name + "_skin.png"), optimize=True)
        gy, gx = np.gradient(ndi.gaussian_filter(h, 2)); n = box(np.dstack([-gx * 2, gy * 2, np.ones_like(h)])); n /= np.linalg.norm(n, axis=2, keepdims=True); Image.fromarray(((n * .5 + .5) * 255 + .5).astype("u1"), "RGB").save(os.path.join(out, s.name + "_bumps.png"), optimize=True)

    def pose(s, rim, t1, t2, t3, arms=(0, 0), body=(0, 0, 0)):
        """Angles per sector, + bends outwards and up."""
        r = {"mPelvis": quat(*body)}
        for k, (c, a) in enumerate(zip(CH, ANG)):
            ax = (math.sin(a), -math.cos(a), 0)
            for n, v in zip(c, (rim, t1, t2, t3)): r[n] = turn(ax, v[k])
        r["mGroin"] = quat(pitch=arms[0], roll=arms[1]); return {n: r[n] for n in NAMES}

    def mount_pose(s): return s.pose([-8] * 5, [14, 6, 12, 4, 10], [-16, 10, -12, 14, -8], [12, -14, 10, -10, 14], (5, 4))

    def frames(s, J, P, W):
        w = 2 * math.pi; S = math.sin; out = dict(swim=[], held=[], flop=[])
        def beat(t, T): x = (t / T) % 1; return S(math.pi * min(1, x / .36) / 2) ** 2 if x < .36 else math.cos(math.pi * (x - .36) / .64 / 2) ** 2
        for t in times(8.0):      # squeeze quickly, open slowly, tentacles trailing behind
            T = 2.0; b, b1, b2, b3 = [beat(t - q + 4 * T, T) for q in (0, .22, .45, .7)]; d = [2.5 * S(w * t / 8 + 1.26 * k) for k in range(5)]
            out["swim"].append((t, s.pose([9 - 27 * b + v for v in d], [-6 + 24 * b1 + 2 * v for v in d], [4 - 13 * b2 + 1.5 * v for v in d], [3 - 12 * b3 - 2 * v for v in d], (4 * S(w * t / 8), 4 * S(w * t / 4)), (0, 2.5 * S(w * t / 8), 2 * S(w * t / 8 + 1.4))), np.array([0, 0, .022 * (beat(t - .3 + 8, T) - .5)])))
        for t in times(7.2):
            b = beat(t, 3.6) * .5; d = [S(w * t / 7.2 + 1.9 * k) for k in range(5)]; e = [S(w * t / 3.6 + 2.3 * k) for k in range(5)]
            out["held"].append((t, s.pose([-6 - 10 * b + 2 * v for v in d], [9 * b + 5 * v for v in d], [6 * v for v in e], [9 * v for v in d], (5 * S(w * t / 7.2), 5 * S(w * t / 3.6))), np.zeros(3)))
        base = None
        for t in times(5.0):      # stranded: collapsed flat, quivering and trying to pulse
            b = bump(t, .3, 1.3) + .7 * bump(t, 1.9, 2.8) + .45 * bump(t, 3.5, 4.3); q = [1.6 * S(w * t / .5 + 1.9 * k) * (.25 + b) for k in range(5)]
            r = s.pose([14 - 30 * b + v for v in q], [70 + 24 * b + 3 * v for v in q], [3 + 3 * S(w * t / 2.5 + k) for k in range(5)], [3 + 5 * S(w * t / 2.5 + 2 * k) for k in range(5)], (78, 6 * S(w * t / 2.5)), (0, 1.5 * S(w * t / 2.5), 0))
            z = skin_points(P, W, matrices(J, r))[:, 2].min(); base = base if base is not None else z; out["flop"].append((t, r, np.array([0, 0, base - z])))
        return out


def top4(W):
    i = np.argsort(-W, 1)[:, 4:]; W = W.copy(); np.put_along_axis(W, i, 0, 1); return W


def make(ref): return Jelly()
