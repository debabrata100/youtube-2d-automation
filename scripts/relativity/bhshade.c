/* Re-shade a black hole's turning disk from a geometry cache written by bh (BH_CACHE=file). The light paths never
   change while the camera stays still; only the gas moves, each ring at its own orbital speed. So each frame is just
   the stored sky plus every stored disk crossing times its texture at time t: about 0.1-0.3 s per 1080p frame.
   usage: bhshade cache.bin exposure t0 dt nframes out
     out = "-"           -> raw rgb24 frames on stdout (pipe into ffmpeg -f rawvideo -pix_fmt rgb24 -s WxH -i -)
     out = name%04d.ppm  -> one PPM per frame
   exposure scales the disk only (bh's own exposure is already baked into the cache; 1.0 keeps it). */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
typedef struct { float r, ang, c[3]; } Cross;
static float NZ[256 * 256];
static void nz_init(void) { unsigned s = 12345; for (int k = 0; k < 256 * 256; k++) { s = s * 1664525u + 1013904223u; NZ[k] = (s >> 8) / 16777216.0f; } }
static double nz(double u, double v, int P) {
  int i0 = (int)floor(u), j0 = (int)floor(v); double fu = u - i0, fv = v - j0;
  fu = fu * fu * (3 - 2 * fu); fv = fv * fv * (3 - 2 * fv);
  int i1 = i0 + 1, j1 = (j0 + 1) % P; i0 &= 255; i1 &= 255; j0 %= P; if (j0 < 0) j0 += P; if (j1 < 0) j1 += P;
  double a = NZ[i0 * 256 + j0], b = NZ[i1 * 256 + j0], c = NZ[i0 * 256 + j1], d = NZ[i1 * 256 + j1];
  return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv;
}
static double fbm(double lr, double ang) {
  double t = 0, amp = 0.5, fr = 1; double a = ang / (2 * M_PI); a -= floor(a);
  for (int o = 0; o < 4; o++) { int P = (int)(8 * fr); t += amp * nz(lr * 14 * fr + 37 * o, a * P, P); amp *= 0.5; fr *= 2; }
  return t;
}
/* Orbiting clumps: short in angle, so they visibly travel round (the streaky fbm alone slides along itself). */
static double clumps(double lr, double ang) {
  double a = ang / (2 * M_PI); a -= floor(a);
  double c = nz(lr * 5 + 11, a * 18, 18) * 0.65 + nz(lr * 11 + 23, a * 36, 36) * 0.35;
  c = fmax(0, c - 0.48) / 0.52; return c * c * 2.2;
}
static unsigned char tone(double c) { c *= 0.6; c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14); c = pow(fmin(1, fmax(0, c)), 1 / 2.2); return (unsigned char)(c * 255 + .5); }
int main(int argc, char **argv) {
  if (argc < 7) { fprintf(stderr, "usage: bhshade cache exposure t0 dt n out\n"); return 1; }
  FILE *fc = fopen(argv[1], "rb"); if (!fc) { fprintf(stderr, "no cache\n"); return 1; }
  int hdr[4]; double par[2]; if (fread(hdr, sizeof hdr, 1, fc) != 1 || hdr[0] != 0x42484331) { fprintf(stderr, "bad cache\n"); return 1; }
  if (fread(par, sizeof par, 1, fc) != 1) return 1;
  int W = hdr[1], H = hdr[2]; size_t N = (size_t)W * H;
  float *base = malloc(N * 3 * sizeof(float)); unsigned short *cnt = malloc(N * sizeof(unsigned short));
  if (fread(base, sizeof(float), N * 3, fc) != N * 3 || fread(cnt, sizeof(unsigned short), N, fc) != N) return 2;
  size_t *off = malloc((N + 1) * sizeof(size_t)); off[0] = 0; for (size_t q = 0; q < N; q++) off[q + 1] = off[q] + cnt[q];
  Cross *cr = malloc(off[N] * sizeof(Cross) + 1); if (fread(cr, sizeof(Cross), off[N], fc) != off[N]) return 3; fclose(fc);
  float *lr = malloc(off[N] * sizeof(float) + 1), *om = malloc(off[N] * sizeof(float) + 1);
  for (size_t k = 0; k < off[N]; k++) { lr[k] = logf(cr[k].r); om[k] = sqrtf(0.5f / (cr[k].r * cr[k].r * cr[k].r)); }
  fprintf(stderr, "bhshade: %dx%d, %zu disk crossings\n", W, H, off[N]);
  nz_init();
  double ex = atof(argv[2]), t0 = atof(argv[3]), dt = atof(argv[4]); int n = atoi(argv[5]); const char *out = argv[6];
  unsigned char *img = malloc(N * 3);
  for (int f = 0; f < n; f++) {
    double t = t0 + f * dt;
    #pragma omp parallel for schedule(dynamic, 8)
    for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
      size_t q = (size_t)j * W + i; double c[3] = { base[q * 3], base[q * 3 + 1], base[q * 3 + 2] };
      for (size_t k = off[q]; k < off[q + 1]; k++) {
        double an = cr[k].ang + om[k] * t; double tex = (0.30 + 1.1 * fbm(lr[k], an) + clumps(lr[k], an)) * ex;
        c[0] += cr[k].c[0] * tex; c[1] += cr[k].c[1] * tex; c[2] += cr[k].c[2] * tex;
      }
      for (int k = 0; k < 3; k++) img[q * 3 + k] = tone(c[k]);
    }
    if (out[0] == '-' && out[1] == 0) fwrite(img, 1, N * 3, stdout);
    else { char nm[1024]; snprintf(nm, sizeof nm, out, f); FILE *fo = fopen(nm, "wb"); fprintf(fo, "P6\n%d %d\n255\n", W, H); fwrite(img, 1, N * 3, fo); fclose(fo); }
  }
  return 0;
}
