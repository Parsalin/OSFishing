"""Builds a rigged fish (animesh) from outlines and a skin. See README.md.

Everything is worked out in "px": the units of the picture or sketch the fish was
measured from, x towards the head, z up. +X is the way the fish faces in-world.
The skeleton is the normal SL/OpenSim one, its tail bones moved into the fish:
  mPelvis  the head, and the point that is held (the object's own position)
  mTail1-6 the body back to the tail fin      mGroin  the lower jaw
  mHipLeft / mHipRight  the pectoral fins
All bones hang straight off mPelvis, so none sits in between without weights.
"""
import json, os, struct, math
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.interpolate import PchipInterpolator

BONES = ["mPelvis", "mTail1", "mTail2", "mTail3", "mTail4", "mTail5", "mTail6", "mGroin", "mHipLeft", "mHipRight"]
PARENT = {"mTail1": "mPelvis", "mTail2": "mTail1", "mTail3": "mTail2", "mTail4": "mTail3", "mTail5": "mTail4",
          "mTail6": "mTail5", "mGroin": "mPelvis", "mHipLeft": "mPelvis", "mHipRight": "mPelvis"}
B = {n: i for i, n in enumerate(BONES)}
# more of the real skeleton, for the turtle and the jellyfish
for _a, _b in (("mKnee", "mHip"), ("mAnkle", "mKnee"), ("mFoot", "mAnkle"), ("mToe", "mFoot"), ("mHindLimb2", "mHindLimb1"), ("mHindLimb3", "mHindLimb2"), ("mHindLimb4", "mHindLimb3")):
    for _s in ("Left", "Right"): PARENT[_a + _s] = _b + _s
PARENT.update({"mHindLimbsRoot": "mPelvis", "mHindLimb1Left": "mHindLimbsRoot", "mHindLimb1Right": "mHindLimbsRoot", "mSpine1": "mPelvis", "mSpine2": "mSpine1", "mTorso": "mSpine2", "mSpine3": "mTorso"})


def curve(pts):
    p = np.array(sorted(pts), float)
    f = PchipInterpolator(p[:, 0], p[:, 1], extrapolate=False)
    return lambda x: f(np.clip(x, p[0, 0], p[-1, 0]))


