/*
 * asteroids.c - Kleinplaneten eines Jahres: Helligkeit, Sichtbarkeit und Sternbedeckungen fuer einen Standort
 *
 * Aufruf:
 *   asteroids <METAKERNEL> <JAHR> <STANDORT> <ORDNER> bahn
 *       taegliche geozentrische Orte (fuer die Sternauswahl):  bahn,<nr>,<datum>,ra_h,dec
 *   asteroids <METAKERNEL> <JAHR> <STANDORT> <ORDNER> <STERNE.csv> [abstand_km=300]
 *       sicht,<nr name>,<datum>,mag,r_AE,delta_AE,elong,h_max,utc_hmax,ra_h,dec   (Naechte: Sonne <= -12 Grad,
 *                                                                             Kleinplanet >= 10 Grad, heller 11 mag)
 *       bed,<nr name>,utc_mitte,stern,v_stern,mag_ast,abstand_km,radius_km,dauer_s,h_stern,sonne_h,abfall_mag
 *           Schattenmitte geht in abstand_km am Standort vorbei (quer zur Bahn); abstand < radius: Bedeckung
 *           in Kiel bei exakter Vorhersage. dauer_s = Sehnenlaenge/Schattengeschwindigkeit (0, wenn vorbei).
 *       pfad,<nr name>,utc_mitte,k,utc,lon,lat,h_stern,h_sonne
 *           Schattenpfad auf der Erde je Kandidat (k = -1..1: Linie in Vielfachen des Radius neben der Mitte),
 *           Punkte bis 1500 km vom Standort, mit Stern- und Sonnenhoehe am Ort
 *   ORDNER: asteroids.csv (nummer,name,spkid,datei,H,G,durchmesser_km) und die SPK-Dateien aus fetch_asteroids.py
 *   STERNE.csv: <nr>,hip,ra,dec,pmra,pmdec,v,name (Epoche J1991.25, aus tycho_select.py)
 *
 * Helligkeit: H,G-System (Bowell et al. 1989). Abstand quer zur Bahn: kleinster topozentrischer Winkelabstand
 * (astrometrisch) mal Entfernung. Genauigkeit: Bahn (aktuelle JPL-Loesung) und Tycho-2-Orte (~0,06" + Eigenbewegung)
 * zusammen ~50-150 km in der Lage des Pfades: die Liste nennt Kandidaten, keine Garantie.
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
#include "erdrot.h"          /* ../eclipse: Erdorientierung statt IAU_EARTH (~10 km) */

typedef struct { int nr; char name[48], spk[16], datei[64]; double H, G, D; } Ast;
typedef struct { int nr; char id[24]; double u0[3], du[3], v; } Stern;

static char ORT[64], TOPO[80];
static const double AE = 149597870.7;
static Ast A[1024];
static int NA;
static Stern *ST;
static int NS;

static void pruefe(const char *wo)
{
    if (failed_c()) {
        char m[1841];
        getmsg_c("LONG", sizeof m, m);
        fprintf(stderr, "SPICE-Fehler in %s: %s\n", wo, m);
        reset_c();
    }
}

static void utc(SpiceDouble et, char *s) { et2utc_c(et, "ISOC", 1, 32, s); }

static double hoehe(const char *z, SpiceDouble et)
{
    SpiceDouble p[3], lt, r, lon, lat;
    spkpos_c(z, et, TOPO, "LT+S", ORT, p, &lt);
    reclat_c(p, &r, &lon, &lat);
    return lat * dpr_c();
}

static double hoehe_vec(const double u[3], SpiceDouble et)
{
    SpiceDouble rot[3][3], t[3], r, lon, lat;
    pxform_c("J2000", TOPO, et, rot);
    mxv_c(rot, u, t);
    reclat_c(t, &r, &lon, &lat);
    return lat * dpr_c();
}

/* topozentrisch, astrometrisch: Einheitsvektor, Entfernung (km) */
static double topo(const Ast *a, SpiceDouble et, double u[3])
{
    SpiceDouble p[3], lt;
    spkpos_c(a->spk, et, "J2000", "LT", ORT, p, &lt);
    double d = vnorm_c(p);
    vscl_c(1.0 / d, p, u);
    return d;
}

