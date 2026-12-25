"""GPU version of gview.render (OpenGL 4.1 core, works on macOS): smooth galaxy light as multi-level
gaussian splats, sparse resolved stars, and dust absorption from a depth-binned optical-depth grid.
Same inputs/outputs as gal.render (returns img, stars as float32 H x W x 3)."""
import os, sys, math, numpy as np, cv2, moderngl

TEXW = 4096
VS_COMMON = r'''
#version 410 core
uniform sampler2D tpos;   // xyz, h
uniform sampler2D tcol;   // rgb, kind
uniform int texw, nsub;
uniform vec3 C, fw, rt, up; uniform float f, cx, cy, znear;
uniform float W, H;
uint hsh(uint x){ x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }
float u01(inout uint s){ s = hsh(s + 0x9e3779b9u); return float(s >> 8) * (1.0/16777216.0); }
float gn(inout uint s){ float a = u01(s) + 1e-7, b = u01(s); return sqrt(-2.0*log(a)) * cos(6.2831853*b); }
vec4 fetch(sampler2D t, int i){ return texelFetch(t, ivec2(i % texw, i / texw), 0); }
const vec2 CORN[6] = vec2[](vec2(-1,-1), vec2(1,-1), vec2(1,1), vec2(-1,-1), vec2(1,1), vec2(-1,1));
'''

VS_GLOW = VS_COMMON + r'''
uniform int level; uniform float gss, sgmax, zglow, gain, zmin, zmax; uniform int nb;
uniform sampler2D ttau; uniform float tw, th;  // cumulative optical depth: tiles stacked vertically
out vec2 q; out vec3 c;
void main(){
  int pid = gl_InstanceID / nsub, sub = gl_InstanceID % nsub;
  vec4 P = fetch(tpos, pid); vec4 K = fetch(tcol, pid);
  uint s = hsh(uint(pid) * 2654435761u + 3u + uint(sub) * 7919u);
  vec3 p = P.xyz + vec3(gn(s), gn(s), gn(s)) * P.w;
  vec3 d = p - C; float z = dot(d, fw);
  gl_Position = vec4(9, 9, 9, 1); q = vec2(0); c = vec3(0);
  if (z < znear || z < zglow) return;
  float x = cx + f * dot(d, rt) / z, y = cy - f * dot(d, up) / z;
  if (x < -400.0 || y < -400.0 || x > W + 400.0 || y > H + 400.0) return;
  float sg = max(P.w * f / z * gss, .6); sg = min(sg, sgmax);
  int L = 0; float sL = sg; while (sL > 4.0 && L < 6) { L++; sL *= .5; }
  if (L != level) return;
  sL = max(sL, .6);
  float sc = 1.0 / float(1 << L); float lw = W * sc, lh = H * sc;
  float flux = 1.0 / (z*z) / float(nsub) * .75 * sc * sc * gain;
  // dust transmission at the splat's centre
  float u = clamp(log(z/zmin)/log(zmax/zmin), 0.0, .9999); int b = int(u * float(nb));
  vec2 tc = vec2(x * .25 / tw, (float(b) * th + y * .25) / (th * float(nb)));
  float tau = texture(ttau, tc).r;
  c = K.rgb * flux * exp(-tau * vec3(.75, 1.0, 1.35));
  vec2 cr = CORN[gl_VertexID]; q = cr * 3.0;
  vec2 pix = vec2(x, y) * sc + cr * 3.0 * sL;
  gl_Position = vec4(pix.x / lw * 2.0 - 1.0, pix.y / lh * 2.0 - 1.0, 0, 1);
  c /= (6.2831853 * sL * sL);
}'''
VS_GLOW_A = VS_COMMON + r"""
// all glow levels in ONE pass: each splat is a point sprite drawn into its level's strip of a tall atlas
uniform float gss, sgmax, zglow, gain, zmin, zmax, PAD, AW, AH; uniform int nb, NLM;
uniform sampler2D ttau; uniform float tw, th;
out vec3 c;
void main(){
  int pid = gl_VertexID / nsub, sub = gl_VertexID % nsub;
  vec4 P = fetch(tpos, pid); vec4 K = fetch(tcol, pid);
  uint s = hsh(uint(pid) * 2654435761u + 3u + uint(sub) * 7919u);
  vec3 p = P.xyz + vec3(gn(s), gn(s), gn(s)) * P.w;
  vec3 d = p - C; float z = dot(d, fw);
  gl_Position = vec4(9, 9, 9, 1); gl_PointSize = 1.0; c = vec3(0);
  if (z < znear || z < zglow) return;
  float x = cx + f * dot(d, rt) / z, y = cy - f * dot(d, up) / z;
  if (x < -400.0 || y < -400.0 || x > W + 400.0 || y > H + 400.0) return;
  float sg = max(P.w * f / z * gss, .6); sg = min(sg, sgmax);
  int L = 0; float sL = sg; while (sL > 4.0 && L < 6) { L++; sL *= .5; }
  if (L >= NLM) return;
  sL = max(sL, .6);
  float sc = 1.0 / float(1 << L);
  float y0 = 0.0; for (int k = 0; k < L; k++) y0 += floor(H / float(1 << k)) + PAD;
  float flux = 1.0 / (z*z) / float(nsub) * .75 * sc * sc * gain;
  float u = clamp(log(z/zmin)/log(zmax/zmin), 0.0, .9999); int b = int(u * float(nb));
  vec2 tc = vec2(x * .25 / tw, (float(b) * th + y * .25) / (th * float(nb)));
  float tau = texture(ttau, tc).r;
  float ps = min(6.0 * sL, 64.0);
  c = K.rgb * flux * exp(-tau * vec3(.75, 1.0, 1.35)) / (6.2831853 * sL * sL) * (6.0 * sL / ps) * (6.0 * sL / ps);
  gl_PointSize = ps;
  vec2 pix = vec2(x * sc, y0 + y * sc);
  gl_Position = vec4(pix.x / AW * 2.0 - 1.0, pix.y / AH * 2.0 - 1.0, 0, 1);
}"""
FS_GLOW_A = r"""
#version 410 core
in vec3 c; out vec4 o;
void main(){ vec2 q = (gl_PointCoord * 2.0 - 1.0) * 3.0; float r2 = dot(q, q); if (r2 > 9.0) discard; o = vec4(c * exp(-.5 * r2), 1); }"""

