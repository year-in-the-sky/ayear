/*
 * eclipse.c - Sonnen- und Mondfinsternisse eines Jahres (NAIF CSPICE), global und am Standort.
 *
 * Aufruf:  eclipse <metakernel> <jahr> [standort=KIELSTW]
 *
 * Geometrie (Kegelmodell, scheinbare Positionen LT+S von der Erde bzw. vom Standort):
 *   Mond:  Winkel theta zwischen Mond und Gegensonne; Halbschatten f1 = 1.02 (pi_M + pi_S + s_S),
 *          Kernschatten f2 = 1.02 (pi_M + pi_S - s_S) (Chauvenet-Vergroesserung durch die Atmosphaere)
 *   Sonne: gamma = Abstand Erdmittelpunkt von der Schattenachse Sonne->Mond in Erdradien;
 *          irgendwo sichtbar, wenn gamma < 1 + r_Halbschatten/R_E; zentral, wenn die Achse die Erde trifft.
 *          Groesse wie NASA/Espenak (bedeckter Anteil des Sonnendurchmessers, zentral Durchmesserverhaeltnis);
 *          Kern-/Gegenschatten, 2./3. Kontakt und zentrale Groesse mit k = 0,2722810 (NASA), sonst Mondradius IAU.
 *          Groesste Finsternis: zentral am Achsenpunkt, partiell am achsennaechsten Punkt der Erdoberflaeche.
 *   Ausgabe "ort,GROESSTE" und "skontakt,GROESSTE,...": Kontakte am Ort der groessten Finsternis.
 *
 * Ausgabe (CSV), Zeiten UTC, Winkel Grad:
 *   pruef,neumond|vollmond,utc,wert                        jede Syzygie: gamma bzw. Umbra-Groesse
 *   mofi,<penumbral|partiell|total>,utc_max,umbra_mag,penumbra_mag
 *   kontakt,<P1|U1|U2|U3|U4|P4|MAX>,utc,mond_hoehe_standort,mond_azimut
 *   bahn,,utc,x,y,f1,f2,s_mond,ra,dec  Mond relativ zur Schattenmitte (x Ost, y Nord, Grad);
 *                                  ra [h], dec [Grad] der Schattenmitte (Gegensonne, J2000, geozentrisch)
 *   sofi,<partiell|ringfoermig|hybrid|total>,utc_max,gamma,umbra_km (in der Ebene durch den Erdmittelpunkt)
 *   zentral,,utc,lon,lat            Schnittpunkt Schattenachse/Erdellipsoid (geodaetisch, EARTH_FIXED = ITRF93 laut kiel.tf)
 *   lokal,,utc,groesse,bedeckung,sonne_hoehe,sonne_az,dx,dy,r_sonne,r_mond
 *                                  Standort: dx/dy Mond relativ Sonne (dx = Azimut-Richtung, Grad)
 */
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "SpiceUsr.h"

#define MAXWIN 4000
static SpiceDouble RE, RP, RM, RS;
/* Mondradius fuer Kern- und Gegenschatten wie bei NASA/Espenak (k = 0,2722810 statt 0,2725076: mittlerer
   Radius ohne Gebirge am Rand), Breite und Grenzen der Zentralzone */
static SpiceDouble RMK;
static const char *ORT;
static char TOPO[64];
/* Aufteilung des Sonnenfinsternis-Rasters auf Prozesse: dieser Prozess rechnet die Breitenreihen r mit
   r % RTN == RT; Teile RT > 0 geben nur ihre Rasterzeilen aus */
static int RT = 0, RTN = 1;

static void pruefe(const char *wo)
{
    if (failed_c()) {
        SpiceChar msg[1841];
        getmsg_c("LONG", sizeof msg, msg);
        fprintf(stderr, "SPICE-Fehler (%s): %s\n", wo, msg);
        exit(1);
    }
}
static void utc(SpiceDouble et, SpiceChar *s) { et2utc_c(et, "ISOC", 0, 40, s); }
static void pos(const char *z, SpiceDouble et, const char *rahmen, const char *von, SpiceDouble p[3])
{
    SpiceDouble lt;
    spkpos_c(z, et, rahmen, "LT+S", von, p, &lt);
    pruefe(z);
}

