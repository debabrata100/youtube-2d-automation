"""Short 30 picture: footage frames f_00000.jpg... (1080x1920, 30 fps), timed to narration take andromeda-eleven-1.
Scenes: night sky (frame 0) -> Hubble M31 close-up -> orbit: straight path, drift bends it -> miss vs crash ->
fan 2025 (50:50) -> fan 2026 (90%) -> Gaia DR4 card -> back to the night sky (loop).
Usage: python3 scripts/andromeda/render_footage.py OUT_DIR [--frames a-b] [--stills 0,90,...]"""
import sys, os, math, json, numpy as np, cv2, cairocffi as cairo
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from orbit_model import integrate
import photo_scenes as PS
W,H=1080,1920; FPS=30; TOTAL=30.10; N=int(round(TOTAL*FPS))
CX,CY=540,1360; S=0.98
GOLD=(1,.78,.25); CRASH=(1,.42,.22); MISS=(.35,.85,1); WHITE=(1,1,1)
# story seconds from the take (word starts)
T=dict(b2=3.61,trillion=3.77,b3=7.19,drift=9.51,b4=11.05,slow=13.18,guess=15.04,b5=16.31,coin=19.36,b6=20.49,ninety=23.35,b7=25.72,sky=28.75)
ease=lambda x: 0 if x<=0 else 1 if x>=1 else x*x*(3-2*x)
ramp=lambda t,a,b: ease((t-a)/(b-a))
# ---------- precomputed pictures
def build_static():
    st={}
    im,m,ctr=PS.m31_feathered(.2); bare=PS.place(PS.sky(),im,m,ctr,28,(540,760)).astype(np.uint8)
    st['sky']=PS.horizon(bare); st['sky_bare']=bare
    white=np.full((H,W,3),255,np.uint8); st['ridge']=(cv2.cvtColor(PS.horizon(white),cv2.COLOR_BGR2GRAY)<128).astype(np.uint8)*255
    # bigger canvas for the close-up so we can push in without edges
    im2,m2,ctr2=PS.m31_feathered(.42); st['close']=(im2,m2,ctr2)
    # starfield for orbit scenes
    rng=np.random.default_rng(3); bg=np.zeros((H,W,3),np.uint8); bg[:]=(3,0,0)
    for _ in range(900):
        x,y=int(rng.uniform(0,W)),int(rng.uniform(0,H)); b=int(rng.uniform(60,230)); cv2.circle(bg,(x,y),1,(b,b,b),-1,cv2.LINE_AA)
    st['stars']=bg
    # galaxy icons from the real images
    im3,m3,c3=PS.m31_feathered(.045)
    st['m31']=icon(im3,m3,c3,-35,320,200)
    im4,m4,c4=PS.m31_feathered(.03); st['rider']=icon(im4,m4,c4,-35,230,150)
    mw=cv2.imread('assets/nasa/small-world/milky-way-pia10748-r180.webp')
    st['mw']=mw_icon(mw)
    return st
def icon(im,m,ctr,angle,w,h):
    M=cv2.getRotationMatrix2D(ctr,angle,1); M[0,2]+=w/2-ctr[0]; M[1,2]+=h/2-ctr[1]
    return cv2.warpAffine(im,M,(w,h)), cv2.warpAffine(m,M,(w,h))
