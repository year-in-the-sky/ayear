"""Einmalig: AACGM-v2-Breite auf 1-Grad-Raster (110 km Hoehe, Epoche 2027-01-01) fuer polarlicht.py"""
import datetime as dt
import sys
import numpy as np
import aacgmv2

t = dt.datetime(2027, 1, 1)
lats = np.arange(-90, 91, 1.0)
lons = np.arange(-180, 180, 1.0)
la, lo = np.meshgrid(lats, lons, indexing="ij")
mlat, mlon, _ = aacgmv2.convert_latlon_arr(la.ravel(), lo.ravel(), 110.0, t, method_code="G2A")
mlat = np.asarray(mlat).reshape(la.shape)
mlon = np.asarray(mlon).reshape(la.shape)
print("aacgmv2", aacgmv2.__version__, "NaN:", int(np.isnan(mlat).sum()))
for n, a, b in (("Kiel", 54.3333, 10.1803), ("Reykjavik", 64.1355, -21.8954), ("Calgary", 51.0447, -114.0719),
                ("Tromso", 69.65, 18.96), ("Fairbanks", 64.84, -147.72), ("Madrid", 40.4, -3.7)):
    r = aacgmv2.convert_latlon(a, b, 110.0, t, "G2A")
    print(n, [round(float(x), 2) for x in r])
np.savez_compressed(sys.argv[1], mlat=np.nan_to_num(np.round(mlat * 100), nan=0).astype(np.int16),
                    mlon=np.nan_to_num(np.round(mlon * 100), nan=0).astype(np.int16),
                    info=np.array(f"AACGM-v2 {aacgmv2.__version__}, 110 km, {t:%Y-%m-%d}, lat -90..90, lon -180..179, 0.01 Grad"))
