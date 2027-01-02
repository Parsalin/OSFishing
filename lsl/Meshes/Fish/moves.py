"""The fish's own animations: swim, flop (lying on its right side) and held (hanging from the hand).
Angles are for each bone against the one before it, so the same code drives every fish."""
from fishkit import *
T6 = BONES[1:7]
#            seconds a beat, head swing, tail bones' swing, lag between bones (rad), fin paddle, flop bend, held sway, held wriggle
STYLE = {
    "largemouth_bass":      dict(beat=.95, head=2.5, amp=(3, 5, 7, 9, 12, 15), lag=.62, fin=14, bend=(10, 13, 14, 13, 10, 8), sway=1.6, wriggle=10),
    "american_eel":         dict(beat=1.35, head=9, amp=(15, 18, 20, 22, 24, 24), lag=1.05, fin=10, bend=(15, 18, 20, 20, 18, 15), sway=7, wriggle=18),
    "summer_flounder":      dict(beat=1.15, head=4, amp=(6, 8, 10, 12, 14, 16), lag=.80, fin=8, bend=(10, 12, 13, 13, 12, 10), sway=2, wriggle=10),
    "scalloped_hammerhead": dict(beat=1.7, head=5, amp=(3.5, 5, 7, 9, 12, 14), lag=.62, fin=4, bend=(9, 11, 12, 12, 11, 9), sway=1.4, wriggle=8),
    "blue_marlin":          dict(beat=.85, head=1.2, amp=(1, 2, 3.5, 6.5, 11, 17), lag=.50, fin=4, bend=(7, 9, 11, 12, 11, 10), sway=1.1, wriggle=7),
}
# calm cruising for the rest, by build
STYLE.update({
    "trout":  dict(beat=1.7, head=2, amp=(2, 3.5, 5, 7, 9.5, 13), lag=.60, fin=10, bend=(10, 13, 14, 13, 10, 8), sway=1.6, wriggle=10),
    "deep":   dict(beat=1.5, head=1.8, amp=(1.5, 2.5, 4, 6, 9, 14), lag=.50, fin=20, bend=(7, 9, 11, 11, 10, 9), sway=1.5, wriggle=10),
    "cat":    dict(beat=2.0, head=3.5, amp=(4, 6, 8, 10, 12, 13), lag=.72, fin=10, bend=(12, 15, 16, 15, 12, 9), sway=2.2, wriggle=12),
    "pike":   dict(beat=2.0, head=2, amp=(2, 3.5, 5.5, 8, 10, 12), lag=.66, fin=8, bend=(11, 14, 16, 15, 12, 9), sway=1.6, wriggle=11),
    "sturgeon": dict(beat=2.4, head=3.5, amp=(4, 6, 8, 10, 12, 13), lag=.72, fin=5, bend=(10, 13, 14, 14, 12, 10), sway=1.8, wriggle=9),
    "tuna_small": dict(beat=1.2, head=1.3, amp=(1, 2, 3.5, 6, 9, 14), lag=.5, fin=5, bend=(9, 11, 13, 13, 11, 9), sway=1.5, wriggle=11),
    "tuna":   dict(beat=1.3, head=.9, amp=(.6, 1.2, 2.2, 4.5, 8, 15), lag=.46, fin=3, bend=(6, 7, 9, 11, 12, 12), sway=1, wriggle=7),
})
STEP = .05


def rots(head, tail, jaw=0, fin=0, head_pitch=0):
    r = {"mPelvis": quat(yaw=head, pitch=head_pitch)}; r.update({b: quat(yaw=a) for b, a in zip(T6, tail)})
    r["mGroin"] = quat(pitch=jaw); r["mHipLeft"] = quat(roll=fin, yaw=-.5 * fin); r["mHipRight"] = quat(roll=-fin, yaw=.5 * fin); return r


def times(dur): n = round(dur / STEP); return [dur * i / n for i in range(n + 1)]
def bump(t, a, b): x = (t - a) / (b - a); return 0.0 if x <= 0 or x >= 1 else math.sin(math.pi * x) ** 2


def swim(s, jaw):
    w = 2 * math.pi / s["beat"]; dur = 4 * s["beat"]; out = []
    for t in times(dur):
        k = 1 + .18 * math.sin(2 * math.pi * t / dur); h = s["head"] * k * math.sin(w * t + .9)
        tail = [a * k * math.sin(w * t - s["lag"] * i) for i, a in enumerate(s["amp"])]; tail[0] -= h * .8
        out.append((t, rots(h, tail, jaw * .16 * (.5 - .5 * math.cos(w * t / 2)), s["fin"] * math.sin(w * t / 2)), np.zeros(3)))
    return out


def held(s, jaw):
    dur = 6.0; out = []; w = 2 * math.pi / dur
    for t in times(dur):
        e = bump(t, 2.6, 4.4); tail = [s["sway"] * math.sin(2 * w * t - .5 * i) + s["wriggle"] * e * (.6 + .12 * i) * math.sin(2 * math.pi * 2.0 * (t - 2.6) - .75 * i) for i in range(6)]
        gasp = jaw * (.25 + .75 * sum(bump(t, a, a + 1.0) for a in (.2, 1.5, 3.0, 4.6))); out.append((t, rots(0, tail, gasp, s["fin"] * .8 * e * math.sin(2 * math.pi * 2 * (t - 2.6))), np.zeros(3)))
    return out


def flop(s, jaw, J, P, W):
    """Curls head and tail up off the ground, slaps down, hops. Never goes below the ground it lies on."""
    dur = 4.4; out = []; floor = P[:, 1].min(); L = np.ptp(P[:, 0])
    hits = [(.15, .55, 1.0), (.75, 1.15, .8), (1.35, 1.8, 1.1), (3.0, 3.35, .55)]
    for t in times(dur):
        c = 0.0; hop = 0.0
        for a, b, k in hits: c += k * bump(t, a, b) - .28 * k * bump(t, b - .12, b + .24); hop += .05 * L * k * bump(t, b - .16, b + .22)
        late = lambda i: sum(k * bump(t - .018 * i, a, b) - .28 * k * bump(t - .018 * i, b - .12, b + .24) for a, b, k in hits)
        head = 15 * c * (sum(s["bend"]) / 68) ** .5; tail = [-b * late(i) for i, b in enumerate(s["bend"])]; tail[0] -= head * .45; tail[1] -= head * .25
        r = rots(head, tail, jaw * (.25 + .6 * max(0, math.sin(2 * math.pi * t / 1.1)) ** 2 * (1 if t < 4.35 else 1)), 6 * c)
        y = skin_points(P, W, matrices(J, r))[:, 1].min(); out.append((t, r, np.array([0, floor - y + hop, 0])))
    return out


def mount(s, jaw): return rots(5, [-9, -7, -2, 6, 12, 16], jaw * 1.25, 10)
def peak_speed(fr):
    m = 0
    for (t0, a, _), (t1, b, _) in zip(fr, fr[1:]):
        for n in a: d = abs(sum(x * y for x, y in zip(a[n], b[n]))); m = max(m, math.degrees(2 * math.acos(min(1, d))) / (t1 - t0))
    return m
