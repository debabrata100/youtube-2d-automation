"""Pick 'our Sun': the median-outcome star among Milky Way disc stars that start at the Sun's radius (8.2 ± 0.5 kpc).
Also prints the outcome spread (Hubble 2012: ~85% end farther out). Writes sun_idx.npy."""
import numpy as np
S = np.load('snaps.npy', mmap_mode='r'); C = np.load('cen.npy'); m = np.load('meta.npz')
own, kind, R0 = m['owner'], m['kind'], m['R0']
sel = np.where((own == 0) & (kind == 0) & (np.abs(R0 - 8.2) < .5))[0]
com = (C[-1, 0] * 100 + C[-1, 1] * 150) / 250
rf = np.linalg.norm(S[-1][sel] - com, axis=1)
print(len(sel), 'final r percentiles', np.percentile(rf, [10, 25, 50, 75, 90]).round(1),
      'frac farther out', (rf > 8.2).mean().round(3), 'frac > 50 kpc', (rf > 50).mean().round(3), 'frac < 1 kpc', (rf < 1).mean().round(4))
i = sel[np.argsort(rf)[len(rf) // 2]]
np.save('sun_idx.npy', np.array([i])); print('our Sun = star', i)
