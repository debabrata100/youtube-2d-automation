import numpy as np, sys
G=43009.0  # kpc (km/s)^2 / 1e10 Msun ; time unit kpc/(km/s)=0.9778 Gyr
M1,a1=100.,18.; M2,a2=150.,22.
def acc_h(d,M,a):  # acceleration at offset d from a Hernquist centre
    r=np.linalg.norm(d,axis=-1,keepdims=True)+1e-6
    return -G*M*d/(r*(r+a)**2)
def run(vt=19., beta=.0, r0d=60., dt=.0005, T=9.0/0.9778, D0=770., vr=-110.):
    x=np.array([D0,0,0.]); v=np.array([vr,vt,0.])   # relative M31-MW
    Mt=M1+M2; ts=[];rs=[]
    t=0
    def A(x,v):
        r=np.linalg.norm(x)
        # mutual force ~ point in averaged Hernquist (use a=20)
        a=-G*Mt*x/(r*(r+20.)**2)
        a+=-beta*v/(1+(r/r0d)**2)
        return a
    while t<T:
        a=A(x,v); v+=a*dt/2; x+=v*dt; a=A(x,v); v+=a*dt/2; t+=dt
        ts.append(t*0.9778); rs.append(np.linalg.norm(x))
    return np.array(ts),np.array(rs)
for vt,beta in [(19,0),(19,3),(30,3),(40,4),(40,6),(50,5)]:
    ts,rs=run(vt,beta)
    # minima
    mins=[(ts[i],rs[i]) for i in range(1,len(rs)-1) if rs[i]<rs[i-1] and rs[i]<rs[i+1]]
    maxs=[(ts[i],rs[i]) for i in range(1,len(rs)-1) if rs[i]>rs[i-1] and rs[i]>rs[i+1]]
    print(vt,beta,'peri',[(round(a,2),round(b,1)) for a,b in mins[:4]],'apo',[(round(a,2),round(b,1)) for a,b in maxs[:3]])
print('---')
for beta,r0 in [(.5,40),(.8,40),(1.0,30),(1.2,40),(.6,60),(1.5,30)]:
    ts,rs=run(19,beta,r0)
    mins=[(ts[i],rs[i]) for i in range(1,len(rs)-1) if rs[i]<rs[i-1] and rs[i]<rs[i+1]]
    maxs=[(ts[i],rs[i]) for i in range(1,len(rs)-1) if rs[i]>rs[i-1] and rs[i]>rs[i+1]]
    print(beta,r0,'peri',[(round(a,2),round(b,1)) for a,b in mins[:4]],'apo',[(round(a,2),round(b,1)) for a,b in maxs[:3]])
