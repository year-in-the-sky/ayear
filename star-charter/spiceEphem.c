// spiceEphem.c
//
// Planetary ephemerides from NASA/NAIF SPICE kernels (e.g. DE442) instead of the
// JPL ASCII DE4xx files. Drop-in backend for jpl_computeXYZ(); enabled with -DUSE_SPICE.
//
// The kernels are loaded from a SPICE meta-kernel. Its path is taken from the
// environment variable STARCHARTER_SPICE_METAKERNEL, or else from the compile-time
// macro SPICE_METAKERNEL. The meta-kernel must provide at least an LSK (for TT->TDB)
// and a planetary SPK with bodies 1-10, 301 and 399 (e.g. de442.bsp).
//
// This file is part of StarCharter (fork for the ayear project). GPL-3.0-or-later.

#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#include <gsl/gsl_math.h>

#include "SpiceUsr.h"

#include "coreUtils/errorReport.h"
#include "coreUtils/strConstants.h"

#include "alias.h"

#include "spiceEphem.h"

#ifndef SPICE_METAKERNEL
#define SPICE_METAKERNEL ""
#endif

//! Astronomical unit in km (IAU 2012 Resolution B2)
static const double SPICE_AU_KM = 149597870.7;

//! Set to 1 once the meta-kernel has been loaded
static int spice_ready = 0;

//! spiceEphem_init - Load the SPICE meta-kernel (once). Not thread safe; callers hold the <spice> critical section.

void spiceEphem_init() {
    if (spice_ready) return;

    // SPICE errors must not abort the program: we check failed_c() ourselves
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");

    const char *mk = getenv("STARCHARTER_SPICE_METAKERNEL");
    if ((mk == NULL) || (mk[0] == '\0')) mk = SPICE_METAKERNEL;
    if (mk[0] == '\0') {
        ephem_fatal(__FILE__, __LINE__,
                    "No SPICE meta-kernel: set STARCHARTER_SPICE_METAKERNEL or compile with -DSPICE_METAKERNEL");
        exit(1);
    }

    furnsh_c(mk);
    if (failed_c()) {
        char spice_msg[1841], msg[LSTR_LENGTH];
        getmsg_c("LONG", sizeof spice_msg, spice_msg);
        snprintf(msg, LSTR_LENGTH, "Could not load SPICE meta-kernel <%s>: %s", mk, spice_msg);
        reset_c();
        ephem_fatal(__FILE__, __LINE__, msg);
        exit(1);
    }

    if (DEBUG) {
        char msg[LSTR_LENGTH];
        snprintf(msg, LSTR_LENGTH, "Loaded SPICE meta-kernel <%s> (%s)", mk, tkvrsn_c("TOOLKIT"));
        ephem_log(msg);
    }
    spice_ready = 1;
}

//! spiceEphem_computeXYZ - Same contract as jpl_computeXYZ(), but evaluated from SPICE kernels.
//! \param [in] body_id - DE4xx body index: 0 Mercury ... 8 Pluto (planetary barycentres), 2 Earth-Moon barycentre,
//! 9 Moon (geocentric, as in the DE4xx ASCII files), 10 Sun.
//! \param [in] jd - Julian day number; TT
//! \param [out] x - Cartesian position (AU), ICRF (SPICE frame J2000). Barycentric except for the Moon.
//! \param [out] y - Cartesian position (AU)
//! \param [out] z - Cartesian position (AU)

void spiceEphem_computeXYZ(int body_id, double jd, double *x, double *y, double *z) {
    // DE4xx index -> (NAIF target, NAIF observer)
    static const int target[11] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 301, 10};
    static const int observer[11] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 399, 0};

    *x = *y = *z = GSL_NAN;
    if ((body_id < 0) || (body_id > 10)) return;

#pragma omp critical (spice)
    {
        spiceEphem_init();

        // Julian date (TT) -> SPICE ephemeris time (TDB seconds past J2000)
        const double tt_seconds = (jd - 2451545.0) * 86400.0;
        const double et = unitim_c(tt_seconds, "TT", "TDB");

        double pos[3], light_time;
        spkezp_c(target[body_id], et, "J2000", "NONE", observer[body_id], pos, &light_time);

        if (failed_c()) {
            // Typically: epoch outside the coverage of the loaded SPK. Behave like the DE4xx reader and return NaN.
            if (DEBUG) {
                char spice_msg[1841], msg[LSTR_LENGTH];
                getmsg_c("SHORT", sizeof spice_msg, spice_msg);
                snprintf(msg, LSTR_LENGTH, "SPICE query body %d at JD %.5f failed: %s", body_id, jd, spice_msg);
                ephem_log(msg);
            }
            reset_c();
        } else {
            *x = pos[0] / SPICE_AU_KM;
            *y = pos[1] / SPICE_AU_KM;
            *z = pos[2] / SPICE_AU_KM;
        }
    }
}

//! spiceEphem_shutdown - Unload all SPICE kernels

void spiceEphem_shutdown() {
#pragma omp critical (spice)
    {
        if (spice_ready) kclear_c();
        spice_ready = 0;
    }
}
