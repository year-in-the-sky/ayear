/*
 * monde.c - helle Monde von Jupiter, Saturn und Mars ueber ein Jahr (NAIF CSPICE).
 *
 * Aufruf:  monde <metakernel> <jahr> <ereignisse.csv> <monde.json> <mondkernel.bsp> [...]
 *   Mondkernel von NAIF generic_kernels/spk/satellites: jup365.bsp (Galileische Monde), sat441.bsp (Saturnmonde),
 *   mar099s.bsp (Phobos, Deimos). Alles geozentrisch: der Unterschied zum Standort liegt fuer Jupiter- und
 *   Saturnmonde unter einer Sekunde (beide verschieben sich gleich), daher einmal je Jahr fuer alle Orte.
 *
 * Zeiten UTC (Empfangszeit auf der Erde), alles scheinbar mit Lichtlaufzeit.
 *
 * ereignisse.csv:  planet,mond,art,utc,wert1,wert2,wert3,wert4
 *   Jupiter (Io, Europa, Ganymed, Kallisto) und Titan, Zeitpunkt, zu dem der Mondmittelpunkt den Rand ueberschreitet:
 *     tra_i/tra_e  Durchgang vor dem beleuchteten Teil der Scheibe beginnt/endet (wie IMCCE)
 *     sha_i/sha_e  Schatten des Mondes auf der (von der Erde aus sichtbaren) Scheibe beginnt/endet
 *     occ_d/occ_r  Bedeckung durch den Planeten beginnt (Mond verschwindet am Rand) / endet
 *     ecl_d/ecl_r  Verfinsterung im Planetenschatten beginnt/endet (Sonnenmitte vom Mondmittelpunkt aus verdeckt)
 *     wert1 = 1, wenn der Zeitpunkt beobachtbar ist (ecl_* nicht hinter der Scheibe, occ_* nicht im Schatten)
 *   Gegenseitige Ereignisse der Galileischen Monde (mond = verdeckter/verfinsterter Mond):
 *     mut_occ/mut_ecl  utc = Mitte, wert1 = verdeckender Mond, wert2 = Beginn, wert3 = Ende, wert4 = Lichtverlust
 *     des betroffenen Mondes in der Mitte (Anteil 0..1, gleichmaessig helle Scheibe); Beginn/Ende = erste/letzte
 *     Beruehrung der Scheiben bzw. des Halbschattens mit der Scheibe
 *   Iapetus: gel_w/gel_e  groesste westliche/oestliche Elongation, wert1 = Abstand in Bogensekunden,
 *     wert2 = in Saturnradien
 *   Mars: elong  taeglich 0 h UTC, mond PHOBOS/DEIMOS, wert1 = groesster Abstand zum Marsmittelpunkt in Bogensekunden
 *     (ueber einen Umlauf), wert2 = Helligkeit (mag), wert3 = Marsradius in Bogensekunden
 *
 * monde.json (Himmelsansicht und Monatsschema): Lage der Monde relativ zum Planeten in Aequatorradien, im
 * Himmelsrahmen x = nach Osten, y = nach Norden, z = zur Erde hin (J2000-Achsen), alle 4 h, kubisch zu
 * interpolieren; taeglich Aequatorradius (Bogensekunden), Positionswinkel des Nordpols, Breite der Erde ueber dem
 * Aequator und Richtung zur Sonne im selben Rahmen (fuer Schatten und Verfinsterungen).
 */
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "SpiceUsr.h"

#define C_KMS 299792.458

static void pruefe(const char *wo)
{
    if (failed_c()) {
        SpiceChar msg[1841];
        getmsg_c("LONG", sizeof msg, msg);
        fprintf(stderr, "SPICE-Fehler (%s): %s\n", wo, msg);
        exit(1);
    }
}

static FILE *CSV;
static SpiceDouble ET0;              /* <jahr>-01-01 00:00 UTC */

static void utc(SpiceDouble et, SpiceChar *s, int n) { et2utc_c(et, "ISOC", 0, n, s); }

typedef struct { const char *name; SpiceDouble r[3]; SpiceDouble rm; } Koerper;

static void radien(Koerper *k)
{
    SpiceInt n;
    bodvrd_c(k->name, "RADII", 3, &n, k->r);
    pruefe(k->name);
    k->rm = (k->r[0] + k->r[1] + k->r[2]) / 3.0;
}

static void pos(const char *ziel, SpiceDouble et, const char *von, SpiceDouble p[3], SpiceDouble *lt)
{
    spkpos_c(ziel, et, "J2000", "LT", von, p, lt);
    pruefe(ziel);
}

