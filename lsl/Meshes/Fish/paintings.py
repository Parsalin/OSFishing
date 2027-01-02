"""Fish measured off side-on pictures (prep.py). One SPEC each; make() does the rest. y runs DOWN here, as on the ruler.
  end, gill      where the scales stop at the tail; the back edge of the gill cover
  fins           name: (kind, base along the body, outer edge, options). Kinds: tail, top, low (both on the outline,
                 tail end first), pelvic, pect (front corner first). The edge may be generous: the picture's own
                 cut-out trims it, except where a fin lies over the body.
  fix_top/_low   outline points where something other than a fin hides the body
  fat, head_fat  half width against half height; snout = width of the lips against the corner of the mouth"""
from fishkit import *
from scipy.spatial import cKDTree
Image.MAX_IMAGE_PIXELS = None
H0 = 3000


class Pic:
    def __init__(s, path, tall=1):
        i = Image.open(path); a = np.asarray(i.resize((i.width, round(i.height * tall)), Image.LANCZOS) if tall != 1 else i, float) / 255; s.h = a.shape[0]; s.a = a[..., 3]; im = a[..., :3]
        solid = ndi.binary_erosion(s.a > .6, iterations=5); i = ndi.distance_transform_edt(~solid, return_distances=False, return_indices=True); s.im = im[i[0], i[1]]
    def at(s, x, z): return np.stack([ndi.map_coordinates(s.im[..., k], [H0 - z, x], order=1, mode="nearest") for k in range(3)], -1)
    def alpha(s, x, z): return ndi.map_coordinates(s.a, [H0 - z, x], order=1)
    def edge(s, top, line):
        """Going out from the middle line, where the fish first stops: a fin leaning over the body is not met."""
        m = ndi.binary_opening(s.a > .5, iterations=3); y = np.full(m.shape[1], np.nan)
        for x in range(m.shape[1]):
            c = int(line(x)); col = m[:c, x][::-1] if top else m[c:, x]; off = ~col
            if len(col) and col[0]: k = off.argmax() if off.any() else len(col); y[x] = c - k if top else c + k
        return y


def outline(pic, top, fixes, x0, x1, tip, line):
    """Traced from the picture every 60, except where fixes say better."""
    y = pic.edge(top, line); pts = {}
    bad = [(min(p[0] for p in f) - 75, max(p[0] for p in f) + 30) for f in fixes if f]
    for x in np.arange(x0, x1 - 45, 60):
        if not any(a < x < b for a, b in bad): 
            v = y[int(x) - 12:int(x) + 13]
            if np.isfinite(v).any(): pts[float(x)] = float(np.nanmedian(v))
    for f in fixes:
        for a, b in f: pts[float(a)] = float(b)
    for a, b in tip: pts[float(a)] = float(b)
    return sorted(pts.items())


def stretched(q, k):
    f = lambda pts: [(p[0], p[1] * k) + tuple(p[2:]) for p in pts]; q = dict(q); e = q["eye"]; q["eye"] = (e[0], e[1] * k, e[2])
    for n in ("fix_top", "fix_low", "fix_low2"): q[n] = f(q.get(n, []))
    if "mouth" in q: q["mouth"] = tuple(f(m) for m in q["mouth"])
    for n in ("nose", "middle", "grip"):
        if n in q: q[n] = (q[n][0], q[n][1] * k)
    if "whiskers" in q: q["whiskers"] = [(f(p), r) for p, r in q["whiskers"]]
    if "patches" in q: q["patches"] = [(f(p), d) for p, d in q["patches"]]
    q["fins"] = {n: (v[0], f(v[1]), f(v[2])) + ((dict(v[3], **({"mid": f(v[3]["mid"])} if "mid" in v[3] else {})),) if len(v) > 3 else ()) for n, v in q["fins"].items()}; return q


