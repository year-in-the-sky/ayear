/*
 * occult.c - Bedeckungen und enge Begegnungen eines Jahres, von einem Standort aus (CSPICE)
 *
 * Aufruf: occult <METAKERNEL> <JAHR> <STANDORT> <STERNE.csv> [k0-k1] [teil/teile]
 *   k0-k1: nur diese Koerper (0 Mond, 1 Merkur ... 8 Pluto); teil/teile: nur jeder teile-te Stern ab teil.
 *   Beides fuer parallele Prozesse (run_occult.sh), CSPICE ist nicht threadsicher.
 *   STERNE.csv aus stars_prepare.py: hip,ra,dec,pmra,pmdec,v,name (ICRS, Epoche J1991.25)
 *
 * Koerper: Mond und die Planeten bis Pluto (DE442; Mars bis Pluto als Baryzentren, Abweichung vom
 * Planetenzentrum < 0,1"). Objekte: Sterne der Liste und die Planeten untereinander.
 * Abstaende topozentrisch, astrometrisch (Lichtlaufzeit, ohne Aberration): die Aberration verschiebt Koerper und
 * Stern gleich, die Katalogsterne werden nur mit der Eigenbewegung auf das Datum gebracht.
 * Hoehen ueber dem Horizont scheinbar (LT+S) im Rahmen <STANDORT>_TOPO, ohne Refraktion.
 *
 * Suche: fuer jeden Koerper ein Zeitraster (Mond 10 min, Planeten 1 h); je Objekt wird ein lokales Minimum des
 * Abstands erkannt (vorletzter Wert kleiner als seine Nachbarn), mit dem Goldenen Schnitt verfeinert und bei
 * Bedeckung werden Ein- und Austritt per Bisektion auf 0,1 s bestimmt.
 *
 * Ausgabe (CSV, Kopf ereignis,art,utc,w1..w14):
 *   bed,<KOERPER>,utc_mitte,objekt,v,utc_ein,utc_aus,h_ein,h_aus,sonne_ein,sonne_aus,rand_ein,rand_aus,pa_ein,pa_aus,beleuchtung
 *       Bedeckung; rand = hell/dunkel (nur Mond), pa = Positionswinkel am Koerperrand (N ueber O), beleuchtung Mond 0..1
 *   nah,<KOERPER>,utc_min,objekt,v,abstand_grad,h_koerper,sonne_h,beleuchtung,utc_sicht,abstand_sicht,h_sicht,sonne_sicht
 *       enge Begegnung; *_sicht = bester beobachtbarer Zeitpunkt nahe dem Minimum (leer, wenn keiner) (Mond-Stern bis 3 mag: < 1,5 Grad; Mond-Planet < 3 Grad; Planet-Stern bis 3,5 mag: < 1 Grad;
 *       Planet-Planet < 2 Grad); ohne Bedeckung
 *   welt,<PLANET>,utc_geo_min,objekt,v,abstand_geo_",radius_",parallaxe_",h_koerper,sonne_h,randabstand_standort_"
 *       Planetenbedeckung, die irgendwo auf der Erde zu sehen ist, am Standort aber nicht (jede Sternhelligkeit der Liste)
 * Der Standort ist im Rahmen EARTH_FIXED = ITRF93 angebracht (kiel.tf, Erd-BPC bis 2126).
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
#include "erdrot.h"                 /* Erdorientierung fuer die Bodenkarten (tools/eclipse) */

typedef struct { int hip; double u0[3], du[3], v; char name[64]; } Stern;

