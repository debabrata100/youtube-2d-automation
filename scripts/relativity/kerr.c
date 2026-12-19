/* kerr.c - exact light paths around a SPINNING black hole (Kerr metric), for Gahanarka video 34 (trip 5).
   Units: G = c = M = 1. Spin a (0..1). Photons are traced backwards from the camera in Boyer-Lindquist
   coordinates using Mino time, where r and theta obey decoupled second-order equations
        r'' = R'(r)/2,   u'' = U'(u)/2   (u = cos theta),   phi' = a P/Delta - a + L/(1-u^2)
   so turning points need no special handling (Carter 1968; Mino 2003). The camera is set up in the frame of a
   zero-angular-momentum observer (James, von Tunzelmann, Franklin & Thorne 2015, "Gravitational lensing by
   spinning black holes", CQG 32 065001), optionally moving along phi at speed beta (an orbiting camera),
   with aberration and Doppler shift applied.
   Disk: thin, equatorial, from the prograde ISCO outwards; gas on circular orbits, Omega = 1/(r^1.5 + a).
   Observed frequency ratio g = E_cam / E_emit. Intensity ~ g^4 (Liouville), colour temperature ~ g.
   Sky: equirectangular PPM (Gaia Milky Way), blueshifted/brightened by g for a camera deep in the well.
   Output: raw float32 linear RGB (W*H*3), tone mapping is done afterwards.

   usage: kerr W H fov_deg  r_cam theta_cam_deg phi_cam_deg  yaw pitch roll  beta  a  sky.ppm out.raw
               [tsim spot_r spot_phase spot_on ring_r ring_on disk_gain sky_gain beam]
   yaw/pitch/roll (deg) turn the view away from "looking straight at the hole".                      */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#ifdef _OPENMP
#include <omp.h>
#endif

typedef struct { int w, h; unsigned char *p; float *f; int logc; } Img;
static float LUT8[256];
static Img SKY;
static double HSTEP = 0.035, RESC = 300, SKY_TILT = 0, SKY_ROT = 0, SKY_POW = 3, TIN = 6500, A, RH, RIN, ROUT = 22.0, TSIM, SPOT_R, SPOT_PH, SPOT_ON, RING_R, RING_ON, DISK_GAIN = 1, SKY_GAIN = 1, BEAM = 1;

