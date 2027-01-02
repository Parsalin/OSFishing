"""Generate the OSFishing avatar animations as SL/OpenSim .anim files.

    python make_animations.py          # writes every *.anim next to this file
    python make_animations.py --bvh    # also .bvh, only when Matthew asks

Ship .anim only: it carries priority, loop, ease and hand pose, so the
upload needs no settings. A .bvh takes those from the upload window.

Pure Python (no numpy). Uses the standard SL BVH skeleton (inches, Y up,
avatar faces +Z, +X is the avatar's LEFT). Frame 0 is the T-pose reference
frame the uploader compares against; a joint left at T-pose for the whole
file is not animated, so layered animations (fishing_reel) only move the
joints they mean to.

Upload settings for each file are in README.md.
"""
import math
import glob, os

FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))

# ── Skeleton ────────────────────────────────────────────────────────────────
# name, parent, offset, channel order (rotation part)
SKEL = [
    ("hip",      None,       (0.0, 0.0, 0.0),                "XZY"),
    ("abdomen",  "hip",      (0.0, 3.422050, 0.0),           "XZY"),
    ("chest",    "abdomen",  (0.0, 8.486693, -0.684411),     "XZY"),
    ("neck",     "chest",    (0.0, 10.266162, -0.273764),    "XZY"),
    ("head",     "neck",     (0.0, 3.148285, 0.0),           "XZY"),
    ("lCollar",  "chest",    (3.422053, 6.707223, -0.821293), "YZX"),
    ("lShldr",   "lCollar",  (3.285171, 0.0, 0.0),           "ZYX"),
    ("lForeArm", "lShldr",   (10.129278, 0.0, 0.0),          "YZX"),
    ("lHand",    "lForeArm", (8.486692, 0.0, 0.0),           "ZYX"),
    ("rCollar",  "chest",    (-3.558935, 6.707223, -0.821293), "YZX"),
    ("rShldr",   "rCollar",  (-3.148289, 0.0, 0.0),          "ZYX"),
    ("rForeArm", "rShldr",   (-10.266159, 0.0, 0.0),         "YZX"),
    ("rHand",    "rForeArm", (-8.349810, 0.0, 0.0),          "ZYX"),
    ("lThigh",   "hip",      (5.338403, -1.642589, 1.368821), "XZY"),
    ("lShin",    "lThigh",   (-2.053232, -20.121670, 0.0),   "XZY"),
    ("lFoot",    "lShin",    (0.0, -19.300380, -1.231939),   "XYZ"),
    ("rThigh",   "hip",      (-5.338403, -1.642589, 1.368821), "XZY"),
    ("rShin",    "rThigh",   (2.053232, -20.121670, 0.0),    "XZY"),
    ("rFoot",    "rShin",    (0.0, -19.300380, -1.231939),   "XYZ"),
]
END_SITES = {
    "head": (0.0, 3.148289, 0.0),
    "lHand": (4.106464, 0.0, 0.0),
    "rHand": (-4.106464, 0.0, 0.0),
    "lFoot": (0.0, -2.463878, 4.653993),
    "rFoot": (0.0, -2.463878, 4.653993),
}
HIP_Y = 43.528   # hip height that puts the feet on the ground
PARENT = {n: p for n, p, _, _ in SKEL}
OFFSET = {n: o for n, _, o, _ in SKEL}
ORDER = {n: c for n, _, _, c in SKEL}
REST_ANKLE_Y = HIP_Y + OFFSET["lThigh"][1] + OFFSET["lShin"][1] + OFFSET["lFoot"][1]

# ── Quaternion math (w, x, y, z) ────────────────────────────────────────────
QI = (1.0, 0.0, 0.0, 0.0)
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}


def qaxis(axis, deg):
    if isinstance(axis, str):
        axis = AX[axis]
    a = math.radians(deg) / 2
    n = math.sqrt(sum(c * c for c in axis)) or 1.0
    s = math.sin(a) / n
    return (math.cos(a), axis[0] * s, axis[1] * s, axis[2] * s)


def qmul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def qinv(q):
    return (q[0], -q[1], -q[2], -q[3])


def qrot(q, v):
    p = qmul(qmul(q, (0.0, v[0], v[1], v[2])), qinv(q))
    return (p[1], p[2], p[3])


def norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def qbetween(u, v):
    u, v = norm(u), norm(v)
    d = sum(a * b for a, b in zip(u, v))
    c = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    if d < -0.9999:
        perp = (0, 1, 0) if abs(u[1]) < 0.9 else (1, 0, 0)
        return qaxis(perp, 180)
    q = (1 + d, c[0], c[1], c[2])
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def qslerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b = tuple(-x for x in b)
        d = -d
    if d > 0.9995:
        r = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        th = math.acos(d)
        s = math.sin(th)
        wa, wb = math.sin((1 - t) * th) / s, math.sin(t * th) / s
        r = tuple(wa * x + wb * y for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in r))
    return tuple(x / n for x in r)


def ypr(yaw=0.0, pitch=0.0, roll=0.0):
    """yaw: + turns to the avatar's left; pitch: + bends forward; roll: + tips to the avatar's right."""
    return qmul(qmul(qaxis("Y", yaw), qaxis("X", pitch)), qaxis("Z", roll))


def qmat(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]


def to_euler(q, order):
    """Angles (deg) so that R = R_order[0] * R_order[1] * R_order[2] (BVH channel order)."""
    i, j, k = ("XYZ".index(c) for c in order)
    s = 1.0 if (i, j, k) in ((0, 1, 2), (1, 2, 0), (2, 0, 1)) else -1.0
    m = qmat(q)
    b = math.asin(max(-1.0, min(1.0, s * m[i][k])))
    if abs(m[i][k]) < 0.9999:
        a = math.atan2(-s * m[j][k], m[k][k])
        c = math.atan2(-s * m[i][j], m[i][i])
    else:  # gimbal lock
        a = math.atan2(s * m[k][j], m[j][j])
        c = 0.0
    return tuple(math.degrees(x) for x in (a, b, c))


def from_euler(angles, order):
    q = QI
    for ax, ang in zip(order, angles):
        q = qmul(q, qaxis(ax, ang))
    return q


def _selftest():
    import random
    rnd = random.Random(1)
    for order in ("XZY", "YZX", "ZYX", "XYZ"):
        for _ in range(200):
            ang = (rnd.uniform(-170, 170), rnd.uniform(-80, 80), rnd.uniform(-170, 170))
            q = from_euler(ang, order)
            q2 = from_euler(to_euler(q, order), order)
            assert abs(abs(sum(a * b for a, b in zip(q, q2))) - 1) < 1e-9, order


# ── Pose → joint rotations ──────────────────────────────────────────────────
# A pose is a dict. Arms are given as directions in the chest frame
# (x = avatar's left, y = up, z = forward): (upper-arm dir, forearm dir[, twist]).
BASE = {
    "hip_pos": (0.0, 0.0, 0.0),   # x/z shift in inches (y is auto-grounded)
    "hip": (0, 0, 0), "abdomen": (0, 0, 0), "chest": (0, 0, 0),
    "neck": (0, 0, 0), "head": (0, 0, 0),
    "lCollar": (0, 0), "rCollar": (0, 0),   # (forward, shrug) degrees
    "lArm": ((0.15, -1, 0.05), (0.1, -1, 0.25)),
    "rArm": ((-0.15, -1, 0.05), (-0.1, -1, 0.25)),
    "lHand": (0, 0, 0), "rHand": (0, 0, 0),
    "lLeg": ((0, 0, 0), 0), "rLeg": ((0, 0, 0), 0),   # (thigh yaw/pitch/roll, knee bend)
    "ground": True,
}


def pose(base=None, **kw):
    p = dict(BASE if base is None else base)
    p.update(kw)
    return p


def arm_quats(side, spec):
    rest = (1, 0, 0) if side == "l" else (-1, 0, 0)
    up, fore = spec[0], spec[1]
    twist = spec[2] if len(spec) > 2 else 0.0
    sh = qmul(qbetween(rest, up), qaxis(rest, twist))
    el = qmul(qmul(qinv(sh), qbetween(up, fore)), sh)
    return sh, el


def leg_quats(spec, hip_q):
    (ty, tp, tr), knee = spec[:2]
    th = ypr(ty, tp, tr)
    sh = qaxis("X", knee)
    # foot: undo the leg's pitch so the sole stays level with the ground
    if len(spec) > 2:                    # kneeling: the foot lies back along the floor
        return th, sh, qaxis("X", spec[2])
    world = qmul(qmul(hip_q, th), sh)
    fwd = qrot(world, (0, 0, 1))
    pitch = math.degrees(math.atan2(-fwd[1], math.hypot(fwd[0], fwd[2])))
    ft = qaxis("X", -pitch)
    return th, sh, ft


def pose_quats(p):
    q = {}
    q["hip"] = ypr(*p["hip"])
    for j in ("abdomen", "chest", "neck", "head"):
        q[j] = ypr(*p[j])
    lf, ls = p["lCollar"]
    rf, rs = p["rCollar"]
    q["lCollar"] = qmul(qaxis("Y", -lf), qaxis("Z", ls))
    q["rCollar"] = qmul(qaxis("Y", rf), qaxis("Z", -rs))
    q["lShldr"], q["lForeArm"] = arm_quats("l", p["lArm"])
    q["rShldr"], q["rForeArm"] = arm_quats("r", p["rArm"])
    q["lHand"] = ypr(*p["lHand"])
    q["rHand"] = ypr(*p["rHand"])
    q["lThigh"], q["lShin"], q["lFoot"] = leg_quats(p["lLeg"], q["hip"])
    q["rThigh"], q["rShin"], q["rFoot"] = leg_quats(p["rLeg"], q["hip"])
    return q


def world_pos(q, hip_pos):
    """Forward kinematics: world position of every joint."""
    wr, wp = {}, {}
    for n, par, off, _ in SKEL:
        if par is None:
            wr[n], wp[n] = q[n], hip_pos
        else:
            o = qrot(wr[par], off)
            wp[n] = tuple(a + b for a, b in zip(wp[par], o))
            wr[n] = qmul(wr[par], q[n])
    return wp


def ground_hip(q, p):
    hx, _, hz = p["hip_pos"]
    if not p.get("ground", True):
        return (hx, HIP_Y + p["hip_pos"][1], hz)
    wp = world_pos(q, (hx, HIP_Y, hz))
    if p.get("kneel"):                  # the knees carry the weight, kneecaps on the ground
        return (hx, HIP_Y + (KNEE_R - min(wp["lShin"][1], wp["rShin"][1])), hz)
    low = min(wp["lFoot"][1], wp["rFoot"][1])
    return (hx, HIP_Y + (REST_ANKLE_Y - low), hz)


KNEE_R = 2.4    # knee joint above the ground when kneeling, inches


def reach(p, side, target, pole, twist=0.0):
    """Pose p with one hand at a place in the world (x = avatar's left, y = up from the
    ground, z = forward; inches, hips above 0,0). pole: which way the elbow points."""
    q = pose_quats(p)
    pos = world_pos(q, ground_hip(q, p))
    chest = qmul(qmul(q["hip"], q["abdomen"]), q["chest"])
    S = pos[side + "Shldr"]
    L1, L2 = abs(OFFSET[side + "ForeArm"][0]), abs(OFFSET[side + "Hand"][0]) + 2.5   # to the palm
    d = tuple(a - b for a, b in zip(target, S))
    n = math.sqrt(_dot(d, d))
    if n > (L1 + L2) * 0.995:
        raise SystemExit(f"reach: {side} hand is {n - (L1 + L2):.1f} in short of {target}")
    u = tuple(c / n for c in d)
    x = (L1 * L1 - L2 * L2 + n * n) / (2 * n)
    h = math.sqrt(max(0.0, L1 * L1 - x * x))
    k = _dot(pole, u)
    o = norm(tuple(a - k * b for a, b in zip(pole, u)))
    up = tuple(x * a + h * b for a, b in zip(u, o))
    fore = tuple(a - b for a, b in zip(d, up))
    back = qmul(qinv(q[side + "Collar"]), qinv(chest))
    return pose(p, **{side + "Arm": (qrot(back, up), qrot(back, fore), twist)})


# ── Keyframes → frames ─────────────────────────────────────────────────────
NUDGE = qaxis("X", 1.0)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _align(q, ref):
    return q if _dot(q, ref) >= 0 else tuple(-x for x in q)


