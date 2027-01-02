"""python check.py <built fish folder>...
Reads the finished .dae and .anim files the way a viewer does, on its own (no fishkit), bends the
mesh with them and compares with what was meant. --film also leaves the frames for view.py."""
import sys, os, struct, math, re, xml.etree.ElementTree as ET
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
C = "{http://www.collada.org/2005/11/COLLADASchema}"
# every parent/child here must be true of the real skeleton (avatar_skeleton.xml)
REAL = {"mPelvis": None, "mTail1": "mPelvis", "mTail2": "mTail1", "mTail3": "mTail2", "mTail4": "mTail3", "mTail5": "mTail4", "mTail6": "mTail5", "mGroin": "mPelvis", "mHipLeft": "mPelvis", "mHipRight": "mPelvis", "mHindLimbsRoot": "mPelvis", "mSpine1": "mPelvis", "mSpine2": "mSpine1", "mTorso": "mSpine2", "mSpine3": "mTorso"}
for s in ("Left", "Right"): REAL.update({"mKnee" + s: "mHip" + s, "mAnkle" + s: "mKnee" + s, "mFoot" + s: "mAnkle" + s, "mToe" + s: "mFoot" + s, "mHindLimb1" + s: "mHindLimbsRoot", "mHindLimb2" + s: "mHindLimb1" + s, "mHindLimb3" + s: "mHindLimb2" + s, "mHindLimb4" + s: "mHindLimb3" + s})


def dae(path):
    r = ET.parse(path).getroot(); src = {}
    for s in [s for s in r.iter(C + "source") if s.get("id")]:
        a = s.find(C + "float_array"); n = s.find(C + "Name_array"); k = int(s.find(f"{C}technique_common/{C}accessor").get("stride"))
        src["#" + s.get("id")] = np.array(a.text.split(), float).reshape(-1, k) if a is not None else n.text.split()
    d = dict(P=src["#p"], N=src["#n"], UV=src["#t"], F=np.concatenate([np.array(t.find(C + "p").text.split(), int).reshape(-1, 3) for t in r.iter(C + "triangles")]), faces=[t.get("material") for t in r.iter(C + "triangles")], count=[int(t.get("count")) for t in r.iter(C + "triangles")])
    if "#sj" in src:
        vw = next(r.iter(C + "vertex_weights")); vc = list(map(int, vw.find(C + "vcount").text.split())); v = list(map(int, vw.find(C + "v").text.split())); W = np.zeros((len(vc), len(src["#sj"]))); i = 0
        assert max(vc) <= 4, "more than 4 bones on a point"
        for q, c in enumerate(vc):
            for _ in range(c): W[q, v[i]] += src["#sw"][v[i + 1], 0]; i += 2
        local, par = {}, {}
        def walk(n, p):
            if n.get("type") == "JOINT": local[n.get("name")] = np.array(n.find(C + "matrix").text.split(), float).reshape(4, 4); par[n.get("name")] = p; p = n.get("name")
            for c in n.findall(C + "node"): walk(c, p)
        for n in next(r.iter(C + "visual_scene")).findall(C + "node"): walk(n, None)
        assert all(REAL[c] == p for c, p in par.items()) and set(par) == set(src["#sj"]), "bones not parented like the real skeleton"
        d.update(W=W, joints=src["#sj"], inv=src["#sb"].reshape(-1, 4, 4), local=local, par=par)
    return d


def backwards(d):
    """Solid pieces whose faces point into them. The stored directions cannot tell: they are made from the faces."""
    P = d["P"]; k = np.unique(P.round(6), axis=0, return_inverse=True)[1].ravel(); n = 0
    F = d["F"][:d["count"][0]]; G = k[F]; m = k.max() + 1
    c = connected_components(coo_matrix((np.ones(2 * len(G)), (np.r_[G[:, 0], G[:, 1]], np.r_[G[:, 1], G[:, 2]])), (m, m)), False)[1][G[:, 0]]
    for i in np.unique(c): q = P[F[c == i]]; q = q - q.reshape(-1, 3).mean(0); n += np.einsum("ni,ni->", q[:, 0], np.cross(q[:, 1], q[:, 2])) < 0
    return n


def anim(path):
    b = open(path, "rb").read(); o = 0
    def g(f): nonlocal o; v = struct.unpack_from("<" + f, b, o); o += struct.calcsize("<" + f); return v
    _, _, prio, dur = g("HHif"); e = b.index(b"\0", o); o = e + 1; li, lo, loop, ei, eo, hand, nj = g("ffiffII"); J = {}
    for _ in range(nj):
        e = b.index(b"\0", o); nm = b[o:e].decode(); o = e + 1; _, n = g("ii"); K = []
        for _ in range(n): t, x, y, z = g("4H"); q = np.array([x, y, z]) / 65535 * 2 - 1; K.append((t / 65535 * dur, np.r_[math.sqrt(max(0, 1 - q @ q)), q]))
        n, = g("i"); Q = []
        for _ in range(n): t, x, y, z = g("4H"); Q.append((t / 65535 * dur, np.array([x, y, z]) / 65535 * 10 - 5))
        J[nm] = (K, Q)
    assert g("i") == (0,) and o == len(b), "animation file does not end where it should"; return dur, loop, J


