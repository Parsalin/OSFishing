"""python prep.py <picture name>...   makes _ref/std/<name>.png out of _ref/<name>.*: background gone, head to
the right, the fish 3000 wide with 100 around it. --grid <folder> also draws a ruler over it, for measuring.
All numbers in paintings.py are read off that ruler (x to the right, y down)."""
import sys, os, glob
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__))
# name: (faces left, how far a colour may be from the background's, rows/columns to cut first as shares l,t,r,b)
HOW = {n: (True, .10, None) for n in "chub smallmouth walleye salmon perch pike muskie seabass barracuda swordfish tuna ghostcat".split()}
HOW["chub"] = (True, .05, None); HOW["smallmouth"] = (True, .06, None); HOW["sturgeon"] = (True, .10, (0, .28, 0, .22))
def std(n, ref):
    flip, tol, cut = HOW.get(n, (False, .10, None)); f = [p for p in glob.glob(os.path.join(ref, n + ".*"))][0]; i = Image.open(f)
    a0 = None
    if i.mode in ("RGBA", "LA", "P"): i = i.convert("RGBA"); a0 = np.asarray(i, float)[..., 3] / 255; b = Image.new("RGBA", i.size, (255,) * 4); b.alpha_composite(i); i = b
    im = np.asarray(i.convert("RGB"), float) / 255
    if cut: h, w = im.shape[:2]; l, t, r, b = cut; im = im[int(t * h):int((1 - b) * h), int(l * w):int((1 - r) * w)]
    if flip: im = im[:, ::-1]
    k = 1400 / im.shape[1]; sm = ndi.zoom(im, (k, k, 1), order=1) if k < 1 else im
    # the background may shade slowly: fit a soft curve to the border and compare with it
    H, W = sm.shape[:2]; yy, xx = np.mgrid[0:H, 0:W] / np.array([H, W]).reshape(2, 1, 1); e = np.zeros((H, W), bool); m = max(4, W // 90); e[:m] = e[-m:] = True; e[:, :m] = e[:, -m:] = True
    A = np.stack([np.ones_like(xx), xx, yy, xx * yy, xx ** 2, yy ** 2], -1); keep = e.copy(); med = np.median(sm[e], 0); keep &= abs(sm - med).max(2) < .2
    bg = A @ np.linalg.lstsq(A[keep], sm[keep], rcond=None)[0]; near = abs(sm - bg).max(2) < tol; lab, _ = ndi.label(near); ids = np.unique(lab[e & near]); back = np.isin(lab, ids[ids > 0])
    fish = ndi.binary_opening(~back, iterations=1); lab, c = ndi.label(fish); big = np.argmax(ndi.sum(fish, lab, range(1, c + 1))) + 1; fish = lab == big
    ys, xs = np.where(fish); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); s = 3000 / (x1 - x0); r = im.shape[1] / sm.shape[1]; Hh = int((y1 - y0) * s) + 200
    gy, gx = np.mgrid[0:Hh, 0:3200]; gy, gx = (gy - 100) / s + y0, (gx - 100) / s + x0
    out = np.stack([ndi.map_coordinates(im[..., q], [gy * r, gx * r], order=1, mode="nearest") for q in range(3)], -1); al = np.clip((ndi.map_coordinates(ndi.gaussian_filter(fish.astype(float), .6), [gy, gx], order=1) - .25) * 2, 0, 1)
    os.makedirs(os.path.join(ref, "std"), exist_ok=True); Image.fromarray((np.dstack([out, al]) * 255 + .5).astype("u1"), "RGBA").save(os.path.join(ref, "std", n + ".png")); return out, al
if __name__ == "__main__":
    a = sys.argv[1:]; g = None; ref = os.path.join(HERE, "_ref")
    for k in ("--grid", "--ref"):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; g, ref = (v, ref) if k == "--grid" else (g, v)
    for n in a:
        c, al = std(n, ref); print(n, c.shape, flush=True)
        if g:
            i = Image.fromarray(((c * al[..., None] + (1 - al[..., None]) * np.array([.75, .85, .95])) * 255).astype("u1")); i = i.resize((1600, i.size[1] // 2)); d = ImageDraw.Draw(i)
            for x in range(0, 3200, 100): d.line([(x / 2, 0), (x / 2, i.size[1])], fill=(255, 0, 0) if x % 500 == 0 else (255, 150, 150)); d.text((x / 2 + 1, 0), str(x), fill=(200, 0, 0))
            for y in range(0, c.shape[0], 100): d.line([(0, y / 2), (1600, y / 2)], fill=(0, 0, 255) if y % 500 == 0 else (130, 150, 255)); d.text((1, y / 2), str(y), fill=(0, 0, 200))
            i.save(os.path.join(g, f"g_{n}.png"))
