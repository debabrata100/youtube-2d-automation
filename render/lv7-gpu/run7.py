import numpy as np, math, ctypes, time, sys
G=43009.0; TU=0.9778; M1,A1=100.,18.; M2,A2=150.,22.; MT=M1+M2
rng=np.random.default_rng(int(sys.argv[2]) if len(sys.argv)>2 else 42)
def vcirc(R,M,a): return np.sqrt(G*M*R/(R+a)**2)
def disc(n,M,a,Rd,Rmax,tilt,phi,nb,rb):
    R=rng.gamma(2.0,Rd,n); R=R[R<Rmax]
    while len(R)<n:
        x=rng.gamma(2.0,Rd,n); R=np.concatenate([R,x[x<Rmax]])
    R=R[:n]; th=rng.uniform(0,2*np.pi,n); z=rng.normal(0,.25,n)
    p=np.stack([R*np.cos(th),R*np.sin(th),z],1)
    vc=vcirc(R,M,a)*(1-.03*rng.random(n))
    v=np.stack([-vc*np.sin(th),vc*np.cos(th),np.zeros(n)],1)+rng.normal(0,8,(n,3))
    rr=rb*np.sqrt(rng.random(nb))/(1-np.sqrt(rng.random(nb))*.8); rr=np.minimum(rr,4*rb)
    u=rng.normal(size=(nb,3)); u/=np.linalg.norm(u,axis=1,keepdims=True); pb=u*rr[:,None]
    vb=rng.normal(size=(nb,3))*vcirc(rr,M,a)[:,None]*.6
    P=np.concatenate([p,pb]); V=np.concatenate([v,vb])
    k=np.array([math.cos(phi),math.sin(phi),0.]); c,s=math.cos(tilt),math.sin(tilt)
    K=np.array([[0,-k[2],k[1]],[k[2],0,-k[0]],[-k[1],k[0],0]]); Rm=np.eye(3)+s*K+(1-c)*K@K
    kind=np.concatenate([np.zeros(n,np.int8),np.ones(nb,np.int8)])
    # keep initial in-plane coordinates for arms/dust
    return P@Rm.T, V@Rm.T, np.concatenate([R,rr]), kind, np.concatenate([th, np.zeros(nb)])
scale=float(sys.argv[1])
D0,VR,VT=770.,-110.,19.
x1=np.array([-M2/MT*D0,0,0.]); x2=np.array([M1/MT*D0,0,0.]); v1=-M2/MT*np.array([VR,VT,0.]); v2=M1/MT*np.array([VR,VT,0.])
import os
tag=sys.argv[3] if len(sys.argv)>3 else 'big'; OD=os.environ.get('OUTDIR','.')
icf=f'{OD}/ic_{tag}.npz'
if os.environ.get('ICONLY') or not os.path.exists(icf):
    n1,nb1,n2,nb2=int(30000*scale),int(4000*scale),int(34000*scale),int(6000*scale)
    Pm,Vm,Rm_,Km,Tm=disc(n1,M1,A1,3.0,17.,math.radians(30),math.radians(60),nb1,1.2)
    Pa,Va,Ra_,Ka,Ta=disc(n2,M2,A2,4.5,24.,math.radians(125),math.radians(-30),nb2,1.8)
    P=np.ascontiguousarray(np.concatenate([Pm+x1,Pa+x2])); V=np.ascontiguousarray(np.concatenate([Vm+v1,Va+v2]))
    owner=np.concatenate([np.zeros(len(Pm),np.int8),np.ones(len(Pa),np.int8)]); kind=np.concatenate([Km,Ka]); R0=np.concatenate([Rm_,Ra_]); TH0=np.concatenate([Tm,Ta])
    del Pm,Vm,Pa,Va
    if os.environ.get('ICONLY'):
        np.save(f'{OD}/icP_{tag}.npy',P); np.save(f'{OD}/icV_{tag}.npy',V); np.savez(icf,owner=owner,kind=kind,R0=R0,TH0=TH0)
        print('initial conditions',len(P),'stars'); sys.exit(0)
else:
    _i=np.load(icf); owner,kind,R0,TH0=_i['owner'],_i['kind'],_i['R0'],_i['TH0']
    P=np.load(f'{OD}/icP_{tag}.npy',mmap_mode='r'); V=np.load(f'{OD}/icV_{tag}.npy',mmap_mode='r')
GY=np.array([float(x) for x in os.environ['GY'].split(',')]) if os.environ.get('GY') else np.array([0,.5,1,1.5,2,2.5,3,3.4,3.6,3.75,3.85,3.92,3.98,4.05,4.12,4.2,4.3,4.4,4.54,4.7,4.9,5.1,5.25,5.4,5.6,5.8,6.0,6.2,6.4,6.6,6.8])
targ=np.ascontiguousarray(GY/TU)
L=ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'libsim7.so')); dp=np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS'); ip=np.ctypeslib.ndpointer(np.int32,flags='C_CONTIGUOUS'); fp=np.ctypeslib.ndpointer(np.float32,flags='C_CONTIGUOUS')
L.centres.argtypes=[ctypes.c_double,ctypes.c_int,dp,ctypes.c_int,dp,dp,dp,ip,dp,dp,dp,dp]; L.centres.restype=ctypes.c_int
L.stars.argtypes=[ctypes.c_int,dp,dp,ctypes.c_int,dp,dp,dp,ctypes.c_int,ip,fp]
maxs=40000; hs=np.zeros(maxs); X1=np.zeros((maxs+1)*3); X2=np.zeros((maxs+1)*3); ss=np.zeros(len(GY),np.int32)
ns=L.centres(.0004,len(GY),targ,maxs,hs,X1,X2,ss,x1.copy(),x2.copy(),v1.copy(),v2.copy()); print('steps',ns)
X1=X1.reshape(-1,3); X2=X2.reshape(-1,3)
sep=np.linalg.norm(X2[:ns+1]-X1[:ns+1],axis=1); tt=np.concatenate([[0],np.cumsum(hs[:ns])])*TU
i=np.argmin(sep[tt<4.3]); print('first pass',round(tt[i],3),'sep',round(sep[i],1))
SL=os.environ.get('SLICE','0/1'); si,sk=map(int,SL.split('/')); NA=len(P); a0=NA*si//sk; a1=NA*(si+1)//sk
Ps=np.ascontiguousarray(P[a0:a1]); Vs=np.ascontiguousarray(V[a0:a1])
out=np.zeros((len(GY),len(Ps),3),np.float32); t0=time.time()
L.stars(len(Ps),Ps.reshape(-1),Vs.reshape(-1),ns,hs,X1.reshape(-1),X2.reshape(-1),len(GY),ss,out.reshape(-1)); print('stars',len(Ps),'of',NA,round(time.time()-t0,1),'s',flush=True)
cen=np.stack([X1[ss],X2[ss]],1).astype(np.float32)
if sk==1: np.save(f'{OD}/snaps7_{tag}.npy',out)
else: np.save(f'{OD}/part_{tag}_{si:02d}.npy',out)
if si==0: np.savez(f'{OD}/meta7_{tag}.npz',owner=owner,kind=kind,R0=R0,TH0=TH0,GY=GY,cen=cen)
