"""Compare camera framings on one frame: python3 camtest.py T "az,el,D,frac,z,f" ... -> /tmp/camtest.jpg"""
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..'))  # shared engine.py
import sys, numpy as np, cv2, scene
from engine import Cam
t=float(sys.argv[1]); outs=[]
for spec in sys.argv[2:]:
    az,el,D,frac,z,f=map(float,spec.split(','))
    rc,_=scene.cen_r(t); p=rc[0,:2]*scene.KPC; q=rc[1,:2]*scene.KPC; a=p+(q-p)*frac
    scene.camera=lambda tt,az=az,el=el,D=D,a=a,z=z,f=f: Cam(az,el,D,(a[0],a[1],z),f,cy=.56)
    im=scene.render(t); cv2.putText(im,spec,(20,1880),0,1.2,(0,255,255),2); outs.append(cv2.resize(im,(360,640)))
cv2.imwrite('/tmp/camtest.jpg',np.hstack(outs))
