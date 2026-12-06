/*
 * visibility.c - Auf- und Untergaenge eines Objekts und der Sonne fuer ein Jahr (NAIF CSPICE).
 *
 * Aufruf:
 *   visibility <metakernel> <objekt> <jahr> [standort=KIELSTW] [horizont_grad=0] [sonnen_horizont_grad]
 *
 *   objekt     Name aus den geladenen Ephemeriden, z. B. MERCURY, VENUS, MARS, JUPITER, MOON.
 *              Liefert die SPK keine Daten fuer den Koerper selbst (DE442: nur Merkur, Venus,
 *              Erde, Mond), wird automatisch "<OBJEKT> BARYCENTER" genommen.
 *   standort   Name aus der Standort-SPK; der topozentrische Rahmen heisst <standort>_TOPO.
 *   horizont   Hoehe des Mittelpunkts in Grad fuer Auf-/Untergang (0 = geometrisch; ueblich mit Refraktion
 *              -0.5667, Sonne und Mond oberer Rand mit Refraktion -0.8333).
 *   --fenster-hoehe H / --fenster-sonne S: Beobachtungsfenster nur, wo das Objekt hoeher als H und die
 *              Sonne tiefer als S steht (z. B. 5 und -6); ohne Angabe gelten die Horizonte von Auf-/Untergang.
 *   sonnen_horizont  Hoehe der Sonne fuer Auf-/Untergang und Dunkelheit (Standard = horizont;
 *              -6 = buergerliche, -12 = nautische Daemmerung).
 *
 * Methode: SPICE Geometry Finder gfposc_c sucht die Intervalle, in denen die Breite
 * (= Hoehe) im Rahmen <standort>_TOPO ueber dem Horizont liegt; Korrektur LT+S
 * (scheinbare Position). Intervallanfang = Aufgang, Intervallende = Untergang.
 *
 * Ausgabe (CSV auf stdout), Zeiten in UTC; die Umrechnung in Ortszeit macht der Plot:
 *   ereignis,koerper,utc,utc_ende
 *   rise,MERCURY,2027-01-01T07:12:03,
 *   fenster,abend,2027-02-03T16:05:10,2027-02-03T17:40:52   (Beobachtungsfenster)
 *
 * Mit --grid DATEI zusaetzlich ein Hoehenraster fuer Hoehenlinien:
 *   tag,y,hoehe_objekt,hoehe_sonne   (y = Achswert in Stunden Ortszeit UTC+offset, > 24 = Folgetag)
 */
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "SpiceUsr.h"

#define MAXWIN 20000
#define NAMELEN 64

static void pruefe(const char *wo)
{
    if (failed_c()) {
        SpiceChar msg[1841];
        getmsg_c("LONG", sizeof msg, msg);
        fprintf(stderr, "SPICE-Fehler (%s): %s\n", wo, msg);
        exit(1);
    }
}

/* Name des Objekts so waehlen, dass die geladenen SPKs Daten fuer das ganze Jahr liefern */
static void waehle_ziel(const char *objekt, const char *standort, SpiceDouble et0, SpiceDouble et1,
                        char *ziel)
{
    SpiceDouble pos[3], lt;
    int versuch;

    for (versuch = 0; versuch < 2; versuch++) {
        if (versuch == 0) snprintf(ziel, NAMELEN, "%s", objekt);
        else              snprintf(ziel, NAMELEN, "%s BARYCENTER", objekt);
        spkpos_c(ziel, et0, "J2000", "NONE", standort, pos, &lt);
        if (!failed_c()) spkpos_c(ziel, et1, "J2000", "NONE", standort, pos, &lt);
        if (!failed_c()) return;
        reset_c();
    }
    fprintf(stderr, "Keine Ephemeride fuer %s (auch nicht als BARYCENTER) im Zeitraum.\n", objekt);
    exit(1);
}

static void durchgaenge(const char *ziel, const char *etikett, const char *standort, const char *rahmen,
                        SpiceDouble horizont, SpiceDouble et0, SpiceDouble et1, SpiceDouble schritt,
                        SpiceCell *cnfine, SpiceCell *result, int ausgabe)
{
    SpiceInt i, n;
    SpiceDouble a, b;
    SpiceChar utc[40];

    gfposc_c(ziel, rahmen, "LT+S", standort, "LATITUDINAL", "LATITUDE", ">",
             horizont, 0.0, schritt, MAXWIN / 2, cnfine, result);
    pruefe(ziel);

    n = ausgabe ? wncard_c(result) : 0;      /* ausgabe 0: nur Intervalle (Fenstergrenzen), keine rise/set-Zeilen */
    for (i = 0; i < n; i++) {
        wnfetd_c(result, i, &a, &b);
        if (a > et0) { et2utc_c(a, "ISOC", 0, sizeof utc, utc); printf("rise,%s,%s,\n", etikett, utc); }
        if (b < et1) { et2utc_c(b, "ISOC", 0, sizeof utc, utc); printf("set,%s,%s,\n",  etikett, utc); }
    }
}

