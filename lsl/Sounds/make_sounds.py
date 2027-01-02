"""Make the FishingHUD (13) and PrepTable (3) sounds as upload-ready WAVs (mono, 16-bit, 44.1 kHz).

    python make_sounds.py              all of them, then check every file
    python make_sounds.py reel_loop    just the named ones

Plain Python, no packages. Same seed = same file. To replace a sound with a
real recording, keep the file name and take it out of SOUNDS here, or the next
full run overwrites it.
"""
import math, os, random, struct, sys, wave

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
TAU = 2 * math.pi


# ── Building blocks ─────────────────────────────────────────
def silence(sec):
    return [0.0] * int(sec * SR)

def noise(sec, rng):
    return [rng.uniform(-1, 1) for _ in range(int(sec * SR))]

def bandpass(x, freq, q, loop=False):
    """State-variable band-pass; freq is a number or a function of seconds.
    loop: run over the clip twice and keep the second pass, so the filter is
    already settled at the start and the end meets it."""
    out, lo, bp, k = [], 0.0, 0.0, 1.0 / q
    fixed = None if callable(freq) else math.tan(math.pi * freq / SR)
    for _pass in range(2 if loop else 1):
        out = []
        for i, v in enumerate(x):
            g = fixed if fixed is not None else math.tan(math.pi * min(freq(i / SR), 18000) / SR)
            hp = (v - (k + g) * bp - lo) / (1 + g * (g + k))
            b = g * hp + bp
            bp = g * hp + b
            l = g * b + lo
            lo = g * b + l
            out.append(b * k)
    return out

def shape(x, env):
    return [v * env(i / SR) for i, v in enumerate(x)]

def mix(dst, src, at=0.0, gain=1.0, wrap=False):
    n, o = len(dst), int(at * SR)
    for i, v in enumerate(src):
        j = o + i
        if wrap: dst[j % n] += v * gain
        elif 0 <= j < n: dst[j] += v * gain
    return dst

def hump(peak, rise, fall):
    """Envelope: swells to 1 at `peak` seconds, then dies away."""
    return lambda t: math.exp(-((t - peak) / (rise if t < peak else fall)) ** 2)

def decay(tau, attack=0.002):
    return lambda t: min(1.0, t / attack) * math.exp(-t / tau)

def ring(partials, sec):
    """Struck object: partials = [(Hz, gain, decay seconds)]."""
    out = silence(sec)
    for f, g, tau in partials:
        for i in range(len(out)):
            t = i / SR
            out[i] += g * math.sin(TAU * f * t) * math.exp(-t / tau) * min(1.0, t / 0.0004)
    return out

def bubble(f, tau, rise):
    """One air bubble in water: a short tone that slides up as it surfaces."""
    out, ph = silence(tau * 6), 0.0
    for i in range(len(out)):
        t = i / SR
        ph += TAU * f * (1 + rise * t / tau) / SR
        out[i] = math.sin(ph) * math.exp(-t / tau) * min(1.0, t / 0.001)
    return out

def bubbles(dst, rng, count, start, spread, lo, hi, gain):
    for _ in range(count):
        f = lo * (hi / lo) ** rng.random()
        mix(dst, bubble(f, 0.004 + 9.0 / f, rng.uniform(0.02, 0.12)),
            start + rng.expovariate(1 / spread), gain * rng.uniform(0.3, 1) * (lo / f) ** 0.4)

def click(rng, freqs, gain=1.0, sec=0.03):
    """A small hard tick: a grain of noise plus a few quick resonances."""
    out = ring([(f * rng.uniform(0.985, 1.015), 0.5, 0.0035) for f in freqs], sec)
    mix(out, shape(noise(0.006, rng), decay(0.0009, 0.0002)), 0, 0.8)
    return [v * gain for v in out]


# ── The sounds ──────────────────────────────────────────────
def cast_charge_loop(rng):
    """Rod loading up: a low breathing whoosh with a faint creak."""
    sec = 1.0                                            # = LOOP_LEN in the HUD
    out = silence(sec)
    air = bandpass(noise(sec, rng), 420, 1.2, loop=True)
    hiss = bandpass(noise(sec, rng), 1500, 1.5, loop=True)
    for i in range(len(out)):
        t = i / SR
        throb = 0.6 + 0.4 * math.sin(TAU * 3 * t)       # whole cycles in 1 s
        out[i] = air[i] * throb + 0.35 * hiss[i] * throb ** 2 + 0.06 * math.sin(TAU * 110 * t) * throb
    for k in range(7):
        mix(out, click(rng, (620, 1350), 0.10), (k + rng.uniform(-.25, .25)) * sec / 7, wrap=True)
    return out

def cast_release(rng):
    """Whip of the rod, then line hissing off the spool."""
    out = silence(1.3)
    whip = bandpass(noise(0.5, rng), lambda t: 500 + 2600 * math.exp(-((t - .13) / .08) ** 2), 2.5)
    mix(out, shape(whip, hump(.13, .055, .09)), 0, 1.6)
    line = bandpass(noise(1.1, rng), lambda t: 5200 - 2600 * t, 3)
    mix(out, shape(line, lambda t: min(1, t / .06) * math.exp(-t / .33)), .16, .55)
    t, gap = .18, .012
    while t < 1.15:                                      # spool slowing down
        mix(out, click(rng, (2900, 4700), .16 * math.exp(-(t - .18) / .4)), t)
        t += gap; gap *= 1.035
    return out

def bobber_splash(rng):
    """Small float hitting the water: a light 'plip' and a few bubbles."""
    out = silence(0.9)
    mix(out, shape(bandpass(noise(.35, rng), 2600, .8), decay(.045)), 0, .55)
    mix(out, bubble(430, .045, .55), .015, 1.0)
    mix(out, bubble(690, .030, .45), .085, .5)
    bubbles(out, rng, 26, .05, .13, 700, 2600, .22)
    return out

def nibble_subtle(rng):
    """Two soft taps on the float."""
    out = silence(0.45)
    for at, f, g in ((0.0, 520, .8), (.14, 610, 1.0)):
        mix(out, bubble(f, .022, .35), at, g)
        mix(out, shape(bandpass(noise(.06, rng), 1800, 1), decay(.010)), at, .3)
    return out

def bell(f, sec, tau):
    return ring([(f, 1, tau), (f * 2.0, .35, tau * .6), (f * 3.01, .16, tau * .35), (f * 5.4, .07, tau * .15)], sec)

def bite_alert(rng):
    """Rod-tip bell rung twice, over a plunge. Has to be noticed."""
    out = silence(1.2)
    mix(out, bubble(240, .06, .5), 0, .8)
    mix(out, shape(bandpass(noise(.3, rng), 1500, .8), decay(.05)), 0, .5)
    for at in (.05, .16, .27, .55, .66, .77):
        mix(out, bell(1568, .4, .10), at, .55)
        mix(out, bell(2093, .4, .08), at + .055, .45)
    return out

def bite_miss(rng):
    """Two falling notes and a slack plop: it got away."""
    out = silence(1.0)
    for at, f0, f1, sec in ((0, 392, 370, .24), (.24, 311, 233, .55)):
        ph, note = 0.0, silence(sec)
        for i in range(len(note)):
            u = i / len(note)
            ph += TAU * (f0 + (f1 - f0) * u) / SR
            env = min(1, u * sec / .015) * (1 - u) ** 1.3
            note[i] = env * (math.sin(ph) + .3 * math.sin(2 * ph) + .15 * math.sin(3 * ph))
        mix(out, note, at, .7)
    mix(out, bubble(300, .04, .3), .62, .45)
    return out

def hook_set(rng):
    """Sharp yank: line zips tight, then a solid thunk."""
    out = silence(0.55)
    zip_ = bandpass(noise(.14, rng), lambda t: 900 + 30000 * t, 4)
    mix(out, shape(zip_, lambda t: (t / .12) ** 1.5 if t < .12 else math.exp(-(t - .12) / .005)), 0, 1.2)
    mix(out, ring([(105, 1, .07), (172, .6, .05), (410, .35, .03), (930, .2, .015)], .4), .12, 1.0)
    mix(out, click(rng, (1900, 3300), .7), .12)
    return out

