// LV7 restricted N-body (same physics as Short 42's galaxy_sim.py, in C, many more stars).
// Centres: two Hernquist halos on a mutual orbit with dynamical friction. Stars: test particles.
#include <math.h>
#include <stdlib.h>
#include <string.h>
#define G 43009.0
static double M1 = 100, A1 = 18, M2 = 150, A2 = 22, BETA = 1.2, R0D = 40, TU = 0.9778;

static inline void hern(const double *d, double M, double a, double *acc) {
    double r = sqrt(d[0]*d[0] + d[1]*d[1] + d[2]*d[2]) + 1e-4; double k = -G * M / (r * (r + a) * (r + a));
    acc[0] += k * d[0]; acc[1] += k * d[1]; acc[2] += k * d[2];
}

static void cen_acc(const double *x1, const double *x2, const double *v1, const double *v2, double t, double *a1, double *a2) {
    double MT = M1 + M2, d[3] = {x2[0]-x1[0], x2[1]-x1[1], x2[2]-x1[2]};
    double r = sqrt(d[0]*d[0] + d[1]*d[1] + d[2]*d[2]);
    double late = (t > 5.0 / TU) ? 1.0 : 0.0;
    double fac = 1.0 / (1.0 + (r / R0D) * (r / R0D)) + 2.5 * exp(-(r / 30.0) * (r / 30.0)) * late;
    for (int k = 0; k < 3; k++) {
        double fr = -G * MT * d[k] / (r * (r + 20.0) * (r + 20.0));
        double df = -BETA * (v2[k] - v1[k]) * fac;
        double ar = fr + df; a1[k] = -M2 / MT * ar; a2[k] = M1 / MT * ar;
    }
}

// Pass 1: centres. Returns the number of steps; fills hs[], X1[], X2[] (positions at each step boundary, n+1 entries)
// and snapstep[j] = step boundary index of snapshot j.
int centres(double dt, int ntarg, const double *targ, int maxs, double *hs, double *X1, double *X2, int *snapstep, double *x10, double *x20, double *v10, double *v20) {
    double x1[3], x2[3], v1[3], v2[3], a1[3], a2[3];
    memcpy(x1, x10, 24); memcpy(x2, x20, 24); memcpy(v1, v10, 24); memcpy(v2, v20, 24);
    double t = 0; int n = 0, j = 0;
    memcpy(X1, x1, 24); memcpy(X2, x2, 24);
    cen_acc(x1, x2, v1, v2, 0, a1, a2);
    while (j < ntarg && j < ntarg) {
        while (j < ntarg && t >= targ[j] - 1e-12) { snapstep[j++] = n; }
        if (j >= ntarg) break;
        double sep = sqrt((x2[0]-x1[0])*(x2[0]-x1[0]) + (x2[1]-x1[1])*(x2[1]-x1[1]) + (x2[2]-x1[2])*(x2[2]-x1[2]));
        double h = sep > 60 ? dt : dt / 2; if (t + h > targ[j]) h = targ[j] - t;
        if (n >= maxs) return -1;
        for (int k = 0; k < 3; k++) { v1[k] += a1[k] * h / 2; v2[k] += a2[k] * h / 2; x1[k] += v1[k] * h; x2[k] += v2[k] * h; }
        cen_acc(x1, x2, v1, v2, t + h, a1, a2);
        for (int k = 0; k < 3; k++) { v1[k] += a1[k] * h / 2; v2[k] += a2[k] * h / 2; }
        t += h; hs[n] = h; n++; memcpy(X1 + 3 * n, x1, 24); memcpy(X2 + 3 * n, x2, 24);
    }
    return n;
}

// Pass 2: stars (independent, parallel). out: ntarg x N x 3 float
void stars(int N, double *P, double *V, int nsteps, const double *hs, const double *X1, const double *X2, int ntarg, const int *snapstep, float *out) {
    #pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < N; i++) {
        double p[3] = {P[3*i], P[3*i+1], P[3*i+2]}, v[3] = {V[3*i], V[3*i+1], V[3*i+2]}, a[3];
        int j = 0;
        #define ACC(s) do { a[0] = a[1] = a[2] = 0; double d1[3] = {p[0]-X1[3*(s)], p[1]-X1[3*(s)+1], p[2]-X1[3*(s)+2]}, d2[3] = {p[0]-X2[3*(s)], p[1]-X2[3*(s)+1], p[2]-X2[3*(s)+2]}; hern(d1, M1, A1, a); hern(d2, M2, A2, a); } while (0)
        ACC(0);
        for (int s = 0; s <= nsteps; s++) {
            while (j < ntarg && snapstep[j] == s) { float *o = out + ((size_t)j * N + i) * 3; o[0] = p[0]; o[1] = p[1]; o[2] = p[2]; j++; }
            if (s == nsteps) break;
            double h = hs[s];
            for (int k = 0; k < 3; k++) { v[k] += a[k] * h / 2; p[k] += v[k] * h; }
            ACC(s + 1);
            for (int k = 0; k < 3; k++) v[k] += a[k] * h / 2;
        }
    }
}

// Like stars(), but saves only the snapshots whose saveidx[j] >= 0, with velocities (for checkpoints).
void stars_ckpt(int N, double *P, double *V, int nsteps, const double *hs, const double *X1, const double *X2, int ntarg, const int *snapstep, const int *saveidx, double *outP, double *outV) {
    #pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < N; i++) {
        double p[3] = {P[3*i], P[3*i+1], P[3*i+2]}, v[3] = {V[3*i], V[3*i+1], V[3*i+2]}, a[3];
        int j = 0;
        ACC(0);
        for (int s = 0; s <= nsteps; s++) {
            while (j < ntarg && snapstep[j] == s) { int k = saveidx[j]; if (k >= 0) { double *o = outP + ((size_t)k * N + i) * 3, *w = outV + ((size_t)k * N + i) * 3; o[0] = p[0]; o[1] = p[1]; o[2] = p[2];
                // velocity at the boundary: half-kick back is not needed for restart, we store the synchronised v
                w[0] = v[0]; w[1] = v[1]; w[2] = v[2]; } j++; }
            if (s == nsteps) break;
            double h = hs[s];
            for (int k = 0; k < 3; k++) { v[k] += a[k] * h / 2; p[k] += v[k] * h; }
            ACC(s + 1);
            for (int k = 0; k < 3; k++) v[k] += a[k] * h / 2;
        }
    }
}

// Advance all stars from step boundary s0 to s1 (same kick-drift-kick as above).
void advance(int N, double *P, double *V, int s0, int s1, const double *hs, const double *X1, const double *X2) {
    #pragma omp parallel for schedule(static)
    for (int i = 0; i < N; i++) {
        double p[3] = {P[3*i], P[3*i+1], P[3*i+2]}, v[3] = {V[3*i], V[3*i+1], V[3*i+2]}, a[3];
        ACC(s0);
        for (int s = s0; s < s1; s++) {
            double h = hs[s];
            for (int k = 0; k < 3; k++) { v[k] += a[k] * h / 2; p[k] += v[k] * h; }
            ACC(s + 1);
            for (int k = 0; k < 3; k++) v[k] += a[k] * h / 2;
        }
        P[3*i] = p[0]; P[3*i+1] = p[1]; P[3*i+2] = p[2]; V[3*i] = v[0]; V[3*i+1] = v[1]; V[3*i+2] = v[2];
    }
}