def make(name, ref):
    q = dict(SPEC[name]); base = q.pop("like", None)
    if base: q = {**SPEC[base], **q}
    q["fins"] = {**q["fins"], **q.get("swap", {})}; k_ = q.get("tall", 1)
    if k_ != 1: q = stretched(q, k_)
    pic = Pic(os.path.join(ref, "std", q["pic"] + ".png"), k_); up = lambda pts: [(p[0], H0 - p[1]) for p in pts]; F = q["fins"]; end, gill = q["end"], q["gill"]
    tops = [v[1] for v in F.values() if v[0] == "top"] + [q.get("fix_top", [])]; lows = [v[1] for v in F.values() if v[0] in ("low", "pelvic")] + [q.get("fix_low", []), q.get("fix_low2", [])]
    mo = q.get("mouth"); tb = [v[1] for v in F.values() if v[0] == "tail"][0]; ty = (tb[0][1] + tb[-1][1]) / 2; hx, hy = (mo[0][0][0], mo[0][0][1]) if mo else (q["nose"][0], q["nose"][1]); mx, my = q.get("middle", ((end + hx) / 2, (ty + hy) / 2)); line = lambda x: np.interp(x, [end, mx, hx], [ty, my, hy])
    if mo:
        u, l = mo; mid_of = line; lu, ll = np.array(u, float), np.array(l, float)
        up_line = lambda x: np.where(x > hx, np.interp(x, lu[:, 0], lu[:, 1]) - 9, mid_of(x)); low_line = lambda x: np.where(x > hx, np.interp(x, ll[:, 0], ll[:, 1]) + 9, mid_of(x)); xu, xl = u[-1][0], l[-1][0]; x1 = max(xu, xl); g = q.get("lip", 13)
        T = outline(pic, True, tops, end, xu - 10, [(xu, u[-1][1] - g)] + ([(xl, min(u[-1][1], l[-1][1]) - g)] if xl > xu + 1 else []), up_line)
        L = outline(pic, False, lows, end, xl - 10, [(xl, l[-1][1] + g)] + ([(xu, max(u[-1][1], l[-1][1]) + g)] if xu > xl + 1 else []), low_line)
    else: x1, yn = q["nose"]; T = outline(pic, True, tops, end, x1 - 30, [(x1, yn - 8)], line); L = outline(pic, False, lows, end, x1 - 30, [(x1, yn + 8)], line)
    T, L = up(T), up(L); ft, fl = curve(T), curve(L); xs = np.linspace(end, x1, 22); half = (ft(xs) - fl(xs)) / 2; hm = half.max(); k = q.get("fat", .6)
    # thinner towards the tail, rounder in the head
    w = k * half * (.62 + .38 * sstep(end, end + .45 * (gill - end), xs)) * (1 + (q.get("head_fat", 1) - 1) * sstep(gill - 250, gill + 150, xs)); w = np.maximum(w, .05 * hm)
    if mo:
        xc = u[0][0]; wc = np.interp(xc, xs, w); w = np.where(xs > xc, wc * (1 - (1 - q.get("snout", .6)) * np.clip((xs - xc) / (x1 - xc), 0, 1) ** 1.3), w)
    if "tip" in q: a_, b_ = zip(*q["tip"]); w = np.where(xs >= a_[0], np.interp(xs, a_, b_), w)
    w = ndi.gaussian_filter1d(w, .8, mode="nearest"); W = [[a, b] for a, b in zip(xs, w)]
    if not mo: W[-1][1] = 10
    mid = None
    if mo: lipz = H0 - (u[-1][1] + l[-1][1]) / 2; mid = [(a, float((ft(a) + fl(a)) / 2)) for a in np.linspace(end, xc - 200, 8)] + [(x1, lipz)]
    jaw = dict(upper=up(u), lower=up(l), round=q.get('round', 3.1), bill=q.get('bill', False)) if mo else None
    body = Body(top=T, bot=L, width=W, mid=mid, power=q.get("power", 2.12), mouth=jaw, tail_x=end)
    fins = []; joined = []
    for n, v in F.items():
        kind, b, e = v[:3]; o = dict(v[3]) if len(v) > 3 else {}; b, e = np.array(up(b), float), np.array(up(e), float); ln = lambda p: np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
        S = max(ln(b), ln(e) * .8); R = float(np.median(np.linalg.norm(polyline(e, 9) - polyline(b, 9), axis=1))); d = dict(name=n, kind=kind, base=b, edge=e, S=S, R=R, thick=11)
        sink = 16 if kind in ("top", "low", "pelvic") else 0; d["base"] = b + np.array([0, sink * (1 if kind in ("low", "pelvic") else -1)]) if sink else b
        if kind != "pect":       # a little past the picture's fin: its own cut-out makes the edge
            o9 = e - polyline(b, len(e)); e = e + o9 / np.maximum(np.linalg.norm(o9, axis=1, keepdims=True), 1) * 22; d["edge"] = e
        if kind == "tail": d["base"] = np.stack([np.maximum(b[:, 0], end + 14), np.clip(b[:, 1], fl(end + 14) + 4, ft(end + 14) - 4)], -1)      # its root sits inside the body
        if "mid" in o: o["mid"] = up(o["mid"])
        ns = int(np.clip(S / 105, 5, 22)); nt = int(np.clip(R / 110, 3, 7)); d["res"] = (ns, nt)
        if kind == "pelvic": d.update(paired=True, thick=6, angle=16, y=.24 * float(np.interp(b[:, 0].mean(), xs, w)))
        if kind == "pect": d.update(paired=True, thick=5, angle=q.get("pect_angle", 30), curl=.045 * R, bone=True); joined.append((b, e))
        d.update(o); fins.append(d)
    def skin(s, X, V, Z, isl):
        b = s.body; t, o = b.top(X), b.bot(X); hd = sstep(gill - 250, gill, X); kk = .55 * (1 - hd); rel = (t - Z) / (t - o) * (1 - kk) + kk * V; ins = np.minimum(11, .2 * (t - o)); take = lambda x, r: pic.at(x, np.clip(b.top(x) - r * (b.top(x) - b.bot(x)), b.bot(x) + ins, b.top(x) - ins)); c = take(X, rel)
        for pb, pe in joined:      # skin from further back goes where a side fin is painted over it
            poly = np.r_[pb, pe[::-1]]; z = t - rel * (t - o); m = _inside(poly, X, z, 26)[..., None]; dx, dy = q.get("patch", (-(np.ptp(poly[:, 0]) + 70), 0)); c = c * (1 - m) + take(np.clip(X + dx, b.x0, b.x1), rel + dy / (t - o)) * m
        for poly, dx in q.get("patches", []): m = _inside(np.array(up(poly), float), X, t - rel * (t - o), 20)[..., None]; c = c * (1 - m) + take(X + dx, rel) * m
        c = s.head_ends(c, X, V, gill - 60, gill + 120, 3, top=q.get("crown", .19), low=q.get("chin", .79)); lum = c.mean(2)
        h = (ndi.gaussian_filter(lum, 1.2) - ndi.gaussian_filter(lum, 14)) * 9 * q.get("relief", 1)
        if "recolor" in q: c = q["recolor"](c, X, V, Z, s)
        return c ** q.get("gamma", 1.05), h
    def finskin(s, f, S, T, P):
        c = pic.at(P[..., 0], P[..., 1]); a = np.clip((pic.alpha(P[..., 0], P[..., 1]) - .1) / .8, 0, 1); g = c.mean(2)
        if "recolor_fin" in q: c = q["recolor_fin"](c, S, T, f)
        return c, a, (ndi.gaussian_filter(g, 1) - ndi.gaussian_filter(g, 10)) * 7
    E = q["eye"]; ex, ey, er = E[:3]; J5 = end + .06 * (gill - end) + 20; J = list(np.linspace(gill - 60, J5, 6)) + [min(f["edge"][:, 0].min() for f in fins if f["kind"] == "tail")]
    def eyeskin(x, y):
        c = pic.at(ex + (x - .5) / .47 * er, H0 - ey - (y - .5) / .47 * er * k_)
        return q["recolor_eye"](c, np.hypot(x - .5, y - .5) / .47) if "recolor_eye" in q else c
    grip = q.get("grip") or ((l[0][0] * .45 + l[-1][0] * .55, l[0][1] + 25) if mo else (gill + 60, ey + 120))
    order = sorted(fins, key=lambda f: -min(f["R"], 900))
    for shrink in (3, 2.75, 2.5, 2.25, 2, 1.8, 1.6, 1.45, 1.3, 1.15, 1, .92, .85, .78, .7, .63, .56, .5, .44, .38):
        for f in order: f["cell"] = (min(.775, max(.05, shrink * f["S"] / 3000)), max(.035, shrink * .9 * f["R"] / 3000))
        try: fish = Fish(name=name, body=body, fins=order, skin=skin, finskin=finskin, length_px=3000, length=q["length"], grip=(grip[0], H0 - grip[1]), joints=J, jaw_soft=q.get("jaw_soft", .9 * (x1 - u[0][0]) if mo else 60), bump=1.0, extra=whiskers if q.get("whiskers") else None, whisk=q.get("whiskers"), body_v=q.get("body_v", .46), eye=dict(x=ex, z=H0 - ey, r=er, bulge=q.get("bulge", .33)), **({} if mo else dict(throat_at=(gill - 150, gill + 150, x1 - 100)))); break
        except AssertionError: continue
    else: raise SystemExit(name + ": fins do not fit the picture")
    fish.eyeskin = eyeskin; fish.style = q["style"]; fish.jaw_open = q.get("jaw", 16); return fish


def _inside(poly, X, Z, soft):
    """1 inside the outline, fading out over `soft` around it."""
    from PIL import ImageDraw
    x0, z0 = poly.min(0) - 100; x1, z1 = poly.max(0) + 100; i = Image.new("L", (int((x1 - x0) / 4) + 1, int((z1 - z0) / 4) + 1)); ImageDraw.Draw(i).polygon([((a - x0) / 4, (b - z0) / 4) for a, b in poly], fill=255)
    g = ndi.gaussian_filter(ndi.binary_dilation(np.asarray(i) > 0, iterations=int(soft / 4)).astype(float), soft / 8); return ndi.map_coordinates(g, [(Z - z0) / 4, (X - x0) / 4], order=1)


def whiskers(s, m):
    """Barbels: (path [(x, y down, sideways)], radius at the root)."""
    b = s.body; n, k = (4, 3) if s._low else (9, 5)
    for path, r in s.whisk:
        for side in (1, -1):
            C = polyline([(x, side * w, H0 - y) for x, y, w in path], n); T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); A = np.cross(T, [.3, 1, .2]); A /= np.linalg.norm(A, axis=1, keepdims=True); D = np.cross(T, A); R = r * (1 - np.linspace(0, .88, n)) ; P = []
            for i in range(n):
                for j in range(k + 1): q = 2 * math.pi * j / k; P.append(C[i] + R[i] * (math.cos(q) * A[i] + math.sin(q) * D[i]))
            P = np.array(P); F = np.array(grid_faces(n, k + 1)); t = P[F]; nn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); cen = np.repeat(C, k + 1, 0)[F[:, 0]]
            if (np.einsum("ij,ij->i", nn, t.mean(1) - cen)).sum() < 0: F = F[:, ::-1]
            u = .004 + .992 * (path[0][0] - 60 - b.x0) / (b.x1 - b.x0); U = np.tile([[u, 1 - s.whisk_v * s.body_v]], (len(P), 1)) + np.stack([np.tile(np.linspace(0, .006, k + 1), n), np.repeat(np.linspace(0, .01, n), k + 1)], -1)
            m.add(P, U, F, np.repeat(s.chain(np.array([path[0][0]])), len(P), 0), "a_skin")
Fish.whisk_v = .2


# ------------------------------------------------------------------ colour changes
def ramp(g, stops):
    x = [a for a, _ in stops]; return np.stack([np.interp(g, x, [c[k] for _, c in stops]) for k in range(3)], -1)


def detail(c, r=45, p=.6):
    """Only the light and dark of the scales, about 1."""
    g = c.mean(2); return np.clip((g + .04) / (ndi.gaussian_filter(g, r) + .04), .5, 1.7) ** p


