/*
 * erdrot.h - Erdorientierung fuer Zeiten ausserhalb der Erd-BPC (ITRF93), statt des groben IAU_EARTH-Modells.
 * Praezession IAU 1976 (Lieske), Nutation IAU 1980 mit den vier groessten Termen (Meeus, < 0,5"),
 * Sternzeit GMST 1982 + Gleichung der Aequinoktien, UT1 = UTC (|UT1-UTC| < 0,9 s, am Aequator < 0,4 km),
 * ohne Polbewegung (< 15 m) und Rahmenbias (20 mas). Ergebnis: Matrix erdfest -> J2000.
 */
#ifndef ERDROT_H
#define ERDROT_H
#include <math.h>
#include "SpiceUsr.h"

static void erde_j2000(SpiceDouble et, SpiceDouble m[3][3])
{
    const double as = rpd_c() / 3600.0;
    double T = et / (36525.0 * 86400.0);                         /* TDB ~ TT, Jahrhunderte ab J2000 */
    double zeta = (2306.2181 * T + 0.30188 * T * T + 0.017998 * T * T * T) * as;
    double z    = (2306.2181 * T + 1.09468 * T * T + 0.018203 * T * T * T) * as;
    double th   = (2004.3109 * T - 0.42665 * T * T - 0.041833 * T * T * T) * as;
    double om = (125.04452 - 1934.136261 * T) * rpd_c();
    double L  = (280.4665 + 36000.7698 * T) * rpd_c();
    double Lm = (218.3165 + 481267.8813 * T) * rpd_c();
    double dpsi = (-17.20 * sin(om) - 1.32 * sin(2 * L) - 0.23 * sin(2 * Lm) + 0.21 * sin(2 * om)) * as;
    double deps = (9.20 * cos(om) + 0.57 * cos(2 * L) + 0.10 * cos(2 * Lm) - 0.09 * cos(2 * om)) * as;
    double eps0 = (84381.448 - 46.8150 * T - 0.00059 * T * T + 0.001813 * T * T * T) * as;
    SpiceDouble delta;
    deltet_c(et, "ET", &delta);                                  /* ET - UTC */
    double d = (et - delta) / 86400.0;                           /* Tage UTC ab J2000 */
    double gmst = fmod(280.46061837 + 360.98564736629 * d + 0.000387933 * T * T - T * T * T / 38710000.0, 360.0);
    double gast = gmst * rpd_c() + dpsi * cos(eps0 + deps);
    SpiceDouble P[3][3], N[3][3], W[3][3], a[3][3], b[3][3], c[3][3];
    /* P = R3(-z) R2(th) R3(-zeta) */
    rotate_c(-zeta, 3, a); rotate_c(th, 2, b); mxm_c(b, a, c); rotate_c(-z, 3, a); mxm_c(a, c, P);
    /* N = R1(-eps-deps) R3(-dpsi) R1(eps) */
    rotate_c(eps0, 1, a); rotate_c(-dpsi, 3, b); mxm_c(b, a, c); rotate_c(-eps0 - deps, 1, a); mxm_c(a, c, N);
    rotate_c(gast, 3, W);
    mxm_c(N, P, a);
    mxm_c(W, a, b);                                              /* J2000 -> erdfest */
    xpose_c(b, m);
}
#endif
