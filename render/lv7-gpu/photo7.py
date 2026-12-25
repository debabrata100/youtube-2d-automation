"""Photo discs for LV7: real galaxy photos carried by tracer stars (see mesh7.py), drawn as
- a smooth textured sheet where the disc is barely stretched (full photo sharpness),
- warm, fuzzy star clouds where tides stretch or fold it,
- plus each disc's own dust layer, so a disc seen edge-on shows a dark lane instead of a glowing line."""
import os, numpy as np, cv2
import gal, ggl, mesh7

MESHK = float(os.environ.get('MESHK', .35))       # share of disc light kept by the particles
TAU0 = float(os.environ.get('PTAU', .38))         # face-on optical depth of each disc's dust layer
SPARK = float(os.environ.get('PSPARK', 0))       # share of star-cloud light drawn as sharp points
LO = float(os.environ.get('PLO', .5))             # soft layers (star clouds, dust) are drawn at this fraction of full size


class LoCam:
    """the same camera at a lower resolution (soft layers don't need 4K pixels)"""
    def __init__(self, cam, s):
        v = cam.vec().copy(); v[12:15] *= s
        self.W, self.H = int(round(cam.W * s)), int(round(cam.H * s)); self.f = cam.f * s; self.C = cam.C
        self._v = v
        for k in ('fw', 'rt', 'up', 'znear'):
            if hasattr(cam, k): setattr(self, k, getattr(cam, k))
    def vec(self): return self._v