static double helligkeit(const Ast *a, SpiceDouble et, double *r_ae, double *d_ae, double *elong)
{
    SpiceDouble p[3], s[3], h[3], lt;
    spkpos_c(a->spk, et, "J2000", "LT", ORT, p, &lt);
    spkpos_c("SUN", et - lt, "J2000", "NONE", a->spk, s, &lt);   /* Kleinplanet -> Sonne */
    SpiceDouble os[3];
    spkpos_c("SUN", et, "J2000", "LT", ORT, os, &lt);
    vminus_c(s, h);
    double r = vnorm_c(s), d = vnorm_c(p);
    SpiceDouble mp[3];
    vminus_c(p, mp);
    double alpha = vsep_c(s, mp);                                    /* Phasenwinkel */
    double t = tan(alpha / 2);
    double p1 = exp(-3.33 * pow(t, 0.63)), p2 = exp(-1.87 * pow(t, 1.22));
    *r_ae = r / AE; *d_ae = d / AE; *elong = vsep_c(p, os) * dpr_c();
    return a->H + 5 * log10(*r_ae * *d_ae) - 2.5 * log10((1 - a->G) * p1 + a->G * p2);
}

static void stern(int j, SpiceDouble et, double u[3])
{
    double jahre = et / (365.25 * 86400.0) + 8.75;
    for (int i = 0; i < 3; i++) u[i] = ST[j].u0[i] + jahre * ST[j].du[i];
    vhat_c(u, u);
}

static double sep(const Ast *a, int j, SpiceDouble et, double *dist)
{
    double u[3], s[3];
    *dist = topo(a, et, u);
    stern(j, et, s);
    return vsep_c(u, s);
}

/* Schattenpfad auf der Erde: Gerade durch den Kleinplaneten (geozentrisch, astrometrisch) parallel zum
 * Sternvektor, Schnitt mit dem Erdellipsoid (erdfest nach erdrot.h; Standort aus kiel.bsp). Linien k = -1 .. 1 in Vielfachen des Radius quer zur
 * Bewegung in der Fundamentalebene; je Punkt Hoehe von Stern und Sonne dort.
 * pfad,<nr name>,<utc_mitte>,k,utc,lon,lat,h_stern,h_sonne   (nur Punkte bis max_km vom Standort) */
static void pfad(const Ast *a, int j, SpiceDouble tm, double R, double max_km)
{
    SpiceInt n;
    SpiceDouble rad[3], ort[3], lt;
    bodvrd_c("EARTH", "RADII", 3, &n, rad);
    spkpos_c(ORT, tm, "EARTH_FIXED", "NONE", "EARTH", ort, &lt);   /* kiel.tf: EARTH_FIXED = ITRF93 */
    double fl = (rad[0] - rad[2]) / rad[0];
    char um[40], u[40];
    utc(tm, um);
    for (int ki = -4; ki <= 4; ki++) {
        double k = ki / 4.0;
        for (SpiceDouble t = tm - 600.0; t <= tm + 600.0; t += 2.0) {
            SpiceDouble p[3], p2[3], s[3], m[3], e[3], rot[3][3], pb[3], sb[3], ub[3], x[3], nrm[3], sun[3], ds[3];
            SpiceBoolean ok;
            spkpos_c(a->spk, t, "J2000", "LT", "EARTH", p, &lt);
            spkpos_c(a->spk, t + 1.0, "J2000", "LT", "EARTH", p2, &lt);
            stern(j, t, s);
            vsub_c(p2, p, m);
            double ms = vdot_c(m, s);
            for (int i = 0; i < 3; i++) m[i] -= ms * s[i];
            ucrss_c(s, m, e);                               /* quer zur Bewegung */
            for (int i = 0; i < 3; i++) p[i] += k * R * e[i];
            erde_j2000(t, rot);                         /* erdfest -> J2000 */
            mtxv_c(rot, p, pb);
            mtxv_c(rot, s, sb);
            vminus_c(sb, ub);
            surfpt_c(pb, ub, rad[0], rad[1], rad[2], x, &ok);
            if (failed_c()) { reset_c(); continue; }
            if (!ok) continue;
            if (vdist_c(x, ort) > max_km) continue;
            surfnm_c(rad[0], rad[1], rad[2], x, nrm);
            spkpos_c("SUN", t, "J2000", "LT+S", "EARTH", ds, &lt);
            mtxv_c(rot, ds, sun);
            vsub_c(sun, x, ds);
            double hs = 90.0 - vsep_c(nrm, sb) * dpr_c(), hsun = 90.0 - vsep_c(nrm, ds) * dpr_c();
            double lon, lat, alt;
            recgeo_c(x, rad[0], fl, &lon, &lat, &alt);
            utc(t, u);
            printf("pfad,%d %s,%s,%.2f,%s,%.4f,%.4f,%.1f,%.1f\n", a->nr, a->name, um, k, u, lon * dpr_c(),
                   lat * dpr_c(), hs, hsun);
        }
    }
    pruefe("pfad");
}