static const char *KNAME[] = {"MOND", "MERKUR", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUN", "PLUTO"};
static const char *KSPICE[] = {"MOON", "MERCURY", "VENUS", "4", "5", "6", "7", "8", "9"};
static const double KRAD[] = {1737.4, 2439.7, 6051.8, 3389.5, 71492.0, 60268.0, 25559.0, 24764.0, 1188.3};
#define NK 9

static char ORT[64], TOPO[72];
static Stern *ST;
static int NS;
#define MOND_VMAX 8.5                   /* Mondbedeckungen nur bis zu dieser Helligkeit (Planeten: ganze Liste) */

static void pruefe(const char *wo)
{
    if (failed_c()) {
        char m[1841];
        getmsg_c("LONG", sizeof m, m);
        fprintf(stderr, "SPICE-Fehler in %s: %s\n", wo, m);
        exit(2);
    }
}

static void utc(SpiceDouble et, char *s) { et2utc_c(et, "ISOC", 1, 32, s); }

/* astrometrische topozentrische Richtung (Einheitsvektor) und Entfernung eines Koerpers */
static double koerper(int k, SpiceDouble et, double u[3])
{
    SpiceDouble p[3], lt;
    spkpos_c(KSPICE[k], et, "J2000", "LT", ORT, p, &lt);
    double d = vnorm_c(p);
    vscl_c(1.0 / d, p, u);
    return d;
}

/* Stern zum Datum (Eigenbewegung linear in Richtung) */
static void stern(int j, SpiceDouble et, double u[3])
{
    double jahre = et / (365.25 * 86400.0) + 8.75;          /* seit J1991.25 */
    for (int i = 0; i < 3; i++) u[i] = ST[j].u0[i] + jahre * ST[j].du[i];
    vhat_c(u, u);
}

/* Objekt o: 0..NS-1 Sterne, NS.. Planeten (NS + k) */
static void objekt(int o, SpiceDouble et, double u[3], double *rad)
{
    if (o < NS) { stern(o, et, u); *rad = 0; return; }
    double d = koerper(o - NS, et, u);
    *rad = asin(KRAD[o - NS] / d);
}

static const char *oname(int o)
{
    return o < NS ? ST[o].name : KNAME[o - NS];
}

/* Abstand der Raender (<0: Bedeckung), und Mittelpunktsabstand */
static double abstand(int k, int o, SpiceDouble et, double *mitte, double *rk)
{
    double a[3], b[3], ro;
    double d = koerper(k, et, a);
    objekt(o, et, b, &ro);
    *rk = asin(KRAD[k] / d);
    *mitte = vsep_c(a, b);
    return *mitte - *rk - ro;
}

static double mitte_(int k, int o, SpiceDouble et)
{
    double m, r;
    abstand(k, o, et, &m, &r);
    return m;
}

static SpiceDouble minimum(int k, int o, SpiceDouble a, SpiceDouble b)
{
    const double g = 0.3819660112501051;
    SpiceDouble x1 = a + g * (b - a), x2 = b - g * (b - a);
    double f1 = mitte_(k, o, x1), f2 = mitte_(k, o, x2);
    while (b - a > 0.05) {
        if (f1 < f2) { b = x2; x2 = x1; f2 = f1; x1 = a + g * (b - a); f1 = mitte_(k, o, x1); }
        else         { a = x1; x1 = x2; f1 = f2; x2 = b - g * (b - a); f2 = mitte_(k, o, x2); }
    }
    return 0.5 * (a + b);
}

/* Kontakt: Nullstelle des Randabstands zwischen t_innen (Bedeckung) und t_aussen (frei) */
static SpiceDouble kontakt(int k, int o, SpiceDouble ti, SpiceDouble ta)
{
    double m, r;
    for (int n = 0; n < 80 && fabs(ta - ti) > 0.05; n++) {
        SpiceDouble t = 0.5 * (ti + ta);
        if (abstand(k, o, t, &m, &r) < 0) ti = t; else ta = t;
    }
    return 0.5 * (ti + ta);
}

static double hoehe(const char *z, SpiceDouble et)
{
    SpiceDouble p[3], lt, r, lon, lat;
    spkpos_c(z, et, TOPO, "LT+S", ORT, p, &lt);
    reclat_c(p, &r, &lon, &lat);
    return lat * dpr_c();
}

/* Positionswinkel von b, gesehen von a (N ueber O), Grad */
static double pa(const double a[3], const double b[3])
{
    double ra, da, rb, db, r;
    recrad_c(a, &r, &ra, &da);
    recrad_c(b, &r, &rb, &db);
    double x = sin(rb - ra) * cos(db);
    double y = cos(da) * sin(db) - sin(da) * cos(db) * cos(rb - ra);
    double w = atan2(x, y) * dpr_c();
    return w < 0 ? w + 360 : w;
}

/* Mondbeleuchtung 0..1 */
static double beleuchtung(SpiceDouble et)
{
    SpiceDouble m[3], s[3], ms[3], me[3], lt;
    spkpos_c("MOON", et, "J2000", "LT+S", "EARTH", m, &lt);
    spkpos_c("SUN", et, "J2000", "LT+S", "EARTH", s, &lt);
    vsub_c(s, m, ms);
    vminus_c(m, me);
    return 0.5 * (1 + cos(vsep_c(ms, me)));
}

static void kontakt_daten(int k, int o, SpiceDouble t, double *h, double *hs, double *w, const char **rand)
{
    double a[3], b[3], s[3], rr;
    koerper(k, t, a);
    objekt(o, t, b, &rr);
    *h = hoehe(KSPICE[k], t);
    *hs = hoehe("SUN", t);
    *w = pa(a, b);
    *rand = "";
    if (k == 0) {
        SpiceDouble p[3], lt;
        spkpos_c("SUN", t, "J2000", "LT", ORT, p, &lt);
        vhat_c(p, s);
        /* Der beleuchtete Rand ist immer der Halbkreis zur Sonne (dw < 90). Auf der anderen Seite liegt
           zwischen Rand und Terminator ein unbeleuchteter Streifen der Breite 2 (1 - k) |cos dw| Mondradien
           (k Beleuchtung). Ist er schmaler als 5 % des Radius (~ 45"), verschwindet der Stern praktisch am
           hellen Terminator (fast Vollmond): dann "hell". */
        double ws = pa(a, s), dw = fabs(fmod(*w - ws + 540.0, 360.0) - 180.0);
        double streifen = 2.0 * (1.0 - beleuchtung(t)) * fabs(cos(dw * rpd_c()));
        *rand = (dw < 90 || streifen < 0.05) ? "hell" : "dunkel";
    }
}

/* geozentrischer Mittelpunktsabstand Koerper k - Objekt o (Rad); *rk Winkelradius, *par Horizontalparallaxe */
static double geo(int k, int o, SpiceDouble et, double *rk, double *par)
{
    SpiceDouble p[3], q[3], lt;
    spkpos_c(KSPICE[k], et, "J2000", "LT", "EARTH", p, &lt);
    double d = vnorm_c(p);
    *rk = asin(KRAD[k] / d);
    *par = asin(6378.137 / d);
    if (o < NS) stern(o, et, q);
    else spkpos_c(KSPICE[o - NS], et, "J2000", "LT", "EARTH", q, &lt);
    return vsep_c(p, q);
}

/* ---- Bodenkarte einer Planetenbedeckung: wo auf der Erde ist der Stern bedeckt? ----
   Erdorientierung aus erdrot.h (IAU 1976/1980, ~10-40 m), Erdellipsoid WGS84, Hoehe 0. */
typedef struct { double v[3], up[3]; } Punkt;

static void punkt(double lon, double lat, Punkt *q)
{
    double lo = lon * rpd_c(), la = lat * rpd_c();
    georec_c(lo, la, 0.0, 6378.137, 1.0 / 298.257223563, q->v);
    q->up[0] = cos(la) * cos(lo); q->up[1] = cos(la) * sin(lo); q->up[2] = sin(la);
}

/* Randabstand (Rad, <0 bedeckt) am Ort q; optional Hoehe des Koerpers und der Sonne (Grad) */
static double rand_q(int k, int o, SpiceDouble et, const Punkt *q, double *hk, double *hs)
{
    SpiceDouble m[3][3], p[3], up[3], a[6], b[6], lt;
    erde_j2000(et, m);
    mxv_c(m, q->v, p);
    spkcpo_c(KSPICE[k], et, "J2000", "OBSERVER", "LT", p, "EARTH", "J2000", a, &lt);
    double rk = asin(KRAD[k] / vnorm_c(a)), ro = 0;
    if (o < NS) stern(o, et, b);
    else { spkcpo_c(KSPICE[o - NS], et, "J2000", "OBSERVER", "LT", p, "EARTH", "J2000", b, &lt);
           ro = asin(KRAD[o - NS] / vnorm_c(b)); }
    if (hk) {
        SpiceDouble s[6];
        mxv_c(m, q->up, up);
        *hk = 90.0 - vsep_c(up, a) * dpr_c();
        spkcpo_c("SUN", et, "J2000", "OBSERVER", "LT+S", p, "EARTH", "J2000", s, &lt);
        *hs = 90.0 - vsep_c(up, s) * dpr_c();
    }
    return vsep_c(a, b) - rk - ro;
}

/* je Gitterpunkt kleinster Randabstand in tg +- 2 h (Goldener Schnitt auf 0,02 s); Punkte bis 600" ausserhalb als
   pk,<KOERPER>,<utc_ereignis>,<objekt>,<g|f>,lon,lat,utc_mitte,h_koerper,h_sonne,randabstand_bogensekunden
   g = Welt 2 Grad, f = Umgebung des Standorts 0,2 Grad (FEIN, siehe fein_ausschnitt) */
static double FEIN[4] = {2.0, 20.0, 49.5, 59.0};   /* feines Gitter: lon0, lon1, lat0, lat1 (Grad) */

/* Ausschnitt des feinen Gitters um den Standort: Laenge +-9 Grad, Breite +-4,75 Grad, Ecken auf 0,2 Grad gerundet.
   Lage aus AYEAR_ORT_LON/AYEAR_ORT_LAT (dieselben Werte wie occult_karten.py), sonst geodaetisch (WGS84) aus SPICE.
   Innerhalb 0,5 Grad um Kiel bleibt der bisherige Ausschnitt lon 2..20, lat 49,5..59 (gleiche Regel in occult_karten.py). */
static void fein_ausschnitt(SpiceDouble et)
{
    double lon, lat;
    const char *elo = getenv("AYEAR_ORT_LON"), *ela = getenv("AYEAR_ORT_LAT");
    if (elo && *elo && ela && *ela) {
        lon = strtod(elo, NULL);
        lat = strtod(ela, NULL);
    } else {
        SpiceDouble p[3], lt, glo, gla, gh;
        spkpos_c(ORT, et, "EARTH_FIXED", "NONE", "EARTH", p, &lt);
        pruefe("Standort");
        recgeo_c(p, 6378.137, 1.0 / 298.257223563, &glo, &gla, &gh);
        lon = glo * dpr_c();
        lat = gla * dpr_c();
    }
    if (fabs(lon - 10.1803) <= 0.5 && fabs(lat - 54.3333) <= 0.5) return;
    FEIN[0] = floor((lon - 9.0) / 0.2 + 0.5) * 0.2;
    FEIN[1] = FEIN[0] + 18.0;
    FEIN[2] = floor((lat - 4.75) / 0.2 + 0.5) * 0.2;
    FEIN[3] = FEIN[2] + 9.5;
    if (FEIN[2] < -88.0) FEIN[2] = -88.0;
    if (FEIN[3] > 88.0) FEIN[3] = 88.0;
}

static void bodenkarte(int k, int o, SpiceDouble tg, const char *schluessel)
{
    const double g = 0.3819660112501051;
    for (int fein = 0; fein < 2; fein++) {
        double w = fein ? 0.2 : 2.0, lo0 = fein ? FEIN[0] : -180.0, lo1 = fein ? FEIN[1] : 178.0;
        double la0 = fein ? FEIN[2] : -88.0, la1 = fein ? FEIN[3] : 88.0;
        for (double la = la0; la <= la1 + 1e-9; la += w)
            for (double lo = lo0; lo <= lo1 + 1e-9; lo += w) {
                Punkt q;
                punkt(lo, la, &q);
                SpiceDouble a = tg - 7200.0, b = tg + 7200.0, x1 = a + g * (b - a), x2 = b - g * (b - a);
                double f1 = rand_q(k, o, x1, &q, NULL, NULL), f2 = rand_q(k, o, x2, &q, NULL, NULL);
                while (b - a > 0.02) {   /* fein, sonst Stufen in den Isochronen langsamer Ereignisse */
                    if (f1 < f2) { b = x2; x2 = x1; f2 = f1; x1 = a + g * (b - a); f1 = rand_q(k, o, x1, &q, NULL, NULL); }
                    else         { a = x1; x1 = x2; f1 = f2; x2 = b - g * (b - a); f2 = rand_q(k, o, x2, &q, NULL, NULL); }
                }
                SpiceDouble tm = 0.5 * (a + b);
                double hk, hs;
                /* alle Punkte mit Randabstand (Bogensekunden, < 0 = bedeckt), damit die Zonenraender als
                   glatte Konturlinien interpoliert werden koennen; weit ausserhalb liegende Punkte entfallen */
                double rq = rand_q(k, o, tm, &q, &hk, &hs) * dpr_c() * 3600.0;
                if (rq > 600.0) continue;
                char u[40];
                et2utc_c(tm, "ISOC", 2, 40, u);
                printf("pk,%s,%s,%s,%c,%.2f,%.2f,%s,%.1f,%.1f,%.2f\n", KNAME[k], schluessel, oname(o), fein ? 'f' : 'g',
                       lo, la, u, hk, hs, rq);
            }
        pruefe("bodenkarte");
    }
}

/* Planet bedeckt ein Objekt irgendwo auf der Erde (geozentrischer Abstand < Radius + Parallaxe), aber nicht in
   <STANDORT>: Zeile welt,<KOERPER>,utc_geo_min,objekt,v,abstand_geo_",radius_",parallaxe_",h_koerper,sonne_h,
   abstand_topo_" (Randabstand am Standort). So geht keine Planetenbedeckung verloren, die nur anderswo zu sehen ist. */
static void welt(int k, int o, SpiceDouble tmin)
{
    const double g = 0.3819660112501051;
    SpiceDouble a = tmin - 6 * 3600.0, b = tmin + 6 * 3600.0, x1 = a + g * (b - a), x2 = b - g * (b - a);
    double rk, par, f1 = geo(k, o, x1, &rk, &par), f2 = geo(k, o, x2, &rk, &par);
    while (b - a > 0.5) {
        if (f1 < f2) { b = x2; x2 = x1; f2 = f1; x1 = a + g * (b - a); f1 = geo(k, o, x1, &rk, &par); }
        else         { a = x1; x1 = x2; f1 = f2; x2 = b - g * (b - a); f2 = geo(k, o, x2, &rk, &par); }
    }
    SpiceDouble tg = 0.5 * (a + b);
    double dg = geo(k, o, tg, &rk, &par), ro = 0;
    if (o >= NS) { double u[3]; objekt(o, tg, u, &ro); }
    if (dg > rk + ro + par) return;
    double m, r;
    double rand_ab = abstand(k, o, tmin, &m, &r);
    char s[40];
    utc(tg, s);
    char vtxt[16] = "";
    if (o < NS) snprintf(vtxt, sizeof vtxt, "%.2f", ST[o].v);
    const double as = dpr_c() * 3600.0;
    printf("welt,%s,%s,%s,%s,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n", KNAME[k], s, oname(o), vtxt, dg * as, (rk + ro) * as,
           par * as, hoehe(KSPICE[k], tg), hoehe("SUN", tg), rand_ab * as);
    bodenkarte(k, o, tg, s);
}

static void ereignis(int k, int o, SpiceDouble tmin, double schritt)
{
    double m, rk;
    double rand_ab = abstand(k, o, tmin, &m, &rk);
    char s[40], s1[40], s2[40];
    utc(tmin, s);
    const char *name = oname(o);
    char vtxt[16] = "";
    if (o < NS) snprintf(vtxt, sizeof vtxt, "%.2f", ST[o].v);
    double bel = k == 0 ? beleuchtung(tmin) : -1;
    char btxt[16] = "";
    if (bel >= 0) snprintf(btxt, sizeof btxt, "%.3f", bel);
#ifdef WELTTEST
    if (k > 0 && rand_ab < 0) welt(k, o, tmin);               /* Test: muss bei jeder Bedeckung am Standort anschlagen */
#endif
    if (rand_ab < 0) {
        /* Bedeckung: Kontakte suchen (Klammer schrittweise aufweiten) */
        SpiceDouble ta = tmin, tb = tmin, mm, rr;
        do { ta -= schritt; } while (abstand(k, o, ta, &mm, &rr) < 0 && tmin - ta < 40 * 86400.0);
        do { tb += schritt; } while (abstand(k, o, tb, &mm, &rr) < 0 && tb - tmin < 40 * 86400.0);
        SpiceDouble t1 = kontakt(k, o, tmin, ta), t2 = kontakt(k, o, tmin, tb);
        double h1, h2, hs1, hs2, w1, w2;
        const char *r1, *r2;
        kontakt_daten(k, o, t1, &h1, &hs1, &w1, &r1);
        kontakt_daten(k, o, t2, &h2, &hs2, &w2, &r2);
        utc(t1, s1);
        utc(t2, s2);
        printf("bed,%s,%s,%s,%s,%s,%s,%.2f,%.2f,%.2f,%.2f,%s,%s,%.1f,%.1f,%s\n", KNAME[k], s, name, vtxt, s1, s2,
               h1, h2, hs1, hs2, r1, r2, w1, w2, btxt);
        if (k > 0) bodenkarte(k, o, tmin, s);                  /* Planet: Zone auf der Erde fuer die Karte */
        return;
    }
    if (k > 0) welt(k, o, tmin);                              /* Planet: anderswo auf der Erde? */
    double grenze;
    if (k == 0) grenze = o < NS ? (ST[o].v <= 3.0 ? 1.5 : -1) : 3.0;
    else grenze = o < NS ? (ST[o].v <= 3.5 ? 1.0 : -1) : 2.0;
    if (m * dpr_c() > grenze) return;
    /* bester beobachtbarer Zeitpunkt nahe dem Minimum: Koerper >= 5 Grad, Sonne tief genug fuer das
       Objekt (Planeten und Sterne bis 1,5 mag -3 Grad, sonst -6 Grad); kleinster Abstand in diesem Fenster */
    double smax = (o >= NS || ST[o].v <= 1.5) ? -3.0 : -6.0;
    double fenster = k == 0 ? 6 * 3600.0 : 36 * 3600.0, best = 1e9;
    SpiceDouble tb = 0;
    for (SpiceDouble t = tmin - fenster; t <= tmin + fenster; t += 600.0) {
        if (hoehe(KSPICE[k], t) < 5 || hoehe("SUN", t) > smax) continue;
        if (o >= NS && hoehe(KSPICE[o - NS], t) < 5) continue;
        double mm, rr;
        abstand(k, o, t, &mm, &rr);
        if (mm < best) { best = mm; tb = t; }
    }
    char sb[40] = "", ab[16] = "", hb[16] = "", hsb[16] = "";
    if (best < 1e8) {
        utc(tb, sb);
        snprintf(ab, sizeof ab, "%.4f", best * dpr_c());
        snprintf(hb, sizeof hb, "%.2f", hoehe(KSPICE[k], tb));
        snprintf(hsb, sizeof hsb, "%.2f", hoehe("SUN", tb));
    }
    printf("nah,%s,%s,%s,%s,%.4f,%.2f,%.2f,%s,%s,%s,%s,%s\n", KNAME[k], s, name, vtxt, m * dpr_c(),
           hoehe(KSPICE[k], tmin), hoehe("SUN", tmin), btxt, sb, ab, hb, hsb);
}

static int TEIL = 0, TEILE = 1;          /* nur jeder TEILE-te Stern ab TEIL (parallele Prozesse, CSPICE nicht threadsicher) */

static void suche(int k, SpiceDouble t0, SpiceDouble t1, double schritt)
{
    int no = NS + NK;
    double *d0 = malloc(no * sizeof(double)), *d1 = malloc(no * sizeof(double));
    double *last = malloc(no * sizeof(double));
    for (int o = 0; o < no; o++) { d0[o] = d1[o] = 1e9; last[o] = -1e30; }
    double us[NK][3], dpl[NK];
    for (SpiceDouble t = t0 - schritt; t <= t1 + schritt; t += schritt) {
        double a[3];
        double dk = koerper(k, t, a);
        double rk = asin(KRAD[k] / dk);
        for (int p = 0; p < NK; p++) dpl[p] = (p > k) ? asin(KRAD[p] / koerper(p, t, us[p])) : 0;
        for (int o = 0; o < no; o++) {
            double b[3];
            if (o < NS ? o % TEILE != TEIL : TEIL != 0) continue;   /* Planet-Planet nur im Teil 0 */
            if (k == 0 && o < NS && ST[o].v > MOND_VMAX) continue;   /* Mond: schwache Tycho-Sterne nicht */
            if (o < NS) stern(o, t, b);
            else if (o - NS > k) { vequ_c(us[o - NS], b); }
            else continue;
            double d = vsep_c(a, b);
            /* lokales Minimum beim vorigen Schritt? nur pruefen, wenn nah genug */
            /* Vorfilter: Raender + Grenze fuer "nah" + 0,1 Grad (Abtastfehler des Minimums) */
            double gr = o < NS ? (ST[o].v <= (k == 0 ? 3.0 : 3.5) ? (k == 0 ? 1.5 : 1.0) : 0) : (k == 0 ? 3.0 : 2.0);
            if (d1[o] <= d0[o] && d1[o] < d && d1[o] < rk + (o < NS ? 0 : dpl[o - NS]) + (gr + 0.1) * rpd_c()
                && t - schritt >= t0 && t - schritt <= t1 && t - last[o] > 3 * schritt) {
                SpiceDouble tm = minimum(k, o, t - 2 * schritt, t);
                ereignis(k, o, tm, schritt);
                last[o] = t;
            }
            d0[o] = d1[o];
            d1[o] = d;
        }
        pruefe("suche");
    }
    free(d0); free(d1); free(last);
}

static int lese_sterne(const char *pfad)
{
    FILE *f = fopen(pfad, "r");
    if (!f) { perror(pfad); exit(1); }
    char z[512];
    int cap = 1024;
    ST = malloc(cap * sizeof(Stern));
    fgets(z, sizeof z, f);                                    /* Kopf */
    while (fgets(z, sizeof z, f)) {
        if (NS == cap) { cap *= 2; ST = realloc(ST, cap * sizeof(Stern)); }
        Stern *s = &ST[NS];
        double ra, de, pa_, pd;
        char name[64] = "";
        if (sscanf(z, "%d,%lf,%lf,%lf,%lf,%lf,%63[^\n]", &s->hip, &ra, &de, &pa_, &pd, &s->v, name) < 6) continue;
        name[strcspn(name, "\r")] = 0;
        snprintf(s->name, sizeof s->name, "%s", name);
        ra *= rpd_c(); de *= rpd_c();
        double mas = rpd_c() / 3.6e6;
        radrec_c(1.0, ra, de, s->u0);
        /* d(u)/dt aus Eigenbewegung (pmra enthaelt cos(dec)) */
        double e[3] = {-sin(ra), cos(ra), 0};
        double n[3] = {-sin(de) * cos(ra), -sin(de) * sin(ra), cos(de)};
        for (int i = 0; i < 3; i++) s->du[i] = pa_ * mas * e[i] + pd * mas * n[i];
        NS++;
    }
    fclose(f);
    return NS;
}

int main(int argc, char **argv)
{
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);   /* Zeilenende LF wie unter Linux, nicht CRLF (MinGW) */
#endif
    if (argc < 5) {
        fprintf(stderr, "Aufruf: occult <METAKERNEL> <JAHR> <STANDORT> <STERNE.csv> [k0-k1] [teil/teile]\n");
        return 1;
    }
    snprintf(ORT, sizeof ORT, "%s", argv[3]);
    snprintf(TOPO, sizeof TOPO, "%s_TOPO", ORT);
    erract_c("SET", 0, "RETURN");
    errprt_c("SET", 0, "NONE");
    furnsh_c(argv[1]);
    pruefe("furnsh");
    lese_sterne(argv[4]);
    fprintf(stderr, "%d Sterne\n", NS);
    int jahr = atoi(argv[2]);
    char s[64];
    SpiceDouble t0, t1;
    snprintf(s, sizeof s, "%d-01-01T00:00:00", jahr);
    str2et_c(s, &t0);
    snprintf(s, sizeof s, "%d-01-01T00:00:00", jahr + 1);
    str2et_c(s, &t1);
    pruefe("Zeit");
    fein_ausschnitt(t0);
    printf("ereignis,art,utc,w1,w2,w3,w4,w5,w6,w7,w8,w9,w10,w11,w12,w13,w14\n");
    int ka = 0, kb = NK - 1;                 /* optional nur diese Koerper (0 = Mond ... 8 = Pluto) */
    if (argc > 5 && sscanf(argv[5], "%d-%d", &ka, &kb) < 1) { ka = 0; kb = NK - 1; }
    if (argc > 5 && !strchr(argv[5], '-')) kb = ka;
    if (argc > 6 && (sscanf(argv[6], "%d/%d", &TEIL, &TEILE) != 2 || TEILE < 1 || TEIL < 0 || TEIL >= TEILE)) {
        TEIL = 0; TEILE = 1;
    }
    for (int k = ka; k <= kb && k < NK; k++) {
        suche(k, t0, t1, k == 0 ? 600.0 : 3600.0);
        fprintf(stderr, "%s fertig\n", KNAME[k]);
    }
    return 0;
}
