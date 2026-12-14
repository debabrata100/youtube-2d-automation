"""On-screen devices that persist across shots, each configured by the spec (anchors resolved once at load).

  progress   counter (e.g. DISTANCE TO THE CENTRE 27,000 LY) + meter (e.g. NIGHT SKY, DARK .. BLAZING), one keyframe track
  checklist  the video's open questions, shown in windows, answered and ticked live
  steps      "STEP n" cards          verdicts   one-line verdict strip       questions   kinetic question line
  callouts   timed text (number cards, "what this animation shows")
  clock      a running clock with a caption that changes (cold open: "8:00 PM ... AND STILL NO NIGHT")
  sting      the brand sting inside the title card
  dualclock  (windows [[on_a, on_b, off_a, off_b], ...] or on/off) two clocks side by side (e.g. YOU / EARTH) whose elapsed times follow keyframes, with the gap and a row
             of chapter tiles (YEAR · MONTH · ... · STEP) that light up and keep each chapter's result
Each draw function takes (img, t) and returns the frame; all text goes through api.put (dark halo, readable).
"""
import numpy as np, cv2
from longform import api as A
from longform.api import put, ramp, ease
from longform import kinetic as K


def _xy(v, size):
    """x/y given in pixels, or as "50%" of the canvas side."""
    if isinstance(v, str) and v.endswith('%'): return size * float(v[:-1]) / 100
    return float(v)