def koi(c, X, V, Z, s):
    d = detail(c, 40, .38)[..., None]; n, e = noise2(X.shape, 300, 12, 2), noise2(X.shape, 16, 13, 3); m = noise2(X.shape, 210, 31, 2)
    white = np.array([.93, .905, .87]) * (1 - .05 * sstep(.5, 0, V)[..., None] if False else 1)
    red = sstep(-.42, -.28, n + .05 * e - 3.5 * sstep(.42, .66, V)); cap = sstep(2560, 2600, X + 12 * e) * (1 - sstep(2800, 2830, X + 12 * e)) * (1 - sstep(.27, .33, V)); red = np.maximum(red * (1 - sstep(2480, 2540, X)), cap)[..., None]
    ink = ((1 - sstep(.55, .66, V)) * sstep(1.18, 1.3, m + .05 * e - 1.2 * sstep(.38, .6, V)) * (1 - sstep(2700, 2800, X)))[..., None]
    o = white * (1 - red) + np.array([.84, .215, .065]) * (.95 + .04 * n[..., None]) * red; o = o * d * (1 - ink) + np.array([.055, .055, .07]) * d * ink
    hd = (sstep(2420, 2500, X) * sstep(.25, .45, V))[..., None]; return o * (1 - hd) + o * (.45 + .55 * np.clip(c / (ndi.gaussian_filter(c.mean(2), 60)[..., None] + .05), .5, 1.25)) * hd


def koi_fin(c, S, T, f): return np.array([.92, .89, .86]) * detail(c, 30, .55)[..., None] * (1 - .25 * (1 - T[..., None]) * np.array([0, .35, .4]))
GOLD = [(0, (.16, .07, .01)), (.18, (.47, .25, .04)), (.42, (.80, .52, .11)), (.68, (.95, .74, .28)), (1, (1, .93, .66))]


def gold(c, X, V, Z, s):
    g = c.mean(2); b = ndi.gaussian_filter(g, 70); v = np.clip(.60 + .95 * (g - b) - .20 * (1 - sstep(0, .4, V)) + .10 * sstep(.45, .8, V), 0, 1); return ramp(v, GOLD)


def gold_fin(c, S, T, f): g = c.mean(2); return ramp(np.clip(.55 + .9 * (g - ndi.gaussian_filter(g, 40)) + .08 * T, 0, 1), GOLD)


def bluegill(c, X, V, Z, s):
    d = detail(c, 45, .8)[..., None]; n = noise2(X.shape, 150, 51, 2)[..., None]; g = c.mean(2)[..., None]; hd = sstep(2250, 2450, X)[..., None]
    o = ramp(V, [(0, (.10, .12, .08)), (.22, (.24, .26, .15)), (.5, (.42, .41, .25)), (.72, (.60, .50, .24)), (1, (.72, .62, .40))]) * (1 + .08 * n)
    bar = sstep(.15, .75, np.cos(2 * np.pi * (X + 60 * V) / 265))[..., None] * (1 - sstep(.5, .72, V)[..., None]) * (1 - hd); o = o * (1 - .42 * bar) + np.array([.02, .03, .06]) * bar
    breast = (sstep(1500, 2100, X) * sstep(.55, .78, V) * (1 - sstep(2420, 2600, X)))[..., None]; o = o * (1 - .8 * breast) + np.array([.80, .40, .10]) * .8 * breast
    cheek = (sstep(2400, 2560, X) * sstep(.5, .85, V))[..., None]; o = o * (1 - .6 * cheek) + np.array([.28, .42, .52]) * .6 * cheek
    dark = 1 - sstep(.05, .22, g); return o * d * (1 - dark) + c * dark


def bluegill_fin(c, S, T, f):
    o = ramp(np.clip(c.mean(2) * 1.15, 0, 1), [(0, (.05, .06, .04)), (.5, (.42, .40, .22)), (1, (.85, .80, .58))])
    if f["name"] == "dorsal": b = np.exp(-((S - .22) / .09) ** 2 - ((T - .32) / .2) ** 2)[..., None]; o = o * (1 - .85 * b)
    return o


def spots(X, Y, gap, seed, keep=1.0):
    """Distance to the nearest of many scattered points, and that point's own random number."""
    r = np.random.default_rng(seed); gx, gy = np.meshgrid(np.arange(X.min() - gap, X.max() + gap, gap), np.arange(Y.min() - gap, Y.max() + gap, gap)); p = np.stack([gx.ravel(), gy.ravel()], 1) + r.uniform(-.38, .38, (gx.size, 2)) * gap; p[:, 0] += (np.arange(len(gy)).repeat(gx.shape[1]) % 2) * gap / 2
    p = p[r.random(len(p)) < keep]; d, i = cKDTree(p).query(np.stack([X.ravel(), Y.ravel()], 1)); return d.reshape(X.shape), r.random(len(p))[i].reshape(X.shape)


def smooth_detail(c, lo=.86): return np.clip(detail(c, 30, .8), lo, 1.25)[..., None]      # leaves the salmon's own brown spots out
def girth(s, X, V): return V * (s.body.top(X) - s.body.bot(X)) * 1.25
def head_mix(o, c, X, a, b, k=.55):
    """Keeps the painted face: its light and dark, and some of its colour."""
    h = sstep(a, b, X)[..., None] * k; g = ndi.gaussian_filter(c.mean(2), 90)[..., None]; return o * (1 - h) + o * np.clip(c / (g + .04), .35, 1.8) * h


def rainbow(c, X, V, Z, s):
    n = noise2(X.shape, 120, 61, 2); e = noise2(X.shape, 14, 62, 2); o = ramp(V + .02 * n, [(0, (.20, .25, .17)), (.2, (.33, .39, .27)), (.38, (.60, .63, .52)), (.62, (.76, .76, .70)), (.85, (.88, .87, .84)), (1, (.92, .91, .89))])
    pink = np.exp(-((V - .49 - .01 * n) / .085) ** 2) * (1 - .35 * sstep(1200, 500, X)) * (.85 + .15 * n); ch = np.exp(-((X - 2690) / 120) ** 2 - ((V - .56) / .17) ** 2); pink = np.clip(np.maximum(pink, ch), 0, 1)[..., None]; o = o * (1 - .62 * pink) + np.array([.80, .24, .28]) * .62 * pink
    o = head_mix(o * smooth_detail(c), c, X, 2480, 2640); d, k = spots(X, girth(s, X, V), 48, 63, .8); m = (1 - sstep(5, 11, d + 2.5 * e - 5 * k)) * (1 - sstep(.50, .72, V)) * (1 - .55 * sstep(2500, 2700, X)); return o * (1 - .88 * m[..., None]) + np.array([.04, .045, .04]) * .88 * m[..., None]


def rainbow_fin(c, S, T, f):
    o = ramp(np.clip(c.mean(2) * 1.6, 0, 1), [(0, (.14, .15, .10)), (.5, (.46, .46, .33)), (1, (.80, .77, .62))]) if f["name"] in ("tail", "dorsal", "adipose") else ramp(np.clip(c.mean(2) * 1.5, 0, 1), [(0, (.22, .17, .12)), (.5, (.62, .48, .36)), (1, (.90, .80, .68))])
    if f["name"] in ("tail", "dorsal", "adipose"): d, k = spots(S * f["S"], T * f["R"], 52, 64, .9); m = (1 - sstep(7, 13, d - 4 * k))[..., None] * .85; o = o * (1 - m) + .05 * m
    return o


def brown(c, X, V, Z, s):
    n = noise2(X.shape, 140, 71, 2); e = noise2(X.shape, 14, 72, 2); o = ramp(V + .02 * n, [(0, (.19, .14, .07)), (.22, (.37, .27, .12)), (.5, (.64, .48, .20)), (.75, (.82, .66, .34)), (1, (.92, .84, .62))])
    o = head_mix(o * smooth_detail(c), c, X, 2480, 2640); d, k = spots(X, girth(s, X, V), 92, 73, .86); d = d + 2 * e; size = 13 + 9 * k; vis = (1 - sstep(.62, .78, V)) * (1 - .6 * sstep(2560, 2720, X)); halo = (1 - sstep(size + 8, size + 16, d)) * vis * sstep(.10, .26, V); o = o * (1 - .6 * halo[..., None]) + np.array([.88, .74, .46]) * .6 * halo[..., None]
    red = ((k > .62) & (V > .30))[..., None]; m = ((1 - sstep(size - 4, size + 3, d)) * vis)[..., None] * .9; return o * (1 - m) + np.where(red, np.array([.66, .14, .05]), np.array([.07, .045, .03])) * m


