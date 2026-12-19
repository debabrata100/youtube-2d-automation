"""Restricted N-body: two rigid Hernquist halos (Milky Way, Andromeda) on a mutual orbit with dynamical friction,
carrying test-particle stars (discs + bulges). Units: kpc, km/s, 1e10 Msun; time unit kpc/(km/s) = 0.9778 Gyr.
Writes positions at the simulation time of every film frame (timeline.py) to snaps.npy (float32)."""
import numpy as np, math, time
from timeline import sim_t, frame_times
G = 43009.0; TU = 0.9778
M1, A1 = 100., 18.; M2, A2 = 150., 22.; MT = M1 + M2
BETA, R0D = 1.2, 40.
rng = np.random.default_rng(42)

def hern_acc(d, M, a):
    r = np.sqrt((d * d).sum(-1, keepdims=True)) + 1e-4
    return -G * M * d / (r * (r + a) ** 2)

def vcirc(R, M, a): return np.sqrt(G * M * R / (R + a) ** 2)

def disc(n, M, a, Rd, Rmax, tilt, phi, nb, rb):
    # exponential disc (cut at Rmax) + small bulge; rotate disc normal by tilt about axis at angle phi
    R = rng.gamma(2.0, Rd, n); R = R[R < Rmax]
    while len(R) < n:
        x = rng.gamma(2.0, Rd, n); R = np.concatenate([R, x[x < Rmax]])
    R = R[:n]; th = rng.uniform(0, 2 * np.pi, n)
    z = rng.normal(0, .25, n)
    p = np.stack([R * np.cos(th), R * np.sin(th), z], 1)
    vc = vcirc(R, M, a) * (1 - .03 * rng.random(n))
    v = np.stack([-vc * np.sin(th), vc * np.cos(th), np.zeros(n)], 1) + rng.normal(0, 8, (n, 3))
    # bulge: Hernquist-like ball with isotropic-ish speeds
    rr = rb * np.sqrt(rng.random(nb)) / (1 - np.sqrt(rng.random(nb)) * .8)
    rr = np.minimum(rr, 4 * rb)
    u = rng.normal(size=(nb, 3)); u /= np.linalg.norm(u, axis=1, keepdims=True)
    pb = u * rr[:, None]
    sb = vcirc(rr, M, a)[:, None] * .6
    vb = rng.normal(size=(nb, 3)) * sb
    P = np.concatenate([p, pb]); V = np.concatenate([v, vb])
    # rotation: tilt about the axis (cos phi, sin phi, 0)
    k = np.array([math.cos(phi), math.sin(phi), 0.])
    c, s = math.cos(tilt), math.sin(tilt)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    Rm = np.eye(3) + s * K + (1 - c) * K @ K
    kind = np.concatenate([np.zeros(n, np.int8), np.ones(nb, np.int8)])
    return P @ Rm.T, V @ Rm.T, R if False else np.concatenate([R, rr]), kind

def main():
    t0 = time.time()
    D0, VR, VT = 770., -110., 19.
    x1 = np.array([-M2 / MT * D0, 0, 0.]); x2 = np.array([M1 / MT * D0, 0, 0.])
    v1 = -M2 / MT * np.array([VR, VT, 0.]); v2 = M1 / MT * np.array([VR, VT, 0.])
    Pm, Vm, Rm_, Km = disc(30000, M1, A1, 3.0, 17., math.radians(30), math.radians(60), 4000, 1.2)
    Pa, Va, Ra_, Ka = disc(34000, M2, A2, 4.5, 24., math.radians(125), math.radians(-30), 6000, 1.8)
    P = np.concatenate([Pm + x1, Pa + x2]); V = np.concatenate([Vm + v1, Va + v2])
    owner = np.concatenate([np.zeros(len(Pm), np.int8), np.ones(len(Pa), np.int8)])
    kind = np.concatenate([Km, Ka]); R0 = np.concatenate([Rm_, Ra_])
    targets = [sim_t(t) / TU for t in frame_times()]
    snaps = np.zeros((len(targets), len(P), 3), np.float32); cen = np.zeros((len(targets), 2, 3), np.float32)
    dt = .0004; t = 0.0; j = 0

    def accel(P, x1, x2, v1, v2, t=0.0):
        a = hern_acc(P - x1, M1, A1) + hern_acc(P - x2, M2, A2)
        d = x2 - x1; r = np.linalg.norm(d)
        fr = -G * MT * d / (r * (r + 20.) ** 2)
        vr = v2 - v1
        df = -BETA * vr * (1 / (1 + (r / R0D) ** 2) + 2.5 * math.exp(-(r / 30.) ** 2) * (t > 5.0 / TU))
        arel = fr + df
        return a, -M2 / MT * arel, M1 / MT * arel

    a, a1, a2 = accel(P, x1, x2, v1, v2, 0.0)
    while j < len(targets):
        # adaptive step: smaller when the centres are close
        sep = np.linalg.norm(x2 - x1); h = dt if sep > 60 else dt / 2
        if t + h > targets[j]: h = targets[j] - t
        if h > 0:
            V += a * h / 2; v1 += a1 * h / 2; v2 += a2 * h / 2
            P += V * h; x1 = x1 + v1 * h; x2 = x2 + v2 * h
            a, a1, a2 = accel(P, x1, x2, v1, v2, t + h)
            V += a * h / 2; v1 += a1 * h / 2; v2 += a2 * h / 2
            t += h
        while j < len(targets) and t >= targets[j] - 1e-12:
            snaps[j] = P; cen[j, 0] = x1; cen[j, 1] = x2; j += 1
    np.save('snaps.npy', snaps); np.save('cen.npy', cen)
    np.savez('meta.npz', owner=owner, kind=kind, R0=R0)
    print('done', time.time() - t0, 's; sep at end', np.linalg.norm(x2 - x1))

if __name__ == '__main__': main()
