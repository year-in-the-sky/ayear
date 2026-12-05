/*
 * comets.c - Kometen eines Jahres, Helligkeit und Sichtbarkeit von einem Standort (CSPICE)
 *
 * Aufruf: comets <METAKERNEL> <JAHR> <STANDORT> <CometEls.txt> [grenzmag=12]
 *   CometEls.txt: Bahnelemente des Minor Planet Center (feste Spalten, siehe MPC "Export Format for Comet Orbits")
 *
 * Bahn: Zweikoerperproblem um die Sonne (conics_c) aus den oskulierenden Elementen (Ekliptik J2000);
 * Stoerungen durch Planeten sind fuer ein Jahr und die Sichtbarkeit vernachlaessigbar. Eine Lichtlaufzeit-Iteration.
 * Helligkeit (Gesamthelligkeit, MPC): m = H + 5 lg(Delta) + 2,5 n lg(r)  -- Kometenhelligkeiten sind unsicher (oft
 * um mehrere Groessenklassen).
 * Sichtbarkeit: je Nacht alle 20 min, Sonne <= -12 Grad, Komet >= 10 Grad hoch; beste Hoehe der Nacht.
 *
 * Ausgabe (CSV):
 *   komet,<name>,<datum>,mag,r_AE,delta_AE,elong,h_max,utc_hmax,ra_h,dec   (eine Zeile je Nacht, in der er zu sehen ist
 *                                                                       und heller als grenzmag)
 *   bahn,<name>,,q,e,i,T_peri,H,n
 */
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "SpiceUsr.h"

static char ORT[64], TOPO[64];
static double GM_SUN;
static const double AE = 149597870.7;

typedef struct { char name[64]; double el[8], q, e, inc, H, n; char tp[32]; } Komet;

static void pruefe(const char *wo)
{
    if (failed_c()) {
        char m[1841];
        getmsg_c("LONG", sizeof m, m);
        fprintf(stderr, "SPICE-Fehler in %s: %s\n", wo, m);
        reset_c();
    }
}

static int feld(const char *z, int a, int b, char *out, size_t n)  /* Spalten a..b (1-basiert) */
{
    int len = (int)strlen(z), k = 0;
    for (int i = a - 1; i < b && i < len && k < (int)n - 1; i++) out[k++] = z[i];
    out[k] = 0;
    while (k > 0 && (out[k - 1] == ' ' || out[k - 1] == '\n' || out[k - 1] == '\r')) out[--k] = 0;
    char *p = out;
    while (*p == ' ') p++;
    memmove(out, p, strlen(p) + 1);
    return out[0] != 0;
}

static int lese(const char *z, Komet *k)
{
    char f[80];
    double jahr, mon, tag;
    if (!feld(z, 15, 18, f, sizeof f)) return 0; jahr = atof(f);
    feld(z, 20, 21, f, sizeof f); mon = atof(f);
    feld(z, 23, 29, f, sizeof f); tag = atof(f);
    feld(z, 31, 39, f, sizeof f); k->q = atof(f);
    feld(z, 42, 49, f, sizeof f); k->e = atof(f);
    feld(z, 52, 59, f, sizeof f); double w = atof(f);
    feld(z, 62, 69, f, sizeof f); double node = atof(f);
    feld(z, 72, 79, f, sizeof f); k->inc = atof(f);
    if (!feld(z, 92, 95, f, sizeof f)) return 0; k->H = atof(f);
    feld(z, 97, 100, f, sizeof f); k->n = f[0] ? atof(f) : 4.0;
    feld(z, 103, 158, k->name, sizeof k->name);
    for (char *p = k->name; *p; p++) if (*p == ',') *p = ' ';
    int ti = (int)tag;
    double frac = tag - ti;
    char s[64];
    snprintf(s, sizeof s, "%04d-%02d-%02d 00:00:00 TDB", (int)jahr, (int)mon, ti);
    SpiceDouble tp;
    str2et_c(s, &tp);
    if (failed_c()) {
        char m[1841];
        getmsg_c("SHORT", sizeof m, m);
        fprintf(stderr, "Perihelzeit '%s' (%s): %s\n", s, k->name, m);
        reset_c();
        return 0;
    }
    tp += frac * 86400.0;
    snprintf(k->tp, sizeof k->tp, "%04d-%02d-%06.3f", (int)jahr, (int)mon, tag);
    k->el[0] = k->q * AE;  k->el[1] = k->e;  k->el[2] = k->inc * rpd_c();
    k->el[3] = node * rpd_c(); k->el[4] = w * rpd_c(); k->el[5] = 0.0;  /* M = 0 im Perihel */
    k->el[6] = tp; k->el[7] = GM_SUN;
    return 1;
}

/* Komet relativ zum Standort (J2000, km), mit Lichtlaufzeit; r = Sonnenabstand (km) */
static void komet_topo(const Komet *k, SpiceDouble et, SpiceDouble v[3], double *r)
{
    SpiceDouble sun[3], lt, st[6], h[3], rot[3][3];
    spkpos_c("SUN", et, "J2000", "NONE", ORT, sun, &lt);
    pxform_c("ECLIPJ2000", "J2000", et, rot);
    double tau = 0;
    for (int i = 0; i < 2; i++) {
        conics_c(k->el, et - tau, st);
        mxv_c(rot, st, h);
        vadd_c(sun, h, v);
        tau = vnorm_c(v) / clight_c();
    }
    *r = vnorm_c(h);
}