def mw_icon(mw):
    h,w=mw.shape[:2]; s=min(h,w); c=mw[(h-s)//2:(h+s)//2,(w-s)//2:(w+s)//2]
    c=cv2.resize(c,(300,300),interpolation=cv2.INTER_AREA)
    m=np.zeros((300,300),np.uint8); cv2.circle(m,(150,150),128,255,-1); m=cv2.GaussianBlur(m,(61,61),0)
    # tilt into a disc seen at an angle
    M=np.float32([[1,0,0],[0,.45,82]]); c=cv2.warpAffine(c,M,(300,300)); m=cv2.warpAffine(m,M,(300,300))
    R=cv2.getRotationMatrix2D((150,150),18,1); return cv2.warpAffine(c,R,(300,300)),cv2.warpAffine(m,R,(300,300))
def paste_screen(dst,ic,x,y,alpha=1.0):
    im,m=ic; h,w=im.shape[:2]; x0,y0=int(x-w/2),int(y-h/2)
    xa,ya,xb,yb=max(0,x0),max(0,y0),min(W,x0+w),min(H,y0+h)
    if xa>=xb or ya>=yb: return
    s=im[ya-y0:yb-y0,xa-x0:xb-x0]; a=(m[ya-y0:yb-y0,xa-x0:xb-x0].astype(np.uint16)*int(alpha*255))//255
    d=dst[ya:yb,xa:xb]; scr=255-cv2.multiply(255-d,255-s,scale=1/255); a3=cv2.merge([a,a,a])
    dst[ya:yb,xa:xb]=((d.astype(np.uint16)*(255-a3)+scr.astype(np.uint16)*a3)//255).astype(np.uint8)
# ---------- orbit paths
def to_s(p): return CX+S*p[:,1], CY-S*p[:,0]
def build_paths():
    P={}
    P['straight']=integrate(0)[0]; P['drift']=integrate(110)[0]; P['miss']=integrate(115)[0]; P['crash']=integrate(35)[0]
    def fan(nc,n,seed,mu,sd):
        rng=np.random.default_rng(seed); cr=[];mi=[]
        while len(cr)<nc or len(mi)<n-nc:
            vt=abs(rng.normal(mu,sd)); p,m=integrate(vt)
            if m is not None and len(cr)<nc: cr.append(p)
            elif m is None and len(mi)<n-nc: mi.append(p)
        order=[]; 
        for i in range(max(len(cr),len(mi))):
            if i<len(mi): order.append((mi[i],MISS))
            if i<len(cr): order.append((cr[i],CRASH))
        return order
    P['fan25']=fan(50,100,11,85,25); P['fan26']=fan(90,100,12,46.7,24)
    return P
# ---------- cairo helpers
def surf_from(arr):
    bgra=cv2.cvtColor(arr,cv2.COLOR_BGR2BGRA); s=cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)),cairo.FORMAT_RGB24,W,H,W*4)
    return bgra,s,cairo.Context(s)
def text(c,s,x,y,size,col,alpha=1,font='Poppins',bold=True,shadow=True):
    if alpha<=0: return
    if '→' in s: font='Inter'
    c.select_font_face(font,0,1 if bold else 0); c.set_font_size(size); xb,yb,ew,eh,_,_=c.text_extents(s); x0=x-ew/2-xb
    if shadow: c.move_to(x0+3,y+3); c.set_source_rgba(0,0,0,.65*alpha); c.show_text(s)
    c.move_to(x0,y); c.set_source_rgba(*col,alpha); c.show_text(s)
def pill(c,s,x,y,size,col,alpha):
    if alpha<=0: return
    c.select_font_face('Poppins',0,1); c.set_font_size(size); xb,yb,ew,eh,_,_=c.text_extents(s)
    pw,ph=ew+size*1.1,size*1.55; c.set_source_rgba(0,0,0,.55*alpha)
    r=ph/2; c.new_path(); c.arc(x-pw/2+r,y,r,math.pi/2,3*math.pi/2); c.arc(x+pw/2-r,y,r,-math.pi/2,math.pi/2); c.close_path(); c.fill_preserve()
    c.set_source_rgba(*col,alpha); c.set_line_width(3); c.stroke(); text(c,s,x,y+eh/2-2,size,col,alpha,shadow=False)