/* Strahl von P (relativ zum Planetenmittelpunkt, J2000) in Richtung u: trifft er das Ellipsoid des Planeten?
   Wenn X != NULL, Auftreffpunkt (J2000, relativ zum Mittelpunkt). */
static int trifft(const Koerper *pl, SpiceDouble M[3][3], const SpiceDouble P[3], const SpiceDouble u[3],
                  SpiceDouble X[3])
{
    SpiceDouble pb[3], ub[3], ps[3], us[3], t, d2, uu;
    mxv_c(M, P, pb); mxv_c(M, u, ub);
    for (int i = 0; i < 3; i++) { ps[i] = pb[i] / pl->r[i]; us[i] = ub[i] / pl->r[i]; }
    uu = vdot_c(us, us);
    t = -vdot_c(ps, us) / uu;
    if (t < 0 && vdot_c(ps, ps) > 1) return 0;
    d2 = vdot_c(ps, ps) - t * t * uu;
    if (d2 >= 1) return 0;
    if (X) {
        SpiceDouble th = t - sqrt((1 - d2) / uu), xb[3], xs[3];
        for (int i = 0; i < 3; i++) { xs[i] = ps[i] + th * us[i]; xb[i] = xs[i] * pl->r[i]; }
        mtxv_c(M, xb, X);
    }
    return 1;
}

/* ------------------------------------------------------------------ Phaenomene mit dem Planeten */
enum { TRA, SHA, OCC, ECL, NZ };
static const char *ART[NZ][2] = { {"tra_i", "tra_e"}, {"sha_i", "sha_e"}, {"occ_d", "occ_r"}, {"ecl_d", "ecl_r"} };

static void zustand(const Koerper *pl, const char *mond, SpiceDouble et, int z[NZ])
{
    SpiceDouble m[3], p[3], r[3], lt, ltp, u[3], M[3][3], s[3], q[3], r2[3], ns[3], X[3], e[3];
    pos(mond, et, "EARTH", m, &lt);
    pos(pl->name, et, "EARTH", p, &ltp);
    char fr[32];
    snprintf(fr, sizeof fr, "IAU_%s", pl->name);
    pxform_c("J2000", fr, et - ltp, M);
    pruefe("pxform");
    vsub_c(m, p, r);
    vminus_c(m, u);
    z[OCC] = trifft(pl, M, r, u, NULL);
    /* vom Mond aus zur Zeit, als sein Licht abging */
    SpiceDouble tm = et - lt, Xt[3];
    pos("SUN", tm, mond, s, &lt);
    /* Durchgang: vor dem beleuchteten Teil der Scheibe (wie IMCCE; am Terminator beginnt er bis 2 min spaeter) */
    z[TRA] = 0;
    if (trifft(pl, M, r, m, Xt)) {
        SpiceDouble xb[3], nb[3], n[3];
        mxv_c(M, Xt, xb);
        for (int i = 0; i < 3; i++) nb[i] = xb[i] / (pl->r[i] * pl->r[i]);
        mtxv_c(M, nb, n);
        z[TRA] = vdot_c(n, s) > 0;
    }
    pos(pl->name, tm, mond, q, &lt);
    vminus_c(q, r2);
    z[ECL] = trifft(pl, M, r2, s, NULL);
    vminus_c(s, ns);
    z[SHA] = 0;
    if (trifft(pl, M, r2, ns, X)) {
        /* Schattenpunkt von der Erde aus sichtbar? Normale des Ellipsoids im Koerperrahmen */
        SpiceDouble xb[3], nb[3], n[3], erde[3];
        mxv_c(M, X, xb);
        for (int i = 0; i < 3; i++) nb[i] = xb[i] / (pl->r[i] * pl->r[i]);
        mtxv_c(M, nb, n);
        vminus_c(p, erde);
        vsub_c(erde, X, e);
        z[SHA] = vdot_c(n, e) > 0;
    }
}