def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def polyline(pts, n):
    """n points evenly spread along a smooth line through pts."""
    p = np.array(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    f = PchipInterpolator(d, p) if len(p) > 2 else (lambda q: np.stack([np.interp(q, d, p[:, k]) for k in range(p.shape[1])], -1))
    return f(np.linspace(0, d[-1], n))


def noise2(shape, cell, seed, octaves=4, stretch=(1, 1)):
    """Smooth noise about 0, unit spread; cell in texels."""
    r = np.random.default_rng(seed); out = np.zeros(shape); a = 1.0
    for _ in range(octaves):
        c = (max(1.01, cell * stretch[1]), max(1.01, cell * stretch[0]))
        g = r.standard_normal((int(shape[0] / c[0]) + 4, int(shape[1] / c[1]) + 4))
        yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
        out += a * ndi.map_coordinates(g, [yy / c[0] + 1, xx / c[1] + 1], order=3, mode="reflect")
        a *= .5; cell /= 2
    return out / out.std()


class Body:
    """The body as rings. v runs 0 (back) to 1 (belly) down one side."""
    def __init__(s, top, bot, width, mid=None, power=2.0, mouth=None, tail_x=None, flat=None):
        s.top, s.bot, s.w = curve(top), curve(bot), curve(width)
        s.mid = curve(mid) if mid else (lambda x: (s.top(x) + s.bot(x)) / 2)
        s.n = curve(power) if isinstance(power, list) else (lambda x: np.full(np.shape(x), float(power)))
        s.mouth = mouth; s.x0 = tail_x if tail_x is not None else min(p[0] for p in top)
        s.x1 = max(p[0] for p in top)
        s.flat = flat      # flatfish: (left, right) share of the width
        if mouth:
            s.mu, s.ml = curve(mouth["upper"]), curve(mouth["lower"])
            s.xc, s.xu, s.xl = mouth["upper"][0][0], mouth["upper"][-1][0], mouth["lower"][-1][0]

    def z(s, x, v):
        c = np.cos(np.pi * np.clip(v, 0, 1)); e = 2 / s.n(x); m = s.mid(x)
        k = np.sign(c) * np.abs(c) ** e
        return np.where(k > 0, m + (s.top(x) - m) * k, m + (m - s.bot(x)) * k)

    def y(s, x, v):
        return s.w(x) * np.clip(np.sin(np.pi * np.clip(v, 0, 1)), 0, 1) ** (2 / s.n(x))

    def v_at(s, x, z):
        m = s.mid(x); k = np.where(z > m, (z - m) / np.maximum(s.top(x) - m, 1e-6), (z - m) / np.maximum(m - s.bot(x), 1e-6))
        k = np.clip(k, -1, 1); return np.arccos(np.sign(k) * np.abs(k) ** (s.n(x) / 2)) / np.pi


class Mesh:
    def __init__(s): s.parts = []

    def add(s, P, UV, F, W, mat, weld=True):
        """P n*3 px, UV n*2 (0..1, v up), F list of tris, W n*bones."""
        P = np.asarray(P, float); F = np.asarray(F, int)
        a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
        fn = np.cross(b - a, c - a); ok = np.linalg.norm(fn, axis=1) > 1e-7
        F, fn = F[ok], fn[ok]
        key = np.unique(np.round(P, 3), axis=0, return_inverse=True)[1].ravel() if weld else np.arange(len(P))
        N = np.zeros((key.max() + 1, 3))
        for k in range(3): np.add.at(N, key[F[:, k]], fn)
        N = N[key]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        s.parts.append(dict(P=P, UV=np.asarray(UV, float), F=F, W=np.asarray(W, float), N=N, mat=mat))

    def merged(s, mat=None):
        ps = [p for p in s.parts if mat is None or p["mat"] == mat]; o = 0; out = {k: [] for k in "P UV W N".split()}; F = []
        for p in ps:
            for k in out: out[k].append(p[k])
            F.append(p["F"] + o); o += len(p["P"])
        r = {k: np.concatenate(v) for k, v in out.items()}; r["F"] = np.concatenate(F); return r


def grid_faces(nr, nc, flip=False):
    F = []
    for i in range(nr - 1):
        for j in range(nc - 1):
            a, b, c, d = i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j
            F += [(a, b, c), (a, c, d)] if not flip else [(a, c, b), (a, d, c)]
    return F


class Fish:
    """name, body, fins, eye, joints (7 x: start of mTail1..6 and the tail's end), grip (x,z), length (m)."""
    TEX = 2048

    def __init__(s, **k):
        s.__dict__.update(dict(fins=[], eye=None, two_sided=False, extra=None, jaw_soft=60, pect_soft=.25), **k)
        s.scale = s.length / s.length_px
        # picture layout: body across the top, then fins, eye and mouth packed below
        s.body_v = getattr(s, "body_v", .5 if not s.two_sided else .33)
        s.cells = {}; x = 0; y = s.body_v * (2 if s.two_sided else 1) + .01; h = 0
        for f in s.fins:
            if f.get("share"): continue
            w, hh = f["cell"]
            if x + w * (2 if f.get("two_faced") else 1) > 1.0001: x = 0; y += h + .01; h = 0
            s.cells[f["name"]] = (x, y, w, hh); x += w + .008; h = max(h, hh)
            if f.get("two_faced"): s.cells[f["name"] + "_b"] = (x, y, w, hh); x += w + .008
        s.cells["eye"] = (1 - .1, 1 - .1, .1, .1); s.cells["mouth"] = (1 - .21, 1 - .1, .1, .1)
        assert y + h <= 1.0001 - 0, ("picture full", y + h)
        for n, (cx, cy, w, hh) in s.cells.items():
            if n not in ("eye", "mouth"): assert cy + hh <= .899 or cx + w <= .785, ("cell over the eye", n, cx, cy, w, hh)

    # ---- weights
    def chain(s, x):
        x = np.asarray(x, float); J = s.joints; W = np.zeros((len(x), len(BONES)))
        # each joint bends over a stretch around it, so bends are round
        cum = [np.ones(len(x))]
        for i in range(6):
            back = (J[i] - J[i + 1]) * .55; front = ((J[i - 1] - J[i]) if i else (J[0] - J[1])) * .55
            cum.append(1 - sstep(J[i] - back, J[i] + front, x))
        for i in range(7): W[:, i] = cum[i] - (cum[i + 1] if i < 6 else 0)
        return np.clip(W, 0, 1)

    def jaw(s, W, x, amount):
        """Moves `amount` (0..1) of the weight to the jaw."""
        W = W * (1 - amount[:, None]); W[:, s.jaw_bone] += amount; return W
    jaw_bone = B["mGroin"]

    def throat(s, W, x, v):
        a, c, d = s.throat_at; k = .75 * sstep(a, c, x) * (1 - sstep(c + .6 * (d - c), d, x)) * sstep(.7, .92, v); return s.jaw(W, x, k)

    # ---- geometry
    def build(s, nx=46, nu=9, nl=9, nm=9, fin=(14, 5), eye=(14, 4)):
        b, m = s.body, Mesh(); s.mesh = m; mo = b.mouth
        xs = s.stations(nx)
        def vm(x):       # where the two halves of a side meet: the mouth line, settling behind it
            if not mo: return np.full(np.shape(x), .5)
            v0 = float(b.v_at(b.xc, b.mu(b.xc))); k = sstep(b.xc - 2.2 * (b.xl - b.xc), b.xc, x); return .5 * (1 - k) + v0 * k
        def half(x, lo, hi, cnt, taper):
            V = lo[:, None] + (hi - lo)[:, None] * np.linspace(0, 1, cnt + 1)[None]
            X = np.repeat(x[:, None], cnt + 1, 1); return X, V, b.y(X, V) * taper[:, None], b.z(X, V)
        for side in (1, -1):
            island = 1 if (s.two_sided and side < 0) else 0
            def put(X, V, Y, Z, jaw=None):
                wf = 1.0 if b.flat is None else b.flat[0 if side > 0 else 1]
                P = np.stack([X, side * Y * wf, Z], -1).reshape(-1, 3)
                u = (X - b.x0) / (b.x1 - b.x0); v = (V + island) * s.body_v
                UV = np.stack([.004 + .992 * u, 1 - np.clip(v, (island + .004) * s.body_v, (island + .996) * s.body_v)], -1).reshape(-1, 2)
                W = s.chain(P[:, 0])
                if not mo and hasattr(s, "throat_at"): W = s.throat(W, P[:, 0], V.ravel())
                if jaw is not None: W = s.jaw(W, P[:, 0], s.jaw_amount(P[:, 0], (V - jaw[:, None]).ravel()))
                m.add(P, UV, grid_faces(*X.shape, flip=side > 0), W, "a_skin")      # front of every face outward: viewers do not draw the back
            V0 = vm(xs); one = np.ones(len(xs))
            # both halves go into one grid so the shading runs through
            a = half(xs, 0 * V0, V0, nu, one); c = half(xs, V0, 0 * V0 + 1, nl, one)
            put(*[np.concatenate([p, q[:, 1:]], 1) for p, q in zip(a, c)], jaw=V0 if mo else None)
            if mo:
                t = np.linspace(0, 1, nm + 1) ** .8
                for up in (True, False):
                    tip = b.xu if up else b.xl; x = b.xc + t * (tip - b.xc)
                    vmth = b.v_at(x, (b.mu if up else b.ml)(x)); vmth[0] = vm(np.array([b.xc]))[0]
                    tap = np.sqrt(np.clip(1 - t ** mo.get("round", 3.0), 0, 1)) * 1.0
                    q = half(x, 0 * vmth, vmth, nu, tap) if up else half(x, vmth, 0 * vmth + 1, nl, tap)
                    put(*q, jaw=None if up else vmth)
        if mo: s.mouth_inside(m, nm, vm)
        # close the tail end
        s._low = nx < 30; s._far = nx < 20
        for f in [f for f in s.fins if not f.get("ghost")]: 
            r = f.get("res") or fin; k = min(1, nx / 44) if s._low else 1
            s.fin(m, f, max(3, round(r[0] * k)), max(2 + (f.get("round") is not None and nx > 10), round(r[1] * k)))
        if s.eye: s.eyes(m, *eye)
        if s.extra: s.extra(s, m)
        for p in m.parts:
            p["W"] = p["W"] / p["W"].sum(1, keepdims=True)
        return m

    def stations(s, nx):
        b = s.body; end = b.xc if b.mouth else b.x1
        t = np.linspace(0, 1, max(nx, getattr(s, "min_nx", 0))); x = b.x0 + (end - b.x0) * t
        if not b.mouth:    # crowd towards a round nose
            x = b.x0 + (end - b.x0) * (1 - (1 - t) ** 1.25 * 1.0); x[0] = b.x0
        return x

    def jaw_amount(s, x, below):
        """How much of a point goes with the jaw. below: how far under the mouth line it is, in v.
        The corner of the mouth stays with the head; a little forward of it the whole lip goes."""
        b = s.body; L = b.xl - b.xc; a = sstep(b.xc, b.xc + .2 * L, x)
        return sstep(b.xc - s.jaw_soft, b.xc + .12 * L, x) * ((1 - a) * sstep(0, .25, below) + a) * (below > -1e-6)

    def mouth_inside(s, m, nm, vm):
        b = s.body; t = np.linspace(0, 1, nm + 1) ** .8; cx, cy, cw, ch = s.cells["mouth"]; mids = {}
        for up in (True, False):
            tip = b.xu if up else b.xl; x = b.xc + t * (tip - b.xc); c = b.mu if up else b.ml
            v = b.v_at(x, c(x)); v[0] = vm(np.array([b.xc]))[0]; y = b.y(x, v) * np.sqrt(np.clip(1 - t ** b.mouth.get("round", 3.0), 0, 1)); z = b.z(x, v)
            arch = ((b.top(x) - z) if up else -(z - b.bot(x))) * .5
            bill = sstep(b.xl - 160, b.xl - 20, x) if up and b.mouth.get("bill") else 0 * x
            arch = arch * (1 - bill) - bill * (b.top(x) - z) * .5
            k = np.linspace(-1, 1, 7); A = (1 - np.abs(k) ** 2.5)
            P = np.stack([np.repeat(x[:, None], 7, 1), y[:, None] * k[None] * -1 * (1 if b.flat is None else np.where(k < 0, b.flat[0], b.flat[1])), z[:, None] + arch[:, None] * A[None]], -1)
            kk = np.maximum(np.abs(k)[None], bill[:, None])
            UV = np.stack([np.repeat((cx + cw * (.05 + .9 * t))[:, None], 7, 1), 1 - (cy + ch * (.1 + .8 * kk))], -1)
            W = s.chain(P[..., 0].ravel())
            if not up: W = s.jaw(W, None, s.jaw_amount(P[..., 0].ravel(), np.repeat(.25 * (1 - np.abs(k))[None], nm + 1, 0).ravel() * (P[..., 0].ravel() > b.xc + 1e-6)))
            m.add(P.reshape(-1, 3), UV.reshape(-1, 2), grid_faces(nm + 1, 7, flip=up), W, "a_skin"); mids[up] = (P[0], W[:7])
        P = np.concatenate([mids[True][0], mids[False][0]]); UV = np.tile([[cx + .004, 1 - (cy + ch * .5)]], (14, 1))
        W = np.concatenate([mids[True][1], mids[False][1]])
        F = np.array(grid_faces(2, 7)); n = np.cross(P[F[3, 1]] - P[F[3, 0]], P[F[3, 2]] - P[F[3, 0]])
        m.add(P, UV, F if n[0] > 0 else F[:, ::-1], W, "a_skin")

    def fin_grid(s, f, ns, nt):
        A, C = polyline(f["base"], ns), polyline(f["edge"], ns); t = np.linspace(0, 1, nt)
        if "mid" in f:
            M = polyline(f["mid"], ns); T = t[None, :, None]; M = 2 * M - (A + C) / 2
            return A[:, None] * (1 - T) ** 2 + 2 * M[:, None] * T * (1 - T) + C[:, None] * T ** 2
        return A[:, None] + (C - A)[:, None] * t[None, :, None]

    def fin(s, m, f, ns, nt):
        G = s.fin_grid(f, ns, nt); cx, cy, cw, ch = s.cells[f.get("share") or f["name"]]
        S, T = np.meshgrid(np.linspace(0, 1, ns), np.linspace(0, 1, nt), indexing="ij")
        uv = lambda cx, cy: np.stack([cx + cw * (.015 + .97 * S), 1 - (cy + ch * (.015 + .97 * T))], -1).reshape(-1, 2)
        front = uv(cx, cy); back = uv(*s.cells[f["name"] + "_b"][:2]) if f.get("two_faced") else front
        th = f.get("thick", 10) * (1 - T) ** 1.3 + f.get("min_thick", 1.2)
        if f.get("round"):   # shark and marlin fins: a wing section, thin at both edges
            th = f["thick"] * (1 - T * .8) * np.clip(np.sin(np.pi * np.clip(S, 0, 1) ** .6), .08, 1)
        sides = (0,) if not f.get("paired") else (1, -1)
        for side in sides:
            if side == 0:
                P0 = np.stack([G[..., 0], 0 * S, G[..., 1]], -1); N = np.array([0, 1.0, 0]); W = None
            else:
                b0 = G[:, 0].mean(0); ax = (G[-1, 0] - G[0, 0]); ax /= np.linalg.norm(ax)      # turns about its base line
                d = G - b0; along = d @ ax; perp = np.array([-ax[1], ax[0]])
                if (d @ perp).mean() < 0: perp = -perp
                out = d @ perp; a = math.radians(f["angle"]); R = f.get("curl", 0) * T ** 2
                y0 = f["y"] if "y" in f else float(s.body.y(b0[0], s.body.v_at(b0[0], b0[1]))) * .93 * (1 if s.body.flat is None else s.body.flat[0 if side > 0 else 1])
                flat = along[..., None] * ax + (out * np.cos(a))[..., None] * perp + b0
                P0 = np.stack([flat[..., 0], side * (y0 + out * np.sin(a) + R), flat[..., 1]], -1)
                n = np.array([-perp[0] * np.sin(a), np.cos(a), -perp[1] * np.sin(a)]); N = n * [1, side, 1]
            for sg in (1, -1):
                P = (P0 + sg * th[..., None] * N).reshape(-1, 3); UV = (front if side >= 0 and sg > 0 else back) if s.two_sided and side else (front if sg > 0 else back)
                W = s.chain(P0[..., 0].ravel())
                if f.get("rigid"): W = np.repeat(s.chain(np.array([G[:, 0, 0].mean()])), len(P), 0)
                if f.get("bone") and side:
                    k = sstep(-.05, s.pect_soft, T.ravel()); W = W * (1 - k[:, None]); W[:, B["mHipLeft" if side > 0 else "mHipRight"]] += k
                F = np.array(grid_faces(ns, nt)); q = P[F]; fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]).sum(0)
                if fn @ (N * sg) < 0: F = F[:, ::-1]
                m.add(P, UV, F, W, "b_fins" if not f.get("solid") else "a_skin", weld=False)
                if f.get("bone") and side: s.pect = (b0[0], y0, b0[1])

    def eyes(s, m, na, nr):
        e = s.eye; cx, cy, cw, ch = s.cells["eye"]
        for c in e.get("at") or [(e["x"], e["z"], None)]:
            for side in ((1, -1) if len(c) < 4 else (c[3],)):
                x, z = c[0], c[1]; v = float(s.body.v_at(x, z)); d = 2.0
                def surf(px, pz): return np.array([px, float(s.body.y(px, s.body.v_at(px, pz))), pz])
                o = surf(x, z) if c[2] is None else np.array([x, c[2], z])
                if e.get("normal"): n = np.array(e["normal"], float)
                else:
                    tx = surf(x + d, z) - surf(x - d, z); tz = surf(x, z + d) - surf(x, z - d); n = np.cross(tz, tx); n *= np.sign(n[1])
                n /= np.linalg.norm(n); up = np.array([0, 0, 1.0]); up -= n * (up @ n); up /= np.linalg.norm(up); fw = np.cross(up, n); fw *= np.sign(fw[0]) or 1
                r = e["r"]; bulge = e.get("bulge", .35) * r; P, UV = [], []
                for i in range(nr + 1):
                    k = i / nr
                    for j in range(na + 1):
                        q = 2 * math.pi * j / na; ca, sa = math.cos(q) * k, math.sin(q) * k
                        p = o + fw * ca * r + up * sa * r + n * (bulge * (1 - k * k) ** .75 - .05 * r * (i == nr) + e.get("lift", .02) * r)
                        P.append(p * [1, side, 1]); UV.append((cx + cw * (.5 + .47 * ca), 1 - (cy + ch * (.5 - .47 * sa))))
                F = np.array(grid_faces(nr + 1, na + 1)); P = np.array(P); q = P[F]
                if np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]).sum(0) @ (n * [1, side, 1]) < 0: F = F[:, ::-1]
                W = np.repeat(s.chain(np.array([x])), len(P), 0); m.add(P, UV, F, W, "a_skin")

    # ---- skin
    def paint(s):
        N = s.TEX; col = np.full((N, N, 3), .5); al = np.ones((N, N)); hgt = np.zeros((N, N)); b = s.body; done = np.zeros((N, N), bool)
        for isl in range(2 if s.two_sided else 1):
            r0, r1 = int(isl * s.body_v * N), int((isl + 1) * s.body_v * N)
            V, U = np.mgrid[0:r1 - r0, 0:N]; V = (V + .5) / (r1 - r0); X = b.x0 + (b.x1 - b.x0) * (((U + .5) / N - .004) / .992)
            c, h = s.skin(s, X, V, b.z(X, V), isl); col[r0:r1] = c; hgt[r0:r1] = h; done[r0:r1] = True
        for f in s.fins:
            if f.get("share"): continue
            cx, cy, cw, ch = s.cells[f["name"]]; n, k = int(ch * N), int(cw * N); r, q = int(cy * N), int(cx * N)
            T, S = np.mgrid[0:n, 0:k]; S = np.clip(((S + .5) / k - .015) / .97, 0, 1); T = np.clip(((T + .5) / n - .015) / .97, 0, 1)
            G = s.fin_grid(f, 65, 65); P = np.stack([ndi.map_coordinates(G[..., i], [S * 64, T * 64], order=1) for i in (0, 1)], -1)
            for face in ((0, 1) if f.get("two_faced") else (0,)):
                q = int(s.cells[f["name"] + ("_b" if face else "")][0] * N); f["face"] = face
                c, a, h = s.finskin(s, f, S, T, P); col[r:r + n, q:q + k] = c; al[r:r + n, q:q + k] = a; hgt[r:r + n, q:q + k] = h; done[r:r + n, q:q + k] = True
        for nm, fn in (("eye", s.eyeskin), ("mouth", s.mouthskin)):
            cx, cy, cw, ch = s.cells[nm]; r, q = int(cy * N), int(cx * N); n = N - r if nm == "eye" else int(ch * N); k = int(cw * N)
            yy, xx = np.mgrid[0:n, 0:k]; g = fn((xx + .5) / k, (yy + .5) / n); col[r:r + n, q:q + k] = g[:, :k][:n]; done[r:r + n, q:q + k] = True
        i = ndi.distance_transform_edt(~done, return_distances=False, return_indices=True); col, al, hgt = col[i[0], i[1]], al[i[0], i[1]], hgt[i[0], i[1]]      # nothing foreign next to a fin, or a hairline shows at its rim
        return np.clip(col, 0, 1), np.clip(al, 0, 1), hgt

    def eyeskin(s, x, y):
        e = s.eye or {}; rr = np.hypot(x - .5, y - .5) / .47; an = np.arctan2(y - .5, x - .5)
        pup = e.get("pupil", .42); c0, c1 = np.array(e.get("iris", (.75, .55, .2))), np.array(e.get("iris2", (.35, .2, .08)))
        st = .5 + .5 * np.sin(an * 37 + 3 * np.sin(an * 5)) * np.sin(an * 61 + 1)
        k = np.clip((rr - pup) / (.86 - pup), 0, 1)[..., None]
        c = c0 * (1 - k) + c1 * k; c = c * (.8 + .3 * st[..., None])
        ring = np.exp(-((rr - pup - .05) / .035) ** 2)[..., None]; c = c * (1 - ring * .7) + np.array(e.get("ring", (.9, .75, .4))) * ring * .7
        p = sstep(pup + .02, pup - .02, rr)[..., None] if False else (1 - sstep(pup - .02, pup + .02, rr))[..., None]; c = c * (1 - p) + np.array([.012, .014, .018]) * p
        o = sstep(.84, .97, rr)[..., None]; c = c * (1 - o) + np.array(e.get("lid", (.08, .07, .05))) * o
        return c

    def mouthskin(s, x, y):
        t = sstep(0, .9, x)[..., None]; e = sstep(.5, .84, y)[..., None]
        c = np.array([.10, .03, .03]) * (1 - t) + np.array(getattr(s, "gum", (.74, .55, .5))) * t
        return c * (1 - e * t) + np.array(getattr(s, "lip", (.55, .5, .42))) * e * t

    def textures(s, out, size=1024):
        col, al, h = s.paint(); k = s.TEX // size
        box = lambda a: a.reshape(size, k, size, k, *a.shape[2:]).mean((1, 3))
        # spread colour under the cut-out edge so no pale rim shows
        hole = al < .5
        if hole.any():
            i = ndi.distance_transform_edt(hole, return_distances=False, return_indices=True); col = np.where(hole[..., None], col[i[0], i[1]], col)
        c, a = box(col), box(al); img = np.dstack([c, a]); p = os.path.join(out, s.name + "_skin.png")
        Image.fromarray((img * 255 + .5).astype("u1"), "RGBA").save(p, optimize=True)
        gy, gx = np.gradient(ndi.gaussian_filter(h, .7)); st = getattr(s, "bump", 1.0)
        n = np.dstack([-gx * st, gy * st, np.ones_like(h)]); n = box(n / np.linalg.norm(n, axis=2, keepdims=True)); n /= np.linalg.norm(n, axis=2, keepdims=True)
        Image.fromarray(((n * .5 + .5) * 255 + .5).astype("u1"), "RGB").save(os.path.join(out, s.name + "_bumps.png"), optimize=True)

    # ---- rig
    def rig(s):
        """Bone places in metres from the grip."""
        b = s.body; J = {"mPelvis": np.zeros(3)}; g = np.array([s.grip[0], 0, s.grip[1]])
        for i in range(6):
            x = s.joints[i]; J[f"mTail{i+1}"] = (np.array([x, 0, float((b.top(x) + b.bot(x)) / 2)]) - g) * s.scale
        hx = s.body.xc - .3 * s.jaw_soft if b.mouth else s.joints[0] + 50
        J["mGroin"] = (np.array([hx, 0, float(b.mu(b.xc)) if b.mouth else 0]) - g) * s.scale
        x, y, z = getattr(s, "pect", (s.joints[0], 10, 0))
        J["mHipLeft"] = (np.array([x, y, z]) - g) * s.scale; J["mHipRight"] = (np.array([x, -y, z]) - g) * s.scale
        return J

    def head_ends(s, c, X, V, x0, x1, seed, top=.17, low=.80, tint=(1, 1, 1)):
        """The picture is only a side view: over the crown and under the chin it is carried on softly."""
        n = X.shape[0]; it, il = int(top * n), int(low * n); k = sstep(x0, x1, X)[..., None]; nz = noise2(X.shape, 26, seed, 5)[..., None]; out = c.copy()
        for i, a, rows in ((it, 1 - sstep(top * .75, top * 1.35, V), slice(0, int(n * top * 1.4))), (il, sstep(1 - (1 - low) * 1.35, 1 - (1 - low) * .75, V), slice(int(n * (1 - (1 - low) * 1.4)), n))):
            strip = ndi.gaussian_filter1d(c[max(0, i - 14):i + 14].mean(0), 50, axis=0, mode="nearest"); g = strip[None] * np.array(tint) * (1 + .10 * nz[rows]); w = (a[..., None] * k)[rows]
            out[rows] = out[rows] * (1 - w) + g * w
        return out

    def metres(s, P): return (P - np.array([s.grip[0], 0, s.grip[1]])) * s.scale


