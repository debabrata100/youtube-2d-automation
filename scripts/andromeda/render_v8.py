"""Short 30 v8 picture ("A Trillion Stars Are Falling Toward Us (Part 2)"), timed by a JSON of word times
(scratch take now; refit to the paid take by swapping the JSON). Reuses the parts in render_footage.py.
Usage: python3 scripts/andromeda/render_v8.py TIMING.json OUT_DIR [--frames a-b | --stills f1,f2,..]"""
import sys, os, math, json, numpy as np, cv2
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import render_footage as R
from render_footage import W,H,FPS,CX,CY,S,GOLD,CRASH,MISS,WHITE,ramp,ease,fade,text,pill,arrow,caption,draw_path,surf_from,paste_screen
T=json.load(open(sys.argv[1])); TOTAL=T.get('total',27.0); N=int(round(TOTAL*FPS))
AX,AY=CX+40,CY-S*770+70
def bar(c,t): caption(c,[('WILL IT',WHITE),('HIT US?',GOLD)],ramp(t,2.25,2.45)*(1-ramp(t,TOTAL-.75,TOTAL-.3)),y=250)
def sub(c,s,col,a,y=448,size=54): text(c,s,W/2,y,size,col,a)
def sky_frame(t,st,P,arr_on=True):
    u=min(1,t/T['b2']) if t<T['b2'] else 0
    arr=ramp(t,T['falling']+.15,T['b2']-.2) if (t<T['b2'] and arr_on) else 0
    if u==0: img=st['sky'].copy()
    else:
        z=1+.22*u+.40*arr**2; rot=3.0*u+4.0*arr**2
        M=cv2.getRotationMatrix2D((540,760),rot,z)
        if arr>0: M[0,2]+=4*arr*math.sin(t*61); M[1,2]+=4*arr*math.sin(t*47+1)
        sky=cv2.warpAffine(st['sky_bare'],M,(W,H),borderMode=cv2.BORDER_REPLICATE)
        if arr>0:
            gl=cv2.resize(cv2.GaussianBlur(cv2.resize(sky,(W//8,H//8)),(0,0),10),(W,H)); sky=cv2.addWeighted(sky,1,gl,.45*arr,0)
        ridge=st['ridge']; ground=np.zeros_like(sky); ground[:]=(4,3,3)
        if arr>0:
            edge=cv2.GaussianBlur(cv2.subtract(cv2.dilate(ridge,np.ones((9,9),np.uint8)),ridge),(0,0),3)
            ground=np.clip(ground+cv2.merge([edge,edge,edge]).astype(np.float32)/255*arr*np.array([120,170,230]),0,255).astype(np.uint8)
        a=cv2.merge([ridge,ridge,ridge]).astype(np.uint16)
        img=((sky.astype(np.uint16)*(255-a)+ground.astype(np.uint16)*a)//255).astype(np.uint8)
    if t<.9:
        g=math.exp(-((t-.35)/.22)**2)*.55; ov=np.zeros_like(img); cv2.circle(ov,(540,760),170,(170,215,255),-1)
        img=cv2.addWeighted(img,1,cv2.GaussianBlur(ov,(0,0),70),g,0)
    return img
def frame(f,st,P):
    t=f/FPS
    if t<T['b2']-.06 or t>=T['sky']-.35:
        img=sky_frame(t,st,P)
        if t>=T['sky']-.35:   # ending: slow pull-back from 1.12 to exactly 1.0 at the last frame (= frame 0), so it never sits still
            e=ramp(t,T['sky']-.35,TOTAL-1/FPS); z=1.12-.12*ease(e)
            if z>1.0005:
                M=cv2.getRotationMatrix2D((540,760),-2.0*(1-ease(e)),z)
                sky=cv2.warpAffine(st['sky_bare'],M,(W,H),borderMode=cv2.BORDER_REPLICATE); r=st['ridge']; a3=cv2.merge([r,r,r]).astype(np.uint16)
                g=np.zeros_like(sky); g[:]=(4,3,3); img=((sky.astype(np.uint16)*(255-a3)+g.astype(np.uint16)*a3)//255).astype(np.uint8)
        if t>=T['sky']-.35:
            a=ramp(t,T['sky']-.35,T['sky']+.35); img=cv2.addWeighted(orbit_frame(t,st,P),1-a,img,a,0)
        bgra,s,c=surf_from(img)
        if t<T['b2']:
            pill(c,'PART 2: BEYOND THE MILKY WAY',W/2,150,28,GOLD,ramp(t,1.0,1.3))
            text(c,'illustration · if it hits',W/2,1835,26,WHITE,.6*ramp(t,1.6,2.0),'Inter',False)
        else:   # the claim "this could be your night sky" carries the same label; it fades before the loop (frame 0 has none)
            text(c,'illustration · if it hits',W/2,1835,26,WHITE,.6*fade(t,T['sky']-.1,TOTAL-.35,.3,.35),'Inter',False)
        bar(c,t); s.flush(); return cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
    if t<T['willhit']-.05:
        im,m,ctr=st['close']; u=(t-T['b2'])/(T['willhit']-T['b2'])
        M=cv2.getRotationMatrix2D(ctr,62+9*u,1.0+.38*u); M[0,2]+=560-ctr[0]-60*u; M[1,2]+=960-ctr[1]+40*u
        wi=cv2.warpAffine(im,M,(W,H)); wm=cv2.warpAffine(m,M,(W,H)); img=((wi.astype(np.uint16)*cv2.merge([wm,wm,wm]))//255).astype(np.uint8)
        if t<T['b2']+.25: k=ramp(t,T['b2']-.06,T['b2']+.25); img=cv2.addWeighted(sky_frame(t,st,P),1-k,img,k,0)
        # soft dark shade at the top so the text reads on the bright galaxy
        sh=np.linspace(1,0,700)[:,None]**1.3*.72; img[:700]=(img[:700]*(1-sh[...,None])).astype(np.uint8)
        bgra,s,c=surf_from(img); bar(c,t)
        sub(c,'ANDROMEDA',GOLD,fade(t,T['b2']-.05,T['willhit']+.1,.1),y=456,size=64)
        sub(c,'our neighbour galaxy',WHITE,fade(t,T['b2']-.05,T['willhit']+.1,.1),y=512,size=42)
        sp=int(400000*ease((t-T['b2']-.3)/1.8)); sub(c,f'{sp:,} km/h toward us',WHITE,fade(t,T['b2']+.3,T['willhit']+.1),y=580,size=40)
        sub(c,'~5 billion years away',WHITE,.85*fade(t,T['andromeda']-.2,T['willhit']+.1),y=1600,size=38)
        text(c,'Andromeda · NASA / ESA / Hubble 2025',W/2,1835,26,WHITE,.6*fade(t,T['b2'],T['willhit']+.1),'Inter',False)
        s.flush(); return cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
    return orbit_frame(t,st,P)
def orbit_frame(t,st,P):
    img=st['stars'].copy(); paste_screen(img,st['mw'],CX,CY,1); riders=[]; start_alpha=1.0
    bgra,s,c=surf_from(img); bar(c,t)
    text(c,'US',CX-200,CY+12,40,WHITE,.95*(1-ramp(t,T['b6'],T['b6']+.3)),'Poppins')
    text(c,'Andromeda',CX+215,CY-S*770+10,30,WHITE,.85*(1-ramp(t,T['b6'],T['b6']+.3)),'Inter')
    d0=T['drift']                               # the drift arrow lands on the word "drift"
    if t<T['b3']:
        text(c,'SEEN FROM ABOVE',W/2,1660,30,WHITE,.8*fade(t,T['willhit'],T['willhit']+2.2),'Inter')
        u1=ramp(t,T['willhit']+.05,max(d0,T['willhit']+.6)); f1=1-ramp(t,d0+.1,d0+.5)
        h=draw_path(c,P['straight'],CRASH,u1,7,f1*(.35 if t>d0+.1 else 1))
        if h and u1<1 and f1>0: riders.append((h,f1))
        sub(c,'STRAIGHT AT US = CRASH',CRASH,fade(t,T['willhit']+.05,d0+.1,.15,.2),size=50)
        arrow(c,AX,AY,120,GOLD,ramp(t,d0,d0+.25)*(1-ramp(t,T['b3']-.3,T['b3'])))
        u2=ramp(t,d0+.35,T['b3']-.05); h=draw_path(c,P['drift'],MISS,u2,7,1)
        if h and 0<u2<1: riders.append((h,1))
        sub(c,'ONE TINY SIDEWAYS DRIFT',GOLD,fade(t,d0,T['b3']+.05,.15),size=50)
        start_alpha=.35 if riders else 1
    elif t<T['b4']:
        u=ramp(t,T['b3'],T['slow']-.05); h=draw_path(c,P['miss'],MISS,u,7,1)
        if h and 0<u<1: riders.append((h,1))
        text(c,'MISS',870,900,60,MISS,ramp(t,T['b3']+.9,T['b3']+1.2))
        u=ramp(t,T['slow'],T['guess']-.1); h=draw_path(c,P['crash'],CRASH,u,7,1)
        if h and 0<u<1: riders.append((h,1-.6*ramp(u,.8,1)))
        text(c,'CRASH',330,1150,60,CRASH,ramp(t,T['slow']+.6,T['slow']+.9))
        if t<T['slow']: arrow(c,AX,AY,210,MISS,ramp(t,T['b3'],T['b3']+.2))                       # fast drift: long arrow
        else: arrow(c,AX,AY,60,CRASH,ramp(t,T['slow'],T['slow']+.2)*(1-ramp(t,T['guess'],T['guess']+.3)))   # slow drift: short arrow
        sub(c,'DRIFT FAST → MISS',MISS,fade(t,T['b3']+.1,T['guess']+.1),y=448,size=52)
        sub(c,'DRIFT SLOW → CRASH',CRASH,fade(t,T['slow'],T['guess']+.1),y=514,size=52)
        sub(c,'WHICH ONE?',GOLD,fade(t,T['guess']+.05,T['b4']+.05),y=480,size=72)
        start_alpha=.35 if riders else 1
    elif t<T['b5']:
        fan=P['fan25']; k=ramp(t,T['b4']+.1,T['coin']-.15)*len(fan)
        for i,(p,col) in enumerate(fan): a=min(1,max(0,k-i)); draw_path(c,p,col,1,2.2,.6*a,False)
        arrow(c,AX,AY,210,GOLD,ramp(t,T['b4'],T['b4']+.3))
        sub(c,'2025',MISS,fade(t,T['b4'],T['b5']+.05,.15),size=56) if t<T['fastdrift'] else sub(c,'2025: FAST DRIFT',MISS,fade(t,T['b4'],T['b5']+.05),size=52)
        text(c,'each line = one possible future',W/2,1660,32,WHITE,.85*fade(t,T['b4']+.2,T['b6']),'Inter')
        sub(c,'50 : 50',GOLD,fade(t,T['coin']-.05,T['b5']+.05),y=532,size=76)
        ca=fade(t,T['coin']-.05,T['b5']+.05)
        if ca>0:   # flipping coin beside the odds
            ph=(t-T['coin'])*14; sx=abs(math.cos(ph)); cxn,cyn=W/2+200,505
            c.save(); c.translate(cxn,cyn); c.scale(max(.08,sx),1); c.arc(0,0,34,0,7); c.restore()
            c.set_source_rgba(1,.78,.25,ca); c.fill_preserve(); c.set_source_rgba(.55,.4,.1,ca); c.set_line_width(3); c.stroke()
            if sx>.4: text(c,'H' if math.cos(ph)>0 else 'T',cxn,cyn+11,30,(0.35,0.25,0.05),ca*min(1,(sx-.4)*3),'Poppins',True,False)
    elif t<T['b6']:
        fan=P['fan26']; k=ramp(t,T['b5']+.15,T['ninety']-.1)*len(fan)
        for i,(p,col) in enumerate(fan): a=min(1,max(0,k-i)); draw_path(c,p,col,1,2.2,.6*a,False)
        arrow(c,AX,AY,210-140*ramp(t,T['b5'],T['slower']+.6),GOLD,1)
        sub(c,'2026: SLOWER DRIFT',CRASH,fade(t,T['b5']+.1,T['b6']+.05),size=52)
        text(c,'each line = one possible future',W/2,1660,32,WHITE,.85*fade(t,T['b5'],T['b6']),'Inter')
        sub(c,'90% CRASH (main model)',CRASH,fade(t,T['ninety']-.05,T['b6']+.05),y=526,size=56)
    else:
        u=ramp(t,T['b6']+.05,T['sky']-.2); idx=1+u*5000
        for p,col in P['fan26']:
            draw_path(c,p,col,1,2.0,.10,False); n=min(len(p)-1,int(idx))
            if u>0: draw_path(c,p,col,0,2.4,.7,False,upto=n+1)
            x,y=CX+S*p[n,1],CY-S*p[n,0]
            if u>0 and (n<len(p)-1 or col==MISS):
                c.set_source_rgba(*col,.45); c.arc(x,y,14,0,7); c.fill(); c.set_source_rgba(1,1,1,1); c.arc(x,y,5,0,7); c.fill()
        yrs=max(0,min(5.0,5.0*u/.9)); sub(c,f'+{yrs:.1f} BILLION YEARS',GOLD,fade(t,T['b6'],T['sky']+.3),size=54)
        text(c,"Gaia's new star data could settle it",W/2,512,34,WHITE,.85*fade(t,T['b6']+.4,T['sky']+.3),'Inter')
    text(c,'simplified orbit model · odds: Sawala+ 2025, Wu+ 2026',W/2,1835,24,WHITE,.55,'Inter',False)
    s.flush(); out=cv2.cvtColor(bgra,cv2.COLOR_BGRA2BGR)
    paste_screen(out,st['m31'],CX,CY-S*770,start_alpha)
    for (x,y),a in riders: paste_screen(out,st['rider'],x,y,a)
    return out
if __name__=='__main__':
    out=sys.argv[2]; os.makedirs(out,exist_ok=True); st=R.build_static(); P=R.build_paths()
    if '--stills' in sys.argv: fs=[int(x) for x in sys.argv[sys.argv.index('--stills')+1].split(',')]
    else:
        a,b=0,N-1
        if '--frames' in sys.argv: a,b=map(int,sys.argv[sys.argv.index('--frames')+1].split('-'))
        fs=range(a,min(b,N-1)+1)
    for f in fs: cv2.imwrite(f'{out}/f_{f:05d}.jpg',frame(f,st,P),[cv2.IMWRITE_JPEG_QUALITY,93])
    print('done',len(list(fs)),'of',N)
