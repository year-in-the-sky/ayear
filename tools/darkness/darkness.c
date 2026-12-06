/*
 * darkness.c - Dunkelheit fuer Astrofotografie ueber ein Jahr (NAIF CSPICE).
 *
 * Aufruf:
 *   darkness <metakernel> <jahr> [standort=KIELSTW] [sonne_grad=-18] [mond_grad=-5] [daemmerung2_grad=-12]
 *
 * Dunkel = Sonne unter <sonne_grad> UND Mond unter <mond_grad> (Mittelpunkt, geometrisch, LT+S,
 * Hoehe im Rahmen <standort>_TOPO). Methode wie visibility.c: gfposc_c + Fensterarithmetik.
 *
 * Ausgabe (CSV auf stdout), Zeiten UTC:
 *   ereignis,art,utc,utc_ende,wert
 *   sonne,ab,...           Sonne sinkt unter sonne_grad (Ende astronomische Daemmerung)
 *   sonne,auf,...          Sonne steigt ueber sonne_grad (Beginn astronomische Daemmerung)
 *   sonne2,ab|auf,...      dasselbe fuer daemmerung2_grad (z. B. nautisch -12)
 *   mond,auf|unter,...     Mond kreuzt mond_grad
 *   fenster,dunkel,t0,t1   Sonne und Mond unten
 *   fenster,mondhell,t0,t1 Sonne unten, Mond oben
 *   phase,neumond|vollmond,utc   (Laengendifferenz Mond - Sonne 0/180 Grad)
 *   beleuchtung,,utc,,f    beleuchteter Anteil der Mondscheibe 0..1, taeglich 00:00 UTC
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

#define MAXWIN 40000

static void pruefe(const char *wo)
{
    if (failed_c()) {
        SpiceChar msg[1841];
        getmsg_c("LONG", sizeof msg, msg);
        fprintf(stderr, "SPICE-Fehler (%s): %s\n", wo, msg);
        exit(1);
    }
}

static void utc(SpiceDouble et, SpiceChar *s, int n) { et2utc_c(et, "ISOC", 0, n, s); }

/* Laengendifferenz Mond - Sonne minus Ziel in (-180, 180] Grad (scheinbar, geozentrisch, Ekliptik J2000) */
static SpiceDouble laengen_abw(SpiceDouble et, SpiceDouble ziel)
{
    SpiceDouble m[3], s[3], lt, r, lm, ls, b, d;
    spkpos_c("MOON", et, "ECLIPJ2000", "LT+S", "EARTH", m, &lt);
    spkpos_c("SUN", et, "ECLIPJ2000", "LT+S", "EARTH", s, &lt);
    pruefe("laengen_abw");
    recrad_c(m, &r, &lm, &b);
    recrad_c(s, &r, &ls, &b);
    d = fmod((lm - ls) * dpr_c() - ziel, 360.0);
    if (d <= -180.0) d += 360.0;
    if (d > 180.0) d -= 360.0;
    return d;
}

/* Intervalle, in denen <ziel> ueber <hoehe> steht; Kanten als Ereignisse ausgeben */
static void oben(const char *ziel, const char *name, const char *auf, const char *ab,
                 const char *standort, const char *rahmen, SpiceDouble hoehe,
                 SpiceCell *cnfine, SpiceDouble et0, SpiceDouble et1, SpiceCell *result)
{
    SpiceInt i, n;
    SpiceDouble a, b;
    SpiceChar s[40];

    /* Schritt 30 min: kuerzer als jede Phase ueber/unter der Grenze (Mond ~ 12 h, Daemmerung >> 30 min) */
    gfposc_c(ziel, rahmen, "LT+S", standort, "LATITUDINAL", "LATITUDE", ">",
             hoehe, 0.0, 1800.0, MAXWIN / 2, cnfine, result);
    pruefe(ziel);
    n = wncard_c(result);
    for (i = 0; i < n; i++) {
        wnfetd_c(result, i, &a, &b);
        if (a > et0) { utc(a, s, sizeof s); printf("%s,%s,%s,,\n", name, auf, s); }
        if (b < et1) { utc(b, s, sizeof s); printf("%s,%s,%s,,\n", name, ab, s); }
    }
}

