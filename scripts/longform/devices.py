"""On-screen devices that persist across shots, each configured by the spec (anchors resolved once at load).

  progress   counter (e.g. DISTANCE TO THE CENTRE 27,000 LY) + meter (e.g. NIGHT SKY, DARK .. BLAZING), one keyframe track
  checklist  the video's open questions, shown in windows, answered and ticked live
  steps      "STEP n" cards          verdicts   one-line verdict strip       questions   kinetic question line
  callouts   timed text (number cards, "what this animation shows")
  clock      a running clock with a caption that changes (cold open: "8:00 PM ... AND STILL NO NIGHT")
  sting      the brand sting inside the title card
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
            self.clock = dict(k, b=at(k['to']), fin=tuple(at(v) for v in k['in']), fout=tuple(at(v) for v in k['out']),
                              run=tuple(at(v) for v in k['run']))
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
            if i in ans: put(img, ans[i]['text'], x0 + 500 + dx, y + 4, align='r', op=oi, name='bebas', size=50, weight=None, track=0.04, color=(255, 196, 92))
        return img

    # ---------------------------------------------------------------- step cards, verdicts, questions, callouts
    def step_cards(self, img, t):
        for s in self.steps:
            t0 = s['t0']; dur = s.get('dur', 3.6); out = s.get('out', 3.1)
            if t0 <= t < t0 + dur:
                return K.step_card(img, s['n'], s['title'], s['sub'], t - t0, out_t=(t - t0 - out) if t > t0 + out else None)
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
        k = self.clock
        if not k or t >= k['b']: return img
        o = ramp(t, *k['fin']) * (1 - ramp(t, *k['fout'])); u = ramp(t, *k['run']) ** k.get('curve', 1.0)
        step = k.get('step', 5); mins = int(k['start_min'] + u * k['span_min']) // step * step; hh, mm = (mins // 60) % 24, mins % 60
        stamp = f'{(hh - 1) % 12 + 1}:{mm:02d} {"PM" if hh >= 12 else "AM"}'
        put(img, stamp, A.W - 70, 60, align='r', op=o, name='bebas', size=84, weight=None, color=(255, 236, 205))
        thr, before, after = k['caption']
        put(img, after if u > thr else before, A.W - 72, 158, align='r', op=o, size=26, weight=500, track=0.24,
            color=(150, 214, 255) if u > thr else (220, 220, 228))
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