/* ---------- Mondfinsternis ---------- */
typedef struct { SpiceDouble theta, f1, f2, sm; } Mondgeo;
static Mondgeo mondgeo(SpiceDouble et)
{
    SpiceDouble m[3], s[3], gs[3];
    Mondgeo g;
    pos("MOON", et, "J2000", "EARTH", m);
    pos("SUN", et, "J2000", "EARTH", s);
    vminus_c(s, gs);
    SpiceDouble dm = vnorm_c(m), ds = vnorm_c(s);
    SpiceDouble pim = asin(RE / dm), pis = asin(RE / ds), ss = asin(RS / ds);
    g.theta = vsep_c(m, gs);
    g.f1 = 1.02 * (pim + pis + ss);
    g.f2 = 1.02 * (pim + pis - ss);
    g.sm = asin(RM / dm);
    return g;
}
static double th(SpiceDouble et) { return mondgeo(et).theta; }

/* Sonnenachse */
static double gamma_(SpiceDouble et, double *umbra_km, double *pen_km)
{
    SpiceDouble m[3], s[3], a[3], mm[3], d[3], tmp[3];
    pos("MOON", et, "J2000", "EARTH", m);
    pos("SUN", et, "J2000", "EARTH", s);
    vsub_c(m, s, a);
    SpiceDouble sm = vnorm_c(a);
    vhat_c(a, a);
    vminus_c(m, mm);                    /* Mond -> Erdmittelpunkt */
    SpiceDouble z = vdot_c(mm, a);      /* Abstand entlang der Achse */
    vscl_c(z, a, tmp);
    vsub_c(mm, tmp, d);
    if (umbra_km) *umbra_km = RM - z * (RS - RM) / sm;
    if (pen_km)   *pen_km   = RM + z * (RS + RM) / sm;
    return vnorm_c(d) / RE;
}
static double ga(SpiceDouble et) { return gamma_(et, NULL, NULL); }
/* Vorzeichen von gamma wie bei NASA/Besselschen Elementen: + wenn die Schattenachse noerdlich am Erdmittelpunkt
   vorbeigeht (Lage der Achse relativ zum Erdmittelpunkt, Nordrichtung = J2000-Pol, genau genug fuers Vorzeichen) */
static double gamma_vz(SpiceDouble et)
{
    SpiceDouble m[3], s[3], a[3], tmp[3], d[3];
    pos("MOON", et, "J2000", "EARTH", m);
    pos("SUN", et, "J2000", "EARTH", s);
    vsub_c(m, s, a);
    vhat_c(a, a);
    vscl_c(vdot_c(m, a), a, tmp);       /* Fusspunkt der Achse (durch den Mond) naechst dem Erdmittelpunkt */
    vsub_c(m, tmp, d);                  /* Achse relativ zum Erdmittelpunkt */
    return d[2] >= 0 ? 1.0 : -1.0;
}

static SpiceDouble minimum(double (*f)(SpiceDouble), SpiceDouble a, SpiceDouble b)
{
    const double g = 0.6180339887498949;
    SpiceDouble c = b - g * (b - a), d = a + g * (b - a);
    while (b - a > 0.5) {
        if (f(c) < f(d)) b = d; else a = c;
        c = b - g * (b - a);
        d = a + g * (b - a);
    }
    return 0.5 * (a + b);
}

/* Nullstelle von theta - grenze zwischen t_in (innen, <0) und t_aus */
static SpiceDouble kontaktzeit(SpiceDouble t_in, SpiceDouble t_aus, int art)
{
    for (int i = 0; i < 60; i++) {
        SpiceDouble t = 0.5 * (t_in + t_aus);
        Mondgeo g = mondgeo(t);
        double gr = art == 0 ? g.f1 + g.sm : art == 1 ? g.f2 + g.sm : g.f2 - g.sm;
        if (g.theta < gr) t_in = t; else t_aus = t;
        if (fabs(t_aus - t_in) < 0.5) break;
    }
    return 0.5 * (t_in + t_aus);
}

static void mond_hor(SpiceDouble et, const char *z, double *h, double *az)
{
    SpiceDouble p[3], r, lon, lat;
    pos(z, et, TOPO, ORT, p);
    reclat_c(p, &r, &lon, &lat);
    *h = lat * dpr_c();
    *az = fmod(720.0 - lon * dpr_c(), 360.0);   /* Topo: +X Nord, +Y West -> Azimut N ueber O */
}