def skin_hull(C, R, sides, start=0.0):
    """A tube through points C. R: a radius, or (across, up) radii, per point. Returns points, faces out, (s, t)."""
    C = np.asarray(C, float); n = len(C); T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); R = np.asarray(R, float); R = np.stack([R, R], -1) if R.ndim == 1 else R
    A = np.zeros_like(T); v = np.cross([0, 0, 1.0], T[0]); v = v if np.linalg.norm(v) > .05 else np.cross([1.0, 0, 0], T[0])
    for i in range(n): v = v - T[i] * (v @ T[i]); v = v / np.linalg.norm(v); A[i] = v      # carried along, so the tube never twists
    D = np.cross(T, A); q = start + 2 * np.pi * np.arange(sides + 1) / sides
    P = C[:, None] + (R[:, :1] * np.cos(q))[..., None] * A[:, None] + (R[:, 1:] * np.sin(q))[..., None] * D[:, None]; P = P.reshape(-1, 3); F = np.array(grid_faces(n, sides + 1)); t = P[F]
    if np.einsum("ij,ij->", np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), t.mean(1) - np.repeat(C, sides + 1, 0)[F[:, 0]]) < 0: F = F[:, ::-1]
    S = np.stack([np.repeat(np.linspace(0, 1, n), sides + 1), np.tile(np.linspace(0, 1, sides + 1), n)], -1); return P, F, S