/* Beobachtungsfenster = Objekt ueber der Fensterhoehe UND Sonne unter der Fenstergrenze
   (--fenster-hoehe / --fenster-sonne, sonst die Horizonte von Auf-/Untergang).
   Art: abend (beginnt mit Sonnenuntergang), morgen (endet mit Sonnenaufgang),
   nacht (beides: die ganze Nacht), mitte (weder noch, z. B. Objekt geht nachts auf und unter). */
static void fenster(SpiceCell *objekt_oben, SpiceCell *sonne_oben, SpiceCell *cnfine)
{
    SPICEDOUBLE_CELL(sonne_unten, MAXWIN);
    SPICEDOUBLE_CELL(obs, MAXWIN);
    SpiceInt i, j, n, m;
    SpiceDouble a, b, sa, sb;
    SpiceChar u1[40], u2[40];
    const SpiceDouble eps = 1.0;   /* s */

    wndifd_c(cnfine, sonne_oben, &sonne_unten);
    wnintd_c(objekt_oben, &sonne_unten, &obs);
    pruefe("fenster");

    n = wncard_c(&obs);
    m = wncard_c(&sonne_unten);
    for (i = 0; i < n; i++) {
        int abend = 0, morgen = 0;
        const char *art;
        wnfetd_c(&obs, i, &a, &b);
        for (j = 0; j < m; j++) {
            wnfetd_c(&sonne_unten, j, &sa, &sb);
            if (a >= sa - eps && b <= sb + eps) {
                abend  = (a - sa) < eps;
                morgen = (sb - b) < eps;
                break;
            }
        }
        art = abend && morgen ? "nacht" : abend ? "abend" : morgen ? "morgen" : "mitte";
        et2utc_c(a, "ISOC", 0, sizeof u1, u1);
        et2utc_c(b, "ISOC", 0, sizeof u2, u2);
        printf("fenster,%s,%s,%s\n", art, u1, u2);
    }
}

/* Hoehenraster fuer Hoehenlinien: je Tag und Achsstufe die Hoehe von Objekt und Sonne.
   Achse wie im Plot: Stunden Ortszeit (UTC + offset) ab Mitternacht des Datums, > 24 = Folgetag. */