def build(keys, only=None, loop_from=None, times=None):
    """Smooth curve through the keyframes, sampled at `times` (default 30 fps).

    keys: [(time_s, pose), ...]. only: joint names to animate (others stay T-pose).
    loop_from: index of the key the loop restarts at (0 = whole animation), or
    None for a one-shot. Its pose must equal the last key's, and the curve's
    speed carries across the seam so the loop has no hitch. A one-shot eases
    in and out at its ends. Between keys the curve keeps moving (Catmull-Rom),
    so motion doesn't stop dead at every keyframe.
    """
    T = [t for t, _ in keys]
    Q, H = [], []
    for _, p in keys:
        q = pose_quats(p)
        Q.append(q)
        H.append(ground_hip(q, p))
    K = len(keys)
    if loop_from is not None:
        a, b = loop_from, K - 1
        assert all(_dot(Q[a][j], Q[b][j]) ** 2 > 0.999999 for j in Q[a]), "loop ends differ"
        assert max(abs(x - y) for x, y in zip(H[a], H[b])) < 1e-6, "loop ends differ (hip)"

    def neighbours(k):
        """(prev, next, time span) for the tangent at key k, or None for a resting end."""
        if loop_from is not None and k in (loop_from, K - 1):
            span = (T[K - 1] - T[K - 2]) + (T[loop_from + 1] - T[loop_from])
            return K - 2, loop_from + 1, span
        if k == 0 or k == K - 1:
            return None
        return k - 1, k + 1, T[k + 1] - T[k - 1]

    def tangent(vals, k, quat):
        nb = neighbours(k)
        if nb is None:
            return tuple(0.0 for _ in vals[k])
        p, n, span = nb
        a, b = vals[p], vals[n]
        if quat:
            a, b = _align(a, vals[k]), _align(b, vals[k])
        return tuple((y - x) / span for x, y in zip(a, b))

    MQ = [{j: tangent([q[j] for q in Q], k, True) for j in Q[0]} for k in range(K)]
    MH = [tangent(H, k, False) for k in range(K)]

    def herm(p0, m0, p1, m1, dt, u):
        u2, u3 = u * u, u * u * u
        h00, h10, h01, h11 = 2 * u3 - 3 * u2 + 1, u3 - 2 * u2 + u, -2 * u3 + 3 * u2, u3 - u2
        return tuple(h00 * a + h10 * dt * b + h01 * c + h11 * dt * d
                     for a, b, c, d in zip(p0, m0, p1, m1))

    if times is None:
        times = [f / FPS for f in range(int(round(T[-1] * FPS)) + 1)]
    frames = []
    for t in times:
        k = 0
        while k < K - 2 and T[k + 1] <= t:
            k += 1
        dt = T[k + 1] - T[k]
        u = max(0.0, min(1.0, (t - T[k]) / dt)) if dt > 0 else 0.0
        qs = {}
        for j in Q[k]:
            q0 = Q[k][j]
            s = 1.0 if _dot(q0, Q[k + 1][j]) >= 0 else -1.0
            q1 = tuple(s * x for x in Q[k + 1][j])
            m1 = tuple(s * x for x in MQ[k + 1][j])
            q = herm(q0, MQ[k][j], q1, m1, dt, u)
            n = math.sqrt(_dot(q, q))
            qs[j] = tuple(x / n for x in q)
        hp = herm(H[k], MH[k], H[k + 1], MH[k + 1], dt, u)
        if only is not None:
            qs = {j: (qs[j] if j in only else QI) for j in qs}
            if "hip" not in only:
                hp = (0.0, HIP_Y, 0.0)
        frames.append((t, hp, qs))
    # A bone left at T-pose for the whole animation is dropped from it and
    # stays free for any other animation (AO, stands) to move. Every bone the
    # animation owns (all of them, or the `only` set of a layered one) must be
    # held, so a bone that never moves is set 1 degree off T-pose for EVERY
    # frame. Decide per bone, never per frame: a moving bone passing through
    # T-pose mid-animation must not snap to the nudge.
    for j in (PARENT if only is None else only):
        if all(abs(qs[j][0]) > 0.99999 for _, _, qs in frames):
            for _, _, qs in frames:
                qs[j] = NUDGE
    return frames


def write_bvh(name, frames):
    lines = ["HIERARCHY"]
    children = {}
    for n, par, _, _ in SKEL:
        children.setdefault(par, []).append(n)

    def emit(n, depth):
        ind = "  " * depth
        o = OFFSET[n]
        lines.append(f"{ind}{'ROOT' if PARENT[n] is None else 'JOINT'} {n}")
        lines.append(f"{ind}{{")
        lines.append(f"{ind}  OFFSET {o[0]:.6f} {o[1]:.6f} {o[2]:.6f}")
        rot = " ".join(f"{c}rotation" for c in ORDER[n])
        if PARENT[n] is None:
            lines.append(f"{ind}  CHANNELS 6 Xposition Yposition Zposition {rot}")
        else:
            lines.append(f"{ind}  CHANNELS 3 {rot}")
        for c in children.get(n, []):
            emit(c, depth + 1)
        if n in END_SITES:
            e = END_SITES[n]
            lines.extend([f"{ind}  End Site", f"{ind}  {{",
                          f"{ind}    OFFSET {e[0]:.6f} {e[1]:.6f} {e[2]:.6f}", f"{ind}  }}"])
        lines.append(f"{ind}}}")

    emit("hip", 0)
    ref = ((0.0, HIP_Y, 0.0), {n: QI for n in PARENT})
    allf = [ref] + [(hp, qs) for _, hp, qs in frames]
    lines += ["MOTION", f"Frames: {len(allf)}", f"Frame Time: {1.0 / FPS:.6f}"]
    for hp, qs in allf:
        vals = list(hp)
        for n, _, _, order in SKEL:
            vals += to_euler(qs[n], order)
        lines.append(" ".join(f"{v:.4f}" for v in vals))
    path = os.path.join(HERE, name + ".bvh")
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return path, len(frames) / FPS


# ── Poses ───────────────────────────────────────────────────────────────────
STAND = pose(lLeg=((0, -3, 4), 4), rLeg=((0, 2, -4), 3))

# Rod in the right hand at the waist, left hand on the reel just below it.
HOLD_ARMS = dict(
    rArm=((-0.3, -0.85, 0.45), (0.4, 0.25, 0.9)),
    lArm=((0.0, -0.85, 0.55), (-0.8, -0.05, 0.6)),
    rHand=(0, 0, -10), lHand=(0, 0, 0),
)
WAIT = pose(STAND, head=(0, 8, 0), neck=(0, 4, 0), **HOLD_ARMS)

# Fight: rod raised in front of the chest, left hand down on the reel.
FIGHT_ARMS = dict(
    rArm=((-0.35, -0.7, 0.4), (0.35, 0.75, 0.55)),
    lArm=((0.05, -0.85, 0.5), (-0.75, 0.1, 0.65)),
    rHand=(0, 0, -15), lHand=(0, 0, 0),
)
FIGHT_LEGS = dict(lLeg=((0, -14, 8), 14), rLeg=((0, 10, -8), 8))
FIGHT = pose(STAND, hip=(0, -4, 0), hip_pos=(0, 0, -1.0), abdomen=(0, -4, 0), chest=(0, -2, 0),
             head=(0, 10, 0), **FIGHT_ARMS, **FIGHT_LEGS)

# gather_search / gather_found are not made here: they are the kneeling
# DigForWorms / DigFound, built in Blender (see blender/ and README.md).


def wobble(base, t0, t1, step, fn):
    """Keyframes from t0 to t1 every `step` s; fn(i, base) returns a pose."""
    out, i, t = [], 0, t0
    while t <= t1 + 1e-9:
        out.append((round(t, 4), fn(i, base)))
        i += 1
        t += step
    return out


def anim_wait():
    def f(i, b):
        s = math.sin(i * math.pi / 2)
        return pose(b, chest=(0, 1.5 * s, 0), head=(3 * s, 8 + s, 0),
                    rArm=((-0.3, -0.85, 0.45), (0.4, 0.25 + 0.03 * s, 0.9)))
    return wobble(WAIT, 0, 4.0, 1.0, f)          # 4 s loop, frames 1 and last match


def anim_charge():
    back = pose(STAND, hip=(-15, 0, 0), abdomen=(-10, -6, 0), chest=(-10, -4, 0), head=(20, 0, 0),
                rArm=((-0.55, 0.2, 0.35), (-0.1, 0.9, -0.45), -20),
                lArm=((-0.1, -0.4, 0.9), (-0.65, 0.5, 0.55)),
                rCollar=(0, 8), rHand=(0, 0, 10),
                lLeg=((0, -8, 6), 10), rLeg=((0, 10, -6), 6))
    def f(i, b):   # i = 0 and 4 are the held pose itself, so the hold loops cleanly
        s = (0, 1, 0, -1, 0)[i]
        return pose(b, chest=(-10, -4 + 0.8 * s, 0))
    return [(0.0, WAIT)] + wobble(back, 0.9, 2.5, 0.4, f)   # loop 0.9 → 2.5


def anim_cast():
    back = anim_charge()[1][1]
    snap = pose(STAND, hip=(10, 4, 0), abdomen=(6, 8, 0), chest=(4, 6, 0), head=(-8, 4, 0),
                rArm=((-0.2, 0.05, 1.0), (0.05, 0.1, 1.0)),
                lArm=((0.05, -0.5, 0.85), (-0.5, -0.1, 0.85)),
                lLeg=((0, -14, 6), 12), rLeg=((0, 12, -6), 4))
    return [(0.0, back), (0.4, snap), (0.75, snap), (1.6, WAIT)]


def anim_nibble():
    look = pose(WAIT, abdomen=(0, 4, 0), head=(0, 18, 0),
                rArm=((-0.3, -0.8, 0.5), (0.4, 0.4, 0.85)))
    tw = pose(WAIT, rArm=((-0.3, -0.82, 0.48), (0.4, 0.38, 0.85)))
    return [(0.0, WAIT), (0.12, look), (0.25, tw), (0.4, look), (0.9, WAIT)]


def anim_yank():
    up = pose(STAND, hip=(0, -8, 0), hip_pos=(0, 0, -2.0), abdomen=(0, -10, 0), chest=(0, -6, 0),
              head=(0, 0, 0),
              rArm=((-0.35, -0.3, 0.3), (0.2, 0.95, -0.1)),
              lArm=((0.05, -0.6, 0.6), (-0.7, 0.5, 0.4)),
              **FIGHT_LEGS)
    return [(0.0, WAIT), (0.5, up), (0.8, up), (1.5, FIGHT)]


def _fight_loop(b, amp_pitch=3.0, step=0.5, length=2.0, shake=0.0):
    def f(i, base):
        s = math.sin(i * math.pi / 2)
        jit = shake * (1 if i % 2 else -1)
        a = base["abdomen"]
        c = base["chest"]
        return pose(base, abdomen=(a[0], a[1] + amp_pitch * s, a[2] + jit),
                    chest=(c[0] + jit, c[1] - amp_pitch * 0.5 * s, c[2]))
    return wobble(b, 0, length, step, f)


def anim_fight_steady():
    return _fight_loop(FIGHT)


def anim_fight_lean(side):
    sgn = 1 if side == "left" else -1
    b = pose(FIGHT, hip=(12 * sgn, -4, -4 * sgn), hip_pos=(-1.5 * sgn, 0, -1.0),
             abdomen=(10 * sgn, -4, -6 * sgn), chest=(8 * sgn, -2, -4 * sgn),
             head=(-10 * sgn, 10, 4 * sgn),
             lLeg=((0, -10, 12 if sgn > 0 else 6), 10 if sgn > 0 else 18),
             rLeg=((0, 8, -6 if sgn > 0 else -12), 18 if sgn > 0 else 10))
    return _fight_loop(b)


def anim_fight_strain():
    b = pose(FIGHT, hip=(0, -12, 0), hip_pos=(0, 0, -3.5), abdomen=(0, -10, 0), chest=(0, -6, 0),
             head=(0, 14, 0), lCollar=(0, 6), rCollar=(0, 6),
             rArm=((-0.3, -0.75, 0.35), (0.4, 0.8, 0.35)),
             lArm=((0.05, -0.85, 0.45), (-0.8, 0.15, 0.5)),
             lLeg=((0, -28, 10), 32), rLeg=((0, 4, -10), 22))
    return _fight_loop(b, amp_pitch=1.5, step=0.1, length=1.6, shake=1.2)


def anim_landed():
    show = pose(STAND, head=(18, -12, 0), neck=(6, -4, 0), chest=(6, -3, 0),
                rArm=((-0.3, -0.95, 0.1), (-0.05, -0.35, 1.0)),
                lArm=((0.25, 0.35, 0.9), (0.05, 0.8, 0.6)), lHand=(0, 0, 10))
    up = pose(show, lArm=((0.25, 0.45, 0.85), (0.05, 0.85, 0.5)))
    return [(0.0, FIGHT), (0.6, show), (1.1, up), (1.6, show), (3.0, show)]


def anim_disappointed():
    slump = pose(WAIT, abdomen=(0, 8, 0), chest=(0, 10, 0), neck=(0, 10, 0), head=(0, 22, 0),
                 lCollar=(4, -6), rCollar=(4, -6))
    def shake(y):
        return pose(slump, head=(y, 22, 0))
    return [(0.0, WAIT), (0.5, slump), (0.8, shake(-15)), (1.1, shake(15)),
            (1.4, shake(-12)), (1.7, shake(0)), (2.3, slump), (2.8, WAIT)]


def anim_cheer():
    down = pose(STAND, head=(0, -10, 0), chest=(0, -4, 0),
                rArm=((-0.3, -0.95, 0.1), (-0.05, -0.35, 1.0)),
                lArm=((0.45, -0.2, 0.4), (0.0, 1.0, 0.1)), lHand=(0, 0, 0))
    up = pose(down, chest=(0, -8, 0), lArm=((0.3, 0.95, 0.05), (0.05, 1.0, 0.0)), lCollar=(0, 8))
    return [(0.0, WAIT), (0.55, down), (1.1, up), (1.65, down), (2.2, up), (2.75, down), (3.4, WAIT)]


def anim_reel():
    # Left arm only — layers on top of whatever fight pose is playing.
    pts = []
    for i in range(5):
        a = i * math.pi / 2
        pts.append((i * 0.15, pose(FIGHT, lArm=((0.05 + 0.05 * math.cos(a), -0.85 + 0.12 * math.sin(a), 0.5),
                                               (-0.75, 0.1 + 0.35 * math.sin(a), 0.65 + 0.3 * math.cos(a))),
                                    lHand=(0, 0, 0))))
    return pts


def anim_prep_idle():
    # Ready to craft: over the board, hands low above it, breathing, with a
    # glance to each side and a slight shift of weight. 6 s loop.
    b = pose(STAND, abdomen=(0, 8, 0), chest=(0, 6, 0), neck=(0, 4, 0), head=(0, 14, 0),
             lArm=((0.12, -0.8, 0.5), (-0.25, -0.15, 0.95)),
             rArm=((-0.2, -0.8, 0.5), (0.2, -0.1, 0.95)),
             lHand=(0, 0, 0), rHand=(0, 0, 0))
    def f(i, b):   # i = 0 and 6 are the same pose, so the loop joins
        a = i * math.pi / 3
        s, breath = math.sin(a), math.sin(2 * a)
        return pose(b, hip_pos=(0.5 * s, 0, 0), chest=(1.5 * s, 6 + 1.2 * breath, 0),
                    head=(7 * s, 14 + breath, 0),
                    lArm=((0.12, -0.8, 0.5), (-0.25, -0.15 + 0.03 * breath, 0.95)),
                    rArm=((-0.2, -0.8, 0.5), (0.2, -0.1 + 0.05 * s, 0.95)))
    return wobble(b, 0, 6.0, 1.0, f)


