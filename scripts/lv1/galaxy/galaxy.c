/* Long video 1: 3D Milky Way fly-through renderer (core). Labelled ILLUSTRATION in the video.
 *
 * Model (galactocentric, light-years; disc in the x-y plane, Sun at (-26700, 0, 50)):
 *   thin disc   exp(-(R-R0)/8500) sech^2(z/900), four log-spiral arms (pitch 12 deg) that boost young blue stars
 *   bar/bulge   triaxial exponential, axes 5000/2000/1300 ly, tilted 27 deg to the Sun-centre line, peak 300x solar
 *   nuclear cluster   1e6 x solar density at 3 ly, falling as r^-1.8 out to ~100 ly
 *   dust        exp(-(R-R0)/12000) sech^2(z/250), clumpy (2-octave value noise), arms x3, central molecular zone;
 *               normalised so the optical depth from the Sun to the centre is ~25 (about 27 magnitudes)
 * Stars: near the camera they are generated procedurally in 4 levels of cells (8, 32, 128, 512 ly, each covering
 * a distance shell with soft cross-fades); beyond ~3,000 ly a fixed set of precomputed particles carries the light
 * (far.bin from galaxy_model.py). Light is conserved across levels, so unresolved stars become the diffuse glow.
 *
 * Usage: galaxy far.bin frames.txt  > frames.f32
 *   frames.txt: one line per frame: px py pz  fx fy fz  ux uy uz  fov_deg  dust_scale  W H  seed_frame(ignored)
 *   output: W*H*3 float32 (linear RGB flux) per frame
 * Build: gcc -O3 -march=native -ffast-math -o galaxy galaxy.c -lm
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>

#define R0 26700.0f
#define PI 3.14159265f

/* ---------- hashing / RNG ---------- */
static inline uint64_t splitmix(uint64_t x) { x += 0x9E3779B97F4A7C15ULL; x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9ULL; x = (x ^ (x >> 27)) * 0x94D049BB133111EBULL; return x ^ (x >> 31); }
typedef struct { uint64_t s; } rng_t;
static inline uint64_t rnext(rng_t *r) { r->s ^= r->s << 13; r->s ^= r->s >> 7; r->s ^= r->s << 17; return r->s; }
static inline float runi(rng_t *r) { return (rnext(r) >> 40) * (1.0f / 16777216.0f); }

/* ---------- value noise ---------- */
static inline float hash3(int x, int y, int z, int salt) {
    uint64_t h = splitmix(((uint64_t)(uint32_t)x * 73856093ULL) ^ ((uint64_t)(uint32_t)y * 19349663ULL) ^ ((uint64_t)(uint32_t)z * 83492791ULL) ^ ((uint64_t)salt << 40));
    return (h >> 40) * (1.0f / 16777216.0f);
}
static inline float smooth(float t) { return t * t * (3 - 2 * t); }
static float vnoise(float x, float y, float z, int salt) {
    int ix = (int)floorf(x), iy = (int)floorf(y), iz = (int)floorf(z);
    float fx = smooth(x - ix), fy = smooth(y - iy), fz = smooth(z - iz);
    float c000 = hash3(ix, iy, iz, salt), c100 = hash3(ix + 1, iy, iz, salt), c010 = hash3(ix, iy + 1, iz, salt), c110 = hash3(ix + 1, iy + 1, iz, salt);
    float c001 = hash3(ix, iy, iz + 1, salt), c101 = hash3(ix + 1, iy, iz + 1, salt), c011 = hash3(ix, iy + 1, iz + 1, salt), c111 = hash3(ix + 1, iy + 1, iz + 1, salt);
    float a = c000 + (c100 - c000) * fx, b = c010 + (c110 - c010) * fx, c = c001 + (c101 - c001) * fx, d = c011 + (c111 - c011) * fx;
    float e = a + (b - a) * fy, f = c + (d - c) * fy; return e + (f - e) * fz;
}

/* ---------- galaxy model ---------- */
static const float PITCH = 12.0f * PI / 180.0f;
static float ARM_PHI0[4];
static const float BAR_ANG = 27.0f * PI / 180.0f;
static float A_DISC = 1.0f, A_BAR = 300.0f, A_NSC = 1.0e6f;

