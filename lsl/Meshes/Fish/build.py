"""python build.py <fish>... [--ref folder] [--out folder] [--sizes auto|50-150/25]     see README.md
--sizes also writes the rigged fish at those percentages into <fish>/sizes: an animesh cannot be resized in-world.
auto = as small and as big as that fish can get in the game (sizes.py)."""
import sys, importlib, time, subprocess, shutil
from fishkit import *
import moves, sizes
HERE = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[1:]
def opt(k, d):
    if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
    return d
REF = opt("--ref", os.path.join(HERE, "_ref")); OUT = opt("--out", HERE); SZ = int(opt("--size", 1024)); SIZES = opt("--sizes", "")
def size_list(n):
    if not SIZES: return []
    if SIZES == "auto": return [k for k in sizes.steps(n) if k != 100]
    lo, hi, by = [int(v) for v in SIZES.replace("/", "-").split("-")]; return [k for k in range(lo, hi + 1, by) if k != 100]
LODS = [("", {}), ("_LOD2", dict(nx=24, nu=5, nl=5, nm=5, fin=(8, 3), eye=(9, 2))), ("_LOD1", dict(nx=13, nu=3, nl=3, nm=3, fin=(5, 2), eye=(6, 1))), ("_LOD0", dict(nx=7, nu=2, nl=2, nm=2, fin=(3, 2), eye=(4, 1)))]
def groups(f, m):
    r = []
    for k in ("a_skin", "b_fins"):
        if any(p["mat"] == k for p in m.parts): g = m.merged(k); g["P"] = f.metres(g["P"]); r.append((k, g))
    return r
JAW = {"largemouth_bass": 20, "american_eel": 16, "summer_flounder": 18, "scalloped_hammerhead": 9, "blue_marlin": 12}      # degrees the jaw opens
def load(n):
    n = {"lake_lm_bass": "lake_bass", "snapping_turtle": "turtle", "spectral_jellyfish": "jellyfish", "largemouth_bass": "bass", "american_eel": "eel", "summer_flounder": "flounder", "scalloped_hammerhead": "hammerhead", "blue_marlin": "marlin"}.get(n, n)
    import paintings
    return paintings.make(n, REF) if n in paintings.SPEC else importlib.import_module(n).make(REF)
if __name__ == "__main__":
    def sized(N, d, tag, G, J, k):
        q = k / 100; e = os.path.join(d, "sizes"); write_dae(os.path.join(e, f"{N}_{k:03d}{tag}.dae"), f"{N}_{k:03d}", [(m, dict(g, P=g["P"] * q)) for m, g in G], N + "_skin.png", {b: p * q for b, p in J.items()})
    def sized_anims(N, d, fr, k):      # a big body moves slower: time goes with the root of its length, as it does for anything that swings or falls
        q = k / 100
        for a_, v in fr.items(): v = [(t * q ** .5, r, p * q) for t, r, p in v]; assert moves.peak_speed(v) < 400, (N, k, a_); write_anim(os.path.join(d, "sizes", f"{N}_{k:03d}_{a_}.anim"), v)
    for n in a:
        t = time.time(); f = load(n); N = f.name; d = os.path.join(OUT, N); os.makedirs(d, exist_ok=True); f.textures(d, SZ); tris = []; ks = size_list(N); ks and (shutil.rmtree(os.path.join(d, "sizes"), ignore_errors=True), os.makedirs(os.path.join(d, "sizes"), exist_ok=True), shutil.copy(os.path.join(d, N + "_skin.png"), os.path.join(d, "sizes"))); own = getattr(f, "frames", None); st, jaw = (None, 0) if own else (moves.STYLE[getattr(f, "style", None) or N], getattr(f, "jaw_open", None) or JAW[N])
        for tag, kw in LODS:
            m = f.build(**({**kw, **getattr(f, "detail", {})} if not tag else kw)); G = groups(f, m); J = f.rig(); tris.append(sum(len(g["F"]) for _, g in G))
            assert all(sum(g["W"][:, i].sum() for _, g in G) > .2 for i in range(len(J))), "a bone moves nothing: the viewer may drop its place"
            write_dae(os.path.join(d, f"{N}{tag}.dae"), N, G, N + "_skin.png", J)
            for k in ks: sized(N, d, tag, G, J, k)
            Mx = matrices(J, f.mount_pose() if own else moves.mount(st, jaw)); H = []      # the same fish set hard in a curve, mouth open, for a plaque
            for k, g in G: p, q = skin_points(g["P"], g["W"], Mx, g["N"]); H.append((k, dict(g, P=p, N=q)))
            write_dae(os.path.join(d, f"{N}_mount{tag}.dae"), N + "_mount", H, N + "_skin.png")
            if not tag:
                g = {k: np.concatenate([x[k] for _, x in G]) for k in ("P", "N", "UV", "W")}; g["F"] = np.concatenate([G[0][1]["F"], G[1][1]["F"] + len(G[0][1]["P"])])
                fr = f.frames(J, g["P"], g["W"]) if own else dict(swim=moves.swim(st, jaw), held=moves.held(st, jaw), flop=moves.flop(st, jaw, J, g["P"], g["W"])); sp = {k: round(moves.peak_speed(v)) for k, v in fr.items()}
                for k, v in fr.items(): write_anim(os.path.join(d, f"{N}_{k}.anim"), v)
                for k in ks: sized_anims(N, d, fr, k)
                np.savez(os.path.join(d, "_mesh.npz"), **g, J=np.array(list(J.values())), Pmount=np.concatenate([h["P"] for _, h in H]), Nmount=np.concatenate([h["N"] for _, h in H]))
        print(f"{N}: triangles {tris}, fastest joint deg/s {sp}, {time.time()-t:.1f}s", flush=True)