static void phaenomene(const Koerper *pl, const char *mond, SpiceDouble et0, SpiceDouble et1, SpiceDouble schritt)
{
    int za[NZ], zb[NZ], zm[NZ];
    SpiceChar s[40];
    zustand(pl, mond, et0, za);
    for (SpiceDouble et = et0 + schritt; et <= et1 + 1e-3; et += schritt) {
        zustand(pl, mond, et, zb);
        for (int k = 0; k < NZ; k++) {
            if (za[k] == zb[k]) continue;
            SpiceDouble a = et - schritt, b = et;
            while (b - a > 0.5) {                    /* auf eine halbe Sekunde */
                SpiceDouble c = 0.5 * (a + b);
                zustand(pl, mond, c, zm);
                if (zm[k] == za[k]) a = c; else b = c;
            }
            SpiceDouble t = 0.5 * (a + b);
            zustand(pl, mond, t, zm);
            int beob = 1;
            if (k == ECL) beob = !zm[OCC];
            if (k == OCC) beob = !zm[ECL];
            utc(t, s, sizeof s);
            fprintf(CSV, "%s,%s,%s,%s,%d,,,\n", pl->name, mond, ART[k][zb[k] ? 0 : 1], s, beob);
        }
        memcpy(za, zb, sizeof za);
    }
}

/* ------------------------------------------------------------------ gegenseitige Ereignisse */
static double ueberlapp(double d, double r1, double r2)
{   /* Flaeche zweier Kreise (Mittenabstand d) geteilt durch die Flaeche von Kreis 2 */
    if (d >= r1 + r2) return 0;
    if (d <= fabs(r1 - r2)) return r1 >= r2 ? 1.0 : (r1 * r1) / (r2 * r2);
    double a = r1 * r1 * acos((d * d + r1 * r1 - r2 * r2) / (2 * d * r1))
             + r2 * r2 * acos((d * d + r2 * r2 - r1 * r1) / (2 * d * r2))
             - 0.5 * sqrt((-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2));
    return a / (pi_c() * r2 * r2);
}

static Koerper SONNE = {"SUN"};

/* Abstand der Scheibenmitten minus Summe der Radien (rad) und Lichtverlust von B;
   art 0: A bedeckt B von der Erde aus, 1: A verfinstert B (Sonne von B aus) */
static double gegen(const Koerper *A, const Koerper *B, int art, SpiceDouble et, double *verlust)
{
    SpiceDouble a[3], b[3], lt, lb;
    *verlust = 0;
    if (art == 0) {
        pos(A->name, et, "EARTH", a, &lt);
        pos(B->name, et, "EARTH", b, &lb);
        double ra = asin(A->rm / vnorm_c(a)), rb = asin(B->rm / vnorm_c(b)), d = vsep_c(a, b);
        if (vnorm_c(a) < vnorm_c(b)) *verlust = ueberlapp(d, ra, rb);
        return vnorm_c(a) < vnorm_c(b) ? d - ra - rb : 1.0;
    }
    pos(B->name, et, "EARTH", b, &lb);
    SpiceDouble tb = et - lb, s[3];
    pos("SUN", tb, B->name, s, &lt);
    pos(A->name, tb, B->name, a, &lt);
    if (vnorm_c(a) > vnorm_c(s) || vdot_c(a, s) <= 0) return 1.0;
    double la = vnorm_c(a), ra = asin(A->rm / la), rs = asin(SONNE.rm / vnorm_c(s)), d = vsep_c(a, s);
    double f = d - ra - rs - B->rm / la;          /* Kontakt mit dem Rand von B, nicht nur mit seiner Mitte */
    if (f < 0) {
        /* Lichtverlust: Mittel ueber die Scheibe von B (Ebene senkrecht zur Sonnenrichtung), je Punkt der
           verdeckte Anteil der Sonnenscheibe; Ringe zu 6, 12, 18, 24 Punkten */
        SpiceDouble sh[3], ap[3], e1[3], e2[3];
        vhat_c(s, sh);
        vperp_c(a, sh, ap);                       /* Versatz von A quer zur Sonnenrichtung (km) */
        if (vnorm_c(ap) > 0) vhat_c(ap, e1); else { SpiceDouble x[3] = {1, 0, 0}; vperp_c(x, sh, e1); vhat_c(e1, e1); }
        ucrss_c(sh, e1, e2);
        double sum = ueberlapp(vnorm_c(ap) / la, ra, rs), n = 1;
        for (int k = 1; k <= 4; k++) {
            double rr = B->rm * (k - 0.5) / 4.0;
            for (int i = 0; i < 6 * k; i++) {
                double w = 2 * pi_c() * (i + 0.5) / (6 * k), px = rr * cos(w), py = rr * sin(w);
                double dx = vdot_c(ap, e1) - px, dy = vdot_c(ap, e2) - py;
                sum += ueberlapp(hypot(dx, dy) / la, ra, rs);
                n += 1;
            }
        }
        *verlust = sum / n;
    }
    return f;
}

