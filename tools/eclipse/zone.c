/*
 * zone.c - Zentralzone (total oder ringfoermig) einer Sonnenfinsternis mit genauen Grenzen und Linien gleicher Dauer (fuer KML)
 *
 * Aufruf: zone <METAKERNEL> <UTC nahe Maximum, z. B. 2027-08-02T10:07> [schritt_s=30]
 * Ausgabe (CSV):
 *   mitte,utc,lon,lat,dauer_s,h_sonne,az_sonne        Zentrallinie
 *   linie,<grenze|dauer_s>,<N|S>,utc,lon,lat,h_sonne   Grenze der Totalitaet bzw. Linie gleicher Dauer
 * Verfahren: fuer jeden Punkt der Zentrallinie eine Senkrechte auf der Erde; auf ihr per Bisektion die Stelle,
 * an der die Mondscheibe die Sonne gerade noch ganz bedeckt (Grenze), und die Stellen mit 1, 2, ... min Dauer.
 * Dauer an einem Ort = C3 - C2 aus topozentrischen Sonnen- und Mondorten (LT+S). Erdorientierung aus erdrot.h
 * (IAU_EARTH weicht ~10 km ab). Mondrandprofil und Gelaendehoehe sind nicht beruecksichtigt (Hoehe 0, glatter
 * Mond, fuer Kern-/Gegenschatten k = 0,2722810 wie NASA/eclipse.c, fuer die partielle Groesse IAU-Radius): an den Grenzen sind deshalb ~1-2 km Unsicherheit einzuplanen.
 */
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "SpiceUsr.h"
#include "erdrot.h"

static SpiceDouble RE, RP, RM, RS, RMK;   /* RMK: Mondradius fuer Kern-/Gegenschatten, k = 0,2722810 (NASA) */
static const double ERAD = 6371.0;

static void pruefe(const char *wo)
{
    if (failed_c()) {
        char m[1841];
        getmsg_c("LONG", sizeof m, m);
        fprintf(stderr, "SPICE-Fehler in %s: %s\n", wo, m);
        reset_c();
    }
}

typedef struct { double v[3], up[3], nord[3], ost[3]; } Ort;
typedef struct { double d, rs, rm, rk, h, az; } Lok;

static void ort(double lon, double lat, Ort *o)
{
    double lo = lon * rpd_c(), la = lat * rpd_c();
    georec_c(lo, la, 0.0, RE, (RE - RP) / RE, o->v);
    o->up[0] = cos(la) * cos(lo);   o->up[1] = cos(la) * sin(lo);   o->up[2] = sin(la);
    o->nord[0] = -sin(la) * cos(lo); o->nord[1] = -sin(la) * sin(lo); o->nord[2] = cos(la);
    o->ost[0] = -sin(lo);           o->ost[1] = cos(lo);            o->ost[2] = 0.0;
}

static Lok lok(SpiceDouble et, const Ort *o)
{
    SpiceDouble m[3][3], p[3], up[3], no[3], os[3], st[6], sm[6], lt;
    Lok L;
    erde_j2000(et, m);
    mxv_c(m, o->v, p); mxv_c(m, o->up, up); mxv_c(m, o->nord, no); mxv_c(m, o->ost, os);
    spkcpo_c("SUN", et, "J2000", "OBSERVER", "LT+S", p, "EARTH", "J2000", st, &lt);
    spkcpo_c("MOON", et, "J2000", "OBSERVER", "LT+S", p, "EARTH", "J2000", sm, &lt);
    L.rs = asin(RS / vnorm_c(st));
    L.rm = asin(RM / vnorm_c(sm));
    L.rk = asin(RMK / vnorm_c(sm));
    L.d = vsep_c(st, sm);
    L.h = 90.0 - vsep_c(up, st) * dpr_c();
    L.az = fmod(atan2(vdot_c(st, os), vdot_c(st, no)) * dpr_c() + 360.0, 360.0);
    return L;
}

/* Zentrallinie: Achse Sonne-Mond durch den Mond, Schnitt mit dem Ellipsoid (erdfest) */
static int achse(SpiceDouble et, double *lon, double *lat)
{
    SpiceDouble m[3], s[3], a[3], mf[3], af[3], pt[3], M[3][3], lt, alt;
    SpiceBoolean ok;
    spkpos_c("MOON", et, "J2000", "LT+S", "EARTH", m, &lt);
    spkpos_c("SUN", et, "J2000", "LT+S", "EARTH", s, &lt);
    vsub_c(m, s, a);
    erde_j2000(et, M);
    mtxv_c(M, m, mf); mtxv_c(M, a, af);
    surfpt_c(mf, af, RE, RE, RP, pt, &ok);
    if (!ok) return 0;
    recgeo_c(pt, RE, (RE - RP) / RE, lon, lat, &alt);
    *lon *= dpr_c(); *lat *= dpr_c();
    return 1;
}

/* Ort an einer Stelle: Zeit des Maximums nahe tg, Rand g (> 0 innerhalb der Totalitaet, Bogenmass), Dauer [s] */
typedef struct { double g, dauer, h; SpiceDouble tmax; } Stelle;

