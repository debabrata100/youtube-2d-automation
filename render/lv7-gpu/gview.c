// LV7 galaxy look renderer: simulation particles -> smooth galaxy light (multi-level gaussian splats),
// sparse resolved stars, and dust absorption from a depth-binned optical-depth grid.
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { float C[3], fw[3], rt[3], up[3], f, cx, cy, znear; } Cam;

static inline float dot3(const float *a, const float *b) { return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]; }

static inline uint32_t hash(uint32_t x) { x ^= x >> 16; x *= 0x7feb352d; x ^= x >> 15; x *= 0x846ca68b; x ^= x >> 16; return x; }
static inline float urand(uint32_t *s) { *s = hash(*s + 0x9e3779b9u); return (*s >> 8) * (1.0f / 16777216.0f); }
static inline float grand(uint32_t *s) { float u = urand(s) + 1e-7f, v = urand(s); return sqrtf(-2.f * logf(u)) * cosf(6.2831853f * v); }

static int project(const Cam *c, const float *p, float *x, float *y, float *z) {
    float d[3] = {p[0] - c->C[0], p[1] - c->C[1], p[2] - c->C[2]};
    float zz = dot3(d, c->fw);
    if (zz < c->znear) return 0;
    *x = c->cx + c->f * dot3(d, c->rt) / zz; *y = c->cy - c->f * dot3(d, c->up) / zz; *z = zz; return 1;
}

static inline int zbin(float z, float zmin, float zmax, int NB) {
    float u = logf(z / zmin) / logf(zmax / zmin); int b = (int)(u * NB); return b < 0 ? 0 : (b >= NB ? NB - 1 : b);
}

// deposit a gaussian (sigma in pixels of that level) of rgb into buf (w x h x 3)
static void gdep(float *buf, int w, int h, float x, float y, float sg, const float *rgb) {
    int r = (int)ceilf(3.f * sg); int x0 = (int)floorf(x) - r, x1 = (int)floorf(x) + r + 1, y0 = (int)floorf(y) - r, y1 = (int)floorf(y) + r + 1;
    if (x1 < 0 || y1 < 0 || x0 >= w || y0 >= h) return;
    float inv = 1.f / (2.f * sg * sg), norm = 0.f;
    // normalise analytically to keep it cheap
    norm = 1.f / (6.2831853f * sg * sg);
    for (int yy = y0 < 0 ? 0 : y0; yy <= (y1 >= h ? h - 1 : y1); yy++) {
        float dy = yy + .5f - y; float ey = expf(-dy * dy * inv);
        for (int xx = x0 < 0 ? 0 : x0; xx <= (x1 >= w ? w - 1 : x1); xx++) {
            float dx = xx + .5f - x; float g = ey * expf(-dx * dx * inv) * norm;
            float *o = buf + 3 * (yy * w + xx); o[0] += rgb[0] * g; o[1] += rgb[1] * g; o[2] += rgb[2] * g;
        }
    }
}

