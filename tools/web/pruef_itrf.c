/*
 * pruef_itrf.c - Kontrolle des Standortrahmens: Hoehe/Azimut wie visibility.c (Rahmen <standort>_TOPO, LT+S)
 * zu gegebenen UTC-Zeiten, dazu die geodaetischen Koordinaten des Standorts (WGS84) im Rahmen EARTH_FIXED.
 *
 * Aufruf:  pruef_itrf <metakernel> <standort> <utc> [<utc> ...]
 * Ausgabe: ort,<breite>,<laenge>,<hoehe_m>,<earth_fixed_relativ>
 *          az,<utc>,<KOERPER>,<az>,<alt>          (Grad, Azimut ab Nord ueber Ost)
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
    static const char *K[] = {"SUN", "MOON", "MERCURY", "VENUS", "MARS BARYCENTER", "JUPITER BARYCENTER",
                              "SATURN BARYCENTER", "URANUS BARYCENTER", "NEPTUNE BARYCENTER"};
    SpiceDouble et, p[3], lt, r, lon, lat, alt;
    SpiceChar rahmen[64], rel[64];
    SpiceInt n;
    SpiceBoolean gef;
    int i, k;

    if (argc < 4) { fprintf(stderr, "Aufruf: pruef_itrf <metakernel> <standort> <utc>...\n"); return 2; }
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");
    snprintf(rahmen, sizeof rahmen, "%s_TOPO", argv[2]);
    gcpool_c("TKFRAME_EARTH_FIXED_RELATIVE", 0, 1, sizeof rel, &n, rel, &gef);
    str2et_c(argv[3], &et);
    spkpos_c(argv[2], et, "EARTH_FIXED", "NONE", "EARTH", p, &lt);
    pruefe("standort");
    recgeo_c(p, 6378.137, 1.0 / 298.257223563, &lon, &lat, &alt);
    printf("ort,%.7f,%.7f,%.1f,%s\n", lat * dpr_c(), lon * dpr_c(), alt * 1000.0, gef ? rel : "?");
    for (i = 3; i < argc; i++) {
        str2et_c(argv[i], &et);
        pruefe("str2et");
        for (k = 0; k < 9; k++) {
            spkpos_c(K[k], et, rahmen, "LT+S", argv[2], p, &lt);
            pruefe(K[k]);
            reclat_c(p, &r, &lon, &lat);
            printf("az,%s,%s,%.7f,%.7f\n", argv[i], K[k], -lon * dpr_c() < 0 ? 360.0 - lon * dpr_c() : -lon * dpr_c(),
                   lat * dpr_c());
        }
    }
    return 0;
}