def draw_path(c,p,col,frac,w,alpha,glow=True,upto=None):
    if (frac<=0 and upto is None) or alpha<=0: return None
    xs,ys=to_s(p); n=max(2,min(len(xs),int(upto))) if upto is not None else max(2,int(len(xs)*min(frac,1)))
    def stroke(lw,a):
        c.move_to(xs[0],ys[0])
        for k in range(3,n,3): c.line_to(xs[k],ys[k])
        c.line_to(xs[n-1],ys[n-1]); c.set_line_width(lw); c.set_source_rgba(*col,a); c.set_line_cap(1); c.set_line_join(1); c.stroke()
    if glow: stroke(w*4,.10*alpha); stroke(w*2,.22*alpha)
    stroke(w,alpha)
    if frac<1 and glow:   # bright head
        c.set_source_rgba(1,1,1,alpha); c.arc(xs[n-1],ys[n-1],w*1.3,0,7); c.fill()
    return (xs[n-1],ys[n-1])
def arrow(c,x,y,dx,col,alpha):
    if alpha<=0: return
    c.set_source_rgba(*col,alpha); c.set_line_width(8); c.move_to(x,y); c.line_to(x+dx,y); c.stroke()
    c.move_to(x+dx+22,y); c.line_to(x+dx-6,y-18); c.line_to(x+dx-6,y+18); c.close_path(); c.fill()
def caption(c,lines,a,y=250):
    for i,(s,col) in enumerate(lines): text(c,s,W/2,y+i*96,84,col,a)
