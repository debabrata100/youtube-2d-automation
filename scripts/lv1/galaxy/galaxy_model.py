"""Far particles for the galaxy renderer: importance-sample the same density model as galaxy.c, so that each
particle carries the light of its share of the galaxy (luminosity density = model density, solar units).
python3 galaxy_model.py far.bin [N]"""
import sys, numpy as np
R0 = 26700.0; PITCH = np.radians(12.0); BAR = np.radians(27.0)
base = np.pi - np.log(21700.0 / R0) / np.tan(PITCH); PHI0 = base + np.arange(4) * np.pi / 2
def sech2(x): c = np.cosh(np.minimum(np.abs(x), 30)); return 1 / c ** 2
def arm_g(x, y):
    R = np.hypot(x, y); phi = np.arctan2(y, x); lr = np.log(np.maximum(R, 1) / R0) / np.tan(PITCH); best = np.zeros_like(R)
    for p0 in PHI0:
        d = (phi - (p0 + lr) + 3 * np.pi) % (2 * np.pi) - np.pi; best = np.maximum(best, np.exp(-(d * R) ** 2 / (2 * 900.0 ** 2)))
    return np.where(R < 3000, 0, best)
def density(x, y, z):
    R = np.hypot(x, y)
    d = np.exp(-(R - R0) / 8500.0) * sech2(z / 900.0) * (0.25 + 0.75 * (1 - np.exp(-R ** 2 / (2 * 2500.0 ** 2))))
    g = arm_g(x, y); old = d * 0.8; young = d * 0.2 * (0.15 + 4.0 * g)
    c, s = np.cos(BAR), np.sin(BAR); bx = -c * x + s * y; by = -s * x - c * y
    q = np.sqrt((bx / 5000) ** 2 + (by / 2000) ** 2 + (z / 1300) ** 2); bar = 300.0 * np.exp(-2.2 * q)
    return old, young, bar
def main():
    out = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 3_000_000
    rng = np.random.default_rng(42)
    nd = int(N * 0.65); nb = N - nd
    # disc proposal: R ~ Gamma(2, 9000), phi uniform, z logistic(scale 450)
    Rd = rng.gamma(2.0, 9000.0, nd); ph = rng.uniform(0, 2 * np.pi, nd); zd = rng.logistic(0, 450.0, nd)
    xd, yd = Rd * np.cos(ph), Rd * np.sin(ph)
    # bar proposal: radius in scaled coords ~ Gamma(3, 1/2.2), random direction, axes 5000/2000/1300, rotated
    rb = rng.gamma(3.0, 1 / 2.2, nb); v = rng.normal(size=(nb, 3)); v /= np.linalg.norm(v, axis=1)[:, None]
    bx, by, bz = v[:, 0] * rb * 5000, v[:, 1] * rb * 2000, v[:, 2] * rb * 1300
    c, s = np.cos(BAR), np.sin(BAR)
    xb = -c * bx - s * by; yb = s * bx - c * by   # inverse of the bar-frame rotation used in density()
    x = np.concatenate([xd, xb]); y = np.concatenate([yd, yb]); z = np.concatenate([zd, bz])
    # mixture proposal density q(p)
    R = np.hypot(x, y)
    q_disc = (R / 9000.0 ** 2 * np.exp(-R / 9000.0)) / (2 * np.pi * np.maximum(R, 1)) * (np.exp(-z / 450) / (450 * (1 + np.exp(-z / 450)) ** 2))
    bxx = -c * x + s * y; byy = -s * x - c * y; qq = np.sqrt((bxx / 5000) ** 2 + (byy / 2000) ** 2 + (z / 1300) ** 2)
    k = 2.2; q_bar = (k ** 3 / 2) * qq ** 2 * np.exp(-k * qq) / (4 * np.pi * np.maximum(qq, 1e-6) ** 2) / (5000 * 2000 * 1300)
    q = 0.65 * q_disc + 0.35 * q_bar
    old, young, bar = density(x, y, z); rho = old + young + bar
    L = rho / (N * np.maximum(q, 1e-30))
    cy = np.array([0.62, 0.78, 1.25]); co = np.array([1.12, 0.95, 0.78]); cb = np.array([1.25, 0.90, 0.62])
    col = (young[:, None] * cy + old[:, None] * co + bar[:, None] * cb) / np.maximum(rho, 1e-30)[:, None]
    keep = (L > 0) & np.isfinite(L) & (np.abs(z) < 20000)
    L = np.clip(L, 0, np.percentile(L[keep], 99.9) * 5)
    arr = np.column_stack([x, y, z, L, col]).astype(np.float32)[keep]
    arr.tofile(out)
    print(f'{keep.sum():,} particles; total light {L[keep].sum():.3e}; disc+bar check: mean L {L[keep].mean():.3e}')
def nsc(out, N=400_000):
    # nuclear star cluster: density 1e6 x solar at 3 ly, r^-1.8, exp cut-off 120 ly (r < 300 ly)
    r = np.linspace(0.01, 300, 300_000); rho = 1e6 * (np.maximum(r, 0.5) / 3) ** -1.8 * np.exp(-r / 120); w = rho * 4 * np.pi * r ** 2
    J = np.trapezoid(w, r); cdf = np.cumsum(w); cdf /= cdf[-1]
    rng = np.random.default_rng(7); rr = np.interp(rng.uniform(0, 1, N), cdf, r)
    v = rng.normal(size=(N, 3)); v /= np.linalg.norm(v, axis=1)[:, None]; v[:, 2] *= 0.75     # slightly flattened
    p = v * rr[:, None]
    wl = (1 - rng.uniform(0, 0.99999, N)) ** (-1 / 1.5); wl = np.minimum(wl, 400); wl /= wl.mean()
    L = J / N * wl
    col = np.tile([1.30, 0.82, 0.55], (N, 1)); hot = rng.uniform(size=N) < 0.04; col[hot] = [0.6, 0.75, 1.35]   # a few young hot stars (real: the S-stars)
    np.column_stack([p, L, col]).astype(np.float32).tofile(out); print(f'NSC {N:,} particles, total light {J:.3e}')
if len(sys.argv) > 1 and sys.argv[1].endswith('nsc.bin'): nsc(sys.argv[1])
else: main()