static inline float sech2(float x) { float c = coshf(fminf(fabsf(x), 30.0f)); return 1.0f / (c * c); }
static float arm_g(float x, float y) {                 /* 0..1, 1 on an arm ridge */
    float R = sqrtf(x * x + y * y); if (R < 3000) return 0;
    float phi = atan2f(y, x), lr = logf(R / R0) / tanf(PITCH), best = 0;
    for (int k = 0; k < 4; k++) {
        float d = phi - (ARM_PHI0[k] + lr); d = fmodf(d + 3 * PI, 2 * PI) - PI;      /* wrap to -pi..pi */
        float s = d * R; float g = expf(-(s * s) / (2 * 900.0f * 900.0f)); if (g > best) best = g;
    }
    return best;
}
typedef struct { float disc_old, disc_young, bar, nsc; } dens_t;
static dens_t density(float x, float y, float z) {
    dens_t D; float R = sqrtf(x * x + y * y);
    float d = A_DISC * expf(-(R - R0) / 8500.0f) * sech2(z / 900.0f);
    float inner = 1.0f - expf(-(R * R) / (2 * 2500.0f * 2500.0f));   /* the disc thins inside the bar */
    d *= 0.25f + 0.75f * inner;
    float g = arm_g(x, y);
    D.disc_old = d * 0.8f; D.disc_young = d * 0.2f * (0.15f + 4.0f * g);
    float c = cosf(BAR_ANG), s = sinf(BAR_ANG);
    float bx = (-c) * x + s * y, by = -s * x - c * y;                 /* bar frame (major axis toward the near end) */
    float q = sqrtf((bx / 5000.0f) * (bx / 5000.0f) + (by / 2000.0f) * (by / 2000.0f) + (z / 1300.0f) * (z / 1300.0f));
    D.bar = A_BAR * expf(-q * 2.2f);
    float r = sqrtf(R * R + z * z);
    D.nsc = 0; (void)r;   /* the nuclear cluster is drawn from its own particle set (nsc.bin), see render_frame */
    return D;
}
static inline float dens_total(dens_t D) { return D.disc_old + D.disc_young + D.bar + D.nsc; }

static float KAPPA = 1.0f, DUST_SCALE = 1.0f;
static float dust(float x, float y, float z) {
    float R = sqrtf(x * x + y * y);
    /* domain warp so lanes wander and break up instead of forming one straight stripe */
    float wx = 900.0f * (vnoise(x / 3000.0f, y / 3000.0f, z / 3000.0f, 5) - 0.5f), wz = 650.0f * (vnoise(x / 2500.0f, y / 2500.0f, 7.0f, 6) - 0.5f);
    float hz = 230.0f * (0.5f + 1.1f * vnoise(x / 1800.0f, y / 1800.0f, 3.0f, 8));
    float xs = x + wx, zs = z + wz;
    float d = expf(-(R - R0) / 12000.0f) * sech2(zs / hz) * (0.5f + 3.0f * arm_g(x, y));
    d *= 1.0f - 0.92f * expf(-(R * R) / (2 * 4200.0f * 4200.0f));                     /* the inner disc is cleared of dust (bar region) */
    d += 1.5f * expf(-(R * R) / (2 * 600.0f * 600.0f)) * sech2(z / 120.0f);          /* central molecular zone */
    float n = 0.45f * vnoise(xs / 240.0f, y / 240.0f, zs / 160.0f, 11) + 0.35f * vnoise(xs / 900.0f, y / 900.0f, zs / 600.0f, 23)
            + 0.20f * vnoise(xs / 70.0f, y / 70.0f, zs / 50.0f, 31);
    float clump = 0.03f + 3.4f * powf(n, 3.5f) * 2.2f;                                /* mean ~1; dark lanes and clear windows */
    return d * clump;
}
/* ---------- camera ---------- */
typedef struct { float p[3], f[3], u[3], r[3]; float fov, foc; int W, H; } cam_t;
static void cam_setup(cam_t *C) {
    float *f = C->f, *u = C->u, *r = C->r;
    float n = sqrtf(f[0]*f[0] + f[1]*f[1] + f[2]*f[2]); for (int i = 0; i < 3; i++) f[i] /= n;
    r[0] = f[1]*u[2] - f[2]*u[1]; r[1] = f[2]*u[0] - f[0]*u[2]; r[2] = f[0]*u[1] - f[1]*u[0];
    n = sqrtf(r[0]*r[0] + r[1]*r[1] + r[2]*r[2]); for (int i = 0; i < 3; i++) r[i] /= n;
    u[0] = r[1]*f[2] - r[2]*f[1]; u[1] = r[2]*f[0] - r[0]*f[2]; u[2] = r[0]*f[1] - r[1]*f[0];
    C->foc = (C->W * 0.5f) / tanf(C->fov * 0.5f * PI / 180.0f);
}
/* camera-space: returns depth (forward), sets screen x,y */
static inline float project(const cam_t *C, float x, float y, float z, float *sx, float *sy) {
    float dx = x - C->p[0], dy = y - C->p[1], dz = z - C->p[2];
    float zc = dx*C->f[0] + dy*C->f[1] + dz*C->f[2]; if (zc <= 0.01f) return -1;
    float xc = dx*C->r[0] + dy*C->r[1] + dz*C->r[2], yc = dx*C->u[0] + dy*C->u[1] + dz*C->u[2];
    *sx = C->W * 0.5f + C->foc * xc / zc; *sy = C->H * 0.5f - C->foc * yc / zc; return zc;
}