static SpiceDouble minimum(const Ast *a, int j, SpiceDouble lo, SpiceDouble hi)
{
    const double g = 0.3819660112501051;
    double d;
    SpiceDouble x1 = lo + g * (hi - lo), x2 = hi - g * (hi - lo);
    double f1 = sep(a, j, x1, &d), f2 = sep(a, j, x2, &d);
    while (hi - lo > 0.02) {
        if (f1 < f2) { hi = x2; x2 = x1; f2 = f1; x1 = lo + g * (hi - lo); f1 = sep(a, j, x1, &d); }
        else         { lo = x1; x1 = x2; f1 = f2; x2 = hi - g * (hi - lo); f2 = sep(a, j, x2, &d); }
    }
    return 0.5 * (lo + hi);
}

static void lese_ast(const char *ordner)
{
    char p[512], z[512];
    snprintf(p, sizeof p, "%s/asteroids.csv", ordner);
    FILE *f = fopen(p, "r");
    if (!f) { perror(p); exit(1); }
    fgets(z, sizeof z, f);
    while (fgets(z, sizeof z, f) && NA < 1024) {
        Ast *a = &A[NA];
        char H[16] = "", G[16] = "", D[16] = "";
        if (sscanf(z, "%d,%47[^,],%15[^,],%63[^,],%15[^,],%15[^,],%15[^,\r\n]", &a->nr, a->name, a->spk, a->datei,
                   H, G, D) < 4) continue;
        a->H = atof(H); a->G = G[0] ? atof(G) : 0.15; a->D = atof(D);
        snprintf(p, sizeof p, "%s/%s", ordner, a->datei);
        furnsh_c(p);
        pruefe(p);
        NA++;
    }
    fclose(f);
}

