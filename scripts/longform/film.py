"""A film = its spec (JSON) + the narration timing + optional shot plug-ins. Builds the shot list and draws any frame.

Spec (see docs/LONGFORM_TOOLKIT.md and episodes/lv1/spec.json):
  canvas {w, h, fps}      assets [folders]      flights {dir, durations {name: {from, to, pad}}}
  timing  path of the timing JSON (written by the sound build)      lines [{section, text, pause, mark}]
  plugins path of a Python module with the video's own shot functions (fn(t, d, **args) -> BGR frame)
  cold    {until, frames, inserts [shot]}: a pre-rendered opening (JPG frames) with optional shots laid over it
  shots   [shot]: {type: still|clip|flight|plugin, from, to, label, credit, xf, hud, ...}
  devices {...}: see devices.py        grade true|false
Times anywhere are anchors (timeline.py): "L9", "E11+0.6", "W11:hangs-0.15", "title", "total", numbers.
"""
import os, sys, json, importlib.util, subprocess, numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from longform import api as A
from longform.api import ramp, ease, blend
from longform.timeline import Timeline, cut_from
from longform.devices import Devices
from longform.grade import grade as _grade


def rpath(p):
    """Spec paths are relative to the repository root unless absolute; $VARS are expanded."""
    p = os.path.expandvars(p)
    return p if os.path.isabs(p) else os.path.join(ROOT, p)


def load_module(path, name='episode_plugins'):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m; spec.loader.exec_module(m); return m