static void fenster_aus(SpiceCell *w, const char *art)
{
    SpiceInt i, n = wncard_c(w);
    SpiceDouble a, b;
    SpiceChar s0[40], s1[40];
    for (i = 0; i < n; i++) {
        wnfetd_c(w, i, &a, &b);
        utc(a, s0, sizeof s0);
        utc(b, s1, sizeof s1);
        printf("fenster,%s,%s,%s,\n", art, s0, s1);
    }
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    SPICEDOUBLE_CELL(cnfine, 2);
    SPICEDOUBLE_CELL(sonne_oben, MAXWIN);
    SPICEDOUBLE_CELL(sonne2_oben, MAXWIN);
    SPICEDOUBLE_CELL(mond_oben, MAXWIN);
    SPICEDOUBLE_CELL(sonne_unten, MAXWIN);
    SPICEDOUBLE_CELL(mond_unten, MAXWIN);
    SPICEDOUBLE_CELL(dunkel, MAXWIN);
    SPICEDOUBLE_CELL(mondhell, MAXWIN);
    char rahmen[64], zeit[64];
    const char *mk, *standort;
    int jahr, i, n, k;
    SpiceDouble et0, et1, h_sonne, h_mond, h_sonne2, a, b, et;
    SpiceChar s[40];

    if (argc < 3) {
        fprintf(stderr, "Aufruf: darkness <metakernel> <jahr> [standort=KIELSTW] [sonne_grad=-18] "
                        "[mond_grad=-5] [daemmerung2_grad=-12]\n");
        return 2;
    }
    mk       = argv[1];
    jahr     = atoi(argv[2]);
    standort = argc > 3 ? argv[3] : "KIELSTW";
    h_sonne  = (argc > 4 ? atof(argv[4]) : -18.0) * rpd_c();
    h_mond   = (argc > 5 ? atof(argv[5]) :  -5.0) * rpd_c();
    h_sonne2 = (argc > 6 ? atof(argv[6]) : -12.0) * rpd_c();
    snprintf(rahmen, sizeof rahmen, "%s_TOPO", standort);

    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(mk);
    pruefe("furnsh");

    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr);
    str2et_c(zeit, &et0);
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr + 1);
    str2et_c(zeit, &et1);
    pruefe("str2et");
    et0 -= 86400.0;
    et1 += 86400.0;
    wninsd_c(et0, et1, &cnfine);

    fprintf(stderr, "Standort %s, Sonne %.1f Grad, Mond %.1f Grad, Daemmerung2 %.1f Grad, %d\n",
            standort, h_sonne * dpr_c(), h_mond * dpr_c(), h_sonne2 * dpr_c(), jahr);

    printf("ereignis,art,utc,utc_ende,wert\n");
    /* Sonne "auf" = steigt ueber die Grenze (Morgen), "ab" = sinkt darunter (Abend) */
    oben("SUN",  "sonne",  "auf", "ab",    standort, rahmen, h_sonne,  &cnfine, et0, et1, &sonne_oben);
    oben("SUN",  "sonne2", "auf", "ab",    standort, rahmen, h_sonne2, &cnfine, et0, et1, &sonne2_oben);
    oben("MOON", "mond",   "auf", "unter", standort, rahmen, h_mond,   &cnfine, et0, et1, &mond_oben);

    wndifd_c(&cnfine, &sonne_oben, &sonne_unten);
    wndifd_c(&cnfine, &mond_oben, &mond_unten);
    wnintd_c(&sonne_unten, &mond_unten, &dunkel);
    wnintd_c(&sonne_unten, &mond_oben, &mondhell);
    pruefe("fenster");
    fenster_aus(&dunkel, "dunkel");
    fenster_aus(&mondhell, "mondhell");

    /* Neu- und Vollmond wie moon.c: Laengendifferenz Mond - Sonne (scheinbar, Ekliptik J2000) = 0 bzw. 180 Grad,
       nicht die Extrema des Winkels Sonne-Mond (die liegen bis ~30 min daneben). 1-h-Schritte, dann Bisektion. */
    for (et = et0; et < et1; et += 3600.0) {
        for (k = 0; k < 2; k++) {
            SpiceDouble fa = laengen_abw(et, 180.0 * k), fb = laengen_abw(et + 3600.0, 180.0 * k);
            if (fa < 0.0 && fb >= 0.0 && fb - fa < 10.0) {
                a = et; b = et + 3600.0;
                while (b - a > 0.1) {
                    SpiceDouble m = 0.5 * (a + b);
                    if (laengen_abw(m, 180.0 * k) < 0.0) a = m; else b = m;
                }
                utc(0.5 * (a + b), s, sizeof s);
                printf("phase,%s,%s,,\n", k == 0 ? "neumond" : "vollmond", s);
            }
        }
    }

    /* Beleuchteter Anteil der Mondscheibe, taeglich */
    for (et = et0; et <= et1; et += 86400.0) {
        SpiceDouble pa = phaseq_c(et, "MOON", "SUN", "EARTH", "LT+S");
        pruefe("phaseq");
        utc(et, s, sizeof s);
        printf("beleuchtung,,%s,,%.4f\n", s, 0.5 * (1.0 + cos(pa)));
    }
    return 0;
}
