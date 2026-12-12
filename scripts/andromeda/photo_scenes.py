"""Frame-0 night sky and Andromeda close-up stills from the 2025 Hubble M31 mosaic (NASA/ESA/STScI)."""
import sys, os, numpy as np, cv2, cairocffi as cairo
W,H=1080,1920
SRC='assets/nasa/andromeda/m31-hubble-2025-10552.jpg'
def m31_feathered(scale):
    im=cv2.imread(SRC); h,w=im.shape[:2]
    im=cv2.resize(im,(int(w*scale),int(h*scale)),interpolation=cv2.INTER_AREA)
    P=int(1100*scale); im=cv2.copyMakeBorder(im,P,P,P,P,cv2.BORDER_CONSTANT,value=0); h,w=im.shape[:2]
    cx,cy=int(4353*scale)+P,int(1560*scale)+P
    m=np.zeros((h,w),np.uint8); cv2.ellipse(m,(cx,cy),(int(4200*scale),int(700*scale)),-6,0,360,255,-1)
    k=int(1100*scale)|1; m=cv2.GaussianBlur(m,(k,k),0)
    # fill the mosaic's missing tiles with a soft continuation of the glow (no invented detail)
    lum=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY); cov=(lum>8).astype(np.uint8)*255
    cov=cv2.morphologyEx(cov,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    sm=cv2.resize(im,(w//16,h//16),interpolation=cv2.INTER_AREA); cs=cv2.resize(cov,(w//16,h//16),interpolation=cv2.INTER_AREA)
    fill=cv2.inpaint(sm,(cs<128).astype(np.uint8),9,cv2.INPAINT_TELEA)
    fill=cv2.GaussianBlur(fill,(0,0),6); fill=cv2.resize(fill,(w,h),interpolation=cv2.INTER_CUBIC)
    k=int(160*scale)|1; fe=cv2.GaussianBlur(cv2.erode(cov,np.ones((k//2+1,k//2+1),np.uint8)),(k,k),0)
    a=cv2.merge([fe,fe,fe]).astype(np.uint16)
    im=((im.astype(np.uint16)*a+fill.astype(np.uint16)*(255-a))//255).astype(np.uint8)
    return im,m,(cx,cy)
def place(canvas,im,mask,center,angle,at):
    M=cv2.getRotationMatrix2D(center,angle,1.0); M[0,2]+=at[0]-center[0]; M[1,2]+=at[1]-center[1]
    wi=cv2.warpAffine(im,M,(W,H),flags=cv2.INTER_LINEAR,borderValue=0)
    wm=cv2.warpAffine(mask,M,(W,H),flags=cv2.INTER_LINEAR,borderValue=0)
    a=cv2.merge([wm,wm,wm]); scr=255-cv2.multiply(255-canvas,255-wi,scale=1/255)  # screen blend
    return (canvas.astype(np.uint16)*(255-a)+scr.astype(np.uint16)*a)//255
def gaia_band(l0=121.17,b0=-21.57,cx=540,cy=760,vfov=100.0,roll=-40.0):
    """The real Milky Way band (ESA Gaia EDR3 all-sky map, galactic equirectangular) seen from Earth in a view
    whose centre at (cx,cy) is Andromeda's true direction (l=121.17, b=-21.57). Gnomonic projection; roll tilts the band."""
    M=cv2.GaussianBlur(cv2.imread('assets/nasa/gaia/gaia-edr3-sky-equirect-2k.png'),(0,0),1.2).astype(np.float32); mh,mw=M.shape[:2]
    f=(H/2)/np.tan(np.radians(vfov/2)); xs,ys=np.meshgrid(np.arange(W)-cx,np.arange(H)-cy)
    r=np.radians(roll); u=xs*np.cos(r)+ys*np.sin(r); v=-xs*np.sin(r)+ys*np.cos(r)
    d=np.stack([np.full_like(u,f),-u,-v],-1); d/=np.linalg.norm(d,axis=-1,keepdims=True)   # camera: x fwd, y left, z up
    l0r,b0r=np.radians(l0),np.radians(b0)
    fwd=np.array([np.cos(b0r)*np.cos(l0r),np.cos(b0r)*np.sin(l0r),np.sin(b0r)])
    left=np.array([-np.sin(l0r),np.cos(l0r),0.0]); up=np.cross(fwd,left)
    g=d[...,0:1]*fwd+d[...,1:2]*left+d[...,2:3]*up
    l=np.degrees(np.arctan2(g[...,1],g[...,0])); b=np.degrees(np.arcsin(np.clip(g[...,2],-1,1)))
    lw=(l+180)%360-180; mx=((0.5-lw/360.0)*mw).astype(np.float32); my=((0.5-b/180.0)*mh).astype(np.float32)
    out=cv2.remap(M,mx%mw,my,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)
    return np.clip(out,0,255).astype(np.uint8)
def sky():
    y=np.linspace(0,1,H)[:,None]
    top=np.array([14,6,3]); hor=np.array([60,38,20])   # BGR: deep navy -> dusky blue near horizon
    g=(top+(hor-top)*np.clip((y-.35)/.55,0,1)**1.6); img=np.repeat(g[:,None,:],W,1).reshape(H,W,3).astype(np.uint8)
    rng=np.random.default_rng(5)
    for _ in range(1400):
        x,yy=int(rng.uniform(0,W)),int(rng.uniform(0,H*.85)); b=int(rng.uniform(70,255)*(1-yy/H/1.1))
        cv2.circle(img,(x,yy),1 if rng.random()<.9 else 2,(b,b,b),-1,cv2.LINE_AA)
    band=gaia_band(); y=np.linspace(0,1,H)[:,None,None]
    fade=np.clip(1-(y-.55)/.35,0,1)*.95                       # the band fades into the horizon haze
    lift=cv2.subtract(band,np.full_like(band,34))            # keep the map's dark sky black, not grey
    img=255-((255-img.astype(np.float32))*(255-lift.astype(np.float32)*fade)/255)
    return img.astype(np.uint8)
def horizon(img):
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(s)
    c.move_to(0,1560)
    for x in range(0,W+20,20):
        y=1560-90*np.sin(x/260+.8)-40*np.sin(x/97+2)-25*np.sin(x/41)
        c.line_to(x,y)
    c.line_to(W,H); c.line_to(0,H); c.close_path(); c.set_source_rgba(.01,.01,.015,1); c.fill()
    buf=np.frombuffer(s.get_data(),np.uint8).reshape(H,W,4); a=buf[:,:,3:4].astype(np.uint16)
    return ((img.astype(np.uint16)*(255-a)+buf[:,:,:3].astype(np.uint16)*a)//255).astype(np.uint8)
def tag(img,text,y=1860,size=.7):
    cv2.putText(img,text,(W//2-int(len(text)*size*9.6),y),cv2.FONT_HERSHEY_SIMPLEX,size,(150,150,150),1,cv2.LINE_AA); return img
if __name__=='__main__':
    out=sys.argv[1]; os.makedirs(out,exist_ok=True)
    im,m,ctr=m31_feathered(.2)                 # galaxy ~2100 px long: fills the sky
    f0=place(sky(),im,m,ctr,28,(540,760)).astype(np.uint8)
    f0=horizon(f0); cv2.imwrite(f'{out}/f0-night-sky.png',tag(f0,'illustration  .  if it hits'))
    im2,m2,ctr2=m31_feathered(.42)             # close-up of the core for B2
    b2=place(np.zeros((H,W,3),np.uint8),im2,m2,ctr2,62,(560,960)).astype(np.uint8)
    cv2.imwrite(f'{out}/b2-andromeda.png',tag(b2,'Andromeda  .  NASA / ESA / Hubble 2025'))
    print('ok')