static void gegenseitig(Koerper *M, int n, SpiceDouble et0, SpiceDouble et1)
{
    const SpiceDouble h = 300.0;
    SpiceChar s[40], s1[40], s2[40];
    double v;
    for (int art = 0; art < 2; art++)
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++) {
                if (i == j) continue;
                Koerper *A = &M[i], *B = &M[j];
                double f0 = gegen(A, B, art, et0 - h, &v), f1 = gegen(A, B, art, et0, &v), f2;
                for (SpiceDouble et = et0; et <= et1; et += h, f0 = f1, f1 = f2) {
                    f2 = gegen(A, B, art, et + h, &v);
                    if (!(f1 <= f0 && f1 <= f2) || f1 > 2e-5) continue;   /* lokales Minimum, nahe genug */
                    /* Minimum genauer (Goldener Schnitt) */
                    double a = et - h, b = et + h, g = 0.381966;
                    double c = a + g * (b - a), d = b - g * (b - a), fc = gegen(A, B, art, c, &v), fd = gegen(A, B, art, d, &v);
                    while (b - a > 1.0) {
                        if (fc < fd) { b = d; d = c; fd = fc; c = a + g * (b - a); fc = gegen(A, B, art, c, &v); }
                        else { a = c; c = d; fc = fd; d = b - g * (b - a); fd = gegen(A, B, art, d, &v); }
                    }
                    double tm = 0.5 * (a + b), fm = gegen(A, B, art, tm, &v);
                    if (fm >= 0) continue;
                    double vm = v;
                    /* Beginn und Ende: Nullstellen links und rechts */
                    double l0 = tm - 3600, r0 = tm + 3600, x, y;
                    x = l0; y = tm;
                    while (y - x > 0.5) { double c2 = 0.5 * (x + y); if (gegen(A, B, art, c2, &v) < 0) y = c2; else x = c2; }
                    double t1 = 0.5 * (x + y);
                    x = tm; y = r0;
                    while (y - x > 0.5) { double c2 = 0.5 * (x + y); if (gegen(A, B, art, c2, &v) < 0) x = c2; else y = c2; }
                    double t2 = 0.5 * (x + y);
                    utc(tm, s, sizeof s); utc(t1, s1, sizeof s1); utc(t2, s2, sizeof s2);
                    fprintf(CSV, "JUPITER,%s,%s,%s,%s,%s,%s,%.3f\n", B->name, art ? "mut_ecl" : "mut_occ", s, A->name,
                            s1, s2, vm);
                }
            }
}

/* ------------------------------------------------------------------ Himmelsrahmen */
static void rahmen(const SpiceDouble p[3], SpiceDouble e[3], SpiceDouble n[3], SpiceDouble z[3])
{   /* e Osten, n Norden, z zur Erde, an der Richtung p (Erde -> Planet) */
    SpiceDouble u[3], pol[3] = {0, 0, 1};
    vhat_c(p, u);
    vminus_c(u, z);
    ucrss_c(pol, u, e);
    ucrss_c(u, e, n);
}

static void lage(const Koerper *pl, const char *mond, SpiceDouble et, SpiceDouble x[3])
{
    SpiceDouble m[3], p[3], r[3], lt, e[3], n[3], z[3];
    pos(mond, et, "EARTH", m, &lt);
    pos(pl->name, et, "EARTH", p, &lt);
    vsub_c(m, p, r);
    rahmen(p, e, n, z);
    x[0] = vdot_c(r, e) / pl->r[0]; x[1] = vdot_c(r, n) / pl->r[0]; x[2] = vdot_c(r, z) / pl->r[0];
}