def turn(axis, deg):
    a = np.asarray(axis, float); a /= np.linalg.norm(a); h = math.radians(deg) / 2; return (math.cos(h), *(a * math.sin(h)))


# ------------------------------------------------------------------ posing
def qmat(q):
    w, x, y, z = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def quat(yaw=0, pitch=0, roll=0):
    """Degrees. yaw + = left, pitch + = nose down (about +Y), roll about +X."""
    a, b, c = [math.radians(v) / 2 for v in (yaw, pitch, roll)]
    def mul(p, q): return (p[0]*q[0]-p[1]*q[1]-p[2]*q[2]-p[3]*q[3], p[0]*q[1]+p[1]*q[0]+p[2]*q[3]-p[3]*q[2], p[0]*q[2]-p[1]*q[3]+p[2]*q[0]+p[3]*q[1], p[0]*q[3]+p[1]*q[2]-p[2]*q[1]+p[3]*q[0])
    return mul(mul((math.cos(a), 0, 0, math.sin(a)), (math.cos(b), 0, math.sin(b), 0)), (math.cos(c), math.sin(c), 0, 0))


def matrices(J, rots, pos=(0, 0, 0)):
    """World matrix per bone times the inverse of its rest matrix."""
    M = {}; names = list(J); out = np.zeros((len(names), 4, 4))
    for i, n in enumerate(names):
        L = np.eye(4); L[:3, :3] = qmat(rots.get(n, (1, 0, 0, 0))); p = PARENT.get(n)
        L[:3, 3] = J[n] - J[p] if p else np.asarray(pos)
        M[n] = M[p] @ L if p else L
        I = np.eye(4); I[:3, 3] = -J[n]; out[i] = M[n] @ I
    return out


