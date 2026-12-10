"""Generate original ambient beds for The Weeks Pause.
Usage: python3 ambient.py <style> <seconds> <out.wav> [seed]
Styles: pads, ocean, rain
Everything is synthesised from scratch (no samples), with slow randomness so it never loops.
"""
import sys
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt
from scipy.io import wavfile

SR = 32000


def lp(x, hz, order=2):
    return sosfilt(butter(order, hz, "low", fs=SR, output="sos"), x)


def hp(x, hz, order=2):
    return sosfilt(butter(order, hz, "high", fs=SR, output="sos"), x)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "band", fs=SR, output="sos"), x)


def smooth_random(n, rate_hz, rng):
    """Slowly varying random curve in [0,1] (cosine-interpolated control points)."""
    pts = int(n / SR * rate_hz) + 3
    ctrl = rng.random(pts)
    t = np.linspace(0, pts - 2, n)
    i = t.astype(int)
    f = t - i
    f = (1 - np.cos(np.pi * f)) / 2
    return ctrl[i] * (1 - f) + ctrl[i + 1] * f


def reverb(x, seconds=4.0, rng=None, mix=0.45):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = []
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-t * 6.9 / seconds)
        ir = lp(ir, 5000)
        ir /= np.sqrt((ir ** 2).sum())
        out.append(fftconvolve(x[ch], ir)[: x.shape[1]])
    wet = np.array(out)
    return (1 - mix) * x + mix * wet


def note(f):
    return 440.0 * 2 ** ((f - 69) / 12)


# Gentle progression in D major (MIDI notes), voiced low and open
CHORDS = [
    [50, 57, 62, 64, 69],   # Dadd9
    [47, 54, 59, 62, 66],   # Bm(add11)
    [43, 50, 55, 59, 66],   # Gmaj7
    [45, 52, 57, 61, 64],   # A(sus-ish)
    [50, 57, 61, 64, 66],   # Dmaj9
    [43, 50, 57, 59, 64],   # G6/9
]


TRANSPOSE = 0
CHORD_SECS = 11.0


def pads(n, rng, level=1.0, bright=1600):
    t = np.arange(n) / SR
    out = np.zeros((2, n))
    seg = CHORD_SECS * SR  # each chord ~11s, long crossfades
    order = list(range(len(CHORDS)))
    k = 0
    start = -seg * 0.3
    while start < n:
        chord = CHORDS[order[k % len(order)]]
        if k % len(order) == len(order) - 1:
            rng.shuffle(order)  # vary the order so it never repeats exactly
        s0 = int(max(start, 0))
        s1 = int(min(start + seg * 1.6, n))
        if s1 > s0:
            tt = np.arange(s1 - s0) / SR
            L = (s1 - s0)
            env = np.sin(np.pi * np.arange(L) / (seg * 1.6)) ** 2 if start >= 0 else np.sin(np.pi * (np.arange(L) - start) / (seg * 1.6)) ** 2
            for m in chord:
                f = note(m + TRANSPOSE)
                for ch, det in ((0, -0.12), (1, 0.12)):
                    ph = rng.random() * 2 * np.pi
                    v = (np.sin(2 * np.pi * (f + det) * tt + ph)
                         + 0.35 * np.sin(2 * np.pi * 2 * (f - det) * tt + ph * 1.3)
                         + 0.12 * np.sin(2 * np.pi * 3 * f * tt + ph * 0.7))
                    trem = 0.75 + 0.25 * np.sin(2 * np.pi * (0.05 + 0.04 * rng.random()) * tt + rng.random() * 6)
                    out[ch, s0:s1] += v * env * trem / len(chord)
        start += seg
        k += 1
    # slow brightness drift
    out = np.array([lp(c, bright) for c in out])
    return out * level