def fade(t,a,b,i=.25,o=.3): return min(ramp(t,a,a+i), 1-ramp(t,b-o,b))
# ---------- frame
def frame(f,st,P):
    t=f/FPS
    if t<T['b2']-.06 or t>=T['sky']-.5:
        # night sky; push-in 1.0 -> 1.07 over the first beat; the loop end eases back to exactly frame 0
        u=min(1,t/3.6) if t<T['b2'] else 0
        arr=ramp(t,2.05,3.55) if t<T['b2'] else 0          # "...the night Andromeda ARRIVES": it surges toward you
        if u==0: img=st['sky'].copy()
        else:
            z=1+.22*u+.40*arr**2; rot=3.0*u+4.0*arr**2       # moves from the very first frame (swipe window)
            M=cv2.getRotationMatrix2D((540,760),rot,z)
            if arr>0: M[0,2]+=4*arr*math.sin(t*61); M[1,2]+=4*arr*math.sin(t*47+1)   # slight shake
            sky=cv2.warpAffine(st['sky_bare'],M,(W,H),borderMode=cv2.BORDER_REPLICATE)
            if arr>0:   # its light floods the sky (soft, no blow-out)
                gl=cv2.resize(cv2.GaussianBlur(cv2.resize(sky,(W//8,H//8)),(0,0),10),(W,H))
                sky=cv2.addWeighted(sky,1,gl,.45*arr,0)
            ridge=st['ridge']; ground=np.zeros_like(sky); ground[:]=(4,3,3)
            if arr>0:   # rim light along the ridge top
                edge=cv2.GaussianBlur(cv2.subtract(cv2.dilate(ridge,np.ones((9,9),np.uint8)),ridge),(0,0),3)
                e3=cv2.merge([edge,edge,edge]).astype(np.float32)/255*arr
                ground=np.clip(ground+e3*np.array([120,170,230]),0,255).astype(np.uint8)
            a=cv2.merge([ridge,ridge,ridge]).astype(np.uint16)
            img=((sky.astype(np.uint16)*(255-a)+ground.astype(np.uint16)*a)//255).astype(np.uint8)
        if t<.9:   # glow pulse on the core in the first second (motion at 0 s)
            g=math.exp(-((t-.35)/.22)**2)*.55
            ov=np.zeros_like(img); cv2.circle(ov,(540,760),170,(170,215,255),-1); ov=cv2.GaussianBlur(ov,(0,0),70)
            img=cv2.addWeighted(img,1,ov,g,0)
        if t>=T['sky']-.5:  # crossfade in from the Gaia card
            a=ramp(t,T['sky']-.5,T['sky']+.25); prev=orbit_frame(t,st,P)
            img=cv2.addWeighted(prev,1-a,img,a,0)
        bgra,s,c=surf_from(img)
        pill(c,'PART 2: BEYOND THE MILKY WAY',W/2,150,28,GOLD, ramp(t,1.0,1.3) if t<T['b2'] else 0)
        bar(c,t)
        text(c,'illustration · if it hits',W/2,1835,26,WHITE,.6*ramp(t,1.6,2.0) if t<T['b2'] else 0,'Inter',False)
        s.flush(); return cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
    if t<T['b3']-.04:
        # Hubble close-up: keeps moving the whole beat (push-in + turn), counter runs to the end, Earth->Moon dot crosses
        im,m,ctr=st['close']; u=(t-T['b2'])/(T['b3']-T['b2'])
        z=1.0+.38*u; M=cv2.getRotationMatrix2D(ctr,62+9*u,z); M[0,2]+=560-ctr[0]-60*u; M[1,2]+=960-ctr[1]+40*u
        wi=cv2.warpAffine(im,M,(W,H)); wm=cv2.warpAffine(m,M,(W,H)); a=cv2.merge([wm,wm,wm])
        img=((wi.astype(np.uint16)*a)//255).astype(np.uint8)
        if t<T['b2']+.25: img=cv2.addWeighted(st['sky'],1-ramp(t,T['b2']-.06,T['b2']+.25),img,ramp(t,T['b2']-.06,T['b2']+.25),0)
        bgra,s,c=surf_from(img)
        bar(c,t)
        sub(c,'A TRILLION STARS',GOLD,fade(t,T['trillion'],T['b3']+.1),y=448)
        sp=int(400000*ease((t-T['trillion'])/2.9)); sub(c,f'{sp:,} km/h',WHITE,fade(t,T['trillion'],T['b3']+.1),y=520,size=46)
        # Earth -> Moon in about an hour, drawn: a dot crosses from Earth to the Moon as "right now" is said
        ea=fade(t,5.1,T['b3']+.1)
        if ea>0:
            y0=600; xe,xm=260,820; k=ramp(t,5.4,6.7)
            c.set_source_rgba(1,1,1,.35*ea); c.set_line_width(2); c.move_to(xe,y0); c.line_to(xm,y0); c.stroke()
            c.set_source_rgba(.35,.6,1,ea); c.arc(xe,y0,18,0,7); c.fill(); c.set_source_rgba(.8,.8,.8,ea); c.arc(xm,y0,9,0,7); c.fill()
            x=xe+(xm-xe)*k; c.set_source_rgba(1,.78,.25,ea*.5); c.arc(x,y0,13,0,7); c.fill(); c.set_source_rgba(1,1,1,ea); c.arc(x,y0,5,0,7); c.fill()
            text(c,'Earth',xe,y0+52,30,WHITE,ea,'Inter'); text(c,'Moon',xm,y0+52,30,WHITE,ea,'Inter')
            text(c,'in about 1 hour',W/2,y0-28,32,WHITE,ea*ramp(t,6.0,6.3),'Inter')
        text(c,'Andromeda · NASA / ESA / Hubble 2025',W/2,1835,26,WHITE,.6*fade(t,T['b2'],T['b3']+.1),'Inter',False)
        s.flush(); return cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
    if T['b7']-.05<=t<GAIA_END:
        return gaia_frame(t,st,P)
    return orbit_frame(t,st,P)
GAIA_END=27.05
def bar(c,t):
    """The promise, pinned at the top from 'arrives' to the end (fades just before the loop so the last frame = frame 0)."""
    a=ramp(t,2.25,2.45)*(1-ramp(t,29.35,29.85))
    caption(c,[('WILL IT',WHITE),('HIT US?',GOLD)],a,y=250)
def sub(c,s_,col,a,y=448,size=54): text(c,s_,W/2,y,size,col,a)
def gaia_frame(t,st,P):
    """Callback to Part 1: its real Gaia DR4 star flight (frames 545-590 of footage/small-world), brightened."""
    if 'gaia' not in st:
        lut=np.clip(((np.arange(256)/255.0)**.9)*255*1.08,0,255).astype(np.uint8)
        st['gaia']={i:cv2.LUT(cv2.imread(f'assets/footage/small-world/f_{i:05d}.jpg'),lut) for i in range(545,592)}
    i=min(591,545+int((t-T['b7'])*FPS)); img=st['gaia'][i].copy()
    a_in=ramp(t,T['b7']-.05,T['b7']+.2); a_out=1-ramp(t,GAIA_END-.25,GAIA_END)
    if a_in<1: img=cv2.addWeighted(orbit_frame(t,st,P,race=False),1-a_in,img,a_in,0)
    if a_out<1: img=cv2.addWeighted(orbit_frame(t,st,P),1-a_out,img,a_out,0)
    bgra,s,c=surf_from(img); bar(c,t)
    sub(c,'GAIA',GOLD,fade(t,T['b7']+.1,GAIA_END),y=460,size=72); sub(c,'new star data · Dec 2026',WHITE,fade(t,T['b7']+.25,GAIA_END),y=530,size=44)
    text(c,'real Gaia DR4 stars · Gaia Sky · ESA/Gaia/DPAC',W/2,1835,24,WHITE,.6,'Inter',False)
    s.flush(); return cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
def orbit_frame(t,st,P,race=True):
    img=st['stars'].copy(); paste_screen(img,st['mw'],CX,CY,1)
    riders=[]; start_alpha=1.0
    bgra,s,c=surf_from(img)
    text(c,'Milky Way',CX-230,CY+10,30,WHITE,.85*(1-ramp(t,9.3,9.8)),'Inter'); text(c,'Andromeda',CX+215,CY-S*770+10,30,WHITE,.85*(1-ramp(t,T['b7'],T['b7']+.3)),'Inter')
    bar(c,t)
    AX,AY=CX+40,CY-S*770+70
    if t<T['b4']:
        # Andromeda rides the straight path toward us; then the drift sends a second ride sweeping past
        u1=ramp(t,T['b3']+.05,T['drift']-.15)
        fade1=1-ramp(t,T['drift'],T['drift']+.4)
        h=draw_path(c,P['straight'],CRASH,u1,7,fade1*(.35 if t>T['drift'] else 1))
        if h and u1<1 and fade1>0: riders.append((h,fade1))
        u2=ramp(t,T['drift']+.25,T['b4']-.05)
        h=draw_path(c,P['drift'],MISS,u2,7,1)
        if h and 0<u2<1: riders.append((h,1))
        arrow(c,AX,AY,120,GOLD,ramp(t,T['drift']-.1,T['drift']+.2)*(1-ramp(t,T['b4']-.3,T['b4'])))
        sub(c,'STRAIGHT AT US = CRASH',CRASH,fade(t,T['b3']+.3,T['drift']))
        sub(c,'ONE TINY SIDEWAYS DRIFT',GOLD,fade(t,T['drift'],T['b4']+.05))
        start_alpha=.35 if riders else 1
    elif t<T['b5']:
        u=ramp(t,T['b4'],T['b4']+1.7); h=draw_path(c,P['miss'],MISS,u,7,1)
        if h and 0<u<1: riders.append((h,1))
        text(c,'MISS',870,900,60,MISS,ramp(t,T['b4']+.9,T['b4']+1.2))
        u=ramp(t,T['slow'],T['slow']+1.4); h=draw_path(c,P['crash'],CRASH,u,7,1)
        if h and 0<u<1: riders.append((h,1-.6*ramp(u,.8,1)))
        text(c,'CRASH',330,1150,60,CRASH,ramp(t,T['slow']+.6,T['slow']+.9))
        sub(c,'SIDEWAYS FAST → MISS',MISS,fade(t,T['b4']+.2,T['guess']+.1),y=448,size=50)
        sub(c,'SIDEWAYS SLOW → CRASH',CRASH,fade(t,T['slow'],T['guess']+.1),y=512,size=50)
        sub(c,'WHICH ONE?',GOLD,fade(t,T['guess']+.05,T['b5']+.05),y=480,size=72)
        start_alpha=.35 if riders else 1
    elif t<T['b6']:
        fan=P['fan25']; k=ramp(t,T['b5']+.1,T['coin']-.2)*len(fan)
        for i,(p,col) in enumerate(fan):
            a=min(1,max(0,k-i)); draw_path(c,p,col,1,2.2,.6*a,False)
        arrow(c,AX,AY,210,GOLD,ramp(t,T['b5'],T['b5']+.3))   # 2025: a big sideways drift
        sub(c,'2025: SIDEWAYS FAST',MISS,fade(t,T['b5']+.2,T['b6']+.05),size=50)
        sub(c,'50 : 50',GOLD,fade(t,T['coin']-.1,T['b6']+.05),y=530,size=72)
    elif t<T['b7']:
        fan=P['fan26']; k=ramp(t,T['b6']+.2,T['ninety']-.2)*len(fan)
        for i,(p,col) in enumerate(fan):
            a=min(1,max(0,k-i)); draw_path(c,p,col,1,2.2,.6*a,False)
        arrow(c,AX,AY,210-140*ramp(t,T['b6']+.1,T['b6']+1.4),GOLD,1)   # 2026: the drift measured smaller
        sub(c,'2026: SIDEWAYS SLOWER',CRASH,fade(t,T['b6']+.2,T['b7']+.05),size=50)
        sub(c,'90% CRASH (main model)',CRASH,fade(t,T['ninety']-.1,T['b7']+.05),y=526,size=56)
    else:
        # every possible future plays at once: 100 galaxies race along their paths, red ones fall in, blue ones fly past
        u=ramp(t,GAIA_END-.2,T['sky']-.35) if race else 0; idx=1+u*5000
        for p,col in P['fan26']:
            draw_path(c,p,col,1,2.0,.10,False)
            n=min(len(p)-1,int(idx))
            if u>0: draw_path(c,p,col,0,2.4,.7,False,upto=n+1)
            x,y=CX+S*p[n,1],CY-S*p[n,0]
            if u>0 and (n<len(p)-1 or col==MISS):
                c.set_source_rgba(*col,.45); c.arc(x,y,14,0,7); c.fill(); c.set_source_rgba(1,1,1,1); c.arc(x,y,5,0,7); c.fill()
        sub(c,'GAIA COULD SETTLE IT',GOLD,fade(t,GAIA_END-.1,T['sky']+.3),size=50)
    text(c,'simplified orbit model · odds: Sawala+ 2025, Wu+ 2026',W/2,1835,24,WHITE,.55,'Inter',False)
    s.flush(); out=cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
    paste_screen(out,st['m31'],CX,CY-S*770,start_alpha)
    for (x,y),a in riders: paste_screen(out,st['rider'],x,y,a)
    return out
if __name__=='__main__':
    out=sys.argv[1]; os.makedirs(out,exist_ok=True)
    st=build_static(); P=build_paths()
    if '--stills' in sys.argv:
        fs=[int(x) for x in sys.argv[sys.argv.index('--stills')+1].split(',')]
    else:
        a,b=(0,N-1)
        if '--frames' in sys.argv: a,b=map(int,sys.argv[sys.argv.index('--frames')+1].split('-'))
        fs=range(a,b+1)
    for f in fs: cv2.imwrite(f'{out}/f_{f:05d}.jpg',frame(f,st,P),[cv2.IMWRITE_JPEG_QUALITY,93])
    json.dump({'frames':N,'fps':FPS,'timing':T},open(f'{out}/meta.json','w'))
    print('done',len(list(fs)) if not isinstance(fs,range) else len(fs))
