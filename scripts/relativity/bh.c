/* Black-hole renderer: null geodesics in Schwarzschild spacetime (units: Schwarzschild radius rs = 1).
   Photon orbits obey  d2x/dl2 = -1.5 h^2 x / r^5  (h = |x cross v|), exact for Schwarzschild in these coordinates.
   Thin disk in the y=0 plane from r_in to r_out (Novikov-Thorne-like flux), observed colour from the redshift
   factor g = sqrt(1 - 1.5/r) / (1 + Omega*Lz) for circular orbits; intensity ~ g^4, temperature ~ g.
   Background: an equirectangular sky image (lensed). Output: binary PPM (16-bit linear -> tone-mapped 8-bit).
   usage: bh W H cam_r incl_deg fov_deg yaw_deg sky.ppm out.ppm [r_in r_out exposure disk_on Tbase tsim Rstar bend spin]
   Geometry cache for animation: with BH_CACHE=file set, the light paths are traced once and every disk crossing
   (radius, angle, weighted colour) is written to the file with the rest of the picture (sky, star); bhshade then
   re-shades the turning disk for any time t in a fraction of a second per frame. The camera must stay still. */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#ifdef _OPENMP
#include <omp.h>
#endif
typedef struct { int w, h; unsigned char *p; } Img;
typedef struct { float r, ang, c[3]; } Cross;                 /* one disk crossing, colour already weighted */
typedef struct { Cross *v; int n, cap; } CrossBuf;
static void cpush(CrossBuf *b, Cross c) { if (b->n == b->cap) { b->cap = b->cap ? b->cap * 2 : 256; b->v = realloc(b->v, sizeof(Cross) * b->cap); } b->v[b->n++] = c; }
/* periodic value noise in (radial, azimuthal) for the disk: elongated along the orbit like sheared gas */
static float NZ[256 * 256];
static void nz_init(void) { unsigned s = 12345; for (int k = 0; k < 256 * 256; k++) { s = s * 1664525u + 1013904223u; NZ[k] = (s >> 8) / 16777216.0f; } }
static double nz(double u, double v, int P) {   /* u: radial (wraps at 256), v: azimuthal, periodic with period P cells */
  int i0 = (int)floor(u), j0 = (int)floor(v); double fu = u - i0, fv = v - j0;
  fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv);
  int i1 = i0 + 1, j1 = (j0 + 1) % P; i0 &= 255; i1 &= 255; j0 %= P; if (j0 < 0) j0 += P; if (j1 < 0) j1 += P;
  double a = NZ[i0 * 256 + j0], b = NZ[i1 * 256 + j0], c = NZ[i0 * 256 + j1], d = NZ[i1 * 256 + j1];
  return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv;
}
static double fbm(double lr, double ang) {   /* ang in radians; azimuthal periods 8/16/32 cells over 2 pi keep it seamless */
  double t = 0, amp = 0.5, fr = 1; double a = ang / (2 * M_PI); a -= floor(a);
  for (int o = 0; o < 4; o++) { int P = (int)(8 * fr); t += amp * nz(lr * 14 * fr + 37 * o, a * P, P); amp *= 0.5; fr *= 2; }
  return t;
}
static Img load_ppm(const char *f) {
  Img im = {0, 0, 0}; FILE *fp = fopen(f, "rb"); if (!fp) { fprintf(stderr, "no sky %s\n", f); exit(1); }
  int mx; if (fscanf(fp, "P6 %d %d %d", &im.w, &im.h, &mx) != 3) exit(2); fgetc(fp);
  im.p = malloc((size_t)im.w * im.h * 3); if (fread(im.p, 1, (size_t)im.w * im.h * 3, fp) != (size_t)im.w * im.h * 3) exit(3); fclose(fp); return im;
}
static void bb(double T, double *c) {   /* blackbody colour (approx. Planckian locus in linear sRGB), normalised */
  double t = T / 100.0, r, g, b;
  if (t <= 66) r = 255; else r = 329.698727446 * pow(t - 60, -0.1332047592);
  if (t <= 66) g = 99.4708025861 * log(t) - 161.1195681661; else g = 288.1221695283 * pow(t - 60, -0.0755148492);
  if (t >= 66) b = 255; else if (t <= 19) b = 0; else b = 138.5177312231 * log(t - 10) - 305.0447927307;
  r = fmin(fmax(r, 0), 255) / 255; g = fmin(fmax(g, 0), 255) / 255; b = fmin(fmax(b, 0), 255) / 255;
  c[0] = pow(r, 2.2); c[1] = pow(g, 2.2); c[2] = pow(b, 2.2);
}
int main(int argc, char **argv) {
  if (argc < 9) { fprintf(stderr, "usage\n"); return 1; }
  int W = atoi(argv[1]), H = atoi(argv[2]); double R0 = atof(argv[3]), inc = atof(argv[4]) * M_PI / 180, fov = atof(argv[5]) * M_PI / 180, yaw = atof(argv[6]) * M_PI / 180;
  Img sky = load_ppm(argv[7]);
  double rin = argc > 9 ? atof(argv[9]) : 3.0, rout = argc > 10 ? atof(argv[10]) : 14.0, expo = argc > 11 ? atof(argv[11]) : 1.0;
  int disk_on = argc > 12 ? atoi(argv[12]) : 1; double Tbase = argc > 13 ? atof(argv[13]) : 6500; double tsim = argc > 14 ? atof(argv[14]) : 0; nz_init();
  double Rstar = argc > 15 ? atof(argv[15]) : 0;   /* > 0: a solid star of this radius (rs units), e.g. a neutron star */
  int bend = argc > 16 ? atoi(argv[16]) : 1;        /* 0: switch gravity's light bending off (flat-space comparison) */
  double spin = argc > 17 ? atof(argv[17]) : 0;     /* star rotation angle (rad) */
  /* camera: on a sphere of radius R0, polar angle inc from the disk axis (+y), looking at the origin */
  double cp[3] = { R0 * sin(inc) * sin(yaw), R0 * cos(inc), R0 * sin(inc) * cos(yaw) };
  double fw[3] = { -cp[0] / R0, -cp[1] / R0, -cp[2] / R0 }, up0[3] = { 0, 1, 0 }, rt[3], up[3];
  rt[0] = fw[1] * up0[2] - fw[2] * up0[1]; rt[1] = fw[2] * up0[0] - fw[0] * up0[2]; rt[2] = fw[0] * up0[1] - fw[1] * up0[0];
  double n = sqrt(rt[0] * rt[0] + rt[1] * rt[1] + rt[2] * rt[2]); for (int k = 0; k < 3; k++) rt[k] /= n;
  up[0] = rt[1] * fw[2] - rt[2] * fw[1]; up[1] = rt[2] * fw[0] - rt[0] * fw[2]; up[2] = rt[0] * fw[1] - rt[1] * fw[0];
  double tf = tan(fov / 2); double cdir[3] = { cp[0] / R0, cp[1] / R0, cp[2] / R0 };
  float *out = calloc((size_t)W * H * 3, sizeof(float));
  const char *cache = getenv("BH_CACHE");
  const char *nsmap = getenv("NS_MAP");            /* star surface map: the star is left out of the picture and its
                                                    surface coordinates are written instead, so a script can spin it */
  float *smap = nsmap ? calloc((size_t)W * H * 5, sizeof(float)) : 0;
  CrossBuf *rows = cache ? calloc(H, sizeof(CrossBuf)) : 0; unsigned short *cnt = cache ? calloc((size_t)W * H, sizeof(unsigned short)) : 0;
  #pragma omp parallel for schedule(dynamic, 4)
  for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
    double acc[3] = {0, 0, 0}; int SS = 2;          /* 2x2 supersampling: the photon ring is sub-pixel thin */
    int nc0 = cache ? rows[j].n : 0;
    for (int sj = 0; sj < SS; sj++) for (int si = 0; si < SS; si++) {
      double sx = ((i + (si + .5) / SS) / W * 2 - 1) * tf * W / H, sy = (1 - (j + (sj + .5) / SS) / H * 2) * tf;
      double d[3], x[3], v[3]; for (int k = 0; k < 3; k++) d[k] = fw[k] + sx * rt[k] + sy * up[k];
      double dn = sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); for (int k = 0; k < 3; k++) { v[k] = d[k] / dn; x[k] = cp[k]; }
      double hx = x[1] * v[2] - x[2] * v[1], hy = x[2] * v[0] - x[0] * v[2], hz = x[0] * v[1] - x[1] * v[0];
      double h2 = hx * hx + hy * hy + hz * hz;
      double Lz = -(x[2] * v[0] - x[0] * v[2]);      /* photon angular momentum about the disk axis (sign: prograde gas) */
      double col[3] = {0, 0, 0}, trans = 1.0; int done = 0;
      for (int it = 0; it < 4000 && !done; it++) {
        double r = sqrt(x[0] * x[0] + x[1] * x[1] + x[2] * x[2]);
        double dl = fmin(0.05 * r, 0.8) ; if (r < 3) dl = 0.02 * r;
        /* RK4 */
        double k1x[3], k1v[3], k2x[3], k2v[3], k3x[3], k3v[3], k4x[3], k4v[3], xt[3], vt[3];
        #define ACC(X, A) { double rr = sqrt(X[0]*X[0]+X[1]*X[1]+X[2]*X[2]); double f = bend ? -1.5 * h2 / (rr*rr*rr*rr*rr) : 0; A[0]=f*X[0]; A[1]=f*X[1]; A[2]=f*X[2]; }
        for (int k = 0; k < 3; k++) k1x[k] = v[k]; ACC(x, k1v);
        for (int k = 0; k < 3; k++) { xt[k] = x[k] + .5 * dl * k1x[k]; vt[k] = v[k] + .5 * dl * k1v[k]; } for (int k = 0; k < 3; k++) k2x[k] = vt[k]; ACC(xt, k2v);
        for (int k = 0; k < 3; k++) { xt[k] = x[k] + .5 * dl * k2x[k]; vt[k] = v[k] + .5 * dl * k2v[k]; } for (int k = 0; k < 3; k++) k3x[k] = vt[k]; ACC(xt, k3v);
        for (int k = 0; k < 3; k++) { xt[k] = x[k] + dl * k3x[k]; vt[k] = v[k] + dl * k3v[k]; } for (int k = 0; k < 3; k++) k4x[k] = vt[k]; ACC(xt, k4v);
        double xn[3], vn[3];
        for (int k = 0; k < 3; k++) { xn[k] = x[k] + dl / 6 * (k1x[k] + 2 * k2x[k] + 2 * k3x[k] + k4x[k]); vn[k] = v[k] + dl / 6 * (k1v[k] + 2 * k2v[k] + 2 * k3v[k] + k4v[k]); }
        if (disk_on && x[1] * xn[1] < 0) {          /* crossed the disk plane */
          double t = x[1] / (x[1] - xn[1]); double px = x[0] + t * (xn[0] - x[0]), pz = x[2] + t * (xn[2] - x[2]);
          double rr = sqrt(px * px + pz * pz);
          if (rr > rin && rr < rout) {
            double Om = sqrt(0.5 / (rr * rr * rr));                       /* M = 0.5 */
            double g = sqrt(1 - 1.5 / rr) / (1 + Om * Lz);
            double flux = pow(rr, -3) * (1 - sqrt(rin / rr));               /* Novikov-Thorne shape */
            double T = Tbase * pow(flux / 0.0014, 0.25) * g;                   /* observed colour temperature */
            double I = flux * pow(g, 4) * 900 * expo;
            double c3[3]; bb(fmax(T, 1200), c3);
            double ang = atan2(pz, px) + Om * tsim;            /* each ring turns at its own orbital speed */
            double fade = fmin(1, (rout - rr) / 3.0);
            double a = fmin(1, 0.97 * fade);
            if (cache) { Cross cr = { (float)rr, (float)atan2(pz, px), { 0, 0, 0 } };
              for (int k = 0; k < 3; k++) cr.c[k] = (float)(trans * a * I * c3[k] / (SS * SS));
              cpush(&rows[j], cr); }
            else { double tex = 0.35 + 1.3 * fbm(log(rr), ang); for (int k = 0; k < 3; k++) col[k] += trans * a * I * tex * c3[k]; }
            trans *= (1 - a);
            if (trans < 0.02) done = 1;
          }
        }
        for (int k = 0; k < 3; k++) { x[k] = xn[k]; v[k] = vn[k]; }
        double r2 = sqrt(x[0] * x[0] + x[1] * x[1] + x[2] * x[2]);
        if (Rstar > 0 && r2 < Rstar) {                                     /* hit the star's surface */
          double nn[3] = { x[0] / r2, x[1] / r2, x[2] / r2 };
          double lat = asin(fmax(-1, fmin(1, nn[1]))), lon = atan2(nn[0], nn[2]) + spin;
          double facing = nn[0] * cdir[0] + nn[1] * cdir[1] + nn[2] * cdir[2];
          double base[3]; if (facing >= 0) { base[0] = 0.55; base[1] = 0.75; base[2] = 1.0; } else { base[0] = 1.0; base[1] = 0.55; base[2] = 0.18; }
          double gl = fmin(fabs(sin(6 * lat)), fabs(sin(6 * lon)));                       /* 30-degree grid */
          double line = 0.35 + 0.65 * fmin(1, fmax(0, (gl - 0.03) / 0.05));
          double gtex = 0.8 + 0.4 * fbm(lat * 3 + 5, lon);
          double pole = exp(-pow((M_PI / 2 - fabs(lat)) / 0.22, 2)) * 2.5;              /* hot spots at the poles */
          double rsh = bend ? sqrt(1 - 1.0 / Rstar) : 1.0;                               /* gravitational redshift dims the light */
          double lam = 0.55 + 0.45 * fabs(v[0] * nn[0] + v[1] * nn[1] + v[2] * nn[2]) / sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]);
          if (smap) {
            float *m = smap + ((size_t)j * W + i) * 5;
            m[0] = lat; m[1] = lon - spin; m[2] += (facing >= 0 ? 1.f : -1.f) / (SS * SS); m[3] = lam; m[4] += trans * 0.9 * rsh * rsh * expo / (SS * SS);
          } else
          for (int k = 0; k < 3; k++) col[k] += trans * (base[k] * gtex * line * lam + pole) * 0.9 * rsh * rsh * expo;
          done = 1;
        }
        else if (r2 < 1.0005) { done = 1; }                                    /* horizon */
        else if (r2 > 60 && (x[0] * v[0] + x[1] * v[1] + x[2] * v[2]) > 0) {     /* escaped: sample the sky */
          double vn2 = sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
          double lon = atan2(v[0], v[2]), lat = asin(fmax(-1, fmin(1, v[1] / vn2)));
          int u = (int)((lon / (2 * M_PI) + .5) * sky.w) % sky.w, w = (int)((.5 - lat / M_PI) * sky.h); if (w >= sky.h) w = sky.h - 1; if (u < 0) u += sky.w;
          unsigned char *s = sky.p + ((size_t)w * sky.w + u) * 3;
          for (int k = 0; k < 3; k++) col[k] += trans * pow(s[k] / 255.0, 2.2);
          done = 1;
        }
      }
      for (int k = 0; k < 3; k++) acc[k] += col[k] / (SS * SS);
    }
    for (int k = 0; k < 3; k++) out[((size_t)j * W + i) * 3 + k] = acc[k];
    if (cache) cnt[(size_t)j * W + i] = (unsigned short)(rows[j].n - nc0);
  }
  if (cache) {   /* header, static picture (float RGB), crossings per pixel, then all crossings in pixel order */
    FILE *fc = fopen(cache, "wb"); int hdr[4] = { 0x42484331, W, H, 0 }; double par[2] = { rin, rout };
    fwrite(hdr, sizeof hdr, 1, fc); fwrite(par, sizeof par, 1, fc);
    fwrite(out, sizeof(float), (size_t)W * H * 3, fc); fwrite(cnt, sizeof(unsigned short), (size_t)W * H, fc);
    for (int j = 0; j < H; j++) fwrite(rows[j].v, sizeof(Cross), rows[j].n, fc);
    fclose(fc);
  }
  if (smap) {   /* header, background (linear float RGB, star left out), then lat, lon, facing, lambert, weight per pixel */
    FILE *fm = fopen(nsmap, "wb"); int hdr[4] = { 0x4E534D31, W, H, 5 };
    fwrite(hdr, sizeof hdr, 1, fm); fwrite(out, sizeof(float), (size_t)W * H * 3, fm); fwrite(smap, sizeof(float), (size_t)W * H * 5, fm); fclose(fm);
  }
  FILE *fo = fopen(argv[8], "wb"); fprintf(fo, "P6\n%d %d\n255\n", W, H);
  for (size_t q = 0; q < (size_t)W * H * 3; q++) {
    double c = out[q] * 0.6; c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14);   /* ACES filmic tone map */
    c = pow(fmin(1, fmax(0, c)), 1 / 2.2); fputc((int)(c * 255 + .5), fo);
  }
  fclose(fo); return 0;
}