def ocean(n, rng, level=1.0):
    # brown-ish noise base
    white = rng.standard_normal((2, n))
    brown = np.cumsum(white, axis=1)
    brown = np.array([hp(c, 30) for c in brown])
    brown /= np.abs(brown).max()
    pink_hi = np.array([bp(c, 300, 3500) for c in white]) * 0.6
    low = np.array([lp(c, 500) for c in brown])
    # waves: irregular swell envelope, 7-12 s per wave
    env = np.zeros(n)
    pos = -int(SR * 4)
    while pos < n:
        length = int(SR * (8 + 5 * rng.random()))
        peak = 0.5 + 0.5 * rng.random()
        x = np.linspace(0, 1, length)
        rise = 0.4
        shape = np.where(x < rise, np.sin(np.pi / 2 * x / rise) ** 2,
                         np.cos(np.pi / 2 * (x - rise) / (1 - rise)) ** 2) * peak
        a, b = max(pos, 0), min(pos + length, n)
        if b > a:
            env[a:b] += shape[a - pos:b - pos]
        pos += int(length * (0.55 + 0.2 * rng.random()))
    env /= env.max()
    env = lp(env, 1.0, 1)
    env = np.clip(env, 0, None) + 0.12
    hiss = pink_hi * env ** 1.6
    body = low * (0.4 + 0.6 * env)
    out = 0.55 * body + 0.5 * hiss
    out = np.array([lp(c, 6000) for c in out])
    return out / np.abs(out).max() * level


def rain(n, rng, level=1.0):
    white = rng.standard_normal((2, n))
    bed = np.array([lp(bp(c, 600, 5000), 3500) for c in white]) * 0.18
    bed *= (0.8 + 0.2 * smooth_random(n, 0.1, rng))
    drops = np.zeros((2, n))
    count = int(n / SR * 22)
    for _ in range(count):
        p = rng.integers(0, n - 2000)
        ch = rng.integers(0, 2)
        L = rng.integers(200, 900)
        f = 1800 + 3500 * rng.random()
        tt = np.arange(L) / SR
        drops[ch, p:p + L] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 180) * (0.15 + 0.3 * rng.random())
    drops = np.array([lp(c, 7000) for c in drops])
    t = np.arange(n) / SR
    drone = np.zeros((2, n))
    for f, a in ((73.42, 1.0), (110.0, 0.6), (146.83, 0.35)):
        for ch, det in ((0, -0.07), (1, 0.07)):
            drone[ch] += a * np.sin(2 * np.pi * (f + det) * t) * (0.7 + 0.3 * smooth_random(n, 0.08, rng))
    drone = np.array([lp(c, 400) for c in drone]) * 0.18
    out = bed + drops + drone
    return out / np.abs(out).max() * level


def master(x, fade=4.0):
    n = x.shape[1]
    f = int(fade * SR)
    ramp = np.ones(n)
    ramp[:f] = np.linspace(0, 1, f) ** 2
    ramp[-f:] = np.linspace(1, 0, f) ** 2
    x = x * ramp.astype(np.float32)
    x = np.tanh(x * 1.2) / np.tanh(1.2)
    return x / np.abs(x).max() * 0.85


if __name__ == "__main__":
    style, secs, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 7
    TRANSPOSE = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    CHORD_SECS = float(sys.argv[6]) if len(sys.argv) > 6 else 11.0
    BRIGHT = float(sys.argv[7]) if len(sys.argv) > 7 else 1.0
    rng = np.random.default_rng(seed)
    n = int(secs * SR)
    if style == "pads":
        x = pads(n, rng, bright=1400 * BRIGHT)
        x = reverb(x, 5.0, rng, 0.5)
    elif style == "ocean":
        x = 0.65 * ocean(n, rng) + 0.55 * pads(n, rng, bright=900 * BRIGHT) / 1.0
        x = reverb(x, 3.0, rng, 0.25)
    elif style == "rain":
        x = rain(n, rng) + 0.35 * pads(n, rng, bright=800 * BRIGHT)
        x = reverb(x, 3.5, rng, 0.3)
    else:
        raise SystemExit("unknown style")
    x = master(x)
    wavfile.write(out, SR, (x.T * 32767).astype(np.int16))
    print("wrote", out)
