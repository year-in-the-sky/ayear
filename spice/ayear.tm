KPL/MK

   Metakernel fuer das Projekt ayear
   =================================

   Vorlage; PATH_VALUES auf die eigene Ablage setzen. Laden mit
   furnsh_c("C:/Users/<BENUTZER>/rechner/ayear/spice/kernels/ayear.tm").
   PATH_VALUES ist absolut, weil SPICE relative Pfade gegen das
   Arbeitsverzeichnis des Programms aufloest, nicht gegen diese Datei.

   Kernel                       Inhalt                                    Quelle (NAIF generic_kernels)
   ---------------------------  ----------------------------------------  -----------------------------
   lsk/naif0012.tls             Schaltsekunden (UTC <-> TDB)              lsk/
   pck/pck00011.tpc             Rotation, Radien (IAU-Modelle)            pck/
   pck/gm_de440.tpc             GM-Werte passend zu DE440/DE442           pck/
   pck/earth_latest_high_prec   hochgenaue Erdorientierung (ITRF93)       pck/  (wird regelmaessig erneuert)
   spk/de442.bsp                Planetenephemeride DE442, 1550-2650       spk/planets/  MD5 446656322267e7b819a26cb08a0d8718
   fk/orte.tf                   Beobachtungsorte: Rahmen <KUERZEL>_TOPO,  erzeugt von build/spice/orte_kernel.py aus data/orte.json
                                EARTH_FIXED = ITRF93; +X Nord, +Y West, +Z Zenit
   spk/orte.bsp                 Ortsvektoren (WGS84, Typ 8, 1600-2600)   ebenso (orte_spk.c); neuer Ort: orte.json ergaenzen,
                                                                          orte_kernel.py (oder run_ort.sh) aufrufen

   pck/earth_1962_..._combined  Erdorientierung 1962-2126 (ITRF93), nach Aug. 2026 Vorhersage
                                mit konstantem TAI-UT1R; davor geladen, earth_latest_high_prec
                                hat Vorrang, wo es Daten hat

   orte.tf setzt EARTH_FIXED = ITRF93 (seit 6.12.2026; vorher IAU_EARTH in kiel.tf, das kostete
   ~0.09 Grad in der Laenge bzw. 5 Bogenminuten in RA, rund 21 s bei Auf-/Untergaengen).
   Pruefung: tools/web/pruef_itrf.py gegen das himmel-Modul, Abweichung <= 2 Bogensekunden.

\begindata

   PATH_VALUES  = ( 'C:/Users/<BENUTZER>/rechner/ayear/spice/kernels' )
   PATH_SYMBOLS = ( 'K' )

   KERNELS_TO_LOAD = ( '$K/lsk/naif0012.tls'
                       '$K/pck/pck00011.tpc'
                       '$K/pck/gm_de440.tpc'
                       '$K/pck/earth_1962_260806_2126_combined.bpc'
                       '$K/pck/earth_latest_high_prec.bpc'
                       '$K/spk/de442.bsp'
                       '$K/fk/orte.tf'
                       '$K/spk/orte.bsp'                   )

\begintext
