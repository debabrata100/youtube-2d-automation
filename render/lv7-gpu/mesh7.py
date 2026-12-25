"""Photo discs: a grid of tracer stars in each galaxy's disc, started at MESH_T0 on circular orbits and moved by the
same gravity as the simulation. The grid is drawn as a textured mesh (real galaxy photo), so tides stretch real detail.
Texture angle is corrected so the spiral pattern turns rigidly (pattern speed) until the first pass, then it is carried
by the stars (material)."""
import os, math, numpy as np, cv2

G_, TU = 43009.0, 0.9778
GAL = [  # Milky Way stand-in, Andromeda stand-in
    dict(M=100., a=18., Rmax=17., Rtex=18.5, tex='tex/ngc.jpg', flip=True, Op=.0),
    dict(M=150., a=22., Rmax=24., Rtex=26.0, tex='tex/m101.jpg', flip=True, Op=.0),
]
GRID = int(os.environ.get('MGRID', 640))
T_FREEZE = 3.85      # Gyr: after this the photo is carried by the stars
OMEGA_P = 22.0       # pattern speed, km/s/kpc
SMOOTH_KPC = float(os.environ.get('MSMOOTH', .8))


def vcirc(R, M, a): return np.sqrt(G_ * M * R / (R + a) ** 2)