static void raster(const char *datei, const char *ziel, const char *standort, const char *rahmen, int jahr,
                   double offset, double ymin, double ymax, double schritt_min)
{
    FILE *f = fopen(datei, "w");
    SpiceDouble et_tag, et, pos[3], lt, r, lon, lat_obj, lat_sun;
    SpiceChar zeit[40], datum[40];
    double y;
    int tag, ntage;

    if (f == NULL) { perror(datei); exit(1); }
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr);
    str2et_c(zeit, &et_tag);
    ntage = ((jahr % 4 == 0 && jahr % 100 != 0) || jahr % 400 == 0) ? 366 : 365;

    fprintf(f, "tag,y,hoehe_objekt,hoehe_sonne\n");
    for (tag = 0; tag <= ntage; tag++, et_tag += 86400.0) {
        et2utc_c(et_tag + 43200.0, "ISOC", 0, sizeof datum, datum);
        datum[10] = '\0';
        for (y = ymin; y <= ymax + 1e-9; y += schritt_min / 60.0) {
            et = et_tag + (y - offset) * 3600.0;
            spkpos_c(ziel, et, rahmen, "LT+S", standort, pos, &lt);
            reclat_c(pos, &r, &lon, &lat_obj);
            spkpos_c("SUN", et, rahmen, "LT+S", standort, pos, &lt);
            reclat_c(pos, &r, &lon, &lat_sun);
            pruefe("raster");
            fprintf(f, "%s,%.4f,%.3f,%.3f\n", datum, y, lat_obj * dpr_c(), lat_sun * dpr_c());
        }
    }
    fclose(f);
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    SPICEDOUBLE_CELL(cnfine, 2);
    SPICEDOUBLE_CELL(objekt_oben, MAXWIN);
    SPICEDOUBLE_CELL(sonne_oben, MAXWIN);
    char ziel[NAMELEN], rahmen[NAMELEN], zeit[64];
    const char *mk, *objekt, *standort;
    int jahr;
    SpiceDouble horizont, sonne_horizont, et0, et1;
    SPICEDOUBLE_CELL(objekt_fenster, MAXWIN);
    SPICEDOUBLE_CELL(sonne_fenster, MAXWIN);
    double f_hoehe = -999.0, f_sonne = -999.0;   /* Beobachtungsfenster: Mindesthoehe Objekt, Grenze Sonne */

    /* Optionen fuer das Hoehenraster: --grid DATEI [--offset 1] [--ymin 16] [--ymax 33] [--step 10] */
    const char *grid = NULL;
    double g_offset = 1.0, g_ymin = 16.0, g_ymax = 33.0, g_step = 10.0;
    int i, npos = 1;
    for (i = 1; i < argc; i++) {
        if (strncmp(argv[i], "--", 2) == 0 && i + 1 < argc) {
            const char *o = argv[i] + 2, *v = argv[++i];
            if      (!strcmp(o, "grid"))   grid = v;
            else if (!strcmp(o, "offset")) g_offset = atof(v);
            else if (!strcmp(o, "ymin"))   g_ymin = atof(v);
            else if (!strcmp(o, "ymax"))   g_ymax = atof(v);
            else if (!strcmp(o, "step"))   g_step = atof(v);
            else if (!strcmp(o, "fenster-hoehe")) f_hoehe = atof(v);
            else if (!strcmp(o, "fenster-sonne")) f_sonne = atof(v);
            else { fprintf(stderr, "unbekannte Option --%s\n", o); return 2; }
        } else {
            argv[npos++] = argv[i];
        }
    }
    argc = npos;

    if (argc < 4) {
        fprintf(stderr, "Aufruf: visibility <metakernel> <objekt> <jahr> [standort=KIELSTW] "
                        "[horizont_grad=0] [sonnen_horizont_grad=horizont]\n"
                        "         [--grid datei.csv --offset 1 --ymin 16 --ymax 33 --step 10]\n"
                        "         [--fenster-hoehe 5 --fenster-sonne -6]\n");
        return 2;
    }
    mk       = argv[1];
    objekt   = argv[2];
    jahr     = atoi(argv[3]);
    standort = argc > 4 ? argv[4] : "KIELSTW";
    horizont = (argc > 5 ? atof(argv[5]) : 0.0) * rpd_c();
    sonne_horizont = argc > 6 ? atof(argv[6]) * rpd_c() : horizont;   /* z. B. -6: buergerliche Daemmerung */
    snprintf(rahmen, sizeof rahmen, "%s_TOPO", standort);

    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(mk);
    pruefe("furnsh");

    /* einen Tag Rand auf beiden Seiten, damit Ereignisse am Jahreswechsel in jeder Ortszeit drin sind */
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr);
    str2et_c(zeit, &et0);
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", jahr + 1);
    str2et_c(zeit, &et1);
    pruefe("str2et");
    et0 -= 86400.0;
    et1 += 86400.0;
    wninsd_c(et0, et1, &cnfine);

    waehle_ziel(objekt, standort, et0, et1, ziel);
    fprintf(stderr, "Objekt %s, Standort %s (%s), Horizont %.3f Grad, Sonne %.3f Grad, %d\n",
            ziel, standort, rahmen, horizont * dpr_c(), sonne_horizont * dpr_c(), jahr);

    printf("ereignis,koerper,utc,utc_ende\n");
    /* Schritt 1 h: kuerzer als jede Sicht- bzw. Unsichtbarkeitsphase von Sonne und Planeten.
       Fuer den Mond in Polnaehe ggf. kleiner waehlen. */
    durchgaenge(ziel, objekt, standort, rahmen, horizont, et0, et1, 3600.0, &cnfine, &objekt_oben, 1);
    durchgaenge("SUN", "SUN", standort, rahmen, sonne_horizont, et0, et1, 3600.0, &cnfine, &sonne_oben, 1);
    /* Beobachtungsfenster mit eigenen Grenzen: Objekt hoch genug, Sonne tief genug (sonst Scheinfenster in der
       hellen Daemmerung bzw. dicht am Horizont, z. B. Venus bei 3 Grad Elongation) */
    if (f_hoehe > -900.0)
        durchgaenge(ziel, objekt, standort, rahmen, f_hoehe * rpd_c(), et0, et1, 3600.0, &cnfine, &objekt_fenster, 0);
    if (f_sonne > -900.0)
        durchgaenge("SUN", "SUN", standort, rahmen, f_sonne * rpd_c(), et0, et1, 3600.0, &cnfine, &sonne_fenster, 0);
    fenster(f_hoehe > -900.0 ? &objekt_fenster : &objekt_oben, f_sonne > -900.0 ? &sonne_fenster : &sonne_oben, &cnfine);
    if (grid != NULL) raster(grid, ziel, standort, rahmen, jahr, g_offset, g_ymin, g_ymax, g_step);
    return 0;
}
