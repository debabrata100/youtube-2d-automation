"""Quality checks for a long video: the lessons-learned rules, run as one command that fails loudly.

  python3 scripts/longform/build.py qa SPEC [--video FINAL.mp4] [--audio MIX.wav] [--timing T.json] [--fast]

Checks (FAIL stops the release; WARN needs a human look):
  spec       every anchor resolves; shots run forward; no gaps in the timeline; every media file exists
  numbers    every narration line with a number has an "audit" entry naming the shot/device that shows it,
             and that shot/device is on screen while the line is spoken       (lesson: line-by-line audit)
  credits    third-party media has an on-screen credit; every owner named in credits/uses appears in the description
             (lesson: CC BY / BY-SA attribution); animations without a label are flagged (lesson: say what it shows)
  contrast   every settled piece of on-screen text >= 4.5:1 against what's right around it, on sampled frames
  captions   cues <= 2 lines of <= 42 characters; chapters start at 0:00, >= 3, each >= 10 s
  motion     (with --video) no stretch longer than 3 s where the picture doesn't move
  loudness   (with --video or --audio) integrated -14 +/- 1 LUFS, true peak <= -1 dBTP
"""
import os, re, sys, json, subprocess, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from longform import api as A, kinetic as K
from longform.film import Film
from longform import outputs

_W = r'(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)'
_U = r'(?:light-years?|light-days?|years?|times|days?|stars?|suns?|kilometres?|km|seconds?|minutes?|hours?|percent|degrees?)'
NUM = re.compile(r'\b(?:\d[\d,.]*(?:\s*' + _U + r')?|(?:' + _W + r'[\s-]+)*(?:hundred|thousand|million|billion)\b|' + _W + r'(?:\s+or\s+' + _W + r')?\s+' + _U + r')', re.I)
YEAR = re.compile(r'^(1[89]|20)\d\d$')


class Report:
    def __init__(self): self.rows = []
    def add(self, level, check, msg): self.rows.append((level, check, msg))
    def fails(self): return [r for r in self.rows if r[0] == 'FAIL']
    def show(self):
        for lv, ck, msg in self.rows: print(f'{lv:4s}  {ck:9s} {msg}')
        n = {k: sum(1 for r in self.rows if r[0] == k) for k in ('FAIL', 'WARN', 'OK')}
        print(f"\n{n['FAIL']} fail, {n['WARN']} warn, {n['OK']} ok")


# ------------------------------------------------------------------ spec, timeline, media
def check_spec(F, R):
    S = F.shots; bad = 0
    for k, s in enumerate(S):
        if s['b'] <= s['a']: R.add('FAIL', 'spec', f"shot {k} ({_name(s)}) ends before it starts: {s['a']:.2f} -> {s['b']:.2f}"); bad += 1
        if k and s['a'] - S[k - 1]['b'] > 1e-6: R.add('FAIL', 'spec', f"gap {S[k - 1]['b']:.2f} -> {s['a']:.2f} before shot {k} ({_name(s)})"); bad += 1
    if F.shots[0]['a'] - max(F.cold_until, 0) > 1e-6: R.add('FAIL', 'spec', f"nothing on screen {F.cold_until:.2f} -> {F.shots[0]['a']:.2f}")
    if abs(F.shots[-1]['b'] - F.tl.total) > 1e-6: R.add('WARN', 'spec', f"last shot ends at {F.shots[-1]['b']:.2f}, film is {F.tl.total:.2f}")
    missing = set()
    for s in S + F.inserts:
        x = s['spec']; files = [x['file']] if 'file' in x else []
        if x.get('type') == 'plugin': files += [v for k, v in x.get('args', {}).items() if k == 'name']
        if x.get('type') == 'flight': files.append(os.path.join(A.FLIGHTS or '', x['name'] + '.mp4'))
        for f in files:
            if not os.path.exists(A.asset(f)): missing.add(f)
    for f in sorted(missing): R.add('FAIL', 'spec', f'media not found: {f} (asset folders: {A.ASSETS})')
    if not bad and not missing: R.add('OK', 'spec', f'{len(S)} shots cover {F.shots[0]["a"]:.1f}-{F.shots[-1]["b"]:.1f} s with no gaps; all media present')


def _name(s):
    x = s['spec']; return x.get('fn') or x.get('file') or x.get('name') or x.get('type')