static Stelle stelle(double lon, double lat, SpiceDouble tg)
{
    Ort o;
    ort(lon, lat, &o);
    const double gs = 0.6180339887498949;
    SpiceDouble a = tg - 400.0, b = tg + 400.0, c = b - gs * (b - a), d = a + gs * (b - a);
    double fc = lok(c, &o).d, fd = lok(d, &o).d;
    while (b - a > 0.5) {
        if (fc < fd) { b = d; d = c; fd = fc; c = b - gs * (b - a); fc = lok(c, &o).d; }
        else         { a = c; c = d; fc = fd; d = a + gs * (b - a); fd = lok(d, &o).d; }
    }
    Stelle S;
    S.tmax = 0.5 * (a + b);
    Lok M = lok(S.tmax, &o);
    S.g = fabs(M.rk - M.rs) - M.d;            /* total: Mond groesser; ringfoermig: Mond ganz vor der Sonne */
    S.h = M.h;
    S.dauer = 0;
    if (S.g > 0) {
        SpiceDouble t2[2];
        for (int k = 0; k < 2; k++) {
            SpiceDouble ti = S.tmax, ta = S.tmax + (k ? 480.0 : -480.0);
            while (fabs(ta - ti) > 0.05) {
                SpiceDouble t = 0.5 * (ti + ta);
                Lok L = lok(t, &o);
                if (L.d < fabs(L.rk - L.rs)) ti = t; else ta = t;
            }
            t2[k] = 0.5 * (ti + ta);
        }
        S.dauer = t2[1] - t2[0];
    }
    return S;
}

/* Punkt in Entfernung s km unter Azimut az von (lon, lat) (Kugel, nur zur Wahl der Stelle) */
static void ziel(double lon, double lat, double az, double s, double *lo2, double *la2)
{
    double d = s / ERAD, la = lat * rpd_c(), lo = lon * rpd_c(), a = az * rpd_c();
    double l2 = asin(sin(la) * cos(d) + cos(la) * sin(d) * cos(a));
    double o2 = lo + atan2(sin(a) * sin(d) * cos(la), cos(d) - sin(la) * sin(l2));
    *la2 = l2 * dpr_c();
    *lo2 = fmod(o2 * dpr_c() + 540.0, 360.0) - 180.0;
}

static double C_LON, C_LAT, C_AZ;
static SpiceDouble C_T;
static double wert(double s, int art, double ziel_s, Stelle *aus)
{   /* art 0: Rand g; art 1: Dauer - ziel_s */
    double lo, la;
    ziel(C_LON, C_LAT, C_AZ, s, &lo, &la);
    Stelle S = stelle(lo, la, C_T);
    if (aus) *aus = S;
    return art == 0 ? S.g : (S.g > 0 ? S.dauer - ziel_s : -ziel_s - 1e3 * fabs(S.g));
}