def reel_loop(rng):
    """Steady cranking: 20 ratchet clicks a second over gear whirr."""
    sec, clicks = 1.0, 20                                # sec = LOOP_LEN in the HUD
    out = silence(sec)
    gears = bandpass(noise(sec, rng), 1150, 2.5, loop=True)
    fine = bandpass(noise(sec, rng), 3600, 3, loop=True)
    for i in range(len(out)):
        turn = .7 + .3 * math.sin(TAU * 2 * i / SR)      # two handle turns a second
        mesh = .6 + .4 * math.sin(TAU * 60 * i / SR)
        out[i] = (.24 * gears[i] + .12 * fine[i]) * turn * mesh
    for k in range(clicks):
        turn = .75 + .25 * math.sin(TAU * 2 * k * sec / clicks)
        alt = (1750, 2900, 5100) if k % 2 else (1600, 2700, 4700)
        mix(out, click(rng, alt, .75 * turn * rng.uniform(.85, 1)),
            k * sec / clicks + rng.uniform(0, .0025), wrap=True)
    return out

def fish_run_swoosh(rng):
    """Fish surging off under water, with a wake behind it."""
    out = silence(1.1)
    low = bandpass(noise(1.1, rng), lambda t: 240 + 750 * math.exp(-((t - .32) / .17) ** 2), 1.4)
    mix(out, shape(low, hump(.32, .15, .26)), 0, 1.5)
    wake = bandpass(noise(1.1, rng), lambda t: 1700 + 900 * math.exp(-((t - .36) / .2) ** 2), 1.0)
    mix(out, shape(wake, hump(.38, .13, .24)), 0, .4)
    bubbles(out, rng, 34, .25, .16, 380, 1500, .16)
    return out

def fish_jump_splash(rng):
    """Big thrash: heavy slap, spray, and water falling back."""
    out = silence(1.8)
    mix(out, ring([(82, 1, .09), (135, .7, .07), (225, .4, .04)], .5), 0, .75)
    mix(out, shape(bandpass(noise(1.0, rng), lambda t: 700 + 1100 * math.exp(-t / .2), .7), decay(.17, .004)), 0, 1.3)
    mix(out, shape(bandpass(noise(1.5, rng), 4300, .8), lambda t: min(1, t / .05) * math.exp(-t / .30)), .03, .5)
    mix(out, shape(bandpass(noise(.6, rng), 1300, .8), decay(.10, .01)), .42, .6)   # falls back in
    bubbles(out, rng, 90, .06, .30, 320, 3200, .20)
    return out

def line_strain(rng):
    """Line and rod creaking near breaking point: stick-slip, rising."""
    out = silence(1.1)
    t = .01
    while t < .95:
        u = t / .95
        g = math.sin(math.pi * min(1, u * 1.05)) ** .6
        f = 560 + 520 * u
        mix(out, ring([(f, .6, .010), (f * 2.3, .4, .006), (f * 4.1, .2, .003)], .05), t, g * rng.uniform(.6, 1))
        t += (1 / (55 + 95 * u)) * rng.uniform(.8, 1.2)
    ph = 0.0
    for i in range(len(out)):                            # taut line singing
        s = i / SR
        ph += TAU * (880 + 260 * s / 1.1 + 9 * math.sin(TAU * 6 * s)) / SR
        out[i] += .16 * math.sin(ph) * math.sin(math.pi * s / 1.1) ** 2
    return out

def line_snap(rng):
    """Crack, a twang, and the loose end whipping past."""
    out = silence(0.8)
    mix(out, shape(noise(.05, rng), decay(.004, .0002)), 0, 1.0)
    mix(out, click(rng, (2300, 3900, 6100), .8), .001)
    ph, twang = 0.0, silence(.5)
    for i in range(len(twang)):
        s = i / SR
        ph += TAU * (240 + 420 * math.exp(-s / .05)) / SR
        twang[i] = math.exp(-s / .09) * (math.sin(ph) + .5 * math.sin(2 * ph) + .3 * math.sin(3 * ph))
    mix(out, twang, .004, .45)
    whip = bandpass(noise(.45, rng), lambda t: 900 + 3600 * math.exp(-t / .12), 2.5)
    mix(out, shape(whip, hump(.10, .05, .10)), .04, .8)
    return out

def catch_success(rng):
    """Bright rising chime over a little splash."""
    out = silence(1.9)
    mix(out, shape(bandpass(noise(.4, rng), 2200, .8), decay(.07)), 0, .3)
    for at, f, g in ((0, 523.25, .6), (.11, 659.25, .6), (.22, 783.99, .65), (.36, 1046.5, .9)):
        mix(out, bell(f, 1.5, .30 if f < 1000 else .42), at, g)
    mix(out, bell(1318.5, 1.4, .35), .37, .35)
    return out

def knife_chop(rng):
    """Two chops on a wooden board, on the strikes of prep_chop.anim."""
    out = silence(1.1)
    for at, g in ((.30, 1.0), (.80, .88)):
        mix(out, shape(bandpass(noise(.10, rng), 2600, .8), decay(.012, .001)), at - .022, .55 * g)   # through the fish
        wet = rng.uniform(.97, 1.03)
        mix(out, ring([(148 * wet, 1, .055), (262 * wet, .6, .035), (545 * wet, .4, .018), (1180 * wet, .2, .008)], .3), at, .8 * g)
        mix(out, click(rng, (1900, 3300, 5200), .45 * g), at)
    return out

def craft_success(rng):
    """It worked: a quick two-note chime with a sparkle on top."""
    out = silence(1.3)
    for at, f, g in ((0, 659.25, .6), (.12, 987.77, .85), (.24, 1975.5, .22), (.31, 2637.0, .16)):
        mix(out, bell(f, 1.0, .26 if f < 1500 else .16), at, g)
    return out

def craft_fail(rng):
    """Mush: a wet splat and a sagging gurgle."""
    out = silence(1.1)
    mix(out, shape(bandpass(noise(.35, rng), lambda t: 420 + 1300 * math.exp(-t / .05), 1.1), decay(.07, .004)), 0, 1.4)
    mix(out, ring([(92, 1, .06), (150, .5, .04)], .3), 0, .6)
    ph = 0.0
    for i in range(int(.55 * SR)):                       # two notes sinking
        s = i / SR
        f = (233 if s < .24 else 175) * (1 - .10 * (s % .24) / .24)
        ph += TAU * f / SR
        env = math.sin(math.pi * min(1, (s % .24 if s < .24 else s - .24) / (.24 if s < .24 else .31)))
        out[int(.16 * SR) + i] += .42 * env * (math.sin(ph) + .4 * math.sin(2 * ph) + .2 * math.sin(3 * ph))
    bubbles(out, rng, 16, .10, .16, 260, 900, .30)
    return out


# Soft compression for sounds that are all spike and no body (higher = fuller)
DRIVE = {"reel_loop": 2.5, "fish_jump_splash": 3.0, "cast_release": 2.5, "line_snap": 2.5}

# name: (function, peak level, loops?)   levels suit the HUD's own volumes
def soil_scoop(rng):
    """A trowel into loose earth: a soft push, grit sliding off the blade, crumbs falling."""
    out = silence(1.15)
    mix(out, shape(bandpass(noise(0.5, rng), lambda t: 420 + 500 * t, 0.8), hump(0.13, 0.05, 0.12)), 0.02, 0.9)
    mix(out, shape(bandpass(noise(0.3, rng), 150, 1.1), hump(0.06, 0.02, 0.07)), 0.08, 1.3)
    mix(out, shape(bandpass(noise(0.6, rng), lambda t: 1500 - 900 * t, 0.7), hump(0.2, 0.09, 0.16)), 0.3, 0.38)
    for _ in range(46):                                   # crumbs
        at = 0.45 + abs(rng.gauss(0, 0.2))
        mix(out, shape(bandpass(noise(0.03, rng), rng.uniform(700, 2600), 2.5), decay(rng.uniform(0.003, 0.009))), at, rng.uniform(0.08, 0.4) * max(0.15, 1.1 - at))
    return out

def soil_worm(rng):
    """Something small and damp comes loose: a little pop and one soft wooden note."""
    out = silence(0.6)
    mix(out, bubble(330, 0.03, 0.5), 0.02, 0.8)
    mix(out, ring([(523, 0.5, 0.12), (1046, 0.14, 0.06), (1570, 0.05, 0.03)], 0.5), 0.09, 0.7)
    return out

def soil_find(rng):
    """A better find: three soft notes going up, with a light shimmer."""
    out = silence(1.5)
    for k, f in enumerate((523.25, 659.25, 783.99)):
        mix(out, ring([(f, 0.6, 0.34), (f * 2.0, 0.16, 0.18), (f * 3.01, 0.05, 0.08)], 1.1), 0.03 + 0.13 * k, 0.8)
    mix(out, shape(bandpass(noise(0.7, rng), 6200, 3.0), hump(0.22, 0.12, 0.2)), 0.3, 0.10)
    return out