# ------------------------------------------------------------------ numbers on screen
def _on_screen(F, ref, a, b):
    """Is the shot/device `ref` visible at some time in [a, b]?"""
    D = F.dev
    if ref.startswith('callout:'):
        txt = ref[8:]; return any(c['text'].startswith(txt) and c['a'] < b and c['b'] > a for c in D.callouts)
    if ref == 'counter' or ref == 'meter':
        p = D.progress; return bool(p) and p['on'][1] < b and p['off'][0] > a
    if ref == 'checklist': return bool(D.check) and any(w0 < b and w1 > a for w0, w1, _ in D.check['windows'])
    if ref == 'step': return any(s['t0'] < b and s['t0'] + s.get('dur', 3.6) > a for s in D.steps)
    if ref == 'verdict': return any(v['a'] < b and v['b'] > a for v in D.verdicts)
    if ref == 'question': return any(q['a'] < b and q['b'] > a for q in D.questions)
    if ref == 'clock': return bool(D.clock) and a < D.clock['b']
    if ref == 'dualclock': return bool(D.dual) and any(w[0] < b and (len(w) < 4 or w[3] > a) for w in D.dual['wins'])
    if ref == 'cold': return a < F.cold_until
    if ref.startswith('overlay:'):                      # a plug-in overlay drawn over the shots (e.g. a Short's clocks)
        return any(getattr(f, '__name__', '') == ref[8:] for f in F.overlay_fns)
    return any((_name(s) == ref or (s['lab'] or '') == ref) and s['a'] < b and s['b'] > a for s in F.shots + F.inserts)


def check_numbers(F, R):
    audit = F.S.get('audit', {}); n_ok = 0
    for i, ln in enumerate(F.lines):
        nums = sorted(set(m.group(0).lower() for m in NUM.finditer(ln['text']) if not YEAR.match(m.group(0).rstrip(',.'))))
        if not nums: continue
        a, b = F.tl.ls(i) - 2.0, F.tl.le(i) + 1.0          # shown up to 2 s before it is said, or while/just after
        entry = audit.get(str(i))
        if not entry:
            R.add('FAIL', 'numbers', f"line {i} says {', '.join(nums)} but has no audit entry (which shot shows it?): \"{ln['text'][:60]}\"")
            continue
        for phrase, ref in entry.items():
            if isinstance(ref, dict):                      # {"none": "why"}: spoken only, on purpose
                R.add('WARN', 'numbers', f"line {i} \"{phrase}\" is not shown: {ref.get('none', '')}"); continue
            refs = ref if isinstance(ref, list) else [ref]
            if not any(_on_screen(F, r, a, b) for r in refs):
                R.add('FAIL', 'numbers', f"line {i} \"{phrase}\": {refs} is not on screen while the line is spoken ({a:.1f}-{b:.1f} s)")
            else: n_ok += 1
    R.add('OK', 'numbers', f'{n_ok} audited number/claim visuals are on screen when spoken')


# ------------------------------------------------------------------ credits
def owners(credit):
    """Names that must appear in the description for one credit line: per source, its first capitalised word."""
    out = []
    for part in credit.split(' · '):
        own = part.split(': ', 1)[1] if ': ' in part else part
        own = re.sub(r'\([^)]*\)', '', own)
        for piece in re.split(r'[/,;]| and ', own):
            words = [w.strip(".'’+").replace("'s", '').replace('’s', '') for w in piece.split()]
            words = [w for w in words if len(w) >= 3 and w[0].isupper() and w not in ('The', 'Image', 'Images', 'Processing', 'Animation', 'Visualisation')]
            if words: out.append(words[0])
    return out