class Devices:
    def __init__(self, spec, tl):
        self.tl = tl; at = tl.at; d = spec or {}
        p = d.get('progress')
        self.progress = None
        if p:
            keys = [(at(k[0]), k[1], k[2]) for k in p['keys']]
            self.progress = dict(p, ts=[k[0] for k in keys], vals=[k[1] for k in keys], levels=[k[2] for k in keys],
                                 on=[at(x) for x in p['on']], off=[at(x) for x in p['off']])
        c = d.get('checklist')
        self.check = None
        if c:
            self.check = dict(c, windows=[(at(w[0]), at(w[1]), w[2]) for w in c['windows']],
                              answers=[dict(a, frm=at(a['from']), tick=(at(a['tick'][0]), at(a['tick'][1]))) for a in c.get('answers', [])])
        self.steps = [dict(s, t0=at(s['at'])) for s in d.get('steps', [])]
        self.verdicts = [dict(v, a=at(v['from']), b=at(v['to'])) for v in d.get('verdicts', [])]
        self.questions = [dict(q, a=at(q['from']), b=at(q['to']), t0=at(q.get('start', q['from']))) for q in d.get('questions', [])]
        self.callouts = []
        for c_ in d.get('callouts', []):
            x = dict(c_, a=at(c_['from']), b=at(c_['to']))
            x['fin'] = tuple(at(v) for v in c_['in']) if 'in' in c_ else None
            x['fout'] = tuple(at(v) for v in c_['out']) if 'out' in c_ else None
            self.callouts.append(x)
        k = d.get('clock'); self.clock = None
        if k:
            self.clock = dict(k, b=at(k['to']), fin=tuple(at(v) for v in k['in']) if 'in' in k else None,
                              fout=tuple(at(v) for v in k['out']) if 'out' in k else None, run=tuple(at(v) for v in k['run']))
        self.captions = d.get('captions'); self.cues = []
        self.pointer = d.get('pointer')
        q = d.get('dualclock'); self.dual = None
        if q:
            wins = q.get('windows') or [list(q['on']) + (list(q['off']) if 'off' in q else [])]
            self.dual = dict(q, wins=[[at(x) for x in w] for w in wins],
                             on=[at(x) for x in wins[0][:2]], off=[at(x) for x in wins[0][2:]] if len(wins[0]) > 2 else None,
                             keys=[(at(k[0]), float(k[1]), float(k[2]), len(k) > 3 and k[3] == 'reset') for k in q['keys']],
                             tiles=[dict(c, t0=at(c['at']), tr=at(c['reveal']) if 'reveal' in c else None) for c in q.get('tiles', [])])
        s = d.get('sting'); self.sting = None
        if s:
            self.sting = dict(s, a=at(s['from']), b=at(s['to']), fout=tuple(at(v) for v in s['out']), wipe=at(s['wipe']))

    # ---------------------------------------------------------------- progress: counter + meter
    def stage(self, t):
        p = self.progress
        return float(np.interp(t, p['ts'], p['vals'])), float(np.interp(t, p['ts'], p['levels']))

    def progress_draw(self, img, t, hud=True):
        p = self.progress
        if not p: return img
        op = ramp(t, *p['on']) * (1 - ramp(t, *p['off'])) * (1.0 if hud else 0.0)
        if op <= 0: return img
        d, b = self.stage(t); c = p['counter']
        put(img, c['title'], 64, 52, op=op * .9, size=24, weight=500, track=0.16, color=(230, 230, 236))
        r = c.get('round', 1); num = f"{int(round(d / r) * r):,} {c['unit']}" if d > 0.5 else c.get('zero', f"0 {c['unit']}")
        put(img, num, 64, 96, op=op, name='bebas', size=76, weight=None, track=0.04)
        m = p.get('meter')
        if not m: return img
        W = A.W; x1, y = W - 64, 64; w = 300; x0 = x1 - w
        put(img, m['title'], x1, 52, align='r', op=op * .9, size=24, weight=500, track=0.16, color=(230, 230, 236))
        ov = img.copy()
        cv2.rectangle(ov, (x0, y + 36), (x1, y + 50), (40, 34, 30), -1, cv2.LINE_AA)
        g = np.linspace(0, 1, w)[None, :, None]; bar = (np.array([60, 45, 30]) * (1 - g) + np.array([215, 240, 255]) * g).astype(np.uint8)
        fill = int(w * b); ov[y + 36:y + 50, x0:x0 + fill] = np.repeat(bar[:, :fill], 14, axis=0)
        cv2.rectangle(ov, (x0, y + 36), (x1, y + 50), (200, 200, 205), 1, cv2.LINE_AA)
        img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0)
        lab = next(s for lim, s in m['labels'] if b < lim)
        return put(img, lab, x1, y + 64, align='r', op=op * .85, size=22, weight=500, track=0.14, color=(255, 214, 150))

    # ---------------------------------------------------------------- checklist
    def checklist(self, img, t):
        c = self.check
        if not c: return img
        for a0, a1, hl in c['windows']:
            if a0 - .4 <= t <= a1 + .4: break
        else: return img
        op = ramp(t, a0, a0 + .35) * (1 - ramp(t, a1, a1 + .35))
        if op <= 0: return img
        ans = {a['q']: a for a in c['answers'] if t >= a['frm']}
        x0, y0 = c.get('x', 64), c.get('y', 300); row = c.get('row', 96); amber = (92, 196, 255)
        for i, q in enumerate(c['questions']):
            oi = op * ramp(t, a0 + .1 * i, a0 + .1 * i + .3); dx = int((1 - ease(ramp(t, a0 + .1 * i, a0 + .1 * i + .4))) * -300)
            if oi <= 0: continue
            y = y0 + i * row; hl_i = (hl == i)
            ov = img.copy(); cv2.rectangle(ov, (x0 - 24 + dx, y - 14), (x0 + 520 + dx, y + 66), (0, 0, 0), -1)
            img[:] = cv2.addWeighted(ov, .45 * oi, img, 1 - .45 * oi, 0)
            col = amber if hl_i else (255, 255, 255)
            ov = img.copy(); cv2.rectangle(ov, (x0 + dx, y + 6), (x0 + 44 + dx, y + 50), col, 4, cv2.LINE_AA)
            if i in ans:   # tick
                k = ramp(t, *ans[i]['tick'])
                if k > 0:
                    p1, p2, p3 = (x0 + 8 + dx, y + 28), (x0 + 20 + dx, y + 42), (x0 + 40 + dx, y + 12)
                    cv2.line(ov, p1, p2, amber, 6, cv2.LINE_AA); cv2.line(ov, p2, p3, amber, 6, cv2.LINE_AA)
            img[:] = cv2.addWeighted(ov, oi, img, 1 - oi, 0)
            put(img, q, x0 + 70 + dx, y + 4, op=oi, name='bebas', size=50, weight=None, track=0.04, color=(255, 214, 150) if hl_i else (255, 255, 255))
            if i in ans: put(img, ans[i]['text'], x0 + c.get('ans_x', 500) + dx, y + 4, align=c.get('ans_align', 'r'), op=oi, name='bebas', size=50, weight=None, track=0.04, color=(255, 196, 92))
        return img

    # ---------------------------------------------------------------- step cards, verdicts, questions, callouts
    def step_cards(self, img, t):
        for s in self.steps:
            t0 = s['t0']; dur = s.get('dur', 3.6); out = s.get('out', 3.1)
            if t0 <= t < t0 + dur:
                return K.step_card(img, s['n'], s['title'], s['sub'], t - t0, out_t=(t - t0 - out) if t > t0 + out else None, word=s.get('word', 'STEP'))
        return img

    def verdict(self, img, t):
        for v in self.verdicts:
            if v['a'] <= t < v['b']:
                op = ramp(t, v['a'], v['a'] + .4) * (1 - ramp(t, v['b'] - .4, v['b']))
                return K.draw_line(img, v['text'], t - v['a'], name='oswald', size=40, y=v.get('y', 962), weight=500, track=0.08, stagger=0.008,
                                   dur=0.4, rise=0.2, opacity=op, glow=0, accent=tuple(v.get('accent', ())))
        return img

    def question(self, img, t):
        for q in self.questions:
            if q['a'] <= t < q['b']:
                img = K.question(img, q['text'], t - q['t0'], y=q.get('y', 880), accent=tuple(q.get('accent', ())))
        return img

    def callout(self, img, t):
        for c in self.callouts:
            if c['a'] <= t < c['b']:
                op = (ramp(t, *c['fin']) if c['fin'] else 1.0) * ((1 - ramp(t, *c['fout'])) if c['fout'] else 1.0)
                st = dict(c.get('style', {}))
                if 'color' in st: st['color'] = tuple(st['color'])
                put(img, c['text'], _xy(c['x'], A.W), _xy(c['y'], A.H), align=c.get('align', 'c'), op=op, **st)
        return img

    # ---------------------------------------------------------------- cold-open devices
    def clock_draw(self, img, t):
        """A running clock with a caption that switches (e.g. TONIGHT -> AND STILL NO NIGHT). Position, size and fades
        come from the spec (defaults: top-right, long-video cold open)."""
        k = self.clock
        if not k or t >= k['b']: return img
        o = (ramp(t, *k['fin']) if k['fin'] else 1.0) * ((1 - ramp(t, *k['fout'])) if k['fout'] else 1.0)
        u = ramp(t, *k['run']) ** k.get('curve', 1.0)
        step = k.get('step', 5); mins = int(k['start_min'] + u * k['span_min']) // step * step; hh, mm = (mins // 60) % 24, mins % 60
        stamp = f'{(hh - 1) % 12 + 1}:{mm:02d} {"PM" if hh >= 12 else "AM"}'
        x = _xy(k['x'], A.W) if 'x' in k else A.W - 70; al = k.get('align', 'r')
        put(img, stamp, x, k.get('y', 60), align=al, op=o, name='bebas', size=k.get('size', 84), weight=None, color=(255, 236, 205))
        thr, before, after = k['caption']; cols = [tuple(c) for c in k.get('caption_colors', [[220, 220, 228], [150, 214, 255]])]
        put(img, after if u > thr else before, (_xy(k['x'], A.W) if 'x' in k else A.W - 72), k.get('caption_y', 158), align=al, op=o,
            size=k.get('caption_size', 26), weight=500, track=k.get('caption_track', 0.24), color=cols[1] if u > thr else cols[0])
        return img

    # ---------------------------------------------------------------- dual clock (time dilation)
    @staticmethod
    def fmt_dur(s):
        """Elapsed seconds as a short readable stamp: 0.01 S, 5.5 S, 2.7 MIN, 10 H, 3 DAYS, 56 YEARS, 10,000 YEARS."""
        a = abs(s); Y = 365.25 * 86400
        if a < 0.995: return f'{a:.2f} S' if a >= 0.01 or a == 0 else f'{a:.3f} S'
        if a < 60: return f'{a:.1f} S' if a < 10 else f'{a:.0f} S'
        if a < 3600: return f'{a / 60:.1f} MIN' if a < 600 else f'{a / 60:.0f} MIN'
        if a < 2 * 86400: return f'{a / 3600:.1f} H' if a < 36000 else f'{a / 3600:.0f} H'
        if a < 2 * Y: return f'{a / 86400:,.0f} DAYS'
        return f'{a / Y:,.0f} YEARS' if a < 1e5 * Y else f'{a / Y:,.3g} YEARS'

    def dual_values(self, t):
        """(you, earth) elapsed seconds at time t. Keys [anchor, you, earth] are interpolated in log space (huge jumps
        feel like an accelerating fast-forward); a key [anchor, you, earth, "reset"] starts a new trip: the clocks
        jump there instead of sliding back."""
        K = self.dual['keys']; seg = [K[0]]
        for k in K[1:]:
            if k[3] and k[0] <= t: seg = [k]
            elif k[3]: break
            else: seg.append(k)
        ts = [k[0] for k in seg]
        def f(vals):
            if len(ts) == 1: return vals[0]
            lv = np.log10(np.asarray(vals) + 1e-3)
            return float(10 ** np.interp(t, ts, lv) - 1e-3)
        return max(0.0, f([k[1] for k in seg])), max(0.0, f([k[2] for k in seg]))

    def _dial(self, img, cx, cy, r, value, rate, col, op):
        """Analog dial; the hand turns with the value in its current unit, and trails when the clock races."""
        a = abs(value); Y = 365.25 * 86400
        for lim, per in ((60, 60), (3600, 3600), (86400, 43200), (2 * Y, 86400 * 30), (1e4 * Y, 100 * Y), (1e99, 1e4 * Y)):
            if a < lim: break
        ang = 2 * np.pi * (a % per) / per - np.pi / 2
        ov = img.copy()
        cv2.circle(ov, (int(cx), int(cy)), int(r), (20, 16, 14), -1, cv2.LINE_AA)
        col = tuple(col[::-1])                                     # colours are given as RGB, like the labels; cv2 draws BGR
        cv2.circle(ov, (int(cx), int(cy)), int(r), col, 3, cv2.LINE_AA)
        for k in range(12):
            q = 2 * np.pi * k / 12; cv2.line(ov, (int(cx + .82 * r * np.cos(q)), int(cy + .82 * r * np.sin(q))),
                                            (int(cx + .94 * r * np.cos(q)), int(cy + .94 * r * np.sin(q))), (200, 200, 205), 2, cv2.LINE_AA)
        trail = int(np.clip(np.log10(1 + rate), 0, 6))            # rate = this clock's seconds per film second
        for j in range(trail, -1, -1):
            q = ang - j * 0.35; w = 0.25 + 0.75 * (j == 0)
            c2 = tuple(int(v * w) for v in col)
            cv2.line(ov, (int(cx), int(cy)), (int(cx + .78 * r * np.cos(q)), int(cy + .78 * r * np.sin(q))), c2, 4 if j == 0 else 3, cv2.LINE_AA)
        cv2.circle(ov, (int(cx), int(cy)), 6, col, -1, cv2.LINE_AA)
        img[:] = cv2.addWeighted(ov, op, img, 1 - op, 0)

    def dual_draw(self, img, t):
        q = self.dual
        if not q or t < q['wins'][0][0]: return img
        op = max(ramp(t, w[0], w[1]) * ((1 - ramp(t, w[2], w[3])) if len(w) > 2 else 1.0) for w in q['wins'])   # one or more on-screen windows
        if op <= 0: return img
        you, earth = self.dual_values(t); y1, e1 = self.dual_values(t + 1 / 30)
        W = A.W; cy = q.get('y', 120); gap = q.get('gap', 430); r = q.get('r', 54); cx = _xy(q.get('x', '50%'), W)
        labs = q.get('labels', ['YOU', 'EARTH']); cols = [tuple(c) for c in q.get('colors', [[150, 214, 255], [255, 214, 150]])]
        for i, (v, rate) in enumerate(((you, (y1 - you) * 30), (earth, (e1 - earth) * 30))):
            x = cx + (i - .5) * gap
            self._dial(img, x, cy, r, v, rate, cols[i], op)
            al = 'r' if i == 0 else 'l'; tx = x - r - 22 if i == 0 else x + r + 22
            put(img, labs[i], tx, cy - 50, align=al, op=op * .9, size=24, weight=500, track=0.2, color=cols[i])
            put(img, self.fmt_dur(v), tx, cy - 18, align=al, op=op, name='bebas', size=64, weight=None, track=0.03)
        d = earth - you
        if q.get('show_gap', True) and abs(d) > 1e-3:
            put(img, ('EARTH AHEAD BY ' if d > 0 else 'YOU AHEAD BY ') + self.fmt_dur(d), cx, cy + r + 30, align='c', op=op * .95,
                size=26, weight=500, track=0.14, color=(255, 214, 150))
        tiles = q['tiles']
        if tiles:
            n = len(tiles); tw = q.get('tile_w', 128); ty = q['tile_y'] if 'tile_y' in q else cy + r + 104; x0 = cx - tw * n / 2   # under the clocks, clear of credits
            for j, c in enumerate(tiles):
                lit = t >= c['t0']; cur = lit and (j == n - 1 or t < tiles[j + 1]['t0'])
                o = op * (1.0 if cur else .75 if lit else .35); xx = x0 + tw * (j + .5)
                ov = img.copy(); cv2.rectangle(ov, (int(xx - tw / 2 + 6), int(ty - 34)), (int(xx + tw / 2 - 6), int(ty + 30)),
                                               (255, 214, 150) if cur else (60, 52, 46), 2 if cur else 1, cv2.LINE_AA)
                img[:] = cv2.addWeighted(ov, o, img, 1 - o, 0)
                put(img, c['title'], xx, ty - 26, align='c', op=o, size=20, weight=500, track=0.16, color=(255, 214, 150) if cur else (225, 225, 232))
                if lit and c.get('result') and ((c['tr'] is not None and t >= c['tr']) or (c['tr'] is None and not cur)):
                    put(img, c['result'], xx, ty + 2, align='c', op=o, name='bebas', size=30, weight=None, color=(255, 255, 255))
        return img

    def sting_draw(self, img, t):
        s = self.sting
        if not s or not (s['a'] <= t < s['b']): return img
        W = A.W; o = ramp(t, s['a'], s['a'] + .5) * (1 - ramp(t, *s['fout'])); sw = ramp(t, s['a'], s['wipe'])
        y = s.get('y', 752); half = s.get('half', 330); ln = s.get('rule', 180); col = (150, 214, 255)
        ov = img.copy(); cv2.line(ov, (int(W / 2 - half), y + 20), (int(W / 2 - half + ln * sw), y + 20), col, 2, cv2.LINE_AA)
        cv2.line(ov, (int(W / 2 + half), y + 20), (int(W / 2 + half - ln * sw), y + 20), col, 2, cv2.LINE_AA)
        img = cv2.addWeighted(ov, o, img, 1 - o, 0)
        put(img, s['text'], W / 2, y, align='c', op=o, name='bebas', size=46, weight=None, track=0.42, color=col)
        return img

    # ---------------------------------------------------------------- Shorts: burned-in captions, end pointer
    def caption_cues(self, film):
        """Caption chunks of 1-3 words (a chunk also ends at punctuation, or after 2 long words), timed by the voice
        alignment; the first one is on screen from frame 0. Needs the Short's cut plan (t0, a) per line."""
        c = self.captions; out = []
        for k, L in enumerate(film.timing['lines']):
            txt = film.lines[k]['text']; start = txt.find(L['word']) if L.get('word') else 0
            words = []; j0 = start
            for w in txt[start:].split(' '):
                j = txt.find(w, j0); j0 = j + len(w)
                if 't0' in L: tw = L['t0'] + (L['src_start'] + L['cofs'][min(j, len(L['cofs']) - 1)] - L['a'])    # cut from a long take
                elif L.get('cofs'): tw = L['start'] + L['cofs'][min(j, len(L['cofs']) - 1)]                  # its own take
                else: tw = L['start'] + (L['end'] - L['start']) * j / len(txt)                                # estimated timing
                words.append((w, tw))
            cur = []
            for (w, t) in words:
                cur.append((w, t))
                if len(cur) == c.get('max_words', 3) or w[-1] in ',.?:!' or (len(cur) == 2 and len(''.join(x for x, _ in cur)) > 12):
                    out.append(cur); cur = []
            if cur: out.append(cur)
        res = []
        for n, ch in enumerate(out):
            a = 0.0 if n == 0 else ch[0][1]; b = out[n + 1][0][1] if n + 1 < len(out) else a + 1.2
            res.append((a, min(b, a + c.get('max_hold', 2.2)), ' '.join(w for w, _ in ch)))
        self.cues = res; self.keys = set(k.lower() for k in c.get('keys', []))
        return res

    def caption_draw(self, img, t):
        c = self.captions
        if not c: return img
        VW, VH = A.W, A.H; gold = tuple(c.get('key_color', [90, 190, 255]))
        for (a, b, text) in self.cues:
            if a - .02 <= t < b:
                words = text.upper().split(' '); x = VW / 2; y = c.get('y', 1330)
                spr = [A.sprite(w, name='bebas', size=c.get('size', 112), weight=None, track=0.02,
                                color=gold if w.strip(',.?:!').lower() in self.keys else (255, 255, 255)) for w in words]
                gap = c.get('gap', 26); tw = sum(s_[0].shape[1] for s_ in spr) + gap * (len(spr) - 1); xx = x - tw / 2
                sh = np.zeros_like(img)
                for (s_, dx, dy) in spr:
                    h, w = s_.shape[:2]; Y = int(y + dy); X = int(xx)
                    if 0 <= Y and Y + h <= VH and 0 <= X and X + w <= VW:
                        sh[Y:Y + h, X:X + w] = np.maximum(sh[Y:Y + h, X:X + w], (s_[..., 3:4] * 255).astype(np.uint8).repeat(3, 2))
                    xx += w + gap
                sh = cv2.GaussianBlur(sh, (0, 0), 9)
                if A.TEXT_ADAPTIVE:      # brighter background -> stronger, wider dark backing (0 extra on a dark sky)
                    rows = np.where(sh.max((1, 2)) > 8)[0]
                    under = cv2.cvtColor(img[rows.min():rows.max() + 1], cv2.COLOR_BGR2GRAY) if len(rows) else np.zeros((1, 1), np.uint8)
                    k = min(1.0, max(0.0, (float(np.percentile(under, 85)) - 40) / 100))
                    if k > 0.01:
                        wide = cv2.GaussianBlur(cv2.resize(sh, (VW // 4, VH // 4), interpolation=cv2.INTER_AREA), (0, 0), 6)
                        wide = cv2.resize(np.clip(wide.astype(np.float32) * 2.2, 0, 255), (VW, VH), interpolation=cv2.INTER_LINEAR)
                        img = cv2.subtract(img, (wide * .55 * k).astype(np.uint8))
                    img = cv2.subtract(img, (sh.astype(np.float32) * min(1.0, .85 + .3 * k)).astype(np.uint8))
                else:
                    img = cv2.subtract(img, (sh.astype(np.float32) * .85).astype(np.uint8))
                xx = x - tw / 2
                for (s_, dx, dy) in spr:
                    h, w = s_.shape[:2]; Y = int(y + dy); X = int(xx)
                    if 0 <= Y and Y + h <= VH and 0 <= X and X + w <= VW:
                        al = s_[..., 3:4]; roi = img[Y:Y + h, X:X + w].astype(np.float32); img[Y:Y + h, X:X + w] = (roi * (1 - al) + s_[..., :3] * al).astype(np.uint8)
                        if A.TEXT_LOG is not None: A.TEXT_LOG.append((text, X, Y, (s_[..., 3] > .9) & (s_[..., :3].max(2) > 60)))
                    xx += w + gap
                break
        return img

    def pointer_draw(self, img, t, total):
        """A quiet pointer to the Related-video link in the last seconds (no voice, so the loop stays clean)."""
        p = self.pointer
        if not p or t < total - p.get('seconds', 2.0): return img
        sec = p.get('seconds', 2.0); o = ramp(t, total - sec, total - sec + .3) * .9; col = (255, 236, 205)
        put(img, p['text'], p.get('x', 64), p.get('y', 1505), align='l', op=o, name='bebas', size=p.get('size', 58), weight=None, color=col)
        ax, ay0, ay1 = p.get('arrow', [110, 1585, 1655])
        ov = img.copy(); cv2.arrowedLine(ov, (ax, ay0), (ax, ay1), col, 7, cv2.LINE_AA, tipLength=.45)
        return cv2.addWeighted(ov, o, img, 1 - o, 0)