FS_GLOW = r'''
#version 410 core
in vec2 q; in vec3 c; out vec4 o;
void main(){ float r2 = dot(q, q); if (r2 > 9.0) discard; o = vec4(c * exp(-.5 * r2), 1); }'''

VS_PTS = VS_COMMON + r'''
uniform float pointfrac, pnear, zglow, gain, zmin, zmax, ptmin; uniform int nb;
uniform sampler2D ttau; uniform float tw, th;
out vec2 q; out vec3 c;
void main(){
  int pid = gl_InstanceID / nsub, sub = gl_InstanceID % nsub;
  vec4 P = fetch(tpos, pid); vec4 K = fetch(tcol, pid);
  uint s = hsh(uint(pid) * 2654435761u + 3u + uint(sub) * 7919u);
  vec3 p = P.xyz + vec3(gn(s), gn(s), gn(s)) * P.w;
  vec3 d = p - C; float z = dot(d, fw);
  gl_Position = vec4(9, 9, 9, 1); q = vec2(0); c = vec3(0);
  if (z < znear) return;
  bool nearp = z < zglow; float pf = nearp ? pnear : pointfrac;
  uint s2 = hsh(uint(pid) * 40503u + uint(sub) * 977u + 11u);
  if (u01(s2) >= pf) return;
  float flux = 1.0 / (z*z) / float(nsub);
  if (flux * (K.r + K.g + K.b) <= ptmin) return;
  float x = cx + f * dot(d, rt) / z, y = cy - f * dot(d, up) / z;
  if (x < -2.0 || y < -2.0 || x > W + 2.0 || y > H + 2.0) return;
  float m = 1.0 / pf * (.3 + 1.4 * u01(s2));
  float u = clamp(log(z/zmin)/log(zmax/zmin), 0.0, .9999); int b = int(u * float(nb));
  vec2 tc = vec2(x * .25 / tw, (float(b) * th + y * .25) / (th * float(nb)));
  float tau = texture(ttau, tc).r;
  c = K.rgb * flux * m * gain * exp(-tau * vec3(.75, 1.0, 1.35));
  vec2 cr = CORN[gl_VertexID]; q = cr;
  vec2 pix = vec2(x, y) + cr * 1.0;
  gl_Position = vec4(pix.x / W * 2.0 - 1.0, pix.y / H * 2.0 - 1.0, 0, 1);
}'''
FS_PTS = r'''
#version 410 core
in vec2 q; in vec3 c; out vec4 o;
void main(){ vec2 w = 1.0 - abs(q); o = vec4(c * w.x * w.y, 1); }'''

