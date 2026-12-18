// Satin "spacetime cloth" renderer for the Sun's-life Short.
// The sheet height is z(x,y) = -sum m / sqrt(r^2 + s^2) + ripples. A polar mesh around (pcx, pcy), dense near the
// centre, is rasterised with a z-buffer; every pixel then re-evaluates the exact height and the analytic gradient, so
// the shading is smooth however coarse the mesh is. Output: linear RGB float and view depth (1e9 where empty).
// Build: gcc -O3 -march=native -ffast-math -fPIC -shared cloth.c -o libcloth.so -lm
#include <math.h>
#include <stdlib.h>
#include <string.h>

typedef struct { float x, y, m, s; } Mass;
typedef struct { float x, y, age, amp; } Ripple;

static int NM, NR; static const Mass *MS; static const Ripple *RP;

static inline float smooth01(float e0, float e1, float x) {
    float t = (x - e0) / (e1 - e0); t = t < 0 ? 0 : (t > 1 ? 1 : t); return t * t * (3 - 2 * t);
}

// height and gradient
static inline float surf(float x, float y, float *gx, float *gy) {
    float z = 0, dx = 0, dy = 0;
    for (int i = 0; i < NM; i++) {
        float ax = x - MS[i].x, ay = y - MS[i].y, q = ax * ax + ay * ay + MS[i].s * MS[i].s;
        float iq = 1.0f / sqrtf(q);
        z -= MS[i].m * iq;
        float k = MS[i].m * iq * iq * iq;      // d/dx (-m q^-1/2) = m x q^-3/2
        dx += k * ax; dy += k * ay;
    }
    for (int i = 0; i < NR; i++) {
        float a = RP[i].age; if (a <= 0) continue;
        float ax = x - RP[i].x, ay = y - RP[i].y, r = sqrtf(ax * ax + ay * ay) + 1e-4f;
        float front = 4.2f * a + 0.5f;
        float mask = 1.0f - smooth01(front - 1.2f, front, r);
        float env = RP[i].amp * expf(-a * 0.9f) * expf(-0.12f * r) * mask;
        float ph = 3.2f * r - 9.0f * a;
        z += env * sinf(ph);
        float dr = env * (3.2f * cosf(ph) - 0.12f * sinf(ph));
        dx += dr * ax / r; dy += dr * ay / r;
    }
    if (gx) { *gx = dx; *gy = dy; }
    return z;
}

static inline float hash2(int x, int y) {
    unsigned h = (unsigned)x * 374761393u + (unsigned)y * 668265263u; h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h & 0xffffff) / 16777215.0f;
}
static inline float vnoise(float x, float y) {
    int ix = (int)floorf(x), iy = (int)floorf(y); float fx = x - ix, fy = y - iy;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
    float a = hash2(ix, iy), b = hash2(ix + 1, iy), c = hash2(ix, iy + 1), d = hash2(ix + 1, iy + 1);
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
}