class Mesh:
    def __init__(self, film, RM):
        f = film; s0 = f.STEP[f.MESH_T0]; self.s0 = s0
        X = [f.X1r, f.X2r]; HS = f.HS
        u = (np.arange(GRID) + .5) / GRID * 2 - 1; U, V = np.meshgrid(u, u)
        self.GU, self.GV = U, V
        P = []; Vv = []; self.R0 = []; self.TH0 = []; self.OM = []
        for g, d in enumerate(GAL):
            x = U * d['Rtex']; y = V * d['Rtex']; R = np.hypot(x, y) + 1e-6; th = np.arctan2(y, x)
            vc = vcirc(R, d['M'], d['a'])
            p = np.stack([x, y, np.zeros_like(x)], -1).reshape(-1, 3) @ RM[g].T + X[g][s0]
            vcen = (X[g][s0 + 1] - X[g][s0 - 1]) / (HS[s0 - 1] + HS[s0])
            v = np.stack([-vc * np.sin(th), vc * np.cos(th), np.zeros_like(x)], -1).reshape(-1, 3) @ RM[g].T + vcen
            P.append(p); Vv.append(v); self.R0.append(R.ravel()); self.TH0.append(th.ravel()); self.OM.append((vc / R).ravel())
        self.P = np.ascontiguousarray(np.concatenate(P)); self.V = np.ascontiguousarray(np.concatenate(Vv)); self.step = s0
        self.n = GRID * GRID
        # triangle indices of one grid
        i = np.arange(GRID - 1); I, J = np.meshgrid(i, i); a = (J * GRID + I).ravel()
        self.idx = np.concatenate([np.stack([a, a + 1, a + GRID], 1), np.stack([a + 1, a + GRID + 1, a + GRID], 1)]).astype(np.int32)
        self.tex = []
        for d in GAL:
            im = cv2.imread(os.path.join(os.path.dirname(os.path.abspath(__file__)), d['tex']))[:, :, ::-1]
            if d['flip']: im = im[:, ::-1]
            self.tex.append(np.ascontiguousarray(im))
        self.texsum = [float((((x[::8, ::8].astype(np.float32) / 255) ** 2.2).mean(2)).sum() * 64) for x in self.tex]
        self.lib = f.lib; self.film = f; self.RM = RM

    def goto(self, t):
        s1 = self.film.STEP[t]
        if s1 < self.s0: return          # before MESH_T0 the discs are drawn undisturbed (see geometry)
        if s1 < self.step: raise ValueError('mesh only goes forward')
        if s1 > self.step:
            self.lib.advance(len(self.P), self.P.reshape(-1), self.V.reshape(-1), self.step, s1, self.film.HS, self.film.X1, self.film.X2); self.step = s1

    def geometry(self, t, g, cen=None):
        """positions (n,3), uv (n,2), weight (n,), normals (n,3) for galaxy g at time t (after goto).
        The fast inner orbits are turned back to a rigid pattern (speed OMEGA_P) about the galaxy centre, so the photo
        never winds up; what is left of the motion is the tidal stretching."""
        d = GAL[g]; P = self.P[g * self.n:(g + 1) * self.n].copy()
        te = (t - self.film.MESH_T0) / TU
        if cen is not None and t < self.film.MESH_T0:
            # before the tracer grid starts, the disc is undisturbed: the photo turns rigidly about the galaxy centre
            ang = OMEGA_P * te; x0 = self.GU.ravel() * d['Rtex']; y0 = self.GV.ravel() * d['Rtex']
            P = np.stack([x0 * math.cos(ang) - y0 * math.sin(ang), x0 * math.sin(ang) + y0 * math.cos(ang), 0 * x0], 1) @ self.RM[g].T + cen
            self.lastD = np.zeros(len(P))
        elif cen is not None:
            nrm = self.RM[g] @ np.array([0, 0, 1.0])
            q = (P - cen) @ self.RM[g]; th = np.arctan2(q[:, 1], q[:, 0])
            dlt = np.angle(np.exp(1j * (th - self.TH0[g] - self.OM[g] * te)))       # deviation from the ideal orbit
            # measured drift of each ring (all stars at one radius share it); individual tidal motion is kept
            nb = 160; b = np.clip((self.R0[g] / (d['Rtex'] * 1.42) * nb).astype(int), 0, nb - 1)
            cs = np.bincount(b, np.cos(dlt), nb); sn = np.bincount(b, np.sin(dlt), nb)
            ring = np.angle(cs + 1j * sn); ring = np.angle(np.convolve(np.exp(1j * ring), np.ones(5) / 5, 'same'))
            al = -((self.OM[g] - OMEGA_P) * te + ring[b])
            v = P - cen; c, s = np.cos(al)[:, None], np.sin(al)[:, None]
            P = cen + v * c + np.cross(nrm, v) * s + nrm * (v @ nrm)[:, None] * (1 - c)
            # real discs are warm (stars have random motions); a cold grid makes razor-sharp folds, so smooth the
            # tidal displacement over SMOOTH_KPC (keeps tails and warps, removes caustic lines)
            ang = OMEGA_P * te; x0 = self.GU.ravel() * d['Rtex']; y0 = self.GV.ravel() * d['Rtex']
            ref = np.stack([x0 * math.cos(ang) - y0 * math.sin(ang), x0 * math.sin(ang) + y0 * math.cos(ang), 0 * x0], 1) @ self.RM[g].T + cen
            D = (P - ref).reshape(GRID, GRID, 3).astype(np.float32); sg = SMOOTH_KPC / (2 * d['Rtex'] / GRID)
            D = cv2.GaussianBlur(D, (0, 0), sg, borderType=cv2.BORDER_REPLICATE)
            P = ref + D.reshape(-1, 3); self.lastD = np.linalg.norm(D.reshape(-1, 3), axis=1)
        uv = np.stack([(self.GU.ravel() + 1) / 2, (self.GV.ravel() + 1) / 2], 1).astype(np.float32)
        Q = P.reshape(GRID, GRID, 3)
        dx = np.gradient(Q, axis=1); dy = np.gradient(Q, axis=0)
        n = np.cross(dx, dy); A = np.linalg.norm(n, axis=2); A0 = (2 * d['Rtex'] / GRID) ** 2
        w = np.clip(A0 / np.maximum(A, 1e-9), 0, 1.8).ravel()
        nn = (n / np.maximum(A, 1e-12)[..., None]).reshape(-1, 3)
        return P.astype(np.float32), uv, w.astype(np.float32), nn.astype(np.float32)