def water_dip(rng):
    """A net slips into shallow water, is drawn along, and comes up dripping."""
    out = silence(2.9)
    mix(out, shape(bandpass(noise(.4, rng), 1100, .8), hump(.07, .03, .09)), 0, .5)
    mix(out, bubble(310, .05, .5), .05, .7)
    bubbles(out, rng, 16, .08, .12, 500, 1700, .24)
    swirl = lambda t: 430 + 170 * math.sin(3.1 * t) + 90 * math.sin(7.7 * t)
    mix(out, shape(bandpass(noise(1.5, rng), swirl, .9), hump(.7, .36, .42)), .25, .55)        # drawn along
    bubbles(out, rng, 22, .35, .5, 420, 1500, .13)
    mix(out, shape(bandpass(noise(.7, rng), 1900, .7), hump(.12, .06, .2)), 1.65, .34)            # water runs out
    for _ in range(17):                                                                           # drips, fewer and fewer
        mix(out, bubble(rng.uniform(850, 2100), rng.uniform(.010, .02), rng.uniform(.25, .6)), 1.85 + abs(rng.gauss(0, .38)), rng.uniform(.10, .34))
    return out

def water_fish(rng):
    """A few tiny fish flip about in a wet net, and one soft note."""
    out = silence(1.1)
    at = .02
    for k in range(11):
        mix(out, shape(bandpass(noise(.05, rng), rng.uniform(900, 2300), 1.3), decay(rng.uniform(.006, .014), .001)), at, rng.uniform(.35, .8) * (1 - k / 15))
        at += rng.uniform(.03, .085)
    bubbles(out, rng, 9, .05, .2, 700, 2000, .2)
    mix(out, ring([(587.3, .5, .15), (1174.7, .13, .07)], .6), .16, .55)
    return out

def water_glass(rng):
    """River glass: two small clear clinks, then soft notes going up."""
    out = silence(1.7)
    for t, f, g in ((.0, 2350, .30), (.11, 2790, .22)):
        mix(out, ring([(f, .6, .07), (f * 1.52, .3, .05), (f * 2.31, .14, .03)], .4), t, g)
    for k, f in enumerate((587.33, 739.99, 880.0)):
        mix(out, ring([(f, .6, .36), (f * 2, .15, .19), (f * 3.01, .05, .08)], 1.2), .24 + .13 * k, .75)
    mix(out, shape(bandpass(noise(.7, rng), 6400, 3.0), hump(.22, .12, .2)), .5, .08)
    return out


def chirps(dst, at, f, gain, count=4):
    """One cricket chirp: a few quick pulses of one high, clear note."""
    for k in range(count):
        n = ring([(f, .6, 1), (f * 2.01, .05, 1)], .03)
        mix(dst, shape(n, lambda t: math.sin(math.pi * min(1, t / .028)) ** 2), at + .036 * k, gain * (.55 + .45 * (k + 1) / count))

def cricket_song(rng):
    """A cricket by itself under a log: calm chirps, the last ones softer."""
    out = silence(4.6)
    for k, g in enumerate((.5, .8, 1, 1, .95, 1, .6, .35)):
        chirps(out, .05 + .53 * k + rng.uniform(-.012, .012), 4350 + rng.uniform(-25, 25), g)
    return out

def leaf_rustle(rng):
    """Two hands creep through dry leaves, stop, then close with a soft pat."""
    out = silence(2.2)
    for c, w, n in ((.3, .16, 26), (.85, .15, 24), (1.66, .07, 22)):
        mix(out, shape(bandpass(noise(.9, rng), lambda t: 1700 + 500 * math.sin(9 * t), .7), hump(.4, w, w)), c - .4, .16)
        for _ in range(n):                                # leaves: tiny dry crackles
            mix(out, shape(bandpass(noise(.03, rng), rng.uniform(1500, 5200), 1.6), decay(rng.uniform(.002, .008), .0005)), max(0, rng.gauss(c, w)), rng.uniform(.1, .6))
    mix(out, shape(bandpass(noise(.2, rng), 260, 1.0), hump(.05, .015, .05)), 1.67, .9)
    return out

def cricket_caught(rng):
    """Something light flutters inside closed hands, and one soft note."""
    out = silence(1.1)
    for a, n in ((.03, 7), (.36, 5)):
        for k in range(n):
            mix(out, shape(bandpass(noise(.03, rng), rng.uniform(600, 1300), 1.4), decay(.006, .001)), a + k * .026, rng.uniform(.4, .8))
    mix(out, ring([(554.4, .5, .15), (1108.7, .13, .07)], .6), .13, .55)
    return out

def leaf_find(rng):
    """Something good between the leaves: a crackle, then soft notes going up."""
    out = silence(1.6)
    for _ in range(14):
        mix(out, shape(bandpass(noise(.03, rng), rng.uniform(1500, 4800), 1.6), decay(rng.uniform(.002, .007), .0005)), rng.uniform(0, .22), rng.uniform(.1, .35))
    for k, f in enumerate((493.9, 659.3, 740.0)):
        mix(out, ring([(f, .6, .34), (f * 2, .16, .18), (f * 3.01, .05, .08)], 1.1), .2 + .13 * k, .8)
    return out


def whirr(dst, rng, at, sec, gain):
    """A grasshopper takes off: a dry flick, then paper wings."""
    mix(dst, shape(bandpass(noise(.03, rng), 3400, 1.4), decay(.005, .0004)), at, gain * 1.3)
    w = bandpass(noise(sec, rng), 2300, 1.5); f = rng.uniform(40, 50)
    mix(dst, [v * max(0, math.sin(TAU * f * i / SR)) ** 2 * math.sin(math.pi * min(1, i / SR / sec)) ** .7 for i, v in enumerate(w)], at + .02, gain)
    mix(dst, shape(bandpass(noise(.05, rng), 1300, 1.0), decay(.009, .001)), at + sec + .03, gain * .5)     # down in the grass

def hopper_leap(rng):
    """Two or three grasshoppers about in the grass, at their own pace."""
    out = silence(3.6)
    for at, sec, g in ((.05, .5, .8), (1.25, .38, .5), (2.1, .75, 1)): whirr(out, rng, at, sec, g)
    return out

def hat_flop(rng):
    """A straw hat comes down flat on dry grass: a breath of air, a soft clap, a crackle of straw."""
    out = silence(1.1)
    mix(out, shape(bandpass(noise(.3, rng), lambda t: 500 + 900 * t, .8), hump(.13, .06, .03)), 0, .35)
    mix(out, shape(bandpass(noise(.3, rng), 210, .9), hump(.02, .01, .07)), .13, 1.5)
    mix(out, shape(bandpass(noise(.2, rng), 1100, .7), hump(.01, .006, .04)), .135, .7)
    for _ in range(40):
        mix(out, shape(bandpass(noise(.02, rng), rng.uniform(1800, 5200), 1.8), decay(rng.uniform(.0015, .005), .0004)), .14 + rng.expovariate(7), rng.uniform(.06, .35))
    return out

def hopper_caught(rng):
    """Something drums against the inside of a straw hat, and one soft note."""
    out = silence(1.2)
    for a, n, d in ((.02, 6, .035), (.38, 4, .045)):
        for k in range(n):
            mix(out, shape(bandpass(noise(.05, rng), rng.uniform(380, 720), 2.2), decay(.010, .001)), a + k * d, rng.uniform(.5, .9))
            mix(out, shape(bandpass(noise(.02, rng), 3000, 1.5), decay(.003, .0004)), a + k * d, .18)
    mix(out, ring([(622.3, .5, .15), (1244.5, .13, .07)], .6), .15, .55)
    return out

def meadow_find(rng):
    """Something good in the grass: a rustle, then soft notes going up."""
    out = silence(1.6)
    mix(out, shape(bandpass(noise(.35, rng), 2600, .8), hump(.1, .05, .09)), 0, .22)
    for k, f in enumerate((554.4, 698.5, 830.6)):
        mix(out, ring([(f, .6, .34), (f * 2, .16, .18), (f * 3.01, .05, .08)], 1.1), .18 + .13 * k, .8)
    return out

