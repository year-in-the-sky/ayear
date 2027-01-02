import sys,os,re,io,urllib.request as u
from concurrent.futures import ThreadPoolExecutor
hier=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(hier,'lib'))
import h5py,numpy as np
B='https://noaa-goes18.s3.amazonaws.com/'
def hol(x):
    for k in range(4):
        try: return u.urlopen(x,timeout=40).read()
        except Exception as e: f=e
    raise f
keys=[]
for h in ('07','08','09'):
    x=hol(B+'?list-type=2&prefix=GLM-L2-LCFA/2027/001/'+h+'/').decode()
    keys+=re.findall('<Key>([^<]+)</Key>',x)
keys=[k for k in keys if '2027001'+'0756'<=re.search('_s(\\d{11})',k)[1]<='2027001'+'0956']
def eins(k):
    f=h5py.File(io.BytesIO(hol(B+k)),'r')
    def g(n):
        v=f[n];x=v[()];a=v.attrs
        if '_Unsigned' in a and x.dtype.kind=='i': x=x.view(x.dtype.str.replace('i','u'))
        return x*(float(np.ravel(a['scale_factor'])[0]) if 'scale_factor' in a else 1)+(float(np.ravel(a['add_offset'])[0]) if 'add_offset' in a else 0)
    la,lo=g('group_lat'),g('group_lon'); d=np.hypot(la-31.32,(lo+159.4)*np.cos(np.radians(31.32)))
    return re.search('_s(\\d{13})',k)[1],len(la),int((d<1).sum()),int((d<3).sum()),int((d<5).sum()),int((d<10).sum()),float(d.min()) if len(d) else None
with ThreadPoolExecutor(12) as p: r=sorted(p.map(eins,keys))
print('Dateien',len(r),r[0][0],r[-1][0],'Gruppen gesamt',sum(x[1] for x in r))
for i,n in ((2,'<1'),(3,'<3'),(4,'<5'),(5,'<10')):
    t=[(x[0],x[i]) for x in r if x[i]]; print(n,'Grad: Dateien mit Signal',len(t),t[:12])