static void kontakt(const char *name, SpiceDouble et)
{
    SpiceChar s[40];
    double h, az;
    mond_hor(et, "MOON", &h, &az);
    utc(et, s);
    printf("kontakt,%s,%s,%.2f,%.2f\n", name, s, h, az);
}

static void mondfinsternis(SpiceDouble tv)
{
    SpiceChar s[40];
    if (RT > 0) return;                 /* Rasterteile gibt es nur bei Sonnenfinsternissen */
    SpiceDouble tm = minimum(th, tv - 43200.0, tv + 43200.0);
    Mondgeo g = mondgeo(tm);
    double umag = (g.f2 + g.sm - g.theta) / (2 * g.sm);
    double pmag = (g.f1 + g.sm - g.theta) / (2 * g.sm);
    utc(tm, s);
    printf("pruef,vollmond,%s,%.4f\n", s, umag);
    if (pmag <= 0) return;
    const char *typ = umag >= 1 ? "total" : umag > 0 ? "partiell" : "penumbral";
    printf("mofi,%s,%s,%.4f,%.4f\n", typ, s, umag, pmag);
    const char *nam[3][2] = {{"P1", "P4"}, {"U1", "U4"}, {"U2", "U3"}};
    double lim[3] = {g.f1 + g.sm, g.f2 + g.sm, g.f2 - g.sm};
    for (int k = 0; k < 3; k++) {
        if (g.theta >= lim[k]) continue;
        kontakt(nam[k][0], kontaktzeit(tm, tm - 6 * 3600.0, k));
        kontakt(nam[k][1], kontaktzeit(tm, tm + 6 * 3600.0, k));
    }
    kontakt("MAX", tm);
    /* Bahn relativ zur Schattenmitte */
    SpiceDouble t0 = kontaktzeit(tm, tm - 6 * 3600.0, 0) - 1800.0, t1 = 2 * tm - t0;
    for (SpiceDouble t = t0; t <= t1; t += 300.0) {
        SpiceDouble m[3], sn[3], u[3], e[3], n[3], np[3] = {0, 0, 1}, mh[3];
        pos("MOON", t, "J2000", "EARTH", m);
        pos("SUN", t, "J2000", "EARTH", sn);
        vminus_c(sn, u); vhat_c(u, u);
        ucrss_c(np, u, e);
        ucrss_c(u, e, n);
        vhat_c(m, mh);
        Mondgeo q = mondgeo(t);
        utc(t, s);
        SpiceDouble rr, ra, de;                  /* Schattenmitte (Gegensonne), J2000 */
        recrad_c(u, &rr, &ra, &de);
        printf("bahn,,%s,%.5f,%.5f,%.5f,%.5f,%.5f,%.6f,%.5f\n", s, asin(vdot_c(mh, e)) * dpr_c(),
               asin(vdot_c(mh, n)) * dpr_c(), q.f1 * dpr_c(), q.f2 * dpr_c(), q.sm * dpr_c(),
               ra * dpr_c() / 15.0, de * dpr_c());
    }
}

/* ---------- Sonnenfinsternis ---------- */
static int achse_erde(SpiceDouble et, double *lon, double *lat)
{
    SpiceDouble m[3], s[3], a[3], pt[3], alt;
    SpiceBoolean found;
    pos("MOON", et, "EARTH_FIXED", "EARTH", m);
    pos("SUN", et, "EARTH_FIXED", "EARTH", s);
    vsub_c(m, s, a);
    surfpt_c(m, a, RE, RE, RP, pt, &found);
    pruefe("surfpt");
    if (!found) return 0;
    recgeo_c(pt, RE, (RE - RP) / RE, lon, lat, &alt);
    *lon *= dpr_c();
    *lat *= dpr_c();
    return 1;
}

/* Punkt der Erdoberflaeche, der der Schattenachse am naechsten liegt (Richtung Erdmittelpunkt -> Lotfusspunkt
   auf der Achse); fuer partielle Finsternisse der Ort der groessten Finsternis */