VS_DUST = VS_COMMON + r'''
uniform float zmin, zmax, tw, th, gain; uniform int nb;
out vec2 q; out float a;
void main(){
  int pid = gl_InstanceID / nsub, sub = gl_InstanceID % nsub;
  vec4 P = fetch(tpos, pid); vec4 K = fetch(tcol, pid);   // K.r = tau
  uint s = hsh(uint(pid) * 7919u + 17u + uint(sub) * 104729u);
  vec3 p = P.xyz + vec3(gn(s), gn(s), gn(s)) * P.w * .5;
  vec3 d = p - C; float z = dot(d, fw);
  gl_Position = vec4(9, 9, 9, 1); q = vec2(0); a = 0.0;
  if (z < znear) return;
  float x = (cx + f * dot(d, rt) / z) * .25, y = (cy - f * dot(d, up) / z) * .25;
  if (x < -80.0 || y < -80.0 || x > tw + 80.0 || y > th + 80.0) return;
  float sg = clamp(P.w * f / z * .25 * .6, .7, 40.0);
  float u = clamp(log(z/zmin)/log(zmax/zmin), 0.0, .9999); int b = int(u * float(nb));
  a = K.r / float(nsub) / (6.2831853 * sg * sg) * (f * f / (z * z)) * .0625;
  vec2 cr = CORN[gl_VertexID]; q = cr * 3.0;
  vec2 pix = vec2(x, y) + cr * 3.0 * sg;
  // keep the splat inside its own tile
  float ty = pix.y; if (ty < 0.0 || ty > th) { }
  gl_Position = vec4(pix.x / tw * 2.0 - 1.0, (float(b) * th + clamp(ty, 0.0, th)) / (th * float(nb)) * 2.0 - 1.0, 0, 1);
}'''
FS_DUST = r'''
#version 410 core
in vec2 q; in float a; out vec4 o;
void main(){ float r2 = dot(q, q); if (r2 > 9.0) discard; o = vec4(a * exp(-.5 * r2), 0, 0, 1); }'''


