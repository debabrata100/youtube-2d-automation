// theia3d: molten young Earth, Theia and the newborn Moon (ray-traced, lava crust + glowing cracks + heat front),
// plus additive particle splats for the impact debris, occluded by the planets.
// Build: gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC theia3d.c -o theia3d.so -lm
#include <math.h>
#include <stdint.h>
#include <string.h>

typedef struct { float x, y, z; } v3;
static inline v3 V(float x, float y, float z) { v3 r = {x, y, z}; return r; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline v3 nrm(v3 a) { float l = sqrtf(dot(a, a)); return mul(a, 1.f / (l + 1e-9f)); }
static inline float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }
static inline float smooth(float a, float b, float x) { float t = clampf((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); }

typedef struct { const uint8_t *p; int w, h, c; } tex;
static void samp(const tex *T, float u, float v, float *o) {
    u = u - floorf(u); float x = u * T->w - .5f, y = clampf(v, 0, 1) * T->h - .5f;
    int x0 = (int)floorf(x), y0 = (int)floorf(y); float fx = x - x0, fy = y - y0;
    int x1 = x0 + 1, y1 = y0 + 1; x0 = (x0 % T->w + T->w) % T->w; x1 = x1 % T->w;
    if (y0 < 0) y0 = 0; if (y1 >= T->h) y1 = T->h - 1; if (y0 >= T->h) y0 = T->h - 1;
    for (int k = 0; k < T->c; k++) {
        float a = T->p[(y0 * T->w + x0) * T->c + k], b = T->p[(y0 * T->w + x1) * T->c + k];
        float c = T->p[(y1 * T->w + x0) * T->c + k], d = T->p[(y1 * T->w + x1) * T->c + k];
        o[k] = ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy) / 255.f;
    }
}

// blackbody-ish ramp: T 0..1.6 -> deep red .. orange .. yellow .. white
static void heatcol(float T, float *c) {
    T = fmaxf(T, 0);
    float r = smooth(0.f, .35f, T) * 1.0f;
    float g = smooth(.25f, .85f, T) * .82f + smooth(.9f, 1.4f, T) * .18f;
    float b = smooth(.6f, 1.2f, T) * .45f + smooth(1.1f, 1.6f, T) * .45f;
    float k = .55f + .45f * smooth(0, .4f, T) + .6f * smooth(1.f, 1.6f, T);
    c[0] = r * k * 1.15f; c[1] = g * k; c[2] = b * k;
}

typedef struct {
    float c[3], r, spin, crack_gain, glow, heat_all, temp;   // centre, radius, rotation, crack emission, rim glow, global molten 0..1, its temperature
    float imp[3], front, ring, wound;                         // impact direction (unit), heat-front angle (rad), shock ring brightness, wound heat
    float tint[3];                                            // crust tint
    float uoff;                                               // texture offset (Theia / Moon use another patch)
    int on;
} body;

typedef struct {
    float cam[3], fwd[3], right[3], up[3], fov, sun[3], time;
    body b[3];                                                // 0 Earth, 1 Theia, 2 Moon
} scene;

static int hit_sphere(v3 o, v3 d, v3 c, float r, float *t0) {
    v3 oc = sub(o, c); float b = dot(oc, d), cc = dot(oc, oc) - r * r, h = b * b - cc;
    if (h < 0) return 0; h = sqrtf(h); *t0 = -b - h; return *t0 > 0;
}

static void shade_body(const scene *S, const body *B, const tex *Cr, const tex *Ck, v3 p, v3 d, float *out) {
    v3 c = V(B->c[0], B->c[1], B->c[2]), n = nrm(sub(p, c)), sun = V(S->sun[0], S->sun[1], S->sun[2]);
    float ca = cosf(-B->spin), sa = sinf(-B->spin);
    v3 q = V(n.x * ca - n.y * sa, n.x * sa + n.y * ca, n.z);
    float u = atan2f(q.y, q.x) / 6.2831853f + .5f + B->uoff, v = .5f - asinf(clampf(q.z, -1, 1)) / 3.14159265f;
    float al[3], ck[1], ck2[1]; samp(Cr, u, v, al); samp(Ck, u, v, ck); samp(Ck, u * 3.f + .37f, v * 3.f, ck2);
    float ndl = dot(n, sun), li = .04f + 1.05f * powf(fmaxf(ndl, 0), .9f);
    float col[3];
    for (int k = 0; k < 3; k++) col[k] = al[k] * B->tint[k] * li;
    // glowing cracks
    float crack = powf(ck[0], 1.6f) * .85f + powf(ck2[0], 2.f) * .35f;
    float em = crack * B->crack_gain, T = .45f + .3f * crack;
    // impact heat: a molten front spreading from the impact point, a bright shock ring on it, a white-hot wound
    float th = acosf(clampf(dot(n, V(B->imp[0], B->imp[1], B->imp[2])), -1, 1));
    float molten = fmaxf(smooth(B->front + .12f, B->front - .1f, th), B->heat_all);
    if (molten > 0) {
        float flow = .22f + 1.0f * ck2[0] + .75f * ck[0];
        em = em * (1 - molten) + molten * flow * 1.3f;
        T = T * (1 - molten) + molten * (B->temp * (.75f + .35f * ck[0]));
    }
    float ringv = B->ring * expf(-powf((th - B->front) / .05f, 2));
    float wound = B->wound * expf(-th * th / .06f);
    em += ringv * 1.6f + wound * 2.5f; T = fmaxf(T, ringv * 1.4f + wound * 1.5f);
    float hc[3]; heatcol(T, hc);
    // molten surfaces are emissive: crust darkens where it melts
    for (int k = 0; k < 3; k++) col[k] = col[k] * (1 - .8f * molten) + em * hc[k];
    // hot limb glow
    float fr = powf(fmaxf(1 - fmaxf(dot(n, mul(d, -1)), 0), 0), 2.5f) * B->glow;
    col[0] += fr * 1.0f; col[1] += fr * .42f; col[2] += fr * .12f;
    out[0] = col[0]; out[1] = col[1]; out[2] = col[2];
}

