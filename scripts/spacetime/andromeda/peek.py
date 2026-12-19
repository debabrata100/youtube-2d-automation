import numpy as np, cv2
from timeline import sim_t
S=np.load('snaps.npy',mmap_mode='r'); C=np.load('cen.npy'); m=np.load('meta.npz'); own=m['owner']
sep=np.linalg.norm(C[:,1]-C[:,0],axis=1)
for t in [0,3,6,8,9,10,10.5,11,12,13,14,16,18,20,22,24,28,31.9]:
    f=int(t*30); f=min(f,len(C)-1); print(t, round(sim_t(t),2), 'sep', round(float(sep[f]),1))
tiles=[]
for t in [8,10,11,12,14,16,18,20,22,31.9]:
    f=min(int(t*30),len(C)-1); P=S[f]; com=(C[f,0]*100+C[f,1]*150)/250
    img=np.zeros((400,400,3),np.uint8); sc=400/ (300 if t<9 else 200)
    x=((P[:,0]-com[0])*sc+200).astype(int); y=((P[:,1]-com[1])*sc+200).astype(int)
    ok=(x>=0)&(x<400)&(y>=0)&(y<400)
    for o,col in ((0,(255,200,120)),(1,(140,170,255))):
        k=ok&(own==o); np.add.at(img,(y[k],x[k]),np.array(col,np.uint8)//4)
    cv2.putText(img,f'{t}s {sim_t(t):.2f}Gyr',(5,20),0,.5,(255,255,255),1); tiles.append(img)
cv2.imwrite('/tmp/peek.png',np.vstack([np.hstack(tiles[:5]),np.hstack(tiles[5:])]))