def check_credits(F, R):
    desc = outputs.description(F.S, F.tl); missing = {}; nocredit = []; nolabel = []
    for s in F.shots + F.inserts:
        x = s['spec']; third = x.get('type') in ('still', 'clip') or x.get('fn') in ('co_clip', 'co_kenburns', 'eht_kb', 'eso1242c_kb', 'wipe_ir')
        if third and not s['cr']: nocredit.append(f"{_name(s)} @ {s['a']:.1f}s")
        cr = (s['cr'] or '').lower()
        if (cr.startswith('animation') or cr.startswith('visualisation')) and not s['lab']:
            nolabel.append(f"{_name(s)} @ {s['a']:.1f}s")
        for c in ([s['cr']] if s['cr'] else []) + x.get('uses', []):
            for o in owners(c):
                if o not in desc: missing.setdefault(o, c)
    for c in F.S.get('cold', {}).get('uses', []):
        for o in owners(c):
            if o not in desc: missing.setdefault(o, c)
    for f in nocredit: R.add('FAIL', 'credits', f'third-party media with no on-screen credit: {f}')
    for o, c in missing.items(): R.add('FAIL', 'credits', f'"{o}" (from "{c}") is not credited in the description')
    for f in nolabel: R.add('WARN', 'credits', f'animation with no on-screen label saying what it shows: {f}')
    if not nocredit and not missing: R.add('OK', 'credits', 'every third-party shot credited on screen; every owner named in the description')


# ------------------------------------------------------------------ contrast
class TextRecorder:
    """Wraps api.put and kinetic.composite to note where settled text lands on each frame."""
    def __init__(self): self.items = []

    def __enter__(self):
        self._put, self._comp = A.put, K.composite; rec = self
        def put(img, text, x, y, align='l', op=1.0, **kw):
            out = rec._put(img, text, x, y, align, op, **kw)
            if A.DEFER is None and op >= .9:
                s, dx, dy = A.sprite(text, **kw); h, w = s.shape[:2]
                X = int(x if align == 'l' else (x - w / 2 if align == 'c' else x - w)); Y = int(y + dy)
                core = (s[..., 3] > .9) & (s[..., :3].max(2) > 60)
                rec.items.append((text, X, Y, core))
            return out
        def comp(frame, layer, glow=0.55, glow_sigma=16, shadow=0.5, opacity=1.0):
            if opacity >= .9: rec.items.append(('(kinetic)', 0, 0, layer[..., 3] > 200))
            return rec._comp(frame, layer, glow, glow_sigma, shadow, opacity)
        A.put = put; K.composite = comp; A.TEXT_LOG = self.caps = []
        import longform.devices as DV; DV.put = put; self._dvput = DV.put
        if F_PLUG[0] is not None and hasattr(F_PLUG[0], 'put'): self._pput = F_PLUG[0].put; F_PLUG[0].put = put
        return self

    def __exit__(self, *a):
        A.put = self._put; K.composite = self._comp; self.items += [('(caption) ' + x[0],) + tuple(x[1:]) for x in self.caps]; A.TEXT_LOG = None
        import longform.devices as DV; DV.put = self._put
        if F_PLUG[0] is not None and hasattr(self, '_pput'): F_PLUG[0].put = self._pput


F_PLUG = [None]


def _rel(img):
    v = img.astype(np.float32) / 255; v = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
    return .0722 * v[..., 0] + .7152 * v[..., 1] + .2126 * v[..., 2]


def contrast_at(frame, items):
    """[(text, contrast, needed)] for each recorded text: median text luminance vs the 95th-percentile background in a
    12 px ring (single star pixels removed with a 5 px median first). Needed: 4.5:1, or 3:1 for large text (WCAG AA:
    letters at least ~40 px tall)."""
    H, W = frame.shape[:2]; rel = _rel(frame)
    bgl = cv2.medianBlur((np.sqrt(rel) * 255).astype(np.uint8), 5).astype(np.float32) / 255; bgl = bgl ** 2
    out = []
    for text, X, Y, core in items:
        m = np.zeros((H, W), np.uint8); h, w = core.shape
        a0, b0, a1, b1 = max(0, Y), max(0, X), min(H, Y + h), min(W, X + w)
        if a1 <= a0 or b1 <= b0: continue
        m[a0:a1, b0:b1] = core[a0 - Y:a1 - Y, b0 - X:b1 - X]
        if m.sum() < 30: continue
        ring = cv2.dilate(m, np.ones((25, 25), np.uint8)).astype(bool) & ~cv2.dilate(m, np.ones((3, 3), np.uint8)).astype(bool)
        if ring.sum() < 30: continue
        ys = np.where(m.any(1))[0]; tall = (ys.max() - ys.min()) if len(ys) else 0
        txt = np.percentile(rel[m > 0], 50); bg = np.percentile(bgl[ring], 95)
        out.append((text, round(float((max(txt, bg) + .05) / (min(txt, bg) + .05)), 1), 3.0 if tall >= 40 else 4.5))
    return out