static void json_planet(FILE *J, Koerper *pl, const char **monde, int nm, SpiceDouble et0, int ns, SpiceDouble dt,
                        int nt, int erst)
{
    char fr[32];
    snprintf(fr, sizeof fr, "IAU_%s", pl->name);
    fprintf(J, "%s\"%s\":{\"monde\":[", erst ? "" : ",", pl->name);
    for (int k = 0; k < nm; k++) fprintf(J, "%s\"%s\"", k ? "," : "", monde[k]);
    fprintf(J, "],\"xyz\":[");
    for (int k = 0; k < nm; k++) {
        fprintf(J, "%s[", k ? "," : "");
        for (int i = 0; i < ns; i++) {
            SpiceDouble x[3];
            lage(pl, monde[k], et0 + i * dt, x);
            fprintf(J, "%s%ld,%ld,%ld", i ? "," : "", lround(x[0] * 100), lround(x[1] * 100), lround(x[2] * 10));
        }
        fprintf(J, "]");
    }
    /* taeglich 0 h UTC */
    fprintf(J, "],\"tag\":{\"r\":[");
    for (int pass = 0; pass < 4; pass++) {
        if (pass == 1) fprintf(J, "],\"pa\":[");
        if (pass == 2) fprintf(J, "],\"b\":[");
        if (pass == 3) fprintf(J, "],\"s\":[");
        for (int i = 0; i < nt; i++) {
            SpiceDouble et = ET0 + (i - 1) * 86400.0, p[3], lt, e[3], n[3], z[3], M[3][3], pol[3], zz[3] = {0, 0, 1},
                        s[3];
            pos(pl->name, et, "EARTH", p, &lt);
            rahmen(p, e, n, z);
            pxform_c(fr, "J2000", et - lt, M);
            pruefe("pxform");
            mxv_c(M, zz, pol);
            const char *k = i ? "," : "";
            if (pass == 0) fprintf(J, "%s%.2f", k, asin(pl->r[0] / vnorm_c(p)) * dpr_c() * 3600);
            if (pass == 1) fprintf(J, "%s%.1f", k, fmod(atan2(vdot_c(pol, e), vdot_c(pol, n)) * dpr_c() + 360, 360));
            if (pass == 2) fprintf(J, "%s%.2f", k, asin(vdot_c(pol, z)) * dpr_c());
            if (pass == 3) {
                pos("SUN", et - lt, pl->name, s, &lt);
                vhat_c(s, s);
                fprintf(J, "%s%.4f,%.4f,%.4f", k, vdot_c(s, e), vdot_c(s, n), vdot_c(s, z));
            }
        }
    }
    fprintf(J, "]}}");
}

/* ------------------------------------------------------------------ Iapetus, Mars */
static double sky_abstand(const Koerper *pl, const char *mond, SpiceDouble et, double *x)
{
    SpiceDouble l[3];
    lage(pl, mond, et, l);
    *x = l[0];
    return hypot(l[0], l[1]);
}

static void iapetus(Koerper *sat, SpiceDouble et0, SpiceDouble et1)
{
    const SpiceDouble h = 6 * 3600.0;
    double x, f0 = sky_abstand(sat, "IAPETUS", et0 - h, &x), f1 = sky_abstand(sat, "IAPETUS", et0, &x), f2;
    SpiceChar s[40];
    for (SpiceDouble et = et0; et <= et1; et += h, f0 = f1, f1 = f2) {
        f2 = sky_abstand(sat, "IAPETUS", et + h, &x);
        if (!(f1 >= f0 && f1 > f2)) continue;
        double a = et - h, b = et + h, g = 0.381966, c = a + g * (b - a), d = b - g * (b - a);
        double fc = -sky_abstand(sat, "IAPETUS", c, &x), fd = -sky_abstand(sat, "IAPETUS", d, &x);
        while (b - a > 60) {
            if (fc < fd) { b = d; d = c; fd = fc; c = a + g * (b - a); fc = -sky_abstand(sat, "IAPETUS", c, &x); }
            else { a = c; c = d; fc = fd; d = b - g * (b - a); fd = -sky_abstand(sat, "IAPETUS", d, &x); }
        }
        double tm = 0.5 * (a + b), r = sky_abstand(sat, "IAPETUS", tm, &x), lt;
        SpiceDouble p[3];
        pos("SATURN", tm, "EARTH", p, &lt);
        utc(tm, s, sizeof s);
        fprintf(CSV, "SATURN,IAPETUS,%s,%s,%.1f,%.2f,,\n", x < 0 ? "gel_w" : "gel_e", s,
                r * sat->r[0] / vnorm_c(p) * dpr_c() * 3600, r);
    }
}