static int naechster_punkt(SpiceDouble et, double *lon, double *lat)
{
    SpiceDouble m[3], s[3], a[3], f[3], tmp[3], o[3] = {0, 0, 0}, pt[3], alt;
    SpiceBoolean found;
    pos("MOON", et, "EARTH_FIXED", "EARTH", m);
    pos("SUN", et, "EARTH_FIXED", "EARTH", s);
    vsub_c(m, s, a);
    vhat_c(a, a);
    vscl_c(-vdot_c(m, a), a, tmp);
    vadd_c(m, tmp, f);                  /* Lotfusspunkt des Erdmittelpunkts auf der Achse */
    if (vnorm_c(f) == 0) return 0;
    surfpt_c(o, f, RE, RE, RP, pt, &found);
    pruefe("surfpt naechster");
    if (!found) return 0;
    recgeo_c(pt, RE, (RE - RP) / RE, lon, lat, &alt);
    *lon *= dpr_c();
    *lat *= dpr_c();
    return 1;
}

static double ueberlapp(double r1, double r2, double d)
{   /* Flaeche Schnitt zweier Kreise / Flaeche Kreis 1 */
    if (d >= r1 + r2) return 0;
    if (d <= fabs(r2 - r1)) return r2 >= r1 ? 1.0 : (r2 * r2) / (r1 * r1);
    double a = r1 * r1 * acos((d * d + r1 * r1 - r2 * r2) / (2 * d * r1));
    double b = r2 * r2 * acos((d * d + r2 * r2 - r1 * r1) / (2 * d * r2));
    double c = 0.5 * sqrt((-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2));
    return (a + b - c) / (pi_c() * r1 * r1);
}

/* ---------- beliebiger Ort auf der Erde (geodaetisch, Hoehe 0) ---------- */
typedef struct { SpiceDouble v[3], up[3], nord[3], ost[3]; } Ort;

static void ort_geo(double lon_deg, double lat_deg, Ort *o)
{
    double lo = lon_deg * rpd_c(), la = lat_deg * rpd_c();
    georec_c(lo, la, 0.0, RE, (RE - RP) / RE, o->v);
    o->up[0] = cos(la) * cos(lo);   o->up[1] = cos(la) * sin(lo);   o->up[2] = sin(la);
    o->nord[0] = -sin(la) * cos(lo); o->nord[1] = -sin(la) * sin(lo); o->nord[2] = cos(la);
    o->ost[0] = -sin(lo);           o->ost[1] = cos(lo);            o->ost[2] = 0.0;
}

typedef struct { double mag, bed, d, rs, rm, rmk, h, az, hm, azm; } Lokal;

/* Groesse einer Sonnenfinsternis wie bei NASA/Espenak: Anteil des Sonnendurchmessers, den der Mond bedeckt;
   im Kern- bzw. Gegenschatten (zentral) das Verhaeltnis der scheinbaren Durchmesser Mond/Sonne; dort mit dem
   kleineren Mondradius rmk (RMK, wie NASA fuer Zentralzone, 2. und 3. Kontakt) */
static double groesse(double rs, double rm, double rmk, double d)
{
    if (d >= rs + rm) return 0.0;
    if (d <= fabs(rs - rmk)) return rmk / rs;
    return (rs + rm - d) / (2 * rs);
}

static Lokal lokal_geo(SpiceDouble et, const Ort *o)
{
    SpiceDouble st[6], sm[6], lt;
    Lokal L;
    spkcpo_c("SUN", et, "EARTH_FIXED", "OBSERVER", "LT+S", o->v, "EARTH", "EARTH_FIXED", st, &lt);
    spkcpo_c("MOON", et, "EARTH_FIXED", "OBSERVER", "LT+S", o->v, "EARTH", "EARTH_FIXED", sm, &lt);
    pruefe("spkcpo");
    L.rs = asin(RS / vnorm_c(st));
    L.rm = asin(RM / vnorm_c(sm));
    L.rmk = asin(RMK / vnorm_c(sm));
    L.d = vsep_c(st, sm);
    L.mag = groesse(L.rs, L.rm, L.rmk, L.d);
    L.bed = L.d <= fabs(L.rs - L.rmk) ? ueberlapp(L.rs, L.rmk, L.d) : ueberlapp(L.rs, L.rm, L.d);
    L.h = 90.0 - vsep_c(o->up, st) * dpr_c();
    L.az = fmod(atan2(vdot_c(st, o->ost), vdot_c(st, o->nord)) * dpr_c() + 360.0, 360.0);
    L.hm = 90.0 - vsep_c(o->up, sm) * dpr_c();
    L.azm = fmod(atan2(vdot_c(sm, o->ost), vdot_c(sm, o->nord)) * dpr_c() + 360.0, 360.0);
    return L;
}