def at(K, t):
    i = max(0, min(len(K) - 2, sum(k[0] <= t for k in K) - 1)); (a, p), (b, q) = K[i], K[i + 1]; u = (t - a) / (b - a); q = q if len(p) < 4 or p @ q > 0 else -q; r = p + (q - p) * min(1, max(0, u)); return r / np.linalg.norm(r) if len(p) == 4 else r


def rot(q): w, x, y, z = q; return np.array([[1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)], [2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)], [2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)]])


def bend(d, A, t):
    M = {}
    def world(n):
        if n not in M:
            L = d["local"][n].copy(); K, Q = A.get(n, ([], [])); L[:3, :3] = rot(at(K, t)) if K else L[:3, :3]
            if Q: L[:3, 3] = at(Q, t)
            M[n] = world(d["par"][n]) @ L if d["par"][n] else L
        return M[n]
    T = np.einsum("nb,bij->nij", d["W"], np.array([world(n) @ i for n, i in zip(d["joints"], d["inv"])])); return np.einsum("nij,nj->ni", T[:, :3, :3], d["P"]) + T[:, :3, 3], np.einsum("nij,nj->ni", T[:, :3, :3], d["N"])


if __name__ == "__main__":
    film = "--film" in sys.argv; bad = 0
    for D in [a for a in sys.argv[1:] if a[:2] != "--"]:
        n = os.path.basename(os.path.normpath(D)); msg = []
        for tag in ("", "_LOD2", "_LOD1", "_LOD0"):
            for kind in ("", "_mount"):
                f0 = os.path.join(D, n + kind + tag + ".dae"); d = dae(f0); q = d["P"][d["F"]]; ar = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1)
                fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]); facing = (np.einsum("ni,ni->n", fn, d["N"][d["F"]].mean(1)) < 0).mean()
                for ok, why in ((np.isfinite(d["P"]).all(), "bad numbers"), (d["UV"].min() >= 0 and d["UV"].max() <= 1, "picture runs off the edge"), (facing < (.005 if tag in ("", "_LOD2") else .04), f"{facing:.1%} faces inside out"), (not (bk := backwards(d) - (n.startswith("spectral_jellyfish"))), f"{bk} solid piece(s) inside out"), (d["faces"] == ["a_skin", "b_fins"], "faces differ between detail levels"), (len(d["P"]) < 21000, "too many points"), ((ar > 0).all(), "empty triangles")):
                    if not ok: msg.append(f"{kind}{tag}: {why}")
                if not kind:
                    if (d["W"].sum(0) < .2).any(): msg.append(tag + ": unused bone")
                    if abs(d["W"].sum(1) - 1).max() > 1e-3: msg.append(tag + ": weights do not add up")
                    if tag == "": rig = d
        P0, _ = bend(rig, {}, 0); e = abs(P0 - rig["P"]).max(); msg += [f"rest pose is off by {e:.4f} m"] if e > 1e-4 else []; L = np.ptp(rig["P"][:, 0]); info = []
        for a in ("swim", "held", "flop"):
            dur, loop, A = anim(os.path.join(D, f"{n}_{a}.anim")); N = 28 if film else 16; ts = np.linspace(0, dur, N, endpoint=False); fr = [bend(rig, A, t) for t in ts]
            s, _ = bend(rig, A, 0); z, _ = bend(rig, A, dur); seam = abs(s - z).max()
            E = np.unique(np.sort(np.concatenate([rig["F"][:, [0, 1]], rig["F"][:, [1, 2]]]), 1), axis=0); l0 = np.linalg.norm(rig["P"][E[:, 0]] - rig["P"][E[:, 1]], axis=1); big = l0 > .01 * L; st = max((np.linalg.norm(p[E[:, 0]] - p[E[:, 1]], axis=1)[big] / l0[big]).max() for p, _ in fr)
            move = np.ptp(np.array([p for p, _ in fr]), axis=0).max(); info.append(f"{a} {dur:.1f}s moves {move*100:.0f} cm, stretch x{st:.2f}")
            if seam > .004 * L: msg.append(f"{a}: loop jumps {seam:.3f} m")
            if loop != 1: msg.append(a + ": not a loop")
            gz = 2 if n in ("snapping_turtle", "spectral_jellyfish") else 1      # what is down: the right side, or the belly
            if a == "flop" and min(p[:, gz].min() for p, _ in fr) < rig["P"][:, gz].min() - .006: msg.append("flop goes into the ground")
            if film: np.savez(os.path.join(D, f"_film_{a}.npz"), F=rig["F"], UV=rig["UV"], N=rig["N"], **{f"P{i}": p for i, (p, _) in enumerate(fr)}, **{f"N{i}": q for i, (_, q) in enumerate(fr)})
        bad += bool(msg); print(("BAD  " if msg else "ok   ") + n, f"{L:.2f} m |", "; ".join(info), *["\n       " + m for m in msg], flush=True)
    sys.exit(bad)