def anim_prep_chop():
    b = pose(STAND, abdomen=(0, 10, 0), chest=(0, 8, 0), head=(0, 20, 0),
             lArm=((0.1, -0.7, 0.7), (-0.3, -0.3, 0.9)),
             rArm=((-0.25, -0.6, 0.6), (0.1, 0.5, 0.85)), rHand=(0, 0, -20))
    down = pose(b, rArm=((-0.25, -0.75, 0.55), (0.1, -0.45, 0.9)), rHand=(0, 0, 10))
    return [(0.0, b), (0.3, down), (0.5, b), (0.8, down), (1.0, b)]


def anim_prep_done():
    b = anim_prep_chop()[0][1]
    show = pose(STAND, head=(-12, -6, 0), chest=(0, -2, 0),
                lArm=((0.15, -0.95, 0.1), (0.05, -0.4, 1.0)),
                rArm=((-0.25, 0.2, 0.9), (-0.05, 0.8, 0.6)), rHand=(0, 0, -10))
    return [(0.0, b), (0.4, show), (0.8, pose(show, head=(-12, 4, 0))),
            (1.1, show), (1.6, b)]


# ── Gathering: kneeling at a patch, a small tool in the right hand ─────────
KNEEL = pose(hip=(0, 24, 0), abdomen=(0, 12, 0), chest=(0, 8, 0), neck=(0, 2, 0), head=(0, 14, 0),
             lLeg=((9, -84, 0), 150, 62), rLeg=((-9, -84, 0), 150, 62), kneel=True)
L_REST, L_POLE = (7.0, 15.0, 14.0), (0.35, 0.2, -1.0)      # left hand on the thigh
R_HOLD, R_POLE = (-6.5, 13.5, 20.5), (-0.6, 0.2, -0.9)    # tool just over the soil


def kneel(p=None, left=L_REST, right=R_HOLD, pole=L_POLE, **kw):
    p = pose(KNEEL if p is None else p, **kw)
    return reach(reach(p, "l", left, pole), "r", right, R_POLE)


def anim_gather_idle():
    # Looking the soil over: slow breath, eyes wander, the tool drifts. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, breath = math.sin(a), math.sin(2 * a)
        return kneel(chest=(2 * s, 8 + breath, 0), neck=(2 * s, 2, 0), head=(9 * s, 14 + 2 * math.cos(a), 0),
                     right=(R_HOLD[0] + 1.6 * s, R_HOLD[1] + 0.6 * breath, R_HOLD[2] + 0.8 * math.cos(a)))
    return wobble(KNEEL, 0, 8.0, 1.0, f)


def anim_gather_dig():
    # Lean in, push the tool down, draw the soil back, tip it out, look.
    low = dict(hip=(0, 30, 0), abdomen=(-3, 17, 0), chest=(-4, 13, 0), head=(3, 8, 0),
               lLeg=((9, -90, 0), 150, 62), rLeg=((-9, -90, 0), 150, 62))
    start = anim_gather_idle()[0][1]
    return [(0.0, start),
            (0.45, kneel(right=(-5.5, 12.5, 23.0), rHand=(0, -12, 0), **low)),
            (0.8, kneel(right=(-6.0, 9.3, 20.0), rHand=(0, 14, 0), **low)),
            (1.2, kneel(right=(-6.0, 9.3, 16.5), rHand=(0, 24, 0), **low)),
            (1.6, kneel(right=(-9.0, 12.5, 19.0), rHand=(0, 6, 8), abdomen=(-2, 14, 0), head=(4, 14, 0))),
            (2.2, start)]


def anim_gather_find():
    # Something good: pick it up with the left hand, sit back, hold it to the light, a small nod.
    low = dict(hip=(0, 37, 0), abdomen=(-4, 21, 0), chest=(-5, 15, 0), head=(4, 0, 0),
               lLeg=((9, -97, 0), 150, 62), rLeg=((-9, -97, 0), 150, 62))
    up = dict(hip=(0, 8, 0), abdomen=(0, 2, 0), chest=(0, 0, 0), neck=(0, 6, 0), pole=(0.35, -1.0, 0.1),
              lLeg=((9, -70, 0), 150, 62), rLeg=((-9, -70, 0), 150, 62))
    rest_r = (-8.0, 16.5, 12.0)
    start = anim_gather_idle()[0][1]
    return [(0.0, start),
            (0.6, kneel(left=(5.0, 7.5, 18.5), right=(-7.5, 13.5, 20.0), **low)),
            (0.95, kneel(left=(4.5, 7.2, 18.0), right=(-7.5, 13.5, 20.0), **low)),
            (1.7, kneel(left=(3.0, 30.5, 14.5), right=rest_r, head=(5, 8, 0), **up)),
            (2.3, kneel(left=(2.0, 31.5, 14.0), right=rest_r, lHand=(0, 0, 14), head=(3, 2, 5), **up)),
            (2.9, kneel(left=(2.6, 31.0, 14.2), right=rest_r, lHand=(0, 0, -10), head=(5, 9, -4), **up)),
            (3.3, kneel(left=(2.6, 30.5, 14.2), right=rest_r, head=(4, 4, 0), **up)),
            (4.2, start)]


# ── Netting: standing bent over shallow water, a short net in the right hand ──
BENT = pose(hip=(0, 50, 0), abdomen=(0, 17, 0), chest=(0, 11, 0), neck=(0, -9, 0), head=(0, -8, 0), hip_pos=(0, 0, -7),
            lLeg=((10, -100, 3), 84), rLeg=((-8, -94, -3), 78))
N_HOLD, N_POLE = (-8.5, 26.5, 18.5), (-0.9, 0.3, -0.5)     # hand over the water, the net hangs to it
KNEE_POLE = (0.9, 0.3, -0.4)


def bent(right=N_HOLD, left=None, lpole=KNEE_POLE, **kw):
    """left None: that hand rests above the knee, wherever the legs put it."""
    p = pose(BENT, **kw)
    if left is None:
        q = pose_quats(p)
        w = world_pos(q, ground_hip(q, p))
        left = tuple(a + 0.78 * (b - a) + c for a, b, c in zip(w["lThigh"], w["lShin"], (0.4, 3.2, 1.0)))
    return reach(reach(p, "l", left, lpole), "r", right, N_POLE)


def anim_net_idle():
    # Watching the water: slow breath, the eyes follow the fish, the net sways. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, c, breath = math.sin(a), math.cos(a), math.sin(2 * a)
        return bent(hip_pos=(0.35 * s, 0, -7), chest=(2 * s, 11 + 0.8 * breath, 0), neck=(3 * s, -9, 0), head=(9 * s, -8 + 2 * c, 0),
                    right=(N_HOLD[0] + 1.3 * s, N_HOLD[1] + 0.5 * breath, N_HOLD[2] + 0.8 * c))
    return wobble(BENT, 0, 8.0, 1.0, f)


def anim_net_sweep():
    # Reach out, dip, draw the net calmly across, lift it and look inside.
    low = dict(hip=(0, 54, 0), abdomen=(-2, 19, 0), lLeg=((10, -106, 3), 88), rLeg=((-8, -100, -3), 82))
    start = anim_net_idle()[0][1]
    return [(0.0, start),
            (0.55, bent(right=(-16.5, 27.0, 15.5), chest=(-9, 12, 0), head=(-10, -8, 0))),
            (0.95, bent(right=(-15.0, 23.8, 16.5), **{**low, "chest": (-10, 13, 0), "head": (-9, -9, 0)})),
            (1.55, bent(right=(-9.0, 22.4, 19.5), **{**low, "chest": (-3, 14, 0), "head": (-3, -9, 0)})),
            (2.15, bent(right=(-1.5, 22.6, 19.5), **{**low, "chest": (5, 13, 0), "head": (4, -8, 0)})),
            (2.65, bent(right=(-4.5, 29.5, 20.0), chest=(2, 10, 0), head=(5, 0, 0), rHand=(0, -8, 0))),
            (3.1, bent(right=(-5.5, 30.5, 19.5), chest=(1, 10, 0), head=(6, 2, 0), rHand=(0, -8, 0))),
            (3.7, start)]


def anim_net_find():
    # Something shiny in the net: bring it up, take it out with the left hand, hold it to the light.
    half = dict(hip=(0, 26, 0), abdomen=(0, 10, 0), chest=(0, 8, 0), neck=(0, 4, 0), hip_pos=(0, 0, -3), lLeg=((8, -46, 3), 36), rLeg=((-7, -42, -3), 32))
    up = dict(hip=(0, 6, 0), abdomen=(0, 1, 0), chest=(0, -1, 0), neck=(0, 2, 0), hip_pos=(0, 0, -0.5),
              lLeg=((6, -14, 3), 13), rLeg=((-6, -12, -3), 12))
    start = anim_net_idle()[0][1]
    side = (-10.5, 43.5, 8.5)
    return [(0.0, start),
            (0.8, bent(right=(-7.5, 38.5, 13.5), left=(6.5, 39.5, 16.0), **{**half, "head": (2, 16, 0)})),
            (1.35, bent(right=(-7.5, 39.0, 13.3), left=(1.8, 39.5, 14.6), **{**half, "head": (0, 18, 0)})),
            (1.7, bent(right=(-7.5, 39.0, 13.3), left=(1.6, 39.0, 14.3), **{**half, "head": (0, 18, 0)})),
            (2.5, bent(right=side, left=(4.5, 58.0, 13.5), lpole=(0.6, -1.0, 0.0), **{**up, "head": (4, 2, 0)})),
            (3.1, bent(right=side, left=(3.6, 59.0, 13.2), lpole=(0.6, -1.0, 0.0), lHand=(0, 0, 14), **{**up, "head": (3, -2, 4)})),
            (3.7, bent(right=side, left=(4.2, 58.6, 13.3), lpole=(0.6, -1.0, 0.0), lHand=(0, 0, -10), **{**up, "head": (4, 1, -4)})),
            (4.1, bent(right=side, left=(4.2, 57.5, 13.3), lpole=(0.6, -1.0, 0.0), **{**up, "head": (3, 6, 0)})),
            (5.3, start)]


# ── Crickets: low on the knees by a log, two bare hands ────────────────────
CUPPED = -55         # degrees each arm rolls, so the palms turn to each other


def hands(apart, y, z, roll=CUPPED, **kw):
    """Both hands in front, `apart` inches from the middle, elbows out. The thighs
    follow the lean, so the shins stay on the ground."""
    thigh = -61 - kw["hip"][1]
    p = pose(KNEEL, lLeg=((10, thigh, 0), 150, 62), rLeg=((-10, thigh, 0), 150, 62), **kw)
    p = reach(p, "l", (apart, y, z), (0.9, 0.5, -0.5), roll)
    return reach(p, "r", (-apart, y, z), (-0.9, 0.5, -0.5), -roll)


LISTEN = dict(hip=(0, 32, 0), abdomen=(0, 16, 0), chest=(0, 10, 0), neck=(0, -8, 0))
CUP = dict(hip=(0, 43, 0), abdomen=(0, 24, 0), chest=(0, 17, 0), neck=(0, -18, 0))


def anim_cricket_idle():
    # Listening: hardly moving, hands ready over the leaves, an ear turned to one side and the other. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, c, breath = math.sin(a), math.cos(a), math.sin(2 * a)
        return hands(6.5 + 0.3 * breath, 9.5 + 0.3 * breath, 20.5 + 0.5 * c,
                     **{**LISTEN, "chest": (1.5 * s, 10 + 0.7 * breath, 0), "head": (10 * s, -4 + 1.5 * c, 7 * s)})
    return wobble(KNEEL, 0, 8.0, 1.0, f)


def anim_cricket_cup():
    # Creep in, wait a breath, then the hands close together over it.
    start = anim_cricket_idle()[0][1]
    return [(0.0, start),
            (0.6, hands(6.8, 8.8, 21.2, **{**LISTEN, "hip": (0, 35, 0), "head": (0, -6, 0)})),
            (1.15, hands(6.2, 7.5, 22.8, **{**CUP, "head": (0, -7, 0)})),
            (1.45, hands(5.8, 7.5, 23.0, **{**CUP, "head": (0, -7, 0)})),
            (1.75, hands(2.2, 6.0, 22.6, **{**CUP, "head": (0, -5, 0)})),
            (2.2, hands(2.0, 6.0, 22.6, **{**CUP, "head": (0, -4, 0)})),
            (2.6, hands(3.2, 9.0, 20.5, **{**LISTEN, "hip": (0, 37, 0), "head": (0, -3, 0)})),
            (3.3, start)]


def anim_cricket_peek():
    # Starts where the cup closes: sit back with both hands closed, peek in between the thumbs, smile, put it away.
    up = dict(hip=(0, 8, 0), abdomen=(0, 4, 0), chest=(0, 3, 0), neck=(0, 8, 0))
    return [(0.0, anim_cricket_cup()[4][1]),
            (0.25, hands(2.0, 6.3, 22.4, **{**CUP, "head": (0, -4, 0)})),
            (1.1, hands(1.9, 23.0, 14.5, **{**up, "head": (0, 14, 0)})),
            (1.6, hands(1.9, 25.0, 13.0, **{**up, "head": (0, 20, 0)})),
            (2.1, hands(2.6, 25.3, 13.0, -40, **{**up, "head": (5, 22, 7)})),
            (2.8, hands(2.6, 25.0, 13.0, -40, **{**up, "head": (-4, 21, -6)})),
            (3.3, hands(1.9, 24.5, 13.2, **{**up, "head": (0, 10, 0)})),
            (4.5, anim_cricket_idle()[0][1])]


# ── Grasshoppers: a low crouch, ready to pounce, a straw hat in the right hand ──
FEET = 4.0           # where the feet stay, inches ahead of the seat


