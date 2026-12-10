from pathlib import Path
import numpy as np,scipy.sparse as sp,scipy.sparse.linalg as spla,json,time
root=Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');out=root/'review/field-sections-jlc';out.mkdir(exist_ok=True)
def solve(width,gap,dx):
 x=np.arange(-.65,.65001,dx);y=np.arange(0,.65001,dx);X,Y=np.meshgrid(x,y);h=.0764;t=.04064
 eps=np.ones(X.shape);eps[Y<=h]=3.91;eps[(Y>h)&(Y<=h+.03048)]=3.8
 fixed=np.zeros(X.shape,bool);V=np.zeros(X.shape);fixed[0,:]=True
 centers=[0] if gap is None else [-(gap+width)/2,(gap+width)/2]
 for i,c in enumerate(centers):
  # Trapezoid: CAD base width, 0.01778 mm narrower top, conformal mask.
  band=(Y>=h)&(Y<=h+t);half=width/2-.00889*np.clip((Y-h)/t,0,1)
  mask=(abs(X-c)<=width/2+.01524)&(Y>h)&(Y<=h+t+.01524);eps[mask]=3.8
  metal=band&(abs(X-c)<=half);fixed[metal]=True;V[metal]=1 if i==0 else -1
 free=~fixed;ids=np.full(X.shape,-1,int);ids[free]=np.arange(free.sum());caps=[]
 for E in [np.ones(X.shape),eps]:
  rows=[];cols=[];vals=[];rhs=np.zeros(free.sum());diag=np.zeros(free.sum())
  for axis in [0,1]:
   a=(slice(None,-1),slice(None)) if axis==0 else (slice(None),slice(None,-1));b=(slice(1,None),slice(None)) if axis==0 else (slice(None),slice(1,None))
   w=2*E[a]*E[b]/(E[a]+E[b]);ia,ib=ids[a],ids[b]
   for ii,jj,vj in [(ia,ib,V[b]),(ib,ia,V[a])]:
    keep=ii>=0;np.add.at(diag,ii[keep],w[keep]);both=keep&(jj>=0);rows.extend(ii[both]);cols.extend(jj[both]);vals.extend(-w[both]);boundary=keep&(jj<0);np.add.at(rhs,ii[boundary],w[boundary]*vj[boundary])
  rows.extend(np.arange(len(diag)));cols.extend(np.arange(len(diag)));vals.extend(diag);A=sp.csr_matrix((vals,(rows,cols)),shape=(len(diag),len(diag)))
  u,info=spla.cg(A,rhs,M=sp.diags(1/diag),rtol=1e-9,maxiter=15000);assert info==0,info;pot=V.copy();pot[free]=u;energy=0
  for axis in [0,1]:
   a=(slice(None,-1),slice(None)) if axis==0 else (slice(None),slice(None,-1));b=(slice(1,None),slice(None)) if axis==0 else (slice(None),slice(1,None));w=2*E[a]*E[b]/(E[a]+E[b]);energy+=np.sum(w*(pot[a]-pot[b])**2)
  caps.append(8.8541878128e-12*energy/(1 if gap is None else 4))
 c0,c=caps;return {'width_mm':width,'edge_gap_mm':gap,'mesh_mm':dx,'Z_ohm':1/(299792458*np.sqrt(c0*c)),'effective_er':c/c0,'capacitance_pF_per_m':c*1e12}
res=[]
for width,gap,dx in [(.1072,None,.002),(.1072,None,.001),(.1021,None,.001),(.1021,.35,.001),(.15,None,.001)]:
 a=solve(width,gap,dx);res.append(a);print(a,flush=True);(out/'results.json').write_text(json.dumps(res,indent=2)+'\n')