/* ---------- optical depth grid (per frame, camera relative) ---------- */
#define GX 160
#define GY 90
#define GB 64
static float TAU[GY][GX][GB];
static const float DMIN = 1.0f, DMAX = 150000.0f;
static inline float bin_d(int b) { return DMIN * powf(DMAX / DMIN, (b + 1.0f) / GB); }
static void build_tau(const cam_t *C) {
    float marg = 1.12f;
    for (int j = 0; j < GY; j++) for (int i = 0; i < GX; i++) {
        float sx = ((i + 0.5f) / GX - 0.5f) * C->W * marg, sy = ((j + 0.5f) / GY - 0.5f) * C->H * marg;
        float dir[3]; for (int k = 0; k < 3; k++) dir[k] = C->f[k] + (sx / C->foc) * C->r[k] - (sy / C->foc) * C->u[k];
        float n = sqrtf(dir[0]*dir[0] + dir[1]*dir[1] + dir[2]*dir[2]); for (int k = 0; k < 3; k++) dir[k] /= n;
        float acc = 0, prev = 0, ks = KAPPA * DUST_SCALE;
        for (int b = 0; b < GB; b++) {
            float d1 = bin_d(b);
            if (ks > 0) {
                /* only integrate where the dust lives (|z| < 1400 ly), with steps <= max(120 ly, 1% of distance) */
                float za = C->p[2] + dir[2] * prev, zb = C->p[2] + dir[2] * d1, a = prev, e = d1;
                if (fabsf(dir[2]) > 1e-6f) {
                    float t1 = (-1400.0f - C->p[2]) / dir[2], t2 = (1400.0f - C->p[2]) / dir[2]; if (t1 > t2) { float t = t1; t1 = t2; t2 = t; }
                    if (t1 > a) a = t1; if (t2 < e) e = t2;
                } else if (fabsf(za) > 1400.0f) e = a;
                (void)zb;
                if (e > a) {
                    float step = fmaxf(120.0f, 0.01f * e); int n = (int)ceilf((e - a) / step); if (n > 40) n = 40; float h = (e - a) / n;
                    for (int q = 0; q < n; q++) { float dm = a + (q + 0.5f) * h; acc += ks * dust(C->p[0] + dir[0]*dm, C->p[1] + dir[1]*dm, C->p[2] + dir[2]*dm) * h; }
                }
            }
            TAU[j][i][b] = acc; prev = d1;
        }
    }
}
static inline float tau_at(const cam_t *C, float sx, float sy, float d) {
    float marg = 1.12f;
    float u = ((sx - C->W * 0.5f) / (C->W * marg) + 0.5f) * GX - 0.5f, v = ((sy - C->H * 0.5f) / (C->H * marg) + 0.5f) * GY - 0.5f;
    int i = (int)floorf(u), j = (int)floorf(v); float fu = u - i, fv = v - j;
    if (i < 0) { i = 0; fu = 0; } if (j < 0) { j = 0; fv = 0; } if (i >= GX - 1) { i = GX - 2; fu = 1; } if (j >= GY - 1) { j = GY - 2; fv = 1; }
    float bb = logf(fmaxf(d, DMIN) / DMIN) / logf(DMAX / DMIN) * GB - 1.0f; int b = (int)floorf(bb); float fb = bb - b;
    if (b < 0) { b = 0; fb = 0; } if (b >= GB - 1) { b = GB - 2; fb = 1; }
    #define TB(jj, ii) (TAU[jj][ii][b] + (TAU[jj][ii][b + 1] - TAU[jj][ii][b]) * fb)
    float a = TB(j, i) + (TB(j, i + 1) - TB(j, i)) * fu, c = TB(j + 1, i) + (TB(j + 1, i + 1) - TB(j + 1, i)) * fu;
    float t = a + (c - a) * fv;
    if (d < bin_d(0)) t *= d / bin_d(0);
    return t;
}