class Film:
    def __init__(self, spec_path, timing=None, assets=None, flights=None, cold_frames=None):
        self.spec_path = spec_path
        self.S = json.load(open(spec_path))
        S = self.S; cv = S.get('canvas', {})
        self.W, self.H, self.FPS = cv.get('w', 1920), cv.get('h', 1080), cv.get('fps', 30)
        self.layout = S.get('layout', 'long')
        if S.get('source'):                       # a Short cut from a long video's narration
            src = json.load(open(rpath(S['source']['spec'])))
            stiming = json.load(open(timing or os.environ.get('LONGFORM_TIMING') or rpath(src['timing'])))
            self.timing, self.lines, self.plan = cut_from(stiming, src['lines'], S['source']['segments'])
        else:
            self.lines = S['lines']; self.plan = None
            tpath = timing or os.environ.get('LONGFORM_TIMING') or rpath(S['timing'])
            self.timing = json.load(open(tpath))
        self.tl = Timeline(self.timing, self.lines)
        roots = [p for p in (assets or os.environ.get('LONGFORM_ASSETS', '')).split(':') if p] + [rpath(p) for p in S.get('assets', [])]
        fl = S.get('flights', {})
        fdir = flights or os.environ.get('LONGFORM_FLIGHTS') or (rpath(fl['dir']) if fl.get('dir') else None)
        A.configure(self.W, self.H, self.FPS, roots, fdir, self.tl)
        at = self.tl.at
        A.FD.clear(); A.FD.update({k: at(v['to']) - at(v['from']) + v.get('pad', 0.0) for k, v in fl.get('durations', {}).items()})
        self.plugins = load_module(rpath(S['plugins'])) if S.get('plugins') else None
        if self.plugins and hasattr(self.plugins, 'setup'): self.plugins.setup(self)
        self.dev = Devices(S.get('devices', {}), self.tl)
        c = S.get('cold')
        self.cold_until = at(c['until']) if c else -1.0
        self.cold_dir = cold_frames or os.environ.get('LONGFORM_COLD') or (rpath(c['frames']) if c else None)
        self.inserts = [self._shot(x, None) for x in (c or {}).get('inserts', [])]
        self.shots = []
        prev = None
        for x in S['shots']:
            s = self._shot(x, prev); self.shots.append(s); prev = s
        self.use_grade = S.get('grade', True)
        self.overlay_fns = [getattr(self.plugins, o['fn']) for o in S.get('devices', {}).get('overlays', [])]
        if self.dev.captions: self.dev.caption_cues(self)
        A.TEXT_ADAPTIVE = S.get('text', {}).get('adaptive', True)

    # ---------------------------------------------------------------- shots
    def _arg(self, v, a):
        if isinstance(v, dict) and 'rel' in v: return self.tl.at(v['rel']) - a      # time inside the shot
        if isinstance(v, dict) and 'at' in v: return self.tl.at(v['at'])            # absolute time
        if isinstance(v, list): return tuple(self._arg(x, a) for x in v)
        return v

    def _shot(self, x, prev):
        at = self.tl.at
        a = at(x['from']) if 'from' in x else prev['b']
        b = at(x['to'])
        kind = x.get('type', 'plugin')
        if kind == 'still':
            z = x.get('zoom', [1.0, 1.1]); c = x.get('centre', [[.5, .5], [.5, .5]])
            f, mx, fit = x['file'], x.get('max', 5200), x.get('fit', 'cover')
            fn = lambda t, d: A.kb(A.still(f, mx), t, d, z[0], z[1], tuple(c[0]), tuple(c[1]), fit=fit)
        elif kind == 'clip':
            kw = {k: x[k] for k in ('start', 'speed', 'zoom', 'cx', 'cy', 'zoom1') if k in x}; f = x['file']
            fn = lambda t, d: A.clip(f, t, **kw)
        elif kind == 'flight':
            st = x.get('start', {}); name = x['name']; sp = x.get('speed', 1.0)
            const = st.get('const', 0.0) + ((a - at(st['since'])) if 'since' in st else 0.0) + st.get('flight_end', 0.0) * A.FD.get(name, 0.0)
            sd = st.get('shot_dur', 0.0)
            fn = lambda t, d: A.flight(name, const + sd * d + sp * t)
        elif kind == 'plugin':
            f = getattr(self.plugins, x['fn']); args = {k: self._arg(v, a) for k, v in x.get('args', {}).items()}
            sh = x.get('shift', 0.0)                       # play the function from a later point: number, or {since: anchor}
            if isinstance(sh, dict): sh = a - at(sh['since'])
            du = x.get('dur')                              # fixed length seen by the function: {from, to} anchors
            du = (at(du['to']) - at(du['from'])) if du else None
            fn = (lambda t, d: f(t + sh, (du if du is not None else d + sh), **args))
            if x.get('wrap'):
                wrap = getattr(self.plugins, x['wrap']); inner = fn; fn = lambda t, d: wrap(inner, t, d)
        else:
            raise ValueError(f'unknown shot type {kind}')
        dk = x.get('darken')
        if dk is not None:
            base = fn; fn = lambda t, d: A.darken(base(t, d), dk)
        dim = x.get('dim_out')                             # [amount, from s before the end, to s before the end]
        if dim is not None:
            base2 = fn; fn = lambda t, d: A.darken(base2(t, d), 1 - dim[0] * ramp(t, d - dim[1], d - dim[2]))
        return dict(a=a, b=b, fn=fn, lab=x.get('label'), cr=x.get('credit'), xf=x.get('xf', .3), hud=x.get('hud', True), spec=x)

    # ---------------------------------------------------------------- frames
    def grade(self, img, t): return _grade(img, t, self.FPS) if self.use_grade else img

    def frame(self, t):
        A.NOW = t
        if self.layout == 'short': return self.frame_short(t)
        if t < self.cold_until:
            f = int(t * self.FPS); p = f'{self.cold_dir}/f_{f:05d}.jpg'
            img = cv2.imread(p) if os.path.exists(p) else np.zeros((self.H, self.W, 3), np.uint8)
            cr = None
            for s in self.inserts:
                if s['a'] <= t < s['b']:
                    u = min(ramp(t, s['a'], s['a'] + .25), 1 - ramp(t, s['b'] - .25, s['b'])); img = blend(img, s['fn'](t - s['a'], s['b'] - s['a']), u); cr = s['cr']
            img = self.overlays(self.grade(img, t), t, None, None, cold=True)
            return A.label(img, cr, 1.0, right=False) if cr else img
        S = self.shots
        cur = [s for s in S if s['a'] <= t < s['b']]
        if not cur: cur = [S[-1]]
        s = cur[0]; img = s['fn'](t - s['a'], s['b'] - s['a'])
        nxt = [n for n in S if n['a'] > s['a'] and abs(n['a'] - s['b']) < 1e-6]
        if nxt and t > s['b'] - s['xf']:   # crossfade into the next shot
            n = nxt[0]; u = (t - (s['b'] - s['xf'])) / s['xf']
            img = blend(img, n['fn'](0, n['b'] - n['a']), ease(u * .5))
        return self.overlays(self.grade(img, t), t, s['lab'], s['cr'], hud=s.get('hud', True))

    def frame_short(self, t):
        """Vertical Short: picture -> grade -> story text (clock, callouts, plug-in overlays) -> what-it-is tag and credit
        (top left, clear of the caption band) -> burned-in captions -> the end pointer."""
        S = self.shots; D = self.dev
        cur = [s for s in S if s['a'] <= t < s['b']] or [S[-1]]
        s = cur[0]; img = s['fn'](t - s['a'], s['b'] - s['a'])
        img = self.grade(img, t)
        img = D.clock_draw(img, t)
        img = D.callout(img, t)
        for f in self.overlay_fns: img = f(img, t)
        hf = self.S.get('hud_from')                       # optional: keep tags and credits off the first seconds
        k = 1.0 if hf is None else ramp(t, hf, hf + .3)
        if s['lab'] and k > 0: img = A.put(img, s['lab'], 60, 70, align='l', op=.85 * k, size=26, weight=500, track=0.12, color=(225, 225, 232))
        if s['cr'] and k > 0: img = A.put(img, s['cr'], 60, 112, align='l', op=.7 * k, size=22, weight=400, track=0.04, color=(205, 205, 212))
        img = D.caption_draw(img, t)
        return D.pointer_draw(img, t, self.tl.total)

    def overlays(self, img, t, lab, cr, cold=False, hud=True):
        img = np.ascontiguousarray(img); D = self.dev
        if not cold:
            D.progress_draw(img, t, hud)
            img = D.step_cards(img, t)
            img = D.verdict(img, t)
            img = D.question(img, t)
            img = D.callout(img, t)
            img = D.dual_draw(img, t)
            for f in self.overlay_fns: img = f(img, t)     # plug-in overlays (e.g. a size bar), landscape too
            img = A.label(img, lab, 1.0)
            img = A.credit(img, cr)
            img = D.sting_draw(img, t)                    # the brand under a title card that is not in a cold open
        img = D.checklist(img, t)
        if cold:
            img = D.clock_draw(img, t)
            img = D.dual_draw(img, t)
            img = D.sting_draw(img, t)
        return img

    # ---------------------------------------------------------------- output
    def render(self, out, a=0.0, b=None, preset='veryfast', crf=19, audio=None):
        """Picture to H.264; with `audio` (a mix WAV), muxed in one pass and loudness-normalised to -14 LUFS (Shorts)."""
        b = self.tl.total if b is None else b
        aud = (['-i', audio, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k'] if audio else [])
        tail = (['-shortest', '-movflags', '+faststart'] if audio else [])
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{self.W}x{self.H}', '-r', str(self.FPS), '-i', '-']
                              + aud + ['-c:v', 'libx264', '-preset', preset, '-crf', str(crf), '-pix_fmt', 'yuv420p'] + tail + [out], stdin=subprocess.PIPE)
        n0, n1 = int(round(a * self.FPS)), int(round(b * self.FPS))
        for f in range(n0, n1):
            ff.stdin.write(self.frame(f / self.FPS).tobytes())
            if (f - n0) % 150 == 0: print('frame', f, '/', n1, flush=True)
        ff.stdin.close(); ff.wait(); print('wrote', out)

    def stills(self, out_dir, times):
        os.makedirs(out_dir, exist_ok=True)
        for v in times: cv2.imwrite(f'{out_dir}/s_{float(v):07.2f}.jpg', self.frame(float(v)), [cv2.IMWRITE_JPEG_QUALITY, 90])