def brown_fin(c, S, T, f):
    o = ramp(np.clip(c.mean(2) * 1.6, 0, 1), [(0, (.16, .10, .04)), (.5, (.54, .38, .16)), (1, (.86, .70, .42))])
    if f["name"] in ("dorsal", "adipose"): d, k = spots(S * f["S"], T * f["R"], 75, 74, .9); m = (1 - sstep(10, 17, d - 4 * k))[..., None] * .8; o = o * (1 - m) + np.array([.09, .05, .03]) * m
    return o


def laker(c, X, V, Z, s):
    n = noise2(X.shape, 120, 81, 2); e = noise2(X.shape, 12, 82, 2); o = ramp(V + .02 * n, [(0, (.15, .17, .13)), (.25, (.27, .29, .21)), (.55, (.42, .42, .32)), (.78, (.68, .67, .57)), (1, (.88, .87, .81))])
    o = head_mix(o * smooth_detail(c), c, X, 2480, 2640); d, k = spots(X, girth(s, X, V), 46, 83, .9); m = (1 - sstep(5, 11, d + 2.5 * e - 7 * k)) * (1 - sstep(.68, .86, V)) * (1 - .45 * sstep(2560, 2720, X)); m = m[..., None] * .66; return o * (1 - m) + np.array([.80, .78, .62]) * m


def laker_fin(c, S, T, f):
    low = f["kind"] in ("low", "pelvic", "pect"); o = ramp(np.clip(c.mean(2) * 1.6, 0, 1), [(0, (.20, .15, .09)), (.5, (.60, .44, .27)), (1, (.85, .74, .56))] if low else [(0, (.13, .14, .10)), (.5, (.40, .41, .30)), (1, (.74, .73, .58))])
    if low: m = ((1 - sstep(.05, .10, S)) if f["kind"] != "low" else sstep(.90, .95, S))[..., None] * .9; return o * (1 - m) + np.array([.95, .94, .90]) * m      # the white leading edge
    d, k = spots(S * f["S"], T * f["R"], 58, 84, .85); m = (1 - sstep(8, 15, d - 4 * k))[..., None] * .6; return o * (1 - m) + np.array([.82, .80, .64]) * m


def walleye(c, X, V, Z, s):
    g = np.clip(c @ np.array([.3, .5, .2]) * 1.25, 0, 1); o = ramp(g, [(0, (.05, .05, .025)), (.3, (.27, .24, .09)), (.55, (.60, .51, .20)), (.8, (.88, .80, .50)), (1, (.98, .95, .84))]); w = sstep(.68, .88, V)[..., None]; o = o * (1 - .55 * w) + np.clip(g[..., None] * np.array([1.12, 1.10, 1.02]) + .12, 0, 1) * .55 * w; return o * .85 + c * .15


def walleye_fin(c, S, T, f): g = np.clip(c.mean(2) * 1.2, 0, 1); return ramp(g, [(0, (.05, .05, .03)), (.5, (.50, .44, .22)), (1, (.95, .90, .68))]) * .85 + c * .15


def ghost(c, X, V, Z, s):
    d = detail(c, 60, .30)[..., None]; n = noise2(X.shape, 160, 91, 3)[..., None]; o = ramp(V, [(0, (.80, .72, .70)), (.35, (.90, .83, .80)), (.7, (.95, .90, .87)), (1, (.97, .94, .92))]) * (1 + .018 * n); flush = (np.exp(-((X - 2470) / 130) ** 2 - ((V - .6) / .25) ** 2))[..., None] * .35; return np.clip((o * (1 - flush) + np.array([.90, .58, .56]) * flush) * d, 0, 1)


def ghost_fin(c, S, T, f): return np.clip(ramp(T, [(0, (.94, .84, .80)), (1, (.90, .72, .66))]) * detail(c, 30, .35)[..., None], 0, 1)
def pink_eye(c, r): g = c.mean(2)[..., None]; return np.where(r[..., None] < .47, np.array([.42, .03, .05]), np.array([.86, .42, .42])) * (1 - sstep(.80, .95, r)[..., None] * .4) * (.75 + .5 * g)


def albino(c, X, V, Z, s):
    d = detail(c, 60, .42)[..., None]; g = c.mean(2); m = np.clip((ndi.gaussian_filter(g, 60) - ndi.gaussian_filter(g, 3)) * 7, 0, 1)[..., None] * (1 - sstep(2250, 2400, X)[..., None]); o = ramp(V, [(0, (.90, .80, .62)), (.3, (.95, .87, .72)), (.65, (.97, .92, .83)), (1, (.98, .95, .91))]); o = o * (1 - .5 * m) + np.array([.90, .68, .47]) * .5 * m; f = np.exp(-((X - 2430) / 150) ** 2)[..., None] * .28; return np.clip((o * (1 - f) + np.array([.93, .62, .56]) * f) * d, 0, 1)


def albino_fin(c, S, T, f): return np.clip(ramp(T, [(0, (.95, .84, .70)), (1, (.93, .66, .50))]) * detail(c, 40, .5)[..., None], 0, 1)


def snapper(c, X, V, Z, s):
    d = detail(c, 40, .26)[..., None]; n = noise2(X.shape, 160, 95, 2)[..., None]; o = ramp(V, [(0, (.50, .17, .14)), (.22, (.64, .26, .21)), (.48, (.76, .43, .36)), (.72, (.86, .64, .57)), (1, (.93, .84, .79))]) * (1 + .03 * n); o = o * d; h = sstep(2250, 2400, X)[..., None] * .5; g = ndi.gaussian_filter(c.mean(2), 80)[..., None]; return np.clip(o * (1 - h) + o * np.clip(c.mean(2)[..., None] / (g + .05), .5, 1.5) * h, 0, 1)


def tuna_fin(c, S, T, f): return np.array([.10, .10, .13]) * detail(c, 25, .6)[..., None] + .10 * T[..., None] + .16 * (1 - sstep(0, .25, T))[..., None] if f["name"] == "pectoral" else c
def snapper_fin(c, S, T, f): o = ramp(T, [(0, (.80, .47, .39)), (.7, (.70, .32, .25)), (1, (.50, .17, .14))]) * detail(c, 25, .5)[..., None]; return np.clip(o, 0, 1)
def red_eye(c, r): return np.where(r[..., None] < .46, np.array([.02, .015, .02]), np.array([.72, .17, .09]) * (1 - .45 * sstep(.75, .95, r)[..., None]))


