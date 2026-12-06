/*
 * sky.c - Daten fuer die interaktiven Diagramme der Webseite (NAIF CSPICE): Helligkeit, Daemmerung, Mond.
 * Die Himmelsansicht rechnet mit dem himmel-Modul (tools/himmel/export.py), nicht mit diesen Daten.
 *
 * Aufruf:  sky <metakernel> <jahr> [standort=KIELSTW]
 *
 * Ausgabe (CSV auf stdout), Zeiten UTC, Winkel in Grad:
 *   ereignis,koerper,utc,wert1,wert2
 *   ort,<standort>,,breite,laenge                 geodaetisch, Zenit des Rahmens <standort>_TOPO in EARTH_FIXED
 *   mag,<KOERPER>,<utc>,helligkeit,elongation      Planeten taeglich 00:00 UTC
 *   sonne,<grad>,<utc>,auf|ab,                     Sonne kreuzt 0, -6, -12, -18 Grad (0 = Auf-/Untergang: oberer Rand mit Refraktion, -0.8333)
 *   mond,auf|unter,<utc>,,                         Mond auf/unter: oberer Rand mit Refraktion (-0.8333)
 *
 * Helligkeit: Mallama & Hilton (2018), wie im Astronomical Almanac; Saturn mit Ringneigung,
 * Mars ohne Rotations- und Jahreszeitenterme.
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

#define MAXWIN 20000
#define NAMELEN 64

static const char *STANDORT;
static char RAHMEN[NAMELEN];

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

/* Name so waehlen, dass die SPK Daten liefert (DE442: aeussere Planeten nur als BARYCENTER) */
static void ziel(const char *objekt, SpiceDouble et, char *z)
{
    SpiceDouble p[3], lt;
    snprintf(z, NAMELEN, "%s", objekt);
    spkpos_c(z, et, "J2000", "NONE", STANDORT, p, &lt);
    if (!failed_c()) return;
    reset_c();
    snprintf(z, NAMELEN, "%s BARYCENTER", objekt);
    spkpos_c(z, et, "J2000", "NONE", STANDORT, p, &lt);
    pruefe(z);
}

/* Breite des Subbeobachterpunkts (Erde) im Koerperrahmen, Grad */
static double sub_breite(const char *z, const char *rahmen, SpiceDouble et)
{
    SpiceDouble p[3], q[3], m[3][3], lt, r, lon, lat;
    spkpos_c(STANDORT, et, "J2000", "LT+S", z, p, &lt);
    pxform_c("J2000", rahmen, et - lt, m);
    mxv_c(m, p, q);
    reclat_c(q, &r, &lon, &lat);
    pruefe("sub_breite");
    return lat * dpr_c();
}

static void helligkeit(const char *z, const char *objekt, SpiceDouble et)
{
    SpiceDouble p[3], s[3], q[3], lt, lts, d, r, i, el, v, b;
    SpiceChar t[40];
    spkpos_c(z, et, "J2000", "LT+S", STANDORT, p, &lt);
    spkpos_c("SUN", et, "J2000", "LT+S", STANDORT, s, &lts);
    spkpos_c(z, et - lt, "J2000", "NONE", "SUN", q, &lts);
    pruefe("mag");
    d = vnorm_c(p) / 149597870.7;
    r = vnorm_c(q) / 149597870.7;
    i = phaseq_c(et, z, "SUN", STANDORT, "LT+S") * dpr_c();
    el = vsep_c(p, s) * dpr_c();
    pruefe("phase");
    v = 5.0 * log10(r * d);
    if (!strcmp(objekt, "MERCURY"))
        v += -0.613 + i * (6.3280e-02 + i * (-1.6336e-03 + i * (3.3644e-05 + i * (-3.4265e-07
             + i * (1.6893e-09 - 3.0334e-12 * i)))));
    else if (!strcmp(objekt, "VENUS"))
        v += i < 163.7 ? -4.384 + i * (-1.044e-03 + i * (3.687e-04 + i * (-2.814e-06 + 8.938e-09 * i)))
                       : 236.05828 + i * (-2.81914 + 8.39034e-03 * i);
    else if (!strcmp(objekt, "MARS"))
        v += -1.601 + i * (2.267e-02 - 1.302e-04 * i);
    else if (!strcmp(objekt, "JUPITER"))
        v += -9.395 + i * (-3.7e-04 + 6.16e-04 * i);
    else if (!strcmp(objekt, "SATURN")) {
        b = fabs(sub_breite(z, "IAU_SATURN", et)) * rpd_c();
        v += -8.914 - 1.825 * sin(b) + 0.026 * i - 0.378 * sin(b) * exp(-2.25 * i);
    } else if (!strcmp(objekt, "URANUS")) {
        b = fabs(sub_breite(z, "IAU_URANUS", et));
        v += -7.110 - 8.4e-04 * b + i * (6.587e-03 + 1.045e-04 * i);
    } else if (!strcmp(objekt, "NEPTUNE"))
        v += -7.00 + i * (7.944e-03 + 9.617e-05 * i);
    else if (!strcmp(objekt, "PLUTO"))
        v += -1.01;
    utc(et, t, sizeof t);
    printf("mag,%s,%s,%.2f,%.2f\n", objekt, t, v, el);
}

