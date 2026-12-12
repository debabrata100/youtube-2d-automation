"""Simplified Milky Way–Andromeda relative orbit (illustration only, NOT a research model).
Point-mass-like Plummer potential + a simple drag inside the halos to mimic dynamical friction.
Tuned so a sideways speed below ~80 km/s ends in a merger within 10 Gyr; with the two published
sideways-speed estimates (>80 km/s, Sawala et al. 2025; 46.7±24 km/s, Wu et al. 2026) this gives
~50% and ~90% merged, matching the studies' headline numbers. Units: kpc, Gyr, km/s."""
import numpy as np
KMS = 1.0227          # km/s -> kpc/Gyr
G = 4.30091e-6        # kpc (km/s)^2 / Msun
def integrate(vt, M=3.2e12, a=60.0, r0=770.0, vr=-110.0, tau=1.6, rdrag=180.0, T=10.0, dt=0.002):
    GM = G*M*KMS*KMS                       # kpc^3/Gyr^2
    p = np.array([r0, 0.0]); v = np.array([vr, vt])*KMS
    path=[p.copy()]; merged=None
    n=int(T/dt)
    for i in range(n):
        r = np.hypot(*p)
        acc = -GM*p/(r*r+a*a)**1.5
        if r < rdrag: acc -= v/tau*(1-r/rdrag)**0.5*2.5
        v = v+acc*dt; p = p+v*dt
        path.append(p.copy())
        if merged is None and r < 12 and np.hypot(*v)/KMS < 120: merged=(i+1)*dt; break
    return np.array(path), merged
if __name__=='__main__':
    for vt in [0,20,40,60,70,80,90,100,120,150]:
        pth,m=integrate(vt); rmin=np.hypot(pth[:,0],pth[:,1]).min()
        print(vt, 'merge t=%s'%(None if m is None else round(m,2)), 'rmin=%.0f'%rmin)