static Img load_ppm(const char *f) {
  Img im = {0, 0, 0, 0, 0}; FILE *fp = fopen(f, "rb"); if (!fp) { fprintf(stderr, "no sky %s\n", f); exit(1); }
  char mg[4]; if (fread(mg, 1, 4, fp) == 4 && !memcmp(mg, "SKF1", 4)) {          /* float HDR sky: SKF1, w, h, rgb float32 */
    int wh[2]; if (fread(wh, sizeof(int), 2, fp) != 2) exit(4); im.w = wh[0]; im.h = wh[1];
    im.f = malloc((size_t)im.w * im.h * 3 * sizeof(float)); if (fread(im.f, sizeof(float), (size_t)im.w * im.h * 3, fp) != (size_t)im.w * im.h * 3) exit(5);
    fclose(fp); return im; }
  if (!memcmp(mg, "SKF2", 4)) {      /* compact sky: SKF2, w, h, k, mx, then uint8 rgb holding log2(1 + k x) / mx */
    int wh[2]; float km[2]; if (fread(wh, sizeof(int), 2, fp) != 2 || fread(km, sizeof(float), 2, fp) != 2) exit(4);
    im.w = wh[0]; im.h = wh[1]; im.logc = 1; for (int v = 0; v < 256; v++) LUT8[v] = (exp2(v / 255.0 * km[1]) - 1) / km[0];
    im.p = malloc((size_t)im.w * im.h * 3); if (fread(im.p, 1, (size_t)im.w * im.h * 3, fp) != (size_t)im.w * im.h * 3) exit(5);
    fclose(fp); return im; }
  rewind(fp);
  int mx; if (fscanf(fp, "P6 %d %d %d", &im.w, &im.h, &mx) != 3) exit(2); fgetc(fp);
  im.p = malloc((size_t)im.w * im.h * 3); if (fread(im.p, 1, (size_t)im.w * im.h * 3, fp) != (size_t)im.w * im.h * 3) exit(3);
  fclose(fp); return im;
}
/* bilinear sky lookup, linear light */
static float LIN[256];
static void sky_at(double th, double ph, double *c) {
  double u = ph / (2 * M_PI); u -= floor(u); u *= SKY.w; double v = th / M_PI * SKY.h - 0.5;
  if (v < 0) v = 0; if (v > SKY.h - 1.001) v = SKY.h - 1.001;
  int x0 = (int)floor(u - 0.5), y0 = (int)v; double fx = u - 0.5 - x0, fy = v - y0;
  for (int k = 0; k < 3; k++) c[k] = 0;
  for (int dy = 0; dy < 2; dy++) for (int dx = 0; dx < 2; dx++) {
    int x = ((x0 + dx) % SKY.w + SKY.w) % SKY.w, y = y0 + dy; double w = (dx ? fx : 1 - fx) * (dy ? fy : 1 - fy);
    if (SKY.f) { float *s = SKY.f + ((size_t)y * SKY.w + x) * 3; for (int k = 0; k < 3; k++) c[k] += w * s[k]; }
    else { unsigned char *s = SKY.p + ((size_t)y * SKY.w + x) * 3; const float *T = SKY.logc ? LUT8 : LIN; for (int k = 0; k < 3; k++) c[k] += w * T[s[k]]; }
  }
}
static void bb(double T, double *c) {   /* blackbody colour, linear sRGB, max channel ~1 */
  double t = T / 100.0, r, g, b;
  if (t <= 66) r = 255; else r = 329.698727446 * pow(t - 60, -0.1332047592);
  if (t <= 66) g = 99.4708025861 * log(t) - 161.1195681661; else g = 288.1221695283 * pow(t - 60, -0.0755148492);
  if (t >= 66) b = 255; else if (t <= 19) b = 0; else b = 138.5177312231 * log(t - 10) - 305.0447927307;
  r = fmin(fmax(r, 0), 255) / 255; g = fmin(fmax(g, 0), 255) / 255; b = fmin(fmax(b, 0), 255) / 255;
  c[0] = pow(r, 2.2); c[1] = pow(g, 2.2); c[2] = pow(b, 2.2);
}
/* ---- disk texture: sheared gas. periodic value noise in (log r, angle) ---- */
static float NZ[512 * 512];
static void nz_init(void) { unsigned s = 977; for (int k = 0; k < 512 * 512; k++) { s = s * 1664525u + 1013904223u; NZ[k] = (s >> 8) / 16777216.0f; } }
static double nz(double u, double v, int P) {
  int i0 = (int)floor(u), j0 = (int)floor(v); double fu = u - i0, fv = v - j0;
  fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv);
  int i1 = i0 + 1, j1 = j0 + 1; i0 &= 511; i1 &= 511; j0 = ((j0 % P) + P) % P; j1 = ((j1 % P) + P) % P;
  double a = NZ[i0 * 512 + j0], b = NZ[i1 * 512 + j0], c = NZ[i0 * 512 + j1], d = NZ[i1 * 512 + j1];
  return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv;
}
static double disk_tex(double r, double ang) {
  double a = ang / (2 * M_PI); a -= floor(a); double lr = log(r);
  /* domain warp: gas lanes wander in radius as they orbit */
  double wlr = lr + 0.10 * (nz(lr * 6 + 3, a * 5, 5) - 0.5) + 0.05 * (nz(lr * 14 + 9, a * 11, 11) - 0.5);
  double t = 0, amp = 0.5;
  for (int o = 0; o < 6; o++) { int P = 5 << o; t += amp * nz(wlr * 8.0 * (1 << o) + 31 * o, a * P, P); amp *= 0.55; }
  double fil = nz(wlr * 70 + 7, a * 4, 4) * 0.5 + nz(wlr * 160 + 3, a * 7, 7) * 0.5;              /* fine filaments */
  double clump = nz(wlr * 5 + 11, a * 9, 9) * 0.6 + nz(wlr * 11 + 5, a * 17, 17) * 0.4;           /* hot clumps and gaps */
  double v = (0.25 + 1.4 * pow(t, 1.5)) * (0.6 + 0.8 * fil) * (0.45 + 1.1 * pow(clump, 1.3));
  return v;
}
/* ---- Kerr helpers ---- */
static double isco(double a) {
  double z1 = 1 + cbrt(1 - a * a) * (cbrt(1 + a) + cbrt(1 - a)), z2 = sqrt(3 * a * a + z1 * z1);
  return 3 + z2 - sqrt((3 - z1) * (3 + z1 + 2 * z2));
}
typedef struct { double r, u, ph, vr, vu; } St;
static double gL, gQ, gK;   /* thread-private copies are passed explicitly below */
static inline void deriv(const St *s, double L, double K, St *d) {
  double r = s->r, u = s->u, a = A, r2 = r * r, D = r2 - 2 * r + a * a, P = r2 + a * a - a * L;
  double s2 = 1 - u * u; if (s2 < 1e-9) s2 = 1e-9;
  double Q = K - (L - a) * (L - a);   /* K = Q + (L-a)^2 */
  d->r = s->vr; d->u = s->vu;
  d->ph = a * P / D - a + L / s2;
  d->vr = 2 * r * P - (r - 1) * K;
  d->vu = -u * (Q + a * a * u * u) + a * a * u * s2 - L * L * u;
}
static void post_write(float *img, int W, int H, double ex, double bl, const char *outf, int seed);
static int frame(int argc, char **argv) {
  if (argc < 14) { fprintf(stderr, "usage: see header\n"); return 1; }
  int W = atoi(argv[1]), H = atoi(argv[2]); double fov = atof(argv[3]) * M_PI / 180;
  double rc = atof(argv[4]), thc = atof(argv[5]) * M_PI / 180, phc = atof(argv[6]) * M_PI / 180;
  double yaw = atof(argv[7]) * M_PI / 180, pitch = atof(argv[8]) * M_PI / 180, roll = atof(argv[9]) * M_PI / 180;
  double beta = atof(argv[10]); A = atof(argv[11]);
  if (!SKY.w) SKY = load_ppm(argv[12]); const char *outf = argv[13];
  double EXPO = argc > 28 ? atof(argv[28]) : 1.0, BLOOM = argc > 29 ? atof(argv[29]) : 0.08; int SEED = argc > 30 ? atoi(argv[30]) : 0;
  TSIM = argc > 14 ? atof(argv[14]) : 0; SPOT_R = argc > 15 ? atof(argv[15]) : 0; SPOT_PH = argc > 16 ? atof(argv[16]) : 0;
  SPOT_ON = argc > 17 ? atof(argv[17]) : 0; RING_R = argc > 18 ? atof(argv[18]) : 0; RING_ON = argc > 19 ? atof(argv[19]) : 0;
  DISK_GAIN = argc > 20 ? atof(argv[20]) : 1; SKY_GAIN = argc > 21 ? atof(argv[21]) : 1; BEAM = argc > 22 ? atof(argv[22]) : 1; TIN = argc > 23 ? atof(argv[23]) : 6500; ROUT = argc > 24 ? atof(argv[24]) : 22; SKY_POW = argc > 25 ? atof(argv[25]) : 3; SKY_ROT = argc > 26 ? atof(argv[26]) * M_PI / 180 : 0; SKY_TILT = argc > 27 ? atof(argv[27]) * M_PI / 180 : 0;
  for (int k = 0; k < 256; k++) LIN[k] = pow(k / 255.0, 2.2);
  nz_init();
  RH = 1 + sqrt(1 - A * A); RIN = isco(A); if (getenv("HSTEP")) HSTEP = atof(getenv("HSTEP")); RESC = getenv("RESC") ? atof(getenv("RESC")) : fmax(300, 3 * rc);
  if (getenv("KERR_INFO")) fprintf(stderr, "a=%.4f horizon=%.4f isco=%.4f\n", A, RH, RIN);
  /* metric functions at the camera */
  double a = A, ct = cos(thc), st = sin(thc), S = rc * rc + a * a * ct * ct, D = rc * rc - 2 * rc + a * a;
  double Bg = (rc * rc + a * a) * (rc * rc + a * a) - a * a * D * st * st;
  double rho = sqrt(S), alpha = rho * sqrt(D) / sqrt(Bg), om = 2 * a * rc / Bg, varpi = sqrt(Bg) * st / rho;
  double gam = 1 / sqrt(1 - beta * beta);
  /* camera basis in local (X = e_phi, Y = -e_theta (up), Z = -e_r (towards the hole)) */
  double cy = cos(yaw), sy = sin(yaw), cpi = cos(pitch), spi = sin(pitch), cr = cos(roll), sr = sin(roll);
  double fw[3] = { sy * cpi, spi, cy * cpi };
  double rt0[3] = { cy, 0, -sy };
  double up0[3] = { fw[1] * rt0[2] - fw[2] * rt0[1], fw[2] * rt0[0] - fw[0] * rt0[2], fw[0] * rt0[1] - fw[1] * rt0[0] };
  /* up0 = fw x rt0 points down for this handedness; flip */
  for (int k = 0; k < 3; k++) up0[k] = -up0[k];
  double rt[3], up[3]; for (int k = 0; k < 3; k++) { rt[k] = cr * rt0[k] + sr * up0[k]; up[k] = -sr * rt0[k] + cr * up0[k]; }
  double tf = tan(fov / 2);
  float *out = calloc((size_t)W * H * 3, sizeof(float));
  unsigned char *need = calloc((size_t)W * H, 1), *fail = calloc((size_t)W * H, 1);

  int NPASS = getenv("NOSS") ? 1 : 2; long STEPS = 0;
  for (int pass = 0; pass < NPASS; pass++) {
    #pragma omp parallel for schedule(dynamic, 2)
    for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
      if (pass == 1 && !need[(size_t)j * W + i]) continue;
      int NS = pass == 0 ? 1 : 4; double acc[3] = {0, 0, 0};
      for (int sidx = 0; sidx < NS; sidx++) {
        double ox = pass == 0 ? 0.5 : (sidx % 2 ? 0.75 : 0.25), oy = pass == 0 ? 0.5 : (sidx / 2 ? 0.75 : 0.25);
        double sx = ((i + ox) / W * 2 - 1) * tf * W / H, syy = (1 - (j + oy) / H * 2) * tf;
        double d[3]; for (int k = 0; k < 3; k++) d[k] = fw[k] + sx * rt[k] + syy * up[k];
        double dn = sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); for (int k = 0; k < 3; k++) d[k] /= dn;
        /* photon propagation direction in the camera frame = -d, in (phi, theta, r) components */
        double nph = -d[0], nth = d[1], nr = d[2];
        /* aberration: camera moves along +phi at beta relative to the ZAMO */
        double den = 1 + beta * nph;
        double Fph = (nph + beta) / den, Fth = nth / (gam * den), Fr = nr / (gam * den);
        double Ecam_over_EF = 1.0 / (gam * den);         /* energy seen by camera / energy seen by ZAMO */
        double EF = 1.0 / (alpha + om * varpi * Fph);      /* with E_infinity = 1 */
        double pr = EF * rho / sqrt(D) * Fr, pth = EF * rho * Fth, L = EF * varpi * Fph;
        double Q = pth * pth + ct * ct * (L * L / (st * st) - a * a);
        double K = Q + (L - a) * (L - a);
        double gcam = Ecam_over_EF * EF;                   /* E_cam for a photon with E_inf = 1 */
        St s = { rc, ct, phc, D * pr, -st * pth };
        double col[3] = {0, 0, 0}, trans = 1; int done = 0; double mins2 = 1;
        int it = 0;
        for (it = 0; it < 20000 && !done; it++) {
          St k1, k2, k3, k4, t;
          deriv(&s, L, K, &k1);
          double s2 = fmax(1 - s.u * s.u, 1e-6); if (1 - s.u * s.u < mins2) mins2 = 1 - s.u * s.u;
          double rate = fmax(fabs(k1.r) / s.r, fmax(fabs(k1.u) / fmax(sqrt(s2), 0.02), fabs(k1.ph)));
          double near = (s.r - RH) / s.r; if (near < 0.05) near = 0.05;
          double h = -HSTEP * fmin(1.0, near * 4) / (rate + 1e-12);   /* backwards in Mino time */
          #define STEP(o, b, c, f) { t.r = o.r + f * c.r; t.u = o.u + f * c.u; t.ph = o.ph + f * c.ph; t.vr = o.vr + f * c.vr; t.vu = o.vu + f * c.vu; }
          STEP(s, , k1, 0.5 * h); deriv(&t, L, K, &k2);
          STEP(s, , k2, 0.5 * h); deriv(&t, L, K, &k3);
          STEP(s, , k3, h); deriv(&t, L, K, &k4);
          St n; n.r = s.r + h / 6 * (k1.r + 2 * k2.r + 2 * k3.r + k4.r); n.u = s.u + h / 6 * (k1.u + 2 * k2.u + 2 * k3.u + k4.u);
          n.ph = s.ph + h / 6 * (k1.ph + 2 * k2.ph + 2 * k3.ph + k4.ph);
          n.vr = s.vr + h / 6 * (k1.vr + 2 * k2.vr + 2 * k3.vr + k4.vr); n.vu = s.vu + h / 6 * (k1.vu + 2 * k2.vu + 2 * k3.vu + k4.vu);
          if (n.u > 1) { n.u = 2 - n.u; n.vu = -n.vu; n.ph += M_PI; } if (n.u < -1) { n.u = -2 - n.u; n.vu = -n.vu; n.ph += M_PI; }
          /* crossed the equatorial plane: the disk */
          if (s.u * n.u < 0) {
            double f = s.u / (s.u - n.u), rr = s.r + f * (n.r - s.r), pp = s.ph + f * (n.ph - s.ph);
            if (rr > RIN && rr < ROUT) {
              double Om = 1 / (pow(rr, 1.5) + a);
              double ut = (pow(rr, 1.5) + a) / (pow(rr, 0.75) * sqrt(pow(rr, 1.5) - 3 * sqrt(rr) + 2 * a));
              double g = gcam / (ut * (1 - Om * L));
              double gb = pow(g, BEAM);                   /* BEAM = 1: true physics */
              double x = RIN / rr;
              double prof = pow(rr / RIN, -1.35) * pow(fmax(0, 1 - sqrt(x)), 0.35);   /* illustrative brightness profile */
              double T = TIN * pow(rr / RIN, -0.42) * gb;                             /* local colour, then shifted by g */
              double I = 3.0 * prof * pow(gb, 4) * DISK_GAIN;
              double c3[3]; bb(fmax(T, 1000), c3);
              double ang = pp - Om * TSIM;                 /* gas turns at its own orbital speed */
              double tex = disk_tex(rr, ang);
              double edge = fmin(1, (ROUT - rr) / 7.0) * fmin(1, (rr - RIN) / 0.08);
              double op = fmin(0.97, 0.3 + 0.7 * fmin(1, tex)) * edge;
              for (int k = 0; k < 3; k++) col[k] += trans * op * I * tex * c3[k];
              if (RING_ON > 0 && fabs(rr - RING_R) < 0.02 * RING_R) {     /* marker ring: "your orbit" */
                double w = 1 - fabs(rr - RING_R) / (0.02 * RING_R);
                col[0] += trans * RING_ON * w * 0.35; col[1] += trans * RING_ON * w * 0.9; col[2] += trans * RING_ON * w * 1.3;
              }
              if (SPOT_ON > 0) {                           /* "you": a small bright capsule on the orbit */
                double sp = SPOT_PH + TSIM / (pow(SPOT_R, 1.5) + a);
                double dx = rr * cos(pp) - SPOT_R * cos(sp), dz = rr * sin(pp) - SPOT_R * sin(sp);
                double dd = sqrt(dx * dx + dz * dz), R0 = 0.12 * SPOT_R;
                if (dd < 3 * R0) { double w = exp(-dd * dd / (R0 * R0)) * SPOT_ON * pow(fmin(g, 4), 3);
                  col[0] += trans * w * 2.2; col[1] += trans * w * 2.6; col[2] += trans * w * 3.2; }
              }
              trans *= (1 - op);
              if (trans < 0.01) done = 1;
            }
          }
          s = n;
          if (s.r < RH * 1.002 + 1e-3) { done = 1; break; }
          if (s.r > RESC && s.vr < 0) {
            /* far from the hole the path is nearly straight: take the direction of travel (backwards) in flat space */
            double rr = s.r, uu = s.u, ss2 = sqrt(fmax(1e-12, 1 - uu * uu));
            St dd; deriv(&s, L, K, &dd);
            double dr = -dd.r, du = -dd.u, dp = -dd.ph;            /* backwards in Mino time = forwards along the ray */
            double cph = cos(s.ph), sph = sin(s.ph);
            double dth = -du / ss2;
            double qx = dr * ss2 * cph + rr * uu * cph * dth - rr * ss2 * sph * dp;
            double qy = dr * ss2 * sph + rr * uu * sph * dth + rr * ss2 * cph * dp;
            double qz = dr * uu - rr * ss2 * dth;
            double qn = sqrt(qx * qx + qy * qy + qz * qz); qx /= qn; qy /= qn; qz /= qn;
            s.u = qz; s.ph = atan2(qy, qx);
            double th = acos(fmax(-1, fmin(1, s.u))), c[3];
            double vx = sin(th) * cos(s.ph), vy = sin(th) * sin(s.ph), vz = cos(th);
            double ty = vy * cos(SKY_TILT) - vz * sin(SKY_TILT), tz = vy * sin(SKY_TILT) + vz * cos(SKY_TILT);   /* tilt the galaxy */
            sky_at(acos(fmax(-1, fmin(1, tz))), atan2(ty, vx) + SKY_ROT, c);
            double gs = gcam, b = pow(gs, SKY_POW) * SKY_GAIN;           /* gravitational + Doppler shift of the sky */
            double tint = log(gs) * 0.6;                            /* blue when gs > 1 */
            col[0] += trans * c[0] * b * exp(-tint); col[1] += trans * c[1] * b; col[2] += trans * c[2] * b * exp(tint);
            done = 1;
          }
        }
        #pragma omp atomic
        STEPS += it;
        if (!done || mins2 < 2e-5) fail[(size_t)j * W + i] = 1;
        for (int k = 0; k < 3; k++) acc[k] += col[k];
      }
      float *o = out + ((size_t)j * W + i) * 3;
      if (pass == 0) for (int k = 0; k < 3; k++) o[k] = acc[k];
      else { for (int k = 0; k < 3; k++) o[k] = (o[k] + acc[k]) / 5.0f; }
    }
    if (pass == 0) {   /* mark pixels whose neighbours differ a lot (photon ring, disk edge, bright stars) */
      for (int j = 1; j < H - 1; j++) for (int i = 1; i < W - 1; i++) {
        float *o = out + ((size_t)j * W + i) * 3; double l0 = log(1e-4 + o[0] + o[1] + o[2]), mx = 0;
        int nb[4][2] = {{1,0},{-1,0},{0,1},{0,-1}};
        for (int q = 0; q < 4; q++) { float *p = out + ((size_t)(j + nb[q][1]) * W + i + nb[q][0]) * 3; double l = log(1e-4 + p[0] + p[1] + p[2]); mx = fmax(mx, fabs(l - l0)); }
        if (mx > 0.35) need[(size_t)j * W + i] = 1;
      }
      if (getenv("KERR_INFO")) { long c = 0; for (size_t q = 0; q < (size_t)W * H; q++) c += need[q]; fprintf(stderr, "supersampled %.1f%%\n", 100.0 * c / ((double)W * H)); }
    }
  }
  { long nf = 0;
    for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) if (fail[(size_t)j * W + i]) {
      nf++; int l = i - 1, r = i + 1; while (l >= 0 && fail[(size_t)j * W + l]) l--; while (r < W && fail[(size_t)j * W + r]) r++;
      float *o = out + ((size_t)j * W + i) * 3;
      for (int k = 0; k < 3; k++) { double a0 = l >= 0 ? out[((size_t)j * W + l) * 3 + k] : 0, b0 = r < W ? out[((size_t)j * W + r) * 3 + k] : a0; if (l < 0) a0 = b0;
        double w = (r - l) > 0 ? (double)(i - l) / (r - l) : 0.5; o[k] = a0 * (1 - w) + b0 * w; } }
    if (getenv("KERR_INFO")) fprintf(stderr, "filled %ld stuck rays\n", nf); }
  if (getenv("KERR_INFO")) fprintf(stderr, "steps/ray %.1f\n", STEPS / ((double)W * H));
  size_t L0 = strlen(outf);
  if (L0 > 4 && !strcmp(outf + L0 - 4, ".ppm")) post_write(out, W, H, EXPO, BLOOM, outf, SEED);
  else { FILE *fo = fopen(outf, "wb"); fwrite(out, sizeof(float), (size_t)W * H * 3, fo); fclose(fo); }
  free(out); free(need); free(fail);
  return 0;
}
/* ---- post: bloom at quarter size (3 blurs), ACES filmic, gamma 2.2, faint grain, 8-bit PPM ---- */
static void blur1(float *a, int w, int h, double sig) {
  int R = (int)ceil(sig * 3); double *k = malloc(sizeof(double) * (2 * R + 1)), ks = 0;
  for (int i = -R; i <= R; i++) { k[i + R] = exp(-0.5 * i * i / (sig * sig)); ks += k[i + R]; }
  for (int i = 0; i <= 2 * R; i++) k[i] /= ks;
  float *t = malloc(sizeof(float) * w * h * 3);
  for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) for (int c = 0; c < 3; c++) {
    double s = 0; for (int i = -R; i <= R; i++) { int xx = x + i; xx = xx < 0 ? 0 : xx >= w ? w - 1 : xx; s += k[i + R] * a[(y * w + xx) * 3 + c]; } t[(y * w + x) * 3 + c] = s; }
  for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) for (int c = 0; c < 3; c++) {
    double s = 0; for (int i = -R; i <= R; i++) { int yy = y + i; yy = yy < 0 ? 0 : yy >= h ? h - 1 : yy; s += k[i + R] * t[(yy * w + x) * 3 + c]; } a[(y * w + x) * 3 + c] = s; }
  free(t); free(k);
}
static void post_write(float *img, int W, int H, double ex, double bl, const char *outf, int seed) {
  int w = W / 4, h = H / 4; float *q = calloc((size_t)w * h * 3, sizeof(float));
  for (int y = 0; y < h * 4; y++) for (int x = 0; x < w * 4; x++) for (int c = 0; c < 3; c++) q[((y / 4) * w + x / 4) * 3 + c] += img[((size_t)y * W + x) * 3 + c] * ex / 16;
  float *b1 = malloc(sizeof(float) * w * h * 3), *b2 = malloc(sizeof(float) * w * h * 3), *b3 = malloc(sizeof(float) * w * h * 3);
  memcpy(b1, q, sizeof(float) * w * h * 3); memcpy(b2, q, sizeof(float) * w * h * 3); memcpy(b3, q, sizeof(float) * w * h * 3);
  blur1(b1, w, h, 2.5); blur1(b2, w, h, 10); blur1(b3, w, h, 30);
  for (size_t i = 0; i < (size_t)w * h * 3; i++) q[i] = 0.5 * b1[i] + 0.35 * b2[i] + 0.15 * b3[i];
  FILE *fo = fopen(outf, "wb"); fprintf(fo, "P6\n%d %d\n255\n", W, H);
  unsigned char *row = malloc(W * 3); unsigned rs = 2463534242u + seed * 7919u;
  for (int y = 0; y < H; y++) {
    double fy = (y + 0.5) / 4 - 0.5; int y0 = (int)floor(fy); double ty = fy - y0; int y1 = y0 + 1; if (y0 < 0) y0 = 0; if (y1 >= h) y1 = h - 1; if (y0 >= h) y0 = h - 1;
    for (int x = 0; x < W; x++) {
      double fx = (x + 0.5) / 4 - 0.5; int x0 = (int)floor(fx); double tx = fx - x0; int x1 = x0 + 1; if (x0 < 0) x0 = 0; if (x1 >= w) x1 = w - 1; if (x0 >= w) x0 = w - 1;
      rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; double n = ((rs & 65535) / 65535.0 - 0.5) * 0.012;
      for (int c = 0; c < 3; c++) {
        double bb = (q[(y0 * w + x0) * 3 + c] * (1 - tx) + q[(y0 * w + x1) * 3 + c] * tx) * (1 - ty) + (q[(y1 * w + x0) * 3 + c] * (1 - tx) + q[(y1 * w + x1) * 3 + c] * tx) * ty;
        double v = (img[((size_t)y * W + x) * 3 + c] * ex + bl * bb) * 0.6;
        v = (v * (2.51 * v + 0.03)) / (v * (2.43 * v + 0.59) + 0.14);
        v = pow(fmin(1, fmax(0, v)), 1 / 2.2) + n;
        row[x * 3 + c] = (unsigned char)fmin(255, fmax(0, v * 255 + 0.5));
      }
    }
    fwrite(row, 1, W * 3, fo);
  }
  fclose(fo); free(row); free(q); free(b1); free(b2); free(b3);
}
/* job mode: kerr -jobs file.txt [stride offset]  -- each line: argv[1..] of a single frame; skips frames whose output exists */
int main(int argc, char **argv) {
  if (argc >= 3 && !strcmp(argv[1], "-jobs")) {
    int stride = argc > 3 ? atoi(argv[3]) : 1, off = argc > 4 ? atoi(argv[4]) : 0;
    FILE *jf = fopen(argv[2], "r"); if (!jf) { fprintf(stderr, "no job file\n"); return 1; }
    char line[4096]; int n = 0;
    while (fgets(line, sizeof line, jf)) {
      if (line[0] == '#' || strlen(line) < 5) continue;
      if ((n++ % stride) != off) continue;
      char *av[64]; int ac = 1; av[0] = argv[0];
      for (char *tk = strtok(line, " \t\n"); tk && ac < 63; tk = strtok(0, " \t\n")) av[ac++] = tk;
      FILE *ex = fopen(av[13], "rb"); if (ex) { fclose(ex); continue; }
      char tmp[1024]; snprintf(tmp, sizeof tmp, "%s.part.ppm", av[13]); char *final = av[13]; av[13] = tmp;
      frame(ac, av); rename(tmp, final);
      fprintf(stderr, "done %s\n", final);
    }
    fclose(jf); return 0;
  }
  return frame(argc, argv);
}