static void kreuzungen(const char *z, SpiceDouble hoehe, const char *ereignis, const char *art,
                       const char *auf, const char *ab, SpiceCell *cnfine, SpiceDouble et0, SpiceDouble et1)
{
    SPICEDOUBLE_CELL(res, MAXWIN);
    SpiceInt i, n;
    SpiceDouble a, b;
    SpiceChar s[40];
    gfposc_c(z, RAHMEN, "LT+S", STANDORT, "LATITUDINAL", "LATITUDE", ">", hoehe * rpd_c(), 0.0, 1800.0,
             MAXWIN / 2, cnfine, &res);
    pruefe(ereignis);
    n = wncard_c(&res);
    for (i = 0; i < n; i++) {
        wnfetd_c(&res, i, &a, &b);
        if (a > et0) { utc(a, s, sizeof s); printf("%s,%s,%s,%s,\n", ereignis, art ? art : auf, s, art ? auf : ""); }
        if (b < et1) { utc(b, s, sizeof s); printf("%s,%s,%s,%s,\n", ereignis, art ? art : ab, s, art ? ab : ""); }
    }
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    static const char *PLANETEN[] = {"MERCURY", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUNE", "PLUTO"};
    static const double DAEMMERUNG[] = {0, -6, -12, -18};
    SPICEDOUBLE_CELL(cnfine, 2);
    SpiceDouble et0, et1, et, et_jahr, zen[3] = {0, 0, 1}, zf[3], m_fest[3][3], r, lon, lat;
    SpiceChar zeit[64], z[NAMELEN], art[16];
    int jahr, k;

    if (argc < 3) {
        fprintf(stderr, "Aufruf: sky <metakernel> <jahr> [standort=KIELSTW]\n");
        return 2;
    }
    jahr = atoi(argv[2]);
    STANDORT = argc > 3 ? argv[3] : "KIELSTW";
    snprintf(RAHMEN, sizeof RAHMEN, "%s_TOPO", STANDORT);

    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");

    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr);
    str2et_c(zeit, &et_jahr);
    pruefe("str2et");
    /* Rand: 2 Tage vorher bis 3 Tage nach Jahresende (Naechte ueber den Jahreswechsel, alle Ortszeiten) */
    et0 = et_jahr - 2 * 86400.0;
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr + 1);
    str2et_c(zeit, &et1);
    et1 += 3 * 86400.0;
    wninsd_c(et0, et1, &cnfine);

    pxform_c(RAHMEN, "EARTH_FIXED", et_jahr, m_fest);
    pruefe("pxform");
    mxv_c(m_fest, zen, zf);
    reclat_c(zf, &r, &lon, &lat);

    printf("ereignis,koerper,utc,wert1,wert2\n");
    printf("ort,%s,,%.6f,%.6f\n", STANDORT, lat * dpr_c(), lon * dpr_c());

    for (et = et0; et <= et1 + 1; et += 86400.0) {
        for (k = 0; k < 8; k++) {
            ziel(PLANETEN[k], et, z);
            helligkeit(z, PLANETEN[k], et);
        }
    }

    /* Sonnenauf-/-untergang ("0") wie ueblich: oberer Rand mit Refraktion = Mittelpunkt bei -0.8333 Grad;
       Daemmerungen -6/-12/-18 fuer den Mittelpunkt. Mond: topozentrisch, oberer Rand mit Refraktion
       (Halbmesser 0.25-0.28 Grad + 0.5667), also ebenfalls etwa -0.8333 Grad. */
    for (k = 0; k < 4; k++) {
        snprintf(art, sizeof art, "%g", DAEMMERUNG[k]);
        kreuzungen("SUN", k == 0 ? -0.8333 : DAEMMERUNG[k], "sonne", art, "auf", "ab", &cnfine, et0, et1);
    }
    kreuzungen("MOON", -0.8333, "mond", NULL, "auf", "unter", &cnfine, et0, et1);
    return 0;
}
