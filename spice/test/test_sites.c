/* Standort-Kernels pruefen: Segment-Rahmen in kiel.bsp, Lage der Standorte, Sonne im Topo-Rahmen. */
#include <stdio.h>
#include <string.h>
#include "SpiceUsr.h"

/* Kernel-Wurzel zur Uebersetzungszeit: -DK=\"/pfad/zu/kernels/\" */
#ifndef K
#define K "C:/Users/<BENUTZER>/rechner/ayear/spice/kernels/"
#endif

int main(int argc, char **argv)
{
    const char *rel = argc > 1 ? argv[1] : "IAU_EARTH";
    const char *sites[] = { "KIELSTW", "BERLINSTW", "MUNICHSTW", "MOSCOWPLT", "DYNSTW" };
    SpiceInt handle, body, center, frame, type;
    SpiceDouble descr[5], dc[2], first, last, et, pos[3], lt, r, lon, lat;
    SpiceChar ident[41], fname[33];
    SpiceBoolean found; SpiceInt bgn, end;
    int i;

    furnsh_c(K "lsk/naif0012.tls");
    furnsh_c(K "pck/pck00011.tpc");
    furnsh_c(K "pck/earth_latest_high_prec.bpc");
    furnsh_c(K "fk/earth_fixed.tf");
    furnsh_c(K "fk/kiel.tf");
    furnsh_c(K "spk/de442.bsp");
    furnsh_c(K "spk/kiel.bsp");

    /* Kiel.tf ueberschreibt TKFRAME_EARTH_FIXED_RELATIVE; optional hier umbiegen */
    {
        SpiceChar v[1][33]; strncpy(v[0], rel, 32); v[0][32] = 0;
        pcpool_c("TKFRAME_EARTH_FIXED_RELATIVE", 1, 33, v);
    }
    printf("EARTH_FIXED relativ zu %s\n", rel);

    str2et_c("2026-12-21 12:00:00 UTC", &et);
    for (i = 0; i < 5; i++) {
        SpiceInt code; SpiceBoolean f;
        bods2c_c(sites[i], &code, &f);
        spksfs_c(code, et, sizeof ident, &handle, descr, ident, &found);
        spkuds_c(descr, &body, &center, &frame, &type, &first, &last, &bgn, &end);
        frmnam_c(frame, sizeof fname, fname);
        spkezp_c(code, et, "ITRF93", "NONE", 399, pos, &lt);
        reclat_c(pos, &r, &lon, &lat);
        printf("%-10s id %d  Segment: Typ %d, Rahmen %d (%s)  ITRF93: lat %.4f lon %.4f r %.3f km\n",
               sites[i], code, type, frame, fname, lat * dpr_c(), lon * dpr_c(), r);
    }

    /* Sonne von Kiel am 21.12.2026 12:00 UTC, scheinbar (LT+S), im Topo-Rahmen: +X Nord, +Y West, +Z Zenit */
    spkpos_c("SUN", et, "KIELSTW_TOPO", "LT+S", "KIELSTW", pos, &lt);
    reclat_c(pos, &r, &lon, &lat);
    printf("Sonne von KIELSTW 2026-12-21 12:00 UTC: Hoehe %.3f deg, Azimut %.3f deg (N ueber O)\n",
           lat * dpr_c(), -lon * dpr_c() < 0 ? 360 - lon * dpr_c() : -lon * dpr_c());
    return failed_c() ? 1 : 0;
}