def crouch(right, left=None, low=0.0, lpole=KNEE_POLE, rpole=(-0.9, 0.3, -0.5), **kw):
    """low: 0 = half crouch, 1 = right down. Left foot ahead; the feet stay where they are.
    left None: that hand rests above the knee."""
    hip = kw["hip"][1]
    rt, rk = 40 + 38 * low, 84 + 56 * low
    T, S = (math.sqrt(_dot(OFFSET[j], OFFSET[j])) for j in ("lShin", "lFoot"))
    drop = T * math.cos(math.radians(rt)) + S * math.cos(math.radians(rk - rt))      # as far down as the right foot
    shin = 10 + 8 * low                                                                # the front one stands nearly upright
    lt = math.degrees(math.acos((drop - S * math.cos(math.radians(shin))) / T))
    lk = lt + shin
    p = pose(BENT, lLeg=((11, -lt - hip, 3), lk), rLeg=((-9, -rt - hip, -3), rk), **{**kw, "hip_pos": (0, 0, 0)})
    q = pose_quats(p)
    w = world_pos(q, ground_hip(q, p))
    p = pose(p, hip_pos=(kw.get("sway", 0), 0, FEET - (w["lFoot"][2] + w["rFoot"][2]) / 2))
    if left is None:
        w = world_pos(q, ground_hip(q, p))
        left = tuple(a + 0.74 * (b - a) + c for a, b, c in zip(w["lThigh"], w["lShin"], (0.6, 3.2, 1.0)))
    return reach(reach(p, "l", left, lpole), "r", right, rpole)


READY = dict(hip=(0, 34, 0), abdomen=(0, 13, 0), chest=(0, 9, 0), neck=(0, -8, 0))
HAT_AT = (-9.0, 31.0, 19.5)
OVER = dict(hip=(0, 52, 0), abdomen=(0, 20, 0), chest=(0, 14, 0), neck=(0, -16, 0), low=1.0)


def anim_hat_idle():
    # Watching them jump: springy knees, the head goes from one to the next, the hat is ready. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, c, d = math.sin(a), math.cos(a), math.sin(2 * a)
        return crouch((HAT_AT[0] + 1.2 * s, HAT_AT[1] + 0.7 * d, HAT_AT[2] + 0.8 * c), low=0.05 + 0.03 * d, sway=0.5 * s,
                      **{**READY, "chest": (3 * s, 9 + 0.7 * d, 0), "head": (14 * s, -6 + 4 * c, 0)})
    return wobble(BENT, 0, 8.0, 1.0, f)


def anim_hat_drop():
    # Up with the hat, then down on them: clapped on the grass at 0.7 s and held there with both hands.
    start = anim_hat_idle()[0][1]
    held = dict(right=(-5.5, 4.6, 21.5), left=(5.0, 5.0, 21.0), lpole=(0.9, 0.4, -0.4))
    return [(0.0, start),
            (0.35, crouch((-9.0, 37.0, 21.0), (10.0, 33.0, 13.5), **{**READY, "hip": (0, 24, 0), "head": (-2, 2, 0)})),
            (0.72, crouch(held["right"], (8.0, 10.0, 22.0), lpole=(0.9, 0.4, -0.4), **{**OVER, "head": (0, -2, 0)})),
            (1.0, crouch(**held, **{**OVER, "head": (3, 0, 0)})),
            (1.5, crouch(**held, **{**OVER, "head": (-4, 1, 4)})),
            (1.95, crouch(**held, **{**OVER, "head": (0, 2, 0)})),
            (2.35, crouch((-8.0, 17.5, 21.0), (8.0, 17.0, 18.5), **{**OVER, "hip": (0, 40, 0), "low": 0.6, "head": (0, 2, 0)})),
            (3.1, start)]


def anim_hat_peek():
    # Starts where the hat is held down: lift the brim, head to the side to look under, take it out, look at it.
    under = {**OVER, "head": (-10, 6, 16)}
    return [(0.0, anim_hat_drop()[5][1]),
            (0.55, crouch((-9.0, 8.5, 21.5), (6.0, 5.0, 20.5), **under)),
            (1.0, crouch((-9.5, 10.0, 21.5), (0.5, 5.5, 20.0), **under)),
            (1.45, crouch((-9.5, 10.0, 21.5), (0.0, 5.5, 20.2), **under)),
            (2.3, crouch((-11.0, 28.5, 12.0), (2.5, 35.0, 16.0), lpole=(0.6, -1.0, 0.0), low=0.3, **{**READY, "hip": (0, 18, 0), "head": (4, 10, 0)})),
            (3.0, crouch((-11.0, 28.5, 12.0), (2.0, 36.0, 15.5), lpole=(0.6, -1.0, 0.0), low=0.28, **{**READY, "hip": (0, 17, 0), "head": (2, 12, -6)})),
            (4.1, anim_hat_idle()[0][1])]


# ── Glow grubs: crouched at the stones, a lantern by its ring in the right hand ──
LOOKS = dict(hip=(0, 36, 0), abdomen=(0, 14, 0), chest=(0, 10, 0), neck=(0, -9, 0))
LAMP_AT = (-9.5, 31.0, 19.0)
LAMP_LOW = (-7.0, 27.5, 18.5)          # drawn in, where the other hand can cover it
LAMP_POLE = (-0.5, -0.8, -0.4)         # elbow down: an arm that carries something


def _hand_turn(p):
    q = pose_quats(p)
    w = qmul(qmul(q["hip"], q["abdomen"]), q["chest"])
    for j in ("rCollar", "rShldr", "rForeArm", "rHand"):
        w = qmul(w, q[j])
    return w


def hangs(p):
    """Turn the right wrist (and the arm a little) so the lantern hangs straight down, as it does in the idle."""
    down = qrot(qinv(_hand_turn(_lamp_ref())), (0, 1, 0))

    def put(v):
        up, fore = p["rArm"][:2]
        return pose(p, rArm=(up, fore, v[3]), rHand=(v[0], v[1], v[2]))

    def cost(v):
        tilt = math.degrees(math.acos(max(-1.0, min(1.0, qrot(_hand_turn(put(v)), down)[1]))))
        return tilt * tilt + sum((a / b) ** 2 for a, b in zip(v, (1.6, 2.0, 2.6, 2.6)))

    lim, v, step = (28, 32, 42, 38), [0.0] * 4, 16.0
    while step > 0.05:
        best = cost(v)
        for k in range(4):
            for s in (step, -step):
                w = list(v)
                w[k] = max(-lim[k], min(lim[k], w[k] + s))
                if cost(w) < best - 1e-9:
                    v, best = w, cost(w)
                    break
            else:
                continue
            break
        else:
            step /= 2
    return put(v)


def _lamp_ref():
    return crouch(LAMP_AT, low=0.34, rpole=LAMP_POLE, **LOOKS)


def lamp(right, left=None, **kw):
    return hangs(crouch(right, left, rpole=LAMP_POLE, **kw))


def anim_grub_idle():
    # The lantern held out over the stones, moved slowly along them, the eyes following the light. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, c, d = math.sin(a), math.cos(a), math.sin(2 * a)
        return lamp((LAMP_AT[0] + 1.5 * s, LAMP_AT[1] + 0.5 * d, LAMP_AT[2] + 0.7 * c), low=0.34 + 0.02 * d, sway=0.3 * s,
                    **{**LOOKS, "chest": (4 * s, 10 + 0.6 * d, 0), "head": (-3 + 11 * s, -2 + 3 * c, 2 * s)})
    return wobble(BENT, 0, 8.0, 1.0, f)


def anim_grub_dark():
    # The light covered with the free hand: leaning in and keeping still, only the head looks about. 6 s loop.
    def f(i, b):
        a = i * math.pi / 3
        s, d = math.sin(a), math.sin(2 * a)
        return lamp((LAMP_LOW[0], LAMP_LOW[1] + 0.15 * s, LAMP_LOW[2]), (-4.0, 22.8 + 0.15 * s, 20.0), low=0.46, lpole=(0.9, -0.3, -0.3),
                    **{**LOOKS, "hip": (0, 40, 0), "chest": (-3, 12 + 0.5 * s, 0), "head": (12 * s, -4 + 3 * d, 3 * s)})
    return wobble(BENT, 0, 6.0, 1.0, f)


def anim_grub_reach():
    # Down between the stones with the left hand at 0.9 s, feel about, and bring it up to the light to look.
    start = anim_grub_idle()[0][1]
    over = dict(hip=(0, 50, 0), abdomen=(0, 20, 0), chest=(-4, 14, 0), neck=(0, -14, 0))
    at, lp = (-11.0, 17.0, 19.0), (0.9, 0.4, -0.4)
    look = dict(hip=(0, 31, 0), abdomen=(0, 11, 0), chest=(0, 8, 0), neck=(0, -2, 0))
    return [(0.0, start),
            (0.45, lamp((-10.5, 25.5, 19.0), (6.5, 20.0, 19.5), low=0.6, lpole=lp, **{**LOOKS, "hip": (0, 42, 0), "head": (4, 0, 0)})),
            (0.9, lamp(at, (3.5, 6.3, 21.4), low=0.95, lpole=lp, **{**over, "head": (5, 0, 0)})),
            (1.2, lamp(at, (1.9, 6.4, 21.5), low=0.95, lpole=lp, **{**over, "head": (2, 2, 3)})),
            (1.5, lamp(at, (4.2, 6.2, 21.2), low=0.95, lpole=lp, **{**over, "head": (6, 1, -3)})),
            (1.8, lamp(at, (2.8, 6.4, 21.5), low=0.95, lpole=lp, **{**over, "head": (3, 1, 0)})),
            (2.6, lamp((-9.5, 32.0, 18.0), (-2.5, 29.5, 18.5), low=0.36, lpole=(0.7, -0.9, 0.0), **{**look, "head": (-5, 9, 0)})),
            (3.2, lamp((-9.5, 32.0, 18.0), (-2.8, 30.1, 18.2), low=0.35, lpole=(0.7, -0.9, 0.0), **{**look, "head": (-7, 12, -5)})),
            (4.2, start)]


# ── Corn: on the heels by the bucket, an ear upright in the left hand, peeled with the right ──
SHUCK = dict(hip=(0, 12, 0), abdomen=(0, 9, 0), chest=(0, 8, 0), neck=(0, 6, 0))
EAR_AT = (3.2, 19.5, 14.5)


def points(p, side, axis):
    """Turn one wrist and arm so that what the fist holds points along axis, out on the thumb's side."""
    axis, arm, hand = norm(axis), side + "Arm", side + "Hand"

    def put(v):
        return pose(p, **{arm: (*p[arm][:2], v[3]), hand: (v[0], v[1], v[2])})

    def cost(v):
        q = pose_quats(put(v))
        w = qmul(qmul(q["hip"], q["abdomen"]), q["chest"])
        for j in ("Collar", "Shldr", "ForeArm", "Hand"):
            w = qmul(w, q[side + j])
        off = math.degrees(math.acos(max(-1.0, min(1.0, _dot(qrot(w, (0, 0, 1)), axis)))))
        return off * off + sum((a / b) ** 2 for a, b in zip(v, (2.0, 2.0, 2.4, 5.0)))

    lim, v, step = (30, 30, 40, 85), [0.0] * 4, 24.0
    while step > 0.05:
        best, moved = cost(v), False
        for k in range(4):
            for s in (step, -step):
                w = list(v)
                w[k] = max(-lim[k], min(lim[k], w[k] + s))
                if cost(w) < best - 1e-9:
                    v, best, moved = w, cost(w), True
        if not moved:
            step /= 2
    return put(v)


EAR_UP = (0.05, 0.96, 0.10)


def shuck(left, right, ear=EAR_UP, rroll=-25, rpole=(-0.8, -0.6, -0.2), **kw):
    """Both hands in front of the belly: left round the stalk, the ear pointing along `ear`; right at the husk."""
    p = pose(KNEEL, **{**SHUCK, **kw})
    return points(reach(reach(p, "l", left, (0.8, -0.6, -0.2)), "r", right, rpole, rroll), "l", ear)


def anim_corn_idle():
    # Tipping the ear this way and that to look it over, the other hand on the knee's side. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, c, breath = math.sin(a), math.cos(a), math.sin(2 * a)
        return shuck((EAR_AT[0] + 0.4 * s, EAR_AT[1] + 0.4 * breath, EAR_AT[2]), (-5.0 + 0.5 * s, 14.5 + 0.3 * breath, 13.5 + 0.4 * c), (0.05 + 0.24 * s, 0.96, 0.10 + 0.16 * c),
                     chest=(0, 8 + 0.6 * breath, 0), head=(5 * s, 15 + 1.5 * c, 5 * s))
    return wobble(KNEEL, 0, 8.0, 1.0, f)


def anim_corn_pull():
    # Up to the tip, take hold, pull a strip down past the stalk in one go (0.6 to 1.05 s), shake it off.
    start = anim_corn_idle()[0][1]
    x, y, z = EAR_AT
    return [(0.0, start),
            (0.45, shuck((x, y, z), (1.4, 27.6, 16.8), head=(3, 13, 2))),
            (0.6, shuck((x, y, z), (1.6, 27.0, 17.0), head=(3, 13, 2))),
            (0.85, shuck((x, y + 0.7, z), (-0.4, 21.5, 19.0), (0.0, 0.95, 0.24), head=(2, 15, 1))),
            (1.05, shuck((x, y + 0.5, z), (-3.6, 15.5, 18.6), (-0.05, 0.95, 0.26), head=(0, 17, 0))),
            (1.35, shuck((x, y, z), (-6.8, 13.5, 17.0), rHand=(0, 12, 0), head=(1, 17, 0))),
            (2.1, start)]


def anim_corn_rub():
    # A good one: tip it over towards the bucket and work the kernels loose with the thumb, then a nod.
    start = anim_corn_idle()[0][1]
    low = dict(hip=(0, 17, 0), abdomen=(0, 12, 0), chest=(0, 10, 0))
    at = (4.6, 17.0, 16.5)

    def rub(along, turn):                       # along the ear, inches from the left palm
        ear = norm((-0.55, 0.30, 0.75 + turn))
        r = tuple(a + along * b + c for a, b, c in zip(at, ear, (-0.6, 1.5, 0.0)))
        return shuck(at, r, ear, head=(-2, 17 + 0.5 * along - 3, 2), **low)
    return [(0.0, start), (0.45, rub(6.6, 0)), (0.7, rub(4.0, 0.05)), (0.95, rub(6.4, 0.1)), (1.2, rub(3.8, 0.05)), (1.45, rub(6.2, 0)), (1.7, rub(3.8, 0)), (1.9, rub(4.6, 0)),
            (2.4, shuck(EAR_AT, (-4.8, 15.5, 14.5), head=(0, 9, 4))), (2.65, shuck(EAR_AT, (-4.8, 15.0, 14.0), head=(0, 17, 4))), (3.2, start)]


