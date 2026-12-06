/*
 * orte_spk.c - SPK der Beobachtungsorte (Typ 8, fester Ort relativ zur Erde im Rahmen EARTH_FIXED = ITRF93).
 * Ersetzt pinpoint/kiel.bsp; aufgerufen von orte_kernel.py, das auch die Rahmen (orte.tf) schreibt.
 *
 * Aufruf:  orte_spk <lsk> <orte.tf> <aus.bsp> <kuerzel>:<naif>:<breite>:<laenge>:<hoehe_m> [...]
 *          geodaetisch auf dem WGS84-Ellipsoid, Grad (Ost positiv), Meter
 * Zeitraum 1600-2600 (wie DE442), zwei gleiche Zustaende, lineare Interpolation.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "SpiceUsr.h"

static void pruefe(const char *wo)
{
    if (failed_c()) {
        SpiceChar msg[1841];
        getmsg_c("LONG", sizeof msg, msg);
        fprintf(stderr, "SPICE-Fehler (%s): %s\n", wo, msg);
        exit(1);
    }
}

int main(int argc, char **argv)
{
    SpiceInt handle, naif, i;
    SpiceDouble et0, et1, pos[3], st[12], lat, lon, h;
    SpiceChar name[64];

    if (argc < 5) { fprintf(stderr, "Aufruf: orte_spk <lsk> <orte.tf> <aus.bsp> KUERZEL:NAIF:BREITE:LAENGE:HOEHE ...\n"); return 2; }
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    furnsh_c(argv[2]);
    pruefe("furnsh");
    str2et_c("1600-01-02 00:00 TDB", &et0);
    str2et_c("2600-12-30 00:00 TDB", &et1);
    remove(argv[3]);
    spkopn_c(argv[3], "ayear Beobachtungsorte", 1024, &handle);
    pruefe("spkopn");
    for (i = 4; i < argc; i++) {
        if (sscanf(argv[i], "%63[^:]:%d:%lf:%lf:%lf", name, &naif, &lat, &lon, &h) != 5) {
            fprintf(stderr, "Ort nicht lesbar: %s\n", argv[i]);
            return 2;
        }
        georec_c(lon * rpd_c(), lat * rpd_c(), h / 1000.0, 6378.137, 1.0 / 298.257223563, pos);
        memset(st, 0, sizeof st);
        memcpy(st, pos, sizeof pos);
        memcpy(st + 6, pos, sizeof pos);
        spkw08_c(handle, naif, 399, "EARTH_FIXED", et0, et1, name, 1, 2, st, et0, et1 - et0);
        pruefe(name);
        printf("%s %d: %.6f %.6f %.1f m -> %.4f %.4f %.4f km\n", name, naif, lat, lon, h, pos[0], pos[1], pos[2]);
    }
    spkcls_c(handle);
    pruefe("spkcls");
    return 0;
}