/* Kontaktzeit: Nullstelle von d - grenze(rs, rm) zwischen t_in (innen) und t_aus; art 0 = aussen, 1 = innen */
static SpiceDouble skontakt(const Ort *o, SpiceDouble t_in, SpiceDouble t_aus, int art)
{
    for (int i = 0; i < 60 && fabs(t_aus - t_in) > 0.2; i++) {
        SpiceDouble t = 0.5 * (t_in + t_aus);
        Lokal L = lokal_geo(t, o);
        double gr = art == 0 ? L.rs + L.rm : fabs(L.rs - L.rmk);
        if (L.d < gr) t_in = t; else t_aus = t;
    }
    return 0.5 * (t_in + t_aus);
}

static void kontakt_aus(const char *ort, const char *name, SpiceDouble et, const Ort *o)
{
    SpiceChar s[40];
    Lokal L = lokal_geo(et, o);
    utc(et, s);
    printf("skontakt,%s,%s,%s,%.2f,%.2f,%.4f,%.4f\n", ort, s, name, L.h, L.az, L.mag, L.bed);
}

/* Kontakte C1..C4 und Maximum an einem Ort, Suche im Fenster [t0, t1] */
static void ort_kontakte(const char *name, double lon, double lat, SpiceDouble t0, SpiceDouble t1)
{
    Ort o;
    ort_geo(lon, lat, &o);
    printf("ort,%s,,%.4f,%.4f\n", name, lon, lat);
    SpiceDouble best = t0;
    double dmin = 1e9;
    for (SpiceDouble t = t0; t <= t1; t += 60.0) {
        Lokal L = lokal_geo(t, &o);
        if (L.d - L.rs - L.rm < dmin) { dmin = L.d - L.rs - L.rm; best = t; }
    }
    if (dmin >= 0) return;
    /* Maximum: kleinster Abstand (Goldener Schnitt) */
    {
        const double g = 0.6180339887498949;
        SpiceDouble a = best - 60.0, b = best + 60.0, c = b - g * (b - a), d = a + g * (b - a);
        while (b - a > 0.2) {
            if (lokal_geo(c, &o).d < lokal_geo(d, &o).d) b = d; else a = c;
            c = b - g * (b - a); d = a + g * (b - a);
        }
        best = 0.5 * (a + b);
    }
    Lokal M = lokal_geo(best, &o);
    kontakt_aus(name, "C1", skontakt(&o, best, best - 4 * 3600.0, 0), &o);
    if (M.d < fabs(M.rs - M.rmk)) kontakt_aus(name, "C2", skontakt(&o, best, best - 600.0, 1), &o);
    kontakt_aus(name, "MAX", best, &o);
    if (M.d < fabs(M.rs - M.rmk)) kontakt_aus(name, "C3", skontakt(&o, best, best + 600.0, 1), &o);
    kontakt_aus(name, "C4", skontakt(&o, best, best + 4 * 3600.0, 0), &o);
}

/* Umriss des Kern- bzw. Gegenschattens auf dem Ellipsoid (Erzeugende des Kegels, alle 10 Grad) */
static void kernschatten(SpiceDouble et)
{
    SpiceDouble m[3], s[3], a[3], z[3] = {0, 0, 1}, p1[3], p2[3], u[3], ps[3], pm[3], dir[3], pt[3], alt;
    SpiceBoolean found;
    SpiceChar st[40];
    pos("MOON", et, "EARTH_FIXED", "EARTH", m);
    pos("SUN", et, "EARTH_FIXED", "EARTH", s);
    vsub_c(m, s, a);
    vhat_c(a, a);
    ucrss_c(a, z, p1);
    ucrss_c(a, p1, p2);
    utc(et, st);
    for (int k = 0; k < 36; k++) {
        double ph = k * 10.0 * rpd_c();
        for (int i = 0; i < 3; i++) u[i] = cos(ph) * p1[i] + sin(ph) * p2[i];
        for (int i = 0; i < 3; i++) { ps[i] = s[i] + RS * u[i]; pm[i] = m[i] + RMK * u[i]; dir[i] = pm[i] - ps[i]; }
        surfpt_c(pm, dir, RE, RE, RP, pt, &found);
        pruefe("surfpt kern");
        if (!found) continue;
        double lon, lat;
        recgeo_c(pt, RE, (RE - RP) / RE, &lon, &lat, &alt);
        printf("kern,,%s,%d,%.4f,%.4f\n", st, k * 10, lon * dpr_c(), lat * dpr_c());
    }
}