static void linie_aus(const char *name, int seite, double s)
{
    double lo, la;
    Stelle S;
    wert(s, 0, 0, &S);
    ziel(C_LON, C_LAT, C_AZ, s, &lo, &la);
    char u[40];
    et2utc_c(S.tmax, "ISOC", 0, 40, u);
    printf("linie,%s,%c,%s,%.5f,%.5f,%.2f\n", name, seite > 0 ? 'N' : 'S', u, lo, la, S.h);
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    if (argc < 3) { fprintf(stderr, "Aufruf: zone <MK> <UTC> [schritt_s] | zone <MK> <UTC> raster [schritt] [lon0 lon1 lat0 lat1]\n"); return 2; }
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    SpiceInt n;
    SpiceDouble r[3];
    bodvrd_c("EARTH", "RADII", 3, &n, r); RE = r[0]; RP = r[2];
    bodvrd_c("MOON", "RADII", 3, &n, r);  RM = r[0];
    RMK = 0.2722810 * RE;                  /* wie eclipse.c */
    bodvrd_c("SUN", "RADII", 3, &n, r);   RS = r[0];
    pruefe("start");
    SpiceDouble t0;
    str2et_c(argv[2], &t0);
    if (argc > 3 && !strcmp(argv[3], "raster")) {
        /* Groesse im Maximum auf einem Gitter: g,lon,lat,groesse,h_sonne,utc_max (Groesse 0: keine Finsternis) */
        /* zone <MK> <UTC> raster [schritt] [lon0 lon1 lat0 lat1] */
        double w = argc > 4 ? atof(argv[4]) : 0.25;
        double lo0 = argc > 8 ? atof(argv[5]) : -70.0, lo1 = argc > 8 ? atof(argv[6]) : 120.0;
        double la0 = argc > 8 ? atof(argv[7]) : -60.0, la1 = argc > 8 ? atof(argv[8]) : 75.0;
        printf("g,lon,lat,groesse,h_sonne,utc\n");
        for (double la = la0; la <= la1 + 1e-9; la += w) {
            for (double lo = lo0; lo <= lo1 + 1e-9; lo += w) {
                Ort o;
                ort(lo, la, &o);
                SpiceDouble tb = t0;
                double db = 1e9;
                double hb = 0;
                for (SpiceDouble t = t0 - 4 * 3600.0; t <= t0 + 4 * 3600.0; t += 1200.0) {
                    Lok L = lok(t, &o);
                    double x = L.d - L.rs - L.rm;
                    if (x < db) { db = x; tb = t; hb = L.h; }
                }
                if (db > 0.01) {   /* Abstand > 0,57 Grad: in 10 min (Mond ~0,1 Grad) keine Beruehrung, keine Finsternis */
                    char u[40];
                    et2utc_c(tb, "ISOC", 0, 40, u);
                    printf("g,%.3f,%.3f,%.4f,%.2f,%s\n", lo, la, 0.0, hb, u);
                    continue;
                }
                const double gs = 0.6180339887498949;
                SpiceDouble a = tb - 1200.0, b = tb + 1200.0, c = b - gs * (b - a), d = a + gs * (b - a);
                double fc = lok(c, &o).d, fd = lok(d, &o).d;
                while (b - a > 2.0) {
                    if (fc < fd) { b = d; d = c; fd = fc; c = b - gs * (b - a); fc = lok(c, &o).d; }
                    else         { a = c; c = d; fc = fd; d = a + gs * (b - a); fd = lok(d, &o).d; }
                }
                Lok M = lok(0.5 * (a + b), &o);
                double g = (M.rs + M.rm - M.d) / (2 * M.rs);
                char u[40];
                et2utc_c(0.5 * (a + b), "ISOC", 0, 40, u);
                printf("g,%.3f,%.3f,%.4f,%.2f,%s\n", lo, la, g > 0 ? g : 0.0, M.h, u);
            }
            fflush(stdout);
        }
        pruefe("raster");
        return 0;
    }
    double schritt = argc > 3 ? atof(argv[3]) : 30.0;
    const int ZIELE[] = {60, 120, 180, 240, 300, 360, 420, 480};
    printf("ereignis,art,seite,utc,lon,lat,w1,w2\n");
    /* Anfang und Ende der Zentrallinie */
    SpiceDouble ta = t0, te = t0;
    double lo, la;
    while (achse(ta - 60.0, &lo, &la)) ta -= 60.0;
    while (achse(te + 60.0, &lo, &la)) te += 60.0;
    for (SpiceDouble t = ta; t <= te + 1e-3; t += schritt) {
        double l1, b1, l2, b2;
        SpiceDouble tc = t < ta + 1.0 ? ta + 1.0 : t > te - 1.0 ? te - 1.0 : t;
        if (!achse(tc, &C_LON, &C_LAT)) continue;
        if (!achse(tc - 5.0, &l1, &b1) || !achse(tc + 5.0, &l2, &b2)) continue;
        double dl = (l2 - l1) * cos(C_LAT * rpd_c()), db = b2 - b1;
        double az = atan2(dl, db) * dpr_c();              /* Bahnrichtung */
        C_AZ = az - 90.0;                                 /* Senkrechte nach links (meist Norden) */
        C_T = tc;
        Stelle M;
        wert(0.0, 0, 0, &M);
        {
            Ort o; ort(C_LON, C_LAT, &o);
            Lok L = lok(M.tmax, &o);
            char u[40];
            et2utc_c(M.tmax, "ISOC", 0, 40, u);
            printf("mitte,,,%s,%.5f,%.5f,%.1f,%.2f,%.1f\n", u, C_LON, C_LAT, M.dauer, M.h, L.az);
        }
        if (M.g <= 0) continue;
        for (int seite = 1; seite >= -1; seite -= 2) {
            /* Grenze: Vorzeichenwechsel von g in 5-km-Schritten suchen, dann Bisektion */
            double s_in = 0, s_out = -1;
            for (double s = 5; s <= 400; s += 5) {
                if (wert(seite * s, 0, 0, NULL) <= 0) { s_out = s; break; }
                s_in = s;
            }
            if (s_out < 0) continue;
            while (s_out - s_in > 0.02) {
                double s = 0.5 * (s_in + s_out);
                if (wert(seite * s, 0, 0, NULL) > 0) s_in = s; else s_out = s;
            }
            double grenze = 0.5 * (s_in + s_out);
            linie_aus("grenze", seite, seite * grenze);
            /* Linien gleicher Dauer: Dauer faellt von der Mitte zur Grenze monoton */
            for (int z = 0; z < 8; z++) {
                if (M.dauer <= ZIELE[z]) continue;
                double a = 0, b = grenze;
                while (b - a > 0.05) {
                    double s = 0.5 * (a + b);
                    if (wert(seite * s, 1, ZIELE[z], NULL) > 0) a = s; else b = s;
                }
                char nm[16];
                snprintf(nm, sizeof nm, "%d", ZIELE[z]);
                linie_aus(nm, seite, seite * 0.5 * (a + b));
            }
        }
        fflush(stdout);
        pruefe("schritt");
    }
    return 0;
}
