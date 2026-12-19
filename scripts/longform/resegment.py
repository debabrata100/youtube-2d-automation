"""Re-find the line boundaries of a take from its real pauses (dynamic programming), for a stretch where the
provider's character alignment has drifted. Writes boundaries (speech end, next speech start) per line break."""
import json, wave, sys, numpy as np
meta_p, story_p, first, out_p = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
meta = json.load(open(meta_p)); al = meta['alignment']
text = ''.join(al['characters']); st = al['character_start_times_seconds']
w = wave.open(meta_p.replace('narration-metadata.json', 'narration.wav')); r = w.getframerate()
raw = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
hop = int(.01 * r); env = np.sqrt(np.convolve(raw ** 2, np.ones(hop) / hop, 'same')[::hop]); db = 20 * np.log10(env + 1e-9)
loud = db > (np.percentile(db[db > -80], 90) - 38); T = len(raw) / r
beats = json.load(open(story_p))['beats']; lines = [b['narration'] for b in beats]
letters = lambda s: sum(1 for c in s if c.isalpha() or '\u0900' <= c <= '\u097f')
spans = []; pos = 0
for t in lines:
    k = text.find(t[:25], pos); e = k + len(t) - 1; pos = e; spans.append((k, e))
# silences >= 0.12 s
sil = []; run = None
for f in range(len(loud)):
    if not loud[f]: run = f if run is None else run
    elif run is not None:
        if f - run >= 12: sil.append((run / 100, f / 100))
        run = None
# start of the re-segmented stretch: the trusted cut before line `first` (alignment still good there)
t0 = st[spans[first][0]]
s0 = min(sil, key=lambda g: abs(g[1] - (t0 - .1)))
print('stretch starts at', s0)
# speaking rate (s per letter, speech only) from the trusted first part
def speech(a, b): return loud[int(a * 100):int(b * 100)].sum() / 100
rate_samples = []
for i in range(1, first - 1):
    a = st[spans[i][0]]; b = st[spans[i + 1][0]]
    rate_samples.append(speech(a, b) / letters(lines[i]))
rate = float(np.median(rate_samples)); print('rate s/letter', round(rate, 4))
cands = [g for g in sil if g[0] > s0[1] + .5]
N = len(lines) - first; C = len(cands)
exp = [letters(lines[first + i]) * rate for i in range(N)]
INF = 1e18
# dp[i][j]: best cost with line first+i ending at candidate j
start_t = s0[1]
dp = np.full((N, C), INF); bk = np.zeros((N, C), int)
def cost(i, a, b, g):
    d = speech(a, b); e = exp[i]
    return (d - e) ** 2 / e - .8 * min(g[1] - g[0], .8)
for j in range(C):
    dp[0][j] = cost(0, start_t, cands[j][0], cands[j])
for i in range(1, N - 1):
    best = INF; bj = -1
    for j in range(C):
        # allow previous boundary k<j
        pass
    for j in range(i, C):
        vals = [dp[i - 1][k] + cost(i, cands[k][1], cands[j][0], cands[j]) for k in range(max(0, j - 25), j) if dp[i - 1][k] < INF]
        if vals:
            m = int(np.argmin(vals)); kk = max(0, j - 25) + m
            dp[i][j] = vals[m]; bk[i][j] = kk
# last line runs to the end of speech
ends = np.nonzero(loud)[0]; tend = ends[-1] / 100 + .05
last = [(dp[N - 2][k] + (speech(cands[k][1], tend) - exp[N - 1]) ** 2 / exp[N - 1], k) for k in range(C) if dp[N - 2][k] < INF]
v, k = min(last); path = [k]
for i in range(N - 2, 0, -1): k = bk[i][k]; path.append(k)
path = path[::-1]
bounds = [cands[k] for k in path]
res = {'first': first, 'start': s0, 'bounds': bounds, 'rate': rate}
json.dump(res, open(out_p, 'w'), indent=1)
prev = start_t
for i, g in enumerate(bounds + [(tend, tend)]):
    d = speech(prev, g[0]); print(first + i, f'{prev:7.2f}-{g[0]:7.2f}', f'speech {d:5.2f} exp {exp[i]:5.2f}', f'pause {g[1]-g[0]:.2f}', lines[first + i][:30])
    prev = g[1]
