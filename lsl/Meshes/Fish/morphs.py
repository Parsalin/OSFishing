"""python morphs.py <morph> <built fish folder>... [--seed n] [--out folder]
A colour morph of a finished fish: reads its .dae and _skin.png, writes only a new skin,
<fish>/morphs/<fish>_<morph>_skin.png. Mesh, bumps and animations stay the same, so in-world it is one texture.
The pattern is made in space round the fish, not on the flat picture, so patches run on from body to fins
on any shape. Both sides of a fish share one picture, so both sides match. Another --seed = another pattern."""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import check


def places(d, N):
    """Where on the fish each texel of the picture sits; lengths as shares of the fish's length."""
    size = np.ptp(d["P"], 0).max(); P = (d["P"] - d["P"].mean(0)) / size; P = np.stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1); out = np.zeros((N, N, 3)); done = np.zeros((N, N), bool)
    T = np.stack([d["UV"][:, 0] * N - .5, (1 - d["UV"][:, 1]) * N - .5], 1)
    for f in d["F"]:
        t = T[f]; x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int), N - 1); e1, e2 = t[1] - t[0], t[2] - t[0]; k = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(k) < 1e-9 or x1 < x0 or y1 < y0: continue
        y, x = np.mgrid[y0:y1 + 1, x0:x1 + 1]; dx, dy = x - t[0, 0], y - t[0, 1]; a = (dx * e2[1] - dy * e2[0]) / k; b = (e1[0] * dy - e1[1] * dx) / k; m = (a > -.01) & (b > -.01) & (a + b < 1.01)
        out[y[m], x[m]] = P[f[0]] * (1 - a - b)[m][:, None] + P[f[1]] * a[m][:, None] + P[f[2]] * b[m][:, None]; done[y[m], x[m]] = True
    i = ndi.distance_transform_edt(~done, return_distances=False, return_indices=True); return out[i[0], i[1]]


def noise3(p, cell, seed, octaves=3):
    """Smooth noise in space, unit spread."""
    r = np.random.default_rng(seed); o = 0
    for k in range(octaves): g = r.standard_normal((48, 48, 48)); o = o + .5 ** k * ndi.map_coordinates(g, np.moveaxis(p / (cell / 2 ** k) + 24 + r.uniform(0, 1, 3), -1, 0), order=3, mode="wrap")
    return (o - o.mean()) / o.std()


step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def piebald(c, a, p, seed):
    """Irregular patches without pigment; the skin's own light and dark shows through them."""
    n = noise3(p, .20, seed, 3) + .10 * noise3(p, .012, seed + 1, 2); m = step(.02, .16, n)[..., None]; g = c.mean(2); lum = np.clip((g + .10) / (ndi.gaussian_filter(g, 22) + .10), .55, 1.35)[..., None] ** .6
    white = np.array([.93, .89, .86]) * lum * (1 - .05 * step(-.02, .15, p[..., 2])[..., None]); see = a[:len(a) // 3].mean() < .9      # a see-through animal: the patches are milky
    return c * (1 - m) + white * m, (np.clip(a + .30 * m[..., 0] * (a > .05), 0, .97) if see else a)


# ------------------------------------------------------------------ koi. Made from golden_koi, whose skin is plain; they fit koi too.
WHITE, RED, INK = np.array([.94, .92, .88]), np.array([.83, .17, .05]), np.array([.05, .05, .065])


def scales(c, r=20, k=.8): g = c.mean(2); return np.clip((g + .04) / (ndi.gaussian_filter(g, r) + .04), .5, 1.5)[..., None] ** k
def over(base, col, m): return base * (1 - m[..., None]) + col * m[..., None]
def rough(p, seed): return .07 * noise3(p, .012, seed + 90, 2)


def kohaku(c, a, p, seed):
    """White with red saddles over the back."""
    d = scales(c, k=.6); n = noise3(p * [1, .8, .5], .125, seed, 2) + rough(p, seed); x, z = p[..., 0], p[..., 2]
    m = step(.0, .10, n + 11 * (z - .035)) * step(.30, .27, x) * step(-.35, -.33, x + .025 * noise3(p, .05, seed + 7, 3)) * step(.20, .17, z); return over(WHITE * d, RED * d, m), a


def showa(c, a, p, seed):
    """Black, broken by red and by white."""
    d = scales(c, k=.6); z = p[..., 2]; r = step(.0, .08, noise3(p, .20, seed, 2) + rough(p, seed) + 3 * z); k = step(-.05, .05, noise3(p, .17, seed + 5, 2) + rough(p, seed + 5) + 2 * z)
    return over(over(WHITE * d, RED * d, r), INK * (.4 + .9 * d ** 2), k), a


def asagi(c, a, p, seed):
    """Blue-grey net over the back, orange belly, cheeks and fin roots, pale head."""
    d = scales(c, 14, 1); z, x = p[..., 2], p[..., 0]; w = .012 * noise3(p, .09, seed, 3); net = np.clip((1.0 - d[..., 0]) * 3.2, 0, 1); body = over(np.array([.17, .27, .38]) * d ** .5, np.array([.66, .74, .79]), net)
    head = step(.13, .17, x + w); o = over(body, np.array([.72, .77, .80]) * d ** .7, head); o = over(o, np.array([.80, .78, .74]) * d ** .6, step(-.015, -.05, z + w) * .75)
    return over(o, np.array([.82, .30, .08]) * d ** .7, step(-.045, -.075, z + 1.6 * w)), a


def tancho(c, a, p, seed):
    """Pure white with one red sun on the head."""
    d = scales(c, k=.55); q = np.sqrt((p[..., 0] - .25) ** 2 + (1.1 * p[..., 1]) ** 2) + .002 * noise3(p, .03, seed, 2); m = step(.056, .051, q) * step(.0, .012, p[..., 2]); return over(WHITE * d, RED * d ** .7, m), a


def utsuri(c, a, p, seed):
    """Yellow with black bands."""
    d = scales(c, k=.7); k = step(-.02, .07, noise3(p * [1.25, .8, .6], .16, seed, 2) + rough(p, seed)); return over(np.array([.95, .68, .10]) * d, INK * (.4 + .9 * d ** 2), k), a


MORPHS = dict(piebald=piebald, kohaku=kohaku, showa=showa, asagi=asagi, tancho=tancho, utsuri=utsuri)


def make(morph, D, seed=1, out=None):
    n = os.path.basename(os.path.normpath(D)); im = np.asarray(Image.open(os.path.join(D, n + "_skin.png")).convert("RGBA"), float) / 255; N = len(im); c, a = im[..., :3], im[..., 3]
    nc, na = MORPHS[morph](c, a, places(check.dae(os.path.join(D, n + ".dae")), N), seed)
    if "jelly" not in n: y, x = np.mgrid[0:N, 0:N] / N; keep = (y > .895) & (x > .785); nc, na = np.where(keep[..., None], c, nc), np.where(keep, a, na)      # eyes and inside of the mouth
    out = out or os.path.join(D, "morphs"); os.makedirs(out, exist_ok=True); f = os.path.join(out, f"{n}_{morph}_skin.png"); Image.fromarray((np.dstack([np.clip(nc, 0, 1), np.clip(na, 0, 1)]) * 255 + .5).astype("u1"), "RGBA").save(f, optimize=True); return f


if __name__ == "__main__":
    v = sys.argv[1:]; o = dict(seed=1, out=None)
    for k in o:
        if "--" + k in v: i = v.index("--" + k); o[k] = type(o[k] or "")(v[i + 1]); del v[i:i + 2]
    for D in v[1:]: print(make(v[0], D, **o))