def anim_corn_pick():
    # Something lay under that ear: the free hand goes down for it, lifts it to the eyes, and tucks it away.
    start = anim_corn_idle()[0][1]
    low = dict(hip=(0, 40, 0), abdomen=(-4, 21, 0), chest=(-4, 15, 0), neck=(0, -6, 0), lLeg=((9, -101, 0), 150, 62), rLeg=((-9, -101, 0), 150, 62))
    left, out = (8.5, 12.5, 16.0), (0.55, 0.78, 0.30)
    return [(0.0, start),
            (0.7, shuck(left, (-3.5, 8.0, 21.5), out, head=(3, 4, 0), **low)),
            (1.0, shuck(left, (-3.3, 7.6, 21.3), out, head=(3, 4, 0), **low)),
            (1.6, shuck(EAR_AT, (-3.4, 28.5, 14.0), rroll=20, head=(5, 8, 0))),
            (2.2, shuck(EAR_AT, (-3.6, 28.8, 14.0), rroll=30, head=(5, 9, 5))),
            (3.0, start)]


def anim_corn_munch():
    # Standing or anything else: only the right arm and the head. Up to the mouth, three bites along it, and down.
    def at(x, y, z, head, ear):
        return points(reach(pose(STAND, head=head, neck=(0, 3, 0)), "r", (x, y, z), (-0.8, -0.8, 0.0)), "r", ear)
    over = (0.97, 0.16, 0.10)
    down = at(-9.5, 45.0, 10.0, (0, 2, 0), (0.25, 0.75, 0.60))
    k = [(0.0, down), (0.55, at(-5.4, MOUTH[1] - 0.8, MOUTH[2] + 2.4, (-3, 8, 0), over))]
    for i, t in enumerate((0.8, 1.26, 1.70)):
        x = -5.6 + 0.9 * i
        k += [(t, at(x, MOUTH[1], MOUTH[2], (-2, 12, 0), over)), (t + 0.2, at(x, MOUTH[1] - 0.4, MOUTH[2] + 1.0, (-3, 7, 0), over))]
    return k + [(2.7, down)]


MOUTH = (0, 68.6, 5.6)


# ── Bread: on the knees at a board, both bare hands on a lump of dough ─────
KNEAD = dict(hip=(0, 44, 0), abdomen=(0, 23, 0), chest=(0, 15, 0), neck=(0, -18, 0))
PUSH = dict(hip=(0, 49, 0), abdomen=(0, 28, 0), chest=(0, 21, 0), neck=(0, -26, 0))

# A broad mesh body's hands come down 2 in wider and 3 in lower than this skeleton's
# (measured in-world, body_check.py). Halfway, both have them on the dough.
IN, UP = 1.5, 1.8


def dough(left, right, lroll=-12, rroll=12, rpole=(-0.9, 0.5, -0.5), lpole=(0.9, 0.5, -0.5), **kw):
    """Kneeling like hands(), but each hand goes its own way. x = the avatar's left."""
    kw = {**KNEAD, **kw}
    thigh = -61 - kw["hip"][1]
    p = pose(KNEEL, lLeg=((10, thigh, 0), 150, 62), rLeg=((-10, thigh, 0), 150, 62), **kw)
    p = reach(p, "l", (left[0] - IN, left[1] + UP, left[2]), lpole, lroll)
    return reach(p, "r", (right[0] + IN, right[1] + UP, right[2]), rpole, rroll)


def both(apart, y, z, roll=-12, **kw):
    return dough((apart, y, z), (-apart, y, z), roll, -roll, **kw)


def anim_dough_idle():
    # Hands resting on the dough, feeling it: a slow press with one and then the other. 8 s loop.
    def f(i, b):
        a = i * math.pi / 4
        s, c, breath = math.sin(a), math.cos(a), math.sin(2 * a)
        return dough((2.9, 5.3 + 0.4 * s, 19.8 + 0.5 * c), (-2.9, 5.3 - 0.4 * s, 19.8 - 0.5 * c),
                     chest=(0, 15 + 0.6 * breath, 0), head=(3 * s, 4 + 1.2 * c, 3 * s))
    return wobble(KNEEL, 0, 8.0, 1.0, f)


def anim_dough_fold():
    # Over the far edge, bring it back over itself, and lean in with the heels of both hands (1.0 s).
    start = anim_dough_idle()[0][1]
    return [(0.0, start),
            (0.35, both(3.2, 5.6, 22.4, -20, head=(0, 8, 0), **{**KNEAD, "hip": (0, 46, 0)})),
            (0.7, both(2.7, 9.2, 19.0, -24, head=(0, 12, 0))),
            (1.0, both(2.4, 4.6, 20.2, 0, head=(0, 6, 0), **PUSH)),
            (1.25, both(2.4, 4.3, 21.6, 0, head=(0, 4, 0), **PUSH)),
            (1.65, dough((3.8, 5.2, 20.6), (-2.2, 5.4, 18.6), head=(2, 11, 2))),
            (2.1, start)]


def anim_dough_dust():
    # The left hand fetches a pinch from the bowl, or wet fingers from the cup, and shakes it over the dough.
    start = anim_dough_idle()[0][1]
    rest = (-3.2, 5.3, 19.4)
    low = {**KNEAD, "hip": (0, 50, 0), "abdomen": (6, 27, 0), "neck": (0, -18, 0)}
    return [(0.0, start),
            (0.5, dough((8.5, 7.4, 25.0), rest, head=(14, 4, 0), **low)),
            (0.75, dough((8.3, 6.4, 25.2), rest, head=(14, 4, 0), **low)),
            (1.25, dough((1.6, 14.0, 20.5), rest, head=(2, 9, 0))),
            (1.42, dough((0.6, 13.2, 20.9), rest, head=(1, 9, 0))),
            (1.59, dough((1.9, 14.0, 20.2), rest, head=(1, 9, 0))),
            (1.76, dough((0.7, 13.2, 20.7), rest, head=(1, 9, 0))),
            (2.4, start)]


def anim_dough_ball():
    # A piece of it rolled round between the palms in front of the chest, a look, and a nod.
    start = anim_dough_idle()[0][1]
    up = dict(hip=(0, 15, 0), abdomen=(0, 8, 0), chest=(0, 6, 0), neck=(0, 5, 0))

    def roll(a):
        c, s = 0.9 * math.cos(a), 0.9 * math.sin(a)
        return dough((1.9, 20.5 + s, 15.5 + c), (-1.9, 20.5 - s, 15.5 - c), CUPPED, -CUPPED, head=(0, 15, 0), **up)
    k = [(0.0, start), (0.3, both(2.4, 5.0, 19.8, -30, head=(0, 11, 0))), (0.85, roll(0))]
    k += [(round(0.85 + 0.19 * i, 3), roll(i * math.pi / 2)) for i in range(1, 9)]
    return k + [(2.75, dough((2.3, 21.0, 15.0), (-2.3, 21.0, 15.0), CUPPED, -CUPPED, head=(0, 21, 0), **up)),
                (3.05, dough((2.3, 21.0, 15.0), (-2.3, 21.0, 15.0), CUPPED, -CUPPED, head=(0, 12, 0), **up)),
                (3.9, start)]


def anim_dough_pick():
    # Something lies beside the board: the right hand picks it up and lifts it to look.
    start = anim_dough_idle()[0][1]
    rest = (3.2, 5.3, 19.4)
    low = {**KNEAD, "hip": (0, 49, 0), "abdomen": (-7, 26, 0), "neck": (0, -18, 0)}
    return [(0.0, start),
            (0.7, dough(rest, (-9.5, 5.2, 21.0), head=(-15, 6, 0), **low)),
            (1.0, dough(rest, (-9.3, 4.2, 21.0), head=(-15, 6, 0), **low)),
            (1.7, dough((4.5, 11.5, 15.5), (-3.6, 25.5, 15.5), rroll=20, rpole=(-0.8, -0.6, -0.2), head=(-3, 9, 0), **{**KNEAD, "hip": (0, 24, 0), "neck": (0, 0, 0)})),
            (2.3, dough((4.5, 11.5, 15.5), (-3.8, 26.0, 15.3), rroll=30, rpole=(-0.8, -0.6, -0.2), head=(-3, 10, -5), **{**KNEAD, "hip": (0, 24, 0), "neck": (0, 0, 0)})),
            (3.2, start)]


def anim_roll_eat():
    # Standing or anything else: only the right arm and the head. Up, one bite at 0.75 s, and down.
    def at(x, y, z, head, along):
        return points(reach(pose(STAND, head=head, neck=(0, 3, 0)), "r", (x, y, z), (-0.8, -0.8, 0.0)), "r", along)
    # A broad body holds it 3 in further out (body_check.py), so the hand aims past the middle and the head turns to it
    over = (0.72, 0.40, -0.57)
    down = at(-9.5, 45.0, 10.0, (0, 2, 0), (0.25, 0.75, 0.60))
    return [(0.0, down), (0.55, at(-2.6, MOUTH[1] - 2.1, MOUTH[2] + 1.6, (-3, 7, -14), over)), (0.75, at(-0.9, MOUTH[1] - 1.8, MOUTH[2] + 0.3, (-3, 12, -19), over)),
            (1.0, at(-3.4, MOUTH[1] - 3.6, MOUTH[2] + 2.6, (-1, 5, -9), over)), (1.9, down)]


# ── Shrimp: on the knees at the water's edge, a rope through both bare hands ─
# The rope (piece `Line`) passes 16 in above the knees: right hand near, left hand ahead.
HAULER = dict(hip=(0, 17, 0), abdomen=(0, 10, 0), chest=(0, 7, 0), neck=(0, -2, 0))


def rope(left, right, **kw):
    return dough(left, right, -25, 25, (-0.8, -0.3, -0.6), **{**HAULER, **kw})


