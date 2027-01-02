import json,re,sys,numpy as np
from scipy.optimize import least_squares
from skyfield.api import load,load_file,wgs84
from skyfield.framelib import itrs
ts=load.timescale(builtin=True); k=load_file('de440s.bsp'); S,E,M=k['sun'],k['earth'],k['moon']
GS,GE,GM=1.32712440018e11,398600.4418,4902.8
ob=[]
for z in open('glm/obs.txt'):
    if 'C2027' not in z: continue
    t=float(z[z.index('2027 01')+8:][:9]); q=z[z.index('2027 01')+17:]; a=q[:12].split(); b=q[12:24]
    ob.append((t,15*(int(a[0])+int(a[1])/60+float(a[2])/3600),-(int(b[1:3])+int(b[4:6])/60+float(b[7:12])/3600)))
print(ob)
T0=ts.utc(2027,1,ob[0][0]); ep=T0.tdb
sec=lambda t:(t.tdb-ep)*86400
tb=sec(ts.utc(2027,1,1,8,56,46.1))
H=5.; N0,N1=-int(86400*1/H),int(6900/H)      # Stuetzstellen alle H/2
gs=np.arange(2*N0,2*N1+1); tg=ts.tdb_jd(ep+gs*H/2/86400); sp=(S-E).at(tg).position.km; mp=(M-E).at(tg).position.km
def acc(r,s):
    j=int(round(s/(H/2)))-2*N0; n=np.linalg.norm(r,axis=0); z=r[2]/n
    g=-GE*r/n**3-1.5*1.08263e-3*GE*6378.137**2/n**5*r*np.array([1-5*z*z,1-5*z*z,3-5*z*z])
    for b,m in((sp[:,j][:,None],GS),(mp[:,j][:,None],GM)): D=b-r; g=g+m*(D/np.linalg.norm(D,axis=0)**3-b/np.linalg.norm(b)**3)
    return g
def lauf(y,ende,auf):
    """y (6,m); Zustand an allen Zeiten auf (s) per Hermite; h=+-H"""
    h=H if ende>0 else -H; r,v=y[:3].copy(),y[3:].copy(); t=0.; aus={}
    auf=sorted(auf,key=abs)
    while auf:
        k1=acc(r,t);k2=acc(r+h/2*v,t+h/2);v2=v+h/2*k1;k3=acc(r+h/2*v2,t+h/2);v3=v+h/2*k2;k4=acc(r+h*v3,t+h);v4=v+h*k3
        R=r+h/6*(v+2*v2+2*v3+v4);V=v+h/6*(k1+2*k2+2*k3+k4)
        while auf and abs(auf[0])<=abs(t+h)+1e-9:
            s=(auf[0]-t)/h; aus[auf[0]]=(2*s**3-3*s*s+1)*r+(s**3-2*s*s+s)*h*v+(-2*s**3+3*s*s)*R+(s**3-s*s)*h*V; auf=auf[1:]
        r,v,t=R,V,t+h
    return aus
def station(t,lo,rc,rs):
    p=6378.137*np.array([rc*np.cos(np.radians(lo)),rc*np.sin(np.radians(lo)),rs]); return itrs.rotation_at(t).T@p
ST={'703':(249.26736,.845311,.533211),'I52':(249.21108,.845109,.533609)}
to=[ts.utc(2027,1,x[0]) for x in ob]; so=[sec(t) for t in to]; po=[station(t,*ST['703']) for t in to]
def radec(r,p):
    d=r-p[:,None]; n=np.linalg.norm(d,axis=0); return np.degrees(np.arctan2(d[1],d[0]))%360,np.degrees(np.arcsin(d[2]/n)),n
def blick(y,t,p):
    s=sec(t); a=lauf(y,1,[s])[s]; n=radec(a,p)[2]; s2=s-float(np.median(n))/299792.458
    return radec(lauf(y,1,[max(s2,0)])[max(s2,0)],p)
def geod(p):
    L=np.arctan2(p[1],p[0]); s=np.hypot(p[0],p[1]); f=1/298.257223563; e2=f*(2-f); B=np.arctan2(p[2],s*(1-e2))
    for _ in range(6): N=6378.137/np.sqrt(1-e2*np.sin(B)**2); B=np.arctan2(p[2]+e2*N*np.sin(B),s)
    return np.degrees(B),np.degrees(L),s*np.cos(B)+p[2]*np.sin(B)-6378.137*np.sqrt(1-e2*np.sin(B)**2)
sat=42164.16*np.array([np.cos(np.radians(-137.)),np.sin(np.radians(-137.)),0]); p0=wgs84.latlon(31.325,-159.40,11500).itrs_xyz.km
def ziel(hh):
    u=(sat-p0)/np.linalg.norm(sat-p0); l=0
    while geod(p0+l*u)[2]<hh: l+=.05
    return p0+l*u
Rb=itrs.rotation_at(ts.tdb_jd(ep+tb/86400))
SIG=.4
def res(y,hh):
    alle=[max(s-.3,0) for s in so]; A=lauf(y,1,alle+([tb] if hh else [])); o=[]
    for (t,ra,de),s,p in zip(ob,so,po):
        n=radec(A[max(s-.3,0)],p)[2]; # Lichtzeit fein
        o.append((A[max(s-.3,0)],n,ra,de,p,s))
    R=[]
    for r,n,ra,de,p,s in o:
        v=(A[max(so[-1]-.3,0)]-A[max(so[0]-.3,0)])/(so[-1]-so[0]); r=r+v*((s-n/299792.458)-max(s-.3,0))
        a,d,_=radec(r,p); R+=[(a-ra)*3600*np.cos(np.radians(de))/SIG,(d-de)*3600/SIG]
    if hh: R+=list((Rb@A[tb]-ziel(hh)[:,None])/10.)
    return np.array(R)