// levels: level L has size (W>>(L+1)) x (H>>(L+1)); glow is one big array with offsets
void render(int N, const float *pos, const float *col, const float *hh, int nsub, float pointfrac, float ptmin,
            int ND, const float *dpos, const float *dtau, const float *dh,
            const float *camv, int W, int H, int NL, float *glow, float *stars,
            int NB, float zmin, float zmax, float glow_sigma_scale, float sgmax, float zglow, float pnear) {
    Cam c; memcpy(&c, camv, sizeof(Cam));
    // ---- dust grid at level 2 (W/8)
    int gw = W >> 2, gh = H >> 2; float fs = 1.f / 4.f;
    float *tau = (float *)calloc((size_t)gw * gh * NB, sizeof(float));
    for (int i = 0; i < ND; i++) {
        uint32_t s = hash(i * 7919u + 17u);
        for (int k = 0; k < 6; k++) {
            float p[3] = {dpos[3*i] + grand(&s) * dh[i] * .5f, dpos[3*i+1] + grand(&s) * dh[i] * .5f, dpos[3*i+2] + grand(&s) * dh[i] * .5f};
            float x, y, z; if (!project(&c, p, &x, &y, &z)) continue;
            float sg = dh[i] * c.f / z * fs * .6f; if (sg < .7f) sg = .7f; if (sg > 40.f) sg = 40.f;
            // tau per unit "column": dtau scaled so a face-on disc ~ tau 1
            float amt = dtau[i] / 6.f / (6.2831853f * sg * sg) * (c.f * c.f / (z * z)) * fs * fs;
            int b = zbin(z, zmin, zmax, NB);
            int r = (int)ceilf(3.f * sg); float inv = 1.f / (2.f * sg * sg);
            int xi = (int)floorf(x * fs), yi = (int)floorf(y * fs);
            for (int yy = yi - r; yy <= yi + r; yy++) { if (yy < 0 || yy >= gh) continue; float dy = yy + .5f - y * fs;
                for (int xx = xi - r; xx <= xi + r; xx++) { if (xx < 0 || xx >= gw) continue; float dx = xx + .5f - x * fs;
                    tau[((size_t)yy * gw + xx) * NB + b] += amt * expf(-(dx*dx + dy*dy) * inv); } }
        }
    }
    { float *tmp = (float *)malloc((size_t)gw * gh * NB * sizeof(float));
      for (int pass = 0; pass < 3; pass++) {
        for (int y = 0; y < gh; y++) for (int x = 0; x < gw; x++) for (int b = 0; b < NB; b++) {
          float a = 0; int n = 0;
          for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= gw || Y >= gh) continue; a += tau[((size_t)Y * gw + X) * NB + b]; n++; }
          tmp[((size_t)y * gw + x) * NB + b] = a / n; }
        memcpy(tau, tmp, (size_t)gw * gh * NB * sizeof(float)); }
      free(tmp); }
    // cumulative optical depth in front of each bin
    for (size_t p = 0; p < (size_t)gw * gh; p++) { float acc = 0; float *t = tau + p * NB; for (int b = 0; b < NB; b++) { float v = t[b]; t[b] = acc + .5f * v; acc += v; } }

    size_t off[16]; size_t o = 0; for (int L = 0; L < NL; L++) { off[L] = o; o += (size_t)(W >> L) * (H >> L) * 3; }
    const float kr[3] = {.75f, 1.f, 1.35f};
    for (int i = 0; i < N; i++) {
        uint32_t s = hash(i * 2654435761u + 3u);
        for (int k = 0; k < nsub; k++) {
            float p[3] = {pos[3*i] + grand(&s) * hh[i], pos[3*i+1] + grand(&s) * hh[i], pos[3*i+2] + grand(&s) * hh[i]};
            float x, y, z; if (!project(&c, p, &x, &y, &z)) continue;
            if (x < -200 || y < -200 || x > W + 200 || y > H + 200) continue;
            float flux = 1.f / (z * z) / nsub;
            float rgb[3] = {col[3*i] * flux, col[3*i+1] * flux, col[3*i+2] * flux};
            int gx = (int)(x * fs), gy = (int)(y * fs);
            if (gx >= 0 && gy >= 0 && gx < gw && gy < gh) { float t = tau[((size_t)gy * gw + gx) * NB + zbin(z, zmin, zmax, NB)];
                for (int ch = 0; ch < 3; ch++) rgb[ch] *= expf(-t * kr[ch]); }
            // point part: a sparse set of resolved stars, brightness varied
            float u = urand(&s);
            int nearp = z < zglow;
            if (u < (nearp ? pnear : pointfrac)) {
                float a = flux * (col[3*i] + col[3*i+1] + col[3*i+2]);
                if (a > ptmin) {
                    float m = 1.f / (nearp ? pnear : pointfrac) * (.3f + 1.4f * urand(&s));
                    int xi = (int)floorf(x), yi = (int)floorf(y); float fx = x - xi, fy = y - yi;
                    for (int dy = 0; dy < 2; dy++) for (int dx = 0; dx < 2; dx++) { int X = xi + dx, Y = yi + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue;
                        float wgt = (dx ? fx : 1 - fx) * (dy ? fy : 1 - fy) * m * .25f; float *q = stars + 3 * ((size_t)Y * W + X);
                        q[0] += rgb[0] * wgt; q[1] += rgb[1] * wgt; q[2] += rgb[2] * wgt; }
                }
            }
            // smooth part: gaussian at the right level
            if (nearp) continue;
            float sg = hh[i] * c.f / z * glow_sigma_scale; if (sg < .6f) sg = .6f; if (sg > sgmax) sg = sgmax;
            int L = 0; float sL = sg; while (sL > 4.f && L < NL - 1) { L++; sL *= .5f; }
            int lw = W >> L, lh = H >> L; float sc = 1.f / (float)(1 << L);
            float ar = 1.f / ((float)(1 << L) * (float)(1 << L)); float g[3] = {rgb[0] * .75f * ar, rgb[1] * .75f * ar, rgb[2] * .75f * ar};
            gdep(glow + off[L], lw, lh, x * sc, y * sc, sL < .6f ? .6f : sL, g);
        }
    }
    free(tau);
}
