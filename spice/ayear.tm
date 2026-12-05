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
   fk/kiel.tf                   Topozentrische Rahmen <SITE>_TOPO         eigen         , +X Nord, +Y West, +Z Zenit
   spk/kiel.bsp                 Standorte KIELSTW 399800 ... DYNSTW 399804 eigen, mit pinpoint aus kiel.def (genbsp.cmd)
                                (Typ 8, Rahmen EARTH_FIXED, 3000 v.Chr. - 3000)

   Hinweis: kiel.tf setzt EARTH_FIXED = IAU_EARTH. Das kostet ~0.09 Grad
   in geogr. Laenge (~6 km). Genau wird es mit EARTH_FIXED = ITRF93, das
   aber nur im Zeitraum der geladenen Erd-BPC gilt.

\begindata

   PATH_VALUES  = ( 'C:/Users/<BENUTZER>/rechner/ayear/spice/kernels' )
   PATH_SYMBOLS = ( 'K' )

   KERNELS_TO_LOAD = ( '$K/lsk/naif0012.tls'
                       '$K/pck/pck00011.tpc'
                       '$K/pck/gm_de440.tpc'
                       '$K/pck/earth_latest_high_prec.bpc'
                       '$K/spk/de442.bsp'
                       '$K/fk/kiel.tf'
                       '$K/spk/kiel.bsp'                   )

\begintext