// img: W*H*3 float RGB (background in, frame out)
void render(float *img, int W, int H, const scene *S, const uint8_t *crp, int cw, int ch, const uint8_t *ckp, int kw, int kh, int ss) {
    tex Cr = {crp, cw, ch, 3}, Ck = {ckp, kw, kh, 1};
    v3 o = V(S->cam[0], S->cam[1], S->cam[2]), F = V(S->fwd[0], S->fwd[1], S->fwd[2]);
    v3 R = V(S->right[0], S->right[1], S->right[2]), U = V(S->up[0], S->up[1], S->up[2]);
    float th = tanf(S->fov * .5f), asp = (float)W / H;
    #pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        float *px = img + (y * W + x) * 3, acc[3] = {0, 0, 0};
        for (int sy = 0; sy < ss; sy++) for (int sx = 0; sx < ss; sx++) {
            float u = ((x + (sx + .5f) / ss) / W * 2 - 1) * th * asp, v = (1 - (y + (sy + .5f) / ss) / H * 2) * th;
            v3 d = nrm(add(F, add(mul(R, u), mul(U, v))));
            float best = 1e9f; int bi = -1, t0;
            for (int i = 0; i < 3; i++) {
                if (!S->b[i].on) continue; float tt;
                if (hit_sphere(o, d, V(S->b[i].c[0], S->b[i].c[1], S->b[i].c[2]), S->b[i].r, &tt) && tt < best) { best = tt; bi = i; }
            }
            float c[3] = {px[0], px[1], px[2]};
            if (bi >= 0) shade_body(S, &S->b[bi], &Cr, &Ck, add(o, mul(d, best)), d, c);
            // outer glow halos (for rays that miss or pass near a body)
            for (int i = 0; i < 3; i++) {
                const body *B = &S->b[i]; if (!B->on) continue;
                v3 cc = V(B->c[0], B->c[1], B->c[2]); float bb = dot(sub(cc, o), d); if (bb < 0) continue;
                if (bi >= 0 && bb > best + B->r && i != bi) continue;
                v3 cp = sub(add(o, mul(d, bb)), cc); float dm = sqrtf(dot(cp, cp)) / B->r;
                if (dm > 1.f) {
                    float g = (expf(-(dm - 1.f) / .035f) * .6f + expf(-(dm - 1.f) / .18f) * .22f) * B->glow;
                    float hc[3]; heatcol(fmaxf(B->temp, .55f), hc);
                    c[0] += g * hc[0]; c[1] += g * hc[1]; c[2] += g * hc[2];
                }
            }
            acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2];
        }
        float k = 1.f / (ss * ss); px[0] = acc[0] * k; px[1] = acc[1] * k; px[2] = acc[2] * k;
    }
}

// particles: N x 5 (x, y, z, temperature, brightness). Additive Gaussian splats into acc (W*H*3), hidden behind bodies.
void splat(float *acc, int W, int H, const scene *S, const float *P, int N, float size) {
    v3 o = V(S->cam[0], S->cam[1], S->cam[2]), F = V(S->fwd[0], S->fwd[1], S->fwd[2]);
    v3 R = V(S->right[0], S->right[1], S->right[2]), U = V(S->up[0], S->up[1], S->up[2]);
    float th = tanf(S->fov * .5f), asp = (float)W / H, foc = H * .5f / th;
    for (int i = 0; i < N; i++) {
        const float *q = P + i * 5; if (q[4] <= 0) continue;
        v3 p = V(q[0], q[1], q[2]), r = sub(p, o); float z = dot(r, F); if (z < .1f) continue;
        float dist = sqrtf(dot(r, r)); v3 d = mul(r, 1.f / dist); int hidden = 0;
        for (int b = 0; b < 3 && !hidden; b++) {
            if (!S->b[b].on) continue; float tt;
            if (hit_sphere(o, d, V(S->b[b].c[0], S->b[b].c[1], S->b[b].c[2]), S->b[b].r, &tt) && tt < dist - 1e-3f) hidden = 1;
        }
        if (hidden) continue;
        float sx = W * .5f + dot(r, R) / z * foc, sy = H * .5f - dot(r, U) / z * foc;
        float rad = fmaxf(.75f, size * foc / z);
        if (sx < -3 * rad || sy < -3 * rad || sx > W + 3 * rad || sy > H + 3 * rad) continue;
        float hc[3]; heatcol(q[3], hc);
        float e = q[4] / (rad * rad * 3.14159f) * (1.f / (rad * .8f) < 1.f ? 1.f : 1.f);
        int x0 = (int)floorf(sx - 2.2f * rad), x1 = (int)ceilf(sx + 2.2f * rad), y0 = (int)floorf(sy - 2.2f * rad), y1 = (int)ceilf(sy + 2.2f * rad);
        float inv = 1.f / (2 * rad * rad * .5f);
        for (int yy = y0; yy <= y1; yy++) { if (yy < 0 || yy >= H) continue;
            for (int xx = x0; xx <= x1; xx++) { if (xx < 0 || xx >= W) continue;
                float dx = xx + .5f - sx, dy = yy + .5f - sy, w = expf(-(dx * dx + dy * dy) * inv) * e;
                if (w < 1e-4f) continue; float *a = acc + (yy * W + xx) * 3;
                a[0] += w * hc[0]; a[1] += w * hc[1]; a[2] += w * hc[2];
            }
        }
    }
}
