"""Long video 1 cold open: sound mix = narration + "Event Horizon" (two-segment edit, ducked under the voice) + cinematic
SFX (synthesised placeholders until Audio Library picks: whooshes on the big cuts, riser into the title, impact on it).

  python3 scripts/lv1/coldopen_audio.py TIMING.json VOICE.wav OUT.wav
"""
import sys, json, subprocess, numpy as np, wave

SR = 48000
MUSIC = 'assets/music/6-space-event-horizon.mp3'

def load(path, dur=None, offset=0.0):
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(offset), '-i', path] + (['-t', str(dur)] if dur else []) + ['-ac', '2', '-ar', str(SR), '-f', 'f32le', '-']
    x = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32).reshape(-1, 2)
    return x.copy()

def lowpass(x, fc):
    X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / (1 + (f / fc) ** 4)
    X *= g[:, None] if X.ndim == 2 else g; return np.fft.irfft(X, n=len(x), axis=0)

def band(x, lo, hi):
    X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= ((f > lo) & (f < hi))[:, None]; return np.fft.irfft(X, n=len(x), axis=0)

rng = np.random.default_rng(7)
def whoosh(d=1.1, peak=.55):
    n = int(d * SR); t = np.arange(n) / SR
    env = np.interp(t, [0, d * peak, d], [0, 1, 0]) ** 1.6
    noise = rng.standard_normal((n, 2)).astype(np.float32)
    lo = band(noise, 200, 1200); hi = band(noise, 1200, 6000)
    mixw = np.interp(t, [0, d * peak, d], [0.2, 1.0, 0.3])[:, None]
    pan = np.stack([np.interp(t, [0, d], [0.3, 1.0]), np.interp(t, [0, d], [1.0, 0.3])], 1)
    return (lo * (1 - mixw) + hi * mixw) * env[:, None] * pan * 0.5

def impact(d=2.6):
    n = int(d * SR); t = np.arange(n) / SR
    f = 52 * np.exp(-t * 0.6) + 28
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.6)
    burst = lowpass(rng.standard_normal(n).astype(np.float32), 900) * np.exp(-t * 9) * 0.8
    body = lowpass(rng.standard_normal(n).astype(np.float32), 300) * np.exp(-t * 2.5) * 0.6
    y = (sub * 0.9 + burst + body)
    return np.stack([y, y], 1) * 0.8

def riser(d=2.8):
    n = int(d * SR); t = np.arange(n) / SR
    noise = rng.standard_normal((n, 2)).astype(np.float32)
    parts = [band(noise, lo, hi) * np.interp(t, [0, d * a, d], [0, 0, 1])[:, None] for lo, hi, a in
             [(200, 800, 0.0), (800, 2500, 0.3), (2500, 7000, 0.6)]]
    tone = np.sin(2 * np.pi * np.cumsum(np.interp(t, [0, d], [180, 720])) / SR)
    y = sum(parts) * 0.35 + np.stack([tone, tone], 1) * 0.12 * (t / d)[:, None]
    return y * (t / d)[:, None] ** 1.8

def tick():
    n = int(0.08 * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 60) * 0.3
    return np.stack([y, y], 1)

def place(buf, clip, at, gain_db):
    i = int(at * SR); j = min(len(buf), i + len(clip))
    if i < len(buf): buf[i:j] += clip[:j - i] * 10 ** (gain_db / 20)

def main():
    T = json.load(open(sys.argv[1])); voice_p, out = sys.argv[2], sys.argv[3]
    title = T.get('title', T['end_voice'] + 0.15); total = title + 6.0
    N = int(total * SR)
    voice = load(voice_p)[:N]; v = np.zeros((N, 2), np.float32); v[:len(voice)] = voice
    # music: track 4.5 s -> at 0; at 37.0 s cut (0.8 s crossfade) to track 48.0 s so its 49.5 s lift lands on the title
    cut = title - 1.5
    a = load(MUSIC, cut + 0.8, 4.5); b = load(MUSIC, total - cut + 0.5, title - 1.5 - (title - 1.5) + 48.0)
    m = np.zeros((N, 2), np.float32)
    na = min(len(a), N); m[:na] = a[:na]
    xf = int(0.8 * SR); i0 = int(cut * SR)
    fade = np.linspace(0, 1, xf)[:, None]
    m[i0:i0 + xf] = m[i0:i0 + xf] * (1 - fade) + b[:xf] * fade
    rest = b[xf:xf + (N - i0 - xf)]; m[i0 + xf:i0 + xf + len(rest)] = rest
    # duck under the voice (envelope follower), -8 dB music bed, extra -9 dB under speech
    env = np.abs(v).max(1); k = int(0.25 * SR)
    env = np.convolve(env, np.ones(k) / k, mode='same')
    duck = 1 / (1 + (env / 0.02) ** 1.2) ; duck = 0.35 + 0.65 * duck
    m *= (10 ** (-8 / 20)) * duck[:, None]
    m[int((total - 0.6) * SR):] *= np.linspace(1, 0.4, N - int((total - 0.6) * SR))[:, None]
    sfx = np.zeros((N, 2), np.float32)
    place(sfx, whoosh(1.0), T['l3'] - 0.55, -10)          # cut to the black hole
    place(sfx, whoosh(1.4, .7), T['l4'] - 0.8, -14)       # drain to our sky
    place(sfx, whoosh(1.2), T['l4'] + 3.0, -14)           # rise into the map
    place(sfx, tick(), T['l4'] + 4.0, -12)                # counter appears
    for k2 in range(4): place(sfx, tick(), T['move'] + 0.5 + 1.8 * (k2 + 1) / 4, -16)   # step markers
    for q in ('q1', 'q2', 'q3'): place(sfx, whoosh(0.7, .4), T[q] - 0.3, -16)
    place(sfx, riser(2.9), title - 2.9, -9)
    place(sfx, impact(), title, -3)
    mix = v + m + sfx
    pk = np.abs(mix).max(); mix = mix / max(1.0, pk / 0.95)
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
    print('wrote', out, round(total, 2), 's')

if __name__ == '__main__':
    main()