def skin_points(P, W, Mx, N=None):
    T = np.einsum("nb,bij->nij", W, Mx); p = np.einsum("nij,nj->ni", T[:, :3, :3], P) + T[:, :3, 3]
    if N is None: return p
    n = np.einsum("nij,nj->ni", T[:, :3, :3], N); return p, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


# ------------------------------------------------------------------ files
def write_dae(path, name, groups, tex, J=None):
    """groups: [(material, merged mesh in metres)]. J: bone places, or None for a plain mesh."""
    f = lambda a: " ".join("%.6g" % v for v in np.asarray(a).ravel()); P, N, UV, W = [np.concatenate([g[k] for _, g in groups]) for k in ("P", "N", "UV", "W")]
    used = [m for m, _ in groups]; o = 0; tris = ""
    for m, g in groups:
        F = g["F"] + o; o += len(g["P"]); tris += f'<triangles material="{m}" count="{len(F)}"><input semantic="VERTEX" source="#v" offset="0"/><input semantic="NORMAL" source="#n" offset="0"/><input semantic="TEXCOORD" source="#t" offset="0" set="0"/><p>{" ".join(map(str, F.ravel()))}</p></triangles>\n'
    def src(i, a, pn):
        return f'<source id="{i}"><float_array id="{i}a" count="{a.size}">{f(a)}</float_array><technique_common><accessor source="#{i}a" count="{len(a)}" stride="{len(pn)}">' + "".join(f'<param name="{c}" type="float"/>' for c in pn) + '</accessor></technique_common></source>\n'
    ctl = ""; joints = ""
    bind = "".join(f'<instance_material symbol="{m}" target="#{m}"><bind_vertex_input semantic="UVMap" input_semantic="TEXCOORD" input_set="0"/></instance_material>' for m in used)
    bind = f"<bind_material><technique_common>{bind}</technique_common></bind_material>"
    if J:
        inv = []
        names = list(J)
        for n in names: I = np.eye(4); I[:3, 3] = -J[n]; inv.append(I)
        vc, v, ws = [], [], []
        for row in W:
            i = np.argsort(-row)[:4]; i = i[row[i] > 1e-3]; k = row[i] / row[i].sum(); vc.append(len(i))
            for a, c in zip(i, k): v += [a, len(ws)]; ws.append(c)
        ctl = f'''<library_controllers><controller id="rig-skin" name="rig"><skin source="#{name}-mesh"><bind_shape_matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</bind_shape_matrix>
<source id="sj"><Name_array id="sja" count="{len(names)}">{" ".join(names)}</Name_array><technique_common><accessor source="#sja" count="{len(names)}" stride="1"><param name="JOINT" type="name"/></accessor></technique_common></source>
<source id="sb"><float_array id="sba" count="{16*len(names)}">{f(inv)}</float_array><technique_common><accessor source="#sba" count="{len(names)}" stride="16"><param name="TRANSFORM" type="float4x4"/></accessor></technique_common></source>
<source id="sw"><float_array id="swa" count="{len(ws)}">{f(ws)}</float_array><technique_common><accessor source="#swa" count="{len(ws)}" stride="1"><param name="WEIGHT" type="float"/></accessor></technique_common></source>
<joints><input semantic="JOINT" source="#sj"/><input semantic="INV_BIND_MATRIX" source="#sb"/></joints>
<vertex_weights count="{len(W)}"><input semantic="JOINT" source="#sj" offset="0"/><input semantic="WEIGHT" source="#sw" offset="1"/><vcount>{" ".join(map(str, vc))}</vcount><v>{" ".join(map(str, v))}</v></vertex_weights></skin></controller></library_controllers>'''
        def node(n):
            M = np.eye(4); M[:3, 3] = J[n] - (J[PARENT[n]] if n in PARENT else 0)
            return f'<node id="{n}" name="{n}" sid="{n}" type="JOINT"><matrix sid="transform">{f(M)}</matrix>' + "".join(node(c) for c in names if PARENT.get(c) == n) + "</node>\n"
        joints = f'<node id="Armature" name="Armature" type="NODE"><matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>{node("mPelvis")}</node>'
        inst = f'<instance_controller url="#rig-skin"><skeleton>#mPelvis</skeleton>{bind}</instance_controller>'
    else: inst = f'<instance_geometry url="#{name}-mesh">{bind}</instance_geometry>'
    mats = "".join(f'<material id="{m}" name="{m}"><instance_effect url="#{m}-fx"/></material>' for m in used)
    fx = "".join(f'<effect id="{m}-fx"><profile_COMMON><newparam sid="sf"><surface type="2D"><init_from>img</init_from></surface></newparam><newparam sid="sm"><sampler2D><source>sf</source></sampler2D></newparam><technique sid="common"><lambert><diffuse><texture texture="sm" texcoord="UVMap"/></diffuse></lambert></technique></profile_COMMON></effect>' for m in used)
    open(path, "w").write(f'''<?xml version="1.0" encoding="utf-8"?>
<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1"><asset><contributor><authoring_tool>OSFishing fishkit</authoring_tool></contributor><created>2027-01-01T00:00:00</created><modified>2027-01-01T00:00:00</modified><unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>
<library_images><image id="img" name="img"><init_from>{tex}</init_from></image></library_images><library_effects>{fx}</library_effects><library_materials>{mats}</library_materials>
<library_geometries><geometry id="{name}-mesh" name="{name}"><mesh>{src("p", P, "XYZ")}{src("n", N, "XYZ")}{src("t", UV, "ST")}<vertices id="v"><input semantic="POSITION" source="#p"/></vertices>{tris}</mesh></geometry></library_geometries>
{ctl}<library_visual_scenes><visual_scene id="Scene" name="Scene">{joints}<node id="{name}" name="{name}" type="NODE"><matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>{inst}</node></visual_scene></library_visual_scenes><scene><instance_visual_scene url="#Scene"/></scene></COLLADA>''')