/* ---------- splatting ---------- */
static float *IMG; static int W, H;
static float *GLOW; static int GW, GH;   /* 1/8-res buffer for unresolved light */
static void splat(float sx, float sy, float flux, const float *col) {
    if (flux <= 0) return;
    float s = 0.55f + 0.35f * log10f(1.0f + flux / 0.02f); if (s > 1.9f) s = 1.9f;
    if (flux < 0.004f || s < 0.62f) {                        /* bilinear deposit (unresolved light -> glow) */
        int ix = (int)floorf(sx - 0.5f), iy = (int)floorf(sy - 0.5f); float fx = sx - 0.5f - ix, fy = sy - 0.5f - iy;
        float w[4] = {(1-fx)*(1-fy), fx*(1-fy), (1-fx)*fy, fx*fy}; int px[4] = {ix, ix+1, ix, ix+1}, py[4] = {iy, iy, iy+1, iy+1};
        for (int k = 0; k < 4; k++) if (px[k] >= 0 && px[k] < W && py[k] >= 0 && py[k] < H) { float *o = IMG + 3 * (py[k] * W + px[k]); for (int c = 0; c < 3; c++) o[c] += flux * w[k] * col[c]; }
        return;
    }
    int r = (int)ceilf(2.6f * s); float inv = 1.0f / (2 * s * s), norm = 1.0f / (2 * PI * s * s);
    int x0 = (int)floorf(sx), y0 = (int)floorf(sy);
    for (int y = y0 - r; y <= y0 + r; y++) { if (y < 0 || y >= H) continue;
        float dy = y + 0.5f - sy;
        for (int x = x0 - r; x <= x0 + r; x++) { if (x < 0 || x >= W) continue;
            float dx = x + 0.5f - sx; float g = expf(-(dx*dx + dy*dy) * inv) * norm * flux; float *o = IMG + 3 * (y * W + x);
            o[0] += g * col[0]; o[1] += g * col[1]; o[2] += g * col[2]; } }
}

/* colours (linear RGB, roughly unit luminance) */
static const float COL_YOUNG[3] = {0.62f, 0.78f, 1.25f}, COL_OLD[3] = {1.12f, 0.95f, 0.78f}, COL_BULGE[3] = {1.25f, 0.90f, 0.62f}, COL_NSC[3] = {1.30f, 0.82f, 0.55f};
static const float COL_HOT[3] = {0.55f, 0.70f, 1.40f}, COL_RED[3] = {1.35f, 0.75f, 0.50f};

/* luminosity weight: Pareto tail (a few very bright stars), mean 1 */
static inline float lumw(rng_t *r) { float u = runi(r); float w = powf(1.0f - u * 0.99999f, -1.0f / 1.5f); if (w > 400) w = 400; return w / 2.6f; }

