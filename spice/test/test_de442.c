/* Rauchtest: Toolkit-Version, Kernels laden, Positionen aus DE442. */
#include <stdio.h>
#include "SpiceUsr.h"

int main(int argc, char **argv)
{
    SpiceDouble et, pos[3], lt;
    SpiceChar   utc[40];
    const char *ziele[] = { "SUN", "MOON", "MARS BARYCENTER", "JUPITER BARYCENTER" };
    int i;

    printf("Toolkit: %s\n", tkvrsn_c("TOOLKIT"));
    if (argc < 2) { fprintf(stderr, "Aufruf: test_de442 <metakernel>
"); return 2; }
    furnsh_c(argv[1]);

    str2et_c("2026-12-05 12:00:00 UTC", &et);
    et2utc_c(et, "ISOC", 3, sizeof utc, utc);
    printf("Epoche:  %s UTC  (ET = %.3f s nach J2000)\n", utc, et);

    for (i = 0; i < 4; i++) {
        spkpos_c(ziele[i], et, "J2000", "LT+S", "EARTH", pos, &lt);
        printf("Erde -> %-20s  %16.3f km  = %.9f AU   Lichtzeit %9.3f s\n",
               ziele[i], vnorm_c(pos), vnorm_c(pos) / 149597870.7, lt);
    }
    return failed_c() ? 1 : 0;
}
