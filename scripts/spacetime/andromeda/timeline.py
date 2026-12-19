"""Film time (s) -> simulation time (Gyr). Key sim moments come from the tuned orbit: first pass 3.98 Gyr,
apocentre 4.54, second pass 5.11, merged ~6.0 (Hubble/van der Marel 2012: ~4 and ~6 Gyr)."""
import numpy as np
D = 32.0
FPS = 30
# (film s, sim Gyr) knots, monotone; interpolated with a smooth monotone curve
KN = [(0.0, 0.0), (3.0, 0.04), (8.0, 3.72), (10.2, 3.98), (14.0, 4.50), (18.0, 5.12), (22.0, 6.00), (32.0, 6.80)]
def sim_t(t):
    xs, ys = zip(*KN)
    return float(np.interp(t, xs, ys)) if t <= 3.0 else float(_pchip(t))
from scipy.interpolate import PchipInterpolator
_pchip = PchipInterpolator([k[0] for k in KN], [k[1] for k in KN])
def frame_times(): return [f / FPS for f in range(int(D * FPS))]
