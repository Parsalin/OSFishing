"""Largemouth bass. Skin: Duane Raver / US Fish & Wildlife Service, public domain."""
from fishkit import *
Image.MAX_IMAGE_PIXELS = None
H = 1358
def z(pts): return [(x, H - y) for x, y in pts]


class Photo:
    def __init__(s, path):
        s.im = np.asarray(Image.open(path).convert("RGB"), float) / 255
        white = s.im.min(2) > .93; lab, _ = ndi.label(white); e = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
        s.a = ~np.isin(lab, list(e)); s.a = ndi.binary_erosion(s.a, iterations=2).astype(float)
        i = ndi.distance_transform_edt(s.a < .5, return_distances=False, return_indices=True); s.fill = s.im[i[0], i[1]]
    def at(s, x, zz):
        c = [s.im.shape[0] - zz, x]; return np.stack([ndi.map_coordinates(s.fill[..., k], c, order=1, mode="nearest") for k in range(3)], -1)
    def alpha(s, x, zz): return ndi.map_coordinates(s.a, [s.im.shape[0] - zz, x], order=1, mode="constant")


def make(ref, name="largemouth_bass", length=.56, fat=1, tint=None):
    ph = Photo(os.path.join(ref, "bass.jpg"))
    body = Body(
        top=z([(440, 470), (560, 415), (680, 425), (760, 447), (900, 437), (1050, 410), (1200, 345), (1350, 295), (1550, 258), (1800, 252), (2100, 256), (2260, 262), (2450, 300), (2600, 352), (2760, 430), (2900, 500), (3040, 548), (3150, 590), (3247, 655), (3282, 680)]),
        bot=z([(440, 745), (560, 800), (680, 768), (800, 758), (950, 790), (1080, 850), (1250, 955), (1450, 1010), (1700, 1062), (2000, 1062), (2250, 1092), (2400, 1100), (2600, 1060), (2800, 1020), (2950, 975), (3080, 925), (3200, 825), (3262, 765), (3282, 730)]),
        width=[(440, 14), (600, 48), (760, 66), (1000, 105), (1300, 170), (1600, 225), (1900, 245), (2200, 248), (2450, 236), (2650, 215), (2850, 184), (2985, 162), (3100, 140), (3200, 114), (3282, 92)],
        mid=z([(440, 610), (800, 610), (1300, 640), (1900, 690), (2400, 720), (2800, 740), (2985, 740), (3150, 715), (3282, 705)]),
        power=[(440, 2.0), (1500, 2.15), (2400, 2.2), (3282, 2.3)],
        mouth=dict(upper=z([(2985, 858), (3060, 790), (3140, 738), (3200, 700), (3247, 667)]), lower=z([(2985, 858), (3060, 803), (3130, 748), (3200, 727), (3280, 703)]), round=3.2), tail_x=440)
    if fat != 1: w0 = body.w; body.w = lambda x: w0(x) * (1 + (fat - 1) * sstep(900, 1500, x))
    fins = [
        dict(name="tail", cell=(.26, .24), base=z([(560, 428), (480, 520), (465, 610), (480, 700), (560, 795)]), edge=z([(75, 150), (60, 380), (150, 560), (70, 720), (-5, 870), (40, 925)]), mid=z([(320, 190), (270, 370), (300, 610), (270, 800), (330, 895)]), thick=12, res=(13, 7)),
        dict(name="softdorsal", cell=(.26, .18), base=z([(1055, 440), (1200, 375), (1400, 310), (1640, 275)]), edge=z([(890, 395), (900, 200), (1010, 70), (1180, 25), (1400, 90), (1660, 240)]), thick=16, res=(13, 5)),
        dict(name="spinydorsal", cell=(.26, .1), base=z([(1620, 275), (1900, 280), (2275, 285)]), edge=z([(1640, 235), (1780, 190), (1950, 85), (2070, 50), (2180, 130), (2290, 262)]), thick=16, res=(13, 4)),
        dict(name="anal", cell=(.26, .16), base=z([(1010, 800), (1180, 890), (1480, 990)]), edge=z([(840, 800), (830, 950), (970, 1135), (1120, 1150), (1300, 1120), (1560, 1015)]), thick=14, res=(13, 5)),
        dict(name="pectoral", cell=(.2, .16), base=z([(2345, 800), (2335, 880)]), edge=z([(1965, 665), (1942, 690), (1960, 780), (2005, 860), (2090, 918), (2215, 918)]), thick=5, paired=True, angle=32, curl=22, bone=True, res=(8, 5)),
        dict(name="pelvic", cell=(.2, .16), base=z([(2345, 1075), (2190, 1068)]), edge=z([(2185, 1262), (2075, 1318), (1965, 1325), (1960, 1190)]), thick=6, paired=True, angle=18, y=62, res=(7, 4)),
    ]
    def skin(s, X, V, Z, isl):
        # let the sides' detail run further over the back and belly, except on the head
        b = s.body; pr = .5 - .5 * np.cos(np.pi * V); k = .55 * (1 - sstep(2150, 2400, X)); f = pr + k * (V - pr)
        zs = np.where(f < .5, 0, 0) + np.where(k > 0, b.top(X) + (b.bot(X) - b.top(X)) * ((b.top(X) - Z) / (b.top(X) - b.bot(X)) * (1 - k) + k * V), Z)
        t, o = b.top(X), b.bot(X); zs = np.clip(zs, o + 9, t - 9); c = ph.at(X, zs)
        # the painted pectoral fin comes off the body: scales from further back go in its place
        rel = (t - zs) / (t - o); x2 = X - 455; c2 = ph.at(x2, np.clip(b.top(x2) - rel * (b.top(x2) - b.bot(x2)), b.bot(x2) + 9, b.top(x2) - 9)); y = H - zs
        m = sstep(1890, 1950, X) * (1 - sstep(2318, 2358, X)) * sstep(630, 675, y) * (1 - sstep(925, 965, y)); m = m[..., None]; c = c * (1 - m) + c2 * m
        c = s.head_ends(c, X, V, 2250, 2450, 3, top=.2, low=.78)
        g = c.mean(2); h = ndi.gaussian_filter(g, 1.2) - ndi.gaussian_filter(g, 14); c = c ** 1.05; return (tint(c, X, V) if tint else c), h * 9
    def finskin(s, f, S, T, P):
        c = ph.at(P[..., 0], P[..., 1]); a = ph.alpha(P[..., 0], P[..., 1])
        if f["name"] == "pectoral": a = np.ones_like(a)
        g = c.mean(2); return c, a, (ndi.gaussian_filter(g, 1) - ndi.gaussian_filter(g, 10)) * 7
    return Fish(name=name, body=body, fins=fins, skin=skin, finskin=finskin, length_px=3280, length=length, grip=(3120, H - 850), joints=[2330, 1960, 1600, 1260, 940, 560, 60], jaw_soft=170,
                eye=dict(x=2976, z=H - 612, r=54, bulge=.33, pupil=.45, iris=(.62, .27, .14), iris2=(.3, .1, .05), ring=(.85, .6, .3), lid=(.07, .05, .035)))