SPEC = {
    "koi": dict(like="carp", length=.50, recolor=koi, recolor_fin=koi_fin, relief=.7),
    "golden_koi": dict(like="carp", length=.62, recolor=gold, recolor_fin=gold_fin, relief=1.1),
    "sunfish": dict(pic="sunfish", length=.24, style="deep", end=590, gill=2310, fat=.34, snout=.62, jaw=18, eye=(2845, 945, 80),
        mouth=([(2985, 1140), (3020, 1092), (3050, 1050), (3083, 1014)], [(2985, 1140), (3030, 1100), (3070, 1064), (3100, 1056)]), fix_low=[(2000, 1542), (2290, 1530)],
        fins=dict(tail=("tail", [(600, 815), (550, 900), (540, 1010), (555, 1110), (605, 1195)], [(150, 590), (85, 800), (130, 1000), (85, 1200), (170, 1425)], dict(mid=[(380, 670), (320, 850), (320, 1010), (320, 1150), (390, 1350)])),
            dorsal=("top", [(1100, 715), (1200, 610), (1350, 520), (1500, 460), (1800, 395), (2000, 375), (2285, 392)], [(860, 700), (815, 420), (900, 235), (1100, 210), (1330, 205), (1560, 165), (1800, 85), (2000, 80), (2200, 265), (2310, 380)]),
            anal=("low", [(1120, 1225), (1250, 1360), (1400, 1480), (1560, 1560), (1750, 1580)], [(860, 1240), (810, 1400), (880, 1590), (1050, 1720), (1380, 1745), (1540, 1755), (1680, 1705), (1780, 1595)]),
            pelvic=("pelvic", [(2290, 1530), (2150, 1534), (2000, 1542)], [(2180, 1800), (2060, 1930), (1900, 2000), (1930, 1850), (1930, 1680)]),
            pectoral=("pect", [(2330, 1085), (2290, 1235)], [(1700, 850), (1790, 1010), (1880, 1140), (1990, 1225), (2100, 1240)]))),
    "bullhead_catfish": dict(pic="bullhead", length=.33, style="cat", end=480, gill=2480, fat=.82, head_fat=1.25, snout=.72, jaw=16, eye=(2790, 665, 35), bulge=.3, relief=.6,
        mouth=([(2870, 745), (2935, 724), (3008, 704)], [(2870, 745), (2930, 742), (2997, 742)]), fix_top=[(2850, 590), (2920, 612), (2975, 650)], fix_low=[(2000, 1014), (2100, 1010), (2250, 975), (2400, 930), (2520, 900), (2650, 872), (2780, 862), (2900, 812), (2960, 775)],
        whiskers=[([(2885, 728, 92), (2810, 850, 150), (2660, 1000, 190), (2450, 1110, 205)], 13), ([(2895, 805, 52), (2865, 900, 72), (2850, 1000, 85)], 7), ([(2925, 795, 24), (2960, 880, 32), (2965, 970, 36)], 7), ([(2895, 605, 34), (2935, 530, 50), (2955, 450, 58)], 6)],
        fins=dict(tail=("tail", [(510, 500), (440, 560), (430, 650), (440, 740), (510, 790)], [(150, 335), (110, 500), (125, 660), (90, 800), (105, 925)], dict(mid=[(330, 370), (270, 520), (270, 650), (270, 760), (320, 880)])),
            adipose=("top", [(735, 508), (860, 480), (1010, 432)], [(700, 480), (750, 380), (880, 380), (1015, 420)]),
            dorsal=("top", [(1890, 375), (2000, 372), (2130, 372)], [(1700, 330), (1655, 200), (1665, 85), (1870, 120), (2140, 355)]),
            anal=("low", [(680, 770), (900, 830), (1150, 870), (1450, 920)], [(550, 800), (540, 900), (700, 1045), (1000, 1125), (1250, 1080), (1470, 940)]),
            pelvic=("pelvic", [(1860, 1000), (1700, 972), (1540, 950)], [(1730, 1140), (1540, 1180), (1420, 1100), (1480, 980)]),
            pectoral=("pect", [(2500, 812), (2490, 850)], [(2170, 915), (2115, 960), (2115, 1010), (2210, 1038), (2330, 990)]))),
    "carp": dict(pic="carp", length=.66, style="trout", end=640, gill=2460, fat=.56, head_fat=1.1, snout=.6, jaw=14, eye=(2878, 820, 46),
        mouth=([(3000, 950), (3050, 938), (3094, 924)], [(3000, 950), (3040, 960), (3076, 976)]), fix_low=[(1600, 1095), (1880, 1105), (2000, 1110), (2200, 1108), (2400, 1098), (2560, 1068), (2850, 1018), (2980, 1002)],
        whiskers=[([(2990, 955, 58), (2968, 1000, 78), (2955, 1045, 84)], 8)],
        fins=dict(tail=("tail", [(690, 612), (610, 700), (600, 790), (610, 880), (690, 930)], [(140, 285), (175, 480), (330, 740), (175, 930), (80, 1125)], dict(mid=[(430, 415), (420, 590), (460, 770), (400, 920), (390, 1090)])),
            dorsal=("top", [(1025, 600), (1200, 540), (1500, 475), (1800, 405), (2000, 375), (2060, 378)], [(870, 570), (870, 515), (1050, 380), (1350, 300), (1630, 215), (1675, 85), (1850, 155), (2080, 365)]),
            anal=("low", [(1010, 950), (1130, 1010), (1290, 1062)], [(860, 960), (820, 1200), (900, 1272), (1060, 1235), (1300, 1085)]),
            pelvic=("pelvic", [(1880, 1105), (1780, 1101), (1680, 1098)], [(1770, 1255), (1610, 1350), (1510, 1315), (1580, 1120)]),
            pectoral=("pect", [(2475, 958), (2455, 990)], [(2100, 1075), (2062, 1220), (2100, 1280), (2235, 1225), (2355, 1115)]))),
    "bluegill": dict(pic="bluegill", length=.23, style="deep", end=585, gill=2330, fat=.34, snout=.62, jaw=18, eye=(2826, 838, 66), recolor=lambda *a: bluegill(*a), recolor_fin=lambda *a: bluegill_fin(*a),
        mouth=([(2910, 1055), (2980, 1010), (3030, 965), (3073, 932)], [(2910, 1055), (2990, 1025), (3050, 980), (3097, 950)]), fix_low=[(1860, 1490), (2050, 1480), (2260, 1455)],
        fins=dict(tail=("tail", [(600, 715), (545, 790), (525, 900), (550, 1000), (600, 1085)], [(190, 545), (160, 720), (195, 900), (115, 1080), (190, 1245)], dict(mid=[(400, 595), (340, 750), (340, 905), (320, 1040), (400, 1185)])),
            dorsal=("top", [(1120, 685), (1220, 590), (1330, 490), (1470, 430), (1700, 400), (2000, 375), (2270, 365)], [(890, 670), (815, 420), (880, 255), (1050, 182), (1300, 205), (1500, 185), (1750, 105), (1910, 95), (2160, 270), (2290, 362)]),
            anal=("low", [(1100, 1130), (1210, 1270), (1350, 1385), (1540, 1462)], [(900, 1135), (790, 1200), (780, 1330), (880, 1460), (1050, 1565), (1240, 1580), (1420, 1535), (1560, 1475)]),
            pelvic=("pelvic", [(2200, 1455), (2030, 1475), (1870, 1490)], [(2000, 1645), (1900, 1730), (1775, 1790), (1815, 1690), (1805, 1530)]),
            pectoral=("pect", [(2262, 1050), (2195, 1195)], [(1595, 820), (1700, 965), (1790, 1090), (1890, 1200), (2060, 1210)]))),
    "creek_chub": dict(pic="chub", length=.24, style="trout", end=570, gill=2440, fat=.62, head_fat=1.1, snout=.62, jaw=15, eye=(2848, 551, 52), gamma=1.1,
        mouth=([(2915, 688), (3010, 640), (3095, 602)], [(2915, 688), (3010, 656), (3086, 630)]), fix_low=[(1380, 818), (1500, 828), (1620, 840), (1800, 862), (2000, 893), (2250, 885), (2500, 845)],
        fins=dict(tail=("tail", [(600, 405), (560, 470), (545, 545), (555, 630), (610, 705)], [(115, 245), (150, 360), (275, 530), (100, 715), (100, 815)], dict(mid=[(400, 295), (370, 420), (400, 540), (360, 655), (400, 755)])),
            dorsal=("top", [(1300, 375), (1400, 345), (1530, 295), (1680, 255)], [(1115, 320), (1120, 230), (1180, 160), (1330, 98), (1500, 165), (1690, 250)]),
            anal=("low", [(1000, 715), (1150, 770), (1330, 815)], [(930, 720), (970, 800), (1110, 895), (1240, 870), (1345, 825)]),
            pelvic=("pelvic", [(1835, 868), (1740, 852), (1640, 842)], [(1700, 955), (1480, 1005), (1490, 950), (1530, 860)]),
            pectoral=("pect", [(2465, 735), (2440, 800)], [(2290, 715), (2130, 790), (2080, 840), (2180, 920), (2320, 915)]))),
    "smallmouth_bass": dict(pic="smallmouth", length=.44, style="trout", end=560, gill=2320, fat=.54, head_fat=1.05, snout=.62, jaw=22, eye=(2784, 614, 56),
        mouth=([(2880, 790), (2960, 732), (3020, 690), (3066, 662)], [(2880, 790), (2970, 745), (3040, 706), (3097, 690)]), fix_low=[(1990, 1052), (2150, 1045), (2310, 1040)],
        fins=dict(tail=("tail", [(620, 490), (530, 560), (505, 660), (530, 770), (610, 860)], [(110, 310), (165, 500), (232, 665), (150, 830), (105, 1040)], dict(mid=[(380, 385), (350, 530), (370, 665), (340, 800), (360, 950)])),
            soft=("top", [(1090, 465), (1200, 400), (1350, 330), (1600, 300)], [(960, 470), (900, 360), (920, 200), (1030, 120), (1180, 100), (1400, 150), (1530, 200), (1610, 275)]),
            spines=("top", [(1610, 298), (1750, 290), (1950, 285), (2140, 297)], [(1605, 230), (1700, 180), (1850, 135), (1980, 130), (2100, 200), (2150, 290)]),
            anal=("low", [(1030, 855), (1130, 950), (1270, 1025), (1450, 1058)], [(855, 900), (855, 1010), (900, 1150), (1010, 1265), (1180, 1230), (1350, 1140), (1460, 1065)]),
            pelvic=("pelvic", [(2275, 1038), (2150, 1045), (2020, 1050)], [(2170, 1215), (2100, 1235), (2040, 1220), (2000, 1180), (2005, 1080)]),
            pectoral=("pect", [(2310, 745), (2275, 895)], [(1970, 635), (1950, 680), (2000, 800), (2060, 900), (2150, 905)]))),
    "walleye": dict(pic="walleye", length=.56, style="trout", end=570, gill=2400, fat=.66, head_fat=1.08, snout=.6, jaw=20, eye=(2868, 766, 50), recolor=walleye, recolor_fin=walleye_fin,
        mouth=([(2915, 916), (2990, 878), (3040, 850), (3076, 828)], [(2915, 916), (2990, 902), (3050, 888), (3097, 872)]), fix_low=[(1950, 1000), (2150, 990), (2350, 990)],
        fins=dict(tail=("tail", [(620, 645), (530, 690), (500, 765), (530, 830), (620, 880)], [(105, 505), (130, 650), (245, 775), (150, 920), (300, 1015)], dict(mid=[(390, 560), (360, 670), (380, 770), (340, 870), (440, 960)])),
            soft=("top", [(1000, 622), (1150, 585), (1350, 530), (1575, 505)], [(790, 620), (800, 590), (1000, 430), (1200, 278), (1320, 310), (1580, 490)]),
            spines=("top", [(1690, 492), (1850, 478), (2050, 473), (2350, 485)], [(1645, 480), (1670, 360), (1720, 240), (1850, 180), (2080, 100), (2155, 115), (2270, 250), (2360, 475)]),
            anal=("low", [(1110, 895), (1280, 935), (1450, 955)], [(985, 910), (1040, 1060), (1100, 1110), (1300, 1095), (1470, 960)]),
            pelvic=("pelvic", [(2310, 985), (2160, 985), (2005, 990)], [(2190, 1135), (2080, 1160), (1970, 1200), (1960, 1120), (1985, 1030)]),
            pectoral=("pect", [(2405, 780), (2375, 860)], [(2040, 695), (2050, 770), (2120, 850), (2200, 885), (2290, 878)]))),
    "salmon": dict(pic="salmon", length=.84, style="trout", end=490, gill=2560, fat=.55, head_fat=1.05, snout=.5, jaw=16, eye=(2882, 585, 34), relief=.7,
        mouth=([(2895, 714), (2950, 672), (3010, 632), (3095, 619)], [(2895, 714), (2960, 693), (3030, 673), (3098, 657)]), fix_low=[(1600, 880), (1900, 893), (2100, 891)],
        fins=dict(tail=("tail", [(530, 440), (450, 500), (425, 570), (445, 640), (530, 695)], [(115, 232), (165, 400), (200, 560), (165, 720), (105, 872)], dict(mid=[(330, 325), (310, 450), (320, 565), (310, 680), (320, 790)])),
            adipose=("top", [(880, 407), (940, 395), (1015, 380)], [(822, 388), (850, 352), (910, 350), (1015, 376)]),
            dorsal=("top", [(1680, 312), (1850, 308), (2075, 308)], [(1595, 300), (1680, 210), (1800, 98), (1870, 125), (2000, 260), (2085, 303)]),
            anal=("low", [(885, 712), (1040, 770), (1195, 810)], [(800, 720), (850, 830), (905, 907), (1050, 875), (1200, 815)]),
            pelvic=("pelvic", [(1890, 872), (1800, 870), (1700, 872)], [(1760, 950), (1600, 992), (1600, 960), (1670, 880)]),
            pectoral=("pect", [(2545, 768), (2500, 822)], [(2235, 728), (2270, 790), (2340, 842), (2440, 838)]))),
    "river_sturgeon": dict(pic="sturgeon", length=1.35, jaw=2, style="sturgeon", end=690, gill=2500, fat=.78, head_fat=1.1, eye=(2763, 380, 24), nose=(3098, 388), bulge=.25, chin=.84,
        fix_low=[(1260, 540), (1400, 552), (2150, 535), (2300, 522), (2500, 492)],
        whiskers=[([(2915, 458, 20), (2890, 500, 26), (2855, 530, 28)], 6), ([(2915, 458, 45), (2925, 500, 54), (2930, 530, 58)], 6)],
        fins=dict(tail=("tail", [(720, 378), (680, 410), (670, 445), (690, 475), (730, 494)], [(100, 190), (250, 275), (400, 390), (485, 475), (415, 595)], dict(mid=[(430, 262), (480, 335), (540, 420), (580, 470), (580, 535)])),
            dorsal=("top", [(980, 320), (1060, 285), (1180, 235)], [(900, 318), (985, 255), (950, 125), (1040, 145), (1190, 228)]),
            anal=("low", [(980, 520), (1060, 540), (1130, 545)], [(930, 540), (955, 620), (920, 755), (1020, 710), (1110, 570)]),
            pelvic=("pelvic", [(1390, 545), (1330, 547), (1275, 545)], [(1340, 615), (1260, 660), (1265, 620), (1265, 560)]),
            pectoral=("pect", [(2500, 445), (2440, 475)], [(2420, 590), (2330, 655), (2240, 670), (2225, 590), (2310, 495)]))),
    "perch": dict(pic="perch", length=.29, style="trout", end=590, gill=2400, fat=.46, head_fat=1.05, snout=.6, jaw=18, eye=(2848, 845, 66),
        mouth=([(2900, 992), (2980, 958), (3040, 935), (3098, 910)], [(2900, 992), (2990, 972), (3045, 953), (3092, 935)]), fix_low=[(1900, 1197), (2100, 1195), (2350, 1188)],
        fins=dict(tail=("tail", [(620, 735), (530, 790), (500, 870), (525, 950), (610, 992)], [(120, 535), (115, 680), (228, 880), (130, 1060), (150, 1155)], dict(mid=[(380, 620), (340, 740), (370, 880), (340, 1000), (400, 1080)])),
            soft=("top", [(1000, 722), (1150, 680), (1330, 615), (1510, 585)], [(800, 690), (850, 590), (960, 465), (1120, 410), (1300, 470), (1515, 575)]),
            spines=("top", [(1600, 575), (1760, 525), (2000, 488), (2340, 497)], [(1525, 580), (1580, 420), (1700, 215), (1850, 140), (1980, 98), (2060, 120), (2190, 270), (2350, 490)]),
            anal=("low", [(1000, 995), (1150, 1085), (1310, 1165)], [(875, 1005), (860, 1120), (880, 1220), (1070, 1265), (1210, 1220), (1325, 1170)]),
            pelvic=("pelvic", [(2315, 1188), (2190, 1193), (2070, 1195)], [(2150, 1325), (1930, 1370), (1940, 1290), (1985, 1210)]),
            pectoral=("pect", [(2420, 905), (2380, 1030)], [(2120, 820), (1990, 850), (2020, 950), (2110, 1055), (2260, 1065)]))),
    "crappie": dict(pic="crappie", length=.33, style="deep", end=660, gill=2300, fat=.36, snout=.62, jaw=22, eye=(2800, 873, 72),
        mouth=([(2850, 1082), (2940, 1020), (3010, 970), (3054, 935)], [(2850, 1082), (2950, 1040), (3030, 992), (3097, 955)]), fix_low=[(1850, 1250), (2050, 1256), (2250, 1258)],
        fins=dict(tail=("tail", [(690, 590), (630, 680), (615, 760), (630, 860), (690, 950)], [(220, 390), (170, 560), (190, 760), (105, 1000), (170, 1115)], dict(mid=[(450, 470), (400, 630), (400, 765), (370, 920), (440, 1060)])),
            dorsal=("top", [(1220, 575), (1320, 490), (1450, 410), (1620, 365), (1890, 322)], [(1010, 540), (985, 400), (1040, 210), (1180, 100), (1400, 120), (1620, 180), (1800, 250), (1900, 315)]),
            anal=("low", [(1090, 980), (1220, 1080), (1400, 1180), (1600, 1230), (1775, 1245)], [(900, 995), (860, 1130), (880, 1320), (1000, 1420), (1200, 1450), (1450, 1410), (1640, 1355), (1790, 1255)]),
            pelvic=("pelvic", [(2235, 1258), (2120, 1258), (2000, 1254)], [(2080, 1440), (1990, 1490), (1860, 1540), (1870, 1420), (1900, 1290)]),
            pectoral=("pect", [(2275, 965), (2185, 1055)], [(1865, 745), (1880, 850), (1930, 980), (2000, 1055), (2090, 1065)]))),
    "rainbow_trout": dict(like="salmon", length=.48, tall=1.07, recolor=rainbow, recolor_fin=rainbow_fin),
    "brown_trout": dict(like="salmon", length=.50, tall=1.12, fat=.58, recolor=brown, recolor_fin=brown_fin,
        swap=dict(tail=("tail", [(530, 440), (450, 500), (425, 570), (445, 640), (530, 695)], [(150, 265), (165, 410), (175, 560), (165, 710), (140, 840)], dict(mid=[(330, 325), (310, 450), (300, 565), (310, 680), (320, 790)])))),
    "lake_trout": dict(like="salmon", length=.72, tall=1.10, fat=.62, recolor=laker, recolor_fin=laker_fin),
    "channel_catfish": dict(pic="channelcat", length=.62, style="cat", end=610, gill=2430, fat=.78, head_fat=1.2, snout=.74, jaw=14, eye=(2774, 592, 28), bulge=.3, relief=.7,
        mouth=([(2890, 690), (2955, 660), (3022, 628)], [(2890, 690), (2940, 683), (2990, 674)]), fix_top=[(2800, 522), (2870, 543), (2940, 570), (2985, 595)], fix_low=[(1950, 862), (2150, 870), (2300, 858), (2450, 815), (2600, 783), (2700, 762), (2800, 747), (2900, 735), (2955, 712)], patches=[([(2872, 655), (2960, 650), (2985, 690), (2930, 745), (2865, 745)], -120)],
        whiskers=[([(2915, 672, 88), (2890, 790, 140), (2820, 930, 180), (2690, 1030, 200), (2560, 1045, 205)], 12), ([(2900, 725, 48), (2890, 810, 62), (2880, 900, 68)], 6), ([(2935, 718, 22), (2945, 810, 28), (2930, 900, 32)], 6), ([(2900, 562, 30), (2905, 510, 42), (2915, 445, 48)], 5)],
        fins=dict(tail=("tail", [(640, 460), (600, 540), (590, 612), (600, 690), (640, 770)], [(100, 375), (240, 530), (390, 627), (200, 725), (115, 825)], dict(mid=[(400, 395), (430, 530), (495, 620), (420, 715), (400, 820)])),
            adipose=("top", [(1010, 480), (1120, 445), (1290, 408)], [(962, 470), (985, 415), (1060, 396), (1290, 402)]),
            dorsal=("top", [(2080, 400), (2170, 398), (2285, 398)], [(1985, 325), (1962, 200), (2005, 100), (2110, 125), (2200, 255), (2295, 390)]),
            anal=("low", [(940, 742), (1100, 785), (1300, 830), (1500, 852)], [(835, 765), (845, 880), (990, 985), (1180, 1045), (1320, 1045), (1420, 975), (1530, 880)]),
            pelvic=("pelvic", [(1905, 840), (1800, 838), (1680, 845)], [(1850, 925), (1750, 995), (1680, 1010), (1652, 930), (1660, 865)]),
            pectoral=("pect", [(2495, 725), (2440, 795)], [(2280, 722), (2220, 820), (2235, 910), (2330, 915), (2405, 850)]))),
    "ghost_catfish": dict(like="channel_catfish", length=.56, recolor=ghost, recolor_fin=ghost_fin, recolor_eye=pink_eye, relief=.6),
    "northern_pike": dict(pic="pike", length=.86, style="pike", end=530, gill=2390, fat=.62, head_fat=1.1, snout=.62, jaw=18, eye=(2740, 443, 31),
        mouth=([(2860, 598), (2950, 575), (3020, 556), (3082, 542)], [(2860, 598), (2960, 588), (3040, 575), (3098, 556)]), fix_low2=[(640, 611), (700, 611), (760, 614)], fix_low=[(1900, 735), (2250, 713), (2400, 703), (2500, 697), (2580, 690)],
        fins=dict(tail=("tail", [(565, 392), (495, 440), (465, 495), (485, 560), (550, 618)], [(105, 203), (130, 350), (200, 480), (115, 620), (130, 755)], dict(mid=[(360, 290), (320, 395), (340, 490), (310, 590), (350, 690)])),
            dorsal=("top", [(830, 378), (940, 325), (1060, 303), (1205, 301)], [(685, 365), (658, 270), (700, 160), (850, 98), (970, 110), (1100, 210), (1215, 296)]),
            anal=("low", [(800, 625), (910, 690), (1080, 718)], [(670, 622), (612, 740), (650, 845), (760, 870), (950, 815), (1095, 725)]),
            pelvic=("pelvic", [(1745, 742), (1680, 735), (1600, 730)], [(1650, 860), (1540, 948), (1512, 860), (1530, 760)]),
            pectoral=("pect", [(2500, 690), (2400, 695)], [(2455, 815), (2360, 950), (2308, 935), (2308, 810), (2345, 735)]))),
    "muskie": dict(pic="muskie", length=1.02, style="pike", end=460, gill=2390, fat=.62, head_fat=1.1, snout=.62, jaw=16, eye=(2736, 434, 33),
        mouth=([(2870, 566), (2950, 537), (3010, 510), (3068, 497)], [(2870, 566), (2950, 558), (3040, 547), (3097, 530)]), fix_low=[(1700, 684), (2200, 681), (2360, 674), (2470, 668), (2560, 664)],
        fins=dict(tail=("tail", [(510, 356), (430, 400), (395, 460), (425, 530), (510, 578)], [(100, 212), (160, 360), (224, 475), (165, 610), (105, 745)], dict(mid=[(320, 282), (300, 380), (310, 465), (290, 570), (310, 670)])),
            dorsal=("top", [(830, 342), (950, 300), (1140, 287)], [(720, 320), (700, 280), (770, 160), (860, 98), (960, 125), (1060, 220), (1152, 282)]),
            anal=("low", [(710, 568), (840, 630), (990, 672)], [(650, 572), (608, 670), (622, 780), (700, 787), (850, 745), (1002, 678)]),
            pelvic=("pelvic", [(1615, 685), (1560, 684), (1500, 682)], [(1545, 790), (1412, 862), (1400, 830), (1425, 705)]),
            pectoral=("pect", [(2450, 645), (2355, 655)], [(2400, 745), (2270, 870), (2248, 850), (2275, 705)]))),
    "albino_muskie": dict(like="muskie", length=.98, recolor=albino, recolor_fin=albino_fin, recolor_eye=pink_eye),
    "sea_bass": dict(pic="seabass", length=.44, style="trout", end=670, gill=2290, fat=.48, head_fat=1.05, snout=.62, jaw=18, eye=(2802, 757, 62), relief=.7,
        mouth=([(2850, 1035), (2940, 985), (3000, 948), (3065, 922)], [(2850, 1035), (2940, 1008), (3010, 980), (3096, 972)]), fix_low=[(1800, 1252), (2000, 1258), (2380, 1202)],
        fins=dict(tail=("tail", [(720, 645), (665, 720), (650, 800), (665, 880), (730, 955)], [(105, 450), (225, 580), (100, 765), (195, 930), (225, 1060)], dict(mid=[(430, 525), (420, 660), (370, 785), (410, 910), (470, 1030)])),
            soft=("top", [(1140, 585), (1300, 500), (1480, 440), (1615, 418)], [(1000, 570), (880, 495), (785, 375), (900, 260), (1130, 208), (1300, 230), (1500, 300), (1625, 380)]),
            spines=("top", [(1630, 416), (1800, 400), (2050, 383), (2330, 420)], [(1615, 315), (1740, 225), (1930, 95), (2070, 115), (2190, 140), (2280, 285), (2345, 400)]),
            anal=("low", [(1335, 1085), (1460, 1150), (1620, 1202)], [(1170, 1090), (1000, 1200), (980, 1345), (1280, 1375), (1500, 1330), (1640, 1215)]),
            pelvic=("pelvic", [(2320, 1208), (2200, 1222), (2060, 1250)], [(2210, 1405), (2100, 1500), (1910, 1605), (1945, 1400), (1985, 1280)]),
            pectoral=("pect", [(2255, 860), (2130, 1000)], [(1745, 638), (1628, 700), (1655, 850), (1750, 1010), (1900, 1052), (2040, 1040)]))),
    "red_snapper": dict(like="sea_bass", length=.60, recolor=snapper, recolor_fin=snapper_fin, recolor_eye=red_eye, relief=.45,
        swap=dict(tail=("tail", [(720, 645), (665, 720), (650, 800), (665, 880), (730, 955)], [(215, 490), (275, 640), (350, 785), (275, 915), (225, 1040)], dict(mid=[(480, 560), (460, 680), (480, 790), (460, 900), (490, 1010)])))),
    "barracuda": dict(pic="barracuda", length=.98, style="pike", end=480, gill=2290, fat=.66, head_fat=1.08, snout=.5, jaw=14, eye=(2629, 490, 42), relief=.7,
        mouth=([(2770, 598), (2860, 575), (2960, 552), (3055, 538)], [(2770, 598), (2860, 592), (2970, 584), (3097, 596)]),
        fins=dict(tail=("tail", [(510, 388), (445, 440), (430, 495), (445, 550), (500, 597)], [(98, 155), (200, 350), (290, 497), (200, 650), (110, 825)], dict(mid=[(330, 295), (330, 410), (365, 496), (330, 590), (320, 700)])),
            soft=("top", [(990, 385), (1090, 358), (1200, 330)], [(893, 310), (1000, 205), (985, 95), (1100, 205), (1212, 322)]),
            spines=("top", [(1700, 356), (1800, 356), (1960, 362)], [(1695, 305), (1745, 210), (1800, 155), (1885, 250), (1972, 356)]),
            anal=("low", [(940, 645), (1040, 700), (1135, 725)], [(843, 700), (852, 800), (865, 882), (1000, 805), (1145, 732)]),
            pelvic=("pelvic", [(2070, 742), (2010, 745), (1945, 748)], [(2000, 828), (1938, 890), (1933, 850), (1933, 770)]),
            pectoral=("pect", [(2262, 528), (2238, 612)], [(2018, 498), (2055, 560), (2105, 605), (2170, 624)]))),
    "swordfish": dict(pic="swordfish", length=1.75, style="tuna", end=575, gill=2030, fat=.66, head_fat=1.02, snout=.5, jaw=12, eye=(2299, 772, 37), lip=7, round=5, bill=True, middle=(1400, 790), tip=[(2465, 34), (2600, 25), (2800, 17), (3098, 7)], jaw_soft=180,
        mouth=([(2240, 864), (2330, 846), (2420, 834), (2600, 812), (2800, 806), (3098, 801)], [(2240, 864), (2330, 860), (2410, 860), (2465, 862)]), fix_top=[(715, 668), (850, 645)], fix_low=[(760, 832), (870, 862), (1700, 1020), (1870, 1014), (2040, 988)], patches=[],
        fins=dict(tail=("tail", [(610, 682), (560, 710), (545, 740), (560, 768), (610, 795)], [(135, 238), (330, 500), (388, 727), (318, 930), (98, 1190)], dict(mid=[(430, 460), (430, 610), (470, 735), (450, 845), (400, 985)])),
            dorsal=("top", [(1750, 550), (1850, 527), (2030, 527)], [(1735, 525), (1835, 360), (1695, 95), (1865, 175), (2000, 430), (2045, 520)]),
            anal=("low", [(1070, 922), (1140, 950), (1230, 972)], [(1062, 965), (1075, 1070), (1045, 1192), (1150, 1105), (1245, 982)]),
            pectoral=("pect", [(2000, 972), (1885, 968)], [(1965, 1150), (1870, 1310), (1798, 1350), (1850, 1170), (1850, 1015)]))),
    "yellowfin_tuna": dict(pic="tuna", length=1.15, style="tuna", end=510, gill=2150, fat=.72, head_fat=1.0, snout=.55, jaw=6, eye=(2724, 655, 62), middle=(1700, 650), gamma=1.0, patch=(0, 135), recolor_fin=tuna_fin,
        mouth=([(2780, 800), (2860, 760), (2960, 712), (3055, 686)], [(2780, 800), (2870, 797), (2990, 803), (3097, 836)]), fix_top=[(570, 600), (700, 568), (850, 516), (1000, 458), (1150, 405), (1780, 254), (1900, 252), (2000, 255), (2100, 268)], fix_low=[(560, 686), (700, 728), (850, 795), (1000, 872), (1080, 912), (1750, 1052), (1900, 1062)],
        fins=dict(tail=("tail", [(550, 603), (510, 622), (500, 645), (510, 665), (550, 684)], [(255, 283), (335, 500), (345, 645), (320, 760), (98, 1105)], dict(mid=[(420, 480), (420, 585), (425, 645), (420, 700), (330, 880)])),
            second=("top", [(1290, 318), (1350, 292), (1440, 270)], [(1278, 220), (1210, 145), (1138, 98), (1290, 145), (1455, 264)]),
            first=("top", [(1790, 254), (1950, 250), (2100, 268)], [(1785, 215), (1800, 193), (1910, 198), (2110, 258)]),
            finlets=("top", [(620, 590), (800, 534), (980, 466), (1110, 422)], [(600, 545), (780, 485), (960, 415), (1095, 372)], dict(thick=5)),
            keelets=("low", [(530, 682), (700, 728), (880, 808), (1030, 888)], [(510, 735), (680, 785), (855, 868), (1000, 945)], dict(thick=5)),
            anal=("low", [(1095, 915), (1150, 948), (1230, 966)], [(1092, 990), (1000, 1100), (900, 1197), (1080, 1105), (1245, 972)]),
            pelvic=("pelvic", [(2100, 1065), (2020, 1066), (1930, 1064)], [(2000, 1155), (1900, 1212), (1832, 1202), (1868, 1100)]),
            pectoral=("pect", [(2140, 612), (2140, 672)], [(1290, 572), (1600, 604), (1870, 648), (1900, 692), (2060, 692)]))),
}
