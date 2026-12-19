"""Earth-lighting engine: a real globe (NASA Blue Marble day, NASA city lights at night),
lit by the real Sun for any UTC moment, with time-zone glow. Reusable for any Earth Short."""
import ctypes, json, math, numpy as np, cv2, os
from datetime import datetime, timedelta, timezone
HERE=os.path.dirname(os.path.abspath(__file__)); DATA=os.path.join(HERE,'data')
_lib=ctypes.CDLL(os.path.join(HERE,'libglobe.so'))
_u8=np.ctypeslib.ndpointer(np.uint8,flags='C'); _f32=np.ctypeslib.ndpointer(np.float32,flags='C')
_lib.render.argtypes=[ctypes.c_int,ctypes.c_int,_u8,_f32,_u8,ctypes.c_int,ctypes.c_int,_u8,ctypes.c_int,ctypes.c_int,_u8,ctypes.c_int,ctypes.c_int,_f32,_f32,_f32,_f32,_u8,ctypes.c_int,ctypes.c_int]
DAY=np.ascontiguousarray(cv2.cvtColor(cv2.imread(os.path.join(HERE,'day.jpg')),cv2.COLOR_BGR2RGB))
LT=cv2.imread(os.path.join(DATA,'earth_lights_2048.png'),cv2.IMREAD_GRAYSCALE)
LT=np.ascontiguousarray(cv2.resize(LT,(4096,2048),interpolation=cv2.INTER_CUBIC))
ZONE=np.ascontiguousarray(np.load(os.path.join(DATA,'zoneidx.npy')))
def _stars(seed=7,w=6144,h=3072,n=26000):
    rng=np.random.default_rng(seed); img=np.zeros((h,w),np.float32)
    z=rng.uniform(-1,1,n); lo=rng.uniform(0,2*np.pi,n); x=((lo/(2*np.pi))*w).astype(int)%w; y=((np.arccos(z)/np.pi)*h).astype(int).clip(0,h-1)
    m=rng.pareto(2.2,n)*.18+.05; np.maximum.at(img,(y,x),np.minimum(m,1.0))
    img=cv2.GaussianBlur(img,(0,0),.7)*2.2
    return np.ascontiguousarray((np.clip(img,0,1)*255).astype(np.uint8))
STARS=_stars()
ZONES=json.load(open(os.path.join(DATA,'zones.json')))   # list of [tzid, hours after first 2027 midnight]
ZH=np.array([-99.0]+[h for _,h in ZONES],np.float32)        # index 0 = no zone
T0=datetime(2026,12,31,10,0,tzinfo=timezone.utc)          # first midnight of 2027 (UTC+14)

def vec(lat,lon):
    la,lo=math.radians(lat),math.radians(lon); return np.array([math.cos(la)*math.cos(lo),math.cos(la)*math.sin(lo),math.sin(la)])
def sun_dir(t):
    """Unit vector to the Sun in Earth-fixed coordinates (NOAA approximations, good to ~0.1 deg)."""
    jd=(t-datetime(2000,1,1,12,tzinfo=timezone.utc)).total_seconds()/86400; g=math.radians((357.529+0.98560028*jd)%360)
    q=(280.459+0.98564736*jd)%360; L=math.radians((q+1.915*math.sin(g)+0.020*math.sin(2*g))%360); e=math.radians(23.439-0.00000036*jd)
    ra=math.atan2(math.cos(e)*math.sin(L),math.cos(L)); dec=math.asin(math.sin(e)*math.sin(L))
    gmst=(280.46061837+360.98564736629*jd)%360; lon=math.degrees(ra)-gmst
    return vec(math.degrees(dec),((lon+180)%360)-180)
def latlon(v): return math.degrees(math.asin(v[2])),math.degrees(math.atan2(v[1],v[0]))

def camera(lat,lon,dist,tilt=0.0,look=None,roll=0.0):
    """Camera above (lat,lon) at `dist` Earth radii from the centre, looking at `look` (lat,lon, default centre).
    tilt (deg) pitches the view toward the horizon (north-up frame)."""
    up0=np.array([0,0,1.]); p=vec(lat,lon)*dist
    tgt=np.zeros(3) if look is None else vec(*look)
    f=tgt-p; f/=np.linalg.norm(f)
    east=np.cross(up0,vec(lat,lon)); 
    if np.linalg.norm(east)<1e-6: east=np.array([0,1.,0])
    east/=np.linalg.norm(east); north=np.cross(vec(lat,lon),east)
    r=np.cross(f,north); 
    if np.linalg.norm(r)<1e-6: r=east
    r/=np.linalg.norm(r); u=np.cross(r,f)
    if tilt:
        a=math.radians(tilt); f2=f*math.cos(a)+u*math.sin(a); u=np.cross(r,f2); f=f2
    if roll:
        a=math.radians(roll); r,u=r*math.cos(a)+u*math.sin(a),-r*math.sin(a)+u*math.cos(a)
    return p,f,r,u

def render(W,H,cam,fov_deg,t_utc,zgold=None,ztint=None,zcol=None,day_gain=1.0,lights=1.6,atmo=1.0,border=0.0,dim=1.0,night=0.10,off=(0,0),dateline=0.0,linew=1.5,zh=None,stars=0.0):
    p,f,r,u=cam; fpx=(H*0.5)/math.tan(math.radians(fov_deg)/2)
    s=sun_dir(t_utc); P=np.array([*p,*f,*r,*u,fpx,*s,day_gain,lights,atmo,border,dim,off[0],off[1],night,dateline,linew,stars],np.float32)
    n=len(ZH)
    zg=np.zeros(n,np.float32) if zgold is None else np.asarray(zgold,np.float32)
    zt=np.zeros(n,np.float32) if ztint is None else np.asarray(ztint,np.float32)
    zc=np.tile(np.array([1.0,0.78,0.35],np.float32),(n,1)) if zcol is None else np.asarray(zcol,np.float32)
    out=np.empty((H,W,3),np.uint8)
    _lib.render(W,H,out,P,DAY,DAY.shape[1],DAY.shape[0],LT,LT.shape[1],LT.shape[0],ZONE,ZONE.shape[1],ZONE.shape[0],np.ascontiguousarray(zg),np.ascontiguousarray(zt),np.ascontiguousarray(zc.reshape(-1)),np.ascontiguousarray(np.asarray(ZH if zh is None else zh,np.float32)),STARS,STARS.shape[1],STARS.shape[0])
    return out

def project(cam,fov_deg,W,H,lat,lon,off=(0,0)):
    """Screen position of a surface point, and whether it faces the camera."""
    p,f,r,u=cam; fpx=(H*0.5)/math.tan(math.radians(fov_deg)/2); q=vec(lat,lon); d=q-p
    z=d@f; 
    if z<=0: return None
    x=d@r/z*fpx+W/2+off[0]; y=-d@u/z*fpx+H/2+off[1]
    vis=(q@(-d/np.linalg.norm(d)))>0
    return x,y,vis

def zone_state(hours):
    """Per-zone glow for 'hours' after the first 2027 midnight: a fresh flash when a zone enters 2027,
    then a gentle warm tint that stays."""
    dt=hours-ZH; gold=np.where(dt>=0,np.exp(-np.clip(dt,0,None)/1.3),0.0); tint=(dt>=0).astype(np.float32)
    gold[0]=0; tint[0]=0
    return gold.astype(np.float32),tint.astype(np.float32)