/* ---------- far particles ---------- */
typedef struct { float x, y, z, L, r, g, b; } part_t;
static part_t *FAR; static long NFAR; static part_t *NSC; static long NNSC;

static float shell_w(float d, float lo, float hi) {        /* weight of a level covering [lo, hi] with 20% soft edges */
    float w = 1;
    if (lo > 0) { if (d < 0.8f * lo) return 0; if (d < lo) w *= (d - 0.8f * lo) / (0.2f * lo); }
    if (d > hi) return 0; if (d > 0.8f * hi) w *= (hi - d) / (0.2f * hi);
    return w;
}

static const float LEVEL_L[4] = {8, 32, 128, 512};
static const float LAMBDA0 = 8.0f, LAMBDA_CAP = 220.0f;   /* stars per cell at solar density; cap per cell */

static void render_frame(cam_t *C) {
    memset(IMG, 0, sizeof(float) * 3 * W * H); memset(GLOW, 0, sizeof(float) * 3 * GW * GH);
    build_tau(C);
    float cosmax = cosf(0.5f * hypotf(C->W, C->H) / C->foc > 3 ? 1.4f : atanf(0.5f * hypotf(C->W, C->H) / C->foc) * 1.05f);
    /* near procedural levels */
    for (int lv = 0; lv < 4; lv++) {
        float L = LEVEL_L[lv], lo = lv ? 6 * LEVEL_L[lv - 1] : 0, hi = 6 * L; int rc = 6;
        int cx = (int)floorf(C->p[0] / L), cy = (int)floorf(C->p[1] / L), cz = (int)floorf(C->p[2] / L);
        for (int k = -rc; k <= rc; k++) for (int j = -rc; j <= rc; j++) for (int i = -rc; i <= rc; i++) {
            float ccx = (cx + i + 0.5f) * L, ccy = (cy + j + 0.5f) * L, ccz = (cz + k + 0.5f) * L;
            float vx = ccx - C->p[0], vy = ccy - C->p[1], vz = ccz - C->p[2]; float dc = sqrtf(vx*vx + vy*vy + vz*vz);
            if (dc > hi + 0.87f * L || dc < 0.8f * lo - 0.87f * L) continue;
            if (dc > 1.8f * L) { float cs = (vx*C->f[0] + vy*C->f[1] + vz*C->f[2]) / dc; if (cs < cosmax - 0.87f * L / dc) continue; }
            /* density bound for the cell: max of its centre and of its point nearest the galactic centre (bar / cluster peaks) */
            float nx = fminf(fmaxf(0.0f, (cx + i) * L), (cx + i + 1) * L), ny = fminf(fmaxf(0.0f, (cy + j) * L), (cy + j + 1) * L), nz = fminf(fmaxf(0.0f, (cz + k) * L), (cz + k + 1) * L);
            float rho_c = fmaxf(dens_total(density(ccx, ccy, ccz)), dens_total(density(nx, ny, nz)));
            if (rho_c < 1e-5f) continue;
            float lam = LAMBDA0 * rho_c, lumscale = 1.0f;                  /* candidates; acceptance rho(p)/rho_c keeps the mean right */
            if (lam > LAMBDA_CAP) { lumscale = lam / LAMBDA_CAP; lam = LAMBDA_CAP; }
            float Lstar = L * L * L / LAMBDA0;                                /* light per resolved star (solar-density units) */
            float Lglow = Lstar * (lumscale - 1.0f);                           /* light of the stars we did not draw -> diffuse glow */
            rng_t R; R.s = splitmix(((uint64_t)(uint32_t)(cx + i) << 42) ^ ((uint64_t)(uint32_t)(cy + j) << 21) ^ (uint64_t)(uint32_t)(cz + k) ^ ((uint64_t)lv << 60)) | 1;
            int ncand = (int)(lam + runi(&R)); if (ncand < 1) continue;
            for (int s = 0; s < ncand; s++) {
                float x = (cx + i + runi(&R)) * L, y = (cy + j + runi(&R)) * L, z = (cz + k + runi(&R)) * L;
                float acc_u = runi(&R), w = lumw(&R), pop = runi(&R);
                dens_t D = density(x, y, z); float rho = dens_total(D);
                if (acc_u * rho_c > rho) continue;                          /* rejection: follow the local density */
                float dx = x - C->p[0], dy = y - C->p[1], dz = z - C->p[2]; float d = sqrtf(dx*dx + dy*dy + dz*dz);
                float sw = shell_w(d, lo, hi); if (sw <= 0) continue;
                float sx, sy; if (project(C, x, y, z, &sx, &sy) <= 0) continue;
                if (sx < -8 || sx > W + 8 || sy < -8 || sy > H + 8) continue;
                const float *col; float t = pop * rho;
                if (t < D.disc_young) col = (w > 3 ? COL_HOT : COL_YOUNG); else if ((t -= D.disc_young) < D.disc_old) col = (w > 6 ? COL_RED : COL_OLD);
                else if ((t -= D.disc_old) < D.bar) col = COL_BULGE; else col = COL_NSC;
                float tau = tau_at(C, sx, sy, d);
                float att = sw / fmaxf(d * d, 0.25f) * expf(-tau);
                splat(sx, sy, Lstar * w * att, col);
                if (Lglow > 0) {                                   /* unresolved share: bilinear deposit, bloom spreads it */
                    float g = Lglow * att; int ix = (int)(sx / 8), iy = (int)(sy / 8);
                    if (ix >= 0 && ix < GW && iy >= 0 && iy < GH) { float *o = GLOW + 3 * (iy * GW + ix); o[0] += g * col[0]; o[1] += g * col[1]; o[2] += g * col[2]; }
                }
            }
        }
    }
    /* far particles */
    float lo = 6 * LEVEL_L[3];
    for (long n = 0; n < NFAR; n++) {
        part_t *P = &FAR[n];
        float dx = P->x - C->p[0], dy = P->y - C->p[1], dz = P->z - C->p[2]; float d2 = dx*dx + dy*dy + dz*dz;
        if (d2 < (0.8f * lo) * (0.8f * lo)) continue;
        float d = sqrtf(d2), sw = d < lo ? (d - 0.8f * lo) / (0.2f * lo) : 1;
        float sx, sy; if (project(C, P->x, P->y, P->z, &sx, &sy) <= 0) continue;
        if (sx < -8 || sx > W + 8 || sy < -8 || sy > H + 8) continue;
        float tau = tau_at(C, sx, sy, d); float col[3] = {P->r, P->g, P->b};
        splat(sx, sy, P->L * sw / d2 * expf(-tau), col);
    }
    /* nuclear star cluster particles: every distance (its light is too concentrated for the cell levels) */
    for (long n = 0; n < NNSC; n++) {
        part_t *P = &NSC[n];
        float dx = P->x - C->p[0], dy = P->y - C->p[1], dz = P->z - C->p[2]; float d2 = dx*dx + dy*dy + dz*dz; if (d2 < 0.04f) continue;
        float sx, sy; if (project(C, P->x, P->y, P->z, &sx, &sy) <= 0) continue;
        if (sx < -8 || sx > W + 8 || sy < -8 || sy > H + 8) continue;
        float tau = tau_at(C, sx, sy, sqrtf(d2)); float col[3] = {P->r, P->g, P->b};
        splat(sx, sy, P->L / d2 * expf(-tau), col);
    }
    /* unresolved light: blur the 1/8-res buffer (3 box passes ~ gaussian, radius 2 cells) and add it back smoothly */
    float *tmp = malloc(sizeof(float) * 3 * GW * GH);
    for (int pass = 0; pass < 4; pass++) {
        for (int y = 0; y < GH; y++) for (int x = 0; x < GW; x++) for (int c = 0; c < 3; c++) { float a = 0; int n = 0;
            for (int k = -4; k <= 4; k++) { int xx = x + k; if (xx >= 0 && xx < GW) { a += GLOW[3 * (y * GW + xx) + c]; n++; } } tmp[3 * (y * GW + x) + c] = a / n; }
        for (int y = 0; y < GH; y++) for (int x = 0; x < GW; x++) for (int c = 0; c < 3; c++) { float a = 0; int n = 0;
            for (int k = -4; k <= 4; k++) { int yy = y + k; if (yy >= 0 && yy < GH) { a += tmp[3 * (yy * GW + x) + c]; n++; } } GLOW[3 * (y * GW + x) + c] = a / n; }
    }
    free(tmp);
    for (int y = 0; y < H; y++) { float gy = (y + 0.5f) / 8 - 0.5f; int y0 = (int)floorf(gy); float fy = gy - y0; int y1 = y0 + 1; if (y0 < 0) y0 = 0; if (y1 >= GH) y1 = GH - 1; if (y0 >= GH) y0 = GH - 1;
        for (int x = 0; x < W; x++) { float gx = (x + 0.5f) / 8 - 0.5f; int x0 = (int)floorf(gx); float fx = gx - x0; int x1 = x0 + 1; if (x0 < 0) x0 = 0; if (x1 >= GW) x1 = GW - 1; if (x0 >= GW) x0 = GW - 1;
            for (int c = 0; c < 3; c++) {
                float a = GLOW[3 * (y0 * GW + x0) + c] * (1 - fx) + GLOW[3 * (y0 * GW + x1) + c] * fx, b = GLOW[3 * (y1 * GW + x0) + c] * (1 - fx) + GLOW[3 * (y1 * GW + x1) + c] * fx;
                IMG[3 * (y * W + x) + c] += (a * (1 - fy) + b * fy) / 64.0f;     /* per-pixel share of a 8x8 cell */
            } } }
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: galaxy far.bin frames.txt [nsc.bin] > out.f32\n"); return 1; }
    /* arms: one ridge crosses the Sun-centre line 5,000 ly inside the Sun (Sagittarius-Carina) */
    float base = PI - logf(21700.0f / R0) / tanf(PITCH);
    for (int k = 0; k < 4; k++) ARM_PHI0[k] = base + k * PI / 2;
    FILE *fp = fopen(argv[1], "rb"); fseek(fp, 0, SEEK_END); long sz = ftell(fp); fseek(fp, 0, SEEK_SET);
    NFAR = sz / sizeof(part_t); FAR = malloc(sz); if (fread(FAR, 1, sz, fp) != (size_t)sz) return 2; fclose(fp);
    if (argc > 3) { FILE *fn = fopen(argv[3], "rb"); fseek(fn, 0, SEEK_END); long s2 = ftell(fn); fseek(fn, 0, SEEK_SET); NNSC = s2 / sizeof(part_t); NSC = malloc(s2); if (fread(NSC, 1, s2, fn) != (size_t)s2) return 3; fclose(fn); }
    /* dust normalisation: optical depth Sun -> centre (midplane) = 25 at dust_scale 1 */
    { float acc = 0; int N = 4000; for (int i = 0; i < N; i++) { float x = -R0 + (i + 0.5f) * R0 / N; acc += dust(x, 0, 50 * (1 - (i + 0.5f) / N)) * R0 / N; } KAPPA = 25.0f / acc; fprintf(stderr, "kappa %.3e, %ld far particles\n", KAPPA, NFAR); }
    FILE *ff = fopen(argv[2], "r"); char line[512]; int nf = 0;
    while (fgets(line, sizeof line, ff)) {
        cam_t C; float ds; int seed;
        if (sscanf(line, "%f %f %f %f %f %f %f %f %f %f %f %d %d %d", &C.p[0], &C.p[1], &C.p[2], &C.f[0], &C.f[1], &C.f[2], &C.u[0], &C.u[1], &C.u[2], &C.fov, &ds, &C.W, &C.H, &seed) < 13) continue;
        if (!IMG || W != C.W || H != C.H) { W = C.W; H = C.H; free(IMG); IMG = malloc(sizeof(float) * 3 * W * H); GW = (W + 7) / 8; GH = (H + 7) / 8; free(GLOW); GLOW = malloc(sizeof(float) * 3 * GW * GH); }
        DUST_SCALE = ds; cam_setup(&C); render_frame(&C);
        fwrite(IMG, sizeof(float), 3 * W * H, stdout); fflush(stdout); nf++;
    }
    fprintf(stderr, "rendered %d frames\n", nf); return 0;
}