static double hoehe_vec(const SpiceDouble v[3], SpiceDouble et)
{
    SpiceDouble rot[3][3], t[3], r, lon, lat;
    pxform_c("J2000", TOPO, et, rot);
    mxv_c(rot, v, t);
    reclat_c(t, &r, &lon, &lat);
    return lat * dpr_c();
}

static double sonne_h(SpiceDouble et)
{
    SpiceDouble p[3], lt;
    spkpos_c("SUN", et, "J2000", "LT+S", ORT, p, &lt);
    return hoehe_vec(p, et);
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    if (argc < 5) {
        fprintf(stderr, "Aufruf: comets <METAKERNEL> <JAHR> <STANDORT> <CometEls.txt> [grenzmag=12]\n");
        return 1;
    }
    snprintf(ORT, sizeof ORT, "%s", argv[3]);
    snprintf(TOPO, sizeof TOPO, "%s_TOPO", ORT);
    double grenz = argc > 5 ? atof(argv[5]) : 12.0;
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");
    SpiceInt n;
    bodvrd_c("SUN", "GM", 1, &n, &GM_SUN);
    pruefe("GM");
    int jahr = atoi(argv[2]);
    char s[64];
    SpiceDouble t0, t1;
    snprintf(s, sizeof s, "%d-01-01T12:00:00", jahr); str2et_c(s, &t0);
    snprintf(s, sizeof s, "%d-01-01T12:00:00", jahr + 1); str2et_c(s, &t1);

    /* Nachtzeiten einmal vorberechnen: je Tag Abtastpunkte mit Sonne <= -12 Grad (12 UTC bis 12 UTC) */
    int ntag = (int)((t1 - t0) / 86400.0 + 0.5);
    int (*nacht)[72] = calloc(ntag, sizeof *nacht);
    int *nn = calloc(ntag, sizeof(int));
    for (int d = 0; d < ntag; d++)
        for (int j = 0; j < 72; j++) {
            SpiceDouble t = t0 + d * 86400.0 + j * 1200.0;
            if (sonne_h(t) <= -12.0) nacht[d][nn[d]++] = j;
        }

    FILE *f = fopen(argv[4], "r");
    if (!f) { perror(argv[4]); return 1; }
    printf("ereignis,name,datum,w1,w2,w3,w4,w5,w6,w7,w8\n");
    char z[512];
    int gelesen = 0, gezeigt = 0;
    while (fgets(z, sizeof z, f)) {
        Komet k;
        if (!lese(z, &k)) continue;
        gelesen++;
        /* grober Vorfilter: hellste moegliche Helligkeit im Jahr (Delta >= |r-1|, alle 5 Tage) */
        double best = 99;
        for (SpiceDouble t = t0; t < t1; t += 5 * 86400.0) {
            SpiceDouble v[3]; double r;
            komet_topo(&k, t, v, &r);
            double m = k.H + 5 * log10(vnorm_c(v) / AE) + 2.5 * k.n * log10(r / AE);
            if (m < best) best = m;
        }
        pruefe(k.name);
        if (best > grenz + 0.5) continue;
        int zeilen = 0;
        for (int d = 0; d < ntag; d++) {
            double hb = -90; SpiceDouble tb = 0; SpiceDouble vb[3]; double rb = 0;
            for (int i = 0; i < nn[d]; i++) {
                SpiceDouble t = t0 + d * 86400.0 + nacht[d][i] * 1200.0, v[3]; double r;
                komet_topo(&k, t, v, &r);
                double h = hoehe_vec(v, t);
                if (h > hb) { hb = h; tb = t; vequ_c(v, vb); rb = r; }
            }
            if (hb < 10.0) continue;
            double delta = vnorm_c(vb);
            double m = k.H + 5 * log10(delta / AE) + 2.5 * k.n * log10(rb / AE);
            if (m > grenz) continue;
            SpiceDouble sun[3], lt, rr, ra, dec;
            spkpos_c("SUN", tb, "J2000", "NONE", ORT, sun, &lt);
            recrad_c(vb, &rr, &ra, &dec);
            char u[40], dat[16];
            et2utc_c(tb, "ISOC", 0, 32, u);
            et2utc_c(t0 + d * 86400.0, "ISOC", 0, 32, s);
            snprintf(dat, sizeof dat, "%.10s", s);
            printf("komet,%s,%s,%.2f,%.3f,%.3f,%.1f,%.1f,%s,%.4f,%.3f\n", k.name, dat, m, rb / AE, delta / AE,
                   vsep_c(vb, sun) * dpr_c(), hb, u, ra * dpr_c() / 15.0, dec * dpr_c());
            zeilen++;
        }
        if (zeilen) {
            printf("bahn,%s,,%.4f,%.5f,%.3f,%s,%.1f,%.1f\n", k.name, k.q, k.e, k.inc, k.tp, k.H, k.n);
            gezeigt++;
        }
        pruefe(k.name);
    }
    fclose(f);
    fprintf(stderr, "%d Kometen gelesen, %d sichtbar heller als %.1f mag\n", gelesen, gezeigt, grenz);
    return 0;
}
