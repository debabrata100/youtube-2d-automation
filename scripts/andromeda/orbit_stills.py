import sys, math, os, numpy as np, cairocffi as cairo
sys.path.insert(0, os.path.dirname(__file__)); from orbit_model import integrate
W,H=1080,1920; CX,CY=540,1360; S=0.98  # px per kpc
GOLD=(1,.78,.25); CRASH=(1,.42,.22); MISS=(.35,.85,1)
def to_s(p): return CX+S*p[:,1], CY-S*p[:,0]
def stars(ctx,seed=3):
    rng=np.random.default_rng(seed); ctx.set_source_rgb(0,0,.012); ctx.paint()
    for _ in range(900):
        x,y=rng.uniform(0,W),rng.uniform(0,H); r=rng.choice([.6,.9,1.4],p=[.7,.25,.05]); a=rng.uniform(.25,.9)
        ctx.set_source_rgba(1,1,1,a); ctx.arc(x,y,r,0,7); ctx.fill()
def galaxy(ctx,x,y,size,tilt,col,label,lab_dy):
    ctx.save(); ctx.translate(x,y); ctx.rotate(tilt); ctx.scale(1,.42)
    g=cairo.RadialGradient(0,0,0,0,0,size); g.add_color_stop_rgba(0,1,.97,.88,1); g.add_color_stop_rgba(.18,*col,.85)
    g.add_color_stop_rgba(.6,*col,.25); g.add_color_stop_rgba(1,*col,0); ctx.set_source(g); ctx.arc(0,0,size,0,7); ctx.fill(); ctx.restore()
    text(ctx,label,x,y+lab_dy,30,(1,1,1),.85,'Inter')
def text(ctx,s,x,y,size,col,alpha=1,font='Poppins',bold=True,anchor='c'):
    ctx.select_font_face(font,0,1 if bold else 0); ctx.set_font_size(size); xb,yb,ew,eh,_a,_b=ctx.text_extents(s)
    x0=x-ew/2-xb if anchor=='c' else x
    ctx.move_to(x0+3,y+3); ctx.set_source_rgba(0,0,0,.6*alpha); ctx.show_text(s)
    ctx.move_to(x0,y); ctx.set_source_rgba(*col,alpha); ctx.show_text(s)
def path(ctx,p,col,w=5,alpha=1,glow=True):
    xs,ys=to_s(p); 
    def stroke(lw,a):
        ctx.move_to(xs[0],ys[0]); [ctx.line_to(a1,b1) for a1,b1 in zip(xs[1::3],ys[1::3])]; ctx.line_to(xs[-1],ys[-1])
        ctx.set_line_width(lw); ctx.set_source_rgba(*col,a); ctx.set_line_cap(1); ctx.set_line_join(1); ctx.stroke()
    if glow: stroke(w*4,.10*alpha); stroke(w*2,.22*alpha)
    stroke(w,alpha)
    return xs,ys
def arrow(ctx,x,y,dx,col,lw=8):
    ctx.set_source_rgba(*col,1); ctx.set_line_width(lw); ctx.move_to(x,y); ctx.line_to(x+dx,y); ctx.stroke()
    ctx.move_to(x+dx+22,y); ctx.line_to(x+dx-6,y-18); ctx.line_to(x+dx-6,y+18); ctx.close_path(); ctx.fill()
def caption(ctx,lines,y=250):
    for i,(s,c) in enumerate(lines): text(ctx,s,W/2,y+i*96,84,c)
def base(title_lines,tag='simplified model · illustration'):
    surf=cairo.ImageSurface(cairo.FORMAT_RGB24,W,H); ctx=cairo.Context(surf); stars(ctx)
    return surf,ctx
def finish(surf,ctx,title_lines,name,tag=True):
    galaxy(ctx,CX,CY,150,-.35,(.85,.8,1),'Milky Way',150)
    galaxy(ctx,CX,CY-S*770,120,.6,(1,.85,.75),'Andromeda',-95)
    caption(ctx,title_lines)
    if tag: text(ctx,'simplified model · illustration',W/2,1800,26,(1,1,1),.55,'Inter',False)
    surf.write_to_png(name)
def fan(n_crash,n,seed,mu,sd):
    rng=np.random.default_rng(seed); crash=[];miss=[]
    while len(crash)<n_crash or len(miss)<n-n_crash:
        vt=abs(rng.normal(mu,sd)); p,m=integrate(vt,T=10)
        if m is not None and len(crash)<n_crash: crash.append(p)
        elif m is None and len(miss)<n-n_crash: miss.append(p)
    return crash,miss
if __name__=='__main__':
    out=sys.argv[1]; os.makedirs(out,exist_ok=True)
    # S1 straight at us
    s,c=base(None); p,_=integrate(0); path(c,p,CRASH,7)
    finish(s,c,[('WILL IT',(1,1,1)),('HIT?',GOLD)],f'{out}/s1-straight.png')
    # S2 sideways drift bends the path
    s,c=base(None); p,_=integrate(0); path(c,p,CRASH,4,.25,False); p,_=integrate(110); path(c,p,MISS,7)
    arrow(c,CX+40,CY-S*770+70,120,GOLD); text(c,'sideways drift',CX+110,CY-S*770+140,34,GOLD,1,'Inter')
    finish(s,c,[('ONE TINY',(1,1,1)),('DRIFT',GOLD)],f'{out}/s2-drift.png')
    # S3 miss vs crash
    s,c=base(None); p,_=integrate(115); xs,ys=path(c,p,MISS,7); p2,_=integrate(35); path(c,p2,CRASH,7)
    text(c,'MISS',870,900,60,MISS); text(c,'CRASH',330,1150,60,CRASH)
    finish(s,c,[('WHICH',(1,1,1)),('ONE?',GOLD)],f'{out}/s3-which.png')
    # S4 fan 50:50 (2025)
    s,c=base(None); cr,mi=fan(50,100,11,85,25)
    for i in range(max(len(cr),len(mi))):
        if i<len(mi): path(c,mi[i],MISS,2.2,.6,False)
        if i<len(cr): path(c,cr[i],CRASH,2.2,.6,False)
    finish(s,c,[('50 : 50',GOLD),('2025',(1,1,1))],f'{out}/s4-fan-2025.png')
    # S5 fan 90% (2026)
    s,c=base(None); cr,mi=fan(90,100,12,46.7,24)
    for i in range(max(len(cr),len(mi))):
        if i<len(mi): path(c,mi[i],MISS,2.2,.6,False)
        if i<len(cr): path(c,cr[i],CRASH,2.2,.6,False)
    finish(s,c,[('90% CRASH',CRASH),('2026 · main model',(1,1,1))],f'{out}/s5-fan-2026.png')
    print('ok')