def anim_rope_idle():
    # Feeling the line: it is drawn in a little and let out again, the eyes on the water. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c = math.sin(a), math.sin(2 * a)
        return rope((3.1, 15.4 + 0.5 * c, 20.2 - 0.9 * s), (-1.8, 16.2 + 0.4 * c, 15.6 - 0.8 * s),
                    hip=(0, 17 - 1.0 * s, 0), head=(3 * s, 5 + 2 * c, 1.5 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_rope_haul():
    # Hand over hand, three long pulls, leaning back into each. The trap breaks the surface at 1.7 s and is in at 2.5 s.
    start = anim_rope_idle()[0][1]
    out, back = dict(hip=(0, 30, 0), head=(0, 2, 0)), dict(hip=(0, 6, 0), head=(0, 10, 0))
    far, near = 24.5, 12.5
    return [(0.0, start),
            (0.40, rope((3.0, 15.6, far), (-1.9, 16.0, near + 2), **out)),
            (0.85, rope((3.2, 17.0, near), (-1.7, 17.0, far - 7), **back)),
            (1.25, rope((3.3, 16.6, near + 1), (-1.7, 15.8, far), **out)),
            (1.70, rope((3.0, 16.6, far - 7), (-2.0, 17.4, near), **back)),
            (2.05, rope((3.0, 15.0, far), (-2.1, 16.4, near + 1), **{**out, "hip": (0, 32, 0)})),
            (2.50, rope((3.2, 16.6, near + 2), (-2.0, 17.2, near), **{**back, "hip": (0, 8, 0)})),
            (3.20, start)]


def anim_rope_take():
    # Reaches down into the trap with the right hand at 0.8 s, lifts what is there to the light and looks it over.
    start = anim_rope_idle()[0][1]
    low = dict(hip=(0, 42, 0), abdomen=(0, 20, 0), chest=(0, 12, 0), neck=(0, -14, 0))
    up = dict(hip=(0, 12, 0), abdomen=(0, 6, 0), chest=(0, 4, 0), neck=(0, 2, 0))
    rest = (4.0, 14.4, 18.5)
    return [(0.0, start),
            (0.80, rope(rest, (-3.5, 7.6, 24.5), head=(-4, 8, 0), **low)),
            (1.10, rope(rest, (-2.9, 6.6, 24.8), head=(-4, 9, 0), **low)),
            (1.80, rope((4.2, 14.2, 16.0), (-3.6, 25.0, 15.0), head=(-4, 12, -4), **up)),
            (2.50, rope((4.2, 14.2, 16.0), (-3.3, 25.8, 15.0), head=(-4, 13, -7), **up)),
            (3.30, start)]


def anim_shell_listen():
    # Standing or anything else: only the right arm and the head. Up to the ear at 0.9 s, listening, and down.
    def at(x, y, z, head):
        return reach(pose(STAND, head=head, neck=(0, 2, 0)), "r", (x, y, z), (-0.9, -0.7, 0.0), 20)
    down, ear = at(-9.5, 45.0, 10.0, (0, 2, 0)), (-5.0, MOUTH[1] + 1.2, -0.6)
    return [(0.0, down), (0.9, at(*ear, (-9, 3, -4))), (2.2, at(ear[0], ear[1] + 0.3, ear[2], (-11, 5, -2))),
            (3.6, at(ear[0], ear[1], ear[2] + 0.2, (-10, 2, -6))), (4.8, at(*ear, (-11, 4, -3))), (5.8, down)]


# ── Leeches: sitting on a boulder in the bog, the right foot down in the water ─
# The bed is under 8 to 14 in of water: the seat is 24 in up, the ledge for the left foot 13.4 in.
STONE = 28.0         # hip height, inches
DIPPED, TUCKED = (23.0, 4.0), (14.5, 16.0)      # right and left ankle: ahead, up


def perch(rfoot=DIPPED, left=None, right=None, toes=None, **kw):
    """Sitting, each foot put where it should be. Hands None: resting above the knee."""
    kw = {**dict(hip=(0, 14, 0), abdomen=(0, 11, 0), chest=(0, 9, 0), neck=(0, 2, 0), head=(0, 12, 0)), **kw}
    p = pose(ground=False, hip_pos=(0, STONE - HIP_Y, 0), **kw)
    w = world_pos(pose_quats(p), ground_hip(None, p))
    T, S = (math.sqrt(_dot(OFFSET[j], OFFSET[j])) for j in ("lShin", "lFoot"))
    for s, (z, y), out in (("l", TUCKED, 9), ("r", rfoot, -4)):
        dz, dy = z - w[s + "Thigh"][2], y - w[s + "Thigh"][1]
        n = min(math.hypot(dz, dy), (T + S) * 0.995)
        thigh = math.degrees(math.atan2(dz, -dy) + math.acos((T * T + n * n - S * S) / (2 * T * n)))
        bend = 180 - math.degrees(math.acos((T * T + S * S - n * n) / (2 * T * S)))
        leg = ((out, -thigh - kw["hip"][1], 0), bend)
        p = pose(p, **{s + "Leg": leg if s == "l" or toes is None else leg + (toes,)})
    w = world_pos(pose_quats(p), ground_hip(None, p))
    for s, hand, side in (("l", left, 1), ("r", right, -1)):
        at = hand or tuple(a + 0.5 * (b - a) + c for a, b, c in zip(w[s + "Thigh"], w[s + "Shin"], (0.5 * side, 3.4, 0.8)))
        p = reach(p, s, at, (0.6 * side, -0.6, -0.6))
    return p


def anim_bog_idle():
    # Sitting quite still, watching the foot. Only breath, and a glance at the water now and then. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c, breath = math.sin(a), math.cos(a), math.sin(2 * a)
        return perch(hip=(0, 14 + 0.5 * s, 0), chest=(0, 9 + 0.8 * breath, 0), head=(2 * s, 12 + 2 * c, -4 + 6 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_bog_shiver():
    # It tickles: shoulders up, a shudder through the back, the face turned away. The foot stays where it is.
    start = anim_bog_idle()[0][1]
    def sh(k, d):
        return perch(hip=(0, 14 - 7 * k, 1.6 * d), abdomen=(0, 11 - 4 * k, -1.5 * d), chest=(2.2 * d, 9 - 3 * k, 2.0 * d),
                     lCollar=(3, 13 * k), rCollar=(3, 13 * k), neck=(0, 4 * k, 0), head=(5 * k + 2.5 * d, 12 - 8 * k, 16 * k + 2 * d))
    return [(0.0, start), (0.35, sh(1, 1)), (0.50, sh(1, -1)), (0.65, sh(1, 1)), (0.80, sh(1, -0.8)), (0.95, sh(0.9, 0.6)),
            (1.15, sh(0.8, -0.3)), (1.60, sh(0.6, 0)), (2.30, start)]


def anim_bog_lift():
    # The foot comes out at 0.55 s. The right hand finds what is on it at 1.3 s, and has it off at 1.9 s.
    start = anim_bog_idle()[0][1]
    lean = dict(hip=(0, 17, 0), abdomen=(0, 25, 0), chest=(0, 21, 0), head=(0, 14, -3))
    back = dict(hip=(0, 10, 0), abdomen=(0, 9, 0), chest=(0, 7, 0))
    high = (28.0, 25.1)
    at = (-5.2, 30.1, 28.0)
    return [(0.0, start),
            (0.55, perch((26.5, 16.0), hip=(0, 15, 0))),
            (1.00, perch(high, right=(-7.5, 34.1, 23.5), **lean)),
            (1.35, perch(high, right=at, **lean)),
            (1.75, perch(high, right=(at[0], at[1] + 0.4, at[2] - 0.5), **lean)),
            (2.05, perch((27.6, 24.6), right=(-8.0, 42.6, 15.5), head=(-4, 6, -9), **back)),
            (2.80, perch((27.2, 23.6), right=(-7.6, 43.6, 15.5), head=(-6, 6, -11), **back)),
            (3.60, perch((25.4, 11.5), hip=(0, 15, 0))),
            (4.20, start)]


def anim_jar_look():
    # Right arm and head only: the jar goes up against the light at 0.9 s, turned a little each way, and down.
    def at(x, y, z, head, lean=0.0):
        return points(reach(pose(STAND, head=head, neck=(0, -3, 0)), "r", (x, y, z), (-0.8, -0.9, 0.0), 0), "r", (lean, 1.0, 0.0))
    down = at(-9.5, 45.5, 10.0, (0, 4, 0))
    return [(0.0, down), (0.9, at(-4.5, 65.5, 16.5, (-2, -6, -5))), (1.9, at(-4.3, 66.3, 16.0, (-6, -8, -6), 0.22)),
            (3.0, at(-4.6, 66.0, 15.6, (3, -7, -4), -0.16)), (3.9, at(-4.5, 65.6, 16.4, (-2, -6, -5))), (4.8, down)]


# ── Clay: on the knees before the bank, the cutter in the right hand ─────────
def wire(right, left=(6.2, 12.6, 11.5), lean=(0.05, 0.1, 1.0), **kw):
    """lean: where the cutter's bow points."""
    return points(rope(left, right, **{**dict(hip=(0, 15, 0), head=(0, 8, 0)), **kw}), "r", lean)


def anim_wire_idle():
    # The cutter held ready, the eyes going along the bank to see where the clay runs. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c, b = math.sin(a), math.cos(a), math.sin(2 * a)
        return wire((-5.6 + 0.4 * s, 14.6 + 0.3 * b, 18.6 + 0.3 * c), hip=(0, 15 + 0.6 * b, 0), head=(-1 + 2 * b, 8 + 1.5 * c, 11 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_wire_cut():
    # In on the right at 0.5 s, drawn slowly through to the left until 1.7 s; the left hand is there when the slab drops at 1.9 s.
    start = anim_wire_idle()[0][1]
    low = dict(abdomen=(0, 14, 0), chest=(0, 9, 0))
    under = (4.9, 10.0, 17.2)
    return [(0.0, start),
            (0.50, wire((-9.6, 13.4, 22.6), hip=(0, 24, -7), head=(0, 8, -7), **low)),
            (0.90, wire((-5.6, 14.2, 23.8), (6.2, 11.0, 15.5), hip=(0, 25, -3), head=(0, 8, -3), **low)),
            (1.30, wire((-1.4, 13.4, 23.4), under, hip=(0, 25, 2), head=(0, 9, 2), **low)),
            (1.70, wire((0.6, 13.8, 20.4), (4.8, 9.6, 17.2), (0.15, 0.1, 1.0), hip=(0, 24, 7), head=(0, 10, 6), **low)),
            (2.10, wire((-1.6, 14.0, 20.6), (4.8, 10.2, 16.8), hip=(0, 20, 4), head=(0, 14, 7), **low)),
            (2.90, start)]


def anim_wire_press():
    # What came off, in the left hand: up to the light, a squeeze or two to feel how smooth it is, and down.
    start = anim_wire_idle()[0][1]
    up = dict(hip=(0, 10, 0), abdomen=(0, 7, 0), chest=(0, 5, 0))
    def at(y, z, tilt):
        return wire((-6.4, 12.8, 15.0), (3.4, y, z), hip=up["hip"], abdomen=up["abdomen"], chest=up["chest"], head=(3 + tilt, 14, 9))
    return [(0.0, start), (0.8, at(22.5, 15.2, 0)), (1.15, at(22.0, 14.8, 2)), (1.5, at(22.7, 15.2, 0)), (1.85, at(22.1, 14.8, -2)), (2.3, at(22.8, 15.3, 1)), (3.1, start)]


def anim_fish_show():
    # Right arm and head only: the little fish held out for all to see at 0.9 s, turned a bit, then admired from close by.
    def at(x, y, z, head, lean=0.0):
        return points(reach(pose(STAND, head=head, neck=(0, -2, 0)), "r", (x, y, z), (-0.9, -0.8, 0.0), 0), "r", (1.0, 0.25 + lean, 0.15))
    down = at(-9.5, 45.5, 10.0, (0, 3, 0))
    return [(0.0, down), (0.9, at(-5.2, 55.3, 17.6, (0, -5, 3))), (1.7, at(-5.0, 56.0, 17.6, (3, -6, 9), 0.22)), (2.5, at(-5.2, 55.4, 17.6, (-3, -5, -7), -0.12)),
            (3.4, at(-4.6, 57.2, 14.5, (-4, 8, -3), 0.1)), (4.1, at(-4.6, 57.4, 14.4, (-4, 4, -3), 0.05)), (5.0, down)]


# ── Beehive: on the knees before it, smouldering grass in the right hand, the left one free ─
def hive(right, left=(5.4, 11.0, 11.0), lean=(0.1, 0.75, 0.65), **kw):
    """lean: where the smoking end points."""
    return points(rope(left, right, **{**dict(hip=(0, 13, 0), head=(0, 6, 0)), **kw}), "r", lean)


def anim_hive_idle():
    # The grass held out, wafted slowly from side to side, the eyes on the bees. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c, b = math.sin(a), math.cos(a), math.sin(2 * a)
        return hive((-4.6 + 1.5 * s, 16.0 + 0.4 * b, 17.0 + 0.4 * c), lean=(0.1 + 0.2 * c, 0.75, 0.65), hip=(0, 13 + 0.6 * b, 0), head=(2 * b, 6 + 1.5 * c, 8 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_hive_puff():
    # The grass up before the chin at 0.6 s, a long breath across it until 1.5 s, and down.
    start = anim_hive_idle()[0][1]
    fwd = (0.15, 0.25, 1.0)
    return [(0.0, start),
            (0.35, hive((-3.6, 21.0, 14.6), lean=(0.1, 0.5, 0.85), hip=(0, 8, 0), head=(0, -4, 0))),
            (0.65, hive((-2.6, 22.6, 15.2), lean=fwd, hip=(0, 14, 0), head=(0, 3, 0))),
            (1.10, hive((-2.4, 21.8, 16.4), lean=fwd, hip=(0, 19, 2), head=(0, 7, 3))),
            (1.55, hive((-2.6, 21.2, 16.8), lean=fwd, hip=(0, 20, 3), head=(0, 8, 4))),
            (2.40, start)]


def anim_hive_snap():
    # The left hand to the comb at 0.7 s, a twist, it comes off at 1.2 s, and up to be looked at.
    start = anim_hive_idle()[0][1]
    away = (-6.6, 17.0, 14.0)
    low = dict(abdomen=(0, 13, 0), chest=(0, 9, 0))
    return [(0.0, start),
            (0.70, hive(away, (3.4, 10.4, 18.4), hip=(0, 23, 5), head=(0, 8, 6), **low)),
            (0.95, hive(away, (3.9, 10.0, 18.5), hip=(0, 24, 4), head=(0, 8, 7), **low)),
            (1.20, hive(away, (3.3, 11.4, 17.6), hip=(0, 19, 5), head=(0, 10, 7), **low)),
            (1.80, hive(away, (3.2, 21.0, 14.6), hip=(0, 10, 0), head=(2, 13, 9))),
            (2.30, hive(away, (3.5, 21.5, 14.8), hip=(0, 10, 0), head=(-2, 13, 9))),
            (3.10, start)]


def anim_hive_sting():
    # Nearly there, and: ouch. Snatched back at 0.9 s, shaken, then looked at closely.
    start = anim_hive_idle()[0][1]
    away = (-6.4, 16.6, 13.8)
    def shake(s): return hive(away, (6.0 + 1.2 * s, 17.6 + 0.7 * s, 12.6), hip=(0, 4, 0), head=(-2 * s, -2, 8))
    return [(0.0, start),
            (0.62, hive(away, (3.7, 10.8, 18.2), hip=(0, 21, 4), abdomen=(0, 13, 0), chest=(0, 9, 0), head=(0, 8, 6))),
            (0.92, hive(away, (5.8, 17.4, 13.0), hip=(0, 3, 0), head=(0, -5, 4))),
            (1.08, shake(1)), (1.24, shake(-1)), (1.40, shake(1)), (1.56, shake(-1)), (1.72, shake(0.6)),
            (2.20, hive(away, (3.6, 21.4, 14.2), hip=(0, 9, 0), head=(3, 13, 9))),
            (3.00, start)]


def anim_candle_blow():
    # Right arm and head only: the candle up before the lips at 0.8 s, a breath at 1.25 s, a look at the wick, and down.
    def at(x, y, z, head, lean=0.0):
        return points(reach(pose(STAND, head=head, neck=(0, 2, 0)), "r", (x, y, z), (-0.8, -0.9, 0.0), 0), "r", (lean, 1.0, 0.0))
    down = at(-9.5, 45.5, 10.0, (0, 4, 0))
    return [(0.0, down), (0.8, at(-2.4, MOUTH[1] - 6.0, MOUTH[2] + 6.4, (0, -3, -5))), (1.25, at(-2.2, MOUTH[1] - 5.8, MOUTH[2] + 5.6, (0, 9, -5))),
            (1.75, at(-2.4, MOUTH[1] - 6.2, MOUTH[2] + 6.4, (0, 7, -5))), (2.5, at(-3.0, MOUTH[1] - 7.4, MOUTH[2] + 7.0, (3, 8, -8), 0.06)), (3.5, down)]


# ── Herb patch: kneeling over it, snips low in the right hand, the left one among the leaves ─
def herb(right, left=(4.6, 9.4, 13.4), lean=(0.05, -0.35, 0.95), **kw):
    """lean: where the blades point."""
    return points(rope(left, right, **{**dict(hip=(0, 20, 0), head=(0, 13, 0), lpole=(0.9, 0.0, -0.5)), **kw}), "r", lean)


FACE = (0.85, -0.9, 0.1)      # the elbow hangs when the hand is up at the face


def anim_herb_idle():
    # Looking from plant to plant, the free hand drifting over the leaves, the snips waiting. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c, b = math.sin(a), math.cos(a), math.sin(2 * a)
        return herb((-5.6 + 0.3 * s, 11.6 + 0.3 * b, 13.6 + 0.3 * c), (4.6 + 1.1 * c, 11.0 + 0.5 * b, 13.2 + 0.8 * s), hip=(0, 20 + 0.8 * b, 1.2 * s), head=(2 * b, 13 + 2 * c, 9 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_herb_turn():
    # A leaf between two fingers at 0.9 s, turned over, a close look, and let go.
    start = anim_herb_idle()[0][1]
    wait = (-6.2, 11.8, 12.6)
    low = dict(abdomen=(0, 12, 0), chest=(0, 8, 0))
    return [(0.0, start),
            (0.60, herb(wait, (3.2, 10.6, 16.6), hip=(0, 24, 3), head=(0, 12, 5), **low)),
            (0.90, herb(wait, (3.0, 10.2, 17.0), hip=(0, 26, 3), head=(2, 13, 5), **low)),
            (1.35, herb(wait, (2.5, 11.8, 16.8), hip=(0, 26, 3), head=(6, 15, 4), **low)),
            (1.90, herb(wait, (2.5, 11.5, 16.7), hip=(0, 26, 3), head=(-5, 15, 4), **low)),
            (2.70, start)]


def anim_herb_snip():
    # The left hand takes the stem, the snips close on it at 0.9 s, and it goes up to the nose.
    start = anim_herb_idle()[0][1]
    low = dict(abdomen=(0, 12, 0), chest=(0, 8, 0))
    rest = (-6.0, 12.0, 12.4)
    return [(0.0, start),
            (0.60, herb((-2.6, 10.2, 14.6), (2.9, 12.2, 16.8), hip=(0, 25, 2), head=(0, 12, 3), **low)),
            (0.90, herb((-2.0, 9.8, 15.0), (2.7, 12.4, 16.8), hip=(0, 26, 2), head=(0, 13, 3), **low)),
            (1.10, herb((-2.6, 10.1, 14.6), (2.8, 13.4, 16.4), hip=(0, 24, 2), head=(0, 13, 3), **low)),
            (1.80, herb(rest, (1.8, 27.6, 12.4), hip=(0, 11, 0), head=(0, 12, 4), lpole=FACE)),
            (2.40, herb(rest, (1.5, 29.0, 11.4), hip=(0, 10, 0), head=(0, 6, 4), lpole=FACE)),
            (3.20, start)]


def anim_nettle_ouch():
    # Fingers on a nettle at 0.9 s: snatched away, shaken twice, and blown on.
    start = anim_herb_idle()[0][1]
    wait = (-6.4, 12.0, 12.4)
    def shake(s): return herb(wait, (6.4 + 1.1 * s, 15.6 + 0.8 * s, 12.8), hip=(0, 9, 0), head=(-2 * s, 2, 8))
    return [(0.0, start),
            (0.70, herb(wait, (3.3, 10.8, 16.4), hip=(0, 24, 3), abdomen=(0, 12, 0), chest=(0, 8, 0), head=(0, 12, 5))),
            (0.90, herb(wait, (3.3, 10.4, 16.6), hip=(0, 24, 3), abdomen=(0, 12, 0), chest=(0, 8, 0), head=(0, 12, 5))),
            (1.20, herb(wait, (5.9, 15.2, 13.0), hip=(0, 8, 0), head=(0, -3, 5))),
            (1.36, shake(1)), (1.52, shake(-1)), (1.68, shake(1)), (1.84, shake(-0.6)),
            (2.35, herb(wait, (1.9, 27.0, 12.8), hip=(0, 11, 0), head=(0, 12, 5), lpole=FACE)),
            (2.85, herb(wait, (1.9, 27.4, 12.6), hip=(0, 12, 0), head=(0, 9, 5), lpole=FACE)),
            (3.60, start)]


# ── Berry bush: a basket held out by its handle in the right hand, clear of the knee, the left one at the branches ─
def berry(right, left=(5.4, 12.0, 12.6), lean=(0.55, 0.0, 0.85), **kw):
    """lean: which way the basket's handle runs."""
    return points(rope(left, right, **{**dict(hip=(0, 15, 0), head=(0, 8, 0), lpole=(0.9, -0.2, -0.4)), **kw}), "r", lean)


def anim_berry_idle():
    # Looking over the bush, the basket held out below it, the free hand near the twigs. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c, b = math.sin(a), math.cos(a), math.sin(2 * a)
        return berry((-12.0 + 0.5 * s, 16.0 + 0.2 * b, 14.5 + 0.3 * c), (5.0 + 0.7 * c, 13.2 + 0.6 * b, 14.0 + 0.7 * s), hip=(0, 15 + 0.7 * b, 1.0 * s), head=(2 * b, 2 + 3 * c, 9 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_berry_shake():
    # Up to a branch at 0.5 s, four quick shakes, and the eyes go down with what falls.
    start = anim_berry_idle()[0][1]
    out = (-10.6, 15.8, 16.0)
    def sh(s, head): return berry(out, (4.3 + 0.7 * s, 23.6 - 0.6 * s, 17.6 + 0.5 * s), hip=(0, 15, 1.0 * s), head=(0, head, 4 + s))
    return [(0.0, start),
            (0.50, sh(0, -10)), (0.64, sh(1, -10)), (0.78, sh(-1, -9)), (0.92, sh(1, -6)), (1.06, sh(-1, -2)), (1.20, sh(0.6, 4)), (1.34, sh(-0.4, 10)),
            (1.80, berry(out, (4.8, 19.0, 15.6), hip=(0, 16, 0), head=(0, 17, -4))),
            (2.60, start)]


def anim_berry_peek():
    # The basket comes up a little, a look into it, two fingers take one berry, and it is eaten.
    start = anim_berry_idle()[0][1]
    up = (-10.5, 18.0, 15.0)
    over = dict(hip=(0, 16, -6), head=(-24, 16, 0), neck=(-12, 4, 0))
    return [(0.0, start),
            (0.60, berry(up, (1.0, 18.5, 14.6), **over)),
            (1.05, berry(up, (-4.0, 17.2, 15.0), **over)),
            (1.30, berry(up, (-4.2, 16.8, 15.0), **over)),
            (2.00, berry((-11.4, 17.0, 14.8), (1.3, 28.0, 11.4), hip=(0, 11, -1), head=(0, 4, 2), lpole=FACE)),
            (2.25, berry((-11.4, 17.0, 14.8), (1.3, 28.2, 11.0), hip=(0, 11, -1), head=(0, 3, 2), lpole=FACE)),
            (2.80, berry((-11.8, 16.4, 14.6), (4.0, 18.6, 12.6), hip=(0, 13, 0), head=(0, 7, 4))),
            (3.05, berry((-11.9, 16.2, 14.6), (4.6, 16.0, 13.2), hip=(0, 14, 0), head=(0, 3, 5))),
            (3.55, start)]


def anim_berry_pick():
    # Something green under the bush: down with the left hand at 0.8 s, and up to have a look and a smell.
    start = anim_berry_idle()[0][1]
    rest = (-12.0, 16.0, 15.0)
    low = dict(abdomen=(0, 13, 0), chest=(0, 9, 0), lean=(0.9, 0.0, 0.85))
    return [(0.0, start),
            (0.80, berry(rest, (5.6, 9.8, 16.6), hip=(0, 24, 6), head=(0, 12, 12), **low)),
            (1.05, berry(rest, (5.2, 9.6, 16.8), hip=(0, 25, 6), head=(0, 12, 12), **low)),
            (1.75, berry(rest, (2.0, 26.4, 12.8), hip=(0, 11, 0), head=(0, 12, 4), lpole=FACE)),
            (2.40, berry(rest, (1.5, 28.6, 11.4), hip=(0, 10, 0), head=(0, 6, 4), lpole=FACE)),
            (3.20, start)]


def anim_berry_toss():
    # The whole body, so that the basket points the same way for everyone when the berry leaves it. A dip, a flick at 0.85 s that sends one berry up, the head
    # goes back under it, and it is caught at 2.0 s. Chewed, twice.
    def at(y, head, neck=0, z=4.6, x=-10.2):
        return points(reach(pose(STAND, head=head, neck=(0, neck, 0)), "r", (x, y, z), (-0.3, -0.2, -1.0), 0), "r", (0.25, 0.0, 1.0))
    low = 43.8
    return [(0.0, at(low, (-3, 10, -12))), (0.55, at(low - 0.5, (-3, 12, -12), 2)), (0.70, at(low - 0.9, (-3, 10, -12), 2)), (0.85, at(low + 1.0, (-3, 2, -11))), (0.98, at(low + 1.4, (-3, -6, -9), -4)),
            (1.35, at(low + 0.6, (0, -22, -3), -12)), (1.85, at(low, (0, -24, -1), -13)), (2.0, at(low, (0, -20, 0), -11)), (2.35, at(low, (0, 2, 0))),
            (2.60, at(low, (0, 6, 0))), (2.85, at(low, (0, 2, 0))), (3.10, at(low, (0, 6, 0))), (3.35, at(low, (0, 3, 0))), (3.90, at(low, (-3, 10, -12)))]


# ── Beach: kneeling over wet sand, bare hands ─
def sand(right, left=(7.0, 13.4, 13.0), **kw):
    return rope(left, right, **{**dict(hip=(0, 19, 0), head=(0, 12, 0), lpole=(0.9, 0.1, -0.5)), **kw})


def anim_beach_idle():
    # Looking over the sand, the left hand resting, the right one hovering and wandering. 8 s loop.
    def f(i):
        a = i * math.pi / 4
        s, c, b = math.sin(a), math.cos(a), math.sin(2 * a)
        return sand((-4.6 + 1.5 * s, 12.0 + 0.5 * b, 15.0 + 0.9 * c), (7.0 + 0.2 * s, 13.4 + 0.3 * b, 12.6 + 0.2 * c), hip=(0, 19 + 0.8 * b, 1.2 * s), head=(2 * b, 11 + 3 * c, 11 * s))
    return [(float(i), f(i)) for i in range(9)]


def anim_beach_brush():
    # Down to the sand at 0.45 s, four soft strokes from side to side, and a look at what shows.
    start = anim_beach_idle()[0][1]
    low = dict(abdomen=(0, 12, 0), chest=(0, 8, 0))
    def st(x, z=16.4, y=8.9): return sand((x, y, z), hip=(0, 27, 0.5 * x), head=(0, 12, x), **low)
    return [(0.0, start), (0.45, st(-1.9)), (0.75, st(-6.4, 15.8)), (1.05, st(-2.0, 16.2)), (1.35, st(-6.4, 15.2)), (1.65, st(-2.2, 15.6)),
            (2.10, sand((-5.4, 11.2, 14.6), hip=(0, 24, 0), head=(0, 15, 1), **low)), (2.80, start)]


def anim_beach_lift():
    # Out of the sand at 0.7 s, up before the lips at 1.3 s, a breath that takes the sand off it, and a good look.
    start = anim_beach_idle()[0][1]
    low = dict(abdomen=(0, 12, 0), chest=(0, 8, 0))
    up = dict(rpole=(-0.85, -0.9, 0.1))
    return [(0.0, start), (0.45, lifted((-2.8, 8.9, 17.2), hip=(0, 26, 0), head=(0, 12, -3), **low)), (0.70, lifted((-2.6, 9.3, 17.0), hip=(0, 26, 0), head=(0, 12, -3), **low)),
            (1.35, lifted((-1.4, 28.4, 12.8), hip=(0, 11, 0), head=(0, 2, -4), **up)), (1.65, lifted((-1.4, 28.6, 12.2), hip=(0, 13, 0), head=(0, 10, -4), **up)),
            (2.05, lifted((-1.7, 27.8, 13.0), hip=(0, 11, 0), head=(0, 8, -6), **up)), (2.60, lifted((-2.4, 26.6, 13.8), hip=(0, 10, 0), head=(5, 7, -9), **up)), (3.50, start)]


def lifted(right, rpole=(-0.8, -0.3, -0.6), **kw):
    """sand(), with an elbow that can hang when the hand is at the face."""
    return dough((7.0, 13.4, 13.0), right, -25, 25, rpole, **{**HAULER, **dict(hip=(0, 19, 0), head=(0, 12, 0), lpole=(0.9, 0.1, -0.5)), **kw})


def anim_beach_toss():
    # Out of the sand at 0.6 s, one look, and over the right shoulder with it at 1.5 s. It lands a moment later.
    start = anim_beach_idle()[0][1]
    low = dict(abdomen=(0, 12, 0), chest=(0, 8, 0))
    side = (-0.95, -0.35, -0.2)
    return [(0.0, start), (0.40, lifted((-2.8, 8.9, 17.2), hip=(0, 26, 0), head=(0, 12, -3), **low)), (0.62, lifted((-2.7, 9.5, 16.9), hip=(0, 25, 0), head=(0, 12, -3), **low)),
            (1.10, lifted((-4.0, 20.6, 14.6), hip=(0, 13, 0), head=(0, 10, -8), rpole=side)), (1.28, lifted((-4.6, 20.2, 14.6), hip=(0, 14, 0), head=(0, 11, -8), rpole=side)),
            (1.62, lifted((-10.2, 29.0, 6.4), hip=(-4, 8, 0), head=(-5, 4, -8), rpole=side)), (1.80, lifted((-10.8, 28.6, 5.6), hip=(-4, 8, 0), head=(-4, 5, -4), rpole=side)),
            (2.25, lifted((-8.4, 18.0, 13.0), hip=(0, 14, 0), head=(0, 9, 0))), (2.90, start)]


LEFT_ARM = {"lCollar", "lShldr", "lForeArm", "lHand"}
MUNCH = {"rCollar", "rShldr", "rForeArm", "rHand", "neck", "head"}

ANIMS = {
    "fishing_wait":             (anim_wait, None),
    "fishing_charge":           (anim_charge, None),
    "fishing_cast":             (anim_cast, None),
    "fishing_nibble":           (anim_nibble, None),
    "fishing_yank":             (anim_yank, None),
    "fishing_reel":             (anim_reel, LEFT_ARM),
    "fishing_fight_steady":     (anim_fight_steady, None),
    "fishing_fight_lean_left":  (lambda: anim_fight_lean("left"), None),
    "fishing_fight_lean_right": (lambda: anim_fight_lean("right"), None),
    "fishing_fight_strain":     (anim_fight_strain, None),
    "fishing_landed":           (anim_landed, None),
    "fishing_disappointed":     (anim_disappointed, None),
    "cheer":                    (anim_cheer, None),
    "prep_idle":                (anim_prep_idle, None),
    "prep_chop":                (anim_prep_chop, None),
    "prep_done":                (anim_prep_done, None),
    "dig_idle":                 (anim_gather_idle, None),
    "dig_scoop":                (anim_gather_dig, None),
    "dig_find":                 (anim_gather_find, None),
    "net_idle":                 (anim_net_idle, None),
    "net_sweep":                (anim_net_sweep, None),
    "net_find":                 (anim_net_find, None),
    "cricket_idle":             (anim_cricket_idle, None),
    "cricket_cup":              (anim_cricket_cup, None),
    "cricket_peek":             (anim_cricket_peek, None),
    "hat_idle":                 (anim_hat_idle, None),
    "hat_drop":                 (anim_hat_drop, None),
    "grub_idle":                (anim_grub_idle, None),
    "grub_dark":                (anim_grub_dark, None),
    "grub_reach":               (anim_grub_reach, None),
    "corn_idle":                (anim_corn_idle, None),
    "corn_pull":                (anim_corn_pull, None),
    "corn_rub":                 (anim_corn_rub, None),
    "corn_pick":                (anim_corn_pick, None),
    "corn_munch":               (anim_corn_munch, MUNCH),
    "dough_idle":               (anim_dough_idle, None),
    "dough_fold":               (anim_dough_fold, None),
    "dough_dust":               (anim_dough_dust, None),
    "dough_ball":               (anim_dough_ball, None),
    "dough_pick":               (anim_dough_pick, None),
    "roll_eat":                 (anim_roll_eat, MUNCH),
    "rope_idle":                (anim_rope_idle, None),
    "rope_haul":                (anim_rope_haul, None),
    "rope_take":                (anim_rope_take, None),
    "shell_listen":             (anim_shell_listen, MUNCH),
    "bog_idle":                 (anim_bog_idle, None),
    "bog_shiver":               (anim_bog_shiver, None),
    "bog_lift":                 (anim_bog_lift, None),
    "jar_look":                 (anim_jar_look, MUNCH),
    "wire_idle":                (anim_wire_idle, None),
    "wire_cut":                 (anim_wire_cut, None),
    "wire_press":               (anim_wire_press, None),
    "fish_show":                (anim_fish_show, MUNCH),
    "hive_idle":                (anim_hive_idle, None),
    "hive_puff":                (anim_hive_puff, None),
    "hive_snap":                (anim_hive_snap, None),
    "hive_sting":               (anim_hive_sting, None),
    "candle_blow":              (anim_candle_blow, MUNCH),
    "herb_idle":                (anim_herb_idle, None),
    "herb_turn":                (anim_herb_turn, None),
    "herb_snip":                (anim_herb_snip, None),
    "nettle_ouch":              (anim_nettle_ouch, None),
    "berry_idle":               (anim_berry_idle, None),
    "berry_shake":              (anim_berry_shake, None),
    "berry_peek":               (anim_berry_peek, None),
    "berry_pick":               (anim_berry_pick, None),
    "berry_toss":               (anim_berry_toss, None),
    "beach_idle":              (anim_beach_idle, None),
    "beach_brush":             (anim_beach_brush, None),
    "beach_lift":              (anim_beach_lift, None),
    "beach_toss":              (anim_beach_toss, None),
    "hat_peek":                 (anim_hat_peek, None),
}

# ── SL binary .anim (KeyframeMotion v1.0) ──────────────────────────────────
import struct

SL_JOINT = {
    "hip": "mPelvis", "abdomen": "mTorso", "chest": "mChest", "neck": "mNeck", "head": "mHead",
    "lCollar": "mCollarLeft", "lShldr": "mShoulderLeft", "lForeArm": "mElbowLeft", "lHand": "mWristLeft",
    "rCollar": "mCollarRight", "rShldr": "mShoulderRight", "rForeArm": "mElbowRight", "rHand": "mWristRight",
    "lThigh": "mHipLeft", "lShin": "mKneeLeft", "lFoot": "mAnkleLeft",
    "rThigh": "mHipRight", "rShin": "mKneeRight", "rFoot": "mAnkleRight",
}
MAX_PELVIS_OFFSET = 5.0      # metres, LL_MAX_PELVIS_OFFSET
INCH = 0.0254
HAND_RELAXED, HAND_FIST = 1, 3

# priority 4 = base animation, 5 = plays over a base animation.
# loop_in: time (s) of the keyframe the loop restarts at. It must be a keyframe
# whose pose equals the last one, so the loop joins with no jump.
#                            priority loop  loop_in ease_in ease_out hand
SETTINGS = {
    "fishing_wait":             (4, True,  0.0,  0.5, 0.5, HAND_FIST),
    "fishing_charge":           (4, True,  0.9,  0.3, 0.2, HAND_FIST),
    "fishing_fight_steady":     (4, True,  0.0,  0.3, 0.3, HAND_FIST),
    "fishing_fight_lean_left":  (4, True,  0.0,  0.3, 0.3, HAND_FIST),
    "fishing_fight_lean_right": (4, True,  0.0,  0.3, 0.3, HAND_FIST),
    "fishing_fight_strain":     (4, True,  0.0,  0.3, 0.3, HAND_FIST),
    "prep_idle":                (4, True,  0.0,  0.4, 0.3, HAND_RELAXED),
    "prep_chop":                (4, False, 0.0,  0.2, 0.2, HAND_FIST),
    "prep_done":                (4, False, 0.0,  0.2, 0.4, HAND_RELAXED),
    "fishing_cast":             (5, False, 0.0,  0.1, 0.4, HAND_FIST),
    "fishing_nibble":           (5, False, 0.0,  0.1, 0.2, HAND_FIST),
    "fishing_yank":             (5, False, 0.0,  0.1, 0.3, HAND_FIST),
    "fishing_reel":             (5, True,  0.0,  0.2, 0.2, HAND_FIST),
    "fishing_landed":           (5, True,  1.6,  0.3, 0.5, HAND_FIST),
    "fishing_disappointed":     (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "cheer":                    (5, False, 0.0,  0.2, 0.4, HAND_FIST),
    "dig_idle":                 (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "dig_scoop":                (5, False, 0.0,  0.2, 0.4, HAND_FIST),
    "dig_find":                 (5, False, 0.0,  0.2, 0.5, HAND_FIST),
    "net_idle":                 (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "net_sweep":                (5, False, 0.0,  0.2, 0.4, HAND_FIST),
    "net_find":                 (5, False, 0.0,  0.2, 0.5, HAND_FIST),
    "cricket_idle":             (4, True,  0.0,  0.6, 0.5, HAND_RELAXED),
    "cricket_cup":              (5, False, 0.0,  0.2, 0.3, HAND_RELAXED),
    "cricket_peek":             (5, False, 0.0,  0.2, 0.5, HAND_RELAXED),
    "hat_idle":                 (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "hat_drop":                 (5, False, 0.0,  0.2, 0.3, HAND_FIST),
    "grub_idle":                (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "grub_dark":                (5, True,  0.0,  0.6, 0.5, HAND_FIST),
    "grub_reach":               (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "corn_idle":                (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "corn_pull":                (5, False, 0.0,  0.2, 0.3, HAND_FIST),
    "corn_rub":                 (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "corn_pick":                (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "corn_munch":               (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "dough_idle":               (4, True,  0.0,  0.6, 0.5, HAND_RELAXED),
    "dough_fold":               (5, False, 0.0,  0.2, 0.3, HAND_RELAXED),
    "dough_dust":               (5, False, 0.0,  0.3, 0.4, HAND_RELAXED),
    "dough_ball":               (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "dough_pick":               (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "roll_eat":                 (5, False, 0.0,  0.3, 0.4, HAND_FIST),
    "rope_idle":                (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "rope_haul":                (5, False, 0.0,  0.3, 0.4, HAND_FIST),
    "rope_take":                (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "shell_listen":             (5, False, 0.0,  0.4, 0.6, HAND_FIST),
    "bog_idle":                 (4, True,  0.0,  0.6, 0.5, HAND_RELAXED),
    "bog_shiver":               (5, False, 0.0,  0.2, 0.5, HAND_RELAXED),
    "bog_lift":                 (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "jar_look":                 (5, False, 0.0,  0.4, 0.6, HAND_FIST),
    "wire_idle":                (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "wire_cut":                 (5, False, 0.0,  0.3, 0.4, HAND_FIST),
    "wire_press":               (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "fish_show":                (5, False, 0.0,  0.4, 0.6, HAND_FIST),
    "hive_idle":                (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "hive_puff":                (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "hive_snap":                (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "hive_sting":               (5, False, 0.0,  0.2, 0.5, HAND_FIST),
    "candle_blow":              (5, False, 0.0,  0.4, 0.6, HAND_FIST),
    "herb_idle":                (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "herb_turn":                (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "herb_snip":                (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "nettle_ouch":              (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "berry_idle":               (4, True,  0.0,  0.6, 0.5, HAND_FIST),
    "berry_shake":              (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "berry_peek":               (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "berry_pick":               (5, False, 0.0,  0.3, 0.5, HAND_FIST),
    "berry_toss":               (5, False, 0.0,  0.4, 0.6, HAND_FIST),
    "beach_idle":               (4, True,  0.0,  0.6, 0.5, HAND_RELAXED),
    "beach_brush":             (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "beach_lift":              (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "beach_toss":              (5, False, 0.0,  0.3, 0.5, HAND_RELAXED),
    "hat_peek":                 (5, False, 0.0,  0.2, 0.5, HAND_FIST),
}


def _u16(v, lo, hi):
    v = max(lo, min(hi, v))
    return int(round((v - lo) / (hi - lo) * 65535))


def write_anim(name, frames):
    """frames: [(time_s, hip_pos, joint quats), ...] — each one becomes a key."""
    prio, loop, loop_in, ease_in, ease_out, hand = SETTINGS[name]
    dur = frames[-1][0]
    times = [_u16(t, 0.0, dur) for t, _, _ in frames]
    joints = []
    for n, _, _, _ in SKEL:
        rots = [qs[n] for _, _, qs in frames]
        moves = any(abs(r[0]) < 0.99999 for r in rots)
        pos = []
        if n == "hip":
            pos = [tuple((a - b) * INCH for a, b in zip(hp, (0.0, HIP_Y, 0.0))) for _, hp, _ in frames]
            if not any(max(abs(c) for c in p) > 0.0005 for p in pos):
                pos = []
        if not moves and not pos:
            continue   # never leaves the reference pose: not animated (layers cleanly)
        rk = []
        if moves:
            for t, (w, x, y, z) in zip(times, rots):
                if w < 0:
                    w, x, y, z = -w, -x, -y, -z
                # BVH (x left, y up, z fwd) → SL (x fwd, y left, z up)
                rk.append(struct.pack("<4H", t, _u16(z, -1, 1), _u16(x, -1, 1), _u16(y, -1, 1)))
        pk = [struct.pack("<4H", t, *(_u16(c, -MAX_PELVIS_OFFSET, MAX_PELVIS_OFFSET) for c in (pz, px, py)))
              for t, (px, py, pz) in zip(times, pos)]
        joints.append(SL_JOINT[n].encode() + b"\0" + struct.pack("<ii", prio, len(rk)) + b"".join(rk)
                      + struct.pack("<i", len(pk)) + b"".join(pk))
    data = struct.pack("<HHif", 1, 0, prio, dur) + b"\0"
    data += struct.pack("<ffiffII", loop_in if loop else 0.0, dur, 1 if loop else 0,
                        ease_in, ease_out, hand, len(joints))
    data += b"".join(joints) + struct.pack("<i", 0)
    path = os.path.join(HERE, name + ".anim")
    with open(path, "wb") as fh:
        fh.write(data)
    return path, dur, len(joints), len(data)


KEY_STEP = 0.1   # .anim key spacing (s); the viewer interpolates between keys


def peak_speed(frames):
    """Fastest any joint turns, in degrees per second."""
    top = 0.0
    for (t0, _, a), (t1, _, b) in zip(frames, frames[1:]):
        for j in a:
            d = min(1.0, abs(_dot(a[j], b[j])))
            top = max(top, math.degrees(2 * math.acos(d)) / (t1 - t0))
    return top


MAX_SPEED = 400.0   # deg/s: fastest any joint may turn


def check_rules(name, keys, only, loop_from, dense, anim_joints):
    """The animation rules (docs/BEST_PRACTICES.md 61, README). Any break stops the build."""
    errs = []
    # 1. Every bone held in a full-body animation (an unmoved bone is free for
    #    other animations to move). Layered animations list theirs in `only`.
    want = len(SKEL) if only is None else len(only & set(PARENT))
    if anim_joints != want:
        errs.append(f"holds {anim_joints} bones, needs {want}")
    # 2. A loop restarts on a keyframe whose pose equals the last one
    #    (checked by build) — and a looping animation must declare where.
    if SETTINGS[name][1] and loop_from is None:
        errs.append("loops but has no loop keyframe")
    # 3. Not too fast.
    sp = peak_speed(dense)
    if sp > MAX_SPEED:
        errs.append(f"peak {sp:.0f} deg/s > {MAX_SPEED:.0f}")
    # 4. Keyframes in time order, none closer than one frame.
    ts = [t for t, _ in keys]
    if any(b - a < 1.0 / FPS - 1e-9 for a, b in zip(ts, ts[1:])):
        errs.append("keyframes out of order or closer than one frame")
    if errs:
        raise SystemExit(f"{name}: " + "; ".join(errs))
    return sp


if __name__ == "__main__":
    import sys
    _selftest()
    for name, (fn, only) in ANIMS.items():
        keys = fn()
        _, loop, loop_in, _, _, _ = SETTINGS[name]
        loop_from = None
        if loop:
            loop_from = [round(t, 4) for t, _ in keys].index(round(loop_in, 4))
        dur = keys[-1][0]
        grid = [i * KEY_STEP for i in range(int(dur / KEY_STEP + 1e-6) + 1)]
        ktimes = sorted({round(t, 4) for t in grid + [t for t, _ in keys]})
        dense = build(keys, only, loop_from)
        path, secs, nj, size = write_anim(name, build(keys, only, loop_from, ktimes))
        sp = check_rules(name, keys, only, loop_from, dense, nj)
        if "--bvh" in sys.argv:   # only on request (ship .anim)
            write_bvh(name, dense)
        print(f"{name:26s} prio {SETTINGS[name][0]}  {secs:4.2f}s  {len(ktimes):3d} keys  "
              f"{nj:2d} joints  {size:6d} B  peak {sp:4.0f} deg/s")
    # twist against the rig's natural range, for every .anim here (the
    # Blender-made gather pair included); BEST_PRACTICES 60e
    import check_twist
    print()
    if check_twist.main(sorted(glob.glob(os.path.join(HERE, "*.anim")))):
        sys.exit("Twist past the rig's range (OVER above): fix it, or flag it to Matthew if meant.")