def write_anim(path, frames, loop=True, prio=4, ease=(.3, .3)):
    """frames: [(time, {bone: quat}, pelvis offset m)], evenly spaced; the last equals the first in a loop."""
    u = lambda v, a, b: int(round((max(a, min(b, v)) - a) / (b - a) * 65535)); dur = frames[-1][0]; js = b""; names = list(frames[0][1])
    for n in names:
        rk = b""
        for t, r, _ in frames:
            w, x, y, z = r.get(n, (1, 0, 0, 0)); g = -1 if w < 0 else 1
            rk += struct.pack("<4H", u(t, 0, dur), *(u(c * g, -1, 1) for c in (x, y, z)))
        pk = b"".join(struct.pack("<4H", u(t, 0, dur), *(u(c, -5, 5) for c in p)) for t, _, p in frames) if n == "mPelvis" and any(np.abs(p).max() > 1e-4 for _, _, p in frames) else b""
        js += n.encode() + b"\0" + struct.pack("<ii", prio, len(rk) // 8) + rk + struct.pack("<i", len(pk) // 8) + pk
    open(path, "wb").write(struct.pack("<HHif", 1, 0, prio, dur) + b"\0" + struct.pack("<ffiffII", 0, dur, int(loop), *ease, 0, len(names)) + js + struct.pack("<i", 0))
