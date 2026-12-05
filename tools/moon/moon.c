/*
 * moon.c - Mondphase und Winkeldurchmesser ueber ein Jahr (NAIF CSPICE).
 *
 * Aufruf:  moon <metakernel> <jahr> [standort=KIELSTW] [abend_utc_stunde=21]
 *
 * Ausgabe (CSV auf stdout), Zeiten UTC, Winkel in Grad, Durchmesser in Bogenminuten:
 *   ereignis,art,utc,wert1,wert2,wert3,wert4
 *   tag,,<utc>,beleuchtung,phasenwinkel,zunehmend(1/0),d_geo,d_topo     taeglich zur Abendstunde
 *   serie,,<utc>,d_geo,d_topo,,                                         alle 2 h
 *   phase,neumond|erstes_viertel|vollmond|letztes_viertel,<utc>,elongation
 *   apsis,perigaeum|apogaeum,<utc>,abstand_km,d_geo
 *
 * Neu-/Vollmond: Extrema der Elongation Sonne-Mond (von der Erde); Viertel: Elongation = 90 Grad.
 * d_geo vom Erdmittelpunkt, d_topo vom Standort (Mondradius aus PCK, LT+S).
 */
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "SpiceUsr.h"

#define MAXWIN 4000

static SpiceDouble R_MOND;
static const char *STANDORT;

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

static SpiceDouble abstand(SpiceDouble et, const char *von)
{
    SpiceDouble p[3], lt;
    spkpos_c("MOON", et, "J2000", "LT+S", von, p, &lt);
    pruefe("spkpos");
    return vnorm_c(p);
}

static SpiceDouble durchmesser(SpiceDouble d) { return 2.0 * asin(R_MOND / d) * dpr_c() * 60.0; }

static SpiceDouble elongation(SpiceDouble et)
{
    SpiceDouble m[3], s[3], lt;
    spkpos_c("MOON", et, "J2000", "LT+S", "EARTH", m, &lt);
    spkpos_c("SUN", et, "J2000", "LT+S", "EARTH", s, &lt);
    pruefe("elongation");
    return vsep_c(m, s);
}

static int zunehmend(SpiceDouble et) { return elongation(et + 600.0) > elongation(et - 600.0); }

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    SPICEDOUBLE_CELL(cnfine, 2);
    SPICEDOUBLE_CELL(res, MAXWIN);
    SpiceDouble et0, et1, et, a, b, radii[3];
    SpiceInt dim, i, n, k;
    SpiceChar s[40], zeit[64];
    int jahr;
    double abend;

    if (argc < 3) {
        fprintf(stderr, "Aufruf: moon <metakernel> <jahr> [standort=KIELSTW] [abend_utc_stunde=21]\n");
        return 2;
    }
    jahr = atoi(argv[2]);
    STANDORT = argc > 3 ? argv[3] : "KIELSTW";
    abend = argc > 4 ? atof(argv[4]) : 21.0;

    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");
    bodvrd_c("MOON", "RADII", 3, &dim, radii);
    pruefe("bodvrd");
    R_MOND = radii[0];

    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr);
    str2et_c(zeit, &et0);
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr + 1);
    str2et_c(zeit, &et1);
    pruefe("str2et");
    et0 -= 2 * 86400.0;
    et1 += 2 * 86400.0;
    wninsd_c(et0, et1, &cnfine);

    printf("ereignis,art,utc,wert1,wert2,wert3,wert4\n");

    /* taeglich zur Abendstunde */
    for (et = et0 + abend * 3600.0; et <= et1; et += 86400.0) {
        SpiceDouble pa = phaseq_c(et, "MOON", "SUN", "EARTH", "LT+S");
        pruefe("phaseq");
        utc(et, s, sizeof s);
        printf("tag,,%s,%.4f,%.3f,%d,%.4f,%.4f\n", s, 0.5 * (1.0 + cos(pa)), pa * dpr_c(),
               zunehmend(et), durchmesser(abstand(et, "EARTH")), durchmesser(abstand(et, STANDORT)));
    }

    /* Durchmesser-Serie */
    for (et = et0; et <= et1; et += 7200.0) {
        utc(et, s, sizeof s);
        printf("serie,,%s,%.4f,%.4f,,\n", s, durchmesser(abstand(et, "EARTH")), durchmesser(abstand(et, STANDORT)));
    }

    /* Neu- und Vollmond */
    for (k = 0; k < 2; k++) {
        gfsep_c("MOON", "POINT", " ", "SUN", "POINT", " ", "LT+S", "EARTH",
                k == 0 ? "LOCMIN" : "LOCMAX", 0.0, 0.0, 5 * 86400.0, MAXWIN, &cnfine, &res);
        pruefe("gfsep");
        n = wncard_c(&res);
        for (i = 0; i < n; i++) {
            wnfetd_c(&res, i, &a, &b);
            utc(a, s, sizeof s);
            printf("phase,%s,%s,%.3f,,,\n", k == 0 ? "neumond" : "vollmond", s, elongation(a) * dpr_c());
        }
    }
    /* Viertel: Elongation = 90 Grad */
    gfsep_c("MOON", "POINT", " ", "SUN", "POINT", " ", "LT+S", "EARTH",
            "=", halfpi_c(), 0.0, 2 * 86400.0, MAXWIN, &cnfine, &res);
    pruefe("gfsep viertel");
    n = wncard_c(&res);
    for (i = 0; i < n; i++) {
        wnfetd_c(&res, i, &a, &b);
        utc(a, s, sizeof s);
        printf("phase,%s,%s,90,,,\n", zunehmend(a) ? "erstes_viertel" : "letztes_viertel", s);
    }

    /* Perigaeum / Apogaeum (geozentrisch) */
    for (k = 0; k < 2; k++) {
        gfdist_c("MOON", "NONE", "EARTH", k == 0 ? "LOCMIN" : "LOCMAX", 0.0, 0.0,
                 3 * 86400.0, MAXWIN, &cnfine, &res);
        pruefe("gfdist");
        n = wncard_c(&res);
        for (i = 0; i < n; i++) {
            SpiceDouble d;
            wnfetd_c(&res, i, &a, &b);
            d = abstand(a, "EARTH");
            utc(a, s, sizeof s);
            printf("apsis,%s,%s,%.0f,%.4f,,\n", k == 0 ? "perigaeum" : "apogaeum", s, d, durchmesser(d));
        }
    }
    return 0;
}
