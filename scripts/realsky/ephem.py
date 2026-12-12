"""Low-precision ephemeris for the real-sky kit: Sun, Moon and planets as geocentric RA/Dec (degrees, of date ~ J2000
within the precision needed for pictures), plus Moon distance, apparent size and phase.

Accuracy: planets ~1-2 arcmin (JPL approximate Keplerian elements, valid 1800-2050, Standish 1992), Moon ~5 arcmin
(Meeus ch. 47, main terms), Sun ~1 arcmin. Plenty for drawing the sky; not for occultation timing.

  jd = jd_utc(2026, 12, 24, 1.47)
  ra, dec, dist_au = planet('jupiter', jd)
  ra, dec, dist_km, diam_deg = moon(jd)
  frac = moon_illumination(jd)
"""
import math

D = math.pi / 180

def jd_utc(y, mo, d, h=0.0):
    if mo <= 2: y -= 1; mo += 12
    A = y // 100; B = 2 - A + A // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (mo + 1)) + d + B - 1524.5 + h / 24

# JPL "Keplerian elements for approximate positions of the major planets", table 1 (1800-2050):
# a [au], e, I [deg], L [deg], long.peri [deg], long.node [deg]  and their rates per Julian century
EL = {
    'mercury': ((0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
                (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081)),
    'venus':   ((0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
                (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418)),
    'earth':   ((1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
                (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0)),
    'mars':    ((1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
                (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343)),
    'jupiter': ((5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
                (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106)),
    'saturn':  ((9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
                (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794)),
    'uranus':  ((19.18916464, 0.04725744, 0.77263783, 313.23810451, 170.95427630, 74.01692503),
                (-0.00196176, -0.00004397, -0.00242939, 428.48202785, 0.40805281, 0.04240589)),
    'neptune': ((30.06992276, 0.00859048, 1.77004347, -55.12002969, 44.96476227, 131.78422574),
                (0.00026291, 0.00005105, 0.00035372, 218.45945325, -0.32241464, -0.00508664)),
}
EPS = 23.43928 * D  # obliquity J2000

def _helio(name, jd):
    T = (jd - 2451545.0) / 36525
    e0, r = EL[name]
    a, e, I, L, wb, Om = [e0[i] + r[i] * T for i in range(6)]
    w = wb - Om; M = (L - wb + 180) % 360 - 180
    E = M + (180 / math.pi) * e * math.sin(M * D)
    for _ in range(8):
        dM = M - (E - (180 / math.pi) * e * math.sin(E * D)); E += dM / (1 - e * math.cos(E * D))
    xp = a * (math.cos(E * D) - e); yp = a * math.sqrt(1 - e * e) * math.sin(E * D)
    cw, sw, cO, sO, cI, sI = math.cos(w * D), math.sin(w * D), math.cos(Om * D), math.sin(Om * D), math.cos(I * D), math.sin(I * D)
    x = (cw * cO - sw * sO * cI) * xp + (-sw * cO - cw * sO * cI) * yp
    y = (cw * sO + sw * cO * cI) * xp + (-sw * sO + cw * cO * cI) * yp
    z = (sw * sI) * xp + (cw * sI) * yp
    return x, y, z  # ecliptic J2000, au

def _eq(x, y, z):
    ye = y * math.cos(EPS) - z * math.sin(EPS); ze = y * math.sin(EPS) + z * math.cos(EPS)
    r = math.sqrt(x * x + ye * ye + ze * ze)
    return math.degrees(math.atan2(ye, x)) % 360, math.degrees(math.asin(ze / r)), r

def planet(name, jd):
    """Geocentric RA, Dec (deg) and distance (au), light-time corrected."""
    ex, ey, ez = _helio('earth', jd)
    t = jd
    for _ in range(2):
        px, py, pz = _helio(name, t)
        dist = math.sqrt((px - ex) ** 2 + (py - ey) ** 2 + (pz - ez) ** 2)
        t = jd - dist * 0.0057755
    return _eq(px - ex, py - ey, pz - ez)

def sun(jd):
    ex, ey, ez = _helio('earth', jd)
    return _eq(-ex, -ey, -ez)

# Moon: Meeus, Astronomical Algorithms ch. 47 (largest terms)
_LR = [  # D, M, M', F, sigma_l (1e-6 deg), sigma_r (m)
    (0, 0, 1, 0, 6288774, -20905355), (2, 0, -1, 0, 1274027, -3699111), (2, 0, 0, 0, 658314, -2955968),
    (0, 0, 2, 0, 213618, -569925), (0, 1, 0, 0, -185116, 48888), (0, 0, 0, 2, -114332, -3149),
    (2, 0, -2, 0, 58793, 246158), (2, -1, -1, 0, 57066, -152138), (2, 0, 1, 0, 53322, -170733),
    (2, -1, 0, 0, 45758, -204586), (0, 1, -1, 0, -40923, -129620), (1, 0, 0, 0, -34720, 108743),
    (0, 1, 1, 0, -30383, 104755), (2, 0, 0, -2, 15327, 10321), (0, 0, 1, 2, -12528, 0),
    (0, 0, 1, -2, 10980, 79661), (4, 0, -1, 0, 10675, -34782), (0, 0, 3, 0, 10034, -23210),
    (4, 0, -2, 0, 8548, -21636), (2, 1, -1, 0, -7888, 24208), (2, 1, 0, 0, -6766, 30824),
    (1, 0, -1, 0, -5163, -8379), (1, 1, 0, 0, 4987, -16675), (2, -1, 1, 0, 4036, -12831),
    (2, 0, 2, 0, 3994, -10445), (4, 0, 0, 0, 3861, -11650), (2, 0, -3, 0, 3665, 14403),
    (0, 1, -2, 0, -2689, -7003), (2, 0, -1, 2, -2602, 0), (2, -1, -2, 0, 2390, 10056),
    (1, 0, 1, 0, -2348, 6322), (2, -2, 0, 0, 2236, -9884),
]
_B = [(0, 0, 0, 1, 5128122), (0, 0, 1, 1, 280602), (0, 0, 1, -1, 277693), (2, 0, 0, -1, 173237),
      (2, 0, -1, 1, 55413), (2, 0, -1, -1, 46271), (2, 0, 0, 1, 32573), (0, 0, 2, 1, 17198),
      (2, 0, 1, -1, 9266), (0, 0, 2, -1, 8822), (2, -1, 0, -1, 8216), (2, 0, -2, -1, 4324),
      (2, 0, 1, 1, 4200), (2, 1, 0, -1, -3359), (2, -1, -1, 1, 2463), (2, -1, 0, 1, 2211)]

def moon(jd):
    """Geocentric RA, Dec (deg), distance (km) and apparent diameter (deg)."""
    T = (jd - 2451545.0) / 36525
    Lp = 218.3164477 + 481267.88123421 * T
    Dm = 297.8501921 + 445267.1114034 * T
    M = 357.5291092 + 35999.0502909 * T
    Mp = 134.9633964 + 477198.8675055 * T
    F = 93.2720950 + 483202.0175233 * T
    Ef = 1 - 0.002516 * T
    sl = sr = sb = 0.0
    for d, m, mp, f, l, r in _LR:
        arg = (d * Dm + m * M + mp * Mp + f * F) * D; k = Ef ** abs(m)
        sl += l * k * math.sin(arg); sr += r * k * math.cos(arg)
    for d, m, mp, f, b in _B:
        sb += b * Ef ** abs(m) * math.sin((d * Dm + m * M + mp * Mp + f * F) * D)
    lam = (Lp + sl / 1e6) * D; beta = (sb / 1e6) * D; dist = 385000.56 + sr / 1000
    x = math.cos(beta) * math.cos(lam); y = math.cos(beta) * math.sin(lam); z = math.sin(beta)
    ra, dec, _ = _eq(x, y, z)
    return ra, dec, dist, 2 * math.degrees(math.atan(1737.4 / dist))

def moon_illumination(jd):
    ra_s, de_s, _ = sun(jd); ra_m, de_m, dist, _ = moon(jd)
    c = (math.sin(de_s * D) * math.sin(de_m * D) + math.cos(de_s * D) * math.cos(de_m * D) * math.cos((ra_s - ra_m) * D))
    psi = math.acos(max(-1, min(1, c)))
    R = 149597870.7
    i = math.atan2(R * math.sin(psi), dist - R * math.cos(psi))
    return (1 + math.cos(i)) / 2