/* globales Fenster, in dem der Halbschatten die Erde trifft */
static int halbschatten_trifft(SpiceDouble t)
{
    double u, p;
    return gamma_(t, &u, &p) < 1.0 + p / RE;
}
static SpiceDouble halbschatten_grenze(SpiceDouble t_in, SpiceDouble t_aus)
{
    for (int i = 0; i < 60 && fabs(t_aus - t_in) > 1.0; i++) {
        SpiceDouble t = 0.5 * (t_in + t_aus);
        if (halbschatten_trifft(t)) t_in = t; else t_aus = t;
    }
    return 0.5 * (t_in + t_aus);
}

/* Raster: groesste Finsternis (nur Sonne ueber dem Horizont) und deren Zeit, Schritt RASTER Grad */
#define RASTER 1.0
static double randf(SpiceDouble t, Ort *o)
{
    Lokal L = lokal_geo(t, o);
    double m = (L.rs + L.rm - L.d) / (2 * L.rs);
    return m < L.h / 10.0 ? m : L.h / 10.0;
}

/* Maximum der Randfunktion um rt (+-300 s) mit dem Goldenen Schnitt auf 1 s genau: ohne diese Verfeinerung
   zeichnet die 5-min-Abtastung kleine Wellen in die Grenzlinie */
static double randmax(SpiceDouble rt, Ort *o)
{
    const double g = 0.3819660112501051;
    SpiceDouble a = rt - 300.0, b = rt + 300.0, x1 = a + g * (b - a), x2 = b - g * (b - a);
    double f1 = randf(x1, o), f2 = randf(x2, o);
    while (b - a > 1.0) {
        if (f1 > f2) { b = x2; x2 = x1; f2 = f1; x1 = a + g * (b - a); f1 = randf(x1, o); }
        else         { a = x1; x1 = x2; f1 = f2; x2 = b - g * (b - a); f2 = randf(x2, o); }
    }
    return f1 > f2 ? f1 : f2;
}

static void raster(SpiceDouble p1, SpiceDouble p4)
{
    SpiceChar s[40];
    int reihe = 0;
    for (double lat = -88.0; lat <= 88.0; lat += RASTER)
        if (reihe++ % RTN == RT)
        for (double lon = -180.0; lon < 180.0; lon += RASTER) {
            Ort o;
            ort_geo(lon, lat, &o);
            /* rand: stetige Randfunktion fuer die Grenze des Sichtbarkeitsgebiets,
               max ueber t von min(Groesse ohne Abschneiden, Sonnenhoehe/10 Grad); > 0 genau dann, wenn die
               Finsternis dort bei Sonne ueber dem Horizont zu sehen ist. Ohne Sprung an der Auf-/Untergangsgrenze. */
            double best = 0, bt = 0, rand = -1e9;
            SpiceDouble rt = p1;
            for (SpiceDouble t = p1 - 1800.0; t <= p4 + 1800.0; t += 300.0) {
                Lokal L = lokal_geo(t, &o);
                double m = (L.rs + L.rm - L.d) / (2 * L.rs);
                double f = m < L.h / 10.0 ? m : L.h / 10.0;
                if (f > rand) { rand = f; rt = t; }
                if (L.h > 0 && L.mag > best) { best = L.mag; bt = t; }
            }
            /* nur nahe der Grenze lohnt die Verfeinerung (sonst aendert sie die Linie nicht) */
            if (fabs(rand) < 0.15) {
                double r2 = randmax(rt, &o);
                if (r2 > rand) rand = r2;
            }
            if (best <= 0) { printf("raster,,,%.1f,%.1f,0,0,,%.4f\n", lon, lat, rand); continue; }
            /* verfeinern +-5 min, Sonne weiter ueber dem Horizont */
            for (SpiceDouble t = bt - 300.0; t <= bt + 300.0; t += 20.0) {
                Lokal L = lokal_geo(t, &o);
                if (L.h > 0 && L.mag > best) { best = L.mag; bt = t; }
            }
            Lokal L = lokal_geo(bt, &o);
            utc(bt, s);
            printf("raster,,%s,%.1f,%.1f,%.4f,%.4f,%.2f,%.4f\n", s, lon, lat, best, L.bed, L.h, rand);
        }
}

