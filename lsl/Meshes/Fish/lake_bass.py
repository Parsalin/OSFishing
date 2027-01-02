"""The lake's largemouth: the same bass, older, heavier and darker green."""
from fishkit import *
import bass
def tint(c, X, V):
    g = c.mean(2)[..., None]; back = (1 - sstep(.10, .42, V))[..., None]; k = .62 + .38 * (1 - back); o = c * np.array([.90, .96, .80]) * k + .02 * back * np.array([.6, 1, .6]); n = noise2(X.shape, 60, 7, 3)
    band = (np.exp(-((V - .47 - .012 * n) / .05) ** 2) * sstep(.1, .9, n + .8) * (1 - sstep(2200, 2350, X)))[..., None] * .55; return np.clip(o * (1 - band) + np.array([.05, .07, .035]) * band, 0, 1)
def make(ref): f = bass.make(ref, "lake_lm_bass", .68, 1.14, tint); f.style = "trout"; f.jaw_open = 22; return f