class Photo:
    def __init__(self, F):
        self.F = F; self.M = mesh7.Mesh(F, gal.RM); G = mesh7.GRID
        self.small = []
        for g in range(2):
            tx = cv2.resize(self.M.tex[g], (G, G), interpolation=cv2.INTER_AREA)
            self.small.append((tx.astype(np.float32) / 255) ** 2.2)
        u = self.M.GU.ravel(); v = self.M.GV.ravel()
        sub = np.zeros((G, G), bool); sub[::2, ::2] = True; self.dsub = sub.ravel()
        q = int(os.environ.get('PSUB', 1)); self.ssub_k = q
        sub = np.zeros((G, G), bool); sub[::q, ::q] = True; self.ssub = sub.ravel()   # star clouds from a coarser grid (they are soft anyway)
        self.noise = {}

    def goto(self, t): self.M.goto(t)

    def render(self, cam, col, c, t, gals=(0, 1), dust_gals=(0, 1)):
        """-> photo image (W,H,3 float, glow units), multiplier for the particle image (W,H,1)"""
        M = self.M; G = mesh7.GRID; W, H = cam.W, cam.H
        lo = LoCam(cam, LO) if LO < 1 else cam; up = lambda x: x if LO >= 1 else cv2.resize(x, (W, H), interpolation=cv2.INTER_LINEAR)
        TP, TC, TH, parts, layers = [], [], [], [], {}
        A = {}
        for g in gals:
            d = mesh7.GAL[g]; sel = (gal.OWN == g) & (gal.POP >= 1) & (gal.POP <= 2)
            Ld = col[sel].sum(0).mean() * (1 - MESHK) / MESHK
            Pg, uv, w, nn = M.geometry(t, g, cen=c[g]); D = M.lastD
            n0 = gal.RM[g] @ np.array([0, 0, 1.0])
            # keep the sharp photo sheet unless the disc is folded over or torn far apart
            lw = np.log(np.maximum(w, 1e-3))
            # stretched (lw<0) is fine for a while; squeezed (lw>0) means a fold is near, so fade sooner
            strain = np.clip((-lw - float(os.environ.get('PSTR0', .75))) / .6, 0, None) + np.clip((lw - float(os.environ.get('PCMP0', .25))) / .3, 0, None)
            fold = cv2.dilate((nn @ n0 < .15).reshape(G, G).astype(np.uint8), np.ones((9, 9), np.uint8)).ravel() > 0
            rim = np.clip((d['Rtex'] * .92 - M.R0[g]) / (d['Rtex'] * .3), 0, 1)            # no hard sheet edge at the rim
            al = (np.clip(1 - strain, 0, 1) * rim * (~fold)).reshape(G, G).astype(np.float32)
            al = cv2.GaussianBlur(cv2.erode(al, np.ones((5, 5), np.uint8)), (0, 0), 6).ravel()
            view = Pg - cam.C; dist = np.linalg.norm(view, axis=1); view /= dist[:, None]
            cosv = np.abs((nn * view).sum(1)); edge = .6 + .4 * np.clip(cosv / .3, 0, 1)
            # a flat photo seen nearly edge-on looks like a plate: hand those parts to the soft star layer
            al = al * np.clip((cosv - .12) / .33, 0, 1) ** 1.5
            tex = M.tex[g]; texel = (2 * d['Rtex'] / tex.shape[0]) ** 2
            Kd = Ld / (M.texsum[g] * texel)
            parts.append((Pg, uv, (np.minimum(w, 1.3) * al * edge * cosv / np.maximum(cosv, .35)).astype(np.float32), nn, tex, .75 * Kd / cam.f ** 2))
            cc = cv2.remap(self.small[g], (uv[:, 0] * G - .5).reshape(G, G).astype(np.float32), (uv[:, 1] * G - .5).reshape(G, G).astype(np.float32), cv2.INTER_LINEAR).reshape(-1, 3)
            cc *= (Ld / max(cc.mean(1).sum(), 1e-9)) * ((1 - al) * edge)[:, None]
            sp = 2 * d['Rtex'] / G
            hh = (sp * 1.0 * np.clip(1 / np.sqrt(np.maximum(w, 1e-3)), 1, 4)).astype(np.float32)
            if g not in self.noise:     # same seed and draw order every frame, so draw it once
                rg = np.random.default_rng(g)
                self.noise[g] = (rg.normal(size=Pg.shape).astype(np.float32), rg.normal(size=(len(Pg), 1)), rg.normal(size=(len(Pg), 1)))
            e3, e1a, e1b = self.noise[g]
            Pj = Pg + e3 * (.06 * D)[:, None].astype(np.float32)
            Pd = Pj + (n0[None, :] * e1a * .04).astype(np.float32)    # dust: a thin layer
            Pj = Pj + (n0[None, :] * e1b * .22).astype(np.float32)    # stars: a thicker disc
            q = self.ssub_k; cc = cc * q * q; hh = hh * q ** .5 if q > 1 else hh
            keep = (cc.sum(1) > 0) & (dist > 1.0) & self.ssub
            # each galaxy separately, so dust can sit in front of or behind the other galaxy
            im_s, _ = gal.render(Pj[keep], cc[keep].astype(np.float32), hh[keep], np.zeros(int(keep.sum()), bool), np.zeros(0, np.float32),
                                 lo, nsub=4, pointfrac=0.0, gss=1.0, NL=5 if LO >= 1 else 4, mask=np.ones(int(keep.sum()), bool))
            im_s = up(im_s) * (lo.f / cam.f) ** 2
            if SPARK > 0:   # part of the star-cloud light as crisp single-pixel stars, drawn at full size: reads as resolved stars, not blur
                _, st_s = gal.render(Pj[keep], cc[keep].astype(np.float32), hh[keep], np.zeros(int(keep.sum()), bool), np.zeros(0, np.float32),
                                     cam, nsub=4, pointfrac=1.0, gss=1.0, NL=1, mask=np.ones(int(keep.sum()), bool))
                im_s = im_s * (1 - SPARK) + st_s / 3.0 * SPARK
            im_m = ggl.render_mesh(cam, [parts[-1]], M.idx)
            layers[g] = im_s + im_m
            if g in dust_gals:
                R0 = M.R0[g]; prof = np.exp(-R0 / (d['Rtex'] * .4)) * np.clip((R0 - .8) / 1.5, 0, 1) * np.clip((d['Rtex'] * .9 - R0) / (d['Rtex'] * .2), 0, 1)
                k = self.dsub & (prof > .01) & (dist > 1.0)
                cell = (2 * sp) ** 2
                hd = (.18 * np.clip(1 / np.sqrt(np.maximum(w, 1e-3)), 1, 3)).astype(np.float32)
                dc = np.repeat((cell * prof[k])[:, None], 3, 1).astype(np.float32)
                ti, _ = gal.render(Pd[k], dc, hd[k], np.zeros(int(k.sum()), bool), np.zeros(0, np.float32), lo, nsub=2, pointfrac=0.0, gss=1.0, NL=4 if LO >= 1 else 3, mask=np.ones(int(k.sum()), bool))
                tau = up(ti.mean(2)) * (TAU0 * (1 - gal.ease_((t - 5.1) / .7))) * lo.f ** 2 / .75 / prof.max()   # dust thins out in the merger
                A[g] = np.exp(-np.clip(tau, 0, 30))[..., None].astype(np.float32)
        # draw order: the nearer galaxy's dust dims what lies behind it
        dz = {g: np.linalg.norm(c[g] - cam.C) for g in gals}
        out = np.zeros((H, W, 3), np.float32); pm = np.ones((H, W, 1), np.float32)
        for g in gals:
            m = np.sqrt(A[g]) if g in A else 1.0
            for h_ in gals:
                if h_ != g and h_ in A and dz[h_] < dz[g]: m = m * A[h_]
            out += layers[g] * m
        for g in A: pm = pm * np.sqrt(A[g])
        return out, pm