def lamp_click(rng):
    """A brass sleeve slides over a lamp's glass and catches."""
    out = silence(.55)
    mix(out, shape(bandpass(noise(.12, rng), lambda t: 2400 + 9000 * t, 3), hump(.07, .04, .02)), 0, .30)
    mix(out, ring([(2830, .5, .030), (4410, .35, .055), (6270, .2, .040), (1190, .4, .018)], .4), .095, .9)
    mix(out, ring([(3120, .3, .020), (5030, .2, .030)], .2), .135, .5)
    return out

def grub_glow(rng):
    """A soft shimmer: three high notes that swell one after another."""
    out = silence(2.0)
    for at, f, g in ((0, 784.0, .7), (.14, 1046.5, .6), (.30, 1396.9, .45)):
        n = int(1.5 * SR); v = rng.uniform(4.5, 5.5)
        mix(out, [(math.sin(TAU * f * i / SR + .25 * math.sin(TAU * v * i / SR)) + .22 * math.sin(TAU * f * 2.01 * i / SR)) * min(1, (i / SR / .13)) ** 1.5 * math.exp(-i / SR / .38) for i in range(n)], at, g)
    return out

def pebble_shift(rng):
    """A hand among small stones: a few dull knocks and a trickle of grit."""
    out = silence(1.0)
    for at, f, g in ((.03, 820, 1), (.16, 1240, .7), (.24, 690, .8), (.42, 1010, .45)):
        mix(out, ring([(f, .5, .012), (f * 2.3, .3, .008), (f * 3.7, .15, .005)], .1), at, g)
        mix(out, shape(bandpass(noise(.05, rng), f * 1.6, 1.5), decay(.010, .0006)), at, g * .7)
    for _ in range(45):
        mix(out, shape(bandpass(noise(.015, rng), rng.uniform(2200, 6000), 2.5), decay(rng.uniform(.001, .003), .0003)), .05 + rng.expovariate(4.5), rng.uniform(.05, .22))
    return out

def grub_find(rng):
    """A lump of clay comes loose: a soft thud, then two low warm notes."""
    out = silence(1.3)
    mix(out, shape(bandpass(noise(.2, rng), 170, 1.1), hump(.015, .008, .05)), 0, 1.3)
    for k, f in enumerate((392.0, 523.3)):
        mix(out, ring([(f, .6, .30), (f * 2, .18, .16), (f * 3.01, .05, .07)], 1.0), .16 + .15 * k, .7)
    return out

# ── Corn ────────────────────────────────────────────────────
def husk_tear(rng):
    """One strip of husk pulled down: a dry rip that gathers speed, and a last snap."""
    out = silence(.95)
    for i in range(210):                                  # fibres letting go, closer and closer together
        u = (i / 210) ** .72
        mix(out, shape(bandpass(noise(.03, rng), rng.uniform(1300, 2600) + 2400 * u, 1.2), decay(rng.uniform(.002, .006), .0004)), .03 + .66 * u + rng.gauss(0, .008), rng.uniform(.15, .75) * (.45 + .55 * u))
    mix(out, shape(bandpass(noise(.8, rng), lambda t: 1500 + 2600 * t, .8), hump(.45, .30, .16)), .0, .30)
    mix(out, shape(bandpass(noise(.08, rng), 1100, 1.1), decay(.014, .0006)), .71, 1.1)
    return out

def corn_kernels(rng):
    """A thumb rubs the kernels loose and they patter into a wooden bucket, then one soft note."""
    out = silence(1.5)
    for _ in range(64):
        at = .05 + .85 * rng.random() ** .8; f = rng.uniform(420, 900)
        mix(out, ring([(f, .5, .018), (f * 2.4, .25, .010), (f * 4.1, .1, .005)], .09), at, rng.uniform(.15, .6))
        mix(out, shape(bandpass(noise(.02, rng), rng.uniform(1800, 3600), 2), decay(.003, .0004)), at, rng.uniform(.1, .35))
    mix(out, ring([(523.3, .5, .30), (1046.5, .15, .16)], .8), .62, .42)
    return out

def corn_drop(rng):
    """An ear dropped back on the others in the bucket."""
    out = silence(.55)
    for at, f, g in ((.01, 165, 1), (.11, 230, .45), (.17, 190, .25)):
        mix(out, shape(bandpass(noise(.2, rng), f, 1.2), hump(.012, .006, .035)), at, 1.3 * g)
        mix(out, ring([(f * 1.9, .5, .03), (f * 3.3, .2, .018)], .2), at + .008, .5 * g)
        for _ in range(12): mix(out, shape(bandpass(noise(.02, rng), rng.uniform(1800, 4600), 1.5), decay(.003, .0005)), at + abs(rng.gauss(.01, .02)), .22 * g)
    return out