// cam: C[3] fw[3] rt[3] up[3] f cx cy  (16 floats)
// light: lx ly lz  r g b  intensity falloff   (8)   -- the star, a point light
// light2: same layout, a second point light (intensity 0 to disable)
// style: base rgb(3) sheen rgb(3) skyamb rgb(3) gndamb rgb(3) fog rgb(3) fogD gridSp gridStr spec specPow ao weave (21)
void render_cloth(int W, int H, const float *cam, int nm, const float *masses, int nr, const float *ripples,
                  int nl, const float *lights, const float *style, float pcx, float pcy, float Rmax,
                  int Nr, int Na, float *rgb, float *depth)
{
    NM = nm; MS = (const Mass *)masses; NR = nr; RP = (const Ripple *)ripples;
    const float *C = cam, *FW = cam + 3, *RT = cam + 6, *UP = cam + 9; float f = cam[12], cx = cam[13], cy = cam[14];
    // world positions per vertex (polar mesh, r = Rmax * (i/Nr)^2)
    int nv = (Nr + 1) * Na;
    float *sx = malloc(sizeof(float) * nv), *sy = malloc(sizeof(float) * nv), *iz = malloc(sizeof(float) * nv);
    float *wx = malloc(sizeof(float) * nv), *wy = malloc(sizeof(float) * nv);
    for (int i = 0; i <= Nr; i++) {
        float u = (float)i / Nr, r = Rmax * u * u;
        for (int j = 0; j < Na; j++) {
            float a = 6.28318531f * j / Na;
            float X = pcx + r * cosf(a), Y = pcy + r * sinf(a), Z = surf(X, Y, 0, 0);
            float dx = X - C[0], dy = Y - C[1], dz = Z - C[2];
            float vx = dx * RT[0] + dy * RT[1] + dz * RT[2], vy = dx * UP[0] + dy * UP[1] + dz * UP[2];
            float vz = dx * FW[0] + dy * FW[1] + dz * FW[2];
            int k = i * Na + j; wx[k] = X; wy[k] = Y;
            if (vz < 0.05f) { iz[k] = -1; sx[k] = sy[k] = 0; continue; }
            iz[k] = 1.0f / vz; sx[k] = cx + f * vx / vz; sy[k] = cy - f * vy / vz;
        }
    }
    float *bx = malloc(sizeof(float) * W * H), *by = malloc(sizeof(float) * W * H);
    for (int p = 0; p < W * H; p++) depth[p] = 1e9f;
    for (int i = 0; i < Nr; i++) for (int j = 0; j < Na; j++) {
        int j2 = (j + 1) % Na; int q[4] = { i * Na + j, i * Na + j2, (i + 1) * Na + j2, (i + 1) * Na + j };
        for (int t = 0; t < 2; t++) {
            int a = q[0], b = t ? q[2] : q[1], c = t ? q[3] : q[2];
            if (iz[a] < 0 || iz[b] < 0 || iz[c] < 0) continue;
            float x0 = sx[a], y0 = sy[a], x1 = sx[b], y1 = sy[b], x2 = sx[c], y2 = sy[c];
            float area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
            if (fabsf(area) < 1e-9f) continue;
            int minx = (int)floorf(fminf(x0, fminf(x1, x2))), maxx = (int)ceilf(fmaxf(x0, fmaxf(x1, x2)));
            int miny = (int)floorf(fminf(y0, fminf(y1, y2))), maxy = (int)ceilf(fmaxf(y0, fmaxf(y1, y2)));
            if (maxx < 0 || maxy < 0 || minx >= W || miny >= H) continue;
            if (minx < 0) minx = 0; if (miny < 0) miny = 0; if (maxx > W - 1) maxx = W - 1; if (maxy > H - 1) maxy = H - 1;
            float ia = 1.0f / area;
            for (int py = miny; py <= maxy; py++) for (int px = minx; px <= maxx; px++) {
                float X = px + .5f, Y = py + .5f;
                float w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) * ia;
                float w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) * ia;
                float w2 = 1 - w0 - w1;
                if (w0 < -1e-5f || w1 < -1e-5f || w2 < -1e-5f) continue;
                float izp = w0 * iz[a] + w1 * iz[b] + w2 * iz[c], d = 1.0f / izp;
                int p = py * W + px;
                if (d >= depth[p]) continue;
                depth[p] = d;
                bx[p] = (w0 * wx[a] * iz[a] + w1 * wx[b] * iz[b] + w2 * wx[c] * iz[c]) * d;
                by[p] = (w0 * wy[a] * iz[a] + w1 * wy[b] * iz[b] + w2 * wy[c] * iz[c]) * d;
            }
        }
    }
    const float *S = style;
    float fogD = S[15], gsp = S[16], gst = S[17], spk = S[18], spp = S[19], aok = S[20], weave = S[21];
    for (int p = 0; p < W * H; p++) {
        float *o = rgb + 3 * p;
        if (depth[p] > 1e8f) { o[0] = o[1] = o[2] = -1; continue; }
        float X = bx[p], Y = by[p], gx, gy, Z = surf(X, Y, &gx, &gy);
        float nx = -gx, ny = -gy, nz = 1, inl = 1.0f / sqrtf(nx * nx + ny * ny + nz * nz); nx *= inl; ny *= inl; nz *= inl;
        float vx = C[0] - X, vy = C[1] - Y, vz = C[2] - Z, vl = sqrtf(vx * vx + vy * vy + vz * vz); vx /= vl; vy /= vl; vz /= vl;
        float ndv = nx * vx + ny * vy + nz * vz; if (ndv < 0) { nx = -nx; ny = -ny; nz = -nz; ndv = -ndv; }
        float col[3] = { 0, 0, 0 };
        // ambient
        float hz = nz * .5f + .5f;
        for (int k = 0; k < 3; k++) col[k] = S[k] * (S[9 + k] * (1 - hz) + S[6 + k] * hz);
        // point lights
        for (int li = 0; li < nl; li++) {
            const float *Lt = lights + 8 * li; if (Lt[6] <= 0) continue;
            float lx = Lt[0] - X, ly = Lt[1] - Y, lz = Lt[2] - Z, ld = sqrtf(lx * lx + ly * ly + lz * lz); lx /= ld; ly /= ld; lz /= ld;
            float att = Lt[6] / (1 + (ld / Lt[7]) * (ld / Lt[7]));
            float ndl = nx * lx + ny * ly + nz * lz; float dif = ndl > 0 ? ndl : 0;
            dif = dif * .85f + .15f * (ndl * .5f + .5f);            // wrap: cloth scatters a little light round the edge
            float hx = lx + vx, hy = ly + vy, hzz = lz + vz, hl = sqrtf(hx * hx + hy * hy + hzz * hzz) + 1e-6f;
            float ndh = (nx * hx + ny * hy + nz * hzz) / hl; float sp = ndh > 0 ? powf(ndh, spp) : 0;
            for (int k = 0; k < 3; k++) col[k] += Lt[3 + k] * att * (S[k] * dif + spk * sp);
        }
        // satin sheen at grazing angles
        float sh = powf(1 - ndv, 3.0f);
        for (int k = 0; k < 3; k++) col[k] += S[3 + k] * sh;
        // weave: faint thread noise + seams
        float fp = depth[p] / f;                                     // world size of one pixel
        float tx = vnoise(X * 9.0f, Y * 9.0f) - .5f;
        float wv = 1 + weave * tx * (1 - smooth01(.02f, .08f, fp));
        float g = 0;
        if (gst > 0) {
            float u = X / gsp, v = Y / gsp, du = fabsf(u - roundf(u)), dv = fabsf(v - roundf(v));
            float w = fp / gsp * 1.3f + .012f;
            float lu = 1 - smooth01(0, w, du), lv = 1 - smooth01(0, w, dv);
            g = fmaxf(lu, lv) * gst * (1 - smooth01(.15f, .45f, w));
        }
        float ao = 1.0f / (1.0f + aok * (Z < 0 ? -Z : 0));
        for (int k = 0; k < 3; k++) col[k] = (col[k] * wv) * (1 - g * .5f) * ao + g * .06f;
        // fog
        float fg = 1 - expf(-depth[p] / fogD);
        for (int k = 0; k < 3; k++) o[k] = col[k] * (1 - fg) + S[12 + k] * fg;
    }
    free(sx); free(sy); free(iz); free(wx); free(wy); free(bx); free(by);
}

// height at many points (for placing bodies and particles on the cloth)
void surf_many(int n, const float *xy, int nm, const float *masses, int nr, const float *ripples, float *z) {
    NM = nm; MS = (const Mass *)masses; NR = nr; RP = (const Ripple *)ripples;
    for (int i = 0; i < n; i++) z[i] = surf(xy[2 * i], xy[2 * i + 1], 0, 0);
}