class GLR:
    def __init__(self):
        kw = {'backend': 'egl'} if sys.platform.startswith('linux') else {}
        self.ctx = moderngl.create_standalone_context(require=410, **kw)
        self.p_glow = self.ctx.program(vertex_shader=VS_GLOW, fragment_shader=FS_GLOW)
        self.p_glow_a = self.ctx.program(vertex_shader=VS_GLOW_A, fragment_shader=FS_GLOW_A)
        self.v_glow_a = self.ctx.vertex_array(self.p_glow_a, [])
        self.p_pts = self.ctx.program(vertex_shader=VS_PTS, fragment_shader=FS_PTS)
        self.p_dust = self.ctx.program(vertex_shader=VS_DUST, fragment_shader=FS_DUST)
        self.v_glow = self.ctx.vertex_array(self.p_glow, [])
        self.v_pts = self.ctx.vertex_array(self.p_pts, [])
        self.v_dust = self.ctx.vertex_array(self.p_dust, [])
        self.fbs = {}
        try:
            t = self.ctx.texture((4, 4), 4, dtype='f4'); fb = self.ctx.framebuffer([t]); fb.use()
            self.ctx.enable(moderngl.BLEND); self.dtype = 'f4'
        except Exception:
            self.dtype = 'f2'

    def _tex4(self, slot, n, fill):
        """A reusable 4-float-per-particle data texture (grows when needed). fill(buf) writes rows [:n]; the rest is zeroed.
        Replaces building, copying and uploading a fresh texture on every call."""
        if not hasattr(self, 'tex4'): self.tex4 = {}
        rows = max(1, (n + TEXW - 1) // TEXW)
        cur = self.tex4.get(slot)
        if cur is None or cur[0].shape[0] < rows * TEXW:
            if cur is not None: cur[1].release()
            cap = int(rows * 1.15) + 1
            t = self.ctx.texture((TEXW, cap), 4, dtype='f4'); t.filter = (moderngl.NEAREST, moderngl.NEAREST)
            cur = (np.zeros((cap * TEXW, 4), np.float32), t); self.tex4[slot] = cur
        buf, t = cur
        v = buf[:rows * TEXW]; fill(v[:n]); v[n:] = 0
        t.write(v, viewport=(0, 0, TEXW, rows))
        return t

    def _tex_data(self, arr4):
        n = len(arr4); rows = (n + TEXW - 1) // TEXW
        buf = np.zeros((rows * TEXW, 4), np.float32); buf[:n] = arr4
        t = self.ctx.texture((TEXW, rows), 4, buf.tobytes(), dtype='f4'); t.filter = (moderngl.NEAREST, moderngl.NEAREST)
        return t

    def _fb(self, key, w, h, comps=4):
        k = (key, w, h)
        if k not in self.fbs:
            t = self.ctx.texture((w, h), comps, dtype=self.dtype); self.fbs[k] = (t, self.ctx.framebuffer([t]))
        return self.fbs[k]

    def _cam(self, prog, cam, W, H):
        v = cam.vec()
        def S(k, x):
            if k in prog: prog[k].value = x
        S('C', tuple(map(float, v[0:3]))); S('fw', tuple(map(float, v[3:6]))); S('rt', tuple(map(float, v[6:9]))); S('up', tuple(map(float, v[9:12])))
        S('f', float(v[12])); S('cx', float(v[13])); S('cy', float(v[14])); S('znear', float(v[15]))
        S('W', float(W)); S('H', float(H)); S('texw', TEXW)

    def render(self, pos, col, h, dpos, dtau, dh, cam, nsub=12, pointfrac=.003, ptmin=0.0, NL=7, gss=1.0,
               sgmax=1e9, zglow=0.0, pnear=0.0, zr=(.05, 3000), NB=24):
        ctx = self.ctx; W, H = cam.W, cam.H; gain = float(os.environ.get('GLGAIN', 1.0))
        tw, th = W // 4, H // 4
        # ---- dust: optical depth per (pixel/4, depth bin), cumulated front to back
        tau_tex = None
        if not len(dpos):            # no dust: skip the depth grid entirely (big saving for the photo-disc layers)
            tau_tex = ctx.texture((1, 1), 1, np.zeros(1, np.float32).tobytes(), dtype='f4')
        else:
            tt, fbt = self._fb('tau', tw, th * NB, 4)
            fbt.use(); fbt.clear(0, 0, 0, 0)
            def f_dp(v): v[:, :3] = dpos; v[:, 3] = dh
            def f_dc(v): v[:, 0] = dtau; v[:, 1:] = 0
            tp = self._tex4('dpos', len(dpos), f_dp); tc = self._tex4('dcol', len(dpos), f_dc)
            pr = self.p_dust; self._cam(pr, cam, W, H)
            pr['tpos'].value = 0; pr['tcol'].value = 1; tp.use(0); tc.use(1)
            for k_, v_ in dict(nsub=6, zmin=zr[0], zmax=zr[1], nb=NB, tw=float(tw), th=float(th)).items():
                if k_ in pr: pr[k_].value = v_
            ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE
            self.v_dust.render(moderngl.TRIANGLES, vertices=6, instances=len(dpos) * 6)
            a = np.frombuffer(tt.read(), np.float16 if self.dtype == 'f2' else np.float32).reshape(th * NB, tw, 4)[:, :, 0].astype(np.float32)
            a = a.reshape(NB, th, tw)
            for _ in range(3): a = np.stack([cv2.blur(x, (3, 3)) for x in a])
            cum = np.cumsum(a, 0) - .5 * a
            tau_tex = ctx.texture((tw, th * NB), 1, cum.reshape(NB * th, tw).astype(np.float32).tobytes(), dtype='f4')
        tau_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        # ---- particle data
        def f_p(v): v[:, :3] = pos; v[:, 3] = h
        def f_c(v): v[:, :3] = col; v[:, 3] = 0
        tp = self._tex4('pos', len(pos), f_p); tc = self._tex4('col', len(pos), f_c)
        tp.use(0); tc.use(1); tau_tex.use(2)
        ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE
        img = np.zeros((H, W, 3), np.float32)
        pr = self.p_glow; self._cam(pr, cam, W, H)
        pr['tpos'].value = 0; pr['tcol'].value = 1; pr['ttau'].value = 2
        for k_, v_ in dict(nsub=nsub, gss=gss, sgmax=min(sgmax, 1e8), zglow=zglow, gain=gain, zmin=zr[0], zmax=zr[1], nb=NB, tw=float(tw), th=float(th)).items():
            if k_ in pr: pr[k_].value = v_
        if os.environ.get('GLATLAS', '1') != '0':
            # one pass for all levels: point sprites into a tall atlas, one strip per level
            PAD = 440; ys = [0]
            for L in range(7): ys.append(ys[-1] + (H >> L) + PAD)
            AW, AH = W, ys[7]
            t, fb = self._fb('atlas', AW, AH); fb.use(); fb.clear(0, 0, 0, 0)
            pa = self.p_glow_a; self._cam(pa, cam, W, H)
            pa['tpos'].value = 0; pa['tcol'].value = 1; pa['ttau'].value = 2
            for k_, v_ in dict(nsub=nsub, gss=gss, sgmax=min(sgmax, 1e8), zglow=zglow, gain=gain, zmin=zr[0], zmax=zr[1], nb=NB, tw=float(tw), th=float(th),
                               PAD=float(PAD), AW=float(AW), AH=float(AH), NLM=int(NL)).items():
                if k_ in pa: pa[k_].value = v_
            self.ctx.enable(moderngl.PROGRAM_POINT_SIZE)
            self.v_glow_a.render(moderngl.POINTS, vertices=len(pos) * nsub)
            dt_ = np.float16 if self.dtype == 'f2' else np.float32
            for L in range(min(NL, 7)):
                lw, lh = max(1, W >> L), max(1, H >> L)
                raw = fb.read(viewport=(0, ys[L], lw, lh), components=3, dtype=self.dtype)
                lv = np.frombuffer(raw, dt_).reshape(lh, lw, 3).astype(np.float32)
                if not lv.any(): continue
                img += lv if L == 0 else cv2.resize(lv, (W, H), interpolation=cv2.INTER_CUBIC if L < 3 else cv2.INTER_LINEAR)
        else:
          for L in range(NL):
            lw, lh = max(1, W >> L), max(1, H >> L)
            t, fb = self._fb(f'L{L}', lw, lh); fb.use(); fb.clear(0, 0, 0, 0)
            pr['level'].value = L
            self.v_glow.render(moderngl.TRIANGLES, vertices=6, instances=len(pos) * nsub)
            lv = np.frombuffer(t.read(), np.float16 if self.dtype == 'f2' else np.float32).reshape(lh, lw, 4)[:, :, :3].astype(np.float32)
            img += lv if L == 0 else cv2.resize(lv, (W, H), interpolation=cv2.INTER_CUBIC if L < 3 else cv2.INTER_LINEAR)
        pr = self.p_pts; self._cam(pr, cam, W, H)
        pr['tpos'].value = 0; pr['tcol'].value = 1; pr['ttau'].value = 2
        for k_, v_ in dict(nsub=nsub, pointfrac=pointfrac, pnear=pnear, zglow=zglow, gain=gain, zmin=zr[0], zmax=zr[1], nb=NB, tw=float(tw), th=float(th), ptmin=ptmin).items():
            if k_ in pr: pr[k_].value = v_
        if pointfrac <= 0 and pnear <= 0:
            st = np.zeros((H, W, 3), np.float32)
        else:
            t, fb = self._fb('pts', W, H); fb.use(); fb.clear(0, 0, 0, 0)
            self.v_pts.render(moderngl.TRIANGLES, vertices=6, instances=len(pos) * nsub)
            st = np.frombuffer(fb.read(components=3, dtype=self.dtype), np.float16 if self.dtype == 'f2' else np.float32).reshape(H, W, 3).astype(np.float32)
        tau_tex.release()
        np.maximum(img, 0, out=img)
        return (img, st) if gain == 1.0 else (img / gain, st / gain)


_R = None


def render(*a, **k):
    global _R
    if _R is None: _R = GLR()
    return _R.render(*a, **k)


# ------------------------------------------------------------------ photo discs (textured meshes)
VS_MESH = r'''
#version 410 core
in vec3 pos; in vec2 uv; in float w; in vec3 nrm;
uniform vec3 C, fw, rt, up; uniform float f, cx, cy, W, H, zn, zf;
out vec2 vuv; out float vw;
void main(){
  vec3 d = pos - C; float z = dot(d, fw);
  float x = f * dot(d, rt), y = -f * dot(d, up);
  float cxz = (cx * z + x) / W * 2.0 - z, cyz = (cy * z + y) / H * 2.0 - z;
  float cz = z * (zf + zn) / (zf - zn) - 2.0 * zf * zn / (zf - zn);
  gl_Position = vec4(cxz, cyz, cz, z);
  float cv = abs(dot(nrm, normalize(d)));
  vw = w / max(cv, .35); vuv = uv;
}'''
FS_MESH = r'''
#version 410 core
in vec2 vuv; in float vw; uniform sampler2D tex; uniform float K; out vec4 o;
void main(){ vec3 c = pow(texture(tex, vuv).rgb, vec3(2.2)); o = vec4(c * K * vw, 1); }'''


def render_mesh(cam, parts, idx, zr=(.05, 3000)):
    """parts: list of (P, uv, w, nrm, tex_uint8_rgb, K). Returns float32 H x W x 3 (same units as the glow image)."""
    global _R
    if _R is None: _R = GLR()
    R = _R; ctx = R.ctx; W, H = cam.W, cam.H
    if not hasattr(R, 'p_mesh'):
        R.p_mesh = ctx.program(vertex_shader=VS_MESH, fragment_shader=FS_MESH); R.mtex = {}; R.ibo = None
    pr = R.p_mesh; v = cam.vec()
    for k, x in dict(C=tuple(map(float, v[0:3])), fw=tuple(map(float, v[3:6])), rt=tuple(map(float, v[6:9])), up=tuple(map(float, v[9:12])),
                     f=float(v[12]), cx=float(v[13]), cy=float(v[14]), W=float(W), H=float(H), zn=float(max(zr[0], .02)), zf=float(zr[1])).items():
        if k in pr: pr[k].value = x
    if R.ibo is None or R.ibo_n != len(idx):
        R.ibo = ctx.buffer(np.ascontiguousarray(idx, np.int32).tobytes()); R.ibo_n = len(idx)
    t, fb = R._fb('mesh', W, H); fb.use(); fb.clear(0, 0, 0, 0)
    ctx.enable(moderngl.BLEND); ctx.blend_func = moderngl.ONE, moderngl.ONE; ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    for gi, (P, uv, w, nrm, tex, K) in enumerate(parts):
        key = id(tex)
        if key not in R.mtex:
            tx = ctx.texture((tex.shape[1], tex.shape[0]), 3, np.ascontiguousarray(tex).tobytes())
            tx.build_mipmaps(); tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); tx.anisotropy = 16.0
            tx.repeat_x = tx.repeat_y = False; R.mtex[key] = tx
        R.mtex[key].use(3); pr['tex'].value = 3; pr['K'].value = float(K)
        vb = ctx.buffer(np.concatenate([P, uv, w[:, None], nrm], 1).astype(np.float32).tobytes())
        va = ctx.vertex_array(pr, [(vb, '3f 2f 1f 3f', 'pos', 'uv', 'w', 'nrm')], R.ibo)
        va.render(moderngl.TRIANGLES); va.release(); vb.release()
    img = np.frombuffer(fb.read(components=3, dtype=R.dtype), np.float16 if R.dtype == 'f2' else np.float32).reshape(H, W, 3).astype(np.float32)
    return img
