// tide3d: ray-traced Earth (Blue Marble + clouds + night lights + atmosphere), a translucent tidal water shell
// (an ellipsoid stretched along the bulge axis) and the Moon. Renders RGB float (linear-ish 0..1) over a background.
// Build: gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC tide3d.c -o tide3d.so -lm
#include <math.h>
#include <stdint.h>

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

static void samp(const tex *T, float u, float v, float *o) {   // bilinear, u wraps, v clamps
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

static int hit_sphere(v3 o, v3 d, v3 c, float r, float *t0, float *t1) {
    v3 oc = sub(o, c); float b = dot(oc, d), cc = dot(oc, oc) - r * r, h = b * b - cc;
    if (h < 0) return 0; h = sqrtf(h); *t0 = -b - h; *t1 = -b + h; return *t1 > 0;
}

// ellipsoid centred at origin, semi-axis a along unit axis bx, 1 across: scale space along bx by 1/a
static int hit_ell(v3 o, v3 d, v3 bx, float a, float *t0, float *t1) {
    float k = 1.f / a - 1.f;
    v3 o2 = add(o, mul(bx, dot(o, bx) * k)), d2 = add(d, mul(bx, dot(d, bx) * k));
    float A = dot(d2, d2), B = dot(o2, d2), C = dot(o2, o2) - 1, h = B * B - A * C;
    if (h < 0) return 0; h = sqrtf(h); *t0 = (-B - h) / A; *t1 = (-B + h) / A; return *t1 > 0;
}

typedef struct {
    float cam[3], fwd[3], right[3], up[3], fov;     // camera
    float sun[3];
    float spin;                                       // Earth rotation (rad) about +z
    float bulge[3], amp;                              // tide axis (unit) and stretch (a = 1 + amp)
    float water_a;                                    // water visibility 0..1
    float moon[3], moon_r, moon_rot;                  // Moon centre, radius, rotation about z (keeps near side to Earth)
    float cloud_rot, time;
    float glow_tip;                                   // extra glow on the leading bulge tip 0..1
    float lead_axis[3];                               // leading bulge tip direction
} scene;

static void shade(const scene *S, const tex *E, const tex *Cl, const tex *Lm, const tex *Mo, v3 o, v3 d, float *bg, float *out) {
    v3 sun = V(S->sun[0], S->sun[1], S->sun[2]);
    float col[3] = {bg[0], bg[1], bg[2]};
    // --- Moon (opaque), possibly behind the Earth system
    float tm0, tm1, te0, te1, tw0, tw1, tc0, tc1;
    v3 mc = V(S->moon[0], S->moon[1], S->moon[2]);
    int hm = hit_sphere(o, d, mc, S->moon_r, &tm0, &tm1) && tm0 > 0;
    int he = hit_sphere(o, d, V(0, 0, 0), 1.f, &te0, &te1) && te0 > 0;
    v3 bx = V(S->bulge[0], S->bulge[1], S->bulge[2]);
    int hw = S->water_a > 0.001f && hit_ell(o, d, bx, 1.f + S->amp, &tw0, &tw1) && tw0 > 0;
    int hc = hit_sphere(o, d, V(0, 0, 0), 1.013f, &tc0, &tc1) && tc0 > 0;
    float tfront = 1e9f; if (he) tfront = te0; if (hw && tw0 < tfront) tfront = tw0; if (hc && tc0 < tfront) tfront = tc0;
    if (hm) {
        v3 p = add(o, mul(d, tm0)), n = nrm(sub(p, mc));
        // tidally locked: near side (lon 0) faces Earth (-mc direction)
        float ca = cosf(-S->moon_rot), sa = sinf(-S->moon_rot);
        v3 q = V(n.x * ca - n.y * sa, n.x * sa + n.y * ca, n.z);
        float lon = atan2f(q.y, q.x) + 3.14159265f, lat = asinf(clampf(q.z, -1, 1));
        float m[3]; samp(Mo, lon / 6.2831853f + .5f, .5f - lat / 3.14159265f, m);
        float ndl = dot(n, sun), li = smooth(-.08f, .35f, ndl) * (.15f + .95f * fmaxf(ndl, 0)) + .025f;
        float earthshine = .05f * fmaxf(dot(n, nrm(mul(mc, -1))), 0);
        for (int k = 0; k < 3; k++) col[k] = m[k] * (li + earthshine) * 1.08f;
        if (tm0 < tfront) { out[0] = col[0]; out[1] = col[1]; out[2] = col[2]; return; }
    }
    // --- atmosphere halo (for rays passing close to the Earth)
    float b = -dot(o, d); v3 cp = add(o, mul(d, b)); float dmin = sqrtf(dot(cp, cp));
    float cl_lit = smooth(-.35f, .35f, dot(nrm(cp), sun));
    // --- Earth surface
    if (he) {
        v3 p = add(o, mul(d, te0)), n = p;
        float ca = cosf(-S->spin), sa = sinf(-S->spin);
        v3 q = V(n.x * ca - n.y * sa, n.x * sa + n.y * ca, n.z);
        float lon = atan2f(q.y, q.x), lat = asinf(clampf(q.z, -1, 1));
        float u = lon / 6.2831853f + .5f, v = .5f - lat / 3.14159265f;
        float e[3], lm[2]; samp(E, u, v, e); samp(Lm, u, v, lm);
        float ndl = dot(n, sun);
        float day = smooth(-.1f, .22f, ndl), li = .02f + day * (.22f + 1.05f * powf(fmaxf(ndl, 0), .8f));
        float ocean = 1 - lm[0];
        v3 r = sub(mul(n, 2 * ndl), sun); float sp = powf(fmaxf(dot(r, mul(d, -1)), 0), 120) * .45f * ocean * day;
        for (int k = 0; k < 3; k++) col[k] = e[k] * li * 1.12f + sp * (k == 2 ? .95f : .85f);
        // city lights on the night side (precomputed sparse dots, land only)
        float night = 1 - smooth(-.12f, .06f, ndl);
        if (night > 0) { float city = lm[1] * night * .55f; col[0] += city * 1.0f; col[1] += city * .74f; col[2] += city * .42f; }
        // limb haze
        float fr = powf(fmaxf(1 - fmaxf(dot(n, mul(d, -1)), 0), 0), 3.f);
        float hz = fr * .8f * (.15f + .85f * smooth(-.3f, .3f, ndl));
        col[0] = col[0] * (1 - hz * .5f) + hz * .32f; col[1] = col[1] * (1 - hz * .5f) + hz * .55f; col[2] = col[2] * (1 - hz * .5f) + hz * 1.0f;
    }
    // --- clouds (between the surface and the viewer)
    if (hc && (!he || tc0 < te0 + 1e-3f)) {
        v3 p = add(o, mul(d, tc0)), n = nrm(p);
        float rot = -(S->spin * 1.02f + S->cloud_rot), ca = cosf(rot), sa = sinf(rot);
        v3 q = V(n.x * ca - n.y * sa, n.x * sa + n.y * ca, n.z);
        float lon = atan2f(q.y, q.x), lat = asinf(clampf(q.z, -1, 1)), c1[1];
        samp(Cl, lon / 6.2831853f + .5f, .5f - lat / 3.14159265f, c1);
        float ndl = dot(n, sun), li = .015f + smooth(-.1f, .2f, ndl) * (.3f + .95f * fmaxf(ndl, 0));
        float a = c1[0] * (he ? 1.f : .0f);
        for (int k = 0; k < 3; k++) col[k] = col[k] * (1 - a) + a * li * (k == 2 ? 1.0f : .97f);
    }
    // --- tidal water: on the globe, a glowing tint as deep as the tide is high; past the limb, the bulge itself
    if (hw) {
        float a_ = 1.f + S->amp, ph, band;
        float tip = 0;
        if (he) {
            v3 pe = add(o, mul(d, te0));
            float cth = dot(pe, bx), h = cth * cth;                       // tide height / max (cos^2 to the bulge axis)
            float ndl = dot(pe, sun), li = .35f + .75f * smooth(-.25f, .45f, ndl);
            ph = dot(pe, nrm(V(-bx.y, bx.x, 0))) * 30.f - S->time * 3.0f;
            band = .8f + .2f * sinf(ph) * sinf(cth * 11.f + S->time * 1.7f);
            tip = powf(fmaxf(dot(pe, V(S->lead_axis[0], S->lead_axis[1], S->lead_axis[2])), 0), 14) * S->glow_tip;
            float al = S->water_a * clampf(powf(h, 1.5f) * .85f * band + tip * .5f, 0, .85f);
            float wc[3] = {.12f * li + tip * .5f, .55f * li + tip * .7f, 1.0f * li + tip * .6f};
            for (int k = 0; k < 3; k++) col[k] = col[k] * (1 - al) + al * wc[k];
            // the water's edge: a thin bright contour where the tide is about half height
            float edge = expf(-powf((h - .5f) / .05f, 2)) * .18f * S->water_a;
            col[0] += edge * .3f; col[1] += edge * .7f; col[2] += edge;
        } else {
            float L = fmaxf(tw1 - tw0, 0);
            v3 p = add(o, mul(d, tw0)); float pb = dot(p, bx); v3 pp = sub(p, mul(bx, pb));
            v3 n = nrm(add(pp, mul(bx, pb / (a_ * a_))));
            float ndl = dot(n, sun), li = .3f + .8f * smooth(-.3f, .5f, ndl);
            float al = (1 - expf(-L * 7.f)) * S->water_a * .85f;
            float fr = powf(fmaxf(1 - fabsf(dot(n, d)), 0), 3.f);
            float wc[3] = {.10f * li + .3f * fr, .48f * li + .5f * fr, .95f * li + .6f * fr};
            for (int k = 0; k < 3; k++) col[k] = col[k] * (1 - al) + al * wc[k];
        }
    }
    // atmosphere glow outside the limb
    if (dmin > 1.f && b > 0) {
        float g = expf(-(dmin - 1.f) / .022f) * .75f + expf(-(dmin - 1.f) / .09f) * .18f;
        g *= .2f + .8f * cl_lit;
        col[0] += g * .30f; col[1] += g * .55f; col[2] += g * 1.0f;
    }
    out[0] = col[0]; out[1] = col[1]; out[2] = col[2];
}

// img: W*H*3 float RGB in/out (background in, frame out)
void render(float *img, int W, int H, const scene *S, const uint8_t *ep, int ew, int eh, const uint8_t *cp, int cw, int ch,
            const uint8_t *lp, int lw, int lh, const uint8_t *mp, int mw, int mh, int ss) {
    tex E = {ep, ew, eh, 3}, Cl = {cp, cw, ch, 1}, Lm = {lp, lw, lh, 2}, Mo = {mp, mw, mh, 3};
    v3 o = V(S->cam[0], S->cam[1], S->cam[2]), F = V(S->fwd[0], S->fwd[1], S->fwd[2]);
    v3 R = V(S->right[0], S->right[1], S->right[2]), U = V(S->up[0], S->up[1], S->up[2]);
    float th = tanf(S->fov * .5f), asp = (float)W / H;
    #pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        float *px = img + (y * W + x) * 3, acc[3] = {0, 0, 0}, bg[3] = {px[0], px[1], px[2]};
        for (int sy = 0; sy < ss; sy++) for (int sx = 0; sx < ss; sx++) {
            float u = ((x + (sx + .5f) / ss) / W * 2 - 1) * th * asp, v = (1 - (y + (sy + .5f) / ss) / H * 2) * th;
            v3 d = nrm(add(F, add(mul(R, u), mul(U, v)))); float c[3];
            shade(S, &E, &Cl, &Lm, &Mo, o, d, bg, c);
            acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2];
        }
        float k = 1.f / (ss * ss); px[0] = acc[0] * k; px[1] = acc[1] * k; px[2] = acc[2] * k;
    }
}