def transitions(F):
    """Windows where text is still animating or a crossfade is blending it: contrast isn't judged there."""
    W = [(s['b'] - s['xf'] - .05, s['b'] + .05) for s in F.shots]
    D = F.dev
    W += [(s['t0'] - .05, s['t0'] + 1.3) for s in D.steps] + [(s['t0'] + s.get('out', 3.1) - .05, s['t0'] + s.get('dur', 3.6)) for s in D.steps]
    for x in D.verdicts + D.questions: W += [(x['a'] - .05, x['a'] + 1.0), (x['b'] - .5, x['b'] + .05)]
    for c in D.callouts:
        if c['fin']: W.append((c['fin'][0] - .05, c['fin'][1] + .05))
        if c['fout']: W.append((c['fout'][0] - .05, c['fout'][1] + .05))
    if D.check: W += [(a - .5, a + .9) for a, b, _ in D.check['windows']] + [(b - .1, b + .5) for a, b, _ in D.check['windows']]
    if D.sting: W.append((D.sting['a'] - .05, D.sting['wipe'] + .05))
    for s in F.shots: W.append((s['a'] - .05, s['a'] + .6))      # a shot's own text usually fades in over its first moments
    return W


def check_contrast(F, R, step=2.0):
    F_PLUG[0] = F.plugins; worst = {}; t = 0.25; n = 0; frames = 0; Wn = transitions(F)
    while t < F.tl.total:
        tt = t
        while any(a <= tt <= b for a, b in Wn) and tt < t + step - .1: tt += .1
        if not any(a <= tt <= b for a, b in Wn):
            with TextRecorder() as rec:
                fr = F.frame(tt)
            frames += 1
            for text, c, need in contrast_at(fr, rec.items):
                n += 1
                if c < need and (text not in worst or c < worst[text][0]): worst[text] = (c, tt, need)
        t += step
    for text, (c, tt, need) in sorted(worst.items(), key=lambda kv: kv[1][0]): R.add('FAIL', 'contrast', f'{c:.1f}:1 (needs {need}) at {tt:.1f}s  "{text[:50]}"')
    R.add('OK', 'contrast', f'{n} text measurements on {frames} frames' + (f'; {len(worst)} texts too faint (listed above)' if worst else ', all readable'))


# ------------------------------------------------------------------ captions + chapters
def check_captions(F, R):
    cues = outputs.caption_cues({'lines': F.lines}, F.timing); bad = 0
    import textwrap
    for a, b, p in cues:
        ls = textwrap.wrap(p, 42)
        if len(ls) > 2 or any(len(x) > 42 for x in ls): R.add('FAIL', 'captions', f'cue at {a:.1f}s longer than 2 lines: "{p[:50]}"'); bad += 1
        if b <= a: R.add('FAIL', 'captions', f'cue at {a:.1f}s has no length'); bad += 1
    ch = outputs.chapters(F.S, F.tl) if F.layout != 'short' else []
    if ch:
        if ch[0][0] != 0: R.add('FAIL', 'captions', 'first chapter must start at 0:00'); bad += 1
        if len(ch) < 3: R.add('FAIL', 'captions', 'YouTube needs at least 3 chapters'); bad += 1
        for (t0, n0), (t1, n1) in zip(ch, ch[1:] + [(int(F.tl.total), '')]):
            if t1 - t0 < 10: R.add('FAIL', 'captions', f'chapter "{n0}" is {t1 - t0}s (YouTube minimum 10 s)'); bad += 1
    if not bad: R.add('OK', 'captions', f'{len(cues)} caption cues fit 2 lines; {len(ch)} chapters valid')


# ------------------------------------------------------------------ video: motion, loudness
def check_motion(video, R, limit=3.0, fps=4):
    cmd = ['ffmpeg', '-v', 'error', '-i', video, '-vf', f'fps={fps},scale=192:108,format=gray', '-f', 'rawvideo', '-']
    raw = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.uint8).reshape(-1, 108, 192).astype(np.float32)
    d = np.abs(np.diff(raw, axis=0)).mean((1, 2)); still = d < 0.35; run = 0; worst = []
    for k, s in enumerate(still):
        run = run + 1 if s else 0
        if run / fps > limit and (not worst or worst[-1][1] != k - 1): worst.append([k - run + 1, k])
        elif run / fps > limit: worst[-1][1] = k
    for a, b in worst: R.add('FAIL', 'motion', f'picture still for {(b - a + 1) / fps:.1f}s at {a / fps:.1f}s')
    if not worst: R.add('OK', 'motion', f'no still stretch over {limit:.0f}s ({len(d)} samples)')


