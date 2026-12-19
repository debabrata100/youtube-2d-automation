"""Short 44 sound: your heart (1 beat a second, real time) and theirs on Earth, played exactly f(t) times faster.

Their heart is the same 1-second heartbeat played at their clock: x(t) = H(tau(t)), tau = integral f dt. H is written
as its Fourier series (a 1-second period), so the speed-up is exact and alias-free: harmonic k sounds at k*f(t) Hz and is
dropped once above 18 kHz. That is what a sped-up heartbeat really does: its beats become a buzz, a hum, a whine, and its
sound leaves human hearing long before the beat rate itself does. Writes a 48 kHz stereo WAV (you left, them right).
  python3 sfx.py OUT.wav
"""
import sys, math, numpy as np, wave
import scene as SC

SR = 48000


def heartbeat_cycle(n=SR):
    """One second of heartbeat: 'lub' (55 -> 42 Hz, 120 ms) at 0.0 s, 'dub' (75 -> 60 Hz, 90 ms) at 0.28 s."""
    t = np.arange(n) / SR; y = np.zeros(n)
    for t0, f0, f1, dur, amp in ((0.0, 55, 42, .12, 1.0), (0.28, 75, 60, .09, .7)):
        tt = t - t0; m = (tt >= 0) & (tt < dur * 2.5); x = tt[m]
        fr = f1 + (f0 - f1) * np.exp(-x / dur); ph = 2 * np.pi * np.cumsum(fr) / SR
        env = (1 - np.exp(-x / 0.004)) * np.exp(-x / dur)
        y[m] += amp * env * np.sin(ph)
        # a little body: second harmonic and a soft click
        y[m] += amp * 0.25 * env * np.sin(2 * ph) + amp * 0.08 * np.exp(-x / 0.006) * np.sin(2 * np.pi * 180 * x)
        # the 'knock' a phone speaker can play: 110-450 Hz partials and a short band-limited noise burst
        ek = (1 - np.exp(-x / 0.002)) * np.exp(-x / 0.035)
        y[m] += amp * ek * (1.10 * np.sin(2 * np.pi * 118 * x) + 0.85 * np.sin(2 * np.pi * 176 * x + .7) + 0.55 * np.sin(2 * np.pi * 262 * x + 1.9))
        nz = np.random.default_rng(int(t0 * 100) + 3).normal(size=m.sum())
        Nz = np.fft.rfft(nz); fz = np.fft.rfftfreq(len(nz), 1 / SR); Nz[(fz < 120) | (fz > 480)] = 0
        y[m] += amp * 0.9 * ek * np.fft.irfft(Nz, len(nz)) / (np.abs(np.fft.irfft(Nz, len(nz))).max() + 1e-9) * 1.3
    return y / np.abs(y).max()


def fourier(h, kmax=1200):
    F = np.fft.rfft(h) / len(h) * 2; k = np.arange(1, kmax + 1)
    return k, np.abs(F[1:kmax + 1]), np.angle(F[1:kmax + 1]), F[0].real / 2


def build(dur=SC.DUR):
    n = int(dur * SR); t = np.arange(n) / SR
    h = heartbeat_cycle(); kk, amp, ph, dc = fourier(h)
    you = h[(np.arange(n)) % SR]                                              # your heart, real time
    f = SC.fac(t); tau = SC.tau(t)
    them = np.zeros(n)
    for k, a, p in zip(kk, amp, ph):
        if a < 1e-4: continue
        hz = k * f; act = hz < 18000
        if not act.any(): continue
        last = np.nonzero(act)[0][-1] + 1                                     # f only grows: active from the start
        g = np.clip((18000 - hz[:last]) / 4000, 0, 1)                         # fade out over 14-18 kHz
        them[:last] += a * g * np.cos(2 * np.pi * k * (tau[:last] % 1.0) + p)
    # equal-ish loudness: a buzz at kHz sounds far louder than a 50 Hz thump
    them *= np.minimum(1.0, (6.0 / f) ** 0.33)
    # a quiet low bed
    bed = 0.035 * (np.sin(2 * np.pi * 41.2 * t) + .6 * np.sin(2 * np.pi * 61.7 * t + 1.3)) * (0.7 + .3 * np.sin(2 * np.pi * t / 9))
    L = 0.80 * you + 0.30 * them + bed; R = 0.30 * you + 0.80 * them + bed
    st = np.stack([L, R], 1)
    # loop: the last 0.7 s crossfade into the first 0.7 s
    m = int(0.7 * SR); k = np.linspace(0, 1, m)[:, None]
    st[-m:] = st[-m:] * (1 - k) + st[:m] * k
    st *= 0.89 / np.abs(st).max()
    return st, them, f


def audible_end(them, f, thr_db=-48):
    """Your time at which their channel's audible band (100 Hz - 16 kHz) falls below thr_db of its loudest second."""
    hop = SR // 10; e = []
    for i in range(0, len(them) - SR, hop):
        X = np.abs(np.fft.rfft(them[i:i + SR] * np.hanning(SR))); fr = np.fft.rfftfreq(SR, 1 / SR)
        e.append((X[(fr > 100) & (fr < 16000)] ** 2).sum())
    e = 10 * np.log10(np.array(e) + 1e-20); e -= e.max()
    loud = np.nonzero(e > thr_db)[0]
    return (loud[-1] * hop + SR / 2) / SR, e


if __name__ == '__main__':
    st, them, f = build()
    te, e = audible_end(them, f)
    print('their heart leaves hearing at t = %.2f s (f = %.0f)' % (te, SC.fac(te)))
    with wave.open(sys.argv[1], 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(st, -1, 1) * 32767).astype('<i2').tobytes())