static void lese_sterne(const char *pfad)
{
    FILE *f = fopen(pfad, "r");
    if (!f) { perror(pfad); exit(1); }
    char z[512];
    int cap = 4096;
    ST = malloc(cap * sizeof(Stern));
    fgets(z, sizeof z, f);
    while (fgets(z, sizeof z, f)) {
        if (NS == cap) { cap *= 2; ST = realloc(ST, cap * sizeof(Stern)); }
        Stern *s = &ST[NS];
        double ra, de, pa, pd;
        if (sscanf(z, "%d,%23[^,],%lf,%lf,%lf,%lf,%lf", &s->nr, s->id, &ra, &de, &pa, &pd, &s->v) < 7) continue;
        ra *= rpd_c(); de *= rpd_c();
        double mas = rpd_c() / 3.6e6;
        radrec_c(1.0, ra, de, s->u0);
        double e[3] = {-sin(ra), cos(ra), 0}, n[3] = {-sin(de) * cos(ra), -sin(de) * sin(ra), cos(de)};
        for (int i = 0; i < 3; i++) s->du[i] = pa * mas * e[i] + pd * mas * n[i];
        NS++;
    }
    fclose(f);
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    if (argc < 6) {
        fprintf(stderr, "Aufruf: asteroids <MK> <JAHR> <STANDORT> <ORDNER> bahn|<STERNE.csv> [abstand_km] [teil/teile]\n");
        return 1;
    }
    snprintf(ORT, sizeof ORT, "%s", argv[3]);
    snprintf(TOPO, sizeof TOPO, "%s_TOPO", ORT);
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");
    lese_ast(argv[4]);
    int jahr = atoi(argv[2]);
    char s[64], u[40];
    SpiceDouble t0, t1;
    snprintf(s, sizeof s, "%d-01-01T12:00:00", jahr); str2et_c(s, &t0);
    snprintf(s, sizeof s, "%d-01-01T12:00:00", jahr + 1); str2et_c(s, &t1);

    if (!strcmp(argv[5], "bahn")) {
        printf("ereignis,nr,datum,ra_h,dec\n");
        for (int i = 0; i < NA; i++)
            for (SpiceDouble t = t0 - 86400.0; t <= t1 + 86400.0; t += 86400.0) {
                SpiceDouble p[3], lt, r, ra, de;
                spkpos_c(A[i].spk, t, "J2000", "LT", "EARTH", p, &lt);
                recrad_c(p, &r, &ra, &de);
                et2utc_c(t, "ISOC", 0, 32, s);
                printf("bahn,%d,%.10s,%.6f,%.5f\n", A[i].nr, s, ra * dpr_c() / 15, de * dpr_c());
            }
        pruefe("bahn");
        return 0;
    }

    lese_sterne(argv[5]);
    double grenze_km = argc > 6 ? atof(argv[6]) : 300.0;
    /* optional Teil k/n: nur jeder n-te Kleinplanet ab k (CSPICE ist nicht threadsicher, daher parallele Prozesse) */
    int teil = 0, teile = 1;
    if (argc > 7 && sscanf(argv[7], "%d/%d", &teil, &teile) != 2) { teil = 0; teile = 1; }
    if (teile < 1 || teil < 0 || teil >= teile) { teil = 0; teile = 1; }
    fprintf(stderr, "%d Kleinplaneten, %d Sterne, Teil %d/%d\n", NA, NS, teil, teile);
    if (teil == 0) printf("ereignis,objekt,utc,w1,w2,w3,w4,w5,w6,w7,w8,w9,w10\n");

    /* Sichtbarkeit: je Nacht beste Hoehe bei Sonne <= -12 Grad */
    for (int i = 0; i < NA; i++) {
        if (i % teile != teil) continue;
        for (SpiceDouble d = t0; d < t1 - 3600.0; d += 86400.0) {   /* Rundung: nicht in den 01.01. Folgejahr */
            double hb = -90; SpiceDouble tb = 0;
            for (SpiceDouble t = d; t < d + 86400.0; t += 1200.0) {
                if (hoehe("SUN", t) > -12) continue;
                double uu[3];
                topo(&A[i], t, uu);
                double h = hoehe_vec(uu, t);
                if (h > hb) { hb = h; tb = t; }
            }
            if (hb < 10) continue;
            double r, dd, el;
            double m = helligkeit(&A[i], tb, &r, &dd, &el);
            if (m > 11.0) continue;
            SpiceDouble uu[3], rr, ra, de;
            topo(&A[i], tb, uu);
            recrad_c(uu, &rr, &ra, &de);
            utc(tb, u);
            et2utc_c(d, "ISOC", 0, 32, s);
            printf("sicht,%d %s,%.10s,%.2f,%.3f,%.3f,%.1f,%.1f,%s,%.5f,%.4f\n", A[i].nr, A[i].name, s, m, r, dd, el,
                   hb, u, ra * dpr_c() / 15, de * dpr_c());
        }
        pruefe("sicht");
    }

    /* Bedeckungen: je Kleinplanet nur seine Sterne (Spalte nr), Raster 10 min, lokale Minima verfeinern */
    for (int i = 0; i < NA; i++) {
        if (i % teile != teil) continue;
        const Ast *a = &A[i];
        int *idx = malloc(NS * sizeof(int)), n = 0;
        for (int j = 0; j < NS; j++) if (ST[j].nr == a->nr) idx[n++] = j;
        if (!n) { free(idx); continue; }
        double *d0 = malloc(n * sizeof(double)), *d1 = malloc(n * sizeof(double));
        for (int k = 0; k < n; k++) d0[k] = d1[k] = 1e9;
        const double schritt = 600.0;
        for (SpiceDouble t = t0 - schritt; t <= t1 + schritt; t += schritt) {
            double uu[3];
            double dist = topo(a, t, uu);
            double rad_ok = (a->D / 2 + grenze_km) / dist;           /* Winkel, unter dem noch ein Ereignis zaehlt */
            for (int k = 0; k < n; k++) {
                double sv[3];
                stern(idx[k], t, sv);
                double dd = vsep_c(uu, sv);
                if (d1[k] <= d0[k] && d1[k] < dd && d1[k] < rad_ok + 3e-4 && t - schritt >= t0 && t - schritt < t1) {
                    SpiceDouble tm = minimum(a, idx[k], t - 2 * schritt, t);
                    double dk;
                    double sm = sep(a, idx[k], tm, &dk);
                    double quer = sm * dk, R = a->D / 2;
                    if (quer < R + grenze_km) {
                        /* Schattengeschwindigkeit relativ zum Stern (km/s in der Entfernung des Kleinplaneten) */
                        double ua[3], ub[3], sa[3], dd2;
                        topo(a, tm - 30, ua); topo(a, tm + 30, ub);
                        stern(idx[k], tm, sa);
                        (void)dd2;
                        double v = vsep_c(ua, ub) * dk / 60.0;
                        double dauer = quer < R ? 2 * sqrt(R * R - quer * quer) / v : 0;
                        double r_ae, d_ae, el;
                        double m = helligkeit(a, tm, &r_ae, &d_ae, &el);
                        double vs = ST[idx[k]].v;
                        double ges = -2.5 * log10(pow(10, -0.4 * vs) + pow(10, -0.4 * m));
                        utc(tm, u);
                        printf("bed,%d %s,%s,%s,%.2f,%.2f,%.0f,%.0f,%.1f,%.1f,%.1f,%.2f,%.2f\n", a->nr, a->name, u,
                               ST[idx[k]].id, vs, m, quer, R, dauer, hoehe_vec(sa, tm), hoehe("SUN", tm), m - ges,
                               v);
                        pfad(a, idx[k], tm, R, 1500.0);
                    }
                }
                d0[k] = d1[k];
                d1[k] = dd;
            }
        }
        pruefe(a->name);
        free(idx); free(d0); free(d1);
    }
    return 0;
}