def corn_find(rng):
    """Something small picked up off the boards, and two light notes."""
    out = silence(1.3)
    for at in (0, .05): mix(out, shape(bandpass(noise(.05, rng), 620, 1.5), decay(.012, .0006)), at, .8)
    for k, f in enumerate((587.3, 880.0)):
        mix(out, ring([(f, .6, .28), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.0), .14 + .13 * k, .6)
    return out

def corn_munch(rng):
    """Three crunchy bites along the cob."""
    out = silence(1.5)
    for at in (.04, .50, .94):
        mix(out, shape(bandpass(noise(.3, rng), 780, .9), hump(.05, .03, .06)), at, .45)
        for _ in range(26):
            a = at + abs(rng.gauss(.03, .05)); mix(out, shape(bandpass(noise(.03, rng), rng.uniform(700, 3300), 1.6), decay(rng.uniform(.003, .009), .0005)), a, rng.uniform(.25, .9))
        mix(out, shape(bandpass(noise(.15, rng), 240, 1.1), hump(.03, .012, .04)), at, .7)
    return out


# ── Bread dough ─────────────────────────────────────────────
def dough_fold(rng):
    """Dough folded over and pressed down on a board: a soft stretch, a deep thump, a little sticky squish."""
    out = silence(.9)
    mix(out, shape(bandpass(noise(.35, rng), lambda t: 420 + 500 * t, 1.1), hump(.16, .08, .05)), 0, .35)
    mix(out, shape(bandpass(noise(.3, rng), 110, 1.0), hump(.02, .012, .07)), .28, 2.2)
    mix(out, ring([(92, .8, .05), (171, .25, .03)], .25), .29, .8)
    for _ in range(16): mix(out, shape(bandpass(noise(.05, rng), rng.uniform(480, 1500), 5), hump(.008, .004, .012)), .30 + abs(rng.gauss(.05, .08)), rng.uniform(.15, .45))
    return out

def flour_puff(rng):
    """A pinch of flour shaken out over the board."""
    out = silence(.9)
    for at, g in ((.02, .7), (.19, 1.0), (.36, .8)): mix(out, shape(bandpass(noise(.3, rng), rng.uniform(2600, 3600), .7), hump(.07, .035, .07)), at, .5 * g)
    for _ in range(60): mix(out, shape(bandpass(noise(.01, rng), rng.uniform(3000, 7000), 2), decay(.002, .0003)), .05 + .6 * rng.random(), rng.uniform(.03, .14))
    return out

def dough_splash(rng):
    """A few drops of water flicked from the fingers."""
    out = silence(.8)
    for at in (.03, .12, .17, .29, .36):
        f = rng.uniform(600, 1100); n = int(.07 * SR); ph = 0.0; d = []
        for i in range(n):
            t = i / SR; ph += 2 * math.pi * f * (1 + 9 * t) / SR; d.append(math.sin(ph) * math.exp(-t / .016) * min(1, t / .001))
        mix(out, d, at, rng.uniform(.3, .6)); mix(out, shape(bandpass(noise(.05, rng), 2400, 1.5), decay(.008, .0005)), at, .3)
    return out

def dough_pat(rng):
    """Little balls patted into shape, and two warm notes: that will do."""
    out = silence(1.9)
    for at, g in ((0, .8), (.17, 1), (.34, .9), (.55, .8), (.70, 1)):
        mix(out, shape(bandpass(noise(.15, rng), rng.uniform(210, 290), 1.3), hump(.010, .005, .028)), at, 1.5 * g); mix(out, shape(bandpass(noise(.04, rng), 900, 1.2), decay(.008, .0008)), at, .25 * g)
    for k, f in enumerate((392.0, 493.9)): mix(out, ring([(f, .6, .32), (f * 2, .15, .16), (f * 3.01, .04, .07)], 1.0), .86 + .15 * k, .5)
    return out

def picnic_find(rng):
    """Something picked up off a cloth, and two light notes."""
    out = silence(1.4)
    mix(out, shape(bandpass(noise(.3, rng), 1700, .8), hump(.10, .05, .06)), 0, .35)
    for k, f in enumerate((659.3, 880.0)): mix(out, ring([(f, .6, .28), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.0), .24 + .13 * k, .6)
    return out

def roll_bite(rng):
    """A bite out of a crusty roll: the crust gives way, and a soft chew."""
    out = silence(1.1)
    for _ in range(46):
        a = .02 + abs(rng.gauss(.03, .05)); mix(out, shape(bandpass(noise(.03, rng), rng.uniform(1100, 4200), 1.5), decay(rng.uniform(.002, .007), .0004)), a, rng.uniform(.2, .8))
    for at, g in ((.06, .8), (.42, .35), (.70, .28)): mix(out, shape(bandpass(noise(.2, rng), 300, .9), hump(.04, .018, .05)), at, g)
    return out


# ── Shrimp trap ─────────────────────────────────────────────
def rope_creak(rng):
    """A wet rope taking the strain: a few dry grunts of fibre, close together."""
    out = silence(1.0)
    for i in range(13):
        at = .03 + i * .045 + rng.uniform(-.008, .008); g = math.sin(math.pi * (i + 1) / 14)
        mix(out, shape(bandpass(noise(.05, rng), 330 + 26 * i + rng.uniform(-25, 25), 9), decay(.011, .001)), at, 1.5 * g)
        mix(out, shape(bandpass(noise(.03, rng), 1500 + 60 * i, 4), decay(.005, .0005)), at, .25 * g)
    return out

def trap_splash(rng):
    """Something big and hollow goes through the surface, and water runs off it."""
    out = silence(2.4)
    mix(out, shape(bandpass(noise(1.0, rng), lambda t: 700 + 500 * math.exp(-t * 4), .7), hump(.10, .05, .22)), 0, 1.5)
    mix(out, shape(bandpass(noise(.5, rng), 190, 1.0), hump(.07, .03, .10)), .02, 1.6)
    mix(out, shape(bandpass(noise(2.0, rng), 3000, .6), hump(.25, .12, .55)), .1, .34)
    for _ in range(46): mix(out, bubble(rng.uniform(450, 1500), rng.uniform(.008, .022), rng.uniform(.1, .5)), .15 + 1.9 * rng.random() ** 1.5, rng.uniform(.06, .24))
    return out

def shrimp_flick(rng):
    """Shrimp kicking about in a wire trap: wet little slaps and a tick of wire, and two warm notes."""
    out = silence(1.9)
    for at in (.02, .07, .11, .30, .34, .39, .43, .66, .70):
        g = rng.uniform(.5, 1); mix(out, shape(bandpass(noise(.06, rng), rng.uniform(900, 1700), 1.6), decay(.009, .0006)), at, 1.2 * g)
        mix(out, ring([(rng.uniform(2300, 3100), .12, .03), (rng.uniform(4100, 5200), .05, .02)], .12), at + .004, g)
    for k, f in enumerate((440.0, 554.4)): mix(out, ring([(f, .6, .32), (f * 2, .15, .16), (f * 3.01, .04, .07)], 1.0), .84 + .15 * k, .5)
    return out

def shell_find(rng):
    """Something hard turned over in wet sand, and three light notes."""
    out = silence(1.6)
    for at, f in ((.03, 1250), (.15, 1480)): mix(out, ring([(f, .5, .018), (f * 2.3, .25, .01)], .1), at, .7); mix(out, shape(bandpass(noise(.1, rng), 2100, 1), decay(.02, .002)), at, .3)
    for k, f in enumerate((587.3, 740.0, 880.0)): mix(out, ring([(f, .6, .28), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.0), .30 + .12 * k, .55)
    return out

def shell_sea(rng):
    """The sea in a shell: three slow breaths of hollow surf."""
    n = 5.4; out = silence(n); src = noise(n, rng)
    swell = lambda t: (.22 + sum(math.exp(-((t - p) / (.55 if t < p else .85)) ** 2) for p in (1.0, 2.8, 4.3))) * min(1, t / .5) * min(1, (n - t) / .7)
    mix(out, shape(bandpass(src, lambda t: 480 + 130 * math.sin(t * 1.9), 1.3), swell), 0, 1.0)
    mix(out, shape(bandpass(src, 1150, 2.2), swell), 0, .45); mix(out, shape(bandpass(src, 240, 1.2), swell), 0, .7)
    return out


# ── Leech bog ───────────────────────────────────────────────
def bog_dip(rng):
    """A foot goes slowly into thick, dark water."""
    out = silence(1.8)
    mix(out, shape(bandpass(noise(1.1, rng), lambda t: 480 + 260 * math.exp(-t * 3), .8), hump(.28, .15, .25)), 0, 1.0)
    for _ in range(16): mix(out, bubble(rng.uniform(190, 520), rng.uniform(.015, .04), rng.uniform(.2, .7)), .2 + 1.3 * rng.random(), rng.uniform(.10, .32))
    return out

def bog_squelch(rng):
    """The mud lets go of it: a suck, a pop, and drips."""
    out = silence(1.7)
    mix(out, shape(bandpass(noise(.55, rng), lambda t: 260 + 1500 * t * t, 2.6), hump(.30, .16, .06)), 0, 1.9)
    mix(out, bubble(170, .05, 1.0), .40, 1.1); mix(out, shape(bandpass(noise(.12, rng), 700, 1.2), decay(.02, .001)), .41, .9)
    for _ in range(18): mix(out, bubble(rng.uniform(600, 1500), rng.uniform(.006, .016), rng.uniform(.1, .5)), .55 + 1.0 * rng.random() ** 1.3, rng.uniform(.05, .18))
    return out

def leech_tickle(rng):
    """Small quick flutters on the skin, and a low wobble: eep."""
    out = silence(.9)
    for i in range(11): mix(out, shape(bandpass(noise(.04, rng), 1500 + 90 * i, 5), hump(.012, .006, .009)), .03 + i * .034, .9 * math.sin(math.pi * (i + 1) / 12))
    mix(out, ring([(220.0, .5, .16), (233.1, .4, .14)], .5), .36, .5)
    return out

def leech_pluck(rng):
    """A rubbery little pop as it comes off, a plop in the jar, and two warm notes."""
    out = silence(1.9)
    mix(out, shape(bandpass(noise(.16, rng), lambda t: 500 + 5200 * t, 4), hump(.10, .05, .012)), 0, 1.3); mix(out, bubble(330, .03, 1.0), .12, 1.2)
    mix(out, bubble(520, .035, .8), .52, .7); mix(out, ring([(2140, .2, .05), (3390, .1, .03)], .2), .53, .35)
    for k, f in enumerate((392.0, 493.9)): mix(out, ring([(f, .6, .30), (f * 2, .15, .15), (f * 3.01, .04, .07)], 1.0), .80 + .15 * k, .5)
    return out

def bog_find(rng):
    """Something smooth and heavy comes up out of the mud, and three notes."""
    out = silence(1.7)
    mix(out, shape(bandpass(noise(.3, rng), 420, 1.5), hump(.10, .06, .08)), 0, 1.2); mix(out, shape(bandpass(noise(.1, rng), 160, 1.4), decay(.035, .002)), .22, 1.8)
    for k, f in enumerate((440.0, 554.4, 659.3)): mix(out, ring([(f, .6, .28), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.0), .42 + .12 * k, .55)
    return out

def jar_clink(rng):
    """Glass turned in the hand, and a slosh."""
    out = silence(1.5)
    for at, g in ((.02, 1.0), (.55, .5)): mix(out, ring([(1870, .5, .20), (2960, .3, .12), (4730, .12, .06)], .8), at, .6 * g)
    mix(out, shape(bandpass(noise(.8, rng), lambda t: 520 + 240 * math.sin(t * 9), 1.4), hump(.3, .15, .2)), .25, .6)
    for _ in range(6): mix(out, bubble(rng.uniform(420, 900), rng.uniform(.01, .02), .5), .4 + .6 * rng.random(), .2)
    return out


def wire_slide(rng):
    """A wire drawn slowly through wet clay: a tight, damp hiss that swells and lets go."""
    out = silence(1.7)
    mix(out, shape(bandpass(noise(1.5, rng), lambda t: 560 + 260 * t + 50 * math.sin(t * 23), 1.6), hump(.75, .42, .28)), 0, 1.5)
    mix(out, shape(bandpass(noise(1.5, rng), lambda t: 2300 + 500 * math.sin(t * 5), 5), hump(.7, .4, .25)), 0, .22)
    for _ in range(22): mix(out, shape(bandpass(noise(.03, rng), rng.uniform(500, 1300), 3), decay(.008, .001)), .15 + 1.2 * rng.random(), rng.uniform(.15, .5))
    mix(out, ring([(236.0, .4, .12), (471.0, .2, .08)], .4), 1.28, .28)
    return out

def clay_slap(rng):
    """A wet slab lands in the palm, a squeeze, and two warm notes."""
    out = silence(1.9)
    mix(out, shape(bandpass(noise(.2, rng), 190, .9), decay(.05, .003)), 0, 3.0); mix(out, shape(bandpass(noise(.1, rng), 950, .8), decay(.018, .001)), .004, 1.2); mix(out, ring([(88.0, .8, .06)], .3), 0, 1.0)
    mix(out, shape(bandpass(noise(.4, rng), lambda t: 420 + 500 * t, 2.4), hump(.18, .09, .1)), .36, .7)
    for k, f in enumerate((329.6, 440.0)): mix(out, ring([(f, .6, .30), (f * 2, .15, .15), (f * 3.01, .04, .07)], 1.0), .80 + .15 * k, .5)
    return out

def wire_snag(rng):
    """The wire catches on a stone: a scrape, a twang, crumbs falling."""
    out = silence(1.3)
    for i in range(7): mix(out, shape(bandpass(noise(.05, rng), 2400 + 300 * i, 7), hump(.012, .008, .012)), .02 * i, .9)
    mix(out, ring([(418.0, .5, .10), (842.0, .35, .07), (1290.0, .2, .04)], .5), .14, .7)
    for _ in range(20): mix(out, shape(bandpass(noise(.03, rng), rng.uniform(500, 1500), 2), decay(.007, .001)), .25 + .8 * rng.random() ** 1.5, rng.uniform(.15, .6))
    return out

def clay_find(rng):
    """Earth crumbles, something wriggles out, and three notes."""
    out = silence(1.7)
    for _ in range(24): mix(out, shape(bandpass(noise(.04, rng), rng.uniform(350, 1100), 1.8), decay(.011, .001)), .34 * rng.random(), rng.uniform(.3, .9))
    for i in range(5): mix(out, shape(bandpass(noise(.05, rng), 700 + 130 * (i % 2), 4), hump(.02, .01, .012)), .26 + .045 * i, .6)
    for k, f in enumerate((392.0, 523.3, 659.3)): mix(out, ring([(f, .6, .28), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.0), .44 + .12 * k, .55)
    return out

def fish_pat(rng):
    """Two soft pats on dry clay, and a proud little tune."""
    out = silence(2.0)
    for at, g in ((.02, 1.0), (.24, .75)): mix(out, shape(bandpass(noise(.09, rng), 480, 1.6), decay(.02, .001)), at, 1.5 * g); mix(out, ring([(1180, .3, .03), (1910, .15, .02)], .15), at, .5 * g)
    for at, f in ((.55, 392.0), (.71, 493.9), (.87, 587.3), (1.07, 784.0)): mix(out, ring([(f, .55, .20), (f * 2, .14, .10), (f * 3.01, .04, .05)], .8), at, .5)
    return out


def hive_hum(rng):
    """A hive that minds its own business: many low voices, swelling and sinking away."""
    sec = 6.0; out = silence(sec); V = [(f, [rng.uniform(0, TAU) for _ in range(6)], rng.uniform(.3, .8), rng.uniform(0, TAU)) for f in (112.0, 115.3, 118.9, 170.5)]
    for i in range(len(out)):
        t = i / SR; e = math.sin(math.pi * t / sec) ** .8; v = 0.0
        for f, ph, w, p in V:
            a = TAU * f * t + 1.6 * math.sin(TAU * w * t + p)
            for k in range(1, 6): v += math.sin(k * a + ph[k]) / k ** 1.35
        out[i] = v * e * (.8 + .2 * math.sin(TAU * .7 * t))
    return out

def smoke_puff(rng):
    """A long soft breath, and dry grass crackling in it."""
    out = silence(1.5)
    mix(out, shape(bandpass(noise(1.3, rng), lambda t: 760 - 260 * t, .8), hump(.34, .2, .38)), 0, 1.5)
    mix(out, shape(bandpass(noise(1.3, rng), 1900, .8), hump(.30, .16, .25)), 0, .5)
    for _ in range(26): mix(out, shape(bandpass(noise(.02, rng), rng.uniform(1800, 5200), 3), decay(.004, .0005)), .15 + .9 * rng.random(), rng.uniform(.15, .6))
    return out

def wax_snap(rng):
    """Comb breaks: a few small cracks, one clean snap, and two warm notes."""
    out = silence(1.8)
    for at, g in ((.0, .35), (.07, .45), (.12, .3), (.19, 1.4)): mix(out, shape(bandpass(noise(.05, rng), rng.uniform(1500, 2300), 1.6), decay(.006, .0004)), at, 1.6 * g); mix(out, ring([(640, .5, .018), (1130, .4, .012)], .1), at, .8 * g)
    for _ in range(12): mix(out, shape(bandpass(noise(.02, rng), rng.uniform(1600, 3800), 3), decay(.004, .0005)), .22 + .3 * rng.random(), rng.uniform(.15, .45))
    for k, f in enumerate((392.0, 523.3)): mix(out, ring([(f, .6, .30), (f * 2, .15, .15), (f * 3.01, .04, .07)], 1.0), .55 + .15 * k, .5)
    return out

def bee_sting(rng):
    """One bee has had enough: an angry buzz right past the ear, and a small bump."""
    sec = 1.3; out = silence(sec); a = b = 0.0
    for i in range(len(out)):
        t = i / SR; f = 205 + 120 * math.exp(-((t - .42) / .16) ** 2) + 9 * math.sin(TAU * 13 * t); a += TAU * f / SR; b += TAU * f * 1.013 / SR; e = hump(.42, .17, .30)(t)
        out[i] = e * sum((math.sin(k * a) + .6 * math.sin(k * b)) / k ** .95 for k in range(1, 9))
    out = mix(bandpass(out, 1100, .5), out, 0, .35); mix(out, shape(bandpass(noise(.1, rng), 260, 1), decay(.03, .002)), .44, 1.6)
    return out

def hive_find(rng):
    """Leaves parted, and three notes."""
    out = silence(1.7)
    for _ in range(20): mix(out, shape(bandpass(noise(.06, rng), rng.uniform(2200, 5600), 1.4), hump(.02, .01, .016)), .36 * rng.random(), rng.uniform(.2, .6))
    for k, f in enumerate((440.0, 554.4, 659.3)): mix(out, ring([(f, .6, .28), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.0), .44 + .12 * k, .55)
    return out

def candle_strike(rng):
    """A match: the scrape, the flare, and it settles."""
    out = silence(1.3)
    mix(out, shape(bandpass(noise(.3, rng), lambda t: 2600 + 5200 * t, 1.5), hump(.10, .06, .05)), 0, 1.1)
    mix(out, shape(bandpass(noise(1.0, rng), lambda t: 1500 - 700 * t, .7), lambda t: min(1, t / .03) * (.9 * math.exp(-t / .12) + .18 * math.exp(-t / .45))), .17, 1.5)
    for _ in range(9): mix(out, shape(bandpass(noise(.02, rng), rng.uniform(1500, 4000), 3), decay(.004, .0005)), .3 + .7 * rng.random(), rng.uniform(.1, .3))
    return out

def candle_puff(rng):
    """Lips, a short breath, and the flame is gone."""
    out = silence(1.1)
    mix(out, shape(bandpass(noise(.7, rng), lambda t: 900 - 500 * t, .9), hump(.14, .07, .15)), 0, 1.6); mix(out, shape(bandpass(noise(.3, rng), 300, .8), hump(.2, .05, .07)), 0, 1.0)
    mix(out, shape(bandpass(noise(.7, rng), 5200, 1.5), hump(.42, .1, .16)), 0, .10)
    return out


def herb_rustle(rng):
    """One leaf turned over among others: light, dry, close by."""
    out = silence(1.0)
    for _ in range(22): mix(out, shape(bandpass(noise(.09, rng), rng.uniform(1800, 6200), 1.3), hump(.03, .014, .022)), .05 + .5 * rng.random(), rng.uniform(.15, .6))
    mix(out, shape(bandpass(noise(.5, rng), lambda t: 2400 + 2200 * t, .8), hump(.20, .09, .12)), .05, .30)
    return out

def snips_cut(rng):
    """Garden snips: the blades slide, the stem gives, the spring opens them again."""
    out = silence(1.0)
    mix(out, shape(bandpass(noise(.12, rng), lambda t: 4200 + 15000 * t, 2.5), hump(.055, .028, .012)), .02, .55)
    mix(out, shape(bandpass(noise(.05, rng), 1500, 1.2), decay(.010, .0006)), .088, 1.7); mix(out, ring([(3150, .5, .05), (4720, .35, .04), (6900, .2, .025)], .3), .092, .55); mix(out, ring([(210, .6, .018)], .1), .09, .5)
    mix(out, ring([(1180, .25, .05), (1930, .18, .06), (2860, .12, .05)], .3), .30, .22); mix(out, shape(bandpass(noise(.04, rng), 2600, 2), decay(.006, .0006)), .30, .35)
    for _ in range(8): mix(out, shape(bandpass(noise(.06, rng), rng.uniform(2200, 5600), 1.3), hump(.02, .01, .018)), .36 + .3 * rng.random(), rng.uniform(.1, .35))
    return out

def herb_sweet(rng):
    """The right one: a small breath in through the nose, and two notes."""
    out = silence(1.9)
    mix(out, shape(bandpass(noise(.7, rng), lambda t: 1500 + 1100 * t, .9), hump(.34, .16, .09)), 0, .45)
    for k, f in enumerate((440.0, 659.3)): mix(out, ring([(f, .6, .34), (f * 2, .16, .16), (f * 3.01, .04, .07)], 1.2), .48 + .16 * k, .5)
    return out

def nettle_sting(rng):
    """Tss! A quick breath through the teeth."""
    out = silence(1.1)
    mix(out, shape(bandpass(noise(.6, rng), lambda t: 6800 - 1500 * t, 1.1), lambda t: min(1, t / .025) * math.exp(-t / .13)), .03, 1.3)
    mix(out, shape(bandpass(noise(.5, rng), 3600, 1.5), lambda t: min(1, t / .04) * math.exp(-t / .09)), .04, .5)
    for _ in range(10): mix(out, shape(bandpass(noise(.07, rng), rng.uniform(1800, 5200), 1.3), hump(.02, .01, .02)), .22 + .3 * rng.random(), rng.uniform(.15, .4))
    return out

def herb_find(rng):
    """Leaves pushed aside, and three notes."""
    out = silence(1.8)
    for _ in range(18): mix(out, shape(bandpass(noise(.07, rng), rng.uniform(2000, 5600), 1.4), hump(.02, .01, .018)), .38 * rng.random(), rng.uniform(.2, .55))
    for k, f in enumerate((392.0, 523.3, 659.3)): mix(out, ring([(f, .6, .30), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.1), .44 + .13 * k, .55)
    return out


def leafy(out, rng, n, a, b, lo, hi):
    for _ in range(n): mix(out, shape(bandpass(noise(.08, rng), rng.uniform(1900, 6000), 1.3), hump(.025, .012, .020)), a + (b - a) * rng.random(), rng.uniform(lo, hi))

def berry_leaves(rng):
    """A branch shaken four times, and the leaves settle."""
    out = silence(1.5)
    for k in range(5): t = .03 + .14 * k; v = (1, .9, .95, .7, .45)[k]; mix(out, shape(bandpass(noise(.2, rng), lambda u: 2600 + 1600 * u, .8), hump(.07, .035, .04)), t, .55 * v); leafy(out, rng, 12, t, t + .13, .2 * v, .55 * v)
    leafy(out, rng, 14, .75, 1.3, .05, .22)
    return out

def berry_patter(rng):
    """Berries landing in a basket: small, round, woody taps, and a roll."""
    out = silence(1.3)
    for k in range(13):
        t = .02 + .55 * rng.random() ** 1.3; f = rng.uniform(340, 620); v = rng.uniform(.45, 1)
        mix(out, ring([(f, .6 * v, .028), (f * 2.3, .22 * v, .016), (f * 4.1, .10 * v, .008)], .2), t, .8); mix(out, shape(bandpass(noise(.05, rng), rng.uniform(1300, 2600), 1.6), decay(.007, .0006)), t, .55 * v)
    for k in range(5): f = rng.uniform(420, 700); mix(out, ring([(f, .2, .015)], .1), .66 + .07 * k + .02 * rng.random(), .5 - .08 * k)
    return out

def berry_grass(rng):
    """Berries in the grass: soft thumps, and a few that roll."""
    out = silence(1.2)
    for _ in range(11): t = .02 + .5 * rng.random() ** 1.2; mix(out, ring([(rng.uniform(120, 190), .5, .022)], .12), t, rng.uniform(.35, .8)); mix(out, shape(bandpass(noise(.07, rng), rng.uniform(1500, 3600), 1.1), hump(.016, .008, .016)), t, rng.uniform(.25, .6))
    leafy(out, rng, 12, .5, .95, .05, .2)
    return out

def berry_find(rng):
    """Leaves pushed aside, and three notes, the last one the highest."""
    out = silence(1.8)
    leafy(out, rng, 16, 0, .36, .2, .5)
    for k, f in enumerate((440.0, 554.4, 740.0)): mix(out, ring([(f, .6, .30), (f * 2, .16, .14), (f * 3.01, .05, .06)], 1.1), .44 + .13 * k, .55)
    return out

def berry_pop(rng):
    """Into the mouth: a small pop, and a juicy bite or two."""
    out = silence(1.3)
    for k, (t, f) in enumerate(((.02, 520), (.05, 760))): mix(out, ring([(f, .7, .022), (f * 1.9, .2, .012)], .15), t, .8)
    for t, v in ((.36, 1), (.62, .7), (.88, .5)): mix(out, shape(bandpass(noise(.14, rng), lambda u: 900 + 2200 * u, 1.4), hump(.045, .02, .03)), t, .6 * v); mix(out, ring([(210, .4, .02)], .1), t + .03, .5 * v)
    return out

# ── Beach ───────────────────────────────────────────────────
def wave_wash(rng):
    """A small wave runs up the sand, hangs for a moment, and slides back with a hiss."""
    n = 5.2; out = silence(n); src = noise(n, rng); fine = noise(n, rng)
    mix(out, shape(bandpass(src, lambda t: 300 + 420 * math.exp(-((t - 1.3) / .8) ** 2), .7), lambda t: min(1, t / .2) * (hump(1.25, .65, .75)(t))), 0, 1.5)
    mix(out, shape(bandpass(fine, lambda t: 1500 + 1100 * min(1, t / 2), .6), lambda t: min(1, t / .2) * hump(1.5, .6, .8)(t)), 0, .5)
    mix(out, shape(bandpass(fine, lambda t: 3200 + 700 * t, .5), lambda t: hump(3.0, .7, .8)(t) * min(1, (n - t) / .5)), 0, .26)
    for _ in range(70): mix(out, bubble(rng.uniform(900, 2600), rng.uniform(.006, .014), rng.uniform(.1, .4)), 1.9 + 2.6 * rng.random() ** 1.3, rng.uniform(.02, .08))
    return out

def sand_brush(rng):
    """Fingers through wet sand, four soft strokes."""
    out = silence(1.5)
    for k in range(4):
        t = .02 + .30 * k; f = (1500, 1900, 1400, 1800)[k]
        mix(out, shape(bandpass(noise(.34, rng), lambda u, f=f: f + 1400 * u, .8), hump(.13, .06, .08)), t, .8 - .1 * k); mix(out, shape(bandpass(noise(.3, rng), 420, .9), hump(.12, .05, .07)), t, .5)
        for _ in range(16): mix(out, shape(bandpass(noise(.02, rng), rng.uniform(2800, 6000), 2), decay(.004, .0005)), t + .04 + .2 * rng.random(), rng.uniform(.1, .4))
    return out

def shell_lift(rng):
    """A shell comes free, a breath over it, and it rings thinly under a fingernail."""
    out = silence(1.7)
    mix(out, shape(bandpass(noise(.2, rng), 900, .9), hump(.06, .03, .05)), 0, .7)
    mix(out, shape(bandpass(noise(.7, rng), lambda u: 1300 + 500 * u, .6), hump(.22, .10, .16)), .28, .42)
    for t, f, v in ((.98, 2150, .8), (1.10, 2480, .55)): mix(out, ring([(f, .5 * v, .05), (f * 1.62, .28 * v, .03), (f * 2.9, .12 * v, .012)], .3), t, .7); mix(out, shape(bandpass(noise(.03, rng), 4200, 2), decay(.004, .0004)), t, .25 * v)
    return out

def sand_thud(rng):
    """Something small lands in wet sand behind you."""
    out = silence(.7)
    mix(out, ring([(118, .8, .05), (176, .3, .03)], .3), .01, .9); mix(out, shape(bandpass(noise(.2, rng), 520, .8), decay(.035, .002)), .01, 1.0)
    for _ in range(18): mix(out, shape(bandpass(noise(.02, rng), rng.uniform(2200, 5000), 2), decay(.004, .0005)), .05 + .25 * rng.random() ** 1.6, rng.uniform(.08, .3))
    return out

def beach_find(rng):
    """Wet sand, a clink, and three clear notes going up."""
    out = silence(1.9)
    mix(out, shape(bandpass(noise(.3, rng), 1700, .8), hump(.11, .05, .07)), 0, .6); mix(out, ring([(3150, .4, .03), (4900, .2, .015)], .15), .26, .5)
    for k, f in enumerate((493.9, 659.3, 987.8)): mix(out, ring([(f, .6, .32), (f * 2, .16, .15), (f * 3.01, .05, .06)], 1.2), .42 + .13 * k, .5)
    return out


SOUNDS = {
    "cast_charge_loop": (cast_charge_loop, .50, True),
    "cast_release":     (cast_release,     .80, False),
    "bobber_splash":    (bobber_splash,    .75, False),
    "nibble_subtle":    (nibble_subtle,    .60, False),
    "bite_alert":       (bite_alert,       .85, False),
    "bite_miss":        (bite_miss,        .65, False),
    "hook_set":         (hook_set,         .85, False),
    "reel_loop":        (reel_loop,        .60, True),
    "fish_run_swoosh":  (fish_run_swoosh,  .80, False),
    "fish_jump_splash": (fish_jump_splash, .85, False),
    "line_strain":      (line_strain,      .75, False),
    "line_snap":        (line_snap,        .90, False),
    "catch_success":    (catch_success,    .80, False),
    # PrepTable
    "knife_chop":       (knife_chop,       .85, False),
    "craft_success":    (craft_success,    .75, False),
    "craft_fail":       (craft_fail,       .75, False),
    "soil_scoop":       (soil_scoop,       0.45, False),
    "soil_worm":        (soil_worm,        0.45, False),
    "soil_find":        (soil_find,        0.5, False),
    # GatherSpot, minnows
    "water_dip":        (water_dip,        0.45, False),
    "water_fish":       (water_fish,       0.45, False),
    "water_glass":      (water_glass,      0.5, False),
    # GatherSpot, crickets
    "cricket_song":     (cricket_song,     0.4, False),
    "leaf_rustle":      (leaf_rustle,      0.45, False),
    "cricket_caught":   (cricket_caught,   0.45, False),
    "leaf_find":        (leaf_find,        0.5, False),
    # GatherSpot, grasshoppers
    "hopper_leap":      (hopper_leap,      0.35, False),
    "hat_flop":         (hat_flop,         0.5, False),
    "hopper_caught":    (hopper_caught,    0.45, False),
    "meadow_find":      (meadow_find,      0.5, False),
    "lamp_click":       (lamp_click,       0.45, False),
    "grub_glow":        (grub_glow,        0.35, False),
    "pebble_shift":     (pebble_shift,     0.5, False),
    "grub_find":        (grub_find,        0.5, False),
    "husk_tear":        (husk_tear,        .65, False),
    "corn_kernels":     (corn_kernels,     .65, False),
    "corn_drop":        (corn_drop,        .65, False),
    "corn_find":        (corn_find,        .60, False),
    "corn_crunch":      (corn_munch,       .60, False),
    "dough_squish":     (dough_fold,       .65, False),
    "flour_puff":       (flour_puff,       .45, False),
    "dough_splash":     (dough_splash,     .50, False),
    "dough_pat":        (dough_pat,        .60, False),
    "picnic_find":      (picnic_find,      .55, False),
    "roll_bite":        (roll_bite,        .60, False),
    "rope_creak":       (rope_creak,       .50, False),
    "trap_splash":      (trap_splash,      .60, False),
    "shrimp_flick":     (shrimp_flick,     .55, False),
    "shell_find":       (shell_find,       .55, False),
    "shell_sea":        (shell_sea,        .45, False),
    "bog_dip":         (bog_dip,          .50, False),
    "bog_squelch":     (bog_squelch,      .55, False),
    "leech_tickle":    (leech_tickle,     .45, False),
    "leech_pluck":     (leech_pluck,      .55, False),
    "bog_find":        (bog_find,         .55, False),
    "jar_clink":       (jar_clink,        .45, False),
    "wire_slide":      (wire_slide,       .50, False),
    "hive_hum":        (hive_hum,         .35, False),
    "smoke_puff":      (smoke_puff,       .45, False),
    "wax_snap":        (wax_snap,         .60, False),
    "bee_sting":       (bee_sting,        .55, False),
    "hive_find":       (hive_find,        .55, False),
    "candle_strike":   (candle_strike,    .50, False),
    "candle_puff":     (candle_puff,      .45, False),
    "herb_rustle":     (herb_rustle,      .45, False),
    "snips_cut":       (snips_cut,        .55, False),
    "herb_sweet":      (herb_sweet,       .55, False),
    "nettle_sting":    (nettle_sting,     .50, False),
    "herb_find":       (herb_find,        .55, False),
    "berry_leaves":    (berry_leaves,     .50, False),
    "berry_patter":    (berry_patter,     .55, False),
    "berry_grass":     (berry_grass,      .45, False),
    "berry_find":      (berry_find,       .55, False),
    "berry_pop":       (berry_pop,        .50, False),
    "wave_wash":       (wave_wash,        .55, False),
    "sand_brush":      (sand_brush,       .45, False),
    "shell_lift":      (shell_lift,       .50, False),
    "sand_thud":       (sand_thud,        .50, False),
    "beach_find":      (beach_find,       .55, False),
    "clay_slap":       (clay_slap,        .55, False),
    "wire_snag":       (wire_snag,        .50, False),
    "clay_find":       (clay_find,        .55, False),
    "fish_pat":        (fish_pat,         .45, False),
}


def write(name):
    fn, level, loop = SOUNDS[name]
    x = fn(random.Random(name))
    dc = sum(x) / len(x)
    x = [v - dc for v in x]
    if name in DRIVE:
        d = DRIVE[name] / max(abs(v) for v in x)
        x = [math.tanh(v * d) for v in x]
    if not loop:                                         # no click at either end
        a, z = int(.001 * SR), int(.03 * SR)
        for i in range(a): x[i] *= i / a
        for i in range(z): x[-1 - i] *= i / z
    k = level * 32767 / max(abs(v) for v in x)
    with wave.open(os.path.join(HERE, name + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(struct.pack("<%dh" % len(x), *(int(round(v * k)) for v in x)))


def check(name):
    """Read the file back. Returns a report line and whether it's fine."""
    _, level, loop = SOUNDS[name]
    with wave.open(os.path.join(HERE, name + ".wav"), "rb") as w:
        fmt = (w.getnchannels(), w.getsampwidth(), w.getframerate())
        n = w.getnframes()
        x = struct.unpack("<%dh" % n, w.readframes(n))
    peak = max(map(abs, x)) / 32767
    rms = math.sqrt(sum(v * v for v in x) / n) / 32767
    steps = sorted(abs(x[i] - x[i - 1]) for i in range(1, n))
    seam = abs(x[0] - x[-1])
    bad = []
    if fmt != (1, 2, SR): bad.append("format %s" % (fmt,))
    if n / SR >= 10: bad.append("too long")
    if abs(peak - level) > .01: bad.append("peak")
    if rms < .02: bad.append("nearly silent")
    if loop and seam > steps[int(n * .99)]: bad.append("loop seam clicks")
    if not loop and max(abs(x[0]), abs(x[-1])) > 60: bad.append("clicks at an end")
    zc = sum(1 for i in range(1, n) if (x[i] < 0) != (x[i - 1] < 0)) / 2 / (n / SR)
    return "%-18s %.2fs peak %.2f rms %.3f ~%5dHz %s %s" % (
        name, n / SR, peak, rms, zc, "loop" if loop else "    ", "BAD: " + ", ".join(bad) if bad else "ok"), not bad


if __name__ == "__main__":
    names = sys.argv[1:] or list(SOUNDS)
    fine = True
    for nm in names:
        write(nm)
        line, good = check(nm)
        print(line, flush=True)
        fine = fine and good
    sys.exit(0 if fine else 1)