def check_loudness(path, R, target=-14.0):
    from longform.sound import loudness
    I, P = loudness(path)
    if abs(I - target) > 1: R.add('FAIL', 'loudness', f'{I} LUFS (target {target} +/- 1)')
    if P > -1: R.add('FAIL', 'loudness', f'true peak {P} dBTP (limit -1)')
    if abs(I - target) <= 1 and P <= -1: R.add('OK', 'loudness', f'{I} LUFS, true peak {P} dBTP')


# ------------------------------------------------------------------ Shorts
def _small(img): return cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (img.shape[1] // 8, img.shape[0] // 8), interpolation=cv2.INTER_AREA).astype(np.float32)


def check_short(F, R):
    """Shorts rules (gahanarka-shorts skill + lessons): length, caption at 0 s, motion in frame 0, caption band clear,
    loop back to frame 0."""
    T = F.tl.total
    if T > 60: R.add('FAIL', 'short', f'{T:.1f}s: Shorts must be 60 s or less')
    elif not 20 <= T <= 35: R.add('WARN', 'short', f'{T:.1f}s: one-idea Shorts work best at 24-34 s (50-60 s only for a 6+ turn story)')
    else: R.add('OK', 'short', f'length {T:.1f}s')
    D = F.dev
    if D.captions and D.cues and D.cues[0][0] <= 0.0: R.add('OK', 'short', 'a caption is on screen from frame 0')
    elif D.captions: R.add('FAIL', 'short', f'first caption only at {D.cues[0][0]:.2f}s (must be visible at frame 0)')
    f0, f5 = _small(F.frame(0.0)), _small(F.frame(0.5)); mv = float(np.abs(f0 - f5).mean())
    R.add('OK' if mv >= 1.5 else 'FAIL', 'short', f'picture change in the first 0.5 s: {mv:.1f} (needs >= 1.5: something must move at frame 0)')
    end = _small(F.frame(T - 1.0 / F.FPS)); lp = float(np.abs(f0 - end).mean())
    R.add('OK' if lp <= 20 else 'WARN', 'short', f'last frame vs first frame difference {lp:.0f} (<= 20 loops cleanly back to frame 0)')
    # captions stay clear: no other text overlaps the caption letters (rows, with a 25 px margin)
    if D.captions:
        hits = {}; t = 0.1
        while t < T:
            with TextRecorder() as rec:
                F.frame(t)
            caps = [it for it in rec.items if it[0].startswith('(caption)')]
            if caps:
                rows = [(Y + np.where(core.any(1))[0].min() - 25, Y + np.where(core.any(1))[0].max() + 25) for _, X, Y, core in caps if core.any()]
                c0, c1 = min(r[0] for r in rows), max(r[1] for r in rows)
                for it in rec.items:
                    name, X, Y, core = it
                    if name.startswith('(caption)') or name == '(kinetic)' or not core.any(): continue
                    ys = np.where(core.any(1))[0]
                    if Y + ys.min() < c1 and Y + ys.max() > c0: hits.setdefault(name, t)
            t += 0.5
        for name, t in hits.items(): R.add('FAIL', 'short', f'"{name[:40]}" overlaps the captions at {t:.1f}s')
        if not hits: R.add('OK', 'short', 'no other text overlaps the captions')

def main(spec, video=None, audio=None, timing=None):
    R = Report(); F = Film(spec, timing=timing)
    check_spec(F, R); check_numbers(F, R); check_credits(F, R); check_captions(F, R)
    if F.layout == 'short': F_PLUG[0] = F.plugins; check_short(F, R)
    if '--fast' not in sys.argv: check_contrast(F, R)
    if video: check_motion(video, R); check_loudness(video, R)
    elif audio: check_loudness(audio, R)
    R.show()
    return 1 if R.fails() else 0
