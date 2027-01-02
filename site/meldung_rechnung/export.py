import sys; sys.argv=['x']
q=open('code/fit.py',encoding='utf8').read(); i=q.index("r=res(Y,None)"); exec(q[:i])
f=np.load('glm/fit.npz'); y=f['y'][:,None]; import json
g=list(np.arange(0,6300,30.))+list(np.arange(6300,tb-60,10.))+list(np.arange(np.ceil(tb-60),tb+.01,1.))+[float(tb)]; g=sorted(set(float(x) for x in g))
A=lauf(y,1,list(g)); w=7.292115e-5; r0=[]
Ms={t:itrs.rotation_at(ts.tdb_jd(ep+t/86400)) for t in g}
bahn=[]
for t in g:
    e=Ms[t]@A[t][:,0]; B,L,h=geod(e); c,s=np.cos(w*t),np.sin(w*t); x=np.array([c*e[0]-s*e[1],s*e[0]+c*e[1],e[2]]); bahn.append([round(t,2)]+[round(float(z),1) for z in x]+[round(float(h),1)])
so=Ms[0.0]@((S-E).at(T0).position.km); so/=np.linalg.norm(so)
z=np.load('glm/treffer.npz'); pk=[[round(float(a),2),round(float(b),2)] for a,b in zip(z['B'],z['L'])]
json.dump({'t0':T0.utc_iso(places=1),'tb':round(float(tb),2),'w':w,'sonne':[round(float(v),5) for v in so],'bahn':bahn,'orte':pk,'blitz':[31.16,-159.31]},open('glm/anim.json','w'),separators=(',',':'))
print(len(bahn),bahn[0],bahn[-1],so)
for m in(60,30,10,5,1): 
    j=min(range(len(g)),key=lambda j:abs(g[j]-(tb-60*m))); v=np.linalg.norm(A[g[j]][3:,0]); print(m,'min vorher: Hoehe',bahn[j][4],'v',round(float(v),1))
