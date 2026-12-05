/* Vergleich IAU_EARTH gegen ITRF93 (Erd-BPC) und gegen das eigene Modell aus erdrot.h */
#include <stdio.h>
#include <math.h>
#include "SpiceUsr.h"
#include "erdrot.h"

int main(int argc, char **argv)
{
    furnsh_c(argv[1]);
    const char *tt[] = {"2026-06-01 12:00 UTC", "2026-11-20 03:00 UTC", "2026-12-01 00:00 UTC"};
    for (int i = 0; i < 3; i++) {
        SpiceDouble et, a[3][3], b[3][3], c[3][3], x[3] = {6378.137, 0, 0}, y[3], ya[3], yc[3], m[3][3];
        str2et_c(tt[i], &et);
        pxform_c("ITRF93", "J2000", et, b);
        pxform_c("IAU_EARTH", "J2000", et, a);
        erde_j2000(et, c);                       /* erdfest -> J2000 */
        if (failed_c()) { char s[400]; getmsg_c("SHORT", 400, s); printf("%s: %s\n", tt[i], s); reset_c(); continue; }
        mxv_c(b, x, y); mxv_c(a, x, ya); mxv_c(c, x, yc);
        (void)m;
        printf("%s: IAU_EARTH-ITRF93 %.3f km, eigen-ITRF93 %.3f km\n", tt[i], vdist_c(y, ya), vdist_c(y, yc));
    }
    return 0;
}
