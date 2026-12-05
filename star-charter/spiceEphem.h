// spiceEphem.h
//
// Planetary ephemerides from NASA/NAIF SPICE kernels (e.g. DE442) instead of the
// JPL ASCII DE4xx files. Drop-in backend for jpl_computeXYZ(); enabled with -DUSE_SPICE.
//
// This file is part of StarCharter (fork for the ayear project). GPL-3.0-or-later.

#ifndef SPICEEPHEM_H
#define SPICEEPHEM_H 1

void spiceEphem_init();

void spiceEphem_computeXYZ(int body_id, double jd, double *x, double *y, double *z);

void spiceEphem_shutdown();

#endif