static void sonnenfinsternis(SpiceDouble tn)
{
    SpiceChar s[40];
    double ukm, pkm, lon, lat;
    SpiceDouble tm = minimum(ga, tn - 43200.0, tn + 43200.0);
    double g = gamma_(tm, &ukm, &pkm);
    if (RT > 0) {                       /* nur ein Teil des Rasters */
        if (g >= 1.0 + pkm / RE) return;
        raster(halbschatten_grenze(tm, tm - 5 * 3600.0), halbschatten_grenze(tm, tm + 5 * 3600.0));
        return;
    }
    utc(tm, s);
    printf("pruef,neumond,%s,%.4f\n", s, g);
    if (g >= 1.0 + pkm / RE) return;
    int zentral = achse_erde(tm, &lon, &lat);
    /* ukm gilt in der Ebene durch den Erdmittelpunkt (dort ringfoermig = Enden der Zone ringfoermig).
       Hybrid, wenn der Mond am Achsenpunkt auf der Oberflaeche zur groessten Finsternis die Sonne ganz verdeckt. */
    const char *typ = "partiell";
    if (zentral) {
        typ = ukm > 0 ? "total" : "ringfoermig";
        if (ukm <= 0) {
            Ort oa;
            ort_geo(lon, lat, &oa);
            Lokal La = lokal_geo(tm, &oa);
            if (La.rmk >= La.rs) typ = "hybrid";
        }
    }
    printf("sofi,%s,%s,%.4f,%.1f\n", typ, s, g * gamma_vz(tm), ukm);
    if (zentral) {
        for (SpiceDouble t = tm - 4 * 3600.0; t <= tm + 4 * 3600.0; t += 60.0)
            if (achse_erde(t, &lon, &lat)) {
                utc(t, s);
                printf("zentral,,%s,%.4f,%.4f\n", s, lon, lat);
                kernschatten(t);
            }
    }
    /* globale Kontakte des Halbschattens, Raster, Orte */
    SpiceDouble p1 = halbschatten_grenze(tm, tm - 5 * 3600.0), p4 = halbschatten_grenze(tm, tm + 5 * 3600.0);
    utc(p1, s); printf("global,P1,%s\n", s);
    utc(p4, s); printf("global,P4,%s\n", s);
    raster(p1, p4);
    {   /* Standort ueber seine Lage im Ellipsoid */
        SpiceDouble p[3], lo, la, al;
        pos(ORT, tm, "EARTH_FIXED", "EARTH", p);
        recgeo_c(p, RE, (RE - RP) / RE, &lo, &la, &al);
        ort_kontakte(ORT, lo * dpr_c(), la * dpr_c(), p1, p4);
    }
    if (zentral) {
        achse_erde(tm, &lon, &lat);
        ort_kontakte("GROESSTE", lon, lat, p1, p4);
    } else if (naechster_punkt(tm, &lon, &lat)) {
        /* partiell: groesste Finsternis am Ort der Erdoberflaeche, der der Schattenachse am naechsten liegt
           (wie NASA/Espenak; dort steht die Sonne im Horizont) */
        ort_kontakte("GROESSTE", lon, lat, p1, p4);
    }
    /* Standort */
    for (SpiceDouble t = tm - 5 * 3600.0; t <= tm + 5 * 3600.0; t += 60.0) {
        SpiceDouble m[3], sn[3];
        pos("MOON", t, "J2000", ORT, m);
        pos("SUN", t, "J2000", ORT, sn);
        double rs = asin(RS / vnorm_c(sn)), rm = asin(RM / vnorm_c(m)), d = vsep_c(m, sn), rk = asin(RMK / vnorm_c(m));
        if (d >= rs + rm) continue;
        double hs, azs, hm, azm;
        mond_hor(t, "SUN", &hs, &azs);
        mond_hor(t, "MOON", &hm, &azm);
        double daz = fmod(azm - azs + 540.0, 360.0) - 180.0;
        utc(t, s);
        printf("lokal,,%s,%.4f,%.4f,%.2f,%.2f,%.5f,%.5f,%.5f,%.5f\n", s, groesse(rs, rm, rk, d),
               d <= fabs(rs - rk) ? ueberlapp(rs, rk, d) : ueberlapp(rs, rm, d), hs, azs,
               daz * cos(hs * rpd_c()), hm - hs, rs * dpr_c(), rm * dpr_c());
    }
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    SPICEDOUBLE_CELL(cnfine, 2);
    SPICEDOUBLE_CELL(res, MAXWIN);
    SpiceDouble et0, et1, a, b, r[3];
    SpiceInt dim, i, n;
    SpiceChar zeit[64];

    if (argc < 3) { fprintf(stderr, "Aufruf: eclipse <metakernel> <jahr> [standort=KIELSTW]\n"); return 2; }
    ORT = argc > 3 ? argv[3] : "KIELSTW";
    snprintf(TOPO, sizeof TOPO, "%s_TOPO", ORT);
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");
    bodvrd_c("EARTH", "RADII", 3, &dim, r); RE = r[0]; RP = r[2];
    bodvrd_c("MOON", "RADII", 3, &dim, r);  RM = r[0];
    RMK = 0.2722810 * RE;
    bodvrd_c("SUN", "RADII", 3, &dim, r);   RS = r[0];
    pruefe("bodvrd");

    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", atoi(argv[2]));
    str2et_c(zeit, &et0);
    snprintf(zeit, sizeof zeit, "%d-01-01 00:00 UTC", atoi(argv[2]) + 1);
    str2et_c(zeit, &et1);
    pruefe("str2et");
    wninsd_c(et0, et1, &cnfine);

    /* optional 4. Argument (fuer parallele Prozesse, CSPICE ist nicht threadsicher):
       "anzahl"  je Kandidat (Neu- und Vollmond) eine Zeile "j s" (Sonnenfinsternis, Raster teilbar) oder "j -";
       "j"       nur Kandidat j;  "j/r/n"  nur Kandidat j, Rasterteil r von n (Teile r > 0 nur Rasterzeilen).
       Kopfzeile nur bei j = 0, r = 0. */
    int nur = -1, zaehlen = 0, j = 0;
    if (argc > 4) {
        if (!strcmp(argv[4], "anzahl")) zaehlen = 1;
        else if (sscanf(argv[4], "%d/%d/%d", &nur, &RT, &RTN) < 3) { RT = 0; RTN = 1; }
        if (RTN < 1 || RT < 0 || RT >= RTN) { fprintf(stderr, "Rasterteil ungueltig: %s\n", argv[4]); return 2; }
    }
    if (!zaehlen && nur <= 0 && RT == 0) printf("ereignis,art,utc,w1,w2,w3,w4,w5,w6,w7,w8,w9,w10\n");
    for (int k = 0; k < 2; k++) {
        gfsep_c("MOON", "POINT", " ", "SUN", "POINT", " ", "LT+S", "EARTH",
                k == 0 ? "LOCMIN" : "LOCMAX", 0.0, 0.0, 5 * 86400.0, MAXWIN, &cnfine, &res);
        pruefe("gfsep");
        n = wncard_c(&res);
        for (i = 0; i < n; i++, j++) {
            if (zaehlen) {
                wnfetd_c(&res, i, &a, &b);
                double ukm = 0, pkm = 0, g = 9.0;
                if (k == 0) g = gamma_(minimum(ga, a - 43200.0, a + 43200.0), &ukm, &pkm);
                printf("%d %s\n", j, k == 0 && g < 1.0 + pkm / RE ? "s" : "-");
                continue;
            }
            if (nur >= 0 && j != nur) continue;
            wnfetd_c(&res, i, &a, &b);
            if (k == 0) sonnenfinsternis(a); else mondfinsternis(a);
        }
    }
    return 0;
}