static void mars(SpiceDouble et0, int tage)
{
    static const struct { const char *n; double H, umlauf_h; } M[2] = { {"PHOBOS", 11.8, 7.66}, {"DEIMOS", 12.89, 30.3} };
    SpiceChar s[40];
    SpiceDouble r[3];
    SpiceInt nr;
    bodvrd_c("MARS", "RADII", 3, &nr, r);
    for (int t = 0; t < tage; t++) {
        SpiceDouble et = et0 + t * 86400.0, p[3], lt, sm[3];
        pos("MARS", et, "EARTH", p, &lt);
        pos("SUN", et - lt, "MARS", sm, &lt);
        double D = vnorm_c(p) / 149597870.7, R = vnorm_c(sm) / 149597870.7, alpha = vsep_c(sm, p) * dpr_c();
        alpha = 180 - alpha;   /* Phasenwinkel: Winkel Sonne-Mars-Erde */
        utc(et, s, sizeof s);
        for (int k = 0; k < 2; k++) {
            double best = 0;
            int n = 60;
            for (int i = 0; i < n; i++) {
                SpiceDouble m[3], d[3];
                pos(M[k].n, et + i * M[k].umlauf_h * 3600.0 / n, "EARTH", m, &lt);
                pos("MARS", et + i * M[k].umlauf_h * 3600.0 / n, "EARTH", d, &lt);
                double w = vsep_c(m, d);
                if (w > best) best = w;
            }
            double mag = M[k].H + 5 * log10(R * D) + 0.03 * alpha;
            fprintf(CSV, "MARS,%s,elong,%s,%.2f,%.2f,%.2f,\n", M[k].n, s, best * dpr_c() * 3600, mag,
                    asin(r[0] / vnorm_c(p)) * dpr_c() * 3600);
        }
    }
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    if (argc < 6) {
        fprintf(stderr, "Aufruf: monde <metakernel> <jahr> <ereignisse.csv> <monde.json> <mondkernel.bsp> [...]\n");
        return 2;
    }
    erract_c("SET", 0, "RETURN");
    /* Mondkernel zuerst: sie enthalten auch Sonne, Erde und Planetenschwerpunkte aus aelteren Ephemeriden; der
       spaeter geladene Metakernel (DE442) hat dafuer Vorrang, die Mondkernel liefern nur die Monde und Planetenkoerper */
    for (int i = 5; i < argc; i++) furnsh_c(argv[i]);
    furnsh_c(argv[1]);
    pruefe("furnsh");
    int jahr = atoi(argv[2]);
    char zeit[64];
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00:00 UTC", jahr);
    str2et_c(zeit, &ET0);
    SpiceDouble ET1;
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00:00 UTC", jahr + 1);
    str2et_c(zeit, &ET1);
    pruefe("str2et");
    int tage = (int)lround((ET1 - ET0) / 86400.0);

    CSV = fopen(argv[3], "wb");
    if (!CSV) { perror(argv[3]); return 1; }
    fprintf(CSV, "planet,mond,art,utc,wert1,wert2,wert3,wert4\n");

    Koerper jup = {"JUPITER"}, sat = {"SATURN"};
    radien(&jup); radien(&sat); radien(&SONNE);
    Koerper gal[4] = { {"IO"}, {"EUROPA"}, {"GANYMEDE"}, {"CALLISTO"} };
    for (int i = 0; i < 4; i++) radien(&gal[i]);

    /* einen halben Tag Rand, damit Ereignisse in der Silvesternacht (Ortszeit) nicht fehlen */
    SpiceDouble a = ET0 - 43200.0, b = ET1 + 43200.0;
    for (int i = 0; i < 4; i++) { phaenomene(&jup, gal[i].name, a, b, 120.0); fflush(CSV); }
    phaenomene(&sat, "TITAN", a, b, 300.0);
    gegenseitig(gal, 4, a, b);
    iapetus(&sat, a, b);
    mars(ET0, tage);
    fclose(CSV);

    FILE *J = fopen(argv[4], "wb");
    if (!J) { perror(argv[4]); return 1; }
    const char *jm[4] = {"IO", "EUROPA", "GANYMEDE", "CALLISTO"};
    const char *sm[5] = {"TETHYS", "DIONE", "RHEA", "TITAN", "IAPETUS"};
    SpiceDouble dt = 4 * 3600.0, s0 = ET0 - 3 * dt;          /* drei Stuetzstellen Rand je Seite */
    int ns = (int)((ET1 - ET0) / dt) + 7;
    fprintf(J, "{\"v\":1,\"jahr\":%d,\"quelle\":\"NAIF SPICE: JPL DE442, jup365, sat441\","
               "\"einheit\":\"xyz in 1/100 (z 1/10) Aequatorradien; x Ost, y Nord, z zur Erde\","
               "\"t0\":%d,\"dt\":240,\"n\":%d,\"tag_t0\":-1440,\"planeten\":{", jahr, -720, ns);
    json_planet(J, &jup, jm, 4, s0, ns, dt, tage + 3, 1);
    json_planet(J, &sat, sm, 5, s0, ns, dt, tage + 3, 0);
    fprintf(J, "}}\n");
    fclose(J);
    return 0;
}