def fit(y0,hh,zus=None):
    sk=np.array([50,50,50,.02,.02,.02]); y=y0.copy(); lam=1e-3
    f=lambda Y:np.vstack([res(Y,hh)]+([((Y-y0[:,None])/zus[:,None])] if zus is not None else []))
    c=1e99
    for i in range(60):
        D=np.hstack([y[:,None],y[:,None]+np.diag(sk*1e-2)]); F=f(D); r=F[:,0]; J=(F[:,1:]-r[:,None])/1e-2
        while True:
            d=np.linalg.solve(J.T@J+lam*np.diag(np.diag(J.T@J)+1e-12),-J.T@r); q=f((y+sk*d)[:,None])[:,0]
            if q@q<r@r or lam>1e8: break
            lam*=5
        if lam>1e8: break
        y=y+sk*d; lam=max(lam/8,1e-12)
        if abs(r@r-q@q)<1e-9: break
    return y,r,np.linalg.pinv(J.T@J)*np.outer(sk,sk)
# Startwert: Scout-Bahnen im geozentrischen Zustand bei ep
d=json.load(open('glm/scout.json'))['orbits']; A=np.array([[float(x) for x in r] for r in d['data']]); c=lambda n:A[:,d['fields'].index(n)]
AU=149597870.7; e,q=c('ec'),c('qr')*AU; a=q/(1-e); Ma=np.sqrt(GS/a**3)*(ep-c('tp'))*86400; Ea=Ma.copy()
for _ in range(50): Ea-=(Ea-e*np.sin(Ea)-Ma)/(1-e*np.cos(Ea))
Ed=np.sqrt(GS/a**3)/(1-e*np.cos(Ea)); X=a*(np.cos(Ea)-e),a*np.sqrt(1-e*e)*np.sin(Ea),-a*np.sin(Ea)*Ed,a*np.sqrt(1-e*e)*np.cos(Ea)*Ed
O,w,i=[np.radians(c(n)) for n in('om','w','inc')]
P=np.array([np.cos(O)*np.cos(w)-np.sin(O)*np.sin(w)*np.cos(i),np.sin(O)*np.cos(w)+np.cos(O)*np.sin(w)*np.cos(i),np.sin(w)*np.sin(i)])
Q=np.array([-np.cos(O)*np.sin(w)-np.sin(O)*np.cos(w)*np.cos(i),-np.sin(O)*np.sin(w)+np.cos(O)*np.cos(w)*np.cos(i),np.cos(w)*np.sin(i)])
o_=np.radians(84381.448/3600); R=np.array([[1,0,0],[0,np.cos(o_),-np.sin(o_)],[0,np.sin(o_),np.cos(o_)]]); es=(E-S).at(T0)
Y=np.vstack([R@(P*X[0]+Q*X[1])-es.position.km[:,None],R@(P*X[2]+Q*X[3])-es.velocity.km_per_s[:,None]])
r=res(Y,None); rms=np.sqrt((r**2).mean(0))*SIG; print('Scout-Bahnen gegen Messungen, RMS Bogensek.: Median %.2f, min %.2f'%(np.median(rms),rms.min()))
rf=res(Y,30); best=int(np.argmin((rf**2).sum(0)))
def zeige(n,y,hh):
    r=res(y[:,None],hh)[:,0]; print(f'\n{n}: Messungen RMS {np.sqrt((r[:8]**2).mean())*SIG:.2f}" Reste {np.round(r[:8]*SIG,2)}'+(f' Blitz-Rest km {np.round(r[8:]*10,1)}' if hh else ''))
    g=np.arange(5400,6900,1.); A=lauf(y[:,None],1,list(g)); G=[geod(itrs.rotation_at(ts.tdb_jd(ep+t/86400))@A[t][:,0]) for t in g]; h=np.array([x[2] for x in G])
    for z in(100,30):
        if (h<z).any():
            j=int(np.argmax(h<z)); vv=(itrs.rotation_at(ts.tdb_jd(ep+g[j]/86400))@A[g[j]][:,0]-itrs.rotation_at(ts.tdb_jd(ep+g[j-1]/86400))@A[g[j-1]][:,0]); print(f'  {z} km: {ts.tdb_jd(ep+g[j]/86400).utc_strftime("%H:%M:%S")} {G[j][0]:.2f} {G[j][1]:.2f} v={np.linalg.norm(vv):.2f} km/s, Winkel {np.degrees(np.arcsin((h[j-1]-h[j])/np.linalg.norm(vv))):.0f}')
    for u in((36,9),(36,49)):
        t=ts.utc(2027,1,1,7,*u); a,dd,n=blick(y[:,None],t,station(t,*ST['I52'])); print(f'  I52 07:{u[0]}:{u[1]:02d} RA {a[0]:.3f} Dek {dd[0]:.3f} Abstand {n[0]:.0f} km')
    vi=np.sqrt(max(0,y[3:]@y[3:]-2*GE/np.linalg.norm(y[:3]))); print('  Startabstand %.0f km, v_unendlich %.2f km/s'%(np.linalg.norm(y[:3]),vi))
y1,_,C1=fit(Y[:,best],None); zeige('Nur Messungen (Minimum, schwach bestimmt)',y1,None)
aus={}
for hh in(25,30,35,45):
    y2,r2,C2=fit(Y[:,best],hh); zeige(f'Messungen + Blitz in {hh} km Hoehe, chi2={r2@r2:.2f}',y2,hh); aus[hh]=y2
    print('  Sigma Ort km',np.round(np.sqrt(np.diag(C2))[:3],0))
np.savez('glm/fit.npz',y=aus[30],y1=y1,ep=ep,tb=tb,Y=Y)
